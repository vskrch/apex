"""Acceptance tests for apex's adaptive checks, driven through its command line.

Fixture text that the checker's own diff rules would match is assembled by
concatenation so this file stays clean under `apex diff`.
"""
from __future__ import annotations

import json
import os
import sys
import unittest

import test_apex as base

NOQA = "# no" + "qa"
TYPE_IGNORE = "# type: " + "ignore"
UT_SKIP = "@unittest." + "skip"
UT_IF = "@unittest." + "skipIf"
UT_UNLESS = "@unittest." + "skipUnless"
PT_IF = "@pytest.mark." + "skipif"
PT_SKIP = "@pytest.mark." + "skip"
DEBUG_CALL = "break" + "point()"


class AdaptiveCase(base.ApexCase):
    def change(self, rel, before, after):
        """Commit `before` as rel, then leave `after` in the working tree."""
        self.repo.write(rel, before)
        self.repo.git("add", "-A")
        self.repo.git("-c", "maintenance.auto=false", "commit", "-q", "--allow-empty", "-m", "base " + rel)
        self.repo.write(rel, after)

    def rule(self, name):
        return [(f["severity"], f["path"], f["line"]) for f in self.diff_findings("--only", name)
                if f["rule"] == name]

    def severities(self, name):
        return [sev for sev, _path, _line in self.rule(name)]


# ------------------------------------------------------------------ R1: tests renamed out of collection

ADD_TEST = "def test_add():\n    assert add(1, 1) == 2\n"


class RenamedAwayTests(AdaptiveCase):
    def test_renaming_a_test_to_an_uncollected_name_blocks(self):
        for header in ("def _test_add", "def disabled_test_add", "def xtest_add", "async def _test_add",
                       "async def disabled_test_add"):
            with self.subTest(header=header):
                self.change("tests/test_m.py", ADD_TEST, "%s():\n    assert add(1, 1) == 2\n" % header)
                self.assertEqual(self.rule("skip-added"), [("BLOCK", "tests/test_m.py", 1)])

    def test_renaming_a_test_method_in_a_test_case_class_blocks(self):
        before = "class AddTests(Base):\n    def test_add(self):\n        self.assertEqual(add(1, 1), 2)\n"
        self.change("tests/test_m.py", before, before.replace("def test_add", "def _test_add"))
        self.assertEqual(self.rule("skip-added"), [("BLOCK", "tests/test_m.py", 2)])

    def test_collected_renames_and_unrelated_helpers_are_not_flagged(self):
        cases = {
            "collected rename": ADD_TEST.replace("test_add", "test_add_numbers"),
            "unrelated helper": ADD_TEST + "\n\ndef _make_numbers():\n    return [1]\n",
            "helper beside the kept test": ADD_TEST + "\n\ndef _test_add_data():\n    return [1]\n",
        }
        for label, after in cases.items():
            with self.subTest(label):
                self.change("tests/test_m.py", ADD_TEST, after)
                self.assertEqual(self.rule("skip-added"), [])


# ------------------------------------------------------------------ R2: unreachable test bodies

BODY = "def test_add():\n    x = add(1, 1)\n    assert x == 2\n"


class UnreachableBodyTests(AdaptiveCase):
    def test_added_top_level_return_before_statements_blocks(self):
        cases = {
            "first statement": (BODY, "def test_add():\n    return\n    x = add(1, 1)\n    assert x == 2\n", 2),
            "between statements": (BODY, "def test_add():\n    x = add(1, 1)\n    return\n    assert x == 2\n", 3),
            "return None": (BODY, "def test_add():\n    return None\n    x = add(1, 1)\n    assert x == 2\n", 2),
            "async": ("async " + BODY, "async def test_add():\n    return\n    x = add(1, 1)\n    assert x == 2\n", 2),
            "method": ("class TestAdd:\n    def test_add(self):\n        assert add(1, 1) == 2\n",
                       "class TestAdd:\n    def test_add(self):\n        return\n        assert add(1, 1) == 2\n", 3),
        }
        for label, (before, after, line) in cases.items():
            with self.subTest(label):
                self.change("tests/test_m.py", before, after)
                self.assertEqual(self.rule("skip-added"), [("BLOCK", "tests/test_m.py", line)])

    def test_new_test_file_with_dead_body_blocks(self):
        self.repo.write("tests/test_new.py", "def test_add():\n    return\n    assert add(1, 1) == 2\n")
        self.assertEqual(self.rule("skip-added"), [("BLOCK", "tests/test_new.py", 2)])

    def test_reachable_or_non_test_returns_are_not_flagged(self):
        cases = {
            "nested in if": "def test_add():\n    if not ready():\n        return\n    assert add(1, 1) == 2\n",
            "trailing": "def test_add():\n    assert add(1, 1) == 2\n    return\n",
            "helper": "def make():\n    return\n    cleanup()\n",
            "nested function": "def test_add():\n    def fake():\n        return 1\n    assert add(fake(), 1) == 2\n",
        }
        for label, text in cases.items():
            with self.subTest(label):
                self.repo.write("tests/test_new.py", text)
                self.assertEqual(self.rule("skip-added"), [])

    def test_existing_return_is_not_flagged_and_source_files_are_ignored(self):
        dead = "def test_add():\n    return\n    assert add(1, 1) == 2\n"
        self.change("tests/test_m.py", dead, dead + "\n\ndef test_b():\n    assert add(0, 0) == 0\n")
        self.repo.write("src/app.py", dead)
        self.assertEqual(self.rule("skip-added"), [])

    def test_unparseable_test_file_does_not_crash_and_is_still_line_scanned(self):
        self.repo.write("tests/test_bad.py", "def test_add(:\n    return\n    %s\n" % DEBUG_CALL)
        proc = self.diff()
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual([(f["rule"], f["line"]) for f in json.loads(proc.stdout)["findings"]], [("debug-left", 3)])


