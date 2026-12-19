# Debugging

Read for a bug, a failing or flaky check, a regression or a production incident. No code change before step 3 has evidence.

## Steps

1. **Build a tight feedback loop.** Find the smallest command that reproduces the user's exact symptom and record it: `apex run --expect-fail --expect-match '<failure signature>' -- <cmd>` (or `--expect-match` for a pytest/unittest failure line). The loop is ready only when it has already been run, fails on the real symptom, is deterministic, fast and agent-runnable. Minimise it until every remaining element is load-bearing. Intermittent failure: `apex flaky -n 20 --expect-flaky -- <cmd>` to measure the rate and group signatures. If you cannot reproduce it, collect what you can (CI logs, versions, environment, traces) and say so; do not fix blind. In production, stabilise first (rollback, feature flag or traffic shift) before changing code.
2. **Collect evidence.** Read the full error, stack trace, the code on that path, and `git log -p` for recent changes to it. Compare with a passing case: another input, environment or commit. `git bisect run <cmd>` finds the introducing commit. Separate facts from hypotheses.
3. **List hypotheses.** Start with the most plausible cause and the cheapest observation that would disprove it. If several explanations fit, choose the experiment that separates them. Check a second path to the same owner before accepting a local fix. Test one at a time, cheapest first: add a log line or assertion, pin one variable, run a single test. Prefix temporary logs with a unique `[DEBUG-<id>]` marker so one grep finds and removes them; keep secrets redacted.
4. **Fix the cause, not the symptom.** The smallest change that removes the cause. If the same cause can be reached by another path, cover that path too. If there is no correct test seam, say that as a finding instead of writing a change-detector test.
5. **Prove it.** The reproduction now passes. For a bug, the regression test also failed before the fix (and a forced mutation still makes it fail). For a flaky test, `apex flaky -n 20 -- <cmd>` (or more for rare flakes) shows 0 failures and the test still fails when the behaviour is broken.
6. **Check for regressions.** Run the full suite for the area and any callers you changed; warnings are findings, not noise. Update the contract evidence and lessons if the cause was surprising.

Two fixes that change the same thing in different words count as one attempt. After a second failed attempt, go back to step 3 with the new evidence before trying anything else. After 3 attempts or 5 refine rounds, stop in `BUDGET`/`STUCK` and report what you ruled out.

## Classifying a flaky or failing test

Decide which kind of failure it is before you change anything, and write the class in the contract:

| Class | Signs | Fix lives in |
|---|---|---|
| Application defect | Wrong result under some timing, data or order; reproducible with the right input | Product code, plus a regression test |
| Automation defect | Fixed sleeps, races with async UI, shared or leaked test data, order dependence, brittle locators, wrong assertion | Test code |
| Infrastructure failure | Grid or Sauce Labs session errors, browser or driver crashes, DNS or connection resets, quota limits | CI or infrastructure config; report it, don't mask it in tests |
| Environmental instability | Passes locally, fails only on a runner, time zone, locale, CPU load or clock | Make the test independent of that variable, or document the limit in lessons |

Evidence for a class: the failure signatures from `apex flaky -- <cmd>`, whether failures follow the test's order (`-p no:randomly`, or `--runInBand` against parallel runs), and whether they follow the machine. A real flake has both a valid pass and a real behaviour failure; a command that only times out, is missing or never passes is not proof of flakiness.

Never "fix" a flake with a longer sleep, a retry, a skip, a quarantine without approval or a looser assertion. Those hide the defect and are blocked by `apex diff`.

## Incident lessons

After an incident, add a blameless impact/timeline/contributing-factors note, tracked actions with owners, and one regression test, gate or runbook update. Record only verified, reusable facts in `.apex/lessons.md`.
