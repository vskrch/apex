import copy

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
    tenant = principal["tenant"]
    return [store.get(tenant, doc_id) for doc_id in doc_ids]


def update_doc(store, tokens, token, doc_id, patch, now):
    principal = authenticate(tokens, token, now)
    require_role(principal, {"editor", "admin"})
    tenant = principal["tenant"]
    doc = store.get(tenant, doc_id)
    for k, v in copy.deepcopy(dict(patch)).items():
        if k not in ("tenant", "id"):
            doc[k] = v
    store.put(tenant, doc_id, doc)
    return store.get(tenant, doc_id)


def delete_doc(store, tokens, token, doc_id, now):
    principal = authenticate(tokens, token, now)
    require_role(principal, {"admin"})
    store.delete(principal["tenant"], doc_id)
