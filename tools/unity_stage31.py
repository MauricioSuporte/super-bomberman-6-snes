#!/usr/bin/env python3
"""assets/stages/sb6_3-1_field.png / _soft.png / _burn.png and sb6_3-1_w1..w5_field.png from SB6 Unity's Stage_3-1, its room 3
(the Bubble Chip's: Unity cells x 35..51, y 5..-7 = the 17 x 13 picture; SB5 column c = picture column c + 1, row r = Unity
y 5 - r; features/sb1_stages.py "sb6_3-1").

    python tools/unity_stage31.py [UNITY_ASSETS]

The scene's Ground, Indestructibles and Roof tilemaps (the grass over the water drawn into the field), without its
Destructibles (SB5 scatters the soft blocks). Its water is animated (Unity's AnimatedTiles: agua1-6, agua_do_muro1-6,
WoodWaterShadow, 6 pictures at 8 a second): _field.png = picture 0, w1..w5 = pictures 1..5 (sb1_stages `anim`). The stumps
are SB5's hard blocks (even columns and rows); the Bubble Chip's pedestal (PedestalSB3, 3 x 3 cells) = SB5 cells (6..8, 4..6),
walls (world3.PEDESTAL). Soft block: Unity's Destructible over the water; burning: "Destrusting destrutible" 1, 2, 3, 4, 6 over it
(SB5 burns a soft block in 5 pictures).
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_tilemap as ut  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets", "stages")
BOX = (35, -7, 51, 5)
FRAMES = 6
BURN = (1, 2, 3, 4, 6)
MERGE_PIXELS = 10
DIR = os.path.join("Sprites", "Tiles", "3-1")
END = os.path.join("Sprites", "StageAssets", "World 3", "End Stage")
CHIP_AT = (43.5, 1.9)               # Stage_3-1's BubbleChip (room 3)


CORE_PNG = os.path.join("Sprites", "StageAssets", "World 3", "CoreMechanisms", "CoreMechanisms.png")
CORES = [(39, -4), (47, 2)]         # Stage_3-1 room 3's CoreMechanisms (world cells: centre = the integer)
CORE_FRAMES = 6                     # its Animation: 6 pictures of 16 x 24, 0.1 s each
OPEN_SWAP = {(43, 1): ("PedestalSB3_1", "PedestalSB3_4"), (43, 0): ("PedestalSB3_7", "PedestalSB3_10"),
             (43, -1): ("PedestalSB3_13", "PedestalSB3_16")}     # World3GateOpenedSequence's tileSwaps


def core_cells():
    """SB5 cells (column, row) of the cores and of the cell above each (its sprite is 24 high: 8 pixels up)."""
    out = []
    for x, y in CORES:
        c, r = x - BOX[0] - 1, BOX[3] - y
        out.append(((c, r), (c, r - 1)))
    return out


def _chip(img, unity, bubble=True):
    for name, dy in (("Chip", -0.11),) + ((("Bubble", 0.1),) if bubble else ()):
        spr = Image.open(os.path.join(unity, END, name + ".png")).convert("RGBA")
        cx, cy = 16 * (CHIP_AT[0] - BOX[0]), 16 * (BOX[3] + 1 - CHIP_AT[1] - dy)
        img.alpha_composite(spr, (int(round(cx - spr.width / 2)), int(round(cy - spr.height / 2))))


def _cores(img, unity, frame):
    sheet = Image.open(os.path.join(unity, CORE_PNG)).convert("RGBA")
    spr = sheet.crop((16 * frame, 0, 16 * frame + 16, 24))
    for x, y in CORES:
        px, py = 16 * (x - BOX[0]), 16 * (BOX[3] - y) + 16 - 24       # its bottom on the cell's bottom
        img.alpha_composite(spr, (px, py))


def field(maps, unity=ut.UNITY, core=0, bubble=True, opened=False, with_roof=False):
    """The room: Ground, Indestructibles (the pedestal's middle column as a ladder when opened), the cores (picture
    `core`, None = gone); with_roof: also its Roof and the Bubble Chip (its bubble unless `bubble` is False). The BG2 field
    is drawn without them: they are BG1 (sb1_stages roof_bg1), and the water moves under them."""
    img = Image.new("RGBA", (16 * 17, 16 * 13), (0, 0, 0, 255))
    for name in ("Ground", "Indestructibles"):
        cells = maps[name]
        if opened and name == "Indestructibles":
            cells = dict(cells)
            for xy, (a, b) in OPEN_SWAP.items():
                png, nm, hf, vf, mat = cells[xy]
                assert nm == a, (xy, nm)
                cells[xy] = (png, b, hf, vf, mat)
        img.alpha_composite(ut.render(cells, BOX))
    if core is not None:                                # (the cores stand in the bushes' holes, under their leaves)
        _cores(img, unity, core)
    if with_roof:
        img.alpha_composite(ut.render(maps["Roof"], BOX))
        _chip(img, unity, bubble)
    return img


def roof(maps, unity=ut.UNITY, bubble=True):
    """What covers the bombers (BG priority, sb1_stages "roof"): Unity's Roof tilemap and the Bubble Chip."""
    img = ut.render(maps["Roof"], BOX)
    _chip(img, unity, bubble)
    return img


