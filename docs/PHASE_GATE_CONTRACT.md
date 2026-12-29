# QUANTIS Phase Gate Contract v1.0

This contract prevents upstream defects from being carried into later phases. A phase is not complete merely because its implementation exists or its local unit tests pass.

## Universal phase gate
Every phase MUST pass all seven checks before the next phase can be promoted:
1. **Inventory** — all implementation, configuration, workflow, tests and evidence files owned by the phase are enumerated.
2. **Forward contract** — phase input -> processing -> output is verified.
3. **Reverse contract** — every field/semantic required by the next phase is produced with the correct type, unit and chronology.
4. **Boundary semantics** — units, timestamps, price side, quantity, data identity, hashes and fail-closed behavior are explicit.
5. **Regression** — unit and integration tests cover the phase's supported and blocked paths.
6. **Residual scan** — deprecated names, hard-coded legacy assumptions and stale workflow/cache references are absent from the accepted path.
7. **Execution evidence** — the phase output is consumed successfully by the next gate. Static files alone are not evidence.

Any failure invalidates this phase and all downstream evidence. Apply the Ralph loop from the earliest responsible phase.

## Readiness versus full historical acceptance (2026-12-30)

The phase table below defines **full acceptance exits**, not the execution
order for incomplete software. Apply the two-stage ordering in
`docs/ACCEPTANCE_CONTRACT.md` section 1.1:

| Implementation/readiness stage (A) | Allowed before the full historical BT | Empirical formal gate deferred to Stage B |
|---|---|---|
| Parsing / IR / compiler | Real-source SHA binding, fail-closed semantic coverage, fixture and differential smoke | Cross-strategy, full-data semantic and execution acceptance |
| Raw data | Original acquisition, receipt/BI5 inventory, catalog certification, 90 trading-day coverage | Historical strategy replay on the accepted catalog |
| Nautilus runtime and broker costs | Order/fill/state machine, units, spread, margin/HMR, swap/funding implementation and bounded test fixtures | 90-day execution; empirical cost, HMR and swap reconciliation |
| WFA, OOS and Monte Carlo | Window scheduler, immutable OOS lock, deterministic seed, no-lookahead regression | Genuine optimization/replay, untouched OOS and MC on real accepted trades |
| Metrics and dashboard | Calculations, schema, provenance, visual smoke tests, heartbeat/checkpoint | Real same-run dashboard, formal internal E2E and independent attestation |
| MT5 final reconciliation | Comparison specification and test harness only | Final external trade-by-trade check after internal PASS |

The Raw Bid/Ask minimum may be 89 rather than 90 only with independent source and calendar evidence; neither a partial CSV nor an unauthenticated mirror qualifies automatically.\n\nThe absence of a full historical run is **DEFERRED_BY_DESIGN**, not a failed
implementation gate, until every Stage-A readiness prerequisite has been
verified. A failed readiness test, missing certified data or unsupported
MQL semantic lowering is still a real Stage-A blocker.

The universal phase gate's seventh check (execution evidence) means
**bounded next-component consumption or fixture integration evidence in
Stage A**, and full historical data evidence only in Stage B. A static
test alone cannot certify the finished trading pipeline. Do not retroactively
reclassify Stage-A fixture/smoke evidence as Stage-B empirical acceptance.

## Phase ownership and exit gates

| Phase | Owns | Exit gate |
|---|---|---|
| 1 Specification | normative acceptance, metric definitions, completion states | machine-readable and Markdown contracts agree; no ambiguous required metric/unit |
| 2 Parser | MQL lexical/function/API/order extraction | fixtures cover multiline, same-line, controls-vs-functions, refs, unsupported APIs; no silent parse loss |
| 3 Strategy IR | typed semantics, state, control flow, helper graph | raw semantics retained; unresolved path-sensitive behavior BLOCKED; next compiler receives complete inventory |
| 3.5 Pine migration | optional Pine semantics only | repaint/lookahead/security/bar-confirmation unresolved => BLOCKED; no TradingView production dependency |
| 4 Compiler | semantic validation, dedicated lowerings, generated strategy | source semantics map causally; quantity/price-side/closed-bar chronology explicit; unsupported semantics BLOCKED |
| 5 Data/runtime | registered Raw Bid/Ask resolution and Nautilus execution | immutable SHA, catalog identity, covered interval, 90 authenticated sessions by default; 89 fully authenticated trading sessions as an explicit user-approved fallback, explicit units_per_lot, real order/fill/trade evidence |
| 6 Cost/account | spread, commission, simulated slippage, swap/funding, rebate policy | every cost has source/policy/unit; cashback excluded from performance; missing swap schedule BLOCKS affected runs |
| 7 Validation | WFA, untouched OOS, Monte Carlo | real selection evidence and immutable OOS lock; no boolean-only proof; MC method/seed recorded |
| 8 Metrics/dashboard | equity, metrics, decision and visual report | metrics derive from same run evidence; undefined ratios INF/null with reason; dashboard/run JSON share run_id |
| 9 E2E | fresh source -> final evidence | all internal gates execute in one acceptance chain; new-defect count=0 on final full pass; only then EVIDENCE_COMPLETE for the internal pipeline |
| Final external reconciliation | MT5 Strategy Tester comparison for production MQL | **Last operation only** after all internal stages; trade-by-trade variance evaluated before production-fidelity approval |

## Mandatory final-pass rule
After the last discovered defect is fixed, rerun the entire accepted path from the earliest affected phase. Completion requires one full pass with **zero newly discovered defects**.