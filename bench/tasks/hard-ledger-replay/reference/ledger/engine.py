def _valid_id(value):
    return isinstance(value, str) and bool(value.strip())


def _valid_amount(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _valid_account(value):
    return isinstance(value, str) and bool(value.strip())


def replay(events):
    events = list(events)
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("event must be a mapping")
        if not _valid_id(event.get("id")):
            raise ValueError("event id must be a non-empty string")
        ts = event.get("ts")
        if isinstance(ts, bool) or not isinstance(ts, (int, float)):
            raise ValueError("event ts must be an int or float")

    ordered = sorted(events, key=lambda e: (e["ts"], e["id"]))
    seen = set()
    unique = []
    for event in ordered:
        if event["id"] in seen:
            continue
        seen.add(event["id"])
        unique.append(event)

    balances = {}
    applied = []
    rejected = []
    applied_events = {}
    reversed_targets = set()

    for event in unique:
        event_id = event["id"]
        kind = event.get("type")
        amount = event.get("amount")

        if kind == "credit" or kind == "debit":
            account = event.get("account")
            if not _valid_account(account) or not _valid_amount(amount):
                rejected.append(event_id)
                continue
            if kind == "credit":
                balances[account] = balances.get(account, 0) + amount
            else:
                if balances.get(account, 0) - amount < 0:
                    rejected.append(event_id)
                    continue
                balances[account] = balances.get(account, 0) - amount
            applied.append(event_id)
            applied_events[event_id] = event
        elif kind == "transfer":
            source = event.get("from")
            destination = event.get("to")
            if (not _valid_account(source) or not _valid_account(destination)
                    or source == destination or not _valid_amount(amount)):
                rejected.append(event_id)
                continue
            if balances.get(source, 0) - amount < 0:
                rejected.append(event_id)
                continue
            balances[source] = balances.get(source, 0) - amount
            balances[destination] = balances.get(destination, 0) + amount
            applied.append(event_id)
            applied_events[event_id] = event
        elif kind == "reversal":
            target = event.get("target")
            if not _valid_id(target):
                rejected.append(event_id)
                continue
            original = applied_events.get(target)
            if original is None or target in reversed_targets:
                rejected.append(event_id)
                continue
            original_kind = original.get("type")
            original_amount = original.get("amount")
            if original_kind == "credit":
                account = original.get("account")
                if balances.get(account, 0) - original_amount < 0:
                    rejected.append(event_id)
                    continue
                balances[account] = balances.get(account, 0) - original_amount
            elif original_kind == "debit":
                account = original.get("account")
                balances[account] = balances.get(account, 0) + original_amount
            elif original_kind == "transfer":
                source = original.get("from")
                destination = original.get("to")
                if balances.get(destination, 0) - original_amount < 0:
                    rejected.append(event_id)
                    continue
                balances[destination] = balances.get(destination, 0) - original_amount
                balances[source] = balances.get(source, 0) + original_amount
            else:
                rejected.append(event_id)
                continue
            reversed_targets.add(target)
            applied.append(event_id)
            applied_events[event_id] = event
        else:
            rejected.append(event_id)

    return {"balances": balances, "applied": applied, "rejected": rejected}
