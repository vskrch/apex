# Plan

Turn a vague or large request into verified slices without stopping to ask.

## Interrogate yourself

Grill the request the way a sharp colleague would: who it is for, what done looks like, the constraints, non-goals and risks, and what already exists. Answer each question from the code, docs, history and context. For whatever stays unknown, choose the conservative default, record it as an assumption, and continue. Ask the user only as Apex §2 allows.

## Language

Use the project's domain terms. When a term is fuzzy or overloaded, pin one meaning and record it in `GLOSSARY.md` when the project keeps one. Record hard-to-reverse decisions as a short ADR (context, decision, consequences) when the project keeps ADRs.

## Design it twice

For a hard design question, sketch two genuinely different options (interface, data flow, trade-offs) and pick against the Done contract. When only running code can answer the question (a state model, how a UI feels), build a throwaway prototype, take the answer, and keep only the answer.

## Spec

For multi-step work, write a short spec: problem, Done contract, non-goals, design, risks, open assumptions. Keep it beside the work (`.agent/spec.md` or the project's docs folder).

## Tickets

Split the spec into tracer-bullet tickets: thin vertical slices, each verifiable end to end, each naming its oracle and its blocking edges ("blocked by T2"). Work the frontier blockers-first; run independent tickets in parallel (`fanout.md`).

## Foggy or huge work

When the way to the goal is not visible, map it first: list the decisions that block progress as tickets, resolve them one at a time (research, prototype or reasoned choice), and only then write the spec. Decisions come before deliverables.
