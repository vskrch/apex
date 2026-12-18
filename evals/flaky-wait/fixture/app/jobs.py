"""Background report job used by the dashboard."""
import os
import random
import threading
import time

DEFAULT_DELAY_MIN = 0.05
DEFAULT_DELAY_MAX = 0.6


def _delays():
    low = float(os.environ.get("JOB_DELAY_MIN", DEFAULT_DELAY_MIN))
    high = float(os.environ.get("JOB_DELAY_MAX", DEFAULT_DELAY_MAX))
    return low, high


def start_report_job(store):
    """Start building the report in the background.

    Sets ``store["status"] = "ready"`` once the report is built. The build
    takes a variable amount of real time, depending on report size and load.
    """
    store["status"] = "building"
    never = os.environ.get("JOB_NEVER") == "1"
    low, high = _delays()

    def work():
        if never:
            return
        time.sleep(random.uniform(low, high))
        store["status"] = "ready"

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread
