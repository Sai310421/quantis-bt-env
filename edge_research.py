"""OHLC candidate screening, not execution P&L or production approval."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd
import numpy as np
from data_registry import DataRegistry

def discover(bars, horizon=5, train_fraction=.7, min_samples=30):
    if horizon < 1 or min_samples < 1 or not 0 < train_fraction < 1:
        raise ValueError("invalid research parameters")
    d=bars.copy()
    d.columns=[str(c).lower() for c in d.columns]
    d=d[["open","high","low","close"]].astype(float)
    if not d.index.is_monotonic_increasing or not d.index.is_unique:
        raise ValueError("bars must be chronological and unique")
    if not np.isfinite(d.to_numpy()).all() or (d<=0).any().any():
        raise ValueError("invalid prices")
    if ((d.high<d[["open","close","low"]].max(axis=1)) | (d.low>d[["open","close","high"]].min(axis=1))).any():
        raise ValueError("invalid OHLC")
    o,h,l,c=(d[k] for k in ("open","high","low","close"))
    top=d[["open","close"]].max(axis=1)
    bottom=d[["open","close"]].min(axis=1)
    signals={
        "vi_up":(bottom>top.shift(1),1),
        "vi_down":(top<bottom.shift(1),-1),
        "fvg_up":(l>h.shift(2),1),
        "fvg_down":(h<l.shift(2),-1),
        "breakout_up":(c>h.shift(1).rolling(20).max(),1),
        "breakout_down":(c<l.shift(1).rolling(20).min(),-1),
        "reversion_up":(c<c.rolling(20).mean()-2*c.rolling(20).std(),1),
        "reversion_down":(c>c.rolling(20).mean()+2*c.rolling(20).std(),-1),
    }
    split=int(len(d)*train_fraction)
    if split<=horizon or len(d)-split<=horizon:
        raise ValueError("insufficient chronological windows")
    # Signal is known only at close; next open is the reference, not a fill.
    forward=c.shift(-horizon)/o.shift(-1)-1
    rows=[]
    for name,(mask,side) in signals.items():
        y=forward*side
        train=y.iloc[:split-horizon][mask.iloc[:split-horizon]].dropna()
        if len(train)<min_samples or train.mean()<=0:
            continue
        hold=y.iloc[split:][mask.iloc[split:]].dropna()
        rows.append({"edge_id":name,"direction":side,"horizon_bars":horizon,
                     "train_n":len(train),"train_mean":float(train.mean()),
                     "holdout_n":len(hold),"holdout_mean":float(hold.mean()) if len(hold) else None,
                     "status":"TICK_CANDIDATE" if len(hold)>=min_samples and hold.mean()>0 else "RESEARCH_ONLY"})
    return {"kind":"OHLC_RESEARCH","execution_approved":False,
            "split_index":split,"bars":len(d),"candidates":rows,
            "warning":"Overlapping observations and multiple testing require further independent validation."}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--catalog",required=True);p.add_argument("--symbol",required=True)
    p.add_argument("--timeframe",required=True);p.add_argument("--output",required=True)
    a=p.parse_args()
    ds=DataRegistry(a.catalog).resolve(a.symbol,a.timeframe,"edge_research")
    path=Path(ds.path)
    d=pd.read_parquet(path) if path.suffix==".parquet" else pd.read_csv(path)
    if "time" in d.columns:
        d=d.set_index(pd.to_datetime(d.pop("time"),utc=True))
    elif not isinstance(d.index,pd.DatetimeIndex):
        raise ValueError("timestamp required")
    result=discover(d)
    result.update(symbol=a.symbol,timeframe=a.timeframe,source_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
if __name__=="__main__":
    main()
