"""3-4's sandstorm (Unity's Stage34SandstormEffect) and 3-5's snowfall (Stage35SnowfallEffect) on BG3 (asm/w3stage.asm, !WX).

Unity moves every grain / flake at the same speed (sand: 112 pixels a second right, 14 down; snow: 18 left, 30 down), wrapping
round the screen: a rigid layer. Here it is a picture in BG3's map rows 28-55 (unused: the field shows rows 2-27, the HUD rows
56-59 of the 32 x 64 map), 5 tile rows repeated (a period of 40 lines), shown under the HUD by HDMA channel 3 (BG3 H / V scroll
from line 40 on: the field's rows 2-4 keep the HUD's lives tab) while the fight runs; the pause, the start's "STAGE 3-n" and the
stage's end show BG3 as before. Colors the HUD already has in CGRAM: sand = BG3 palette 4 entry 2 (240, 224, 120) and palette 7
entry 3 (248, 128, 32); snow = palette 7 entry 2 (232, 240, 248) and palette 2 entry 3 (120, 192, 248). Tiles $1A0 on
(VRAM $5D00, 3-1's rain's: free on these stages), sent at the start with the map in chunks, one an NMI.
"""
import random

from ..rombuild import BuildError

ROW0, ROWS, PERIOD = 28, 28, 5         # map rows 28-55; the picture's tile rows (40 lines)
MAP = 0x4000 + 32 * ROW0               # (VRAM word)
TILE = 0x1A0
TILES_MAX = 0x60
PRIO = 0x2000
FIELD_LINE = 40                        # the first line it shows on
# (palette, color) per mark; a tile takes the first one of its marks
KINDS = {
    # (Unity's tan grains would vanish on 3-4's yellow sand: orange, dark red and a few white ones, some of them streaks)
    "sand": dict(marks={"#": (7, 3), "d": (3, 1), "w": (7, 2)}, count=64, seed=34, h=-112 / 60, v=14 / 60,
                 shapes=[(["#"], 20), (["##"], 10), (["###"], 4), (["d"], 8), (["dd"], 4), (["w"], 4), (["#", ".#"], 2)]),
    # (white flakes, some with a light blue edge: 3-5's floor is white and light blue)
    "snow": dict(marks={"#": (7, 2), "+": (2, 3)}, count=40, seed=35, h=18 / 60, v=30 / 60,
                 shapes=[(["#"], 6), (["##", "##"], 8), ([".+.", "+#+", ".+."], 6), (["+#+"], 2), ([".#.", "###", ".#."], 3)]),
}
CHUNK = 512                            # bytes an NMI


def build(kind):
    """-> (2bpp tiles, map words of rows 28-55)."""
    k = KINDS[kind]
    rnd = random.Random(k["seed"])
    w, h = 256, 8 * PERIOD
    pic = {}
    shapes = [s for s, n in k["shapes"] for _ in range(n)]
    placed = 0
    for _ in range(20000):
        if placed == k["count"]:
            break
        art = rnd.choice(shapes)
        x0, y0 = rnd.randrange(w), rnd.randrange(h)
        cells = {((x0 + i) % w, (y0 + j) % h): v for j, line in enumerate(art) for i, v in enumerate(line) if v != "."}
        near = {((x + dx) % w, (y + dy) % h) for x, y in cells for dx in range(-2, 3) for dy in range(-2, 3)}
        if near & set(pic):
            continue
        pic.update(cells)
        placed += 1
    else:
        raise BuildError(f"w3weather {kind}: no room for {k['count']} marks")
    ids, chr_ = {}, bytearray(16)                   # tile 0 = blank
    words = []
    for ty in range(PERIOD):
        for tx in range(32):
            px = {(x & 7, y & 7): v for (x, y), v in pic.items() if x >> 3 == tx and y >> 3 == ty}
            if not px:
                words.append(PRIO | TILE)
                continue
            pal, col = k["marks"][sorted(px.values(), key=lambda v: list(k["marks"]).index(v))[0]]
            key = (frozenset(px), col)
            if key not in ids:
                ids[key] = len(chr_) // 16
                for y in range(8):
                    row = sum(0x80 >> x for x in range(8) if (x, y) in px)
                    chr_ += bytes([row if col & 1 else 0, row if col & 2 else 0])
            words.append(PRIO | pal << 10 | (TILE + ids[key]))
    if len(chr_) // 16 > TILES_MAX:
        raise BuildError(f"w3weather {kind}: {len(chr_) // 16} tiles ({TILES_MAX} at most)")
    rows = [words[32 * (r % PERIOD):32 * (r % PERIOD) + 32] for r in range(ROWS)]
    mp = b"".join(v.to_bytes(2, "little") for row in rows for v in row)
    return bytes(chr_), mp


def defs(rb, kind, stage):
    """asm/w3stage.asm's !X* defines; the data in `region` (one bank)."""
    k = KINDS[kind]
    chr_, mp = build(kind)
    blob = chr_ + mp
    from . import unpack
    at = unpack.stage_put(stage, blob, f"World 3: the {kind} layer (features/w3weather.py): BG3 tiles, map rows 28-55")
    if (at & 0xFFFF) + len(blob) > 0x10000:
        raise BuildError("w3weather: its data crosses a bank")
    chunks = []                                     # [source, VRAM word, bytes]
    for o in range(0, len(chr_), CHUNK):
        chunks.append(((at & 0xFFFF) + o, 0x5000 + 8 * TILE + o // 2, min(CHUNK, len(chr_) - o)))
    for o in range(0, len(mp), CHUNK):
        chunks.append(((at & 0xFFFF) + len(chr_) + o, MAP + o // 2, min(CHUNK, len(mp) - o)))
    step = lambda v: round(v * 256) & 0xFFFF
    print(f"w3weather {kind}: {len(chr_) // 16} tiles, {len(blob)} bytes, {len(chunks)} NMI chunks")
    return {"WX": "1", "XBANK": f"${at >> 16:02X}", "XN": str(len(chunks)), "XMAP0": str(-(-len(chr_) // CHUNK)),
            "XSRC": ",".join(f"${s:04X}" for s, _, _ in chunks), "XVR": ",".join(f"${v:04X}" for _, v, _ in chunks),
            "XSZ": ",".join(f"${n:04X}" for _, _, n in chunks), "XHS": f"${step(k['h']):04X}", "XVS": f"${step(k['v']):04X}",
            "XPER": str(8 * PERIOD), "XBASE": str(8 * ROW0 - FIELD_LINE)}