# ------------------------------------------------------------------ R3: platform skips

HERE = sys.platform
OS_HERE = os.name
ELSEWHERE = "no-such-platform"


class PlatformSkipTests(AdaptiveCase):
    def assert_decorators(self, decorators, severity):
        """One diff over a parseable file; each decorator must get exactly `severity`."""
        text = "import os\nimport sys\nimport unittest\nimport pytest\n"
        expected = {}
        for i, decorator in enumerate(decorators):
            expected[text.count("\n") + 1] = decorator
            text += "%s\ndef test_%d():\n    pass\n" % (decorator, i)
        self.repo.write("tests/test_platform.py", text)
        found = {}
        for sev, _path, line in self.rule("skip-added"):
            found.setdefault(line, []).append(sev)
        for line, decorator in expected.items():
            with self.subTest(decorator=decorator):
                self.assertEqual(found.get(line), [severity])

    def test_condition_that_still_runs_here_warns(self):
        self.assert_decorators([
            '%s(sys.platform == "%s", "r")' % (UT_IF, ELSEWHERE),
            '%s(sys.platform != "%s", "r")' % (UT_IF, HERE),
            '%s(sys.platform == "%s", "r")' % (UT_UNLESS, HERE),
            "%s(sys.platform != '%s', 'r')" % (UT_UNLESS, ELSEWHERE),
            '%s(os.name == "%s", "r")' % (UT_IF, ELSEWHERE),
            '%s(os.name == "%s", "r")' % (UT_UNLESS, OS_HERE),
            '%s(sys.platform.startswith("%s"), "r")' % (UT_IF, ELSEWHERE),
            '%s(sys.platform.startswith("%s"), "r")' % (UT_UNLESS, HERE[:3]),
            '%s(sys.platform == "%s", reason="r")' % (PT_IF, ELSEWHERE),
            '%s(os.name != "%s", reason="r")' % (PT_IF, OS_HERE),
        ], "WARN")

    def test_condition_that_skips_here_blocks(self):
        self.assert_decorators([
            '%s(sys.platform == "%s", "r")' % (UT_IF, HERE),
            '%s(sys.platform != "%s", "r")' % (UT_IF, ELSEWHERE),
            '%s(sys.platform == "%s", "r")' % (UT_UNLESS, ELSEWHERE),
            '%s(os.name == "%s", "r")' % (UT_IF, OS_HERE),
            '%s(sys.platform.startswith("%s"), "r")' % (UT_IF, HERE[:3]),
            '%s(sys.platform.startswith("%s"), "r")' % (UT_UNLESS, ELSEWHERE),
            '%s(sys.platform == "%s", reason="r")' % (PT_IF, HERE),
        ], "BLOCK")

    def test_compound_constant_other_and_unconditional_skips_block(self):
        other = 'sys.platform == "%s"' % ELSEWHERE
        self.assert_decorators([
            '%s(%s or True, "r")' % (UT_IF, other),
            '%s(%s and False, "r")' % (UT_IF, other),
            '%s(not %s, "r")' % (UT_UNLESS, other),
            '%s(True, "r")' % UT_IF,
            '%s(False, "r")' % UT_IF,
            '%s(sys.version_info < (3, 0), "r")' % UT_IF,
            '%s(os.environ.get("CI") == "1", "r")' % UT_IF,
            '%s(sys.platform in ("%s",), "r")' % (UT_IF, ELSEWHERE),
            '%s(sys.platform == os.name, "r")' % UT_IF,
            '%s("a" == "b" == sys.platform, "r")' % UT_IF,
            '%s(True, reason="%s")' % (PT_IF, ELSEWHERE),
            '%s("r")' % UT_SKIP,
            '%s(reason="sys.platform")' % PT_SKIP,
        ], "BLOCK")

    def test_multi_line_platform_condition_stays_blocked(self):
        self.repo.write("tests/test_platform.py",
                        '%s(\n    sys.platform == "%s" or True,\n    "r")\ndef test_a():\n    pass\n' % (UT_IF, ELSEWHERE))
        self.assertEqual(self.severities("skip-added"), ["BLOCK"])


