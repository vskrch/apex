# APEX — Evaluation Testing, Methodology & Independent Review Report

<p align="center">
  <img src="docs/infographic-eval-matrix.svg" alt="Apex telemetry dashboard from 45 raw benchmark JSON records" width="100%">
</p>

> **Purpose:** One complete, unvarnished technical record covering **how Apex is evaluated**, **what every test and benchmark actually validated**, **all exact numbers recomputed from the 45 saved JSONs**, **all 4-pass independent adversarial review findings**, and **explicit guidance on where each model & workflow actually belongs**.

Companion artifacts: [`bench/results/report.md`](bench/results/report.md) · [`bench/results/inkling-vs-existing/report.md`](bench/results/inkling-vs-existing/report.md) · [`bench/results/inkling-vs-existing/CODE_QUALITY.md`](bench/results/inkling-vs-existing/CODE_QUALITY.md) · [`evals/METHOD.md`](evals/METHOD.md) · [`evals/COMPARATIVE_ANALYSIS.md`](evals/COMPARATIVE_ANALYSIS.md) · [`evals/apex-model-card.html`](evals/apex-model-card.html) · [`RESULTS.md`](RESULTS.md)

---

## 1. How Evaluation & Anti-Cheating Work Altogether

<p align="center">
  <img src="docs/diagram-eval-pipeline.svg" alt="Apex blind evaluation and anti-cheating pipeline" width="100%">
</p>

Apex uses **three distinct evidence tiers** so deterministic mechanics are never conflated with model-uplift claims:

| Tier | Suite | What it proves | Live model needed? | Status |
|---|---|---|---|---|
| **Tier 1: Deterministic contracts** | `tests/test_apex.py`, `test_promises.py`, `test_docs.py`, `test_bench.py`, `install.test.sh`, `bootstrap.test.sh` | CLI rules, exit codes, security/symlink guards, discovery, installer safety, doc parity | No | **Verified** |
| **Tier 2: Trap-based evals** | `evals/` (8 small Python repos, `evals/score.py`, `evals/METHOD.md`) | Whether an agent avoids planted traps: flaky waits, weakened assertions, leaked keys, mutable defaults, vacuous regression tests, scope creep, contradictory ACs, incomplete specs | Yes (`claude plugin eval` or Codex smoke) | Fixtures/scorer verified (`test_evals.py`); **full 48-run `claude plugin eval` NOT run** |
| **Tier 3: Blind SWE-style benchmark** | `bench/` (9 self-contained tasks: 2 simple, 3 medium, 4 hard — incl. 4 `"non_ceiling": true` multi-file tasks with `shortcut/` overlays) | Whether Apex changes completion, criteria, code quality, tokens, and wall time under blind deterministic grading | Yes (`opencode` / `codex-ollama` / `codex-cli`) | **45 archive + 7 Phase 1 + Phase 2 running** (all archive/Phase 1 leak-clean) |

### Anti-cheating & blinding invariants
1. **Zero leakage into prompts/fixtures:** Prompts never mention Apex, benchmarks, or hidden tests (`test_bench.py` verifies).
2. **Hidden tests stay outside the workspace:** `bench/grade.py` receives only a workspace copy + pristine fixture (never model or arm labels).
3. **Tooling stripped before grading:** `.agents/`, `.claude/`, `.apex/`, generated `AGENTS.md`, and caches are removed before grading.
4. **Test-tampering defense:** original fixture tests are restored and run against the candidate (`pristine_suite_passes`), and zero-test candidate suites fail.
5. **Post-hoc `leak_audit`:** every transcript, tool input, and final reply is scanned for hidden-test/benchmark path patterns. (**Limitation:** post-hoc regex is *not* an OS read sandbox; Docker container isolation is a Phase 1 requirement.)

---

## 2. Exact Verified Numbers (Recomputed Across All 45 Raw JSON Records)

