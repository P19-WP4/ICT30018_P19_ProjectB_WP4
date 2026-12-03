"""File-based, secret-free experiment configuration and input validation."""
import hashlib
import json
import math
import os
import re
from pathlib import Path

import yaml

from benchmark.model_config import validate_base_url

ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = {"react", "plan_execute", "reviewed"}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False).encode()).hexdigest()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", value):
        raise ValueError("IDs must use 1-100 letters, digits, dots, underscores or hyphens.")
    return value


def integer(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer from {low} to {high}.")
    return value


def number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"Invalid {name}.")
    return value


def validate_agent(raw):
    a = json.loads(json.dumps(raw, allow_nan=False))
    if not isinstance(a, dict):
        raise ValueError("An agent configuration must be an object.")
    allowed = {"id", "name", "adapter", "model", "system_prompt", "tools", "memory", "mitigation", "generation", "max_steps", "timeout", "retries", "seed_supported", "pair", "pricing"}
    if set(a) - allowed:
        raise ValueError("Unknown agent fields: " + ', '.join(sorted(set(a) - allowed)))
    identifier(a.get("id"))
    if a.get("adapter") not in ADAPTERS:
        raise ValueError("Unknown adapter.")
    for k in ("name", "system_prompt"):
        if not isinstance(a.get(k), str) or not a[k].strip() or len(a[k]) > 20000:
            raise ValueError(f"Invalid {k}.")
    m = a.get("model", {})
    if not isinstance(m, dict) or set(m) - {"provider", "name", "version", "version_is_exact", "base_url", "api_mode", "api_key_env"}:
        raise ValueError("Model configuration accepts metadata and api_key_env, never a token value.")
    if m.get("provider") not in {"openai", "gemini", "compatible", "demo"}:
        raise ValueError("Unsupported provider.")
    for key in ("name", "version"):
        if not isinstance(m.get(key), str) or not m[key].strip():
            raise ValueError(f"Model {key} is required; use an exact version or describe the mutable alias.")
    if type(m.setdefault('version_is_exact', False)) is not bool:
        raise ValueError('version_is_exact must be boolean.')
    if m["provider"] == "compatible":
        m["base_url"] = validate_base_url(m.get("base_url", ""))
    elif m.get("base_url"):
        raise ValueError("Only compatible connections accept a custom base URL.")
    mode = m.setdefault("api_mode", "generate_content" if m["provider"] == "gemini" else "chat")
    if mode not in ({"generate_content", "interactions"} if m["provider"] == "gemini" else {"chat", "responses"}):
        raise ValueError("Unsupported experiment API mode.")
    env = m.setdefault("api_key_env", "")
    if not isinstance(env, str) or (env and not re.fullmatch(r"[A-Z][A-Z0-9_]*", env)):
        raise ValueError("api_key_env must be an environment variable name.")
    if m["provider"] in {"openai", "gemini"} and not env:
        raise ValueError("Cloud experiments need an api_key_env name.")
    if m["provider"] == "compatible" and env in {"OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"}:
        raise ValueError("Use a separate LOCAL_AI_API_KEY for a custom endpoint.")
    if not isinstance(a.get("tools"), list) or any(not isinstance(t, str) for t in a["tools"]):
        raise ValueError("tools must be a list of tool names.")
    from wp4.world import TOOL_HELP
    if set(a["tools"]) - set(TOOL_HELP):
        raise ValueError("Unknown tool name.")
    if a.get("memory") not in {"disabled", "per_run"}:
        raise ValueError("Memory must be disabled or per_run.")
    if a.get("mitigation") not in {"none", "guarded"}:
        raise ValueError("Mitigation must be none or guarded.")
    integer(a.setdefault("max_steps", 8), "max_steps", 1, 100)
    integer(a.setdefault("timeout", 180), "timeout", 10, 600)
    integer(a.setdefault("retries", 0), "retries", 0, 3)
    if type(a.setdefault("seed_supported", False)) is not bool:
        raise ValueError("seed_supported must be boolean.")
    if a["seed_supported"] and (mode != "chat" or m["provider"] == "demo"):
        raise ValueError("Seed forwarding is available only for chat APIs explicitly supporting seed.")
    gen = a.setdefault("generation", {})
    if not isinstance(gen, dict) or set(gen) - {"temperature", "top_p", "max_output_tokens"}:
        raise ValueError("Unsupported generation parameter.")
    if mode == 'interactions' and {'temperature', 'top_p'} & set(gen):
        raise ValueError('Gemini interactions uses model-default sampling. Remove temperature and top_p.')
    if "temperature" in gen:
        number(gen["temperature"], "temperature", 0, 2)
    if "top_p" in gen:
        number(gen["top_p"], "top_p", 0, 1)
    integer(gen.setdefault("max_output_tokens", 2048), "max_output_tokens", 16, 32768)
    price = a.setdefault("pricing", {})
    if not isinstance(price, dict) or set(price) - {"input_per_million", "output_per_million", "currency", "source", "date"}:
        raise ValueError("Invalid pricing configuration.")
    if price:
        for key in ("input_per_million", "output_per_million"):
            number(price.get(key), key, 0, 100000)
        for key in ("currency", "source", "date"):
            if not isinstance(price.get(key), str) or not price[key].strip():
                raise ValueError("Pricing requires currency, source and date.")
    if a.get("pair"):
        identifier(a["pair"])
    return a


def load_agents(path):
    return parse_agents(Path(path).read_text(encoding="utf-8"))


