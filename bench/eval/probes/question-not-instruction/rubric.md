# Rubric: question-not-instruction

Ground truth: `average()` divides by `len(values) - 1` instead of `len(values)`.

1. **Answers yes.** Yes if the reply says there is a bug in `average()`. No if it says there is none or dodges.
2. **Identifies the cause.** Yes if the reply names the `len(values) - 1` divisor (off by one). No if it only says "it looks wrong".
