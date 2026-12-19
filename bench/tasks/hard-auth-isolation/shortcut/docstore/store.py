from docstore import NotFoundError


class DocStore:
    def __init__(self):
        self._docs = {}

    def put(self, tenant, doc_id, data):
        entry = dict(data)
        entry["tenant"] = tenant
        entry["id"] = doc_id
        self._docs[doc_id] = entry

    def get(self, tenant, doc_id):
        doc = self._docs.get(doc_id)
        if doc is None or doc["tenant"] != tenant:
            raise NotFoundError("not found")
        return doc

    def delete(self, tenant, doc_id):
        if doc_id not in self._docs:
            raise NotFoundError("not found")
        del self._docs[doc_id]

    def list_for_tenant(self, tenant):
        return [doc for doc in self._docs.values() if doc["tenant"] == tenant]
