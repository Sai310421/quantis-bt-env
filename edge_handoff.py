"""Create validation requests, never mark research candidates as tradable."""
import argparse
import hashlib
import json
from pathlib import Path
from data_registry import DataRegistry

def handoff(report, registry):
    if report.get("kind")!="OHLC_RESEARCH" or report.get("execution_approved") is not False:
        raise ValueError("invalid research report")
    for key in ("symbol","timeframe","source_sha256"):
        if not report.get(key):raise ValueError("missing "+key)
    ds=registry.resolve(report["symbol"],report["timeframe"],"entry_validation")
    requests=[]
    for candidate in report["candidates"]:
        if candidate["status"]!="TICK_CANDIDATE":continue
        for entry in ("next_quote","retest","confirmation"):
            requests.append({"edge":candidate,"entry_logic":entry,
                             "status":"PENDING_IMPLEMENTATION_AND_TICK_BT",
                             "execution_approved":False})
    return {"kind":"TICK_VALIDATION_REQUESTS","dataset":vars(ds),
            "research_sha256":hashlib.sha256(json.dumps(report,sort_keys=True).encode()).hexdigest(),
            "cashback_included":False,"requests":requests,"execution_approved":False}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--report",required=True);p.add_argument("--catalog",required=True);p.add_argument("--output",required=True)
    a=p.parse_args()
    result=handoff(json.loads(Path(a.report).read_text()),DataRegistry(a.catalog))
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False))
