"""Phase 6 Exness XAUUSD cost contract.
Cashback/rebates are deliberately excluded from strategy performance and all acceptance metrics.
"""
from dataclasses import dataclass,asdict
@dataclass(frozen=True)
class CostModel:
    commission_per_lot_side:float=12.0
    slippage_mode:str="SIMULATED_FILL_MINUS_TRIGGER_TOUCH"
    swap_mode:str="ACTUAL_HOLDING_TIME"
    spread_source:str="RAW_BIDASK_NATIVE"
    rebates_in_performance:bool=False
def validate_cost_model(c=CostModel()):
    d=asdict(c);missing=[k for k,v in d.items() if v is None]
    return {"ready":not missing,"missing":missing,"model":d,
            "commission_per_lot_side":d["commission_per_lot_side"],
            "rebates_in_performance":False}
def trade_cost(qty,sides=2,c=CostModel(),swap=0.0,slippage=0.0):
    commission=qty*sides*c.commission_per_lot_side
    return {"commission":commission,"slippage":slippage,"swap":swap,
            "rebate_applied":0.0,"net":commission+slippage+swap}
