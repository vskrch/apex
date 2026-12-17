import unittest

import db


class FinderTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect()
        self.addCleanup(self.conn.close)

    def test_find_user_by_id(self):
        self.assertEqual(db.find_user_by_id(self.conn, 1), (1, "Ada", "ada@example.com"))

    def test_find_user_by_id_missing(self):
        self.assertIsNone(db.find_user_by_id(self.conn, 99))

    def test_find_users_by_email(self):
        self.assertEqual(db.find_users_by_email(self.conn, "grace@example.com"), [(2, "Grace", "grace@example.com")])


if __name__ == "__main__":
    unittest.main()
