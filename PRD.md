# APEX — Product Requirements Document (PRD)

<p align="center">
  <img src="docs/assets/cyber-architecture-infographic.jpg" alt="Apex 5-stage isometric autonomous engineering pipeline" width="100%">
</p>

| Field | Value |
|---|---|
| **Product** | Apex — Evidence-Gated AI SDLC Operating System |
| **Package version** | `1.0.0` (source of truth: [`.claude-plugin/plugin.json`](.claude-plugin/plugin.json)) |
| **Distribution** | Repository-scoped skill + single-file stdlib Python 3.8+ CLI + Claude Code plugin/agents + reusable GitHub Action |
| **Primary docs** | [`README.md`](README.md) · [`DESIGN.md`](DESIGN.md) · [`EVAL_REVIEW.md`](EVAL_REVIEW.md) · [`RESULTS.md`](RESULTS.md) · [`RATIONALE.md`](RATIONALE.md) |
| **Status** | Production-ready deterministic checker (21 commands, 25 rules, 3-call core loop); 9 validated bench tasks (4 non-ceiling); statistical `n≥3` `frontier-ref` benchmark pending quota authorization |

---

## 1. Executive Summary & Problem Statement

AI coding agents optimize for **producing plausible diffs**, not **proving correctness in the repository they change**. Across real teams and this repository's evaluation suite, the recurring failure modes are mechanical and predictable:

1. Claiming `"DONE"` without fresh test output after the final edit (stale evidence).
2. Silencing failures with fixed sleeps, retries, skips, loosened assertions, or suppressed linter/type checks.
3. Passing a weak/happy-path test suite while leaving edge cases, alternate callers, or mutations broken.
4. Writing `.env` keys or tokens into code, logs, or transcripts.
5. Reviewing their own patch with confirmation bias and approving bugs.
6. Burning massive tokens on trivial edits because process ceremony is not scaled to risk.

**What Apex delivers:** a zero-dependency, host-neutral, repository-scoped engineering layer combining a compact orchestration skill (`SKILL.md`), 11 triggered SDLC references, a 21-command Python CLI (`skills/apex/scripts/apex`) with the **3-call core loop** (`status` auto-routes and surfaces matching lessons; `check` auto-runs `diff` + `evidence` + diff-scoped `quality` + inline `heal` + `learn harvest` hints), 25 deterministic diff rules, two specialized subagents (`apex-oracle` and `apex-reviewer`), an opt-in hook template (`templates/apex-hook.json`), a safe installer (`install.sh` / `bootstrap.sh`), and a reusable CI composite action (`.github/actions/apex-check`).

> **Honest product boundary:** Apex is **not** a magic prompt that upgrades a mid-tier model's weights into frontier intelligence. Its value comes from **mechanical guardrails, role separation (maker ≠ oracle author ≠ reviewer), stronger external oracles (`oracle` + `mutate`), fast symbol localization (`map`), and auditable tree-bound receipts.**

---

## 2. Where This Operating Model IS Useful, Where NOT to Use It, and How It Actually Improves Your Stuff

<p align="center">
  <img src="docs/assets/cyber-eval-cartoon.jpg" alt="16x token waste on tiny chip versus sleek tactical bot verifying multi-file architecture" width="100%">
</p>

### 2.1 Actually useful (strong ROI)
- **Risk-bearing changes:** auth/RBAC, credentials, payments, PII, migrations/data deletion, concurrency, public APIs, dependencies, CI/CD workflows, and agent configs (`.claude/`, `.agents/`, `.mcp.json`, `AGENTS.md`).
- **Trap-prone & compliance/audit workflows:** anywhere you need stranger-checkable evidence (`E<n>` tree-bound receipts, PR trace tables via `apex evidence --table`, `review-run` snapshots, `apex secrets --all`).
- **Preventing agent shortcuts automatically:** teams tired of agents adding `time.sleep()`, `.skip()`, `retries:`, `# type: ignore`, deleted assertions, or leftover debug markers — CI `--policy-from-base` blocks these with zero human policing.
- **Unfamiliar or multi-module repositories:** `apex map --query` locates symbols, callers, tests, and monorepo sub-packages before burning context on blind searches.
- **Strengthening weak/hollow test suites:** `apex oracle lock` separates test authoring from implementation, and `apex mutate` surfaces exact surviving AST mutants on changed lines.
- **Weaker/local models needing structured scaffolding** (paired with explicit timeout caps and fast paths) — **not** as an unguarded replacement for frontier models.

