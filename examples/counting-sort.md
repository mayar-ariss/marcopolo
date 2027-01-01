# Example: sorting many small integers

An engineering-mode run that stops early and says no. The task looks made for
something clever: a million integers, all between 0 and 999. But every idea that
beats Python's `sorted()` here is a textbook method, and NumPy's sort already
does most of what can be done. The run delivers `np.sort`, 5.7x faster than
`sorted()`, and generates no candidates.

Measured with `scripts/compare.py` on Python 3.13, NumPy 2.5 and Polars 2.2, on a
2.1 GHz Xeon with 2 cores, 7 repeats, seeds 10 and 11.

## 1. Problem statement

Input: a Python list of `n` integers. Output: a new list with the same elements
in ascending order. Metric: median wall time at `n` = 1,000,000, with keys in
`[0, 1000)`.

## 2. Constraints

Input and output are plain Python lists, so any method that works on arrays pays
to convert both ways. Nothing is known in advance about the order of the list.
Packages can be installed.

## 3. Baselines

Sorting by comparison, sorting with vector instructions and counting equal keys
are all standard techniques for this problem, so all of them are baselines. Each
was timed against itself, which also gives the noise floor.

Milliseconds at `n` = 1,000,000:

| Baseline | Keys in [0, 1000) | Almost all distinct | All equal | Already sorted |
|---|---|---|---|---|
| `sorted()` | 163 | 239 | **5.7** | **19.8** |
| `np.sort`, list to array and back | 28.8 | **31.5** | 11.7 | 42.7 |
| Polars `Series.sort` | 40.9 | 51.2 | 21.0 | 42.7 |
| Counting with `collections.Counter` | 52.4 | 807 | 31.1 | 465 |
| Counting with `np.bincount` | 28.1 | 32.8 | 14.1 | 44.2 |
| The same, reusing one int object per key | **17.1** | 34.9 | 12.0 | 44.0 |

At this size each baseline stayed within 12% of itself. All six returned what
`sorted()` returns on 3,000 random lists of integers, including negative and
very large ones.

## 4. Prior work and early stop

Where the time goes for `np.sort` at `n` = 1,000,000:

| Step | Time |
|---|---|
| Python list to array | 10.4 ms |
| Sort | 3.7 ms |
| Array to Python list | 16.6 ms |

Is there room for an alternative?

- **The sort is no longer the cost.** Making it free would save 3.7 ms of about
  30.
- **The conversions are already attacked.** The last row of the first table skips
  building a new integer for every element, and takes 17.1 ms. Reading the list
  into an array takes 10.4 ms of that.
- **The directions are covered.** Comparison, vectorised and counting sorts are
  all in textbooks or in libraries.

The rule for step 4 is to stop when existing work already covers the directions
under consideration. It does. No candidates were generated, so steps 5 to 10 did
not run.

## 5. Report

- **Deliver** `np.sort(np.array(xs, dtype=np.int64)).tolist()`: 5.7x faster than
  `sorted()` on the target input and 7.6x on distinct keys.
- **Keep `sorted()`** for lists under about 300 elements, and for lists that are
  often already in order, where it is about twice as fast.
- **If the keys are known to come from a small range,** counting with
  `np.bincount` and reusing the int objects is another 1.7x faster (17.1 ms
  against 28.8). It is a tuned version of a standard method, not a new design:

```python
import numpy as np


def solve(xs):
    a = np.array(xs, dtype=np.int64)
    if len(a) == 0 or a.min() < 0 or a.max() > len(a) // 16:
        return np.sort(a).tolist()
    out = []
    for k, c in enumerate(np.bincount(a).tolist()):
        if c:
            out += [k] * c          # one int object per key, not one per element
    return out
```

- **Watch for** input that is not integers: with `dtype=np.int64`, floats are
  cut to whole numbers without a warning. Integers over 64 bits raise an error.
- **What would change the answer:** data that is already an array, where the
  conversions disappear and the sort itself is what is left to beat.

```
Verdict: no win
Against: np.sort, median time at n = 1,000,000
Result: no candidate built; the sort is 3.7 ms of about 30 ms, the rest is conversion
Loses when: np.sort loses to sorted() under about 300 elements and on lists already in order
Cost: NumPy; elements must be integers that fit in 64 bits
Use: the baseline, np.sort
```

## Process note

An earlier version of this example reported a conditional win: counting with
`Counter` was 3.2x faster than `sorted()`. The number was right and the baseline
was wrong. `np.sort` was never timed, and it beats that candidate by 1.8x. That
mistake is why step 3 now asks for the best installable library before any
candidate.
