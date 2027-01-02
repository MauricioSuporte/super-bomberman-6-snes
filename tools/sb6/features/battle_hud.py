"""Battle Mode's HUD as SB6 Unity's (Scripts/Hud/BattleModeHud.cs): a green panel in a yellow frame with a slot a player in the
battle (2 to 5): the portrait (alive, dead, cornered, winning: Unity's expressions) with the matches won on it, 3 x 2 power-ups and
the bombs / fire / speed numbers; a team's slots on its color; the clock in a tab under the middle.

* Panel: BG2, 3 rows of the map SB5's had ($3C00), scrolled 3 pixels right in its lines so that each slot's 3 x 3 items (7 pixels
  apart in Unity) fall one to a tile: a change is a map word. Slots therefore start at x = 8 k + 5 (Unity: up to 6 pixels off).
  Tiles $1B0+ (free on every arena), a set a team color (made from the first: its green pixels, entry 5).
* Colors: CGRAM 4-7, 12-15 (the pause keeps 0-3 and 8-11).
* Portraits: SB5's objects, each with its own tiles (the number of matches drawn into the head's last one).
* Clock: BG3 rows 3-4 of the field's lines (tiles $00+, free in a battle).
asm/battle_hud.asm writes them; the HUD is a line taller than SB5's (the IRQ lines)."""
import itertools
import os

import numpy as np
from PIL import Image

from .. import asar
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import hud

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "battle_hud.asm")
ASSETS = os.path.join(ROOT, "assets", "hud", "battle")
MAPV, TILE0, TILE3 = 0x3C00, 0x1B0, 0x00
N_TILE0 = (0x2C0 - TILE0) // 3              # tiles a set may have
GREEN, WHITE, YELLOW, OLIVE, BLACK = (64, 144, 56), (252, 252, 252), (230, 210, 67), (161, 137, 19), (8, 8, 16)
FIXED = {4: OLIVE, 5: GREEN, 6: WHITE, 7: YELLOW}
FREE = (12, 13, 14, 15)
STATS = {n: [229 - s * (n - 1 - k) for k in range(n)] for n, s in ((2, 120), (3, 80), (4, 64), (5, 48))}
HEADS = {2: [38, 166], 3: [18, 106, 186], 4: [9, 64, 128, 192], 5: [6, 62, 110, 158, 206]}
HEAD_Y = 5
EXPR = (None, "e1", "e2", "e3", "e5")       # alive, dead, time up, cornered, winning (Unity's 0, 1, 2, 3, 5)
TEAMS = {1: (51, 120, 189), 2: (145, 30, 22)}   # Background_Team1 (entry 10, the pause's blue, is the closest that the heads show on), 2 (3 = the panel's green)
ROWS = (2, 9, 16)                           # lines of the three rows of 6 x 6 pictures
CELLS = (("", "KickBomb", "BombPass"), ("", "PunchBomb"), ("", "PowerGlove"),
         ("", "ControlBomb", "PierceBomb", "SearchBomb", "MagnetBomb"), ("", "DestructiblePass"),
         ("",) + tuple(f"Life{k}" for k in range(1, 10)))


def _img(name):
    return np.array(Image.open(os.path.join(ASSETS, name + ".png")).convert("RGBA")).astype(int)


def c15(c):
    return int(c[0]) >> 3 | int(c[1]) >> 3 << 5 | int(c[2]) >> 3 << 10


def _put(pic, a, x, y):
    for r, c in np.ndindex(a.shape[:2]):
        if a[r, c, 3] > 127 and 0 <= y + r < pic.shape[0] and 0 <= x + c < pic.shape[1]:
            pic[y + r, x + c] = a[r, c, :3]


def panel(n, dead=False):
    """The panel's 24 lines for n players, nothing in it but the numbers' strips (dead: a slot of a player out has none)."""
    p = np.zeros((24, 256, 3), int)
    p[:] = GREEN
    p[0], p[1], p[2], p[22], p[23] = BLACK, OLIVE, BLACK, YELLOW, OLIVE
    p[1:, :3], p[1:, 253:] = BLACK, BLACK
    p[2:22, 3], p[2:22, 4], p[2:22, 5] = OLIVE, YELLOW, BLACK
    p[2:22, 252], p[2:22, 251] = OLIVE, YELLOW
    p[1, 3:253], p[22, 4:252], p[23, 3:253] = OLIVE, YELLOW, OLIVE
    p[1:, 3] = OLIVE
    strip = _img("PrincipalItens 1")
    for k, x in enumerate(STATS[n]):
        if not dead:
            _put(p, strip, x, 15)
        if k < n - 1:
            p[2:22, x + 23], p[2:22, x + 24] = YELLOW, BLACK
    return p


def _number(d):
    return _img("Numbers")[:, 6 * ((d - 1) % 10):6 * ((d - 1) % 10) + 6]      # (1 to 9, 0)


