import json,lzma,struct
from pathlib import Path
import pytest
import pyarrow as pa
import pyarrow.parquet as pq
from direct_catalog_gate import audit_direct_catalog,sha,epoch_hour,REC,SCALE,CatalogGateError

def fixture(tmp_path,*,bad=None):
    day="2026-08-24";h=12;root=tmp_path/"raw";rp=root/"hourly"/day/"12.bi5";rp.parent.mkdir(parents=True)
    data=lzma.compress(REC.pack(100,3300120,3300000,1.5,2.25)*2);rp.write_bytes(data)
    calendar={"symbol":"XAUUSD","status":"INDEPENDENTLY_VERIFIED","source_reference":"TEST FIXTURE ONLY","days":{day:[12]},"complete_session_dates":[day]}
    c=tmp_path/"calendar.json";c.write_text(json.dumps(calendar));cp=sha(c.read_bytes())
    report={"schema":"duka-hour-repair/1","calendar_sha256":cp,"status":"RAW_HOURS_COMPLETE_PENDING_INDEPENDENT_CERTIFICATION","incomplete_days":[],"total_ticks":2,"days":{day:{"day":day,"status":"RAW_HOURS_COMPLETE","ticks":2,"verified_hours":{"12":{"url":"https://datafeed.dukascopy.com/datafeed/XAUUSD/2026/07/24/12h_ticks.bi5","sha256":sha(data),"ticks":2}}}}}
    r=tmp_path/"receipt.json";r.write_text(json.dumps(report));pin=sha(r.read_bytes())
    cat=tmp_path/"catalog";p=cat/"data/quote_tick/XAUUSD.SIM/00.parquet";p.parent.mkdir(parents=True)
    ts=epoch_hour(day,h)+100*10**6
    def fixed(v):return int(v).to_bytes(16,"little")
    row={"ts_event":ts,"ts_init":ts,"bid_price":fixed(3300000*10**13),"ask_price":fixed(3300120*10**13),"bid_size":fixed(2.25*SCALE),"ask_size":fixed(1.5*SCALE)}
    rows=[row.copy(),row.copy()]
    if bad=="price":rows[1]["ask_price"]=fixed(3300121*10**13)
    if bad=="size":rows[1]["bid_size"]=fixed(3*SCALE)
    if bad=="drop":rows.pop()
    if bad=="add":rows.append(row.copy())
    if bad=="raw":rp.write_bytes(data+b"tamper")
    if bad=="pin":pin="0"*64
    schema=pa.schema([("ts_event",pa.uint64()),("ts_init",pa.uint64())]+[(k,pa.binary(16)) for k in ["bid_price","ask_price","bid_size","ask_size"]],metadata={b"instrument_id":b"XAUUSD.SIM",b"price_precision":b"3"})
    pq.write_table(pa.Table.from_pylist(rows,schema=schema),p)
    return root,cat,c,r,cp,pin

def test_exact_duplicate_retention(tmp_path):
    root,cat,c,r,cp,pin=fixture(tmp_path)
    x=audit_direct_catalog(root,cat,c,r,calendar_sha256=cp,receipt_sha256=pin,required_sessions=1)
    assert x["raw_event_count"]==2 and x["price_time_size_parity"]

@pytest.mark.parametrize("bad,reason",[("price","price_time"),("size","raw_size"),("drop","price_time"),("add","extra_ticks"),("raw","hash_mismatch"),("pin","digest_mismatch")])
def test_gate_rejects_mutation(tmp_path,bad,reason):
    root,cat,c,r,cp,pin=fixture(tmp_path,bad=bad)
    with pytest.raises(CatalogGateError,match=reason):
        audit_direct_catalog(root,cat,c,r,calendar_sha256=cp,receipt_sha256=pin,required_sessions=1)

def test_session_minimum(tmp_path):
    root,cat,c,r,cp,pin=fixture(tmp_path)
    with pytest.raises(CatalogGateError,match="insufficient_market_sessions"):
        audit_direct_catalog(root,cat,c,r,calendar_sha256=cp,receipt_sha256=pin,required_sessions=90)

def test_nautilus_writer_roundtrip(tmp_path):
    pytest.importorskip("nautilus_trader")
    from direct_catalog_builder import build_direct_catalog
    from nautilus_trader.persistence.catalog import ParquetDataCatalog
    root,_,c,r,cp,pin=fixture(tmp_path)
    out=tmp_path/"built"
    result=build_direct_catalog(root,out,c,r,calendar_sha256=cp,receipt_sha256=pin)
    assert result["status"]=="BUILT_PENDING_INDEPENDENT_AUDIT"
    x=audit_direct_catalog(root,out,c,r,calendar_sha256=cp,receipt_sha256=pin,required_sessions=1)
    assert x["raw_event_count"]==2
    ticks=ParquetDataCatalog(str(out)).quote_ticks(instrument_ids=["XAUUSD.SIM"])
    assert len(ticks)==2 and ticks[0].bid_price==ticks[1].bid_price
