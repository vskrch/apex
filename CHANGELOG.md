# Changelog

All notable changes to Apex are documented here. Versioning tracks [`.claude-plugin/plugin.json`](.claude-plugin/plugin.json).

## Unreleased

### Changed: one adaptive skill
- `SKILL.md` is now an intent router. New playbooks: `implement`, `triage`, `design`, `explore`, `handoff` (replaces `context`) and `rigorous`. `debugging`, `code-review` and `planning` were rewritten.
- Ordinary work no longer needs a contract: tests, then `apex check --diff-only --no-record`. Contracts, independent tests and review are for risky changes. `apex route` follows this, and a missing test command alone no longer means Rigorous.
- `apex diff` now catches Python tests disabled by a name prefix and tests that return early, and shows the old and new expectation when assertions change.
- Fewer false alarms: assertions consolidated into a literal table, platform skips that still run here, and `noqa: F401` in `__init__.py`.
- `apex evidence` rejects a few oracles known never to fail, such as `git status` and `true`. `apex check --diff-only --no-record` lists quality findings.

### Added
- **3-call closed-loop integration (`status` + `check`):** `apex status` automatically prints `route:` (mode, risks, budget, clean-tree re-check hint) + ≤3 matching `lesson:` lines; `apex check` automatically runs diff-scoped `quality` (`HIGH` blocks in `Rigorous` or `--strict-quality`), inline `heal` commands on failure (respecting `--no-record` read-only guarantees and avoiding recursive unconfigured reviewer invocations), and `learn harvest` hints on pass.
- **`apex learn prune [--apply] [--json]`:** predicate-safe glob pruning (handles `sig` collisions and empty `sig` safely under `guard_state`).
- **Opt-in hook template:** `skills/apex/templates/apex-hook.json` (zero `|| true`, passes self-scan).
- **Three new non-ceiling multi-file benchmark tasks** (`bench/validate.py` **9/9 OK**): `hard-auth-isolation` (UTF-8 `compare_digest`, `math.isfinite` expiry, tenant RBAC), `hard-state-migration` (idempotent atomic rollback), and `medium-rate-limiter` (thread-safe sliding window).
- **Phase 2 live local validation (`inkling-2-mini`, all leak-clean):**
  - `bench/results/phase2-nonceiling/`: 12-cell shuffled blind 3-arm non-ceiling suite + generated `report.md` / SVGs (`without` `2/4` `0.9479` `88.7k` tok · `checklist` `2/4` `0.9479` `130.3k` tok · `with` `1/4` `0.9340` `366.9k` tok).
  - `bench/results/phase2-postfix/`: `hard-state-migration/with` hit **20/20 (100.0%) mutation score** (up from 55%); `review-run` recursion dropped `3→0`, `contract` `8→3`/`7→4`.
  - `bench/results/phase2-search-proof/`: oracle-assisted `apex search -n 1 --rounds 2` broke through the `0.8750` single-shot wall on `medium-rate-limiter` (**`ok: true`, `oracle: pass`, `diff: 0/0`, `20/20` mutants killed** in `4m58s`).

