#!/usr/bin/env python3
"""assets/stages/sb6_3-2_*.png from SB6 Unity's Stage_3-2, its room 1 (Unity cells x -9..7, y 5..-7 = the 17 x 13 picture; SB5
column c = picture column c + 1, row r = Unity y 5 - r; features/sb1_stages.py "sb6_3-2"), its way out (a door, the cells
PEDESTAL) replaced by the Bubble Chip's pedestal, taken from the same scene's room 3 (the owner's call: every World 3 stage ends
with it).

    python tools/unity_stage32.py [UNITY_ASSETS]

_field = lava / volcanoes' picture 0, cores 0; m1..m3 the lava's others (Unity's AnimatedTiles: 0 1 2 3 2 1, 5 a second);
v1, v2 the volcanoes' (0 1 2 1, 8 a second); c1..c5 the cores' (as 3-1's); open = World3GateOpenedSequence done (the ladder);
nocore = the cores gone; roof / roof_open = the Bubble Chip (BG1, with and without its bubble); soft, burn. GRID, RAILS: what
features/world3.py and the cart need (SB5 cells).
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_stage31 as u31  # noqa: E402
import unity_tilemap as ut  # noqa: E402

OUT = u31.OUT
BOX = (-9, -7, 7, 5)
DIR = os.path.join("Sprites", "Tiles", "3-2")
CORES = [(5, 2), (-7, -1)]          # Stage_3-2 room 1's CoreMechanisms (world cells)
PEDESTAL_FROM = [(x, y) for y in (2, 1, 0) for x in (62, 63, 64)]        # room 3's PedestalSB3
PEDESTAL_TO = (-5, 3)               # its top left here: SB5 cells (3..5, 2..4), over the door (pictures' cells 4..6)
SHIFT = (-6, -4)                    # 8 x 8 tiles from 3-1's chip to here (its pedestal: 3 cells right, 2 down)
FLOOR = ("Ground-TrailDarker.png", "Ground-TrailDarker_39")
MERGE = 10


def cell(x, y):
    return x - BOX[0] - 1, BOX[3] - y


def maps_at(unity, frame):
    return ut.tilemaps("Stage_3-2", unity, frame=frame)


def pedestal(maps):
    """{cell: entry} of room 3's pedestal, moved here."""
    ind = maps["Indestructibles"]
    names = {xy: v[1] for xy, v in ind.items() if "Pedestal" in v[1]}
    x0, y1 = min(x for x, _ in names), max(y for _, y in names)
    out = {(x - x0 + PEDESTAL_TO[0], y - y1 + PEDESTAL_TO[1]): ind[(x, y)] for x, y in names}
    if len(out) != 9:
        raise SystemExit(f"the pedestal has {len(out)} cells: {sorted(names.items())}")
    return out


SWAP = {"PedestalSB3_1": "PedestalSB3_4", "PedestalSB3_7": "PedestalSB3_10", "PedestalSB3_13": "PedestalSB3_16"}


def field(unity, lava=0, pots=0, core=0, opened=False):
    base, anim = maps_at(unity, 0), {}
    img = Image.new("RGBA", (16 * 17, 16 * 13), (0, 0, 0, 255))
    lv, pt = maps_at(unity, lava), maps_at(unity, pots)
    floor = next(v for v in base["Ground"].values() if v[1] == FLOOR[1])
    ped = pedestal(base)
    for name in ("Ground", "Indestructibles"):
        cells = {}
        for xy, v in base[name].items():
            if not (BOX[0] <= xy[0] <= BOX[2] and BOX[1] <= xy[1] <= BOX[3]):
                continue
            src = pt if "Vulcano" in v[1] else lv
            cells[xy] = src[name][xy]
        for xy, v in ped.items():
            if name == "Ground":
                cells[xy] = floor
            else:
                png, nm, hf, vf, mat = v
                cells[xy] = (png, SWAP[nm] if opened and nm in SWAP else nm, hf, vf, mat)
        img.alpha_composite(ut.render(cells, BOX))
    if core is not None:
        sheet = Image.open(os.path.join(unity, u31.CORE_PNG)).convert("RGBA")
        spr = sheet.crop((16 * core, 0, 16 * core + 16, 24))
        for x, y in CORES:
            img.alpha_composite(spr, (16 * (x - BOX[0]), 16 * (BOX[3] - y) + 16 - 24))
    return img


def roof(unity, bubble):
    """The Bubble Chip, 3-1's picture of it moved."""
    keep = u31.BOX
    img = Image.new("RGBA", (16 * 17, 16 * 13), (0, 0, 0, 0))
    u31._chip(img, unity, bubble)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(img.crop((-8 * SHIFT[0], -8 * SHIFT[1], img.width, img.height)), (0, 0))
    assert keep == u31.BOX
    return out


