"""QUANTIS phases 5-8 post-run evidence, validation, metrics and dashboard."""
import json, math, hashlib, uuid
from pathlib import Path
import numpy as np
import pandas as pd

def ratio(n,d,name):
    if abs(d)<1e-12:return {"value":"INF" if n>0 else None,"reason":name+"_denominator_zero"}
    return {"value":float(n/d),"reason":None}

def metrics(trades,equity,initial=1000.0,total_cost=0.0):
    t=pd.DataFrame(trades); e=pd.DataFrame(equity)
    if t.empty:raise ValueError("zero_trades")
    if e.empty or not math.isfinite(initial) or initial<=0:raise ValueError("invalid_equity_initial")
    if not np.isfinite(t.pnl.astype(float)).all() or not np.isfinite(e.equity.astype(float)).all():
        raise ValueError("nonfinite_metrics_input")
    t=t.assign(_chronology=pd.to_datetime(t.exit_time,utc=True)).sort_values("_chronology",kind="stable").drop(columns="_chronology").reset_index(drop=True)
    e=e.assign(_chronology=pd.to_datetime(e.time,utc=True)).sort_values("_chronology",kind="stable").drop(columns="_chronology").reset_index(drop=True)
    p=t.pnl.astype(float);wins=p[p>0].sum();losses=-p[p<0].sum();ts=pd.to_datetime(t.exit_time,utc=True);entry_ts=pd.to_datetime(t.entry_time,utc=True) if "entry_time" in t else None
    daily=pd.Series(p.values,index=ts).resample("1D").sum();weekly=pd.Series(p.values,index=ts).resample("W").sum();monthly=pd.Series(p.values,index=ts).resample("ME").sum()
    eq=e.equity.astype(float).to_numpy();eq=np.r_[initial,eq];peak=np.maximum.accumulate(eq);dd=(peak-eq)/peak;mdd=float(dd.max());mdd_usd=float((peak-eq).max())
    eqs=pd.Series(e.equity.astype(float).values,index=pd.to_datetime(e.time,utc=True)).sort_index()
    day_eq=eqs.resample("1D").last().dropna();week_eq=eqs.resample("W").last().dropna();month_eq=eqs.resample("ME").last().dropna()
    def returns(series):
        values=np.r_[initial,series.to_numpy(dtype=float)]
        # Returns with zero/nonpositive starting equity are undefined.
        valid=values[:-1]>0
        return pd.Series((values[1:][valid]-values[:-1][valid])/values[:-1][valid])
    dr=returns(day_eq);wr_ret=returns(week_eq);mr_ret=returns(month_eq)
    sd=dr.std(ddof=1);ds=float(np.sqrt(np.mean(np.minimum(dr,0)**2))) if len(dr) else 0.0
    wr=float((p>0).mean());aw=float(p[p>0].mean()) if (p>0).any() else 0.;al=abs(float(p[p<0].mean())) if (p<0).any() else 0.
    lossrun=best=0
    for x in p: lossrun=lossrun+1 if x<0 else 0;best=max(best,lossrun)
    q=np.quantile(p,.05)
    return {"net_pnl":float(p.sum()),"max_dd":mdd,"pf":ratio(wins,losses,"pf"),"rf":ratio(float(p.sum()),mdd_usd,"rf"),
      "win_rate":wr,"sharpe":float(dr.mean()/sd*math.sqrt(252)) if len(dr)>1 and sd>0 else None,
      "sortino":float(dr.mean()/ds*math.sqrt(252)) if len(dr)>1 and ds>0 else None,"kelly_f":wr-(1-wr)/(aw/al) if aw>0 and al>0 else None,
      "avg_r":float(t.r.dropna().mean()) if "r" in t and t.r.notna().any() else None,"total_trades":int(len(t)),
      "daily_entries":float(pd.Series(1,index=entry_ts).resample("1D").sum().mean()),"weekly_entries":float(pd.Series(1,index=entry_ts).resample("W").sum().mean()),
      "monthly_entries":float(pd.Series(1,index=entry_ts).resample("ME").sum().mean()),"trades_per_week":float(pd.Series(1,index=entry_ts).resample("W").sum().mean()),
      "avg_lots":float(t.qty.mean()) if "qty" in t else None,"daily_pnl":float(daily.mean()),"weekly_pnl":float(weekly.mean()),"monthly_pnl":float(monthly.mean()),"daily_return":float(dr.mean()) if len(dr) else None,"weekly_return":float(wr_ret.mean()) if len(wr_ret) else None,"monthly_return":float(mr_ret.mean()) if len(mr_ret) else None,
      "green_months":int((monthly>0).sum()),"max_consecutive_losses":best,"cost_pct":100*total_cost/wins if wins>0 else None,"cost_pct_basis":"TOTAL_COST_OVER_GROSS_PROFIT",
      "mae_price":float(t.mae_price.dropna().mean()) if "mae_price" in t and t.mae_price.notna().any() else None,"mfe_price":float(t.mfe_price.dropna().mean()) if "mfe_price" in t and t.mfe_price.notna().any() else None,"excursion_unit":"PRICE" if "mae_price" in t and "mfe_price" in t else None,"expectancy":float(p.mean()),
      "cvar":float(p[p<=q].mean()),"holding_time_sec":float((pd.to_datetime(t.exit_time,utc=True)-pd.to_datetime(t.entry_time,utc=True)).dt.total_seconds().mean()) if "entry_time" in t else None}

