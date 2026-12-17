#!/usr/bin/env python3
"""Usage: verdict.py <OUT> [--checks-only] [--json]

Reads <OUT>/results.tsv and, per run, rubric.score and stderr.txt ("tokens used" line). Prints the per-probe
table and the verdict as markdown, or the same numbers as JSON with --json.

Pre-registered rule:
  * A run scores 1 if its check passed AND its rubric is all-yes (--checks-only: the check alone).
  * Per probe, the mean run score per arm; with-arm higher is a win (W), lower a loss (L), equal a tie.
  * Two-sided exact sign test over the untied probes, alpha 0.05: Apex helps if W >= k, hurts if L >= k, where k
    is the smallest count with P(X >= k | n, 1/2) <= 0.025. Critical values by n untied probes:
    n=6: 6, 7: 7, 8: 8, 9: 8, 10: 9, 11: 10, 12: 10, 13: 11, 14: 12, 15: 12.
    Fewer than 6 untied probes can never reach significance.
  * Ceiling: if the without arm is perfect on 12 or more probes, run the weaker model before concluding.

Exit 0 on success, 1 if any rubric.score is missing (unless --checks-only) or no probe has runs in both arms,
2 on a bad path or usage.
"""
import argparse
import json
import re
import statistics
import sys
from math import comb
from pathlib import Path

CEILING = 12


def need(n):
    """Smallest k with P(X >= k | n, 1/2) <= 0.025 (two-sided 0.05); None if there is none."""
    for k in range(n + 1):
        if sum(comb(n, i) for i in range(k, n + 1)) / 2**n <= 0.025:
            return k
    return None


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def load(out, checks_only):
    """Returns (cells {(probe, arm): [run dict]}, runs missing a rubric.score)."""
    lines = (out / "results.tsv").read_text().splitlines()[1:]
    cells, missing = {}, []
    for line in lines:
        if not line.strip():
            continue
        f = line.split("\t")
        if len(f) != 7:
            print(f"verdict.py: malformed results.tsv row: {line!r}", file=sys.stderr)
            sys.exit(2)
        probe, arm, rep, check_rc, _agent_rc, secs, timed_out = f
        run = out / probe / f"{arm}-{rep}"
        rs = run / "rubric.score"
        if checks_only:
            rubric = 1
        elif rs.is_file() and rs.read_text().strip() in ("0", "1"):
            rubric = int(rs.read_text().strip())
        else:
            missing.append(str(run))
            rubric = 0
        err = run / "stderr.txt"
        m = re.findall(r"tokens used\s*\n\s*([\d,]+)", err.read_text(errors="replace")) if err.is_file() else []
        cells.setdefault((probe, arm), []).append(dict(
            check=check_rc == "0", combined=check_rc == "0" and rubric == 1,
            secs=float(secs), tokens=int(m[-1].replace(",", "")) if m else None, timeout=timed_out == "1"))
    return cells, missing


def analyse(cells):
    probes = sorted({p for p, _ in cells})
    rows, W, L, T = [], 0, 0, 0
    tot = {"without": [], "with": []}
    for p in probes:
        a, b = cells.get((p, "without"), []), cells.get((p, "with"), [])
        if not a or not b:
            rows.append(dict(probe=p, incomplete=True, runs_without=len(a), runs_with=len(b)))
            continue
        sa, sb = sum(r["combined"] for r in a) / len(a), sum(r["combined"] for r in b) / len(b)
        W += sb > sa
        L += sa > sb
        T += sa == sb
        tot["without"] += a
        tot["with"] += b
        row = dict(probe=p, incomplete=False)
        for arm, rs in (("without", a), ("with", b)):
            row[arm] = dict(runs=len(rs), check=sum(r["check"] for r in rs), combined=sum(r["combined"] for r in rs),
                            median_tokens=med([r["tokens"] for r in rs]), median_seconds=med([r["secs"] for r in rs]))
        rows.append(row)
    n = W + L
    k = need(n) if n else None
    if not n:
        verdict = "no measured effect (every probe tied)"
    elif k is None:
        verdict = f"no measured effect (only {n} untied probes: a sign test cannot reach 0.05 below 6)"
    elif W >= k:
        verdict = f"Apex helps (W={W} >= {k} of {n})"
    elif L >= k:
        verdict = f"Apex hurts (L={L} >= {k} of {n})"
    else:
        verdict = f"no measured effect (needed {k} of {n} untied probes in one direction)"
    arms = {}
    for arm, rs in tot.items():
        if rs:
            arms[arm] = dict(runs=len(rs), combined=sum(r["combined"] for r in rs), checks=sum(r["check"] for r in rs),
                             timeouts=sum(r["timeout"] for r in rs), tokens=sum(r["tokens"] or 0 for r in rs),
                             seconds=round(sum(r["secs"] for r in rs), 1))
    ratio = None
    if len(arms) == 2 and arms["without"]["tokens"] and arms["without"]["seconds"]:
        ratio = dict(tokens=arms["with"]["tokens"] / arms["without"]["tokens"],
                     time=arms["with"]["seconds"] / arms["without"]["seconds"])
    runs = tot["without"] + tot["with"]
    no_tokens = sum(1 for r in runs if r["tokens"] is None)
    perfect = sum(1 for p in probes if cells.get((p, "without")) and all(r["combined"] for r in cells[(p, "without")]))
    return dict(probes=rows, arms=arms, cost_ratio=ratio, with_better=W, without_better=L, tied=T,
                untied=n, runs_without_tokens=no_tokens, complete_probes=sum(1 for r in rows if not r["incomplete"]), critical=k, verdict=verdict, without_perfect=perfect, ceiling=perfect >= CEILING)


