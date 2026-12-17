# Build

Least new code, test-first, deep modules, strict checks.

## Scope first

Before the first edit, list every place the change must reach: callers, tests, fixtures, config, exports, docs. Check what it could break for users: data destroyed or exposed, callers that stop working. That list is the scope; features nobody asked for are not.

## The smallest complete change

Take the first rung that fully works:

1. Does it need to exist? Skip features, options and flexibility nobody asked for, and name them in one line.
2. Already in the codebase (a helper, component, pattern, or the whole feature)? Search by the domain concept, not the request's words. Use what exists the way the surrounding code does; if the feature exists, point to it and stop.
3. A standard library or platform feature, unless the project has its own? Use it.
4. An installed dependency? Use it. A few lines of code beat a new dependency.
5. One line a reader gets at a glance? One line.
6. Otherwise, the minimum code that works.

- Be lazy about the solution, never about the change: finish every caller, test and fixture it breaks.
- Keep the structure the codebase has: its layers, interfaces, naming and style.
- Bug fix: find every caller of what you touch, then fix the root cause once in the shared code.
- Remove what your change makes dead: unused imports, functions, files, config.
- Moved or merged code keeps its error handling and validation.
- Between options of equal size, take the one that is correct on edge cases.
- Always keep: validation at trust boundaries, error handling that prevents data loss, security, accessibility, and everything the user asked for.
- A known limit gets a comment: `shortcut: <limit>, <when to upgrade>`. Comments state the why, in one line.

## Test-first at seams

A **seam** is the public interface where behaviour is observed. Tests live at seams.

- Choose the seams before the first test: the public interface of what changes, on the critical paths. Record them in the frame with what each catches and misses. Prefer existing seams, as high as possible; fewer is better, ideally one.
- Work in vertical slices: one test, watch it go red, the minimum code to turn it green, repeat. Each test is a tracer bullet that responds to what the last one taught.
- A good test reads like a specification ("user can check out with a valid cart") and survives refactors.
- Mock only system boundaries: network, clock, filesystem, randomness, third-party APIs. Prefer a real test database or a local stand-in to a mock. Wrap each external call in one function so the mock is one swap. Assert on results, not on call counts.
- Take expected values from an independent source: a literal, a worked example, the spec. Take a mock's behaviour from recorded responses, docs or types.
- Anti-patterns: implementation-coupled tests (mocking internals, testing private methods, verifying through a side channel); tautological tests (recomputing the expected value the way the code does); mock drift (a mock doing what the real dependency never would); horizontal slicing (all tests first, then all code).
- **Prove a test can fail.** When a test arrives after the code it covers, break that code on purpose: reorder two steps, drop a cleanup, invert a check. The test must go red; restore the file byte for byte (`cmp` against a copy). A test that stays green under the mutation guards nothing. Rewrite it, or add the test that catches the mutation.
- **Slow tests.** A test that runs a model, a browser or real media gets an explicit timeout, with a one-line note on why it is slow.
- Refactor after green, in review, outside the red-green loop.
- Changes without new behaviour (docs, config values, renames) are proven by the build and the existing suite.

## Deep modules

A module is **deep** when a small interface hides a lot of behaviour. Prefer deep to shallow.

- **Deletion test:** delete it in your head. If complexity vanishes, it was a pass-through; if complexity reappears in N callers, it earns its keep.
- The interface is the test surface: everything a caller must know (types, invariants, ordering, error modes, config, performance). Test those at the seam. Needing to test past it means the module has the wrong shape. Keep internal seams private; never widen the interface for a test.
- One adapter is a hypothetical seam; two adapters make a real one. Add a seam only where something varies across it.
- Accept dependencies as parameters; return results instead of mutating shared state.
- **Classify each dependency before deepening:**
  - in-process: merge it and test directly;
  - a local stand-in (PGLite, an in-memory filesystem): test with it, and keep the seam internal;
  - a remote service you own: a port plus an in-memory adapter;
  - a third party: an injected port and a mock adapter.
- **Replace, don't layer.** Once tests exist at a deepened interface, delete the old tests on the shallow modules it absorbed.
- Name things in the project's domain language (`GLOSSARY.md` when present) and respect its ADRs.
- **Architecture audits.** Start where `git log` shows the most churn.

## Checks

Run the repo's linters, formatters and type checkers at their strictest; every warning is an error. Fix the cause; a suppression carries a one-line reason beside it. Hand off a clean diff: no debug output, commented-out code, unrelated edits or disabled tests.

- **Make recurring mistakes impossible.** A mechanical defect that could come back (a banned API, an import shape, a file in the wrong place) gets a check: a lint rule, a test or a hook. Keep `lessons.md` notes for judgement calls. A repo whose CI or hooks run no checks is a finding.
