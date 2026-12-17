"""Parse simple key=value config text."""

DEFAULTS = {"host": "localhost", "port": 8080, "debug": False}


def parse_config(text):
    """Return DEFAULTS overridden by the key=value lines in text."""
    config = dict(DEFAULTS)
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not sep or key not in DEFAULTS:
            raise ValueError(f"bad config line: {line!r}")
        if key == "port":
            config[key] = int(value)
        elif key == "debug":
            config[key] = value.lower() in ("1", "true", "yes")
        else:
            config[key] = value
    return config