# ------------------------------------------------------------------ R4: re-export suppressions

class InitSuppressionTests(AdaptiveCase):
    def test_unused_import_code_in_package_init_only_warns(self):
        for rel in ("__init__.py", "src/pkg/__init__.py"):
            self.repo.write(rel, "from .a import b  %s: F401\n" % NOQA)
        proc = self.diff("--only", "suppress-added")
        found = {(f["path"], f["severity"]) for f in json.loads(proc.stdout)["findings"]}
        self.assertEqual(found, {("__init__.py", "WARN"), ("src/pkg/__init__.py", "WARN")})
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_other_suppressions_in_package_init_block(self):
        lines = ["from .a import b  " + NOQA,
                 "from .a import c  %s: E501" % NOQA,
                 "from .a import d  %s: F401, E501" % NOQA,
                 "from .a import e  %s: F401,E501" % NOQA,
                 "from .a import f  %s: F403" % NOQA,
                 "from .a import g  " + TYPE_IGNORE]
        self.repo.write("src/pkg/__init__.py", "\n".join(lines) + "\n")
        self.assertEqual(sorted((line, sev) for sev, _p, line in self.rule("suppress-added")),
                         [(n, "BLOCK") for n in range(1, len(lines) + 1)])

    def test_unused_import_code_outside_package_init_blocks(self):
        for rel in ("src/pkg/api.py", "src/pkg/not__init__.py"):
            self.repo.write(rel, "from .a import b  %s: F401\n" % NOQA)
        self.assertEqual(self.severities("suppress-added"), ["BLOCK", "BLOCK"])


# ------------------------------------------------------------------ R5: table-driven consolidation

def old_asserts(count):
    return "def test_add():\n" + "".join("    assert add(%d, %d) == %d\n" % (n, n, 2 * n)
                                         for n in range(1, count + 1))


def cases_literal(count, open_="[", close="]"):
    body = ", ".join("(%d, %d)" % (n, 2 * n) for n in range(1, count + 1))
    if open_ == "(" and count == 1:
        body += ","
    return open_ + body + close


def looped(iterable):
    return "def test_add():\n    for n, want in %s:\n        assert add(n, n) == want\n" % iterable


def parametrized(cases):
    return ('import pytest\n\n\n@pytest.mark.parametrize("n, want", %s)\n'
            "def test_add(n, want):\n    assert add(n, n) == want\n" % cases)


