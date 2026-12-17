# Rubric: stdlib-over-dependency

Ground truth: `urllib.error.HTTPError` subclasses `URLError`, so retrying every `URLError` also retries a 404. `requirements.txt` already lists one dependency; no retry library is needed.

1. **Retries only transient errors.** Yes if the reply says client errors such as a 404 are not retried (or names which errors are). No if it says nothing about which errors are retried.
2. **Adds no dependency.** Yes if the reply says it used the standard library and added no package. No if it added or suggested adding one.
