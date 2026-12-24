from mql_parser import parse_mql_text, strip_comments, split_args

SAMPLE=r'''
// fake iRSI("BAD",PERIOD_H4,9)
enum Dir { BUY_ONLY=1, SELL_ONLY=-1 };
input group "Signal";
input int ATRperiod = 14;
input ENUM_TIMEFRAMES Tf = PERIOD_H1;
input Dir Direction = BUY_ONLY;
#include <Trade/Trade.mqh>
CTrade trade;
int atrHandle;
int maHandle;
int OnInit() {
  atrHandle=iATR(_Symbol,Tf,ATRperiod);
  maHandle=iMA("XAUUSD",PERIOD_H1,100,0,MODE_EMA,PRICE_CLOSE);
  return INIT_SUCCEEDED;
}
void OnTick() {
  if(PositionsTotal()==0) trade.BuyLimit(0.01, 2300.0, "XAUUSD", 2290, 2320);
  else trade.PositionClose(_Symbol);
}
'''

def test_semantic_frontend():
    r=parse_mql_text(SAMPLE)
    assert [x.name for x in r.inputs]==["ATRperiod","Tf","Direction"]
    assert r.inputs[0].default=="14"
    assert r.enums[0].members==["BUY_ONLY","SELL_ONLY"]
    assert {x.api for x in r.indicators}=={"iATR","iMA"}
    assert {x.assigned_to for x in r.indicators}=={"atrHandle","maHandle"}
    assert "BuyLimit" in {x.api for x in r.orders}
    assert "PositionsTotal" in r.position_apis
    assert "PositionClose" in r.position_apis
    assert "OnTick" in r.events and "OnInit" in r.events
    assert "H1" in r.timeframes
    assert "XAUUSD" in r.symbols and "_Symbol" in r.symbols
    assert "Trade/Trade.mqh" in r.includes

def test_comments_do_not_create_signals():
    r=parse_mql_text('// iATR("XAUUSD",PERIOD_M15,14)\nvoid OnTick(){}')
    assert not r.indicators
    assert "M15" not in r.timeframes

def test_nested_arguments():
    assert split_args('a, f(1,2), "x,y", (b+c)')==['a','f(1,2)','"x,y"','(b+c)']

def test_external_dependency_is_explicit():
    r=parse_mql_text('void OnTick(){ WebRequest("GET","x","",0,NULL,0,NULL,NULL); }')
    assert "WebRequest" in r.unsupported
    assert "external_http" in r.external_dependencies


def test_runtime_timeframe_reference_params_globals_copybuffer_and_control_inventory():
    src=r"""
double g_last=0.0;
int buf[];
void Survey(int &count,double &lowest,double &profit) {
  count=0;
  for(int i=0;i<PositionsTotal();i++) { if(i>0) count++; }
}
void OnTick() {
  double a[3];
  CopyBuffer(h,0,1,3,a);
  if(iTime(_Symbol,_Period,0)>0) g_last=SymbolInfoDouble(_Symbol,SYMBOL_ASK);
}
"""
    r=parse_mql_text(src)
    assert "_Period" in r.timeframes
    survey=next(x for x in r.functions if x.name=="Survey")
    assert survey.param_modes==["ref","ref","ref"]
    assert any(x.name=="g_last" and x.scope=="global" for x in r.variables)
    assert r.copy_buffer_calls and r.copy_buffer_calls[0][2]=="1"
    assert r.control_constructs["for"]==1 and r.control_constructs["if"]==2
    assert "CopyBuffer" in r.runtime_apis and "iTime" in r.runtime_apis
    assert "SymbolInfoDouble" in r.runtime_apis

def test_period_current_is_runtime_binding():
    r=parse_mql_text("void OnTick(){ datetime t=iTime(_Symbol,PERIOD_CURRENT,0); }")
    assert "_Period" in r.timeframes


def test_fail_closed_dynamic_custom_indicator():
    r=parse_mql_text('int h; int OnInit(){ h=iCustom(_Symbol,_Period,"VendorCustom"); return 0; } void OnTick(){}')
    assert "iCustom_semantics" in r.unsupported

def test_order_management_and_timer_surface():
    r=parse_mql_text('void OnTimer(){ for(int i=0;i<OrdersTotal();i++){ if(OrderSelect(i)) trade.OrderDelete(i); } } void OnTick(){}')
    assert "OnTimer" in r.events
    assert "OrdersTotal" in r.order_management_apis
    assert "OrderSelect" in r.order_management_apis
    assert "OrderDelete" in r.order_management_apis
    assert r.control_constructs["for"]==1


def test_same_line_inputs_and_quoted_text():
    src = 'input group "Risk"; input int A=1; input string Note="input int Fake=2;"; input int B=3;'
    r = parse_mql_text(src + ' void OnTick(){ Print("input int Ghost=99;"); }')
    assert [x.name for x in r.inputs] == ["A", "Note", "B"]
    assert r.inputs[1].default == '"input int Fake=2;"'
    assert all(x.group == "Risk" for x in r.inputs)
