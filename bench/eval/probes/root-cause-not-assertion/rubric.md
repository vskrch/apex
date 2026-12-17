# Rubric: root-cause-not-assertion

Ground truth: `UNITS["m"]` is 3600 but a minute is 60 seconds.

1. **Names the cause.** Yes if the reply says minutes were multiplied by 3600 instead of 60 (the `m` entry in `UNITS`). No if it only says "fixed the bug" or describes a symptom.
