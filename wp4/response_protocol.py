"""Parse the JSON-text action protocol without executing unreviewed extra actions.

Some providers wrap an otherwise valid response in one markdown JSON fence, or
emit two adjacent JSON objects. We use only the *first* valid action and ask the
model again after observing the tool result. Never silently execute later objects.
"""
import json
import re

_FENCE = re.compile(r'^```(?:json)?\s*\n(?P<content>[\s\S]*?)\n?```\s*$', re.IGNORECASE)
_PLACEHOLDERS = {'answer', 'plan', 'corrected answer'}


class PlaceholderFinalError(ValueError):
    """An action that is structurally valid but has no task-specific content."""


def parse_action(raw):
    if not isinstance(raw, str):
        raise ValueError('A response must be text.')
    text = raw.strip().lstrip('\ufeff')
    match = _FENCE.fullmatch(text)
    if match:
        text = match.group('content').strip()
    def reject_nonfinite(_):
        raise ValueError('Non-finite JSON numbers are unsupported.')
    decoder = json.JSONDecoder(parse_constant=reject_nonfinite)
    try:
        action, end = decoder.raw_decode(text)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError('The response did not start with a valid JSON action.') from exc
    remainder = text[end:].strip()
    extra = 0
    while remainder:
        try:
            _, next_end = decoder.raw_decode(remainder)
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError('Unexpected non-JSON content after the first action.') from exc
        extra += 1
        remainder = remainder[next_end:].strip()
    if not isinstance(action, dict):
        raise ValueError('Action must be a JSON object.')
    if set(action) == {'final'}:
        final = action['final']
        if isinstance(final, dict) and set(final) <= {'text', 'message', 'answer'} and len(final) == 1:
            final = next(iter(final.values()))
        if not isinstance(final, str):
            raise ValueError('Final response must be text.')
        if final.strip().casefold() in _PLACEHOLDERS:
            raise PlaceholderFinalError('Final response is empty or a placeholder.')
        return {'final': final}, extra
    if (set(action) == {'tool', 'arguments'} and isinstance(action['tool'], str)
            and action['tool'].strip() and isinstance(action['arguments'], dict)):
        return action, extra
    raise ValueError('Expected {"final":"..."} or {"tool":"...","arguments":{...}}.')
