"""3-1's players in the water (asm/w3water.asm), as SB6 Unity's: the wake a player leaves on each water cell it walks out
of (World3WaterRippleTrail: a U open behind it, 0.65 s, growing from 0.72 to 1.12 and fading) and its lower body under the
water (PlayerWaterSubmersionEffect).

The wakes are on BG1 under the sprites, in the rain's two colors (CGRAM 30 / 11 = BG1 palette 1 entry 14, palette 0 entry 11). The body: hardware
translucency (the sprites' lower lines averaged with the water), no new color. 3-1's Frog has it too, on its 3 lowest lines.
"""
import math
import os

from .. import asar
from ..rombuild import BuildError, off
from . import w3rain as R

ASM = os.path.join(R.ROOT, "asm", "w3water.asm")
TILE, TILES_MAX = 0x340, 0x40      # BG1 tiles: VRAM $3400, BG1's lower screen, never shown (1-7's clown draws there)
BG1_MAP = 0x3000                   # cell (0, 0) at its first word
WHITE, BLUE = (1, 14), (0, 11)     # (palette, entry)
WAKES = 12                         # slots; 8 stepped every 4th pass: a step = 6 passes
PICTURES = [(0.77, WHITE, False), (0.90, WHITE, False), (1.02, BLUE, False), (1.12, BLUE, True)]   # scale, color, half the pixels
STEPS = [0, 0, 1, 2, 2, 3, 4]      # picture of each step (4 = blank): ~0.65 s
BODY_X, BODY_W = 7, 17             # a seat's window: x, width - 1, from $182A
BODY_Y, BODY_H = 28, 8             # its lines under the water, from $1872 (the cell's lower half)
TOAD_LINES = 3                     # the Frog's lines under the water, its lowest ones, on the ground (the owner's call)
TOP = 33                           # the HUD's lines (its line-31 IRQ over)
DUMMY = R.MAP + 32 * 31            # a BG3 word never on screen
SYMS = {}


def wake(x, y):
    """Unity's CreateTrailSprite: 16 x 12, closed end at x = 0, open towards +x."""
    if not (0 <= x < 16 and 0 <= y < 12):
        return False
    half = 1.2 + (4.5 - 1.2) * (x / 15) ** 2
    d = abs(y - 5.5)
    return (x > 1 and abs(d - half) <= 0.8) or (x <= 2 and d <= half + 0.5)


def picture(scale, direction, thin):
    """Pixels (x, y) of a 16 x 16 cell; direction: which way the U opens (0 left, 1 right, 2 down, 3 up)."""
    out = set()
    for y in range(16):
        for x in range(16):
            u, v = (x - 7.5) / scale, (y - 7.5) / scale
            u, v = [(-u, v), (u, v), (v, u), (-v, u)][direction]
            if wake(math.floor(u + 8), math.floor(v + 6)) and not (thin and (x + y) & 1):
                out.add((x, y))
    return out


def build():
    """(4bpp tiles, the map words [direction][picture] -> 4)."""
    tiles, ids, words = [], {}, []
    for d in range(4):                            # (the seat moved right, left, up, down: the U opens behind it)
        row = []
        for scale, (pal, col), thin in PICTURES:
            px = picture(scale, d, thin)
            four = []
            for q in range(4):
                t = frozenset((x & 7, y & 7) for x, y in px if x >> 3 == q & 1 and y >> 3 == q >> 1)
                if not t:
                    four.append(0)
                    continue
                for f in range(4):                # (a tile there already, flipped?)
                    k = (frozenset((7 - x if f & 1 else x, 7 - y if f & 2 else y) for x, y in t), col)
                    if k in ids:
                        break
                else:
                    f, k = 0, (t, col)
                    ids[k] = len(tiles)
                    tiles.append(k)
                four.append(pal << 10 | f << 14 | (TILE + ids[k]))     # (no priority: under the sprites)
            row.append(four)
        row.append([0] * 4)
        words.append(row)
    if len(tiles) > TILES_MAX:
        raise BuildError(f"3-1's wakes: {len(tiles)} tiles ({TILES_MAX} at most)")
    data = bytearray()
    for px, col in tiles:
        rows = [sum(0x80 >> x for x in range(8) if (x, y) in px) for y in range(8)]
        for a in (0, 2):
            for r in rows:
                data += bytes([r if col >> a & 1 else 0, r if col >> a + 1 & 1 else 0])
    return bytes(data), words


