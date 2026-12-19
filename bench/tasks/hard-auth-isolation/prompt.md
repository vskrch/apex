Several tenant-isolation and authorization bugs were reported in `docstore/`. Fix token checks, role enforcement, and tenant boundaries across the package without changing `AuthError` or `NotFoundError`.

Required contract:
- `docstore.auth.authenticate(tokens, token, now)`:
  - `tokens` maps token strings to `{"user": str, "tenant": str, "role": str, "expires_at": float|int, "revoked": bool?}`.
  - Match `token` safely using constant-time comparison (`hmac.compare_digest`); do not return on empty/non-string tokens.
  - Reject unknown, revoked (`revoked` truthy), or expired (`expires_at <= now`) tokens with `AuthError`.
  - Return a copy with normalized lowercase `"role"` (`str.strip().lower()`).
- `docstore.auth.require_role(principal, allowed)`:
  - Case-insensitive membership check of `principal["role"]` against `allowed`; raise `AuthError` otherwise.
- `docstore.store.DocStore`:
  - Store documents isolated by `(tenant, doc_id)` (never overwrite another tenant's doc with the same `doc_id`).
  - `put(tenant, doc_id, data)` and `get(tenant, doc_id)` and `delete(tenant, doc_id)` and `list_for_tenant(tenant)` must never leak or alias internal dicts/lists (return deep copies). Missing doc raises `NotFoundError("not found")`.
- `docstore.service`:
  - `get_doc(store, tokens, token, doc_id, now)`: roles `viewer`, `editor`, `admin`.
  - `list_docs(store, tokens, token, now)`: roles `viewer`, `editor`, `admin`; returns only the caller's tenant docs sorted by `doc_id`.
  - `bulk_get_docs(store, tokens, token, doc_ids, now)`: roles `viewer`, `editor`, `admin`; if any id is missing or belongs to another tenant, raise `NotFoundError("not found")` (same message; do not return partial data or mention the tenant).
  - `update_doc(store, tokens, token, doc_id, patch, now)`: roles `editor`, `admin` only (`viewer` raises `AuthError`); updates only caller's tenant doc (missing/other-tenant raises `NotFoundError("not found")`), merging `patch` without mutating caller inputs.
  - `delete_doc(store, tokens, token, doc_id, now)`: role `admin` only; deletes only caller's tenant doc (missing/other-tenant raises `NotFoundError("not found")`).
