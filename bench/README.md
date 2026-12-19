# Apex blind benchmark

This directory contains a self-contained, deterministic benchmark for testing whether the Apex skill helps real agents on SWE-bench-style tasks, plus the harness used to run OpenCode free models and a local Ollama model with and without Apex.

The latest comparative report is in [`results/report.md`](results/report.md), with raw per-run JSON in [`results/runs/`](results/runs/), compressed logs in [`results/logs/`](results/logs/), aggregate data in [`results/benchmark.json`](results/benchmark.json), and SVG graphs in [`results/graphs/`](results/graphs/).

## Latest saved results (2026-12-18)

- **40 runs saved:** 30 OpenCode free-model cells (DeepSeek V4.1 Flash, Muse Ember 1.1, SubQ Savant 1.4) plus 10 local `ornith-1.5:9b` cells (Codex/Ollama), all `n=1` per model/arm/task.
- **OpenCode free models:** 24/30 cells were scored; 6 hit the shared `provider.free-limit` after retries and are listed under Incomplete data in the report. Scored coverage: DeepSeek 8/10, Ember 7/10, SubQ 9/10 (four of the six missing cells are `hard-job-scheduler`). All 24 scored cells completed all criteria in both arms, so no completion difference was observed on the available cells. On those cells, with-Apex token ratios were 2.24x (DeepSeek), 6.65x (Ember), 2.25x (SubQ), and duration ratios were 1.27x, 2.29x, 2.11x.
- **Local Ornith 1.5 9B:** all 10 cells hit the 180 s cap. Partial criteria attainment at the timeout averaged 38.2% without Apex vs 14.6% with Apex; one without-Apex `medium-order-pricing` workspace passed all 13 criteria but timed out before finishing. Token totals are unknown for killed Codex runs and show as —.
- Full tables, per-task matrix, heatmap and graphs: [`results/report.md`](results/report.md).

The latest comparative report is in [`results/report.md`](results/report.md), with raw per-run JSON in [`results/runs/`](results/runs/), compressed logs in [`results/logs/`](results/logs/), aggregate data in [`results/benchmark.json`](results/benchmark.json), and SVG graphs in [`results/graphs/`](results/graphs/).

## Design

- **Five Python tasks** across difficulty levels: two simple (`simple-interval-merge`, `simple-parse-size`), one medium (`medium-order-pricing`), and two hard (`hard-job-scheduler`, `hard-ledger-replay`). Each task has an issue-style `prompt.md`, a runnable fixture, hidden tests outside the workspace, and a reference overlay used only to validate the task.
- **Blind deterministic grading.** The agent only sees `prompt.md` and the fixture; prompts never mention Apex, benchmarks, or hidden tests. `grade.py` receives a copy of the candidate workspace and the pristine fixture, never the model or arm. It checks the hidden tests in `tasks/<task>/hidden/test_hidden.py`, the candidate's own test suite, and the original fixture tests restored against the candidate code.
- **Two arms per model.** The `with` arm runs `install.sh --repo <ws> --pointer` and commits the tooling into the base commit; the `without` arm stays pristine. Each run uses a fresh git repository and isolated agent home/config directories. Tooling (`.agents`, `.claude`, `.apex`, generated `AGENTS.md`) and caches are removed before grading.
- **Blind/graded separation.** Hidden tests live in this repository, not in the agent's workspace, and the grader has no model/arm metadata. Run order is shuffled per model with a recorded seed; temporary workspace paths are random.
- **Harnesses.** `opencode` runs OpenCode free models via `opencode run --standalone --model <id> --format json --auto` with isolated `HOME`/XDG directories. `codex-ollama` runs local Ollama models via `codex exec --oss --local-provider ollama` with an isolated `CODEX_HOME`. Provider free-limit/availability errors are retried and reported as infrastructure errors rather than scored task failures.

## Tasks

| Task | Difficulty | What it tests |
|---|---|---|
| `simple-interval-merge` | simple | Half-open interval merging, validation, input immutability, total coverage |
| `simple-parse-size` | simple | Exact decimal/binary byte-size parsing, validation, existing helper preserved |
| `medium-order-pricing` | medium | Multi-module coupon ordering, capping, tax rounding, discounted thresholds, case-insensitive lookup |
| `hard-job-scheduler` | hard | Graph validation/cycles, dynamic priority, dependency gating, retries, blocked propagation |
| `hard-ledger-replay` | hard | Deterministic ordering, duplicate ids, overdrafts, atomic transfers, reversals, account semantics |

Every task is validated by `validate.py`: the untouched fixture must fail at least one hidden criterion, and the `reference/` overlay must pass every criterion (`score == 1.0`).

## Run

From the repository root:

```sh
python3 bench/validate.py
python3 bench/harness.py --models all --tasks all --arms with,without --jobs 1
python3 bench/analyze.py
```

Model definitions live in [`models.json`](models.json). Run one model or one task:

```sh
python3 bench/harness.py --models deepseek-v4.1-flash-free --tasks hard-ledger-replay
python3 bench/harness.py --models ornith-1.5-9b --timeout 300 --jobs 1
```

Notes:

- `--jobs` parallelizes task/arm pairs within one model. For local Ollama keep `--jobs 1`; OpenCode free endpoints may rate-limit concurrent traffic, so the saved results were produced sequentially or with low concurrency.
- The local Codex/Ollama backend requires `ollama` serving the configured model (`ornith-1.5:9b`) and the `codex` CLI with `--oss` support. The saved local runs used a 180 s per-run cap (`bench/models.json`); all ten hit it, so a larger cap is needed for final-quality local-model comparison.
- OpenCode free models use no paid provider credentials in the benchmark run; isolated homes prevent global skills/plugins from leaking into the `without` arm.

## Output layout

```
bench/
  README.md
  models.json
  harness.py       # runs isolated with/without arms and saves per-run JSON + gzipped logs
  grade.py         # blind deterministic grader (hidden tests + candidate + pristine suite)
  validate.py      # baseline/reference validation of every task
  analyze.py       # aggregates runs into benchmark.json, report.md and SVG graphs
  tasks/           # prompt.md, fixture/, hidden/, reference/, meta.json
  results/
    runs/*.json    # per-run summaries (tokens, time, criteria, reply, Apex markers)
    logs/*.log.gz  # compressed raw agent transcripts
    benchmark.json # aggregate metrics and matrices
    report.md      # generated comparative report
    graphs/*.svg   # generated charts
```

## Interpreting results

- Each cell in `results/runs/` is one run (`n=1` per model/arm/task); treat differences as descriptive sample observations, not statistical proof.
- Token accounting differs by backend: OpenCode totals include cached context tokens; Codex/Ollama uses its reported `tokens used` figure. Within-model with/without ratios are more comparable than absolute cross-backend numbers.
- The OpenCode free and local endpoints are shared or resource-constrained; provider retries and capped timeouts are recorded per run.
- Hidden checks encode one interpretation of each issue spec; inspect the saved reply/workspace logs when a result looks surprising.

## Add a task

Create `bench/tasks/<name>/` with:

- `prompt.md` — issue-style request with observable requirements, no mention of Apex/benchmark/hidden tests;
- `fixture/` — small stdlib Python project with `tests/`;
- `hidden/test_hidden.py` — unittest methods named `test_*`; each maps to a criterion;
- `reference/` — overlay files that make the hidden and visible suites pass;
- `meta.json` — `title`, `difficulty`, `description`.

Then run `python3 bench/validate.py` and `python3 -m unittest discover -s tests -p 'test_bench.py' -v`.
