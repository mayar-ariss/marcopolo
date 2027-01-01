"""Random small networks against a plain NetworkX reference.

    python fuzz.py SEED CASES
"""
import sys
import networkx as nx
import numpy as np
import baselines
import candidate


def reference(inp):
    nodes, u, v, sources, failed = inp
    cut = np.zeros(nodes, np.int64)
    for row in failed:
        G = nx.MultiGraph()
        G.add_nodes_from(range(nodes))
        G.add_edges_from((int(a), int(b)) for a, b, f in zip(u, v, row) if not f)
        reached = set()
        for s in sources:
            reached |= nx.node_connected_component(G, int(s))
        cut += [x not in reached for x in range(nodes)]
    return cut


r = np.random.default_rng(int(sys.argv[1]))
cases = int(sys.argv[2])
solvers = {'candidate': candidate.solve, **{
    k: getattr(baselines, k) for k in
    ('networkx_search', 'scipy_batched', 'union_find', 'spanning_forest')}}
bad = dict.fromkeys(solvers, 0)
for _ in range(cases):
    nodes, m = int(r.integers(1, 13)), int(r.integers(0, 25))
    n = int(r.choice([0, 1, 2, 63, 64, 65, 70, 130]))
    inp = (nodes, r.integers(0, nodes, m), r.integers(0, nodes, m),   # self-loops, parallel links
           r.integers(0, nodes, int(r.integers(1, 4))),               # repeated sources
           r.random((n, m)) < r.choice([0, .02, .3, .7, 1]))
    want = reference(inp)
    for name, solve in solvers.items():
        bad[name] += not np.array_equal(solve(inp), want)
print(cases, 'random networks, mismatches:', bad)
