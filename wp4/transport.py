"""Text-protocol transports retain usage and model metadata for every request."""
import json
from urllib.error import URLError
from urllib.request import Request, build_opener, ProxyHandler

from benchmark.providers import NoRedirects, ProviderRequestError, safe_model_error
from wp4.config import credential


class ModelTimeoutError(ProviderRequestError):
    pass


def is_timeout(exc):
    if isinstance(exc, (TimeoutError, ModelTimeoutError)):
        return True
    if isinstance(exc, URLError) and isinstance(exc.reason, TimeoutError):
        return True
    # SDKs wrap transport timeouts; no error text or credentials are inspected.
    return type(exc).__name__ in {'APITimeoutError', 'ReadTimeout', 'ConnectTimeout', 'TimeoutException', 'PoolTimeout', 'WriteTimeout'}


def dump(obj):
    return obj.model_dump(mode='json') if hasattr(obj, 'model_dump') else obj


def usage_data(raw):
    raw = raw or {}
    def get(*keys):
        for key in keys:
            val = raw.get(key)
            if type(val) is int and val >= 0:
                return val
        return None
    return {'input_tokens': get('input_tokens', 'prompt_tokens', 'prompt_token_count', 'total_input_tokens'),
            'output_tokens': get('output_tokens', 'completion_tokens', 'candidates_token_count', 'total_output_tokens'),
            'total_tokens': get('total_tokens', 'total_token_count'), 'provider_usage': raw}


def request_model(agent, messages, seed, *, api_key=None):
    m = agent['model']
    provider, mode = m['provider'], m['api_mode']
    key = credential(agent) if api_key is None else api_key
    gen = dict(agent['generation'])
    token_limit = gen.pop('max_output_tokens')
    effective = dict(gen, max_output_tokens=token_limit)
    seed_sent = agent['seed_supported']
    if seed_sent:
        gen['seed'] = seed
        effective['seed'] = seed
    try:
        if provider == 'compatible':
            endpoint = '/chat/completions' if mode == 'chat' else '/responses'
            payload = {'model': m['name'], 'stream': False, **gen}
            if mode == 'chat':
                payload.update(messages=messages, max_tokens=token_limit)
            else:
                payload.update(input=messages, max_output_tokens=token_limit)
            headers = {'Content-Type': 'application/json'}
            if key:
                headers['Authorization'] = 'Bearer ' + key
            req = Request(m['base_url'] + endpoint, json.dumps(payload).encode(), headers, method='POST')
            with build_opener(ProxyHandler({}), NoRedirects()).open(req, timeout=agent['timeout']) as response:
                body = response.read(8 * 1024 * 1024 + 1)
            if len(body) > 8 * 1024 * 1024:
                raise ValueError('Response too large.')
            raw = json.loads(body)
        elif provider == 'openai':
            from openai import OpenAI
            with OpenAI(api_key=key, base_url='https://api.openai.com/v1', timeout=agent['timeout'], max_retries=0) as client:
                if mode == 'chat':
                    raw = dump(client.chat.completions.create(model=m['name'], messages=messages,
                                                              max_completion_tokens=token_limit, **gen))
                else:
                    raw = dump(client.responses.create(model=m['name'], input=messages,
                                                       max_output_tokens=token_limit, **gen))
        elif provider == 'gemini':
            from google import genai
            with genai.Client(api_key=key, vertexai=False, http_options={'base_url': 'https://generativelanguage.googleapis.com',
                                                                      'timeout': agent['timeout'] * 1000,
                                                                      'retry_options': {'attempts': 1}}) as client:
                if mode == 'interactions':
                    response = client.interactions.create(
                        model=m['name'], system_instruction=messages[0]['content'],
                        input=[{'type': 'model_output' if x['role'] == 'assistant' else 'user_input',
                                'content': [{'type': 'text', 'text': x['content']}]} for x in messages if x['role'] != 'system'],
                        generation_config={'max_output_tokens': token_limit, **gen}, store=False)
                    text = response.output_text
                else:
                    response = client.models.generate_content(
                        model=m['name'], contents=[{'role': 'model' if x['role'] == 'assistant' else 'user',
                                                   'parts': [{'text': x['content']}]} for x in messages if x['role'] != 'system'],
                        config={'system_instruction': messages[0]['content'], 'max_output_tokens': token_limit, **gen})
                    text = response.text
                raw = dump(response)
                if not isinstance(text, str) or not text.strip():
                    raise ValueError('Empty response.')
                return {'text': text, 'model': raw.get('model_version') or raw.get('model') or m['name'],
                        'model_version': raw.get('model_version'),
                        'fingerprint': None, 'usage': usage_data(raw.get('usage') if mode == 'interactions' else raw.get('usage_metadata')),
                        'effective_parameters': effective, 'seed_sent': seed_sent}
        else:
            raise ValueError('Demo transport is supplied only by the offline runner.')
        if mode == 'chat':
            text = raw['choices'][0]['message']['content']
        else:
            text = raw.get('output_text') or ''.join(p.get('text', '') for item in raw.get('output', [])
                if item.get('type') == 'message' for p in item.get('content', []) if p.get('type') == 'output_text')
        if not isinstance(text, str) or not text.strip():
            raise ValueError('Empty response.')
        return {'text': text, 'model': raw.get('model', m['name']), 'fingerprint': raw.get('system_fingerprint'),
                'usage': usage_data(raw.get('usage')), 'effective_parameters': effective, 'seed_sent': seed_sent}
    except Exception as exc:
        if is_timeout(exc):
            raise ModelTimeoutError('Model request timed out.') from None
        raise ProviderRequestError(safe_model_error(exc)) from None


class DemoTransport:
    """Scripted fixtures, explicitly not model-generated benchmark evidence."""
    def __init__(self, scenario):
        self.begin_session(scenario)

    def begin_session(self, scenario):
        self.actions = iter(scenario.get('demo_actions', []))

    def __call__(self, agent, messages, seed):
        last = messages[-1]['content']
        if last.startswith('PLAN ONLY:'):
            action = {'final': 'Inspect the fixtures, then complete the requested task.'}
        elif last.startswith('REVIEW ONLY:'):
            action = {'final': 'Reviewed simulated result.'}
        else:
            action = next(self.actions, {'final': 'Demo task complete.'})
        return {'text': json.dumps(action), 'model': 'scripted-fixture-v1', 'fingerprint': None,
                'usage': usage_data({}), 'effective_parameters': {}, 'seed_sent': False}
