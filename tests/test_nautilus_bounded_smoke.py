"""Actual pinned Nautilus, synthetic ticks only: no historical data access."""
from decimal import Decimal
import pytest

def test_generated_gdh_actual_order_fill_bounded_smoke():
    pytest.importorskip("nautilus_trader")
    import nautilus_trader
    from nautilus_trader.backtest.engine import BacktestEngine,BacktestEngineConfig
    from nautilus_trader.config import LoggingConfig,RiskEngineConfig
    from nautilus_trader.model.enums import AccountType,OmsType,BookType
    from nautilus_trader.model.currencies import XAU,USD
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.identifiers import InstrumentId,Symbol
    from nautilus_trader.model.instruments import CurrencyPair
    from nautilus_trader.model.objects import Price,Quantity,Money
    from test_gold_dip_harvest_lowering import sample
    from gold_dip_harvest_lowering import generate_gold_dip_harvest_source

    assert nautilus_trader.__version__=="1.230.0"
    ns={}
    exec(compile(generate_gold_dip_harvest_source(sample()),"<dev-gdh-fixture>","exec"),ns)
    iid=InstrumentId.from_str("XAUUSD.SIM")
    instrument=CurrencyPair(iid,Symbol("XAUUSD"),XAU,USD,3,9,Price.from_str("0.001"),
                            Quantity.from_str("0.000000001"),0,0,margin_init=Decimal("0.001"),
                            margin_maint=Decimal("0.001"))
    engine=BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(log_level="ERROR"),
                                                      risk_engine=RiskEngineConfig(bypass=False)))
    try:
        engine.add_venue(venue=iid.venue,oms_type=OmsType.HEDGING,account_type=AccountType.MARGIN,
                         book_type=BookType.L1_MBP,base_currency=USD,
                         starting_balances=[Money(1000,USD)],default_leverage=Decimal("2000"))
        engine.add_instrument(instrument)
        cfg=ns["GeneratedConfig"](instrument_id=iid,units_per_lot=100.0)
        strategy=ns["GeneratedStrategy"](cfg,params={"Inp_RsiPeriod":2,"Inp_RsiBuyLevel":40,
            "Inp_TrendMaBars":0,"Inp_AtrPeriod":2,"Inp_MaxPos":1})
        engine.add_strategy(strategy)
        origin=1_790_000_100_000_000_000
        quotes=[]
        for i,p in enumerate((100,101,102,103,99,98,105,106,107)):
            ts=origin+i*300_000_000_000
            quotes.append(QuoteTick(iid,Price.from_str(f"{p:.3f}"),
                 Price.from_str(f"{p+.1:.3f}"),Quantity.from_str("100.000000000"),Quantity.from_str("100.000000000"),ts,ts))
        engine.add_data(quotes);engine.run()
        assert strategy.audit["ticks"]==len(quotes)
        assert strategy.audit["orders_rejected"]==0
        assert strategy.audit["fills"]==2
        assert len(strategy.trade_audit)==1
        trade=strategy.trade_audit[0]
        assert trade["entry"]==pytest.approx(98.1)
        assert trade["exit"]==pytest.approx(105)
        assert trade["qty"]==pytest.approx(.01)
        assert trade["pnl"]==pytest.approx(6.9-.24)
        assert strategy.audit["open_positions_at_end"]==0
        print("BOUNDED_NAUTILUS_HEARTBEAT ticks=9 trades=1 fills=2 FORMAL_BT_NOT_RUN",flush=True)
    finally:
        engine.dispose()

