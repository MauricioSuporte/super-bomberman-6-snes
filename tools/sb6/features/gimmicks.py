"""The arenas' mechanisms (belts, arrows, springs, portals, bushes, powder, lights, shocks, thin ice ...): the pieces of SB6
Unity's stage creator as metatiles with the same ids in every theme (P_*), what each does (asm/arena.asm gm_*), the pieces each
theme carries and how each stage's layout symbols (assets/battle/arenas.json) become pieces.

A theme draws its mechanisms with BG palettes 6 (still ones) and 7 (entries 1-5 the belts' shades, 6-7 the powder, 8 the
shocks: moved by gm_nmi; the rest its other colors), in the tiles its own cells leave free.
"""
import json
import os

import numpy as np
from PIL import Image

from ..rombuild import BuildError
from .world_map import _dist

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASSETS = os.path.join(ROOT, "assets", "battle")
W, H = 13, 11
FIRST = 0x54                    # (arena.py's border ends at $50)
WALLED, FREE = 0x80, 0x40       # collisions: a wall; floor without soft blocks (SB5's scatter)
GRATE = 0x20                    # stops who walks, not the fire ($C5:1D0D stops at $C0)
E_ROCKET = 7                    # a rocket block: its rocket flies up when a flame reaches it
E_POWDER, E_SPIN, E_LIGHT, E_DYN, E_PORTAL, E_REV, E_FAST, E_ICE, E_SHOCK, E_POWER, E_CELLS = 1, 2, 3, 4, 8, 12, 13, 32, 33, 34, 31
E_SOCKET = 36
E_PASS = 37
E_PUSH = 6                      # a push block
E_MAGNET = 5                    # turns a quarter when a flame reaches it
E_RAILB = 35                    # a rail button
G_SPRINGS, G_BELTS, G_LIGHTS, G_SHOCK, G_POWER, G_RAILS = 1, 2, 4, 8, 16, 32
RIGHT, DOWN, LEFT, UP = 1, 2, 3, 4      # SB5's ways ($1BB2)
BELT = (0x0048A8, 0x0080E0, 0x00B8E8, 0x00F8F8, 0x001868)       # in the order they pass
POWDER = (0x480000, 0xF8F8F8)
SHOCK = -2                      # a pixel of the shocks' color
FIRE = (0xF8F8C0, 0xF8A000, 0xE02800)


def c15(rgb):
    return (rgb >> 19 & 31) | (rgb >> 11 & 31) << 5 | (rgb >> 3 & 31) << 10


class Piece:
    def __init__(self, name, art, base="ground", col=FREE, way=0, bits=0, eff=0, flag=0, prio=False, pal=6, turn=0, belt=None):
        self.name, self.art, self.base, self.col, self.way, self.bits, self.eff = name, art, base, col, way, bits, eff
        self.flag, self.prio, self.pal, self.turn, self.belt = flag, prio, pal, turn, belt


