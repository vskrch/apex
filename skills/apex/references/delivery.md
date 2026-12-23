# Delivery, CI and operations

Read when committing, opening/updating a pull request, changing CI, migrating data, or preparing a release. Code-ready is not release-verified.

## Commits and pull requests

- Commit only when the user or repository workflow asks. Match repository history conventions; one logical change per commit; include the ticket key where the repo does (`issue_key`). Never commit secrets, generated junk or unrelated edits; never amend/rebase shared history.
- Draft the PR description from facts, following the repo template (`pr_template`). Without one use: **What and why**, **Acceptance criteria** (a checklist, or the `apex evidence --table` output when there is a contract), **How it was tested** (commands and results, what was not run and why), **Risks and follow-ups** (only if any; rollout/rollback for risky changes). Lead with what a reviewer needs: a before/after example or screenshot when behaviour is visible, and whether the change is easy to undo.
- Do not claim tests passed unless the recorded run on the current tree shows it. Pushing, opening/updating a PR, commenting or transitioning a ticket still needs approval unless the user already authorised that exact action.

- When a step needs a person (dashboard, credential, approval), give exact numbered steps with links and how to confirm each one. Never ask for a secret in chat.

## CI and merge gates

- Use the repository's verified commands. Run `apex diff --no-record --base "origin/<base>" --policy-from-base` in CI as a stateless shortcut check; `--policy-from-base` enforces `protected`/`test_globs`/`sleep_paths` from the base commit instead of the candidate's edited config. The full contract + evidence gate runs where the ignored `.apex/work/` state exists.
- CI policy comes from the trusted base branch and a pinned/base-branch checker; a PR editing `.apex/config.json`, CI or the checker must not weaken its own gate. Pin external actions to full SHAs, use least-privilege tokens, isolate untrusted PR code from secrets/egress, and make required checks fail closed even when a job is skipped or neutral.
- A green CI build is evidence for the candidate commit only. For high assurance, rerun the submitted tree in a clean controlled environment.

## Docs, migrations and compatibility

Update README/API docs/runbooks/living specs/ADRs and changelog when behaviour or operations change. For API/data changes state compatibility, deprecation and migration path. Schema/data changes use expand → resumable backfill → switch reads/writes → contract later; test old/new compatibility and rehearse restore/rollback before destructive steps.

## Rollout and rollback

For production-impacting changes define: immutable candidate/version, owner, staging smoke evidence, feature-flag default and kill switch (both states tested, owner, removal date), rollout cohorts and observation window, health thresholds (errors, latency, business/data invariants), halt conditions, and tested rollback or roll-forward. Promote the same artifact; compare canary with stable; no traffic is not a pass. Rollback plans need an owner and should be rehearsed when risky. Report target-environment acceptance separately from local verification: `Target: VERIFIED | FAILED | NOT PERFORMED | NOT APPLICABLE` with environment and evidence.

## Observability and incidents

Add logs/metrics/traces/alerts for new failure modes where appropriate; verify post-release health. In an incident: stabilise first (rollback/flag), preserve evidence and communicate, revoke/rotate any exposed secret, then do a blameless root-cause pass (timeline, impact, contributing factors) and track actions with owners and dates. Turn each verified lesson into a regression test, gate or runbook update, and add a `.apex/lessons.md` entry if it will recur.
