"""Account-specific dated cost evidence. No public/current rates substituted for history."""
import math
from evidence_gate import read_json

def check(ok,reason):
    if not ok: raise ValueError(reason)

def finite(x):return type(x) in (int,float) and math.isfinite(x)
def timestamp(x):return type(x) is int and x>0
def near(x,y):return finite(x) and math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-7)

def cover(intervals,start,end,key):
    check(isinstance(intervals,list) and bool(intervals),"missing_"+key)
    cursor=start
    for row in intervals:
        a,b=row["start_ns"],row["end_ns"]
        check(timestamp(a) and timestamp(b) and a==cursor and a<b<=end,"gap_overlap_"+key)
        check(finite(row[key]) and row[key]>=0,"invalid_"+key)
        if key=="leverage":check(row[key]>=1,"invalid_leverage")
        check(bool(row.get("source_reference")),"missing_rate_source")
        cursor=b
    check(cursor==end,"incomplete_"+key)

def lookup(rows,ns,key):
    for row in rows:
        if row["start_ns"]<=ns<row["end_ns"]:return row[key]
    raise ValueError("rate_not_covered:"+key)

def verify_broker_costs(run,root,reference,trusted_sha256):
    check(bool(trusted_sha256) and isinstance(reference,dict) and reference.get("sha256")==trusted_sha256,"independent_broker_profile_required")
    p=read_json(root,reference)
    check(p.get("schema")=="broker-historical-cost/1" and p.get("broker")=="EXNESS" and p.get("symbol")==run.get("symbol") and p.get("account_type") and p.get("account_currency")=="USD","broker_profile_identity_mismatch")
    check(p.get("rebates_in_performance") is False and p.get("unit")=="USD_PER_LOT" and p.get("rollover_inventory_complete") is True,"broker_profile_policy_incomplete")
    start,end=p["start_ns"],p["end_ns"]
    covered=run["covered_interval"]
    check(timestamp(start) and timestamp(end) and start<=covered["first_ts_ns"]<=covered["last_ts_ns"]<end,"broker_profile_interval_gap")
    comm=p["commission_intervals"];margin=p["margin_intervals"]
    cover(comm,start,end,"commission_per_lot_side");cover(margin,start,end,"leverage")
    roll=p["rollovers"];previous=start-1
    for r in roll:
        t=r["time_ns"]
        check(timestamp(t) and start<=t<end and t>previous and finite(r["long_charge_usd_per_lot"]) and finite(r["short_charge_usd_per_lot"]) and bool(r.get("source_reference")),"invalid_rollover_inventory")
        previous=t
    check(run.get("cost_basis")=="FILL_PNL_INCLUDES_SPREAD_AND_SLIPPAGE;EXPLICIT_COMMISSION_AND_SWAP","cost_basis_missing")
    check(run.get("cost_model",{}).get("rebates_in_performance") is False,"rebate_policy_invalid")
    units=run.get("units_per_lot");check(finite(units) and units>0,"units_invalid")
    total=0.0
    for t in run["trades"]:
        a,b=t["entry_time"],t["exit_time"];qty=t["qty"];side=t["side"].upper()
        check(timestamp(a) and timestamp(b) and start<=a<=b<end and finite(qty) and qty>0 and side in ("LONG","SHORT"),"trade_cost_identity_invalid")
        check(finite(t["entry"]) and finite(t["exit"]) and t["entry"]>0 and t["exit"]>0 and finite(t["slippage"]),"fill_cost_missing")
        expected_comm=qty*(lookup(comm,a,"commission_per_lot_side")+lookup(comm,b,"commission_per_lot_side"))
        check(not any(r["time_ns"] in (a,b) for r in roll),"rollover_fill_order_ambiguous")
        expected_swap=qty*sum(r[side.lower()+"_charge_usd_per_lot"] for r in roll if a<r["time_ns"]<b)
        gross=(t["exit"]-t["entry"])*qty*units*(1 if side=="LONG" else -1)
        check(near(t["commission"],expected_comm),"commission_reconciliation_failed")
        check(near(t["swap"],expected_swap),"swap_reconciliation_failed")
        check(near(t["gross_pnl"],gross) and near(t["pnl"],gross-expected_comm-expected_swap),"fill_pnl_reconciliation_failed")
        total+=expected_comm+expected_swap
    check(near(run["total_cost"],total),"total_explicit_cost_reconciliation_failed")
    # Dated HMR schedule coverage is not proof that the runtime applied it.
    # Separate runtime attestation remains mandatory.
    return {"status":"DATED_COST_LEDGER_RECONCILED","trade_count":len(run["trades"]),"explicit_cost_usd":total,"profile_sha256":trusted_sha256,
            "margin_schedule_covered":True,"runtime_margin_application_certified":False}