def cell(col, row, name):
    """The 8 x 8 picture of a slot's item cell; row 2: its number ('-': dead)."""
    x = STATS[4][1] + 8 * col
    p = panel(4, name == "-")[8 * row:8 * row + 8, x:x + 8].copy()
    px, py = (2, 1, 0)[col], ROWS[row] - 8 * row
    if row == 2:
        if name == "F":
            _put(p, _img("FullFire"), px, py)
        elif name != "-":
            _put(p, _number(name), px, py)
    elif name.startswith("Life"):
        _put(p, _img("Life"), px, py)
        if int(name[4:]) > 1:
            k = int(name[4:])
            _put(p, _number(k), px, py)
    elif name and name != "-":
        _put(p, _img(name), px, py)
    return p


def _err(c, v):
    return hud._lab_err(c, v)


def _quant(p, pals):
    """(palette, 8 x 8 entries) of the picture in the palette ({entry: color word}) with the least error."""
    best = None
    for n, pal in enumerate(pals):
        idx, e = np.zeros(p.shape[:2], int), 0.0
        for c in {tuple(v) for v in p.reshape(-1, 3).tolist()}:
            i = 5 if c == GREEN else min((k for k in pal if k != 5), key=lambda k: _err(c, pal[k]))
            m = (p == c).all(-1)
            idx[m] = i
            e += _err(c, pal[i]) * m.sum()
        if best is None or e < best[0]:
            best = (e, n, idx)
    return best


