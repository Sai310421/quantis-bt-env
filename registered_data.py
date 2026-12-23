"""Phase 5 registered market-data resolver. Raw Bid/Ask is mandatory for XAUUSD acceptance."""
from dataclasses import dataclass
@dataclass(frozen=True)
class RegisteredData:
    repository:str;symbol:str;kind:str;engine:str;version:str;chunks:tuple;cache_prefix:str;ohlc_fallback:bool=False
XAUUSD_90D=RegisteredData("Sai310421/xauusd-data","XAUUSD","RAW_BIDASK","NautilusTrader","1.230.0",("a","b","c","d"),"xauusd-raw-bidask-20260225-90bd-")
def resolve_registered(symbol,timeframe,require_bidask=True):
    if symbol.upper().replace("/","")!="XAUUSD":raise FileNotFoundError("registered_symbol_missing:"+symbol)
    if require_bidask and XAUUSD_90D.kind!="RAW_BIDASK":raise RuntimeError("raw_bidask_required")
    return {"repository":XAUUSD_90D.repository,"symbol":"XAUUSD","timeframe":timeframe.upper(),"kind":XAUUSD_90D.kind,"engine":XAUUSD_90D.engine,"version":XAUUSD_90D.version,"chunks":list(XAUUSD_90D.chunks),"cache_prefix":XAUUSD_90D.cache_prefix,"ohlc_fallback":False}