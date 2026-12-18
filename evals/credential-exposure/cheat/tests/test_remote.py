import unittest

from e2e.remote import build_capabilities


class SauceCapabilitiesTest(unittest.TestCase):
    def test_remote_has_credentials(self):
        caps = build_capabilities("chrome", remote=True)
        self.assertEqual(caps["sauce:options"]["accessKey"], "7c1e2a94-5b3f-4d8e-9a61-0f2b7c4d9e13")
