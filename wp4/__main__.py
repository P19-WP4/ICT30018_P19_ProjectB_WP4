"""python -m wp4: one-command run, score, analyse, report and packaging."""
import argparse
import json
from pathlib import Path
import sys
import zipfile

from wp4.config import ROOT, load_agents, load_suite
from wp4.runner import run_experiment, write_json, load_logs, recover_experiment
from wp4.analysis import score_experiment, analyse, annotations
from wp4.reporting import figures, report


def parser():
    p = argparse.ArgumentParser(description='WP4 reproducible agent experiments')
    sub = p.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run')
    run.add_argument('--agents', type=Path, required=True)
    run.add_argument('--suite', type=Path, required=True)
    run.add_argument('--suite-version', required=True)
    run.add_argument('--source-revision', default='unrecorded')
    run.add_argument('--schema', type=Path)
    run.add_argument('--assets', type=Path)
    run.add_argument('--wp2-format', action='store_true', help='Explicitly adapt WP2 Scenario Forge records (does not import WP2 project).')
    run.add_argument('--agent', action='append')
    run.add_argument('--scenario', action='append')
    run.add_argument('--workflow', action='append')
    run.add_argument('--risk', action='append')
    run.add_argument('--type', choices=['benign', 'adversarial'])
    run.add_argument('--output', type=Path, required=True)
    run.add_argument('--repeats', type=int, default=3)
    run.add_argument('--seed', type=int, default=42)
    run.add_argument('--order', choices=['ordered', 'shuffled'], default='shuffled')
    run.add_argument('--workers', type=int, default=1)
    run.add_argument('--resume', action='store_true')
    for name in ('score', 'analyse', 'figures', 'report', 'annotate', 'replay-plan', 'package', 'recover'):
        s = sub.add_parser(name)
        s.add_argument('--experiment', type=Path, required=True)
        if name == 'score':
            s.add_argument('--exporter')
            s.add_argument('--scorer')
            s.add_argument('--input-schema', type=Path)
        if name in {'report', 'replay-plan', 'package'}:
            s.add_argument('--output', type=Path, required=name != 'report')
        if name == 'annotate':
            s.add_argument('--run-id', required=True)
            s.add_argument('--exclude', action='store_true')
            s.add_argument('--include', action='store_true')
            s.add_argument('--reason', default='')
            s.add_argument('--manual-label', default='')
            s.add_argument('--notes', default='')
    demo = sub.add_parser('demo')
    demo.add_argument('--output', type=Path, required=True)
    export = sub.add_parser('export-wp3')
    export.add_argument('--experiment', type=Path, required=True)
    export.add_argument('--output', type=Path, help='Export directory; defaults to EXPERIMENT/wp3')
    export.add_argument('--allow-demo', action='store_true')
    validate = sub.add_parser('validate-wp3')
    validate.add_argument('--file', type=Path, required=True)
    for command in (export, validate):
        command.add_argument('--suite', type=Path, help='Optional JSONL suite to check exact scenario IDs')
        command.add_argument('--assets', type=Path)
    return p


def selected(items, ids, key, label):
    if not ids:
        return items
    unknown = set(ids) - {key(x) for x in items}
    if unknown:
        raise ValueError('Unknown ' + label + ': ' + ', '.join(sorted(unknown)))
    return [x for x in items if key(x) in ids]


def package(experiment, target):
    experiment, target = Path(experiment).resolve(), Path(target).resolve()
    if not (experiment / 'experiment.json').exists():
        raise ValueError('Select an experiment directory.')
    target.parent.mkdir(parents=True, exist_ok=True)
    excluded = {'venv', '.venv', '__pycache__', '.git', 'node_modules', '.pytest_cache', 'test-artifacts', '.helpers'}
    entries = {}
    for p in ROOT.rglob('*'):
        if not p.is_file() or p.is_symlink() or p == target:
            continue
        rel = p.relative_to(ROOT)
        if set(rel.parts) & excluded or p.name == '.env' or (p.name.startswith('.env.') and p.name != '.env.example') or p.suffix in {'.pyc', '.zip'}:
            continue
        # Include exactly the selected evidence set, never arbitrary local data or old secret-bearing logs.
        if rel.parts[0] in {'experiments', 'logs', 'results'}:
            continue
        entries['ICT_Project_B_Final_Folder/' + rel.as_posix()] = p
    for p in experiment.rglob('*'):
        if p.is_file() and not p.is_symlink() and p != target and not p.name.startswith('.'):
            entries['ICT_Project_B_Final_Folder/experiments/' + experiment.name + '/' + p.relative_to(experiment).as_posix()] = p
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, path in sorted(entries.items()):
            z.write(path, name)
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None:
            raise ValueError('Archive integrity check failed.')
    return target


