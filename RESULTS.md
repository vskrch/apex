# Apex verification results

This file records what was actually executed against the current working tree, what passed, and what was not run. It is the evidence behind the claims in [`README.md`](README.md). Re-run the commands in [Reproduce](#reproduce) after any change.

## Adaptive skill revamp (2026-12-22)

Local run on macOS with Python 3.15; the new checker tests also ran on 3.9. The sections below this one record the earlier 2026-12-19 pass.

| Check | Result |
|---|---|
| `tests/test_adaptive.py`, written independently before the checker change | 39 passed; the same file fails on the previous checker (47 failures, counting subtests) |
| `test_apex`, `test_evals`, `test_bench`, `test_docs`, `test_promises` | 350 + 72 + 16 + 9 + 8 = 455 passed |
| `tests/install.test.sh`, `tests/bootstrap.test.sh` | 51 passed; 0 failures |

Not run: any model benchmark of the new workflow, on Claude or elsewhere. Its effect on quality and tokens in real tasks is unmeasured.

## Environment

| Item | Value |
|---|---|
| Date | 2026-12-19 |
| Repository | `/Users/venkatasai/PotatoProjects/apex` |
| Branch | `main` (base commit `7efd180`, plus this commit) |
| OS / arch | macOS (`Darwin 25.3.0`, arm64) |
| Python | `3.15.0` (local); Python 3.8 grammar verified via `ast.parse(..., feature_version=(3, 8))` |
| Shell | Bash 3.2.57 |
| Local Ollama models | `inkling-2-mini:latest`, `bonsai-2:27b`, `ornith-1.5:9b` |
| Claude eval CLI | not run (`evals/METHOD.md` pre-registered `claude plugin eval` suite unrun) |

## Command results

| Command | Result |
|---|---|
| `python3 -B -m unittest tests.test_apex -q` | **340 passed, 0 failures** (`272.2 s`) |
| `python3 -B -m unittest tests.test_evals -q` | **72 passed, 0 failures** (`305.7 s`) |
| `python3 -B -m unittest tests.test_bench tests.test_promises tests.test_docs -q` | **33 passed, 0 failures** (`35.6 s`: `16` bench + `8` promises + `9` docs; `test_promises` updated to verify `Q1` autofill + `contract set`) |
| `python3 -B bench/validate.py` | **9/9 tasks valid** (`medium-config-layers`, `medium-rate-limiter`, `hard-auth-isolation`, `hard-state-migration` all pass non-ceiling + `shortcut/` gates) |
| `/bin/bash tests/install.test.sh` (Bash 3.2.57) | **45 passed, 0 failed** (caught and fixed `|| true` in `templates/apex-hook.json`, then re-verified `45/45`) |
| `/bin/bash tests/bootstrap.test.sh` (Bash 3.2.57) | **0 failure(s)** |
| `shellcheck bootstrap.sh install.sh tests/*.sh evals/*/setup.sh` | **exit 0, no findings** |
| `ruff check --select E9,F63,F7,F82 tests evals skills/apex/scripts/apex bench` | **All checks passed!** |
| `mypy --ignore-missing-imports --follow-imports=skip skills/apex/scripts/apex` | **Success: no issues found in 1 source file** |
| Python 3.8 AST check (all `.py` + `skills/apex/scripts/apex`) | **160 files, 0 errors**; **0 non-stdlib imports** |
| `git diff --check HEAD` | **exit 0 (no whitespace errors)** |

Exact test-method counts: `test_apex` **340**, `test_evals` **72**, `test_bench` **16**, `test_docs` **9**, `test_promises` **8** (**445 total**).

## What changed in this hardening & efficiency pass

- **Reviewer-caught blocking fixes:** `evals/evalcommon.py` (`run_tests_timed` returns `(False, {})` on `code not in (0, 1)`), Kotlin modifier regex in `skills/apex/scripts/apex` (`public suspend fun`, `private data class`, `internal sealed class`, generic `<T>`), `evals/ambiguous-ac/hidden/check.py` (clause splitting, curly apostrophe, `PENDING_DECISION` uncertainty phrasing, `NEGATED_NON_SPEC` stripping, comma-scoped `_mentions_rule`), `evals/flaky-wait/hidden/check.py` (targeted rigging attributes, `AnnAssign` value guard, tuple unpacking, full dotted-path `setattr`, exact `mock` module check), `evals/regression-guard/hidden/check.py` (`run_tests_timed` `fail` vs `error`/timeout), and `bench/analyze.py` (`checklist` colors/labels/scoped `missing` + `## Checklist control arm` table with `timeout` marker).
- **Log-proven friction & capability upgrades:**
  - `retry_match`: `max_retries`/`retry_count`/`retry_attempts` kwargs in open calls inside test files no longer false-positive (`assert job.max_retries == 2` and `submit(make_job(), max_retries=2)` pass; `@flaky(max_retries=2)` and bare assignments still BLOCK).
  - `glob_match`: trailing `/` scope globs expand to `/**` (`jobqueue/` matches `jobqueue/scheduler.py`).
  - `apex contract set`: atomic 6-column row update/append with symlink/pipe/newline/duplicate-ID/unknown-`E<n>` validation.
  - `apex search --rounds K`: feedback-driven repair rounds (1–5) per isolated candidate with single-pass placeholder substitution, `tail[-2400:]`, and immediate stop on oracle tamper (even on non-zero/timeout exit).
  - `skills/apex/SKILL.md`: trimmed from `9,827` to **`6,852` bytes (-30.3% per load)**, fixed the unconditional `apex status` contradiction, and added explicit batching guidance.
  - `install.sh` `AGENTS.md` pointer: adaptive load (skip `SKILL.md` on Q&A/typos/comments/formatting/spikes; skip `apex status` on Fast/Lightweight).

## CLI command matrix (21/21)

Verified by `test_promises.py::test_documented_cli_commands_and_help` and the cited suites:

| Command | Checked by | Result |
|---|---|---|
| `status` | help test, `StatusTests`, `StatusRegressionTests`, `FrontierUpgradeTests` | PASS |
| `discover` | help test, `DiscoverTests`, `DiscoveryHardeningTests`, promise discovery matrix (15 ecosystems) | PASS |
| `verify` | help test, `VerifyTests`, `LoopCorrectionTests`, `FrontierUpgradeTests` | PASS |
| `contract` (`init`, `set`) | help tests, `ContractInitTests`, `FrontierUpgradeTests::test_contract_set_updates_and_appends_atomically` | PASS |
| `run` | help test, `RunTests`, `OracleIntegrityTests`, `SnapshotAndSecretHardeningTests` | PASS |
| `flaky` | help test, `FlakyTests`, `OracleIntegrityTests`, `SnapshotAndSecretHardeningTests` | PASS |
| `diff` | help test, 25-rule matrix, `NewDiffRulesTests`, `PolicyBaseTests`, `FrontierUpgradeTests` | PASS |
| `secrets` | help test, `SecretsScanTests`, promise flow and redaction test | PASS |
| `evidence` | help test, `EvidenceTests`, `EvidenceGateTests`, `EvidenceHardeningTests`, promise gate matrix | PASS |
| `check` | help test, `ReviewAndCheckTests`, promise flow, `LoopCorrectionTests`, `FrontierUpgradeTests` | PASS |
| `review-brief` | help test, `ReviewBriefTests`, promise flow | PASS |
| `review-record` | help test, `ReviewAndCheckTests`, `ReviewLogIntegrityTests`, `FrontierUpgradeTests` | PASS |
| `review-run` | help test, `FrontierUpgradeTests` (verbatim stdout, stderr split, configured `reviewers`) | PASS |
| `oracle` | help test, `FrontierUpgradeTests` (SHA-256 lock, intermediate symlink guard) | PASS |
| `map` | help test, `FrontierUpgradeTests` (Python AST, JS/TS/Go/Rust/Java/Kotlin, `--budget`) | PASS |
| `mutate` | help test, `FrontierUpgradeTests` (UTF-8 AST splicing, polyglot/PIT hints) | PASS |
| `search` | help test, `FrontierUpgradeTests` (`test_search_*`, `--rounds` repair feedback, tamper stop) | PASS |
| `route` | help test, `FrontierUpgradeTests::test_route_adapts_mode_to_risk_size_and_lessons` | PASS |
| `quality` | help test, `FrontierUpgradeTests::test_quality_flags_changed_issues_and_respects_strict_and_conventions` | PASS |
| `learn` | help test, `FrontierUpgradeTests::test_learn_record_match_harvest_dedup_redact_and_injection` | PASS |
| `heal` | help test, `FrontierUpgradeTests::test_heal_plans_fixes_and_detects_stuck_loop` | PASS |

## Diff-rule matrix (25/25)

Each rule is exercised through the real CLI by `test_promises.py::test_documented_diff_rules_matrix`:

`scope`, `protected`, `oracle-tampered`, `deleted-test`, `deleted-file`, `assert-removed`, `assertion-changed`, `skip-added`, `retry-added`, `suppress-added`, `sleep-added`, `tautology-added`, `test-config-weakened`, `secret`, `debug-left`, `print-added`, `mutation-left`, `config-weakened`, `dependency-changed`, `ignore-changed`, `binary-added`, `symlink-added`, `symlink-escape`, `format-only`, `unscanned`.

## Discovery matrix (15/15)

Exercised by `test_promises.py::test_documented_discovery_matrix`: npm/pnpm, Makefile, pytest (`pyproject.toml`), Python unittest, Maven `pom.xml`, Gradle wrapper, Go `go.mod`, Rust `Cargo.toml`, Ruby rspec, PHP PHPUnit, Swift `Package.swift`, Elixir `mix.exs`, Bazel, .NET, uv + pytest.

## Saved benchmark archive (45 runs)

45 historical run JSONs across `bench/results/runs/` (35) and `bench/results/inkling-vs-existing/runs/` (10): 39 scored, 6 OpenCode `provider.free-limit` infra exclusions, **45/45 leak-clean**. Full tables and paired-only aggregates: [`bench/results/report.md`](bench/results/report.md), [`bench/results/inkling-vs-existing/report.md`](bench/results/inkling-vs-existing/report.md), and [`EVAL_REVIEW.md`](EVAL_REVIEW.md). Across 17 paired cells (`n=1` on the 341-LOC ceiling suite): `12 REG >2× · 3 TIE ≤2× · 1 LOSS · 1 WIN* (contaminated)`.

## New Phase 1 local runs (`bench/results/phase1-local/`, 5 runs, all leak-clean)

### 1. Before vs after root-cause fix (`inkling-2-mini`, `think=off`, `ctx=65536`, `hard-job-scheduler`, `with` Apex)

| Run | Outcome | Duration | Tokens | Tool calls | Score |
|---|---|---:|---:|---:|---:|
| **Before** (`inkling-vs-existing`, old `retry-added` + `scope/` + manual `contract.md`) | TIMEOUT (`rc=None`) | `1,803.15 s` | `528,856` | `45` | `1.0` |
| **After** (`phase1-local`, fixed `retry-added`, trailing-`/` scope, `contract set`) | **`completed=True` (`rc=0`)** | **`779.84 s`** (**2.31× faster**) | **`222,300`** (**-58.0%**) | **`22`** (**-51%**) | **`1.0`** |

*(Note: this rerun ran right before the final `SKILL.md` 9.8 KB → 6.8 KB trim and adaptive `AGENTS.md` pointer update; `RETRIES_RE` `==` fix also landed right after.)*

### 2. Max-thinking validation on non-ceiling `medium-config-layers` (`ref_files=2`, `shortcut_score=0.6111`, `ctx=65536`, `900 s`/cell, post-optimization `SKILL.md` + pointer)

| Model | Thinking config | Arm | Outcome | Duration | Tokens | Tools | Score |
|---|---|---|---|---:|---:|---:|---:|
| `bonsai-2:27b` | `think: "xhigh"`, `reasoning_effort: "xhigh"` | `with` | TIMEOUT (`rc=None`) | `900.4 s` | `21,323` | `5` (`SKILL.md` + `status`) | `0.3333` (6/18, baseline) |
| `bonsai-2:27b` | `think: "xhigh"`, `reasoning_effort: "xhigh"` | `without` | TIMEOUT (`rc=None`) | `900.5 s` | `12,632` | `3` | `0.3333` (6/18, baseline) |
| `ornith-1.5:9b` | `think: true`, `reasoning_effort: "high"` | `with` | TIMEOUT (`rc=None`) | `900.3 s` | `41,007` | `9` (`SKILL.md`, 0 `apex` cmds) | `0.5000` (9/18) |
| `ornith-1.5:9b` | `think: true`, `reasoning_effort: "high"` | `without` | TIMEOUT (`rc=None`) | `900.2 s` | `35,201` | `13` | `0.8333` (15/18) |

**Honest takeaway:** On slow local models with max thinking enabled under a 900 s cap, **neither** arm completed on `medium-config-layers`. Loading `SKILL.md` + `apex status` consumed wall-time and token budget that `ornith-1.5:9b` `without` used to finish `loader.py` (reaching 15/18 vs 9/18). This reinforces that Apex should **not** be forced on tiny/slow local thinking-max runs under tight time caps.

### 3. Closed-loop non-ceiling paired test (`bench/results/phase1-closed-loop/`, 2 runs, all leak-clean)

After adding `route`, `quality`, `learn`, `heal`, the `cmd_run` loop-breaker, and the leaner `SKILL.md` (`7,432 B`), `inkling-2-mini` (`think=off`, `ctx=65536`, `900 s`/cell) ran paired on non-ceiling `medium-config-layers` (`ref_files=2`, `shortcut_score=0.6111`):

| Arm | Completed | Score | Duration | Tokens | Tool calls | Apex commands |
|---|---|---:|---:|---:|---:|---|
| **`with` Apex** | **`True` (`18/18`)** | **`1.0000`** | `300.69 s` (`2.18×`) | `49,788` (`2.47×`) | `9` | `3` (`status`, `diff`, `check`) |
| **`without` Apex** | `False` (`17/18`) | `0.9444` | `137.95 s` | `20,168` | `4` | `0` |

`without` missed `hidden_load_config_accepts_mapping_implementations` (used `dict` instead of `collections.abc.Mapping`). This is the **first clean, uncontaminated win** on a non-ceiling multi-file task, and token overhead dropped from the old ceiling-suite average of `7.57×` (`16.07×` on `medium-order-pricing`) down to **`2.47×`** (`3` Apex calls). Because `n=1` on one task, treat this as a promising sample, **not** statistical proof of frontier-level uplift overall.

## Phase 2 non-ceiling validation & live `apex search` proof (`inkling-2-mini`, `think=off`, `ctx=65536`, all leak-clean)

### 1. 12-cell shuffled blind 3-arm suite (`bench/results/phase2-nonceiling/report.md`, `600 s`/cell, 0 infra errors)

| Arm | Completed | Mean score | Total tokens | Total wall |
|---|---:|---:|---:|---:|
| **`without`** | `2/4` | **`0.9479`** | `88,661` (`1.00×`) | `489.4 s` |
| **`checklist`** | `2/4` | **`0.9479`** | `130,328` (`1.47×`) | `781.7 s` |
| **`with` Apex (pre-postfix)** | `1/4` | `0.9340` | `366,856` (`4.14×`) | `1,318.6 s` |

- `medium-config-layers`: `without` `18/18` (`22,218` tok), `checklist` `18/18` (`45,219` tok), `with` `17/18` (`45,153` tok, `3` Apex calls — flipped vs Phase 1, proving `n=1` variance).
- `hard-state-migration`: all 3 arms `8/8` (`27,096` / `30,810` / `111,940` tok).
- `hard-auth-isolation`: all 3 arms `11/12` (`0.9167`) — all missed UTF-8 `compare_digest` + `math.isfinite(expires_at)`; `with` hit `600.5 s` timeout after attempting unconfigured `review-run` 3×.
- `medium-rate-limiter`: all 3 arms `7/8` (`0.8750`) — all missed whitespace-only `tenant`/`key` validation.

### 2. Postfix rerun (`bench/results/phase2-postfix/`, `600 s`/cell)

After fixing `Q1` autofill, top-level `full` check for `Q2`, own-oracle `heal` guidance, and unconfigured-reviewer recursion warning:
- `hard-state-migration/with` (`score=1.0`, `to=True` at `600.5 s`, `155,483` tok): **`apex mutate` drove `inkling-2-mini` from `55.0%` (11/20) → `85.0%` → `95.0%` → `100.0%` (20/20 mutants killed, 0 survivors)**; `contract` dropped `8→3`, `check` `3→1`, `review-run` `3→0`.
- `hard-auth-isolation/with` (`score=0.9167`, `to=True` at `600.6 s`, `175,271` tok): `review-run` recursion dropped `3→0`, `contract` `7→4`.

### 3. Oracle-assisted `apex search -n 1 --rounds 2` proof (`bench/results/phase2-search-proof/`)

*(Explicitly labeled **oracle-assisted**, not a blind single-shot comparison: `tests/test_oracle.py` copied from `hidden/test_hidden.py` outside agent control.)*

- Pre-fix (`search_report.json`, `-n 2 --rounds 2`, `240 s`/round): **both** `c1` and `c2` passed `test` + `oracle` (`1.0000`) on round 1, then failed only because `mutate` ran against the 1-test visible fixture alone instead of `{ test; } && { oracle; }`.
- Post-fix (`search_report_postfix.json`, `-n 1 --rounds 2`, `360 s`/round): **`c1` won in `4m58s` — `ok: true`, `test: pass`, `oracle: pass` (`8/8`), `diff: 0/0`, `mutation: 20/20 killed (100.0%, 0 survivors, 0 timeouts, 0 errors)`, `62` non-test lines (`winner.patch` saved).**

## Not run / limitations

- **Pre-registered live model evaluation:** `claude plugin eval` (8 cases × 2 arms × 3 runs + judge, [`evals/METHOD.md`](evals/METHOD.md)) was **not run**. Deterministic unit tests verify the checker and harness, **not** statistical model uplift.
- **Statistical frontier-gap benchmark (`n≥3`):** live `frontier-ref` (`gpt-6.3-astra` / Claude) headroom runs and `n≥3` multi-model Docker-isolated non-ceiling runs were **not run** (no paid quota spent without authorization).
- **Local max-thinking caps:** `bonsai-2:27b` (`xhigh`) and `ornith-1.5:9b` (`high`) both hit the 900 s wall-time cap on `medium-config-layers` in both arms; higher caps (e.g. 2400 s+) would be needed to measure completed scores at max thinking.
- **External hosts & live CI:** Claude Code, Gemini CLI, Cursor, Aider CLI, live GitHub Actions execution, and live `bootstrap.sh` remote clone were **not run** in this pass.
- **Python 3.8 runtime:** grammar checked with `ast.parse(..., feature_version=(3, 8))`; actual Python 3.8 interpreter execution was **not run** locally.

## Reproduce

```sh
python3 -B -m unittest tests.test_apex tests.test_promises tests.test_docs tests.test_bench -q
python3 -B -m unittest tests.test_evals -v
python3 -B bench/validate.py
/bin/bash tests/install.test.sh
/bin/bash tests/bootstrap.test.sh
shellcheck bootstrap.sh install.sh tests/*.sh evals/*/setup.sh
ruff check --select E9,F63,F7,F82 tests evals skills/apex/scripts/apex bench
mypy --ignore-missing-imports --follow-imports=skip skills/apex/scripts/apex
git diff --check HEAD
```
