# Example: looking up many DNA k-mers in a sequence

A complete engineering-mode run where the alternative wins outright. The
candidate answers a batch of 1,000 lookups about 30x faster than searching
once per query and about 10x faster than a standard hash index, with the
same output on every input tested, and it is never more than 7% slower at
any batch size. The run also shows the parts that went wrong: the critique
found a stronger baseline than the one chosen, and a loss at small batches
that led to a change after the pre-committed run.

Measured with `scripts/compare.py` on Python 3.13 and NumPy 2.5, 2 CPU
cores, 3 repeats.

## 1. Problem statement

Input: a DNA sequence (a Python `str`) and a list of query strings. Output:
for each query, whether it occurs in the sequence, identical to
`[q in text for q in queries]`. Workload: a 5,000,000-letter sequence and
batches of 21-letter queries. Metric: median wall time per batch, building
any index inside the call.

## 2. Constraints

The output must equal the baseline's for any strings, not only A, C, G and
T: real sequences contain `N` and lowercase (soft-masked) letters. The
sequence fits in memory. Queries arrive in batches; nothing is cached
between calls.

## 3. Baseline

`q in text` for each query: CPython's substring search, written in C. It
rests on the assumption that each query is a separate search, so a batch of
`M` queries scans the sequence `M` times.

## 4. Prior work and early-stop check

Checked with two web searches and from knowledge: Aho-Corasick automata
match many patterns in one pass (Aho and Corasick, 1975); k-mer hash tables
are the standard tool in genomics, as in Jellyfish (Marçais and Kingsford,
2011); 2-bit packing of DNA is standard (the UCSC .2bit format). Nothing here
is novel; the question is whether these structures beat the C search from
Python. Early-stop check: the baseline does `O(n·M)` work and an index needs
`O(n log n + M log n)`, so there is room. Continue.

## 5. Candidates

Each breaks the one-search-per-query assumption a different way:

- **A. Hash set (index the sequence).** A Python `set` of every 21-letter
  slice; each query is one set lookup.
- **B. Packed integers (change representation).** Each letter becomes 2
  bits, so a 21-letter window is one 42-bit integer; build all windows with
  NumPy, sort, and answer queries by binary search.
- **C. Aho-Corasick (index the queries).** A pure-Python automaton over the
  queries, then one pass over the sequence.

## 6. Pre-commit

Written before any harness run (but after the probes; see the process note):

- Sizes: `M` = 0, 1, 10, 100, 1,000 and 10,000 queries, half present and half
  random, against one 5,000,000-letter sequence.
- Noise floor: baseline against itself at `M = 1,000` gave 0.999x and 1x on
  seeds 0 and 1, so differences within about 1% are ties.
- Win: at least 2x faster than the baseline at `M = 1,000` and `10,000`, with
  outputs agreeing at every size.
- Boundary (reported, not part of the win): the `M` below which the
  candidate is slower.
- Ruled out: slower than the baseline at `M = 1,000`, or any disagreement.

## 7. Probe

Seed 0, one run each:

| candidate | M = 100 | M = 1,000 | M = 10,000 |
|---|---|---|---|
| A. Hash set | 1.80 s | 1.75 s | 1.74 s |
| B. Packed integers | 0.17 s | 0.17 s | 0.17 s |
| C. Aho-Corasick | 0.47 s | 0.57 s | 2.19 s |

The baseline took about 5.8 s at `M = 1,000` in an earlier probe. All three
beat it there. C grows with `M` and A pays about 1.7 s to build a set of 5
million strings; B is flat and about 10x faster than A, so B is selected.

## 8. Build

