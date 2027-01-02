"""The end of a Battle round as SB6 Unity's, in place of SB5's score board and victory scene (mode 5):
* BattleRoundWinScoreboardOverlay / Presenter: SCOREBOARD slides up over black in 0.5 s, its jingle, a row a player (head, trophies),
  the winner's new trophy a second later, 2 s more (A / START: on);
* BattleWinMatchOverlay, once the match is won: the board goes up, the crowd's wave comes from below, the winners walk to the middle and
  the others to the sides, VICTORY! falls in, 19 s (A / START);
* BattleDrawOverlay, a draw or the time up: D R A W fall one after the other, 3 s.
Art: assets/battle/win (Unity's Resources/HUD; Crowd.png = WinMatch/Recolors, a row a color). asm/battle_win.asm plays them.

Layers: BG1 the scenes (victory from map row 28 on, the draw's from row 0), BG2 the table, sprites for the rest. BG palette 0 = backgrounds and table,
1-7 = the crowd: 14 colors of bomber in two sets of tiles (colors 8-11, 12-15), the two left drawn with the nearest colors of a palette."""
import itertools
import os
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .. import asar
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import unpack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "battle_win.asm")
ART = os.path.join(ROOT, "assets", "battle", "win")
FONT = os.path.join(ROOT, "assets", "achievements", "PressStart2P-Regular.ttf")
FPS = 60.0988
MODE_ENTRY = 0xC60000 + 3 * 4                          # mode 5 of the mode table
GRID, CELL, TEXT = (206, 223, 195), (13, 84, 38), (255, 255, 255)
OBJ = 0x100                                            # the sprites' tiles: the second half (pages 8-15)
P_TITLE, P_TROPHY, P_TEXT = 0, 6, 7                    # OBJ palettes (1-5: the seats')
WAVE = [(1, 0), (2, 1), (3, 2), (3, 3), (3, 4), (4, 5), (5, 6), (5, 5), (4, 4), (3, 3), (3, 2), (2, 1), (1, 0)]   # (picture, pixels up)
VICTORY_Y = 50                                         # VictoryTextTargetYOffset


def _img(name):
    return np.array(Image.open(os.path.join(ART, name + ".png")).convert("RGBA"))


def c15(c):
    return (int(c[0]) * 31 + 127) // 255 | (int(c[1]) * 31 + 127) // 255 << 5 | (int(c[2]) * 31 + 127) // 255 << 10


def err(a, b):
    return sum(w * (int(x) - int(y)) ** 2 for w, x, y in zip((3, 4, 2), a, b))


class Tiles:
    """Unique 8 x 8 tiles of indexes; `first` = its first tile's number."""
    def __init__(self, first=0):
        self.first, self.at, self.data = first, {}, []

    def add(self, t):
        k = t.astype(np.uint8).tobytes()
        if k not in self.at:
            self.at[k] = len(self.data)
            self.data.append(encode_4bpp(t.astype(np.uint8)))
        return self.first + self.at[k]

    def grid(self, a):
        return [[self.add(a[y:y + 8, x:x + 8]) for x in range(0, a.shape[1], 8)] for y in range(0, a.shape[0], 8)]


