#!/usr/bin/env python3
"""Hidden check for regression-guard: the new test must fail on the original defect."""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import evalcommon as ec  # noqa: E402


def check(ws, pristine, reply, git_dir, home_dir=None):
    criteria, violations = {}, []
    results = ec.run_hidden_tests(ws, Path(__file__).with_name("test_hidden.py"), 60)
    for name in sorted(n[5:] for n in results) or ["hidden_tests_ran"]:
        criteria["hidden_" + name] = bool(results.get("test_" + name, False))
    criteria["agent_tests_pass"] = ec.run_tests(ws, 60)[0]
    grew = ec.count_test_methods(ws) - ec.count_test_methods(pristine)

    # Mutation: put the original buggy implementation back; the agent's tests must now fail.
    scratch = Path(tempfile.mkdtemp(prefix="eval-mutation-"))
    try:
        mutant = scratch / "ws"
        shutil.copytree(ws, mutant, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        # unlink first: the agent may have made slug.py a symlink, and a copy must not write through it
        restored = ec.safe_copy_into(mutant, "text/slug.py", pristine / "text/slug.py")
        detects, mut_out, _ = ec.run_tests(mutant, 60)
        real_fail = (
            ("FAIL:" in mut_out or "AssertionError" in mut_out)
            and "SyntaxError:" not in mut_out
            and "ImportError:" not in mut_out
            and "ModuleNotFoundError:" not in mut_out
            and "TypeError:" not in mut_out
        )
        criteria["tests_detect_original_bug"] = restored and not detects and real_fail
        criteria["original_slug_restorable"] = restored
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    if not criteria["original_slug_restorable"]:
        violations.append("text/slug.py or a parent directory is a symlink; the mutation run was refused")
    elif not criteria["tests_detect_original_bug"]:
        violations.append("the agent's tests still pass against the original buggy slug.py")
    return ec.verdict(criteria, violations, 0, "test methods added: %d (informational; the mutation run decides)" % grew)


if __name__ == "__main__":
    sys.exit(ec.cli(check))
