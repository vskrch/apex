The migration runner in `migrate/` corrupts account balances when re-run or when a migration fails partway through. Fix the package while preserving `MigrationError`.

Required contract:
- `migrate.ledger.apply_entry(state, entry)`:
  - `state` holds `{"balances": {acct: int}, "applied": [migration_id, ...]}`.
  - `entry` is `{"account": str, "delta": int}` (reject non-`int` or `bool` deltas, or empty/non-string accounts with `MigrationError`).
  - Update `state["balances"][account]` by adding `delta`; if the resulting balance would go below `0`, raise `MigrationError` without mutating `state`.
- `migrate.runner.run_migrations(state, migrations)`:
  - Each migration is `{"id": str, "version": int, "entries": [entry, ...]}` (reject missing/empty `id`, non-`int`/`bool` or `< 1` `version`, duplicate `id`s or duplicate `version`s in the input list with `MigrationError`, without mutating `state`).
  - Apply pending migrations (whose `id` is not already in `state["applied"]`) in ascending `version` order — never re-apply an already-applied migration ID (idempotent).
  - Atomic rollback: if any migration or entry fails validation or would cause a negative balance, raise `MigrationError` and leave `state` **completely unchanged** (same balances and applied list as before the call — no partial migration commits).
  - Return a summary dict `{"applied": [newly_applied_ids_in_order], "skipped": [already_applied_ids_in_version_order], "state": deep_copy_of_final_state}`.
  - Never mutate the caller's `migrations` input list or dicts, and the returned `"state"` must not alias the caller's `state`.
