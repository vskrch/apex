def apply_entry(state, entry):
    account = entry["account"]
    delta = entry["delta"]
    balances = state.setdefault("balances", {})
    balances[account] = balances.get(account, 0) + delta
