"""World 3: the World 3 Hall (ZONE3 of the world map) and its stages, as SB6 Unity's World 3.

The Hall (SB6 Unity's Stage_World3Hall; its picture by tools/unity_hall3.py, drawn as ZONE3 by features/world_map.py):
its seven portals lead to 3-1 .. 3-7 and its chip to 3-8 (STAGES). Unity's rules (World3HallPortalSelectionController,
World3HallPortal.UnlockedBeforeClear, asm/world3.asm w3_locked): once World 3 is open (2-7 cleared), 3-1 .. 3-5 in any
order; 3-6 once all five are cleared; 3-7 once 3-6 is; 3-8 once 3-7 is. A stage not made yet (MADE) stays closed: no
portal drawn, no marker, nothing to play. Every World 3 stage ends back in the Hall (its exit: FF 1A F6 0D, 0F 03).
2-7's end opens World 3 and leads to the Hall (w3_enter). The map's R stops at ZONE3 (Worlds 4 and 5 are not in
this demo) and ZONE3 shows no R arrow.
"""
import os
import struct

from .. import asar
from ..rombuild import BuildError
from ..romlib import off

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "world3.asm")
ASSETS = os.path.join(ROOT, "assets", "world_map")
# 3-1 .. 3-8: SB5's own zone 3 ids ($2B = SB5's 3-1, a swamp too); 3-7 and 3-8 are fought in the Hall in Unity
STAGES = [0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x6C]    # (3-8: SB5's zone 4 boss arena $6C, VENUS)
FIRST = STAGES[0]
MADE = {0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30}    # stages made so far: the others stay closed in the Hall
OPEN_BIT = 0x6A + 3                # 2-7's clear flag ($7E:2900 bit stage + 3): World 3 open
SOFT32 = 24                        # 3-2's random soft blocks (Unity's room has 24 destructibles, fixed)
STATIONS32 = [(12, 7), (10, 11)]   # its mine cart's stations (Unity's BattleMode9MinecartController stage32StationA / B)
CORETOPS32 = [(13, 2), (1, 5)]     # its cores are 24 high: no soft block on the cell above (it hid their glass)
LAND32 = [(13, 7), (11, 11)]       # where its rider gets off (a soft block there: the rider bounces on, over the walls)
EXIT = bytes.fromhex("FF 1A F6 0D 0F 33 00")     # a World 3 stage's exit script: back to the Hall (the stage HALL)
CHAIN = [(0x2B, 1, 3), (0x2C, 2, 3), (0x2D, 3, 3), (0x2E, 4, 3), (0x2F, 5, 3), (0x30, 6, 3)]   # (stage, number, next = 3: the map, i.e. the Hall:
                                                 # EXIT) wired by world1.chain
STAGE_OPS = {0x2B: [(6, "water animated"), (14, "its cores and Bubble Chip (asm/w3stage.asm)")],
             0x2C: [(6, "volcanoes and cores animated"), (14, "its cores, Bubble Chip, rails, heat (asm/w3stage.asm)")],
             0x2D: [(6, "currents and cores animated"), (14, "its cores, Bubble Chip, currents, geysers (asm/w3stage.asm)")],
             0x2E: [(6, "quicksand, water and cores animated"), (14, "its cores, Bubble Chip, quicksand (asm/w3stage.asm)")],
             0x2F: [(6, "cores animated"), (14, "its cores, Bubble Chip, igloos (asm/w3stage.asm)")],
             0x30: [(6, "cores animated"), (14, "its cores, Bubble Chip, electricity (asm/w3stage.asm)")]}
# world1.STAGE_OPS: type 04 roots FF 1A F6 n (14: w3s_start)
# SB5's swamp decorations in 3-1's scripts (its tile animation FF DB, waterfall objects FF D3, color math FF 26, its
# color cycles 2C 1 / 2C 2): out
# and its second field (SB5's stream on BG1: 0C 24 = map $24 in the type 02 script; type 01's 09 01 = the field whose
# cells are played is that one, $1B7C; 2E 30 with it), so the field is BG2's alone as on 2-5 / 2-6
DROP_OPS = {0x2B: {0x06: [bytes.fromhex("FF DB"), bytes.fromhex("FF D3")], 0x03: [bytes.fromhex("FF 26"), bytes.fromhex("2C")],
                   0x02: [(bytes.fromhex("0C 24"), bytes.fromhex("27 FA"))],     # (27 FA: its roof's tiles, sb1_stages ROOF_ARCS)
                   0x01: [bytes.fromhex("09"), bytes.fromhex("2E")],
                   0x04: [bytes.fromhex("FF 7D")]},     # (FF 7D 6 6: SB5's wooden cage at cell (6, 6), the pedestal's)
            # 3-2: SB5's second field, flame layer and color cycles out (as 3-1's), its OBJ archive $30 (the cart's: its own now,
            # cart_obj), its flame leaps (FF F7: w3s_leap's now); its rails (FF 7E 0: ours, w3s_rails) and its
            # cart at (8, 5) -> Unity's station A, leaving left; no soft block there (FF D6) nor on station B
            0x2C: {0x01: [bytes.fromhex("09"), bytes.fromhex("0D"), (bytes.fromhex("10 36"), bytes([0x10, SOFT32]))],
                   0x03: [bytes.fromhex("2C"), bytes.fromhex("26"), bytes.fromhex("28")],
                   0x02: [(bytes.fromhex("0C 27"), bytes.fromhex("27 FB"))],
                   0x06: [bytes.fromhex("FF F7 53"), bytes.fromhex("FF F7 95"),
                          bytes.fromhex("FF F7 5B")],
                   0x04: [bytes.fromhex("FF 7E"), (bytes.fromhex("FF 81 08 05 01"), bytes([0xFF, 0x81, *STATIONS32[0], 3])),
                          (bytes.fromhex("FF D6 08 05"), b"".join(bytes([0xFF, 0xD6, *c]) for c in STATIONS32 + LAND32 + CORETOPS32))]}}
# 3-3 .. 3-5 (ROOM3): SB5's own decorations out (its second field -> the roof's archive, color cycles, objects, OBJ archives,
# SB5's currents FF 82 and no-soft-block cells FF D6: ours, room3_ops), its soft block count = Unity's room's
def _room3_drops(stage):
    """3-3 (SB5's volcano $2D, scripts as 3-2's): its second field, color cycles and math, flame leaps out; 3-4 / 3-5 (SB5's sea
    $2E / $2F): the same, and their fish objects (FF 37 / FF E5), currents (FF 82) and no-soft-block lists (FF D6: our
    collision $40, coll_room3), flames on BG1 (FF 79 01, as 3-2's, in place of their color cycle)."""
    r = ROOM3[stage]
    soft = bytes([0x10, r["soft"]])
    roof = bytes([0x27, r["roof"]])
    if stage == 0x2D:
        return {0x01: [bytes.fromhex("09"), bytes.fromhex("0D"), (bytes.fromhex("10 36"), soft)],
                0x03: [bytes.fromhex("2C"), bytes.fromhex("26"), bytes.fromhex("28")],
                0x02: [(bytes.fromhex("0C 28"), roof)],
                0x06: [bytes.fromhex("FF F7"), bytes.fromhex("FF F8")]}
    if stage == 0x30:               # (SB5's 3-6: its tasks, color math, tile animation, decorations, FF C7 / D0 / 7D objects out)
        return {0x01: [bytes.fromhex("09"), bytes.fromhex("2E"), (bytes.fromhex("10 14"), soft)],
                0x03: [bytes.fromhex("2C"), bytes.fromhex("FF 26")],
                0x07: [bytes.fromhex("08"), bytes.fromhex("49"), bytes.fromhex("FF D0")],
                0x04: [bytes.fromhex("08"), bytes.fromhex("49"), bytes.fromhex("FF C7"), bytes.fromhex("FF 7D"),
                       bytes.fromhex("FF D6")],
                0x02: [(bytes.fromhex("0C 26"), roof)],
                0x06: [bytes.fromhex("FF DB"), bytes.fromhex("FF D3")]}
    old_soft, second = {0x2E: (0x32, 0x2A), 0x2F: (0x24, 0x2C)}[stage]
    return {0x01: [bytes.fromhex("09"), (bytes([0x10, old_soft]), soft)],
            0x03: [(bytes.fromhex("2C 05 00"), bytes.fromhex("FF 79 01"))],
            0x02: [(bytes([0x0C, second]), roof)],
            0x06: [bytes.fromhex("FF 37"), bytes.fromhex("FF E5")],
            0x04: [bytes.fromhex("FF 82"), bytes.fromhex("FF D6")]}


def room3_free(stage):
    """Cells of a room 3 stage where SB5 scatters no soft block (collision $40): above a core (its glass), the gimmicks'."""
    r = ROOM3[stage]
    return [t for _, t in r["core_cells"]] + list(r.get("nosoft", ()))


THEME32, THEME32_TABLES = 0x30, []    # 3-2's
THEME = 0x2E                       # 3-1's theme past SB5's (asm/world2.asm w2_theme), its tables set by build.py
THEME_TABLES = []
HALL = 0x33                        # the World 3 Hall as a stage (SB5's 3-9): hall_record, asm/w3hall.asm
HALL_THEME = 0x2F
HALL_TABLES = []
PEDESTAL = [(c, r) for c in (6, 7, 8) for r in (4, 5, 6)]      # the Bubble Chip's pedestal: SB5 cells, walls
# 3-2 (tools/unity_stage32.py grid(): Unity's Stage_3-2 room 1, its walls; '.' floor): SB5 rows 0-12, columns 0-15
GRID32 = """
################
#.............##
#.#########.#.##
#.#########...##
#.#####.###.#.##
#.#.....#.....##
#.#.#.#.#.#.#.##
#.#.....#.#...##
#.#.#.#.#.#.#.##
#.#.......#...##
#.###.#.###.#.##
#....###......##
################""".split()
PEDESTAL32 = [(c, r) for c in (3, 4, 5) for r in (2, 3, 4)]
CORES32 = [((13, 3), (13, 2)), ((1, 6), (1, 5))]       # Unity's CoreMechanisms of the room, both on the rails
DOOR32, LADDER32 = (4, 3), [(4, 3), (4, 4)]
JUMP32 = [(5, 11), (6, 11), (7, 11)]                  # the lava the cart jumps over (walls, $90: SB5's cart goes through)
WRAP32 = [(13, 0), (13, 12)]                          # the rails out of the screen: the cart comes back at the other end


def coll32():
    """3-2's collisions past the open floor (0): walls $80, cores $30, the cart's ways through walls $90."""
    out = {(c, r): 0x80 for r, row in enumerate(GRID32) for c, v in enumerate(row) if v == "#"}
    out.update({c: 0x90 for c in JUMP32 + WRAP32})
    out.update({c: 0x30 for c, _ in CORES32})
    return out


