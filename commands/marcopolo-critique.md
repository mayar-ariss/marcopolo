---
description: Try to break an existing design or result, as marcopolo's independent critique step
argument-hint: [file, diff, design note or result to critique]
---

Run the critique step of the marcopolo skill (step 10 in its SKILL.md) on: $ARGUMENTS

Work only from the problem statement, the success criteria, the candidate and baseline code, and any measurements. If the criteria are missing, write down the ones the design claims to meet and say that you inferred them. Use a separate agent if one is available, so the review has not seen the reasoning behind the design; otherwise do a separate pass that rereads only those materials.

Look for:

- inputs that make it fail or disagree with the baseline, including empty input, one element, duplicates and worst-case distributions;
- flawed measurements: sizes too small, differences within the noise floor, warm-up or caching effects, the wrong metric;
- a baseline that was weakened or misconfigured;
- existing work that already does the same thing.

For each finding, give the evidence, what goes wrong and the fix. Run code to confirm a finding where you can, and say which findings were confirmed by a run and which were not. Never invent results. End with what you did not check.
