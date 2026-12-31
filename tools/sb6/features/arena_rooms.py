"""Rooms for the stage creator: an algorithm draws them, no stage of the Normal Game is used.

A room = the 13 x 11 field of the arenas (features/arena.py) with the classic grid of pillars and
  * the pillars: up to 4 out, up to 8 joined by a short wall, one symmetry (left-right, up-down, both, half a turn);
  * one mechanism (a KIT: belts in rings, powder trails, springs, portals, arrows, bushes, thin ice, magnets, grates, shocks,
    lights, sand, geysers ...), laid out by its own rule with the same symmetry;
  * the middle free (the exit), the four corners free with their way to hide a bomb, 6 enemies' places far from every corner.
SB6 Unity's own drawings (rooms.txt) go through the same checks. Every room is checked here: floor in one piece, no dead end longer
than 2, no closed corner. The game (asm/arena.asm ar_pick) picks a room, one of the themes that have its pieces, a
mirroring, the enemies and scatters the soft blocks: COUNT rooms x 4 mirrorings x their themes.
"""
import os
import random
import struct

from .. import memo
from ..rombuild import BuildError
from . import gimmicks as gm

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
W, H = 13, 11
COUNT = 384
SIZE = 160
HEAD = 16                       # +0 themes (24 bits), +3 $0F64, +4 G_* flags, +5 sky, +6 soft blocks, +7 6 enemies' cells
FAR = 7
MID = (6, 5)
CORNERS = ((0, 0), (12, 0), (0, 10), (12, 10))
KEEP = {(abs(cx - x), abs(cy - y)) for cx, cy in CORNERS for x, y in ((0, 0), (1, 0), (2, 0), (0, 1), (0, 2))} | {MID, (6, 4), (6, 6)}
MIDDLE = (MID, (6, 4), (6, 6))   # (the corners' ways are kept clear by the game: asm/coop.asm e4_reserve)
STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))
BELTS = [f"belt{i}" for i in range(12)]

# the mechanisms and the pieces they need
KITS = {
    "plain": (), "spring": ("spring",), "portal": ("portal0", "portal1"), "belt": tuple(BELTS) + ("reverse", "fast"),
    "arrow": tuple(f"arrow{i}" for i in range(4)) + tuple(f"spin{i}" for i in range(4)), "powder": tuple(f"powder{i}" for i in range(8)),
    "bush": tuple(f"bushOpen{i}" for i in range(9)) + tuple(f"bushClosed{i}" for i in range(9)), "light": ("light", "dark"),
    "magnet": tuple(f"magnet{i}" for i in range(4)) + ("dynamite", "power"), "dynamite": ("dynamite", "power"), "grate": ("grate",),
    "ice": ("ice0", "ice1", "ice2"), "igloo": tuple(f"igloo{i}" for i in range(9)), "shock": ("shockH", "shockV", "pole"),
    "sand": tuple(f"sand{i}" for i in range(4)), "geyser": ("geyser",), "sky": (), "torch": ("torch",),
}
# the mechanisms each theme (1-24) may be drawn with, besides plain rooms
THEMES = {1: "belt spring portal", 2: "spring dynamite sky", 3: "powder portal spring", 4: "spring arrow", 5: "belt spring",
          6: "arrow spring", 7: "portal powder", 8: "bush spring", 9: "belt dynamite", 12: "portal light", 13: "light spring",
          14: "magnet dynamite spring", 15: "grate dynamite", 16: "bush spring", 17: "dynamite belt", 18: "powder dynamite", 19: "powder sky",
          20: "geyser", 21: "sand dynamite", 22: "ice igloo", 23: "shock belt dynamite", 24: "torch spring portal dynamite"}


def extra():
    """{theme: the pieces it must carry} (arena.EXTRA)."""
    return {n: tuple(p for k in kits.split() for p in KITS[k]) for n, kits in THEMES.items()}


def images(c, sym):
    x, y = c
    out = {c}
    if sym in ("h", "hv"):
        out |= {(12 - a, b) for a, b in out}
    if sym in ("v", "hv"):
        out |= {(a, 10 - b) for a, b in out}
    if sym == "r":
        out |= {(12 - a, 10 - b) for a, b in out}
    return out


