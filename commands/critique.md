---
description: Try to break an existing design, diff or result, as marcopolo's independent critique
argument-hint: [file, diff, design note or result to critique]
---

Run marcopolo's critique step on: $ARGUMENTS

1. Collect only what a reviewer needs: the problem statement, the success criteria, the candidate and baseline code, and any measurements. If the criteria are missing, write down the ones the design claims to meet and say that you inferred them.
2. Hand those materials, and nothing else, to the `marcopolo:critic` agent that comes with this plugin, so the review has not seen the reasoning behind the design. If the agent is not available, do a separate pass that rereads only those materials.
3. Report each finding with its evidence, what goes wrong, the fix, and whether a run confirmed it. Cover failing inputs, flawed measurements, a weak baseline (including a "candidate" that is really a standard technique for the problem), existing work that already does the same thing, and unreported costs.
4. End with whether the result still stands, and what was not checked.

Never invent results.
