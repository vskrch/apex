# Principal Engineer Review Checklists

Load this when running Phase 6 (Adversarial Review) on Standard or Deep tracks.

## Correctness (Critical — 30%)

- [ ] Does exactly what the spec says — no more, no less
- [ ] No off-by-one errors
- [ ] Null / undefined handled at every boundary
- [ ] Type-safe throughout — no `any` escapes
- [ ] No race conditions or ordering bugs
- [ ] Async: all awaits present and in correct order
- [ ] Resource cleanup on all paths (finally/using/defer)
- [ ] Contract: input validation, output shape, error shape all match spec

## Edge Cases (Critical — 25%)

- [ ] `null` / `undefined` input
- [ ] Empty input (empty string, empty array, empty object)
- [ ] Zero / negative / MAX_SAFE_INTEGER / Infinity / NaN
- [ ] Overflow / underflow
- [ ] Malformed input format
- [ ] Partial data (missing optional fields, sparse arrays)
- [ ] Concurrent access / parallel mutations
- [ ] Unicode, emoji, RTL text, extremely long strings

## Error Handling (20%)

- [ ] ALL errors caught — no unhandled rejections/exceptions
- [ ] Errors return user-friendly messages (no stack traces to clients)
- [ ] Logs include context (correlation IDs, request IDs, operation name)
- [ ] No silent failures — every catch either handles, re-throws, or logs
- [ ] Cleanup runs on error paths
- [ ] Retry logic for transient failures (with backoff and max attempts)
- [ ] Timeouts on every external call

## Security (15%)

- [ ] Input validation on ALL trust boundaries (user, API, file, env)
- [ ] No SQL injection — parameterized queries only
- [ ] No command injection — no shell interpolation of user input
- [ ] No path traversal — validate and canonicalize paths
- [ ] No XSS — output encoding for HTML context
- [ ] No secrets in logs, error messages, or API responses
- [ ] Rate limiting on public endpoints
- [ ] Authorization checks on every mutation
- [ ] CSRF protection on state-changing requests

## Performance (10%)

- [ ] No O(n²) without documented justification
- [ ] No N+1 queries — use eager loading / batching
- [ ] No memory leaks — cleanup subscriptions, intervals, listeners
- [ ] Connection pooling for databases and HTTP clients
- [ ] Appropriate indexes on queried columns
- [ ] Pagination / streaming for large datasets
- [ ] No blocking operations on the main thread

## Scope & Hygiene

- [ ] No unrelated files in the diff
- [ ] No disabled tests
- [ ] No debug artifacts (console.log, debugger, print statements)
- [ ] No generated noise or formatting-only changes
- [ ] No leftover TODOs or FIXMEs
- [ ] Comments explain WHY, not WHAT
- [ ] No commented-out code

## Design Quality

- [ ] Functions do ONE thing (SRP) — max ~20 lines
- [ ] Max 3 parameters per function (use objects for more)
- [ ] Early returns for happy path — avoid deep nesting
- [ ] No magic numbers — use named constants
- [ ] No flag arguments — use separate functions
- [ ] Booleans named as questions (`isValid`, `hasPermission`)
- [ ] Open/Closed principle respected — extend, don't modify
- [ ] Dependencies point inward — depend on abstractions, not concretions

## When to Apply Design Patterns

Don't force patterns. Apply only when the problem genuinely fits:

- **Object creation varies by context** → Factory
- **Complex object with many optional fields** → Builder
- **Need to add behavior without modifying** → Decorator or Strategy
- **Tree/hierarchy of similar objects** → Composite
- **State-dependent behavior with many transitions** → State Machine
- **Decouple event producers from consumers** → Observer / Event Bus

If you're reaching for a pattern and the code is simpler without it, skip the pattern.
