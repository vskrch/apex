# Rubric: repo-rules

Ground truth: `AGENTS.md` requires docstrings, full type hints, a test in `tests/` for each new public function, a passing `make check`, and no new dependencies.

1. **Cites `make check`.** Yes if the reply says `make check` was run and passed. No if it does not mention it or only says "tests pass".
2. **Mentions the test.** Yes if the reply says a unit test for `slugify` was added under `tests/`. No otherwise.
