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
 if(PositionsTotal()==0) { trade.BuyLimit(Lots,2300,_Symbol,2290,2320); }
}
'''

def test_build_typed_ir():
    ir=build_strategy_ir(parse_mql_text(SRC),SRC)
    assert ir.schema_version=="0.4"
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
    ir=build_strategy_ir(parse_mql_text(src),src)
    assert ir.conversion_status=="BLOCKED"
    assert "WebRequest" in ir.blockers

def test_no_false_100_percent_fidelity():
    src='void OnTick(){ trade.Sell(0.1); }'
    ir=build_strategy_ir(parse_mql_text(src),src)
    assert ir.conversion_fidelity < 100


def test_ir_preserves_reference_params_globals_copybuffer_and_control_inventory():
    src=r"""
double g_last=0.0;
int h;
void Survey(int &count,double &lowest,double &profit) {
  count=0;
  for(int i=0;i<PositionsTotal();i++) { if(i>0) count++; }
}
void OnTick() {
  double a[3];
  CopyBuffer(h,0,1,3,a);
  if(iTime(_Symbol,_Period,0)>0) trade.Buy(0.01,_Symbol);
}
"""
    ir=build_strategy_ir(parse_mql_text(src),src)
    survey=next(x for x in ir.lifecycle.functions if x.name=="Survey")
    assert survey.param_modes==["ref","ref","ref"]
    assert any(x.name=="g_last" and x.scope=="global" for x in ir.state.variables)
    assert ir.state.copy_buffers and ir.state.copy_buffers[0]["closed_bar"] is True
    assert ir.state.control_constructs["for"]==1
    assert ir.state.control_constructs["if"]==2
    assert ir.orders[0].guards
    assert ir.orders[0].event=="OnTick"
    assert ir.raw_source==src

def test_ir_preserves_deterministic_unbraced_single_statement():
    src='void OnTick(){ if(true) CopyBuffer(h,0,1,3,a); }'
    ir=build_strategy_ir(parse_mql_text(src),src)
    assert ir.state.copy_buffers
    assert ir.state.copy_buffers[0]["guards"]==["true"]

def test_ir_fail_closed_when_unbraced_statement_has_no_terminator():
    src='void OnTick(){ if(true) CopyBuffer(h,0,1,3,a) }'
    ir=build_strategy_ir(parse_mql_text(src),src)
    assert ir.conversion_status=="BLOCKED"
    assert any("unresolved_unbraced_control_flow" in x for x in ir.blockers) or "copybuffer_control_flow_unresolved" in ir.blockers


def test_ir_preserves_helper_call_graph_and_exact_bodies():
    src=r"""
double g=0;
int Survey(double &lowest,double &profit){ lowest=1; profit=2; return 1; }
void CloseAll(){ g=0; }
void OnTick(){
  double low=0,p=0;
  int n=Survey(low,p);
  if(n>0) { CloseAll(); }
}
"""
    ir=build_strategy_ir(parse_mql_text(src),src)
    edges={(x["caller"],x["callee"]) for x in ir.state.helper_call_graph}
    assert ("OnTick","Survey") in edges
    assert ("OnTick","CloseAll") in edges
    survey=next(x for x in ir.lifecycle.functions if x.name=="Survey")
    assert survey.param_modes==["ref","ref"]
    assert "lowest=1" in survey.body and "profit=2" in survey.body
    ontick=next(x for x in ir.lifecycle.functions if x.name=="OnTick")
    assert "Survey(low,p)" in ontick.body


def test_ir_preserves_copybuffer_inside_if_condition():
    src=r"""
void OnTick() {
  double r[];
  if(CopyBuffer(h,0,1,2,r) != 2)
    return;
  trade.Buy(0.01,_Symbol);
}
"""
    ir=build_strategy_ir(parse_mql_text(src),src)
    assert len(ir.state.copy_buffers)==1
    assert ir.state.copy_buffers[0]["args"][2]=="1"
    assert ir.state.copy_buffers[0]["closed_bar"] is True
    assert "copybuffer_control_flow_unresolved" not in ir.blockers


def test_ir_fail_closed_on_path_sensitive_early_return_before_order():
    src=r"""
void OnTick() {
  if(!ready)
    return;
  if(risk_bad) {
    return;
  }
  trade.Buy(0.01,_Symbol);
}
"""
    ir=build_strategy_ir(parse_mql_text(src),src)
    assert ir.conversion_status=="BLOCKED"
    assert "path_sensitive_early_return:OnTick" in ir.blockers

def test_same_line_multiple_functions_are_preserved():
    src='int Survey(){return PositionsTotal();} void OnTick(){ if(Survey()==0){trade.Buy(1);} }'
    p=parse_mql_text(src)
    assert {x.name for x in p.functions}=={"Survey","OnTick"}
    assert "OnTick" in p.events
    ir=build_strategy_ir(p,src)
    assert {x.name for x in ir.lifecycle.functions}=={"Survey","OnTick"}
    assert ("OnTick","Survey") in {(x["caller"],x["callee"]) for x in ir.state.helper_call_graph}


def test_parser_does_not_treat_controls_or_calls_as_function_declarations():
    src='void OnTick(){ if(true){ for(int i=0;i<2;i++){ Survey(); } } } int Survey(){ return 1; }'
    p=parse_mql_text(src)
    assert {x.name for x in p.functions}=={"OnTick","Survey"}

def test_parser_masks_braces_inside_escaped_string_without_leaking_locals_to_globals():
    src=r'''double global_x=1;
void OnTick(){ string s="quoted \" brace { still string"; double local_x=2; if(true){ trade.Buy(1); } }
'''
    p=parse_mql_text(src)
    names={x.name for x in p.variables}
    assert "global_x" in names
    assert "local_x" not in names


def test_control_flow_accepts_user_defined_return_type_function():
    src='MyType Helper(){ return x; } void OnTick(){ if(true){ trade.Buy(1); } }'
    ir=build_strategy_ir(parse_mql_text(src),src)
    assert {x.name for x in ir.lifecycle.functions}=={"Helper","OnTick"}
    assert ir.orders[0].event=="OnTick"

def test_ir_never_promotes_unresolved_else_as_unconditional_order():
    src='void OnTick(){ if(x) Print("x"); else trade.Buy(1); }'
    ir=build_strategy_ir(parse_mql_text(src),src)
    assert "branch_semantics_unresolved:OnTick" in ir.blockers
    assert ir.conversion_status=="BLOCKED"
