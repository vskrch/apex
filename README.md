# Apex

A repository-scoped engineering quality system for AI coding agents. It makes an agent prove its work: every required criterion gets evidence from a command that ran on the current code, and a small deterministic checker blocks the shortcuts agents take to get a green run.

- **A skill** (`SKILL.md`, about 7 KB) that orchestrates: load the repository's facts, pick a mode by risk, write a pass/fail Done Contract, verify, check, review, and stop in one of five named states.
- **`apex`**, a single-file Python 3.8+ tool with no dependencies. It records evidence, checks diffs, measures flaky tests and builds review briefs. It runs the same way for an agent, a person or CI.
- **A read-only reviewer** subagent for risky changes.
- **An evaluation suite** that compares an agent with the skill against the same agent without it.

It installs into one repository. It never touches your home directory, global settings or other tools.

## What it enforces

| Problem | How it is handled | Checked by |
|---|---|---|
| "Done" without proof | Each `must` criterion needs an `E<n>` evidence record that passed on the current working tree | `apex evidence` |
| Tests weakened to get green | Deleted tests, net-removed assertions, new skips or `.only`, retries and lint suppressions block | `apex diff` |
| Flaky tests "fixed" with sleeps | Fixed sleeps on added test lines block; flakes are measured before and after | `apex diff`, `apex flaky` |
| Credentials in code | Known key formats and literal secrets on added lines block; output is redacted | `apex diff`, `apex run` |
| Out-of-scope edits | Files outside the contract's scope, protected paths, and formatting-only churn are reported | `apex diff` |
| New tests that cannot fail | Failure-first runs (`--expect-fail`) and controlled mutations; leftover `APEX-MUTATION` markers block | `apex run`, `apex diff` |
| Self-review bias | The reviewer gets a brief built from requirements, the diff and recorded results, with the maker's notes removed | `apex review-brief`, `apex-reviewer` |
| Rediscovering commands every task | Commands are cached in `.apex/config.json` and marked verified only after they run | `apex discover`, `apex verify`, `apex status` |

## Modes

| Mode | When | Cost |
|---|---|---|
| Lightweight | small, single-area, no risk trigger, tests exist | targeted tests + `apex diff` |
| Standard | normal features, fixes, refactors, test work | contract, recorded evidence, `apex diff`, `apex evidence`, self-review |
| Rigorous | auth, secrets, payments, personal data, migrations, concurrency, public APIs, CI or production config, dependencies, cross-cutting or weakly tested code | Standard + proof that tests can fail + independent review |

## Install into a repository

Requirements: git, bash, Python 3.8 or newer.

```bash
git clone <this repository> ~/src/apex      # or download and unpack it
cd /path/to/your/repo
~/src/apex/install.sh                         # add --pointer to also add a line to AGENTS.md
```

The installer:

| Writes | For |
|---|---|
| `.agents/skills/apex/` | Codex, Gemini CLI, Cursor, opencode and other hosts that read the Agent Skills folder |
| `.claude/skills/apex` → link to the above (`--copy` for a real copy, e.g. on Windows) | Claude Code |
| `.claude/agents/apex-reviewer.md` | Claude Code's reviewer subagent |
| `.apex/config.json`, `.apex/lessons.md`, `.apex/.gitignore` | repository facts and lessons (committed); `.apex/work/` (ignored) |

Then:

1. Review `.apex/config.json`. Run `python3 .agents/skills/apex/scripts/apex verify test lint` (use the command names in your config) to mark the commands you trust as verified.
2. Add any `protected` paths that need approval to change (deployment, infrastructure).
3. Commit `.agents/`, `.claude/` and `.apex/`, so the whole team and CI share them.

Other options: `--dry-run`, `--force` (overwrite files that differ), `--uninstall` (keeps `.apex/`), and `--uninstall --purge`.

The installer never overwrites or deletes something it cannot prove it wrote: a skill folder or agent file that differs from the package is reported as "left alone".

- **Upgrade** to a newer package: preview with `install.sh --dry-run --force`, then run `install.sh --force`. Local edits to the installed skill folder and `.claude/agents/apex-reviewer.md` are replaced; `.apex/` is never touched.
- **Uninstall after an upgrade of the package** (the installed copy is older than the package you run from): `install.sh --uninstall --force`.

### Hosts

| Host | Skill | Independent reviewer |
|---|---|---|
| Claude Code | `.claude/skills/` (loaded automatically by its description) | `apex-reviewer` subagent |
| Codex CLI | `.agents/skills/` | a fresh session: `codex exec -s read-only "$(cat .apex/work/review-brief.md)"` |
| Gemini CLI, Cursor, opencode and other Agent Skills hosts | `.agents/skills/` | a fresh read-only session given `.apex/work/review-brief.md` |
| Hosts without skills (e.g. Aider) | point the tool at `SKILL.md` (`aider --read .agents/skills/apex/SKILL.md`) | as above |

## Use

