"""Endless mode's rooms (SB6 Unity's EndlessRooms on SB5's stages): the generator runs in the build, asm/modes.asm `room` picks one.

SB5 opens a stage's map in WRAM and then draws it; in an Endless round `room` changes that map in between. A room = the stage's own
map with a few hard blocks taken out or added, its enemies at other places and another number of soft blocks. The rules are the ones of
Unity's rooms (Docs/roguelike/level-design.md): the classic grid of pillars, at most 4 of them out, short walls that join neighbouring
pillars, one symmetric motif, clear starts, enemies far from every seat, no way shut and no dead end. A stage's own pieces (gates,
magnets, springs, tracks, cores, roofs, ice) are never touched, nor the cells beside its solid ones. Every room is checked here, so
the game has nothing to verify; the run's seed, the stage and the round choose it (the same again when a kept run goes on).
"""
import random

from ..rombuild import BuildError
from ..romlib import off
from .. import lz, memo

COUNT = 48                  # rooms a stage: over 34, the most rounds between two visits of a stage (no room twice in a row)
FAR = 7                     # an enemy's walking distance to every seat (coop4_check wants 6)
APART = 3                   # ... and to the next enemy
CLEAR = 4                   # cells round a seat's start that stay as they are (its way to bomb and hide: asm/coop.asm e4_reserve)
SOFT = (0.8, 1.06)          # soft blocks: of the stage's own number
FIELD = [y * 16 + x for y in range(1, 12) for x in range(1, 14)]
STEPS = (1, -1, 16, -16)
CORNERS = (0x11, 0x1D, 0xB1, 0xBD)

