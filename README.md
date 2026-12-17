# Apex

One skill for every agent task: coding, debugging, review, research, writing, design, data and ops. Apex runs an autonomous **frame → make → verify → critique → refine** loop until the work passes its own Done contract, spends tokens frugally, and asks the user only before irreversible or outward actions.

It replaces a stack of overlapping skills with one small core (`SKILL.md`, ~110 lines) plus ten reference files that load only when their trigger fires.

## Layout

```
skills/apex/SKILL.md           core protocol: frame, autonomy, loop, routing, frugality, safety, report
skills/apex/references/        build · debug · review · research · think · plan · ui · writing · fanout · long-run · stacks
skills/apex/agents/openai.yaml Codex display metadata
hosts/pointer.md               block added to each tool's global instructions
hosts/claude/pointer.md        Claude Code version: the pointer plus builder/reviewer roles
hosts/claude/agents/           builder (Sonnet, maker) and reviewer (Opus, checker) subagents
install.sh                     install, solo mode, restore, uninstall
bench/measure.sh               token-footprint report
bootstrap.sh                   one-line installer: clone or update, then run install.sh
tests/install.test.sh          install.sh tests against a throwaway HOME
tests/bootstrap.test.sh        bootstrap.sh tests against a local git remote
```

## Install

One command clones Apex to `~/.apex` and runs the installer. Run it again later to update:

```sh
curl -fsSL https://raw.githubusercontent.com/vskrch/apex/main/bootstrap.sh | bash              # install or update
curl -fsSL https://raw.githubusercontent.com/vskrch/apex/main/bootstrap.sh | bash -s -- --solo  # and make Apex the only skill
```

It needs `git`, plus `jq` for `--solo` and `--restore`. Any installer flag below passes through after `bash -s --`. Set `APEX_HOME` to keep the checkout elsewhere, `APEX_REF` to install another branch or tag, and `APEX_REPO` to use a fork or an SSH URL; an existing checkout's origin must match `APEX_REPO` exactly. Install and `--solo` update the checkout first, and stop without changing anything when it holds local changes or a different repo. `--restore` and `--uninstall` skip the update and use the checkout as it is; with no checkout they stop and tell you to run `install.sh` from the one you installed from. `--dry-run` skips the update and previews with the checkout as it is; with no checkout it only prints the clone it would run.

From a clone, run the installer directly:

```sh
./install.sh            # link Apex into every agent tool found, add the pointer blocks
./install.sh --solo     # also park every other skill so Apex is the only one loaded
./install.sh --restore  # bring parked skills back
./install.sh --uninstall
./install.sh --dry-run  # combine with any of the above to preview
```

`install.sh` always links `skills/apex` into `~/.agents/skills` (the pointers and agents read it there), and also into the skills folder of each tool whose home exists: `~/.claude`, `~/.codex`, `~/.cursor`, `~/.kiro`, `~/.config/opencode` and `~/.gemini/antigravity`. It links the Claude subagents into `~/.claude/agents`. It adds a marked block (`<!-- apex:begin -->`…`<!-- apex:end -->`) to these files, built from `hosts/<host>/pointer.md` when one exists, else from `hosts/pointer.md`:

- `~/.claude/CLAUDE.md`
- `~/.codex/AGENTS.md`
- `~/.config/opencode/AGENTS.md`
- `~/.gemini/GEMINI.md`
- `~/.kiro/steering/apex.md`

Text outside the block is kept, and a symlinked file is written through its link. A file with missing, extra or out-of-order markers is skipped with a message. So is any target whose path runs through a dangling link: a pointer file, a skills or agents folder, a `.disabled` folder or `settings.json`. When `settings.json` is skipped, skills still park or restore and the sync keys stay as they were. If `~/.apex-backup` is a dangling link, the installer stops before changing anything. When two hosts' files resolve to the same file, the first host in the list above owns it, so Claude's variant wins. Every file the installer changes or replaces is copied to `~/.apex-backup/<timestamp>-<pid>/` first.

`--solo` moves every other skill into a sibling `skills.disabled/` folder. It leaves hidden entries (such as Codex's built-in `.system`) and `synced` in place. It then turns off claude.ai skill and plugin sync in `~/.claude/settings.json`, recording the previous values in `~/.apex-backup/solo-settings.json`. `--restore` moves the parked skills back, never over an entry that now exists, and puts the recorded sync values back. `--uninstall` removes Apex's links and blocks, plus any skills folder left empty (`--restore` recreates them), and says so if parked skills remain. A pointer file with no final newline gains one. Runtime plugins (RTK, model providers, proxies) are left alone: Apex expects RTK to condense command output.

Because the links point at this checkout, `git pull` updates Apex everywhere at once.

## Measure and test

```sh
bench/measure.sh          # ≈token cost of Apex vs the skills it replaces, and the per-turn listing saving
tests/install.test.sh     # every mode against a throwaway HOME; never touches the real one
tests/bootstrap.test.sh   # the one-line installer against a local git remote; no network
shellcheck -o all *.sh bench/*.sh tests/*.sh
```

## Design

- **Done contract and oracles.** Every task starts with checkable criteria and the evidence that proves each one; checks are never weakened to pass.
- **Maker is never the checker.** A fresh-context critic marks each criterion with evidence; the loop exits on DONE, CONVERGED (two rounds without material gain), STUCK (three strategies failed) or BUDGET.
- **Autonomy with gates.** Decide, record the assumption, continue; ask only for destructive, outward or credential-bound actions.
- **Frugal.** Terse output, condensed input, least new code, small main context, cheap models for reading and strong ones for judging.
- **Progressive disclosure.** The core stays small; references load on a trigger.

## Sources

Apex distils ideas from these projects and write-ups. Credit and thanks to their authors.

- Matt Pocock, [skills](https://github.com/mattpocock/skills): `tdd`, `diagnosing-bugs`, `code-review`, `codebase-design`, `domain-modeling`, `to-spec`/`to-tickets`, `wayfinder`, `writing-for-agents`.
- Dietrich Gebert, [ponytail](https://github.com/DietrichGebert/ponytail): the smallest complete change.
- Julius Brussee, [caveman](https://github.com/JuliusBrussee/caveman): terse output that keeps every fact.
- [RTK](https://github.com/rtk-ai/rtk): condensed command output.
- Addy Osmani, [agent-skills](https://github.com/addyosmani/agent-skills): security, hardening and source-driven development.
- Anthropic engineering: [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents), [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps), [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), and Managed Agents [outcomes](https://platform.claude.com/docs/managed-agents/define-outcomes) (rubric grader in a separate context).
- Geoffrey Huntley's Ralph loop and the Claude Code `ralph-wiggum` plugin: a fixed prompt re-run until a completion signal.
- Martin Fowler, *Refactoring*, ch. 3: the code-smell baseline.
- Anthropic, [skills](https://github.com/anthropics/skills) `frontend-design`: a bold, specific aesthetic direction instead of generic AI defaults.
