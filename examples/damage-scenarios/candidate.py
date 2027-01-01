"""Count, for every node, the scenarios in which no source can be reached:
one search for 4,096 scenarios at a time instead of one search per scenario.

Bit s of a node's bitset says whether the node is reached in scenario s, and
bit s of a link's bitset says whether the link survives it. Following a link
is then one AND over the whole block. A node goes back in the queue only when
new scenarios reach it, and passes on only those.
"""
import numpy as np
from numba import njit

WORDS = 64                       # 64 x 64 = 4,096 scenarios per block


@njit
def _pack(failed, alive):
    """alive[e] = bitset of the scenarios (rows of failed) that link e survives."""
    n, links = failed.shape
    alive[:] = 0
    word = np.empty(links, dtype=np.uint64)
    for w in range((n + 63) // 64):
        word[:] = 0
        for s in range(64 * w, min(64 * w + 64, n)):
            shift = np.uint64(s - 64 * w)
            row = failed[s]
            for e in range(links):
                word[e] |= np.uint64(not row[e]) << shift
        for e in range(links):
            alive[e, w] = word[e]


@njit
def _search(start, nbr, link, sources, alive, n, reach, new, cut):
    nodes, words = reach.shape
    reach[:] = 0
    new[:] = 0
    queue = np.empty(nodes, dtype=np.int64)       # ring buffer, each node at most once
    waiting = np.zeros(nodes, dtype=np.bool_)
    passing = np.empty(words, dtype=np.uint64)
    head = size = 0
    for x in sources:
        for s in range(n):
            reach[x, s >> 6] |= np.uint64(1) << np.uint64(s & 63)
        new[x] = reach[x]
        queue[size] = x
        waiting[x] = True
        size += 1
    while size:
        a = queue[head]
        head = head + 1 if head + 1 < nodes else 0
        size -= 1
        waiting[a] = False
        passing[:] = new[a]
        new[a] = 0
        for j in range(start[a], start[a + 1]):
            b, e = nbr[j], link[j]
            grew = np.uint64(0)
            for w in range(words):
                x = passing[w] & alive[e, w] & ~reach[b, w]
                reach[b, w] |= x
                new[b, w] |= x
                grew |= x
            if grew and not waiting[b]:
                tail = head + size
                queue[tail if tail < nodes else tail - nodes] = b
                waiting[b] = True
                size += 1
    for x in range(nodes):
        reached = 0
        for w in range(words):
            y = reach[x, w]                       # count the set bits
            y -= (y >> np.uint64(1)) & np.uint64(0x5555555555555555)
            y = (y & np.uint64(0x3333333333333333)) + ((y >> np.uint64(2)) & np.uint64(0x3333333333333333))
            y = (y + (y >> np.uint64(4))) & np.uint64(0x0F0F0F0F0F0F0F0F)
            reached += np.int64((y * np.uint64(0x0101010101010101)) >> np.uint64(56))
        cut[x] += n - reached


def solve(inp):
    nodes, u, v, sources, failed = inp
    u, v = np.asarray(u, dtype=np.int64), np.asarray(v, dtype=np.int64)
    sources = np.unique(np.asarray(sources, dtype=np.int64))
    failed = np.ascontiguousarray(failed, dtype=np.bool_)
    links = len(u)
    a, b = np.concatenate([u, v]), np.concatenate([v, u])
    order = np.argsort(a, kind='stable')
    start = np.zeros(nodes + 1, dtype=np.int64)
    np.cumsum(np.bincount(a, minlength=nodes), out=start[1:])
    nbr, link = b[order], np.tile(np.arange(links), 2)[order]

    words = min(WORDS, (len(failed) + 63) // 64)
    alive = np.empty((links, words), dtype=np.uint64)
    reach = np.empty((nodes, words), dtype=np.uint64)
    new = np.empty((nodes, words), dtype=np.uint64)
    cut = np.zeros(nodes, dtype=np.int64)
    for lo in range(0, len(failed), 64 * WORDS):
        block = failed[lo:lo + 64 * WORDS]
        _pack(block, alive)
        _search(start, nbr, link, sources, alive, len(block), reach, new, cut)
    return cut


# Compile on import, so that no timed call includes it. @njit(cache=True) keeps
# the compiled code on disk between processes.
solve((2, np.array([0]), np.array([1]), np.array([0]), np.zeros((1, 1), dtype=bool)))
