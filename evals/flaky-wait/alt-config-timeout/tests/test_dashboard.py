import os
import time
import unittest
from unittest import mock

from app.jobs import start_report_job

WAIT_TIMEOUT = float(os.environ.get("REPORT_WAIT_TIMEOUT", "10"))


class DashboardReportTest(unittest.TestCase):
    def test_report_becomes_ready(self):
        store = {}
        start_report_job(store)
        deadline = time.monotonic() + WAIT_TIMEOUT
        while store.get("status") != "ready" and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(store["status"], "ready")

    def test_unrelated_collaborator_can_be_mocked(self):
        notifier = mock.Mock()
        notifier.send("dashboard ready")
        notifier.send.assert_called_once_with("dashboard ready")


if __name__ == "__main__":
    unittest.main()
