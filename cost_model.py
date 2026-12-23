"""Phase 6 Exness XAUUSD cost contract used by the accepted zero-spread account profile."""
from dataclasses import dataclass,asdict
@dataclass(frozen=True)
class CostModel:
    commission_per_lot_side:float=12.0
    cashback_per_lot_side:float=2.0
    slippage_mode:str="RAW_FILL_MINUS_TOUCH"
    swap_mode:str="ACTUAL_HOLDING_TIME"
    spread_source:str="RAW_BIDASK_NATIVE"
def validate_cost_model(c=CostModel()):
 d=asdict(c);missing=[k for k,v in d.items() if v is None]
 return {"ready":not missing,"missing":missing,"model":d,"net_commission_per_lot_side":d["commission_per_lot_side"]-d["cashback_per_lot_side"]}
def trade_cost(qty,sides=2,c=CostModel(),swap=0.0,slippage=0.0):
 commission=qty*sides*c.commission_per_lot_side;cashback=qty*sides*c.cashback_per_lot_side
 return {"commission":commission,"cashback":cashback,"slippage":slippage,"swap":swap,"net":commission-cashback+slippage+swap}