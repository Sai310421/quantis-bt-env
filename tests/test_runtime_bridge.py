import pytest
from mql_parser import parse_mql_text
from ir_builder import build_strategy_ir
from semantic_compiler import generate_nautilus_source
from runtime_bridge import build_runtime_contract,RuntimeContractError

def approved_ir():
    p=parse_mql_text('void OnTick(){ trade.Buy(1); }')
    ir=build_strategy_ir(p,'void OnTick(){ trade.Buy(1); }')
    # Synthetic IR contract fixture, not fidelity-approved real MQL OnTick source.
    ir.raw_source=None
    ir.blockers=[];ir.conversion_status="STRUCTURALLY_VALID";ir.symbols=["_Symbol"];ir.timeframes=["_Period"]
    return ir

def test_runtime_contract_is_raw_bidask_fail_closed():
    ir=approved_ir();src=generate_nautilus_source(ir)
    c=build_runtime_contract(ir,src,"XAUUSD","M1")
    assert c["status"]=="READY_FOR_RAW_BIDASK_RUNTIME"
    assert c["data"]=={"kind":"RAW_BIDASK","nautilus_type":"QuoteTick","ohlc_fallback":False}
    assert c["runtime"]["repository"]=="Sai310421/xauusd-data"
    assert c["runtime"]["nautilus_version"]=="1.230.0"

def test_wrong_literal_symbol_blocks():
    ir=approved_ir();ir.symbols=["USDJPY"];src=generate_nautilus_source(ir)
    with pytest.raises(RuntimeContractError):build_runtime_contract(ir,src,"XAUUSD","M1")


def test_gdh_auto_resolves_units_per_lot_from_registry():
    from gold_dip_harvest_lowering import generate_gold_dip_harvest_source
    src='''input double Inp_Lots=0.01; input long Inp_Magic=20268831; input int Inp_RsiPeriod=5; input double Inp_RsiBuyLevel=24.0;
input int Inp_AtrPeriod=108; input double Inp_AtrMulti=2.5; input int Inp_MaxPos=200; input double Inp_SpacingGrowth=1.15;
input double Inp_FirstLotMult=1.0; input int Inp_TrendMaBars=288; input bool Inp_CloseOnTotalPositive=true;
input double Inp_MaxLossMoney=0.0; input double Inp_MaxLossPct=0.0; input double Inp_Capital=0.0;
input double Inp_MinMarginLevel=200.0; input double Inp_MaxSpreadPips=50.0;
int Survey(double &lowest,double &profit){ for(int i=0;i<PositionsTotal();i++){ PositionGetTicket(i); } return 0; }
void CloseAll(){ for(int i=0;i<PositionsTotal();i++){ if(PositionSelectByTicket(PositionGetTicket(i))) PositionClose(i); } }
void OnTick(){ double a[2]; CopyBuffer(h1,0,1,2,a); CopyBuffer(h2,0,1,2,a); CopyBuffer(h3,0,1,2,a); SymbolInfoDouble(_Symbol,SYMBOL_ASK); AccountInfoDouble(ACCOUNT_EQUITY); iTime(_Symbol,_Period,0); double l=0,p=0; Survey(l,p); if(p>0) CloseAll(); trade.Buy(0.01,_Symbol); }'''
    ir=build_strategy_ir(parse_mql_text(src),src);ir.blockers.append("path_sensitive_early_return:OnTick")
    generated=generate_gold_dip_harvest_source(ir)
    x=build_runtime_contract(ir,generated)
    assert x["units_per_lot"]==100.0 and x["compiler_profile"]=="GOLD_DIP_HARVEST_V1"
    assert x["symbol"]=="XAUUSD" and x["timeframe"]=="M5"
    assert x["resolution"]["units_per_lot"]=="registry"

def test_unknown_literal_symbol_never_falls_back_to_xauusd():
    ir=approved_ir();ir.symbols=["USDJPY"];src=generate_nautilus_source(ir)
    with pytest.raises((RuntimeContractError,FileNotFoundError),match="registered_symbol_missing"):
        build_runtime_contract(ir,src)

def test_generic_source_only_contract_uses_registered_market_without_user_metadata():
    ir=approved_ir();src=generate_nautilus_source(ir)
    c=build_runtime_contract(ir,src)
    assert c["symbol"]=="XAUUSD" and c["timeframe"]=="M1"
    assert c["resolution"]["symbol"]=="single_registered_market_default"
    assert c["resolution"]["timeframe"]=="profile_default"


def test_existing_runtime_reuses_full_four_chunk_research_catalog_not_30_day_cache():
    from existing_nautilus_runtime import RUNTIME
    assert RUNTIME.repository=="Sai310421/xauusd-data"
    assert RUNTIME.minimum_observed_trading_days==90
    assert RUNTIME.catalog_artifact_pattern=="xauusd-mirror-v4-*"
    assert RUNTIME.data_acceptance=="RESEARCH_NOT_CERTIFIED"
    assert "30d-v2" not in RUNTIME.cache_key
    assert RUNTIME.runtime_workflow==".github/workflows/quantis-raw-bidask-runtime.yml"
