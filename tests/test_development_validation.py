from datetime import datetime, timezone, timedelta
import pytest
from development_validation import execute_development_validation
from validation_gate import validate_wfa, validate_oos

def setup():
    def date(i):
        return f"2026-01-{i:02d}T00:00:00Z"
    events = [{"time":date(i),"signal":i} for i in range(1,9)]
    folds = [([date(1),date(3)],[date(3),date(4)]),
             ([date(2),date(4)],[date(4),date(5)])]
    identity = {k:"a"*64 for k in ("source_sha256","strategy_ir_sha256","generated_strategy_sha256","catalog_sha256","cost_model_sha256")}
    ticks = iter([datetime(2026,2,1,tzinfo=timezone.utc)+timedelta(seconds=i) for i in range(4)])
    return dict(run_id="dev",identity=identity,events=events,folds=folds,
                oos_window=[date(5),date(9)],candidates=[{"q":1},{"q":2}],
                clock=lambda: next(ticks).isoformat())

def test_isolated_selection_then_oos_and_no_formal_promotion(tmp_path):
    calls=[]
    def run(events,params):
        calls.append([e["signal"] for e in events])
        return [{"entry_time":events[0]["time"],"exit_time":events[-1]["time"],"pnl":params["q"]}]
    x=execute_development_validation(tmp_path,runner=run,**setup())
    assert calls == [[1,2],[1,2],[3],[2,3],[2,3],[4],[5,6,7,8]]
    assert x["wfa"]["selected_params"]=={"q":2}
    assert x["wfa"]["status"]==x["oos"]["status"]=="DEVELOPMENT_COMPLETE"
    assert x["completed"]==7 and x["formal_acceptance"] is False
    with pytest.raises(ValueError,match="wfa_scope_invalid"):
        validate_wfa(tmp_path,x["wfa_reference"],"dev")
    with pytest.raises(ValueError,match="wfa_not_verified"):
        validate_oos(tmp_path,x["oos_reference"],"dev",x["wfa"])
    with pytest.raises(ValueError,match="fresh_evidence_directory"):
        execute_development_validation(tmp_path,runner=run,**setup())

def test_no_runner_on_leaking_plan(tmp_path):
    args=setup()
    args["folds"][0][1][1]=args["oos_window"][1]
    with pytest.raises(ValueError,match="temporal_leakage"):
        execute_development_validation(tmp_path,runner=lambda *_: pytest.fail("runner called"),**args)

def test_rejects_trade_outside_window(tmp_path):
    with pytest.raises(ValueError,match="trade_outside_window"):
        execute_development_validation(tmp_path,runner=lambda *_:[{"entry_time":"2026-01-08T00:00:00Z","exit_time":"2026-01-08T00:00:00Z","pnl":1}],**setup())

def test_resume_reuses_hash_verified_windows_and_lock(tmp_path):
    calls=[]
    args=setup()
    def run(events,params):
        calls.append([e["signal"] for e in events])
        if len(calls)==3:raise RuntimeError("interrupted")
        return [{"entry_time":events[0]["time"],"exit_time":events[-1]["time"],"pnl":params["q"]}]
    with pytest.raises(RuntimeError,match="interrupted"):
        execute_development_validation(tmp_path,runner=run,**args)
    assert calls==[[1,2],[1,2],[3]]
    lock=(tmp_path/"oos_lock.json").read_bytes()
    calls.clear()
    def finish(events,params):
        calls.append([e["signal"] for e in events])
        return [{"entry_time":events[0]["time"],"exit_time":events[-1]["time"],"pnl":params["q"]}]
    x=execute_development_validation(tmp_path,runner=finish,resume=True,**args)
    assert calls==[[3],[2,3],[2,3],[4],[5,6,7,8]]
    assert (tmp_path/"oos_lock.json").read_bytes()==lock
    assert x["completed"]==7
    (tmp_path/"fold_0_candidate_0.json").write_text("{}")
    with pytest.raises(ValueError,match="sha256_mismatch"):
        execute_development_validation(tmp_path,runner=finish,resume=True,**args)
