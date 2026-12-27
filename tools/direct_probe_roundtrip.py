"""Convert the actual upstream 4-hour probe artifact and audit exact Tick parity."""
import argparse,json
from pathlib import Path
from direct_catalog_gate import sha,require,raw_rows,catalog_rows,compare_catalog_tick
from direct_catalog_builder import build_direct_catalog

def run(raw,catalog):
    raw=Path(raw);probe=json.loads((raw/"probe.json").read_text())
    require(probe.get("scope")=="CONNECTIVITY_ONLY","probe_scope_invalid")
    rows={};total=0
    for h in probe["hours"]:
        require(h["status"]=="FETCHED","probe_not_complete")
        d=rows.setdefault(h["day"],{"verified_hours":{},"ticks":0})
        require(str(h["hour"]) not in d["verified_hours"],"duplicate_probe_hour")
        d["verified_hours"][str(h["hour"])]={k:h[k] for k in ("url","sha256","ticks")}
        d["ticks"]+=h["ticks"];total+=h["ticks"]
    c=raw/"probe_calendar.json";c.write_text(json.dumps({"symbol":"XAUUSD","status":"PROBE_ONLY","days":{d:sorted(map(int,r["verified_hours"])) for d,r in rows.items()}},sort_keys=True))
    cp=sha(c.read_bytes())
    r=raw/"probe_receipt.json";r.write_text(json.dumps({"calendar_sha256":cp,"status":"PROBE_ONLY","incomplete_days":[],"days":rows,"total_ticks":total},sort_keys=True))
    rp=sha(r.read_bytes())
    build_direct_catalog(raw,catalog,c,r,calendar_sha256=cp,receipt_sha256=rp)
    target=iter(catalog_rows(catalog));n=0
    for d,row in sorted(rows.items()):
        for h,v in sorted(row["verified_hours"].items(),key=lambda x:int(x[0])):
            for src in raw_rows(raw,d,int(h),v):
                compare_catalog_tick(src,next(target,None));n+=1
    require(next(target,None) is None and n==total,"probe_parity_count_mismatch")
    from nautilus_trader.persistence.catalog import ParquetDataCatalog
    ticks=ParquetDataCatalog(str(Path(catalog).resolve())).quote_ticks(instrument_ids=["XAUUSD.SIM"])
    require(len(ticks)==n,"nautilus_catalog_read_count_mismatch")
    return {"status":"PROBE_ROUNDTRIP_PASS_NOT_CERTIFIED","ticks":n,"hours":sum(len(x["verified_hours"]) for x in rows.values()),"raw_probe_sha256":sha((raw/"probe.json").read_bytes()),"calendar_sha256":cp,"receipt_sha256":rp}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--raw",required=True);p.add_argument("--catalog",required=True);a=p.parse_args()
    print(json.dumps(run(a.raw,a.catalog)))
