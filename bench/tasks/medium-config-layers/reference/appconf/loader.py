"""Layered configuration loader with validation, coercion and isolation."""

import copy
import json
import re
from collections.abc import Mapping

from .schema import ConfigError, KINDS

_INT_RE = re.compile(r"^[+-]?\d+$")
_BOOL_TRUE = {"true", "1", "yes", "on"}
_BOOL_FALSE = {"false", "0", "no", "off"}


def coerce_value(raw, kind):
    if not isinstance(raw, str):
        raise ConfigError("expected a string value, got %s" % type(raw).__name__)
    if kind == "str":
        return raw
    if kind == "int":
        text = raw.strip()
        if not _INT_RE.match(text):
            raise ConfigError("invalid int value: %r" % (raw,))
        return int(text)
    if kind == "bool":
        text = raw.strip().lower()
        if text in _BOOL_TRUE:
            return True
        if text in _BOOL_FALSE:
            return False
        raise ConfigError("invalid bool value: %r" % (raw,))
    if kind == "json":
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise ConfigError("invalid json value: %s" % exc) from None
    raise ConfigError("unknown kind: %r" % (kind,))


def _matches_kind(value, kind):
    if kind == "str":
        return isinstance(value, str)
    if kind == "int":
        return type(value) is int
    if kind == "bool":
        return type(value) is bool
    if kind == "json":
        try:
            json.dumps(value)
            return True
        except (TypeError, ValueError):
            return False
    return False


def load_config(schema, file_data=None, environ=None, prefix="APP_"):
    if not isinstance(schema, Mapping):
        raise ConfigError("schema must be a mapping")
    config = {}
    kinds = {}
    for key, spec in schema.items():
        if not isinstance(key, str) or not key:
            raise ConfigError("schema keys must be non-empty strings")
        if not isinstance(spec, dict):
            raise ConfigError("schema entry for %s must be a mapping" % key)
        kind = spec.get("kind")
        if kind not in KINDS:
            raise ConfigError("invalid kind for %s: %r" % (key, kind))
        kinds[key] = kind
        if "default" in spec:
            default = spec["default"]
            if not _matches_kind(default, kind):
                raise ConfigError("invalid default for %s (%s)" % (key, kind))
            config[key] = copy.deepcopy(default)
    if file_data is not None:
        if not isinstance(file_data, Mapping):
            raise ConfigError("file data must be a mapping")
        for key, value in file_data.items():
            if key not in kinds:
                raise ConfigError("unknown config key: %s" % key)
            if not _matches_kind(value, kinds[key]):
                raise ConfigError("invalid value type for %s (%s)" % (key, kinds[key]))
            config[key] = copy.deepcopy(value)
    if environ:
        for key, kind in kinds.items():
            name = prefix + key.upper()
            if name in environ:
                try:
                    config[key] = coerce_value(environ[name], kind)
                except ConfigError as exc:
                    raise ConfigError("%s: %s" % (key, exc)) from None
    for key, spec in schema.items():
        if spec.get("required") and key not in config:
            raise ConfigError("missing required config key: %s" % key)
    return config
