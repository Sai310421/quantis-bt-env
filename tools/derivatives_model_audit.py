"""Deterministic independent numerical comparison; speed only vs quadrature locally."""
import json
import math
import time
from scipy.integrate import quad
from derivatives_risk import OptionSpec, Market, european

def direct(o,m):
    t,s,k,v=m.time_years,m.underlying,o.strike,m.vol
    drift=0 if o.underlying_type=="FUTURE" else m.rate-m.dividend_yield
    def integrand(z):
        final=s*math.exp((drift-.5*v*v)*t+v*math.sqrt(t)*z)
        return max(0.,(1 if o.right=="CALL" else -1)*(final-k))*math.exp(-z*z/2)/math.sqrt(2*math.pi)
    threshold=(math.log(k/s)-(drift-.5*v*v)*t)/(v*math.sqrt(t))
    return math.exp(-m.rate*t)*quad(integrand,-12,12,points=[threshold] if -12<threshold<12 else None,epsabs=1e-10)[0]

def main():
    cases=[]
    for typ in ("FUTURE","SPOT"):
        for right in ("CALL","PUT"):
            o=OptionSpec("synthetic-opt","synthetic-under",typ,right,"EUROPEAN",100.,20.,"USD",
                         "2028-01-01T00:00:00Z","PREMIUM_PAID","CASH","synthetic")
            for s in (70.,90.,100.,110.,140.):
                for vol in (.12,.25,.60):
                    for t in (.03,.5,1.5):
                        cases.append((o,Market(s,vol,.04,.02 if typ=="SPOT" else 0.,t)))
    a=time.perf_counter();x=[european(o,m) for o,m in cases];t1=time.perf_counter()-a
    a=time.perf_counter();y=[direct(o,m) for o,m in cases];t2=time.perf_counter()-a
    error=max(abs(v-w) for v,w in zip(x,y))
    print(json.dumps({"kind":"SYNTHETIC_MODEL_COMPARISON","n":len(x),"max_abs_error_quote_units":error,
                      "analytic_ms":t1*1000,"integration_ms":t2*1000,"execution_approved":False}))
    if error>1e-8:raise SystemExit(1)
if __name__=="__main__":main()
