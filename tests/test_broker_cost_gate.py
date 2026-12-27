import json,hashlib
import pytest
from broker_cost_gate import verify_broker_costs

def sample(tmp_path,mode=None):
    p={"schema":"broker-historical-cost/1","broker":"EXNESS","symbol":"XAUUSD","account_type":"TEST_FIXTURE","account_currency":"USD","unit":"USD_PER_LOT","rebates_in_performance":False,"rollover_inventory_complete":True,"start_ns":10,"end_ns":100,
       "commission_intervals":[{"start_ns":10,"end_ns":100,"commission_per_lot_side":12,"source_reference":"fixture"}],
       "margin_intervals":[{"start_ns":10,"end_ns":40,"leverage":2000,"source_reference":"fixture"},{"start_ns":40,"end_ns":100,"leverage":200,"source_reference":"fixture"}],
       "rollovers":[{"time_ns":50,"long_charge_usd_per_lot":3,"short_charge_usd_per_lot":-2,"source_reference":"fixture"}]}
    run={"symbol":"XAUUSD","covered_interval":{"first_ts_ns":20,"last_ts_ns":90},"units_per_lot":100,"total_cost":.27,
         "cost_basis":"FILL_PNL_INCLUDES_SPREAD_AND_SLIPPAGE;EXPLICIT_COMMISSION_AND_SWAP","cost_model":{"rebates_in_performance":False},
         "trades":[{"entry_time":20,"exit_time":90,"qty":.01,"side":"LONG","entry":3300,"exit":3302,"slippage":.02,"gross_pnl":2,"pnl":1.73,"commission":.24,"swap":.03}]}
    if mode=="zero":run["trades"][0]["swap"]=0
    if mode=="gap":p["margin_intervals"][1]["start_ns"]=41
    if mode=="missing":p["rollover_inventory_complete"]=False
    if mode=="double":run["trades"][0]["pnl"]=1.71
    path=tmp_path/"profile.json";path.write_text(json.dumps(p));digest=hashlib.sha256(path.read_bytes()).hexdigest()
    return run,{"path":"profile.json","sha256":digest},digest

def test_dated_profile_reconciliation(tmp_path):
    run,ref,d=sample(tmp_path)
    x=verify_broker_costs(run,tmp_path,ref,d)
    assert x["status"]=="DATED_COST_LEDGER_RECONCILED" and not x["runtime_margin_application_certified"]
@pytest.mark.parametrize("mode,reason",[("zero","swap_reconciliation"),("gap","gap_overlap_leverage"),("missing","policy_incomplete"),("double","fill_pnl_reconciliation")])
def test_missing_rates_or_double_count_block(tmp_path,mode,reason):
    run,ref,d=sample(tmp_path,mode)
    with pytest.raises(ValueError,match=reason):verify_broker_costs(run,tmp_path,ref,d)
def test_self_reported_profile_not_trusted(tmp_path):
    run,ref,d=sample(tmp_path)
    with pytest.raises(ValueError,match="independent_broker_profile_required"):verify_broker_costs(run,tmp_path,ref,None)
