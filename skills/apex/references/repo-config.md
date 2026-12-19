# Repository configuration and lessons

Read when `apex status` reports no config, a command fails in a way that suggests the config is wrong, or you want to record a lesson.

## `.apex/config.json`

The config caches facts that are expensive to rediscover: commands, test locations, protected paths, the PR template and the ticket key pattern. It is committed so everyone, people and agents, shares one verified set. Treat it as policy: changes that remove protection, change `base`, alter commands or add exclusions are blocked by `apex diff` as `config-weakened` unless explicitly approved.

1. `apex discover --write` reads manifests, Makefiles, CI files and framework configs, and adds what it finds. Each command it adds is marked `verified: false`, with the file it came from as `source`. Existing entries are never overwritten. Discovery covers JS/TS, Make, Python, JVM, Go, Rust, Ruby, PHP, .NET, Swift, Elixir and Bazel, plus common instruction files, PR templates, CI files and CODEOWNERS.
2. Check the proposal against the repository's own instructions (`AGENTS.md`, `CONTRIBUTING.md`, CI). Confirm coverage in each affected package, especially when discovery flags nested projects. CI is the best evidence of how tests really run. Mutating scripts such as a write-mode `format` are not proposed as `format_check`.
3. `apex verify test lint ...` runs each command and records it verified with today's date in the local `.apex/work/verified.json` cache (bound to the command recipe and target) when it exits 0 without running zero tests or changing the working tree; the command runs on the same tree its evidence stamps. A command that fails because the suite is red is still the right command: note that in the report and leave it unverified until green.
4. Edit the file directly for what discovery cannot know: `protected` paths that need approval to change (CI, CODEOWNERS, deployment, infrastructure, secrets, agent config), `sleep_paths` outside test folders, `base` if the default branch is unusual, `test_one` with a `{target}` placeholder, and `reviewers` mapping reviewer names to command strings or argv lists for `apex review-run` when `-- CMD` is omitted (for example `{"codex": ["codex", "exec", "-s", "read-only", "-"]}`).

Never add a command you have not seen work, and never store credentials, tokens or URLs with credentials in the config. In CI, take policy and the checker from a trusted base ref/pinned version, not from the PR being evaluated.

## `.apex/lessons.md`

A short, curated file of facts that save the next person time. Add an entry only when all of these hold:

- it was verified in this task (name the evidence: a command, a log line, a commit);
- it will recur (it is not a one-off);
- it is not already in the README, `CONTRIBUTING.md` or the code's own comments (link to them instead).

Good: "`OrderApiTest` fails when run in parallel with `RefundApiTest`: both reuse account `qa-orders`; verified with `apex flaky -n 30 -- <cmd>` (E12)." Bad: "Fixed the login test today." or "The Sauce Labs grid may be slow."

Lessons are changed through the normal review process, as part of the pull request, before final verification. Remove an entry when it stops being true. Never record secrets, personal data, production data or task history.

## What `.apex/` holds

| Path | Committed | Contents |
|---|---|---|
| `config.json` | yes | verified command cache and repository policy/facts |
| `lessons.md` | yes | curated lessons |
| `work/` | no (ignored) | task baseline (start.json), current contract, evidence log, run logs, review brief, verified command cache, optional notes/plan |

## `apex` commands

`status [--json]` (auto-routes + matching lessons), `discover [--write]`, `verify <name>... [--target T]`, `contract init|set`, `run [--label L] [--expect-fail] [--expect-match RE]`, `flaky [-n N] [--expect-flaky] [--json]`, `diff`, `secrets [--all] [--json]`, `evidence [--table] [--json]`, `check [--strict-quality]` (1-call final gate with quality/heal/harvest), `review-brief`, `review-record`, `review-run`, `oracle`, `map`, `mutate`, `search`, `route`, `quality`, `learn [record|match|harvest|list|prune]`, `heal`. Optional opt-in Claude hook template: `templates/apex-hook.json`.
