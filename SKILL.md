---
name: marcopolo
description: Explore unconventional designs for a coding, architecture or research problem. Use when the user says "marcopolo" or explicitly asks for a novel, non-standard or first-principles alternative.
---

# marcopolo

Goal: find a solution that differs from the conventional one in mechanism
(algorithm, data model, architecture), not in surface syntax, and that works.

## Modes

State the mode at the start. The user can set it with "marcopolo
engineering:" or "marcopolo research:". Otherwise choose engineering when
there is code to ship and research when the request is an open question or
a research area.

- **Engineering.** Working code is required. Step 4 is a quick check for
  existing libraries and known algorithms. Theory-only output is not
  allowed unless the user agrees.
- **Research.** Step 4 is a full literature search that lists what was
  searched. Theory-only output is allowed. The report separates verified
  results from unverified ones.

## Process

1. **Problem statement.** Restate the problem formally: inputs, outputs,
   and the metric or benchmark that decides success. If the request is a
   broad area rather than a problem, narrow it to one concrete problem and
   say which one was chosen and why.
2. **Constraints.** Reduce the problem to its hard constraints: data sizes,
   complexity bounds, state and mutation, failure modes. Separate real
   constraints from habits.
3. **Baseline.** Name the 2-3 conventional solutions and the assumption
   each one rests on. These are the comparison point, not the answer. Use
   the strongest standard version of each: an established library or a
   tuned implementation, not a naive one written for the comparison. Look
   beyond the standard library: find the best installable package for the
   job, compiled ones included, and do not stand in for it with a slower
   version of the same algorithm. Allow both sides the same tools: if a
   candidate may use NumPy or a C extension, so may the baselines. If an
   idea is itself a standard technique for this kind of problem (an index,
   a cache, a well-known library or algorithm), it belongs here as a
   baseline, not among the candidates in step 5. Time every baseline
   before looking for candidates, by running each against itself in the
   harness, which also gives its noise floor. The fastest at the size that
   matters is the one to beat. Before saying that something cannot be
   compiled or installed, try it in every directory that can be written
   to: the working directory, `$TMPDIR`, `/tmp`, `/dev/shm` and the home
   directory. One failure in one directory proves nothing. Name any strong
   baseline that still could not be installed or run, quote the error, and
   say in the report that the result was not tested against it.
4. **Prior work.** Search the literature if tools allow. For each direction
   under consideration, name the closest existing work. If no search was
   possible, say so and treat every novelty claim as unchecked. Then decide
   whether there is room to beat the baseline: is it already near a known
   lower bound for these constraints, or does existing work already cover
   the directions under consideration? If so, stop here: deliver the
   conventional solution, give the evidence, and say what would have to
   change for an alternative to be worth exploring. Step 11 says what the
   report of an early stop contains.
5. **Candidates.** Generate at least three alternatives, each breaking a
   different baseline assumption. Borrow structures from other fields
   (biology, physics, linguistics, mathematics, etc.) only where the
   borrowed model changes how the solution works and is formal enough to
   compute with. Drop analogies that only rename things. For each
   candidate, state what it adds over the closest prior work. See
   `references/operators.md` for concrete ways to break an assumption and
   `references/transfers.md` for borrowed structures that have working
   implementations.
6. **Pre-commit.** Before running any candidate, write down the metric,
   the input sizes, the threshold that counts as beating the baseline,
   and the result that would rule each candidate out. Include sizes at
   the scale the problem actually runs at, not only small ones. List the
   states the input can be in that change the speed, and measure each
   one the task allows: strings that are new or were hashed before,
   look-ups that hit or miss, data that is sorted or shuffled, caches
   that are cold or warm. If the task does not say which applies, do not
   pick one: a win in some of them is a conditional win. Set the
   threshold above the noise floor: run the baseline against itself in
   the harness and treat any speedup within that spread as a tie. Do not
   change these after seeing results. If a change is unavoidable, report
   what changed and why. Save these criteria to a file in the working
   directory, for example `PRECOMMIT.md`, before the first probe in step
   7 runs. If a candidate was timed before that, say so in the report.
   Installed as a Claude Code plugin, marcopolo blocks harness runs that
   compare a candidate with the baseline until that file exists;
   noise-floor runs are allowed.
7. **Probe and select.** Prototype the two or three most promising
   candidates with minimal code on small inputs: a few dozen lines and a
   run of seconds each, not full implementations. Run each probe at two or
   three sizes spaced about 10x apart and compare how cost grows, not only
   absolute times: a candidate that loses at small sizes but grows more
   slowly may win at the pre-committed sizes. Extrapolate to those sizes
   and label it as an extrapolation. Select by what the probes show, not by
   how novel a candidate sounds, and record which probe results decided
   it. If code cannot be run, say that the selection was made by judgement
   alone.
8. **Build.** Implement the selected candidate fully using only real
   libraries and APIs. Keep the code readable.
9. **Verify.** Compare against the fastest baseline from step 3 on
   correctness and on the pre-committed metric, in every input state from
   step 6 and including edge cases: empty input, a single element,
   duplicates, and worst-case distributions. Use the harness below: it times
   Python functions directly, and programs in any other language in its
   command mode. If the pre-committed metric is not time or memory
   (throughput under contention, error rate, latency percentiles), write a
   harness that measures that metric directly rather than substituting run
   time. If the candidate fails the pre-committed criteria, record the cause
   as a new constraint. If the next-ranked candidate's probe still looks
   viable under that constraint, build and verify it once against the same
   criteria. Do not retry beyond that.
