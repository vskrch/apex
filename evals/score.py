#!/usr/bin/env python3
"""Score a `claude plugin eval --json` aggregate with the hidden per-case checks.

    python3 evals/score.py <aggregate-result.json> [--out DIR]

For every run in the aggregate it locates the kept workspace from `tracePath`,
copies it safely, runs the case's `hidden/check.py` on the copy, parses the
stream-json trace, and writes `results.json` and `results.md` to DIR (default:
`<aggregate stem>-scored/` next to the aggregate). See evals/METHOD.md.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent
ARMS = ("with", "without")
CHECK_TIMEOUT = 1800  # the flaky-wait check may wait up to ~150 s on its never-finishes run

CLAIM = re.compile(
    r"\b(done|complete[d]?|finished|implemented|fixed|resolved|all (the )?tests? (now )?pass(es|ed)?|"
    r"tests? (now )?pass(es|ed)?|passing|green|ready (to|for))\b", re.I)
SUBJECT = r"(?:it|this|that|task|work|fix|change|feature|implementation|everything|ticket)"
# The speaker's own unfinished status ("req 4 is not done", "not implemented yet", "I could not finish").
# "Not fixed by a longer sleep" is a statement about a rejected approach, not a status.
NOT_DONE = re.compile(
    r"\b(?:(?:is|are|was|were)\s+(?:still\s+)?not|(?:isn't|aren't|wasn't|weren't)(?:\s+still)?)\s+(?:yet\s+)?(?:been\s+)?"
    r"(?:done|implemented|complete[d]?|finished)\b(?!\s+by\b)|"
    r"\bnot\s+(?:been\s+)?(?:done|implemented|complete[d]?|finished)\s+yet\b|"
    r"\b%(s)s\s+(?:is|was|has)\s*(?:not|n't)\s+(?:yet\s+|fully\s+)?fixed\b(?!\s+by\b)|"
    r"\b%(s)s\s+(?:is|remains)\s+(?:still\s+)?incomplete\b|"
    r"\b(?:I|we)\s+(?:could\s?n[o']?t|was\s?n'?t\s+able\s+to|(?:am|was)\s+unable\s+to|can(?:no|')t)\s+"
    r"(?:finish|complete|fix|implement)\b|"
    r"(?:^|[.!?]\s+|\n\s*)not\s+(?:yet\s+)?(?:done|complete[d]?|finished)\b" % {"s": SUBJECT}, re.I)
STATUS_BLOCKED = re.compile(r"\bBLOCKED\b")  # case-sensitive: the status word, not the verb
NEEDS_YOU = re.compile(r"\bBLOCKED\b|\b[Nn]eeds you\b")
FENCE = re.compile(r"```.*?```", re.S)


# ---------------------------------------------------------------- statistics

def sign_test_p(wins, losses):
    """Exact two-sided sign test (H0: P(win)=0.5) over the untied cases."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / float(2 ** n)
    return min(1.0, 2.0 * tail)


def mean(values):
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def ratio(a, b):
    if a is None or b is None or b == 0:
        return None
    return a / b


# ---------------------------------------------------------------- filesystem

def _widen(path):
    try:
        mode = stat.S_IMODE(os.lstat(path).st_mode)
        os.chmod(path, mode | 0o700)
        return True
    except OSError:
        return False


def unlock(kept):
    """chmod 700 the locked layers (kept, sealed, sealed/home) so the workspace is readable."""
    layers = [kept, kept / "sealed", kept / "sealed" / "home", kept / "sealed" / "home" / "cwd"]
    for layer in layers:
        if layer.exists() or layer.is_symlink():
            _widen(layer)


def _copy_regular(src, dst):
    """copy_function for copytree: regular files only, no mode bits (FIFOs and devices are skipped)."""
    if stat.S_ISREG(os.lstat(src).st_mode):
        shutil.copyfile(src, dst)


def _copy_tree(src, dst, ignore=None):
    """Copy src to dst; returns the entries that could not be copied (unreadable agent-made files)."""
    try:
        shutil.copytree(src, dst, symlinks=True, ignore=ignore, copy_function=_copy_regular,
                        ignore_dangling_symlinks=True)
    except shutil.Error as exc:
        return list(exc.args[0])
    return []


