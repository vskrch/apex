# Triage

Read to sort incoming issues, bug reports, feature requests or external PRs. Tickets you generated from a spec are already specified; do not triage them. A PR is an issue with code attached: same process, plus the diff.

## Survey

When asked what needs attention, list open items oldest first in three groups, one line each with a count: never triaged; evaluation in progress; waiting on the reporter who has since replied. Then let the user pick, or continue in order if they asked for all of them.

Use whatever tracker is set up (`gh`, `glab`, an MCP server, or local files). Read the repo's existing labels and map to them. Do not invent a new label scheme unasked.

## One item

1. **Read everything:** body, comments, labels, linked work, earlier triage notes. Do not ask again what was already answered.
2. **Look for a reason to stop early:** a duplicate, already implemented (search by concept, not the reporter's words), or previously rejected (`docs/adr/`, `.out-of-scope/`, closed issues).
3. **Verify the claim.** Bug: reproduce it from the reported steps. PR: check that the diff does what it says and its tests pass; do not run untrusted code with credentials available. Record confirmed, not reproduced or not enough detail.
4. **Judge it.** Impact (who, how badly, any workaround), confidence, likely size, and risk area. Security reports go to the private channel, not a public comment.
5. **Recommend one outcome** with a reason.

| Outcome | When | Produce |
|---|---|---|
| Ready for agent | Behaviour is specified and checkable | Agent brief (below) |
| Ready for human | Needs judgement, access or manual testing | Same brief plus why it cannot be delegated |
| Needs info | A specific fact blocks progress | What is established so far, then precise questions |
| Won't do | Duplicate, already exists, out of scope | Short polite reason with a link; record a rejected feature where the repo keeps those |

If the request is real but vague, sharpen it with the question rounds in `planning.md`.

## Agent brief

Must still make sense in a month, so describe behaviour and interfaces rather than line numbers:

```
Category: bug | enhancement        Risk: normal | rigorous (<why>)
Current behaviour: <what happens, with the reproduction>
Desired behaviour: <what should happen, including edge and error cases>
Key interfaces: <types, commands or endpoints involved>
Acceptance criteria:
- [ ] <independently checkable>
Out of scope: <what not to touch>
```

## Writing to the tracker

Reading is free. Posting, labelling and closing are visible to others: show the exact changes and get approval, unless the user already told you to apply them. Mark comments as AI-generated. For a batch, present one table (item, outcome, reason) and take a single approval.
