from evidence_gate import sha256_file
from quantis_e2e import wfa,oos
import json


def fixture(root):
    identity={k:"a"*64 for k in ("source_sha256","strategy_ir_sha256","generated_strategy_sha256","catalog_sha256","cost_model_sha256")}
    def write(name,obj):
        p=root/(name+'.json');p.write_text(json.dumps(obj));return {'path':p.name,'sha256':sha256_file(p)}
    def run(name,window,params,pnl):
        return write(name,{'run_id':'r','identity':identity,'window':window,'params':params,'engine':'NautilusTrader BacktestEngine','cost_complete':True,'raw_event_count':1000,'trades':[{'entry_time':window[0],'exit_time':window[0],'pnl':pnl}]})
    folds=[]
    for i in (1,3):
        train=[f'2026-01-0{i}T00:00:00Z',f'2026-01-0{i+1}T00:00:00Z'];val=[train[1],f'2026-01-0{i+2}T00:00:00Z']
        params={'x':2};folds.append({'train_window':train,'validation_window':val,'candidates':[{'params':{'x':1},'execution':run('a'+str(i),train,{'x':1},1)},{'params':params,'execution':run('b'+str(i),train,params,2)}],'selected_params':params,'validation_execution':run('v'+str(i),val,params,3)})
    cut='2026-01-06T00:00:00Z';oos_window=[cut,'2026-01-07T00:00:00Z']
    plan={'run_id':'r','identity':identity,'objective':'net_pnl','oos_cutoff':cut,'selected_at':'2026-02-02T00:00:00Z','folds':folds,'final_params':{'x':2}}
    lock={'run_id':'r','identity':identity,'cutoff':cut,'locked_at':'2026-02-01T00:00:00Z','window':oos_window}
    ref=write('plan',plan);o=write('oos',{'lock_evidence':write('lock',lock),'execution':run('test',oos_window,{'x':2},5)})
    return write,plan,ref,o


def test_actual_candidate_evidence_and_oos_receipt(tmp_path):
    _,_,ref,o=fixture(tmp_path)
    w=wfa([],selection_provenance=ref,evidence_root=tmp_path,run_id='r');assert w['status']=='COMPLETE',w
    r=oos([],lock_manifest=o,evidence_root=tmp_path,run_id='r',wfa_result=w);assert r['status']=='COMPLETE' and r['net']==5,r


def test_hash_tamper_and_selection_leakage(tmp_path):
    write,plan,ref,_=fixture(tmp_path)
    plan['folds'][0]['selected_params']={'x':1};ref=write('plan',plan)
    r=wfa([],selection_provenance=ref,evidence_root=tmp_path,run_id='r');assert r['status']=='BLOCKED' and 'selection_not_reproducible' in r['reason']
    (tmp_path/'plan.json').write_text('{}');r=wfa([],selection_provenance=ref,evidence_root=tmp_path,run_id='r');assert 'sha256_mismatch' in r['reason']


def test_future_validation_overlap(tmp_path):
    write,plan,_,_=fixture(tmp_path)
    plan['folds'][0]['validation_window'][0]=plan['folds'][0]['train_window'][0]
    r=wfa([],selection_provenance=write('plan',plan),evidence_root=tmp_path,run_id='r');assert 'temporal_leakage' in r['reason']


def test_attestation_is_bound_to_independent_pin_and_run(tmp_path):
    import pytest
    from acceptance_attestation import verify_internal_attestation,binding,CHECKS
    run={'run_id':'r','trades':[{'pnl':1}]}
    p=tmp_path/'receipt.json';p.write_text(json.dumps({'scope':'INTERNAL_PIPELINE_ONLY','run_id':'r','run_binding_sha256':binding(run),'checks':{k:True for k in CHECKS}}))
    ref={'path':p.name,'sha256':sha256_file(p)}
    with pytest.raises(ValueError,match='attestation_required'):
        verify_internal_attestation(run,tmp_path,ref,None)
    assert verify_internal_attestation(run,tmp_path,ref,ref['sha256'])
    run['trades'][0]['pnl']=2
    with pytest.raises(ValueError,match='binding_mismatch'):
        verify_internal_attestation(run,tmp_path,ref,ref['sha256'])
