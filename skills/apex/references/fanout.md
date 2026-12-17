# Fan-out

Parallelise only what is truly independent; merge and verify with discipline.

## Choose the shape

Fake-edge test: for each pair of steps, does B need A's output? If every pair does, run a chain (a loop if iterative). If two or more steps have no real edge, fan them out. If the size is unknown, run a discovery loop. Shared resources are edges too: the same file, build directory, dev server, database, rate-limited API or browser profile serialises the work.

## Briefs

A worker starts cold. Each brief must stand alone:
- the goal and the Done criteria, each with its oracle;
- absolute paths;
- the files the worker owns, and the ones it must not touch;
- the starting state, such as files already modified, so that criteria like "only these files changed" are measured against that snapshot;
- shared resources it must not contend for;
- what is out of scope, so the worker does not gold-plate;
- pointers to the spec, ticket, notes file and commit range, not pasted copies;
- the return shape.

Give the checker the criteria and the artifact, never the maker's own assessment.

## Diamond

`START → workers in parallel → REDUCE → VERIFY → SYNTHESISE → OUTPUT`

- Each worker gets its own context, one angle or file set, and the same output contract, such as `{finding, evidence, source, confidence}`. Free-text walls cannot be merged.
- Reduce with code: dedupe, filter, sort. No model call.
- Count received against expected at every merge. A missing worker output is a failure.
- Verify with a fresh checker that sees only the structured findings and tries to disprove each one: confirmed, contested or dropped.
- Synthesise from the survivors with the strongest model; workers can run on cheap ones.

## Discovery loop

A diamond plus a loop: each round's new findings may spawn follow-up finders; dedupe every find against a master list; stop after two consecutive rounds find nothing new. Hard caps: the spawn budget (default 10), 4 rounds.

## Large result sets

Batch, summarise, then merge the summaries: 5–15 items per summariser, a fixed schema with exceptions listed explicitly.

## Writes

One owner per file. Workers that edit code get disjoint files or their own worktree. A worker in its own worktree merges the integration tip and reruns its oracles before reporting done, and the full suite runs again after the merge. Every Apex §6 action waits for approval, however many workers produced it.

## Budget

The main loop's caps apply (default 10 spawns). Run narrow first, measure, then widen.
