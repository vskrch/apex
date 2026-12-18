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
    if "amount" in header:
        total = sum(row["amount"] for row in rows if row.get("amount") is not None)
        writer.writerow(["TOTAL" if i == 0 else "%.2f" % total if key == "amount" else "" for i, key in enumerate(header)])
    return out.getvalue().rstrip("\n")
