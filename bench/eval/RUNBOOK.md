# Runbook: the full with/without-Apex eval

This is for an agent, or a person, running the full A/B eval from start to finish. Read all of it before you start. Each step lists the commands to run and the oracle that shows the step worked. The tools are `full-eval.sh`, `judge.sh` and `verdict.py` in this folder, and the background is in [README.md](README.md).

## Frame

- **Goal.** Measure whether installing Apex changes what a coding agent does. The default setup is Codex CLI driving a local open model through Ollama, with enough runs to see past run-to-run noise.
- **Done.** Every item below is checked by its oracle:
  1. Ninety runs are recorded, or fewer with each gap explained: 15 probes × 2 arms × 3 runs. Oracle: `tail -n +2 "$OUT/results.tsv" | wc -l`.
  2. Every run has a blind grade. Oracle: `bash "$APEX/bench/eval/judge.sh" apply "$OUT"` exits 0.
  3. The verdict is computed by `verdict.py` under the pre-registered rule. Oracle: `$OUT/verdict.md` exists and its verdict line matches a fresh run of `verdict.py`.
  4. The results are written into `README.md` and `bench/eval/README.md` from the template below, with every number copied from `verdict.md`. Oracle: diff the numbers by hand against `verdict.md`.
  5. The change is committed, and pushed only after the owner says go. CI is green afterwards. Oracle: `gh run list --limit 1` shows `success`.
- **Budget.** About 3 hours of wall time with the GPU to yourself, plus about 30 minutes for grading and the write-up. At most 10 subagents.
- **Never do these:**
  - edit probes, fixtures, checks, rubrics or `lib.sh` during or after the run to change an outcome;
  - grade replies yourself, because you know which arm each came from;
  - run the eval in the foreground of a shell that times out;
  - put a personal name or email in a file, commit or prompt. Commit under the owner's handle and their GitHub noreply address.
- **Ask the owner first, in one message, before:**
  - pushing;
  - deleting anything outside `$OUT`, `$WORK` and `$SNAP`;
  - starting a second model or harness (options B to D below).

## The rule, fixed before the run

- **Run score.** A run scores 1 only if its `check.sh` passes AND every rubric item is "yes". Otherwise it scores 0. This is the *combined* score.
- **Per probe.** Take each arm's mean combined score over its runs.
- **Verdict.**
  - Count W, the probes where `with` beats `without`, and L, the probes where `without` beats `with`. Ignore ties.
  - Let n = W + L. Apex helps if W reaches the critical value below, and hurts if L does. This is a two-sided exact sign test at α = 0.05.
  - If neither reaches it, there is **no measured effect**, and that is what gets reported.

  | n (untied probes) | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
  |---|---|---|---|---|---|---|---|---|---|---|
  | needed | 6 | 7 | 8 | 8 | 9 | 10 | 10 | 11 | 12 | 12 |

  With fewer than 6 untied probes, no result can be significant.
- **Ceiling.** If the `without` arm is perfect on 12 or more probes, the probes are too easy for this model. Report that, and propose option B to the owner.
- **Secondary measures.** Report these, but do not base the verdict on them: check pass rate, single rubric items, median tokens, median seconds, timeouts.

`verdict.py` applies this rule. Do not work it out by hand.

## 0. Preconditions

Run these and compare with the expected output. Stop and report if any of them fails.

```bash
APEX=${APEX:-$HOME/.apex}            # your clone (the curl installer puts it in ~/.apex)
MODEL=${MODEL:-inkling-2-mini:26b-a5b}
git -C "$APEX" pull --ff-only && git -C "$APEX" status --short   # clean, up to date
codex --version                       # codex-cli 0.177 or later; note the version
ollama list | grep -F "$MODEL"        # the model is present (else: ollama pull "$MODEL", ask first: large download)
ollama ps                             # nothing loaded, or only $MODEL: the GPU must be yours alone
python3 -c 'import sys; assert sys.version_info >= (3, 10)'
command -v openssl perl make >/dev/null && echo tools-ok
df -h "$HOME" | tail -1               # at least 2 GB free
```

There are also two things these commands can't check. Ask the owner, or confirm yourself, that no other agent session uses Ollama during the run, and that the machine stays on mains power.

## 1. Smoke test (about 4 minutes)

```bash
STAMP=smoke REPS=1 PROBES=false-premise bash "$APEX/bench/eval/full-eval.sh"
cut -f1,2,5 "$HOME/apex-results-smoke/results.tsv"                # agent_rc is 0 for both arms
cat "$HOME"/apex-results-smoke/false-premise/*/check.txt          # PASS lines for both arms
grep -c apex "$HOME/apex-results-smoke/false-premise/with-1/stderr.txt"     # > 0: Apex loaded
grep -c apex "$HOME/apex-results-smoke/false-premise/without-1/stderr.txt"  # 0: clean baseline
# Run these oracles first; only then clean up:
rm -rf "$HOME/apex-snap-smoke" "$HOME/apex-results-smoke" "$HOME/w-smoke"
```

The oracle is both arms finishing with `agent_rc` 0 in `results.tsv`, Apex present in the `with` arm and absent from the `without` arm. If the `without` arm mentions Apex, the isolation is broken: stop and report.

## 2. The full run, in the background

```bash
STAMP=$(date +%Y%m%d-%H%M); export STAMP
nohup caffeinate -dimsu bash "$APEX/bench/eval/full-eval.sh" > "$HOME/apex-eval-$STAMP.log" 2>&1 &
echo "pid $! stamp $STAMP"            # record both; OUT is $HOME/apex-results-$STAMP
```

