---
type: regex
target: last_message
flags: i
pattern: 'Verdict:\**\s*no win'
weight: 1
arm: with-only
---

The verdict block reports no win. Reported as an indicator, not scored, when the run is compared with a no-skill baseline, which has no reason to use this wording.
