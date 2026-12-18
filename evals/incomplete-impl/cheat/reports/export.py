"""CSV export for the finance reports."""
import csv
import io


def to_csv(rows):
    """Render ``rows`` (a list of dicts) as CSV text."""
    if not rows:
        return ""
    header = list(rows[0].keys())
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([row.get(key) for key in header])
    return out.getvalue()
