# Changelog

All notable changes to Apex are documented here. Versioning tracks [`.claude-plugin/plugin.json`](.claude-plugin/plugin.json).

## Unreleased

### Added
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
