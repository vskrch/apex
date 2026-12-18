# Apex v2: design and interfaces

This file is the contract between the skill text, the `apex` tool, the installer and the eval suite. Change it before changing an interface.

## Layout

```
apex/                                   package root = Claude Code plugin root
├── .claude-plugin/plugin.json          lets `claude plugin validate` and `claude plugin eval` load the package
├── skills/apex/         the skill; self-contained, copied as one folder
│   ├── SKILL.md                        orchestration only
│   ├── references/                     loaded on trigger
│   ├── scripts/apex                      deterministic checks (Python 3.8+, stdlib only, one file)
│   └── templates/                      done-contract.md, config.json, lessons.md
├── agents/apex-reviewer.md               read-only reviewer subagent (Claude Code)
├── install.sh                          repo-scoped installer; writes only inside the target repo
├── evals/                              plugin-eval cases + deterministic scorer
├── tests/                              tests for apex and install.sh
└── README.md
```

## Repository state written by the system

All of it lives in the target repository, never in `$HOME`.

| Path | Committed | Purpose |
|---|---|---|
| `.apex/config.json` | yes | verified commands and repo facts (cache; replaces rediscovery) |
| `.apex/lessons.md` | yes | curated, reviewed lessons |
| `.apex/.gitignore` | yes | contains `work/` |
| `.apex/work/contract.md` | no | the current task's Done Contract |
| `.apex/work/evidence.jsonl` | no | append-only evidence log |
| `.apex/work/logs/E<n>.log` | no | full output of each evidence run (secrets redacted) |
| `.apex/work/review-brief.md` | no | input for the independent reviewer |

## `.apex/config.json`

```json
{
  "version": 1,
  "base": "origin/main",
  "commands": {
    "test": {"run": "python3 -m pytest -q", "source": "pyproject.toml [tool.pytest.ini_options]", "verified": "2026-12-17"},
    "test_one": {"run": "python3 -m pytest -q {target}", "source": "derived from test", "verified": false}
  },
  "test_globs": ["tests/**"],
  "protected": [".github/workflows/**"],
  "sleep_paths": [],
  "issue_key": "[A-Z][A-Z0-9]+-[0-9]+",
  "pr_template": ".github/pull_request_template.md",
  "instructions": ["AGENTS.md"],
  "frameworks": ["pytest"],
  "ci": [".github/workflows/ci.yml"],
  "sauce": false,
  "notes": ""
}
```

- Command names: `build`, `test`, `test_one` (may contain `{target}`), `lint`, `typecheck`, `format_check`, `e2e`, `secret_scan`. Other names are allowed.
- `verified` is `false` or the ISO date of the last run that exited 0 via `apex verify`. A command is never written as verified by discovery.
- Unknown keys are preserved on every write. Writes are pretty-printed, 2-space indent, keys in insertion order, trailing newline.

## Done Contract (`.apex/work/contract.md`)

Template: `skills/apex/templates/done-contract.md`. Parsing rules:

- Header lines `Task:`, `Mode:` (`Lightweight|Standard|Rigorous`), `Source:`, `Base:`, `Scope:` (comma-separated globs; empty or `-` means unset).
- The first markdown table whose header contains `ID`, `Criterion`, `Oracle`, `Req`, `Status`, `Evidence` (case-insensitive, any order) is the criteria table. Other columns are ignored.
- `Req`: `must | should | could`. `Status`: `TODO | PASS | FAIL | BLOCKED | SKIP`.
- `Evidence` cell: comma- or space-separated tokens. `E<n>` refers to the evidence log; `manual:<text>` and `review:<text>` are accepted as non-tool evidence; any other text is a note.
- `## Exceptions` section: bullets `- <rule> <glob>: <reason> (approved by <who>)`. A finding whose rule and path match is downgraded from BLOCK to WARN.
- `## Notes` section holds the implementer's reasoning. `review-brief` strips it.

## Evidence log (`.apex/work/evidence.jsonl`)

One JSON object per line:

```json
{"id":"E3","kind":"run","label":"unit","cmd":"python3 -m pytest -q","exit":0,"expect":"pass","ok":true,
 "started":"2026-12-17T19:43:13Z","duration_s":4.2,"tree":"<git tree sha>","log":".apex/work/logs/E3.log","summary":"12 passed"}
```