10. **Critique.** First post a draft of the step 11 report in the chat,
    marked "not yet reviewed". Saving it to a file, or saying that a review
    is running, is not enough: if the session ends during the review, the
    draft is all the user gets. Installed as a Claude Code plugin,
    marcopolo blocks the critic until a message with those words and the
    verdict block is in the chat. Then have a reviewer that has not seen
    the reasoning behind steps 5-9 try to break the result. Give it only
    the problem statement, the pre-committed criteria, the candidate and
    baseline code, the measurements, and any candidate that could not be
    built with the error it gave, and ask for failing inputs, flawed
    measurements, a baseline that was weakened or misconfigured, a stronger
    library that was left out, and existing work that already does the same
    thing. Installed as a Claude Code plugin, marcopolo includes a `critic`
    agent for this: hand it those materials and nothing else. Otherwise use
    another separate agent if one is available, or do a separate pass that
    rereads only those materials. Fix or report every finding, then post
    the final report without the mark.
11. **Report.** Put what the reader needs in the report itself, not only in
    files such as `PRECOMMIT.md`. Keep this order, with the criteria before
    anything about the result:

    - the baselines, and the assumption each one rests on;
    - the criteria from step 6: metric, sizes, input states and threshold;
    - what is different, and the results against those criteria;
    - where it breaks, and what it costs in maintainability;
    - how it relates to prior work, and what the critique found.

    Under each table or group of numbers, name the script or output file it
    came from. One line is enough; do not put a source on every number.
    Leave out any number that you cannot trace to a run or a cited source.

    If the run stopped at step 4, say that no candidate was measured, and
    leave out the criteria, since none were used. Still give the baselines
    and their assumptions, the existing work that settles the question, where
    the delivered solution breaks, what it costs in maintainability, and what
    would change the decision.

    End with this block, filled in from the measurements:

        Verdict: win | conditional win | no win
        Against: <strongest baseline>, <metric> at <size>
        Result: <measured difference, e.g. 3.2x faster>
        Loses when: <inputs or sizes where it is worse, or "none found">
        Cost: <memory, code size, dependencies, preconditions>
        Use: <the candidate | the baseline | the candidate when ...>

## Harness

`scripts/compare.py` in this skill's folder runs a baseline and a candidate
over a range of input sizes and reports median and best time, peak memory,
speedup, and whether the outputs agree. Run it from the directory that holds
the solution files, giving the script's full path inside this skill's
folder, since the `file.py:function` arguments are resolved relative to the
current directory. Installed as a Claude Code plugin, the path in the
commands below is filled in; otherwise replace `${CLAUDE_PLUGIN_ROOT}` with
this skill's folder:

    python ${CLAUDE_PLUGIN_ROOT}/scripts/compare.py \
        --baseline baseline.py:solve \
        --candidate candidate.py:solve \
        --inputs gen.py:make_input \
        --sizes 0,1,100,10000,1000000

Each solution takes one input and returns a result. `make_input(n, seed)`
returns one input of size n. Outputs are compared with `==` unless
`--check file.py:check` is given, which is needed for floating-point
tolerance or when several outputs are valid. The exit status is 1 if the
candidate fails, times out, or disagrees with the baseline. To measure the
noise floor for step 6, pass the baseline as both `--baseline` and
`--candidate`. Run with `--help` for all options. Paste the table into the
report.

When the input holds strings, each size gets two rows: `fresh`, with new
strings for every call, and `reused`, with strings that Python has hashed
before and can look up faster. Judge both, unless the task says which one
applies. `--input-state fresh` or `--input-state reused` times only one.

For programs in any other language, add `--cmd`. Each side is then a shell
command that reads one input on stdin and writes its result to stdout, and
`--inputs` is a command with `{n}` and `{seed}` placeholders that prints one
input (or a Python `make_input` that returns `str` or `bytes`):

    python ${CLAUDE_PLUGIN_ROOT}/scripts/compare.py --cmd \
        --baseline "./baseline" \
        --candidate "./candidate" \
        --inputs "python3 gen.py {n} {seed}" \
        --sizes 0,1,10000,1000000

Outputs agree when the bytes are equal, unless `--check` is given. Times
include process start-up, so read the noise floor and the smallest sizes
with that in mind, and build compiled programs with optimisations before
timing them. The peak column is the maximum resident set size; peaks at or
below the floor printed under the table cannot be told apart.

## Rules

- Never invent libraries, APIs, citations, or results. Every number in the
  report comes from a run, not an estimate.
- Claim novelty only relative to the prior work actually checked, and say
  what was checked.
- If a candidate cannot be built or tested yet, it may be delivered as
  theory only, in research mode or with the user's agreement. Label it
  "unverified", state the formal definitions it depends on, and describe
  the experiment that would test it.
- A candidate that could not be built was not beaten. Next to the verdict,
  report it as untested and say what stopped it.
- If no alternative beats the conventional solution after the one retry,
  say so, deliver the conventional solution, and describe the most
  promising alternative and what would have to be true for it to win.