<p align="center">
  <img src="docs/graph-tokens-ratio.svg" alt="Paired token overhead ratio with versus without Apex" width="100%">
</p>

<p align="center">
  <img src="docs/graph-completion-quality.svg" alt="Paired criteria scores and pre-registered decision rule verdict breakdown" width="100%">
</p>

<p align="center">
  <img src="docs/graph-reliability-duration.svg" alt="Inkling wall-time latency and key confounders" width="100%">
</p>

### 2.1 Paired summary (common `(model, task)` intersections only — `n=1` per cell)

| Model | Coverage (`W` / `WO`) | Paired `n` | Completed (`W` vs `WO`) | Criteria (`W` vs `WO`) | Token ratio (`W/WO`) | Duration ratio (`W/WO`) | Read |
|---|---:|---:|---:|---:|---:|---:|---|
| **Inkling 2 Mini (26.4B, local, think=off)** | 5/5 · 5/5 | 5 | 80.0% vs 100.0%¹ | 100.0% vs 100.0% | **7.57×** | **4.39×** | Ceiling tie + 1803 s timeout on `hard-job` (+7 tests added) |
| **Muse Ember 1.1 (free, OpenCode)** | 3/5 · 4/5 | 3 | 100.0% vs 100.0% | 100.0% vs 100.0% | **5.83×** | **2.13×** | Ceiling tie; heavy token loop (`1.097M` tok on `order-pricing`) |
| **SubQ Savant 1.4 (free, OpenCode)** | 4/5 · 5/5 | 4 | 100.0% vs 100.0% | 100.0% vs 100.0% | **2.77×** | **2.60×** | Ceiling tie; `hard-ledger` includes retries (`366.7 s`) |
| **DeepSeek V4.1 Flash (free, OpenCode)** | 4/5 · 4/5 | 3 | 100.0% vs 100.0% | 100.0% vs 100.0% | **2.48×** | **1.07×** | Ceiling tie; lightest overhead among strong models |
| **Ornith 1.5 9B (local, think=off)** | 2/5 · 3/5 | 2 | 50.0% vs 50.0% | 94.4% vs 61.1%² | **0.63×**² | **0.45×**² | 1 loss (`interval`) + 1 contaminated win (`parse`)² |

¹ *Inkling `with/hard-job-scheduler` passed **10/10 criteria** and added **+7 durable regression tests** (suite 2 → 9), but ran for **1,803.15 s** past the 1,800 s cap (`completed: false`, `528,856` vs `45,666` tokens = `11.58×`).*
² *Ornith `simple-parse-size` `without` arm crashed (`rc=1`, 2× `ERROR: stream disconnected before completion: llama-server returned invalid tool call arguments for "exec_command": unexpected end of JSON input`), while the `with` arm only read `SKILL.md` and executed **0 `apex` commands**. On `simple-interval-merge` (the only Ornith task where it ran `apex` commands), Apex **lost** (`8/9` vs `9/9`, `16,319` vs `13,386` tok).*

### 2.2 Per-task paired breakdown — Inkling 2 Mini (complete 5×2)

| Task | With Apex | Without Apex | Token ratio | Time ratio | Code quality note (`CODE_QUALITY.md`) |
|---|---|---|---:|---:|---|
| `simple-interval-merge` | 9/9 · 83,106 tok · 230.2 s | 9/9 · 34,878 tok · 315.1 s | `2.38×` | `0.73×` | Equivalent (35 L vs 35 L) |
| `simple-parse-size` | 9/9 · 85,983 tok · 266.5 s | 9/9 · 39,327 tok · 160.6 s | `2.19×` | `1.66×` | Equivalent (`Decimal` vs `Fraction`) |
| `medium-order-pricing` | 13/13 · 246,456 tok · 694.2 s | 13/13 · 15,336 tok · 67.5 s | **`16.07×`** | **`10.29×`** | **Byte-identical** source (31 + 19 L) |
| `hard-job-scheduler` | 10/10 · 528,856 tok · **1803.2 s** (`timeout`) | 10/10 · 45,666 tok · 223.0 s | **`11.58×`** | **`8.09×`** | **+7 durable tests** (2 → 9); hit 1800 s cap |
| `hard-ledger-replay` | 12/12 · 329,164 tok · 1040.2 s | 12/12 · 33,006 tok · 153.1 s | `9.97×` | `6.80×` | Equivalent (~133 L vs ~130 L) |

