"""Nautilus adapter for QUANTIS Strategy IR. Phase 4."""
from semantic_compiler import validate_semantics,generate_nautilus_source,CompileError
from gold_dip_harvest_lowering import validate_gold_dip_harvest_ir,generate_gold_dip_harvest_source

from simple_position_lowering import match_simple_position,generate_simple_position_source,PROFILE

class NautilusAdapterError(RuntimeError): pass

def _is_gdh(ir):
    return not validate_gold_dip_harvest_ir(ir)

def build_nautilus_strategy(ir,class_name="GeneratedStrategy"):
    if _is_gdh(ir):
        try:
            return {"status":"COMPILED","profile":"GOLD_DIP_HARVEST_V1",
                    "source":generate_gold_dip_harvest_source(ir,class_name),
                    "chronology":"QUOTE_TICK_CAUSAL_M5",
                    "bid_ask_policy":"BUY@ASK via market order; basket close at BID",
                    "supported":["closed_bar_RSI","closed_bar_ATR","closed_bar_SMA","basket_survey","basket_close","growth_spacing"]}
        except CompileError as e: raise NautilusAdapterError(str(e)) from e
    if match_simple_position(ir) is not None:
        return {"status":"COMPILED","profile":PROFILE,
                "source":generate_simple_position_source(ir,class_name),
                "chronology":"QUOTE_TICK_CAUSAL","bid_ask_policy":"BUY@ASK; SELL@BID",
                "supported":["isolated_single_position","quoted_entry_exit","lot_to_units"]}
    report=validate_semantics(ir)
    if not report.ready: raise NautilusAdapterError("IR not fidelity-approved: "+", ".join(report.blockers))
    try:
        return {"status":"COMPILED","profile":report.compiler_profile,
                "source":generate_nautilus_source(ir,class_name),
                "chronology":report.chronology,"bid_ask_policy":report.bid_ask_policy,
                "supported":report.supported}
    except CompileError as e: raise NautilusAdapterError(str(e)) from e
