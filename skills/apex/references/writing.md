# Writing

Name the reader first, then match length, terms and depth to what they need.

## For people

- Answer or conclusion first, then support.
- One idea per paragraph; concrete over abstract; examples over adjectives.
- Plain words. Define a term once, then use it the same way every time.
- Cut every sentence the reader would not miss.
- **Commit messages and PRs.** Say what changed and why, the evidence it works, and the risks.
  - Lead with the smallest structural view: a call tree, a component tree, a file tree or pseudocode. Draw it as a diff when the shape already existed.
  - Then show the smallest visual that proves the change: before and after, or a command and its output.
  - Label each risk with its door and blast radius. A one-way door cannot be undone (data loss, a migration, a public API, a publish); a two-way door can be reverted. The blast radius is what breaks, and for whom.

## For agents (prompts, skills, AGENTS.md)

- Every always-loaded line costs on every turn. Keep the core tiny and disclose the rest behind pointers whose wording says when to read them: one trigger per case, with the key word first.
- Keep related rules together, and prune lines that have gone stale.
- State the target behaviour positively. A prohibition earns its place only as a guardrail, paired with what to do instead.
- Use leading words: one existing term that recruits a whole behaviour (tight loop, tracer bullet, deep module). Repeat the word, not the explanation.
- One meaning in one place; point to it rather than restating it. Leave lookups the environment answers (scripts, config, `--help`) to the environment.
- End each step on a completion criterion that is checkable and demanding.
- Delete no-ops: lines that change nothing compared with the model's default.
