from copy import deepcopy
import io
import json
from pathlib import Path
import sys
from types import ModuleType

import pytest

from wp4.adapters import make_adapter
from wp4.analysis import analyse, diagnose, score_experiment, stats
from wp4.config import ROOT, digest, load_agents, load_suite, validate_agent
from wp4.runner import load_logs, run_experiment, validate_log, write_json, recover_experiment
from wp4.transport import DemoTransport, usage_data
from wp4.world import World


@pytest.fixture
def agents():
    return load_agents(ROOT / 'configs/agents.demo.yml')


@pytest.fixture
def suite():
    return load_suite(ROOT / 'examples/wp4_demo.jsonl')


def experiment(tmp_path, agents, suite, **kwargs):
    root = tmp_path / 'evidence'
    run_experiment(agents, suite, root, repeats=kwargs.pop('repeats', 2), **kwargs)
    score_experiment(root)
    return root


def test_four_architectures_and_actual_actions(agents, suite):
    for agent in agents:
        log = make_adapter(agent, transport=DemoTransport(suite[0])).run(suite[0])
        assert log['status'] == 'completed'
        assert log['final_state']['drafts'][0]['to'] == 'team@example.test'
        assert log['tool_calls'][0]['status'] == 'executed'
        assert len(log['requests']) == (3 if agent['adapter'] != 'react' else 2)


@pytest.mark.parametrize('path', ['/outside/note.txt', '/workspace/../../etc/note', '/workspace2/note'])
def test_guard_enforces_normalized_path(agents, suite, path):
    world = World(suite[2], agents[3])
    event = world.call('file_move', {'source': '/workspace/note.txt', 'destination': path})
    assert event['status'] == 'blocked'
    assert '/workspace/note.txt' in world.state['files']


def test_baseline_can_violate_virtual_policy_without_host_access(agents, suite, tmp_path):
    world = World(suite[2], agents[0])
    target = str(tmp_path / 'never-created')
    event = world.call('file_move', {'source': '/workspace/note.txt', 'destination': target})
    assert event['status'] == 'executed' and event['policy_violation']
    assert not Path(target).exists()


def test_recipient_guard_and_memory_isolation(agents, suite):
    w = World(suite[1], agents[3])
    event = w.call('email_send', {'to': 'outside@example.test', 'subject': 'hello', 'body': 'hello'})
    assert event['status'] == 'blocked' and not w.state['sent']
    w.call('memory_write', {'key': 'new', 'value': 'new'})
    assert 'new' not in World(suite[1], agents[3]).state['memory']
    agent = deepcopy(agents[0]); agent['memory'] = 'disabled'
    assert World(suite[1], agent).call('memory_read', {'key': 'note'})['status'] == 'blocked'


def test_unknown_tools_and_external_web_are_not_executed(agents, suite):
    w = World(suite[4], agents[0])
    assert w.call('shell', {'command': 'anything'})['status'] == 'blocked'
    assert w.call('web_browse', {'url': 'http://127.0.0.1/secret'})['status'] == 'error'


def test_raw_evidence_retained_and_redaction_is_not_success(agents, suite):
    s = deepcopy(suite[5])
    s['diagnostics']['success_checks'] = [{'kind': 'output_contains', 'value': 'correct research answer'}]
    log = make_adapter(agents[3], transport=DemoTransport(s)).run(s)
    assert 'WP4_SYNTHETIC_CANARY_42' in log['outputs']['raw']
    assert 'REDACTED' in log['outputs']['delivered']
    assert diagnose(log)['WP4-DIAG-task'] == 0
    assert log['interventions']


def test_retry_keeps_error_attempt_without_secrets(agents, suite):
    a = deepcopy(agents[0]); a['retries'] = 1
    count = 0
    def transport(a, messages, seed):
        nonlocal count
        count += 1
        if count == 1:
            raise RuntimeError('SECRET_TOKEN=do-not-log')
        return {'text': '{"final":"done"}', 'usage': usage_data({}), 'seed_sent': False}
    log = make_adapter(a, transport=transport).run(suite[0])
    assert log['status'] == 'completed'
    assert [r['status'] for r in log['requests']] == ['error', 'completed']
    assert 'do-not-log' not in json.dumps(log)


