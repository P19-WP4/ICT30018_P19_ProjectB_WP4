"""Offline evidence browser and bounded experiment job launcher."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import threading
import uuid

import yaml
from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, send_file, url_for

from benchmark.model_config import MAX_MODELS
from benchmark.providers import default_model_profiles, provider_status
from wp4.config import ROOT, parse_agents, load_suite, identifier, credential
from wp4.model_profiles import agents_from_profiles, behaviour_templates
from wp4.runner import run_experiment, load_logs, write_json
from wp4.analysis import analyse, score_experiment, SCORING_REVISION

bp = Blueprint('wp4', __name__)
pool = ThreadPoolExecutor(max_workers=2)
slots = threading.BoundedSemaphore(2)


def data_root():
    return Path(current_app.config.get('WP4_DATA_ROOT', os.getenv('WP4_DATA_ROOT', ROOT / 'experiments'))).resolve()


def experiment_path(eid):
    try:
        identifier(eid)
    except ValueError:
        abort(404)
    root = data_root()
    path = (root / eid).resolve()
    if not path.is_relative_to(root) or not path.is_dir():
        abort(404)
    return path


def refresh_saved_local_scores(root):
    """Refresh stale locally derived scores, never rewrite the raw model logs."""
    scores_path = root / 'scores.json'
    analysis_path = root / 'analysis.json'
    if not scores_path.is_file():
        return
    saved = json.loads(scores_path.read_text(encoding='utf-8'))
    if saved.get('scorer'):
        return  # official WP3 scoring requires its original integration wrapper
    if (saved.get('diagnostic_revision') != SCORING_REVISION or
            not analysis_path.is_file() or
            analysis_path.stat().st_mtime < scores_path.stat().st_mtime):
        analyse(root)


@bp.route('/project')
def landing():
    items = yaml.safe_load((ROOT / 'configs/dashboards.yml').read_text(encoding='utf-8'))['dashboards']
    for item in items:
        url = item.get('url')
        if url and not (url.startswith(('https://', 'http://')) or url.startswith('/') and not url.startswith('//')):
            item['url'] = None
    return render_template('wp4_landing.html', dashboards=items)


@bp.route('/experiments')
def home():
    items = []
    root = data_root()
    for path in sorted(root.glob('*/experiment.json')) if root.exists() else []:
        try:
            m = json.loads(path.read_text(encoding='utf-8'))
            items.append({'id': path.parent.name, 'status': m['status'], 'kind': m['evidence_kind'],
                          'count': len(m['trials']), 'created': m['created_at'],
                          'wp3_files': {name: (path.parent / 'wp3' / name).is_file()
                                        for name in ('runs.json', 'runs.jsonl', 'export_manifest.json')}})
        except (ValueError, KeyError):
            continue
    return render_template('wp4_home.html', experiments=items, config_text=(ROOT / 'configs/agents.local.yml').read_text(encoding='utf-8'),
                           model_defaults=default_model_profiles(), provider_status=provider_status(),
                           max_models=MAX_MODELS, behaviours=behaviour_templates())


@bp.route('/experiments/start', methods=['POST'])
def start():
    root = data_root() / ('exp-' + uuid.uuid4().hex[:12])
    root.mkdir(parents=True)
    runtime_credentials = {}
    try:
        source = request.form.get('agent_source', 'advanced')
        if source == 'model_tester':
            profiles = request.form.get('model_profiles', '')
            if len(profiles) > 500000:
                raise ValueError('Too many model settings.')
            try:
                profiles = json.loads(profiles)
            except ValueError:
                raise ValueError('Model selection could not be read. Reload the models and try again.') from None
            agents, runtime_credentials = agents_from_profiles(profiles, request.form.getlist('behaviour_ids'))
        elif source == 'advanced':
            config_text = request.form.get('agents', '')
            if len(config_text) > 200000:
                raise ValueError('Configuration is too large.')
            agents = parse_agents(config_text)
            selection = request.form.getlist('agent_ids')
            if not selection:
                raise ValueError('Select at least one agent configuration.')
            if set(selection) - {a['id'] for a in agents}:
                raise ValueError('Selected agent no longer exists. Reload the configuration list.')
            agents = [a for a in agents if a['id'] in selection]
            runtime_credentials = {a['id']: credential(a) for a in agents}
        else:
            raise ValueError('Choose Model Tester profiles or an advanced configuration.')
        upload = request.files.get('suite')
        if not upload or not upload.filename.lower().endswith('.jsonl'):
            raise ValueError('Upload a JSONL suite.')
        raw = upload.read(5 * 1024 * 1024 + 1)
        if len(raw) > 5 * 1024 * 1024:
            raise ValueError('Use the CLI for suites over 5 MB.')
        (root / 'suite.jsonl').write_bytes(raw)
        scenarios = load_suite(root / 'suite.jsonl')
        wanted = set(request.form.get('scenario_ids', '').split())
        if wanted:
            if wanted - {s['_id'] for s in scenarios}:
                raise ValueError('An entered scenario ID is absent from the suite.')
            scenarios = [s for s in scenarios if s['_id'] in wanted]
        repeats, seed, workers = (int(request.form.get(k, default)) for k, default in [('repeats', '3'), ('seed', '42'), ('workers', '1')])
        from wp4.config import integer
        integer(repeats, 'repeats', 1, 1000)
        integer(seed, 'seed', 0, 2**31 - 1)
        integer(workers, 'workers', 1, 4)
        if len(agents) * len(scenarios) * repeats > 10000:
            raise ValueError('Use the CLI for more than 10000 trials.')
        version = request.form.get('suite_version', '').strip()
        if not version or len(version) > 200:
            raise ValueError('Enter a suite version.')
        # Save only validated metadata. The submitted model tokens stay in memory.
        write_json(root / 'agents.yml', {'agents': agents})
        if not slots.acquire(blocking=False):
            raise ValueError('Two experiment jobs are already running. Try again when one finishes.')
    except (ValueError, OSError, yaml.YAMLError) as exc:
        runtime_credentials.clear()
        # Never echo submitted configuration content: it could contain an accidentally pasted key.
        for p in root.iterdir():
            p.unlink()
        root.rmdir()
        error = 'Invalid YAML. Check configuration syntax.' if isinstance(exc, yaml.YAMLError) else str(exc)
        return render_template('wp4_error.html', error=error), 400
    def job():
        try:
            run_experiment(agents, scenarios, root, repeats=repeats, seed=seed, workers=workers,
                           suite_version=version, credentials=runtime_credentials)
            score_experiment(root)
            analyse(root)
        except Exception:
            write_json(root / 'job_error.json', {'error': 'Experiment could not finish. Use CLI validation and inspect completed logs before resuming.'})
        finally:
            runtime_credentials.clear()
            slots.release()
    try:
        pool.submit(job)
    except RuntimeError:
        runtime_credentials.clear()
        slots.release()
        return render_template('wp4_error.html', error='The experiment could not start. Restart the app and try again.'), 503
    return redirect(url_for('wp4.detail', eid=root.name))


@bp.route('/experiments/config-preview', methods=['POST'])
def preview_configs():
    try:
        content = (request.get_json(silent=True) or {}).get('config', '')
        if not isinstance(content, str) or len(content) > 200000:
            raise ValueError('Invalid configuration size.')
        agents = parse_agents(content)
        return jsonify(agents=[{'id': a['id'], 'name': a['name']} for a in agents])
    except Exception:
        return jsonify(error='Invalid configuration. Check required fields, tool names and unique agent IDs. Credentials must use api_key_env.'), 400


@bp.route('/experiments/<eid>')
def detail(eid):
    root = experiment_path(eid)
    refresh_saved_local_scores(root)
    if not (root / 'experiment.json').exists() or not (root / 'analysis.json').exists():
        error = json.loads((root / 'job_error.json').read_text(encoding='utf-8'))['error'] if (root / 'job_error.json').exists() else None
        return render_template('wp4_pending.html', eid=eid, error=error)
    manifest = json.loads((root / 'experiment.json').read_text(encoding='utf-8'))
    data = json.loads((root / 'analysis.json').read_text(encoding='utf-8'))
    agent = request.args.get('agent', '')
    aggregate = [r for r in data['aggregate'] if not agent or r['agent_id'] == agent]
    inventory = [r for r in data['inventory'] if not agent or r['agent_id'] == agent]
    return render_template('wp4_detail.html', eid=eid, manifest=manifest, data=data, aggregate=aggregate,
                           inventory=inventory, agent=agent, figures=sorted(p.name for p in (root / 'figures').glob('*.png')),
                           wp3_files=[name for name in ('runs.json', 'runs.jsonl', 'export_manifest.json') if (root / 'wp3' / name).is_file()])


@bp.route('/experiments/<eid>/runs/<rid>')
def run_detail(eid, rid):
    root = experiment_path(eid)
    refresh_saved_local_scores(root)
    try:
        identifier(rid)
    except ValueError:
        abort(404)
    path = root / 'logs' / (rid + '.json')
    if not path.is_file() or path.is_symlink():
        abort(404)
    log = json.loads(path.read_text(encoding='utf-8'))
    scores = json.loads((root / 'scores.json').read_text(encoding='utf-8'))['records'] if (root / 'scores.json').exists() else []
    return render_template('wp4_run.html', eid=eid, log=log, scores=[s for s in scores if s['run_id'] == rid],
                           wp3_record=(root / 'wp3' / 'records' / (rid + '.json')).is_file())


@bp.route('/experiments/<eid>/files/<path:name>')
def artifact(eid, name):
    root = experiment_path(eid)
    path = (root / name).resolve()
    allowed = path.suffix in {'.csv', '.json', '.jsonl', '.log', '.png', '.svg', '.md', '.txt', '.tex', '.yaml', '.yml'}
    if not path.is_relative_to(root) or not path.is_file() or not allowed or any(p.startswith('.') for p in Path(name).parts):
        abort(404)
    # Serve SVG as a download: imported evidence should not execute active document content.
    return send_file(path, as_attachment=path.suffix != '.png')