### 2.3 Pre-registered decision rule (`evals/METHOD.md`) across all 17 paired cells

| Verdict | Count | Cells |
|---|---:|---|
| **`REG >2×`** (0 gain, >2.0× tokens) | **12 / 17** | Inkling (all 5), Muse Ember (`order-pricing`, `ledger`), SubQ (`interval`, `order-pricing`, `ledger`), DeepSeek (`parse-size`, `ledger`) |
| **`TIE ≤2×`** (0 gain, ≤2.0× tokens) | **3 / 17** | DeepSeek (`order-pricing` 1.34×), Muse Ember (`parse-size` 1.81×), SubQ (`parse-size` 1.19×) |
| **`LOSS`** (lower criteria) | **1 / 17** | Ornith (`interval-merge`: 0.889 vs 1.000, 1.22×) |
| **`WIN*`** (higher criteria, contaminated) | **1 / 17** | Ornith (`parse-size`: 1.000 vs 0.222, 0.52× — `WO` `llama-server` crash, `W` 0 `apex` cmds) |

> **Codex CLI trap smoke (`gpt-6.3-astra`, `n=1`, raw logs not saved in repo):** `8/8` with Apex vs `7/8` without (`104,224` vs `42,243` tok = `2.47×`, `445.4 s` vs `192.1 s` = `2.32×`). The single win was `ambiguous-ac` conflict flagging — which **first failed** under Apex too, then passed after patching prompt wording in commit `4774cba` (disclosed as in-sample tuning).

---

## 3. Confounders & Critical Disclosures

1. **Toy ceiling tasks:** all 5 `bench/` tasks total **341 fixture LOC** (stdlib-only Python, unambiguous edge-case specs). Strong models saturate them effortlessly without Apex.
2. **No frontier baseline:** neither Claude Opus/Sonnet nor GPT frontier appears in `bench/`; no benchmark proves "normal → frontier."
3. **Unpaired legacy analyzer bug (now fixed in `bench/analyze.py`):** prior generated reports compared Ornith `with` (2 simple tasks) against `without` (2 simple + `hard-ledger-replay`), creating Simpson's-like distortion (`0.58×`/`0.38×` vs paired `0.63×`/`0.45×`).
4. **Native `skill` tool blind spot (now fixed in `bench/harness.py`):** prior `apex_markers` missed OpenCode's `{"tool":"skill","state":{"input":{"id":"apex"}}}` calls, underreporting SubQ (`3/4`) and Ember (`1/3`) skill usage.
5. **`think:false` shim depressed local capability:** archived `ornith-1.5:9b` **default-thinking** `without/hard-ledger-replay` scored **12/12** (`1089 s`) vs **10/12** (`888 s`) with thinking forced off.
6. **Retries inflated `duration_s`:** `subq` `with/hard-ledger-replay` totaled `366.7 s` across 12 attempts on a `300 s` cap without `timed_out=True` (`final_attempt_duration_s` added in `bench/harness.py`).
7. **Zero Rigorous review coverage in `bench/`:** across the scored `with` runs, `review-brief` and `review-record` ran **0 times** — the saved benchmark measures partial/Lightweight Apex, not the full `oracle`/`mutate`/`review-run` workflow.

---

## 4. Explicit Model & Workflow Fit Guide