```python
"""Candidate: index every 21-letter window of the sequence once, then answer
all queries by binary search.

Each letter A, C, G, T becomes 2 bits, so a 21-letter window is one 42-bit
integer. The windows are built with 21 vectorised shift-and-or passes,
sorted once, and each query is a binary search. Anything outside that model
(a query of another length, a letter other than A, C, G or T, a window of
the sequence that contains such a letter) falls back to `q in text`, so the
output always equals the baseline's.
"""
import numpy as np

K = 21
# Below this many queries, scanning once per query is cheaper than building
# the index: the build costs about 24 scans, measured at 5,000,000 letters.
# Both costs grow with the length of the sequence, so the ratio stays roughly
# the same at other lengths.
SCAN_LIMIT = 24
_CODE = np.full(256, 4, dtype=np.uint8)          # 4 = not A/C/G/T
for _i, _c in enumerate(b'ACGT'):
    _CODE[_c] = _i


def _pack(codes, k):
    """Rows of `codes` (shape (..., n)) as 2-bit packed windows of length k."""
    m = codes.shape[-1] - k + 1
    h = np.zeros(codes.shape[:-1] + (m,), dtype=np.uint64)
    for j in range(k):
        h <<= np.uint64(2)
        h |= codes[..., j:j + m]
    return h


def solve(inp):
    text, queries = inp
    if not queries:
        return []
    out = [False] * len(queries)

    # Queries the index can answer: length K, letters A/C/G/T only.
    fast = [i for i, q in enumerate(queries)
            if len(q) == K and q.isascii() and not q.strip('ACGT')]
    fast_set = set(fast)
    for i, q in enumerate(queries):
        if i not in fast_set:
            out[i] = q in text

    if len(fast) <= SCAN_LIMIT or len(text) < K or not text.isascii():
        if fast and len(text) >= K:              # small batch or non-ASCII
            for i in fast:
                out[i] = queries[i] in text
        return out

    codes = _CODE[np.frombuffer(text.encode('ascii'), dtype=np.uint8)]
    bad = codes == 4
    windows = _pack(np.where(bad, 0, codes).astype(np.uint64), K)
    if bad.any():                                 # drop windows with N etc.
        nbad = np.concatenate(([0], np.cumsum(bad)))
        windows = windows[(nbad[K:] - nbad[:-K]) == 0]
    windows.sort()

    qcodes = _CODE[np.frombuffer(''.join(queries[i] for i in fast)
                                 .encode('ascii'), dtype=np.uint8)]
    qh = _pack(qcodes.reshape(len(fast), K).astype(np.uint64), K)[:, 0]
    if len(windows):
        pos = np.minimum(np.searchsorted(windows, qh), len(windows) - 1)
        hit = (windows[pos] == qh).tolist()
    else:
        hit = [False] * len(fast)
    for i, h in zip(fast, hit):
        out[i] = h
    return out
```

Baseline (`baseline.py`), the stronger baseline added after the critique
(`baseline_set.py`), and the input generator (`gen.py`):

```python
def solve(inp):
    """Baseline: one substring search per query (CPython's C fastsearch)."""
    text, queries = inp
    return [q in text for q in queries]
```

```python
def solve(inp):
    """Stronger baseline: a Python set of every 21-letter slice, built once per call."""
    text, queries = inp
    k = 21
    windows = {text[i:i + k] for i in range(len(text) - k + 1)}
    return [q in windows if len(q) == k else q in text for q in queries]
```

```python
"""Inputs for the k-mer lookup example.

make_input(n, seed) returns (text, queries): one fixed 5,000,000-letter DNA
sequence and n queries of length 21, half taken from the sequence and half
random. The sequence is built once per seed and reused across sizes.
"""
import functools
import random

TEXT_LEN = 5_000_000
K = 21


@functools.lru_cache(maxsize=4)
def _text(seed, length=TEXT_LEN):
    r = random.Random(seed)
    return ''.join(r.choices('ACGT', k=length))


def make_input(n, seed):
    text = _text(seed)
    r = random.Random(seed * 1_000_003 + n)
    queries = []
    for i in range(n):
        if i % 2 == 0:
            p = r.randrange(len(text) - K + 1)
            queries.append(text[p:p + K])
        else:
            queries.append(''.join(r.choices('ACGT', k=K)))
    return text, queries
```

