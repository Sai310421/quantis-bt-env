from dataclasses import dataclass, field, asdict
from typing import Any

@dataclass
class StrategyIR:
    schema_version: str = "0.1"
    source_type: str = "unknown"
    symbols: list[str] = field(default_factory=list)
    timeframes: list[str] = field(default_factory=list)
    indicators: list[dict[str,Any]] = field(default_factory=list)
    orders: list[dict[str,Any]] = field(default_factory=list)
    inputs: dict[str,Any] = field(default_factory=dict)
    external_dependencies: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    fidelity: float = 0.0
    def dict(self): return asdict(self)
