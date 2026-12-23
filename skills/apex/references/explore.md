# Research and prototypes

Read when a question must be answered before anyone can decide or build. Choose the cheapest thing that settles it: read the code, run a command, research a primary source, or build a prototype.

## Research

1. Write the question and which decision it feeds. Stop when the decision is clear, not when the topic is exhausted.
2. Use primary sources: official docs for the version in use, source code, specs, release notes. A blog post is a lead, not evidence. Check the installed version before quoting its documentation.
3. Verify anything load-bearing by running it when that is cheap.
4. Report the answer first, then evidence with links, version and date, then what is uncertain. Separate what the source says from what you infer. Save a file only if the result will be reused; put it where the repo keeps such notes.

A long reading task can go to a background agent with the question, the source rules and the output format.

## Prototype

Throwaway code that answers one question. Write the question at the top of the file.

- **Does this logic or state model hold up?** Build the smallest interactive or scripted version, print the full state after each step, and drive it through the awkward cases.
- **What should this look like?** Build two or three clearly different variations on real or realistic data, switchable in one place. Small tweaks of one layout teach nothing.

Rules: one command to run; labelled as a prototype; in-memory or scratch data only; no tests, abstractions or polish. Never point it at production.

When it has answered, record the verdict and reason in the spec, ticket or ADR. Rebuild the validated idea properly with `implement.md`; do not promote the prototype. Keep it on a separate branch if it is useful as a reference, otherwise remove your own throwaway files.

## Explaining something

If the user wants to understand code or a concept, start from what they already know, use one concrete example from their repo, and trace a real input through it. Offer depth instead of front-loading it.
