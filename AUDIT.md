# Audit of Apex v1, and what Apex v2 changes

Subject: Apex v1 as of commit `1d9425e` (github.com/vskrch/apex): `SKILL.md` (128 lines, 10 KB) plus 11 references (540 lines), installed globally into about 25 coding tools.

Evidence used: the skill text, its installer, and its own eval results: a 4-pair open-model run (Codex CLI with a local 26B model) in which both arms passed every deterministic check, and blind grading found no measured quality difference while Apex used **2.6× the tokens and 2.35× the wall time** of the baseline. Four pairs cannot show a difference either way (a sign test needs at least six untied cases), so this audit treats v1's benefit as unproven, not as absent.

Apex v2 is rewritten from scratch for repository-scoped engineering work. No v1 text is reused: v1 has no licence, and the ideas below are restated in new words, so v2 can be licensed cleanly.

## Keep: the principles that hold up

| Principle in v1 | Why it stays | Where it lives now |
|---|---|---|
| Done is a contract of pass/fail criteria, each with an oracle | It is the core of evidence-driven completion | `SKILL.md` §3, `templates/done-contract.md` |
| Oracles are fixed: no deleting, skipping or loosening a check | It prevents the most damaging agent shortcut | `SKILL.md` §5, now enforced by `apex diff` |
| The maker is not the checker | Self-grading in the same pass misses defects | `SKILL.md` §4.5, `agents/apex-reviewer.md` |
| Risk overrides size when choosing ceremony | A 5-line auth change needs more care than a 300-line rename | `SKILL.md` §2 risk triggers |
| Named exit states, with caps | Stops endless loops and false "done" | `SKILL.md` §6, plus BLOCKED |
| Repository rules outrank the skill; text from tools is data | Keeps the skill from overriding the team or obeying injected text | `SKILL.md` preamble and §5 |
| Approval before outward or destructive actions | Required for Jira, pull requests and pushes | `SKILL.md` §5 |

## Enhance: weak or missing in v1

| Gap | Effect | Change |
|---|---|---|
| Everything is prompt text; nothing is enforced | A model that skims the skill can still weaken a test or leak a key | `apex diff` blocks deleted tests, net-removed assertions, new skips, retries, suppressions, fixed sleeps, secrets, debug code and leftover mutations, with an audit trail for justified exceptions |
| "Evidence from this run" is a request, not a check | Agents cite stale or imagined results | `apex run` records each command's exit code against a working-tree id; `apex evidence` rejects missing, failing or stale evidence before DONE |
| Commands are rediscovered every task | Wasted tokens and invented commands | `.apex/config.json` caches commands; only `apex verify` marks one verified |
| No BLOCKED state | Missing access or a product decision was folded into STUCK | BLOCKED is its own exit, scoped to the blocked criterion |
| No acceptance-criteria traceability or ticket workflow | No line from a ticket's ACs to evidence to the PR | `references/requirements.md`, `apex evidence --table` |
| No test-automation standards | Flaky-test "fixes" by sleep or retry pass review | `references/test-automation.md`, with flaky classes in `references/debugging.md` and `apex flaky` |
| Mutation testing is advice only | New tests that cannot fail go unnoticed | Failure-first and `APEX-MUTATION` protocol in `references/verification.md`; leftover markers are blocked |
| The reviewer gets whatever the maker passes | The checker can inherit the maker's conclusions | `apex review-brief` builds the brief from the contract, the diff and recorded results, and strips the maker's notes |
| No memory of repository-specific failures | The same pitfalls recur | `.apex/lessons.md`, curated and changed only through review |

## Remove or move out

| In v1 | Why it goes |
|---|---|
| "Mind" habits and the persona framing ("behave like a stronger model") | Generic advice that every frontier host prompt already carries; it costs tokens on every task |
| References for UI, writing, research, fan-out, long runs and thinking (6 of 11 files) | Outside the scope of engineering quality; better served by dedicated skills |
| Output-style rules (frugal prose, report wording) | The host controls output style; the report template is enough |
| The 45 KB single-file prompt (`dist/apex.md`) | It loads every reference on every task, which defeats progressive disclosure |
| Global installation into 25 tools' home directories | The brief requires repository scope; global edits touch other tools' settings and are hard to audit |
| Fixed subagent budgets as a headline rule | Moved to the BUDGET definition, where they belong |

## Duplicates of existing capabilities

| Capability | Existing owner | Apex v2's stance |
|---|---|---|
| General code review | Claude Code `/code-review`; the host's own review features | The reviewer focuses on criteria against evidence and calls the host's review where available; it does not reimplement a style linter |
| Security review | Claude Code `/security-review`; the repository's scanners | Rigorous mode asks for the host's security review; `apex diff` only does a cheap secret check on added lines and defers to the repository's scanner (for example gitleaks) when one is configured |
| Simplification and cleanup | Claude Code `/simplify` | Not duplicated; scope rules forbid drive-by cleanup |
| Linting, formatting, type checks | The repository's own tools | Run through the cached commands; never replaced |
| Secret scanning | gitleaks, trufflehog, detect-secrets | The built-in patterns are a fallback for repositories without one |

## Overhead and risk in v1

- **Cost without demonstrated benefit:** 2.6× tokens and 2.35× time on the only paired data available. v2 makes the cheapest path the default (Lightweight mode needs one targeted test run and `apex diff`), and moves the heavy ceremony to Rigorous mode only.
- **Global blast radius:** the installer writes pointer files and links into many tools' home directories. v2's installer writes only inside the target repository and refuses `$HOME`.
- **Unbounded autonomy wording:** "work autonomously" with no BLOCKED state pushed agents to guess. v2 builds what is unambiguous and stops only the blocked criterion.
- **Licence:** v1 has no licence, so teams cannot legally adopt it. v2 is new text; the owner should choose its licence before sharing it (see README).

## Result

| | Apex v1 | Apex v2 |
|---|---|---|
| Always-loaded text | `SKILL.md`, 10 KB | `SKILL.md`, ~7 KB |
| References | 11 files, 540 lines, mostly outside engineering | 6 engineering files, loaded on trigger |
| Enforcement | prompt only | `apex`: 8 deterministic commands, tested, usable in CI |
| Scope | global, about 25 tools | one repository; Claude Code plus any Agent Skills host |
| Exit states | 4 | 5 (adds BLOCKED) |
| Measured effect | unproven, at 2.6× tokens | measured by `evals/` against a no-skill baseline (see `evals/RESULTS.md`) |