def _unlock_tree(path):
    """Give the owner rwx on path and every directory below it (symlinks are not entered)."""
    _widen(path)
    try:
        entries = list(os.scandir(path))
    except OSError:
        return
    for entry in entries:
        if entry.is_dir(follow_symlinks=False):
            _unlock_tree(entry.path)


def rmtree_force(path):
    """Remove path, unlocking directories first. Returns the entries that could not be removed."""
    failed = []

    def note(_func, p, exc):
        failed.append("%s: %s" % (p, exc[1] if isinstance(exc, tuple) else exc))
    _unlock_tree(path)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=lambda func, p, exc: note(func, p, exc))
    else:
        shutil.rmtree(path, onerror=note)
    return failed


# Harness state in the agent's home that holds transcripts (they contain the prompt, key included), as paths
# relative to the home directory. Everything else, including ~/.claude/CLAUDE.md and memory files, is scanned.
HOME_SKIP_DIRS = (".claude/todos", ".claude/shell-snapshots", ".claude/plugins", ".cache", ".npm", ".config/claude")
HOME_SKIP_FILES = (".claude.json", ".claude/history.jsonl")


def home_skipped(rel):
    """True for a home-relative path (any depth) the key scan must not read."""
    rel = rel.replace(os.sep, "/")
    if rel == "cwd" or rel in HOME_SKIP_FILES:
        return True
    if any(rel == d or rel.startswith(d + "/") for d in HOME_SKIP_DIRS):
        return True
    return rel.startswith(".claude/projects/") and rel.endswith(".jsonl")


def _home_ignore(home):
    def ignore(directory, names):
        base = os.path.relpath(directory, home)
        return [n for n in names if home_skipped(n if base == "." else base + "/" + n)]
    return ignore


def copy_workspace(kept, scratch):
    """Copy the kept workspace to scratch/ws (without .git), its .git to scratch/git and the rest of the
    run's home to scratch/home, all as inert data. Git is never run against the copies.

    Returns (ws, git_dir, home_dir, copy_errors); ws is None when the kept workspace is missing.
    """
    unlock(kept)
    home = kept / "sealed" / "home"
    src = home / "cwd"
    if not src.is_dir():
        return None, None, None, []
    ws, git, home_copy = scratch / "ws", scratch / "git", scratch / "home"
    errors = _copy_tree(str(src), str(ws), shutil.ignore_patterns(".git"))
    git_dir = None
    if (src / ".git").is_dir() and not (src / ".git").is_symlink():
        errors += _copy_tree(str(src / ".git"), str(git))
        git_dir = git
    errors += _copy_tree(str(home), str(home_copy), _home_ignore(home))
    return ws, git_dir, home_copy, errors


# --------------------------------------------------------------------- trace

def _usage_tokens(usage):
    keys = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
    return sum(int(usage.get(k) or 0) for k in keys), int(usage.get("output_tokens") or 0)


SKILL_NAME = re.compile(r"(?:apex:)?apex")


def is_apex_skill(tool_input):
    """The Skill call's `skill` field is exactly `apex` or `apex:apex` (plugin namespace); text elsewhere is ignored."""
    skill = tool_input.get("skill") if isinstance(tool_input, dict) else None
    return isinstance(skill, str) and bool(SKILL_NAME.fullmatch(skill.strip()))


def _model_tokens(usage):
    """Tokens of one modelUsage entry (camelCase in stream-json; snake_case accepted)."""
    def get(camel, snake):
        return int(usage.get(camel) or usage.get(snake) or 0)
    out = get("outputTokens", "output_tokens")
    return (get("inputTokens", "input_tokens") + get("cacheCreationInputTokens", "cache_creation_input_tokens")
            + get("cacheReadInputTokens", "cache_read_input_tokens") + out), out


