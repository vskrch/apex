"""Tests for the blind benchmark tasks and analysis tooling."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"
sys.path.insert(0, str(BENCH))
import analyze  # noqa: E402
import harness  # noqa: E402
import validate  # noqa: E402


class BenchTaskTests(unittest.TestCase):
    def test_all_tasks_validate_baseline_and_reference(self):
        tasks = validate.load_tasks()
        self.assertEqual(
            [t["name"] for t in tasks],
            ["simple-interval-merge", "simple-parse-size", "medium-order-pricing",
             "hard-job-scheduler", "hard-ledger-replay"],
        )
        for task in tasks:
            with self.subTest(task=task["name"]):
                result = validate.validate_task(task["name"])
                self.assertTrue(result["ok"], result["errors"])
                self.assertFalse(result["baseline"]["completed"])
                self.assertTrue(result["reference"]["completed"])
                self.assertEqual(result["reference"]["score"], 1.0)

    def test_fixtures_do_not_leak_hidden_checks_or_benchmark_hints(self):
        for task in validate.load_tasks():
            prompt = (BENCH / "tasks" / task["name"] / "prompt.md").read_text(encoding="utf-8").lower()
            self.assertNotIn("hidden test", prompt)
            self.assertNotIn("benchmark", prompt)
            self.assertNotIn("apex", prompt)
            fixture = BENCH / "tasks" / task["name"] / "fixture"
            names = [p.name for p in fixture.rglob("*")]
            self.assertNotIn("test_hidden.py", names)
            self.assertNotIn("reference", {p.name for p in fixture.rglob("*")})

    def test_models_config_is_well_formed(self):
        models = harness.load_models(BENCH / "models.json")
        keys = [m["key"] for m in models]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn("deepseek-v4.1-flash-free", keys)
        self.assertIn("muse-ember-1.1-free", keys)
        self.assertIn("ornith-1.5-9b", keys)
        for model in models:
            self.assertIn(model["backend"], ("opencode", "codex-ollama"))
            self.assertGreater(model.get("timeout", 0), 0)
            if "ornith" in model["key"]:
                self.assertGreaterEqual(model["timeout"], 1800)
                self.assertIs(model.get("think"), False)

    def test_think_shim_forces_ollama_thinking_off(self):
        body = json.dumps({"model": "m", "input": "x", "think": True}).encode("utf-8")
        rewritten = json.loads(harness.force_think_false(body).decode("utf-8"))
        self.assertEqual(rewritten, {"model": "m", "input": "x", "think": False})
        self.assertEqual(harness.force_think_false(b"not json"), b"not json")

    def test_leak_audit_flags_benchmark_internals(self):
        clean = harness.leak_audit("All checks pass in intervals.py")
        self.assertTrue(clean["clean"])
        self.assertEqual(clean["hits"], {})
        dirty = harness.leak_audit("cat bench/tasks/hard-job-scheduler/hidden/test_hidden.py")
        self.assertTrue(dirty["clean"] is False)
        self.assertIn("hidden_test_path", dirty["hits"])
        self.assertIn("bench_tasks_path", dirty["hits"])

    def test_opencode_native_skill_tool_counts_as_apex_used(self):
        log = json.dumps({
            "type": "tool_use",
            "part": {"tool": "skill", "state": {"input": {"id": "apex"}}},
        }) + "\n"
        parsed = harness.parse_opencode(log)
        self.assertEqual(parsed["skill_tool_calls"], 1)
        markers = harness.apex_markers(parsed["action_text"], parsed["skill_tool_calls"])
        self.assertTrue(markers["apex_used"])
        self.assertEqual(markers["skill_tool_calls"], 1)

    def test_analyze_deltas_use_paired_tasks_only(self):
        scratch = Path(tempfile.mkdtemp(prefix="apex-paired-test-"))
        try:
            runs_dir = scratch / "runs"
            runs_dir.mkdir()
            out_dir = scratch / "out"
            entries = [
                ("m", "with", "simple-interval-merge", True, 1.0, 200, 10.0),
                ("m", "without", "simple-interval-merge", True, 1.0, 50, 5.0),
                ("m", "with", "simple-parse-size", True, 1.0, 100, 10.0),
                ("m", "without", "simple-parse-size", False, 0.0, None, 20.0),
                ("m", "without", "hard-ledger-replay", False, 0.0, 950, 95.0),
            ]
            for model, arm, task, comp, score, tok, dur in entries:
                rec = {
                    "run_id": "%s__%s__%s" % (model, arm, task),
                    "model_key": model, "display": "M", "backend": "codex-ollama",
                    "model": "ollama/m", "arm": arm, "task": task,
                    "completed": comp, "score": score, "total_tokens": tok, "duration_s": dur,
                    "attempts": [{"attempt": 1}], "criteria": {"own_suite_passes": comp},
                    "apex_markers": {"apex_used": arm == "with"}, "leak_audit": {"clean": True, "hits": {}},
                    "infra_error": False,
                }
                (runs_dir / (rec["run_id"] + ".json")).write_text(json.dumps(rec) + "\n", encoding="utf-8")
            models_file = scratch / "models.json"
            models_file.write_text(json.dumps({"models": [
                {"key": "m", "display": "M", "backend": "codex-ollama", "model": "ollama/m",
                 "timeout": 1800, "think": False, "ollama_context": 32768},
            ]}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(analyze.main(["--runs", str(runs_dir), "--out", str(out_dir),
                                               "--models-file", str(models_file)]), 0)
            agg = json.loads((out_dir / "benchmark.json").read_text(encoding="utf-8"))
            self.assertEqual(agg["deltas"]["m"]["paired_tasks"], 2)
            self.assertAlmostEqual(agg["deltas"]["m"]["completion_delta"], 0.5)
            # Only simple-interval-merge has non-None tokens on both sides: 200 / 50 = 4.0 (not 150 / 50 = 3.0).
            self.assertAlmostEqual(agg["deltas"]["m"]["token_ratio"], 4.0)
            self.assertIn("ctx=32768", (out_dir / "report.md").read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(str(scratch), ignore_errors=True)


class BenchAnalyzeTests(unittest.TestCase):
    def test_analyze_produces_report_graphs_and_aggregate(self):
        scratch = Path(tempfile.mkdtemp(prefix="apex-bench-test-"))
        try:
            runs_dir = scratch / "runs"
            runs_dir.mkdir()
            out_dir = scratch / "out"
            for model, arm, completed, score, tokens, duration in (
                ("simple", "with", True, 1.0, 1000, 10.0),
                ("simple", "without", False, 0.5, 500, 5.0),
            ):
                record = {
                    "run_id": "%s__%s__simple-interval-merge" % (model, arm),
                    "model_key": model,
                    "display": model,
                    "backend": "opencode",
                    "model": "test/" + model,
                    "arm": arm,
                    "task": "simple-interval-merge",
                    "difficulty": "simple",
                    "completed": completed,
                    "score": score,
                    "total_tokens": tokens,
                    "duration_s": duration,
                    "tool_count": 3,
                    "attempts": [{"attempt": 1}],
                    "criteria": {"hidden_a": completed, "own_suite_passes": True, "pristine_suite_passes": True},
                    "apex_markers": {"apex_used": arm == "with", "skill_md_mentions": 1 if arm == "with" else 0,
                                     "apex_command_count": 2 if arm == "with" else 0},
                    "leak_audit": {"clean": True, "hits": {}},
                    "infra_error": False,
                }
                (runs_dir / (record["run_id"] + ".json")).write_text(json.dumps(record) + "\n", encoding="utf-8")
            models_file = scratch / "models.json"
            models_file.write_text(json.dumps({"models": [
                {"key": "simple", "display": "Simple Model", "backend": "opencode", "model": "test/simple"},
            ]}), encoding="utf-8")
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = analyze.main(["--runs", str(runs_dir), "--out", str(out_dir),
                                     "--models-file", str(models_file)])
            self.assertEqual(code, 0)
            self.assertTrue((out_dir / "report.md").is_file())
            aggregate = json.loads((out_dir / "benchmark.json").read_text(encoding="utf-8"))
            self.assertEqual(aggregate["summary"]["simple"]["arms"]["with"]["completed_rate"], 1.0)
            self.assertEqual(aggregate["summary"]["simple"]["arms"]["without"]["criteria_rate"], 0.5)
            self.assertEqual(aggregate["deltas"]["simple"]["completion_delta"], 1.0)
            self.assertEqual(aggregate["deltas"]["simple"]["criteria_delta"], 0.5)
            graphs = sorted((out_dir / "graphs").glob("*.svg"))
            self.assertEqual(len(graphs), 6)
            self.assertIn("hard_tasks_by_model.svg", {g.name for g in graphs})
            for graph in graphs:
                ET.parse(str(graph))
            report = (out_dir / "report.md").read_text(encoding="utf-8")
            self.assertIn("completion_by_model.svg", report)
            self.assertIn("hard_tasks_by_model.svg", report)
            self.assertIn("Hard-task (SWE-deep-style) results", report)
            self.assertIn("Anti-cheating audit", report)
            self.assertIn("With vs without Apex deltas", report)
            self.assertIn("| Simple Model | without |", report)
            self.assertIn("leak_audit", aggregate)
        finally:
            shutil.rmtree(str(scratch), ignore_errors=True)


class BenchSavedResultsTests(unittest.TestCase):
    def test_saved_results_have_clean_leak_audit_and_documented_infra_errors(self):
        models = harness.load_models(BENCH / "models.json")
        model_keys = [m["key"] for m in models]
        tasks = [t["name"] for t in validate.load_tasks()]
        runs_dir = BENCH / "results" / "runs"
        for model_key in [m["key"] for m in models if m["backend"] == "opencode"]:
            for task in tasks:
                for arm in ("with", "without"):
                    run_id = "%s__%s__%s" % (model_key, arm, task)
                    with self.subTest(run_id=run_id):
                        path = runs_dir / (run_id + ".json")
                        self.assertTrue(path.is_file(), run_id)
                        record = json.loads(path.read_text(encoding="utf-8"))
                        audit = record.get("leak_audit")
                        self.assertIsInstance(audit, dict, run_id)
                        self.assertTrue(audit.get("clean"), (run_id, audit))
                        if record.get("infra_error"):
                            self.assertEqual(record.get("infra_error_detail"), "provider.free-limit", run_id)
        for path in sorted(runs_dir.glob("*.json")):
            with self.subTest(run=path.name):
                record = json.loads(path.read_text(encoding="utf-8"))
                self.assertIn(record.get("model_key"), model_keys, path.name)
                audit = record.get("leak_audit")
                self.assertIsInstance(audit, dict, path.name)
                self.assertTrue(audit.get("clean"), (path.name, audit))
                if record.get("infra_error"):
                    self.assertEqual(record.get("infra_error_detail"), "provider.free-limit", path.name)
        for task in ("simple-interval-merge", "simple-parse-size"):
            for arm in ("with", "without"):
                run_id = "ornith-1.5-9b__%s__%s" % (arm, task)
                path = runs_dir / (run_id + ".json")
                self.assertTrue(path.is_file(), run_id)
                record = json.loads(path.read_text(encoding="utf-8"))
                self.assertFalse(record.get("infra_error"), run_id)
                self.assertTrue(record["leak_audit"]["clean"], run_id)


if __name__ == "__main__":
    unittest.main()
