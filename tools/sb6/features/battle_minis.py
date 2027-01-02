"""The stage select's pictures, as SB6 Unity's: a 112 x 112 miniature of each stage (assets/battle/mini_<n>.png: Resources/BattleMode
"BM<n> Miniature"; 0 = the player's stages), a small one for its neighbours, and a map of each variant with an icon for every
mechanism (BattleModeMenu.Variants.cs GetVariantPreview / pieceArt): `icons` = one set of 8 x 8 tiles, a tile for each metatile id."""
import os
import random
import struct

import numpy as np
from PIL import Image

from .. import memo
from ..menubg import _fit
from ..rombuild import BuildError
from ..snesgfx import encode_4bpp
from . import arena
from . import gimmicks as gm

BIG, SMALL = 14, 5              # tiles a side
MID, SIDE = 1, 197              # first tiles on BG1: the big picture's (or the icons'), the two small ones'
ICON_PALS = (4, 7)              # (the big picture's own is 4, the small ones' 5 and 6)
START = 0xF0                    # the map's extra ids: a start, a soft block, the border, a tile row of icons for the castle's enemies
BRICK, RIM, TARGET, ENTRY = 0xF1, 0xF2, 0xF3, 0xF4
FOES = ("MiniBaloon", "BigBaloon", "Bakebake", "Knight", "Dogman")
FOE = 0xF5
CASTLE = ({"*": 0, "@": 0, "%": 0, "&": 0}, {"*": 1, "@": 1, "%": 1, "&": 1}, {"*": 2, "@": 2, "%": 2, "&": 2},
          {"*": 3, "@": 3, "%": 4, "&": 4}, {"*": 0, "@": 1, "%": 2, "&": 3})


def _rgb5(c):
    return (c[0] >> 3) | (c[1] >> 3) << 5 | (c[2] >> 3) << 10


