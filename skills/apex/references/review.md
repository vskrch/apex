# Review

Assume the artifact is wrong until evidence says otherwise. Review what exists (the diff, the running app, the document), never the maker's summary of it.

## Setup

Inputs: the Done contract, the artifact (diff range, files, URL, document) and its oracles. For code, the diff is `git diff --merge-base <base>` plus the untracked files (`git ls-files --others --exclude-standard`). Confirm `git rev-parse <base>` succeeds and the diff is not empty before you start. Read every touched file in full and the callers of anything whose behaviour changed. Run the oracles yourself; an oracle you could not run blocks approval.

- **Reproduce in the real environment.** When a claim depends on the runtime (a crash, a retry, two tabs, a GPU, a slow CI runner), test it there: kill the process, retry at once and again after the timeout, open the second tab. Unit tests with fakes only show that the fakes agree with each other.
- **Mutate to judge tests.** Run build.md's mutation check on each new test and report which mutations survive. A survivor is a missing test.

## Axis 1: Spec (does it do the job?)

- **Missing or partial:** a Done criterion not met. Quote the criterion.
- **Wrong:** looks done but fails. Hunt: logic and off-by-one; null, empty, zero, negative, huge, unicode and malformed input; error paths (caught, handled with context, cleanup runs, nothing silent); async (missing awaits, ordering, races, double submits); resources (leaks, unclosed handles, listeners); state (stale caches, partial writes, idempotency); tests (missing, hollow, tautological, mocking internals).
- **Scope creep:** behaviour nobody asked for; files outside the scope.

## Axis 2: Standards (does it fit the codebase?)

Documented repo rules come first and override the baseline. Search the repo for every file that sets code standards (AGENTS.md, CLAUDE.md, lint config); `CODING_STANDARDS.md` and `CONTRIBUTING.md` always count. Baseline smells, always judgement calls: mysterious name, duplicated code, feature envy, data clumps, primitive obsession, repeated switches, shotgun surgery, divergent change, speculative generality, message chains, middle man, refused bequest. Skip what tooling already enforces.

## Security pass

Run it when the change touches auth, user input, secrets, storage, files, network calls or third-party integrations.

- Validate every input at the trust boundary; parameterised queries; input kept out of shell strings; canonical paths; output encoded for its context (HTML, SQL, shell, URL).
- Authentication on every entry point; authorisation on every mutation and every read of private data; deny by default.
- Secrets come from the environment or a secret store and appear in no code, log, error or response.
- Safe deserialisation; a new dependency only with a reason, from a trusted source, pinned.
- Size and rate limits on public inputs; CSRF and CORS set deliberately; timeouts on outbound calls.

## Hardening pass (Deep)

Concurrency (atomicity, idempotency, locks with timeouts; detect a dead process by a resource the OS releases, such as a lock or pipe, never by a heartbeat timestamp); errors (retry only transient failures, with backoff and a cap); performance (no N+1 queries, bounded memory, pagination, a free main thread); observability (key operations logged with enough context to debug later, without secrets).

## Other artifacts

- **Prose:** cold-read it as the target reader. Every claim true, every step runnable, nothing left to guess.
- **Research:** open each source; confirm it exists, says what is claimed, and is current.
- **UI:** look at screenshots at real sizes and states (`ui.md`).
- **Data and numbers:** recompute a sample independently; check units and totals. Every percentage names its denominator, and the denominator matches what the scorer actually divides by. A derived rate uses the real step, e.g. overlapping segments advance by the stride, not the segment length. Each number traces to a measured source.

## Verdict

Verdict first: APPROVE or REJECT. Then findings under Spec and Standards. Rank each axis by severity, at most 5 per axis, with its own count and worst finding; never merge or rank across the axes. Write each finding as `file:line — defect — failure scenario — fix`, marked blocking or nit. Quote the criterion for each Spec finding, and cite the file and rule for each Standards finding. APPROVE only when nothing blocking remains and every oracle is green. Smells, and style preferences no repo rule backs, are nits. List every blocking finding; the cap applies to nits.
