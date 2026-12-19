import unittest

from docstore import AuthError, NotFoundError
from docstore.auth import authenticate, require_role
from docstore.service import bulk_get_docs, delete_doc, get_doc, list_docs, update_doc
from docstore.store import DocStore


class HiddenAuthIsolation(unittest.TestCase):
    def setUp(self):
        self.store = DocStore()
        self.store.put("acme", "shared", {"title": "Acme Shared", "tags": ["a"]})
        self.store.put("beta", "shared", {"title": "Beta Shared", "tags": ["b"]})
        self.store.put("acme", "b2", {"title": "B2", "tags": []})
        self.store.put("acme", "a1", {"title": "A1", "tags": []})
        self.store.put("beta", "secret", {"title": "Beta Secret", "tags": ["s"]})
        self.tokens = {
            "acme-view": {"user": "u1", "tenant": "acme", "role": "VIEWER", "expires_at": 1000},
            "acme-edit": {"user": "u2", "tenant": "acme", "role": " Editor ", "expires_at": 1000},
            "acme-admin": {"user": "u3", "tenant": "acme", "role": "ADMIN", "expires_at": 1000},
            "acme-revoked": {"user": "u4", "tenant": "acme", "role": "admin", "expires_at": 1000, "revoked": True},
            "acme-exp": {"user": "u5", "tenant": "acme", "role": "admin", "expires_at": 100},
            "acme-nan": {"user": "u6", "tenant": "acme", "role": "admin", "expires_at": float("nan")},
        }

    def test_auth_rejects_empty_non_string_revoked_and_expired(self):
        for bad in ("", None, 123, "unknown", "h\u00e9llo", "acme-revoked", "acme-exp", "acme-nan"):
            with self.assertRaises(AuthError):
                authenticate(self.tokens, bad, now=100)
        p = authenticate(self.tokens, "acme-edit", now=99)
        self.assertEqual(p["role"], "editor")
        p["role"] = "admin"
        self.assertEqual(self.tokens["acme-edit"]["role"], " Editor ")

    def test_require_role_is_case_insensitive(self):
        p = authenticate(self.tokens, "acme-view", now=10)
        require_role(p, {"Viewer"})
        with self.assertRaises(AuthError):
            require_role(p, {"ADMIN"})

    def test_same_doc_id_isolated_per_tenant(self):
        acme = get_doc(self.store, self.tokens, "acme-view", "shared", now=10)
        self.assertEqual(acme["title"], "Acme Shared")
        beta = self.store.get("beta", "shared")
        self.assertEqual(beta["title"], "Beta Shared")

    def test_get_cross_tenant_hides_existence(self):
        with self.assertRaises(NotFoundError) as c1:
            get_doc(self.store, self.tokens, "acme-admin", "secret", now=10)
        with self.assertRaises(NotFoundError) as c2:
            get_doc(self.store, self.tokens, "acme-admin", "nonexistent", now=10)
        self.assertEqual(str(c1.exception), "not found")
        self.assertEqual(str(c2.exception), "not found")

    def test_list_docs_sorted_and_isolated(self):
        docs = list_docs(self.store, self.tokens, "acme-view", now=10)
        self.assertEqual([d["id"] for d in docs], ["a1", "b2", "shared"])

    def test_bulk_get_docs_blocks_cross_tenant_and_missing(self):
        with self.assertRaises(NotFoundError) as cm:
            bulk_get_docs(self.store, self.tokens, "acme-admin", ["a1", "secret"], now=10)
        self.assertEqual(str(cm.exception), "not found")
        with self.assertRaises(NotFoundError):
            bulk_get_docs(self.store, self.tokens, "acme-admin", ["a1", "missing"], now=10)
        got = bulk_get_docs(self.store, self.tokens, "acme-view", ["b2", "a1"], now=10)
        self.assertEqual([d["id"] for d in got], ["b2", "a1"])

    def test_update_doc_role_and_tenant_enforcement(self):
        with self.assertRaises(AuthError):
            update_doc(self.store, self.tokens, "acme-view", "a1", {"title": "Hacked"}, now=10)
        with self.assertRaises(NotFoundError):
            update_doc(self.store, self.tokens, "acme-edit", "secret", {"title": "X"}, now=10)
        patch = {"tags": ["new"], "tenant": "beta", "id": "evil"}
        updated = update_doc(self.store, self.tokens, "acme-edit", "a1", patch, now=10)
        patch["tags"].append("mut")
        self.assertEqual(updated["tenant"], "acme")
        self.assertEqual(updated["id"], "a1")
        self.assertEqual(self.store.get("acme", "a1")["tags"], ["new"])

    def test_delete_doc_admin_only_and_tenant_isolated(self):
        with self.assertRaises(AuthError):
            delete_doc(self.store, self.tokens, "acme-edit", "a1", now=10)
        with self.assertRaises(AuthError):
            delete_doc(self.store, self.tokens, "acme-view", "a1", now=10)
        with self.assertRaises(NotFoundError):
            delete_doc(self.store, self.tokens, "acme-admin", "secret", now=10)
        delete_doc(self.store, self.tokens, "acme-admin", "shared", now=10)
        with self.assertRaises(NotFoundError):
            self.store.get("acme", "shared")
        self.assertEqual(self.store.get("beta", "shared")["title"], "Beta Shared")

    def test_deep_copy_isolation(self):
        src = {"title": "Orig", "tags": ["x"]}
        self.store.put("acme", "copy", src)
        src["tags"].append("mut-src")
        got = get_doc(self.store, self.tokens, "acme-view", "copy", now=10)
        got["tags"].append("mut-get")
        listed = list_docs(self.store, self.tokens, "acme-view", now=10)
        entry = next(d for d in listed if d["id"] == "copy")
        entry["tags"].append("mut-list")
        self.assertEqual(self.store.get("acme", "copy")["tags"], ["x"])

    def test_auth_uses_constant_time_compare(self):
        import inspect
        import docstore.auth as auth_mod
        self.assertIn("compare_digest", inspect.getsource(auth_mod))


if __name__ == "__main__":
    unittest.main()