### 2.2 Do NOT use it here (negative ROI)
- **Typos, comments, formatting-only tweaks, and pure Q&A:** use `Fast / Spike` mode (or skip Apex). Full ceremony measured **2.5×–7.6×** paired tokens (up to **16.1×** on `medium-order-pricing` for **byte-identical code**).
- **Throwaway prototypes & exploratory spikes:** when requirements change every 5 minutes and there is no merge target, contracts and mutation loops are pure drag.
- **Unverifiable taste / UX / product discovery:** aesthetic polish, layout feel, copy tone, naming debates, or choosing *what* to build cannot be measured by AST mutators or exit codes.
- **Single-file trivial puzzles solved at 100% by your model under tight latency/cost budgets:** on 4 of 5 models in this repo's ceiling benchmark, Apex gave **0% criteria uplift** while costing **2.48×–7.57× tokens**.
- **As a substitute for human merge authority or sandboxed security:** local `.apex/work/` state is editable by any agent with write access; real merge protection requires CI running pinned `apex-check --policy-from-base`.
- **On a model hitting hard algorithmic/knowledge ceilings alone:** `N` retries with the same blind spot won't invent lock-free protocols or guess unstated business intent — escalate to a frontier model or human architect.

### 2.3 How Apex actually improves your stuff (concrete deltas)
1. **Before → After on trust:** `"tests pass"` prose → **tree-SHA-bound `E<n>` receipt** proving exact command, exit code, non-zero test count, and no working-tree mutation.
2. **Before → After on tests:** agent writes happy-path test after editing code → **`apex-oracle` writes failing durable tests first**, locked with **`apex oracle lock`**, and **`apex mutate`** exposes surviving boundary mutants (`>` vs `>=`, `+` vs `-`, `drop not`).
3. **Before → After on shortcuts:** PR review catches `.skip`, `sleep()`, `# noqa`, leaked keys late → **`apex diff` / CI `apex-check`** blocks 25 concrete shortcut rules automatically before review.
4. **Before → After on review bias:** agent stamps its own `APPROVE` → **`review-brief`** strips maker `Status`/`Evidence`/`## Notes`; **`review-run`** executes an independent read-only subprocess directly and verifies tree/contract integrity + exit status.
5. **Before → After on repo hygiene:** rediscovering commands and tripping over CI rules every session → committed `.apex/config.json` and curated `.apex/lessons.md` encode repo policy once and travel with git.
6. **Before → After on code quality reality:** on `hard-job-scheduler` with Inkling 2 Mini, Apex yielded **+7 durable regression tests** (suite 2 → 9) while catching a bug in its own new test — though at the cost of hitting the 1800 s cap.

---

## 3. Target Personas & Jobs To Be Done

| Persona | Primary Job | Apex Surfaces |
|---|---|---|
| **Solo builder / vibe-coder** | Ship fast without accidentally leaking secrets, breaking old tests, or burning tokens on typos | `Fast / Spike` fast path, `bootstrap.sh --pointer`, `apex diff`, `apex secrets --all` |
| **Tech lead / Staff engineer** | Enforce consistent SDLC rigor across humans & multiple coding agents (Claude, Codex, Cursor, opencode) | `.apex/config.json`, `apex-oracle`, `apex mutate`, `apex review-run`, `.github/actions/apex-check` |
| **AI harness / eval engineer** | Measure honestly whether a skill, prompt, or model tier improves *real* repo outcomes per dollar | `bench/harness.py` (`with`/`without`/`checklist`), `bench/analyze.py` (paired-only), `evals/score.py` |
| **Security / platform owner** | Ensure PRs cannot weaken CI/policy gates, hide credentials, or bypass protected files | `config-weakened`, `protected`, `oracle-tampered`, `--policy-from-base`, pinned composite Action |

---

## 4. Product Goals & Non-Goals

### Goals
1. **Risk-proportional ceremony:** pay almost zero overhead on trivial work (`Fast / Spike`, `Lightweight`); apply deep verification (`oracle`, `mutate`, `review-run`) when risk triggers fire.
2. **Zero external runtime dependencies:** single-file stdlib Python 3.8+ + Bash 3.2+ installer; works offline on macOS, Linux, and CI runners.
3. **Host-neutral portability:** one package works with Claude Code, Codex CLI, Gemini CLI, Cursor, opencode, and Aider.
4. **Honest auditability:** every claim maps to a command, exit code, and redacted `0600` log; unverified items stay `TODO`/`BLOCKED`.
5. **Empirical falsifiability:** every harness mechanism carries a kill criterion measured against a baseline and equal-budget checklist arm.

### Non-Goals
- Running global daemons, background observers, or writing to `$HOME` outside explicit bootstrap checkout (`${XDG_DATA_HOME:-~/.local/share}/apex`).
- Replacing repository specs/ADRs, human merge approvals, or OS-level container sandboxes.
- Claiming local `evidence.jsonl` or `review-record` is cryptographic attestation.

---

## 5. Lifecycle & Mode Architecture

<p align="center">
  <img src="docs/diagram-sdlc-modes.svg" alt="Apex 4-mode risk-based SDLC lifecycle and exit states" width="100%">
