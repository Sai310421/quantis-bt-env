"""Actual pinned Nautilus, synthetic ticks only: no historical data access."""
from decimal import Decimal
import pytest

def test_generated_gdh_actual_order_fill_bounded_smoke():
    pytest.importorskip("nautilus_trader")
    import nautilus_trader
    from nautilus_trader.backtest.engine import BacktestEngine,BacktestEngineConfig
    from nautilus_trader.config import LoggingConfig,RiskEngineConfig
    from nautilus_trader.model.enums import AccountType,OmsType,BookType
    from nautilus_trader.model.currencies import XAU,USD
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.identifiers import InstrumentId,Symbol
    from nautilus_trader.model.instruments import CurrencyPair
    from nautilus_trader.model.objects import Price,Quantity,Money
    from test_gold_dip_harvest_lowering import sample
    from gold_dip_harvest_lowering import generate_gold_dip_harvest_source

    assert nautilus_trader.__version__=="1.230.0"
    ns={}
    exec(compile(generate_gold_dip_harvest_source(sample()),"<dev-gdh-fixture>","exec"),ns)
    iid=InstrumentId.from_str("XAUUSD.SIM")
    instrument=CurrencyPair(iid,Symbol("XAUUSD"),XAU,USD,3,9,Price.from_str("0.001"),
                            Quantity.from_str("0.000000001"),0,0,margin_init=Decimal("0.001"),
                            margin_maint=Decimal("0.001"))
    engine=BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(log_level="ERROR"),
                                                      risk_engine=RiskEngineConfig(bypass=False)))
    try:
        engine.add_venue(venue=iid.venue,oms_type=OmsType.HEDGING,account_type=AccountType.MARGIN,
                         book_type=BookType.L1_MBP,base_currency=USD,
                         starting_balances=[Money(1000,USD)],default_leverage=Decimal("2000"))
        engine.add_instrument(instrument)
        cfg=ns["GeneratedConfig"](instrument_id=iid,units_per_lot=100.0)
        strategy=ns["GeneratedStrategy"](cfg,params={"Inp_RsiPeriod":2,"Inp_RsiBuyLevel":40,
            "Inp_TrendMaBars":0,"Inp_AtrPeriod":2,"Inp_MaxPos":1})
        engine.add_strategy(strategy)
        origin=1_790_000_100_000_000_000
        quotes=[]
        for i,p in enumerate((100,101,102,103,99,98,105,106,107)):
            ts=origin+i*300_000_000_000
            quotes.append(QuoteTick(iid,Price.from_str(f"{p:.3f}"),
                 Price.from_str(f"{p+.1:.3f}"),Quantity.from_str("100.000000000"),Quantity.from_str("100.000000000"),ts,ts))
        engine.add_data(quotes);engine.run()
        assert strategy.audit["ticks"]==len(quotes)
        assert strategy.audit["orders_rejected"]==0
        assert strategy.audit["fills"]==2
        assert len(strategy.trade_audit)==1
        trade=strategy.trade_audit[0]
        assert trade["entry"]==pytest.approx(98.1)
        assert trade["exit"]==pytest.approx(105)
        assert trade["qty"]==pytest.approx(.01)
        assert trade["pnl"]==pytest.approx(6.9-.24)
        assert strategy.audit["open_positions_at_end"]==0
        print("BOUNDED_NAUTILUS_HEARTBEAT ticks=9 trades=1 fills=2 FORMAL_BT_NOT_RUN",flush=True)
    finally:
        engine.dispose()
