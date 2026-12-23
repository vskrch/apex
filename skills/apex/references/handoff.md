# Handoff, resuming, delegation and retros

Read when work crosses a context, session, agent or person, or when looking back on how it went.

## Which boundary

At the end of a phase, not in the middle of one:

- **Continue** while the same material is still needed. This is the default.
- **Compact** when the context is large but the thread goes on.
- **Start fresh** when nothing here matters to the next task, or dead ends are misleading you.
- **Hand off** when another session, tool, directory or person takes over.
- **Delegate** when a self-contained piece can be done from a short brief.

## Write a handoff

Assume the reader has the repo and nothing else. Aim for one page. Save it where the user asked, otherwise to `.apex/work/handoff.md` if that is git-ignored, or the temp directory. Give the full path.

```
# Handoff: <goal>          <date, time, branch, commit, dirty files>
Goal and why: <outcome, constraints, what the next session is for>
Done and proven: <result — command that shows it>
Not done / unverified: <…>
Next step: <the exact first action, file and command>
Decisions: <choice — reason>; open questions: <who decides>
Tried and failed: <approach — why it failed>
Pointers: <spec, ticket, PR, key files>; playbook: <implement | debugging | …>
```

Link to specs, tickets, commits and diffs instead of copying them. Dead ends and reasons are the part that cannot be recovered from the code, so never omit them. Leave out secrets and personal data. Say what is claimed but not checked.

## Resume

1. Read the handoff, then trust the repo over it: branch, commit, dirty files, the state of any PR. If an Apex contract is active, run `apex status`.
2. Rerun the one command that shows the last proven state.
3. Say in a line or two where things stand and what changed since, then do the next step. Do not repeat the ruled-out approaches unless their reason no longer holds.

## Delegate

- Delegate for a fresh view (review, independent tests), broad read-only search, or truly independent slices. Small edits are cheaper to do yourself.
- The brief: goal, paths and facts, limits, the deliverable and its format, how it will be checked, when to stop. Point to files rather than pasting them.
- Reviewers get the requirement and the diff, never your verdict. Writers get files nobody else is editing, or their own worktree.
- A report is a claim. Check the diff and rerun the deciding test on the integrated result.
- If an agent fails twice, change the brief or approach instead of resending it. Permissions do not grow through delegation.

## Retro

After a task that went badly, or on request: what cost the most time, and what in the **environment** would have prevented it? Rank up to three fixes, strongest first: an automated check or test, better tooling, a line in the repo's instructions, a lesson (`apex learn record`, which needs evidence). Prefer deleting a misleading instruction to adding another. Propose changes to instruction files; do not apply them silently.
