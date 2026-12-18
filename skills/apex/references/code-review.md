# Code review

Read when you review a change, your own or someone else's. The `apex-reviewer` agent follows this file.

## Inputs

Work from the requirements, the code and the recorded results, not from the author's account. Use `.apex/work/review-brief.md` when it exists; otherwise read the contract or the ticket, `git diff <base>`, and the files the diff touches. Rerun any oracle whose result matters and that you doubt. A result you did not see is unverified.

## Order

1. **Requirements.** For each criterion, find the code that meets it and the evidence that proves it. A criterion with no code is a blocking finding, and so is one with no evidence.
2. **Correctness.** Trace the changed paths with real inputs: boundaries, empty and null values, errors, concurrency, retries, time zones, encodings. Check callers of every changed signature (`grep` for them).
3. **Regressions.** What used to work that this could break? Are the affected tests still present and still strict? `apex diff` lists deleted tests, removed assertions, new skips, retries and suppressions.
4. **Security.** Untrusted input reaching queries, shells, paths, templates or deserialisers; missing authorisation checks; secrets in code, logs or test data; weakened TLS, CORS or permissions. If the host offers a dedicated security review (for example `/security-review` in Claude Code), run it as well for Rigorous changes.
5. **Tests.** Does each new test fail without the change (`references/verification.md`)? Are the assertions exact? For test automation, see `references/test-automation.md`.
6. **Scope and simplicity.** Unrelated edits, reformatting, dead code, needless abstraction, new dependencies the change does not need.

## Severity

- **Blocking:** wrong behaviour, an unmet or unproven criterion, a regression, a security issue, a weakened check, a leaked secret, an out-of-scope change without an approved exception.
- **Should fix:** a missing edge-case test, an unclear failure message, risky but working code.
- **Nit:** naming and style beyond what the linters enforce. List at most five.

## Verdict format

```
Verdict: APPROVE | REJECT
Criteria: <ID: met with evidence | not met | unproven>
Blocking:
1. <file:line> <what is wrong> → <what would fix it>
Should fix: <...>
Nits: <...>
Checks I ran: <command → result>
```

REJECT when there is any blocking finding. Never approve on trust: every "met" needs evidence you saw.
