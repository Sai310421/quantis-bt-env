import unittest, math, json, tempfile
from dataclasses import replace,asdict
from pathlib import Path
from scipy.integrate import quad
from derivatives_risk import *
from derivatives_review import main

AT="2026-01-01T00:00:00Z"
EXP="2026-06-01T00:00:00Z"
def F(root="NQ",cid="NQM6",last=EXP):
    m,t,c,_=FUTURE_ROOTS[root]
    return FutureSpec(cid,root,m,t,c,EXP,last,"synthetic test")
def O(right="CALL",style="EUROPEAN",under="FUTURE"):
    return OptionSpec("opt","NQM6" if under=="FUTURE" else "SPOT1",under,right,style,100.,20.,"USD",
                      "2026-04-01T00:00:00Z","PREMIUM_PAID","PHYSICAL","synthetic test")
def M(**updates):
    return replace(Market(105.,.25,.04,0.,.5),**updates)
def fee():return Fees(1.0,.5,.25,.25,0)
def Q(cid,bid,ask,time=AT):return Quote(cid,bid,ask,time,"synthetic test","USD")

def independent_integral(o,m):
    """Direct risk-neutral discounted payoff integration, independent of closed form."""
    t,s,k,v=m.time_years,m.underlying,o.strike,m.vol
    drift=0 if o.underlying_type=="FUTURE" else m.rate-m.dividend_yield
    def integrand(z):
        final=s*math.exp((drift-.5*v*v)*t+v*math.sqrt(t)*z)
        return max(0.,(1 if o.right=="CALL" else -1)*(final-k))*math.exp(-z*z/2)/math.sqrt(2*math.pi)
    threshold=(math.log(k/s)-(drift-.5*v*v)*t)/(v*math.sqrt(t))
    return math.exp(-m.rate*t)*quad(integrand,-12,12,points=[threshold] if -12<threshold<12 else None,epsabs=1e-10)[0]

def portfolio():
    o=O(); f=F()
    tau=(stamp(o.expiry_utc)-stamp(AT)).total_seconds()/(365*86400)
    px=european(o,M(time_years=tau))
    return {"asof":AT,"account_currency":"USD","max_age_seconds":60,"max_quote_skew_seconds":2,
            "futures":[asdict(f)],"options":[asdict(o)],
            "quotes":[asdict(Q("NQM6",104.75,105.25)),asdict(Q("opt",px-.01,px+.01))],
            "positions":[{"position_id":"f","contract_id":f.contract_id,"signed_qty":1},
                         {"position_id":"o","contract_id":o.contract_id,"signed_qty":2,"rate":.04}],
            "scenarios":{"down":{"calendar_days":0,"underlying_point_shocks":{"NQM6":-10},
                                 "vol_point_shocks":{"NQM6":5},"rate_bp_shock":10}}}

