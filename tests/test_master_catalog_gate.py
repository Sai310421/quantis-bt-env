import json
import pytest
from master_catalog_gate import audit_master_catalog,tree_digest,CatalogGateError

def _fixture(tmp_path):
    chunks={}
    root=tmp_path/"catalog"
    for i,name in enumerate("abcd"):
        folder=root/("xauusd-mirror-v4-"+name)
        folder.mkdir(parents=True)
        (folder/"quotes.bin").write_bytes(("quote-"+name).encode())
        start=i*1000000000000
        dates=[f"2026-{(i*23+j)//28+1:02d}-{(i*23+j)%28+1:02d}" for j in range(23)]
        manifest={"status":"COMPLETE","data_kind":"RAW_BIDASK","ohlc_resample_used":False,
                  "chunk":name,"instrument_id":"XAUUSD.SIM","deduplicate_used":False,
                  "fill_missing_used":False,"archive_sha256":"test-archive-hash",
                  "stats":{"XAUUSD":{"hourly_coverage":[{"status":"MIRROR_QUOTE"}]*768}},
                  "ticks":23,"first_ts_ns":start,"last_ts_ns":start+999,"utc_trading_dates":dates}
        digest=tree_digest(folder)
        manifest["catalog_sha256"]=digest
        (folder/"catalog_manifest.json").write_text(json.dumps(manifest))
        chunks[name]={"ticks":23,"catalog_sha256":digest,"first_ts_ns":start,"last_ts_ns":start+999}
    index={"status":"CERTIFIED","instrument_id":"XAUUSD.SIM","unverified_open_hours":0,
           "dataset_id":"fixture-raw","total_ticks":92,"chunks":chunks}
    path=tmp_path/"master_index.json"
    path.write_text(json.dumps(index))
    return path,root,index

def test_certified_fixture_requires_real_file_hash_and_unique_trading_days(tmp_path):
    path,root,_=_fixture(tmp_path)
    result=audit_master_catalog(path,root)
    assert result["status"]=="CERTIFIED"
    assert result["observed_trading_days"]==92
    assert result["raw_event_count"]==92
    assert result["ohlc_fallback"] is False

def test_research_only_index_fails_even_with_matching_chunks(tmp_path):
    path,root,index=_fixture(tmp_path)
    index["status"]="RESEARCH_NOT_CERTIFIED"
    path.write_text(json.dumps(index))
    with pytest.raises(CatalogGateError,match="catalog_not_certified"):
        audit_master_catalog(path,root)

def test_missing_shard_files_fail_closed(tmp_path):
    path,root,_=_fixture(tmp_path)
    (root/"xauusd-mirror-v4-a"/"quotes.bin").unlink()
    with pytest.raises(CatalogGateError,match="catalog_hash_mismatch"):
        audit_master_catalog(path,root)

def test_unverified_open_hour_fails(tmp_path):
    path,root,index=_fixture(tmp_path)
    index["unverified_open_hours"]=1
    path.write_text(json.dumps(index))
    with pytest.raises(CatalogGateError,match="unverified_open_hours"):
        audit_master_catalog(path,root)

def test_count_only_days_not_accepted(tmp_path):
    path,root,_=_fixture(tmp_path)
    p=root/"xauusd-mirror-v4-a"/"catalog_manifest.json"
    m=json.loads(p.read_text())
    del m["utc_trading_dates"]
    m["utc_trading_days_present"]=23
    p.write_text(json.dumps(m))
    with pytest.raises(CatalogGateError,match="unique_trading_day_inventory_missing"):
        audit_master_catalog(path,root)
