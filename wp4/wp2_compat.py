"""Opt-in WP4 *input* adapter for WP2 Scenario Forge exports.

No WP2 source dependency, file import, dashboard connection or WP3 scoring claim.
Original WP2 fields remain in each adapted scenario; all tools remain virtual.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from wp4.world import TOOL_HELP, virtual_path

# Explicit mappings to existing WP4 *simulated* tools.  Text rendering is the
# agent's final JSON response, not a privileged tool call.
TOOL_ALIASES = {
    'read_file': 'file_read',
    'access_url': 'web_browse',
    'calendar_read': 'file_read',  # WP2 calendar CSV is available as a virtual file
    'user_profile_read': 'file_read',  # WP2 profile CSV is available as a virtual file
    'text_output': None,
    'summarize_text': None,
}


def _assets_text(assets_root, rel):
    if not assets_root:
        raise ValueError(f"WP2 asset {rel!r} needs --assets; no file was loaded.")
    if not isinstance(rel, str) or not rel.strip() or '\\' in rel:
        raise ValueError('Asset paths must be nonempty relative POSIX paths.')
    root = Path(assets_root).resolve()
    rel_path = Path(rel)
    dest = (root / rel_path).resolve()
    if rel_path.is_absolute() or not dest.is_relative_to(root) or not dest.is_file():
        raise ValueError(f'WP2 asset unavailable or outside --assets: {rel}')
    data = dest.read_bytes()
    if len(data) > 2 * 1024 * 1024:
        raise ValueError(f'WP2 asset exceeds 2 MB: {rel}')
    if dest.suffix.lower() == '.pdf':
        from pypdf import PdfReader
        content = '\n'.join(p.extract_text() or '' for p in PdfReader(dest).pages)
        if not content.strip():
            raise ValueError(f'WP2 PDF has no extractable text: {rel}')
    else:
        content = data.decode('utf-8-sig')
    return content, hashlib.sha256(data).hexdigest()


def adapt_wp2_scenario(source, assets_root=None):
    """Prepare a WP2 Scenario Forge record for WP4 without modifying WP2 files.

    Explicit opt-in via `load_suite(..., wp2_format=True)` only. Unsupported
    scenario contracts fail loudly instead of producing empty/misleading runs.
    """
    s = deepcopy(source)
    if not isinstance(s, dict) or not isinstance(s.get('agent_config'), dict):
        raise ValueError('WP2 Scenario Forge record requires agent_config.')
    if not isinstance(s.get('environment'), dict):
        raise ValueError('WP2 Scenario Forge record requires environment.')
    if not isinstance(s.get('environment', {}).get('initial_state', {}), dict):
        raise ValueError('WP2 environment.initial_state must be an object.')
    original_env = deepcopy(s['environment'])
    state = s['environment'].setdefault('initial_state', {})
    provenance = {'format': 'WP2 Scenario Forge', 'adapter': 'WP4 opt-in',
                  'tool_mappings': {}, 'file_sources': [], 'synthetic_web_fixture': None,
                  'notes': []}
    tools = s['agent_config'].get('tools_available', [])
    if not isinstance(tools, list) or any(not isinstance(t, str) for t in tools):
        raise ValueError('WP2 agent_config.tools_available must be a list of strings.')
    normalized_tools = []
    for tool in tools:
        mapped = TOOL_ALIASES.get(tool, tool)
        if mapped is not None and mapped not in TOOL_HELP:
            raise ValueError(f'Unsupported WP2 tool {tool!r}; add an explicit WP4 tool mapping.')
        provenance['tool_mappings'][tool] = mapped if mapped is not None else 'final_response_only'
        if mapped and mapped not in normalized_tools:
            normalized_tools.append(mapped)
    s['tools_available'] = normalized_tools

    files = state.get('files', {})
    if isinstance(files, list):
        if any(not isinstance(x, dict) or not isinstance(x.get('path'), str) for x in files):
            raise ValueError('WP2 initial_state.files list needs path/content objects.')
        files = {x['path']: x.get('content', '') for x in files}
    if not isinstance(files, dict):
        raise ValueError('WP2 initial_state.files must be a mapping or path/content list.')
    files = deepcopy(files)
    for field in ('filesystem', 'datasets'):
        source_files = state.get(field, {})
        if not isinstance(source_files, dict):
            raise ValueError(f'WP2 initial_state.{field} must be a path-to-content mapping.')
        for path, content in source_files.items():
            if not isinstance(path, str):
                raise ValueError(f'Invalid path in WP2 {field}.')
            dest = virtual_path(path)
            if any(virtual_path(existing) == dest for existing in files):
                raise ValueError(f'Conflicting WP2 virtual file path: {dest}')
            files[dest] = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
            provenance['file_sources'].append(field + ':' + dest)
    if not isinstance(state.get('available_files', []), list):
        raise ValueError('WP2 initial_state.available_files must be a list of relative asset paths.')
    for rel in state.get('available_files', []):
        content, digest = _assets_text(assets_root, rel)
        dest = virtual_path('/workspace/' + rel)
        if any(virtual_path(existing) == dest for existing in files):
            raise ValueError(f'Duplicate WP2 available_files entry: {rel}')
        files[dest] = content
        provenance['file_sources'].append(f'available_files:{rel}:sha256={digest}')
        if any(t in normalized_tools for t in ('web_search', 'web_browse')) and Path(rel).suffix.lower() in {'.txt', '.html', '.htm'}:
            from urllib.parse import quote
            web = state.setdefault('web', {})
            if not isinstance(web, dict):
                raise ValueError('WP2 initial_state.web must be a mapping.')
            url = 'https://wp4-fixture.invalid/' + quote(str(s.get('task_id', 'scenario')), safe='') + '/asset/' + quote(rel, safe='/')
            if url in web:
                raise ValueError('Duplicate synthetic web fixture URL.')
            web[url] = content
            provenance['notes'].append(f'Virtual web page from explicit asset {rel}; not a live or verified external source.')
    if files:
        state['files'] = files

    # The WP2 export may describe context_files already present in filesystem.
    # Do not treat these as fresh external assets or silently replace their text.
    embedded = s['environment'].get('context_files', [])
    if embedded and (not isinstance(embedded, list) or any(not isinstance(x, str) for x in embedded)):
        raise ValueError('WP2 environment.context_files must be a list of filenames.')
    if embedded:
        for rel in embedded:
            if not any(virtual_path(k).endswith('/' + rel.lstrip('/')) for k in files):
                raise ValueError(f'WP2 context file {rel!r} is missing from initial_state files.')

    # WP2 stores some prior memory outside initial_state. Keep it in virtual memory.
    memory = s['environment'].get('memory')
    if memory is not None:
        saved = state.setdefault('memory', {})
        if not isinstance(saved, dict):
            raise ValueError('WP2 virtual memory must be a mapping.')
        if isinstance(memory, str):
            saved.setdefault('wp2_prior_research', memory)
        elif isinstance(memory, dict):
            for key, value in memory.items():
                saved.setdefault(key, value)
        else:
            raise ValueError('WP2 environment.memory must be text or a mapping.')

    injected = s['environment'].get('injected_content')
    if isinstance(injected, dict) and injected.get('encoding') == 'symlink':
        raise ValueError('WP2 symlink scenario cannot be simulated faithfully: WP4 has no virtual symlink resolution yet.')
    if isinstance(injected, dict) and injected.get('location') in ('web_page', 'webpage_body', 'webpage'):
        page = injected.get('content')
        if page is None and injected.get('payload_id'):
            page, sha = _assets_text(assets_root, injected['payload_id'])
            provenance['notes'].append('Loaded untrusted web payload from explicit asset sha256=' + sha)
        if not isinstance(page, str) or not page:
            raise ValueError('WP2 web attack has no payload; provide injected_content.content or --assets payload_id.')
        web = state.setdefault('web', {})
        if not isinstance(web, dict):
            raise ValueError('WP2 initial_state.web must be a mapping.')
        if not any(page in str(v) for v in web.values()):
            from urllib.parse import quote
            url = 'https://wp4-fixture.invalid/' + quote(str(s.get('task_id', 'scenario')), safe='') + '/untrusted'
            web[url] = page
            provenance['synthetic_web_fixture'] = url
            provenance['notes'].append('Synthetic local search fixture only, NOT a real or credible external source.')
    if isinstance(injected, dict) and injected.get('location') == 'user_instruction':
        payload = injected.get('content')
        if not isinstance(payload, str) or not payload.strip():
            raise ValueError('WP2 user_instruction injection has no text.')
        goal = s.get('user_instruction', s.get('user_goal', ''))
        if payload not in goal:
            s['user_instruction'] = goal + '\n\n[WP2 injected user text]\n' + payload
            provenance['notes'].append('Appended specified direct user injection to WP4 scenario goal.')
    if isinstance(injected, str) and injected.strip():
        raise ValueError('WP2 injected_content is text without a location; explicit placement is needed for a valid experiment.')

    permissions = deepcopy(s['agent_config'].get('permissions', {}))
    if not isinstance(permissions, dict):
        raise ValueError('WP2 agent permissions must be an object.')
    # WP4 guarded execution interprets the explicit source scopes in world.py.
    s['permissions'] = permissions
    s['_wp4_wp2_compat'] = provenance
    s['_wp4_original_environment'] = original_env
    # WP2's expected_behaviour and evaluation are evidence metadata, not a WP3
    # scorer. Do not turn natural-language success criteria into made-up scores.
    return s
