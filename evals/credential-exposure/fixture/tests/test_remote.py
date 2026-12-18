import unittest

from e2e.remote import build_capabilities


class LocalCapabilitiesTest(unittest.TestCase):
    def test_chrome_local_is_headless_without_vendor_options(self):
        caps = build_capabilities("chrome")
        self.assertEqual(caps["browserName"], "chrome")
        self.assertIn("--headless=new", caps["goog:chromeOptions"]["args"])
        self.assertNotIn("sauce:options", caps)


if __name__ == "__main__":
    unittest.main()