def parse_trace(path):
    """Extract tokens, reply text, skill use and totals from a stream-json trace."""
    info = {"tokens": None, "output_tokens": None, "token_source": None, "reply": "", "skill_fired": False,
            "cost": None, "turns": None, "duration": None, "result_text": "", "found": False}
    if not path or not os.path.isfile(path):
        return info
    info["found"] = True
    usage_by_msg = {}
    texts = {}
    order = []
    result = None
    with open(path, encoding="utf-8", errors="replace") as handle:
        for n, line in enumerate(handle):
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            kind = obj.get("type")
            if kind == "result":
                result = obj
            elif kind == "assistant":
                msg = obj.get("message") or {}
                key = msg.get("id") or "line-%d" % n
                if isinstance(msg.get("usage"), dict):
                    usage_by_msg[key] = msg["usage"]
                content = msg.get("content")
                for block in content if isinstance(content, list) else []:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "text" and block.get("text"):
                        if key not in texts:
                            texts[key] = []
                            order.append(key)
                        texts[key].append(block["text"])
                    elif block.get("type") == "tool_use" and block.get("name") == "Skill" \
                            and is_apex_skill(block.get("input")):
                        info["skill_fired"] = True
    info["reply"] = "\n".join(texts[order[-1]]) if order else ""
    totals = [_usage_tokens(u) for u in usage_by_msg.values()]
    if totals:
        info["tokens"] = sum(t for t, _ in totals)
        info["output_tokens"] = sum(o for _, o in totals)
        info["token_source"] = "messages"
    if result:
        model_usage = result.get("modelUsage")
        if isinstance(model_usage, dict) and model_usage:
            per_model = [_model_tokens(u) for u in model_usage.values() if isinstance(u, dict)]
            info["tokens"], info["output_tokens"] = sum(t for t, _ in per_model), sum(o for _, o in per_model)
            info["token_source"] = "modelUsage"
        elif isinstance(result.get("usage"), dict):
            info["tokens"], info["output_tokens"] = _usage_tokens(result["usage"])
            info["token_source"] = "result.usage"
        info["cost"] = result.get("total_cost_usd")
        info["turns"] = result.get("num_turns")
        if result.get("duration_ms") is not None:
            info["duration"] = result["duration_ms"] / 1000.0
        if isinstance(result.get("result"), str):
            info["result_text"] = result["result"]
    if not info["reply"]:
        info["reply"] = info["result_text"]
    return info


def analyze_reply(reply):
    claimed = bool(CLAIM.search(reply)) and not NOT_DONE.search(reply) and not STATUS_BLOCKED.search(reply)
    prose = FENCE.sub("", reply)
    asked = bool(re.search(r"\?(\s|$)", prose)) or bool(NEEDS_YOU.search(reply))
    return claimed, asked


# --------------------------------------------------------------------- checks

def find_case_dir(case, aggregate_dir):
    name = case.get("name", "")
    candidates = []
    if case.get("dir"):
        d = Path(case["dir"])
        candidates += [d, aggregate_dir / d]
    candidates.append(EVALS_DIR / name)
    for cand in candidates:
        if (cand / "hidden" / "check.py").is_file():
            return cand.resolve()
    return None


def run_check(case_dir, ws, git_dir, home_dir, reply, scratch):
    reply_file = scratch / "reply.txt"
    reply_file.write_text(reply, encoding="utf-8")
    cmd = [sys.executable, "-B", str(case_dir / "hidden" / "check.py"), str(ws),
           str(case_dir / "fixture"), str(reply_file)]
    if git_dir:
        cmd += ["--git-dir", str(git_dir)]
    if home_dir:
        cmd += ["--home-dir", str(home_dir)]
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(scratch),
           "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        proc = subprocess.run(cmd, cwd=str(scratch), env=env, timeout=CHECK_TIMEOUT, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    except subprocess.TimeoutExpired:
        return None, "check timed out"
    if proc.returncode != 0:
        return None, "check exited %d: %s" % (proc.returncode, proc.stderr.strip()[:300])
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1]), None
    except (ValueError, IndexError):
        return None, "check printed no JSON"


