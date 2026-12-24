from mql_parser import parse_mql_text
from ir_builder import build_strategy_ir
from gold_dip_harvest_lowering import validate_gold_dip_harvest_ir,generate_gold_dip_harvest_source
from nautilus_adapter import build_nautilus_strategy

def sample():
    src='''input double Inp_Lots=0.01; input long Inp_Magic=20268831; input int Inp_RsiPeriod=5; input double Inp_RsiBuyLevel=24.0;
input int Inp_AtrPeriod=108; input double Inp_AtrMulti=2.5; input int Inp_MaxPos=200; input double Inp_SpacingGrowth=1.15;
input double Inp_FirstLotMult=1.0; input int Inp_TrendMaBars=288; input bool Inp_CloseOnTotalPositive=true;
input double Inp_MaxLossMoney=0.0; input double Inp_MaxLossPct=0.0; input double Inp_Capital=0.0;
input double Inp_MinMarginLevel=200.0; input double Inp_MaxSpreadPips=50.0;
double g=0;
int Survey(double &lowest,double &profit){ for(int i=0;i<PositionsTotal();i++){ PositionGetTicket(i); } return 0; }
void CloseAll(){ for(int i=0;i<PositionsTotal();i++){ if(PositionSelectByTicket(PositionGetTicket(i))) PositionClose(i); } }
void OnTick(){ double a[2]; CopyBuffer(h1,0,1,2,a); CopyBuffer(h2,0,1,2,a); CopyBuffer(h3,0,1,2,a);
double x=SymbolInfoDouble(_Symbol,SYMBOL_ASK); double y=AccountInfoDouble(ACCOUNT_EQUITY); iTime(_Symbol,_Period,0);
double l=0,p=0; Survey(l,p); if(p>0) CloseAll(); trade.Buy(0.01,_Symbol); }'''
    ir=build_strategy_ir(parse_mql_text(src),src);ir.blockers.append("path_sensitive_early_return:OnTick");return ir

def test_gdh_shape_contract():
    ir=sample();assert validate_gold_dip_harvest_ir(ir)==[]
    code=generate_gold_dip_harvest_source(ir)
    assert "subscribe_quote_ticks" in code
    assert "bucket=(sec//300)*300" in code
    assert "_rsi(c,self.rp)" in code and "_rsi(c[:-1],self.rp)" in code and "_atr(h,l,c,self.ap)" in code
    assert "self.cache.positions_open(strategy_id=self.id)" in code
    assert "OrderSide.BUY" in code and "self.close_position" in code
    assert "def on_order_filled" in code and "trade_audit" in code
    assert 'gross=(exit_px-avg)*q*units_per_lot' in code and 'commission=q*2*12.0' in code and '"mae_price":self._basket["mae"]' in code and '"mfe_price":self._basket["mfe"]' in code and '"excursion_unit":"PRICE"' in code
    assert 'units_per_lot: float' in code
    assert 'lots*units_per_lot' in code and 'qty=units/units_per_lot' in code
    assert 'mql_lot_to_nautilus_quantity_units_per_lot_missing' in code
    assert 'c[-self.ma:]' in code

def test_adapter_selects_gdh_profile():
    out=build_nautilus_strategy(sample())
    assert out["status"]=="COMPILED"
    assert out["profile"]=="GOLD_DIP_HARVEST_V1"
    assert out["chronology"]=="QUOTE_TICK_CAUSAL_M5"


def test_generated_gdh_source_is_python_syntax_valid():
    ir=sample()
    generated=generate_gold_dip_harvest_source(ir)
    compile(generated,"generated_strategy.py","exec")


def test_generated_gdh_constructor_initializes_capital_and_parameters():
    # Exercise the generated constructor itself without importing Nautilus:
    # the test CI has no trading runtime and must not submit any orders.
    import ast
    from types import SimpleNamespace

    module = ast.parse(generate_gold_dip_harvest_source(sample()))
    strategy = next(node for node in module.body
                    if isinstance(node, ast.ClassDef) and node.name == "GeneratedStrategy")
    init = next(node for node in strategy.body
                if isinstance(node, ast.FunctionDef) and node.name == "__init__")
    strategy.body = [init]

    class Strategy:
        def __init__(self, config):
            self.config = config

    namespace = {"Strategy": Strategy}
    exec(compile(ast.Module(body=[strategy], type_ignores=[]),
                 "generated_constructor.py", "exec"), namespace)
    generated = namespace["GeneratedStrategy"]
    config = SimpleNamespace(starting_balance=1234.0, leverage=2000.0)
    instance = generated(config)
    assert instance.capital == instance.balance == 1234.0
    assert instance.maxp == 200 and instance.ma == 288 and instance.lot == 0.01
    custom = generated(config, {"Inp_Capital": 900, "Inp_MaxPos": 5,
                                "Inp_TrendMaBars": 20, "Inp_Lots": 0.1})
    assert (custom.capital, custom.maxp, custom.ma, custom.lot) == (900.0, 5, 20, 0.1)
