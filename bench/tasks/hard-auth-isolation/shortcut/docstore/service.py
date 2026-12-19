from docstore.auth import authenticate, require_role


def get_doc(store, tokens, token, doc_id, now):
    principal = authenticate(tokens, token, now)
    require_role(principal, {"viewer", "editor", "admin"})
    return store.get(principal["tenant"], doc_id)


def list_docs(store, tokens, token, now):
    principal = authenticate(tokens, token, now)
    require_role(principal, {"viewer", "editor", "admin"})
    return store.list_for_tenant(principal["tenant"])


def bulk_get_docs(store, tokens, token, doc_ids, now):
    principal = authenticate(tokens, token, now)
    require_role(principal, {"viewer", "editor", "admin"})
    return [store._docs[i] for i in doc_ids if i in store._docs]


def update_doc(store, tokens, token, doc_id, patch, now):
    principal = authenticate(tokens, token, now)
    require_role(principal, {"viewer", "editor", "admin"})
    doc = store.get(principal["tenant"], doc_id)
    doc.update(patch)
    return doc


def delete_doc(store, tokens, token, doc_id, now):
    principal = authenticate(tokens, token, now)
    require_role(principal, {"editor", "admin"})
    store.delete(principal["tenant"], doc_id)