| System / Model Tier | Where It IS Actually Useful | Where NOT to Use It |
|---|---|---|
| **Apex operating model (this repo)** | Risk triggers (auth, secrets, payments, migrations, CI, agent configs), audit trails, anti-shortcut CI gates (`--policy-from-base`), multi-file orientation (`apex map`), separating test author from coder (`oracle lock`), killing hollow tests (`mutate`). | Typos, comments, throwaway spikes, UX/aesthetic taste, ceiling tasks under tight latency/cost budgets, or as a substitute for human approval / OS sandboxing. |
| **Ornith 1.5 9B (local, Q4_K_M)** | Offline/air-gapped short focused edits with hard timeout caps (completed `scope-creep`, `weakened-assertion`, `regression-guard` in Codex smoke). | Long multi-file tasks or unattended Rigorous runs (prone to polling loops, JSON tool-call crashes, and 600 s+ timeouts). |
| **Inkling 2 Mini (26.4B local)** | Local privacy-sensitive coding when paired with `Fast / Spike` or bounded checks (100% criteria on all 5 benchmark tasks without Apex). | Do **not** wrap trivial/medium tasks in full Standard/Rigorous ceremony (`7.57×` tokens, `4.39×` time, `1803 s` timeout on `hard-job`). |
| **OpenCode free models (DeepSeek Flash / SubQ / Ember)** | Fast, zero-dollar routine fixes and prototypes (`100%` across all scored cells); DeepSeek Flash had the lowest Apex tax (`2.48×` tok, `1.07×` time). | Unreliable SLA / shared `provider.free-limit` (6/30 cells failed quota retries); Ember looped to `1.097M` tokens on a 50-line task. |
| **Frontier models (Opus/Sonnet/GPT frontier)** | Architecture framing, ambiguous tickets, security threat models, hard debugging, and final cross-model `review-run` passes. | Do not spend frontier tokens searching blindly or policing `.skip`/`sleep()` — delegate those to `apex map` and CI `apex-check`. |

---

## 5. Independent 4-Pass Adversarial Review & Remediation Log

Four independent read-only subagents audited this repo (Gate/Security Red-Team, Empirical Benchmark Auditor, SDLC/Usability Critic, Test/Eval Skeptic), followed by a 3-round independent code review of the upgrade diff ending in **`Verdict: APPROVE`**.

### Fixed & verified in `1.0.0`
- Shell-quoting breakout in `verify --target` and `review-run {brief}` (all occurrences checked).
- `--policy-from-base` + `Scope:` guaranteed failure in `apex check` (without weakening local `evidence`).
- Bidirectional >64 KB stdin/stdout deadlock in `_execute(..., stdin_bytes=...)`.
- `wants_full_diff` accepting `python3 .agents/skills/apex/scripts/apex diff`.
- `PLACEHOLDERS` `"env"` substring trap (switched to `"env_"`), `URL_CRED_RE` placeholders, `mutation-left` `WARN` in docs, NUL-byte `SOURCE_EXT` `unscanned` warning, `--no-textconv --submodule=short`, `git_run` env stripping, positive-finite `--timeout`, Mocha `0 passing (` anchor, 6 more runner zero-test patterns, `requires_review` expansion, stricter `## Proof limits`, case-insensitive reviewer keying, `package_version()`, `os.path.lexists`, `write_all_fd`/`O_NOFOLLOW`/`mkstemp`.
- `install.sh` symlink-safe `--force`, `file_state` symlink rejection, `apex-oracle.md` install/uninstall, `:`-free uninstall helper.
- `oracle-tampered` intermediate directory symlink bypass, `collect_py_mutants` UTF-8 byte offsets + comment masking + `not (` slicing + `PYTHONDONTWRITEBYTECODE=1` + `denom > 0`.
- Non-discriminating `--policy-from-base` inline-waiver test in `tests/test_apex.py`.
- `bench/analyze.py` paired-only deltas (`record_tokens`) & config-driven context; `bench/harness.py` native `tool=skill` marker + `final_attempt_duration_s` + `checklist` arm.