def _quantized(pic):
    """A square picture -> (tiles, map of tile | flips, 16 colors)."""
    im = Image.fromarray(pic.astype(np.uint8)).quantize(15, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = np.array((im.getpalette() + [0] * 45)[:45]).reshape(15, 3)
    idx = np.asarray(im) + 1
    for _ in range(8):                                   # (a few k-means steps: the median cut alone is off)
        for k in range(15):
            if (idx == k + 1).any():
                pal[k] = pic[idx == k + 1].mean(0).round()
        idx = ((pic[:, :, None].astype(int) - pal) ** 2).sum(-1).argmin(-1) + 1
    tiles, known, words = bytearray(), {}, []
    n = pic.shape[0] // 8
    for r in range(n):
        for c in range(n):
            t = idx[8 * r:8 * r + 8, 8 * c:8 * c + 8].astype(np.uint8)
            for k, f in enumerate((t, t[:, ::-1], t[::-1], t[::-1, ::-1])):
                e = encode_4bpp(f)
                if e in known:
                    words.append(known[e] | k << 14)
                    break
            else:
                e = encode_4bpp(t)
                known[e] = len(tiles) // 32
                words.append(known[e])
                tiles += e
    return bytes(tiles), words, [0] + [_rgb5(c) for c in pal]


@memo.disk("sb6.snesgfx")
def _picture(raw, side):
    im = Image.fromarray(np.frombuffer(raw, np.uint8).reshape(112, 112, 4), "RGBA")
    bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
    bg.alpha_composite(im)
    if side != 112:
        bg = bg.resize((side, side), Image.Resampling.BOX)
    return _quantized(np.asarray(bg.convert("RGB")))


def picture(n, side):
    im = Image.open(os.path.join(arena.ASSETS, f"mini_{n}.png")).convert("RGBA")
    return _picture(im.tobytes(), side)


def big(n):
    """Stage n's: [bytes of tiles][14 x 14 words][16 colors][tiles]."""
    tiles, words, pal = picture(n, 112)
    return struct.pack("<H", len(tiles)) + struct.pack(f"<{BIG * BIG}H", *(w + MID | ICON_PALS[0] << 10 for w in words)) + struct.pack("<16H", *pal) + tiles


def small(n):
    """Stage n's: [16 colors][25 tiles], every cell its own."""
    tiles, words, pal = picture(n, 8 * SMALL)
    from .sb1_stages import _decode_4bpp
    out = struct.pack("<16H", *pal)
    for w in words:
        t = _decode_4bpp(tiles[32 * (w & 0x3FF):32 * (w & 0x3FF) + 32])
        t = t[:, ::-1] if w & 0x4000 else t
        t = t[::-1] if w & 0x8000 else t
        out += encode_4bpp(np.asarray(t).astype(np.uint8))
    return out


# ---- the icons ------------------------------------------------------------
INK, FLOOR, PILLAR, SHINE, SHADE = (20, 13, 28), (42, 26, 49), (153, 153, 153), (225, 225, 225), (82, 82, 82)
BRICK_C, RIM_C = (193, 139, 95), (238, 191, 143)
PIX = {"i": (38, 118, 190), "I": (108, 192, 240), "w": (236, 244, 250), "k": (92, 88, 140), "o": (255, 164, 44), "r": (244, 52, 60),
       "R": (150, 30, 34), "y": (255, 232, 92), "b": (61, 140, 255), "#": (26, 15, 35), "s": (180, 176, 200), "p": (255, 112, 166)}
ART = {                         # (pieceArt, foeArt)
    "iceH": "iiiiiii iIiiwii iiwiwii iiiwiii iiwiwii iwiiiIi iiiiiii", "torch": "...y... ..yo... ..yoy.. ..oro.. ..rrr.. ...k... ...k...",
    "push": "RRRRRRR RooooyR RoRRRoR RoRyRoR RoRRRoR RyooooR RRRRRRR", "spring": ".rrrrr. rrrrrrr ..I.... ...I... ..I.... ...I... .bbbbb.",
    "penguin": "...r... ..rrr.. ..kkk.. .kwkwk. kkoookk .kwwwk. .oo.oo.", "explosive": "RRRRRRR RyRRRyR RRyRyRR RRRyRRR RRyRyRR RyRRRyR RRRRRRR",
    "rocketK": "...r... ..rrr.. ..www.. ..wbw.. ..www.. .rwwwr. .r.o.r.", "shockH": "....... ....y.. .y.yy.. yyyy.yy ..y.yy. ..y.... .......",
    "shockV": "...y... ..yy... ..yyy.. ...yy.. ..yy... ..yyy.. ...y...",
    "pole": "..yyy.. .yywyy. .yyyyy. ..yyy.. ...k... ...k... .kkkkk.",
    "start": "..#p#.. .#www#. #wwwww# w##w##w w##w##w #wwwww# .#sss#.",
    "MiniBaloon": ".ooooo. oyyyyoo oykykoo oykykoo ooooooo .rooor. ...k...", "BigBaloon": ".ooooo. oyyyyoo oykyyko oykyyko ooooooo rooooor .rrrrr.",
    "Bakebake": "..www.. .wwwww. wwkwkww wwkwkww wwwwwww wwwwwww w.w.w.w", "Knight": "...r... ..rrr.. .IIIII. .IkIkI. .IIIII. yIIIIIb .I...I.",
    "Dogman": ".r...r. .rr.rr. .rrrrr. .rwrwr. ..rrr.. .rrRrr. .r...r.",
}
STEP = {"UP": (0, 1), "RIGHT": (1, 0), "DOWN": (0, -1), "LEFT": (-1, 0)}         # (Unity's y goes up)
WAYS = {gm.UP: (0, 1), gm.RIGHT: (1, 0), gm.DOWN: (0, -1), gm.LEFT: (-1, 0)}
TRACK = (218, 171, 84)
RAIL = {**{i: i for i in range(11)}}


def _base(wall):
    a = np.full((8, 8, 3), INK, np.int32)
    a[:7, :7] = PILLAR if wall else FLOOR
    if wall:
        a[0, :7] = a[:7, 0] = SHINE
        a[6, :7] = a[:7, 6] = SHADE
    return a


def _stamp(a, art):
    for v, row in enumerate(art.split()):
        for u, ch in enumerate(row):
            if ch != ".":
                a[v, u] = PIX[ch]
    return a


def _each(a, f, n=7):
    for v in range(n):
        for u in range(n):
            c = f(u, v)
            if c is not None:
                a[v, u] = c
    return a


def _rail(a, rail, switch=False):
    hor = lambda u: rail in (0, 2) or (u <= 5 and rail in (4, 6, 7)) or (u >= 2 and rail in (3, 5, 9))
    ver = lambda v: rail == 1 or (v <= 5 and rail in (3, 4, 8)) or (v >= 2 and rail in (5, 6, 10))

    def f(u, v):
        c = None
        if (hor(u) and v in (2, 5)) or (ver(v) and u in (2, 5)):
            c = (60, 211, 151) if switch and v >= 3 and u in (2, 5) else TRACK
        if rail >= 7 and (u in (3, 4) if rail in (7, 9) else v in (3, 4)):
            c = (248, 67, 51)
        if rail == 0 and 1 <= u <= 6:
            c = (255, 234, 119) if v in (1, 2) else (230, 112, 38) if v in (3, 4) else SHINE if v == 6 and u in (2, 5) else c
        return c
    return _each(a, f, 8)


def _arrow(a, way, ground, head):
    sx, sy = WAYS[way]

    def f(u, v):
        along, across = (u - 3) * sx - (v - 3) * sy, abs((u - 3) * sy + (v - 3) * sx)
        return head if (across == 0 and along >= -2) or (along >= 0 and along + across <= 3) else ground
    return _each(a, f)


def _belt(a, way):
    sx, sy = WAYS[way]

    def f(u, v):
        along, across = (u - 3) * sx - (v - 3) * sy, abs((u - 3) * sy + (v - 3) * sx)
        return (108, 239, 255) if across <= 2 and along + across in (1, 2) else INK if across > 3 else (26, 79, 105)
    return _each(a, f, 8)


def _chevrons(a, way):
    sx, sy = WAYS[way]

    def f(u, v):
        along, side = (u - 3) * sx if sx else (3 - v) * sy, abs(v - 3 if sx else u - 3)
        return SHINE if along + side == 3 else (236, 232, 142) if along + side in (0, 1) else None
    return _each(a, f)


def icon(name):
    """The 8 x 8 icon of a piece (gimmicks.PIECES)."""
    p = gm.PIECES[gm.ID[name] - gm.FIRST]
    a = _base(p.col == gm.WALLED and not name.startswith("magnet"))
    kind, num = name.rstrip("0123456789"), int("0" + name[len(name.rstrip("0123456789")):])
    if name in ART:
        return _stamp(a, ART[name])
    if kind == "poleLit":
        return _stamp(a, ART["pole"])
    if kind in ("pass", "passB"):       # (an opening of the border: a light bar across the ground)
        return _each(a, lambda u, v: SHINE if v in (3, 4) else None) if kind == "pass" else a
    if kind == "belt":
        return _belt(a, p.way)
    if kind == "arrow":
        return _arrow(a, p.way, (28, 93, 85), (255, 129, 207))
    if kind == "spin":
        return _arrow(a, p.way, (91, 59, 17), (255, 215, 68))
    if kind in ("current", "sand"):
        return _chevrons(a, p.way)
    if kind == "reverse":
        return _each(a, lambda u, v: (255, 205, 238) if (v in (2, 4) and 1 <= u <= 5) or (u == 2 and v in (1, 3)) or (u == 4 and v in (3, 5))
                     else (167, 52, 110))
    if kind == "fast":
        return _each(a, lambda u, v: (255, 240, 112) if (v in (1, 2) and u == 4 - v) or (v == 3 and 2 <= u <= 4) or (v in (4, 5) and u == 8 - v)
                     else (182, 103, 18))
    if kind == "portal":
        tint = ((61, 92, 255), (244, 49, 50), (43, 209, 77))[num]

        def f(u, v):
            dx, dy = abs(u - 3), abs(v - 3)
            r = dx * dx + dy * dy
            return (SHINE if dx + dy == 1 or (u, v) == (2, 2) else tint) if r <= 8 else INK if r <= 12 else None
        return _each(a, f)
    if kind == "bushOpen" or kind == "bushClosed":
        if num != 4:
            return a

        def f(u, v):
            if kind == "bushOpen" and 2 <= u <= 4 and 2 <= v <= 4:
                return (37, 146, 224)
            if v > 0 and (0 < u < 6 or 3 <= v <= 5):
                return (12, 76, 58) if v == 6 or u == 6 else (174, 236, 80) if (u + v) % 3 == 0 else (47, 174, 75)
        return _each(a, f)
    if kind == "igloo":
        gx, gy = (num % 3 - 1) * 8, (num // 3 - 1) * 8

        def f(u, v):
            x, y = gx + u - 3, gy + v - 3
            d = x * x + y * y
            if d > 52:
                return None
            joint = d > 40 or (y + 9) % 4 == 0 or (x + (9 if (y + 9) // 4 % 2 == 0 else 12)) % 6 == 0
            return (132, 156, 190) if joint else (232, 240, 248)
        return _each(a, f, 8)
    if kind in ("light", "dark"):
        def f(u, v):
            if (v in (1, 2) and 1 <= u <= 5) or (v in (0, 3, 4) and 2 <= u <= 4):
                return SHINE if (u, v) == (2, 1) else (255, 224, 68)
            return (255, 144, 39) if v == 5 and 2 <= u <= 4 else SHINE if (u, v) == (3, 6) else None
        return _each(a, f)
    if kind in ("powder", "fuse"):
        part = gm.ART[p.art]

        def f(u, v):
            on = (part[2 * v:2 * v + 2, 2 * u:2 * u + 2] >= 0).sum() >= 2
            return (255, 149, 43) if on else None
        return _each(a, f, 8)
    if kind == "magnet":
        def f(u, v):
            along = (6 - v, u, v, 6 - u)[num]            # up, right, down, left
            along = 6 - along if num in (1, 3) else along
            across = u if num in (0, 2) else v
            if (across in (1, 2, 4, 5) and 1 <= along <= 5) or (across == 3 and along in (0, 1)):
                return SHINE if along == 5 else (55, 191, 255)
            return INK
        return _each(a, f)
    if name == "dynamite":
        def f(u, v):
            if (u, v) == (4, 0):
                return (255, 224, 54)
            if (u, v) == (3, 1):
                return RIM_C
            return (SHINE if v == 4 else (152, 27, 37) if u % 2 == 0 else (255, 69, 45)) if 1 <= u <= 5 and 2 <= v <= 6 else None
        return _each(a, f)
    if name == "power":
        def f(u, v):
            dx = abs(u - 3)
            if (v in (3, 4) and dx <= 2) or (v in (2, 5) and dx <= 1) or (u == 3 and v < 2) or (v == 2 and u == 5):
                return SHINE if dx == 0 and v >= 3 else (255, 92, 25) if v >= 4 else (255, 211, 46)
        return _each(a, f)
    if name == "grate":
        def f(u, v):
            if 1 <= u <= 5 and 1 <= v <= 5:
                return ((255, 231, 108) if u == 3 else (255, 110, 40)) if v == 3 else SHADE if v in (2, 4) else INK
        return _each(a, f)
    if name == "geyser":
        def f(u, v):
            side = abs(u - 3)
            if (side == 0 and v >= 1) or (side == 1 and v >= 3) or (side == 2 and v in (1, 2, 6)):
                return SHINE if side == 0 else (59, 193, 225)
        return _each(a, f)
    if kind in ("volcano", "boiler"):
        hole = num == 4 if kind == "volcano" else num == 7
        if kind == "volcano" and hole:
            return _each(_base(False), lambda u, v: ((255, 227, 53) if v > 3 and u in (3, 4) else (237, 54, 12)) if u >= 1 and v >= 1 else None)
        if hole:
            def f(u, v):
                r = abs(2 * u - 7) + abs(2 * v - 7)
                return INK if u in (2, 5) else SHINE if r <= 4 else (251, 65, 16) if r <= 8 else None
            return _each(a, f)
        return a
    if kind == "socket":
        def f(u, v):
            r = abs(2 * u - 7) + abs(2 * v - 7)
            return SHINE if r <= 4 else (251, 65, 16) if r <= 8 else None
        return _each(a, f)
    if kind == "coral":
        return _each(a, lambda u, v: (236, 72, 122) if (u * 3 + v * 5 + num % 3) % 7 < 3 else (74, 150, 40))
    if kind == "pyramid":
        return _each(a, lambda u, v: SHADE if (u + v * 2) % 6 == 0 else (196, 172, 92), 8)
    if kind == "worm":
        return a
    if kind == "wheel":
        return _each(a, lambda u, v: (108, 192, 240) if abs(u - 3) + abs(v - 3) in (2, 3) else None)
    if kind == "ice":
        return _stamp(a, ART["iceH"])
    if name == "railK":
        return icon("portal0")
    if kind == "railB":
        return _each(a, lambda u, v: SHINE if (v in (2, 4) and 1 <= u <= 5) or (u, v) in ((2, 1), (4, 5)) else
                     (21, 73, 45) if u == 6 or v == 6 else (40, 187, 99))
    if kind == "rail":
        return _rail(a, num)
    if name.startswith("switch"):
        return _rail(a, gm.SWITCHES[name[6]][int(name[7])], True)
    raise BuildError(f"battle minis: no icon for {name}")


def _extra():
    brick = _base(False)
    brick[1:6, 1:6] = BRICK_C
    brick[1, 1:6] = brick[1:6, 1] = RIM_C
    target = _each(_base(False), lambda u, v: SHINE if (u, v) == (3, 3) else (255, 56, 51) if (u - 3) ** 2 + (v - 3) ** 2 in (4, 5)
                   or ((u - 3) ** 2 + (v - 3) ** 2 == 9 and 3 in (u, v)) else None)

    def entry(u, v):
        if v <= 2 and 2 <= u <= 5:
            return (242, 45, 122)
        if v in (3, 4):
            return INK if u in (0, 7) else SHINE
        return (255, 211, 41) if v >= 5 and abs(u - 3) <= 7 - v else None
    out = {START: _stamp(_base(False), ART["start"]), BRICK: brick, RIM: _base(True), TARGET: target, ENTRY: _each(_base(True), entry, 8)}
    for i, n in enumerate(FOES):
        out[FOE + i] = _stamp(_base(False), ART[n])
    return out


@memo.disk("sb6.features.gimmicks", "sb6.menubg", "sb6.snesgfx", "sb6.features.arena")
def icons():
    """(tiles, 256 bytes: an id's tile and its palette in bit 7, the two palettes)."""
    pics = {n: _base(False) for n in range(256)}
    for n in (arena.WALL, arena.WALL2):
        pics[n] = _base(True)
    pics[arena.SOFT] = _extra()[BRICK]
    for p in gm.PIECES:
        pics[gm.ID[p.name]] = icon(p.name)
    pics.update(_extra())
    five = {n: np.vectorize(_rgb5, signature="(3)->()")(a) for n, a in pics.items()}
    keys = sorted({int(c) for a in five.values() for c in a.reshape(-1)})
    hist = np.array([[(five[n] == k).sum() for k in keys] for n in range(256)], float)
    rgb = np.array([[k & 31, k >> 5 & 31, k >> 10 & 31] for k in keys])
    pals, pick, dist = _fit(hist, rgb, 2)
    tiles, known, table = bytearray(), {}, bytearray()
    for n in range(256):
        p = pals[pick[n]]
        lut = {k: int(dist[i, p].argmin()) + 1 for i, k in enumerate(keys)}
        e = encode_4bpp(np.vectorize(lut.get)(five[n]).astype(np.uint8))
        key = (e, int(pick[n]))
        if key not in known:
            known[key] = len(tiles) // 32
            tiles += e
        table.append(known[key] + MID | int(pick[n]) << 7)
    if len(tiles) // 32 + MID > 128:
        raise BuildError(f"battle minis: {len(tiles) // 32} icons")
    return bytes(tiles), bytes(table), [[0] + [keys[i] for i in p] + [0] * (15 - len(p)) for p in pals]


def maps(stage):
    """The 5 variants' 15 x 13 ids."""
    out = bytearray()
    for v, rows in enumerate(arena.layouts()[stage]):
        ids, starts, _ = arena.cells(stage, rows)
        g = np.full((13, 15), RIM, np.uint8)
        g[1:12, 1:14] = np.frombuffer(ids, np.uint8).reshape(11, 13)
        seats = [(s >> 4, s & 15) for s in starts]
        free = [(y, x) for y in range(1, 12) for x in range(1, 14) if g[y, x] == arena.GROUND and all(abs(y - a) + abs(x - b) > 1 for a, b in seats)]
        for y, x in random.Random(100 * stage + v).sample(free, min(arena.BLOCKS[stage] * 2 // 3, len(free))):      # (a sample, as Unity's)
            g[y, x] = BRICK
        if stage == 24:
            for y, r in enumerate(rows):
                for x, ch in enumerate(r):
                    if ch in CASTLE[v]:
                        g[y + 1, x + 1] = FOE + CASTLE[v][ch]
        for y, x in seats:
            g[y, x] = START
        if stage == 2:
            g[7, 7] = TARGET
        out += g.tobytes()
    return bytes(out)


def sheet(path):
    """Every stage's variants, as the menu shows them (to look at)."""
    tiles, table, pals = icons()
    from .sb1_stages import _decode_4bpp
    im = np.zeros((24 * 108, 5 * 124, 3), np.uint8)
    for s in range(1, 25):
        m = np.frombuffer(maps(s), np.uint8).reshape(5, 13, 15)
        for v in range(5):
            for y in range(13):
                for x in range(15):
                    t = table[m[v, y, x]]
                    o = 32 * ((t & 127) - MID)
                    c = np.array(pals[t >> 7])[np.asarray(_decode_4bpp(tiles[o:o + 32])).astype(int)]
                    y0, x0 = (s - 1) * 108 + 8 * y, v * 124 + 8 * x
                    im[y0:y0 + 8, x0:x0 + 8] = np.stack([(c >> k & 31) * 255 // 31 for k in (0, 5, 10)], -1)
    Image.fromarray(im).save(path)
    return len(tiles) // 32
