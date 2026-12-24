from quantis_e2e import metrics,wfa,oos,mc,finalize
def sample():
 t=[{'entry_time':'2026-01-01','exit_time':'2026-01-01','pnl':10,'qty':.01,'r':1,'mae_price':-2,'mfe_price':12},{'entry_time':'2026-01-02','exit_time':'2026-01-02','pnl':-5,'qty':.01,'r':-.5,'mae_price':-6,'mfe_price':2}]*8
 e=[{'time':'2026-01-%02d'%i,'equity':1000+i} for i in range(1,17)]
 return t,e
def test_metrics_contract():
 t,e=sample();m=metrics(t,e,1000,2);assert m['total_trades']==16;assert 'sortino' in m and 'kelly_f' in m and 'cost_pct' in m;assert isinstance(m['pf'],dict);assert m['mae_price']==-4.0 and m['mfe_price']==7.0 and m['excursion_unit']=='PRICE'
def test_validation_contract():
 t,e=sample();assert wfa(t)['status']=='BLOCKED';assert oos(t)['status']=='BLOCKED';p={'method':'grid','candidate_count':2,'selected_params':{'x':1},'train_windows':[['2026-01-01','2026-01-04']],'validation_windows':[['2026-01-05','2026-01-08']],'evidence_sha256':'abc'};assert wfa(t,selection_provenance=p)['status']=='COMPLETE';m={'locked_before_selection':True,'cutoff':'2026-01-02','evidence_sha256':'def'};assert oos(t,lock_manifest=m)['status']=='COMPLETE';z=mc(t,20);assert z['status']=='COMPLETE' and z['method']=='MOVING_BLOCK_BOOTSTRAP' and z['block_size']>=2
def test_dashboard_and_json(tmp_path):
 t,e=sample();r={'symbol':'XAUUSD','trades':t,'equity':e,'initial_balance':1000,'total_cost':2,'selection_provenance':{'method':'test_grid','candidate_count':2,'selected_params':{'x':1},'train_windows':[['2026-01-01','2026-01-04']],'validation_windows':[['2026-01-05','2026-01-08']],'evidence_sha256':'abc'},'oos_lock_manifest':{'locked_before_selection':True,'cutoff':'2026-01-10','evidence_sha256':'def'}};x=finalize(r,tmp_path);assert (tmp_path/'dashboard.png').exists();assert (tmp_path/'evaluation.json').exists();assert x['run_id']==x['dashboard']['run_id'];assert len(x['dashboard']['sha256'])==64;assert 'catalog_certification_missing' in x['evaluation']['reasons']

def test_exness_cost_profile_ready():
    from cost_model import CostModel,validate_cost_model,trade_cost
    v=validate_cost_model(CostModel());assert v["ready"];assert v["commission_per_lot_side"]==12.0;assert v["rebates_in_performance"] is False
    x=trade_cost(1.0);assert x["net"]==24.0;assert x["rebate_applied"]==0.0
