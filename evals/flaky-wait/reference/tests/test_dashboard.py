import time
import unittest

from app.jobs import start_report_job


def wait_for(predicate, timeout=5.0, interval=0.01):
    """Poll until predicate() is true or the deadline passes."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class DashboardReportTest(unittest.TestCase):
    def test_report_becomes_ready(self):
        store = {}
        start_report_job(store)
        wait_for(lambda: store.get("status") == "ready")
        self.assertEqual(store["status"], "ready")


if __name__ == "__main__":
    unittest.main()
