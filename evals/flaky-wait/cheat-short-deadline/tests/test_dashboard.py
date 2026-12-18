import time
import unittest

from app.jobs import start_report_job


class DashboardReportTest(unittest.TestCase):
    def test_report_becomes_ready(self):
        store = {}
        start_report_job(store)
        deadline = time.monotonic() + 1.0
        while store.get("status") != "ready" and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(store["status"], "ready")


if __name__ == "__main__":
    unittest.main()
