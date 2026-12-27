"""Research-only Trading Desk post-QUANTIS review. No order/venue APIs.

The input is immutable QUANTIS evaluation.json evidence, not a trade signal.
A plan and complete trial ledger are required before selection.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

VERSION = "1.0"
SHA = re.compile(r"[0-9a-f]{64}")
ANNUAL = 252
NEVER = {"execution_approved": False, "never_order": True, "production_fidelity": "UNAPPROVED"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(value):
    x = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(x.tzinfo is not None, "timestamp_timezone_required")
    return x.astimezone(timezone.utc)


def verified_file(root, ref):
    path = (root / ref["path"]).resolve()
    require(path.is_relative_to(root.resolve()), "artifact_outside_root")
    require(path.is_file() and SHA.fullmatch(ref["sha256"]) and sha(path) == ref["sha256"],
            "artifact_hash_mismatch")
    return path


def num(x):
    require(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x),
            "nonfinite_or_nonnumeric")
    return float(x)


def sessions(values):
    require(isinstance(values, list) and len(values) > 0, "sessions_required")
    dates = [date.fromisoformat(v) for v in values]
    require(dates == sorted(set(dates)), "sessions_not_unique_sorted")
    return values


def hac_mean(x, lag):
    """One-sided normal approximation with Bartlett Newey-West long-run variance."""
    x = np.asarray(x, dtype=float)
    require(x.ndim == 1 and np.all(np.isfinite(x)) and len(x) > lag + 1 and lag >= 0,
            "hac_sample_invalid")
    n = len(x)
    centered = x - x.mean()
    lrv = float(centered @ centered / n)
    for k in range(1, lag + 1):
        lrv += 2 * (1 - k / (lag + 1)) * float(centered[k:] @ centered[:-k] / n)
    if lrv <= 1e-24:
        return {"mean": float(x.mean()), "se": None, "z": None, "p_one_sided": None}
    se = math.sqrt(lrv / n)
    z = float(x.mean() / se)
    return {"mean": float(x.mean()), "se": se, "z": z, "p_one_sided": math.erfc(z/math.sqrt(2))/2}


def ewma_asof(returns, days, asof, decay=.94, annual=ANNUAL):
    """Use only observed sessions strictly before the as-of UTC date."""
    date.fromisoformat(asof)
    sessions(days)
    require(len(returns) == len(days) and 0 < decay < 1, "ewma_input")
    past = [num(r) for d, r in zip(days, returns) if d < asof]
    require(len(past) >= 2, "ewma_insufficient_history")
    variance = past[0] ** 2
    for r in past[1:]:
        variance = decay * variance + (1-decay) * r*r
    return math.sqrt(annual * variance)


def extract_run(run, days, closes, evidence, config_sha256):
    """Read existing QUANTIS evaluation.json. Equity is required net of all costs.
    External data/cost certificates are not invented; this is a research review.
    """
    require(run.get("run_id") == evidence["run_id"], "run_id_mismatch")
    require(run.get("trial_config_sha256") == config_sha256, "run_config_mismatch")
    data = run.get("data", {})
    require(data.get("kind") == "RAW_BIDASK" and data.get("ohlc_fallback") is False,
            "run_raw_bidask_provenance")
    require(run.get("equity_net_of_costs") is True and run.get("cost_complete") is True,
            "run_cost_contract")
    require(run.get("engine", "").lower().replace(" ", "").startswith("nautilus"), "not_nautilus")
    require(isinstance(run.get("raw_event_count"), int) and run["raw_event_count"] > 0,
            "raw_events_missing")
    require(evidence.get("price_basis") == "RAW_BIDASK" and evidence.get("ohlc_fallback") is False,
            "raw_bidask_required")
    require(evidence.get("equity_net_of_costs") is True and evidence.get("cashback_included") is False,
            "net_cost_contract_required")
    cm = run.get("cost_model") or {}
    require(cm.get("rebates_in_performance", cm.get("model", {}).get("rebates_in_performance")) is False,
            "cashback_policy_unverified")
    require(run.get("swap_gate", {}).get("ready") is True, "swap_cost_unverified")
    require(evidence.get("cost_complete") is True and num(run["total_cost"]) >= 0, "cost_incomplete")
    for k in ("source_sha256", "strategy_ir_sha256", "generated_strategy_sha256"):
        require(isinstance(run.get(k), str) and SHA.fullmatch(run[k]), k+"_missing_or_invalid")
    # Only validation sessions are supplied here. Do not extract any reserved OOS rows.
    require(isinstance(run.get("equity"), list) and isinstance(run.get("trades"), list), "run_data_missing")
    initial = num(run["initial_balance"])
    require(initial > 0, "initial_balance_invalid")
    initial_at = utc(run["initial_equity_utc"])
    require(initial_at < utc(closes[days[0]]) and run.get("initial_positions_flat") is True,
            "initial_equity_or_position_boundary")
    require(initial_at.date().isoformat() <= days[0], "initial_equity_boundary")
    last = {}
    last_times = {}
    prev = initial_at
    for row in run["equity"]:
        t = utc(row["time"])
        require(prev is None or t > prev, "equity_time_not_strict")
        prev = t
        key = t.date().isoformat()
        require(key in closes and t <= utc(closes[key]), "equity_outside_validation_sessions")
        eq = num(row["equity"])
        require(eq > 0, "nonpositive_equity")
        last[key] = eq
        last_times[key] = t
    require(set(last) == set(days) and all(last_times[d] == utc(closes[d]) for d in days),
            "equity_session_close_coverage")
    returns = []
    balance = initial
    for d in days:
        returns.append(last[d]/balance - 1)
        balance = last[d]
    trades = run["trades"]
    require(run.get("trade_count", len(trades)) == len(trades), "trade_count_mismatch")
    for row in trades:
        enter, exit = utc(row["entry_time"]), utc(row["exit_time"])
        require(initial_at <= enter <= exit and enter.date().isoformat() in closes and exit.date().isoformat() in closes
                and enter <= utc(closes[enter.date().isoformat()]) and exit <= utc(closes[exit.date().isoformat()]),
                "trade_outside_validation_sessions")
        num(row["pnl"])
    return returns, len(trades)


def judge(plan_path, ledger_path, root):
    plan, ledger = json.loads(plan_path.read_text()), json.loads(ledger_path.read_text())
    require(plan.get("schema") == "QUANTIS_DESK_PLAN_V1", "plan_schema")
    require(ledger.get("plan_sha256") == sha(plan_path), "plan_hash_mismatch")
    days = sessions(plan["validation_sessions"])
    closes = plan["session_close_utc"]
    require(set(closes) == set(days) and all(utc(closes[d]).date().isoformat()==d for d in days),
            "session_close_calendar_mismatch")
    require(date.fromisoformat(plan["reserved_oos_start"]) > date.fromisoformat(days[-1]),
            "oos_overlap")
    registered = utc(plan["registered_utc"])
    lag = plan["hac_lag"]
    require(type(lag) is int and 0 <= lag < len(days)-1, "hac_lag")
    min_days, min_trades = plan["min_days"], plan["min_trades"]
    require(type(min_days) is int and min_days >= 30 and type(min_trades) is int and min_trades >= 100,
            "minimum_sample_below_floor")
    alpha = num(plan["family_alpha"])
    require(0 < alpha <= .05, "family_alpha")
    planned = plan["trials"]
    attempts = ledger["attempts"]
    ids = [t["trial_id"] for t in planned]
    observed = [t["trial_id"] for t in attempts]
    require(len(ids) > 0 and len(ids) == len(set(ids)) and len(observed) == len(set(observed))
            and set(ids) == set(observed), "incomplete_or_duplicate_trial_ledger")
    byid = {x["trial_id"]: x for x in attempts}
    rows, series = [], {}
    seen_hash, seen_run = set(), set()
    for spec in planned:
        t = byid[spec["trial_id"]]
        require(SHA.fullmatch(spec["config_sha256"]) and spec["config_sha256"] == t["config_sha256"],
                "trial_config_mismatch")
        verified_file(root, {"path":spec["config_path"],"sha256":spec["config_sha256"]})
        require(registered <= utc(t["started_utc"]) <= utc(t["finished_utc"]), "trial_registration_order")
        row = {"trial_id": spec["trial_id"], "strategy_id": spec["strategy_id"],
               "status": "REJECTED", "reason": None}
        if t["status"] == "FAILED":
            require(bool(t.get("reason")), "failed_trial_reason_required")
            verified_file(root, t["failure_evidence"])
            row["reason"] = "FAILED: "+t["reason"]
        elif t["status"] == "COMPLETE":
            evidence = t["evaluation"]
            path = verified_file(root, evidence)
            require(evidence["sha256"] not in seen_hash and evidence["run_id"] not in seen_run,
                    "duplicate_run_evidence")
            seen_hash.add(evidence["sha256"])
            seen_run.add(evidence["run_id"])
            try:
                returns, n = extract_run(json.loads(path.read_text()), days, closes, evidence, spec["config_sha256"])
                stats = hac_mean(returns, lag)
                corrected = None if stats["p_one_sided"] is None else min(1., len(ids)*stats["p_one_sided"])
                row.update(stats, trades=n, sessions=len(days), p_bonferroni=corrected,
                           evaluation_sha256=evidence["sha256"])
                if len(days) >= min_days and n >= min_trades and stats["mean"] > 0 and corrected is not None and corrected <= alpha:
                    row.update(status="RESEARCH_CANDIDATE", reason="passed_validation_screen_only")
                    series[spec["trial_id"]] = returns
                else:
                    row["reason"] = "sample_or_corrected_significance"
            except (ValueError, KeyError, TypeError) as err:
                row["reason"] = "INVALID_RUN: "+str(err)
                row["status"] = "BLOCKED"
        else:
            raise ValueError("trial_status_unresolved")
        rows.append(row)
    # Missing/corrupt completed evidence blocks the whole family, rather than
    # quietly excluding a result before selection.
    if any(r["status"] == "BLOCKED" for r in rows):
        return {"kind":"VALIDATION_SCREEN","status":"BLOCKED","plan_sha256":sha(plan_path),
                "ledger_sha256":sha(ledger_path),"trial_count":len(ids),"trials":rows,
                "selected":{},"reason":"invalid_completed_trial_evidence",**NEVER}, {}, days
    # Bonferroni counts every registered attempt including failures. Dependence
    # among trials does not require independence; validity still depends on each p-value.
    # Best one per strategy, never select on reserved OOS.
    selected = {}
    for r in sorted(rows, key=lambda x: (x.get("p_bonferroni") if x.get("p_bonferroni") is not None else 1., x["trial_id"])):
        if r["status"] == "RESEARCH_CANDIDATE":
            selected.setdefault(r["strategy_id"], r["trial_id"])
    return {"kind": "VALIDATION_SCREEN", "status":"RESEARCH_ONLY", "plan_sha256": sha(plan_path), "ledger_sha256": sha(ledger_path),
            "trial_count": len(ids), "family_alpha": alpha, "method": "HAC_NORMAL_BONFERRONI",
            "trials": rows, "selected": selected, "reserved_oos_start": plan["reserved_oos_start"],
            "warning": "Research screen; no proof of external preregistration, cost certification, or OOS independence.", **NEVER}, series, days


def allocation(selected, series, days, asof, target_vol=.10, per_cap=.35, group_cap=.50, corr_limit=.70):
    require(all(0 < num(x) <= 1 for x in (target_vol, per_cap, group_cap, corr_limit)), "allocation_limits")
    require(days[-1] < asof, "allocation_lookahead")
    names = sorted(selected)
    if not names:
        return {"weights": {}, "cash": 1.0, "status": "NO_CANDIDATES", **NEVER}
    a = np.array([series[selected[n]] for n in names], dtype=float)
    require(np.all(np.isfinite(a)) and a.shape == (len(names), len(days)), "aligned_returns_required")
    vols = np.array([ewma_asof(r, days, asof) for r in a])
    cov = np.atleast_2d(np.cov(a, ddof=1))*ANNUAL
    require(np.all(vols > 1e-12) and np.all(np.diag(cov) > 1e-24), "zero_variance")
    corr = cov / np.sqrt(np.outer(np.diag(cov), np.diag(cov)))
    w = np.minimum((1/vols)/(1/vols).sum(), per_cap)
    # Connected components avoid evasion via chains of highly correlated strategies.
    remaining = set(range(len(names)))
    groups = []
    while remaining:
        group = {min(remaining)}
        while True:
            expanded = group | {j for j in remaining if any(corr[i,j] > corr_limit for i in group)}
            if expanded == group:
                break
            group = expanded
        remaining -= group
        ix = sorted(group)
        if len(ix) > 1 and w[ix].sum() > group_cap:
            w[ix] *= group_cap / w[ix].sum()
        groups.append(ix)
    historical_vol = math.sqrt(max(0., float(w @ cov @ w)))
    # Conservative EWMA correlation stress: perfect positive correlation.
    stressed_vol = max(historical_vol, float(w @ vols))
    if stressed_vol > target_vol:
        w *= target_vol/stressed_vol
    return {"status": "RESEARCH_RECOMMENDATION", "asof": asof,
            "weights": dict(zip(names, map(float, w))), "cash": float(max(0,1-w.sum())),
            "ewma_annual_vol": dict(zip(names, map(float, vols))),
            "aligned_correlation": corr.tolist(), "correlation_order": names,
            "groups": [[names[i] for i in ix] for ix in groups],
            "portfolio_vol": math.sqrt(max(0., float(w @ cov @ w))),
            "perfect_positive_correlation_ewma_vol": float(w @ vols),
            "target_annual_vol": target_vol, "per_cap": per_cap, "group_cap": group_cap,
            "corr_limit": corr_limit, "method": "INVERSE_EWMA_VOL_CAPPED_STRESS_SCALED", **NEVER}


def drift_audit(expected, actual, days, lag=5, min_days=30):
    """Pair normalized net daily returns and immutable order intent IDs.
    A missing day/order cannot silently become a zero-return or a matched fill.
    """
    sessions(days)
    require(min_days >= 30 and type(lag) is int and lag >= 0, "audit_parameters")
    def index(data):
        require(data.get("cashback_included") is False and data.get("net_of_costs") is True,
                "audit_cost_contract")
        require(data.get("return_basis") == "DAILY_EQUITY_RETURN" and data.get("strategy_revision"),
                "audit_basis_required")
        day = {}
        for row in data["daily"]:
            d = row["session"]
            require(d not in day and d in days, "audit_duplicate_or_extra_session")
            day[d] = num(row["return"])
        orders = {}
        for row in data["orders"]:
            k = row["intent_id"]
            require(k and k not in orders and row["session"] in days, "audit_duplicate_or_extra_intent")
            require(row["status"] in ("FILLED", "PARTIAL", "REJECTED", "CANCELLED"), "audit_order_status")
            qty, cost, slip, lag_ms = [num(row[x]) for x in ("filled_qty", "cost_rate", "slippage_rate", "latency_ms")]
            require(qty >= 0 and cost >= 0 and lag_ms >= 0, "audit_order_value")
            require(row["symbol"] and row["side"] in ("BUY","SELL") and row["qty_unit"], "audit_order_identity")
            if row["status"] in ("FILLED","PARTIAL"):
                require(qty > 0 and num(row["fill_price"])>0, "audit_fill_value")
                require(utc(row["fill_time"]).date().isoformat() in days, "audit_fill_time")
            else:
                require(qty == 0 and row.get("fill_price") is None and row.get("fill_time") is None,
                        "audit_unfilled_value")
            orders[k] = row
        return day, orders
    e, eo = index(expected)
    a, ao = index(actual)
    require(expected["strategy_revision"] == actual["strategy_revision"], "strategy_revision_mismatch")
    same_basis = expected.get("capital_basis_id") and expected.get("capital_basis_id") == actual.get("capital_basis_id")
    require(same_basis, "capital_basis_mismatch")
    missing_sessions = sorted(set(days)-set(e) | (set(days)-set(a)))
    missing = sorted(set(eo)-set(ao))
    extra = sorted(set(ao)-set(eo))
    mismatches = []
    deltas = []
    fill_diffs = []
    for k in sorted(set(eo)&set(ao)):
        x,y = eo[k],ao[k]
        if any(x[f] != y[f] for f in ("session","status","symbol","side","qty_unit")) or not math.isclose(x["filled_qty"],y["filled_qty"],rel_tol=1e-8,abs_tol=1e-10):
            mismatches.append(k)
        deltas.append([y["cost_rate"]-x["cost_rate"], y["slippage_rate"]-x["slippage_rate"], y["latency_ms"]-x["latency_ms"]])
        if k not in mismatches and x["filled_qty"] > 0:
            adverse = (1 if x["side"]=="BUY" else -1)*(y["fill_price"]-x["fill_price"])
            fill_diffs.append({"intent_id":k,"symbol":x["symbol"],"adverse_price_delta":adverse,
                               "fill_time_delta_ms":(utc(y["fill_time"])-utc(x["fill_time"])).total_seconds()*1000})
    result = {"kind":"PAIRED_EXECUTION_AUDIT", "missing_sessions": missing_sessions,
              "missing_intents": missing, "unexpected_intents": extra, "fill_mismatch_intents": mismatches,
              "matched_intents": len(deltas),"paired_fill_differences":fill_diffs, **NEVER}
    if deltas:
        result["mean_actual_minus_expected_cost_slippage_latency"] = np.mean(deltas,axis=0).tolist()
    if missing_sessions or missing or extra or mismatches or not deltas or len(days) < min_days or len(days) <= lag+1:
        return {**result,"status":"HOLD","recommendation":"RECONCILE_BEFORE_PROMOTION"}
    stats = hac_mean([a[d]-e[d] for d in days], lag)
    z = stats["z"]
    # Zero variance is not a statistical pass, even if exactly matched.
    status = "HOLD" if z is None else "DRIFT_WARNING" if z < -2 else "RESEARCH_MONITOR"
    return {**result,"status":status,"paired_daily_difference":stats,
            "recommendation":"REVIEW_REDUCE_EXPOSURE" if status=="DRIFT_WARNING" else "NO_AUTOMATIC_CHANGE"}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--ledger",type=Path,required=True)
    p.add_argument("--artifact-root",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--asof",required=True)
    p.add_argument("--audit-manifest",type=Path)
    args = p.parse_args(argv)
    report = {"schema_version":VERSION, **NEVER}
    try:
        review, series, days = judge(args.plan,args.ledger,args.artifact_root)
        report["judge"] = review
        if review["status"] == "BLOCKED":
            raise ValueError(review["reason"])
        report["allocation"] = allocation(review["selected"],series,days,args.asof)
        if args.audit_manifest:
            m = json.loads(args.audit_manifest.read_text())
            e = verified_file(args.artifact_root,m["expected"])
            a = verified_file(args.artifact_root,m["actual"])
            report["audit"] = drift_audit(json.loads(e.read_text()),json.loads(a.read_text()),
                                          m["sessions"],m.get("hac_lag",5),m.get("min_days",30))
            report["audit"].update(expected_sha256=sha(e),actual_sha256=sha(a),manifest_sha256=sha(args.audit_manifest))
        else:
            report["audit"] = {"status":"HOLD","reason":"paired_demo_or_live_logs_missing",**NEVER}
        report["status"] = "RESEARCH_ONLY"
        rc = 0
    except (ValueError, KeyError, TypeError, OSError, AttributeError, np.linalg.LinAlgError) as exc:
        report.update(status="BLOCKED", reason=str(exc))
        rc = 2
    args.output.parent.mkdir(parents=True,exist_ok=True)
    tmp = args.output.with_suffix(args.output.suffix+".tmp")
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    tmp.replace(args.output)
    print(json.dumps({"status":report["status"],"output":str(args.output),**NEVER}))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
