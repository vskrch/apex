# Verification

Read when writing or changing tests, choosing oracles, or deciding whether a criterion is proven.

## What counts as evidence

| Strong | Weak, so say so in the report |
|---|---|
| A test that fails before the change and passes after it | A test written after the code that was never seen to fail |
| A recorded `apex run` on the current tree (fresh) | Output from before the last edit (stale) |
| The repository's own suite, linter, type checker or build | "It compiles", or a reading of the code |
| Running the program and observing the behaviour | A tool's success message without checking the effect |

`apex evidence` flags stale and failing evidence. Treat a subagent's summary or your own earlier message as a claim: check the file, exit code or output it describes.

## Proving that a test can fail

Choose one per new or changed test, cheapest first:

1. **Bug fix: failure first.** Write the regression test, run it on the unfixed code with `apex run --expect-fail -- <test>`, then fix the code and run it again normally. Cite both runs.
2. **Test written after the code: controlled mutation.** Break the behaviour the test guards in the smallest way (flip a comparison, drop a branch, return a constant), add the comment `APEX-MUTATION` on that line, and run `apex run --expect-fail -- <test>`. Revert the mutation, then run `apex diff`, which blocks any leftover `APEX-MUTATION` marker.
3. **No practical mutation** (generated code, UI layout): say which criterion rests on a test you could not show failing.

A test that passes against the mutation is not testing that behaviour. Fix the test, not the mutation.

## Assertions that verify behaviour

- Assert on outputs and observable state, not on the fact that a function was called, unless the call is the behaviour.
- Assert exact values where the contract states them. `assertTrue(result)` and `is not None` prove almost nothing.
- Each test fails for one reason, and its failure message names the expectation.
- Never change an expected value to match new output unless the contract says the old value was wrong. If it does, quote that criterion in the contract row.

## Choosing oracles

- Use the narrowest command that proves the criterion while you iterate (`test_one`), and the relevant suite before you finish.
- Run the repository's linters, type checker and build when the change touches what they cover.
- A criterion about runtime behaviour, such as a CLI, an endpoint or a page, needs the thing run and observed. A unit test alone does not prove it.
- When an oracle cannot run here (missing credentials, Sauce Labs, production data), mark the criterion UNVERIFIED and say what would verify it. Do not substitute a weaker check silently.
