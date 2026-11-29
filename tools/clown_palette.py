#!/usr/bin/env python3
"""Searches the color order of 1-7's clown (sb1_enemies.CLOWN_SLOTS) that stores its tiles in the fewest bytes.

    python tools/clown_palette.py [seeds] [steps]

A tile whose colors leave one or two bitplanes the same on every pixel is stored without them (clown_formats in
tools/sb6/features/sb1_enemies.py), so where each color sits in the two BG palettes decides the size; a color may
sit in both, or twice in one. Simulated annealing over the 30 entries (the last one of the first palette stays
the silhouettes' white). Prints the list to paste; only needed again when sb1_2-8_clown_frames.png changes (the
build checks that the list has every color and draws every tile exactly).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb6.features import sb1_enemies as en   # noqa: E402


def main():
    seeds = range(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 40000
    tiles = list(dict.fromkeys(t for p in en.clown_halves()[0] for t in p.values()))
    cols = sorted({k for t in tiles for k in t if k})
    cid = {k: i for i, k in enumerate(cols)}
    masks = {}
    for t in tiles:
        m = (sum(1 << cid[k] for k in set(t) if k), 0 in t)
        masks[m] = masks.get(m, 0) + 1
    masks = list(masks.items())
    groups = [(8 * len(en.KEPT[f]), [i for i in range(16) if all((i >> pl & 1) == v for pl, v in en.CONST[f].items())])
              for f in range(len(en.CONST))]
    groups.sort()

    def cost(slots):
        sets = []
        for pal in slots:
            for size, idx in groups:
                m = 0
                for i in idx:
                    if i and pal[i - 1] >= 0:
                        m |= 1 << pal[i - 1]
                sets.append((size, m, 0 in idx))
        sets.sort(key=lambda s: s[0])
        total = 0
        for (m, clear), n in masks:
            for size, g, z in sets:
                if not m & ~g and (z or not clear):
                    total += size * n
                    break
            else:
                total += 2000 * n
        return total

    best = None
    for seed in seeds:
        rnd = random.Random(seed)
        cur = [[rnd.randrange(len(cols)) for _ in range(15)], [rnd.randrange(len(cols)) for _ in range(15)]]
        cur[0][14] = -1
        now, temp = cost(cur), 400.0
        for _ in range(steps):
            q = [cur[0][:], cur[1][:]]
            r = rnd.random()
            spots = [(0, i) for i in range(14)] + [(1, i) for i in range(15)]
            (a, i), (b, j) = rnd.sample(spots, 2)
            if r < 0.6:
                q[a][i], q[b][j] = q[b][j], q[a][i]
            else:
                q[a][i] = rnd.randrange(len(cols))
            v = cost(q)
            if v <= now or rnd.random() < math.exp((now - v) / temp):
                cur, now = q, v
                if best is None or v < best[0]:
                    best = (v, [p[:] for p in cur])
            temp = max(2.0, temp * (1 - 8.0 / steps))
        print(f"seed {seed}: {now} (best {best[0]}, {32 * len(tiles)} raw)", flush=True)
    white = (en._bgr((248, 248, 248)),) * 2
    for pal in best[1]:
        print("    [" + ", ".join("(0x%04X, 0x%04X)" % (cols[c] if c >= 0 else white) for c in pal) + "],")


if __name__ == "__main__":
    main()
