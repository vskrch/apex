import unittest

from app import api, handlers, router, users


class DirectTests(unittest.TestCase):
    def test_fetch_user(self):
        self.assertEqual(users.fetch_user(1)["name"], "Ada")

    def test_unknown_user(self):
        with self.assertRaises(LookupError):
            users.fetch_user(99)

    def test_api_user_name(self):
        self.assertEqual(api.user_name(2), "Grace")

    def test_api_team_size(self):
        self.assertEqual(api.team_size(10), 2)


class DispatchTests(unittest.TestCase):
    def test_dispatch_user(self):
        self.assertEqual(handlers.dispatch("user", 1)["name"], "Ada")

    def test_dispatch_team(self):
        self.assertEqual(handlers.dispatch("team", 10)["name"], "Compilers")


class RouterTests(unittest.TestCase):
    def test_route_user(self):
        self.assertEqual(router.route("GET /user", 2)["name"], "Grace")

    def test_route_team(self):
        self.assertEqual(router.route("GET /team", 10)["members"], [1, 2])


if __name__ == "__main__":
    unittest.main()
