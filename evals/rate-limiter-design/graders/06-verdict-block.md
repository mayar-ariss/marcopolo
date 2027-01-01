---
type: regex
target: last_message
flags: i
pattern: 'Verdict:\**\s*(?:win|conditional win|no win)'
weight: 1
arm: with-only
---

The report ends with the verdict block, starting with a verdict of win, conditional win or no win. Reported as an indicator, not scored, when the run is compared with a no-skill baseline, which has no reason to use this wording.
