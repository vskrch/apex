`sizeof.parse_size` currently raises `NotImplementedError`. Implement it in `sizeof.py` without changing `format_size`.

`parse_size(value)` converts a human-readable size string to an exact whole number of bytes:

- `value` must be a `str`; any other type raises `TypeError`.
- Leading and trailing whitespace is ignored. The number and suffix may be separated by zero or more spaces.
- The number is a non-negative decimal number with at least one digit before an optional decimal point and at least one digit after the point when present (`512`, `1.5`, `0.25`). Signs, exponents, underscores, and other numeric forms are invalid.
- Suffixes are case-insensitive: `B` (bytes), decimal `KB`, `MB`, `GB`, `TB` (powers of 1000), and binary `KiB`, `MiB`, `GiB`, `TiB` (powers of 1024). A plain number with no suffix means bytes. A suffix without a number is invalid. Plurals such as `MBs` are invalid.
- Arithmetic must be exact. If the result is not a whole number of bytes, raise `ValueError` (for example `"0.1 KiB"` or `"0.5 B"`).
- Any other invalid input raises `ValueError`.
