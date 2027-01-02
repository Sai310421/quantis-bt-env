"""Dated broker schedule and event ledger for USD XAUUSD development/runtime.

No implied broker rates. The margin policy must be specified with the source
profile because HMR on new orders and repricing existing positions differ.
The ledger models explicit costs over actual fills (spread/slippage already
in fill prices). It is not itself historical broker or MT5 attestation.
"""
from dataclasses import dataclass
from broker_cost_gate import check, finite, timestamp, cover, lookup
from evidence_gate import read_json

POLICIES = {"NEW_ORDERS_ONLY", "REPRICE_ALL_OPEN_AND_RESERVED"}

@dataclass
class Position:
    side: str
    units: float
    entry: float
    entry_leverage: float

@dataclass
class Reservation:
    side: str
    units: float
    price: float
    leverage: float

class BrokerRuntime:
    def __init__(self, root, reference, trusted_sha256, *, units_per_lot, starting_balance,
                 min_margin_level):
        check(bool(trusted_sha256) and isinstance(reference,dict) and
              reference.get("sha256")==trusted_sha256,"independent_broker_profile_required")
        p=read_json(root,reference)
        check(p.get("schema")=="broker-historical-cost/1" and p.get("broker")=="EXNESS" and
              p.get("symbol")=="XAUUSD" and p.get("account_type") and
              p.get("account_currency")=="USD" and p.get("unit")=="USD_PER_LOT" and
              p.get("rebates_in_performance") is False and
              p.get("rollover_inventory_complete") is True,"broker_profile_policy_incomplete")
        self.start,self.end=p["start_ns"],p["end_ns"]
        check(timestamp(self.start) and timestamp(self.end) and self.start<self.end,"invalid_profile_interval")
        self.commission=p["commission_intervals"];self.margin=p["margin_intervals"]
        cover(self.commission,self.start,self.end,"commission_per_lot_side")
        cover(self.margin,self.start,self.end,"leverage")
        self.policy=p.get("margin_policy")
        check(self.policy in POLICIES and bool(p.get("margin_policy_source")),"margin_policy_not_evidenced")
        self.rollovers=p["rollovers"]
        last=self.start-1
        for row in self.rollovers:
            ns=row["time_ns"]
            check(timestamp(ns) and self.start<=ns<self.end and ns>last and
                  finite(row["long_charge_usd_per_lot"]) and finite(row["short_charge_usd_per_lot"]) and
                  bool(row.get("source_reference")),"invalid_rollover_inventory")
            last=ns
        check(finite(units_per_lot) and units_per_lot>0 and finite(starting_balance) and starting_balance>0 and
              finite(min_margin_level) and min_margin_level>0,"invalid_account_config")
        self.units_per_lot=units_per_lot;self.balance=starting_balance
        self.min_margin_level=min_margin_level
        self.positions={};self.reservations={};self.last_ns=None;self.bid=None;self.ask=None
        self.ledger=[];self._fill_ids=set()
        self.profile_sha256=trusted_sha256

    def advance(self,ns,bid,ask):
        check(timestamp(ns) and self.start<=ns<self.end and (self.last_ns is None or ns>=self.last_ns)
              and finite(bid) and finite(ask) and 0<bid<=ask,"invalid_quote_or_time")
        if self.last_ns is not None:
            for r in self.rollovers:
                if self.last_ns<r["time_ns"]<=ns:
                    for position,p in self.positions.items():
                        charge=p.units/self.units_per_lot*r[p.side.lower()+"_charge_usd_per_lot"]
                        self.balance-=charge
                        self.ledger.append({"type":"swap","ns":r["time_ns"],"position":position,"usd":charge})
        self.last_ns=ns;self.bid=bid;self.ask=ask

    def _ready(self):
        check(self.last_ns is not None,"quote_required")
        return lookup(self.margin,self.last_ns,"leverage")

    def equity(self):
        self._ready()
        return self.balance+sum((self.bid-p.entry)*p.units if p.side=="LONG" else
                                (p.entry-self.ask)*p.units for p in self.positions.values())

    def margin_used(self):
        leverage=self._ready()
        return sum(p.units*p.entry/(leverage if self.policy=="REPRICE_ALL_OPEN_AND_RESERVED" else p.entry_leverage)
                   for p in self.positions.values())+sum(
                   r.units*r.price/(leverage if self.policy=="REPRICE_ALL_OPEN_AND_RESERVED" else r.leverage)
                   for r in self.reservations.values())

    def reserve(self,order,side,units):
        """Reserve conservative initial margin and worst-case immediate spread/commission."""
        leverage=self._ready()
        check(order not in self.reservations and order not in self.positions and
              side in ("LONG","SHORT") and finite(units) and units>0,"invalid_order_reservation")
        price=self.ask if side=="LONG" else self.bid
        commission=units/self.units_per_lot*lookup(self.commission,self.last_ns,"commission_per_lot_side")
        # Pending fills may already consume equity, so include all pending entry costs.
        pending_cost=sum(r.units*(self.ask-self.bid)+r.units/self.units_per_lot*
                         lookup(self.commission,self.last_ns,"commission_per_lot_side")
                         for r in self.reservations.values())
        projected_equity=self.equity()-pending_cost-units*(self.ask-self.bid)-commission
        projected_margin=self.margin_used()+units*price/leverage
        level=100*projected_equity/projected_margin
        accepted=level>=self.min_margin_level
        self.ledger.append({"type":"margin_decision","order":order,"ns":self.last_ns,
                            "leverage":leverage,"projected_level":level,"accepted":accepted})
        if accepted:self.reservations[order]=Reservation(side,units,price,leverage)
        return accepted

    def cancel(self,order):
        check(order in self.reservations,"unknown_pending_order")
        del self.reservations[order]

    def _fill_check(self,fill_id,ns,units,price):
        self._ready()
        check(isinstance(fill_id,str) and bool(fill_id) and fill_id not in self._fill_ids and
              ns==self.last_ns and finite(units) and units>0 and finite(price) and price>0,
              "invalid_or_duplicate_fill")
        check(not any(r["time_ns"]==ns for r in self.rollovers),"rollover_fill_order_ambiguous")

    def _commission(self,units):
        return units/self.units_per_lot*lookup(self.commission,self.last_ns,"commission_per_lot_side")

    def entry_fill(self,fill_id,order,ns,units,price):
        self._fill_check(fill_id,ns,units,price)
        r=self.reservations.get(order)
        check(r is not None and units<=r.units+1e-9,"fill_exceeds_reserved_quantity")
        p=self.positions.get(order)
        if p is None:
            p=Position(r.side,0,price,r.leverage);self.positions[order]=p
        p.entry=(p.entry*p.units+price*units)/(p.units+units);p.units+=units
        r.units-=units
        if r.units<=1e-9:del self.reservations[order]
        commission=self._commission(units)
        self.balance-=commission;self._fill_ids.add(fill_id)
        self.ledger.append({"type":"entry_fill","id":fill_id,"position":order,"ns":ns,"units":units,
                            "price":price,"commission_usd":commission})

    def exit_fill(self,fill_id,order,ns,units,price):
        self._fill_check(fill_id,ns,units,price)
        p=self.positions.get(order)
        check(p is not None and units<=p.units+1e-9,"close_exceeds_open_quantity")
        gross=(price-p.entry)*units*(1 if p.side=="LONG" else -1)
        commission=self._commission(units);self.balance+=gross-commission
        p.units-=units
        if p.units<=1e-9:del self.positions[order]
        self._fill_ids.add(fill_id)
        self.ledger.append({"type":"exit_fill","id":fill_id,"position":order,"ns":ns,"units":units,
                            "price":price,"gross_usd":gross,"commission_usd":commission})
