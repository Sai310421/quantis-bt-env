from pine_parser import parse_pine_text
from pine_ir_builder import build_pine_strategy_ir

def test_safe_pine_maps_to_common_ir():
    src='''//@version=6
strategy("x", overlay=true)
tf=input.timeframe("15")
htf=request.security(syminfo.tickerid,tf,close,lookahead=barmerge.lookahead_off)
ok=barstate.isconfirmed and close>htf
if ok
    strategy.entry("L",strategy.long)
'''
    p=parse_pine_text(src); ir=build_pine_strategy_ir(src)
    assert p.version=="6"
    assert p.bar_confirmation is True
    assert not p.blockers
    assert ir.source_type=="pine"
    assert ir.conversion_status=="STRUCTURALLY_VALID"
    assert ir.orders[0].side=="BUY"
    assert ir.raw_source==src

def test_lookahead_on_fails_closed():
    src='''//@version=6
strategy("x")
x=request.security(syminfo.tickerid,"60",close,lookahead=barmerge.lookahead_on)
if barstate.isconfirmed
    strategy.entry("L",strategy.long)
'''
    ir=build_pine_strategy_ir(src)
    assert ir.conversion_status=="BLOCKED"
    assert "pine_lookahead_on" in ir.blockers
    assert "request.security:lookahead_on" in ir.unsupported

def test_order_without_confirmation_fails_closed():
    src='''//@version=5
strategy("x")
if close>open
    strategy.entry("L",strategy.long)
'''
    ir=build_pine_strategy_ir(src)
    assert ir.conversion_status=="BLOCKED"
    assert "pine_order_bar_confirmation_unresolved" in ir.blockers

def test_indicator_is_valid_reference_without_orders():
    src='''//@version=6
indicator("x",overlay=true)
plot(close)
'''
    ir=build_pine_strategy_ir(src)
    assert ir.conversion_status=="STRUCTURALLY_VALID"
    assert ir.orders==[]
