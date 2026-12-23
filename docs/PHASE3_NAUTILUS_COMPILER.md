# Phase 3 — IR → Nautilus semantic compiler

Status: **REOPENED — generic compiler is fail-closed; state-machine/guard/loop codegen remains incomplete.**

Phase 3 now includes a conservative control-flow layer. The compiler never promotes an MQL construct whose execution semantics are not represented.

## Completed
- Strategy IR v0.3 with lexical control-flow metadata
- if/else-if guard ancestry capture for braced control flow
- for/while loop capture and explicit codegen blocker until loop semantics are approved
- event ownership of actions
- CopyBuffer extraction with closed-bar/live-bar distinction
- order, PositionClose and OrderDelete lifecycle discovery
- BUY/SELL and MARKET/LIMIT/STOP mapping
- Nautilus Strategy/StrategyConfig source generation
- QuoteTick subscription contract
- explicit Bid/Ask execution policy metadata
- unsupported expression/runtime-call blockers
- unbraced/ambiguous control-flow blockers
- no silent fallback from unsupported MQL to approximate Nautilus behavior
- regression/acceptance tests for parser, IR, control flow and semantic compiler

## Fidelity rule
"COMPLETE" means the compiler stage is complete as a fail-closed compiler: supported semantics compile; unsupported semantics are deterministically rejected. It does NOT mean every possible MQL4/5 program is supported.

The source EAs FXIJ_TrendFilterRange and FXIJ_RangeRepeat were not available in the current Library search during this phase, so no claim of source-level parity for those two files is made here. Their exact-source acceptance test remains a separate validation gate when the originals are available.

## Phase 4 entry contract
Only IR with:
- STRUCTURALLY_VALID status,
- no parser/control-flow blockers,
- no unsupported external dependencies,
- supported order/indicator semantics,
- closed-bar chronology where required,
may be connected to the existing Raw Bid/Ask Nautilus runtime.

Any failure remains BLOCKED, never approximated.


## 2026-12-23 re-audit
The previous COMPLETE label was too broad. Simple guards were preserved in IR but not emitted by the generic generator. This is now fail-closed via guard_codegen_pending. The user-supplied G75 research EA also requires state-machine semantics, parent-position aggregation, loops and position lifecycle translation. Phase 3 generic completion is therefore not claimed until those constructs are semantics-preserving.
