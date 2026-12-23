import numpy as np

def max_drawdown(equity):
    a=np.asarray(equity,dtype=float)
    if not len(a): return 0.0
    peak=np.maximum.accumulate(a)
    return float(np.max((peak-a)/np.where(peak==0,1,peak)))

def cvar(values,alpha=.95):
    a=np.asarray(values,dtype=float)
    if not len(a): return 0.0
    q=np.quantile(a,1-alpha)
    tail=a[a<=q]
    return float(tail.mean()) if len(tail) else float(q)

def monte_carlo_trade_sequence(pnls,runs=1000,seed=310421):
    a=np.asarray(pnls,dtype=float)
    if not len(a): return {}
    rng=np.random.default_rng(seed); finals=[]; mdds=[]
    for _ in range(runs):
        s=rng.permutation(a); eq=np.r_[0,np.cumsum(s)]
        finals.append(eq[-1]); mdds.append(max_drawdown(eq-eq.min()+1.0))
    return {"runs":runs,"final_p05":float(np.quantile(finals,.05)),"final_median":float(np.median(finals)),
            "mdd_p95":float(np.quantile(mdds,.95))}
