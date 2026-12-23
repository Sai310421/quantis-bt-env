from g75_semantic_adapter import recognize,generate,G75AdapterError
def sample():
 return '''input long ParentMagicNumber=2026100503; input long PursuitMagicNumber=751701;
 input double PursuitLot=0.01; input double TriggerDistance=0.12; input double AddDistance=0.025;
 input double ReversalDistance=0.20; input int MaxPursuitLayers=10;
 void ReadParentState(){} void CountPursuitPositions(){} void SendPursuitLayer(){}
 void CloseAllPursuit(){} void ProcessG75Pursuit(){SymbolInfoTick(_Symbol,t); int x=POSITION_MAGIC; int y=POSITION_TIME_MSC;}
 int OnInit(){return INIT_FAILED;}'''
def test_recognizes_g75_contract():
 p=recognize(sample());assert p["trigger"]=="0.12";assert p["ab_hedge_execution"] is False
def test_generates_state_machine_not_direct_intent():
 s=generate(sample());assert "while self.layers<self.MAX_LAYERS" in s;assert "_parent" in s;assert "_close_pursuit" in s