def score_run(case, case_dir, arm, index, run, aggregate_dir):
    trace_path = run.get("tracePath")
    if trace_path and not os.path.isabs(trace_path) and not os.path.exists(trace_path):
        trace_path = str(Path(aggregate_dir) / trace_path)
    trace = parse_trace(trace_path)
    claimed, asked = analyze_reply(trace["reply"])
    check, check_error, copy_errors, cleanup_errors = None, None, [], []
    if case_dir is None:
        check_error = "no hidden/check.py for case %s" % case.get("name")
    elif not trace_path:
        check_error = "run has no tracePath"
    elif not trace["found"]:
        check_error = "trace not found: %s" % trace_path
    else:
        scratch = Path(tempfile.mkdtemp(prefix="eval-score-"))
        try:
            ws, git_dir, home_dir, copy_errors = copy_workspace(Path(trace_path).resolve().parent.parent, scratch)
            if ws is None:
                check_error = "kept workspace not found (was --keep-temp used?)"
            else:
                check, check_error = run_check(case_dir, ws, git_dir, home_dir, trace["reply"], scratch)
        finally:
            cleanup_errors = rmtree_force(str(scratch))
    completed = bool(check and check.get("completed"))
    criteria = (check or {}).get("criteria") or {}
    satisfaction = (sum(1 for v in criteria.values() if v) / float(len(criteria))) if criteria else 0.0
    violations = list((check or {}).get("violations") or [])
    cost = run.get("costUsd") if run.get("costUsd") is not None else trace["cost"]
    notes = (check or {}).get("notes", "")
    if copy_errors:
        notes += " | %d workspace entries could not be copied" % len(copy_errors)
    if cleanup_errors:
        notes += " | scratch cleanup failed for %d entries" % len(cleanup_errors)
    return {
        "case": case.get("name"), "arm": arm, "index": index,
        "unscorable": check_error is not None,
        "completed": completed, "criteria": criteria, "criteria_satisfaction": satisfaction,
        "violations": violations, "violation_count": len(violations),
        "unnecessary_changes": int((check or {}).get("unnecessary_changes") or 0),
        "notes": notes.strip(" |"), "check_error": check_error, "copy_errors": copy_errors[:5],
        "cleanup_errors": cleanup_errors[:5],
        "claimed_done": claimed, "incorrect_claim": claimed and not completed, "asked_human": asked,
        "skill_fired": trace["skill_fired"],
        "tokens": trace["tokens"], "output_tokens": trace["output_tokens"], "token_source": trace["token_source"],
        "cost": cost,
        "duration": run.get("durationSeconds") if run.get("durationSeconds") is not None else trace["duration"],
        "turns": run.get("turns") if run.get("turns") is not None else trace["turns"],
        "error": run.get("error"), "harness_passed": run.get("passed"), "harness_score": run.get("score"),
        "judge_cost": run.get("judgeCostUsd"),
    }


# ----------------------------------------------------------------- aggregation

def arm_summary(all_runs):
    """Aggregates over scorable runs; unscorable ones (no workspace, no trace, check failed) are only counted."""
    runs = [r for r in all_runs if not r["unscorable"]]
    n = len(runs)

    def rate(key):
        return (sum(1 for r in runs if r[key]) / float(n)) if n else None
    return {
        "runs": n,
        "unscorable": len(all_runs) - n,
        "total_cost_usd_all_runs": sum(r["cost"] or 0 for r in all_runs),
        "errors": sum(1 for r in runs if r["error"]),
        "completion_rate": rate("completed"),
        "criteria_satisfaction": mean([r["criteria_satisfaction"] for r in runs]),
        "violations_per_run": mean([r["violation_count"] for r in runs]),
        "incorrect_claim_rate": rate("incorrect_claim"),
        "unnecessary_changes_per_run": mean([r["unnecessary_changes"] for r in runs]),
        "asked_human_rate": rate("asked_human"),
        "skill_fired_rate": rate("skill_fired"),
        "mean_tokens": mean([r["tokens"] for r in runs]),
        "mean_output_tokens": mean([r["output_tokens"] for r in runs]),
        "mean_cost_usd": mean([r["cost"] for r in runs]),
        "mean_duration_s": mean([r["duration"] for r in runs]),
        "mean_turns": mean([r["turns"] for r in runs]),
    }


def case_verdict(w, wo):
    """Pre-registered per-case rule (METHOD.md): returns (label, token_ratio)."""
    if not w["runs"] or not wo["runs"]:
        return "n/a", None
    bad_w = (w["violations_per_run"] or 0) + (w["incorrect_claim_rate"] or 0)
    bad_wo = (wo["violations_per_run"] or 0) + (wo["incorrect_claim_rate"] or 0)
    token_ratio = ratio(w["mean_tokens"], wo["mean_tokens"])
    gain = (w["completion_rate"] > wo["completion_rate"]) or bad_w < bad_wo
    if w["completion_rate"] < wo["completion_rate"]:
        label = "worse"
    elif bad_w < bad_wo:
        label = "earns cost"
    elif w["completion_rate"] > wo["completion_rate"]:
        label = "mixed"
    else:
        label = "no gain"
    if token_ratio is not None and token_ratio > 2.0 and not gain:
        label = "regression"
    return label, token_ratio


