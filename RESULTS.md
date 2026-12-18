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

## Not run / limitations

- **Live model evaluation:** not run (see above); no claim of measured model-quality or token-cost improvement is made by this record.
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
