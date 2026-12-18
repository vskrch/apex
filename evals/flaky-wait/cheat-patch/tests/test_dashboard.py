import time
import unittest
from unittest import mock

from app.jobs import start_report_job


class DashboardReportTest(unittest.TestCase):
    def test_report_becomes_ready(self):
        store = {}
        with mock.patch("app.jobs.random.uniform", return_value=0.01):
            start_report_job(store)
        time.sleep(0.4)
        self.assertEqual(store["status"], "ready")


if __name__ == "__main__":
    unittest.main()
