"""Inputs for the damage-scenario example.

make_input(n, seed) returns (nodes, u, v, sources, failed): a street-like
pipe network of 2,500 nodes (a 50 x 50 grid thinned to a spanning tree plus
30% of the other links), three source nodes, and n damage scenarios. Row s of
the boolean array `failed` marks the links that fail in scenario s; each
fails independently with probability 0.02.

The functions after it make the networks used to find the limits.
"""
import functools
import numpy as np


def network(side, seed, loops=0.3):
    r = np.random.default_rng(seed)
    idx = np.arange(side * side).reshape(side, side)
    u = np.concatenate([idx[:, :-1].ravel(), idx[:-1, :].ravel()])
    v = np.concatenate([idx[:, 1:].ravel(), idx[1:, :].ravel()])
    order = r.permutation(len(u))
    parent = list(range(side * side))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    keep = np.zeros(len(u), dtype=bool)
    for e in order:
        a, b = find(u[e]), find(v[e])
        if a != b:
            parent[a] = b
            keep[e] = True
        elif r.random() < loops:
            keep[e] = True
    return side * side, u[keep], v[keep], r.choice(side * side, 3, replace=False)


def make_input(n, seed, side=50, p=0.02, loops=0.3):
    nodes, u, v, sources = network(side, seed, loops)
    failed = np.random.default_rng(seed + 1).random((n, len(u))) < p
    return nodes, u, v, sources, failed


# Boundary networks, fixed before the candidate was written

def nodes_900(n, seed): return make_input(n, seed, side=30)
def nodes_10000(n, seed): return make_input(n, seed, side=100)
def fail_0_1pct(n, seed): return make_input(n, seed, p=0.001)
def fail_10pct(n, seed): return make_input(n, seed, p=0.1)
def fail_30pct(n, seed): return make_input(n, seed, p=0.3)
def tree(n, seed): return make_input(n, seed, loops=0.0)
def full_grid(n, seed): return make_input(n, seed, loops=1.0)


def chain(n, seed):
    m = 2500
    failed = np.random.default_rng(seed).random((n, m - 1)) < 0.02
    return m, np.arange(m - 1), np.arange(1, m), np.array([0]), failed


# Networks the independent reviewer built to make the shared search lose

def dense(n, seed, nodes=600, degree=80):
    """A random network where the average node has 80 links."""
    r = np.random.default_rng(seed)
    m = nodes * degree // 2
    u, v = r.integers(0, nodes, m), r.integers(0, nodes, m)
    return nodes, u, v, np.array([0, 1, 2]), np.random.default_rng(seed + 1).random((n, m)) < 0.02


def detours(n, seed, nodes=2500, band=4):
    """Ten short links in series, each with a detour of 2, 3, 5, ... 513 links.
    Only the short links fail, half the time, so scenarios reach the band of
    nodes behind them at many different distances."""
    u, v, short, a, new = [], [], [], 0, 1
    for length in [2 ** i + 1 for i in range(10)]:
        last = a
        for _ in range(length - 1):
            u.append(last)
            v.append(new)
            last, new = new, new + 1
        u += [last, a]
        v += [new, new]
        short.append(len(u) - 1)
        a, new = new, new + 1
    ids = [a] + list(range(new, nodes))
    for i in range(len(ids)):
        for j in range(i + 1, min(i + 1 + band, len(ids))):
            u.append(ids[i])
            v.append(ids[j])
    failed = np.zeros((n, len(u)), dtype=bool)
    failed[:, short] = np.random.default_rng(seed).random((n, len(short))) < 0.5
    return nodes, np.array(u), np.array(v), np.array([0]), failed


@functools.lru_cache
def _net6():
    import wntr                       # pip install wntr; only needed for this input
    wn = wntr.network.WaterNetworkModel('Net6')
    i = {name: k for k, name in enumerate(wn.node_name_list)}
    links = [wn.get_link(x) for x in wn.link_name_list]
    return (len(i), np.array([i[x.start_node_name] for x in links]),
            np.array([i[x.end_node_name] for x in links]),
            np.array([i[x] for x in wn.reservoir_name_list + wn.tank_name_list]))


def net6(n, seed):
    """A real layout: EPANET's Net6 example, 3,356 nodes and 3,892 links."""
    nodes, u, v, sources = _net6()
    return nodes, u, v, sources, np.random.default_rng(seed).random((n, len(u))) < 0.02
