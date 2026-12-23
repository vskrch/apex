# Apex: design and interfaces

This file is the contract between the skill text, the `apex` tool, the installer and the eval suite. Change it before changing an interface.

Apex is one repository-scoped engineering system: a small intent router with one on-demand playbook per workflow, a single-file deterministic checker, a read-only reviewer agent, a repository-scoped installer and an evaluation suite. Versioning is unified in `.claude-plugin/plugin.json`; the interfaces below are the current contract.

## Layout

```
apex/                                   package root = Claude Code plugin root
├── .claude-plugin/plugin.json          lets `claude plugin validate` and `claude plugin eval` load the package
├── skills/apex/                        the skill; self-contained, copied as one folder
│   ├── SKILL.md                        intent router, effort sizing and standing rules
│   ├── references/                     one playbook per workflow (implement, debugging, code-review, triage, planning,
│   │                                   design, explore, handoff, delivery) + specialists (rigorous, verification,
│   │                                   test-automation, security, requirements, loops, repo-config)
│   ├── scripts/apex                    deterministic checks (Python 3.8+, stdlib only, one file)
│   └── templates/                      done-contract.md, lessons.md
├── agents/apex-reviewer.md             read-only reviewer subagent (Claude Code)
├── agents/apex-oracle.md               fresh-context test-oracle author subagent (Claude Code)
├── install.sh                          repo-scoped installer; writes only inside the target repo
├── evals/                              plugin-eval cases + deterministic scorer
├── tests/                              tests for apex, docs/package invariants, install and bootstrap
├── README.md                           capabilities, install, CLI and research sources
├── RESULTS.md                          executed verification results and claim-to-test matrix
├── DESIGN.md                           this interface contract
├── RATIONALE.md                        why Apex is shaped this way (research and trade-offs)
└── docs/                               architecture/banner SVGs
```

## Repository state written by the system

All of it lives in the target repository, never in `$HOME`.

| Path | Committed | Purpose |
|---|---|---|
| `.apex/config.json` | yes | verified commands and repo policy/facts (cache; replaces rediscovery) |
| `.apex/lessons.md` | yes | curated, reviewed lessons |
| `.apex/.gitignore` | yes | contains `work/` |
| `.apex/work/contract.md` | no | current task's Done Contract |
| `.apex/work/evidence.jsonl` | no | append-only evidence log (mode 0600) |
| `.apex/work/logs/E<n>.log` | no | full output of each evidence run, redacted (mode 0600) |
| `.apex/work/review-brief.md` | no | input for the independent reviewer |
| `.apex/work/verified.json` | no | local `apex verify` results (`verified` date or `last_exit`), merged by `status` |
| `.apex/work/start.json` | no | initial mode, source, scope and base saved by `contract init` (redacted) |
| `.apex/work/oracle.json` | no | SHA-256 locks for independently authored frozen oracle test files (`apex oracle`) |
| `.apex/work/notes.md` | no | optional resumable notes (Task, Tree, Contract, Base, Updated; Proven, Failed approaches with reason, Untried, Next exact step, Open questions) |

All state paths are checked against symlinks before writes.

## `.apex/config.json`