Edge cases tested before the harness runs, all agreeing with the baseline:
empty sequence and empty batch, a sequence shorter than 21 letters, the
first and last window, queries of other lengths, lowercase queries, a
window that crosses an `N`, duplicate queries, a sequence of one repeated
letter, non-ASCII text, and 200 random cases with and without `N`.

## 9. Verify

Pre-committed run, seed 0 (before the small-batch switch in step 10):

| n | baseline median (best) | candidate median (best) | speedup | baseline peak | candidate peak | outputs |
|---|---|---|---|---|---|---|
| 0 | 1.6 us (1.3 us) | 1.4 us (1.3 us) | 1.13x | 566 B | 566 B | agree |
| 1 | 1.47 ms (1.42 ms) | 153.09 ms (151.27 ms) | 0.00957x | 566 B | 85.8 MiB | agree |
| 10 | 59.70 ms (59.66 ms) | 155.22 ms (144.76 ms) | 0.385x | 566 B | 85.8 MiB | agree |
| 100 | 545.16 ms (544.49 ms) | 143.75 ms (142.09 ms) | 3.79x | 1.1 KiB | 85.8 MiB | agree |
| 1000 | 5.929 s (5.925 s) | 129.85 ms (128.72 ms) | 45.7x | 8.8 KiB | 85.9 MiB | agree |
| 10000 | 58.266 s (58.200 s) | 176.97 ms (173.35 ms) | 329x | 83.4 KiB | 86.7 MiB | agree |

The win criterion is met: 45.7x at `M = 1,000` and 329x at `M = 10,000`, far
above the 2x threshold and the 1% noise floor, with outputs agreeing at every
size. A fresh seed (2) gave 37.3x and 376x. Below `M = 100` the candidate
lost: 0.385x at 10 queries and about 100x slower at one query.

## 10. Critique

A separate agent that had not seen steps 5 to 9 got the problem, the
pre-commit, the code and the tables, and was asked to break the result. It
ran 3,000 random cases with `N`, mixed case, `é`, fullwidth letters,
emoji, `\x00` and every length from 0 to 43 around the window size, and
found no output that differed from the baseline. It found:

- **A stronger baseline was missing.** A set of all 21-letter slices is a
  standard approach and is about 4x faster than per-query search. It was
  treated as candidate A instead of as a baseline. It is now reported as a
  second baseline below: the fair headline is about 10x, not 30x to 350x.
- **Small batches lose.** The build costs about 140 ms, about 24 scans of
  the sequence, so below about 25 queries the index does not pay. Fixed:
  the candidate now scans when there are 24 queries or fewer
  (`SCAN_LIMIT`).
- **The speedup needs uppercase ACGT and ASCII text.** Lowercase queries
  and any non-ASCII letter in the sequence fall back to the baseline's
  speed. The output stays correct.
- **Memory.** The index takes about 86 MiB for 5 million letters, about 17
  bytes per letter, against kilobytes for the baseline, and grows by about
  300 bytes per query (about 1.2 GiB at 3 million queries).
- **Other limits.** The index is rebuilt on every call, and `bytes` input or
  an iterator of queries raises an error where the baseline does not.
- **No novelty.** Packed k-mer indexes are standard in genomics.

Final runs on a fresh seed (3), after the switch. Against per-query search:

| n | baseline median (best) | candidate median (best) | speedup | baseline peak | candidate peak | outputs |
|---|---|---|---|---|---|---|
| 0 | 1.5 us (1.1 us) | 1.3 us (1.2 us) | 1.14x | 566 B | 566 B | agree |
| 1 | 10.17 ms (10.15 ms) | 10.16 ms (10.12 ms) | 1x | 566 B | 680 B | agree |
| 10 | 61.29 ms (61.11 ms) | 61.25 ms (61.16 ms) | 1x | 566 B | 1.3 KiB | agree |
| 24 | 121.91 ms (121.53 ms) | 121.77 ms (121.57 ms) | 1x | 566 B | 3.4 KiB | agree |
| 25 | 140.85 ms (140.68 ms) | 151.83 ms (151.25 ms) | 0.928x | 566 B | 85.8 MiB | agree |
| 100 | 566.14 ms (565.59 ms) | 131.14 ms (130.63 ms) | 4.32x | 1.1 KiB | 85.8 MiB | agree |
| 1000 | 5.769 s (5.759 s) | 181.19 ms (178.84 ms) | 31.8x | 8.8 KiB | 85.9 MiB | agree |
| 10000 | 57.994 s (57.929 s) | 165.44 ms (162.16 ms) | 351x | 83.4 KiB | 86.7 MiB | agree |

