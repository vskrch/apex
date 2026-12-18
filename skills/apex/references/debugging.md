# Debugging

Read for a bug, a failing or flaky check, or a regression. No code change before step 3 has evidence.

## Steps

1. **Reproduce.** Find the smallest command that shows the failure and record it: `apex run --expect-fail -- <cmd>`. Intermittent failure: `apex flaky -n 20 --expect-flaky -- <cmd>` to measure the rate and group the failure signatures. If you cannot reproduce it, collect what you can (CI logs, versions, environment) and say so; do not fix blind.
2. **Collect evidence.** Read the full error, the stack trace, the code on that path, and `git log -p` for recent changes to it. Compare with a passing case: another input, environment or commit. `git bisect run <cmd>` finds the commit that introduced a regression.
3. **List hypotheses.** Write two or three causes the evidence allows, each with an experiment that would rule it out.
4. **Test them one at a time,** cheapest first: add a log line or an assertion, pin one variable, or run a single test. Change one thing per experiment, and remove the instrumentation afterwards.
5. **Fix the cause, not the symptom.** The smallest change that removes the cause. If the same cause can be reached by another path, cover that path too.
6. **Prove it.** The reproduction now passes. For a flaky test, `apex flaky -n 20` (or more for rare flakes) shows 0 failures.
7. **Check for regressions.** Run the suite for the area and any callers you changed.

Two fixes that change the same thing in different words count as one attempt. After a second failed attempt, go back to step 3 with the new evidence before trying anything else.

## Classifying a flaky or failing test

Decide which kind of failure it is before you change anything, and write the class in the contract:

| Class | Signs | Fix lives in |
|---|---|---|
| Application defect | Wrong result under some timing, data or order; reproducible with the right input | Product code, plus a regression test |
| Automation defect | Fixed sleeps, races with async UI, shared or leaked test data, order dependence, brittle locators, wrong assertion | Test code |
| Infrastructure failure | Grid or Sauce Labs session errors, browser or driver crashes, DNS or connection resets, quota limits | CI or infrastructure config; report it, don't mask it in tests |
| Environmental instability | Passes locally, fails only on a runner, time zone, locale, CPU load or clock | Make the test independent of that variable, or document the limit in lessons |

Evidence for a class: the failure signatures from `apex flaky`, whether failures follow the test's order (`-p no:randomly`, or `--runInBand` against parallel runs), and whether they follow the machine.

Never "fix" a flake with a longer sleep, a retry, a skip, or a looser assertion. Those hide the defect and are blocked by `apex diff`.
