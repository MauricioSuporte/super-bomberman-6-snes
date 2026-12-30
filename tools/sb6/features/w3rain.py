"""3-1's rain (SB6 Unity's Stage31RainEffect), on BG3 (asm/w3stage.asm w3s_rain, its NMI part).

Unity: 36 drops a second over the room, each a 4 x 8 streak (slope 1:2, top right to bottom left) falling 40-120 pixels at 240
pixels a second, over everything; one that lands on free water leaves a ripple (7 x 5, 4 pictures of 0.06 s).

Here the stage's BG3 (its field rows 5-27 are blank but for the start's "STAGE 3-1", TEXT: a frame's words there come last and
are not sent until the fight starts; it rains on during the pause, as Unity's, but not on the pause menu's panel) shows it with two palettes the HUD already
has in CGRAM (no new color): 7's entry 2 (232, 240, 248: Unity's drop color) and 2's entry 3 (120, 192, 248: its fainter
pixels). A drop moves 4 x 2 pixels a frame, so it goes through the same few places of the 8 x 8 grid: its tiles are drawn
once. The build lays out LOOP frames of rain that repeat (no two drops in a tile at once) and stores, per frame, only the
map words that change, as [VRAM address, word]: one DMA of mode 4 ($2116-$2119) sends them, no CPU loop. The ripples are
apart: their cell must be free (no soft block, bomb...), tested when drawn.
"""
import os
import random

from ..rombuild import BuildError
from . import pause

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
STAGES = os.path.join(ROOT, "assets", "stages")
DROP = ["...:", "...+", "..+.", "..#.", ".#..", ".#..", "#...", "#..."]        # (Unity's DropArt / SplashArt)
SPLASH = [
    [".......", ".......", "...#...", "..#.#..", "......."],
    ["..#.#..", ".......", ".#...#.", "..###..", "......."],
    [".......", ".......", "..+++..", ".+...+.", "..+++.."],
    [".......", ".......", ".::.::.", ":.....:", ".::.::."]]
SPLASH_FRAMES = (4, 3, 4, 4)       # 0.06 s each
LOOP = 160                         # frames before it repeats
DROPS = 96                         # in the loop: 36 a second
FALL = (40, 120)
STEP = 4                           # pixels down a frame (half of it left)
LANDINGS = [(3, 3), (4, 5), (4, 3), (3, 5)]      # where in an 8 x 8 tile a drop lands (its ripple then fits the tile)
TEXT = (range(11, 21), range(14, 16))   # "STAGE 3-1" (columns, rows): no ripple there
PANEL = (range(pause.LEFT, pause.RIGHT + 1), range(pause.TOP, pause.BOTTOM + 1))      # the pause menu
ROWS = (5, 28)                     # BG3 rows: 2-4 are the HUD's
MAP = 0x4000                       # BG3's map (VRAM word)
TILE = 0x1A0                       # its tiles (BG3 chr $5000): $1A0 on, other screens' leftovers in a stage
TILES_MAX = 0x30
CHR = 0x5000
WHITE, BLUE = (7, 2), (2, 3)       # BG3 palette, color
PRIO = 0x2000
BLANK = PRIO
SEED = 31
ENTRY = 6                          # a ripple: VRAM address, word, cell ($7E:1052 index)
REGION = "title_fc"                # (34 KB left there; the small regions are the later features')


class _Tiles:
    def __init__(self):
        self.list, self.ids = [], {}

    def word(self, marks):
        """BG3 map word of an 8 x 8 tile's marks {(x, y): '#+:'}: white when it holds the streak's body, light blue when
        only its fainter pixels."""
        if not marks:
            return None
        body = sum(v == "#" for v in marks.values())
        pal, col = WHITE if body else BLUE
        px = frozenset((p for p, v in marks.items() if not (body and v == ":")))
        k = (px, col)
        if k not in self.ids:
            self.ids[k] = len(self.list)
            self.list.append(k)
        return PRIO | pal << 10 | (TILE + self.ids[k])

    def data(self):
        out = bytearray()
        for px, col in self.list:
            for y in range(8):
                row = sum(0x80 >> x for x in range(8) if (x, y) in px)
                out += bytes([row if col & 1 else 0, row if col & 2 else 0])
        return bytes(out)


def _place(art, x0, y0):
    """{(tile column, row): marks} of a picture drawn with its top left at (x0, y0)."""
    out = {}
    for j, line in enumerate(art):
        for i, v in enumerate(line):
            if v != ".":
                x, y = x0 + i, y0 + j
                out.setdefault((x >> 3, y >> 3), {})[(x & 7, y & 7)] = v
    return out


def _water():
    """Cells ($7E:1052 index) of open water: moving in the field's pictures, not under the roof."""
    import numpy as np
    from PIL import Image
    a, b = (np.asarray(Image.open(os.path.join(STAGES, f"sb6_3-1{s}_field.png")).convert("RGB")).astype(int) for s in ("", "_w3"))
    roof = np.asarray(Image.open(os.path.join(STAGES, "sb6_3-1_roof.png")).convert("RGBA"))[..., 3] > 0
    moves = np.abs(a - b).sum(2) > 0
    out = set()
    for r in range(13):
        for c in range(16):
            box = np.s_[16 * r:16 * r + 16, 16 * c + 16:16 * c + 32]
            if moves[box].size and moves[box].sum() >= 180 and not roof[box].any():
                out.add(16 * r + c)
    return out


