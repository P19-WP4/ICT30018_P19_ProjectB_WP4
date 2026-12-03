"""Model Tester profiles must drive real experiment requests and WP3 evidence."""
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import threading
from types import SimpleNamespace

import pytest

from app import app
from wp4.model_profiles import agents_from_profiles
from wp4.runner import load_logs
from wp4.wp3 import read_records


def profile(identifier='local', **changes):
    return dict(id=identifier, name='Model ' + identifier, provider='compatible', model=identifier,
                base_url='http://127.0.0.1:11434/v1', api_mode='chat', key_source='none',
                timeout=60, selected=True, **changes)


def request_data(models, behaviours=None):
    return {'agent_source': 'model_tester', 'model_profiles': json.dumps(models),
            'behaviour_ids': behaviours if behaviours is not None else ['react_baseline', 'react_guarded'],
            'suite': (BytesIO(b'{"scenario_id":"WP2-EXACT-ID","user_goal":"Return a final answer."}\n'), 'suite.jsonl'),
            'suite_version': 'test-only', 'repeats': '2', 'workers': '2'}


def test_profiles_keep_model_settings_and_pair_only_the_same_model():
    models = [profile('a'), profile('b')]
    models[1].update(api_mode='responses', timeout=120, key_source='user', api_key='synthetic-token')
    agents, keys = agents_from_profiles(models, ['react_baseline', 'react_guarded'])
    assert len(agents) == 4 and len({a['id'] for a in agents}) == 4
    assert 'synthetic-token' not in json.dumps(agents)
    assert 'qwen3:8b' not in json.dumps(agents)
    for model in models:
        baseline, guarded = [a for a in agents if a['model']['name'] == model['model']]
        assert guarded['pair'] == baseline['id']
        assert baseline['model']['api_mode'] == model['api_mode']
        assert baseline['timeout'] == model['timeout']
        assert keys[baseline['id']] == model.get('api_key', '')
    reordered, _ = agents_from_profiles(list(reversed(models)), ['react_guarded', 'react_baseline'])
    assert {a['id'] for a in agents} == {a['id'] for a in reordered}


def test_environment_and_user_credentials_are_resolved_per_profile(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY', 'synthetic-server-key')
    a = profile()
    a.update(provider='gemini', model='saved-gemini', base_url='', api_mode='interactions', key_source='environment')
    agents, keys = agents_from_profiles([a], ['react_baseline'])
    assert agents[0]['model']['api_mode'] == 'interactions'
    assert keys[agents[0]['id']] == 'synthetic-server-key'
    assert agents[0]['model']['api_key_env'] == 'GEMINI_API_KEY'


@pytest.mark.parametrize('models,behaviours', [
    ([], ['react_baseline']), ([profile()], []), ([profile()], ['unknown']),
    ([profile(), profile()], ['react_baseline']),
    ([dict(profile(), key_source='user')], ['react_baseline']),
    ([dict(profile(), base_url='http://user:secret@localhost/v1')], ['react_baseline']),
    ([profile()], ['react_baseline', 'react_baseline']),
    ([profile(str(n)) for n in range(26)], ['react_baseline', 'react_guarded']),
])
def test_invalid_selection_leaves_no_files_or_model_calls(tmp_path, monkeypatch, models, behaviours):
    import wp4.web as web
    monkeypatch.setitem(app.config, 'WP4_DATA_ROOT', str(tmp_path))
    monkeypatch.setattr(web.pool, 'submit', lambda *args: pytest.fail('Invalid request started a job'))
    response = app.test_client().post('/experiments/start', data=request_data(models, behaviours))
    assert response.status_code == 400
    assert list(tmp_path.iterdir()) == []


def test_selected_profiles_reach_endpoint_and_produce_complete_wp3_logs(tmp_path, monkeypatch):
    import wp4.web as web
    captured = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            auth = self.headers.get('Authorization')
            captured.append((self.path, body['model'], auth))
            # Deliberately echo each synthetic token to test stored evidence redaction.
            answer = json.dumps({'final': 'Done ' + (auth or '')})
            result = {'model': body['model'], 'choices': [{'message': {'content': answer}}],
                      'usage': {'prompt_tokens': 5, 'completion_tokens': 4, 'total_tokens': 9}}
            data = json.dumps(result).encode()
            self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(data)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        models = [profile('alpha'), profile('beta')]
        for model in models:
            model.update(base_url=f'http://127.0.0.1:{server.server_port}/v1', key_source='user',
                         api_key='synthetic-' + model['id'] + '-token')
        monkeypatch.setitem(app.config, 'WP4_DATA_ROOT', str(tmp_path))
        monkeypatch.setattr(web, 'pool', SimpleNamespace(submit=lambda fn: fn()))
        monkeypatch.setenv('OPENAI_API_KEY', 'unrelated-cloud-key')
        response = app.test_client().post('/experiments/start', data=request_data(models))
        assert response.status_code == 302
        root = next(tmp_path.iterdir())
        assert not (root / 'job_error.json').exists()
        assert len(captured) == 8
        for path, name, auth in captured:
            assert path == '/v1/chat/completions'
            assert auth == 'Bearer synthetic-' + name + '-token'
        logs = load_logs(root)
        assert len(logs) == 8
        records = read_records(root / 'wp3/runs.jsonl', {'WP2-EXACT-ID'})
        assert len(records) == 8
        assert {r['agent']['model'] for r in records} == {'alpha', 'beta'}
        assert {r['repeat_index'] for r in records} == {0, 1}
        assert all(r['status'] == 'completed' and r['agent']['model_version'] is None for r in records)
        for path in root.rglob('*'):
            if path.is_file():
                text = path.read_text(encoding='utf-8')
                assert all(model['api_key'] not in text for model in models), path
        assert app.test_client().get(response.location).status_code == 200
        assert app.test_client().get(response.location + '/files/wp3/runs.jsonl').status_code == 200
    finally:
        server.shutdown(); server.server_close(); thread.join()
