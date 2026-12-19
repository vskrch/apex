from migrate.ledger import apply_entry


def run_migrations(state, migrations):
    applied_now = []
    for mig in migrations:
        for entry in mig["entries"]:
            apply_entry(state, entry)
        state.setdefault("applied", []).append(mig["id"])
        applied_now.append(mig["id"])
    return {"applied": applied_now, "skipped": [], "state": state}
