import json
import tempfile
import unittest
from pathlib import Path
from datetime import date,timedelta
import numpy as np
from desk_review import sha, judge, allocation, drift_audit, ewma_asof, hac_mean, main

class DeskTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.days=[(date(2026,1,1)+timedelta(days=i)).isoformat() for i in range(90)]
        self.asof="2026-04-02"
        self.p=self.root/"plan.json";self.l=self.root/"ledger.json"
        self.rng=np.random.default_rng(17)
        self.returns=.005+self.rng.normal(0,.002,len(self.days))
        self.config=self.write("config.json",{"test":"synthetic"})
        self.config_sha=sha(self.config)
        self.spec={"trial_id":"t1","strategy_id":"s1","config_sha256":self.config_sha,"config_path":"config.json"}
        self.plan={"schema":"QUANTIS_DESK_PLAN_V1","validation_sessions":self.days,"reserved_oos_start":self.asof,
                   "session_close_utc":{d:d+"T23:59:00Z" for d in self.days},"registered_utc":"2026-12-01T00:00:00Z","min_days":60,"min_trades":100,
                   "family_alpha":.05,"hac_lag":5,"trials":[self.spec]}
        self.run={"run_id":"r1","trial_config_sha256":self.config_sha,"engine":"NautilusTrader","raw_event_count":1000,
                  "data":{"kind":"RAW_BIDASK","ohlc_fallback":False},"equity_net_of_costs":True,"cost_complete":True,
                  "cost_model":{"rebates_in_performance":False},"swap_gate":{"ready":True},"total_cost":2.,
                  "source_sha256":"a"*64,"strategy_ir_sha256":"b"*64,"generated_strategy_sha256":"c"*64,
                  "initial_balance":1000.,"initial_equity_utc":"2026-01-01T00:00:00Z","initial_positions_flat":True,
                  "equity":[{"time":d+"T23:59:00Z","equity":float(e)} for d,e in zip(self.days,1000*np.cumprod(1+self.returns))],
                  "trades":[{"entry_time":d+"T01:00:00Z","exit_time":d+"T02:00:00Z","pnl":1.} for d in self.days for _ in range(2)]}
        self.evidence={"run_id":"r1","path":"evaluation.json","price_basis":"RAW_BIDASK","ohlc_fallback":False,
                       "equity_net_of_costs":True,"cashback_included":False,"cost_complete":True}
        self.attempt={"trial_id":"t1","config_sha256":self.config_sha,"started_utc":"2026-12-02T00:00:00Z",
                      "finished_utc":"2026-12-02T01:00:00Z","status":"COMPLETE","evaluation":self.evidence}
        self.attempts=[self.attempt]

    def tearDown(self):self.tmp.cleanup()
    def write(self,name,obj):
        p=self.root/name;p.write_text(json.dumps(obj));return p
    def prepare(self):
        self.write("evaluation.json",self.run)
        self.evidence["sha256"]=sha(self.root/"evaluation.json")
        self.write("plan.json",self.plan)
        self.write("ledger.json",{"plan_sha256":sha(self.p),"attempts":self.attempts})
    def check(self):
        self.prepare();return judge(self.p,self.l,self.root)
    def test_good_and_no_execution(self):
        j,s,d=self.check()
        self.assertEqual(j["selected"],{"s1":"t1"});self.assertFalse(j["execution_approved"])
        a=allocation(j["selected"],s,d,self.asof)
        self.assertLessEqual(a["weights"]["s1"],.35);self.assertAlmostEqual(a["cash"]+sum(a["weights"].values()),1)
    def test_all_trials_including_failed(self):
        bad=dict(self.spec,trial_id="t2",strategy_id="s2")
        self.plan["trials"].append(bad)
        f=self.write("fail.json",{"reason":"compiler error"})
        self.attempts.append(dict(self.attempt,trial_id="t2",status="FAILED",reason="compile",failure_evidence={"path":"fail.json","sha256":sha(f)}))
        j,_,_=self.check()
        self.assertEqual(j["trial_count"],2)
        self.assertAlmostEqual(j["trials"][0]["p_bonferroni"],2*j["trials"][0]["p_one_sided"])
    def test_omitted_trial_rejected(self):
        self.plan["trials"].append(dict(self.spec,trial_id="t2"))
        with self.assertRaisesRegex(ValueError,"ledger"):self.check()
    def test_duplicate_trial_rejected(self):
        self.attempts.append(self.attempt)
        with self.assertRaisesRegex(ValueError,"ledger"):self.check()
    def test_modified_artifact(self):
        self.prepare();self.write("evaluation.json",{})
        with self.assertRaisesRegex(ValueError,"hash"):judge(self.p,self.l,self.root)
    def test_modified_plan(self):
        self.prepare();self.p.write_text("{}")
        with self.assertRaisesRegex(ValueError,"hash|schema"):judge(self.p,self.l,self.root)
    def test_config_mismatch(self):
        self.run["trial_config_sha256"]="d"*64
        j,_,_=self.check();self.assertEqual(j["status"],"BLOCKED")
    def test_cost_missing(self):
        self.run["swap_gate"]={"ready":False}
        j,_,_=self.check();self.assertEqual(j["status"],"BLOCKED")
    def test_cashback_rejected(self):
        self.run["cost_model"]["rebates_in_performance"]=True
        j,_,_=self.check();self.assertEqual(j["status"],"BLOCKED")
    def test_ohlc_rejected(self):
        self.run["data"]["kind"]="OHLC"
        j,_,_=self.check();self.assertEqual(j["status"],"BLOCKED")
    def test_oos_overlap(self):
        self.plan["reserved_oos_start"]=self.days[-1]
        with self.assertRaisesRegex(ValueError,"oos_overlap"):self.check()
    def test_lookahead_run_rejected(self):
        self.run["equity"].append({"time":self.asof+"T12:00:00Z","equity":2000})
        j,_,_=self.check();self.assertEqual(j["status"],"BLOCKED")
    def test_missing_session(self):
        self.run["equity"].pop(3)
        j,_,_=self.check();self.assertEqual(j["status"],"BLOCKED")
    def test_incomplete_session_endpoint(self):
        self.run["equity"][3]["time"]=self.days[3]+"T12:00:00Z"
        j,_,_=self.check();self.assertEqual(j["status"],"BLOCKED")
    def test_initial_positions(self):
        self.run["initial_positions_flat"]=False
        j,_,_=self.check();self.assertEqual(j["status"],"BLOCKED")
    def test_constant_no_significance(self):
        self.assertIsNone(hac_mean([.01]*90,5)["z"])
    def test_ewma_no_future(self):
        before=ewma_asof([.01,.02,999],["2026-01-01","2026-01-02","2026-01-03"],"2026-01-03")
        self.assertAlmostEqual(before,ewma_asof([.01,.02,-999],["2026-01-01","2026-01-02","2026-01-03"],"2026-01-03"))
    def test_corr_group_and_stress(self):
        r=self.rng.normal(0,.02,len(self.days))
        sel={x:x for x in ("a","b","c")}
        z=allocation(sel,{x:r for x in sel},self.days,self.asof)
        self.assertLessEqual(sum(z["weights"].values()),.5+1e-12)
        self.assertLessEqual(z["perfect_positive_correlation_ewma_vol"],.1+1e-12)
        self.assertEqual(z["groups"],[["a","b","c"]])
    def test_asof_rejects_future(self):
        with self.assertRaisesRegex(ValueError,"lookahead"):allocation({"s":"t"},{"t":self.returns},self.days,self.days[-1])
    def logs(self, shift=0):
        vals=self.returns+shift+self.rng.normal(0,.0002,len(self.days))
        return {"cashback_included":False,"net_of_costs":True,"return_basis":"DAILY_EQUITY_RETURN","strategy_revision":"abc",
                "capital_basis_id":"test","daily":[{"session":d,"return":float(r)} for d,r in zip(self.days,vals)],
                "orders":[{"intent_id":"i1","session":self.days[0],"status":"FILLED","filled_qty":.01,"cost_rate":.0001,
                           "slippage_rate":.0001,"latency_ms":10,"symbol":"XAUUSD","side":"BUY","qty_unit":"LOT",
                           "fill_price":2500.,"fill_time":self.days[0]+"T00:01:00Z"}]}
    def test_drift(self):
        a=drift_audit(self.logs(),self.logs(-.002),self.days)
        self.assertEqual(a["status"],"DRIFT_WARNING");self.assertFalse(a["execution_approved"])
    def test_missing_order(self):
        x,y=self.logs(),self.logs()
        y["orders"]=[]
        self.assertEqual(drift_audit(x,y,self.days)["status"],"HOLD")
    def test_missing_day(self):
        x,y=self.logs(),self.logs()
        y["daily"].pop()
        self.assertEqual(drift_audit(x,y,self.days)["status"],"HOLD")
    def test_match_qty(self):
        x,y=self.logs(),self.logs()
        y["orders"][0]["filled_qty"]=.02
        self.assertEqual(drift_audit(x,y,self.days)["fill_mismatch_intents"],["i1"])
    def test_cli(self):
        self.prepare()
        out=self.root/"review.json"
        self.assertEqual(main(["--plan",str(self.p),"--ledger",str(self.l),"--artifact-root",str(self.root),"--asof",self.asof,"--output",str(out)]),0)
        r=json.loads(out.read_text())
        self.assertEqual(r["status"],"RESEARCH_ONLY");self.assertEqual(r["audit"]["status"],"HOLD")
        self.assertTrue(r["never_order"])
    def test_cli_blocked(self):
        self.run["cost_complete"]=False;self.prepare()
        out=self.root/"review.json"
        self.assertEqual(main(["--plan",str(self.p),"--ledger",str(self.l),"--artifact-root",str(self.root),"--asof",self.asof,"--output",str(out)]),2)
        self.assertEqual(json.loads(out.read_text())["status"],"BLOCKED")

if __name__=="__main__":unittest.main()