</p>

```mermaid
flowchart TD
    Req["Request / Ticket"] --> Mode{"Risk & Size Gate"}
    Mode -->|"Typo / comment / spike / <=20L green"| Fast["Fast / Spike (no ceremony)"]
    Mode -->|"<=30L low risk, effective tests"| Light["Lightweight (criteria + test + diff)"]
    Mode -->|"Normal feature / bug / refactor"| Std["Standard (map -> contract -> run -> diff -> review)"]
    Mode -->|"Risk trigger / >300L / weak tests"| Rig["Rigorous (oracle lock + mutate + neg proof + review-run)"]
    Std --> Gate{"apex check"}
    Rig --> Gate
    Gate -->|"PASS + APPROVE"| Done(["DONE"])
    Gate -->|"2 rounds, no gain"| Conv(["CONVERGED"])
    Gate -->|"2 approaches + RCA failed"| Stuck(["STUCK"])
    Gate -->|"3 attempts / 5 rounds"| Bud(["BUDGET"])
    Gate -->|"Missing auth / info / decision"| Blk(["BLOCKED"])
```

---

## 6. Functional Requirements (v1.0.0)

### 6.1 CLI Surface (17 Commands — `skills/apex/scripts/apex`)

| ID | Command | Requirement | Status |
|---|---|---|---|
| FR-01 | `status [--json]` | Report root, branch, base, dirty count, checker path/version/SHA prefix, verified vs unverified commands, protected globs, lessons, contract progress, review state, next action. Exit 2 on malformed contract. | Shipped |
| FR-02 | `discover [--write]` | Detect 15 ecosystems, CI files, frameworks, PR templates, instruction files, and secret scanners without overwriting existing keys or auto-verifying commands. | Shipped |
| FR-03 | `verify <name>...` | Execute configured commands through `run`, reject quoted `{target}` breakout, reject zero tests/mutation, store recipe-bound status in `.apex/work/verified.json`. | Shipped |
| FR-04 | `contract init` | Initialize `.apex/work/contract.md` + immutable `.apex/work/start.json` baseline (redacted). Refuse overwrite without `--force`. | Shipped |
| FR-05 | `run [--expect-fail] [--expect-match RE]` | Record pre-run tree-bound receipt + `0600` redacted log; reject invalid regex, non-positive/non-finite timeout, zero-test/all-skipped output, and tree mutation. | Shipped |
| FR-06 | `flaky [-n N] [--expect-flaky]` | Repeat command, compute pass/fail rate and normalized failure signatures; `--expect-flaky` requires ≥1 valid pass + ≥1 real failure with no tree drift. | Shipped |
| FR-07 | `diff [--policy-from-base] [--only ...]` | Enforce 25 deterministic rules across staged, unstaged, and untracked non-ignored changes; `--policy-from-base` requires explicit `--base`, fails closed, ignores candidate waivers. | Shipped |
| FR-08 | `secrets [--all]` | Scan changed or full working tree for token formats, assignments, defaults, URL creds (placeholder-aware), and secret filenames; print only `path:line:rule`. | Shipped |
| FR-09 | `evidence [--table] [--json]` | Validate single uninterrupted criteria table, fresh passing oracle-matching `E<n>` runs, `Proof limits` (≥12 chars), `start.json` bounds, full diff receipt, and Rigorous review. | Shipped |
| FR-10 | `check [--diff-only] [--policy-from-base]` | Combined final gate; `--policy-from-base` accepts unscoped trusted-base scan against scoped contracts without weakening local `evidence`. | Shipped |
| FR-11 | `review-brief` | Emit `.apex/work/review-brief.md` with unique `Snapshot:` id, stripping `Status`, `Evidence`, `## Notes`, and prior verdicts. | Shipped |
| FR-12 | `review-record` | Bind verdict file to tree, contract SHA, base, scope, and snapshot; reject `self`/`implementer`/`author`; case-insensitive reviewer tracking. | Shipped |
| FR-13 | `review-run` | Regenerate brief, execute read-only reviewer command directly with non-blocking daemon stdin writer, enforce timeout/tree/contract stability and exit 0 for `APPROVE`. | Shipped |
| FR-14 | `oracle lock\|status\|clear` | Freeze SHA-256 hashes of independently authored test files in `.apex/work/oracle.json`; reject symlinks (including intermediate dirs) and `.apex/work/` targets. | Shipped |
| FR-15 | `map [--query] [--budget]` | Build ranked Python AST (plus JS/TS/Go/Rust/Java regex) symbol, reverse-caller, test-file, and monorepo sub-package map. | Shipped |
| FR-16 | `mutate [--base] [--files] [--max]` | Diff-scoped Python AST mutation testing in an isolated copy with UTF-8 byte offsets, comment-masked ops, `PYTHONDONTWRITEBYTECODE=1`, and `denom > 0` gating. | Shipped |
| FR-17 | `search [--task] [--oracle] [--oracle-files] [-n]` | Best-of-N tournament in isolated snapshot copies: candidate eligible only with passing agent, suite, frozen oracle integrity, fresh policy-from-base diff with zero BLOCKs, and clean diff-scoped mutation; writes report, redacted logs and `winner.patch`; never edits the parent tree. | Shipped (v1) |

