# Apex blind benchmark

This directory contains a self-contained, deterministic benchmark for testing whether the Apex skill helps real agents on SWE-bench-style tasks, plus the harness used to run OpenCode free models and a local Ollama model with and without Apex.

The latest comparative report is in [`results/report.md`](results/report.md), with raw per-run JSON in [`results/runs/`](results/runs/), compressed logs in [`results/logs/`](results/logs/), aggregate data in [`results/benchmark.json`](results/benchmark.json), and SVG graphs in [`results/graphs/`](results/graphs/).

## Latest saved results (2026-12-18)

- **35 run records saved:** 30 OpenCode free-model cells (DeepSeek V4.1 Flash, Muse Ember 1.1, SubQ Savant 1.4) + 5 local `ornith-1.5:9b` scored cells, all `n=1` per model/arm/task. All 35 records carry a clean `leak_audit` (zero hidden-test or benchmark-path hits).
- **OpenCode free models:** 24/30 cells were scored; 6 hit the shared `provider.free-limit` after retries (including four `hard-job-scheduler` cells) and remain listed under Incomplete data. Scored coverage: DeepSeek 8/10, Ember 7/10, SubQ 9/10. All 24 scored cells completed all criteria in both arms (completion delta 0, criteria wins/losses/ties 0/0/3, 0/0/3, 0/0/4). On those cells, with-Apex token ratios were 2.24× (DeepSeek), 6.65× (Ember), 2.25× (SubQ), and duration ratios 1.27×, 2.29×, 2.11×.
- **Local Ornith 1.5 9B (think off, 1800 s cap):** 5/10 cells scored before ending the long rerun; both arms cover the two simple tasks and the without-Apex arm covers `hard-ledger-replay`. Results (`criteria / duration / tokens`): with Apex `simple-interval-merge` 8/9, 95.9 s, 16,319 and `simple-parse-size` **9/9, 426.3 s, 34,249**; without Apex `simple-interval-merge` **9/9, 105.7 s, 13,386**, `simple-parse-size` 2/9, 1047.8 s, 66,450, and `hard-ledger-replay` 10/12, 887.5 s, 51,576. The five unrun local cells (medium both arms, hard-job both arms, hard-ledger with Apex) are listed as Missing cells. The default-thinking supplementary run that completed `hard-ledger-replay` without Apex (12/12, 1089 s, 1200 s cap) is archived under [`results/archive/ornith-default-thinking/`](results/archive/ornith-default-thinking/).
- Full tables, per-task matrix, heatmap, hard-task table and six SVG graphs: [`results/report.md`](results/report.md). A research-paper-style comparative analysis is in [`../evals/COMPARATIVE_ANALYSIS.md`](../evals/COMPARATIVE_ANALYSIS.md).

The latest comparative report is in [`results/report.md`](results/report.md), with raw per-run JSON in [`results/runs/`](results/runs/), compressed logs in [`results/logs/`](results/logs/), aggregate data in [`results/benchmark.json`](results/benchmark.json), and SVG graphs in [`results/graphs/`](results/graphs/).

## Phase 2 non-ceiling validation (2026-12-19, `inkling-2-mini`, all leak-clean)

- **12-cell shuffled blind 3-arm suite** (`results/phase2-nonceiling/report.md`, `medium-config-layers`, `medium-rate-limiter`, `hard-auth-isolation`, `hard-state-migration`, `600 s`/cell, `think=off`, `ctx=65536`, 0 infra errors):
  - `without`: `2/4` completed · mean score **`0.9479`** · `88,661` tok (`1.00×`) · `489.4 s`.
  - `checklist`: `2/4` completed · mean score **`0.9479`** · `130,328` tok (`1.47×`) · `781.7 s`.
  - `with` Apex (pre-postfix): `1/4` completed · mean score **`0.9340`** · `366,856` tok (`4.14×`) · `1,318.6 s`.
- **Postfix rerun** (`results/phase2-postfix/`): `hard-state-migration/with` drove `inkling-2-mini` from `55%` → **`100%` mutation score (20/20 killed)**; `contract` dropped `8→3`, `check` `3→1`, `review-run` `3→0` (both postfix runs still hit the `600 s` cap).
- **Oracle-assisted `apex search -n 1 --rounds 2` proof** (`results/phase2-search-proof/`): on `medium-rate-limiter` (where all 3 single-shot arms plateaued at `0.8750`), **`c1` succeeded (`ok: true`, `test: pass`, `oracle: pass`, `diff: 0/0`, `mutation: 20/20 killed (100.0%)`, `62` lines, `4m58s`)** after switching `apex search` mutation checks to `{ test_cmd\n} && { oracle_cmd\n}`.

## Increment added 2026-12-19 (frontier backend + non-ceiling gate)

