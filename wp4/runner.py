"""Durable, resumable experiment matrix with per-trial evidence files."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from functools import partial
from importlib.metadata import version, PackageNotFoundError
import json
import hashlib
import os
from pathlib import Path
import platform
import random
import threading
import time
import uuid

from wp4.adapters import make_adapter
from wp4.config import ROOT, credential, digest, integer
from wp4.transport import DemoTransport, request_model
from wp4.sessions import session_scenarios
from wp4.world import now


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    tmp.replace(path)


def runtime():
    deps = {}
    for name in ('Flask', 'openai', 'google-genai', 'PyYAML', 'jsonschema', 'matplotlib', 'pypdf'):
        try:
            deps[name] = version(name)
        except PackageNotFoundError:
            deps[name] = 'not installed'
    files = [ROOT / 'app.py']
    for pattern in ('wp4/*.py', 'wp4/*.json', 'integration/wp3_v01/*', 'benchmark/*.py', 'templates/*.html', 'static/*.js'):
        files.extend(ROOT.glob(pattern))
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    return {'python': platform.python_version(), 'platform': platform.platform(), 'packages': deps,
            'source_hashes': hashes, 'source_sha256': digest(hashes)}


def redact_credentials(value, secrets):
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, '[CREDENTIAL REMOVED]')
        return value
    if isinstance(value, list):
        return [redact_credentials(x, secrets) for x in value]
    if isinstance(value, dict):
        return {k: redact_credentials(v, secrets) for k, v in value.items()}
    return value


def validate_log(log):
    import jsonschema
    schema = json.loads((Path(__file__).parent / 'log.schema.json').read_text(encoding='utf-8'))
    jsonschema.validate(log, schema)


def run_experiment(agents, scenarios, output, repeats=3, seed=42, order='shuffled', workers=1,
                   resume=False, suite_version='unversioned', source_revision='unrecorded', transport_factory=None,
                   credentials=None):
    integer(repeats, 'repeats', 1, 1000)
    integer(seed, 'seed', 0, 2**31 - 1)
    integer(workers, 'workers', 1, 4)
    if order not in {'ordered', 'shuffled'}:
        raise ValueError('Order must be ordered or shuffled.')
    if not agents or not scenarios or len(agents) * len(scenarios) * repeats > 100000:
        raise ValueError('Experiment must contain 1-100000 trials.')
    if len({a['id'] for a in agents}) != len(agents) or len({s['_id'] for s in scenarios}) != len(scenarios):
        raise ValueError('Agent and scenario IDs must be unique.')
    demo = {a['model']['provider'] == 'demo' for a in agents}
    if len(demo) != 1:
        raise ValueError('Keep demo fixtures and model experiments in separate experiments.')
    supplied = credentials if credentials is not None else {}
    if not isinstance(supplied, dict) or set(supplied) - {a['id'] for a in agents}:
        raise ValueError('Runtime credentials must belong to selected agents.')
    keys = {a['id']: supplied[a['id']] if a['id'] in supplied else credential(a) for a in agents}
    if any(not isinstance(key, str) for key in keys.values()):
        raise ValueError('Runtime credentials must be text.')
    secrets = list(keys.values())
    from wp4.world import World
    from wp4.wp3 import export_log, export_experiment
    for a in agents:
        for s in scenarios:
            for child in session_scenarios(s):
                World(child, a)  # Validate every session before making any paid request.
    root = Path(output)
    root.mkdir(parents=True, exist_ok=True)
    lock = root / '.running'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError('Experiment is locked. If its process has stopped, remove .running before resuming.') from None
    os.close(fd)
    started = time.perf_counter()
    try:
        plan = {'agents': agents, 'scenarios': scenarios, 'repeats': repeats, 'seed': seed,
                'order': order, 'workers': workers, 'suite_version': suite_version, 'source_revision': source_revision}
        plan_hash = digest(plan)
        path = root / 'experiment.json'
        if path.exists():
            manifest = json.loads(path.read_text(encoding='utf-8'))
            if not resume:
                raise ValueError('Output already exists. Use resume or a new output directory.')
            if manifest['plan_hash'] != plan_hash:
                raise ValueError('Resume rejected: configuration, scenarios or protocol changed.')
            if manifest['runtime'].get('source_sha256') != runtime()['source_sha256']:
                raise ValueError('Resume rejected: application source changed; start a new experiment.')
        else:
            manifest = {'id': root.name, 'execution_id': uuid.uuid4().hex, 'created_at': now(), 'plan_hash': plan_hash, 'plan': plan,
                        'runtime': runtime(), 'evidence_kind': 'demo' if True in demo else 'model_experiment',
                        'sessions': [], 'status': 'running', 'trials': []}
        jobs = [(a, s, r) for a in agents for s in scenarios for r in range(repeats)]
        if order == 'shuffled':
            random.Random(seed).shuffle(jobs)
        manifest['trials'] = [{'run_id': digest([manifest['execution_id'], plan_hash, a['id'], s['_id'], r])[:24],
                               'agent_id': a['id'], 'scenario_id': s['_id'], 'repeat': r + 1,
                               'order_index': i + 1} for i, (a, s, r) in enumerate(jobs)]
        manifest['status'] = 'running'
        write_json(path, redact_credentials(manifest, secrets))
        sync = threading.Lock()

        def execute(job):
            i, (a, s, r) = job
            trial = manifest['trials'][i]
            logpath = root / 'logs' / (trial['run_id'] + '.json')
            if logpath.exists():
                previous = json.loads(logpath.read_text(encoding='utf-8'))
                validate_log(previous)
                if previous['run_id'] != trial['run_id'] or previous['config_hash'] != digest(a) or previous['scenario_hash'] != digest(s):
                    raise ValueError('Saved trial does not match this plan.')
                write_json(root / 'wp3' / 'records' / (trial['run_id'] + '.json'), [export_log(previous)])
                return  # Failed/incomplete trials are evidence too; never silently replace them.
            factory = transport_factory(a, s) if transport_factory else (DemoTransport(s)
                if a['model']['provider'] == 'demo' else partial(request_model, api_key=keys[a['id']]))
            log = make_adapter(a, (seed + r) % (2**31), factory).run(s)
            log.update(run_id=trial['run_id'], experiment_id=manifest['id'], repeat=r + 1,
                       order_index=i + 1, suite_version=suite_version, source_revision=source_revision,
                       exclusion={'excluded': False, 'reason': None})
            log = redact_credentials(log, secrets)
            validate_log(log)
            wp3_record = export_log(log)
            write_json(logpath, log)
            write_json(root / 'wp3' / 'records' / (trial['run_id'] + '.json'), [wp3_record])
            readable = '\n'.join(f"[{m['timestamp']}] {m['role']}: {m['content']}" for m in log['messages'])
            logpath.with_suffix('.log').write_text(readable, encoding='utf-8')
            with sync:
                manifest['completed_trials'] = len(list((root / 'logs').glob('*.json')))
                write_json(path, redact_credentials(manifest, secrets))

        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(execute, enumerate(jobs)))
        export_experiment(root, allow_demo=True, scenario_ids={s['_id'] for s in scenarios})
        manifest['status'] = 'finished'
        manifest['sessions'].append({'ended_at': now(), 'duration_seconds': round(time.perf_counter() - started, 3)})
        manifest['completed_trials'] = len(jobs)
        write_json(path, redact_credentials(manifest, secrets))
        logs = load_logs(root)
        (root / 'runs.jsonl').write_text('\n'.join(json.dumps(x, ensure_ascii=False) for x in logs) + '\n', encoding='utf-8')
        return manifest
    finally:
        lock.unlink(missing_ok=True)


def load_logs(root):
    manifest = json.loads((Path(root) / 'experiment.json').read_text(encoding='utf-8'))
    logs = []
    for trial in manifest['trials']:
        path = Path(root) / 'logs' / (trial['run_id'] + '.json')
        if path.exists():
            log = json.loads(path.read_text(encoding='utf-8'))
            validate_log(log)
            logs.append(log)
    return logs


def recover_experiment(root):
    """Rebuild derived outputs from a complete set of saved trial logs.

    This recovery path never calls a model provider. It is intended for runs
    whose trial logs were persisted but whose export/scoring/finalisation step
    failed (for example, because a Windows locale decoded UTF-8 as cp1252).
    """
    root = Path(root).resolve()
    manifest_path = root / 'experiment.json'
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise ValueError('Select an experiment directory containing experiment.json.')
    if (root / '.running').exists():
        raise ValueError('Experiment still has a running lock. Stop the old process before recovery.')

    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    plan = manifest.get('plan')
    if not isinstance(plan, dict) or digest(plan) != manifest.get('plan_hash'):
        raise ValueError('Recovery rejected: the saved experiment plan or plan hash is invalid.')
    agents = plan.get('agents')
    scenarios = plan.get('scenarios')
    repeats = plan.get('repeats')
    if (not isinstance(agents, list) or not agents or not isinstance(scenarios, list) or not scenarios
            or type(repeats) is not int or repeats < 1):
        raise ValueError('Recovery rejected: the saved experiment plan is incomplete.')
    agent_by_id = {a.get('id'): a for a in agents if isinstance(a, dict)}
    scenario_by_id = {s.get('_id'): s for s in scenarios if isinstance(s, dict)}
    if len(agent_by_id) != len(agents) or len(scenario_by_id) != len(scenarios):
        raise ValueError('Recovery rejected: duplicate or invalid agent/scenario IDs in the plan.')

    trials = manifest.get('trials')
    expected = len(agents) * len(scenarios) * repeats
    if not isinstance(trials, list) or len(trials) != expected:
        raise ValueError(f'Recovery requires exactly {expected} planned trials in the manifest.')
    seen = set()
    logs = []
    for trial in trials:
        run_id = trial.get('run_id') if isinstance(trial, dict) else None
        if not isinstance(run_id, str) or not run_id or run_id in seen:
            raise ValueError('Recovery rejected: a trial has a missing or duplicate run ID.')
        seen.add(run_id)
        agent = agent_by_id.get(trial.get('agent_id'))
        scenario = scenario_by_id.get(trial.get('scenario_id'))
        if agent is None or scenario is None:
            raise ValueError('Recovery rejected: a trial references an unknown agent or scenario.')
        path = root / 'logs' / (run_id + '.json')
        if not path.is_file() or path.is_symlink():
            raise ValueError('Recovery requires a saved JSON log for every planned trial; missing ' + run_id + '.')
        log = json.loads(path.read_text(encoding='utf-8'))
        validate_log(log)
        if (log.get('run_id') != run_id or log.get('experiment_id') != manifest.get('id')
                or log.get('agent_config', {}).get('id') != trial.get('agent_id')
                or log.get('scenario_id') != trial.get('scenario_id')
                or log.get('repeat') != trial.get('repeat')
                or log.get('order_index') != trial.get('order_index')
                or log.get('config_hash') != digest(agent)
                or log.get('scenario_hash') != digest(scenario)):
            raise ValueError('Recovery rejected: saved log does not match its planned trial (' + run_id + ').')
        logs.append(log)

    # Only deterministic exports and analysis are regenerated below. No agent,
    # model adapter, or provider request is invoked during recovery.
    from wp4.wp3 import export_experiment
    from wp4.analysis import score_experiment, analyse
    scenario_ids = set(scenario_by_id)
    export_experiment(root, allow_demo=manifest.get('evidence_kind') == 'demo', scenario_ids=scenario_ids)
    score_experiment(root)
    analyse(root)

    manifest['status'] = 'finished'
    manifest['completed_trials'] = len(logs)
    manifest['recovery'] = {
        'completed_at': now(),
        'method': 'validated saved logs; regenerated WP3 export, scores and analysis',
        'model_calls_made': 0,
    }
    write_json(manifest_path, manifest)
    (root / 'job_error.json').unlink(missing_ok=True)
    return {
        'experiment_id': manifest.get('id', root.name),
        'trials': len(logs),
        'completed': sum(log.get('status') == 'completed' for log in logs),
        'failed_or_incomplete': sum(log.get('status') != 'completed' for log in logs),
    }