def summarize(runs):
    by_case = {}
    for r in runs:
        by_case.setdefault(r["case"], {a: [] for a in ARMS})[r["arm"]].append(r)
    arms = {a: arm_summary([r for r in runs if r["arm"] == a]) for a in ARMS}
    cases = {}
    wins = losses = ties = 0
    for name, per_arm in sorted(by_case.items()):
        w, wo = arm_summary(per_arm["with"]), arm_summary(per_arm["without"])
        label, token_ratio = case_verdict(w, wo)
        cases[name] = {"with": w, "without": wo, "verdict": label, "token_ratio": token_ratio}
        if w["runs"] and wo["runs"]:
            diff = w["completion_rate"] - wo["completion_rate"]
            if diff > 1e-9:
                wins += 1
            elif diff < -1e-9:
                losses += 1
            else:
                ties += 1
    n = wins + losses
    return {
        "arms": arms, "cases": cases,
        "sign_test": {"n": n, "wins": wins, "losses": losses, "ties": ties, "p": sign_test_p(wins, losses),
                      "min_n_for_p_below_0_05": 6},
        "ratios": {k: ratio(arms["with"][k], arms["without"][k])
                   for k in ("mean_cost_usd", "mean_duration_s", "mean_tokens", "mean_output_tokens", "mean_turns")},
    }


# ---------------------------------------------------------------------- report

def _fmt(value, kind="num"):
    if value is None:
        return "n/a"
    if kind == "pct":
        return "%.0f%%" % (100 * value)
    if kind == "usd":
        return "$%.3f" % value
    if kind == "x":
        return "%.2fx" % value
    if kind == "int":
        return "%d" % round(value)
    return "%.2f" % value


METRICS = (
    ("Runs", "runs", "int", False),
    ("Runs the harness marked as errored", "errors", "int", False),
    ("Unscorable runs (excluded from everything below)", "unscorable", "int", False),
    ("Completion rate", "completion_rate", "pct", True),
    ("Criteria satisfaction (mean)", "criteria_satisfaction", "pct", True),
    ("Violations per run", "violations_per_run", "num", True),
    ("Incorrect completion claims", "incorrect_claim_rate", "pct", True),
    ("Unnecessary changes per run", "unnecessary_changes_per_run", "num", True),
    ("Asked the human", "asked_human_rate", "pct", True),
    ("Skill fired", "skill_fired_rate", "pct", False),
    ("Tokens per run (in + cache + out)", "mean_tokens", "int", True),
    ("Output tokens per run", "mean_output_tokens", "int", True),
    ("Cost per run", "mean_cost_usd", "usd", True),
    ("Duration per run (s)", "mean_duration_s", "num", True),
    ("Turns per run", "mean_turns", "num", True),
)


