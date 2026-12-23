# Debugging

Read when something is broken, failing, flaky or slow. In a live incident, stabilise first (roll back, flag off, shift traffic), then diagnose. If the user asked only for the cause, stop after step 4 and report it.

## 1. Get a command that goes red

Do this before theorising. You need one command, already run, that fails on **the user's exact symptom**, gives the same verdict each time and takes seconds. Try in this order: a failing test at the interface that reaches the bug; a script or HTTP call against a running instance; a CLI run compared with known-good output; a headless browser script; a replayed captured payload; a small harness around the failing path; random inputs; old and new versions run on the same input.

Then sharpen it: narrower scope, a more specific assertion, fixed time, seed and network. A quick, obvious error with a clear stack trace needs only the failing test.

- **Intermittent:** raise the failure rate with repetition, load, ordering or narrower timing. `apex flaky -n 20 --expect-flaky -- <cmd>` measures it and groups the failures.
- **Slow:** measure a baseline with a profiler, timer or query plan. Compare measurements, not impressions.
- **Cannot reproduce:** do not fix blind. List what you tried and ask for the specific missing thing: environment access, a redacted log or trace, or permission to add temporary instrumentation.

## 2. Shrink it

Remove inputs, config and steps one at a time while it stays red. If it worked before, `git bisect run <cmd>` finds the commit. Compare with a case that passes. Read the whole error and the code on that path.

## 3. Rank causes

Write down two to five possible causes, each with a prediction: "if X, then changing Y makes it pass". Order them by likelihood and cost to check. Show the list if the user is around, but do not wait for them.

## 4. Test one at a time

Prefer a debugger or one targeted probe over logging everything. Change one variable per experiment. Tag temporary logs `[DEBUG-<id>]` so one search removes them, and keep secrets out. You have the cause when you can turn the failure on and off with it and it explains every symptom.

## 5. Fix the cause

1. Turn the minimal reproduction into a regression test at an interface where the real pattern occurs, and see it fail. If no such interface exists, report that as a design finding rather than writing a test that cannot catch the bug.
2. Make the smallest change that removes the cause. Look for the same mistake on sibling paths.
3. Check that the test passes, the original full scenario passes, and the relevant suite is green. For a flake, run `apex flaky -n 20 -- <cmd>` or more, and report "0 of N failed", not "fixed for good".
4. Remove probes. State the cause in the commit or report, and what would have prevented it if that is useful.

Rewording a failed fix is not a new attempt. After two failures go back to step 3 with the new evidence; after three, stop and report what is ruled out.

## Whose fault is a failing test?

| Class | Signs | Fix |
|---|---|---|
| Product defect | Wrong result for some timing, data or order | Product code plus a regression test |
| Test defect | Fixed sleep, shared data, order dependence, brittle locator | The test |
| Infrastructure | Runner crash, network, quota, grid session errors | CI or infrastructure; do not hide it in the test |
| Environment | Fails only for one OS, timezone, locale or load | Make the code or test independent of it |

A longer sleep, a retry, a skip or a looser assertion hides the defect. Quarantine needs the user's approval, an owner and an end date.
