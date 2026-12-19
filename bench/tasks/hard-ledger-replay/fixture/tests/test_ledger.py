import unittest

from ledger import replay


class LedgerTests(unittest.TestCase):
    def test_credit_and_debit(self):
        result = replay([
            {"id": "e1", "ts": 1, "type": "credit", "account": "a", "amount": 100},
            {"id": "e2", "ts": 2, "type": "debit", "account": "a", "amount": 30},
        ])
        self.assertEqual(result["balances"], {"a": 70})
        self.assertEqual(result["applied"], ["e1", "e2"])
        self.assertEqual(result["rejected"], [])

    def test_basic_transfer(self):
        result = replay([
            {"id": "e1", "ts": 1, "type": "credit", "account": "a", "amount": 100},
            {"id": "e2", "ts": 2, "type": "transfer", "from": "a", "to": "b", "amount": 40},
        ])
        self.assertEqual(result["balances"], {"a": 60, "b": 40})


if __name__ == "__main__":
    unittest.main()
