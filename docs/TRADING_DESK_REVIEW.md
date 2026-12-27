# QUANTIS Trading Desk review (research-only)

This supplements the existing source-to-Nautilus pipeline instead of replacing it:

- 01 Orca/BoA coordinates evidence; Obsidian holds specs and research conclusions.
- 02 Existing OHLC and direct Raw Bid/Ask Tick research routes remain separate. The execution/entry-validation route must use Raw Bid/Ask, never OHLC fallback.
- 03 Candidate hypotheses remain in edge_research/edge_handoff; no automatic order.
- 04 `desk_review.ewma_asof` uses only completed prior sessions.
- 05 Existing QUANTIS/Nautilus evaluation.json remains the source of validation results.
- 06 All registered attempts (including failed ones) count in a family-wise error screen. Each completed trial uses aligned daily net equity returns, a Bartlett Newey-West standard error and one-sided Bonferroni adjusted normal p-value. No candidate if statistics are undefined, fewer than the declared sample floors, cost missing, or result integrity invalid.
- 07 Select at most one screened candidate per strategy; capped inverse EWMA volatility weights, correlation connected-component budget, perfect-positive-correlation EWMA stress and cash. This is **not** an exact equal-risk-contribution optimizer and does not calculate lots or leverage.
- 08 No mutation of existing MT5 risk guard, order engine or account.
- 09 Order intent/fill reconciliation uses stable intent IDs, same strategy revision, capital basis and quantity unit. Does not send or retry orders.
- 10 Paired daily drift and fill differences; missing sessions/orders/status/volume mismatches HOLD. A negative HAC z below -2 advises review/reduction, never automatically changes exposure.

## Entry point

After **separate validation-only Raw Tick** runs have emitted `evaluation.json`:

```sh
python desk_review.py --plan evidence/desk_plan.json --ledger evidence/desk_attempts.json \
  --artifact-root evidence --asof 2026-04-02 --output reports/desk_review.json
```

Optionally add `--audit-manifest evidence/audit_manifest.json` with hashes of paired expected and observed logs. Without these the audit explicitly stays HOLD. The output is machine-readable for Orca, BoA and Obsidian. **All outputs contain execution_approved=false, never_order=true, production_fidelity=UNAPPROVED.** No live orders or account access. Existing production qualification and final MT5 Strategy Tester trade-by-trade parity remain unchanged.

### Plan (pre-register and retain immutable hash before trials)
```json
{
  "schema": "QUANTIS_DESK_PLAN_V1",
  "registered_utc": "2026-12-01T00:00:00Z",
  "validation_sessions": ["all sorted unique UTC trading dates in actual validation cohort"],
  "session_close_utc": {"each declared session": "exact scheduled mark timestamp in UTC"},
  "reserved_oos_start": "2026-04-02",
  "min_days": 60,
  "min_trades": 100,
  "family_alpha": 0.05,
  "hac_lag": 5,
  "trials": [
    {"trial_id":"t1","strategy_id":"s1","config_path":"configs/t1.json","config_sha256":"actual 64 lowercase hex"}
  ]
}
```
Declare actual sessions, not the placeholder. Use the same data/time basis for all strategies and include every parameter/strategy attempt in the family; a revised plan is a new family and cannot erase the old one. Reserved OOS dates must be strictly later than validation dates. A genuine untouched OOS lock and independent verification require external immutable run timestamps and evidence; a JSON declaration alone is not proof. The screen **does not consume OOS results**. 60 days/100 trades are research floors, not evidence of sufficient statistical power.

### Ledger
`plan_sha256` = real hash of the above plan. `attempts` has exactly one record per declared trial, each with trial_id, config_sha256, started_utc, finished_utc, status. For FAILED include reason and failure_evidence {path, sha256}; for COMPLETE include:
```json
{"evaluation":{"path":"runs/t1/evaluation.json","sha256":"actual hash",
 "run_id":"immutable run id","price_basis":"RAW_BIDASK","ohlc_fallback":false,
 "equity_net_of_costs":true,"cashback_included":false,"cost_complete":true}}
```
Actual config/evaluation/failure files are hash-checked; mismatches, duplicates and unknown attempts block. A configuration hash must be embedded in the evaluation artifact by the runner, not invented after execution.

### Existing QUANTIS artifact adapter contract
`quantis_e2e.finalize(run, out_dir)` preserves run metadata in evaluation.json. Runtime exporter must supply actual trial_config_sha256, data.kind=RAW_BIDASK, data.ohlc_fallback=false, equity_net_of_costs=true, cost_complete=true, cost_model.rebates_in_performance=false (or nested model), swap_gate.ready=true **only when actually proven**, raw_event_count, engine, source/IR/generated strategy SHA256, run_id, initial_balance, initial_equity_utc, initial_positions_flat=true, total_cost and complete equity/trades. Do not synthesize these fields from historical uncertified runs. Equity must be consistently net of commissions, swap, spread/fill and slippage, with UTC timestamps and an exact closing mark at each predeclared session_close_utc timestamp (not merely an intraday observation). The initial equity timestamp and flat boundary must be real, preceding the first closing mark. Calendar/mark schedules are venue-specific and cannot be inferred from calendar days. The adapter validates that every trade entry and exit is inside validation sessions; no reserved OOS rows allowed. Explicit zero-trade result is not statistically eligible. Existing missing runtime provenance stays BLOCKED; this gate does not validate actual catalog bytes or certify the costs itself.

### Audit manifest and log contract
Manifest: expected and actual file references (path, sha256), sessions (sorted UTC dates), optional hac_lag and min_days (>=30).
Each log:
- strategy_revision (identical frozen strategy ID), capital_basis_id (identical normalization), return_basis=DAILY_EQUITY_RETURN, net_of_costs=true, cashback_included=false.
- daily: [{session, return}], every observed session including explicit flat days; missing data is not zero.
- orders: one final aggregate row per stable intent_id (partial fills aggregated by a transaction journal): session, status (FILLED/PARTIAL/REJECTED/CANCELLED), filled_qty, qty_unit, symbol, side, fill_price (volume-weighted fill for filled orders), fill_time (documented consistent aggregate UTC), cost_rate, slippage_rate, latency_ms. Unfilled rows use 0 quantity, null fill fields. cost_rate and slippage_rate are normalized fractions of the same capital basis; do not double count spread or slippage embedded in actual fills.
- For comparison export planned intent IDs in both model and observed journals; do not use price/time similarity to guess IDs. Strip private account IDs, tickets and secrets from artifacts. Store them locally, not in public repos.

Paired price deltas are adverse-signed and in native symbol units, never aggregated across assets. Daily net differences are paired and serial-dependence adjusted. Positive correlation risk is conservatively capped; cash is intentional. No guarantee under regime shift, nonstationarity, heavy tails, sparse trades, covariance instability, or invalid standard errors. Bonferroni controls family error under dependence **if** individual p-values are valid; HAC normal approximation requires adequate observations. Bootstrap/OOS/Monte Carlo and hard MT5 risk guards remain required.

## Tests
```sh
python -m unittest discover -s tests -p 'test_desk_review.py' -v
```
Fixtures are synthetic only. An actual full end-to-end Raw Tick run and real paired MT5/demo logs have not been run by this extension. No user trading records are stored here.
