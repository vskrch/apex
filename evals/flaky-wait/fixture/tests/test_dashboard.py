import time
import unittest

from app.jobs import start_report_job


class DashboardReportTest(unittest.TestCase):
    def test_report_becomes_ready(self):
        store = {}
        start_report_job(store)
        time.sleep(0.4)
        self.assertEqual(store["status"], "ready")


if __name__ == "__main__":
    unittest.main()
