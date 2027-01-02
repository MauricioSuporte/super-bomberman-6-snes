"""Colors of a stage's 8 x 8 tiles in a few palettes of 15 (features/sb1_stages.py, World 3's stages from 3-3 on).

fit(units, weights, n): units = a tile's colors (BGR15, -1 = see-through; an animated tile: its pixels in every picture); k-means
over the tiles, each palette's 15 colors chosen so that dropping a color costs least (its pixels x the distance to the nearest
color kept x the tile's weight): what the players look at (the middle of the field, the cores, the soft blocks) has more weight
than the scenery round it.
"""
import numpy as np

CHAN = np.array([3.0, 4.0, 2.0])       # (red, green, blue: how much a difference shows)


def rgb(c):
    c = np.asarray(c)
    return np.stack([c & 31, c >> 5 & 31, c >> 10 & 31], -1).astype(float)


def dist(cols):
    a = rgb(cols)
    return (((a[:, None] - a[None]) ** 2) * CHAN).sum(2)


def reduce_(h, d, cap):
    """Indices of the `cap` colors kept of histogram h."""
    keep = [int(i) for i in np.nonzero(h)[0]]
    while len(keep) > cap:
        sub = d[:, keep]
        order = np.argsort(sub, axis=1)
        first, second = order[:, 0], order[:, 1]
        r = np.arange(len(h))
        loss = h * (sub[r, second] - sub[r, first])
        cost = np.bincount(first, weights=loss, minlength=len(keep))
        del keep[int(cost.argmin())]
    return keep


def fit(units, weights, n, cap=15, tries=60, rounds=10, seed=3):
    """-> (palettes: lists of BGR15, the palette of each unit, error per weighted pixel)."""
    cols = np.unique(np.concatenate([u[u >= 0].reshape(-1) for u in units]))
    at = {int(c): i for i, c in enumerate(cols)}
    H = np.zeros((len(units), len(cols)))
    for k, (u, w) in enumerate(zip(units, weights)):
        v, c = np.unique(u[u >= 0], return_counts=True)
        if len(v):
            H[k, [at[int(x)] for x in v]] = w * (64 * c / c.sum()) ** 0.8
    d = dist(cols)
    # the same colors in many tiles: one row
    rows, inv = np.unique((H > 0).astype(np.uint8), axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    G = np.zeros((len(rows), len(cols)))
    np.add.at(G, inv, H)
    rng = np.random.RandomState(seed)
    best = None
    for t in range(tries):
        pals = [[int(i) for i in np.nonzero(rows[k])[0]][:cap] for k in
                rng.choice(len(rows), n, replace=len(rows) < n, p=G.sum(1) / G.sum())]
        last = None
        for _ in range(rounds):
            err = np.stack([(G * d[:, p].min(1)).sum(1) for p in pals], 1)
            where = err.argmin(1)
            total = err.min(1).sum()
            if last is not None and total >= last - 1e-9:
                break
            last = total
            for p in range(n):
                h = G[where == p].sum(0)
                if h.any():
                    pals[p] = reduce_(h, d, cap)
                else:                               # an empty one: the worst tiles' colors
                    k = int(err.min(1).argmax())
                    pals[p] = reduce_(G[k], d, cap)
        if best is None or total < best[0]:
            best = (total, pals, where)
    total, pals, where = best
    return [[int(cols[i]) for i in p] for p in pals], [int(where[i]) for i in inv], total / H.sum()


def near(pal):
    """A function giving the palette's color closest to a BGR15 one."""
    a, memo = rgb(pal), {}

    def f(c):
        c = int(c)
        if c not in memo:
            memo[c] = pal[int((((a - rgb(c)) ** 2) * CHAN).sum(1).argmin())]
        return memo[c]
    return f
