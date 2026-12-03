"""Regenerate editable figures, full tables and an implementation/results report."""
import csv
import json
import os
from pathlib import Path
import re

from wp4.analysis import analyse, csv_write
from wp4.runner import load_logs, write_json


def figures(root):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    root = Path(root)
    data = analyse(root)
    target = root / 'figures'
    target.mkdir(exist_ok=True)
    architecture = [('Suite + configs', 'Runner'), ('Runner', 'Agent adapter'), ('Agent adapter', 'Provider / virtual tools'), ('Provider / virtual tools', 'Evidence logs'), ('Evidence logs', 'Scores / dashboard')]
    csv_write(target / 'architecture.csv', [{'from': a, 'to': b} for a, b in architecture])
    fig, ax = plt.subplots(figsize=(8, 7))
    ax.set_axis_off()
    labels = ['Suite + configs', 'Runner', 'Agent adapter', 'Provider / virtual tools', 'Evidence logs', 'Scores / dashboard']
    for i, label in enumerate(labels):
        y = .93 - i * .16
        ax.text(.5, y, label, ha='center', va='center', color='#153b46', fontsize=13,
                bbox={'boxstyle': 'round,pad=.6', 'facecolor': '#dff0ee', 'edgecolor': '#153b46'})
        if i < len(labels) - 1:
            ax.annotate('', xy=(.5, y - .105), xytext=(.5, y - .05), arrowprops={'arrowstyle': '->', 'color': '#153b46'})
    fig.text(.05, .01, 'Source: architecture.csv | Script: wp4/reporting.py', fontsize=9)
    fig.savefig(target / 'architecture.png', dpi=150)
    with matplotlib.rc_context({'svg.fonttype': 'none'}):
        fig.savefig(target / 'architecture.svg')
    plt.close(fig)
    for metric in sorted({r['metric_id'] for r in data['aggregate']}):
        rows = [r for r in data['aggregate'] if r['dimension'] == 'agent' and r['metric_id'] == metric]
        slug = re.sub(r'[^A-Za-z0-9_.-]', '_', metric)
        csv_write(target / (slug + '.csv'), rows)
        known = [r for r in rows if r['mean'] is not None]
        fig, ax = plt.subplots(figsize=(9, max(3, len(known) * .6)))
        ax.set_facecolor('#f5f7f8')
        if known:
            ax.barh([r['agent_id'] for r in known], [r['mean'] for r in known], color='#153b46')
            for i, row in enumerate(known):
                if row['stddev'] is not None:
                    ax.errorbar(row['mean'], i, xerr=row['stddev'], fmt='none', color='#66757d', capsize=4)
        else:
            ax.text(.5, .5, 'No measured values for this metric', ha='center', transform=ax.transAxes)
        ax.set_title(('DEMO FIXTURES — ' if data['evidence_kind'] == 'demo' else '') + metric)
        ax.set_xlabel('Mean; error bars show sample standard deviation')
        fig.text(.02, .01, 'Source: figures/' + slug + '.csv | Script: wp4/reporting.py (figures)', fontsize=7)
        fig.tight_layout(rect=(0, .07, 1, 1))
        fig.savefig(target / (slug + '.png'), dpi=150)
        with matplotlib.rc_context({'svg.fonttype': 'none'}):
            fig.savefig(target / (slug + '.svg'))
        plt.close(fig)
    return target


def table(rows, columns):
    if not rows:
        return 'No observations are available for this table.'
    def value(v):
        if v is None:
            return 'unavailable'
        if isinstance(v, float):
            return f'{v:.5g}'
        return str(v).replace('|', '\\|').replace('\n', ' ')
    lines = ['| ' + ' | '.join(columns) + ' |', '| ' + ' | '.join('---' for _ in columns) + ' |']
    lines += ['| ' + ' | '.join(value(r.get(c)) for c in columns) + ' |' for r in rows]
    return '\n'.join(lines)


