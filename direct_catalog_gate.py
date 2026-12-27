"""Independent direct BI5 -> Nautilus QuoteTick audit. No mirror or OHLC fallback.

Calendar and receipt SHA-256 must be obtained outside the supplied data directory.
A source receipt is not by itself proof of market completeness.
"""
import datetime as dt
import hashlib
import json
import lzma
import math
import struct
from pathlib import Path
from zoneinfo import ZoneInfo

from master_catalog_gate import tree_digest, CatalogGateError

REC=struct.Struct(">3I2f")
HOUR=3_600_000_000_000
NY=ZoneInfo("America/New_York")
HOST="https://datafeed.dukascopy.com/datafeed/XAUUSD"
SCALE=10**16

def require(ok,reason):
    if not ok: raise CatalogGateError(reason)

def sha(b): return hashlib.sha256(b).hexdigest()

def read_pinned(path,pin):
    b=Path(path).read_bytes()
    require(sha(b)==pin,"independent_digest_mismatch:"+Path(path).name)
    return json.loads(b)

def epoch_hour(day,h):
    return int(dt.datetime.combine(dt.date.fromisoformat(day),dt.time(h),dt.timezone.utc).timestamp())*10**9

def session_date(ns):
    local=dt.datetime.fromtimestamp(ns//10**9,dt.timezone.utc).astimezone(NY)
    return (local.date()+dt.timedelta(days=int(local.hour>=18))).isoformat()

def raw_rows(root, day, h, receipt):
    d=dt.date.fromisoformat(day)
    path=Path(root)/"hourly"/day/f"{h:02d}.bi5"
    raw=path.read_bytes()
    require(receipt.get("url")==f"{HOST}/{d.year}/{d.month-1:02d}/{d.day:02d}/{h:02d}h_ticks.bi5","raw_url_mismatch")
    require(sha(raw)==receipt.get("sha256"),"raw_hour_hash_mismatch")
    plain=lzma.decompress(raw)
    require(bool(plain) and len(plain)%REC.size==0,"truncated_or_empty_bi5")
    require(len(plain)//REC.size==receipt.get("ticks"),"hour_count_mismatch")
    base=epoch_hour(day,h);previous=-1
    for ms,ask,bid,av,bv in REC.iter_unpack(plain):
        require(previous<=ms<3600000 and 0<bid<=ask and all(math.isfinite(v) and v>=0 for v in (av,bv)),"invalid_source_tick")
        previous=ms
        yield base+ms*10**6,bid*10**13,ask*10**13,bv,av

def catalog_rows(root):
    import pyarrow.parquet as pq
    folder=Path(root)/"data"/"quote_tick"/"XAUUSD.SIM"
    paths=sorted(folder.glob("*.parquet"))
    require(bool(paths),"direct_quote_files_missing")
    require(set(Path(root).rglob("*.parquet"))==set(paths)|set((Path(root)/"data"/"currency_pair"/"XAUUSD.SIM").glob("*.parquet")),"unexpected_catalog_parquet")
    fields=["ts_event","ts_init","bid_price","ask_price","bid_size","ask_size"]
    prior=-1
    for p in paths:
        f=pq.ParquetFile(p);meta=f.schema_arrow.metadata or {}
        require(meta.get(b"instrument_id")==b"XAUUSD.SIM" and meta.get(b"price_precision")==b"3","catalog_metadata_mismatch")
        for batch in f.iter_batches(batch_size=65536,columns=fields):
            for ts,ti,b,a,bv,av in zip(*(batch.column(i).to_pylist() for i in range(6))):
                require(type(ts) is int and ts==ti and ts>=prior,"catalog_timestamp_mismatch")
                prior=ts
                def fixed(v,signed):
                    require(isinstance(v,bytes) and len(v)==16,"catalog_fixed_point_required")
                    return int.from_bytes(v,"little",signed=signed)
                yield ts,fixed(b,True),fixed(a,True),fixed(bv,False),fixed(av,False)

def compare_catalog_tick(src,dst):
    require(dst is not None and dst[:3]==src[:3],"catalog_quote_price_time_or_order_mismatch")
    require(all(struct.pack(">f",x/SCALE)==struct.pack(">f",y) for x,y in zip(dst[3:],src[3:])),"catalog_raw_size_mismatch")

def audit_direct_catalog(root,catalog,calendar_path,receipt_path,*,calendar_sha256,receipt_sha256,required_sessions=90):
    cal=read_pinned(calendar_path,calendar_sha256)
    rec=read_pinned(receipt_path,receipt_sha256)
    require(cal.get("symbol")=="XAUUSD" and cal.get("status")=="INDEPENDENTLY_VERIFIED" and bool(cal.get("source_reference")),"independent_market_calendar_required")
    require(rec.get("schema")=="duka-hour-repair/1" and rec.get("calendar_sha256")==calendar_sha256 and rec.get("status")=="RAW_HOURS_COMPLETE_PENDING_INDEPENDENT_CERTIFICATION" and rec.get("incomplete_days")==[],"complete_hour_receipt_required")
    days=cal["days"];rs=rec["days"];dates=sorted(dt.date.fromisoformat(d) for d in days)
    require(bool(dates) and len(dates)==(dates[-1]-dates[0]).days+1 and set(days)==set(rs),"calendar_day_inventory_mismatch")
    sessions=set();hours=0;total=0;first=None;last=None
    actual=iter(catalog_rows(catalog))
    for day,hours_list in sorted(days.items()):
        require(isinstance(hours_list,list) and len(hours_list)==len(set(hours_list)) and all(type(h) is int and 0<=h<24 for h in hours_list),"invalid_calendar_hour")
        r=rs[day];expected="RAW_HOURS_COMPLETE" if hours_list else "SCHEDULED_CLOSED"
        require(r.get("status")==expected and r.get("day")==day and set(r.get("verified_hours",{}))=={str(h) for h in hours_list},"hour_receipt_inventory_mismatch")
        day_count=0
        for h in sorted(hours_list):
            for src in raw_rows(root,day,h,r["verified_hours"][str(h)]):
                dst=next(actual,None)
                compare_catalog_tick(src,dst)
                first=src[0] if first is None else first;last=src[0];day_count+=1
            hours+=1;sessions.add(session_date(epoch_hour(day,h)))
        require(day_count==r.get("ticks",0),"day_count_mismatch")
        total+=day_count
        print(f"DIRECT_CATALOG_HEARTBEAT day={day} hours={hours} cumulative_ticks={total}",flush=True)
    require(next(actual,None) is None,"unexpected_catalog_extra_ticks")
    require(total>0 and total==rec.get("total_ticks"),"total_tick_count_mismatch")
    require(len(sessions)>=required_sessions,"insufficient_market_sessions")
    # Full-session boundary must be explicit and independently approved.
    require(set(cal.get("complete_session_dates",[]))==sessions,"complete_session_inventory_required")
    return {"status":"CERTIFIED","symbol":"XAUUSD","kind":"RAW_BIDASK","observed_trading_days":len(sessions),"raw_event_count":total,
            "first_ts_ns":first,"last_ts_ns":last,"catalog_identity":tree_digest(catalog),"ohlc_fallback":False,
            "independent_quote_scan":True,"source_archive_digest_verified":True,"verified_open_hour_count":hours,
            "calendar_sha256":calendar_sha256,"receipt_sha256":receipt_sha256,"price_time_size_parity":True,
            "size_semantics":"RAW_SOURCE_SIZE_NO_BROKER_DEPTH_ASSERTION"}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    for name in ("raw-root","catalog","calendar","receipt","calendar-sha256","receipt-sha256"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    print(json.dumps(audit_direct_catalog(a.raw_root,a.catalog,a.calendar,a.receipt,calendar_sha256=a.calendar_sha256,receipt_sha256=a.receipt_sha256),indent=2))
