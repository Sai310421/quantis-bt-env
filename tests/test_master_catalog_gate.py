import json
import hashlib
from datetime import datetime,timedelta,timezone
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from master_catalog_gate import audit_master_catalog,tree_digest,CatalogGateError

def _trusted_hours():
    return [int((datetime(2026,1,1,12,tzinfo=timezone.utc)+timedelta(days=i)).timestamp())//3600 for i in range(92)]

def _fixture(tmp_path):
    chunks={}; pins={}; archives=tmp_path/"archives";archives.mkdir()
    root=tmp_path/"catalog"
    for i,name in enumerate("abcd"):
        folder=root/("xauusd-mirror-v4-"+name)
        folder.mkdir(parents=True)
        dates=[(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(days=i*23+j)).date().isoformat() for j in range(23)]
        stamps=[int(datetime.fromisoformat(d+"T12:00:00+00:00").timestamp())*10**9 for d in dates]
        start,last=stamps[0],stamps[-1]
        quote=folder/"data"/"quote_tick"/"XAUUSD.SIM"/"quotes.parquet"
        quote.parent.mkdir(parents=True)
        pq.write_table(pa.table({"ts_event":stamps,"bid_price":[3300.0]*23,"ask_price":[3300.1]*23}),quote)
        archive=archives/(name+".zip");archive.write_bytes(quote.read_bytes());pins[name]=hashlib.sha256(archive.read_bytes()).hexdigest()
        manifest={"status":"COMPLETE","data_kind":"RAW_BIDASK","ohlc_resample_used":False,
                  "chunk":name,"instrument_id":"XAUUSD.SIM","deduplicate_used":False,
                  "fill_missing_used":False,"archive_sha256":pins[name],
                  "stats":{"XAUUSD":{"hourly_coverage":[{"status":"MIRROR_QUOTE"}]*768}},
                  "ticks":23,"first_ts_ns":start,"last_ts_ns":last,"utc_trading_dates":dates}
        digest=tree_digest(folder)
        manifest["catalog_sha256"]=digest
        (folder/"catalog_manifest.json").write_text(json.dumps(manifest))
        chunks[name]={"ticks":23,"catalog_sha256":digest,"first_ts_ns":start,"last_ts_ns":last}
    index={"status":"CERTIFIED","instrument_id":"XAUUSD.SIM","unverified_open_hours":0,
           "dataset_id":"fixture-raw","total_ticks":92,"chunks":chunks}
    path=tmp_path/"master_index.json"
    path.write_text(json.dumps(index))
    return path,root,index,pins,archives

def test_certified_fixture_requires_real_file_hash_and_unique_trading_days(tmp_path):
    path,root,_,pins,archives=_fixture(tmp_path)
    result=audit_master_catalog(path,root,trusted_archive_digests=pins,archive_root=archives,trusted_catalog_digests={k:v["catalog_sha256"] for k,v in json.loads(path.read_text())["chunks"].items()},trusted_open_hours=_trusted_hours())
    assert result["status"]=="CERTIFIED"
    assert result["observed_trading_days"]==92
    assert result["raw_event_count"]==92
    assert result["ohlc_fallback"] is False

def test_research_only_index_fails_even_with_matching_chunks(tmp_path):
    path,root,index,pins,archives=_fixture(tmp_path)
    index["status"]="RESEARCH_NOT_CERTIFIED"
    path.write_text(json.dumps(index))
    with pytest.raises(CatalogGateError,match="catalog_not_certified"):
        audit_master_catalog(path,root,trusted_archive_digests=pins,archive_root=archives,trusted_catalog_digests={k:v["catalog_sha256"] for k,v in json.loads(path.read_text())["chunks"].items()},trusted_open_hours=_trusted_hours())

def test_missing_shard_files_fail_closed(tmp_path):
    path,root,_,pins,archives=_fixture(tmp_path)
    (root/"xauusd-mirror-v4-a"/"data"/"quote_tick"/"XAUUSD.SIM"/"quotes.parquet").unlink()
    with pytest.raises(CatalogGateError,match="catalog_hash_mismatch"):
        audit_master_catalog(path,root,trusted_archive_digests=pins,archive_root=archives,trusted_catalog_digests={k:v["catalog_sha256"] for k,v in json.loads(path.read_text())["chunks"].items()},trusted_open_hours=_trusted_hours())

def test_unverified_open_hour_fails(tmp_path):
    path,root,index,pins,archives=_fixture(tmp_path)
    index["unverified_open_hours"]=1
    path.write_text(json.dumps(index))
    with pytest.raises(CatalogGateError,match="unverified_open_hours"):
        audit_master_catalog(path,root,trusted_archive_digests=pins,archive_root=archives,trusted_catalog_digests={k:v["catalog_sha256"] for k,v in json.loads(path.read_text())["chunks"].items()},trusted_open_hours=_trusted_hours())

def test_count_only_days_not_accepted(tmp_path):
    path,root,_,pins,archives=_fixture(tmp_path)
    p=root/"xauusd-mirror-v4-a"/"catalog_manifest.json"
    m=json.loads(p.read_text())
    del m["utc_trading_dates"]
    m["utc_trading_days_present"]=23
    p.write_text(json.dumps(m))
    with pytest.raises(CatalogGateError,match="unique_trading_day_inventory_missing"):
        audit_master_catalog(path,root,trusted_archive_digests=pins,archive_root=archives,trusted_catalog_digests={k:v["catalog_sha256"] for k,v in json.loads(path.read_text())["chunks"].items()},trusted_open_hours=_trusted_hours())


def test_manifest_counts_cannot_replace_real_quotes(tmp_path):
    path,root,index,pins,archives=_fixture(tmp_path)
    folder=root/"xauusd-mirror-v4-a"; mp=folder/"catalog_manifest.json"
    m=json.loads(mp.read_text());m["ticks"]+=1;index["chunks"]["a"]["ticks"]+=1;index["total_ticks"]+=1
    mp.write_text(json.dumps(m));path.write_text(json.dumps(index))
    with pytest.raises(CatalogGateError,match="independent_quote_inventory_mismatch"):
        audit_master_catalog(path,root,trusted_archive_digests=pins,archive_root=archives,trusted_catalog_digests={k:v["catalog_sha256"] for k,v in json.loads(path.read_text())["chunks"].items()},trusted_open_hours=_trusted_hours())

def test_catalog_without_independent_archive_pins_is_blocked(tmp_path):
    path,root,_,pins,archives=_fixture(tmp_path)
    with pytest.raises(CatalogGateError,match="source_archive_authentication_missing"):
        audit_master_catalog(path,root)


def test_day_count_is_not_hour_coverage(tmp_path):
    path,root,_,pins,archives=_fixture(tmp_path)
    claimed_hours=_trusted_hours()+[_trusted_hours()[0]+1]
    with pytest.raises(CatalogGateError,match="market_hour_coverage_mismatch:missing=1"):
        audit_master_catalog(path,root,trusted_archive_digests=pins,archive_root=archives,trusted_catalog_digests={k:v["catalog_sha256"] for k,v in json.loads(path.read_text())["chunks"].items()},trusted_open_hours=claimed_hours)