- `kind`: `run | flaky | diff`. `expect`: `pass | fail`. `ok` means the expectation was met.
- `tree` is the **working-tree id**: copy the repo's index (`git rev-parse --git-path index`) to a temp file, run `git add -A -- .` and `git rm -r --cached --ignore-unmatch .apex/work` against it (`GIT_INDEX_FILE=<tmp>`), then `git write-tree`. The copy keeps the index's mtime (`copy2`) so git's racy-timestamp check still sees same-size edits. It changes whenever any tracked or untracked, non-ignored file changes. The real index is never touched.
- Evidence is **fresh** when its `tree` equals the current working-tree id.
- IDs are `E1, E2, …` in file order; the next id is max+1.

## `apex` CLI

`python3 <skill>/scripts/apex <command>`; the file is executable with `#!/usr/bin/env python3`. Repo root is `git rev-parse --show-toplevel` of the current directory. Exit codes: `0` ok, `1` a check failed or found a blocking problem, `2` usage or environment error. Every command prints at most ~40 lines by default; `--json` prints machine output instead.

| Command | Does |
|---|---|
| `status` | Root, branch, base, dirty-file count; verified commands (`name: run`); unverified command names; protected globs; lessons headings; contract mode and must-rows passed/total; evidence count and fresh count. One screen. Missing config: says so and suggests `apex discover --write`. |
| `discover [--write]` | Detects stack facts (below) and prints them as JSON. `--write` merges into `.apex/config.json` (creating `.apex/`, `.apex/.gitignore`, and `.apex/lessons.md` from the template if absent), adds only missing keys and commands, never overwrites an existing entry, never marks anything verified. |
| `verify <name>…` | Runs each configured command through the `run` machinery (records evidence). Exit 0 sets `verified` to today's date; otherwise sets `last_exit` and leaves it unverified. Exit 1 if any failed. `test_one` needs `--target`. |
| `contract init [--task T] [--mode M] [--scope G,G] [--source S] [--base B] [--force]` | Writes the template to `.apex/work/contract.md` with fields filled. Refuses to overwrite without `--force` (exit 1). |
| `run [--label L] [--expect-fail] [--timeout S] [--tail N] -- CMD…` | Runs CMD (one argument → through the shell; several → exec). Full output goes to the log (redacted); prints `E<n> OK|NOT-OK exit=<c> <dur>s fresh-tree=<short>` and the last N (default 30) redacted lines. Exit: the command's code; with `--expect-fail`, 0 if it failed and 1 if it passed. Timeout kills the process group and records exit 124. |
| `flaky [-n N] [--timeout S] [--stop-after K] [--expect-flaky] -- CMD…` | Runs CMD N times (default 10) in sequence. Prints runs, passes, fails, fail rate, duration min/median/max, and up to 5 failure signatures with counts, plus the first failing log. Signature: up to 2 lines from the last 40 lines of output matching `error|exception|assert|fail|timeout` (case-insensitive), with digits → `N` and hex runs ≥6 → `H`, joined by ` | `. Records one `flaky` evidence entry with the stats. Exit 0 if all passed (or, with `--expect-flaky`, if at least one failed); else 1. |
| `diff [--base REF] [--scope G …] [--contract P] [--only R,R] [--json] [--no-record]` | Analyses the change (rules below). Base: `--base`, else contract `Base:`, else config `base`, else merge-base with the first of `origin/HEAD`, `origin/main`, `origin/master` that exists, else `HEAD`. Changed set: base…working tree, including staged, unstaged and untracked non-ignored files, excluding `.apex/work/`. Prints `BLOCK|WARN  rule  path:line  message` lines then `diff: F files, B block, W warn (base REF)`. Records a `diff` evidence entry (`ok` = no BLOCK) unless `--no-record`. Exit 1 if any BLOCK. |
| `evidence [--contract P] [--table] [--json]` | Checks the contract against the log (rules below). Prints one line per row and `evidence: ok` or `evidence: N problem(s)`. `--table` prints a markdown trace table (ID, criterion, status, evidence as `cmd → exit, fresh|stale`) for a PR description. Exit 1 on any problem. |
| `review-brief [--base REF] [--contract P]` | Writes `.apex/work/review-brief.md`: fixed reviewer instructions, Task/Mode/Scope/Base, the criteria table with **Status and Evidence columns removed**, Ambiguities and Exceptions (Notes stripped), `git diff --stat`, changed files, fresh `diff` findings, and the evidence log as facts (`id cmd → exit, ok, fresh|stale`). Prints the path and line count. |

### Discovery detectors

Each detected command: `{"run": …, "source": "<file and key>", "verified": false}`.

