# Verification

Read when writing or changing tests, choosing oracles, or deciding whether a criterion is proven.

## What counts as evidence

A stranger must be able to rerun it and get the same answer. Evidence is strongest when it is:

- a **fresh** recorded `apex run` whose tree ID equals the current working tree;
- produced by the command named in the criterion's Oracle (for `must` rows, a mismatched oracle is a problem). Oracle cells are canonical shell text; use `exec: <argv>` or `shell: <cmd>` inside the backticks when execution mode matters;
- a test that **fails before the change and passes after it**, or a controlled mutation that makes it fail;
- the repository's own suite, linter, type checker, build, scanner or a real observed program run.

Weak evidence: output from before the last edit (stale), a tool success message without checking the effect, "it compiles", reading the code, a test that passes when the behaviour is broken, a run where **zero tests executed**, or a command that modified the tree while it ran (the receipt is tied to the pre-run tree and is stale).

`apex evidence` checks tree freshness, oracle binding, expectations, log presence, diff freshness and Rigorous review. Treat a subagent summary or earlier message as a claim until you check the artifact.

## Proving that a test can fail

Choose one per new or changed test, cheapest first:

1. **Bug fix: failure first.** Write the regression test, run it on the unfixed code with `apex run --expect-fail --expect-match '<assertion/error signature>' -- <test>`, then fix and run it normally. Cite both runs. Match a real behaviour failure, not an import/collection error, timeout or missing command.
2. **Test written after the code: controlled mutation.** Break the guarded behaviour in the smallest way (flip a comparison, drop a branch, return a constant), mark that line with `APEX-` immediately followed by `MUTATION`, run `--expect-fail` with an expected-match signature, revert, then `apex diff` (which blocks leftovers).
3. **Characterization before refactor:** record the old behaviour with tests first, then prove they still pass unchanged in shape after refactoring.
4. **Property/differential checks** for parsers, transformations, serializers and refactors: seeded round-trip, idempotence, invariants or comparison with the prior implementation; save the seed and any minimized counterexample.
5. **No practical mutation** (generated code, visual layout): say which criterion rests on a test you could not show failing.

A test that passes against the mutation is not testing that behaviour; fix the test, not the mutation. For resource or interaction behaviour, add a property-style or boundary test; for high-risk logic, target one plausible wrong implementation per invariant.

## Assertions that verify behaviour

- Assert outputs and observable state, not that a helper was called, unless the call is the behaviour.
- Assert exact values where the contract states them. `assertTrue(result)`, `is not None` and tautologies prove almost nothing.
- Each test fails for one reason, and its failure message names the expectation. Before writing it, name the production break it catches; reject change-detector tests, source-text assertions, mock-existence assertions and framework tests.
- Avoid asserting internal structure or reimplementing the implementation in assertions. Watch for mock drift: a mock that behaves unlike the real dependency can prove nothing.
- Never change an expected value to match new output unless the contract says the old value was wrong; if it does, quote that criterion in the contract row.
- A new test file with no failing assertion, a `test` config that ignores tests, or output full of new warnings is not verification. Run the full relevant suite before `DONE`, even if you iterated on one test.

## Choosing oracles

- Use the narrowest command that proves the criterion while iterating (`test_one`), and the relevant suite before finishing.
- Run the repository's linters, type checker, build, secret scanner and dependency/security checks when the change touches what they cover.
- A criterion about runtime behaviour (CLI, endpoint, page, migration) needs the thing run and observed, not only a unit test. Capture the observed result or artifact path in redacted form. For performance or accessibility criteria, use the repository's benchmark/budget tool (for example Lighthouse/axe) or an explicit observed check; do not infer them from unit tests.
- Check the test count. `apex run` rejects zero-test success output; a runner that exits 0 with no tests does not prove anything.
- When an oracle cannot run here (missing credentials, production data, unavailable SaaS), leave its contract Status `TODO` or `BLOCKED` (never `PASS`), report it `UNVERIFIED`, and say what would verify it. Do not substitute a weaker check silently.

## Rationalizations to reject

| Excuse | Rebuttal |
|---|---|
| "The test passed locally, so it is verified." | Only a fresh recorded run on the current tree counts; rerun with `apex run`. |
| "I will rerun the suite after the last small edit." | Every edit after evidence makes it stale; rerun the oracle. |
| "The assertion was too strict; I relaxed it." | Either the contract says the old expectation was wrong, or the test is weakened. |
| "It only fails sometimes, add a retry/sleep." | Measure with `apex flaky`, classify, fix the cause; retries/sleeps hide defects. |
| "The command exited 0, so tests ran." | Check the test count and output; zero-test runs are rejected. |
| "The reviewer will catch it." | The implementer owns the criteria; review is a second check, not a substitute. |

## Flakiness

Measure the failure rate before with `apex flaky -n 20 --expect-flaky -- <cmd>`, and after the fix run `apex flaky -n 20 -- <cmd>` (higher counts for rare flakes) expecting 0 failures; the test must still fail when the guarded behaviour is broken. Record order, seed, worker count and environment when relevant. Report `0/N observed`, never "flake-free". Quarantine is not passing evidence and needs approval, ownership and an expiry.
