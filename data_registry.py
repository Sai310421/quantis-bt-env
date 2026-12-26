from dataclasses import dataclass
from pathlib import Path
import json

@dataclass
class DataSet:
    symbol:str; timeframe:str; path:str; kind:str="bar"; bid_ask:bool=False

class DataRegistry:
    def __init__(self, catalog="data/catalog.json"):
        self.catalog=Path(catalog)
        self.items=[]
        if self.catalog.exists():
            raw=json.loads(self.catalog.read_text(encoding="utf-8"))
            self.items=[DataSet(**x) for x in raw.get("datasets",[])]
    def resolve(self,symbol,timeframe,purpose=None):
        hits=[x for x in self.items if x.symbol.upper()==symbol.upper() and x.timeframe.upper()==timeframe.upper()]
        if purpose is not None:
            if purpose == "edge_research":
                hits=[x for x in hits if x.kind.lower() in ("bar","ohlc")]
            elif purpose in ("tick_edge_research","entry_validation","execution_bt"):
                hits=[x for x in hits if x.kind.lower()=="tick" and x.bid_ask]
            else:
                raise ValueError(f"Unknown data purpose: {purpose}")
        if not hits: raise FileNotFoundError(f"No registered dataset for {symbol}/{timeframe}")
        return sorted(hits,key=lambda x:(not x.bid_ask, x.kind!="tick"))[0]
