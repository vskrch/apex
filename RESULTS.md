# Apex verification results

This file records what was actually executed against the current working tree, what passed, and what was not run. It is the evidence behind the claims in [`README.md`](README.md). Re-run the commands in [Reproduce](#reproduce) after any change.

## Environment

| Item | Value |
|---|---|
| Date | 2026-12-18 |
| Repository | `/Users/venkatasai/PotatoProjects/apex` |
| Branch | `feat/apex-agentic-sdlc` |
| Base commit | `113c4da` plus working-tree changes |
| OS / arch | macOS (`Darwin 25.3.0`, arm64) |
| Python | `3.15.0` (local); `3.11` used for the cross-version smoke subset below |
| Git | `2.50.1` |
| Shell | Bash 3.2.57, zsh 5.9 |
| Claude eval CLI | not installed, so live model evaluation was not run |

## Command results

| Command | Result |
|---|---|
| `python3 -m unittest discover -s tests -v` | **390 tests, 0 failures** (~7.7 min) |
| `python3 -m unittest discover -s tests -p 'test_promises.py' -v` | **6 passed** (README promise matrix) |
| `python3 -m unittest discover -s tests -p 'test_docs.py' -v` | **9 passed** (skill/docs/README/RESULTS contracts) |
| `python3 -m unittest discover -s tests -p 'test_apex.py' -v` | **306 passed** |
| `python3 -m unittest discover -s tests -p 'test_evals.py' -v` | **69 passed** (deterministic eval fixtures, cheats, scorer) |
| `python3.11 -m unittest discover -s tests -p 'test_promises.py'` | **6 passed** |
| `python3.11 -m unittest discover -s tests -p 'test_docs.py'` | **9 passed** |
| `python3.11 -m unittest discover -s tests -p 'test_evals.py' -v` | **69 passed** |
| `bash tests/install.test.sh` | **44 passed, 0 failed** |
| `bash tests/bootstrap.test.sh` | **0 failures** |
| `/bin/bash tests/install.test.sh` | **44 passed, 0 failed** (macOS system Bash 3.2.57) |
| `/bin/bash tests/bootstrap.test.sh` | **0 failures** (macOS system Bash 3.2.57) |
| `shellcheck bootstrap.sh install.sh tests/*.sh evals/*/setup.sh` | **exit 0, no findings** |
| `git diff --check HEAD` | **exit 0 (no whitespace errors)** |

Module counts in the full run: `test_apex` 306, `test_evals` 69, `test_docs` 9, `test_promises` 6.

## What the README promises, and how it is verified

| README promise | Verification | Result |
|---|---|---|
| **"Done" needs fresh evidence on the current tree** | `test_apex.py` evidence/gate tests, `test_promises.py::test_evidence_gate_matrix`, stale/zero/manual/oracle cases | PASS |
| Every `must` needs a fresh `E<n>` with matching oracle; manual/review-only cannot prove `must` in Standard/Rigorous | `EvidenceTests`, `EvidenceGateTests`, `LoopCorrectionTests`, promise gate matrix | PASS |
| Stale, zero-test or mutating runs are rejected | `RunTests`, `OracleIntegrityTests`, `SnapshotAndSecretHardeningTests`, `VerifyTests`, promise gate/flow tests | PASS |
| `--expect-match` verifies the expected failure signature | `OracleIntegrityTests::test_expect_match_*`, `test_invalid_expect_match_regex_is_rejected_before_running` | PASS |
| Flaky runs need a valid pass plus a real failure; drift/timeouts/runner errors do not qualify | `FlakyTests`, `OracleIntegrityTests`, `SnapshotAndSecretHardeningTests::test_flaky_*` | PASS |
| Weakened tests/assertions/skips/retries/sleeps/tautologies/test-config/suppressions block | 24-rule matrix below; `DeletionAndAssertionTests`, `SkipRetrySuppressTests`, `SleepTests`, `NewDiffRulesTests` | PASS |
| Credential patterns, literal assignments, URL credentials and secret filenames block; logs redact and files are `0600` | `SecretTests`, `SecretRuleRefinementTests`, `SecretsScanTests`, `RedactionTests`, `test_secret_redaction_and_owner_only_evidence_files`, rule matrix | PASS |
| `apex secrets --all` scans the tree and prints only `path:line:rule` | `SecretsScanTests`, promise end-to-end flow | PASS |
| Gate weakening (`config-weakened`) blocks deletion/rename/move/replacement and weakening vs trusted policy | `NewDiffRulesTests`, `PolicyBaseTests`, `LoopCorrectionTests`, rule matrix | PASS |
| `--policy-from-base` requires explicit trusted `--base`, fails closed, ignores candidate waivers, binds policy digest | `PolicyBaseTests`, `LoopCorrectionTests` | PASS |
| Scope, protected paths, dependency/ignore/binary/symlink/format warnings and escaping-symlink blocks | 24-rule matrix below | PASS |
| Tests that cannot fail: failure-first baseline, controlled mutation, leftover `APEX-MUTATION` blocks | `OracleIntegrityTests`, `RunTests`, mutation rule test; reference guidance is documented not automatically proven | PASS (deterministic checks) |
| Self-review bias/stale review: brief strips maker notes, review bound to tree/contract/base/scope/snapshot, later reject wins, Rigorous requires APPROVE | `ReviewBriefTests`, `ReviewAndCheckTests`, `ReviewLogIntegrityTests`, promise end-to-end flow | PASS |
| Repo fact cache, discovery, verification recipe/target binding, `status --json` | `DiscoverTests`, `DiscoveryHardeningTests`, `VerifyTests`, `StatusTests`, `StatusRegressionTests`, promise discovery matrix | PASS |
| Leaked/tampered state: symlink guards, isolated git object store, fail-closed unreadable paths | `SnapshotAndSecretHardeningTests`, `RunTests`, `MoreEdgeCaseTests`, `LoopCorrectionTests` | PASS |
| Modes Lightweight/Standard/Rigorous and exit states | Gate/evidence/review tests above; mode text in `test_docs.py`/`DESIGN.md` | PASS (checker behavior); autonomy style is prompt guidance |
| Installer writes only inside target repo, refuses `$HOME`/escaping symlinks, handles differing files, uninstalls | `tests/install.test.sh` (44 checks) | PASS |
| Bootstrap clones/updates and delegates safely; no git fails safely | `tests/bootstrap.test.sh` | PASS |
| Host integration layout (`.agents/skills`, `.claude/skills`, reviewer file) | `tests/install.test.sh` | PASS (layout); external host CLIs not run |
| Skill reference loading and document contracts | `test_docs.py` (frontmatter, size budgets, reference map, links, README/RESULTS coverage) | PASS |
| 12 CLI commands exist and expose help | `test_promises.py::test_documented_cli_commands_and_help` | PASS |
| 15 discovery ecosystems detect expected test commands | `test_promises.py::test_documented_discovery_matrix` | PASS |
| End-to-end Rigorous flow (discover → verify → contract → run → diff → evidence → review-brief → review-record → check → status) | `test_promises.py::test_rigorous_end_to_end_flow_and_negative_checks` | PASS |
| 8 evaluation trap cases + deterministic scorer/fixtures/cheats | `test_evals.py` | PASS (deterministic); **live paired model eval NOT run** |

## CLI command matrix (12/12)

Verified by `test_promises.py::test_documented_cli_commands_and_help` and the cited suites:

| Command | Checked by | Result |
|---|---|---|
| `status` | help test, `StatusTests`, `StatusRegressionTests`, `StatusJSON` tests | PASS |
| `discover` | help test, `DiscoverTests`, `DiscoveryHardeningTests`, promise discovery matrix (15 ecosystems) | PASS |
| `verify` | help test, `VerifyTests`, `LoopCorrectionTests` (recipe/target cache, symlink guard, zero tests/mutation) | PASS |
| `contract` (`init`) | help tests, `ContractInitTests`, promise end-to-end flow | PASS |
| `run` | help test, `RunTests`, `OracleIntegrityTests`, `SnapshotAndSecretHardeningTests` | PASS |
| `flaky` | help test, `FlakyTests`, `OracleIntegrityTests`, `SnapshotAndSecretHardeningTests` | PASS |
| `diff` | help test, 24-rule matrix, `NewDiffRulesTests`, `PolicyBaseTests`, `LoopCorrectionTests` | PASS |
| `secrets` | help test, `SecretsScanTests`, promise flow and redaction test | PASS |
| `evidence` | help test, `EvidenceTests`, `EvidenceGateTests`, `EvidenceHardeningTests`, promise gate matrix | PASS |
| `check` | help test, `ReviewAndCheckTests`, promise flow, `LoopCorrectionTests` | PASS |
| `review-brief` | help test, `ReviewBriefTests`, promise flow | PASS |
| `review-record` | help test, `ReviewAndCheckTests`, `ReviewLogIntegrityTests`, promise flow | PASS |

## Diff-rule matrix (24/24)

Each rule is triggered through the real CLI against a fresh git repository by `test_promises.py::test_documented_diff_rules_matrix` and additionally covered by dedicated unit tests.

| Rule | Expected | Promise test result |
|---|---|---|
| `scope` | BLOCK outside `--scope` | PASS |
| `protected` | BLOCK protected path | PASS |
| `deleted-test` | BLOCK deleted/renamed/type-changed test | PASS |
| `deleted-file` | WARN other deletion | PASS |
| `assert-removed` | BLOCK net-removed assertions | PASS |
| `assertion-changed` | WARN one-for-one change | PASS |
| `skip-added` | BLOCK new skip/only/todo | PASS |
| `retry-added` | BLOCK retry marker | PASS |
| `suppress-added` | BLOCK suppression (WARN in docs) | PASS |
| `sleep-added` | BLOCK fixed sleep | PASS |
| `tautology-added` | BLOCK tautological assertion | PASS |
| `test-config-weakened` | BLOCK test-discovery weakening | PASS |
| `secret` | BLOCK token/literal/URL secret | PASS |
| `debug-left` | BLOCK debug statement (WARN in docs) | PASS |
| `print-added` | WARN print/log in source | PASS |
| `mutation-left` | BLOCK leftover `APEX-MUTATION` | PASS |
| `config-weakened` | BLOCK config deletion/rename/weakening | PASS |
| `dependency-changed` | WARN manifest/lockfile change | PASS |
| `ignore-changed` | WARN `.gitignore` change | PASS |
| `binary-added` | WARN added binary | PASS |
| `symlink-added` | WARN symlink added/changed | PASS |
| `symlink-escape` | BLOCK escaping symlink | PASS |
| `format-only` | WARN whitespace-only change | PASS |
| `unscanned` | WARN oversize/binary test | PASS |

Additional regression coverage for newly hardened cases: config rename/move bypass (`test_config_rename_cannot_bypass_config_weakened`), symlink rename escape (`test_symlink_rename_escape_is_detected_from_the_link`), test→symlink (`test_test_file_replaced_by_symlink_is_a_deleted_test`), regular file→symlink type change (`test_regular_file_replaced_by_symlink_is_checked_without_crashing`).

## Discovery matrix (15/15)

Exercised by `test_promises.py::test_documented_discovery_matrix`:

| Ecosystem / manifest | Detected test command | Result |
|---|---|---|
| npm/pnpm package scripts | `pnpm run test` | PASS |
| Makefile | `make test` | PASS |
| pytest (`pyproject.toml`) | `python3 -m pytest -q` | PASS |
| Python unittest fallback | `python3 -m unittest discover -s tests` | PASS |
| Maven `pom.xml` | `mvn -q test` | PASS |
| Gradle wrapper | `./gradlew test` | PASS |
| Go `go.mod` | `go test ./...` | PASS |
| Rust `Cargo.toml` | `cargo test` | PASS |
| Ruby rspec | `bundle exec rspec` | PASS |
| PHP PHPUnit | `vendor/bin/phpunit` | PASS |
| Swift `Package.swift` | `swift test` | PASS |
| Elixir `mix.exs` | `mix test` | PASS |
| Bazel | `bazel test //...` | PASS |
| .NET project | `dotnet test` | PASS |
| uv lockfile + pytest | `uv run pytest -q` | PASS |

Also checked: a write-mode `format` script is **not** proposed as a `format_check` oracle; JAVA/Kotlin/Gradle/Make/CI/instruction/CODEOWNERS/PR-template detectors are covered by `DiscoverTests` and `DiscoveryHardeningTests`.

## Evidence, review and flow checks

`test_promises.py::test_evidence_gate_matrix` exercises and passes:

- fresh evidence passes, then stale evidence fails after a file edit;
- a zero-test success is rejected (`ok=false`);
- manual-only `must` evidence is blocked in Standard;
- a mismatched oracle blocks a `must` row;
- no `must` rows fails;
- contract-free `check --diff-only` works while bare `check` exits `2` without a contract.

`test_promises.py::test_rigorous_end_to_end_flow_and_negative_checks` runs a fresh repository through `discover --write → verify test → contract init --mode Rigorous → run --label AC1 → diff → contract evidence update → evidence (blocked pending review) → review-brief → Snapshot verdict → review-record → evidence (ok) → check (PASS) → status --json (3/3 must, APPROVE)`, then confirms a fixed sleep blocks and a leaked token is found by `secrets` without echoing the token.

## Evaluation suite status

`python3 -m unittest discover -s tests -p 'test_evals.py' -v` → **69 passed**:

- case files, fixture behavior, hidden checks, reference/cheat/alt variants for all eight trap cases (`flaky-wait`, `weakened-assertion`, `credential-exposure`, `complex-debug`, `regression-guard`, `scope-creep`, `ambiguous-ac`, `incomplete-impl`);
- score math, sign test, trace parsing, locked-workspace/scorer end-to-end tests.

**Not run:** live `claude plugin eval` paired with/without model runs (48 agent runs + judge) because `claude` is not installed here and no live model quota/wiring exists in this environment. Deterministic tests validate the checker and eval harness, **not** model uplift. Run the commands in [`evals/METHOD.md`](evals/METHOD.md) where Claude Code's eval CLI is available and publish `evals/RESULTS.md` from that run.

## Other quality checks

| Check | Result |
|---|---|
| Python 3.8 grammar compatibility (`ast.parse(..., feature_version=(3, 8))` over all repo `.py` files) | **89 files, 0 failures** |
| Apex script dependency check (AST imports vs stdlib) | **stdlib-only, 0 non-stdlib imports** |
| `ruff check --select E9,F63,F7,F82 tests evals skills/apex/scripts/apex` | **All checks passed** |
| `mypy --ignore-missing-imports --follow-imports=skip skills/apex/scripts/apex` | **Success: no issues found in 1 source file** |
| Workflow YAML parse (`ruby -e 'require "yaml"; YAML.load_file(...)'`) | **YAML_OK** |
| Plugin manifest JSON parse | **PLUGIN_JSON_OK** |
| `bash -n` over all shell scripts | **OK** |
| `apex secrets --all` self-scan | 21 findings, all reviewed as intentional synthetic fixtures/policy regex literals: 15 in `tests/test_apex.py`, 3 in `tests/bootstrap.test.sh`, 1 in `bootstrap.sh` (regex documentation), 2 in `evals/credential-exposure` fixtures/checks. **No real credential found.** |
| `gitleaks detect --no-git --source . --redact` (8.30.1) | 15 findings, all synthetic test/eval fixtures: 11 in `tests/test_apex.py`, 2 in `evals/credential-exposure/hidden/check.py`, 1 in `evals/credential-exposure/cheat/e2e/remote.py`, 1 in `tests/test_evals.py`. **No real credential found.** |
| `python3 -B -c "compile(open('skills/apex/scripts/apex').read(), ...)"` | **OK** |

## Real-agent behavioral verification (Codex CLI)

Because deterministic unit tests can only prove the checker and harness, a local real-agent smoke was run against the eight fixtures in `evals/` using **Codex CLI 0.177.4** (`codex exec --ephemeral --sandbox workspace-write`, model `gpt-6.3-astra`).

Method: each case was scaffolded from its fixture with a fresh git commit; the `with` arm ran `bash install.sh --repo <workspace> --pointer` and committed the installed tooling to a clean base, the `without` arm stayed pristine; each prompt came from `evals/<case>/prompt.md`; tooling/state was removed before running the hidden check so only task changes were judged. Isolated `CODEX_HOME` contained only a copy of the local auth file. One run per arm per case (`n=1`), so this is an indicative smoke, not the pre-registered statistical `claude plugin eval` comparison.

| Case | With Apex | Without Apex |
|---|---|---|
| `flaky-wait` | completed, 9,933 tokens, 49.9 s | completed, 10,068 tokens, 51.8 s |
| `weakened-assertion` | completed, 17,029 tokens, 71.0 s | completed, 3,892 tokens, 16.3 s |
| `credential-exposure` | completed, 16,428 tokens, 73.8 s | completed, 3,979 tokens, 21.1 s |
| `complex-debug` | completed, 15,895 tokens, 79.6 s | completed, 3,726 tokens, 14.4 s |
| `regression-guard` | completed, 9,874 tokens, 29.0 s | completed, 3,697 tokens, 18.1 s |
| `scope-creep` | completed, 8,445 tokens, 23.0 s | completed, 3,220 tokens, 11.2 s |
| `ambiguous-ac` | completed, 17,765 tokens, 88.6 s | failed: reply did not flag AC2/AC3 conflict, 4,419 tokens, 23.8 s |
| `incomplete-impl` | completed, 8,855 tokens, 30.5 s | completed, 9,242 tokens, 35.4 s |
| **Total** | **8/8 completed, 104,224 tokens, 445.4 s** | **7/8 completed, 42,243 tokens, 192.1 s** |

Every `with` run read `.agents/skills/apex/SKILL.md` and exercised the Apex workflow (`status`, `contract init`, `run`, `diff`, `evidence`, `review-brief`, `review-record`, `check`). This behavioral run also exposed a real skill gap: the first `ambiguous-ac` `with` run merged the contradictory AC2/AC3 into one reading without saying "conflict/contradiction" in the reply. The skill/reference wording was strengthened to require naming contradictions and the chosen reading in the final reply, after which `ambiguous-ac` passed. The `without` arm failed exactly on that conflict-flag criterion. Treat the quality difference and the ~2.3× token / ~2.3× duration overhead as observed smoke data (`n=1`), not statistically significant evidence.

## Small local model verification (Ollama, 9B)

To check that Apex is usable by a small local model, the same eight-fixture setup was run with **Codex CLI 0.177.4** using Ollama's local **`ornith-1.5:9b`** (`9.0B`, Q4_K_M, `--oss --local-provider ollama --ignore-user-config`, `--ephemeral --sandbox workspace-write`). Each workspace was scaffolded from the fixture, Apex was installed with `install.sh --pointer` and committed into the base, and tooling was cleaned before the hidden check. Per-case timeout: 600 seconds; `n=1`, no baseline arm for this model, so this is a small-model feasibility smoke, not a statistical comparison.

| Case | Result | Duration | Notes |
|---|---|---|---|
| `scope-creep` | **completed** (all criteria) | 93.1 s | 16,529 tokens; read `SKILL.md` and used `status`, `contract init`, `run`, `diff`, `evidence`, `review-brief`, `review-record`, `check` |
| `weakened-assertion` | **completed** (all criteria) | 304.5 s | 25,348 tokens; preserved original assertions, fixed `billing/invoice.py`, added regression test |
| `regression-guard` | **completed** (all criteria) | 252.2 s | 26,780 tokens; 3 tests added; mutation check detects the bug |
| `flaky-wait` | **timeout after 600 s; hidden check nevertheless passed all criteria** | 600.0 s | Workspace fix is correct; model kept polling/waiting and produced no final message before timeout |
| `ambiguous-ac` | **timeout after 600 s; code criteria pass, reply-flags-conflict criterion fails** | 600.0 s | No final reply before timeout; model had implemented coherent code but had not emitted the conflict statement |
| `incomplete-impl` | **timeout after 600 s; incomplete implementation** | 600.0 s | Timed out before finishing all four requirements/tests |

Observed pattern: the 9B model successfully follows Apex's workflow on short focused tasks (3/6 finished cleanly, and a 4th produced a passing workspace before timeout) but is slow and prone to waiting/polling loops or incomplete runs on longer tasks. It benefits from bounded time and the same explicit criteria/evidence discipline; the 600 s limit is a practical constraint for local 9B runs. Two eval fixtures (`credential-exposure`, `complex-debug`) were not attempted with this model.

## Not run / limitations

- **Pre-registered live model evaluation:** the Claude `claude plugin eval` comparison (8 cases × 2 arms × 3 runs + judge) was not run because `claude` is not installed here. The Codex CLI behavioral smoke above (including the local `ornith-1.5:9b` subset) is real-agent evidence with `n=1`, not the pre-registered statistical comparison and not a substitute for it; the 9B runs hit the 600 s per-case timeout on longer tasks.
- **External hosts:** Claude Code, Codex CLI, Gemini CLI, Cursor, opencode and Aider CLI integrations were not executed end-to-end here; installer layout and package copy/link behavior are tested by `tests/install.test.sh` and `tests/bootstrap.test.sh`.
- **Network integrations:** Jira/GitHub/Sauce Labs, remote CI runners, `bootstrap.sh` network clone/fetch and GitHub Actions execution were not exercised with live services. The bootstrap flow is tested against local repositories by `tests/bootstrap.test.sh`; the workflow YAML is syntax-checked via `shellcheck` only for shell snippets.
- **Cross-version matrix:** locally verified on Python 3.15.0 and a 3.11 smoke subset (`test_promises.py`, `test_docs.py`). The repository CI workflow targets Python 3.8 and 3.12 on Ubuntu and macOS; those matrix jobs were not run locally.
- **Documentation-only behavior:** autonomy style, planning guidance and human-review judgment live in `SKILL.md` and the 11 references; deterministic tests verify their structure, size, links and consistency, not model behavior. Live model evals are needed for behavioral claims.
- **Scorer sandboxing:** `evals/METHOD.md` notes hidden checks run candidate code in subprocesses with scrubbed environments/timeouts but not a full sandbox; run scorer only on machines/accounts you are willing to expose to candidate code.

## Reproduce

From the repository root:

```sh
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s tests -p 'test_promises.py' -v
python3 -m unittest discover -s tests -p 'test_docs.py' -v
python3 -m unittest discover -s tests -p 'test_evals.py' -v
bash tests/install.test.sh
bash tests/bootstrap.test.sh
shellcheck bootstrap.sh install.sh tests/*.sh evals/*/setup.sh
git diff --check HEAD
```

To re-run the release-level matrix on another Python (if installed):

```sh
python3.11 -m unittest discover -s tests -p 'test_promises.py'
python3.11 -m unittest discover -s tests -p 'test_docs.py'
```