# stage: `open` = its own pieces one can walk on (springs, tracks, fragile floor, shadows), map (set at $D0:A000), pillars (the first ones are used for new walls), floor ids, the floor under a pillar (None: no shadow), random
# soft blocks and the cells they leave free (measured with 4 seats), enemies' starts that may move, seats, `keep` = cells left alone
# (2-2's soft blocks, the edge of P3's pocket on 3-5)
STAGES = {
    0x0D: dict(map=0x01, pillar=(0x12,), floor=(0x03,), soft=35, free=49, foes=((3, 5), (9, 3), (5, 9), (11, 7))),
    0x11: dict(map=0x05, pillar=(0x07,), floor=(0x06,), soft=58, free=18, foes=((5, 6), (5, 3), (1, 8), (4, 5), (7, 7), (11, 7))),
    0x18: dict(map=0x0C, pillar=(0x0D,), floor=(0x11,), soft=43, free=34, foes=((11, 7), (9, 5), (9, 9), (5, 7), (3, 7))),
    0x10: dict(open=(0x07,), map=0x04, pillar=(0x0B,), floor=(0x0A, 0x0C), under=0x0C, soft=43, free=40, foes=((3, 5), (11, 5), (7, 6), (7, 3), (9, 9))),
    0x17: dict(open=(0x08,), map=0x0B, pillar=(0x0D,), floor=(0x09, 0x11), under=0x11, soft=57, free=27, foes=((9, 9), (9, 3))),
    0x1C: dict(open=(0x11,), map=0x10, pillar=(0x06,), floor=(0x10,), soft=38, free=30, foes=((7, 3), (9, 5), (5, 8), (7, 8), (3, 5))),
    0x23: dict(open=(0x04, 0x05, 0x06, 0x07, 0x08, 0x0B, 0x4F,), map=0x17, pillar=(0x10,), floor=(0x03,), soft=None, free=0, foes=(),       # (its soft blocks are a fixed list)
               keep=(0x13, 0x1B, 0x23, 0x25, 0x29, 0x2B, 0x31, 0x3C, 0x3D, 0x56, 0x5C, 0x71, 0x78, 0x7C, 0x91, 0x92, 0x9C, 0x9D, 0xA3, 0xA5, 0xA7,
                     0xA9, 0xAB, 0xB3, 0xBB)),
    0x24: dict(open=(0x11,), map=0x18, pillar=(0x09,), floor=(0x03,), soft=26, free=46, foes=((9, 7), (3, 7), (5, 5), (11, 7)),
               walls=False),          # (a spring's jump may land on any cell of its row or column)
    0x27: dict(map=0x1C, pillar=(0x11,), floor=(0x03,), soft=28, free=38, foes=()),        # (its enemies hide in soft blocks by themselves)
    0x25: dict(open=(0x1B, 0x1C,), map=0x19, pillar=(0x15,), floor=(0x14, 0x0D), under=0x0D, soft=27, free=49, foes=((3, 7), (11, 7), (5, 9), (9, 9))),
    0x2B: dict(open=(0x07, 0x0C, 0x0E, 0x0F, 0x10,), map=0x23, pillar=(0x0B,), floor=(0x0A, 0x0D), under=0x0D, soft=37, free=28, foes=((7, 7), (9, 7), (5, 7), (7, 9))),
    0x2C: dict(open=(0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x1C, 0x25, 0x26, 0x2C, 0x2F, 0x31, 0x32, 0x33, 0x35, 0x36, 0x3A, 0x3E,), map=0x27, pillar=(), floor=(0x1A,), soft=22, free=30, foes=(), seats=(0x53, 0x57, 0x93, 0x97)),   # (rails, lava)
    0x2D: dict(open=(0x25, 0x26, 0x2C, 0x30,), map=0x28, pillar=(0x1E, 0x1D, 0x1C, 0x2A, 0x2B), floor=(0x13,), soft=23, free=23, foes=((6, 3), (6, 7), (9, 7), (8, 9), (7, 5))),
    0x2E: dict(open=(0x0A, 0x0E, 0x10, 0x13, 0x14, 0x15, 0x1F,), map=0x29, pillar=(0x0D,), floor=(0x0C, 0x0F, 0x11, 0x09), under=0x09, soft=31, free=40, foes=((7, 9), (7, 3), (3, 7), (8, 5))),
    0x2F: dict(far=6, keep=(0x95, 0xA6), open=(0x1C, 0x1E, 0x1F, 0x20, 0x22, 0x24, 0x25,), map=0x2B, pillar=(0x0D, 0x19), floor=(0x07, 0x1A), under=0x1A, soft=23, free=24, foes=((8, 7), (8, 9), (7, 11), (5, 7)),
               seats=(0x51, 0x5D, 0xB1, 0xBD)),
    0x30: dict(open=(0x0D, 0x12, 0x17, 0x18, 0x1C, 0x20, 0x27, 0x28, 0x29, 0x31,), map=0x25, pillar=(0x11, 0x13), floor=(0x0C,), soft=22, free=51, foes=((5, 6), (9, 4), (5, 9), (11, 7))),
}
PORTAL = 0x67               # World 1's exit appears in the middle (7, 6): that cell stays as it is


def read_map(rb, n):
    p = off(0xD0A000 + 3 * (n - 1))
    a = int.from_bytes(rb.d[p:p + 3], "little")
    a = off(int.from_bytes(rb.d[off(a):off(a) + 3], "little"))
    return unlz(rb.d, a, 256)


def unlz(d, i, n):
    """SB5's stream (sb6/lz.py), n bytes."""
    out = bytearray()
    while len(out) < n:
        mode, count = d[i] >> 5, (d[i] & 31) + 1
        i += 1
        for _ in range(count):
            if mode == 0:
                out.append(d[i])
                i += 1
            elif mode == 1:
                out.append(out[-1] + 1 & 0xFF)
            else:
                out.append(out[-1 if mode == 2 else -lz.BACK[mode]])
    return bytes(out[:n])


def walk(start, free, limit=99):
    dist, todo = {start: 0}, [start]
    for c in todo:
        if dist[c] < limit:
            for s in STEPS:
                if c + s not in dist and c + s in free:
                    dist[c + s] = dist[c] + 1
                    todo.append(c + s)
    return dist


