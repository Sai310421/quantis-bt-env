"""Offline QUANTIS instrument analytics; no orders, API keys, or live approval.

GS Quant's scenario design is adapted independently. Black-76/BSM and CRR are
standard mathematical models implemented locally, not GS Marquee pricing.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from math import exp, log, sqrt, erfc, pi, isfinite, isclose
from typing import Optional
from gs_quant_component import t_cost
from quant_risk_extensions import FactorShock, LinearExposure, scenario_pnl

VERSION="1.0"
RESEARCH={"execution_approved":False,"never_order":True,"production_fidelity":"UNAPPROVED"}
# CME outright futures reference values; not executable registry entries.
# Expiry/first notice/venue rules, fees, margin and data still require verification.
FUTURE_ROOTS={
    "NQ":(20.,.25,"USD","INDEX_POINT"),
    "MNQ":(2.,.25,"USD","INDEX_POINT"),
    "GC":(100.,.10,"USD","TROY_OUNCE"),
    "MGC":(10.,.10,"USD","TROY_OUNCE"),
}

def need(ok,msg):
    if not ok: raise ValueError(msg)

def finite(x):
    need(type(x) in (float,int) and isfinite(x),"nonfinite or invalid numeric")
    return float(x)

def stamp(s):
    need(isinstance(s,str),"UTC timestamp required")
    t=datetime.fromisoformat(s.replace("Z","+00:00"))
    need(t.tzinfo is not None,"timezone required")
    return t.astimezone(timezone.utc)

def contracts(q):
    need(type(q) is int and q != 0,"nonzero integer contracts required")
    return q

def code(s):
    need(isinstance(s,str) and bool(s.strip()),"identifier required")
    return s

def ccy(s):
    need(isinstance(s,str) and len(s)==3 and s.isalpha() and s.isupper(),"currency required")
    return s

def cdf(x): return .5*erfc(-x/sqrt(2))
def pdf(x): return exp(-x*x/2)/sqrt(2*pi)

@dataclass(frozen=True)
class FutureSpec:
    contract_id:str
    root:str
    multiplier:float
    tick_size:float
    currency:str
    expiry_utc:str
    last_trade_utc:str
    source:str
    def __post_init__(self):
        code(self.contract_id);code(self.root);code(self.source);ccy(self.currency)
        need(self.contract_id != self.root,"dated contract required, not continuous/root")
        need(finite(self.multiplier)>0 and finite(self.tick_size)>0,"invalid contract units")
        need(stamp(self.last_trade_utc)<=stamp(self.expiry_utc),"last trade after expiry")
        if self.root in FUTURE_ROOTS:
            m,t,c,_=FUTURE_ROOTS[self.root]
            need(self.multiplier==m and self.tick_size==t and self.currency==c,"CME outright reference mismatch")
    @property
    def tick_value(self):return self.multiplier*self.tick_size
    def check_price(self,p):
        p=finite(p)
        need(isclose(p/self.tick_size,round(p/self.tick_size),rel_tol=0,abs_tol=1e-7),"off-tick outright fill")
        return p

@dataclass(frozen=True)
class Fees:
    commission_per_contract:float
    exchange_per_contract:float
    clearing_per_contract:float
    other_per_contract:float
    notional_bps:float=0.
    def __post_init__(self):
        for x in asdict(self).values():need(finite(x)>=0,"negative fee/rebate")
    def per_fill(self,qty,price,multiplier):
        contracts(qty);need(finite(multiplier)>0,"invalid multiplier")
        notional=abs(qty*finite(price)*multiplier)
        # Upstream pure bps * notional calculation; costs use gross notional per
        # actual fill, never net long/short portfolios.
        return abs(qty)*(self.commission_per_contract+self.exchange_per_contract+
                         self.clearing_per_contract+self.other_per_contract)+t_cost(self.notional_bps,notional)

def futures_pnl(spec,qty,entry,exit):
    return contracts(qty)*spec.multiplier*(spec.check_price(exit)-spec.check_price(entry))

def futures_mark_pnl(spec,qty,prior,settlement):
    # Exchange settlement can use a distinct tick convention; do not force fill tick.
    return contracts(qty)*spec.multiplier*(finite(settlement)-finite(prior))

def roll_cost(old,new,qty,entry,old_close,new_open,fees_old,fees_new,asof):
    need(old.contract_id!=new.contract_id and old.root==new.root and
         old.currency==new.currency and old.multiplier==new.multiplier,"invalid roll contract pair")
    need(stamp(old.expiry_utc)<stamp(new.expiry_utc),"roll must move forward")
    at=stamp(asof)
    need(at<=stamp(old.last_trade_utc) and at<=stamp(new.last_trade_utc),"roll past last trade")
    settled=futures_pnl(old,qty,entry,old_close)
    new.check_price(new_open)
    cost=fees_old.per_fill(qty,old_close,old.multiplier)+fees_new.per_fill(qty,new_open,new.multiplier)
    return {"realized_old_leg_before_fees":settled,"roll_fees":cost,
            "roll_net":settled-cost,"new_basis":new_open,"currency":old.currency,
            "cross_contract_gap_not_pnl":new_open-old_close,**RESEARCH}

def replay_futures(spec,events,fees):
    """One dated contract; explicit fills and settlement marks, signed quantity.
    No roll jumps, no automatic exercise, delivery, order placement or fills.
    P&L is variation/realized cash since first fill plus fees; open unrealized is separate.
    """
    qty=0;basis=None;cash=0.;total_fees=0.;prev=None;seen=set()
    rows=[]
    for e in events:
        eid=code(e["event_id"]);at=stamp(e["time_utc"])
        need(eid not in seen and (prev is None or at>=prev),"duplicate or out-of-order event")
        need(e["contract_id"]==spec.contract_id,"wrong contract")
        seen.add(eid);prev=at
        if e["kind"]=="FILL":
            need(at<=stamp(spec.last_trade_utc),"fill past last trade")
            q=contracts(e["signed_qty"]);p=spec.check_price(e["price"])
            cost=fees.per_fill(q,p,spec.multiplier)
            total_fees+=cost
            cash-=cost
            if qty==0 or qty*q>0:
                basis=p if qty==0 else (abs(qty)*basis+abs(q)*p)/(abs(qty)+abs(q))
                qty+=q
            else:
                # Cross through flat must be separate explicitly identified fills.
                need(abs(q)<=abs(qty),"explicit close then new open required")
                cash+=(-q)*(p-basis)*spec.multiplier
                qty+=q
                if qty==0:basis=None
        elif e["kind"]=="SETTLEMENT":
            need(at<=stamp(spec.expiry_utc),"settlement past expiry")
            p=finite(e["price"])
            if qty:
                cash+=qty*(p-basis)*spec.multiplier;basis=p
        else:raise ValueError("unsupported futures event")
        rows.append({"event_id":eid,"time_utc":e["time_utc"],"qty":qty,
                     "basis":basis,"cumulative_cash_net_fees":cash})
    return {"status":"RESEARCH_REPLAY","contract_id":spec.contract_id,"currency":spec.currency,
            "open_contracts":qty,"basis":basis,"cash_net_fees":cash,"fees":total_fees,
            "unrealized_included":False,"expiry_handling":"EXTERNAL_REQUIRED",
            "ledger":rows,**RESEARCH}

@dataclass(frozen=True)
class OptionSpec:
    contract_id:str
    underlying_id:str
    underlying_type:str # FUTURE or SPOT
    right:str # CALL or PUT
    style:str # EUROPEAN or AMERICAN
    strike:float
    multiplier:float
    currency:str
    expiry_utc:str
    premium_style:str # PREMIUM_PAID only; futures-style margining excluded
    settlement:str # CASH or PHYSICAL; exercise event not simulated
    source:str
    def __post_init__(self):
        code(self.contract_id);code(self.underlying_id);code(self.source);ccy(self.currency)
        need(self.contract_id!=self.underlying_id,"distinct option contract")
        need(self.underlying_type in ("FUTURE","SPOT"),"unsupported underlying")
        need(self.right in ("CALL","PUT") and self.style in ("EUROPEAN","AMERICAN"),"unknown option style/right")
        need(finite(self.strike)>0 and finite(self.multiplier)>0,"strike/multiplier positive required")
        need(self.premium_style=="PREMIUM_PAID","unsupported premium settlement model")
        need(self.settlement in ("CASH","PHYSICAL"),"unknown settlement")
        stamp(self.expiry_utc)

@dataclass(frozen=True)
class Market:
    underlying:float
    vol:float
    rate:float
    dividend_yield:float
    time_years:float
    def __post_init__(self):
        need(finite(self.underlying)>0 and finite(self.vol)>=0 and finite(self.time_years)>=0,
             "positive underlying; nonnegative vol/tau required")
        finite(self.rate);finite(self.dividend_yield)

def payoff(o,s):
    return max(0.,(1 if o.right=="CALL" else -1)*(s-o.strike))

def discounted_factors(o,m):
    dr=exp(-m.rate*m.time_years)
    dq=dr if o.underlying_type=="FUTURE" else exp(-m.dividend_yield*m.time_years)
    if o.underlying_type=="FUTURE":need(m.dividend_yield==0,"futures dividend input must be zero")
    need(isfinite(dr) and isfinite(dq),"discount overflow")
    return dr,dq

def european(o,m):
    """Premium-paid Black-76 for future, BSM for spot; quote-unit present value."""
    need(o.style=="EUROPEAN","European formula is not American pricing")
    dr,dq=discounted_factors(o,m)
    s,k,t,sig=m.underlying,o.strike,m.time_years,m.vol
    sign=1 if o.right=="CALL" else -1
    if t==0:return payoff(o,s)
    if sig==0:return max(0.,sign*(s*dq-k*dr))
    scale=sig*sqrt(t)
    if scale<1e-12:return max(0.,sign*(s*dq-k*dr))
    d1=(log(s/k)+(0 if o.underlying_type=="FUTURE" else (m.rate-m.dividend_yield)*t)+.5*scale*scale)/scale
    d2=d1-scale
    return max(0.,sign*(s*dq*cdf(sign*d1)-k*dr*cdf(sign*d2)))

def european_greeks(o,m):
    """Delta per underlying point, gamma per point squared, vega per +1 vol point,
    theta per calendar day, rho per +1bp. All quote-unit; fixed underlying input.
    """
    price=european(o,m)
    t,s,k,v=m.time_years,m.underlying,o.strike,m.vol
    need(t>0 and v>0,"Greeks undefined at expiry or zero volatility")
    dr,dq=discounted_factors(o,m);sc=v*sqrt(t)
    b=0 if o.underlying_type=="FUTURE" else m.rate-m.dividend_yield
    d1=(log(s/k)+b*t+.5*sc*sc)/sc;d2=d1-sc
    sign=1 if o.right=="CALL" else -1
    delta=sign*dq*cdf(sign*d1)
    gamma=dq*pdf(d1)/(s*sc)
    vega=s*dq*pdf(d1)*sqrt(t)*.01
    base=-s*dq*pdf(d1)*v/(2*sqrt(t))
    if o.underlying_type=="FUTURE":
        theta=(base+m.rate*price)/365
        rho=-t*price*.0001
    else:
        theta=(base-sign*m.rate*k*dr*cdf(sign*d2)+sign*m.dividend_yield*s*dq*cdf(sign*d1))/365
        rho=sign*k*t*dr*cdf(sign*d2)*.0001
    return {"price":price,"delta_per_point":delta,"gamma_per_point_squared":gamma,
            "vega_per_vol_point":vega,"theta_per_calendar_day":theta,"rho_per_bp":rho}

def american(o,m,steps=400):
    """CRR premium-paid option approximation; early exercise payoff at tree nodes.
    For futures use zero drift under risk-neutral measure, not r-q.
    """
    need(o.style=="AMERICAN","American style required")
    need(type(steps) is int and 2<=steps<=2000,"tree steps outside bound")
    discounted_factors(o,m)
    if m.time_years==0:return payoff(o,m.underlying)
    need(m.vol>0,"American zero vol unsupported")
    dt=m.time_years/steps; jump=m.vol*sqrt(dt)
    need(jump*steps<690,"tree numerical range exceeded")
    u=exp(jump);d=1/u
    drift=0 if o.underlying_type=="FUTURE" else m.rate-m.dividend_yield
    p=(exp(drift*dt)-d)/(u-d)
    need(0<=p<=1,"CRR probability invalid; more steps or different model required")
    discount=exp(-m.rate*dt)
    # Recombining tree; O(N) memory. Use exp to avoid cumulative overflow.
    values=[payoff(o,m.underlying*exp((2*j-steps)*jump)) for j in range(steps+1)]
    for n in range(steps-1,-1,-1):
        values=[max(payoff(o,m.underlying*exp((2*j-n)*jump)),
                    discount*(p*values[j+1]+(1-p)*values[j])) for j in range(n+1)]
    return values[0]

def option_value(o,m,steps=400):
    return european(o,m) if o.style=="EUROPEAN" else american(o,m,steps)

def implied_vol(o,m,premium,high=5.,tol=1e-10):
    """European premium quote only; no extrapolation on arbitrage violations."""
    need(o.style=="EUROPEAN" and m.time_years>0,"European unexpired IV required")
    premium=finite(premium);need(premium>=0 and finite(high)>0,"invalid IV input")
    dr,dq=discounted_factors(o,m)
    lo=max(0.,(1 if o.right=="CALL" else -1)*(m.underlying*dq-o.strike*dr))
    upper=m.underlying*dq if o.right=="CALL" else o.strike*dr
    need(lo-tol<=premium<upper,"premium outside no-arbitrage bounds")
    if premium<=lo+tol:return 0.
    def f(v):return european(o,Market(m.underlying,v,m.rate,m.dividend_yield,m.time_years))
    need(f(high)>=premium,"IV exceeds declared upper bound")
    a,b=0.,high
    for _ in range(100):
        mid=(a+b)/2
        if f(mid)<premium:a=mid
        else:b=mid
        if b-a<tol:break
    return (a+b)/2

def option_trade_pnl(o,qty,entry,exit,fees):
    """Premium cash-flow P&L for two actual closes, not model marks or exercise."""
    qty=contracts(qty);entry=finite(entry);exit=finite(exit)
    need(entry>=0 and exit>=0,"negative premium")
    gross=qty*(exit-entry)*o.multiplier
    costs=fees.per_fill(qty,entry,o.multiplier)+fees.per_fill(qty,exit,o.multiplier)
    return {"gross":gross,"fees":costs,"net":gross-costs,"currency":o.currency,**RESEARCH}

@dataclass(frozen=True)
class Quote:
    instrument_id:str
    bid:float
    ask:float
    time_utc:str
    source:str
    currency:str
    def __post_init__(self):
        code(self.instrument_id);code(self.source);ccy(self.currency);stamp(self.time_utc)
        need(finite(self.ask)>=finite(self.bid),"crossed quote")
    @property
    def mid(self):return (self.bid+self.ask)/2

def fresh(q,asof,max_age):
    need(finite(max_age)>0,"max_age must be positive")
    age=(stamp(asof)-stamp(q.time_utc)).total_seconds()
    need(0<=age<=max_age,"future or stale quote")

def iv_chain(options,quotes,underlying_quotes,asof,rate,dividend_yield=0.,
             max_age=60,max_skew=2):
    """Reimplement GS MarketDataVolShockScenario snapshot concept causally:
    latest eligible quote per exact contract, no forward fill or smile extrapolation.
    Every option and its own dated underlying must be synchronized.
    """
    stamp(asof);need(finite(max_skew)>=0,"invalid quote skew")
    need(len(options)>0,"empty option chain")
    specs={x.contract_id:x for x in options}
    need(len(specs)==len(options),"duplicate option spec")
    def latest(seq):
        out={};seen=set()
        for q in seq:
            k=(q.instrument_id,stamp(q.time_utc))
            need(k not in seen,"duplicate quote timestamp")
            seen.add(k)
            if k[1]<=stamp(asof) and (q.instrument_id not in out or stamp(out[q.instrument_id].time_utc)<k[1]):
                out[q.instrument_id]=q
        return out
    op=latest(quotes);under=latest(underlying_quotes)
    rows=[]
    for oid,o in sorted(specs.items(),key=lambda item:(item[1].underlying_id,stamp(item[1].expiry_utc),item[1].strike,item[1].right)):
        try:
            a,b=op[oid],under[o.underlying_id]
            fresh(a,asof,max_age);fresh(b,asof,max_age)
            need(a.currency==b.currency==o.currency,"quote currency mismatch")
            need(a.bid>=0 and b.bid>0,"negative premium/nonpositive option underlying")
            need(abs((stamp(a.time_utc)-stamp(b.time_utc)).total_seconds())<=max_skew,"quote skew")
            t=(stamp(o.expiry_utc)-stamp(asof)).total_seconds()/(365*86400)
            m=Market(b.mid,.2,rate,dividend_yield if o.underlying_type=="SPOT" else 0.,t)
            # Bid/mid/ask are indicative volatility bounds using same underlying midpoint.
            vols={k:implied_vol(o,m,v) for k,v in (("bid_iv",a.bid),("mid_iv",a.mid),("ask_iv",a.ask))}
            row={"option_id":oid,"underlying_id":o.underlying_id,"expiry_utc":o.expiry_utc,
                 "strike":o.strike,"right":o.right,"option_quote_time":a.time_utc,
                 "underlying_quote_time":b.time_utc,"option_quote_source":a.source,
                 "underlying_quote_source":b.source,"status":"RESEARCH_IV",**vols}
        except (KeyError,ValueError,OverflowError) as e:
            row={"option_id":oid,"status":"BLOCKED","reason":str(e)}
        rows.append(row)
    return {"asof":asof,"rows":rows,"complete":all(r["status"]=="RESEARCH_IV" for r in rows),
            "method":"EUROPEAN_IV_AT_UNDERLYING_MID_NO_INTERPOLATION",**RESEARCH}

def from_dict(cls,data):return cls(**data)

def portfolio_review(data):
    """Structured research input. Valuation and stress in explicit account currency.
    Net Greeks are bucketed by exact underlying, not summed across unlike units.
    """
    at=data["asof"];now=stamp(at);account=ccy(data["account_currency"])
    max_age=finite(data["max_age_seconds"])
    need(finite(data["max_quote_skew_seconds"])>=0,"quote skew must be nonnegative")
    need(max_age>0,"max_age required")
    futures=[FutureSpec(**x) for x in data.get("futures",[])]
    options=[OptionSpec(**x) for x in data.get("options",[])]
    fs={x.contract_id:x for x in futures};os={x.contract_id:x for x in options}
    need(len(fs)==len(futures) and len(os)==len(options) and not set(fs)&set(os),"duplicate contract ID")
    raw_quotes=[Quote(**x) for x in data["quotes"]]
    qs={x.instrument_id:x for x in raw_quotes}
    need(len(qs)==len(raw_quotes),"duplicate snapshot quote")
    fx=data.get("fx_to_account",{})
    def fx_rate(currency):
        if currency==account:return 1.
        x=fx[currency]
        need(x["from_currency"]==currency and x["to_currency"]==account,"FX conversion direction mismatch")
        code(x["source"])
        age=(now-stamp(x["time_utc"])).total_seconds()
        need(0<=age<=max_age and finite(x["rate"])>0,"invalid/stale FX conversion")
        return x["rate"]
    def mark(id,currency):
        q=qs[id];fresh(q,at,max_age);need(q.currency==currency,"currency mismatch")
        return q
    # Existing positions are explicit signed integer contracts, not instructions.
    positions=data["positions"]
    need(len(positions)>0,"empty portfolio")
    keys=[code(p["position_id"]) for p in positions]
    need(len(set(keys))==len(keys),"duplicate position ID")
    base=[];buckets={};scens=data["scenarios"]
    need(isinstance(scens,dict) and bool(scens),"scenarios required")
    for p in positions:
        pid=p["position_id"];cid=p["contract_id"];qty=contracts(p["signed_qty"])
        if cid in fs:
            f=fs[cid];need(now<=stamp(f.last_trade_utc),"future past last trade")
            q=mark(cid,f.currency);rate=fx_rate(f.currency);mult=f.multiplier
            mv=0. # variation margin accounting, not notional value booked as asset
            g={"delta_per_point":1.,"gamma_per_point_squared":0.,"vega_per_vol_point":0.,"theta_per_calendar_day":0.,"rho_per_bp":0.}
            info={"position_id":pid,"contract_id":cid,"factor":cid,"currency":f.currency,
                  "signed_qty":qty,"multiplier":mult,"fx_to_account":rate,"model_price":q.mid,
                  "model_premium_value_account":None,"gross_notional_account":abs(qty*q.mid*mult*rate),
                  "mark_time":q.time_utc,"model":"FUTURE_LINEAR","greeks":g,"quote_source":q.source}
            base.append((info,f,None,q.mid))
        else:
            o=os[cid]
            if o.underlying_type=="FUTURE":
                f=fs[o.underlying_id]
                need(f.currency==o.currency and now<=stamp(f.last_trade_utc) and stamp(o.expiry_utc)<=stamp(f.expiry_utc),"underlying futures metadata mismatch")
            q=mark(o.underlying_id,o.currency)
            premium=mark(cid,o.currency)
            need(premium.bid>=0 and abs((stamp(q.time_utc)-stamp(premium.time_utc)).total_seconds())<=finite(data["max_quote_skew_seconds"]),
                 "invalid premium/underlying quote alignment")
            t=(stamp(o.expiry_utc)-now).total_seconds()/(365*86400)
            need(t>0,"expired option requires settlement handling")
            v=p.get("volatility")
            if v is None:
                m0=Market(q.mid,.2,p["rate"],p.get("dividend_yield",0.),t)
                v=implied_vol(o,m0,premium.mid)
                vol_source="OBSERVED_MID_IMPLIED_VOL"
            else:
                vol_source=code(p["vol_source"])
                vol_age=(now-stamp(p["vol_time_utc"])).total_seconds()
                need(0<=vol_age<=max_age,"stale/future volatility")
            m=Market(q.mid,v,p["rate"],p.get("dividend_yield",0.),t)
            px=option_value(o,m)
            g=european_greeks(o,m) if o.style=="EUROPEAN" and m.vol>0 else None
            rate=fx_rate(o.currency);mult=o.multiplier
            info={"position_id":pid,"contract_id":cid,"factor":o.underlying_id,"currency":o.currency,
                  "signed_qty":qty,"multiplier":mult,"fx_to_account":rate,"model_price":px,
                  "model_premium_value_account":qty*px*mult*rate,
                  "observed_mid_premium":premium.mid,"observed_bid":premium.bid,"observed_ask":premium.ask,
                  "observed_less_model_account":qty*(premium.mid-px)*mult*rate,
                  "gross_underlying_notional_account":abs(qty*m.underlying*mult*rate),
                  "model":"BLACK76" if o.style=="EUROPEAN" and o.underlying_type=="FUTURE" else "BSM" if o.style=="EUROPEAN" else "CRR_AMERICAN",
                  "greeks":g,"vol":v,"vol_source":vol_source,"mark_time":q.time_utc,
                  "premium_time":premium.time_utc,"quote_source":q.source}
            base.append((info,o,m,px))
        bucket=buckets.setdefault(info["factor"],{"currency":account,"underlying_quote_currency":info["currency"],
                                                        "complete":True,"sensitivities":{}})
        need(bucket["underlying_quote_currency"]==info["currency"],"inconsistent factor quote unit/currency")
        if g is None:bucket["complete"]=False
        else:
            for key,val in g.items():
                if key=="price":continue
                bucket["sensitivities"][key]=bucket["sensitivities"].get(key,0.)+val*qty*mult*rate
    # Absolute underlying-point shifts; vol points / bps explicitly scaled.
    reports={}
    for name,s in scens.items():
        code(name);days=finite(s["calendar_days"])
        need(days>=0,"negative scenario horizon")
        movements=s["underlying_point_shocks"]
        need(set(movements)==set(buckets),"scenario must specify exact underlying factors")
        used_vol={info["factor"] for info,o,m,px in base if m is not None}
        need(set(s["vol_point_shocks"])==used_vol,"scenario must specify option vol factors")
        rb=finite(s["rate_bp_shock"])/10000
        per=[];total=0.
        for info,o,m,px in base:
            factor=info["factor"];change=finite(movements[factor]);q=info["signed_qty"]
            size=q*info["multiplier"]*info["fx_to_account"]
            if m is None:
                need(now.timestamp()+days*86400<=stamp(o.last_trade_utc).timestamp(),"scenario crosses future last trade")
                pnl=scenario_pnl([LinearExposure(factor,size)],[FactorShock(factor,change)])
            else:
                tv=m.time_years-days/365
                need(tv>=0,"scenario crosses option expiry; exercise/assignment external")
                sigma=m.vol+finite(s["vol_point_shocks"][factor])*.01
                bumped=Market(m.underlying+change,sigma,m.rate+rb,m.dividend_yield,tv)
                pnl=size*(option_value(o,bumped)-px)
            need(isfinite(pnl),"nonfinite scenario P&L")
            per.append({"position_id":info["position_id"],"pnl_account":pnl})
            total+=pnl
        reports[name]={"pnl_account":total,"positions":per}
    margin={"status":"HOLD","reason":"MISSING_EXTERNAL_MARGIN_SNAPSHOT"}
    if data.get("margin_snapshot") is not None:
        ms=data["margin_snapshot"]
        code(ms["source"])
        age=(now-stamp(ms["time_utc"])).total_seconds()
        need(0<=age<=finite(ms["max_age_seconds"]),"stale/future margin snapshot")
        equity=finite(ms["equity_account"]);need(equity>0,"nonpositive account equity")
        need(ms["currency"]==account,"margin currency mismatch")
        requirements=ms["per_position"]
        need(set(requirements)==set(keys),"margin incomplete for positions")
        initial=maintenance=0.
        for info,_,_,_ in base:
            r=requirements[info["position_id"]]
            need(r["contract_id"]==info["contract_id"] and r["signed_qty"]==info["signed_qty"],
                 "margin snapshot position mismatch")
            a,b=finite(r["initial_per_contract_account"]),finite(r["maintenance_per_contract_account"])
            need(a>=b>=0,"invalid margin terms")
            initial+=abs(info["signed_qty"])*a
            maintenance+=abs(info["signed_qty"])*b
        margin={"status":"RESEARCH_GROSS_NO_OFFSETS","equity_account":equity,
                "initial_margin_account":initial,"maintenance_margin_account":maintenance,
                "equity_less_initial":equity-initial,
                "stress_equity_less_maintenance":{n:equity+z["pnl_account"]-maintenance for n,z in reports.items()},
                "source":ms["source"],"time_utc":ms["time_utc"],
                "warning":"Static broker-supplied per-contract inputs; no SPAN offsets or stressed margin recalculation"}
    return {"schema":"QUANTIS_DERIVATIVES_REVIEW_V1","version":VERSION,"status":"RESEARCH_ONLY",
            "asof":at,"account_currency":account,"positions":[x[0] for x in base],
            "risk_by_underlying":buckets,"scenarios":reports,
            "scenario_fx":"FIXED_EXPLICIT_ASOF_CONVERSION_NOT_FX_STRESS",
            "margin":margin,
            "exercise_assignment":"NOT_SIMULATED","execution_costs":"NOT_INCLUDED_IN_HYPOTHETICAL_MARK_SHOCKS",**RESEARCH}
