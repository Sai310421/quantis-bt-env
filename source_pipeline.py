"""QUANTIS source-to-backtest orchestration.
Phase 1 parses source; Phase 2 builds typed Strategy IR; Phase 3 compiles it for Nautilus.
"""
from pathlib import Path
import json
from mql_parser import parse_mql_file
from ir_builder import build_strategy_ir
from strategy_ir import StrategyIR
from pine_ir_builder import build_pine_strategy_ir

def analyze_source(path:str)->StrategyIR:
    p=Path(path)
    if p.suffix.lower()==".pine":
        return build_pine_strategy_ir(p.read_text(encoding="utf-8",errors="ignore"))
    if p.suffix.lower() not in (".mq5",".mq4"):
        ir=StrategyIR(source_type={".py":"python"}.get(p.suffix.lower(),"unknown"))
        ir.unsupported=["semantic_parser_not_implemented"]
        ir.blockers=["semantic_parser_not_implemented"]
        ir.conversion_status="BLOCKED"
        return ir
    return build_strategy_ir(parse_mql_file(path), p.read_text(encoding="utf-8",errors="ignore"))

def source_pipeline(path:str,costs=None,validation=None):
    ir=analyze_source(path)
    phase3_ready=ir.conversion_status=="STRUCTURALLY_VALID" and not ir.blockers
    return {
      "status":"IR_READY_FOR_NAUTILUS_COMPILER" if phase3_ready else "IR_BLOCKED",
      "source":path,
      "ir":ir.dict(),
      "phase1_parser":"COMPLETE",
      "phase2_strategy_ir":"COMPLETE",
      "phase3_nautilus_compiler":"PENDING",
      "data_resolution":"PENDING",
      "primary_engine":"NautilusTrader",
      "reference_engine":"quantis_bt",
      "cost_model":costs or {},
      "validation_plan":validation or {"wfa":True,"oos":True,"monte_carlo":True},
      "warning":"IR structural validity is not execution fidelity. No BT/PASS is valid before Phase 3+."
    }

if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument("source");args=ap.parse_args()
    print(json.dumps(source_pipeline(args.source),indent=2,ensure_ascii=False))