def graphics():
    """(CGRAM entries, tiles 4bpp, cell words by [cell][code], {n: 3 x 32 map words}, {n: the slot of each column})."""
    p0 = {i: hud.P0[i] for i in (1, 2, 3, 8, 9, 10, 11)}
    p0.update({i: c15(c) for i, c in FIXED.items()})
    cells = [[cell(k % 3, k // 3, c) for c in names + (("-",) if k > 2 else ())] for k, names in enumerate(CELLS)]
    cells += [[cell(k, 2, c) for c in list(range(10)) + (["F"] if k == 1 else [])] + [cell(k, 2, "-")] for k in range(3)]
    # the four free colors: what the pictures miss most
    want = {}
    for p in itertools.chain(*cells):
        for c in map(tuple, p.reshape(-1, 3).tolist()):
            if c != GREEN:
                want[c] = want.get(c, 0) + 1
    for i in FREE:
        cost = {c: min(_err(c, v) for v in p0.values()) for c in want}
        p0[i] = c15(max(want, key=lambda g: sum(n * max(0, cost[c] - _err(c, c15(g))) for c, n in want.items())))
    tiles, words = [], {}

    def add(p):
        _, n, idx = _quant(p, [p0])
        t = encode_4bpp(idx)
        if t not in tiles:
            tiles.append(t)
        return tiles.index(t) | n << 10
    add(np.tile(np.array(GREEN), (8, 8, 1)))
    table = [[add(p) for p in names] for names in cells]
    maps, slots = {}, {}
    for n in STATS:
        pic = np.roll(panel(n), 3, axis=1)          # (column 0 = x 253-255 and 0-4)
        maps[n] = [add(pic[8 * r:8 * r + 8, 8 * c:8 * c + 8]) for r in range(3) for c in range(32)]
        ends = [(x + 3) // 8 + 3 for x in STATS[n]]     # a slot's columns end with its items'
        slots[n] = [next((k for k, e in enumerate(ends) if c < e), n - 1) for c in range(32)]
    if len(tiles) > N_TILE0:
        raise BuildError(f"battle HUD: {len(tiles)} tiles, at most {N_TILE0}")
    return p0, tiles, table, maps, slots


def clock():
    """2bpp tiles of the tab: blank, its left / right sides (2 each), bottom, then 0-9, the colon, no colon, the no-limit sign's two halves, 2 each."""
    dig = _img("TimerDigits")

    def enc(m):
        out = bytearray()
        for r in m:
            for b in (0, 1):
                out.append(sum((int(v) >> b & 1) << (7 - i) for i, v in enumerate(r)))
        return bytes(out)
    G, W, Y = 1, 2, 3

    def field():
        m = np.zeros((16, 8), int)              # the screen's lines 23-38
        m[1:10] = G
        m[10] = Y
        return m
    out = [enc(np.zeros((8, 8), int))]
    left = np.zeros((16, 8), int)
    left[1:11, 6], left[1:10, 7], left[10, 7] = Y, G, Y
    left[1, 4:7], left[2, 5] = Y, Y
    right = np.zeros((16, 8), int)
    right[1:11, 0] = Y
    right[1, 0:3], right[2, 1] = Y, Y
    sheets = [left, right]
    for k in range(10):
        a = dig[:, 7 * ((k - 1) % 10):7 * ((k - 1) % 10) + 7, 3] > 127       # (1 to 9, 0)
        m = field()
        m[2:9, 0:7][a] = W
        sheets.append(m)
    m = field()
    m[4:6, 3:5] = m[7:9, 3:5] = W
    sheets += [m, field()]
    sign = np.zeros((7, 16), bool)
    rows = ["..###....###....", ".#...#..#...#...", ".#....##....#...", ".#....##....#...", ".#...#..#...#...", "..###....###....", "................"]
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            sign[y, x] = c == "#"
    for h in (0, 1):
        m = field()
        m[2:9][sign[:, 8 * h:8 * h + 8]] = W
        sheets.append(m)
    for s in sheets:
        out += [enc(s[:8]), enc(s[8:])]
    return out


def heads(palettes, chars):
    """Each character's expressions as 4 tiles in its own colors (every skin's best entry)."""
    blob = b""
    for name, c in zip(hud.PORTRAITS, chars):
        pals = [[c15(x) for x in p] for p in palettes[c]]
        d = os.path.join(hud.ASSETS, "portraits", name)
        n = min(len(pals), len([f for f in os.listdir(d) if f.endswith(".png")]))
        width = min(len(p) for p in pals[:n])

        def best(cols):
            return min(range(1, width), key=lambda i: sum(_err(cols[s], pals[s][i]) for s in range(n)))
        for e in EXPR:
            sub = e or ("e0" if os.path.isdir(os.path.join(d, "e0")) else "")
            ims = [np.array(Image.open(os.path.join(d, sub, f"{s + 1}.png")).convert("RGBA"))[16:32, 8:24] for s in range(n)]
            idx, memo = np.zeros((16, 16), int), {}
            for y, x in np.ndindex(16, 16):
                if ims[0][y, x, 3] > 127:
                    k = tuple(tuple(int(v) for v in im[y, x, :3]) for im in ims)
                    if k not in memo:
                        memo[k] = best(k)
                    idx[y, x] = memo[k]
            blob += b"".join(encode_4bpp(idx[y:y + 8, x:x + 8]) for y in (0, 8) for x in (0, 8))
    return blob


def digits():
    """Each number of matches' white and dark masks over the head's last tile, 8 + 8 bytes."""
    a = _img("VictoriesCounter")
    out = bytearray()
    for k in range(10):
        d = a[:, 7 * k:7 * k + 7]
        for dark in (0, 1):
            for r in d:
                out.append(sum(1 << (7 - i) for i, v in enumerate(r) if v[3] > 127 and (v[:3].sum() < 200) == bool(dark)))
    return bytes(out)


def preview(path):
    pal, tiles, table, maps, slots = graphics()
    rgb = lambda v: tuple((v >> s & 31) * 255 // 31 for s in (0, 5, 10))
    out = np.zeros((4 * 26, 256, 3), np.uint8)
    for j, n in enumerate(STATS):
        m = [list(maps[n][32 * r:32 * r + 32]) for r in range(3)]
        for x in STATS[n]:
            for k, t in enumerate(table):
                m[k // 3][(x + 3) // 8 + k % 3] = t[min(len(t) - 1 - (k > 5), 1 + k)]
        for r, c in np.ndindex(3, 32):
            w = m[r][c]
            t = tiles[w & 0x3FF]
            for y, x in np.ndindex(8, 8):
                i = sum((t[o + 2 * y] >> (7 - x) & 1) << b for b, o in enumerate((0, 1, 16, 17)))
                v = pal.get(i, c15(GREEN))
                out[26 * j + 8 * r + y, (8 * c + x - 3) % 256] = rgb(v)
    Image.fromarray(out).resize((1024, 416), 0).save(path)


def apply(rb, palettes, chars, preview_to=None):
    pal, tiles, table, maps, slots = graphics()
    if preview_to:
        preview(preview_to)
    blob = heads(palettes, chars)
    regs = [r for r in rb.regions if r.startswith(("pad_", "free_", "bulk"))]
    head_at = []
    size = 128 * len(EXPR)
    for k, c in enumerate(chars):
        head_at.append(rb.alloc(regs, blob[size * k:size * k + size], f"Battle HUD: character {c}'s heads", align=2))
    t3 = clock()
    gfx = rb.alloc(regs, b"".join(tiles), "Battle HUD: panel tiles")
    gfx3 = rb.alloc(regs, b"".join(t3), "Battle HUD: clock tiles (BG3)")
    maps_at = rb.alloc(regs, b"".join(w.to_bytes(2, "little") for n in STATS for w in maps[n]), "Battle HUD: panel maps")
    dbs = lambda v: ",".join(str(x & 0xFF) for x in v)
    dws = lambda v: ",".join(f"${x:04X}" for x in v)
    at, cellw = [], []
    for t in table:
        at.append(2 * len(cellw))
        cellw += t
    lut = {c: k for k, c in enumerate(chars)}
    region = max(regs, key=lambda r: rb.regions[r].free())
    start = rb.regions[region].cursor
    full = lambda per: [v for n in STATS for v in (per[n] + [0] * (5 - n))]
    defs = dict(ORG=f"${start:06X}", GFX=f"${gfx:06X}", NT=str(len(tiles)), GFX3=f"${gfx3:06X}", GFX3N=str(16 * len(t3)),
                MAPS=f"${maps_at:06X}", TILE0=f"${TILE0:04X}", SLOTOF=dbs(v for n in STATS for v in slots[n]),
                CELLAT=dbs(at), CELLW=dws(cellw), SX=dbs(full({n: [(x + 3) // 8 for x in STATS[n]] for n in STATS})),
                HX=dbs(full(HEADS)), YLO=str(pal[7] & 0xFF), DIGITS=dbs(digits()),
                HEADLO=dws(a & 0xFFFF for a in head_at), HEADBK=dbs(a >> 16 for a in head_at),
                CHARAT=dbs(lut.get(c, 0) for c in range(16)),
                PALN=str(2 * 8), PALI=dws(2 * i for i in (4, 5, 6, 7) + FREE),
                PALV=dws([pal[4], c15(GREEN), pal[6], pal[7]] + [pal[i] for i in FREE]),
                TEAMC=dbs([10, min(pal, key=lambda i: _err(TEAMS[2], pal[i]))]))
    runs, s = asar.assemble_into(rb.d, ASM, defs)
    code = bytearray(rb.d[off(start):off(s["end"])])
    for o, x in runs:
        if not (off(start) <= o and o + len(x) <= off(s["end"])):
            raise BuildError("battle_hud.asm wrote outside its section")
        code[o - off(start):o - off(start) + len(x)] = x
    if rb.alloc(region, bytes(code), "Battle HUD (asm/battle_hud.asm)") != start:
        raise BuildError("battle HUD: code moved")
    jsl = lambda a: b"\x22" + s[a].to_bytes(3, "little")
    rb.patch(0xC5117C, bytes.fromhex("AF 5D 62 7E 89 01 F0 05 20 8F 11 80 03 20 1F 12"),
             jsl("bh_pre") + bytes.fromhex("20 1F 12") + jsl("bh_load") + bytes.fromhex("80 03 EA EA EA"), "Battle HUD: heads, panel (teams too)")
    rb.patch(0xC51230, bytes.fromhex("8A 0A"), bytes([0x80, 0x23]), "Battle HUD: SB5's numbers of matches won")
    now = bytes(rb.d[off(0xC5129B):off(0xC5129B) + 4])
    rb.patch(0xC5129B, now, jsl("bh_head"), "Battle HUD: a head's own tiles and place")
    rb.patch(0xC512AA, bytes([0xA9, 0x14]), bytes([0xA9, HEAD_Y + 17]), "Battle HUD: the heads' line")
    rb.patch(0xC512C2, bytes([0xDA]), bytes([0x6B]), "Battle HUD: SB5's head of a player out")
    rb.patch(0xC50C3E, bytes.fromhex("C2 20 A9 E0 22"), jsl("bh_clock") + b"\x6B", "Battle HUD: the clock")
    rb.patch(0xC503E7, bytes.fromhex("A9 EA 22"), bytes.fromhex("A9 00 00"), "Battle HUD: SB5's colon")
    rb.patch(0xC5055F, bytes.fromhex("A9 49 22 0F 18 C0"), bytes.fromhex("80 04 EA EA EA EA"), "Battle HUD: SB5's HUD tiles")
    rb.patch(0xC50575, bytes.fromhex("A9 04"), bytes([0x80, 0x39]), "Battle HUD: SB5's panel and clock picture")
    for at in (0xE2DA75, 0xE2DA98):            # TIME UP! and its neighbour: BG3 palette 6 (the pause's reds), 3 is the HUD's now
        rb.patch(at, b"\x2C", b"\x38", "Battle: TIME UP!'s colors")
    now = bytes(rb.d[off(0xC0F140):off(0xC0F140) + 4])
    if now[0] != 0x22:
        raise BuildError("battle HUD: no JSL in the battle's IRQ")
    rb.patch(0xC0F140, now, jsl("bh_irq"), "Battle HUD: its lines' scrolls")
    rb.patch(0xC0F153, bytes([0x15]), bytes([0x16]), "Battle HUD: a line taller than SB5's")
    rb.patch(0xC0F195, bytes([0x17]), bytes([0x18]), "Battle HUD: the next IRQ")
    return dict(tiles=len(tiles), code=len(code), heads=len(blob), syms=s, at=head_at, lut=[lut.get(c, 0) for c in range(16)])
