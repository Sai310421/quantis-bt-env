"""Compiler evidence must not claim semantic parity based on code generation alone."""
import json
import sys
from pathlib import Path

import quantis_compile
from strategy_ir import StrategyIR


def test_compile_produces_unverified_semantic_fidelity(monkeypatch, tmp_path):
    source = tmp_path / "fixture.mq5"
    source.write_text("void OnTick(){ trade.Buy(1); }", encoding="utf-8")
    out = tmp_path / "bundle"
    ir = StrategyIR(
        source_type="mql5",
        conversion_status="STRUCTURALLY_VALID",
        conversion_fidelity=85.0,
        blockers=[],
    )

    monkeypatch.setattr(quantis_compile, "analyze_source", lambda path: ir)
    monkeypatch.setattr(
        quantis_compile,
        "build_nautilus_strategy",
        lambda x: {"profile": "DIRECT_INTENT_V1", "source": "# synthetic test code"},
    )

    def stub_bundle(ir_arg, generated, target, symbol, timeframe, units_per_lot):
        target.mkdir(parents=True, exist_ok=True)
        (target / "strategy_ir.json").write_text(json.dumps(ir_arg.dict()), encoding="utf-8")
        return {"strategy_sha256": "fixture-generated-digest"}

    monkeypatch.setattr(quantis_compile, "write_bundle", stub_bundle)
    monkeypatch.setattr(sys, "argv", ["quantis_compile.py", str(source), "--out", str(out)])

    quantis_compile.main()
    evidence = json.loads((out / "compile_evidence.json").read_text(encoding="utf-8"))
    assert evidence["compiler_profile"] == "DIRECT_INTENT_V1"
    assert (out / "source_original.bin").read_bytes() == source.read_bytes()
    assert evidence["conversion_fidelity"] is None
    assert evidence["ir_structural_score_pct"] == 85.0
    assert evidence["conversion_fidelity_basis"] == "SEMANTIC_EQUIVALENCE_UNVERIFIED"
    assert "semantic_parity_not_independently_verified" in evidence["conversion_blockers"]
