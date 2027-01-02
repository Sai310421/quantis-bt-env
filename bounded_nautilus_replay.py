"""Process-isolated development replay of an exact simple MQL fixture.

Only explicitly synthetic QuoteTick inputs, 4096 events / 14 days max.
A worker owns one Nautilus engine and exits, avoiding the global Rust logger
and cross-candidate state. Never a registered catalog or formal BT runner.
"""
import json, subprocess, sys
from datetime import timedelta
from pathlib import Path
from development_validation import MAX_EVENTS, MAX_SPAN, SCOPE
from validation_gate import timestamp

def run_window(source, events, params, *, timeout=45):
    if type(timeout) is not int or not 1<=timeout<=60:
        raise ValueError("bounded_worker_timeout_required")
    payload={"scope":SCOPE,"source":source,"events":events,"params":params}
    result=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker"],
                          input=json.dumps(payload,allow_nan=False),capture_output=True,text=True,timeout=timeout)
    if result.returncode:
        raise RuntimeError("bounded_nautilus_worker_failed:"+result.stderr[-2000:])
    # Engine logs may precede the worker's single structured output.
    marker="DEVELOPMENT_REPLAY_RESULT "
    rows=[line[len(marker):] for line in result.stdout.splitlines() if line.startswith(marker)]
    if len(rows)!=1:raise ValueError("worker_result_missing_or_ambiguous")
    output=json.loads(rows[0])
    if output.get("scope")!=SCOPE:raise ValueError("worker_scope_mismatch")
    return output

def _worker(payload):
    from decimal import Decimal
    import math
    from mql_parser import parse_mql_text
    from ir_builder import build_strategy_ir
    from nautilus_adapter import build_nautilus_strategy
    from simple_position_lowering import PROFILE
    if payload.get("scope")!=SCOPE:raise ValueError("development_scope_required")
    events=payload["events"]
    if not 0<len(events)<=MAX_EVENTS or any(e.get("scope")!="SYNTHETIC_QUOTE_FIXTURE" for e in events):
        raise ValueError("synthetic_event_budget_required")
    times=[timestamp(e["time"]) for e in events]
    if times!=sorted(times) or times[-1]-times[0]>MAX_SPAN:
        raise ValueError("event_order_or_span_invalid")
    source=payload["source"];ir=build_strategy_ir(parse_mql_text(source),source)
    compiled=build_nautilus_strategy(ir)
    if compiled["profile"]!=PROFILE:raise ValueError("unsupported_development_replay_profile")
    ns={};exec(compile(compiled["source"],"<bounded-mql>","exec"),ns)
    import nautilus_trader
    from nautilus_trader.backtest.engine import BacktestEngine,BacktestEngineConfig
    from nautilus_trader.config import LoggingConfig,RiskEngineConfig
    from nautilus_trader.model.enums import AccountType,OmsType,BookType
    from nautilus_trader.model.currencies import XAU,USD
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.identifiers import InstrumentId,Symbol
    from nautilus_trader.model.instruments import CurrencyPair
    from nautilus_trader.model.objects import Price,Quantity,Money
    if nautilus_trader.__version__!="1.230.0":raise ValueError("unexpected_engine_version")
    iid=InstrumentId.from_str("XAUUSD.SIM")
    inst=CurrencyPair(iid,Symbol("XAUUSD"),XAU,USD,3,9,Price.from_str("0.001"),
                      Quantity.from_str("0.000000001"),0,0,margin_init=Decimal("0.001"),
                      margin_maint=Decimal("0.001"))
    quotes=[];by_ns={}
    for e,t in zip(events,times):
        bid,ask=e["bid"],e["ask"]
        if not all(type(x) in (int,float) and math.isfinite(x) for x in (bid,ask)) or not 0<bid<=ask:
            raise ValueError("invalid_synthetic_quote")
        ts=int(t.timestamp()*1e6)*1000
        if ts in by_ns:raise ValueError("fixture_requires_unique_tick_time")
        by_ns[ts]=t.isoformat()
        q=Quantity.from_str("100.000000000")
        quotes.append(QuoteTick(iid,Price.from_str(f"{bid:.3f}"),Price.from_str(f"{ask:.3f}"),q,q,ts,ts))
    engine=BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(log_level="ERROR"),risk_engine=RiskEngineConfig(bypass=False)))
    try:
        engine.add_venue(venue=iid.venue,oms_type=OmsType.HEDGING,account_type=AccountType.MARGIN,
                         book_type=BookType.L1_MBP,base_currency=USD,
                         starting_balances=[Money(1000,USD)],default_leverage=Decimal("2000"))
        engine.add_instrument(inst)
        strat=ns["GeneratedStrategy"](ns["GeneratedConfig"](instrument_id=iid,units_per_lot=100),
                                      params=payload["params"])
        engine.add_strategy(strat);engine.add_data(quotes);engine.run()
        if strat.audit["ticks"]!=len(quotes) or strat.pending or strat.cache.positions_open():
            raise ValueError("incomplete_development_replay")
        # The strictly single-position fixture must alternate fully filled buy
        # and sell. Reject partials rather than invent position pairing.
        fills=strat.fill_ledger;trades=[]
        if len(fills)%2:raise ValueError("unpaired_development_fill")
        for a,b in zip(fills[::2],fills[1::2]):
            if a["side"] not in ("BUY","1") or b["side"] not in ("SELL","2") or a["units"]!=b["units"] or a["time"]>b["time"]:
                raise ValueError("development_fill_pair_invalid")
            lots=a["units"]/100
            gross=(b["price"]-a["price"])*a["units"]
            commission=24*lots # explicit synthetic cost, not historical profile
            trades.append({"entry_time":by_ns[a["time"]],"exit_time":by_ns[b["time"]],
                           "pnl":gross-commission,"qty":lots,"commission":commission})
        return {"scope":SCOPE,"engine":"NautilusTrader BacktestEngine","engine_version":nautilus_trader.__version__,
                "raw_event_count":len(quotes),"order_count":strat.audit["orders_submitted"],
                "fill_count":len(fills),"trades":trades,"historical_cost_complete":False}
    finally:
        engine.dispose()

if __name__=="__main__":
    if sys.argv[1:]!=["--worker"]:raise SystemExit("DEVELOPMENT_WORKER_ONLY")
    print("DEVELOPMENT_REPLAY_RESULT "+json.dumps(_worker(json.load(sys.stdin)),allow_nan=False),flush=True)
