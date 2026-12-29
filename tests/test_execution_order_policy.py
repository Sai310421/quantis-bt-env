"""Regression: the project's full historical BT and downstream empirical gates remain deferred.

Acceptance policy changes must preserve the final end-to-end goal while allowing
development, source-identity checks, catalog certification and bounded smoke first.
"""
import json
from pathlib import Path


def test_formal_bt_follows_all_development_readiness():
    contract = json.loads(Path("acceptance_contract.json").read_text(encoding="utf-8"))
    order = contract["execution_order"]
    assert order["stage_b_activation"] == "ALL_STAGE_A_READINESS_GATES_VERIFIED"
    assert order["not_yet_due_state"] == "DEFERRED_BY_DESIGN"
    assert order["genuine_implementation_failure_state"] == "BLOCKED"
    assert len(order["stage_a_gates"]) == 4
    expected = [
        "FORMAL_NAUTILUS_RAW_BIDASK_90_TRADING_DAY_BT",
        "APPLIED_BROKER_COST_HMR_SWAP_RECONCILIATION",
        "EMPIRICAL_WFA_AND_UNTOUCHED_OOS",
        "EMPIRICAL_MONTE_CARLO_ON_ACCEPTED_TRADES",
        "REAL_RUN_DASHBOARD_AND_INTERNAL_E2E_ZERO_NEW_DEFECTS",
        "FINAL_MT5_STRATEGY_TESTER_TRADE_BY_TRADE_RECONCILIATION",
    ]
    assert order["stage_b_gates"] == expected
    assert order["formal_full_historical_bt_before_activation"] is False
    assert order["formal_empirical_wfa_oos_mc_before_activation"] is False
    assert order["final_mt5_last"] is True
    assert order["research_results_cannot_satisfy_formal_acceptance"] is True
    assert "BOUNDED_DIAGNOSTIC_SMOKE" in order["allowed_before_activation"]


def test_policy_and_phase_contract_agree():
    normative = Path("docs/ACCEPTANCE_CONTRACT.md").read_text(encoding="utf-8")
    phase = Path("docs/PHASE_GATE_CONTRACT.md").read_text(encoding="utf-8")
    for term in ("Stage A", "Stage B", "DEFERRED_BY_DESIGN"):
        assert term in normative
        assert term in phase
    assert "MT5" in normative and "MT5" in phase
    assert "WFA" in normative and "Monte Carlo" in normative
    assert "smoke" in normative.lower()
