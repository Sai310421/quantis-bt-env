"""Optional offline scenario-risk extension for QUANTIS.

Independent implementation inspired by GS Quant FactorShock representations:
https://github.com/goldmansachs/gs-quant/blob/master/gs_quant/markets/scenario.py
Upstream Copyright 2024 Goldman Sachs; Apache-2.0.
No Marquee API, network, execution, or existing QUANTIS core imports.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Mapping, Sequence


@dataclass(frozen=True)
class FactorShock:
    factor: str
    shock: float  # Factor-native units (XAUUSD: USD per oz, not percent)

    def __post_init__(self):
        if not self.factor.strip() or not isfinite(self.shock):
            raise ValueError("factor must be nonempty and shock must be finite")


@dataclass(frozen=True)
class LinearExposure:
    factor: str
    pnl_per_unit: float  # Account-currency P&L per factor-native unit

    def __post_init__(self):
        if not self.factor.strip() or not isfinite(self.pnl_per_unit):
            raise ValueError("factor must be nonempty and exposure must be finite")


def scenario_pnl(exposures: Sequence[LinearExposure],
                 shocks: Sequence[FactorShock], *, strict: bool = True) -> float:
    """First-order estimate sum(exposure * factor shock), not full repricing."""
    shock_map = {}
    for s in shocks:
        if s.factor in shock_map:
            raise ValueError(f"duplicate shock factor: {s.factor}")
        shock_map[s.factor] = s.shock
    if not shock_map:
        raise ValueError("at least one shock required")
    total = 0.0
    for item in exposures:
        if item.factor not in shock_map:
            if strict:
                raise ValueError(f"missing shock for exposure: {item.factor}")
            continue
        total += item.pnl_per_unit * shock_map[item.factor]
    if not isfinite(total):
        raise ValueError("nonfinite scenario P&L")
    return total


def stress_grid(exposures: Sequence[LinearExposure],
                scenarios: Mapping[str, Sequence[FactorShock]],
                *, strict: bool = True) -> dict[str, float]:
    """Named hypothetical scenarios, without assigning probabilities."""
    if not scenarios or any(not name.strip() for name in scenarios):
        raise ValueError("scenario names must be nonempty")
    return {name: scenario_pnl(exposures, shocks, strict=strict)
            for name, shocks in scenarios.items()}
