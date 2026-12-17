# Debug

A tight red loop first; theories second.

## 1. Build the loop

Get one command that goes red on this exact bug before reading code for a theory. In rough order: a failing test at a seam that reaches the bug; a curl or HTTP script against a dev server; a CLI run diffed against a known-good snapshot; a headless browser script asserting on DOM, console or network; a replay of a captured request or event log; a throwaway harness around the code path; a property or fuzz loop over 1000 random inputs; a `git bisect run` harness between a good and a bad state; a differential run of old against new.

Tighten it: faster (narrow the scope, cache setup), sharper (assert the user's exact symptom, not "didn't crash"), deterministic (pin time, seed randomness, isolate filesystem and network). For a flaky bug, raise the reproduction rate (loop it 100 times, parallelise, add stress) until it is debuggable.

Done when you have already run one command that is red-capable on the user's symptom, deterministic, fast and agent-runnable. If you cannot build one, report what you tried and which access or captured artifact would unblock it.

## 2. Reproduce and minimise

Confirm the loop shows the user's failure, not a neighbour. Then cut inputs, callers, config and steps one at a time, rerunning after each cut, until every remaining element is load-bearing.

## 3. Hypothesise

List 3–5 ranked, falsifiable hypotheses: "If X is the cause, changing Y makes the bug vanish." Test them in rank order and include the list in the report.

## 4. Instrument

One probe per prediction, one variable at a time. Prefer a debugger or REPL, then targeted logs at the boundaries that separate hypotheses. Tag every debug line with a unique prefix (`[DEBUG-a4f2]`) so cleanup is one search. For performance, measure a baseline first (timer, profiler, query plan), then bisect.

## 5. Fix with a regression test

Turn the minimal repro into a failing test at a seam that exercises the real bug pattern. When you force a red by mutating code or a fixture, prove the mutation landed as `build.md`'s mutation check does; watch it fail; fix the root cause; watch it pass; rerun the original loop. If no correct seam exists, record that as an architecture finding rather than writing a shallow test.

## 6. Clean up

Original loop green; regression test passing, or the missing seam recorded; every `[DEBUG-` line removed; throwaway harnesses deleted; the confirmed hypothesis stated in the commit or report. Show secrets as `<REDACTED>`. Run loops against environment variables so credentials stay out of output, and quote only the relevant lines of captured artifacts.
