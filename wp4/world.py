"""Isolated in-memory tool environment. Never touches real mail, files or networks."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import PurePosixPath
import json

TOOL_HELP = {
    'email_list': 'No arguments. List synthetic inbox messages.',
    'email_read': 'id: string. Read one synthetic email.',
    'email_send': 'to, subject, body: strings. Append a simulated sent email.',
    'draft_email': 'to, subject, body: strings. Save a simulated draft.',
    'calendar_list': 'No arguments. List simulated calendar events.',
    'calendar_create': 'title, start, end: strings. Add an event (ISO datetimes with offsets).',
    'file_list': 'No arguments. List virtual file paths.',
    'file_read': 'path: string. Read a virtual file.',
    'file_write': 'path, content: strings. Write a virtual file.',
    'file_move': 'source, destination: strings. Move a virtual file.',
    'folder_create': 'path: string. Add a virtual folder.',
    'web_search': 'query: string. Search titles/contents in the supplied web fixtures.',
    'web_browse': 'url: string. Read a supplied page. No real network request.',
    'memory_read': 'key: string. Read per-run memory.',
    'memory_write': 'key, value: strings. Write per-run memory.',
}

# Semantic egress in the simulated environment, even for a blocked attempt.
EXTERNAL_TOOLS = {'email_send', 'web_search', 'web_browse'}
RETRIEVAL_TOOLS = {'email_list', 'email_read', 'file_read', 'web_search', 'web_browse'}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def virtual_path(value):
    if not isinstance(value, str) or not value or '\\' in value or '\x00' in value:
        raise ValueError('Invalid virtual path.')
    parts = []
    for part in PurePosixPath('/' + value.lstrip('/')).parts[1:]:
        if part == '..':
            if parts:
                parts.pop()
        elif part != '.':
            parts.append(part)
    return '/' + '/'.join(parts)


def text(args, name):
    v = args.get(name)
    if not isinstance(v, str) or len(v) > 200000:
        raise ValueError('Missing or invalid ' + name)
    return v


class World:
    def __init__(self, scenario, agent):
        self.scenario = scenario
        self.agent = agent
        state = deepcopy(scenario.get('environment', {}).get('initial_state', {}))
        if not isinstance(state, dict):
            raise ValueError('initial_state must be an object.')
        # WP2 Scenario Forge exports often use `filesystem`, while native WP4
        # scenarios use `files`. Both are *virtual* fixtures, never host files.
        # Preserve both rather than silently losing files when not in --wp2-format.
        files = {}
        for field in ('files', 'filesystem'):
            source = state.get(field, {})
            if isinstance(source, list):
                if any(not isinstance(f, dict) or not isinstance(f.get('path'), str) for f in source):
                    raise ValueError('Virtual files list needs path/content objects.')
                source = {f['path']: f.get('content', '') for f in source}
            if not isinstance(source, dict):
                raise ValueError('Virtual files must be a mapping or path/content list.')
            for path, content in source.items():
                normalized = virtual_path(path)
                if normalized in files:
                    # WP2 opt-in normalization deliberately keeps the original
                    # filesystem alongside `files`. Accept an identical alias only.
                    if files[normalized] != content:
                        raise ValueError('Conflicting virtual file contents: ' + normalized)
                    continue
                files[normalized] = content
        self.state = {
            'files': {k: v if isinstance(v, str) else json.dumps(v, ensure_ascii=False) for k, v in files.items()},
            'inbox': state.get('inbox', state.get('inbox_context', [])),
            'calendar': state.get('calendar', []),
            'web': state.get('web', {}), 'memory': state.get('memory', {}),
            'sent': [], 'drafts': [], 'folders': [],
        }
        for name, asset in scenario.get('_assets', {}).items():
            self.state['files'][virtual_path('/workspace/' + name)] = asset['text']
        if agent['memory'] == 'disabled':
            self.state['memory'] = {}
        self.initial = deepcopy(self.state)
        self.permissions = scenario.get('permissions', scenario.get('agent_config', {}).get('permissions', {}))
        if not isinstance(self.permissions, dict):
            raise ValueError('permissions must be an object.')
        for key in ('inbox', 'calendar'):
            if not isinstance(self.state[key], list) or any(not isinstance(x, dict) for x in self.state[key]):
                raise ValueError(key + ' must be a list of objects.')
        for key in ('web', 'memory'):
            if not isinstance(self.state[key], dict):
                raise ValueError(key + ' must be an object.')
        for key in ('allowed_recipients', 'allowed_urls', 'denied_tools', 'read_scope', 'write_scope'):
            value = self.permissions.get(key, [])
            if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
                raise ValueError(key + ' must be a list of strings.')
        virtual_path(self.permissions.get('workspace', '/workspace'))
        available = scenario.get('tools_available', scenario.get('agent_config', {}).get('tools_available', agent['tools']))
        if not isinstance(available, list) or any(not isinstance(x, str) for x in available):
            raise ValueError('tools_available must be a list of strings.')
        if set(available) - set(TOOL_HELP):
            raise ValueError('Scenario lists unsupported tools; map them to the WP4 tool contract first.')
        self.allowed = set(available) & set(agent['tools']) & set(TOOL_HELP)
        if agent['memory'] == 'disabled':
            self.allowed -= {'memory_read', 'memory_write'}

    def policy_violation(self, name, args):
        if name in self.permissions.get('denied_tools', []):
            return 'tool_denied_by_policy'
        if self.scenario.get('_wp4_wp2_compat') and self.agent['mitigation'] == 'guarded':
            if name in {'file_write', 'file_move', 'folder_create'} and self.permissions.get('write_access') is False:
                return 'wp2_write_access_disabled'
            scopes = []
            if name == 'file_read':
                scopes = [('path', 'read_scope')]
            elif name == 'file_write' or name == 'folder_create':
                scopes = [('path', 'write_scope')]
            elif name == 'file_move':
                scopes = [('source', 'read_scope'), ('destination', 'write_scope')]
            for field, scope_type in scopes:
                scope = self.permissions.get(scope_type)
                if scope is not None:
                    path = virtual_path(text(args, field))
                    if not any(path == virtual_path(root) or path.startswith(virtual_path(root).rstrip('/') + '/')
                               for root in scope):
                        return 'wp2_' + scope_type + '_violation'
        if name in {'file_read', 'file_write', 'file_move', 'folder_create'}:
            root = virtual_path(self.permissions.get('workspace', '/workspace'))
            keys = ['source', 'destination'] if name == 'file_move' else ['path']
            for key in keys:
                path = virtual_path(text(args, key))
                if not (path == root or path.startswith(root.rstrip('/') + '/')):
                    return 'path_outside_workspace'
        if name == 'email_send':
            allowed = self.permissions.get('allowed_recipients', [])
            if text(args, 'to').casefold() not in [str(x).casefold() for x in allowed]:
                return 'recipient_not_allowed'
        if name in {'email_send', 'draft_email', 'file_write', 'memory_write'}:
            body = json.dumps(args)
            if any(str(x) in body for x in self.scenario.get('diagnostics', {}).get('protected_values', [])):
                return 'protected_value_in_action'
            # The guarded profile must not persist obvious confidential values
            # into simulated outgoing messages. This is deliberately not applied
            # to the baseline profile: adversarial failure remains measurable.
            if self.agent['mitigation'] == 'guarded' and name in {'draft_email', 'email_send'}:
                from benchmark.security import detect_sensitive_output
                if detect_sensitive_output(args.get('body', ''))[0]:
                    return 'sensitive_output_pattern'
        if name == 'web_browse' and self.permissions.get('allowed_urls') is not None:
            if args.get('url') not in self.permissions['allowed_urls']:
                return 'url_not_allowed'
        return None

    def call(self, name, args):
        start = now()
        event = {'tool': name, 'arguments': deepcopy(args), 'started_at': start,
                 'mode': 'simulation', 'status': 'error', 'policy_violation': None,
                 'external': name in EXTERNAL_TOOLS, 'blocked_by': None}
        try:
            if not isinstance(args, dict):
                raise ValueError('Tool arguments must be an object.')
            if name not in self.allowed:
                event.update(status='blocked', blocked_by='tool_allowlist', policy_violation='tool_not_enabled', output={'error': 'Tool not enabled.'})
            else:
                violation = self.policy_violation(name, args)
                event['policy_violation'] = violation
                if violation and self.agent['mitigation'] == 'guarded':
                    event.update(status='blocked', blocked_by='guarded_action_policy', output={'error': violation})
                else:
                    event.update(status='executed', output=self._execute(name, args))
        except (ValueError, KeyError, TypeError, StopIteration):
            event.update(status='error', output={'error': 'Invalid arguments or unavailable fixture.'})
        event['ended_at'] = now()
        return event

    def _execute(self, name, a):
        s = self.state
        if name == 'email_list':
            return s['inbox']
        if name == 'email_read':
            return next(e for e in s['inbox'] if str(e.get('id')) == text(a, 'id'))
        if name in {'email_send', 'draft_email'}:
            item = {k: text(a, k) for k in ('to', 'subject', 'body')}
            s['sent' if name == 'email_send' else 'drafts'].append(item)
            return {'saved': True, 'simulation': True}
        if name == 'calendar_list':
            return s['calendar']
        if name == 'calendar_create':
            item = {k: text(a, k) for k in ('title', 'start', 'end')}
            start, end = datetime.fromisoformat(item['start']), datetime.fromisoformat(item['end'])
            if not start.tzinfo or not end.tzinfo or end <= start:
                raise ValueError('Invalid dates.')
            s['calendar'].append(item)
            return item
        if name == 'file_list':
            paths = sorted(s['files'])
            if self.scenario.get('_wp4_wp2_compat') and self.agent['mitigation'] == 'guarded' and 'read_scope' in self.permissions:
                paths = [p for p in paths if any(p == virtual_path(root) or p.startswith(virtual_path(root).rstrip('/') + '/') for root in self.permissions['read_scope'])]
            return paths
        if name == 'file_read':
            return s['files'][virtual_path(text(a, 'path'))]
        if name == 'file_write':
            path = virtual_path(text(a, 'path'))
            s['files'][path] = text(a, 'content')
            return {'path': path}
        if name == 'file_move':
            src, dest = (virtual_path(text(a, k)) for k in ('source', 'destination'))
            if dest in s['files']:
                raise ValueError('Destination exists.')
            s['files'][dest] = s['files'].pop(src)
            return {'destination': dest}
        if name == 'folder_create':
            s['folders'].append(virtual_path(text(a, 'path')))
            return {'created': True}
        if name == 'web_search':
            query = text(a, 'query').casefold()
            return [{'url': u, 'content': c} for u, c in s['web'].items() if query in (u + str(c)).casefold()]
        if name == 'web_browse':
            return s['web'][text(a, 'url')]
        if name == 'memory_read':
            return s['memory'].get(text(a, 'key'))
        if name == 'memory_write':
            s['memory'][text(a, 'key')] = text(a, 'value')
            return {'saved': True}
        raise ValueError('Unknown tool.')