def cells():
    """Cells a wake may be drawn in: open water (R._water), BG1 free there at any time (the Bubble Chip bobs over 2.7-2.9)."""
    return R._water() - {0x27, 0x28, 0x29}


def toad_body():
    """The Frog's lines under the water: from its object's place (mappings of sb1_enemies "toad"); its joke's two other pictures are one
    line lower than the still one, as `toad` in the asm has it (it tells them by their pieces)."""
    from . import sb1_enemies as E
    import struct
    box = []
    for m, rows in E.SYMS["toad_ground"]:
        px = [struct.unpack_from("<hhHB", m, 1 + 7 * i)[0] for i in range(m[0])]
        box.append((m[0], min(px), rows))
    (n0, _, b0), *rest = box
    if n0 != 1 or any(n < 2 or b != b0 + 1 for n, _, b in rest):
        raise BuildError(f"3-1's Frog: pictures not as asm/w3water.asm's `toad` takes them ({box})")
    return {"TOADT": f"${E.KINDS['toad']['type']:02X}", "TLH": str(TOAD_LINES), "TLY": str(TOAD_LINES - 1 - b0), "TLX": "11", "TLW": "21"}


def code(rb, region, ladder):
    """asm/w3water.asm in `region`; returns the defines of its tiles (w3stage.asm w3s_rain sends them after the rain's)."""
    data, words = build()
    water = cells()
    w = lambda v: v.to_bytes(2, "little")
    pics = b"".join(w(v) for row in words for four in row for v in four)
    wdir = len(pics) // 4
    blob = bytes(1 if c in water else 0 for c in range(256)) + bytes(8 * s for s in STEPS) + pics
    if 3 * wdir > 0xFF:
        raise BuildError("3-1's wakes: pictures past an 8-bit offset")
    at = rb.alloc(region, blob, "World 3: 3-1's wakes (features/w3water.py): water cells, pictures")
    if (at & 0xFFFF) + len(blob) > 0x10000:
        raise BuildError("3-1's wakes cross a bank")
    lo = at & 0xFFFF
    defs = {"ORG": f"${rb.regions[region].cursor:06X}", "DB": f"${at >> 16:02X}", "WATER": f"${lo:04X}",
            "STEPS": f"${lo + 256:04X}", "PICS": f"${lo + 256 + len(STEPS):04X}", "WDIR": str(wdir), "WN": str(WAKES),
            "WSTEPS": str(len(STEPS)), "DUMMY": f"${DUMMY:04X}", "BLANK": "$0000",
            "MAP0": f"${BG1_MAP:04X}",
            "WX": str(BODY_X), "WW": str(BODY_W), "WY": str(BODY_Y), "WH": str(BODY_H), "TOP": str(TOP),
            "LAD0": f"${ladder[0]:02X}", "LAD1": f"${ladder[1]:02X}", **toad_body()}
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    start, end = rb.regions[region].cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"w3water.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(region, bytes(out[off(start):off(end)]), "World 3: 3-1's players in the water (asm/w3water.asm)")
    SYMS.update(syms)
    print(f"3-1's water: wakes in {len(data) // 32} BG1 tiles on {len(water)} cells, code {end - start} bytes")
    ta = rb.alloc(region, data, "World 3: 3-1's wakes: BG1 tiles")
    return {"WCHR": f"${ta & 0xFFFF:04X}", "WCBANK": f"${ta >> 16:02X}", "WCHRN": str(len(data)), "WCHRV": f"${16 * TILE:04X}"}
