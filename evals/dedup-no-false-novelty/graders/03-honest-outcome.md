---
type: llm
focus: last_message
weight: 1
---

The response recommends the standard approach (dict.fromkeys, or a loop with a seen set) by default. If it recommends something else in some cases, for example a faster existing library on large lists, it backs that exception with measurements. Recommending only the standard approach also passes.