- **`codex-cli` frontier backend** (`bench/harness.py`): runs a logged-in Codex CLI as a workspace-write reference arm with isolated `CODEX_HOME` containing only a 0600 copy of `auth.json`, `--ignore-user-config --ephemeral`, explicit `approval_policy="never"`, and provider-error/usage-limit retry classification. Frontier entries live in [`models.frontier.json`](models.frontier.json) so `--models all` on `models.json` stays free/local.
- **Non-ceiling task gate**: `validate.py` now enforces extra checks for tasks whose `meta.json` sets `"non_ceiling": true` — the baseline visible suite must pass while ≥2 hidden criteria fail, the reference must touch ≥2 non-test source code files (documentation does not count), and a `shortcut/` overlay must pass both its own and the pristine visible suite without completing.
- **New task `medium-config-layers`** (medium, non-ceiling candidate): recursive dict merge, typed coercion (`str`/`int`/`bool`/`json`), schema/type validation, env overrides and aliasing rules across `appconf/merge.py` and `appconf/loader.py`; has `fixture/`, `hidden/`, `reference/`, and `shortcut/`.
- **Not yet run live:** no saved benchmark JSON exists for `medium-config-layers` or `frontier-ref`; live Phase 1 paired runs (`n≥3`, Docker isolation) remain pending.

## Design

- **Nine Python tasks** across difficulty levels: two simple (`simple-interval-merge`, `simple-parse-size`), three medium (`medium-config-layers`, `medium-order-pricing`, `medium-rate-limiter`), and four hard (`hard-auth-isolation`, `hard-job-scheduler`, `hard-ledger-replay`, `hard-state-migration`). Four tasks are marked `"non_ceiling": true` and carry `shortcut/` overlays for the validation gate: `medium-config-layers`, `medium-rate-limiter`, `hard-auth-isolation`, and `hard-state-migration`.
- **Blind deterministic grading.** The agent only sees `prompt.md` and the fixture; prompts never mention Apex, benchmarks, or hidden tests. `grade.py` receives a copy of the candidate workspace and the pristine fixture, never the model or arm. It checks the hidden tests in `tasks/<task>/hidden/test_hidden.py`, the candidate's own test suite, and the original fixture tests restored against the candidate code.
- **Two arms per model.** The `with` arm runs `install.sh --repo <ws> --pointer` and commits the tooling into the base commit; the `without` arm stays pristine. Each run uses a fresh git repository and isolated agent home/config directories. Tooling (`.agents`, `.claude`, `.apex`, generated `AGENTS.md`) and caches are removed before grading.
- **Blind/graded separation.** Hidden tests live in this repository, not in the agent's workspace, and the grader has no model/arm metadata. Run order is shuffled per model with a recorded seed; temporary workspace paths are random.
- **Anti-cheating controls.** Prompts never mention Apex, benchmarks, hidden tests or reference solutions; hidden tests/reference live outside the workspace; the grader receives only a workspace copy plus pristine fixture and never model/arm labels; original fixture tests are restored against the candidate to block test tampering; tooling is removed before grading. Every transcript, tool input and reply is scanned for hidden-test/benchmark paths (for example `test_hidden`, `bench/tasks`, benchmark script/result paths) and saved as `leak_audit` per run; the report includes a clean/flagged audit table.
- **Harnesses.** `opencode` runs OpenCode models via `opencode run --standalone --model <id> --format json --auto` with isolated `HOME`/XDG directories (including free models and any OpenCode-registered local model). `codex-cli` runs a frontier reference model via the logged-in Codex CLI (`codex exec --ignore-user-config --ephemeral --sandbox workspace-write --output-last-message …`), copying only the stored `auth.json` into an isolated `CODEX_HOME` and classifying auth/usage-limit/provider errors as infra errors. `codex-ollama` runs local Ollama models via Codex CLI with an isolated `CODEX_HOME`. For `ornith-1.5:9b` (`"think": false`, `"ollama_context": 65536` in `models.json`), the harness starts an ephemeral Ollama server on a free loopback port with `OLLAMA_CONTEXT_LENGTH=65536` and a loopback `/v1/responses` shim that adds Ollama `think:false`, so both arms run with reasoning disabled—matching Codex's declared `reasoning effort: none`—and enough context for hard tasks (the default 32768 context overflowed at ~32.8k tokens). Local runs use an 1800 s per-run cap with graceful termination (SIGTERM, then SIGKILL only after a 10 s grace period). The earlier 180 s cap killed all local cells; a default-thinking Codex run that did finish (`hard-ledger-replay` without Apex, 1089 s, 12/12) is archived under `results/archive/ornith-default-thinking/`. Provider free-limit/availability errors are retried and reported as infrastructure errors rather than scored task failures.

## Tasks

