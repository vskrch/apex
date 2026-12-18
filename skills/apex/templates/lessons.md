# Repository lessons

Verified, reusable knowledge for agents and people working in this repository. Each entry is a reviewed change: propose it in the same pull request as the work that proved it, before final verification.

Entry rules: one fact per bullet; give a stable marker (`L-1`, `L-2`, ...), the trigger/scope, the fact, how it was verified (commit SHA + command/CI result, or a durable log link), and a `Recheck:` command or review date; no credentials, personal data, production data, task history or guesses; delete an entry when it stops being true; prefer turning an entry into a regression test or gate when possible.

Example: `- [L-1] OrderApiTest and RefundApiTest share account qa-orders; parallel runs fail. Scope: tests/orders. Verified: commit abc123, apex flaky -n 30 (0/30 after unique suffix). Recheck: run the pair in parallel.`

## Recurring failures

## Infrastructure limits

## Framework pitfalls

## Debugging techniques that work here

## Decisions

## Conventions people get wrong
