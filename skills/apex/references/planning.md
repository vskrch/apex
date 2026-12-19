# Planning, specs and decisions

Read for Standard multi-step work, Rigorous work, ambiguous requests, or any change to public behaviour or architecture. Lightweight fixes skip this file.

## Staff-level framing

1. **Find the facts first.** Read the task/spec/ticket, repository rules, matching `lessons.md`, the relevant code, callers, tests, docs and `git log` for conventions. Resolve repository facts yourself with search instead of asking the user. Record what you learned and the assumptions you make.
2. **State the outcome.** One paragraph: user-visible outcome, non-goals, constraints and how a stranger would check it. If a requirement conflicts with another, quote both and treat it as an ambiguity.
3. **Design the smallest sound change.** Reuse existing patterns and seams; avoid speculative abstraction, new infrastructure and drive-by cleanup. For a risky, hard-to-reverse or cross-cutting choice, compare one real alternative and record the decision and trade-off in the existing ADR/design/spec or under the contract's `## Rulings` (reserve `## Notes` for non-decision working notes).
4. **Plan slices, not layers.** Each slice is independently verifiable and ends in runnable code. Prefer a thin end-to-end slice (tracer bullet) that retires the biggest uncertainty, then expand. Keep slice count small (typically 2–5) and list outcome, AC IDs, files or areas, and oracle per slice. For fresh-context implementers add `Interfaces: Consumes/Produces` when the boundary is non-obvious. Add a short `Review Focus`: the 2–3 input classes or edge cases the slice's own tests may not exercise. Parallelise only genuinely independent slices with disjoint write scopes.

```
## Slices
- [ ] S1: <end-to-end outcome> (AC1, AC2) — files: <...> — verify: `<command>`
  Interfaces: Consumes <...> / Produces <...> — Review Focus: <...>
- [ ] S2: <next outcome> (AC3) — blocked by S1 — verify: `<command>`
```

Before dispatching a plan to another context, have a fresh-context check answer only: which questions or gaps would change the plan? Fix those, then execute.

Keep plans in `.apex/work/contract.md` (`## Slices`) or `.apex/work/notes.md`; they are working state, not durable specs.

## Ambiguity and decisions

Classify every open point under `## Ambiguities` in the contract:

- **Repo fact:** discoverable by reading code, tests, docs, history or running a check. Resolve it yourself.
- **Assumption:** a reasonable reading where a wrong choice is cheap to reverse. State it, pick the conservative reading, proceed, and name it in the report.
- **User decision:** equal readings lead to different deliverables, or the choice is expensive/irreversible, or access/permission/product policy is missing. If two criteria cannot both hold, quote them and say plainly in the final reply that they conflict/are contradictory, then state the reading you chose. When questions are needed, work the frontier in rounds: resolve every lookupable fact first, then ask the currently decidable questions numbered, in full sentences, each with a recommended answer phrased so "yes" accepts it, the default if unanswered, and what continues meanwhile. Finish independent work first. Stop asking when the frontier is empty.

Record consequential answers to your own decisions as `Ruling: <what decided> — <why> — <cost if wrong>` under `## Rulings`; do not bury them in prose. Do not stall on small confirmations; do not silently guess product behaviour, pricing, permissions, compatibility promises or data retention. An ambiguity that leaves a required criterion genuinely unverifiable blocks `DONE` unless the user rescopes it.

If the user says "dig deeper", expand the options, evidence and trade-off analysis rather than repeating the existing plan.

## Spec-driven repositories

If the repository already maintains specs, follow its system and vocabulary rather than inventing a second one:

- **OpenSpec-style:** proposal/why/impact + capability deltas (ADDED/MODIFIED/REMOVED requirements with scenarios) + optional design + tasks; apply, verify and archive/merge living specs when done.
- **Spec Kit-style:** spec (prioritized stories, independent test, measurable success criteria) → plan → tasks → implement → converge by classifying missing/partial/contradicts/unrequested without rewriting intent to fit code.
- **Kiro/AI-DLC-style:** requirements → design → tasks; for bug fixes capture Current behaviour, Expected behaviour and Unchanged behaviour; use a walking-skeleton first slice when integration risk is high.
- **No spec system:** the Done Contract criteria and optional `## Slices` are enough. Update existing docs/README/API docs/ADRs in the same change when behaviour or a durable decision changes.

Record only durable intent and decisions; do not copy task history. Update an existing glossary/domain model when terms settle, and reserve ADRs for decisions that are hard to reverse, surprising and involve a real trade-off. When implementation exposes a gap in the spec, add remediation against the original criterion instead of silently editing it.

## Planning gate

Before editing, you should be able to answer: what outcome, which criteria/oracles, what will not change, which files/interfaces are affected, what could go wrong, which slice is first, and which question (if any) is genuinely for the user. Re-plan when new evidence contradicts the plan.
