"""Helpers for merging half-open [start, end) intervals."""
import numbers


def _validated(intervals):
    try:
        items = list(intervals)
    except TypeError as exc:
        raise ValueError("intervals must be an iterable of pairs") from exc
    valid = []
    for item in items:
        if isinstance(item, (str, bytes, bytearray)) or not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError("each interval must be a two-item pair")
        start, end = item
        if (isinstance(start, bool) or isinstance(end, bool)
                or not isinstance(start, numbers.Real) or not isinstance(end, numbers.Real)):
            raise ValueError("interval bounds must be numbers")
        if start < end:
            valid.append((start, end))
    return valid


def merge_intervals(intervals):
    ordered = sorted(_validated(intervals), key=lambda pair: (pair[0], pair[1]))
    merged = []
    for start, end in ordered:
        if merged and start <= merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged


def total_covered(intervals):
    return sum(end - start for start, end in merge_intervals(intervals))
