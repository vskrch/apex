from migrate.ledger import apply_entry


def run_migrations(state, migrations):
    applied_now = []
    skipped = []
    applied = state.setdefault("applied", [])
    for mig in migrations:
        if mig["id"] in applied:
            skipped.append(mig["id"])
            continue
        for entry in mig["entries"]:
            apply_entry(state, entry)
        applied.append(mig["id"])
        applied_now.append(mig["id"])
    return {"applied": applied_now, "skipped": skipped, "state": state}