def _pieces():
    out = []
    add = lambda *a, **k: out.append(Piece(*a, **k))
    add("iceH", "ice0", eff=E_ICE)             # stage 22's: looks like the floor until somebody steps on it
    add("poleLit", "poleLit", col=WALLED)      # (its ball blinks before the current)
    add("socket", "socket0", eff=E_SOCKET)        # the boiler's: a bomb laid on it goes in
    add("rocketK", "rocketBlock0", col=WALLED, eff=E_ROCKET)
    # belts: right, up, left, down; the corners clockwise (from below to the right, from the left down, from above to the left,
    # from the right up), the same the other way round
    for i, way in enumerate((RIGHT, UP, LEFT, DOWN)):
        add(f"belt{i}", f"belts{i}", way=way, flag=G_BELTS, pal=7)
    for i, way in enumerate((RIGHT, DOWN, LEFT, UP)):
        add(f"belt{4 + i}", f"belts{4 + i}", way=way, flag=G_BELTS, pal=7)
    for i, way in enumerate((DOWN, LEFT, UP, RIGHT)):
        add(f"belt{8 + i}", f"belts{4 + i}", way=way, flag=G_BELTS, pal=7, belt="back")
    add("reverse", "beltReverse0", eff=E_REV)
    add("fast", "beltSpeed0", eff=E_FAST)
    add("spring", "spring0", bits=0x20, flag=G_SPRINGS)
    for i in range(3):
        add(f"portal{i}", f"portals{i}", eff=E_PORTAL + i)
    for i, way in enumerate((UP, RIGHT, DOWN, LEFT)):
        add(f"arrow{i}", f"arrows{i}", way=way)
    for i, way in enumerate((UP, RIGHT, DOWN, LEFT)):
        add(f"spin{i}", f"spinners{i}", way=way, eff=E_SPIN)
    for kind in ("bushOpen", "bushClosed", "igloo"):
        for i in range(9):
            add(f"{kind}{i}", f"{kind}{i}", base="wall" if i in (0, 2, 6, 8) else "ground", col=WALLED if i in (0, 2, 6, 8) else FREE,
                prio=True)
    add("light", "lights0", eff=E_LIGHT, flag=G_LIGHTS)
    add("dark", "lights1", eff=E_LIGHT, flag=G_LIGHTS)
    for i in range(13):
        add(f"powder{i}", f"powder{i}", eff=E_POWDER, pal=7)
    for i in range(4):
        add(f"magnet{i}", f"magnets{i}", col=WALLED, eff=E_MAGNET)
    add("dynamite", "dynamite0", col=WALLED, eff=E_DYN)
    add("power", "powerGround0", eff=E_POWER, flag=G_POWER)
    add("grate", "grate0", col=GRATE)
    for i in range(3):
        add(f"ice{i}", f"ice{i}", eff=E_ICE)
    add("geyser", "geyser0", bits=0x20, flag=G_SPRINGS)
    for i, way in enumerate((UP, RIGHT, DOWN, LEFT)):
        add(f"sand{i}", f"sands{i}", way=way, flag=G_BELTS)
    add("shockH", "shock0", eff=E_SHOCK, flag=G_SHOCK, pal=7)
    add("shockV", "shock0", eff=E_SHOCK, flag=G_SHOCK, pal=7, turn=1)
    add("pole", "pole0", col=WALLED)
    for kind in ("volcano", "boiler", "coral", "pyramid"):
        for i in range(9):
            add(f"{kind}{i}", f"{kind}{i}", col=WALLED)
    for i in range(6):
        add(f"fuse{i}", f"fuse{i}", eff=E_POWDER, pal=7)
    for i in range(2):
        add(f"wheel{i}", f"wheels{i}", col=WALLED)
    for i, way in enumerate((UP, RIGHT, DOWN, LEFT)):
        add(f"current{i}", f"currents{i}", way=way, flag=G_BELTS)
    add("torch", "miniatures1", col=WALLED)
    add("penguin", "miniatures2", col=WALLED)
    add("push", "push0", col=WALLED, eff=E_PUSH)
    add("explosive", "explosive0", col=WALLED, eff=E_DYN)
    for i in range(2):                      # the pyramids' worm: its eyes under the sand, its head out (asm/arena.asm gm_worm)
        add(f"worm{i}", f"worm{i}")
    # the mine cart's rails (Unity's RailTile): their way = the sides they join (SB5's cart: 1 right, 2 down, 4 left, 8 up); the ends
    # (0 the station, 7-10, K the tunnel) take theirs from the rail beside them (asm/arena.asm gm_rails)
    for i in range(11):
        add(f"rail{i}", f"rails{i}", way=RAIL_WAYS.get(i, 0), flag=G_RAILS)
    add("railK", "tunnel0", flag=G_RAILS)
    for i in range(2):
        add(f"railB{i}", f"rails{11 + i}", eff=E_RAILB, flag=G_RAILS)
    for n, pair in SWITCHES.items():        # the switches: straight on, turned by the button
        for i, t in enumerate(pair):
            add(f"switch{n}{i}", f"rails{t}", way=RAIL_WAYS[t], flag=G_RAILS)
    add("pass", None, eff=E_PASS)           # the creator's passage: the ground at both ends of a row / column, the border open beside it
    add("passB", None)                      # the opening itself (asm/arena.asm ar_grid, asm/arena2.asm st_pass)
    return out


