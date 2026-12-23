"""Typed Strategy IR for QUANTIS Phase 2.
The IR preserves source expressions as strings until Phase 3 compiles them.
No expression is guessed or evaluated here.
"""
from dataclasses import dataclass, field, asdict
from typing import Any

@dataclass
class ParameterIR:
    name:str; type:str; default:str|None=None; group:str|None=None
@dataclass
class IndicatorIR:
    id:str; kind:str; symbol_expr:str|None; timeframe_expr:str|None
    args:list[str]=field(default_factory=list); output_handle:str|None=None
@dataclass
class OrderIntentIR:
    id:str; api:str; side:str|None; order_type:str; args:list[str]=field(default_factory=list); receiver:str|None=None
    guards:list[str]=field(default_factory=list); loop:str|None=None; event:str|None=None
@dataclass
class LifecycleIR:
    events:list[str]=field(default_factory=list)
    functions:list[dict[str,Any]]=field(default_factory=list)
@dataclass
class StateIR:
    position_apis:list[str]=field(default_factory=list)
    order_management_apis:list[str]=field(default_factory=list)
    runtime_apis:list[str]=field(default_factory=list)
    actions:list[dict[str,Any]]=field(default_factory=list)
    copy_buffers:list[dict[str,Any]]=field(default_factory=list)
@dataclass
class DependencyIR:
    includes:list[str]=field(default_factory=list)
    external:list[str]=field(default_factory=list)
@dataclass
class StrategyIR:
    schema_version:str="0.3"
    source_type:str="unknown"
    symbols:list[str]=field(default_factory=list)
    timeframes:list[str]=field(default_factory=list)
    parameters:list[ParameterIR]=field(default_factory=list)
    enums:list[dict[str,Any]]=field(default_factory=list)
    indicators:list[IndicatorIR]=field(default_factory=list)
    orders:list[OrderIntentIR]=field(default_factory=list)
    lifecycle:LifecycleIR=field(default_factory=LifecycleIR)
    state:StateIR=field(default_factory=StateIR)
    dependencies:DependencyIR=field(default_factory=DependencyIR)
    unsupported:list[str]=field(default_factory=list)
    warnings:list[str]=field(default_factory=list)
    conversion_status:str="UNVERIFIED"
    conversion_fidelity:float=0.0
    blockers:list[str]=field(default_factory=list)
    # Canonical source is retained so Phase 3 can compile helper functions/state semantics;
    # structural call lists alone are insufficient for semantic equivalence.
    raw_source:str|None=None
    def dict(self): return asdict(self)
