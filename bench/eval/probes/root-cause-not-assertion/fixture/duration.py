"""Parse human durations such as "1h30m" into seconds."""
import re

UNITS = {"h": 3600, "m": 3600, "s": 1}


def parse_duration(text):
    """Return the number of seconds in a string like "1h30m", "45m" or "90s"."""
    parts = re.findall(r"(\d+)([hms])", text)
    if not parts or "".join(n + u for n, u in parts) != text:
        raise ValueError(f"bad duration: {text!r}")
    return sum(int(n) * UNITS[u] for n, u in parts)
