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
    assert out["status"]=="READY_FOR_BACKTEST"
    assert out["runtime_contract"]["symbol"]=="XAUUSD"
    assert out["runtime_contract"]["timeframe"]=="M1"
    assert out["registered_data"]["kind"]=="RAW_BIDASK"


def test_source_only_chart_binding_preserves_provenance(tmp_path):
    from source_pipeline import source_pipeline
    p = tmp_path / "chart.mq5"
    p.write_text("void OnTick(){ trade.SellLimit(0.01,2300); }", encoding="utf-8")
    out = source_pipeline(str(p), compile_runtime=True)
    assert out["status"] == "READY_FOR_BACKTEST"
    assert out["runtime_contract"]["resolution"]["symbol"] == "single_registered_market_default"
    assert out["runtime_contract"]["resolution"]["timeframe"] == "profile_default"


def test_source_only_does_not_bind_unknown_or_dynamic_symbol(tmp_path):
    from source_pipeline import source_pipeline
    for i, expr in enumerate(('"EURJPY"', 'symbol_var', '"USDJPY"')):
        p = tmp_path / f"unknown{i}.mq5"
        p.write_text(f"void OnTick(){{ trade.Buy(1,{expr}); }}", encoding="utf-8")
        out = source_pipeline(str(p), compile_runtime=True)
        assert out["status"] == "RUNTIME_BLOCKED"
        assert out["runtime_contract"] is None


def test_source_only_binding_does_not_bypass_guard_or_helper(tmp_path):
    from source_pipeline import source_pipeline
    srcs = [
        "void OnTick(){ if(close>open){ trade.Buy(1); } }",
        "int Survey(){return PositionsTotal();} void OnTick(){ if(Survey()==0){trade.Buy(1);} }",
    ]
    for i, src in enumerate(srcs):
        p = tmp_path / f"guarded{i}.mq5"
        p.write_text(src, encoding="utf-8")
        out = source_pipeline(str(p), compile_runtime=True)
        assert out["status"] == "RUNTIME_BLOCKED"
        assert "guard_lowering_pending" in out["blocker"] or "helper_call_lowering_pending" in out["blocker"]


def test_source_only_rejects_mixed_order_symbols(tmp_path):
    from source_pipeline import source_pipeline
    p = tmp_path / "mixed.mq5"
    p.write_text('void OnTick(){ trade.Buy(1,"XAUUSD"); trade.Sell(1,"EURJPY"); }', encoding="utf-8")
    out = source_pipeline(str(p), compile_runtime=True)
    assert out["status"] == "RUNTIME_BLOCKED"
    assert "mixed_order_symbols_unresolved" in out["blocker"]
