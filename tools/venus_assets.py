#!/usr/bin/env python3
"""3-8's boss, SB6 Unity's Freezer Venus and her second form Queen Oyobee (Sprites/Bosses/FreezerVenus), cut for
features/venus.py / asm/venus.asm. Everything at Unity's own size (16 PPU = 1 pixel), nothing scaled.

assets/enemies/sb6_venus.png: PICS, 96 x 96 each; the body's pivot column at VX, her ground point (Unity: 1.75 units under
her pivot) on line VGROUND.
assets/enemies/sb6_queen.png: QPICS, 96 x 96 each (QX, QGROUND): body + worn crown + scepter at Unity's offsets.
assets/enemies/sb6_venus_fx.png: the 16 cells (16 x 16) of her OBJ sheet: ice at 0 / 90 degrees, tornado, summon effect.
assets/enemies/sb6_venus_sets.png: a row of 24 cells per set (SETS) sent into her three other OBJ pages when needed:
the Pretty Bomber + shadow (the entrance), invocations, the queen's snow / crown, the death's explosions.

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
SIZE = 96
VX, VGROUND = 48, 84
QX, QGROUND = 40, 96
PICS = (["Closed0", "Closed1", "Closed2"] + [f"Opening{i}" for i in range(5)] + [f"Cast{i}" for i in range(5)] + ["Hurt0", "Hurt1"] +
        ["SummonCast_1", "SummonCast2"] + [f"DollCast{i}" for i in range(5)])
# (body, crown worn, scepter: frame, x, up from her pivot, flip x, flip y)
REST = ("Scepter0", 22, 4, 0, 0)
QPICS = ([(f"Idle{i}", 1, REST) for i in range(4)] + [(f"Crownless{i}", 0, REST) for i in range(2)] +
         [("Idle0", 1, s) for s in (("Scepter0", 18, 4, 0, 0), ("Scepter1", 18, 4, 0, 0), ("Scepter3", 18, 4, 0, 0),
                                    ("Scepter3", 18, 4, 1, 1), ("Scepter4", 18, 4, 0, 0), ("Scepter4", 18, 4, 1, 0),
                                    ("Scepter1", 18, 12, 0, 0))] +
         [("Hurt1", 1, None), ("transform", 0, None)])
SET_ROWS = ("intro", "dolls", "queen", "death")
CELLS = 24


def _sheet(unity, name):
    path = os.path.join(unity, "Sprites", "Bosses", "FreezerVenus", name + ".png")
    rects, img = ut.sprite_rects(path), Image.open(path).convert("RGBA")

    def get(n):
        x, y, w, h = rects[n][1]
        im = np.array(img.crop((x, img.height - y - h, x + w, img.height - y)))
        im[im[:, :, 3] < 128] = 0
        im[im[:, :, 3] > 0, 3] = 255
        return Image.fromarray(im)
    return get


def _cell(im, x, y, w=16, h=16):
    c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    c.paste(im.crop((x, y, x + w, y + h)), (0, 0))
    return c


def merge(a, n, keep=()):
    """At most n colors (5-bit), the least used ones into their nearest; `keep` never goes."""
    a = np.array(a)
    op = a[:, :, 3] > 0
    five = a[:, :, :3] >> 3
    cols = {}
    for p in five[op]:
        cols[tuple(int(v) for v in p)] = cols.get(tuple(int(v) for v in p), 0) + 1
    to = {}
    while len(cols) > n:
        c = min((c for c in cols if c not in keep), key=lambda c: cols[c] * min(
            sum((x - y) ** 2 for x, y in zip(c, d)) for d in cols if d != c))
        k = cols.pop(c)
        t = min(cols, key=lambda d: sum((x - y) ** 2 for x, y in zip(c, d)))
        cols[t] += k
        to = {s: (t if d == c else d) for s, d in to.items()}
        to[c] = t
    for c, t in to.items():
        sel = np.all(five == np.array(c), axis=2) & op
        a[sel, :3] = np.array(t) << 3
    for c in cols:
        sel = np.all(five == np.array(c), axis=2) & op
        a[sel, :3] = np.array(c) << 3
    a[~op] = 0
    return a, sorted(cols), to


def _save(arr, name):
    Image.fromarray(arr).save(os.path.join(OUT, name))


def venus(unity):
    get = _sheet(unity, "FreezerVenus")
    out = Image.new("RGBA", (SIZE * len(PICS), SIZE), (0, 0, 0, 0))
    for k, name in enumerate(PICS):
        fr = get(name)
        # Unity's pivots: .5 (Closed / Opening) or .4923 of 66 lines: the same line, half the height
        up = fr.height // 2 + (fr.height == 66)
        out.alpha_composite(fr, (SIZE * k + VX - fr.width // 2, VGROUND - 28 - up + (fr.height == 66)))
    a, cols, to = merge(out, 30)
    _save(a, "sb6_venus.png")
    print(f"sb6_venus.png: {len(PICS)} pictures, {len(cols)} colors, merged {len(to)}")


def queen(unity):
    get = _sheet(unity, "QueenOyobee")
    out = Image.new("RGBA", (SIZE * len(QPICS), SIZE), (0, 0, 0, 0))
    for k, (body, crown, sc) in enumerate(QPICS):
        pic = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        if body == "transform":                                  # (FreezerVenusTransform: Venus' own place, pivot (0, 0) -> centred)
            fr = _sheet(unity, "FreezerVenusTransform")("FreezerVenusTransform_0")
            pic.alpha_composite(fr, (QX - fr.width // 2, QGROUND + 4 - fr.height - 4))
        else:
            fr = get(body)
            pic.alpha_composite(fr, (QX - 32, QGROUND - fr.height))
        if crown:
            pic.alpha_composite(get("Crown0"), (QX - 16, QGROUND - 28 - 50 - 17))
        if sc:
            name, x, up, fx, fy = sc
            s = get(name)
            if fx:
                s = s.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if fy:
                s = s.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            pic.alpha_composite(s, (QX + x - s.width // 2, QGROUND - 28 - up - s.height // 2))
        out.paste(pic, (SIZE * k, 0))
    a, cols, to = merge(out, 24)
    _save(a, "sb6_queen.png")
    print(f"sb6_queen.png: {len(QPICS)} pictures, {len(cols)} colors, merged {len(to)}")


def _bluish(im):
    """The tornado that kills: Unity's two grays (lost on 3-8's gray and white floor) in two blues; its harmless trail stays gray."""
    a = np.array(im)
    for old, new in ((0xC0, (0x88, 0xA8, 0xE0)), (0x70, (0x28, 0x40, 0x80))):
        a[(a[..., :3] == old).all(axis=2) & (a[..., 3] > 0), :3] = new
    return Image.fromarray(a)


def effects(unity):
    get = _sheet(unity, "FreezerVenus")
    ice = _cell(get("Ice"), 0, 1)
    cells = [ice, ice.transpose(Image.Transpose.ROTATE_90)]
    for n, x in ((3, 2), (4, 1), (5, 3)):                        # the flying tornado: 16 of its 20 columns (its own pixels: 16-17)
        cells += [_bluish(_cell(get(f"Tornado{n}"), x, 0)), _bluish(_cell(get(f"Tornado{n}"), x, 16))]
    cells += [_cell(get("Tornado0"), 5, 16), _cell(get("Tornado1"), 1, 14), _cell(get("Tornado2"), 2, 14)]
    small = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    small.paste(get("Summon_1"), (4, 4))
    summon = [small] + [get(f"Summon_{i}") for i in range(2, 6)]
    cells += summon
    fx = Image.new("RGBA", (16 * 16, 16), (0, 0, 0, 0))
    for c, im in enumerate(cells):
        fx.paste(im, (16 * c, 0))
    a, cols, to = merge(fx, 15)
    _save(a, "sb6_venus_fx.png")
    print(f"sb6_venus_fx.png: {len(cols)} colors, merged {len(to)}")
    s = a[:, 16 * 11:]
    return a, sorted({tuple(int(v) >> 3 for v in p[:3]) for p in s[s[:, :, 3] > 0]})


def sets(unity, fx, summon):
    rows = {n: [None] * CELLS for n in SET_ROWS}
    # the entrance: Pretty Bomber's death pose (4 cells TL TR BL BR), her shadow growing (left halves, mirrored)
    pretty = ut.sprite(os.path.join(unity, "Sprites", "Bombers", "PrettyBomber", "PrettyBomber.png"), "PrettyBomber_18").convert("RGBA")
    big = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    big.paste(pretty, (16 - pretty.width // 2, 16 - pretty.height // 2))
    rows["intro"][:4] = [_cell(big, 16 * (i & 1), 16 * (i >> 1)) for i in range(4)]
    dark = min((p for p in big.getdata() if p[3] > 127), key=lambda p: sum(p[:3]))
    shadow = _sheet(unity, "FreezerVenus")("Shadow")
    for i, k in enumerate((0.25, 0.5, 0.75, 1.0)):
        w, h = max(2, round(34 * k)) & ~1, max(2, round(16 * k))
        s = np.array(shadow.resize((w, h), Image.Resampling.NEAREST))
        s[s[:, :, 3] > 127] = dark
        s[s[:, :, 3] < 128] = 0
        c = Image.new("RGBA", (34, 16), (0, 0, 0, 0))
        c.paste(Image.fromarray(s), (17 - w // 2, 8 - h // 2))
        rows["intro"][4 + i] = _cell(c, 1, 0)
    # invocations: 1-9 (16 x 32: upper, lower cell), 10 / 11's sparks (left half; the right one mirrored), 12, the enemy's puff
    inv = _sheet(unity, "FreezeVenusInvocation")
    cells, names = [], {}

    def add(key, im):
        raw = np.array(im).tobytes()
        for i, c in enumerate(cells):
            if np.array(c).tobytes() == raw:
                names[key] = i
                return
        names[key] = len(cells)
        cells.append(im)
    for n in range(1, 10):
        fr = inv(f"Invocation_{n}")
        add(f"{n}U", _cell(fr, 0, 0))
        add(f"{n}L", _cell(fr, 0, 16))
    fr = inv("Invocation_12")
    add("12U", _cell(fr, 8, 0))
    add("12L", _cell(fr, 8, 16))
    for n in (10, 11):
        c = _cell(inv(f"Invocation_{n}"), 0, 16)
        c.paste((0, 0, 0, 0), (8, 0, 16, 16))
        add(f"{n}S", c)
    die = os.path.join(unity, "Sprites", "Enemies", "SmallEnemiesDie.png")
    for n in (0, 1, 2, 3, 4, 6):
        d = ut.sprite(die, f"SmallEnemiesDie_{n}").convert("RGBA")
        c = Image.new("RGBA", (16, 18), (0, 0, 0, 0))
        c.paste(d, (8 - d.width // 2, 18 - d.height))
        add(f"die{n}", _cell(c, 0, 1))
    print("dolls:", names)
    if len(cells) > CELLS:
        raise SystemExit(f"the invocations take {len(cells)} cells ({CELLS})")
    rows["dolls"][:len(cells)] = cells
    q = _sheet(unity, "QueenOyobee")
    for i in range(2):                                           # the snow: 32 x 32 (TL TR BL BR)
        s = q(f"Snow{i}")
        rows["queen"][4 * i:4 * i + 4] = [_cell(s, 16 * (j & 1), 16 * (j >> 1)) for j in range(4)]
    for i in range(3):                                           # the crown: 32 of its 33 x 34
        s = q(f"Crown{i}")
        rows["queen"][8 + 4 * i:12 + 4 * i] = [_cell(s, 1 + 16 * (j & 1), 1 + 16 * (j >> 1)) for j in range(4)]
    for i in range(4):                                           # the snow's end
        s = q(f"Snow{i + 2}")
        c = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        c.paste(s, (8 - s.width // 2, 8 - s.height // 2))
        rows["queen"][20 + i] = c
    ex = _sheet(unity, "Freeze Venus Explosion")
    n = 0
    for i in range(10):
        e = ex(f"Freeze Venus Explosion_{i}")
        if i in (2, 3, 4, 5):                                    # 32 x 32, symmetric: its upper left quarter
            rows["death"][n] = _cell(e, 0, 0)
            n += 1
        elif i < 8:                                              # 16 x 16 in the middle
            rows["death"][n] = _cell(e, 8, 8)
            n += 1
        else:                                                    # two halves, 32 x 16
            rows["death"][n:n + 2] = [_cell(e, 0, 9 + (i - 8) * 3), _cell(e, 16, 9 + (i - 8) * 3)]
            n += 2
    out = np.zeros((16 * len(SET_ROWS), 16 * CELLS, 4), np.uint8)
    for r, name in enumerate(SET_ROWS):
        im = Image.new("RGBA", (16 * CELLS, 16), (0, 0, 0, 0))
        for c, cell in enumerate(rows[name]):
            if cell is not None:
                im.paste(cell, (16 * c, 0))
        room = 15 - (len(summon) if name == "dolls" else 0)
        a, cols, to = merge(im, room)
        out[16 * r:16 * r + 16] = a
        print(f"  set {name}: {sum(c is not None for c in rows[name])} cells, {len(cols)} colors, merged {len(to)}")
    _save(out, "sb6_venus_sets.png")


def build(unity=UNITY):
    venus(unity)
    queen(unity)
    fx, summon = effects(unity)
    sets(unity, fx, summon)


if __name__ == "__main__":
    build(*sys.argv[1:])
