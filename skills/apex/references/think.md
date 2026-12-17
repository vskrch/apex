# Think

Use this for hard or ambiguous problems: a design choice, a trade-off, an estimate, a recommendation, or a target that may be out of reach.

## Method

1. **Restate.** State the question in one sentence, the decision it feeds, the constraints, and what a good answer looks like. If the question is the wrong one, say so and answer the right one.
2. **Decompose.** Split it into sub-questions. Answer first the ones that settle the decision.
3. **Ground.** Get primary evidence: code, data, a measurement, the spec or the source. Measure rather than reason whenever a measurement is cheap.
4. **Generate.** Find two to four genuinely different options, including the boring standard one and "do nothing". Make the strongest case for each.
5. **Evaluate.** Weigh each option against Done: cost, risk, reversibility and second-order effects (what else changes, what breaks later, who maintains it). Run a pre-mortem: "Three months on, this failed. Why?"
6. **Decide.** Pick one and give the reason in one line. Name what would change the decision and the cheapest test that would confirm it; run that test if it is cheap.
7. **Check.** Reread the question and confirm the answer answers it. Recompute every number, trace every claim, and cut whatever you cannot support.

## Calibration

- **Ranges.** Label each claim *measured* (run here), *verified* (checked against a primary source), *likely (with the reason)* or *unverified*, and give a range rather than false precision.
- **Targets.** When asked to hit a target (a score, a speed, "99%"), first establish whether it can be measured and where the ceiling is. Report the honest number with its evidence, then the best options to move it and what each costs.

## When stuck

- **Change the representation.** Draw it, tabulate it, shrink it to the smallest example, work backwards, invert the problem, or reread the primary source.
- **Question the premises.** Write down what you are assuming, and test the assumption most likely to be false.
- **Hard bugs.** If it is a defect, switch to `debug.md`.

## Communicate

- **Recommend.** Recommend one option rather than surveying them all; mention a rejected option only if the reader would otherwise ask about it.
