# QUANTIS-style Backtest Environment

NQ + GC simultaneous backtesting environment matching the structure of the QUANTIS dashboards:

- Explicit cost model (spread + commission + slippage)
- Fixed $ risk per trade
- Full metrics: Net P&L, Win Rate, Profit Factor, Max DD, Sharpe, Sortino, Kelly, Green Months
- Monte Carlo annual distribution
- Cloud / GitHub Codespaces / Colab ready
- No MT5 / Windows required

## Quick Start

```bash
pip install -r requirements.txt
python quantis_bt.py
```

## How to use with your strategy

```python
from quantis_bt import QuantisBT, Config

bt = QuantisBT(Config(risk_per_trade=300))

# Your logic generates trades:
# bt.add_trade(symbol, entry_time, exit_time, direction, entry_price, exit_price, stop_distance)

bt.print_report()
```

## Next Steps

1. Connect real NQ / GC data (continuous contract preferred)
2. Replace the example with your entry/exit rules
3. Tune cost model to match your broker
4. Run walk-forward or out-of-sample periods

This environment is the "container". Your strategy logic is the content you drop in.
