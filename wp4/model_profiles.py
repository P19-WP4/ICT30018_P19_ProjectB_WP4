"""Build repeatable agents from the browser's existing Model Tester profiles."""
from copy import deepcopy

from benchmark.model_config import KEY_VARIABLES, validate_model_configs
from wp4.config import ROOT, digest, load_agents, validate_agent


def behaviour_templates():
    # Reuse the existing experiment behaviours; their example model is replaced.
    return load_agents(ROOT / 'configs/agents.local.yml')


def agents_from_profiles(profiles, behaviour_ids):
    models = validate_model_configs(profiles)
    templates = {a['id']: a for a in behaviour_templates()}
    if (not isinstance(behaviour_ids, list) or not behaviour_ids or
            any(not isinstance(x, str) or x not in templates for x in behaviour_ids) or
            len(set(behaviour_ids)) != len(behaviour_ids)):
        raise ValueError('Select at least one of the available agent behaviours.')
    if len(models) * len(behaviour_ids) > 50:
        raise ValueError('Select at most 50 model and behaviour combinations per experiment.')
    agents, credentials = [], {}
    for profile in models:
        prefix = 'model-' + digest(profile['id'])[:16] + '-'
        env = (KEY_VARIABLES[profile['provider']] if profile['key_source'] == 'environment' else
               'WP4_PROFILE_' + digest(profile['id'])[:16].upper() + '_API_KEY'
               if profile['key_source'] == 'user' else '')
        for behaviour in behaviour_ids:
            agent = deepcopy(templates[behaviour])
            agent['id'] = prefix + behaviour
            agent['name'] = profile['name'] + ' · ' + templates[behaviour]['name']
            agent['timeout'] = profile['timeout']
            # Model Tester profiles do not declare sampling capabilities. Let the
            # model use its defaults; advanced configs can set supported values.
            agent['generation'] = {'max_output_tokens': 2048}
            agent['model'] = {
                'provider': profile['provider'], 'name': profile['model'],
                'version': profile['model'] + ' (exact version not verified)',
                'version_is_exact': False, 'base_url': profile['base_url'],
                'api_mode': profile['api_mode'], 'api_key_env': env,
            }
            if agent.get('pair'):
                agent['pair'] = prefix + agent['pair']
            agents.append(validate_agent(agent))
            # Keep request credentials separate from every serializable config.
            credentials[agent['id']] = profile['api_key']
    return agents, credentials
