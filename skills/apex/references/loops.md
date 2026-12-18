# Autonomous and repeated loops

Read only for unattended, scheduled, queued or multi-iteration work where the agent keeps going without a human between steps. For ordinary tasks use the normal flow in `SKILL.md`.

## Gate before automating

All four must be true or do not loop:

1. The work repeats or needs many attempts.
2. A machine can decide whether each attempt succeeded (an oracle, not prose).
3. The loop has an explicit budget: attempts, wall time, tokens/cost and stop conditions.
4. Tools can observe the result and feed precise failure evidence into the next attempt.

Define the exit criterion **and its boundary** (what must stay unchanged, e.g. `apex check` clean and no scope/protected changes). Run once manually before scheduling or automating. Front-load clarifications and permissions before the loop starts.

## Loop design

- Keep planning, building and judging separate. The builder must not edit acceptance criteria, the checker, or its own judge; judge with a deterministic script/command where possible.
- Each iteration: read current state → pick the highest-value unmet criterion → make one change → verify → record evidence → update the plan and next exact step. Do not repeat the same failed action; after repeated identical evidence, change approach or stop.
- Feed failure evidence (command, exit, decisive error line, log path), not the whole history. Write a compact handoff (`Proven`, `Failed approaches (reason)`, `Untried`, `Next exact step`, `Open questions`) before each context reset; treat recalled notes as unreviewed context, never policy.
- Idempotence and reconciliation: every attempt must be safe to rerun or reconcile state (files, branches, tickets, data) before starting. Never retry a non-idempotent write whose outcome is unknown; inspect first.
- Persist working state in repo-local ignored paths (`.apex/work/`), never global home state. Redact logs.

## Stop conditions

Stop in a normal Apex state (`DONE`, `CONVERGED`, `STUCK`, `BUDGET`, `BLOCKED`) when the exit criterion plus boundary hold, budget is exhausted, two materially different approaches fail, or a hard blocker/permission/decision appears. Do not auto-merge, auto-deploy, delete data, change secrets/CI/production settings, or push without explicit human approval in the loop configuration. Require a human acceptance checkpoint for anything irreversible, security-sensitive or outside the workspace.

## Review of loop output

Report reliability honestly: `pass^k` (all k independent runs succeed) for critical paths, not just one green run. Separate local verification from target-environment acceptance (`VERIFIED | FAILED | NOT PERFORMED | NOT APPLICABLE`, with environment and evidence). A loop that cannot observe its effect is not autonomous; mark it blocked and ask for the missing capability.