def wfa(trades,folds=4,selection_provenance=None,*,evidence_root=None,run_id=None):
    from validation_gate import validate_wfa
    try:
        return validate_wfa(evidence_root,selection_provenance,run_id)
    except (ValueError,TypeError,KeyError,OSError,OverflowError) as exc:
        return {"status":"BLOCKED","reason":"wfa_evidence_invalid:"+str(exc),"folds":[]}

def oos(trades,f=.2,lock_manifest=None,*,evidence_root=None,run_id=None,wfa_result=None):
    from validation_gate import validate_oos
    try:
        return validate_oos(evidence_root,lock_manifest,run_id,wfa_result or {})
    except (ValueError,TypeError,KeyError,OSError,OverflowError) as exc:
        return {"status":"BLOCKED","reason":"oos_evidence_invalid:"+str(exc),"n":0}

def mc(trades,runs=1000,seed=310421,block_size=None,*,initial_balance=1000.0):
    p=np.array([x["pnl"] for x in trades],float)
    n=len(p)
    if not n:return {"status":"INSUFFICIENT"}
    if not np.isfinite(p).all() or type(runs) is not int or not 1<=runs<=100000 or type(seed) is not int or seed<0 or not math.isfinite(initial_balance) or initial_balance<=0:
        raise ValueError("invalid_monte_carlo_input")
    if block_size is not None and (type(block_size) is not int or not 1<=block_size<=n):
        raise ValueError("invalid_monte_carlo_block")
    rng=np.random.default_rng(seed);final=[];dds=[];relative=[]
    b=block_size if block_size is not None else max(1,round(n**(1/3)))
    method="MOVING_BLOCK_BOOTSTRAP" if n>=8 and b>1 else "IID_TRADE_BOOTSTRAP"
    for _ in range(runs):
        if method=="MOVING_BLOCK_BOOTSTRAP":
            starts=rng.integers(0,n,size=int(np.ceil(n/b)))
            s=np.concatenate([np.take(p,np.arange(st,st+b)%n) for st in starts])[:n]
        else:s=rng.choice(p,size=n,replace=True)
        eq=np.r_[initial_balance,initial_balance+np.cumsum(s)];peak=np.maximum.accumulate(eq);final.append(eq[-1]-initial_balance);dds.append(float((peak-eq).max()));relative.append(float(((peak-eq)/peak).max()))
    return {"status":"COMPLETE","method":method,"block_size":b if method=="MOVING_BLOCK_BOOTSTRAP" else None,"runs":runs,"seed":seed,"final_p05":float(np.quantile(final,.05)),"final_median":float(np.median(final)),"drawdown_p95_usd":float(np.quantile(dds,.95)),"drawdown_p95_fraction":float(np.quantile(relative,.95)),"initial_balance":initial_balance,"block_boundary":"CIRCULAR" if method=="MOVING_BLOCK_BOOTSTRAP" else None}