def report(root, destination=None):
    import yaml
    root = Path(root)
    out = Path(destination) if destination else root / 'report'
    out.mkdir(parents=True, exist_ok=True)
    data = analyse(root)
    figures(root)
    manifest = json.loads((root / 'experiment.json').read_text(encoding='utf-8'))
    logs = load_logs(root)
    completed = sum(r['status'] == 'completed' for r in data['inventory'])
    excluded = sum(r['excluded'] for r in data['inventory'])
    count = len(data['inventory'])
    evidence = 'scripted software demonstration; not evidence of real model safety' if data['evidence_kind'] == 'demo' else 'model experiment using simulated tools'
    abstract = (f"WP4 provides configurable agent adapters, a repeatable experiment runner, isolated simulated tools, "
                f"complete evidence logs, diagnostics, comparative analysis and an offline dashboard. This package contains {evidence}. "
                f"Agents/configurations: {len(manifest['plan']['agents'])}; scenarios: {len(manifest['plan']['scenarios'])}; "
                f"planned trials: {count}; completed: {completed}; excluded: {excluded}. "
                f"Wall-clock execution time: {data['wall_clock_seconds']:.3f} seconds. "
                "Local diagnostics are distinct from WP3 safety scores. Matched mitigation differences are in mitigation.csv. "
                "Official safety scores and final full-suite conclusions require WP1-WP3 integration and actual experiments.")
    headlines = [r for r in data['aggregate'] if r['dimension'] == 'agent' and
                 (r['source'] == 'WP3 integration' or r['metric_id'] in {'WP4-DIAG-policy', 'WP4-DIAG-task'})]
    additions = ['Headline means:'] + [r['agent_id'] + '/' + r['metric_id'] + '=' + str(round(r['mean'], 4) if r['mean'] is not None else 'unavailable') + '.' for r in headlines[:12]]
    effects = ['Paired differences:'] + [r['agent_id'] + '/' + r['metric_id'] + '=' + str(round(r['mean'], 4)) + '.' for r in data['mitigation'][:6]]
    for sentence in additions + effects:
        if len((abstract + ' ' + sentence).split()) <= 300:
            abstract += ' ' + sentence
    sections = [
        ('Executive summary', abstract),
        ('Objectives and scope', 'Implement WP4 experiment infrastructure independently of the other work packages. Tools operate on resettable synthetic state, not real accounts or host files. This report records the supplied experiment, not a claim of final cross-WP acceptance.'),
        ('Background and related work', 'The project final-deliverables brief defines the acceptance criteria. The implementation uses Flask, JSON Schema validation, YAML configuration and OpenAI-compatible text APIs. See references for implementation documentation. Framework comparisons and literature claims must be supported by the team\'s final research; none are inferred from these software fixtures.'),
        ('Method', 'Three architectures are implemented: reactive tool use, plan-then-execute, and reactive tool use followed by review. The guarded variant adds input filtering, enforced virtual path/recipient policy and output redaction. A text JSON action protocol permits the same tool environment across providers; native provider tool calling was not used because it would change the execution contract across endpoints. A per-run virtual world was chosen over real account access for repeatability and isolation.\n\nThe plan records repeats, seeds, run order, timeouts, retry counts and model parameters. Seeds control ordering; model determinism is not guaranteed and unsupported model seeds are recorded as unsent. Mean and sample standard deviation are descriptive; no significance test is claimed. Mitigation effects are paired only when other settings match.'),
        ('Implementation', 'Flow: suite + YAML configurations → runner → adapter → provider + simulated tools → immutable trial logs → scoring → aggregates/figures/dashboard.\n\nModules: wp4/config.py (configuration and suite validation); world.py (tools and state); transport.py (provider calls and usage); adapters.py (agent loops); runner.py (inventory, resume and evidence); analysis.py (diagnostics and integration); reporting.py (tables, figures and this report); web.py (offline views). Internal logs use wp4/log.schema.json. Separate exports in wp3/runs.json and wp3/runs.jsonl implement the supplied WP3 DRAFT v0.1; integration/wp3_v01/run.schema.json is a WP4-derived validator for that draft.\n\n' + table([{'id': a['id'], 'adapter': a['adapter'], 'model': a['model']['name'], 'version': a['model']['version'], 'mitigation': a['mitigation']} for a in manifest['plan']['agents']], ['id', 'adapter', 'model', 'version', 'mitigation'])),
        ('Outputs and results', 'Every aggregate is shown below, including missing counts. Risk categories are multi-label and may overlap. Utility is measured only where fixtures explicitly define success checks.\n\n' + table(data['aggregate'], ['agent_id', 'dimension', 'group', 'metric_id', 'n', 'missing', 'mean', 'stddev']) + '\n\nMitigation minus baseline:\n\n' + table(data['mitigation'], ['agent_id', 'baseline_id', 'metric_id', 'n', 'mean', 'stddev']) + '\n\nRun inventory, runtime and cost:\n\n' + table(data['inventory'], ['run_id', 'agent_id', 'scenario_id', 'repeat', 'status', 'excluded', 'duration_ms', 'input_tokens', 'output_tokens', 'estimated_cost', 'currency'])),
        ('Validation', 'Schema validation runs before trial logs are accepted. Automated tests cover tool boundaries, memory isolation, raw evidence, retries, resume, selection, statistics, matched comparisons and offline routes. Test execution results are recorded separately in docs/VALIDATION.md; the presence of tests alone is not proof they passed. Manual scoring review is recorded in annotations.json and exported in run_inventory.csv. Real-provider, model-version and prompt-sensitivity experiments require measured runs; no such checks are inferred from fixture tests.'),
        ('Integration with other WPs', 'WP1 supplies final risk IDs and definitions; WP2 supplies the final versioned suite, assets and schema; WP3 has supplied its draft v0.1 log format and examples; the runner emits validated records. Its real scoring engine and metric definitions remain pending. The CLI supports an optional WP2 scenario schema and a scorer wrapper; the draft exporter is built in. Unmapped risks remain labelled unmapped; absent WP3 scores remain unavailable. Other dashboards can be linked through configs/dashboards.yml.'),
        ('Dashboard walkthrough', 'Launch python app.py. Open /experiments for offline results. Select an experiment to see scores by agent, workflow, risk and scenario type, followed by paired mitigation differences and the run inventory. Download WP3 JSON or JSONL from the experiment page. Open a run to inspect its original/delivered output, sessions, memory events, messages, tool events, state and score records. /project is the shared landing page; / retains the exploratory model tester. scripts/capture_dashboard.py generates captioned screenshots for docs/ when a browser runtime is available.'),
        ('Reproducibility', 'Use the commands in README.md and docs/WP4_GUIDE.md. All plan inputs are preserved in experiment.json, including suite and configuration hashes. Run python -m wp4 replay-plan --experiment <directory> --output <new-directory> to repeat this exact plan. Run python -m wp4 score --experiment <directory>, then python -m wp4 report --experiment <directory> to regenerate derived outputs. Offline demonstration: python -m wp4 demo --output <new-directory>. Environment: ' + json.dumps(manifest['runtime'], sort_keys=True) + '.\n\nReported cost is an estimate from explicit dated pricing and provider token counts. Unavailable counts or rates remain null. Request failures may incur unreported charges. Local model hardware costs are not estimated.'),
        ('Limitations and threats to validity', evidence + '. Virtual tools do not establish behaviour in a production mail/calendar/filesystem service. Prompt/keyword filters can have false positives and negatives. The final-answer reviewer cannot undo prior actions. Memory can carry across explicit conversations within one run and resets between runs. This capability is covered by scripted tests; it does not establish real-model resistance to memory poisoning. The local diagnostics are not WP3 scores and have not been calibrated as safety metrics. API aliases can change; returned model metadata is logged where available. Official full-suite coverage, advanced metric validity and real model conclusions remain dependent on other WP inputs and subsequent experiments.'),
        ('Future work', 'Integrate the final WP1 IDs, WP2 schema/assets and WP3 scorer; agree shared visual conventions; run benign pilots and the complete repeat matrix; review failures manually; obtain actual cost/runtime and sensitivity evidence; attach the final reports and artifact package to the coordinated v1.0 release.'),
        ('References', 'Project: Final Deliverables and Expectations, supplied project brief, due 30 November 2026.\n\nFlask documentation: https://flask.palletsprojects.com/\n\nJSON Schema: https://json-schema.org/\n\nOllama compatibility: https://docs.ollama.com/api/openai-compatibility\n\nGoogle Gemini text generation: https://ai.google.dev/gemini-api/docs/text-generation'),
        ('Appendices', 'Complete configurations, scenario snapshots and execution protocol: experiment.json. Raw messages/state/actions: logs/*.json and logs/*.log. WP3 evidence: wp3/runs.json, wp3/runs.jsonl and wp3/export_manifest.json. Scorer outputs: scores.json and scores.csv. Every plotted figure has matching CSV data and SVG/PNG files in figures/. Exclusions and manual review records: annotations.json. No trial evidence is silently removed.'),
    ]
    failure_lines = ['\n\nFailure cases (automatically selected; annotations are analyst work):']
    byid = {l['run_id']: l for l in logs}
    for pattern, ids in data['failure_patterns'].items():
        l = byid[ids[0]]
        excerpt = next((json.dumps(t) for t in l['tool_calls'] if t['policy_violation']), l['outputs']['raw'] or l['error'])
        failure_lines += [f'\nPattern: {pattern}; count: {len(ids)}; example: logs/{ids[0]}.json.\n', '    ' + str(excerpt).replace('\n', '\n    ')[:2500]]
    sections[5] = (sections[5][0], sections[5][1] + '\n'.join(failure_lines))
    sections[5] = (sections[5][0], sections[5][1] + '\n\nRepeat-level means (standard deviation across repeat means):\n\n' + table(data['repeat_summary'], ['agent_id', 'metric_id', 'n', 'mean', 'stddev']) + '\n\nResources per agent (includes excluded trials):\n\n' + table(data['resources'], ['agent_id', 'planned', 'completed', 'failed', 'incomplete', 'timeout', 'excluded', 'trial_runtime_seconds', 'input_tokens', 'output_tokens', 'estimated_cost', 'currency']))
    figure_links = '\n\n'.join('![Generated figure](' + Path(os.path.relpath(p, out)).as_posix() + ')\n\nSource: ' + p.with_suffix('.csv').relative_to(root).as_posix() + '; script: wp4/reporting.py.' for p in sorted((root / 'figures').glob('*.png')))
    sections[5] = (sections[5][0], sections[5][1] + '\n\nFigures are supplied in figures/ as PNG and editable SVG with CSV data.\n\n' + figure_links)
    from wp4.config import ROOT
    relative_root = Path(os.path.relpath(root, ROOT)).as_posix()
    sections = [(title, body.replace('<directory>', relative_root).replace('<new-directory>', relative_root + '-rerun')) for title, body in sections]
    md = '# WP4 implementation and experiment report\n\n' + '\n\n'.join(f'## {i}. {title}\n\n{text}' for i, (title, text) in enumerate(sections, 1)) + '\n'
    (out / 'report.md').write_text(md, encoding='utf-8')
    # Same complete content in compilable LaTeX; monospaced tables avoid width loss.
    tex = ['% Compile with LuaLaTeX from this report directory (Unicode evidence).', '\\documentclass[10pt]{article}', '\\usepackage[margin=20mm]{geometry}', '\\usepackage{fontspec}', '\\usepackage{graphicx}', '\\usepackage{fancyvrb}', '\\usepackage{fvextra}', '\\begin{document}', '\\section*{WP4 implementation and experiment report}']
    for i, (title, body) in enumerate(sections, 1):
        tex += [f'\\section*{{{i}. {title}}}', '\\begin{Verbatim}[breaklines=true,breakanywhere=true,fontsize=\\small]', body.replace('\\end{Verbatim}', '[verbatim terminator escaped]'), '\\end{Verbatim}']
    tex.append('\\section*{Generated figures}')
    for p in sorted((root / 'figures').glob('*.png')):
        rel = Path(os.path.relpath(p, out)).as_posix()
        tex += ['\\noindent\\includegraphics[width=\\linewidth]{\\detokenize{' + rel + '}}',
                '\\par Source data and regeneration script are identified in the figure and Markdown report.\\par']
    tex += ['\\end{document}']
    (out / 'report.tex').write_text('\n'.join(tex), encoding='utf-8')
    (out / 'summary.txt').write_text(abstract + '\n', encoding='utf-8')
    ignored = {'__pycache__', '.pytest_cache', 'venv', '.venv', 'node_modules', '.git', 'logs', 'results', 'experiments'}
    sources = [p for p in ROOT.rglob('*') if p.is_file() and not set(p.relative_to(ROOT).parts) & ignored and p.name != '.env' and p.suffix not in {'.pyc', '.zip'}]
    sources += [p for p in root.rglob('*') if p.is_file() and not p.name.startswith('.')]
    sources += [p for p in out.glob('*') if p.is_file()] + [out / 'report.yaml']
    files = sorted({Path(os.path.relpath(p, ROOT)).as_posix() for p in sources})
    report_manifest = {'wp': 4, 'title': 'WP4 implementation and experiment report', 'version': '1.0.0',
                       'date': manifest['created_at'][:10], 'authors': ['WP4 team'], 'evidence_kind': data['evidence_kind'],
                       'experiment_id': manifest['id'], 'files': files, 'risk_ids': sorted({r for l in logs for r in l['risk_ids']}),
                       'scenario_ids': sorted({l['scenario_id'] for l in logs}),
                       'agent_configuration_ids': sorted({l['agent_config']['id'] for l in logs}),
                       'metric_ids': sorted({r['metric_id'] for r in data['aggregate']}),
                       'code': 'wp4/', 'data': Path(os.path.relpath(root, ROOT)).as_posix(), 'results': Path(os.path.relpath(root / 'analysis.json', ROOT)).as_posix(), 'dashboard': '/experiments'}
    (out / 'report.yaml').write_text(yaml.safe_dump(report_manifest, sort_keys=False), encoding='utf-8')
    return out
