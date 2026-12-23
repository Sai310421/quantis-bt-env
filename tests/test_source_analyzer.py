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
