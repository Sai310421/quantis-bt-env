"""A narrow, exact MQL single-position lowering, not a generic MQL interpreter.

Supported: isolated-account long market entry on ASK <= Entry, exit on
BID >= Exit, using literal input defaults and the current chart instrument.
The whole comment-stripped source must match; extra code is not ignored.
Nautilus fills remain a simulation; MT5 parity is not claimed.
"""
import re, math
from mql_parser import strip_comments
from semantic_compiler import CompileError

PROFILE="SIMPLE_POSITION_QUOTE_V1"
NUM=r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
GRAMMAR=re.compile(
    r'\s*(?:\#property\s+strict\s*)?\#include\s*<Trade/Trade\.mqh>\s*'
    r'CTrade\s+trade\s*;\s*'
    r'input\s+double\s+Lots\s*=\s*(?P<lots>'+NUM+r')\s*;\s*'
    r'input\s+double\s+Entry\s*=\s*(?P<entry>'+NUM+r')\s*;\s*'
    r'input\s+double\s+Exit\s*=\s*(?P<exit>'+NUM+r')\s*;\s*'
    r'void\s+OnTick\s*\(\s*\)\s*\{\s*'
    r'if\s*\(\s*PositionsTotal\s*\(\s*\)\s*==\s*0\s*&&\s*'
    r'SymbolInfoDouble\s*\(\s*_Symbol\s*,\s*SYMBOL_ASK\s*\)\s*<=\s*Entry\s*\)\s*'
    r'\{\s*trade\.Buy\s*\(\s*Lots\s*,\s*_Symbol\s*\)\s*;\s*\}\s*'
    r'else\s+if\s*\(\s*PositionsTotal\s*\(\s*\)\s*>\s*0\s*&&\s*'
    r'SymbolInfoDouble\s*\(\s*_Symbol\s*,\s*SYMBOL_BID\s*\)\s*>=\s*Exit\s*\)\s*'
    r'\{\s*trade\.PositionClose\s*\(\s*_Symbol\s*\)\s*;\s*\}\s*\}\s*'
)

def match_simple_position(ir):
    if ir.source_type!="mql5" or not ir.raw_source or ir.unsupported or ir.dependencies.external:
        return None
    m=GRAMMAR.fullmatch(strip_comments(ir.raw_source))
    if not m:return None
    defaults={k:float(v) for k,v in m.groupdict().items()}
    if not all(math.isfinite(v) and v>0 for v in defaults.values()) or defaults["exit"]<=defaults["entry"]:
        return None
    if [o.api for o in ir.orders]!=["Buy"] or "PositionClose" not in ir.state.position_apis:
        return None
    return defaults

def generate_simple_position_source(ir,class_name="GeneratedStrategy"):
    defaults=match_simple_position(ir)
    if defaults is None:raise CompileError("simple_position_source_not_exactly_supported")
    if class_name!="GeneratedStrategy":raise CompileError("unsupported_class_name")
    return f"""# QUANTIS {PROFILE}. Isolated account only; actual MT5 parity unverified.
from math import isfinite
from nautilus_trader.trading.strategy import Strategy
from nautilus_trader.trading.config import StrategyConfig
from nautilus_trader.model.identifiers import InstrumentId
from nautilus_trader.model.enums import OrderSide
class GeneratedConfig(StrategyConfig, frozen=True):
    instrument_id: InstrumentId
    units_per_lot: float
class GeneratedStrategy(Strategy):
    def __init__(self,config,params=None):
        super().__init__(config)
        p=params or {{}}
        if set(p)-{{"Lots","Entry","Exit"}}:raise ValueError("unknown_parameter")
        self.lots=float(p.get("Lots",{defaults['lots']!r}))
        self.entry=float(p.get("Entry",{defaults['entry']!r}))
        self.exit=float(p.get("Exit",{defaults['exit']!r}))
        if not all(isfinite(x) and x>0 for x in (self.lots,self.entry,self.exit,config.units_per_lot)) or self.exit<=self.entry:
            raise ValueError("invalid_parameter")
        self.pending=False
        self.audit={{"ticks":0,"orders_submitted":0,"fills":0}}
        self.fill_ledger=[]
    def on_start(self):
        self.instrument=self.cache.instrument(self.config.instrument_id)
        if self.instrument is None:raise RuntimeError("instrument_not_found")
        self.subscribe_quote_ticks(self.config.instrument_id)
    def on_quote_tick(self,t):
        self.audit["ticks"]+=1
        ps=list(self.cache.positions_open())
        if any(p.strategy_id!=self.id or p.instrument_id!=self.config.instrument_id for p in ps) or len(ps)>1:
            raise RuntimeError("isolated_account_required")
        if self.pending:return
        if not ps and float(t.ask_price)<=self.entry:
            units=self.instrument.make_qty(self.lots*self.config.units_per_lot)
            self.pending=True
            self.audit["orders_submitted"]+=1
            self.submit_order(self.order_factory.market(instrument_id=self.config.instrument_id,order_side=OrderSide.BUY,quantity=units))
        elif ps and float(t.bid_price)>=self.exit:
            self.pending=True
            self.audit["orders_submitted"]+=1
            self.close_position(ps[0])
    def on_order_filled(self,event):
        self.audit["fills"]+=1
        self.fill_ledger.append({{"side":str(event.order_side),"price":float(event.last_px),"units":float(event.last_qty),"time":int(event.ts_event)}})
        order=self.cache.order(event.client_order_id)
        if order is None:raise RuntimeError("filled_order_missing")
        self.pending=not order.is_closed
    def on_order_rejected(self,event):
        raise RuntimeError("order_rejected")
    def on_order_canceled(self,event):
        raise RuntimeError("order_canceled")
    def on_order_denied(self,event):
        raise RuntimeError("order_denied")
"""
