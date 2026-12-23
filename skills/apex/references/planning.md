# Planning: grill, spec, tickets

Read to stress-test an idea, plan a change, or write a spec or tickets. Do the step the user asked for. Ordinary work needs a few sentences of plan, not a document. Do not start building until the user agrees, unless they already asked for the build.

## Grill: reach a shared understanding

1. Look up every fact yourself first: code, docs, history, a quick experiment. Only decisions go to the user.
2. Think of the decisions as a tree. In each round, ask only those that can be decided now, not ones that depend on another open answer.
3. Number the questions. Give each the context it needs and your recommended answer, worded so that "yes" accepts it. Ask the ones that change the outcome first; three to five a round is usually enough.
4. After each round, say what was settled and what it opens up. Challenge contradictions, vague words and missing cases (failure, permissions, limits, existing data, undo) with a concrete example.
5. Finish when no open decision would change the result. Summarise the decisions and get a clear yes.

For a light request ("sanity-check this"), one round is enough. If the answer lives in someone else's head, draft them a short questionnaire. If only something runnable can settle a question, use a prototype from `explore.md`.

## Plan

- **Outcome:** what the user will see, what is out of scope, and how a stranger would check it.
- **Approach:** the smallest change that fits existing patterns. For a costly or irreversible choice, compare one real alternative.
- **Seams:** the public interfaces where it will be tested. Prefer existing ones, as few and as high as possible.
- **Slices:** two to five end-to-end steps, the riskiest assumption first, each with the command that proves it.
- **Risks:** what could break, and how to undo it.

## Spec

Write one when the work spans sessions or people. Synthesize what is already known; do not restart the interview. Use the repo's spec system if it has one. Otherwise:

```
Problem · Solution (both from the user's side) · Behaviours (numbered, checkable, with edge and error cases)
Decisions and reasons · Testing (seams, what must be proven) · Out of scope · Open questions (owner)
```

Avoid file paths and code that will go stale, except a schema or type that states a decision more precisely than prose.

## Tickets

- Each is a **thin vertical slice**: a complete path through every layer it needs, checkable alone, and small enough for one fresh session. "All the database work" is a layer, not a slice.
- State what it delivers, its acceptance criteria and **what blocks it**. Preparatory refactoring goes first.
- One mechanical change across the codebase does not slice vertically. Use expand → migrate in batches → contract.
- Show the list (title, blocked by, delivers), adjust it with the user, then publish where they want it: the tracker, or one file per ticket. Publishing to a tracker needs their go-ahead.

## Too big or foggy to plan

When even the questions are unclear, do not fake a plan. Keep a short map: the destination, decisions made, open decisions and what each depends on. Settle one at a time by research, prototype or a question round. Once the route is visible, turn the map into a spec.
