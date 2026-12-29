# QUANTIS End-to-End Acceptance Contract v1.0

Status: **NORMATIVE**. This file defines completion. A phase artifact, commit, workflow, or test file is not completion evidence by itself.

## 1. Product goal

One user action supplies a completed strategy source file. QUANTIS must autonomously execute:

```text
Source
 -> Source Analyzer
 -> Strategy IR
 -> Symbol/Timeframe Resolver
 -> Registered Market Data Resolver
 -> Primary Nautilus Backtest
 -> Execution/Cost Model
 -> WFA + untouched OOS
 -> Monte Carlo
 -> Metrics/Evaluation
 -> QUANTIS Dashboard + machine-readable evidence
```

No manual strategy rewrite, manual market-data selection, or manual metric calculation is allowed on the accepted path.

## 1.1 Execution order: development first, formal backtests last (2026-12-30)

The normative product goal above is the **final one-command acceptance path**, not a
requirement to run costly historical backtests during incomplete development.

**Stage A — implementation readiness (no formal 90-day strategy backtest):**
1. MQL parser, typed IR, source identity and semantic lowering, with explicit
   fail-closed blockers and heterogeneous fixture coverage.
2. Raw Bid/Ask acquisition (90 trading days by default, 89 authenticated complete trading sessions accepted as a user-approved fallback), missing-hour repair, original archive
   authentication, registered catalog identity and independent market-open-hour
   certification. Data integrity scans are allowed here; they are not a trading BT.
3. Existing Nautilus order/fill/state runtime, costs, Exness HMR/margin, slippage,
   commission and swap/funding **models implemented and tested using isolated
   fixtures, contract tests and bounded diagnostic smoke**. Never label these
   as historical full-period performance evidence.
4. WFA/independent OOS lock, Monte Carlo, metrics, dashboard, immutable
   evidence, heartbeat, timeout and checkpoint/resume **software implemented
   and fixture-tested**. Formal statistical acceptance is not yet due.

**Stage B — final validation (begins only after ALL Stage A readiness gates pass):**
5. Execute the first complete Nautilus historical Raw Bid/Ask run over at least
   90 authenticated trading days (or the expressly accepted 89 complete-session fallback), with broker-realistic spread, commission,
   slippage, swap/funding, HMR/margin and cashback exclusion. Preserve order,
   fill, position, equity and cost ledgers with reproducible run identity.
6. Execute actual cost-inclusive WFA and untouched OOS from the accepted
   execution path, then Monte Carlo from its accepted trade/return evidence.
7. Produce real-run metrics, dashboard, internal E2E evaluation, independent
   attestation and one complete zero-new-defect pass bound to the same source,
   catalog, generation and run evidence.
8. **Last and only last:** compare real MT5 Strategy Tester trades one by one
   and obtain independent production-fidelity approval.

A Stage-B gate is **DEFERRED_BY_DESIGN**, not BLOCKED/FAILED/late, while
its upstream Stage-A readiness is incomplete. Genuine failed implementations,
missing data, failed tests and certification defects in Stage A are still
recorded as blocked or unfinished, never disguised as intentional deferral.

An 89-day fallback never waives independent source-byte identity, official instrument-specific open-hour evidence or the no-OHLC-fallback rule. Mirror-derived coverage counts are development evidence, not formal source certification.\n\nThe gate for Stage B is a verified Stage-A readiness report, **not a calendar
deadline**. Stage-A smoke/fixtures remain permitted for software correctness;
the full historical strategy BT, empirical trading-cost acceptance,
performance-bearing WFA/OOS, Monte Carlo and real-result dashboard are
explicitly deferred together. Their downstream acceptance evidence must never
be fabricated from fixtures or prior research mirrors.

Report two separate statuses: **implementation readiness** and **formal
historical acceptance**. Only the latter can reach EVIDENCE_COMPLETE and
eventually production-fidelity approval after the final MT5 reconciliation.

## 2. Fail-closed rules

- Unknown/unsupported source semantics => BLOCKED, never approximated silently.
- Conversion fidelity must be reported with blockers and unsupported constructs.
- Conditional source orders may never become unconditional orders.
- Raw Bid/Ask requirements may never silently fall back to OHLC.
- Derived bars are permitted only when causally built from the selected Raw Bid/Ask stream and recorded in evidence.
- Missing cost inputs, missing registered data, empty tick sets, zero executed-event coverage, or failed validation => no PASS.
- A generated workflow which did not actually run is not execution evidence.

