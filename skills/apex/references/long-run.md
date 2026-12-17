# Long run

For work longer than one context window, or runs without a human watching.

## Durable state, in `.agent/`

- `.agent/progress.md`: the handoff. Goal, Done contract, what is finished, what is next, open assumptions. Update it at every phase boundary.
- `.agent/tasks.json`: the task list, `[{"id", "title", "done_when", "passes": false, "blocked_by": []}]`. Flip only `passes`, and only on oracle evidence; tasks keep their wording until done.
- `.agent/lessons.md`: mistakes worth not repeating (a wrong command, a flaky test, a trap in the codebase). Read it at every start.

These files hold operational facts only: no secrets, tokens or raw personal data.

## Session protocol

Start: read `progress.md`, `lessons.md`, `tasks.json` and the recent `git log`, then run a smoke check so you begin from known green. Work one task at a time: make, verify, critique, mark it passing, checkpoint (a commit when the user authorised commits, otherwise a patch or stash snapshot), update `progress.md`. End clean: build green, notes current.

## Context

Never compact mid-phase. At a phase boundary, take the first choice that fits:
- continue, if the next phase needs this reasoning word for word or the context fits under about 150k tokens (continuing costs nothing, so rule it out first);
- clear, if nothing here matters to the next phase;
- hand a self-contained task to a subagent;
- otherwise compact. Before compacting, write everything you would hate to lose into `progress.md`. Push reading-heavy work to subagents so the main thread stays small.

## Repeat loops

A fixed prompt re-run until a completion signal (a Ralph-style loop) works when the prompt points at `progress.md` and `tasks.json` and the signal is printed only once every task passes. Use the host's loop or stop-hook feature when available, always with a maximum-iteration cap.

## Unattended or scheduled runs

Run without a human only with all four: explicit authorisation for this run, the durable state above, a budget (iterations, time or money), and a kill switch: check `.agent/pause` before every action and exit when it exists. Escalate through a channel a human will see (issue or PR comment, notification, log); with no such channel, stay assisted. Apex §6 actions run unattended only under a standing approval for exactly that action. Every unattended task answers one question: what stops two runs from doing the same work (a lock, a claim, a label)?
