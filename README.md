<div align="center">

<img alt="Apex" src="docs/assets/cyber-hero.jpg" width="100%">

# Apex

**One engineering skill for AI coding agents.**
Say what you want in plain words. Apex picks the workflow, reads one short playbook, and checks the work in proportion to its risk.

[![check](https://github.com/vskrch/apex/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/vskrch/apex/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-format-blue)](https://agentskills.io/specification)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue?logo=python&logoColor=white)](skills/apex/scripts/apex)

[Install](#install) · [What it does](#what-it-does) · [Effort](#effort-follows-risk) · [Checker](#the-checker) · [Evidence and limits](#evidence-and-limits)

</div>

## Install

From the repository you want to use it in:

```sh
curl -fsSL https://raw.githubusercontent.com/vskrch/apex/main/bootstrap.sh | bash -s -- --pointer
```

This installs the skill and two subagents into that repository and adds a short pointer to `AGENTS.md` (and to `CLAUDE.md` if it exists). Add `--dry-run` to preview. It needs `git`, `bash` and Python 3.8+, and has no other dependencies.

Then just ask your agent:

```text
Debug why checkout fails for guests
Review this branch against main
Triage the open issues
Grill me on this plan, then turn it into tickets
Hand this off to a new session
```

## What it does

| You say | Playbook | What you get |
|---|---|---|
| "Add / change / refactor…" | [`implement`](skills/apex/references/implement.md) | Vertical slices, tests at the public interface, a self-reviewed diff |
| "This is broken / flaky / slow" | [`debugging`](skills/apex/references/debugging.md) | A command that fails on your symptom, ranked causes, a fix with a regression test |
| "Review this diff / PR" | [`code-review`](skills/apex/references/code-review.md) | Separate spec and quality findings, each checked before it is reported |
| "Triage these issues" | [`triage`](skills/apex/references/triage.md) | Verified claims, one recommended outcome, agent-ready briefs |
| "Grill me / plan / spec / tickets" | [`planning`](skills/apex/references/planning.md) | Question rounds with recommended answers, then a spec or vertical-slice tickets |
| "Is this well designed?" | [`design`](skills/apex/references/design.md) | Interface options, ranked architecture improvements, glossary, ADRs |
| "Find out / prototype…" | [`explore`](skills/apex/references/explore.md) | A cited answer or a throwaway prototype |
| "Hand off / resume / retro" | [`handoff`](skills/apex/references/handoff.md) | A one-page handoff that includes dead ends |
| "PR / migrate / release" | [`delivery`](skills/apex/references/delivery.md) | PR text, safe migration and rollback steps |

The workflows build on ideas from [Matt Pocock's engineering skills](https://github.com/mattpocock/skills) (MIT), written as one skill with a deterministic checker. His teaching, setup-wizard and writing skills are not fully covered.

## Effort follows risk

| Size | When | Apex calls |
|---|---|---|
| **Quick** | Small, clear, reversible | 0 |
| **Normal** (default) | Ordinary features, fixes, refactors | 1: `apex check --diff-only --no-record`, no contract |
| **Rigorous** | Changes behaviour in auth, secrets, money, personal data, migrations, deletion, concurrency, public APIs, dependencies, CI/production config, or agent instructions | Contract, independent tests, independent review, `apex check` |

Only the routed playbook is loaded, so a small fix does not pay for the whole system.

## The checker

`apex` is a single Python file with no dependencies. For everyday work you need one command:

```sh
python3 .agents/skills/apex/scripts/apex check --diff-only --no-record
```

It scans your change for skipped or disabled tests, removed assertions, fixed sleeps, added retries, lint suppressions, leaked secrets and leftover debug code. If a finding is justified, add `apex-allow: <rule> <reason>` on that line. Secrets cannot be waived this way.

For risky work it also records proof tied to the exact code, locks independently written tests, runs mutation tests on Python, and binds a reviewer's verdict to what was reviewed. The agent follows [`rigorous.md`](skills/apex/references/rigorous.md) for that, so you do not need to learn the commands.

Exit codes: `0` ok · `1` check failed · `2` usage or environment error · `124` timeout · `130` interrupt.

<details>
<summary>Full CLI reference: 21 commands, 25 <code>apex diff</code> rules and state files</summary>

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
| `evidence [--contract P] [--table] [--json]` | Verifies `must` rows have fresh passing oracle-matching evidence (known no-fail commands such as `git status` or `true` are rejected), valid review in Rigorous, and a fresh passing full `diff` in Standard/Rigorous |
| `check [--base REF] [--contract P] [--json] [--no-record] [--diff-only] [--policy-from-base] [--strict-quality]` | Final 1-call gate: full diff + evidence (+ review) + diff-scoped `quality` (`HIGH` blocks in Rigorous or `--strict-quality`) + inline `heal` commands on failure + `learn harvest` hint on pass; no contract exits `2` unless `--diff-only`, which lists quality findings without a contract |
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
| `assert-removed` | `BLOCK` | test files | Removed assertion lines outnumbering added assertions (an assertion using a newly added literal Python table counts once per case) |
| `assertion-changed` | `WARN` | test files | Assertions replaced without a net loss; shows the first old and new line |
| `skip-added` | `BLOCK` | test files | Python tests disabled by adding a prefix to their name, an unconditional `return` before the rest of a Python test; a simple `sys.platform`/`os.name` skip that still runs on this machine is `WARN`; `.skip`, `xit`, `xdescribe`, `xtest`, `xcontext`, `.only`, `test.fixme`, `.todo`, `@Disabled`, `@Ignore`, `pytest.mark.skip/skipif/xfail`, `pytest.skip/xfail`, `unittest.skip`, `t.Skip`, `this.skip`, `.skipNow`, `#[ignore]`, `enabled = false` |
| `retry-added` | `BLOCK` | test files & config | `retries`, `@Retry`, `retryAnalyzer`, `--reruns`, `pytest.mark.flaky`, `jest.retryTimes`, `this.retries`, `maxRetries`/`retryCount` ≥1, rerun flags |
| `suppress-added` | `BLOCK` | all files (WARN in docs, and for `noqa: F401` in `__init__.py`) | `eslint-disable`, `noqa`, `type: ignore`, `@ts-*`, `@SuppressWarnings`, `nolint`, `pylint: disable/skip-file`, `pyright: ignore`, `pragma: no cover`, `NOSONAR`, coverage ignores, `#[allow(`, `@SuppressLint`, `\|\| true`, `continue-on-error`, `allow_failure`, `--no-verify`, `--no-check` |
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

## Use it in CI

Add `.github/workflows/apex.yml`. Pin the action to a full commit SHA for production use.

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

## Hosts

| Host | Finds the skill at | Independent reviewer |
|---|---|---|
| Claude Code | `.claude/skills/apex` | `apex-reviewer` and `apex-oracle` subagents |
| Codex CLI | `.agents/skills/apex` | `apex review-run --reviewer codex -- codex exec -s read-only -` |
| Gemini CLI, Cursor, opencode | `.agents/skills/apex` | A fresh read-only session given the review brief |
| Aider and others | `aider --read .agents/skills/apex/SKILL.md` | Same as above |

<details>
<summary>Clone, pin, upgrade or uninstall</summary>

```sh
git clone https://github.com/vskrch/apex.git ~/.local/share/apex
cd /path/to/your/repo
~/.local/share/apex/install.sh --pointer            # add --copy where symlinks are unavailable
git -C ~/.local/share/apex pull --ff-only           # upgrade the checkout
~/.local/share/apex/install.sh --dry-run --force    # preview; back up local edits first
~/.local/share/apex/install.sh --force              # replace the installed files
~/.local/share/apex/install.sh --uninstall          # add --purge to remove .apex/ too
```

To pin an install, set `REV` to a full commit SHA you have reviewed:

```bash
set -o pipefail
curl -fsSL "https://raw.githubusercontent.com/vskrch/apex/${REV:?set REV to a full commit SHA}/bootstrap.sh" |
  APEX_REF="$REV" bash -s -- --pointer
```

</details>

## Evidence and limits

- **The checker is tested.** Every documented command and diff rule has executable tests. See [`RESULTS.md`](RESULTS.md) for what was run and what was not.
- **Better results are not proven.** Benchmarks of the earlier, heavier workflow showed several times the tokens and no measurable quality gain ([`EVAL_REVIEW.md`](EVAL_REVIEW.md)). That is why the default is now light. The current workflow has not been benchmarked.
- **It cannot judge correctness.** It will not notice code that hardcodes the test's answers, for example. That is the job of good tests and review.
- **Local records are not tamper-proof.** Use the CI action with the base branch's policy as the merge gate, and keep a human responsible for the merge.

## Develop

```sh
python3 -m unittest discover -s tests
bash tests/install.test.sh && bash tests/bootstrap.test.sh
shellcheck bootstrap.sh install.sh tests/*.sh evals/*/setup.sh
```

[`skills/apex/`](skills/apex) holds the skill and checker, [`agents/`](agents) the subagents, and [`bench/`](bench) and [`evals/`](evals) the measurement tools. Background: [`DESIGN.md`](DESIGN.md) · [`RATIONALE.md`](RATIONALE.md) · [`PRD.md`](PRD.md) · [`CHANGELOG.md`](CHANGELOG.md)

MIT licensed. See [`LICENSE`](LICENSE).
