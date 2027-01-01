"""Conventional ways to count the scenarios that cut each node off, one scenario
(or one small batch) at a time. Each function takes the input that gen.py makes
and returns the same array as candidate.py.

spanning_forest needs the C library:
    gcc -O3 -march=native -shared -fPIC forest.c -o libforest.so
"""
import ctypes
import os
import networkx as nx
import numpy as np
from numba import njit
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components

BLOCK = 64


def networkx_search(inp):
    """What most scripts do: remove the failed links, search, put them back."""
    nodes, u, v, sources, failed = inp
    G = nx.MultiGraph()                      # real networks have parallel links
    G.add_nodes_from(range(nodes))
    links = [(a, b, e) for e, (a, b) in enumerate(zip(u.tolist(), v.tolist()))]
    G.add_edges_from(links)
    cut = np.zeros(nodes, dtype=np.int64)
    for row in failed:
        gone = [links[e] for e in np.flatnonzero(row)]
        G.remove_edges_from(gone)
        reached = set()
        for s in sources.tolist():
            if s not in reached:
                reached |= nx.node_connected_component(G, s)
        cut += 1
        cut[list(reached)] -= 1
        G.add_edges_from(gone)
    return cut


def scipy_batched(inp):
    """SciPy on one big graph holding 64 scenarios side by side, so the cost of
    building the matrix is paid once per batch."""
    nodes, u, v, sources, failed = inp
    cut = np.zeros(nodes, dtype=np.int64)
    for lo in range(0, len(failed), BLOCK):
        ok = ~failed[lo:lo + BLOCK]
        k = len(ok)
        s, e = np.nonzero(ok)
        g = coo_array((np.ones(len(s), dtype=np.int8), (u[e] + s * nodes, v[e] + s * nodes)),
                      shape=(k * nodes, k * nodes))
        _, label = connected_components(g, directed=False)
        label = label.reshape(k, nodes)
        good = np.zeros(label.max() + 1, dtype=bool)
        good[label[:, sources]] = True
        cut += (~good[label]).sum(axis=0)
    return cut


@njit
def _union_find(nodes, u, v, sources, failed, cut):
    parent = np.empty(nodes, dtype=np.int32)
    for s in range(failed.shape[0]):
        row = failed[s]
        for x in range(nodes):
            parent[x] = x
        for x in sources:
            parent[x] = sources[0]
        groups = nodes - len(sources) + 1
        for e in range(len(u)):
            if row[e]:
                continue
            a, b = u[e], v[e]
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            while parent[b] != b:
                parent[b] = parent[parent[b]]
                b = parent[b]
            if a != b:
                if a < b:
                    parent[b] = a
                else:
                    parent[a] = b
                groups -= 1
                if groups == 1:
                    break
        if groups == 1:
            continue
        r = sources[0]
        while parent[r] != r:
            r = parent[r]
        for x in range(nodes):
            a = x
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            if a != r:
                cut[x] += 1


def union_find(inp):
    """Compiled: one union-find per scenario over the surviving links."""
    nodes, u, v, sources, failed = inp
    if len(sources) == 0:
        return np.full(nodes, len(failed), dtype=np.int64)
    cut = np.zeros(nodes, dtype=np.int64)
    _union_find(nodes, u.astype(np.int32), v.astype(np.int32),
                np.unique(sources).astype(np.int32), failed, cut)
    return cut


P = lambda a: a.ctypes.data_as(ctypes.c_void_p)
I = ctypes.c_int64


@njit
def _forest_prep(nodes, start, nbr, link, sources, links):
    """BFS tree (shallow subtrees) from the sources, then preorder ids; id 0 = virtual root."""
    par = np.full(nodes, -1, np.int64); plink = np.full(nodes, -1, np.int64)
    seen = np.zeros(nodes, np.bool_); order = np.empty(nodes, np.int64); t = 0
    for x in sources:
        seen[x] = True; order[t] = x; t += 1
    h = 0
    while h < t:
        a = order[h]; h += 1
        for j in range(start[a], start[a+1]):
            b = nbr[j]
            if not seen[b]:
                seen[b] = True; par[b] = a; plink[b] = link[j]; order[t] = b; t += 1
    size = np.ones(nodes, np.int64)
    for i in range(t-1, -1, -1):
        x = order[i]
        if par[x] >= 0: size[par[x]] += size[x]
    idx = np.zeros(nodes, np.int64); nxt = np.zeros(nodes, np.int64); top = 1
    child = np.full(links, -1, np.int32); end = np.zeros(nodes+2, np.int32)
    for i in range(t):
        x = order[i]
        if par[x] < 0: idx[x] = top; top += size[x]
        else:
            p = par[x]; idx[x] = nxt[p]; nxt[p] += size[x]; child[plink[x]] = idx[x]
        nxt[x] = idx[x] + 1; end[idx[x]] = idx[x] + size[x]
    return idx, seen, child, end, t

def spanning_forest(inp):
    """The strongest per-scenario baseline, written by the independent reviewer: a
    fixed spanning forest is cut only at the failed links, and the pieces are
    rejoined through the surviving other links. The loop is in C (forest.c)."""
    lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'libforest.so'))
    nodes, u, v, src, failed = inp
    links = len(u); n = len(failed)
    a, b = np.concatenate([u, v]), np.concatenate([v, u])
    order = np.argsort(a, kind='stable')
    start = np.zeros(nodes + 1, dtype=np.int64)
    np.cumsum(np.bincount(a, minlength=nodes), out=start[1:])
    idx, seen, child, end, t = _forest_prep(nodes, start, b[order], np.tile(np.arange(links), 2)[order], np.unique(src), links)
    ne = np.flatnonzero((child < 0) & seen[u] & (u != v)).astype(np.int32)
    nu, nv = idx[u[ne]].astype(np.int32), idx[v[ne]].astype(np.int32)
    diff = np.zeros(nodes + 2, dtype=np.int64)
    lib.forest(I(nodes + 1), I(links), P(child), P(end), I(len(ne)),
               P(nu), P(nv), P(ne), I(n), P(failed), P(diff))
    cut = np.cumsum(diff)[idx]
    cut[~seen] = n
    return cut


# Compile on import, so that no timed call includes it.
_tiny = (2, np.array([0]), np.array([1]), np.array([0]), np.zeros((1, 1), dtype=bool))
union_find(_tiny)
_forest_prep(2, np.array([0, 1, 2]), np.array([1, 0]), np.array([0, 0]), np.array([0]), 1)
