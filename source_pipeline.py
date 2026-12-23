"""QUANTIS source-to-backtest orchestration layer.

Source code is the user-facing input. QUANTIS analyzes source and builds Strategy IR.
NautilusTrader is the primary execution/backtest engine. quantis_bt.py remains a
reference/fallback engine for differential validation.
"""
from dataclasses import dataclass, asdict
from pathlib import Path
import re, json

@dataclass
class StrategyIR:
    source_type: str
    symbols: list
    timeframes: list
    indicators: list
    order_apis: list
    parameters: dict
    unsupported: list
    conversion_fidelity: float

def analyze_source(path: str) -> StrategyIR:
    p=Path(path); text=p.read_text(encoding="utf-8",errors="ignore")
    ext=p.suffix.lower()
    st={".mq5":"mql5",".mq4":"mql4",".pine":"pine",".py":"python"}.get(ext,"unknown")
    symbols=sorted(set(re.findall(r'\b(?:XAUUSD|USDJPY|EURUSD|GBPUSD|BTCUSD|US30|NQ|GC)\b',text,re.I)))
    tfs=sorted(set(re.findall(r'\b(?:PERIOD_)?(M1|M5|M15|M30|H1|H4|D1|W1)\b',text,re.I)))
    inds=sorted(set(re.findall(r'\b(iMA|iATR|iRSI|iMACD|iBands|EMA|SMA|ATR|RSI|MACD|VWAP)\b',text,re.I)))
    apis=sorted(set(re.findall(r'\b(BuyLimit|SellLimit|BuyStop|SellStop|Buy|Sell|PositionClose|OrderSend)\b',text)))
    unsupported=[]
    for token in ("WebRequest","import ","#import","DLL","Socket"):
        if token in text: unsupported.append(token.strip())
    # Conservative: unsupported external dependencies reduce automatic-conversion trust.
    fidelity=max(0.0,100.0-15.0*len(unsupported))
    return StrategyIR(st,symbols,tfs,inds,apis,{},unsupported,fidelity)

def source_pipeline(path: str, data_registry=None, costs=None, validation=None):
    ir=analyze_source(path)
    return {
      "status":"ANALYZED_NOT_BACKTESTED",
      "source":path,
      "ir":asdict(ir),
      "data_resolution":"PENDING",
      "primary_engine":"NautilusTrader",
      "reference_engine":"quantis_bt",
      "cost_model":costs or {},
      "validation_plan":validation or {"wfa":True,"oos":True,"monte_carlo":True},
      "warning":"No PASS/HOLD/REJECT is valid until data resolution, Nautilus execution, costs, WFA/OOS and Monte Carlo complete."
    }

if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("source")
    args=ap.parse_args()
    print(json.dumps(source_pipeline(args.source),indent=2,ensure_ascii=False))
