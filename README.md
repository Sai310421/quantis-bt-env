# QUANTIS Backtest Environment — Event Driven

This repository is no longer a trade-result-only evaluator. The engine accepts market data and strategy logic and performs the full path:

**Market data -> strategy decision -> order -> simulated fill -> position management -> exit -> P&L -> metrics**

## Current core

- OHLC CSV input
- Strategy `on_bar()` API
- Market / limit / stop orders
- Long and short positions
- Multiple simultaneous positions / hedge-capable bookkeeping
- SL / TP processing
- Explicit spread, commission and slippage
- Equity curve, Net P&L, Win Rate, Profit Factor and Max DD
- Conservative OHLC ambiguity rule: if SL and TP are both touched inside one bar, SL is assumed first

## Minimal example

```python
from quantis_bt import *

class MyStrategy(Strategy):
    def on_bar(self, bt, bar):
        # strategy decides from market data; no precomputed trades are required
        pass

data = load_ohlc_csv("data.csv")
bt = QuantisBT(Config(initial_balance=10000))
result = bt.run(data, MyStrategy())
print(result)
```

## Target architecture

`DataFeed -> Strategy -> BrokerSimulator -> Portfolio/Risk -> Metrics`

Next precision layer: raw Bid/Ask tick input, deterministic intrabar event ordering, partial fills, margin/leverage, swap, MAE/MFE, CVaR, WFA/OOS and Monte Carlo.

The goal is source-market-data-in / evaluated-report-out backtesting, not `add_trade()` result ingestion.
