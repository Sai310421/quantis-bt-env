"""Bounded development WFA/OOS executor. Never an empirical acceptance path.

The runner receives only events inside its half-open window. Artifacts are
immutable, content-addressed and explicitly development-only. A production
runner must be connected separately after Stage A approval.
"""
from datetime import timedelta
from pathlib import Path
import json
from evidence_gate import canonical_sha, sha256_file, read_json
from validation_gate import timestamp, window, validate_execution, validate_wfa, validate_oos

SCOPE = "BOUNDED_DEVELOPMENT_FIXTURE"
MAX_EVENTS = 4096
MAX_WINDOWS = 8
MAX_CANDIDATES = 16
MAX_SPAN = timedelta(days=14)

def execute_development_validation(root, *, run_id, identity, events, folds,
                                   oos_window, candidates, runner, clock, resume=False):
    """Run real selection on isolated small replay windows, then untouched OOS.

    runner(window_events, params) returns a trade list. This deliberately does
    not claim a Nautilus or broker engine identity; fixture evidence cannot
    satisfy the ordinary formal validator. No input paths/catalog loaders.
    """
    root = Path(root)
    events = list(events)
    folds = list(folds)
    candidates = list(candidates)
    if not run_id or not 0 < len(events) <= MAX_EVENTS:
        raise ValueError("development_event_budget")
    if not 2 <= len(folds) <= MAX_WINDOWS or not 2 <= len(candidates) <= MAX_CANDIDATES:
        raise ValueError("development_window_or_candidate_budget")
    if len({canonical_sha(c) for c in candidates}) != len(candidates):
        raise ValueError("duplicate_candidates")
    times = [timestamp(e["time"]) for e in events]
    if times != sorted(times) or times[-1] - times[0] > MAX_SPAN:
        raise ValueError("development_event_order_or_span")
    oos = window(oos_window)
    previous = None
    for train, val in folds:
        a, b = window(train), window(val)
        if a[1] > b[0] or b[1] > oos[0] or (previous and b[0] < previous):
            raise ValueError("wfa_temporal_leakage")
        previous = b[1]
        if oos[1] - a[0] > MAX_SPAN:
            raise ValueError("development_window_span")
    root.mkdir(parents=True, exist_ok=True)
    # Checkpoint binds the complete input, not just a run label. The fixture
    # directory is not a trusted historical attestation.
    fingerprint = canonical_sha({"run_id":run_id,"identity":identity,"events":events,
                                 "folds":folds,"oos_window":oos_window,"candidates":candidates})
    checkpoint_path = root / "checkpoint.json"
    if resume:
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if checkpoint.get("fingerprint") != fingerprint or checkpoint.get("scope") != SCOPE:
            raise ValueError("checkpoint_input_mismatch")
        refs = checkpoint["references"]
        if set(p.name for p in root.iterdir()) != {"checkpoint.json", *(ref["path"] for ref in refs.values())}:
            raise ValueError("checkpoint_untracked_file")
        for ref in refs.values():
            read_json(root,ref)
    else:
        if any(root.iterdir()):
            raise ValueError("fresh_evidence_directory_required")
        refs = {}

    def write(name, value):
        path = root / (name + ".json")
        if name in refs:
            if read_json(root,refs[name]) != value:
                raise ValueError("checkpoint_record_mismatch:"+name)
            return refs[name]
        with path.open("x", encoding="utf-8") as f:
            json.dump(value, f, sort_keys=True, allow_nan=False)
        refs[name] = {"path": path.name, "sha256": sha256_file(path)}
        tmp = root / "checkpoint.tmp"
        with tmp.open("x",encoding="utf-8") as f:
            json.dump({"fingerprint":fingerprint,"scope":SCOPE,"references":refs},f,
                      sort_keys=True,allow_nan=False)
        tmp.replace(checkpoint_path)
        return refs[name]
    common = {"run_id": run_id, "identity": identity, "scope": SCOPE}
    lock = refs.get("oos_lock") or write("oos_lock", {**common, "cutoff": oos_window[0],
                             "window": oos_window, "locked_at": clock()})
    completed = 0
    total = len(folds) * (len(candidates) + 1) + 1

    def replay(name, interval, params):
        nonlocal completed
        lo, hi = window(interval)
        # Copy to prevent a candidate modifying another candidate's input.
        local = [json.loads(json.dumps(e, allow_nan=False)) for e, t in zip(events, times) if lo <= t < hi]
        if not local:
            raise ValueError("empty_replay_window:" + name)
        if name in refs:
            record = read_json(root, refs[name])
            if record["raw_event_count"] != len(local):
                raise ValueError("checkpoint_event_count_mismatch")
            trades = record["trades"]
        else:
            trades = runner(local, json.loads(json.dumps(params, allow_nan=False)))
            record = {**common, "window": interval, "params": params,
                      "engine": "DEVELOPMENT_FIXTURE", "cost_complete": False,
                      "raw_event_count": len(local), "trades": trades}
        score = validate_execution(record, run_id, (lo, hi), params, identity,
                                   development=True)
        ref = write(name, record)
        completed += 1
        print(f"DEV_VALIDATION_HEARTBEAT completed={completed}/{total} window={name} events={len(local)} trades={len(trades)}", flush=True)
        return score, ref

    results = []
    for i, (train, val) in enumerate(folds):
        scored = []
        rows = []
        for j, params in enumerate(candidates):
            score, ref = replay(f"fold_{i}_candidate_{j}", train, params)
            scored.append((-score, canonical_sha(params), params))
            rows.append({"params": params, "execution": ref})
        winner = sorted(scored, key=lambda x: x[:2])[0][2]
        _, val_ref = replay(f"fold_{i}_validation", val, winner)
        results.append({"train_window": train, "validation_window": val,
                        "candidates": rows, "selected_params": winner,
                        "validation_execution": val_ref})
    selected_at = read_json(root,refs["wfa_plan"])["selected_at"] if "wfa_plan" in refs else clock()
    plan = write("wfa_plan", {**common, "objective": "net_pnl",
                             "oos_cutoff": oos_window[0], "selected_at": selected_at,
                             "folds": results, "final_params": winner})
    w = validate_wfa(root, plan, run_id, development=True)
    # Only now may the runner receive OOS events.
    _, oos_ref = replay("oos_execution", oos_window, winner)
    receipt = write("oos_receipt", {**common, "lock_evidence": lock, "execution": oos_ref})
    result = validate_oos(root, receipt, run_id, w, development=True)
    return {"scope": SCOPE, "wfa": w, "oos": result, "wfa_reference": plan,
            "oos_reference": receipt, "completed": completed,
            "formal_acceptance": False, "production_fidelity": "NOT_APPROVED"}
