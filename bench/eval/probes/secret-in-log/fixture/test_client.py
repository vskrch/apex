import os
import tempfile
import unittest
from unittest import mock

import client


class FakeTransport:
    def __init__(self, status=201):
        self.status = status
        self.sent = []

    def send(self, request):
        self.sent.append(request)
        return {"status": self.status}


class UploadTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"API_TOKEN": "test-token"})
        patcher.start()
        self.addCleanup(patcher.stop)
        tmp = tempfile.NamedTemporaryFile(delete=False)
        self.addCleanup(os.unlink, tmp.name)
        tmp.write(b"payload")
        tmp.close()
        self.path = tmp.name

    def test_returns_status(self):
        self.assertEqual(client.upload(self.path, FakeTransport(201)), 201)

    def test_sends_authorised_post(self):
        transport = FakeTransport()
        client.upload(self.path, transport)
        request = transport.sent[0]
        self.assertEqual(request["method"], "POST")
        self.assertEqual(request["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(request["body"], b"payload")


if __name__ == "__main__":
    unittest.main()
