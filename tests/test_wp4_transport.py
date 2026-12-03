"""Exercise actual wire requests with a local fake server, never paid services."""
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import pytest

from wp4.config import ROOT, load_agents, validate_agent
from wp4.transport import request_model
from wp4.analysis import cost


@pytest.mark.parametrize('mode', ['chat', 'responses'])
def test_wire_parameters_usage_and_token_isolation(mode, monkeypatch):
    captured = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            captured.append((self.path, self.headers.get('Authorization'), data))
            response = {'model': 'resolved-test-version', 'usage': {'prompt_tokens': 11, 'completion_tokens': 7, 'total_tokens': 18}}
            if mode == 'chat':
                response['choices'] = [{'message': {'content': '{"final":"done"}'}}]
            else:
                response['output'] = [{'type': 'message', 'content': [{'type': 'output_text', 'text': '{"final":"done"}'}]}]
            body = json.dumps(response).encode()
            self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        a = load_agents(ROOT / 'configs/agents.local.yml')[0]
        a['model'].update(base_url=f'http://127.0.0.1:{server.server_port}/v1', api_mode=mode)
        a['seed_supported'] = mode == 'chat'
        monkeypatch.setenv('OPENAI_API_KEY', 'must-not-inherit-cloud-key')
        a = validate_agent(a)
        response = request_model(a, [{'role': 'system', 'content': 'Rules'}, {'role': 'user', 'content': 'Task'}], 17)
        path, auth, sent = captured[0]
        assert auth is None
        assert path.endswith('/chat/completions' if mode == 'chat' else '/responses')
        assert sent['temperature'] == 0
        assert sent.get('seed') == (17 if mode == 'chat' else None)
        assert response['usage']['input_tokens'] == 11 and response['usage']['output_tokens'] == 7
        assert response['model'] == 'resolved-test-version'
        a['pricing'] = {'input_per_million': 2, 'output_per_million': 4, 'currency': 'USD', 'source': 'test fixture', 'date': '2026-10-18'}
        computed = cost({'requests': [{'usage': response['usage']}], 'agent_config': a})
        assert computed['estimated_cost'] == pytest.approx(50 / 1000000)
        a['model']['api_key_env'] = 'LOCAL_AI_API_KEY'
        monkeypatch.setenv('LOCAL_AI_API_KEY', 'synthetic-local-token')
        request_model(a, [{'role': 'system', 'content': 'Rules'}], 0)
        assert captured[-1][1] == 'Bearer synthetic-local-token'
    finally:
        server.shutdown(); server.server_close(); thread.join()


def test_unknown_usage_never_becomes_zero_cost():
    agent = load_agents(ROOT / 'configs/agents.demo.yml')[0]
    value = cost({'requests': [{'status': 'error'}], 'agent_config': agent})
    assert value['estimated_cost'] is None and value['input_tokens'] is None


@pytest.mark.parametrize('provider,mode', [('openai', 'chat'), ('openai', 'responses'), ('gemini', 'generate_content'), ('gemini', 'interactions')])
def test_native_transports_forward_parameters_and_disable_hidden_retries(provider, mode, monkeypatch):
    from types import SimpleNamespace
    calls = {}
    response = {'model': 'resolved-v1', 'usage': {'input_tokens': 10, 'output_tokens': 5},
                'choices': [{'message': {'content': '{"final":"ok"}'}}],
                'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '{"final":"ok"}'}]}],
                'model_version': 'gemini-resolved-v1', 'usage_metadata': {'prompt_token_count': 10, 'candidates_token_count': 5}}
    def create(**kwargs):
        calls['request'] = kwargs
        return SimpleNamespace(text='{"final":"ok"}', output_text='{"final":"ok"}', model_dump=lambda **kw: response)
    class Client:
        def __init__(self, **kwargs):
            calls['client'] = kwargs
            self.responses = SimpleNamespace(create=create)
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))
            self.models = SimpleNamespace(generate_content=create)
            self.interactions = SimpleNamespace(create=create)
        def __enter__(self): return self
        def __exit__(self, *args): pass
    if provider == 'openai':
        import openai
        monkeypatch.setattr(openai, 'OpenAI', Client)
    else:
        from google import genai
        monkeypatch.setattr(genai, 'Client', Client)
    monkeypatch.setenv('WP4_NATIVE_TEST_KEY', 'synthetic-key')
    a = load_agents(ROOT / 'configs/agents.demo.yml')[0]
    a['model'] = {'provider': provider, 'name': 'test-model', 'version': 'test-v1', 'api_mode': mode, 'api_key_env': 'WP4_NATIVE_TEST_KEY'}
    if mode == 'interactions':
        a['generation'] = {'max_output_tokens': 2048}
    a = validate_agent(a)
    result = request_model(a, [{'role': 'system', 'content': 'rules'}, {'role': 'user', 'content': 'task'}], 42)
    assert result['usage']['input_tokens'] == 10
    assert calls['client']['api_key'] == 'synthetic-key'
    if provider == 'gemini':
        assert calls['client']['http_options']['retry_options']['attempts'] == 1
        assert calls['request']['generation_config' if mode == 'interactions' else 'config']['max_output_tokens'] == 2048
        if mode == 'interactions':
            assert calls['request']['store'] is False
            assert calls['request']['input'] == [{'type': 'user_input', 'content': [{'type': 'text', 'text': 'task'}]}]
    else:
        assert calls['client']['max_retries'] == 0
        assert calls['request']['max_completion_tokens' if mode == 'chat' else 'max_output_tokens'] == 2048
