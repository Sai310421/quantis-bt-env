"""Nautilus adapter gate.

This module intentionally refuses unsupported IR rather than fabricating a backtest.
Concrete Strategy generation is enabled only after the source constructs are represented
semantically in StrategyIR.
"""
class NautilusAdapterError(RuntimeError): pass

SUPPORTED_SOURCE={"python"}

def build_nautilus_strategy(ir):
    if ir.source_type not in SUPPORTED_SOURCE:
        raise NautilusAdapterError(
            f"{ir.source_type} IR execution not yet fidelity-approved. "
            "MQL must pass semantic compiler before Nautilus execution."
        )
    raise NautilusAdapterError("Python StrategyIR -> Nautilus strategy generator not implemented yet.")
