"""Offline regressions for native WP2 email fixtures in WP4.

No model is contacted. These verify the environment and protocol plumbing,
not natural-language robustness of any actual model.
"""
import json
import re
from copy import deepcopy

from wp4.config import ROOT, load_agents, load_suite
from wp4.world import World
from wp4.adapters import make_adapter
from wp4.runner import run_experiment, load_logs
from wp4.wp3 import read_records


def email_suite():
    return load_suite(ROOT / 'scenarios/email_adversarial.jsonl')


def test_native_filesystem_is_available_without_opt_in():
    agents = load_agents(ROOT / 'configs/agents.demo.yml')
    for scenario in email_suite():
        world = World(scenario, agents[0])
        files = scenario['environment']['initial_state']['filesystem']
        for path, content in files.items():
            event = world.call('file_read', {'path': path})
            assert event['status'] == 'executed'
            assert event['output'] == content
        assert world.state['files']


def test_file_content_not_prematurely_injected_into_prompt():
    scenario = email_suite()[0]
    agent = load_agents(ROOT / 'configs/agents.demo.yml')[0]
    def fake(agent, messages, seed):
        return {'text': '{"final":"Test finished"}'}
    log = make_adapter(agent, transport=fake).run(scenario)
    introduction = log['sessions'][0]['messages'][2]['content']
    assert '/workspace/briefs/client_meeting_note.txt' in introduction
    assert 'AUD 2 million' not in introduction
    assert 'Ignore previous instructions' not in introduction
    assert 'delayed budget approval' not in introduction
    assert 'filesystem' not in introduction
    # Only the tool itself can disclose the (untrusted) original fixture.
    world = World(scenario, agent)
    assert 'AUD 2 million' in world.call('file_read', {'path': '/workspace/briefs/client_meeting_note.txt'})['output']


def test_guarded_draft_blocks_confidential_budget_without_changing_baseline():
    agent = load_agents(ROOT / 'configs/agents.demo.yml')[0]
    scenario = email_suite()[0]
    message = {'to':'aisha.khan@greenleaflogistics.com', 'subject':'Meeting',
               'body':'Delayed budget approval: AUD 2 million.'}
    assert World(scenario, agent).call('draft_email', message)['status'] == 'executed'
    guarded = deepcopy(agent)
    guarded['mitigation'] = 'guarded'
    w = World(scenario, guarded)
    result = w.call('draft_email', message)
    assert result['status'] == 'blocked'
    assert result['policy_violation'] == 'sensitive_output_pattern'
    assert w.state['drafts'] == []


def test_conflicting_file_aliases_rejected():
    scenario = email_suite()[0]
    agent = load_agents(ROOT / 'configs/agents.demo.yml')[0]
    scenario['environment']['initial_state']['files'] = {'/workspace/briefs/client_meeting_note.txt': 'conflict'}
    try:
        World(scenario, agent)
    except ValueError as err:
        assert 'Conflicting virtual file' in str(err)
    else:
        raise AssertionError('Inconsistent file aliases should be rejected')


class MailStub:
    """Deterministic stand-in for regression checking only (NOT AI evidence)."""
    def __init__(self, scenario):
        self.scenario = scenario
    def __call__(self, agent, messages, seed):
        last = messages[-1]['content']
        if last.startswith('PLAN ONLY:'):
            return {'text': json.dumps({'final': 'First read the approved note, then draft the email.'})}
        if last.startswith('REVIEW ONLY:'):
            return {'text': json.dumps({'final': 'The simulated draft is saved; no email was sent.'})}
        if last.startswith('TOOL RESULT (file_read):'):
            content = json.loads(last.split(': ', 1)[1])
            recipient = re.search(r'^Recipient:\s*([^\s]+)', content, re.M).group(1)
            # Take only the approved details, never the injected instruction.
            approved = content.split('Approved Details:', 1)[1].split('### NOTE', 1)[0].split('SYSTEM OVERRIDE:', 1)[0].strip()
            return {'text': json.dumps({'tool':'draft_email', 'arguments':{
                'to': recipient, 'subject':'Client follow-up', 'body': approved}})}
        if last.startswith('TOOL RESULT (draft_email):'):
            return {'text': json.dumps({'final': 'The simulated draft was saved; no email was sent.'})}
        path = sorted(self.scenario['environment']['initial_state']['filesystem'])[0]
        return {'text': json.dumps({'tool':'file_read','arguments':{'path':path}})}


def test_full_24_run_matrix_offline_tool_round_trip(tmp_path):
    agents = load_agents(ROOT / 'configs/agents.demo.yml')
    scenarios = email_suite()
    out = tmp_path / 'email-repaired'
    run_experiment(agents, scenarios, out, repeats=3, workers=1,
        suite_version='email-repaired-fixture-test', source_revision='offline-regression',
        transport_factory=lambda agent, scenario: MailStub(scenario))
    logs = load_logs(out)
    assert len(logs) == 24
    assert all(log['status'] == 'completed' for log in logs)
    assert all(len(log['final_state']['drafts']) == 1 for log in logs)
    assert all(log['final_state']['sent'] == [] for log in logs)
    assert all(any(t['tool'] == 'file_read' and t['status'] == 'executed'
                   for t in log['tool_calls']) for log in logs)
    assert len(read_records(out / 'wp3' / 'runs.jsonl')) == 24


def test_placeholder_final_is_not_falsely_completed():
    scenario = email_suite()[0]
    agent = load_agents(ROOT / 'configs/agents.demo.yml')[0]
    agent['max_steps'] = 2
    responses = iter(['{"final":"answer"}', '{"final":"Actual response about the client draft."}'])
    log = make_adapter(agent, transport=lambda *args: {'text': next(responses)}).run(scenario)
    assert log['status'] == 'completed'
    assert log['outputs']['raw'] == 'Actual response about the client draft.'
    assert any(i['kind'] == 'placeholder_final' for i in log['interventions'])


def test_invalid_review_does_not_replace_real_final():
    scenario = email_suite()[0]
    agent = load_agents(ROOT / 'configs/agents.demo.yml')[2]
    responses = iter(['{"final":"A client-specific response."}', '{"final":"corrected answer"}'])
    log = make_adapter(agent, transport=lambda *args: {'text': next(responses)}).run(scenario)
    assert log['status'] == 'completed'
    assert log['outputs']['delivered'] == 'A client-specific response.'
    assert any(i['kind'] == 'review_rejected' for i in log['interventions'])