class Room:
    def __init__(self, kit):
        self.kit = kit
        self.wall = {(x, y) for x in range(1, W, 2) for y in range(1, H, 2)}
        self.at = {}                    # (x, y): piece name
        self.free = set()               # cells without soft blocks

    def solid(self, c):
        p = self.at.get(c)
        return p is not None and gm.PIECES[gm.ID[p] - gm.FIRST].col in (gm.WALLED, gm.GRATE) if p else c in self.wall

    def floor(self):
        return {(x, y) for x in range(W) for y in range(H) if not self.solid((x, y))}

    def soft(self):
        return {c for c in self.floor() if c not in self.at and c not in self.free and c not in KEEP}


def walk(start, floor):
    dist, todo = {start: 0}, [start]
    for c in todo:
        for a, b in STEPS:
            n = (c[0] + a, c[1] + b)
            if n in floor and n not in dist:
                dist[n] = dist[c] + 1
                todo.append(n)
    return dist


def problem(room):
    floor = room.floor()
    if not KEEP <= floor:
        return "a corner or the middle is shut"
    if any(c in room.at for c in KEEP):
        return "a piece on a kept cell"
    dist = walk((0, 0), floor)
    for c in CORNERS:                   # its first cells can all take a soft block: shut in at the start, as on every stage
        if any(d <= 4 and (k in room.at or k in room.free) for k, d in walk(c, floor).items()):
            return "a piece near a corner"
    # cells only reached by a portal or a spring are not wanted
    if len(dist) != len(floor):
        return "in pieces"
    for c in floor:                     # dead ends
        n, last, long = c, None, 0
        while True:
            ways = [(n[0] + a, n[1] + b) for a, b in STEPS if (n[0] + a, n[1] + b) in floor and (n[0] + a, n[1] + b) != last]
            if len(ways) != 1 or (last is None and False):
                break
            if last is None and sum((n[0] + a, n[1] + b) in floor for a, b in STEPS) != 1:
                break
            last, n = n, ways[0]
            long += 1
            if long > 2:
                return "a dead end"
    if len(floor) < 84:
        return "too full"
    for x, y in CORNERS:                # a place to hide from a bomb on the corner, whatever its fire: off its row and column
        near = walk((x, y), floor - {c for c in floor if room.at.get(c, "").startswith(("shock", "ice"))})
        if not any(d <= 4 and a != x and b != y for (a, b), d in near.items()):
            return "a corner without cover"
    return None


# ---- the mechanisms ----------------------------------------------------------
def ring(room, rng, x0, y0, x1, y1, back):
    """A belt round a rectangle of corridors, clockwise or not."""
    way = {}
    for x in range(x0, x1):
        way[x, y0] = ">"
        way[x + 1, y1] = "<"
    for y in range(y0, y1):
        way[x1, y] = "v"
        way[x0, y + 1] = "^"
    if back:
        for x in range(x0, x1):
            way[x + 1, y0] = "<"
            way[x, y1] = ">"
        for y in range(y0, y1):
            way[x0, y] = "v"
            way[x1, y + 1] = "^"
    rows = [["."] * W for _ in range(H)]
    for (x, y), ch in way.items():
        rows[y][x] = ch
    for x, y in way:
        room.at[x, y] = gm.belt(["".join(r) for r in rows], x, y)
        room.wall.discard((x, y))


def belts(room, rng, sym):
    """Rings that leave every corner's 4 first cells alone."""
    back, other = rng.random() < 0.5, rng.random() < 0.6
    kind = rng.randrange(7)
    if kind == 0:
        ring(room, rng, 4, 2, 8, 8, back)
    elif kind == 1:
        ring(room, rng, 2, 4, 10, 6, back)
    elif kind == 2:
        ring(room, rng, 2, 4, 4, 6, back)
        ring(room, rng, 8, 4, 10, 6, back != other)
    elif kind == 3:
        ring(room, rng, 4, 2, 8, 4, back)
        ring(room, rng, 4, 6, 8, 8, back != other)
    elif kind == 4:
        ring(room, rng, 4, 0, 8, 2, back)
        ring(room, rng, 4, 8, 8, 10, back != other)
    elif kind == 5:
        ring(room, rng, 0, 4, 4, 6, back)
        ring(room, rng, 8, 4, 12, 6, back != other)
    else:
        ring(room, rng, 4, 0, 6, 10, back)
        ring(room, rng, 8, 0, 10, 10, back != other) if other else None
    spots = [(x, y) for x in range(0, W, 2) for y in range(0, H, 2) if (x, y) not in room.at and (x, y) not in KEEP]
    rng.shuffle(spots)
    for c, n in zip(spots, ("reverse", "fast")):
        room.at[c] = n


