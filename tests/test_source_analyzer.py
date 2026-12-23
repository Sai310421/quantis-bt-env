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
