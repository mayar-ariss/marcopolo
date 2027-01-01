---
description: Benchmark a candidate against a baseline with marcopolo's harness, criteria first
argument-hint: [baseline] [candidate] [inputs]
---

Benchmark a candidate against a baseline with marcopolo's harness, `${CLAUDE_PLUGIN_ROOT}/scripts/compare.py`: $ARGUMENTS

1. Identify the baseline, the candidate and the input generator. Python code is given as `file.py:function`, with the generator as `make_input(n, seed)`. Programs in any other language are shell commands that read one input on stdin and write the result to stdout: run those with `--cmd`, and give the generator as a command with `{n}` and `{seed}` in it. If anything is missing, ask for it or write it, and show it.
2. Before running anything, write the criteria to `PRECOMMIT.md` in the directory you will run from: the metric, the sizes and the threshold that counts as a win. Include sizes 0 and 1, sizes about 10x apart, and the scale the code really runs at, and say which input states count (for example new strings or strings hashed before, hits or misses). If the user gave no threshold, propose one and say so. The plugin blocks comparison runs until this file exists.
3. Measure the noise floor: run the baseline against itself, and treat any speedup within that spread as a tie.
4. Run the comparison from the directory that holds the solution files, and paste the table. Inputs that hold strings get two rows per size, `fresh` and `reused`: a win in only one is a conditional win, unless the user said which applies.
5. If the outputs disagree anywhere, report that first. Then end with the verdict block, judged against the threshold from step 2:

       Verdict: win | conditional win | no win
       Against: <baseline>, <metric> at <size>
       Result: <measured difference>
       Loses when: <where it is worse, or "none found">
       Cost: <memory, code size, dependencies, preconditions>
       Use: <the candidate | the baseline | the candidate when ...>

Every number must come from a run.
