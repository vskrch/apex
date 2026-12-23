# Why Apex is shaped this way

Apex is a repository-scoped engineering system for coding agents. It combines a small orchestration skill, triggered references, a deterministic single-file checker, a read-only reviewer and an evaluation suite. This file records the design rationale and the research it builds on, restated in original words.

## Core decisions

| Decision | Why |
|---|---|
| A Done Contract of pass/fail criteria, each with a real oracle | Completion becomes checkable by a stranger instead of a claim. |
| Evidence tied to the working-tree id, refreshed by `apex run` | Agents cite stale or imagined results; tree-bound receipts make freshness checkable. |
| Deterministic enforcement in `apex diff` and `apex evidence` | Prompt rules alone do not stop weakened assertions, skipped tests, fixed sleeps, retries, test-config edits, leaked secrets, scope creep or gate weakening. |
| Risk overrides size when choosing ceremony | A small auth change needs more care than a large rename. Lightweight stays cheap; Rigorous gets proof and independent review. |
| Maker is not checker | Independent review starts from a brief with the implementer's notes stripped and the evidence log as facts; review verdicts are bound to tree, contract, base and scope. |
| Autonomy with an explicit stop set | A staff-level engineer decides reversible technical choices, records rulings, resolves ambiguities from the repository, and asks only for hard boundaries or user-only decisions. |
| Route by intent, load one playbook | One skill covers the whole engineering loop, but a task pays only for `SKILL.md` plus the playbook it needs. Existing spec systems are followed rather than duplicated. |
| Ordinary work needs no contract | Benchmarks of the earlier workflow showed several times the tokens with no measurable quality gain. Contracts, independent tests and review are now kept for changes with real risk. |
| Repository-scoped installation | No writes to `$HOME`, global tool configs or other tools; the installer refuses unsafe targets and never runs a differing destination checker. |
| Local gate plus trusted CI | `apex` checks are honest local evidence, not tamper-proof attestation; CI policy and the checker should come from a trusted base/pinned version. |

## Failure modes it targets

- "Done" without fresh evidence; stale or wrong-oracle evidence; zero-test success; a command that changed the tree while running.
- Weakened tests: deleted tests, removed or loosened assertions, new skips/only/todo, retries, fixed sleeps, tautologies, test-config discovery weakening, lint/type suppressions.
- Shortcuts that hide defects: debugging statements, leftover mutation markers, secret material, dependency/lockfile churn, escaping symlinks, binary blobs, out-of-scope edits.
- Gate weakening: editing `.apex/config.json` to remove protection, change base, add exclusions or alter commands.
- Self-review bias and forged/stale review: an independent brief, recorded verdicts bound to snapshot/contract/base/scope, and later rejections superseding approvals.
- Uncontrolled autonomy: asking for every small thing, guessing on hard product decisions, or stopping on a single failed attempt. Apex separates lookupable facts, reversible assumptions, recorded rulings and genuine blockers.
- Missing SDLC phases: Apex covers planning/specs, implementation, verification, review, security, delivery/rollback, autonomous loops and learning.

## Research and influences

Apex builds on ideas from engineering write-ups, open-source skills and standards (all restated in original words):

- Matt Pocock, [skills](https://github.com/mattpocock/skills) — grilling rounds, writing-for-agents, TDD, diagnosing bugs, code review lenses, requirements/specs, handoff and retro.
- Anthropic — [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents), [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), [Context engineering](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents), [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents), [Agent Skills best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices), [Claude Code best practices](https://code.claude.com/docs/en/best-practices), [anthropics/skills](https://github.com/anthropics/skills).
- OpenAI — [Codex best practices](https://developers.openai.com/codex/learn/best-practices), [ExecPlans](https://developers.openai.com/cookbook/articles/codex_exec_plans), [Harness engineering](https://openai.com/index/harness-engineering/), [Separating signal from noise in coding evaluations](https://openai.com/index/separating-signal-from-noise-coding-evaluations/).
- Spec-driven workflows — [OpenSpec](https://openspec.dev/docs/schemas/spec-driven), [GitHub Spec Kit](https://github.com/github/spec-kit/blob/main/docs/reference/agentic-sdd.md), [Kiro feature specs](https://kiro.dev/docs/specs/feature-specs/), [AWS AI-DLC](https://aws.amazon.com/blogs/devops/ai-driven-development-life-cycle/).
- [obra/superpowers](https://github.com/obra/superpowers) — discovery/writing-plans/brainstorming, Ruling records, fix loops, skill-writing discipline and review packaging.
- [multica-ai/andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills) — compact simplicity and traceability checks.
- [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) — skill anatomy, trigger/stay-quiet evals, rationalization tables, documentation-contract tests, validation scripts.
- [affaan-m/ECC](https://github.com/affaan-m/ECC) — structured learning/instinct evidence, whole-tree secret scanning discipline, handoff/loop design checks, context-budget discipline (catalogue/hook approach deliberately not adopted).
- Behavior and communication patterns from [ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill), [caveman](https://github.com/JuliusBrussee/caveman), [taste-skill](https://github.com/Leonxlnx/taste-skill) and [i-have-adhd](https://github.com/ayghri/i-have-adhd) — result-first reporting, stop-on-completion, precision questions, bounded lookup, self-describing failures; personas, hooks and style gimmicks deliberately not adopted.
- Security and operations — [OWASP Top 10 for LLM/Agentic applications](https://genai.owasp.org/), [OWASP Agent Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html), [MCP security best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices), [Simon Willison's lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/), [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final), [GitHub Actions security](https://docs.github.com/en/actions/reference/security/secure-use), [Google code review standard](https://google.github.io/eng-practices/review/reviewer/standard.html), [Google SRE postmortems](https://sre.google/sre-book/postmortem-culture/), [AWS rollback safety](https://builder.aws.com/content/3F04j2yRAAMBuPSPs50xwXZqg01/ensuring-rollback-safety-during-deployments).
- Research on verification/reliability — DeepSeek-V3/R1 verifiable-reward and self-verification reports, SWE-bench/SWE-agent, SWE-bench audits, UTBoost/SWE-ABS augmented/adversarial tests, mutation testing, property-based/differential testing, Aider RepoMap/Agentless localization, recursive tournament voting / Parallel-Distill-Refine test-time scaling, and Meta-Harness trace-driven optimization. Empirical benchmark runs in this repo show overhead on ceiling tasks and point to stronger external oracles (`oracle`, `mutate`), localization (`map`), and process-isolated review (`review-run`) rather than prose alone.

## Deliberate exclusions

- Host-specific hook runtimes, global memory directories, background observers, and skill catalogues. The router is one skill with internal playbooks, not a set of separately installed skills. Apex stays host-neutral and repo-scoped.
- Personas, forced brevity/compression styles, auto-start/playwright gates, seeded aesthetic rules and UI design catalogues.
- A second spec system: repositories keep their own specs/ADRs; the Done Contract and optional `## Slices`/`## Rulings` are the working artifacts.
- Claims that deterministic tests prove model uplift. Deterministic tests validate the checker; live paired evals measure the skill.
