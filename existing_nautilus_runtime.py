"""Bridge QUANTIS IR to the proven Sai310421/xauusd-data Nautilus Raw Bid/Ask runtime."""
from dataclasses import dataclass

@dataclass(frozen=True)
class ExistingNautilusRuntime:
    repository: str = "Sai310421/xauusd-data"
    nautilus_version: str = "1.230.0"
    catalog_path: str = "catalog/raw_bidask"
    cache_key: str = "raw-bidask-duka-6sym-2026-07-27-30d-v2"
    guard: str = "research/raw_bidask_catalog_guard.py"
    reference_workflow: str = ".github/workflows/g75-tsugi-causal-rawtick-bt.yml"

RUNTIME=ExistingNautilusRuntime()

def validate_ir_for_runtime(ir):
    errors=[]
    if not ir.symbols: errors.append("symbol_not_resolved")
    if not ir.timeframes: errors.append("timeframe_not_resolved")
    if ir.unsupported: errors.append("unsupported_source_constructs")
    return {"ready":not errors,"errors":errors,"runtime":RUNTIME.__dict__}

def execution_contract(ir):
    gate=validate_ir_for_runtime(ir)
    if not gate["ready"]: return {"status":"BLOCKED",**gate}
    return {
      "status":"IR_READY_FOR_ADAPTER",
      "runtime":RUNTIME.__dict__,
      "required_data":{"symbols":ir.symbols,"timeframes":ir.timeframes,"type":"QuoteTick","bid_ask":True},
      "next_gate":"semantic_ir_to_nautilus_strategy"
    }
