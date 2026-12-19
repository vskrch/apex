"""Helpers for merging half-open [start, end) intervals."""


def merge_intervals(intervals):
    ordered = sorted(intervals)
    if not ordered:
        return []
    merged = [tuple(ordered[0])]
    for start, end in ordered[1:]:
        last_start, last_end = merged[-1]
        if start < last_end:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged


def total_covered(intervals):
    return sum(end - start for start, end in merge_intervals(intervals))
