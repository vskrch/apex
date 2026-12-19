import copy
import unittest

from migrate import MigrationError
from migrate.ledger import apply_entry
from migrate.runner import run_migrations


class HiddenMigrations(unittest.TestCase):
    def test_apply_entry_validates_and_blocks_negative(self):
        state = {"balances": {"a": 5}, "applied": []}
        for bad in (
            {"account": "", "delta": 1},
            {"account": 123, "delta": 1},
            {"account": "a", "delta": True},
            {"account": "a", "delta": 1.5},
            {"account": "a", "delta": -6},
        ):
            with self.assertRaises(MigrationError):
                apply_entry(state, bad)
        self.assertEqual(state, {"balances": {"a": 5}, "applied": []})

    def test_idempotent_rerun_does_not_double_credit(self):
        state = {"balances": {"a": 10}, "applied": []}
        migs = [
            {"id": "m1", "version": 1, "entries": [{"account": "a", "delta": 5}]},
            {"id": "m2", "version": 2, "entries": [{"account": "b", "delta": 20}]},
        ]
        r1 = run_migrations(state, migs)
        self.assertEqual(r1["applied"], ["m1", "m2"])
        self.assertEqual(r1["skipped"], [])
        r2 = run_migrations(state, migs)
        self.assertEqual(r2["applied"], [])
        self.assertEqual(r2["skipped"], ["m1", "m2"])
        self.assertEqual(state["balances"], {"a": 15, "b": 20})

    def test_applies_in_ascending_version_order_even_with_gaps(self):
        state = {"balances": {}, "applied": []}
        migs = [
            {"id": "m10", "version": 10, "entries": [{"account": "a", "delta": -5}]},
            {"id": "m2", "version": 2, "entries": [{"account": "a", "delta": 10}]},
        ]
        res = run_migrations(state, migs)
        self.assertEqual(res["applied"], ["m2", "m10"])
        self.assertEqual(state["balances"]["a"], 5)

    def test_atomic_rollback_on_later_failure(self):
        state = {"balances": {"a": 10}, "applied": []}
        before = copy.deepcopy(state)
        migs = [
            {"id": "m1", "version": 1, "entries": [{"account": "a", "delta": 5}]},
            {"id": "m2", "version": 2, "entries": [{"account": "a", "delta": -50}]},
        ]
        with self.assertRaises(MigrationError):
            run_migrations(state, migs)
        self.assertEqual(state, before)

    def test_rejects_duplicate_ids_and_versions_and_bad_meta(self):
        base = {"balances": {"a": 10}, "applied": []}
        for bad_migs in (
            [{"id": "m1", "version": 1, "entries": []}, {"id": "m1", "version": 2, "entries": []}],
            [{"id": "m1", "version": 1, "entries": []}, {"id": "m2", "version": 1, "entries": []}],
            [{"id": "", "version": 1, "entries": []}],
            [{"id": "m1", "version": 0, "entries": []}],
            [{"id": "m1", "version": True, "entries": []}],
        ):
            state = copy.deepcopy(base)
            with self.assertRaises(MigrationError):
                run_migrations(state, bad_migs)
            self.assertEqual(state, base)

    def test_inputs_and_returned_state_not_aliased(self):
        state = {"balances": {"a": 1}, "applied": []}
        migs = [
            {"id": "m2", "version": 2, "entries": [{"account": "a", "delta": 2}]},
            {"id": "m1", "version": 1, "entries": [{"account": "a", "delta": 3}]},
        ]
        orig_order = [m["id"] for m in migs]
        res = run_migrations(state, migs)
        self.assertEqual([m["id"] for m in migs], orig_order)
        res["state"]["balances"]["a"] = 999
        self.assertEqual(state["balances"]["a"], 6)


if __name__ == "__main__":
    unittest.main()