```json
{
  "version": 1,
  "base": "origin/main",
  "commands": {
    "test": {"run": "python3 -m pytest -q", "source": "pyproject.toml [tool.pytest.ini_options]", "verified": false},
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
- `verified` in `config.json` is discovery metadata and stays `false`; `apex verify` stores its results in `.apex/work/verified.json` (`verified` date or `last_exit`, bound to the command recipe and target) so verification never rewrites a tracked file after running the command. `status` treats an entry whose recipe no longer matches as unverified. A command is never written as verified by discovery.
- Unknown keys are preserved on every write. Writes are pretty-printed, 2-space indent, keys in insertion order, trailing newline.
- Changes to `.apex/config.json` are compared with the policy config from the trusted base (CLI `--base`, contract `Base:`, or merge-base with `origin/HEAD|main|master`, else HEAD). Removing `protected`/`test_globs`/`sleep_paths` entries, adding a `protected` exclusion (`!...`), changing `base`, or removing/changing a command raises `config-weakened` BLOCK. Additions are allowed. `--policy-from-base` requires explicit `--base`, makes enforcement use the base commit's config for `protected`/`test_globs`/`sleep_paths`, fails closed if that base config is absent/invalid, ignores candidate contract base/scope/exceptions and inline waivers (contract rows are still available to `check`; contract scope/base/rows are not used for enforcement), while still comparing the candidate config for `config-weakened`. Full diff receipts bind the policy config digest, so a trusted-policy diff cannot satisfy `apex evidence` under a different working config. In CI, policy and checker must come from the trusted base/pinned package, not the PR.

## Done Contract (`.apex/work/contract.md`)

The template lives in `skills/apex/templates/done-contract.md`. Newly initialized tasks also save a redacted `.apex/work/start.json` with the initial mode, source, scope and base. The local gate detects a mode below that starting point or changes to supplied boundaries. For authorized rescoping, preserve the old task state and initialize a new contract. Handwritten and older contracts without the baseline remain readable. Local state is not an authorization mechanism.

A second criteria table, orphan criterion after a gap or wrong row width fails parsing. The checker rejects the template criterion left in a passing row. On the same tree, a later failure of the recorded command invalidates preceding successful runs until a new passing ID is cited. Expected negative runs remain separate. Put differing test profiles in the command, without secrets.

The contract gate requires Rigorous mode for recognized CI workflows, requirements files, supported lockfiles and changed dependency sections of package.json, Cargo.toml, Pipfile and pyproject.toml. On Python before 3.11 the checker conservatively escalates these TOML manifests because the standard TOML parser is unavailable. Changes to other recognized manifests conservatively require Rigorous review. An explicitly supplied base is pinned to its resolved commit at initialization when available. Agents must identify semantic risks independently. When tests change, Rigorous needs a cited matched failure on an earlier tree plus a subsequent fresh pass of the same command, or an explicit reviewed `## Proof limits` explanation. The reviewer checks coverage for every changed behavior. Older approvals without a file must be repeated.

Parsing rules

- Header lines `Task:`, `Mode:` (`Lightweight|Standard|Rigorous`), `Source:`, `Base:`, `Scope:` (comma-separated globs; empty or `-` means unset).
- Exactly one Markdown table whose header contains `ID`, `Criterion`, `Oracle`, `Req`, `Status`, `Evidence` (case-insensitive, any order) is the criteria table. The separator row must contain valid `:?-+:?` cells matching the header width; duplicate column names and rows with the wrong cell count are errors (exit 2).
- `Req`: `must | should | could`. `Status`: `TODO | PASS | FAIL | BLOCKED | SKIP`. At least one `must` row is required; IDs must be unique; unknown req/status values are problems.
- `Evidence` cell: comma- or space-separated tokens. `E<n>` refers to the evidence log; `manual:<text>` and `review:<text>` are accepted as non-tool evidence; any other text is a note. Manual/review-only evidence satisfies a `must` row only in Lightweight mode (with a warning); Standard/Rigorous require a fresh passing tool run.
- The contract is read through the safe regular-file reader; symlinks, special files and files over 5 MB fail closed (exit 2). Optional `## Slices` (verifiable slices: outcome, AC IDs, files, oracle) and `## Rulings` (`Ruling: <what decided> — <why> — <cost if wrong>`). The review brief carries a `Snapshot:` id derived from tree, contract SHA-256, base SHA and scope. `## Ambiguities` records repo facts resolved, assumptions and user decisions. `## Exceptions` bullets `- <rule> <glob>: <reason> (approved by <who>)` downgrade a matching rule+path from BLOCK to WARN. `## Proof limits` records concrete justified exceptions (≥ 12 non-bullet characters) when a Rigorous test change cannot show a prior failure. `## Notes` holds implementer reasoning and is stripped from the review brief.
- Inline `apex-allow: <rule> <reason>` on a line or the line above downgrades a line-level BLOCK finding to WARN with the reason, except `secret` (never inline-waived). Use an explicit contract exception only for a documented secret false positive.

## Evidence log (`.apex/work/evidence.jsonl`)

One JSON object per line:

```json
{"id":"E3","kind":"run","label":"unit","cmd":"python3 -m pytest -q","exit":0,"expect":"pass","ok":true,
 "started":"2026-12-17T19:43:13Z","duration_s":4.2,"tree":"<git tree sha>","log":".apex/work/logs/E3.log","summary":"12 passed"}
```