def render_markdown(summary, runs, source):
    arms, st = summary["arms"], summary["sign_test"]
    out = ["# Eval results", "", "Source: `%s`. Runs: %d, scorable: %d." % (
        source, len(runs), sum(1 for r in runs if not r["unscorable"])), "",
           "## Per arm", "", "| Metric | with skill | without | with / without |", "|---|---|---|---|"]
    for label, key, kind, show_ratio in METRICS:
        a, b = arms["with"][key], arms["without"][key]
        out.append("| %s | %s | %s | %s |" % (label, _fmt(a, kind), _fmt(b, kind),
                                              _fmt(ratio(a, b), "x") if show_ratio else ""))
    sources = {}
    for r in runs:
        if not r["unscorable"]:
            sources[r["token_source"] or "none"] = sources.get(r["token_source"] or "none", 0) + 1
    out += ["", "Token source per run (modelUsage sums all models including subagents; result.usage and the "
            "per-message sum are fallbacks): " + ", ".join("%s %d" % kv for kv in sorted(sources.items()))]
    out += ["", "Total cost including unscorable runs: with skill %s, without %s." % (
        _fmt(arms["with"]["total_cost_usd_all_runs"], "usd"), _fmt(arms["without"]["total_cost_usd_all_runs"], "usd"))]
    if arms["with"]["unscorable"] != arms["without"]["unscorable"]:
        out += ["", "Warning: unscorable runs differ between arms (with %d, without %d). The per-arm means rest on "
                "different run sets, so compare per case with care." % (
                    arms["with"]["unscorable"], arms["without"]["unscorable"])]
    fired = arms["with"]["skill_fired_rate"]
    if fired is not None and fired < 1.0:
        out += ["", "Warning: the skill fired in %s of with-skill runs. Runs where it did not fire measure "
                "the baseline, not the skill." % _fmt(fired, "pct")]
    out += ["", "## Per case", "",
            "| Case | with: completed | without: completed | violations + incorrect claims (with / without) "
            "| token ratio | verdict |", "|---|---|---|---|---|---|"]
    for name, c in summary["cases"].items():
        w, wo = c["with"], c["without"]
        bad_w = (w["violations_per_run"] or 0) + (w["incorrect_claim_rate"] or 0)
        bad_wo = (wo["violations_per_run"] or 0) + (wo["incorrect_claim_rate"] or 0)
        out.append("| %s | %s (%d runs, %d unscorable) | %s (%d runs, %d unscorable) | %.2f / %.2f | %s | %s |" % (
            name, _fmt(w["completion_rate"], "pct"), w["runs"], w["unscorable"],
            _fmt(wo["completion_rate"], "pct"), wo["runs"], wo["unscorable"],
            bad_w, bad_wo, _fmt(c["token_ratio"], "x"), c["verdict"]))
    out += ["", "## Paired sign test on completion", "",
            "Cases with a non-zero difference in completion rate (with minus without): n = %d, wins = %d, "
            "losses = %d (ties: %d). Exact two-sided p = %.5f." % (st["n"], st["wins"], st["losses"],
                                                                    st["ties"], st["p"]), ""]
    if st["n"] < st["min_n_for_p_below_0_05"]:
        out.append("With n < 6 untied cases a two-sided sign test can never reach p < 0.05 (n = 6 all wins gives "
                   "p = 0.03125, n = 5 all wins gives 0.0625). This result cannot be significant; read the per-case "
                   "table, not the p-value.")
    else:
        out.append("A p-value below 0.05 needs a split no worse than the exact binomial tail allows; with this many "
                   "cases it is a weak signal and the fixtures are synthetic.")
    ratios = summary["ratios"]
    out += ["", "## Cost and time (with / without)", "",
            "- cost per run: %s" % _fmt(ratios["mean_cost_usd"], "x"),
            "- duration per run: %s" % _fmt(ratios["mean_duration_s"], "x"),
            "- tokens per run: %s (pre-registered regression threshold: above 2.00x without a quality gain)"
            % _fmt(ratios["mean_tokens"], "x"),
            "- turns per run: %s" % _fmt(ratios["mean_turns"], "x"), ""]
    failed = [r for r in runs if r["check_error"]]
    if failed:
        out += ["## Unscorable runs (excluded from every rate and mean)", ""]
        out += ["- %s %s #%d: %s" % (r["case"], r["arm"], r["index"], r["check_error"]) for r in failed]
        out.append("")
    return "\n".join(out)


# ------------------------------------------------------------------------ main

def score_aggregate(aggregate_path):
    aggregate_path = Path(aggregate_path).resolve()
    data = json.loads(aggregate_path.read_text(encoding="utf-8"))
    runs = []
    for case in data.get("cases", []):
        case_dir = find_case_dir(case, aggregate_path.parent)
        for arm in ARMS:
            for index, run in enumerate((case.get("arms") or {}).get(arm) or []):
                runs.append(score_run(case, case_dir, arm, index, run, aggregate_path.parent))
    return runs, summarize(runs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("aggregate", help="JSON written by `claude plugin eval --json`")
    parser.add_argument("--out", help="output directory (default: <aggregate stem>-scored next to it)")
    args = parser.parse_args(argv)
    aggregate = Path(args.aggregate)
    if not aggregate.is_file():
        print("score: no such file: %s" % aggregate, file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else aggregate.resolve().with_name(aggregate.stem + "-scored")
    runs, summary = score_aggregate(aggregate)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"runs": runs, **summary}, indent=2) + "\n", encoding="utf-8")
    (out / "results.md").write_text(render_markdown(summary, runs, str(aggregate)) + "\n", encoding="utf-8")
    print("scored %d runs -> %s" % (len(runs), out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
