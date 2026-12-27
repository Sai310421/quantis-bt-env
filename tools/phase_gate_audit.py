"""Static phase-gate audit for accepted QUANTIS source path."""
from pathlib import Path
import json,re,sys

ROOT=Path(__file__).resolve().parents[1]
FILES=[
 "mql_parser.py","ir_builder.py","control_flow.py","semantic_compiler.py",
 "gold_dip_harvest_lowering.py","runtime_bridge.py","registered_data.py",
 "cost_model.py","quantis_e2e.py","evidence_gate.py","quote_audit.py","validation_gate.py","acceptance_attestation.py","master_catalog_gate.py",".github/workflows/phase9-e2e.yml",
]
FORBIDDEN={
 "gold_dip_harvest_lowering.py":[
   r'ACTUAL_FILL_MINUS_TRIGGER_TOUCH',
   r'\*q\*100\.0',
   r'_rsi\(c\[:-1\],self\.rp\);r0=_rsi\(c\[:-2\],self\.rp\)',
   r'_atr\(h\[:-1\],l\[:-1\],c\[:-1\],self\.ap\)',
 ],
 "quantis_e2e.py":[r'oos_locked_before_selection'],
 "cost_model.py":[r'RAW_FILL_MINUS_TOUCH'],
 ".github/workflows/phase9-e2e.yml":[r'xauusd-raw-bidask-20260225-90d-'],
}
def main():
 errors=[]
 for rel in FILES:
  p=ROOT/rel
  if not p.exists():errors.append(f"missing:{rel}");continue
  s=p.read_text(encoding="utf-8")
  for pat in FORBIDDEN.get(rel,[]):
   if re.search(pat,s):errors.append(f"forbidden:{rel}:{pat}")
 ac=json.loads((ROOT/"acceptance_contract.json").read_text())
 required={"mae_price","mfe_price","holding_time_sec","daily_pnl","weekly_pnl","monthly_pnl","daily_return","weekly_return","monthly_return"}
 missing=required-set(ac["required_metrics"])
 if missing:errors.append("acceptance_metrics_missing:"+",".join(sorted(missing)))
 if ac.get("phase_gate_contract")!="docs/PHASE_GATE_CONTRACT.md":errors.append("phase_gate_contract_not_bound")
 if ac.get("final_pass",{}).get("zero_new_defects_required") is not True:errors.append("zero_new_defects_gate_missing")
 for k in ("units_per_lot_missing_blocks_pass","less_than_90_observed_trading_days_blocks_pass","reference_oracle_cannot_be_primary_evidence","independent_quote_inventory_required","hash_bound_validation_evidence_required","independent_acceptance_attestation_required","independent_market_open_hour_inventory_required"):
  if ac.get("fail_closed",{}).get(k) is not True:errors.append("fail_closed_missing:"+k)
 if ac.get("rebates_in_performance") is not False or "cashback" in ac.get("required_costs",[]):errors.append("cashback_policy_conflict")
 if errors:
  print("\n".join(errors));return 1
 print("PHASE_GATE_STATIC_AUDIT_PASS");return 0
if __name__=="__main__":raise SystemExit(main())