Against the set index (it builds its set even when there are no queries,
so rows below `M = 100` only show the cost of that build):

| n | baseline median (best) | candidate median (best) | speedup | baseline peak | candidate peak | outputs |
|---|---|---|---|---|---|---|
| 0 | 1.501 s (1.481 s) | 1.4 us (1.2 us) | 1.09e+06x | 423.6 MiB | 566 B | agree |
| 1 | 1.507 s (1.492 s) | 10.17 ms (10.13 ms) | 148x | 423.6 MiB | 680 B | agree |
| 10 | 1.399 s (1.280 s) | 61.14 ms (61.00 ms) | 22.9x | 423.6 MiB | 1.3 KiB | agree |
| 100 | 1.440 s (1.276 s) | 148.26 ms (148.10 ms) | 9.71x | 423.6 MiB | 85.8 MiB | agree |
| 1000 | 1.537 s (1.531 s) | 159.20 ms (158.83 ms) | 9.65x | 423.6 MiB | 85.9 MiB | agree |
| 10000 | 1.603 s (1.480 s) | 163.90 ms (159.04 ms) | 9.78x | 423.7 MiB | 86.7 MiB | agree |
| 100000 | 1.528 s (1.516 s) | 218.57 ms (217.90 ms) | 6.99x | 424.4 MiB | 94.0 MiB | agree |

## 11. Report

- **Verdict:** win. At 1,000 queries the candidate is 31.8x faster than
  per-query search and 9.65x faster than a set index, with outputs
  identical on every input tested. It is within 1% of the baseline at 24
  queries or fewer and at worst 0.93x just above the switch, at 25.
- **Deliver:** the packed-integer index for batches of more than about 25
  uppercase 21-letter queries against a long sequence. Smaller batches use
  per-query search automatically.
- **Cost:** about 50 lines of NumPy instead of one line; about 86 MiB of
  memory per 5 million letters (the set index takes 424 MiB); a fixed `k`.
- **To go further:** keep the index between batches when the sequence does
  not change, so each batch costs milliseconds; support other `k` up to 32
  (64-bit codes) and lowercase letters as codes of their own.

```
Verdict: win
Against: a set of every 21-letter slice, median time per batch at M = 1,000
Result: 9.65x faster (31.8x faster than q in text per query)
Loses when: 25 queries, just above the switch (0.93x); otherwise none found
Cost: about 86 MiB per 5 million letters, about 50 lines of NumPy, fixed k = 21;
      the speedup needs uppercase ACGT queries and ASCII text
Use: the candidate; it scans per query by itself for 24 queries or fewer
```

## Process note

The probes in step 7, including an exploratory comparison of per-query
search with a set and a regular expression, ran before the pre-commit was
written: the order the skill asks for is the reverse. The pre-committed run
used seed 0, the probes' seed. To limit the damage, the result was checked
on fresh seeds 2 and 3 after the criteria were fixed, and the verdict did
not change. The small-batch switch was added after the pre-committed run,
in response to the critique, so the final tables are a new run on seed 3.

## References

- Aho, A. V. and Corasick, M. J. (1975). Efficient string matching: an aid
  to bibliographic search. Communications of the ACM 18(6), 333–340.
- Marçais, G. and Kingsford, C. (2011). A fast, lock-free approach for
  efficient parallel counting of occurrences of k-mers. Bioinformatics
  27(6), 764–770. doi:10.1093/bioinformatics/btr011
