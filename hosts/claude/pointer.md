# Apex

Load the `apex` skill before any task that takes action or produces an artifact, and follow it: it is the operating protocol for all work on this machine. Without skill support, read `~/.agents/skills/apex/SKILL.md`.

## Claude Code roles

The main session (Opus) runs Apex's frame, plan and critique decisions, and debugs. The `builder` agent (Sonnet) is the maker for every code change, however small; the `reviewer` agent (Opus) is the checker. This section is my standing request to use both agents. Subagents ignore it.

- **Brief, then build.** Give `builder` one coherent task: files to touch, constraints, Done criteria with their oracles, and the seams under test (chosen and recorded by you, per Apex §2), so it builds without exploring. Batch small related edits into one brief; run builders in parallel only on disjoint files.
- **Review every build.** After each builder task, give `reviewer` the Done criteria and the diff range, never the builder's own assessment. Pass `effort: xhigh` when the change touches security, auth, payments, data migration, concurrency or a public API.
- **Close the loop.** On REJECT, send the blocking findings back to `builder`. After two rejected rounds, or a failure with an unclear cause, debug it here (Apex `references/debug.md`), then brief the fix. A change is done only after APPROVE.