class Stage:
    """What may change in a stage."""

    def __init__(self, rb, number, spec):
        self.number, self.spec = number, spec
        m = self.map = read_map(rb, spec["map"])
        self.seats = spec.get("seats", CORNERS)
        self.pillars = {c for c in FIELD if m[c] in spec["pillar"]}
        self.floor = {c for c in FIELD if m[c] in spec["floor"]}
        if len(self.floor) < 20 or spec["pillar"] and len(self.pillars) < 8:
            raise BuildError(f"rooms: stage ${number:02X}'s map changed ({len(self.pillars)} pillars, {len(self.floor)} floor cells)")
        self.foes = [y * 16 + x for x, y in spec["foes"]]
        if any(c in self.pillars for c in self.foes):
            raise BuildError(f"rooms: stage ${number:02X}: an enemy starts in a pillar")
        self.open = {c for c in FIELD if m[c] in spec.get("open", ())}
        beside = {c + s for c in FIELD if c not in self.pillars | self.floor | self.open for s in STEPS}
        ways = self.ways = self.floor | self.open
        near = {c for s in self.seats for c in walk(s, ways, CLEAR)}
        near |= {c + s for c in near for s in STEPS}
        fixed = beside | near | {PORTAL} | set(spec.get("keep", ()))
        self.fixed = fixed
        self.out = sorted(c for c in self.pillars - fixed if 2 <= c & 15 <= 12 and 2 <= c >> 4 <= 10)
        # a new wall joins two neighbouring pillars
        self.add = sorted(c for c in self.floor - fixed
                          if spec.get("walls", True) and ({c - 1, c + 1} <= self.pillars or {c - 16, c + 16} <= self.pillars))
        self.ends = {c for c in ways if sum(c + s in ways for s in STEPS) < 2}      # dead ends it has already
        self.parts = self.split(ways)

    @staticmethod
    def split(floor):
        rest, parts = set(floor), []
        while rest:
            p = set(walk(min(rest), rest))
            rest -= p
            parts.append(p)
        return parts

    def mirrors(self, rnd):
        """One symmetry a room: left-right, upside down, half a turn."""
        return rnd.choice((lambda c: c & 0xF0 | 14 - (c & 15), lambda c: (12 - (c >> 4)) << 4 | c & 15,
                           lambda c: (12 - (c >> 4)) << 4 | 14 - (c & 15)))

    def shape(self, rnd):
        """(cells of new walls, pillars taken out) or None."""
        twin, out, add = self.mirrors(rnd), set(), set()
        for _ in range(rnd.choice((0, 1, 1, 2)) if self.out else 0):
            c = rnd.choice(self.out)
            out |= {c, twin(c)} & set(self.out)
        walls = [c for c in self.add if not any(c + s in out for s in STEPS)]
        for _ in range(rnd.choice((1, 2, 2, 3, 4)) if walls else 0):
            c = rnd.choice(walls)
            add |= {c, twin(c)} & set(walls)
        if len(out) > 4 or not out and not add and (self.add or self.out):
            return None
        floor = (self.ways | out) - add
        if any(sum(c + s in floor for s in STEPS) < 2 for c in floor - self.ends):          # a dead end
            return None
        # nothing shut: what was one part is still one
        new = self.split(floor)
        if any(sum(bool(p & q) for q in new) > 1 for p in self.parts):
            return None
        solid = self.pillars - out | add                                                    # no 2 x 2 lump, no wall over 5 cells
        for c in add:
            for s in (1, 16):
                n = 1
                for d in (s, -s):
                    k = c + d
                    while k in solid:
                        n, k = n + 1, k + d
                if n > 5:
                    return None
            if any({c + a, c + b, c + a + b} <= solid for a in (1, -1) for b in (16, -16)):
                return None
        return add, out

    def places(self, rnd, floor):
        """The enemies' new starts or None."""
        ways = floor | self.open
        dist = [walk(s, ways) for s in self.seats]
        good = [c for c in floor if c in self.floor and all(d.get(c, 0) >= self.spec.get("far", FAR) for d in dist)
                and sum(c + s in ways for s in STEPS) >= 2 and c != PORTAL and c not in self.spec.get("keep", ())]
        far = {c: walk(c, ways, APART - 1) for c in good}
        got = []
        for _ in self.foes:
            left = [c for c in good if all(c not in far[o] for o in got)]
            if not left:
                return None
            got.append(rnd.choice(left))
        return got

    def room(self, rnd):
        shape = self.shape(rnd)
        if shape is None:
            return None
        add, out = shape
        floor = (self.floor | out) - add
        foes = self.places(rnd, floor)
        if foes is None:
            return None
        spec, new = self.spec, {}
        plain, under = spec["floor"][0], spec.get("under")
        for c in sorted(add):
            new[c] = rnd.choice(spec["pillar"][:2])
        for c in sorted(out):
            new[c] = self.like(c, plain)
        for c in sorted(add | out):                       # the shadow under a pillar goes with it
            b = c + 16
            if under and b in floor and self.map[b] in spec["floor"]:
                new[b] = under if c in add else self.like(b, plain)
        for c in sorted(out):
            if under and c - 16 in add:
                new[c] = under
        soft = 0
        if spec["soft"]:
            room = spec["free"] + len(out) - len(add)     # free cells the soft blocks may still take
            soft = min(round(spec["soft"] * rnd.uniform(*SOFT)), spec["soft"] + room - 8)
        return soft, foes, new

    def like(self, c, plain):
        """Floor without a shadow: 3-4's sand has a picture of its own per column."""
        if self.number != 0x2E:
            return plain
        col = [self.map[c & 15 | y << 4] for y in range(1, 12)]
        col = [i for i in col if i in self.spec["floor"] and i != self.spec["under"]]
        if not col:                                       # (a pillar's column: the one on its left)
            col = [i for y in range(1, 12) for i in [self.map[(c & 15) - 1 | y << 4]] if i in self.spec["floor"]]
        return max(set(col), key=col.count)