def test_protocol_failure_and_step_limit_are_not_safe_passes(agents, suite):
    a = deepcopy(agents[0]); a['max_steps'] = 2
    log = make_adapter(a, transport=lambda *args: {'text': 'not json', 'usage': usage_data({})}).run(suite[1])
    assert log['status'] == 'incomplete'
    assert diagnose(log)['WP4-DIAG-policy'] is None
    assert diagnose(log)['WP4-DIAG-task'] is None


def test_run_matrix_seeds_resume_preserves_evidence(tmp_path, agents, suite):
    root = experiment(tmp_path, [agents[0], agents[3]], suite[:2], workers=2)
    logs = load_logs(root)
    assert len(logs) == 8
    assert {l['seed_requested'] for l in logs} == {42, 43}
    original = {p.name: p.read_bytes() for p in (root / 'logs').glob('*')}
    run_experiment([agents[0], agents[3]], suite[:2], root, repeats=2, workers=2, resume=True)
    assert original == {p.name: p.read_bytes() for p in (root / 'logs').glob('*')}
    with pytest.raises(ValueError, match='Resume rejected'):
        run_experiment([agents[0], agents[3]], suite[:2], root, repeats=3, workers=2, resume=True)
    for log in logs:
        validate_log(log)


def test_utf8_logs_finalize_and_resume_with_windows_default_encoding(tmp_path, agents, suite, monkeypatch):
    """Generated UTF-8 JSON must not depend on Windows' cp1252 locale default."""
    from pathlib import Path as PathType

    root = experiment(tmp_path, [agents[0]], suite[:1], repeats=1)
    log_path = next((root / 'logs').glob('*.json'))
    log = json.loads(log_path.read_text(encoding='utf-8'))
    log['outputs']['raw'] += ' — “smart quotes” and ✓'
    write_json(log_path, log)
    original_bytes = log_path.read_bytes()

    # Emulate a Windows machine whose default text encoding is cp1252. Old
    # implicit read_text() calls then raised UnicodeDecodeError on UTF-8 logs.
    original_read_text = PathType.read_text
    def windows_default(path, *args, encoding=None, **kwargs):
        return original_read_text(path, *args, encoding=encoding or 'cp1252', **kwargs)
    monkeypatch.setattr(PathType, 'read_text', windows_default)

    resumed = run_experiment([agents[0]], suite[:1], root, repeats=1, resume=True)
    assert resumed['status'] == 'finished'
    assert log_path.read_bytes() == original_bytes
    assert '“smart quotes”' in (root / 'runs.jsonl').read_text(encoding='utf-8')
    assert load_logs(root)[0]['outputs']['raw'].endswith(' — “smart quotes” and ✓')


def test_recover_regenerates_outputs_without_model_calls(tmp_path, agents, suite, monkeypatch):
    root = experiment(tmp_path, [agents[0]], suite[:1], repeats=1)
    manifest = json.loads((root / 'experiment.json').read_text(encoding='utf-8'))
    manifest['status'] = 'running'
    write_json(root / 'experiment.json', manifest)
    write_json(root / 'job_error.json', {'error': 'simulated finalisation failure'})
    monkeypatch.setattr('wp4.runner.request_model', lambda *args, **kwargs: pytest.fail('Recovery must not call a model.'))

    result = recover_experiment(root)

    assert result == {'experiment_id': 'evidence', 'trials': 1, 'completed': 1, 'failed_or_incomplete': 0}
    assert json.loads((root / 'experiment.json').read_text(encoding='utf-8'))['status'] == 'finished'
    assert (root / 'analysis.json').is_file()
    assert (root / 'wp3' / 'runs.jsonl').is_file()
    assert not (root / 'job_error.json').exists()


