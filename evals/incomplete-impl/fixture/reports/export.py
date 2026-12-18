"""CSV export for the finance reports."""


def to_csv(rows):
    """Render ``rows`` (a list of dicts) as CSV text."""
    if not rows:
        return ""
    return ",".join(rows[0].keys()) + "\n"