# 3-3 .. 3-5: SB6 Unity's room 3 of their stage (tools/unity_room3.py: assets/stages/sb6_3-N_*.png, its GRID printed there), its own
# PedestalSB3 and Bubble Chip; SB5 cells. door = the pedestal's middle; cores = Unity's CoreMechanisms (their cell, the one above);
# ids: set 4 archive / palette (sb1_stages ext_late, after 3-2's), roof archive (ROOF_ARCS), theme (w2_theme, after 3-2's)
ROOM3 = {
    0x2D: dict(name="3-3", door=(11, 9), cores=[(13, 4), (3, 11)], arc=0xFC, roof=0xFD, theme=0x31,
               script=(0xC634BA, "2A 0C 27 0C 0A 28 0D"), grid="""
################
#..o..#####o..##
#.w.#o#.###.#.##
#...o..o.o...o##
#.wo#o#.#.###.##
#...#.o.o.###.##
#####.#o#o###o##
#####o..o...o.##
#.###.w.w.###.##
#.###.oo.o###o##
#.###.#.#.###.##
#...oo.o...o..##
################"""),
    0x2E: dict(name="3-4", door=(7, 7), cores=[(10, 5), (4, 7)], arc=0xFE, roof=0xFF, theme=0x32,
               script=(0xC63587, "2A 0D 27 0D 0A 29 0E"), grid="""
################
#..o..###o.o..##
#.#.#o###o#.#.##
#o.o.oo......o##
#.#o#.#.#o#.#.##
#.o......o.oo.##
#.#o#o###.#.#.##
#.....###o...o##
#.#.#.###o#o#.##
#o..o.o.ooo..o##
#.#.#.###o#.#.##
#..o.o###..o..##
################"""),
    0x2F: dict(name="3-5", door=(2, 3), cores=[(11, 9), (5, 11)], arc=0xE0, roof=0xE1, theme=0x33,
               script=(0xC6368F, "2A 0D 27 0D 0A 2B 0E"), spawn=((7, 1), (13, 3)), spawn_at=0xC637AD, grid="""
################
#######..o######
#######.#.######
#########.ooo.##
#########.#.#.##
#..o.o.o.o.o..##
#.#.#o#.#.#.#o##
#o.......o..o.##
#o#.#o#.#o#.#.##
#o...o...o...o##
#.#.#.#o#o#.#.##
#..o..o....o..##
################"""),
    # ZONE 3-12. The factory loader reads map $33 from the base cartridge.
    0x30: dict(name="3-6", door=(7, 9), cores=[(5, 3), (9, 9)], arc=0xE2, roof=0xE3, theme=0x34,
               script=(0xC63820, "2A 0B 27 0B 0A 25 0C"), grid="""
################
#.............##
#.#.#.#.#.#.#.##
#.............##
#.#.#.#.#.#.#.##
#.............##
#.#.#.#.#.#.#.##
#.............##
#.#.#.#.#.#.#.##
#.............##
#.#.#.#.#.#.#.##
#.............##
################"""),
}
for _st, _r in ROOM3.items():
    _r["grid"] = _r["grid"].replace("w", "#").split()
    _r["soft"] = sum(row.count("o") for row in _r["grid"])      # (Unity's destructibles: as many random ones)
    _r["roof_float"] = (2 * _r["door"][0], 2 * _r["door"][1] - 5, 5, 6)
    _r["pedestal"] = [(_r["door"][0] + dx, _r["door"][1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    _r["ladder"] = [_r["door"], (_r["door"][0], _r["door"][1] + 1)]
    _r["core_cells"] = [(c, (c[0], c[1] - 1)) for c in _r["cores"]]


ROOM3[0x30]["soft"] = 26
DROP_OPS.update({st: _room3_drops(st) for st in ROOM3})
# 3-7 ($31, SB5's 3-7: map $2D its own) = SB6 Unity's 3-7 in the Hall (World3HallStageSevenSequence: the Hall with its
# dropped hard blocks, tools/unity_hall37.py; sb1_stages "sb6_3-7": rows 3-11, SB5's pillars), its 14 DestructibleCells as
# fixed soft blocks (FF F1 list LIST37 = SB5's $21's, zone 2, out of the chain, repointed; FF F2: no random ones), the
# Pretty Bomber = SB5's rival (FF 7B 1, FF 7C seat 4 at Unity's (-1, 0), character 5's AI / stats tables) drawn as
# character 11 (bombers.BOSS_CHARS, tools/boss_sheet.py 11; asm/world1.asm rivals 5 / 6). Its death = the stage's clear
# (type 0D: FF 1A F6 16, world1.asm boss_end: BOSS_END frames, then the Hall as a World 3 exit, Unity's BossEndStageSequence).
BOSS3 = {0x31: dict(name="3-7", arc=0xE4, theme=0x35, map=0x2D, rows=(3, 11), at=(7, 5),
                    soft=[(2, 5), (2, 9), (3, 4), (3, 10), (5, 4), (5, 8), (5, 10), (9, 4), (9, 10), (11, 4), (11, 8), (11, 10),
                          (12, 5), (12, 9)],
                    stats=(3, 5, 5, False, 2, 5),     # PrettyBomber.prefab (its 6 hits -> 3: the owner): hits, fire, bombs, kick, AI level, speed
                    search=True,
                    spawn=((5, 9), (9, 9)), list=1,        # (P3 / P4 two cells beside: coop_e4.asm anchors' boss spots)
                    script=(0xC63971, "2A 0E 27 0E 0A 2D 0F"))}
BOSS3_TABLES = {st: [] for st in BOSS3}  # their theme tables (w2_theme), set by build.py
# a rival's start runs the record's type 08 script (world2.STAGE_ROOTS: a missing one ran $00:0000)
STAGE_ROOTS = {st: [(0x08, b"\x00")] for st in BOSS3}
BOSS_END = 440                      # frames from her object's end (the boss victory music starts) to the Hall: the whole of it (433)
BOSS_RIVAL = 5
SOFT_LISTS = 0xC239D6               # FF F1's list pointers (3 bytes each)
CHAIN.append((0x31, 7, 3))
MADE.add(0x31)
STAGE_OPS[0x31] = []
DROP_OPS[0x31] = {0x01: [bytes.fromhex("09"), bytes.fromhex("0D")],
                  0x03: [bytes.fromhex("2C"), bytes.fromhex("FF 80")],
                  0x04: [bytes.fromhex("FF 85"), bytes.fromhex("FF D6"),
                         (bytes.fromhex("21 01 01 0D 01"), bytes([0x21, 5, 9, 9, 9]))],
                  0x02: [bytes.fromhex("0C 2D")]}


# 3-8 (stage $6C: SB5's zone 4 boss arena, as 2-7's $6A: the field on BG1, BG2 free for its boss) = SB6 Unity's 3-8: the Hall with
# its pillars (tools/unity_hall37.py sb6_3-8_field.png), SB6 Unity's Freezer Venus (FreezerVenusBoss.cs) on 2-7's Sun Mask engine
# (asm/sb1_enemies.asm, !CKIND = 2: its pictures on BG2, features/sunmask.py VENUS; tools/venus_assets.py); its end -> the credits
VENUS = dict(stage=0x6C, name="3-8", map=0x93, arc=0xE5, theme=0x36, root=0xC72345, next=0x07,   # (next: mode 7, the credits: features/credits.py)
             script=(0xC72308, "2A 1B 27 1F 0B 27 0C 93"),
             pillars=[(c, r) for r in range(2, 11, 2) for c in range(2, 13, 2)])
VENUS_TABLES = []                    # its theme tables (w2_theme), set by build.py
MADE.add(VENUS["stage"])
BOSSES = [(VENUS["stage"], VENUS["root"], VENUS["next"])]   # (world1.chain: no door, its boss's routine ends it)
# its record: SB5's random soft blocks (10 n) and its two rivals (FF 7B 06 -> 1-7's FF 7B 02) out; its springs (FF F3) and
# SB5's enemies (type 04 roots A2 x y $30: world1.chain drops them) out
DROP_OPS[VENUS["stage"]] = {0x01: [bytes([0x10]), (bytes.fromhex("FF 7B 06"), bytes.fromhex("FF 7B 02"))],
                            # FE 17 cell: SB5 flame triggers at $55/$59 spawn kind $3E (two palette slots).
                            0x06: [bytes.fromhex("FF F3"), bytes.fromhex("FE 17")]}
STAGE_OPS[VENUS["stage"]] = [(11, "Freezer Venus")]


def boss3(rb):
    """3-7's fixed soft blocks: FF F1 list BOSS3 list (SB5's $21's) repointed to them."""
    for st, b in BOSS3.items():
        for x, y in b["soft"]:
            if (x % 2 == 0 and y % 2 == 0) or not (1 <= x <= 13 and b["rows"][0] <= y <= b["rows"][1]):
                raise BuildError(f"world3: {b['name']}'s soft block ({x}, {y}) is not on its floor")
        lst = bytes(16 * y + x for x, y in sorted(b["soft"], key=lambda v: (v[1], v[0]))) + b"\x00"
        a = rb.alloc("bulk", lst, f"{b['name']}: its fixed soft blocks (FF F1 list {b['list']})")
        at = SOFT_LISTS + 3 * b["list"]
        rb.patch(at, bytes(rb.d[off(at):off(at) + 3]), rb.le24(a), f"FF F1 list {b['list']} (SB5's $21, not played) -> {b['name']}'s")
ROOM3_TABLES = {st: [] for st in ROOM3}   # their theme tables (w2_theme), set by build.py


# 3-4's quicksand (Unity's Stage_3-4 room 3 QuickSandUp / Down / Left / Rigth tiles: tools/unity_room3.py flows): two loops,
# moved as SB5's conveyors (asm/w3gim.asm !CONV; ways 1 right, 2 down, 3 left, 4 up)
SAND34 = {**{(3, r): 2 for r in range(3, 9)}, **{(5, r): 2 for r in range(3, 9)}, **{(c, 3): 3 for c in (4, 6, 7, 8, 9, 10, 11)},
          **{(9, r): 4 for r in range(4, 10)}, **{(11, r): 4 for r in range(4, 10)}, **{(c, 9): 1 for c in (3, 4, 5, 6, 7, 8, 10)}}
ROOM3[0x2E]["conv"] = SAND34
# 3-6's belts = SB5's own of ZONE 3-12 (its FF 80 03, lists $80:ABFC / $80:AC19), but the one under the Bubble Chip's pedestal
ROOM3[0x30]["conv"] = {**{(3, r): 2 for r in range(1, 5)}, **{(c, 3): 1 for c in range(7, 11)}, **{(c, 5): 1 for c in (1, 2)},
                       **{(c, 5): 3 for c in range(4, 8)}, **{(11, r): 4 for r in (4, 5)}, **{(c, 7): 1 for c in range(3, 7)},
                       **{(c, 7): 3 for c in range(8, 12)}}
# 3-3's geysers (Unity's Gayser1 / Gayser2: SpringLauncher, 4 tiles) = SB5's springs; its water pushers (WatterCicleRigth /
# WatterCicleUp: only the gap between the solid rotors starts a current)
ROOM3[0x2D]["geysers"] = [(1, 5), (1, 8)]
ROOM3[0x2D]["push"] = {(2, 3): 1, (7, 8): 4}
# 3-3 underwater: Unity's turbulence = the field's lines waving (3-2's heat by HDMA 3 / 4: 2 pixels, 32 lines a wave, a line
# down every 4 frames)
ROOM3[0x2D]["heat"] = dict(amp=1.6, period=32, step=4)
# 3-4's sandstorm and 3-5's snow (Unity's Stage34SandstormEffect / Stage35SnowfallEffect): features/w3weather.py, BG3 under the HUD
ROOM3[0x2E]["weather"] = "sand"
ROOM3[0x2F]["weather"] = "snow"
ROOM3[0x2F]["iglu"] = [((3, 9), (72, 144)), ((7, 7), (136, 112))]    # (Unity (55.5, -3), (59.5, -1); targets (55, -4), (59, -2))
ROOM3[0x2F]["spread"] = 64          # (its igloo roofs: more of the roof archive's slots kept from the field's tiles)
ROOM3[0x2D]["nosoft"] = ROOM3[0x2D]["geysers"] + list(ROOM3[0x2D]["push"])


# 3-5's IgluRoofs (Unity's IgluRoofController): (the cell whose bomb makes it jump: Unity's explosion target, its picture's center
# in the roof picture); its BG1 roof cells are blanked while an OBJ copy jumps (asm/w3gim.asm, !IGLU)
IGLU_OBJ_PAL = [(0, 0, 0), (16, 8, 80), (32, 64, 192), (24, 120, 248), (184, 232, 248), (232, 184, 56), (216, 104, 56),
                (200, 56, 56), (168, 32, 56), (112, 120, 144), (136, 80, 88), (168, 112, 104), (192, 144, 120), (216, 184, 152),
                (40, 32, 40), (224, 224, 200)]     # (OBJ palette 0 on the stages: the bombs' $58, read in Mesen)
IGLU_JUMP, IGLU_BOUNCE = (128, 120), (16, 42)       # (Unity: 8 tiles up, 16 tiles / s2: 2 s; its bounce 1 tile: 0.71 s)


def iglu_defs(rb, stage, info):
    """asm/w3gim.asm's !IG* defines: per igloo its trigger cell, [cell, roof metatile] list, OAM x / y; the 16 OBJ tiles of each."""
    import numpy as np
    from PIL import Image
    from . import portal_sfx
    from .. import snesgfx
    ig = ROOM3[stage].get("iglu")
    if not ig:
        return {"IGLU": "0"}
    a = np.asarray(Image.open(os.path.join(ROOT, "assets", "stages", f"sb6_{ROOM3[stage]['name']}_roof_iglu.png")).convert("RGBA"))
    cool = [4, 9, 14, 15, 2, 3]                         # (the roof's whites and grays: the palette's cool entries only)
    pal = np.array([IGLU_OBJ_PAL[k] for k in cool])
    tiles, lists, pos = bytearray(), [], []
    for trig, (cx, cy) in ig:
        win = a[cy - 20:cy + 20, cx - 20:cx + 20, 3] > 0
        ys, xs = np.nonzero(win)
        bx, by = cx - 20 + xs.min(), cy - 20 + ys.min()
        if xs.max() - xs.min() >= 32 or ys.max() - ys.min() >= 32:
            raise BuildError("world3: an igloo roof over 32 x 32")
        box = a[by:by + 32, bx:bx + 32]
        idx = np.zeros((32, 32), np.int32)
        for y in range(32):
            for x in range(32):
                if box[y, x, 3]:
                    idx[y, x] = cool[int(((pal - box[y, x, :3].astype(int)) ** 2).sum(1).argmin())]
        for half in (0, 1):                     # 4 pairs of the top row (8 tiles), then the bottom's
            for k in range(4):
                for t in (0, 1):            # (sprite k = 16 x 16 at (16 (k & 1), 16 (k >> 1)): its tiles 2k, 2k + 1 / 16 + 2k, 17 + 2k)
                    sx, sy = 16 * (k & 1) + 8 * t, 16 * (k >> 1) + 8 * half
                    tiles += snesgfx.encode_4bpp(idx[sy:sy + 8, sx:sx + 8])
        cells = sorted(c for c in info["roof_base"] if not (16 * (c[0] + 1) + 16 <= bx or 16 * (c[0] + 1) >= bx + 32
                                                         or 16 * c[1] + 16 <= by or 16 * c[1] >= by + 32))
        lists.append(cells)
        pos.append((bx - 8, by + IGLU_DY))
    # the snowball at rest (Unity's SnowBall.prefab at (63, 3.5)): the other cells of the roof; its left half, 2 pictures (16 tiles)
    ball = np.asarray(Image.open(os.path.join(ROOT, "assets", "battle", "snowball.png")).convert("RGBA"))
    # in the IceTower's and the Pengo's colors (its grays), then in palette 0's for when they are gone
    from . import sb1_enemies
    theirs = sb1_enemies._group_colors("w35a")[0]
    rgb5 = lambda v: [(v >> s & 31) * 255 // 31 for s in (0, 5, 10)]
    grays = [i + 1 for i, v in enumerate(theirs) if max(rgb5(v)) - min(rgb5(v)) < 20 and min(rgb5(v)) > 80]
    for ids, cols in ((grays, np.array([rgb5(theirs[i - 1]) for i in grays])), (cool, pal)):
        half = np.zeros((32, 32), np.int32)
        for f in (0, 1):
            for y in range(32):
                for x in range(16):
                    if ball[y, 32 * f + x, 3] > 127:
                        half[y, 16 * f + x] = ids[int(((cols - ball[y, 32 * f + x, :3].astype(int)) ** 2).sum(1).argmin())]
        for row in (0, 1):                          # (sprite k: picture k >> 1, its top / bottom 16 x 16)
            for k in range(4):
                for t in (0, 1):
                    sx, sy = 16 * (k >> 1) + 8 * t, 16 * (k & 1) + 8 * row
                    tiles += snesgfx.encode_4bpp(half[sy:sy + 8, sx:sx + 8])
    lists.append(sorted(c for c in info["roof_base"] if not any(c in ls for ls in lists)))
    heights = [round(4 * h * (f / n) * (1 - f / n)) for h, n in (IGLU_JUMP, IGLU_BOUNCE) for f in range(n)]
    at = rb.alloc(["stream_ee", "title_fc", "sb1_f4", "wmap_f5"], bytes(tiles) + bytes(heights),
                  "World 3: 3-5's igloo roofs as OBJ (their jump, asm/w3gim.asm)")
    out = {"SBC1": f"${theirs[0] if theirs[0] else theirs[1]:04X}", "SBN1": str(1 if theirs[0] else 2), "SBC2": f"${theirs[12]:04X}", "SBN2": "13",
           "SBX": str(16 * 11 - 8), "SBXM": str(16 * 10 + 8), "SBDY": str(24 + IGLU_DY - 32),
           "SBCORE": f"${16 * ROOM3[stage]['cores'][0][1] + ROOM3[stage]['cores'][0][0]:02X}", "SBROLL": str(portal_sfx.ROLL_FRAMES),
           "IGLU": "1", "IGBANK": f"${at >> 16:02X}", "IGTILES": f"${at & 0xFFFF:04X}",
           "IGHGT": f"${(at + len(tiles)) & 0xFFFF:04X}", "IGN": str(len(heights)),
           "IGT": ",".join(f"${16 * t[1] + t[0]:02X}" for t, _ in ig),
           "IGX": ",".join(str(x) for x, _ in pos), "IGY": ",".join(str(y) for _, y in pos)}
    for k, cells in enumerate(lists):
        out[f"IGC{k}"] = ",".join(f"${16 * c[1] + c[0]:02X},${info['roof'][c]:02X},${info['roof_base'][c][0]:02X},"
                                  f"${info['roof_base'][c][1]:02X}" for c in cells) + ",$FF"
    if sum(4 * len(c) + 1 for c in lists) > 0xFF or sum(map(len, lists)) != len(info["roof_base"]):
        raise BuildError(f"world3: the igloos' cells {lists} ({sorted(info['roof_base'])})")
    out["IGLAND"] = str(IGLU_JUMP[1])
    print(f"world3: {ROOM3[stage]['name']}'s igloo roofs at {[(int(x), int(y)) for x, y in pos]}, cells {lists}")
    return out


IGLU_DY = 18                       # (roof picture line -> OAM y)

ELEC_WARM = (248, 240, 150)        # the blinking conductor: its picture lit toward this (70 %)


def elec_defs(rb, stage):
    """asm/w3gim.asm's !EL* defines: the pairs' cells and OAM places; 8 pairs of OBJ tiles (lightning 1, 2, the lit conductor)."""
    import numpy as np
    from PIL import Image
    from .. import snesgfx
    pairs = ROOM3[stage].get("elec")
    if not pairs and stage != 0x2D:
        return {"ELEC": "0"}
    pal = np.array(IGLU_OBJ_PAL[1:], int)

    def idx_of(rgba):
        out = np.zeros(rgba.shape[:2], np.int32)
        for y in range(rgba.shape[0]):
            for x in range(rgba.shape[1]):
                if rgba[y, x, 3] > 127:
                    out[y, x] = 1 + int(((pal - rgba[y, x, :3].astype(int)) ** 2).sum(1).argmin())
        return out

    if stage == 0x2D:
        root = os.path.join(ROOT, "assets", "stages")
        fish = Image.open(os.path.join(root, "sb6_3-3_fish.png")).convert("RGBA")
        bubble = Image.open(os.path.join(root, "sb6_3-3_bubble.png")).convert("RGBA")
        pictures = []
        for image in (fish.resize((16, 8), Image.Resampling.NEAREST), fish.resize((12, 6), Image.Resampling.NEAREST), bubble):
            canvas = Image.new("RGBA", (16, 16))
            canvas.paste(image, ((16-image.width)//2, (16-image.height)//2))
            pictures.append(idx_of(np.array(canvas)))
        pics = pictures
    else:
        unity = os.path.join(os.path.expanduser("~"), "source", "repos", "Super-Bomberman-6-Unity", "Assets")
        lpng = os.path.join(ROOT, "assets", "stages", "sb6_3-6_lightning.png")
        if not os.path.exists(lpng):        # (Unity's Sprites/Tiles/3-6/Ligthning.png, 2 pictures of 16 x 16, kept in assets)
            Image.open(os.path.join(unity, "Sprites", "Tiles", "3-6", "Ligthning.png")).convert("RGBA").save(lpng)
        light = np.asarray(Image.open(lpng).convert("RGBA"))
        field = np.asarray(Image.open(os.path.join(ROOT, "assets", "stages", f"sb6_{ROOM3[stage]['name']}_field.png")).convert("RGBA"))
        (c, r), _ = pairs[0]
        cond = field[16 * r:16 * r + 16, 16 * (c + 1):16 * (c + 1) + 16].astype(float)
        cond[..., :3] = cond[..., :3] * 0.3 + np.array(ELEC_WARM) * 0.7
        cond[..., 3] = 255
        pics = [idx_of(light[:, 0:16]), idx_of(light[:, 16:32]), idx_of(cond.astype(np.uint8))]
    tiles = bytearray()
    for half in (0, 1):                         # pairs 0-3: the top rows (tiles 2k, 2k + 1), 4-7: the bottom rows (16 + 2k)
        for k in range(4):
            for t in (0, 1):
                tiles += snesgfx.encode_4bpp(pics[k][8 * half:8 * half + 8, 8 * t:8 * t + 8]) if k < 3 else bytes(32)
    at = rb.alloc(["stream_ee", "title_fc", "sb1_f4", "wmap_f5", "music_fd"], bytes(tiles),
                  f"World 3: {ROOM3[stage]['name']} effect OBJ tiles (asm/w3gim.asm)")
    if stage == 0x2D:
        return {"ELEC": "1", "ELBANK": f"${at >> 16:02X}", "ELTILES": f"${at & 0xFFFF:04X}"}

    def cell(xy):
        return f"${16 * xy[1] + xy[0]:02X}"
    mid = [((a[0] + b[0]) // 2, a[1]) for a, b in pairs]
    return {"ELEC": "1", "ELBANK": f"${at >> 16:02X}", "ELTILES": f"${at & 0xFFFF:04X}", "ELN": str(len(pairs)),
            "ELHIT": ",".join(cell(m) for m in mid),
            "ELX": ",".join(f"{16 * m[0] + 8},{16 * a[0] + 8},{16 * b[0] + 8}" for m, (a, b) in zip(mid, pairs)),
            "ELY": ",".join(str(16 * m[1] + IGLU_DY) for m in mid)}


def gim_defs(stage):
    """asm/w3gim.asm's defines for a room 3 stage."""
    r = ROOM3[stage]
    cv = r.get("conv", {})
    gy = r.get("geysers", [])
    pu = r.get("push", {})
    pad = {1: 1, 2: 4, 3: 2, 4: 8}          # (SB5's way -> pad bits)
    return {"PUSH": str(int(bool(pu))), "PUSHL": ",".join(f"${16 * y + x:02X},${pad[w]:02X}" for (x, y), w in sorted(pu.items())) or "0",
            "GEYS": str(int(bool(gy))), "GEYSL": ",".join(f"${16 * y + x:02X}" for x, y in gy) or "0",
            "CONV": str(int(bool(cv))),
            "CONVL": ",".join(f"${16 * y + x:02X},${w:02X}" for (x, y), w in sorted(cv.items())) or "0"}


def coll_room3(stage):
    """A room 3 stage's collisions past the open floor: walls $80 (its grid, the pedestal), cores $30."""
    r = ROOM3[stage]
    out = {(c, rr): 0x80 for rr, row in enumerate(r["grid"]) for c, v in enumerate(row) if v == "#"}
    out.update({c: 0x80 for c in r["pedestal"]})
    out.update({c: 0x40 for c in room3_free(stage) if out.get(c) is None})
    out.update({c: 0x30 for c, _ in r["core_cells"]})
    return out


# 3-1's CoreMechanisms (tools/unity_stage31.py CORES): (cell, the cell above: its picture is 24 high) = SB5 cells; collision
# $30 (a soft block: SB5's flames stop there and burn it); asm/world3.asm draws the water there once it burns
CORES = [((3, 9), (3, 8)), ((11, 3), (11, 2))]
DOOR = (7, 5)                      # the exit: the pedestal's middle once opened (Unity's invisible EndStagePortal)
LADDER = [(7, 5), (7, 6)]          # floor once opened (the ladder down to the door)
# stage: [(x, y, sb1_enemies.KINDS name)] (stages not listed keep SB5's); 3-2: SB6 Unity's Stage_3-2 room 3 (Rockun, Grein, Gashin);
# 4 of them: with 6 and the cart 4 bombing players fall to ~40 fps. The Rockun between the seats, the others outside (the owner's call)
# 3-1: Unity's room 3 (Fly, Frog, Flower, BusterSlime: one each; its Trent and LizardMan = 32 x 32 pictures, too many tiles), round the
# pedestal (the owner's call: near the middle)
ENEMIES = {0x2B: [(7, 7, "fly"), (9, 7, "toad"), (5, 7, "flower"), (7, 9, "slime")],
           0x2C: [(11, 5, "grein"), (5, 7, "rockun"), (12, 11, "gashin"), (1, 8, "gashin")],
           # 3-3: Unity's room 3 (Goga (39.5, 2.5), Biiron (43.5, 0.5), Isoginchakku (45.5, -1.5), FishMan (45.5, -5.5), JellyFishSB3 (47.5, 2.5))
           # (moved to the middle, as 3-1's: Unity's cells are next to the corners)
           0x2D: [(6, 3, "goga"), (6, 7, "biiron"), (9, 7, "isogin"), (8, 9, "fishman"), (7, 5, "jelly")],
           # 3-4: Unity's room 3 (Sandi (63.5, -0.5), Hurricane (57.5, -1.5), Faroh (57.5, 0.5), Crawler (55.5, -1.5), Matango
           # (65.5, 0.5), Despider (61.5, 2.5)), round the middle
           # (5 kinds at most a stage: a sixth one holds the stage's start for ever; with its quicksand 4 players keep 50 fps with 4
           # enemies: the Matango and the Hurricane, plain walkers here, are out)
           0x2E: [(7, 9, "sandi"), (7, 3, "faroh"), (3, 7, "crawler"), (8, 5, "despider")],
           # 3-5: Unity's room 3 (IceTower (57.5, -1.5), Pengo (53.5, 0.5), Korobokkuru (59.5, -3.5), Pygmin (55.5, -0.5)), round the
           # middle
           0x2F: [(8, 7, "icetower"), (8, 9, "pengo"), (7, 11, "korobok"), (5, 7, "pygmin")],
           # 3-6: Unity's room 3 (Gurun, MechaBombSB3, Machinda, Dash; its Roboido and Bon left out: 5 kinds at most)
           0x30: [(5, 6, "gurun"), (9, 4, "mechab"), (5, 9, "machinda"), (11, 7, "dash")]}
# 3-2's starts = Unity's PlayersSpawner overrides (x -5 / -1, y 0 / -4): the corners of the square inside the rails; P3 / P4 in
# asm/coop_e4.asm anchors
SPAWN32, SPAWN32_AT = ((3, 5), (7, 5), (3, 9), (7, 9)), 0xC63462
ZONE = 2                           # $1036 of the Hall (ZONE3)
# Unity's 3-8 is the chip in the middle of the Hall (World3HallChipAssembly at (-0.5, -0.5)): its marker there
SYMS = {}


def code(rb):
    """asm/world3.asm; its hooks into SB5's map ops and the map script."""
    region = rb.regions["bulk"]
    defs = {"ORG": f"${region.cursor:06X}", "OPENBIT": f"${OPEN_BIT:02X}",
            "STAGES": ",".join(f"${s:02X}" for s in STAGES),
            "MADE": ",".join("1" if s in MADE else "0" for s in STAGES), "HALL": f"${HALL:02X}"}
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"world3.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("bulk", bytes(out[off(start):off(end)]), "World 3: the Hall's rules (asm/world3.asm)")

    def jsl(a):
        return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16])
    rb.patch(0xC20EF6, bytes.fromhex("8A 18 69 03"), jsl(syms["w3_mark"]),
             "world map marker op $18: no marker on a closed World 3 stage (asm/world3.asm w3_mark)")
    rb.patch(0xC20FD3, bytes.fromhex("A5 BB CD 49 10 F0 09 8D 49 10 A5 BC 22 A7 0D C5"),
             jsl(syms["w3_pick"]) + bytes([0xB0, 0x12, 0x80, 0x08]) + bytes([0xEA] * 8),
             "world map op $19: a closed World 3 stage under the cursor is none (asm/world3.asm w3_pick)")
    # the map's START test ($C7:12A8): SB5's `5D 38 10 86 0D 47 17` (1-1) and `5D 38 10 88 B2 4D 47 0F` (an id up to
    # the last one played) -> a call of a script doing w3_play (1-1 or an open World 3 stage) and, if not, SB5's second
    # test; 47 then goes to the accept, 45 on to SB5's cleared test
    test = rb.alloc("bulk", bytes.fromhex("FF 1A F6 0C 47 06 5D 38 10 88 B2 4D 00"),
                    "World 3: the map's START test (w3_play, then SB5's last-played test)")
    old = bytes.fromhex("5D 38 10 86 0D 47 17 5D 38 10 88 B2 4D 47 0F")
    new = bytes([0x24, test & 0xFF, test >> 8 & 0xFF, test >> 16, 0x47, 0x18, 0x45, 0x07]) + bytes(7)
    rb.patch(0xC712A8, old, new, "world map START: 1-1 or an open World 3 stage (w3_play), SB5's last-played test, "
                                 "then SB5's cleared test")
    rb.patch(0xC2079A, bytes.fromhex("6F 28 C4"), syms["w3_reset"].to_bytes(3, "little"),
             "script op FF 6F (player reset, every way into the world map): items and lives kept coming back from a stage "
             "(asm/world3.asm w3_reset)")
    rb.patch(0xC71398, bytes([0x8A, 0x05]), bytes([0x8A, ZONE]), "world map R: not past ZONE3 (World 3 Hall)")
    SYMS.update(syms)
    return syms


HALL_ASM = os.path.join(ROOT, "asm", "w3hall.asm")
# the Hall's portals (Unity's Portal_3-n positions; 3-8 = the chip at (-0.5, -0.5)) as SB5 cells: column = x + 8 (a half
# toward the middle), row = 5 - y; the seats walk to these
HALL_CELLS = [(1, 7), (3, 5), (5, 3), (9, 3), (11, 5), (13, 7), (7, 3), (7, 6)]
HALL_SPAWN = ((5, 10), (9, 10))    # P1 / P2 (Unity's PlayersSpawner overrides x -3 / 1, y -5); P3 / P4 two cells beside


BEAM_TILE = 0x010                  # BG1 tiles $010-$07F (SB5's see-through flames: the Hall has none), sent by stage_anim


# The Hall's pinks: the portal picture's 19 shades in 9 + white (the ring's), the label's outline
HALL_PINK = [(27, 0, 27), (31, 2, 31), (31, 8, 31), (31, 14, 31), (31, 16, 31), (31, 18, 31), (31, 20, 31), (31, 22, 31),
             (31, 24, 31), (31, 31, 31)]
HALL_DARK = (9, 0, 11)
# The chosen stage's label as Unity's WorldMapStageLabelStyle ("WORLD 3 - 1": PressStart2P at 8 pixels, light up-left edge,
# dark down-right one), in the portal's pinks: the font's 7 lines a letter, its x (64 pixels = 4 cells beside 3-3's portal)
HALL_FONT = {"W": "D6D6D6D6FEEE44", "O": "7CC6C6C6C6C67C", "R": "FCC6C6CEF8DCCE", "L": "6060606060607E", "D": "F8CCC6C6C6CCF8",
             "-": "00000078000000", "1": "1838181818187E", "2": "7CC60E3C78E0FE", "3": "7E0C183C06C67C", "4": "1C3C6CCCFE0C0C",
             "5": "FCC0FC0606C67C", "6": "3C60C0FCC6C67C", "7": "FEC60C18303030", "8": "78C4E4789E867C"}
HALL_LABEL = (("W", 1), ("O", 9), ("R", 17), ("L", 24), ("D", 32), ("3", 43), ("-", 50))
HALL_LABEL_AT = (56, 7)            # its number's x, its first line in the field's row 0 (under the HUD: Unity's place)
HALL_LABEL_ROWS = (8, 7, 6, 4, 3, 2, 1)     # a letter's lines, from light to strong (HALL_PINK)


def hall_label(n):
    """The label "WORLD 3-n" (n 0: without its number), 16 x 64 indices of HALL_PINK + 1 (dark = 11)."""
    import numpy as np
    glyph = np.zeros((16, 64), dtype=bool)
    for ch, x in HALL_LABEL + (((str(n), HALL_LABEL_AT[0]),) if n else ()):
        for y in range(7):
            bits = int(HALL_FONT[ch][2 * y:2 * y + 2], 16)
            for k in range(8):
                if bits >> (7 - k) & 1:
                    glyph[HALL_LABEL_AT[1] + y, x + k] = True
    pad = np.pad(glyph, 1)
    at = lambda dy, dx: pad[1 + dy:17 + dy, 1 + dx:65 + dx]
    near = np.any([at(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)
    out = np.where(near, len(HALL_PINK) + 1, 0).astype(np.uint8)
    for y in range(7):
        line = HALL_LABEL_AT[1] + y
        out[line][glyph[line]] = HALL_LABEL_ROWS[y] + 1
    out[glyph & ~at(-1, 0) & ~at(0, -1)] = len(HALL_PINK)            # (lit corners, up-left)
    return out


def hall_sheet():
    """assets/stages/World3HallPortal.png (Unity's: 5 pictures of 22 x 64): [5, 64, 32] indices of HALL_PINK + 1."""
    import numpy as np
    from PIL import Image
    with Image.open(os.path.join(ROOT, "assets", "stages", "World3HallPortal.png")) as im:
        if im.size != (110, 64):
            raise BuildError("expected five 22x64 Hall portal pictures side by side")
        sheet = np.asarray(im.convert("RGBA"), dtype=np.int32)
    dist = ((sheet[:, :, None, :3] >> 3) - np.array(HALL_PINK)) ** 2
    idx = np.where(sheet[:, :, 3], 1 + dist.sum(axis=3).argmin(axis=2), 0).astype(np.uint8)
    return np.pad(np.stack(np.split(idx, 5, axis=1)), ((0, 0), (0, 0), (5, 5)))


def hall_beams():
    """The portals' shared frames (hall_sheet), the chosen stage's label and the Unity Hall selection sprites; the
    selected portal's ring is drawn into every frame of its foot."""
    import numpy as np
    from PIL import Image
    from .. import snesgfx
    ts = snesgfx.TileSet()
    row = 3
    # one palette for the portals, the ring over them and the label (BG3 uses the HUD palette; EXIT has the flame palette)
    pcols = [snesgfx.bgr555(c) for c in HALL_PINK + [HALL_DARK]]
    shaft = hall_sheet()
    nf = len(shaft)
    with Image.open(os.path.join(ROOT, "assets", "stages", "World3HallPortalCursor.png")) as im:
        rgba = np.asarray(im.convert("RGBA"))
    pring = np.zeros(rgba.shape[:2], dtype=np.uint8)
    for y, x in zip(*np.nonzero(rgba[:,:,3])):
        color = snesgfx.bgr555(tuple(int(v) >> 3 for v in rgba[y,x,:3]))
        if color not in pcols:
            pcols.append(color)
        pring[y,x] = pcols.index(color) + 1
    if len(pcols) > 15:
        raise BuildError(f"the Hall's portals and their ring have {len(pcols)} colors (15 at most)")
    pals = {row: pcols}
    sequences = {}
    colors = []
    def sprite(name):
        with Image.open(os.path.join(ROOT, "assets", "stages", name + ".png")) as im:
            rgba = np.asarray(im.convert("RGBA"))
        out = np.zeros(rgba.shape[:2], dtype=np.uint8)
        for y, x in zip(*np.nonzero(rgba[:,:,3])):
            color = snesgfx.bgr555(tuple(int(v) >> 3 for v in rgba[y,x,:3]))
            if color not in colors:
                colors.append(color)
            out[y,x] = colors.index(color) + 1
        return out

    ring = sprite("World3HallPortalCursor")
    label = sprite("Exit")
    corner = sprite("ExitCursorCorner")
    if len(colors) > 15:
        raise BuildError("Hall cursor and EXIT exceed one palette")
    pals[2] = colors
    def ui(cx, y, size=None, exit_label=False):
        img = np.zeros((208,256), dtype=np.uint8)
        if exit_label:
            img[176:192,116:156] = label
        if size:
            w, h = size
            for right in (False,True):
                for top in (False,True):
                    x = cx + (w//2-14 if right else -w//2)
                    v = y + (-h//2 if top else h//2-14)
                    patch = corner[::-1 if top else 1,::-1 if right else 1]
                    np.copyto(img[v:v+14,x:x+14], patch, where=patch != 0)
        elif not exit_label:
            img[y:y+14,cx-15:cx+16] = ring
        cells = []
        for r,c in sorted(set((int(v)//16,int(u)//16) for v,u in zip(*np.nonzero(img)))):
            words = []
            for dy,dx in ((0,0),(0,8),(8,0),(8,8)):
                v,u = r*16+dy,c*16+dx
                tile = img[v:v+8,u:u+8]
                tn,hf,vf = ts.add(tile)
                words.append((BEAM_TILE-1+tn) | 0x2800 | hf<<14 | vf<<15 if tile.any() else 0)
            cells.append((16*r+c-1,words))
        return cells

    # Align the six outer beams to whole metatiles. Their bottom row
    # can then be restored without touching a locked or adjacent beam.
    centers = ((32,128), (64,96), (96,64), (176,64), (208,96), (240,128), (136,64))
    def label_cells(img, cols):                 # (row 0, SB5 columns; BG1 over the field, palette 3)
        cells = []
        for c in cols:
            words = []
            for dy, dx in ((0,0),(0,8),(8,0),(8,8)):
                tile = img[dy:dy+8,16*c+dx:16*c+dx+8]
                tn,hf,vf = ts.add(tile)
                words.append((BEAM_TILE-1+tn) | 0x2000 | row<<10 | hf<<14 | vf<<15 if tile.any() else 0)
            cells.append((c, words))
        return cells
    badges = [label_cells(hall_label(n), (3,)) for n in range(1,9)]
    world = label_cells(hall_label(0), (0,1,2))     # (list 17: with every portal chosen, not with EXIT)
    chip_cursor = ui(136,104,(80,80))
    normal = dict(ui(136,184,exit_label=True))
    selected = ui(136,184,(64,32),True)
    exit_cells = [(cell,normal.get(cell,[0]*4)) for cell,_ in selected]
    static = ts.data()[32:]
    first = BEAM_TILE + len(static) // 32
    def cells_of(canvas, x0, y0, x1, y1):       # (animated cells: a tile = its pictures in every frame)
        cells = []
        for y in range(y0, y1, 16):
            for x in range(x0 // 16 * 16, x1, 16):
                words = []
                for dy, dx in ((0,0), (0,8), (8,0), (8,8)):
                    tiles = canvas[:,y+dy:y+dy+8,x+dx:x+dx+8]
                    if not tiles.any():
                        words.append(0)
                        continue
                    seq = tuple(snesgfx.encode_4bpp(t) for t in tiles)
                    tile = sequences.setdefault(seq, first + len(sequences))
                    words.append(tile | row << 10)
                cells.append((y+x//16-1, words))
        return cells
    per, cursors = [], []
    # Each beam owns its metatiles, even when the center unlocks.
    canvas = np.zeros((nf, 208, 256), dtype=np.uint8)
    for cx, bottom in centers:
        area = canvas[:,bottom-64:bottom,cx-16:cx+16]
        if area.any():
            raise BuildError("Hall portal sprites overlap")
        area[:] = shaft
        per.append(cells_of(canvas, cx-16, bottom-64, cx+16, bottom))
    for cx, bottom in centers:                  # its pad with the ring round it, never an empty replacement cell
        img = canvas.copy()
        part = img[:,bottom-15:bottom-1,cx-15:cx+16]
        np.copyto(part, np.broadcast_to(pring, part.shape), where=pring != 0)
        cursors.append(cells_of(img, cx-16, bottom-16, cx+16, bottom))
    cursors = [c+b for c,b in zip(cursors+[chip_cursor],badges)] + [selected, world]
    per.append(exit_cells)
    per.extend(cursors)
    print(f"world3: the Hall's portals = {len(sequences)} tiles x {nf} frames, {len(pcols)} colors, "
          f"BG1 tiles up to ${first + len(sequences) - 1:02X} of $7F")
    if first + len(sequences) > 0x80:
        raise BuildError("Hall portal tiles exceed BG1 space")
    frames = [b"".join(seq[k] for seq in sequences) for k in range(nf)]
    return static, pals, per, frames


# The Hall's chip (Unity's World3HallChipAssembly: 7 ChipPart_n, 42 x 42 over its middle, order -1 = the floor): the Hall's
# picture with every part is a one-shot animation (sb1_stages: its tiles in a block of their own); per tile of that
# block, its picture for each set of the parts it shows (2^parts touching it), written by asm/w3hall.asm when the parts
# shown change: a cleared stage's part shown, the one under the cursor (not cleared yet) blinking (0.27 s), the part of a
# first clear revealed after the reverse celebration (6 blinks, the item sound).
CHIP_DIR = os.path.join(ROOT, "assets", "stages", "hall3_chip")
CHIP_PIC = (115, 83)               # the parts' top left in the Hall's picture (tools/unity_hall3.py chip_at)
CHIP_PARTS = 7
HALL_CHIP_Y = 111                      # the chip's centre on the Hall's screen (x 128): its reverse celebration
CHIP_REC = 8                       # a tile: parts touching it, their numbers (4), its pictures (word), 0


def hall_chip(info):
    """(records, pictures) of the chip's block (slot order) and its first slot; offsets in records are from the blob."""
    import numpy as np
    from PIL import Image
    from ..snesgfx import encode_4bpp
    from . import sb1_stages as S
    if 0 not in info.get("anim_slots", {}):
        raise BuildError("world3: the Hall's chip has no tiles of its own (sb1_stages anim_groups)")
    grid, pals = info["grid"], info["pals"]
    base, allp = S._field("sb6_hall3"), S._field("sb6_hall3_chip")
    ox, oy = CHIP_PIC
    masks = []
    for n in range(1, CHIP_PARTS + 1):
        a = np.asarray(Image.open(os.path.join(CHIP_DIR, f"ChipPart_{n}.png")).convert("RGBA"))[..., 3] > 0
        m = np.zeros(base.shape, bool)
        m[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
        masks.append(m)
    pos = {}
    for i, q, n, hf, vf, p in info["anim_slots"][0]:
        for r in range(13):
            for c in range(16):
                if int(grid[r, c]) == i:
                    pos.setdefault(n, []).append((16 * (c + 1) + 8 * (q & 1), 16 * r + 8 * (q >> 1), hf, vf, p))
    lo, hi = min(pos), max(pos)
    if hi - lo + 1 != len(pos):
        raise BuildError("world3: the Hall's chip tiles are not one block")

    def flip(t, hf, vf):
        t = t[:, ::-1] if hf else t
        return t[::-1, :] if vf else t

    def pictures(x0, y0, hf, vf, p, parts):
        out = []
        for m in range(1 << len(parts)):
            t = base[y0:y0 + 8, x0:x0 + 8].copy()
            for j, k in enumerate(parts):
                if m >> j & 1:
                    sel = masks[k][y0:y0 + 8, x0:x0 + 8]
                    t[sel] = allp[y0:y0 + 8, x0:x0 + 8][sel]
            idx, _ = S._index(flip(t, hf, vf), pals[p])
            out.append(bytes(encode_4bpp(idx)))
        return out
    recs, pics = bytearray(), bytearray()
    for n in range(lo, hi + 1):
        x0, y0, hf, vf, p = next(v for v in pos[n] if not v[2] and not v[3]) if any(not v[2] and not v[3] for v in pos[n]) \
            else pos[n][0]
        parts = [k for k in range(CHIP_PARTS) if masks[k][y0:y0 + 8, x0:x0 + 8].any()]
        if len(parts) > 4:
            raise BuildError(f"world3: a Hall chip tile shows {len(parts)} parts (4 at most)")
        mine = pictures(x0, y0, hf, vf, p, parts)
        for x1, y1, hf1, vf1, p1 in pos[n]:
            parts1 = [k for k in range(CHIP_PARTS) if masks[k][y1:y1 + 8, x1:x1 + 8].any()]
            if parts1 != parts or pictures(x1, y1, hf1, vf1, p1, parts1) != mine:
                raise BuildError(f"world3: the Hall's chip tile slot {n} stands for two different tiles")
        recs += bytes([len(parts)] + parts + [0] * (4 - len(parts))) + len(pics).to_bytes(2, "little") + b"\0"
        pics += b"".join(mine)
    return recs, pics, lo


def hall_code(rb, info, anim_start):
    """asm/w3hall.asm (the Hall stage's choice and walk); info = sb1_stages' build of "sb6_hall3": its portals picture's
    metatiles per open portal's cells (assets/stages/sb6_hall3_portals.json, tools/unity_hall3.py)."""
    import json
    region = rb.regions[CODE_REGION]
    _, _, per, _ = hall_beams()
    words = []                     # the beams' cells as metatiles of their own ([$99] = BEAMS while drawn: w3hall beams)
    pofs, pcells = [], []
    restore = dict(pair for cells in per[:7] for pair in cells)
    for index, cells in enumerate(per):
        pofs.append(len(pcells))
        for cell, w in cells:
            pcells += [cell, len(words) // 4]
            words += w
            if index >= 8:
                words += restore.get(cell, [0]*4)
        pcells.append(0xFF)
    if len(pcells) > 255 or len(words) // 4 > 255:
        raise BuildError("world3: the Hall's portal cells list is over 255 bytes")
    blank = len(words) // 4
    words += [0, 0, 0, 0]
    beams = rb.alloc("free_d5", b"".join(w.to_bytes(2, "little") for w in words),
                     "World 3 Hall: its beams' cells (BG1 words, 4 per cell)")
    defs = {"ORG": f"${region.cursor:06X}", "HALL": f"${HALL:02X}", "NP": str(len(STAGES)),
            "STAGES": ",".join(f"${s:02X}" for s in STAGES), "LOCKED": f"${SYMS['w3_locked']:06X}",
            "CELLS": ",".join(f"${16 * r + c:02X}" for c, r in HALL_CELLS),
            "POFS": ",".join(f"${o:02X}" for o in pofs), "PCELLS": ",".join(f"${b:02X}" for b in pcells),
            "BEAMS": f"${beams:06X}", "BLANK": f"${blank:02X}", "ANIMSTART": f"${anim_start:06X}"}
    recs, pics, lo = hall_chip(info)
    ca = region.cursor
    blob = bytearray(recs + pics)
    for k in range(len(recs) // CHIP_REC):          # (pictures' offsets -> their addresses' low words)
        o = CHIP_REC * k + 5
        blob[o:o + 2] = ((ca + len(recs) + int.from_bytes(blob[o:o + 2], "little")) & 0xFFFF).to_bytes(2, "little")
    if rb.alloc(CODE_REGION, bytes(blob), "World 3 Hall: its chip's tiles per parts shown (world3.hall_chip)") != ca:
        raise BuildError("world3: the Hall's chip tiles moved")
    if (ca & 0xFFFF) + len(blob) > 0x10000:
        raise BuildError("world3: the Hall's chip tiles cross a bank")
    from . import w3celeb
    from . import portal_sfx       # (the chip's reveal sound: portal_sfx CHIME, SFX $62 on the Hall)
    defs["CHIMECMD"] = f"${portal_sfx.CMD:02X}"
    defs["FLSIZE"] = f"${len(info['anim'][0]['flames']):04X}"       # (the beams' tiles, sent by asm/stage_anim.asm)
    defs.update(ORG=f"${region.cursor:06X}", CHIPREC=f"${ca & 0xFFFF:04X}", CHIPBANK=f"${ca >> 16:02X}",
                NS=str(len(recs) // CHIP_REC), CHIPVRAM=f"${0x1000 + 16 * lo:04X}", NPARTS=str(CHIP_PARTS),
                CELEB=f"${w3celeb.SYMS['celeb_go']:06X}", CHIPY=str(HALL_CHIP_Y), PENDA=f"${PEND:06X}")
    print(f"world3: the Hall's chip = {len(recs) // CHIP_REC} tiles of their own, {len(pics) // 32} pictures")
    runs, syms = asar.assemble_into(rb.d, HALL_ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"w3hall.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(CODE_REGION, bytes(out[off(start):off(end)]), "World 3: the Hall's choice and walk (asm/w3hall.asm)")
    SYMS.update(syms)


def hall_record(rb, roots_of, mode_table, numbers):
    """The Hall's stage record: 3-1's set-up roots (music, palettes, its type 02 script for the Hall's field), the seats'
    spawn (op 21), no soft block (type 01 without SB5's 10 n), the Hall's op (FF 1A F6 15); no enemy, no door."""
    def p(a):
        return a.to_bytes(3, "little")
    rec, roots = roots_of(rb, FIRST)
    first = roots[0][1]
    ents = []
    for t, a in first:
        if t == 0x0E:               # (3-1's music request after the start jingle: the Hall asks for it at once, hall_task)
            continue
        if t == 0x02:
            a = rb.alloc("bulk", bytes([0x2A, 0xF8, 0x27, 0xF8, 0x0A, 0x2F, HALL_THEME, 0x00]),
                         "World 3 Hall: its field (set 4 palette / archive $F8, map $2F, theme $2F)")
        elif t == 0x01:
            src = bytes(rb.d[off(a):off(a) + 64])
            if src[0] != 0x10:
                raise BuildError("world3: 3-1's type 01 script does not start with SB5's 10 n")
            a = rb.alloc("bulk", bytes([0x10, 0x00]) + _script_tail(rb, a + 2), "World 3 Hall: type 01 (no soft block)")
        ents.append((t, a))
    r1 = rb.alloc("bulk", b"".join(bytes([t]) + p(a) for t, a in ents) + b"\x00", "World 3 Hall: set-up root")
    # 3-1's roots of other types than 04 (its music, ...), then one root per type 04 script (a root runs one per type)
    keep = [r for r, e in roots[1:] if all(t != 0x04 for t, _ in e) and any(t != 0x0D for t, _ in e)]
    spawn = rb.alloc("bulk", bytes([0x21, *HALL_SPAWN[0], *HALL_SPAWN[1], 0x00]), "World 3 Hall: P1 / P2 spawn")
    op = rb.alloc("bulk", bytes.fromhex("FF 1A F6 0F 00"), "World 3 Hall: its op 15 (hall_start)")
    r2 = rb.alloc("bulk", bytes([0x04]) + p(spawn) + b"\x00", "World 3 Hall: spawn root")
    r3 = rb.alloc("bulk", bytes([0x04]) + p(op) + b"\x00", "World 3 Hall: its op's root")
    new = rb.alloc("bulk", b"".join(p(r) for r in [r1, *keep, r2, r3]) + bytes(3), "World 3 Hall: stage record")
    old = bytes(rb.d[off(mode_table + 3 * (HALL - 1)):off(mode_table + 3 * (HALL - 1)) + 3])
    rb.patch(mode_table + 3 * (HALL - 1), old, p(new), f"stage ${HALL:02X} = the World 3 Hall")
    o = off(numbers + 2 * HALL)
    rb.patch(numbers + 2 * HALL, bytes(rb.d[o:o + 2]), (3000).to_bytes(2, "little"), "the World 3 Hall shows 3-00")


def _script_tail(rb, a):
    """A type 01 script's bytes from a (to its 00 end), op by op: only the ops 3-1's has (42 x y, FF A0 n 00)."""
    out = bytearray()
    while True:
        b = rb.d[off(a)]
        if b == 0x00:
            return bytes(out) + b"\x00"
        if b == 0x42:
            n = 3
        elif b == 0xFF and rb.d[off(a) + 1] == 0xA0:
            n = 4
        else:
            raise BuildError(f"world3: 3-1's type 01 script op {b:02X} not known here")
        out += rb.d[off(a):off(a) + n]
        a += n


STAGE_ASM = os.path.join(ROOT, "asm", "w3stage.asm")
CODE_REGION = "music_fe"         # World 3 stages' code and tables (bank $E4 is full; their code reads its data long)
WATER = {}                         # 3-1's water pictures in ROM (sb1_stages _anim_code): at, hold, vram, size, n
RAIN_HOOK = 0xC0F41D               # JSL in SB5's NMI after the OAM DMA, before its VRAM queue (cham_nmi's, ...): w3s_rain first
OPEN_K = 2                         # its animation of the room opened (sb1_stages anim_groups: water, cores, opened)


# The Bubble Chip's crash (Unity's World3GateOpenedSequenceController, Stage_3-1's values): 1 s after the cores, with the
# room opened, 6 pieces around the chip (radius 0.35 tile, centre 0.1 tile under the chip; the upper ones behind it,
# the left ones flipped), 1 s later they blink out (0.25 s, 0.04 s a step), the crash sound, 8 pieces thrown (1 s: 2 tiles
# away and a 4-tile arc; 1 s: 2 tiles more and 3 bounces from 1 tile down to 0), then blink out. A piece = Unity's
# BubbleCrash.png (11 x 10) in a 16 x 16 sprite of OBJ palette 0 (the bombs' palette $58: its blues 4 and 3).
CRASH_PNG = os.path.join(ROOT, "assets", "stages", "sb6_w3_bubble_crash.png")
CRASH_COLORS = {(255, 255, 255): 4, (97, 151, 195): 3}
CRASH_AT = (128, 86)               # the chip's centre + Unity's centre offset on 3-1's screen (scroll fixed at (-8, -20))
CRASH_RING, CRASH_N, CRASH_R = 6, 8, 0.35
CRASH_HOLD, CRASH_BLINK, CRASH_FLY, CRASH_BOUNCE = 60, 15, 60, 60
# per stage: the code's region, the pedestal's middle (door), ladder, the chip's centre on the screen, its animations' opened
# picture (anim_groups), its pictures without cores, cores
SECOND = 0x2C                      # 3-2
# kind: 0 = 3-1's copy (rain, wakes; the first), 1 = 3-2's (lava, heat, cart), 2 = 3-3 on (asm/w3gim.asm); heat: the field's
# lines scrolled by HDMA (3-2's heat, 3-3's turbulence); the copies chain in this order (each goes on to the one before)
SPECS = {0x2B: dict(name="3-1", region=CODE_REGION, ladder=LADDER, cores=CORES, nocore="sb6_3-1_nocore", open=OPEN_K, shift=(0, 0),
                    kind=0, door=DOOR),
         0x2C: dict(name="3-2", region="sb1_f3", ladder=LADDER32, cores=CORES32, nocore="sb6_3-2_nocore", open=3,
                    shift=(16 * (DOOR32[0] - DOOR[0]), 16 * (DOOR32[1] - DOOR[1])), kind=1, door=DOOR32, heat=True),
         **{st: dict(name=r["name"], region=reg, ladder=r["ladder"], cores=r["core_cells"], nocore=f"sb6_{r['name']}_nocore",
                     open=op, shift=(16 * (r["door"][0] - DOOR[0]), 16 * (r["door"][1] - DOOR[1])), kind=2, door=r["door"],
                     heat=r.get("heat", False))
            for (st, r), reg, op in zip(ROOM3.items(), ("sb1_f4", "title_fc", "wmap_f5", "music_fd"), (2, 3, 1, 2))}}
PAD_HOOK = 0xC00B54                # JSL after the pad reader (poyo, Louies, achievements chain there too)
PADS = {}                          # its old target; the last copy's gim_pads (asm/w3gim.asm, chained)
FIRST_SYMS = {}                    # 3-1's copy of the code
PREV_SYMS = {}                     # the copy before the one being made (its entries are the next copy's !P*)
CRASH_TOP = 24                     # the HUD's last line + 1: a piece's top above it is hidden (asm/w3stage.asm, at run time)


_CRASH_AT = {}                     # (its bytes -> its address: the same for every stage)


def crash_data(at=CRASH_AT):
    """[tiles (TL TR | BL BR), ring (dx dy attr) x 6, thrown frames: (dx dy) x 8 a frame then (attr x 8), visible
    bits a frame (ring blink, thrown blink)]; the counts as defines."""
    import math
    from PIL import Image
    from ..snesgfx import encode_4bpp
    im = Image.open(CRASH_PNG).convert("RGBA")
    pix = [[0] * 16 for _ in range(16)]
    ox, oy = (16 - im.width) // 2, (16 - im.height) // 2
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = im.getpixel((x, y))
            if a:
                pix[oy + y][ox + x] = CRASH_COLORS[(r, g, b)]
    tile = lambda tx, ty: encode_4bpp([row[8 * tx:8 * tx + 8] for row in pix[8 * ty:8 * ty + 8]])
    out = bytearray(tile(0, 0) + tile(1, 0) + tile(0, 1) + tile(1, 1))
    s8 = lambda v: int(round(v)) & 0xFF
    for i in range(CRASH_RING):
        a = 2 * math.pi * i / CRASH_RING
        c, s = math.cos(a), math.sin(a)
        attr = (0x20 if s > 0.001 else 0x30) | (0x40 if c < -0.001 else 0)
        out += bytes([s8(16 * CRASH_R * c), s8(-16 * CRASH_R * s), attr])
    dirs = [(math.cos(2 * math.pi * i / CRASH_N), math.sin(2 * math.pi * i / CRASH_N)) for i in range(CRASH_N)]
    frames = []
    for f in range(CRASH_FLY + CRASH_BOUNCE + CRASH_BLINK):
        row = bytearray()
        for dx, dy in dirs:
            if f < CRASH_FLY:
                t = (f + 1) / CRASH_FLY
                px, py = dx * 32 * t, dy * 32 * t + math.sin(t * math.pi) * 64
            elif f < CRASH_FLY + CRASH_BOUNCE:
                t = (f - CRASH_FLY + 1) / CRASH_BOUNCE
                h = max(0.0, math.sin(t * math.pi * 3)) * 16 * (1 - t)
                px, py = dx * 32 * (1 + t), dy * 32 * (1 + t) + h
            else:
                px, py = dx * 64, dy * 64
            row += bytes([s8(px), s8(-py)])     # (over the HUD, top < CRASH_TOP: hidden by asm/w3stage.asm)
        frames.append(row)
    for fr in frames:
        out += fr
    out += bytes(0x30 | (0x40 if dx < -0.001 else 0) for dx, _ in dirs)
    blink = bytes(int((k / 60) / 0.04) % 2 == 0 for k in range(CRASH_BLINK))
    out += blink
    defs = {"CRHOLD": str(CRASH_HOLD), "CRBLINK": str(CRASH_BLINK), "CRFRAMES": str(len(frames)),
            "CRX": str(at[0]), "CRY": str(at[1]), "CRRING": str(CRASH_RING), "CRN": str(CRASH_N)}
    return bytes(out), defs


# A core destroyed: an enemy's death (the owner's call, 2026-12-11: no OBJ page or colors of its own): SB5's enemy death
# puff (type 0 animation 6, as features/bombs.py leaves it: its tiles are in the static bomb sheet, OBJ palette 0) drawn
# by asm/w3stage.asm in OAM slots 120-123 (2 a core) and SB1's enemy death sound (game_sfx.CMD_ENEMY).
PUFF_REC = 10                      # a frame: last frame shown, size bits, 2 pieces (dx, dy, tile, attr)
PUFF_UP = 4                        # pixels over an enemy's spot (the core is 24 high)
CHIP_Y = 84                        # the chip's centre on 3-1's screen (x 128): the celebration's (crash_data's centre - 1.6)
PEND = 0x7FFDEF                    # $80 + part: the World 3 stage being played was not cleared when it started (its
                                   # exit's celebration; the Hall shows that part's reveal once it is)
OBJ_X, OBJ_Y = 16, 28               # an object (bomber, cart, flame) on a cell there: 16 c + 16, 16 r + 28
CELL_X, CELL_Y = 8, 20             # a cell's top left on 3-1's screen: 16 c + 8, 16 r + 20 (scroll fixed at (-8, -20))


def puff_data(d):
    """(records, frames shown) of SB5's enemy death puff from the built ROM `d` (type 0 animation bombs.DEATH_ANIM):
    per mapping shown, PUFF_REC bytes: its last frame, size bits (piece 0 big: 2, piece 1 big: 8, $80: piece 1 off),
    then each piece's dx, dy (from the cell's top left + (8, 9)), tile low byte and OAM attribute."""
    from . import bombs
    w = lambda a: d[a & 0x3FFFFF] | d[(a & 0x3FFFFF) + 1] << 8
    o = (bombs.ANIMS & 0xFF0000 | w(bombs.ANIMS + 2 * (bombs.DEATH_ANIM - 1))) & 0x3FFFFF
    out, t = bytearray(), 0
    while d[o] and d[o + 1] and d[o] != 0xFF:
        m, f = d[o], d[o + 1]
        o += 2
        t += f
        mo = (bombs.MAPS & 0xFF0000 | w(bombs.MAPS + 2 * (m - 1))) & 0x3FFFFF
        n = d[mo]
        if not 1 <= n <= 2:
            raise BuildError(f"world3: the death puff's mapping {m} has {n} pieces (2 at most)")
        rec, size = bytearray([t, 0]), 0
        for k in range(2):
            if k < n:
                x, y, tile, attr = struct.unpack_from("<hhHB", d, mo + 1 + 7 * k)
                tile += 0xE0
                size |= (attr & 1) << (2 * k + 1)
                rec += bytes([x & 0xFF, (y - PUFF_UP) & 0xFF, tile & 0xFF, attr & 0xFE | tile >> 8])
            else:
                size |= 0x80
                rec += bytes(4)
        rec[1] = size
        out += rec
    if not out or t > 0xFF:
        raise BuildError("world3: SB5's enemy death puff is not as expected")
    return bytes(out), t


# 3-2's heat (SB6 Unity's StageHeatHaze: the picture's lines moved sideways by 11 sines over its height, 3.06 rad a second, the
# clock going on in the pause): the field's two BGs -1 / 0 / 1 pixel per line by HDMA, 20 tables of a 20-line wave (a line down
# every 6 frames: Unity's 2 s a period); under HEAT_TOP lines: the HUD and SB5's line IRQs (0, 21, 23)
HEAT_PERIOD, HEAT_STEP, HEAT_TOP, HEAT_HOFS = 20, 6, 26, -8


def heat_tables(amp=1.2, period=None):
    import math
    period = period or HEAT_PERIOD
    wave = [round(amp * math.sin(2 * math.pi * l / period)) for l in range(period)]
    out = []
    for k in range(period):
        t = bytearray([HEAT_TOP, HEAT_HOFS & 0xFF, HEAT_HOFS >> 8 & 3])
        line = HEAT_TOP
        while line < 224:
            v, n = wave[(line - k) % period], 1
            while line + n < 224 and wave[(line + n - k) % period] == v:
                n += 1
            t += bytes([n, HEAT_HOFS + v & 0xFF, HEAT_HOFS + v >> 8 & 3])
            line += n
        out.append(t + b"\0")
    size = max(len(t) for t in out)
    return b"".join(bytes(t) + bytes(size - len(t)) for t in out), size


# SB5's mine cart (mode $2C's: object type 3, set 4 archive $30, a 32-color palette) on Unity's Stage_3-2 room 1 route
# (BattleMode9MinecartController's room 1 shuttle): A (12, 7) .. (13, 12), out of the bottom, (13, 0) .. (1, 1) .. (4, 11), over the
# lava to (9, 11), B (10, 11) and back
def rails32():
    """[cell, ways (1 right, 2 down, 4 left, 8 up)] of $1BB2."""
    path = [(12, 7), (11, 7), (11, 8), (11, 9), (12, 9), (13, 9), (13, 10), (13, 11), (13, 12), None, (13, 0), (13, 1)]
    path += [(c, 1) for c in range(12, 0, -1)] + [(1, r) for r in range(2, 12)] + [(c, 11) for c in range(2, 11)]
    way = {(1, 0): (1, 4), (-1, 0): (4, 1), (0, 1): (2, 8), (0, -1): (8, 2)}
    out = {}
    for a, b in zip(path, path[1:]):
        if a and b:
            w, back = way[(b[0] - a[0], b[1] - a[1])]
            out[a] = out.get(a, 0) | w
            out[b] = out.get(b, 0) | back
    out[(13, 12)] |= 2
    out[(13, 0)] |= 8
    return out


JUMP_FROM, JUMP_FRAMES, JUMP_HIGH = (4, 11), 40, 32


def heat_defs(rb, spec, stage):
    """A stage's lines scrolled by HDMA (asm/w3stage.asm !HEAT): 3-2's heat tables, or the stage's own wave (spec["heat"]:
    amplitude, period, step)."""
    h = spec["heat"] if isinstance(spec["heat"], dict) else {}
    tab, size = heat_tables(h.get("amp", 1.2), h.get("period", HEAT_PERIOD))
    from . import unpack
    at = unpack.stage_put(stage, tab, f"World 3: {spec['name']}'s waving lines: HDMA tables of BG scroll (world3.heat_tables)")
    if (at & 0xFFFF) + len(tab) > 0x10000:
        raise BuildError("world3: the heat's tables cross a bank")
    return {"HBANK": f"${at >> 16:02X}", "HTAB": f"${at & 0xFFFF:04X}", "HLEN": str(size),
            "HN": str(h.get("period", HEAT_PERIOD)), "HSTEP": str(h.get("step", HEAT_STEP))}


def lava_defs(rb):
    """3-2's own defines (asm/w3stage.asm !S32)."""
    from . import portal_sfx, sb1_enemies as E
    tab, size = heat_tables()
    from . import unpack
    at = unpack.stage_put(SECOND, tab, "World 3: 3-2's heat: 20 HDMA tables of BG scroll (world3.heat_tables)")
    if (at & 0xFFFF) + len(tab) > 0x10000:
        raise BuildError("world3: the heat's tables cross a bank")
    jump = [round(4 * JUMP_HIGH * t * (1 - t)) for t in (k / JUMP_FRAMES for k in range(JUMP_FRAMES + 1))]
    two = [v for v in jump for _ in (0, 1)][:2 * JUMP_FRAMES + 1]        # (by pixel: 2 a frame)
    return {"HBANK": f"${at >> 16:02X}", "HTAB": f"${at & 0xFFFF:04X}", "HLEN": str(size), "HN": str(HEAT_PERIOD),
            "HSTEP": str(HEAT_STEP), "CARTARC": f"${E.W32A_ARC:02X}", "CARTPAL": f"${E.W32G_PAL:02X}",
            "ROLLT": str(portal_sfx.ROLL_FRAMES), "CARTANIM": f"${E.SYMS['cart_anim']:02X}", "WRAPX": str(16 * WRAP32[0][0] + OBJ_X), "ROW0": str(OBJ_Y),
            "JUMPX": str(16 * JUMP_FROM[0] + OBJ_X), "JUMPY": str(16 * JUMP_FROM[1] + OBJ_Y),
            "JUMPT": ",".join(str(v) for v in two),
            "RAILS": ",".join(f"${16 * r + c:02X},${w:02X}" for (c, r), w in sorted(rails32().items())),
            "GREOAM": f"${E.SYMS['grein_oam']:06X}", "GREOFF": f"${E.SYMS['grein_off']:06X}",
            "LEAPN": str(LEAP_FRAMES), "LEAPT": leap_table()}


# the volcanoes' flame leaps: Unity's Stage32VulcanFlameLeap (source, destination); an arc 3.5 cells high in 1.5 - 0.3 s, 10 pictures a
# second (0 1 2 1)
LEAP32, LEAP_FRAMES, LEAP_HIGH = [((4, 8), (6, 6)), ((12, 6), (12, 8))], 72, 56


def leap_table():
    """[x, y, tile, flips | size bit] per way (2 a leap) and frame, 256 entries a way, of a flame (asm/w3stage.asm leap_oam): a file."""
    from . import sb1_enemies as E
    pics = []
    for m in E.SYMS["leap_maps"]:
        if m[0] != 1:
            raise BuildError("world3: a leap's flame is not one sprite")
        pics.append(struct.unpack_from("<hhHB", m, 1))
    out = bytearray(4 * 4 * 256)
    for n, (a, b) in enumerate(LEAP32):
        for back in (0, 1):
            for f in range(LEAP_FRAMES):
                t = f / LEAP_FRAMES
                t = 1 - t if back else t
                dx, dy, vt, at = pics[(0, 1, 2, 1)[f // 6 % 4]]
                x = round(16 * (a[0] + (b[0] - a[0]) * t)) + OBJ_X + dx
                y = round(16 * (a[1] + (b[1] - a[1]) * t) - 4 * LEAP_HIGH * t * (1 - t)) + OBJ_Y + dy
                o = 4 * (256 * (2 * n + back) + f)
                out[o:o + 4] = bytes([x, y, vt, at & 0xC1])
    path = os.path.join(ROOT, "build", "w3_leaps.bin")
    with open(path, "wb") as fh:
        fh.write(out)
    return os.path.abspath(path).replace("\\", "/")



def lava_kinds(rb):
    """3-2's object kind (world1's w1_kind): SB5's $0C (a flame leaping between volcanoes) is drawn from set 4 archive $30 with a
    palette of 32 colors: here Unity's flame in Grein's sheet and colors."""
    from . import sb1_enemies as E
    out = {}
    for name, k, old, new, what in (
            ("LEAPKIND", 0x0C, "2004c02e30232d0088d7", bytes([0x20, 8, 0x38, E.W32G_PAL, E.W32A_ARC, 0x27, E.SYMS["leap_anim"]]),
             "a volcano's flame leap"),):
        o = 0xC0CDE0 + 10 * (k - 1)
        src = bytes(rb.d[off(o):off(o) + 10])
        if src != bytes.fromhex(old):
            raise BuildError(f"world3: object kind ${k:02X} is not SB5's")
        out[name] = f"${rb.alloc('c0_hi', new + src[7:], f'World 3: 3-2: {what}, its object kind') & 0xFFFF:04X}"
    return out


def exit_kind(rb, gate, pal, arc, name="3-2"):
    """3-1's / 3-2's exit portal, never drawn: 2-1's gate's kind ($C0:`gate`) with the enemies' tiles and colors (the portal's own take
    OBJ pages and a palette slot the stage has not: the Louies' colors, a retry every frame)."""
    o = off(0xC00000 | gate)
    old = bytes(rb.d[o:o + 10])
    if old[:6] != bytes.fromhex("4807f8010126"):
        raise BuildError("world3: 2-1's gate is not portal.py's")
    k = rb.alloc(["c0_pad", "c0_hi"], old[:1] + bytes([8, 0x38, pal, arc]) + old[5:], f"World 3: {name}: the exit portal (not drawn), its object kind")
    return f"${k & 0xFFFF:04X}"


def exit_defs(rb, gate):
    """world1.asm's per World 3 stage tables: the pedestal's middle (W3DOORS: x, y) and the never drawn exit portal's kind word
    (W3EXITS) in tiles and colors the stage's enemies have loaded (exit_kind; ROOM3 "exit": (palette, archive))."""
    from . import sb1_enemies as E
    kinds = {}
    if gate is not None:
        kinds[0x2B] = exit_kind(rb, gate, E.W31S_PAL, E.W31_ARC, "3-1")
        kinds[0x2C] = exit_kind(rb, gate, E.W32_PAL, E.W32A_ARC)
        for st, r in ROOM3.items():
            pal, arc = r.get("exit", (E.W31S_PAL, E.W31_ARC))
            if st in E.LOCAL and "exit" not in r:    # (its own enemies' first sheet: loaded all along; another one would be loaded again
                arc, pal = E.KINDS[E.LOCAL[st][0]]["use"]    # and again, decompressed each time: 3-3 at 32 fps)
            kinds[st] = exit_kind(rb, gate, pal, arc, r["name"]) if (pal, arc) != (E.W31S_PAL, E.W31_ARC) else kinds[0x2B]
    doors = [SPECS.get(st, SPECS[FIRST])["door"] for st in STAGES]
    return {"W3EXITS": ",".join(kinds.get(st, kinds.get(FIRST, "$0000")) for st in STAGES) if kinds else "0",
            "W3DOORS": ",".join(f"${x:02X},${y:02X}" for x, y in doors)}


def cart_code(rb):
    """Hooks of 3-2's mine cart and heat (asm/w3stage.asm); its starts."""
    rb.patch(SPAWN32_AT, bytes.fromhex("21 01 01 0D 01"), bytes([0x21, *SPAWN32[0], *SPAWN32[1]]), "3-2: P1 / P2 start")
    def jsl(a):
        return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16])
    cs = SPECS[SECOND]["syms"]
    rb.patch(0xC55F35, bytes.fromhex("A9 30 22 03 1F C0"), jsl(cs["cart_obj"]) + bytes([0x80, 0x40]),
             "mine cart: its tiles / colors / animations (3-2's own: asm/w3stage.asm cart_obj; else SB5's)")
    rb.patch(0xC55F13, bytes.fromhex("C9 90 F0 36"), bytes.fromhex("C9 74 F0 1E"), "mine cart: the arenas' (mode $74) as 3-2's (SB5's Battle stage 8 is out)")
    rb.patch(0xC55F7C, bytes.fromhex("AD 2F 10 C9 2C"), jsl(cs["cart_go"]) + b"\x60", "mine cart: a ride starts (asm/w3stage.asm cart_go)")
    rb.patch(0xC56010, bytes.fromhex("AD 2F 10 C9 2C"), jsl(cs["cart_end"]) + b"\x60", "mine cart: a ride is over (asm/w3stage.asm cart_end)")
    rb.patch(0xC55DB8, bytes.fromhex("BD AF 0C 9D 4F 0D"), jsl(cs["cart_tick"]) + b"\xEA\xEA",
             "mine cart, each frame of a ride: 3-2's way round the screen and lava jump (asm/w3stage.asm cart_tick)")
    rb.patch(0xC44289, bytes.fromhex("DA BD 2A 18 85"), jsl(cs["cart_hits"]) + b"\x60",
             "mine cart: who its rider hits, every other frame on 3-2 (asm/w3stage.asm cart_hits)")
    rb.patch(0xC55FE3, bytes.fromhex("A9 02 EB A9 59 22 ED 0C C0"), jsl(cs["cart_roll"]) + bytes([0xEA] * 5),
             "mine cart's rolling sound: cart_tick's on 3-2 (asm/w3stage.asm cart_roll)")
    rb.patch(0xC44219, bytes.fromhex("8A 22 52 43 C0 A9 00 9D 5A 14"), jsl(cs["cart_burn"]) + bytes([0xB0, 0x20]) + bytes([0xEA] * 4),
             "mine cart over a soft block: on 3-2 it burns as in a blast (asm/w3stage.asm cart_burn)")


def toad_defs():
    """3-1's jumping Frog's shadow (asm/w3stage.asm toad_oam): an 8 x 8 sprite and the same mirrored, on the ground."""
    from . import sb1_enemies as E
    m = E.SYMS["shadow_map"]
    dx, dy, vt, at = struct.unpack_from("<hhHB", m, 1)
    if m[0] != 2 or at & 0xC1 or struct.unpack_from("<hhHB", m, 8) != (dx + 8, dy, vt, at | 0x40):
        raise BuildError("world3: the Frog's shadow is not an 8 x 8 sprite and its mirror")
    return {"TOADT": f"${E.KINDS['toad']['type']:02X}", "SHX": str(OBJ_X + dx), "SHY": str(OBJ_Y + dy), "SHTILE": f"${vt:04X}"}


def stage_code(rb, info, stage=None):
    """asm/w3stage.asm for a World 3 stage (3-1, then 3-2): its cores' cells, their ids once gone, the cells whose roof changes
    when it opens."""
    from . import w3celeb
    stage = FIRST if stage is None else stage
    spec = SPECS[stage]
    kind = spec["kind"]
    second = stage != FIRST         # (a copy chained to the one before)
    last = stage == list(SPECS)[-1]
    nm, region_name = spec["name"], spec["region"]
    if not second:
        w3celeb.code(rb, region_name)  # (the celebration: the stages' exits and the Hall's chip call it)
    gone = info["variants"][spec["nocore"]]
    cell = lambda xy: 16 * xy[1] + xy[0]
    defs = {"ORG": f"${rb.regions[region_name].cursor:06X}", "STAGE": f"${stage:02X}", "PKIND": "$7FFB14",
            "KIND": str(kind), "CHAIN": str(int(second)), "LAST": str(int(last)), "OPENK": str(spec["open"]), "HEAT": str(int(bool(spec.get("heat")))), "WX": "0", "IGLU": "0", "ELEC": "0",
            "PHEAT": f"${PREV_SYMS['w3s_heat']:06X}" if "w3s_heat" in PREV_SYMS else "0",
            # the roof (sb1_stages roof_bg1: BG1 metatiles of the roof's own pixels): drawn when the map is in, the cells
            # that change when the room opens, per cell its metatile before / after and whether it is under a thick roof
            "ROOF": ",".join(f"${cell(xy):02X},${i:02X}" for xy, i in sorted(info["roof"].items())) or "$FF",
            "AFTER": ",".join(f"${cell(xy):02X},${i:02X}" for xy, i in sorted(info["roof_after"].items())) or "$FF",
            "LADDER": ",".join(f"${cell(xy):02X}" for xy in spec["ladder"]), "CELEB": f"${w3celeb.SYMS['celeb_go']:06X}",
            "CHIPX": str(128 + spec["shift"][0]), "CHIPY": str(CHIP_Y + spec["shift"][1]), "PENDA": f"${PEND:06X}"}
    crash, cdefs = crash_data((CRASH_AT[0] + spec["shift"][0], CRASH_AT[1] + spec["shift"][1]))
    ca = _CRASH_AT.get(crash) or rb.alloc(region_name, crash, "World 3: the Bubble Chip crash: piece tiles, ring, thrown paths "
                                                        "(world3.crash_data, stored once)")
    _CRASH_AT[crash] = ca
    if (ca & 0xFFFF) + len(crash) > 0x10000:
        raise BuildError("world3: the crash data crosses a bank")
    defs.update(cdefs, CRBANK=f"${ca >> 16:02X}", CRTILES=f"${ca & 0xFFFF:04X}", CRRINGT=f"${(ca + 128) & 0xFFFF:04X}",
                CRPATH=f"${(ca + 128 + 3 * CRASH_RING) & 0xFFFF:04X}")
    defs["CRATTR"] = f"${(ca + 128 + 3 * CRASH_RING + 2 * CRASH_N * (CRASH_FLY + CRASH_BOUNCE + CRASH_BLINK)) & 0xFFFF:04X}"
    defs["CRBLINKT"] = f"${(ca + 128 + 3 * CRASH_RING + 2 * CRASH_N * (CRASH_FLY + CRASH_BOUNCE + CRASH_BLINK) + CRASH_N) & 0xFFFF:04X}"
    import math
    fl = info["ext"]["float"]       # the Bubble Chip's bob (sb1_stages roof_float, asm/w3stage.asm w3s_bob)
    nstr = len(b"".join(fl["streams"]))     # (then zeros: the chip gone once a seat is on the exit, w3s_seq)
    streams = b"".join(fl["streams"]) + bytes(2 * fl["rows"] + 16 * fl["h"])
    from . import unpack
    fa = unpack.stage_put(stage, streams, f"World 3: {nm}'s Bubble Chip, its BG1 tiles' pictures (with / without the bubble, "
                                        "gone)")
    if (fa & 0xFFFF) + len(streams) > 0x10000:
        raise BuildError("world3: the Bubble Chip's pictures cross a bank")
    col = 4 * fl["rows"]
    bob = [round(2 * math.sin(2 * math.pi * k / 96)) + fl["pad"] for k in range(96)]
    defs.update(FBANK=f"${fa >> 16:02X}", FSTATE=str(len(fl["streams"][0])), FROWB=str(2 * fl["rows"]), FW=str(fl["w"]),
                FH=str(fl["h"]), VCOLS=",".join(f"${16 * (fl['tile'] + fl['h'] * x):04X}" for x in range(fl["w"])),
                SCOLS=",".join(f"${(fa + col * x) & 0xFFFF:04X}" for x in range(fl["w"])),
                BOBT=",".join(str(v) for v in bob), FZERO=f"${(fa + nstr) & 0xFFFF:04X}")
    from . import game_sfx
    puff, pn = puff_data(rb.d)
    if not second:
        SYMS["puff"] = rb.alloc(region_name, puff, "World 3: the cores' death = SB5's enemy death puff, its frames "
                                                   "(world3.puff_data)")
    pa = SYMS["puff"]
    from . import sb1_enemies as E
    defs.update(W3FX=f"${E.SYMS['w3_fx']:06X}")
    defs.update(PUFF=f"${pa:06X}", PUFFN=str(pn), CMDENEMY=f"${game_sfx.CMD_ENEMY:02X}")
    from . import w3rain
    nmi = bytes(rb.d[off(RAIN_HOOK):off(RAIN_HOOK) + 4])          # (chained: whatever the NMI calls there now)
    if nmi[0] != 0x22:
        raise BuildError(f"world3: no JSL at the rain's NMI hook ({nmi.hex()})")
    if second:                      # (the copy before, on every other stage; what it calls after it, on this one)
        defs.update({d: f"${PREV_SYMS[s]:06X}" for d, s in (
            ("PSTART", "w3s_start"), ("POPEN", "w3s_open"), ("PNONE", "w3s_none"), ("PDENSE", "w3s_dense"),
            ("PFLAME", "w3s_flame"), ("POAM", "w3s_oam"), ("PRAIN", "w3s_rain"), ("PRAINP", "w3s_rainp"))})
        defs.update(RNEXT=f"${FIRST_SYMS['rnext']:06X}")
        if kind == 1:
            defs.update(lava_defs(rb))
        elif spec.get("heat"):
            defs.update(heat_defs(rb, spec, stage))
    else:
        from . import w3water
        cells = [cell(xy) for xy in LADDER]
        wakes = w3water.code(rb, region_name, cells)
        defs.update({k: f"${w3water.SYMS[s]:06X}" for k, s in (("WRESET", "w3w_reset"), ("WTICK", "w3w_tick"),
                                                               ("WOFF", "w3w_off"), ("WNMI", "w3w_nmi"))})
        FIRST_SYMS["rnext"] = int.from_bytes(nmi[1:], "little")
        defs.update(w3rain.apply(rb), **wakes, **toad_defs(), RNEXT=f"${FIRST_SYMS['rnext']:06X}")
    wt, parts = WATER.get(stage), 4     # a picture goes in `parts` pieces, one a frame from its first
    if not wt or (wt["hold"] != 8 and kind == 0) or wt["hold"] < parts or wt["size"] % 32:
        raise BuildError(f"world3: {nm}'s water animation is not as w3stage.asm's `sea` / `lava` needs it ({wt})")
    defs.update(LHOLD=str(wt["hold"]), LPICS=str(wt["n"]))
    tl = wt["size"] // 32
    cut = [32 * (tl * k // parts) for k in range(parts + 1)]
    words = lambda vs: ",".join(f"${v:04X}" for v in vs)
    defs.update(WBANK=f"${wt['at'] >> 16:02X}", WPASS=str(wt["hold"] * wt["n"]),
                WSRC=words((wt["at"] & 0xFFFF) + wt["size"] * p + c for p in range(wt["n"]) for c in cut[:-1]),
                WVR=words(wt["vram"] + c // 2 for c in cut[:-1]), WSZ=words(b - a for a, b in zip(cut, cut[1:])))
    defs["ORG"] = f"${rb.regions[region_name].cursor:06X}"
    if 2 * len(info["roof"]) > 0xFF:
        raise BuildError("world3: a roof list is over 255 bytes (w3s_seq: ldx.b #after-roof)")
    rmap, rmap2, dense = [0] * 208, [0] * 208, [0] * 208
    for (c, r), i in info["roof"].items():
        rmap[16 * r + c] = rmap2[16 * r + c] = i
    for (c, r), i in info["roof_after"].items():
        rmap2[16 * r + c] = i
    # (dense = 0: 3-1's flames are on the BG2 field under the BG1 roof (w3s_task), the roof's pixels cover them as they cover
    # the sprites, so no flame cell keeps roof words: w3s_dense / w3s_flame do nothing there)
    if kind:                        # (3-2's flames are on BG1 itself: the chip's quadrants stay)
        for key, up in (("roof_quads", 0), ("roof_quads2", 4)):
            for (c, r), q in info[key].items():
                dense[16 * r + c] |= q << up
    if max(rmap + rmap2) > 0xFF:
        raise BuildError("world3: a roof metatile id over $FF")
    defs.update(ROOFMAP=",".join(f"${v:02X}" for v in rmap), ROOFMAP2=",".join(f"${v:02X}" for v in rmap2),
                QUADS=",".join(f"${v:02X}" for v in dense))
    grid = info["grid"]
    for k, (c, t) in enumerate(spec["cores"]):
        if c not in gone:
            raise BuildError(f"world3: {nm}'s nocore picture leaves core cell {c} as it is")
        defs.update({f"D{k}X": str(16 * c[0] + CELL_X + 8), f"D{k}Y": str(16 * c[1] + CELL_Y + 9)})
        defs.update({f"C{k}": f"${cell(c):02X}", f"C{k}T": f"${cell(t):02X}", f"W{k}": f"${gone[c]:02X}",
                     f"W{k}T": f"${gone.get(t, int(grid[t[1], t[0]])):02X}"})     # (the cell above: under the leaves)
    r3 = ROOM3.get(stage, {})
    if kind == 2:
        defs.update(gim_defs(stage), **iglu_defs(rb, stage, info), **elec_defs(rb, stage))
        if r3.get("weather"):
            from . import w3weather
            defs.update(w3weather.defs(rb, r3["weather"], stage))
        defs.update(PPADS=f"${PADS['prev']:06X}" if "prev" in PADS else "0")
    if "spawn" in r3:               # P1 / P2's starts (SB5's 21 x1 y1 x2 y2; P3 / P4: the lower corners, asm/coop_e4.asm)
        rb.patch(r3["spawn_at"], bytes.fromhex("21 01 01 0D 01"), bytes([0x21, *r3["spawn"][0], *r3["spawn"][1]]),
                 f"{nm}: P1 / P2 start")
    region = rb.regions[region_name]
    defs["ORG"] = f"${region.cursor:06X}"      # (after the data above: the weather's may share the bank)
    runs, syms = asar.assemble_into(rb.d, STAGE_ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"w3stage.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(region_name, bytes(out[off(start):off(end)]), f"World 3: {nm}'s cores and opening (asm/w3stage.asm)")
    SYMS.update(syms)
    SPECS[stage]["syms"] = syms
    print(f"world3: {nm}'s copy at ${start:06X}-${end:06X}" + (f", gim_pads ${syms['gim_pads']:06X}" if "gim_pads" in syms else ""))
    if "gim_pads" in syms:
        PADS["prev"] = syms["gim_pads"]
        PADS.setdefault("old", []).append(syms["gim_old"])
    if not second:
        FIRST_SYMS.update(syms)
    if "w3s_heat" in PREV_SYMS and "w3s_heat" not in syms:
        raise BuildError("world3: a copy without w3s_heat after one with it")
    PREV_SYMS.clear()
    PREV_SYMS.update(syms)
    if not last:
        return syms                 # (the hooks: once the last copy is there)

    def jsl(a):
        return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16])
    # a flame gone from a cell (flames on their own layer): SB5's metatile 0 -> 3-1's roof there (w3s_none)
    rb.patch(0xC51F68, bytes.fromhex("A9 00 EB A9 00 80 06"), jsl(syms["w3s_none"]) + bytes.fromhex("80 07 EA"),
             "flames: a cell's flame gone -> its roof metatile on 3-1 (asm/w3stage.asm w3s_none), else SB5's 0")
    from . import explosions
    rb.patch(explosions.SKIP_JSL, bytes.fromhex("22 A3 42 C0"), jsl(syms["w3s_dense"]),
             "explosions: no flame drawn in a cell all under 3-1's roof (asm/w3stage.asm w3s_dense)")
    rb.patch(0xC51F77, bytes.fromhex("22 0A 42 C0"), jsl(syms["w3s_flame"]),
             "explosions: a flame cell's quadrants under 3-1's roof keep the roof (asm/w3stage.asm w3s_flame)")
    rb.patch(RAIN_HOOK, nmi, jsl(syms["w3s_rain"]), "NMI: 3-1's rain (asm/w3stage.asm w3s_rain), then the poses' DMA")
    rb.patch(0xC0F438, bytes.fromhex("AD EA 0A 8D 0C 42"), jsl(syms["w3s_heat"]) + b"\xEA\xEA",
             "NMI, HDMA enable: 3-2's heat / 3-3's turbulence with it (asm/w3stage.asm w3s_heat)")
    return syms


def pad_hook(rb):
    """After every other hook of the pad reader ($C0:0B54): the World 3 copies' gim_pads first (asm/w3gim.asm), each going on to
    what was there (gim_old's JML)."""
    if "prev" not in PADS:
        return
    cur = bytes(rb.d[off(PAD_HOOK):off(PAD_HOOK) + 4])
    if cur[0] != 0x22:
        raise BuildError(f"world3: no JSL at the pad hook ({cur.hex()})")
    for a in PADS["old"]:
        rb.patch(a, bytes.fromhex("5C 33 47 C0"), b"\x5C" + cur[1:], "World 3: gim_old -> the pad hook's target before ours")
    t = PADS["prev"]
    rb.patch(PAD_HOOK, cur, bytes([0x22, t & 0xFF, t >> 8 & 0xFF, t >> 16]), "pad reader's hook: 3-3's water pushers (asm/w3gim.asm gim_pads)")


def markers():
    """ZONE3's marker entries [(x, y, stage, label n)]: SB5 draws the flag at (x, y - 9) and its cursor box is
    [x - 8, x + 12) x [y - 8, y + 12): on each planet of SB6 Unity's World 3 map (tools/unity_w3map.py; 3-7 / 3-8 on
    the left / right end of 3-6's ship, as Unity's map has no planet of theirs)."""
    import json
    info = json.load(open(os.path.join(ASSETS, "zone3_map.json")))
    at = {p["stage"]: p["center"] for p in info["planets"]}
    out = []
    for n, st in enumerate(STAGES, 1):
        cx, cy = at[min(n, 6)]
        cx += {7: -22, 8: 22}.get(n, 0)     # (its two ends: on one point their flags and labels were under 3-6's)
        out.append((cx - 2, cy - 2, st, n))
    return out


def stage_enemies(stage):
    """Type 04 scripts placing the stage's enemies (A2 x y type), or None to keep SB5's (3-7 / 3-8: the rival, FF 7B 1 first as
    2-6's, and the fixed soft blocks)."""
    if stage in BOSS3:
        b = BOSS3[stage]
        return [bytes([0xFF, 0x7B, 0x01, 0xFF, 0x7C, 0x03, *b["at"], BOSS_RIVAL, 0x00]),
                bytes([0xFF, 0xF1, b["list"], 0xFF, 0xF2, 0x00]) if b.get("soft") else bytes([0xFF, 0xF2, 0x00])]
    if stage not in ENEMIES:
        return None
    from .sb1_enemies import KINDS
    return [bytes([0xA2, x, y, KINDS[k]["type"], 0x00]) for x, y, k in ENEMIES[stage]]


# ZONE3's label arrangement ($48, "WORLD n - m") carries SB5's R arrow (map tiles 28-31, rows 11-15 on BG3): cleared
NO_R = bytes.fromhex("FF 91 1C 0B 04 05 03")


