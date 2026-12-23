#property strict
#property version "1.00"
#include <Trade/Trade.mqh>
CTrade trade;
// Acceptance fixture copied from the user-provided G75 research source.
// The complete original remains external; this fixture preserves the critical Phase-5 semantics.
input long ParentMagicNumber=2026100503;
input long PursuitMagicNumber=751701;
input double PursuitLot=0.01;
input double TriggerDistance=0.12;
input double AddDistance=0.025;
input double ReversalDistance=0.20;
input int MaxPursuitLayers=10;
struct PursuitState { bool triggered; bool done; int direction; int layers; double anchor_price; double last_add_price; double best_price; };
PursuitState S;
bool SendPursuitLayer(const int dir,const string comment){
 trade.SetExpertMagicNumber(PursuitMagicNumber);
 return (dir>0)?trade.Buy(PursuitLot,_Symbol,0,0,0,comment):trade.Sell(PursuitLot,_Symbol,0,0,0,comment);
}
void CloseAllPursuit(){
 for(int i=PositionsTotal()-1;i>=0;--i){
   ulong ticket=PositionGetTicket(i);
   if(ticket==0 || !PositionSelectByTicket(ticket)) continue;
   if((long)PositionGetInteger(POSITION_MAGIC)!=PursuitMagicNumber) continue;
   trade.PositionClose(ticket);
 }
}
void ProcessG75Pursuit(){
 MqlTick tick; if(!SymbolInfoTick(_Symbol,tick)) return;
 double px=(S.direction>0?tick.ask:tick.bid);
 double mark=(S.direction>0?tick.bid:tick.ask);
 if(!S.triggered){
   bool trigger=(S.direction>0?px-S.anchor_price>=TriggerDistance:S.anchor_price-px>=TriggerDistance);
   if(!trigger)return;
   if(SendPursuitLayer(S.direction,"G75_PURSUIT_TRIGGER")){S.triggered=true;S.last_add_price=px;S.best_price=mark;S.layers=1;}
   return;
 }
 if(S.direction>0)S.best_price=MathMax(S.best_price,mark);else S.best_price=MathMin(S.best_price,mark);
 bool reversal_hit=(S.direction>0?(S.best_price-tick.bid>=ReversalDistance):(tick.ask-S.best_price>=ReversalDistance));
 if(reversal_hit){CloseAllPursuit();S.done=true;S.layers=0;return;}
 while(S.layers<MaxPursuitLayers){
   double required_price=S.last_add_price+S.direction*AddDistance;
   bool crossed=(S.direction>0?px>=required_price:px<=required_price);
   if(!crossed)break;
   if(!SendPursuitLayer(S.direction,"G75_PURSUIT_ADD"))break;
   S.last_add_price=required_price;S.layers++;
 }
}
int OnInit(){return INIT_FAILED;}
void OnTick(){ProcessG75Pursuit();}
