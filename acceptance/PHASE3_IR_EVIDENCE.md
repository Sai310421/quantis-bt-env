# Phase 3 — Strategy IR semantic-preservation evidence

Status: BLOCKED_EXECUTION_EVIDENCE (implementation repaired; GitHub Actions workflow is active but connector-created pushes do not create runs)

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


## 2026-12-23 repair loop
- Re-fetched committed files and found literal backslash-n syntax corruption in strategy_ir.py and ir_builder.py.
- Repaired strategy_ir.py and rewrote ir_builder.py with correct Python/regex escaping.
- Added exact helper bodies + declared-helper call graph to IR v0.4.
- Improved control_flow.py: deterministic unbraced single statements are preserved with guard/loop ancestry; unresolved unterminated statements remain fail-closed.
- Updated tests to distinguish supported unbraced statements from unresolved ones.
- Added active workflow .github/workflows/phase3-ir-acceptance.yml with py_compile + pytest.
- Trigger commit c6ddb6f62f497a7ce93a97629c8f84352564dff7 produced zero push workflow runs. Workflow state was independently confirmed active.
- Local/container git clone attempts cannot resolve github.com in the execution sandbox, so they cannot substitute for repository CI evidence.

Latest repair commits:
- strategy_ir syntax/semantic fields: 281c83cb9df7840e34796166d0cfb479926e18bb
- ir_builder clean rewrite: 779541d631598c394adc10914070369c609a504e
- control-flow unbraced preservation: 70f08bf86c2aaee8193886d6c0bba3dbebae481b
- tests aligned: 4865788b350f0e9c309ed58fcdf65bd1c1c191cd
- Phase3 CI workflow: 1e8a1cc38a3fa0c198cbbc7345a46e5437353b65

Completion remains fail-closed: do not mark EVIDENCE_COMPLETE until the active workflow has an actual successful run and the GoldDipHarvest exact-source semantic assertions are executed without publishing that proprietary source into the public repository.
