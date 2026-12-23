"""QUANTIS source-to-backtest orchestration layer."""
from dataclasses import dataclass, asdict
from pathlib import Path
import re, json
from mql_parser import parse_mql_file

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
    parser_details: dict | None = None

def analyze_source(path: str) -> StrategyIR:
    p=Path(path); ext=p.suffix.lower()
    if ext in (".mq5",".mq4"):
        pr=parse_mql_file(path)
        params={x.name:{"type":x.type,"default":x.default,"group":x.group} for x in pr.inputs}
        # Parser fidelity here means front-end coverage, not strategy conversion fidelity.
        fidelity=max(0.0,100.0-15.0*len(pr.unsupported)-2.0*len(pr.warnings))
        return StrategyIR(pr.source_type,pr.symbols,pr.timeframes,
            sorted({x.api for x in pr.indicators}),sorted({x.api for x in pr.orders}),
            params,pr.unsupported,fidelity,pr.dict())
    text=p.read_text(encoding="utf-8",errors="ignore")
    st={".pine":"pine",".py":"python"}.get(ext,"unknown")
    symbols=sorted(set(re.findall(r'\b(?:XAUUSD|USDJPY|EURUSD|GBPUSD|BTCUSD|US30|NQ|GC)\b',text,re.I)))
    tfs=sorted(set(re.findall(r'\b(M1|M5|M15|M30|H1|H4|D1|W1)\b',text,re.I)))
    return StrategyIR(st,symbols,tfs,[],[],{},["semantic_parser_not_implemented"],0.0,None)

def source_pipeline(path: str, data_registry=None, costs=None, validation=None):
    ir=analyze_source(path)
    return {
      "status":"ANALYZED_NOT_BACKTESTED",
      "source":path,"ir":asdict(ir),"data_resolution":"PENDING",
      "primary_engine":"NautilusTrader","reference_engine":"quantis_bt",
      "cost_model":costs or {},
      "validation_plan":validation or {"wfa":True,"oos":True,"monte_carlo":True},
      "warning":"No PASS/HOLD/REJECT is valid until data resolution, Nautilus execution, costs, WFA/OOS and Monte Carlo complete."
    }

if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument("source");args=ap.parse_args()
    print(json.dumps(source_pipeline(args.source),indent=2,ensure_ascii=False))