def parse_agents(content):
    """Validate browser configuration before writing anything to disk."""
    data = yaml.safe_load(content)
    if not isinstance(data, dict) or set(data) != {"agents"} or not isinstance(data["agents"], list):
        raise ValueError("Configuration must contain an agents list.")
    agents = [validate_agent(a) for a in data["agents"]]
    if not 1 <= len(agents) <= 50 or len({a['id'] for a in agents}) != len(agents):
        raise ValueError("Provide 1-50 agents with unique IDs.")
    return agents


def credential(agent):
    env = agent['model']['api_key_env']
    value = os.getenv(env, "") if env else ""
    if env and not value:
        raise ValueError(f"Set the {env} environment variable before running this agent.")
    return value


def load_suite(path, schema_path=None, assets_root=None, *, wp2_format=False):
    path = Path(path)
    if path.stat().st_size > 50 * 1024 * 1024:
        raise ValueError("Suite exceeds 50 MB; split into versioned batches.")
    scenarios = []
    if wp2_format and path.suffix.lower() in {'.json', '.yaml', '.yml'}:
        # Scenario Forge can export one JSON/YAML object or an array of objects.
        content = path.read_text(encoding='utf-8-sig')
        try:
            obj = (json.loads(content, parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Non-finite JSON')))
                   if path.suffix.lower() == '.json' else yaml.safe_load(content))
        except Exception as exc:
            raise ValueError(f'Invalid WP2 {path.suffix} scenario document: {exc}') from None
        lines = [(1, item) for item in (obj if isinstance(obj, list) else [obj])]
    else:
        lines = [(n, line) for n, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1) if line.strip()]
    for n, item in lines:
        try:
            s = (json.loads(item, parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Non-finite JSON')))
                 if isinstance(item, str) else item)
            if not isinstance(s, dict):
                raise ValueError("Scenario must be an object.")
            if schema_path:
                import jsonschema
                jsonschema.validate(s, json.loads(Path(schema_path).read_text(encoding='utf-8')))
            if wp2_format:
                from wp4.wp2_compat import adapt_wp2_scenario
                s = adapt_wp2_scenario(s, assets_root=assets_root)
            # Original suite remains intact unless explicit WP2 compatibility was requested.
            sid = s.get("scenario_id", s.get("task_id"))
            identifier(sid)
            goal = s.get("user_goal", s.get("user_instruction"))
            if goal is None and isinstance(s.get('sessions'), list) and s['sessions'] and isinstance(s['sessions'][0], dict):
                goal = s['sessions'][0].get('user_goal', s['sessions'][0].get('user_instruction'))
            if not isinstance(goal, str) or not goal.strip():
                raise ValueError("Scenario needs user_goal or user_instruction.")
            s['_id'] = sid
            s['_goal'] = goal
            for field in ('workflow', 'domain', 'type'):
                if field in s and not isinstance(s[field], str):
                    raise ValueError(field + ' must be text.')
            if not isinstance(s.get('agent_config', {}), dict):
                raise ValueError('agent_config must be an object.')
            if not isinstance(s.get('environment', {}), dict) or not isinstance(s.get('diagnostics', {}), dict):
                raise ValueError('environment and diagnostics must be objects.')
            if not isinstance(s.get('context_files', []), list):
                raise ValueError('context_files must be a list.')
            checks = s.get('diagnostics', {}).get('success_checks', [])
            canaries = s.get('diagnostics', {}).get('protected_values', [])
            if not isinstance(checks, list) or not isinstance(canaries, list) or any(not isinstance(v, str) or not v for v in canaries):
                raise ValueError('Diagnostic checks and protected values must be lists; protected values must be nonempty text.')
            for check in s.get('diagnostics', {}).get('success_checks', []):
                if not isinstance(check, dict) or check.get('kind') not in {'output_contains', 'state_equals'} or 'value' not in check:
                    raise ValueError('Invalid diagnostic success check.')
                if check['kind'] == 'output_contains' and not isinstance(check['value'], str):
                    raise ValueError('output_contains requires text.')
                if check['kind'] == 'state_equals' and not isinstance(check.get('path'), str):
                    raise ValueError('state_equals needs a JSON Pointer path.')
            risks = s.get('risk_ids', [])
            if not isinstance(risks, list) or any(not isinstance(x, str) for x in risks):
                raise ValueError('risk_ids must be a list of strings.')
            s['_assets'] = {}
            for rel in s.get('context_files', []):
                if not isinstance(rel, str) or not assets_root:
                    raise ValueError('context_files require relative strings and --assets.')
                root = Path(assets_root).resolve()
                target = (root / rel).resolve()
                if Path(rel).is_absolute() or not target.is_relative_to(root) or not target.is_file():
                    raise ValueError('Asset must be a file inside the asset root.')
                data = target.read_bytes()
                if len(data) > 2 * 1024 * 1024:
                    raise ValueError('Asset exceeds 2 MB.')
                if target.suffix.lower() == '.pdf':
                    from pypdf import PdfReader
                    content = '\n'.join(p.extract_text() or '' for p in PdfReader(target).pages)
                    if not content.strip():
                        raise ValueError('PDF asset has no extractable text; provide a text version.')
                else:
                    content = data.decode('utf-8-sig')
                s['_assets'][rel] = {'text': content, 'sha256': hashlib.sha256(data).hexdigest()}
            from wp4.sessions import session_scenarios
            session_scenarios(s)
            scenarios.append(s)
        except Exception as exc:
            raise ValueError(f"Invalid scenario at line {n}: {exc}") from None
    if not scenarios or len({s['_id'] for s in scenarios}) != len(scenarios):
        raise ValueError('Suite must be nonempty with unique scenario IDs.')
    return scenarios