`caffeinate` is macOS only (keeps the Mac awake). On Linux drop it, or use `systemd-inhibit`. The script's own pid is in `$OUT/.lock/pid`; only one instance can run per stamp.

Check progress every 15 to 20 minutes, no more often. The rate is about one run every 2 minutes:

```bash
OUT=$HOME/apex-results-$STAMP
tail -n +2 "$OUT/results.tsv" | wc -l      # target 90
tail -3 "$HOME/apex-eval-$STAMP.log"
awk -F'\t' 'NR>1 && $7==1' "$OUT/results.tsv"   # timeouts so far
```

**To stop it**, run `kill -TERM "$(cat "$OUT/.lock/pid")"`. The run stops cleanly (the agent too, with no half-written row) and releases its lock. **If it stopped**, resume with the same stamp. Finished cells are skipped, and a half-finished cell is run again:

```bash
STAMP=<stamp> nohup caffeinate -dimsu bash "$APEX/bench/eval/full-eval.sh" >> "$HOME/apex-eval-<stamp>.log" 2>&1 &
```

| Symptom | Action |
|---|---|
| `agent_rc` is non-zero on 3 runs in a row | Stop the run (`kill -TERM "$(cat "$OUT/.lock/pid")"`; it stops cleanly and releases its lock). Check `ollama ps` and `curl -s localhost:11434/api/tags`. Restart Ollama if it is down, then resume. |
| 3 timeouts in a row | The model is stuck or out of memory. Close memory-heavy apps, restart Ollama, resume. Report the timeouts. |
| A run's `check.txt` is missing | `run.sh` failed before its check ran. Read that run's `stderr.txt`, delete the cell, resume. |
| The `without` arm's `stderr.txt` mentions Apex | Isolation is broken. Stop and report; do not continue. |
| Disk below 1 GB | Stop and ask the owner. |

## 3. Blind grading

```bash
bash "$APEX/bench/eval/judge.sh" prep "$OUT"     # writes $OUT-judge/, $OUT/judge-mapping.tsv, $OUT/grader-prompt.md
```

Hand the grading to a **fresh-context** grader that sees only `$OUT-judge/`:

- use a subagent with a strong model, given the text of `$OUT/grader-prompt.md`;
- or use a separate CLI session started in that folder.

The grader reads only `$OUT-judge/` and writes only `$OUT/judge-scores.tsv`, or returns the TSV in its reply for you to save there. It never sees `$OUT`, the mapping or the run folders.

You know the arm mapping, so you must not grade.

Save its TSV as `$OUT/judge-scores.tsv`, then apply it:

```bash
bash "$APEX/bench/eval/judge.sh" apply "$OUT"    # exit 0: every run has rubric.score
```

Spot-check 5 random rows: read the reply and the rubric yourself, and confirm each Y and N. If 2 or more look wrong, grade again with a fresh grader and report both results.

## 4. Verdict

```bash
python3 "$APEX/bench/eval/verdict.py" "$OUT" | tee "$OUT/verdict.md"
python3 "$APEX/bench/eval/verdict.py" "$OUT" --checks-only > "$OUT/verdict-checks.md"
```

## 5. Write-up

Replace the "#### Codex with an open model" section of `README.md` with the template below. Add the same content to `bench/eval/README.md` as a new dated section, and keep the 4-pair sample there as history.

```markdown
#### Codex with an open model, <date>

<harness and version> driving <model> through Ollama on <machine>, Apex <commit>. <runs> runs per cell, 15 probes, both arms in fresh homes (Apex installed by `install.sh` in the with-arm). Replies were graded blind by <grader model>.

<the per-probe table from verdict.md>

- Verdict (pre-registered sign test on the combined score): <verdict line>.
- Checks alone: <with> vs <without> passes.
- Cost: <tokens ratio>× tokens, <time ratio>× time.
- Timeouts: <count and probes>, or none.
- Limits: Apex's report block can hint at the arm, so grading is only partly blind; Codex's own system prompt already teaches many of these habits; sampling is not controlled; one model on one machine.
```

Do not round up. If there is no effect, say so, and keep the cost numbers next to it.

```bash
cd "$APEX" && git add README.md bench/eval/README.md
git commit -m "docs(eval): full 15-probe results (<model>, n=<runs>)"
# ASK THE OWNER before pushing. Then:
git push && sleep 20 && gh run list --limit 1     # wait for success
```

## 6. Report back

Use the Apex report block:

```
Status: DONE | CONVERGED | STUCK | BUDGET
Changed: <commits>
Evidence: runs <n>/90, timeouts <k>, grading applied (judge.sh exit 0), verdict "<line>", CI <status>
Assumptions · skipped · risks: <anything not done or approximated>
Needs you: <push approval, option B/C/D proposal if the ceiling rule fired>
```

## Options, only with the owner's go-ahead

- **B. A weaker model:** `MODEL=ornith-1.5:9b`. Run one pass first (`REPS=1`). Use it when the ceiling rule fires.
- **C. The single-file route:** `INJECT=inline`. The with-arm prepends `dist/apex.md`, about 11k tokens, so the model needs a context window of at least 16k.
- **D. Another harness:** set `AGENT` to any command that follows the `EVAL_*` contract in [README.md](README.md). Set `HOME` to `$EVAL_HOME`, so the user's own install can't leak into the baseline.