def merge(pics, most=MERGE_PIXELS):
    """Still 8 x 8 tiles (the same in every picture) that differ from a more common one (or its flips) in at most `most`
    pixels become that one: the stage's BG tile slots (sb1_stages: 155) do not hold every grass edge otherwise."""
    import numpy as np
    arr = [np.array(p.convert("RGB")).astype(int) for p in pics]
    count, still = {}, []
    for ty in range(26):
        for tx in range(34):
            ts = [a[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8] for a in arr]
            if all((t == ts[0]).all() for t in ts[1:]):
                still.append((tx, ty))
                count[ts[0].tobytes()] = count.get(ts[0].tobytes(), 0) + 1
    tiles = {}
    for tx, ty in still:
        t = arr[0][8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8]
        tiles.setdefault(t.tobytes(), t.copy())
    reps, repl = [], {}
    for k in sorted(tiles, key=lambda k: -count[k]):
        t = tiles[k]
        best = None
        for r in reps:
            for v in (r, r[:, ::-1], r[::-1], r[::-1, ::-1]):
                d = int((np.abs(v - t).sum(2) > 24).sum())
                if d <= most and (best is None or d < best[0]):
                    best = (d, v)
        if best:
            repl[k] = best[1]
        else:
            reps.append(t)
    for tx, ty in still:
        k = arr[0][8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8].tobytes()
        if k in repl:
            for a in arr:
                a[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8] = repl[k]
    print(f"merged {len(repl)} still tiles into near ones ({len(reps)} left)")
    return [Image.fromarray(a.astype("uint8")) for a in arr]


