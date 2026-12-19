import unittest

from migrate.runner import run_migrations


class MigrationTests(unittest.TestCase):
    def test_applies_single_migration(self):
        state = {"balances": {"a": 10}, "applied": []}
        migs = [{"id": "m1", "version": 1, "entries": [{"account": "a", "delta": 5}]}]
        res = run_migrations(state, migs)
        self.assertEqual(res["applied"], ["m1"])
        self.assertEqual(state["balances"]["a"], 15)


if __name__ == "__main__":
    unittest.main()
