# Phase 2 Parser Acceptance Evidence

Status: EVIDENCE_COMPLETE for the Phase-2 parser boundary.

## Unit regression
- pytest: 6 passed / 6 total.
- Covered: inputs/enums/includes, indicators, orders, comments, nested args, external dependency fail-closed, runtime timeframe binding, reference parameters, global state, CopyBuffer and control-construct inventory.

## Real-source regression

### GoldDipHarvest.mq5
- SHA-256: 54a0c8fa8c32f97c5b01886bb7b1da4264575d8c375b35f84d7d37eb85122081
- Lines: 282
- Inputs: 16
- Functions: EnvOK, Survey(ref,ref), CloseAll, OnInit, OnDeinit, OnTick
- Events: OnInit / OnDeinit / OnTick
- Indicators: iRSI, iATR, iMA
- Orders: CTrade.Buy
- Position APIs: PositionClose, PositionGetDouble, PositionGetInteger, PositionGetString, PositionSelectByTicket, PositionsTotal
- Runtime APIs include AccountInfoDouble, CopyBuffer, MathMin, MathPow, NormalizeDouble, PositionGetTicket, SetExpertMagicNumber, SymbolInfoDouble, SymbolInfoInteger, iTime
- Runtime timeframe: _Period
- Symbol: _Symbol
- CopyBuffer calls: 3
- Control inventory: if=35, for=2, while=0, switch=0, ternary=3
- Globals captured: CTrade g_trade, double g_capital, int g_rsi/g_atr/g_ma, datetime g_last_bar
- Unsupported: none detected by Phase-2 parser

### FXIJ_TrendFilterRange.mq5
- SHA-256: 9927f61a72a9e84bb080272306d45cefd69bca4617a7a18160b618a9ca7ef817
- Lines: 128
- Inputs: 27
- Indicators: iMA, iATR
- Orders: BuyLimit, SellLimit
- Explicit timeframe: H1
- CopyBuffer calls: 2
- Control inventory: if=17, for=1, ternary=3
- Unsupported: none detected by Phase-2 parser

### FXIJ_RangeRepeat.mq5
- SHA-256: d780c6009b0acbad92564fa8583e7976fb9e16ad8424e3959517a9fd2620ed0d
- Lines: 134
- Inputs: 22
- Events include OnTimer and OnTick
- Orders: BuyLimit, SellLimit
- Order-management APIs: OrdersTotal, OrderSelect, OrderGetDouble/Integer/String, OrderDelete
- Control inventory: if=18, for=2, ternary=7
- No explicit timeframe token in source. This is preserved as unresolved/runtime context for the next phase; the parser does not invent a timeframe.
- Unsupported: none detected by Phase-2 parser

## Boundary
Phase 2 proves structural extraction and fail-closed discovery at the parser boundary. It does not prove semantic equivalence of helper-function bodies, expressions, guards or state transitions; those are Phase 3 Strategy-IR acceptance responsibilities.