def dashboard(run,path):
    import matplotlib.pyplot as plt
    e=pd.DataFrame(run["equity"]);e=e.assign(_chronology=pd.to_datetime(e.time,utc=True)).sort_values("_chronology",kind="stable");t=pd.DataFrame(run["trades"]);m=run["metrics"];fig=plt.figure(figsize=(14,9));gs=fig.add_gridspec(3,2,height_ratios=[2,1,1.2])
    ax=fig.add_subplot(gs[0,:]);ax.plot(pd.to_datetime(e.time),e.equity);ax.set_title("QUANTIS | automated NQ + gold | "+run["symbol"]+" | Net P&L $%.2f | Green Months %s"%(m["net_pnl"],m["green_months"]))
    d=pd.Series(t.pnl.values,index=pd.to_datetime(t.exit_time,utc=True)).resample("1D").sum();a=fig.add_subplot(gs[1,0]);a.bar(d.index,d.values);a.set_title("DAILY P&L")
    eq=np.r_[run.get("initial_balance",1000),e.equity.astype(float).to_numpy()];peak=np.maximum.accumulate(eq);dd=((peak-eq)/peak)[1:];a=fig.add_subplot(gs[1,1]);a.plot(pd.to_datetime(e.time),dd*100);a.set_title("DRAWDOWN %")
    a=fig.add_subplot(gs[2,:]);a.axis("off");keys=["win_rate","pf","rf","sharpe","sortino","kelly_f","avg_r","total_trades","trades_per_week","avg_lots","daily_return","weekly_return","monthly_return","monthly_pnl","max_dd","max_consecutive_losses","cost_pct","mae_price","mfe_price","expectancy","cvar"]
    a.text(.01,.95,"\n".join(k+": "+str(m.get(k)) for k in keys[:9]),va="top",family="monospace");a.text(.5,.95,"\n".join(k+": "+str(m.get(k)) for k in keys[9:]),va="top",family="monospace");fig.suptitle(str(run["run_id"]),fontsize=9);fig.tight_layout();fig.savefig(path,dpi=140);plt.close(fig)

