# Phase 3 — IR → Nautilus semantic compiler

Status: **SAFE SUBSET IMPLEMENTED; conditional MQL strategies remain blocked**.

This is intentional. Phase 2 IR does not yet retain the control-flow parent of every order call. Generating a strategy from a conditional MQL order without that information would silently convert it into an unconditional order and invalidate the backtest.

## Implemented and fidelity-gated
- typed IR validation
- Nautilus Strategy/StrategyConfig source generation
- QuoteTick subscription
- BUY/SELL mapping
- MARKET/LIMIT/STOP mapping
- Quantity and instrument price construction
- explicit Bid/Ask execution policy metadata
- expression refusal for unsupported function expressions
- unsupported indicator/state/dependency blockers
- one-shot direct-intent protection
- automated compiler acceptance tests

## Not promoted
- arbitrary if/else control flow
- loops/state-machine reconstruction
- CopyBuffer chronology
- SL/TP attachment semantics
- pending-order cancellation/modification parity
- complex quantity/price expressions
- iBands/iCustom and other non-approved indicators

## Completion rule
Phase 3 may be called complete only for the documented direct-intent subset. It is NOT complete for TrendFilterRange/RangeRepeat until their conditional control flow and pending-order lifecycle are represented in IR and compiled.

This distinction is mandatory: executable generated Python is not evidence of strategy equivalence.
