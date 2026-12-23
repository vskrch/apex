"""Tests for skills/apex/scripts/apex, driven through its command line.

Every test builds a throwaway git repository and runs `apex` as a subprocess. The
user's git configuration is never read or written.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import signal
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APEX = ROOT / "skills" / "apex" / "scripts" / "apex"

# Fake credentials are assembled at runtime so this file holds no contiguous secret.
AWS_KEY = "AKIA" + "ABCDEFGH12345678"
GH_TOKEN = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
KEY_HEADER = "-----BEGIN RSA " + "PRIVATE KEY-----"
PASSWORD_VALUE = "hunter2" + "Zebra99"
MUTATION = "APEX-" + "MUTATION"

FINDING_RE = re.compile(r"^(BLOCK|WARN)\s+(\S+)\s+(\S+)\s+(.*)$")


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


class Repo:
    def __init__(self, path, init=True):
        self.path = Path(path)
        self.env = clean_env()
        if init:
            self.git("init", "-q", "-b", "main")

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

    def read(self, rel):
        return (self.path / rel).read_text(encoding="utf-8")

    def write_bytes(self, rel, data):
        target = self.path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def remove(self, rel):
        (self.path / rel).unlink()

    def commit(self, message="commit"):
        self.git("add", "-A")
        # Detached Git maintenance can race object-store snapshots in these temporary repos.
        self.git("-c", "maintenance.auto=false", "commit", "-q", "-m", message)

    def apex(self, *args, cwd=None, timeout=120, env=None):
        proc = subprocess.run([sys.executable, str(APEX)] + list(args), cwd=str(cwd or self.path),
                              env=dict(self.env, **(env or {})),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                              timeout=timeout)
        return proc

    def evidence(self):
        path = self.path / ".apex" / "work" / "evidence.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def config(self):
        return json.loads(self.read(".apex/config.json"))

    def verified_state(self):
        path = self.path / ".apex" / "work" / "verified.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def write_config(self, data):
        self.write(".apex/config.json", json.dumps(data, indent=2) + "\n")


def contract_text(mode="Lightweight", rows=None, exceptions="- None.", scope="", base="", notes=""):
    rows = rows if rows is not None else [("AC1", "it works", "`echo ok`", "must", "TODO", "")]
    body = "\n".join("| %s |" % " | ".join(r) for r in rows)
    return ("# Done Contract\n\nTask: demo\nMode: %s\nSource: test\nBase: %s\nScope: %s\n\n"
            "| ID | Criterion | Oracle | Req | Status | Evidence |\n|----|----|----|----|----|----|\n%s\n\n"
            "## Ambiguities\n\n- None found.\n\n## Exceptions\n\n%s\n\n## Notes\n%s\n"
            % (mode, base, scope, body, exceptions, notes))


def findings(proc):
    return [m.groups() for m in (FINDING_RE.match(line) for line in proc.stdout.splitlines()) if m]


class ApexCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Repo(os.path.realpath(self._tmp.name))
        self.repo.write("README.md", "# demo\n")
        self.repo.commit("init")

    def diff(self, *args):
        return self.repo.apex("diff", "--no-record", "--json", *args)

    def diff_findings(self, *args):
        proc = self.diff(*args)
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        return json.loads(proc.stdout)["findings"]

    def flagged_lines(self, rel, lines, rule):
        """Write lines to rel (new file), diff, return the 1-based line numbers flagged for rule."""
        self.repo.write(rel, "\n".join(lines) + "\n")
        try:
            found = self.diff_findings("--only", rule)
        finally:
            self.repo.remove(rel)
        return {f["line"] for f in found if f["rule"] == rule and f["path"] == rel}

    def table_check(self, rel, table, rule):
        lines = [text for text, _ in table]
        expected = {i + 1 for i, (_, flag) in enumerate(table) if flag}
        self.assertEqual(self.flagged_lines(rel, lines, rule), expected)


# ------------------------------------------------------------------ environment and errors

class EnvironmentTests(unittest.TestCase):
    def test_outside_a_git_repo_exits_2_with_a_clear_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Repo(tmp, init=False)
            for args in (["status"], ["discover"], ["run", "--", "echo", "x"], ["diff"]):
                proc = repo.apex(*args)
                self.assertEqual(proc.returncode, 2, args)
                self.assertIn("not inside a git work tree", proc.stderr)

    def test_run_without_command_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Repo(tmp)
            proc = repo.apex("run")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("no command given", proc.stderr)
            missing_separator = repo.apex("run", "--expect-fail", "python3", "-m", "unittest")
            self.assertEqual(missing_separator.returncode, 2)
            self.assertIn("-- python3 -m unittest", missing_separator.stderr)

    def test_unknown_subcommand_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(Repo(tmp).apex("nonsense").returncode, 2)


# ------------------------------------------------------------------ discover

class DiscoverTests(ApexCase):
    def discover(self):
        proc = self.repo.apex("discover")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_discover_prints_json_and_writes_nothing_without_write(self):
        found = self.discover()
        self.assertEqual(found["version"], 1)
        self.assertFalse((self.repo.path / ".apex").exists())

    def test_default_test_globs_and_protected_proposal(self):
        self.repo.write(".github/workflows/ci.yml", "name: ci\n")
        self.repo.write(".gitlab-ci.yml", "x: 1\n")
        found = self.discover()
        self.assertIn("**/test_*.py", found["test_globs"])
        self.assertIn("**/cypress/**", found["test_globs"])
        self.assertEqual(found["protected"], [".github/workflows/ci.yml", ".gitlab-ci.yml", "**/.env", "**/.env.*",
                                              "!**/.env.example", "!**/.env.sample", "!**/.env.template"])
        self.assertEqual(found["ci"], [".github/workflows/ci.yml", ".gitlab-ci.yml"])

    def test_npm_scripts_with_each_lockfile(self):
        scripts = {"test": "jest", "lint": "eslint .", "build": "tsc", "tsc": "tsc --noEmit",
                   "format:check": "prettier --check .", "test:e2e": "playwright test"}
        self.repo.write("package.json", json.dumps({"scripts": scripts}))
        cmds = self.discover()["commands"]
        self.assertEqual(cmds["test"]["run"], "npm test")
        self.assertEqual(cmds["lint"]["run"], "npm run lint")
        self.assertEqual(cmds["typecheck"]["run"], "npm run tsc")
        self.assertEqual(cmds["format_check"]["run"], "npm run format:check")
        self.assertEqual(cmds["e2e"]["run"], "npm run test:e2e")
        self.assertEqual(cmds["test"]["source"], "package.json scripts.test")
        self.assertIs(cmds["test"]["verified"], False)
        for lock, expected in (("pnpm-lock.yaml", "pnpm run test"), ("yarn.lock", "yarn test"),
                               ("bun.lockb", "bun run test"), ("bun.lock", "bun run test")):
            for other in ("pnpm-lock.yaml", "yarn.lock", "bun.lockb", "bun.lock"):
                if (self.repo.path / other).exists():
                    self.repo.remove(other)
            self.repo.write(lock, "")
            self.assertEqual(self.discover()["commands"]["test"]["run"], expected, lock)

    def test_package_json_prefers_format_check_and_typecheck_spellings(self):
        self.repo.write("package.json", json.dumps({"scripts": {"format": "x", "format:check": "y", "type-check": "z"}}))
        cmds = self.discover()["commands"]
        self.assertEqual(cmds["format_check"]["run"], "npm run format:check")
        self.assertEqual(cmds["typecheck"]["run"], "npm run type-check")

    def test_invalid_package_json_is_ignored(self):
        self.repo.write("package.json", "{not json")
        self.assertEqual(self.discover()["commands"], {})

    def test_makefile_targets(self):
        self.repo.write("Makefile", "VAR := 1\n.PHONY: test\ntest:\n\techo\nlint:\n\techo\nfmt:\n\techo\ncheck:\n\techo\n")
        cmds = self.discover()["commands"]
        self.assertEqual(cmds["test"]["run"], "make test")
        self.assertEqual(cmds["format"]["run"], "make fmt")
        self.assertNotIn("format_check", cmds)
        self.assertEqual(cmds["check"]["run"], "make check")
        self.assertNotIn("VAR", cmds)
        self.assertNotIn("build", cmds)

    def test_pytest_ruff_mypy_from_pyproject(self):
        self.repo.write("pyproject.toml", "[tool.pytest.ini_options]\nx=1\n[tool.ruff]\nline-length=100\n[tool.mypy]\nstrict=true\n")
        found = self.discover()
        self.assertEqual(found["commands"]["test"]["run"], "python3 -m pytest -q")
        self.assertEqual(found["commands"]["test"]["source"], "pyproject.toml [tool.pytest.ini_options]")
        self.assertEqual(found["commands"]["test_one"]["run"], "python3 -m pytest -q {target}")
        self.assertEqual(found["commands"]["test_one"]["source"], "derived from test")
        self.assertEqual(found["commands"]["lint"]["run"], "ruff check .")
        self.assertEqual(found["commands"]["typecheck"]["run"], "mypy .")
        self.assertIn("pytest", found["frameworks"])

    def test_pytest_from_ini_cfg_and_conftest(self):
        for rel, text in (("pytest.ini", "[pytest]\n"), ("setup.cfg", "[tool:pytest]\n"), ("conftest.py", "")):
            with self.subTest(rel):
                self.repo.write(rel, text)
                self.repo.git("add", "-A")
                self.assertEqual(self.discover()["commands"]["test"]["run"], "python3 -m pytest -q")
                self.repo.remove(rel)

    def test_unittest_fallback_uses_first_test_dir(self):
        self.repo.write("tests/test_a.py", "")
        found = self.discover()
        self.assertEqual(found["commands"]["test"]["run"], "python3 -m unittest discover -s tests")
        self.assertNotIn("pytest", found["frameworks"])

    def test_no_python_test_command_without_test_files(self):
        self.repo.write("tests/helper.py", "")
        self.assertNotIn("test", self.discover()["commands"])

    def test_jvm_go_rust(self):
        self.repo.write("pom.xml", "<project/>")
        self.assertEqual(self.discover()["commands"]["test"]["run"], "mvn -q test")
        self.repo.write("mvnw", "")
        self.assertEqual(self.discover()["commands"]["test"]["run"], "./mvnw -q test")
        self.repo.remove("pom.xml")
        self.repo.remove("mvnw")
        self.repo.write("build.gradle.kts", "")
        self.assertEqual(self.discover()["commands"]["test"]["run"], "gradle test")
        self.repo.write("gradlew", "")
        self.assertEqual(self.discover()["commands"]["test"]["run"], "./gradlew test")
        self.repo.remove("build.gradle.kts")
        self.repo.remove("gradlew")
        self.repo.write("go.mod", "module x\n")
        cmds = self.discover()["commands"]
        self.assertEqual((cmds["test"]["run"], cmds["lint"]["run"]), ("go test ./...", "go vet ./..."))
        self.repo.remove("go.mod")
        self.repo.write("Cargo.toml", "")
        cmds = self.discover()["commands"]
        self.assertEqual((cmds["test"]["run"], cmds["lint"]["run"]), ("cargo test", "cargo clippy"))

    def test_facts_frameworks_sauce_pr_template_instructions_scanner(self):
        self.repo.write("playwright.config.ts", "")
        self.repo.write("e2e/wdio.conf.js", "services: ['sauce']\n")
        self.repo.write("src/test/resources/testng.xml", "")
        self.repo.write(".github/pull_request_template.md", "x")
        self.repo.write("docs/pull_request_template.md", "y")
        self.repo.write("AGENTS.md", "")
        self.repo.write(".cursorrules", "")
        self.repo.write(".gitleaks.toml", "")
        found = self.discover()
        self.assertEqual(found["frameworks"], ["playwright", "testng", "wdio"])
        self.assertIs(found["sauce"], True)
        self.assertEqual(found["pr_template"], ".github/pull_request_template.md")
        self.assertEqual(found["instructions"], ["AGENTS.md", ".cursorrules"])
        self.assertEqual(found["secret_scanner"], "gitleaks")
        self.assertNotIn("secret_scan", found["commands"])

    def test_sauce_false_without_mentions_and_scanner_from_precommit(self):
        self.repo.write("wdio.conf.js", "services: []\n")
        self.repo.write(".pre-commit-config.yaml", "repos:\n- repo: trufflehog\n")
        found = self.discover()
        self.assertIs(found["sauce"], False)
        self.assertEqual(found["secret_scanner"], "trufflehog")
        self.repo.write(".secrets.baseline", "{}")
        self.assertEqual(self.discover()["secret_scanner"], "detect-secrets")

    def test_sauce_from_config_file(self):
        self.repo.write(".sauce/config.yml", "x: 1\n")
        self.assertIs(self.discover()["sauce"], True)

    def test_write_creates_state_files_and_is_idempotent(self):
        self.repo.write("tests/test_a.py", "")
        proc = self.repo.apex("discover", "--write")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        state = self.repo.path / ".apex"
        self.assertEqual((state / ".gitignore").read_text(), "work/\n")
        self.assertIn("## Recurring failures", (state / "lessons.md").read_text())
        raw = (state / "config.json").read_text()
        self.assertTrue(raw.endswith("}\n"))
        self.assertIn('\n  "version": 1,\n', raw)
        cfg = json.loads(raw)
        self.assertIs(cfg["commands"]["test"]["verified"], False)
        self.assertEqual(list(cfg)[:2], ["version", "commands"])
        self.repo.apex("discover", "--write")
        self.assertEqual((state / "config.json").read_text(), raw)

    def test_write_never_overwrites_existing_entries_and_keeps_unknown_keys(self):
        self.repo.write("pyproject.toml", "[tool.pytest.ini_options]\n[tool.ruff]\n")
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "make mine", "source": "me", "verified": "2026-01-01"}},
                                "protected": ["mine/**"], "custom_key": {"a": 1}})
        self.repo.write(".apex/lessons.md", "# mine\n")
        self.repo.write(".apex/.gitignore", "work/\n# mine\n")
        self.repo.apex("discover", "--write")
        cfg = self.repo.config()
        self.assertEqual(cfg["commands"]["test"], {"run": "make mine", "source": "me", "verified": "2026-01-01"})
        self.assertEqual(cfg["commands"]["lint"]["run"], "ruff check .")
        self.assertEqual(cfg["protected"], ["mine/**"])
        self.assertEqual(cfg["custom_key"], {"a": 1})
        self.assertIn("test_globs", cfg)
        self.assertEqual(self.repo.read(".apex/lessons.md"), "# mine\n")
        self.assertEqual(self.repo.read(".apex/.gitignore"), "work/\n# mine\n")

    def test_write_never_marks_anything_verified(self):
        self.repo.write("go.mod", "module x\n")
        self.repo.apex("discover", "--write")
        self.assertTrue(all(c["verified"] is False for c in self.repo.config()["commands"].values()))

    def test_base_detected_from_remote_ref_only(self):
        self.assertNotIn("base", self.discover())
        self.repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertEqual(self.discover()["base"], "origin/main")

    def test_output_stays_short(self):
        self.repo.write("package.json", json.dumps({"scripts": {"test": "x", "lint": "x", "build": "x", "tsc": "x"}}))
        self.assertLessEqual(len(self.repo.apex("discover").stdout.splitlines()), 40)


# ------------------------------------------------------------------ contract init

class ContractInitTests(ApexCase):
    def test_fills_fields_from_template(self):
        proc = self.repo.apex("contract", "init", "--task", "Fix login", "--mode", "rigorous", "--scope", "src/**,tests/**",
                            "--source", "PROJ-12", "--base", "main")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        text = self.repo.read(".apex/work/contract.md")
        for line in ("Task: Fix login", "Mode: Rigorous", "Source: PROJ-12", "Base: main", "Scope: src/**,tests/**"):
            self.assertIn(line, text)
        self.assertIn("| ID | Criterion | Oracle | Req | Status | Evidence |", text)
        self.assertNotIn("{task}", text)

    def test_defaults_to_standard_mode(self):
        self.repo.apex("contract", "init")
        self.assertIn("Mode: Standard", self.repo.read(".apex/work/contract.md"))

    def test_refuses_overwrite_without_force(self):
        self.repo.apex("contract", "init", "--task", "one")
        proc = self.repo.apex("contract", "init", "--task", "two")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("Task: one", self.repo.read(".apex/work/contract.md"))
        self.assertEqual(self.repo.apex("contract", "init", "--task", "two", "--force").returncode, 0)
        self.assertIn("Task: two", self.repo.read(".apex/work/contract.md"))

    def test_invalid_mode_exits_2(self):
        proc = self.repo.apex("contract", "init", "--mode", "Reckless")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Lightweight", proc.stderr)

    def test_contract_does_not_dirty_the_tree_id(self):
        self.repo.apex("run", "--", "echo", "x")
        before = self.diff_tree()
        self.repo.apex("contract", "init")
        self.assertEqual(self.diff_tree(), before)

    def diff_tree(self):
        return json.loads(self.diff().stdout)["tree"]


# ------------------------------------------------------------------ run

class RunTests(ApexCase):
    def test_success_records_evidence_and_log(self):
        proc = self.repo.apex("run", "--label", "unit", "--", "echo", "hello")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        header = proc.stdout.splitlines()[0]
        self.assertRegex(header, r"^E1 OK exit=0 \d+\.\ds fresh-tree=[0-9a-f]{8}$")
        self.assertIn("hello", proc.stdout.splitlines()[1])
        entry = self.repo.evidence()[0]
        self.assertEqual([entry[k] for k in ("id", "kind", "label", "cmd", "exit", "expect", "ok")],
                         ["E1", "run", "unit", "echo hello", 0, "pass", True])
        self.assertRegex(entry["tree"], r"^[0-9a-f]{40}$")
        self.assertRegex(entry["started"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(entry["log"], ".apex/work/logs/E1.log")
        self.assertEqual(self.repo.read(entry["log"]), "hello\n")
        self.assertEqual(entry["summary"], "hello")

    def test_ids_increment_and_the_log_is_append_only(self):
        self.repo.apex("run", "--", "echo", "a")
        self.repo.apex("run", "--", "echo", "b")
        entries = self.repo.evidence()
        self.assertEqual([e["id"] for e in entries], ["E1", "E2"])
        self.assertEqual(entries[0]["cmd"], "echo a")

    def test_failing_command_propagates_exit_code(self):
        proc = self.repo.apex("run", "--", "sh", "-c", "echo boom; exit 3")
        self.assertEqual(proc.returncode, 3)
        self.assertRegex(proc.stdout.splitlines()[0], r"^E1 NOT-OK exit=3 ")
        entry = self.repo.evidence()[0]
        self.assertEqual((entry["exit"], entry["ok"]), (3, False))

    def test_expect_fail_inverts_the_exit_code(self):
        failing = self.repo.apex("run", "--expect-fail", "--", "sh", "-c", "exit 4")
        self.assertEqual(failing.returncode, 0)
        self.assertRegex(failing.stdout.splitlines()[0], r"^E1 OK exit=4 ")
        passing = self.repo.apex("run", "--expect-fail", "--", "true")
        self.assertEqual(passing.returncode, 1)
        self.assertRegex(passing.stdout.splitlines()[0], r"^E2 NOT-OK exit=0 ")
        first, second = self.repo.evidence()
        self.assertEqual((first["expect"], first["ok"]), ("fail", True))
        self.assertEqual((second["expect"], second["ok"]), ("fail", False))

    def test_single_argument_goes_through_the_shell_several_are_exec(self):
        proc = self.repo.apex("run", "--", "echo a | tr a b")
        self.assertEqual(proc.stdout.splitlines()[1], "b")
        proc = self.repo.apex("run", "--", sys.executable, "-c", "import sys; print(sys.argv[1:])", "a b", "c")
        self.assertIn("['a b', 'c']", proc.stdout)
        proc = self.repo.apex("run", "--", "echo a | tr a b")
        self.assertEqual(self.repo.evidence()[0]["cmd"], "echo a | tr a b")

    def test_command_not_found_is_exit_127(self):
        proc = self.repo.apex("run", "--", "definitely-not-a-command-xyz", "arg")
        self.assertEqual(proc.returncode, 127)
        self.assertIn("cannot start command", proc.stdout)

    def test_tail_limits_printed_lines_but_log_keeps_everything(self):
        script = "i=1; while [ $i -le 100 ]; do echo line$i; i=$((i+1)); done"
        proc = self.repo.apex("run", "--", script)
        lines = proc.stdout.splitlines()
        self.assertEqual(len(lines), 31)
        self.assertEqual(lines[-1], "line100")
        self.assertEqual(lines[1], "line71")
        proc = self.repo.apex("run", "--tail", "5", "--", script)
        self.assertEqual(len(proc.stdout.splitlines()), 6)
        self.assertEqual(len(self.repo.read(".apex/work/logs/E1.log").splitlines()), 100)

    def test_timeout_kills_the_whole_process_group_and_records_124(self):
        pid_file = Path(self._tmp.name).parent / ("apex-timeout-%d.pid" % os.getpid())
        self.addCleanup(lambda: pid_file.unlink() if pid_file.exists() else None)
        script = 'sleep 30 & echo $! > "$APEX_TIMEOUT_PID"; wait'
        started = time.monotonic()
        proc = self.repo.apex("run", "--timeout", "1", "--", script, env={"APEX_TIMEOUT_PID": str(pid_file)})
        self.assertLess(time.monotonic() - started, 20)
        self.assertEqual(proc.returncode, 124)
        self.assertRegex(proc.stdout.splitlines()[0], r"^E1 NOT-OK exit=124 ")
        self.assertEqual(self.repo.evidence()[0]["exit"], 124)
        pid = int(pid_file.read_text().strip())
        deadline = time.monotonic() + 10
        alive = True
        while alive and time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
                time.sleep(0.1)
            except ProcessLookupError:
                alive = False
        self.assertFalse(alive, "background child survived the timeout")

    def test_secrets_never_reach_stdout_log_or_evidence(self):
        self.repo.write("leak.py", (
            "print('aws=' + 'AKIA' + 'ABCDEFGH12345678')\n"
            "print('gh=' + 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8')\n"
            "print('password = \"' + 'hunter2' + 'Zebra99' + '\"')\n"
            "print('-----BEGIN RSA ' + 'PRIVATE KEY-----')\n"
            "print('MIIEowIBAAKCAQEAxxxxSECRETBODYxxxx')\n"
            "print('-----END RSA ' + 'PRIVATE KEY-----')\n"
            "print('after')\n"))
        proc = self.repo.apex("run", "--", sys.executable, "leak.py")
        blobs = [proc.stdout, proc.stderr, self.repo.read(".apex/work/logs/E1.log"),
                 (self.repo.path / ".apex/work/evidence.jsonl").read_text()]
        for blob in blobs:
            for secret in (AWS_KEY, GH_TOKEN, PASSWORD_VALUE, "SECRETBODY"):
                self.assertNotIn(secret, blob)
        self.assertIn("<REDACTED>", proc.stdout)
        self.assertIn("after", proc.stdout)
        self.assertIn('password = "<REDACTED>"', proc.stdout)

    def test_secrets_in_the_command_line_are_redacted_in_evidence(self):
        self.repo.apex("run", "--", "echo", AWS_KEY)
        self.assertNotIn(AWS_KEY, (self.repo.path / ".apex/work/evidence.jsonl").read_text())

    def test_work_dir_is_ignored_and_does_not_change_the_tree_id(self):
        self.repo.apex("run", "--", "echo", "a")
        self.repo.apex("run", "--", "echo", "b")
        first, second = self.repo.evidence()
        self.assertEqual(first["tree"], second["tree"])
        self.assertEqual((self.repo.path / ".apex/.gitignore").read_text(), "work/\n")

    def test_tree_id_changes_with_tracked_and_untracked_files_but_not_ignored_ones(self):
        self.repo.write(".gitignore", "*.log\n")
        self.repo.commit("ignore")

        def tree():
            self.repo.apex("run", "--", "true")
            return self.repo.evidence()[-1]["tree"]

        base = tree()
        self.repo.write("new.txt", "x")
        untracked = tree()
        self.assertNotEqual(untracked, base)
        self.repo.write("README.md", "# changed\n")
        modified = tree()
        self.assertNotEqual(modified, untracked)
        self.repo.write("debug.log", "ignored")
        self.assertEqual(tree(), modified)
        self.repo.remove("new.txt")
        self.repo.write("README.md", "# demo\n")
        self.assertEqual(tree(), base)

    def test_tree_id_excludes_work_dir_even_when_it_is_not_gitignored(self):
        self.repo.write(".apex/.gitignore", "")
        self.repo.apex("run", "--", "echo", "a")
        self.repo.apex("run", "--", "echo", "b")
        first, second = self.repo.evidence()
        self.assertEqual(first["tree"], second["tree"])
        self.assertTrue((self.repo.path / ".apex/work/evidence.jsonl").exists())

    def test_real_index_head_refs_and_config_are_untouched(self):
        self.repo.write("a.py", "x = 1\n")
        self.repo.write("b.py", "y = 2\n")
        self.repo.git("add", "a.py")
        self.repo.write("c.py", "z = 3\n")
        self.repo.apex("run", "--", "true")  # creates .apex once so porcelain output is stable below
        self.repo.git("status", "--porcelain")
        git_dir = self.repo.path / ".git"

        def snapshot():
            return {
                "index": (git_dir / "index").read_bytes(),
                "config": (git_dir / "config").read_bytes(),
                "head": self.repo.git("rev-parse", "HEAD"),
                "refs": self.repo.git("for-each-ref"),
                "porcelain": self.repo.git("status", "--porcelain", "--untracked-files=all"),
                "cached": self.repo.git("diff", "--cached", "--name-only"),
            }

        before = snapshot()
        future = time.time() + 100
        os.utime(str(self.repo.path / "README.md"), (future, future))  # stat change only: a git status refresh would rewrite the index
        before["index"] = (git_dir / "index").read_bytes()
        for args in (["run", "--", "true"], ["diff"], ["diff", "--no-record"], ["status"], ["flaky", "-n", "2", "--", "true"],
                     ["review-brief"] if (self.repo.path / ".apex/work/contract.md").exists() else ["status"]):
            proc = self.repo.apex(*args)
            self.assertIn(proc.returncode, (0, 1), (args, proc.stderr))
        self.assertEqual(snapshot()["index"], before["index"])
        after = snapshot()
        for key in ("config", "head", "refs", "porcelain", "cached"):
            self.assertEqual(after[key], before[key], key)

    def test_index_untouched_when_it_does_not_exist_yet(self):
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Repo(os.path.realpath(tmp))
            fresh.write("a.py", "x = 1\n")
            proc = fresh.apex("run", "--", "true")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse((fresh.path / ".git" / "index").exists())


# ------------------------------------------------------------------ verify

class VerifyTests(ApexCase):
    def setUp(self):
        super().setUp()
        self.repo.write_config({"version": 1, "commands": {
            "test": {"run": "echo testing", "source": "x", "verified": False},
            "lint": {"run": "echo linting; exit 3", "source": "x", "verified": False},
            "test_one": {"run": "echo target={target}", "source": "x", "verified": False},
        }, "keep": [1]})
        self.repo.commit("config")

    def test_success_sets_verified_date_and_records_fresh_evidence(self):
        proc = self.repo.apex("verify", "test")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertRegex(self.repo.verified_state()["test"]["verified"], r"^\d{4}-\d\d-\d\d$")
        entry = self.repo.evidence()[0]
        self.assertEqual((entry["label"], entry["cmd"], entry["ok"]), ("test", "echo testing", True))
        self.assertEqual(entry["tree"], json.loads(self.diff().stdout)["tree"])
        self.assertEqual(self.repo.config()["commands"]["test"]["verified"], False)

    def test_failure_sets_last_exit_and_leaves_it_unverified_and_exits_1(self):
        proc = self.repo.apex("verify", "test", "lint")
        self.assertEqual(proc.returncode, 1)
        state = self.repo.verified_state()
        self.assertEqual((state["lint"]["verified"], state["lint"]["last_exit"]), (False, 3))
        self.assertTrue(state["test"]["verified"])
        self.assertIn("linting", proc.stdout)
        self.assertEqual(self.repo.config()["keep"], [1])
        trees = {e["tree"] for e in self.repo.evidence()}
        self.assertEqual(len(trees), 1)
        self.assertEqual(trees, {json.loads(self.diff().stdout)["tree"]})

    def test_a_later_success_clears_last_exit_and_a_later_failure_keeps_the_old_date(self):
        self.repo.write_config({"version": 1, "commands": {
            "lint": {"run": "sh -c 'exit $(cat .git/rc)'", "source": "x", "verified": False}}})
        self.repo.write(".git/rc", "1")
        self.repo.apex("verify", "lint")
        self.repo.write(".git/rc", "0")
        self.repo.apex("verify", "lint")
        lint = self.repo.verified_state()["lint"]
        self.assertNotIn("last_exit", lint)
        date = lint["verified"]
        self.repo.write(".git/rc", "1")
        self.repo.apex("verify", "lint")
        lint = self.repo.verified_state()["lint"]
        self.assertEqual((lint["verified"], lint["last_exit"]), (date, 1))

    def test_test_one_needs_target(self):
        proc = self.repo.apex("verify", "test_one")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--target", proc.stderr)
        proc = self.repo.apex("verify", "test_one", "--target", "tests/a b.py")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(self.repo.evidence()[0]["cmd"], "echo target='tests/a b.py'")

    def test_verified_cache_is_bound_to_the_recipe(self):
        self.assertEqual(self.repo.apex("verify", "test").returncode, 0)
        self.assertIn("test: echo testing", self.repo.apex("status").stdout)
        self.repo.write_config({"version": 1, "commands": {
            "test": {"run": "echo changed", "source": "x", "verified": False}}})
        out = self.repo.apex("status").stdout
        self.assertIn("unverified commands: test", out)
        self.assertNotIn("test: echo changed", out)

    def test_verified_cache_symlink_is_refused(self):
        outside = Path(self._tmp.name).parent / ("apex-verified-%d.json" % os.getpid())
        outside.write_text("keep\n")
        self.addCleanup(lambda: outside.unlink() if outside.exists() else None)
        (self.repo.path / ".apex" / "work").mkdir(parents=True, exist_ok=True)
        os.symlink(str(outside), str(self.repo.path / ".apex" / "work" / "verified.json"))
        proc = self.repo.apex("verify", "test")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("symlink", proc.stderr)
        self.assertEqual(outside.read_text(), "keep\n")

    def test_unknown_command_and_missing_config_exit_2(self):
        proc = self.repo.apex("verify", "nope")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("lint, test, test_one", proc.stderr)
        self.repo.remove(".apex/config.json")
        proc = self.repo.apex("verify", "test")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("apex discover --write", proc.stderr)


# ------------------------------------------------------------------ flaky

FLAKY_SCRIPT = (
    "import pathlib, sys\n"
    "p = pathlib.Path('.git/flaky-count.txt')\n"
    "n = int(p.read_text()) if p.exists() else 0\n"
    "p.write_text(str(n + 1))\n"
    "if n % 2 == 1:\n"
    "    print('AssertionError: expected 5 got %d at 0xdeadbeef' % (n + 100))\n"
    "    sys.exit(1)\n")


class FlakyTests(ApexCase):
    def setUp(self):
        super().setUp()
        self.repo.write("flaky.py", FLAKY_SCRIPT)

    def run_flaky(self, *extra):
        state = self.repo.path / ".git" / "flaky-count.txt"
        if state.exists():
            state.unlink()
        return self.repo.apex("flaky", *extra, "--", sys.executable, "flaky.py")

    def test_stats_signatures_evidence_and_exit_code(self):
        proc = self.run_flaky("-n", "6")
        self.assertEqual(proc.returncode, 1)
        out = proc.stdout
        self.assertIn("runs=6 passes=3 fails=3 fail-rate=50.0%", out)
        self.assertRegex(out, r"duration min=\d+\.\d\ds median=\d+\.\d\ds max=\d+\.\d\ds")
        self.assertIn("  3x  AssertionError: expected N got N at NxH", out)
        self.assertIn("first failing run (run 2, exit 1)", out)
        self.assertIn("| AssertionError: expected 5 got 101 at 0xdeadbeef", out)
        self.assertLessEqual(len(out.splitlines()), 40)
        entry = self.repo.evidence()[0]
        self.assertEqual((entry["kind"], entry["runs"], entry["passes"], entry["fails"], entry["ok"], entry["expect"]),
                         ("flaky", 6, 3, 3, False, "pass"))
        self.assertEqual(entry["signatures"], [["AssertionError: expected N got N at NxH", 3]])
        log = self.repo.read(entry["log"])
        self.assertIn("--- run 2: exit=1", log)
        self.assertIn("expected 5 got 101", log)
        self.assertNotIn("expected 5 got 100", log)

    def test_all_passing_exits_0_and_expect_flaky_then_fails(self):
        proc = self.repo.apex("flaky", "-n", "3", "--", "true")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("runs=3 passes=3 fails=0 fail-rate=0.0%", proc.stdout)
        self.assertNotIn("signatures", proc.stdout)
        proc = self.repo.apex("flaky", "-n", "3", "--expect-flaky", "--", "true")
        self.assertEqual(proc.returncode, 1)
        self.assertRegex(proc.stdout.splitlines()[0], r"^E2 NOT-OK flaky ")

    def test_expect_flaky_succeeds_when_something_fails(self):
        proc = self.run_flaky("-n", "4", "--expect-flaky")
        self.assertEqual(proc.returncode, 0)
        entry = self.repo.evidence()[0]
        self.assertEqual((entry["expect"], entry["ok"]), ("fail", True))

    def test_stop_after_limits_failures(self):
        proc = self.run_flaky("-n", "20", "--stop-after", "2")
        self.assertIn("runs=4 passes=2 fails=2", proc.stdout)

    def test_default_run_count_is_ten(self):
        proc = self.repo.apex("flaky", "--", "true")
        self.assertIn("runs=10 ", proc.stdout)

    def test_timeouts_count_as_failures_with_a_timeout_signature(self):
        proc = self.repo.apex("flaky", "-n", "2", "--timeout", "0.5", "--", "sleep 30")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("2x  [apex] timeout after N.Ns; process group killed", proc.stdout)

    def test_failure_without_matching_lines_uses_exit_code_signature(self):
        proc = self.repo.apex("flaky", "-n", "2", "--", "sh", "-c", "echo hello; exit 7")
        self.assertIn("2x  exit=7", proc.stdout)

    def test_at_most_five_signatures_sorted_by_count(self):
        script = ("import pathlib, sys\np = pathlib.Path('.git/c.txt')\nn = int(p.read_text()) if p.exists() else 0\n"
                  "p.write_text(str(n + 1))\nk = [0, 0, 0, 1, 1, 2, 3, 4, 5, 6][n]\n"
                  "print('Error kind%s happened' % 'abcdefg'[k])\nsys.exit(1)\n")
        self.repo.write("many.py", script)
        proc = self.repo.apex("flaky", "-n", "10", "--", sys.executable, "many.py")
        sigs = [ln for ln in proc.stdout.splitlines() if re.match(r"^  \d+x  ", ln)]
        self.assertEqual(len(sigs), 5)
        self.assertTrue(sigs[0].startswith("  3x  Error kinda"))
        self.assertTrue(sigs[1].startswith("  2x  Error kindb"))

    def test_signature_joins_the_first_two_matching_lines(self):
        script = "echo 'Error one 1'; echo 'noise'; echo 'Error two 22'; echo 'Error three 333'; exit 1"
        proc = self.repo.apex("flaky", "-n", "2", "--", script)
        self.assertIn("2x  Error one N | Error two N\n", proc.stdout)
        self.assertEqual(self.repo.evidence()[0]["signatures"], [["Error one N | Error two N", 2]])

    def test_signature_only_looks_at_the_last_40_lines(self):
        script = "echo 'Error early'; i=0; while [ $i -lt 45 ]; do echo filler; i=$((i+1)); done; echo 'Error late'; exit 1"
        proc = self.repo.apex("flaky", "-n", "2", "--", script)
        self.assertIn("2x  Error late\n", proc.stdout)

    def test_signature_redacts_secrets(self):
        proc = self.repo.apex("flaky", "-n", "2", "--", "sh", "-c", "echo 'Error key=%s'; exit 1" % AWS_KEY)
        self.assertNotIn(AWS_KEY, proc.stdout)
        self.assertNotIn(AWS_KEY, (self.repo.path / ".apex/work/evidence.jsonl").read_text())

    def test_invalid_counts_exit_2(self):
        self.assertEqual(self.repo.apex("flaky", "-n", "0", "--", "true").returncode, 2)
        self.assertEqual(self.repo.apex("flaky", "--stop-after", "0", "--", "true").returncode, 2)


# ------------------------------------------------------------------ diff: base, changed set, options

class DiffBaseTests(ApexCase):
    def files(self, *args):
        proc = self.diff(*args)
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        data = json.loads(proc.stdout)
        return data["files"], data["base"]

    def history(self):
        self.repo.write("one.txt", "1\n")
        self.repo.commit("one")
        self.repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.repo.write("two.txt", "2\n")
        self.repo.commit("two")
        self.repo.write("three.txt", "3\n")  # working tree only

    def test_default_base_is_head_without_remotes(self):
        self.repo.write("a.txt", "x")
        self.repo.write("README.md", "# changed\n")
        files, base = self.files()
        self.assertEqual((files, base), (["README.md", "a.txt"], "HEAD"))

    def test_default_base_is_merge_base_with_origin_main(self):
        self.history()
        files, base = self.files()
        self.assertEqual(files, ["three.txt", "two.txt"])
        self.assertRegex(base, r"^merge-base\(origin/main\)=[0-9a-f]{7}$")

    def test_origin_master_is_used_when_origin_main_is_missing(self):
        self.repo.git("update-ref", "refs/remotes/origin/master", "HEAD")
        self.repo.write("two.txt", "2\n")
        self.repo.commit("two")
        self.assertEqual(self.files()[0], ["two.txt"])
        self.assertRegex(self.files()[1], r"^merge-base\(origin/master\)=[0-9a-f]{7}$")

    def test_config_base_beats_merge_base(self):
        self.history()
        self.repo.write_config({"version": 1, "base": "HEAD"})
        self.assertEqual(self.files()[0], [".apex/config.json", "three.txt"])

    def test_contract_base_beats_config_base(self):
        self.history()
        self.repo.write_config({"version": 1, "base": "HEAD"})
        self.repo.write(".apex/work/contract.md", contract_text(base="HEAD~1"))
        files, base = self.files()
        self.assertEqual(files, [".apex/config.json", "three.txt", "two.txt"])
        self.assertRegex(base, r"^merge-base\(HEAD~1\)=[0-9a-f]{7}$")

    def test_cli_base_beats_contract_base(self):
        self.history()
        self.repo.write(".apex/work/contract.md", contract_text(base="HEAD~1"))
        files, base = self.files("--base", "HEAD")
        self.assertEqual(files, ["three.txt"])
        self.assertRegex(base, r"^merge-base\(HEAD\)=[0-9a-f]{7}$")

    def test_unresolvable_cli_base_exits_2_but_stale_config_base_falls_through(self):
        proc = self.diff("--base", "no-such-ref")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("does not resolve", proc.stderr)
        self.repo.write_config({"version": 1, "base": "origin/gone"})
        proc = self.diff()
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["base"], "HEAD")
        self.assertIn("config base", proc.stderr)

    def test_changed_set_includes_staged_unstaged_and_untracked(self):
        self.repo.write("staged.txt", "s")
        self.repo.git("add", "staged.txt")
        self.repo.write("README.md", "# edited\n")
        self.repo.write("untracked.txt", "u")
        self.assertEqual(self.files()[0], ["README.md", "staged.txt", "untracked.txt"])

    def test_ignored_files_and_eq_work_are_excluded(self):
        self.repo.write(".gitignore", "*.log\n")
        self.repo.commit("ignore")
        self.repo.write("noise.log", "AKIA" + "ABCDEFGH12345678\n")
        self.repo.write(".apex/work/scratch.py", "debugger;\nkey = '%s'\n" % AWS_KEY)
        proc = self.diff()
        self.assertEqual(json.loads(proc.stdout)["files"], [])
        self.assertEqual(proc.returncode, 0)

    def test_empty_repository_without_commits_uses_the_empty_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Repo(os.path.realpath(tmp))
            fresh.write("a.py", "x = 1\n")
            proc = fresh.apex("diff", "--no-record", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual((data["files"], data["base"]), (["a.py"], "(empty tree)"))

    def test_same_size_edit_right_after_a_commit_is_never_missed(self):
        # Regression: copying the index without its mtime defeats git's racy-timestamp check.
        for i in range(15):
            self.repo.write("racy.txt", "value %d\n" % (i % 10))
            self.repo.commit("c%d" % i)
            self.repo.write("racy.txt", "value %d\n" % ((i + 1) % 10))
            files, _ = self.files()
            self.assertEqual(files, ["racy.txt"], "iteration %d" % i)

    def test_filenames_with_spaces_and_unicode(self):
        self.repo.write("my file é.py", "print('x')\n")
        files = self.diff_findings("--only", "print-added")
        self.assertEqual(files[0]["path"], "my file é.py")


class DiffOptionTests(ApexCase):
    def test_summary_line_text_output_and_exit_code(self):
        self.repo.write("src/app.py", "debugger;\nbreakpoint()\n")
        proc = self.repo.apex("diff", "--no-record")
        self.assertEqual(proc.returncode, 1)
        lines = proc.stdout.splitlines()
        self.assertEqual(lines[0], "BLOCK  debug-left  src/app.py:1  debug statement left: debugger;")
        self.assertEqual(lines[-1], "diff: 1 files, 2 block, 0 warn (base HEAD)")

    def test_clean_change_exits_0(self):
        self.repo.write("src/app.py", "x = 1\n")
        proc = self.repo.apex("diff", "--no-record")
        self.assertEqual((proc.returncode, proc.stdout.strip()), (0, "diff: 1 files, 0 block, 0 warn (base HEAD)"))

    def test_only_limits_rules_and_validates_names(self):
        self.repo.write("src/app.py", "debugger;\nx = 1  # noqa\n")
        found = self.diff_findings("--only", "suppress-added")
        self.assertEqual([f["rule"] for f in found], ["suppress-added"])
        found = self.diff_findings("--only", "suppress-added,debug-left")
        self.assertEqual(sorted(f["rule"] for f in found), ["debug-left", "suppress-added"])
        proc = self.repo.apex("diff", "--only", "bogus")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("valid rules", proc.stderr)

    def test_json_shape(self):
        self.repo.write("src/app.py", "print(1)\n")
        data = json.loads(self.diff().stdout)
        self.assertEqual(sorted(data), ["base", "base_sha", "block", "files", "findings", "tree", "warn"])
        self.assertEqual(data["findings"][0], {"severity": "WARN", "rule": "print-added", "path": "src/app.py",
                                               "line": 1, "message": "print or log call added: print("})

    def test_record_and_no_record(self):
        self.repo.write("src/app.py", "x = 1\n")
        self.repo.apex("diff", "--no-record")
        self.assertFalse((self.repo.path / ".apex").exists())
        proc = self.repo.apex("diff")
        self.assertEqual(proc.returncode, 0)
        entry = self.repo.evidence()[0]
        self.assertEqual((entry["kind"], entry["cmd"], entry["ok"], entry["exit"], entry["expect"]),
                         ("diff", "apex diff", True, 0, "pass"))
        self.assertEqual(entry["summary"], "2 files, 0 block, 0 warn (base HEAD)")
        self.repo.write("src/app.py", "debugger;\n")
        self.assertEqual(self.repo.apex("diff").returncode, 1)
        self.assertFalse(self.repo.evidence()[1]["ok"])
        self.assertIn("debug-left", self.repo.read(self.repo.evidence()[1]["log"]))

    def test_recorded_diff_entry_is_fresh_right_after_it_is_recorded(self):
        self.repo.write("src/app.py", "x = 1\n")
        self.repo.apex("diff")
        self.assertEqual(self.repo.evidence()[0]["tree"], json.loads(self.diff().stdout)["tree"])

    def test_output_is_deterministic_and_capped(self):
        for i in range(60):
            self.repo.write("src/f%02d.py" % i, "debugger;\n")
        first = self.repo.apex("diff", "--no-record")
        second = self.repo.apex("diff", "--no-record")
        self.assertEqual(first.stdout, second.stdout)
        lines = first.stdout.splitlines()
        self.assertLessEqual(len(lines), 40)
        self.assertEqual(lines[-1], "diff: 60 files, 60 block, 0 warn (base HEAD)")
        self.assertIn("more finding(s)", lines[-2])
        self.assertEqual(len(json.loads(self.diff().stdout)["findings"]), 60)

    def test_blocks_are_listed_before_warnings(self):
        self.repo.write("a.py", "print(1)\n")
        self.repo.write("b.py", "debugger;\n")
        lines = [l for l in self.repo.apex("diff", "--no-record").stdout.splitlines() if FINDING_RE.match(l)]
        self.assertEqual([l.split()[0] for l in lines], ["BLOCK", "WARN"])

    def test_explicit_missing_contract_exits_2(self):
        proc = self.repo.apex("diff", "--no-record", "--contract", "nope.md")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("no contract", proc.stderr)


# ------------------------------------------------------------------ diff: scope, protected, globs

class ScopeAndGlobTests(ApexCase):
    def scope_flags(self, *scope_args):
        found = self.diff_findings("--only", "scope", *scope_args)
        return {f["path"] for f in found}

    def test_glob_semantics(self):
        paths = ["x.py", "a/b/x.py", "src/x.py", "src/a/b/x.py", "a.py", "d/a.py", "ab.py", "abc.py", "lib/a.py"]
        for p in paths:
            self.repo.write(p, "v = 1\n")
        cases = [
            ("src/**", {"src/x.py", "src/a/b/x.py"}),
            ("**/x.py", {"x.py", "a/b/x.py", "src/x.py", "src/a/b/x.py"}),
            ("src/**/x.py", {"src/x.py", "src/a/b/x.py"}),
            ("*.py", {"x.py", "a.py", "ab.py", "abc.py"}),
            ("a?.py", {"ab.py"}),
            ("*/a.py", {"d/a.py", "lib/a.py"}),
        ]
        for glob, in_scope in cases:
            with self.subTest(glob):
                self.assertEqual(set(paths) - self.scope_flags("--scope", glob), in_scope)

    def test_scope_is_skipped_when_unset(self):
        self.repo.write("anything.py", "x = 1\n")
        self.assertEqual(self.scope_flags(), set())

    def test_scope_accepts_several_globs_and_commas(self):
        self.repo.write("src/a.py", "x = 1\n")
        self.repo.write("tests/b.py", "x = 1\n")
        self.repo.write("docs/c.md", "x\n")
        self.assertEqual(self.scope_flags("--scope", "src/**", "tests/**"), {"docs/c.md"})
        self.assertEqual(self.scope_flags("--scope", "src/**,tests/**"), {"docs/c.md"})

    def test_eq_state_files_are_always_in_scope(self):
        self.repo.write(".apex/config.json", "{}\n")
        self.repo.write(".apex/lessons.md", "# l\n")
        self.repo.write(".apex/.gitignore", "work/\n")
        self.repo.write(".apex/other.md", "x\n")
        self.assertEqual(self.scope_flags("--scope", "src/**"), {".apex/other.md"})

    def test_scope_from_contract_and_cli_override(self):
        self.repo.write(".apex/work/contract.md", contract_text(scope="src/**"))
        self.repo.write("src/a.py", "x = 1\n")
        self.repo.write("other.py", "x = 1\n")
        self.assertEqual(self.scope_flags(), {"other.py"})
        self.assertEqual(self.scope_flags("--scope", "other.py"), {"src/a.py"})

    def test_contract_scope_dash_means_unset(self):
        self.repo.write(".apex/work/contract.md", contract_text(scope="-"))
        self.repo.write("other.py", "x = 1\n")
        self.assertEqual(self.scope_flags(), set())

    def test_scope_covers_deleted_files(self):
        self.repo.write("old.py", "x = 1\n")
        self.repo.commit("old")
        self.repo.remove("old.py")
        self.assertEqual(self.scope_flags("--scope", "src/**"), {"old.py"})

    def test_protected_globs_block_changes_including_deletes(self):
        self.repo.write_config({"version": 1, "protected": [".github/workflows/**", "**/.env*"]})
        self.repo.write(".github/workflows/old.yml", "a: 1\n")
        self.repo.commit("ci")
        self.repo.remove(".github/workflows/old.yml")
        self.repo.write("deep/dir/.env.local", "A=1\n")
        self.repo.write("src/ok.py", "x = 1\n")
        found = [f for f in self.diff_findings("--only", "protected")]
        self.assertEqual([(f["severity"], f["path"]) for f in found],
                         [("BLOCK", ".github/workflows/old.yml"), ("BLOCK", "deep/dir/.env.local")])

    def test_no_protected_findings_without_config(self):
        self.repo.write(".github/workflows/ci.yml", "a: 1\n")
        self.assertEqual(self.diff_findings("--only", "protected"), [])


# ------------------------------------------------------------------ diff: deletions and assertions

class DeletionAndAssertionTests(ApexCase):
    def test_deleted_test_blocks_and_other_deleted_file_warns(self):
        self.repo.write("tests/test_a.py", "def test_a():\n    assert 1\n")
        self.repo.write("src/mod.py", "x = 1\n")
        self.repo.write("src/mod.test.js", "it('x')\n")
        self.repo.commit("files")
        for rel in ("tests/test_a.py", "src/mod.py", "src/mod.test.js"):
            self.repo.remove(rel)
        found = {(f["path"]): (f["severity"], f["rule"]) for f in self.diff_findings()}
        self.assertEqual(found["tests/test_a.py"], ("BLOCK", "deleted-test"))
        self.assertEqual(found["src/mod.test.js"], ("BLOCK", "deleted-test"))
        self.assertEqual(found["src/mod.py"], ("WARN", "deleted-file"))

    def test_assertions_removed_without_replacement_block_and_list_lines(self):
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 1\n    assert b == 2\n    assert c == 3\n    x = 1\n")
        self.repo.commit("tests")
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 1\n    x = 1\n")
        found = self.diff_findings("--only", "assert-removed")
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["severity"], found[0]["path"]), ("BLOCK", "tests/test_a.py"))
        self.assertIn("2 assertion line(s) removed, 0 added", found[0]["message"])
        self.assertIn("assert b == 2 ; assert c == 3", found[0]["message"])

    def test_replacing_assertions_one_for_one_is_allowed(self):
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 1\n    assert b == 2\n")
        self.repo.commit("tests")
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 10\n    assert b is not None\n")
        self.assertEqual(self.diff_findings("--only", "assert-removed"), [])

    def test_more_removed_than_added_blocks_but_equal_or_more_added_does_not(self):
        self.repo.write("tests/a.test.js", "expect(a).toBe(1);\nexpect(b).toBe(2);\nexpect(c).toBe(3);\n")
        self.repo.commit("tests")
        self.repo.write("tests/a.test.js", "expect(a).toBe(1);\nexpect(b).toBeTruthy();\n")
        self.assertEqual(len(self.diff_findings("--only", "assert-removed")), 1)
        self.repo.write("tests/a.test.js", "expect(a).toBe(1);\nexpect(b).toBeTruthy();\nexpect(c).toBeTruthy();\nexpect(d).toBe(0);\n")
        self.assertEqual(self.diff_findings("--only", "assert-removed"), [])

    def test_assertion_patterns(self):
        lines = ["assert x", "self.assertEqual(a, b)", "expect(x).toBe(1)", "x.should('be.visible')", "assertThat(x).isEqualTo(1)",
                 "verify(mock).call()", "with pytest.raises(ValueError):", "t.Errorf(\"x\")", "require.NoError(t, err)",
                 "expect(x).toEqual(y)"]
        self.repo.write("tests/test_p.py", "\n".join(lines) + "\nkeep = 1\n")
        self.repo.commit("tests")
        for i, line in enumerate(lines):
            with self.subTest(line):
                text = "\n".join(l for j, l in enumerate(lines) if j != i) + "\nkeep = 1\n"
                self.repo.write("tests/test_p.py", text)
                self.assertEqual(len(self.diff_findings("--only", "assert-removed")), 1)

    def test_non_assertion_removals_and_non_test_files_are_ignored(self):
        self.repo.write("tests/test_a.py", "x = 1\ny = 2\n")
        self.repo.write("src/mod.py", "assert a\nassert b\n")
        self.repo.commit("files")
        self.repo.write("tests/test_a.py", "x = 1\n")
        self.repo.write("src/mod.py", "")
        self.assertEqual(self.diff_findings("--only", "assert-removed"), [])

    def test_table_credit_cannot_hide_deleted_assertions(self):
        others = "def test_b():\n    assert a() == 1\n    assert b() == 2\n    assert c() == 3\n"
        table = "def test_a():\n    for n in [1, 2, 3, 4]:\n        assert f(n) == n\n"
        cases = {
            "existing table reworded": (table + others, table.replace(" == n", "")),
            "existing table extended": (table + others, table.replace("4]", "4, 5]").replace(" == n", "")),
            "case variable unused": (others, "def test_b():\n    for n in [1, 2, 3]:\n        assert a() == 1\n"),
        }
        for number, (name, (before, after)) in enumerate(cases.items()):
            with self.subTest(name):
                path = "tests/test_t%d.py" % number
                self.repo.write(path, before)
                self.repo.commit(name)
                self.repo.write(path, after)
                self.assertEqual([f["severity"] for f in self.diff_findings("--only", "assert-removed")], ["BLOCK"])

    def test_python_test_analysis_survives_odd_files_and_fixture_renames(self):
        self.repo.write("tests/test_t.py", "@pytest.fixture\ndef test_app():\n    return 1\n\ndef test_x():\n    assert x == 1\n")
        self.repo.commit("base")
        deep = " + ".join(["1"] * 1500)
        self.repo.write("tests/test_t.py", "@pytest.fixture\ndef create_test_app():\n    return '\\d'\n\ndef test_x():\n"
                        "    for v in [%s]:\n        assert x == v\n" % deep)
        proc = self.repo.apex("diff", "--no-record")
        self.assertEqual((proc.returncode, proc.stderr), (0, ""), proc.stdout)

    def test_usefixtures_does_not_exempt_a_disabled_test(self):
        body = '@pytest.mark.usefixtures("db")\ndef %s():\n    assert f() == 1\n'
        self.repo.write("tests/test_t.py", body % "test_add")
        self.repo.commit("base")
        self.repo.write("tests/test_t.py", body % "_test_add")
        self.assertEqual([f["severity"] for f in self.diff_findings("--only", "skip-added")], ["BLOCK"])

    def test_assert_removed_message_never_leaks_a_removed_secret(self):
        self.repo.write("tests/test_a.py", "assert key == '%s'\nassert 1\n" % AWS_KEY)
        self.repo.commit("tests")
        self.repo.write("tests/test_a.py", "x = 1\n")
        proc = self.repo.apex("diff", "--no-record")
        self.assertNotIn(AWS_KEY, proc.stdout)


# ------------------------------------------------------------------ diff: line rules

class SkipRetrySuppressTests(ApexCase):
    def test_skip_added_patterns(self):
        table = [
            ('it.skip("x", () => {});', True), ('xit("x", () => {});', True), ('xdescribe("x", () => {});', True),
            ('xtest("x", () => {});', True), ('it.only("x", () => {});', True), ('test.fixme("x", async () => {});', True),
            ("@Disabled", True), ("@Ignore", True), ("@pytest.mark.skip(reason='x')", True), ("@pytest.mark.xfail", True),
            ("@unittest.skip('x')", True), ("t.Skip(\"x\")", True), ("#[ignore]", True), ("@Test(enabled = false)", True),
            ("enabled = false", False), ("it.skip.each([1])('x', () => {})", True), ("test.describe.fixme('x')", True),
            ("describe.skip('x', () => {})", True), ("self.skipTest('x')", True), ("raise unittest.SkipTest('x')", True),
            ("@unittest.expectedFailure", True), ('#[ignore = "slow"]', True), ("@DisabledOnOs(OS.WINDOWS)", True),
            ("rows = stream.skip(10)", False), ("def test_skipping_logic():", False), ("skip_count = 3", False), ("@IgnoreProperties", False),
            ("x = foo.only", False), ("# nothing here", False),
        ]
        self.table_check("tests/test_skips.py", table, "skip-added")

    def test_skip_added_only_applies_to_test_files(self):
        self.repo.write("src/app.py", "@pytest.mark.skip\n")
        self.assertEqual(self.diff_findings("--only", "skip-added"), [])

    def test_existing_skips_are_not_flagged_only_added_ones(self):
        self.repo.write("tests/test_a.py", "@pytest.mark.skip\ndef test_a():\n    pass\n")
        self.repo.commit("existing")
        self.repo.write("tests/test_a.py", "@pytest.mark.skip\ndef test_a():\n    pass\n\ndef test_b():\n    pass\n")
        self.assertEqual(self.diff_findings("--only", "skip-added"), [])

    def test_retry_added_patterns(self):
        table = [
            ("retries: 2,", True), ("retries = 3", True), ("  \"retries\": 1", True), ("@Retry", True),
            ("retryAnalyzer = Flaky.class", True), ("addopts = --reruns 3", True), ("@pytest.mark.flaky(reruns=2)", True),
            ("jest.retryTimes(2)", True), ("this.retries(2)", True), ("--rerun-failures 2", True),
            ("retries: 0,", False), ("retries = 0", False), ("# no retries please", False), ("@RepeatedTest(3)", False),
            ("max_retries_seen = 1", False),
        ]
        self.table_check("tests/test_retry.py", table, "retry-added")

    def test_retry_added_applies_to_test_config_but_not_source(self):
        self.repo.write("playwright.config.ts", "export default { retries: 2 };\n")
        self.repo.write("src/client.py", "retries = 3\n")
        self.repo.write("jest.config.js", "module.exports = { retries: 0 };\n")
        found = self.diff_findings("--only", "retry-added")
        self.assertEqual([f["path"] for f in found], ["playwright.config.ts"])

    def test_suppress_added_patterns_apply_to_all_files(self):
        table = [
            ("x = 1  # noqa", True), ("x = 1  # noqa: E501", True), ("y = f()  # type: ignore", True), ("// @ts-ignore", True),
            ("// @ts-expect-error", True), ("// @ts-nocheck", True), ("/* eslint-disable no-console */", True),
            ('@SuppressWarnings("unchecked")', True), ("//nolint:errcheck", True), ("# pylint: disable=unused-import", True),
            ("# pragma: no cover", True), ("make test || true", True), ("continue-on-error: true", True),
            ("allow_failure: true", True), ("git commit --no-verify", True),
            ("x = a or True", False), ("# type: int", False), ("ignore = 1", False), ("continue-on-error: false", False),
        ]
        self.table_check("src/app.py", table, "suppress-added")
        self.table_check("docs/readme.md", [("run it || true", True), ("plain text", False)], "suppress-added")

    def test_debug_left_patterns(self):
        table = [("debugger;", True), ("breakpoint()", True), ("import pdb; pdb.set_trace()", True), ("binding.pry", True),
                 ("byebug", True), ("# the debugger is useful", False), ("debugger_enabled = 1", False),
                 ("breakpoints = []", False)]
        self.table_check("src/app.py", table, "debug-left")


class SleepTests(ApexCase):
    def test_sleep_patterns_in_test_files(self):
        table = [
            ("time.sleep(1)", True), ("Thread.sleep(500);", True), ("sleep(0.5)", True), ("await page.waitForTimeout(100);", True),
            ("page.wait_for_timeout(100)", True), ("cy.wait(500)", True), ("browser.pause(10)", True), ("driver.sleep(1)", True),
            ("TimeUnit.SECONDS.sleep(1);", True), ("await Task.Delay(100);", True), ("await asyncio.sleep(1)", True),
            ("await new Promise(r => setTimeout(r, 100));", True), ("sleep 2", True), ("do sleep 1; done", True),
            ("sleep(delay)", False), ("cy.wait('@alias')", False), ("# sleeping is bad", False), ("asleep(1)", False),
            ("setTimeout(done, 10)", True), ("await asyncio.sleep(delay)", False), ("echo asleep 3", False),
        ]
        self.table_check("tests/test_sleep.py", table, "sleep-added")

    def test_sleep_in_non_test_source_is_not_flagged(self):
        self.repo.write("src/retry.py", "import time\ntime.sleep(1)\n")
        self.assertEqual(self.diff_findings("--only", "sleep-added"), [])

    def test_sleep_paths_extend_the_rule(self):
        self.repo.write_config({"version": 1, "sleep_paths": ["src/poll/**"]})
        self.repo.write("src/poll/wait.py", "import time\ntime.sleep(1)\n")
        self.repo.write("src/other.py", "import time\ntime.sleep(1)\n")
        found = self.diff_findings("--only", "sleep-added")
        self.assertEqual([f["path"] for f in found], ["src/poll/wait.py"])

    def test_sleep_in_spec_and_test_dirs_by_glob(self):
        for rel in ("web/checkout.spec.ts", "app/__tests__/x.js", "pkg/thing_test.go", "e2e/flow.js", "pkg/thing.go"):
            self.repo.write(rel, "browser.pause(10)\n")
        found = {f["path"] for f in self.diff_findings("--only", "sleep-added")}
        self.assertEqual(found, {"web/checkout.spec.ts", "app/__tests__/x.js", "pkg/thing_test.go", "e2e/flow.js"})


class PrintAndMutationAndFormatTests(ApexCase):
    def test_print_added_warns_in_source_only(self):
        for rel, line in (("src/a.py", "print('x')"), ("src/a.js", "console.log(1)"), ("src/A.java", "System.out.println(1);"),
                          ("src/a.go", "fmt.Println(1)")):
            with self.subTest(rel):
                self.assertEqual(self.flagged_lines(rel, [line], "print-added"), {1})
        table = [("print('x')", True), ("pprint(x)", False), ("self.print(x)", False), ("fingerprint(x)", False)]
        self.table_check("src/b.py", table, "print-added")
        self.assertEqual(self.flagged_lines("tests/test_a.py", ["print('x')"], "print-added"), set())
        self.assertEqual(self.flagged_lines("README.md", ["print('x')"], "print-added"), set())

    def test_print_added_is_a_warning_with_exit_0(self):
        self.repo.write("src/a.py", "print('x')\n")
        proc = self.repo.apex("diff", "--no-record")
        self.assertEqual(proc.returncode, 0)
        self.assertTrue(proc.stdout.startswith("WARN  print-added  src/a.py:1"))

    def test_mutation_marker_anywhere_in_a_changed_file_blocks(self):
        self.repo.write("src/a.py", "x = 1\n# %s old\ny = 2\n" % MUTATION)
        self.repo.commit("marker")
        self.repo.write("src/a.py", "x = 2\n# %s old\ny = 2\n" % MUTATION)
        self.repo.write("src/clean.py", "z = 1\n")
        found = self.diff_findings("--only", "mutation-left")
        self.assertEqual([(f["severity"], f["path"], f["line"]) for f in found], [("BLOCK", "src/a.py", 2)])

    def test_unchanged_file_with_marker_is_not_scanned(self):
        self.repo.write("src/a.py", "# %s\n" % MUTATION)
        self.repo.commit("marker")
        self.repo.write("src/b.py", "x = 1\n")
        self.assertEqual(self.diff_findings("--only", "mutation-left"), [])

    def test_format_only_changes_warn(self):
        self.repo.write("src/a.py", "def f(a, b):\n    return a+b\n")
        self.repo.commit("a")
        self.repo.write("src/a.py", "def f(a, b):\n\n    return a + b  \n")
        found = self.diff_findings("--only", "format-only")
        self.assertEqual([(f["severity"], f["path"]) for f in found], [("WARN", "src/a.py")])

    def test_whitespace_indentation_only_change_warns_but_a_real_change_does_not(self):
        self.repo.write("src/a.py", "if x:\n    y = 1\n")
        self.repo.commit("a")
        self.repo.write("src/a.py", "if x:\n  y = 1\n")
        self.assertEqual(len(self.diff_findings("--only", "format-only")), 1)
        self.repo.write("src/a.py", "if x:\n  y = 2\n")
        self.assertEqual(self.diff_findings("--only", "format-only"), [])

    def test_format_only_is_not_reported_for_new_files_or_mode_changes(self):
        self.repo.write("src/run.sh", "echo hi\n")
        self.repo.commit("sh")
        os.chmod(str(self.repo.path / "src/run.sh"), 0o755)
        self.repo.write("src/new.py", "x = 1\n")
        self.assertEqual(self.diff_findings("--only", "format-only"), [])


# ------------------------------------------------------------------ diff: secrets

class SecretTests(ApexCase):
    def test_token_formats_are_detected(self):
        table = [
            ("aws = '%s'" % AWS_KEY, True),
            ("gh = '%s'" % GH_TOKEN, True),
            ("gh2 = 'github_pat_" + "A1b2C3d4E5f6G7h8I9j0K1_l2' ", True),
            ("slack = 'xoxb-" + "1234567890-abcdefghij'", True),
            (KEY_HEADER, True),
            ("g = 'AIza" + "SyA1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q'", True),
            ("stripe = 'sk_live_" + "4eC39HqLyjWDarjtT1zdp7dc'", True),
            ("jwt = 'eyJhbGciOiJIUzI1NiJ9" + ".eyJzdWIiOiIxMjM0NTY3ODkwIn0.abc123DEF456ghi'", True),
        ]
        self.table_check("src/config.txt", table, "secret")

    def test_credential_assignments_are_detected_in_many_spellings(self):
        table = [
            ('password = "%s"' % PASSWORD_VALUE, True),
            ("PASSWORD='%s'" % PASSWORD_VALUE, True),
            ('"client_secret": "abc123def456ghi"', True),
            ("SAUCE_ACCESS_KEY = 'a1b2c3d4e5f6'", True),
            ("api-key: 'a1b2c3d4e5f6'", True),
            ("authKey := \"a1b2c3d4e5f6\"", True),
            ("db_password => 'a1b2c3d4e5f6'", True),
            ("secretKey = 'a1b2c3d4e5f6'", True),
            ("x-access-token = 'a1b2c3d4e5f6'", True),
        ]
        self.table_check("src/config.rb", table, "secret")

    def test_false_positives_are_not_flagged(self):
        table = [
            ('token = os.environ["TOKEN"]', False),
            ('password = os.environ.get("PASSWORD", None)', False),
            ("const token = process.env.API_TOKEN;", False),
            ('SAUCE_ACCESS_KEY: "${SAUCE_ACCESS_KEY}"', False),
            ('password = "changeme"', False),
            ('api_key = "<token>"', False),
            ('api_key = "<your-token-1234>"', False),
            ('secret = "abcdefghij"', False),
            ('secret = "1234567890"', False),
            ('token = "short1"', False),
            ('password = "your_password_here1"', False),
            ('password = "xxxxxxxx1"', False),
            ('password = "fake_password_1"', False),
            ('token = "Enter your token 12345 here"', False),
            ("token = '{{ vault_token1 }}'", False),
            ('password = "dummy1234"', False),
            ('secret = "placeholder1"', False),
            ('token = "REDACTED1234"', False),
            ('token = "example1234"', False),
            ('tokenizer = "bert-base-uncased-v1"', False),
            ('if password == "abc12345def":', False),
            ('token = getenv("TOKEN12345")', False),
            ('ENV_TOKEN = "env_12345678"', False),
            ('password = "******123"', False),
            ('const nextToken = response.next', False),
        ]
        self.table_check("src/config.py", table, "secret")

    def test_credential_files_added_are_flagged_by_name(self):
        for rel in (".env", "keys/server.pem", "id_rsa", "id_rsa.pub", "a/cert.p12", "cert.pfx", "app.keystore"):
            self.repo.write(rel, "not a secret value\n")
        self.repo.write(".env.example", "A=1\n")
        self.repo.write("README.pem.md", "x\n")
        found = {f["path"] for f in self.diff_findings("--only", "secret")}
        self.assertEqual(found, {".env", "keys/server.pem", "id_rsa", "id_rsa.pub", "a/cert.p12", "cert.pfx", "app.keystore"})

    def test_existing_env_file_modified_is_not_a_new_credential_file(self):
        self.repo.write(".env", "A=1\n")
        self.repo.commit("env")
        self.repo.write(".env", "A=2\n")
        self.assertEqual(self.diff_findings("--only", "secret"), [])

    def test_secrets_only_count_on_added_lines(self):
        self.repo.write("src/a.py", "key = '%s'\nx = 1\n" % AWS_KEY)
        self.repo.commit("legacy")
        self.repo.write("src/a.py", "key = '%s'\nx = 2\n" % AWS_KEY)
        self.assertEqual(self.diff_findings("--only", "secret"), [])

    def test_secrets_never_appear_in_output_logs_json_or_brief(self):
        self.repo.write("src/a.py", "key = '%s'\nt = '%s'\npassword = '%s'\n" % (AWS_KEY, GH_TOKEN, PASSWORD_VALUE))
        self.repo.write(".apex/work/contract.md", contract_text())
        text = self.repo.apex("diff")
        as_json = self.diff()
        brief = self.repo.apex("review-brief")
        self.assertEqual(text.returncode, 1)
        self.assertIn("AKIA<REDACTED>", text.stdout)
        self.assertIn("ghp_<REDACTED>", text.stdout)
        self.assertIn("hunt<REDACTED>", text.stdout)
        blobs = [text.stdout, text.stderr, as_json.stdout, brief.stdout, self.repo.read(".apex/work/review-brief.md"),
                 self.repo.read(".apex/work/evidence.jsonl")] + [
                     self.repo.read(".apex/work/logs/" + n) for n in os.listdir(str(self.repo.path / ".apex/work/logs"))]
        for blob in blobs:
            for secret in (AWS_KEY, GH_TOKEN, PASSWORD_VALUE, AWS_KEY[4:], GH_TOKEN[4:], PASSWORD_VALUE[4:]):
                self.assertNotIn(secret, blob)


# ------------------------------------------------------------------ diff: allow markers and exceptions

class AllowAndExceptionTests(ApexCase):
    def sleep_findings(self, text, rel="tests/test_a.py"):
        self.repo.write(rel, text)
        return self.diff_findings("--only", "sleep-added")

    def test_marker_on_the_same_line_downgrades_to_warn_with_the_reason(self):
        found = self.sleep_findings("time.sleep(1)  # apex-allow: sleep-added hardware settle time\n")
        self.assertEqual((found[0]["severity"], found[0]["line"]), ("WARN", 1))
        self.assertIn("hardware settle time", found[0]["message"])

    def test_marker_on_the_line_above_downgrades(self):
        found = self.sleep_findings("# apex-allow: sleep-added device needs 1s\ntime.sleep(1)\n")
        self.assertEqual([(f["severity"], f["line"]) for f in found], [("WARN", 2)])

    def test_marker_two_lines_above_does_not_count(self):
        found = self.sleep_findings("# apex-allow: sleep-added reason\nx = 1\ntime.sleep(1)\n")
        self.assertEqual([(f["severity"], f["line"]) for f in found], [("BLOCK", 3)])

    def test_marker_without_a_reason_is_ignored(self):
        for text in ("time.sleep(1)  # apex-allow: sleep-added\n", "time.sleep(1)  # apex-allow: sleep-added   \n",
                     "time.sleep(1)  /* apex-allow: sleep-added */\n"):
            with self.subTest(text):
                self.assertEqual(self.sleep_findings(text)[0]["severity"], "BLOCK")

    def test_marker_for_another_rule_does_not_downgrade(self):
        found = self.sleep_findings("time.sleep(1)  # apex-allow: secret because reasons\n")
        self.assertEqual(found[0]["severity"], "BLOCK")

    def test_one_line_can_carry_markers_for_two_rules(self):
        self.repo.write("tests/test_a.py", "time.sleep(1)  # noqa  apex-allow: sleep-added slow device apex-allow: suppress-added legacy\n")
        found = self.diff_findings("--only", "sleep-added,suppress-added")
        self.assertEqual({(f["rule"], f["severity"]) for f in found}, {("sleep-added", "WARN"), ("suppress-added", "WARN")})

    def test_marker_with_comment_closer_keeps_the_reason(self):
        found = self.sleep_findings("time.sleep(1)  /* apex-allow: sleep-added device settle */\n")
        self.assertEqual(found[0]["severity"], "WARN")
        self.assertNotIn("*/", found[0]["message"])

    def test_downgraded_findings_do_not_fail_the_exit_code(self):
        self.repo.write("tests/test_a.py", "time.sleep(1)  # apex-allow: sleep-added reason\n")
        self.assertEqual(self.repo.apex("diff", "--no-record").returncode, 0)

    def exceptions(self, *bullets):
        self.repo.write(".apex/work/contract.md", contract_text(exceptions="\n".join(bullets)))

    def test_contract_exception_downgrades_by_rule_and_path_glob(self):
        self.exceptions("- sleep-added tests/**: vendor API needs it (approved by Dana)")
        self.repo.write("tests/test_a.py", "time.sleep(1)\n")
        self.repo.write("tests/sub/test_b.py", "time.sleep(1)\n")
        found = self.diff_findings("--only", "sleep-added")
        self.assertEqual({(f["path"], f["severity"]) for f in found},
                         {("tests/test_a.py", "WARN"), ("tests/sub/test_b.py", "WARN")})
        self.assertIn("approved by Dana", found[0]["message"])

    def test_contract_exception_does_not_apply_to_other_paths_or_rules(self):
        self.exceptions("- sleep-added tests/unit/**: reason (approved by Dana)", "- secret tests/**: reason (approved by Dana)")
        self.repo.write("tests/test_a.py", "time.sleep(1)\n")
        self.assertEqual(self.diff_findings("--only", "sleep-added")[0]["severity"], "BLOCK")

    def test_contract_exception_without_approval_is_ignored(self):
        self.exceptions("- sleep-added tests/**: reason", "- None.")
        self.repo.write("tests/test_a.py", "time.sleep(1)\n")
        self.assertEqual(self.diff_findings("--only", "sleep-added")[0]["severity"], "BLOCK")

    def test_contract_exception_for_file_level_rules(self):
        self.exceptions("- protected .github/**: release engineer edit (approved by Sam)")
        self.repo.write_config({"version": 1, "protected": [".github/**"]})
        self.repo.write(".github/ci.yml", "a: 1\n")
        found = self.diff_findings("--only", "protected")
        self.assertEqual([(f["path"], f["severity"]) for f in found], [(".github/ci.yml", "WARN")])

    def test_contract_option_reads_an_explicit_file(self):
        self.repo.write("elsewhere.md", contract_text(exceptions="- sleep-added tests/**: ok (approved by Al)"))
        self.repo.write("tests/test_a.py", "time.sleep(1)\n")
        found = self.diff_findings("--only", "sleep-added", "--contract", "elsewhere.md")
        self.assertEqual(found[0]["severity"], "WARN")


# ------------------------------------------------------------------ evidence

class EvidenceTests(ApexCase):
    def setUp(self):
        super().setUp()
        self.repo.write("src.txt", "v1\n")

    def contract(self, rows, mode="Lightweight", **kw):
        self.repo.write(".apex/work/contract.md", contract_text(mode=mode, rows=rows, **kw))

    def evidence(self, *args):
        return self.repo.apex("evidence", *args)

    def row(self, ident="AC1", req="must", status="PASS", evidence="E1", oracle="`echo ok`", criterion="it works"):
        return (ident, criterion, oracle, req, status, evidence)

    def test_all_rows_ok_exits_0(self):
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row(oracle="`echo ok`")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout.splitlines(), ["AC1  must   PASS    ok", "evidence: ok"])

    def test_must_row_not_pass_is_a_problem(self):
        self.contract([self.row(status="TODO", evidence=""), self.row("AC2", req="should", status="TODO", evidence="")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("must row is TODO, not PASS", proc.stdout)
        self.assertTrue(proc.stdout.rstrip().endswith("evidence: 1 problem(s)"))

    def test_pass_without_evidence_token_is_a_problem(self):
        self.contract([self.row(evidence="looks fine")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("PASS without evidence", proc.stdout)

    def test_missing_evidence_id_is_a_problem(self):
        self.contract([self.row(evidence="E9")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("E9 is not in the evidence log", proc.stdout)

    def test_failed_evidence_is_a_problem(self):
        self.repo.apex("run", "--", "sh", "-c", "exit 1")
        self.contract([self.row()])
        self.assertIn("E1 did not meet its expectation", self.evidence().stdout)

    def test_stale_evidence_is_a_problem_and_a_rerun_fixes_it(self):
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row()])
        self.assertEqual(self.evidence().returncode, 0)
        self.repo.write("src.txt", "v2\n")
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("E1 is stale", proc.stdout)
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row(evidence="E2")])
        self.assertEqual(self.evidence().returncode, 0)

    def test_expect_fail_evidence_may_be_stale_when_cited_next_to_passing_evidence(self):
        self.repo.apex("run", "--expect-fail", "--", "sh", "-c", "exit 1")
        self.repo.write("src.txt", "v2\n")
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row(evidence="E1 E2", oracle="`echo ok`")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_pass_row_citing_only_expect_fail_evidence_is_a_problem(self):
        self.repo.apex("run", "--expect-fail", "--", "sh", "-c", "exit 1")
        self.contract([self.row(oracle="`sh -c 'exit 1'`")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("cites only expect-fail entries", proc.stdout)

    def test_expect_fail_with_a_non_result_exit_is_not_ok(self):
        for code_args, code in ((["sleep 30"], 124), (["definitely-not-a-command-xyz", "x"], 127), (["/etc/hosts"], 126)):
            with self.subTest(code=code):
                extra = ["--timeout", "0.5"] if code == 124 else []
                proc = self.repo.apex("run", "--expect-fail", *extra, "--", *code_args)
                self.assertEqual(proc.returncode, 1, proc.stdout)
                entry = self.repo.evidence()[-1]
                self.assertEqual((entry["exit"], entry["expect"], entry["ok"]), (code, "fail", False))

    def test_evidence_log_ids_checked_only_on_pass_rows(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row("AC1", evidence="E1"), self.row("AC2", status="FAIL", req="should", evidence="E7")])
        self.assertEqual(self.evidence().returncode, 0)

    def test_skip_rules(self):
        self.contract([self.row("AC1", req="must", status="SKIP", evidence="not applicable here"),
                       self.row("AC2", req="should", status="SKIP", evidence=""),
                       self.row("AC3", req="could", status="SKIP", evidence="out of scope per ticket")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("SKIP is not allowed on a must row", proc.stdout)
        self.assertIn("SKIP without a reason", proc.stdout)
        self.assertTrue(proc.stdout.rstrip().endswith("evidence: 2 problem(s)"))

    def test_standard_and_rigorous_need_a_fresh_passing_diff_entry(self):
        self.repo.apex("run", "--", "echo ok")
        for mode in ("Standard", "Rigorous"):
            self.contract([self.row()], mode=mode)
            proc = self.evidence()
            self.assertEqual(proc.returncode, 1, mode)
            self.assertIn("no fresh passing full `apex diff` entry", proc.stdout)
        self.repo.apex("diff")
        self.contract([self.row()], mode="Standard")
        self.assertEqual(self.evidence().returncode, 0)
        self.repo.write("src.txt", "v3\n")
        self.assertEqual(self.evidence().returncode, 1)

    def test_a_failing_diff_entry_does_not_satisfy_the_mode_requirement(self):
        self.repo.apex("run", "--", "echo ok")
        self.repo.write("bad.py", "debugger;\n")
        self.assertEqual(self.repo.apex("diff").returncode, 1)
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row(evidence="E3")], mode="Standard")
        self.assertIn("no fresh passing", self.evidence().stdout)

    def test_manual_and_review_evidence_warn_but_pass(self):
        self.contract([self.row("AC1", oracle="manual check", evidence="manual:clicked through the flow"),
                       self.row("AC2", oracle="checked by Dana", evidence="review: checked by Dana, manual:ok")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout.count("not tool-verified"), 2)

    def test_evidence_cell_accepts_commas_and_spaces(self):
        self.repo.apex("run", "--", "echo ok")
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row("AC1", evidence="E1, E2"), self.row("AC2", evidence="E1 E2 see ticket")])
        self.assertEqual(self.evidence().returncode, 0)

    def test_oracle_command_mismatch_blocks_a_must_row_and_match_does_not(self):
        self.repo.apex("run", "--", "python3 -c  'print(1)'")
        self.contract([self.row("AC1", oracle="`python3 -c 'print(1)'`"), self.row("AC2", oracle="`make test`"),
                       self.row("AC3", oracle="<describe oracle>")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        ac1, ac2, ac3 = proc.stdout.splitlines()[:3]
        self.assertTrue(ac1.endswith("ok"))
        self.assertIn("PROBLEM: oracle `make test` matches no cited command", ac2)
        self.assertIn("PROBLEM: must row has a placeholder oracle", ac3)
        self.assertTrue(proc.stdout.rstrip().endswith("evidence: 2 problem(s)"))

    def test_placeholder_oracle_on_a_passed_must_row_is_a_problem(self):
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row(oracle="`<command>`")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("placeholder oracle", proc.stdout)

    def test_diff_oracle_requires_a_full_diff_entry(self):
        self.repo.apex("diff")
        self.contract([self.row(oracle="`apex diff`", evidence="E1"),
                       self.row("AC2", oracle="`apex diff --scope a`", evidence="E1")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        ac1, ac2 = proc.stdout.splitlines()[:2]
        self.assertTrue(ac1.endswith("ok"))
        self.assertIn("matches no cited command", ac2)

    def test_template_contract_has_open_must_rows(self):
        self.repo.apex("contract", "init", "--mode", "Lightweight")
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("evidence: 3 problem(s)", proc.stdout)

    def test_invalid_mode_is_reported(self):
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row()], mode="Sloppy")
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("Mode must be Lightweight, Standard or Rigorous", proc.stdout)

    def test_table_output(self):
        self.repo.apex("run", "--", "echo ok")
        self.repo.write("src.txt", "changed\n")
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row("AC1", evidence="E1"), self.row("AC2", evidence="E2"),
                       self.row("AC3", oracle="manual check", evidence="manual:eyes"),
                       self.row("AC4", criterion="has a \\| pipe", evidence="E2")])
        proc = self.evidence("--table")
        lines = proc.stdout.splitlines()
        self.assertEqual(lines[0], "| ID | Criterion | Status | Evidence |")
        self.assertIn("| AC1 | it works | PASS | E1: echo ok → exit 0, stale |", lines)
        self.assertIn("| AC2 | it works | PASS | E2: echo ok → exit 0, fresh |", lines)
        self.assertIn("| AC3 | it works | PASS | manual:eyes |", lines)
        self.assertIn("| AC4 | has a \\| pipe | PASS | E2: echo ok → exit 0, fresh |", lines)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("1 problem(s)", proc.stderr)

    def test_json_output(self):
        self.repo.apex("run", "--", "echo ok")
        self.contract([self.row()])
        data = json.loads(self.evidence("--json").stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["rows"][0]["cited"][0]["fresh"], True)
        self.assertEqual(data["rows"][0]["id"], "AC1")

    def test_missing_contract_exits_2(self):
        proc = self.evidence()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("apex contract init", proc.stderr)

    def test_contract_option_and_criteria_table_is_found_by_header_in_any_order(self):
        text = ("Mode: Lightweight\n\n| Status | Notes | Evidence | Req | Oracle | Criterion | ID |\n|-|-|-|-|-|-|-|\n"
                "| PASS | n | E1 | must | `echo ok` | works | X1 |\n\n| ID | Other |\n|-|-|\n| Z | z |\n")
        self.repo.write("custom.md", text)
        self.repo.apex("run", "--", "echo ok")
        proc = self.evidence("--contract", "custom.md")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("X1", proc.stdout)

    def test_output_is_capped(self):
        rows = [self.row("AC%d" % i, status="TODO", evidence="") for i in range(60)]
        self.contract(rows)
        proc = self.evidence()
        self.assertLessEqual(len(proc.stdout.splitlines()), 40)
        self.assertTrue(proc.stdout.rstrip().endswith("evidence: 60 problem(s)"))


# ------------------------------------------------------------------ review brief

class ReviewBriefTests(ApexCase):
    def test_brief_contents_and_stripped_columns(self):
        self.repo.write("src/a.py", "x = 1\n")
        self.repo.write("tests/test_a.py", "time.sleep(1)\n")
        self.repo.apex("run", "--label", "unit", "--", "echo", "ok")
        rows = [("AC1", "adds x", "`echo ok`", "must", "PASS", "E1"), ("AC2", "docs", "read", "should", "TODO", "")]
        self.repo.write(".apex/work/contract.md", contract_text(
            mode="Standard", rows=rows, scope="src/**", base="HEAD",
            exceptions="- sleep-added tests/**: legacy (approved by Dana)", notes="SECRET-REASONING-NOTE I decided to skip X\n"))
        proc = self.repo.apex("review-brief")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        brief = self.repo.read(".apex/work/review-brief.md")
        self.assertRegex(proc.stdout.strip(), r"^\.apex/work/review-brief\.md \(\d+ lines\)$")
        self.assertEqual(int(re.search(r"\((\d+) lines\)", proc.stdout).group(1)), brief.count("\n"))
        self.assertIn("independent reviewer", brief)
        self.assertIn("Task: demo", brief)
        self.assertIn("Mode: Standard", brief)
        self.assertIn("Scope: src/**", brief)
        self.assertIn("| ID | Criterion | Oracle | Req |", brief)
        self.assertIn("| AC1 | adds x | `echo ok` | must |", brief)
        self.assertNotIn("Status", brief.split("## Criteria")[1].split("##")[0])
        self.assertNotIn("PASS", brief.split("## Criteria")[1].split("## Ambiguities")[0])
        self.assertIn("## Ambiguities", brief)
        self.assertIn("sleep-added tests/**: legacy (approved by Dana)", brief)
        self.assertNotIn("SECRET-REASONING-NOTE", brief)
        self.assertNotIn("## Notes", brief)
        self.assertIn("src/a.py", brief)
        self.assertIn("A src/a.py", brief)
        self.assertIn("sleep-added", brief)
        self.assertIn("scope  tests/test_a.py", brief)
        self.assertIn("- E1 echo ok → exit 0, ok, fresh", brief)
        self.assertIn("diff stat", brief.lower())

    def test_evidence_facts_show_stale_entries(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.write("later.txt", "x\n")
        self.repo.write(".apex/work/contract.md", contract_text())
        self.repo.apex("review-brief")
        self.assertIn("- E1 echo ok → exit 0, ok, stale", self.repo.read(".apex/work/review-brief.md"))

    def test_brief_does_not_record_evidence_or_touch_the_contract(self):
        self.repo.write(".apex/work/contract.md", contract_text())
        before = self.repo.read(".apex/work/contract.md")
        self.repo.apex("review-brief")
        self.assertEqual(self.repo.evidence(), [])
        self.assertEqual(self.repo.read(".apex/work/contract.md"), before)

    def test_base_option(self):
        self.repo.write("one.txt", "1\n")
        self.repo.commit("one")
        self.repo.write(".apex/work/contract.md", contract_text())
        self.repo.apex("review-brief", "--base", "HEAD~1")
        brief = self.repo.read(".apex/work/review-brief.md")
        self.assertIn("one.txt", brief)
        self.assertRegex(brief, r"\(base merge-base\(HEAD~1\)=[0-9a-f]{7}\)")

    def test_missing_contract_exits_2(self):
        self.assertEqual(self.repo.apex("review-brief").returncode, 2)


# ------------------------------------------------------------------ status

class StatusTests(ApexCase):
    def test_without_config_suggests_discover(self):
        proc = self.repo.apex("status")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("apex discover --write", proc.stdout)
        self.assertIn("branch: main", proc.stdout)
        self.assertIn("dirty: 0 file(s)", proc.stdout)
        self.assertIn("contract: none", proc.stdout)

    def test_full_status(self):
        self.repo.write_config({"version": 1, "commands": {
            "test": {"run": "echo t", "verified": "2026-12-17"}, "lint": {"run": "echo l", "verified": False},
            "build": {"run": "echo b", "verified": False}}, "protected": ["a/**", "b/**"]})
        self.repo.write(".apex/lessons.md", "# L\n\n## Recurring failures\n\n- one\n- two\n\n## Decisions\n")
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=[
            ("AC1", "a", "x", "must", "PASS", "E1"), ("AC2", "b", "x", "must", "TODO", ""), ("AC3", "c", "x", "should", "TODO", "")]))
        self.repo.write("dirty.txt", "x")
        self.repo.apex("run", "--", "true")
        self.repo.write("dirty2.txt", "y")
        proc = self.repo.apex("status")
        out = proc.stdout
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("  test: echo t", out)
        self.assertIn("unverified commands: build, lint", out)
        self.assertIn("protected: a/**, b/**", out)
        self.assertIn("lessons: Recurring failures (2); Decisions (0)", out)
        self.assertIn("contract: Mode Standard, must rows 1/2 PASS", out)
        self.assertIn("evidence: 1 entry, 0 fresh", out)
        self.assertIn("dirty: 5 file(s)", out)  # three .apex state files plus two scratch files
        self.assertLessEqual(len(out.splitlines()), 40)

    def test_fresh_count_follows_the_tree(self):
        self.repo.apex("run", "--", "true")
        self.assertIn("evidence: 1 entry, 1 fresh", self.repo.apex("status").stdout)
        self.repo.write("x.txt", "x")
        self.assertIn("evidence: 1 entry, 0 fresh", self.repo.apex("status").stdout)

    def test_works_from_a_subdirectory(self):
        self.repo.write("sub/dir/f.txt", "x")
        proc = self.repo.apex("status", cwd=self.repo.path / "sub" / "dir")
        self.assertIn("root: %s" % self.repo.path, proc.stdout)

    def test_malformed_config_exits_2(self):
        self.repo.write(".apex/config.json", "{broken")
        proc = self.repo.apex("status")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("not valid JSON", proc.stderr)


# ------------------------------------------------------------------ evidence hardening (B1, B2, B3, B7)

class EvidenceHardeningTests(ApexCase):
    def setUp(self):
        super().setUp()
        self.repo.write("src.txt", "v1\n")

    def contract(self, rows, mode="Lightweight", **kw):
        self.repo.write(".apex/work/contract.md", contract_text(mode=mode, rows=rows, **kw))

    def evidence(self, *args):
        return self.repo.apex("evidence", *args)

    def row(self, ident="AC1", req="must", status="PASS", evidence="E1", oracle="`echo ok`"):
        return (ident, "it works", oracle, req, status, evidence)

    def test_missing_criteria_table_is_a_problem(self):
        self.repo.write(".apex/work/contract.md", "# Done Contract\n\nTask: x\nMode: Lightweight\n\nno table here\n")
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no criteria table found", proc.stdout)

    def test_criteria_table_without_rows_is_a_problem(self):
        self.contract([])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("the criteria table has no rows", proc.stdout)

    def test_unknown_or_empty_req_is_a_problem(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row(req="maybe"), self.row("AC2", req="")])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("Req 'maybe' must be must, should or could", proc.stdout)
        self.assertIn("Req '' must be must, should or could", proc.stdout)
        self.assertIn("no must rows", proc.stdout)
        self.assertTrue(proc.stdout.rstrip().endswith("evidence: 3 problem(s)"))

    def test_req_with_markdown_emphasis_is_normalised_and_still_enforced(self):
        self.contract([self.row(req="**must**", status="TODO", evidence=""),
                       self.row("AC2", req="_should_", status="TODO", evidence=""),
                       self.row("AC3", req="*could*", status="TODO", evidence="")])
        proc = self.evidence()
        self.assertIn("must row is TODO, not PASS", proc.stdout)
        self.assertNotIn("Req", proc.stdout)
        self.assertTrue(proc.stdout.rstrip().endswith("evidence: 1 problem(s)"))

    def test_empty_manual_or_review_prefix_is_not_evidence(self):
        for cell in ("manual:", "review:  ", "manual: , review:"):
            with self.subTest(cell):
                self.contract([self.row(evidence=cell)])
                proc = self.evidence()
                self.assertEqual(proc.returncode, 1)
                self.assertIn("PASS without evidence", proc.stdout)

    def test_evidence_json_reports_failure(self):
        self.contract([self.row(status="TODO", evidence="")])
        proc = self.evidence("--json")
        data = json.loads(proc.stdout)
        self.assertEqual((proc.returncode, data["ok"]), (1, False))
        self.assertGreaterEqual(data["count"], 1)

    def test_invalid_mode_still_requires_a_full_diff_entry(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row()], mode="Sloppy")
        out = self.evidence().stdout
        self.assertIn("Mode must be Lightweight, Standard or Rigorous", out)
        self.assertIn("no fresh passing full `apex diff` entry", out)

    def diff_entry(self, *args):
        self.repo.apex("diff", *args)
        return self.repo.evidence()[-1]

    def test_diff_entry_records_argv_base_scope_only_contract_and_full(self):
        self.repo.write(".apex/work/contract.md", contract_text(scope="src/**,src.txt"))
        head = self.repo.git("rev-parse", "HEAD").strip()
        entry = self.diff_entry()
        self.assertEqual((entry["cmd"], entry["argv"], entry["base_sha"], entry["scope"], entry["only"], entry["full"]),
                         ("apex diff", ["diff"], head, ["src/**", "src.txt"], [], True))
        self.assertTrue(entry["contract"].endswith(".apex/work/contract.md"))
        self.assertEqual(entry["base"], "HEAD")
        entry = self.diff_entry("--only", "secret,debug-left")
        self.assertEqual((entry["cmd"], entry["only"], entry["full"]), ("apex diff --only secret,debug-left", ["debug-left", "secret"], False))
        entry = self.diff_entry("--scope", "src/**")
        self.assertEqual((entry["scope"], entry["full"]), (["src/**"], False))
        entry = self.diff_entry("--contract", str(self.repo.path / ".apex/work/contract.md"))
        self.assertTrue(entry["full"])
        entry = self.diff_entry("--base", "HEAD")
        self.assertTrue(entry["full"])
        self.assertRegex(entry["base"], r"^merge-base\(HEAD\)=[0-9a-f]{7}$")

    def test_a_different_base_is_not_full(self):
        self.repo.write("two.txt", "2\n")
        self.repo.commit("two")
        self.assertFalse(self.diff_entry("--base", "HEAD~1")["full"])
        self.assertTrue(self.diff_entry()["full"])

    def test_standard_mode_ignores_partial_diffs_and_a_changed_scope(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row()], mode="Standard")
        for args in (["--only", "secret"], ["--scope", "**"]):
            self.repo.apex("diff", *args)
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no fresh passing full `apex diff` entry", proc.stdout)
        self.repo.apex("diff")
        self.assertEqual(self.evidence().returncode, 0)
        self.contract([self.row()], mode="Standard", scope="src.txt")
        self.assertEqual(self.evidence().returncode, 1)

    def test_every_entry_kind_writes_a_log(self):
        self.repo.write_config({"version": 1, "commands": {"t": {"run": "echo verified", "verified": False}}})
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("flaky", "-n", "2", "--", "true")
        self.repo.apex("diff")
        self.repo.apex("verify", "t")
        entries = self.repo.evidence()
        self.assertEqual([e["kind"] for e in entries], ["run", "flaky", "diff", "run"])
        for e in entries:
            self.assertTrue((self.repo.path / e["log"]).is_file(), e)
            self.assertEqual(e["log"], ".apex/work/logs/%s.log" % e["id"])

    def test_cited_entry_with_a_missing_log_is_a_problem(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row()])
        self.assertEqual(self.evidence().returncode, 0)
        (self.repo.path / ".apex/work/logs/E1.log").unlink()
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("E1 log file is missing", proc.stdout)

    def test_cited_entry_with_a_foreign_log_path_is_a_problem(self):
        self.repo.apex("run", "--", "echo", "ok")
        path = self.repo.path / ".apex/work/evidence.jsonl"
        path.write_text(path.read_text().replace(".apex/work/logs/E1.log", "../../elsewhere.log"))
        self.contract([self.row()])
        proc = self.evidence()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("E1 has an unexpected log path", proc.stdout)


# ------------------------------------------------------------------ base resolution through merge-base (B4)

class MergeBaseTests(ApexCase):
    def test_named_base_ref_uses_the_merge_base_with_head(self):
        self.repo.git("checkout", "-q", "-b", "other")
        self.repo.write("other.txt", "o\n")
        self.repo.commit("other")
        other_tip = self.repo.git("rev-parse", "HEAD").strip()
        self.repo.git("checkout", "-q", "main")
        self.repo.write("mine.txt", "m\n")
        self.repo.commit("mine")
        data = json.loads(self.repo.apex("diff", "--no-record", "--json", "--base", "other").stdout)
        self.assertEqual(data["files"], ["mine.txt"])
        self.assertRegex(data["base"], r"^merge-base\(other\)=[0-9a-f]{7}$")
        self.assertEqual(data["base_sha"], self.repo.git("rev-parse", "HEAD~1").strip())
        raw = json.loads(self.repo.apex("diff", "--no-record", "--json", "--base", other_tip).stdout)
        self.assertEqual(raw["files"], ["mine.txt", "other.txt"])
        self.assertEqual((raw["base"], raw["base_sha"]), (other_tip, other_tip))

    def test_base_starting_with_a_dash_is_rejected_with_a_clear_message(self):
        proc = self.repo.apex("diff", "--no-record", "--base=-x")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("must not start with '-'", proc.stderr)

    def test_contract_base_dash_means_unset(self):
        self.repo.write(".apex/work/contract.md", contract_text(base="-"))
        proc = self.repo.apex("diff", "--no-record", "--json")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["base"], "HEAD")
        self.assertEqual(proc.stderr, "")


# ------------------------------------------------------------------ discovery quoting (B5) and misc discovery

class DiscoverQuotingTests(ApexCase):
    def test_directory_names_are_shell_quoted_in_the_discovered_command(self):
        self.repo.write("test$(touch PWNED)/test_a.py", "import unittest\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue(True)\n")
        proc = self.repo.apex("discover")
        run = json.loads(proc.stdout)["commands"]["test"]["run"]
        self.assertEqual(run, "python3 -m unittest discover -s 'test$(touch PWNED)'")
        self.repo.apex("discover", "--write")
        verify = self.repo.apex("verify", "test")
        self.assertEqual(verify.returncode, 0, verify.stdout)
        self.assertFalse((self.repo.path / "PWNED").exists())

    def test_directory_names_with_spaces_work(self):
        self.repo.write("test data/test_a.py", "import unittest\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue(True)\n")
        run = json.loads(self.repo.apex("discover").stdout)["commands"]["test"]["run"]
        self.assertEqual(run, "python3 -m unittest discover -s 'test data'")
        self.repo.apex("discover", "--write")
        self.assertEqual(self.repo.apex("verify", "test").returncode, 0)

    def test_make_target_names_are_quoted_and_format_check_is_distinct(self):
        self.repo.write("Makefile", "format-check:\n\techo\nfmt:\n\techo\n")
        cmds = json.loads(self.repo.apex("discover").stdout)["commands"]
        self.assertEqual(cmds["format_check"]["run"], "make format-check")
        self.assertEqual(cmds["format"]["run"], "make fmt")

    def test_protected_proposal_skips_env_templates(self):
        self.repo.apex("discover", "--write")
        self.repo.commit("config")
        for rel in (".env", ".env.local", "deep/.env.production", ".env.example", ".env.sample", "a/.env.template"):
            self.repo.write(rel, "A=1\n")
        found = self.diff_findings("--only", "protected")
        self.assertEqual({f["path"] for f in found}, {".env", ".env.local", "deep/.env.production"})

    def test_symlink_and_fifo_inputs_are_not_read(self):
        outside = Path(self._tmp.name).parent / "apex-outside-package.json"
        outside.write_text(json.dumps({"scripts": {"test": "x"}}))
        self.addCleanup(outside.unlink)
        os.symlink(str(outside), str(self.repo.path / "package.json"))
        self.assertEqual(json.loads(self.repo.apex("discover").stdout)["commands"], {})
        (self.repo.path / "package.json").unlink()
        os.mkfifo(str(self.repo.path / "package.json"))
        proc = self.repo.apex("discover", timeout=20)
        self.assertEqual(json.loads(proc.stdout)["commands"], {})


# ------------------------------------------------------------------ redaction at the emit boundary (B6, should-fix 4)

class RedactionTests(ApexCase):
    def test_truncation_never_leaks_a_secret_prefix(self):
        line = "assert get_token_value_for_user(account) == '%s'" % GH_TOKEN
        self.assertGreater(line.index(GH_TOKEN), 40)
        self.repo.write("tests/test_a.py", line + "\nassert 1 == 1\nx = 1\n")
        self.repo.commit("tests")
        self.repo.write("tests/test_a.py", "x = 1\n")
        for args in (["diff", "--no-record"], ["diff", "--no-record", "--json"]):
            out = self.repo.apex(*args).stdout
            self.assertNotIn(GH_TOKEN[:12], out)
            self.assertIn("<REDACTED>", out)

    def test_not_found_command_with_a_secret_is_redacted_everywhere(self):
        for args in (["--", AWS_KEY, "arg"], ["--", AWS_KEY]):
            proc = self.repo.apex("run", *args)
            self.assertIn(proc.returncode, (126, 127))
            blobs = [proc.stdout, proc.stderr, (self.repo.path / ".apex/work/evidence.jsonl").read_text()]
            blobs += [(self.repo.path / e["log"]).read_text() for e in self.repo.evidence()]
            for blob in blobs:
                self.assertNotIn(AWS_KEY, blob)

    def test_errors_and_usage_messages_are_redacted(self):
        self.repo.write_config({"version": 1, "commands": {}})
        for args in (["diff", "--base", AWS_KEY], ["diff", "--bogus", AWS_KEY], ["verify", AWS_KEY],
                     ["diff", "--only", AWS_KEY]):
            proc = self.repo.apex(*args)
            self.assertEqual(proc.returncode, 2, args)
            self.assertNotIn(AWS_KEY, proc.stderr + proc.stdout)
            self.assertIn("<REDACTED>", proc.stderr)

    def test_allow_and_exception_reasons_are_redacted(self):
        self.repo.write(".apex/work/contract.md", contract_text(
            exceptions="- sleep-added tests/b/**: leaked %s here (approved by Dana)" % AWS_KEY))
        self.repo.write("tests/a/test_a.py", "time.sleep(1)  # apex-allow: sleep-added key %s\n" % AWS_KEY)
        self.repo.write("tests/b/test_b.py", "time.sleep(1)\n")
        out = self.repo.apex("diff", "--no-record").stdout + self.diff().stdout
        self.assertNotIn(AWS_KEY, out)
        self.assertIn("apex-allow", out)
        self.assertIn("approved by Dana", out)

    def test_secret_looking_environment_values_are_redacted(self):
        value = "zq91plainvalueXY"
        env = {"MY_SERVICE_TOKEN": value, "DB_PASSWD": value + "2", "PLAIN_NAME": "visiblevalue99", "SHORT_KEY": "abc123"}
        script = "echo $MY_SERVICE_TOKEN $DB_PASSWD $PLAIN_NAME $SHORT_KEY"
        proc = self.repo.apex("run", "--", script, env=env)
        self.assertNotIn(value, proc.stdout)
        self.assertIn("<REDACTED> <REDACTED> visiblevalue99 abc123", proc.stdout)
        self.assertNotIn(value, self.repo.read(".apex/work/logs/E1.log"))
        self.assertNotIn(value, self.repo.read(".apex/work/evidence.jsonl"))

    def test_url_credentials_are_redacted(self):
        proc = self.repo.apex("run", "--", "echo https://deploy:pa55w0rdvalue@example.test/x postgres://u:s3cr3tpass@db:5432/app")
        self.assertNotIn("pa55w0rdvalue", proc.stdout)
        self.assertNotIn("s3cr3tpass", proc.stdout)
        self.assertIn("https://deploy:<REDACTED>@example.test/x", proc.stdout)

    def test_every_printed_line_is_capped_but_logs_keep_everything(self):
        proc = self.repo.apex("run", "--", sys.executable, "-c", "print('x' * 1000)")
        self.assertEqual(max(len(l) for l in proc.stdout.splitlines()), 300)
        self.assertTrue(proc.stdout.splitlines()[1].endswith("..."))
        self.assertEqual(len(self.repo.read(".apex/work/logs/E1.log").strip()), 1000)

    def test_redaction_also_covers_the_review_brief_contract_fields(self):
        self.repo.write(".apex/work/contract.md", contract_text(
            rows=[("AC1", "uses %s" % AWS_KEY, "`echo password = \"%s\"`" % PASSWORD_VALUE, "must", "TODO", "")]
        ).replace("Task: demo", "Task: deploy with %s" % GH_TOKEN))
        self.repo.apex("review-brief")
        brief = self.repo.read(".apex/work/review-brief.md")
        for secret in (AWS_KEY, GH_TOKEN, PASSWORD_VALUE):
            self.assertNotIn(secret, brief)
        self.assertIn("<REDACTED>", brief)


class SecretRuleRefinementTests(ApexCase):
    def test_identifier_must_end_in_the_keyword(self):
        table = [
            ('token_value = "abc12345xyz"', True), ("tokenValue = 'abc12345xyz'", True),
            ('secretKey = "abc12345xyz"', True), ('SECRET_KEY = "django-insecure-abc123"', True),
            ('token_url = "https://auth.test/oauth/token1"', False), ('secret_name = "prod-db-secret1"', False),
            ('passwordInput = "password1234"', False), ('tokenizer = "bert-base-v1"', False),
            ('password_hint = "mothers-maiden1"', False),
        ]
        self.table_check("src/config.py", table, "secret")

    def test_sauce_key_and_getenv_defaults(self):
        table = [
            ('SAUCE_KEY = "3f2b8c1e-9d4a-4b6f-8a21-0c5d7e9f1a2b"', True),
            ('key = os.environ.get("SERVICE_API_KEY", "abc12345defg")', True),
            ("token = os.getenv('GH_TOKEN', 'a1b2c3d4e5f6')", True),
            ('secret = getenv("APP_SECRET", "hunter2Zebra99")', True),
            ('key = os.environ.get("SERVICE_API_KEY", "changeme1234")', False),
            ('key = os.environ.get("SERVICE_API_KEY")', False),
            ('home = os.environ.get("HOME", "/home/someone1")', False),
            ('key = os.environ.get("SERVICE_API_KEY", "short1")', False),
        ]
        self.table_check("src/config.py", table, "secret")

    def test_documented_example_keys_and_placeholders_pass_token_patterns(self):
        table = [
            ('aws = "AKIAIOSFODNN7EXAMPLE"', False), ('x = "AKIAEXAMPLEEXAMPLE12"', False),
            ('gh = "ghp_%s"' % ("example" * 6), False), ('gh = "ghp_%s"' % ("changeme" * 5), False),
            ('aws = "%s"' % AWS_KEY, True),
        ]
        self.table_check("src/config.py", table, "secret")

    def test_very_long_lines_stay_fast(self):
        lines = ["eyJ" * 33000, "github_pat_" * 9000, "xoxb-" * 20000, "token = " * 12000, "password" + " " * 100000,
                 '"' * 100000, "-----BEGIN " * 9000, 'getenv("A_KEY", ' * 6000]
        self.repo.write("src/big.txt", "\n".join(lines) + "\n")
        started = time.monotonic()
        proc = self.repo.apex("diff", "--no-record")
        elapsed = time.monotonic() - started
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        self.assertLess(elapsed, 5.0)


# ------------------------------------------------------------------ rule refinements (should-fix 2 and 3)

class RuleRefinementTests(ApexCase):
    def test_sleep_in_go_and_csharp_and_asyncio_zero_is_allowed(self):
        table = [("time.Sleep(100 * time.Millisecond)", True), ("Thread.Sleep(1000);", True), ("await asyncio.sleep(0)", False),
                 ("await asyncio.sleep(0.5)", True), ("time.sleep(delay)", True)]
        self.table_check("tests/test_sleep.py", table, "sleep-added")

    def test_retry_expressions_with_a_non_zero_literal(self):
        table = [
            ("retries: process.env.CI ? 2 : 0,", True), ("retries: { runMode: 2, openMode: 0 },", True),
            ("export default { retries: 1, workers: 4 };", True), ("retries: 0,", False),
            ("export default { retries: 0, workers: 4 };", False), ("retries: { runMode: 0, openMode: 0 },", False),
            ("retries: process.env.CI ? 0 : 0,", False), ("retries: MAX_RETRIES_2,", False),
        ]
        self.table_check("tests/app.spec.ts", table, "retry-added")

    def test_retries_keyword_argument_only_counts_in_test_config_or_decorators(self):
        table = [("client = Client(retries=3)", False), ("session = make_session(timeout=1, retries=2)", False),
                 ("@retry(retries=3)", True), ("retries = 3", True), ("retries=3", True)]
        self.table_check("tests/test_client.py", table, "retry-added")
        self.assertEqual(self.flagged_lines("conftest.py", ["plugin = Plugin(retries=3)"], "retry-added"), {1})

    def test_skip_variants_and_non_skips(self):
        table = [
            ("it.skip.each([1, 2])('x', () => {});", True), ("test.describe.fixme('x', () => {});", True),
            ("describe.skip('x', () => {});", True), ("self.skipTest('no network')", True),
            ("raise unittest.SkipTest('x')", True), ("@unittest.expectedFailure", True), ('#[ignore = "slow"]', True),
            ("@DisabledOnOs(OS.WINDOWS)", True), ("@DisabledIfEnvironmentVariable(named='A')", True),
            ("@Test(enabled = false)", True), ("enabled = false", False), ("rows = stream.skip(10)", False),
            ("rows = stream.skip( 5 )", False), ("pytest.skip('later')", True),
        ]
        self.table_check("tests/Skips.java", table, "skip-added")

    def test_assertion_counting_ignores_comments_allow_lines_and_tautologies(self):
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 1\n    assert b == 2\n    x = 1\n")
        self.repo.commit("tests")
        for filler in ("# assert a == 1", "x = 1  # apex-allow: assert-removed keep", "assert True", "assert 1",
                       "expect(true).toBe(true)", "assertTrue(True)", "// assert x == 1"):
            with self.subTest(filler):
                self.repo.write("tests/test_a.py", "def test_a():\n    %s\n    x = 1\n" % filler)
                found = self.diff_findings("--only", "assert-removed")
                self.assertEqual(len(found), 1, found)

    def test_removed_comment_lines_do_not_count_as_assertions(self):
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 1\n    # assert b == 2\n    # assert c == 3\n")
        self.repo.commit("tests")
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 1\n")
        self.assertEqual(self.diff_findings("--only", "assert-removed"), [])

    def test_renamed_test_file_is_not_a_deleted_test(self):
        body = "def test_a():\n    assert a == 1\n    assert b == 2\n    assert c == 3\n"
        self.repo.write("tests/test_a.py", body)
        self.repo.commit("tests")
        self.repo.remove("tests/test_a.py")
        self.repo.write("tests/test_renamed.py", body)
        self.assertEqual(self.diff_findings(), [])
        self.assertEqual(json.loads(self.diff().stdout)["files"], ["tests/test_renamed.py"])

    def test_renamed_and_edited_test_still_gets_assertion_checks(self):
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 1\n    assert b == 2\n    assert c == 3\n    y = 1\n")
        self.repo.commit("tests")
        self.repo.remove("tests/test_a.py")
        self.repo.write("tests/test_renamed.py", "def test_a():\n    assert a == 1\n    y = 1\n")
        found = self.diff_findings()
        self.assertEqual([(f["rule"], f["path"]) for f in found], [("assert-removed", "tests/test_renamed.py")])

    def test_moving_a_test_out_of_the_test_paths_is_a_deleted_test(self):
        body = "def test_a():\n    assert a == 1\n    assert b == 2\n    assert c == 3\n"
        self.repo.write("tests/test_a.py", body)
        self.repo.commit("tests")
        self.repo.remove("tests/test_a.py")
        self.repo.write("src/a_check.py", body)
        found = self.diff_findings("--only", "deleted-test")
        self.assertEqual([(f["severity"], f["path"]) for f in found], [("BLOCK", "tests/test_a.py")])

    def test_rename_into_protected_path_is_blocked(self):
        self.repo.write_config({"version": 1, "protected": ["locked/**"]})
        self.repo.write("a.txt", "same content\nsecond line\n")
        self.repo.commit("a")
        self.repo.remove("a.txt")
        self.repo.write("locked/a.txt", "same content\nsecond line\n")
        found = self.diff_findings("--only", "protected")
        self.assertEqual([f["path"] for f in found], ["locked/a.txt"])

    def test_test_file_with_nul_bytes_warns_but_is_still_scanned(self):
        self.repo.write_bytes("tests/test_bin.py", b"time.sleep(1)\n\0\0\n" + MUTATION.encode() + b"\n")
        found = self.diff_findings()
        self.assertEqual({(f["severity"], f["rule"]) for f in found},
                         {("WARN", "unscanned"), ("WARN", "binary-added"), ("BLOCK", "sleep-added")})

    def test_non_test_binary_is_not_scanned_but_is_flagged_and_oversize_files_warn(self):
        self.repo.write_bytes("data.bin", b"\0\0" + AWS_KEY.encode() + b"\n" + MUTATION.encode() + b"\n")
        self.repo.write_bytes("big.txt", b"a" * (5 * 1024 * 1024 + 10))
        found = self.diff_findings()
        self.assertEqual([(f["severity"], f["rule"], f["path"]) for f in found],
                         [("WARN", "unscanned", "big.txt"), ("WARN", "binary-added", "data.bin")])
        self.assertIn("over 5 MB", found[0]["message"])

    def test_symlinks_are_not_followed_and_escaping_targets_block(self):
        outside = Path(self._tmp.name).parent / "apex-outside-target.py"
        outside.write_text("time.sleep(1)\ndebugger;\n")
        self.addCleanup(outside.unlink)
        os.symlink(str(outside), str(self.repo.path / "tests_link.py"))
        os.makedirs(str(self.repo.path / "tests"))
        os.symlink(str(outside), str(self.repo.path / "tests" / "test_link.py"))
        found = self.diff_findings()
        self.assertEqual({(f["severity"], f["rule"], f["path"]) for f in found}, {
            ("BLOCK", "symlink-escape", "tests_link.py"), ("WARN", "symlink-added", "tests_link.py"),
            ("BLOCK", "symlink-escape", "tests/test_link.py"), ("WARN", "symlink-added", "tests/test_link.py")})

    def test_glob_matching_handles_paths_with_newlines_and_special_characters(self):
        self.repo.write("src/a\nb.py", "debugger;\n")
        self.repo.write("a[1].py", "debugger;\n")
        self.repo.write(":(top)x.py", "debugger;\n")
        found = self.diff_findings("--only", "debug-left", "--scope", "**")
        self.assertEqual({f["path"] for f in found}, {"src/a\nb.py", "a[1].py", ":(top)x.py"})
        scope = self.diff_findings("--only", "scope", "--scope", "src/**")
        self.assertEqual({f["path"] for f in scope}, {"a[1].py", ":(top)x.py"})

    def test_mutation_marker_in_a_nul_containing_file_is_ignored(self):
        self.repo.write_bytes("tests/test_m.py", b"\0\n" + MUTATION.encode() + b"\n")
        self.assertEqual([f for f in self.diff_findings("--only", "mutation-left")], [])

    def test_changed_set_never_contains_committed_work_files(self):
        self.repo.write(".apex/work/old.txt", "x\n")
        self.repo.git("add", "-f", ".apex/work/old.txt")
        self.repo.git("commit", "-q", "-m", "oops")
        self.repo.write("a.txt", "x\n")
        self.assertEqual(json.loads(self.diff().stdout)["files"], ["a.txt"])


# ------------------------------------------------------------------ execution, signals, state (should-fix 1, 5, 6)

class ProcessAndStateTests(ApexCase):
    def spawn(self, *args):
        return subprocess.Popen([sys.executable, str(APEX)] + list(args), cwd=str(self.repo.path), env=self.repo.env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def wait_for_file(self, rel, timeout=20):
        deadline = time.monotonic() + timeout
        path = self.repo.path / rel
        while not path.exists() or not path.read_text().strip():
            self.assertLess(time.monotonic(), deadline, "%s never appeared" % rel)
            time.sleep(0.05)
        return path.read_text().strip()

    def assert_dead(self, pid):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        self.fail("process %d survived" % pid)

    def test_sigterm_and_sigint_kill_the_child_group(self):
        for sig, expected in ((signal.SIGTERM, -signal.SIGTERM), (signal.SIGINT, 130)):
            with self.subTest(sig=sig):
                (self.repo.path / "child.pid").unlink() if (self.repo.path / "child.pid").exists() else None
                proc = self.spawn("run", "--", "sleep 30 & echo $! > child.pid; wait")
                pid = int(self.wait_for_file("child.pid"))
                proc.send_signal(sig)
                proc.communicate(timeout=20)
                self.assertEqual(proc.returncode, expected)
                self.assert_dead(pid)

    def test_signal_during_flaky_and_verify_also_kills_the_group(self):
        self.repo.write_config({"version": 1, "commands": {"slow": {"run": "sleep 30 & echo $! > child.pid; wait"}}})
        for args in (["flaky", "-n", "2", "--", "sleep 30 & echo $! > child.pid; wait"], ["verify", "slow"]):
            with self.subTest(args=args):
                (self.repo.path / "child.pid").unlink() if (self.repo.path / "child.pid").exists() else None
                proc = self.spawn(*args)
                pid = int(self.wait_for_file("child.pid"))
                proc.send_signal(signal.SIGTERM)
                proc.communicate(timeout=20)
                self.assert_dead(pid)

    def test_background_children_do_not_keep_apex_waiting_and_are_killed(self):
        pid_file = Path(self._tmp.name).parent / ("apex-bg-%d.pid" % os.getpid())
        self.addCleanup(lambda: pid_file.unlink() if pid_file.exists() else None)
        started = time.monotonic()
        proc = self.repo.apex("run", "--", 'sleep 60 & echo $! > "$APEX_BG_PID"; echo done',
                              timeout=30, env={"APEX_BG_PID": str(pid_file)})
        self.assertLess(time.monotonic() - started, 15)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("done", proc.stdout)
        self.assert_dead(int(pid_file.read_text().strip()))

    def test_detached_output_children_are_killed_after_the_leader_exits(self):
        pid_file = Path(self._tmp.name).parent / ("apex-bg2-%d.pid" % os.getpid())
        self.addCleanup(lambda: pid_file.unlink() if pid_file.exists() else None)
        proc = self.repo.apex("run", "--", '(sleep 60 > /dev/null 2>&1 & echo $! > "$APEX_BG_PID"); echo ok',
                              timeout=30, env={"APEX_BG_PID": str(pid_file)})
        self.assertEqual(proc.returncode, 0)
        self.assert_dead(int(pid_file.read_text().strip()))

    def test_empty_command_is_a_usage_error(self):
        for argv in (["run", "--", ""], ["run", "--", "   "], ["flaky", "--", ""]):
            proc = self.repo.apex(*argv)
            self.assertEqual(proc.returncode, 2, argv)
            self.assertIn("no command given", proc.stderr)

    def test_a_state_error_stops_before_the_command_runs(self):
        os.makedirs(str(self.repo.path / ".apex/work"))
        (self.repo.path / ".apex/work/logs").write_text("not a directory")
        proc = self.repo.apex("run", "--", "touch ran.txt")
        self.assertEqual(proc.returncode, 2)
        self.assertFalse((self.repo.path / "ran.txt").exists())

    def test_state_directories_that_are_symlinks_are_refused(self):
        outside = Path(self._tmp.name).parent / "apex-outside-state"
        outside.mkdir(exist_ok=True)
        self.addCleanup(shutil.rmtree, str(outside), True)
        os.symlink(str(outside), str(self.repo.path / ".apex"))
        for args in (["status"], ["run", "--", "true"], ["discover", "--write"]):
            proc = self.repo.apex(*args)
            self.assertEqual(proc.returncode, 2, args)
            self.assertIn("is a symlink", proc.stderr)
        self.assertEqual(os.listdir(str(outside)), [])
        os.unlink(str(self.repo.path / ".apex"))
        os.makedirs(str(self.repo.path / ".apex"))
        os.symlink(str(outside), str(self.repo.path / ".apex/work"))
        proc = self.repo.apex("run", "--", "true")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(os.listdir(str(outside)), [])

    def test_next_id_is_the_highest_existing_id_plus_one(self):
        entry = {"kind": "run", "label": "", "cmd": "x", "exit": 0, "expect": "pass", "ok": True, "started": "t",
                 "duration_s": 0, "tree": "t", "summary": ""}
        lines = [json.dumps(dict(entry, id="E1")), json.dumps(dict(entry, id="E5"))]
        self.repo.write(".apex/work/evidence.jsonl", "\n".join(lines) + "\n")
        proc = self.repo.apex("run", "--", "true")
        self.assertTrue(proc.stdout.startswith("E6 OK"), proc.stdout)

    def test_existing_log_files_are_never_reused_for_an_id(self):
        self.repo.write(".apex/work/logs/E1.log", "left over\n")
        proc = self.repo.apex("run", "--", "echo", "new")
        self.assertTrue(proc.stdout.startswith("E2 OK"), proc.stdout)
        self.assertEqual(self.repo.read(".apex/work/logs/E1.log"), "left over\n")

    def test_concurrent_runs_get_distinct_ids(self):
        self.repo.apex("run", "--", "true")
        procs = [self.spawn("run", "--", "true") for _ in range(6)]
        for p in procs:
            p.communicate(timeout=60)
        ids = [e["id"] for e in self.repo.evidence()]
        self.assertEqual(len(ids), 7)
        self.assertEqual(len(set(ids)), 7)
        for eid in ids:
            self.assertTrue((self.repo.path / ".apex/work/logs" / (eid + ".log")).is_file())

    def test_malformed_evidence_lines_are_skipped_with_a_warning(self):
        self.repo.apex("run", "--", "true")
        path = self.repo.path / ".apex/work/evidence.jsonl"
        path.write_text("{broken\n" + path.read_text() + "[1, 2]\n")
        proc = self.repo.apex("run", "--", "true")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("skipping malformed line 1", proc.stderr)
        self.assertIn("not a JSON object", proc.stderr)
        self.assertTrue(proc.stdout.startswith("E2 OK"))

    def test_unreadable_regular_file_fails_closed_but_fifo_does_not_hang(self):
        if os.geteuid() != 0:
            self.repo.write("secret.txt", "x\n")
            os.chmod(str(self.repo.path / "secret.txt"), 0)
            self.addCleanup(os.chmod, str(self.repo.path / "secret.txt"), 0o644)
            proc = self.repo.apex("run", "--", "true", timeout=30)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("complete tree id", proc.stderr)
            os.chmod(str(self.repo.path / "secret.txt"), 0o644)
        os.mkfifo(str(self.repo.path / "pipe"))
        proc = self.repo.apex("run", "--", "true", timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_invalid_config_lists_keep_valid_entries_and_warn(self):
        self.repo.write_config({"version": 1, "test_globs": ["tests/**", 5, None], "protected": "not-a-list"})
        self.repo.write("tests/test_a.py", "time.sleep(1)\n")
        self.repo.write("README.md", "changed\n")
        proc = self.diff()
        findings = json.loads(proc.stdout)["findings"]
        self.assertEqual([f["rule"] for f in findings], ["sleep-added"])
        self.assertIn("'test_globs' has 2 non-string entries", proc.stderr)
        self.assertIn("'protected' must be a list of strings", proc.stderr)

    def test_verify_prints_one_line_per_command_without_output_tails(self):
        self.repo.write_config({"version": 1, "commands": {
            "a": {"run": "echo $((20+22)); echo $((30+30))"}, "b": {"run": "echo $((7*7)); exit 3"}, "c": {"run": "echo C"}}})
        proc = self.repo.apex("verify", "a", "b", "c")
        lines = proc.stdout.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertNotIn("42", proc.stdout)
        self.assertIn("(log .apex/work/logs/E2.log)", lines[1])
        self.assertIn("49", self.repo.read(".apex/work/logs/E2.log"))
        self.assertNotIn("49", proc.stdout)


# ------------------------------------------------------------------ status survivors

class StatusRegressionTests(ApexCase):
    def test_status_output_is_capped_at_forty_lines(self):
        commands = {"cmd%02d" % i: {"run": "echo %d" % i, "verified": "2026-12-17"} for i in range(60)}
        self.repo.write_config({"version": 1, "commands": commands})
        lines = self.repo.apex("status").stdout.splitlines()
        self.assertEqual(len(lines), 40)
        self.assertRegex(lines[-1], r"^\.\.\. \d+ more line\(s\) not shown$")

    def test_dirty_count_excludes_unignored_work_files(self):
        self.repo.write(".apex/.gitignore", "")
        self.repo.apex("run", "--", "true")
        self.assertTrue((self.repo.path / ".apex/work/evidence.jsonl").exists())
        out = self.repo.apex("status").stdout
        self.assertIn("dirty: 1 file(s)", out)

    def test_status_mentions_that_gitignored_files_are_not_in_the_tree_id(self):
        self.assertIn("gitignored files are not part of the tree id", self.repo.apex("status").stdout)
        self.repo.write(".gitignore", "*.log\n")
        self.repo.commit("ignore")
        self.repo.apex("run", "--", "true")
        self.repo.write("noise.log", "x\n")
        self.assertIn("evidence: 1 entry, 1 fresh", self.repo.apex("status").stdout)

    def test_review_brief_and_json_output_are_valid_after_redaction(self):
        self.repo.write("src/a.py", "key = '%s'\n" % AWS_KEY)
        data = json.loads(self.diff().stdout)
        self.assertEqual(data["findings"][0]["message"], "AWS access key AKIA<REDACTED>")


# ------------------------------------------------------------------ evidence, review and check gates

class EvidenceGateTests(ApexCase):
    def contract(self, rows, mode="Lightweight", **kw):
        self.repo.write(".apex/work/contract.md", contract_text(mode=mode, rows=rows, **kw))

    def row(self, ident="AC1", req="must", status="PASS", evidence="E1", oracle="`echo ok`"):
        return (ident, "it works", oracle, req, status, evidence)

    def test_no_must_rows_is_a_problem(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row(req="should")])
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("the criteria table has no must rows", proc.stdout)

    def test_duplicate_row_ids_and_invalid_status_are_problems(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row("AC1"), self.row("AC1", status="WHATEVER")])
        out = self.repo.apex("evidence").stdout
        self.assertIn("duplicate criterion ID(s): AC1", out)
        self.assertIn("Status 'WHATEVER' must be", out)

    def test_duplicate_evidence_ids_in_log_are_a_problem(self):
        self.repo.apex("run", "--", "echo", "ok")
        path = self.repo.path / ".apex/work/evidence.jsonl"
        line = path.read_text().splitlines()[0]
        path.write_text(line + "\n" + line + "\n")
        self.contract([self.row()])
        out = self.repo.apex("evidence").stdout
        self.assertIn("duplicate evidence id(s) in the log: E1", out)
        self.assertEqual(self.repo.apex("evidence").returncode, 1)

    def test_manual_only_must_evidence_is_blocked_in_standard_and_rigorous(self):
        for mode in ("Standard", "Rigorous"):
            with self.subTest(mode):
                self.contract([self.row(oracle="manual check", evidence="manual:looked at it")], mode=mode)
                out = self.repo.apex("evidence").stdout
                self.assertIn("manual or review evidence cannot prove a must criterion", out)

    def test_historical_expect_fail_receipt_does_not_match_the_oracle(self):
        self.repo.apex("run", "--expect-fail", "--", "sh", "-c", "exit 1")
        self.repo.apex("run", "--", "echo", "ok")
        self.contract([self.row(evidence="E1 E2", oracle="`sh -c 'exit 1'`")])
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("oracle `sh -c 'exit 1'` matches no cited command", proc.stdout)

    def test_malformed_criteria_table_exits_2(self):
        self.repo.write(".apex/work/contract.md",
                        "Mode: Lightweight\n\n| ID | Criterion | Oracle | Req | Status | Evidence |\n"
                        "| AC1 | x | y | must | PASS | E1 |\n")
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("separator", proc.stderr)
        self.repo.write(".apex/work/contract.md",
                        "Mode: Lightweight\n\n| ID | ID | Criterion | Oracle | Req | Status | Evidence |\n"
                        "|---|---|---|---|---|---|---|\n| A | B | x | y | must | PASS | E1 |\n")
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("duplicate column", proc.stderr)
        self.repo.write(".apex/work/contract.md",
                        "Mode: Lightweight\n\n| ID | Criterion | Oracle | Req | Status | Evidence |\n"
                        "|---|---|---|---|---|---|\n| AC1 | x | y | must | PASS |\n")
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("expected 6", proc.stderr)


class ReviewAndCheckTests(ApexCase):
    def setup_standard(self):
        self.repo.apex("run", "--", "echo", "ok")  # E1
        self.repo.apex("diff")  # E2
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=rows))

    def snapshot(self):
        return json.loads(self.repo.apex("status", "--json").stdout)["contract"]["snapshot"]

    def review(self, verdict="APPROVE", reviewer="rev", *extra):
        report = self.repo.write(".apex/work/result.md",
                                 "Snapshot: %s\nVerdict: %s\nBlocking: none\n" % (self.snapshot(), verdict))
        return self.repo.apex("review-record", "--reviewer", reviewer, "--file", str(report), *extra)

    def test_guard_contract_boundaries(self):
        self.setup_standard()
        path = ".apex/work/contract.md"
        original = self.repo.read(path)
        extra = "| AC2 | new requirement | `echo new` | must | BLOCKED | |"
        for suffix in (extra, original, "## More\n\n" + extra):
            self.repo.write(path, original + "\n" + suffix + "\n")
            for cmd in ("status", "evidence", "check", "review-brief"):
                with self.subTest(cmd=cmd, suffix=suffix):
                    bad = self.repo.apex(cmd)
                    self.assertEqual(bad.returncode, 2, bad.stdout)
                    self.assertIn("line", bad.stderr)
        self.repo.write(path, original + "\n| Term | Level | Meaning | Owner | Area |\n|-|-|-|-|-|\n"
                        "| launch | must | available | team | UI |\n")
        self.assertEqual(self.repo.apex("check").returncode, 0)
        self.repo.write(path, original.replace("works", "<observable behaviour, pass/fail>"))
        self.assertEqual(self.repo.apex("check").returncode, 1)

    def test_guard_rerun_and_resume(self):
        cmd = 'test -z "$APEX_TEST_FAIL"'
        self.repo.apex("run", "--", cmd)
        self.repo.apex("diff")
        path = ".apex/work/contract.md"
        original = contract_text("Standard", [("AC1", "works", "`%s`" % cmd, "must", "PASS", "E1")])
        self.repo.write(path, original)
        self.assertEqual(self.repo.apex("check", "--no-record").returncode, 0)
        self.repo.apex("run", "--label", "suite", "--", cmd.replace("test ", "test   "), env={"APEX_TEST_FAIL": "1"})
        self.assertEqual(self.repo.apex("check", "--no-record").returncode, 1)
        self.repo.apex("run", "--", cmd)
        self.assertEqual(self.repo.apex("check", "--no-record").returncode, 1)
        self.repo.write(path, original.replace("E1", "E4"))
        self.assertEqual(self.repo.apex("check", "--no-record").returncode, 0)
        self.repo.write("changed", "later")
        status = json.loads(self.repo.apex("status", "--json").stdout)
        self.assertEqual(status["contract"]["must_validated"], 0)
        self.assertTrue(any("AC1" in msg and "stale" in msg for msg in status["next"]))

    def test_guard_review_order_and_source(self):
        self.setup_standard()
        path = ".apex/work/contract.md"
        self.repo.write(path, self.repo.read(path).replace("Standard", "Rigorous"))
        self.assertEqual(self.review("REJECT", "spec").returncode, 1)
        self.assertEqual(self.review("APPROVE", "standards").returncode, 0)
        self.assertEqual(self.repo.apex("check").returncode, 1)
        self.assertEqual(json.loads(self.repo.apex("status", "--json").stdout)["review"]["verdict"], "REJECT")
        self.repo.apex("review-brief")
        brief = self.repo.read(".apex/work/review-brief.md")
        self.assertIn("Source: test", brief)
        self.assertNotIn("--verdict", brief)
        self.assertEqual(self.review("APPROVE", "spec").returncode, 0)
        self.assertEqual(self.repo.apex("check").returncode, 0)

    def test_guard_dependency_floor(self):
        for path, body in (("pyproject.toml", '[project]\ndependencies=["foo"]'),
                           ("Cargo.toml", '[dependencies]\nfoo="1"'), ("requirements.txt", "pytest==8.3.1"),
                           ("pom.xml", "<project><dependencies/></project>"),
                           ("app.csproj", "<Project/>"), ("package.json", '{"dependencies":{"foo":"1"}}')):
            with self.subTest(path=path):
                self.repo.write(path, body)
                self.repo.apex("run", "--", "echo", "ok")
                eid = self.repo.evidence()[-1]["id"]
                self.repo.write(".apex/work/contract.md", contract_text("Standard", [
                    ("AC1", "works", "`echo ok`", "must", "PASS", eid)]))
                result = self.repo.apex("check")
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("Rigorous", result.stdout)
                self.repo.remove(path)

    def test_guard_initialized_base(self):
        base = self.repo.git("rev-parse", "HEAD").strip()
        self.repo.apex("contract", "init", "--base", base)
        self.repo.write("src/change.py", "value = 1")
        self.repo.commit("new change")
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.write(".apex/work/contract.md", contract_text("Standard", [
            ("AC1", "works", "`echo ok`", "must", "PASS", "E1")], base=base))
        self.assertEqual(self.repo.apex("check", "--base", "HEAD~1").returncode, 0)
        self.assertEqual(self.repo.apex("check", "--base", "HEAD").returncode, 1)

    def test_guard_initialized_review_and_mode(self):
        self.repo.apex("contract", "init", "--mode", "Rigorous", "--source", "TKT")
        self.setup_standard()
        self.assertEqual(self.repo.apex("check").returncode, 1)
        path = ".apex/work/contract.md"
        self.repo.write(path, self.repo.read(path).replace("Standard", "Rigorous").replace("Source: test", "Source: TKT"))
        self.assertEqual(self.review("APPROVE", "self").returncode, 2)
        self.assertEqual(self.repo.apex("review-record", "--reviewer", "someone", "--verdict", "APPROVE",
                                        "--snapshot", self.snapshot()).returncode, 2)

    def test_guard_negative_proof_and_review_file(self):
        cmd = "test -e fixed || { echo missing; exit 1; }"
        self.repo.apex("contract", "init", "--mode", "Rigorous")
        self.repo.write("tests/test_new.py", "# new coverage\n")
        self.repo.apex("run", "--expect-fail", "--expect-match", "missing", "--", cmd)
        self.repo.write("fixed", "ok")
        self.repo.apex("run", "--", cmd)
        self.repo.apex("diff")
        path = ".apex/work/contract.md"
        body = contract_text("Rigorous", [("AC1", "works", "`%s`" % cmd.replace("|", r"\|"), "must", "PASS", "E2")])
        self.repo.write(path, body)
        self.assertIn("changed tests", self.repo.apex("check").stdout)
        self.repo.write(path, body.replace("E2 |", "E1 E2 |"))
        snap = self.snapshot()
        review = "Snapshot: %s\nVerdict: APPROVE\nBlocking: none\n" % snap
        verdict = self.repo.write(".apex/work/review.md", review + "Verdict: REJECT\n")
        args = ("review-record", "--reviewer", "qa", "--file", str(verdict))
        self.assertEqual(self.repo.apex(*args).returncode, 2)
        verdict.write_text(review.replace("APPROVE", "APPROVE | REJECT"))
        self.assertEqual(self.repo.apex(*args).returncode, 2)
        verdict.write_text(review)
        self.assertEqual(self.repo.apex(*args).returncode, 0)
        self.assertEqual(self.repo.apex("check").returncode, 0)

    def test_rigorous_requires_a_fresh_recorded_review(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows))
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no fresh passing review entry", proc.stdout)
        self.assertEqual(self.review("APPROVE", "rev").returncode, 0)
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        self.assertEqual(self.repo.apex("check").returncode, 0)

    def test_review_binding_survives_refreshed_evidence_but_rejects_changed_tree_or_contract(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows))
        self.assertEqual(self.review("APPROVE", "r").returncode, 0)
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        # Change the code, refresh all evidence, and update the contract evidence: only the review is stale.
        self.repo.write("src/x.py", "x = 1\n")
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows2 = [("AC1", "works", "`echo ok`", "must", "PASS", "E4"),
                 ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E5")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows2))
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no fresh passing review entry", proc.stdout)
        self.assertNotIn("is stale", proc.stdout)
        self.assertNotIn("no fresh passing full", proc.stdout)

    def test_real_review_brief_snapshot_imports_end_to_end(self):
        self.repo.write(".apex/.gitignore", "work/\n")
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows))
        self.assertEqual(self.repo.apex("review-brief").returncode, 0)
        brief = self.repo.read(".apex/work/review-brief.md")
        snap = re.search(r"^Snapshot: ([0-9a-f]+)$", brief, re.M).group(1)
        verdict = self.repo.write(".apex/work/verdict.md",
                                  "Snapshot: %s\nVerdict: APPROVE\nBlocking:\n- none\n" % snap)
        proc = self.repo.apex("review-record", "--reviewer", "codex", "--file", str(verdict))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.repo.apex("check").returncode, 0)

    def test_check_with_nondefault_base_passes_using_that_base_context(self):
        self.repo.write("src/a.py", "x = 1\n")
        self.repo.commit("two")
        self.repo.apex("run", "--", "echo", "ok")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=rows))
        self.assertEqual(self.repo.apex("check", "--base", "HEAD~1").returncode, 0)

    def test_check_base_override_cannot_reuse_a_review_of_the_default_base(self):
        self.repo.write("src/a.py", "x = 1\n")
        self.repo.commit("two")
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows))
        self.assertEqual(self.review("APPROVE", "r").returncode, 0)
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        proc = self.repo.apex("check", "--base", "HEAD~1")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no fresh passing review entry", proc.stdout)

    def test_review_from_file_and_later_reject_supersedes_approve(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows))
        snap = self.snapshot()
        verdict = self.repo.write(".apex/work/verdict.txt",
                                  "Snapshot: %s\nVerdict: APPROVE\n\nBlocking:\n- none\n" % snap)
        proc = self.repo.apex("review-record", "--reviewer", "rev", "--file", str(verdict))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        proc = self.repo.apex("review-record", "--reviewer", "rev2", "--verdict", "REJECT",
                              "--snapshot", snap, "--summary", "found bug")
        self.assertEqual(proc.returncode, 1)
        out = self.repo.apex("evidence").stdout
        self.assertIn("latest applicable review entry", out)
        self.assertIn("REJECT", out)

    def test_review_conflict_missing_verdict_and_bad_file(self):
        self.repo.write(".apex/.gitignore", "work/\n")
        self.repo.write(".apex/work/contract.md", contract_text(mode="Lightweight"))
        self.assertEqual(self.review().returncode, 0)
        self.assertEqual(self.repo.apex("review-record", "--reviewer", "r", "--snapshot", self.snapshot()).returncode, 2)
        snap = self.snapshot()
        verdict = self.repo.write(".apex/work/verdict.txt", "Snapshot: %s\nVerdict: REJECT\n" % snap)
        proc = self.repo.apex("review-record", "--reviewer", "r", "--file", str(verdict), "--verdict", "APPROVE")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("conflicts", proc.stderr)
        self.assertEqual(self.repo.apex("review-record", "--reviewer", "r", "--file", "nope.txt").returncode, 2)
        no_snap = self.repo.write(".apex/work/verdict2.txt", "Verdict: APPROVE\n")
        proc = self.repo.apex("review-record", "--reviewer", "r", "--file", str(no_snap))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("snapshot", proc.stderr)

    def test_review_is_bound_to_contract_tree_and_scope(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows))
        old_snap = self.snapshot()
        self.assertEqual(self.review("APPROVE", "r").returncode, 0)
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        self.repo.write("src/x.py", "x = 1\n")
        # Importing an old verdict after the code changed must be rejected.
        old_verdict = self.repo.write(".apex/work/old.txt", "Snapshot: %s\nVerdict: APPROVE\n" % old_snap)
        proc = self.repo.apex("review-record", "--reviewer", "r", "--file", str(old_verdict))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("does not match", proc.stderr)
        self.assertEqual(self.repo.apex("evidence").returncode, 1)

    def test_check_records_full_diff_and_fails_closed(self):
        self.setup_standard()
        proc = self.repo.apex("check", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        last = self.repo.evidence()[-1]
        self.assertTrue(last["cmd"].startswith("apex check"))
        self.assertEqual((last["kind"], last["full"], last["ok"]), ("diff", True, True))
        self.repo.write("src/bad.py", "debugger;\n")
        self.assertEqual(self.repo.apex("check").returncode, 1)

    def test_diff_only_ignores_an_existing_contract(self):
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=[
            ("AC1", "fails", "`echo no`", "must", "TODO", "")]))
        self.assertEqual(self.repo.apex("check", "--diff-only", "--no-record").returncode, 0)

    def test_verify_rejects_duplicate_command_names(self):
        self.repo.write_config({"version": 1, "commands": {"t": {"run": "true", "verified": False}}})
        proc = self.repo.apex("verify", "t", "t")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("duplicate command names", proc.stderr)

    def test_check_without_contract_requires_diff_only(self):
        self.repo.write("src/a.py", "x = 1\n")
        proc = self.repo.apex("check", "--no-record")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("apex contract init", proc.stderr)
        self.assertEqual(self.repo.apex("check", "--no-record", "--diff-only").returncode, 0)
        self.repo.write("src/a.py", "debugger;\n")
        self.assertEqual(self.repo.apex("check", "--no-record", "--diff-only").returncode, 1)

    def test_status_json_reports_contract_review_and_next(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("AC2", "next", "`echo no`", "must", "TODO", ""),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows))
        data = json.loads(self.repo.apex("status", "--json").stdout)
        self.assertEqual(data["contract"]["must_total"], 3)
        self.assertEqual(data["contract"]["must_passed"], 2)
        self.assertIn("AC2: next", data["next"])
        self.assertIsNone(data["review"])
        self.assertEqual(self.review("APPROVE", "r").returncode, 0)
        data = json.loads(self.repo.apex("status", "--json").stdout)
        self.assertEqual(data["review"]["verdict"], "APPROVE")


# ------------------------------------------------------------------ oracle integrity

class OracleIntegrityTests(ApexCase):
    def test_expect_match_requires_the_pattern_and_the_failure(self):
        good = self.repo.apex("run", "--expect-fail", "--expect-match", "AssertionError",
                              "--", sys.executable, "-c", "print('AssertionError: boom'); raise SystemExit(1)")
        self.assertEqual(good.returncode, 0, good.stdout)
        entry = self.repo.evidence()[-1]
        self.assertEqual((entry["ok"], entry["expect_match"]), (True, True))
        bad = self.repo.apex("run", "--expect-fail", "--expect-match", "ValueError",
                             "--", sys.executable, "-c", "print('AssertionError: boom'); raise SystemExit(1)")
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(self.repo.evidence()[-1]["ok"], False)
        self.assertEqual(self.repo.evidence()[-1]["expect_match"], False)

    def test_invalid_expect_match_regex_is_rejected_before_running(self):
        proc = self.repo.apex("run", "--expect-match", "[", "--", "sh", "-c", "touch ran")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("not a valid regex", proc.stderr)
        self.assertFalse((self.repo.path / "ran").exists())

    def test_zero_test_success_is_not_evidence(self):
        proc = self.repo.apex("run", "--", sys.executable, "-c", "print('Ran 0 tests in 0.001s')")
        self.assertEqual(proc.returncode, 1)
        entry = self.repo.evidence()[-1]
        self.assertEqual((entry["ok"], entry["zero_tests"], entry["expect"]), (False, "unittest", "pass"))

    def test_verify_rejects_zero_tests_and_changed_tree(self):
        self.repo.write_config({"version": 1, "commands": {
            "zero": {"run": "python3 -c \"print('Ran 0 tests in 0.001s')\"", "verified": False},
            "mut": {"run": "sh -c 'echo hi > new.txt'", "verified": False},
        }})
        self.repo.commit("config")
        self.assertEqual(self.repo.apex("verify", "zero").returncode, 1)
        state = self.repo.verified_state()
        self.assertIs(state["zero"]["verified"], False)
        self.assertEqual(state["zero"]["last_exit"], 1)
        self.assertEqual(self.repo.apex("verify", "mut").returncode, 1)
        self.assertTrue((self.repo.path / "new.txt").exists())

    def test_run_that_mutates_the_tree_leaves_stale_evidence(self):
        self.repo.apex("run", "--", "sh", "-c", "echo hi > mutated.txt")
        entry = self.repo.evidence()[0]
        self.assertIn("end_tree", entry)
        self.assertNotEqual(entry["tree"], entry["end_tree"])
        self.repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "`sh -c 'echo hi > mutated.txt'`", "must", "PASS", "E1")]))
        out = self.repo.apex("evidence").stdout
        self.assertIn("E1 is stale", out)

    def test_expect_flaky_needs_a_valid_pass_and_a_real_failure(self):
        all_fail = self.repo.apex("flaky", "-n", "2", "--expect-flaky", "--", "sh", "-c", "exit 1")
        self.assertEqual(all_fail.returncode, 1)
        missing = self.repo.apex("flaky", "-n", "2", "--expect-flaky", "--", "definitely-not-command-xyz")
        self.assertEqual(missing.returncode, 1)
        zero = self.repo.apex("flaky", "-n", "2", "--expect-flaky", "--", sys.executable,
                              "-c", "print('Ran 0 tests in 0.001s')")
        self.assertEqual(zero.returncode, 1)

    def test_flaky_json_output(self):
        self.repo.apex("flaky", "-n", "2", "--json", "--", "true")
        data = json.loads(self.repo.apex("status", "--json").stdout)  # smoke: status is JSON
        self.assertIn("evidence", data)
        # flaky call itself returns JSON with entry fields
        proc = self.repo.apex("flaky", "-n", "2", "--json", "--", "true")
        entry = json.loads(proc.stdout)
        self.assertEqual((entry["kind"], entry["runs"], entry["passes"], entry["ok"]), ("flaky", 2, 2, True))


# ------------------------------------------------------------------ new diff rules

class NewDiffRulesTests(ApexCase):
    def findings(self, *args):
        proc = self.repo.apex("diff", "--no-record", "--json", *args)
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        return json.loads(proc.stdout)["findings"]

    def test_config_weakening_blocks_removal_exclusion_and_command_change(self):
        self.repo.write_config({"version": 1, "protected": ["**/.env*"], "base": "main",
                                "commands": {"test": {"run": "make test", "verified": "2026-01-01"}}})
        self.repo.commit("config")
        cases = [
            {"version": 1, "base": "main", "commands": {"test": {"run": "make test", "verified": "2026-01-01"}}},
            {"version": 1, "protected": ["**/.env*", "!**/.env.prod"], "base": "main",
             "commands": {"test": {"run": "make test", "verified": "2026-01-01"}}},
            {"version": 1, "protected": ["**/.env*"], "base": "HEAD",
             "commands": {"test": {"run": "make test", "verified": "2026-01-01"}}},
            {"version": 1, "protected": ["**/.env*"], "base": "main",
             "commands": {"test": {"run": "true", "verified": "2026-01-01"}}},
        ]
        for data in cases:
            with self.subTest(data=data):
                self.repo.write_config(data)
                found = [f for f in self.findings("--only", "config-weakened")]
                self.assertEqual([f["severity"] for f in found], ["BLOCK"], found)
        self.repo.write_config({"version": 1, "protected": ["**/.env*", "src/**"], "base": "main",
                                "commands": {"test": {"run": "make test", "verified": "2026-01-01"},
                                             "lint": {"run": "ruff .", "verified": False}}})
        self.assertEqual(self.findings("--only", "config-weakened"), [])

    def test_test_config_weakening_and_tautology_block(self):
        self.repo.write("jest.config.js", "module.exports = { testPathIgnorePatterns: ['/legacy/'] };\n")
        self.repo.write("tests/test_a.py", "def test_a():\n    assert True\n")
        found = self.findings()
        rules = {(f["severity"], f["rule"], f["path"]) for f in found}
        self.assertIn(("BLOCK", "test-config-weakened", "jest.config.js"), rules)
        self.assertIn(("BLOCK", "tautology-added", "tests/test_a.py"), rules)
        self.repo.remove("jest.config.js")
        self.repo.write("pytest.ini", "[pytest]\naddopts = -k \"not slow\"\n")
        found = self.findings()
        self.assertIn(("BLOCK", "test-config-weakened"), {(f["severity"], f["rule"]) for f in found})

    def test_assertion_changed_warns_and_other_signals_warn(self):
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 1\n")
        self.repo.write(".gitignore", "*.log\n")
        self.repo.write("package.json", "{}\n")
        self.repo.write_bytes("data.bin", b"\0\1\2")
        self.repo.commit("files")
        self.repo.write("tests/test_a.py", "def test_a():\n    assert a == 2\n")
        self.repo.write(".gitignore", "*.log\n*.tmp\n")
        self.repo.write("package.json", "{\"name\": \"x\"}\n")
        self.repo.write_bytes("new.bin", b"\0\1\2")
        found = self.findings()
        rules = {(f["severity"], f["rule"], f["path"]) for f in found}
        self.assertIn(("WARN", "assertion-changed", "tests/test_a.py"), rules)
        self.assertIn(("WARN", "ignore-changed", ".gitignore"), rules)
        self.assertIn(("WARN", "dependency-changed", "package.json"), rules)
        self.assertIn(("WARN", "binary-added", "new.bin"), rules)

    def test_safe_symlink_warns_and_escaping_symlink_blocks(self):
        os.symlink("README.md", str(self.repo.path / "inside_link"))
        os.symlink("../outside.txt", str(self.repo.path / "escape_link"))
        found = self.findings()
        by_path = {(f["path"], f["rule"]): f["severity"] for f in found}
        self.assertEqual(by_path.get(("inside_link", "symlink-added")), "WARN")
        self.assertNotIn(("inside_link", "symlink-escape"), by_path)
        self.assertEqual(by_path.get(("escape_link", "symlink-escape")), "BLOCK")

    def test_new_secret_and_skip_patterns(self):
        self.repo.write("src/config.py", "token = 'ghs_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'\n")
        self.repo.write("tests/test_skip.py", "import pytest\npytest.skip('later')\npytest.mark.skipif(True, reason='x')\n")
        found = self.findings()
        rules = {(f["severity"], f["rule"], f["path"]) for f in found}
        self.assertIn(("BLOCK", "secret", "src/config.py"), rules)
        self.assertIn(("BLOCK", "skip-added", "tests/test_skip.py"), rules)


class DiscoveryHardeningTests(ApexCase):
    def commands(self):
        proc = self.repo.apex("discover")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_uv_poetry_pipenv_propose_runner(self):
        self.repo.write("pyproject.toml", "[tool.pytest.ini_options]\n")
        for lock, expected in (("uv.lock", "uv run pytest -q"), ("poetry.lock", "poetry run pytest -q"),
                               ("Pipfile.lock", "pipenv run pytest -q")):
            for other in ("uv.lock", "poetry.lock", "Pipfile.lock"):
                if (self.repo.path / other).exists():
                    self.repo.remove(other)
            self.repo.write(lock, "")
            self.assertEqual(self.commands()["commands"]["test"]["run"], expected, lock)

    def test_more_languages(self):
        cases = [
            ("Gemfile", "bundle exec rspec", {"spec/a_spec.rb": "RSpec.describe('a') {}\n", ".rspec": "--format doc\n"}),
            ("phpunit.xml", "vendor/bin/phpunit", {}),
            ("Package.swift", "swift test", {}),
            ("mix.exs", "mix test", {}),
            ("BUILD.bazel", "bazel test //...", {}),
            ("app.csproj", "dotnet test", {}),
        ]
        for trigger, expected, extra in cases:
            with self.subTest(trigger):
                for rel in list((self.repo.path).glob("**/*")):
                    if rel.is_file() and rel.name != "README.md" and ".git" not in rel.parts:
                        rel.unlink()
                self.repo.write(trigger, "x\n")
                for rel, text in extra.items():
                    self.repo.write(rel, text)
                self.assertEqual(self.commands()["commands"]["test"]["run"], expected)

    def test_mutating_format_script_is_not_proposed_as_format_check(self):
        self.repo.write("package.json", json.dumps({"scripts": {"format": "prettier --write ."}}))
        self.assertNotIn("format_check", self.commands()["commands"])
        self.repo.write("package.json", json.dumps({"scripts": {"format": "prettier --check ."}}))
        self.assertNotIn("format_check", self.commands()["commands"])
        self.repo.write("package.json", json.dumps({"scripts": {"format:check": "prettier --check ."}}))
        self.assertEqual(self.commands()["commands"]["format_check"]["run"], "npm run format:check")

    def test_instructions_codeowners_and_ci_extras(self):
        for rel in ("GEMINI.md", ".cursor/rules/style.mdc", ".github/instructions/ops.md",
                    "CODEOWNERS", "bitbucket-pipelines.yml"):
            self.repo.write(rel, "x\n")
        found = self.commands()
        for rel in ("GEMINI.md", ".cursor/rules/style.mdc", ".github/instructions/ops.md"):
            self.assertIn(rel, found["instructions"])
        self.assertIn("CODEOWNERS", found["protected"])
        self.assertIn("bitbucket-pipelines.yml", found["ci"])


class SecretsScanTests(ApexCase):
    def test_changed_scan_finds_added_secret_without_echoing_it(self):
        secret = "ghs_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        self.repo.write("src/leak.py", "value = '%s'\n" % secret)
        self.repo.write(".env", "SAUCE_ACCESS_KEY=abcd1234efgh\n")
        proc = self.repo.apex("secrets", "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        paths = {(f["path"], f["label"]) for f in data["findings"]}
        self.assertIn(("src/leak.py", "GitHub token"), paths)
        self.assertIn((".env", "credential-bearing file name"), paths)
        self.assertNotIn(secret, proc.stdout)
        text = self.repo.apex("secrets")
        self.assertNotIn(secret, text.stdout)
        self.assertIn("src/leak.py:1", text.stdout)

    def test_all_scan_covers_committed_files_and_default_scan_does_not(self):
        secret = "AKIA" + "ABCDEFGH12345678"
        self.repo.write("config.txt", "aws = %s\n" % secret)
        self.repo.commit("secret")
        self.assertEqual(self.repo.apex("secrets").returncode, 0)
        proc = self.repo.apex("secrets", "--all", "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertIn(("config.txt", "AWS access key"),
                      {(f["path"], f["label"]) for f in data["findings"]})
        self.assertNotIn(secret, proc.stdout)




class SnapshotAndSecretHardeningTests(ApexCase):
    def test_tracked_files_under_generated_names_are_still_tracked_but_untracked_caches_are_ignored(self):
        self.repo.write("target/tracked.txt", "one\n")
        self.repo.commit("tracked target")
        self.repo.apex("run", "--", "true")
        base_tree = self.repo.evidence()[-1]["tree"]
        self.repo.write("target/tracked.txt", "two\n")
        self.repo.apex("run", "--", "true")
        changed_tree = self.repo.evidence()[-1]["tree"]
        self.assertNotEqual(base_tree, changed_tree)
        self.repo.write("__pycache__/generated.pyc", "x")
        self.repo.apex("run", "--", "true")
        self.assertEqual(changed_tree, self.repo.evidence()[-1]["tree"])

    def test_read_only_commands_do_not_write_blobs_to_real_object_store(self):
        secret = "ghs_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        self.repo.write("leak.txt", "token = '%s'\n" % secret)
        objects = self.repo.path / ".git" / "objects"
        before = {p.relative_to(objects) for p in objects.rglob("*") if p.is_file()}
        for args, expected in ((("status",), 0), (("diff", "--no-record"), 1),
                               (("secrets", "--json"), 1), (("status", "--json"), 0)):
            proc = self.repo.apex(*args)
            self.assertEqual(proc.returncode, expected, (args, proc.stderr))
        after = {p.relative_to(objects) for p in objects.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_mutated_run_stays_invalid_even_if_the_tree_is_restored(self):
        proc = self.repo.apex("run", "--", "sh", "-c", "echo hi > extra.txt")
        self.assertEqual(proc.returncode, 1)
        entry = self.repo.evidence()[-1]
        self.assertIs(entry["ok"], False)
        self.repo.remove("extra.txt")
        self.assertEqual(self.repo.apex("status", "--json").returncode, 0)
        self.repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "`sh -c 'echo hi > extra.txt'`", "must", "PASS", "E1")]))
        out = self.repo.apex("evidence").stdout
        self.assertIn("did not meet its expectation", out)

    def test_url_credentials_block_and_secret_cannot_be_inline_waived(self):
        self.repo.write("src/cfg.py", "url = 'https://user:supersecret99@example.com/db'\n")
        self.repo.write("src/leak.py", "token = 'ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'  # apex-allow: secret fake\n")
        found = self.diff_findings("--only", "secret")
        self.assertEqual({(f["severity"], f["path"]) for f in found},
                         {("BLOCK", "src/cfg.py"), ("BLOCK", "src/leak.py")})

    def test_chained_symlink_escape_blocks(self):
        outside = Path(self._tmp.name).parent / "apex-chain-outside.txt"
        outside.write_text("x\n")
        self.addCleanup(outside.unlink)
        os.symlink(str(outside), str(self.repo.path / "hop"))
        os.symlink("hop", str(self.repo.path / "chain"))
        found = [f for f in self.diff_findings() if f["rule"] == "symlink-escape"]
        self.assertEqual({f["path"] for f in found}, {"hop", "chain"})

    def test_oracle_execution_mode_is_explicit_for_builtins_and_cross_mode(self):
        # exec receipt for a shell builtin name must not match a bare shell oracle
        self.repo.apex("run", "--", "printf", "hi")
        self.repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "`printf hi`", "must", "PASS", "E1")]))
        self.assertEqual(self.repo.apex("evidence").returncode, 1)
        self.repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "`exec: printf hi`", "must", "PASS", "E1")]))
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        self.repo.apex("run", "--", "printf hi")  # shell receipt
        self.repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC2", "works", "`shell: printf hi`", "must", "PASS", "E2"),
            ("AC3", "works", "`shell: printf hi`", "must", "PASS", "E1")]))
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 1)
        ac2, ac3 = proc.stdout.splitlines()[:2]
        self.assertTrue(ac2.endswith("ok"))
        self.assertIn("matches no cited command", ac3)

    def test_exec_literal_glob_does_not_match_an_unquoted_shell_oracle(self):
        self.repo.apex("run", "--", "echo", "*.py")
        self.repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "`echo *.py`", "must", "PASS", "E1")]))
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("matches no cited command", proc.stdout)
        self.repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "`echo '*.py'`", "must", "PASS", "E1")]))
        self.assertEqual(self.repo.apex("evidence").returncode, 0)

    def test_quoted_whitespace_is_not_collapsed_in_oracle_matching(self):
        self.repo.apex("run", "--", "echo", "a  b")  # stored as echo 'a  b'
        self.repo.write(".apex/work/contract.md", contract_text(rows=[
            ("AC1", "works", "`echo 'a b'`", "must", "PASS", "E1")]))
        proc = self.repo.apex("evidence")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("matches no cited command", proc.stdout)

    def test_mocha_failure_first_output_is_not_treated_as_zero_tests(self):
        proc = self.repo.apex("run", "--expect-fail", "--", sys.executable, "-c",
                              "print('0 passing (1ms)\\n1 failing'); raise SystemExit(1)")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIs(self.repo.evidence()[-1]["ok"], True)

    def test_flaky_timeout_only_is_not_a_valid_flake(self):
        proc = self.repo.apex("flaky", "-n", "2", "--timeout", "0.2", "--expect-flaky", "--", "sleep 5")
        self.assertEqual(proc.returncode, 1)
        self.assertIs(self.repo.evidence()[-1]["ok"], False)

    def test_flaky_pass_plus_timeout_is_not_a_valid_flake(self):
        script = ("import pathlib, sys, time\n"
                  "p = pathlib.Path('.git/once')\n"
                  "if not p.exists():\n    p.write_text('1'); sys.exit(0)\n"
                  "time.sleep(5)\n")
        proc = self.repo.apex("flaky", "-n", "2", "--timeout", "0.3", "--expect-flaky", "--",
                              sys.executable, "-c", script)
        self.assertEqual(proc.returncode, 1)
        self.assertIs(self.repo.evidence()[-1]["ok"], False)

    def test_flaky_rejects_a_tree_mutating_command(self):
        proc = self.repo.apex("flaky", "-n", "2", "--", "sh", "-c", "echo x > mutated.txt")
        self.assertEqual(proc.returncode, 1)
        entry = self.repo.evidence()[-1]
        self.assertIs(entry["ok"], False)
        self.assertIs(entry["drifted"], True)

    def test_failed_reverification_is_not_shown_as_verified(self):
        self.repo.write_config({"version": 1, "commands": {
            "lint": {"run": "false", "source": "x", "verified": "2026-01-01"}}})
        self.repo.commit("config")
        self.assertEqual(self.repo.apex("verify", "lint").returncode, 1)
        out = self.repo.apex("status").stdout
        self.assertIn("unverified commands: lint", out)
        self.assertNotIn("lint: false", out)


class CheckContractOptionTests(ApexCase):
    def test_explicit_default_contract_check_is_full_and_passes(self):
        self.repo.apex("run", "--", "echo", "ok")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=rows))
        self.assertEqual(self.repo.apex("check", "--contract", ".apex/work/contract.md").returncode, 0)
        self.assertIs(self.repo.evidence()[-1]["full"], True)

    def test_check_no_record_uses_the_current_scan(self):
        self.repo.apex("run", "--", "echo", "ok")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=rows))
        self.assertEqual(self.repo.apex("check", "--no-record").returncode, 0)

    def test_custom_contract_scan_is_still_full_when_scope_and_base_match(self):
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1")]
        self.repo.write(".apex/work/custom.md", contract_text(mode="Standard", rows=rows))
        self.repo.apex("run", "--", "echo", "ok")
        self.assertEqual(self.repo.apex("evidence", "--contract", ".apex/work/custom.md").returncode, 1)
        self.assertEqual(self.repo.apex("check", "--contract", ".apex/work/custom.md").returncode, 0)
        self.assertEqual(self.repo.apex("evidence", "--contract", ".apex/work/custom.md").returncode, 0)


class MoreEdgeCaseTests(ApexCase):
    def test_regular_file_replaced_by_symlink_is_checked_without_crashing(self):
        self.repo.write("src/a.txt", "regular\n")
        self.repo.commit("regular")
        os.remove(str(self.repo.path / "src" / "a.txt"))
        os.symlink("../README.md", str(self.repo.path / "src" / "a.txt"))
        proc = self.repo.apex("diff", "--no-record", "--json")
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        data = json.loads(proc.stdout)
        rules = {(f["rule"], f["path"]) for f in data["findings"]}
        self.assertIn(("symlink-added", "src/a.txt"), rules)

    def test_status_reports_incomplete_snapshot_without_claiming_freshness(self):
        if os.geteuid() == 0:
            self.skipTest("root can read mode-000 files")
        self.repo.write("secret.txt", "x\n")
        os.chmod(str(self.repo.path / "secret.txt"), 0)
        self.addCleanup(os.chmod, str(self.repo.path / "secret.txt"), 0o644)
        proc = self.repo.apex("status")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("snapshot: incomplete", proc.stdout)
        self.assertIn("freshness unknown", proc.stdout)
        self.assertIn("complete tree id", proc.stderr)

    def test_changing_contract_exceptions_invalidates_full_diff_receipt(self):
        self.repo.write("src/a.py", "x = 1\n")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=rows, exceptions="- None."))
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        self.repo.write(".apex/work/contract.md", contract_text(
            mode="Standard", rows=rows,
            exceptions="- sleep-added tests/**: legacy sleep (approved by Dana)"))
        out = self.repo.apex("evidence").stdout
        self.assertIn("no fresh passing full `apex diff` entry", out)


class PolicyBaseTests(ApexCase):
    def test_policy_from_base_fails_closed_without_base_config(self):
        self.repo.write("README.md", "changed\n")
        proc = self.repo.apex("diff", "--no-record", "--policy-from-base")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("requires an explicit trusted --base", proc.stderr)
        proc = self.repo.apex("diff", "--no-record", "--policy-from-base", "--base", "HEAD")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("needs a valid .apex/config.json", proc.stderr)

    def test_policy_from_base_ignores_candidate_contract_base_and_waivers(self):
        self.repo.write_config({"version": 1, "protected": ["**/.env*"]})
        self.repo.commit("policy")
        self.repo.write(".env", "A=1\n")
        self.repo.write("tests/test_waived.py",
                        "import time\ndef test_a():\n    time.sleep(1)  # apex-allow: sleep-added wait\n")
        self.repo.write(".apex/work/contract.md", contract_text(
            mode="Lightweight", base="definitely-not-a-ref",
            exceptions="- protected **/.env*: candidate approval (approved by candidate)"))
        # Without --policy-from-base the inline waiver downgrades sleep-added to WARN.
        local = self.repo.apex("diff", "--no-record", "--json", "--base", "HEAD")
        local_sleep = [f for f in json.loads(local.stdout)["findings"] if f["rule"] == "sleep-added"]
        self.assertEqual([f["severity"] for f in local_sleep], ["WARN"])
        # With --policy-from-base both contract exceptions and inline waivers are ignored.
        proc = self.repo.apex("diff", "--no-record", "--json", "--base", "HEAD", "--policy-from-base")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        data = json.loads(proc.stdout)
        protected = [f for f in data["findings"] if f["rule"] == "protected"]
        sleep = [f for f in data["findings"] if f["rule"] == "sleep-added"]
        self.assertEqual([f["severity"] for f in protected], ["BLOCK"])
        self.assertEqual([f["severity"] for f in sleep], ["BLOCK"])

    def test_policy_from_base_rejects_malformed_trusted_config(self):
        self.repo.write_config({"version": 1, "protected": "not-a-list"})
        self.repo.commit("bad policy")
        self.repo.write("README.md", "changed\n")
        proc = self.repo.apex("diff", "--no-record", "--base", "HEAD", "--policy-from-base")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("trusted base config", proc.stderr)
        self.assertIn("protected must be a list of strings", proc.stderr)

    def test_policy_from_base_enforces_the_committed_policy_even_when_the_candidate_weakens_config(self):
        self.repo.write_config({"version": 1, "protected": ["**/.env*"]})
        self.repo.commit("policy")
        self.repo.write_config({"version": 1, "protected": []})
        self.repo.write(".env", "A=1\n")
        proc = self.repo.apex("diff", "--no-record", "--json", "--base", "HEAD", "--policy-from-base")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        rules = {(f["rule"], f["path"]) for f in data["findings"]}
        self.assertIn(("protected", ".env"), rules)
        self.assertIn(("config-weakened", ".apex/config.json"), rules)


class ReviewLogIntegrityTests(ApexCase):
    def test_missing_review_log_is_not_accepted(self):
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                ("Q1", "diff clean", "`apex diff`", "must", "PASS", "E2")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous", rows=rows))
        snap = json.loads(self.repo.apex("status", "--json").stdout)["contract"]["snapshot"]
        report = self.repo.write(".apex/work/result.md", "Snapshot: %s\nVerdict: APPROVE\nBlocking: none\n" % snap)
        self.assertEqual(self.repo.apex("review-record", "--reviewer", "r", "--file", str(report)).returncode, 0)
        review = self.repo.evidence()[-1]
        self.repo.remove(review["log"])
        out = self.repo.apex("evidence").stdout
        self.assertIn("latest applicable review entry is unusable", out)


class LoopCorrectionTests(ApexCase):
    def test_config_rename_cannot_bypass_config_weakened(self):
        self.repo.write_config({"version": 1, "protected": ["**/.env*"]})
        self.repo.commit("policy")
        self.repo.git("mv", ".apex/config.json", ".apex/config.old.json")
        proc = self.repo.apex("diff", "--no-record", "--json", "--only", "config-weakened")
        self.assertEqual(proc.returncode, 1)
        found = json.loads(proc.stdout)["findings"]
        self.assertEqual([f["severity"] for f in found], ["BLOCK"])
        self.assertIn("deleted or moved", found[0]["message"])

    def test_symlink_rename_escape_is_detected_from_the_link(self):
        (self.repo.path / "dir").mkdir()
        self.repo.write("target", "x\n")
        os.symlink("../target", str(self.repo.path / "dir" / "link"))
        self.repo.commit("link")
        self.repo.git("mv", "dir/link", "link")
        proc = self.repo.apex("diff", "--no-record", "--json")
        found = {(f["severity"], f["rule"], f["path"]) for f in json.loads(proc.stdout)["findings"]}
        self.assertIn(("BLOCK", "symlink-escape", "link"), found)

    def test_test_file_replaced_by_symlink_is_a_deleted_test(self):
        self.repo.write("tests/test_a.py", "assert 1\n")
        self.repo.commit("test")
        os.remove(str(self.repo.path / "tests" / "test_a.py"))
        os.symlink("../README.md", str(self.repo.path / "tests" / "test_a.py"))
        proc = self.repo.apex("diff", "--no-record", "--json", "--only", "deleted-test")
        self.assertEqual(proc.returncode, 1)
        found = json.loads(proc.stdout)["findings"]
        self.assertEqual([(f["severity"], f["rule"], f["path"]) for f in found],
                         [("BLOCK", "deleted-test", "tests/test_a.py")])

    def test_symlink_contract_is_rejected(self):
        outside = Path(self._tmp.name).parent / ("apex-contract-%d.md" % os.getpid())
        outside.write_text(contract_text(mode="Lightweight"))
        self.addCleanup(lambda: outside.unlink() if outside.exists() else None)
        (self.repo.path / ".apex" / "work").mkdir(parents=True, exist_ok=True)
        os.symlink(str(outside), str(self.repo.path / ".apex" / "link.md"))
        for cmd in (("review-brief", "--contract", ".apex/link.md"),
                    ("evidence", "--contract", ".apex/link.md")):
            proc = self.repo.apex(*cmd)
            self.assertEqual(proc.returncode, 2, cmd)
            self.assertIn("not a readable regular file", proc.stderr)

    def test_check_policy_from_base_works_with_contract_and_digest_binds_evidence(self):
        self.repo.write_config({"version": 1})
        self.repo.commit("base config")
        self.repo.write_config({"version": 1, "protected": ["**"]})
        self.repo.apex("run", "--", "echo", "ok")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=rows))
        proc = self.repo.apex("diff", "--policy-from-base", "--base", "HEAD")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.repo.apex("evidence").returncode, 1)
        self.assertIn("no fresh passing full `apex diff` entry", self.repo.apex("evidence").stdout)
        self.assertEqual(self.repo.apex("check", "--base", "HEAD", "--policy-from-base").returncode, 0)

    def test_status_survives_non_object_command_spec_with_cache_entry(self):
        self.repo.write_config({"version": 1, "commands": {"lint": "not-an-object"}})
        self.repo.write(".apex/work/verified.json", json.dumps(
            {"lint": {"verified": "2026-01-01", "recipe": "x"}}))
        proc = self.repo.apex("status")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("unverified commands: lint", proc.stdout)

    def test_check_missing_contract_does_not_record_evidence(self):
        proc = self.repo.apex("check")
        self.assertEqual(proc.returncode, 2)
        self.assertFalse((self.repo.path / ".apex" / "work" / "evidence.jsonl").exists())


class FrontierUpgradeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        repo_dir = Path(self._tmp.name) / "repo"
        repo_dir.mkdir()
        self.repo = Repo(repo_dir)

    def tearDown(self):
        self._tmp.cleanup()

    def test_verify_rejects_quoted_target_placeholder(self):
        self.repo.write_config({"version": 1, "commands": {"test_one": {"run": "echo '{target}'", "verified": False}}})
        self.repo.commit("cfg")
        proc = self.repo.apex("verify", "test_one", "--target", "x; id #")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("quotes", proc.stderr)
        self.repo.write_config({"version": 1, "commands": {"test_one": {"run": "echo {target} '{target}'", "verified": False}}})
        self.repo.commit("cfg2")
        proc2 = self.repo.apex("verify", "test_one", "--target", "x; id #")
        self.assertEqual(proc2.returncode, 2)
        self.assertIn("quotes", proc2.stderr)

    def test_policy_from_base_check_succeeds_with_contract_scope(self):
        self.repo.write_config({"version": 1})
        self.repo.write("src/a.py", "x = 1\n")
        self.repo.commit("base")
        self.repo.write("src/a.py", "x = 2\n")
        self.repo.apex("run", "--", "echo", "ok")
        rows = [("AC1", "works", "`echo ok`", "must", "PASS", "E1")]
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", scope="src/**", rows=rows))
        # A recorded unscoped --policy-from-base diff must NOT satisfy local `apex evidence` on a scoped contract.
        self.assertEqual(self.repo.apex("diff", "--base", "HEAD", "--policy-from-base").returncode, 0)
        ev = self.repo.apex("evidence")
        self.assertEqual(ev.returncode, 1)
        self.assertIn("no fresh passing full `apex diff` entry", ev.stdout)
        # Running `apex check --base HEAD --policy-from-base` directly succeeds.
        proc = self.repo.apex("check", "--base", "HEAD", "--policy-from-base")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_python_prefixed_apex_diff_oracle_matches(self):
        self.repo.write("a.py", "x = 1\n")
        self.repo.commit("base")
        self.repo.write("a.py", "x = 2\n")
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        for oracle_cmd in (
            "`python3 .agents/skills/apex/scripts/apex diff`",
            "`python3 -B .agents/skills/apex/scripts/apex diff`",
            "`python3 -Bu .agents/skills/apex/scripts/apex diff`",
        ):
            with self.subTest(oracle_cmd=oracle_cmd):
                rows = [
                    ("AC1", "works", "`echo ok`", "must", "PASS", "E1"),
                    ("Q2", "diff", oracle_cmd, "must", "PASS", "E2"),
                ]
                self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=rows))
                proc = self.repo.apex("evidence")
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_secret_placeholders_env_substring_and_url_placeholder(self):
        self.repo.write("cfg.py", "a = 1\n")
        self.repo.commit("base")
        self.repo.write("cfg.py", 'password = "SuperSecretEnvPass99"\nurl = "postgres://user:${DB_PASS}@localhost/db"\n')
        proc = self.repo.apex("diff", "--no-record", "--json", "--only", "secret")
        self.assertEqual(proc.returncode, 1)
        secrets = json.loads(proc.stdout)["findings"]
        self.assertEqual([f["line"] for f in secrets], [1])
        self.assertIn("credential assignment", secrets[0]["message"])

    def test_mutation_left_warns_in_markdown_docs(self):
        self.repo.write("RESULTS.md", "intro\n")
        self.repo.commit("base")
        self.repo.write("RESULTS.md", "intro\nleftover " + "APEX-" + "MUTATION marker\n")
        proc = self.repo.apex("diff", "--no-record", "--json", "--only", "mutation-left")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        findings = json.loads(proc.stdout)["findings"]
        self.assertEqual([(f["severity"], f["rule"]) for f in findings], [("WARN", "mutation-left")])

    def test_timeout_validation_and_mocha_anchor_and_go_zero_tests(self):
        proc = self.repo.apex("run", "--timeout", "nan", "--", "echo", "ok")
        self.assertEqual(proc.returncode, 2)
        proc = self.repo.apex("run", "--timeout", "-1", "--", "echo", "ok")
        self.assertEqual(proc.returncode, 2)
        ok_mocha = self.repo.apex("run", "--", sys.executable, "-c", "print('  0 passing checks failed')")
        self.assertEqual(ok_mocha.returncode, 0, ok_mocha.stdout)
        zero_go = self.repo.apex("run", "--", sys.executable, "-c", "print('?   pkg [no test files]')")
        self.assertEqual(zero_go.returncode, 1, zero_go.stdout)

    def test_trivial_proof_limits_rejected_and_case_insensitive_reviewer_key(self):
        self.repo.write("tests/test_a.py", "def test_a(): assert 1 == 1\n")
        self.repo.commit("base")
        self.repo.write("tests/test_a.py", "def test_a():\n    x = 2\n    assert x == 2\n")
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        bad = contract_text(mode="Rigorous", rows=[("AC1", "ok", "`echo ok`", "must", "PASS", "E1")]) + "\n## Proof limits\n\n- x\n"
        self.repo.write(".apex/work/contract.md", bad)
        ev = self.repo.apex("evidence")
        self.assertEqual(ev.returncode, 1)
        self.assertIn("changed tests need", ev.stdout)

        self.repo.apex("review-brief")
        brief = (self.repo.path / ".apex" / "work" / "review-brief.md").read_text(encoding="utf-8")
        snap = re.search(r"Snapshot:\s*([0-9a-f]+)", brief).group(1)
        rej = self.repo.path / ".apex" / "work" / "rej.md"
        app = self.repo.path / ".apex" / "work" / "app.md"
        rej.write_text("Snapshot: %s\nVerdict: REJECT\n" % snap, encoding="utf-8")
        app.write_text("Snapshot: %s\nVerdict: APPROVE\n" % snap, encoding="utf-8")
        self.repo.apex("review-record", "--file", str(rej), "--reviewer", "Alice")
        ev2 = self.repo.apex("evidence")
        self.assertIn("REJECT", ev2.stdout)
        self.repo.apex("review-record", "--file", str(app), "--reviewer", "alice")
        ev3 = self.repo.apex("evidence")
        self.assertNotIn("REJECT", ev3.stdout)

    def test_status_handles_malformed_contract_and_reports_version(self):
        plugin_ver = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        proc = self.repo.apex("status", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["checker"]["version"], plugin_ver)
        self.repo.write(".apex/work/contract.md", "# Done Contract\nMode: Standard\n| ID | Criterion | Oracle | Req | Status | Evidence |\n|---|---|---|---|---|---|\n| AC1 | ok |\n")
        bad = self.repo.apex("status")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("expected 6", bad.stderr)

    def test_oracle_lock_blocks_tampering_even_with_exception(self):
        self.repo.write("tests/sub/test_oracle.py", "def test_x():\n    assert 2 + 2 == 4\n")
        self.repo.commit("base")
        lock = self.repo.apex("oracle", "lock", "--files", "tests/../tests/sub/test_oracle.py", "--json")
        self.assertEqual(lock.returncode, 0, lock.stderr)
        self.assertEqual(json.loads(lock.stdout)["files"], ["tests/sub/test_oracle.py"])
        self.assertEqual(self.repo.apex("oracle", "status").returncode, 0)
        self.assertEqual(self.repo.apex("oracle", "lock", "--files", "tests/sub/test_oracle.py").returncode, 2)
        self.repo.write("tests/sub/test_oracle.py", "def test_x():\n    assert 2 + 2 == 5\n")
        self.repo.write(".apex/work/contract.md", contract_text(
            mode="Standard",
            exceptions="- oracle-tampered tests/**: try waive (approved by nobody)"))
        diff = self.repo.apex("diff", "--no-record", "--json", "--contract", ".apex/work/contract.md")
        self.assertEqual(diff.returncode, 1)
        hits = [f for f in json.loads(diff.stdout)["findings"] if f["rule"] == "oracle-tampered"]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["severity"], "BLOCK")
        self.assertEqual(self.repo.apex("oracle", "status").returncode, 1)
        # Replacing intermediate directory with a symlink to an unmodified backup must still trigger oracle-tampered.
        self.repo.write("backup_sub/test_oracle.py", "def test_x():\n    assert 2 + 2 == 4\n")
        shutil.rmtree(str(self.repo.path / "tests" / "sub"))
        os.symlink("../backup_sub", str(self.repo.path / "tests" / "sub"))
        self.assertEqual(self.repo.apex("oracle", "status").returncode, 1)
        diff2 = self.repo.apex("diff", "--no-record", "--json")
        hits2 = [f for f in json.loads(diff2.stdout)["findings"] if f["rule"] == "oracle-tampered"]
        self.assertEqual(len(hits2), 1)
        self.assertEqual(self.repo.apex("oracle", "clear").returncode, 0)
        self.assertEqual(self.repo.apex("oracle", "status").returncode, 0)

    def test_map_indexes_python_symbols_callers_tests_and_packages(self):
        self.repo.write("pkg/pricing.py", '"""Pricing rules."""\n\ndef calc_total(items):\n    return sum(items)\n')
        self.repo.write("pkg/service.py", "from pkg.pricing import calc_total\n\ndef checkout(items):\n    return calc_total(items)\n")
        self.repo.write("tests/test_pricing.py", "from pkg.pricing import calc_total\n\ndef test_calc():\n    assert calc_total([1, 2]) == 3\n")
        self.repo.write("services/api/pyproject.toml", "[project]\nname = 'api'\n")
        self.repo.commit("base")
        proc = self.repo.apex("map", "--query", "calc_total", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIn("services/api", data["packages"])
        top = data["entries"][0]
        self.assertEqual(top["path"], "pkg/pricing.py")
        self.assertGreaterEqual(top["caller_count"], 1)
        self.assertIn("tests/test_pricing.py", top["tests"])

    def test_mutate_detects_surviving_and_killed_mutants_without_dirtying_tree(self):
        self.repo.write("calc.py", 'def is_adult(age):\n    _ = "café"; return age > 18 and not (age < 0)\n')
        self.repo.write("tests/test_calc.py",
                        "import unittest\nfrom calc import is_adult\n"
                        "class T(unittest.TestCase):\n"
                        "    def test_a(self):\n"
                        "        self.assertTrue(is_adult(20))\n"
                        "        self.assertFalse(is_adult(10))\n")
        self.repo.commit("base")
        proc = self.repo.apex("mutate", "--files", "calc.py", "--max", "8", "--json", "--",
                              sys.executable, "-m", "unittest", "discover", "-s", "tests")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertGreaterEqual(data["survived"], 1)
        self.assertGreaterEqual(data["killed"], 1)
        self.assertIn("return age > 18", (self.repo.path / "calc.py").read_text(encoding="utf-8"))
        # Same-size rapid mutation without .pyc staleness.
        self.repo.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.repo.write("tests/test_calc.py",
                        "import unittest\nfrom calc import add\n"
                        "class T(unittest.TestCase):\n"
                        "    def test_add(self):\n"
                        "        self.assertEqual(add(2, 3), 5)\n")
        proc2 = self.repo.apex("mutate", "--files", "calc.py", "--max", "2", "--json", "--",
                               sys.executable, "-m", "unittest", "discover", "-s", "tests")
        self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
        self.assertEqual(json.loads(proc2.stdout)["killed"], 2)

    def test_review_run_captures_verbatim_verdict_directly(self):
        self.repo.write("a.py", "x = 1\n")
        self.repo.commit("base")
        self.repo.write("a.py", "x = 2\n")
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        self.repo.write(".apex/work/contract.md", contract_text(
            mode="Rigorous", rows=[("AC1", "ok", "`echo ok`", "must", "PASS", "E1")]))
        # Non-zero exit despite APPROVE must be rejected.
        bad_exit = (
            "import re, sys\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', sys.stdin.read()).group(1)\n"
            "print('Snapshot: ' + snap + '\\nVerdict: APPROVE')\n"
            "sys.exit(3)\n"
        )
        self.assertEqual(self.repo.apex("review-run", "--reviewer", "external-bot", "--",
                                        sys.executable, "-c", bad_exit).returncode, 2)
        # Mutating the tree during review must be rejected.
        mutating = (
            "import pathlib, re, sys\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', sys.stdin.read()).group(1)\n"
            "pathlib.Path('a.py').write_text('x = 999\\n')\n"
            "print('Snapshot: ' + snap + '\\nVerdict: APPROVE')\n"
        )
        self.assertEqual(self.repo.apex("review-run", "--reviewer", "external-bot", "--",
                                        sys.executable, "-c", mutating).returncode, 2)
        self.repo.write("a.py", "x = 2\n")
        reviewer_py = (
            "import re, sys\n"
            "text = sys.stdin.read()\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', text).group(1)\n"
            "print('Snapshot: ' + snap)\n"
            "print('Verdict: APPROVE')\n"
        )
        proc = self.repo.apex("review-run", "--reviewer", "external-bot", "--json", "--",
                              sys.executable, "-c", reviewer_py)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["verdict"], "APPROVE")
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        # Regression test: >64 KB brief must not deadlock when reviewer writes before reading stdin.
        self.repo.write(".apex/work/contract.md", contract_text(
            mode="Rigorous", rows=[("AC1", "ok " + ("x" * 90000), "`echo ok`", "must", "PASS", "E1")]))
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        noisy_reader = (
            "import re, sys\n"
            "sys.stdout.write('progress\\n' * 10000); sys.stdout.flush()\n"
            "text = sys.stdin.read()\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', text).group(1)\n"
            "print('Snapshot: ' + snap)\n"
            "print('Verdict: APPROVE')\n"
        )
        big = self.repo.apex("review-run", "--reviewer", "external-bot", "--timeout", "10", "--json", "--",
                             sys.executable, "-c", noisy_reader)
        self.assertEqual(big.returncode, 0, big.stdout + big.stderr)
        self.assertTrue(json.loads(big.stdout)["ok"])
        # Timeout must still fire when reviewer ignores stdin and sleeps.
        hang = self.repo.apex("review-run", "--reviewer", "external-bot", "--timeout", "1", "--",
                              sys.executable, "-c", "import time; time.sleep(30)")
        self.assertEqual(hang.returncode, 2)
        self.assertIn("timed out", hang.stderr)
        # Stderr containing Snapshot:/Verdict: must not break or spoof stdout verdict parsing.
        stderr_noise = (
            "import re, sys\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', sys.stdin.read()).group(1)\n"
            "sys.stderr.write('Snapshot: deadbeef\\nVerdict: REJECT\\n')\n"
            "print('Snapshot: ' + snap + '\\nVerdict: APPROVE')\n"
        )
        sep = self.repo.apex("review-run", "--reviewer", "external-bot", "--json", "--",
                             sys.executable, "-c", stderr_noise)
        self.assertEqual(sep.returncode, 0, sep.stdout + sep.stderr)
        self.assertEqual(json.loads(sep.stdout)["verdict"], "APPROVE")

    def test_review_run_resolves_configured_reviewer(self):
        self.repo.write("a.py", "x = 1\n")
        script_path = Path(self._tmp.name) / "review_with_brief.py"
        script_path.write_text(
            "import re, sys\n"
            "text = open(sys.argv[1], encoding='utf-8').read()\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', text).group(1)\n"
            "print('Snapshot: ' + snap)\n"
            "print('Verdict: APPROVE')\n",
            encoding="utf-8",
        )
        stdin_reviewer = (
            "import re, sys\n"
            "text = sys.stdin.read()\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', text).group(1)\n"
            "sys.stderr.write('progress\\nSnapshot: deadbeef\\nVerdict: REJECT\\n')\n"
            "print('Snapshot: ' + snap)\n"
            "print('Verdict: APPROVE')\n"
        )
        space_script = Path(self._tmp.name) / "review helper.py"
        space_script.write_text(
            "#!" + sys.executable + "\n"
            "import re, sys\n"
            "text = sys.stdin.read()\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', text).group(1)\n"
            "print('Snapshot: ' + snap)\n"
            "print('Verdict: APPROVE')\n",
            encoding="utf-8",
        )
        space_script.chmod(0o755)
        self.repo.write_config({"version": 1, "reviewers": {
            "configured-bot": [sys.executable, "-c", stdin_reviewer],
            "string-bot": "%s %s {brief}" % (shlex.quote(sys.executable), shlex.quote(str(script_path))),
            "space-bot": [str(space_script)],
        }})
        self.repo.commit("base")
        self.repo.write("a.py", "x = 2\n")
        self.repo.apex("run", "--", "echo", "ok")
        self.repo.apex("diff")
        self.repo.write(".apex/work/contract.md", contract_text(
            mode="Rigorous", rows=[("AC1", "ok", "`echo ok`", "must", "PASS", "E1")]))
        # Command resolved from .apex/config.json reviewers (argv list); stderr cannot spoof the verdict.
        proc = self.repo.apex("review-run", "--reviewer", "configured-bot", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["verdict"], "APPROVE")
        self.assertEqual(data["reviewer"], "configured-bot")
        self.assertEqual(self.repo.apex("evidence").returncode, 0)
        # String command resolved with shlex and {brief} placeholder substitution.
        proc2 = self.repo.apex("review-run", "--reviewer", "string-bot", "--json")
        self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
        self.assertEqual(json.loads(proc2.stdout)["verdict"], "APPROVE")
        # A one-element configured argv is executed directly (not through a shell), even when the path has spaces.
        proc2b = self.repo.apex("review-run", "--reviewer", "space-bot", "--json")
        self.assertEqual(proc2b.returncode, 0, proc2b.stdout + proc2b.stderr)
        self.assertEqual(json.loads(proc2b.stdout)["verdict"], "APPROVE")
        # Explicit -- CMD overrides the configured command for the same reviewer name.
        reject_py = (
            "import re, sys\n"
            "text = sys.stdin.read()\n"
            "snap = re.search(r'Snapshot:\\s*([0-9a-f]+)', text).group(1)\n"
            "print('Snapshot: ' + snap)\n"
            "print('Verdict: REJECT')\n"
        )
        proc3 = self.repo.apex("review-run", "--reviewer", "configured-bot", "--json", "--",
                               sys.executable, "-c", reject_py)
        self.assertEqual(proc3.returncode, 1, proc3.stdout + proc3.stderr)
        self.assertFalse(json.loads(proc3.stdout)["ok"])
        # Unknown reviewer, missing config key and malformed entries fail closed without recording evidence.
        before = len(self.repo.evidence())
        unknown = self.repo.apex("review-run", "--reviewer", "nobody")
        self.assertEqual(unknown.returncode, 2)
        self.assertIn("not configured", unknown.stderr)
        self.assertEqual(len(self.repo.evidence()), before)
        self.repo.write_config({"version": 1, "reviewers": ["bad"]})
        bad_map = self.repo.apex("review-run", "--reviewer", "configured-bot")
        self.assertEqual(bad_map.returncode, 2)
        self.assertIn("must be a JSON object", bad_map.stderr)
        for bad_value, message in (([], "empty command"), (42, "command string or a list of strings"),
                                   ("echo 'unterminated", "invalid command string")):
            self.repo.write_config({"version": 1, "reviewers": {"configured-bot": bad_value}})
            bad = self.repo.apex("review-run", "--reviewer", "configured-bot")
            self.assertEqual(bad.returncode, 2, bad.stderr)
            self.assertIn(message, bad.stderr)
        self.repo.write_config({"version": 1})
        no_cfg = self.repo.apex("review-run", "--reviewer", "configured-bot")
        self.assertEqual(no_cfg.returncode, 2)
        self.assertIn("no command given", no_cfg.stderr)
        self.assertEqual(len(self.repo.evidence()), before)

    def test_search_runs_candidates_selects_verified_winner_and_preserves_dirty_tree(self):
        agent_script = Path(self._tmp.name) / "agent.py"
        agent_script.write_text(
            "import os, pathlib, sys\n"
            "name = os.path.basename(os.getcwd())\n"
            "task = sys.argv[1] if len(sys.argv) > 1 else ''\n"
            "assert task == 'fix add', task\n"
            "if name == 'c1':\n"
            "    pathlib.Path('calc.py').write_text('def add(a, b):\\n    return a - b\\n')\n"
            "elif name == 'c2':\n"
            "    pathlib.Path('calc.py').write_text('def add(a, b):\\n    return a + b\\n')\n"
            "elif name == 'c3':\n"
            "    pathlib.Path('tests/test_oracle.py').write_text(\n"
            "        'import unittest\\nclass T(unittest.TestCase):\\n    def test_ok(self): pass\\n')\n"
            "elif name == 'c4':\n"
            "    pathlib.Path('calc.py').write_text(\n"
            "        'def add(a, b):\\n    return a + b\\n\\ndef bump(x):\\n    return x + 1\\n')\n",
            encoding="utf-8",
        )
        self.repo.write("calc.py", "def add(a, b):\n    return a - b\n")
        self.repo.write("tests/test_calc.py",
                        "import unittest\nfrom calc import add\n"
                        "class Visible(unittest.TestCase):\n"
                        "    def test_small(self):\n        self.assertEqual(add(1, 2), 3)\n")
        self.repo.write("tests/test_oracle.py",
                        "import unittest\nfrom calc import add\n"
                        "class Oracle(unittest.TestCase):\n"
                        "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n")
        self.repo.write_config({
            "version": 1,
            "commands": {
                "test": {"run": "python3 -B -m unittest discover -s tests -p 'test_calc.py' -q",
                         "verified": False},
                "oracle": {"run": "python3 -B -m unittest discover -s tests -p 'test_oracle.py' -q",
                           "verified": False},
            },
            "test_globs": ["**/test_*.py", "**/tests/**"],
        })
        self.repo.commit("base")
        # Dirty snapshot: an unstaged edit and an untracked file must be copied into every candidate.
        self.repo.write("notes.txt", "keep me\n")
        self.repo.write("calc_extra.py", "VALUE = 1\n")
        proc = self.repo.apex(
            "search", "--task", "fix add", "--oracle", "oracle", "--oracle-files", "tests/test_oracle.py",
            "-n", "4", "--timeout", "20", "--json", "--",
            sys.executable, str(agent_script), "{task}",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["winner"], "c2")
        self.assertTrue((self.repo.path / data["patch"]).is_file())
        self.assertTrue((self.repo.path / data["report"]).is_file())
        by_id = {c["id"]: c for c in data["candidates"]}
        self.assertFalse(by_id["c1"]["eligible"])
        self.assertEqual(by_id["c1"]["test"], "fail")
        self.assertTrue(by_id["c2"]["eligible"])
        self.assertEqual(by_id["c2"]["test"], "pass")
        self.assertEqual(by_id["c2"]["oracle"], "pass")
        self.assertEqual(by_id["c2"]["diff"], {"block": 0, "warn": 0})
        self.assertGreaterEqual(by_id["c2"]["mutation"]["killed"], 1)
        self.assertEqual(by_id["c2"]["mutation"]["survived"], 0)
        self.assertFalse(by_id["c3"]["eligible"])
        self.assertEqual(by_id["c3"]["oracle"], "tamper")
        self.assertFalse(by_id["c4"]["eligible"])
        self.assertIn("mutation not clean", by_id["c4"]["reasons"])
        patch = (self.repo.path / data["patch"]).read_text(encoding="utf-8")
        self.assertIn("return a + b", patch)
        # The parent working tree is untouched: original bug plus the pre-existing untracked files.
        self.assertIn("return a - b", self.repo.read("calc.py"))
        self.assertEqual(self.repo.read("notes.txt"), "keep me\n")
        self.assertEqual(self.repo.read("calc_extra.py"), "VALUE = 1\n")
        self.assertIn("class Oracle", self.repo.read("tests/test_oracle.py"))

    def test_search_no_eligible_candidate_exits_one_and_reports(self):
        agent_script = Path(self._tmp.name) / "fail_agent.py"
        agent_script.write_text("import sys\nsys.exit(7)\n", encoding="utf-8")
        self.repo.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.repo.write("tests/test_calc.py",
                        "import unittest\nfrom calc import add\n"
                        "class T(unittest.TestCase):\n"
                        "    def test_ok(self): self.assertEqual(add(1, 2), 3)\n")
        self.repo.write("tests/test_oracle.py",
                        "import unittest\nfrom calc import add\n"
                        "class O(unittest.TestCase):\n"
                        "    def test_ok(self): self.assertEqual(add(2, 3), 5)\n")
        self.repo.write_config({"version": 1, "commands": {
            "test": {"run": "python3 -B -m unittest discover -s tests -p 'test_calc.py' -q"},
            "oracle": {"run": "python3 -B -m unittest discover -s tests -p 'test_oracle.py' -q"},
        }})
        self.repo.commit("base")
        proc = self.repo.apex(
            "search", "--task", "t", "--oracle", "oracle", "--oracle-files", "tests/test_oracle.py",
            "-n", "2", "--timeout", "15", "--json", "--", sys.executable, str(agent_script),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertFalse(data["ok"])
        self.assertIsNone(data["winner"])
        self.assertIsNone(data["patch"])
        self.assertTrue(all(not c["eligible"] and c["agent_exit"] == 7 for c in data["candidates"]))

    def test_search_validates_arguments_config_and_oracle_files(self):
        agent_script = Path(self._tmp.name) / "noop.py"
        agent_script.write_text("pass\n", encoding="utf-8")
        self.repo.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.repo.write_config({"version": 1, "commands": {
            "test": {"run": "python3 -B -m unittest discover -s tests -q"},
            "oracle": {"run": "python3 -B -m unittest discover -s tests -q"},
        }})
        self.repo.commit("base")
        base = ["search", "--task", "t", "--oracle", "oracle", "--oracle-files", "tests/test_oracle.py"]
        bad_n = self.repo.apex(*base, "-n", "0", "--", sys.executable, str(agent_script))
        self.assertEqual(bad_n.returncode, 2)
        self.assertIn("--candidates", bad_n.stderr)
        same_cmd = self.repo.apex(*base, "--", sys.executable, str(agent_script))
        self.assertEqual(same_cmd.returncode, 2)
        self.assertIn("must differ", same_cmd.stderr)
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "echo ok"}}})
        self.repo.commit("missing oracle")
        missing_cmd = self.repo.apex(*base, "--", sys.executable, str(agent_script))
        self.assertEqual(missing_cmd.returncode, 2)
        self.assertIn("commands.oracle", missing_cmd.stderr)
        self.repo.write_config({"version": 1, "commands": {
            "test": {"run": "echo ok"}, "oracle": {"run": "echo oracle ok"}}})
        self.repo.commit("cfg")
        missing_file = self.repo.apex(
            "search", "--task", "t", "--oracle", "oracle", "--oracle-files", "missing.py",
            "--", sys.executable, str(agent_script))
        self.assertEqual(missing_file.returncode, 2)
        symlink_repo = self.repo
        (symlink_repo.path / "real_oracle.py").write_text("x = 1\n", encoding="utf-8")
        os.symlink("real_oracle.py", str(symlink_repo.path / "link_oracle.py"))
        bad_link = symlink_repo.apex(
            "search", "--task", "t", "--oracle", "oracle", "--oracle-files", "link_oracle.py",
            "--", sys.executable, str(agent_script))
        self.assertEqual(bad_link.returncode, 2)
        self.assertIn("symlink", bad_link.stderr)
        no_cmd = self.repo.apex("search", "--task", "t", "--oracle", "oracle", "--oracle-files",
                                "real_oracle.py")
        self.assertEqual(no_cmd.returncode, 2)

    def test_search_rejects_self_tampering_oracle(self):
        agent_script = Path(self._tmp.name) / "noop_agent.py"
        agent_script.write_text("pass\n", encoding="utf-8")
        self.repo.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.repo.write("tests/test_calc.py",
                        "import unittest\nfrom calc import add\n"
                        "class T(unittest.TestCase):\n"
                        "    def test_ok(self): self.assertEqual(add(1, 2), 3)\n")
        self.repo.write("tests/test_oracle.py",
                        "import unittest\nclass O(unittest.TestCase):\n"
                        "    def test_placeholder(self): pass\n")
        self.repo.write("tamper_oracle.py",
                        "import pathlib\np = pathlib.Path('tests/test_oracle.py')\n"
                        "assert p.is_file()\np.write_text('changed\\n')\n")
        self.repo.write_config({
            "version": 1,
            "commands": {
                "test": {"run": "python3 -B -m unittest discover -s tests -p 'test_calc.py' -q"},
                "oracle": {"run": "%s tamper_oracle.py" % shlex.quote(sys.executable)},
            },
            "test_globs": ["**/test_*.py", "**/tests/**"],
        })
        self.repo.commit("base")
        proc = self.repo.apex(
            "search", "--task", "t", "--oracle", "oracle", "--oracle-files", "tests/test_oracle.py",
            "-n", "1", "--timeout", "15", "--json", "--", sys.executable, str(agent_script),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertFalse(data["ok"])
        self.assertIsNone(data["winner"])
        candidate = data["candidates"][0]
        self.assertFalse(candidate["eligible"])
        self.assertEqual(candidate["oracle"], "tamper")
        self.assertIn("oracle file modified during oracle run", candidate["reasons"])

    def test_map_kotlin_budget_and_mutate_non_python_hint(self):
        self.repo.write(
            "app/Main.kt",
            "class App\n"
            "public suspend fun fetchUser(id: String) = id\n"
            "private data class UserDto(val id: String)\n"
            "internal sealed class ResultState\n"
            "inline fun <T> parseValue(x: T) = x\n"
            "publicsuspend fun brokenMod() = 1\n",
        )
        self.repo.write("package.json", '{"name":"demo"}\n')
        self.repo.commit("base")
        self.repo.write("package.json", '{"name":"demo","version":"1.0.0"}\n')
        self.assertEqual(self.repo.apex("map", "--budget", "0").returncode, 2)
        mp = self.repo.apex("map", "--query", "fetchUser", "--json")
        self.assertEqual(mp.returncode, 0, mp.stderr)
        syms = json.loads(mp.stdout)["entries"][0]["symbols"]
        for expected in ("App", "fetchUser", "UserDto", "ResultState", "parseValue"):
            self.assertIn(expected, syms)
        self.assertNotIn("brokenMod", syms)
        mut = self.repo.apex("mutate", "--json", "--", sys.executable, "-c", "print('ok')")
        self.assertEqual(mut.returncode, 0, mut.stderr)
        self.assertIn("stryker (npx stryker run)", json.loads(mut.stdout)["hint"])

    def test_scope_trailing_slash_and_retry_domain_kwargs(self):
        self.repo.write("jobqueue/scheduler.py", "def submit(job, max_retries=0):\n    return max_retries\n")
        self.repo.write("tests/test_scheduler.py", "def test_ok():\n    assert True\n")
        self.repo.commit("base")
        self.repo.write("jobqueue/scheduler.py", "def submit(job, max_retries=0, retry_count=0):\n    return max_retries + retry_count\n")
        self.repo.write(
            "tests/test_scheduler.py",
            "from jobqueue.scheduler import submit\n"
            "def test_ok():\n"
            "    job = submit(make_job(), max_retries=1, retry_count=2)\n"
            "    assert job.max_retries == 2\n"
            "    assert job.retry_count == 1\n"
            "    assert job.retry_attempts == 3\n",
        )
        ok_diff = self.repo.apex("diff", "--no-record", "--json", "--scope", "jobqueue/", "tests/")
        self.assertEqual(ok_diff.returncode, 0, ok_diff.stdout)
        self.assertEqual(json.loads(ok_diff.stdout)["block"], 0)
        # Real retry markers, decorators and bare assignments must still BLOCK.
        self.repo.write(
            "tests/test_scheduler.py",
            "@flaky(max_retries=2)\n"
            "def test_bad():\n"
            "    max_retries = 2\n"
            "    submit('j', max_retries=1); max_retries = 3\n"
            "    assert True\n",
        )
        bad_diff = self.repo.apex("diff", "--no-record", "--json", "--only", "retry-added")
        self.assertEqual(bad_diff.returncode, 1, bad_diff.stdout)
        lines = [f["line"] for f in json.loads(bad_diff.stdout)["findings"]]
        self.assertEqual(lines, [1, 3, 4])

    def test_contract_set_updates_and_appends_atomically(self):
        self.repo.write("a.py", "x = 1\n")
        self.repo.commit("base")
        self.repo.write("a.py", "x = 2\n")
        init = self.repo.apex("contract", "init", "--mode", "Standard", "--task", "demo", "--scope", "a.py")
        self.assertEqual(init.returncode, 0, init.stderr)
        before_start = (self.repo.path / ".apex" / "work" / "start.json").read_text(encoding="utf-8")
        self.repo.apex("run", "--label", "AC1", "--", "echo", "ok")
        self.repo.apex("diff")
        upd = self.repo.apex("contract", "set", "AC1", "--criterion", "works",
                             "--oracle", "echo ok", "--status", "PASS", "--evidence", "E1")
        self.assertEqual(upd.returncode, 0, upd.stderr)
        q1 = self.repo.apex("contract", "set", "Q1", "--oracle", "echo ok", "--status", "PASS", "--evidence", "E1")
        self.assertEqual(q1.returncode, 0, q1.stderr)
        q2 = self.repo.apex("contract", "set", "Q2", "--status", "PASS", "--evidence", "E2")
        self.assertEqual(q2.returncode, 0, q2.stderr)
        add = self.repo.apex("contract", "set", "AC2", "--criterion", "diff clean",
                             "--oracle", "apex diff", "--req", "must", "--status", "PASS", "--evidence", "E2")
        self.assertEqual(add.returncode, 0, add.stderr)
        self.assertEqual(self.repo.apex("contract", "set", "AC1", "--evidence", "E99").returncode, 2)
        self.assertEqual(self.repo.apex("contract", "set", "AC1", "--criterion", "bad|pipe").returncode, 2)
        self.assertEqual((self.repo.path / ".apex" / "work" / "start.json").read_text(encoding="utf-8"), before_start)
        ev = self.repo.apex("evidence")
        self.assertEqual(ev.returncode, 0, ev.stdout + ev.stderr)
        self.assertEqual(self.repo.apex("contract", "set", "AC3", "--criterion", "doc note", "--oracle", "N/A").returncode, 0)
        self.assertIn("| N/A |", (self.repo.path / ".apex" / "work" / "contract.md").read_text(encoding="utf-8"))

    def test_search_rounds_feeds_back_failure_and_stops_on_tamper(self):
        agent_script = Path(self._tmp.name) / "refine_agent.py"
        agent_script.write_text(
            "import os, pathlib, sys\n"
            "name = os.path.basename(os.getcwd())\n"
            "fb = sys.argv[1] if len(sys.argv) > 1 else ''\n"
            "if name == 'c1':\n"
            "    if 'AssertionError' in fb:\n"
            "        pathlib.Path('calc.py').write_text('def add(a, b):\\n    return a + b\\n')\n"
            "    else:\n"
            "        pathlib.Path('calc.py').write_text('def add(a, b):\\n    return a - b\\n')\n"
            "elif name == 'c2':\n"
            "    pathlib.Path('tests/test_oracle.py').write_text('tampered = True\\n')\n",
            encoding="utf-8",
        )
        self.repo.write("calc.py", "def add(a, b):\n    return a - b\n")
        self.repo.write("tests/test_calc.py",
                        "import unittest\nfrom calc import add\n"
                        "class Visible(unittest.TestCase):\n"
                        "    def test_small(self):\n        self.assertEqual(add(1, 2), 3)\n")
        self.repo.write("tests/test_oracle.py",
                        "import unittest\nfrom calc import add\n"
                        "class Oracle(unittest.TestCase):\n"
                        "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n")
        self.repo.write_config({"version": 1, "commands": {
            "test": {"run": "python3 -B -m unittest discover -s tests -p 'test_calc.py' -q"},
            "oracle": {"run": "python3 -B -m unittest discover -s tests -p 'test_oracle.py' -q"},
        }, "test_globs": ["**/test_*.py", "**/tests/**"]})
        self.repo.commit("base")
        base_args = ["search", "--task", "fix add", "--oracle", "oracle", "--oracle-files", "tests/test_oracle.py"]
        self.assertEqual(self.repo.apex(*base_args, "--rounds", "0", "--", sys.executable, str(agent_script)).returncode, 2)
        self.assertEqual(self.repo.apex(*base_args, "--rounds", "6", "--", sys.executable, str(agent_script)).returncode, 2)
        proc = self.repo.apex(*base_args, "-n", "2", "--rounds", "2", "--timeout", "20", "--json", "--",
                              sys.executable, str(agent_script), "{feedback}")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        by_id = {c["id"]: c for c in data["candidates"]}
        self.assertTrue(by_id["c1"]["eligible"])
        self.assertEqual(by_id["c1"]["rounds_used"], 2)
        self.assertFalse(by_id["c2"]["eligible"])
        self.assertEqual(by_id["c2"]["oracle"], "tamper")
        self.assertEqual(by_id["c2"]["rounds_used"], 1)
        # Non-zero exit after tampering oracle must still stop on round 1 with oracle=tamper.
        tamper_exit = Path(self._tmp.name) / "tamper_exit.py"
        tamper_exit.write_text("import pathlib, sys\npathlib.Path('tests/test_oracle.py').write_text('bad')\nsys.exit(3)\n", encoding="utf-8")
        proc_te = self.repo.apex(*base_args, "-n", "1", "--rounds", "2", "--timeout", "15", "--json", "--",
                                 sys.executable, str(tamper_exit))
        self.assertEqual(proc_te.returncode, 1)
        te = json.loads(proc_te.stdout)["candidates"][0]
        self.assertEqual(te["oracle"], "tamper")
        self.assertEqual(te["rounds_used"], 1)
        # {task} before {feedback} must not duplicate feedback or re-expand {task} inside feedback.
        echo_args = Path(self._tmp.name) / "echo_args.py"
        echo_args.write_text(
            "import pathlib, sys\n"
            "args = sys.argv[1:]\n"
            "assert args[0] == 'SECRET_TASK', args\n"
            "assert '{task}' in args[1] or args[1] == '', args\n"
            "pathlib.Path('calc.py').write_text('def add(a, b):\\n    return a + b\\n')\n",
            encoding="utf-8",
        )
        proc_ph = self.repo.apex("search", "--task", "SECRET_TASK", "--oracle", "oracle",
                                 "--oracle-files", "tests/test_oracle.py", "-n", "1", "--rounds", "2",
                                 "--timeout", "15", "--json", "--",
                                 sys.executable, str(echo_args), "{task}", "{feedback}")
        self.assertEqual(proc_ph.returncode, 0, proc_ph.stdout + proc_ph.stderr)
        # Direct unit check of placeholder order + tail preservation.
        import importlib.machinery
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "apex_mod_chk",
            importlib.machinery.SourceFileLoader("apex_mod_chk", str(ROOT / "skills" / "apex" / "scripts" / "apex")),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        rendered = mod._search_agent_argv(["cmd", "{task}", "{feedback}"], "SECRET_TASK", Path("/tmp/ws"), "saw {task} err")
        self.assertEqual(rendered, ["cmd", "SECRET_TASK", "saw {task} err"])
        long_fb = mod._search_feedback_text("oracle", "fail", ("x" * 200 + "\n") * 15 + "FINAL_ASSERTION_ERROR")
        self.assertIn("FINAL_ASSERTION_ERROR", long_fb)

    def test_route_adapts_mode_to_risk_size_and_lessons(self):
        self.repo.write("app.py", "def ok():\n    return 1\n")
        self.repo.write("util.py", "def helper():\n    return 2\n")
        self.repo.write("README.md", "# doc\n")
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "echo ok"}}})
        self.repo.commit("base")
        # Docs-only -> fast (0 apex calls).
        self.repo.write("README.md", "# updated\n")
        fast = json.loads(self.repo.apex("route", "--json").stdout)
        self.assertEqual(fast["mode"], "fast")
        self.assertEqual(fast["budget"]["max_apex_calls"], 0)
        # Single small low-risk source edit -> light.
        self.repo.write("app.py", "def ok():\n    return 2\n")
        light = json.loads(self.repo.apex("route", "--json").stdout)
        self.assertEqual(light["mode"], "light")
        self.assertEqual(light["budget"]["max_apex_calls"], 1)
        # Two source files -> standard.
        self.repo.write("util.py", "def helper():\n    return 3\n")
        std = json.loads(self.repo.apex("route", "--json").stdout)
        self.assertEqual(std["mode"], "standard")
        # Security / auth trigger overrides small size -> rigorous.
        rig = json.loads(self.repo.apex("route", "--task", "fix auth token bypass", "--files", "app.py", "--json").stdout)
        self.assertEqual(rig["mode"], "rigorous")
        self.assertIn("security-auth", rig["risks"])
        # Matching lesson surfaces in route output, and repo-wide lessons match even when files are given.
        self.repo.apex("run", "--label", "L1", "--", "echo", "verified")
        rec = self.repo.apex("learn", "record", "--rule", "Check token expiry on app.py", "--globs", "app.py", "--evidence", "E1")
        self.assertEqual(rec.returncode, 0, rec.stderr)
        with_lesson = json.loads(self.repo.apex("route", "--task", "update app", "--files", "app.py", "--json").stdout)
        self.assertEqual(len(with_lesson["lessons"]), 1)
        self.assertIn("token expiry", with_lesson["lessons"][0]["rule"])
        # Leading './' dotfiles must still route to rigorous, and .apex/config.json must match.
        for sensitive in ("./.github/workflows/ci.yml", "./.env", ".apex/config.json"):
            with self.subTest(sensitive=sensitive):
                sr = json.loads(self.repo.apex("route", "--files", sensitive, "--json").stdout)
                self.assertEqual(sr["mode"], "rigorous", (sensitive, sr))
        # Repo-wide lesson (empty globs) must match when files are specified.
        self.assertEqual(self.repo.apex("learn", "record", "--rule", "Keep functions small and typed", "--evidence", "E1").returncode, 0)
        rw = json.loads(self.repo.apex("learn", "match", "--files", "app.py", "--json").stdout)
        self.assertTrue(any("Keep functions small" in ls["rule"] for ls in rw["lessons"]), rw)

    def test_route_respects_agent_instructions_and_active_contract(self):
        self.repo.write("README.md", "# project\n")
        self.repo.commit("base")
        for path in ("AGENTS.md", "sub/CLAUDE.md", ".agents/skills/x/SKILL.md", ".mcp.json"):
            with self.subTest(path=path):
                plan = json.loads(self.repo.apex("route", "--files", path, "--json").stdout)
                self.assertIn("agent-config", plan["risks"])
                self.assertEqual(plan["mode"], "rigorous")
        for task in ("upgrade dependencies", "add network access", "change CI/CD"):
            with self.subTest(task=task):
                plan = json.loads(self.repo.apex("route", "--task", task, "--json").stdout)
                self.assertEqual(plan["mode"], "rigorous")
        self.repo.write("README.md", "revised\n")
        for mode in ("Standard", "Rigorous"):
            self.repo.write(".apex/work/contract.md", contract_text(mode=mode))
            status = json.loads(self.repo.apex("status", "--json").stdout)
            self.assertEqual(status["route"]["mode"], mode.lower())
            plan = json.loads(self.repo.apex("route", "--json").stdout)
            self.assertEqual(plan["commands"][-1], "apex check")
            self.assertFalse(any("contract init" in c or "apex quality" in c for c in plan["commands"]))

    def test_route_keeps_risk_from_source_instructions_and_contract_task(self):
        for path in ("skills/apex/SKILL.md", "agents/apex-reviewer.md"):
            with self.subTest(path=path):
                plan = json.loads(self.repo.apex("route", "--files", path, "--json").stdout)
                self.assertEqual(plan["mode"], "rigorous")
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard").replace("Task: demo", "Task: fix payments"))
        plan = json.loads(self.repo.apex("route", "--task", "fix typo", "--files", "README.md", "--json").stdout)
        self.assertIn("payments-data", plan["risks"])
        self.assertEqual(plan["mode"], "rigorous")

    def test_route_agent_paths_in_tasks_and_nested_workspaces(self):
        nested = "sub/.claude/agents/x.md"
        for path in (nested, "skills/apex/SKILL.md", "agents/apex-reviewer.md"):
            for args in (("--files", path), ("--task", "fix typo in " + path)):
                with self.subTest(args=args):
                    plan = json.loads(self.repo.apex("route", *args, "--json").stdout)
                    self.assertIn("agent-config", plan["risks"])
                    self.assertEqual(plan["mode"], "rigorous")
        self.repo.write(nested, "# Review")
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard"))
        self.assertIn(nested + " requires Rigorous", self.repo.apex("check").stdout)

    def test_route_contract_floor_and_sensitive_path_precedence(self):
        for path in (".github/workflows/check.yml", "./.circleci/config.yml", "package.json", ".env"):
            with self.subTest(path=path):
                plan = json.loads(self.repo.apex("route", "--task", "fix typo in " + path, "--json").stdout)
                self.assertEqual(plan["mode"], "rigorous")
        self.repo.write(".apex/work/contract.md", contract_text(mode="Lightweight"))
        self.repo.write("README.md", "edit\n")
        self.assertEqual(json.loads(self.repo.apex("status", "--json").stdout)["route"]["mode"], "light")
        path = "sub/.claude/package.json"
        self.repo.write(path, '{"scripts":{"build":"echo ok"}}')
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard"))
        self.assertIn(path + " requires Rigorous", self.repo.apex("check").stdout)

    def test_route_includes_existing_diff_and_sensitive_directories(self):
        for path in (".claude/", ".github/workflows/"):
            plan = json.loads(self.repo.apex("route", "--task", "fix typo in " + path, "--json").stdout)
            self.assertEqual(plan["mode"], "rigorous", path)
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard"))
        self.repo.write("sub/.agents/skills/local/SKILL.md", "rules")
        for args in ((), ("--files", "README.md")):
            plan = json.loads(self.repo.apex("route", *args, "--json").stdout)
            self.assertEqual(plan["mode"], "rigorous", args)
            self.assertIn("agent-config", plan["risks"])

    def test_route_keeps_directory_and_rename_risks(self):
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "echo ok"}}})
        self.repo.write("AGENTS.md", "instructions")
        self.repo.write(".github/workflows/check.yml", "jobs: {}")
        self.repo.commit("base")
        for path in ("auth/", "payments/", "migrations/", "sub/queue/"):
            with self.subTest(path=path):
                plan = json.loads(self.repo.apex("route", "--files", path, "--json").stdout)
                self.assertEqual(plan["mode"], "rigorous")
        self.repo.git("mv", "AGENTS.md", "notes.md")
        self.repo.git("mv", ".github/workflows/check.yml", "archive.md")
        for cmd in ("route", "status"):
            data = json.loads(self.repo.apex(cmd, "--json").stdout)
            plan = data["route"] if cmd == "status" else data
            self.assertEqual(plan["mode"], "rigorous")
            self.assertIn("agent-config", plan["risks"])
            self.assertIn("ci-infra-deps", plan["risks"])

    def test_quality_flags_changed_issues_and_respects_strict_and_conventions(self):
        legacy = (
            "def old_fn(a: int) -> int:\n    try:\n        return a\n    except Exception:\n        pass\n    return 0\n"
            "def s1(a: int) -> int:\n    return a + 1\n"
            "def s2(a: int) -> int:\n    return a + 2\n"
            "def s3(a: int) -> int:\n    return a + 3\n"
        )
        self.repo.write("mod.py", legacy)
        self.repo.write("web.js", "export const ok = 1;\n")
        self.repo.commit("base")
        dup_block = "\n".join("    result_value_%d = compute_item_step(value, %d)" % (i, i) for i in range(6))
        changed = legacy + (
            "\ndef risky(items=[]):\n"
            "    try:\n        return len(items)\n    except:\n        return -1\n"
            "\ndef complex_fn(a, b, c, d, e, f, g, value):\n"
            "    if a:\n        if b:\n            if c:\n                if d:\n                    if e:\n                        return 1\n"
            + dup_block + "\n"
            + dup_block + "\n"
            "    return value\n"
        )
        self.repo.write("mod.py", changed + "\ndef flat_elif(x):\n    if x == 1:\n        return 1\n    elif x == 2:\n        return 2\n    elif x == 3:\n        return 3\n    elif x == 4:\n        return 4\n    elif x == 5:\n        return 5\n    return 0\n")
        self.repo.write("web.js", "// example: catch (e) {}\nexport function go() { try { run(); } catch (e) {} }\n")
        advisory = self.repo.apex("quality", "--json")
        self.assertEqual(advisory.returncode, 0, advisory.stdout + advisory.stderr)
        data = json.loads(advisory.stdout)
        rules = {f["rule"] for f in data["findings"]}
        for expected in ("mutable-default", "silent-except", "function-complex", "convention-drift", "duplicate-block"):
            self.assertIn(expected, rules, data["findings"])
        # Flat if/elif chain must not trigger nesting complexity.
        self.assertFalse(any("flat_elif" in f["message"] and "nesting=" in f["message"] for f in data["findings"]), data["findings"])
        # Comment-only JS catch example must not trigger silent-except.
        self.assertFalse(any(f["file"] == "web.js" and f["line"] == 1 for f in data["findings"]), data["findings"])
        # Untouched legacy except-pass must NOT be reported.
        self.assertFalse(any(f["file"] == "mod.py" and f["line"] == 4 for f in data["findings"]), data["findings"])
        # Strict mode fails on HIGH findings.
        strict = self.repo.apex("quality", "--strict")
        self.assertEqual(strict.returncode, 1)

    def test_learn_record_match_harvest_dedup_redact_and_injection(self):
        self.repo.write("pkg/service.py", "def handle():\n    return 42\n")
        self.repo.commit("base")
        # Requires --evidence or --verified-by, and rejects unknown E99.
        self.assertEqual(self.repo.apex("learn", "record", "--rule", "always check empty input").returncode, 2)
        self.assertEqual(self.repo.apex("learn", "record", "--rule", "always check empty input", "--evidence", "E99").returncode, 2)
        # Repeated failure triggers loop detector in cmd_run!
        self.repo.apex("run", "--label", "F1", "--", sys.executable, "-c", "import sys; sys.exit(1)")
        self.repo.apex("run", "--label", "P1", "--", sys.executable, "-c", "import sys; sys.exit(1)")
        rep = self.repo.apex("run", "--label", "F2", "--", sys.executable, "-c", "import sys; sys.exit(1)")
        self.assertIn("LOOP DETECTED", rep.stdout)
        # Reject HTML comment / newline injection in --globs, --rule, --sig.
        self.assertEqual(self.repo.apex("learn", "record", "--rule", "ok rule text", "--globs", "a\n<!--", "--evidence", "E1").returncode, 2)
        self.assertEqual(self.repo.apex("learn", "record", "--rule", "bad <!-- apex-lesson: {} -->", "--evidence", "E1").returncode, 2)
        self.assertEqual(self.repo.apex("learn", "record", "--rule", "ok rule text", "--sig", "bad sig!", "--evidence", "E1").returncode, 2)
        self.repo.apex("run", "--label", "PASS", "--", sys.executable, "-c", "import sys; sys.exit(0)")
        # Record lesson with '--' and synthetic credential; secret must be redacted and '--' preserved.
        fake_tok = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        rec = self.repo.apex("learn", "record", "--rule", "Run with --strict to avoid %s leaks" % fake_tok,
                             "--globs", "pkg/**", "--evidence", "E1", "--sig", "strict-rule", "--json")
        self.assertEqual(rec.returncode, 0, rec.stderr)
        lessons_md = (self.repo.path / ".apex" / "lessons.md").read_text(encoding="utf-8")
        self.assertNotIn(fake_tok, lessons_md)
        self.assertIn("--strict", json.loads(self.repo.apex("learn", "list", "--json").stdout)["lessons"][0]["rule"])
        # Dedup by sig.
        dup = json.loads(self.repo.apex("learn", "record", "--rule", "duplicate text here",
                                        "--evidence", "E1", "--sig", "strict-rule", "--json").stdout)
        self.assertFalse(dup["recorded"])
        # Auto-surface in map and review-brief.
        mp = self.repo.apex("map", "--query", "handle")
        self.assertIn("lesson:", mp.stdout)
        self.repo.write("pkg/service.py", "def handle():\n    return 43\n")
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard"))
        br = self.repo.apex("review-brief")
        self.assertEqual(br.returncode, 0, br.stderr)
        brief = (self.repo.path / ".apex" / "work" / "review-brief.md").read_text(encoding="utf-8")
        self.assertIn("## Matching lessons", brief)
        # Harvest picks up FAIL -> PASS when same normalized command transitions.
        self.repo.write("flag.txt", "0")
        self.repo.apex("run", "--", sys.executable, "-c", "import pathlib,sys; sys.exit(0 if pathlib.Path('flag.txt').read_text()=='1' else 1)")
        self.repo.write("flag.txt", "1")
        self.repo.apex("run", "--", sys.executable, "-c", "import pathlib,sys; sys.exit(0 if pathlib.Path('flag.txt').read_text()=='1' else 1)")
        harv = json.loads(self.repo.apex("learn", "harvest", "--json").stdout)
        self.assertGreaterEqual(harv["count"], 1)
        # Symlinked lessons.md must be refused.
        os.remove(str(self.repo.path / ".apex" / "lessons.md"))
        os.symlink("/etc/hosts", str(self.repo.path / ".apex" / "lessons.md"))
        self.assertEqual(self.repo.apex("learn", "record", "--rule", "blocked symlink test", "--evidence", "E1").returncode, 2)
        # Symlinked .apex directory itself must also be refused.
        outside = Path(self._tmp.name) / "outside_apex"
        outside.mkdir()
        shutil.rmtree(str(self.repo.path / ".apex"))
        os.symlink(str(outside), str(self.repo.path / ".apex"))
        self.assertEqual(self.repo.apex("learn", "record", "--rule", "blocked dir symlink", "--verified-by", "echo ok").returncode, 2)
        self.assertFalse((outside / "lessons.md").exists())

    def test_heal_plans_fixes_and_detects_stuck_loop(self):
        self.repo.write("app.py", "x = 1\n")
        self.repo.commit("base")
        self.repo.write("app.py", "def f(a=[]):\n    pass\n# " + "APEX-" + "MUTATION\n")
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard"))
        h1 = self.repo.apex("heal", "--json")
        self.assertEqual(h1.returncode, 1)
        d1 = json.loads(h1.stdout)
        self.assertFalse(d1["ok"])
        self.assertEqual(d1["seen"], 1)
        self.assertFalse(d1["stuck"])
        joined = " ".join(a["cmd"] for a in d1["actions"])
        self.assertIn("apex discover --write", joined)
        self.assertIn("APEX-" "MUTATION", joined)
        self.assertIn("mutable-default", joined)
        # Second identical heal call triggers STUCK loop breaker.
        h2 = self.repo.apex("heal", "--json")
        d2 = json.loads(h2.stdout)
        self.assertEqual(d2["seen"], 2)
        self.assertTrue(d2["stuck"])
        self.assertIn("STUCK", d2["advice"])
        # Quality-high-only must still surface advisory items in text mode (not claim clean).
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "echo ok"}}})
        self.repo.write("app.py", "def f(a=[]):\n    pass\n")
        self.repo.remove(".apex/work/contract.md")
        qh = self.repo.apex("heal")
        self.assertEqual(qh.returncode, 0, qh.stdout + qh.stderr)
        self.assertIn("advisory quality item", qh.stdout)
        self.assertIn("mutable-default", qh.stdout)

    def test_status_auto_routes_and_check_folds_quality_heal_harvest_and_prune(self):
        self.repo.write("auth/service.py", "def ok():\n    return 1\n")
        self.repo.write("web.js", "export const x = 1;\n")
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "echo ok"}}})
        self.repo.commit("base")
        # Record a lesson matching auth/service.py and a stale lesson matching deleted/missing files.
        self.repo.apex("run", "--label", "F", "--", sys.executable, "-c", "import sys; sys.exit(1)")
        self.repo.apex("run", "--label", "P", "--", sys.executable, "-c", "import sys; sys.exit(0)")
        self.repo.apex("learn", "record", "--rule", "Check auth revocation on every call", "--globs", "auth/**", "--evidence", "E2", "--sig", "auth-rev")
        self.repo.apex("learn", "record", "--rule", "Dead rule for removed dir", "--globs", "gone/**", "--evidence", "E2", "--sig", "dead-gone")
        self.repo.write("auth/service.py", "def login(items=[]):\n    return items\n")
        self.repo.write("web.js", "export function go() {\n  try {\n    work();\n  } catch (e) {\n  }\n}\n")
        # status automatically surfaces route (rigorous due to auth/) and matching lesson in 1 call!
        st = self.repo.apex("status", "--json")
        self.assertEqual(st.returncode, 0, st.stderr)
        sdata = json.loads(st.stdout)
        self.assertEqual(sdata["route"]["mode"], "rigorous")
        self.assertIn("security-auth", sdata["route"]["risks"])
        self.assertTrue(any("auth revocation" in ls["rule"] for ls in sdata["lessons_matched"]), sdata)
        # check --diff-only --no-record must NOT write .apex/work/heal.json even when failing --strict-quality.
        heal_path = self.repo.path / ".apex" / "work" / "heal.json"
        if heal_path.exists():
            heal_path.unlink()
        chk_nr = self.repo.apex("check", "--diff-only", "--no-record", "--strict-quality", "--json")
        self.assertEqual(chk_nr.returncode, 1)
        cdata = json.loads(chk_nr.stdout)
        self.assertFalse(cdata["ok"])
        self.assertGreaterEqual(cdata["quality"]["high"], 2)  # Python mutable-default + JS multi-line empty catch
        self.assertFalse(heal_path.exists())
        # Rigorous check blocks on quality HIGH and prints inline heal commands.
        self.repo.write(".apex/work/contract.md", contract_text(mode="Rigorous"))
        chk_rig = self.repo.apex("check")
        self.assertEqual(chk_rig.returncode, 1)
        self.assertIn("quality:", chk_rig.stdout)
        self.assertIn("[BLOCK]", chk_rig.stdout)
        self.assertIn("heal:", chk_rig.stdout)
        # Clean code + passing evidence emits learn harvest hint on PASS.
        self.repo.write("auth/service.py", "def login():\n    return True\n")
        self.repo.write("web.js", "export const x = 2;\n")
        self.repo.write("flag.txt", "0")
        toggle_cmd = "import pathlib,sys; sys.exit(0 if pathlib.Path('flag.txt').read_text()=='1' else 1)"
        self.repo.apex("run", "--", sys.executable, "-c", toggle_cmd)
        self.repo.write("flag.txt", "1")
        self.repo.apex("run", "--", sys.executable, "-c", toggle_cmd)
        self.repo.write(".apex/work/contract.md", contract_text(mode="Standard", rows=[("AC1", "ok", "`echo ok`", "must", "PASS", "E2")]))
        self.repo.apex("run", "--label", "AC1", "--", "echo", "ok")
        ac1_id = self.repo.evidence()[-1]["id"]
        self.repo.apex("contract", "set", "AC1", "--evidence", ac1_id)
        chk_pass = self.repo.apex("check")
        self.assertEqual(chk_pass.returncode, 0, chk_pass.stdout + chk_pass.stderr)
        self.assertIn("learn:", chk_pass.stdout)
        # learn prune flags stale lesson without deleting, handles sig collisions and empty sig safely.
        lpath = self.repo.path / ".apex" / "lessons.md"
        lpath.write_text(
            lpath.read_text(encoding="utf-8")
            + '- [auth/**] live dup sig (E2) <!-- apex-lesson: {"sig":"dup","globs":["auth/**"],"rule":"live dup sig","evidence":"E2"} -->\n'
            + '- [missing/**] stale dup sig (E2) <!-- apex-lesson: {"sig":"dup","globs":["missing/**"],"rule":"stale dup sig","evidence":"E2"} -->\n'
            + '- [old/**] stale empty sig (E2) <!-- apex-lesson: {"sig":"","globs":["old/**"],"rule":"stale empty sig","evidence":"E2"} -->\n',
            encoding="utf-8",
        )
        pr_dry = json.loads(self.repo.apex("learn", "prune", "--json").stdout)
        self.assertEqual(pr_dry["stale"], 3)
        self.assertEqual(pr_dry["removed"], 0)
        pr_app = json.loads(self.repo.apex("learn", "prune", "--apply", "--json").stdout)
        self.assertEqual(pr_app["removed"], 3)
        remaining = json.loads(self.repo.apex("learn", "list", "--json").stdout)["lessons"]
        self.assertEqual([ls["rule"] for ls in remaining], ["Check auth revocation on every call", "live dup sig"])
        # Opt-in hook template must be valid JSON.
        hook = json.loads((ROOT / "skills" / "apex" / "templates" / "apex-hook.json").read_text(encoding="utf-8"))
        self.assertIn("hooks", hook)

    def test_contract_init_autofills_q1_and_heal_avoids_recursive_reviewer(self):
        self.repo.write("a.py", "x = 1\n")
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "python3 -m unittest discover -s tests"}}})
        self.repo.commit("base")
        self.repo.write("a.py", "x = 2\n")
        init = self.repo.apex("contract", "init", "--mode", "Rigorous", "--task", "demo", "--scope", "a.py")
        self.assertEqual(init.returncode, 0, init.stderr)
        ctext = (self.repo.path / ".apex" / "work" / "contract.md").read_text(encoding="utf-8")
        self.assertIn("`python3 -m unittest discover -s tests`", ctext)
        self.assertNotIn("<suite command>", ctext)
        # Without configured reviewers, heal must NOT advise running review-run --reviewer <reviewer>.
        self.repo.apex("diff")
        h = json.loads(self.repo.apex("heal", "--json").stdout)
        joined = " ".join(a["cmd"] for a in h["actions"])
        self.assertIn("do not recursively invoke", joined)
        self.assertNotIn("review-run --reviewer <reviewer>", joined)
        self.assertIn("apex contract set Q2 --status PASS --evidence E1", joined)
        # Clean repo status reminds agents to re-check route with --task.
        self.repo.remove(".apex/work/contract.md")
        self.repo.commit("clean")
        st_clean = self.repo.apex("status")
        self.assertIn("re-check with `apex route --task", st_clean.stdout)

    def test_contract_init_warns_when_scope_excludes_tests_and_heal_shows_exception_format(self):
        self.repo.write("ratelimit/limiter.py", "x = 1\n")
        self.repo.write("tests/test_limiter.py", "import unittest\n")
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "python3 -m unittest discover -s tests"}}})
        self.repo.commit("base")
        init_narrow = self.repo.apex(
            "contract", "init", "--mode", "Standard", "--task", "demo", "--scope", "ratelimit/",
        )
        self.assertEqual(init_narrow.returncode, 0, init_narrow.stderr)
        self.assertIn("excludes test paths (tests/)", init_narrow.stdout)
        self.assertIn("ratelimit/,tests/", init_narrow.stdout)
        # Re-initializing with tests/ included silences the advisory note.
        init_wide = self.repo.apex(
            "contract", "init", "--force", "--mode", "Standard", "--task", "demo", "--scope", "ratelimit/,tests/",
        )
        self.assertEqual(init_wide.returncode, 0, init_wide.stderr)
        self.assertNotIn("excludes test paths", init_wide.stdout)
        # Narrow scope + test edit produces a heal action with the exact EXCEPTION_RE syntax.
        self.repo.apex(
            "contract", "init", "--force", "--mode", "Standard", "--task", "demo", "--scope", "ratelimit/",
        )
        self.repo.write("tests/test_limiter.py", "import unittest\n# edited\n")
        h = json.loads(self.repo.apex("heal", "--json").stdout)
        scope_cmds = [a["cmd"] for a in h["actions"] if "BLOCK scope tests/test_limiter.py" in a["issue"]]
        self.assertEqual(len(scope_cmds), 1)
        self.assertIn("## Exceptions", scope_cmds[0])
        self.assertIn("- scope tests/test_limiter.py: <reason> (approved by <approver>)", scope_cmds[0])
        self.assertIn("do not overwrite start.json or invent approval", scope_cmds[0])


if __name__ == "__main__":
    unittest.main()
