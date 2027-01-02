import pytest
from mql_parser import parse_mql_text
from ir_builder import build_strategy_ir
from nautilus_adapter import build_nautilus_strategy,NautilusAdapterError
from runtime_bridge import build_runtime_contract

SRC="""#property strict
#include <Trade/Trade.mqh>
CTrade trade;
input double Lots=0.01;
input double Entry=3300.1;
input double Exit=3302;
void OnTick(){
  if(PositionsTotal()==0 && SymbolInfoDouble(_Symbol,SYMBOL_ASK)<=Entry){ trade.Buy(Lots,_Symbol); }
  else if(PositionsTotal()>0 && SymbolInfoDouble(_Symbol,SYMBOL_BID)>=Exit){ trade.PositionClose(_Symbol); }
}"""

def ir(source=SRC):return build_strategy_ir(parse_mql_text(source),source)

def test_exact_supported_real_mql_and_mutations_fail_closed():
    x=build_nautilus_strategy(ir())
    assert x["profile"]=="SIMPLE_POSITION_QUOTE_V1"
    compile(x["source"],"<simple>","exec")
    contract=build_runtime_contract(ir(),x["source"])
    assert contract["requires_isolated_account"] and contract["units_per_lot"]==100
    for source in (SRC.replace("<=Entry",">=Entry"),SRC.replace("trade.Buy(Lots,_Symbol)","trade.Buy(Lots,_Symbol,0,0,3400)"),SRC+'\nvoid OnTimer(){ trade.Buy(1); }',SRC.replace("Exit=3302","Exit=3290")):
        with pytest.raises(NautilusAdapterError):build_nautilus_strategy(ir(source))

def test_source_bundle_to_actual_nautilus_single_position(tmp_path):
    pytest.importorskip("nautilus_trader")
    import os,sys,subprocess,json,hashlib
    if os.environ.get("QUANTIS_SIMPLE_FIXTURE_CHILD")!="1":
        result=subprocess.run([sys.executable,"-m","pytest","-q","-s",
                               __file__+"::test_source_bundle_to_actual_nautilus_single_position"],
                              env={**os.environ,"QUANTIS_SIMPLE_FIXTURE_CHILD":"1"},
                              capture_output=True,text=True,timeout=60)
        print(result.stdout,flush=True)
        assert result.returncode==0,result.stderr
        return
    from decimal import Decimal
    from nautilus_trader.backtest.engine import BacktestEngine,BacktestEngineConfig
    from nautilus_trader.config import LoggingConfig,RiskEngineConfig
    from nautilus_trader.model.enums import AccountType,OmsType,BookType
    from nautilus_trader.model.currencies import XAU,USD
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.identifiers import InstrumentId,Symbol
    from nautilus_trader.model.instruments import CurrencyPair
    from nautilus_trader.model.objects import Price,Quantity,Money
    source=tmp_path/"single.mq5";source.write_text(SRC);out=tmp_path/"bundle"
    subprocess.run([sys.executable,"quantis_compile.py",str(source),"--out",str(out)],check=True,capture_output=True)
    evidence=json.loads((out/"compile_evidence.json").read_text())
    assert evidence["source_sha256"]==hashlib.sha256(source.read_bytes()).hexdigest()
    assert evidence["conversion_fidelity"] is None
    ns={}
    exec(compile((out/"generated_strategy.py").read_text(),"<simple>","exec"),ns)
    iid=InstrumentId.from_str("XAUUSD.SIM")
    inst=CurrencyPair(iid,Symbol("XAUUSD"),XAU,USD,3,9,Price.from_str("0.001"),
                      Quantity.from_str("0.000000001"),0,0,margin_init=Decimal("0.001"),
                      margin_maint=Decimal("0.001"))
    engine=BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(log_level="ERROR"),
                                      risk_engine=RiskEngineConfig(bypass=False)))
    try:
        engine.add_venue(venue=iid.venue,oms_type=OmsType.HEDGING,account_type=AccountType.MARGIN,
                         book_type=BookType.L1_MBP,base_currency=USD,
                         starting_balances=[Money(1000,USD)],default_leverage=Decimal("2000"))
        engine.add_instrument(inst)
        strat=ns["GeneratedStrategy"](ns["GeneratedConfig"](instrument_id=iid,units_per_lot=100))
        engine.add_strategy(strat)
        origin=1_790_000_100_000_000_000
        q=Quantity.from_str("100.000000000")
        quotes=[QuoteTick(iid,Price.from_str(f"{b:.3f}"),Price.from_str(f"{b+.1:.3f}"),q,q,origin+i,origin+i)
                for i,b in enumerate([3301,3300,3299,3301,3302,3303])]
        engine.add_data(quotes);engine.run()
        assert strat.audit=={"ticks":6,"orders_submitted":2,"fills":2}
        assert [f["price"] for f in strat.fill_ledger]==pytest.approx([3300.1,3302])
        assert [f["units"] for f in strat.fill_ledger]==[1,1]
        assert not list(strat.cache.positions_open())
        print("SIMPLE_MQL_RUNTIME_HEARTBEAT ticks=6 fills=2 source_hash_bound=True FIXTURE_ONLY",flush=True)
    finally:
        engine.dispose()
