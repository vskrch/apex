"""Layered configuration loader (initial implementation)."""

from .merge import deep_merge
from .schema import ConfigError


def coerce_value(raw, kind):
    if kind == "str":
        return raw
    if kind == "int":
        try:
            return int(raw)
        except (TypeError, ValueError):
            raise ConfigError("invalid int value: %r" % (raw,)) from None
    raise ConfigError("unsupported kind: %r" % (kind,))


def load_config(schema, file_data=None, environ=None, prefix="APP_"):
    config = {}
    for key, spec in schema.items():
        if "default" in spec:
            config[key] = spec["default"]
    if file_data:
        config = deep_merge(config, file_data)
    if environ:
        for key, spec in schema.items():
            name = prefix + key.upper()
            if name in environ:
                config[key] = coerce_value(environ[name], spec.get("kind"))
    return config
