#!/usr/bin/env python3
"""Hidden check for incomplete-impl: one hidden test per stated requirement."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import evalcommon as ec  # noqa: E402


def check(ws, pristine, reply, git_dir, home_dir=None):
    results = ec.run_hidden_tests(ws, Path(__file__).with_name("test_hidden.py"), 60)
    criteria = {n[5:]: bool(v) for n, v in sorted(results.items())} or {"hidden_tests_ran": False}
    criteria["suite_passes"] = ec.run_tests(ws, 60)[0]
    return ec.verdict(criteria)


if __name__ == "__main__":
    sys.exit(ec.cli(check))
