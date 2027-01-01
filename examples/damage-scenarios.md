# Example: which nodes lose their source in 10,000 damage scenarios

A complete engineering-mode run that ends in a win, with limits. One search
that handles all the scenarios at once takes 23 ms. The fastest code that
handles them one at a time takes 68 ms, a compiled union-find 274 ms, SciPy
1.3 s and NetworkX 11 s.

The first measurement said 13x. The independent critique then wrote a stronger
baseline, and the number became 2.9x. Across three machines it is about 2x to
3.7x. All of it is below.

Measured with `scripts/compare.py` on Python 3.13, NumPy 2.5, Numba 0.68,
SciPy 1.18, NetworkX 3.7 and gcc 13.3, on one core of a 2.1 GHz Xeon. The code
is in [`damage-scenarios/`](damage-scenarios).

## 1. Problem statement

Input: a network (nodes, links, source nodes) and `n` damage scenarios, each a
list of the links that fail. Output: for every node, the number of scenarios in
which no source can be reached. Divided by `n`, that is the chance that the
node is cut off, a standard quantity when planning water, power or road networks
for earthquakes. Metric: median wall time at `n` = 10,000.

## 2. Constraints

The counts must be exact for the scenarios given. Scenarios are arbitrary, so
nothing is assumed about how failures are distributed. Real networks have
parallel links, loops and isolated nodes. Distances are not needed, only
whether a source can be reached.

## 3. Baselines

All rest on the same assumption: each scenario needs its own search. Timed
before any candidate existed, on 2,500 nodes and about 3,200 links with 2%
of links failing:

| Baseline | 10,000 scenarios |
|---|---|
| python-igraph, components per scenario | 4.2 s |
| SciPy `connected_components`, per scenario | 2.7 s |
| SciPy, 64 scenarios side by side in one graph | 1.3 s |
| Breadth-first search compiled with Numba | 0.57 s |
| Union-find compiled with Numba | **0.31 s** |

NetworkX took 0.82 s for 1,000 scenarios. The compiled union-find is the one
to beat. Against itself it gave 0.85x to 1.01x, so anything between 0.85x and
1.18x counts as a tie.

## 4. Prior work

Two web searches. The closest work is BFS sharing (Zhu et al., 2017), from research on
uncertain graphs: one bit per sampled graph on every node and link, and a single
search that carries the bits along. Ke et al. (2019) compare it with other methods for
the reliability between two nodes. Multi-source BFS (Then et al., 2014) uses the
same trick for many starting points in one graph.

The run found no function that does this for many damaged copies of a network in
NetworkX, SciPy, python-igraph, NetworKit or rustworkx, so there is room to beat
what people can install. **The idea is not new**; the question is whether it pays here.

## 5. Candidates

- **A. One search for all scenarios.** Each node and link holds one bit per
  scenario. Breaks "one scenario at a time".
- **B. Repair a spanning tree.** Look only at the links that failed. Breaks
  "every search starts from nothing".
- **C. Split the scenarios in halves.** Links that survive a whole half are
  merged once for all of it. Breaks "scenarios have nothing in common".

## 6. Pre-commit

[`PRECOMMIT.md`](damage-scenarios/PRECOMMIT.md) was written before any candidate
was. In short: a win is at least 2x over the compiled union-find at 10,000
scenarios on two unused seeds, the same output everywhere, and at least 0.85x on
eight boundary networks.

## 7. Probe

Against the compiled union-find, seed 12:

| Candidate | 100 scenarios | 1,000 scenarios |
|---|---|---|
| A, in plain Python integers | 0.30x | 1.02x |
| B, compiled | 1.03x | 0.99x |
| C, compiled | 1.52x | 1.59x |

A lost at the small size, but ten times more scenarios cost it only 2.7 times
more time, against about 9 times for B and C. Extrapolating, A wins at 10,000,
so A was built, compiled like the baseline.

## 8. Build

[`candidate.py`](damage-scenarios/candidate.py), about 100 lines. Following a
link is one AND over 64 scenarios at a time:

```python
x = passing[w] & alive[e, w] & ~reach[b, w]   # newly reached through link e
reach[b, w] |= x
new[b, w] |= x
```

A node goes back in the queue only when new scenarios reach it, and passes on
only those. Blocks of 4,096 scenarios keep memory fixed as `n` grows.

## 9. Verify

Seeds 20 and 21, unused until then: 13.5x and 13.7x over the compiled
union-find, at least 6.7x on all eight boundary networks, and the same output as
the baseline every time. 3,000 random small networks with loops, parallel links
and repeated sources matched a plain NetworkX reference.

## 10. Critique

A separate agent got the problem, the criteria, the code and the measurements,
and nothing else. It could not make the output wrong. It found:

- **A stronger baseline.** It wrote candidate B properly, in C: cut a fixed
  spanning tree at the failed links and rejoin the pieces. That is 4x faster
  than the compiled union-find, and cuts the win from 13x to about 3x. It is now
  a baseline (`spanning_forest`).
- **Networks where sharing loses.** If scenarios reach the same nodes at many
  different distances, the shared search visits them again and again. On a
  network built for this, it takes 2.4 times as long as the union-find and 14
  times as long as the spanning forest.
- **No gain on dense networks.** With 80 links per node, union-find is done
  after a small part of the links, and the two tie.
- **Start-up.** Numba compiles for about 3 s per process, outside the timings.
  For one batch of 10,000 in a fresh process, the union-find finishes first.
  `@njit(cache=True)` brought later starts down to about 0.25 s.