def palettes(pics, soft, roofs=(), groups=3, rounds=8, kind=None, quant=None):
    """The pictures' 8 x 8 tiles (a tile = its pixels in every picture: an animated tile keeps one palette) and the soft
    block's in `groups` palettes of 15 colors (sb1_stages: BG palettes 4-6): k-means over the tiles, each group's colors
    by median cut, every pixel the nearest of its group's (SNES 5-bit colors). Without it SB5's packing kept the water's
    blues and drew the grass and the stumps in them."""
    import numpy as np
    arr = [np.array(p.convert("RGB")).astype(int) & 0xF8 for p in pics]
    sarr = np.array(soft.convert("RGB")).astype(int) & 0xF8
    units = []                                  # (pixels N x 3, where: list of (picture or -1 = soft, y, x))
    for ty in range(26):
        for tx in range(34):
            units.append(np.concatenate([a[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8].reshape(-1, 3) for a in arr]))
    for ty in range(2):
        for tx in range(2):
            units.append(sarr[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8].reshape(-1, 3))
    # the roof's pictures (RGBA: BG1, sb1_stages roof_colors): their opaque pixels, a tile in every roof picture a unit
    rarr = [np.array(r.convert("RGBA")).astype(int) for r in roofs]
    rmask = [a[..., 3] > 0 for a in rarr]
    rarr = [a[..., :3] & 0xF8 for a in rarr]
    rtiles = []
    for ty in range(26):
        for tx in range(34):
            sl = (slice(8 * ty, 8 * ty + 8), slice(8 * tx, 8 * tx + 8))
            if any(m[sl].any() for m in rmask):
                rtiles.append((ty, tx))
                units.append(np.concatenate([a[sl][m[sl]] for a, m in zip(rarr, rmask)]))

    def median(px):
        img = Image.fromarray(px.reshape(1, -1, 3).astype("uint8"))
        q = img.quantize(15, method=Image.Quantize.MEDIANCUT)
        pal = np.array(q.getpalette()[:45]).reshape(-1, 3)[:len(set(map(tuple, px)))] & 0xF8
        return np.unique(pal, axis=0)

    def err(px, pal):
        d = ((px[:, None, :] - pal[None, :, :]) ** 2).sum(2)
        return d.min(1).sum(), d.argmin(1)
    # start: by hue (blue water, green grass, the rest)
    def hue(px):
        r, g, b = px[:, 0], px[:, 1], px[:, 2]
        return int(np.argmax([(b > g + 16).sum(), ((g > r + 8) & (g >= b)).sum(), len(px) / 3]))
    kind, quant = kind or hue, quant or median      # (tools/unity_stage32.py has its own)
    where = [kind(u) for u in units]
    for _ in range(rounds):
        pals = []
        for k in range(groups):
            px = np.concatenate([u for u, w in zip(units, where) if w == k] or [np.zeros((1, 3), int)])
            pals.append(quant(px))
        where = [int(np.argmin([err(u, p)[0] for p in pals])) for u in units]
    total = 0
    for u, w in zip(units, where):
        e, idx = err(u, pals[w])
        total += e
        u[:] = pals[w][idx]
    k = 0
    for ty in range(26):
        for tx in range(34):
            u = units[k].reshape(len(arr), 8, 8, 3)
            for f, a in enumerate(arr):
                a[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8] = u[f]
            k += 1
    for ty in range(2):
        for tx in range(2):
            sarr[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8] = units[k].reshape(8, 8, 3)
            k += 1
    for ty, tx in rtiles:
        sl = (slice(8 * ty, 8 * ty + 8), slice(8 * tx, 8 * tx + 8))
        u, o = units[k], 0
        for a, m in zip(rarr, rmask):
            n = int(m[sl].sum())
            a[sl][m[sl]] = u[o:o + n]
            o += n
        k += 1
    print(f"palettes: {[len(p) for p in pals]} colors, error {total / sum(len(u) for u in units):.1f} per pixel")
    outr = []
    for a, m in zip(rarr, rmask):
        img = np.zeros(a.shape[:2] + (4,), np.uint8)
        img[..., :3] = a
        img[..., 3] = np.where(m, 255, 0)
        outr.append(Image.fromarray(img, "RGBA"))
    return [Image.fromarray(a.astype("uint8")) for a in arr], Image.fromarray(sarr.astype("uint8")), outr


