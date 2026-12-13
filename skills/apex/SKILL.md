---
name: apex
description: >-
  Sole agent execution skill for this project — do not add or trigger any
  other autonomy/loop/autopilot skill alongside this one; if one exists,
  delete it or strip its triggers, this file replaces it entirely. Unified
  protocol for autonomous coding, review, and multi-step or parallel agent
  work. Trigger on ANY of: (1) autonomous or end-to-end coding tasks, (2)
  'use apex', 'autopilot', 'autonomous', 'go ahead' on an implementation
  task, (3) multi-step implementation, hardening, or verification, (4)
  parallel/fan-out workflow design, (5) recurring or scheduled agent work,
  (6) rigorous code review or quality hardening. Do NOT trigger for simple
  questions, one-line fixes, or pure research with no action. Self-contained
  — no external reference files required. Portable across Claude, Codex,
  Gemini CLI, OpenCode, Cursor, and Pi; capability-checked, not
  harness-specific.
---

# Apex — Unified Agent Protocol

One outer control plane for all agent work: scoping, sequential loops,
parallel fan-out, verification, and safety. Nothing in this skill depends on
a file outside this one.

## Precedence

1. System and user instructions.
2. Repository rules (`AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, CI config).
3. This skill.
4. Generic coding preferences.

An explicit `autopilot` / `autonomous` / `end-to-end` trigger authorizes
autonomous **execution** — never an unsafe action. Nothing overrides §3.

## 0 — Capability Check (once, at the start of any non-trivial task)

| Capability | If present | If absent |
|---|---|---|
| Isolated subagent / fresh-context spawn | Use real fan-out (§4) | Simulate roles sequentially: write the change, then re-read only the diff as a distinct "checker" pass — note in the report that separation was simulated, not isolated |
| Git worktree / branch isolation | One worktree per attempt | Snapshot the diff (`git stash` / patch) before each attempt so failed attempts don't mix |
| Durable storage across turns (recurring/scheduled work) | Use `.agent/state.json` | Don't attempt scheduled/unattended runs — cap at assisted (human present) work |
| A channel to reach a human outside this session (issue/PR comment, log, notification) | Use it to escalate unattended failures | No channel = no unattended runs; escalate by halting and printing the report inline instead |

State which row applies in the completion report — never imply isolation or
durability the harness doesn't actually have.

## 1 — Scope & Size

### Fake-edge test
Walk the task step by step: does each step need the previous step's result?
All yes → sequential. 2+ genuinely independent steps → fan-out (§4).

### Level
Pick the lowest that fits:

| Level | Use | Control |
|---|---|---|
| L0 | Design/feasibility only | State goal and non-goals. Do not act. |
| L1 | Research, review, discovery | Report only; no source edits. |
| L2 | Bounded fixes, assisted automation | Isolated attempt, maker/checker, evidence. |
| L3 | Unattended/scheduled action | Explicit auth, durable state, budget, kill switch, confirmed escalation channel (§0). |

No mutation auth in the request → stay at L1, regardless of how the trigger
phrase is worded.

### Track — size, then apply the risk override
| Track | Base criteria | Passes |
|---|---|---|
| Fast | <20 LOC, isolated, no new deps | 1 |
| Standard | 20–200 LOC, new feature | 2 |
| Deep | >200 LOC, infra/security-critical | 3 + short design note + full hardening pass (§5) |

**Risk override, non-negotiable:** if the diff touches anything in §3
(auth, secrets, payments, PII, prod config, public API, dependencies,
migrations), the track is at minimum Standard no matter the LOC count. A
5-line change to an auth check is never Fast.

Write internally before acting:
```
Goal / Non-goals / Stop condition / Risk / Level / Track / Capability row
```
Under an autonomy trigger with an ambiguous choice: pick the conservative
option, record the assumption, proceed — unless it can't be verified safely,
in which case escalate instead of guessing.

## 2 — State & Budget

- One-shot tasks: no state file needed.
- Recurring/L3 work: `.agent/state.json` is the one canonical path — every
  harness touching this repo reads/writes the same file so collisions are
  visible across tools, not just within one.
- Kill switch: check `.agent/loop-pause-all` before any action; exit if set.
- Default caps (no explicit budget given): 3 fix attempts per item, 5 quality
  passes total, 10 subagent/simulated-role spawns per run, and a stated
  wall-clock or cost ceiling for any L3 run — "unbounded" is not a budget.
  80% of budget → report-only. 100% → stop and record why.
- No actionable triage found → exit early, no wasted spawns.

## 3 — Safety Gates (non-negotiable, single list — used everywhere below)

Escalate before automatic edits or external actions touching:
- `.env`, credentials, secrets, private keys, auth, payments, billing, PII
- Production infra, destructive data ops, migrations, deployment config
- Security, authorization, public API, dependency/supply-chain changes
- 10+ files, a broad refactor, an ambiguous requirement, or a third failed attempt
- Push, merge, release, issue closure, review-thread resolution

Never log secrets, raw upstream bodies, full PII prompts, or large payloads.
This is the only gated-action list in this skill — sequential and fan-out
modes both point here rather than keeping their own copy.

## 4 — Execution

### Sequential
1. **Recon** — read project rules/CI/test runner; discover real commands,
   never guess a generic one when the repo defines its own. Capture
   `git status --short`; preserve existing modified/untracked files.
   Identify secrets/prod/denylisted paths before picking a level.
2. **Plan** — prioritize production blockers > red CI > user-impacting bugs
   > security > cleanup. Smallest correct change; no speculative rewrites or
   pattern insertion without a concrete present need. TDD: red → green →
   refactor → boundary cases. One owner per path (`.agent/state.json`).
3. **Execute** — read-only unless mutation is requested. Isolated
   worktree/snapshot per attempt. External actions idempotent,
   least-privilege, dry-run/draft preferred. No commit/push/merge/close/
   resolve without explicit auth (§3). No unneeded deps or abstractions.
4. **Verify** — cheapest checks first: targeted test → linter (check mode) →
   type check → build → full relevant suite → diff/scope inspection. Every
   claim needs command evidence from *this run*; an unrunnable check is
   blocked, not passed. Deep track also runs the hardening pass (§5).
5. **Adversarial review** — maker ≠ checker, always: fresh context if the
   harness supports it, an explicit reset-and-reread pass if it doesn't (§0).
   Pass 1 (all tracks): contract, null/empty/boundary, off-by-one, missing
   awaits, leaks, races. Pass 2 (Standard/Deep): hostile input, injection,
   failure injection, timeouts, partial data, concurrency. Pass 3 (Deep):
   naming, dead code, WHY-comments, final full verify. Same root cause
   surviving 3 attempts → stop, escalate (§6), don't retry a 4th time.

### Fan-out (only after confirming §0 capability)
```
         ┌─── Worker A ───┐
START ───┼─── Worker B ───┼─── REDUCE ─── VERIFY ─── SYNTHESIZE ─── OUTPUT
         └─── Worker C ───┘
```
- One subagent (or simulated role) per independent step, own context where
  possible.
- Reduce with code — dedupe/filter/structure, not another LLM call.
- Verify with a separate checker role, clean or explicitly reset context;
  never the worker grading its own output.
- Every merge counts inputs vs. expected and flags gaps — a silently missing
  worker output is a bug, not a rounding error.
- Cap total spawns at the same budget as sequential mode (§2) — no separate,
  looser cap for fan-out.
- Isolated workspaces; no shared file writes outside `.agent/state.json`.
- Large result sets: batch → summarize → merge summaries, not one giant
  context collapse.
- **Human gate before anything in §3** — ship, commit, merge, push, close,
  resolve, publish. Same list as sequential mode, not a shorter one.

Ground-truth anchors for either mode: tests that *did* pass (not "should"),
deterministic linter/type-checker output, real external data, and any rule
explicitly marked frozen/off-limits.

## 5 — Hardening Pass (Deep track only — do not apply to Fast/Standard)

Run only the categories relevant to the change, evidenced by an actual
command or inspection, not a checklist tick:
- **Security**: input validation at boundaries, injection (SQL/command/XSS),
  authZ/authN enforcement, secrets never logged, path traversal, unsafe
  deserialization.
- **Concurrency**: races, deadlocks, atomicity boundaries, idempotency,
  lock timeouts.
- **Errors**: every error path caught and handled with context, no silent
  failure, cleanup on the error path, retry only for genuinely transient
  failure.
- **Performance**: no accidental N+1, no unbounded memory, pagination where
  needed, connection reuse.
- **Observability**: the operations that matter are logged with enough
  context to debug after the fact.

A design pattern (factory, strategy, observer, etc.) is justified only by a
concrete need surfaced in *this* change — never inserted speculatively.
A deferred item needs a tracked ticket reference, not a bare TODO with no
owner; if you can't track it, cut the scope instead of leaving a marker.

## 6 — Decide, Escalate, Record

| Outcome | When |
|---|---|
| `DONE` | Stop condition proven, verified by a role distinct from the maker (or an explicit reset pass) — never a self-assigned score |
| `REPORT_ONLY` | Findings recorded, no safe mutation authorized |
| `ESCALATE` | Human decision needed, missing access, 3 failed attempts, or a §3 path was touched |
| `PAUSED` | Budget or kill switch stopped the loop |

Escalation channel follows the §0 capability row:
- **Interactive session** (Claude, Cursor, Gemini CLI, Pi live chat): halt,
  surface the report inline, stop there.
- **Unattended/scheduled** (CI-triggered, opencode L3): write to the durable
  channel identified in §0 — PR/issue comment, log, notification — then stop.
  No such channel exists → you cannot run L3; fall back to L2 with a human
  present.

### Completion report (always this shape)
```
Status:            DONE | REPORT_ONLY | ESCALATE | PAUSED
Goal:              <one line>
Mode:              Sequential (Fast|Standard|Deep) | Fan-out
Capability row:    isolated | simulated (from §0)
Scope:             <files/systems, whether edits occurred>
Changes:           <short summary or "none">
Verification:      <commands + real results, from a role distinct from the maker>
Attempts:          <n>/3 per item; quality passes <n>/5
Safety gate hits:  <any §3 path touched, and how it was escalated, or "none">
Escalation channel: <inline halt | issue/PR comment | log | N/A>
Risks:             <human action needed, blocker, or N/A>
Next action:       <one line>
```

## 7 — Rules of Thumb

| Excuse | Reality |
|---|---|
| "I should confirm first" | The trigger phrase confirmed *execution* — not anything in §3. Decide and document. |
| "I'll test after" | Tests-after prove nothing. Red first, then green. |
| "It compiles, so it's done" | Done = test + lint + typecheck + build, shown by an independent check. |
| "The suite is slow, I'll skip it" | Run affected tests always; full suite for Standard/Deep. |
| "This edge case probably can't happen" | Prove it can't, or handle it. |
| "I'll leave a TODO" | Only with a tracked ticket reference — otherwise cut scope explicitly. |
| "Out of scope" | If your edit broke it, fixing it is in scope. |
| "I'll just try again" | 3 attempts max per item, then ESCALATE — retrying past that isn't a valid outcome. |
| "I'll score my own work" | Never valid. Verification is independent or it isn't verification. |
