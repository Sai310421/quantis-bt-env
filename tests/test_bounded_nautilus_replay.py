from datetime import datetime,timedelta,timezone
import pytest
from bounded_nautilus_replay import run_window
from development_validation import execute_development_validation
from test_simple_position_lowering import SRC
from quantis_e2e import mc,finalize

def test_actual_nautilus_wfa_oos_mc_bounded(tmp_path):
    pytest.importorskip("nautilus_trader")
    base=datetime(2026,1,1,tzinfo=timezone.utc)
    day=lambda d:(base+timedelta(days=d)).isoformat()
    events=[]
    for d in range(5):
        for i,b in enumerate((3301,3300,3299,3302,3303)):
            events.append({"scope":"SYNTHETIC_QUOTE_FIXTURE","time":(base+timedelta(days=d,seconds=i)).isoformat(),"bid":b,"ask":b+.1})
    calls=[]
    def runner(rows,params):
        result=run_window(SRC,rows,params)
        assert result["engine"]=="NautilusTrader BacktestEngine"
        assert result["raw_event_count"]==len(rows) and result["fill_count"]==2
        calls.append(result)
        return result["trades"]
    identity={k:"a"*64 for k in ("source_sha256","strategy_ir_sha256","generated_strategy_sha256","catalog_sha256","cost_model_sha256")}
    x=execute_development_validation(tmp_path,run_id="nautilus-dev",identity=identity,events=events,
        folds=[([day(0),day(1)],[day(1),day(2)]),([day(2),day(3)],[day(3),day(4)])],
        oos_window=[day(4),day(5)],candidates=[{"Lots":.01},{"Lots":.02}],
        runner=runner,clock=lambda:datetime.now(timezone.utc).isoformat())
    assert x["completed"]==7 and len(calls)==7
    assert x["wfa"]["selected_params"]=={"Lots":.02}
    assert len(calls[-1]["trades"])==1
    sim=mc(calls[-1]["trades"],runs=20,seed=7)
    assert sim["status"]=="COMPLETE" and x["formal_acceptance"] is False
    trades=calls[-1]["trades"]
    # A close-only equity fixture deliberately does not claim mark-to-market
    # completeness. Exercise the existing dashboard and HOLD path.
    report=finalize({"run_id":"nautilus-dev","symbol":"XAUUSD","trades":trades,
        "equity":[{"time":trades[0]["exit_time"],"equity":1000+trades[0]["pnl"]}],
        "research_mode":True,"selection_provenance":x["wfa_reference"],
        "oos_lock_manifest":x["oos_reference"],"initial_balance":1000},
        tmp_path/"report",evidence_root=tmp_path)
    assert report["evaluation"]["decision"]=="HOLD"
    assert report["dashboard"]["run_id"]=="nautilus-dev"
    assert (tmp_path/"report/dashboard.png").is_file()
    print("BOUNDED_NAUTILUS_WFA_OOS_MC_HEARTBEAT workers=7 ticks=35 fills=14 mc=20 FIXTURE_ONLY",flush=True)