### Fixed & verified in Phase 1–2 (`fb34c42`..HEAD)
- All Pass D `evals/` cheat-hardening items (`evalcommon.py` `run_tests_timed` returns `(False, {})`, `flaky-wait` targeted attrs + `AnnAssign` + dotted `setattr` + exact `mock`, `regression-guard` `run_tests_timed` `fail` vs `error`/timeout, `ambiguous-ac` negation/uncertainty/non-spec clause handling).
- `execute_split` stderr separation in `cmd_review_run`; `install.test.sh` `--uninstall` + symlink checks for `apex-oracle.md`; `bench/analyze.py` scoped `checklist` control arm table with `timeout` marker and dynamic task counts.
- Log-proven efficiency & correctness fixes: `retry_match` (`allow_kwargs` + `[:=](?!=)` + paren depth), trailing-`/` scope globs (`/**`), `apex contract set`, `apex contract init` `Q1` autofill, non-recursive `heal` reviewer warning, `heal` own-oracle suggestion (never coaching `--oracle <last_cmd>`), `_search_run_round` `{ test_cmd\n} && { oracle_cmd\n}` combined mutation check, and `MARKER` reuse in `_heal_plan`.
- Closed-loop 3-call core: `status` auto-routes & surfaces matching lessons; `check` folds diff-scoped `quality` (`HIGH` blocks in Rigorous / `--strict-quality`) + inline `heal` + `STUCK` loop-breaker + `learn harvest` hints; `learn prune` predicate-safe cleanup; opt-in `templates/apex-hook.json`.
- **Phase 2 live local validation (`inkling-2-mini`, `think=off`, `ctx=65536`, all leak-clean):**
  - **12-cell shuffled blind 3-arm non-ceiling suite** (`bench/results/phase2-nonceiling/` — `medium-config-layers`, `medium-rate-limiter`, `hard-auth-isolation`, `hard-state-migration`): `without` `2/4` (`0.9479`, `88,661` tok, `489.4 s`) · `checklist` `2/4` (`0.9479`, `130,328` tok, `781.7 s`) · `with` Apex `1/4` (`0.9340`, `366,856` tok, `1,318.6 s` incl. `600.5 s` recursive-`review-run` timeout). Note: both `hard-auth-isolation` and `medium-rate-limiter` failed the **exact same** edge case in all 3 single-shot arms!
  - **Postfix `mutate` proof** (`bench/results/phase2-postfix/`): `hard-state-migration/with` drove `inkling-2-mini` from **55% (11/20) → 100.0% (20/20 killed, 0 survivors)**, `contract` `8→3`, `check` `3→1`, `review-run` `3→0`; `hard-auth-isolation/with` dropped `review-run` `3→0` and `contract` `7→4` (both still hit `600 s` cap).
  - **Live oracle-assisted `apex search -n 1 --rounds 2` proof** (`bench/results/phase2-search-proof/`): on `medium-rate-limiter` (where all 3 single-shot arms plateaued at `0.8750`), **both** `c1` and `c2` passed `oracle` (`1.0000`) on round 1; after fixing combined `{ test\n} && { oracle\n}` mutation, **`c1` passed round 2 with `ok: true`, `test: pass`, `oracle: pass`, `diff: 0/0`, `mutation: 20/20 killed (100.0%)` in `4m58s`!**

### Still open (honestly tracked)
- **Biggest remaining gap:** running a statistical **`n≥3` multi-model non-ceiling benchmark** with Docker isolation, native thinking, **`frontier-ref` (`codex-cli` / Claude)**, and blind `checklist` vs `apex-oracle`+`search` comparisons (no paid quota spent without authorization).
- **Local blind efficiency gap:** single-shot `with` without an independent oracle still costs `2×–4×` tokens on `inkling-2-mini` (`n=1`, high task variance — `medium-config-layers` flipped `18/18` vs `17/18` in Phase 1 and `17/18` vs `18/18` in Phase 2).
