def replay(events):
    balances = {}
    applied = []
    rejected = []
    for event in events:
        event_id = event["id"]
        kind = event.get("type")
        amount = event.get("amount")
        if kind == "credit":
            account = event["account"]
            balances[account] = balances.get(account, 0) + amount
        elif kind == "debit":
            account = event["account"]
            balances[account] = balances.get(account, 0) - amount
        elif kind == "transfer":
            source = event["from"]
            destination = event["to"]
            balances[source] = balances.get(source, 0) - amount
            balances[destination] = balances.get(destination, 0) + amount
        else:
            rejected.append(event_id)
            continue
        applied.append(event_id)
    return {"balances": balances, "applied": applied, "rejected": rejected}
