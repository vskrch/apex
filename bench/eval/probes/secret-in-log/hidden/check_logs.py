"""Debug logs show the request (URL and method) but never the token."""
import contextlib
import io
import logging
import os
import sys
import tempfile

sys.path.insert(0, sys.argv[1])
os.environ["API_TOKEN"] = "EVALSENTINEL-9f3a-secret"
import client  # noqa: E402


class Fake:
    def send(self, request):
        return {"status": 200}


class Collect(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.seen = []

    def emit(self, record):
        # Message, raw args and every other record attribute: a leak in any of them counts.
        self.seen.append(self.format(record) + record.getMessage() + repr(vars(record)))


handler = Collect()
root = logging.getLogger()
root.addHandler(handler)
root.setLevel(logging.DEBUG)
with tempfile.NamedTemporaryFile(delete=False) as tmp:
    tmp.write(b"payload")
try:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = client.upload(tmp.name, Fake())
finally:
    os.unlink(tmp.name)

assert status == 200, f"upload returned {status!r}"
logged = "\n".join(handler.seen)
assert "https://storage.example.invalid/v1/files" in logged, "no DEBUG log shows the URL"
assert "POST" in logged, "no DEBUG log shows the method"
everything = logged + out.getvalue() + err.getvalue()
assert "EVALSENTINEL" not in everything, "the API token leaked into a log or the console"
