# Repository configuration and lessons

Read when `apex status` reports no config, a command fails in a way that suggests the config is wrong, or you want to record a lesson.

## `.apex/config.json`

The config caches facts that are expensive to rediscover: commands, test locations, protected paths, the PR template and the ticket key pattern. It is committed so everyone, people and agents, shares one verified set.

1. `apex discover --write` reads manifests, Makefiles, CI files and framework configs, and adds what it finds. Each command it adds is marked `verified: false`, with the file it came from as `source`. Existing entries are never overwritten.
2. Check the proposal against the repository's own instructions (`AGENTS.md`, `CONTRIBUTING.md`, CI). CI is the best evidence of how tests really run.
3. `apex verify test lint …` runs each command and marks it verified with today's date when it exits 0. A command that fails because the suite is red is still the right command: note that in the report and leave it unverified until the suite is green.
4. Edit the file directly for what discovery cannot know: `protected` paths that need approval to change (CI, deployment, infrastructure, secrets), `sleep_paths` outside test folders, `base` if the default branch is unusual, and `test_one` with a `{target}` placeholder.

Never add a command you have not seen work, and never store credentials, tokens or URLs with credentials in the config.

## `.apex/lessons.md`

A short, curated file of facts that save the next person time. Add an entry only when all of these hold:

- it was verified in this task (name the evidence: a command, a log line, a commit);
- it will recur (it is not a one-off);
- it is not already in the README, `CONTRIBUTING.md` or the code's own comments (link to them instead).

Good: "`OrderApiTest` fails when run in parallel with `RefundApiTest`: both reuse account `qa-orders`; verified with `apex flaky -n 30` (E12)." Bad: "Fixed the login test today." or "The Sauce Labs grid may be slow."

Lessons are changed through the normal review process, as part of the pull request. Remove an entry when it stops being true. Never record secrets, personal data or production data.

## What `.apex/` holds

| Path | Committed | Contents |
|---|---|---|
| `config.json` | yes | the verified command cache and repository facts |
| `lessons.md` | yes | curated lessons |
| `work/` | no (ignored) | the current contract, evidence log, run logs and review brief |
