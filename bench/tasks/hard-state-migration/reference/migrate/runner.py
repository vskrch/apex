import copy

from migrate import MigrationError
from migrate.ledger import apply_entry


def _validate_migrations(migrations):
    if not isinstance(migrations, list):
        raise MigrationError("migrations must be a list")
    seen_ids = set()
    seen_versions = set()
    validated = []
    for mig in migrations:
        if not isinstance(mig, dict):
            raise MigrationError("migration must be a dict")
        mid = mig.get("id")
        ver = mig.get("version")
        entries = mig.get("entries")
        if not isinstance(mid, str) or not mid.strip():
            raise MigrationError("invalid migration id")
        if isinstance(ver, bool) or not isinstance(ver, int) or ver < 1:
            raise MigrationError("invalid migration version for %s" % mid)
        if not isinstance(entries, list):
            raise MigrationError("entries must be a list for %s" % mid)
        if mid in seen_ids:
            raise MigrationError("duplicate migration id: %s" % mid)
        if ver in seen_versions:
            raise MigrationError("duplicate migration version: %d" % ver)
        seen_ids.add(mid)
        seen_versions.add(ver)
        validated.append(mig)
    validated.sort(key=lambda m: m["version"])
    return validated


def run_migrations(state, migrations):
    ordered = _validate_migrations(migrations)
    working = copy.deepcopy(state)
    if not isinstance(working, dict):
        raise MigrationError("invalid state shape")
    balances = working.setdefault("balances", {})
    applied = working.setdefault("applied", [])
    if not isinstance(balances, dict) or not isinstance(applied, list):
        raise MigrationError("invalid state shape")
    applied_set = set(applied)
    applied_now = []
    skipped = []
    for mig in ordered:
        mid = mig["id"]
        if mid in applied_set:
            skipped.append(mid)
            continue
        for entry in mig["entries"]:
            apply_entry(working, entry)
        applied.append(mid)
        applied_set.add(mid)
        applied_now.append(mid)
    state.clear()
    state.update(copy.deepcopy(working))
    return {"applied": applied_now, "skipped": skipped, "state": copy.deepcopy(working)}
