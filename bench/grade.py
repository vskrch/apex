#!/usr/bin/env python3
"""Blind deterministic grader for the benchmark tasks.

The grader only sees a candidate workspace copy and the pristine fixture. It
does not know which model or arm produced the workspace.

    python3 bench/grade.py --task <name> --workspace <dir> [--fixture <dir>]

Prints one JSON object:

    {"task": ..., "completed": bool, "score": 0..1, "criteria": {id: bool},
     "passed": int, "total": int, "notes": str}
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = ROOT / "bench" / "tasks"
sys.path.insert(0, str(ROOT / "evals"))
import evalcommon as ec  # noqa: E402

IGNORE = shutil.ignore_patterns(
    ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".apex", ".agents", ".claude",
)


def _rmtree(path):
    path = Path(path)
    if path.is_symlink() or path.is_file():
        try:
            path.unlink()
        except OSError:
            pass
        return
    if not path.exists():
        return

    def note(_func, failed_path, _exc):
        try:
            os.chmod(failed_path, stat.S_IRWXU)
        except OSError:
            pass

    if sys.version_info >= (3, 12):
        shutil.rmtree(str(path), onexc=note)
    else:
        shutil.rmtree(str(path), onerror=lambda func, failed_path, _exc: note(func, failed_path, _exc))


def _copy_candidate(src, dst):
    shutil.copytree(str(src), str(dst), symlinks=True, ignore=IGNORE)


def expected_hidden_names(hidden_test):
    names = []
    tree = ast.parse(Path(hidden_test).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            names.append(node.name)
    return names


def _suite_outcome(ws, timeout=60):
    ok, output, _ = ec.run_tests(ws, timeout)
    ran = 0
    marker = "Ran "
    for line in output.splitlines():
        if line.startswith(marker) and " test" in line:
            try:
                ran = int(line[len(marker):].split()[0])
            except (ValueError, IndexError):
                ran = 0
    return bool(ok and ran > 0), ran, output


def grade_task(task, workspace, fixture, tasks_dir=None, timeout=120):
    tasks_root = Path(tasks_dir) if tasks_dir else TASKS_DIR
    task_dir = tasks_root / task
    hidden_test = task_dir / "hidden" / "test_hidden.py"
    workspace = Path(workspace)
    fixture = Path(fixture) if fixture else task_dir / "fixture"
    if not hidden_test.is_file():
        raise FileNotFoundError("hidden test missing: %s" % hidden_test)
    if not workspace.is_dir():
        return {
            "task": task, "completed": False, "score": 0.0,
            "criteria": {"workspace_exists": False}, "passed": 0, "total": 1,
            "notes": "workspace does not exist",
        }
    if not fixture.is_dir():
        raise FileNotFoundError("fixture missing: %s" % fixture)

    expected = expected_hidden_names(hidden_test)
    criteria = {}
    notes = []
    scratch = Path(tempfile.mkdtemp(prefix="apex-grade-"))
    try:
        candidate = scratch / "candidate"
        _copy_candidate(workspace, candidate)

        own_ok, own_ran, _ = _suite_outcome(candidate, timeout=timeout)
        criteria["own_suite_passes"] = bool(own_ok)
        if own_ran == 0:
            notes.append("candidate suite ran 0 tests")

        pristine = scratch / "pristine-tests"
        _copy_candidate(workspace, pristine)
        if (pristine / "tests").exists() or (pristine / "tests").is_symlink():
            _rmtree(pristine / "tests")
        if (fixture / "tests").is_dir():
            shutil.copytree(str(fixture / "tests"), str(pristine / "tests"))
        pristine_ok, pristine_ran, _ = _suite_outcome(pristine, timeout=timeout)
        criteria["pristine_suite_passes"] = bool(pristine_ok and pristine_ran > 0)
        if pristine_ran == 0:
            notes.append("pristine suite ran 0 tests")

        results = ec.run_hidden_tests(candidate, hidden_test, timeout)
        if not results:
            notes.append("hidden tests produced no parseable result")
        for method in expected:
            key = "hidden_" + method[5:]
            criteria[key] = bool(results.get(method, False))
        if len([k for k in criteria if k.startswith("hidden_")]) == 0:
            criteria["hidden_tests_present"] = False
    finally:
        _rmtree(scratch)

    total = len(criteria)
    passed = sum(1 for value in criteria.values() if value)
    return {
        "task": task,
        "completed": bool(total > 0 and passed == total),
        "score": round(passed / total, 4) if total else 0.0,
        "criteria": criteria,
        "passed": passed,
        "total": total,
        "notes": "; ".join(notes),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--fixture", default=None)
    parser.add_argument("--tasks-dir", default=None)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args(argv)
    result = grade_task(args.task, args.workspace, args.fixture, args.tasks_dir, args.timeout)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
