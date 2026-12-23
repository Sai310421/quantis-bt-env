# Phase 1 — MQL Semantic Parser acceptance contract

Status: **COMPLETE for the initial supported MQL subset**.

The parser is conservative: unsupported constructs are reported and must block automatic strategy promotion. Parsing is not execution and parser fidelity is not backtest fidelity.

## Accepted in Phase 1

- MQL4 / MQL5 file identification
- comment-safe scanning
- `input` declarations and `input group`
- enum declarations
- `#include` discovery
- event/function declarations including `OnInit`, `OnTick`, `OnTrade*`
- indicator calls: iMA, iATR, iRSI, iMACD, iBands, iADX, iCCI, iStochastic, iCustom
- indicator-handle assignment discovery
- trade calls: Buy/Sell, Limit, Stop, StopLimit, OrderSend
- position APIs and pending-order management APIs
- PERIOD_* timeframe discovery
- literal symbol and `_Symbol` discovery
- external/risky dependency detection: WebRequest, sockets, native import, resources, sub-second timer
- filesystem dependency annotation
- nested function argument splitting
- explicit warnings/unsupported list

## Deliberately not claimed in Phase 1

- full C++-grade AST
- macro/preprocessor expansion
- include-file semantic expansion
- expression evaluation
- control-flow graph
- data-flow/state-machine reconstruction
- iCustom plugin semantics
- MQL execution
- Nautilus strategy generation

Those belong to Phase 2/3. Any such feature must not be silently inferred.

## Acceptance tests

`tests/test_mql_parser.py` covers grouped inputs, enums, indicator handles, nested arguments, comments, events, order/position APIs, symbol/timeframe detection and unsupported external HTTP.

Phase 1 is considered complete only for this documented subset; new MQL constructs expand the contract through tests before being trusted.
