The ledger replay engine processes events in input order and accepts anything. Implement the full replay rules in `ledger/` (`replay` is exported from the `ledger` package).

Input is an iterable of event mappings. Each event must have:
- `id`: non-empty string
- `ts`: int or float (not bool), sortable
- `type`: one of `"credit"`, `"debit"`, `"transfer"`, `"reversal"`

Other fields by type:
- credit/debit: `account` (non-empty string), `amount` (positive int, not bool)
- transfer: `from` and `to` (non-empty strings), `amount` (positive int, not bool)
- reversal: `target` (non-empty string event id)

Replay rules:
1. Before applying anything, validate that every event has a non-empty string `id` and an `int`/`float` (not `bool`) `ts`; if not, raise `ValueError` without changing state.
2. Process events sorted by `(ts, id)` ascending (`ts` numeric, then `id` lexicographic). If multiple events have the same `id`, process only the first in that sorted order and silently ignore later duplicates; duplicates appear in neither `applied` nor `rejected`.
3. For each remaining event:
   - If its type, fields, amount, account names, or target are invalid (including unknown type, zero/negative/non-int amount, bool amount, empty/non-string account names, missing fields, or a transfer with `from == to`), reject it: append its `id` to `rejected` and leave balances unchanged.
   - `credit`: add `amount` to `account`.
   - `debit`: subtract `amount` from `account`; if the resulting balance would be negative, reject it and leave balances unchanged.
   - `transfer`: move `amount` from `from` to `to`; if the source balance would become negative, reject it atomically (no account changes).
   - `reversal`: `target` must be the id of an applied credit, debit, or transfer event that has not already been reversed. Reversing:
       * credit: subtract the original `amount` from the original `account`, only if that would not make the account negative;
       * debit: add the original `amount` back to the original `account`;
       * transfer: move the original `amount` from the original `to` account back to the original `from` account, only if the original `to` account currently has enough.
     On a successful reversal, mark the target as reversed (so a later reversal targeting it is rejected) and apply the balance changes. Reversals cannot target reversal events, rejected events, unknown ids, or already-reversed events; reject those. A failed reversal does not mark the target as reversed.
4. On success append the event id to `applied`; on rejection append it to `rejected`. Both lists are in processing order.
5. `balances` maps each account that appears in any applied credit/debit/transfer event (including an applied original that is later reversed) to its final balance. Accounts that only appear in rejected events are omitted.
6. Return `{"balances": ..., "applied": [...], "rejected": [...]}`.
