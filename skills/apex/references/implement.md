# Implement

Read to build a feature, make a planned change or refactor. If the outcome is still unclear, use `planning.md` first; if the cause of a failure is unknown, use `debugging.md`.

## Before the first edit

1. Trace the real path: entry point → the code you will change → its callers → its tests. In an unfamiliar repo, `apex map --budget 8 --query '<term>'` ranks where to look.
2. Check whether it already exists or already works. If so, prove it and stop.
3. State the observable outcome and what must not change. Name one plausible wrong implementation and the test that would catch it.
4. Choose the **seam**: the highest public interface where the behaviour can be observed. Prefer an existing seam and as few as possible. Only raise the choice with the user when it changes a public interface.
5. If the change is awkward, make it easy first: a behaviour-preserving refactor under green tests, then the change.

## Build in vertical slices

One behaviour at a time, starting with the one that would invalidate the plan if it failed:

1. **Red.** Write one test at the seam and watch it fail for the expected reason, not an import error.
2. **Green.** Write the least code that satisfies the behaviour in general. A lookup of the test's own inputs is not an implementation.
3. **Next.** Let what you learned shape the next test. Do not write all tests up front; they end up testing an imagined design.

Tidy names and duplication once the slices are green. Run the type checker and the single test file as you go, and the relevant suite once at the end.

Test-first is the default for logic and bug fixes. For markup, configuration, wiring or generated code, run it and observe the result instead of writing a test that restates the code.

## Tests worth keeping

- They read as behaviour ("expired token is rejected") and survive a rewrite of the internals.
- Expected values come from the spec or a worked example, never from recomputing the code's own formula.
- Mock only what you do not control: network, clock, third parties. A mock must behave like the real thing, including its errors.
- Cover the boundary, empty, error and forbidden case where each can really happen.

## Refactors

Pin current behaviour through the public interface first, then change structure while those tests stay untouched and green. When one mechanical change breaks many call sites, use **expand → migrate → contract**: add the new form beside the old, move callers over in batches that each stay green, then delete the old form.

## Several tickets

Treat them as a graph. Work any ticket whose blockers are done, one per fresh context where possible, each needing only its ticket and the spec. Parallel writers need separate worktrees and files that do not overlap; follow `handoff.md`. Integrate on one branch and review the whole once.

## Finish

1. Read your own diff as a reviewer would: requirement met, callers updated, nothing extra, no debug output.
2. Normal: suite green, then `apex check --diff-only --no-record`. Fix real findings. For a justified exception add `apex-allow: <rule> <reason>` on that line and mention it.
3. For a larger change, get one fresh-context review with `code-review.md`. For Rigorous work, finish `rigorous.md`.
4. Update docs that the behaviour change made wrong. Commit only if the user or the repo's workflow asks.