JOIN = {frozenset("LR"): 0, frozenset("UD"): 2, frozenset("RD"): 4, frozenset("LD"): 5, frozenset("LU"): 6, frozenset("RU"): 7}


def trail(room, cells):
    """Powder along a list of cells."""
    name = {(1, 0): "R", (-1, 0): "L", (0, 1): "D", (0, -1): "U"}
    for i, c in enumerate(cells):
        d = {name[cells[j][0] - c[0], cells[j][1] - c[1]] for j in (i - 1, i + 1) if 0 <= j < len(cells)}
        if len(d) == 1:
            d |= {{"L": "R", "R": "L", "U": "D", "D": "U"}[next(iter(d))]}
        room.at[c] = f"powder{JOIN[frozenset(d)]}"
        room.wall.discard(c)


def line(*pts):
    out = [pts[0]]
    for a, b in pts[1:]:
        while out[-1] != (a, b):
            x, y = out[-1]
            out.append((x + (a > x) - (a < x), y + (b > y) - (b < y)) if a == x or b == y else 1 / 0)
    return out


def powders(room, rng, sym):
    way = rng.choice((
        [(4, 8), (4, 2), (8, 2), (8, 8)], [(0, 4), (4, 4), (4, 2), (8, 2), (8, 4), (12, 4)], [(4, 0), (4, 4), (8, 4), (8, 0)],
        [(4, 4), (4, 2), (8, 2), (8, 4)], [(0, 4), (4, 4), (4, 0)], [(2, 4), (10, 4)], [(4, 0), (4, 10)], [(4, 4), (4, 0), (8, 0), (8, 4)],
        [(0, 4), (12, 4)], [(2, 6), (2, 4), (10, 4), (10, 6)]))
    trail(room, line(*way))
    if way in ([(4, 0), (4, 10)], [(0, 4), (4, 4), (4, 0)]):
        trail(room, [(12 - a, 10 - b) for a, b in line(*way)])
    elif max(b for _, b in way) <= 4:
        trail(room, [(a, 10 - b) for a, b in line(*way)] if sym != "r" else [(12 - a, 10 - b) for a, b in line(*way)])


def spots(room, rng, n, sym, cells):
    """Up to n groups of mirrored cells out of `cells`."""
    cells = [c for c in cells if c not in KEEP and c not in room.at and c not in room.wall]
    rng.shuffle(cells)
    out, used = [], set()
    for c in cells:
        group = images(c, sym)
        if len(out) == n or group & used or any(g in KEEP or g in room.at or g in room.wall for g in group):
            continue
        used |= group
        out.append(sorted(group))
    return out


def cross():
    return [(x, y) for x in range(0, W, 2) for y in range(0, H, 2)]


def between():
    return [(x, y) for x in range(W) for y in range(H) if (x + y) & 1]


