from pathlib import Path
from source_pipeline import analyze_source

def test_basic_mql_detection(tmp_path):
    p=tmp_path/"x.mq5"
    p.write_text('input int Atr=14; int h=iATR("XAUUSD",PERIOD_M1,Atr); trade.BuyLimit(0.01,1);')
    ir=analyze_source(str(p))
    assert ir.source_type=="mql5"
    assert "XAUUSD" in [x.upper() for x in ir.symbols]
    assert "M1" in [x.upper() for x in ir.timeframes]
    assert any(x.kind=="iATR" for x in ir.indicators)
    assert any(x.api=="BuyLimit" for x in ir.orders)


def test_source_pipeline_can_prepare_runtime_from_source_only(tmp_path):
    from source_pipeline import source_pipeline
    p=tmp_path/"simple.mq5"
    p.write_text("void OnTick(){ trade.Buy(1); }",encoding="utf-8")
    out=source_pipeline(str(p),compile_runtime=True)
    # Raw MQL OnTick places an order on every tick, whereas the current
    # DIRECT_INTENT_V1 output places only one; never classify as ready.
    assert out["status"]=="RUNTIME_BLOCKED"
    assert "unbounded_on_tick_order_requires_repeating_event_lowering" in out["blocker"]
    assert out["runtime_contract"] is None


def test_source_api_refuses_noncanonical_gdh_profile_even_if_adapter_claims_match(tmp_path, monkeypatch):
    import source_pipeline as pipeline
    p=tmp_path/"mutated_gdh.mq5"
    p.write_text("void OnTick(){ trade.Buy(1); }",encoding="utf-8")
    monkeypatch.setattr(
        pipeline,"build_nautilus_strategy",
        lambda ir: {"profile":"GOLD_DIP_HARVEST_V1","source":"# stand-in"},
    )
    out=pipeline.source_pipeline(str(p),compile_runtime=True)
    assert out["status"]=="RUNTIME_BLOCKED"
    assert out["blocker"].startswith("CANONICAL_SOURCE_SHA_MISMATCH:")
    assert out["runtime_contract"] is None