### Fixed
- Bootstrap supports full commit pins. Installation rejects empty targets and stages replacements before overwriting files.
- Routing recognizes agent instructions and task risks, respects active contracts and reuses the status snapshot. The skill now works through one testable behaviour at a time.
- `cmd_contract_init` autofills `` `<suite command>` `` from `.apex/config.json` `commands.test.run` (rejects `|`/`\n`/`\r`/`` ` ``) and prints an advisory note when `--scope` excludes tracked repository test files.
- `_heal_plan` uses top-level `e.get("full") is True` for `Q2`, never suggests overwriting a row's oracle with an unrelated `fresh_run`, backs up malformed `contract.md` before `--force`, warns against recursive review when no reviewer is configured, and prints the exact `## Exceptions` line format for `BLOCK scope` without encouraging fake approval or `start.json` overwrites.
- `_search_run_round` runs `mutate` against `{ test_cmd\n} && { oracle_cmd\n}` instead of the tiny visible `test_cmd` alone.
- `apex quality` detects multi-line JS/TS/Java/Kt/Go empty `catch {}` and collapses `duplicate-block` by `(file1, line1, file2, line2)` pair.
- `bench/harness.py` catches `IncompleteRead`/`HTTPException`/`OSError` cleanly on Ollama shim teardown; `bench/analyze.py` uses dynamic `simple/medium/hard` counts.

### Earlier in Unreleased
- **Four closed-loop engineering commands** (17 → 21 total, Python 3.8+ stdlib-only, `Hardening Diff Reviewer: APPROVE`):
  - `apex route`: deterministic adaptive router (`fast`/`light`/`standard`/`rigorous`) with exact risk triggers, literal `./` normalization, `.apex/config.json`/CI/`Dockerfile.*`/`.env.*` detection, `docs_only` priority, command plan, budget, and ≤3 matching lessons.
  - `apex quality`: diff-scoped codebase standards analyzer (`silent-except` incl. Python `...` and JS/TS/Java/Kt/Go comment-scrubbed empty catches, `mutable-default`, `function-complex` with `elif`-aware nesting, `duplicate-block`, `convention-drift`; `--strict` exits `1` on `HIGH`).
  - `apex learn record|match|harvest|list`: structured, evidence-backed, redacted, symlink-guarded (`guard_state`) repo memory in `.apex/lessons.md` with newline/HTML-comment/slug validation, `\u002d\u002d` escaping, repo-wide lesson matching, and auto-injection into `map` (text + JSON), `route`, and `review-brief`.
  - `apex heal` + `cmd_run` loop-breaker: blocker-to-command repair planner (safe `scope` guidance, visible advisory `quality_high` items, `work/heal.json` symlink guard + `STUCK` fingerprint detector) and repeated-failure `LOOP DETECTED` warning using `entry["summary"]`.
- **Clean non-ceiling paired signal (`bench/results/phase1-closed-loop/`):** `inkling-2-mini` on `medium-config-layers` flipped from `17/18` (`completed=False`, `20,168` tok, `without`) to **`18/18` (`completed=True`, `49,788` tok = `2.47×`, `3` Apex calls, `with`)**; `n=1`, leak-clean.

### Earlier in Unreleased
- **`apex contract set <ID>`:** atomic row update/append in `.apex/work/contract.md` (validates symlinks, `|`/newlines, duplicate IDs, and unknown `E<n>` evidence IDs; preserves `start.json` and leaves `N/A`/`manual*`/`review:*` unquoted).
- **`apex search --rounds K` (1–5):** redacted failure-feedback repair loop per isolated candidate with single-pass placeholder substitution, `tail[-2400:]`, and immediate stop on oracle tamper (including non-zero/timeout agent exits).
- **`bench/harness.py`:** `think` boolean/level-string proxy support (e.g. `think: "xhigh"` for `bonsai-2:27b`), `reasoning_effort`, isolated 65k-context Ollama server for thinking-on runs, and `search` in `APEX_CMD_RE`.
- **Phase 1 local validation (`bench/results/phase1-local/`):** 5 leak-clean runs — `inkling-2-mini` `hard-job-scheduler` before/after (**`1,803 s` timeout / `528,856` tok → `779.8 s` `rc=0` / `222,300` tok, -58% tokens**) plus `bonsai-2:27b` (`xhigh`) and `ornith-1.5:9b` (`high`) on non-ceiling `medium-config-layers`.

### Fixed
- **Log-proven efficiency & accuracy bugs:** `retry_match` no longer blocks domain kwargs inside open calls (`submit(make_job(), max_retries=2)`) or `==` assertions (`assert job.max_retries == 2`); trailing `/` scope globs (`jobqueue/`) expand to `/**`.
- **Adaptive, token-lean loading:** trimmed `skills/apex/SKILL.md` from `9,827` to `6,852` bytes (-30.3% per load), fixed the unconditional `apex status` contradiction, added batching rules, and updated `install.sh`'s `AGENTS.md` pointer to skip `SKILL.md`/`status` on Fast/Lightweight work.
- **Review hardening fixes:** `evals/evalcommon.py` `run_tests_timed` returns `(False, {})` on `code not in (0, 1)`; Kotlin multi-modifier/generic symbol regex; `evals/ambiguous-ac/hidden/check.py` clause splitting/negation/uncertainty phrasing; `evals/flaky-wait/hidden/check.py` targeted rigging attributes + `AnnAssign` value guard + dotted `setattr`; `evals/regression-guard/hidden/check.py` `run_tests_timed` `fail` vs `error`/timeout; `bench/analyze.py` scoped `checklist` arm + `timeout` marker.

### Earlier in Unreleased
- **`apex search`** (17th CLI command): deterministic Best-of-N tournament in isolated snapshot copies with `{task}`/`{workspace}` argv templates, frozen oracle-file integrity checks, configured test/oracle commands, fresh `diff --policy-from-base` gate, diff-scoped mutation gating, redacted per-candidate logs/`report.json`/`winner.patch` under `.apex/work/search/<run-id>/`, and no edits to the parent tree.
- **Config-driven reviewer commands** in `apex review-run`: when `-- CMD` is omitted, `reviewers[NAME]` from `.apex/config.json` (argv list or shlex-split string, `{brief}` substitution, no shell) is used; this repo wires `reviewers.codex = ["codex", "exec", "-s", "read-only", "-"]`. Explicit `-- CMD` still overrides; malformed/missing config fails closed.
- **Benchmark Phase 1 increment:** `codex-cli` frontier backend + `bench/models.frontier.json` (`frontier-ref`), non-ceiling validation gate (`meta.json` `"non_ceiling": true`, ≥2 hidden failures, ≥2 reference source files, `shortcut/` overlay), and the multi-module `medium-config-layers` candidate task.
- **Hardening WIP lands:** `review-run` stderr separation (verdict parsing never reads stderr); Kotlin `map` symbols and `--budget` validation; non-Python `mutate` hints; `analyze.py` checklist arm; `evalcommon.py` path-prefix and runner-status fixes; installer `--uninstall` assertion for `apex-oracle.md`.

### Fixed
- `ambiguous-ac` eval conflict detector accepts "pending a decision"/"which should apply" formulations while still requiring a conflict predicate for bare rule restatements.

## 1.0.0 — 2026-12-19

### Added
- **Four new frontier-quality CLI commands** (12 → 16 total, single-file stdlib-only Python 3.8+):
  - `apex map`: ranked Python AST (plus regex fallback for JS/TS/Go/Rust/Java) symbol, caller, test-file, and monorepo sub-package map.
  - `apex mutate`: diff-scoped Python AST mutation testing in an isolated copy with UTF-8 byte-offset splicing, comment-masked operator swaps, and `PYTHONDONTWRITEBYTECODE=1`.
  - `apex oracle lock|status|clear`: SHA-256 locks for independently authored frozen test files, enforced by unwaivable `oracle-tampered` `BLOCK` rule (24 → 25 diff rules), including intermediate directory symlink checks.
  - `apex review-run`: regenerates `review-brief.md`, runs an independent read-only reviewer command directly with non-blocking stdin streaming, checks tree/contract integrity and exit status, and records verbatim output with `runner_sha`.
- **Fresh-context test author subagent** (`agents/apex-oracle.md`), installed/uninstalled alongside `agents/apex-reviewer.md`.
- **Reusable composite GitHub Action** (`.github/actions/apex-check/action.yml`) for one-click CI enforcement with `--policy-from-base`.
- **Zero-ceremony `Fast / Spike` mode** in `skills/apex/SKILL.md` and narrowed trigger description to avoid ceremony tax on typos, comments, formatting, and throwaway spikes.
- **Comprehensive documentation & cyberpunk visual suite:** [`PRD.md`](PRD.md), [`EVAL_REVIEW.md`](EVAL_REVIEW.md), revamped [`README.md`](README.md), bespoke illustrations/cartoons, and data-exact SVG graphs computed directly from all 45 saved benchmark JSON records.
- **Benchmark harness & analyzer upgrades:** paired-only deltas/ratios with `record_tokens` filtering (`bench/analyze.py`), OpenCode native `tool=skill` marker detection, `final_attempt_duration_s`, and budget-matched `--arms checklist` control arm (`bench/harness.py`).

### Fixed
- Shell-quoting breakout check across **all** occurrences of `{target}` / `{brief}` in `apex verify` and `apex review-run`.
- `--policy-from-base` + contract `Scope:` mismatch in `apex check` without weakening local `apex evidence` scoping.
- Bidirectional >64 KB pipe deadlock in `_execute(..., stdin_bytes=...)` (now streams stdin via daemon writer thread started after stdout reader).
- `wants_full_diff` accepting `python3 .agents/skills/apex/scripts/apex diff`.
- `PLACEHOLDERS` substring bug (replaced bare `"env"` with `"env_"`), `URL_CRED_RE` placeholder handling, `mutation-left` downgraded to `WARN` in docs (`.md`/`.rst`/`.txt`), NUL-byte `SOURCE_EXT` `unscanned` warning, `--no-textconv --submodule=short`, `git_run` env stripping, positive-finite `--timeout` validation, Mocha `0 passing (` anchor, Go/Cargo/Maven/PHPUnit/Swift/Playwright zero-test detection, expanded `requires_review()`, stricter `## Proof limits`, case-insensitive reviewer keying, `package_version()` in `status`, `os.path.lexists` on `contract_path`, `write_all_fd` + `O_NOFOLLOW` + `mkstemp`.
- `install.sh` symlink-safe `--force` replacement and `file_state` symlink handling, plus `uninstall_agent_file` removing `:`-delimited parsing.
- Non-discriminating `--policy-from-base` inline-waiver test in `tests/test_apex.py` (now verifies `sleep-added` waiver vs trusted base).

### Evaluation status
- **45 saved benchmark records** (39 scored, 6 `provider.free-limit` infra exclusions, **45/45 leak-clean**), including complete 5×2 Inkling 2 Mini coverage.
- Pre-registered decision rule on 17 paired cells: **12 cost regressions (`>2×` tokens, 0 gain)**, **3 ties (`≤2×`)**, **1 loss**, **1 contaminated win** (Ornith `simple-parse-size` baseline `rc=1` crash; `with` ran 0 `apex` commands).
- Full live Phase 1 non-ceiling multi-file benchmark (`n≥3`, `frontier-ref`, `checklist` arm) remains next up.
