# QUANTIS research extension: GS Quant components / futures and options

## Source audit and license

Pinned upstream: [Goldman Sachs GS Quant 3c41af6](https://github.com/goldmansachs/gs-quant/tree/3c41af62822a5aea08e9ccb6c6fa04306d3ee165)
(checked 2026-12-27). Apache-2.0. The source and notices are retained in `third_party/gs_quant/`.

| Component | Source/use | Adoption |
|---|---|---|
| FactorShock | [markets/scenario.py](https://github.com/goldmansachs/gs-quant/blob/3c41af62822a5aea08e9ccb6c6fa04306d3ee165/gs_quant/markets/scenario.py) | Reuse previous independent linear adapter |
| Hedge.t_cost | [markets/hedge.py](https://github.com/goldmansachs/gs-quant/blob/3c41af62822a5aea08e9ccb6c6fa04306d3ee165/gs_quant/markets/hedge.py) | Extracted pure calculation into gs_quant_component.py; removed staticmethod/class wrapper; retain copyright/license |
| Vol shock snapshot | [risk/scenarios.py](https://github.com/goldmansachs/gs-quant/blob/3c41af62822a5aea08e9ccb6c6fa04306d3ee165/gs_quant/risk/scenarios.py) | Independently adapt as-of temporal/strike grouping; do not select future max timestamp |
| Risk measures / pricing context | GS Quant instrument/risk API | Unit convention and scenario design reference only; Marquee service pricing is not a portable local engine |
| Transaction models | backtests/backtest_objects.py | Distinguish fixed per-contract and scaled bps components; explicit actual fill costs; no net fee offset |

Black-76, Black-Scholes-Merton, and Cox-Ross-Rubinstein are independent mathematical implementations, NOT proprietary GS service calculations. No GS SDK, API credentials or network access at evaluation time. SciPy is a test-only requirement for independent direct payoff integration. NumPy/other existing QUANTIS dependencies remain unchanged.

## Futures

Official reference outright per-point multipliers and tick size (USD):
| Root | Multiplier | Outright tick | Tick value |
|--|--:|--:|--:|
| NQ | 20 | 0.25 | 5 |
| MNQ | 2 | 0.25 | 0.50 |
| GC | 100 | 0.10 | 10 |
| MGC | 10 | 0.10 | 1 |

[CME NQ](https://www.cmegroup.com/markets/equities/nasdaq/e-mini-nasdaq-100/specs),
[CME MNQ](https://www.cmegroup.com/markets/equities/nasdaq/micro-e-mini-nasdaq-100/specs),
[CME GC](https://www.cmegroup.com/markets/metals/precious/gold/specs),
[CME MGC](https://www.cmegroup.com/markets/metals/precious/e-micro-gold/specs).

These are *reference metadata*, not an assertion that the datasets are registered or tradable. The existing XAUUSD CFD registry is not changed. Each futures instrument requires exact dated contract ID, source, expiry and last-trade UTC. Delivery/first-notice dates and venue-specific calendars require separate verified inputs; no continuous-contract back-adjusted fill prices. Futures contract PnL = signed contracts * multiplier * (exit-entry); mark settlement uses separate actual exchange settlement. Roll = old contract close and separate new contract open, both fees, no phantom gain on cross-contract price gap. Opening fees already charged by replay must not be charged twice. Fee inputs are per actual fill; modeled/notional bps is optional, no rebate; if actual fill already embeds spread/slippage do not double count.

`replay_futures(spec,events,fees)` reconstructs cash/variation-margin PnL per dated contract from explicit FILL and SETTLEMENT events, sorted UTC, unique event ID; returns open basis and excludes open unrealized P&L. Explicit position closes required before contract cross; does not automate delivery or settlement after expiry. Portfolio gross margin check optionally accepts a fresh supplied per-position initial/maintenance snapshot with exact signed quantity and contract ID; sums gross without offsets and computes shocked equity less *static* maintenance requirement. No SPAN, broker HMR, portfolio margin or stressed margin recomputation.

## Options

- Exact option ID, underlying dated futures ID or spot ID, call/put, strike, style (European/American), multiplier, currency, expiry UTC and settlement convention mandatory. Premium-paid options only; futures-style daily margining not silently priced as premium-style.
- Black-76: discounted lognormal payoff under futures martingale, delta w.r.t. futures price; BSM spot with continuous yield. CRR American: early exercise model approximation; lattice convergence depends on parameters, 400 defaults, maximum 2000. No expiry exercise, physical delivery, assignment, settlement, pin risk or exchange margin simulation; block shocks beyond expiry/last trade. Confirm each actual series, including NQ/MNQ/GC/MGC exercise style/premium tick rules. [CME options on futures](https://www.cmegroup.com/education/whitepapers/fundamentals-of-options-on-futures).
- Quote unit Greeks: delta = PV per underlying point; gamma = PV per point squared; vega = PV per +1 vol point; theta = per calendar day; rho = per +1bp. Multiply by signed contracts × actual multiplier × explicit account FX. Futures risk uses linear delta, options reprice nonlinearly. Bucket by exact underlying ID; do not sum incomparable points. American or zero-vol analytic Greeks remain unavailable; bucket completeness false with partial known sensitivities.
- European IV from observed option bid/mid/ask using common underlying midpoint, bounded no-arbitrage inversion; no false market price or fill claim. American IV not provided; require externally supplied time-stamped model vol for American scenarios. Rates/yields are explicitly provided model assumptions, not observed data unless runner provides verified source externally.
- Quote as-of and freshness; no future quote, crossed quotes, wrong currencies, stale vol or asynchronous premium/underlying. IV chain helper chooses the latest allowed quote per contract; no interpolation/extrapolation/arbitrage-free surface certification. Portfolio full repricing uses fixed explicit as-of FX conversion (not FX stress) and explicit native price, vol-point and rate-bp shocks on every used factor. Scenario shocks do not assign probability; costs and margin responses are not incorporated unless separately provided.

## Run

```bash
python derivatives_review.py --input examples/derivatives_synthetic.json --output reports/derivatives.json
```

Synthetic example only. Replace with actual authorized source inputs, no secrets, tickets/account identifiers or private data in public repos. This post-run research CLI is designed to consume frozen position/quote snapshots from QUANTIS/Nautilus/Orca; initial bridge only, no live hooks. Use `option_trade_pnl` for two explicit premium fills; if no close/equivalent exercise evidence, do not assume model marks are realized cash. Note market option quotes may have tiered tick rules: the reference futures tick must not be reused for option fill validation.

Outputs include input SHA-256, model values versus observed midpoint, exact factor sensitivities, scenarios, optional margin review, and never_order=true, execution_approved=false, production_fidelity=UNAPPROVED. Missing/wrong/stale inputs block. No changes to existing source-to-Nautilus, OHLC discovery vs Raw Bid/Ask execution BT, MT5, or A-line.

## Validation

Run `python -m pytest -q`. Regression includes independent numerical integration of European payoffs, put-call parity, finite-difference Greek checks, IV inversion and bounds, CRR convergence and early exercise, quote/expiry failures, futures contract tick values, roll, variation margin, fees, mixed-position scenarios, margin and CLI. Synthetic numerical checks are not actual market calibration, speed superiority over Marquee, or a real securities/futures/options backtest. Raw historical futures ticks and actual historical option chain/quote/contract/settlement/fees and margins are required before a Nautilus execution backtest. Existing registered market-data catalog and final MT5 reconciliation remain unchanged; contract-specific option exercise/assignment and clearing rules require their own adapter and acceptance.

Reproduce the independent 180-case numerical study: `python -m tools.derivatives_model_audit`.
Local synthetic run: maximum absolute quote-unit error 8.35e-14 versus direct discounted
risk-neutral numerical integration; analytical evaluation about 0.20 ms versus integration
16.90 ms for the grid on this machine (single run, timing not a production benchmark or GS API comparison).