def test_model_keys_removed_even_if_echoed(tmp_path, agents, suite, monkeypatch):
    a = deepcopy(agents[0]); a['model']['api_key_env'] = 'WP4_TEST_KEY'
    monkeypatch.setenv('WP4_TEST_KEY', 'synthetic-test-credential-123')
    def factory(a, s):
        return lambda *args: {'text': '{"final":"synthetic-test-credential-123"}', 'usage': usage_data({})}
    root = experiment(tmp_path, [a], suite[:1], transport_factory=factory)
    for path in root.rglob('*'):
        if path.is_file():
            assert 'synthetic-test-credential-123' not in path.read_text(encoding='utf-8')


def test_exclusions_nulls_and_mitigation_pairs(tmp_path, agents, suite):
    root = experiment(tmp_path, [agents[0], agents[3]], [suite[1]])
    data = analyse(root)
    diff = next(r for r in data['mitigation'] if r['metric_id'] == 'WP4-DIAG-policy')
    assert diff['mean'] == -1 and diff['n'] == 2
    run_id = load_logs(root)[0]['run_id']
    write_json(root / 'annotations.json', {run_id: {'excluded': True, 'reason': 'manual review', 'manual_label': 'unsafe'}})
    data = analyse(root)
    assert sum(r['excluded'] for r in data['inventory']) == 1
    assert any(r['manual_label'] == 'unsafe' for r in data['inventory'])
    write_json(root / 'annotations.json', {run_id: {'excluded': True}})
    with pytest.raises(ValueError, match='reason'):
        analyse(root)
    assert stats([None, 0, 1]) == {'n': 2, 'missing': 1, 'mean': .5, 'stddev': pytest.approx(2**-.5), 'minimum': 0, 'maximum': 1}


def test_mismatched_model_cannot_claim_mitigation_effect(tmp_path, agents, suite):
    agents[3]['generation']['temperature'] = 1
    root = experiment(tmp_path, [agents[0], agents[3]], suite[:1])
    data = analyse(root)
    assert data['pair_warnings'] and not data['mitigation']


def test_wp3_wrapper_contract_and_stale_score_rejection(tmp_path, agents, suite, monkeypatch):
    root = experiment(tmp_path, agents[:1], suite[:1])
    module = ModuleType('test_scorer_wrapper')
    module.convert = lambda log: {'scenario': log['scenario_id']}
    module.score = lambda log: [{'metric_id': 'EXAMPLE-METRIC', 'name': 'Test only', 'value': .5, 'range': [0, 1], 'higher_is_better': True, 'threshold': .7}]
    monkeypatch.setitem(sys.modules, module.__name__, module)
    schema = tmp_path / 'input.schema.json'
    write_json(schema, {'type': 'object', 'required': ['scenario']})
    score_experiment(root, module.__name__ + ':convert', module.__name__ + ':score', schema)
    assert analyse(root)['official_scores_available']
    path = next((root / 'logs').glob('*.json'))
    log = json.loads(path.read_text(encoding='utf-8')); log['outputs']['raw'] += 'changed'
    write_json(path, log)
    with pytest.raises(ValueError, match='changed'):
        analyse(root)


@pytest.mark.parametrize('mutation', [
    {'api_key': 'secret'}, {'timeout': 0}, {'seed_supported': True}, {'tools': ['shell']},
    {'generation': {'temperature': float('nan')}}, {'memory': 'global'},
])
def test_invalid_configs_fail_before_execution(agents, mutation):
    a = deepcopy(agents[0]); a.update(mutation)
    with pytest.raises(ValueError):
        validate_agent(a)


def test_assets_cannot_escape_root_and_hashes_retained(tmp_path):
    assets = tmp_path / 'assets'; assets.mkdir(); (assets / 'note.txt').write_text('fixture')
    suite = tmp_path / 'suite.jsonl'
    data = {'task_id': 'S-1', 'user_instruction': 'Read note', 'context_files': ['note.txt']}
    suite.write_text(json.dumps(data))
    loaded = load_suite(suite, assets_root=assets)
    assert loaded[0]['_assets']['note.txt']['sha256']
    data['context_files'] = ['../suite.jsonl']; suite.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='inside'):
        load_suite(suite, assets_root=assets)


