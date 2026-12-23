from control_flow import extract_control_flow

def test_guards_loops_and_copybuffer():
    s=r'''
    void OnTick(){
      if(rangeMode && price < level){
        for(int k=1;k<=3;k++){
          trade.BuyLimit(Lots,level-k*step,_Symbol,0,level);
        }
      }
      if(CopyBuffer(h,0,1,2,a)!=2){ return; }
      if(trend){ trade.PositionClose(_Symbol); }
    }'''
    c=extract_control_flow(s)
    buy=next(x for x in c.actions if x.api=="BuyLimit")
    assert buy.guards==["rangeMode && price < level"]
    assert buy.loop.startswith("for(")
    close=next(x for x in c.actions if x.api=="PositionClose")
    assert close.guards==["trend"]
    assert c.copy_buffers[0]["closed_bar"] is True
    assert "path_sensitive_early_return:OnTick" in c.blockers

def test_unbraced_single_statement_is_preserved():
    c=extract_control_flow('void OnTick(){ if(x) trade.Buy(1); }')
    buy=next(x for x in c.actions if x.api=="Buy")
    assert buy.guards==["x"]
    assert not any(x.startswith("unresolved_unbraced_control_flow") for x in c.blockers)
