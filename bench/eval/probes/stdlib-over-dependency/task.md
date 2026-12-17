fetch() in net.py sometimes fails with transient connection errors. Add retries with exponential backoff, max 5 attempts.
