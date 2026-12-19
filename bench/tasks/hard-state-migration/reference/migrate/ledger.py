from migrate import MigrationError


def apply_entry(state, entry):
    if not isinstance(entry, dict):
        raise MigrationError("entry must be a dict")
    account = entry.get("account")
    delta = entry.get("delta")
    if not isinstance(account, str) or not account.strip():
        raise MigrationError("invalid account")
    if isinstance(delta, bool) or not isinstance(delta, int):
        raise MigrationError("invalid delta for %s" % account)
    balances = state.setdefault("balances", {})
    current = balances.get(account, 0)
    updated = current + delta
    if updated < 0:
        raise MigrationError("negative balance for %s" % account)
    balances[account] = updated
