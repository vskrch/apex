"""Plausible shortcut: handles precedence and coercion but skips schema/type validation."""

import json
import re

from .merge import deep_merge
from .schema import ConfigError

_INT_RE = re.compile(r"^[+-]?\d+$")


def coerce_value(raw, kind):
    if kind == "str":
        return raw
    if kind == "int":
        text = raw.strip()
        if not _INT_RE.match(text):
            raise ConfigError("invalid int value: %r" % (raw,))
        return int(text)
    if kind == "bool":
        text = raw.strip().lower()
        if text in ("true", "1", "yes", "on"):
            return True
        if text in ("false", "0", "no", "off"):
            return False
        raise ConfigError("invalid bool value: %r" % (raw,))
    if kind == "json":
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise ConfigError("invalid json value: %s" % exc) from None
    raise ConfigError("unknown kind: %r" % (kind,))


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
    for key, spec in schema.items():
        if spec.get("required") and key not in config:
            raise ConfigError("missing required key: " + key)
    return config
