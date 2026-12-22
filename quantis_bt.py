#!/usr/bin/env python3
"""
QUANTIS-style Backtest Environment
==================================
NQ (Nasdaq) + GC (Gold) simultaneous backtesting with:
- Explicit cost modeling (spread, commission, slippage)
- Fixed risk per trade ($300 default)
- Full performance analytics (PF, Sharpe, Sortino, Kelly, Max DD, monthly, etc.)
- Monte Carlo simulation
- Easy strategy plug-in
- Visual dashboard

Designed to run on GitHub Codespaces, Colab, or any Python environment.
No Windows / MT5 required.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Callable
from datetime import datetime
import warnings
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
warnings.filterwarnings("ignore")


# =============================================================================
# Configuration
# =============================================================================
@dataclass
class Config:
    risk_per_trade: float = 300.0          # $ risk per trade
    initial_capital: float = 10000.0
    # Cost model (adjust to match your broker)
    nq_spread_pts: float = 1.0             # NQ spread in points
    nq_commission: float = 2.5             # $ per side per contract
    nq_slippage_pts: float = 0.5
    gc_spread: float = 0.2                 # GC spread in $
    gc_commission: float = 2.5
    gc_slippage: float = 0.1
    # Contract specs
    nq_point_value: float = 20.0           # $20 per point
    gc_point_value: float = 100.0          # $100 per $1
    # Monte Carlo
    mc_runs: int = 10000
    mc_trades_per_year: int = 350


# =============================================================================
# Trade Result
# =============================================================================
@dataclass
class Trade:
    symbol: str
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    direction: int              # 1 = long, -1 = short
    entry_price: float
    exit_price: float
    size: float                 # contracts
    pnl_gross: float
    pnl_net: float
    r_multiple: float
    costs: float


# =============================================================================
# Backtest Engine
# =============================================================================
class QuantisBT:
    def __init__(self, config: Config = None):
        self.config = config or Config()
        self.trades: List[Trade] = []
        self.equity_curve: pd.Series = None
        self.daily_pnl: pd.Series = None

    def calculate_size(self, symbol: str, stop_distance: float) -> float:
        """Fixed $ risk → position size"""
        if symbol.upper() in ("NQ", "MNQ"):
            dollar_per_point = self.config.nq_point_value
        else:  # GC / MGC
            dollar_per_point = self.config.gc_point_value
        if stop_distance <= 0:
            return 0.0
        size = self.config.risk_per_trade / (stop_distance * dollar_per_point)
        return max(size, 0.01)

    def apply_costs(self, symbol: str, size: float, entry: float, exit: float, direction: int) -> tuple:
        """Return (net_pnl, total_costs)"""
        cfg = self.config
        if symbol.upper() in ("NQ", "MNQ"):
            spread = cfg.nq_spread_pts
            slip = cfg.nq_slippage_pts
            comm = cfg.nq_commission * 2 * size   # round trip
            point_value = cfg.nq_point_value
        else:
            spread = cfg.gc_spread
            slip = cfg.gc_slippage
            comm = cfg.gc_commission * 2 * size
            point_value = cfg.gc_point_value

        # Effective prices after spread + slippage
        if direction == 1:
            eff_entry = entry + spread / 2 + slip
            eff_exit = exit - spread / 2 - slip
        else:
            eff_entry = entry - spread / 2 - slip
            eff_exit = exit + spread / 2 + slip

        gross = (eff_exit - eff_entry) * direction * size * point_value
        net = gross - comm
        costs = abs(gross - net) + abs((exit - entry) * direction * size * point_value - gross)
        return net, costs

    def add_trade(self, symbol: str, entry_time, exit_time, direction: int,
                  entry_price: float, exit_price: float, stop_distance: float):
        size = self.calculate_size(symbol, stop_distance)
        if size <= 0:
            return
        net, costs = self.apply_costs(symbol, size, entry_price, exit_price, direction)
        r = net / self.config.risk_per_trade
        trade = Trade(
            symbol=symbol,
            entry_time=pd.Timestamp(entry_time),
            exit_time=pd.Timestamp(exit_time),
            direction=direction,
            entry_price=entry_price,
            exit_price=exit_price,
            size=size,
            pnl_gross=net + costs,
            pnl_net=net,
            r_multiple=r,
            costs=costs
        )
        self.trades.append(trade)

    def build_equity(self) -> pd.Series:
        if not self.trades:
            return pd.Series([self.config.initial_capital])
        df = pd.DataFrame([t.__dict__ for t in self.trades])
        df = df.sort_values("exit_time")
        df["cum_pnl"] = df["pnl_net"].cumsum()
        equity = self.config.initial_capital + df["cum_pnl"]
        equity.index = df["exit_time"]
        self.equity_curve = equity
        return equity

    def compute_metrics(self) -> Dict:
        if not self.trades:
            return {}
        df = pd.DataFrame([t.__dict__ for t in self.trades])
        net = df["pnl_net"]
        r = df["r_multiple"]

        wins = net[net > 0]
        losses = net[net < 0]
        gross_profit = wins.sum() if len(wins) else 0
        gross_loss = abs(losses.sum()) if len(losses) else 1e-9

        # Drawdown
        equity = self.build_equity()
        peak = equity.cummax()
        dd = equity - peak
        max_dd = dd.min()

        # Monthly
        df["month"] = df["exit_time"].dt.to_period("M")
        monthly = df.groupby("month")["pnl_net"].sum()

        # Sharpe (daily approximation)
        daily = df.set_index("exit_time")["pnl_net"].resample("D").sum().fillna(0)
        sharpe = np.sqrt(252) * daily.mean() / (daily.std() + 1e-9) if daily.std() > 0 else 0
        sortino = np.sqrt(252) * daily.mean() / (daily[daily < 0].std() + 1e-9) if len(daily[daily < 0]) > 0 else 0

        # Kelly
        p = len(wins) / len(df) if len(df) else 0
        b = (wins.mean() / abs(losses.mean())) if len(losses) and len(wins) else 1
        kelly = p - (1 - p) / b if b > 0 else 0

        metrics = {
            "trades": len(df),
            "net_pnl": round(net.sum(), 2),
            "win_rate": round(p * 100, 1),
            "profit_factor": round(gross_profit / gross_loss, 2),
            "avg_trade": round(net.mean(), 2),
            "max_drawdown": round(max_dd, 2),
            "sharpe": round(sharpe, 2),
            "sortino": round(sortino, 2),
            "kelly_f": round(kelly, 3),
            "green_months": int((monthly > 0).sum()),
            "total_months": len(monthly),
            "trades_per_week": round(len(df) / (max(1, (df["exit_time"].max() - df["exit_time"].min()).days / 7)), 1),
            "total_costs": round(df["costs"].sum(), 2),
        }
        return metrics

    def monte_carlo(self, n_runs: int = None) -> Dict:
        """Shuffle trades to estimate distribution of annual results"""
        if not self.trades:
            return {}
        n_runs = n_runs or self.config.mc_runs
        r_multiples = np.array([t.r_multiple for t in self.trades])
        n = len(r_multiples)
        yearly_results = []
        for _ in range(n_runs):
            sample = np.random.choice(r_multiples, size=self.config.mc_trades_per_year, replace=True)
            yearly_results.append(sample.sum() * self.config.risk_per_trade)
        yearly = np.array(yearly_results)
        return {
            "median_year": round(np.median(yearly), 0),
            "p5": round(np.percentile(yearly, 5), 0),
            "p95": round(np.percentile(yearly, 95), 0),
            "prob_losing_year": round((yearly < 0).mean() * 100, 2),
        }

    def print_report(self):
        m = self.compute_metrics()
        mc = self.monte_carlo()
        print("=" * 60)
        print("QUANTIS-STYLE BACKTEST REPORT")
        print("=" * 60)
        for k, v in m.items():
            print(f"{k:20}: {v}")
        print("-" * 60)
        print("MONTE CARLO (annual)")
        for k, v in mc.items():
            print(f"{k:20}: {v}")
        print("=" * 60)

    def plot_dashboard(self, save_path: str = "dashboard.png"):
        """Generate QUANTIS-style visual dashboard and save as image."""
        if not self.trades:
            print("No trades to plot.")
            return
        equity = self.build_equity()
        df = pd.DataFrame([t.__dict__ for t in self.trades]).sort_values("exit_time")
        df["month"] = df["exit_time"].dt.to_period("M")
        monthly = df.groupby("month")["pnl_net"].sum()

        fig, axes = plt.subplots(2, 2, figsize=(14, 10), facecolor="#0d1117")
        fig.suptitle("QUANTIS-style Backtest Dashboard", color="white", fontsize=16)

        # Equity curve
        ax1 = axes[0, 0]
        ax1.plot(equity.index, equity.values, color="#3fb950", linewidth=2)
        ax1.set_title("Equity Curve", color="white")
        ax1.set_facecolor("#0d1117")
        ax1.tick_params(colors="white")
        for spine in ax1.spines.values():
            spine.set_color("white")
        ax1.grid(True, alpha=0.2)

        # Monthly P&L
        ax2 = axes[0, 1]
        colors = ["#3fb950" if v > 0 else "#f85149" for v in monthly.values]
        ax2.bar(range(len(monthly)), monthly.values, color=colors)
        ax2.set_title("Monthly P&L", color="white")
        ax2.set_xticks(range(len(monthly)))
        ax2.set_xticklabels([str(m) for m in monthly.index], rotation=45, ha="right", color="white")
        ax2.set_facecolor("#0d1117")
        ax2.tick_params(colors="white")
        for spine in ax2.spines.values():
            spine.set_color("white")

        # Drawdown
        ax3 = axes[1, 0]
        peak = equity.cummax()
        dd = equity - peak
        ax3.fill_between(dd.index, dd.values, 0, color="#f85149", alpha=0.7)
        ax3.set_title("Drawdown", color="white")
        ax3.set_facecolor("#0d1117")
        ax3.tick_params(colors="white")
        for spine in ax3.spines.values():
            spine.set_color("white")
        ax3.grid(True, alpha=0.2)

        # Monte Carlo sample paths
        ax4 = axes[1, 1]
        r_multiples = np.array([t.r_multiple for t in self.trades])
        for _ in range(50):
            sample = np.random.choice(r_multiples, size=min(300, max(50, len(r_multiples)*3)), replace=True)
            path = self.config.initial_capital + np.cumsum(sample * self.config.risk_per_trade)
            ax4.plot(path, alpha=0.15, color="#58a6ff")
        ax4.set_title("Monte Carlo Paths (sample)", color="white")
        ax4.set_facecolor("#0d1117")
        ax4.tick_params(colors="white")
        for spine in ax4.spines.values():
            spine.set_color("white")

        plt.tight_layout()
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(save_path, dpi=150, facecolor=fig.get_facecolor(), bbox_inches="tight")
        plt.close()
        print(f"Dashboard saved to {save_path}")


# =============================================================================
# Example Strategy Hook
# =============================================================================
def example_strategy_signals(df_nq: pd.DataFrame, df_gc: pd.DataFrame) -> List[dict]:
    """
    Replace this with your actual logic.
    Return list of dicts:
    {
        "symbol": "NQ" or "GC",
        "entry_time": timestamp,
        "exit_time": timestamp,
        "direction": 1 or -1,
        "entry_price": float,
        "exit_price": float,
        "stop_distance": float   # in points / $
    }
    """
    # Placeholder: random signals for demo (replace completely)
    signals = []
    # You will inject real signals here
    return signals


# =============================================================================
# Demo / Usage
# =============================================================================
if __name__ == "__main__":
    bt = QuantisBT()

    # --- Example: manually add a few trades to show the pipeline ---
    # In real use, your strategy generates these
    bt.add_trade("NQ", "2025-01-15", "2025-01-15", 1, 21000, 21050, 25)
    bt.add_trade("GC", "2025-01-16", "2025-01-17", 1, 2650, 2670, 10)
    bt.add_trade("NQ", "2025-01-20", "2025-01-20", -1, 21200, 21140, 30)

    print("Environment ready.")
    print("Add your trades via bt.add_trade(...) or plug in a signal generator.")
    bt.print_report()
    bt.plot_dashboard("artifacts/dashboard.png")
