"""Standalone research CLI for Orca/QUANTIS; JSON input -> auditable JSON output."""
import argparse
import hashlib
import json
from pathlib import Path
from derivatives_risk import portfolio_review, RESEARCH

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args(argv)
    rc=0
    try:
        raw=a.input.read_bytes()
        h=hashlib.sha256(raw).hexdigest()
        try:
            result=portfolio_review(json.loads(raw))
            result["input_sha256"]=h
            # JSON serialization must also fail closed.
            json.dumps(result,allow_nan=False)
        except (ValueError,KeyError,TypeError,OverflowError,ZeroDivisionError,AttributeError) as e:
            result={"status":"BLOCKED","reason":str(e),"input_sha256":h,**RESEARCH}
            rc=2
    except OSError as e:
        result={"status":"BLOCKED","reason":str(e),**RESEARCH};rc=2
    a.output.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.output.with_suffix(a.output.suffix+".tmp")
    tmp.write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8");tmp.replace(a.output)
    print(json.dumps({"status":result["status"],"output":str(a.output),**RESEARCH}))
    return rc

if __name__=="__main__":raise SystemExit(main())
