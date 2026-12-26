#!/usr/bin/env python3
"""3-8's boss, SB6 Unity's Freezer Venus (Sprites/Bosses/FreezerVenus/FreezerVenus.png), drawn as 2-7's Sun Mask (the
clown's engine, !CKIND = 2: asm/sb1_enemies.asm, features/sunmask.py venus_bg()):

assets/enemies/sb6_venus.png: 8 pictures of 96 x 96, each frame's bottom centre at (CX, BOTTOM), in the Sun Mask's picture
order (the engine's PWALK, PHURT, PWINK, PKISS, PANGRY, PCLOSED numbers):

    0 Opening3 (idle)       1 Hurt0              2 DollCast4 (the ice fan)   3 Cast4 (the tornado)
    4 Cast0 (tornado cast)  5 DollCast2 (ice cast)  6 Opening1 (its intro)  7 Closed0

assets/enemies/sb6_venus_fx.png: its OBJ effects in the Sun Mask's cells (tools/sun_assets.py), 16 x 16:

    0-3   the ice (Ice, its 16 lower lines)
    4-8   the death explosions (the clown's)
    9-10  the tornado's lower halves (Tornado0, Tornado2; 16 of its 20 columns)
    11    the tornado gone (Tornado5's lower half)
    12-13 the tornado's upper halves
    14-15 the walking invocations

    python tools/venus_assets.py [UNITY_ASSETS]
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_tilemap as ut      # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
UNITY = os.path.join(os.path.expanduser("~"), "source", "repos", "Super-Bomberman-6-Unity", "Assets")
OUT = os.path.join(ROOT, "assets", "enemies")
FACES = ["Opening3", "Hurt0", "DollCast4", "Cast4", "Cast0", "DollCast2", "Opening1", "Closed0"]
SIZE, CX, BOTTOM = 96, 48, 88


def _crop(img, rect):
    x, y, w, h = rect
    H = img.size[1]
    return img.crop((x, H - y - h, x + w, H - y))


def _merge(a, n=15):
    opaque = a[:, :, 3] > 0
    cols = {}
    for p in a[opaque]:
        c = tuple(int(v) >> 3 for v in p[:3])
        cols[c] = cols.get(c, 0) + 1
    merged = []
    while len(cols) > n:
        c = min(cols, key=cols.get)
        k = cols.pop(c)
        t = min(cols, key=lambda d: sum((x - y) ** 2 for x, y in zip(c, d)))
        cols[t] += k
        merged.append((c, t))
        sel = np.all((a[:, :, :3] >> 3) == np.array(c), axis=2) & opaque
        a[sel, :3] = np.array(t) << 3 | np.array(t) >> 2
    a[~opaque] = 0
    return a, len(cols), merged


def build(unity=UNITY):
    png = os.path.join(unity, "Sprites", "Bosses", "FreezerVenus", "FreezerVenus.png")
    rects = ut.sprite_rects(png)
    img = Image.open(png).convert("RGBA")
    out = Image.new("RGBA", (SIZE * len(FACES), SIZE), (0, 0, 0, 0))
    for k, name in enumerate(FACES):
        fr = _crop(img, rects[name][1])
        out.paste(fr, (SIZE * k + CX - fr.size[0] // 2, BOTTOM - fr.size[1]))
    a, n, merged = _merge(np.array(out), 30)
    Image.fromarray(a).save(os.path.join(OUT, "sb6_venus.png"))
    print(f"assets/enemies/sb6_venus.png ({n} colors; merged {merged})")
    qpath = os.path.join(os.path.dirname(png), "QueenOyobee.png")
    queen = Image.open(qpath).convert("RGBA")
    qrect = ut.sprite_rects(qpath)
    qsheet = Image.new("RGBA", out.size)
    for i, frame in enumerate(("Idle0", "Hurt0", "Scepter4", "Crownless0", "Scepter0", "Scepter1", "Idle1", "Idle2")):
        pic = _crop(queen, qrect[frame][1])
        if frame.startswith("Scepter"):
            body = _crop(queen, qrect["Idle0"][1])
            pic.thumbnail((23, 45), Image.Resampling.NEAREST)
            body.alpha_composite(pic, (0, 12 if i == 4 else 22))
            pic = body
        pic.thumbnail((52, 65), Image.Resampling.NEAREST)
        qsheet.paste(pic, (SIZE*i + CX - pic.width//2, BOTTOM - pic.height))
    Image.fromarray(_merge(np.array(qsheet))[0]).save(os.path.join(OUT, "sb6_queen.png"))
    clown = Image.open(os.path.join(OUT, "sb1_2-8_fx.png")).convert("RGBA")
    fx = Image.new("RGBA", (16 * 16, 16), (0, 0, 0, 0))
    ice = _crop(img, rects["Ice"][1])
    for c in range(4):
        fx.paste(ice.crop((0, 1, 16, 17)), (16 * c, 0))
    crown = _crop(queen, qrect["Crown0"][1]).resize((16, 16), Image.Resampling.NEAREST)
    fx.paste(crown, (48, 0))
    for c in range(5):
        fx.paste(clown.crop((16 * (4 + c), 0, 16 * (5 + c), 16)), (16 * (4 + c), 0))
    for cell, name, half in ((9, "Tornado0", 1), (10, "Tornado2", 1), (11, "Tornado5", 1), (12, "Tornado0", 0), (13, "Tornado2", 0)):
        t = _crop(img, rects[name][1])
        fx.paste(t.crop((2, 16 * half, 18, 16 * half + 16)), (16 * cell, 0))
    summons = os.path.join(os.path.dirname(png), "FreezeVenusInvocation.png")
    dolls = Image.open(summons).convert("RGBA")
    cuts = ut.sprite_rects(summons)
    for i in range(2):
        doll = _crop(dolls, cuts[f"Invocation_{i+1}"][1])
        doll = doll.crop(doll.getbbox())
        doll.thumbnail((16, 16), Image.Resampling.NEAREST)
        fx.paste(doll, (16 * (14 + i) + (16 - doll.width) // 2, 16 - doll.height))
    a, n, merged = _merge(np.array(fx))
    Image.fromarray(a).save(os.path.join(OUT, "sb6_venus_fx.png"))
    print(f"assets/enemies/sb6_venus_fx.png ({n} colors; merged {merged})")


if __name__ == "__main__":
    build(*sys.argv[1:])
