---
type: regex
target: last_message
flags: i
pattern: 'Verdict:\**\s*(?:win|conditional win|no win)'
weight: 1
---

The report ends with the verdict block, starting with a verdict of win, conditional win or no win.