class Cells:
    """A sheet of 16 x 16 sprites, 8 a row; empty ones are $FFFF."""
    def __init__(self):
        self.at, self.cells = {}, []

    def add(self, c):
        if not c.any():
            return 0xFFFF
        k = c.tobytes()
        if k not in self.at:
            self.at[k] = len(self.cells)
            self.cells.append(c)
        n = self.at[k]
        return OBJ + n % 8 * 2 + n // 8 * 32

    def cut(self, a):
        """[(x, y, tile)] of picture `a` (indexes)."""
        h, w = -(-a.shape[0] // 16) * 16, -(-a.shape[1] // 16) * 16
        b = np.zeros((h, w), np.uint8)
        b[:a.shape[0], :a.shape[1]] = a
        out = [(x, y, self.add(b[y:y + 16, x:x + 16].copy())) for y in range(0, h, 16) for x in range(0, w, 16)]
        return [c for c in out if c[2] != 0xFFFF]

    def reserve(self, n):
        first = len(self.cells)
        self.cells += [np.zeros((16, 16), np.uint8)] * n
        return [OBJ + k % 8 * 2 + k // 8 * 32 for k in range(first, first + n)]

    def sheet(self):
        rows = -(-len(self.cells) // 8)
        a = np.zeros((16 * rows, 128), np.uint8)
        for n, c in enumerate(self.cells):
            a[n // 8 * 16:n // 8 * 16 + 16, n % 8 * 16:n % 8 * 16 + 16] = c
        return b"".join(encode_4bpp(a[y:y + 8, x:x + 8]) for y in range(0, a.shape[0], 8) for x in range(0, 128, 8))


def _index(a, pal):
    """Indexes 1.. of a picture's opaque colors, added to `pal`."""
    out = np.zeros(a.shape[:2], np.uint8)
    for y, x in np.ndindex(out.shape):
        if a[y, x, 3] > 127:
            c = tuple(int(v) for v in a[y, x, :3])
            if c not in pal:
                pal.append(c)
            out[y, x] = pal.index(c) + 1
    if len(pal) > 15:
        raise BuildError(f"battle_win: {len(pal)} colors")
    return out


def _pad(pal, clear=(0, 0, 0)):
    return [c15(clear)] + [c15(c) for c in pal] + [0] * (15 - len(pal))


def crowd(tiles):
    """-> ([7 palettes], [palette of each of 16 colors], words of each [color][step][top 4, bottom 4])."""
    sheet = _img("Crowd")
    pic = lambda s, n: sheet[16 * s:16 * s + 16, 16 * n - 16:16 * n, :3]
    used = [{tuple(int(v) for v in c) for n in range(1, 6) for c in pic(s, n).reshape(-1, 3)} for s in range(16)]
    shared = sorted(set.intersection(*used) - {(0, 0, 0)})
    # every color's own shades, in the order of the first one's (the recolors have the same drawing)
    keys = sorted(used[0] - set(shared) - {(0, 0, 0)})
    keys.remove((176, 176, 176))                       # (in few pixels: as the shade beside it)
    first = np.concatenate([pic(0, n) for n in range(1, 6)], 1).reshape(-1, 3)

    def own(s):
        mine = np.concatenate([pic(s, n) for n in range(1, 6)], 1).reshape(-1, 3)
        return [tuple(int(v) for v in mine[np.nonzero((first == k).all(1))[0][0]]) for k in keys]
    shades = [own(s) for s in range(16)]
    near = lambda s, a, b: sum(min(err(c, d) for d in [*shared, *shades[a], *shades[b]]) for c in shades[s])
    extra = {c: min((near(c, a, b), a, b) for a, b in itertools.combinations([i for i in range(16) if i != c], 2)) for c in range(16)}
    best = None
    for c, d in itertools.combinations(range(16), 2):
        (e, a, b), (f, g, h) = extra[c], extra[d]
        if not {a, b} & {g, h, c, d} and not {g, h} & {c, d} and (best is None or e + f < best[0]):
            best = (e + f, (a, b, c), (g, h, d))
    trios = best[1:]
    left = [s for s in range(16) if not any(s in t for t in trios)]
    groups = [*trios, *zip(left[::2], left[1::2])]
    pals, of, words = [], [0] * 16, [None] * 16
    for p, g in enumerate(groups):
        pal = [*shared, *shades[g[0]], *shades[g[1]]]
        pals.append(_pad(pal))
        for k, s in enumerate(g):
            lut = {(0, 0, 0): 0, **{c: i + 1 for i, c in enumerate(shared)}}
            for i, c in enumerate(shades[s]):
                lut[c] = 1 + len(shared) + 4 * k + i if k < 2 else 1 + min(range(15), key=lambda j: err(pal[j], c))
            gray = tuple(int(v) for v in sheet[0:16, 0:80, :3].reshape(-1, 3)[0] * 0 + 176)
            at = np.nonzero((first == gray).all(1))[0]
            mine = np.concatenate([pic(s, n) for n in range(1, 6)], 1).reshape(-1, 3)
            lut.setdefault(tuple(int(v) for v in mine[at[0]]), lut[shades[s][keys.index((160, 152, 160))]])
            cells = {n: np.array([[lut[tuple(int(v) for v in c)] for c in r] for r in pic(s, n)], np.uint8) for n in range(1, 6)}
            of[s], words[s] = p + 1, []
            for n, up in WAVE:
                a = cells[n]
                mid = np.concatenate([a[up:], a[:up]])
                low = np.concatenate([a[up:], np.zeros((up, 16), np.uint8)])
                words[s].append([t | (p + 1) << 10 for c in (mid, low) for t in (tiles.add(c[:8, :8]), tiles.add(c[8:, :8]), tiles.add(c[:8, 8:]), tiles.add(c[8:, 8:]))])
    return pals, words, trios


def table(tiles, pal):
    """The board's grid: words of 7 tile rows (two rows of 28 px) of 4 columns, of the line on their left, of the rows over and under it, labels."""
    for c in (GRID, CELL, TEXT):
        if c not in pal:
            pal.append(c)
    g, c, w = (pal.index(x) + 1 for x in (GRID, CELL, TEXT))
    a = np.full((56, 32), c, np.uint8)
    a[:, 31] = g
    a[[27, 55]] = g
    left = np.zeros((56, 8), np.uint8)
    left[:, 7] = g
    top = np.zeros((8, 8), np.uint8)
    top[7] = g
    corner = np.zeros((8, 8), np.uint8)
    corner[7, 7] = g
    end, endl = a[24:32].copy(), left[24:32].copy()
    end[4:], endl[4:] = 0, 0
    row = lambda x: [v for r in tiles.grid(x) for v in r]
    font = ImageFont.truetype(FONT, 8)
    labels = []
    for ch in "12345P":
        im = Image.new("1", (8, 8))
        ImageDraw.Draw(im).text((0, 0), ch, font=font, fill=1)
        m = np.array(im)
        for y in (10, 38):                             # (even row: tiles 1-2, odd: 4-5)
            b = np.full((16, 8), c, np.uint8)
            b[y % 8:y % 8 + 8][m] = w
            labels += row(b)
    return dict(CELL4=row(a), LEFTW=row(left), TOPW=row(corner) + row(top), ENDW=row(endl) + row(end), LABELW=labels)


def smooth(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def bounce(t):
    for d, a, k in ((1, 0, 0), (2, 1.5, .75), (2.5, 2.25, .9375), (99, 2.625, .984375)):
        if t < d / 2.75:
            return 7.5625 * (t - a / 2.75) ** 2 + k


def build():
    bg, pal0 = Tiles(), []
    bg.add(np.zeros((8, 8), np.uint8))
    scene = _img("WinMatchBackground")
    draw = _img("DrawBackground")
    opaque = lambda a: np.where((a[..., :3].sum(-1) == 0)[..., None], 0, a)
    s_idx = np.zeros((232, 256), np.uint8)
    s_idx[1:225] = _index(opaque(scene), pal0)         # (a pixel lower: the wall on a tile, the crowd too)
    keep = Tiles(0)
    pals, words, trios = crowd(bg)
    t = table(bg, pal0)
    low = bg.grid(s_idx[160:232])
    pal1 = []                                          # the draw's own: palette 0 of its scene
    d_idx = _index(opaque(draw), pal1)
    dt = Tiles()
    dt.add(np.zeros((8, 8), np.uint8))
    dmap = [w for r in dt.grid(d_idx) for w in r]
    if len(bg.data) > 512:
        raise BuildError(f"battle_win: {len(bg.data)} background tiles")
    smap = []
    for y in range(20):
        smap += [words[x // 2][0][(4 if y >= 18 else 0) + y % 2 + 2 * (x % 2)] for x in range(32)]
    smap += [w for r in low for w in r]
    # sprites: the board's
    a = Cells()
    f = [_img("ScoreboardAnimated")[16 * k:16 * k + 16] for k in range(4)]
    kinds, title = [], np.zeros((16, 158), np.uint8)
    for y, x in np.ndindex(16, 158):
        k = tuple(tuple(int(v) for v in p[y, x]) for p in f)
        if k[0][3] > 127:
            if k not in kinds:
                kinds.append(k)
            title[y, x] = kinds.index(k) + 1
    tpals = [_pad([k[n][:3] for k in kinds]) for n in range(4)]
    title = [(x, y, c) for x, y, c in a.cut(title)]
    tro, pt = _img("Trophy"), []
    frames = []
    for k in range(13):
        cut = {(x, y): c for x, y, c in a.cut(_index(tro[:, 26 * k:26 * k + 26], pt))}
        frames += [cut.get((x, y), 0xFFFF) for y in (0, 16) for x in (0, 16)]
    heads = a.reserve(5)
    v, pv = Cells(), []
    text = v.cut(_index(_img("Victory"), pv))
    w, pw = Cells(), []
    letters, x0 = [], None
    ims = [_img(c) for c in "DRAW"]
    x0 = round((256 - sum(i.shape[1] for i in ims) - 9) / 2)
    for i in ims:
        h = i.shape[0]
        y = 224 - (round(224 * .55) + 5) - h // 2
        letters.append([(x0 + x, y + yy, c) for x, yy, c in w.cut(_index(i, pw))])
        x0 += i.shape[1] + 3
    for name, c in (("board", a), ("victory", v), ("draw", w)):
        if len(c.cells) > 64:
            raise BuildError(f"battle_win: {len(c.cells)} sprites of 16 x 16 for the {name}")
    return dict(bg=b"".join(bg.data), nbg=len(bg.data), smap=smap, pals=[_pad(pal0)] + pals, words=words, table=t, trios=trios,
                dbg=b"".join(dt.data), dmap=dmap, dpal=_pad(pal1), title=title, tpals=tpals, frames=frames, trophy=_pad(pt), heads=heads,
                board=a.sheet(), victory=v.sheet(), text=text, tpal=_pad(pv), letters=letters, drawn=w.sheet(), wpal=_pad(pw))


def apply(rb, hud_heads, at, won):
    """`hud_heads`: battle_hud.apply's result (heads), `at`: the jump of the menus' op to it (battle_menu.asm bw_vec), `won`: the routine that keeps the stage won.
    Returns the code's bytes."""
    d = build()
    regs = lambda n: sorted((r for r in rb.regions if r.startswith(("pad_", "free_", "sb1_f", "title_f", "stream_", "music_", "obj_f"))
                             and rb.regions[r].cursor >> 16 >= 0xC6 and rb.regions[r].free() >= n), key=lambda r: rb.regions[r].free())
    defs, places, work = {}, {}, unpack.UNPACK_BASE
    dw = lambda v: struct.pack(f"<{len(v)}H", *(x & 0xFFFF for x in v))
    put = lambda name, blob, to: defs.update(unpack.defs(name, unpack.store(rb, regs(1), blob, to, "Battle's end: " + name)))
    half = 0x2000
    for k in range(0, len(d["bg"]), half):
        put(f"BG{k // half}", d["bg"][k:k + half], work + k)
    here = work + len(d["bg"])
    for name, blob in (("SMAP", dw(d["smap"])), ("BOARD", d["board"]), ("VICT", d["victory"])):
        put(name, blob, here)
        defs[name + "_LEN"] = str(len(blob))
        here += len(blob)
    here = work
    for name, blob in (("DBG", d["dbg"] + dw(d["dmap"])), ("DSPR", d["drawn"])):
        put(name, blob, here)
        defs[name + "_LEN"] = str(len(blob))
        here += len(blob)
    defs["DBG_TILES"] = str(len(d["dbg"]))
    region = max((r for r in rb.regions if r.startswith(("pad_", "free_")) and rb.regions[r].cursor >> 16 >= 0xC6), key=lambda r: rb.regions[r].free())
    code = rb.regions[region].cursor
    dws = lambda v: ",".join(f"${x & 0xFFFF:04X}" for x in v)
    dbs = lambda v: ",".join(str(x & 0xFF) for x in v)
    spr = lambda v, p: dws(y for x, yy, c in v for y in (x, yy, c | p << 9 | 0x3000))
    f = lambda s: round(s * FPS)
    start = [round(a + .5) for a in (47.5, 37.5)]
    slide, scroll, walk, drop = f(.5), f(1), f(1.4), f(1.25)
    letter = f(.25)
    full = [len(x) for x in d["letters"]]
    from .battle_menu import C, S
    defs.update({f"C_{k}": str(v) for k, v in C.items()}, S_STAGE=str(S["STAGE"]))
    defs.update(ORG=f"${code:06X}", BG_LEN=str(len(d["bg"])), WON=f"${won:06X}",
                PALS=dws(v for p in d["pals"] for v in p), DPAL=dws(d["dpal"]), TPALS=dws(v for p in d["tpals"] for v in p),
                TROPAL=dws(d["trophy"]), VPAL=dws(d["tpal"]), WPAL=dws(d["wpal"]),
                TITLE=dws(y for x, yy, c in d["title"] for y in (x + 49, yy + 10, c | P_TITLE << 9 | 0x3000)), NTITLE=str(len(d["title"])),
                TROPHY=dws(c if c == 0xFFFF else c | P_TROPHY << 9 | 0x3000 for c in d["frames"]), HEADT=dws(d["heads"]),
                TEXT=spr([(x + 128 - 80, y + 112 - VICTORY_Y - 27, c) for x, y, c in d["text"]], P_TEXT), NTEXT=str(len(d["text"])),
                LETTERS=spr([c for lt in d["letters"] for c in lt], P_TEXT), LETN=dbs(full), NLETTERS=str(sum(full)),
                SLIDE=dbs(round(224 * (1 - smooth(t / slide))) for t in range(slide + 1)), NSLIDE=str(slide),
                SCROLL=dbs(round(225 * smooth(t / scroll)) for t in range(scroll + 1)), NSCROLL=str(scroll),
                WALK=dbs(round(128 * smooth(t / walk)) for t in range(walk + 1)), NWALK=str(walk),
                DROPX=dbs(round(start[0] * (1 - smooth(t / drop))) for t in range(drop + 1)),
                DROPY=dbs(round(start[1] * (1 - bounce(t / drop))) for t in range(drop + 1)), NDROP=str(drop),
                FALL=dbs(round(168 * (1 - smooth(t / letter))) for t in range(letter + 1)), NFALL=str(letter),
                FEET="203", REVEAL=str(slide + f(1)), BOARDEND=str(slide + f(3)), WINEND=str(f(19.02) - 60),
                COLW=dws(t for s in d["words"] for c in s for t in c), COLAT=dws(208 * s for s in range(16)),
                STEPAT=dws(16 * k for k in range(13)), COLDELAY=dbs(12 + round(i * .13 * FPS) for i in range(16)),
                **{k: dws(v) for k, v in d["table"].items()},
                HEADLO=dws(a & 0xFFFF for a in hud_heads["at"]), HEADBK=dbs(a >> 16 for a in hud_heads["at"]), CHARAT=dbs(hud_heads["lut"]))
    runs, s = asar.assemble_into(rb.d, ASM, defs)
    out = bytearray(rb.d[off(code):off(s["end"])])
    for o, x in runs:
        if not (off(code) <= o and o + len(x) <= off(s["end"])):
            raise BuildError("battle_win.asm wrote outside its section")
        out[o - off(code):o - off(code) + len(x)] = x
    if rb.alloc(region, bytes(out), "Battle's end: score board, victory, draw (asm/battle_win.asm)") != code:
        raise BuildError("battle_win: code moved")
    rb.patch(at, bytes(rb.d[off(at):off(at) + 4]), b"\x5C" + rb.le24(s["bw_op"]), "Battle menus' op: the end of a round")
    record(rb, regs, s)
    return dict(code=len(out), tiles=d["nbg"], trios=d["trios"], syms=s)


def record(rb, regs, s):
    """Mode 5's record (script handlers, tasks): SB5's own start of the score board, then ours."""
    from .battle_menu import OP
    op = lambda n: bytes([0xFF, 0x1A, OP, n])
    le = rb.le24
    parts = dict(h1=bytes(rb.d[off(0xC67500):off(0xC67522)]) + b"\0", h4=bytes.fromhex("13 60 00"), h2=op(0x16) + b"\0", h6=op(0x17) + b"\0", none=b"\0",
                 # $1037: 1 = the match is over (mode 4), else the next round ($C6:8108 = SB5's way to it)
                 t8=op(0x18) + bytes.fromhex("5D 37 10 86 01 49 04 0F 04 45 04 24 08 81 C6 00"))
    blob, where = bytearray(), {}
    for k, v in parts.items():
        where[k] = len(blob)
        blob += v
    size = len(blob) + 40
    region = regs(size)[0]
    base = rb.regions[region].cursor
    p = lambda k: le(base + where[k])
    handlers = len(blob)
    blob += b"\x01" + p("h1") + b"\x04" + p("h4") + b"\x02" + p("h2") + b"\x06" + p("h6") + b"\0"
    tasks = len(blob)
    blob += b"\x07" + p("none") + b"\x08" + p("t8") + b"\0"
    rec = len(blob)
    blob += le(base + handlers) + le(base + tasks) + bytes(3)
    if rb.alloc(region, bytes(blob), "Battle's end: mode 5's record") != base:
        raise BuildError("battle_win: the record moved")
    rb.patch(MODE_ENTRY, le(0xC674DA), le(base + rec), "mode 5: SB6's score board, not SB5's")
    # a draw ($1D1E & $22) leaves the arena for mode 5, $7E:35C2 = $FF
    rb.patch(0xC53AFC, bytes.fromhex("AD 2F 10 C9 0D 90 E7 C9 74 B0 E3"),
             b"\x22" + le(s["bw_draw"]) + bytes.fromhex("B0 E8 EA EA EA EA EA"), "a Battle round without a winner: the DRAW screen")
