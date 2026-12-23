from dataclasses import dataclass
from typing import Optional
import pandas as pd
import numpy as np

@dataclass
class Config:
    initial_balance: float = 10000.0
    spread: float = 0.0
    commission_per_lot_round_turn: float = 0.0
    slippage: float = 0.0
    contract_size: float = 100.0
    default_lot: float = 0.01
    max_positions: int = 100

@dataclass
class Order:
    side: str
    order_type: str = "market"
    qty: float = 0.01
    price: Optional[float] = None
    sl: Optional[float] = None
    tp: Optional[float] = None
    tag: str = ""

@dataclass
class Position:
    side: str
    qty: float
    entry: float
    entry_time: object
    sl: Optional[float] = None
    tp: Optional[float] = None
    tag: str = ""

class Strategy:
    def on_start(self, engine): pass
    def on_bar(self, engine, bar): pass
    def on_finish(self, engine): pass

class QuantisBT:
    """Event-driven backtester: market data -> strategy -> orders -> fills -> portfolio -> metrics."""
    def __init__(self, config: Config = Config()):
        self.cfg=config
        self.cash=config.initial_balance
        self.equity=config.initial_balance
        self.pending=[]
        self.positions=[]
        self.trades=[]
        self.equity_curve=[]

    def submit(self, order: Order):
        self.pending.append(order)

    def buy(self, qty=None, **kw): self.submit(Order("buy", qty=qty or self.cfg.default_lot, **kw))
    def sell(self, qty=None, **kw): self.submit(Order("sell", qty=qty or self.cfg.default_lot, **kw))

    def _fill_price(self, side, mid):
        half=self.cfg.spread/2
        return mid + half + self.cfg.slippage if side=="buy" else mid-half-self.cfg.slippage

    def _open(self,o,px,t):
        if len(self.positions)>=self.cfg.max_positions: return
        self.positions.append(Position(o.side,o.qty,px,t,o.sl,o.tp,o.tag))

    def _close(self,p,px,t,reason):
        sign=1 if p.side=="buy" else -1
        gross=(px-p.entry)*sign*p.qty*self.cfg.contract_size
        comm=self.cfg.commission_per_lot_round_turn*p.qty
        pnl=gross-comm
        self.cash+=pnl
        self.trades.append(dict(entry_time=p.entry_time,exit_time=t,side=p.side,qty=p.qty,
            entry=p.entry,exit=px,pnl=pnl,reason=reason,tag=p.tag))
        self.positions.remove(p)

    def _orders(self,b):
        mid=float(b.close); hi=float(b.high); lo=float(b.low); t=b.Index
        remain=[]
        for o in self.pending:
            fill=None
            if o.order_type=="market": fill=self._fill_price(o.side,mid)
            elif o.order_type=="limit" and o.price is not None:
                if (o.side=="buy" and lo<=o.price) or (o.side=="sell" and hi>=o.price): fill=self._fill_price(o.side,o.price)
            elif o.order_type=="stop" and o.price is not None:
                if (o.side=="buy" and hi>=o.price) or (o.side=="sell" and lo<=o.price): fill=self._fill_price(o.side,o.price)
            if fill is None: remain.append(o)
            else: self._open(o,fill,t)
        self.pending=remain

    def _exits(self,b):
        for p in list(self.positions):
            px=None; reason=None
            # Conservative ambiguity rule: if SL and TP occur in same bar, SL wins.
            if p.side=="buy":
                if p.sl is not None and b.low<=p.sl: px=self._fill_price("sell",p.sl); reason="SL"
                elif p.tp is not None and b.high>=p.tp: px=self._fill_price("sell",p.tp); reason="TP"
            else:
                if p.sl is not None and b.high>=p.sl: px=self._fill_price("buy",p.sl); reason="SL"
                elif p.tp is not None and b.low<=p.tp: px=self._fill_price("buy",p.tp); reason="TP"
            if px is not None: self._close(p,px,b.Index,reason)

    def close_all(self, bar, reason="strategy"):
        for p in list(self.positions):
            side="sell" if p.side=="buy" else "buy"
            self._close(p,self._fill_price(side,float(bar.close)),bar.Index,reason)

    def run(self, data: pd.DataFrame, strategy: Strategy):
        d=data.copy()
        d.columns=[str(c).lower() for c in d.columns]
        if not {"open","high","low","close"}.issubset(d.columns):
            raise ValueError("data requires open/high/low/close columns")
        strategy.on_start(self)
        for b in d.itertuples():
            self._orders(b); self._exits(b); strategy.on_bar(self,b)
            unreal=0.0
            for p in self.positions:
                sign=1 if p.side=="buy" else -1
                unreal+=(float(b.close)-p.entry)*sign*p.qty*self.cfg.contract_size
            self.equity=self.cash+unreal
            self.equity_curve.append((b.Index,self.equity))
        if len(d):
            b=next(d.tail(1).itertuples())
            self.close_all(b,"end_of_test")
        strategy.on_finish(self)
        return self.report()

    def report(self):
        t=pd.DataFrame(self.trades)
        eq=pd.Series([x[1] for x in self.equity_curve],dtype=float)
        if t.empty:
            return {"trades":0,"net_pnl":0.0,"max_dd_pct":0.0}
        wins=t.loc[t.pnl>0,"pnl"].sum(); losses=-t.loc[t.pnl<0,"pnl"].sum()
        dd=(eq/eq.cummax()-1.0) if len(eq) else pd.Series(dtype=float)
        return {"trades":len(t),"net_pnl":float(t.pnl.sum()),"win_rate":float((t.pnl>0).mean()),
          "profit_factor":float(wins/losses) if losses>0 else float("inf"),
          "max_dd_pct":float(-dd.min()*100) if len(dd) else 0.0,
          "final_balance":float(self.cash)}

def load_ohlc_csv(path, time_col="time"):
    d=pd.read_csv(path)
    d.columns=[str(c).lower() for c in d.columns]
    tc=time_col.lower()
    if tc in d.columns:
        d[tc]=pd.to_datetime(d[tc],utc=True,errors="coerce"); d=d.set_index(tc)
    return d.sort_index()