def build(unity=ut.UNITY):
    """Pictures (sb1_stages "sb6_3-1"): _field = water 0 / cores 0; w1..w5 the water's other pictures; c1..c5 the cores'
    (anim_groups); open = Unity's World3GateOpenedSequence done (no bubble, the pedestal's ladder: a one-shot picture of
    the same tiles, asm/world3.asm); nocore = the cores gone (variant metatiles); roof = what covers the bombers."""
    os.makedirs(OUT, exist_ok=True)
    maps = [ut.tilemaps("Stage_3-1", unity, frame=f) for f in range(FRAMES)]
    pics = [field(m, unity) for m in maps]
    pics += [field(maps[0], unity, core=k) for k in range(1, CORE_FRAMES)]
    pics += [field(maps[0], unity, bubble=False, opened=True), field(maps[0], unity, core=None)]
    # the cores gone: their cells' water moves too (variant metatiles in the water's animation: nocore_w1..w5)
    pics += [field(m, unity, core=None) for m in maps[1:]]
    nmain = len(pics) - (FRAMES - 1)
    # the water moves everywhere (the owner's call, 2026-12-12: round the stumps, the cores, the pedestal too) but in the
    # 8 x 8 tiles another animation (the cores) or the opening changes: there it stays still (sb1_stages: a tile is in
    # one animation; a cell can mix them by quadrant)
    import numpy as np
    base = np.array(pics[0])
    others = [np.array(p) for p in pics[FRAMES:nmain - 1]]
    for ty in range(26):
        for tx in range(34):
            y, x = 8 * ty, 8 * tx
            if any((o[y:y + 8, x:x + 8] != base[y:y + 8, x:x + 8]).any() for o in others):
                for img in pics[1:FRAMES]:
                    img.paste(pics[0].crop((x, y, x + 8, y + 8)), (x, y))
    # the soft block's floor: plain water (Unity's agua1), picture 0
    water = Image.open(os.path.join(unity, DIR, "agua1.png")).convert("RGBA")
    soft = water.copy()
    soft.alpha_composite(Image.open(os.path.join(unity, DIR, "Destructible.png")).convert("RGBA"))
    roofs = [roof(maps[0], unity), roof(maps[0], unity, bubble=False)]
    pics, soft, roofs = palettes(pics, soft, roofs)
    pics = merge(pics)
    # the soft block over the moving water (sb1_stages soft_group: in the water's animation): its pixels over the water
    # cell found in most places of every picture
    arr = [np.array(p.convert("RGB")) for p in pics[:FRAMES]]
    seen = {}
    for cy in range(13):
        for cx in range(17):
            k = b"".join(a[16 * cy:16 * cy + 16, 16 * cx:16 * cx + 16].tobytes() for a in arr)
            seen[k] = seen.get(k, 0) + 1
    best = max(seen, key=seen.get)
    cx, cy = next((x, y) for y in range(13) for x in range(17)
                  if b"".join(a[16 * y:16 * y + 16, 16 * x:16 * x + 16].tobytes() for a in arr) == best)
    mask = np.array(Image.open(os.path.join(unity, DIR, "Destructible.png")).convert("RGBA"))[..., 3] > 0
    sq = np.array(soft.convert("RGB"))
    strip = np.zeros((16, 16 * FRAMES, 3), np.uint8)
    for f, a in enumerate(arr):
        cell = a[16 * cy:16 * cy + 16, 16 * cx:16 * cx + 16].copy()
        cell[mask] = sq[mask]
        strip[:, 16 * f:16 * f + 16] = cell
    soft = Image.fromarray(strip[:, :16])
    Image.fromarray(strip).save(os.path.join(OUT, "sb6_3-1_soft_anim.png"))
    names = (["sb6_3-1_field"] + [f"sb6_3-1_w{f}_field" for f in range(1, FRAMES)]
             + [f"sb6_3-1_c{f}_field" for f in range(1, CORE_FRAMES)] + ["sb6_3-1_open_field", "sb6_3-1_nocore_field"]
             + [f"sb6_3-1_nocore_w{f}_field" for f in range(1, FRAMES)])
    for nm, img in zip(names, pics):
        img.convert("RGB").save(os.path.join(OUT, nm + ".png"))
    soft.convert("RGB").save(os.path.join(OUT, "sb6_3-1_soft.png"))
    roofs[0].save(os.path.join(OUT, "sb6_3-1_roof.png"))           # (its colors in the field's palettes: sb1_stages
    roofs[1].save(os.path.join(OUT, "sb6_3-1_roof_open.png"))      # roof_bg1 takes them from these pictures)
    burn = Image.new("RGBA", (16 * 5, 16))
    for k, n in enumerate(BURN):
        burn.paste(water, (16 * k, 0))
        burn.alpha_composite(Image.open(os.path.join(unity, DIR, f"Destrusting destrutible{n}.png")).convert("RGBA"),
                             (16 * k, 0))
    burn.convert("RGB").save(os.path.join(OUT, "sb6_3-1_burn.png"))
    print("assets/stages/sb6_3-1_*: field, w1..w5, c1..c5, open, nocore, nocore_w1..w5, roof, soft, soft_anim, burn")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ut.UNITY)
