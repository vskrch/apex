`intervals.merge_intervals` is merging overlapping intervals, but our booking reports show adjacent slots as separate blocks, and empty or reversed ranges leak into totals.

Fix the interval helpers in `intervals.py`. The public behaviour should be:

- An interval is a pair `(start, end)` of numbers (`int` or `float`, never `bool`) representing the half-open range `[start, end)`.
- `merge_intervals(intervals)` returns a new list of `(start, end)` tuples sorted by start, where overlapping or touching intervals are merged (for example `(1, 3)` and `(3, 5)` merge to `(1, 5)`).
- Drop empty or reversed intervals (`start >= end`) before merging.
- Do not mutate the input sequence (it may be a list of tuples, a tuple of tuples, or a list of two-item lists).
- If any item is not a two-item pair of numbers, raise `ValueError`.
- `total_covered(intervals)` returns the total length covered after merging, as a number (`0` for empty input, and `0` when no non-empty intervals remain).
- Keep `total_covered` consistent with `merge_intervals`.