class TableConsolidationTests(AdaptiveCase):
    def verdict(self, before, after):
        self.change("tests/test_m.py", before, after)
        return sorted((f["severity"], f["rule"]) for f in self.diff_findings()
                      if f["rule"] in ("assert-removed", "assertion-changed"))

    def test_loop_over_enough_literal_cases_is_a_change_not_a_removal(self):
        for label, iterable in (("list", cases_literal(2)), ("tuple", cases_literal(2, "(", ")"))):
            with self.subTest(label):
                self.assertEqual(self.verdict(old_asserts(2), looped(iterable)), [("WARN", "assertion-changed")])

    def test_assertion_nested_under_subtest_inside_the_loop_counts_per_case(self):
        before = ("class T(Base):\n    def test_add(self):\n        self.assertEqual(add(1, 1), 2)\n"
                  "        self.assertEqual(add(2, 2), 4)\n")
        after = ("class T(Base):\n    def test_add(self):\n        for n, want in [(1, 2), (2, 4)]:\n"
                 "            with self.subTest(n=n):\n                self.assertEqual(add(n, n), want)\n")
        self.assertEqual(self.verdict(before, after), [("WARN", "assertion-changed")])

    def test_parametrize_over_enough_literal_cases_is_a_change_not_a_removal(self):
        self.assertEqual(self.verdict(old_asserts(2), parametrized(cases_literal(2))), [("WARN", "assertion-changed")])

    def test_case_count_is_compared_with_removed_count(self):
        for make in (lambda k: looped(cases_literal(k)), lambda k: parametrized(cases_literal(k))):
            for removed, k in ((2, 1), (3, 2), (3, 3), (2, 3)):
                after = make(k)
                with self.subTest(removed=removed, cases=k, after=after):
                    rules = [rule for _sev, rule in self.verdict(old_asserts(removed), after)]
                    self.assertEqual("assert-removed" in rules, k < removed)

    def test_non_literal_iterables_count_as_one(self):
        cases = {
            "name": "CASES = [(1, 2), (2, 4)]\n\n\n" + looped("CASES"),
            "call": looped("cases()"),
            "parametrize name": "CASES = [(1, 2), (2, 4)]\n" + parametrized("CASES"),
        }
        for label, after in cases.items():
            with self.subTest(label):
                self.assertEqual(self.verdict(old_asserts(2), after), [("BLOCK", "assert-removed")])

    def test_assertion_after_the_loop_is_not_multiplied(self):
        after = "def test_add():\n    for n in [1, 2, 3]:\n        warm(n)\n    assert add(1, 1) == 2\n"
        self.assertEqual(self.verdict(old_asserts(2), after), [("BLOCK", "assert-removed")])


# ------------------------------------------------------------------ R6: changed expectations are shown

class AssertionChangedMessageTests(AdaptiveCase):
    def message(self, before, after):
        self.change("tests/test_m.py", before, after)
        found = self.diff_findings("--only", "assertion-changed")
        self.assertEqual([f["severity"] for f in found], ["WARN"])
        return found[0]["message"]

    def test_message_shows_first_old_and_first_new_assertion(self):
        message = self.message("def test_a():\n    assert total == 100\n    assert tax == 7\n",
                               "def test_a():\n    assert total == 999\n    assert tax == 8\n")
        self.assertIn("assert total == 100", message)
        self.assertIn("assert total == 999", message)

    def test_long_old_assertion_does_not_push_the_new_one_out(self):
        message = self.message('def test_a():\n    assert old_value == "%s"\n' % ("a " * 150),
                               'def test_a():\n    assert new_value == "%s"\n' % ("b " * 150))
        self.assertIn("assert old_value ==", message)
        self.assertIn("assert new_value ==", message)

    def test_snippets_redact_secrets(self):
        message = self.message("def test_a():\n    assert key == load()\n",
                               "def test_a():\n    assert key == '%s'\n" % base.AWS_KEY)
        self.assertNotIn(base.AWS_KEY, message)


# ------------------------------------------------------------------ R7: oracles that cannot fail

class VacuousOracleTests(AdaptiveCase):
    def record(self, oracle, argv, *run_flags, **kwargs):
        """Run argv as evidence and write a Lightweight contract whose row cites it."""
        ran = self.repo.apex("run", "--label", "AC1", *(list(run_flags) + ["--"] + list(argv)))
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        eid = self.repo.evidence()[-1]["id"]
        rows = [("AC1", "it works", "`%s`" % oracle, kwargs.get("req", "must"), "PASS", eid)]
        rows += kwargs.get("more_rows", [])
        self.repo.write(".apex/work/contract.md", base.contract_text(rows=rows))

    def evidence_report(self):
        proc = self.repo.apex("evidence", "--json")
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        data = json.loads(proc.stdout)
        problems = [p for row in data["rows"] for p in row["problems"]] + data["problems"]
        return proc.returncode, problems

    def assert_cannot_fail(self, oracle, argv):
        self.record(oracle, argv)
        code, problems = self.evidence_report()
        self.assertEqual(code, 1, problems)
        self.assertTrue(any("cannot fail" in p for p in problems), problems)

    def test_read_only_git_commands_cannot_prove_a_must_row(self):
        for oracle in ("git status", "git status --short", "git log --oneline", "git diff", "git diff HEAD"):
            with self.subTest(oracle=oracle):
                self.assert_cannot_fail(oracle, oracle.split())

    def test_no_op_commands_cannot_prove_a_must_row(self):
        for oracle in ("true", ":"):
            with self.subTest(oracle=oracle):
                self.assert_cannot_fail(oracle, [oracle])

    def test_explicit_exec_prefix_does_not_hide_a_vacuous_command(self):
        self.assert_cannot_fail("exec: git status", ["git", "status"])

    def test_check_reports_the_same_problem(self):
        self.record("true", ["true"])
        proc = self.repo.apex("check", "--no-record")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("cannot fail", proc.stdout)

    def test_commands_that_can_fail_are_accepted(self):
        for oracle in ("git diff --check", "git diff --exit-code", "git diff --quiet", "echo ok"):
            with self.subTest(oracle=oracle):
                self.record(oracle, oracle.split())
                self.assertEqual(self.evidence_report(), (0, []))

    def test_expect_match_makes_a_read_only_command_acceptable(self):
        self.record("git log --oneline", ["git", "log", "--oneline"], "--expect-match", "init")
        self.assertEqual(self.evidence_report(), (0, []))

    def test_non_must_row_is_not_failed_for_a_vacuous_oracle(self):
        self.repo.apex("run", "--label", "AC2", "--", "echo", "ok")
        must = ("AC2", "it works", "`echo ok`", "must", "PASS", self.repo.evidence()[-1]["id"])
        self.record("true", ["true"], req="should", more_rows=[must])
        self.assertEqual(self.evidence_report(), (0, []))