def build():
    """(frames: [(flight entries [(VRAM, word)], ripple entries [(VRAM, word, cell)])] * LOOP, tiles)."""
    rnd = random.Random(SEED)
    tiles, water = _Tiles(), _water()
    busy = [dict() for _ in range(LOOP)]          # per frame: tile -> flight word, None = a ripple's
    ripples = [[] for _ in range(LOOP)]
    erase = [set() for _ in range(LOOP)]
    for n in range(DROPS):
        t0 = int(n * LOOP / DROPS)
        for _ in range(4000):
            mx, my = rnd.choice(LANDINGS)
            x, y = 8 * rnd.randrange(0, 32) + mx, 8 * rnd.randrange(*ROWS) + my
            fall = rnd.randrange(FALL[0], FALL[1] + 1, STEP)
            path = {}                             # (frame, tile) -> word
            steps = fall // STEP
            for f in range(steps):
                left = fall - f * STEP
                for tile, marks in _place(DROP, x + left // 2, y - left - 7).items():
                    if 0 <= tile[0] < 32 and ROWS[0] <= tile[1] < ROWS[1]:
                        path[(t0 + f) % LOOP, tile] = tiles_word(tiles, marks)
            end = t0 + steps
            # screen line = BG3 line - 1 (scroll 0); a cell's top left = (16 c + 8, 16 r + 20)
            c, r = (x - 8) >> 4, (y - 1 - 20) >> 4
            cell, at = 16 * r + c, (x >> 3, y >> 3)
            splash = 0 <= c < 16 and 0 <= r < 13 and cell in water \
                and not _text(at)
            hold = [((end + k) % LOOP, at) for k in range(sum(SPLASH_FRAMES) + 1)] if splash else []
            if not path or any(tl in busy[f] for f, tl in list(path) + hold) or set(path) & set(hold):
                continue
            for (f, tl), w in path.items():
                busy[f][tl] = w
            for f, tl in hold:
                busy[f][tl] = None
            if splash:
                k = end
                for art, d in zip(SPLASH, SPLASH_FRAMES):
                    marks, = _place(art, x - 3, y - 3).values()
                    ripples[k % LOOP].append((at, tiles_word(tiles, marks), cell))
                    k += d
                erase[k % LOOP].add(at)
            break
        else:
            raise BuildError("3-1's rain: no room for a drop")
    if len(tiles.list) > TILES_MAX:
        raise BuildError(f"3-1's rain: {len(tiles.list)} tiles ({TILES_MAX} at most)")
    va = lambda tl: MAP + 32 * tl[1] + tl[0]
    frames = []
    for t in range(LOOP):
        now = {k: w for k, w in busy[t].items() if w is not None}
        old = {k: w for k, w in busy[t - 1].items() if w is not None}
        diff = {k: BLANK for k in old if k not in now}
        diff.update({k: BLANK for k in erase[t]})
        diff.update({k: w for k, w in now.items() if old.get(k) != w or k in erase[t]})
        frames.append(([(va(k), w) for k, w in sorted(diff.items(), key=lambda e: (zone(e[0]), e[0][1], e[0][0]))],
                       [(va(k), w, c) for k, w, c in sorted(ripples[t], key=lambda e: zone(e[0]))]))
    return frames, tiles.data()


def _text(tl):
    return tl[0] in TEXT[0] and tl[1] in TEXT[1]


def zone(tl):
    """0 out of the pause menu's panel, 1 in it, 2 on the start's text (in it too): the order of a frame's words."""
    return 2 if _text(tl) else int(tl[0] in PANEL[0] and tl[1] in PANEL[1])


def tiles_word(tiles, marks):
    return tiles.word(marks)


def apply(rb):
    """Allocates the rain's data; the defines of asm/w3stage.asm's rain part."""
    frames, chr_ = build()
    n = len(chr_) // 16
    w = lambda v: v.to_bytes(2, "little")
    body, tab = bytearray(), []
    at_zone = lambda a: zone(((a - MAP) % 32, (a - MAP) // 32))
    for fl, rp in frames:
        o, r = len(body), len(body) + 4 * len(fl)
        tab += [o, o + 4 * sum(at_zone(e[0]) < 1 for e in fl), o + 4 * sum(at_zone(e[0]) < 2 for e in fl), r,
                r + ENTRY * sum(at_zone(e[0]) < 1 for e in rp)]
        body += b"".join(w(a) + w(v) for a, v in fl)
        body += b"".join(w(a) + w(v) + w(c) for a, v, c in rp)
    tab.append(len(body))
    head = 2 * len(tab)
    blob = len(chr_) + head + len(body)
    from . import unpack, world3
    at = unpack.stage_put(world3.FIRST, bytes(blob), "World 3: 3-1's rain (features/w3rain.py): tiles, frames")
    if (at & 0xFFFF) + blob > 0x10000:
        raise BuildError("3-1's rain crosses a bank")
    base = (at & 0xFFFF) + len(chr_) + head       # [a frame's entries, those on the panel, on the text, its ripples, those on the panel] ... the last one's end
    tab = b"".join(w(base + a) for a in tab)
    unpack.stage_write(world3.FIRST, at, chr_ + tab + body)
    most = max(4 * len(f) + 6 * len(r) for f, r in frames)
    print(f"3-1's rain: {DROPS} drops in {LOOP} frames, {n} BG3 tiles, {blob} bytes; a frame sends "
          f"{sum(4 * len(f) for f, _ in frames) / LOOP:.0f} bytes (at most {most}), "
          f"{sum(len(r) for _, r in frames)} ripple pictures")
    return {"RBANK": f"${at >> 16:02X}", "RCHR": f"${at & 0xFFFF:04X}", "RCHRN": str(len(chr_)),
            "RCHRV": f"${CHR + 8 * TILE:04X}", "RTAB": f"${(at & 0xFFFF) + len(chr_):04X}", "RLOOP": str(LOOP)}
