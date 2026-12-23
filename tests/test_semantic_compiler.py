import pytest
from mql_parser import parse_mql_text
from ir_builder import build_strategy_ir
from semantic_compiler import validate_semantics,generate_nautilus_source,CompileError

def ir(src): return build_strategy_ir(parse_mql_text(src))

def test_market_order_generates_nautilus_strategy():
    x=ir('input double Lots=1; void OnTick(){ trade.Buy(Lots); }')
    # no explicit TF is a Phase2 blocker; supply runtime binding for this unit.
    x.blockers=[];x.conversion_status="STRUCTURALLY_VALID"
    r=validate_semantics(x);assert r.ready
    code=generate_nautilus_source(x)
    assert "subscribe_quote_ticks" in code
    assert "OrderSide.BUY" in code
    assert "order_factory.market" in code

def test_limit_order_mapping():
    x=ir('void OnTick(){ trade.SellLimit(1,2300); }');x.blockers=[];x.conversion_status="STRUCTURALLY_VALID"
    code=generate_nautilus_source(x)
    assert "OrderSide.SELL" in code and "order_factory.limit" in code

def test_unsupported_indicator_blocks():
    x=ir('void OnTick(){ int h=iBands(_Symbol,PERIOD_M1,20,0,2,PRICE_CLOSE); trade.Buy(1); }')
    x.blockers=[];x.conversion_status="STRUCTURALLY_VALID"
    assert not validate_semantics(x).ready
    with pytest.raises(CompileError): generate_nautilus_source(x)

def test_unknown_expression_refuses_generation():
    x=ir('void OnTick(){ trade.Buy(calcLots()); }');x.blockers=[];x.conversion_status="STRUCTURALLY_VALID"
    with pytest.raises(CompileError): generate_nautilus_source(x)