RAIL_WAYS = {1: 10, 2: 5, 3: 9, 4: 12, 5: 3, 6: 6}
SWITCHES = {"L": (2, 5), "R": (2, 6), "U": (3, 5), "d": (3, 4), "e": (4, 6), "g": (6, 5)}
PIECES = _pieces()
ID = {p.name: FIRST + i for i, p in enumerate(PIECES)}
LAST = FIRST + len(PIECES)
# straight belts and corners the other way: right <-> left, up <-> down; a corner sends to where it came from
BACK = [LEFT, DOWN, RIGHT, UP] + [DOWN, LEFT, UP, RIGHT] + [RIGHT, DOWN, LEFT, UP]


def _art():
    at = json.load(open(os.path.join(ASSETS, "gimmicks.json"), encoding="utf-8"))
    im = np.asarray(Image.open(os.path.join(ASSETS, "gimmicks.png")).convert("RGBA")).astype(np.int32)
    out = {}
    for n, (x, y, w, h) in at.items():
        a = im[y:y + h, x:x + w]
        cell = np.full((16, 16), -1, np.int32)
        hh, ww = min(16, h), min(16, w)
        x0, y0 = (16 - ww) // 2, 16 - hh
        b = a[h - hh:, (w - ww) // 2:(w - ww) // 2 + ww]
        rgb = b[..., 0] << 16 | b[..., 1] << 8 | b[..., 2]
        cell[y0:, x0:x0 + ww] = np.where(b[..., 3] > 127, rgb, -1)
        out[n] = cell
    im = np.asarray(Image.open(os.path.join(ASSETS, "worm.png")).convert("RGBA")).astype(np.int32)
    for i in range(2):
        a = im[:, 16 * i:16 * i + 16]
        out[f"worm{i}"] = np.where(a[..., 3] > 127, a[..., 0] << 16 | a[..., 1] << 8 | a[..., 2], -1)
    return out


ART = _art()


def picture(p, ground, wall):
    """The piece's 16 x 16 colors (BGR555 over the theme's cells; SHOCK = the shocks' color), its belt shades / powder kept."""
    if p.name == "iceH":
        return ground
    a = ART[p.art]
    if p.turn:
        a = np.rot90(a)
    if p.belt == "back":
        lut = {c: BELT[4 - i] for i, c in enumerate(BELT)}
        a = np.vectorize(lambda c: lut.get(int(c), int(c)))(a)
    under = wall if p.base == "wall" else ground
    if p.eff == E_POWDER:
        a = np.where(a < 0, a, np.where((a >> 16) + (a >> 8 & 255) + (a & 255) > 380, POWDER[1], POWDER[0]))
    if p.eff == E_SHOCK:
        return np.where(a < 0, under, SHOCK)
    return np.where(a < 0, under, np.vectorize(lambda c: c15(max(0, int(c))))(a))


FIXED7 = [c15(c) for c in BELT + POWDER]       # palette 7, entries 1-7 (8 the shocks)


def palette(tiles, fixed, room):
    """fixed + up to `room` colors for the tiles; {color: its nearest kept}."""
    use = {}
    for t in tiles:
        for c in t.reshape(-1).tolist():
            if c >= 0 and c not in fixed:
                use[c] = use.get(c, 0) + 1
    near = {c: c for c in use}
    live = set(use)
    while len(live) > room:
        pool = list(live) + [c for c in fixed if c >= 0]
        a, b = min(((x, y) for x in live for y in pool if x != y), key=lambda q: (_dist(*q) * min(use[q[0]], 300), q))
        for c in near:
            if near[c] == a:
                near[c] = b
        if b in use:
            use[b] += use[a]
        live.discard(a)
    return sorted(live), near


# ---- the stages' layouts -----------------------------------------------------
ARROWS = {"^": 0, ">": 1, "v": 2, "<": 3}
TURNING = {"U": 0, "R": 1, "D": 2, "L": 3}
BIG = {8: {"O": "bushOpen", "T": "bushClosed"}, 18: {"O": "boiler"}, 19: {"O": "volcano"}, 20: {"C": "coral"}, 21: {"W": "pyramid"},
       22: {"I": "igloo"}}
STEP = {">": (1, 0), "<": (-1, 0), "^": (0, -1), "v": (0, 1)}
# (in, out) -> the belt's piece
_STRAIGHT = {">": 0, "^": 1, "<": 2, "v": 3}
_CORNER = {("^", ">"): 4, (">", "v"): 5, ("v", "<"): 6, ("<", "^"): 7, ("<", "v"): 8, ("^", "<"): 9, (">", "^"): 10, ("v", ">"): 11}
FALLS = (2, 10, 11, 19, 23, 24)          # stages where things fall from the sky (asm/arena2.asm st_init: in which layouts)
POWDER_AT = {ch: i for ch, i in zip("ABCDEFGH", (0, 1, 2, 3, 4, 5, 6, 7))}


def belt(rows, x, y):
    ch = rows[y][x]
    for d, (dx, dy) in STEP.items():       # the belt that sends here
        a, b = x - dx, y - dy
        if 0 <= a < W and 0 <= b < H and rows[b][a] == d and d != ch and (d, ch) in _CORNER:
            back = (x - STEP[ch][0], y - STEP[ch][1])      # (one straight behind it wins)
            if 0 <= back[0] < W and 0 <= back[1] < H and rows[back[1]][back[0]] == ch:
                continue
            return f"belt{_CORNER[d, ch]}"
    return f"belt{_STRAIGHT[ch]}"


def rail(rows, x, y):
    """Stage 9's rail on the cell: Unity's BattleArenaLayout.RailTile."""
    at = lambda a, b: rows[b][a] if 0 <= a < W and 0 <= b < H else "#"
    ch = at(x, y)
    if ch == "S":
        return "rail0"
    if ch in "LRU":
        return f"switch{ch}0"
    w, e, n = at(x - 1, y) in ">SR", at(x + 1, y) in "<L", at(x, y - 1) in "vLRU"
    if ch == "X":
        return "rail7" if w else "rail8" if n else "rail9" if e else "rail10"
    w, e, n = w or ch == "<", e or ch == ">", n or ch == "^"
    return f"rail{2 if w and e else (3 if n else 5) if e else (4 if n else 6) if w else 1}"


def place(stage, rows):
    """{(x, y): piece name} of a stage's layout."""
    out = {}
    fuse = {ch: (x, y) for y, r in enumerate(rows) for x, ch in enumerate(r) if stage == 18 and "a" <= ch <= "z"}
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch in ".+#123456":
                continue
            n = None
            if stage == 3:
                n = f"powder{POWDER_AT[ch]}"
            elif stage == 4:
                n = "spring"
            elif stage in (5, 21) or (stage == 23 and ch in "<>^v"):
                n = (belt(rows, x, y) if stage != 21 else f"sand{ARROWS[ch]}") if ch in STEP else {"R": "reverse", "F": "fast"}.get(ch)
            elif stage in (6, 10, 11) and (ch in ARROWS or ch in TURNING):
                if stage == 6 or ch not in "R":
                    n = f"arrow{ARROWS[ch]}" if ch in ARROWS else f"spin{TURNING[ch]}"
            elif stage == 9:
                n = "railB0" if ch == "B" else rail(rows, x, y)
            elif stage == 12:
                n = "railB0" if ch == "!" else f"switch{ch}0" if ch in "deg" else "railK" if ch == "K" else f"rail{ord(ch) - ord('A')}"
            if n is None and stage in (7, 10, 11):
                n = {"B": "portal0", "R": "portal1", "G": "portal2"}.get(ch)
            if stage == 13:
                n = "dark"
            elif stage == 14:
                n = {"D": "dynamite", "F": "power"}.get(ch) or f"magnet{ARROWS[ch]}"
            elif stage == 15:
                n = "grate" if ch == "O" else None
            elif stage == 18 and ch in fuse:
                n = _fuse(fuse, ch)
            elif stage == 18 and ch == "!":
                n = "socket"
            elif stage == 20:
                n = "geyser" if ch == "G" else f"current{ARROWS[ch]}" if ch in ARROWS else None
                if ch in ARROWS:
                    dx, dy = STEP[ch]
                    for k, (a, b) in enumerate(((x + dy, y - dx), (x - dy, y + dx))):
                        if 0 <= a < W and 0 <= b < H:
                            out[a, b] = f"wheel{k}"
            elif stage == 22:
                n = {"z": "iceH", "q": "penguin"}.get(ch)
            elif stage == 23:
                n = n or {"y": "shockV", "e": "shockH", "X": "explosive", "K": "rocketK"}.get(ch)
            elif stage == 24:
                n = {"L": "torch", "M": "push", "B": "portal0", "E": "portal1", "X": "explosive", "K": "rocketK", "s": "spring"}.get(ch)
            big = BIG.get(stage, {}).get(ch)
            if big:
                for i in range(9):
                    a, b = x + i % 3 - 1, y + i // 3 - 1 - (1 if stage == 18 else 0)
                    if 0 <= a < W and 0 <= b < H:
                        out[a, b] = f"{big}{i}"
            elif n:
                out[x, y] = n
    if stage == 23:                         # the poles the shocks run between
        for (x, y), n in list(out.items()):
            for a, b in (((x - 1, y), (x + 1, y)) if n == "shockH" else ((x, y - 1), (x, y + 1)) if n == "shockV" else ()):
                if 0 <= a < W and 0 <= b < H and rows[b][a] == "#":
                    out[a, b] = "pole"
    return out


def _fuse(cells, ch):
    x, y = cells[ch]
    near = {(cells[c][0] - x, cells[c][1] - y) for c in (chr(ord(ch) - 1), chr(ord(ch) + 1)) if c in cells}
    near = {d for d in near if abs(d[0]) + abs(d[1]) == 1}
    l, r, u, d = (-1, 0) in near, (1, 0) in near, (0, -1) in near, (0, 1) in near
    if u and l:
        return "fuse4"
    if u and r:
        return "fuse5"
    if d and l:
        return "fuse2"
    if d and r:
        return "fuse3"
    return "fuse1" if u or d else "fuse0"


def pieces(stage, layouts, extra=()):
    """The pieces a theme needs, by id."""
    names = set(extra)
    for rows in layouts:
        names |= set(place(stage, rows).values())
    if any(n.startswith("spin") for n in names):
        names |= {f"spin{i}" for i in range(4)}
    if any(n in ("light", "dark") for n in names):
        names |= {"light", "dark"}
    if names & {"ice0", "iceH"}:
        names |= {"ice1", "ice2"}
    if "pole" in names:
        names.add("poleLit")
    if "pyramid4" in names:
        names |= {"worm0", "worm1"}
    if "railB0" in names:
        names |= {"railB1"} | {n[:-1] + "1" for n in names if n.startswith("switch")}
    return sorted(names, key=ID.get)


def head(stage, names):
    flags = 0
    mode = 0
    for n in names:
        p = PIECES[ID[n] - FIRST]
        flags |= p.flag
        if p.flag & G_RAILS:
            continue
        mode = max(mode, 1 if p.way and p.flag & G_BELTS else 2 if p.way else 0) if mode != 1 else 1
    eff = any(PIECES[ID[n] - FIRST].eff for n in names)
    eff = eff or any(n in names for n in ("volcano4", "boiler4", "pyramid4")) or stage in (8, 11, 16, 17)      # (its machines: gm_machines, gm_grow, gm_rope, gm_tractors)
    return mode, flags | (0x80 if eff or stage in FALLS else 0), 0
