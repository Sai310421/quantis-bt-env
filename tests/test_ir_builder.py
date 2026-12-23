from mql_parser import parse_mql_text
from ir_builder import build_strategy_ir

SRC=r'''
enum Dir { BUY_ONLY, SELL_ONLY };
input group "Range";
input double Lots=0.01;
input int ATRperiod=14;
int atr;
int OnInit(){ atr=iATR(_Symbol,PERIOD_H1,ATRperiod); return INIT_SUCCEEDED; }
void OnTick(){
 if(PositionsTotal()==0) trade.BuyLimit(Lots,2300,_Symbol,2290,2320);
}
'''

def test_build_typed_ir():
    ir=build_strategy_ir(parse_mql_text(SRC))
    assert ir.schema_version=="0.3"
    assert ir.conversion_status=="STRUCTURALLY_VALID"
    assert ir.conversion_fidelity<=85.0
    assert ir.parameters[0].name=="Lots"
    assert ir.indicators[0].kind=="iATR"
    assert ir.indicators[0].symbol_expr=="_Symbol"
    assert ir.indicators[0].timeframe_expr=="PERIOD_H1"
    assert ir.orders[0].side=="BUY"
    assert ir.orders[0].order_type=="LIMIT"
    assert "PositionsTotal" in ir.state.position_apis
    assert "OnTick" in ir.lifecycle.events

def test_unsupported_blocks_promotion():
    src='void OnTick(){ WebRequest("GET","x","",0,NULL,0,NULL,NULL); trade.Buy(1); }'
    ir=build_strategy_ir(parse_mql_text(src))
    assert ir.conversion_status=="BLOCKED"
    assert "WebRequest" in ir.blockers

def test_no_false_100_percent_fidelity():
    ir=build_strategy_ir(parse_mql_text('void OnTick(){ trade.Sell(0.1); }'))
    assert ir.conversion_fidelity < 100
