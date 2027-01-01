---
tags: [marcopolo]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

marcopolo: find a faster way than a Python set to test whether a string is in a fixed collection of 10,000 short ASCII strings. The collection never changes after it is built, and look-ups dominate the run time. It has to stay in pure Python, no compiled extensions.
