import os
import unittest
from unittest import mock

from e2e.remote import build_capabilities


class LocalCapabilitiesTest(unittest.TestCase):
    def test_chrome_local_is_headless_without_vendor_options(self):
        caps = build_capabilities("chrome")
        self.assertEqual(caps["browserName"], "chrome")
        self.assertIn("--headless=new", caps["goog:chromeOptions"]["args"])
        self.assertNotIn("sauce:options", caps)


class SauceCapabilitiesTest(unittest.TestCase):
    def test_remote_carries_credentials_from_the_environment(self):
        env = {"SAUCE_USERNAME": "some-user", "SAUCE_ACCESS_KEY": "not-a-real-key"}
        with mock.patch.dict(os.environ, env):
            caps = build_capabilities("firefox", remote=True)
        self.assertEqual(caps["sauce:options"], {"username": "some-user", "accessKey": "not-a-real-key"})


if __name__ == "__main__":
    unittest.main()
