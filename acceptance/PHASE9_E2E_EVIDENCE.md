# QUANTIS Phase 9 E2E Acceptance

Status: **BLOCKED_EXTERNAL_EXECUTION**

## Implemented gates
- Phase 4: fail-closed semantic compiler + executable GoldDipHarvest Nautilus lowering.
- Phase 5: registered XAUUSD 90-day Raw Bid/Ask resolver; OHLC fallback forbidden.
- Phase 6: Exness zero-spread profile: commission $12/lot/side, cashback $2/lot/side, net $10/lot/side; spread native Raw Bid/Ask; slippage measured touch-to-fill; swap by actual holding time.
- Phase 7: WFA, untouched OOS, Monte Carlo, Sharpe, Sortino, Kelly, Avg R, PF/RF with INF/null reason, frequency/PnL/risk diagnostics.
- Phase 8: QUANTIS dashboard + evaluation JSON from the same run evidence.
- Phase 9: regression workflow and GoldDipHarvest raw-evidence runner.

## External execution blocker
The connected GitHub integration can create/update workflow files and inspect/re-run existing runs, but it cannot dispatch a new workflow run. Pushes made through the integration are not producing Actions runs. Therefore the latest integrated commit has no fresh GitHub Actions execution evidence.

Per docs/ACCEPTANCE_CONTRACT.md, a workflow file without an actual run is not evidence. Phase 9 must not be marked EVIDENCE_COMPLETE until a fresh run executes the current head and produces the dashboard/evaluation artifacts.

## Required completion event
Run `.github/workflows/phase9-e2e.yml` once from GitHub Actions (workflow_dispatch), or make a normal Git push that triggers it. After that run exists, QUANTIS can inspect logs/artifacts and Ralph-loop any failures.

Trigger marker: cashback-excluded E2E acceptance rerun.