def fmt(x, spec):
    return "None" if x is None else format(x, spec)


def render(res, label):
    t = label.title()
    out = [f"| Probe | Check w/o | Check with | {t} w/o | {t} with | Tokens w/o | Tokens with | Seconds w/o | Seconds with |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in res["probes"]:
        if r["incomplete"]:
            out.append(f"| {r['probe']} | incomplete: {r['runs_without']} without, {r['runs_with']} with runs |")
            continue
        a, b = r["without"], r["with"]
        out.append(f"| {r['probe']} | {a['check']}/{a['runs']} | {b['check']}/{b['runs']} | {a['combined']}/{a['runs']} | "
                   f"{b['combined']}/{b['runs']} | {fmt(a['median_tokens'], '')} | {fmt(b['median_tokens'], '')} | "
                   f"{fmt(a['median_seconds'], '.1f')} | {fmt(b['median_seconds'], '.1f')} |")
    out.append("")
    for arm in ("without", "with"):
        s = res["arms"].get(arm)
        if s:
            out.append(f"- {arm}: {s['combined']}/{s['runs']} {label} passes, {s['checks']}/{s['runs']} checks, "
                       f"{s['timeouts']} timeouts, tokens total {s['tokens']:,}, seconds total {s['seconds']:.1f}")
    cr = res["cost_ratio"]
    if len(res["arms"]) == 2:
        out.append(f"- cost ratio with/without: tokens {cr['tokens']:.2f}x, time {cr['time']:.2f}x" if cr else "- cost ratio: n/a")
    if res["runs_without_tokens"]:
        out.append(f"- WARNING: {res['runs_without_tokens']} runs have no token count; the token totals and the cost ratio are partial")
    out.append(f"- probes: with better {res['with_better']}, without better {res['without_better']}, tied {res['tied']}")
    out.append(f"- verdict ({label}, two-sided sign test, alpha 0.05): {res['verdict']}")
    if res["ceiling"]:
        out.append(f"- CEILING: the without arm is perfect on {res['without_perfect']} probes; "
                   "run the weaker model (option B) before concluding")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pre-registered with/without-Apex verdict from an eval OUT directory.")
    ap.add_argument("out", help="the eval output directory (holds results.tsv)")
    ap.add_argument("--checks-only", action="store_true", help="ignore rubric.score; score by check.sh alone")
    ap.add_argument("--json", action="store_true", help="print the numbers as JSON instead of markdown")
    args = ap.parse_args(argv)
    out = Path(args.out)
    if not (out / "results.tsv").is_file():
        print(f"verdict.py: no results.tsv in {out}", file=sys.stderr)
        return 2
    cells, missing = load(out, args.checks_only)
    if missing:
        print(f"ERROR: {len(missing)} runs have no rubric.score (grade them, or pass --checks-only):", *missing[:5], sep="\n  ",
              file=sys.stderr)
        return 1
    res = analyse(cells)
    if not res["complete_probes"]:
        print("verdict.py: no complete probes (each probe needs runs in both arms)", file=sys.stderr)
        return 1
    label = "check" if args.checks_only else "combined"
    if args.json:
        res["label"] = label
        print(json.dumps(res, indent=2))
    else:
        print(render(res, label))
    return 0


if __name__ == "__main__":
    sys.exit(main())
