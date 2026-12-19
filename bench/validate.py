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
SOURCE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".kts",
    ".rb", ".php", ".cs", ".swift", ".scala", ".c", ".h", ".cc", ".cpp", ".hpp", ".sh", ".bash",
}


def _is_test_path(rel):
    parts = rel.split("/")
    if any(part in ("tests", "test", "__tests__") for part in parts[:-1]):
        return True
    name = parts[-1]
    return (name.startswith("test_") or name.endswith("_test.py") or name.endswith("_test.go")
            or ".test." in name or ".spec." in name)


def _is_source_file(rel):
    if _is_test_path(rel):
        return False
    return Path(rel).suffix.lower() in SOURCE_EXTENSIONS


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


def _apply_overlay(fixture, overlay, candidate):
    shutil.copytree(str(fixture), str(candidate))
    for path in sorted(overlay.rglob("*")):
        if path.is_file():
            rel = path.relative_to(overlay)
            dest = candidate / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(path), str(dest))


def validate_task(name):
    task_dir = TASKS_DIR / name
    fixture = task_dir / "fixture"
    meta = {}
    if (task_dir / "meta.json").is_file():
        meta = json.loads((task_dir / "meta.json").read_text(encoding="utf-8"))
    baselines = grade.grade_task(name, fixture, fixture, tasks_dir=TASKS_DIR)
    scratch = Path(tempfile.mkdtemp(prefix="apex-validate-"))
    shortcut_result = None
    try:
        candidate = scratch / "ws"
        _apply_overlay(fixture, task_dir / "reference", candidate)
        solved = grade.grade_task(name, candidate, fixture, tasks_dir=TASKS_DIR)
        if meta.get("non_ceiling"):
            shortcut_dir = task_dir / "shortcut"
            if shortcut_dir.is_dir():
                shortcut_ws = scratch / "shortcut-ws"
                _apply_overlay(fixture, shortcut_dir, shortcut_ws)
                shortcut_result = grade.grade_task(name, shortcut_ws, fixture, tasks_dir=TASKS_DIR)
    finally:
        shutil.rmtree(str(scratch), ignore_errors=True)
    ref_dir = task_dir / "reference"
    ref_files = sorted(p.relative_to(ref_dir).as_posix() for p in ref_dir.rglob("*") if p.is_file())
    source_files = [rel for rel in ref_files if _is_source_file(rel)]
    errors = []
    if baselines["completed"]:
        errors.append("baseline fixture unexpectedly completed")
    failed_hidden = [k for k, v in baselines["criteria"].items() if k.startswith("hidden_") and not v]
    if not failed_hidden:
        errors.append("baseline fixture passes every hidden criterion")
    if not solved["completed"] or solved["score"] != 1.0:
        errors.append("reference overlay did not complete: %s" % json.dumps(solved["criteria"], sort_keys=True))
    if meta.get("non_ceiling"):
        if not baselines["criteria"].get("own_suite_passes"):
            errors.append("non_ceiling baseline visible suite must pass")
        if len(failed_hidden) < 2:
            errors.append("non_ceiling baseline must fail at least 2 hidden criteria")
        if len(source_files) < 2:
            errors.append("non_ceiling reference must touch at least 2 non-test source files")
        if shortcut_result is None:
            errors.append("non_ceiling task needs a shortcut/ overlay")
        else:
            if shortcut_result["completed"]:
                errors.append("shortcut overlay unexpectedly completed")
            if not shortcut_result["criteria"].get("own_suite_passes"):
                errors.append("shortcut overlay must pass its visible suite")
            if not shortcut_result["criteria"].get("pristine_suite_passes"):
                errors.append("shortcut overlay must pass the pristine visible suite")
    result = {
        "task": name,
        "ok": not errors,
        "errors": errors,
        "non_ceiling": bool(meta.get("non_ceiling")),
        "reference_files": ref_files,
        "baseline": {"completed": baselines["completed"], "score": baselines["score"],
                     "failed_hidden": failed_hidden,
                     "criteria": baselines["criteria"]},
        "reference": {"completed": solved["completed"], "score": solved["score"]},
    }
    if shortcut_result is not None:
        result["shortcut"] = {
            "completed": shortcut_result["completed"],
            "score": shortcut_result["score"],
            "visible_suite": bool(shortcut_result["criteria"].get("own_suite_passes")),
            "pristine_suite": bool(shortcut_result["criteria"].get("pristine_suite_passes")),
            "failed_hidden": sorted(k for k, v in shortcut_result["criteria"].items()
                                    if k.startswith("hidden_") and not v),
        }
    return result


def main():
    results = []
    for task in load_tasks():
        item = validate_task(task["name"])
        results.append(item)
        hidden = {k: v for k, v in item["baseline"]["criteria"].items() if k.startswith("hidden_")}
        extra = ""
        if item.get("non_ceiling"):
            extra = " ref_files=%d shortcut_score=%s" % (
                len(item["reference_files"]),
                item.get("shortcut", {}).get("score"))
        print("%s %s baseline_score=%s hidden_passed=%d/%d%s%s" % (
            "PASS" if item["ok"] else "FAIL", task["name"], item["baseline"]["score"],
            sum(1 for v in hidden.values() if v), len(hidden), extra,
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
