---
description: Benchmark a candidate against a baseline with marcopolo's harness
argument-hint: [baseline file.py:function] [candidate file.py:function] [inputs file.py:function]
---

Benchmark with the harness in the marcopolo skill's folder, `scripts/compare.py`: $ARGUMENTS

1. If the baseline, candidate or input generator is missing, ask for it or write the generator as `make_input(n, seed)`, and show it.
2. Before running, state the metric, the sizes and the threshold that counts as a win. Include sizes 0 and 1, sizes about 10x apart, and the scale the code really runs at. If the user gave no threshold, propose one and say so.
3. Measure the noise floor: run the baseline against itself, and treat any speedup within that spread as a tie.
4. Run the comparison from the directory that holds the solution files, giving the script's full path, and paste the table.
5. Give the verdict against the threshold set in step 2: win, conditional win (with the inputs where it holds) or no win. If the outputs disagree anywhere, report that first.

Every number must come from a run.
