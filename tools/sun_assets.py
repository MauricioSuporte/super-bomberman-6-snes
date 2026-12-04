#!/usr/bin/env python3
"""2-7's boss, SB6 Unity's Sun Mask (Sprites/Bosses/SunMask): assets/enemies/sb6_sunmask.png (its 7 faces, 96 x 96 each,
as Unity's SunMask.png: walking, damaged, wink, kiss, angry x 3) and assets/enemies/sb6_sun_fx.png, its OBJ effects laid out
as 1-7's clown's (assets/enemies/sb1_2-8_fx.png; features/sb1_enemies.py _kind_fx, asm/sb1_enemies.asm clown_oam), 16 x 16
cells:

    0-3   the wink's star (SunkMaskAssets_4..7: the star projectile's frames)
    4-8   the death explosions (the clown's cells 4-8: quarter explosions, flipped into 32 x 32)
    9-11  the kiss's heart (SunkMaskAssets_9, _10, _13: whole, smaller, breaking)
    12-14 the eyes (SunkMaskAssets_0 diagonal, _1 side, _2 up / down; flipped as Unity's eye children)
    15    the hurt eye (SunkMaskAssets_3, Unity's Damaged eye)

in 15 colors at most (the closest ones merged, listed).

    python tools/sun_assets.py [UNITY_ASSETS]
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
UNITY = os.path.join(os.path.expanduser("~"), "source", "repos", "Super-Bomberman-6-Unity", "Assets")
OUT = os.path.join(ROOT, "assets", "enemies")
# SunkMaskAssets sprites: name -> (x, y) of its 16 x 16 rect in the picture (Unity's y from the bottom of the 48-line sheet)
RECTS = {0: (0, 32), 1: (16, 32), 2: (32, 32), 3: (48, 32), 4: (0, 16), 5: (16, 16), 6: (32, 16), 7: (48, 16),
         9: (0, 0), 10: (16, 0), 13: (64, 0)}
CELLS = [("asset", 4), ("asset", 5), ("asset", 6), ("asset", 7),
         ("clown", 4), ("clown", 5), ("clown", 6), ("clown", 7), ("clown", 8),
         ("asset", 9), ("asset", 10), ("asset", 13),
         ("asset", 0), ("asset", 1), ("asset", 2), ("asset", 3)]


def _rgb5(c):
    return tuple(int(v) >> 3 for v in c)


def build(unity=UNITY):
    sm = Image.open(os.path.join(unity, "Sprites", "Bosses", "SunMask", "SunMask.png")).convert("RGBA")
    os.makedirs(OUT, exist_ok=True)
    sm.save(os.path.join(OUT, "sb6_sunmask.png"))
    assets = Image.open(os.path.join(unity, "Sprites", "Bosses", "SunMask", "SunkMaskAssets.png")).convert("RGBA")
    clown = Image.open(os.path.join(OUT, "sb1_2-8_fx.png")).convert("RGBA")
    h = assets.size[1]
    out = Image.new("RGBA", (16 * len(CELLS), 16), (0, 0, 0, 0))
    for k, (src, n) in enumerate(CELLS):
        if src == "asset":
            x, y = RECTS[n]
            cell = assets.crop((x, h - y - 16, x + 16, h - y))
        else:
            cell = clown.crop((16 * n, 0, 16 * n + 16, 16))
        out.paste(cell, (16 * k, 0))
    a = np.array(out)
    opaque = a[:, :, 3] > 0
    cols = {}
    for p in a[opaque]:
        c = _rgb5(p[:3])
        cols[c] = cols.get(c, 0) + 1
    merged = []
    while len(cols) > 15:           # the least used color into its closest
        c = min(cols, key=cols.get)
        n = cols.pop(c)
        t = min(cols, key=lambda d: sum((x - y) ** 2 for x, y in zip(c, d)))
        cols[t] += n
        merged.append((c, t))
        sel = np.all((a[:, :, :3] >> 3) == np.array(c), axis=2) & opaque
        a[sel, :3] = np.array(t) << 3 | np.array(t) >> 2
    a[~opaque] = 0
    Image.fromarray(a).save(os.path.join(OUT, "sb6_sun_fx.png"))
    print(f"assets/enemies/sb6_sunmask.png, sb6_sun_fx.png ({len(cols)} colors; merged {merged})")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else UNITY)
