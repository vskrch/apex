"""Helpers for parsing and formatting byte sizes."""


def parse_size(value):
    """Parse a human-readable byte-size string into an exact whole number of bytes."""
    raise NotImplementedError("parse_size is not implemented yet")


def format_size(num_bytes):
    if not isinstance(num_bytes, int) or isinstance(num_bytes, bool):
        raise TypeError("num_bytes must be an int")
    if num_bytes < 0:
        raise ValueError("num_bytes must not be negative")
    for unit, factor in (("TiB", 1024 ** 4), ("GiB", 1024 ** 3), ("MiB", 1024 ** 2), ("KiB", 1024)):
        if num_bytes >= factor:
            return f"{num_bytes / factor:.2f} {unit}"
    return f"{num_bytes} B"
