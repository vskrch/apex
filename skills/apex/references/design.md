# Design, architecture and vocabulary

Read to shape a module's interface, look for structural improvements, settle terminology or record a decision.

## Vocabulary

- **Module:** anything with an interface and an implementation: function, class, package.
- **Interface:** everything a caller must know, including ordering, errors, configuration and performance, not just the signature.
- **Deep module:** much behaviour behind a small interface. A **shallow** one costs nearly as much to learn as it saves.
- **Seam:** where an interface lives, so behaviour can be replaced or observed there without editing in place.

## Shaping an interface

- **Deletion test.** Imagine the module gone. If complexity vanishes, it was a pass-through; if it reappears in every caller, it earned its place.
- One implementation behind a seam is a guess; two are a reason. Add an abstraction when something really varies.
- Tests and callers should use the same interface. Needing to test past it means the shape is wrong.
- Accept dependencies instead of creating them, return results instead of hiding side effects, and make invalid states hard to express.
- For an interface that is expensive to change, sketch two or three genuinely different ones, write the calling code for each, and compare what callers must know. Recommend one.

## Architecture survey

1. Start where change is frequent: `git log --since='6 months ago' --name-only --format= | sort | uniq -c | sort -rn | head -20`, or the area the user named. Tidying code nobody touches does not pay.
2. Note friction as you follow real flows: one concept spread over many files, shallow wrappers, callers that must know internals, bugs living between units, code that cannot be tested through its interface.
3. Give at most five candidates, best first: files, problem, proposed shape, benefit to callers and tests, cost and risk, and strength (strong / worth exploring / speculative). Use a small before/after sketch where it helps.
4. Do not start refactoring. Let the user pick, settle the design with `planning.md`, then use `implement.md`.

Respect existing ADRs. Reopen one only when the current friction outweighs its reason, and say so.

## Shared vocabulary

When a term is fuzzy or overloaded ("account" meaning three things), propose one precise name, test it on an edge case, and check that the code agrees. Record settled terms in the repo's glossary, or create `GLOSSARY.md` when the first real term needs it: the term, a one- or two-sentence meaning, and words to avoid. No implementation details.

## Decision records

Write an ADR only when the choice is hard to reverse, would surprise a later reader, and had a real alternative. Use the repo's format, or `docs/adr/NNNN-title.md` with context, decision and consequences in a few sentences. Offer one when the user rejects a proposal for a lasting reason, so it is not proposed again.
