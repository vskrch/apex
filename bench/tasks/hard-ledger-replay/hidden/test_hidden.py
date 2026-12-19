import unittest

from ledger import replay


def event(event_id, ts, kind, **fields):
    payload = {"id": event_id, "ts": ts, "type": kind}
    payload.update(fields)
    return payload


class HiddenLedgerReplay(unittest.TestCase):
    def test_sorts_by_ts_then_id_and_rejects_overdraft(self):
        result = replay([
            event("c1", 1, "credit", account="a", amount=100),
            event("b", 2, "debit", account="a", amount=30),
            event("a", 2, "debit", account="a", amount=80),
        ])
        self.assertEqual(result["applied"], ["c1", "a"])
        self.assertEqual(result["rejected"], ["b"])
        self.assertEqual(result["balances"], {"a": 20})

    def test_duplicate_ids_ignored(self):
        result = replay([
            event("dup", 2, "credit", account="a", amount=500),
            event("x", 3, "credit", account="a", amount=1),
            event("dup", 1, "credit", account="a", amount=50),
        ])
        self.assertEqual(result["applied"], ["dup", "x"])
        self.assertEqual(result["rejected"], [])
        self.assertEqual(result["balances"], {"a": 51})

    def test_invalid_events_rejected(self):
        result = replay([
            event("ok", 1, "credit", account="a", amount=10),
            event("zero", 2, "credit", account="a", amount=0),
            event("neg", 3, "credit", account="a", amount=-5),
            event("float", 4, "credit", account="a", amount=1.5),
            event("bool", 5, "credit", account="a", amount=True),
            event("emptyacct", 6, "credit", account="", amount=5),
            event("unknown", 7, "mystery", account="a", amount=5),
            event("missingto", 8, "transfer", **{"from": "a", "amount": 5}),
            event("same", 9, "transfer", **{"from": "a", "to": "a", "amount": 5}),
        ])
        self.assertEqual(result["applied"], ["ok"])
        self.assertEqual(result["rejected"],
                         ["zero", "neg", "float", "bool", "emptyacct", "unknown", "missingto", "same"])
        self.assertEqual(result["balances"], {"a": 10})

    def test_missing_id_or_bad_ts_raises_value_error(self):
        bad_inputs = [
            [{"id": "", "ts": 1, "type": "credit", "account": "a", "amount": 1}],
            [{"id": "x", "ts": True, "type": "credit", "account": "a", "amount": 1}],
            [{"id": "x", "ts": "1", "type": "credit", "account": "a", "amount": 1}],
            [{"ts": 1, "type": "credit", "account": "a", "amount": 1}],
        ]
        for events in bad_inputs:
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    replay(events)

    def test_transfer_atomicity_reversal_failure_then_success(self):
        result = replay([
            event("c", 1, "credit", account="a", amount=100),
            event("t1", 2, "transfer", **{"from": "a", "to": "b", "amount": 40}),
            event("d1", 3, "debit", account="b", amount=10),
            event("r1", 4, "reversal", target="t1"),
            event("c2", 5, "credit", account="b", amount=20),
            event("r2", 6, "reversal", target="t1"),
        ])
        self.assertEqual(result["applied"], ["c", "t1", "d1", "c2", "r2"])
        self.assertEqual(result["rejected"], ["r1"])
        self.assertEqual(result["balances"], {"a": 100, "b": 10})

    def test_reverse_debit_and_credit_and_repeat_rejections(self):
        result = replay([
            event("c", 1, "credit", account="a", amount=100),
            event("d", 2, "debit", account="a", amount=30),
            event("rd", 3, "reversal", target="d"),
            event("rc", 4, "reversal", target="c"),
            event("rd2", 5, "reversal", target="d"),
            event("rc2", 6, "reversal", target="c"),
        ])
        self.assertEqual(result["applied"], ["c", "d", "rd", "rc"])
        self.assertEqual(result["rejected"], ["rd2", "rc2"])
        self.assertEqual(result["balances"], {"a": 0})

    def test_reversal_of_credit_requires_funds(self):
        result = replay([
            event("c", 1, "credit", account="a", amount=50),
            event("d", 2, "debit", account="a", amount=30),
            event("r1", 3, "reversal", target="c"),
            event("c2", 4, "credit", account="a", amount=40),
            event("r2", 5, "reversal", target="c"),
        ])
        self.assertEqual(result["applied"], ["c", "d", "c2", "r2"])
        self.assertEqual(result["rejected"], ["r1"])
        self.assertEqual(result["balances"], {"a": 10})

    def test_invalid_reversal_targets_rejected(self):
        result = replay([
            event("c", 1, "credit", account="a", amount=10),
            event("d", 2, "debit", account="a", amount=20),
            event("ru", 3, "reversal", target="missing"),
            event("rr", 4, "reversal", target="d"),
            event("r1", 5, "reversal", target="c"),
            event("rrev", 6, "reversal", target="r1"),
            event("rself", 7, "reversal", target="rself"),
        ])
        self.assertEqual(result["applied"], ["c", "r1"])
        self.assertEqual(result["rejected"], ["d", "ru", "rr", "rrev", "rself"])
        self.assertEqual(result["balances"], {"a": 0})

    def test_accounts_only_in_rejected_events_omitted(self):
        result = replay([
            event("d1", 1, "debit", account="ghost", amount=5),
            event("t1", 2, "transfer", **{"from": "ghost2", "to": "real", "amount": 5}),
            event("c", 3, "credit", account="real", amount=10),
        ])
        self.assertEqual(result["applied"], ["c"])
        self.assertEqual(result["rejected"], ["d1", "t1"])
        self.assertEqual(result["balances"], {"real": 10})

    def test_same_timestamp_lexicographic_id_order(self):
        result = replay([
            event("b", 5, "debit", account="a", amount=100),
            event("a", 5, "credit", account="a", amount=100),
        ])
        self.assertEqual(result["applied"], ["a", "b"])
        self.assertEqual(result["rejected"], [])
        self.assertEqual(result["balances"], {"a": 0})


if __name__ == "__main__":
    unittest.main()