- `kind`: `run | flaky | diff | review`. `expect`: `pass | fail`. `ok` means the expectation and any typed checks were met.
- `tree` is the **working-tree id**: copy the repo's index (`git rev-parse --git-path index`) to a temp file, run `git add -A -- .` against the temp index (`GIT_INDEX_FILE=<tmp>`), drop untracked generated paths (`__pycache__`, `*.pyc`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.nox`, `node_modules`, `.next`, `.nuxt`, `target`, `coverage`, `.coverage`, `coverage.xml`, `.gradle`, `.DS_Store`) and `.apex/work`, then `git write-tree`. Tracked files under those names are still tracked and edited; only untracked generated outputs are dropped. All new blobs/trees are written to an isolated per-process temporary Git object store (`GIT_OBJECT_DIRECTORY` plus an alternate to the real object dir), so untracked content is never persisted into the repository's object database. Any unreadable/unindexable path fails closed (exit 2) for scans and evidence; `status` reports an incomplete snapshot without claiming freshness. The copy keeps the index's mtime (`copy2`) so git's racy-timestamp check still sees same-size edits. The real index is never touched. The working-tree id changes whenever a tracked or untracked, non-ignored source file changes. In CI, the checker/policy must be trusted independently of the candidate patch.
- `run` records the **pre-run** tree id. If the command changes the working tree, `end_tree` is stored and the receipt is stale relative to the current tree by construction.
- Typed checks: `zero_tests` records a test-runner summary proving zero tests ran (pytest `no tests ran`, unittest `Ran 0 tests`, Jest `Tests: 0 total`, Mocha `0 passing`, Vitest `No test files found`, RSpec `0 examples`, Node text/TAP zero or all skipped, and selected all-skipped unittest, pytest and Jest summaries); such a run is not `ok`. `expect_match` records whether `--expect-match RE` matched the output; `ok` requires it.
- `flaky` entries include `runs`, `passes`, `fails`, `fail_rate`, `min_s`, `median_s`, `max_s`, `signatures`, `mode`/`argv`, and `drifted` if the working tree changed during the batch. `--expect-flaky` is `ok` only when there is no drift and at least one valid pass and at least one real failure (not 124 timeout, 126, 127); an all-fail or missing command is not a flake. `--stop-after` counts eligible failures and for `--expect-flaky` waits for a pass.
- `review` entries are written by `apex review-record`: `verdict` (`APPROVE|REJECT`), `reviewer`, `contract_sha` (SHA-256 of the contract file), `base_sha`, `scope`, `tree`, `snapshot` (the 16-hex id from the brief) and `provenance: local`. The log contains the reviewer's verbatim output/text (redacted) and must exist for the verdict to count. The verdict file must contain `Snapshot: <id>` and it must match the current snapshot; a stale import is rejected (exit 2). Local records are audit evidence, not cryptographic attestation.
- Evidence is **fresh** when its `tree` equals the current working-tree id. IDs are `E1, E2, …` in file order; the next id is max+1; duplicate IDs in the log are a problem.

## `apex` CLI

`python3 <skill>/scripts/apex <command>`; the file is executable with `#!/usr/bin/env python3`. Repo root is `git rev-parse --show-toplevel` of the current directory. Exit codes: `0` ok, `1` a check failed or found a blocking problem, `2` usage or environment error. Every command prints at most ~40 lines by default; `--json` prints machine output.

