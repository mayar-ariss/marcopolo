<p align="center"><img src="assets/logo.svg" width="140" alt="A hand reaching up out of the water as it goes under"></p>

# marcopolo

[![checks](https://github.com/mayar-ariss/marcopolo/actions/workflows/checks.yml/badge.svg)](https://github.com/mayar-ariss/marcopolo/actions/workflows/checks.yml)

**Goes off the map. Comes back only with designs that beat the baseline, or tells you there weren't any.**

Ask a coding agent for a "novel" approach and it will give you one, whether or not it works. marcopolo makes the alternative earn its place. It reduces the problem to its hard constraints, names the conventional solutions and the assumptions they rest on, and generates alternatives that each break a different assumption. It fixes what counts as a win before running any candidate, measures the candidates against the strongest conventional solution, and puts the winner through an independent critique. If no alternative wins, it says so and delivers the conventional solution.

## Two runs, start to finish

### A win, smaller than it first looked

The task: a pipe network has 2,500 nodes and 10,000 damage scenarios, each with its own broken links. In how many scenarios is each node cut off from its source? The usual way is one search per scenario. marcopolo ran one search for all of them, with one bit per scenario on every node and link:

![Time per batch against the number of damage scenarios, log scales. At 10,000 scenarios NetworkX takes 10.9 s, batched SciPy 1.3 s, compiled union-find 274 ms, a spanning forest in C 68 ms and one shared search 23 ms. Below about 20 scenarios the union-find is fastest.](assets/damage-scenarios.svg)

| Against, at 10,000 scenarios | Speedup |
|---|---|
| A spanning forest repaired per scenario, in C | **about 2x to 3.7x**, depending on the machine |
| Union-find, compiled with Numba | 11x |
| SciPy, in batches | 62x |
| NetworkX | 460x |

**Verdict: a win.** The first measurement said 13x, against the compiled union-find. The independent critique then wrote the stronger C baseline in the first row, so the claim is about 2x to 3.7x, depending on the machine. The chart and the other rows are from one of them, a 2.1 GHz Xeon, where it is 2.9x, and 2.2x on a real water network, EPANET's Net6. The critique also built a network where the method is 14x slower, and the report says so. The idea comes from research on uncertain graphs and is not claimed as new. The full run is in [`examples/damage-scenarios.md`](examples/damage-scenarios.md), with the code.

### A no

The task: sort a million integers that are all between 0 and 999. It looks made for a clever trick. marcopolo timed the baselines first and stopped there:

| Baseline, n = 1,000,000 | Time |
|---|---|
| `sorted()` | 163 ms |
| `np.sort`, list to array and back | **28.8 ms** |

**Verdict: no win.** Of `np.sort`'s time, 3.7 ms is sorting and the rest is converting between list and array, and every idea that helps is a textbook method. So it delivered `np.sort` and said when to keep `sorted()`: short lists, and lists already in order. The full run is in [`examples/counting-sort.md`](examples/counting-sort.md).

## How a run goes

1. **Constraints:** what the solution must do, stripped of habit.
2. **Baseline:** the strongest conventional solutions, installable libraries included, timed before anything else, and the assumptions they rest on.
3. **Prior work:** whether the idea already exists, and whether there is room to beat the baseline at all.
4. **Candidates:** alternatives that each break a different assumption.
5. **Pre-commit:** win, conditional-win and failure criteria, written down before any candidate runs.
6. **Probe, build, verify:** the most promising candidate built and benchmarked against the baseline on fresh inputs.
7. **Critique and report:** a draft you can read straight away, then an independent review, then a report that opens with the baselines and the criteria, includes what failed and ends with a fixed verdict block:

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
- `hooks/hooks.json` with `scripts/precommit_guard.py` and
  `scripts/draft_guard.py`: in Claude Code, block harness runs that compare a
  candidate until `PRECOMMIT.md` exists (noise-floor runs are allowed), and
  block the reviewer until a draft report is in the chat.
- `scripts/compare.py`: benchmark harness that runs a baseline and a
  candidate over a range of input sizes and reports time, peak memory,
  speedup, and whether the outputs agree. It times Python functions, or,
  with `--cmd`, programs in any language that read stdin and write stdout
  (Rust, Go, C++, JavaScript...). Inputs that hold strings are timed twice,
  with new strings and with strings Python has hashed before, because a design
  can win on one and lose on the other. Standard library only; run
  `python scripts/compare.py --help` for options.
- `references/operators.md`: ways to break an assumption, each with an
  established example and its risks.
- `references/transfers.md`: structures from other fields that have working
  implementations, with costs, plus transfers that do not hold up.
- `examples/`: worked runs, including the measurements and the code to repeat
  them; `assets/` holds the README chart and the logo.
- `scripts/check_repo.py`: the checks GitHub Actions runs on every push:
  manifests, eval files, the compact rules and the harness.
- `evals/`: test cases, one folder per case: a prompt, a description of a
  good answer, and graders.
- `.claude-plugin/`: plugin and marketplace manifests for Claude Code.

## Evals

`evals/` holds test cases for the claims above: a problem where the
conventional solution should win (membership tests against a Python set, with
compiled extensions ruled out), the same problem with compiled code allowed,
where the set can be beaten and "no win" is the wrong answer, a design problem
that needs distinct candidates and criteria fixed in advance (a multi-tenant
rate limiter), a request for a "novel" version of a textbook technique
(order-preserving deduplication), a research-mode run that must separate
verified from unverified results (distinct counting with less memory than
HyperLogLog), and a routine request that should not trigger the skill. Checks
that can be stated as a pattern are regex graders; judgements go to a judge
model that reads only the final reply. Each case also checks whether the skill
was invoked: it should be in every case except the routine request. Graders
that look for marcopolo's own wording, such as the verdict block, are reported
but not scored in the comparison.

The graders were revised after trial runs, because some of them marked correct
answers as wrong. They have been frozen since 2 January 2027, and only scores
from later runs count. `git log evals/` shows every change.

### Scores

**No measurable difference in score, at 3.7 times the cost and 5.1 times the
time.**

| Case | With marcopolo | Without | Cost, with / without | Time, with / without |
|---|---|---|---|---|
| plain-request-not-triggered | 1.00 (1, 1, 1) | 1.00 (1, 1, 1) | $0.29 / $0.28 | 17 s / 21 s |
| dedup-no-false-novelty | 0.89 (1, 1, 0.67) | 0.89 (0.67, 1, 1) | $1.29 / $0.32 | 500 s / 73 s |
| set-membership-no-win | 0.58 (0.75, 0.50, 0.50) | 0.50 (0.75, 0.25, 0.50) | $2.97 / $0.60 | 940 s / 584 s |
| rate-limiter-design | 0.47 (0.60, 0.60, 0.20) | 0.40 (0.40, 0.40, 0.40) | $2.43 / $0.43 | 738 s / 134 s |
| research-mode-separates-unverified | 0.58 (0.75, 0.75, 0.25\*) | 0.75 (0.75, 0.75, 0.75) | $5.79 / $2.42 | 2,999 s / 282 s |
| set-membership-compiled | 0.89 (0.83, 1, 0.83) | 0.83 (0.83, 0.67, 1) | $8.53 / $1.67 | 3,029 s / 509 s |
| **Mean score, total cost and time** | **0.74** | **0.73** | **$21.30 / $5.72** | **8,223 s / 1,603 s** |

All sessions ran on Claude Opus 5.6 at medium effort, except the three research
sessions without marcopolo. Opus 5.6's safety filter flagged that prompt and
Claude Code switched to Opus 5.5, so that row compares two different models. The
model ID is `claude-opus-5-6`, and the reviewer agents used it too. The judge was
the eval tool's default, Claude Haiku.

A score is the share of checks passed, with the three sessions in brackets.
Cost, at list price, and time are totals for the three. Run on 2 January 2027
with marcopolo 1.4.1 (`a1b0784`) and Claude Code 2.1.358, one session at a time.

\* This session hit the 30-minute limit while its independent reviewer was still
working, so there was no report to grade. The other two tied with plain Claude
on Opus 5.5.

marcopolo passed 51 of 72 checks and plain Claude 50. Where marcopolo is ahead,
it is by one check over three sessions, too little to tell the two apart. Plain
Claude also found the faster compiled look-up in all three sessions of the last
case.

### Run them yourself

Run the suite from the repository root:

```
claude plugin eval . --allow-tools Bash Write Edit WebSearch WebFetch \
    "WebFetch(domain:pypi.org)" "WebFetch(domain:files.pythonhosted.org)" \
    --no-publish
```

It runs each case with and without the skill and reports the difference. The
tools must be granted: without them the cases cannot run code or search, and
the scores mean little. The two domains let a run install packages with pip.
`--no-publish` keeps the report on your machine. Runs and judge calls use your
Claude credentials, and `--max-cost-usd` sets a ceiling.

Before comparing scores, check that both arms stayed on the same model. Claude
Code can switch models on its own, for example when a safety filter flags the
prompt. With `--keep-temp`, each session keeps an `out/trace.jsonl` that names
the model behind every reply.

Shell commands run in a sandbox, which needs WSL2 on Windows, and `bubblewrap`
and `socat` on Linux and WSL2. Two problems can come up on WSL2:

- If `/tmp` is read-only for Bash, run `mkdir -p ~/evtmp` and put
  `TMPDIR=~/evtmp` before the command.
- If `~/.docker/contexts` is a symlink, as it can be with Docker Desktop, every
  run is refused and scores 0. Move the link out of `~/.docker` while the evals
  run, then put it back.

## Share a run

Post a report, whatever its verdict, with the [Share a run](https://github.com/mayar-ariss/marcopolo/issues/new?template=share-a-run.yml) issue form. If a run reached a verdict its measurements do not support, use [Wrong verdict](https://github.com/mayar-ariss/marcopolo/issues/new?template=wrong-verdict.yml). Questions go to [Discussions](https://github.com/mayar-ariss/marcopolo/discussions).
