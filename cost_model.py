"""Phase 6 Exness XAUUSD cost contract.
Cashback/rebates are deliberately excluded from strategy performance and all acceptance metrics.
"""
from dataclasses import dataclass,asdict
import math
@dataclass(frozen=True)
class CostModel:
    commission_per_lot_side:float=12.0
    slippage_mode:str="SIMULATED_FILL_MINUS_TRIGGER_TOUCH"
    swap_mode:str="ACTUAL_HOLDING_TIME"
    spread_source:str="RAW_BIDASK_NATIVE"
    rebates_in_performance:bool=False
def validate_cost_model(c=CostModel()):
    d=asdict(c);missing=[k for k,v in d.items() if v is None]
    if not isinstance(c.commission_per_lot_side,(int,float)) or not math.isfinite(c.commission_per_lot_side) or c.commission_per_lot_side<0:missing.append("commission_invalid")
    if c.rebates_in_performance is not False:missing.append("rebates_must_be_excluded")
    if c.slippage_mode!="SIMULATED_FILL_MINUS_TRIGGER_TOUCH":missing.append("slippage_policy_invalid")
    if c.swap_mode!="ACTUAL_HOLDING_TIME":missing.append("swap_policy_invalid")
    if c.spread_source!="RAW_BIDASK_NATIVE":missing.append("spread_source_invalid")
    return {"ready":not missing,"scope":"MODEL_CONFIGURATION_ONLY","missing":missing,"model":d,
            "commission_per_lot_side":d["commission_per_lot_side"],
            "rebates_in_performance":False}
def trade_cost(qty,sides=2,c=CostModel(),swap=0.0,slippage=0.0):
    if not validate_cost_model(c)["ready"]:raise ValueError("invalid_cost_model")
    if not all(math.isfinite(x) for x in (qty,swap,slippage)) or qty<=0 or type(sides) is not int or sides<=0:raise ValueError("invalid_trade_cost_inputs")
    commission=qty*sides*c.commission_per_lot_side
    return {"commission":commission,"slippage":slippage,"swap":swap,
            "rebate_applied":0.0,"net":commission+slippage+swap}
