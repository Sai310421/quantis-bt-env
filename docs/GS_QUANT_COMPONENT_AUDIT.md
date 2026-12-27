# GS Quant component research (isolated)

Upstream: https://github.com/goldmansachs/gs-quant
Reviewed: https://github.com/goldmansachs/gs-quant/blob/master/gs_quant/markets/scenario.py
Upstream copyright Goldman Sachs; Apache-2.0:
https://github.com/goldmansachs/gs-quant/blob/master/LICENSE
https://github.com/goldmansachs/gs-quant/blob/master/NOTICE

## Extracted idea
FactorShock-style factor/shock representation, reimplemented independently in
`quant_risk_extensions.py`, with explicit linear factor exposures and stress scenarios.
**This is not GS Quant's Marquee scenario engine and uses no GS Quant source code verbatim.**

## Mathematical contract
P&L estimate = sum(account-currency P&L per factor unit * factor-unit shock).
XAUUSD -10 means -$10 per ounce in the gold price, NOT -10 percent.
Exposure must already include contract multiplier, account-currency conversion,
and position size.

## Deliberate exclusions
No Marquee API, authorization, risk-factor calibration, option repricing, nonlinearity,
VaR/CVaR, volatility/correlation changes, spread/slippage, margin liquidation,
or broker funding assumptions. Net linear delta cannot substitute for margin or gap guards.

## Isolation
Research-only file; neither requirements.txt nor Nautilus runtime, QUANTIS strategy
entry, MT5, or A-line execution is modified. No live trading hooks. Existing
cost/OOS/Monte Carlo/production acceptance gates remain mandatory.

## Tests and future acceptance
`python -m unittest discover -s tests -p test_quant_risk_extensions.py -v`
Verify unit mapping against actual broker contract specifications and independent
reference examples; then compare speed, accuracy and production utility before any
further integration. Do not mark production-fidelity PASS from these unit tests alone.
