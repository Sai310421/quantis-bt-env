import json
import pytest
from broker_runtime import BrokerRuntime
from test_broker_cost_gate import sample
from evidence_gate import sha256_file

def runtime(tmp_path, policy="NEW_ORDERS_ONLY"):
    _,ref,_=sample(tmp_path)
    path=tmp_path/ref["path"]
    p=json.loads(path.read_text())
    p.update(margin_policy=policy,margin_policy_source="TEST FIXTURE ONLY")
    path.write_text(json.dumps(p))
    ref["sha256"]=sha256_file(path)
    return BrokerRuntime(tmp_path,ref,ref["sha256"],units_per_lot=100,
                         starting_balance=1000,min_margin_level=650)

def test_hmr_reserve_partial_fill_rollover_and_exit(tmp_path):
    x=runtime(tmp_path)
    x.advance(20,3300,3300.1)
    assert x.reserve("a","LONG",2)
    x.entry_fill("f1","a",20,1,3300.1)
    x.entry_fill("f2","a",20,1,3300.1)
    assert not x.reservations and x.margin_used()==pytest.approx(2*3300.1/2000)
    x.advance(45,3301,3301.1)
    assert not x.reserve("hmr","LONG",20)
    assert x.ledger[-1]["leverage"]==200
    assert x.margin_used()==pytest.approx(2*3300.1/2000)
    x.advance(55,3301,3301.1)
    assert [r["usd"] for r in x.ledger if r["type"]=="swap"]==[.06]
    x.advance(60,3302,3302.1)
    x.exit_fill("f3","a",60,1,3302);x.exit_fill("f4","a",60,1,3302)
    assert not x.positions and x.margin_used()==0
    assert x.balance==pytest.approx(1000+2*(3302-3300.1)-.48-.06)
    with pytest.raises(ValueError,match="duplicate_fill"):x.exit_fill("f4","a",60,1,3302)

def test_margin_policy_is_explicit_and_reprice_supported(tmp_path):
    x=runtime(tmp_path,"REPRICE_ALL_OPEN_AND_RESERVED")
    x.advance(20,3300,3300.1)
    assert x.reserve("a","LONG",1)
    x.entry_fill("f1","a",20,1,3300.1)
    x.advance(45,3301,3301.1)
    assert x.margin_used()==pytest.approx(3300.1/200)
    _,ref,pin=sample(tmp_path)
    with pytest.raises(ValueError,match="margin_policy_not_evidenced"):
        BrokerRuntime(tmp_path,ref,pin,units_per_lot=100,starting_balance=1000,min_margin_level=650)

def test_pending_cancel_and_rollover_boundary_fail_closed(tmp_path):
    x=runtime(tmp_path)
    x.advance(20,3300,3300.1)
    assert x.reserve("a","SHORT",2)
    x.entry_fill("f1","a",20,1,3300)
    x.cancel("a")
    x.advance(50,3300,3300.1)
    with pytest.raises(ValueError,match="rollover_fill_order_ambiguous"):
        x.exit_fill("f2","a",50,1,3300.1)
    assert [r["usd"] for r in x.ledger if r["type"]=="swap"]==[-.02]
    x.advance(60,3300,3300.1)
    x.exit_fill("f2","a",60,1,3300.1)
    assert x.balance==pytest.approx(1000-.1-.24+.02)
