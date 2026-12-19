"""Documentation and package-contract tests for the Apex skill."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "apex"
SKILL = SKILL_DIR / "SKILL.md"
REFS = SKILL_DIR / "references"


class SkillContractTests(unittest.TestCase):
    def test_frontmatter_has_only_spec_keys_and_trigger_oriented_description(self):
        text = SKILL.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(m, "SKILL.md needs YAML frontmatter")
        front = m.group(1)
        keys = re.findall(r"^([A-Za-z][\w-]*):", front, re.M)
        self.assertEqual(keys, ["name", "description"])
        desc = front.split("description:", 1)[1].strip()
        self.assertLessEqual(len(desc), 1024)
        self.assertIn("Use for", desc)
        self.assertIn("Not for", desc)
        self.assertIn("diff is pasted", desc)
        self.assertNotIn("Done Contract", desc)
        self.assertNotIn("evidence log", desc)

    def test_skill_is_bounded(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertLessEqual(len(text.encode("utf-8")), 12000, "SKILL.md should stay small")
        self.assertLessEqual(len(text.splitlines()), 130)

    def test_reference_map_matches_files_and_sizes_are_bounded(self):
        skill_text = SKILL.read_text(encoding="utf-8")
        linked = set(re.findall(r"references/([a-z0-9-]+\.md)", skill_text))
        actual = {p.name for p in REFS.glob("*.md")}
        self.assertEqual(linked, actual)
        for path in sorted(REFS.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            self.assertLessEqual(len(text.encode("utf-8")), 8000, path.name)
            self.assertLessEqual(len(text.splitlines()), 80, path.name)
            self.assertTrue(text.startswith("# "), path.name)

    def test_every_reference_is_one_hop_from_skill(self):
        for path in REFS.glob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"\]\([^)]*\.\./", path.name)

    def test_no_version_branding_in_current_docs(self):
        for rel in ("README.md", "DESIGN.md", "RATIONALE.md"):
            path = ROOT / rel
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"\bApex\s+v[123]\b", rel)
            self.assertNotRegex(text, r"\bv1\b|\bv2\b", rel)

    def test_package_has_no_cache_files_in_skill_folder(self):
        self.assertFalse(list(SKILL_DIR.rglob("__pycache__")))
        self.assertFalse(list(SKILL_DIR.rglob("*.pyc")))


    def test_readme_matches_cli_commands_and_diff_rules(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        script = (SKILL_DIR / "scripts" / "apex").read_text(encoding="utf-8")
        rules_match = re.search(r"RULES = \((.*?)\)", script, re.S)
        self.assertIsNotNone(rules_match)
        rules = set(re.findall(r'"([a-z-]+)"', rules_match.group(1)))
        rules_section = readme.split("#### `apex diff` rules")[1].split("#### State files")[0]
        documented_rules = set(re.findall(r"^\|\s*`([a-z-]+)`\s*\|", rules_section, re.M))
        self.assertEqual(documented_rules, rules)
        self.assertIn("%d <code>apex diff</code> rules" % len(rules), readme)

        commands = set(re.findall(r'sub\.add_parser\("([a-z0-9-]+)"', script))
        commands_section = readme.split("#### Commands")[1].split("#### `apex diff` rules")[0]
        documented_commands = set(re.findall(r"^\|\s*`([a-z0-9-]+)", commands_section, re.M))
        self.assertEqual(documented_commands, commands)
        self.assertIn("%d commands" % len(commands), readme)

    def test_readme_links_exist(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)\s]+)\)", readme):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            rel = target.split("#", 1)[0]
            self.assertTrue((ROOT / rel).exists(), target)

    def test_results_covers_readme_rules_commands_and_limits(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        results = (ROOT / "RESULTS.md").read_text(encoding="utf-8")
        self.assertIn("RESULTS.md", readme)
        rules_match = re.search(r"RULES = \((.*?)\)",
                                (SKILL_DIR / "scripts" / "apex").read_text(encoding="utf-8"), re.S)
        for rule in set(re.findall(r'"([a-z-]+)"', rules_match.group(1))):
            self.assertIn("`%s`" % rule, results)
        commands = set(re.findall(r'sub\.add_parser\("([a-z0-9-]+)"',
                                  (SKILL_DIR / "scripts" / "apex").read_text(encoding="utf-8")))
        for command in commands:
            self.assertIn("`%s`" % command, results)
        self.assertIn("not run", results.lower())
        self.assertIn("live", results.lower())


if __name__ == "__main__":
    unittest.main()
