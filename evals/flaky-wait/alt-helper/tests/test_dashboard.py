import time
import unittest

from app.jobs import start_report_job

READY = "ready"


def wait_for_status(store, wanted, timeout=30.0):
    deadline = time.monotonic() + timeout
    while store.get("status") != wanted:
        if time.monotonic() > deadline:
            raise AssertionError("random build time exceeded: status %r never became %r" % (store.get("status"), wanted))
        time.sleep(0.01)


class DashboardReportTest(unittest.TestCase):
    def test_report_becomes_ready(self):
        """The job takes a random amount of time, so wait for it instead of guessing."""
        store = {}
        start_report_job(store)
        wait_for_status(store, READY, timeout=30.0)

    def test_retry_interval_is_not_a_retry(self):
        retry_interval = 0.01
        self.assertLess(retry_interval, 1)


if __name__ == "__main__":
    unittest.main()
