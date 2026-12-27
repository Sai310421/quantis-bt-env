# QUANTIS Source-to-Nautilus Backtest Environment

User-facing input is **strategy source code**, not a precomputed trade list and not a manually selected market-data file.

## Canonical pipeline

```text
.mq5 / .mq4 [PRIMARY] / Pine [OPTIONAL MIGRATION] / Python
        |
        v
QUANTIS Source Analyzer
        |
        v
Strategy IR
  - symbol / timeframe requirements
  - indicators and parameters
  - entry / exit conditions
  - order types
  - position/risk state
  - unsupported dependencies
        |
        v
Data Registry Resolver
        |
        v
NautilusTrader Adapter
        |
        v
NautilusTrader Backtest  [PRIMARY]
        |
        +--> explicit spread / commission / slippage / swap-funding (cashback excluded)
        |
        v
WFA / OOS -> Monte Carlo -> QUANTIS Evaluation
        |
        v
PASS / HOLD / REJECT

Same IR -> quantis_bt.py Reference Engine -> differential validation
Final high-fidelity candidates -> MT5 Strategy Tester trade-by-trade validation
```

## Responsibility boundary

**QUANTIS owns source parsing, Strategy IR, data selection, orchestration, validation and final evaluation.**

**NautilusTrader owns primary event-driven simulation/backtesting.** NautilusTrader is not treated as an MQL parser.

`quantis_bt.py` is retained as an independent reference/fallback engine, not the production primary engine.

## Source-first CLI foundation

```bash
python source_pipeline.py FXIJ_TrendFilterRange.mq5
```

The analyzer currently identifies source type, common symbols/timeframes, indicators, order APIs and external dependencies. It deliberately returns `ANALYZED_NOT_BACKTESTED` until the remaining pipeline has actually executed.

## Normative completion contract

The authoritative product/E2E completion definition is [docs/ACCEPTANCE_CONTRACT.md](docs/ACCEPTANCE_CONTRACT.md), mirrored for automation by `acceptance_contract.json`. If this README or a phase document conflicts with that contract, the acceptance contract wins. A commit, generated workflow, test file, or isolated phase output is not completion evidence.

## Required completion criteria

A strategy cannot receive PASS/HOLD/REJECT until all applicable gates complete:

1. Source parsed and Strategy IR generated.
2. Conversion fidelity reported; unsupported constructs are explicit.
3. Required symbol/timeframe resolved against the registered data catalog.
4. Nautilus strategy adapter generated and validated.
5. NautilusTrader BT completed using Bid/Ask tick data when required.
6. Spread, commission, slippage, swap/funding applied; cashback excluded from performance.
7. MAE/MFE, EV, PF, WR, MDD, CVaR, consecutive losses and holding-time metrics calculated.
8. WFA and untouched OOS completed.
9. Monte Carlo / sequence-risk analysis completed.
10. Reference-engine differential check completed.
11. Sortino, Kelly f*, Avg R, RF, Total/Day/Week/Month trade frequency, Avg Lots, Daily/Weekly/Monthly P&L, Green Months, Max consecutive losses and Cost % calculated.
12. QUANTIS dashboard generated from the same immutable run evidence, including Equity, Daily P&L, Drawdown and KPI summary.
13. A structurally diverse acceptance suite passes without manual generated-strategy edits.

14. **LAST STEP ONLY:** For MQL production candidates, MT5 Strategy Tester trade-by-trade cross-check against the finished QUANTIS results completed. No MT5 cross-check is required during intermediate implementation phases.

The internal NautilusTrader execution used to develop and validate the pipeline is distinct from this final external real-backtest reconciliation. The final comparison is postponed until code, catalog, cost model, WFA/OOS, Monte Carlo, dashboard, and E2E evidence are ready. Production-fidelity approval remains blocked until final comparison succeeds.

## Current state

Phase completion is now governed by the normative E2E acceptance contract. The architecture and source-first entry layer are implemented. The full MQL AST/IR compiler, Data Registry resolver, Nautilus adapter, WFA/OOS and Monte Carlo execution layers are **not yet complete** and must not be represented as completed BT functionality.


## Phase 3.5 — optional Pine / TradingView migration gate

TradingView is not a production dependency. Pine is accepted only as an optional source/reference for migration.

```text
Pine v5/v6 -> Pine Parser -> repaint/lookahead/bar-confirmation gate
           -> common Strategy IR -> Python Reference / KLineChart / Phase 4
```

The gate fails closed for `request.security(...lookahead_on)` and for strategy-order sources whose bar-confirmation semantics are unresolved. Pine raw source, security-call metadata, timeframes and repaint-risk inventory are retained in the common IR. MQL remains the primary source path.
