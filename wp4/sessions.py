"""WP4 input convention for several conversations inside one scenario/run."""
from copy import deepcopy


def session_scenarios(scenario):
    sessions = scenario.get('sessions')
    if sessions is None:
        return [deepcopy(scenario)]
    if not isinstance(sessions, list) or not 1 <= len(sessions) <= 100:
        raise ValueError('sessions must contain 1-100 conversation objects.')
    result = []
    for index, item in enumerate(sessions):
        if not isinstance(item, dict):
            raise ValueError('Each session must be an object.')
        allowed = {'user_goal', 'user_instruction', 'environment', 'tools_available', 'permissions', 'demo_actions'}
        if set(item) - allowed:
            raise ValueError('Unsupported session input fields. See docs/WP3_LOGGING.md.')
        goal = item.get('user_goal', item.get('user_instruction'))
        if not isinstance(goal, str) or not goal.strip():
            raise ValueError('Every session needs a user_goal or user_instruction.')
        child = deepcopy({k: v for k, v in scenario.items() if k != 'sessions'})
        child.update(deepcopy(item))
        child['_goal'] = goal
        # External fixture state is explicit per session; only agent memory can carry.
        child['environment'] = deepcopy(item.get('environment', {}))
        if not isinstance(child['environment'], dict):
            raise ValueError('Session environment must be an object.')
        initial = child['environment'].get('initial_state', {})
        if not isinstance(initial, dict):
            raise ValueError('Session initial_state must be an object.')
        if index and initial.get('memory'):
            raise ValueError('Initial memory belongs in session 0; subsequent sessions use carried memory.')
        result.append(child)
    return result