def grid(unity=ut.UNITY):
    """13 rows of 16 SB5 cells: '#' wall, 'o' Unity's destructible, '.' floor (the pedestal walls)."""
    m = maps_at(unity, 0)
    ped = set(pedestal(m))
    rows = []
    for r in range(13):
        row = ""
        for c in range(16):
            xy = (c + 1 + BOX[0], BOX[3] - r)
            row += "#" if xy in m["Indestructibles"] or xy in ped or r in (0, 12) else "o" if xy in m["Destructibles"] else "."
        rows.append(row)
    return rows


def kind(px):
    """Where a tile starts: 0 gray / blue (rails, pots, pedestal, rocks), 1 red (lava), 2 the yellow rock."""
    import numpy as np
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    gray, red = ((b >= g - 8) & (b > 60)).sum(), ((r > 120) & (g < r / 2)).sum()
    return int(np.argmax([2 * gray, 2 * red, len(px) / 2]))


def quant(px, n=15):
    """`n` colors of px: the pair whose merging costs least (square root of the rarer one's pixels x distance) becomes the
    more used one until n are left (a small thing keeps its colors: median cut lost the cores')."""
    import numpy as np
    cols, count = np.unique(px, axis=0, return_counts=True)
    cols, count = [tuple(map(int, c)) for c in cols], [float(c) for c in count]
    while len(cols) > n:
        a = np.array(cols, float)
        d = ((a[:, None] - a[None]) ** 2).sum(2)
        w = np.sqrt(np.minimum.outer(count, count))
        c = d * w
        np.fill_diagonal(c, np.inf)
        i, j = divmod(int(c.argmin()), len(cols))
        if count[i] < count[j]:
            i, j = j, i
        count[i] += count[j]
        del cols[j], count[j]
    return np.array(cols)


def build(unity=ut.UNITY):
    import numpy as np
    pics = [field(unity, lava=k) for k in range(4)] + [field(unity, pots=k) for k in (1, 2)]
    pics += [field(unity, core=k) for k in range(1, u31.CORE_FRAMES)]
    pics += [field(unity, opened=True), field(unity, core=None)]
    base = np.array(pics[0])
    groups = [pics[1:4], pics[4:6], pics[6:11]]          # an 8 x 8 tile is in one animation: the first that changes it
    taken = set()
    for g in groups[::-1]:                              # (the cores first)
        for ty in range(26):
            for tx in range(34):
                y, x = 8 * ty, 8 * tx
                moves = any((np.array(p.crop((x, y, x + 8, y + 8))) != base[y:y + 8, x:x + 8]).any() for p in g)
                if not moves:
                    continue
                if (tx, ty) in taken:
                    for p in g:
                        p.paste(pics[0].crop((x, y, x + 8, y + 8)), (x, y))
                taken.add((tx, ty))
    d = Image.open(os.path.join(unity, DIR, "Destructible.png")).convert("RGBA")
    fl = ut.sprite(os.path.join(unity, DIR, FLOOR[0]), FLOOR[1])
    soft = fl.copy()
    soft.alpha_composite(d.crop((0, 0, 16, 16)))
    burns = []
    for k in (1, 2, 3, 4, 6):
        b = fl.copy()
        b.alpha_composite(d.crop((16 * k, 0, 16 * k + 16, 16)))
        burns.append(b)
    roofs = [roof(unity, True), roof(unity, False)]
    raw, gone = base[..., :3], np.array(pics[-1])[..., :3]
    pics, soft, roofs = u31.palettes(pics, soft, roofs, kind=kind, quant=quant)
    pics = u31.merge(pics, MERGE)
    # the floor under a gone core: not the core's palette but the colors of the same floor elsewhere in the field
    done, out = np.array(pics[0].convert("RGB")), np.array(pics[-1].convert("RGB"))
    for ty in range(26):
        for tx in range(34):
            s = np.s_[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8]
            if not (gone[s] != raw[s]).any():
                continue
            same = [q for q in (np.s_[8 * r:8 * r + 8, 8 * c:8 * c + 8] for r in range(26) for c in range(34))
                    if (raw[q] == gone[s]).all()]
            print(f"gone core: tile ({tx}, {ty}) = {len(same)} of the field's")
            if same:
                out[s] = done[same[len(same) // 2]]
    pics[-1] = Image.fromarray(out)
    names = ["field"] + [f"m{k}_field" for k in (1, 2, 3)] + ["v1_field", "v2_field"]
    names += [f"c{k}_field" for k in range(1, u31.CORE_FRAMES)] + ["open_field", "nocore_field"]
    for nm, img in zip(names, pics):
        img.convert("RGB").save(os.path.join(OUT, f"sb6_3-2_{nm}.png"))
    soft.convert("RGB").save(os.path.join(OUT, "sb6_3-2_soft.png"))
    roofs[0].save(os.path.join(OUT, "sb6_3-2_roof.png"))
    roofs[1].save(os.path.join(OUT, "sb6_3-2_roof_open.png"))
    burn = Image.new("RGB", (80, 16))
    for k, b in enumerate(burns):
        burn.paste(b.convert("RGB"), (16 * k, 0))
    burn.save(os.path.join(OUT, "sb6_3-2_burn.png"))
    print("\n".join(grid(unity)))


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ut.UNITY)
