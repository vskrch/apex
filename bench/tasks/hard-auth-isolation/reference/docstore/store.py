import copy

from docstore import NotFoundError


class DocStore:
    def __init__(self):
        self._docs = {}

    def put(self, tenant, doc_id, data):
        entry = copy.deepcopy(dict(data))
        entry["tenant"] = tenant
        entry["id"] = doc_id
        self._docs[(tenant, doc_id)] = entry

    def get(self, tenant, doc_id):
        key = (tenant, doc_id)
        if key not in self._docs:
            raise NotFoundError("not found")
        return copy.deepcopy(self._docs[key])

    def delete(self, tenant, doc_id):
        key = (tenant, doc_id)
        if key not in self._docs:
            raise NotFoundError("not found")
        del self._docs[key]

    def list_for_tenant(self, tenant):
        docs = [copy.deepcopy(doc) for (t, _), doc in self._docs.items() if t == tenant]
        docs.sort(key=lambda d: d["id"])
        return docs