## 3. Required run evidence

Every accepted run has one immutable run_id and emits:
- source SHA-256
- Strategy IR SHA-256
- generated strategy SHA-256
- data catalog/manifest identity and covered interval
- engine/version
- symbol/timeframe
- raw tick/event count
- order/fill/trade counts
- applied cost-model parameters and total cost
- conversion fidelity/blockers
- WFA windows/results
- untouched OOS result
- Monte Carlo seed/config/distribution summary
- final PASS/HOLD/REJECT with reasons
- dashboard artifact identity

## 4. Mandatory metrics

### Core
- Max DD
- Profit Factor (PF)
- Recovery Factor (RF)
- Win Rate
- Sharpe
- Sortino
- Kelly f*
- Avg R

### Trade frequency
- Total trades
- Daily entries
- Weekly entries
- Monthly entries
- Trades/week
- Avg lots

### Profit/loss
- Daily return/P&L
- Weekly return/P&L
- Monthly return/P&L
- Green months
- Max consecutive losses
- Cost %

### Diagnostic/risk
- MAE / MFE
- EV/expectancy
- CVaR
- holding-time statistics
- spread / commission / slippage / swap-funding contribution; cashback excluded from performance

Undefined ratios must be represented as null/INF plus an explicit reason; arbitrary huge finite PF/RF values are forbidden.

## 5. QUANTIS dashboard contract

The final visual report must preserve the established QUANTIS layout:
- Equity curve with Net P&L and Green Months
- Daily P&L
- Drawdown
- KPI summary block

The KPI block must include all mandatory metrics above or link to an immediately adjacent detailed panel generated by the same run. JSON/CSV evidence and dashboard must share the same run_id.

## 6. Validation contract

- WFA must distinguish train/validation windows.
- OOS must be untouched by parameter selection.
- Monte Carlo must operate on accepted trade/return evidence and report sequence risk.
- The reference engine is a differential oracle, not the primary production BT.
- Production MQL candidates require MT5 Strategy Tester trade-by-trade cross-check **as the final acceptance operation**, after source-to-dashboard E2E, data certification, costs, WFA/OOS, Monte Carlo, and reference-engine checks have completed. It must not gate intermediate development phases. Production-fidelity approval remains blocked until this final reconciliation succeeds.

## 7. Acceptance suite

GoldDipHarvest is the first fixed semantic acceptance EA. The suite must then include structurally different completed EAs covering, at minimum:
- simple directional/single-position
- indicator/CopyBuffer
- helper-function/stateful
- position-management/close
- grid or basket/multi-position

Passing one EA proves only that semantic class. Generic completion requires the suite to pass without hand-editing the generated strategy.

## 8. Completion states

- NOT_STARTED
- IN_PROGRESS
- BLOCKED
- EVIDENCE_COMPLETE

Only **EVIDENCE_COMPLETE** may be described as completed.

A phase is EVIDENCE_COMPLETE only when its output is consumed successfully by the next gate in the same E2E acceptance run. The product is complete only when a fresh accepted source reaches the final dashboard and machine-readable evaluation without manual intervention.

## 8.1 Hash-bound internal acceptance

See [Evidence hardening](EVIDENCE_HARDENING.md). Internal acceptance requires independently authenticated source and derived catalog pins, actual quote inventory verification, hash-bound WFA/OOS execution evidence, and an independently pinned full-run attestation. Static test success and self-reported metadata cannot grant acceptance. MT5 remains the last operation.

## 9. Ralph-loop rule

On any failed gate:
1. identify the earliest responsible upstream phase,
2. fix that phase,
3. rerun from that phase through every downstream gate,
4. invalidate stale downstream evidence,
5. stop only at EVIDENCE_COMPLETE or a documented external blocker.

Intermediate artifacts are never counted as final success.


## 10. Per-phase promotion gate

Every phase MUST satisfy the inventory, forward-contract, reverse-contract, boundary-semantics, regression, residual-scan and execution-evidence gates in `docs/PHASE_GATE_CONTRACT.md` before promotion. A downstream discovery attributable to an upstream phase reopens that upstream phase and invalidates affected downstream evidence.

After the final repair, one complete pass with zero newly discovered defects is mandatory before EVIDENCE_COMPLETE.
