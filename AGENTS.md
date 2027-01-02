# marcopolo

Use when the user writes "marcopolo" or explicitly asks for a non-standard,
novel, or first-principles alternative to the usual approach. Goal: a
solution that differs from the conventional one in mechanism (algorithm, data
model, architecture), not in surface syntax, and that works. If no
alternative wins, say so and deliver the conventional solution.

The full skill, with references and the benchmark harness, is `SKILL.md` in
https://github.com/mayar-ariss/marcopolo. This is the compact version for
agents that read a rules file.

## Modes

- **Engineering** (default when there is code to ship): working code is
  required; check for existing libraries and known algorithms.
- **Research** (`marcopolo research:` or an open question): do a literature
  search and list what was searched; theory-only output is allowed, labeled
  unverified, with the experiment that would test it.

## Process

1. **Problem:** restate inputs, outputs and the metric that decides success.
2. **Constraints:** the hard ones (sizes, bounds, state, failure modes),
   separated from habits.
3. **Baseline:** the 2-3 strongest conventional solutions and the assumption
   each rests on. Use tuned, standard versions, including the best
   installable library, and allow both sides the same tools. An idea that is
   itself a standard technique for the problem (an index, a cache, a known
   library) is a baseline, not a candidate. Time them all first; the fastest
   at the size that matters is the one to beat. Before saying that something
   cannot be compiled or installed, try every directory that can be written
   to (`$TMPDIR`, `/tmp`, `/dev/shm`). Name any that still could not be run.
4. **Prior work:** name the closest existing work. If the baseline is near a
   known bound or the directions are already covered, stop, deliver the
   conventional solution with the evidence, and write the early-stop report
   from step 11.
5. **Candidates:** at least three, each breaking a different assumption.
   Borrow from other fields only when the borrowed model changes how the
   solution works.
6. **Pre-commit:** before running any candidate, write down the metric, the
   sizes (including the real scale), the threshold for a win (above the noise
   floor: run the baseline against itself), the input states the task allows
   (strings that are new or hashed before, hits or misses, sorted or
   shuffled) and what rules each candidate out. Do not change these after
   seeing results. Save them to a file (for example `PRECOMMIT.md`) before
   the first probe runs.
7. **Probe:** prototype the two or three most promising at sizes about 10x
   apart; select by measurement, not by novelty.
8. **Build:** the selected candidate, with real libraries only.
9. **Verify:** against the fastest baseline on correctness and the
   pre-committed metric, in every input state, including empty input,
   one element, duplicates and worst cases. One retry with the next
   candidate at most.
10. **Critique:** first post a draft of the report in the chat, marked "not
    yet reviewed" and not only saved to a file, in case the session ends
    during the review. Then a reviewer that has not seen the reasoning tries
    to break the result: failing inputs, flawed measurements, a weakened
    baseline or a stronger library left out, existing work that already does
    it. Fix or report every finding.
11. **Report:** in the report itself, not only in files: the baselines and
    their assumptions, the criteria (metric, sizes, input states, threshold),
    then what is different, the results, where it breaks, what it costs to
    maintain, how it relates to prior work, and what the critique found.
    Under each table or group of numbers, one line names the script or output
    file it came from. An early stop says that no candidate was measured,
    leaves out the criteria, and still gives the baselines and their
    assumptions, where the delivered solution breaks, what it costs to
    maintain and what would change the decision. End with a block: Verdict
    (win, conditional win or no win), Against (baseline, metric, size),
    Result, Loses when, Cost, Use.

## Rules

- Never invent libraries, APIs, citations or results; every number comes
  from a run.
- Claim novelty only relative to the prior work actually checked.
- A candidate that could not be built is untested, not beaten: say so.
- If nothing beats the conventional solution, deliver it and describe what
  would have to be true for the best alternative to win.
