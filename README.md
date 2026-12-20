<div align="center">

<img alt="Apex futuristic cyberpunk hero banner" src="docs/assets/cyber-hero.jpg" width="100%">

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/banner-dark.svg">
  <img alt="Apex: contract, change, verify, check, review" src="docs/banner-light.svg" width="100%">
</picture>

**A repository-scoped, zero-dependency engineering system for AI coding agents: risk-scaled SDLC autonomy, Done Contracts, frozen test oracles, AST mutation testing, 25 deterministic gates, and independent cross-model review.**

[![check](https://github.com/vskrch/apex/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/vskrch/apex/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-00ff9c.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-format-00f0ff)](https://agentskills.io/specification)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-ffb800?logo=python&logoColor=white)](skills/apex/scripts/apex)
[![CLI](https://img.shields.io/badge/CLI-21%20commands-ff2a85)](#running-apex-directly)
[![Rules](https://img.shields.io/badge/Diff%20Rules-25%20gates-9b5cff)](#what-it-enforces)

```sh
# One-click repo-scoped install (adds AGENTS.md pointer block)
curl -fsSL https://raw.githubusercontent.com/vskrch/apex/main/bootstrap.sh | bash -s -- --pointer
```

[One-Click Install](#install-into-a-repository) · [Useful vs Not](#where-apex-is-actually-useful--and-where-not-to-use-it) · [Cartoons & Architecture](#how-apex-stops-agent-shortcuts) · [Modes](#modes-and-lifecycle) · [CLI & Rules](#running-apex-directly) · [Eval Graphs & Numbers](#verified-benchmark--evaluation-results) · [PRD](PRD.md) · [Eval Review](EVAL_REVIEW.md)

</div>

---

## Where Apex IS actually useful — and where NOT to use it

> **Straight answer — no hype:** Apex is **not** a magic prompt that turns a normal model's weights into frontier intelligence. It is a **deterministic anti-shortcut harness and audit system** that catches sloppy behavior, separates test authoring from implementation, and proves claims with tree-bound evidence.

| | Details |
|---|---|
| **ACTUALLY USEFUL** | Risk-bearing code (auth, RBAC, secrets, payments, PII, migrations, concurrency, public APIs, dependencies, CI/CD, agent configs); unfamiliar multi-module repos (`apex map`); preventing `.skip`/`sleep()`/retries/suppressions/deleted assertions automatically via CI `--policy-from-base`; strengthening weak test suites (`apex oracle lock` + `apex mutate`); compliance/audit trails (`evidence --table`, `review-run`). |
| **DO NOT USE IT** | Typos, comments, formatting, pure Q&A, throwaway prototypes/spikes (use `Fast / Spike` mode or skip); aesthetic/UX/product-taste decisions; small ceiling tasks where your model already scores 100% under tight latency/cost budgets (**2.48×–7.57×** measured token overhead, up to **16.07×** for byte-identical code!); as a substitute for human merge authority or OS container sandboxing. |
| **HOW IT IMPROVES YOUR STUFF** | 1. **Fake `"tests pass"` → tree-bound `E<n>` receipts** (rejects stale runs, zero-test suites, tree mutation).<br>2. **Weak self-written tests → frozen `apex-oracle` tests + `apex mutate` + `apex search --rounds`** (drove `inkling-2-mini` from 55% → **100% mutation score** on `hard-state-migration` and broke through the `0.8750` single-shot wall on `medium-rate-limiter`!).<br>3. **Silent shortcuts → 25 deterministic diff blocks + diff-scoped `apex quality`** (folded into `apex check`; `HIGH` blocks in Rigorous).<br>4. **Manual thrashing → 3-call core loop** (`status` auto-routes & surfaces matching lessons; `check` auto-runs quality + inline `heal` + `STUCK` loop-breaker + `learn harvest` hints).<br>5. **Confirmation bias → `review-brief` + `review-run`** (strips maker notes, captures fresh read-only subprocess verdict directly).<br>6. **Session amnesia → `.apex/config.json` + `.apex/lessons.md`** (`learn record/prune`, committed with your repo; optional opt-in `templates/apex-hook.json`). |

### Autonomous coding

Give the host agent an outcome and constraints. Apex guides it through one observable behaviour at a time, from a failing test through a working change and review. It reuses the repo’s language, tests and module boundaries. These practices draw on [Matt Pocock’s engineering skills](https://github.com/mattpocock/skills). No additional skill pack, daemon or external service is required. The host supplies execution and any independent reviewer. Missing authority or proof blocks completion.

### Model-tier guide (from this repo's verified runs)

| Model / Tier | Best used for | Avoid |
|---|---|---|
| **Ornith 1.5 9B (local)** | Offline short focused tasks with strict timeouts | Long multi-file tasks or unattended Rigorous runs (loops, JSON tool-call crashes) |
| **Inkling 2 Mini (26.4B local)** | Local coding with `apex search --rounds` + frozen oracle (**1.0000, 20/20 mutants killed** on `medium-rate-limiter`; **100% mutation score** on `hard-state-migration`) and `Fast / Spike` on tiny edits | Blind single-shot Rigorous ceremony without an independent oracle or configured reviewer (`4.14×` tok vs `without` across 4 non-ceiling tasks; `1.47×` for 5-line `checklist`) |
| **OpenCode free models (DeepSeek / SubQ / Ember)** | Low-cost everyday coding (`DeepSeek Flash` had lightest tax: `2.48×` tok, `1.07×` time) | Tight SLAs (shared `provider.free-limit` dropped 6/30 cells); Ember looped to `1.097M` tok |
| **Frontier models (Claude / GPT frontier)** | Architecture, ambiguity, threat modeling, hard bugs, independent `review-run` | Don't burn frontier tokens policing `.skip`/`sleep()` — let `apex-check` CI handle it |

---

## How Apex stops agent shortcuts

<p align="center">
  <img src="docs/assets/cyber-cartoons-traps.jpg" alt="4-panel cyberpunk cartoon showing Apex blocking sleep(5), self-approve, leaked keys, and enabling verified handoff" width="100%">
</p>

*Top-left:* `time.sleep(5)` slapped on a flaky test → **BLOCKED**. *Top-right:* maker stamping its own `APPROVE` → bounced by an independent reviewer. *Bottom-left:* spilling API keys → vaporized by the secret scanner. *Bottom-right:* locked oracle vault + fresh independent check → clean ship.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.svg">
    <img alt="Apex 4-role repository-scoped architecture" src="docs/architecture-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  <img src="docs/assets/cyber-architecture-infographic.jpg" alt="Futuristic isometric cyberpunk infographic of Apex 5-stage engineering pipeline" width="100%">
</p>

---

## Modes and lifecycle

Risk overrides size. Use **`Fast / Spike`** so everyday edits pay zero ceremony tax; escalate up immediately when a risk trigger appears and never downgrade to finish.

<p align="center">
  <img src="docs/diagram-sdlc-modes.svg" alt="Apex 4-mode risk-scaled SDLC lifecycle and exit states" width="100%">
</p>

> **Risk triggers:** authentication or permissions, secrets or credentials, payments, personal data, data migrations or deletion, concurrency, public APIs, CI/CD or production config, agent configs (`.claude/`, `.agents/`, `.mcp.json`, `AGENTS.md`, `CLAUDE.md`), dependency changes, and new tool/MCP/network capabilities.

| Exit state | Meaning |
|---|---|
| `DONE` | Gate passes (`apex check` in Standard/Rigorous; clean `apex diff` in Lightweight; focused test in Fast/Spike) with fresh evidence and no blocking review finding. |
| `CONVERGED` | Two rounds produced no material improvement; lists what remains unmet. |
| `STUCK` | Two materially different approaches failed and root-cause analysis found no third. |
| `BUDGET` | Cap reached (`3` attempts per failure, `5` refine rounds, or a user limit). |
| `BLOCKED` | Needs access, info, permission, or a user-only decision — independent work completed first, question framed with options + recommendation. |

---

## What it enforces

The CLI checks recorded facts. Agents and reviewers still judge whether tests capture the real requirement and whether release approval exists. Full executed verification lives in [`RESULTS.md`](RESULTS.md) and [`EVAL_REVIEW.md`](EVAL_REVIEW.md).

| Failure mode | How Apex handles it | Checked by |
|---|---|---|
| **"Done" without proof** | Every `must` criterion needs a fresh `E<n>` run on the current tree with a matching oracle (accepts `python3 .agents/skills/apex/scripts/apex diff` too) | `apex evidence`, `apex check` |
| **Stale, zero-test or mutating runs** | Pre-run working-tree ID; rejects zero-test/all-skipped summaries across pytest, unittest, Jest, Mocha, Vitest, RSpec, Go, Cargo, Maven, PHPUnit, Swift, Playwright, Node/TAP; rejects tree mutation | `apex run`, `apex verify`, `apex flaky` |
| **Weak tests that cannot fail** | Fresh-context `apex-oracle` writes durable failing tests locked via SHA-256 (`oracle-tampered` blocks edits, deletes, and symlink swaps); diff-scoped AST mutation testing in an isolated copy | `apex oracle`, `apex mutate`, `apex diff` |
| **Test cheating & flakiness** | Blocks deleted tests, net-removed assertions, skips/only/todo, retries, fixed sleeps, tautologies, test-config weakening, and lint/type suppressions; measures flakes with `apex flaky` | `apex diff`, `apex flaky` |
| **Credentials & state tampering** | Secret/URL/default/filename blocks (placeholder-aware), `0600` redacted logs, `secrets --all`, `O_NOFOLLOW`, isolated temp git object store, `--no-textconv --submodule=short`, `config-weakened` | `apex diff`, `apex secrets`, `apex run` |
| **Self-review bias & stale approvals** | `review-brief` strips `Status`, `Evidence`, and `## Notes`; `review-run` invokes a read-only subprocess directly with non-blocking stdin streaming, verifying exit code + tree/contract stability | `apex review-brief`, `apex review-run`, `apex review-record` |
| **Slow blind exploration** | Ranked Python AST (plus JS/TS/Go/Rust/Java regex) symbol, reverse-caller, test-file, and monorepo sub-package map | `apex map` |

---

## Install into a repository

Requirements: `git`, `bash` (3.2+ supported), Python `3.8+`. Everything installs **inside your target repository** (plus an optional checkout under `${XDG_DATA_HOME:-~/.local/share}/apex` used by `bootstrap.sh`).

### One-click install

```sh
cd /path/to/your/repo

# Install Apex + add marked pointer block to AGENTS.md (and CLAUDE.md if present)
curl -fsSL https://raw.githubusercontent.com/vskrch/apex/main/bootstrap.sh | bash -s -- --pointer

# Preview first without writing anything
curl -fsSL https://raw.githubusercontent.com/vskrch/apex/main/bootstrap.sh | bash -s -- --pointer --dry-run

# Verify the installed checker from your target repository
python3 .agents/skills/apex/scripts/apex status
```

For teams and CI, set `REV` to a reviewed full commit SHA. Pin both the bootstrap script and its checkout. Use a separate `APEX_HOME` when switching to an older or unrelated commit.

```bash
set -o pipefail
curl -fsSL "https://raw.githubusercontent.com/vskrch/apex/${REV:?set REV to a reviewed 40-character commit SHA}/bootstrap.sh" |
  APEX_REF="$REV" bash -s -- --pointer
```

### One-click CI GitHub Action

Drop this into `.github/workflows/apex.yml` (pin to a full commit SHA in production):

```yaml
permissions:
  contents: read

jobs:
  apex-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: vskrch/apex/.github/actions/apex-check@main  # pin to full SHA in prod
        with:
          base-ref: origin/${{ github.base_ref }}
          policy-from-base: "true"
          run-secrets-all: "false"
```

### Local clone, upgrade & uninstall

```sh
git clone https://github.com/vskrch/apex.git ~/.local/share/apex
cd /path/to/your/repo
~/.local/share/apex/install.sh --pointer          # add --copy for Windows checkouts without symlinks
git -C ~/.local/share/apex pull --ff-only
~/.local/share/apex/install.sh --dry-run --force  # inspect conflicts and back up edits first
~/.local/share/apex/install.sh --force            # replace differing installed files
~/.local/share/apex/install.sh --uninstall        # remove skill, link, both agents, pointer blocks (add --purge to remove .apex/)
```

| Host | How it reaches Apex | Independent reviewer / oracle |
|---|---|---|
| **Claude Code** | `.claude/skills/apex` (symlink to `../../.agents/skills/apex`) | `.claude/agents/apex-reviewer.md` & `.claude/agents/apex-oracle.md` |
| **Codex CLI** | `.agents/skills/apex/` | `apex review-run --reviewer codex -- codex exec -s read-only -`, or store that argv under `reviewers.codex` in `.apex/config.json` and run `apex review-run --reviewer codex` |
| **Gemini CLI, Cursor, opencode** | `.agents/skills/apex/` | Fresh read-only session given `.apex/work/review-brief.md` |
| **Aider / other CLIs** | `aider --read .agents/skills/apex/SKILL.md` | Same `apex review-run` / fresh-session pattern |

---

## Running `apex` directly

```sh
APEX="python3 .agents/skills/apex/scripts/apex"

$APEX status                                                              # repo facts, version, commands, contract, review, evidence
$APEX map --query "checkout total"                                        # ranked symbols, callers, matching tests, monorepo packages
$APEX discover --write                                                    # detect stack commands into .apex/config.json
$APEX verify test lint                                                    # run & cache verified commands in .apex/work/verified.json
$APEX contract init --task "Reject expired tokens" --source "AUTH-42" --mode Rigorous --scope "src/auth/**,tests/auth/**"
$APEX oracle lock --files tests/auth/test_tokens.py                       # freeze independently authored oracle tests (SHA-256)
$APEX run --expect-fail --expect-match 'AssertionError' -- pytest tests/auth/test_tokens.py -k expired
$APEX run --label AC1 -- pytest tests/auth/test_tokens.py -k expired      # record fresh tree-bound receipt
$APEX mutate -- pytest tests/auth/test_tokens.py                          # diff-scoped AST mutation testing in isolated copy
$APEX search --task "Reject expired tokens" --oracle oracle --oracle-files tests/auth/test_tokens.py -n 3 -- opencode run --auto "{task}"  # best-of-N verified candidates
$APEX flaky -n 20 -- npx playwright test tests/checkout.spec.ts           # measure flake rate & normalized signatures
$APEX diff                                                                # enforce 25 deterministic rules
$APEX secrets --all                                                       # whole-tree secret scan (path:line:rule only)
$APEX evidence --table                                                    # verify criteria & print PR trace table
$APEX review-brief                                                        # build .apex/work/review-brief.md (Snapshot line)
$APEX review-run --reviewer codex -- codex exec -s read-only -            # run fresh reviewer directly & record verbatim verdict
$APEX review-run --reviewer codex                                         # same, using reviewers.codex from .apex/config.json
$APEX review-record --file .apex/work/verdict.md --reviewer codex         # or import verdict file bound to Snapshot
$APEX check                                                               # final gate: fresh diff + evidence + review
$APEX check --diff-only                                                   # contract-free diff scan
```

Exit codes: `0` ok · `1` check failed or blocking finding · `2` usage or environment error · `124` timeout · `130` interrupt.

<details>
<summary>Full CLI reference, 25 <code>apex diff</code> rules and state files</summary>

#### Commands

| Command | Summary |
|---|---|
| `status [--json]` | One-screen summary of root, branch, base, dirty count, checker version/SHA, verified/unverified commands, protected globs, lessons, contract progress, next criterion, review state and evidence freshness |
| `discover [--write]` | Scans repo manifests/CI/framework configs and prints JSON; `--write` creates `.apex/` and merges missing keys without overwriting or auto-verifying |
| `verify <name>… [--target T] [--timeout S]` | Runs configured commands through `run`; rejects quoted `{target}`, duplicate names, zero-test success and tree mutation; caches in `.apex/work/verified.json` |
| `contract init\|set [...]` | Writes `.apex/work/contract.md` + immutable `.apex/work/start.json` baseline (`init`), or atomically updates/appends a criteria row (`set ID --criterion --oracle --req --status --evidence`) |
| `run [--label L] [--expect-fail] [--expect-match RE] [--timeout S] [--tail N] -- CMD…` | Runs `CMD`, writes redacted `0600` log to `.apex/work/logs/E<n>.log`, and appends tree-bound receipt to `evidence.jsonl`; mutating/zero-test runs fail |
| `flaky [-n N] [--timeout S] [--stop-after K] [--expect-flaky] [--json] -- CMD…` | Runs `CMD` `N` times (default `10`), prints pass/fail rate, durations and failure signatures; `--expect-flaky` requires ≥1 valid pass + ≥1 real failure and no drift |
| `diff [--base REF] [--scope G …] [--contract P] [--only R,R] [--json] [--no-record] [--policy-from-base]` | Evaluates staged, unstaged and untracked non-ignored changes against `base` (excluding `.apex/work/`); `--policy-from-base` enforces base-commit policy and ignores candidate waivers |
| `secrets [--base REF] [--all] [--contract P] [--json]` | Scans changed files (or whole working tree) for credentials; prints only `path:line:rule`, never values |
| `evidence [--contract P] [--table] [--json]` | Verifies `must` rows have fresh passing oracle-matching evidence, valid review in Rigorous, and a fresh passing full `diff` in Standard/Rigorous |
| `check [--base REF] [--contract P] [--json] [--no-record] [--diff-only] [--policy-from-base] [--strict-quality]` | Final 1-call gate: full diff + evidence (+ review) + diff-scoped `quality` (`HIGH` blocks in Rigorous or `--strict-quality`) + inline `heal` commands on failure + `learn harvest` hint on pass; no contract exits `2` unless `--diff-only` |
| `review-brief [--base REF] [--contract P]` | Builds `.apex/work/review-brief.md` with reviewer instructions, `Snapshot:` id, criteria (Status/Evidence stripped), Slices/Rulings, Exceptions (Notes stripped), rules paths, diff stat and evidence facts |
| `review-record --reviewer NAME [--verdict APPROVE\|REJECT] [--file PATH] [--summary TEXT] [--snapshot ID] [--base REF] [--contract P]` | Records a reviewer verdict bound to tree, contract SHA, base, scope and snapshot (case-insensitive reviewer tracking; Rigorous approval requires a verdict file) |
| `review-run --reviewer NAME [--base REF] [--contract P] [--timeout S] [--json] [-- CMD…]` | Regenerates `review-brief.md`, runs an independent read-only reviewer command directly (`-- CMD…`, or `reviewers[NAME]` from `.apex/config.json` when `-- CMD` is omitted), passing the brief on stdin or an unquoted `{brief}` placeholder, validates tree/contract stability and exit code, and records verbatim output with `runner_sha` |
| `oracle lock\|status\|clear [--files F1,F2] [--globs G] [--force] [--json]` | Locks SHA-256 hashes of independently authored test-oracle files in `.apex/work/oracle.json`; `apex diff` blocks any edit/delete/symlink swap (including parent dirs) with unwaivable `oracle-tampered` |
| `map [--query TEXT] [--budget N] [--json]` | Builds a ranked Python AST (plus JS/TS/Go/Rust/Java regex) symbol, reverse-caller, test-file, and monorepo sub-package map for fast localization |
| `mutate [--base REF] [--files A,B] [--max N] [--timeout S] [--no-record] [--json] -- CMD…` | Diff-scoped Python AST mutation testing in an isolated copy (`PYTHONDONTWRITEBYTECODE=1`, UTF-8 byte offsets, comment-masked ops); exits `1` if any mutant survives or baseline fails |
| `search --task TEXT --oracle NAME --oracle-files F1,F2 [-n N] [--rounds K] [--test NAME] [--scope G,G] [--timeout S] [--keep] [--json] -- CMD…` | Runs `N` (1–8, default `3`) independent candidate attempts in isolated snapshot copies with optional failure-feedback repair rounds (`1–5`); `{task}`/`{workspace}`/`{feedback}` substituted cleanly in a single pass; requires passing agent, suite, frozen oracle files, clean `diff --policy-from-base`, and clean diff-scoped mutation; writes redacted logs, `report.json` and `winner.patch` under `.apex/work/search/<run-id>/`; never edits the parent tree |
| `route [--task TEXT] [--files A,B] [--base REF] [--json]` | Deterministic adaptive router: detects risk triggers (`agent-config`, `security-auth`, `payments-data`, `concurrency`, `ci-infra-deps`, `public-api`, `large-diff`, `weak-tests`) and outputs the smallest safe mode (`fast`/`light`/`standard`/`rigorous`), respecting active contract mode, suggested steps, budget, and ≤3 matching repo lessons |
| `quality [--base REF] [--files A,B] [--strict] [--json]` | Diff-scoped codebase quality & standards analyzer: flags `silent-except` (`HIGH`), `mutable-default` (`HIGH`), `function-complex` (`WARN`), `duplicate-block` (`WARN`), and `convention-drift` (`WARN`) on changed code only; `--strict` exits `1` on `HIGH` findings |
| `learn record\|match\|harvest\|list\|prune [...]` | Structured, evidence-backed self-reinforcing memory in `.apex/lessons.md`: requires existing `E<n>` or `--verified-by`, redacts secrets, deduplicates by signature, harvests resolved failures, prunes dead globs (`--apply`), and auto-surfaces ≤3 matches in `status`, `map`, `route`, and `review-brief` |
| `heal [--base REF] [--contract P] [--json]` | Self-healing repair planner and stuck-loop breaker: inspects config/diff/quality/evidence blockers, emits exact minimal next command(s), fingerprints blockers in `.apex/work/heal.json`, and flags `STUCK` after 2 identical hits |

#### `apex diff` rules

| Rule | Severity | Applies to | What it catches |
|---|---|---|---|
| `scope` | `BLOCK` | changed files | Files outside `--scope` / contract `Scope:` (`.apex/config.json`, `.apex/lessons.md`, `.apex/.gitignore` always allowed) |
| `protected` | `BLOCK` | changed files | Files matching `protected` globs in `.apex/config.json` |
| `oracle-tampered` | `BLOCK` | locked oracle files | Frozen test-oracle file edited, deleted, missing or replaced by a symlink (incl. parent dir; never waivable) |
| `deleted-test` | `BLOCK` | deleted/renamed/type-changed files | Deleted test files, tests renamed out of test paths, or tests replaced by symlinks |
| `deleted-file` | `WARN` | deleted files | Other deleted files |
| `assert-removed` | `BLOCK` | test files | Removed assertion lines outnumbering added assertions |
| `assertion-changed` | `WARN` | test files | Equal number of assertion lines replaced one-for-one |
| `skip-added` | `BLOCK` | test files | `.skip`, `xit`, `xdescribe`, `xtest`, `xcontext`, `.only`, `test.fixme`, `.todo`, `@Disabled`, `@Ignore`, `pytest.mark.skip/skipif/xfail`, `pytest.skip/xfail`, `unittest.skip`, `t.Skip`, `this.skip`, `.skipNow`, `#[ignore]`, `enabled = false` |
| `retry-added` | `BLOCK` | test files & config | `retries`, `@Retry`, `retryAnalyzer`, `--reruns`, `pytest.mark.flaky`, `jest.retryTimes`, `this.retries`, `maxRetries`/`retryCount` ≥1, rerun flags |
| `suppress-added` | `BLOCK` | all files (WARN in docs) | `eslint-disable`, `noqa`, `type: ignore`, `@ts-*`, `@SuppressWarnings`, `nolint`, `pylint: disable/skip-file`, `pyright: ignore`, `pragma: no cover`, `NOSONAR`, coverage ignores, `#[allow(`, `@SuppressLint`, `\|\| true`, `continue-on-error`, `allow_failure`, `--no-verify`, `--no-check` |
| `sleep-added` | `BLOCK` | test files & `sleep_paths` | `time.sleep`, `Thread.sleep`, `sleep(n)`, `waitForTimeout`, `cy.wait(n)`, `browser.pause`, `driver.sleep`, `Task.Delay`, `implicitlyWait`, `asyncio.sleep(n)`, `setTimeout` promises/positive delays, shell `sleep n` |
| `tautology-added` | `BLOCK` | test files | `assert True`, `assert 1 == 1`, `expect(true).toBe(true)`, `assertTrue(True)` |
| `test-config-weakened` | `BLOCK` | test config files | `testPathIgnorePatterns`, `testIgnore`, `collect_ignore`, `--ignore`, `--deselect`, `--passWithNoTests`, `addopts` with `-k`/ignore, `-k "not ..."` |
| `secret` | `BLOCK` | all text files | AWS/GitHub/GitLab/Slack/Google/Stripe/Anthropic/OpenAI/npm/PyPI/DigitalOcean/HuggingFace/SendGrid keys, private keys, JWTs, literal credential assignments/defaults/URL credentials (placeholder-aware), credential-bearing filenames |
| `debug-left` | `BLOCK` | all files (WARN in docs) | `debugger;`, `breakpoint()`, `pdb.set_trace`, `binding.pry`, `byebug` |
| `print-added` | `WARN` | non-test source | `console.log(`, `print(`, `System.out.println(`, `fmt.Println(` |
| `mutation-left` | `BLOCK` | changed files (WARN in docs) | Leftover `APEX-` followed immediately by `MUTATION` marker in current non-binary content |
| `config-weakened` | `BLOCK` | `.apex/config.json` | Config deleted, renamed/moved, replaced or weakened relative to the trusted policy base |
| `dependency-changed` | `WARN` | manifests/lockfiles | Dependency manifest or lockfile changed; justify and audit |
| `ignore-changed` | `WARN` | `.gitignore` | Gitignore changed; ignored files are not part of evidence tree |
| `binary-added` | `WARN` | added binary files | Binary added; secrets not scanned |
| `symlink-added` | `WARN` | symlinks | Symlink added or changed |
| `symlink-escape` | `BLOCK` | symlinks | Symlink target is absolute or escapes the repo (including after renames) |
| `format-only` | `WARN` | modified files | Empty diff under `git diff -w --ignore-blank-lines` |
| `unscanned` | `WARN` | oversize/binary test & source files | File over 5 MB or containing NUL bytes not fully scanned |

#### State files

| Path | Committed | Purpose |
|---|---|---|
| `.apex/config.json` | yes | Discovery metadata, commands and repository policy/facts (local `apex verify` dates live in `.apex/work/verified.json`) |
| `.apex/lessons.md` | yes | Curated, reviewed repository lessons |
| `.apex/.gitignore` | yes | Ignores `work/` |
| `.apex/work/` | no | Contract, `start.json` baseline, `oracle.json` locks, evidence log/logs, review brief, verified cache, optional notes |

See [`DESIGN.md`](DESIGN.md) for full schemas.

</details>

---

## Verified benchmark & evaluation results

<p align="center">
  <img src="docs/infographic-eval-matrix.svg" alt="Apex KPI telemetry dashboard across 45 raw JSON benchmark records" width="100%">
</p>

<p align="center">
  <img src="docs/graph-tokens-ratio.svg" alt="Paired token overhead ratio with versus without Apex" width="100%">
</p>

<p align="center">
  <img src="docs/graph-completion-quality.svg" alt="Paired criteria scores and pre-registered decision rule verdict breakdown" width="100%">
</p>

<p align="center">
  <img src="docs/graph-reliability-duration.svg" alt="Inkling wall-time latency and key confounders" width="100%">
</p>

<p align="center">
  <img src="docs/assets/cyber-eval-cartoon.jpg" alt="Cyberpunk split cartoon: burning tokens on a tiny chip vs sleek tactical bot verifying a multi-file system" width="100%">
</p>

**Key honest takeaways from 45 saved benchmark records (`39` scored, `6` `provider.free-limit`, `45/45` leak-clean, `n=1`):**
- On the 4 capable models (`Inkling 2 Mini`, `Muse Ember`, `SubQ`, `DeepSeek Flash`), **both arms hit 100% criteria on every paired cell** — Apex paid **2.48×–7.57× tokens** (up to **16.07×** for byte-identical `medium-order-pricing` code).
- On `hard-job-scheduler`, Inkling with Apex added **+7 durable regression tests** (suite 2 → 9) and passed 10/10 criteria, but hit the **1,800 s timeout** (`1,803.2 s`).
- On `Ornith 1.5 9B` (`think=off`), the headline `simple-parse-size` "win" (`9/9` vs `2/9`) is **contaminated** (`without` crashed with `rc=1` / 2× `llama-server` invalid JSON errors; `with` executed 0 `apex` commands), while `simple-interval-merge` lost (`8/9` vs `9/9`).
- Under `evals/METHOD.md`'s pre-registered rule across all 17 paired cells: **12 `REG >2×`**, **3 `TIE ≤2×`**, **1 `LOSS`**, **1 contaminated `WIN*`**.

<p align="center">
  <img src="docs/diagram-eval-pipeline.svg" alt="Apex blind evaluation and anti-cheating pipeline" width="100%">
</p>

Full breakdown, raw tables, confounders, and all 4-pass adversarial review findings: **[`EVAL_REVIEW.md`](EVAL_REVIEW.md)** · **[`evals/apex-model-card.html`](evals/apex-model-card.html)** · **[`evals/COMPARATIVE_ANALYSIS.md`](evals/COMPARATIVE_ANALYSIS.md)** · **[`RESULTS.md`](RESULTS.md)**.

---

## Documentation & repository map

```text
PRD.md                          Product Requirements Document, fit matrix & 7-pillar roadmap
EVAL_REVIEW.md                  Complete eval methodology, 45-run paired data & adversarial review
RESULTS.md                      Executed deterministic verification record & claim-to-test matrix
DESIGN.md · RATIONALE.md        Interface contract & research rationale
CHANGELOG.md                    Release notes (1.0.0)
.claude-plugin/plugin.json      Plugin manifest & unified package version
.github/actions/apex-check/     One-click reusable GitHub Action (--policy-from-base)
bootstrap.sh · install.sh       One-line bootstrapper & repo-scoped installer
skills/apex/
  SKILL.md                      Orchestration, Fast/Spike path, 4 modes & reference map
  references/                   11 triggered guides (planning, verification, security, review, …)
  scripts/apex                  Single-file Python 3.8+ deterministic checker (21 commands, 25 rules)
  templates/                    done-contract.md · lessons.md
agents/
  apex-reviewer.md              Independent read-only reviewer subagent
  apex-oracle.md                Fresh-context test-oracle author subagent
evals/                          8 trap-based cases, scorer, METHOD.md & interactive HTML model card
bench/                          5 blind tasks, grader, with/without/checklist harness & paired analyzer
tests/                          Unit, promise, docs, bench, eval, install & bootstrap suites
docs/                           Cyberpunk SVG banners, diagrams, data charts & docs/assets/ artworks
```

## Skill references (loaded only on trigger)

| Trigger | Reference |
|---|---|
| Planning, spec, design, ambiguity, slices | [`references/planning.md`](skills/apex/references/planning.md) |
| Large repo, compaction, handoff, delegation | [`references/context.md`](skills/apex/references/context.md) |
| Ticket, criteria, commit, PR | [`references/requirements.md`](skills/apex/references/requirements.md) |
| Bug, failing/flaky test, regression, incident | [`references/debugging.md`](skills/apex/references/debugging.md) |
| Tests, oracles, proof, mutation, properties | [`references/verification.md`](skills/apex/references/verification.md) |
| UI/API/e2e automation, Sauce Labs | [`references/test-automation.md`](skills/apex/references/test-automation.md) |
| Auth, data, secrets, dependencies, tools/MCP | [`references/security.md`](skills/apex/references/security.md) |
| Docs, CI, migration, rollout, release | [`references/delivery.md`](skills/apex/references/delivery.md) |
| Unattended/scheduled/repeated loops | [`references/loops.md`](skills/apex/references/loops.md) |
| Reviewing any change | [`references/code-review.md`](skills/apex/references/code-review.md) |
| Config, discovery, lessons, state | [`references/repo-config.md`](skills/apex/references/repo-config.md) |

## Develop & verify

```sh
shellcheck bootstrap.sh install.sh tests/*.sh evals/*/setup.sh
python3 -m unittest discover -s tests -v
/bin/bash tests/install.test.sh
/bin/bash tests/bootstrap.test.sh
```

## Licence

MIT. See [LICENSE](LICENSE).