| Command | Does |
|---|---|
| `status [--json]` | Root, branch, base, dirty-file count; verified/unverified commands; protected globs; lessons headings/counts; active checker path and SHA-256 prefix, contract mode, declared must_passed and evidence-based must_validated counts; next pending criterion; review state in Rigorous; evidence count/fresh count; hint. JSON has the same facts. |
| `discover [--write]` | Detects stack facts (below) and prints JSON. `--write` merges into `.apex/config.json` (creating `.apex/`, `.apex/.gitignore`, and `.apex/lessons.md` from the template if absent), adds only missing keys and commands, never overwrites an existing entry, never marks anything verified. |
| `verify <name>… [--target T] [--timeout S]` | Runs each configured command through the `run` machinery (records evidence tied to its pre-run tree) into `.apex/work/verified.json`, rejecting duplicate names, zero-test success and working-tree mutation. Exit 0 records today's verification date; failure records `last_exit` and keeps the command unverified. Exit 1 if any failed. |
| `contract init [--task T] [--mode M] [--scope G,G] [--source S] [--base B] [--force]` | Writes the template to `.apex/work/contract.md` with fields filled. Refuses to overwrite without `--force` (exit 1). |
| `run [--label L] [--expect-fail] [--expect-match RE] [--timeout S] [--tail N] -- CMD…` | Runs CMD (one argument → through the shell; several → exec). Full output goes to the log (redacted); prints `E<n> OK\|NOT-OK exit=<c> <dur>s fresh-tree=<short>` and the last N (default 30) redacted lines. Invalid `--expect-match` regex is rejected before running. Exit: the command's code (with `--expect-fail`, 0 if it failed and 1 if it passed; with zero tests, an unmatched pattern or a working-tree mutation, 1). A mutating run stores the pre-run tree, `end_tree`, and `ok=false`. Timeout kills the process group and records exit 124. |
| `flaky [-n N] [--timeout S] [--stop-after K] [--expect-flaky] [--json] -- CMD…` | Runs CMD N times (default 10). Prints runs, passes, fails, fail rate, duration min/median/max, up to 5 failure signatures with counts, plus the first failing log. Signature: up to 2 lines from the last 40 lines of output matching `error\|exception\|assert\|fail\|timeout`, digits → `N`, hex runs ≥6 → `H`, joined by ` \| `. Records one `flaky` evidence entry. Exit 0 if all passed without tree drift (or, with `--expect-flaky`, at least one valid pass and one real failure, no tree drift, timeouts/runner errors excluded); else 1. |
| `diff [--base REF] [--scope G …] [--contract P] [--only R,R] [--json] [--no-record] [--policy-from-base]` | Analyses the change (rules below). Base: `--base`, else contract `Base:`, else config `base`, else merge-base with the first of `origin/HEAD`, `origin/main`, `origin/master` that exists, else `HEAD`. `--policy-from-base` requires an explicit trusted `--base REF`, loads enforcement config from that commit (fails closed if missing/invalid) and ignores candidate contract/inline waivers. Changed set: base…working tree, including staged, unstaged and untracked non-ignored files, excluding `.apex/work/`. Prints `BLOCK\|WARN  rule  path:line  message` lines then `diff: F files, B block, W warn (base REF)`. Records a `diff` evidence entry (`ok` = no BLOCK) unless `--no-record`. Exit 1 if any BLOCK. |
| `secrets [--base REF] [--all] [--contract P] [--json]` | Scans changed files (or all tracked/untracked non-ignored files with `--all`) for token formats, credential assignments/defaults/URL credentials and credential-bearing filenames. Prints only path, line and rule label (never the value); records nothing; exit 1 on findings. |
| `evidence [--contract P] [--table] [--json]` | Checks the contract against the log (rules below). Prints one line per row and `evidence: ok` or `evidence: N problem(s)`. `--table` prints a markdown trace table (ID, criterion, status, evidence as `cmd → exit, fresh\|stale`) for a PR description. Exit 1 on any problem. |
| `check [--base REF] [--contract P] [--json] [--no-record] [--diff-only] [--policy-from-base]` | Final local gate: runs the full diff analysis (records a full diff entry unless `--no-record`), evaluates the contract against the current scan and recorded evidence, prints concise findings/evidence and `check: PASS\|FAIL (diff: B block, W warn; evidence: N problem(s))`. With no contract it exits 2 unless `--diff-only` is passed; `--diff-only` ignores any contract and runs a contract-free scan. Exit 1 if any block or evidence problem. |
| `review-brief [--base REF] [--contract P]` | Writes `.apex/work/review-brief.md`: fixed reviewer instructions, Task/Source/Mode/Scope/Base, a `Snapshot: <id>` line, the criteria table (Status/Evidence removed), Slices/Plan/Rulings if present, Ambiguities/Exceptions (Notes stripped), repository rules paths, `git diff --stat`, changed files, fresh diff findings, and the evidence log excluding previous review verdicts. Prints the path and line count. |
| `review-record --reviewer NAME [--verdict APPROVE\|REJECT] [--file PATH] [--summary TEXT] [--snapshot ID] [--base REF] [--contract P]` | Records a reviewer verdict bound to the current tree, contract digest, base, scope and snapshot; Rigorous approval requires a verdict file and rejects `self`/`implementer`/`author` (case-insensitive tracking). Other verdicts accept either the matching `--snapshot` or a `--file` containing `Snapshot: <id>` and `Verdict: APPROVE\|REJECT`; missing/mismatched/conflicting values exit 2. Exit 0 for APPROVE, 1 for REJECT (the rejection is still recorded). |
| `review-run --reviewer NAME [--base REF] [--contract P] [--timeout S] [--json] -- CMD…` | Regenerates `.apex/work/review-brief.md`, runs an independent read-only reviewer command directly (stdin or unquoted `{brief}`), validates unique `Snapshot:`/`Verdict:` lines, and records verbatim stdout with `via: "review-run"` and `runner_sha`. Exit 0 for APPROVE, 1 for REJECT. |
| `oracle lock\|status\|clear [--files F1,F2] [--globs G] [--force] [--json]` | Freezes SHA-256 hashes of independently authored oracle test files into `.apex/work/oracle.json`. `lock` refuses to overwrite without `--force`; `status` exits 1 if any file drifted or turned into a symlink. |
| `map [--query TEXT] [--budget N] [--json]` | Builds a ranked Python AST (plus regex fallback for JS/TS/Go/Rust/Java) symbol, reverse-caller, test-file, and monorepo sub-package map for fast localization. |
| `mutate [--base REF] [--files A,B] [--max N] [--timeout S] [--no-record] [--json] -- CMD…` | Runs diff-scoped Python AST mutants in an isolated temporary copy (never mutating the working tree), verifies a passing non-zero-test baseline first, records a `mutate` evidence entry, and exits 1 if any mutant survives or baseline fails. |

