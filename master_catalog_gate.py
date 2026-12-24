"""Fail-closed Phase-5 gate: registration is NOT proof of a usable Raw Bid/Ask catalog.

Catalog metadata may be indexed without available quote data. Certification requires
the original local chunk directories, their manifests and independently recomputed bytes.
"""
import hashlib
import json
from pathlib import Path

class CatalogGateError(RuntimeError):
    pass

def tree_digest(root):
    root=Path(root)
    h=hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name=="catalog_manifest.json":
            continue
        h.update(p.relative_to(root).as_posix().encode())
        with p.open("rb") as f:
            while True:
                chunk=f.read(1024*1024)
                if not chunk:break
                h.update(chunk)
    return h.hexdigest()

def audit_master_catalog(index_path, chunk_root, *, required_days=90):
    index=json.loads(Path(index_path).read_text(encoding="utf-8"))
    if index.get("status")!="CERTIFIED":
        raise CatalogGateError("catalog_not_certified:"+str(index.get("status")))
    if index.get("instrument_id")!="XAUUSD.SIM":
        raise CatalogGateError("unexpected_instrument")
    if index.get("unverified_open_hours",0)!=0:
        raise CatalogGateError("unverified_open_hours")
    chunks=index.get("chunks",{})
    if not chunks or set(chunks)!={"a","b","c","d"}:
        raise CatalogGateError("four_chunk_inventory_required")
    actual=[];all_days=set();total=0
    for name in "abcd":
        expected=chunks[name]
        directory=Path(chunk_root)/("xauusd-mirror-v4-"+name)
        manifest_path=directory/"catalog_manifest.json"
        if not manifest_path.is_file():
            raise CatalogGateError("missing_catalog_manifest:"+name)
        m=json.loads(manifest_path.read_text(encoding="utf-8"))
        if m.get("status")!="COMPLETE" or m.get("data_kind")!="RAW_BIDASK" or m.get("ohlc_resample_used") is not False:
            raise CatalogGateError("raw_bidask_manifest_invalid:"+name)
        if m.get("chunk")!=name or m.get("instrument_id")!="XAUUSD.SIM":
            raise CatalogGateError("chunk_identity_mismatch:"+name)
        if m.get("deduplicate_used") is not False or m.get("fill_missing_used") is not False:
            raise CatalogGateError("quote_mutation_detected:"+name)
        if not m.get("archive_sha256"):
            raise CatalogGateError("original_archive_digest_missing:"+name)
        hours=m.get("stats",{}).get("XAUUSD",{}).get("hourly_coverage",[])
        if len(hours)!=768 or any(x.get("status") not in ("MIRROR_QUOTE","SCHEDULED_CLOSED") for x in hours):
            raise CatalogGateError("unverified_hourly_coverage:"+name)
        digest=tree_digest(directory)
        if digest!=expected.get("catalog_sha256") or digest!=m.get("catalog_sha256"):
            raise CatalogGateError("catalog_hash_mismatch:"+name)
        first,last=int(m["first_ts_ns"]),int(m["last_ts_ns"])
        if first>=last:raise CatalogGateError("invalid_interval:"+name)
        ticks=int(m.get("ticks",0))
        if ticks<=0 or ticks!=int(expected.get("ticks",0)):
            raise CatalogGateError("tick_count_mismatch:"+name)
        if first!=int(expected.get("first_ts_ns",first)) or last!=int(expected.get("last_ts_ns",last)):
            raise CatalogGateError("index_time_mismatch:"+name)
        days=m.get("utc_trading_dates")
        # A count is not independently auditable for overlapping chunks.
        if not isinstance(days,list) or len(days)!=len(set(days)):
            raise CatalogGateError("unique_trading_day_inventory_missing:"+name)
        all_days.update(days)
        total+=ticks
        actual.append((first,last,name))
    actual.sort()
    if any(left[1]>=right[0] for left,right in zip(actual,actual[1:])):
        raise CatalogGateError("overlapping_chunk_intervals")
    if len(all_days)<required_days:
        raise CatalogGateError("insufficient_observed_trading_days:"+str(len(all_days)))
    if total!=int(index.get("total_ticks",0)):
        raise CatalogGateError("index_total_tick_count_mismatch")
    return {"status":"CERTIFIED","symbol":"XAUUSD","kind":"RAW_BIDASK",
            "observed_trading_days":len(all_days),"raw_event_count":total,
            "first_ts_ns":actual[0][0],"last_ts_ns":actual[-1][1],
            "catalog_identity":index.get("dataset_id"),"ohlc_fallback":False}

if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("--index",required=True)
    ap.add_argument("--chunks",required=True)
    ap.add_argument("--required-days",type=int,default=90)
    a=ap.parse_args()
    print(json.dumps(audit_master_catalog(a.index,a.chunks,required_days=a.required_days),indent=2))
