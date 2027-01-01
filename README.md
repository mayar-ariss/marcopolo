<p align="center"><img src="assets/logo.svg" width="140" alt="A hand reaching up out of the water as it goes under"></p>

# marcopolo

[![checks](https://github.com/mayar-ariss/marcopolo/actions/workflows/checks.yml/badge.svg)](https://github.com/mayar-ariss/marcopolo/actions/workflows/checks.yml)

**Goes off the map. Comes back only with designs that beat the baseline, or tells you there weren't any.**

Ask a coding agent for a "novel" approach and it will give you one, whether or not it works. marcopolo makes the alternative earn its place. It reduces the problem to its hard constraints, names the conventional solutions and the assumptions they rest on, and generates alternatives that each break a different assumption. It fixes what counts as a win before running any candidate, measures the candidates against the strongest conventional solution, and puts the winner through an independent critique. If no alternative wins, it says so and delivers the conventional solution.

## Two runs, start to finish

### A conditional win

The task: sort a million small integers in Python. The baseline: `sorted()`, Timsort in C, the strongest standard choice. marcopolo tried three alternatives, dropped radix sort at the probe, and built a counting sort:

![Speed of counting sort relative to sorted() at 1,000, 100,000 and 1,000,000 elements: up to 3.2 times faster on keys from a small range, slower on almost-distinct keys and on all-equal input](assets/counting-sort.svg)

| Input, n = 1,000,000 | Counting sort against `sorted()` |
|---|---|
| Keys from a small range, many repeats | **3.2x faster** |
| Keys almost all distinct | 0.60x (slower) |
| All elements equal | 0.23x (slower) |

**Verdict: a conditional win.** It kept `sorted()` as the default and said exactly when counting pays: integer keys from a small range, input not already ordered, and at least about 10,000 elements. The critique found that the candidate merged `1` and `1.0`, and the report owns up to a slip in its own process. The full run, with every measurement, is in [`examples/counting-sort.md`](examples/counting-sort.md).

### An outright win

The task: check which of a batch of 21-letter DNA queries occur in a 5-million-letter sequence. The baselines: `q in text` for each query, and a Python set of every 21-letter slice. marcopolo packed each window into one integer with NumPy, sorted once, and answered queries by binary search:

![Time per batch against the number of queries, log scales: per-query search grows from 10 ms to 58 s, the set index stays at about 1.5 s, and the packed index matches per-query search up to 24 queries and then stays at about 0.15 s](assets/kmer-lookup.svg)

| Queries in the batch | Packed index against `q in text` | Against the set index |
|---|---|---|
| 1,000 | **31.8x faster** | **9.65x faster** |
| 10,000 | **351x faster** | **9.78x faster** |
| 24 or fewer | same speed (switches to `q in text`) | |

**Verdict: a win.** Outputs matched the baseline on every input tested, including a 3,000-case fuzz by the independent critique. The critique also found that the set index, a stronger baseline than the one first chosen, was missing, and that small batches lost. Both are fixed and reported, along with the cost: about 86 MiB of memory per 5 million letters. The full run is in [examples/kmer-lookup.md](examples/kmer-lookup.md).

## How a run goes

1. **Constraints:** what the solution must do, stripped of habit.
2. **Baseline:** the strongest conventional solutions, installable libraries included, timed before anything else, and the assumptions they rest on.
3. **Prior work:** whether the idea already exists, and whether there is room to beat the baseline at all.
4. **Candidates:** alternatives that each break a different assumption.
5. **Pre-commit:** win, conditional-win and failure criteria, written down before any candidate runs.
6. **Probe, build, verify:** the most promising candidate built and benchmarked against the baseline on fresh inputs.
7. **Critique and report:** an independent review, then a report that includes what failed and ends with a fixed verdict block:

```
Verdict: win | conditional win | no win
Against: <strongest baseline>, <metric> at <size>
Result: <measured difference>
Loses when: <where it is worse, or "none found">
Cost: <memory, code size, dependencies, preconditions>
Use: <the candidate | the baseline | the candidate when ...>
```

## Install

**Any agent** the [skills CLI](https://skills.sh) supports:

    npx skills add mayar-ariss/marcopolo

**Claude Code**, as a plugin (updates with `claude plugin update`):

    /plugin install marcopolo --marketplace mayar-ariss/marcopolo

or from your shell:

    claude plugin install marcopolo --marketplace mayar-ariss/marcopolo

On Claude Code versions before 2.1.292, add the marketplace first:
`claude plugin marketplace add mayar-ariss/marcopolo`, then
`claude plugin install marcopolo@marcopolo`.

**Codex, Cursor, Copilot and other agents that read a rules file**: copy
[`AGENTS.md`](AGENTS.md), the compact version of the skill, into your
project. For Cursor, `.cursor/rules/marcopolo.mdc` holds the same rules as a
project rule.

**Claude Code**, as a plain skill:

    git clone https://github.com/mayar-ariss/marcopolo ~/.claude/skills/marcopolo

**claude.ai**: download this repository as a zip, unpack it, rename the
folder from `marcopolo-main` to `marcopolo`, zip that folder and upload it as
a custom skill.

`SKILL.md` follows the Agent Skills format, so other agents that read that
format can load it from a clone of this repository.

## Usage

Invoke it by name:

    marcopolo: design a rate limiter for a multi-tenant API

Add `engineering:` or `research:` after the name to choose a mode.
Engineering requires working code; research allows unverified theory and
requires a literature search:

    marcopolo research: abductive inference from sparse observations

It also applies when you explicitly ask for a non-standard, novel, or
first-principles alternative to the usual approach.

## Commands

In Claude Code, the plugin also adds two commands that run one part of the
process on its own:

| Command | What it does |
|---|---|
| `/marcopolo:critique <target>` | Tries to break an existing design, diff or result, as the skill's independent critique, by handing it to the `critic` agent: failing inputs, flawed measurements, a weak baseline, existing work that already does it, and unreported costs. |
| `/marcopolo:bench <baseline> <candidate> <inputs>` | Benchmarks a candidate against a baseline with `scripts/compare.py`, in Python or, with `--cmd`, any language: criteria written to `PRECOMMIT.md` first, then the noise floor, the table and the verdict block. |

## Files

- `SKILL.md`: the process and rules.
- `AGENTS.md` and `.cursor/rules/marcopolo.mdc`: the compact version for
  agents that read a rules file.
- `commands/`: the two Claude Code commands.
- `agents/critic.md`: the independent reviewer for step 10, a Claude Code
  agent that sees only the problem, criteria, code and measurements.
- `hooks/hooks.json` and `scripts/precommit_guard.py`: in Claude Code, block
  harness runs that compare a candidate until `PRECOMMIT.md` exists
  (noise-floor runs are allowed).
- `scripts/compare.py`: benchmark harness that runs a baseline and a
  candidate over a range of input sizes and reports time, peak memory,
  speedup, and whether the outputs agree. It times Python functions, or,
  with `--cmd`, programs in any language that read stdin and write stdout
  (Rust, Go, C++, JavaScript...). Standard library only; run
  `python scripts/compare.py --help` for options.
- `references/operators.md`: ways to break an assumption, each with an
  established example and its risks.
- `references/transfers.md`: structures from other fields that have working
  implementations, with costs, plus transfers that do not hold up.
- `examples/`: worked runs, including the measurements; `assets/` holds the
  README charts and the logo.
- `scripts/check_repo.py`: the checks GitHub Actions runs on every push:
  manifests, eval files, the compact rules and the harness.
- `evals/`: test cases, one folder per case: a prompt, a description of a
  good answer, and graders.
- `.claude-plugin/`: plugin and marketplace manifests for Claude Code.

## Evals

`evals/` holds test cases for the claims above: a problem where the
conventional solution should win (membership tests against a Python set), a
design problem that needs distinct candidates and criteria fixed in advance
(a multi-tenant rate limiter), a request for a "novel" version of a textbook
technique (order-preserving deduplication), a research-mode run that must
separate verified from unverified results (distinct counting with less memory
than HyperLogLog), and a routine request that should not trigger the skill.
Checks that can be stated as a pattern are regex graders; judgements go to a
judge model that reads only the final reply. Each case also records whether
the skill was invoked.

Run the suite from the repository root with `claude plugin eval .`. It runs
each case with and without the skill and reports the difference. The
engineering cases write and run code, so they take longer than a chat; runs
and judge calls use your Claude credentials, and `--max-cost-usd` sets a
ceiling.

## Share a run

Post a report, whatever its verdict, with the [Share a run](https://github.com/mayar-ariss/marcopolo/issues/new?template=share-a-run.yml) issue form. If a run reached a verdict its measurements do not support, use [Wrong verdict](https://github.com/mayar-ariss/marcopolo/issues/new?template=wrong-verdict.yml). Questions go to [Discussions](https://github.com/mayar-ariss/marcopolo/discussions).
