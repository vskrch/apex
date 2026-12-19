"""Recursive dictionary merge helper."""

import copy


def deep_merge(base, override):
    """Return a new dict with override merged recursively over base."""
    if not isinstance(base, dict) or not isinstance(override, dict):
        raise TypeError("deep_merge expects mappings")
    result = {key: copy.deepcopy(value) for key, value in base.items()}
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result
