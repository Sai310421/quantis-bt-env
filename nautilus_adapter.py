"""Nautilus adapter for QUANTIS Strategy IR.
Phase 3 only promotes semantics explicitly approved by semantic_compiler.
"""
from semantic_compiler import validate_semantics,generate_nautilus_source,CompileError

class NautilusAdapterError(RuntimeError): pass

def build_nautilus_strategy(ir,class_name="GeneratedStrategy"):
    report=validate_semantics(ir)
    if not report.ready:
        raise NautilusAdapterError("IR not fidelity-approved: "+", ".join(report.blockers))
    try:
        return {"status":"COMPILED","source":generate_nautilus_source(ir,class_name),
                "chronology":report.chronology,"bid_ask_policy":report.bid_ask_policy,
                "supported":report.supported}
    except CompileError as e:
        raise NautilusAdapterError(str(e)) from e
