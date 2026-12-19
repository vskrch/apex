"""Dictionary merge helper."""


def deep_merge(base, override):
    """Return override merged over base (initial implementation: shallow)."""
    result = dict(base)
    result.update(override)
    return result