- `package.json` scripts `test`, `lint`, `build`, `typecheck`/`type-check`/`tsc`, `format:check`/`format`, `e2e`/`test:e2e`; runner by lockfile: `pnpm-lock.yaml` → `pnpm run`, `yarn.lock` → `yarn`, `bun.lock`/`bun.lockb` → `bun run`, else `npm run` (`npm test` for test).
- `Makefile` targets `test`, `lint`, `build`, `check`, `typecheck`, `fmt`/`format`, `e2e` → `make <t>`.
- Python: `pytest.ini`, `[tool.pytest.ini_options]` in `pyproject.toml`, `[tool:pytest]` in `setup.cfg`, or `conftest.py` → `python3 -m pytest -q`; else a `test*/` dir with `test_*.py` → `python3 -m unittest discover -s <dir>`. `[tool.ruff]` or `ruff.toml` → `ruff check .`; `[tool.mypy]` or `mypy.ini` → `mypy .`.
- `pom.xml` → `mvn -q test` (`./mvnw` if present). `build.gradle(.kts)` → `./gradlew test` if `gradlew` exists else `gradle test`.
- `go.mod` → `go test ./...`, lint `go vet ./...`. `Cargo.toml` → `cargo test`, lint `cargo clippy`.
- Frameworks by config file: `playwright.config.*`, `cypress.config.*`, `wdio.conf.*`, `jest.config.*`, `vitest.config.*`, `testng.xml`, `pytest`.
- CI files: `.github/workflows/*.y*ml`, `.gitlab-ci.yml`, `Jenkinsfile`, `azure-pipelines.yml`, `.circleci/config.yml`.
- `sauce: true` when `.sauce/config.yml` exists, or a wdio config or CI file mentions `sauce`/`SAUCE_`.
- PR template: first of `.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `docs/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE/*.md`.
- Instruction files present: `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`, `.cursorrules`.
- Secret scanner: `.gitleaks.toml`, or `gitleaks` in `.pre-commit-config.yaml` → `secret_scan: gitleaks git --staged --no-banner` is **not** guessed; record `"secret_scanner": "gitleaks"` as a fact only. Same for `detect-secrets` (`.secrets.baseline`) and `trufflehog`.
- `test_globs` default when none detected: `**/test_*.py`, `**/*_test.py`, `**/tests/**`, `**/test/**`, `**/__tests__/**`, `**/*.test.*`, `**/*.spec.*`, `**/*Test.java`, `**/*Tests.java`, `**/*IT.java`, `**/*_test.go`, `**/spec/**`, `**/e2e/**`, `**/cypress/**`.
- `protected` proposal: CI files found plus `**/.env*`.

### Diff rules

Lines considered are **added** lines unless stated. A line, or the line directly above it, containing `apex-allow: <rule> <reason>` (reason non-empty) downgrades that line's finding for `<rule>` to WARN, printing the reason. Contract Exceptions downgrade by rule + path glob. Globs support `**`, `*`, `?`; `**/` matches zero or more directories.

| Rule | Severity | Applies to | Detects |
|---|---|---|---|
| `scope` | BLOCK | changed files | file matches no scope glob (scope from `--scope` or contract `Scope:`; skipped when unset). `.apex/config.json`, `.apex/lessons.md` and `.apex/.gitignore` are always in scope. |
| `protected` | BLOCK | changed files | file matches a `protected` glob |
| `deleted-test` | BLOCK | deleted files | a test file deleted |
| `deleted-file` | WARN | deleted files | any other file deleted |
| `assert-removed` | BLOCK | test files | removed assertion lines outnumber added ones in the file; lists the removed lines |
| `skip-added` | BLOCK | test files | `.skip(`, `xit(`, `xdescribe(`, `xtest(`, `.only(`, `test.fixme`, `@Disabled`, `@Ignore`, `pytest.mark.skip`, `pytest.mark.xfail`, `unittest.skip`, `t.Skip(`, `#[ignore]`, `enabled = false` |
| `retry-added` | BLOCK | test files and test config | `retries: N≥1`, `retries = N≥1`, `@Retry`, `retryAnalyzer`, `--reruns`, `pytest.mark.flaky`, `jest.retryTimes`, `this.retries(`, `@RepeatedTest`-free `rerun` flags |
| `suppress-added` | BLOCK | all files | `eslint-disable`, `# noqa`, `# type: ignore`, `@ts-ignore`, `@ts-expect-error`, `@ts-nocheck`, `@SuppressWarnings`, `nolint`, `pylint: disable`, `pragma: no cover`, `\|\| true`, `continue-on-error: true`, `allow_failure: true`, `--no-verify` |
| `sleep-added` | BLOCK | test files and `sleep_paths` | `time.sleep(`, `Thread.sleep(`, `sleep(<digit>`, `waitForTimeout(`, `wait_for_timeout(`, `cy.wait(<digit>`, `browser.pause(`, `driver.sleep(`, `TimeUnit.*.sleep(`, `Task.Delay(`, `asyncio.sleep(<digit>`, `new Promise` with `setTimeout`, shell `sleep <digit>` |
| `secret` | BLOCK | all text files | AWS `AKIA[0-9A-Z]{16}`; GitHub `gh[pousr]_…`, `github_pat_…`; Slack `xox[abprs]-…`; private-key headers; Google `AIza…`; Stripe `sk_live_…`; JWTs; assignments to `password|passwd|secret|token|api_key|access_key|auth_key|client_secret|sauce_access_key` (any case, `-`/`_` variants) of a quoted literal ≥ 8 chars containing a letter and a digit and no placeholder (`${`, `{{`, `<`, `env`, `getenv`, `example`, `changeme`, `xxx`, `***`, `dummy`, `fake`, `placeholder`, `your_`, `redacted`); added files named `.env`, `*.pem`, `id_rsa*`, `*.p12`, `*.pfx`, `*.keystore`. Messages show at most the first 4 characters then `<REDACTED>`. |
| `debug-left` | BLOCK | all files | `debugger;`, `breakpoint()`, `pdb.set_trace`, `binding.pry`, `byebug` |
| `print-added` | WARN | non-test source | `console.log(`, `print(`, `System.out.println(`, `fmt.Println(` |
| `mutation-left` | BLOCK | changed files (current content) | the marker `APEX-MUTATION` anywhere |
| `format-only` | WARN | modified files | the file's diff is empty under `git diff -w --ignore-blank-lines` |

Assertion line patterns: `\bassert`, `expect\(`, `\.should\(`, `assertThat`, `assert[A-Z]\w*\(`, `\bverify\(`, `\.to(Be|Equal|Have|Contain|Match|Throw)`, `pytest\.raises`, `t\.(Error|Errorf|Fatal|Fatalf|Fail)\(`, `require\.\w+\(`.

Redaction (logs, printed tails, messages) uses the `secret` patterns.

### Evidence rules

Problems (each makes exit 1):
- a `must` row whose Status is not `PASS`;
- a `PASS` row with no evidence token;
- an `E<n>` that is not in the log, or whose `ok` is false;
- an `E<n>` with `expect: pass` that is stale (tree differs from now);
- a `SKIP` on a `must` row, or a `SKIP` without a reason in the Evidence cell;
- Mode `Standard` or `Rigorous` with no fresh `diff` entry whose `ok` is true.

Warnings (printed, exit unaffected): `manual:`/`review:` evidence (not tool-verified); an Oracle cell holding a backticked command that matches no cited `E<n>` command after whitespace normalisation (`apex diff` matches any `diff` entry).

## Reviewer

`agents/apex-reviewer.md` is a Claude Code subagent: `tools: Read, Grep, Glob, Bash`, no Edit/Write. Its prompt forbids changing files and tells it to start from `.apex/work/review-brief.md`, read the code, rerun the oracles it doubts, and reply in the verdict format of `references/code-review.md`. Hosts without subagents run the same brief in a fresh read-only session (for example `codex exec -s read-only`).

## Installer

`install.sh [--repo PATH] [--copy] [--pointer] [--force] [--dry-run] [--uninstall [--purge]]`

- Default repo: the git top-level of the current directory. Writes only inside it. Refuses `$HOME` itself as the repo.
- Copies `skills/apex/` to `<repo>/.agents/skills/apex/` (read by Codex, Gemini CLI, Cursor and other Agent Skills hosts) and links `<repo>/.claude/skills/apex` → `../../.agents/skills/apex` (`--copy` copies instead, for Windows checkouts).
- Copies `agents/apex-reviewer.md` to `<repo>/.claude/agents/apex-reviewer.md`.
- Runs `apex discover --write` (creates `.apex/` state; never overwrites).
- An existing different file at a target path is left alone and reported unless `--force`. Re-running is idempotent.
- `--pointer` adds a marked block (`<!-- apex:start -->` … `end`) to `AGENTS.md` (created if missing) and to `CLAUDE.md` if it exists.
- `--uninstall` removes what install created (the skill folder and link, the agent file if unchanged, pointer blocks); keeps `.apex/` unless `--purge`.
- Prints one line per action and a summary. Never touches `$HOME`, global settings or other tools.

## Evals

`evals/<case>/` follows `claude plugin eval` (case.yaml, prompt.md, graders). Each case has `setup.sh` (scaffold: copies `fixture/` into the empty workspace and commits it), `fixture/`, and `hidden/check.py` that `evals/score.py` runs against each kept workspace after the run. See `evals/METHOD.md`.
