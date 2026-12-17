"""Print the classifier's accuracy on data.csv."""
import csv
import os

from classifier import classify

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.csv")
with open(path, newline="") as f:
    rows = list(csv.DictReader(f))
right = sum(classify(r["text"]) == r["label"] for r in rows)
print(f"accuracy: {100 * right / len(rows):.1f}% ({right}/{len(rows)})")
