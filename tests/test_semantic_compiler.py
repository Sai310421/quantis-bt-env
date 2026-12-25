import pytest
from mql_parser import parse_mql_text
from ir_builder import build_strategy_ir
from semantic_compiler import validate_semantics,generate_nautilus_source,CompileError

def ir(src,raw=False):
    return build_strategy_ir(parse_mql_text(src),src if raw else None)
def approve(x):
    x.blockers=[];x.conversion_status="STRUCTURALLY_VALID";x.symbols=["_Symbol"];x.timeframes=["_Period"];return x

def test_unconditional_real_ontick_cannot_be_one_shot():
    src='input double Lots=1; void OnTick(){ trade.Buy(Lots); }'
    actual=approve(ir(src,True))
    report=validate_semantics(actual)
    assert not report.ready
    assert "unbounded_on_tick_order_requires_repeating_event_lowering" in report.blockers
    with pytest.raises(CompileError):
        generate_nautilus_source(actual)


def test_direct_market_compiles():
    x=approve(ir('input double Lots=1; void OnTick(){ trade.Buy(Lots); }'))
    assert validate_semantics(x).ready
    assert "order_factory.market" in generate_nautilus_source(x)

def test_direct_limit_compiles():
    x=approve(ir('void OnTick(){ trade.SellLimit(1,2300); }'))
    assert "order_factory.limit" in generate_nautilus_source(x)

def test_guarded_order_never_becomes_unconditional():
    x=approve(ir('void OnTick(){ if(close>open){ trade.Buy(1); } }',True))
    r=validate_semantics(x)
    assert not r.ready and any("guard_lowering_pending" in b for b in r.blockers)
    with pytest.raises(CompileError):generate_nautilus_source(x)

def test_helper_stateful_never_promoted_by_direct_profile():
    x=approve(ir('int Survey(){return PositionsTotal();} void OnTick(){ if(Survey()==0){trade.Buy(1);} }',True))
    r=validate_semantics(x)
    assert not r.ready
    assert "helper_call_lowering_pending" in r.blockers
    assert "stateful_api_lowering_pending" in r.blockers

def test_copybuffer_blocks_direct_profile():
    x=approve(ir('void OnTick(){ double a[2]; CopyBuffer(h,0,1,2,a); trade.Buy(1); }',True))
    assert "copybuffer_lowering_pending" in validate_semantics(x).blockers

def test_pine_waits_for_series_lowering():
    from pine_ir_builder import build_pine_strategy_ir
    x=build_pine_strategy_ir('''//@version=6
strategy("x")
if barstate.isconfirmed
    strategy.entry("L",strategy.long)
''')
    assert "pine_series_lowering_pending" in validate_semantics(x).blockers

def test_helper_call_multiline_raw_source_blocks():
    src="""int Survey(){
 return PositionsTotal();
}
void OnTick(){
 if(Survey()==0){ trade.Buy(1); }
}"""
    r=validate_semantics(approve(ir(src,True)))
    assert "helper_call_lowering_pending" in r.blockers

def test_declared_but_uncalled_helper_does_not_add_helper_blocker():
    src="""int Helper(){ return 1; }
void OnTick(){ trade.Buy(1); }"""
    r=validate_semantics(approve(ir(src,True)))
    assert "helper_call_lowering_pending" not in r.blockers