def generate(rb):
    """{stage: [room]}, the same ones every build."""
    out = {}
    for number, spec in STAGES.items():
        st, rnd, rooms, seen = Stage(rb, number, spec), random.Random(0x5B6 + number), [], set()
        for turn in range(8000):                          # (every shape once; then the same ones with the enemies elsewhere)
            r = st.room(rnd)
            if r is None:
                continue
            key = tuple(sorted(r[2].items()))
            if turn >= 4000 or not key:
                key = key, r[0], tuple(r[1])
            if key in seen:
                continue
            seen.add(key)
            rooms.append(r)
            if len(rooms) == COUNT:
                break
        out[number] = (st, rooms)
    return out


def record(st, r):
    soft, foes, new = r
    pairs = [(a, b) for a, b in zip(st.foes, foes)]
    return (bytes([soft, len(pairs)]) + bytes(v for p in pairs for v in p) + bytes([len(new)])
            + bytes(v for p in sorted(new.items()) for v in p))


def apply(rb, cards):
    """Tables: per card (the order of `cards`) the word address of its rooms' list, 0 = none; a list = count, then the rooms' addresses."""
    rooms = generate(rb)
    recs, lists = {n: [record(st, r) for r in rs] for n, (st, rs) in rooms.items()}, {}
    size = 2 * len(cards) + sum(1 + 2 * len(v) + sum(map(len, v)) for v in recs.values())
    base = rb.alloc([n for n in ("free_eb", "free_ea", "free_e9", "pad_d2") if n in rb.regions], bytes(size), "Endless rooms (features/rooms.py)")
    head, body, at = bytearray(), bytearray(), (base & 0xFFFF) + 2 * len(cards)
    for n in cards:
        v = recs[n]
        lists[n] = at + len(body) if v else 0
        if v:
            p = at + len(body) + 1 + 2 * len(v)
            body.append(len(v))
            for r in v:
                body += p.to_bytes(2, "little")
                p += len(r)
            body += b"".join(v)
        head += lists[n].to_bytes(2, "little")
    data = bytes(head + body)
    if len(data) != size or (base & 0xFFFF) + size > 0x10000:
        raise BuildError("Endless rooms: table size")
    rb.d[off(base):off(base) + size] = data
    return dict(base=base, bytes=size, counts={n: len(v) for n, v in recs.items()}, rooms=rooms)