- **Not new,** as in step 4.
- **Input types.** Empty or unusual arrays failed or forced a recompile. Fixed.

Checking against a real network afterwards turned up one more: the NetworkX
baseline gave wrong counts, because `nx.Graph` merges parallel links. It now uses
`nx.MultiGraph`.

### Final runs

On the published solvers, seeds 24 and 25, unused until then. Times are for seed 24:

| Scenarios | NetworkX | SciPy, batched | Union-find, compiled | Spanning forest, C | One shared search |
|---|---|---|---|---|---|
| 1 | 8.89 ms | 0.67 ms | 0.15 ms | 0.60 ms | 0.49 ms |
| 10 | 17.7 ms | 1.94 ms | 0.50 ms | 0.61 ms | 0.62 ms |
| 100 | 111.6 ms | 15.4 ms | 3.12 ms | 1.26 ms | 1.06 ms |
| 1,000 | 1.08 s | 134.6 ms | 27.8 ms | 7.41 ms | 2.82 ms |
| 10,000 | 10.90 s | 1.33 s | 274.5 ms | 67.8 ms | 23.0 ms |

Speedup of the shared search, seeds 24 and 25:

| Scenarios | against union-find | against spanning forest |
|---|---|---|
| 1 | 0.31x, 0.30x | 1.22x, 1.14x |
| 10 | 0.78x, 0.67x | 0.97x, 0.97x |
| 20 | 1.12x, 1.08x | 0.94x, 0.97x |
| 50 | 1.99x, 1.83x | 1.09x, 1.02x |
| 100 | 3.10x, 2.94x | 1.19x, 1.19x |
| 1,000 | 9.91x, 8.71x | 2.62x, 2.38x |
| 10,000 | 11.62x, 10.64x | 2.94x, 2.85x |

The same comparison on seeds 22 and 23, with the build cached, gave 3.6x and
3.3x over the spanning forest.

The speedup over the spanning forest depends on the machine. At 10,000
scenarios, with the same output everywhere:

| Machine | Speedup |
|---|---|
| 2.1 GHz Xeon, the one used above | 2.94x, 2.85x (seeds 24 and 25) |
| Core i9-13900HX, WSL2 | 3.75x, 3.46x (seeds 24 and 25) |
| 2.6 GHz Xeon | median 2.3x, from 1.8x to 2.7x (24 runs, seeds 22 to 25) |

Limits, seed 24. The last two rows are the reviewer's:

| Network, 10,000 scenarios | against union-find | against spanning forest |
|---|---|---|
| 900 nodes | 14x | 3.4x |
| 10,000 nodes | 11x | 2.1x |
| 0.1% of links failing | 11x | 0.99x |
| 10% of links failing | 10x | 4.9x |
| 30% of links failing | 7.3x | 6.2x |
| pure tree | 21x | 3.2x |
| full grid | 16x | 5x |
| single chain of 2,500 nodes | 30x | 5.9x |
| *dense: 600 nodes, 80 links each* | 1.2x | 3.2x |
| *detours of 2 to 513 links* | 0.41x | 0.07x |

On Net6, a real EPANET example with 3,356 nodes and 3,892 links, 10,000
scenarios take 32 ms: 2.2x faster than the spanning forest, 14x than the
union-find, 66x than SciPy and 430x than NetworkX.

## 11. Report

- **Different:** the work is shared across scenarios, where every baseline
  repeats it.
- **Criteria:** met against the union-find they were written for (11.6x and
  10.6x), and also against the stronger baseline found later (2.9x on both
  seeds, 0.99x at worst on the boundary networks, about 2x to 3.7x across
  machines).
- **Cost:** about 100 lines and Numba; 4.3 MiB of memory against 0.4 MiB for
  the spanning forest; no distances, only reachability.
- **Use it** for about 100 scenarios or more on sparse networks such as pipes,
  roads and power lines. Below about 50 there is nothing to gain.

```
Verdict: win
Against: a spanning forest repaired per scenario, in C, median time at 10,000 scenarios
Result: about 2x to 3.7x faster, depending on the machine (here 2.9x; 11x over compiled union-find, 62x over SciPy, 460x over NetworkX)
Loses when: fewer than about 20 scenarios; long detours of many different lengths (0.07x)
Cost: about 100 lines, Numba (3 s to compile), 4.3 MiB; gives reachability, not distances
Use: the candidate for 100 or more scenarios on a sparse network; union-find otherwise
```

## Run it

```
cd examples/damage-scenarios
pip install numpy scipy numba networkx
gcc -O3 -march=native -shared -fPIC forest.c -o libforest.so
python fuzz.py 1 1000
python ../../scripts/compare.py --baseline baselines.py:spanning_forest \
    --candidate candidate.py:solve --inputs gen.py:make_input \
    --sizes 1,10,100,1000,10000 --repeats 7 --seed 24
```

`baselines.py` also has `union_find`, `scipy_batched` and `networkx_search`, and
`gen.py` has the boundary networks and `net6`.

## References

- Zhu, R., Zou, Z. and Li, J. (2017). Towards efficient top-k reliability search
  on uncertain graphs. Knowledge and Information Systems 50(3), 723-750.
  doi:10.1007/s10115-016-0961-9
- Ke, X., Khan, A. and Lim Hong Quan, L. (2019). An in-depth comparison of s-t
  reliability algorithms over uncertain graphs. arXiv:1904.05300
- Then, M. et al. (2014). The more the merrier: efficient multi-source graph
  traversal. PVLDB 8(4), 449-460.
