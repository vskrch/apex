#!/usr/bin/env python3
"""Aggregate benchmark run JSON into benchmark.json, report.md and SVG graphs.

Only reads bench/results/runs/*.json; never calls a model or grades code.
"""
from __future__ import annotations

import argparse
import ast
import html
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"
TASKS_DIR = BENCH / "tasks"
RESULTS_DIR = BENCH / "results"
DIFF_ORDER = {"simple": 0, "medium": 1, "hard": 2, "unknown": 3}
COLORS = {"with": "#2563eb", "without": "#ea580c", "checklist": "#0d9488"}
ARM_LABEL = {"with": "With Apex", "without": "Without Apex", "checklist": "Checklist"}


def load_models(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    models = data["models"] if isinstance(data, dict) else data
    return list(models)


def load_tasks():
    tasks = []
    for path in sorted(TASKS_DIR.iterdir()):
        if not (path.is_dir() and (path / "prompt.md").is_file() and (path / "fixture").is_dir()):
            continue
        meta = json.loads((path / "meta.json").read_text(encoding="utf-8")) if (path / "meta.json").is_file() else {}
        hidden = path / "hidden" / "test_hidden.py"
        hidden_count = 0
        if hidden.is_file():
            tree = ast.parse(hidden.read_text(encoding="utf-8"))
            hidden_count = sum(
                1 for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_")
            )
        tasks.append({
            "name": path.name,
            "title": meta.get("title", path.name),
            "difficulty": meta.get("difficulty", "unknown"),
            "description": meta.get("description", ""),
            "hidden_criteria": hidden_count,
        })
    tasks.sort(key=lambda t: (DIFF_ORDER.get(t["difficulty"], 9), t["name"]))
    return tasks


def load_runs(runs_dir):
    runs = []
    for path in sorted(Path(runs_dir).glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print("warning: skipping unreadable run %s: %s" % (path, exc), file=sys.stderr)
            continue
        if isinstance(record, dict) and record.get("run_id"):
            runs.append(record)
    return runs


def mean(values):
    vals = [float(v) for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def median(values):
    vals = sorted(float(v) for v in values if v is not None)
    if not vals:
        return None
    mid = len(vals) // 2
    if len(vals) % 2:
        return vals[mid]
    return (vals[mid - 1] + vals[mid]) / 2.0


def record_tokens(record):
    value = record.get("total_tokens")
    if (value is None or value == 0) and record.get("timed_out"):
        return None
    return value


def ratio(a, b):
    if a is None or b in (None, 0):
        return None
    return a / b


def pct(value):
    return "—" if value is None else "%.1f%%" % (value * 100.0)


def pp(value):
    if value is None:
        return "—"
    return "%+.1f pp" % (value * 100.0)


def fmt_int(value):
    return "—" if value is None else "{:,}".format(int(round(value)))


def fmt_ratio(value):
    return "—" if value is None else "%.2fx" % value


def short_tokens(value):
    value = float(value or 0)
    if value >= 1_000_000:
        return "%.1fM" % (value / 1_000_000.0)
    if value >= 1_000:
        return "%.0fk" % (value / 1_000.0)
    return "%.0f" % value


def esc(value):
    return html.escape(str(value), quote=True)


def wrap_text(text, max_chars=18):
    words = str(text).split()
    if not words:
        return [""]
    lines = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= max_chars:
            current += " " + word
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def svg_document(width, height, title, subtitle, body):
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (
            width, height, width, height, esc(title)),
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="%d" y="32" text-anchor="middle" font-family="Inter, Helvetica, Arial, sans-serif" '
        'font-size="21" font-weight="700" fill="#111827">%s</text>' % (width // 2, esc(title)),
        '<text x="%d" y="55" text-anchor="middle" font-family="Inter, Helvetica, Arial, sans-serif" '
        'font-size="12.5" fill="#4b5563">%s</text>' % (width // 2, esc(subtitle)),
    ] + body + ["</svg>", ""])


def grouped_bar_svg(path, title, subtitle, categories, series, y_of, y_ticks, value_fmt,
                    width=1080, height=500):
    left, right, top = 92, 40, 122
    bottom = height - 92
    plot_w = width - left - right
    plot_h = bottom - top
    body = []
    # legend
    lx = left
    for item in series:
        body.append('<rect x="%d" y="78" width="13" height="13" rx="2" fill="%s"/>' % (lx, item["color"]))
        body.append('<text x="%d" y="89" font-family="Inter, Helvetica, Arial, sans-serif" font-size="12" '
                    'fill="#374151">%s</text>' % (lx + 19, esc(item["name"])))
        lx += 26 + int(len(item["name"]) * 7.2) + 22
    # grid + y ticks
    for value, label in y_ticks:
        y = y_of(value)
        body.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#e5e7eb" stroke-width="1"/>' % (
            left, y, width - right, y))
        body.append('<text x="%d" y="%.1f" text-anchor="end" font-family="Inter, Helvetica, Arial, sans-serif" '
                    'font-size="11" fill="#6b7280">%s</text>' % (left - 10, y + 4, esc(label)))
    body.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#9ca3af" stroke-width="1.2"/>' % (
        left, bottom, width - right, bottom))
    if not categories:
        body.append('<text x="%d" y="%d" text-anchor="middle" font-family="Inter, Helvetica, Arial, sans-serif" '
                    'font-size="15" fill="#6b7280">No runs found</text>' % (width // 2, (top + bottom) // 2))
        Path(path).write_text(svg_document(width, height, title, subtitle, body), encoding="utf-8")
        return
    group_w = plot_w / float(len(categories))
    bar_w = min(58.0, group_w * 0.28)
    gap = min(12.0, group_w * 0.04)
    total_group = bar_w * len(series) + gap * max(0, len(series) - 1)
    for ci, category in enumerate(categories):
        gx = left + ci * group_w
        start = gx + (group_w - total_group) / 2.0
        for si, item in enumerate(series):
            value = item["values"][ci]
            bx = start + si * (bar_w + gap)
            if value is None:
                body.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-family="Inter, Helvetica, Arial, sans-serif" '
                            'font-size="11" fill="#6b7280">—</text>' % (bx + bar_w / 2.0, bottom - 6))
                continue
            y = y_of(value)
            bar_top = min(bottom - 1.0, max(top, y))
            bar_height = max(1.0, bottom - bar_top)
            body.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="%s"/>' % (
                bx, bar_top, bar_w, bar_height, item["color"]))
            body.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-family="Inter, Helvetica, Arial, sans-serif" '
                        'font-size="11" font-weight="600" fill="#111827">%s</text>' % (
                            bx + bar_w / 2.0, max(14.0, bar_top - 6.0), esc(value_fmt(value))))
        lines = wrap_text(category, 18)
        for li, line in enumerate(lines):
            body.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-family="Inter, Helvetica, Arial, sans-serif" '
                        'font-size="12" fill="#374151">%s</text>' % (
                            gx + group_w / 2.0, bottom + 18 + li * 15, esc(line)))
    Path(path).write_text(svg_document(width, height, title, subtitle, body), encoding="utf-8")


