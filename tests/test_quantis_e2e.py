from quantis_e2e import metrics,wfa,oos,mc,finalize
def sample():
 t=[{'entry_time':'2026-01-01','exit_time':'2026-01-01','pnl':10,'qty':.01,'r':1,'mae_price':-2,'mfe_price':12},{'entry_time':'2026-01-02','exit_time':'2026-01-02','pnl':-5,'qty':.01,'r':-.5,'mae_price':-6,'mfe_price':2}]*8
 e=[{'time':'2026-01-%02d'%i,'equity':1000+i} for i in range(1,17)]
 return t,e
def test_metrics_contract():
 t,e=sample();m=metrics(t,e,1000,2);assert m['total_trades']==16;assert 'sortino' in m and 'kelly_f' in m and 'cost_pct' in m;assert isinstance(m['pf'],dict);assert m['mae_price']==-4.0 and m['mfe_price']==7.0 and m['excursion_unit']=='PRICE'
def test_validation_contract():
 t,e=sample();assert wfa(t)['status']=='BLOCKED';assert oos(t)['status']=='BLOCKED';p={'method':'grid','candidate_count':2,'selected_params':{'x':1},'train_windows':[['2026-01-01','2026-01-04']],'validation_windows':[['2026-01-05','2026-01-08']],'evidence_sha256':'abc'};assert wfa(t,selection_provenance=p)['status']=='BLOCKED';m={'locked_before_selection':True,'cutoff':'2026-01-02','evidence_sha256':'def'};assert oos(t,lock_manifest=m)['status']=='BLOCKED';z=mc(t,20);assert z['status']=='COMPLETE' and z['method']=='MOVING_BLOCK_BOOTSTRAP' and z['block_size']>=2
def test_dashboard_and_json(tmp_path):
 t,e=sample();r={'symbol':'XAUUSD','trades':t,'equity':e,'initial_balance':1000,'total_cost':2,'selection_provenance':{'method':'test_grid','candidate_count':2,'selected_params':{'x':1},'train_windows':[['2026-01-01','2026-01-04']],'validation_windows':[['2026-01-05','2026-01-08']],'evidence_sha256':'abc'},'oos_lock_manifest':{'locked_before_selection':True,'cutoff':'2026-01-10','evidence_sha256':'def'}};x=finalize(r,tmp_path);assert (tmp_path/'dashboard.png').exists();assert (tmp_path/'evaluation.json').exists();assert x['run_id']==x['dashboard']['run_id'];assert len(x['dashboard']['sha256'])==64;assert 'catalog_certification_missing' in x['evaluation']['reasons']

def test_exness_cost_profile_ready():
    from cost_model import CostModel,validate_cost_model,trade_cost
    v=validate_cost_model(CostModel());assert v["ready"];assert v["commission_per_lot_side"]==12.0;assert v["rebates_in_performance"] is False
    x=trade_cost(1.0);assert x["net"]==24.0;assert x["rebate_applied"]==0.0


def test_research_mirror_never_passes_even_with_forged_certification(tmp_path):
    t,e=sample()
    record={
      'symbol':'XAUUSD','trades':t,'equity':e,'initial_balance':1000,
      'catalog_certification':{'status':'CERTIFIED'},
      'research_mode':True,
      'raw_data_fidelity_blockers':['THIRD_PARTY_MIRROR_NOT_SOURCE_AUTHENTICATED'],
      'execution_assumptions':{'risk_engine_bypass':True,'high_margin_requirements_modelled':False},
      'engine':'NautilusTrader BacktestEngine','raw_event_count':100000,
      'conversion_fidelity':1.0,'conversion_blockers':[],
      'catalog_identity':['fixture'],
    }
    result=finalize(record,tmp_path)
    assert result['evaluation']['decision']=='HOLD'
    assert {'research_mode_not_certified','raw_data_fidelity_blocked','margin_fidelity_not_verified',
            'risk_engine_bypassed'}.issubset(set(result['evaluation']['reasons']))


def test_unverified_compiler_and_missing_raw_execution_block(tmp_path):
    t,e=sample()
    record={'symbol':'XAUUSD','trades':t,'equity':e,'initial_balance':1000,
            'conversion_fidelity':0.8,'conversion_blockers':['unsupported_control_flow'],
            'raw_event_count':0,'engine':'reference_engine'}
    result=finalize(record,tmp_path)
    assert result['evaluation']['decision']=='HOLD'
    assert {'conversion_blockers_present','conversion_fidelity_not_full',
            'raw_event_count_invalid','primary_engine_not_nautilus'}.issubset(
             set(result['evaluation']['reasons']))


def test_recovery_factor_uses_absolute_peak_to_trough():
    t,e=sample();e=[{'time':'2026-01-01','equity':2000},{'time':'2026-01-02','equity':1800}]
    m=metrics(t,e,1000,2);assert abs(m['rf']['value']-m['net_pnl']/200)<1e-12


def test_invalid_cost_configuration_cannot_be_ready():
    from cost_model import CostModel,validate_cost_model
    assert not validate_cost_model(CostModel(rebates_in_performance=True))['ready']
    assert not validate_cost_model(CostModel(commission_per_lot_side=float('nan')))['ready']

def test_monte_carlo_reproducible_drawdown_and_invalid_input():
    import pytest
    x=mc([{"pnl":-10}],20,seed=7,initial_balance=100)
    assert x==mc([{"pnl":-10}],20,seed=7,initial_balance=100)
    assert x["drawdown_p95_usd"]==10 and x["drawdown_p95_fraction"]==.1
    for trades,kwargs in [([{"pnl":float("nan")}],{}),([{"pnl":1}],{"runs":0}),([{"pnl":1}],{"block_size":2})]:
        with pytest.raises(ValueError):mc(trades,**kwargs)

def test_metrics_first_period_return_and_loss_streak_are_chronological():
    import pytest
    t=[{"entry_time":"2026-01-03","exit_time":"2026-01-03","pnl":-1},
       {"entry_time":"2026-01-01","exit_time":"2026-01-01","pnl":1},
       {"entry_time":"2026-01-02","exit_time":"2026-01-02","pnl":-1}]
    e=[{"time":"2026-01-01","equity":101},{"time":"2026-01-02","equity":100},{"time":"2026-01-03","equity":99}]
    m=metrics(t,e,100)
    assert m["max_consecutive_losses"]==2
    assert m["daily_return"]==pytest.approx((.01-1/101-.01)/3)
