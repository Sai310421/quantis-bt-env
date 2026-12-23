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
