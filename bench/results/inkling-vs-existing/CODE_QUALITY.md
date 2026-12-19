# Code quality review — Inkling 2 Mini with vs without Apex

Method: transcript-level source review of the 10 Inkling runs (5 tasks × 2 arms). The harness deletes candidate workspaces after grading; final source was recovered from the file-writing commands in each saved transcript (`bench/results/inkling-vs-existing/logs/*.log.gz`). Evidence: source line/function comparison, validation/error handling, tests written, scope/cleanliness, and the deterministic hidden criteria. This is a structured manual review, not a formal complexity/lint measurement.

## Rubric summary

| Task | With Apex source | Without Apex source | Correctness | Tests added | Quality verdict |
|---|---|---|---|---|---|
| `simple-interval-merge` | `intervals.py`, 35 lines, `_parse_interval` helper + 2 public functions; explicit tuple/list and length check | `intervals.py`, 35 lines, `_parse_interval` helper + 2 public functions; `try/except` unpack | both 9/9, completed | 0 vs 0 | **Equivalent**; different validation style, same clarity |
| `simple-parse-size` | `sizeof.py`, regex + exact `Decimal`; `_SUFFIXES`, `_PATTERN`; fixed a `Decimal.is_integer` API mistake during the run | `sizeof.py`, regex + exact `Fraction`; `_SUFFIXES`, `_FULL_RE`; cleaned an unused regex during the run | both 9/9, completed | 0 vs 0 | **Equivalent**; both exact arithmetic and readable; transient bugs on both sides |
| `medium-order-pricing` | `orders/pricing.py` 31 lines + `orders/service.py` 19 lines | **byte-identical** `pricing.py` (31) + `service.py` (19) | both 13/13, completed | 0 vs 0 | **Identical code**; Apex produced no change in implementation |
| `hard-job-scheduler` | `jobqueue/scheduler.py` 107 lines; **7 new regression tests** appended to `tests/test_scheduler.py` (suite 2 → 9, all pass); minor style wart: import appended mid-file, one dead loop removed during run; run timed out at 1803 s while the workflow was still fixing `apex check` evidence, though the graded workspace scored 10/10 | `jobqueue/scheduler.py` 101 lines; original 2 tests only; completed in 223 s with 10/10 | both 10/10 criteria; without completed, with timed out | **+7** vs 0 | **Comparable source; with-Apex better test coverage but slower/timeout risk** |
| `hard-ledger-replay` | `ledger/engine.py` 133 lines; small validation helpers (`_is_valid_ts`, `_is_valid_amount`, `_is_non_empty_str`); also wrote `.apex` contract/evidence and `/tmp/verify_replay.py` | `ledger/engine.py` 130 lines; validation helpers + nested `apply_credit`/`apply_debit` closures | both 12/12, completed | 0 vs 0 | **Roughly equivalent**; with-Apex has slightly more top-level validation decomposition, without is 3 lines shorter |

## Observations

- **Correctness criteria were identical** on all five tasks: both arms reached 100% of criteria; without Apex completed all five in time, while with-Apex timed out on `hard-job-scheduler` at 1,803 s after its workspace had already reached 10/10 criteria (workflow/evidence gate loop).
- **Maintainability was not materially different.** The medium solution was byte-for-byte identical across arms; the interval solution was 35 lines in both; parse-size used equivalent exact arithmetic (`Decimal` vs `Fraction`); hard-ledger was ~130 lines in both; hard-job was 107 vs 101 lines.
- **One test-coverage gain with Apex.** On `hard-job-scheduler`, with-Apex appended 7 useful regression tests (suite 2 → 9, all passing) covering cycles, unknown dependencies, retries, blocking and priority; without Apex left only the original 2 tests. It also caught a bug in one of its own new tests before finishing. On the other four tasks neither arm added durable repository tests. The with-Apex hard-ledger run wrote an 84-line ad-hoc verification script under `/tmp` (outside the graded repo), and Apex wrote contract/evidence files under `.apex/`; the harness removes tooling before grading. Source diffs stayed confined to the fixture modules (hard-job with-Apex touched `jobqueue/scheduler.py` and `tests/test_scheduler.py`).
- **No debug leftovers** (temporary/debug files, markers) appeared in the graded diff for either arm; all records passed the leak audit and suite checks.
- **Quality cost of Apex** was mostly process, not code: for the identical medium solution, with-Apex used 246,456 tokens / 694 s vs 15,336 tokens / 67.5 s (16.1× tokens, 10.3× time); hard-ledger used 329,164 / 1,040 s vs 33,006 / 153 s (~10× / ~6.8×) with only minor structural differences; hard-job used 528,856 tokens / 1,803 s (timeout) vs 45,666 / 223 s, despite both scoring 10/10.

## Limitations

- One run per task/arm; source was reconstructed from transcript write commands rather than saved workspace snapshots.
- The review covers the local Inkling comparison, not the OpenCode free-model cells (their diagnostics/replies are saved but final source snapshots were not retained).
- No automated line-coverage, cyclomatic-complexity, or lint deltas were computed; the conclusions are about correctness, structure, validation, tests and cleanliness as observed.
