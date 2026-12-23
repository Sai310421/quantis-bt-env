# Phase 3 — Strategy IR semantic-preservation evidence

Status: **EVIDENCE_COMPLETE**

## Final evidence
- Final GitHub Actions acceptance run: **51274501546** (Phase3 IR Acceptance, run #14)
- Head SHA tested: `f82460245cedf974c7d7aabafa70e0236864f926`
- Result: **SUCCESS**
- Python compile: PASS
- Repository IR tests: **9 passed**
- Validated parser artifact digest: `sha256:3eb7247405c43883291e1050981caa04150e6bd73bb6c1037a2544539dfcf23d`

## Private exact-source acceptance
GoldDipHarvest source was kept out of the public repository and tested locally against the exact parser bundle exported by the successful CI run.

- Source SHA256: `b0bff34c4d73be7c8b1db466edcbb2c48c8c3c752c0d573830c595b18b9e7167`
- IR schema 0.4: PASS
- Survey reference outputs: PASS
- Survey body / position P&L semantics retained: PASS
- CloseAll body / PositionClose retained: PASS
- OnTick -> Survey / CloseAll helper graph: PASS
- CopyBuffer calls: 3/3 retained
- CopyBuffer closed-bar semantics: PASS
- for loops: 2 retained
- Buy order / OnTick event: PASS
- exact raw source retained: PASS
- CopyBuffer semantic loss blocker absent: PASS
- path-sensitive early-return order path: correctly fail-closed as `path_sensitive_early_return:OnTick`

## Phase boundary
Phase 3 guarantees semantic preservation and fail-closed behavior. It does not pretend to lower path-sensitive early-return control flow into executable Nautilus guards. That lowering is a Phase 4 Semantic Compiler responsibility. Until Phase 4 resolves it, GoldDipHarvest is BLOCKED from execution rather than silently converted to an unconditional Buy.

## Completion decision
Phase 3 acceptance contract is satisfied: parser/IR code compiles, regression tests pass, the exact private acceptance EA preserves required semantics, and unresolved execution semantics are explicitly blocked rather than approximated.

**Phase 3 = EVIDENCE_COMPLETE.**
