"""Executable checks for the promises made in README.md.

Each rule, CLI command, discovery ecosystem and gate claim in the README is
exercised through the real command line in throwaway git repositories.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APEX = ROOT / "skills" / "apex" / "scripts" / "apex"

AWS_KEY = "AKIA" + "ABCDEFGH12345678"
GH_TOKEN = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
MUTATION = "APEX-" + "MUTATION"


def clean_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    })
    return env


class MiniRepo:
    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="apex-promise-")
        self.path = Path(os.path.realpath(self.tmp))
        self.env = clean_env()
        self.git("init", "-q", "-b", "main")
        self.write("README.md", "# demo\n")
        self.commit("init")

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *args):
        proc = subprocess.run(["git"] + list(args), cwd=str(self.path), env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        if proc.returncode != 0:
            raise AssertionError("git %s failed: %s" % (" ".join(args), proc.stderr))
        return proc.stdout

    def write(self, rel, text):
        target = self.path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def write_bytes(self, rel, data):
        target = self.path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def write_config(self, data):
        self.write(".apex/config.json", json.dumps(data) + "\n")

    def remove(self, rel):
        (self.path / rel).unlink()

    def commit(self, message="commit"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def apex(self, *args, timeout=120):
        proc = subprocess.run([sys.executable, str(APEX)] + list(args), cwd=str(self.path), env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                              timeout=timeout)
        return proc


def contract_text(mode="Lightweight", rows=None, exceptions="- None."):
    rows = rows or [("AC1", "it works", "`echo ok`", "must", "TODO", "")]
    body = "\n".join("| %s |" % " | ".join(r) for r in rows)
    return ("# Done Contract\n\nTask: demo\nMode: %s\nSource: test\nBase: \nScope: \n\n"
            "| ID | Criterion | Oracle | Req | Status | Evidence |\n|----|----|----|----|----|----|\n%s\n\n"
            "## Ambiguities\n\n- None found.\n\n## Exceptions\n\n%s\n\n## Notes\n" % (mode, body, exceptions))


class PromiseTests(unittest.TestCase):
    def repo(self):
        repo = MiniRepo()
        self.addCleanup(repo.close)
        return repo

    # ------------------------------------------------------------ CLI surface

    def test_documented_cli_commands_and_help(self):
        commands = ["status", "discover", "verify", "contract", "run", "flaky", "diff",
                    "secrets", "evidence", "check", "review-brief", "review-record",
                    "review-run", "oracle", "map", "mutate", "search",
                    "route", "quality", "learn", "heal"]
        repo = self.repo()
        top = repo.apex("--help")
        self.assertEqual(top.returncode, 0, top.stderr)
        for cmd in commands:
            self.assertIn(cmd, top.stdout)
            proc = repo.apex(cmd, "--help")
            self.assertEqual(proc.returncode, 0, (cmd, proc.stderr))
        self.assertEqual(repo.apex("contract", "init", "--help").returncode, 0)

    # ------------------------------------------------------------ diff rules

    def test_documented_diff_rules_matrix(self):
        def check_rule(rule, severity, path, setup, args=()):
            repo = self.repo()
            setup(repo)
            proc = repo.apex("diff", "--no-record", "--json", *args)
            self.assertIn(proc.returncode, (0, 1), (rule, proc.stderr))
            found = {(f["severity"], f["rule"], f["path"]) for f in json.loads(proc.stdout)["findings"]}
            self.assertIn((severity, rule, path), found, (rule, found))

        def base_then(rel, old, new, extra=None):
            def setup(repo):
                repo.write(rel, old)
                if extra:
                    extra(repo)
                repo.commit("base")
                repo.write(rel, new)
            return setup

        check_rule("scope", "BLOCK", "outside.txt",
                   lambda r: r.write("outside.txt", "x\n"), ("--scope", "src/**"))

        def protected(r):
            r.write_config({"version": 1, "protected": ["secret/**"]})
            r.commit("config")
            r.write("secret/a.txt", "x\n")
        check_rule("protected", "BLOCK", "secret/a.txt", protected)

        def oracle_tampered(r):
            r.write("tests/test_o.py", "def test_o(): assert 1 == 1\n")
            r.commit("oracle")
            assert r.apex("oracle", "lock", "--files", "tests/test_o.py").returncode == 0
            r.write("tests/test_o.py", "def test_o(): assert 1 == 2\n")
        check_rule("oracle-tampered", "BLOCK", "tests/test_o.py", oracle_tampered)

        def deleted_test(r):
            r.write("tests/test_a.py", "def test_a():\n    assert 1\n")
            r.commit("test")
            r.remove("tests/test_a.py")
        check_rule("deleted-test", "BLOCK", "tests/test_a.py", deleted_test)

        def deleted_file(r):
            r.write("old.txt", "x\n")
            r.commit("old")
            r.remove("old.txt")
        check_rule("deleted-file", "WARN", "old.txt", deleted_file)

        check_rule("assert-removed", "BLOCK", "tests/test_a.py",
                   base_then("tests/test_a.py", "def test_a():\n    assert a == 1\n    assert b == 2\n",
                             "def test_a():\n    assert a == 1\n"))
        check_rule("assertion-changed", "WARN", "tests/test_a.py",
                   base_then("tests/test_a.py", "def test_a():\n    assert a == 1\n",
                             "def test_a():\n    assert a == 2\n"))
        check_rule("skip-added", "BLOCK", "tests/a.test.js",
                   lambda r: r.write("tests/a.test.js", "test.skip('x', () => {});\n"))
        check_rule("retry-added", "BLOCK", "tests/test_a.py",
                   lambda r: r.write("tests/test_a.py", "@Retry\ndef test_a():\n    pass\n"))
        check_rule("suppress-added", "BLOCK", "src/a.py",
                   lambda r: r.write("src/a.py", "x = 1  # noqa\n"))
        check_rule("sleep-added", "BLOCK", "tests/test_a.py",
                   lambda r: r.write("tests/test_a.py", "time.sleep(1)\n"))
        check_rule("tautology-added", "BLOCK", "tests/test_a.py",
                   lambda r: r.write("tests/test_a.py", "def test_a():\n    assert True\n"))
        check_rule("test-config-weakened", "BLOCK", "jest.config.js",
                   lambda r: r.write("jest.config.js", "module.exports = { testPathIgnorePatterns: ['x'] };\n"))
        check_rule("secret", "BLOCK", "src/a.py",
                   lambda r: r.write("src/a.py", "key = '%s'\n" % AWS_KEY))
        check_rule("debug-left", "BLOCK", "src/a.py",
                   lambda r: r.write("src/a.py", "debugger;\n"))
        check_rule("print-added", "WARN", "src/a.py",
                   lambda r: r.write("src/a.py", "print(1)\n"))

        def mutation(r):
            r.write("src/a.py", "x = '%s'\n" % MUTATION)
        check_rule("mutation-left", "BLOCK", "src/a.py", mutation)

        def config_weakened(r):
            r.write_config({"version": 1, "protected": ["**/.env*"]})
            r.commit("config")
            r.write_config({"version": 1, "protected": []})
        check_rule("config-weakened", "BLOCK", ".apex/config.json", config_weakened)
        check_rule("dependency-changed", "WARN", "package.json",
                   lambda r: r.write("package.json", "{}\n"))
        check_rule("ignore-changed", "WARN", ".gitignore",
                   lambda r: r.write(".gitignore", "*.log\n"))
        check_rule("binary-added", "WARN", "data.bin",
                   lambda r: r.write_bytes("data.bin", b"\0\1"))
        check_rule("symlink-added", "WARN", "inside_link",
                   lambda r: os.symlink("README.md", str(r.path / "inside_link")))
        check_rule("symlink-escape", "BLOCK", "escape_link",
                   lambda r: os.symlink("../outside.txt", str(r.path / "escape_link")))
        check_rule("format-only", "WARN", "src/a.py",
                   base_then("src/a.py", "x = 1\n", "x =  1\n"))
        check_rule("unscanned", "WARN", "tests/test_bin.py",
                   lambda r: r.write_bytes("tests/test_bin.py", b"\0\1"))

    # ------------------------------------------------------------ discovery

    def test_documented_discovery_matrix(self):
        scenarios = [
            ("package.json", {"package.json": json.dumps({"scripts": {"test": "jest"}}), "pnpm-lock.yaml": ""},
             "pnpm run test"),
            ("Makefile", {"Makefile": "test:\n\techo\n"}, "make test"),
            ("pytest", {"pyproject.toml": "[tool.pytest.ini_options]\n"}, "python3 -m pytest -q"),
            ("unittest", {"tests/test_a.py": "x = 1\n"}, "python3 -m unittest discover -s tests"),
            ("maven", {"pom.xml": "<project/>\n"}, "mvn -q test"),
            ("gradle", {"build.gradle": "x\n", "gradlew": ""}, "./gradlew test"),
            ("go", {"go.mod": "module x\n"}, "go test ./..."),
            ("rust", {"Cargo.toml": "[package]\n"}, "cargo test"),
            ("ruby", {"Gemfile": "gem 'rspec'\n", ".rspec": "--format doc\n"}, "bundle exec rspec"),
            ("php", {"phpunit.xml": "<phpunit/>\n"}, "vendor/bin/phpunit"),
            ("swift", {"Package.swift": "// swift\n"}, "swift test"),
            ("elixir", {"mix.exs": "defmodule X do end\n"}, "mix test"),
            ("bazel", {"BUILD.bazel": "", "MODULE.bazel": ""}, "bazel test //..."),
            ("dotnet", {"app.csproj": "<Project/>\n"}, "dotnet test"),
            ("uv", {"pyproject.toml": "[tool.pytest.ini_options]\n", "uv.lock": ""}, "uv run pytest -q"),
        ]
        for name, files, expected in scenarios:
            with self.subTest(name):
                repo = self.repo()
                for rel, text in files.items():
                    repo.write(rel, text)
                proc = repo.apex("discover")
                self.assertEqual(proc.returncode, 0, proc.stderr)
                data = json.loads(proc.stdout)
                self.assertEqual(data["commands"]["test"]["run"], expected)
        repo = self.repo()
        repo.write("package.json", json.dumps({"scripts": {"format": "prettier --write ."}}))
        self.assertNotIn("format_check", json.loads(repo.apex("discover").stdout)["commands"])

    # ------------------------------------------------------------ gates and flow

    def test_nested_projects_need_coverage_confirmation(self):
        repo = self.repo()
        repo.write("apps/web/package.json", "{}")
        repo.write("apps/api/tests/test_orders.py", "")
        repo.write("package.json", '{"scripts":{"test":"node --test"}}')
        result = repo.apex("discover")
        self.assertEqual(json.loads(result.stdout)["commands"]["test"]["run"], "npm test")
        self.assertIn("apps/web", result.stderr)
        self.assertIn("apps/api", result.stderr)

    def test_empty_and_skipped_runner_summaries(self):
        repo = self.repo()
        for summary, expected in (
            ("ℹ tests 0\nℹ suites 0\nℹ pass 0\nℹ fail 0", 1),
            ("# tests 0\n# suites 0\n# pass 0\n# fail 0", 1),
            ("# tests 2\n# suites 0\n# pass 0\n# fail 0\n# skipped 2", 1),
            ("Ran 2 tests in 0.001s\n\nOK (skipped=2)", 1),
            ("2 skipped in 0.02s", 1),
            ("2 skipped, 1 warning in 0.04s", 1),
            ("1..0 # SKIP no tests", 1),
            ("TAP version 13\n1..2\nok 1 # SKIP\nok 2 # skip later", 1),
            ("TAP version 13\n1..2\nok 1 # SKIP\nok 2 - genuine pass", 0),
            ("Tests: 2 skipped, 2 total", 1),
            ("ℹ tests 2\nℹ suites 0\nℹ pass 1\nℹ fail 0\nℹ skipped 1", 0),
            ("Ran 2 tests in 0.001s\n\nOK (skipped=1)", 0),
            ("1 passed, 2 skipped in 0.02s", 0),
            ("Tests: 2 skipped, 1 passed, 3 total", 0),
            ("build successful, 0 warnings", 0),
        ):
            with self.subTest(summary=summary):
                proc = repo.apex("run", "--", sys.executable, "-c", "print(%r)" % summary)
                self.assertEqual(proc.returncode, expected, proc.stdout)
        repo.write_config({"commands": {"test": {"run": "echo '# tests 0'"}}})
        self.assertEqual(repo.apex("verify", "test").returncode, 1)

    def test_evidence_gate_matrix(self):
        # stale evidence
        repo = self.repo()
        repo.apex("run", "--", "echo", "ok")
        repo.write(".apex/work/contract.md", contract_text(rows=[("AC1", "works", "`echo ok`", "must", "PASS", "E1")]))
        self.assertEqual(repo.apex("evidence").returncode, 0)
        repo.write("src.txt", "changed\n")
        self.assertIn("is stale", repo.apex("evidence").stdout)

        # zero tests
        repo = self.repo()
        proc = repo.apex("run", "--", sys.executable, "-c", "print('Ran 0 tests in 0.001s')")
        self.assertEqual(proc.returncode, 1)
        self.assertIs(repo.apex("status", "--json").returncode, 0)

        # manual-only must in Standard
        repo = self.repo()
        repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=[
            ("AC1", "works", "manual check", "must", "PASS", "manual:looked")]))
        self.assertIn("manual or review evidence cannot prove", repo.apex("evidence").stdout)

        # wrong oracle
        repo = self.repo()
        repo.apex("run", "--", "echo", "ok")
        repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "`make test`", "must", "PASS", "E1")]))
        self.assertIn("matches no cited command", repo.apex("evidence").stdout)

        # no must rows and contract-free check
        repo = self.repo()
        repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "manual check", "should", "TODO", "")]))
        self.assertIn("no must rows", repo.apex("evidence").stdout)
        repo = self.repo()
        self.assertEqual(repo.apex("check").returncode, 2)
        self.assertEqual(repo.apex("check", "--diff-only", "--no-record").returncode, 0)

    def test_rigorous_end_to_end_flow_and_negative_checks(self):
        repo = self.repo()
        repo.write("src/app.py", "def add(a, b):\n    return a + b\n")
        repo.write("tests/test_app.py",
                   "import unittest\nfrom src.app import add\n"
                   "class T(unittest.TestCase):\n"
                   "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n")
        repo.commit("app")
        self.assertEqual(repo.apex("discover", "--write").returncode, 0)
        self.assertEqual(repo.apex("verify", "test").returncode, 0)
        self.assertEqual(repo.apex("contract", "init", "--mode", "Rigorous", "--task", "add",
                                   "--scope", "src/**,tests/**").returncode, 0)
        self.assertEqual(repo.apex("run", "--label", "AC1", "--", "python3", "-m", "unittest",
                                   "discover", "-s", "tests").returncode, 0)
        self.assertEqual(repo.apex("diff").returncode, 0)
        entries = [json.loads(line) for line in
                   (repo.path / ".apex/work/evidence.jsonl").read_text().splitlines() if line.strip()]
        e_run = [e["id"] for e in entries if e["kind"] == "run"][-1]
        e_diff = [e["id"] for e in entries if e["kind"] == "diff"][-1]
        contract = repo.path / ".apex/work/contract.md"
        text = contract.read_text()
        text = text.replace("| AC1 | <observable behaviour, pass/fail> | `<command>` | must | TODO | |",
                            "| AC1 | add(2,3)=5 | `python3 -m unittest discover -s tests` | must | PASS | %s |" % e_run)
        text = text.replace("| Q1 | Existing checks still pass | `<suite command>` | must | TODO | |",
                            "| Q1 | Existing checks pass | `python3 -m unittest discover -s tests` | must | PASS | %s |" % e_run)
        text = text.replace("| Q2 | Diff is in scope, keeps every check, adds no secrets or fixed sleeps | `apex diff` | must | TODO | |",
                            "| Q2 | Diff clean | `apex diff` | must | PASS | %s |" % e_diff)
        contract.write_text(text)
        self.assertEqual(repo.apex("evidence").returncode, 1)
        self.assertIn("no fresh passing review entry", repo.apex("evidence").stdout)
        self.assertEqual(repo.apex("review-brief").returncode, 0)
        brief = (repo.path / ".apex/work/review-brief.md").read_text()
        snapshot = [ln.split()[1] for ln in brief.splitlines() if ln.startswith("Snapshot: ")][0]
        verdict = repo.write(".apex/work/verdict.md",
                             "Snapshot: %s\nVerdict: APPROVE\nCriteria: all met\nBlocking:\n- none\n" % snapshot)
        self.assertEqual(repo.apex("review-record", "--reviewer", "test", "--file", str(verdict)).returncode, 0)
        self.assertEqual(repo.apex("evidence").returncode, 0)
        self.assertEqual(repo.apex("check").returncode, 0)
        status = json.loads(repo.apex("status", "--json").stdout)
        self.assertEqual((status["contract"]["must_passed"], status["review"]["verdict"]), (3, "APPROVE"))

        # Negative: fixed sleep and leaked secret are blocked without echoing the secret.
        repo.write("tests/test_sleep.py", "time.sleep(1)\n")
        bad = repo.apex("diff", "--no-record")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("sleep-added", bad.stdout)
        repo.remove("tests/test_sleep.py")
        repo.write("src/leak.py", "token = '%s'\n" % GH_TOKEN)
        sec = repo.apex("secrets")
        self.assertEqual(sec.returncode, 1)
        self.assertIn("src/leak.py:1", sec.stdout)
        self.assertNotIn(GH_TOKEN, sec.stdout)

    def test_secret_redaction_and_owner_only_evidence_files(self):
        repo = self.repo()
        proc = repo.apex("run", "--", "echo", AWS_KEY)
        self.assertEqual(proc.returncode, 0)
        self.assertNotIn(AWS_KEY, proc.stdout)
        self.assertIn("<REDACTED>", proc.stdout)
        evidence_path = repo.path / ".apex/work/evidence.jsonl"
        log_path = repo.path / ".apex/work/logs/E1.log"
        for path in (evidence_path, log_path):
            self.assertNotIn(AWS_KEY, path.read_text())
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
