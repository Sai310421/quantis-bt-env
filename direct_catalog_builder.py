"""Create a fresh Nautilus catalog from pinned BI5 receipts; never certify it."""
import struct
import tempfile
from pathlib import Path

from direct_catalog_gate import raw_rows, read_pinned, require, SCALE

def build_direct_catalog(raw_root,catalog,calendar_path,receipt_path,*,calendar_sha256,receipt_sha256):
    from nautilus_trader.model.currencies import XAU, USD
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.identifiers import InstrumentId, Symbol
    from nautilus_trader.model.instruments import CurrencyPair
    from nautilus_trader.model.objects import Price, Quantity
    from nautilus_trader.persistence.catalog import ParquetDataCatalog
    cal=read_pinned(calendar_path,calendar_sha256);rec=read_pinned(receipt_path,receipt_sha256)
    require(cal.get("symbol")=="XAUUSD" and rec.get("calendar_sha256")==calendar_sha256,"source_binding_missing")
    require(rec.get("status") in ("RAW_HOURS_COMPLETE_PENDING_INDEPENDENT_CERTIFICATION","PROBE_ONLY") and rec.get("incomplete_days")==[],"complete_raw_receipt_required")
    require(set(cal["days"])==set(rec["days"]),"calendar_receipt_mismatch")
    out=Path(catalog).resolve()
    require(not out.exists(),"fresh_catalog_directory_required")
    out.parent.mkdir(parents=True,exist_ok=True)
    iid=InstrumentId.from_str("XAUUSD.SIM")
    def q(v):
        x=Quantity.from_str(f"{v:.9f}")
        require(struct.pack(">f",float(x))==struct.pack(">f",v),"raw_size_cannot_be_preserved")
        return x
    # This is the data encoding instrument, not a broker account specification.
    instrument=CurrencyPair(iid,Symbol("XAUUSD"),XAU,USD,3,9,Price.from_str("0.001"),Quantity.from_str("0.000000001"),0,0)
    total=0
    with tempfile.TemporaryDirectory(prefix="direct-catalog-",dir=out.parent) as tmp:
        stage=Path(tmp)/"catalog";stage.mkdir()
        cat=ParquetDataCatalog(str(stage));cat.write_data([instrument])
        for day,hs in sorted(cal["days"].items()):
            row=rec["days"][day]
            require(set(row["verified_hours"])=={str(h) for h in hs},"hour_receipt_inventory_mismatch")
            count=0
            for h in sorted(hs):
                ticks=[]
                for ts,b,a,bv,av in raw_rows(raw_root,day,h,row["verified_hours"][str(h)]):
                    ticks.append(QuoteTick(iid,Price.from_str(f"{b/SCALE:.3f}"),Price.from_str(f"{a/SCALE:.3f}"),q(bv),q(av),ts,ts))
                cat.write_data(ticks);count+=len(ticks)
            require(count==row.get("ticks",0),"day_count_mismatch")
            total+=count
            print(f"DIRECT_BUILD_HEARTBEAT day={day} cumulative_ticks={total}",flush=True)
        require(total>0 and total==rec.get("total_ticks"),"source_total_mismatch")
        stage.rename(out)
    return {"status":"BUILT_PENDING_INDEPENDENT_AUDIT","raw_event_count":total,"catalog":str(out)}

if __name__=="__main__":
    import argparse,json
    p=argparse.ArgumentParser()
    for n in ("raw-root","catalog","calendar","receipt","calendar-sha256","receipt-sha256"):
        p.add_argument("--"+n,required=True)
    a=p.parse_args()
    print(json.dumps(build_direct_catalog(a.raw_root,a.catalog,a.calendar,a.receipt,calendar_sha256=a.calendar_sha256,receipt_sha256=a.receipt_sha256)))