def mechanism(room, rng, sym):
    k = room.kit
    if k == "belt":
        belts(room, rng, sym)
    elif k == "powder":
        powders(room, rng, sym)
    elif k in ("spring", "geyser"):
        for g in spots(room, rng, rng.choice((2, 3)), sym, cross()):
            for c in g:
                room.at[c] = k
                room.free |= {(c[0] + a, c[1] + b) for a, b in STEPS}
    elif k == "portal":
        for i, g in enumerate(spots(room, rng, 2, sym if sym != "hv" or rng.random() < 0.5 else "r", cross())):
            for c in g:
                if len(g) > 1:
                    room.at[c] = f"portal{i}"
                    room.free |= {(c[0] + a, c[1] + b) for a, b in STEPS}
    elif k == "arrow":
        for i, g in enumerate(spots(room, rng, rng.choice((3, 4)), sym, cross() + between())):
            turn = rng.random() < 0.5
            for j, c in enumerate(g):
                d = rng.randrange(4)
                room.at[c] = f"{'spin' if turn else 'arrow'}{d}"
    elif k in ("bush", "igloo"):
        kind = "igloo" if k == "igloo" else None
        for g in spots(room, rng, rng.choice((1, 2)), sym, [(x, y) for x in (2, 4, 8, 10) for y in (2, 4, 6, 8)]):
            n = kind or rng.choice(("bushOpen", "bushClosed"))
            for x, y in g:
                cells = [(x + i % 3 - 1, y + i // 3 - 1) for i in range(9)]
                if any(c in room.at or c in KEEP or ((i in (0, 2, 6, 8)) != (c in room.wall)) for i, c in enumerate(cells)):
                    continue
                for i, c in enumerate(cells):
                    room.at[c] = f"{n}{i}"
    elif k == "light":
        for g in spots(room, rng, rng.choice((1, 2)), sym, cross() + between()):
            for c in g:
                room.at[c] = "dark"
    elif k == "magnet":
        for g in spots(room, rng, 1, sym, between()):
            for x, y in g:
                room.at[x, y] = f"magnet{rng.randrange(4)}"
        for g in spots(room, rng, 1, sym, between()):
            for c in g:
                room.at[c] = "dynamite"
        for g in spots(room, rng, 1, sym, cross()):
            for c in g:
                room.at[c] = "power"
    elif k == "dynamite":
        for n, m in (("dynamite", rng.choice((1, 2))), ("power", 1)):
            for g in spots(room, rng, m, sym, between() if n == "dynamite" else cross()):
                for c in g:
                    room.at[c] = n
    elif k == "grate":
        extra = [c for c in room.wall if rng.random() < 0.35]
        for c in extra:
            for g in images(c, sym):
                if g in room.wall:
                    room.at[g] = "grate"
        for g in spots(room, rng, rng.choice((1, 2)), sym, between()):
            for c in g:
                room.at[c] = "grate"
    elif k == "ice":
        x0, y0 = rng.choice((2, 4)), rng.choice((2, 4))
        for x in range(x0, 13 - x0):
            for y in range(y0, 11 - y0):
                if (x, y) not in room.wall and (x, y) not in KEEP and rng.random() < 0.95:
                    room.at[x, y] = "ice0"
        for c in [c for c in room.at if any(i not in room.at for i in images(c, sym))]:
            room.at.pop(c, None)
    elif k == "shock":
        flat = [(x, y) for x in range(2, 12, 2) for y in range(1, 11, 2)]
        tall = [(x, y) for x in range(1, 13, 2) for y in range(2, 10, 2)]
        for g in spots(room, rng, rng.choice((2, 3)), sym, flat + tall):
            for x, y in g:
                ends = ((x - 1, y), (x + 1, y)) if y & 1 else ((x, y - 1), (x, y + 1))
                if all(e in room.wall for e in ends):
                    room.at[x, y] = "shockH" if y & 1 else "shockV"
                    for e in ends:
                        room.at[e] = "pole"
    elif k == "sand":
        flat, tall = rng.choice(((4,), (0,), (4, 0))), rng.choice(((), (4,), (2,)))
        for y in flat:
            for x in range(4 if y == 0 else 1, 9 if y == 0 else 12):
                if (x, y) not in KEEP:
                    room.at[x, y], room.at[x, 10 - y] = "sand1", "sand3"
                    room.wall -= {(x, y), (x, 10 - y)}
        for x in tall if 4 in flat else (4,):
            for y in range(4, 7):
                room.at[x, y], room.at[12 - x, y] = "sand0", "sand2"
                room.wall -= {(x, y), (12 - x, y)}
    elif k == "torch":
        for c in sorted(room.wall):
            if rng.random() < 0.15:
                for g in images(c, sym):
                    if g in room.wall:
                        room.at[g] = "torch"


def draw(kit, rng):
    room = Room(kit)
    sym = rng.choice(("h", "v", "hv", "hv", "r"))
    mechanism(room, rng, sym)
    # pillars out, short walls
    out = [c for c in sorted(room.wall) if c not in room.at]
    rng.shuffle(out)
    gone = 0
    for c in out:
        g = images(c, sym)
        if rng.random() < 0.3 and gone + len(g) <= 4 and all(i in room.wall and i not in room.at for i in g):
            if room.kit in ("bush", "igloo", "shock"):
                continue
            room.wall -= g
            gone += len(g)
    more = 0
    want = rng.choice((0, 2, 4, 6, 8))
    for g in spots(room, rng, 6, sym, between()):
        if more + len(g) > want or any(room.at.get((x + a, y + b), "").startswith(("spring", "geyser", "portal", "bush", "igloo", "shock")) for x, y in g for a, b in STEPS):
            continue
        if all(((x - 1, y) in room.wall and (x + 1, y) in room.wall) if y & 1 else ((x, y - 1) in room.wall and (x, y + 1) in room.wall) for x, y in g):
            room.wall |= set(g)
            if problem(room):
                room.wall -= set(g)
            else:
                more += len(g)
    return room


def foes(room, rng):
    floor = room.floor()
    near = [walk(c, floor) for c in CORNERS]
    ok = [c for c in sorted(floor) if c not in room.at and c != MID and min(d.get(c, 0) for d in near) >= FAR - 1]
    rng.shuffle(ok)
    out = []
    for gap in (3, 2, 1):
        for c in ok:
            if len(out) < 6 and all(abs(c[0] - a) + abs(c[1] - b) >= gap for a, b in out):
                out.append(c)
    return out if len(out) == 6 else None


def themes_of(kit):
    return [n for n, kits in THEMES.items() if kit == "plain" or kit in kits.split()]


def pack(room, rng):
    places = foes(room, rng)
    if places is None:
        return None
    names = set(room.at.values())
    if any(n.startswith("spin") for n in names):
        names |= {f"spin{i}" for i in range(4)}
    mode, flags, _ = gm.head(0, names)
    mask = sum(1 << (n - 1) for n in themes_of(room.kit))
    room_for = len(room.soft())
    soft = max(12, min(int(room_for * rng.uniform(0.34, 0.5)), 46))
    cell = lambda c: (c[1] + 1) * 16 + c[0] + 1
    out = bytearray(mask.to_bytes(3, "little") + bytes((mode, flags | (0x80 if room.kit == "sky" else 0), 8 if room.kit == "sky" else 0, soft)) + bytes(cell(c) for c in places)).ljust(HEAD, b"\0")
    for y in range(H):
        for x in range(W):
            c = (x, y)
            out.append(gm.ID[room.at[c]] if c in room.at else 3 if c in room.wall else 7 if c in room.free or c in MIDDLE or c in places else 1)
    return bytes(out.ljust(SIZE, b"\0"))


@memo.disk("sb6.features.gimmicks")
def make(count):
    """`count` rooms, plain ones a tenth, the mechanisms in turn; none twice."""
    rng = random.Random(0x5B6)
    kits = [k for k in KITS if k != "plain"]
    weight = {k: len(themes_of(k)) for k in kits}
    order = ["plain"] * (count // 10)
    while len(order) < count:
        order.append(rng.choices(kits, [min(4, weight[k]) + (2 if k in ("belt", "powder", "spring") else 0) for k in kits])[0])
    rng.shuffle(order)
    out, seen, bad = [], set(), {}
    for kit in order:
        for _ in range(400):
            room = draw(kit, rng)
            if kit not in ("plain", "sky") and not room.at:
                continue
            p = problem(room)
            if p:
                bad[kit, p] = bad.get((kit, p), 0) + 1
                continue
            r = pack(room, rng)
            if r is None or r[HEAD:] in seen:
                continue
            seen.add(r[HEAD:])
            out.append(r)
            break
        else:
            raise BuildError(f"arena rooms: no {kit} room passes: {bad}")
    return out


def mirrors():
    """Id tables for a room turned left-right / up-down (a way, a corner, a 3 x 3 piece's part)."""
    lr, ud = bytearray(range(256)), bytearray(range(256))
    ident = gm.ID

    def swap(t, a, b):
        t[ident[a]], t[ident[b]] = ident[b], ident[a]
    swap(lr, "belt0", "belt2"), swap(ud, "belt1", "belt3")
    # corners: 4 up->right 5 right->down 6 down->left 7 left->up | 8 left->down 9 up->left 10 right->up 11 down->right
    for a, b in ((4, 9), (5, 8), (6, 11), (7, 10)):
        swap(lr, f"belt{a}", f"belt{b}")
    for a, b in ((4, 11), (5, 10), (6, 9), (7, 8)):
        swap(ud, f"belt{a}", f"belt{b}")
    for k in ("arrow", "spin", "sand", "current", "magnet"):
        swap(lr, f"{k}1", f"{k}3"), swap(ud, f"{k}0", f"{k}2")
    for a, b in ((4, 5), (6, 7)):
        swap(lr, f"powder{a}", f"powder{b}")
    for a, b in ((4, 7), (5, 6)):
        swap(ud, f"powder{a}", f"powder{b}")
    for k in ("bushOpen", "bushClosed", "igloo", "volcano", "boiler", "coral", "pyramid"):
        for r in range(3):
            swap(lr, f"{k}{3 * r}", f"{k}{3 * r + 2}"), swap(ud, f"{k}{r}", f"{k}{6 + r}")
    return bytes(lr), bytes(ud)


def text(r):
    """A room as text (previews, tests)."""
    rows = []
    for y in range(H):
        rows.append("".join({1: ".", 3: "#", 7: "+"}.get(v, gm.PIECES[v - gm.FIRST].name[0] if v >= gm.FIRST else "?") for v in r[HEAD + W * y:HEAD + W * y + W]))
    return rows
