# Inkling 2 Mini vs existing open models — focused comparison

Question: does Apex make any observable difference for a capable local open model (`inkling-2-mini`, 26.4B) on the same blind five-task benchmark, compared with the DeepSeek V4.1 Flash (free), Muse Ember 1.1 (free), SubQ Savant 1.4 (free) and Ornith 1.5 9B (Qwen3.5-based) runs already saved in `bench/results/`?

## Setup

- Model: `inkling-2-mini:latest` via Ollama, backend `codex-ollama`, `think:false` loopback shim, context `32768`, per-run cap `1800 s`.
- Harness/grading: unchanged from the main benchmark — fresh git fixture, `with` installs Apex via `install.sh --repo <ws> --pointer`, `without` stays pristine, blind deterministic `bench/grade.py`, per-run `leak_audit`.
- Runs saved in this directory: **8 scored cells** (4 of 5 tasks, both arms). `hard-job-scheduler` with/without was not run (rerun stopped after wall-time cost; listed as Missing cells).
- Full generated report with all 5 models and graphs: [`report.md`](report.md), [`benchmark.json`](benchmark.json), [`graphs/`](graphs/); raw runs/logs: [`runs/`](runs/), [`logs/`](logs/).
- All 8 Inkling records have a clean `leak_audit` (0 hidden-test/benchmark-path flags).

## Inkling per-cell results

| Task | Arm | Criteria | Completed | Duration | Tokens | Tools | Apex commands |
|---|---|---:|---|---:|---:|---:|---:|
| `simple-interval-merge` | with | 9/9 | yes | 230.2 s | 83,106 | 6 | 2 |
| `simple-interval-merge` | without | 9/9 | yes | 315.1 s | 34,878 | 4 | 0 |
| `simple-parse-size` | with | 9/9 | yes | 266.5 s | 85,983 | 8 | 2 |
| `simple-parse-size` | without | 9/9 | yes | 160.6 s | 39,327 | 5 | 0 |
| `medium-order-pricing` | with | 13/13 | yes | 694.2 s | 246,456 | 23 | 15 |
| `medium-order-pricing` | without | 13/13 | yes | 67.5 s | 15,336 | 3 | 0 |
| `hard-ledger-replay` | with | 12/12 | yes | 1,040.2 s | 329,164 | 26 | 14 |
| `hard-ledger-replay` | without | 12/12 | yes | 153.1 s | 33,006 | 4 | 0 |
| `hard-job-scheduler` | with | not run | — | — | — | — | — |
| `hard-job-scheduler` | without | not run | — | — | — | — | — |

Aggregate over the 8 scored cells (`n=1`):

| Arm | Completed | Criteria | Tokens avg (median) | Duration avg (median) |
|---|---:|---:|---:|---:|
| with Apex | 100.0% | 100.0% | 186,177 (166,220) | 557.8 s (480.4 s) |
| without Apex | 100.0% | 100.0% | 30,637 (33,942) | 174.0 s (156.8 s) |

**With vs without Apex on Inkling:** completion delta `+0.0 pp`, criteria delta `+0.0 pp`, criteria wins/losses/ties `0/0/4`, token ratio **6.08×**, duration ratio **3.20×**.

## Comparison with existing open-model runs

| Model | Arm | Simple | Medium | Hard | Completion | Token ratio (W/WO) | Duration ratio |
|---|---|---:|---:|---:|---:|---:|---:|
| DeepSeek V4.1 Flash (free) | with / without | 100%* | 100% | 100%* | 100% | 2.24× | 1.27× |
| Muse Ember 1.1 (free) | with / without | 100%* | 100% | 100%* | 100% | 6.65× | 2.29× |
| SubQ Savant 1.4 (free) | with / without | 100% | 100% | 100%* | 100% | 2.25× | 2.11× |
| Ornith 1.5 9B (Qwen3.5, local) | with | 8/9, 9/9 | not run | not run | 50% | 0.58× | 0.38× |
| Ornith 1.5 9B (Qwen3.5, local) | without | 9/9, 2/9 | not run | 10/12 | 33% | — | — |
| **Inkling 2 Mini (local, 26.4B)** | **with** | **9/9, 9/9** | **13/13** | **12/12** | **100%** | **6.08×** | **3.20×** |
| **Inkling 2 Mini (local, 26.4B)** | **without** | **9/9, 9/9** | **13/13** | **12/12** | **100%** | — | — |

\*Some OpenCode free-model cells are excluded as `provider.free-limit` infrastructure errors (see main report). Inkling covers 4/5 tasks (8 cells); `hard-job-scheduler` was not run.

## Code quality (with vs without Apex)

A transcript-level source review ([`CODE_QUALITY.md`](CODE_QUALITY.md)) found **no meaningful code-quality difference**:

- `medium-order-pricing`: final `orders/pricing.py` (31 lines) and `orders/service.py` (19 lines) were **byte-identical** between arms — despite with-Apex using 16.1× tokens and 10.3× wall time.
- `simple-interval-merge`: 35 lines in both arms; only validation style differed (`try/except` vs explicit type/length checks).
- `simple-parse-size`: equivalent regex + exact-arithmetic implementations (`Decimal` with Apex vs `Fraction` without), both clean and 9/9.
- `hard-ledger-replay`: ~130 lines in both; with-Apex used slightly more top-level validation helpers; both 12/12.
- Neither arm added durable repository tests on these four tasks; with-Apex wrote a temporary `/tmp` verification script and `.apex` contract/evidence files that are removed before grading. No debug leftovers or leak-audit hits.

## What this means

- For **Inkling 2 Mini**, Apex produced **no completion or criteria gain** on every task it ran: both arms solved all 4 covered tasks at 100%. It added **6.08× tokens** and **3.20× wall time** on average, with the largest overhead on `medium-order-pricing` (~10× time / ~16× tokens) and `hard-ledger-replay` (~6.8× time / ~10× tokens).
- This matches the OpenCode free-model pattern (all 24 scored cells 100% both arms; Apex only added 2.2–6.7× tokens), and differs from the weak-Ornith case where Apex turned `simple-parse-size` from 2/9 into a 9/9 completion.
- Practical reading: on tasks a capable model already solves, Apex is **pure verification overhead**; its plausible real-life benefit is on failure-prone models/tasks (e.g., small 9B models, trap cases such as contradictory AC or weakened tests), which this 5-task suite does not exercise for Inkling.
- **OpenCode Go Beam Contributor** was not included: its route works through the existing OpenCode login, but the isolated harness would need the user's real OpenCode data/credential store, which was declined; isolated Go auth was not set up.
- **Qwen:** the existing `ornith-1.5:9b` is a Qwen3.5-architecture local model and is included above; a separate local Qwen3.8-27B run was not performed.