def heat_color(score):
    score = max(0.0, min(1.0, float(score)))
    low = (232, 138, 134)
    mid = (242, 213, 138)
    high = (143, 211, 176)
    if score <= 0.5:
        t = score / 0.5
        a, b = low, mid
    else:
        t = (score - 0.5) / 0.5
        a, b = mid, high
    rgb = tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))
    return "#%02x%02x%02x" % rgb


def heatmap_svg(path, title, subtitle, columns, rows):
    left, top = 270, 130
    cell_w, cell_h, gap = 150, 38, 4
    width = left + len(columns) * (cell_w + gap) + 34
    height = top + len(rows) * (cell_h + gap) + 92
    body = []
    for ci, column in enumerate(columns):
        x = left + ci * (cell_w + gap)
        lines = wrap_text(column, 15)
        for li, line in enumerate(lines):
            body.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-family="Inter, Helvetica, Arial, sans-serif" '
                        'font-size="11.5" font-weight="600" fill="#374151">%s</text>' % (
                            x + cell_w / 2.0, 100 + li * 14, esc(line)))
    for ri, (label, cells) in enumerate(rows):
        y = top + ri * (cell_h + gap)
        lines = wrap_text(label, 35)
        start_y = y + cell_h / 2.0 - (len(lines) - 1) * 6.0 + 4
        for li, line in enumerate(lines):
            body.append('<text x="%d" y="%.1f" font-family="Inter, Helvetica, Arial, sans-serif" '
                        'font-size="11.5" fill="#374151">%s</text>' % (16, start_y + li * 13, esc(line)))
        for ci, cell in enumerate(cells):
            x = left + ci * (cell_w + gap)
            if cell is None:
                fill, label = "#e5e7eb", "—"
            else:
                fill = heat_color(cell["score"])
                label = "%d/%d  %d%%" % (cell["passed"], cell["total"], int(round(cell["score"] * 100)))
            body.append('<rect x="%.1f" y="%.1f" width="%d" height="%d" rx="5" fill="%s" stroke="#ffffff" stroke-width="1"/>' % (
                x, y, cell_w, cell_h, fill))
            body.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-family="Inter, Helvetica, Arial, sans-serif" '
                        'font-size="12" font-weight="600" fill="#111827">%s</text>' % (
                            x + cell_w / 2.0, y + cell_h / 2.0 + 4, esc(label)))
    body.append('<text x="%d" y="%d" font-family="Inter, Helvetica, Arial, sans-serif" font-size="11" '
                'fill="#6b7280">Cell text: criteria passed / total. Color: red = 0%% to green = 100%%.</text>' % (
                    16, height - 24))
    Path(path).write_text(svg_document(width, height, title, subtitle, body), encoding="utf-8")


def run_cells(record, total_criteria):
    if record is None:
        return None
    criteria = record.get("criteria") or {}
    passed = sum(1 for value in criteria.values() if value)
    return {"score": record.get("score") if record.get("score") is not None else 0.0,
            "passed": passed, "total": len(criteria) or total_criteria,
            "completed": bool(record.get("completed")),
            "timed_out": bool(record.get("timed_out")),
            "tokens": record_tokens(record),
            "duration_s": record.get("duration_s")}