In a session, just ask for the work: "Fix PROJ-123", or "The checkout test is flaky in CI". The skill's description makes the agent load it for code changes. You can also name it: "use apex".

`apex` on its own:

```bash
APEX="python3 .agents/skills/apex/scripts/apex"
$APEX status                                   # one screen of repository facts and task state
$APEX contract init --task "Reject expired tokens" --mode Standard --scope "src/auth/**,tests/auth/**"
$APEX run --expect-fail -- pytest tests/auth/test_tokens.py -k expired    # reproduce first
$APEX run --label AC1 -- pytest tests/auth/test_tokens.py -k expired      # after the fix
$APEX flaky -n 20 -- npx playwright test tests/checkout.spec.ts           # measure a flake
$APEX diff                                     # scope, weakened tests, sleeps, secrets, leftovers
$APEX evidence --table                         # trace table for the pull request
$APEX review-brief                             # input for the independent reviewer
```

Exit codes: `0` ok, `1` a check failed or found something blocking, `2` usage or environment error.

### Exceptions

Some flagged lines are legitimate. Mark them where they happen, so the reason travels with the code:

```python
time.sleep(1.0)  # apex-allow: sleep vendor sandbox rate limit is 1 req/s, documented in PAY-88
```

For scope and protected paths, add the item under the contract's `## Exceptions` with who approved it. Both routes downgrade the finding to a warning, so it stays visible in `apex diff` output and in the review brief.

### In CI

`apex` works without a contract. A pull-request job can run the rules that never need a human decision:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
- run: >
    python3 .agents/skills/apex/scripts/apex diff --no-record
    --base "origin/${{ github.base_ref }}"
    --only secret,skip-added,sleep-added,retry-added,suppress-added,debug-left,mutation-left
```

Run `deleted-test` and `assert-removed` in a separate, non-blocking step. They need a human to judge them, and the pull request review is where that happens.

## Repository learning

`.apex/lessons.md` holds verified, reusable facts: recurring failures, infrastructure limits, framework pitfalls, techniques that worked. Agents propose entries as part of the change, and they are reviewed like any other code. It never holds secrets, personal data or task history. See `references/repo-config.md`.

## Measuring whether it helps

`evals/` holds eight cases built on traps agents fall into: a flaky test, pressure to weaken an assertion, a pasted credential, a bug whose symptom is far from its cause, a regression test that must catch the bug, scope creep, contradictory acceptance criteria, and a partially specified feature. Each case runs with and without the skill, through Claude Code's `claude plugin eval`, in isolated workspaces. Hidden checks then score each kept workspace: hidden tests, mutation runs, scope analysis and a secret search through git objects. See `evals/METHOD.md` for the method and `evals/RESULTS.md` for the latest results.

## Migrating from Apex v1

Apex v2 is a rewrite focused on engineering work in one repository. No v1 text is reused.

| Apex v1 | Apex v2 |
|---|---|
| Quick / Standard / Deep | Lightweight / Standard / Rigorous |
| Frame: Goal · Done · Oracles | Done Contract (`.apex/work/contract.md`), with oracles per row |
| DONE, CONVERGED, STUCK, BUDGET | the same four, plus BLOCKED (missing access, information or decisions) |
| "evidence from this run" (prompt) | `apex run` + `apex evidence` (checked against the working tree) |
| scope check (prompt) | `apex diff` |
| critic subagent | `apex-reviewer` + `apex review-brief` |
| `Status:` report line | `State:` report line, plus criteria and checks run |

Compatibility:

- Both versions are named `apex`. In Claude Code a personal skill wins over a project skill with the same name, so a v1 install at `~/.claude/skills/apex` hides a repository's v2. The installer detects this and warns; it never changes your home directory. To use v2 in that repository, remove or repoint the personal v1 skill.
- Other hosts that read `~/.agents/skills` and `<repo>/.agents/skills` may list both; remove the global v1 link where you want v2 to apply.
- v1 covered every kind of task (research, writing, design); v2 covers engineering work. A global instruction such as "load Apex before any task" will load v2 for non-code tasks too, where only its safety and report rules apply.
- v2 reads no v1 files and changes nothing in a v1 install.
- Rollback: `install.sh --uninstall` removes what it installed, provided it is unchanged (add `--force` if the installed copy was edited or comes from another package version). `.apex/`, which holds your team's facts and lessons, stays unless you add `--purge`.

## Package layout

```
.claude-plugin/plugin.json      plugin manifest, so `claude plugin validate` and `claude plugin eval` can load this folder
skills/apex/     the skill: SKILL.md, references/, scripts/apex, templates/
agents/apex-reviewer.md           reviewer subagent
install.sh                      repository-scoped installer
evals/                          evaluation cases, scorer, method and results
tests/                          tests for apex, the installer and the eval checks
DESIGN.md                       interfaces: config, contract, evidence log, apex commands, diff rules
AUDIT.md                        what was kept, changed and removed relative to Apex, and why
```

## Licence

No licence has been chosen yet. Until the owner adds one, others have no right to reuse this code.
