"""SB6 QA suites: scenarios on fixtures (tools/qa/engine.py) and what each one must show.

Facts measured in Mesen for these checks (SB5's ids unless said; docs/ROM_MAP.md has the routines):
  animations ($079F+obj), d = 0 right 1 down 2 left 3 up:
    walk 1+d, stand $46+d, punch $27+d, lift $2C, carry walk $2F+d, carry stand $4A+d, throw $33+d,
    idle (no input ~200 frames) $15, death $16, onto a Louie $17, off it (hit) $19, riding 9+d, cornered $21,
    victory $20, time up $1F; Louie (actor seat + $0128): walk $23+d, idle $3D+d
  sound: commands through $C0:0E7F ("C"): bomb $26, explosion $2A + fire range, pierce bomb's $34 + range,
    kick $27, punch $28, bounce $29, item $3F, lift (group 3 id 2) $50, Louie n's cry $48 + n, Louie hit $42,
    time up $58 + $55, cornered $5E, enemy death $5F, player death $60, 1-6 mecha death (crowd) $61; stage
    clear = request (0, $21) (command 3), boss victory music = request (0, $0F)
  abilities $7E:4ED5+seat: 01 remote, 02 kick, 04 power glove (blue: lift / throw), 08 boxing glove (red:
    punch, Y), 10 pierce, 20 magnet bomb (SB5's mine), 40 search bomb; fire range $17CA+seat; time $0E1E minutes / $0E1D seconds
  World 1 portal: object type ($04FF+obj) 6, mapping $049F+obj 1 off / 2 on / 3 blank, cell $1152 bit 6, door cell
    $7F:FB10/11, request (2, $33) when it appears; enemy HP $1662+actor (knights 2, 180 frames grace after a hit)
  Louie abilities: Y on a Louie -> $C4:54F6 by type $16C2 (0 red punch: $15BA, request (2, $38); 1 green dash: $1782
    bit 0; 2 pink jump: $1782 bit 1, (2, $23); 3 yellow; 4 bomb throw: $0E90 bit 5; 5 a bomb under the rider; 6 black,
    SB6: (2, $35)); enemy routine pointer $155A/$1572/$158A+actor; SB6 state $7F:E800 (!PUSH +$18, !TRAIN +$1C0);
    $15A2 bit 2 = no flame test (also SB5's start shield), $170A vest timer; these fixtures' main loop runs from
    scenario frame ~52 (steps at T0 + k)
  world map music: ZONE1 = SB1's driver (S-DSP DIR $A3, song samples 2 4 7, SFX 0 = port 1 $80: sample 6 on voice
    0), ZONE2 = SB2's (DIR $58, SFX $51 = port 0: sample 8 on voice 0); $1036 = zone - 1
"""
import os
import struct

from . import engine
from .engine import Fixture, Scenario

R, D, L, U = range(4)
DIRS = ("right", "down", "left", "up")
STEP = {R: (1, 0), D: (0, 1), L: (-1, 0), U: (0, -1)}
OPP = {R: L, L: R, D: U, U: D}

WALK, STAND, PUNCH, CARRY_WALK, CARRY_STAND, THROW, RIDE = 0x01, 0x46, 0x27, 0x2F, 0x4A, 0x33, 0x09
LIFT, IDLE, DEATH, MOUNT, DISMOUNT, CORNERED, VICTORY, TIMEUP = 0x2C, 0x15, 0x16, 0x17, 0x19, 0x21, 0x20, 0x1F
LOUIE_WALK, LOUIE_IDLE = 0x23, 0x3D
RIDE_ALL = (0x05, 0x14)       # riding: 4 animations per Louie kind (seen: $05-$08, $09-$0C, $0D-$10, $11-$14)
SFX = dict(bomb=0x26, kick=0x27, punch=0x28, bounce=0x29, item=0x3F, lift=0x50, louie_hit=0x42, timeup=0x58,
           cornered=0x5E, enemy=0x5F, death=0x60, crowd=0x61)
EXPLOSION, PIERCE = 0x2A, 0x34
LOUIE_CRY = 0x48
B_REMOTE, B_KICK, B_GLOVE, B_BOXING, B_PIERCE = 0x01, 0x02, 0x04, 0x08, 0x10

# fixtures: the 9 characters of the picker grid in four Normal Game starts, 4 players, 1-1 (FX_C: char7 twice,
# P1 on color 31 = palette id $FC + seat, past the direct ids; P3 on color 4; FX_D: char8 (Big Bomber, every
# walk / carry / idle / victory streamed pose by pose) twice, so two seats stream at once, with char7 and Bomberman)
FX_A = Fixture("w1_0D_A", picks=((0, 0), (1, 1), (2, 2), (5, 3)))
FX_B = Fixture("w1_0D_B", picks=((3, 1), (4, 2), (6, 1), (0, 4)))
FX_C = Fixture("w1_0D_C", picks=((7, 30), (1, 0), (7, 3), (2, 5)))
FX_D = Fixture("w1_0D_D", picks=((8, 0), (7, 1), (8, 6), (0, 2)))
# (a pick's character = its cell of the character select; the 11th, Bonsaber Bomber, is SB5's character 9 with tables of its
# own: features/bombers.py EXTRA_CHARS, sheet char12)
FX_E = Fixture("w1_0D_E", picks=((9, 0), (10, 0), (10, 30), (9, 5)))
CHAR_FX = (FX_A, FX_B, FX_C, FX_D, FX_E)


def sheet_char(cell):
    """The sheet of a cell of the character select."""
    from sb6.features import bombers
    return bombers.PICK_CHARS[cell]


def stock_char(cell):
    """$16C2 of a seat that chose this cell."""
    from sb6.features import bombers
    c = bombers.PICK_CHARS[cell]
    return bombers.EXTRA_BASE if c in bombers.EXTRA_CHARS else c
DIFF = 0x1FCA2                          # asm/modes.asm: 0 EASY, 1 NORMAL, 2 HARD (limited lives), 3 HARDCORE; 1 in the fixtures
QUAD = ((3, 3), (11, 3), (3, 9), (11, 9))          # each seat's own 5 x 5 arena in 1-1 (no shared flames)
STAGES = {0x0D: "1-1", 0x11: "1-2", 0x18: "1-3", 0x10: "1-4", 0x17: "1-5", 0x67: "1-6", 0x68: "1-7",
          0x1C: "2-1", 0x23: "2-2", 0x24: "2-3", 0x27: "2-4", 0x25: "2-5", 0x26: "2-6", 0x6A: "2-7", 0x6C: "3-8",
          0x2B: "3-1", 0x2C: "3-2", 0x2D: "3-3", 0x2E: "3-4", 0x2F: "3-5", 0x30: "3-6", 0x31: "3-7"}
WORLD2 = tuple(s for s, n in STAGES.items() if n.startswith("2-"))   # (features/world2.py CHAIN)
WORLD3 = tuple(s for s, n in STAGES.items() if n.startswith("3-"))   # (features/world3.py CHAIN: back to the World 3 Hall)


# boss fights: their seats start at 1-6's spots, not in the corners (spawn checks)
BOSS_ARENAS = (0x67, 0x68, 0x26, 0x6A, 0x31, 0x6C)


def stage_fx(stage):
    return Fixture(f"s{stage:02X}_4p", stage=stage, ready=120)


def cell(x, y):
    return y * 16 + x


def arenas(seats=range(4), r=2, k=1):
    """Clears each seat's quadrant (collision only) and puts the seat in its middle."""
    st = []
    for s in seats:
        cx, cy = QUAD[s]
        st += [[k, "cell", cell(x, y), 0] for y in range(cy - r, cy + r + 1) for x in range(cx - r, cx + r + 1)]
        st.append([k + 1, "place", s, cx, cy])
    return st


class Result(list):
    """[(check, ok, detail)]"""

    def ok(self, name, cond, detail=""):
        self.append((name, bool(cond), detail))
        return cond


def _has_seq(ids, want):
    """want appears in order (not necessarily adjacent) in ids."""
    it = iter(ids)
    return all(any(x == w for x in it) for w in want)


def _cmds(log, cmd, since=0):
    return [k for k, c in log.cmds if c == cmd and k >= since]


# ---------------------------------------------------------------- characters / picker
def picker_eval(fx):
    def ev(logs, boot):
        res = Result()
        l = logs["p_info"]
        chars, pals, objs = l.value("chars"), l.value("pals"), l.value("objs")
        slots = l.value("slots")
        cg = l.value("cg")
        for s, (c, k) in enumerate(fx.picks):
            res.ok(f"P{s + 1} character {c}", chars[s] == stock_char(c), f"$16C2 = {chars[s]}")
        res.ok("4 different palettes", len(set(pals[:4])) == 4, " ".join(f"{p:02X}" for p in pals[:4]))
        pk = boot.get("picker_cg")
        for s in range(4):
            slot = slots[objs[s]] if objs[s] != 0xFF else None
            if slot is None:
                res.ok(f"P{s + 1} in the stage", False, "no object")
                continue
            got = cg[32 * slot + 2:32 * slot + 32]
            want = pk[32 * s + 2:32 * s + 32] if pk else None
            res.ok(f"P{s + 1} colors = picked colors", want is not None and got == want,
                   f"slot {slot}" + ("" if pk else ", no picker colors measured"))
        own = [slots[o] for o in objs[:4] if o != 0xFF]
        res.ok("every seat its own OBJ palette", len(set(own)) == 4, f"slots {own}")
        return res
    return ev


def picker_scenarios():
    return [Scenario("p_info", 3, steps=[[1, "read", "chars", 0x16C2, 5], [1, "read", "pals", 0x16DA, 5],
                                         [1, "read", "objs", 0x17FA, 4], [1, "read", "slots", 0x06DF, 0x30],
                                         [1, "readcg", "cg", 128, 128]])]


# ---------------------------------------------------------------- animations (+ their sounds and poses)
def anim_scenarios():
    sc = [Scenario("a_walk", 4 * 40 + 10, pose=(0, 1, 2, 3),
                   steps=arenas() + [[5 + 40 * d, "pad", s, DIRS[d], 36] for d in range(4) for s in range(4)]),
          Scenario("a_idle", 330, steps=[], pose=(0, 1, 2, 3))]
    for d in range(4):
        dx, dy = STEP[d]
        st, st2, st3 = arenas(), arenas(), arenas()
        for s in range(4):
            cx, cy = QUAD[s]
            o = 10 * s
            st += [[1, "poke", 0x4ED5 + s, B_BOXING], [6 + o, "pad", s, "a", 3], [12 + o, "place", s, cx - dx, cy - dy],
                   [20 + o, "pad", s, DIRS[d], 3], [28 + o, "pad", s, "y", 4]]
            st2 += [[1, "poke", 0x4ED5 + s, B_KICK], [6 + o, "pad", s, "a", 3], [12 + o, "place", s, cx - dx, cy - dy],
                    [20 + o, "pad", s, DIRS[d], 25]]
            # lift, walk with it one way, stand facing d, throw it at blocks: it must bounce on to a free cell
            st3 += [[1, "poke", 0x4ED5 + s, B_GLOVE], [3, "cell", cell(cx + 2 * dx, cy + 2 * dy), 0x80],
                    [3, "cell", cell(cx + 3 * dx, cy + 3 * dy), 0x80], [3, "cell", cell(cx + 4 * dx, cy + 4 * dy), 0x80],
                    [6 + o, "pad", s, "a", 3], [14 + o, "pad", s, "a", 70], [24 + o, "pad", s, DIRS[OPP[d]], 14],
                    [44 + o, "pad", s, DIRS[d], 3]]
        st2 = [[1, "burn", 4]] + st2            # (no enemy in a kicked bomb's way: it depends on the fixture)
        sc += [Scenario(f"a_punch_{DIRS[d]}", 100, steps=st, pose=(0, 1, 2, 3)),
               Scenario(f"a_kick_{DIRS[d]}", 90, steps=st2),
               Scenario(f"a_throw_{DIRS[d]}", 200, steps=st3, pose=(0, 1, 2, 3))]
    # cornered: walls all around, a bomb; then (not invincible) the death
    st = arenas()
    for s in range(4):
        cx, cy = QUAD[s]
        st += [[3, "cell", c, 0x30] for c in (cell(cx + 1, cy), cell(cx - 1, cy), cell(cx, cy + 1), cell(cx, cy - 1))]
        st += [[200 + 12 * s, "pad", s, "a", 3]]
    sc.append(Scenario("a_cornered_death", 520, steps=st, invincible=False, pose=(0, 1, 2, 3)))
    # (the Normal Game's clock stops with the SB6 HUD, asm/hud.asm time_gate: turned off here to see the pose)
    sc.append(Scenario("a_timeup", 300, steps=[[1, "poke", 0x1FB40, 0], [1, "poke", 0x0E1E, 0], [1, "poke", 0x0E1D, 2]],
                       pose=(0, 1, 2, 3)))
    # victory: enemies burnt, the door's soft block blown, P1 on the door; the next stage must start
    sc.append(Scenario("a_victory", 900, steps=[[5, "burn", 30], [60, "door_blast", 0], [262, "door", 0],
                                                [264, "pad", 0, "down", 1]], pose=(0, 1, 2, 3)))
    # Louies: every seat takes an egg (types 0-3, then 4-5), rides 4 ways, then a bomb throws it off
    st = []
    side = ((1, "right"), (-1, "left"), (1, "right"), (-1, "left"))      # a free cell next to each corner start
    for s in range(4):
        o = 40 * s
        st += [[2 + o, "louie_type", s], [2 + o, "item", s, 0x15, side[s][0]], [3 + o, "pad", s, side[s][1], 20]]
    st += [[200 + 40 * d, "pad", s, DIRS[d], 36] for d in range(4) for s in range(4)]
    st += [[370, "read", "mobj", 0x17FA + 19, 5], [370, "read", "mchr", 0x16C2 + 19, 5], [370, "read", "slots", 0x06DF, 0x30],
           [370, "read", "pset", 0x2B10, 16], [370, "read", "pobj", 0x17FA, 4]]
    st += [[380 + 10 * s, "pad", s, "a", 3] for s in range(4)]
    sc.append(Scenario("a_louies", 700, steps=st, pose=(0, 1, 2, 3), invincible=False))
    for a, b in ((2, 3), (4, 5)):
        st = [[2, "louie_type", a], [2, "item", 0, 0x15, 1], [3, "pad", 0, "right", 20],
              [42, "louie_type", b], [42, "item", 1, 0x15, -1], [43, "pad", 1, "left", 20]]
        sc.append(Scenario(f"a_cries{a}{b}", 120, steps=st))
    return sc


def anim_eval(fx):
    chars = {s: sheet_char(c) for s, (c, _) in enumerate(fx.picks)}

    def poses(res, tag, name, logs):
        """One check per scenario: every seat's frames are poses of its character's sheet."""
        from . import poses as P
        from .engine import pose_file
        try:
            l = logs[name]
            out = P.check(pose_file(tag, name), chars, until=min([k for k, m in l.modes[1:]] or [1 << 30]))
        except FileNotFoundError:
            res.ok(f"{name}: poses", False, "no pose dump")
            return
        bad = {a: v for a, v in out.items() if v[1] or not v[0]}
        res.ok(f"{name}: every frame a pose of the seat's character", not bad,
               "; ".join(f"P{a + 1} (char {chars[a]}) {v[1]} of {v[0]} frames torn, frame:anim "
                         + " ".join(f"{f}:{an:02X}" for f, an in v[2][:3]) for a, v in bad.items()))

    def ev(logs, boot, tag):
        res = Result()
        have = logs.keys()
        if "a_walk" in have:
            l = logs["a_walk"]
            for s in range(4):
                ids = l.anim_ids(s)
                res.ok(f"walk: P{s + 1} walks 4 ways", all(WALK + d in ids for d in range(4)), _ids(ids))
            poses(res, tag, "a_walk", logs)
        if "a_idle" in have:
            l = logs["a_idle"]
            for s in range(4):
                res.ok(f"idle: P{s + 1} plays $15", IDLE in l.anim_ids(s), _ids(l.anim_ids(s)))
        for d in range(4):
            n = DIRS[d]
            if f"a_punch_{n}" in have:
                l = logs[f"a_punch_{n}"]
                for s in range(4):
                    res.ok(f"punch {n}: P{s + 1} ${PUNCH + d:02X}", PUNCH + d in l.anim_ids(s), _ids(l.anim_ids(s)))
                res.ok(f"punch {n}: punch + bounce sounds x4", len(_cmds(l, SFX["punch"])) >= 4 and len(_cmds(l, SFX["bounce"])) >= 4,
                       f"punch {len(_cmds(l, SFX['punch']))}, bounce {len(_cmds(l, SFX['bounce']))}")
                poses(res, tag, f"a_punch_{n}", logs)
            if f"a_kick_{n}" in have:
                l = logs[f"a_kick_{n}"]
                res.ok(f"kick {n}: kick sound x4", len(_cmds(l, SFX["kick"])) >= 4, f"{len(_cmds(l, SFX['kick']))}")
            if f"a_throw_{n}" in have:
                l = logs[f"a_throw_{n}"]
                for s in range(4):
                    ids = l.anim_ids(s)
                    res.ok(f"throw {n}: P{s + 1} lift, carry, stand, throw",
                           _has_seq(ids, [LIFT, CARRY_WALK + OPP[d], CARRY_STAND + d, THROW + d]), _ids(ids))
                lifts = len([1 for k, g, i in l.reqs if (g, i) == (3, 2)])
                res.ok(f"throw {n}: lift sound x4", lifts >= 4 and _cmds(l, SFX["lift"]), f"{lifts} requests, {len(_cmds(l, SFX['lift']))} played")
                res.ok(f"throw {n}: bounces over taken cells", len(_cmds(l, SFX["bounce"])) >= 8,
                       f"{len(_cmds(l, SFX['bounce']))} bounce sounds (>= 2 per bomb)")
                poses(res, tag, f"a_throw_{n}", logs)
        if "a_cornered_death" in have:
            l = logs["a_cornered_death"]
            for s in range(4):
                ids = l.anim_ids(s)
                res.ok(f"cornered: P{s + 1} $21 then $16", _has_seq(ids, [CORNERED, DEATH]), _ids(ids))
            res.ok("cornered: sound $5E", _cmds(l, SFX["cornered"]), "")
            res.ok("death: 4 deaths, sound $60", len({s for _, s in l.deaths}) == 4 and _cmds(l, SFX["death"]),
                   f"deaths {l.deaths}, $60 x{len(_cmds(l, SFX['death']))}")
            poses(res, tag, "a_cornered_death", logs)
        if "a_timeup" in have:
            l = logs["a_timeup"]
            for s in range(4):
                res.ok(f"time up: P{s + 1} $1F", TIMEUP in l.anim_ids(s), _ids(l.anim_ids(s)))
            res.ok("time up: sounds $58 $55", _cmds(l, SFX["timeup"]) and _cmds(l, 0x55), "")
            poses(res, tag, "a_timeup", logs)
        if "a_victory" in have:
            l = logs["a_victory"]
            for s in range(4):
                res.ok(f"victory: P{s + 1} $20", VICTORY in l.anim_ids(s), _ids(l.anim_ids(s)))
            res.ok("victory: enemies' death sound", _cmds(l, SFX["enemy"]) or any(c == SFX["enemy"] for _, c in l.gsfx), "")
            res.ok("victory: clear jingle (request 0/$21)", any((g, i) == (0, 0x21) for _, g, i in l.reqs), "")
            res.ok("victory: next stage 1-2 ($11)", any(m == 0x11 for _, m in l.modes), f"modes {l.modes}")
            poses(res, tag, "a_victory", logs)
        if "a_louies" in have:
            l = logs["a_louies"]
            mobj, mchr = l.value("mobj"), l.value("mchr")
            slots, pset, pobj = l.value("slots"), l.value("pset"), l.value("pobj")
            for s in range(4):
                an = l.anims.get(s, [])
                ids = [a for _, a in an]
                jumps = [k for k, a in an if MOUNT <= a < MOUNT + 4]
                res.ok(f"Louie: P{s + 1} jumps on ($17-$1A)", any(k < 300 for k in jumps), _ids(ids))
                ride = {a for k, a in an if k < 380 and RIDE_ALL[0] <= a <= RIDE_ALL[1]}
                res.ok(f"Louie: P{s + 1} rides 4 ways (4 riding animations, $05-$14 by Louie)", len(ride) == 4, _ids(ids))
                res.ok(f"Louie: P{s + 1} thrown off when hit", any(k >= 380 for k in jumps), _ids(ids))
                lids = l.anim_ids(19 + s)
                res.ok(f"Louie: P{s + 1}'s Louie animates (walk 4 ways, idle)", len(set(lids)) >= 5, _ids(lids))
                res.ok(f"Louie: P{s + 1}'s Louie goes away when hit", l.objs.get(19 + s, [(0, 0)])[-1][1] == 0xFF,
                       f"objects {l.objs.get(19 + s)}")
            cries = [c - LOUIE_CRY for _, c in l.cmds if LOUIE_CRY <= c < LOUIE_CRY + 6]
            kinds = [mchr[i] for i in range(4)] if mchr else []
            res.ok("Louie: 4 hatches (types 0, 1, 2, 3): the 3rd and 4th become one of the 2 loaded kinds",
                   cries[:2] == [0, 1] and len(cries) == 4 and set(cries) <= {0, 1}, f"cries {cries}")
            res.ok("Louie: each cry = the Louie that came out", sorted(cries) == sorted(k for k in kinds if k < 6),
                   f"cries {cries}, Louies {kinds}")
            res.ok("Louie: hit sound $42 x4", len(_cmds(l, SFX["louie_hit"])) >= 4, f"{len(_cmds(l, SFX['louie_hit']))}")
            if mobj:
                lslots = {slots[o] for o in mobj[:4] if o != 0xFF}
                seats = {slots[o] for o in pobj if o != 0xFF}
                res.ok("Louie palettes: in Louie slots ($2B10 = $FF)", lslots and all(pset[sl] == 0xFF for sl in lslots),
                       f"Louie slots {sorted(lslots)}, ids {[pset[sl] for sl in sorted(lslots)]}")
                res.ok("Louie palettes: seats keep their own slots", len(seats) == 4 and not (seats & lslots), f"seats {sorted(seats)}")
                kinds = {mchr[i] for i in range(4) if mobj[i] != 0xFF}
                res.ok("Louie palettes: at most 2 Louie colors at once", len(kinds) <= 2, f"Louie characters {sorted(kinds)}")
            poses(res, tag, "a_louies", logs)
        for a, b in ((2, 3), (4, 5)):
            if f"a_cries{a}{b}" in have:
                l = logs[f"a_cries{a}{b}"]
                cries = [c - LOUIE_CRY for _, c in l.cmds if LOUIE_CRY <= c < LOUIE_CRY + 6]
                res.ok(f"Louie: cries of types {a} and {b} ($48 + type)", cries == [a, b], f"cries {cries}")
        return res
    return ev


def _ids(ids):
    return " ".join(f"{a:02X}" for a in ids[:24])


# ---------------------------------------------------------------- sounds of the bombs, enemies, items
def sfx_scenarios():
    def bombs(name, ranges, bits):
        st = []
        for s, f in enumerate(ranges):
            st += [[1, "poke", 0x17CA + s, f], [1, "poke", 0x4ED5 + s, bits], [5 + 40 * s, "pad", s, "a", 3]]
        return Scenario(name, 340, steps=st)
    return [bombs("s_fire", (1, 2, 5, 8), 0), bombs("s_pierce", (1, 3, 6, 8), B_PIERCE),
            Scenario("s_enemy", 120, steps=[[5, "burn", 30]]),
            Scenario("s_item", 60, steps=[[2, "item", 0, 0x01, 1], [5, "pad", 0, "right", 20]]),
            Scenario("s_remote", 140, steps=[[1, "poke", 0x4ED5, B_REMOTE], [5, "pad", 0, "a", 3], [100, "pad", 0, "b", 3]])]


def sfx_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        for name, base, ranges in (("s_fire", EXPLOSION, (1, 2, 5, 8)), ("s_pierce", PIERCE, (1, 3, 6, 8))):
            l = logs[name]
            res.ok(f"{name}: bomb drop $26 x4", len(_cmds(l, SFX["bomb"])) >= 4, f"{len(_cmds(l, SFX['bomb']))}")
            want = [base + f for f in ranges]
            got = [c for _, c in l.cmds if EXPLOSION < c <= PIERCE + 8]
            res.ok(f"{name}: explosion sound by range " + " ".join(f"${w:02X}" for w in want), got == want,
                   "got " + " ".join(f"${c:02X}" for c in got))
        l = logs["s_enemy"]
        res.ok("enemy death sound $5F", _cmds(l, SFX["enemy"]), "")
        l = logs["s_item"]
        res.ok("item pickup sound $3F", _cmds(l, SFX["item"]), "")
        l = logs["s_remote"]
        ex = [k for k, c in l.cmds if c == EXPLOSION + 2]
        res.ok("remote bomb explodes on B", ex and 100 <= ex[0] <= 110, f"explosion at {ex}")
        return res
    return ev


# ---------------------------------------------------------------- music (and the boot's title / menu music)
# (3-1: SB3's Swamp Attack opens with 9 s of a short bass alone, sounding 25 % of the time there too)
SPARSE = {0x2B: 5}


def music_scenarios():
    return [Scenario("m_music", 600, steps=[[1, "music"]] + [[k, "read", "song", 0x03CD, 1] for k in (10, 590)])]


def music_eval(stage):
    def ev(logs, boot, tag):
        res = Result()
        l = logs["m_music"]
        u = l.values.get("music_stats")
        if u:
            b = u[-1][1]
            frames, busy, pages = b[0] | b[1] << 8, b[2] | b[3] << 8, b[4:260]
            top = sorted(range(256), key=lambda p: -pages[p])[:3]
            res.ok(f"{STAGES[stage]}: music plays (voices sounding)", busy >= frames // SPARSE.get(stage, 2),
                   f"{busy} of {frames} frames with a voice sounding")
            res.ok(f"{STAGES[stage]}: no stream runs (SPC PC never $70xx-$77xx)",
                   not any(pages[0x70:0x78]),
                   "PC pages " + " ".join(f"${p:02X}:{pages[p] * 4}" for p in top))
        else:
            res.ok(f"{STAGES[stage]}: music measured", False, "no stats")
        res.ok(f"{STAGES[stage]}: >= 50 fps without input (stage frame 300 on)", all(r >= 50 for k, r in l.fps if k >= 240),
               f"{[r for _, r in l.fps]}")
        if stage == 0x0D:
            t = boot.get("title_music")
            res.ok("title: music streams ($0100 = 1, SPC PC in the stream driver $70xx-$77xx)", t and t[0] == 1 and 0x70 <= t[1] < 0x78,
                   f"$0100 = {t[0] if t else '?'}, SPC PC page ${t[1] if t else 0:02X}")
            p = boot.get("picker_music")
            res.ok("character selection (before the save files): the save menu song plays ($010A = 2, $019C = 1)",
                   p and p[0] == 2 and p[1] == 1, f"$010A = {p[0] if p else '?'}, $019C = {p[1] if p else '?'}")
            m = boot.get("menu_music")
            res.ok("Normal Game menu after the picker: save menu music ($010A = 2)", m and m[0] == 2,
                   f"$010A = {m[0] if m else '?'}")
        return res
    return ev


# ---------------------------------------------------------------- music through the pause menu
# The pause keeps the stage music going (features/pause.py skips SB5's driver commands $10/6 and $10/7): P1 pauses,
# the music is measured for MPAUSE_LEN frames with the menu up ($1D1D = 1) and again after Start resumes.
MPAUSE_IN, MPAUSE_LEN = 30, 300


def music_pause_scenarios(stage):
    p = 1150 if stage == 0x6C else 910 if stage in (0x68, 0x6A, 0x31) else PAUSE_FROM            # (1-7's intro holds the players: as pierce_scenarios)
    if stage == 0x27:                                    # (2-4's song, SB2's 4-1, starts with 4 drum hits over 0.7 s)
        p += 60
    a, b = p + MPAUSE_IN, p + MPAUSE_IN + MPAUSE_LEN
    st = [[p - 200, "music"], [p - 1, "music_end"],
          [p, "pad", 0, "start", 3], [a, "music"], [a + 5, "read", "paused", 0x1D1D, 1], [b, "music_end"],
          [b - 5, "read", "paused", 0x1D1D, 1], [b + 2, "pad", 0, "start", 3], [b + 30, "read", "paused", 0x1D1D, 1],
          [b + 31, "music"], [b + 231, "music_end"]]
    return [Scenario("m_pause", b + 240, steps=st)]


def music_pause_eval(stage):
    name = STAGES[stage]

    def stats(b):
        return b[0] | b[1] << 8, b[2] | b[3] << 8, b[260] | b[261] << 8

    def ev(logs, boot, tag):
        res = Result()
        l = logs["m_pause"]
        u = [v for _, v in l.values.get("music_stats", [])]
        paused = [v[0] for _, v in l.values.get("paused", [])]
        res.ok(f"{name}: Start pauses and Start again resumes ($1D1D 1, 1, 0)", paused == [1, 1, 0], f"{paused}")
        if len(u) != 3:
            res.ok(f"{name}: music measured before / during / after the pause", False, f"{len(u)} stats")
            return res
        for what, b in zip(("before the pause", "during the pause", "after the resume"), u):
            frames, busy, notes = stats(b)
            res.ok(f"{name}: music plays {what} (voices sounding, notes starting)",
                   busy >= frames // SPARSE.get(stage, 2) and notes >= frames // 30,
                   f"{busy} of {frames} frames sounding, {notes} notes")
        return res
    return ev


# ---------------------------------------------------------------- spawns: every seat's start in every stage
# The rule of tools/coop4_check.py (spawn_safety): with any random soft blocks each seat can drop a bomb and
# hide within 5 + 5 cells, no enemy starts fewer than 6 walking cells away, and a seat is shut in by soft
# blocks in stages that scatter them. Here from the stage fixture's savestate (seconds, not a full run).
CORNERS = ((0, 0), (1, 0), (0, 1), (1, 1))     # (right half, lower half) of P1-P4 outside the boss stages


def _corners(stage, cells):
    """(right half, lower half) of each start; 3-2: Unity's, the corners of the square inside the rails."""
    if stage == 0x2C:
        from sb6.features import world3
        at = [16 * r + c for c, r in world3.SPAWN32]
        return [tuple(map(bool, CORNERS[at.index(c)])) if c in at else None for c in cells]
    return [((c & 15) >= 8, (c >> 4) >= 7) for c in cells]


def spawn_scenarios():
    return [Scenario("sp_start", 260, steps=[[k, "spawn"] for k in range(0, 260, 5)], invincible=False)]


def spawn_eval(stage):
    def ev(logs, boot):
        import os, sys
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import coop4_check
        res = Result()
        l = logs["sp_start"]
        snap = [(int(m.split()[1]), m.split(" ", 3)[3].replace("|", "\n")) for m in l.msgs if " spawn " in m]
        name = STAGES[stage]
        has_en = [k for k, t in snap if t.split("enemies")[1].strip()]
        if not snap:
            res.ok(f"{name}: start state read", False, "no spawn line")
            return res
        k0 = has_en[0] + 60 if has_en else snap[-1][0]   # (1-6: no enemies, its rival is seat 4)

        text = min(snap, key=lambda s: abs(s[0] - k0))[1]
        seats = [int(x, 16) for x in text.split("seats ")[1].split("\n")[0].split()]
        if stage == 0x10:
            kinds = sorted(int(e.split(":")[1], 16) for e in text.split("enemies")[1].splitlines()[0].split())
            res.ok("1-4: two UFOs, both horned robots and the bomb robot with four seats",
                   kinds == [4, 4, 0x35, 0x35, 0x36], str(kinds))
        res.ok(f"{name}: the 4 seats are in the stage", all(c != 0xFF for c in seats), " ".join(f"{c:02X}" for c in seats))
        res.ok(f"{name}: 4 different start cells", len(set(seats)) == 4, " ".join(f"({c & 15},{c >> 4})" for c in seats))
        if stage not in BOSS_ARENAS:
            where = _corners(stage, seats)
            res.ok(f"{name}: P1-P4 start in their own corners (P1 top left, P2 top right, P3 bottom left, P4 bottom right)",
                   all(w == (bool(a), bool(b)) for w, (a, b) in zip(where, CORNERS)),
                   " ".join(f"P{s + 1}({c & 15},{c >> 4})" for s, c in enumerate(seats)))
        bad = coop4_check.spawn_safety(text, stage not in BOSS_ARENAS, stage in coop4_check.FIXED, stage in coop4_check.LAVA, stage in coop4_check.PASS40)
        res.ok(f"{name}: every start is safe (bomb + hide with any soft blocks, enemies >= 6 cells, shut in)",
               not bad, "; ".join(bad))
        res.ok(f"{name}: nobody dies standing still at the start (stage frames 120-380)", not l.deaths,
               f"deaths {l.deaths}")
        return res
    return ev


# ---------------------------------------------------------------- game over -> continue (co-op)
# Every seat dies without a life, P3 last: SB5's game over ($C5:3B37) runs the player reset ($C4:286F, co-op
# c4_tail). $1D25 was co-op's participant mask then ($04): it left !count ($0129) 1 and a stage with no bomber,
# retried forever. Continue (Start on the game over screen and the world map) must bring the 4 seats back.
def gameover_scenarios():
    st = [[5, "poke", 0x1D23, 0], [5, "poke", DIFF, 2]] + [[400 + 120 * i, "burn", 30, s] for i, s in enumerate((0, 1, 3, 2))]
    st += [[k, "read", "m", 0x1031, 1] for k in range(0, 2100, 10)]
    st += [[k, "read", "c", 0x0129, 4] for k in range(0, 2100, 10)]
    st += [[k, "read", "o", 0x17FA, 4] for k in range(0, 2100, 10)]
    st += [[k, "pad", 0, "start", 4] for k in range(700, 1700, 90)]
    return [Scenario("gameover", 2100, steps=st, invincible=False)]


def gameover_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        l = logs["gameover"]
        m, c, o = (dict(l.values.get(n, [])) for n in ("m", "c", "o"))
        over = next((k for k in sorted(m) if m[k][0] == 0x08), None)
        back = next((k for k in sorted(m) if over and k > over and m[k][0] == 0x0D), None)
        res.ok("game over (P3 last) -> continue: the stage starts again", back is not None, f"game over {over}, stage {back}")
        end = max(o) if o else None
        res.ok("continue: 4 players again (!count 4, every seat in !pmask), 4 bombers in the stage",
               back is not None and c[end][0] == 4 and c[end][3] == 0x0F and all(b != 0xFF for b in o[end]),
               f"count/roster/pmask {c[end].hex() if end else '-'}, objects {o[end].hex() if end else '-'}")
        return res
    return ev


# ---------------------------------------------------------------- 1-6: SB1 World 5's tournament
def b16_scenarios():
    st = [[k, "burn", 10, 4] for k in range(300, 3000, 150)]
    st += [[k, "read", "duel", 0x1FBFD, 1] for k in range(0, 3600, 50)]
    st += [[k, "read", "intro", 0x1FBD4, 1] for k in range(0, 400, 5)]
    st += [[k, "read", "pos", 0x182A, 4] for k in range(0, 400, 5)]
    st += [[k, "read", "items", 0x1152, 256] for k in range(0, 3600, 100)]
    st += [[k, "read", "imap", 0x145A, 256] for k in range(2400, 3100, 30)]
    st += [[k, "pad", s, ("left", "right", "up", "down")[s], 20] for k in range(5, 300, 40) for s in range(4)]
    return [Scenario("b16_duels", 3600, steps=st, watch=(4,), exec=(0xC54557,))]


def b16_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        l = logs["b16_duels"]
        duels = []
        for _, v in l.values.get("duel", []):
            if not duels or duels[-1] != v[0]:
                duels.append(v[0])
        res.ok("1-6: duels white -> black -> Golden ($67 $69 $6B)", duels[:3] == [0x67, 0x69, 0x6B],
               " ".join(f"${d:02X}" for d in duels))
        deaths = [k for k, a in l.anims.get(4, []) if a == DEATH]
        res.ok("1-6: three rivals die", len(deaths) == 3, f"rival deaths at {deaths}")
        crowd = [k for k, c in l.cmds if c == SFX["crowd"]]
        dsfx = [k for k, c in l.cmds if c == SFX["death"]]
        res.ok("1-6: mechas' deaths = crowd $61 (x2)", len(deaths) == 3 and len([k for k in crowd if k < deaths[2]]) == 2,
               f"crowd at {crowd}")
        from sb6.features import voice_sfx as V
        starts = [k for k, c in l.cmds if c == V.CMD]
        jing = [k for k, g, i in l.reqs if (g, i) == (0, 0x20) and (len(deaths) < 3 or k < deaths[2])]   # (not 1-7's)
        # (the start jingle plays once, when the white duel begins: the next duels follow on without it)
        res.ok("1-6: SB6's \"start\" voice after the start jingle (SFX $63)",
               len(jing) >= 1 and all(any(j < k < j + 120 for k in starts) for j in jing),
               f"jingles {jing}, $63 at {starts}")
        res.ok("1-6: Golden's death = death sound $60", len(deaths) == 3 and any(k >= deaths[2] - 2 for k in dsfx),
               f"$60 at {dsfx}")
        # intro: the players' pads are held while the rival walks in
        intro = l.values.get("intro", [])
        done = next((k for k, v in intro if v[0] >= 2), None)
        pos = l.values.get("pos", [])
        moved = [k for (k, v), (_, w) in zip(pos, pos[1:]) if done and k < done - 5 and v != w]
        res.ok("1-6 intro: players held until the rival is in", done is not None and not moved,
               f"intro done at {done}, moves at {moved[:5]}")
        rid = [a for _, a in l.anims.get(4, [])]
        res.ok("1-6 intro: rival walks in", WALK + 1 in rid, _ids(rid))
        for s in range(4):
            ids = [a for k, a in l.anims.get(s, []) if done and k < done - 5]   # ("intro" is read every 5 frames)
            res.ok(f"1-6 intro: P{s + 1} no idle / walk", not any(a == IDLE or WALK <= a < WALK + 4 for a in ids), _ids(ids))
        counts = [(k, sum(1 for b in v if b & 0x80)) for k, v in l.values.get("items", [])]
        placed = [int(m.split()[1]) for m in l.msgs if " exec C54557 " in m]   # (an item may be taken within 100 frames)
        res.ok("1-6: items appear during the duels", any(n > 0 for k, n in counts if 300 < k < 2500)
               or any(300 < k < 2500 for k in placed),
               f"placed at {placed[:8]}; " + " ".join(f"{k}:{n}" for k, n in counts[:20]))
        drops = [int(m.split()[1]) for m in l.msgs if " exec C54557 A=000B" in m]
        on_map = any(0x0B in v for _, v in l.values.get("imap", []))
        res.ok("1-6: the Golden drops the kick ($0B, SB5 $C5:4557 after its death)",
               len(deaths) == 3 and any(k > deaths[2] for k in drops),
               f"drop at {drops}" + ("" if on_map else " (burnt before it was seen: a bomb of the Golden's went off on it)"))
        res.ok("1-6: victory: all seats $20", all(VICTORY in l.anim_ids(s) for s in range(4)), "")
        res.ok("1-6: boss victory music (request 0/$0F)", any((g, i) == (0, 0x0F) for _, g, i in l.reqs), "")
        res.ok("1-6: next stage 1-7 ($68)", any(m == 0x68 for _, m in l.modes), f"modes {l.modes}")
        res.ok("1-6: >= 50 fps", all(r >= 50 for k, r in l.fps if 120 < k < (deaths[-1] if deaths else 3000)),
               f"worst {min([r for k, r in l.fps if 120 < k] or [0])}")
        return res
    return ev


# 1-6 with P3/P4 out at the start (they join with Start later): before the Golden Bomber (the stands' last
# blackout, asm/world1.asm spawn_reset) every seat goes back to its start: P1/P2 where they started, P3/P4 their
# spawn cells $4E8D/$4EA5 (keep_spawn; before, their stale x/y from before they joined). x = column * 16,
# y = row * 16 ($182A / $1872); intro phase $7F:FBD4 (3 = the stands blink, then 0 / 1 the Golden walks in).
def b16_out_scenarios():
    st = [[0, "read", "sx", 0x4E8D, 4], [0, "read", "sy", 0x4EA5, 4], [0, "read", "x0", 0x182A, 4],
          [0, "read", "y0", 0x1872, 4], [265, "poke", 0x1D23, 3], [265, "poke", DIFF, 2], [270, "pad", 2, "start", 3], [300, "pad", 3, "start", 3]]
    st += [[k, "burn", 10, 4] for k in range(400, 3000, 150)]
    st += [[k, "pad", s, ("left", "right", "up", "down")[s], 20] for k in range(340, 1200, 40) for s in range(4)]
    st += [[k, "read", "iph", 0x1FBD4, 1] for k in range(0, 3600, 5)]
    st += [[k, "read", "x", 0x182A, 4] for k in range(0, 3600, 5)]
    st += [[k, "read", "y", 0x1872, 4] for k in range(0, 3600, 5)]
    return [Scenario("b16_out", 3600, steps=st)]


def b16_out_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        l = logs["b16_out"]
        sx, sy, x0, y0 = (l.value(n) for n in ("sx", "sy", "x0", "y0"))
        want = [(x0[s], y0[s]) if s < 2 else (sx[s] * 16, sy[s] * 16) for s in range(4)] if sx and x0 else None
        iph = dict(l.values.get("iph", []))
        xs, ys = dict(l.values.get("x", [])), dict(l.values.get("y", []))
        blink = [k for k in sorted(iph) if iph[k][0] == 3]
        after = next((k for k in sorted(iph) if blink and k > blink[-1]), None)
        got = [(xs[after][s], ys[after][s]) for s in range(4)] if after in xs else None
        cell = lambda p: f"({(p[0] + 8) >> 4},{(p[1] + 8) >> 4})"
        res.ok("1-6 (P3/P4 joined later): before the Golden every seat is back at its start",
               bool(want and got) and got == want,
               f"at {after}: " + (" ".join(cell(p) for p in got) if got else "-") +
               " want " + (" ".join(cell(p) for p in want) if want else "-"))
        return res
    return ev


# ---------------------------------------------------------------- 1-7: SB1 2-8's clown
CLOWN_HITT, CLOWN_INVT = 96, 192    # asm/sb1_enemies.asm !HITT, !INVT


def b17_scenarios():
    st = [[k, "burn_clown", 8] for k in range(560, 3000, 110)]
    st += [[k, "read", "clown", 0x1E000, 0x40] for k in range(0, 2400, 10)]
    st += [[k, "read", "pos", 0x182A, 4] for k in range(0, 600, 5)]
    st += [[k, "readcg", "bg3", 48, 16] for k in range(0, 2000, 50)]
    st += [[k, "pad", s, ("left", "right", "up", "down")[s], 20] for k in range(5, 400, 40) for s in range(4)]
    st += [[k, "read", "hdma", 0x1E200, 0xE0 * 2] for k in (400, 450)]
    st += [[k, "read", "cwh", 0x1E000, 0x40] for k in range(500, 2700)]     # every frame: the hits' blink / pictures
    st += [[k, "clownpic"] for k in range(300, 2700)]
    st += [[1, "hdmawatch", 3600]]
    # The scripted hits can skip face E or its white counterpart. Request
    # both separately through the regular picture loader, without any hits.
    poses = [[k, "poke", 0x1E007, 4 if k < 740 else 9] for k in range(680, 800)]
    poses += [[k, "clownpic"] for k in range(680, 800)]
    return [Scenario("b17_fight", 3600, steps=st), Scenario("b17_poses", 810, steps=poses)]


# 1-7's darkness with one player (P2-P4 out of the stage, PUSH START): the intro's hold rewrote SB5's
# frames-standing count to 0 every frame, SB5 sent the stand pose's strip again each frame (1 KB of vblank) and
# the NMI ended on lines 2-130 of the next frame, after the HDMA init: stray lit lines, the light hole gone.
B17_1P = Fixture("s68_1p", stage=0x68, players=1, ready=30)


def b17_dark_scenarios():
    st = [[1, "hdmawatch", 1500]]
    st += [[k, "read", "clown", 0x1E000, 0x40] for k in range(0, 1500, 10)]
    st += [[k, "shot", f"f{k:04d}"] for k in range(420, 520, 4)]
    return [Scenario("b17_dark", 1500, steps=st)]


def dark_lines(path):
    """Mean brightness of each line of a screenshot at its sides (x 24-71, 184-231: outside the light hole)."""
    from PIL import Image
    px = Image.open(path).convert("RGB").load()
    xs = list(range(24, 72, 2)) + list(range(184, 232, 2))
    return [sum(sum(px[x, y]) for x in xs) / len(xs) for y in range(224)]


def hdma_ok(res, l, who):
    late = [h for h in l.hdma_late if h[2]]     # (a late write of 0, nothing on: loading, fades, harmless)
    res.ok(f"1-7 {who}: the NMI ends inside the vblank (HDMA never turned on on a visible line)", not late,
           f"{len(late)} late, e.g. {late[:6]}")


def b17_dark_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        l = logs["b17_dark"]
        hdma_ok(res, l, "1P darkness")
        cl = dict(l.values.get("clown", []))
        dark = []
        for k in range(420, 520, 4):
            from .engine import OUT
            p = os.path.join(OUT, f"{tag}.log_b17_dark_f{k:04d}.png")
            c = cl.get(k - k % 10)
            if os.path.exists(p) and c and c[0x3B] and c[0x39] >= 24:
                dark.append((k, dark_lines(p)))
        if not dark:
            res.ok("1-7 1P darkness: screenshots of the dark intro", False, "no frame with the darkness on")
            return res
        base = [sorted(L[y] for _, L in dark)[len(dark) // 2] for y in range(224)]
        bad = [(k, [y for y in range(32, 210) if L[y] > base[y] + 40][:6]) for k, L in dark]
        bad = [b for b in bad if b[1]]
        res.ok("1-7 1P darkness: no lit lines across the dark screen (same picture every frame)", not bad,
               f"{len(dark)} frames; bright lines {bad[:4]}")
        return res
    return ev


def clown_pics_check(res, got):
    """Every picture of the clown as decoded into VRAM (map and tiles) = the sheet, pixel by pixel, but for the
    few pixels of the cells clown_bg leaves blank."""
    from sb6.features import sb1_enemies as en
    _, sheet = en.clown_halves()
    seen, bad = {}, []
    for k, v in got:
        pic, b, m, tiles = v[0], v[1], v[2:2 + 960], v[2 + 960:]
        first = (0x340, 0x380)[b]
        wrong = 0
        for ty in range(15):
            for tx in range(32):
                w = m[64 * ty + 2 * tx] | m[64 * ty + 2 * tx + 1] << 8
                c = (tx if tx < 8 else 15 - tx, ty)
                want = sheet[pic].get(c, (0,) * 64) if tx < 16 and pic < len(sheet) else (0,) * 64
                t = [0] * 64
                if w & 0x3FF:
                    e = tiles[32 * ((w & 0x3FF) - first):][:32] if first <= (w & 0x3FF) < first + 64 else bytes(32)
                    for y in range(8):
                        for x in range(8):
                            i = sum((e[2 * y + (q & 1) + (q >> 1) * 16] >> (7 - x) & 1) << q for q in range(4))
                            t[(7 - y if w & 0x8000 else y) * 8 + (7 - x if w & 0x4000 else x)] = i
                    pal = dict(zip(en.CLOWN_PALS, en.CLOWN_SLOTS)).get(w >> 10 & 7)
                    t = [i and (pal[i - 1] if pal else -1) for i in t]
                    if not w & 0x2000:
                        wrong += 64
                if tx >= 8:                         # the sheet's left half mirrored
                    want = [want[y * 8 + 7 - x] for y in range(8) for x in range(8)]
                wrong += sum(a != z for a, z in zip(t, want))
        seen[pic] = wrong
        if wrong > 18:
            bad.append((pic, wrong))
    need = set(range(en.CLOWN_PICS))
    res.ok(f"1-7: the clown's {en.CLOWN_PICS} pictures decoded into VRAM as the sheet", need <= set(seen) and not bad,
           f"seen {sorted(seen)}, wrong pixels {[(p, n) for p, n in sorted(seen.items()) if n]}")


def b17_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        l = logs["b17_fight"]
        hdma_ok(res, l, "4P darkness / fight")
        clown_pics_check(res, l.values.get("clownpic", []) + logs["b17_poses"].values.get("clownpic", []))
        cl = l.values.get("clown", [])
        phase = [(k, v[0]) for k, v in cl]
        hits = [(k, v[8]) for k, v in cl]
        held = [(k, v[0x19]) for k, v in cl]
        fight = next((k for k, p in phase if p >= 3), None)
        res.ok("1-7 intro: players held ($7F:E019 = $A5) until the fight", any(v == 0xA5 for k, v in held if fight and k < fight),
               f"fight from {fight}")
        pos = l.values.get("pos", [])
        moved = [k for (k, v), (_, w) in zip(pos, pos[1:]) if fight and k < fight - 5 and v != w]
        res.ok("1-7 intro: nobody moves", fight is not None and not moved, f"moves at {moved[:5]}")
        for s in range(4):
            ids = [(k, a) for k, a in l.anims.get(s, []) if fight and k < fight]
            bad = [(k, a) for k, a in ids if a == IDLE or WALK <= a < WALK + 4]
            res.ok(f"1-7 intro: P{s + 1} faces up, no idle / walk", not bad and any(a == STAND + U for _, a in ids),
                   " ".join(f"{k}:{a:02X}" for k, a in ids[:10]))
        dark = [(k, v[0x39], v[0x3B]) for k, v in cl]
        res.ok("1-7 intro: the lights go out and come back",
               any(on for _, _, on in dark) and dark and not dark[-1][2], f"{[(k, a, b) for k, a, b in dark if b][:3]}")
        hd = l.value("hdma")
        hole = False
        if hd:
            lines = [(hd[2 * i], hd[2 * i + 1]) for i in range(0xE0)]
            hole = any(0 < a < b < 0xFF for a, b in lines[30:])
        res.ok("1-7 intro: window around the face (light hole)", hole, "")
        # a hit: stunned (phase 4) CLOWN_HITT frames, invulnerable ($3C) CLOWN_INVT frames, white silhouette ($2E)
        # meanwhile 4 frames in 8; the hit counter ($08) unchanged until it is over
        cw = l.values.get("cwh", [])
        first = next((k for k, v in cw if v[0] == 4), None)
        stun = [k for k, v in cw if first and k >= first and v[0] == 4]
        stun = len([k for i, k in enumerate(stun) if k - first == i])
        inv = [(k, v) for k, v in cw if first and k > first and v[0x3C]]
        inv = [(k, v) for i, (k, v) in enumerate(inv) if k - first - 1 == i]
        runs = []
        for k, v in inv:                # the picture shown ($2F): white (7-10) or not; SB1's own white flash after
            w = 7 <= v[0x2F] <= 10      # the stun (states $14 / $18) must not add to the blink
            if runs and runs[-1][0] == w:
                runs[-1][1] += 1
            else:
                runs.append([w, 1])
        # (video frames: a lag frame, under 60 fps, holds the game a frame: a run may last one frame more)
        lens = [n for _, n in runs[1:-1]]
        ihits = {v[8] for k, v in inv}
        after = [v for k, v in cw if inv and k == inv[-1][0] + 1]
        res.ok(f"1-7 hit: stunned {CLOWN_HITT} frames, invulnerable {CLOWN_INVT} (moving again meanwhile), blinking "
               "white 4 frames in 8, the picture again after it",
               CLOWN_HITT <= stun <= CLOWN_HITT * 21 // 20 and CLOWN_INVT <= len(inv) + 1 <= CLOWN_INVT * 21 // 20 and lens
               and all(4 <= n <= 6 for n in lens) and len(ihits) == 1 and after and after[0][0x2E] == 0,
               f"stunned {stun}, invulnerable {len(inv) + 1}, hits {sorted(ihits)}, runs {[n for _, n in runs]}")
        # the stun's picture ($07): D (3, the hurt face) after a hit while it runs crying (state $03 = $0C), else N (0)
        faces, bad = [], []
        for (k0, v0), (k1, v1) in zip(cw, cw[1:]):
            if v0[0] == 3 and v1[0] == 4 and k1 == k0 + 1:
                want = 3 if v0[3] == 0x0C else 0
                got = {v[7] for k, v in cw if k1 + 2 <= k < k1 + CLOWN_HITT - 4 and v[0] == 4}
                faces.append((k1, v0[3], sorted(got)))
                if got != {want}:
                    bad.append(k1)
        res.ok("1-7 hit: stunned with the hurt face (D) when hit while running (state $0C), else N",
               faces and not bad and any(s == 0x0C for _, s, _ in faces),
               " ".join(f"{k}:state {s:02X} pics {g}" for k, s, g in faces))
        hs = [h for _, h in hits]
        res.ok("1-7: 8 hits to beat it", hs and max(hs) == 8 and 0 in hs, f"hits {sorted(set(hs), reverse=True)}")
        red = [(k, v[0x18], v[8]) for k, v in cl]
        bad = [(k, r_, h) for k, r_, h in red if fight and k > fight and (r_ == 1) != (h < 4) and h > 0]
        res.ok("1-7: red colors exactly below half the hits", red and not bad, f"wrong at {bad[:4]}")
        cg = l.values.get("bg3", [])
        if cg:
            def redness(b):
                w = [b[2 * i] | b[2 * i + 1] << 8 for i in range(16)]
                return sum(x & 31 for x in w) - sum(x >> 10 & 31 for x in w)
            first = redness(cg[0][1])
            res.ok("1-7: lower half turns red (BG palette 3)", any(redness(v) > first + 20 for _, v in cg),
                   f"red - blue: start {first}, max {max(redness(v) for _, v in cg)}")
        dead = next((k for k, p in phase if p >= 5), None)
        res.ok("1-7: death explosions (sound $2C)", dead and len([k for k, c in l.cmds if c == 0x2C and k > dead]) >= 10, "")
        res.ok("1-7: victory: all seats $20", all(VICTORY in l.anim_ids(s) for s in range(4)), "")
        res.ok("1-7: boss victory music (request 0/$0F)", any((g, i) == (0, 0x0F) for _, g, i in l.reqs), "")
        res.ok("1-7: next mode $1C", any(m == 0x1C for _, m in l.modes), f"modes {l.modes}")
        res.ok("1-7: no seat died", not l.deaths or all(k > (dead or 0) for k, _ in l.deaths), f"{l.deaths}")
        res.ok("1-7: >= 50 fps", all(r >= 50 for k, r in l.fps if 120 < k < (dead or 2000)),
               f"worst {min([r for k, r in l.fps if 120 < k < (dead or 2000)] or [0])}")
        return res
    return ev


# ---------------------------------------------------------------- 1-6 / 1-7: the seats while an intro holds them
# ---------------------------------------------------------------- 2-7: SB6 Unity's Sun Mask (asm/sb1_enemies.asm sun_*)
# its state: the clown's block $7F:E000 (phase $00, timer $01, picture $07, hits $08, x $0B, y $0D, red $18, held $19, BG2
# on $1A, invulnerable $3C, kind $3E; shots $80-$87; sun_*: $B8 attack timer, $BB pose, $BC angry (word), $BE eyes'
# direction, $BF hurt eyes, $C4 heart; angry $E0 state, $E1 its frames, $E7 target, $E8 / $EA circle's center); OAM
# shadow $08BF, BG2 on the main screen $030F bit 1
SUN_STAGE = 0x6A
SUN_HP, SUN_HURT, SUN_INV = 10, 30, 120          # features/sb1_enemies.py sun_defs SHP, SHURT, SINV
SUN_BOX = (0x28, 0xC8, 0x28, 0xB0)               # SXLO, SXHI, SYLO, SYHI
SUN_ANGRY = (60, 157, 300, 60)                   # SFRZ, SACIRC, SACHT, SASTOP
SUN_RAD = 20                                     # SARAD
SUN_EYES = (40, 42, 44, 46)                      # TEYE + 0 / 2 / 4, TEYEHURT (from its OBJ tile base $073F)
SUN_EYEUP = 6                                    # SEYEUP: angry faces (4-6)
SUN_EYEUPH, SUN_EYEXH = 5, 2                     # SEYEUPH: its damaged face (1); SEYEXH - SEYEX (its holes: wider apart)
SUN_RADIUS, SUN_BRAD = 32, 41                    # SRAD (a seat's center dies under it), SBRAD (a bomb's cell center)
SUN_CLOSED, SUN_BLINKN = 7, 6
SUN_CHASE_HIT = 1850                             # b27_heart: a flame on it while its angry chase runs                    # sunmask.CLOSED, SBLKN: its intro's blink
SUN_DOWN, SUN_INTRO = 120, 180                   # SDOWNT, SINTRO (half Unity's speed)
SUN_MAG_DUMP = 2850                              # the Magnet Bomber's tiles are in VRAM
SUN_END = 2400                                   # b27_fight: its death, blink and the Magnet Bomber's from about here


def sun_eye_ys(oam, ctb):
    """OAM shadow (544 bytes) -> the y of the Sun Mask's eye sprites (tiles ctb + SUN_EYES)."""
    eyes = {(ctb + t) & 0x1FF for t in SUN_EYES}
    return [oam[4 * i + 1] for i in range(128)
            if oam[4 * i + 1] < 224 and (oam[4 * i + 2] | (oam[4 * i + 3] & 1) << 8) in eyes]


def b27_scenarios():
    st = [[k, "burn_clown", 8] for k in range(330, 4000, 100)]
    st += [[k, "read", "sun", 0x1E000, 0xF2] for k in range(0, 4000, 5)]
    st += [[k, "read", "sh", 0x15A2, 4] for k in range(0, 400, 2)]           # no start shield (2-7 as 2-6)
    st += [[k, "read", "oam", 0x08BF, 544] for k in range(SUN_END, SUN_END + 500)]   # its eyes blink with its face
    st += [[k, "read", "tm", 0x030F, 1] for k in range(SUN_END, SUN_END + 500)]
    st += [[k, "read", "pos", 0x182A, 4] for k in range(0, 300, 5)]
    st += [[k, "pad", s, ("left", "right", "up", "down")[s], 20] for k in range(5, 300, 40) for s in range(4)]
    st += [[k, "read", "sunf", 0x1E000, 0x40] for k in range(0, 2000)]       # every frame: eyes, hits, blink
    st += [[k, "read", "eye", 0x1E0BE, 1] for k in range(0, 600)]
    st += [[k, "clownpic"] for k in range(100, 3200)]
    st += [[300, "read", "dyn", 0x1152, 256]]                                # no spring left (the field's outer ring)
    st += [[k, "read", "win", 0x0AEA, 1] for k in range(0, 400, 2)]           # HDMA 7 (its descent's window)
    st += [[k, "readvr", "txt", 0x4000 + 32 * 14, 64] for k in range(0, 400, 2)]   # BG3 rows 14-15: STAGE 2-7
    st += [[k, "read", "cht", 0x1E200, 24] for k in range(0, 400, 2)]
    st += [[k, "read", "vofs", 0x0321, 1] for k in range(0, 400, 2)]
    st += [[k, "read", "mag", 0x1E0CC, 4] for k in range(2000, 4000)]          # its end: the Magnet Bomber's death steps
    st += [[SUN_MAG_DUMP, "dump", "mag"]]
    # its second kiss's heart flies to P1, then to P4, who stays (invincible here); a flame on its cell ($9B) breaks it
    # (a bomb would be gone: the Sun Mask passes by) -> angry: still, a circle, the chase after P4, still
    sh = [[1545, "burn_at", 0x9B, 12], [SUN_CHASE_HIT, "burn_clown", 8]] + [[k, "read", "sun", 0x1E000, 0xF2] for k in range(1300, 2400)]
    sh += [[k, "read", "oam", 0x08BF, 544] for k in range(1300, 1700)]
    sh += [[k, "read", "kiss", 0x1E000, 0xF2] for k in range(1150, 1300, 5)] + [[k, "clownpic"] for k in range(1150, 1300)]
    return [Scenario("b27_fight", 4000, steps=st), Scenario("b27_heart", 2400, steps=sh)]


def sun_angry_check(res, hv, ha):
    """2-7's angry (asm/sb1_enemies.asm angry, Unity's AngryRoutine): still, a clockwise circle of SUN_RAD px, the chase
    (under a pixel a frame: a walking bomber gets away), still, then its bounce; frames counted while it fights."""
    import math
    run = [(k, v) for k, v in hv if k in set(ha) and v[0] == 3]
    seq = [v[0xE0] for i, (k, v) in enumerate(run) if i == 0 or v[0xE0] != run[i - 1][1][0xE0]]
    lens = [len([1 for k, v in run if v[0xE0] == st]) for st in range(4)]
    res.ok(f"2-7 angry: still, a circle, the chase, still ({SUN_ANGRY} frames), then it bounces again",
           seq == [0, 1, 2, 3] and all(abs(a - b) <= 2 for a, b in zip(lens, SUN_ANGRY))
           and any(v[0xBC] == 0 and v[0] == 3 for k, v in hv if ha and k > ha[-1]),
           f"states {seq}, frames {lens}")
    circ = [(v[0x0B], v[0x0D], v[0xE8] | v[0xE9] << 8, v[0xEA] | v[0xEB] << 8) for k, v in run if v[0xE0] == 1]
    x0, x1, y0, y1 = SUN_BOX
    far = [(x, y) for x, y, cx, cy in circ if x0 < x < x1 and y0 < y < y1 and abs(math.hypot(x - cx, y - cy) - SUN_RAD) > 2]
    turn, last = 0.0, None
    for x, y, cx, cy in circ:
        a = math.atan2(y - cy, x - cx)
        if last is not None:
            turn += (a - last + math.pi) % (2 * math.pi) - math.pi
        last = a
    res.ok(f"2-7 angry: a whole circle of {SUN_RAD} px, clockwise on the screen",
           circ and not far and 300 <= math.degrees(turn) <= 380, f"{len(circ)} frames, off {far[:3]}, "
                                                                   f"turned {math.degrees(turn):.0f} deg")
    ch = [(v[0x0B] << 8 | v[0x0A], v[0x0D] << 8 | v[0x0C]) for k, v in run if v[0xE0] == 2]
    steps = [max(abs(b[0] - a[0]), abs(b[1] - a[1])) for a, b in zip(ch, ch[1:])]
    res.ok("2-7 angry chase: it moves, under a pixel a frame on each axis (Unity: 2.25 units / s, slower near)",
           steps and max(steps) < 0x100 and sum(steps) > 0x2000, f"most {max(steps or [0])}/256 px, "
                                                                  f"{sum(steps) / 256:.0f} px in all")


def sun_eyes_check(res, hv, oam):
    """Its eyes in its eye holes: SUN_EYEUP px higher on the angry faces (4-6), SUN_EYEUPH on the damaged one (1) than
    on the others (screenshots: sun_screen_check)."""
    sv = dict(hv)
    rel = {"walk": [], "hurt": [], "angry": []}
    for k, o in oam:
        v = sv.get(k)
        if not v or v[0] not in (3, 4, 5) or not v[0x1A]:
            continue
        ys = sun_eye_ys(o, v[0x1C] | v[0x1D] << 8)
        pic = v[0x13 + v[0x12]]
        if ys:
            rel["hurt" if pic == 1 else "angry" if pic in (4, 5, 6) else "walk"].append(ys[0] - v[0x0D])
    mode = {b: max(set(r), key=r.count) if r else None for b, r in rel.items()}
    res.ok(f"2-7: its eyes {SUN_EYEUP} px higher on its angry faces, {SUN_EYEUPH} on its damaged one (their eye holes)",
           None not in mode.values() and mode["walk"] - mode["angry"] == SUN_EYEUP
           and mode["walk"] - mode["hurt"] == SUN_EYEUPH,
           ", ".join(f"{n} {m} ({len(rel[n])} frames)" for n, m in mode.items()))


def b27_shot_scenarios():
    """Screenshots of every frame (tools/qa/sun_screen.py): its descent, intro and first hits (+ its radius and a bomb
    it touches); its heart and angry; its fatal hit and death. Each in its own Mesen run (~100 s each at most)."""
    rd = lambda a, b: [[k, "read", "sun", 0x1E000, 0xF2] for k in range(a, b)]
    shots = lambda a, b: [[150, "shot", "ref"]] + [[k, "shot", f"f{k}"] for k in range(a, b)]
    burns = lambda b: [[k, "burn_clown", 8] for k in range(330, b, 100)]
    s1 = burns(1250) + rd(230, 1250) + shots(240, 1250)
    s2 = [[1545, "burn_at", 0x9B, 12], [SUN_CHASE_HIT, "burn_clown", 8]] + rd(1290, 2260) + shots(1300, 2260)
    s3 = burns(2900) + rd(2330, 2900) + shots(2340, 2900) + [[k, "read", "oam", 0x08BF, 544] for k in range(2340, 2900)]
    # its radius: P4's center kept (dx, dy) from its center 20 frames each; then P4 drops a bomb under it, up to 3 tries (its hit, $15A2, taken back: it could not let go)
    tch = [[k, "stick", 3, dx, dy, 20] for k, (dx, dy) in zip(range(620, 780, 40), SUN_TOUCH)]
    for t, dx, dy in ((800, 0, 30), (840, 16, 26), (880, -16, 26)):     # (under it may be a hard block: no bomb there)
        tch += [[t, "stick", 3, dx, dy, 30], *([k, "poke", 0x15A5, 1] for k in range(t, t + 9)), [t + 5, "pad", 3, "a", 3]]
    tch += [[k, "read", "km", 0x1E028, 1] for k in range(600, 930)] + rd(600, 930)
    tch += [[k, "read", "fuse", 0x0E40, 20] for k in range(790, 930)] + [[k, "read", "used", 0x1752, 4] for k in range(790, 930)]
    return [[Scenario("b27_s1", 1251, steps=s1), Scenario("b27_touch", 931, steps=tch)],
            [Scenario("b27_s2", 2261, steps=s2)], [Scenario("b27_s3", 2901, steps=s3)]]


SUN_TOUCH = ((0, 28), (24, 24), (-30, 0), (0, -36))     # P4's center from its center: in, out (34 px), in, out


def b27_shot_eval(part):
    def ev(logs, boot, tag):
        from . import sun_screen as ss
        res = Result()
        sc = {0: "b27_s1", 1: "b27_s2", 2: "b27_s3"}[part]
        l = logs[sc]
        sv = dict(l.values.get("sun", []))
        rng = {0: range(240, 1250), 1: range(1300, 2260), 2: range(2340, 2900)}[part]
        rows, probs = ss.face_frames(engine.OUT, tag, sc, sv, rng)
        what = {0: "its descent, intro and first hits", 1: "its heart, angry", 2: "its fatal hit, death"}[part]
        for kind, text in (("see-through", "never the floor through its eye holes (an eye behind each)"),
                           ("eyes alone", "never its eyes without its face"),
                           ("face no eyes", "never its face without its eyes"),
                           ("face gone", "its face never gone outside its blinks"),
                           ("heart under", "its heart over its face")):
            bad = [p for p in probs if p[1] == kind]
            res.ok(f"2-7 screen ({what}): {text}", rows and not bad,
                   f"{len(rows)} frames; " + "; ".join(f"f{k} {d}" for k, _, d in bad[:4]) + (f" (+{len(bad) - 4})" if len(bad) > 4 else ""))
        if part == 0:
            intro = [(k, v) for k, v in sorted(sv.items()) if v[0] == 2]
            closed = [k for k, v in intro if v[0x13 + v[0x12]] == SUN_CLOSED]
            seen = [r["k"] for r in rows if r["pic"] == SUN_CLOSED and r["match"] >= 0.6]
            last = intro[-1][1] if intro else None
            res.ok("2-7 intro: after its eyes' turn a blink of both eyes (its closed face), open again before the fight",
                   SUN_BLINKN <= len(closed) <= SUN_BLINKN + 3 and len(seen) >= SUN_BLINKN - 1 and last is not None
                   and last[0x13 + last[0x12]] == 0 and closed and closed[0] > intro[0][0] + 120,
                   f"closed face in frames {closed[:1]}..{closed[-1:]} ({len(closed)}), on the screen {len(seen)}")
            dn = [r for r in rows if r["ph"] == 1 and r["holes"] > 20]
            res.ok("2-7 intro: its eyes with its face while it comes down", dn and all(r["eye"] >= 3 for r in dn),
                   f"{len(dn)} frames with its eye holes below the HUD")
            t = logs["b27_touch"].values
            km, tv = dict(t.get("km", [])), dict(t.get("sun", []))
            got = [all(bool(km.get(k, [0])[0] & 8) for k in range(a + 4, a + 20)) for a in range(620, 780, 40)]
            want = [dx * dx + dy * dy < SUN_RADIUS ** 2 for dx, dy in SUN_TOUCH]
            res.ok(f"2-7: a seat dies under {SUN_RADIUS} px from its center (Unity's circle of 2 units)",
                   got == want and all(not any(km.get(k, [0])[0] & 8 for k in range(a + 4, a + 20))
                                       for a, w in zip(range(620, 780, 40), want) if not w),
                   f"P4 at {SUN_TOUCH}: hit {got}")
            fz, used = dict(t.get("fuse", [])), dict(t.get("used", []))
            on = [k for k in sorted(fz) if any(fz[k])]
            res.ok("2-7: a bomb it touches is gone at once, given back, without its fire (Unity's destroyBombsOnTouch)",
                   on and len(on) <= 12 and used.get(on[-1] + 2, b"x")[3] == 0 and not any(fz[k][i] for k in sorted(fz)
                   if k > on[-1] for i in range(20)) and all(tv[k][0] == 3 for k in range(800, 830) if k in tv),   # (no fire: not hurt)
                   f"bomb from f{on[:1]} to f{on[-1:]}, P4's bombs out {used.get(on[-1] + 2, b'?')[3:4].hex() if on else '?'}")
        if part == 2:
            fatal = next((k for k, v in sorted(sv.items()) if v[0] >= 5), None)
            bad = []
            for k, o in l.values.get("oam", []):
                v = sv.get(k)
                if not v or v[0] not in (5, 6) or not v[0x1A]:
                    continue
                ctb = v[0x1C] | v[0x1D] << 8
                tiles = [(o[4 * i + 2] | (o[4 * i + 3] & 1) << 8, o[4 * i + 3] & 0xC0) for i in range(128)
                         if o[4 * i + 1] < 224 and (o[4 * i + 2] | (o[4 * i + 3] & 1) << 8) in
                         {(ctb + t) & 0x1FF for t in SUN_EYES}]
                if not tiles or any(t != (ctb + 44) & 0x1FF or f != 0x80 for t, f in tiles):   # TEYE + 4, V flip
                    bad.append(k)
            res.ok("2-7: from its fatal hit on, its death eyes only (looking down), drawn with its face",
                   fatal is not None and not bad, f"fatal hit f{fatal}, other eyes in {bad[:5]}")
        return res
    return ev


def sun_pics_check(res, got):
    """Every face of the Sun Mask as sent into VRAM (12 x 12 map words, its tiles, the BG palettes) = the sheet's
    pixels (features/sunmask.py: a face of over 64 tiles has its most alike ones merged: a few pixels off)."""
    import numpy as np
    from PIL import Image
    from sb6.features import sunmask as sm
    data = sm.sun_bg()
    pals = dict(zip(sm.SUN_PALS, data["pals"]))
    img = np.asarray(Image.open(os.path.join(sm.ASSETS, sm.SHEET + ".png")).convert("RGBA"))
    seen, bad = {}, []
    for k, v in got:
        pic, b, m, tiles = v[0], v[1], v[2:2 + 960], v[2 + 960:]
        first = (0x340, 0x380)[b]
        wrong = 0
        for ty in range(12):
            for tx in range(12):
                w = m[64 * ty + 2 * tx] | m[64 * ty + 2 * tx + 1] << 8
                cell = img[8 * ty:8 * ty + 8, sm.SIZE * pic + 8 * tx:sm.SIZE * pic + 8 * tx + 8]
                want = [-1 if p[3] < 128 else sm._bgr(p) for p in cell.reshape(-1, 4)]
                t = [-1] * 64
                if w & 0x3FF:
                    e = tiles[32 * ((w & 0x3FF) - first):][:32] if first <= (w & 0x3FF) < first + 64 else bytes(32)
                    pal = pals.get(w >> 10 & 7, [])
                    for y in range(8):
                        for x in range(8):
                            i = sum((e[2 * y + (q & 1) + (q >> 1) * 16] >> (7 - x) & 1) << q for q in range(4))
                            t[(7 - y if w & 0x8000 else y) * 8 + (7 - x if w & 0x4000 else x)] = \
                                -1 if not i else (pal[i - 1] if i <= len(pal) else -2)
                    if not w & 0x2000:
                        wrong += 64
                wrong += sum(a != z for a, z in zip(t, want))
        seen[pic] = wrong
        if wrong > 96:                              # (face 2: 69 tiles, 5 merged: 62 pixels)
            bad.append((pic, wrong))
    res.ok(f"2-7: the Sun Mask's faces sent into VRAM as the sheet (8 x 8 tiles, flipped ones shared)",
           {0, 1, 2, 3} <= set(seen) and not bad, f"seen {sorted(seen)}, wrong pixels {[(p, n) for p, n in sorted(seen.items()) if n]}")


def b27_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        l = logs["b27_fight"]
        hl = logs.get("b27_heart")
        sun_pics_check(res, l.values.get("clownpic", []) + (hl.values.get("clownpic", []) if hl else []))
        sv = l.values.get("sun", [])
        phase = [(k, v[0]) for k, v in sv]
        fight = next((k for k, p in phase if p >= 3), None)
        res.ok("2-7: the Sun Mask's kind ($7F:E03E = 1)", sv and all(v[0x3E] == 1 for _, v in sv), "")
        res.ok("2-7 intro: players held ($7F:E019 = $A5) until the fight",
               fight and any(v[0x19] == 0xA5 for k, v in sv if k < fight) and all(v[0x19] != 0xA5 for k, v in sv
                                                                                   if fight + 10 < k and v[0] == 3),
               f"fight from {fight}")
        pos = l.values.get("pos", [])
        moved = [k for (k, v), (_, w) in zip(pos, pos[1:]) if fight and k < fight - 5 and v != w]
        res.ok("2-7 intro: nobody moves", fight is not None and not moved, f"moves at {moved[:5]}")
        ys = [(k, v[0x0D]) for k, v in sv if v[0] == 1]
        res.ok(f"2-7 intro: it comes down from behind the HUD to its place (y $58) in {SUN_DOWN} frames, its eyes "
               f"look round in {SUN_INTRO}",
               ys and SUN_DOWN - 2 <= len(ys) * 5 <= SUN_DOWN + 6 and
               SUN_INTRO - 6 <= 5 * len([k for k, v in sv if v[0] == 2]) <= SUN_INTRO + 6 and
               ys and ys[0][1] >= 0xC0 and any(v[0x0D] == 0x58 for k, v in sv if v[0] == 2),
               f"y {[hex(y) for _, y in ys[::4]]}")
        ph = dict((k, v[0]) for k, v in l.values.get("sunf", []))
        dirs = {v[0] for k, v in l.values.get("eye", []) if ph.get(k) == 2}
        res.ok("2-7 intro: its eyes turn round (8 directions)", dirs == set(range(8)), f"{sorted(dirs)}")
        xs = [(v[0x0B], v[0x0D]) for k, v in sv if v[0] == 3]
        x0, x1, y0, y1 = SUN_BOX
        res.ok("2-7 fight: it moves inside its box (a cell further each way than before, 2 up)",
               len(set(xs)) > 20 and all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in xs)
               and min(x for x, y in xs) < 0x38 and min(y for x, y in xs) < 0x48 - 16,
               f"{len(set(xs))} places, x {min(x for x, y in xs)}-{max(x for x, y in xs)}, "
               f"y {min(y for x, y in xs)}-{max(y for x, y in xs)}" if xs else "")
        sh = [(k, v.hex(" ")) for k, v in l.values.get("sh", []) if any(b & 0x84 == 0x04 for b in v)]
        res.ok("2-7 start: no start shield (no $15A2 bit 2 on any seat, as 2-6)", not sh, f"{sh[:3]}")
        wink = [k for k, v in sv if v[7] == 2 and any(v[0x80:0x88])]
        kiss = [k for k, v in sv + (hl.values.get("kiss", []) if hl else []) if v[7] == 3 and v[0xC4] == 1]
        res.ok("2-7 fight: winks (its face 2, 8 stars)", wink and any(all(v[0x80:0x88]) for k, v in sv if k in wink),
               f"at {wink[:3]}")
        res.ok("2-7 fight: kisses (its face 3, a heart)", bool(kiss), f"at {kiss[:3]}")
        broke = [k for k, v in sv if v[0xC4] >= 2]
        angry = [k for k, v in sv if v[0xBC] | v[0xBD] << 8]
        apics = {v[7] for k, v in sv if v[0xBC] | v[0xBD] << 8}
        res.ok("2-7: a burnt heart makes it angry (faces 4-6)", not broke or (angry and apics >= {4, 5, 6}),
               f"heart burnt at {broke[:2]}, angry at {angry[:2]}, faces {sorted(apics)}")
        hv = logs.get("b27_heart") and logs["b27_heart"].values.get("sun", [])
        hb = next((k for k, v in hv or [] if v[0xC4] >= 2), None)
        ha = [k for k, v in hv or [] if hb and k >= hb and v[0xBC] | v[0xBD] << 8]
        hfaces = {v[7] for k, v in hv or [] if k in ha}
        res.ok("2-7: a flame breaks the heart -> angry (also when the same flame hurts it), faces 4-6",
               hb is not None and ha and ha[0] - hb <= 4 and hfaces >= {4, 5, 6},
               f"heart broken at {hb}, angry from {ha[:1]}, faces {sorted(hfaces)}")
        sun_angry_check(res, hv or [], ha)
        hd = dict(hv or [])
        a, b = SUN_CHASE_HIT - 5, SUN_CHASE_HIT + 60
        win = [hd[k] for k in range(a, b) if k in hd]
        res.ok("2-7 angry: hurt while it chases, it goes on (no hurt stop: only its invulnerable blink)",
               win and win[0][8] - win[-1][8] == 1 and all(v[0] == 3 and v[0xE0] == 2 for v in win)
               and any(v[0x3C] for v in win) and len({(v[0x0B], v[0x0D]) for v in win}) > 15,
               f"hits {win[0][8] if win else '?'} -> {win[-1][8] if win else '?'}, phases {sorted({v[0] for v in win})}, "
               f"angry states {sorted({v[0xE0] for v in win})}, places {len({(v[0x0B], v[0x0D]) for v in win})}")
        sun_eyes_check(res, hv or [], hl.values.get("oam", []) if hl else [])
        dyn = l.values.get("dyn", [(0, bytes(256))])[0][1]
        res.ok("2-7: no springs on its field ($1152 bit $20: SB5's arena ring, world1.DROP_OPS)",
               not any(b & 0x20 for b in dyn), f"{[hex(i) for i, b in enumerate(dyn) if b & 0x20][:6]}")
        from sb6.features import world2 as W, voice_sfx as VS, sunmask as SM
        jingle = [k for k, g, i in l.reqs if (g, i) == (0, 0x20)]
        down = next((k for k, v in sv if v[0] >= 1), None)
        res.ok(f"2-7 intro: it comes down {W.START6_MUSIC} frames after the start jingle's request (when it is over)",
               jingle and down and abs(down - jingle[0] - W.START6_MUSIC) <= 6, f"jingle {jingle[:1]}, down at {down}")
        # its letters / digits: BG3 font tiles $80-$F6 (archive $4D) in the map's rows 14-15
        txt = {k: sum(0x80 <= (v[2 * i] | v[2 * i + 1] << 8) & 0x3FF <= 0xF6 for i in range(64))
               for k, v in l.values.get("txt", [])}
        fd = next((k for k, v in l.values.get("sunf", []) if v[0] >= 1), None)
        up = min((k for k in txt if txt[k] >= 6), default=None)     # (its task starts once the stage is shown)
        early = [k for k in txt if fd and up is not None and up <= k < fd and txt[k] < 6]
        late = [k for k in txt if fd and k >= fd + 4 and txt[k]]
        res.ok("2-7 intro: STAGE 2-7 on the screen until it starts down (longer than SB5's 157 frames), erased as it does (pause.intro_tick)",
               fd and up is not None and fd - up > 100 and not early and not late, f"up at {up}, down at {fd}, erased early {early[:3]}, still up {late[:3]}")
        res.ok("2-7: no \"start\" voice (SFX $63)", not [k for k, c in l.cmds if c == VS.CMD], "")
        win = dict(l.values.get("win", []))
        cht = dict(l.values.get("cht", []))
        vofs = dict(l.values.get("vofs", []))
        bad, sp = [], dict(sv)
        for k, v in sv:
            if k not in win or k >= 400 or sp.get(k - 5, v)[0] != v[0]:
                continue
            if bool(win[k][0] & 0x80) != (v[0] == 1):
                bad.append((k, v[0], hex(win[k][0])))
            if v[0] == 1 and k in cht:
                t = -vofs[k][0] & 0xFF
                lines, n, i, tb = [], 0, 0, cht[k]
                while i < len(tb) and tb[i]:
                    lines += [tb[i + 1] == 0 and tb[i + 2] == 0xFF] * tb[i]
                    i += 3
                want = [21 <= y < 24 or (160 < t < 224 and y >= t) for y in range(224)]
                if lines[:224] != want:
                    bad.append((k, "table", t))
        res.ok("2-7 intro: window 1 (HDMA 7) hides BG2 on the HUD's lines 21-23 and where its face would wrap, "
               "only while it comes down", not bad, f"{bad[:4]}")
        mag = l.values.get("mag", [])
        pics = [v[2] for k, v in mag if v[3] == 1]
        seq = [p for i, p in enumerate(pics) if i == 0 or p != pics[i - 1]]
        want = [0xFF] + [p for i, p in enumerate([0xFF if f is None else f for f in SM.MAGNET_STEPS])
                         if i == 0 or p != [0xFF if f is None else f for f in SM.MAGNET_STEPS][i - 1]]
        res.ok("2-7 end: the Magnet Bomber's death where the Sun Mask was (Unity's 25 steps, its blink out)",
               seq == want, f"{seq}")
        sm7 = [k for k, v in mag if v[3] == 1 and v[2] != 0xFF]
        vic = [k for k, g, i in l.reqs if (g, i) == (0, 0x0F)]
        res.ok("2-7 end: the boss victory 3 s after it appears (Unity: its death 2 s, then 1 s)",
               sm7 and vic and abs(vic[0] - sm7[0] - 180) <= 4, f"shown from {sm7[:1]}, victory music {vic[:1]}")
        try:
            d = open(os.path.join(engine.ROOT, "build", "qa", f"{tag}.log_b27_fight_mag.dump"), "rb").read()[4:]
            cb = l.values.get("sun", [])
            ctb = next(v[0x1C] | v[0x1D] << 8 for k, v in cb if k >= 2600)
            sl = next(v[0x1E] for k, v in cb if k >= 2600)
            data = SM.magnet()["data"]
            vr = d[2 * (0x6000 + 16 * ctb):2 * (0x6000 + 16 * ctb) + 2048]
            cg = d[0x10000 + 256 + 32 * sl + 2:0x10000 + 256 + 32 * sl + 32]
            res.ok("2-7 end: its 64 tiles in the Sun Mask's OBJ page and its colors in its palette",
                   vr == data[:2048] and cg == data[2048:2078], f"tiles {vr == data[:2048]}, colors {cg == data[2048:2078]}")
        except (OSError, StopIteration) as e:
            res.ok("2-7 end: its tiles / colors dump", False, str(e))
        tm = dict(l.values.get("tm", []))
        cvis = {k: v for k, v in sv}
        bad, seen = [], 0
        ctb = next((v[0x1C] | v[0x1D] << 8 for k, v in sv if v[0] >= 5), 0)
        for k, o in l.values.get("oam", []):
            p = cvis.get(k - k % 5)
            if not p or p[0] not in (5, 6) or k + 1 not in tm:
                continue
            seen += 1             # (sun_nmi sets $030F in the NMI that sends this OAM: read a frame later)
            if bool(sun_eye_ys(o, ctb)) != bool(tm[k + 1][0] & 2):
                bad.append((k, p[0], len(sun_eye_ys(o, ctb)), tm[k + 1][0]))
        res.ok("2-7 death: its eyes shown exactly when its face is (BG2 on the main screen, $030F bit 1, set with the OAM)",
               seen > 100 and not bad, f"{seen} frames, wrong {bad[:4]}")
        sf = l.values.get("sunf", [])
        first = next((k for k, v in sf if v[0] == 4), None)
        hurt = [k for k, v in sf if first and k >= first and v[0] == 4]
        hurt = len([k for i, k in enumerate(hurt) if k - first == i])
        inv = [(k, v) for k, v in sf if first and k > first and v[0x3C]]
        inv = [(k, v) for i, (k, v) in enumerate(inv) if k - first - 1 == i]
        blink = [v[0x1A] for k, v in inv]
        faces = {v[7] for k, v in sf if first and first + 2 <= k < first + SUN_HURT - 2}
        res.ok(f"2-7 hit: still {SUN_HURT} frames with its hurt face, invulnerable {SUN_INV}, blinking",
               SUN_HURT <= hurt <= SUN_HURT + 2 and SUN_INV - 2 <= len(inv) + 1 <= SUN_INV + 3 and 0 in blink and 1 in blink
               and faces == {1}, f"hurt {hurt}, invulnerable {len(inv) + 1}, faces {sorted(faces)}")
        hs = [v[8] for k, v in sv]
        res.ok(f"2-7: {SUN_HP} hits to beat it", hs and max(hs) == SUN_HP and 0 in hs, f"hits {sorted(set(hs), reverse=True)}")
        bad = [(k, v[0x18], v[8]) for k, v in sv if fight and k > fight and v[8] and (v[0x18] == 1) != (v[8] < SUN_HP // 2)]
        res.ok("2-7: red colors exactly below half its hits", not bad, f"wrong at {bad[:4]}")
        dead = next((k for k, p in phase if p >= 5), None)
        res.ok("2-7: death explosions (sound $2C)", dead and len([k for k, c in l.cmds if c == 0x2C and k > dead]) >= 10, "")
        res.ok("2-7: victory: all seats $20", all(VICTORY in l.anim_ids(s) for s in range(4)),
               " ".join(f"P{s + 1} {_ids(l.anim_ids(s, dead or 0))}" for s in range(4)))
        res.ok("2-7: boss victory music (request 0/$0F)", any((g, i) == (0, 0x0F) for _, g, i in l.reqs), "")
        res.ok("2-7: next mode 3, the world map on the World 3 Hall (features/world3.py w3_enter)",
               any(m == 0x03 for _, m in l.modes), f"modes {l.modes}")
        res.ok("2-7: no seat died", not l.deaths or all(k > (dead or 0) for k, _ in l.deaths), f"{l.deaths}")
        res.ok("2-7: >= 50 fps", all(r >= 50 for k, r in l.fps if 120 < k < (dead or 3000)),
               f"worst {min([r for k, r in l.fps if 120 < k < (dead or 3000)] or [0])}")
        return res
    return ev


# Held: 1-6 while a rival walks in or the stands blink before the Golden ($7F:FBD4 = 1 / 3), 1-7 while the clown
# appears ($7F:E019 = $A5, its phase $7F:E000 < 3). Every seat faces up ($1632 = 4) in the stand pose of its state:
# on foot $49, on a Louie ($1782 bit 7) its riding animation up (base $05/$09/$0D/$11 + 3), never SB5's idle ($15,
# on a Louie $3F-$40), and its Louie faces up too (the Louie's routine starts with the fade in, stage frame ~100).
# Fixtures with Louies: as one kept from the stage before (Fixture.mounts), stage frame 30 (before the fade in).
LOUIE_KINDS = (0, 2, 4, 5)                # three riding animation groups
RIDE_UP = (0x08, 0x0C, 0x10, 0x14)
HOLD_SKIP = range(0x16, 0x1B)             # death, jumping onto / thrown off a Louie: left alone
MOUNT0 = 19                               # mount actors = seat + $0128 (19 with 4 players)
LOUIE_FROM = 113                          # stage frame from which a Louie's facing is checked (the load is 7-9 frames longer since
                                          # the stages' data is stored packed, features/unpack.py)
HOLD_GRACE = 6


def mount_fx(stage):
    return Fixture(f"s{stage:02X}_4p_louies", stage=stage, ready=30, mounts=LOUIE_KINDS)


def black_fx(stage):
    """Black Louies (kind 6) under char8 (Big Bomber, streamed) and Bomberman, with Red Louies."""
    return Fixture(f"s{stage:02X}_4p_black", stage=stage, ready=30, picks=((8, 0), (0, 1), (8, 2), (0, 3)),
                   mounts=(6, 0, 6, 0))


def hold_steps(stage, n):
    st = [[k, "read", "face", 0x1632, MOUNT0 + 4] for k in range(n)]
    st += [[k, "read", "mbase", 0x1692 + MOUNT0, 4] for k in range(0, n, 8)]
    st += [[k, "read", "ride", 0x1782, 4] for k in range(n)] + [[k, "lit", "lit"] for k in range(n)]
    if stage == 0x67:
        st += [[k, "read", "iph", 0x1FBD4, 1] for k in range(n)]
    else:
        st += [[k, "read", "chold", 0x1E000, 0x1A] for k in range(n)]
    return st


def hold_eval(res, l, stage, fx, label):
    """The checks above on every held frame the screen shows (HOLD_GRACE frames where a hold starts: 4 seats'
    new poses are 4 strips, one per NMI)."""
    if stage == 0x67:
        held = {k for k, v in l.values.get("iph", []) if v[0] in (1, 3)}
    else:
        held = {k for k, v in l.values.get("chold", []) if v[0x19] == 0xA5 and v[0] < 3}
    lit = {k for k, v in l.values.get("lit", []) if v[0]}
    held = {k for k in held if all(k - i in held for i in range(1, HOLD_GRACE + 1)) and k in lit}
    face = dict(l.values.get("face", []))
    ride = dict(l.values.get("ride", []))

    def anim_at(actor):
        ev, cur, j, out = l.anims.get(actor, []), None, 0, {}
        for k in sorted(face):
            while j < len(ev) and ev[j][0] <= k:
                cur = ev[j][1]
                j += 1
            out[k] = cur
        return out
    res.ok(f"{label}: held frames seen", len(held) > 20, f"{len(held)} frames")
    for s in range(4):
        an = anim_at(s)
        bad, louie_bad, rode = [], [], 0
        for k in sorted(held):
            if k not in face or not an.get(k) or an[k] in HOLD_SKIP:      # (0: not drawn yet)
                continue
            on = ride.get(k, b"\0" * 4)[s] & 0x80
            rode += bool(on)
            ok_anim = an[k] in RIDE_UP if on else an[k] == STAND + U
            if face[k][s] != 4 or not ok_anim:
                bad.append(f"{k}:{an[k]:02X}/{face[k][s]}")
            if on and k + fx.ready >= LOUIE_FROM and face[k][MOUNT0 + s] != 4:
                louie_bad.append(f"{k}:{face[k][MOUNT0 + s]}")
        what = "on a Louie" if fx.mounts else "on foot"
        res.ok(f"{label}: P{s + 1} ({what}) faces up while held, no idle", not bad and (rode > 0) == bool(fx.mounts),
               f"{len(bad)} frames wrong (frame:anim/facing) {' '.join(bad[:8])}; {rode} frames riding")
        if fx.mounts:
            res.ok(f"{label}: P{s + 1}'s Louie faces up while held", not louie_bad,
                   f"{len(louie_bad)} frames wrong (frame:facing) {' '.join(louie_bad[:8])}")
            # and stands ($1A + base + facing - 1 = $1D + base: SB5's stop, world1.asm mount_stand), no walk in place
            ma = anim_at(MOUNT0 + s)
            mbase = l.values.get("mbase", [])
            base = mbase[-1][1][s] if mbase else None
            wrong = {k for k in held if ride.get(k, b"\0" * 4)[s] & 0x80 and k + fx.ready >= LOUIE_FROM + HOLD_GRACE
                     and ma.get(k) is not None and base is not None and ma[k] != base + 0x1D}
            walk = [f"{k}:{ma[k]:02X}" for k in sorted(wrong) if k + 2 in wrong]    # (the request lands a frame later)
            res.ok(f"{label}: P{s + 1}'s Louie stands while held (not walking in place)", base is not None and not walk,
                   f"base {base}; {len(walk)} frames wrong (frame:anim) {' '.join(walk[:8])}")


def hold16_scenarios():
    sc = b16_scenarios()[0]
    return [Scenario("hold16", 2200, steps=[s for s in sc.steps if s[0] < 2200 and s[1] != "read"] + hold_steps(0x67, 2200),
                     watch=tuple(MOUNT0 + s for s in range(4)))]


def hold17_scenarios():
    return [Scenario("hold17", 620, steps=hold_steps(0x68, 620) +
                     [[k, "pad", s, ("left", "right", "up", "down")[s], 20] for k in range(5, 400, 40) for s in range(4)],
                     watch=tuple(MOUNT0 + s for s in range(4)))]


def hold27_scenarios():
    """2-7's intro (the Sun Mask comes down, its eyes turn): held as 1-7's (`$7F:E019` = $A5, phases 0-2)."""
    return [Scenario("hold27", 620, steps=hold_steps(0x6A, 620) +
                     [[k, "pad", s, ("left", "right", "up", "down")[s], 20] for k in range(5, 400, 40) for s in range(4)],
                     watch=tuple(MOUNT0 + s for s in range(4)))]


def hold_eval_for(stage, fx):
    def ev(logs, boot, tag):
        res = Result()
        name = {0x67: "hold16", 0x68: "hold17", 0x6A: "hold27"}[stage]
        hold_eval(res, logs[name], stage, fx, f"{STAGES[stage]} held{' (Louies)' if fx.mounts else ''}")
        return res
    return ev


# ---------------------------------------------------------------- 1-3: chameleons
# Every chameleon (asm/chameleon.asm, state $7F:F800: set up +$000 = 1, phase +$018: 0 frog, 1 copy, 2 changing) has
# sprites on its spot ($182A/$1872 + (0-24, 0-32) in OAM) every frame while alive, as a frog, a copy of a player or
# changing (SB5's stand routine blanked the id $049F every few frames: copies walked unseen until they turned).
CHAM_FX = (Fixture("s18_4p_chamA", stage=0x18, ready=120, picks=((9, 0), (7, 1), (1, 2), (10, 3))),
           Fixture("s18_4p_chamB", stage=0x18, ready=120, picks=((3, 1), (4, 2), (6, 1), (8, 4))))


def cham_scenarios():
    import random
    rnd = random.Random(5)
    n = 2400
    st = []
    side = ((1, "right"), (-1, "left"), (1, "right"), (-1, "left"))
    for s in range(4):          # every seat on a Louie (as in the report: P2 on the pink one from 1-2)
        st += [[2 + 40 * s, "louie_type", LOUIE_KINDS[s]], [2 + 40 * s, "item", s, 0x15, side[s][0]],
               [3 + 40 * s, "pad", s, side[s][1], 20]]
    st += [[k, "pad", s, rnd.choice(DIRS), 22] for k in range(200, n, 24) for s in range(4)]
    st += [[k, "read", "cst", 0x1F800, 24] for k in range(n)] + [[k, "read", "cph", 0x1F818, 24] for k in range(n)]
    st += [[k, "read", "x", 0x182A, 24] for k in range(n)] + [[k, "read", "y", 0x1872, 24] for k in range(n)]
    st += [[k, "readoam", "oam"] for k in range(n)]
    return [Scenario("cham", n, steps=st)]


def cham_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        l = logs["cham"]
        V = {n: dict(l.values.get(n, [])) for n in ("cst", "cph", "x", "y", "oam")}

        def seen(o, ax, ay):
            for s in range(128):
                x = o[4 * s] | ((o[512 + s // 4] >> (2 * (s % 4))) & 1) << 8
                y = o[4 * s + 1]
                if y < 0xE0 and 0 <= x - ax <= 24 and 0 <= y - ay <= 32:
                    return True
            return False
        bad, frames, copies = {}, 0, 0
        for k in sorted(V["cph"]):
            if k not in V["oam"]:
                continue
            for a in range(5, 24):
                if V["cst"][k][a] != 1 or V["cph"][k][a] > 2:
                    continue
                frames += 1
                copies += V["cph"][k][a] == 1
                if not seen(V["oam"][k], V["x"][k][a], V["y"][k][a]):
                    bad.setdefault(a, []).append(f"{k}:{V['cph'][k][a]}")
        res.ok("1-3: chameleons walk and change into players", frames > 1000 and copies > 300,
               f"{frames} chameleon frames, {copies} as a copy")
        res.ok("1-3: every chameleon drawn every frame (frog, copy, changing)", not bad,
               "; ".join(f"actor {a}: {len(v)} frames unseen (frame:phase) {' '.join(v[:6])}" for a, v in bad.items()))
        res.ok("1-3: >= 50 fps with 4 players on Louies and the chameleons",
               all(r >= 50 for k, r in l.fps if k > 120), f"worst {min([r for k, r in l.fps if k > 120] or [0])}")
        return res
    return ev


# ---------------------------------------------------------------- every stage, P3/P4 out at the start
# A seat of the roster out of the stage (it died without a life) joins with Start while a life is left
# (asm/coop_e4.asm e4_frame -> revive: the nearest safe floor to its spawn cell $4E8D/$4EA5). Its spawn
# cell must be its corner and as safe as a seat's that started there (e4_spawn_all sets it, e4_reserve keeps
# it clear and shut in); Start brings it in there.
def out_fx(stage):
    return Fixture(f"s{stage:02X}_4p_out34", stage=stage, ready=120, absent=(2, 3))


def one_fx(stage):
    """A one-player Normal Game: P2-P4 out of the stage (not chosen on the title), they may join with Start."""
    return Fixture(f"s{stage:02X}_1p", stage=stage, players=1, ready=120)


def spawn_out_scenarios(stage, out=(2, 3)):
    t = 960 if stage == 0x6C else 600 if stage in (0x68, 0x6A, 0x26, 0x31) else 270     # (1-7 / 2-7 / 2-6: the boss's intro holds every pad, Start too)
    st = [[k, "spawn"] for k in range(0, 260, 5)]
    st += [[t - 5, "poke", 0x1D23, 3], [t - 5, "poke", DIFF, 2]] + [[t + 30 * i, "pad", s, "start", 3] for i, s in enumerate(out)]
    end = t + 30 * len(out) + 40
    if stage == SUN_STAGE:           # 2-7: the Sun Mask at the top middle, no wink / kiss: its bounce reaches a seat that stands
        st += [[k, "poke", 0x1E000 + i, v] for k in range(300, end, 4) for i, v in ((0x0B, 0x78), (0x0D, 0x48), (0xB9, 0x7F))]
    if stage in (GATE6_STAGE, 0x31):    # 2-6, 3-7: their rival (actor 4) held in the middle: it hunts a seat that stands
        st += [[k, "place", 4, 7, 7] for k in range(1, end, 4)] + [[k, "poke", 0x1662 + 4, 9] for k in range(1, end, 4)]
    st += [[k, "read", n, a, c] for k in range(8, end, 8)
           for n, a, c in (("ex", 0x182A, 24), ("ey", 0x1872, 24), ("et", 0x16C2, 24), ("map", 0x1052, 208))]
    st += [[end, "spawn"], [end, "read", "pals", 0x16DA, 4], [end, "read", "chars", 0x16C2, 4],
           [end, "read", "picks", 0x1FF02, 4], [end, "read", "cols", 0x1FF08, 4]]
    return [Scenario("sp_out", end + 10, steps=st, invincible=False)]


def spawn_out_eval(stage, out=(2, 3)):
    def ev(logs, boot):
        import os, sys
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import coop4_check
        res = Result()
        l = logs["sp_out"]
        snap = [(int(m.split()[1]), m.split(" ", 3)[3].replace("|", "\n")) for m in l.msgs if " spawn " in m]
        who = "/".join(f"P{s + 1}" for s in out) + " out"
        name = f"{STAGES[stage]} ({who})"
        if not snap:
            res.ok(f"{name}: start state read", False, "no spawn line")
            return res

        def field(text, key):
            return [int(x, 16) for x in text.split(key + " ")[1].split("\n")[0].split()]
        start = [(k, t) for k, t in snap if k < 260]
        has_en = [k for k, t in start if t.split("enemies")[1].split("\n")[0].strip()]
        k0 = has_en[0] + 60 if has_en else start[-1][0]
        text = min(start, key=lambda s: abs(s[0] - k0))[1]
        seats, pts = field(text, "seats"), field(text, "points")
        res.ok(f"{name}: the chosen seats in the stage, the others out",
               all((seats[s] == 0xFF) == (s in out) for s in range(4)), " ".join(f"{c:02X}" for c in seats))
        if stage not in BOSS_ARENAS:
            where = _corners(stage, pts)
            res.ok(f"{name}: the out seats' spawn cells in their corners",
                   all(where[s] == tuple(map(bool, CORNERS[s])) for s in out),
                   " ".join(f"P{s + 1}({c & 15},{c >> 4})" for s, c in enumerate(pts)))
        # every seat judged at its spawn cell, as if it stood there
        lines = text.split("\n")
        as_in = "\n".join("seats " + " ".join(f"{c if s not in out else pts[s]:02X}" for s, c in enumerate(seats))
                          if x.startswith("seats ") else x for x in lines)
        bad = coop4_check.spawn_safety(as_in, stage not in BOSS_ARENAS, stage in coop4_check.FIXED, stage in coop4_check.LAVA, stage in coop4_check.PASS40)
        res.ok(f"{name}: every spawn cell is safe (bomb + hide with any soft blocks, enemies >= 6 cells,"
               " shut in)", not bad, "; ".join(bad))
        after = field(snap[-1][1], "seats") if snap[-1][0] >= 260 else [0xFF] * 4
        dist = [abs((after[s] & 15) - (pts[s] & 15)) + abs((after[s] >> 4) - (pts[s] >> 4)) if after[s] != 0xFF else 99
                for s in out]
        res.ok(f"{name}: Start brings them in at their spawn cells", all(d <= 1 for d in dist),
               " ".join(f"P{s + 1}({after[s] & 15},{after[s] >> 4})" if after[s] != 0xFF else f"P{s + 1} out"
                        for s in out))
        # the enemies that walk round the soft blocks (springs, horned robots, clown faces, knights, UFOs, the bomb robot,
        # the Gurorin) never stand on one
        v = {n: dict(l.values.get(n, [])) for n in ("ex", "ey", "et", "map")}
        on = []
        for k, t in v["et"].items():
            for a in range(5, 24):
                x, y = v["ex"][k][a], v["ey"][k][a]
                if t[a] in (0x02, 0x04, 0x06, 0x08, 0x35, 0x36, 0x38) and not x & 15 and not y & 15 and y < 208 \
                        and v["map"][k][y | x >> 4] & 0x30 == 0x30:
                    on.append((k, a, hex(t[a]), hex(y | x >> 4)))
        res.ok(f"{name}: no enemy walks over a soft block but those that may", not on, str(on[:4]))
        died = [(k, s) for k, s in l.deaths if k > 0]
        res.ok(f"{name}: nobody dies standing still", not died, f"deaths {died}")
        if len(out) == 3:
            # not chosen: Bomberman (character 0, picker choice 1) in SB5's colors P2 black, P3 red, P4 blue
            # (palette ids $80:BB4E + seat), and the HUD's heads read the same choices
            pals, chars, picks, cols = (l.value(x) for x in ("pals", "chars", "picks", "cols"))
            res.ok(f"{name}: the joiners are Bomberman, P2 black / P3 red / P4 blue (in game and the HUD's choices)",
                   bool(pals) and all(chars[s] == 0 and pals[s] == pals[0] + s and picks[s] == 1 and cols[s] == s
                                      for s in out),
                   f"chars {chars.hex() if chars else None} pals {pals.hex() if pals else None} "
                   f"picks {picks.hex() if picks else None} cols {cols.hex() if cols else None}")
        return res
    return ev


# ---------------------------------------------------------------- SB6's items, item border, explosions, bombs, egg
# features/items.py, explosions.py, bombs.py, eggs.py. Seat 0's arena shows the 20 items (show_item: $C5:4557),
# seats 1 (pierce) and 2 drop a bomb, seat 3's arena shows an egg; OAM every frame (the bombs, the egg's loop),
# dumps (tools/qa/dump.py) while the flames are up.
FX_DUMPS = tuple(range(150, 200, 5))
FX_RING = range(40, 116)             # frames whose CGRAM entry 18 (the items' border) is read
FX_OAM = range(10, 196)              # frames whose OAM is read
BG_SC_SHADOW = 0x0368                # BG1SC / BG2SC as the stage writes them (WRAM $0368 / $0369)
OBJ_BASE = 0x6000                    # OBJ name base (word) in a stage
HUD_CG = 32                          # BG3's colors in a stage: CGRAM 0-31 (8 palettes of 4: the HUD, the pause menu)
# but CGRAM 18 (BG palette 1 entry 2 = the items' blinking border, features/items.py) and, in the pause, color 0
# (the pause's NMI makes it black for the panel and puts it back: a dump may see either)
# (the pause's NMI makes it black for the panel and puts it back: a dump may see either); entries 4, 8 ... 28 are
# BG3's see-through color 0 of palettes 1-7 (never drawn by BG3; 4 differs between runs)
HUD_SKIP = (16 + 2,) + tuple(range(4, 32, 4))


def hud_colors(cg, skip=HUD_SKIP):
    return [int(v) for i, v in enumerate(cg[:HUD_CG]) if i not in skip]


def egg_pieces(o):
    """(body, left shadow, right shadow) OAM entries of the egg (features/eggs.py mappings: a 16 x 16 piece then
    two 8 x 8 ones side by side, one Louie half palette), or None."""
    e = _oam(o)
    for i in range(len(e) - 2):
        b, l, r = e[i:i + 3]
        if b[4] and not l[4] and not r[4] and b[3] == l[3] == r[3] >= 3 and r[2] == l[2] + 1 and r[0] == l[0] + 8                 and r[1] == l[1] and 0 < l[1] - b[1] <= 16:
            return b, l, r
    return None


def _flame_words(d, layers=(0, 1)):
    """{(layer, map index): word} of the flame tiles ($010-$07F) on BG1 / BG2."""
    import numpy as np
    w = np.frombuffer(d.vram.tobytes(), "<u2")
    out = {}
    for layer in layers:
        sc = d.wram[BG_SC_SHADOW + layer]
        a0, n = (sc >> 2) << 10, (1, 2, 2, 4)[sc & 3]
        m = w[[(a0 + i) & 0x7FFF for i in range(1024 * n)]]
        for i in np.nonzero(((m & 0x3FF) >= 0x10) & ((m & 0x3FF) < 0x80))[0]:
            out[layer, int(i)] = int(m[i])
    return out


def _oam(o):
    """[(x, y, tile, palette, big)] of the visible OAM entries, in OAM order."""
    out = []
    for i in range(128):
        x, y, t, a = o[4 * i:4 * i + 4]
        hi = o[512 + i // 4] >> (2 * (i % 4))
        if y >= 0xE0:
            continue
        out.append((x | (hi & 1) << 8, y, t | (a & 1) << 8, (a >> 1) & 7, hi >> 1 & 1))
    return out


def egg_frames(seq):
    """SB6 egg frame shown in each OAM read ([(k, oam bytes)]): its body (16 x 16) followed by its two shadow pieces
    (8 x 8, same palette) tell the frame by tile and line distances (features/eggs.py mappings)."""
    import struct
    from sb6.features import eggs
    base = bytes(open(os.path.join(_root(), "Super Bomberman 5 (USA).sfc"), "rb").read())
    sig = {}
    for f, m in enumerate(eggs.mappings(base)):
        (bx, by, bt, _), (sx, sy, st, _) = struct.unpack_from("<hhHB", m, 1), struct.unpack_from("<hhHB", m, 8)
        sig.setdefault((bt - st, by - sy), 1 if f == 3 else f)      # frame 3 = frame 1's pieces
    out = []
    for k, o in seq:
        p = egg_pieces(o)
        out.append((k, sig.get((p[0][2] - p[1][2], p[0][1] - p[1][1])) if p else None))
    return out


def _root():
    from .engine import ROOT
    return ROOT


def fx_scenarios():
    st = arenas()
    cx, cy = QUAD[0]
    cells = [cell(x, y) for y in range(cy - 2, cy + 3) for x in range(cx - 2, cx + 3)
             if abs(x - cx) + abs(y - cy) > 1]
    for i in range(1, 0x15):
        st.append([4, "show_item", cells[i - 1], i])
    ex, ey = QUAD[3]
    st += [[4, "show_item", cell(ex + 1, ey + 1), 0x15]]
    st += [[3, "poke", 0x4ED5 + 1, B_PIERCE], [3, "poke", 0x4ED5 + 2, 0], [10, "pad", 1, "a", 3], [10, "pad", 2, "a", 3]]
    st += [[k, "readcg", "ring", 18, 1] for k in FX_RING]
    st += [[k, "readcg", "hud", 0, HUD_CG] for k in (8, FX_DUMPS[-1])]
    st += [[k, "readoam", "oam"] for k in FX_OAM]
    st += [[k, "dump", f"d{k}"] for k in FX_DUMPS]
    return [Scenario("fx", FX_DUMPS[-1] + 2, steps=st)]


def fx_eval(fx):
    import numpy as np
    from sb6.features import bombs, eggs, explosions, items
    from sb6.features.louies import _low_half
    from sb6.snesgfx import encode_4bpp
    from .dump import Dump
    from .engine import OUT, ROOT
    tiles, words, ring, _, _ = items.build()
    flames = explosions.tiles()
    fire = explosions.fire_words()
    base = open(os.path.join(ROOT, "Super Bomberman 5 (USA).sfc"), "rb").read()
    egg = eggs.tiles(base)
    egg_cols = [(r >> 3) | (g >> 3) << 5 | (b >> 3) << 10 for r, g, b in eggs._palette(base)]
    bomb_pics, bomb_small, _ = bombs.pictures(base)
    bomb_pal = bombs.palette(base)

    def words_of(d, sc):
        """{(screen, i): word} of a BG map (BGnSC value; 32 x 32 screens)."""
        size, a0 = sc & 3, (sc >> 2) << 10
        n = (1, 2, 2, 4)[size]
        w = np.frombuffer(d.vram.tobytes(), "<u2")
        return {(s, i): int(w[(a0 + 1024 * s + i) & 0x7FFF]) for s in range(n) for i in range(1024)}

    def ev(logs, boot, tag):
        res = Result()
        l = logs["fx"]
        dumps = {k: Dump(os.path.join(OUT, f"{tag}.log_fx_d{k}.dump")) for k in FX_DUMPS}
        d0 = dumps[FX_DUMPS[0]]
        # ---- items: tiles $080-$0CF and palette 1
        a = (d0.chr_base(1) + 16 * items.TILES) * 2
        res.ok("items: tiles $080-$0CF = SB6's icons (VRAM)", d0.vram[a:a + len(tiles)].tobytes() == tiles,
               f"BG2 tiles at word {d0.chr_base(1):04X}")
        got = [int(v) for v in d0.cg[16:32]]
        res.ok("items: palette 1 = SB6's item colors (but the border)",
               all(got[e] == words[e] for e in items.ICON_ENTRIES), " ".join(f"{v:04X}" for v in got))
        m2 = words_of(d0, d0.wram[BG_SC_SHADOW + 1])
        shown = {i for i in range(1, 0x15)
                 if sum(1 for w in m2.values() if (w & 0x1C00) == 0x0400 and (w & 0x3FF) - 0x7C - 4 * i in range(4)) >= 4}
        res.ok("items: the 20 items drawn on the field in palette 1", len(shown) == 20,
               f"missing {sorted(set(range(1, 0x15)) - shown)}")
        idx = items.build()[4]
        no_ring = [i for i in items.NO_BORDER if (idx[i] == items.BORDER_ENTRY).any()]
        res.ok("items: Full Fire has no blinking border (no pixel in the border's entry)", not no_ring,
               f"items {no_ring}")
        sb = tiles[128 * (0x10 - 1):128 * 0x10]
        res.ok("items: the search bomb item ($10) shows SB6's search bomb icon",
               items.ICONS[0x10] == "SearchBombIcon" and d0.vram[a + 128 * 15:a + 128 * 16].tobytes() == sb)
        # ---- the border's blink: SB6's colors in its order
        seq = [int.from_bytes(v, "little") for k, v in sorted(l.values.get("ring", []))]
        want = items.blink_sequence()
        ok = len(seq) >= 2 * len(want) and any(
            all(seq[j] == want[(j + o) % len(want)] for j in range(len(seq))) for o in range(len(want)))
        res.ok("items: border blinks SB6's red / orange / yellow in its order (items.BLINK)", ok,
               " ".join(f"{v:04X}" for v in seq[:18]))
        # ---- flames: SB6's, in palette 2 for both bombs (the pierce one too: no palette 0 swap)
        normal = pal0 = 0
        okt = okc = True
        for k, d in dumps.items():
            a = (d.chr_base(0) + 16 * 0x10) * 2
            okt &= d.vram[a:a + len(flames)].tobytes() == flames
            okc &= [int(v) for v in d.cg[32 + explosions.FIRE.start:32 + explosions.FIRE.stop]] == fire
            fl = _flame_words(d, (0,))
            normal = max(normal, sum(1 for w in fl.values() if (w & 0x1C00) == 0x0800))
            pal0 = max(pal0, sum(1 for w in fl.values() if (w & 0x1C00) == 0))
        res.ok("explosions: tiles $010-$07F = SB6's flames (Itens.png, VRAM, every dump)", okt)
        res.ok(f"explosions: palette 2 entries {explosions.FIRE.start}-{explosions.FIRE.stop - 1} = SB6's fire", okc)
        res.ok("explosions: the normal and the pierce bomb's flames in palette 2", normal >= 16 and pal0 == 0,
               f"{normal} palette 2 BG1 flame tiles, {pal0} in palette 0")
        hud = [hud_colors(np.frombuffer(v, "<u2")) for k, v in sorted(l.values.get("hud", []))]
        res.ok("HUD: BG3's colors (CGRAM 0-31 but the items' border) untouched by the explosions",
               len(hud) == 2 and hud[0] == hud[1], " / ".join(" ".join(f"{c:04X}" for c in h) for h in hud))
        # ---- bombs: SB6's pictures in VRAM, SB6's blues in OBJ palette 0, on screen
        vr = d0.vram.tobytes()
        bad = [f"${t:03X}" for t, p in bomb_pics.items()
               if any(vr[(OBJ_BASE + 16 * (t + 16 * dy + dx)) * 2:(OBJ_BASE + 16 * (t + 16 * dy + dx)) * 2 + 32]
                      != encode_4bpp(p[8 * dy:8 * dy + 8, 8 * dx:8 * dx + 8]) for dy in (0, 1) for dx in (0, 1))]
        bad += [f"${t:03X}" for t, p in bomb_small.items()
                if vr[(OBJ_BASE + 16 * t) * 2:(OBJ_BASE + 16 * t) * 2 + 32] != encode_4bpp(p)]
        res.ok("bombs: SB6's bomb pictures in VRAM (normal, pierce, remote, search)", not bad, f"wrong {bad}")
        got = [int(v) for v in d0.cg[128:144]]
        res.ok("bombs: OBJ palette 0 = palette $58 with SB6's blues", got == bomb_pal,
               " ".join(f"{v:04X}" for v in got))
        seen = set()
        for k, o in l.values.get("oam", []):
            for x, y, t, pal, big in _oam(o):
                if pal == 0 and big:
                    seen.add(t)
        res.ok("bombs: a normal bomb (large / medium / small) on screen", {0x10C, 0x10E, 0x120} <= seen,
               " ".join(f"{t:03X}" for t in sorted(seen)))
        res.ok("bombs: a pierce bomb (large / medium / small) on screen", {0x128, 0x12A, 0x12C} <= seen)
        # ---- egg
        d = dumps[FX_DUMPS[0]]
        eg = egg_pieces(d.oam)
        res.ok("egg: on screen (a Louie half palette)", eg)
        if eg:
            slot = eg[0][3]
            half = [int(v) for v in d.cg[128 + 16 * slot:128 + 16 * slot + 16]]
            # entries 8-15 (the stock tiles) or 1-7 + 8 (the copy with pixels 9-15 -> 1-7: asm/louies.asm)
            res.ok("egg: SB6's colors (palette id $51 in a Louie half)",
                   half[8:16] == egg_cols or half[1:8] == egg_cols[1:8],
                   f"slot {slot}: " + " ".join(f"{v:04X}" for v in half))
            body = egg[min(egg)]
            res.ok("egg: SB6's pictures in VRAM", body in vr or _low_half(body) in vr)
        fr = [f for k, f in egg_frames(sorted(l.values.get("oam", [])))]
        runs = []
        for f in fr:
            if not runs or runs[-1][0] != f:
                runs.append([f, 0])
            runs[-1][1] += 1
        tl = [{3: 1}.get(f, f) for f in eggs.timeline()]
        want = []
        for f in tl:
            if not want or want[-1][0] != f:
                want.append([f, 0])
            want[-1][1] += 1
        inner = runs[1:-1]           # the first / last runs are cut by the reads
        order = [f for f, _ in inner]
        names = [f for f, _ in want]
        ok = None not in order and len(order) >= len(names) and any(
            order == [names[(o + j) % len(names)] for j in range(len(order))] for o in range(len(names)))
        res.ok("egg: SB6's idle loop (frames 0 1 2 1 0 1 2 1 7 4 5 6 7 1)", ok,
               " ".join(f"{f}x{n}" for f, n in runs))
        if ok:
            o0 = next(o for o in range(len(names)) if order == [names[(o + j) % len(names)] for j in range(len(order))])
            durs = [(n, want[(o0 + j) % len(want)][1]) for j, (_, n) in enumerate(inner)]
            res.ok("egg: SB6's timing (8 frames a step, 38 on the last)", all(abs(a - b) <= 2 for a, b in durs),
                   " ".join(f"{a}/{b}" for a, b in durs))
        return res
    return ev


# The pierce bomb on every World 1 stage, with the HUD and the pause menu: P1 (invincible) drops pierce bombs from
# its start (A pressed until the stage's intro lets it: the flames are up around frames 235-265 in 1-1; the 1-6 /
# 1-7 intros hold the players longer); then Start opens the pause menu and Start again resumes. A second scenario,
# "plain", does the same without a bomb: its HUD and pause menu are the reference (same frames, same clock).
def pierce_dumps(stage):
    if stage == 0x6C:                                     # (3-8: the blocks' fall, the Pretty Bomber, then the Venus: free from ~1000 on)
        return tuple(range(1100, 1500, 8))
    return tuple(range(300, 900, 8)) if stage in BOSS_ARENAS else tuple(range(200, 330, 6))


PAUSE_STAGES = tuple(s for s in STAGES if s != 0x67)      # 1-6 has no pause ($1D1A = 8, docs/ROM_MAP.md)
BURN_STAGE = 0x0D                                        # cell (x, y) = BG1 map tiles (2x, 2y) (no scroll)
PAUSE_FROM = 430                                         # Start is read once $0AEE is set (1-3: frame ~363)
PAUSE_WAIT, RESUME_WAIT = 40, 50                         # frames from Start to the pause / resume dumps
PANEL = (range(9, 24), range(3, 29))                       # the pause menu's frame on BG3 (rows, columns)
BG3_TILES = 0x5000 * 2                                     # BG3 tiles $000-$1FF (2bpp) in a stage (byte address)


def _pause_steps(stage, last):
    if stage not in PAUSE_STAGES:
        return [], last
    p = max(last + 10, PAUSE_FROM)
    st = [[p, "pad", 0, "start", 3], [p + PAUSE_WAIT, "dump", "pause"],
          [p + PAUSE_WAIT + 10, "pad", 0, "start", 3], [p + PAUSE_WAIT + 10 + RESUME_WAIT, "dump", "resume"]]
    return st, p + PAUSE_WAIT + 10 + RESUME_WAIT


def _w3_probe_cell(stage):
    from sb6.features import world3
    # The row immediately behind the pedestal. Boss rooms have no chip.
    x, y = world3.SPECS[stage]["door"] if stage in world3.SPECS else (5, 7)
    y += 2 if stage == 0x2F else -2
    if stage in (0x31,0x6C):
        x, y = 3, 3
    return x,y


def chip_crossing(stage):
    from sb6.features import world3
    x,cy = world3.SPECS[stage]["door"]
    y = cy-2
    steps = [[375,"read","terrain",0x1052+cell(x-1,y),3]]
    # 3-5 has a solid snow bank above its pedestal. Exercise its real
    # walkway first, then isolate sprite priority in a test-only corridor.
    if stage == 0x2F:
        steps += [[305,"cell",cell(col,cy+2),0] for col in range(x-1,x+2)]      # (no random soft block on the way)
        steps += [[310,"place",0,x-1,cy+2],[313,"pad",0,"right",43]]
        steps += [[k,"read","path",0x16AA,1] for k in range(315,358,3)]
        steps += [[380,"cell",cell(col,y),0] for col in range(x-1,x+2)]
    for seat in range(4):
        k = 400+seat*65
        steps += [[k,"place",seat,x-1,y],[k+3,"pad",seat,"right",42],
                  [k+20,"shot",f"cross{seat}"],[k+20,"dump",f"cross{seat}"],
                  [k+49,"place",seat,1,5]]
        steps += [[j,"read",f"seat{seat}",0x16AA+seat,1] for j in range(k+2,k+45,2)]
    return [Scenario("cross",665,steps=steps,invincible=True)]


def chip_crossing_eval(stage):
    from .dump import Dump
    from .engine import OUT
    from sb6.features import world3
    def ev(logs,boot,tag):
        res = Result()
        l = logs["cross"]
        x,y = world3.SPECS[stage]["door"]
        y -= 2
        name = STAGES[stage]
        if stage == 0x2F:
            res.ok("3-5: walkway below snow bank", cell(x,y+4) in [v[0] for _,v in l.values["path"]])
        for seat in range(4):
            path = [v[0] for _,v in l.values[f"seat{seat}"]]
            d = Dump(os.path.join(OUT,f"{tag}.log_cross_cross{seat}.dump"))
            words = [d.map_word(0,2*x+i,2*y+j) for i in (0,1) for j in (0,1)]
            chip = [w for w in words if w & 1023 and d.tile(0,w & 1023).any()]
            res.ok(f"{name}: P{seat+1} crosses behind chip" + (" (isolated layer)" if stage==0x2F else ""),
                   all(cell(c,y) in path for c in range(x-1,x+2))
                   and bool(chip) and all(w & 0x2000 for w in chip),
                   f"{bytes(path).hex()} {[hex(w) for w in words]}")
        return res
    return ev


def water_probe():
    steps = [[385,"dsplog"],[390,"shot","spray"],[400,"place",0,2,3],
             [470,"place",0,7,8],[540,"place",0,1,5],[640,"place",0,1,8]]
    # Clear only random soft blocks on the exit paths.
    steps += [[395,"cell",c,0] for c in (0x33,0x34,0x35,0x77,0x67,0x57)]
    for k in range(395,720):
        steps += [[k,"read","pushed",0x1E140,1],[k,"read","pos",0x16AA,1],
                  [k,"read","air",0x1782,1],[k,"read","xy",0x55F,2],[k,"read","ystate",0x5BF,2]]
    out = [Scenario("water",725,steps=steps,invincible=True)]
    # Every seat: carried by the two currents, thrown by the geyser; a broken block's bubbles leave the screen.
    opens = (0x31,0x32,0x33,0x34,0x35,0x36,0x77,0x67,0x57,0x47,0x87,0x97,0x96,0x98,0x41,0x51,0x61,0x71,0x81,0x91)
    for s in range(4):
        st = [[300,"cell",c,0] for c in opens]
        st += [[310,"place",s,1,3],[312,"pad",s,"right",30],[400,"place",s,7,9],[402,"pad",s,"up",30],
               [500,"place",s,1,3],[502,"pad",s,"down",60]]
        for k in range(312,640):
            st += [[k,"read","psd",0x1E140+s,1],[k,"read","air",0x1782+s,1]]
        out.append(Scenario(f"push{s+1}",645,steps=st,invincible=True))
    st = []                             # (a soft block put, then gone: the scan sees each cell every 26 passes)
    for at,c in ((340,0x77),(520,0x91),(560,0x97)):
        st += [[at-40,"cell",c,0x30],[at,"cell",c,0]]
    st += [[k,"read","bub",0x08BF+4*126,8] for k in range(300,760)] + [[k,"read","life",0x1E1B0,3] for k in range(300,760)]
    out.append(Scenario("bubbles",765,steps=st,invincible=True))
    return out


def water_eval(logs,boot,tag):
    l = logs["water"]
    res = Result()
    for cmd,src in ((0x61,0x39),(0x62,0x3B)):
        hits = [k for k,c in l.gsfx if k>=400 and c==cmd]
        sources, keys = {}, []
        for k,_,reg,v in l.dsp:
            if reg%16==4:
                sources[reg//16] = v
            if reg==0x4C and any(v & (1<<ch) and sample==src for ch,sample in sources.items()):
                keys.append(k)
        res.ok(f"3-3: Unity sound ${cmd:02X}", any(0<=key-hit<=8 for key in keys for hit in hits),
               str((hits,keys[:6])))
    res.ok("3-3: spring sound replaced",not any(g==2 and c==0x37 for _,g,c in l.reqs))
    res.ok("3-3: geyser launches player",any(v[0]&2 for k,v in l.values["air"] if k>=540))
    for s in range(4):
        w = logs[f"push{s+1}"]
        n = [sum(1 for k,v in w.values["psd"] if lo<=k<hi and v[0]) for lo,hi in ((312,395),(402,495))]
        res.ok(f"3-3: P{s+1} is carried by both currents", min(n)>=20, str(n))
        res.ok(f"3-3: P{s+1} is thrown by the geyser", any(v[0]&2 for k,v in w.values["air"] if k>=502), "")
    w = logs["bubbles"]
    life, still, prev, stuck, seen = dict(w.values["life"]), 0, None, [], 0
    for k,p in sorted(w.values["bub"]):
        on = p[1]<224 and bool(life[k][0])
        seen += on
        still = still+1 if p[1]<224 and p[1]==prev else 0
        prev = p[1]
        if still>=6 or (p[1]<224 and not any(life.get(k-d,(1,))[0] for d in range(6))):
            stuck.append(k)
    res.ok("3-3: a broken block's bubbles rise, then are gone (never still on the screen)", seen>=60 and not stuck,
           f"{seen} frames shown, still at {stuck[:6]}")
    pos = dict(l.values["xy"])
    deltas = [pos[k+1][0]-pos[k][0] for k,v in l.values["pushed"] if v[0]==1 and 400<k<460]
    res.ok("3-3: double horizontal step",deltas.count(2)>=12,str(deltas))
    pos = dict(l.values["ystate"])
    dy = [pos[k][0]-pos[k+1][0] for k,v in l.values["pushed"] if v[0]==8 and 470<k<530]
    res.ok("3-3: double vertical step",dy.count(2)>=12,str(dy))
    from .engine import OUT
    from PIL import Image
    import numpy as np
    with Image.open(os.path.join(OUT,f"{tag}.log_water_spray.png")) as im:
        rgb = np.asarray(im.convert("RGB"), int)
    for row in (5,8):
        r,g,b = rgb[19+16*row:35+16*row,24:40].transpose(2,0,1)
        spray = int(((b>200)&(b>r+30)).sum())
        res.ok(f"3-3: geyser visible in row {row}",spray>=70,str(spray))
    return res


def sfx_keyon(l, cmd, src, frm=0):
    """(frames of Hudson SFX `cmd`, S-DSP key-ons of the directory entry `src`)."""
    sources, keys = {}, []
    for k, _, reg, v in l.dsp:
        if reg % 16 == 4:
            sources[reg // 16] = v
        if reg == 0x4C and any(v & (1 << ch) and s == src for ch, s in sources.items()):
            keys.append(k)
    return [k for k, c in l.gsfx if k >= frm and c == cmd], keys


IGS35 = 0x1E1C2                 # asm/w3gim.asm !IGS: 0 at rest, 1 tiles going, 2 a roof in the air; !IGP +2 its OBJ page


def igloo_scenarios():
    """3-5: P1's bomb on an igloo's trigger cell (3, 9); P2 inside it; then P3 beside the other igloo's walls."""
    st = [[200, "place", 0, 3, 9], [210, "pad", 0, "a", 3], [216, "place", 1, 3, 9], [205, "dsplog"], [300, "dump", "rest"],
          [420, "dump", "up"], [600, "dump", "down"]]
    for k in range(300, 620):
        st += [[k, "read", "igs", IGS35, 6], [k, "readoam", "oam"]]
    return [Scenario("igloo", 620, steps=st)]


def igloo_eval(logs, boot, tag):
    from .dump import Dump
    from .engine import OUT
    res, l = Result(), logs.get("igloo")
    if not res.ok("3-5 igloo: scenario ran", bool(l), ""):
        return res
    igs = l.values["igs"]
    air = [k for k, v in igs if v[0] == 2]
    res.ok("3-5 igloo: its roof jumps 2 s and bounces 0.7 s (Unity's IgluRoofController)", 158 <= len(air) <= 166, f"{len(air)} frames")
    hits, keys = sfx_keyon(l, 0x61, 0x39, 300)
    res.ok("3-5 igloo: one landing sound, as the bounce starts", bool(air) and len(hits) == 1 and abs(hits[0] - air[0] - 120) <= 3, f"{hits} {air[:1]}")
    res.ok("3-5 igloo: it plays (S-DSP key-on of Unity's RoofIgluFly.wav)", bool(hits) and any(0 <= k - hits[0] <= 8 for k in keys), str(keys[:4]))
    d = {n: Dump(os.path.join(OUT, f"{tag}.log_igloo_{n}.dump")) for n in ("rest", "up", "down")}
    quads = [(x, y) for x in range(5, 11) for y in range(16, 21)]           # BG1 map cells (8 x 8) of the igloo at (2-4, 8-9)
    shown = {n: {q for q in quads if (w := v.map_word(0, *q)) & 1023 and v.tile(0, w & 1023).any()} for n, v in d.items()}
    res.ok("3-5 igloo: in the air the walls' tops (Unity's TopIglu, order 10) stay on the roof layer, the roof not",
           shown["rest"] > shown["up"] and len(shown["up"]) >= 8 and shown["down"] == shown["rest"], f"{[len(v) for v in shown.values()]}")
    res.ok("3-5 igloo: the roof layer over the bombers (BG1 priority)", all(d["up"].map_word(0, *q) & 0x2000 for q in shown["up"]), "")
    return res


BELT36 = {0x13: 2, 0x37: 1, 0x57: 3, 0x5B: 4}      # a belt's first cell: its way (1 right, 2 down, 3 left, 4 up)


def belt_scenarios():
    """3-6: a seat standing on the start of a belt of each way, a bomb dropped on another; the lightning's sound."""
    st = [[200, "cell", c, 0] for c in (*range(0x13, 0x54, 16), *range(0x37, 0x3C), *range(0x53, 0x59), 0x3B, 0x4B, 0x5B, *range(0x73, 0x7C))]
    st += [[205, "place", s, c & 15, c >> 4] for s, c in enumerate(BELT36)]
    st += [[k, "read", nm, a, 4] for k in range(210, 330) for nm, a in (("x", 0x182A), ("y", 0x1872))]
    st += [[420, "place", 0, 3, 7], [424, "pad", 0, "a", 3], [430, "place", 0, 1, 1]]
    st += [[k, "read", "row", 0x1052 + 0x70, 16] for k in range(432, 560)] + [[k, "shot", f"b{k}"] for k in (300, 312, 324, 336)]
    st += [[210, "dsplog"]] + [[k, "read", "n", 0x1BA1, 1] for k in range(210, 2400)]
    return [Scenario("belt", 2400, steps=st)]


def belt_eval(logs, boot, tag):
    import numpy as np
    from PIL import Image
    from .engine import OUT
    res, l = Result(), logs.get("belt")
    if not res.ok("3-6 belts: scenario ran", bool(l), ""):
        return res
    x, y = dict(l.values["x"]), dict(l.values["y"])
    for s, (c, way) in enumerate(BELT36.items()):
        dx, dy = x[260][s] - x[210][s], y[260][s] - y[210][s]
        want = {1: (1, 0), 2: (0, 1), 3: (-1, 0), 4: (0, -1)}[way]
        res.ok(f"3-6 belts: P{s + 1} standing on cell ${c:02X} is carried {('right', 'down', 'left', 'up')[way - 1]}",
               dx * want[0] + dy * want[1] >= (20 if way != 4 else 16) and (dx if want[1] else dy) == 0, f"{dx}, {dy}")
    bomb = [next((i for i, v in enumerate(r) if v & 0x70 == 0x50), None) for _, r in l.values["row"]]
    seen = [b for i, b in enumerate(bomb) if b is not None and (i == 0 or b != bomb[i - 1])]
    res.ok("3-6 belts: a bomb rides to the belt's end", seen[:4] == [3, 4, 5, 6] or seen[:4] == [4, 5, 6, 7], str(seen))
    pics = [np.asarray(Image.open(os.path.join(OUT, f"{tag}.log_belt_b{k}.png")).convert("RGB")).astype(int) for k in (300, 312, 324)]
    # (the row 7 belt's stripes, 8 pixels apart, 4 a picture in its way)
    at = lambda p, c: p[16 * 3 + 24:16 * 3 + 30, 16 * c + 8:16 * c + 24]       # (a soft block or the bomb may hide some)
    moved = [c for c in (7, 8, 9) for a, b in zip(pics, pics[1:]) if abs(at(a, c) - at(b, c)).sum() > 0 and min(abs(np.roll(at(a, c), z, 1) - at(b, c)).sum() for z in range(1, 8)) == 0]
    res.ok("3-6 belts: the stripes move", bool(moved), f"cells {moved}")
    hits, keys = sfx_keyon(l, 0x61, 0x39, 210)
    n = l.values["n"]
    starts = [k for (k, v), (_, p) in zip(n[1:], n) if v[0] > p[0]]
    ends = [k for (k, v), (_, p) in zip(n[1:], n) if v[0] < p[0]]
    res.ok("3-6 lightning: Unity's Shock.mp3 at each one, and it plays (S-DSP key-on)", bool(starts) and len(hits) >= len(starts) and
           all(any(0 <= k - h <= 8 for k in keys) for h in hits), f"{starts} {hits} {keys}")
    res.ok("3-6 lightning: no kick sound (group 2 $07)", not any(g == 2 and c == 0x07 for _, g, c in l.reqs), "")
    first = [e - s for s, e in zip(starts, ends)]
    res.ok("3-6 lightning: 1 s of warning + 2 s (Unity)", bool(first) and 150 <= first[0] <= 200, f"{first}")
    return res


def w3look_scenarios():
    return [Scenario("look", 340, steps=[[k, "shot", f"l{k}"] for k in range(262, 334, 2)])]


def w3look_eval(stage):
    """3-3 to 3-6: the cores' 6 pictures and the hard blocks on screen = Unity's (the build's pictures of them)."""
    def ev(logs, boot, tag):
        import numpy as np
        from PIL import Image
        from sb6.features import world3
        from .engine import OUT
        res, r, nm = Result(), world3.ROOM3[stage], STAGES[stage]
        load = lambda p: np.asarray(Image.open(p).convert("RGB")).astype(int)
        shots = [load(os.path.join(OUT, f"{tag}.log_look_l{k}.png")) for k in range(262, 334, 2)]
        pics = [load(os.path.join(os.path.dirname(engine.ROM), "..", "assets", "stages", f"sb6_{r['name']}_{p}.png")) for p in ("field", *(f"c{k}_field" for k in range(1, 6)))]
        # (the picture's column 0 is off the screen: 8 pixels; the field's first line is screen line 16, less 1)
        at = lambda c, rr, h: (np.s_[16 * rr + 19 - 16 * (h - 1):16 * rr + 35, 16 * c + 8:16 * c + 24], np.s_[16 * rr - 16 * (h - 1):16 * rr + 16, 16 * c + 16:16 * c + 32])
        unity = {(13, 8): None} if stage == 0x30 else None
        for c, rr in r["cores"]:
            s, p = at(c, rr, 1)
            if unity:
                p = at(13, 8, 1)[1]
            body = [q[p][:14, 3:13] for q in pics]
            wave = range(-2, 3) if r.get("heat") else (0,)      # (3-3: its lines wave)
            best = [min(np.min([abs(np.roll(sh, d, 1)[s][:14, 3:13] - b).mean((1, 2)) for d in wave], 0).mean() for sh in shots) for b in body]
            res.ok(f"{nm}: core ({c}, {rr}) shows Unity's 6 pictures in their colors", max(best) < 14, " ".join(f"{v:.1f}" for v in best))
        return res
    return ev


VIS_LATE = {0x31: 400, 0x6C: 720}        # their start holds the seats (asm/w3fight.asm, the Venus's entrance)


def w3_visibility(stage):
    x,y = _w3_probe_cell(stage)
    st = [[395, "poke", 0x4ED5, 0], [390, "read", "grid", 0x1052, 208],
          [399, "place", 0, x, y], [402, "pad", 0, "a", 4],
          [410, "place", 0, 1, 5]]
    if stage == 0x2F:
        st.append([398, "cell", cell(x, y), 0])         # (a random soft block may be there)
    for k in (390, 430, 460, 490, 565, 574, 582):
        st += [[k, "readoam", "objects"], [k, "shot", f"view{k}"]]
    late = VIS_LATE.get(stage, 0)
    for step in st:
        step[0] += late
    if stage == 0x31:                                   # (the Pretty Bomber held at the other end: her bombs are drawn to the seats)
        st += [[k, "place", 4, 13, 11] for k in range(300, 590 + late, 2)] + [[k, "poke", 0x4EBD + 4, 0] for k in range(1, 590 + late, 20)]
        st += [[k, "place", s, 13, 3 + 2 * s] for k in range(300 + late, 590 + late, 4) for s in (1, 2, 3)]
    if stage == 0x6C:                                   # (the Venus held at the top right, off the bomb's cell)
        st += [[k, "poke", 0x1E000 + i, v] for k in range(1000, 590 + late, 2) for i, v in ((0x0B, 0xC0), (0x0D, 0x48))]
    return [Scenario("visibility", 590 + late, steps=sorted(st, key=lambda q: q[0]), invincible=True)]


def w3_visibility_eval(stage):
    # Measure the final composite: VRAM and OAM alone miss an occluding BG.
    from PIL import Image
    import numpy as np
    from .engine import OUT

    def ev(logs, boot, tag):
        res = Result()
        x, y = _w3_probe_cell(stage)
        name = STAGES[stage]
        log = logs["visibility"]
        grid = log.values["grid"][0][1]
        if stage == 0x2D:
            res.ok("3-3: solid rotors with two open currents",
                   all(grid[c] == 0x80 for c in (0x22,0x42,0x86,0x88))
                   and all(grid[c] == 0 for c in (0x32,0x87)))
        left, top = 16*x+8, 16*y+19
        def crop(k):
            path = os.path.join(OUT, f"{tag}.log_visibility_view{k}.png")
            with Image.open(path) as im:
                return np.asarray(im.convert("RGB").crop((left,top,left+16,top+16)), int)
        base = crop(390)
        blue, fire = [], []
        objects = dict(log.values["objects"])
        for k in (430,460,490,565,574,582):
            a = crop(k)
            changed = abs(a-base).sum(2) > 75
            r,g,b = a.transpose(2,0,1)
            if k < 550:
                spr = _oam(objects[k + VIS_LATE.get(stage, 0)])
                if any(abs(u-left)<4 and abs(v-top)<5 and big and pal==0
                       for u,v,_,pal,big in spr):
                    blue.append(int(((b>r+48) & (b>g+32) & changed).sum()))
            else:
                fire.append(int(((r>210) & (g>65) & (b<90) & changed).sum()))
        # The bobbing foreground chip covers part of the bomb. Require
        # multiple visible frames instead of one unobscured peak.
        res.ok(f"{name}: bomb visible at {(x,y)}", sum(v>=32 for v in blue)>=2, str(blue))
        res.ok(f"{name}: blast visible at {(x,y)}", max(fire)>=32, str(fire))
        return res
    return ev


def pierce_scenarios(stage):
    last = pierce_dumps(stage)[-1]
    pause, end = _pause_steps(stage, last)
    st = [[1, "invincible", 1], [2, "poke", 0x4ED5, B_PIERCE]] + [[k, "pad", 0, "a", 3] for k in range(6, last - 130, 20)]
    if stage == BURN_STAGE:
        st.append([2, "poke", 0x17CA, 3])       # fire range 3: the flames reach P1's soft blocks
    st += [[k, "dump", f"d{k}"] for k in pierce_dumps(stage)]
    plain = [[1, "invincible", 1], [pierce_dumps(stage)[0], "dump", "hud"]]
    return [Scenario("pierce", end + 2, steps=st + pause), Scenario("plain", end + 2, steps=plain + pause)]


def pierce_eval(stage):
    from sb6.features import explosions
    from .dump import Dump
    from .engine import OUT
    fire = explosions.fire_words()

    def ev(logs, boot, tag):
        res = Result()
        name = STAGES.get(stage, f"${stage:02X}")
        dump = lambda sc, n: Dump(os.path.join(OUT, f"{tag}.log_{sc}_{n}.dump"))
        c2s, at0, at2 = [], set(), set()
        okf = True
        hud_ok, hud_bad = True, []
        first = None
        for k in pierce_dumps(stage):
            d = dump("pierce", f"d{k}")
            fl = _flame_words(d)
            if stage in (0x68, VENUS_STAGE):
                # The arena is the first BG1 screen ($3000-$33FF). The second holds
                # graphics data, and BG2 draws the boss. Neither is a flame tilemap.
                fl = {p: w for p, w in fl.items() if p[0] == 0 and p[1] < 1024}
            if first is None:
                first = d
            c2 = sum(1 for w in fl.values() if (w & 0x1C00) == 0x0800)
            at2 |= {p for p, w in fl.items() if (w & 0x1C00) == 0x0800}
            at0 |= {p for p, w in fl.items() if (w & 0x1C00) == 0}       # (1-7's own palette 0 tiles: elsewhere)
            c2s.append(c2)
            if c2:
                okf &= [int(v) for v in d.cg[32 + explosions.FIRE.start:32 + explosions.FIRE.stop]] == fire
            if hud_colors(d.cg) != hud_colors(first.cg):
                hud_ok = False
                hud_bad.append(k)
        both = len(at0 & at2)
        res.ok(f"{name}: a pierce bomb's flames in palette 2 (no palette 0 swap)", max(c2s) >= 8 and not both,
               f"{max(c2s)} palette 2 flame words, {both} flame places also in palette 0")
        res.ok(f"{name}: palette 2 entries {explosions.FIRE.start}-{explosions.FIRE.stop - 1} = SB6's fire", okf)
        if stage == BURN_STAGE:
            burning = over = 0
            for k in pierce_dumps(stage):
                d = dump("pierce", f"d{k}")
                fl = _flame_words(d, (0,))
                for c in range(256):
                    v = d.wram[0x1052 + c]
                    if v & 0x20 and v & 0x0F and not v & 0x80:      # a soft block burning in a flame cell
                        burning += 1
                        x, y = 2 * (c & 15), 2 * (c >> 4)
                        over += any((0, (y + dy) * 32 + x + dx) in fl for dy in (0, 1) for dx in (0, 1))
            res.ok(f"{name}: a pierce bomb's flame never covers a burning soft block (only its burning picture, "
                   "as in SB5)", burning and not over, f"{burning} burning flame cells seen, {over} with a flame")
        res.ok(f"{name}: HUD colors (BG3, CGRAM 0-31) unchanged while a pierce bomb's flames burn", hud_ok,
               f"changed at frames {hud_bad[:5]}")
        ref = dump("plain", "hud")
        res.ok(f"{name}: HUD colors = the same frame without a bomb",
               hud_colors(first.cg) == hud_colors(ref.cg), " ".join(f"{v:04X}" for v in hud_colors(first.cg)))
        if stage not in PAUSE_STAGES:
            return res
        pz, rz = dump("pierce", "pause"), dump("plain", "pause")
        rows, cols = PANEL
        panel = lambda d: [d.map_word(2, x, y) for y in rows for x in cols]
        glyphs = sum(1 for w in panel(pz) if 0x100 <= (w & 0x3FF) <= 0x119)
        res.ok(f"{name}: pause menu open (stage frozen, SB6's frame and font on BG3)",
               pz.wram[0x1D1D] == 1 and glyphs >= 40, f"$1D1D = {pz.wram[0x1D1D]}, {glyphs} menu tiles")
        res.ok(f"{name}: pause menu colors (CGRAM 0-31) = without a bomb",
               hud_colors(pz.cg, HUD_SKIP + (0,)) == hud_colors(rz.cg, HUD_SKIP + (0,)),
               " ".join(f"{a:04X}/{b:04X}" for a, b in zip(hud_colors(pz.cg), hud_colors(rz.cg)) if a != b))
        res.ok(f"{name}: pause menu tiles and map = without a bomb",
               panel(pz) == panel(rz) and pz.vram[BG3_TILES:BG3_TILES + 0x200 * 16].tobytes()
               == rz.vram[BG3_TILES:BG3_TILES + 0x200 * 16].tobytes())
        ra, rb = dump("pierce", "resume"), dump("plain", "resume")
        res.ok(f"{name}: resumed (Start), the menu gone and the HUD colors back",
               ra.wram[0x1D1D] == 0 and hud_colors(ra.cg) == hud_colors(rb.cg)
               and not any(0x100 <= (w & 0x3FF) <= 0x119 for w in panel(ra)),
               f"$1D1D = {ra.wram[0x1D1D]}, colors {'ok' if hud_colors(ra.cg) == hud_colors(rb.cg) else 'differ'}, "
               f"{sum(1 for w in panel(ra) if 0x100 <= (w & 0x3FF) <= 0x119)} menu tiles left")
        res.ok(f"{name}: after the pause, the HUD (BG3 rows 0-2) = without a bomb",
               [ra.map_word(2, x, y) for y in range(3) for x in range(32)]
               == [rb.map_word(2, x, y) for y in range(3) for x in range(32)])
        return res
    return ev


# ---------------------------------------------------------------- SB6 HUD (Normal Game, features/hud.py)
# Every stage: the HUD lines on screen (scanlines 1-20) = hud.render() of each seat's
# stats read from WRAM in the same frame (no clock, no score); the clock stopped (time poked to 0:02: no time up);
# >= 50 fps. 1-1: items picked up through SB5's handlers change the cells (fire, full fire, bombs, speed, bomb
# types, kick / bomb pass, punch, glove, heart, soft block pass) and the lives digit; with P3/P4 out of the
# stage their blocks are empty until they join with Start.
HUD_ON = 0x1FB40                     # asm/hud.asm !on ($A5 = shown); poke / read: >= $10000 = bank $7F
HUD_READS = (("diff", 0x1FCA2, 1), ("bombs", 0x4EBD, 4), ("ab", 0x4ED5, 4), ("on", HUD_ON, 1), ("picks", 0x1FF00, 16))
# (frame, seat, item): SB5 item ids (features/items.py ICONS)
HUD_ITEMS = ((300, 0, 0x01), (300, 1, 0x0B), (300, 2, 0x10), (300, 3, 0x14),
             (310, 0, 0x0E), (310, 1, 0x11), (310, 2, 0x06), (310, 3, 0x03),
             (320, 0, 0x02), (320, 1, 0x0C), (320, 2, 0x0D), (320, 3, 0x04),
             (330, 3, 0x05))
HUD_SHOT = 300                       # the stage has faded in


def _hud_shot(k, name):
    return [[k, "dump", name], [k, "shot", name]] + [[k, "read", f"{name}_{n}", a, c] for n, a, c in HUD_READS]


def hud_scenarios(stage):
    st = [[1, "invincible", 1], [200, "poke", 0x0E1E, 0], [200, "poke", 0x0E1D, 2], [210, "read", "t0", 0x0E1C, 3],
          [400, "read", "t1", 0x0E1C, 3]] + _hud_shot(HUD_SHOT, "base")
    sc = [Scenario("h_base", 410, steps=st)]
    if stage == 0x0D:
        st = [[1, "invincible", 1]] + [[k, "item", s, i] for k, s, i in HUD_ITEMS]
        st += [[330, "poke", 0x1D23, 4], [330, "poke", DIFF, 2]] + _hud_shot(370, "items")
        sc.append(Scenario("h_items", 375, steps=st))
    return sc


def hud_var_fx(stage):
    """Every stage with other characters / colors than stage_fx's: each stage 4 different characters of the
    character select's 11 (all of them over World 1) and colors spread over their first 25."""
    i = list(STAGES).index(stage)
    return Fixture(f"s{stage:02X}_4p_hudvar", stage=stage, ready=120,
                   picks=tuple(((i + 2 * s) % 11, (5 * i + 7 * s + 3) % 25) for s in range(4)))


def hud_var_scenarios(stage):
    """The HUD with those picks, then every seat given items (as 1-1's h_items) on this stage."""
    st = [[1, "invincible", 1]] + _hud_shot(HUD_SHOT, "base")
    st += [[k + 40, "item", s, i] for k, s, i in HUD_ITEMS] + [[370, "poke", 0x1D23, 4], [370, "poke", DIFF, 2]] + _hud_shot(410, "items")
    return [Scenario("h_var", 415, steps=st)]


def _hud_item_checks(res, name, recs, lives):
    hud, _ = _hud_tables()
    p1, p2, p3, p4 = recs
    res.ok(f"{name}: P1 fire 8 with Full Fire's icon, 2 bombs", p1[1] == 8 and p1[7] == hud.I_FULL and p1[3] == 2, f"{p1}")
    res.ok(f"{name}: P2 kick, punch, power glove", p2[8:11] == (hud.I_KICK, hud.I_PUNCH, hud.I_GLOVE), f"{p2}")
    res.ok(f"{name}: P3 pierce bomb (over the search bomb), soft block pass", p3[4] == hud.I_PIERCE and p3[6] == hud.I_WPASS,
           f"{p3}")
    res.ok(f"{name}: P4 heart, speed 2, remote bomb, bomb pass",
           p4[5] == 1 and p4[2] == 2 and p4[4] == hud.I_REMOTE and p4[8] == hud.I_BPASS, f"{p4}")
    res.ok(f"{name}: lives digit 4", lives == 4, f"{lives}")


def hud_var_eval(stage):
    def ev(logs, boot, tag):
        res = Result()
        name = f"{STAGES[stage]} other picks"
        l = logs.get("h_var")
        if not res.ok(f"{name}: HUD scenario ran", l, ""):
            return res
        fx = hud_var_fx(stage)
        pk = l.value("base_picks")
        chars = [c + 1 for c, _ in fx.picks]        # (colors: the picker skips those taken, so not the presses)
        cols = list(pk[8:12]) if pk else []
        res.ok(f"{name}: the character select's choices: characters {chars}, 4 different colors, not the first",
               pk is not None and pk[1] == 1 and list(pk[2:6]) == chars and len(set(cols)) == 4
               and sum(1 for c in cols if c) >= 3, f"{pk.hex() if pk else '?'}")
        recs, _ = _hud_screen(res, name, tag, "h_var", "base", l)
        res.ok(f"{name}: 4 seats in the HUD", all(r[0] for r in recs), f"{recs}")
        recs, lives = _hud_screen(res, f"{name}, items", tag, "h_var", "items", l)
        _hud_item_checks(res, f"{name}, items", recs, lives)
        res.ok(f"{name}: >= 50 fps with the HUD", all(r >= 50 for k, r in l.fps if k >= 240), f"{[r for _, r in l.fps]}")
        return res
    return ev


def hud_pause_scenarios():
    """1-1 (both character sets): the HUD during the pause menu and after it (its menu rewrites BG3), 20 frames after
    Start too: drawn again in one check, the lives tab never blanked (features/hud.py, asm/hud.asm .pz)."""
    st = [[1, "invincible", 1]] + _hud_shot(HUD_SHOT, "base") + [[320, "pad", 0, "start", 3]] + _hud_shot(380, "pause")
    st += [[400, "pad", 0, "start", 3]] + _hud_shot(470, "resume")
    st += _hud_shot(420, "resume20")     # (drawn again in one check: whole 20 frames after Start; was ~60)
    return [Scenario("h_pause", 475, steps=st)]


def hud_dead_scenarios():
    """1-1 with no life left: P2 dies (its own bomb, the start shield off), then P1 pauses and resumes; no DMA into
    VRAM on a visible line meanwhile (vramlate: lost on the console), the HUD drawn again whole (P2's GAME OVER)."""
    st = [[1, "vramlate"], [5, "poke", 0x1D23, 0], [5, "poke", DIFF, 2], [200, "pad", 1, "a", 3]]
    st += [[k, "poke", 0x15A3, 1] for k in range(190, 260, 2)] + [[k, "poke", 0x170B, 0] for k in range(190, 260, 2)]
    st += [[450, "pad", 0, "start", 3], [526, "pad", 0, "start", 3]] + _hud_shot(620, "dead") + _hud_shot(684, "dead2")
    return [Scenario("h_dead", 690, steps=st, invincible=False)]


def hud_dead_eval(logs, boot, tag):
    res = Result()
    l = logs.get("h_dead")
    if not res.ok("1-1 P2 dead, paused: HUD scenario ran", l, ""):
        return res
    late = [x for x in l.lines if x.startswith("DL ")]
    res.ok("P2 dead, pause and resume: no DMA into VRAM on a visible line (its writes would be lost)", not late,
           f"{late[:4]}")
    recs, lives = _hud_screen(res, "1-1 P2 dead, after a pause", tag, "h_dead", "dead", l)
    recs2, _ = _hud_screen(res, "1-1 P2 dead, after a pause, 64 frames later", tag, "h_dead", "dead2", l)
    res.ok("P2 dead with no life left: its block blinks GAME OVER after the pause, the others in the game",
           [r[0] for r in recs] == [1, 0, 1, 1] and sorted((recs[1][1], recs2[1][1])) == [0, 2] and lives == 0,
           f"{recs[1]}, {recs2[1]}, lives {lives}")
    return res


def hud_out_scenarios():
    st = [[1, "invincible", 1], [5, "poke", 0x1D23, 3], [5, "poke", DIFF, 2]] + _hud_shot(HUD_SHOT, "out")
    st += _hud_shot(HUD_SHOT + 64, "out2")             # PUSH START's other blink phase
    st += [[380, "pad", 2, "start", 3]] + _hud_shot(470, "join")
    st += [[480, "poke", 0x1D23, 0], [480, "poke", DIFF, 2]] + _hud_shot(540, "over")     # no life left: P4 (out) shows GAME OVER,
    st += _hud_shot(604, "over2")                                  # blinking as PUSH START
    st += [[620, "poke", 0x1D23, 1], [620, "poke", DIFF, 2]] + _hud_shot(668, "life") + _hud_shot(732, "life2")   # a life: PUSH START
    return [Scenario("h_out", 740, steps=st)]


_HUD = {}


def _hud_tables():
    if not _HUD:
        import struct
        from sb6.features import hud, items
        from sb6.romlib import off
        from .engine import ROM
        rom = open(ROM, "rb").read()
        base = open(os.path.join(_root(), "Super Bomberman 5 (USA).sfc"), "rb").read()
        p1 = list(struct.unpack("<16H", rom[off(items.PALETTE) + 4:off(items.PALETTE) + 36]))
        _HUD.update(hud=hud, t=hud.build(base, p1))
    return _HUD["hud"], _HUD["t"]


def _hud_recs(d, l, name):
    hud, _ = _hud_tables()
    bombs, ab = l.value(f"{name}_bombs"), l.value(f"{name}_ab")
    recs = []
    for s in range(4):
        act = d.wram[0x17FA + s] < 0x80 and not d.wram[0x15A2 + s] & 0x80
        recs.append(hud.record(act, d.wram[0x17CA + s], d.wram[0x15D2 + s] | d.wram[0x15EA + s] << 8, bombs[s], ab[s],
                               d.wram[0x167A + s], d.wram[0x1662 + s], d.wram[0x0069], d.wram[0x1D23]))
    return recs, min(d.wram[0x1D23], 9) if l.value(f"{name}_diff")[0] >= 2 else hud.NO_END


def _hud_screen(res, label, tag, sc, name, l):
    """The screenshot's HUD lines against hud.render(); returns the seat records."""
    import numpy as np
    from PIL import Image
    from .dump import Dump
    from .engine import OUT
    hud, t = _hud_tables()
    d = Dump(os.path.join(OUT, f"{tag}.log_{sc}_{name}.dump"))
    recs, lives = _hud_recs(d, l, name)
    on = l.value(f"{name}_on")
    res.ok(f"{label}: SB6 HUD on ($7F:FB40 = $A5)", on and on[0] == 0xA5, f"{on.hex() if on else '?'}")
    cg = [int(v) for v in d.cg]
    picks = l.value(f"{name}_picks")
    shot = np.asarray(Image.open(os.path.join(OUT, f"{tag}.log_{sc}_{name}.png")).convert("RGB")).astype(int) >> 3
    # an out seat's PUSH START blinks with the frame of its last check (one seat every 4th frame): both phases
    # the backdrop behind the heart (window 2; x WINL is never the heart's): CGRAM 0, or the HUD's blue while the
    # pause blacks CGRAM 0 for the field only
    bk = tuple(int(v) for v in shot[1 + 25, hud.WIN[0]])
    backs = {tuple(hud.rgb5(c)): c for c in (cg[0], hud.P0[hud.BLUE[0]])}
    res.ok(f"{label}: the lives heart's backdrop is CGRAM 0 or the HUD's blue", bk in backs, f"{bk}")
    backdrop = backs.get(bk, cg[0])
    out = [s for s in range(4) if not recs[s][0]]
    best = None
    for m in range(1 << len(out)):
        rr = [list(r) for r in recs]
        for i, s in enumerate(out):
            rr[s][1] = (m >> i & 1) * (2 if lives == 0 else 1)     # (shown: GAME OVER with no life left)
        w, o = hud.render(t, cg[16:32], [tuple(r) for r in rr], lives, p0=cg[:16], picks=picks, backdrop=backdrop)
        diff = int(((shot[1:1 + len(w)] != w).any(2) & o).sum())
        if best is None or diff < best[0]:
            best = (diff, w, o, [tuple(r) for r in rr])
    _, want, own, recs = best
    n = len(want)                                              # (screenshot row y + 1 = HUD line y)
    own = own.copy()                                           # (sprites pass under the HUD: none excluded)
    # HUD line 20's start: on busy frames (1-2, 1-6, the pause menu) the line-21 IRQ's scroll writes land after
    # screen line 21 starts, whose first pixels (up to 16 seen) then show HUD line 21's dark green, or (1-7) the
    # line drawn with the scroll before the write: the first pixels of line 20 up to its first right one (<= 16)
    same = (shot[1 + 20, :32] == want[21, :32]).all(1)
    k = int(np.argmin(same)) if not same.all() else 32
    right = (shot[1 + 20, :17] == want[20, :17]).all(1)
    if not right[:k + 1].any() and right.any():
        k = max(k, int(np.argmax(right)))
    own[20, :k] = False
    bad = (shot[1:1 + n] != want).any(2) & own
    rows = sorted({int(y) for y in np.nonzero(bad)[0]})
    where = [(int(y), int(x)) for y, x in zip(*np.nonzero(bad))][:6]
    # a chosen head never touches its grid: the HEAD_GAP columns left of the grid's line (x + 16) are the HUD's
    # blue on the head's lines (2-17) for every seat in the game (heads of the character select only)
    if picks and picks[1] == 1:
        blue = np.array(hud.rgb5(cg[hud.BLUE[0]]))
        gap = []
        for s, r in enumerate(recs):
            if not r[0]:
                continue
            x = hud.SEAT_X[s] + 16
            col = shot[1 + 2:1 + 18, x - hud.HEAD_GAP:x]
            sprite = own[2:18, x - hud.HEAD_GAP:x]
            gap.append((s + 1, int(((col != blue).any(2) & sprite).sum())))
        res.ok(f"{label}: {hud.HEAD_GAP} pixel of blue between each head and its grid (every seat in the game)",
               gap and all(n == 0 for _, n in gap), f"(seat, pixels not blue) {gap}")
    res.ok(f"{label}: HUD on screen = each seat's stats / PUSH START, heads of the chosen characters, dividers, "
           f"the lives tab (lines 1-31)",
           not bad.any(), f"{int(bad.sum())} pixels differ, HUD lines {rows[:8]} (line, x: {where}); records {recs}, lives {lives}, "
           f"picks {picks.hex() if picks else '?'}")
    return recs, lives


def hud_eval(stage):
    def ev(logs, boot, tag):
        import numpy as np
        res = Result()
        name = STAGES[stage]
        l = logs.get("h_base")
        if not res.ok(f"{name}: HUD scenario ran", l, ""):
            return res
        recs, _ = _hud_screen(res, name, tag, "h_base", "base", l)
        hud, _ = _hud_tables()
        from .dump import Dump
        from .engine import OUT
        cg15 = int(Dump(os.path.join(OUT, f"{tag}.log_h_base_base.dump")).cg[hud.PURPLE_ENTRY])
        res.ok(f"{name}: CGRAM {hud.PURPLE_ENTRY} = the HUD's purple (SB6's purple skins)", cg15 == hud.PURPLE,
               f"${cg15:04X} (want ${hud.PURPLE:04X})")
        res.ok(f"{name}: 4 seats in the HUD", all(r[0] for r in recs), f"{recs}")
        t0, t1 = l.value("t0"), l.value("t1")
        res.ok(f"{name}: the clock stopped at 0:02 (no time limit in the Normal Game)",
               t0 is not None and t0 == t1 and t1[1:] == bytes([2, 0]), f"{t0.hex() if t0 else '?'} -> {t1.hex() if t1 else '?'}")
        res.ok(f"{name}: no time up", not any(TIMEUP in l.anim_ids(s) for s in range(4)) and not _cmds(l, SFX["timeup"]), "")
        res.ok(f"{name}: >= 50 fps with the HUD", all(r >= 50 for k, r in l.fps if k >= 240), f"{[r for _, r in l.fps]}")
        if stage == 0x0D:
            hud, t = _hud_tables()
            bad = []
            blue = np.array(hud.rgb5(hud.HUD_P0[hud.BLUE[0]]))
            for c in range(len(t["heads"])):
                for k in range(t["head_counts"][c]):
                    picks = bytes([0, 1] + [c + 1] * 4 + [0, 0] + [k] * 4 + [0] * 4)
                    img, _ = hud.render(t, t["p1"], [hud.record(1, 1, 0xC0, 1, 0, 0, 0)] * 4, 3, picks=picks)
                    for s in range(4):
                        x = hud.SEAT_X[s] + 16
                        if (img[2:18, x - hud.HEAD_GAP:x] != blue).any():
                            bad.append((hud.PORTRAITS[c], k + 1, s + 1))
            res.ok("every character and color of the character select in every seat (hud.render): a pixel of blue "
                   "between the head and its grid", not bad, f"{len(bad)} touch: {bad[:6]}")
        l = logs.get("h_items")
        if l:
            hud, _ = _hud_tables()
            recs, lives = _hud_screen(res, f"{name} items", tag, "h_items", "items", l)
            _hud_item_checks(res, "items", recs, lives)
        return res
    return ev


def hud_pause_eval(logs, boot, tag):
    res = Result()
    l = logs.get("h_pause")
    if not res.ok("1-1 pause: HUD scenario ran", l, ""):
        return res
    for name in ("base", "pause", "resume20", "resume"):
        _hud_screen(res, f"1-1 {name}", tag, "h_pause", name, l)
    return res


def _push_centered(res, label, tag, sc, name, recs):
    """PUSH START of each out seat shown in this shot: its pixels' left / right margins in the blue between the
    seat's dividers (hud.blue_span) differ by at most 1."""
    import numpy as np
    from PIL import Image
    from .engine import OUT
    hud, _ = _hud_tables()
    shot = np.asarray(Image.open(os.path.join(OUT, f"{tag}.log_{sc}_{name}.png")).convert("RGB")).astype(int) >> 3
    text = [np.array(hud.rgb5(hud.P0[e])) for e in (1, 2, 3)]   # BG3 palette 0: PUSH START's colors
    seen = []
    for s, r in enumerate(recs):
        if r[0] or not r[1]:
            continue
        a, b = hud.blue_span(s)
        part = shot[1 + 2:1 + 19, a:b + 1]                     # HUD lines 2-18
        xs = np.nonzero(np.any([(part == c).all(2) for c in text], 0).any(0))[0]
        if not len(xs):
            seen.append((s + 1, None))
            continue
        seen.append((s + 1, int(xs[0]), int(b - a - xs[-1])))
    res.ok(f"{label}: PUSH START centered between the seat's dividers (left / right margins within 1 pixel)",
           seen and all(len(v) == 3 and abs(v[1] - v[2]) <= 1 for v in seen), f"(seat, left, right) {seen}")


def hud_out_eval(logs, boot, tag):
    res = Result()
    l = logs.get("h_out")
    if not res.ok("1-1 P3/P4 out: HUD scenario ran", l, ""):
        return res
    recs, lives = _hud_screen(res, "1-1 P3/P4 out", tag, "h_out", "out", l)
    res.ok("P3/P4 out: their blocks out, lives 3", [r[0] for r in recs] == [1, 1, 0, 0] and lives == 3, f"{recs}, {lives}")
    recs2, _ = _hud_screen(res, "1-1 P3/P4 out, 64 frames later", tag, "h_out", "out2", l)
    _push_centered(res, "1-1 P3/P4 out", tag, "h_out", "out" if recs[2][1] else "out2", recs if recs[2][1] else recs2)
    ph = [(r[1], r2[1]) for r, r2 in zip(recs[2:], recs2[2:])]
    res.ok("P3/P4 out: PUSH START blinks (shown in one shot, hidden in the other)",
           [r[0] for r in recs2] == [1, 1, 0, 0] and all(sorted(p) == [0, 1] for p in ph), f"{ph}")
    recs, lives = _hud_screen(res, "1-1 P3 joined", tag, "h_out", "join", l)
    res.ok("P3 joined with Start: its block drawn, lives 2", [r[0] for r in recs] == [1, 1, 1, 0] and lives == 2,
           f"{recs}, {lives}")
    recs, lives = _hud_screen(res, "1-1 no life left", tag, "h_out", "over", l)
    recs2, _ = _hud_screen(res, "1-1 no life left, 64 frames later", tag, "h_out", "over2", l)
    ph = sorted((recs[3][1], recs2[3][1]))
    res.ok("no life left: P4 (out of the stage) blinks GAME OVER instead of PUSH START (shown in one shot, hidden "
           "in the other)", lives == 0 and recs[3][0] == recs2[3][0] == 0 and ph == [0, 2]
           and [r[0] for r in recs[:3]] == [1, 1, 1], f"{recs[3]}, {recs2[3]}, lives {lives}")
    recs, lives = _hud_screen(res, "1-1 a life again", tag, "h_out", "life", l)
    recs2, _ = _hud_screen(res, "1-1 a life again, 64 frames later", tag, "h_out", "life2", l)
    ph = sorted((recs[3][1], recs2[3][1]))
    res.ok("a life again (0 -> 1): P4 blinks PUSH START again, no GAME OVER", lives == 1 and ph == [0, 1],
           f"{recs[3]}, {recs2[3]}, lives {lives}")
    return res


# Sprites pass under the HUD (asm/hud.asm: OBJ out of TM on the HUD lines, window 2 behind the lives heart):
# every seat walks up into the field's top row (P1 / P2 under the lives tab), on foot and on a Louie; the screenshot's
# HUD lines (1-31, the tab included) must equal hud.render() with no pixel of a sprite, while those sprites reach
# into the HUD lines (OAM) and are seen below them.
TOP_X = (7, 8, 3, 11)                   # each seat's column (cells 7 / 8 are under the lives tab, x 116-139)
TOP_SHOTS = (250, 290, 330)
HUD_LINES = 22                          # screen lines 0-21 = HUD lines 1-22 (the panel); the tab goes on to 30
TAB_X, TAB_LAST = (116, 139), 29        # the lives tab: x, last screen line


def top_fx(stage, mounted):
    return mount_fx(stage) if mounted else stage_fx(stage)


def hud_top_scenarios(stage):
    # the clock: enemies frozen (its timer $0E20 set too: on a Louie stage P1 is still held by the start when it walks
    # to the clock, which then stayed on the field, and a 2-3 enemy's thrown bomb took P1's Louie at the top row)
    st = [[1, "invincible", 1], [2, "item", 0, 0x08, 1], [4, "pad", 0, "right", 16],
          [24, "poke", 0x0E20, 0xC0], [24, "poke", 0x0E21, 0x03]]
    for s, x in enumerate(TOP_X):
        st += [[24, "cell", cell(x, y), 0] for y in (1, 2)] + [[25, "place", s, x, 1]]
        st += [[k, "poke", 0x170A + s, 0] for k in (6, 150, 200)]      # no start shield blink in the shots
        st += [[200, "pad", s, "up", 140]]
    if stage == 0x24:  # Keep the clock active while 2-3 initializes the throwers.
        st += [[k, "poke", 0x0E21, 3] for k in range(1, TOP_SHOTS[-1], 4)]
    # Keep the top row clear for all three HUD captures. In 3-4 a moving
    # enemy can otherwise knock P2 off its Louie between the last two shots.
    evictions = range(22, TOP_SHOTS[-1], 4) if stage in (0x24, 0x2C, 0x2E) else (22,)
    st += [[k, "evict", 3] for k in evictions]
    if stage in (GATE6_STAGE, 0x31):            # (2-6's / 3-7's rival, a bomber the clock does not stop: no bombs)
        st += [[k, "poke", 0x4EBD + 4, 0] for k in range(1, TOP_SHOTS[-1], 4)]
    for k in TOP_SHOTS:
        st += _hud_shot(k, f"top{k}") + [[k, "read", f"top{k}_xy", 0x182A, 24], [k, "read", f"top{k}_y", 0x1872, 24]]
    late = {0x31: 520, 0x6C: 400}.get(stage, 0)   # (their start in the Hall holds the seats: asm/w3fight.asm)
    for step in st:
        step[0] += late
    if stage == 0x31:
        st += [[k, "poke", 0x4EBD + 4, 0] for k in range(1, late, 4)]
    return [Scenario("h_top", late + TOP_SHOTS[-1] + 5, steps=st)]


def _sprites(d):
    """[(x, y, size)] of the visible OAM entries (screen line y = OAM y + 1)."""
    out = []
    for k in range(128):
        x, y = d.oam[4 * k], d.oam[4 * k + 1]
        hb = d.oam[512 + k // 4] >> (2 * (k % 4)) & 3
        x, sz = x - 256 if hb & 1 else x, 16 if hb >> 1 else 8
        if y < 0xE0 and -sz < x < 256:
            out.append((x, y + 1, sz))
    return out


def hud_top_eval(stage, mounted):
    def ev(logs, boot, tag):
        res = Result()
        name = f"{STAGES[stage]} {'on Louies' if mounted else 'on foot'}"
        l = logs.get("h_top")
        if not res.ok(f"{name}: top row scenario ran", l, ""):
            return res
        from .dump import Dump
        from .engine import OUT
        reach, tab, below = set(), set(), set()
        for k in TOP_SHOTS:
            label = f"{name}, seats at the top row (frame {k})"
            _hud_screen(res, label, tag, "h_top", f"top{k}", l)
            d = Dump(os.path.join(OUT, f"{tag}.log_h_top_top{k}.dump"))
            spr = _sprites(d)
            for s in range(4):
                obj = d.wram[0x17FA + s]
                if obj >= 0x80 or d.wram[0x15A2 + s] & 0x80:
                    continue
                sx = d.w(0x055F + obj) & 0x1FF
                mine = [(x, y, z) for x, y, z in spr if sx - 8 <= x <= sx + 16]
                if any(y < HUD_LINES for x, y, z in mine):
                    reach.add(s)
                if any(y + z > HUD_LINES + 8 for x, y, z in mine):
                    below.add(s)
                if any(y <= TAB_LAST and x < TAB_X[1] and x + z > TAB_X[0] for x, y, z in mine):
                    tab.add(s)
            ride = [d.wram[0x1782 + s] >> 7 for s in range(4)]
            if mounted:
                res.ok(f"{label}: every seat rides its Louie", ride == [1] * 4, f"{ride}")
        if mounted:         # (on foot a bomber's head reaches the lives tab only)
            res.ok(f"{name}: every rider's sprites reach into the HUD's panel lines (so the HUD checks above saw "
                   f"them pass under)", reach == {0, 1, 2, 3}, f"seats {sorted(s + 1 for s in reach)}")
        res.ok(f"{name}: P1 / P2's sprites reach under the lives tab", tab == {0, 1}, f"seats {sorted(s + 1 for s in tab)}")
        res.ok(f"{name}: the seats are still drawn below the HUD", below == {0, 1, 2, 3},
               f"seats {sorted(s + 1 for s in below)}")
        return res
    return ev


# ---------------------------------------------------------------- portal
# World 1's exit portal (features/portal.py, asm/world1.asm portal_task): SB1's, at the middle cell (7, 6) once
# every enemy is dead and that cell's soft block is gone; appears (off 3 / blank 3 x 5, off 30), then open
# (on 3 / off 3); SB5's portal sound (group 2 $33) when it appears; a player on it ends the stage.
PORTAL_CELL = 0x67
PORTAL_SFX_CMD = 0x62                    # features/portal_sfx.py CMD (SB1's bell echo; asm/game_sfx.asm sends it
                                         # instead of SB5's $57 when the portal asks for group 2 $33)
PORTAL_TYPE = 6
PORTAL_NEXT = {0x0D: 0x11, 0x11: 0x18, 0x18: 0x10, 0x10: 0x17, 0x17: 0x67,
               0x1C: 0x23, 0x23: 0x24, 0x24: 0x27, 0x27: 0x25, 0x25: 0x26, 0x26: 0x6A,
               }                         # (3-1: w31_scenarios)
PORTAL_FROM, PORTAL_TO = 120, 340        # the cell's soft block goes at PORTAL_FROM; per-frame reads until PORTAL_TO


def portal_fx(stage):
    return Fixture(f"s{stage:02X}_4p_r300", stage=stage, ready=300)


# 3-1 (features/world3.py, asm/w3stage.asm): no enemy count, its two CoreMechanisms burnt end it (SB3's / Unity's rule);
# then the Bubble Chip's room opens (W31_OPEN frames: the ladder cells floor, the crash sound) and the door (7, 5),
# never drawn, leads to the World 3 Hall (W3_HALL), the stage chosen there again
W31_CORES = (0x93, 0x3B)                 # the cores' cells (world3.CORES)
W31_CRASH = 0x7FFDB4                     # asm/w3stage.asm: crash on, its OBJ page, its frames (word)
W31_SLOT = 112                           # its OAM slots (8)
W31_DOOR = (7, 5)
W31_DEATH = 0x7FFDBE                     # asm/w3stage.asm: each core's death puff frames (0 none)
W31_DSLOT = 120                          #   its OAM slots (2 a core)
W31_CELEB = 0x7FE000                     # asm/w3celeb.asm: on, mode, frames, centre y, page


def w31_scenarios():
    st = [[1, "invincible", 1], [260, "blast", 0, W31_CORES[0]], [262, "blast", 2, W31_CORES[1]],
          [460, "blast", 0, W31_CORES[1]],                         # (again with P1, if P3 could not)
          [250, "read", "gone0", 0x7FFDB2, 1], [250, "read", "en0", 0x1D50, 1]]
    st += [[k, "read", "gone", 0x7FFDB2, 1] for k in range(255, 640, 5)]
    st += [[k, "read", "en", 0x1D50, 1] for k in range(255, 640, 5)]
    st += [[440, "read", "pb", 0x1FDE1, 2], [800, "read", "door", 0x1FB10, 2], [800, "read", "ladder0", 0x1052 + 16 * W31_DOOR[1] + W31_DOOR[0], 1],
           [800, "read", "ladder1", 0x1052 + 16 * (W31_DOOR[1] + 1) + W31_DOOR[0], 1],
           [810, "door", 0], [1600, "read", "focus", 0x7FFDE8, 1]]
    st += [[k, "read", "m", 0x1031, 1] for k in range(800, 1600, 20)]
    st += [[k, "read", "crash", W31_CRASH, 4] for k in range(400, 800, 2)]
    st += [[k, "readoam", "oam"] for k in range(400, 800, 2)]
    st += [[k, "read", "pages", 0x1D00, 16] for k in range(400, 800, 10)]
    st += [[k, "read", "vs", VOICE_WRAM, 18] for k in range(400, 800, 2)]
    st += [[k, "read", "death", W31_DEATH, 2] for k in range(255, 640, 2)]
    st += [[k, "readoam", "oam"] for k in range(255, 640, 2)]
    st += [[k, "read", "bob", 0x7FFDF0, 3] for k in range(0, 1000, 4)]
    st += [[200, "read", "flay", 0x0F61, 1], [200, "read", "rt", 0x7FFDBB, 1]]
    st += [[k, "read", "celeb", W31_CELEB, 5] for k in range(800, 1000, 4)]
    st += [[k, "read", "cmath", 0x0313, 2] for k in range(800, 1000, 4)]
    st += [[k, "read", "hdma", 0x033E, 1] for k in range(800, 1000, 4)]
    st += [[k, "readoam", "coam"] for k in range(830, 1000, 20)]
    st += [[k, "read", "etype", 0x16C2, 24] for k in range(700, 1000, 10)]
    st += [[k, "read", "edead", 0x15A2, 24] for k in range(700, 1000, 10)]
    # the rain (features/w3rain.py): on from the fade-in, round "STAGE 3-1" until the fight starts; cleared by the pause, on again after it
    ra = [[1, "invincible", 1], [1, "vramlate"], [500, "pad", 0, "start", 2], [580, "pad", 0, "start", 2]]
    ra += [[k, "read", "rn", W31_RAIN, 3] for k in range(0, 701, 2)]
    ra += [[k, "readvr", "lbl", 0x4000 + 32 * 9, 480] for k in range(500, 541)]
    ra += [[k, "read", "wpic", 0x1E107, 1] for k in range(400, 600, 2)]
    ra += [[k, "read", "fight", 0x0AEE, 1] for k in W31_RAIN_MAPS]
    ra += [[k, "readvr", "map", 0x4000, 1024] for k in W31_RAIN_MAPS]
    # the players in the water (features/w3water.py): P1 / P2 walk two cells and stop, P3 stands on a bomb
    wa = [[1, "invincible", 1], [1, "vramlate"]] + [[200, "cell", c, 0] for c in (0x12, 0x13, 0x1C, 0x1B)]
    wa += [[310, "pad", 0, "right", 40], [310, "pad", 1, "left", 40], [310, "pad", 2, "a", 3], [480, "pad", 0, "start", 2]]
    for k in range(300, 520, 2):
        wa += [[k, "read", "wd", 0x1E140, 12], [k, "read", "ns", 0x1E160, 4], [k, "read", "regs", 0x0300, 0x40]]
    wa += [[k, "readvr", "map", 0x3000, 1024] for k in (336, 470)]
    # its enemies (no bombs: none dies; the seats stand still): their cells and the map; the Fly over the soft blocks, never over a core
    fl = [[1, "invincible", 1]] + [[k, "read", n, a, c] for k in range(300, 1100, 8)
                                   for n, a, c in (("ex", 0x182A, 24), ("ey", 0x1872, 24), ("et", 0x16C2, 24), ("map", 0x1052, 208))]
    # the same enemies, a flame on the cell of all of them for 2 s
    ki = [[1, "invincible", 1], [300, "burn", 120]] + [[k, "read", n, a, c] for k in range(200, 500)
                                                       for n, a, c in (("et", 0x16C2, 24), ("fl", 0x15A2, 24), ("ws", 0x1F770, 24))]
    ju = [[1, "invincible", 1]] + [[k, "read", n, a, c] for k in range(200, 1100) for n, a, c in
                                   (("et", 0x16C2, 24), ("ws", 0x1F770, 24), ("cell", 0x16AA, 24), ("obj", 0x17FA, 24), ("h", 0x0680, 96),
                                    ("map", 0x1052, 208), ("sy", 0x1E110, 12), ("sn", 0x1E180, 12))]
    return [Scenario("w31", 1610, steps=st), Scenario("w31rain", 701, steps=ra), Scenario("w31water", 521, steps=wa),
            Scenario("w31fly", 1101, steps=fl), Scenario("w31kill", 501, steps=ki), Scenario("w31toad", 1101, steps=ju)]


def w31_enemies_eval(logs, res):
    """3-1's enemies = Unity's room 3: one each of Fly, Frog, Flower, BusterSlime, starting near the middle; each dies in a flame, the Frog
    only on the ground; its jumps: 90 frames, 2 cells, 32 pixels high, onto open cells only."""
    from sb6.features import sb1_enemies as E, world3
    want = sorted(E.KINDS[k]["type"] for *_, k in world3.ENEMIES[0x2B])
    l = logs.get("w31kill")
    if res.ok("3-1 enemies: scenario ran", bool(l), ""):
        v = {n: dict(l.values[n]) for n in ("et", "fl", "ws")}
        act = {a: v["et"][200][a] for a in range(5, 24) if v["et"][200][a]}
        res.ok("3-1 enemies: Fly, Frog, Flower, BusterSlime, one each", sorted(act.values()) == want, str(act))
        died = {a: next((k for k in range(300, 500) if v["fl"][k][a] & 0x80 or not v["et"][k][a]), None) for a in act}
        res.ok("3-1 enemies: a flame kills each of them", all(died.values()), str(died))
        toad = next((a for a, t in act.items() if t == E.KINDS["toad"]["type"]), 5)
        res.ok("3-1 Frog: no flame hurts it in the air", bool(died.get(toad)) and v["ws"][died[toad] - 1][toad] != 1, str(died))
    l = logs.get("w31toad")
    if not res.ok("3-1 Frog: scenario ran", bool(l), ""):
        return
    v = {n: dict(l.values[n]) for n in ("et", "ws", "cell", "obj", "h", "map", "sy", "sn")}
    a = next(a for a in range(5, 24) if v["et"][200][a] == E.KINDS["toad"]["type"])
    st = {k: v["ws"][k][a] for k in v["ws"]}
    jumps, joke = [], any(s == 2 for s in st.values())
    for k in range(201, 1000):
        if st[k] == 1 and st[k - 1] != 1:
            e = next((j for j in range(k, 1100) if st[j] != 1), None)
            if e:
                c0, c1 = v["cell"][k - 1][a], v["cell"][min(e + 2, 1099)][a]
                jumps.append((e - k, c0, c1, max(v["h"][j][v["obj"][j][a]] for j in range(k, e)), v["map"][k][c1]))
    res.ok("3-1 Frog: jumps of 90 frames, 2 cells, 32 pixels high, onto open cells; its joke between",
           len(jumps) >= 3 and joke and all(89 <= n <= 92 and abs(c1 - c0) in (2, 32) and h == 32 and not m & 0xB0
                                            for n, c0, c1, h, m in jumps), f"{jumps} joke {joke}")
    from sb6.features import w3water as W          # its 3 lowest lines under the water while it stands (w3water.asm toad)
    def lines(k):
        sy, sn = v["sy"][k], v["sn"][k]
        n = sy.index(0xFF) // 2 if 0xFF in sy[::2] else 0
        return sorted(sn[2 * i] - sy[2 * i] for i in range(n))
    calm = [k for k in range(300, 1099) if len({st[j] for j in range(k - 5, k + 1)} - {0, 2}) == 0]
    air = [k for k in range(300, 1099) if all(st[j] == 1 for j in range(k - 5, k + 1))]
    res.ok("3-1 Frog: its 3 lowest lines under the water on the ground, none in the air", bool(calm) and bool(air)
           and all(W.TOAD_LINES in lines(k) for k in calm) and not any(W.TOAD_LINES in lines(k) for k in air),
           f"ground {lines(calm[0]) if calm else None}, air {lines(air[0]) if air else None}")


def w31_fly_eval(l, res):
    """3-1's Fly (Unity's FlyMovimentController: a ghost's): over soft blocks, not walls, bombs or the cores."""
    from sb6.features import world3
    cores = {16 * y + x for (x, y), _ in world3.CORES}
    v = {n: dict(l.values.get(n, [])) for n in ("ex", "ey", "et", "map")}
    over, bad, seen = {}, [], set()
    for k, t in v["et"].items():
        for a in range(5, 24):
            if t[a] != 0x11:
                continue
            seen.add(a)
            c = (v["ex"][k][a] + 8 & 0xFF) >> 4 | v["ey"][k][a] + 8 & 0xF0
            if v["ex"][k][a] & 15 or v["ey"][k][a] & 15:          # (between two cells)
                c = c if abs((v["ex"][k][a] & 15) - 8) > 3 and abs((v["ey"][k][a] & 15) - 8) > 3 else None
            if c is None or c >= 208:
                continue
            m = v["map"][k][c]
            if m & 0x80 or c in cores:
                bad.append((k, a, hex(c), hex(m)))
            elif m & 0x30 == 0x30:
                over.setdefault(a, set()).add(c)
    res.ok("3-1 flies: over soft blocks", len(seen) == 1 and len(over) == 1, f"{len(seen)} flies, blocks crossed {[len(x) for x in over.values()]}")
    res.ok("3-1 flies: never over a wall or a core", not bad, str(bad[:4]))


def w31_water_eval(l, res):
    from sb6.features import w3water as W
    wd, ns, regs = (dict(l.values.get(n, [])) for n in ("wd", "ns", "regs"))
    live = [sum(b != 0xFF for b in wd[k]) for k in sorted(wd)]
    res.ok("3-1 water: walking seats leave wakes, all gone ~0.7 s after", max(live) >= 2 and live[(470 - 300) // 2] == 0,
           f"at once {max(live)}")
    maps = dict(l.values.get("map", []))
    n = {k: sum(W.TILE <= (m[2 * i] | m[2 * i + 1] << 8) & 0x3FF < W.TILE + W.TILES_MAX for i in range(1024)) for k, m in maps.items()}
    res.ok("3-1 water: the wakes are on BG1 under the sprites (no priority), then nothing of them", n.get(336, 0) > 0
           and n.get(470) == 0 and not any(m[2 * i + 1] & 0x20 for m in maps.values() for i in range(1024)
                                           if W.TILE <= (m[2 * i] | m[2 * i + 1] << 8) & 0x3FF < W.TILE + W.TILES_MAX), str(n))
    res.ok("3-1 water: every seat's legs under water, not on its bomb", sum(ns[304]) == 4 and tuple(ns[340]) == (1, 1, 0, 1),
           f"{ns[304].hex()} then {ns[340].hex()}")
    r = regs[304]
    res.ok("3-1 water: windows and color math as w3water sets them", (r[8], r[0x10], r[0x13], r[0x14]) == (0xAA, 0x10, 0x12, 0x42)
           and r[0x3E] & 0x40, r[:0x18].hex())
    late = [x for x in l.lines if x.startswith("DL ")]
    res.ok("3-1 water: no VRAM DMA on a visible line", not late, str(late[:3]))


W31_RAIN = 0x1FDFA                       # asm/w3stage.asm !RN (0 off, 2 on, 3 pause), !RF
W31_RAIN_MAPS = (100, 140, 180, 240, 300, 360, 400, 450, 480, 530, 560, 640, 680, 698)


def w31_rain_eval(l, res):
    from sb6.features import w3rain as R
    frames, _ = R.build()
    rn = dict(l.values.get("rn", []))
    on = [k for k, v in rn.items() if v[0] == 2]
    res.ok("3-1 rain: on already while STAGE 3-1 is shown", rn[50][0] == 2 and rn[300][0] == 2, f"on from {on[:1]}")
    fight = dict(l.values.get("fight", []))
    res.ok("3-1 rain: round the menu while paused, all over after", rn[560][0] == 5 and rn[640][0] == 2, f"{rn[560][0]} {rn[640][0]}")
    ripples = {a: set() for a in range(0x4000, 0x4400)}
    for _, rp in frames:
        for a, w, _ in rp:
            ripples[a].add(w)
    bad, seen, rain = [], 0, range(R.TILE, R.TILE + R.TILES_MAX)
    for k, m in l.values.get("map", []):
        got = {0x4000 + i: m[2 * i] | m[2 * i + 1] << 8 for i in range(32 * R.ROWS[0], 32 * R.ROWS[1])}
        cur = {}
        if rn[k][0] >= 2:                # the map words its frames leave there (over one loop up to this frame)
            n = (rn[k][1] | rn[k][2] << 8) // 10
            for t in range(R.LOOP + n):
                cur.update(dict(frames[t % R.LOOP][0]))
        mine = {a: w for a, w in got.items() if w & 0x3FF in rain}
        want = {a: w for a, w in cur.items() if w != R.BLANK}
        if rn[k][0] >= 3:                # (the pause: off its menu's panel)
            want = {a: w for a, w in want.items() if not R.zone(((a - 0x4000) % 32, (a - 0x4000) // 32))}
        if rn[k][0] == 2 and not fight[k][0] & 0x7F:         # (the start's text: whole, its words not the rain's)
            box = {0x4000 + 32 * r + c for c in R.TEXT[0] for r in R.TEXT[1]}
            want = {a: w for a, w in want.items() if a not in box}
            text = [got[0x4000 + 32 * 14 + c] & 0x3FF for c in range(11, 16)]
            if text != [0xA6, 0xA7, 0xA8, 0xA9, 0xAA]:
                bad.append((k, "text", [hex(t) for t in text]))
        bad += [(k, hex(a)) for a, w in mine.items() if w != want.get(a) and w not in ripples[a]]
        bad += [(k, hex(a)) for a in want if got[a] != want[a]]
        seen += len(mine)
    res.ok("3-1 rain: BG3 holds its frame's drops (and free cells' ripples), nothing left over, none on the paused menu",
           seen > 50 and not bad, f"{seen} tiles seen, wrong {bad[:6]}")
    # the menu whole in the NMI that first shows any of it (the rain and the water leave it its VBlank)
    lbl = {k: [v[2 * i] | v[2 * i + 1] << 8 for i in range(240)] for k, v in l.values.get("lbl", [])}
    strip = lambda m: [0 if w & 0x3FF in rain or w == R.BLANK or not w & 0x3FF else w for w in m]
    last = strip(lbl[540])
    half = [k for k, m in lbl.items() if any(strip(m)) and strip(m) != last]
    res.ok("3-1: the pause menu whole one frame after its first words, as on every stage", any(last) and len(half) <= 1, f"frames {half[:8]}")
    moved = [len({v[0] >> 3 for k, v in l.values.get("wpic", []) if a <= k < b}) for a, b in ((400, 498), (510, 578))]
    res.ok("3-1: the water moves on during the pause", min(moved) >= 6, f"pictures {moved}")
    late = [x for x in l.lines if x.startswith("DL ")]
    res.ok("3-1 rain: no VRAM DMA on a visible line", not late, str(late[:3]))


W31_CORE_AT = 800                        # w31fps: both cores burn under the 4 bombers' load


def w31_play_scenarios():
    """3-1 as it is played: w31fps = 4 seats walking and bombing without a rest (tools/coop4_check.py's load), the cores burnt on the
    way, so the opening and the crash sound play under it; w31wet = wakes and half sunk bodies with the pause opened over them."""
    ways = ("right", "left", "down", "up")
    st = [[1, "invincible", 1]]
    st += [[k, "pad", s, ways[(k // 50 + s) % 4], 49] for k in range(260, 1560, 50) for s in range(4)]
    st += [[k, "pad", s, "a", 3] for k in range(300, 1560, 60) for s in range(4)]
    st += [[W31_CORE_AT, "blast", 0, W31_CORES[0]], [W31_CORE_AT + 2, "blast", 2, W31_CORES[1]]]
    st += [[W31_CORE_AT + d, "blast", s, W31_CORES[c]] for d, s, c in    # (again, if not: a seat whose bombs are all out drops none)
           ((100, 0, 1), (160, 0, 0), (190, 1, 0), (215, 3, 0), (240, 2, 1), (265, 1, 0))]
    st += [[k, "read", "vs", VOICE_WRAM, 18] for k in range(300, 1560, 2)]
    st += [[k, "read", "gone", 0x7FFDB2, 1] for k in range(300, 1560, 10)]
    we = [[1, "invincible", 1], [1, "vramlate"]]
    we += [[200, "cell", c, 0] for c in (0x12, 0x13, 0x14, 0x1C, 0x1B, 0x1A, 0xB2, 0xB3, 0xB4, 0xBC, 0xBB, 0xBA)]
    for k in range(310, 470, 40):                                   # there and back again, over their own wakes
        for s, (a, b) in enumerate((("right", "left"), ("left", "right")) * 2):
            we.append([k, "pad", s, b if (k - 310) // 40 % 2 else a, 36])
    for s, a in enumerate(("right", "left") * 2):
        we += [[474, "pad", s, a, 32]]                              # (a wake starts as its seat leaves the cell: some frames before the pause)
    we += [[500, "pad", 0, "start", 2], [498, "dmalog", 499, 512], [560, "pad", 0, "start", 2]]
    for k in range(300, 640):
        we += [[k, "read", n, a, c] for n, a, c in (("wd", 0x1E140, 12), ("wc", 0x1E164, 12), ("x", 0x182A, 4), ("y", 0x1872, 4),
                                                    ("paused", 0x1D1D, 1))]
    we += [[k, "read", "regs", 0x0300, 0x40] for k in (440, 530, 555, 620)]
    we += [[k, "read", "hdma", 0x0AEA, 1] for k in (440, 530, 555, 620)]
    return [Scenario("w31fps", 1560, steps=st), Scenario("w31wet", 641, steps=we)]


def w31_play_eval(logs, boot, tag):
    res = Result()
    from sb6.features import voice_sfx, w3water as W
    l = logs.get("w31fps")
    if res.ok("3-1 at 4 players: scenario ran", bool(l), ""):
        fps = [(k, r) for k, r in l.fps if k >= 360]
        res.ok("3-1 at 4 players: >= 50 fps in every second, the room's opening and its crash sound too",
               len(fps) >= 16 and min(r for _, r in fps) >= 50, f"worst {min(r for _, r in fps)} at {min(fps, key=lambda f: f[1])[0]}")
        res.ok("3-1 at 4 players: both cores burnt meanwhile", any(v[0] == 3 for _, v in l.values.get("gone", [])), "")
        vs = l.values.get("vs", [])
        sent = lambda v: v[3] | v[4] << 8
        ready = [v for k, v in vs if W31_CORE_AT - 60 <= k < W31_CORE_AT]
        n = len(voice_sfx.gate(os.path.join(os.path.dirname(engine.ROM), "..", "assets", "sound"), 0x2B)) // 9 & ~1
        res.ok("3-1: the crash sound waits whole in the voice ring before the cores burn (asm/game_sfx.asm vs_room)",
               bool(ready) and all(v[2] == voice_sfx.GATE_CLIP and sent(v) == n for v in ready),
               f"clip, blocks {sorted({(v[2], sent(v)) for v in ready})}, {n} wanted")
        play = [v for k, v in vs if k > W31_CORE_AT and v[2] == voice_sfx.GATE_CLIP and v[7] == 1]
        res.ok("3-1: it plays with nothing sent meanwhile (streamed, it cost a third of every frame)",
               len(play) > 10 and {sent(v) for v in play} == {n}, f"{len(play)} reads, blocks {sorted({sent(v) for v in play})}")
    l = logs.get("w31wet")
    if not res.ok("3-1 wet: scenario ran", bool(l), ""):
        return res
    v = {n: dict(l.values.get(n, [])) for n in ("wd", "wc", "x", "y", "regs", "hdma", "paused")}
    live = lambda k: [i for i in range(W.WAKES) if v["wd"][k][i] < len(W.STEPS) - 1]
    over, worst = {}, 0                    # (wake, seat) -> passes in a row the body covers more than its edge
    for k in sorted(v["wd"]):
        now = {}
        for i in live(k):
            c = v["wc"][k][i]
            for s in range(4):
                dx, dy = abs(v["x"][k][s] - 16 * (c & 15)), abs(v["y"][k][s] - (c & 0xF0))
                if dx < 16 and dy < 16:
                    now[(i, s)] = over.get((i, s), 0) + 1
                    worst = max(worst, now[(i, s)])
        over = now
    seen = sum(bool(live(k)) for k in v["wd"])
    res.ok("3-1 wet: wakes on the water, none left under a seat's body (gone within 8 frames)", seen > 100 and worst <= 8,
           f"{seen} frames with wakes, {worst} in a row under a body")
    on = lambda k: (v["regs"][k][8], v["regs"][k][0x10], v["regs"][k][0x14]) == (0xAA, 0x10, 0x42) and v["regs"][k][0x3E] & 0x40
    res.ok("3-1 wet: the bodies' windows before the pause and after it, the panel's alone (HDMA 7) during it",
           on(440) and on(620) and all(v["paused"][k][0] == 1 and v["hdma"][k][0] & 0xC0 == 0x80 and v["regs"][k][0x14] == 0x60
                                       for k in (530, 555)), " ".join(f"{k}:{v['regs'][k][:0x18].hex()}" for k in (440, 530, 620)))
    hold = {v["wd"][k] for k in range(515, 558)}
    res.ok("3-1 wet: the wakes hold during the pause", len(hold) == 1 and bool(live(530)), f"{len(hold)} states")
    dm = [tuple(map(int, x.split()[1:3])) for x in l.lines if x.startswith("DM ")]
    last = max((ln for _, ln in dm), default=0)
    res.ok("3-1 wet: the pause's first NMIs end inside the VBlank (last DMA by line 259: past it the panel's HDMA starts wild)",
           len(dm) > 20 and all(ln >= 225 for _, ln in dm) and last <= 259, f"{len(dm)} DMAs, lines {min((ln for _, ln in dm), default=0)}-{last}")
    late = [x for x in l.lines if x.startswith("DL ")]
    res.ok("3-1 wet: no VRAM DMA on a visible line", not late, str(late[:3]))
    return res


def w31_eval(logs, boot, tag):
    res = Result()
    l = logs.get("w31")
    if not l:
        res.ok("3-1: scenario ran", False, "")
        return res
    if logs.get("w31fly"):
        w31_fly_eval(logs["w31fly"], res)
    else:
        res.ok("3-1 flies: scenario ran", False, "")
    w31_enemies_eval(logs, res)
    if logs.get("w31water"):
        w31_water_eval(logs["w31water"], res)
    else:
        res.ok("3-1 water: scenario ran", False, "")
    if logs.get("w31rain"):
        w31_rain_eval(logs["w31rain"], res)
    else:
        res.ok("3-1 rain: scenario ran", False, "")
    g0, e0 = l.value("gone0"), l.value("en0")
    res.ok("3-1: its cores stand at the start, enemies alive", g0 == b"\x00" and e0 and e0[0] > 0,
           f"{g0.hex() if g0 else ''} {e0.hex() if e0 else ''}")
    gone = [v[0] for _, v in l.values.get("gone", [])]
    res.ok("3-1: both cores burnt (bits 0, 1)", 3 in gone, str(sorted(set(gone))))
    en = [v[0] for _, v in l.values.get("en", [])]
    res.ok("3-1: then the stage is clear ($1D50 = 0) though enemies are alive", 0 in en, str(sorted(set(en))))
    d = l.value("door")
    res.ok(f"3-1: the door is cell {W31_DOOR}", d == bytes(W31_DOOR), d.hex() if d else "")
    lad = (l.value("ladder0") or b"?") + (l.value("ladder1") or b"?")
    res.ok("3-1: the pedestal's ladder is floor (cells (7, 5), (7, 6))", lad == b"\x00\x00", lad.hex())
    modes = [v[0] for _, v in l.values.get("m", [])]
    res.ok(f"3-1: its door leads to the World 3 Hall (${W3_HALL:02X})", W3_HALL in modes, str(sorted(set(modes))))
    f = l.value("focus")
    res.ok("3-1: the Hall has 3-1 chosen", f == bytes([W3_FIRST]), f.hex() if f else "")
    # a core's death = an enemy's (world3.puff_data): SB5's death puff from the static bomb sheet in OAM slots 120-123 (2 a
    # core) while it plays, hidden after, and SB1's enemy death sound
    from sb6.features import world3 as W3
    de = l.values.get("death", [])
    oam = {k: v for k, v in l.values.get("oam", [])}
    tops = [max((v[c] for _, v in de), default=0) for c in (0, 1)]
    on_k = [k for k, v in de if v[0] or v[1]]
    res.ok("3-1 cores: each one's death puff plays to its end", min(tops) >= 38 and de and de[-1][1] == b"\0\0",
           f"frames {tops}, last {de[-1][1].hex() if de else ''}")

    def dshown(k):
        o = oam.get(k)
        return [o[4 * s + 2] | (o[4 * s + 3] & 1) << 8 for s in range(W31_DSLOT, W31_DSLOT + 4) if o[4 * s + 1] < 0xE0] \
            if o else None
    vis = [dshown(k) for k in oam if on_k and on_k[0] + 2 < k < on_k[-1] - 2]
    gone = [dshown(k) for k in oam if on_k and k > on_k[-1] + 4]
    tiles = {t for v in vis if v for t in v}
    pb = int.from_bytes(l.value("pb") or b"\0\0", "little")
    res.ok("3-1 cores: the puff's pieces (an enemy's: sheet $23 where the stage has it: asm/w3stage.asm pbase) in OAM slots 120-123 while it plays, hidden after",
           bool(vis) and all(vis) and tiles <= {t + pb & 0x1FF for t in range(0xFB, 0x10C)} and bool(gone) and not any(gone),
           f"tiles {sorted(hex(t) for t in tiles)}, after {gone[:1]} (on {on_k[:1]}-{on_k[-1:]})")
    snd = [k for k, c in l.cmds if c == SFX["enemy"]] + [k for k, c in l.gsfx if c == SFX["enemy"]]
    res.ok("3-1 cores: SB1's enemy death sound when a core goes", on_k and any(on_k[0] - 4 <= k <= on_k[-1] for k in snd),
           f"sound at {snd[:4]}, puff {on_k[:1]}")
    # the roof on BG1 once the screen lights up, the flames on the BG2 field under it ($0F61 = 2); the Bubble Chip bobs
    # (w3s_bob: its picture changes, all columns sent), with its bubble until the room opens, without it after
    res.ok("3-1: roof drawn, flames on the field's layer under it", l.value("rt") == b"\xff" and l.value("flay") == b"\x02",
           f"{l.value('rt')} {l.value('flay')}")
    bob = l.values.get("bob", [])
    opened = [k for k, v in l.values.get("crash", []) if v[0]]
    before = {v[0] for k, v in bob if 100 < k < (opened[0] if opened else 400)}
    after_ = {v[0] for k, v in bob if opened and opened[0] + 20 < k < 810}
    gone_ = [v for k, v in bob if k > 830]
    res.ok("3-1: the Bubble Chip bobs (5 heights) with its bubble, then without it once the room opens",
           before == {0, 1, 2, 3, 4} and after_ == {0x80, 0x81, 0x82, 0x83, 0x84},
           f"before {sorted(before)}, after {sorted(after_)}")
    res.ok("3-1: the Bubble Chip gone (blank columns, all sent) once a seat is on the exit",
           bool(gone_) and all(v[0] == 0x40 and v[1] >= 5 for v in gone_), f"{gone_[:2]}")
    # Unity's World3EndStagePortalEnemyCleanup (asm/world1.asm knight_hit): the enemies still alive die once a seat is on
    # the exit (actors 5-$17 with a type: $15A2 bit 7 = dead)
    ty, dd = dict(l.values.get("etype", [])), dict(l.values.get("edead", []))
    def alive(k):
        return [a for a in range(5, 24) if ty[k][a] and not dd[k][a] & 0x80] if k in ty and k in dd else None
    from sb6.features import sb1_enemies as EN        # (the Frog in the air: as it lands, 90 frames at most)
    walk = lambda k: [a for a in alive(k) or [] if ty[k][a] != EN.KINDS["toad"]["type"]]
    res.ok("3-1 exit: the enemies still alive die once a seat is on the exit (Unity's EnemyCleanup)",
           bool(alive(800)) and all(walk(k) == [] for k in ty if k >= 840) and all(alive(k) == [] for k in ty if k >= 910),
           f"800: {alive(800)}, 840: {alive(840)}, 910: {alive(910)}")
    # the first clear's celebration (w3celeb): forward round the chip once a seat is on the exit, its 141 frames: color
    # math on (window 1, HDMA 7) and the stars in slots 112-121 meanwhile, everything given back after
    from sb6.features import w3celeb as WC
    ce = l.values.get("celeb", [])
    cm, hd = dict(l.values.get("cmath", [])), dict(l.values.get("hdma", []))
    on = [k for k, v in ce if v[0] == 1]
    top = max((v[2] for _, v in ce if v[0]), default=0)
    res.ok(f"3-1 exit: the celebration plays forward round the chip ({WC.FRAMES} frames) once a seat is on the exit",
           bool(on) and all(v[1] == 0 and v[3] == W3.CHIP_Y for _, v in ce if v[0]) and top >= WC.FRAMES - 6
           and ce[-1][1][0] == 0, f"on {on[:1]}-{on[-1:]}, frames {top}")
    mid = [k for k in on[2:-2]]
    res.ok("3-1 exit: its triangles = color math in window 1 (HDMA 7) while it plays, off after",
           bool(mid) and all(cm[k][1] == 0x33 and hd[k][0] & 0x80 for k in mid if k in cm)
           and all(cm[k][1] == 0 and not hd[k][0] & 0x80 for k in cm if on and k > on[-1] + 8),
           f"{sorted(set(cm[k].hex() for k in mid if k in cm))}")
    coam = {k: v for k, v in l.values.get("coam", [])}
    st_on = [sum(1 for s in range(WC.SLOT, WC.SLOT + 10) if v[4 * s + 1] < 0xE0) for k, v in coam.items()
             if on and on[0] + 10 < k < on[-1] - 30]
    st_off = [sum(1 for s in range(WC.SLOT, WC.SLOT + 10) if v[4 * s + 1] < 0xE0) for k, v in coam.items()
              if on and k > on[-1] + 8]
    res.ok("3-1 exit: its stars in OAM slots 112-121, hidden after", bool(st_on) and max(st_on) >= 7 and bool(st_off)
           and max(st_off) == 0, f"{st_on} / {st_off}")
    # the Bubble Chip's crash (world3.crash_data): a free OBJ page while it runs, given back; the ring of 6 pieces,
    # then 8 thrown ones, in its slots; clip 5 (the crash sound) loaded and played
    from sb6.features import world3 as W3
    cr = l.values.get("crash", [])
    on = [(k, v) for k, v in cr if v[0] == 1]
    frames = max((v[2] | v[3] << 8 for _, v in on), default=0)
    total = W3.CRASH_HOLD + W3.CRASH_BLINK + W3.CRASH_FLY + W3.CRASH_BOUNCE + W3.CRASH_BLINK
    res.ok(f"3-1 crash: runs its {total} frames, then off", bool(on) and frames >= total - 2 and cr[-1][1][0] == 0,
           f"on {on[0][0] if on else None}-{on[-1][0] if on else None}, frames {frames}")
    page = on[0][1][1] if on else None
    pg = {k: v for k, v in l.values.get("pages", [])}
    held = [v[page] for k, v in pg.items() if page is not None and on and on[0][0] + 4 < k < on[-1][0] - 4]
    back = [v[page] for k, v in pg.items() if page is not None and on and k > on[-1][0] + 4]
    res.ok("3-1 crash: its OBJ page held ($7E) while it runs and free ($FF) after", bool(held) and set(held) == {0x7E}
           and bool(back) and back[0] == 0xFF, f"page {page}: {sorted(set(held))} / {back[:1]}")
    oam = {k: v for k, v in l.values.get("oam", [])}

    def shown(k):
        o = oam.get(k)
        return sum(1 for s in range(W31_SLOT, W31_SLOT + 8) if o and o[4 * s + 1] < 0xE0) if o else -1
    t0 = on[0][0] if on else 0
    t1 = t0 + W3.CRASH_HOLD + W3.CRASH_BLINK
    ring = [shown(k) for k in sorted(oam) if t0 + 4 <= k < t0 + W3.CRASH_HOLD - 4]
    fly = [shown(k) for k in sorted(oam) if t1 + 4 <= k < t1 + 40]
    res.ok(f"3-1 crash: {W3.CRASH_RING} pieces around the chip, then up to {W3.CRASH_N} thrown",
           bool(ring) and set(ring) == {W3.CRASH_RING} and bool(fly) and max(fly) == W3.CRASH_N,
           f"ring {sorted(set(ring))}, thrown {sorted(set(fly))}")
    clip = [v[2] for k, v in l.values.get("vs", []) if on and k > t0]
    playing = [k for k, v in l.values.get("vs", []) if on and k > t0 + W3.CRASH_HOLD and v[2] == 5 and v[7] == 1]
    res.ok("3-1 crash: clip 5 (Unity's bubble crash) in the ring, played when the pieces fly",
           5 in clip and bool(playing) and abs(playing[0] - (t0 + W3.CRASH_HOLD + W3.CRASH_BLINK)) <= 12,
           f"clips {sorted(set(clip))}, plays from {playing[:1]}")
    return res


# 3-2 (features/world3.py SECOND, asm/w3stage.asm's second copy): 3-1's rules on Unity's Stage_3-2 room 1; its mine cart (SB5's
# Battle stage 8 task on our rails: A (12, 7) -> out of the bottom -> in at the top -> over the lava -> B (10, 11) and back), its
# heat (HDMA 3 / 4: BG scrolls of lines 26-223), its enemies (SB6 Unity's Rockun / Grein / Gashin)
W32_STAGE = 0x2C
W32_CORES = (0x3D, 0x61)                 # the cores' cells (world3.CORES32)
W32_DOOR = (4, 3)
W32_A, W32_B, W32_OFF_A, W32_OFF_B = (12, 7), (10, 11), (13, 7), (11, 11)
W32_HEAT = 0x1E109                       # asm/w3stage.asm !HC, !HT (word)


def w32_scenarios():
    n = 1610
    st = [[k, "poke", p + a, v] for k in range(240, 720) for a in (7, 8) for p, v in ((0x7FF770, 1), (0x7FEA4E, 0))]     # (the Gashins kept
    # eating: else they eat these bombs)
    st += [[1, "invincible", 1], [260, "blast", 0, W32_CORES[0]], [262, "blast", 2, W32_CORES[1]], [460, "blast", 0, W32_CORES[1]],
          [480, "blast", 0, W32_CORES[0]], [250, "read", "gone0", 0x7FFDB2, 1], [250, "read", "en0", 0x1D50, 1]]
    st += [[k, "read", nm, a, c] for k in range(255, 700, 5) for nm, a, c in (("gone", 0x7FFDB2, 1), ("en", 0x1D50, 1))]
    st += [[k, "read", "tops", 0x1052 + 16 * r + c, 1] for k in range(60, 250, 5) for c, r in ((13, 2), (1, 5))]
    st += [[860, "read", "ladder", 0x1052 + 16 * W32_DOOR[1] + W32_DOOR[0], 17], [860, "read", "door", 0x1FB10, 2],
           [870, "door", 0], [n - 10, "read", "focus", 0x7FFDE8, 1]]
    st += [[k, "read", "m", 0x1031, 1] for k in range(860, n, 20)]
    st += [[k, "read", nm, a, c] for k in range(400, 860, 2) for nm, a, c in (("crash", W31_CRASH, 4), ("vs", VOICE_WRAM, 18))]
    st += [[k, "readoam", "oam"] for k in range(400, 860, 4)] + [[k, "read", "pages", 0x1D00, 16] for k in range(400, 860, 10)]
    st += [[k, "read", nm, a, c] for k in range(860, 1080, 4) for nm, a, c in (("celeb", W31_CELEB, 5), ("cmath", 0x0313, 2), ("bob", 0x7FFDF0, 3))]
    st += [[k, "read", nm, a, 24] for k in range(850, 1060, 10) for nm, a in (("etype", 0x16C2), ("edead", 0x15A2))]
    # the cart: P1 put on station A, then on B once it got there; nobody else near the rails
    ca = [[1, "invincible", 1]] + [[k, "place", s, *c] for k in (300,) for s, c in ((1, (9, 5)), (2, (3, 7)), (3, (9, 9)))]
    ca += [[250, "read", "rails", 0x1BB2, 256], [250, "read", "map0", 0x1052, 208], [320, "place", 0, *W32_A], [900, "place", 0, *W32_B]]
    ca += [[k, "read", nm, a, c] for k in range(300, 1400) for nm, a, c in
           (("obj", 0x17FA, 1), ("cell", 0x16AA, 1), ("ox", 0x055F, 96), ("oy", 0x05BF, 96), ("oh", 0x0680, 96), ("gone", 0x7FFDB2, 1))]
    ca += [[k, "read", "map", 0x1052, 208] for k in range(300, 1400, 20)]
    # the volcanoes' flame leaps (asm/w3stage.asm w3s_leap: frame + 1, which and its way)
    lp = [[1, "invincible", 1]] + [[k, "read", nm, a, c] for k in range(250, 1600, 3) for nm, a, c in (("leap", 0x7FE112, 2), ("obj", 0x7FE116, 1), ("lfree", 0x57, 1))]
    lp += [[k, "readoam", "oam"] for k in range(250, 1600, 3)]
    # the heat: its table steps in play and in the pause, the HUD's lines never moved; the rest of the screen's HDMA kept
    he = [[1, "invincible", 1], [500, "pad", 0, "start", 2], [600, "pad", 0, "start", 2]]
    he += [[k, "read", nm, a, c] for k in range(300, 700) for nm, a, c in (("ht", W32_HEAT, 3), ("rn", W31_RAIN, 1), ("paused", 0x1D1D, 1))]
    he += [[k, "readio", f"dma{ch}", 0x4300 + 16 * ch, 10] for k in range(300, 700, 2) for ch in (3, 4)]
    # the enemies (their first ability ~7-8 s after the start), nobody bombing; then a Gashin next to bombs
    en = [[1, "invincible", 1]] + [[200, "cell", 16 * r + c, 0] for r in range(5, 10) for c in range(3, 8) if r % 2 or c % 2]
    en += [[k, "read", nm, a, c] for k in range(200, 1500, 4) for nm, a, c in (("copies", 0x7FE120, 32), ("pages", 0x1D00, 16), ("cell", 0x16AA, 24))]
    # a Grein's copies against a seat: P1 put on one's cell (its start shield over); P2-P4 stay
    # (the Grein is the first enemy, actor 5: its ability begun by hand, one copy on P1's start cell)
    c0 = 16 * 5 + 3
    cp = [[420, "poke", a, v] for a, v in ((0x7FF775, 1), (0x7FE121, 1), (0x7FE122, 20), (0x7FE123, 5), (0x7FE124, 15), (0x7FE130, c0),
                                           (0x7FE138, 0), (0x7FE120, 2))]
    cp += [[k, "read", nm, a, c] for k in range(400, 480, 2) for nm, a, c in (("copies", 0x7FE120, 32), ("cell", 0x16AA, 24), ("fl", 0x15A2, 24))]
    en += [[k, "read", nm, a, c] for k in range(200, 1500, 4) for nm, a, c in
           (("t", 0x16C2, 24), ("fl", 0x15A2, 24), ("x", 0x182A, 24), ("y", 0x1872, 24), ("wspd", 0x1F770, 24), ("map", 0x1052, 208))]
    # the Gashin of (1, 8) shut in (1, 7)-(1, 9), P1's bomb put on (1, 7)
    ga = [[1, "invincible", 1]] + [[k, "cell", 16 * r + 1, v] for k in range(40, 250, 15)
                                    for r, v in ((6, 0x80), (7, 0), (8, 0), (9, 0), (10, 0x80))]
    # Drop before the earliest arrival. A bomb placed under Gashin is eaten
    # within one tick and never appears in a frame-end capture.
    ga += [[264, "place", 8, 1, 9], [270, "place", 0, 1, 7], [272, "pad", 0, "a", 3], [278, "place", 0, 3, 5]]
    ga += [[k, "read", nm, a, c] for k in range(272, 470) for nm, a, c in
           (("t", 0x16C2, 24), ("x", 0x182A, 24), ("y", 0x1872, 24), ("wspd", 0x1F770, 24), ("bomb", 0x1052 + 0x71, 1), ("obj", 0x17FA, 24), ("map", 0x049F, 0x60))]
    return [Scenario("w32", n, steps=st), Scenario("w32cart", 1400, steps=ca), Scenario("w32heat", 700, steps=he),
            Scenario("w32en", 1500, steps=en), Scenario("w32copy", 480, steps=cp, invincible=False),
            Scenario("w32leap", 1600, steps=lp), Scenario("w32gas", 480, steps=ga)]


def room3_scenarios(stage):
    """3-3 on (features/world3.py ROOM3): its cores burnt -> the room opens (crash, ladder), its door -> the World 3 Hall."""
    from sb6.features import world3 as W3
    sp = W3.SPECS[stage]
    cores = [16 * c[1] + c[0] for c, _ in sp["cores"]]
    door = sp["door"]
    n = 1610
    st = [[1, "invincible", 1], [260, "blast", 0, cores[0]], [262, "blast", 2, cores[1]], [460, "blast", 0, cores[1]],
          [480, "blast", 0, cores[0]], [250, "read", "gone0", 0x7FFDB2, 1], [250, "read", "en0", 0x1D50, 1]]
    st += [[k, "read", nm, a, c] for k in range(255, 700, 5) for nm, a, c in (("gone", 0x7FFDB2, 1), ("en", 0x1D50, 1))]
    st += [[k, "read", "tops", 0x1052 + 16 * t[1] + t[0], 1] for k in range(60, 250, 5) for _, t in sp["cores"]]
    st += [[860, "read", "ladder", 0x1052 + 16 * door[1] + door[0], 17], [860, "read", "door", 0x1FB10, 2],
           [870, "door", 0], [n - 10, "read", "focus", 0x7FFDE8, 1]]
    st += [[k, "read", "m", 0x1031, 1] for k in range(860, n, 20)]
    st += [[k, "read", nm, a, c] for k in range(400, 860, 2) for nm, a, c in (("crash", W31_CRASH, 4), ("vs", VOICE_WRAM, 18))]
    st += [[k, "readoam", "oam"] for k in range(400, 860, 4)] + [[k, "read", "pages", 0x1D00, 16] for k in range(400, 860, 10)]
    st += [[k, "read", nm, a, c] for k in range(860, 1080, 4) for nm, a, c in (("celeb", W31_CELEB, 5), ("cmath", 0x0313, 2), ("bob", 0x7FFDF0, 3))]
    st += [[k, "read", nm, a, 24] for k in range(850, 1060, 10) for nm, a in (("etype", 0x16C2), ("edead", 0x15A2))]
    if stage == 0x30:
        st += [[235, "read", "factory", 0x16C2 + 5, 4]]
        # (its lightning starts 10-18 s in: `belt_eval`)
    st.append([580, "aramsave", "bubble"])
    return [Scenario(f"w3r{stage:02X}", n, steps=st)]


def room3_eval(stage):
    def ev(logs, boot, tag):
        from sb6.features import w3celeb as WC, world3 as W3
        res = Result()
        nm = STAGES[stage]
        sp = W3.SPECS[stage]
        l = logs.get(f"w3r{stage:02X}")
        if not res.ok(f"{nm}: scenario ran", bool(l), ""):
            return res
        V = l.values
        if stage == 0x30:
            enemies = l.value("factory")
            res.ok("3-6: Unity's cast (MechaBomb, Gurun, Machinda, Dash)", bool(enemies) and set(enemies) == {0x5B, 0x5C, 0x5D, 0x5E},
                   str(enemies))
        res.ok(f"{nm}: its cores stand at the start, its enemies alive", l.value("gone0") == b"\x00" and bool(l.value("en0")) and l.value("en0")[0] > 0, "")
        tops = [v for _, v in V.get("tops", [])]
        res.ok(f"{nm}: no soft block over the top of a core (the cell above it)", len(tops) > 50 and not any(t[0] & 0x30 == 0x30 for t in tops), f"{len(tops)} reads")
        res.ok(f"{nm}: both cores burnt (bits 0, 1), the stage clear then though enemies are alive",
               any(v[0] == 3 for _, v in V.get("gone", [])) and any(v[0] == 0 for _, v in V.get("en", [])), "")
        lad = l.value("ladder")
        res.ok(f"{nm}: the pedestal's ladder is floor, its door cell {sp['door']}", bool(lad) and lad[0] == 0 and lad[16] == 0
               and l.value("door") == bytes(sp["door"]), f"{lad.hex() if lad else ''} {l.value('door')}")
        res.ok(f"{nm}: its door leads to the World 3 Hall, {nm} chosen there", any(v[0] == W3_HALL for _, v in V.get("m", []))
               and l.value("focus") == bytes([stage]), f"focus {l.value('focus')}")
        cr = V.get("crash", [])
        on = [(k, v) for k, v in cr if v[0] == 1]
        total = W3.CRASH_HOLD + W3.CRASH_BLINK + W3.CRASH_FLY + W3.CRASH_BOUNCE + W3.CRASH_BLINK
        frames = max((v[2] | v[3] << 8 for _, v in on), default=0)
        res.ok(f"{nm} crash: the Bubble Chip's pieces run their {total} frames, then off", bool(on) and frames >= total - 2 and cr[-1][1][0] == 0,
               f"{on[:1]} frames {frames}")
        t0 = on[0][0] if on else 0
        from sb6.features import voice_sfx as VS
        sounds = os.path.join(os.path.dirname(engine.ROM), "..", "assets", "sound")
        reference = VS.gate(sounds, 0x2B)
        plan = voice_plan(stage)
        with open(os.path.join(engine.OUT, f"{tag}.log_{l.name}_bubble.bin"), "rb") as dump:
            dump.seek(plan["ring"])
            actual = dump.read(len(reference))
        res.ok(f"{nm}: SPC sample matches 3-1 bubble BRR and gain",
               actual == VS.ring_image(reference, plan["nr"]))
        playing = [(k, v) for k, v in V.get("vs", []) if v[2] == VS.GATE_CLIP and v[7] == 1]
        launch = t0 + W3.CRASH_HOLD + W3.CRASH_BLINK
        res.ok(f"{nm}: bubble sound starts when pieces fly",
               bool(playing) and abs(playing[0][0] - launch) <= 12,
               f"expected near {launch}, got {[k for k,_ in playing[:1]]}")
        blocks = {v[3] | v[4] << 8 for _,v in playing}
        res.ok(f"{nm}: complete bubble sample in the ring", len(playing) > 10 and
               blocks == {(len(reference) // 9) & ~1}, f"{len(playing)} reads, blocks {blocks}")
        oam = dict(V.get("oam", []))
        shown = [sum(1 for s_ in range(W31_SLOT, W31_SLOT + 8) if o[4 * s_ + 1] < 0xE0) for k, o in oam.items()
                 if on and t0 + 4 <= k < t0 + W3.CRASH_HOLD - 4]
        res.ok(f"{nm} crash: {W3.CRASH_RING} pieces round the chip", bool(shown) and set(shown) == {W3.CRASH_RING}, f"{set(shown)}")
        ce = V.get("celeb", [])
        top = max((v[2] for _, v in ce if v[0]), default=0)
        res.ok(f"{nm} exit: the first clear's celebration plays round the chip, its color math off after",
               top >= WC.FRAMES - 6 and ce[-1][1][0] == 0 and V["cmath"][-1][1][1] == 0, f"frames {top}")
        res.ok(f"{nm} exit: the Bubble Chip gone once a seat is on the exit", all(v[0] == 0x40 for k, v in V.get("bob", []) if k > 890), "")
        ty, dd = dict(V.get("etype", [])), dict(V.get("edead", []))
        alive = lambda k: [a for a in range(5, 24) if ty[k][a] and not dd[k][a] & 0x80]
        res.ok(f"{nm} exit: the enemies still alive die (Unity's EnemyCleanup)", bool(alive(860)) and not alive(920), f"{alive(860)} / {alive(920)}")
        return res
    return ev


W3E, W3E_WSPD = 0x1E500, 0x1F770        # asm/w3defs.asm: !EB (kinds of shots at +$180), the enemies' part


def w3_enemy_fx(stage):
    """3 seats: with 4 the Fishman and the Faroh are left out (asm/coop.asm e4_spawn)."""
    return Fixture(f"s{stage:02X}_3p", stage=stage, players=3, picks=FX_A.picks[:3], ready=310)


def w3_enemy_scenarios(stage):
    """The enemies of 3-3 to 3-6 left alone to their abilities (asm/w3en.asm, asm/w3fx.asm): standing seats, then, for those
    that answer bombs, seats walking and bombing."""
    ways = ("right", "left", "down", "up")

    def reads(a, b):
        return [[k, "read", nm, ad, c] for k in range(a, b, 4) for nm, ad, c in (
            ("t", 0x16C2, 24), ("x", 0x182A, 24), ("y", 0x1872, 24), ("st", 0x15A2, 24), ("wspd", W3E_WSPD, 24), ("obj", 0x17FA, 24),
            ("map", 0x049F, 0x60), ("fk", W3E + 0x180, 16), ("cells", 0x1052, 0xC0), ("face", 0x1632, 24), ("way", 0x1E530, 24))]
    out = [Scenario(f"w3e{stage:02X}", 1400, steps=[[1, "invincible", 1]] + reads(200, 1390))]
    if stage in (0x2D, 0x2E, 0x2F):
        st = [[1, "invincible", 1]] + reads(200, 1090)
        st += [[k, "pad", s, ways[(k // 50 + s) % 4], 49] for k in range(260, 1080, 50) for s in range(4)]
        st += [[k, "pad", s, "a", 3] for k in range(300, 1080, 60) for s in range(4)]
        out.append(Scenario(f"w3b{stage:02X}", 1100, steps=st))
    if stage in (0x2D, 0x2F):           # seats at the ends of two open lanes: what aims at a player does; 3-3: bombs in the Goga's column
        seats = ((5, 5), (13, 7), (1, 11), (13, 11)) if stage == 0x2D else ((3, 7), (13, 7), (1, 9), (13, 9))
        lanes = [(c, y) for y in ((7, 11) if stage == 0x2D else (7, 9)) for c in range(5 if stage == 0x2D and y == 7 else 1, 14)]
        lanes += [(5, y) for y in range(1, 12)] if stage == 0x2D else []
        st = [[1, "invincible", 1]] + [[2, "cell", 16 * y + c, 0] for c, y in lanes]
        st += [[k, "place", s, x, y] for k in range(10, 980, 20) for s, (x, y) in enumerate(seats)]
        st += [[k, "pad", 0, "a", 3] for k in range(200, 900, 40)] if stage == 0x2D else []
        out.append(Scenario(f"w3a{stage:02X}", 1000, steps=sorted(st + reads(200, 990), key=lambda q: q[0])))
    if stage in (0x2E, 0x2F):           # P1's bombs in every open row in turn, the seats gone from it: Sandi / the Pengo meet one
        st = [[1, "invincible", 1]] + [[2, "cell", 16 * y + c, 0] for y in (3, 5, 7, 9) for c in range(1, 14)]
        st += [[2, "cell", 16 * y + c, 0] for y in (4, 6, 8, 10) for c in (1, 3, 5, 9, 11, 13)] + [[3, "poke", 0x4EBD, 5]]
        for i, t in enumerate(range(204, 980, 24)):
            y = (9, 7, 5, 3)[i % 4]
            st += [[t, "place", 0, (1, 13)[i // 4 % 2], y], [t + 3, "pad", 0, "a", 3], [t + 10, "place", 0, 1, 1]]
            st += [[t, "place", 1, 13, 1], [t, "place", 2, 1, 11]]
        out.append(Scenario(f"w3c{stage:02X}", 1010, steps=sorted(st + reads(200, 1000), key=lambda q: q[0])))
    if stage == 0x2F:
        out.append(Scenario("w3ice", 620, steps=[[1, "invincible", 1]] + [[2, "cell", 0x70 + c, 0] for c in range(1, 14)] + [
            [2, "cell", 16 * y + c, 0] for y in (8, 9) for c in (7, 9)] + [[300, "burn", 20, 5]] + reads(290, 610)))
    return out


def w3_enemy_eval(stage):
    def ev(logs, boot, tag):
        res = Result()
        nm = STAGES[stage]
        l, b = logs.get(f"w3e{stage:02X}"), logs.get(f"w3b{stage:02X}")
        if not res.ok(f"{nm} enemies: scenario ran", bool(l) and (stage == 0x30 or bool(b)), ""):
            return res

        def rows(log):
            v = log.values
            return [dict(k=k, **{n: dict(v[n])[k] for n in ("t", "x", "y", "st", "wspd", "obj", "map", "fk", "cells", "face", "way")}) for k, _ in v["t"]]
        R = rows(l)
        B = (rows(b) if b else []) + [r for n in ("w3a", "w3c") if logs.get(f"{n}{stage:02X}") for r in rows(logs[f"{n}{stage:02X}"])]
        who = lambda r, t: [a for a in range(5, 24) if r["t"][a] == t and not r["st"][a] & 0x80 and r["obj"][a] < 0x80]
        parts = lambda q, t: {r["wspd"][a] for r in q for a in who(r, t)}
        shots = {f for r in R + B for f in r["fk"][:8]}
        drawn = lambda r, a: r["map"][r["obj"][a]] != 0
        if stage == 0x2D:
            res.ok("3-3: the JellyFish charges (still, then its shock)", {1, 3} <= parts(R, 0x52), f"{parts(R, 0x52)}")
            res.ok("3-3: the Fishman's spear leaves it", 3 in shots, f"{shots}")
            res.ok("3-3: Biiron hops, the Isoginchakku lies down", bool(parts(R, 0x4F) - {0}) and bool(parts(R, 0x50) - {0}), "")
            dives = [(r, a) for r in B for a in who(r, 0x4E) if r["wspd"][a] == 2]
            res.ok("3-3: the Goga goes under the sand at a bomb, out of the flames' reach", bool(dives) and all(r["st"][a] & 4 for r, a in dives), f"{len(dives)}")
        if stage == 0x2E:
            web = [r for r in R if 1 in r["fk"][:8]]
            res.ok("3-4: the Despider shoots its web and stays drawn beside it", len(web) > 30 and all(drawn(r, a) for r in web for a in who(r, 0x54)),
                   f"{len(web)} reads")
            res.ok("3-4: the Faroh breathes fire", 7 in shots, f"{shots}")
            res.ok("3-4: the Crawler rolls", {1, 2} <= parts(R, 0x56), f"{parts(R, 0x56)}")
            res.ok("3-4: Sandi goes under the sand at a bomb", 2 in parts(B, 0x53), f"{parts(B, 0x53)}")
        if stage == 0x2F:
            under = [r for r in R for a in who(r, 0x57) if r["wspd"][a] == 2 and r["st"][a] & 0xC == 0xC]
            res.ok("3-5: the IceTower sinks (no flame, no contact) and comes up again", len(under) > 30 and {1, 2, 3} <= parts(R, 0x57), f"{parts(R, 0x57)}")
            res.ok("3-5: the IceTower shoots its star", 2 in shots, f"{shots}")
            res.ok("3-5: the Pygmin's ball goes out on its chain", 6 in shots, f"{shots}")
            side = [(p["k"], a) for p, r in zip(R, R[1:]) for a in who(r, 0x59)
                    if p["x"][a] != r["x"][a] and p["wspd"][a] != 3 and r["wspd"][a] != 3 and p["wspd"][a] == r["wspd"][a]]
            res.ok("3-5: the Korobokkuru moves sideways by its jumps only", 3 in parts(R, 0x59) and not side, f"{side[:4]}")
            snow = []
            for p, r, q in zip(B, B[1:], B[2:]):             # (the block is there by the read after: q)
                if 5 in p["fk"][:8] and 5 not in r["fk"][:8]:
                    for a in who(p, 0x58):
                        c = (p["y"][a] & 0xF0 | p["x"][a] >> 4) + {1: 1, 2: 16, 3: -1, 4: -16}.get(p["way"][a], 0)
                        snow.append((p["k"], hex(c), hex(p["cells"][c]), hex(r["cells"][c] | q["cells"][c])))
            res.ok("3-5: the Pengo's snow is a soft block on the cell ahead", any(int(n, 16) & 0x30 == 0x30 > int(o, 16) for _, _, o, n in snow), f"{snow}")
            ice = logs.get("w3ice")
            q = rows(ice) if ice else []
            minis = max((len(who(r, 0x57)) for r in q if r["k"] > 340), default=0)
            res.ok("3-5: a dead IceTower leaves 4 small ones, off in several ways", minis == 4 and any(
                len({(r["x"][a], r["y"][a]) for a in who(r, 0x57)}) >= 3 for r in q if r["k"] > 340),
                f"{minis}, places {max((len({(r['x'][a], r['y'][a]) for a in who(r, 0x57)}) for r in q if r['k'] > 340), default=0)}")
        if stage == 0x30:
            over = [r["k"] for r in R for a in who(r, 0x5C) if r["wspd"][a] == 2 and r["cells"][(r["y"][a] + 8) & 0xF0 | (r["x"][a] + 8) >> 4] & 0x30]
            res.ok("3-6: the Gurun takes off, flies over blocks, lands", {1, 2, 3} <= parts(R, 0x5C) and bool(over), f"{parts(R, 0x5C)} over {over[:3]}")
            res.ok("3-6: the Gurun shoots its rocket, which explodes (its blast: the rocket itself may fly between two reads)", 10 in shots, f"{shots}")
            boom = [r["k"] for r in R for a in who(r, 0x5B) if r["wspd"][a] == 1 and 0 < r["cells"][r["y"][a] & 0xF0 | r["x"][a] >> 4] & 7]
            res.ok("3-6: the MechaBomb stops and explodes", 1 in parts(R, 0x5B) and bool(boom), f"{boom[:3]}")
        return res
    return ev


def room3_fps_scenarios(stage):
    """3-3 on as it is played: 4 seats walking and bombing without a rest, both cores burnt on the way."""
    from sb6.features import world3 as W3
    cores = [16 * c[1] + c[0] for c, _ in W3.SPECS[stage]["cores"]]
    ways = ("right", "left", "down", "up")
    st = [[1, "invincible", 1]]
    st += [[k, "pad", s, ways[(k // 50 + s) % 4], 49] for k in range(260, 1380, 50) for s in range(4)]
    st += [[k, "pad", s, "a", 3] for k in range(300, 1380, 60) for s in range(4)]
    st += [[W31_CORE_AT, "blast", 0, cores[0]], [W31_CORE_AT + 2, "blast", 2, cores[1]]]
    st += [[k, "blast", 0, c] for k, c in ((W31_CORE_AT + 100, cores[1]), (W31_CORE_AT + 160, cores[0]))]
    st += [[W31_CORE_AT + 30 + 30 * j, "blast", 1 + j % 2 * 2, cores[j % 2]] for j in range(4)]   # (a seat at its bomb limit drops none)
    st += [[k, "read", "gone", 0x7FFDB2, 1] for k in range(300, 1380, 10)]
    st += [[k, "read", "exit", 0x1CC8, 1] for k in range(300, 1380, 5)]
    if stage == 0x2D:
        st += [[k, "read", "ocean", 0x1E1B0, 28] for k in range(240, 1100, 4)]
        st += [[k, "read", "fish", 0x08BF + 4*120, 32] for k in range(240, 1100, 4)]
    for step in st:
        if step[1] == "blast":
            step.append(1)  # respect the seat's bomb limit and existing bombs
    return [Scenario(f"w3p{stage:02X}", 1380, steps=st, profile=(1000, 1300))]


def room3_fps_eval(stage):
    def ev(logs, boot, tag):
        res = Result()
        nm = STAGES[stage]
        l = logs.get(f"w3p{stage:02X}")
        if not res.ok(f"{nm} at 4 players: scenario ran", bool(l), ""):
            return res
        # (a seat may walk into the open exit: the Hall loads from there on)
        left = min((k for k, v in l.values["exit"] if v[0] & 0x80), default=9999)
        fps = [(k, r) for k, r in l.fps if 360 <= k <= left]
        res.ok(f"{nm} at 4 players: >= 50 fps in every second, the opening too",
               len(fps) >= 9 and min(r for _, r in fps) >= 50, f"worst {min(r for _, r in fps)} at {min(fps, key=lambda f: f[1])[0]}")
        res.ok(f"{nm} at 4 players: both cores burnt meanwhile", any(v[0] == 3 for _, v in l.values.get("gone", [])), "")
        if stage == 0x2D:
            ocean = dict(l.values["ocean"])
            active = [(ocean[k], sprites) for k, sprites in l.values["fish"] if ocean[k][18] == 2]
            res.ok("3-3: the school swims in front of the field", any(
                sum(40 <= p[i+1] < 210 and p[i+3] & 0x30 == 0x30 for i in range(0,24,4)) >= 5
                for _,p in active), f"{len(active)} samples")
            # OAM slots retain their last coordinates unless explicitly hidden.
            exits = [(int.from_bytes(data[22:24], "little") % 1024, data[20], p)
                     for data, p in active if data[22] >= 60 or data[23] & 3]
            lead = [(data[22], p[0], p[1]) for data,p in active
                    if data[23] & 7 == 0 and 4 <= data[22] < 60
                    and p[2] == (data[20] << 5) & 255 and p[1] < 224]
            res.ok("3-3: school moves four pixels across and one up per tick",
                   sum(x == 4*t and y == 147-t for t,x,y in lead) >= 6, str(lead))
            ghosts = [(t, i) for t, page, p in exits
                      for i, delay in enumerate((0, 19, 23, 41, 55, 61))
                      if 4*t - delay >= 240 and p[4*i+1] < 224
                      and p[4*i+2] == ((page << 5) & 255) + 2*(i & 1)
                      and p[4*i+3] & 0xBF == 0x30 | (page >> 3)]
            res.ok("3-3: fish disappear individually without wrapping",
                   any(64 <= t <= 75 for t, _, _ in exits) and any(t > 75 for t, _, _ in exits)
                   and not ghosts, f"{len(exits)} samples, ghosts {ghosts[:4]}")
            res.ok("3-3: bubbles rise after destruction", len({p[25] for data,p in active
                   if data[0] and p[25] == data[2]}) >= 3, f"{sum(bool(data[0]) for data,p in active)} samples")
        return res
    return ev


def w32_fps_scenarios():
    """3-2 as it is played: 4 seats walking and bombing without a rest, the cart ridden, both cores burnt on the way."""
    ways = ("right", "left", "down", "up")
    st = [[1, "invincible", 1]]
    st += [[k, "pad", s, ways[(k // 50 + s) % 4], 49] for k in range(260, 1380, 50) for s in range(4)]
    st += [[k, "pad", s, "a", 3] for k in range(300, 1380, 60) for s in range(4)]
    st += [[320, "place", 3, *W32_A], [W31_CORE_AT, "blast", 0, W32_CORES[0]], [W31_CORE_AT + 2, "blast", 2, W32_CORES[1]]]
    st += [[k, "blast", 0, c] for k, c in ((W31_CORE_AT + 100, W32_CORES[1]), (W31_CORE_AT + 160, W32_CORES[0]))]
    st += [[W31_CORE_AT + 30 + 30 * j, "blast", 1 + j % 2 * 2, W32_CORES[j % 2]] for j in range(4)]   # (a seat at its bomb limit drops none)
    st += [[k, "read", "vs", VOICE_WRAM, 18] for k in range(300, 1380, 2)] + [[k, "read", "gone", 0x7FFDB2, 1] for k in range(300, 1380, 10)]
    return [Scenario("w32fps", 1380, steps=st, profile=(1000, 1300))]


def w32_fps_eval(logs, boot, tag):
    res = Result()
    from sb6.features import voice_sfx
    l = logs.get("w32fps")
    if not res.ok("3-2 at 4 players: scenario ran", bool(l), ""):
        return res
    fps = [(k, r) for k, r in l.fps if k >= 360]
    res.ok("3-2 at 4 players: >= 50 fps in every second, the cart's ride, the opening and its crash sound too",
           len(fps) >= 16 and min(r for _, r in fps) >= 50, f"worst {min(r for _, r in fps)} at {min(fps, key=lambda f: f[1])[0]}")
    res.ok("3-2 at 4 players: both cores burnt meanwhile", any(v[0] == 3 for _, v in l.values.get("gone", [])), "")
    sent = lambda v: v[3] | v[4] << 8
    n = len(voice_sfx.gate(os.path.join(os.path.dirname(engine.ROM), "..", "assets", "sound"), W32_STAGE)) // 9 & ~1
    play = [v for k, v in l.values.get("vs", []) if v[2] == voice_sfx.GATE_CLIP and v[7] == 1]
    res.ok("3-2: the crash sound plays whole from the voice ring, nothing sent meanwhile", len(play) > 10 and {sent(v) for v in play} == {n},
           f"{len(play)} reads, blocks {sorted({sent(v) for v in play})}, {n} wanted")
    return res


def w32_eval(logs, boot, tag):
    res = Result()
    from sb6.features import voice_sfx, w3celeb as WC, world3 as W3
    l = logs.get("w32")
    if l:
        V = l.values
        res.ok("3-2: its cores stand at the start, its enemies alive", l.value("gone0") == b"\x00" and bool(l.value("en0")) and l.value("en0")[0] > 0, "")
        tops = [v for _, v in V.get("tops", [])]
        res.ok("3-2: no soft block over the top of a core (the cell above it)", len(tops) > 50 and not any(t[0] & 0x30 for t in tops), f"{len(tops)} reads")
        res.ok("3-2: both cores burnt (bits 0, 1), the stage clear then though enemies are alive",
               any(v[0] == 3 for _, v in V.get("gone", [])) and any(v[0] == 0 for _, v in V.get("en", [])), "")
        lad = l.value("ladder")
        res.ok("3-2: the pedestal's ladder is floor, its door cell (4, 3)", bool(lad) and lad[0] == 0 and lad[16] == 0
               and l.value("door") == bytes(W32_DOOR), f"{lad.hex() if lad else ''} {l.value('door')}")
        res.ok("3-2: its door leads to the World 3 Hall, 3-2 chosen there", any(v[0] == W3_HALL for _, v in V.get("m", []))
               and l.value("focus") == bytes([W32_STAGE]), f"focus {l.value('focus')}")
        cr = V.get("crash", [])
        on = [(k, v) for k, v in cr if v[0] == 1]
        total = W3.CRASH_HOLD + W3.CRASH_BLINK + W3.CRASH_FLY + W3.CRASH_BOUNCE + W3.CRASH_BLINK
        frames = max((v[2] | v[3] << 8 for _, v in on), default=0)
        res.ok(f"3-2 crash: the Bubble Chip's pieces run their {total} frames, then off", bool(on) and frames >= total - 2 and cr[-1][1][0] == 0,
               f"{on[:1]} frames {frames}")
        t0 = on[0][0] if on else 0
        oam = dict(V.get("oam", []))
        shown = [sum(1 for s in range(W31_SLOT, W31_SLOT + 8) if o[4 * s + 1] < 0xE0) for k, o in oam.items()
                 if on and t0 + 4 <= k < t0 + W3.CRASH_HOLD - 4]
        page = on[0][1][1] if on else 0
        back = [v[page] for k, v in V.get("pages", []) if on and k > on[-1][0] + 4]
        res.ok(f"3-2 crash: {W3.CRASH_RING} pieces round the chip on a page of their own, free after",
               bool(shown) and set(shown) == {W3.CRASH_RING} and bool(back) and back[0] != 0x7E, f"{set(shown)} page {page} {back[:1]}")
        play = [k for k, v in V.get("vs", []) if on and k > t0 and v[2] == voice_sfx.GATE_CLIP and v[7] == 1]
        res.ok("3-2 crash: Unity's bubble crash (clip 5) as the pieces fly",
               bool(play) and abs(play[0] - (t0 + W3.CRASH_HOLD + W3.CRASH_BLINK)) <= 12, f"from {play[:1]}, crash {t0}")
        ce = V.get("celeb", [])
        top = max((v[2] for _, v in ce if v[0]), default=0)
        res.ok("3-2 exit: the first clear's celebration plays round the chip, its color math off after",
               top >= WC.FRAMES - 6 and ce[-1][1][0] == 0 and V["cmath"][-1][1][1] == 0, f"frames {top}")
        res.ok("3-2 exit: the Bubble Chip gone once a seat is on the exit", all(v[0] == 0x40 for k, v in V.get("bob", []) if k > 890), "")
        ty, dd = dict(V.get("etype", [])), dict(V.get("edead", []))
        alive = lambda k: [a for a in range(5, 24) if ty[k][a] and not dd[k][a] & 0x80]
        res.ok("3-2 exit: the enemies still alive die (Unity's EnemyCleanup)", bool(alive(860)) and not alive(920), f"{alive(860)} / {alive(920)}")
    l = logs.get("w32cart")
    if l:
        V = l.values
        want = W3.rails32()
        r = l.value("rails")
        bad = [c for c, w in want.items() if r[16 * c[1] + c[0]] != w]
        res.ok("3-2 cart: its rails on the map", not bad and sum(bool(x) for x in r) == len(want), f"{bad[:4]}")
        m0 = l.value("map0")
        res.ok("3-2 cart: no soft block where it stops or lets its rider off", all(m0[16 * y + x] & 0x30 != 0x30 for x, y in (W32_A, W32_B, W32_OFF_A, W32_OFF_B)), "")
        obj = V["obj"][0][1][0]
        way = [(k, c[0], x[obj], y[obj], h[obj]) for (k, c), (_, x), (_, y), (_, h) in zip(V["cell"], V["ox"], V["oy"], V["oh"])]
        for name, f, t, stop, off_ in (("A -> B", 340, 890, W32_B, W32_OFF_B), ("B -> A", 920, 1390, W32_A, W32_OFF_A)):
            run = [w for w in way if f <= w[0] < t]
            cells = {w[1] for w in run}
            need = {16 * y + x for x, y in want} | {16 * y + x for x, y in W3.JUMP32}
            res.ok(f"3-2 cart {name}: over every cell of its way (out of the bottom, in at the top)", not need - cells,
                   f"missing {sorted(hex(c) for c in need - cells)}")
            hi = [w[4] for w in run if 100 < w[2] < 136 and w[3] == 16 * 11 + 28]
            res.ok(f"3-2 cart {name}: jumps over the lava (up to 32 pixels)", bool(hi) and max(hi) == 32 and min(hi) >= 10, f"{hi[:3]} .. {max(hi, default=0)}")
            res.ok(f"3-2 cart {name}: its rider gets off beside the station", bool(run) and run[-1][1] == 16 * off_[1] + off_[0],
                   f"cell {run[-1][1]:02X}" if run else "")
        m1 = dict(V["map"])[880]
        on_way = [16 * y + x for x, y in want]
        res.ok("3-2 cart: breaks the soft blocks and the core on its way", not any(m1[c] & 0x30 == 0x30 for c in on_way)
               and any(m0[c] & 0x30 == 0x30 for c in on_way) and dict(V["gone"])[880][0] & 2, f"gone {dict(V['gone'])[880]}")
        blk = [c for c in on_way if m0[c] & 0x30 == 0x30]
        res.ok("3-2 cart: the soft blocks on its way burn as in a blast (SB5's: gone at once)", bool(blk) and
               all(any(v[c] & 0x30 == 0x20 for _, v in V["map"]) for c in blk), f"{len(blk)} blocks")
        roll = [k for k, g, i in l.reqs if g == 2 and i == 0x59 and 330 < k < 890]
        hop = [k for (k, *_, h_) in way if 500 < k < 880 and h_ and any(a < k for a in roll)]
        hop = [k for k in hop if k < max(roll)]
        res.ok("3-2 cart: it rolls without a gap (asked again within 37 frames), but in its jump", len(roll) > 5 and bool(hop) and
               all(b - a <= 37 or a < hop[0] <= b for a, b in zip(roll, roll[1:])) and not any(hop[0] < k < hop[-1] for k in roll), f"{roll} jump {hop[:1]} - {hop[-1:]}")
        res.ok("3-2 cart: its ride's sounds (board $5B, rolling $59, stop $5A, the jump $23)", {0x5B, 0x59, 0x5A, 0x23} <=
               {i for k, g, i in l.reqs if g == 2 and k > 300}, str(sorted({hex(i) for k, g, i in l.reqs if g == 2 and k > 300})))
    l = logs.get("w32leap")
    if l:
        V = l.values
        run = [(k, v[1], v[0]) for k, v in V["leap"]]
        starts = [k for (_, f, _), (k, g, _) in zip(run, run[1:]) if g and (not f or g < f)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        res.ok("3-2 leaps: one at a time, the next 2-7 s after its start", len(starts) >= 3 and min(gaps) >= 115 and max(gaps) <= 390, f"{starts}")
        tab = open(os.path.join(os.path.dirname(engine.ROM), "w3_leaps.bin"), "rb").read()
        bad, oam, n = [], dict(V["oam"]), 0
        for k, f, w in run:
            if f:
                o = oam[k]
                have = {(o[4 * i], o[4 * i + 1]) for i in range(128)}
                for i in range(4):
                    if 2 <= f - 1 - 6 * i < W3.LEAP_FRAMES:
                        n += 1                       # (the PPU's OAM is a frame or two behind)
                        ats = [4 * (256 * (w & 3) + max(0, f - 1 - 6 * i - d)) for d in range(3)]
                        if not any((tab[at], tab[at + 1]) in have for at in ats):
                            bad.append((k, i))
        res.ok("3-2 leaps: their 4 flames drawn on Unity's arc", n > 100 and len(bad) <= n // 50, f"{n} flames, missing {len(bad)} {bad[:4]}")
    l = logs.get("w32copy")
    if l:
        V = l.values
        cells, fl = dict(V["cell"]), dict(V["fl"])
        on = [k for k, v in V["copies"] if v[0] == 2 and any(c == cells[k][0] and 0 <= v[2] - v[24 + i] < 150 for i, c in enumerate(v[16:16 + v[1]]))]
        hit = [k for k in sorted(fl) if fl[k][0] & 0xC0]
        res.ok("3-2 Grein: a seat on a copy's cell is hit", bool(on) and bool(hit) and 0 <= hit[0] - on[0] <= 8 and not any(fl[k][a] & 0xC0 for k in fl for a in (1, 2, 3, 5, 6, 7, 8)), f"on {on[:1]}, hit {hit[:1]}")
    l = logs.get("w32heat")
    if l:
        V = l.values
        ht = [(k, v[1] | v[2] << 8) for k, v in V["ht"]]
        steps = [k for (a, x), (k, y) in zip(ht, ht[1:]) if x != y]
        gaps = [b - a for a, b in zip(steps, steps[1:])]
        res.ok(f"3-2 heat: its wave moves every {W3.HEAT_STEP} frames, in the pause too", len(steps) > 50 and max(gaps) <= W3.HEAT_STEP + 2
               and any(v[0] for _, v in V["paused"]), f"{len(steps)} steps, gaps {min(gaps, default=0)}-{max(gaps, default=0)}")
        ok = True
        for ch, reg in ((3, 0x0F), (4, 0x0D)):
            for k, d in V[f"dma{ch}"]:
                at, cur = d[2] | d[3] << 8, d[8] | d[9] << 8
                ok &= d[0] & 7 == 2 and d[1] == reg and cur > at + 20
        res.ok("3-2 heat: HDMA 3 / 4 play a whole table of BG2 / BG1 scrolls every frame, the pause included", ok, "")
    l = logs.get("w32en")
    if l:
        V = l.values
        t = V["t"][0][1]
        kinds = {0x46: "Rockun", 0x48: "Grein", 0x49: "Gashin"}
        who = {a: kinds[t[a]] for a in range(5, 24) if t[a] in kinds}
        want = sorted(n.capitalize() for _, _, n in W3.ENEMIES[W32_STAGE])
        res.ok("3-2 enemies: Unity's Rockun, Grein and Gashin (world3.ENEMIES)", sorted(who.values()) == want and set(want) == set(kinds.values()), str(who))
        moved = [a for a in who if len({(x[a], y[a]) for (_, x), (_, y) in zip(V["x"], V["y"])}) > 4]
        res.ok("3-2 enemies: they walk", len(moved) == len(who), f"{moved}")
        shut = {a: [k for k, v in V["wspd"] if v[a] == 1] for a in who}
        res.ok("3-2 enemies: each Rockun shuts as a rock (after 5 s at least), shielded from flames meanwhile",
               all(shut[a] and shut[a][0] > 300 and all(dict(V["fl"])[k][a] & 4 for k in shut[a][1:4]) for a in who if who[a] == "Rockun"),
               str({a: shut[a][:1] for a in who if who[a] == "Rockun"}))
        gr = next((a for a in who if who[a] == "Grein"), None)
        cop = [(k, v) for k, v in V["copies"] if v[0] == 2]
        res.ok("3-2 Grein: its copies (after 5 s at least), 2.75 s", gr is not None and bool(cop) and cop[0][0] > 300 and
               max(v[2] for _, v in cop) >= 155, f"{cop[:1]}")
        bad = []
        cells, maps, pages = dict(V["cell"]), dict(V["map"]), dict(V["pages"])
        for k, v in cop:
            at, m = cells[k][gr], maps[k]
            mine = list(v[16:16 + v[1]])
            for c in mine:
                d = {at + s * n for s in (1, -1, 16, -16) for n in (1, 2)}
                if c not in d or m[c] & 0x80 or m[c] & 0x30 == 0x30:
                    bad.append((k, hex(c)))
            if not 1 <= len(mine) <= 8 or pages[k][v[4]] != 0x7E:
                bad.append((k, "page / count"))
        res.ok("3-2 Grein: its copies 1 and 2 cells from it, on open cells, their OBJ page theirs", bool(cop) and not bad, str(bad[:4]))
        free = [(k, v) for k, v in V["copies"] if cop and k > cop[0][0] and v[0] == 0]
        res.ok("3-2 Grein: the page free again after them", bool(free) and pages[free[0][0]][free[0][1][4]] == 0xFF, f"{free[:1]}")
        dead = [a for a in who if any(v[a] & 0x80 for _, v in V["fl"])]
        res.ok("3-2 Grein: its copies hurt no enemy (nobody dies in 25 s)", not dead, str([who[a] for a in dead]))
    l = logs.get("w32gas")
    if l:
        V = l.values
        g = next((a for a in range(5, 24) if V["t"][0][1][a] == 0x49 and V["x"][0][1][a] < 40), None)
        ws, xy = {k: v[g] for k, v in V["wspd"]}, {k: (x[g], y[g]) for (k, x), (_, y) in zip(V["x"], V["y"])}
        bomb = {k: v[0] & 0xC0 == 0x40 for k, v in V["bomb"]}
        eat = [k for k, v in ws.items() if v == 1]
        res.ok("3-2 Gashin: it walks onto the bomb's cell, the bomb there until then", bool(eat) and any(bomb.values()) and
               xy[eat[0]] == (16, 112) and bomb[eat[0] - 1] and not bomb[eat[0]], f"{eat[:1]} {xy[eat[0]] if eat else ''}")
        pics = [o for k, o in ((k, m[dict(V["obj"])[k][g]]) for k, m in V["map"]) if k in eat[1:]]
        runs = [(p, pics.count(p)) for p in dict.fromkeys(pics)]
        res.ok("3-2 Gashin: Unity's 6 pictures, 4 frames each, the last one 0.25 s more", len(runs) == 6 and all(n in (3, 4, 5) for _, n in runs[:5])
               and 15 <= runs[5][1] <= 22, str(runs))
    return res


def portal_scenarios(stage):
    c = PORTAL_CELL
    PORTAL_TO = HATCH_TO if stage in (HATCH_STAGE, GATE6_STAGE) else globals()["PORTAL_TO"]   # (2-6: its rival dies first)
    st = [[1, "cell", c, 0x30], [1, "poke", 0x145A + c, 0], [1, "poke", 0x1152 + c, 0],
          [100 if stage == HATCH_STAGE else 42 if stage in (GATE3_STAGE, GATE4_STAGE, GATE5_STAGE) else 5, "burn", 30]]     # (2-2 to 2-5: once its "start" voice is over)
    if stage == GATE4_STAGE:             # 2-4: its enemies wait in soft blocks (asm/w24.asm): out at once, no shield, then burnt
        st += [[k, "poke", W24_HST + a, 0] for a in range(5, 24) for k in range(1, 107)]
        st += [[k, "poke", 0x15A2 + a, 0] for a in range(5, 24) for k in range(1, 107)] + [[73, "burn", 30]]
    if stage == GATE3_STAGE:             # 2-3: the Poyos thrown out of the first hit burn too
        st += [[k, "burn", 30] for k in (82, 117)]
    if stage == 0x17 or stage in WORLD2: # 1-5's knights, World 2's statues...: 2 HP and frames of grace -> one burn, 1 HP
        st += [[1, "poke", 0x1662 + x, 1] for x in range(5, 24)]
    if stage == GATE6_STAGE:             # 2-6: its rival (seat 4, the Magnet Bomber) on its last hit, burnt
        st += [[k, "poke", 0x1662 + 4, 0] for k in range(1, 40)] + [[k, "burn", 10, 4] for k in range(8, 200, 24)]
    st += [
          [100, "read", "t100", 0x04FF, 0x60], [PORTAL_FROM, "cell", c, 0]]
    st += [[PORTAL_FROM - 2, "dsplog"]]
    st += [[k, "read", f"m{k}", 0x049F, 0x60] for k in range(PORTAL_FROM, PORTAL_TO)]
    st += [[PORTAL_TO - 1, "read", "t", 0x04FF, 0x60], [PORTAL_TO - 1, "read", "dyn", 0x1152 + c, 1],
           [PORTAL_TO - 1, "read", "door", 0x1FB10, 2], [PORTAL_TO, "door", 0], [PORTAL_TO + 2, "pad", 0, "down", 1]]
    st += [[k, "read", f"d{k}", 0x1152 + c, 1] for k in range(PORTAL_FROM, PORTAL_TO, 10)]
    if stage in GATE_STAGES:         # 2-1's, 2-2's gate (features/world2.py): its cells, collision and the undrawn portal, per frame
        for k in range(20, PORTAL_TO):
            g = 0x10 if stage == GATE6_STAGE else 0      # (2-6's gate is one row lower)
            st += [[k, "read", "g0", 0x2406 + g, 3], [k, "read", "g1", 0x2416 + g, 3],
                   [k, "read", "gcol", 0x1052 + {GATE4_STAGE: GATE4_CELL, GATE6_STAGE: GATE6_CELL}.get(stage, GATE_CELL), 1],
                   [k, "read", "gt", 0x04FF, 0x60], [k, "read", "gm", 0x049F, 0x60], [k, "read", "gp", 0x06DF, 0x60]]
    return [Scenario("portal", PORTAL_TO + 900, steps=st)]


GATE_STAGE, GATE_CELL = 0x1C, 0x17
GATE3_STAGE = 0x24
GATE4_STAGE, GATE4_CELL = 0x27, 0x17     # 2-4: a shutter at (7, 1) (features/world2.py GATE4)
GATE5_STAGE = 0x25                       # 2-5: Unity's stairs at (6, 0)-(8, 1) (features/world2.py GATE5), door (7, 1)
GATE6_STAGE, GATE6_CELL = 0x26, 0x27   # 2-6: 2-5's stairs at (6, 1)-(8, 2) (features/world2.py GATE6), door (7, 2)
HATCH_STAGE, HATCH_TO = 0x23, 520
GATE_STAGES = (GATE_STAGE, HATCH_STAGE, GATE3_STAGE, GATE4_STAGE, GATE5_STAGE, GATE6_STAGE)


def _slide_sound(res, name, l, start):
    """The S-DSP plays Gate Opening: one key-on of directory portal_sfx.SRC, then its voice's pitch rises 10 semitones over
    HATCH[0] and falls 16 under it, with no key-off and no other sample on the voice until the end."""
    from sb6.features import portal_sfx as P
    regs, v, kon, off, pit = {}, None, [], [], []
    for k, cyc, r, x in l.dsp:
        regs[r] = x
        if k < start:
            continue
        if r == 0x4C and x and not off:     # (after its key-off the driver keys every voice on silently, GAIN 0:
            for n in range(8):              # 2-6's song does, before it sets voice 2's own sample)
                if x >> n & 1 and regs.get(16 * n + 4) == P.SRC:
                    v = n
                    kon.append(k)
        if v is not None and regs.get(16 * v + 4) == P.SRC:
            if r == 0x5C and x >> v & 1:
                off.append(k)
            if r == 16 * v + 3 and not off:
                pit.append(regs[16 * v + 2] | x << 8)
    secs = len(P.HATCH) * 0.016 * 60
    res.ok(f"{name}: the S-DSP plays it: one key-on, {secs:.0f} frames, pitches of Gate Opening.wav", len(kon) == 1 and bool(off)
           and abs(off[0] - kon[0] - secs) <= 8 and abs(max(pit) / P.hatch_pitch(max(P.HATCH)) - 1) < 0.02
           and abs(min(pit) / P.hatch_pitch(min(P.HATCH)) - 1) < 0.02,
           f"key-on {kon[:4]}, off {off[:3]}, pitches {min(pit or [0]):X}-{max(pit or [0]):X}")


def _gate_eval(logs, stage):
    """2-1's (and 2-3's, one step more) exit: the gate at (6, 0)-(8, 1) opens as SB6 Unity's EndStageGate (closed -> half open with its sound -> open
    0.18 s later), its bottom middle cell becomes floor, the portal object waits there, never drawn."""
    from sb6.features import portal_sfx as PS, voice_sfx as V, world2 as W
    name = STAGES[stage]
    pics = {GATE3_STAGE: 4, GATE4_STAGE: 8, GATE5_STAGE: W.GATE5_PICS + 1, GATE6_STAGE: W.GATE5_PICS + 1}.get(stage, 3)
    step = {GATE4_STAGE: W.GATE4_STEP, GATE5_STAGE: W.GATE5_STEP, GATE6_STAGE: W.GATE5_STEP}.get(stage, W.GATE_MID)
    res = Result()
    l = logs.get("portal")
    if not l:
        res.ok(f"{name} gate: scenario ran", False, "no log")
        return res
    ids = [(k, a + b) for (k, a), (_, b) in zip(l.values["g0"], l.values["g1"])]
    runs = [x for i, x in enumerate(ids) if not i or x[1] != ids[i - 1][1]]
    res.ok(f"{name} gate: closed, half open, open ({pics} different pictures)", len({x[1] for x in runs}) == pics and len(runs) == pics,
           str([(k, v.hex()) for k, v in runs]))
    if len(runs) != pics:
        return res
    mid, op = runs[1][0], runs[-1][0]
    res.ok(f"{name} gate: a picture every {step} frames (up to 2 more)", all(step <= b[0] - a[0] <= step + 2 for a, b in zip(runs[1:], runs[2:])), f"{mid}, {op}")
    acts = [k for k, g, i in l.reqs if (g, i) == (2, 0x33)]
    res.ok(f"{name} gate: 1 s after the clear request its unlocking sound, 1 s later its opening sound with the half open picture",
           len(acts) == 3 and W.GATE_WAIT - 1 <= acts[1] - acts[0] <= W.GATE_WAIT + 6
           and W.HATCH_STEP - 1 <= acts[2] - acts[1] <= W.HATCH_STEP + 6 and 0 <= mid - acts[2] <= 1, f"{acts}, picture {mid}")   # (a lag frame)
    col = dict(l.values["gcol"])
    # (a blast's arm ORs 3 into a hard cell and SB5 never clears it: 2-6's burnt rival is next to its gate)
    res.ok(f"{name} gate: a wall until it is open, then floor", all((v[0] & 0xFC == 0x80) == (k < op) and (v == b"\x00") == (k >= op) for k, v in col.items()),
           f"open {op}, floor from {min([k for k, v in col.items() if v == bytes(1)] or [0])}")
    objs = {k: [i for i, v in enumerate(t) if v == PORTAL_TYPE] for k, t in l.values["gt"]}
    first = min([k for k, o in objs.items() if o] or [0])
    res.ok(f"{name} gate: one portal object, once it is open", op <= first <= op + 10 and all(len(o) == 1 for k, o in objs.items() if k >= first),
           f"from {first}")
    seen = {m[objs[k][0]] for k, m in l.values["gm"] if objs.get(k)}
    res.ok(f"{name} gate: the portal is never drawn (mapping 4 = off the screen)", seen <= {0, 4}, str(seen))
    cmds = [k for k, c in l.cmds if c == V.CMD_GOOD and k >= acts[1]]
    res.ok(f"{name} gate: the unlocking sound's SFX at most 8 frames after it is asked for", bool(cmds) and cmds[0] - acts[1] <= 8, f"{acts}, {cmds[:2]}")
    slide = [k for k, c in l.cmds if c == PS.CMD]
    res.ok(f"{name} gate: the opening sound (2-2's hatch) once, with the half open picture", len(slide) == 1 and -1 <= slide[0] - mid <= 2, f"{mid}, {slide}")
    _slide_sound(res, f"{name} gate: its opening sound", l, slide[0] if slide else 0)
    door = bytes({GATE4_STAGE: W.GATE4, GATE5_STAGE: W.GATE5, GATE6_STAGE: W.GATE6}.get(stage, W.GATE))
    res.ok(f"{name} gate: the door is cell {tuple(door)}, no portal in the middle of the field", l.value("door") == door, l.value("door").hex())
    res.ok(f"{name} gate: entering it leads to ${PORTAL_NEXT[stage]:02X}", any(m == PORTAL_NEXT[stage] for _, m in l.modes), f"modes {l.modes}")
    return res


def gate_eval(logs, boot, tag):
    return _gate_eval(logs, GATE_STAGE)


def gate3_eval(logs, boot, tag):
    return _gate_eval(logs, GATE3_STAGE)


def gate4_eval(logs, boot, tag):
    return _gate_eval(logs, GATE4_STAGE)


def gate5_eval(logs, boot, tag):
    return _gate_eval(logs, GATE5_STAGE)


def gate6_eval(logs, boot, tag):
    return _gate_eval(logs, GATE6_STAGE)


# 2-6's start (features/world2.py START6_*, MAGNET_BOMBS): the stage from its 2nd frame, every seat pressing a way
# (P1 / P2 up, P3 / P4 down) all along; seats' cells and $15A2, the bombs' owner / fuse / magnet byte
START26_N = 900


def start26_scenarios():
    n = START26_N
    st = [[k, "read", "c", 0x16AA, 5] for k in range(0, n, 2)] + [[k, "read", "s", 0x15A2, 5] for k in range(0, n, 2)]
    st += [[k, "pad", s, "up" if s < 2 else "down", 3] for k in range(0, n, 3) for s in range(4)]
    st += [[k, "read", "own", 0x0E68, 20] for k in range(0, n, 2)] + [[k, "read", "fuse", 0x0E40, 20] for k in range(0, n, 2)]
    st += [[k, "read", "mag", 0x1FB2C, 20] for k in range(0, n, 2)]
    return [Scenario("start26", n, steps=st, invincible=True)]


def start26_eval(logs, boot, tag):
    """The music START6_MUSIC frames after the start jingle's request, nobody moves (the Magnet Bomber included) until
    START6_HOLD frames later, then the seats walk; no start shield ($15A2 bit 2) on any seat; every bomb the Magnet
    Bomber (seat 4) drops is a magnet bomb."""
    from sb6.features import world2 as W
    res = Result()
    l = logs.get("start26")
    if not res.ok("2-6 start: scenario ran", l is not None, ""):
        return res
    jingle = [k for k, g, i in l.reqs if (g, i) == (0, 0x20)]
    music = [k for k, g, i in l.reqs if (g, i) == (0, 6)]
    res.ok(f"2-6 start: the music once, {W.START6_MUSIC} frames after the start jingle's request (+-2)",
           bool(jingle and len(music) == 1 and abs(music[0] - jingle[0] - W.START6_MUSIC) <= 2),
           f"jingle {jingle[:1]}, music {music}")
    if not jingle:
        return res
    go = jingle[0] + W.START6_MUSIC + W.START6_HOLD
    cells = [(k, v) for k, v in l.values.get("c", []) if v[0] != 0 and v[4] != 0]   # (from the Magnet Bomber's spawn)
    first = cells[0][1] if cells else b""
    moved = {s: next((k for k, v in cells if v[s] != first[s]), None) for s in range(5)}
    res.ok(f"2-6 start: no seat and not the Magnet Bomber moves before frame {go} (1 s after the music)",
           bool(cells) and all(m is None or m >= go for m in moved.values()), f"first moves {moved}")
    res.ok("2-6 start: the four seats walk within 20 frames of it",
           all(moved[s] is not None and moved[s] <= go + 20 for s in range(4)), f"first moves {moved}")
    # (until 1 s after the release: later the scenario's invincibility gives a hit seat bit 2)
    shield = [(k, v.hex(" ")) for k, v in l.values.get("s", []) if k < go + 60 and any(b & 0x84 == 0x04 for b in v)]
    res.ok("2-6 start: no start shield (no $15A2 bit 2 on any seat, the Magnet Bomber included)", not shield,
           f"{shield[:3]}")
    own, fuse, mag = (dict(l.values.get(x, [])) for x in ("own", "fuse", "mag"))
    rb, bad = set(), []
    for k in sorted(own):
        if k not in fuse or k not in mag:
            continue
        for b in range(20):
            if 0 < fuse[k][b] < 148 and own[k][b] == 4:      # (a bomb read on its first frame: before mg_place)
                rb.add(b)
                if not mag[k][b] & 0x80:
                    bad.append((k, b, mag[k][b]))
    res.ok("2-6: every bomb of the Magnet Bomber is a magnet bomb (!MAG bit 7), 2 or more seen",
           len(rb) >= 2 and not bad, f"its bomb slots {sorted(rb)}, not magnet {bad[:4]}")
    return res


END26_HIT = 620


def end26_scenarios():
    """2-6's end: the Magnet Bomber's last heart gone (poked) and a flame on it at END26_HIT; the seats press left."""
    h, n = END26_HIT, END26_HIT + 1000
    st = [[k, "read", "esc", 0x1FB05, 1] for k in range(0, n, 2)] + [[k, "read", "c", 0x16AA, 5] for k in range(0, n, 2)]
    st += [[k, "read", "obj", 0x17FA + 4, 1] for k in range(0, n, 2)] + [[k, "read", "n", 0x1D50, 1] for k in range(0, n, 2)]
    st += [[k, "read", "gate", 0x1052 + 0x27, 1] for k in range(0, n, 2)] + [[h + 1, "read", "at", 0x16AA + 4, 1]]
    st += [[n - 2, "read", "it", 0x145A, 256]]
    st += [[k, "pad", s, "up" if s < 2 else "down", 3] for k in range(0, h - 60, 3) for s in range(4)]
    st += [[h, "poke", 0x1662 + 4, 0], [h, "burn", 6, 4]]
    st += [[k, "pad", s, "left" if s % 2 else "right", 3] for k in range(h, n, 3) for s in range(4)]
    return [Scenario("end26", n, steps=st, invincible=True)]


def end26_eval(logs, boot, tag):
    """The last hit sends the Magnet Bomber away (Unity's BossEscapeOnLastLife): the seats stand still from it until it is
    gone; ESC6_DROP frames or more after it its magnet bomb item ($0F) lies on its cell and $1D50 is 0 (the gate opens:
    its cell floor, SB5's stage clear sounds); it walks into the gate cell and its object ends; $1D50 stays 0; then the
    seats walk again; nobody dies."""
    from sb6.features import world2 as W
    res = Result()
    l = logs.get("end26")
    if not res.ok("2-6 end: scenario ran", l is not None, ""):
        return res
    esc = l.values.get("esc", [])
    first = {}
    for k, v in esc:
        first.setdefault(v[0], k)
    res.ok("2-6 end: the last hit starts its escape (1), the gate (2), its walk (3), gone (5), in order",
           all(x in first for x in (1, 2, 3, 5)) and first[1] < first[2] < first[3] < first[5], f"{first}")
    if not all(x in first for x in (1, 2, 5)):
        return res
    res.ok(f"2-6 end: the gate's turn {W.ESC6_DROP} frames or more after the hit", first[2] - first[1] >= W.ESC6_DROP,
           f"{first}")
    at = l.values.get("at", [(0, bytes(1))])[0][1][0]
    it = l.values.get("it", [(0, bytes(256))])[-1][1]
    res.ok("2-6 end: its magnet bomb item ($0F) on the cell it was hit on", it[at] == 0x0F, f"cell {at:02X}: {it[at]:02X}")
    n = dict(l.values.get("n", []))
    res.ok("2-6 end: $1D50 0 from the gate's turn on, never below", all(v[0] == 0 for k, v in n.items() if k >= first[2] + 2)
           and all(v[0] != 0xFF for v in n.values()), f"{sorted({v[0] for v in n.values()})}")
    gate = [k for k, v in l.values.get("gate", []) if v[0] == 0]
    res.ok("2-6 end: the gate cell is floor before it walks", bool(gate) and gate[0] <= first[3], f"floor at {gate[:1]}")
    obj = [k for k, v in l.values.get("obj", []) if v[0] == 0xFF and k > first[1]]
    cells = l.values.get("c", [])
    last = [v[4] for k, v in cells if k < (obj[0] if obj else 1 << 30) and v[4]]   # (0: cleared in its last frames)
    res.ok("2-6 end: it reaches the gate cell, then its object ends", bool(obj) and last and last[-1] == 0x27,
           f"object gone at {obj[:1]}, last cell {last[-1:]}")
    held = [v[:4] for k, v in cells if first[1] + 4 <= k < first[5]]  # state 5 returns control
    res.ok("2-6 end: the seats stand still while it flees", len({bytes(v) for v in held}) == 1, f"{len(set(map(bytes, held)))} positions")
    after = [v[:4] for k, v in cells if k > first[5] + 4]
    res.ok("2-6 end: the seats walk again once it is gone", after and len({bytes(v) for v in after}) > 1, "")
    res.ok("2-6 end: nobody dies", not [d for d in l.deaths if d[0] > 0], f"{l.deaths}")
    return res


def hatch_eval(logs, boot, tag):
    """2-2's exit: 1 s after the clear the unlocking sound, 1 s later the hatch (the portal object) slides off its opening
    (SB6 Unity's EndStageGateAnimated) with its sound; 2 s later the bottom middle cell is floor."""
    from sb6.features import portal as P, portal_sfx as PS, voice_sfx as V, world2 as W
    res = Result()
    l = logs.get("portal")
    if not res.ok("2-2 hatch: scenario ran", bool(l), "no log"):
        return res
    ids = [(k, a + b) for (k, a), (_, b) in zip(l.values["g0"], l.values["g1"])]
    runs = [x for i, x in enumerate(ids) if not i or x[1] != ids[i - 1][1]]
    if not res.ok("2-2 hatch: closed, then open", len(runs) == 2, str([(k, v.hex()) for k, v in runs])):
        return res
    op = runs[1][0]
    objs = {k: [i for i, v in enumerate(t) if v == PORTAL_TYPE] for k, t in l.values["gt"]}
    gm = dict(l.values["gm"])
    first = min([k for k, o in objs.items() if o] or [0])
    res.ok("2-2 hatch: one object from its start to the end", first and all(len(o) == 1 for k, o in objs.items() if k >= first), f"from {first}")
    if not first:
        return res
    seq = [gm[k][objs[k][0]] for k in sorted(gm) if k >= first]
    want, n = [], 0
    maps = {}
    for st in P.HATCH_STEPS:
        if st is not None and st not in maps:
            maps[st] = 5 + len(maps)
        want.append([4 if st is None else maps[st], P.HATCH_FRAMES])
    got = [r for r in _runs(seq) if r[0]]
    drawn = next((i for i, r in enumerate(got) if r[0] != 4), 0)
    steps = got[drawn:drawn + len(want) - 1]      # (the last blank goes on)
    res.ok("2-2 hatch: slides as Unity's, 6 frames a step, blinks out, is never drawn again",
           [r[0] for r in steps] == [w[0] for w in want[:-1]] and all(abs(r[1] - 6) <= 1 for r in steps)
           and all(r[0] == 4 for r in got[drawn + len(want) - 1:]), str(got))
    shown = first + sum(r[1] for r in got[:drawn])
    res.ok("2-2 hatch: the opening appears with the hatch's first picture (0-3 frames)", abs(shown - op) <= 3, f"{shown}, {op}")
    col = dict(l.values["gcol"])
    floor = min([k for k, v in col.items() if v == bytes(1)] or [0])
    res.ok("2-2 hatch: a wall until 2 s after it opens", W.HATCH_PASS - 2 <= floor - op <= W.HATCH_PASS + 4
           and all((v == bytes([0x80])) == (k < floor) for k, v in col.items() if not first - 3 <= k <= first + 1), f"{op}, {floor}")
    pals = {dict(l.values["gp"])[k][objs[k][0]] for k in objs if k >= first + 3}
    res.ok("2-2 hatch: in an OBJ palette of its own (slots 3-7)", len(pals) == 1 and min(pals) >= 3, str(pals))
    good = [k for k, c in l.cmds if c == V.CMD_GOOD]
    slide = [k for k, c in l.cmds if c == PS.CMD]
    res.ok("2-2 hatch: unlocking sound 1 s before it slides, then the slide's sound once, with the picture",
           len(slide) == 1 and abs(slide[0] - op) <= 8 and any(W.HATCH_STEP - 12 <= first - k <= W.HATCH_STEP + 12 for k in good),
           f"unlock {good}, slide {slide}, object {first}, open {op}")
    _slide_sound(res, "2-2 hatch: its sound", l, slide[0] if slide else 0)
    res.ok("2-2 hatch: the door is cell (7, 1)", l.value("door") == bytes([7, 1]), l.value("door").hex())
    res.ok(f"2-2 hatch: entering it leads to ${PORTAL_NEXT[HATCH_STAGE]:02X}",
           any(m == PORTAL_NEXT[HATCH_STAGE] for _, m in l.modes), f"modes {l.modes}")
    return res


# A stop watch (1-1's clock item: $0E20/$0E21 = $03C0) still running when the seats take 1-1's portal: 1-2's
# enemies must keep their animation (asm/stage_items.asm si_clock; before, SB5's frozen routine stopped their
# scripts in their first frames and the clock task's zeroing never gave them back: one picture until death).
CARRY_FROM, CARRY_TO = PORTAL_TO + 900, PORTAL_TO + 1700


def clock_carry_scenarios():
    sc = portal_scenarios(0x0D)[0]
    sc.name, sc.len = "clock_carry", CARRY_TO + 2
    sc.steps += [[PORTAL_TO - 5, "poke", 0x0E20, 0xC0], [PORTAL_TO - 5, "poke", 0x0E21, 0x03],
                 [CARRY_FROM, "read", "stage", 0x1031, 1], [CARRY_FROM, "read", "objs", 0x17FA, 24],
                 [CARRY_FROM, "read", "kinds", 0x16C2, 24], [CARRY_FROM, "read", "mounts", 0x0128, 1]]
    sc.steps += [[k, "read", "map", 0x049F, 0x60] for k in range(CARRY_FROM, CARRY_TO, 2)]
    return [sc]


def clock_carry_eval(logs, boot, tag):
    res = Result()
    l = logs.get("clock_carry")
    if not l:
        res.ok("1-1 -> 1-2 with the clock running: scenario ran", False, "no log")
        return res
    objs, kinds, mo = l.value("objs"), l.value("kinds"), l.value("mounts")[0]
    res.ok("1-1 -> 1-2 with the clock running: in 1-2", l.value("stage") == b"\x11", l.value("stage").hex())
    maps = [v for k, v in l.values.get("map", [])]
    out = []
    for a in range(5, mo):
        o = objs[a]
        if o == 0xFF or not kinds[a]:
            continue
        seq = [m[o] for m in maps]
        out.append((a, sum(1 for i in range(1, len(seq)) if seq[i] != seq[i - 1])))
    res.ok("1-1 -> 1-2 with the clock running: every 1-2 enemy animates (>= 20 mapping changes in 800 frames)",
           len(out) >= 4 and all(n >= 20 for a, n in out), " ".join(f"{a}:{n}" for a, n in out))
    return res


# The start shield ($15A2 bit 2, $170A / $1722 counted from the first frame the seats move; features/start_shield.py)
# lasts a bomb's fuse ($0E40 of P1's first bomb): no seat can stand in its first bomb's blast.
SHIELD_FX = Fixture("s0D_4p_r5", stage=0x0D, ready=5)
SHIELD_LEN, SHIELD_BOMB = 700, 310


def shield_scenarios():
    st = [[k, "read", "st", 0x15A2, 4] for k in range(SHIELD_LEN)] + [[k, "read", "t", 0x170A, 4] for k in range(SHIELD_LEN)]
    st += [[k, "ticks"] for k in range(SHIELD_LEN)]  # both timers advance on game updates, not VBlank
    st += [[SHIELD_BOMB, "pad", 0, "a", 2], [SHIELD_BOMB + 6, "read", "fuse", 0x0EF6, 1]]
    st += [[k, "read", "bomb", 0x0E40, 1] for k in range(SHIELD_BOMB, SHIELD_BOMB + 6)]
    return [Scenario("shield", SHIELD_LEN, steps=st, invincible=False)]


def shield_eval(logs, boot, tag):
    res = Result()
    l = logs.get("shield")
    if not l:
        res.ok("start shield: scenario ran", False, "no log")
        return res
    fuse = l.value("fuse")[0]                       # ($0EF6: the fuse every bomb gets; P1's bomb must have it)
    bomb = [v[0] for k, v in l.values.get("bomb", []) if v[0]]
    st, t = dict(l.values.get("st", [])), dict(l.values.get("t", []))
    ticks = {k: int.from_bytes(v, "big") for k, v in l.values["ticks"]}
    lens = []
    for s in range(4):
        on = [k for k in sorted(st) if st[k][s] & 4]
        moving = [k for k in on if k - 1 in t and t[k][s] == (t[k - 1][s] - 1) & 0xFF]   # counted down from here
        lens.append(ticks[on[-1] + 1] - ticks[moving[0]] if on and moving and on[-1] < SHIELD_LEN - 1 else None)
    res.ok("start shield: every seat's lasts a bomb's fuse ($0EF6, P1's first bomb $0E40)",
           fuse > 0 and bomb and bomb[0] >= fuse - 1 and all(n is not None and abs(n - fuse) <= 1 for n in lens),
           f"fuse {fuse} (P1's bomb {bomb[:1]}), shields {lens}")
    return res


# A seat joining with Start (out_fx: P3 / P4 out of 1-1; asm/coop_e4.asm calls SB5's rejoin shield $C4:28CF, which
# gave $0168 = 360 frames): its shield lasts a bomb's fuse too.
REJOIN_AT, REJOIN_LEN = 270, 700


def shield_rejoin_scenarios():
    st = [[REJOIN_AT - 5, "poke", 0x1D23, 3], [REJOIN_AT - 5, "poke", DIFF, 2], [REJOIN_AT, "pad", 2, "start", 3]]
    st += [[k, "read", "st", 0x15A2, 4] for k in range(REJOIN_AT - 10, REJOIN_LEN)]
    st += [[k, "read", "t", 0x170A, 4] for k in range(REJOIN_AT - 10, REJOIN_LEN)]
    return [Scenario("shield_rejoin", REJOIN_LEN, steps=st, invincible=False)]


def shield_rejoin_eval(logs, boot, tag):
    res = Result()
    l = logs.get("shield_rejoin")
    if not l:
        res.ok("rejoin shield: scenario ran", False, "no log")
        return res
    from sb6.features import start_shield
    fuse = start_shield.FUSE                 # ($0EF6 is set at a bomb's drop: shield_eval checks it against this)
    st, t = dict(l.values.get("st", [])), dict(l.values.get("t", []))
    on = [k for k in sorted(st) if st[k][2] & 4 and not st[k][2] & 0x80]
    moving = [k for k in on if k - 1 in t and t[k][2] == (t[k - 1][2] - 1) & 0xFF]
    n = on[-1] - moving[0] + 1 if on and moving and on[-1] < REJOIN_LEN - 1 else None
    res.ok("rejoin shield: P3 joining 1-1 with Start is shielded a bomb's fuse (start_shield.FUSE)",
           fuse > 0 and n is not None and abs(n - fuse) <= 1, f"fuse {fuse}, shield {n}")
    return res


def _runs(seq):
    out = []
    for v in seq:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return out


def _portal_sound(res, name, l, tag):
    """What the S-DSP played: SB1's bell (directory entry portal_sfx.SRC = that stage's copy of SB1's sample $06),
    the fifth (pitch $1000 / x1.5) four times, each pair quieter (SB1's echo)."""
    from sb6.features import portal_sfx as P
    regs, kon = {}, []
    for k, cyc, r, v in l.dsp:
        regs[r] = v
        if r == 0x4C and v:
            for n in range(8):
                if v >> n & 1 and regs.get(n * 16 + 4) == P.SRC:
                    b = n * 16
                    kon.append((k, regs.get(b + 2, 0) | regs.get(b + 3, 0) << 8, regs.get(b, 0), regs.get(b + 5), regs.get(b + 6)))
    lo, hi = P.SB1_PITCH, P.SB1_PITCH * 2 ** (7 / 12)
    pitches = [p for _, p, _, _, _ in kon]
    vols = [v for _, _, v, _, _ in kon]
    ok = (len(kon) == 8 and all(abs(p - (lo if i % 2 == 0 else hi)) / p < 0.003 for i, p in enumerate(pitches))
          and all(vols[i] == vols[i + 1] for i in range(0, 8, 2)) and all(vols[i] > vols[i + 2] for i in range(0, 6, 2))
          and all((a1, a2) == P.ADSR[:2] for _, _, _, a1, a2 in kon))
    res.ok(f"{name}: the S-DSP plays SB1's bell echo (8 key-ons of directory ${P.SRC:02X}: $1000 / a fifth up, "
           "4 times quieter, ADSR DD 94)", ok, " ".join(f"{k}:{p:04X}/{v:02X}" for k, p, v, _, _ in kon[:10]))
    try:
        base = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "build", "qa",
                            f"{tag}.log_portal")
        aram, dsp = open(base + "_aram.bin", "rb").read(), open(base + "_dsp.bin", "rb").read()
    except OSError as e:
        res.ok(f"{name}: directory ${P.SRC:02X} is SB1's bell", False, str(e))
        return
    d = dsp[0x5D] << 8
    s = aram[d + 4 * P.SRC] | aram[d + 4 * P.SRC + 1] << 8
    img = open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                            "assets", "sound", "sb1_stage_w1.bin"), "rb").read()
    bell = img[0x6BD8 - 0x800:0x6BD8 - 0x800 + 4005]          # SB1 sample $06 (same in every World 1 song)
    res.ok(f"{name}: directory ${P.SRC:02X} is SB1's bell (sample $06, 4005 bytes) in this stage's ARAM",
           aram[s:s + len(bell)] == bell, f"${s:04X}")


def portal_eval(stage):
    name = STAGES[stage]

    def ev(logs, boot, tag):
        res = Result()
        l = logs.get("portal")
        if not l:
            res.ok(f"{name}: portal scenario ran", False, "no log")
            return res
        t100, t = l.value("t100"), l.value("t")
        res.ok(f"{name}: no portal while the middle cell holds a soft block",
               PORTAL_TYPE not in t100, f"types {t100.hex()}")
        objs = [i for i, v in enumerate(t) if v == PORTAL_TYPE]
        res.ok(f"{name}: one portal object", len(objs) == 1, f"type 6 objects {objs}")
        res.ok(f"{name}: the door is the middle cell (7, 6)", l.value("door") == bytes([7, 6]), l.value("door").hex())
        if len(objs) == 1:
            o = objs[0]
            seq = [l.value(f"m{k}")[o] for k in range(PORTAL_FROM, PORTAL_TO)]
            runs = [r for r in _runs(seq) if r[0]]
            want = [[1, 3], [3, 3]] * 5       # the frame it is made also sends its sound (SPC handshake): 3 or 4
            res.ok(f"{name}: portal appears (off 3 / blank 3 x5, off 30)", runs[1:10] == want[1:]
                   and runs[0][0] == 1 and runs[0][1] in (3, 4) and runs[10][0] == 1
                   and 30 <= runs[10][1] <= 32,
                   " ".join(f"{v}x{n}" for v, n in runs[:14]))
            opened = runs[11:-1]
            res.ok(f"{name}: then blinks on 3 / off 3", len(opened) >= 6 and all(
                (v, n) in ((2, 3), (1, 3)) for v, n in opened) and opened[0][0] == 2,
                " ".join(f"{v}x{n}" for v, n in runs[11:20]))
        marks = " ".join(f"{l.value(f'd{k}')[0]:02X}" for k in range(PORTAL_FROM, PORTAL_TO, 10))
        res.ok(f"{name}: the cell is a portal ($1152 bit 6)", bool(l.value("dyn")[0] & 0x40), marks)
        snd = [k for k, g, i in l.reqs if (g, i) == (2, 0x33)]
        res.ok(f"{name}: portal sound once (group 2 $33), after the block", len(snd) == 1 and snd[0] >= PORTAL_FROM,
               f"at {snd}")
        if stage in WORLD2 + WORLD3:     # (no SB1 song, no bell: SB5's sound $33 goes through)
            res.ok(f"{name}: entering it leads to ${PORTAL_NEXT[stage]:02X}",
                   any(m == PORTAL_NEXT[stage] for _, m in l.modes), f"modes {l.modes}")
            res.ok(f"{name}: SB5's portal sound plays, not SB1's bell", not any(c == PORTAL_SFX_CMD for _, c in l.cmds)
                   and any(c for k, c in l.cmds if snd and snd[0] <= k <= snd[0] + 2), f"commands {[(k, hex(c)) for k, c in l.cmds if k >= PORTAL_FROM][:6]}")
            return res
        sent = [k for k, c in l.cmds if c == PORTAL_SFX_CMD and snd and snd[0] <= k <= snd[0] + 1]
        res.ok(f"{name}: its sound reaches the SPC (command ${PORTAL_SFX_CMD:02X}; asm/game_sfx.asm mutes $33 "
               "otherwise)", len(sent) == 1, f"commands {[(k, hex(c)) for k, c in l.cmds if k >= PORTAL_FROM][:6]}")
        _portal_sound(res, name, l, tag)
        res.ok(f"{name}: entering it leads to ${PORTAL_NEXT[stage]:02X}",
               any(m == PORTAL_NEXT[stage] for _, m in l.modes), f"modes {l.modes}")
        return res
    return ev


# ---------------------------------------------------------------- stage items, magnet bomb
# features/stage_items.py: World 1's soft blocks hide exactly ITEMS[stage] (item map $145A; SB5 spreads them over
# the fixture's first frames: read at frame 60, before anyone burns a block). features/magnet.py: item $0F (SB5's
# mine) = ability $20 = SB6's magnet bomb (bomb slot arrays: $0E2C object, $0E40 fuse (0 = free), $0E68 owner, $0E7C
# cell, $0E90 motion; the object's animation $079F+obj = type 0 animation 4). Enemies: actors 5 and up (cell $16AA),
# frozen by the clock's timer $0E20 (word).
B_MAGNET = 0x20
MAGNET_ANIM = 4
MAG = 0x7FFB2C                  # features/magnet.py: a byte per bomb slot ($80 + n = a magnet bomb)
MAG_DIST = 4                    # the enemy, 4 cells away: the bomb stops 3 cells away, next to it


def items_scenarios():
    return [Scenario("i_map", 64, steps=[[60, "read", "map", 0x145A, 256]])]


def items_eval(stage):
    from sb6.features import stage_items as SI
    name = STAGES[stage]

    def ev(logs, boot, tag):
        res = Result()
        l = logs.get("i_map")
        m = l.value("map") if l else None
        if not m:
            res.ok(f"{name}: item map read", False, "no log")
            return res
        got = sorted(v for v in m if v)
        want = sorted(SI.ITEMS[stage])
        res.ok(f"{name}: soft blocks hide {', '.join(SI.NAMES.get(i, f'${i:02X}') for i in SI.ITEMS[stage])}", got == want,
               " ".join(f"{v:02X}" for v in got))
        return res
    return ev


# ---------------------------------------------------------------- 2-1's magnets and bomb enemy (features/world2.py)
# Magnets: hard cells that pull a bomb at rest on the side they face (SMDIR: 0 right 1 down 2 left 3 up), over a clear
# way; a flame on one turns it a quarter clockwise. P1 drops a normal bomb W2_DIST cells from a magnet, the cells
# between cleared. Bomb enemy (type $0B = SB5's 1-3 one): walks, becomes a bomb, explodes (an explosion of no seat),
# comes back; a flame does nothing to it meanwhile, before and after it burns.
W2_DIST = 4
W2_BOMB_TYPE = 0x0B
W2_TRIES = 4
W2_DIR = 0x1FBB8                # features/world2.py SMDIR (in the harness: $7F:0000 = $10000)


def _w2_lanes():
    """[(name, magnet, way it must face, start cell, cells the bomb must pass)]"""
    return [("right", 0, 2, cell(1, 5), [cell(x, 5) for x in range(1, 5)]),
            ("left", 0, 0, cell(9, 5), [cell(x, 5) for x in (9, 8, 7, 6)]),
            ("up", 0, 1, cell(5, 9), [cell(5, y) for y in (9, 8, 7, 6)]),
            ("down", 1, 3, cell(9, 3), [cell(9, y) for y in (3, 4, 5, 6)])]


def _w2_burn_all():              # (the statues have 2 HP)
    return [[1, "poke", 0x1662 + x, 1] for x in range(5, 24)] + [[2, "burn", 20], [150, "burn", 20]]


def w2_scenarios():
    sc = []
    for name, m, way, start, path in _w2_lanes():
        for kind in ("pull", "soft", "away"):
            st = _w2_burn_all() + [[k, "cell", c, 0] for c in path for k in (2, 250)]
            if kind == "soft":
                st.append([251, "cell", path[2], 0x30])
            # (the other magnet faces away from this lane)
            st += [[251, "poke", W2_DIR + m, way if kind != "away" else (way + 1) & 3],
                   [251, "poke", W2_DIR + 1 - m, (way + 1) & 3]]
            st += [[252, "place", 0, start & 15, start >> 4], [256, "pad", 0, "a", 3]] + _bomb_reads(258, 350)
            sc.append(Scenario(f"w_{kind}_{name}", 350, steps=st))
    # a bomb beside magnet 0 (its arm reaches it), 4 times: it turns a quarter each time
    st = _w2_burn_all() + [[k, "cell", c, 0] for c in (cell(6, 5), cell(7, 5), cell(8, 5), cell(7, 6), cell(7, 7)) for k in (2, 250)]
    for n in range(4):
        k = 260 + 230 * n
        st += [[k, "cell", c, 0] for c in (cell(6, 5), cell(7, 5), cell(8, 5))]
        st += [[k, "place", 0, 6, 5], [k + 4, "pad", 0, "a", 3], [k + 12, "place", 0, 13, 11],
               [k + 225, "read", f"way{n}", W2_DIR, 2], [k + 225, "read", f"id{n}", 0x2400 + cell(5, 5), 1],
               [k + 225, "read", f"wall{n}", 0x1052 + cell(5, 5), 1]]
    sc.append(Scenario("w_turn", 260 + 230 * 4, steps=st))
    # bomb enemy: its walk counter run out at once ($1EDD: it becomes a bomb within ~80 frames, at random), burnt from frame 130
    st = [[2, "read", "types", 0x16C2, 24], [2, "read", "hp0", 0x1662, 24]]
    st += [[3, "cell", c, 0] for c in [cell(x, 5) for x in range(1, 5)] + [cell(3, y) for y in range(1, 11)]]   # (room to walk)
    st += [[k, "poke", 0x1EDD + x, 0] for k in range(4, 90, 8) for x in range(5, 24)]    # (each time out: 50 %)
    st += [[k, "read", "state", 0x15A2, 24] for k in range(4, 620, 2)]
    st += [[k, "read", "hp", 0x1662, 24] for k in range(4, 620, 2)]
    st += [[k, "read", "boom", 0x0EFC, 20] for k in range(4, 620, 2)] + [[k, "read", "own", 0x0E68, 20] for k in range(4, 620, 2)]
    st += [[k, "read", "acts", 0x17FA, 24] for k in range(4, 620, 2)]
    st += [[k, "read", "seats", 0x1752, 4] for k in range(4, 620, 8)]
    for v in range(W2_TRIES):        # (SB5's draw: the evaluator takes the first try that turned it into a bomb by frame 130)
        seed = [[k, "poke", 0x0AEB, 0x35 + 0x2B * v] for k in (1, 85)]
        sc.append(Scenario(f"w_enemy{v}", 620, steps=st + seed))
        sc.append(Scenario(f"w_enemy_hit{v}", 620, steps=st + seed + [[k, "burn", 2] for k in range(130, 400, 6)]))
    return sc


# 2-2's Gurorin (type $38, asm/sb1_enemies.asm sb6_gurorin): 90 frames of joke, then it rolls a cell in 6 frames until a
# crossing, a dead end or a shut way. g_roll: watched alone; g_bomb: bombs of P1 all over its ways; g_burn: one flame.
GUR_TYPE, GUR_JOKE = 0x38, 90


def gur_scenarios():
    def watch(n):
        st = [[1, "invincible", 1], [1, "read", "types", 0x16C2, 24]]
        for k in range(2, n):
            st += [[k, "read", "gx", 0x182A, 24], [k, "read", "gy", 0x1872, 24], [k, "read", "gs", 0x15A2, 24]]
        return st
    return [Scenario("g_roll", 1500, steps=watch(1500) + [[2, "read", "walls", 0x1052, 208]]),
            Scenario("g_burn", 400, steps=watch(400) + [[40, "burn", 8]])]


# SB5's furnace flame (type $0C): its ranged attack (state $C3:1332, $1EDD = its frames, hits in 52-76 the seat in front
# of it, under 56 px) reaches seats 16 px away and more. A seat 2 cells away on each of its four open ways, the attack forced
# ($1ECA = $FF), every other enemy in the corner (1, 1); the one it faces ($1632) must die, whoever it is.
FLAME_AT = (7, 5)
FLAME_WAIT = 60                          # (the stage starts ~20 frames after the savestate)
FLAME_WAYS = {1: (9, 5), 2: (7, 7), 3: (5, 5), 4: (7, 3)}


def flame_scenarios(seed=(0, 1, 2, 3)):
    sc = []
    for v in seed:
        x, y = FLAME_AT
        st = [[1, "read", "types", 0x16C2, 24]]
        st += [[k, "cell", cell(cx, cy), 0] for k in (1, 30) for d, (tx, ty) in FLAME_WAYS.items()
               for cx, cy in (((x + tx) // 2, (y + ty) // 2), (tx, ty), (x, y))]
        for s, (d, (tx, ty)) in enumerate(FLAME_WAYS.items()):
            st += [[k, "place", (s + v) % 4, *((9, 9) if k == 10 and d == 4 else (tx, ty))] for k in (10, 20, 30)]
        st += [[k, "poke", 0x170A + s, 0] for s in range(4) for k in (1, 10, 20, 30, 60)]
        st += [[k, "flame", FLAME_AT[0], FLAME_AT[1]] for k in range(15, 120, 8)]
        for k in range(15, 200):
            st += [[k, "read", "dir", 0x1632, 24], [k, "read", "st", 0x1D4E, 24], [k, "read", "n", 0x1EDD, 24],
                   [k, "read", "dead", 0x15A2, 4], [k, "read", "px", 0x182A, 24], [k, "read", "py", 0x1872, 24]]
        st = [[s[0] + FLAME_WAIT, *s[1:]] if s[1:3] != ["read", "types"] else s for s in st]
        sc.append(Scenario(f"fl_{v}", 200 + FLAME_WAIT, steps=st, invincible=False))
    return sc


def flame_eval(logs, boot, tag):
    res = Result()
    for v in range(4):
        l = logs.get(f"fl_{v}")
        if not res.ok(f"2-2 flame {v}: ran", bool(l), ""):
            continue
        a = next(i for i in range(5, 24) if l.value("types")[i] == 0x0C)
        att = [(k, d[a], x[a], y[a]) for (k, s), (_, d), (_, n), (_, x), (_, y) in zip(
            l.values["st"], l.values["dir"], l.values["n"], l.values["px"], l.values["py"]) if s[a] == 0x32]
        if not res.ok(f"2-2 flame {v}: it attacks", bool(att), ""):
            continue
        d, k0, k1 = att[0][1], att[0][0], att[-1][0]
        seat = (list(FLAME_WAYS).index(d) + v) % 4
        dead = {s: next((k for k, t in l.values["dead"] if t[s] & 0xC0), 0) for s in range(4)}
        res.ok(f"2-2 flame {v}: its attack (way {d}) kills P{seat + 1}, 2 cells ahead, and nobody else",
               k0 < dead[seat] <= k1 and not any(dead[s] for s in range(4) if s != seat and dead[s] <= k1), f"attack {k0}-{k1} at {att[0][2:]}, deaths {dead}")
    return res


def gur_eval(logs, boot, tag):
    res = Result()
    l = logs.get("g_roll")
    if not res.ok("2-2 Gurorin: scenario ran", bool(l), ""):
        return res
    a = [i for i in range(5, 24) if l.value("types")[i] == GUR_TYPE]
    if not res.ok("2-2 Gurorin: one, alive", len(a) == 1, str(a)):
        return res
    a, walls = a[0], l.value("walls")
    xy = [(k, x[a], y[a]) for (k, x), (_, y) in zip(l.values["gx"], l.values["gy"])]
    moves, rest, rolls = [], 0, []
    for (k0, x0, y0), (k, x, y) in zip(xy, xy[1:]):
        d = abs(x - x0) + abs(y - y0)
        if d:
            moves.append((k, d))
            if rest > 20 or not rolls:
                rolls.append([k, k, 0, (x0, y0), rest])
            rolls[-1][1], rolls[-1][2], rest = k, rolls[-1][2] + d, 0
        else:
            rest += 1
    done = rolls[:-1]
    res.ok("2-2 Gurorin: rolls at least 8 times in 25 s", len(done) >= 8, f"{len(rolls)}")
    res.ok("2-2 Gurorin: 3 pixels a frame at most", all(d <= 3 for _, d in moves), str([m for m in moves if m[1] > 3][:4]))
    # (one frame in a few is lost with 4 players on screen: 6 to 8.5 frames a cell)
    res.ok("2-2 Gurorin: whole cells, a cell in 6 frames (8.5 with lost frames)", all(
        r[2] % 16 == 0 and 5.5 <= (r[1] - r[0] + 1) / (r[2] / 16) <= 8.6 for r in done), str([r[:3] for r in done]))
    res.ok("2-2 Gurorin: jokes 90 frames between rolls (up to 115)", all(GUR_JOKE - 3 <= r[4] <= 115 for r in rolls[1:]), str([r[4] for r in rolls]))
    soft = {c for c in range(208) if walls[c] & 0xB0}
    cells = {((y + 8) >> 4) * 16 + ((x + 8) >> 4) for _, x, y in xy}
    stops = [r[3] for r in rolls]
    res.ok("2-2 Gurorin: stops on cell corners only", all(x % 16 == 0 and y % 16 == 0 for x, y in stops), str(stops))
    res.ok("2-2 Gurorin: never in a wall or a vent", not any(c in soft and c % 16 and walls[c] & 0x80 for c in cells), str(sorted(cells & soft)))
    ways = {(x1 > x0) - (x1 < x0) + 2 * ((y1 > y0) - (y1 < y0)) for (_, x0, y0), (_, x1, y1) in zip(xy, xy[1:])} - {0}
    res.ok("2-2 Gurorin: rolls all four ways", len(ways) >= 3, str(ways))
    l = logs.get("g_burn")
    res.ok("2-2 Gurorin: one flame kills it", bool(l) and l.values["gs"][-1][1][a] & 0x80 != 0, "")
    return res


# 2-3's PoyoTank / PoyoMole (asm/sb1_enemies.asm sb6_poyo) and their mounts (asm/poyo.asm): characters 8 Tank, 7 Mole.
PO_STAGE, PO_KINDS = 0x24, (8, 7, 8, 7)
PO_FX = Fixture("s24_poyo", stage=PO_STAGE, mounts=PO_KINDS, ready=300)
PO_JUMP = 6                              # !PJUMP of asm/sb1_enemies.asm
PO_TCD = 0x1E760                         # $7F:E760 (reads count from $7E): 4 seats' tank cooldown


PO_FAR = {"p_far_mid": ((7, 5), (9, 7), (5, 7), (7, 9)), "p_far_row": ((1, 5), (4, 5), (8, 5), (11, 5)), "p_far_corner": ((1, 1), (13, 1), (1, 11), (13, 11))}


def poyo_scenarios():
    """Every enemy burnt at 200 (Poyos out, mounts left), and again from 500."""
    st = [[1, "poke", 0x1662 + x, 2] for x in range(5, 24)] + [[2, "read", "types", 0x16C2, 24], [200, "burn", 20]]
    for k in range(5, 800, 5):
        st += [[k, "read", "typ", 0x16C2, 24], [k, "read", "cell", 0x16AA, 24], [k, "read", "obj", 0x17FA, 24],
               [k, "read", "dead", 0x15A2, 24], [k, "read", "ride", 0x1782, 4]]
    st += [[k, "burn", 30] for k in (500, 540, 580)]
    return [Scenario("p_throw", 800, steps=st)]


def po_far_scenarios():
    out = []
    for n, seats in PO_FAR.items():                  # where the Poyos land: far from every player
        st = [[1, "poke", 0x1662 + x, 2] for x in range(5, 24)] + [[2, "read", "types", 0x16C2, 24], [200, "burn", 20]]
        st += [[k, "cell", cell(x, y), 0] for k in (205, 225) for x, y in seats]
        st += [[k, "cell", cell(x, y), 0] for k in (150, 190) for x, y in seats]
        st += [[k, "place", s, x, y] for k in (160, 190, 198) for s, (x, y) in enumerate(seats)]
        for k in range(198, 290):
            st += [[k, "read", "cell", 0x16AA, 24], [k, "read", "spd", 0x1F770, 24], [k, "read", "seat", 0x16AA, 4]]
        out.append(Scenario(n, 300, steps=st))
    return out


def poyo_ride_scenarios():
    """P1 (Tank) fires left along row 5 twice (the second in its 10 s); P2 (Mole) digs."""
    st = [[1, "poke", 0x1662 + x, 9] for x in range(5, 24)]
    st += [[k, "cell", cell(x, 5), 0] for k in (2, 8, 20) for x in range(1, 14)]
    st += [[4, "place", 0, 11, 5], [10, "pad", 0, "left", 4], [20, "pad", 0, "y", 4], [60, "pad", 0, "y", 4], [20, "pad", 1, "y", 4]]
    for k in range(2, 400, 2):
        st += [[k, "read", "bcell", 0x0E7C, 20], [k, "read", "st", 0x0E90, 20], [k, "read", "shot", 0x1E700, 20], [k, "read", "own", 0x0E68, 20],
               [k, "read", "cd", PO_TCD, 8], [k, "read", "cell", 0x16AA, 24], [k, "read", "ride", 0x1782, 4],
               [k, "read", "fire", 0x1052, 208], [k, "read", "typ", 0x16C2, 24]]
    st += [[15, "read", "from", 0x16AA, 4]]
    return [Scenario("p_ride", 400, steps=st)]


def po_far_eval(logs, boot, tag):
    res = Result()
    for n in PO_FAR:
        l = logs.get(n)
        if not res.ok(f"2-3 {n}: ran", bool(l), ""):
            continue
        got = []
        for i in range(5, 24):
            if l.value("types")[i] not in (0x3B, 0x37):
                continue
            fr = [k for k, v in l.values["spd"] if v[i] == PO_JUMP]     # (in the air)
            if fr:
                c = dict(l.values["cell"])[fr[-1] + 8][i]         # (16 frames or more a cell)
                d = min(abs((c & 15) - (s & 15)) + abs((c >> 4) - (s >> 4)) for s in dict(l.values["seat"])[fr[0]])
                got.append((i, f"{c:02X}", d))
        res.ok(f"2-3 {n}: the thrown Poyos land 5 cells or more from every player", len(got) == 4 and all(d >= 5 for _, _, d in got), str(got))
    return res


def poyo_eval(logs, boot, tag):
    res = Result()
    l = logs.get("p_throw")
    if not res.ok("2-3 Poyos: scenario ran", bool(l), ""):
        return res
    ty = l.value("types")
    acts = [i for i in range(5, 24) if ty[i] in (0x3B, 0x37)]
    res.ok("2-3 Poyos: two tanks, two moles", sorted(ty[i] for i in acts) == [0x37, 0x37, 0x3B, 0x3B], str(acts))
    rows = [(k, t, c, o, d) for (k, t), (_, c), (_, o), (_, d) in zip(l.values["typ"], l.values["cell"], l.values["obj"], l.values["dead"])]
    at = dict((r[0], r) for r in rows)
    _, t, c, o, d = at[495]
    res.ok("2-3 Poyos: the first hit kills none", all(o[i] != 0xFF and not d[i] & 0x80 for i in acts), "")
    drops = sorted(t[i] for i in range(20, 24) if o[i] != 0xFF)
    same = len(acts) - len({dict((r[0], r[2]) for r in rows)[200][i] for i in acts})     # (one cell, one mount: the other waits)
    res.ok("2-3 Poyos: their four mounts stay on the map (as many as pages / colors allow)", drops == [7, 7, 8, 8] if not same else len(drops) == 4 - same, str(drops))
    _, t, c, o, d = at[795]
    res.ok("2-3 Poyos: the second hit kills them all", all(o[i] == 0xFF or d[i] & 0x80 for i in acts), str([(o[i], d[i]) for i in acts]))
    return res


def poyo_ride_eval(logs, boot, tag):
    res = Result()
    l = logs.get("p_ride")
    if not res.ok("2-3 mounts: scenario ran", bool(l), ""):
        return res
    shots = [(k, [c[i] for i in range(20) if s[i] and z[i] and w[i] == 0]) for (k, s), (_, c), (_, z), (_, w) in
             zip(l.values["shot"], l.values["bcell"], l.values["st"], l.values["own"])]
    cells = [x[0] for k, x in shots if x and x[0] >> 4 == 5]
    res.ok("2-3 mounts: the Tank's shot rolls left along its row", len(set(cells)) >= 3 and cells == sorted(cells, reverse=True),
           str(_runs(cells)))
    first = max([k for k, x in shots if x] or [0])
    res.ok("2-3 mounts: one shot only in its 10 s, gone (exploded) within 3 s", 20 < first < 200, f"last seen {first}")
    cd = [b[0] for _, b in l.values["cd"]]
    res.ok("2-3 mounts: 600 frames between two shots", max(cd) in (149, 150) and cd[-1] < 70, f"{max(cd)}, {cd[-1]}")
    a0, a1 = l.value("from")[1], l.values["cell"][-1][1][1]
    dist = abs((a0 & 15) - (a1 & 15)) + abs((a0 >> 4) - (a1 >> 4))
    res.ok("2-3 mounts: the Mole comes out more than 3 cells away, its rider still on it", dist > 3 and l.values["ride"][-1][1][1] & 0x80,
           f"{a0:02X} -> {a1:02X}, {l.values['ride'][-1][1].hex()}")
    return res


# Seats arriving with two different Louies (P3 Red, P4 Green, P1 and P2 on foot), and every mix with 2-3's mounts: each
# mount keeps its own colors (Tank / Mole in the spare palette), on the map and once taken.
PO_LOUIE_FX = Fixture("s24_poyo_louies", stage=PO_STAGE, mounts=(-1, -1, 0, 1))
PO_MIX_FX = [Fixture(f"s24_poyo_mix{i}", stage=PO_STAGE, mounts=m) for i, m in
             enumerate([(8, 7, 0, 1), (0, 1, 7, 8), (3, 8, 5, 8), (7, 6, 7, 2)])]
PO_NEXT_FX = [Fixture("s6A_poyo_mix", stage=0x6A, mounts=(0, 1, 8, 7))]     # 2-7: no spare palette there (the Sun Mask)
PO_PEND, PO_PKIND, PO_PANY = 0x1E72C, 0x1E744, 0x1E75E     # $7F:E72C.. (reads / pokes count from $7E)
PO_SPRING = cell(4, 5)
PO_SFX = {"drill": 0x65, "hurt": 0x66, "shot": 0x5D}
PO_ACTOR = 20                            # an enemy's slot no enemy of the stage uses: !PEND of it


def _po_reads(k):
    return [[k, "read", n, a, c] for n, a, c in (("typ", 0x16C2, 24), ("obj", 0x17FA, 24), ("slot", 0x06DF, 0x60), ("ride", 0x1782, 4),
                                                 ("pal", 0x2A10, 0x100), ("cell", 0x16AA, 24), ("half", 0x0160, 32),
                                                 ("anim", 0x079F, 0x60))]


def po_calm():
    """2-3's enemies cannot die and neither shoot nor dig (!WSEEN of asm/sb1_enemies.asm, $7F:F788: 4 frames a step)."""
    return [[1, "poke", 0x1662 + x, 9] for x in range(5, 24)] + [[k, "poke", 0x1F788 + x, 0xFF] for k in range(160, 600, 20) for x in range(5, 24)]


def po_louie_scenarios():
    """A Tank left on (3, 5) and a Mole on (9, 9) (asm/poyo.asm !PEND), P1 / P2 walk onto them."""
    st = po_calm()
    # (its enemies, actors 5-8, held at the top middle: one that wanders into P2 as it gets on takes the Mole away)
    st += [[k, "poke", a + x, v] for k in range(200, 360, 4) for a, v in ((0x182A, 0x70), (0x1872, 0x30)) for x in range(5, 9)]
    st += [[k, "cell", cell(x, y), 0] for k in (205, 225) for x, y in ((1, 5), (2, 5), (3, 5), (9, 9), (10, 9), (11, 9))]
    for i, (c, kind) in enumerate(((cell(3, 5), 8), (cell(9, 9), 7))):
        st += [[208, "poke", PO_PEND + PO_ACTOR + i, c], [208, "poke", PO_PKIND + PO_ACTOR + i, kind]]
    st += [[208, "poke", PO_PANY, 1], [226, "place", 0, 1, 5], [226, "place", 1, 11, 9]]
    st += [[240, "pad", 0, "right", 32], [240, "pad", 1, "left", 32], [238, "shot", "drops"], [350, "shot", "taken"]]
    for k in (239, 350):
        st += _po_reads(k)
    return [Scenario("p_louies", 360, steps=st)]


def po_mix_scenarios():
    return [Scenario("p_mix", 235, steps=_po_reads(230) + [[230, "shot", "mix"]])]


def po_ride_anim_scenarios():
    """Riders' poses each way (P1 Tank, P2 Mole), then a dig, and every mount lost (the riders hit)."""
    st = po_calm()
    for i, d in enumerate(("right", "down", "left", "up")):
        st += [[260 + 30 * i, "pad", s, d, 8] for s in (0, 1)]
        st += [[285 + 30 * i, "read", n, a, c] for n, a, c in (("anim", 0x079F, 0x60), ("obj", 0x17FA, 24), ("dir", 0x1632, 4))]
    st += [[392, "pad", 1, "y", 4], [520, "burn", 10, 0], [600, "read", "ride2", 0x1782, 4]]
    return [Scenario("p_poses", 610, steps=st, invincible=False)]


def po_look_scenarios():
    """P1's Tank shoots (red while it cools down, green again after), P2's Mole digs, then both mounts are lost."""
    st = po_calm()
    st += [[205, "cell", cell(x, y), 0] for x, y in ((2, 1), (3, 1), (4, 1), (5, 1), (12, 1), (13, 2), (13, 3))]
    st += [[300, "pad", 0, "right", 4], [320, "pad", 0, "y", 4], [320, "pad", 1, "y", 4], [400, "poke", PO_TCD, 2],
           [450, "burn", 10, 0], [490, "read", "ride", 0x1782, 4]]
    for k in range(310, 560, 2):
        st += [[k, "read", n, a, c] for n, a, c in (("obj", 0x17FA, 24), ("anim", 0x079F, 0x60), ("type", 0x04FF, 0x60),
                                                    ("base", 0x1692, 24), ("pal", 0x06DF, 0x60), ("map", 0x2EEA, 0xC0))]
    return [Scenario("p_look", 565, steps=st, invincible=False)]


def po_look_eval(logs, boot, tag):
    res = Result()
    l = logs.get("p_look")
    if not res.ok("2-3 mounts' looks: scenario ran", bool(l), ""):
        return res
    rows = [(k, *[l.values[n][i][1] for n in ("obj", "anim", "type", "base", "pal", "map")]) for i, (k, _) in enumerate(l.values["obj"])]
    first = rows[0]
    tank, mole, p2 = first[1][19], first[1][20], first[1][1]
    cool = [(k, a[tank] - b[19], p[tank]) for k, o, a, t, b, p, m in rows if 340 <= k <= 396]
    res.ok("2-3 Tank cooling down: its red walk, in palette 0", all(5 <= a <= 8 and p == 0 for _, a, p in cool), str(cool[:1] + cool[-1:]))
    after = [(k, a[tank] - b[19], p[tank]) for k, o, a, t, b, p, m in rows if 425 <= k < 448]
    res.ok("2-3 Tank ready again: green", bool(after) and all(0 <= a <= 3 and 3 <= p <= 7 for _, a, p in after), str(after[:1] + after[-1:]))
    res.ok("2-3 Tank: red tiles and palette 0 never one without the other",
           all((5 <= a[tank] - b[19] <= 8) == (p[tank] == 0) for k, o, a, t, b, p, m in rows if k < 448), "")
    seq = _runs0([a[mole] - b[20] for k, o, a, t, b, p, m in rows if 324 <= k < 510])
    res.ok("2-3 Mole: drills, sinks, dust, rises, walks", seq == [5, 6, 7, 8, 0], str(seq))
    rom = open(engine.ROM, "rb").read()

    def hidden(m):
        at = m[p2] | m[p2 + 1] << 8 | m[p2 + 0x60] << 16
        return rom[(at & 0x3FFFFF):][:3] == bytes([1, 0, 0x40])
    hid = [k for k, o, a, t, b, p, m in rows if k < 560 and hidden(m)]
    res.ok("2-3 Mole: its rider is hidden from the sink to the end", bool(hid) and abs(hid[0] - 382) <= 8 and abs(hid[-1] - 500) <= 10 and
           len(hid) == (hid[-1] - hid[0]) // 2 + 1, f"{hid[:1]}-{hid[-1:]}")
    for n, s in (("Tank", 19),):
        puff = [k for k, o, a, t, b, p, m in rows if k >= 450 and t[tank] == 0 and a[tank] == 6 and p[tank] == 0]
        res.ok(f"2-3 {n} lost: the enemies' death puff", len(puff) >= 15, str(puff[:1] + puff[-1:]))
    res.ok("2-3 Tank lost: its rider is on foot", not l.value("ride")[0] & 0x80, l.value("ride").hex())
    return res


# The mounts' sounds on every stage (they are carried there): the three commands sent, their ARAM as built.
PO_SFX_FX = [Fixture(f"s{st:02X}_poyo", stage=st, mounts=PO_KINDS, ready=300) for st in STAGES if st != PO_STAGE]


def po_sfx_scenarios(w=0, sun=False, row=1, rival=False, walkers=False):
    # (1-7's boss comes first: w frames more; 2-7: the Sun Mask kept at the right middle, no wink / kiss: its bounce takes
    # the corners' Poyos)
    st = [[1, "poke", 0x1662 + x, 9] for x in range(5, 24)]
    if sun:
        st += [[k, "poke", 0x1E000 + i, v] for k in range(300, 600 + w, 4) for i, v in ((0x0B, 0xB8), (0x0D, 0x70), (0xB9, 0x7F))]
    if walkers:                      # its enemies (actors 5-10) held in the middle: they wander (3-1's flies over the soft
        st += [[k, "poke", a + x, 0x70] for k in range(1, 580 + w, 4) for a in (0x182A, 0x1872) for x in range(5, 11)]   # blocks) and reach the riders
    if rival:                        # 2-6: its rival (actor 4, the Magnet Bomber) held in the middle, its hits kept: it bombed
        st += [[k, x[0], 4, *x[1:]] for k in range(1, 580 + w, 4) for x in (("place", 7, 7),)]   # the riders
        st += [[k, "poke", 0x1662 + 4, 9] for k in range(1, 580 + w, 4)]
    # (row: the Tank's; 2-6's field starts at row 3, in 2-7's room a seat put at (1, 1) sits in the wall)
    st += [[k, "cell", cell(x, row), 0] for k in (205, 310) for x in range(2, 6)]
    st += [[315 + w, "place", 0, 1, row], [318 + w, "pad", 0, "right", 4], [330 + w, "pad", 0, "y", 4], [330 + w, "pad", 1, "y", 4],
           [360 + w, "pad", 0, "y", 4],     # (again: where the cell ahead is free the Tank is still stepping into it at 330)
           [520 + w, "burn", 10, 0], [570 + w, "dsplog"]]
    return [Scenario("p_sfx", 580 + w, steps=st, invincible=False)]


def po_sfx_eval(stage):
    def ev(logs, boot, tag):
        from sb6.features import poyo_sfx
        res = Result()
        l = logs.get("p_sfx")
        if not res.ok(f"mounts' sounds on ${stage:02X}: scenario ran", bool(l), ""):
            return res
        res.ok(f"mounts on ${stage:02X}: OAM within 128 entries", not l.values.get("overflow"), str(l.values.get("overflow", [])[:1]))
        for n, k in (("shot", 325), ("drill", 325), ("hurt", 515)):
            res.ok(f"mounts' sounds on ${stage:02X}: {n}", bool(_cmds(l, PO_SFX[n], k)), str(_cmds(l, PO_SFX[n])))
        aram = open(os.path.join(engine.OUT, f"{tag}.log_p_sfx_aram.bin"), "rb").read()
        blocks, entries = poyo_sfx.place(os.path.join(os.path.dirname(engine.ROM), "..", "assets", "sound"))
        bad = [f"{a:04X}" for a, d in blocks + entries if aram[a:a + len(d)] != d]
        res.ok(f"mounts' sounds on ${stage:02X}: samples, sequences, tables in ARAM", not bad, " ".join(bad))
        return res
    return ev


def po_spring_scenarios():
    """A Mole left on the spring (4, 5): P1 takes it, the spring stays one; then jumps from the four sides come back on
    the other side of the arena."""
    st = po_calm()
    st += [[k, "cell", cell(x, 5), 0] for k in (205, 225) for x in range(1, 4)]
    st += [[208, "poke", PO_PEND + PO_ACTOR, PO_SPRING], [208, "poke", PO_PKIND + PO_ACTOR, 7], [208, "poke", PO_PANY, 1]]
    st += [[226, "place", 0, 2, 5]] + [[k, "read", "bit", 0x1152 + PO_SPRING, 1] for k in range(190, 350, 4)]
    for k in range(190, 560, 2):
        st += [[k, "read", "cell", 0x16AA, 4], [k, "read", "ride", 0x1782, 4], [k, "read", "h", 0x0680, 0x60]]
    st += [[3, "read", "obj", 0x17FA, 24], [240, "pad", 0, "right", 34], [370, "place", 0, 2, 5], [376, "pad", 0, "right", 40]]
    out = [Scenario("p_spring", 560, steps=st)]
    for d, (x, y) in dict(right=(10, 5), left=(4, 5), down=(7, 8), up=(7, 4)).items():
        st = po_calm() + [[200, "place", 0, x, y], [201, "pad", 0, d, 160]]
        st += [[k, "read", "cell", 0x16AA, 4] for k in range(195, 500, 3)]
        out.append(Scenario(f"p_jump_{d}", 505, steps=st))
    return out


def _po_colors(rom, kind):
    """The 8 colors of a mount's palette."""
    from sb6.features import poyo
    from sb6.romlib import off
    if kind in (7, 8):
        return b"".join(struct.pack("<H", w) for w in [poyo.OUTLINE] + [poyo._word(*c) for c in poyo.COLORS[1:]])
    a = off(0x818000) + 2 * (rom[off(0x80C40B) + kind] - 1)
    a = off(0x810000 | rom[a] | rom[a + 1] << 8) + 4
    return bytes(rom[a:a + 16])


def _po_mounts(l, i):
    """[(actor, kind, in its own colors)] of the mounts (actors 19 up) of the i-th _po_reads."""
    rom = open(engine.ROM, "rb").read()
    v = {n: l.values[n][i][1] for n in ("typ", "obj", "slot", "pal", "half")}
    out = []
    for a in range(19, 24):
        if v["obj"][a] >= 0x80 or v["typ"][a] > 8:
            continue
        kind, slot, half = v["typ"][a], v["slot"][v["obj"][a]], v["half"][a]
        if slot > 7:
            out.append((a, kind, False))
            continue
        p = v["pal"][32 * slot:32 * slot + 32]
        got = p[16:32] if half != 2 else p[16:18] + p[2:16]
        out.append((a, kind, bytes(got) == _po_colors(rom, kind)))
    return out


def po_louie_eval(logs, boot, tag):
    res = Result()
    l = logs.get("p_louies")
    if not res.ok("2-3 with two Louies: scenario ran", bool(l), ""):
        return res
    for i, when in enumerate(("mounts on the map", "mounts taken")):
        m = _po_mounts(l, i)
        res.ok(f"2-3 with two Louies, {when}: Red, Green, Tank, Mole", sorted(k for _, k, _ in m) == [0, 1, 7, 8], str(m))
        res.ok(f"2-3 with two Louies, {when}: each in its own colors", bool(m) and all(g for *_, g in m), str(m))
    ride = l.values["ride"][1][1]
    res.ok("2-3: P1 and P2 ride the mounts they walked onto", all(r & 0x80 for r in ride), ride.hex())
    obj, anim = l.values["obj"][1][1], l.values["anim"][1][1]
    res.ok("2-3: their riders' poses are the mine cart's ($23-$26)", all(0x23 <= anim[obj[s]] <= 0x26 for s in (0, 1)),
           " ".join(f"{anim[obj[s]]:02X}" for s in (0, 1)))
    bad = [(k, g, i) for k, g, i in l.reqs if 238 < k < 350 and g == 2 and (i == 0x1F or 0x28 <= i <= 0x30)]
    res.ok("2-3: no sound when a Tank / a Mole is taken", not bad, str(bad))
    return res


def po_mix_eval(want, same):
    def ev(logs, boot, tag):
        res = Result()
        l = logs.get("p_mix")
        if not res.ok(f"mounts {want}: scenario ran", bool(l), ""):
            return res
        m = _po_mounts(l, 0)
        res.ok(f"mounts {want}: four mounts", len(m) == 4, str(m))
        if same:
            res.ok(f"mounts {want}: nobody's changed", sorted(k for _, k, _ in m) == sorted(want), str(m))
        res.ok(f"mounts {want}: each in its own colors", bool(m) and all(g for *_, g in m), str(m))
        return res
    return ev


def po_ride_anim_eval(logs, boot, tag):
    res = Result()
    l = logs.get("p_poses")
    if not res.ok("2-3 riders: scenario ran", bool(l), ""):
        return res
    obj = l.values["obj"][0][1]
    got = [[a[obj[s]] for _, a in l.values["anim"]] for s in (0, 1)]
    dirs = [[d[s] for _, d in l.values["dir"]] for s in (0, 1)]
    res.ok("2-3 riders: walk each way", dirs == [[1, 2, 3, 4]] * 2, str(dirs))
    res.ok("2-3 riders: the mine cart pose of each way", got == [[0x23, 0x24, 0x25, 0x26]] * 2, str(got))
    res.ok("2-3: the Mole's drill sound", bool([k for k in _cmds(l, PO_SFX["drill"], 390) if k < 410]), "")
    res.ok("2-3: no Black Louie's sound for the Mole", not [k for k, g, i in l.reqs if 390 < k < 410 and (g, i) == SND_BLACK], "")
    res.ok("2-3: a mount lost plays its own sound, not the Louies'", bool(_cmds(l, PO_SFX["hurt"], 515)) and
           not [k for k, g, i in l.reqs if k >= 515 and (g, i) == (2, 0x22)],
           f"{_cmds(l, PO_SFX['hurt'], 515)} {[(k, g, i) for k, g, i in l.reqs if k >= 515]}")
    return res


def po_spring_eval(logs, boot, tag):
    res = Result()
    l = logs.get("p_spring")
    if not res.ok("2-3 spring under a mount: scenario ran", bool(l), ""):
        return res
    bits = [(k, b[0]) for k, b in l.values["bit"]]
    res.ok("2-3 spring under a mount: a mount was left there", any(b & 0x80 for _, b in bits), str([f"{b:02X}" for b in _runs0([b for _, b in bits])]))
    ride = dict((k, v[0]) for k, v in l.values["ride"])
    res.ok("2-3 spring under a mount: P1 took it", any(ride[k] & 0x80 for k in ride if k > 240), "")
    res.ok("2-3 spring under a mount: still a spring afterwards", bits[-1][1] & 0xA0 == 0x20, f"{bits[-1][1]:02X}")
    o = l.value("obj")[0]
    hs = [h[o] for k, h in l.values["h"] if k > 376]
    res.ok("2-3 spring under a mount: P1 jumps on it", max(hs) >= 8, str(max(hs)))
    return _po_jumps(logs, res)


def po_jump_eval(logs, boot, tag):
    return _po_jumps(logs, Result())


def _po_jumps(logs, res):
    for d in ("right", "left", "down", "up"):
        j = logs.get(f"p_jump_{d}")
        if not j:
            continue
        cells = [c[0] for _, c in j.values["cell"]]
        axis = (lambda c: c & 15) if d in ("right", "left") else (lambda c: c >> 4)
        steps = [axis(b) - axis(a) for a, b in zip(cells, cells[1:]) if axis(a) != axis(b)]
        end = cells[-1]
        res.ok(f"2-3 spring {d}: out of the arena and back on the other side", any(abs(s) > 5 for s in steps) and
               1 <= end & 15 <= 13 and 1 <= end >> 4 <= 11, " ".join(f"{c:02X}" for c in _runs0(cells)))
    return res


def _runs0(x):
    return [a for i, a in enumerate(x) if not i or x[i - 1] != a]


# 2-4's hidden enemies (asm/w24.asm, features/world2.py): RoboDash $0F and SB6 Unity's RedMech / Munchie / Blocker
# ($40-$42) wait in soft blocks: state !HST $7F:EA00 + actor ($80 at the start, $81 in its block, $82 block gone, $83
# shield, 0 out); hidden = mapping low byte $049F+obj 0 every frame; shield = $15A2 bits 2-3 (no flames, no contact)
W24_STAGE, W24_TYPES, W24_HST = 0x27, (0x0F, 0x40, 0x41, 0x42), 0x1EA00
W24_OPEN, W24_TO = 150, 1400                   # the hidden ones' blocks go at W24_OPEN


def w24_fx():
    return stage_fx(W24_STAGE)


def w24_scenarios():
    st = [[k, "read", "hst", W24_HST, 24] for k in list(range(40, 460)) + list(range(460, W24_TO, 20))]
    st += [[k, "read", "cell", 0x16AA, 24] for k in range(40, W24_TO, 20)]
    st += [[100, "read", "typ", 0x16C2, 24], [100, "read", "obj", 0x17FA, 24], [100, "read", "map", 0x1052, 0xD0],
           [100, "read", "item", 0x145A, 0xD0], [100, "read", "enemy", 0x1152, 0xD0]]
    st += [[k, "read", "mp", 0x049F, 0x60] for k in range(60, 460)] + [[k, "read", "ox", 0x055F, 0x60] for k in range(60, W24_OPEN)]
    st += [[k, "read", "sh", 0x15A2, 24] for k in range(60, 460)]
    st += [[k, "read", "m", 0x1052, 0xD0] for k in range(W24_OPEN + 10, W24_TO, 10)]
    st += [[k, "read", "bomb", 0x0E40, 0xA0] for k in range(W24_OPEN + 10, W24_TO, 2)]   # (bomb slots: fuse ... type $0ECC)
    st += [[W24_OPEN, "actor_free", a] for a in range(5, 10)]      # (actors 5-9: the 5 roots' order; each one's block gone, and the
                                                                    # soft blocks next to it: room to walk)
    return [Scenario("w24_hidden", W24_TO, steps=st)]


def w24_eval(logs, boot, tag):
    from sb6.features import world2 as W
    res = Result()
    l = logs.get("w24_hidden")
    if not res.ok("2-4 hidden enemies: scenario ran", bool(l), "no log"):
        return res
    typ, obj = l.value("typ"), l.value("obj")
    ours = [a for a in range(5, 24) if typ[a] in W24_TYPES and obj[a] != 0xFF]
    res.ok("2-4: 5 enemies (2 RoboDash, a RedMech, a Munchie, a Blocker)", sorted(typ[a] for a in ours) == sorted(W24_TYPES + (0x0F,)),
           " ".join(f"{typ[a]:02X}" for a in ours))
    hst = dict(l.values["hst"])
    cells = dict(l.values["cell"])
    c100 = cells[100]
    m, item = l.value("map"), l.value("item")
    placed = [c100[a] for a in ours]
    far = [min(abs((c & 15) - x) + abs((c >> 4) - y) for x, y in ((1, 1), (13, 1), (1, 11), (13, 11))) for c in placed]
    res.ok("2-4: by frame 100 each one is in a soft block of its own, no item there, >= 6 cells from every corner",
           all(hst[100][a] == 0x81 for a in ours) and len(set(placed)) == len(placed)
           and all(m[c] & 0x30 == 0x30 and not item[c] for c in placed) and min(far) >= W.HIDDEN_FAR,
           " ".join(f"{a}:{hst[100][a]:02X}@{c100[a]:02X}" for a in ours) + f", nearest corner {min(far)}")
    mp = [(k, v) for k, v in l.values["mp"]]
    ox = dict(l.values["ox"])
    shown = [k for k, v in mp if k < W24_OPEN and any(v[obj[a]] and ox[k][obj[a] + 1] == 0 for a in ours)]
    res.ok("2-4: never drawn while hidden (mapping 0 or x past 255: the stage's intro, frames 60-150)", not shown, f"drawn at {shown[:5]}")
    sh = dict(l.values["sh"])
    res.ok("2-4: no contact, no flames while hidden ($15A2 bits 2-3, once their routine runs)",
           all(sh[k][a] & 0x0C == 0x0C for k in range(60, W24_OPEN) for a in ours if hst[k][a] & 0x80))
    def first(a, v):
        return min([k for k, h in hst.items() if k > W24_OPEN and h[a] == v] or [0])
    out = {a: (first(a, 0x82), first(a, 0x83), first(a, 0x00)) for a in ours}
    res.ok(f"2-4: the block gone, out {W.HIDDEN_WAIT} frames later, shielded {W.HIDDEN_SHIELD} frames",
           all(b and abs(c - b - W.HIDDEN_WAIT) <= 2 and abs(d - c - W.HIDDEN_SHIELD) <= 2 for b, c, d in out.values()),
           " ".join(f"{a}:{b}/{c}/{d}" for a, (b, c, d) in out.items()))
    blink = []
    for a in ours:
        _, c, d = out[a]
        seq = [bool(v[obj[a]]) for k, v in mp if c + 1 <= k < d - 1]
        blink.append(sum(1 for i in range(1, len(seq)) if seq[i] != seq[i - 1]))
    res.ok("2-4: blinks while shielded (drawn every other 4 frames), never with contact", all(n >= 20 for n in blink)
           and all(sh[k][a] & 0x08 for a in ours for k in range(out[a][1] + 1, min(out[a][2] - 1, 460))), str(blink))
    res.ok("2-4: once out, contact and flames again", all(not sh[k][a] & 0x08 for a in ours for k in range(out[a][2] + 2, 460)
                                                          if typ[a] != 0x40))
    moved = [a for a in ours if len({v[a] for k, v in cells.items() if k > W24_OPEN + W.HIDDEN_WAIT}) > 3]
    res.ok("2-4: every one walks once out", len(moved) == len(ours), f"{moved}")
    maps = sorted(l.values["m"])
    soft = [(k, sum(1 for v in x if v & 0x30 == 0x30)) for k, x in maps]
    grew = any(b[1] > a[1] for a, b in zip(soft, soft[1:]))
    res.ok("2-4: a Blocker drops a soft block where it turns", grew, str(soft[:12]))
    fire = [k for k, x in maps if sum(1 for v in x if v & 7 and not v & 0x80) >= 5]
    res.ok("2-4: a RedMech explodes (its ability: flames)", bool(fire), f"{fire[:3]}")
    red = [a for a in ours if typ[a] == 0x40]                     # (RedMechaBomb)
    booms = {(b[0x8C + i], b[0x28 + i]) for _, b in l.values.get("bomb", []) for i in range(20) if b[0x28 + i] in red}
    res.ok("2-4: the RedMech's explosion is a pierce bomb's (bomb type $10: through soft blocks)",
           bool(booms) and all(t & 0x10 for t, _ in booms), f"{sorted(booms)}")
    return res


# 2-5 (features/world2.py; asm/w24.asm sb6_pika / sb6_kura, asm/world2.asm w25_light): 2 Pikarin $43, 2 Kuragarin $44.
# w25_sight: every soft block cleared at W25_CLEAR; on a cell's center ($164A = $10 the frame after it picks a way) one in
# line with a player does not go after it (it sometimes takes another way: no vision); energized (!WSPD $7F:F770 +
# actor = 1, twice as fast) = a Kuragarin while lit, a Pikarin while dark (!LIGHT, toggled here by a flame poked on the
# switch at W25_TOGGLE). w25_switch: real bombs on the switch toggle the light, its metatile and the darkness (SB5's
# Battle stage 4 without its spotlights: color math on BG2 / BG3 / the backdrop outside window 1, HDMA channel 7's table =
# the HUD's lines). w25_fragile: a player on a fragile cell cracks it, the second time a hole (a wall) with
# zone 3's crack (SFX $68 on sample $2C, features/portal_sfx.py CRACK_*).
W25_STAGE, W25_TYPES, W25_SPD, W25_TO, W25_CLEAR = 0x25, (0x43, 0x43, 0x44, 0x44), 0x1F770, 1400, 160
W25_TOGGLE = (600, 1000)
W25_LIGHT = 0x1EAA4
W25_TAB = (W25_CLEAR + 20, W25_CLEAR + 80)     # frames whose window table is read (dark)


def w25_fx():
    return stage_fx(W25_STAGE)


def _w25_clear():
    return [[W25_CLEAR, "cell", cell(x, y), 0] for x in range(1, 14) for y in range(1, 12) if (x & 1 or y & 1)
            and (x, y) != (7, 1)]


def w25_scenarios():
    from sb6.features import world2 as W
    sw = cell(*W.SWITCH5)
    st = _w25_clear()
    st += [[k, "read", "map", 0x1052, 0xD0] for k in range(W25_CLEAR + 1, W25_TO)]
    for k in range(40, W25_TO):
        st += [[k, "read", "cell", 0x16AA, 24], [k, "read", "way", 0x1632, 24], [k, "read", "step", 0x164A, 24],
               [k, "read", "spd", W25_SPD, 24], [k, "read", "light", W25_LIGHT, 1], [k, "read", "x", 0x182A, 24],
               [k, "read", "y", 0x1872, 24]]
    for t in W25_TOGGLE:
        st += [[t, "cell", sw, 0x05], [t + 3, "cell", sw, 0]]
    st += [[100, "read", "typ", 0x16C2, 24], [100, "read", "obj", 0x17FA, 24], [1, "invincible", 1]]
    sws = [[1, "invincible", 1]] + _w25_clear()
    sws += [[k, "read", "light", W25_LIGHT, 1] for k in range(1, 700)]
    sws += [[k, "read7e", "sw", 0x2400 + sw, 1] for k in range(1, 700, 2)]
    sws += [[k, "read", "math", 0x0308, 16] for k in range(1, 700)]
    sws += [[k, "read", "ch", 0x033E, 1] for k in range(1, 700)]
    sws += [[k, "readio", "hp", 0x4370, 8] for k in range(*W25_TAB)]
    sws += [[W25_CLEAR + 10, "blast", 0, sw], [W25_CLEAR + 260, "blast", 0, sw],
            [W25_CLEAR + 5, "shot", "dark"], [W25_CLEAR + 200, "shot", "lit"]]
    sws += [[k, "poke", 0x1662 + a, 9] for a in range(5, 24) for k in range(W25_CLEAR, 700, 50)]   # (enemies kept)
    fr = cell(*W.FRAGILE5[0])
    frs = [[1, "invincible", 1]] + _w25_clear()
    fx, fy = W.FRAGILE5[0]                       # (a column between hard blocks: the seat walks over it, down then up)
    if fx % 2 == 0 or fy in (1, 11):
        raise ValueError("w25_fragile: FRAGILE5[0] must be on an odd column, not on the first / last row")
    frs += [[W25_CLEAR + 10, "place", 0, fx, fy - 1], [W25_CLEAR + 12, "pad", 0, "down", 40],
            [W25_CLEAR + 60, "pad", 0, "up", 40]]
    frs += [[W25_CLEAR + 50, "dsplog"]]
    frs += [[k, "read", "fcol", 0x1052 + fr, 1] for k in range(1, W25_CLEAR + 160, 5)]
    frs += [[k, "read7e", "fmt", 0x2400 + fr, 1] for k in range(1, W25_CLEAR + 160, 5)]
    frs += [[W25_CLEAR + 150, "shot", "fragile"]]
    return [Scenario("w25_sight", W25_TO, steps=st), Scenario("w25_switch", 700, steps=sws),
            Scenario("w25_fragile", W25_CLEAR + 160, steps=frs)]


def _w25_way(c, p, m):
    """the way (1 right, 2 down, 3 left, 4 up) from cell c to cell p in its row / column 10 cells or less away with
    nothing between that stops a flame (map m), else 0"""
    if c == p:
        return 0
    if c >> 4 == p >> 4 and abs((p & 15) - (c & 15)) <= 10:
        w, d = (1, 1) if p > c else (3, -1)
    elif c & 15 == p & 15 and abs((p >> 4) - (c >> 4)) <= 10:
        w, d = (2, 16) if p > c else (4, -16)
    else:
        return 0
    return w if all(not m[x] & 0xA8 for x in range(c + d, p, d)) else 0


def w25_eval(logs, boot, tag):
    from sb6.features import explosions as X
    res = Result()
    l = logs.get("w25_sight")
    if not res.ok("2-5 enemies: scenario ran", bool(l), "no log"):
        return res
    typ, obj = l.value("typ"), l.value("obj")
    ours = [a for a in range(5, 24) if typ[a] in W25_TYPES and obj[a] != 0xFF]
    res.ok("2-5: 4 enemies (2 Pikarin $43, 2 Kuragarin $44)", sorted(typ[a] for a in ours) == sorted(W25_TYPES),
           " ".join(f"{typ[a]:02X}" for a in ours))
    cells, ways, steps, spd, maps, light, xs, ys = (dict(l.values[n]) for n in ("cell", "way", "step", "spd", "map", "light", "x", "y"))
    frames = sorted(cells)
    moved = [a for a in ours if len({cells[k][a] for k in frames}) > 5]
    res.ok("2-5: every one walks (more than 5 cells, the soft blocks gone)", len(moved) == len(ours), f"{moved} of {ours}")
    seen = {0x43: [0, 0], 0x44: [0, 0]}                 # [chose a way in line with a player, went to the player]
    bad = []
    for k in frames[1:]:
        for a in ours:
            if k - 1 not in maps or steps[k][a] != 0x10 or k - 1 not in steps or steps[k - 1][a] == 0x10:
                continue
            c = cells[k - 1][a]
            want = {_w25_way(c, cells[k - 1][s], maps[k - 1]) for s in range(4)} - {0}
            if not want:
                continue
            seen[typ[a]][0] += 1
            if ways[k][a] in want:
                seen[typ[a]][1] += 1
            elif len(bad) < 6:
                bad.append(f"{k}:{a}@{c:02X} way {ways[k][a]} want {sorted(want)}")
    for t, name in ((0x43, "Pikarin"), (0x44, "Kuragarin")):
        n, ok = seen[t]
        res.ok(f"2-5 {name}: on a cell, a player in line is not followed (another way taken at least once)",
               n >= 2 and ok < n, f"{ok} of {n} toward the player")
    lt = [light[k][0] for k in frames]
    flips = [k for k in frames[1:] if light[k] != light[k - 1]]
    res.ok("2-5 light: dark at the start, a flame on the switch toggles it (twice here)", lt[0] == 0 and len(flips) == 2
           and all(t <= f <= t + 3 for t, f in zip(W25_TOGGLE, flips)), f"start {lt[0]}, toggled at {flips}")
    for t, name, on in ((0x43, "Pikarin", 0), (0x44, "Kuragarin", 1)):
        mine = [a for a in ours if typ[a] == t]
        wrong = [(k, a) for k in frames if k >= 100 for a in mine
                 if spd[k][a] != (light[k][0] == on) and spd[k][a] != (light[k - 1][0] == on)]
        res.ok(f"2-5 {name}: energized (!WSPD 1) {'while lit' if on else 'while dark'}, else not", not wrong and mine != [],
               f"{wrong[:4]}")
        dist = {0: [0, 0], 1: [0, 0]}
        for k in frames[1:]:
            for a in mine:
                if spd[k][a] == spd[k - 1][a] and cells[k][a] != 0:
                    d = abs(xs[k][a] - xs[k - 1][a]) + abs(ys[k][a] - ys[k - 1][a])
                    if d < 8:
                        dist[spd[k][a]][0] += d
                        dist[spd[k][a]][1] += 1
        v = {e: dist[e][0] / dist[e][1] if dist[e][1] else 0 for e in (0, 1)}
        res.ok(f"2-5 {name}: energized it walks twice as fast (pixels a frame)", v[0] > 0 and 1.7 <= v[1] / v[0] <= 2.3,
               f"{v[0]:.2f} / {v[1]:.2f}")
    l = logs.get("w25_switch")
    if not res.ok("2-5 switch: scenario ran", bool(l), "no log"):
        return res
    light, sw = dict(l.values["light"]), dict(l.values["sw"])
    fr = sorted(light)
    flips = [k for k in fr[1:] if light[k] != light[k - 1]]
    res.ok("2-5 switch: each bomb whose flame reaches it toggles the light (dark -> lit -> dark)", len(flips) == 2
           and light[fr[0]][0] == 0 and light[fr[-1]][0] == 0, f"toggled at {flips}")
    ids = {k: v[0] for k, v in sw.items()}
    pic = {light[k][0]: set() for k in ids}
    for k, i in ids.items():
        if all(abs(k - f) > 3 for f in flips):
            pic[light[k][0]].add(i)
    res.ok("2-5 switch: its picture follows the light (one metatile lit, another dark)", len(pic.get(0, ())) == 1
           and len(pic.get(1, ())) == 1 and pic[0] != pic[1], str(pic))
    from sb6.features import world2 as W, hud as H
    math_, ch = dict(l.values["math"]), dict(l.values["ch"])
    bad = []
    for k in sorted(math_):
        if any(abs(k - f) <= 3 for f in flips) or k < 4:
            continue
        m = math_[k]
        dark = (m[0] & 0xF0 == 0x20 and m[11] == 0x20 and m[12] == 0xA2 and list(m[13:16]) == [W.DARK_SUB] * 3
                and ch[k][0] & 0x80 != 0)
        if dark != (light[k][0] == 0) and len(bad) < 4:
            bad.append(f"{k} light {light[k][0]}: {m.hex()} 033E {ch[k].hex()}")
    res.ok("2-5 darkness (SB5's Battle stage 4): dark = the fixed color subtracted from BG2 / the backdrop (BG3's texts lit) outside "
           "window 1 (HDMA channel 7 on), lit = none", not bad, "; ".join(bad))
    hp = dict(l.values["hp"])
    rom = open(engine.ROM, "rb").read()
    bad = []
    for k in sorted(hp):
        v = hp[k]
        a = v[2] | v[3] << 8 | v[4] << 16           # ($4372-$4373, $4374 the table's bank, $4377 the pairs')
        o = ((a >> 16) & 0x3F) << 16 | (a & 0xFFFF)
        ents, i = [], o
        while rom[i] and len(ents) < 8:
            p_ = (v[7] & 0x3F) << 16 | rom[i + 1] | rom[i + 2] << 8
            ents.append((rom[i], tuple(rom[p_:p_ + 2])))
            i += 3
        want = [(W.DARK_HUD[0], (0, 0xFF)), (W.DARK_HUD[1], (H.TAB_X, H.TAB_X + H.TAB_W - 1))]
        ok = (v[0] & 0x40 and ents[:2] == want and sum(c & 0x7F for c, _ in ents) == 224
              and all(pr == (0xFF, 0) for _, pr in ents[2:]))
        if not ok and len(bad) < 3:
            bad.append(f"{k}: {v.hex()} {ents}")
    res.ok("2-5 darkness (no spotlights): window 1 per line = the HUD's lines and the lives tab only (HDMA 7, indirect, "
           "224 lines): the field dark everywhere", hp and not bad, "; ".join(bad))
    l = logs.get("w25_fragile")
    if not res.ok("2-5 fragile floor: scenario ran", bool(l), "no log"):
        return res
    col, mt = dict(l.values["fcol"]), dict(l.values["fmt"])
    t1, t2 = W25_CLEAR + 30, W25_CLEAR + 150
    m0, m1, m2 = mt[1][0], mt[min(mt, key=lambda k: abs(k - t1))][0], mt[min(mt, key=lambda k: abs(k - t2))][0]
    res.ok("2-5 fragile floor: cracked after one visit, a hole after the second (3 metatiles)", len({m0, m1, m2}) == 3,
           f"{m0:02X} {m1:02X} {m2:02X}")
    res.ok("2-5 fragile floor: floor until the second visit, then a wall", col[1] == b"\x40" or col[1] == b"\x00",
           f"{col[1].hex()} -> {col[max(col)].hex()}")
    res.ok("2-5 fragile floor: the hole is a wall ($80)", col[max(col)][0] & 0x80 != 0, col[max(col)].hex())
    from sb6.features import portal_sfx as PS
    asks = [k for k, g, i in l.reqs if (g, i) == (2, 0x60)]
    sent = [k for k, c in l.cmds if c == PS.CRACK_CMD]
    regs, kon = {}, []
    for k, cyc, r_, x in l.dsp:
        regs[r_] = x
        if r_ == 0x4C and x and asks and k >= asks[0]:
            kon += [(k, regs.get(16 * n + 4)) for n in range(8) if x >> n & 1]
    res.ok("2-5 fragile floor: the hole plays zone 3's crack (SFX $68, a voice keyed on with sample $2C), once",
           len(asks) == 1 and sent and sent[0] - asks[0] <= 2 and any(s_ == 0x2C and k - asks[0] <= 6 for k, s_ in kon),
           f"asked {asks}, sent {sent}, key-ons {kon[:6]}")
    return res


def w2_eval(logs, boot, tag):
    from sb6.features import world2 as W
    res = Result()
    for name, m, way, start, path in _w2_lanes():
        for kind in ("pull", "soft", "away"):
            l = logs.get(f"w_{kind}_{name}")
            got = _path(l) if l else []
            want = path if kind == "pull" else path[:1]
            what = {"pull": f"facing it, a bomb {W2_DIST} cells away rolls to it and stops next to it",
                    "soft": "a soft block in the way: the bomb stays", "away": "facing another way: the bomb stays"}[kind]
            res.ok(f"2-1 magnet {name}: {what}", got == want,
                   " ".join(f"{c:02X}" for c in got) + f" (want {' '.join(f'{c:02X}' for c in want)})")
    l = logs.get("w_turn")
    ways = [l.value(f"way{n}")[0] for n in range(4)] if l else []
    res.ok("2-1 magnet: each explosion that reaches it turns it a quarter clockwise", ways == [1, 2, 3, 0], str(ways))
    ids = [l.value(f"id{n}")[0] for n in range(4)] if l else []
    res.ok("2-1 magnet: its metatile on the field is the way it faces", ids == [W.MAGNET_ID + w for w in ways], str(ids))
    walls = [l.value(f"wall{n}")[0] for n in range(4)] if l else []
    res.ok("2-1 magnet: still a hard block", walls == [0x80] * 4, str(walls))
    for name in ("w_enemy", "w_enemy_hit"):
        l = logs.get(name + "0")
        for v in range(W2_TRIES):
            t = logs.get(f"{name}{v}")
            at = [x for x in range(5, 24) if t and t.value("types")[x] == W2_BOMB_TYPE]
            if at and any(s[at[0]] & 4 for k, s in t.values["state"] if k < 130):
                l = t
                break
        if not l:
            res.ok(f"2-1 bomb enemy: {name} ran", False, "no log")
            continue
        ty = l.value("types")
        act = [x for x in range(5, 24) if ty[x] == W2_BOMB_TYPE]
        res.ok("2-1 bomb enemy: exactly one (type $0B)", len(act) == 1, ty.hex())
        if len(act) != 1:
            continue
        a = act[0]
        state = [(k, v[a]) for k, v in l.values["state"]]
        safe = [k for k, v in state if v & 4]
        booms = [k for (k, b), (_, o) in zip(l.values["boom"], l.values["own"]) if any(b[i] and o[i] == a for i in range(20))]
        gone = [k for k, v in l.values["acts"] if v[a] == 0xFF]
        res.ok("2-1 bomb enemy: it becomes a bomb, explodes by itself (an explosion of its own)", bool(booms),
               f"immune {safe[0] if safe else '-'}-{safe[-1] if safe else '-'}, explosion {booms[:1]}")
        if name == "w_enemy":
            res.ok("2-1 bomb enemy: immune from the transformation to the last flame, then not",
                   bool(safe and booms) and safe[0] < booms[0] - 40 and safe[-1] >= booms[-1] - 4 and safe[-1] < state[-1][0],
                   f"immune {safe[:1]}-{safe[-1:]}, explosion {booms[:1]}-{booms[-1:]}")
            res.ok("2-1 bomb enemy: it comes back and nobody's bomb count changes",
                   not gone and all(not any(v) for _, v in l.values["seats"]), f"gone {gone[:1]}")
        else:
            hp = dict((k, v[a]) for k, v in l.values["hp"])
            h0 = l.value("hp0")[a]
            hit = [k for k in safe if hp[k] != h0]
            res.ok("2-1 bomb enemy: burnt all along while it is a bomb: no HP lost",
                   bool(safe) and not hit and not any(k < safe[-1] for k in gone), f"HP {h0}, lost at {hit[:2]}, gone {gone[:1]}")
            res.ok("2-1 bomb enemy: burnt before / after, it dies", bool(gone) or any(hp[k] != h0 for k in hp if not safe or k > safe[-1]),
                   f"gone {gone[:1]}")
    return res


def _bomb_reads(k0, k1, every=2):
    return [[k, "read", "bombs", 0x0E2C, 0x78] for k in range(k0, k1, every)]


def _bombs(l):
    """[(k, [(slot, owner, cell, motion, obj)] of the live bombs)] from the "bombs" reads ($0E2C + 6 arrays)."""
    out = []
    for k, b in l.values.get("bombs", []):
        live = [(i, b[0x3C + i], b[0x50 + i], b[0x64 + i], b[i]) for i in range(20) if b[0x14 + i]]
        out.append((k, live))
    return out


def _magnet_pull(name, d, soft=False):
    """P1 takes the clock (every enemy frozen), then stands MAG_DIST cells from a frozen enemy that lies in direction
    d (qa.lua `align`: the line cleared, no other enemy in P1's row / column; soft: a soft block in its middle) and
    drops a magnet bomb."""
    st = [[1, "poke", 0x4ED5, B_MAGNET], [2, "item", 0, 0x08, 1], [4, "pad", 0, "right", 16],
          [40, "align", 0, d, MAG_DIST], [42, "read", "at", 0x16AA, 1]]
    if soft:
        st.append([41, "soft_mid", 0])
    st += [[50, "pad", 0, "a", 3]] + _bomb_reads(52, 170)
    return Scenario(name, 170, steps=st)


def _path(l, seat=0):
    path = []
    for k, live in _bombs(l):
        for i, owner, c, mo, obj in live:
            if owner == seat and (not path or path[-1] != c):
                path.append(c)
    return path


def magnet_scenarios():
    sc = [_magnet_pull(f"m_pull_{DIRS[d]}", d) for d in range(4)]
    sc.append(_magnet_pull("m_blocked", 0, soft=True))
    # the item: P1 walks onto item $0F, then drops a bomb (no enemy left to pull it)
    st = arenas() + [[1, "burn", 20], [4, "item", 0, 0x0F, 1], [6, "pad", 0, "right", 16], [40, "read", "ab", 0x4ED5, 4],
                     [96, "pad", 0, "a", 3], [104, "read", "bombs", 0x0E2C, 0x78], [104, "read", "anims", 0x079F, 0x60]]
    st += [[k, "readoam", "oam"] for k in range(104, 170)]
    sc.append(Scenario("m_item", 170, steps=st))
    # two bombs out: only the first is a magnet bomb (like SB5's search bomb), the second a normal one
    st = arenas() + [[1, "burn", 20], [1, "poke", 0x4ED5, B_MAGNET], [1, "poke", 0x4EBD, 2], [96, "pad", 0, "a", 3],
                     [100, "pad", 0, "right", 16], [124, "pad", 0, "a", 3], [130, "read", "bombs", 0x0E2C, 0x78],
                     [130, "read", "anims", 0x079F, 0x60], [130, "read", "mag", MAG, 20]]
    sc.append(Scenario("m_second", 132, steps=st))
    # the control bomb's frames, the search bomb's, the enemy death puff (none of the magnet bomb's tiles)
    st = arenas() + [[1, "poke", 0x4ED5, B_REMOTE], [6, "pad", 0, "a", 3]] + [[k, "readoam", "oam"] for k in range(10, 60)]
    sc.append(Scenario("m_control", 60, steps=st))
    st = arenas() + [[1, "burn", 20], [1, "poke", 0x4ED5, 0x40], [96, "pad", 0, "a", 3]]   # (no enemy left to chase)
    st += [[k, "readoam", "oam"] for k in range(100, 160)]
    sc.append(Scenario("m_search", 160, steps=st))
    sc.append(Scenario("m_puff", 60, steps=[[5, "burn", 30]] + [[k, "readoam", "oam"] for k in range(5, 60)]))
    return sc


# A magnet bomb next to its owner riding a Louie (LA_FX, P1 on the Red Louie): the Louies (mount actors from $012D)
# are no enemies, so the bomb stays where it was dropped while P1 rides away along the row (it was kicked after P1's
# Louie). P2's Louie in the same row, on foot nobody: still no pull.
def magnet_louie_scenarios():
    st = [[1, "burn", 20]] + _row(k=40) + [[41, "place", 0, 1, ROW], [41, "place", 1, 9, ROW], [42, "poke", 0x4ED5, B_MAGNET],
                                           [46, "pad", 0, "a", 2], [52, "pad", 0, "right", 30]]
    st += [[48, "read", "mag", MAG, 20]] + _bomb_reads(48, 140)
    return _at([Scenario("m_louie", 140, steps=st)])


def magnet_louie_eval(logs, boot, tag):
    res = Result()
    l = _back(logs).get("m_louie")
    if not l:
        res.ok("magnet + Louie: scenario ran", False, "no log")
        return res
    mag = l.value("mag")
    mine = [(k, i, c, mo) for k, live in _bombs(l) for i, owner, c, mo, obj in live if owner == 0]
    res.ok("magnet + Louie: P1 (riding) drops a magnet bomb", bool(mine) and bool(mag) and mag[mine[0][1]] & 0x80,
           f"{mine[:1]} {mag.hex() if mag else ''}")
    cells = sorted({c for k, i, c, mo in mine})
    res.ok("magnet + Louie: the bomb stays on its cell (Louies are no enemies to pull it to)",
           cells == [cell(1, ROW)] and not any(mo & 0x10 for k, i, c, mo in mine), f"cells {[f'{c:02X}' for c in cells]}")
    return res


def _oam_flip(o):
    """[(tile, palette, big, h flip)] of the visible OAM entries."""
    out = []
    for i in range(128):
        x, y, t, a = o[4 * i:4 * i + 4]
        hi = o[512 + i // 4] >> (2 * (i % 4))
        if y < 0xE0:
            out.append((t | (a & 1) << 8, (a >> 1) & 7, hi >> 1 & 1, a >> 6 & 1))
    return out


# 1-6's, 2-6's and 3-7's rival (seat 4) pulls a player's magnet bomb too: P1 at (4, 1), the rival held at (10, 1), the lane cleared
MAG_RIVALS = {0x67: 700, 0x26: 420, 0x31: 560}         # stage: a frame after its intro


def magnet_rival_scenarios(stage):
    n = MAG_RIVALS[stage]
    st = []
    for f in range(n, n + 100):
        st += [[f, "place", 4, 10, 1], [f, "place", 1, 1, 11], [f, "place", 2, 13, 11], [f, "place", 3, 1, 9]]
        if f < n + 12:
            st += [[f, "place", 0, 4, 1], [f, "poke", 0x4ED5, B_MAGNET]] + [[f, "poke", 0x1052 + cell(x, 1), 0] for x in range(1, 14)]
    st += [[n + 6, "pad", 0, "a", 3], [n + 13, "place", 0, 1, 1]] + _bomb_reads(n + 8, n + 100)
    return [Scenario("m_rival", n + 100, steps=st, invincible=True)]


def magnet_rival_eval(stage):
    def ev(logs, boot, tag):
        res = Result()
        l = logs.get("m_rival")
        path = _path(l) if l else []
        res.ok(f"magnet: P1's bomb goes to the rival of stage ${stage:02X}, stops next to it", path == [cell(x, 1) for x in range(4, 10)],
               " ".join(f"{c:02X}" for c in path))
        return res
    return ev


def magnet_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        for d in range(4):
            name = f"m_pull_{DIRS[d]}"
            l = logs.get(name)
            if not l:
                continue
            dx, dy = STEP[d]
            al = l.value("align")
            if not al or len(al) < 2:
                res.ok(f"magnet {DIRS[d]}: an enemy to line up with", False, al.hex() if al else "no log")
                continue
            p1, en = al[0], al[1]
            step = dx + 16 * dy
            want = [(p1 + i * step) & 0xFF for i in range(MAG_DIST)]
            path = _path(l)
            stay = [k for k, live in _bombs(l) for i, owner, c, mo, obj in live if owner == 0 and c == want[-1] and not mo & 0x10]
            # (then it waits a second and may look again: another enemy may pull it on)
            res.ok(f"magnet {DIRS[d]}: the bomb goes to the frozen enemy {MAG_DIST} cells away ({en:02X}), stops next to it",
                   path[:len(want)] == want and len(stay) * 2 >= 40, " ".join(f"{c:02X}" for c in path) + f" (want {' '.join(f'{c:02X}' for c in want)})")
            res.ok(f"magnet {DIRS[d]}: kick sound", len(_cmds(l, SFX["kick"])) >= 1, f"{len(_cmds(l, SFX['kick']))}")
        l = logs.get("m_blocked")
        if l:
            al = l.value("align")
            path = _path(l)
            res.ok("magnet: a soft block between the bomb and the enemy: the bomb stays",
                   bool(al) and len(al) >= 2 and path == [al[0]], " ".join(f"{c:02X}" for c in path))
        l = logs.get("m_item")
        if l:
            ab = l.value("ab")
            res.ok("magnet item: P1 gets ability $20", bool(ab and ab[0] & B_MAGNET), ab.hex() if ab else "")
            mine = [(i, obj) for k, live in _bombs(l) for i, owner, c, mo, obj in live if owner == 0]
            anims = l.value("anims")
            res.ok("magnet item: P1's bomb shows animation 4 (the magnet bomb)",
                   bool(mine) and anims and all(anims[obj] == MAGNET_ANIM for i, obj in mine),
                   f"{[(i, hex(obj), hex(anims[obj]) if anims else '') for i, obj in mine]}")
            seq = []
            for k, o in l.values.get("oam", []):
                f = [t for t, pal, big, fl in _oam_flip(o) if pal == 0 and big and t in (0x12E, 0x100, 0x102)]
                if f and (not seq or seq[-1] != f[0]):
                    seq.append(f[0])
            want = [0x100, 0x12E, 0x100, 0x102]
            res.ok("magnet bomb: frames medium large medium small", any(seq[i:i + 4] == want for i in range(4)),
                   " ".join(f"{t:03X}" for t in seq))
        l = logs.get("m_second")
        if l:
            mine = sorted((i, obj) for k, live in _bombs(l) for i, owner, c, mo, obj in live if owner == 0)
            anims, mag = l.value("anims"), l.value("mag")
            got = [(anims[obj] if anims else None, mag[i] >> 7 if mag else None) for i, obj in mine]
            res.ok("magnet: only the first of two bombs out is a magnet bomb (animation 4, then 1 normal)",
                   len(got) == 2 and sorted(got) == [(1, 0), (MAGNET_ANIM, 1)], f"(anim, magnet) {got}")
        l = logs.get("m_control")
        if l:
            seq, flip = [], False
            for k, o in l.values.get("oam", []):
                f = [(t, fl) for t, pal, big, fl in _oam_flip(o) if pal == 0 and big and t in (0x122, 0x124, 0x126)]
                flip |= any(fl for t, fl in f)
                if f and (not seq or seq[-1] != f[0][0]):
                    seq.append(f[0][0])
            ok = len(seq) >= 5 and all(seq[i + 1] == (0x122, 0x124, 0x126)[((0x122, 0x124, 0x126).index(seq[i]) + 1) % 3]
                                       for i in range(len(seq) - 1))
            res.ok("control bomb: frames 1 2 3 1 2 3, never mirrored", ok and not flip,
                   " ".join(f"{t:03X}" for t in seq) + (" (mirrored)" if flip else ""))
        l = logs.get("m_search")
        if l:
            seq = []
            for k, o in l.values.get("oam", []):
                e = [(t, big) for t, pal, big, fl in _oam_flip(o) if pal == 0]
                f = (1 if (0x0EC, 1) in e else 2 if (0x0EE, 0) in e else 3 if (0x0EF, 0) in e and (0x0FF, 0) in e
                     else 4 if (0x0FE, 0) in e and (0x0FF, 0) in e else 0)
                if f and (not seq or seq[-1] != f):
                    seq.append(f)
            ok = len(seq) >= 5 and all(seq[i + 1] == seq[i] % 4 + 1 for i in range(len(seq) - 1))
            res.ok("search bomb: frames 1 2 3 4 (8 x 8 pieces)", ok, " ".join(map(str, seq)))
            ys = sorted({y for k, o in l.values.get("oam", []) for x, y, t, pal, big in _oam(o) if pal == 0 and t == 0x0EC})
            res.ok("search bomb: floats (its top 2 pixels up and down)", len(ys) == 3 and ys[-1] - ys[0] == 2,
                   " ".join(map(str, ys)))
        for name in ("m_puff", "m_control", "m_item", "m_search"):
            l = logs.get(name)
            if not l:
                continue
            bad, smoke = set(), False
            for k, o in l.values.get("oam", []):
                for t, pal, big, fl in _oam_flip(o):
                    if pal == 0 and not big and t in (0x100, 0x101, 0x110, 0x111, 0x102, 0x103, 0x112, 0x113) + (() if name == "m_search" else (0x0EB,)):   # ($0EB: the shadow under a search bomb in the air)
                        bad.add(t)
                    if pal == 0 and big and (t in (0x0EA, 0x0EB) or name != "m_item" and t in (0x100, 0x102, 0x12E)):
                        bad.add(t)
                    smoke |= pal == 0 and not big and t == 0x0FB
            res.ok(f"{name}: no sprite on the magnet bomb's tiles but its own (the death puff, the Louie shadow)",
                   not bad, " ".join(f"{t:03X}" for t in sorted(bad)))
            if name == "m_puff":
                res.ok("enemy death puff: its small smoke from tile $0FB", smoke)
        return res
    return ev


# ---- Louie abilities (features/louie_abilities.py, asm/louie_abilities.asm; SB5's $C4:551B by type)
LA_FX = Fixture("s0D_4p_la", stage=0x0D, ready=200, mounts=(0, 1, 3, 6))      # P1 red, P2 green, P3 yellow, P4 black
LB_FX = Fixture("s0D_4p_lb", stage=0x0D, ready=200, mounts=(2, 4, 5, -1))     # P1 pink, P2 type 4, P3 type 5
RED, GREEN, PINK, YELLOW, BLUE4, PURPLE5, BLACK = 0, 1, 2, 3, 4, 5, 6
RED_T, DASH_T, PUSH_PX = 180, 30, 32          # asm/louie_abilities.asm RED_T, DASH_T, 2 cells
SND_PUNCH, SND_BLACK, SND_PINK = (2, 0x38), (2, 0x35), (2, 0x23)   # sound requests (group, id): SB5's Red punch,
#                                                                     the Black dash, SB5's pink jump
GSLOT, GHOST_T = 104, 12
ROW = 5                                       # a free row (odd): the tests clear it
T0 = 70                                       # (these fixtures' main loop runs from scenario frame ~60: steps at T0 + k)


def _at(sc):
    """The scenarios' frames from T0 on (the evaluations read them back as k - T0: _back)."""
    for x in sc:
        x.steps = [[st[0] + T0] + st[1:] for st in x.steps]
        x.len += T0
    return sc


def _back(logs):
    for l in logs.values():
        if getattr(l, "_t0", False):
            continue
        l._t0 = True
        l.values = {n: [(k - T0, v) for k, v in lst] for n, lst in l.values.items()}
        l.reqs = [(k - T0, g, i) for k, g, i in l.reqs]
        l.cmds = [(k - T0, c) for k, c in l.cmds]
        l.anims = {a: [(k - T0, v) for k, v in lst] for a, lst in l.anims.items()}
    return logs


def _row(y=ROW, k=1):
    return [[k, "cell", cell(x, y), 0] for x in range(1, 14)]


def _acts(k0, k1, every=1):
    return [[k, "read", "act", 0x182A, 0x78] for k in range(k0, k1, every)]


def _xy(b, a):
    return b[a] | b[0x18 + a] << 8, b[0x48 + a] | b[0x60 + a] << 8


def _track(l, a):
    return [(k, _xy(b, a)) for k, b in l.values.get("act", [])]


def _reqs(l, want, k0=0, k1=1 << 30):
    return [k for k, g, i in l.reqs if (g, i) == want and k0 <= k < k1]


def louie_scenarios_a():
    """LA_FX: P1 red, P2 green, P3 yellow, P4 black (stage 1-1, riding from the start)."""
    sc = []
    # Red: an enemy (frozen by the clock to line up) right of P1; Y stuns it RED_T frames; then the clock ends
    # (the fixture is saved while the stage still fades in: the seats move from frame ~21 on, the clock taken then)
    st = [[2, "item", 0, 0x08, 1], [4, "pad", 0, "right", 34], [40, "align", 0, R, 1], [41, "poke", 0x1632, 1],
          [42, "read", "cells", 0x16AA, 24], [42, "read", "h0", 0x155A, 0x48], [44, "pad", 0, "y", 2],
          [52, "poke", 0x0E20, 0], [52, "poke", 0x0E21, 0], [60, "read", "h1", 0x155A, 0x48],
          [300, "read", "h2", 0x155A, 0x48]] + _acts(44, 330, 2)
    sc.append(Scenario("l_red_enemy", 330, steps=st))
    # Red: SB5's punch on a player (P2 next to P1) stuns it; a miss makes no sound
    st = _row() + [[3, "place", 0, 3, ROW], [3, "place", 1, 4, ROW], [6, "poke", 0x1632, 1], [6, "poke", 0x170A + 1, 0],
                   [20, "pad", 0, "y", 2]]
    st += [[k, "read", "stun", 0x15BA, 5] for k in range(20, 50)]
    st += [[60, "place", 1, 9, ROW], [90, "pad", 0, "y", 2]]
    sc.append(Scenario("l_red_player", 130, steps=st, invincible=False))
    # Green (P2) and Black (P4) dash right along the row (enemies burnt first): distance, sound, afterimages
    for seat, name in ((1, "green"), (3, "black")):
        st = [[1, "burn", 20]] + _row(k=40) + [[41, "place", seat, 1, ROW], [42, "poke", 0x1632 + seat, 1],
                                               [60, "pad", seat, "y", 2], [60, "read", "obj", 0x17FA, 24]]
        st += [[k, "poke", 0x170A + s, 0] for k in (44, 50, 56) for s in range(4)]       # (no shield blink)
        st += _acts(56, 150) + [[k, "readoam", "oam"] for k in range(50, 150)]
        st += [[k, "read", "ride", 0x1782 + seat, 1] for k in range(56, 150)]
        st += [[k, "read", "mobj", 0x17FA + MOUNT0 + seat, 1] for k in range(56, 100)]
        st += [[k, "read", "maps", 0x049F, 0x60] for k in range(56, 100)]
        sc.append(Scenario(f"l_{name}_dash", 150, steps=st, watch=(MOUNT0 + seat,)))
    # Black: a flame on the rider while it dashes (not invincible otherwise): it keeps its Louie; without a dash: lost
    for dash in (True, False):
        st = [[1, "burn", 20]] + _row(k=40) + [[41, "place", 3, 1, ROW], [42, "poke", 0x1632 + 3, 1],
                                               [44, "poke", 0x170A + 3, 0], [44, "poke", 0x15A2 + 3, 0x01]]   # (no shield)
        st += [[k, "read", "skip", 0x15A2 + 3, 1] for k in range(56, 80)]
        if dash:
            st.append([60, "pad", 3, "y", 2])
        st += [[66, "burn", 12, 3], [120, "read", "ride", 0x1782, 5], [120, "read", "dead", 0x15A2, 5]]
        sc.append(Scenario(f"l_black_{'shield' if dash else 'plain'}", 130, steps=st, invincible=False))
    # Black: an enemy 3 cells ahead (clock) is pushed 2 cells, the dash stops on it
    st = [[2, "item", 3, 0x08, -1], [4, "pad", 3, "left", 34], [40, "align", 3, R, 3], [41, "beyond", 3],
          [41, "poke", 0x1632 + 3, 1], [42, "read", "cells", 0x16AA, 24], [44, "pad", 3, "y", 2]] + _acts(42, 140)
    st += [[k, "read", "push", 0x1FE818, 24] for k in range(42, 140)]          # asm/louie_abilities.asm !PUSH
    st += [[k, "read", "imp", 0x1FE857 + 3, 1] for k in range(42, 140)]     # !IMP
    st += [[k, "read", "mobj", 0x17FA + MOUNT0 + 3, 1] for k in range(42, 140)]
    st += [[k, "read", "maps", 0x049F, 0x60] for k in range(42, 140)]
    sc.append(Scenario("l_black_push", 140, steps=st, watch=(MOUNT0 + 3,)))
    # Yellow (P3): three bombs in a row ahead roll away together
    k = 40
    bombs = [[2, "poke", 0x4EBD + 2, 6], [1, "burn", 20]] + _row(k=k)
    for x in (5, 4, 3):
        bombs += [[k + 1, "place", 2, x, ROW], [k + 2, "pad", 2, "a", 2]]
        k += 6
    st = bombs + [[k + 1, "place", 2, 2, ROW], [k + 2, "poke", 0x1632 + 2, 1], [k + 6, "pad", 2, "y", 2]]
    st += _bomb_reads(k + 4, k + 90) + [[k + 90, "read", "map", 0x1052, 256]]
    sc.append(Scenario("l_yellow_train", k + 92, steps=st))
    # Yellow: a bomb rolls into a resting bomb 4 cells on (both go on); a bomb rolls into a soft block (kicked on)
    st = [[2, "poke", 0x4EBD + 2, 6], [1, "burn", 20]] + _row(k=40) + [
        [41, "place", 2, 7, ROW], [42, "pad", 2, "a", 2], [47, "place", 2, 3, ROW], [48, "pad", 2, "a", 2],
        [53, "place", 2, 2, ROW], [54, "poke", 0x1632 + 2, 1], [58, "pad", 2, "y", 2]]
    st += _bomb_reads(56, 140)
    sc.append(Scenario("l_yellow_pickup", 140, steps=st))
    st = [[2, "poke", 0x4EBD + 2, 6], [1, "burn", 20]] + _row(k=40) + [
        [41, "place", 2, 3, ROW], [42, "pad", 2, "a", 2], [47, "place", 2, 2, ROW], [48, "poke", 0x1632 + 2, 1],
        [48, "cell", cell(7, ROW), 0x30], [52, "pad", 2, "y", 2]]
    st += _bomb_reads(50, 180) + [[k, "read", "map", 0x1052, 256] for k in (50, 179)]
    sc.append(Scenario("l_yellow_soft", 180, steps=st))
    # Yellow: SB5's soft block kick, then the block stops at a bomb, which rolls on
    st = [[2, "poke", 0x4EBD + 2, 6], [1, "burn", 20]] + _row(k=40) + [
        [41, "place", 2, 9, ROW], [42, "pad", 2, "a", 2], [47, "place", 2, 2, ROW], [48, "poke", 0x1632 + 2, 1],
        [48, "cell", cell(3, ROW), 0x30], [52, "pad", 2, "y", 2]]
    st += _bomb_reads(50, 150) + [[k, "read", "map", 0x1052, 256] for k in (50, 149)]
    sc.append(Scenario("l_yellow_block", 150, steps=st))
    sc.append(_mount_walk())
    sc.append(_red_walk())
    return _at(sc)


def _red_walk():
    """P1 on the Red Louie (its mappings are type 0's, as the bombs') walks down, right, up, left: every pose drawn
    the same each time it shows."""
    st = [[1, "burn", 20], [2, "place", 0, 3, 3]] + [[k, "poke", 0x170A, 0] for k in range(2, 200, 8)]
    for i, d in enumerate(("down", "right", "up", "left")):
        st.append([10 + 44 * i, "pad", 0, d, 40])
    return Scenario("l_red_walk", 190, steps=st, pose=(MOUNT0,))


def _mount_walk():
    """Every seat on its Louie, 4 cells apart in row 5, walks right, turns left, turns right: with 4 bombers + 4 Louies
    every OBJ page is taken and the strips go into the pages on screen (asm/coop.asm c5_urgent / c5_defer)."""
    st = _row(5, 1) + [[k, "poke", 0x170A + s, 0] for k in range(2, 100, 8) for s in range(4)]
    for s, x in enumerate((1, 5, 9, 13)):          # (4 cells apart: a Louie bumping into another is not this test)
        st += [[2, "place", s, x, 5], [10, "pad", s, "right", 24], [40, "pad", s, "left", 24],
               [70, "pad", s, "right", 24]]
    return Scenario("l_mount_walk", 100, steps=st, pose=tuple(range(MOUNT0, MOUNT0 + 4)))


def louie_scenarios_b():
    """LB_FX: P1 pink, P2 type 4, P3 type 5; and the Black Louie out of an egg (P4, on foot)."""
    sc = []
    st = [[1, "burn", 20]] + _row(k=40) + [[41, "place", 0, 3, ROW], [42, "poke", 0x1632, 1], [41, "cell", cell(4, ROW), 0x30],
                                           [60, "pad", 0, "y", 2]] + _acts(56, 120)
    st += [[k, "read", "ride", 0x1782, 1] for k in range(56, 100)] + [[k, "readoam", "oam"] for k in range(64, 78, 2)]
    sc.append(Scenario("l_pink_jump", 120, steps=st))
    # (SB5's other abilities, as they were: their sounds)
    st = [[1, "burn", 20]] + _row(k=40) + [[41, "place", 1, 4, ROW], [42, "pad", 1, "a", 2], [47, "place", 1, 3, ROW],
                                           [48, "poke", 0x1632 + 1, 1], [54, "pad", 1, "y", 2]] + _bomb_reads(50, 110)
    sc.append(Scenario("l_type4_bomb", 110, steps=st))
    st = [[2, "poke", 0x4EBD + 2, 6], [1, "burn", 20]] + _row(k=40) + [[41, "place", 2, 2, ROW], [42, "poke", 0x1632 + 2, 1],
                                                                         [54, "pad", 2, "y", 2]]
    st += _bomb_reads(50, 100)
    sc.append(Scenario("l_type5_line", 100, steps=st))
    sc.append(_mount_walk())
    return _at(sc)


def louie_egg_scenarios():
    """FX_A (1-1), nobody on a Louie: P4 hatches the Black Louie (an egg's draw 0-6 forced to 6)."""
    st = [[2, "louie_type", BLACK], [2, "item", 3, 0x15, -1], [3, "pad", 3, "left", 20],
          [150, "read", "mchr", 0x16C2 + MOUNT0, 5], [150, "read", "ride", 0x1782, 5], [150, "read", "mobj", 0x17FA + MOUNT0, 5],
          [150, "read", "slots", 0x06DF, 0x30], [170, "pad", 3, "up", 20]]
    sc = [Scenario("l_black_egg", 200, steps=st, pose=(3,))]
    # 1-1 (features/stage_items.py LOUIE_TEST): eggs hatch red, green, ... black in the order taken
    # (two at once: a third Louie color would become one of these two, asm/louies.asm)
    st = [[2, "item", 0, 0x15, 1], [3, "pad", 0, "right", 20], [42, "item", 1, 0x15, -1], [43, "pad", 1, "left", 20],
          [150, "read", "mchr", 0x16C2 + MOUNT0, 5],
          [150, "read", "ride", 0x1782, 5]]
    from sb6.features import stage_items
    if stage_items.LOUIE_TEST == 0x0D:            # (only while the test eggs are in)
        sc.append(Scenario("l_egg_order", 160, steps=st))
    return sc


# Opponent bombers (asm/louie_abilities.asm bomber_hit): a boss rival (1-6, seat 4) and, in Battle ($1D1A bit 0,
# poked here around the dash), any other bomber get SB5's Red punch stun ($15BA) and are pushed PUSH_PX by the Black
# dash (with their Louie); a Normal Game teammate is not. 1-6: after the first rival walked in (intro phase 2).
LR_FX = Fixture("s67_4p_rb", stage=0x67, ready=30, mounts=(RED, BLACK, -1, -1))     # P1 red, P2 black


def louie_rival_scenarios():
    R = ROW
    st = [[k, "cell", cell(x, R), 0] for k in (440, 540) for x in range(1, 14)]
    st += [[k, "place", s, x, R] for k in (448, 449) for s, x in ((0, 3), (4, 4))]
    st += [[449, "poke", 0x1632, 1], [450, "pad", 0, "y", 2], [400, "read", "iph", 0x1FBD4, 1]]
    st += [[k, "read", "stun", 0x15BA, 5] for k in range(446, 470, 2)]
    # walls above / below the rival's run: its AI (random, seeded by the boot) must not walk out of the row
    st += [[540, "cell", cell(x, y), 0x30] for x in range(4, 9) for y in (R - 1, R + 1)]
    st += [[k, "place", s, x, R] for k in (548, 549) for s, x in ((1, 3), (4, 5))]
    st += [[549, "poke", 0x1632 + 1, 1], [550, "pad", 1, "y", 2]]
    st += [[k, "poke", 0x1052 + cell(x, R), 0] for k in range(546, 566) for x in range(1, 14)]   # (a bomb of the rival's in the lane stops the dash)
    st += [[k, "read", "x", 0x182A, 5] for k in range(440, 620, 2)]
    return [Scenario("l_rival", 620, steps=st)]


def louie_battle_scenarios():
    """LA_FX (1-1): P4 on the Black Louie dashes into P3 (on its Yellow Louie), with / without the Battle flag."""
    sc = []
    for battle in (True, False):
        st = [[1, "burn", 20]] + _row(k=40) + [[41, "place", 3, 1, ROW], [41, "place", 2, 4, ROW], [42, "poke", 0x1632 + 3, 1],
                                               [60, "pad", 3, "y", 2]]
        st += [[k, "poke", 0x170A + s, 0] for k in range(44, 60, 6) for s in range(4)]
        if battle:
            st += [[k, "poke", 0x1D1A, 0x01] for k in range(55, 110)] + [[110, "poke", 0x1D1A, 0]]
        st += [[k, "read", "x", 0x182A, 5] for k in range(56, 120, 2)] + [[k, "read", "stun", 0x15BA, 5] for k in range(56, 120, 8)]
        sc += _at([Scenario("l_battle_push" if battle else "l_mate_push", 120, steps=st)])
    return sc


def louie_rival_eval(fx):
    def ev(logs, boot, tag):
        res = Result()
        l = logs.get("l_rival")
        if l:
            iph = l.value("iph")
            st = [v[4] for k, v in l.values.get("stun", []) if k >= 452]
            res.ok("Red Louie: the punch stuns a boss rival (1-6, seat 4: $15BA)", bool(iph and iph[0] == 2 and st and all(st)),
                   f"intro {iph.hex() if iph else '-'}, stun {st[:4]}")
            xs = dict(l.values.get("x", []))
            x0, x1 = xs.get(550, [0] * 5)[4], xs.get(618, [0] * 5)[4]
            res.ok(f"Black Louie: the dash pushes a boss rival {PUSH_PX} pixels", x1 - x0 == PUSH_PX, f"rival x {x0} -> {x1}")
        for name, want in (("l_battle_push", PUSH_PX), ("l_mate_push", 0)):
            l = logs.get(name)
            if not l:
                continue
            _back({name: l})
            xs = dict(l.values.get("x", []))
            x0, x1 = xs.get(56, [0] * 5)[2], xs.get(118, [0] * 5)[2]
            stun = any(v[2] for k, v in l.values.get("stun", []))
            what = "Battle: an opponent (P3 on its Louie)" if want else "Normal Game: a teammate"
            res.ok(f"Black Louie: {what} is {'pushed' if want else 'not pushed'} by the dash",
                   x1 - x0 == want and stun == bool(want), f"P3 x {x0} -> {x1}, stunned {stun}")
        return res
    return ev


def _ghost_pairs(o, axis_sign):
    """Afterimage copies in an OAM dump: (entry i, later entry j with i's tile / attributes, x displacement)."""
    ents = []
    for i in range(128):
        x, y, t, a = o[4 * i:4 * i + 4]
        hi = o[512 + i // 4] >> (2 * (i % 4))
        if y < 0xE0:
            ents.append((i, x | (hi & 1) << 8, y, t, a))
    out = []
    for p, (i, xi, yi, ti, ai) in enumerate(ents):
        for j, xj, yj, tj, aj in ents[p + 1:]:
            dx = ((xj - xi + 256) % 512) - 256
            if (tj, aj) == (ti, ai) and abs(yj - yi) <= 1 and 6 <= -axis_sign * dx <= 64:
                out.append((i, j, dx))
    return out


def louie_eval(part):
    def ev(logs, boot, tag):
        res = Result()
        _back(logs)
        if part == "a":
            _eval_red(res, logs)
            _eval_dash(res, logs)
            _eval_yellow(res, logs)
        else:
            _eval_b(res, logs)
        _eval_mount_walk(res, logs, tag)
        return res
    return ev


def _eval_mount_walk(res, logs, tag):
    from . import poses as P
    from .engine import pose_file
    try:
        seen, bad = P.mount_glitches(pose_file(tag, "l_mount_walk"), range(MOUNT0, MOUNT0 + 4), 14, 98, base=T0)
    except FileNotFoundError:
        res.ok("4 riders walking, turning: every frame a Louie pose", False, "no pose dump")
        return
    res.ok("4 riders walking, turning (every OBJ page taken): no Louie frame torn (a picture shown 1 frame only)",
           seen > 100 and not bad, f"{seen} frames, torn {bad[:8]}")
    from .engine import ROM, ROOT
    from sb6.romlib import off
    new, old = open(ROM, "rb").read(), open(os.path.join(ROOT, "Super Bomberman 5 (USA).sfc"), "rb").read()
    diff = []
    w = lambda d, a: d[off(a)] | d[off(a) + 1] << 8
    for an in range(0x16, 0x5A):            # the Red / Green Louies' type 0 animations and their mappings
        a0 = 0xC50000 | w(old, 0xC581EE + 2 * (an - 1))
        for i in range(64):
            mp, fr = old[off(a0 + 2 * i)], old[off(a0 + 2 * i + 1)]
            if not fr:
                break
            if mp:
                ma, mb = 0xC50000 | w(old, 0xC58000 + 2 * (mp - 1)), 0xC50000 | w(new, 0xC58000 + 2 * (mp - 1))
                n = old[off(ma)]
                if old[off(ma):off(ma) + 1 + 7 * n] != new[off(mb):off(mb) + 1 + 7 * n]:
                    diff.append(mp)
            if fr == 0xFF:
                break
    res.ok("Red / Green Louie mappings (type 0 animations $16-$59) as SB5's (the bombs' remap leaves them)",
           not diff, f"{sorted(set(diff))[:12]}")
    if "l_red_walk" in logs:
        try:
            seen, bad = P.mount_mismatch(pose_file(tag, "l_red_walk"), MOUNT0, 12, 188, base=T0)
        except FileNotFoundError:
            seen, bad = 0, ["no pose dump"]
        res.ok("Red Louie walking 4 ways: each pose always drawn the same (no piece lost: its mappings are not the "
               "bombs')", seen > 80 and not bad, f"{seen} frames, {bad[:6]}")


def louie_egg_eval():
    def ev(logs, boot, tag):
        res = Result()
        _eval_egg(res, logs)
        return res
    return ev


def _moved(tr, k0, k1):
    return len({p for k, p in tr if k0 <= k < k1}) > 1


def _enemy(l):
    al, cells = l.value("align"), l.value("cells")
    if not (al and len(al) > 1 and cells):
        return None, al
    en = [a for a in range(5, 24) if cells[a] == al[1]]
    return (en[0] if en else None), al


def _eval_red(res, logs):
    l = logs.get("l_red_enemy")
    if l:
        a, al = _enemy(l)
        if a is None:
            res.ok("Red Louie: an enemy lined up next to P1", False, al.hex() if al else "no log")
        else:
            cells = l.value("cells")
            tr = _track(l, a)
            h0, h1, h2 = l.value("h0"), l.value("h1"), l.value("h2")
            hp = lambda h: h[a] | h[0x18 + a] << 8 | h[0x30 + a] << 16
            res.ok("Red Louie: the enemy's routine is ours while stunned, SB5's again after",
                   hp(h1) >> 16 == 0xC4 and 0x5A40 <= hp(h1) & 0xFFFF < 0x7F00 and hp(h2) != hp(h1),
                   f"before {hp(h0):06X} stunned {hp(h1):06X} after {hp(h2):06X}")
            res.ok(f"Red Louie: the stunned enemy stays still ~{RED_T} frames (the clock over at 52)",
                   not _moved(tr, 54, 44 + RED_T - 10), f"{sorted({p for k, p in tr if 54 <= k < 214})[:4]}")
            res.ok("Red Louie: it walks again after the stun", _moved(tr, 44 + RED_T + 10, 330),
                   f"{sorted({p for k, p in tr if k >= 234})[:4]}")
            others = [b for b in range(5, 24) if b != a and cells[b] and _moved(_track(l, b), 60, 200)]
            res.ok("Red Louie: the other enemies walk (only the punched one is stunned)", bool(others), f"{others}")
            n = _reqs(l, SND_PUNCH, 44, 60)
            res.ok("Red Louie: one punch sound for the enemy hit", len(n) == 1, f"{n}")
    l = logs.get("l_red_player")
    if l:
        stun = [k for k, v in l.values.get("stun", []) if v[1]]
        res.ok("Red Louie: SB5's punch still stuns a player ahead ($15BA)", bool(stun), f"{stun[:3]}")
        res.ok("Red Louie: punch sound on the player, none on a miss",
               len(_reqs(l, SND_PUNCH, 20, 50)) == 1 and not _reqs(l, SND_PUNCH, 88, 130), f"{_reqs(l, SND_PUNCH)}")


def _eval_dash(res, logs):
    for seat, name in ((1, "green"), (3, "black")):
        l = logs.get(f"l_{name}_dash")
        if not l:
            continue
        tr = dict(_track(l, seat))
        x0 = tr.get(58, (0, 0))[0]
        xe = tr.get(110, (0, 0))[0]
        xe = tr.get(130, (0, 0))[0]
        if name == "black":
            d = [tr[k][0] - tr[k - 1][0] for k in range(62, 62 + DASH_T) if k in tr and k - 1 in tr]
            res.ok(f"Black Louie: dashes ~3 cells right ({DASH_T} frames, at most 2 pixels a frame)",
                   40 <= xe - x0 <= 56 and max(d, default=9) <= 2, f"{x0} -> {xe}, steps {d}")
            res.ok("Black Louie: dash sound", len(_reqs(l, SND_BLACK, 58, 70)) == 1, f"{_reqs(l, SND_BLACK)}")
            end = 61 + DASH_T
            # SB5's unused shoulder charge ($1F-$22 = $1E + facing; right = $1F), then walking / standing again
            an = l.anims.get(MOUNT0 + seat, [])
            during = [a for k, a in an if 62 <= k < end]
            after = [a for k, a in an if k >= end]
            res.ok("Black Louie (Y alone): the whole dash on the shoulder charge ($1F, facing right), then not any more",
                   bool(during) and all(a == 0x1F for a in during) and bool(after) and not 0x1F <= after[-1] <= 0x22,
                   f"during {[hex(a) for a in during]}, after {[hex(a) for a in after]}")
            # its 6 poses play (P4: shoulder_keep's PLX before its CMP set Z by the seat, so seats 2-4 restarted the
            # charge every frame, stuck on its first pose)
            mobj = dict(l.values.get("mobj", []))
            maps = [m[mobj[k][0]] for k, m in l.values.get("maps", []) if k in mobj and 62 <= k < end and mobj[k][0] < 0x60]
            res.ok("Black Louie (P4): the shoulder charge plays its poses (>= 5 mappings), not its first one again",
                   len(set(maps)) >= 5, " ".join(f"{m:02X}" for m in maps))
        else:
            ride = [k for k, v in l.values.get("ride", []) if v[0] & 1]
            res.ok("Green Louie: SB5's dash ($1782 bit 0), moves right", bool(ride) and xe - x0 >= 32,
                   f"dash frames {ride[:1]}..{ride[-1:]}, {x0} -> {xe}")
            end = ride[-1] if ride else 110
        pre, during, lags, high = [], [], set(), []
        for k, o in l.values.get("oam", []):
            g = _ghost_pairs(o, 1)
            shown = sum(1 for i in range(128) if o[4 * i + 1] < 0xE0) > 8         # (the rider not blinked out)
            (pre if k < 60 else during).append((k, len(g), shown))
            if 75 <= k < end:
                lags |= {dx for i, j, dx in g}
                high += [j for i, j, dx in g if j >= GSLOT]
        seen = [k for k, n, sh in during if 75 <= k < end and sh]
        on = [k for k, n, sh in during if 75 <= k < end and sh and n >= 2]
        res.ok(f"{name} dash: afterimages (copies of the rider / Louie behind it) on >= 90% of the frames it shows",
               bool(seen) and len(on) * 10 >= len(seen) * 9 and all(n == 0 for k, n, sh in pre),
               f"{len(on)}/{len(seen)} frames; before the dash {[n for k, n, sh in pre if n]}")
        res.ok(f"{name} dash: afterimages at two distances (6 / 12 frames, a flicker), below OAM {GSLOT}",
               len({abs(v) // 4 for v in lags}) >= 2 and not high, f"{sorted(lags)} {high[:3]}")
        gone = [k for k, n, sh in during if k >= end + 14 and n]
        res.ok(f"{name} dash: afterimages gone {GHOST_T} frames after it", not gone, f"dash end {end}: {gone}")
    for dash in (True, False):
        l = logs.get(f"l_black_{'shield' if dash else 'plain'}")
        if not l:
            continue
        ride, dead = l.value("ride"), l.value("dead")
        kept = bool(ride and ride[3] & 0x80 and dead and not dead[3] & 0x80)
        pre = [v[0] for k, v in l.values.get("skip", []) if k < 60]
        res.ok(f"Black Louie {'shield' if dash else 'plain'}: no SB5 shield on the rider before ($15A2 bit 2)",
               bool(pre) and not any(v & 4 for v in pre), f"{pre[:3]}")
        if dash:
            res.ok("Black Louie: invincible while dashing (a flame on it: still riding, alive)", kept,
                   f"ride {ride.hex() if ride else ''} dead {dead.hex() if dead else ''}")
        else:
            res.ok("Black Louie: (control) the same flame without a dash costs the Louie", not kept,
                   f"ride {ride.hex() if ride else ''}")
    l = logs.get("l_black_push")
    if l:
        a, al = _enemy(l)
        if a is None:
            res.ok("Black Louie push: an enemy lined up 3 cells ahead", False, al.hex() if al else "no log")
        else:
            tr, me = dict(_track(l, a)), dict(_track(l, 3))
            on = [k for k, v in l.values.get("push", []) if v[a]]
            if not on:
                res.ok("Black Louie: the dash pushes the enemy ahead", False, "no push")
            else:
                k0, k1 = on[0] - 1, on[-1] + 1
                ex0, ex1 = tr[k0][0], tr[k1][0]
                res.ok(f"Black Louie: the enemy ahead is pushed {PUSH_PX} pixels (frames {k0}-{k1})", ex1 - ex0 == PUSH_PX,
                       f"{ex0} -> {ex1}")
                res.ok("Black Louie: the dash stops at the enemy (no pass through)", me[k1][0] < ex1 and me[139][0] == me[k1][0],
                       f"P4 {me[42][0]} -> {me[k1][0]} -> {me[139][0]}, enemy {ex1}")
        # the impact: 15 frames (0.25 s) on the shoulder charge's last pose (mapping of its pair 7: right = 79;
        # !IMP is read after that frame's count: 14 nonzero reads)
        imp = [k for k, v in l.values.get("imp", []) if v[0]]
        mobj = dict(l.values.get("mobj", []))
        maps = dict(l.values.get("maps", []))
        held = [maps[k][mobj[k][0]] for k in imp if k in maps and k in mobj]
        an = [a for k, a in l.anims.get(MOUNT0 + 3, []) if 44 <= k < (imp[0] if imp else 140)]
        res.ok("Black Louie: the whole dash on the shoulder charge, then its last pose held 15 frames where it hit",
               14 <= len(imp) <= 15 and set(held) == {79} and an and all(a == 0x1F for a in an),
               f"hold frames {len(imp)}, mappings {sorted(set(held))}, animations {[hex(a) for a in an]}")


def _bomb_cells(l, seat=None):
    """[(k, sorted cells of the live bombs)]"""
    return [(k, sorted(c for i, owner, c, mo, obj in live if seat is None or owner == seat)) for k, live in _bombs(l)]


def _eval_yellow(res, logs):
    l = logs.get("l_yellow_train")
    if l:
        seq = _bomb_cells(l, 2)
        first = seq[0][1] if seq else []
        last = seq[-1][1] if seq else []
        want0 = [cell(x, ROW) for x in (3, 4, 5)]
        want1 = [cell(x, ROW) for x in (11, 12, 13)]
        together = all(len(c) == 3 and c[2] - c[0] == 2 for k, c in seq)
        res.ok("Yellow Louie: a row of 3 bombs rolls away together to the wall", first == want0 and last == want1 and together,
               f"{[hex(c) for c in first]} -> {[hex(c) for c in last]}")
        m = l.value("map")
        res.ok("Yellow Louie: the bombs' cells are marked at the end ($1052 bit 6)",
               bool(m) and bool(last) and all(m[c] & 0x40 for c in last), " ".join(f"{m[c]:02X}" for c in last) if m else "")
        n = len(_cmds(l, SFX["kick"]))
        res.ok("Yellow Louie: a kick sound", n >= 1, f"{n}")
    l = logs.get("l_yellow_pickup")
    if l:
        seq = _bomb_cells(l, 2)
        last = seq[-1][1] if seq else []
        res.ok("Yellow Louie: the rolling bomb takes the bomb it meets along",
               last == [cell(12, ROW), cell(13, ROW)], f"{[hex(c) for c in last]}")
    l = logs.get("l_yellow_soft")
    if l:
        seq = _bomb_cells(l, 2)
        last = seq[-1][1] if seq else []
        m1 = dict(l.values.get("map", [])).get(179)
        res.ok("Yellow Louie: the bomb stops at a soft block, which slides on to the wall",
               last == [cell(6, ROW)] and bool(m1) and m1[cell(7, ROW)] != 0x30 and m1[cell(13, ROW)] == 0x30,
               f"bomb {[hex(c) for c in last]}, map 7: {m1[cell(7, ROW)]:02X} 13: {m1[cell(13, ROW)]:02X}" if m1 else "")
    l = logs.get("l_yellow_block")
    if l:
        seq = _bomb_cells(l, 2)
        last = seq[-1][1] if seq else []
        m1 = dict(l.values.get("map", [])).get(149)
        res.ok("Yellow Louie: SB5's soft block kick; the block stops at a bomb, which rolls on to the wall",
               last == [cell(13, ROW)] and bool(m1) and m1[cell(3, ROW)] != 0x30 and m1[cell(8, ROW)] == 0x30,
               f"bomb {[hex(c) for c in last]}, map 3: {m1[cell(3, ROW)]:02X} 8: {m1[cell(8, ROW)]:02X}" if m1 else "")


# ---- Yellow Louie's soft block kick on every World 1 field stage (SB5's task $C4:57B8: object type 3, one 16 x 16
# OBJ piece at the object's x - 10, y - 8, its picture / palette from the table at $C2:1C1C + 3 * ($102F - $0D)),
# with 4 seats on Louies (P3 on the Yellow one): the block slides from cell 3 to the wall (cell 13) of a row walled
# in above / below (no enemy walks in; the ones on rows <= ROW + 1 moved out first) and, every frame of the slide
# dumped, looks like the stage's own soft block (the BG picture of the cells holding $30), and is one again at the end.
YK0 = 80                     # (the seats move from scenario frame ~50, later with some ROMs: placed before that, P3's
YK_DUMPS = tuple(YK0 + d for d in (10, 18, 26, 34, 42, 50, 58))      # cell followed late and Y found no block ahead)
YK_END = YK0 + 130
YK_REF = tuple(range(2, YK0, 6))       # dumps before the kick: the stage's soft block over its whole animation


def yellow_kick_fx(stage):
    return Fixture(f"s{stage:02X}_4p_la", stage=stage, ready=200, mounts=(RED, GREEN, YELLOW, BLACK))


def yellow_kick_scenarios(stage):
    st = [[1, "poke", 0x1662 + x, 1] for x in range(5, 24)] if stage in WORLD2 else []
    st += [[1, "burn", 20]] + _row(k=YK0)
    st += [[YK0, "cell", cell(x, y), 0x80] for x in range(1, 14) for y in (ROW - 1, ROW + 1)]
    if stage in WORLD2:              # (special floor of SB5's zone 2 stops the block: $7E:2700 bit 6, $7E:1152)
        st += [[YK0, "poke", b + 16 * ROW + x, 0] for b in (0x2700, 0x1152) for x in range(1, 14)]
    st += [[YK0, "evict", ROW + 1], [YK0 + 1, "place", 2, 2, ROW], [YK0 + 2, "poke", 0x1632 + 2, 1],
           [YK0 + 2, "cell", cell(3, ROW), 0x30], [YK0 + 6, "pad", 2, "y", 2]]
    if stage == GATE6_STAGE:         # 2-6: its rival (actor 4, the Magnet Bomber) kept in a corner from the start (its bombs stopped the block)
        st += [[k, "place", 4, 1, 11] for k in range(1, YK_END + 1, 4)]
    st += [[k, "read", "row", 0x1052 + 16 * ROW, 16] for k in range(YK0 + 4, YK_END + 1)]
    st += [[k, "dump", f"d{k}"] for k in YK_REF + YK_DUMPS + (YK_END,)]
    # The 2-6 rival intro overrides P3's facing and ignores Y until control returns.
    delay = 240 if stage == GATE6_STAGE else 0
    if delay:
        st = [[k + delay, *op] for k, *op in st]
    return _at([Scenario("l_yellow_kick", YK_END + 2 + delay, steps=st)])


def _bg_cell(d, layer, tx, ty):
    """16 x 16 colors (RGB555, -1 = see-through) of the BG layer's 2 x 2 map words at tile (tx, ty)."""
    import numpy as np
    out = np.full((16, 16), -1, np.int32)
    for j in range(2):
        for i in range(2):
            w = d.map_word(layer, tx + i, ty + j)
            idx = d.tile(layer, w & 0x3FF)
            if w & 0x4000:
                idx = idx[:, ::-1]
            if w & 0x8000:
                idx = idx[::-1]
            out[8 * j:8 * j + 8, 8 * i:8 * i + 8] = np.where(idx == 0, -1, d.cg[((w >> 10) & 7) * 16 + idx])
    return out


def _soft_ref(d):
    """(layer, picture, cells agreeing, soft cells): the stage's soft block on the BG layer / offset where every cell
    holding $30 (rows away from the test's) shows one picture that the free cells do not."""
    from collections import Counter
    # Identical tile words (including palette and flips) render identically
    # within this dump. Never share across animation frames or BG layers.
    pictures = {}

    def picture(c):
        tx, ty = 2 * (c & 15) + ox, 2 * (c >> 4) + oy
        key = (layer, d.map_word(layer, tx, ty), d.map_word(layer, tx + 1, ty),
               d.map_word(layer, tx, ty + 1), d.map_word(layer, tx + 1, ty + 1))
        if key not in pictures:
            pictures[key] = _bg_cell(d, layer, tx, ty).tobytes()
        return pictures[key]

    skip = range(ROW - 1, ROW + 2)
    soft = [c for c in range(256) if d.wram[0x1052 + c] == 0x30 and c >> 4 not in skip]
    free = [c for c in range(256) if d.wram[0x1052 + c] == 0 and c >> 4 not in skip]
    best = None
    for layer in (0, 1):
        for oy in range(-2, 3):
            for ox in range(-2, 3):
                pics = [picture(c) for c in soft]
                if not pics:
                    continue
                k, n = Counter(pics).most_common(1)[0]
                fr = sum(picture(c) == k for c in free)
                score = n / len(soft) - fr / max(1, len(free))
                if best is None or score > best[0]:
                    best = (score, layer, ox, oy, k, n)
    if not best:
        return None
    import numpy as np
    _, layer, ox, oy, k, n = best
    return layer, (ox, oy), np.frombuffer(k, np.int32).reshape(16, 16), n, len(soft)


def _obj_piece(d, p):
    """16 x 16 colors (-1 = see-through) of OAM piece p (poses.pieces: entry, x, y, w, tile, attr)."""
    import numpy as np
    from .dump import planar
    _, _, _, w, t, at = p
    tn = t | (at & 1) << 8
    img = np.zeros((w, w), np.int32)
    for ty in range(w // 8):
        for tx in range(w // 8):
            a = 0xC000 + 32 * ((tn + tx + 16 * ty) & 0x1FF)
            img[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8] = planar(d.vram[a:a + 32])
    if at & 0x40:
        img = img[:, ::-1]
    if at & 0x80:
        img = img[::-1]
    return np.where(img == 0, -1, d.cg[128 + ((at >> 1) & 7) * 16 + img])


def _kicked_piece(d):
    """The sliding block's OAM piece: an object of type 3 on the test row, its 16 x 16 piece at x - 10 (+-4: the
    OAM is built a frame behind), y - 8."""
    from . import poses as P
    sx, sy = d.w(0x1D3B), d.w(0x1D3D)
    yrow = (16 * ROW - sy) & 0xFFFF
    for o in range(0x60):
        w = d.wram
        if w[0x04FF + o] != 3 or w[0x05BF + o] | w[0x05C0 + o] << 8 != yrow:
            continue
        x = w[0x055F + o] | w[0x0560 + o] << 8
        if not (16 * 3 - sx) & 0xFFFF <= x <= (16 * 13 - sx) & 0xFFFF:
            continue
        ps = [p for p in P.pieces(d.oam) if p[3] == 16 and p[2] == yrow - 8 and abs(p[1] - (x - 10)) <= 4]
        return o, ps[0] if ps else None
    return None, None


def yellow_kick_eval(stage):
    def ev(logs, boot, tag):
        import numpy as np
        from .dump import Dump
        from .engine import OUT
        res = Result()
        name = STAGES.get(stage, f"{stage:02X}")
        l = _back(logs).get("l_yellow_kick")
        if not l:
            res.ok(f"{name} Yellow Louie kick: scenario ran", False)
            return res
        rows = l.values.get("row", [])
        moved = any(v[3] == 0x90 for k, v in rows)
        last = rows[-1][1] if rows else b""
        end_ok = bool(last) and last[13] == 0x30 and not any(last[3:13]) and 0x90 not in last
        res.ok(f"{name} Yellow Louie kick: the soft block slides from cell 3 to the wall (cell 13), no cell left $90",
               moved and end_ok, f"kicked {moved}, row at the end {last.hex() if last else '-'}")
        dump = lambda k: Dump(os.path.join(OUT, f"{tag}.log_l_yellow_kick_d{k}.dump"))
        dumps = {k: dump(k) for k in YK_REF + YK_DUMPS + (YK_END,)}
        refs = {k: _soft_ref(d) for k, d in dumps.items()}
        weak = [k for k, r in refs.items() if not r or r[3] < 0.8 * r[4]]
        if weak:
            res.ok(f"{name} Yellow Louie kick: the stage's soft block picture found on the BG", False,
                   " ".join(f"{k}: {refs[k][3]}/{refs[k][4]} cells" if refs[k] else f"{k}: none" for k in weak))
            return res
        pics = []                              # (the stage's animation frames of its soft block: stage_anim.asm)
        for r in refs.values():
            if not any(np.array_equal(r[2], q) for q in pics):
                pics.append(r[2])
        bad, seen = [], 0
        for k in YK_DUMPS:
            d = dumps[k]
            o, p = _kicked_piece(d)
            if o is None or d.wram[0x049F + o] == 0:
                continue                      # (stopped already)
            if p is None and d.wram[0x055F + o] == 16 * 4:
                continue                      # (just made, at its start: the OAM is built a frame behind)
            seen += 1
            if p is None:
                bad.append(f"{k}: no piece")
                continue
            got = _obj_piece(d, p)
            opaque = got >= 0
            wrong = min(int((opaque & (got != q)).sum()) for q in pics)
            if wrong > 4 or opaque.sum() < 0.5 * min((q >= 0).sum() for q in pics):
                bad.append(f"{k}: tile {p[4] | (p[5] & 1) << 8:03X} pal {(p[5] >> 1) & 7}: {wrong} px differ, "
                           f"{int(opaque.sum())} drawn")
        res.ok(f"{name} Yellow Louie kick: the sliding block is drawn as the stage's soft block (every dumped frame)",
               seen >= 3 and not bad, f"{seen} frames sliding; " + "; ".join(bad[:3]))
        de, (layer, (ox, oy), pic, _, _) = dumps[YK_END], refs[YK_END]
        endpic = _bg_cell(de, layer, 2 * 13 + ox, 2 * ROW + oy)
        o, p = _kicked_piece(de)
        gone = o is None or de.wram[0x049F + o] == 0 and p is None
        res.ok(f"{name} Yellow Louie kick: at its stop the block is the stage's soft block on the BG, its sprite gone",
               np.array_equal(endpic, pic) and gone,
               f"BG {'=' if np.array_equal(endpic, pic) else '!='} soft block, sprite {'gone' if gone else 'left'}")
        return res
    return ev


def _eval_b(res, logs):
    l = logs.get("l_pink_jump")
    if l:
        tr = dict(_track(l, 0))
        jump = [k for k, v in l.values.get("ride", []) if v[0] & 2]
        res.ok("Pink Louie: SB5's jump ($1782 bit 1) and its sound", bool(jump) and len(_reqs(l, SND_PINK, 58, 70)) == 1,
               f"{jump[:1]}..{jump[-1:]} sound {_reqs(l, SND_PINK)}")
        # its shadow on the ground (type 0 animation $0A, mapping 39: SB5's quarter $0EB drawn 4 times, flipped;
        # features/bombs.py), the 16 x 16 ellipse while the rider is up
        # (from 4 frames into the jump: its first frame follows the pad by 1-2 frames, as the boot's timing falls)
        bad = []
        for k, o in l.values.get("oam", []):
            if jump and k < jump[0] + 4:
                continue
            ps = [(o[4 * i], o[4 * i + 1], o[4 * i + 3] & 0xC0) for i in range(128)
                  if o[4 * i + 2] == 0xEB and not o[4 * i + 3] & 1 and o[4 * i + 1] < 0xE0]
            xs, ys = {x for x, _, _ in ps}, {y for _, y, _ in ps}
            if not (len(ps) == 4 and {f for _, _, f in ps} == {0, 0x40, 0x80, 0xC0} and len(xs) == len(ys) == 2
                    and max(xs) - min(xs) == 8 and max(ys) - min(ys) == 8):
                bad.append((k, ps))
        res.ok("Pink Louie: a shadow on the ground under the jump (4 pieces of tile $0EB, flipped)",
               l.values.get("oam") and not bad, f"{bad[:2]}")
    l = logs.get("l_type4_bomb")
    if l:
        fly = [(k, c, mo) for k, live in _bombs(l) for i, owner, c, mo, obj in live if mo & 0x30]
        res.ok("type 4 Louie: the bomb ahead is sent off (moving / flying)", bool(fly), f"{fly[:3]}")
    l = logs.get("l_type5_line")
    if l:
        got = sorted({c for k, c in _bomb_cells(l, 2) if k >= 54 for c in c})
        res.ok("type 5 Louie: SB5's Y drops a bomb under the rider ($C4:300C)", got == [cell(2, ROW)],
               f"{[hex(c) for c in got]}")
    hatch = _hatch_range()
    res.ok("eggs: louie_hatch draws 0-6 (the Black Louie too)", hatch == 6, f"{hatch}")


def _eval_egg(res, logs):
    l = logs.get("l_egg_order")
    if l:
        mchr, ride = l.value("mchr"), l.value("ride")
        got = [mchr[s] if ride and ride[s] & 0x80 else None for s in range(2)] if mchr else []
        res.ok("1-1 egg test: the eggs hatch Louies 0, 1, ... in the order taken (one of each, la_hatch)",
               got == [0, 1], f"{got}")
    l = logs.get("l_black_egg")
    if l:
        mchr, ride, mobj, slots = (l.value(n) for n in ("mchr", "ride", "mobj", "slots"))
        ok = bool(mchr and ride and mobj and mchr[3] == BLACK and ride[3] & 0x80 and mobj[3] < 0x80)
        res.ok("Black Louie: hatches out of an egg (type 6), P4 rides it", ok,
               f"types {mchr.hex() if mchr else ''} ride {ride.hex() if ride else ''}")
        res.ok("Black Louie: its own colors (a Louie palette slot)", ok and slots[mobj[3]] != 0xFF,
               f"slot {slots[mobj[3]] if ok else ''}")
        res.ok("Black Louie: its cry", len(_cmds(l, LOUIE_CRY + BLACK)) >= 1, f"{[hex(c) for k, c in l.cmds]}")
        ups = [a for k, a in l.anims.get(3, []) if k >= 170]
        res.ok("Black Louie: P4 rides it (a riding animation walking up)", any(RIDE_ALL[0] <= a <= RIDE_ALL[1] for a in ups)
               or any(a >= 0x05 for a in ups), f"{[hex(a) for a in ups]}")


def _hatch_range():
    p = os.path.join(_root(), "build", "Super Bomberman 6.sfc")
    if not os.path.exists(p):
        return None
    d = open(p, "rb").read()
    o = lambda a: ((a >> 16) & 0x3F) << 16 | (a & 0xFFFF)
    j = d[o(0xC45148):o(0xC45148) + 4]
    t = j[1] | j[2] << 8 | j[3] << 16
    b = d[o(t):o(t) + 4]
    if b[0] == 0x22:                       # (louie_abilities' la_hatch: SB5's random draw in its .random path)
        t = b[1] | b[2] << 8 | b[3] << 16
    i = d.find(bytes.fromhex("22 EB 1D C0"), o(t), o(t) + 64)
    return d[i - 1] if i >= 2 and d[i - 2] == 0xA9 else None


# ---------------------------------------------------------------- SB6 stage voices
# features/voice_sfx.py (asm/game_sfx.asm vs_*), stages voice_sfx.STAGES: "start" START_DELAY passes after SB5's
# stage start jingle is asked for (request 0/$20: after the jingle, before the music), a random "good" at the clear
# jingle (0/$21), as Hudson SFX voice_sfx.CMD / CMD_GOOD whose sample (directory voice_sfx.SRC) loops over a ring of
# BRR blocks = the cornered sound's part B ARAM (game_sfx b1-$DCFF), filled by the main loop behind the play
# position on idle time; after a voice, part B goes back there (the cornered sound is silent meanwhile, $7F:FBB1).
# Checked: the command and the S-DSP key-on (pitch; no other key-on ever plays directory SRC), every block the
# voice plays was in the ring before it played (no underrun) and no block was written until the one it replaces had
# played (2 blocks of margin), the clip plays to its END, B back afterwards (byte for byte), no main-loop pass lost
# while a voice plays or loads (frames without the loop hook $C0:0B2C). Cornered ($5E, directory game_sfx
# SRC_CORNER): its part A loops into B and plays to B's last block, in every stage whose SB1 song keeps B.
VOICE_HOOK = 0xC00B2C
VOICE_WRAM = 0x1FBE8                 # $7F:FBE8: on, record, clip, sent (word), pos (word), play... (game_sfx.asm)
VOICE_BOK = 0x1FBB1                  # $7F:FBB1: 1 = part B in ARAM
VOICE_B = 4                          # clip number of part B


def _part_b():
    from sb6.features import game_sfx
    rom = open(os.path.join(engine.ROOT, "Super Bomberman 5 (USA).sfc"), "rb").read()       # (as the build does: songs are freed in ours)
    return game_sfx.build(bytearray(rom), os.path.join(engine.ROOT, "assets", "sound"),
                          os.path.join(engine.ROOT, "build", "cache"))[3]["part_b"]


def voice_fx(stage=0x0D):
    return Fixture(f"s{stage:02X}_4p_voice", stage=stage, ready=2)


def _voice_steps(dsp_from, ring):
    return [[dsp_from, "dsplog"], [dsp_from, "spcwatch", ring[0], ring[1], 3]]


def voice_start_scenarios(ring, stage=None):
    n = 640
    w = 100 if stage in WORLD3 else 150    # (3-1 / 3-2 send its whole "start" into its ring from frame ~130: the watch sees it)
    st = _voice_steps(w, ring) + [[k, "read", "vs", VOICE_WRAM, 18] for k in range(0, n, 4)]
    st += [[k, "read", "bok", VOICE_BOK, 1] for k in range(0, n, 4)] + [[n - 5, "dsplog"]]
    return [Scenario("v_start", n, steps=st, exec=(VOICE_HOOK,))]


def voice_clear_scenarios(stage, ring):
    n = 560 + (HATCH_TO - PORTAL_TO if stage in (HATCH_STAGE, GATE6_STAGE) else 0)
    sc = w31_scenarios()[0] if stage == W3_FIRST else portal_scenarios(stage)[0]    # (3-1: its cores end it)
    st = [s for s in sc.steps if s[1] != "dsplog" and not (s[1] == "read" and str(s[2])[:1] in "md")
          and not (stage == W3_FIRST and (s[1] == "door" or s[0] >= n))]
    w = n - 260
    st += _voice_steps(w, ring) + [[n - 5, "dsplog"]]
    st += [[k, "read", "vs", VOICE_WRAM, 18] for k in range(w, n, 4)]
    st += [[k, "read", "bok", VOICE_BOK, 1] for k in range(w, n, 4)]
    return [Scenario("v_clear", n, steps=st, exec=(VOICE_HOOK,))]


def voice_end_scenarios(stage, ring):
    """The boss stages' end (voice_sfx.END_STAGES): the 1-6 tournament / the 1-7 fight up to the boss clear jingle
    (0/$22, after SB5's boss victory music is uploaded) and 90 frames on: "good" from the end ring."""
    if stage == 0x68:
        sc, n, w = b17_scenarios()[0], 2800, 2600
    elif stage == VENUS_STAGE:
        sc, n, w = b38_scenarios()[0], 2300, 1850
        sc.steps = [[s[0] - 119, *s[1:]] for s in sc.steps if s[0] > 119]       # (this suite's fixture starts at frame 120)
        sc.steps.insert(0, [1, "invincible", 1])
    elif stage == SUN_STAGE:
        sc, n, w = b27_scenarios()[0], 3350, 2950   # (2-7: victory music ~2985, clear jingle ~3085)
    elif stage == 0x31:                             # (3-7: the Pretty Bomber's third hit, then her way back)
        sc, n, w = Scenario("v_end", 2300, steps=[[f - 120, "burn", 6, 4] for f in BOSS3_REAL]), 2300, 1000
    else:
        sc, n, w = b16_scenarios()[0], 3300, 1950   # (the Golden's death moves with the ROM: ~2100-2950)
    st = [s for s in sc.steps if s[0] < n and s[1] in ("burn_clown", "burn", "pad")]
    st += _voice_steps(w, ring) + [[n - 5, "dsplog"]]
    st += [[k, "read", "vs", VOICE_WRAM, 18] for k in range(w, n, 4)]
    st += [[k, "read", "bok", VOICE_BOK, 1] for k in range(w, n, 4)]
    return [Scenario("v_end", n, steps=st, exec=(VOICE_HOOK,))]


def corner_scenarios(b_lo):
    """P1 walled in with a bomb ~500 frames into the stage (after "start": B back)."""
    st = arenas([0])
    cx, cy = QUAD[0]
    # (the walls again right before the bomb: 1-6's rival may have burned one)
    st += [[k, "cell", c, 0x30] for k in (3, 205, 219)
           for c in (cell(cx + 1, cy), cell(cx - 1, cy), cell(cx, cy + 1), cell(cx, cy - 1))]
    st += [[208, "dsplog"], [208, "spcwatch", b_lo, 0xDCFF, 3], [206, "read", "bok", VOICE_BOK, 1],
           [220, "pad", 0, "a", 3], [315, "dsplog"]]
    return [Scenario("v_corner", 320, steps=st)]


def _voice_ring(l, ring, nr, ns, src=None):
    """-> (key-ons [(k, voice, pitch)], clips played to their end (blocks), worst lead, worst margin behind,
    problems)"""
    from sb6.features import voice_sfx as V
    regs, kons = {}, []
    for k, cyc, r, v in l.dsp:
        regs[r] = v
        if r == 0x4C:
            for n in range(8):
                if v >> n & 1 and regs.get(16 * n + 4) == (V.SRC if src is None else src):
                    kons.append((k, n, regs.get(16 * n + 2, 0) | regs.get(16 * n + 3, 0) << 8))
    playing, P, last_p, F, played = False, 0, 0, None, []
    lead, gapw, bad, ki = 10 ** 9, 10 ** 9, [], 0
    for kind, k, addr, brr in l.spc:
        while ki < len(kons) and kons[ki][0] <= k:
            playing, P, last_p = True, 0, 0
            F = nr - 1 if F is None else F       # (the ring was filled before the watch began)
            ki += 1
        if playing and ring <= brr < ring + 9 * nr:
            p = (brr - ring) // 9
            d = (p - last_p) % nr
            if F + 1 in ns and P + d > F:
                playing = False                  # past its last block: END (the S-DSP goes on silently)
                played.append(F + 1)
            elif d > 40:
                bad.append(f"{k}: jumped {last_p}->{p}")
            P, last_p = P + d, p
        if kind == "A" and ring <= addr < ring + 9 * nr and (addr - ring) % 9 == 0:
            w = (addr - ring) // 9
            if F is None:
                j = w
            elif w == 0 and (F + 1) % nr:
                j, playing = 0, False            # another clip's first blocks
            else:
                dd = (w - F - 1) % nr
                j = F + 1 + (dd if dd < nr // 2 else dd - nr)
            if playing and j >= nr:
                gapw = min(gapw, P - (j - nr))
                if P - (j - nr) < 2:
                    bad.append(f"{k}: block {j} written over {j - nr} while block {P} plays")
            F = j if F is None or j == 0 else max(F, j)
        if playing and P >= F and F + 1 in ns:
            playing = False                      # its last block (END)
            played.append(F + 1)
        if playing:
            lead = min(lead, F - P)
            if F < P:
                bad.append(f"{k}: block {P} plays, the ring holds up to {F}")
        if len(bad) > 8:
            break
    return kons, played, lead, gapw, bad


def _voice_lags(l, k0, n):
    hooks = set()
    for m in l.msgs:
        f = m.split()
        if len(f) > 3 and f[2] == "exec" and int(f[3], 16) == VOICE_HOOK:
            hooks.add(int(f[1]))
    return [k for k in range(k0, k0 + n) if k not in hooks]


def voice_plan(stage):
    """build/voice_plan.json (voice_sfx.late): ring, nr, shared (B goes back to the ring's top), steps ("start"
    that many semitones lower), pitch of "start", its blocks."""
    import json
    return {p["stage"]: p for p in json.load(open(os.path.join(engine.ROOT, "build", "voice_plan.json")))}[stage]


def _aram(tag, name):
    return open(os.path.join(engine.OUT, f"{tag}.log_{name}_aram.bin"), "rb").read()


def voice_eval(kind, stage, tag):
    sn = STAGES.get(stage, f"${stage:02X}")

    def ev(logs, boot):
        from sb6.features import crowd, voice_sfx as V
        res = Result()
        name = "v_" + kind
        l = logs.get(name)
        if not res.ok(f"{sn} voice {kind}: scenario ran", l is not None, ""):
            return res
        try:
            aram = _aram(tag, name)
        except OSError as e:
            res.ok(f"{sn} voice {kind}: ARAM dump", False, str(e))
            return res
        plan = voice_plan(V.END_KEY if kind == "end" else stage)
        ring, nr, shared = plan["ring"], plan["nr"], plan["shared"]
        src = plan.get("src", V.SRC)
        clips = V.clips(os.path.join(engine.ROOT, "assets", "sound"), plan["steps"])
        ns = [len(d) // 9 for d, _ in clips]
        pitch = plan["pitch"] if kind == "start" else V.PITCH
        rate = pitch * 32000 / 4096
        res.ok(f"{sn} voice {kind}: directory ${src:02X} = the ring (${ring:04X}, {nr} blocks"
               f"{', part B at its top' if shared else ''})",
               (aram[0xFD00 + 4 * src] | aram[0xFD01 + 4 * src] << 8) == ring, "")
        jingle = {"start": 0x20, "clear": 0x21, "end": 0x22}[kind]
        asked = [k for k, g, i in l.reqs if (g, i) == (0, jingle)]
        if kind == "start" and plan.get("good_only"):
            # (1-2: "good" only, its ring is the song's piano: "start" never asked for, never keyed on)
            kons = _voice_ring(l, ring, nr, set(ns), src)[0]
            music = [k for k, g, i in l.reqs if (g, i) == (0, 6)]
            res.ok(f"{sn} voice start: none (good only): jingle, music, no voice SFX, no key-on of ${src:02X}",
                   bool(asked and music) and not [c for k, c in l.cmds if c in (V.CMD, V.CMD_GOOD)] and not kons,
                   f"jingle {asked[:1]}, music {music[:1]}, key-ons {kons[:2]}")
            wr = [x for x in l.spc if x[0] == "A"]
            res.ok(f"{sn} voice start: the song's sample at the ring (${ring:04X}) never written while the stage plays",
                   not wr, f"writes {wr[:3]}")
            return res
        if kind == "start" and plan.get("no_start"):
            # (2-6, voice_sfx.NO_START: Unity's boss intro, the music right after the start jingle, no "start"; the
            # load put part B at the ring's top, so the cornered sound may play from the first frame)
            from sb6.features import world2 as W2
            kons = _voice_ring(l, ring, nr, set(ns), src)[0]
            music = [k for k, g, i in l.reqs if (g, i) == (0, 6)]
            res.ok(f"{sn} voice start: none: jingle, no voice SFX, no key-on of ${src:02X}",
                   bool(asked) and not [c for k, c in l.cmds if c in (V.CMD, V.CMD_GOOD)] and not kons,
                   f"jingle {asked[:1]}, key-ons {kons[:2]}")
            res.ok(f"{sn} voice start: the music {W2.START6_MUSIC} frames after the jingle's request (+-2), once",
                   bool(asked and len(music) == 1 and abs(music[0] - asked[0] - W2.START6_MUSIC) <= 2),
                   f"jingle {asked[:1]}, music {music}")
            bok = [v[0] for k, v in l.values.get("bok", []) if asked and k >= asked[0]]
            res.ok(f"{sn} voice start: part B in the ring from the start ($7F:FBB1 = 1)", bool(bok) and all(bok),
                   f"{sorted(set(bok))}")
            return res
        sfx = V.CMD if kind == "start" else V.CMD_GOOD
        after = [(k, c) for k, c in l.cmds if c in (V.CMD, V.CMD_GOOD) and asked and k >= asked[0]]
        cmd = [k for k, c in after]
        lo, hi = (V.START_DELAY - 1, V.START_DELAY + 2) if kind == "start" else (0, 20)
        res.ok(f"{sn} voice {kind}: jingle (0/${jingle:02X}) -> SFX ${sfx:02X} {lo}-{hi} frames later",
               bool(asked and cmd and after[0][1] == sfx and lo <= cmd[0] - asked[0] <= hi),
               f"jingle {asked[:2]}, SFX {cmd[:3]}")
        if kind == "start":
            music = [k for k, g, i in l.reqs if (g, i) == (0, 6)]
            ends = cmd[0] + 2 + ns[0] * 16 * 60 // int(rate) if cmd else 0
            res.ok(f"{sn} voice start: after the jingle's last note, over before the stage music",
                   bool(cmd and asked and music and cmd[0] - asked[0] >= 90 and ends < music[0]),
                   f"jingle {asked[:1]}, start {cmd[:1]}-{ends}, music {music[:1]}")
        kons, played, lead, gapw, bad = _voice_ring(l, ring, nr, set(ns), src)
        kons = [x for x in kons if asked and x[0] >= asked[0]]
        res.ok(f"{sn} voice {kind}: one key-on of directory ${src:02X} at pitch ${pitch:04X} (+-3), <= 6 frames after it",
               bool(len(kons) == 1 and abs(kons[0][2] - pitch) <= 3 and cmd and 0 <= kons[0][0] - cmd[0] <= 6),
               " ".join(f"{k}:v{n}:{p:04X}" for k, n, p in kons))
        want = [ns[0]] if kind == "start" else ns[1:]
        res.ok(f"{sn} voice {kind}: the clip plays to its END from the ring (${ring:04X}, {nr} blocks)",
               bool(played and played[0] in want), f"played {played}, clip blocks {want}")
        res.ok(f"{sn} voice {kind}: every block in the ring before it plays, none written over an unplayed one",
               not bad and lead >= 0 and gapw >= 2,
               f"worst lead {lead}, worst margin behind {gapw}; " + "; ".join(bad[:4]))
        k0 = kons[0][0] if kons else 0
        if kons:
            lags = _voice_lags(l, k0, 70)
            res.ok(f"{sn} voice {kind}: no main-loop pass lost while it plays", not lags, f"lost {lags}")
        vs = dict(l.values.get("vs", []))
        bok = dict(l.values.get("bok", []))
        b = _part_b()
        if kind == "end" or plan.get("good_only"):   # (SB5's boss victory song: B as SB5's songs have it, nobody
            # cornered; 1-2: no B in ARAM, the stage is over)
            return res
        if not shared:
            res.ok(f"{sn} voice {kind}: part B stays in ARAM ($7F:FBB1 = 1 until the clear jingle)",
                   all(v[0] == 1 for k, v in bok.items() if vs.get(k, b"\0")[0] == 0xA5
                       and not (kind == "clear" and asked and k >= asked[0]))
                   and aram[crowd.HIGH_LO - len(b):crowd.HIGH_LO] == b, "")
            return res
        # (then the gate's sound is loaded below it where both fit: clip VOICE_B + 1, asm/game_sfx.asm vs_room)
        back = [k for k in sorted(vs) if k > k0 and vs[k][0] == 0xA5 and bok.get(k, b"\0")[0] == 1 and (vs[k][2] == VOICE_B + 1
                or vs[k][2] == VOICE_B and (vs[k][3] | vs[k][4] << 8) == len(b) // 9 and vs[k][7] == 2)]
        res.ok(f"{sn} voice {kind}: then part B goes back to the ring's top on idle time ($7F:FBB1 = 1)", bool(back),
               f"back at {back[:1]}")
        if back and kons:
            lags = _voice_lags(l, k0 + 70, max(0, back[0] - k0 - 70))
            res.ok(f"{sn} voice {kind}: no main-loop pass lost while B loads", not lags, f"lost {lags}")
            res.ok(f"{sn} voice {kind}: part B back byte for byte", aram[crowd.HIGH_LO - len(b):crowd.HIGH_LO] == b, "")
        if kind == "start":
            silent = [k for k in sorted(bok) if asked and asked[0] <= k and bok[k][0] != 1]
            res.ok(f"{sn} voice start: the cornered sound waits for B only while the voice holds the ring",
                   bool(back) and all(k < back[0] for k in silent), f"B missing at {silent[:1]}-{silent[-1:]}")
        return res
    return ev


def corner_eval(stage, tag):
    sn = STAGES.get(stage, f"${stage:02X}")

    def ev(logs, boot):
        from sb6.features import crowd, game_sfx as G
        res = Result()
        l = logs.get("v_corner")
        if not res.ok(f"{sn} cornered: scenario ran", l is not None, ""):
            return res
        aram = _aram(tag, "v_corner")
        b = _part_b()
        b1 = crowd.HIGH_LO - len(b)
        from sb6.features import voice_sfx as V
        voiced = stage in V.STAGES
        first = [v for k, v in l.values.get("bok", [])][:1]
        res.ok(f"{sn} cornered: part B in ARAM (${b1:04X}-$DCFF{', $7F:FBB1 = 1' if voiced else ''})",
               aram[b1:crowd.HIGH_LO] == b and (not voiced or (first and first[0][0] == 1)), "")
        loop = aram[0xFD00 + 4 * G.SRC_CORNER + 2] | aram[0xFD00 + 4 * G.SRC_CORNER + 3] << 8
        res.ok(f"{sn} cornered: part A loops into B (directory ${G.SRC_CORNER:02X})", loop == b1, f"loop ${loop:04X}")
        cmd = [k for k, c in l.cmds if c == G.CMD_CORNER]
        res.ok(f"{sn} cornered: SFX ${G.CMD_CORNER:02X}", bool(cmd), f"{cmd[:3]}")
        regs, kon = {}, None
        for k, cyc, r, v in l.dsp:
            regs[r] = v
            if r == 0x4C and v & 8 and regs.get(0x34) == G.SRC_CORNER and kon is None:
                kon = k
        last = max([brr for kind, k, a, brr in l.spc if kind == "B" and kon is not None and k >= kon
                    and b1 <= brr < crowd.HIGH_LO] or [0])
        res.ok(f"{sn} cornered: plays through part B to its end (sampled once a frame: within 12 blocks)",
               bool(kon is not None and last >= crowd.HIGH_LO - 9 * 12), f"key-on {kon}, last block ${last:04X}")
        writes = [k for kind, k, a, brr in l.spc if kind == "A"]
        res.ok(f"{sn} cornered: nothing written into B meanwhile", not writes, f"{writes[:3]}")
        return res
    return ev


# ---------------------------------------------------------------- pause -> RETURN TO WORLD MAP: the stage markers
# SB5's marker op ($C2:0EBD) loaded the marker sheet with the width of the stage's last sprite load ($0AE4): after
# 1-3 (6 columns) the open stages' flags (OBJ tile 12) showed stage tiles (features/world1.py markers: $C0:1F03).
# Each stage: pause, RETURN TO WORLD MAP, YES; on the map every marker sprite (OAM palette 1, 8x8) must use OBJ
# columns the map's allocator gave out ($7E:2FAA: 16 columns per 1 KB page, $FF free).
WMAP_MAP = 270                      # frames from Start to a world map with its markers up (~235 measured)


def wmap_scenarios(stage):
    p = 1150 if stage == 0x6C else 910 if stage in (0x68, 0x6A, 0x31) else PAUSE_FROM            # (1-7's intro holds the players: as pierce_scenarios)
    if stage == 0x27:                                    # (2-4's song, SB2's 4-1, starts with 4 drum hits over 0.7 s)
        p += 60
    n = p + WMAP_MAP
    st = [[p, "pad", 0, "start", 3], [p + 40, "pad", 0, "down", 3], [p + 60, "pad", 0, "start", 3],
          [p + 80, "pad", 0, "down", 3], [p + 100, "pad", 0, "start", 3]]
    st += [[k, "read", "m", 0x1031, 1] for k in range(p, n, 10)]
    st += [[n - 2, "read7e", "omap", 0x2FAA, 256], [n - 2, "readoam", "oam"]]
    if stage in WORLD3:              # World 3 open (2-7's clear flag, features/world3.py OPEN_BIT): the Hall shows 3-1's portal
        st += [[p - 5, "poke", W3_OPEN[0], W3_OPEN[1]], [n - 2, "read", "zone", 0x1036, 1]]
    return [Scenario("wmap", n, steps=st)]


W3_OPEN = (0x2900 + (0x6A + 3) // 8, 1 << ((0x6A + 3) % 8))     # ($7E:2900 bit 2-7 + 3; asm/world3.asm w3_locked)
W3_MARKERS = 5                   # 3-1 through 3-5 open together after 2-7


def wmap_eval(stage):
    name = STAGES[stage]

    def ev(logs, boot, tag):
        res = Result()
        l = logs["wmap"]
        modes = [v[0] for _, v in l.values.get("m", [])]
        res.ok(f"{name}: pause -> RETURN TO WORLD MAP -> YES leads to the map (mode 3)", 3 in modes,
               f"modes {sorted(set(modes))}")
        omap, o = l.value("omap"), l.value("oam")
        if omap is None or o is None:
            res.ok(f"{name}: world map dumped", False, "")
            return res
        marks, bad = 0, []
        for s in range(128):
            y, attr = o[4 * s + 1], o[4 * s + 3]
            big = (o[512 + s // 4] >> (2 * (s % 4) + 1)) & 1
            if y >= 0xE0 or (attr >> 1) & 7 != 1 or big:
                continue
            t = o[4 * s + 2] | (attr & 1) << 8
            marks += 1
            col = 16 * (t >> 5) + (t & 15)
            if omap[col] == 0xFF:
                bad.append(f"sprite {s} tile ${t:02X} (column {col} free)")
        want = W3_MARKERS if stage in WORLD3 else 7
        res.ok(f"{name}: the world map shows its {want} stage markers", marks >= want, f"{marks} marker sprites")
        if stage in WORLD3:
            z = l.value("zone")
            res.ok(f"{name}: the map opens on the World 3 Hall (ZONE3, $1036 = 2)", z is not None and z[0] == 2,
                   z.hex() if z else "")
        res.ok(f"{name}: every marker drawn from the marker sheet's columns (not the stage's leftovers)", not bad,
               "; ".join(bad[:4]))
        return res
    return ev


# ---------------------------------------------------------------- world map music: SB1's / SB2's drivers
# features/world_map.py uploads only the parts of SB1's / SB2's sound RAM the map plays (DRIVERS keep; SB1's
# samples read from the World 1 songs' copies). ZONE1: SB1's driver (S-DSP DIR $A3), its map song sounds samples
# 2, 4, 7 and SFX 0 (port 1 $80, SB5's move) sample 6 on voice 0; ZONE2 (R): SB2's (DIR $58), samples 2-6,
# $0A, $0B and SFX $51 (port 0) sample 8 on voice 0. The S-DSP registers are read every 4 frames (a voice sounds
# when its ENVX > 0); frames from the map's Start (WMAP_MAP; the song starts ~300 frames later).
WMUS_SB1 = (0xA3, {2, 4, 7}, 6)       # (DIR, samples the song sounds, the move SFX's sample on voice 0)
WMUS_SB2 = (0x58, {2, 3, 5, 0x0A, 0x0B}, 8)     # (its song starts ~400 frames after R: $0A at ~+700)
WMUS_SFX1, WMUS_R, WMUS_SFX2, WMUS_ACC, WMUS_END = 400, 450, 1300, 1350, 1650
# A on ZONE2 (WMUS_ACC) chooses a stage: SFX $52 = SB6's recording (sample $13, voice 0) to its end over the map song,
# which sounds in every sample until the driver leaves (the stage's load)
WMUS_ACC_SAMPLE, WMUS_ACC_FRAMES = 0x13, 41      # the recording: 0.70 s


def wmap_music_scenarios():
    p = PAUSE_FROM
    m = p + WMAP_MAP
    st = [[p, "pad", 0, "start", 3], [p + 40, "pad", 0, "down", 3], [p + 60, "pad", 0, "start", 3],
          [p + 80, "pad", 0, "down", 3], [p + 100, "pad", 0, "start", 3], [m + WMUS_SFX1, "apu", 1, 0x80],
          [m + WMUS_SFX2, "apu", 0, 0xD1]]
    st += [[m + WMUS_R + 30 * i, "pad", 0, "r", 4] for i in range(3)]
    st += [[m + WMUS_ACC - 20, "poke", 0x4DB2, 0x6A]]     # (reached up to 2-7: SB5's test in w3_play lets ZONE2's stage
    st += [[m + WMUS_ACC, "pad", 0, "a", 4]]              # play; a fixture boots with no save now, engine.fresh_sram)
    st += [[k, "dspread", "dsp"] for k in range(m + 200, m + WMUS_END, 4)]
    st += [[k, "read", "z", 0x1036, 1] for k in range(m, m + WMUS_END, 20)]
    st += [[k, "read", "wmode", 0x1031, 1] for k in range(m, m + WMUS_END, 4)]
    return [Scenario("wmap_music", m + WMUS_END, steps=st)]


def wmap_music_eval(logs, boot, tag):
    res = Result()
    l = logs["wmap_music"]
    m = PAUSE_FROM + WMAP_MAP
    regs = l.values.get("dsp", [])
    z2 = next((k for k, v in l.values.get("z", []) if v[0] == 1), None)
    res.ok("world map: R goes to ZONE2", z2 is not None, "")
    for name, (d, song, sfx), a, b, at in (("ZONE1 (SB1's driver)", WMUS_SB1, m, m + WMUS_R, m + WMUS_SFX1),
                                         ("ZONE2 (SB2's driver)", WMUS_SB2, m + WMUS_R, m + WMUS_END, m + WMUS_SFX2)):
        win = [(k, r) for k, r in regs if a <= k < b]
        dk = sorted({r[0x5D] for _, r in win})
        res.ok(f"world map {name}: sample directory ${d:02X}00", d in dk, " ".join(f"${v:02X}" for v in dk))
        got = {r[16 * v + 4] for k, r in win if r[0x5D] == d for v in range(1, 8) if r[16 * v + 8]}
        res.ok(f"world map {name}: the map song sounds its samples", song <= got,
               f"missing {sorted(song - got)}, sounding {sorted(got)}")
        hit = [k for k, r in win if at <= k < at + 40 and r[0x5D] == d and r[4] == sfx and r[8]]
        res.ok(f"world map {name}: the move SFX plays (voice 0, sample {sfx})", bool(hit), f"frames {hit[:3]}")
    acc = [(k, r) for k, r in regs if k >= m + WMUS_ACC]
    heard = [k for k, r in acc if r[0x5D] == 0x58 and r[4] == WMUS_ACC_SAMPLE and r[8]]
    res.ok("world map ZONE2: a stage is chosen: the accept recording plays to its end (voice 0)",
           bool(heard) and abs(heard[-1] - heard[0] - WMUS_ACC_FRAMES) <= 8, f"frames {heard[:1]} - {heard[-1:]}")
    load = next((k for k, r in acc if r[0x5D] != 0x58 or r[0x6C] & 0xC0), m + WMUS_END)   # (the driver leaves: FLG $E0)
    gaps = [k for k, r in acc if k < load and not any(r[16 * v + 8] for v in range(1, 8))]
    res.ok("world map ZONE2: the map song goes on until the stage loads", load > m + WMUS_ACC + WMUS_ACC_FRAMES
           and len(gaps) < 4, f"driver left at +{load - m - WMUS_ACC}, silent {gaps[:6]}")
    return res


# ---------------------------------------------------------------- World 3 Hall (features/world3.py, asm/world3.asm)
# From 1-1's pause, RETURN TO WORLD MAP, then R until the map stops: ZONE3 ($1036 = 2) is the World 3 Hall and the last
# zone (Worlds 4 and 5 are out: R does nothing more). Closed (2-7 not cleared): no portal, no marker, the cursor on no
# stage ($1038 = 0), START plays nothing. Open: 3-1's portal and marker, the cursor on 3-1 ($1038 = $2B), START plays it.
# Opened again with 3-1 cleared too: 3-1 can be played again (Unity's portals stay open), 3-6 stays closed until all five are cleared.
# START opens the Hall as a stage of its own (W3_HALL, asm/w3hall.asm): the seats at Unity's spots, held; A: they all
# walk into the chosen portal's beam (hidden there) and its stage plays; w3hallb: B in the Hall goes back to the map.
W3_FIRST = 0x2B
W3_HALL = 0x33
W3_R = 4                         # R presses (two would reach ZONE3)
W3_HALL_A = 700                  # frames from START to A in the Hall (its load, the beams drawn)
W3_HALL_END = 1300
W3_CHIP = 0x7FE020                 # asm/w3hall.asm: the chip's parts shown, cleared, revealed ($80 + part), its frames
W3_PEND = 0x7FFDEF                 # world3.PEND: $80 = the stage played was not cleared when it started
W3_MUSIC_LEAD = 150              # frames from the Hall's mode to its music request (its load ~140; Unity: the music at once;
#                                  SB5's request came ~180 frames after the field was in)


def w3_scenarios():
    p = PAUSE_FROM
    m = p + WMAP_MAP

    def sc(name, flags, start, hall=None, move=None):
        st = [[p - 5, "poke", a, v] for a, v in flags]
        st += [[p, "pad", 0, "start", 3], [p + 40, "pad", 0, "down", 3], [p + 60, "pad", 0, "start", 3],
               [p + 80, "pad", 0, "down", 3], [p + 100, "pad", 0, "start", 3]]
        st += [[m + 300 + 200 * i, "pad", 0, "r", 4] for i in range(W3_R)]
        h = m + 300 + 200 * W3_R
        st += [[h, "read", "zone", 0x1036, 4], [h, "readoam", "oam"], [h, "shot", "hall"]]
        if start:
            st += [[h + 20, "pad", 0, "start", 3]]
        end = h + (W3_HALL_END if hall else 500)
        if hall:
            a = h + 20 + W3_HALL_A
            if name in ("w3after4","w3after5","w3after6"):
                st += [[a-45,"pad",0,"down",3],[a-15,"read","exit",0x7FFDE5,1]]
            if name == "w3open":
                for n in range(5):
                    st += [[a-8, "shot", f"select{n}"], [a-8, "read", "sel", 0x7FFDE5, 1]]
                    st += [[a, "pad", 0, "right" if n < 4 else "left", 3]]
                    a, end = a+32, end+32
                for _ in range(3):
                    st += [[a, "pad", 0, "left", 3]]
                    a, end = a+32, end+32
            if name == "w3after7":
                # One press, one delayed repeat, release and a fresh reverse tap.
                st += [[a-100, "pad", 0, "left", 34],
                       [a-80, "read", "held", 0x7FFDE5, 1],
                       [a-68, "read", "repeat", 0x7FFDE5, 1],
                       [a-62, "shot", "chipframe"],
                       [a-55, "pad", 0, "right", 3],
                       [a-35, "pad", 0, "right", 3]]
            if move:                                # another portal first
                st += [[a, "pad", 0, move, 3], [a + 30, "read", "chosen", 0x7FFDE5, 1]]
                a, end = a + 40, end + 60
            st += [[a - 10, "read", "cells0", 0x16AA, 4], [a - 10, "shot", "inhall"], [a - 10, "read", "hst", 0x7FFDE4, 1],
                   [a, "pad", 0, hall, 3]]
            st += [[k, "read", "cells", 0x16AA, 4] for k in range(a, a + 300, 10)]
            st += [[k, "read", "hall", 0x7FFDE4, 4] for k in range(a, a + 300, 10)]
            st += [[k, "read", "hin", 0x7FFDE7, 1] for k in range(a, a + 300, 5)]
            st += [[k, "read", "hobj", 0x17FA, 4] for k in range(a, a + 300, 5)]
            st += [[k, "read", "hblink", 0x085F, 48] for k in range(a, a + 300, 5)]
            st += [[k, "readoam", "hoam"] for k in range(a, a + 300, 5)]
            st += [[a - 10, "read", "hface", 0x1632, 4], [h + 20 + 150, "read", "hshield", 0x170A, 4],
                   [h + 20 + 150, "read", "hstate", 0x15A2, 4]]
            st += [[k, "read", "chip", W3_CHIP, 4] for k in range(h, a, 8)]
            st += [[k, "read", "hceleb", 0x7FE000, 3] for k in range(h, a, 8)]
        st += [[k, "read", "m", 0x1031, 1] for k in range(h, end, 10)]
        return Scenario(name, end, steps=st)
    bit = W3_OPEN
    cleared = (0x2900 + (W3_FIRST + 3) // 8, 1 << ((W3_FIRST + 3) % 8))
    again = [bit, cleared] if bit[0] != cleared[0] else [(bit[0], bit[1] | cleared[1])]
    again = again + [(W3_PEND, 0x80)]           # (and 3-1 was just cleared for the first time: its part's reveal)
    # Reach the last unlocked stage via EXIT, or directly from 3-1 for the chip.
    unlocks = []
    flags = dict([bit])
    for count in range(1, 8):
        stage = W3_FIRST + count - 1
        addr = 0x2900 + (stage + 3) // 8
        flags[addr] = flags.get(addr, 0) | (1 << ((stage + 3) % 8))
        if count >= 4:
            unlocks.append(sc(f"w3after{count}", flags.items(), True, "a", "down" if count == 6 else "right"))
    return unlocks + [sc("w3closed", [], True), sc("w3open", [bit], True, "a"), sc("w3again", again, True, "a"),
            sc("w3exit", [bit], True, "a", "down"), sc("w3exitstart", [bit], True, "start", "down"),
            sc("w3hallb", [bit], True, "b"), sc("w3second", again, True, "a", "right")]


def w3_eval(logs, boot, tag):
    res = Result()

    def markers(o):
        n = 0
        for s in range(128):
            y, attr = o[4 * s + 1], o[4 * s + 3]
            big = (o[512 + s // 4] >> (2 * (s % 4) + 1)) & 1
            if y < 0xE0 and (attr >> 1) & 7 == 1 and not big:
                n += 1
        return n

    def label(name, shot, n):
        """The Hall's label on a shot = "WORLD 3-n" whole (n 0: none of its pixels)."""
        from .engine import OUT
        from PIL import Image
        import numpy as np
        from sb6.features import world3 as W3
        look = np.array([(0, 0, 0)] + W3.HALL_PINK + [W3.HALL_DARK])
        with Image.open(os.path.join(OUT, f"{tag}.log_{name}_{shot}.png")) as im:
            rgb = np.asarray(im.convert("RGB"), int)[24:35, 8:72] >> 3
        if not n:
            return not (rgb == look[-1]).all(axis=2).any()
        lab = W3.hall_label(n)[5:]              # (screen lines 24-34, x 8-71)
        return np.array_equal(rgb[lab > 0], look[lab[lab > 0]])
    # (qa_check runs each scenario in its own Mesen process: an evaluator sees one log; a missing one is its failure)
    for count, stage in enumerate((0x2F, 0x30, 0x31, 0x6C), 4):
        l = logs.get(f"w3after{count}")
        if l is None:
            continue
        modes = [v[0] for _, v in l.values["m"]]
        chosen = l.value("chosen")
        if count == 7:
            res.ok("Hall holds one step for 20 frames", l.value("held") == bytes([5]))
            res.ok("Hall repeats once by frame 32", l.value("repeat") == bytes([7]))
        res.ok(f"Hall after 3-{count}: last open portal is 3-{count + 1}", chosen == bytes([count]), str(chosen))
        res.ok(f"Hall after 3-{count}: its label is WORLD 3-{count + 1}", label(f"w3after{count}", "inhall", count + 1))
        res.ok(f"Hall after 3-{count}: A enters 3-{count + 1}",
               W3_HALL in modes and stage in modes[modes.index(W3_HALL):], str(sorted(set(modes))))
    for name in ("w3exit", "w3exitstart"):
        l = logs.get(name)
        if l is not None:
            modes = [v[0] for _, v in l.values.get("m", [])]
            after = modes[modes.index(W3_HALL):] if W3_HALL in modes else []
            res.ok(f"{name}: down selects EXIT", l.value("chosen") == bytes([8]))
            res.ok(f"{name}: no label with EXIT chosen", label(name, "inhall", 0))
            res.ok(f"{name}: confirm returns to the map", 3 in after and W3_FIRST not in after)
    l = logs.get("w3hallb")
    if l is not None:
        modes = [v[0] for _, v in l.values.get("m", [])]
        after = modes[modes.index(W3_HALL):] if W3_HALL in modes else []
        res.ok("w3hallb: B in the Hall goes back to the world map (mode 3), nothing played", 3 in after and W3_FIRST not in after,
               f"modes {sorted(set(modes))}")
    l = logs.get("w3second")
    if l is not None:
        modes = [v[0] for _, v in l.values.get("m", [])]
        after = modes[modes.index(W3_HALL):] if W3_HALL in modes else []
        res.ok("w3second: right in the Hall chooses 3-2's portal", l.value("chosen") == b"\x01", str(l.value("chosen")))
        walk = [v for _, v in l.values.get("cells", [])]
        res.ok("w3second: A: every seat walks into 3-2's portal (cell $53)", any(set(v) == {0x53} for v in walk), " ".join(v.hex() for v in walk[::6]))
        res.ok("w3second: then 3-2 plays (mode $2C), not 3-1", W32_STAGE in after and W3_FIRST not in after, f"modes {sorted(set(modes))}")
    for name, open_, cnt in (("w3closed", False, 0), ("w3open", True, W3_MARKERS), ("w3again", True, W3_MARKERS)):
        l = logs.get(name)
        if l is None:
            continue
        z, o = l.value("zone"), l.value("oam")
        res.ok(f"{name}: R stops at ZONE3, the World 3 Hall ($1036 = 2 after {W3_R} R)", z is not None and z[0] == 2,
               z.hex() if z else "")
        under = z[2] if z else None
        res.ok(f"{name}: the cursor's stage ($1038) is " + ("3-1" if open_ else "none (closed)"),
               under == (W3_FIRST if open_ else 0), f"${under:02X}" if under is not None else "")
        n = markers(o) if o else -1
        res.ok(f"{name}: {cnt} stage marker(s) in the Hall", n == cnt, f"{n} marker sprites")
        modes = [v[0] for _, v in l.values.get("m", [])]
        if open_:
            res.ok(f"{name}: START opens the World 3 Hall (mode ${W3_HALL:02X})", W3_HALL in modes, f"modes {sorted(set(modes))}")
            c0 = l.value("cells0")
            res.ok(f"{name}: the Hall's seats at Unity's spots (row 10, columns 5 9 3 11)",
                   c0 is not None and list(c0) == [0xA5, 0xA9, 0xA3, 0xAB], c0.hex() if c0 else "")
            hs = l.value("hst")
            res.ok(f"{name}: the Hall waits for P1's choice", hs is not None and hs[0] == 1, hs.hex() if hs else "")
            walk = [v for _, v in l.values.get("cells", [])]
            reached = any(all(c == 0x71 for c in v) for v in walk)
            res.ok(f"{name}: A: every seat walks into 3-1's portal (cell $71)", reached,
                   " ".join(v.hex() for v in walk[::6]))
            after = modes[modes.index(W3_HALL):] if W3_HALL in modes else []
            res.ok(f"{name}: then 3-1 plays (mode $2B)", W3_FIRST in after, f"modes {sorted(set(modes))}")
            f = l.value("hface")
            res.ok(f"{name}: the Hall's seats face up while P1 chooses ($1632 = 4)", f == b"\x04" * 4, f.hex() if f else "")
            sh, sa = l.value("hshield"), l.value("hstate")
            res.ok(f"{name}: no start shield in the Hall ($170A = 0, $15A2 bit 2 clear)",
                   sh == bytes(4) and sa is not None and not any(b & 0x04 for b in sa), f"{sh.hex() if sh else ''} {sa.hex() if sa else ''}")
            hm = [k for k, m in l.modes if m == W3_HALL]
            mus = [k for k, g, i in l.reqs if (g, i) == (0, 6) and hm and k >= hm[0]]
            # (SB5's intro still asks for the start jingle: asm/game_sfx.asm gs_sound swallows it in the Hall)
            res.ok(f"{name}: the Hall's music asked for at its start (no wait: within {W3_MUSIC_LEAD} frames of its map)",
                   bool(hm and mus) and mus[0] - hm[0] <= W3_MUSIC_LEAD, f"mode at {hm[:1]}, music at {mus[:2]}")
            # a seat at the portal's cell is hidden: its object's (and its Louie's) blink count odd
            ins = dict(l.values.get("hin", []))
            objs, blinks = dict(l.values.get("hobj", [])), dict(l.values.get("hblink", []))
            bad, seen = [], 0
            hall_to = next((k for k, m in l.modes if hm and k > hm[0] and m != W3_HALL), 1 << 30)
            for k, v in ins.items():
                if k >= hall_to:        # (the next stage: its objects are someone else's)
                    continue
                o, b = objs.get(k), blinks.get(k)
                for seat in range(4):
                    if v[0] >> seat & 1 and o and b and o[seat] < 48:
                        seen += 1
                        if not b[o[seat]] & 1:
                            bad.append((k, seat))
            res.ok(f"{name}: a seat at the portal is not drawn (its object's $085F odd)", seen > 0 and not bad,
                   f"{seen} seen, drawn: {bad[:6]}")
            # the chip (world3.hall_chip): 3-1's part blinks under the cursor while not cleared, shown once cleared;
            # a first clear: the reverse celebration, then the part (its reveal blocks the choice meanwhile)
            ch = [v for _, v in l.values.get("chip", [])]
            shown = {v[0] & 1 for v in ch[len(ch) // 2:]}
            if name == "w3open":
                from .engine import OUT, ROOT
                from PIL import Image
                import numpy as np
                badges = set()
                positions = [(24,148),(56,116),(88,84),(168,84),(200,116)]
                rings, poses, torn = [], set(), []
                from sb6.features import world3 as W3
                look = np.array([(0, 0, 0)] + W3.HALL_PINK + [W3.HALL_DARK])
                pics = W3.hall_sheet()
                labels = []
                for n,(cx,bottom) in enumerate(positions):
                    with Image.open(os.path.join(OUT, f"{tag}.log_{name}_select{n}.png")) as im:
                        rgb = np.asarray(im.convert("RGB"), int)
                    labels.append(label(name, f"select{n}", n + 1))
                    badges.add(rgb[24:35,56:72].tobytes())
                    r,g,b = rgb.transpose(2,0,1)
                    cyan = (b>190) & (g>130) & (r<150)
                    rings.append(int(cyan[bottom-17:bottom,cx-16:cx+16].sum()))
                    for k,(x,y) in enumerate(positions):     # each portal = a picture of the sheet (the chosen one's pad: its ring)
                        top = y - 65                         # (its first line on the screen; the HUD covers lines 0-23)
                        lines = slice(max(0, 24 - top), 48 if k == n else 64)
                        box = rgb[top+lines.start:top+lines.stop,x-16:x+16] >> 3
                        fit = [i for i,p in enumerate(p[lines] for p in pics)
                               if np.array_equal(box[p > 0], look[p[p > 0]])]
                        poses.update(fit)
                        if not fit:
                            torn.append((n + 1, k + 1))
                res.ok("Hall: 3-1 through 3-5 have distinct labels", len(badges)==5
                       and [v[0] for _,v in l.values["sel"]] == list(range(5)))
                res.ok("Hall: the label WORLD 3-n of the chosen portal, whole", all(labels), str(labels))
                res.ok("Hall: ring at each base", min(rings)>10, str(rings))
                res.ok("Hall: every portal on the screen is a whole picture of the sheet, whichever is chosen", not torn,
                       f"(chosen, portal) {torn}")
                res.ok("Hall: the portals move", len(poses) > 1, str(sorted(poses)))
                res.ok(f"{name}: the Hall's chip: 3-1's part (not cleared) blinks under the cursor", shown == {0, 1},
                       str(sorted(shown)))
            else:
                rev = [v for v in ch if v[2] == 0x80]
                cel = [v for _, v in l.values.get("hceleb", []) if v[0] == 1]
                res.ok(f"{name}: the Hall's chip: 3-1's first clear revealed (reverse celebration), then shown",
                       bool(rev) and bool(cel) and all(v[1] == 1 for v in cel) and ch[-1][0] & 1 and ch[-1][2] == 0
                       and ch[-1][1] & 1, f"reveal {len(rev)}, celebration {len(cel)}, last {ch[-1].hex() if ch else ''}")
        else:
            res.ok(f"{name}: START plays nothing while World 3 is closed", W3_FIRST not in modes and set(modes) <= {3},
                   f"modes {sorted(set(modes))}")
    return res

# 3-7 / 3-8 (features/world3.py BOSS3): the Pretty Bomber = seat 4 drawn as character 11; its death = the clear, then the Hall
BOSS3_HIT = 500                     # (its start in the Hall: blocks, entrance, asm/w3fight.asm)
BOSS3_REAL = (500, 800, 1100)       # three flames, no heart poked: the third kills (the owner: 3 hits)


def boss3_scenarios(stage=0x31):
    """Its last heart gone (poked) and a flame on it at BOSS3_HIT; the stage, $1D50, its object, the clear flag read."""
    h, n = BOSS3_HIT, BOSS3_HIT + 1060
    st = [[1, "invincible", 1], [0, "read", "ch", 0x16C2, 5], [0, "read", "hp", 0x1662 + 4, 1], [0, "read", "fire", 0x17CA + 4, 1],
          [0, "read", "at", 0x16AA + 4, 1], [h, "poke", 0x1662 + 4, 0], [h, "burn", 6, 4]]
    st += [[k, "read", "st", 0x1031, 1] for k in range(h, n)] + [[k, "read", "n", 0x1D50, 1] for k in range(h, n)]
    st += [[k, "read", "obj", 0x17FA + 4, 1] for k in range(h, n)] + [[n - 2, "read", "clr", 0x2900 + (stage + 3) // 8, 1]]
    st += [[0, "read", "bombs", 0x4EBD + 4, 1], [0, "read", "ability", 0x4ED5 + 4, 1]]
    st += [[k, "read", "df", 0x1F0A0, 8] for k in range(h, n, 2)] + [[h + 200, "read", "cells", 0x1152, 256], [h + 200, "read", "burnt", 0x1F0A4, 1]]
    st += [[k, "read", "pages", 0x1D00, 16] for k in (h - 4, h + 200)]
    real = [[1, "invincible", 1]] + [[f, "burn", 6, 4] for f in BOSS3_REAL] + \
        [[k, "read", "hp", 0x1662 + 4, 1] for k in range(480, 1400, 10)] + [[k, "read", "dead", 0x15A2 + 4, 1] for k in range(480, 1400, 10)]
    return [Scenario("boss3", n, steps=st), Scenario("boss3real", 1400, steps=real)]


def boss3_eval(stage=0x31):
    def ev(logs, boot, tag):
        from sb6.features import world3 as W3, world1 as W1
        res = Result()
        nm = STAGES[stage]
        l = logs.get("boss3")
        if not res.ok(f"{nm} boss: scenario ran", l is not None, ""):
            return res
        v = l.values
        b = W3.BOSS3[stage]
        ch = v["ch"][0][1]
        res.ok(f"{nm} boss: the rival is seat 4, character {W3.BOSS_RIVAL}'s tables (drawn as 11), P1-P4 in seats 0-3",
               ch[4] == W3.BOSS_RIVAL and W3.BOSS_RIVAL not in ch[:4], ch.hex())
        hits, fire = b["stats"][:2]
        res.ok(f"{nm} boss: its hearts and fire (world3.BOSS3 stats)", v["hp"][0][1][0] == hits - 1 and v["fire"][0][1][0] == fire,
               f"{v['hp'][0][1].hex()} {v['fire'][0][1].hex()}")
        res.ok("3-7: Pretty Bomber has five search bombs and no kick",
               l.value("bombs") == bytes([5]) and l.value("ability") == bytes([0x40]),
               f"{l.value('bombs')} {l.value('ability')}")
        at = v["at"][0][1][0]
        res.ok(f"{nm} boss: it starts in the middle ({b['at']})", at == 16 * b["at"][1] + b["at"][0], f"{at:02X}")
        gone = next((k for k, x in v["obj"] if x[0] == 0xFF), None)
        clear = next((k for k, x in v["n"] if x[0] == 0), None)
        hall = next((k for k, x in v["st"] if x[0] == W3.HALL), None)
        res.ok(f"{nm} boss: dead, its object gone, then the clear ($1D50 = 0)", gone is not None and clear is not None and clear >= gone,
               f"gone {gone}, clear {clear}")
        steps = [x[0] for i, (k, x) in enumerate(v["df"]) if not i or x[0] != v["df"][i - 1][1][0]]
        res.ok("3-7: down on the floor, back into her magic, her item, then SB5's boss victory", [x for x in steps if x != 2][:5] == [0, 1, 3, 4, 9], steps)
        at = v["burnt"][0][1][0]
        res.ok("3-7: her search bomb lies where she fell", v["cells"][0][1][at] & 0x80, f"cell {at:02X}: {v['cells'][0][1][at]:02X}")
        res.ok("3-7: her magic's OBJ page is given back", v["pages"][0][1].count(0xFF) <= v["pages"][1][1].count(0xFF),
               f"{v['pages'][0][1].hex()} {v['pages'][1][1].hex()}")
        res.ok(f"{nm} boss: {W3.BOSS_END} frames after the clear, the World 3 Hall", hall is not None and clear is not None
               and W3.BOSS_END <= hall - clear <= W3.BOSS_END + 120, f"hall {hall}")
        res.ok(f"{nm} boss: its clear flag set (the Hall opens the next portal)", v["clr"][0][1][0] >> ((stage + 3) & 7) & 1,
               v["clr"][0][1].hex())
        r = logs.get("boss3real")
        if res.ok(f"{nm} boss: three real hits ran", r is not None, ""):
            dead = next((k for k, x in r.values["dead"] if x[0] & 0x80), None)
            hp = [next(x[0] for k, x in r.values["hp"] if k >= f + 200) for f in BOSS3_REAL[:2]]
            res.ok(f"{nm} boss: alive after two hits, dead at the third", dead is not None and dead >= BOSS3_REAL[2] and hp == [1, 0],
                   f"dead at {dead}, hearts left {hp}")
        return res
    return ev


# ---- the two fights' start in the World 3 Hall (asm/w3fight.asm): from the Hall, its portal, to the fight ----------------
HALLF_N = 1120


def hallfight_scenarios(stage):
    """From 3-1's fixture to the Hall with this portal open and chosen (A at 420): brightness, the seats' places, cells, song."""
    st, fl = [], {}
    for s in [0x6A] + [x for x in range(0x2B, 0x32) if x < stage]:
        ad = 0x2900 + (s + 3) // 8
        fl[ad] = fl.get(ad, 0) | 1 << ((s + 3) % 8)
    st += [[2, "poke", a, v] for a, v in fl.items()]
    st += [[3, "poke", 0x1FDE8, stage], [3, "poke", 0x1FDEF, 0], [3, "poke", 0x1031, 0x33], [3, "poke", 0x1D1E, 4], [420, "pad", 0, "a", 3]]
    st += [[k, "lit", "lit"] for k in range(400, HALLF_N)] + [[k, "read", "md", 0x1031, 1] for k in range(400, HALLF_N)]
    st += [[k, "read", "fp", 0x1F020, 4] for k in range(400, HALLF_N)] + [[k, "read", "map", 0x1052, 0xD0] for k in range(400, HALLF_N, 10)]
    st += [[k, "read", "cells", 0x16AA, 4] for k in range(400, HALLF_N, 10)]
    return [Scenario("hallfight", HALLF_N, steps=st, invincible=True)]


def hallfight_eval(stage):
    def ev(logs, boot, tag):
        from sb6.features import w3fight as F
        res, nm = Result(), STAGES[stage]
        l = logs.get("hallfight")
        if not res.ok(f"{nm} from the Hall: ran", l is not None, ""):
            return res
        v = l.values
        res.ok(f"{nm} from the Hall: its stage loaded", v["md"][-1][1][0] == stage, v["md"][-1][1].hex())
        dark = [k for k, x in v["lit"] if x[0] != 15]
        res.ok(f"{nm} from the Hall: never a dark frame", not dark, f"{len(dark)} dark frames {dark[:4]}")
        on = [k for k, x in v["fp"] if x[0] == 2]
        res.ok(f"{nm} from the Hall: its start runs and ends", bool(on) and v["fp"][-1][1][0] == 0, f"{on[:1]} {on[-1:]}")
        want = F.cells37() if stage == 0x31 else F.cells38()
        m0 = next(x for k, x in v["map"] if on and k >= on[0] + 10)
        m1 = v["map"][-1][1]
        bad = [(c, r) for (c, r), kind in want if m0[16 * r + c] or not m1[16 * r + c] & (0x30 if kind else 0x80)]
        res.ok(f"{nm} from the Hall: every block falls in (none at first)", not bad, str(bad[:4]))
        end = v["cells"][-1][1].hex()
        first = next(x for k, x in v["cells"] if on and k >= on[0] + 10).hex()
        res.ok(f"{nm} from the Hall: the seats start on the Hall's row 10, end on row 9", first == "a5a9a3ab" and end == "9599939b",
               f"{first} -> {end}")
        return res
    return ev


# ---- 3-5's snowball (asm/w3gim.asm sb_*): its two soft blocks blown up by P2, then P3 in its way --------------------------
def ball_scenarios():
    n = 820
    st = [[1, "invincible", 1], [150, "blast", 1, 0x3B], [400, "blast", 1, 0x3A], [560, "place", 1, 7, 1], [562, "invincible", 0], [590, "place", 2, 10, 7]]
    st += [[k, "read", "ball", 0x1E1CC, 4] for k in range(0, n, 2)] + [[k, "read", "cells", 0x1052, 208] for k in range(0, n, 2)]
    st += [[k, "read", "seat", 0x15A2, 4] for k in range(560, n, 2)] + [[k, "read", "pages", 0x1D00, 16] for k in range(0, n, 2)]
    return [Scenario("w35ball", n, steps=st)]


def ball_eval():
    def ev(logs, boot, tag):
        res = Result()
        l = logs.get("w35ball")
        if not res.ok("3-5 snowball: scenario ran", l is not None, ""):
            return res
        v = l.values
        ball, cells = v["ball"], dict(v["cells"])
        put = next((k for k, x in ball if x[0] == 1), None)
        res.ok("3-5 snowball: at rest on its two soft blocks from the start", put is not None and put < 100 and
               cells[put + 2][0x3A] == cells[put + 2][0x3B] == 0x30, f"frame {put}")
        go = next((k for k, x in ball if x[0] == 2), None)
        gone = next((k for k, x in ball if x[0] == 3), None)
        res.ok("3-5 snowball: rolls once both are gone, 4 cells a second, out of the room", go is not None and gone is not None
               and not cells[go][0x3A] & 0x30 and not cells[go][0x3B] & 0x30 and 165 <= gone - go <= 240, f"{go} {gone}")
        if go is None or gone is None:
            return res
        res.ok("3-5 snowball: it breaks the core in its way", cells[go][0x9B] == 0x30 and cells[gone][0x9B] & 0x30 != 0x30,
               f"{cells[go][0x9B]:02X} {cells[gone][0x9B]:02X}")
        hit = next((k for k, x in v["seat"] if x[2] & 0x80), None)
        res.ok("3-5 snowball: who stands in its way is hit", hit is not None and go < hit <= gone, f"frame {hit}")
        res.ok("3-5 snowball: no cell left burning", not any(cells[gone][16 * r + c] & 4 for r in range(4, 13) for c in (10, 11)), "")
        return res
    return ev


# ---- the achievements' black screen after a stage (asm/achievements.asm note_gate) ---------------------------------
NOTE_TO = 7                          # (any mode that is not a stage)


def note_scenarios():
    """1-1 left for NOTE_TO with two new achievements (Mecha Bomber, battle stage 17), then with none."""
    go = [[120, "poke", 0x1031, NOTE_TO], [120, "poke", 0x1D1E, 4]]
    watch = [[k, "read", "m", 0x1031, 1] for k in range(100, 1100, 4)] + [[k, "read", "note", 0x1FE70, 1] for k in range(100, 1100, 4)]
    watch += [[k, "read", "pend", 0x1FD88, 2] for k in range(100, 1100, 4)] + [[k, "read", "pend2", 0x1FE6E, 2] for k in range(100, 1100, 4)]
    watch += [[k, "read", "lit", 0x300, 1] for k in range(100, 1100, 4)]
    shots = [[k, "shot", f"n{k}"] for k in (360, 420, 640)]
    return [Scenario("note2", 1100, steps=[[110, "poke", 0x1FD88, 0x02], [110, "poke", 0x1FE6E, 0x04]] + go + watch + shots, invincible=True),
            Scenario("note0", 600, steps=go + [w for w in watch if w[0] < 600], invincible=True)]


def note_eval(logs, boot, tag):
    res = Result()
    a, b = logs.get("note2"), logs.get("note0")
    if not res.ok("achievements' black screen: scenarios ran", a is not None and b is not None, ""):
        return res
    def run(l):
        out = []
        for _, x in l.values["m"]:
            if not out or out[-1] != x[0]:
                out.append(x[0])
        return out
    res.ok("achievements' black screen: shown between the stage and where it goes", 0x0B in run(a) and run(a)[-1] == NOTE_TO,
           " ".join(f"{m:02X}" for m in run(a)))
    res.ok("achievements' black screen: none without a new achievement", 0x0B not in run(b) and NOTE_TO in run(b), " ".join(f"{m:02X}" for m in run(b)))
    left = [x for (_, x), (_, y) in zip(a.values["pend"], a.values["pend2"]) if any(x) or any(y)]
    end = a.values["pend"][-1][1] + a.values["pend2"][-1][1]
    res.ok("achievements' black screen: every one shown before it goes on", left and not any(end), end.hex(" "))
    snd = [k for k, g, i in a.reqs if g == 2 and i == 0x61]
    res.ok("achievements' black screen: Unity's LifeUp sound once each", len(snd) == 2 and snd[1] - snd[0] >= 200, f"{snd}")
    return res


# ---- 3-8: the Freezer Venus (asm/sb1_enemies.asm !CKIND = 2), then the credits (mode 7, asm/credits.asm) ----------------
VENUS_STAGE = 0x6C
VENUS_N = 6150
PCT_STAGES = [0x0D, 0x11, 0x18, 0x10, 0x17, 0x67, 0x68, 0x1C, 0x23, 0x24, 0x27, 0x25, 0x26, 0x6A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x6C]
VENUS_SKIP = 5470                       # a frame of the credits' final message


def venus_fx(name):
    """Every frame from the stage's load on: the entrance is checked too. The drawing under load: four seats on Louies."""
    if name == "b38bombs":
        return Fixture("v38_m", stage=VENUS_STAGE, ready=1, mounts=(0, 1, 0, 1))
    if name == "b38one":
        return Fixture("v38_1", stage=VENUS_STAGE, ready=1, players=1)
    return Fixture("v38", stage=VENUS_STAGE, ready=1)


def b38_scenarios():
    """asm/venus.asm. b38: flames at her feet: 11 hits, her death, the credits. b38casts / b38one (4 seats / 1): a whole round of
    attacks, every frame: position, projectiles against OAM. b38bombs: the same with four Louies and 12 bombs in one row (the lines
    with most sprites). b38hard: L + R held in the entrance: the queen."""
    st = [[1, "invincible", 1]] + [[k, "burn_clown", 8, 8] for k in range(1010, 2700, 62)]
    st += [[k, "read", "cb", 0x1E000, 0x100] for k in range(0, VENUS_N, 5)]
    st += [[k, "read", "md", 0x1031, 1] for k in range(0, VENUS_N, 10)]
    done = [x + 3 for x in PCT_STAGES if x != VENUS_STAGE]      # every other stage of the game cleared: the file's % (asm/modes.asm)
    st += [[3, "poke", 0x2900 + b, sum(1 << k % 8 for k in done if k // 8 == b)] for b in range(1, 16)]
    st += [[VENUS_N - 1, "readio", "file", 0x306032, 0x13], [VENUS_N - 1, "read", "diff", 0x1FCA2, 1]]
    st += [[k, "shot", f"end{k}"] for k in (2000, VENUS_SKIP)]
    skip = [step for step in st if step[1] in ("invincible", "burn_clown")]
    skip += [[VENUS_SKIP, "pad", 3, "a", 3]]
    skip += [[k, "read", "md", 0x1031, 1] for k in range(VENUS_SKIP - 50, VENUS_SKIP + 150, 5)]
    skip += [[VENUS_SKIP - 1, "read", "held", 0x1E00C, 2]]

    def watch(a, b):
        out = [[1, "invincible", 1], [a, "read", "map", 0x1052, 0x100]]
        for k in range(a, b):
            out += [[k, "read", "cb", 0x1E000, 0x202], [k, "read", "oam", 0x08BF, 0x220], [k, "read", "sc", 0x0319, 8],
                    [k, "read", "bomb", 0x0E40, 0x64]]
        return out
    bombs = watch(1000, 2490) + [[700 + s, "poke", 0x4EBD + s, 8] for s in range(4)]
    for k in range(880, 2400, 170):
        for s in range(4):
            bombs += [[k + 45 + s, "place", s, 3 + s * 2, 9]]
            for i in range(3):
                bombs += [[k + 12 * i + s, "place", s, 1 + (3 * s + i) % 13, 9], [k + 12 * i + s + 2, "pad", s, "a", 3]]
    hard = watch(1400, 2700) + [[1, "pad", 0, "l+r", 1000]] + [[k, "burn_clown", 8, 8] for k in range(1010, 1900, 62)]
    return [Scenario("b38", VENUS_N, steps=st), Scenario("b38skip", VENUS_SKIP + 150, steps=skip),
            Scenario("b38casts", 2400, steps=watch(440, 2400) + [[k, "readcg", "her", 176, 16] for k in range(540, 790, 10)]), Scenario("b38one", 2400, steps=watch(960, 2400)),
            Scenario("b38bombs", 2500, steps=bombs), Scenario("b38hard", 2700, steps=hard)]


def venus_hurting(x):
    """What hurts in the engine's block ($7F:E000, 0x202 bytes): [(kind, x, y)] (centers, field pixels)."""
    v, out = x[0x100:], []
    if x[0] != 3:
        return out
    if v[0x44] in (1, 2):
        out.append(("tornado", v[0x4B], v[0x4C]))
    out += [("ice", v[0x61 + 2 * i], v[0x6D + 2 * i]) for i in range(6) if v[0x90 + i]]
    out += [("doll", v[0xA0 + i], v[0xA5 + 2 * i]) for i in range(4) if v[0xAC + i] in (2, 3, 4)]
    if v[0x5F]:
        cx, cy = (int.from_bytes(v[a:a + 2], "little", signed=True) >> 4 for a in (0xCC, 0xCE))
        if 0 <= cy < 256:
            out.append(("crown", cx, cy))
    return out


VENUS_PARTS = {"tornado": ((-8, -8), (-8, -24)), "ice": ((-8, -8),), "doll": ((-8, -8), (-8, -24)),       # 16 x 16 sprites: Unity's sizes
               "crown": ((-16, -16), (0, -16), (-16, 0), (0, 0))}


def venus_drawn(oam, sc, hurting):
    """-> problems: each part's 16 x 16 sprite is in OAM and not one of its lines is dropped (32 sprites /
    34 tiles a line, the PPU fetching from the last to the first)."""
    sp = []
    for i in range(128):
        x, y, t, a = oam[4 * i:4 * i + 4]
        h = oam[512 + i // 4] >> 2 * (i % 4) & 3
        sp.append((x - 256 * (h & 1), y, 16 if h & 2 else 8))
    sx, sy = (int.from_bytes(sc[a:a + 2], "little") for a in (0, 6))
    bad, mine = [], set()
    for kind, px, py in hurting:
        for dx, dy in VENUS_PARTS[kind]:
            X, Y = (px + dx - sx + 32768) % 65536 - 32768, (py + dy - sy - 1 + 32768) % 65536 - 32768
            if not (-16 < X < 256 and -16 < Y < 224):
                continue
            n = next((i for i in range(127, -1, -1) if sp[i] == (X, Y % 256, 16)), None)
            if n is None:
                bad.append(f"{kind} at {px},{py}: no sprite")
            else:
                mine.add(n)
    for ln in range(24, 224) if mine else ():
        row = [i for i in range(128) if (ln - 1 - sp[i][1]) % 256 < sp[i][2] and -sp[i][2] < sp[i][0] < 256]
        lost, n = set(row[32:]), 0
        for i in reversed(row[:32]):
            n += sum(-8 < sp[i][0] + 8 * c < 256 for c in range(sp[i][2] // 8))
            if n > 34:
                lost.add(i)
        if lost & mine:
            bad.append(f"line {ln}: a projectile dropped")
    return bad


def _venus_checks(res, l, nm, start=False):
    v = {c: dict(l.values[c]) for c in ("cb", "oam", "sc", "bomb")}
    field = l.value("map")
    ks = sorted(v["cb"])
    bad, count = [], {}
    for k in ks:
        h = venus_hurting(v["cb"][k])
        for kind, _, _ in h:
            count[kind] = count.get(kind, 0) + 1
        if h:
            p = venus_drawn(v["oam"][k], v["sc"][k], h)
            if p and k + 1 in v["oam"]:
                # Read in the middle of a slow pass (12 bombs: up to 3 frames): moved, its OAM not built yet. Every pass is judged
                # once, by the OAM it ends with: its counter !vFRM stands until the next pass.
                if v["cb"][k + 1][0x11C] == v["cb"][k][0x11C]:
                    continue
                p = venus_drawn(v["oam"][k + 1], v["sc"][k + 1], h) and p
            bad += [f"{k} {t}" for t in p]
    res.ok(f"3-8 {nm}: what hurts is drawn, whole, at Unity's size, on every frame", count and not bad, f"{count} {len(bad)} {bad[:3]}")
    pos = [(k, v["cb"][k][0x0B], int.from_bytes(v["cb"][k][0x0D:0x0E], "little")) for k in ks if 1 <= v["cb"][k][0] <= 5]
    jump = [(a, b) for a, b in zip(pos, pos[1:]) if b[0] - a[0] == 1 and
            max(abs(a[1] - b[1]), abs((a[2] - b[2] + 128) % 256 - 128)) > 6]
    res.ok(f"3-8 {nm}: she never jumps (6 px a frame at most)", len(pos) > 300 and not jump, str(jump[:3]))
    if start:
        down = [y - 256 if y >= 0xC8 else y for k, _, y in pos if v["cb"][k][0] == 1]
        res.ok("3-8: she comes in from above the screen, only down", down and down[0] <= 0 and down == sorted(down), f"{down[:1]} .. {down[-1:]}")
    wall, on_bomb = [], []
    for k in ks:
        w = v["cb"][k][0x100:]
        if v["cb"][k][0] != 3 or w[0x44] not in (1, 2):
            continue
        if field[w[0x45]] & 0xA0 or (w[0x44] == 1 and field[w[0x4D]] & 0xA0):
            wall.append((k, w[0x45]))
        b = v["bomb"][k]
        if w[0x44] == 1 and w[0x47] == 9 and any(b[i] and not b[0x50 + i] & 0xE8 and b[0x3C + i] == w[0x4D] for i in range(20)):
            on_bomb.append((k, w[0x4D]))
    res.ok(f"3-8 {nm}: the tornado never enters a wall, a pillar or a bomb", not wall and not on_bomb, f"{wall[:3]} {on_bomb[:3]}")
    return v, ks


def b38_eval():
    def ev(logs, boot, tag):
        from sb6.features import credits as CR
        res = Result()
        if "b38casts" in logs:          # (the falling blocks' palette put back over hers: she came up red)
            her = {v for k, v in logs["b38casts"].values["her"]}
            res.ok("3-8: the Pretty Bomber keeps her own colors from the floor to the beam", len(her) == 1, str([(k, v[:6].hex()) for i, (k, v) in enumerate(logs["b38casts"].values["her"]) if not i or v != logs["b38casts"].values["her"][i - 1][1]]))
        if "b38hard" in logs:
            l = logs["b38hard"]
            v, ks = _venus_checks(res, l, "queen")
            cb = [(k, v["cb"][k]) for k in ks]
            queen = [(k, x) for k, x in cb if x[0xE7] and x[0] == 3]
            res.ok("3-8 Hard: the queen only below half of 14 hits", queen and max(x[8] for _, x in queen) < 7, f"{[(k, x[8]) for k, x in queen[:1]]}")
            res.ok("3-8 Hard: she changes for 2 s (phase 4) first", sum(x[0] == 4 for _, x in cb) >= 120, "")
            shown = next((k for k, x in queen if x[0x100] == 7), None)
            out = next((k for k, x in queen if x[0x15F]), None)
            res.ok("3-8 Hard: the crown's path is shown 40 frames or more before it flies", shown and out and out - shown >= 40, f"{shown} {out}")
            res.ok("3-8 Hard: a touch of the ice wave freezes, then lets go", any(any(x[0x1C0:0x1C4]) for _, x in queen)
                   and any(not any(x[0x1C0:0x1C4]) for _, x in queen[200:]), "")
            return res
        for nm in ("b38casts", "b38one", "b38bombs"):
            if nm not in logs:
                continue
            l = logs[nm]
            v, ks = _venus_checks(res, l, nm[3:], nm == "b38casts")
            if nm == "b38bombs":
                low = [f for f in l.fps if f[0] > 1000 and f[1] < 45]
                res.ok("3-8 bombs: 45 fps or more with 12 bombs, four Louies and her", not low, str(low))
                return res
            first = {}
            for k in ks:
                x = v["cb"][k]
                if x[0] == 3:
                    first.setdefault(("st", x[0x100]), k)
                    for kind, _, _ in venus_hurting(x):
                        first.setdefault(kind, k)
            t, i, d = (first.get(c) for c in ("tornado", "ice", "doll"))
            res.ok(f"3-8 {nm[3:]}: tornado, ice, invocations in turn", None not in (t, i, d) and t < i < d, f"{t} {i} {d}")
            res.ok(f"3-8 {nm[3:]}: each cast shows before it hurts (Unity: 2.5 s, 1.1 s, 0.3 s)", None not in (t, i, d) and
                   t - first[("st", 2)] >= 145 and i - first[("st", 4)] >= 62 and d - first[("st", 5)] >= 30, str(first))
            return res
        if "b38skip" in logs:
            skip = logs["b38skip"]
            wait = int.from_bytes(skip.value("held"), "little")
            modes = skip.values["md"]
            back = next((k for k, x in modes if x[0] == 2), None)
            res.ok("3-8: P4 can end the final message with A",
                   modes[0][1][0] == CR.MODE and 30 <= wait < CR.HOLD - 150 and back is not None and VENUS_SKIP <= back < VENUS_SKIP + 120,
                   f"timer {wait}, title frame {back}")
            return res
        l = logs.get("b38")
        if not res.ok("3-8: scenario ran", l is not None, ""):
            return res
        cb = l.values["cb"]
        hits = [x[8] for k, x in cb if x[0] in (3, 4, 5)]
        res.ok("3-8: flames at her feet hurt her, 11 hits", hits and max(hits) == 11 and min(hits) == 0, f"{hits[:1]} .. {hits[-1:]}")
        res.ok("3-8: her death lasts 6 s", 340 <= 5 * sum(x[0] == 5 for k, x in cb) <= 380, str(5 * sum(x[0] == 5 for k, x in cb)))
        md = l.values["md"]
        cred = next((k for k, x in md if x[0] == CR.MODE), None)
        res.ok("3-8: its end leads to the credits (mode 7)", cred is not None, f"frame {cred}")
        sig = [x for k, x in cb if k > (cred or VENUS_N)]
        rolled = [x[2] | x[3] << 8 for x in sig if (x[0] | x[1] << 8) == 0x5AA5]
        pct, want = l.value("file")[0x10], {2: 103, 3: 105}.get(l.value("diff")[0], 100)
        res.ok("3-8 cleared, the last of the 22 stages: the file says 100 % (HARD 103, HARDCORE 105)", pct == want, f"{pct}, not {want}")
        res.ok("3-8: the credits roll (BG3 scroll goes up)", len(rolled) > 2 and rolled[-1] != rolled[0],
               f"{rolled[:1]} .. {rolled[-1:]}")
        held = [(k, int.from_bytes(x[12:14], "little")) for k, x in cb
                if cred is not None and k > cred and x[:2] == b"\xA5\x5A" and any(x[12:14])]
        title = next((k for k, x in md if cred is not None and k > cred and x[0] == 2), None)
        res.ok("3-8: final message held for the full timer without input",
               held and max(v for _, v in held) == CR.HOLD and
               abs(next(k for k, v in held if v == CR.HOLD) - held[0][0] + held[0][1] - CR.HOLD) <= 6,
               f"{held[:1]} .. {held[-1:]}")
        res.ok("3-8: fade back to title after the hold", held and title is not None and
               CR.HOLD <= title - held[0][0] + held[0][1] <= CR.HOLD + 120, f"title frame {title}")
        return res
    return ev


# ---------------------------------------------------------------- $7F:1000-$DFFF (features/unpack.py)
# A screen's packed data lies there while it runs: nothing of the stage (bombs, explosions, items, the pause menu, bosses)
# may write it.
def wram_scenarios(stage):
    st = [[1, "invincible", 1], [190, "wsnap"]]            # (the load is over: its last block, the HUD's, is open)
    st += [[k + 7 * s, "pad", s, "a", 3] for k in range(10, 620, 60) for s in range(4)]
    st += [[k + 5 * s, "pad", s, d, 20] for k, d in zip(range(20, 600, 60), ("left", "up", "right", "down") * 3) for s in range(4)]
    st += [[640, "pad", 0, "start", 4], [700, "pad", 0, "start", 4], [790, "wcmp", "pages"]]
    return [Scenario("wram", 800, steps=st)]


def wram_eval(stage):
    def ev(logs, boot, tag):
        res = Result()
        v = logs["wram"].value("pages")
        res.ok(f"stage {stage:02X}: nothing writes $7F:1000-$DFFF (unpacked data) in 790 frames of play and a pause", v and v[0] == 0,
               " ".join(f"{b:02X}" for b in v[1:40]) if v else "no value")
        return res
    return ev


# Difficulties and Boss Rush with 4 players (asm/modes.asm; the menus' side: tools/modes_check.py). $7F:FCA0 block.
BRUSH = 0x1FCA3                         # 2 = a Boss Rush runs
SEAT_OBJ, SEAT_ST, SEAT_SHIELD = 0x17FA, 0x15A2, 0x170A
RULES = {"easy": (0, 9, 0), "normal": (1, 9, 0), "hard": (2, 3, 0), "hardcore": (3, 0, 0), "rush": (1, 0, 2)}

def _kill(k, seats):
    """The seats hit by a flame at frame k, their shield off."""
    st = []
    for s in seats:
        st += [[f, "poke", SEAT_SHIELD + s, 0] for f in range(k - 2, k + 3)] + [[f, "poke", SEAT_ST + s, 0x40] for f in range(k, k + 3)]
    return st


def rules_scenarios(level):
    diff, lives, br = RULES[level]
    setup = [[1, "poke", DIFF, diff], [1, "poke", BRUSH, br], [1, "poke", BRUSH + 1, 0], [1, "poke", 0x1D23, lives]]

    def look(k, n):
        return [[k, "read", f"{n}_o", SEAT_OBJ, 4], [k, "read", f"{n}_s", SEAT_ST, 4], [k, "read", f"{n}_l", 0x1D23, 1],
                [k, "read", f"{n}_m", 0x1031, 1]]
    one = setup + _kill(200, (1,)) + [[k, "read", f"d{k}", SEAT_OBJ + 1, 1] for k in range(256, 300)] + look(620, "wait") + [[630, "pad", 1, "start", 4]] + look(720, "start")
    out = [Scenario("one", 730, steps=one, invincible=False)]
    if level == "easy":                 # (enemy 5's hits set to 7: a stage started again would set them to 0)
        out.append(Scenario("all", 620, steps=setup + [[190, "poke", 0x1667, 7]] + _kill(200, (0, 1, 2, 3)) + look(610, "end")
                            + [[610, "read", "mark", 0x1667, 1]], invincible=False))
    else:
        out.append(Scenario("all", 1100, steps=setup + _kill(200, (0, 1, 2, 3)) + look(1090, "end")
                            + [[1090, "read", "end_br", BRUSH, 1]],
                            invincible=False))
    return out


def rules_eval(level):
    def ev(logs, boot, tag):
        res = Result()
        diff, lives, br = RULES[level]
        l = logs.get("one")
        if not res.ok(f"{level}, 4 players: P2 dies: ran", l, ""):
            return res

        def alive(l, n):
            o, st = l.value(f"{n}_o"), l.value(f"{n}_s")
            return [not (a | b) & 0x80 for a, b in zip(o, st)]
        others = [True, False, True, True]
        got = {n: (alive(l, n), l.value(f"{n}_l")[0], l.value(f"{n}_m")[0]) for n in ("wait", "start")}
        gone = [k for k in range(256, 300) if l.value(f"d{k}")[0] & 0x80]
        res.ok(f"{level}: P2 hit at frame 200: dead", gone, f"out from {gone[:1]} to {gone[-1:]}")
        back = level == "easy"
        res.ok(f"{level}: P2 {'comes back at once' if back else 'stays out'} without Start, no life used",
               got["wait"] == ([True] * 4 if back else others, lives, 0x0D), str(got["wait"]))
        back = level in ("easy", "hard")
        res.ok(f"{level}: P2's Start: {'in the game' if back else 'still out'}"
               + (", one life of the party's less" if level == "hard" else ""),
               got["start"] == ([True] * 4 if back else others, lives - (level == "hard"), 0x0D), str(got["start"]))
        if level == "easy" and res.ok("easy: everybody dies at once: ran", logs.get("all"), ""):
            l = logs["all"]
            res.ok("easy: ... all four back at once, the same stage goes on", alive(l, "end") == [True] * 4 and l.value("mark")[0] == 7
                   and l.value("end_m")[0] == 0x0D, f"{alive(l, 'end')}, enemy 5's hits {l.value('mark')[0]} (7: not started again)")
        if level != "easy" and res.ok(f"{level}: everybody dies: ran", logs.get("all"), ""):
            l = logs["all"]
            mode, left = l.value("end_m")[0], l.value("end_l")[0]
            if level == "hardcore":
                res.ok("hardcore: everybody dead: GAME OVER", mode == 8, f"mode {mode:02X}")
            elif level == "rush":
                res.ok("rush: everybody dead: its menu again (mode 3, BR 1)", mode == 3 and l.value("end_br")[0] == 1, f"mode {mode:02X}")
            else:
                res.ok(f"{level}: everybody dead: the stage again, 4 players in it, lives {lives - (level == 'hard')}",
                       mode == 0x0D and alive(l, "end") == [True] * 4 and left == lives - (level == "hard"),
                       f"mode {mode:02X}, {alive(l, 'end')}, lives {left}")
        return res
    return ev
