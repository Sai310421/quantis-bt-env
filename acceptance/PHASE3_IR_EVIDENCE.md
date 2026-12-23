# Phase 3 — Strategy IR semantic-preservation evidence

Status: IN_PROGRESS (code implemented; repository pytest execution evidence still required)

## Repository changes
- Strategy IR schema: 0.4.
- FunctionIR preserves parameter modes, exact function body, and declared-helper calls.
- StateIR preserves globals, position/order/runtime APIs, CopyBuffer metadata, control inventory, and helper call graph.
- ir_builder propagates parser state into IR and fails closed when CopyBuffer control-flow cannot be preserved.
- No unsupported conditional trade is promoted to unconditional execution.

## GoldDipHarvest acceptance source
Source: user-supplied Strategy Lab 24-EA package / GoldDipHarvest.mq5
SHA256: b0bff34c4d73be7c8b1db466edcbb2c48c8c3c752c0d573830c595b18b9e7167
Lines: 282

Exact-source inventory independently checked:
- functions: EnvOK, Survey, CloseAll, OnInit, OnDeinit, OnTick
- Survey reference outputs: lowest, profit
- CopyBuffer calls: 3
- for loops: 2
- if constructs: 35
- PositionGetTicket: 2
- PositionSelectByTicket: 2
- g_trade.Buy: 1
- OnTick -> Survey: 1
- OnTick -> CloseAll: 2

Required Phase-3 preservation:
- Survey body and ref parameter modes must survive IR.
- CloseAll body and helper-call edges must survive IR.
- global handles/capital/last-bar state must survive IR.
- CopyBuffer closed-bar offsets must survive IR.
- Magic/Symbol position filtering must remain in exact function bodies.
- unbraced control flow is never guessed into an unconditional action; unresolved lowering remains fail-closed.

## Structural regression sources
- FXIJ_TrendFilterRange.mq5: 128 lines; BuyLimit, SellLimit, CopyBuffer x2.
- FXIJ_RangeRepeat.mq5: 134 lines; BuyLimit, SellLimit, OrderDelete.
These provide structurally different regression classes from GoldDipHarvest.

## Completion gate
Phase 3 is EVIDENCE_COMPLETE only after the exact committed strategy_ir.py / ir_builder.py / control_flow.py / mql_parser.py pass repository tests and GoldDipHarvest semantic assertions. A workflow file or unexecuted test is not evidence.