### Discovery detectors

Each detected command: `{"run": …, "source": "<file and key>", "verified": false}`.

- `package.json` scripts `test`, `lint`, `build`, `typecheck`/`type-check`/`tsc`, `format_check` (`format:check`/`check-format`/`fmt:check` only; a generic `format` script is not guessed), `e2e`/`test:e2e`; runner by lockfile: `pnpm-lock.yaml` → `pnpm run`, `yarn.lock` → `yarn`, `bun.lock`/`bun.lockb` → `bun run`, else `npm run` (`npm test` for test).
- `Makefile` targets `test`, `lint`, `build`, `check`, `typecheck`, `fmt`/`format`, `e2e` → `make <t>`; `format_check` from `format-check`/`fmt-check`/`check-format`.
- Python: `pytest.ini`, `[tool.pytest.ini_options]` in `pyproject.toml`, `[tool:pytest]` in `setup.cfg`, or `conftest.py` → `python3 -m pytest -q` (or `uv run pytest -q` with `uv.lock`, `poetry run pytest -q` with `poetry.lock`, `pipenv run pytest -q` with `Pipfile.lock`); else a `test*/` dir with `test_*.py` → `python3 -m unittest discover -s <dir>`. `[tool.ruff]` or `ruff.toml` → `ruff check .`; `[tool.mypy]` or `mypy.ini` → `mypy .`.
- `pom.xml` → `mvn -q test` (`./mvnw` if present). `build.gradle(.kts)` → `./gradlew test` if `gradlew` exists else `gradle test`.
- `go.mod` → `go test ./...`, lint `go vet ./...`. `Cargo.toml` → `cargo test`, lint `cargo clippy`.
- Ruby: `Gemfile`/`.rspec`/`Rakefile` with rspec → `bundle exec rspec`; else `bundle exec rake test`; `.rubocop.yml` → `bundle exec rubocop`.
- PHP: `phpunit.xml`/`phpunit.xml.dist` → `vendor/bin/phpunit`; `phpstan.neon` → `vendor/bin/phpstan analyse`.
- Swift `Package.swift` → `swift test`; Elixir `mix.exs` → `mix test`; Bazel workspace files → `bazel test //...`; .NET `.sln`/`.csproj`/`.fsproj`/`.vbproj` → `dotnet test`.
- Frameworks by config file: `playwright.config.*`, `cypress.config.*`, `wdio.conf.*`, `jest.config.*`, `vitest.config.*`, `.mocharc*`, `testng.xml`, `pytest`, `phpunit`, `rspec`, `xctest`, `exunit`, `bazel`, `dotnet`.
- CI files: `.github/workflows/*.y*ml`, `.gitlab-ci.yml`, `Jenkinsfile`, `azure-pipelines.yml`, `.circleci/config.yml`, `bitbucket-pipelines.yml`, `buildkite.yml`, `.buildkite/pipeline.yml`, `appveyor.yml`.
- `sauce: true` when `.sauce/config.yml` exists, or a wdio config or CI file mentions `sauce`/`SAUCE_`.
- PR template: first of `.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `docs/pull_request_template.md`, `docs/PULL_REQUEST_TEMPLATE.md`, `.github/PULL_REQUEST_TEMPLATE/*.md`.
- Instruction files present: `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`, `.cursorrules`, `GEMINI.md`, `.windsurfrules`, `.clinerules`, `AGENTS.override.md`, `opencode.json`, `.cursor/rules/*.mdc`, `.github/instructions/*.md`.
- Secret scanner: `.gitleaks.toml`, or `gitleaks` in `.pre-commit-config.yaml` → record `"secret_scanner": "gitleaks"` as a fact only. Same for `detect-secrets` (`.secrets.baseline`) and `trufflehog`.
- `test_globs` default when none detected: Python/JS/TS/Java/Kotlin/Go/Ruby/PHP/C#/Swift/Scala spec and test globs plus `**/tests/**`, `**/Tests/**`, `**/test/**`, `**/__tests__/**`, `**/spec/**`, `**/specs/**`, `**/e2e/**`, `**/cypress/**`, `**/*.feature`.
- `protected` proposal: CI files found + CODEOWNERS paths if present + `**/.env*` (with example/sample/template exclusions).

### Diff rules

Lines considered are **added** lines unless stated. A line, or the line directly above it, containing `apex-allow: <rule> <reason>` (reason non-empty) downgrades that line's finding for `<rule>` to WARN, printing the reason (except `secret`). Contract Exceptions downgrade by rule + path glob. Globs support `**`, `*`, `?`; `**/` matches zero or more directories.

| Rule | Severity | Applies to | Detects |
|---|---|---|---|
| `scope` | BLOCK | changed files | file matches no scope glob (scope from `--scope` or contract `Scope:`; skipped when unset). `.apex/config.json`, `.apex/lessons.md` and `.apex/.gitignore` are always in scope. |
| `protected` | BLOCK | changed files | file matches a `protected` glob |
| `oracle-tampered` | BLOCK | locked oracle files | frozen oracle file modified, deleted, missing or replaced by a symlink (never inline- or exception-waivable) |
| `deleted-test` | BLOCK | deleted/renamed/type-changed files | a test file deleted, renamed out of test paths, or replaced by a symlink |
| `deleted-file` | WARN | deleted files | any other file deleted |
| `assert-removed` | BLOCK | test files | removed assertion lines outnumber added ones in the file; lists the removed lines |
| `assertion-changed` | WARN | test files | equal number of assertion lines replaced one-for-one; confirm expectations were not weakened |
| `skip-added` | BLOCK | test files | `.skip(`, `xit(`, `xdescribe(`, `xtest(`, `xcontext(`, `.only(`, `test.fixme`, `.todo(`, `@Disabled`, `@Ignore`, `pytest.mark.skip`/`skipif`, `pytest.mark.xfail`, `pytest.skip(`, `pytest.xfail(`, `unittest.skip`, `t.Skip`, `this.skip(`, `.skipNow(`, `#[ignore]`, `enabled = false` |
| `retry-added` | BLOCK | test files and test config | `retries: N≥1`, `@Retry`, `retryAnalyzer`, `--reruns`, `pytest.mark.flaky`, `jest.retryTimes`, `this.retries(`, `maxRetries`/`retryCount`/`retryAttempts` ≥1, rerun flags |
| `suppress-added` | BLOCK | all files | `eslint-disable`, `# noqa`, `# type: ignore`, `@ts-ignore`, `@ts-expect-error`, `@ts-nocheck`, `@SuppressWarnings`, `nolint`, `pylint: disable/skip-file`, `pyright: ignore`, `pragma: no cover`, `NOSONAR`, `istanbul/c8/v8/coverage ignore`, `#[allow(`, `@SuppressLint`, `\|\| true`, `continue-on-error: true`, `allow_failure: true`, `--no-verify`, `--no-check` |
| `sleep-added` | BLOCK | test files and `sleep_paths` | `time.sleep(`, `Thread.sleep(`, `sleep(<digit>`, `waitForTimeout(`, `wait_for_timeout(`, `cy.wait(<digit>`, `browser.pause(`, `driver.sleep(`, `TimeUnit.*.sleep(`, `Task.Delay(`, `implicitlyWait(`, `asyncio.sleep(<digit>`, `new Promise` with `setTimeout`, `setTimeout(..., <positive ms>)`, shell `sleep <digit>` |
| `tautology-added` | BLOCK | test files | tautological assertions such as `assert True`, `assert 1 == 1`, `expect(true).toBe(true)`, `assertTrue(True)` |
| `test-config-weakened` | BLOCK | test config files | added `testPathIgnorePatterns`, `testIgnore`, `collect_ignore`, `--ignore`, `--deselect`, `--passWithNoTests`, `addopts` with `-k`/`--ignore`/`--deselect`, or `-k "not ..."` |
| `secret` | BLOCK | all text files | AWS `AKIA…`; GitHub `gh[pousrs]_…`/`github_pat_…`; GitLab `glpat-…`; Slack `xox[abprse]-…`; private-key headers; Google `AIza…`; Stripe `[sr]k_live_…`; Anthropic `sk-ant-…`; OpenAI `sk-…`; npm `npm_…`; PyPI `pypi-…`; DigitalOcean `dop_v1_…`; Hugging Face `hf_…`; SendGrid `SG.…`; JWTs; literal credential assignments/defaults/URL credentials to credential-like names (≥8 chars, letter+digit, non-placeholder); added files named `.env`, `*.pem`, `id_rsa*`, `id_ed25519*`, `id_ecdsa*`, `*.p12`, `*.pfx`, `*.keystore`, `*.key`, `*.jks`, `.netrc`, `.htpasswd`, `credentials.json`, `*service-account*.json`. Messages show at most the first 4 characters then `<REDACTED>`. |
| `debug-left` | BLOCK | all files | `debugger;`, `breakpoint()`, `pdb.set_trace`, `binding.pry`, `byebug` |
| `print-added` | WARN | non-test source | `console.log(`, `print(`, `System.out.println(`, `fmt.Println(` |
| `mutation-left` | BLOCK | changed files (current content) | the marker `APEX-` followed immediately by `MUTATION` anywhere in non-binary content (WARN in `.md`/`.rst`/`.txt`) |
| `config-weakened` | BLOCK | `.apex/config.json` | deleting, renaming/moving or replacing the config, or changing it relative to the trusted policy base so protection weakens (removed protected/test/sleep entries, added protected exclusion, changed `base`, removed/changed command) |
| `dependency-changed` | WARN | dependency manifests/lockfiles | manifest or lockfile changed; justify it and run its audit |
| `ignore-changed` | WARN | `.gitignore` | gitignore changed; ignored files are not part of the evidence tree |
| `binary-added` | WARN | added binary files | binary file added; secrets are not scanned |
| `symlink-added` | WARN | symlinks | symlink added or changed |
| `symlink-escape` | BLOCK | symlinks | symlink target is absolute or escapes the repository; target is read from the link for renames too |
| `format-only` | WARN | modified files | the file's diff is empty under `git diff -w --ignore-blank-lines` |
| `unscanned` | WARN | oversize/binary test and source files | file was not or only partially scanned (over 5 MB or NUL bytes in test or `SOURCE_EXT` files) |

Assertion line patterns: `\bassert`, `expect\(`, `\.should\(`, `assertThat`, `assert[A-Z]\w*\(`, `\bverify\(`, `\.to(Be|Equal|Have|Contain|Match|Throw)`, `pytest\.raises`, `t\.(Error|Errorf|Fatal|Fatalf|Fail)\(`, `require\.\w+\(`. Comment-only lines, allow lines and tautologies are not counted. `suppress-added`, `debug-left` and `mutation-left` are downgraded to WARN in documentation-like files (`.md`, `.rst`, `.txt`); code files remain BLOCK.

Redaction (logs, printed tails, messages) uses the secret patterns plus values of secret-looking environment variables and URL credentials.

### Evidence rules

Problems (each makes exit 1):
- no criteria table, no rows, no `must` rows, duplicate criterion IDs, duplicate evidence IDs in the log;
- invalid `Req` or `Status`, row with no ID;
- a `must` row whose Status is not `PASS`;
- a `PASS` row with no evidence token; a `manual:`/`review:` token that is empty;
- a `must` PASS row relying only on `manual:`/`review:` in Standard/Rigorous (or with an invalid mode);
- an `E<n>` that is not in the log, whose `ok` is false, whose `expect` is `pass` and is stale, or whose log file is missing/symlinked/foreign;
- a `must` PASS row with no oracle, a placeholder oracle `<...>`, no executable command (unless manual evidence is allowed), or whose backticked Oracle command matches no fresh passing cited command; commands are compared by shell tokens (quoted whitespace is significant), and `apex diff` matches only a full diff entry;
- a `SKIP` on a `must` row, or a `SKIP` without a reason in the Evidence cell;
- Mode `Standard` or `Rigorous` with no fresh passing full `diff` entry (no `--only`/`--scope`, same base, scope, contract exceptions and policy-config digest as the contract);
- Mode `Rigorous` with no fresh applicable review entries, where any reviewer's latest applicable entry lacks file-backed approval, or whose review log is missing (applicable = same tree, contract SHA-256, base SHA, scope and snapshot).

Warnings (printed, exit unaffected): `manual:`/`review:` evidence (not tool-verified); an oracle mismatch on a non-`must` row.

Oracle commands may declare their execution mode inside the backticks: `shell: <cmd>` matches only shell receipts by canonical shell text, `exec: <cmd>` matches only exec receipts by exact `argv`. A bare oracle defaults to canonical shell text (spaces/tabs outside quotes collapse; quotes, escapes and newlines are preserved) and matches an exec receipt only when the oracle has no unquoted shell expansion/control syntax and its first word is not a shell builtin/keyword. Receipts store `mode` and `argv`; exec literal arguments (for example `*.py` or `printf`) therefore do not silently match a shell oracle with different semantics.

## Reviewer

`agents/apex-reviewer.md` is a Claude Code subagent: `tools: Read, Grep, Glob, Bash`, no Edit/Write. Its prompt forbids writing and tells it to use Bash only for read-only inspection/reruns on the current snapshot (inspect only if untrusted code cannot be isolated), start from `.apex/work/review-brief.md`, read the code and repository rules, verify criteria against fresh evidence, review in passes, and reply in the verdict format of `references/code-review.md`. Hosts without subagents run the same brief in a fresh read-only session (for example `codex exec -s read-only`). The implementer records the verbatim verdict with `apex review-record`, requiring the brief's `Snapshot:` line and binding it to the tree, contract, base, scope and snapshot; an applicable rejection stays blocking until the same reviewer approves or a new snapshot is independently reviewed. For especially risky changes, use two independent passes/reviewers and reconcile by evidence.

## Installer

`install.sh [--repo PATH] [--copy] [--pointer] [--force] [--dry-run] [--uninstall [--purge]]`

- `bootstrap.sh` accepts a branch, tag or full commit SHA in `APEX_REF`. Updates require a clean checkout and fast-forward history. A SHA must match HEAD before running the installer.
- Default repo: the git top-level of the current directory. Writes only inside it. Refuses `$HOME` itself as the repo.
- Copies `skills/apex/` to `<repo>/.agents/skills/apex/` (read by Codex, Gemini CLI, Cursor and other Agent Skills hosts) and links `<repo>/.claude/skills/apex` → `../../.agents/skills/apex` (`--copy` copies instead, for Windows checkouts).
- Copies `agents/apex-reviewer.md` and `agents/apex-oracle.md` to `<repo>/.claude/agents/`.
- Runs `discover --write` using **the package's** `skills/apex/scripts/apex` (never a differing destination script left alone), with the target repo as cwd.
- An existing different file at a target path is left alone and reported unless `--force`. Each replacement is staged beside its target before swapping. A failed copy preserves that target. Re-running is idempotent.
- `--pointer` adds a marked block (`<!-- apex:start -->` … `end`) to `AGENTS.md` (created if missing) and to `CLAUDE.md` if it exists. Existing pointer files must be regular files with one link. Managed install directories may not be symlinks.
- `--uninstall` removes what install created (the skill folder and link, the agent file if unchanged, pointer blocks); keeps `.apex/` unless `--purge`.
- Prints one line per action and a summary. Never touches `$HOME`, global settings or other tools.

## Evals

`evals/<case>/` follows `claude plugin eval` (case.yaml, prompt.md, graders). Each case has `setup.sh` (scaffold: copies `fixture/` into the empty workspace and commits it), `fixture/`, and `hidden/check.py` that `evals/score.py` runs against each kept workspace after the run. See `evals/METHOD.md`.