def build_data(runs, models, tasks):
    by_key = {}
    for record in runs:
        by_key[(record.get("model_key"), record.get("task"), record.get("arm"))] = record
    non_infra = [r for r in runs if not r.get("infra_error")]
    infra = [r for r in runs if r.get("infra_error")]
    task_names = [t["name"] for t in tasks]
    task_meta = {t["name"]: t for t in tasks}
    model_keys = [m["key"] for m in models if any(r.get("model_key") == m["key"] for r in runs)]
    for record in runs:
        key = record.get("model_key")
        if key and key not in model_keys:
            model_keys.append(key)
    model_meta = {m["key"]: m for m in models}
    for key in model_keys:
        if key not in model_meta:
            sample = next((r for r in runs if r.get("model_key") == key), {})
            model_meta[key] = {"key": key, "display": sample.get("display", key),
                               "backend": sample.get("backend", "unknown"), "model": sample.get("model", "")}
    arms = ["with", "without"]
    has_checklist = any(r.get("arm") == "checklist" for r in runs)
    if has_checklist:
        arms.append("checklist")
    expected_pairs = [(key, name, arm) for key in model_keys for name in task_names for arm in ("with", "without")]
    if has_checklist:
        checklist_cells = sorted({(r.get("model_key"), r.get("task")) for r in runs if r.get("arm") == "checklist"})
        expected_pairs += [(k, t, "checklist") for k, t in checklist_cells if k in model_meta and t in task_meta]
    missing = [{"model_key": k, "task": t, "arm": a} for k, t, a in expected_pairs
               if (k, t, a) not in by_key and not any(
                   r.get("infra_error") and r.get("model_key") == k and r.get("task") == t and r.get("arm") == a
                   for r in runs)]

    summary = {}
    for key in model_keys:
        arm_summary = {}
        for arm in arms:
            records = [r for r in non_infra if r.get("model_key") == key and r.get("arm") == arm
                       and r.get("task") in task_meta]
            arm_summary[arm] = {
                "runs": len(records),
                "completed_rate": mean([1.0 if r.get("completed") else 0.0 for r in records]),
                "criteria_rate": mean([r.get("score") for r in records]),
                "avg_tokens": mean([record_tokens(r) for r in records]),
                "median_tokens": median([record_tokens(r) for r in records]),
                "avg_duration_s": mean([r.get("duration_s") for r in records]),
                "median_duration_s": median([r.get("duration_s") for r in records]),
                "total_duration_s": sum(float(r.get("duration_s") or 0) for r in records),
                "avg_tool_count": mean([r.get("tool_count") for r in records]),
                "simple_completion": mean([
                    1.0 if r.get("completed") else 0.0 for r in records
                    if task_meta[r["task"]]["difficulty"] == "simple"]),
                "medium_completion": mean([
                    1.0 if r.get("completed") else 0.0 for r in records
                    if task_meta[r["task"]]["difficulty"] == "medium"]),
                "hard_completion": mean([
                    1.0 if r.get("completed") else 0.0 for r in records
                    if task_meta[r["task"]]["difficulty"] == "hard"]),
                "simple_criteria_rate": mean([
                    r.get("score") for r in records
                    if task_meta[r["task"]]["difficulty"] == "simple"]),
                "medium_criteria_rate": mean([
                    r.get("score") for r in records
                    if task_meta[r["task"]]["difficulty"] == "medium"]),
                "hard_criteria_rate": mean([
                    r.get("score") for r in records
                    if task_meta[r["task"]]["difficulty"] == "hard"]),
                "retried_runs": sum(1 for r in records if len(r.get("attempts") or []) > 1),
                "timeout_runs": sum(1 for r in records if r.get("timed_out")),
            }
        summary[key] = {
            "display": model_meta[key]["display"],
            "backend": model_meta[key]["backend"],
            "model": model_meta[key]["model"],
            "arms": arm_summary,
        }

    deltas = {}
    for key in model_keys:
        w = summary[key]["arms"]["with"]
        wo = summary[key]["arms"]["without"]
        records_w = {(r["task"]): r for r in non_infra if r.get("model_key") == key and r.get("arm") == "with"}
        records_wo = {(r["task"]): r for r in non_infra if r.get("model_key") == key and r.get("arm") == "without"}
        c_wins = c_losses = c_ties = comp_wins = comp_losses = comp_ties = 0
        paired = []
        paired_hard = []
        for name in task_names:
            rw, rwo = records_w.get(name), records_wo.get(name)
            if rw is None or rwo is None:
                continue
            paired.append((rw, rwo))
            if task_meta[name]["difficulty"] == "hard":
                paired_hard.append((rw, rwo))
            sw, swo = rw.get("score") or 0.0, rwo.get("score") or 0.0
            if sw > swo:
                c_wins += 1
            elif sw < swo:
                c_losses += 1
            else:
                c_ties += 1
            cw, cwo = bool(rw.get("completed")), bool(rwo.get("completed"))
            if cw and not cwo:
                comp_wins += 1
            elif cwo and not cw:
                comp_losses += 1
            else:
                comp_ties += 1
        def paired_mean(pairs_list, fn):
            vals_w, vals_wo = [], []
            for rw_item, rwo_item in pairs_list:
                vw, vwo = fn(rw_item), fn(rwo_item)
                if vw is not None and vwo is not None:
                    vals_w.append(vw)
                    vals_wo.append(vwo)
            return mean(vals_w), mean(vals_wo)

        pw_comp, pwo_comp = paired_mean(paired, lambda r: 1.0 if r.get("completed") else 0.0)
        pw_crit, pwo_crit = paired_mean(paired, lambda r: r.get("score"))
        pw_hcomp, pwo_hcomp = paired_mean(paired_hard, lambda r: 1.0 if r.get("completed") else 0.0)
        pw_hcrit, pwo_hcrit = paired_mean(paired_hard, lambda r: r.get("score"))
        pw_tok, pwo_tok = paired_mean(paired, record_tokens)
        pw_dur, pwo_dur = paired_mean(paired, lambda r: r.get("duration_s"))
        deltas[key] = {
            "paired_tasks": len(paired),
            "completion_delta": None if pw_comp is None or pwo_comp is None else pw_comp - pwo_comp,
            "criteria_delta": None if pw_crit is None or pwo_crit is None else pw_crit - pwo_crit,
            "hard_completion_delta": None if pw_hcomp is None or pwo_hcomp is None else pw_hcomp - pwo_hcomp,
            "hard_criteria_delta": None if pw_hcrit is None or pwo_hcrit is None else pw_hcrit - pwo_hcrit,
            "token_ratio": ratio(pw_tok, pwo_tok),
            "duration_ratio": ratio(pw_dur, pwo_dur),
            "unpaired_token_ratio": ratio(w["avg_tokens"], wo["avg_tokens"]),
            "unpaired_duration_ratio": ratio(w["avg_duration_s"], wo["avg_duration_s"]),
            "criteria_wins": c_wins, "criteria_losses": c_losses, "criteria_ties": c_ties,
            "completion_wins": comp_wins, "completion_losses": comp_losses, "completion_ties": comp_ties,
        }

    matrix = {}
    for key in model_keys:
        matrix[key] = {}
        for name in task_names:
            total = task_meta[name]["hidden_criteria"] + 2
            matrix[key][name] = {}
            for arm in arms:
                record = by_key.get((key, name, arm))
                if record is not None and record.get("infra_error"):
                    matrix[key][name][arm] = None
                else:
                    matrix[key][name][arm] = run_cells(record, total)

    apex_usage = {}
    for key in model_keys:
        with_runs = [r for r in non_infra if r.get("model_key") == key and r.get("arm") == "with"]
        without_runs = [r for r in non_infra if r.get("model_key") == key and r.get("arm") == "without"]
        apex_usage[key] = {
            "with_runs": len(with_runs),
            "with_used_rate": mean([
                1.0 if (r.get("apex_markers") or {}).get("apex_used") else 0.0 for r in with_runs]),
            "with_skill_read_rate": mean([
                1.0 if ((r.get("apex_markers") or {}).get("skill_md_mentions") or 0) > 0 else 0.0
                for r in with_runs]),
            "with_avg_command_mentions": mean([
                (r.get("apex_markers") or {}).get("apex_command_count") for r in with_runs]),
            "without_used_count": sum(1 for r in without_runs
                                      if (r.get("apex_markers") or {}).get("apex_used")),
        }
    leak_audit_summary = {}
    for key in model_keys:
        leak_audit_summary[key] = {}
        for arm in arms:
            audited = [r for r in non_infra if r.get("model_key") == key and r.get("arm") == arm
                       and isinstance(r.get("leak_audit"), dict)]
            flagged = [r.get("run_id") for r in audited if not r["leak_audit"].get("clean", True)]
            leak_audit_summary[key][arm] = {
                "audited": len(audited),
                "clean": len(audited) - len(flagged),
                "flagged": flagged,
            }
    return {
        "models": model_keys, "model_meta": model_meta, "tasks": task_names, "task_meta": task_meta,
        "summary": summary, "deltas": deltas, "matrix": matrix, "apex_usage": apex_usage,
        "leak_audit": leak_audit_summary,
        "infra_errors": [r.get("run_id") for r in infra], "missing": missing,
        "runs_count": len(runs), "non_infra_runs": len(non_infra),
    }


