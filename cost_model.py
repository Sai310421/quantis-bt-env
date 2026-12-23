"""Phase 6 explicit Exness cost contract. Missing inputs block PASS."""
from dataclasses import dataclass,asdict
@dataclass(frozen=True)
class CostModel:
    commission_per_lot_side:float|None=None
    slippage_price:float|None=None
    swap_long_per_lot_day:float|None=None
    swap_short_per_lot_day:float|None=None
    cashback_per_lot_side:float|None=None
    spread_source:str="RAW_BIDASK_NATIVE"
def validate_cost_model(c):
 d=asdict(c);missing=[k for k in ("commission_per_lot_side","slippage_price","swap_long_per_lot_day","swap_short_per_lot_day","cashback_per_lot_side") if d[k] is None]
 return {"ready":not missing,"missing":missing,"model":d}