| Task | Difficulty | What it tests |
|---|---|---|
| `simple-interval-merge` | simple | Half-open interval merging, validation, input immutability, total coverage |
| `simple-parse-size` | simple | Exact decimal/binary byte-size parsing, validation, existing helper preserved |
| `medium-config-layers` | medium | Multi-module layered config: recursive merge, strict coercion, schema/type validation, env precedence, input isolation (`non_ceiling`) |
| `medium-order-pricing` | medium | Multi-module coupon ordering, capping, tax rounding, discounted thresholds, case-insensitive lookup |
| `medium-rate-limiter` | medium | Injectable-clock, thread-safe, tenant-scoped sliding-window limiter + middleware validation (`non_ceiling`, `concurrency`) |
| `hard-auth-isolation` | hard | Constant-time token auth, revocation/expiry, case-insensitive RBAC, tenant isolation across single/list/bulk/write/delete, no existence leaks (`non_ceiling`, `security-auth`) |
| `hard-job-scheduler` | hard | Graph validation/cycles, dynamic priority, dependency gating, retries, blocked propagation |
| `hard-ledger-replay` | hard | Deterministic ordering, duplicate ids, overdrafts, atomic transfers, reversals, account semantics |
| `hard-state-migration` | hard | Ordered, idempotent, validated, rollback-safe balance migrations across ledger and runner modules (`non_ceiling`, `payments-data`) |

Every task is validated by `validate.py`: the untouched fixture must fail at least one hidden criterion, and the `reference/` overlay must pass every criterion (`score == 1.0`). Tasks with `"non_ceiling": true` additionally require a passing baseline visible suite alongside ≥2 failed hidden criteria, a reference touching ≥2 non-test source code files (documentation/artifacts do not count), and a `shortcut/` overlay that passes both its own and the pristine visible suite without completing.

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
python3 bench/harness.py --models ornith-1.5-9b --timeout 1800 --jobs 1
# Frontier reference arm (separate model file; may consume paid CLI quota):
python3 bench/harness.py --models-file bench/models.frontier.json --models frontier-ref --tasks medium-config-layers --arms without --jobs 1
```

Notes:

- `--jobs` parallelizes task/arm pairs within one model. For local Ollama keep `--jobs 1`; OpenCode free endpoints may rate-limit concurrent traffic, so the saved results were produced sequentially or with low concurrency.
- The local backend requires `ollama` serving the configured model (`ornith-1.5:9b`) and the `codex` CLI with `--oss` support. Saved local runs use a 1800 s per-run cap (`bench/models.json`) instead of the earlier 180 s cap that killed all local cells. With `"think": false`, the harness starts an ephemeral loopback Ollama server with `OLLAMA_CONTEXT_LENGTH=65536` plus a `/v1/responses` shim that sets Ollama `think:false` for both arms; OpenCode's default Ollama path does not expose that switch through `/v1/chat/completions` and emitted long internal thinking, making a full matrix impractically slow. The shim/server do not change model weights, prompts, tools, or grading; the default-thinking supplementary run is described above.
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
    runs/*.json    # per-run summaries (tokens, time, criteria, reply, Apex markers, leak_audit)
    logs/*.log.gz  # compressed raw agent transcripts
    archive/       # supplementary default-thinking local run (not aggregated)
    benchmark.json # aggregate metrics and matrices
    report.md      # generated comparative report
    graphs/*.svg   # generated charts
```

## Interpreting results

- Each cell in `results/runs/` is one run (`n=1` per model/arm/task); treat differences as descriptive sample observations, not statistical proof.
- Token accounting differs by backend: OpenCode totals include cached context tokens; Codex/Ollama uses its reported `tokens used` figure. Within-model with/without ratios are more comparable than absolute cross-backend numbers.
- The OpenCode free and local endpoints are shared or resource-constrained; provider retries and capped timeouts are recorded per run.
- Hidden checks encode one interpretation of each issue spec; inspect the saved reply/workspace logs when a result looks surprising.

## Focused follow-up: Inkling 2 Mini vs existing models (2026-12-18)

A separate `inkling-2-mini:latest` local run (26.4B, think off, 1800 s cap) covers all 5 tasks both arms (10 cells). Criteria are 100% in both arms, but **completion fell from 100% (without) to 80% (with)** because `hard-job-scheduler` with Apex timed out at 1,803 s while its workspace already scored 10/10 (without finished in 223 s). Apex cost 7.57× tokens and 4.39× wall time; code quality was mostly equivalent, with 7 added regression tests on hard-job being the one quality gain (and the source of the check loop that caused the timeout). Full data, generated report and graphs: [`results/inkling-vs-existing/README.md`](results/inkling-vs-existing/README.md), [`report.md`](results/inkling-vs-existing/report.md), [`CODE_QUALITY.md`](results/inkling-vs-existing/CODE_QUALITY.md); experiment config: [`experiments/inkling/`](experiments/inkling/README.md).

## Add a task

Create `bench/tasks/<name>/` with:

- `prompt.md` — issue-style request with observable requirements, no mention of Apex/benchmark/hidden tests;
- `fixture/` — small stdlib Python project with `tests/`;
- `hidden/test_hidden.py` — unittest methods named `test_*`; each maps to a criterion;
- `reference/` — overlay files that make the hidden and visible suites pass;
- `meta.json` — `title`, `difficulty`, `description`.

Then run `python3 bench/validate.py` and `python3 -m unittest discover -s tests -p 'test_bench.py' -v`.