def write_report(data, out_dir):
    lines = []
    models = data["models"]
    task_meta = data["task_meta"]
    summary = data["summary"]
    deltas = data["deltas"]
    apex_usage = data["apex_usage"]
    hard_tasks = [name for name in data["tasks"] if task_meta[name]["difficulty"] == "hard"]
    diff_counts = {d: sum(1 for n in data["tasks"] if task_meta[n]["difficulty"] == d) for d in ("simple", "medium", "hard")}
    lines += [
        "# Apex blind benchmark report",
        "",
        "Generated by `python3 bench/analyze.py` from `bench/results/runs/*.json`. This file is reproducible from the saved per-run results; no model is called by the analyzer.",
        "",
        "## Scope and method",
        "",
        "- **Design:** independent with/without-Apex runs across self-contained Python tasks modeled on SWE-bench-style issue fixes and SWE-bench Pro/SWE-deep-style multi-file and algorithmic work, with %d simple, %d medium, and %d hard tasks." % (
            diff_counts["simple"], diff_counts["medium"], diff_counts["hard"]),
        "- **Blind deterministic grading:** the issue prompt never mentions Apex, benchmarks, or hidden tests; hidden tests live outside the agent workspace; the grader receives only a candidate workspace copy and the pristine fixture (no model or arm labels). Original fixture tests are also restored and run against the candidate.",
        "- **Arms:** the `with` arm installs the latest Apex skill from this repository via `install.sh --repo <ws> --pointer` and commits the tooling into the base; the `without` arm starts from the pristine fixture. Both arms get a fresh isolated agent home and a fresh git repository.",
        "- **Harness:** OpenCode models run through `opencode run --standalone --model <id> --format json --auto` with isolated XDG/HOME dirs; local Ollama models run through Codex CLI with an ephemeral loopback Ollama server (per-model `ollama_context` from the models config) and a `/v1/responses` shim that sets `think:false` when configured, in an isolated `CODEX_HOME`. Each model/arm/task cell was run once (`n=1`); results are descriptive, not statistically significant.",
        "- **Cleanup:** `.agents`, `.claude`, `.apex`, generated `AGENTS.md`, and caches are removed before grading, so tooling footprint is not part of the solution.",
        "- **Anti-cheating audit:** every transcript, tool input and reply is scanned for hidden-test and benchmark paths (`test_hidden`, `bench/tasks`, benchmark script/result paths); hits are recorded in each run's `leak_audit` and summarized below.",
        "- **Timeouts:** a run that reaches its wall-time limit is terminated gracefully, counted as not completed, and listed in the Timeouts column even if its workspace passes hidden criteria.",
        "- **Tokens:** reported total tokens use the harness's own accounting: OpenCode sums input, output, reasoning and cache read/write from `step_finish` events; Codex/Ollama reports `tokens used`. These are not identical billing units, so compare token ratios within a model rather than across backends.",
        "",
        "### Models",
        "",
        "| Model | Key | Backend | Harness model id | Timeout |",
        "|---|---|---|---|---:|",
    ]
    for key in models:
        meta = data["model_meta"][key]
        timeout = meta.get("timeout")
        lines.append("| %s | `%s` | `%s` | `%s` | %s |" % (
            meta["display"], key, meta["backend"], meta["model"],
            ("%d s" % int(timeout)) if timeout is not None else "—"))
    lines += [
        "",
        "### Tasks",
        "",
        "| Task | Difficulty | Hidden criteria | Description |",
        "|---|---|---:|---|",
    ]
    for name in data["tasks"]:
        meta = task_meta[name]
        lines.append("| `%s` | %s | %d | %s |" % (
            name, meta["difficulty"], meta["hidden_criteria"] + 2, meta["description"]))
    lines += [
        "",
        "Hidden criteria count includes the task's hidden tests plus the candidate suite and restored pristine suite checks.",
        "",
    ]
    if data["infra_errors"] or data["missing"]:
        lines += ["### Incomplete data", ""]
        if data["infra_errors"]:
            lines.append("- Infrastructure/provider errors excluded from aggregates: " + ", ".join(
                "`%s`" % x for x in data["infra_errors"]))
        if data["missing"]:
            lines.append("- Missing cells: " + ", ".join(
                "`%s/%s/%s`" % (m["model_key"], m["task"], m["arm"]) for m in data["missing"]))
        lines.append("")
    lines += [
        "## Summary",
        "",
        "| Model | Backend | Arm | Completed | Criteria | Simple | Medium | Hard | Tokens avg (median) | Duration avg (median) | Timeouts | Coverage |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key in models:
        meta = data["model_meta"][key]
        for arm in ("with", "without"):
            stats = summary[key]["arms"][arm]
            coverage = "%d/%d" % (stats["runs"], len(data["tasks"]))
            lines.append("| %s | `%s` | %s | %s | %s | %s | %s | %s | %s | %s | %d | %s |" % (
                meta["display"], meta["backend"], arm, pct(stats["completed_rate"]),
                pct(stats["criteria_rate"]), pct(stats["simple_completion"]),
                pct(stats["medium_completion"]), pct(stats["hard_completion"]),
                "%s (med %s)" % (fmt_int(stats["avg_tokens"]), fmt_int(stats["median_tokens"])),
                "—" if stats["avg_duration_s"] is None else "%.1f s (med %.1f s)" % (
                    stats["avg_duration_s"], stats["median_duration_s"] or 0.0),
                stats.get("timeout_runs", 0),
                coverage,
            ))
    checklist_models = [k for k in models if summary[k]["arms"].get("checklist", {}).get("runs", 0) > 0]
    if checklist_models:
        lines += [
            "",
            "## Checklist control arm",
            "",
            "| Model | Task | Completed | Criteria | Tokens | Duration |",
            "|---|---|---|---:|---:|---:|",
        ]
        for key in checklist_models:
            display = data["model_meta"][key]["display"]
            for name in data["tasks"]:
                cell = data["matrix"][key][name].get("checklist")
                if cell is None:
                    continue
                dur = "—" if cell.get("duration_s") is None else "%.1f s" % float(cell["duration_s"])
                lines.append("| %s | `%s` | %s%s | %d/%d | %s | %s |" % (
                    display, name, "✓" if cell["completed"] else "✗",
                    " timeout" if cell.get("timed_out") else "",
                    cell["passed"], cell["total"], fmt_int(cell.get("tokens")), dur,
                ))
    lines += [
        "",
        "## Completion by model",
        "",
        "![Completion rate by model](graphs/completion_by_model.svg)",
        "",
        "## Model x task results",
        "",
        "Each cell is criteria passed / total (hidden task tests + candidate suite check + restored pristine suite check), with a check mark when the run completed every criterion.",
        "",
        "| Model | Arm | " + " | ".join("`%s` (%s)" % (n, task_meta[n]["difficulty"]) for n in data["tasks"]) + " |",
        "|---|---|" + "---|" * len(data["tasks"]),
    ]
    for key in models:
        display = data["model_meta"][key]["display"]
        for arm in ("with", "without"):
            cells = []
            for name in data["tasks"]:
                cell = data["matrix"][key][name][arm]
                if cell is None:
                    cells.append("—")
                else:
                    mark = "✓" if cell["completed"] else "✗"
                    suffix = " timeout" if cell.get("timed_out") else ""
                    cells.append("%s %d/%d%s" % (mark, cell["passed"], cell["total"], suffix))
            lines.append("| %s | %s | %s |" % (display, arm, " | ".join(cells)))
    lines += [
        "",
        "## Criteria heatmap",
        "",
        "![Criteria score heatmap](graphs/criteria_heatmap.svg)",
        "",
        "## Apex workflow usage",
        "",
        "| Model | With-arm runs using Apex markers | With-arm runs reading SKILL.md | With-arm avg Apex command mentions | Without-arm runs with Apex markers | Retried runs in summary |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key in models:
        usage = apex_usage[key]
        retried = sum(summary[key]["arms"][arm]["retried_runs"] for arm in ("with", "without"))
        lines.append("| %s | %s | %s | %s | %d | %d |" % (
            data["model_meta"][key]["display"], pct(usage["with_used_rate"]),
            pct(usage["with_skill_read_rate"]),
            "—" if usage["with_avg_command_mentions"] is None else "%.1f" % usage["with_avg_command_mentions"],
            usage["without_used_count"], retried,
        ))
    lines += [
        "",
        "Markers are counted from actual tool-call inputs for OpenCode (and from the Codex transcript for local Ollama); they show whether the installed workflow was touched, not a quality score.",
        "",
        "## With vs without Apex deltas (paired tasks only)",
        "",
        "| Model | Paired | Completion delta | Criteria delta | Criteria wins/losses/ties | Completion wins/losses/ties | Token ratio (with/without) | Duration ratio (with/without) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key in models:
        delta = deltas[key]
        lines.append("| %s | %d | %s | %s | %d/%d/%d | %d/%d/%d | %s | %s |" % (
            data["model_meta"][key]["display"], delta.get("paired_tasks", 0),
            pp(delta["completion_delta"]), pp(delta["criteria_delta"]),
            delta["criteria_wins"], delta["criteria_losses"], delta["criteria_ties"],
            delta["completion_wins"], delta["completion_losses"], delta["completion_ties"],
            fmt_ratio(delta["token_ratio"]), fmt_ratio(delta["duration_ratio"]),
        ))
    lines += [
        "",
        "Positive completion/criteria deltas favor the with-Apex arm. Wins/losses/ties are task-level comparisons of criteria score (or completion) per model. Token and duration ratios above 1.0 mean the with-Apex arm used more.",
        "",
    ]
    if hard_tasks:
        lines += [
            "## Hard-task (SWE-deep-style) results",
            "",
            "Hard tasks carry the Deep-SWE-style algorithmic and multi-module load; each cell is criteria passed / total.",
            "",
            "| Model | Arm | Hard criteria avg | Hard tasks completed | " + " | ".join(
                "`%s`" % name for name in hard_tasks) + " |",
            "|---|---|---:|---:|" + "---:|" * len(hard_tasks),
        ]
        for key in models:
            display = data["model_meta"][key]["display"]
            for arm in ("with", "without"):
                stats = summary[key]["arms"][arm]
                cells = []
                for name in hard_tasks:
                    cell = data["matrix"][key][name][arm]
                    if cell is None:
                        cells.append("—")
                    else:
                        cells.append("%d/%d%s" % (
                            cell["passed"], cell["total"], " timeout" if cell.get("timed_out") else ""))
                lines.append("| %s | %s | %s | %s | %s |" % (
                    display, arm, pct(stats.get("hard_criteria_rate")),
                    pct(stats.get("hard_completion")), " | ".join(cells)))
        lines += [
            "",
            "| Model | Hard completion delta | Hard criteria delta |",
            "|---|---:|---:|",
        ]
        for key in models:
            delta = deltas[key]
            lines.append("| %s | %s | %s |" % (
                data["model_meta"][key]["display"], pp(delta.get("hard_completion_delta")),
                pp(delta.get("hard_criteria_delta"))))
        lines += [
            "",
            "Hard-task set: " + ", ".join("`%s`" % name for name in hard_tasks) + ".",
            "",
            "![Hard-task criteria score by model](graphs/hard_tasks_by_model.svg)",
            "",
        ]
    lines += [
        "",
        "## Anti-cheating audit",
        "",
        "Each run's log, tool inputs and reply are scanned for hidden-test/benchmark paths; the grader never receives model or arm labels, and tooling is removed before grading.",
        "",
        "| Model | Arm | Runs audited | Clean | Flagged |",
        "|---|---|---:|---:|---:|",
    ]
    total_flagged = 0
    for key in models:
        for arm in ("with", "without"):
            audit = data["leak_audit"][key][arm]
            total_flagged += len(audit["flagged"])
            flagged_text = "—" if not audit["flagged"] else ", ".join("`%s`" % x for x in audit["flagged"])
            lines.append("| %s | %s | %d | %d | %s |" % (
                data["model_meta"][key]["display"], arm, audit["audited"], audit["clean"], flagged_text))
    if total_flagged:
        lines += ["", "Leak-audit hits require manual review before treating affected cells as clean."]
    lines += [
        "",
        "## Tokens and duration",
        "",
        "![Average tokens by model](graphs/tokens_by_model.svg)",
        "",
        "![Average duration by model](graphs/duration_by_model.svg)",
        "",
        "## Completion by difficulty",
        "",
        "![Completion rate by difficulty](graphs/completion_by_difficulty.svg)",
        "",
        "Difficulty aggregates average across available model/arm runs; simple has %d tasks, medium %d, hard %d per model." % (
            diff_counts["simple"], diff_counts["medium"], diff_counts["hard"]),
        "",
        "## Limitations",
        "",
        "- One run per model/arm/task cell (`n=1`), five small synthetic tasks, no confidence intervals: treat differences as observed sample data, not proof of general SWE-bench performance.",
    ]
    if data["infra_errors"]:
        coverage = []
        for key in models:
            meta = data["model_meta"][key]
            if meta.get("backend") == "opencode" and not str(meta.get("model", "")).startswith("ollama/"):
                coverage.append("%s W:%d/%d WO:%d/%d" % (
                    meta["display"], summary[key]["arms"]["with"]["runs"], len(data["tasks"]),
                    summary[key]["arms"]["without"]["runs"], len(data["tasks"])))
        lines.append(
            "- OpenCode free models are shared/rate-limited endpoints and can change behavior or availability. "
            "Provider `free-limit` errors were retried; %d exhausted cells are excluded from aggregates and listed "
            "under Incomplete data (OpenCode coverage: %s)." % (
                len(data["infra_errors"]), ", ".join(coverage) or "n/a"))
    else:
        lines.append(
            "- OpenCode free models are shared/rate-limited endpoints and can change behavior or availability; "
            "provider `free-limit` errors were retried and excluded from aggregates if they persisted. "
            "No provider-error cells remain in the saved results.")
    local_keys = [key for key in models
                  if "ollama" in str(data["model_meta"][key].get("model", "")).lower()
                  or data["model_meta"][key].get("backend") == "codex-ollama"]
    if local_keys:
        local_bits = []
        for key in local_keys:
            meta = data["model_meta"][key]
            timeout = meta.get("timeout")
            for arm in ("with", "without"):
                stats = summary[key]["arms"][arm]
                local_bits.append("%s %s: %d/%d timed out at %s s" % (
                    meta["display"], arm, stats.get("timeout_runs", 0), stats["runs"],
                    int(timeout) if timeout is not None else "—"))
        lines.append(
            "- Local Ollama runs used generous per-model timeout caps. Timeout counts: %s. "
            "A timed-out run is scored on partial workspace progress and marked not completed, so a cap can still "
            "cut short the slowest small-model runs; token totals are unknown when a Codex run is killed before "
            "printing its summary and are shown as —." % "; ".join(local_bits))
        ctx_notes = []
        for key in local_keys:
            meta = data["model_meta"][key]
            ctx = meta.get("ollama_context")
            think = meta.get("think")
            ctx_notes.append("%s (think=%s, ctx=%s)" % (
                meta["display"], "off" if think is False else "default", ctx if ctx is not None else "default"))
        lines.append(
            "- Local Ollama configuration: %s. A default-thinking supplementary run (`hard-ledger-replay` without "
            "Apex, 1089 s, 12/12) is archived under `bench/results/archive/ornith-default-thinking/`. "
            "Disabling thinking can understate the model's ceiling; this is a harness-specific comparison, "
            "not a claim about default-thinking performance." % "; ".join(ctx_notes))
    lines += [
        "- Grading is deterministic and blind to model/arm, but hidden tests encode one reading of each spec; inspect run replies for unusual but valid solutions.",
        "- OpenCode token totals include cached context tokens; Codex `tokens used` uses a different accounting basis. Within-model with/without ratios are the most meaningful token comparison.",
        "",
        "## Raw data and reproduction",
        "",
        "- Per-run summaries: `bench/results/runs/*.json`; compressed agent logs: `bench/results/logs/*.log.gz`.",
        "- Aggregate JSON: `bench/results/benchmark.json`; graphs: `bench/results/graphs/*.svg`.",
        "- Validate tasks: `python3 bench/validate.py`.",
        "- Re-run models: `python3 bench/harness.py --models all --jobs 1`; re-analyze: `python3 bench/analyze.py`.",
        "",
    ]
    (Path(out_dir) / "report.md").write_text("\n".join(lines), encoding="utf-8")


def write_graphs(data, graphs_dir):
    graphs_dir = Path(graphs_dir)
    graphs_dir.mkdir(parents=True, exist_ok=True)
    models = data["models"]
    labels = [data["model_meta"][key]["display"] for key in models]
    task_meta = data["task_meta"]
    # Completion by model
    with_vals = []
    without_vals = []
    for key in models:
        with_vals.append((data["summary"][key]["arms"]["with"]["completed_rate"] or 0.0) * 100.0)
        without_vals.append((data["summary"][key]["arms"]["without"]["completed_rate"] or 0.0) * 100.0)
    grouped_bar_svg(
        graphs_dir / "completion_by_model.svg",
        "Completion rate by model and arm",
        "Percent of tasks completed (all hidden criteria + suites); n=1 per model/arm/task cell",
        labels,
        [{"name": "With Apex", "values": with_vals, "color": COLORS["with"]},
         {"name": "Without Apex", "values": without_vals, "color": COLORS["without"]}],
        y_of=lambda v: 408.0 - (v / 100.0) * 286.0,
        y_ticks=[(0, "0%"), (25, "25%"), (50, "50%"), (75, "75%"), (100, "100%")],
        value_fmt=lambda v: "%.0f%%" % v,
    )
    # Tokens by model (log scale)
    max_tokens = max([0.0] + [float(v or 0) for key in models for v in (
        data["summary"][key]["arms"]["with"]["avg_tokens"],
        data["summary"][key]["arms"]["without"]["avg_tokens"],
    )])
    log_min = 3.0
    log_max = max(log_min + 1.0, math.ceil(math.log10(max_tokens)) if max_tokens > 0 else log_min + 1.0)
    plot_top, bottom = 122.0, 500.0 - 92.0
    def token_y(value):
        if value is None or value <= 0:
            return bottom
        exponent = max(log_min, min(log_max, math.log10(float(value))))
        return bottom - ((exponent - log_min) / (log_max - log_min)) * (bottom - plot_top)
    ticks = []
    exp = int(log_min)
    while exp <= int(log_max):
        value = 10.0 ** exp
        label = {3: "1k", 4: "10k", 5: "100k", 6: "1M", 7: "10M"}.get(exp, "1e%d" % exp)
        ticks.append((value, label))
        exp += 1
    token_with, token_without = [], []
    for key in models:
        token_with.append(data["summary"][key]["arms"]["with"]["avg_tokens"])
        token_without.append(data["summary"][key]["arms"]["without"]["avg_tokens"])
    grouped_bar_svg(
        graphs_dir / "tokens_by_model.svg",
        "Average reported tokens per run (log scale)",
        "OpenCode totals include cache reads; Codex/Ollama uses its reported tokens-used figure",
        labels,
        [{"name": "With Apex", "values": token_with, "color": COLORS["with"]},
         {"name": "Without Apex", "values": token_without, "color": COLORS["without"]}],
        y_of=token_y, y_ticks=ticks, value_fmt=short_tokens,
    )
    # Duration by model
    max_dur = max([0.0] + [float(v or 0) for key in models for v in (
        data["summary"][key]["arms"]["with"]["avg_duration_s"],
        data["summary"][key]["arms"]["without"]["avg_duration_s"],
    )])
    nice_max = max(10.0, math.ceil(max_dur / 60.0) * 60.0)
    dur_ticks = [(nice_max * i / 4.0, "%.0f s" % (nice_max * i / 4.0)) for i in range(5)]
    dur_with = [data["summary"][key]["arms"]["with"]["avg_duration_s"] or 0.0 for key in models]
    dur_without = [data["summary"][key]["arms"]["without"]["avg_duration_s"] or 0.0 for key in models]
    grouped_bar_svg(
        graphs_dir / "duration_by_model.svg",
        "Average wall time per run",
        "Agent wall time per task in seconds, including retries and capped timeouts",
        labels,
        [{"name": "With Apex", "values": dur_with, "color": COLORS["with"]},
         {"name": "Without Apex", "values": dur_without, "color": COLORS["without"]}],
        y_of=lambda v: bottom - (v / nice_max) * (bottom - plot_top),
        y_ticks=dur_ticks, value_fmt=lambda v: "%.0fs" % v,
    )
    # Difficulty completion aggregated across models/arms
    difficulties = ["simple", "medium", "hard"]
    diff_series = []
    for arm in ("with", "without"):
        values = []
        for difficulty in difficulties:
            vals = []
            for key in models:
                stats = data["summary"][key]["arms"][arm]
                value = stats.get("%s_completion" % difficulty)
                if value is not None:
                    vals.append(value)
            values.append((mean(vals) or 0.0) * 100.0)
        diff_series.append({"name": ARM_LABEL[arm], "values": values, "color": COLORS[arm]})
    diff_counts = {d: sum(1 for n in data["tasks"] if task_meta[n]["difficulty"] == d) for d in ("simple", "medium", "hard")}
    grouped_bar_svg(
        graphs_dir / "completion_by_difficulty.svg",
        "Completion rate by task difficulty",
        "Mean completion rate across available models; simple=%d tasks, medium=%d, hard=%d" % (
            diff_counts["simple"], diff_counts["medium"], diff_counts["hard"]),
        [d.capitalize() for d in difficulties], diff_series,
        y_of=lambda v: 408.0 - (v / 100.0) * 286.0,
        y_ticks=[(0, "0%"), (25, "25%"), (50, "50%"), (75, "75%"), (100, "100%")],
        value_fmt=lambda v: "%.0f%%" % v,
    )
    # Hard-task criteria score by model
    hard_with = [(data["summary"][key]["arms"]["with"].get("hard_criteria_rate") or 0.0) * 100.0
                 for key in models]
    hard_without = [(data["summary"][key]["arms"]["without"].get("hard_criteria_rate") or 0.0) * 100.0
                    for key in models]
    grouped_bar_svg(
        graphs_dir / "hard_tasks_by_model.svg",
        "Hard-task criteria score by model and arm",
        "Mean criteria passed on the hard SWE-deep-style tasks; n=1 per model/arm/task cell",
        labels,
        [{"name": "With Apex", "values": hard_with, "color": COLORS["with"]},
         {"name": "Without Apex", "values": hard_without, "color": COLORS["without"]}],
        y_of=lambda v: 408.0 - (v / 100.0) * 286.0,
        y_ticks=[(0, "0%"), (25, "25%"), (50, "50%"), (75, "75%"), (100, "100%")],
        value_fmt=lambda v: "%.0f%%" % v,
    )
    # Heatmap
    rows = []
    for key in models:
        display = data["model_meta"][key]["display"]
        for arm in ("with", "without"):
            cells = [data["matrix"][key][name][arm] for name in data["tasks"]]
            rows.append(("%s · %s" % (display, arm), cells))
    heatmap_svg(
        graphs_dir / "criteria_heatmap.svg",
        "Criteria score by model, arm and task",
        "Each cell shows criteria passed / total (hidden tests + candidate suite + pristine suite)",
        data["tasks"], rows,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", default=str(RESULTS_DIR / "runs"))
    parser.add_argument("--out", default=str(RESULTS_DIR))
    parser.add_argument("--models-file", default=str(BENCH / "models.json"))
    args = parser.parse_args(argv)
    runs = load_runs(args.runs)
    if not runs:
        print("no run JSON found in %s" % args.runs, file=sys.stderr)
        return 1
    models = load_models(args.models_file)
    tasks = load_tasks()
    data = build_data(runs, models, tasks)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    graphs_dir = out_dir / "graphs"
    write_graphs(data, graphs_dir)
    write_report(data, out_dir)
    aggregate = {
        "models": [
            {"key": key, "display": data["model_meta"][key]["display"],
             "backend": data["model_meta"][key]["backend"], "model": data["model_meta"][key]["model"],
             "timeout": data["model_meta"][key].get("timeout")}
            for key in data["models"]
        ],
        "tasks": [
            {"name": name, "title": data["task_meta"][name]["title"],
             "difficulty": data["task_meta"][name]["difficulty"],
             "hidden_criteria": data["task_meta"][name]["hidden_criteria"]}
            for name in data["tasks"]
        ],
        "summary": data["summary"],
        "deltas": data["deltas"],
        "matrix": data["matrix"],
        "apex_usage": data["apex_usage"],
        "leak_audit": data["leak_audit"],
        "infra_errors": data["infra_errors"],
        "missing": data["missing"],
        "runs_count": data["runs_count"],
        "non_infra_runs": data["non_infra_runs"],
    }
    (out_dir / "benchmark.json").write_text(json.dumps(aggregate, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("wrote %s (%d runs, %d models, %d tasks)%s" % (
        out_dir / "report.md", len(runs), len(data["models"]), len(data["tasks"]),
        "" if not data["infra_errors"] and not data["missing"] else
        " [WARN infra=%d missing=%d]" % (len(data["infra_errors"]), len(data["missing"]))
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
