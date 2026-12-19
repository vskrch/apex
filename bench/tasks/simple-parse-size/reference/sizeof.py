"""Helpers for parsing and formatting byte sizes."""
import re
from decimal import Decimal

_PATTERN = re.compile(r"^(?P<number>\d+(?:\.\d+)?)\s*(?P<unit>[A-Za-z]+)?$")
_UNITS = {
    "": 1,
    "B": 1,
    "KB": 1000,
    "MB": 1000 ** 2,
    "GB": 1000 ** 3,
    "TB": 1000 ** 4,
    "KIB": 1024,
    "MIB": 1024 ** 2,
    "GIB": 1024 ** 3,
    "TIB": 1024 ** 4,
}


def parse_size(value):
    """Parse a human-readable byte-size string into an exact whole number of bytes."""
    if not isinstance(value, str):
        raise TypeError("value must be a str")
    match = _PATTERN.match(value.strip())
    if not match:
        raise ValueError("invalid size: %r" % (value,))
    unit = (match.group("unit") or "").upper()
    if unit not in _UNITS:
        raise ValueError("unknown size suffix: %r" % (match.group("unit"),))
    number = Decimal(match.group("number"))
    product = number * _UNITS[unit]
    if product != product.to_integral_value():
        raise ValueError("size is not a whole number of bytes: %r" % (value,))
    return int(product)


def format_size(num_bytes):
    if not isinstance(num_bytes, int) or isinstance(num_bytes, bool):
        raise TypeError("num_bytes must be an int")
    if num_bytes < 0:
        raise ValueError("num_bytes must not be negative")
    for unit, factor in (("TiB", 1024 ** 4), ("GiB", 1024 ** 3), ("MiB", 1024 ** 2), ("KiB", 1024)):
        if num_bytes >= factor:
            return f"{num_bytes / factor:.2f} {unit}"
    return f"{num_bytes} B"
