from pathlib import Path
from mql_parser import parse_mql_text
from ir_builder import build_strategy_ir
from gold_dip_harvest_lowering import validate_gold_dip_harvest_ir,generate_gold_dip_harvest_source

def test_gdh_shape_contract():
    src='''double g=0;
int Survey(double &lowest,double &profit){ for(int i=0;i<PositionsTotal();i++){ PositionGetTicket(i); } return 0; }
void CloseAll(){ for(int i=0;i<PositionsTotal();i++){ if(PositionSelectByTicket(PositionGetTicket(i))) PositionClose(i); } }
void OnTick(){ double a[2]; CopyBuffer(h1,0,1,2,a); CopyBuffer(h2,0,1,2,a); CopyBuffer(h3,0,1,2,a);
double x=SymbolInfoDouble(_Symbol,SYMBOL_ASK); double y=AccountInfoDouble(ACCOUNT_EQUITY); iTime(_Symbol,_Period,0);
double l=0,p=0; Survey(l,p); if(p>0) CloseAll(); trade.Buy(0.01,_Symbol); }'''
    ir=build_strategy_ir(parse_mql_text(src),src)
    ir.blockers.append("path_sensitive_early_return:OnTick")
    assert validate_gold_dip_harvest_ir(ir)==[]
    c=generate_gold_dip_harvest_source(ir)
    assert c["ready_for_parity_runtime"] and c["path_sensitive"]