class DerivativesTests(unittest.TestCase):
    def test_cme_ticks(self):
        self.assertEqual([F(x,x+"M6").tick_value for x in ("NQ","MNQ","GC","MGC")],[5.,.5,10.,1.])
    def test_root_not_contract(self):
        with self.assertRaises(ValueError):F("NQ","NQ")
    def test_wrong_multiplier(self):
        with self.assertRaises(ValueError):replace(F(),multiplier=2)
    def test_linear_pnl(self):
        self.assertEqual(futures_pnl(F(),1,20000.,20001.),20.)
        self.assertEqual(futures_pnl(F(),-2,20000.,20001.),-40.)
    def test_off_tick(self):
        with self.assertRaises(ValueError):futures_pnl(F(),1,20000.1,20001.)
    def test_fractional_contract(self):
        with self.assertRaises(ValueError):futures_pnl(F(),.5,20000.,20001.)
    def test_settlement_non_tick(self):
        self.assertAlmostEqual(futures_mark_pnl(F(),1,100.,100.1),2.)
    def test_cost_gross_not_net(self):
        c=Fees(1,.5,.25,.25,2.)
        self.assertAlmostEqual(c.per_fill(-2,100,20),4.8)
        self.assertAlmostEqual(t_cost(2,4000),.8)
    def test_no_rebate(self):
        with self.assertRaises(ValueError):Fees(-1,0,0,0)
    def test_roll_gap_not_pnl(self):
        f=F();n=replace(f,contract_id="NQU6",expiry_utc="2026-09-01T00:00:00Z",last_trade_utc="2026-09-01T00:00:00Z")
        x=roll_cost(f,n,1,100,101,120,fee(),fee(),AT)
        self.assertEqual(x["roll_net"],16);self.assertEqual(x["new_basis"],120)
        self.assertEqual(x["cross_contract_gap_not_pnl"],19)
    def test_replay(self):
        f=F();es=[]
        for id,k,t,p,q in [("1","FILL",AT,100,2),("2","SETTLEMENT","2026-01-02T00:00:00Z",101,None),
                          ("3","FILL","2026-01-03T00:00:00Z",102,-1),("4","FILL","2026-01-03T00:00:01Z",103,-1)]:
            es.append({"event_id":id,"kind":k,"time_utc":t,"price":p,"signed_qty":q,"contract_id":f.contract_id})
        r=replay_futures(f,es,fee())
        self.assertEqual(r["open_contracts"],0);self.assertEqual(r["cash_net_fees"],92.)
        self.assertEqual(r["fees"],8.)
    def test_replay_duplicate(self):
        x={"event_id":"a","kind":"FILL","price":100,"signed_qty":1,"time_utc":AT,"contract_id":"NQM6"}
        with self.assertRaises(ValueError):replay_futures(F(),[x,x],fee())
    def test_replay_expired_fill(self):
        x={"event_id":"a","kind":"FILL","price":100,"signed_qty":1,"time_utc":"2026-07-01T00:00:00Z","contract_id":"NQM6"}
        with self.assertRaises(ValueError):replay_futures(F(),[x],fee())
    def test_black76_integral(self):
        for r in ("CALL","PUT"):
            for s in (80.,100.,105.,130.):
                o=O(r);m=M(underlying=s)
                self.assertAlmostEqual(european(o,m),independent_integral(o,m),places=9)
    def test_bsm_integral(self):
        for r in ("CALL","PUT"):
            o=O(r,under="SPOT");m=M(dividend_yield=.02)
            self.assertAlmostEqual(european(o,m),independent_integral(o,m),places=9)
    def test_parity_future(self):
        m=M();self.assertAlmostEqual(european(O(),m)-european(O("PUT"),m),
                                     math.exp(-m.rate*m.time_years)*(m.underlying-100),places=10)
    def test_parity_spot(self):
        m=M(dividend_yield=.02)
        self.assertAlmostEqual(european(O(under="SPOT"),m)-european(O("PUT",under="SPOT"),m),
                               m.underlying*math.exp(-m.dividend_yield*m.time_years)-100*math.exp(-m.rate*m.time_years),places=10)
    def test_greeks_finite_difference(self):
        for under in ("SPOT","FUTURE"):
            for right in ("CALL","PUT"):
                o=O(right,under=under);m=M(dividend_yield=.01 if under=="SPOT" else 0.)
                g=european_greeks(o,m)
                for field,key,scale,h in [("underlying","delta_per_point",1.,.001),("vol","vega_per_vol_point",.01,.00001),
                                           ("rate","rho_per_bp",.0001,.00001),("time_years","theta_per_calendar_day",-1/365,.00001)]:
                    x=getattr(m,field)
                    val=(european(o,replace(m,**{field:x+h}))-european(o,replace(m,**{field:x-h})))/(2*h)*scale
                    self.assertAlmostEqual(g[key],val,places=6)
                h=.01;gamma=(european(o,replace(m,underlying=m.underlying+h))-2*european(o,m)+european(o,replace(m,underlying=m.underlying-h)))/h**2
                self.assertAlmostEqual(g["gamma_per_point_squared"],gamma,places=6)
    def test_iv_roundtrip(self):
        for sig in (.08,.25,.6):
            o=O();m=M(vol=sig)
            self.assertAlmostEqual(implied_vol(o,m,european(o,m)),sig,places=8)
    def test_iv_arbitrage(self):
        with self.assertRaises(ValueError):implied_vol(O(),M(),200.)
    def test_expiry(self):
        self.assertEqual(european(O(),M(time_years=0)),5.)
        with self.assertRaises(ValueError):european_greeks(O(),M(time_years=0))
    def test_american(self):
        m=M(underlying=90)
        put=O("PUT",style="AMERICAN")
        self.assertGreaterEqual(american(put,m,400),european(replace(put,style="EUROPEAN"),m))
        self.assertLess(abs(american(put,m,800)-american(put,m,400)),.05)
        call=O(style="AMERICAN",under="SPOT")
        self.assertLess(abs(american(call,M(),800)-european(replace(call,style="EUROPEAN"),M())),.05)
    def test_american_iv_not_misrepresented(self):
        with self.assertRaises(ValueError):implied_vol(O(style="AMERICAN"),M(),10)
    def test_unsupported_premium(self):
        with self.assertRaises(ValueError):replace(O(),premium_style="FUTURES_STYLE")
    def test_option_pnl(self):
        self.assertEqual(option_trade_pnl(O(),-2,5,3,fee())["net"],72)
    def test_iv_chain_no_lookahead(self):
        o=O();t=(stamp(o.expiry_utc)-stamp(AT)).total_seconds()/(365*86400)
        px=european(o,M(time_years=t));chain=iv_chain([o],[Q("opt",px-.001,px+.001),Q("opt",20,21,"2026-01-01T00:00:01Z")],[Q("NQM6",104.75,105.25)],AT,.04)
        self.assertTrue(chain["complete"])
        self.assertAlmostEqual(chain["rows"][0]["mid_iv"],.25,places=8)
    def test_iv_stale(self):
        z=iv_chain([O()],[Q("opt",10,11,"2025-12-31T00:00:00Z")],[Q("NQM6",104.75,105.25)],AT,.04)
        self.assertFalse(z["complete"])
    def test_portfolio_nonlinear(self):
        x=portfolio();r=portfolio_review(x)
        self.assertFalse(r["execution_approved"]);self.assertTrue(r["never_order"])
        self.assertEqual(r["scenarios"]["down"]["positions"][0]["pnl_account"],-200)
        o=O();t=(stamp(o.expiry_utc)-stamp(AT)).total_seconds()/(365*86400)
        before=european(o,M(time_years=t));after=european(o,M(underlying=95.,vol=.30,rate=.041,time_years=t))
        self.assertAlmostEqual(r["scenarios"]["down"]["pnl_account"],-200+40*(after-before),places=7)
        self.assertTrue(r["risk_by_underlying"]["NQM6"]["complete"])
    def test_no_missing_shock(self):
        x=portfolio();x["scenarios"]["down"]["vol_point_shocks"]={}
        with self.assertRaises(ValueError):portfolio_review(x)
    def test_no_expiry_crossing(self):
        x=portfolio();x["scenarios"]["down"]["calendar_days"]=100
        with self.assertRaises(ValueError):portfolio_review(x)
    def test_fx_required(self):
        x=portfolio();x["account_currency"]="JPY"
        with self.assertRaises(KeyError):portfolio_review(x)
        x["fx_to_account"]={"USD":{"from_currency":"USD","to_currency":"JPY","rate":150,"source":"synthetic","time_utc":AT}}
        a=portfolio_review(x)
        self.assertEqual(a["scenarios"]["down"]["positions"][0]["pnl_account"],-30000.)
    def test_margin_snapshot(self):
        x=portfolio()
        x["margin_snapshot"]={"source":"synthetic","time_utc":AT,"max_age_seconds":60,"equity_account":10000,
            "currency":"USD","per_position":{"f":{"contract_id":"NQM6","signed_qty":1,"initial_per_contract_account":500,"maintenance_per_contract_account":400},
            "o":{"contract_id":"opt","signed_qty":2,"initial_per_contract_account":50,"maintenance_per_contract_account":40}}}
        a=portfolio_review(x)
        self.assertEqual(a["margin"]["initial_margin_account"],600)
        self.assertEqual(a["margin"]["maintenance_margin_account"],480)
        x["margin_snapshot"]["per_position"]["o"]["signed_qty"]=1
        with self.assertRaises(ValueError):portfolio_review(x)
    def test_cli_status(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input.json";o=Path(d)/"out.json"
            p.write_text(json.dumps(portfolio()))
            self.assertEqual(main(["--input",str(p),"--output",str(o)]),0)
            self.assertEqual(len(json.loads(o.read_text())["input_sha256"]),64)
            x=portfolio();x["quotes"][0]["time_utc"]="2026-01-01T00:00:01Z";p.write_text(json.dumps(x))
            self.assertEqual(main(["--input",str(p),"--output",str(o)]),2)
            self.assertEqual(json.loads(o.read_text())["status"],"BLOCKED")

if __name__=="__main__":unittest.main()
