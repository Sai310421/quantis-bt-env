"""Phase 2 compiler: MQL parser result -> typed Strategy IR."""
from mql_parser import MQLParseResult
from control_flow import extract_control_flow
from strategy_ir import *
from dataclasses import asdict

SIDE={"Buy":"BUY","BuyLimit":"BUY","BuyStop":"BUY","BuyStopLimit":"BUY",
      "Sell":"SELL","SellLimit":"SELL","SellStop":"SELL","SellStopLimit":"SELL"}
TYPE={"Buy":"MARKET","Sell":"MARKET","BuyLimit":"LIMIT","SellLimit":"LIMIT",
      "BuyStop":"STOP","SellStop":"STOP","BuyStopLimit":"STOP_LIMIT","SellStopLimit":"STOP_LIMIT",
      "OrderSend":"MQL_REQUEST"}

def _sym_tf(args):
    sym=args[0] if len(args)>0 else None
    tf=args[1] if len(args)>1 else None
    return sym,tf

def build_strategy_ir(p:MQLParseResult, raw_source:str|None=None)->StrategyIR:
    cf=extract_control_flow(raw_source) if raw_source is not None else None
    indicators=[]
    for n,x in enumerate(p.indicators):
        sym,tf=_sym_tf(x.args)
        indicators.append(IndicatorIR(f"ind{n+1}",x.api,sym,tf,list(x.args),x.assigned_to))
    orders=[]
    cf_orders=[x for x in (cf.actions if cf else []) if x.kind=="order"]
    for n,x in enumerate(p.orders):
        cx=cf_orders[n] if n<len(cf_orders) and cf_orders[n].api==x.api else None
        orders.append(OrderIntentIR(f"ord{n+1}",x.api,SIDE.get(x.api),TYPE.get(x.api,"UNKNOWN"),list(x.args),x.receiver,
                                    list(cx.guards) if cx else [],cx.loop if cx else None,cx.event if cx else None))
    blockers=list(p.unsupported)
    # Semantic preservation prerequisites for Phase 3: parser inventory must survive into IR.
    if raw_source is not None and p.copy_buffer_calls and not (cf and cf.copy_buffers): blockers.append("copybuffer_control_flow_unresolved")
    if cf: blockers += cf.blockers
    # A strategy with order calls but no tick/timer/trade event cannot be promoted safely.
    if orders and not set(p.events)&{"OnTick","OnTimer","OnTrade","OnTradeTransaction"}:
        blockers.append("no_execution_event")
    # Phase 2 accepts unresolved chart symbol as a binding, not an error.
    if not p.symbols: blockers.append("symbol_unresolved")
    if not p.timeframes:
        # _Period is valid runtime binding; otherwise require explicit resolution later.
        blockers.append("timeframe_unresolved")
    warnings=list(p.warnings)
    # Fidelity is deliberately capped before Phase 3 semantic/expression validation.
    structural=100.0
    structural-=20.0*len(set(blockers))
    structural-=2.0*len(warnings)
    fidelity=max(0.0,min(85.0,structural))
    status="BLOCKED" if blockers else "STRUCTURALLY_VALID"
    return StrategyIR(
        source_type=p.source_type,symbols=list(p.symbols),timeframes=list(p.timeframes),
        parameters=[ParameterIR(x.name,x.type,x.default,x.group) for x in p.inputs],
        enums=[{"name":x.name,"members":list(x.members)} for x in p.enums],
        indicators=indicators,orders=orders,
        lifecycle=LifecycleIR(list(p.events),[FunctionIR(x.return_type,x.name,x.params,list(x.param_modes)) for x in p.functions]),
        state=StateIR(
            [VariableIR(x.scope,x.type,x.name,x.initializer,x.is_array) for x in p.variables],
            list(p.position_apis),list(p.order_management_apis),list(p.runtime_apis),
            [asdict(x) for x in cf.actions if x.kind!="order"] if cf else [],
            list(cf.copy_buffers) if cf else [],dict(p.control_constructs)),
        dependencies=DependencyIR(list(p.includes),list(p.external_dependencies)),
        unsupported=list(p.unsupported),warnings=warnings,
        conversion_status=status,conversion_fidelity=fidelity,blockers=sorted(set(blockers)),raw_source=raw_source)
