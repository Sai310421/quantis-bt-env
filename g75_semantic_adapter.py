"""G75 Pursuit semantic adapter for the user-supplied research source.
This adapter is deliberately narrow: it recognizes the G75 parent->pursuit state machine and
refuses sources missing its safety/semantic anchors. A/B hedge research math remains non-trading.
"""
from __future__ import annotations
import re,hashlib
class G75AdapterError(RuntimeError): pass
REQUIRED=[
 "ParentMagicNumber","PursuitMagicNumber","TriggerDistance","AddDistance","ReversalDistance",
 "MaxPursuitLayers","ReadParentState","CountPursuitPositions","SendPursuitLayer",
 "CloseAllPursuit","ProcessG75Pursuit","SymbolInfoTick","POSITION_MAGIC","POSITION_TIME_MSC"
]
def _input(src,name,default=None):
 m=re.search(rf'input\s+\w+\s+{re.escape(name)}\s*=\s*([^;]+);',src)
 return m.group(1).strip() if m else default
def recognize(src):
 missing=[x for x in REQUIRED if x not in src]
 if missing: raise G75AdapterError("missing_semantic_anchor:"+",".join(missing))
 if "return INIT_FAILED;" not in src: raise G75AdapterError("research_fail_closed_anchor_missing")
 return {
  "adapter":"G75_PURSUIT_RESEARCH_V1","source_sha256":hashlib.sha256(src.encode()).hexdigest(),
  "parent_magic":_input(src,"ParentMagicNumber"),"pursuit_magic":_input(src,"PursuitMagicNumber"),
  "lot":_input(src,"PursuitLot"),"trigger":_input(src,"TriggerDistance"),
  "add":_input(src,"AddDistance"),"reversal":_input(src,"ReversalDistance"),
  "max_layers":_input(src,"MaxPursuitLayers"),"ab_hedge_execution":False,
  "research_copy_live_enabled":False,
  "semantics":["parent_magic_filter","weighted_parent_average","parent_direction_consistency",
   "bid_ask_directional_trigger","pursuit_only_magic","reversal_exit","multi_level_tick_add",
   "one_shot_parent","parent_gone_flatten"]
 }
def generate(src):
 p=recognize(src)
 # Generated source is a state-machine port, not generic call substitution.
 return f'''# QUANTIS G75 semantic port. Source SHA256: {p["source_sha256"]}
from nautilus_trader.trading.strategy import Strategy
from nautilus_trader.trading.config import StrategyConfig
from nautilus_trader.model.identifiers import InstrumentId
from nautilus_trader.model.enums import OrderSide
class GeneratedConfig(StrategyConfig, frozen=True):
    instrument_id: InstrumentId
class GeneratedStrategy(Strategy):
    PARENT_MAGIC={p["parent_magic"]}; PURSUIT_MAGIC={p["pursuit_magic"]}
    LOT={p["lot"]}; TRIGGER={p["trigger"]}; ADD={p["add"]}; REVERSAL={p["reversal"]}; MAX_LAYERS={p["max_layers"]}
    def __init__(self,config):
        super().__init__(config); self.instrument=None; self.reset()
    def reset(self):
        self.armed=False; self.triggered=False; self.done=False; self.direction=0; self.layers=0
        self.anchor=0.0; self.last_add=0.0; self.best=0.0; self.parent_key=None
    def on_start(self):
        self.instrument=self.cache.instrument(self.config.instrument_id)
        if self.instrument is None: raise RuntimeError("instrument_not_found")
        self.subscribe_quote_ticks(self.config.instrument_id)
    def _positions(self):
        return list(self.cache.positions_open(instrument_id=self.config.instrument_id))
    def _magic(self,p):
        # Nautilus orders/positions carry strategy/client metadata rather than MT5 magic.
        # Phase-5 runtime must inject MT5 magic in tags; absent tag => not a G75 parent.
        tags=getattr(p,"tags",None) or []
        for t in tags:
            s=str(t)
            if s.startswith("magic="):
                try:return int(s.split("=",1)[1])
                except:return None
        return None
    def _parent(self):
        ps=[p for p in self._positions() if self._magic(p)==self.PARENT_MAGIC]
        if not ps:return None
        dirs=[1 if str(p.side).endswith("LONG") else -1 for p in ps]
        if any(d!=dirs[0] for d in dirs):return {{"mixed":True}}
        qty=[float(p.quantity) for p in ps]; total=sum(qty)
        avg=sum(float(p.avg_px_open)*q for p,q in zip(ps,qty))/total
        key=min(int(getattr(p,"ts_opened",0) or 0) for p in ps)
        return {{"mixed":False,"dir":dirs[0],"avg":avg,"key":key}}
    def _pursuit(self):
        return [p for p in self._positions() if self._magic(p)==self.PURSUIT_MAGIC]
    def _close_pursuit(self):
        for p in self._pursuit(): self.close_position(p)
    def _send(self,d):
        side=OrderSide.BUY if d>0 else OrderSide.SELL
        q=self.instrument.make_qty(self.LOT)
        o=self.order_factory.market(instrument_id=self.config.instrument_id,order_side=side,quantity=q,tags=["magic="+str(self.PURSUIT_MAGIC)])
        self.submit_order(o); return True
    def on_quote_tick(self,tick):
        P=self._parent(); children=self._pursuit(); self.layers=len(children)
        if P is None:
            if children:self._close_pursuit()
            self.reset();return
        if P.get("mixed"):
            if children:self._close_pursuit()
            self.reset();return
        if self.parent_key!=P["key"]:
            if children:self._close_pursuit()
            self.reset();self.parent_key=P["key"];self.direction=P["dir"];self.anchor=P["avg"];self.armed=True
        if self.done:return
        px=float(tick.ask_price) if self.direction>0 else float(tick.bid_price)
        mark=float(tick.bid_price) if self.direction>0 else float(tick.ask_price)
        if not self.triggered:
            hit=(px-self.anchor>=self.TRIGGER) if self.direction>0 else (self.anchor-px>=self.TRIGGER)
            if not hit:return
            if self._send(self.direction):
                self.triggered=True;self.last_add=px;self.best=mark;self.layers=1
            return
        self.best=max(self.best,mark) if self.direction>0 else min(self.best,mark)
        rev=(self.best-float(tick.bid_price)>=self.REVERSAL) if self.direction>0 else (float(tick.ask_price)-self.best>=self.REVERSAL)
        if rev:
            self._close_pursuit();self.done=True;self.layers=0;return
        while self.layers<self.MAX_LAYERS:
            req=self.last_add+self.direction*self.ADD
            crossed=px>=req if self.direction>0 else px<=req
            if not crossed:break
            if not self._send(self.direction):break
            self.last_add=req;self.layers+=1
'''
