import pytest
from mql_parser import parse_mql_text
from ir_builder import build_strategy_ir
from semantic_compiler import generate_nautilus_source
from runtime_bridge import build_runtime_contract,RuntimeContractError

def approved_ir():
    p=parse_mql_text('void OnTick(){ trade.Buy(1); }')
    ir=build_strategy_ir(p,'void OnTick(){ trade.Buy(1); }')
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