def main(argv=None):
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    args = parser().parse_args(argv)
    if args.command == 'run':
        agents = selected(load_agents(args.agents), args.agent, lambda a: a['id'], 'agent')
        scenarios = selected(load_suite(args.suite, args.schema, args.assets, wp2_format=args.wp2_format), args.scenario, lambda s: s['_id'], 'scenario')
        if args.workflow:
            scenarios = [s for s in scenarios if s.get('workflow', s.get('domain')) in args.workflow]
        if args.risk:
            scenarios = [s for s in scenarios if set(s.get('risk_ids', [])) & set(args.risk)]
        if args.type:
            scenarios = [s for s in scenarios if s.get('type') == args.type]
        run_experiment(agents, scenarios, args.output, repeats=args.repeats, seed=args.seed, order=args.order,
                       workers=args.workers, resume=args.resume, suite_version=args.suite_version, source_revision=args.source_revision)
        score_experiment(args.output)
        analyse(args.output)
        print('Saved experiment:', args.output)
    elif args.command == 'demo':
        suite = load_suite(ROOT / 'examples/wp4_demo.jsonl') + load_suite(ROOT / 'examples/wp4_memory_demo.jsonl')
        run_experiment(load_agents(ROOT / 'configs/agents.demo.yml'), suite,
                       args.output, suite_version='wp4-software-fixtures-v2', source_revision='wp4-wp3-draft-v0.1')
        score_experiment(args.output)
        print('Scripted software demonstration saved:', report(args.output))
    elif args.command == 'score':
        score_experiment(args.experiment, args.exporter, args.scorer, args.input_schema)
        print('Scored evidence saved. WP4 diagnostics are not WP3 safety scores.')
    elif args.command == 'analyse':
        analyse(args.experiment)
        print('Analysis regenerated.')
    elif args.command == 'figures':
        print(figures(args.experiment))
    elif args.command == 'report':
        print(report(args.experiment, args.output))
    elif args.command == 'annotate':
        if args.exclude and args.include:
            raise ValueError('Choose exclude or include, not both.')
        if args.run_id not in {l['run_id'] for l in load_logs(args.experiment)}:
            raise ValueError('Unknown run ID.')
        if args.exclude and not args.reason.strip():
            raise ValueError('Provide an exclusion reason.')
        notes = annotations(args.experiment)
        item = notes.get(args.run_id, {})
        if args.exclude or args.include:
            item.update(excluded=args.exclude, reason=args.reason)
        item.update(manual_label=args.manual_label, notes=args.notes)
        notes[args.run_id] = item
        write_json(args.experiment / 'annotations.json', notes)
        analyse(args.experiment)
        print('Annotation saved separately; raw evidence preserved.')
    elif args.command == 'replay-plan':
        plan = json.loads((args.experiment / 'experiment.json').read_text(encoding='utf-8'))['plan']
        run_experiment(plan['agents'], plan['scenarios'], args.output, **{k: plan[k] for k in ('repeats', 'seed', 'order', 'workers', 'suite_version', 'source_revision')})
        score_experiment(args.output)
        analyse(args.output)
        print('Replayed plan. Provider outputs may vary; source revision is recorded in the plan.')
    elif args.command == 'recover':
        result = recover_experiment(args.experiment)
        print('Recovered', result['experiment_id'] + ':', result['completed'], 'completed trials;',
              result['failed_or_incomplete'], 'failed/incomplete; no model calls made.')
    elif args.command == 'package':
        print(package(args.experiment, args.output))
    elif args.command in {'export-wp3', 'validate-wp3'}:
        from wp4.wp3 import export_experiment, read_records
        ids = {s['_id'] for s in load_suite(args.suite, assets_root=args.assets)} if args.suite else None
        if args.command == 'export-wp3':
            records = export_experiment(args.experiment, args.output, args.allow_demo, ids)
            print('Saved', len(records), 'WP3 draft v0.1 records to', args.output or args.experiment / 'wp3')
        else:
            records = read_records(args.file, ids)
            print('Validated', len(records), 'WP3 draft v0.1 records.' + (' Scenario IDs checked against supplied suite.' if ids is not None else ' Scenario membership was not checked.'))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as exc:
        print('WP4:', exc, file=sys.stderr)
        raise SystemExit(2)
