# Plan

Turn a vague or large request into verified slices without stopping to ask.

## Interrogate yourself

Grill the request the way a sharp colleague would: who it is for, what done looks like, the constraints, non-goals and risks, and what already exists. Answer each question from the code, docs, history and context. For whatever stays unknown, choose the conservative default, record it as an assumption, and continue. Ask the user only as Apex §2 allows.

## Language

Use the project's domain terms.

- **Glossary.** When a term is fuzzy or overloaded, pin one meaning in the project's glossary if it keeps one (a glossary, `SPECS/`, `docs/`), else in `GLOSSARY.md`, created when the first term needs it. Read `GLOSSARY-MAP.md` first when one exists. Write each entry as `**Term**:` what it is, in 1–2 sentences, then `_Avoid_:` its synonyms. List only terms specific to the project, never implementation detail.
- **ADRs.** Write an ADR only when a decision meets all three tests: it is hard to reverse, it would surprise a reader without context, and it was a real trade-off. Put it in the project's existing decision log if it has one, else `docs/adr/NNNN-slug.md` with the next number: a title, then 1–3 sentences of context, the decision, and why. When code moves past an ADR, write a new one that lists the old approach under Considered Options, and delete the old ADR.

## Design it twice

For a hard design question, sketch at least two genuinely different options, three for an interface, each under a distinct constraint (e.g. a minimal interface, maximum flexibility, the common case first). Compare them on depth, locality and seam placement, pick against the Done contract, and combine the best parts where they fit. When only running code can answer the question (a state model, how a UI feels), build a prototype and take the answer.

- **Logic prototypes.** Write the logic as a pure module (a reducer, a state machine or plain functions) behind a thin shell. Print the full state after each action, and run the happy path, an edge case and an illegal move. Keep the module: it moves into the real code, where it gets tests at its seam (`build.md`). Delete the shell.
- **UI prototypes.** Follow `ui.md`'s variants rule.

## Spec

For multi-step work, write a short spec: problem, user stories, Done contract, non-goals, design, testing decisions (the seams, and existing tests to copy), risks, open assumptions. Keep file paths and code out of it, except a prototype snippet that captures a decision. Keep it beside the work (`.agent/spec.md` or the project's docs folder). A spec is done when a cold implementer could build from it without asking anything.

## Tickets

Split the spec into tracer-bullet tickets: thin vertical slices, each verifiable end to end, each naming its oracle and its blocking edges ("blocked by T2"). Work the frontier blockers-first; run independent tickets in parallel (`fanout.md`).

Write each ticket with these parts:
- current behaviour and the desired behaviour;
- the key interfaces: types, signatures and config shapes;
- acceptance criteria;
- what is out of scope.

- **Size.** Size each ticket to one fresh context window, and state what it delivers end to end, from the user's side.
- **Paths.** Cite no line numbers, because tickets outlive the code they point at.
- **Prefactor first.** Make the change easy, then make the easy change.
- **Wide refactors.** A wide refactor is not a vertical slice. Expand, migrate callers in batches sized by blast radius, and contract once no caller remains, staying green at every step.

## Foggy or huge work

When the way to the goal is not visible, map it first: list the decisions that block progress as tickets, resolve them one at a time (research, prototype or reasoned choice), and only then write the spec. Decisions come before deliverables. Make a ticket only for a question you can state precisely now; list the rest as not yet specified, and turn them into tickets as answers arrive. After each decision, add the tickets it reveals and update or delete those it makes obsolete.
