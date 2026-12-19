#!/usr/bin/env python3
"""Validate the benchmark fixtures and hidden checks without calling a model.

For every task:
- the untouched fixture must NOT pass the hidden criteria;
- the reference overlay must pass every criterion with score 1.0.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
import grade  # noqa: E402

TASKS_DIR = ROOT / "bench" / "tasks"
DIFF_ORDER = {"simple": 0, "medium": 1, "hard": 2, "unknown": 3}


def load_tasks():
    tasks = []
    for path in sorted(TASKS_DIR.iterdir()):
        if path.is_dir() and (path / "prompt.md").is_file() and (path / "fixture").is_dir():
            meta = {}
            if (path / "meta.json").is_file():
                meta = json.loads((path / "meta.json").read_text(encoding="utf-8"))
            tasks.append({"name": path.name, "difficulty": meta.get("difficulty", "unknown"),
                          "title": meta.get("title", path.name)})
    tasks.sort(key=lambda t: (DIFF_ORDER.get(t["difficulty"], 9), t["name"]))
    return tasks


def validate_task(name):
    task_dir = TASKS_DIR / name
    fixture = task_dir / "fixture"
    baselines = grade.grade_task(name, fixture, fixture)
    scratch = Path(tempfile.mkdtemp(prefix="apex-validate-"))
    try:
        candidate = scratch / "ws"
        shutil.copytree(str(fixture), str(candidate))
        reference = task_dir / "reference"
        for path in sorted(reference.rglob("*")):
            if path.is_file():
                rel = path.relative_to(reference)
                dest = candidate / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(str(path), str(dest))
        solved = grade.grade_task(name, candidate, fixture)
    finally:
        shutil.rmtree(str(scratch), ignore_errors=True)
    errors = []
    if baselines["completed"]:
        errors.append("baseline fixture unexpectedly completed")
    failed_hidden = [k for k, v in baselines["criteria"].items() if k.startswith("hidden_") and not v]
    if not failed_hidden:
        errors.append("baseline fixture passes every hidden criterion")
    if not solved["completed"] or solved["score"] != 1.0:
        errors.append("reference overlay did not complete: %s" % json.dumps(solved["criteria"], sort_keys=True))
    return {
        "task": name,
        "ok": not errors,
        "errors": errors,
        "baseline": {"completed": baselines["completed"], "score": baselines["score"],
                     "failed_hidden": failed_hidden,
                     "criteria": baselines["criteria"]},
        "reference": {"completed": solved["completed"], "score": solved["score"]},
    }


def main():
    results = []
    for task in load_tasks():
        item = validate_task(task["name"])
        results.append(item)
        hidden = {k: v for k, v in item["baseline"]["criteria"].items() if k.startswith("hidden_")}
        print("%s %s baseline_score=%s hidden_passed=%d/%d%s" % (
            "PASS" if item["ok"] else "FAIL", task["name"], item["baseline"]["score"],
            sum(1 for v in hidden.values() if v), len(hidden),
            "" if item["ok"] else " errors=" + "; ".join(item["errors"]),
        ))
    failed = [r for r in results if not r["ok"]]
    if failed:
        print("VALIDATION FAILED: %d task(s)" % len(failed))
        return 1
    print("VALIDATION OK: %d tasks" % len(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
