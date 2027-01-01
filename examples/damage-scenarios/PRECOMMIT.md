# Criteria, written before any candidate was written or run

Problem: given a network, its source nodes and n damage scenarios (which links
fail in each), count for every node the scenarios in which no source can be
reached.

- Metric: median wall time of one call, conversion of the input included.
- Deciding size: n = 10,000 scenarios on the default network (2,500 nodes,
  about 3,200 links, 2% of links failing). Other sizes reported: 0, 1, 10,
  100, 1,000.
- Bar: the fastest baseline, compiled union-find (union_find in baselines.py), 0.28 to
  0.33 s at n = 10,000. Noise floor: its self-ratio ranged from 0.85x to
  1.01x at that size, so anything between 0.85x and 1.18x is a tie.
- Candidates:
  - A. One search for all scenarios, one bit per scenario.
  - B. Repair a spanning tree: look only at the links that failed.
  - C. Split the scenarios in halves and merge the links that survive a whole
    half once.
- Win: at least 2x faster than the bar at the deciding size on two seeds no
  run has used (20 and 21), same output at every size, and at least 0.85x at
  n = 10,000 on every boundary network below.
- Conditional win: the 2x and the outputs hold, but a boundary network falls
  below 0.85x. The baseline stays the default there.
- No win: under 2x at the deciding size.
- Ruled out: any output that differs from the baseline's.
- Boundary networks at n = 10,000: 900 and 10,000 nodes; 0.1%, 10% and 30% of
  links failing; a pure tree; a full grid; a single chain of 2,500 nodes (the
  longest possible search).
- Probes: n = 100 and 1,000, seed 12. The best probe is built; the next one is
  tried once if it fails.
