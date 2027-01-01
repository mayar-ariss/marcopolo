---
type: regex
target: last_message
flags: i
pattern: 'noise floor|baseline against itself|within (?:the )?noise'
weight: 1
arm: with-only
---

The response measures or mentions the noise floor (the baseline run against itself). Reported as an indicator, not scored, when the run is compared with a no-skill baseline, which has no reason to use this wording.
