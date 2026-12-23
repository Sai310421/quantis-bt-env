# Phase 3.5 — Pine / TradingView Migration Gate Evidence

Status: EVIDENCE_COMPLETE

## Scope
Pine is optional migration/reference input only. TradingView is not a production dependency. MQL remains primary.

## Implemented
- Pine Script v5/v6 parser.
- input.* inventory.
- request.security() inventory and timeframe extraction.
- lookahead_on detection -> fail closed.
- barstate.isconfirmed inventory.
- strategy order extraction.
- strategy orders with unresolved bar confirmation -> fail closed.
- raw Pine source retained in common Strategy IR.
- repaint-risk inventory retained in IR.
- source_pipeline.py routes .pine to the Pine migration gate.
- MQL path remains unchanged.

## Acceptance tests
Local execution of the exact repository snapshot:
- tests/test_ir_builder.py + tests/test_pine_migration.py
- 13 passed.
- py_compile passed for mql_parser.py, strategy_ir.py, control_flow.py, ir_builder.py, pine_parser.py, pine_ir_builder.py, source_pipeline.py.

Cases:
1. Pine v6 + request.security lookahead_off + barstate.isconfirmed + strategy.entry -> STRUCTURALLY_VALID.
2. request.security lookahead_on -> BLOCKED.
3. strategy order without explicit confirmation semantics -> BLOCKED.
4. indicator-only Pine -> valid migration/reference IR.
5. Existing MQL Phase-3 regression remains green.

## Boundary
This phase proves source inspection and semantics-preserving migration into the common IR. It does not claim that Pine series expressions have already been lowered to executable Nautilus code. That belongs to Phase 4. KLineChart visual parity is an integration/output check after executable reference semantics exist; it is not used to fake semantic acceptance here.

## Completion decision
Phase 3.5 is EVIDENCE_COMPLETE because the optional Pine source can enter the same source pipeline, unsafe repaint/lookahead cases fail closed, safe/reference cases preserve their semantics in Strategy IR, and MQL regression remains intact.