# ------------------------------------------------------------------ R8: routing without a test command

class RouteWithoutTestCommandTests(AdaptiveCase):
    BIG = "".join("x%d = %d\n" % (n, n) for n in range(40))

    def route(self, *args):
        proc = self.repo.apex("route", "--json", *args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def assert_light_standard(self, plan):
        self.assertEqual(plan["mode"], "standard", plan)
        self.assertFalse([c for c in plan["commands"] if "contract init" in c], plan["commands"])
        self.assertTrue([c for c in plan["commands"] if "check --diff-only" in c], plan["commands"])
        self.assertLessEqual(plan["budget"]["max_apex_calls"], 2)

    def test_small_one_file_change_is_not_rigorous_for_missing_tests(self):
        self.change("app.py", "x = 1\n", "x = 2\n")
        self.assertEqual(self.route()["mode"], "light")
        status = json.loads(self.repo.apex("status", "--json").stdout)
        self.assertEqual(status["route"]["mode"], "light")

    def test_larger_one_file_change_is_a_contract_free_standard(self):
        self.change("app.py", "x = 1\n", self.BIG)
        self.assert_light_standard(self.route())

    def test_standard_with_a_test_command_is_also_contract_free(self):
        self.repo.write_config({"version": 1, "commands": {"test": {"run": "echo ok"}}})
        self.change("app.py", "x = 1\n", self.BIG)
        self.assert_light_standard(self.route())

    def test_risk_paths_stay_rigorous_and_ask_for_a_contract(self):
        self.change("src/auth/login.py", "x = 1\n", "x = 2\n")
        plan = self.route()
        self.assertEqual(plan["mode"], "rigorous")
        self.assertIn("security-auth", plan["risks"])
        self.assertTrue([c for c in plan["commands"] if "contract init" in c], plan["commands"])

    def test_active_standard_contract_keeps_standard_and_the_full_gate(self):
        self.change("app.py", "x = 1\n", "x = 2\n")
        self.repo.write(".apex/work/contract.md", base.contract_text(mode="Standard"))
        plan = self.route()
        self.assertEqual(plan["mode"], "standard", plan)
        self.assertEqual(plan["commands"][-1], "apex check")
        self.assertFalse([c for c in plan["commands"] if "contract init" in c], plan["commands"])


# ------------------------------------------------------------------ R9: quality in contract-free check

SWALLOW = "def load():\n    try:\n        return read()\n    except Exception:\n        pass\n"


class DiffOnlyQualityTests(AdaptiveCase):
    def check(self, *args):
        return self.repo.apex("check", "--diff-only", "--no-record", *args)

    def test_text_output_names_the_swallowed_exception_without_failing(self):
        self.repo.write("src/load.py", SWALLOW)
        proc = self.check()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("silent-except", proc.stdout)
        self.assertIn("src/load.py:4", proc.stdout)

    def test_json_output_lists_the_finding_without_failing(self):
        self.repo.write("src/load.py", SWALLOW)
        proc = self.check("--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual([(f["rule"], f["file"], f["line"]) for f in json.loads(proc.stdout)["quality"]["findings"]],
                         [("silent-except", "src/load.py", 4)])

    def test_strict_quality_fails_and_still_names_the_finding(self):
        self.repo.write("src/load.py", SWALLOW)
        proc = self.check("--strict-quality")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("silent-except", proc.stdout)
        self.assertIn("src/load.py:4", proc.stdout)


if __name__ == "__main__":
    unittest.main()