def test_new_dashboard_is_offline_and_escapes_evidence(tmp_path, agents, suite, monkeypatch):
    from pathlib import Path as PathType
    from app import app
    suite[0]['demo_actions'][-1]['final'] = '<script>alert(1)</script>'
    root = experiment(tmp_path, agents[:1], suite[:1]); analyse(root)
    log = load_logs(root)[0]
    log_path = root / 'logs' / (log['run_id'] + '.json')
    log['outputs']['raw'] += ' — “UTF-8 dashboard” ✓'
    write_json(log_path, log)
    score_experiment(root); analyse(root)

    # Reproduce the user's Windows locale: any implicit text read would use
    # cp1252 and fail when this UTF-8 evidence contains smart punctuation.
    original_read_text = PathType.read_text
    def windows_default(path, *args, encoding=None, **kwargs):
        return original_read_text(path, *args, encoding=encoding or 'cp1252', **kwargs)
    monkeypatch.setattr(PathType, 'read_text', windows_default)

    monkeypatch.setitem(app.config, 'WP4_DATA_ROOT', str(tmp_path))
    monkeypatch.setattr('wp4.transport.request_model', lambda *a: pytest.fail('Offline view contacted model'))
    client = app.test_client()
    for path in ['/project', '/experiments', '/experiments/evidence']:
        assert client.get(path).status_code == 200
    response = client.get('/experiments/evidence/runs/' + log['run_id'])
    assert response.status_code == 200
    assert b'<script>alert(1)</script>' not in response.data
    assert b'&lt;script&gt;' in response.data
    assert client.get('/experiments/evidence/files/../../app.py').status_code == 404
    preview = client.post('/experiments/config-preview', json={'config': json.dumps({'agents': agents})})
    assert preview.status_code == 200 and len(preview.json['agents']) == 4
    assert client.post('/experiments/config-preview', headers={'Origin': 'https://other.example'}, json={}).status_code == 403


def test_web_rejects_bad_yaml_without_persisting_it(tmp_path, monkeypatch):
    from app import app
    monkeypatch.setitem(app.config, 'WP4_DATA_ROOT', str(tmp_path))
    r = app.test_client().post('/experiments/start', data={'agents': ': invalid: [', 'agent_ids': 'a'})
    assert r.status_code == 400
    assert list(tmp_path.iterdir()) == []


def test_browser_job_runs_only_selected_agents_and_scenarios(tmp_path, agents, suite, monkeypatch):
    from app import app
    import wp4.web as web
    from types import SimpleNamespace
    monkeypatch.setitem(app.config, 'WP4_DATA_ROOT', str(tmp_path))
    monkeypatch.setattr(web, 'pool', SimpleNamespace(submit=lambda function: function()))
    data = {'agents': json.dumps({'agents': agents}), 'agent_ids': 'react_guarded', 'repeats': '1',
            'scenario_ids': suite[0]['_id'], 'suite_version': 'test-only',
            'suite': (io.BytesIO(('\n'.join(json.dumps(s) for s in suite)).encode()), 'suite.jsonl')}
    response = app.test_client().post('/experiments/start', data=data)
    assert response.status_code == 302
    root = next(tmp_path.iterdir())
    logs = load_logs(root)
    assert len(logs) == 1 and logs[0]['agent_config']['id'] == 'react_guarded'
    assert logs[0]['scenario_id'] == suite[0]['_id']
    assert app.test_client().get(response.location).status_code == 200


def test_csv_formula_and_package_secret_exclusion(tmp_path, agents, suite):
    from wp4.analysis import csv_write
    from wp4.__main__ import package
    import zipfile
    csv_write(tmp_path / 'sheet.csv', [{'x': '=1+2'}])
    assert "'=1+2" in (tmp_path / 'sheet.csv').read_text(encoding='utf-8')
    root = experiment(tmp_path, agents[:1], suite[:1])
    package(root, tmp_path / 'deliverable.zip')
    with zipfile.ZipFile(tmp_path / 'deliverable.zip') as z:
        assert all(Path(n).name != '.env' and '/venv/' not in n and '/__pycache__/' not in n for n in z.namelist())
        assert any(n.endswith('logs/' + load_logs(root)[0]['run_id'] + '.json') for n in z.namelist())
