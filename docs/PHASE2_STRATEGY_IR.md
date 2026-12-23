# Phase 2 — Strategy IR v0.2 acceptance contract

Status: **COMPLETE for the Phase-1 supported MQL subset**.

Phase 2 converts the conservative MQL parser result into a typed, serializable Strategy IR. It preserves source expressions rather than evaluating or guessing them.

## IR now represents
- parameters: name/type/default/group
- enums
- instrument bindings including literal symbols and `_Symbol`
- timeframe requirements
- indicators with source argument expressions and output handles
- order intents with BUY/SELL and MARKET/LIMIT/STOP/STOP_LIMIT classification
- lifecycle/events and declared functions
- position/order-management API dependencies
- include/external dependencies
- unsupported constructs, warnings and hard blockers
- conversion status and deliberately conservative fidelity score

## Promotion rule
Only `STRUCTURALLY_VALID` IR with no blockers may enter Phase 3.

Phase-2 fidelity is capped at 85%. A structurally parsed strategy is not equivalent to an execution-faithful strategy. Phase 3 must validate expressions, conditions, control flow, order semantics and event chronology before fidelity can be promoted.

## Deliberately deferred to Phase 3
- expression compiler
- if/else and loop control-flow reconstruction
- variable/data-flow evaluation
- CopyBuffer/series chronology
- exact MQL order argument semantics
- include-file semantic expansion
- generated Nautilus Strategy
- trade-by-trade parity

This prevents a high backtest score from masking a low-fidelity source conversion.
