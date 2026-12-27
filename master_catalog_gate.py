"""Fail-closed Phase-5 gate: registration is NOT proof of a usable Raw Bid/Ask catalog.

Catalog metadata may be indexed without available quote data. Certification requires
the original local chunk directories, their manifests and independently recomputed bytes.
"""
import hashlib
from evidence_gate import SHA256,sha256_file
from quote_audit import scan_quote_parquet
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

def audit_master_catalog(index_path, chunk_root, *, required_days=90, trusted_archive_digests=None, archive_root=None, trusted_catalog_digests=None, trusted_open_hours=None):
    index=json.loads(Path(index_path).read_text(encoding="utf-8"))
    if index.get("status")!="CERTIFIED":
        raise CatalogGateError("catalog_not_certified:"+str(index.get("status")))
    if index.get("instrument_id")!="XAUUSD.SIM":
        raise CatalogGateError("unexpected_instrument")
    if index.get("unverified_open_hours",0)!=0:
        raise CatalogGateError("unverified_open_hours")
    chunks=index.get("chunks",{})
    if not index.get("dataset_id"):raise CatalogGateError("dataset_identity_missing")
    if not chunks or set(chunks)!={"a","b","c","d"}:
        raise CatalogGateError("four_chunk_inventory_required")
    actual=[];all_days=set();all_hours=set();total=0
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
        if not SHA256.fullmatch(str(m.get("archive_sha256", ""))):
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
        try:
            scanned=scan_quote_parquet(directory)
        except (ValueError,OSError,ImportError) as exc:
            raise CatalogGateError("independent_quote_scan_failed:"+name+":"+str(exc)) from exc
        if (scanned["ticks"]!=ticks or scanned["first_ts_ns"]!=first or scanned["last_ts_ns"]!=last or set(scanned["utc_trading_dates"])!=set(days)):
            raise CatalogGateError("independent_quote_inventory_mismatch:"+name)
        # Digest pins must be obtained independently of the untrusted catalog index.
        expected_archive=(trusted_archive_digests or {}).get(name)
        if expected_archive != m["archive_sha256"] or archive_root is None:
            raise CatalogGateError("source_archive_authentication_missing:"+name)
        archive=Path(archive_root)/(name+".zip")
        if not archive.is_file() or sha256_file(archive)!=expected_archive:
            raise CatalogGateError("source_archive_digest_mismatch:"+name)
        if (trusted_catalog_digests or {}).get(name)!=digest:
            raise CatalogGateError("independent_catalog_derivation_pin_missing_or_mismatch:"+name)
        all_hours.update(scanned["utc_quote_hours"])
        all_days.update(days)
        total+=ticks
        print(f"CATALOG_HEARTBEAT chunk={name} cumulative_ticks={total} unique_utc_days={len(all_days)}",flush=True)
        actual.append((first,last,name))
    actual.sort()
    if any(left[1]>=right[0] for left,right in zip(actual,actual[1:])):
        raise CatalogGateError("overlapping_chunk_intervals")
    if len(all_days)<required_days:
        raise CatalogGateError("insufficient_observed_trading_days:"+str(len(all_days)))
    # UTC epoch-hour set is obtained independently of this index and the quote files.
    # A day with even a single quote does not prove full-session coverage.
    if not isinstance(trusted_open_hours,(list,tuple,set)) or not trusted_open_hours or any(type(x) is not int for x in trusted_open_hours):
        raise CatalogGateError("independent_market_open_hour_inventory_required")
    expected_hours=set(trusted_open_hours)
    if all_hours!=expected_hours:
        missing=sorted(expected_hours-all_hours);unexpected=sorted(all_hours-expected_hours)
        raise CatalogGateError(f"market_hour_coverage_mismatch:missing={len(missing)}:unexpected={len(unexpected)}:first_missing={missing[:10]}:first_unexpected={unexpected[:10]}")
    if total!=int(index.get("total_ticks",0)):
        raise CatalogGateError("index_total_tick_count_mismatch")
    return {"status":"CERTIFIED","symbol":"XAUUSD","kind":"RAW_BIDASK",
            "observed_trading_days":len(all_days),"raw_event_count":total,
            "first_ts_ns":actual[0][0],"last_ts_ns":actual[-1][1],
            "catalog_identity":index.get("dataset_id"),"ohlc_fallback":False,
            "independent_quote_scan":True,"source_archive_digest_verified":True,"verified_open_hour_count":len(expected_hours)}

if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("--index",required=True)
    ap.add_argument("--chunks",required=True)
    ap.add_argument("--required-days",type=int,default=90)
    ap.add_argument("--trusted-archive-digests",required=True)
    ap.add_argument("--archive-root",required=True)
    ap.add_argument("--trusted-catalog-digests",required=True)
    ap.add_argument("--trusted-open-hours",required=True,help="Independently verified UTC epoch-hour JSON list")
    a=ap.parse_args()
    print(json.dumps(audit_master_catalog(a.index,a.chunks,required_days=a.required_days,trusted_archive_digests=json.loads(Path(a.trusted_archive_digests).read_text()),archive_root=a.archive_root,trusted_catalog_digests=json.loads(Path(a.trusted_catalog_digests).read_text()),trusted_open_hours=json.loads(Path(a.trusted_open_hours).read_text())),indent=2))
