"""Validate executed WFA/OOS evidence, not claims or metadata-only flags.

A verified hash binds bytes, not authorship or wall-clock time. The final
acceptance gate additionally requires independently pinned execution evidence.
"""
import math
from datetime import datetime, timezone
from evidence_gate import read_json, canonical_sha, SHA256


def timestamp(value):
    dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise ValueError('timezone_required')
    return dt.astimezone(timezone.utc)


def window(value):
    if len(value) != 2:
        raise ValueError('invalid_window')
    start, end = map(timestamp, value)
    if start >= end:
        raise ValueError('invalid_window')
    return start, end


def validate_execution(result, run_id, expected_window, params, identity, *, development=False):
    if result.get('run_id') != run_id or result.get('params') != params:
        raise ValueError('execution_identity_mismatch')
    if result.get('identity') != identity:
        raise ValueError('execution_source_data_cost_identity_mismatch')
    if window(result['window']) != expected_window:
        raise ValueError('execution_window_mismatch')
    if development:
        if result.get('scope') != 'BOUNDED_DEVELOPMENT_FIXTURE' or result.get('engine') != 'DEVELOPMENT_FIXTURE' or result.get('cost_complete') is not False:
            raise ValueError('development_scope_invalid')
    elif result.get('scope') == 'BOUNDED_DEVELOPMENT_FIXTURE' or result.get('engine') != 'NautilusTrader BacktestEngine' or result.get('cost_complete') is not True:
        raise ValueError('execution_or_cost_incomplete')
    ticks = result.get('raw_event_count')
    if type(ticks) is not int or ticks <= 0:
        raise ValueError('raw_events_missing')
    trades = result['trades']
    if not isinstance(trades, list):
        raise ValueError('invalid_trade_inventory')
    start, end = expected_window
    for trade in trades:
        entry, exit = timestamp(trade['entry_time']), timestamp(trade['exit_time'])
        if not start <= entry <= exit < end or not math.isfinite(float(trade['pnl'])):
            raise ValueError('trade_outside_window_or_invalid')
    return sum(float(t['pnl']) for t in trades)


def validate_wfa(root, reference, run_id, *, development=False):
    plan = read_json(root, reference)
    if (plan.get('scope') == 'BOUNDED_DEVELOPMENT_FIXTURE') != development:
        raise ValueError('wfa_scope_invalid')
    if not run_id or plan['run_id'] != run_id or plan['objective'] != 'net_pnl':
        raise ValueError('wfa_identity_or_objective_invalid')
    identity=plan['identity']
    for key in ('source_sha256','strategy_ir_sha256','generated_strategy_sha256','catalog_sha256','cost_model_sha256'):
        if not SHA256.fullmatch(str(identity.get(key,''))):raise ValueError('wfa_identity_digest_invalid:'+key)
    cutoff = timestamp(plan['oos_cutoff'])
    selected_at = timestamp(plan['selected_at'])
    folds = plan['folds']
    if len(folds) < 2:
        raise ValueError('wfa_requires_multiple_folds')
    previous_validation_end = None
    results = []
    for fold in folds:
        train, val = window(fold['train_window']), window(fold['validation_window'])
        if train[1] > val[0] or val[1] > cutoff or (previous_validation_end and val[0] < previous_validation_end):
            raise ValueError('wfa_temporal_leakage')
        previous_validation_end = val[1]
        candidates = fold['candidates']
        if len(candidates) < 2 or len({canonical_sha(c['params']) for c in candidates}) != len(candidates):
            raise ValueError('wfa_candidate_inventory_invalid')
        scored = []
        for c in candidates:
            record = read_json(root, c['execution'])
            score = validate_execution(record, run_id, train, c['params'], identity, development=development)
            scored.append((score, canonical_sha(c['params']), c['params']))
        # Deterministic tie-break, specified rather than selected after OOS.
        winner = sorted(scored, key=lambda x: (-x[0], x[1]))[0][2]
        if fold['selected_params'] != winner:
            raise ValueError('wfa_selection_not_reproducible')
        val_result = read_json(root, fold['validation_execution'])
        val_net = validate_execution(val_result, run_id, val, winner, identity, development=development)
        results.append({'train_window': fold['train_window'], 'validation_window': fold['validation_window'], 'selected_params': winner, 'validation_net': val_net})
    if plan['final_params'] != results[-1]['selected_params']:
        raise ValueError('wfa_final_params_mismatch')
    return {'status': 'DEVELOPMENT_COMPLETE' if development else 'COMPLETE', 'folds': results, 'selected_params': plan['final_params'], 'oos_cutoff': plan['oos_cutoff'], 'selected_at': selected_at.isoformat(), 'evidence': reference, 'identity':identity}


def validate_oos(root, reference, run_id, wfa_result, *, development=False):
    if wfa_result.get('status') != ('DEVELOPMENT_COMPLETE' if development else 'COMPLETE'):
        raise ValueError('wfa_not_verified')
    receipt = read_json(root, reference)
    lock = read_json(root, receipt['lock_evidence'])
    if any((x.get('scope') == 'BOUNDED_DEVELOPMENT_FIXTURE') != development for x in (receipt, lock)):
        raise ValueError('oos_scope_invalid')
    cutoff = timestamp(wfa_result['oos_cutoff'])
    if lock['run_id'] != run_id or lock.get('identity')!=wfa_result['identity'] or timestamp(lock['cutoff']) != cutoff:
        raise ValueError('oos_lock_identity_mismatch')
    if timestamp(lock['locked_at']) >= timestamp(wfa_result['selected_at']):
        raise ValueError('oos_not_locked_before_selection')
    interval = window(lock['window'])
    if interval[0] != cutoff:
        raise ValueError('oos_boundary_mismatch')
    record = read_json(root, receipt['execution'])
    net = validate_execution(record, run_id, interval, wfa_result['selected_params'],wfa_result['identity'], development=development)
    return {'status': ('DEVELOPMENT_COMPLETE' if development else 'COMPLETE') if record['trades'] else 'INSUFFICIENT', 'n': len(record['trades']), 'net': net, 'evidence': reference, 'lock_evidence': receipt['lock_evidence'], 'chronology_authentication': 'REQUIRES_INDEPENDENT_PRESELECTION_RECEIPT'}