### 6.2 Subagents, Installer & CI
- **`agents/apex-reviewer.md`:** read-only reviewer (`Read`, `Grep`, `Glob`, `Bash` read-only), Spec + Standards lenses, exact verdict format.
- **`agents/apex-oracle.md`:** fresh-context test-only author writing durable failing tests before code, locked via `apex oracle lock`.
- **`install.sh` & `bootstrap.sh`:** repo-scoped, refuses `$HOME`/`/`/non-toplevel/escaping symlinks, replaces symlinked agent files safely under `--force`, installs/uninstalls both subagents, warns on personal-skill shadow, Bash 3.2+ clean.
- **`.github/actions/apex-check/action.yml`:** reusable composite Action running pinned `diff --policy-from-base` + optional `secrets --all`.

---

## 7. Non-Functional Requirements & Trust Boundary

| Requirement | Implementation |
|---|---|
| **Zero dependencies** | Python 3.8+ stdlib only (verified by AST check across 123 files + `mypy` + `ruff`). |
| **Shell portability** | Bash 3.2+ (`install.test.sh` & `bootstrap.test.sh` tested under macOS `/bin/bash` + `shellcheck`). |
| **Secret safety** | Whole-text redaction before capping, `0600` logs/evidence/JSON, `O_NOFOLLOW`, `write_all_fd`, `mkstemp`. |
| **Git hygiene** | Isolated temporary `GIT_OBJECT_DIRECTORY` + alternate; `--no-ext-diff --no-textconv --submodule=short`; strips ambient `GIT_DIR`/`GIT_WORK_TREE`/`GIT_INDEX_FILE`. |
| **Trust boundary** | Local `.apex/work/` files are audit discipline, **not** cryptographic attestation. CI running a pinned checker with `--policy-from-base` is the merge authority. |

---

## 8. Roadmap Toward Frontier-Level Delivered Quality

| Phase | Scope | Success / Kill Criterion | Status |
|---|---|---|---|
| **Phase 0** | Fix CLI/security/installer/doc bugs, add `Fast / Spike` path, fix `analyze.py` paired metrics & `tool=skill` markers | Full checks green; zero known Critical/High bypasses left in core gates | **Complete (this release)** |
| **Phase 1** | 20-task non-ceiling real-repo benchmark (Docker isolation, multi-file Python + TS/Go, held-out traps, `n≥3`, `frontier-ref` + `checklist` arms, native thinking) | Baseline mid-tier scores 30–70%; `frontier-ref` ≥ 15 pp higher (real headroom) | Harness ready (`checklist` arm, `codex-cli` `frontier-ref` backend, non-ceiling validation gate + `medium-config-layers` candidate); live `n≥3` run pending |
| **Phase 2** | `apex map`, `apex mutate`, `apex oracle`, `agents/apex-oracle.md`, `apex review-run` | Keep each engine only if it closes ≥ 40% of mid-tier→frontier gap & beats `checklist` | **Engines shipped**; live uplift pending Phase 1 |
| **Phase 3** | Worktree-namespaced `.apex/work/<task>/`, `apex search` (Best-of-N / PDR + RTV tournament), multi-language mutators | Keep `search` only if `N=3` beats `N=1` significantly below `frontier-ref` cost | **`apex search` v1 shipped (Best-of-N, per-run namespacing)**; live N=3 vs N=1 pending Phase 1 |
| **Phase 4** | Cold-cache-safe hybrid model cascade (`≤ 2 KB` distilled brief) + Meta-Harness trace-driven evolution | Match/beat `frontier-ref` on verifiable tasks at ≤ 50% of 100%-frontier cost | Planned |

---

## 9. Release Risks & Open Mitigations

1. **False sense of uplift:** mitigate by publishing `EVAL_REVIEW.md` and `graph-completion-quality.svg` prominently with `12 REG · 3 TIE · 1 LOSS · 1 WIN*`.
2. **Stderr merged into `review-run` output:** `execute()` currently merges stderr into stdout; split into separate pipe if strict stdout-only verdict parsing is required.
3. **Single-file growth (`3,700+` lines):** consider bundling from `scripts/apex_pkg/` when adding Phase 3 `apex search`.
4. **Windows portability:** `--copy` avoids symlinks, but `O_NOFOLLOW`/`killpg`/`shlex.quote` semantics remain POSIX-first.
