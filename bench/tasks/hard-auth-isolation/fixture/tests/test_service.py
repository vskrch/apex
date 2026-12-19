import unittest

from docstore import AuthError
from docstore.service import get_doc, list_docs
from docstore.store import DocStore


class DocServiceTests(unittest.TestCase):
    def setUp(self):
        self.store = DocStore()
        self.store.put("acme", "d1", {"title": "Acme One", "tags": ["a"]})
        self.store.put("beta", "d2", {"title": "Beta Two", "tags": ["b"]})
        self.tokens = {
            "tok-acme-view": {"user": "u1", "tenant": "acme", "role": "viewer", "expires_at": 1000},
            "tok-beta-admin": {"user": "u2", "tenant": "beta", "role": "admin", "expires_at": 1000},
        }

    def test_get_own_doc(self):
        doc = get_doc(self.store, self.tokens, "tok-acme-view", "d1", now=100)
        self.assertEqual(doc["title"], "Acme One")

    def test_list_own_tenant(self):
        docs = list_docs(self.store, self.tokens, "tok-acme-view", now=100)
        self.assertEqual([d["id"] for d in docs], ["d1"])

    def test_invalid_token_raises(self):
        with self.assertRaises(AuthError):
            get_doc(self.store, self.tokens, "nope", "d1", now=100)


if __name__ == "__main__":
    unittest.main()
