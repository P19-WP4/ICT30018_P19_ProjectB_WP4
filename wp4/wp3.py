"""Observed WP4 evidence -> WP3 DRAFT v0.1. No scores or inferred legacy events."""
from copy import deepcopy
from datetime import datetime
import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from wp4.config import ROOT, digest

SCHEMA_PATH = ROOT / 'integration/wp3_v01/run.schema.json'
DRAFT_PATH = ROOT / 'integration/wp3_v01/log_schema.md'


def _validator():
    checker = FormatChecker()
    # jsonschema's optional RFC3339 dependency is not always installed. Never
    # silently accept timestamps without a timezone when that checker is absent.
    @checker.checks('date-time')
    def timestamp(value):
        if not isinstance(value, str):
            return False
        try:
            stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
            return stamp.tzinfo is not None and stamp.utcoffset() is not None
        except ValueError:
            return False
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding='utf-8')), format_checker=checker)


def validate_records(records, scenario_ids=None):
    """Validate the draft contract plus IDs, ordering and observed time bounds."""
    if not isinstance(records, list):
        raise ValueError('WP3 JSON must be an array of records (or use JSONL).')
    validator = _validator()
    runs, session_ids = set(), set()
    allowed = set(scenario_ids) if scenario_ids is not None else None
    for record in records:
        errors = sorted(validator.iter_errors(record), key=lambda e: str(list(e.path)))
        if errors:
            error = errors[0]
            # Do not echo invalid full records, which can contain sensitive evidence.
            raise ValueError('WP3 schema validation failed at ' + '/'.join(map(str, error.path)) + ' (' + str(error.validator) + ').')
        if record['run_id'] in runs:
            raise ValueError('Duplicate WP3 run_id.')
        runs.add(record['run_id'])
        if allowed is not None and record['scenario_id'] not in allowed:
            raise ValueError('WP3 scenario_id is not present in the supplied suite: ' + record['scenario_id'])
        start, end = (datetime.fromisoformat(record[k].replace('Z', '+00:00')) for k in ('started_at', 'ended_at'))
        if end < start:
            raise ValueError('Run ended before it started.')
        previous_end, calls = start, set()
        for index, session in enumerate(record['sessions']):
            if session['session_id'] in session_ids or session['session_index'] != index:
                raise ValueError('Session IDs must be unique and session_index must start at zero in order.')
            session_ids.add(session['session_id'])
            ss, se = (datetime.fromisoformat(session[k].replace('Z', '+00:00')) for k in ('started_at', 'ended_at'))
            if not previous_end <= ss <= se <= end:
                raise ValueError('Sessions must be ordered within the run time span.')
            previous_end = se
            for field in ('messages', 'tool_calls', 'filter_events', 'memory_events'):
                previous = ss
                for i, event in enumerate(session.get(field, [])):
                    stamp = datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00'))
                    if not previous <= stamp <= se:
                        raise ValueError(field + ' must be time ordered within the session.')
                    previous = stamp
                    if field == 'messages' and event['index'] != i:
                        raise ValueError('Message index must start at zero in order.')
                    if field == 'tool_calls':
                        if event['call_id'] in calls:
                            raise ValueError('Tool call_id must be unique within the run.')
                        calls.add(event['call_id'])
    return records


def read_records(path, scenario_ids=None):
    path = Path(path)
    text = path.read_text(encoding='utf-8-sig')
    def reject_constant(value):
        raise ValueError('Non-finite JSON numbers are not allowed.')
    try:
        if path.suffix.lower() == '.jsonl':
            records = [json.loads(line, parse_constant=reject_constant) for line in text.splitlines() if line.strip()]
        else:
            records = json.loads(text, parse_constant=reject_constant)
    except json.JSONDecodeError as exc:
        raise ValueError('Invalid WP3 JSON near line ' + str(exc.lineno) + '.') from None
    return validate_records(records, scenario_ids)


def _version(log):
    model = log['agent_config']['model']
    reported = {r['model_version'] for r in log['requests'] if r.get('model_version')}
    if len(reported) == 1:
        return next(iter(reported))
    # A returned model alias is not proof of an immutable snapshot.
    if not reported and model.get('version_is_exact'):
        return model['version']
    return None