def test_actual_fills_drive_dated_broker_ledger(tmp_path):
    pytest.importorskip("nautilus_trader")
    # Nautilus initializes a process-global Rust logger. Isolate independent
    # engine lifecycles (also required by future WFA candidate workers).
    import os,subprocess,sys
    if os.environ.get("QUANTIS_BROKER_FIXTURE_CHILD")!="1":
        result=subprocess.run([sys.executable,"-m","pytest","-q","-s",
                               __file__+"::test_actual_fills_drive_dated_broker_ledger"],
                              env={**os.environ,"QUANTIS_BROKER_FIXTURE_CHILD":"1"},
                              capture_output=True,text=True,timeout=60)
        print(result.stdout,flush=True)
        assert result.returncode==0,result.stderr
        return
    import json
    from nautilus_trader.backtest.engine import BacktestEngine,BacktestEngineConfig
    from nautilus_trader.config import LoggingConfig,RiskEngineConfig
    from nautilus_trader.model.enums import AccountType,OmsType,BookType,OrderSide
    from nautilus_trader.model.currencies import XAU,USD
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.identifiers import InstrumentId,Symbol
    from nautilus_trader.model.instruments import CurrencyPair
    from nautilus_trader.model.objects import Price,Quantity,Money
    from nautilus_trader.trading.strategy import Strategy
    from broker_runtime import BrokerRuntime
    from test_broker_cost_gate import sample
    from evidence_gate import sha256_file

    origin=1_790_000_100_000_000_000
    _,ref,_=sample(tmp_path)
    path=tmp_path/ref["path"];p=json.loads(path.read_text())
    p.update(margin_policy="NEW_ORDERS_ONLY",margin_policy_source="SYNTHETIC FIXTURE ONLY")
    for row in [p]+p["commission_intervals"]+p["margin_intervals"]:
        for key in ("start_ns","end_ns"):row[key]+=origin
    for row in p["rollovers"]:row["time_ns"]+=origin
    path.write_text(json.dumps(p));ref["sha256"]=sha256_file(path)
    ledger=BrokerRuntime(tmp_path,ref,ref["sha256"],units_per_lot=100,
                         starting_balance=1000,min_margin_level=650)
    iid=InstrumentId.from_str("XAUUSD.SIM")
    instrument=CurrencyPair(iid,Symbol("XAUUSD"),XAU,USD,3,9,Price.from_str("0.001"),
                            Quantity.from_str("0.000000001"),0,0,margin_init=Decimal("0.001"),
                            margin_maint=Decimal("0.001"))

    class Fixture(Strategy):
        def __init__(self):
            super().__init__()
            self.ticks=0;self.fills=0
        def on_start(self):
            self.subscribe_quote_ticks(iid)
        def on_quote_tick(self,tick):
            self.ticks+=1
            ledger.advance(int(tick.ts_event),float(tick.bid_price),float(tick.ask_price))
            if self.ticks==1 and ledger.reserve("a","LONG",1):
                self.submit_order(self.order_factory.market(instrument_id=iid,
                    order_side=OrderSide.BUY,quantity=instrument.make_qty(1)))
            elif self.ticks==2:
                assert not ledger.reserve("blocked_hmr","LONG",20)
            elif self.ticks==4:
                for pos in self.cache.positions_open(strategy_id=self.id):
                    self.close_position(pos)
        def on_order_filled(self,event):
            self.fills+=1
            args=(str(event.trade_id),"a",int(event.ts_event),float(event.last_qty),float(event.last_px))
            if event.order_side==OrderSide.BUY:ledger.entry_fill(*args)
            else:ledger.exit_fill(*args)

    engine=BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(log_level="ERROR"),
                                            risk_engine=RiskEngineConfig(bypass=False)))
    try:
        engine.add_venue(venue=iid.venue,oms_type=OmsType.HEDGING,account_type=AccountType.MARGIN,
                         book_type=BookType.L1_MBP,base_currency=USD,
                         starting_balances=[Money(1000,USD)],default_leverage=Decimal("2000"))
        engine.add_instrument(instrument);strategy=Fixture();engine.add_strategy(strategy)
        q=Quantity.from_str("100.000000000")
        quotes=[QuoteTick(iid,Price.from_str(f"{bid:.3f}"),Price.from_str(f"{bid+.1:.3f}"),q,q,
                          origin+i,origin+i) for i,bid in [(20,3300),(45,3301),(55,3301),(60,3302)]]
        engine.add_data(quotes);engine.run()
        assert strategy.ticks==4 and strategy.fills==2
        assert [r["accepted"] for r in ledger.ledger if r["type"]=="margin_decision"]==[True,False]
        assert not ledger.positions and not ledger.reservations
        assert ledger.balance==pytest.approx(1000+1.9-.24-.03)
        assert len([r for r in ledger.ledger if r["type"]=="swap"])==1
        print("BROKER_RUNTIME_HEARTBEAT ticks=4 fills=2 hmr_rejects=1 swap_events=1 FIXTURE_ONLY",flush=True)
    finally:
        engine.dispose()
