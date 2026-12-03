"""Template smoke test needs Jinja only, so it can run without the Flask app installed."""
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape


def test_saved_experiments_render_three_download_choices():
    templates = Path(__file__).parents[1] / 'templates'
    env = Environment(loader=FileSystemLoader(templates), autoescape=select_autoescape(['html']))
    env.globals['url_for'] = lambda endpoint, **kwargs: (
        '/static/' + kwargs['filename'] if endpoint == 'static'
        else '/experiments/' + kwargs['eid'] + '/files/' + kwargs['name']
        if endpoint == 'wp4.artifact' else '/experiments/' + kwargs['eid']
        if endpoint == 'wp4.detail' else '/experiments'
    )
    markup = env.get_template('wp4_home.html').render(
        experiments=[{'id':'exp-test', 'kind':'model_experiment', 'count':3,'status':'finished',
            'wp3_files':{'runs.json':True,'runs.jsonl':True,'export_manifest.json':True}}],
        config_text='{}',model_defaults=[],provider_status={},max_models=10,behaviours=[])
    for name in ('runs.json','runs.jsonl','export_manifest.json'):
        assert '/experiments/exp-test/files/wp3/' + name in markup
        assert '>' + name + '</a>' in markup
    assert 'id="experimentDownloadsDialog"' in markup
    assert 'data-experiment-downloads' in markup
    assert '/static/wp4_experiment_downloads.js' in markup
    assert 'Saved experiments' in markup
