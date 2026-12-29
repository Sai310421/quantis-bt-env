"""Regression for reuse of the existing xauusd-data Nautilus runtime bridge."""
from pathlib import Path

WORKFLOW=Path(".github/workflows/source-to-nautilus.yml")

def test_source_workflow_uses_canonical_compiler_instead_of_duplicate_lowering():
    src=WORKFLOW.read_text(encoding="utf-8")
    assert '"quantis_compile.py"' in src
    assert 'from nautilus_adapter import build_nautilus_strategy' not in src
    assert "compile_evidence.json" in src
    assert "GENERATED_STRATEGY_HASH_MISMATCH" in src
    assert "SEMANTIC_FIDELITY_PROVENANCE_MISSING" in src
    assert "UNVERIFIED_UNTIL_LOCAL_MANIFEST_AUDIT" in src
    assert "SOURCE_BUNDLE_READY_FOR_DIAGNOSTIC_RUNTIME_NOT_ACCEPTANCE" in src

def test_untrusted_dispatch_inputs_are_not_expanded_inside_python_source():
    src=WORKFLOW.read_text(encoding="utf-8")
    assert 'src="${{ inputs.source_path }}"' not in src
    assert "os.environ[\"QUANTIS_SOURCE_PATH\"]" in src
    assert "source.is_relative_to(repo)" in src
    assert 'subprocess.run(cmd, check=True)' in src
    assert 'QUANTIS_SOURCE_PATH: ${{ inputs.source_path }}' in src

def test_bundle_contains_all_runtime_evidence():
    src=WORKFLOW.read_text(encoding="utf-8")
    assert all(name in src for name in (
        "generated_strategy.py","runtime_contract.json",
        "strategy_ir.json","compile_evidence.json","source_original.bin",
    ))
    assert "if-no-files-found: error" in src


def test_boa_cross_chat_evidence_chain_recomputes_all_three_hashes():
    src=WORKFLOW.read_text(encoding="utf-8")
    assert "SOURCE_ORIGINAL_HASH_MISMATCH" in src
    assert "source_original.bin" in src
    assert "STRATEGY_IR_HASH_MISMATCH" in src
    assert "GENERATED_STRATEGY_HASH_MISMATCH" in src
    assert 'evidence.get("source_sha256")' in src
    assert 'evidence.get("strategy_ir_sha256")' in src
    assert 'evidence.get("generated_strategy_sha256")' in src
    assert "RAW_BIDASK_REQUIREMENT_BYPASSED" in src