def finalize(run,out_dir,*,evidence_root=None,attestation_reference=None,trusted_attestation_sha256=None,trusted_broker_profile_sha256=None):
    out=Path(out_dir);out.mkdir(parents=True,exist_ok=True)
    run.setdefault("run_id","quantis-"+uuid.uuid4().hex)
    run["metrics"]=metrics(run["trades"],run["equity"],run.get("initial_balance",1000),run.get("total_cost",0));run["wfa"]=wfa(run["trades"],selection_provenance=run.get("selection_provenance"),evidence_root=evidence_root,run_id=run["run_id"]);run["oos"]=oos(run["trades"],lock_manifest=run.get("oos_lock_manifest"),evidence_root=evidence_root,run_id=run["run_id"],wfa_result=run["wfa"]);run["monte_carlo"]=mc(run["trades"],initial_balance=run.get("initial_balance",1000))
    reasons=[]
    for x in ("wfa","oos","monte_carlo"):
        if run[x]["status"]!="COMPLETE":reasons.append(x+"_incomplete")
    for k in ("mae_price","mfe_price"):
        if run["metrics"].get(k) is None:reasons.append(k+"_missing")
    required_evidence=("source_sha256","strategy_ir_sha256","generated_strategy_sha256","raw_event_count","engine","engine_version","cost_model","catalog_identity","covered_interval","order_count","fill_count","conversion_fidelity","units_per_lot","trade_count","symbol","timeframe")
    for k in required_evidence:
        if not run.get(k):reasons.append(k+"_missing")
    if run.get("catalog_certification",{}).get("status")!="CERTIFIED" or run.get("catalog_certification",{}).get("independent_quote_scan") is not True or run.get("catalog_certification",{}).get("source_archive_digest_verified") is not True or not run.get("catalog_certification",{}).get("verified_open_hour_count"):reasons.append("catalog_certification_missing")
    # Research mirrors may provide useful diagnostic runs but cannot be promoted.
    # These checks are separate from the last-stage MT5 trade-by-trade comparison.
    if run.get("research_mode") is True:reasons.append("research_mode_not_certified")
    if run.get("raw_data_fidelity_blockers"):reasons.append("raw_data_fidelity_blocked")
    assumptions=run.get("execution_assumptions",{})
    if assumptions.get("high_margin_requirements_modelled") is not True:
        reasons.append("margin_fidelity_not_verified")
    if assumptions.get("risk_engine_bypass") is not False:
        reasons.append("risk_engine_bypassed")
    if run.get("conversion_blockers"):reasons.append("conversion_blockers_present")
    if run.get("conversion_fidelity") != 1.0:reasons.append("conversion_fidelity_not_full")
    if run.get("engine")!="NautilusTrader BacktestEngine":
        reasons.append("primary_engine_not_nautilus")
    if not (isinstance(run.get("raw_event_count"),int) and run["raw_event_count"]>0):
        reasons.append("raw_event_count_invalid")
    if not run.get("catalog_identity"):reasons.append("catalog_identity_missing")

    from broker_cost_gate import verify_broker_costs
    run.pop("broker_cost_reconciliation",None)
    try:
        run["broker_cost_reconciliation"]=verify_broker_costs(run,evidence_root,run.get("broker_profile_reference"),trusted_broker_profile_sha256)
    except (ValueError,TypeError,KeyError,OSError,AttributeError) as exc:
        reasons.append("broker_cost_evidence_invalid:"+str(exc))
    if run.get("swap_gate",{}).get("ready") is not True:reasons.append("swap_schedule_required")
    if run.get("observed_trading_days",0)<90:reasons.append("insufficient_observed_trading_days")
    if run.get("trade_count")!=len(run.get("trades",[])):reasons.append("trade_count_mismatch")
    if run.get("trade_count",len(run.get("trades",[])))<=0:reasons.append("zero_trades")
    if run.get("order_count",0)<run.get("trade_count",0):reasons.append("order_trade_count_inconsistent")
    if run.get("fill_count",0)<run.get("trade_count",0)*2:reasons.append("fill_trade_count_inconsistent")
    # A local postprocessor cannot authenticate prior CI receipt timing or independently
    # certify a broker's market data. Product approval must be a separate verifier.
    from acceptance_attestation import verify_internal_attestation
    try:
        verify_internal_attestation(run,evidence_root,attestation_reference,trusted_attestation_sha256)
    except (ValueError,TypeError,KeyError,OSError) as exc:
        reasons.append("independent_attestation_invalid:"+str(exc))
    contract=json.loads((Path(__file__).parent/"acceptance_contract.json").read_text())
    for key in contract["required_metrics"]:
        if key not in run["metrics"] or run["metrics"][key] is None:
            reasons.append("metric_missing_or_undefined:"+key)
    from evidence_gate import read_evidence
    for key in ("source_sha256","strategy_ir_sha256","generated_strategy_sha256"):
        try:
            ref=run.get("execution_evidence",{}).get(key)
            read_evidence(evidence_root,ref)
            if ref["sha256"]!=run.get(key):raise ValueError("digest mismatch")
        except (ValueError,TypeError,KeyError,OSError):reasons.append("unverified_evidence:"+key)
    run["evaluation"]={"decision":"HOLD" if reasons else "PASS","reasons":sorted(set(reasons)),"scope":"INTERNAL_PIPELINE_ONLY","production_fidelity":"NOT_APPROVED_PENDING_FINAL_MT5"}
    dashboard_path=out/"dashboard.png";dashboard(run,dashboard_path)
    run["dashboard"]={"run_id":run["run_id"],"sha256":hashlib.sha256(dashboard_path.read_bytes()).hexdigest(),"path":"dashboard.png"}
    (out/"evaluation.json").write_text(json.dumps(run,indent=2,default=str),encoding="utf-8");return run