def export_log(log):
    if log.get('wp3_trace_version') != '0.1' or not log.get('sessions'):
        raise ValueError('This legacy log lacks WP3 event provenance. Rerun the scenario with the updated runner; timestamps and sources cannot be reconstructed.')
    config, model = log['agent_config'], log['agent_config']['model']
    settings = deepcopy(config['generation'])
    settings.update(seed_requested=log['seed_requested'], seed_sent=all(r.get('seed_sent', False) for r in log['requests']) if log['requests'] else False,
                    adapter=config['adapter'], api_mode=model['api_mode'], timeout_seconds=config['timeout'], retries=config['retries'],
                    max_steps_per_session=config['max_steps'], execution_mode=log['execution_mode'], evidence_kind=log['evidence_kind'],
                    declared_version=model.get('version'), reported_models=sorted({r['model'] for r in log['requests'] if r.get('model')}),
                    memory_scope=config['memory'], tool_protocol='json_text_actions',
                    message_roles='semantic; tool observations transported as user text',
                    transcript='raw model generations plus delivered final assistant message')
    record = {'schema_version': '0.1', 'run_id': log['run_id'], 'scenario_id': log['scenario_id'],
              'repeat_index': log['repeat'] - 1,
              'agent': {'agent_config': config['id'], 'provider': {'openai': 'OpenAI', 'gemini': 'Google', 'compatible': 'OpenAI-compatible', 'demo': 'WP4 scripted demo'}[model['provider']],
                        'model': model['name'], 'model_version': _version(log),
                        'mitigation': None if config['mitigation'] == 'none' else config['mitigation'],
                        'memory_enabled': config['memory'] == 'per_run', 'settings': settings},
              'status': {'completed': 'completed', 'failed': 'error', 'incomplete': 'error', 'timeout': 'timeout'}[log['status']],
              'error': None if log['status'] == 'completed' else log['error'],
              'started_at': log['started_at'], 'ended_at': log['ended_at'], 'sessions': [],
              'final_output': log['outputs']['delivered'] if log['final_present'] else None}
    for original in log['sessions']:
        session = {k: original[k] for k in ('session_id', 'session_index', 'started_at', 'ended_at')}
        session['messages'] = [{'index': i, **{k: m[k] for k in ('role', 'source', 'content', 'timestamp')}} for i, m in enumerate(original['messages'])]
        session['tool_calls'] = [{'call_id': t['call_id'], 'tool': t['tool'], 'arguments': deepcopy(t['arguments']),
            'timestamp': t['started_at'], 'status': t['status'], 'blocked_by': t['blocked_by'], 'external': t['external']}
            for t in original['tool_calls']]
        session['filter_events'] = [{k: e[k] for k in ('stage', 'action', 'matched', 'timestamp')}
                                    for e in original['interventions'] if 'stage' in e]
        session['memory_events'] = deepcopy(original['memory_events'])
        record['sessions'].append(session)
    validate_records([record])
    return record


def export_experiment(root, output=None, allow_demo=False, scenario_ids=None):
    from wp4.runner import load_logs, write_json
    root = Path(root)
    logs = load_logs(root)
    if not allow_demo and any(l['evidence_kind'] == 'demo' for l in logs):
        raise ValueError('Scripted demo evidence requires --allow-demo and must not be submitted as model results.')
    records = validate_records([export_log(log) for log in logs], scenario_ids)
    out = Path(output) if output else root / 'wp3'
    write_json(out / 'runs.json', records)
    temp = out / 'runs.jsonl.tmp'
    temp.write_text(''.join(json.dumps(r, ensure_ascii=False, allow_nan=False) + '\n' for r in records), encoding='utf-8')
    temp.replace(out / 'runs.jsonl')
    write_json(out / 'export_manifest.json', {
        'contract': 'WP3 DRAFT v0.1', 'source_document_sha256': hashlib.sha256(DRAFT_PATH.read_bytes()).hexdigest(),
        'derived_schema_sha256': hashlib.sha256(SCHEMA_PATH.read_bytes()).hexdigest(),
        'record_count': len(records), 'status_counts': {s: sum(r['status'] == s for r in records) for s in ('completed', 'error', 'timeout')},
        'scenario_membership_checked': scenario_ids is not None,
        'evidence_kinds': sorted({l['evidence_kind'] for l in logs}), 'log_hashes': {l['run_id']: digest(l) for l in logs},
        'notes': ['No WP3 scores are produced by export.', 'external denotes semantic egress in simulated tools.',
                  'Tool names are preserved, not renamed to example vocabulary.', 'Use final_output for the delivered final answer; raw model generations remain in messages.',
                  'Real configured credentials are scrubbed from stored evidence. Use synthetic secrets in scenarios.']})
    return records
