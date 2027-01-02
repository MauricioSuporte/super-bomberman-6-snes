"""Super Bomberman 1 enemies in World 1 (1-2 = SB1 2-1's spring heads, pots and clown faces).

SB5 enemies (docs/ROM_MAP.md "Enemies"): the stage record places them (`A2 x y type`, type 04 script); a type's
16-byte record at $C3:005C + 16*(type-1) (copied to $1D41+ by $C3:0000) holds its set 8 archive (OBJ tiles, LZ,
stored as column pairs: archive tile 2i is VRAM tile i of a 16-tile row, 2i+1 the one under it, 32 per page),
set 8 palette (16 colors), palette slot mask, object type T (7: every enemy) and first animation; a walking
enemy shows animation first + facing - 1 (facing $1632: 1 right, 2 down, 3 left, 4 up). Sprites go through T's
animation scripts and mappings ($C0:171D / $C0:16CC + 3*T).

Here the records of types 02, 03 and 06 (only in SB5 stages no longer played: $0F, $12-$14, $16) become copies
of type 01's (an enemy that just walks) with SB1 2-1's routines (asm/sb1_enemies.asm) and the pictures of
assets/enemies/<sheet>.png (tools/sb1_enemy_assets.py: 32 x 48 cells, anchor = the lowest 16x16 piece at (8, 28);
tools/sb1_enemy_frames.py: 32 x 64, drawn from SB1's tables): their archives and palettes replace those types' own
(set 8 archives / palettes named only by their records), their animations are T 7 ids from $60 and their
mappings T 7 ids from $E0, in new tables (`objmap`) that asm/bombers.asm (`bomber_anim` / `bomber_map`) gives T 7
objects at or above those ids.
"""
import os
import struct
import zlib

import numpy as np
from PIL import Image

from .. import lz, memo
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import unpack
from .bombers import _table

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASSETS = os.path.join(ROOT, "assets", "enemies")
ASM = os.path.join(ROOT, "asm", "sb1_enemies.asm")
CHAM_ASM = os.path.join(ROOT, "asm", "chameleon.asm")
RECORDS = 0xC3005C
HIT = 0xC34D41                   # enemy hit (JSL gs_enemy, features/game_sfx.py)
BASE_TYPE = 0x01                 # records copied from type 01's
ANIM_FIRST, MAP_FIRST, ANIM_END = 0x50, 0xD6, 0xF0   # (stock T 7: animations 1-$27, mappings 1-$D5)
CW, CH, AX, AY = 32, 48, 8, 28   # sheet cell, anchor (top left of the lowest 16x16 piece)
PIECE_X, PIECE_Y = -8, -9        # where SB5 draws a 16x16 enemy (type 05) relative to the object
# kind: SB5 type slot, sheet, animations right / down / left / up as [(cell, frames), ...]
# SB1 2-1's three enemies (1-2): sheets drawn from SB1's own tables by tools/sb1_enemy_frames.py (32 x 64 cells,
# every frame of every animation), animations = SB1's ($C6:7D1B / $C6:448A / $C6:4AFC: pictures and frames,
# restarted on every turn as SB1's), routines = SB1's ($C6:3947 / $C6:37B0 / $C6:3774, asm/sb1_enemies.asm)
SPRING = [(0, 16), (1, 3), (2, 4), (3, 6), (4, 8), (3, 6), (2, 4), (1, 3)]
CLOWN_FACE = [(0, 21), (1, 7), (2, 7), (3, 7), (2, 7), (1, 7), (0, 21), (4, 10), (5, 12), (4, 10), (0, 21), (6, 13),
              (7, 12)]
SB1_CELL = (32, 64, 8, 28)
# SB1 4-2's horned robot sideways / down: picture 16 frames, 4 pictures 3 frames each, the last 16, back, and the
# first again 3 frames (SB1's right animation $C6:3E8F leaves that last entry out)


PRE = {}        # pictures put before a kind's own (KINDS "pre"): name -> [16 x 16 arrays of BGR words, 0 = clear]


def _joke(c):
    return [(c, 7), (c + 1, 8), (c + 2, 7), (c + 3, 8 + 30), (c, 7), (c + 1, 8), (c + 2, 7), (c + 3, 240)]


def _horn_side(h):
    return [(h, 16)] + [(h + i, 3) for i in range(1, 5)] + [(h + 5, 16)] + [(h + i, 3) for i in range(4, -1, -1)]       # tools/sb1_enemy_frames.py: SB1 piece (dx, dy) -> SB5 piece (dx, dy - 1)
# page 1: a second mapping table, ids from MAP_FIRST again, for the kinds whose animations come after every
# page 0 kind's (asm/bombers.asm enemy_map tells them apart by the object's animation, !ENANIM2)
W24_ARC, W24_PAL = 0x39, 0x10      # 2-4's sheet: set 8 archive (a new entry) and palette (type $10's old one)
SET8_ARCS = 0x38                 # SB5's set 8 archive table: ids 1-$38 (set 6's table follows it)
SET8_PALS = 0x37                 # SB5's set 8 palette table: ids 1-$37 ($81:8862)
# 2-5's sheets (Pikarin, Kuragarin): set 8 archives and palettes of their own (both tables grow: _grow_set8)
W25A_ARC, W25B_ARC, W25A_PAL, W25B_PAL = 0x3A, 0x3B, 0x38, 0x39
SUN_ARC, SUN_PAL = 0x3C, 0x3A    # 2-7's Sun Mask: its eyes, stars, heart, explosions (features/sunmask.py)
VEN_ARC = 0x48                   # 3-8's Freezer Venus: its ice, tornado, explosions (after World 3's local ids); its colors =
                                 # the stage-local palette LOC_PAL on its stage (pal_stage: bank $81 is full)
# 3-2's (asm/w32.asm): the Rockun and Unity's mine cart (a), Grein and Gashin (b); palettes: Rockun + Gashin, Grein + leaps + cart
W32A_ARC, W32B_ARC, W32_PAL, W32G_PAL = 0x3D, 0x3E, 0x3B, 0x3C
W32A_CELLS = [("w32", 0, 14), ("w32g", 14, 19)]                     # sheet a's cells: Rockun, the cart, the flame leaps
W32B_CELLS = [("w32g", 0, 4), ("w32", 4, 21)]                       # sheet b's cells: Grein, Gashin
# a Grein's copies (asm/w24.asm grein_oam), no kind: drawn from an OBJ page of their own in its colors; pictures 0-3 coming up, 4 the
# face, 5 = it mirrored (Unity's second one would not fit in the page); Unity's fireSprites order, 10 frames each
# 3-1's (asm/w24.asm): one sheet of SB6 Unity's room 3 enemies, two palettes: Fly + BusterSlime, Frog + Flower (its shadow too)
W31_ARC, W31S_PAL, W31F_PAL = 0x3F, 0x3D, 0x3E
W31_CELLS = [("w31s", 0, 2), ("w31f", 2, 16), ("w31s", 16, 29), ("w31f", 29, 30)]
W31 = dict(sheet="sb6_w31", tiles=128, room=True, cell=(32, 32, 8, 16), fit=True, page=0, hits=1, cellpal=W31_CELLS)
W31_SHADOW = 29
COPIES, COPY_SEQ = "sb6_w32c", (0, 1, 2, 3, 4, 5, 4, 5, 4, 5, 4, 3, 2, 1, 0)
GROUP_SHEETS = {"w32g": [COPIES], "w33b": ["sb6_w33f"], "w34b": ["sb6_w34c"], "w35a": ["sb6_w35i", "sb6_w35p"], "w35b": ["sb6_w35k"],
                "w36a": ["sb6_w36m", "sb6_w36g"]}  # sheets of no kind whose colors count in a palette group
NEW_PALS = (W25A_PAL, W25B_PAL, SUN_PAL, W32_PAL, W32G_PAL, W31S_PAL, W31F_PAL, 0x3F, 0x40)   # (the last two: every stage-local
LOC_PAL = 0x3F                   # kind's, sheet a / b: its stage's colors through LOCAL_PAL_DATA)   # (the last ones: LOC_PALS)
EXTRA_TYPES = {}                 # type ($40 on) -> 16-byte record (relocate_types)
W24_ASM = os.path.join(ROOT, "asm", "w24.asm")
W24_REGION = "music_ff"
ROBODASH = 0x0F
SYMS = {}
KINDS = {
    # (start: the record's animation, shown from the enemy's creation: the spring faces down, as SB1's)
    "spring": dict(type=0x02, sheet="sb1_2-1_spring", routine="sb1_spring", cell=SB1_CELL, fit=True, page=1,
                   start=1, anims=[[(c + 5 * d, n) for c, n in SPRING] for d in range(4)]),
    # (pal: kinds that share one OBJ palette, colors merged to 15 (_group_colors): 1-2 with 4 players has stage,
    # 4 bombers, the Louie palette (asm/louies.asm: an egg appears only if a slot is free) and 2 enemy slots)
    "pot": dict(type=0x03, sheet="sb1_2-1_pot", routine="sb1_pot", cell=SB1_CELL, fit=True, page=1, pal="potclown",
                anims=[[(c, 9) for c in range(8)]] * 4),
    "clown": dict(type=0x06, sheet="sb1_2-1_clown", routine="sb1_face", cell=SB1_CELL, fit=True, page=1,
                  pal="potclown", anims=[CLOWN_FACE] * 4),
    # SB1 3-6's chameleon: a frog that becomes a copy of a live player's character (asm/chameleon.asm; its
    # routine goes into the record once the characters' tables are built: chameleon())
    "frog": dict(type=0x05, sheet="sb1_3-6_frog", routine="chameleon",
                 anims=[[(0, 12), (1, 12), (2, 12), (1, 12), (3, 6), (4, 6), (5, 12), (4, 6), (3, 6)]] * 4),
    # SB1 2-8's clown mask (1-7's boss): an enemy with an empty picture whose routine is SB1's boss (asm/
    # sb1_enemies.asm `clown`), the face drawn on BG2 (clown_bg); type 07 was only in SB5 stages $18-$1B (1-3's
    # enemies are SB1's now). Its OBJ tiles and palette are the boss's shots and death explosions (fx: drawn by
    # clown_oam straight into OAM, `_kind_fx`)
    "clownbody": dict(type=0x07, sheet="sb1_2-8_fx", routine="clown", fx=True, anims=[[(0, 60)]] * 4),
    # 1-4 = SB1 4-4's UFOs and bomb robot with SB1 4-2's horned robots instead of SB5's tanks; mapping page 2,
    # one OBJ palette for the three (pal "w14": 1-4 with 4 players keeps a slot for the Louie palette).
    # Sheets drawn from SB1's tables by tools/sb1_enemy_frames.py; routines = SB1's (asm/sb1_enemies.asm).
    # UFO ($C6:74C5, brain $C6:383A) and bomb robot ($C6:5FDE: the clown face's brain at 1.5 px a frame):
    # types $35 / $36, placed by no SB5 stage, which share set 8 archive and palette $31 (one sheet)
    "ufo": dict(type=0x35, sheet="sb1_4-4_ufobot", routine="sb1_ufo", cell=SB1_CELL, fit=True, page=2, pal="w14",
                anims=[[(0, 12), (1, 12), (2, 12), (3, 12), (2, 12), (1, 12)]] * 4),
    "robot": dict(type=0x36, sheet="sb1_4-4_ufobot", routine="sb1_bot", cell=SB1_CELL, fit=True, page=2, pal="w14",
                  anims=[[(c, 1) for c in range(8 + 4 * d, 12 + 4 * d)] for d in range(3)]
                  + [[(c, 1) for c in range(4, 8)]]),
    # SB1 4-2's horned robot ($C6:5A34, brain $C6:3ADF): a player in sight -> it stops, its eyes flash, it
    # charges; type 04 = SB5's tank (only in stage $10), its archive 6 rewritten
    "horn": dict(type=0x04, sheet="sb1_4-2_horn", routine="sb1_horn", cell=(64, 64, 24, 28), fit=True, page=2,
                 pal="w14", anims=[_horn_side(3)[:-1], _horn_side(9), _horn_side(15), [(0, 2), (1, 2), (2, 2), (1, 2)]]),
    # 2-2: SB6 Unity's Gurorin (Sprites/Enemies/Gurorin.png, cells 4-7 = mirrored; GurorinMovementController as an SB5
    # actor: asm/sb1_enemies.asm gurorin). Type $38 (placed by no SB5 stage; its own archive $32 / palette $32). Animations:
    # joke facing left (4 x 0.125 s, 0.5 s held, again, held), roll left, roll right, joke facing right
    "gurorin": dict(type=0x38, sheet="sb6_gurorin", routine="sb6_gurorin", cell=(32, 48, 8, 28), fit=True, page=3,
                    pre="boiler",                          # (2-2's boiler door: world2.capture, same OBJ palette)
                    anims=[_joke(0), [(0, 60)], [(4, 60)], _joke(4)]),
    # 2-3: SB6 Unity's PoyoTank and PoyoMole (Sprites/Enemies/Poyo*.png) on one sheet of 128 tiles (4 OBJ pages), and the
    # Poyo thrown out of them (asm/sb1_enemies.asm sb6_poyo, asm/poyo.asm). Cells: tank right 2, left 2 (right
    # mirrored), up 2, down 2; mole down 3, up 3, right 3, left 3, dig 2, sink 2; Poyo right 2, left 2, up 2, down 2; empty.
    # Types $3B / $37, placed by no SB5 stage and made by no routine; set 8 archive $30, palette $34 ($3B's own).
    "poyotank": dict(type=0x3B, sheet="sb6_poyo", routine="sb6_poyo", cell=(32, 32, 8, 16), fit=True, page=3, tiles=128,
                     hits=2, start=1,
                     anims=[[(c, 5), (c + 1, 5)] for c in (0, 6, 2, 4)] + [[(c, 24), (c + 1, 24)] for c in (24, 30, 26, 28)]
                     + [[(32, 60)]]),
    "poyomole": dict(type=0x37, sheet="sb6_poyo", routine="sb6_poyo", cell=(32, 32, 8, 16), fit=True, page=3, tiles=128,
                     hits=2, start=1, use=(0x30, 0x34),
                     anims=[[(c + 2, 9), (c + 1, 9), (c, 9), (c + 1, 9)] for c in (14, 8, 17, 11)]
                     + [[(20, 4), (21, 4)], [(22, 15), (23, 60)], [(23, 15), (22, 60)]]),
    # 2-4: SB6 Unity's RedMechaBomb, MunchieJump and Blocker (Sprites/Enemies, tools/unity_enemy_sheet.py: sheet sb6_w24) on one
    # sheet of 64 tiles in one OBJ palette, as asm/w24.asm actors (with SB5's RoboDash, type $0F: 2 enemy palettes). New
    # types $40-$42 (EXTRA_TYPES: the record table grows, relocate_types), a new set 8 archive (W24_ARC: the table grows)
    # and set 8 palette $10 (type $10's, unused since 2-2's ember took the fires' palette: new data). Cells: RedMech walk
    # down 0-1, up 2-3, left 4-5, right 6-7, land 8-10, bomb 11-13; Munchie down 14-16, up 17-18, left 19-20, right 21-22;
    # Blocker left 23-25, right 26-28. Unity's frame times (RedMech 0.25 s, Munchie 0.05 / 0.083 s, Blocker 0.167 s).
    "redmech": dict(type=0x40, sheet="sb6_w24", routine="sb6_redmech", cell=(32, 32, 8, 16), fit=True, page=5, hits=2,
                    use=(W24_ARC, W24_PAL), pal="w24", anims=[[(6, 15), (7, 15)], [(0, 15), (1, 15)], [(4, 15), (5, 15)], [(2, 15), (3, 15)],
                                                   [(c, 15) for c in (8, 9, 10, 11, 12, 13, 12, 11, 12, 13, 12, 12, 12, 10, 9, 8)]]),
    "munchie": dict(type=0x41, sheet="sb6_w24", routine="sb6_munchie", cell=(32, 32, 8, 16), fit=True, page=5, hits=1,
                    use=(W24_ARC, W24_PAL), pal="w24", anims=[[(21, 5), (22, 5)], [(14, 3), (15, 3), (16, 3), (15, 3)], [(19, 5), (20, 5)],
                                                   [(17, 6), (18, 6)]]),
    "blocker": dict(type=0x42, sheet="sb6_w24", routine="sb6_blocker", cell=(32, 32, 8, 16), fit=True, page=5, hits=1,
                    use=(W24_ARC, W24_PAL), pal="w24", anims=[[(26, 10), (27, 10), (28, 10)]] + [[(23, 10), (24, 10), (25, 10)]] * 3),
    # 2-5: SB6 Unity's Pikarin and Kuragarin (LightSensitiveEnemyMovementController), sheets sb6_w25a / sb6_w25b with the
    # same cells (walk 0.25 s: down 0-2, left 3-5, up 6-8, right 9-11; energized ("Charge", 0.1 s): down 12-13, left 14-15,
    # up 16-17, right 18-19: Pikarin's 2, 2 of the Kuragarin's 3), one OBJ palette each; types $43 / $44 (asm/w24.asm
    # sb6_pika, sb6_kura: animations 0-3 walk, 4-7 energized). 2 hits each, as Unity's life 2; mappings in page 6 (40 of
    # its 42 ids; the others are full)
    "pikarin": dict(type=0x43, sheet="sb6_w25a", routine="sb6_pika", cell=(32, 32, 8, 16), fit=True, page=6, hits=2,
                    use=(W25A_ARC, W25A_PAL),
                    anims=[[(c, 15), (c + 1, 15), (c, 15), (c + 2, 15)] for c in (9, 0, 3, 6)]
                    + [[(c, 6), (c + 1, 6)] for c in (18, 12, 14, 16)]),
    "kuragarin": dict(type=0x44, sheet="sb6_w25b", routine="sb6_kura", cell=(32, 32, 8, 16), fit=True, page=6, hits=2,
                      use=(W25B_ARC, W25B_PAL),
                      anims=[[(c, 15), (c + 1, 15), (c, 15), (c + 2, 15)] for c in (9, 0, 3, 6)]
                      + [[(c, 6), (c + 1, 6)] for c in (18, 12, 14, 16)]),
    # 3-1: SB6 Unity's Fly (tools/unity_enemy_sheet.py sb6_fly: its Movimentation's 2 pictures over its shadow, 0.1 s each) for
    # SB5's fly, type $11 (only in SB5's zone 3 stages): type 01's walker record as the other kinds (SB5's fly is object
    # type 9, whose animations are not ours). The rest of Unity's room 3, 1 hit each: Frog ("toad": still; its joke; its jump of 2
    # cells, 1.5 s), Flower (3 x open, shuts, 3 x shut, opens: Unity's StateCycle) and BusterSlime (its 26 pictures): one animation for
    # the 4 ways, 0.1 s a picture
    "fly": dict(W31, type=0x11, routine="sb6_fly", use=(W31_ARC, W31S_PAL), pal="w31s", anims=[[(0, 6), (1, 6)]] * 4),
    "toad": dict(W31, type=0x4B, routine="sb6_toad", use=(W31_ARC, W31F_PAL), pal="w31f",
                 anims=[[(2, 120)], [(2, 6), (3, 6), (4, 6), (3, 6)],
                        [(5, 4), (7, 4), (6, 4), (7, 4), (6, 4), (2, 40), (6, 6), (7, 6), (6, 6), (7, 6), (5, 120)]]),
    "flower": dict(W31, type=0x4C, routine="sb6_flower", use=(W31_ARC, W31F_PAL), pal="w31f",
                   anims=[[(c, 6) for c in (14, 15, 14, 13) * 3 + (12, 11) + (9, 8, 9, 10) * 3 + (11, 12)]]),
    "slime": dict(W31, type=0x4D, routine="sb6_flower", use=(W31_ARC, W31S_PAL), pal="w31s",
                  anims=[[(16 + c, 6) for c in (0, 1, 2, 3) * 4 + (0, 4, 5, 6, 7, 8, 9, 10, 11, 12)]]),
    # 2-7's boss, SB6 Unity's Sun Mask: 1-7's clown's engine (asm/sb1_enemies.asm sun_*, its faces on BG2:
    # features/sunmask.py); its OBJ effects as the clown's (tools/sun_assets.py: stars, explosions, heart, eyes)
    "sunbody": dict(type=0x45, sheet="sb6_sun_fx", routine="clown", fx=True, anims=[[(0, 60)]] * 4, page=6,
                    use=(SUN_ARC, SUN_PAL)),
    # 3-8's boss, SB6 Unity's Freezer Venus: the same engine (!CKIND = 2, asm/venus.asm, its pictures on BG2: features/venus.py); its OBJ
    # effects (tools/venus_assets.py: ice, tornado, lights)
    "venusbody": dict(type=0x5F, sheet="sb6_venus_fx", routine="clown", fx=True, anims=[[(0, 60)]] * 4, page=6,
                      use=(VEN_ARC, 0x3F), pal_stage=0x6C),
    # 3-2: SB6 Unity's room 3 of Stage_3-2: Rockun (SB3's: walks, 5 s later shut as a rock for 2 s, the stage's soft block:
    # no flame hurts it), Grein (SB3's: every 5-10 s it stops and copies of it come up 1 and 2 cells away), Gashin (eats bombs);
    # "cart" = Unity's mine cart (no enemy: type $47 is placed by no stage; asm/w3stage.asm gives its tiles, palette and
    # animations to SB5's cart task: across, down, across, up, then its 4 curves: Unity has no picture of them). Two sheets of 96 tiles (big pieces: the
    # 8 x 8 cut of 64 tiles drew twice the sprites, 30 fps with 4 players), 2 OBJ palettes
    # (`cellpal`: a sheet's cells in two palettes)
    "rockun": dict(type=0x46, sheet="sb6_w32a", tiles=96, room=True, routine="sb6_rockun", cell=(32, 32, 8, 16), fit=True, page=7, hits=1,
                   use=(W32A_ARC, W32_PAL), pal="w32", cellpal=W32A_CELLS,
                   anims=[[(c, 12), (c + 1, 12), (c, 12), (c + 2, 12)] for c in (11, 2, 8, 5)]
                   + [[(1, 12), (0, 100), (1, 120)]]),
    "cart": dict(type=0x47, sheet="sb6_w32a", tiles=96, room=True, routine="cart", cell=(32, 32, 8, 16), fit=True, page=7,
                 use=(W32A_ARC, W32G_PAL), pal="w32g", cellpal=W32A_CELLS, anims=[[(c, 120)] for c in (14, 15, 14, 15, 14, 14, 14, 14)]),
    "grein": dict(type=0x48, sheet="sb6_w32b", tiles=96, room=True, routine="sb6_grein", cell=(32, 32, 8, 16), fit=True, page=7, hits=1,
                  use=(W32B_ARC, W32G_PAL), pal="w32g", cellpal=W32B_CELLS,
                  anims=[[(0, 24), (1, 12), (2, 12), (3, 12)]]),
    "gashin": dict(type=0x49, sheet="sb6_w32b", tiles=96, room=True, routine="sb6_gashin", cell=(32, 32, 8, 16), fit=True, page=7, hits=1,
                   use=(W32B_ARC, W32_PAL), pal="w32", cellpal=W32B_CELLS,
                   # (walks; eats; its mouth shut on its way onto a bomb)
                   anims=[[(c, 12), (c + 1, 6), (c + 2, 12)] for c in (13, 7, 10, 4)] + [[(7, 4), (16, 4), (17, 4), (18, 4), (19, 4), (20, 120)]]
                   + [[(c, 120)] for c in (13, 7, 10, 4)]),
    # (no enemy: the volcanoes' flame leaps, SB5's object kind $0C in this sheet: world3.lava_kinds)
    "leap": dict(type=0x4A, crowd=4, sheet="sb6_w32a", tiles=96, room=True, routine="leap", cell=(32, 32, 8, 16), fit=True, page=7,
                 use=(W32A_ARC, W32G_PAL), pal="w32g", cellpal=W32A_CELLS,
                 anims=[[(16, 6), (17, 6), (18, 6), (17, 6)]]),
}


def _ways(cells, n):
    """4 animations (right, down, left, up) from 4 lists of cells, n frames each."""
    return [[(c, n) for c in cs] for cs in cells]


GUR_FLY = (3, 4, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13)        # (the Gurun's PreparingFly / PreparingAttack, cells of sb6_w36g)
GUR_AIM = (3, 4, 3, 4, 16, 17, 18, 19)


# World 3's room stages from 3-3 on: their kinds are stage-local (`local` = the stage): animations from ANIM_FIRST and mappings
# from LOC_MAP_FIRST again, in tables of their own that asm/bombers.asm reads on that stage only (enemy_map / enemy_anim: an
# animation from ANIM_FIRST on a stage of LOC_STAGES); one routine for them all, asm/w3en.asm sb6_w3e. `first` / `wait`:
# frames to its first ability and between two; `part`: frames of its ability's first part (w3en.asm has the rest, Unity's
# numbers); `speed`: cells a second.
# `stream` = (sheet, first column, columns): too many pictures for the OBJ pages, so its poses (cells 0-99 of its animations) are
# sent one at a time to a place of the stage's sheet, two halves of `columns` columns x 2 rows of tiles (w3en.asm st_tick); a cell
# 100 + n of its animations = cell n of the stage's sheet. Every enemy is alone of its kind, so a place each is enough.
W33 = dict(tiles=96, room=True, cell=(32, 32, 8, 16), fit=True, local=0x2D, hits=1, routine="sb6_w3e", speed=1.5, first=60, wait=60, part=60)
W34 = dict(W33, local=0x2E)
W35 = dict(W33, local=0x2F)
W36 = dict(W33, local=0x30)


def _turn(a, n):
    return [(a, n), (a + 1, n), (a + 2, n), (a + 1, n)]


# 3-3 (Unity's Stage_3-3 room 3; tools/unity_enemy_sheet.py sb6_w33a / b / f): Goga (goes after the players; a bomb in line: under
# water 8 s, then 10 s without), Biiron (hops 2 cells every 3-6 s), Isoginchakku (strikes the cell ahead toward the nearest player
# every 8 s, 1 s), FishMan (2 hits; a spear at a player in line, 10 s between two), JellyFishSB3 (walks 10 s, shocks the 4 cells
# round it 5 s)
LOCAL_KINDS = {
    "goga": dict(W33, type=0x4E, sheet="sb6_w33a", use=(0x40, 0x3F), pal="w33a", first=4, wait=600, part=42,
                 anims=_ways([(5, 6), (0, 1, 2, 1), (3, 4), (7, 8)], 8)
                 + [[(9, 21), (10, 200)]] + _ways([(11,)] * 4, 200) + [[(10, 21), (9, 200)]]),
    "biiron": dict(W33, type=0x4F, sheet="sb6_w33a", use=(0x40, 0x3F), pal="w33a", first=180, wait=180, speed=1.25,
                   anims=_ways([(12, 13, 14, 15)] * 4, 9) + [[(a, 60)] for a in (19, 17, 18, 16)]),
    # (`shift`: Unity's offsets of its strike's pictures, pixels right / down)
    "isogin": dict(W33, type=0x50, sheet="sb6_w33b", use=(0x41, 0x40), pal="w33b", first=360, wait=480, slots=4,
                   shift={4: (0, 19), 5: (0, 19), 6: (0, 19), 10: (9, 1), 11: (9, 1), 12: (9, 1), 13: (-9, 1), 14: (-9, 1), 15: (-9, 1)},
                   anims=_ways([(0, 1, 2, 3)] * 4, 7)
                   + [[(a, 7), (a + 1, 14), (a + 2, 7), (a + 1, 7), (a + 2, 7), (a + 1, 14), (a, 200)] for a in (10, 4, 13, 7)]),
    "fishman": dict(W33, type=0x51, sheet="sb6_w33b", use=(0x41, 0x40), pal="w33b", hits=2, first=120, wait=600, part=30,
                    stream=("sb6_w33f", 0, 4), anims=[_turn(a, 9) for a in (9, 0, 6, 3)] + [[(a, 200)] for a in (15, 12, 14, 13)]),
    "jelly": dict(W33, type=0x52, sheet="sb6_w33a", use=(0x40, 0x3F), pal="w33a", first=600, wait=600,
                  anims=_ways([(22, 20, 22, 21)] * 4, 7) + [[(23, 6), (24, 6)]]),
    # 3-4 (Unity's Stage_3-4 room 3; sb6_w34a / b / c): Sandi (the Goga's dive, under the sand), Despider (every 5-8 s it turns its
    # back to the nearest player and shoots a web), Faroh (goes after the players, backs off next to one, breathes fire 2 s every
    # 5-8 s), Crawler (gets ready 0.5 s, then rolls 2-4 s: no flame hurts it, it still hurts)
    "sandi": dict(W34, type=0x53, sheet="sb6_w34a", use=(0x42, 0x3F), pal="w34a", first=4, wait=600, part=56,
                  anims=_ways([(0, 1, 2, 3, 2, 1)] * 4, 9) + [[(c, 7) for c in (7, 6, 5, 4, 11, 10, 9)] + [(8, 200)]]
                  + _ways([(8, 9, 10, 11, 10, 9)] * 4, 7) + [[(c, 7) for c in (8, 9, 10, 11, 4, 5, 6)] + [(7, 200)]]),
    "despider": dict(W34, type=0x54, sheet="sb6_w34a", use=(0x42, 0x3F), pal="w34a", first=300, wait=300,
                     anims=_ways([(14, 15), (18, 19), (12, 13), (16, 17)], 12)),
    "faroh": dict(W34, type=0x55, sheet="sb6_w34b", use=(0x43, 0x40), pal="w34b", first=300, wait=300, speed=2, slots=8,
                  anims=[_turn(a, 15) for a in (6, 9, 3, 0)]),
    "crawler": dict(W34, type=0x56, sheet="sb6_w34b", use=(0x43, 0x40), pal="w34b", first=240, wait=180, part=30,
                    stream=("sb6_w34c", 0, 8),
                    anims=_ways([(20, 21), (2, 3), (0, 1), (4, 5), (22, 23), (8, 9), (6, 7), (10, 11)], 15)
                    + _ways([(27, 26, 25, 24), (19, 18, 17, 16), (15, 14, 13, 12), (16, 17, 18, 19)], 15)),
    # 3-5 (Unity's Stage_3-5 room 3; sb6_w35a / b / i / p / k): IceTower (8 s on the snow, 8 s under it; a star at a player in line;
    # 4 small ones when it dies), Pengo (2 hits; a bomb in line: a block of snow on the cell ahead), Korobokkuru (walks up and down
    # only, jumps 2 cells to go across), Pygmin (its iron ball, 3 cells, every 5-9 s); Unity's Todora and SnowMan left out (fps)
    "icetower": dict(W35, type=0x57, sheet="sb6_w35a", use=(0x44, 0x3F), pal="w35a", first=120, wait=120, part=77, slots=14,
                     stream=("sb6_w35i", 16, 6),
                     anims=_ways([(0, 1, 2, 3)] * 4, 7) + [[(c, 7) for c in range(4, 14)] + [(14, 200)]]
                     + _ways([(13, 12, 11, 10, 9)] * 4, 7) + [[(c, 7) for c in range(14, 4, -1)] + [(4, 200)]]
                     + [[(3, 12), (15, 12), (16, 12), (15, 12)], *[[(104, 15), (105, 15), (106, 15), (107, 15)]] * 4]),
    "pengo": dict(W35, type=0x58, sheet="sb6_w35a", use=(0x44, 0x3F), pal="w35a", hits=2, part=42, slots=14,
                  stream=("sb6_w35p", 0, 8),
                  anims=_ways([(19, 18, 20, 18), (1, 0, 2, 0), (4, 3, 5, 3), (7, 6, 8, 6)], 15)
                  + [[(a, 6), (a + 1, 10), (a, 6), (a + 2, 200)] for a in (21, 9, 12, 15)]),
    "korobok": dict(W35, type=0x59, sheet="sb6_w35b", use=(0x45, 0x40), pal="w35b", part=12, slots=6, stream=("sb6_w35k", 0, 6),
                    anims=_ways([range(8), range(8), range(8), range(8, 16)], 9)
                    + [[(16, 6), (17, 200)], [(21, 6), (22, 12), (23, 18), (18, 200)], [(19, 6), (20, 200)], [(17, 6), (16, 200)]]),
    "pygmin": dict(W35, type=0x5A, sheet="sb6_w35b", use=(0x45, 0x40), pal="w35b", first=300, wait=300, speed=1, part=30, slots=6,
                   anims=[_turn(a, 15) for a in (3, 6, 0, 9)] + [[(a, 12), (a + 1, 24), (a, 200)] for a in (14, 16, 12, 18)]),
    # 3-6 (Unity's Stage_3-6 room 3; sb6_w36a / b / m / g): MechaBombSB3 (every 8-10 s it stops 2 s and explodes, fire 5), Gurun (2
    # hits; walks 6 s, takes off, flies 5 s over the soft blocks, lands and shoots a rocket), Machinda (after the nearest player,
    # twice as fast in line with it or next to it), Dash (the same, at full speed 5 s once it saw one in line)
    "mechab": dict(W36, type=0x5B, sheet="sb6_w36a", use=(0x46, 0x3F), pal="w36a", first=480, wait=480, speed=1.75, slots=12,
                   stream=("sb6_w36m", 16, 4),
                   anims=_ways([(9, 10, 11, 10), (0, 1, 2, 1), (6, 7, 8, 7), (3, 4, 5, 4)], 15) + [[(12, 4), (13, 4), (14, 4)]]),
    "gurun": dict(W36, type=0x5C, sheet="sb6_w36a", use=(0x46, 0x3F), pal="w36a", hits=2, first=360, wait=600, slots=12,
                  stream=("sb6_w36g", 0, 8),
                  # taking off, landing, preparing, attacking, recovering, flying (x 4: w24_step's ways)
                  anims=_ways([(0, 1, 2, 1)] * 4, 12) + [[(c, 5) for c in GUR_FLY] + [(13, 200)],
                                                         [(c, 5) for c in GUR_FLY[::-1]] + [(3, 200)],
                                                         [(c, 8) for c in GUR_AIM] + [(19, 200)], [(c, 6) for c in range(20, 26)] + [(25, 200)],
                                                         [(c, 8) for c in GUR_AIM[::-1]] + [(3, 200)]] + [[(14, 12), (15, 12)]] * 4),
    "machinda": dict(W36, type=0x5D, sheet="sb6_w36b", use=(0x47, 0x40), pal="w36b", speed=1,
                     anims=_ways([(15, 14, 13, 12, 13, 14), (3, 2, 1, 0, 1, 2), (7, 6, 5, 4, 5, 6), (11, 10, 9, 8, 9, 10)], 9)),
    "dash": dict(W36, type=0x5E, sheet="sb6_w36b", use=(0x47, 0x40), pal="w36b", speed=2,
                 anims=_ways([(21, 20, 19, 20), (24, 23, 22, 23), (18, 17, 16, 17), (27, 26, 25, 26)], 6)
                 + _ways([(29, 21), (30, 24), (28, 18), (31, 27)], 6)),
}
# the pictures asm/w3en.asm's shots are made of (fx_put: cells of the stage's sheets, in this order)
W3_FX = {"sb6_w33b": dict(SPEAR=(16, 17, 18, 19)),                      # up, down, left, right
         "sb6_w34a": dict(WEB=range(20, 28), WEBO=range(28, 32)),       # up 2, down 2, left 2, right 2; opening 4
         "sb6_w34b": dict(FIRE=range(12, 18)),
         "sb6_w35a": dict(STAR=range(4), SNOW=range(8, 14)),
         "sb6_w35b": dict(BALL=(20,), CHAIN=(21, 22, 23, 23), SHADOW=(24, 25)),
         "sb6_w36a": dict(ROCKET=range(12), BLAST=range(12, 20))}
KINDS.update(LOCAL_KINDS)
LOCAL = {}                       # stage -> its local kinds, in type order
for _n in sorted(LOCAL_KINDS, key=lambda n: LOCAL_KINDS[n]["type"]):
    LOCAL.setdefault(LOCAL_KINDS[_n]["local"], []).append(_n)
LOC_MAP_FIRST = 1                # (mapping 0: not drawn)
W3E_FIRST = min(k["type"] for k in LOCAL_KINDS.values())
LOC_ARCS = sorted({k["use"][0] for k in LOCAL_KINDS.values()})
LOC_PALS = sorted({k["use"][1] for k in LOCAL_KINDS.values()})
ORDER = sorted((n for n in KINDS if not KINDS[n].get("local")), key=lambda n: KINDS[n].get("page", 0))   # page 0 kinds first (stable)
PAGES = 8                        # (page 4: the mounts, features/poyo.py; their animations before page 5's)
MOUNT_PAGE = 4
# 1-7's boss = SB1 2-8's clown mask (tools/sb1_clown_frames.py): CLOWN_PICS pictures of CLOWN_W x CLOWN_H (row 0;
# row 1 = the same in SB1's red flash palette), its center (SB1 obj x, y - 32) at CLOWN_CENTER; drawn on BG2
# (asm/sb1_enemies.asm clown) in BG palettes CLOWN_PALS of the 1-7 arena (features/sb1_stages.py "sb1_4-8")
CLOWN_FRAMES = "sb1_2-8_clown_frames"
CLOWN_PICS, CLOWN_W, CLOWN_H = 23, 128, 120
CLOWN_CENTER = (64, 72)          # SB1 draws its sprites 8 px left of obj x: the face is centered on 64
CLOWN_PALS = (3, 6)
CLOWN_TILES = 64                 # tiles per picture (one VRAM buffer)
CLOWN_RED = 0.4                  # below half its hits: this much of SB1's red flash over its own colors (1 = SB1's)
CLOWN_DATA = "free_c8_sheets"    # its pictures (one bank: free once bombers.free_stock_sheets ran, clown_alloc)
CLOWN_AT = 0xC80000              # (the first thing put there: the code is assembled before, with this address)
VEN_REGION = ["free_de_battle1", "c0_pad", "music_fe", "music_ff", "bulk"]   # (one bank: read with DB = its bank)
SUN_REGION = "music_fe"          # the Sun Mask's faces (one bank, read with DB = its bank)
CODE_REGION = "music_fe"         # asm/sb1_enemies.asm (bank $E4 is full; free_d6 held it until the Sun Mask: 9.9 KB)
# Starts closer than 6 cells to a seat (4 players: lower corners too) are moved to the nearest cell that is not,
# tools/coop4_check.py spawn safety.
# 1-2 (stage $11): 2 of each of SB1 2-1's kinds (SB1 has 4 spring heads; the 2 at (7, 6) and (3, 9) are left out
# so that 4 players keep 50+ fps, tools/coop4_check.py), where SB1 puts them (`A2 x y type` roots,
# world1.chain; SB1 column - 1)
STAGE_ENEMIES = {0x11: [(5, 6, "pot"), (5, 3, "pot"), (1, 8, "clown"), (4, 5, "clown"), (7, 7, "spring"),
                        (11, 7, "spring")],                 # SB1 (13, 9): 2 cells from P4
                 # 1-3 (stage $18): SB1 3-6's 7 chameleons
                 0x18: [(11, 7, "frog"), (9, 5, "frog"), (9, 9, "frog"), (5, 7, "frog"), (3, 7, "frog"),
                        (7, 3, "frog"), (7, 11, "frog")],   # SB1 (13, 8), (1, 8), (11, 11): next to P3/P4
                 # 1-4 (stage $10): 3 of SB1 4-4's 4 UFOs (with the fourth, (5, 7), 4 players drop to 45-49
                 # fps), its bomb robot, 2 of SB1 4-2's horned robots where SB5's 2 tanks were
                 0x10: [(3, 5, "ufo"), (11, 5, "ufo"), (7, 11, "ufo"), (7, 6, "robot"),
                        (7, 3, "horn"), (9, 9, "horn")],
                 # (SB1 (3, 9), (11, 11): next to P3/P4)
                 # 1-7 (stage $68, boss): the clown instead of SB5's rival
                 0x68: [(7, 4, "clownbody")], 0x6A: [(7, 4, "sunbody")], 0x6C: [(7, 4, "venusbody")]}


def _w(rb, a):
    return rb.d[off(a)] | rb.d[off(a) + 1] << 8


def _bgr(p):
    return (int(p[0]) >> 3) | (int(p[1]) >> 3) << 5 | (int(p[2]) >> 3) << 10


def _blocks(cell, ox, oy, lut):
    """The cell cut into 8x8 blocks on a grid shifted by (ox, oy): [(x, y, color indices)] of the non-empty ones."""
    h, w = cell.shape[:2]
    pad = np.zeros((h + 16, w + 16, 4), np.uint8)
    pad[8:8 + h, 8:8 + w] = cell
    out = []
    for y in range(oy - 8 if oy else 0, h, 8):
        for x in range(ox - 8 if ox else 0, w, 8):
            blk = pad[y + 8:y + 16, x + 8:x + 16]
            if not blk[..., 3].any():
                continue
            idx = np.zeros((8, 8), np.uint8)
            for yy in range(8):
                for xx in range(8):
                    if blk[yy, xx, 3]:
                        idx[yy, xx] = lut[_bgr(blk[yy, xx])]
            out.append((x, y, idx))
    return out


def _group_colors(group):
    """Colors of every sheet of palette group `group`, merged to 15 (_merge)."""
    count = {}
    for k in KINDS.values():
        if k.get("pal") == group:
            sheet = np.asarray(Image.open(os.path.join(ASSETS, k["sheet"] + ".png")).convert("RGBA"))
            if "cellpal" in k:
                sheet = np.concatenate([sheet[:, a * k["cell"][0]:b * k["cell"][0]] for g, a, b in k["cellpal"] if g == group], 1)
            for px in sheet.reshape(-1, 4):
                if px[3]:
                    c = _bgr(px)
                    count[c] = count.get(c, 0) + 1
    for name in GROUP_SHEETS.get(group, ()):
        for px in np.asarray(Image.open(os.path.join(ASSETS, name + ".png")).convert("RGBA")).reshape(-1, 4):
            if px[3]:
                count[_bgr(px)] = count.get(_bgr(px), 0) + 1
    return _merge(count, group)


def copies_data():
    """(an OBJ page's 32 tiles in VRAM order, a picture offset per frame, pictures) of a Grein's copies. Pictures: 6 offsets, then
    each [pieces, (dx + 16, dy + 32, tile, flips, size bit) ...] (an object on a cell = 16 c + 16, 16 r + 28)."""
    k = dict(sheet=COPIES, tiles=32, room=True, cell=(32, 32, 8, 16), anims=[[(c, 10) for c in COPY_SEQ if c < 5]])
    sheet = np.asarray(Image.open(os.path.join(ASSETS, COPIES + ".png")).convert("RGBA"))
    cells = [sheet[:, i * 32:(i + 1) * 32] for i in range(sheet.shape[1] // 32)]
    tiles, maps = _kind_big(COPIES, k, cells, _group_colors("w32g")[1], 0, 32)
    if len(tiles) > 32:
        raise BuildError(f"a Grein's copies: {len(tiles)} tiles (32 at most: an OBJ page)")
    page = bytearray(1024)
    for n, t in enumerate(tiles):
        at = 32 * (n % 2 * 16 + n // 2)
        page[at:at + 32] = t
    pics = []
    for m in maps:
        pics.append([struct.unpack_from("<hhHB", m, 1 + 7 * i) for i in range(m[0])])
    pics.append([(-dx - (16 if at & 1 else 8), dy, vt, at ^ 0x40) for dx, dy, vt, at in pics[4]])
    print(f"a Grein's copies: {len(tiles)} tiles, pieces {[len(p) for p in pics]}")
    head, body = b"", b""
    for p in pics:
        head += struct.pack("<H", 2 * len(pics) + len(body))
        body += bytes([len(p)]) + b"".join(struct.pack("<BBBBB", dx + 16, dy + 32, vt, at & 0xC0, at & 1) for dx, dy, vt, at in p)
    return bytes(page), bytes(2 * c for c in COPY_SEQ for _ in range(10)), head + body


def _merge(count, group):
    """Colors {BGR: pixels} merged to 15: the cheapest pair (pixels of the rarer one x distance) becomes the more used
    one until 15 are left. Returns (colors, lut: each color -> 1-15)."""
    rgb = {c: (c & 31, c >> 5 & 31, c >> 10 & 31) for c in count}
    left, into = dict(count), {c: c for c in count}
    while len(left) > 15:
        a, b = min(((a, b) for a in left for b in left if a < b),
                   key=lambda p: min(left[p[0]], left[p[1]]) * sum((x - y) ** 2 for x, y in zip(rgb[p[0]], rgb[p[1]])))
        if left[a] < left[b]:
            a, b = b, a
        left[a] += left.pop(b)
        for c in into:
            if into[c] == b:
                into[c] = a
    colors = sorted(left)
    idx = {c: i + 1 for i, c in enumerate(colors)}
    merged = sorted((c, into[c]) for c in into if into[c] != c)
    if merged:
        print(f"SB1 enemies palette {group}: {len(count)} colors merged to 15 "
              f"({', '.join(f'${a:04X}->${b:04X}' for a, b in merged)})")
    return colors, {c: idx[into[c]] for c in count}


def _cover(cell, lut, known):
    """`fit` kinds: the 8x8 grid offset that needs the fewest new tiles (`known`: tile flips seen so far, updated),
    then on it the 16x16 phase with the fewest pieces, [(x, y, 16x16 or 8x8 indices)]: a 16x16 piece wherever at
    least 2 of its four blocks are drawn (each piece costs SB5's OAM builder $C0:152E the same, and one of 128
    sprites; _kind_big turns the ones that do not fit back into 8x8 pieces)."""
    def flips(idx):
        # These are equality keys only. A raw 8x8 index matrix and its
        # planar encoding identify the same pixels. Encode the winners later.
        return [idx[::-1 if vf else 1, ::-1 if hf else 1].tobytes() for hf in (False, True) for vf in (False, True)]
    best = None
    for oy in range(8):
        for ox in range(8):
            g = _blocks(cell, ox, oy, lut)
            new = {min(variants) for *_, i in g if known.isdisjoint(variants := flips(i))}
            if best is None or (len(new), len(g)) < best[0]:
                best = ((len(new), len(g)), g, ox, oy)
    _, g, ox, oy = best
    for *_, i in g:
        known.update(flips(i))
    blocks = {(x, y): i for x, y, i in g}
    best = None
    for py in (0, 8):
        for px in (0, 8):
            out, used = [], set()
            for (x, y) in sorted(blocks, key=lambda b: (b[1], b[0])):
                if (x, y) in used:
                    continue
                gx = x - ((x - (ox - 8 if ox else 0) - px) % 16)
                gy = y - ((y - (oy - 8 if oy else 0) - py) % 16)
                quad = [(gx, gy), (gx + 8, gy), (gx, gy + 8), (gx + 8, gy + 8)]
                have = [q for q in quad if q in blocks and q not in used]
                if len(have) >= 2:
                    img = np.zeros((16, 16), np.uint8)
                    for qx, qy in have:
                        img[qy - gy:qy - gy + 8, qx - gx:qx - gx + 8] = blocks[(qx, qy)]
                    out.append((gx, gy, img))
                    used.update(have)
                else:
                    out.append((x, y, blocks[(x, y)]))
                    used.add((x, y))
            if best is None or len(out) < len(best):
                best = out
    return best


def _kind_big(name, k, cells, lut, map_id, budget=64):
    """`fit` kinds cut with 16x16 pieces where the 2 OBJ pages allow: every cell is covered (_cover), then the
    16x16 pictures that save the most sprites (pieces saved x frames shown) are kept while all tiles fit in
    `budget` and in the OBJ pages the 8x8 cut takes; the others go back to 8x8 pieces. A 16x16 picture takes 4 archive tiles from a multiple of 4 (top
    left, bottom left, top right, bottom right: the page grid puts them side by side), shared by its flips; 8x8
    pieces share any tile. `room`: the whole `budget` may be used, whatever pages the 8x8 cut needs."""
    shown = [0] * len(cells)
    for k2 in [*KINDS.values(), *([k] if k.get("sheet") == COPIES else [])]:             # (every kind on the sheet: they share its first one's tiles and pictures)
        if k2 is k or k.get("room") and k2["sheet"] == k["sheet"]:
            for c, n in (x for an in k2["anims"] for x in an):
                if not k2.get("stream"):
                    shown[c] += n * k2.get("crowd", 1)
                elif c >= 100:
                    shown[c - 100] += n
    for cs in W3_FX.get(k.get("sheet"), {}).values():
        for c in cs:
            shown[c] += 30
    return _big(k["cell"], [np.ascontiguousarray(c) for c in cells], lut, shown,
                PRE.get(k.get("pre"), []) + [np.zeros((16, 16), np.uint16)] * k.get("slots", 0), budget, bool(k.get("room")))


@memo.disk("sb6.snesgfx")
def _big(cell, cells, lut, shown, pre_pics, budget, room):
    cw, ch, ax, ay = cell
    known = set()
    covers = [_cover(cell, lut[i] if isinstance(lut, list) else lut, known) for i, cell in enumerate(cells)]

    def var(img):
        return [(img[::-1 if vf else 1, ::-1 if hf else 1], hf, vf) for hf in (False, True) for vf in (False, True)]

    def canon(img):
        return min(v.tobytes() for v, *_ in var(img))
    gain = {}
    for i, cv in enumerate(covers):
        for x, y, img in cv:
            if img.shape[0] == 16:
                drawn = sum(bool(img[yy:yy + 8, xx:xx + 8].any()) for yy in (0, 8) for xx in (0, 8))
                gain[canon(img)] = gain.get(canon(img), 0) + (drawn - 1) * shown[i]

    pre = []
    for a in pre_pics:
        img = np.array([[lut[int(p)] if p else 0 for p in row] for row in a], np.uint8)
        pre += [encode_4bpp(img[y:y + 8, x:x + 8]) for x in (0, 8) for y in (0, 8)]

    def build(keep):
        tiles, known, known16 = list(pre), {}, {}
        split = []
        for cv in covers:
            out = []
            for x, y, img in cv:
                if img.shape[0] == 16 and canon(img) not in keep:
                    out += [(x + xx, y + yy, img[yy:yy + 8, xx:xx + 8]) for yy in (0, 8) for xx in (0, 8)
                            if img[yy:yy + 8, xx:xx + 8].any()]
                else:
                    out.append((x, y, img))
            split.append(out)
        for cv in split:                              # 16x16 pictures first: each at a multiple of 4
            for x, y, img in cv:
                if img.shape[0] != 16 or any(v.tobytes() in known16 for v, *_ in var(img)):
                    continue
                known16[img.tobytes()] = len(tiles)
                for q in (img[:8, :8], img[8:, :8], img[:8, 8:], img[8:, 8:]):
                    kb = encode_4bpp(q)
                    known.setdefault(kb, len(tiles))
                    tiles.append(kb)
        maps = []
        for cv in split:
            pieces = []
            for x, y, img in cv:
                if img.shape[0] == 16:
                    n, hf, vf = next((known16[v.tobytes()], hf, vf) for v, hf, vf in var(img)
                                     if v.tobytes() in known16)
                    size = 1
                else:
                    hit = next(((known[encode_4bpp(v)], hf, vf) for v, hf, vf in var(img) if encode_4bpp(v) in known),
                               None)
                    if hit is None:
                        kb = encode_4bpp(img)
                        known[kb] = len(tiles)
                        tiles.append(kb)
                        hit = (known[kb], False, False)
                    n, hf, vf = hit
                    size = 0
                vt = n // 32 * 32 + n % 2 * 16 + n % 32 // 2      # archive tile n -> VRAM tile of the page grid
                pieces.append(struct.pack("<hhHB", x - ax + PIECE_X, y - ay + PIECE_Y, vt,
                                          0x20 | size | (0x40 if hf else 0) | (0x80 if vf else 0)))
            if not pieces:
                pieces.append(struct.pack("<hhHB", 0x4000, 0, 0, 0x20))
            maps.append(bytes([len(pieces)]) + b"".join(pieces))
        return tiles, maps
    keep = set()
    tiles, maps = build(keep)
    if not room:
        budget = min(budget, -(-len(tiles) // 32) * 32)   # no more OBJ pages than the 8x8 cut needs
    for c in sorted(gain, key=lambda c: -gain[c]):
        if gain[c] <= 0:
            break
        t2, m2 = build(keep | {c})
        if len(t2) <= budget:
            keep.add(c)
            tiles, maps = t2, m2
    return tiles, maps


def _pieces(m):
    return [struct.unpack_from("<hhHB", m, 1 + 7 * i) for i in range(m[0])]


def _cells(sheet, w=32):
    a = np.asarray(Image.open(os.path.join(ASSETS, sheet + ".png")).convert("RGBA"))
    return [np.ascontiguousarray(a[:, i * w:(i + 1) * w]) for i in range(a.shape[1] // w)]


W3_DATA = {}                     # stage-local kind -> dict(table: its poses' table in $7F, maps: their pieces)
W3_FIRSTS = {}                   # a streamed kind's first pose mapping (w3_blocks; put_poses checks it)


def w3_blocks(rb):
    """World 3's streamed poses and shots (asm/w3en.asm st_tick, fx_put), in their stage's block of $7F (features/unpack.py).
    A streamed pose: [its tiles, columns, its pieces' bank, its pieces, 0] (8 bytes; the pieces' address by w3_pointers); its tiles
    2 columns at a time, 2 of the upper row then 2 of the lower one. A shot's picture: [pieces, (dx + 16, dy + 32, tile, flips,
    size) ...] as a Grein's copies'. Returns asm/w3en.asm's defines."""
    # a picture of no piece, in a bank where SB5's OAM builder finds the WRAM too (as every mapping)
    W3_DATA["empty"] = rb.alloc(["objmap3", "objmap2", "objmap"], b"\0", "World 3: a streamed enemy before its first pose: no piece") & 0x3FFFFF | 0x800000
    defs = {}
    for st in sorted(LOCAL):
        blob, fix, tabs = bytearray(), [], {}
        for name in LOCAL[st]:
            k = LOCAL_KINDS[name]
            if not k.get("stream"):
                continue
            sheet, _, half = k["stream"]
            lut, cells, poses = _group_colors(k["pal"])[1], _cells(sheet), []
            for c in cells:
                twin = next((j for j, d in enumerate(cells[:len(poses)]) if np.array_equal(d[:, ::-1], c)), None)
                if twin is not None:            # (an earlier pose mirrored: its tiles)
                    at, cols, m = poses[twin]
                    m = bytes([m[0]]) + b"".join(struct.pack("<hhHB", 2 * (PIECE_X + 8) - x - (16 if a & 1 else 8), y, t, a ^ 0x40)
                                                 for x, y, t, a in _pieces(m))
                    poses.append((at, cols, m))
                    continue
                tiles, maps = _big(k["cell"], [c], lut, [1], [], 2 * half, True)
                cols = (len(tiles) + 3) // 4 * 2
                if cols > half:
                    raise BuildError(f"SB1 enemy {name}: a pose of {len(tiles)} tiles ({half} columns at most)")
                tiles += [bytes(32)] * (2 * cols - len(tiles))
                poses.append((len(blob), cols, maps[0]))
                for i in range(0, len(tiles), 4):
                    blob += tiles[i] + tiles[i + 2] + tiles[i + 1] + tiles[i + 3]
            tabs[name] = len(blob), [m for *_, m in poses]
            for at, cols, _ in poses:
                fix.append(len(blob))
                blob += struct.pack("<HBBHH", at, cols, 0, 0, 0)
        for sheet, shots in W3_FX.items():
            name = next(n for n in LOCAL_KINDS if LOCAL_KINDS[n]["sheet"] == sheet)
            k = LOCAL_KINDS[name]
            if k["local"] != st:
                continue
            _, maps = _kind_big(name, k, _cells(sheet), _group_colors(k["pal"])[1], 0, k["tiles"])
            at = {}
            for c in sorted({c for cs in shots.values() for c in cs}):
                at[c] = len(blob)
                blob += bytes([maps[c][0]]) + b"".join(struct.pack("<BBBBB", x + 16, y + 32, t, a & 0xC0, a & 1) for x, y, t, a in _pieces(maps[c]))
            for shot, cs in shots.items():
                defs["FX" + shot] = st, len(blob)
                for c in cs:
                    fix.append(len(blob))
                    blob += struct.pack("<H", at[c])
        base = unpack.stage_put(st, blob, f"World 3: stage ${st:02X}'s enemies: streamed poses, shots (asm/w3en.asm)")
        for o in fix:                            # (offsets -> addresses)
            blob[o:o + 2] = struct.pack("<H", struct.unpack_from("<H", blob, o)[0] + (base & 0xFFFF))
        unpack.stage_write(st, base, blob)
        n, seen = LOC_MAP_FIRST, set()           # (the mappings in the order `put` adds them)
        for name in LOCAL[st]:
            k = LOCAL_KINDS[name]
            if k["sheet"] not in seen:
                seen.add(k["sheet"])
                n += len(_cells(k["sheet"]))
            if name in tabs:
                W3_FIRSTS[name] = n
                n += len(tabs[name][1])
        W3_DATA.update({n: dict(table=(base & 0xFFFF) + o, maps=m) for n, (o, m) in tabs.items()})
        defs = {d: v if isinstance(v, str) else f"$7F{(base & 0xFFFF) + v[1]:04X}" for d, v in defs.items()}
        print(f"World 3, stage ${st:02X}: streamed poses and shots {len(blob)} bytes, block {len(unpack.STAGE[st])}")
    return defs


def w3_pointers(rb, st, mtable, firsts):
    """The streamed poses' pieces in the stage's mapping table `mtable` -> their tables (w3_blocks)."""
    for name, first in firsts.items():
        d = W3_DATA[name]
        for i in range(len(d["maps"])):
            e = (d["table"] - unpack.UNPACK_BASE & 0xFFFF) + 8 * i
            unpack.STAGE[st][e + 3:e + 6] = bytes([mtable >> 16]) + struct.pack("<H", _w(rb, mtable + 2 * (first - LOC_MAP_FIRST + i)))


def _kind(rb, name, k, map_id):
    if k.get("fx"):
        return _kind_fx(name, k, map_id)
    cw, ch, ax, ay = k.get("cell", (CW, CH, AX, AY))
    sheet = np.asarray(Image.open(os.path.join(ASSETS, k["sheet"] + ".png")).convert("RGBA"))
    cells = [sheet[:, i * cw:(i + 1) * cw] for i in range(sheet.shape[1] // cw)]
    colors = sorted({_bgr(p) for c in cells for p in c.reshape(-1, 4) if p[3]})
    if len(colors) > 15 and not k.get("pal"):
        raise BuildError(f"SB1 enemy {name}: {len(colors)} colors (15 at most)")
    if not colors:
        colors = [0]
    lut = {c: i + 1 for i, c in enumerate(colors)}
    if k.get("pal"):
        colors, lut = _group_colors(k["pal"])
    if k.get("cellpal"):            # (a list: each cell's own)
        lut = [v for g, a, b in k["cellpal"] for v in [_group_colors(g)[1]] * (b - a)]
    if k.get("pre"):
        count = {}
        for p in [_bgr(p) for c in cells for p in c.reshape(-1, 4) if p[3]] + [int(p) for a in PRE[k["pre"]] for p in a.flat if p]:
            count[p] = count.get(p, 0) + 1
        colors, lut = _merge(count, name)
    if k.get("fit"):
        most = k.get("tiles", 64)
        tiles, maps = _kind_big(name, k, cells, lut, map_id, most)
        if len(tiles) > most:
            raise BuildError(f"SB1 enemy {name}: {len(tiles)} tiles ({most} at most)")
        arc = b"".join(tiles) + bytes(32 * (len(tiles) % 2))
        scripts = [] if k.get("stream") else \
            [b"".join(bytes([map_id + c, n]) for c, n in a) + b"\x00\x00" for a in k["anims"]]
        for c, (dx, dy) in k.get("shift", {}).items():
            maps[c] = bytes([maps[c][0]]) + b"".join(struct.pack("<hhHB", x + dx, y + dy, vt, at) for x, y, vt, at in _pieces(maps[c]))
        print(f"SB1 enemy {name}: {len(tiles)} tiles, {sum(m[0] for m in maps)} pieces in {len(maps)} pictures "
              f"({sum(m[1 + 7 * i + 6] & 1 for m in maps for i in range(m[0]))} of them 16x16)")
        return dict(arc=arc, colors=colors, maps=maps, scripts=scripts, tiles=len(tiles))
    tiles, known, maps = [], {}, []

    def flips(idx):
        return [encode_4bpp(idx[::-1 if vf else 1, ::-1 if hf else 1]) for hf in (False, True) for vf in (False, True)]
    for cell in cells:
        pieces = []
        grid = _blocks(cell, 0, 0, lut)
        if k.get("fit"):        # the grid that needs the fewest new tiles (SB1's pieces sit at any height)
            best = None
            for oy in range(8):
                for ox in range(8):
                    g = _blocks(cell, ox, oy, lut)
                    new = {min(flips(i)) for *_, i in g if not any(f in known for f in flips(i))}
                    if best is None or (len(new), len(g)) < best[0]:
                        best = ((len(new), len(g)), g)
            grid = best[1]
        for bx, by, idx in grid:
            hit = None
            for hf in (False, True):
                for vf in (False, True):
                    t = idx[:, ::-1] if hf else idx
                    t = t[::-1] if vf else t
                    kb = encode_4bpp(t)
                    if kb in known and hit is None:
                        hit = (known[kb], hf, vf)
            if hit is None:
                kb = encode_4bpp(idx)
                known[kb] = len(tiles)
                tiles.append(kb)
                hit = (known[kb], False, False)
            n, hf, vf = hit
            vt = n // 32 * 32 + n % 2 * 16 + n % 32 // 2      # archive tile n -> VRAM tile of the page grid
            pieces.append(struct.pack("<hhHB", bx - ax + PIECE_X, by - ay + PIECE_Y, vt,
                                      0x20 | (0x40 if hf else 0) | (0x80 if vf else 0)))
        if not pieces:                  # ($C0:158A loops 256 times on a zero count: one piece far right)
            pieces.append(struct.pack("<hhHB", 0x4000, 0, 0, 0x20))
        maps.append(bytes([len(pieces)]) + b"".join(pieces))
    if not tiles:
        tiles.append(bytes(32))
    if len(tiles) > 64:
        raise BuildError(f"SB1 enemy {name}: {len(tiles)} tiles (64 at most, 2 OBJ pages)")
    arc = b"".join(tiles) + bytes(32 * (len(tiles) % 2))
    scripts = [b"".join(bytes([map_id + c, n]) for c, n in a) + b"\x00\x00" for a in k["anims"]]
    return dict(arc=arc, colors=colors, maps=maps, scripts=scripts, tiles=len(tiles))


# the replaced types' own OBJ tiles (set 8 archives 4, 5 and 8, LZ; each named only by its set 8 entry): the
# first byte of each run stays, SB5's LZ reader reads one byte past the archive before it (3: type 01, 1-1's)
OLD_DATA = [
    ("free_cb_enemies1", 0xCB0462, 2340, 0xA8AC4EF6, "freed SB5 enemy tiles (set 8 archives 4, 5: types 02, 03)"),
    ("free_cb_enemies2", 0xCB12E6, 2017, 0x73FD56C8, "freed SB5 enemy tiles (set 8 archives 7, 8: types 05, 06)"),
    # type 04's (SB5's tank, 1-4 only) 32-color palette: set 8 palette 4, named only by its record (the horned
    # robot takes the 1-4 palette). Its tiles (set 8 archive 6, $CB:0D86) stay: bank $C5's archive table names them
    ("free_81_tankpal", 0xC1893C, 68, 0x2F76E536, "freed SB5 tank palette (set 8 palette 4, 32 colors), bank $81"),
]


def _kind_fx(name, k, map_id):
    """The boss's OBJ effects (KINDS "clownbody", fx): 16 x 16 pictures laid out for 16x16 OBJ (picture j at VRAM
    tile 32 * (j // 8) + 2 * (j % 8) of the kind's page grid: archive tiles TL, BL, TR, BR), its own colors; its
    one mapping is empty (the body is not drawn)."""
    sheet = np.asarray(Image.open(os.path.join(ASSETS, k["sheet"] + ".png")).convert("RGBA"))
    cells = [sheet[:, i * 16:(i + 1) * 16] for i in range(sheet.shape[1] // 16)]
    colors = sorted({_bgr(p) for c in cells for p in c.reshape(-1, 4) if p[3]})
    if len(colors) > 15:
        raise BuildError(f"SB1 enemy {name}: {len(colors)} colors (15 at most)")
    lut = {c: i + 1 for i, c in enumerate(colors)}
    tiles = {}
    for j, cell in enumerate(cells):
        base = 32 * (j // 8) + 4 * (j % 8)
        for n, (y, x) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
            idx = np.zeros((8, 8), np.uint8)
            for yy in range(8):
                for xx in range(8):
                    if cell[y + yy, x + xx, 3]:
                        idx[yy, xx] = lut[_bgr(cell[y + yy, x + xx])]
            tiles[base + n] = encode_4bpp(idx)
    count = max(tiles) + 1
    count += count % 2
    if count > 64:
        raise BuildError(f"SB1 enemy {name}: {len(cells)} pictures need {count} tiles (64 at most)")
    arc = b"".join(tiles.get(n, bytes(32)) for n in range(count))
    maps = [bytes([1]) + struct.pack("<hhHB", 0x4000, 0, 0, 0x20)]      # one piece far right: nothing drawn
    scripts = [b"".join(bytes([map_id + c, n]) for c, n in a) + b"\x00\x00" for a in k["anims"]]
    return dict(arc=arc, colors=colors, maps=maps, scripts=scripts, tiles=count)


# How a tile is stored: without the bitplanes that are the same on all its pixels (format -> {plane: value}): the
# kept pairs of planes as they are sent (16 bytes), plane 2 alone as 8. Format 7 (CMASK) = every plane the same 8
# bytes (silhouettes, color 15). asm/sb1_enemies.asm `decode`.
CONST = [{}, {2: 0, 3: 0}, {2: 1, 3: 0}, {2: 0, 3: 1}, {2: 1, 3: 1}, {3: 0}, {3: 1}]
KEPT = [[p for p in range(4) if p not in c] for c in CONST]
CMASK, CREF, CFILL = 7, 14, 15
# BG palettes CLOWN_PALS, colors 1-15 as (normal, red) BGR: the order tools/clown_palette.py found (a color may be
# in both, or twice); entry 15 of the first one = the silhouettes' white
CLOWN_SLOTS = [
    [(0x0CED, 0x0013), (0x008A, 0x0119), (0x0087, 0x0011), (0x0D11, 0x000C), (0x11B5, 0x0018), (0x32FF, 0x001F),
     (0x0A3B, 0x007F), (0x77BD, 0x053F), (0x6739, 0x001A), (0x6F7B, 0x007F), (0x7FFF, 0x01DF), (0x6739, 0x0119),
     (0x5294, 0x0018), (0x3DEF, 0x0011), (0x7FFF, 0x7FFF)],
    [(0x6416, 0x000C), (0x7FFF, 0x01DF), (0x77BD, 0x053F), (0x6F7B, 0x007F), (0x5AD6, 0x0011), (0x6739, 0x001A),
     (0x7CBF, 0x0012), (0x7D80, 0x000C), (0x5294, 0x0018), (0x3DEF, 0x0011), (0x4400, 0x0013), (0x0011, 0x0011),
     (0x6739, 0x0119), (0x0000, 0x000C), (0x0017, 0x0017)],
]
CLOWN_FACES = 7                  # pictures 0-6 (N O I D E F G)
CLOWN_WHITE = {7: 0, 8: 3, 9: 4, 10: 6}     # white silhouettes of these
CLOWN_SINK = 11                  # pictures 11-22 = picture CLOWN_FACES - 1, n - 10 tile rows lower,
CLOWN_FLOOR = 14                 # cut at this row (the floor)
CLOWN_ROWS, CLOWN_HALF = CLOWN_H // 8, CLOWN_W // 16
WHITE = (0x7FFF, 0x7FFF)


def clown_halves():
    """(the faces' left halves, every picture's): [{(tx, ty): 64 colors (normal, red) or 0}]. Every picture must be
    its left half mirrored."""
    im = np.asarray(Image.open(os.path.join(ASSETS, CLOWN_FRAMES + ".png")).convert("RGBA"))
    if im.shape[1] != CLOWN_PICS * CLOWN_W or im.shape[0] != 2 * CLOWN_H:
        raise BuildError(f"clown: {CLOWN_FRAMES}.png is not {CLOWN_PICS} x 2 pictures of {CLOWN_W} x {CLOWN_H}")
    norm, red = im[:CLOWN_H], im[CLOWN_H:]
    key = [[(_bgr(n), _bgr(r)) if n[3] else 0 for n, r in zip(a, b)] for a, b in zip(norm, red)]
    out = []
    for p in range(CLOWN_PICS):
        x0 = p * CLOWN_W
        if any(row[x0:x0 + CLOWN_W] != row[x0:x0 + CLOWN_W][::-1] for row in key):
            raise BuildError(f"clown: picture {p} is not symmetric (its right half is drawn from the left one)")
        pic = {}
        for ty in range(CLOWN_ROWS):
            for tx in range(CLOWN_HALF):
                t = tuple(key[ty * 8 + y][x0 + tx * 8 + x] for y in range(8) for x in range(8))
                if any(t):
                    pic[tx, ty] = t
        out.append(pic)
    return out[:CLOWN_FACES], out


def _clown_tile(t):
    """(format, palette, bytes) of the smallest exact copy of a tile."""
    if set(t) <= {0, WHITE}:
        return CMASK, 0, bytes(sum((t[y * 8 + x] != 0) << (7 - x) for x in range(8)) for y in range(8))
    best = None
    for f, const in enumerate(CONST):
        if best and 8 * len(KEPT[f]) >= len(best[2]):
            continue
        for p, pal in enumerate(CLOWN_SLOTS):
            lut = {c: i for i, c in reversed(list(enumerate([0] + pal)))
                   if all((i >> pl & 1) == v for pl, v in const.items())}
            if all(c in lut for c in t):
                e = encode_4bpp(np.array([lut[c] for c in t], np.uint8).reshape(8, 8))
                best = f, p, e[:16] + (e[16:] if f == 0 else e[16::2] if 2 in KEPT[f] else b"")
                break
    if best is None:
        raise BuildError("clown: a tile's colors are not all in one of CLOWN_SLOTS (run tools/clown_palette.py)")
    return best


def clown_bg():
    """1-7's clown: the tiles its pictures are made of, each stored once (_clown_tile), and per picture 0-10 its left
    half: per tile row the first column drawn, then a word per cell from there to the middle, row after row:
    bits 12-15 format (CREF: a tile this picture already has, or blank; CFILL: that tile up to the middle), 11
    palette, 0-10 tile / 8 bytes (CREF, CFILL: number in the picture, $7F blank). A picture has at most
    CLOWN_TILES tiles: over that the ones with the fewest pixels are left blank. One bank: table (11 words), rows
    and cells, palettes (normal, red: 2 x 15 words each), tiles."""
    _, pics = clown_halves()
    for n, f in CLOWN_WHITE.items():
        if {c: tuple(1 if k else 0 for k in t) for c, t in pics[f].items()} != \
                {c: tuple(1 if k == WHITE else 2 if k else 0 for k in t) for c, t in pics[n].items()}:
            raise BuildError(f"clown: picture {n} is not picture {f}'s silhouette")
    pool, at, lists, blanks, most = bytearray(), {}, [], [], 0
    for n in range(CLOWN_SINK):
        pic = dict(pics[n])
        while len(set(pic.values())) > CLOWN_TILES:      # the tile with the fewest opaque pixels: blank
            worst = min(pic, key=lambda c: (sum(k != 0 for k in pic[c]), c))
            blanks.append((n, worst, sum(k != 0 for k in pic[worst])))
            del pic[worst]
        rows, words, slot = bytearray(), [], {}
        for ty in range(CLOWN_ROWS):
            xs = [tx for tx in range(CLOWN_HALF) if (tx, ty) in pic]
            first = xs[0] if xs else CLOWN_HALF
            rows.append(first)
            row = [pic.get((tx, ty)) for tx in range(first, CLOWN_HALF)]
            for i, t in enumerate(row):
                if t is None or t in slot:
                    w = 0x7F if t is None else slot[t] | _clown_tile(t)[1] << 11
                    fill = i + 1 < len(row) and all(u == t for u in row[i:])
                    words.append((CFILL if fill else CREF) << 12 | w)
                    if fill:
                        break
                else:
                    f, p, data = _clown_tile(t)
                    if t not in at:
                        at[t] = len(pool) // 8
                        pool += data
                    slot[t] = len(slot)
                    words.append(f << 12 | p << 11 | at[t])
        most = max(most, len(slot))
        lists.append(bytes(rows) + b"".join(struct.pack("<H", w) for w in words))
    if len(pool) // 8 > 0x800:
        raise BuildError("clown: more than 16 KB of tiles")
    table, where = b"", CLOWN_AT + 2 * CLOWN_SINK
    for d in lists:
        table += struct.pack("<H", where & 0xFFFF)
        where += len(d)

    def soft(c):                                         # (normal, red) -> the red softened toward the normal
        n, r = c
        return sum(round(((n >> s) & 31) * (1 - CLOWN_RED) + ((r >> s) & 31) * CLOWN_RED) << s for s in (0, 5, 10))
    palw = b"".join(struct.pack("<H", c[0] if v == 0 else soft(c)) for v in (0, 1) for p in CLOWN_SLOTS for c in p)
    data = table + b"".join(lists) + palw + bytes(pool)
    if CLOWN_AT >> 16 != (CLOWN_AT + len(data) - 1) >> 16:
        raise BuildError("clown: BG2 data crosses a bank")
    _clown_check(pics, data, where + len(palw) - CLOWN_AT, blanks)
    print(f"SB1 clown: {CLOWN_PICS} pictures from {CLOWN_SINK} half faces, {len(at)} tiles in {len(pool)} bytes "
          f"(at most {most} per picture; left blank: "
          + (", ".join(f"picture {n} cell {c} ({k} px)" for n, c, k in blanks) or "none")
          + f"), {len(data)} bytes")
    return dict(table=CLOWN_AT, pal=where, tiles=where + len(palw), pals=[[c[0] for c in p] for p in CLOWN_SLOTS],
                data=data)


def clown_draw(data, pool, n):
    """What asm/sb1_enemies.asm loadpic draws of picture n: {(tx, ty): (palette, 64 color indices)}, left half."""
    k = n - CLOWN_SINK + 1 if n >= CLOWN_SINK else 0
    a = struct.unpack_from("<H", data, 2 * (CLOWN_FACES - 1 if k else n))[0] - (CLOWN_AT & 0xFFFF)
    w = a + CLOWN_ROWS
    out, slots = {}, []
    for ty in range(k, CLOWN_FLOOR if k else CLOWN_ROWS):
        tx = data[a + ty - k]
        while tx < CLOWN_HALF:
            v = struct.unpack_from("<H", data, w)[0]
            w += 2
            f, p = v >> 12, v >> 11 & 1
            if f < CREF:
                o = pool + 8 * (v & 0x7FF)
                if f == CMASK:
                    pl = [list(data[o:o + 8])] * 4
                else:
                    pl = [[data[o + 2 * y + i] for y in range(8)] for i in (0, 1)]
                    for q in (2, 3):
                        pl.append([255 * CONST[f][q]] * 8 if q in CONST[f] else
                                  list(data[o + 16 + q - 2:o + 32:2]) if f == 0 else list(data[o + 16:o + 24]))
                slots.append([sum((pl[q][y] >> (7 - x) & 1) << q for q in range(4))
                              for y in range(8) for x in range(8)])
                if len(slots) > CLOWN_TILES:
                    raise BuildError(f"clown: picture {n} has too many tiles")
                out[tx, ty] = p, slots[-1]
                tx += 1
                continue
            end = CLOWN_HALF if f == CFILL else tx + 1
            if v & 0x7F != 0x7F:
                out.update({(x, ty): (p, slots[v & 0x7F]) for x in range(tx, end)})
            tx = end
    return out


def _clown_check(pics, data, pool, blanks):
    """The stored data drawn again = the sheet, but for the cells left blank."""
    for n, pic in enumerate(pics):
        got = {c: tuple(i and CLOWN_SLOTS[p][i - 1] for i in t) for c, (p, t) in clown_draw(data, pool, n).items()}
        k = n - CLOWN_SINK + 1 if n >= CLOWN_SINK else 0
        src = CLOWN_FACES - 1 if k else n
        lost = {(c[0], c[1] + k) for m, c, _ in blanks if m == src}
        if got != {c: t for c, t in pic.items() if c not in lost}:
            raise BuildError(f"clown: picture {n} is not drawn as the sheet")


def clown_packets(rb, clown):
    """Bake both VRAM buffers for fighting poses. Keep the moving sink on the old decoder."""
    from .. import asar
    bg = clown["bg"]
    packets = {}
    for pose in range(CLOWN_SINK):
        cells = clown_draw(bg["data"], bg["tiles"] - CLOWN_AT, pose)
        for buf in range(2):
            base = 0x3400 + buf * 0x400
            slots, rows = {}, []
            for y in range(CLOWN_ROWS):
                row = [0] * CLOWN_HALF
                for x in range(CLOWN_HALF):
                    if (x, y) in cells:
                        pal, px = cells[x, y]
                        tile = encode_4bpp(np.asarray(px, np.uint8).reshape(8, 8))
                        slot = slots.setdefault(bytes(tile), len(slots))
                        row[x] = 0x2000 | CLOWN_PALS[pal] << 10 | (base // 16 + slot)
                rows.append(struct.pack("<16H", *row, *(v ^ 0x4000 for v in reversed(row))))
            tiles = b"".join(slots)
            if len(slots) > CLOWN_TILES:
                raise BuildError("clown packet exceeds a VRAM buffer")
            def entry(addr, raw):
                return struct.pack("<HHH", 0x84, len(raw), addr) + raw
            payload = b"".join(entry(base+i//2, tiles[i:i+256]) for i in range(0, len(tiles), 256))
            # Each stream can live in a separate bank. Publish complete queue
            # entries in the original order, tiles before the mirrored map.
            packets[2*pose + buf, "P"] = payload + bytes(4)
            payload = b"".join(entry(0x4800 + buf*0x400 + y*32, row) for y, row in enumerate(rows))
            packets[2*pose + buf, "M"] = payload + bytes(4)
    defs = {}
    for (i, kind), data in sorted(packets.items(), key=lambda pair: -len(pair[1])):
        names = [r for r in sorted(rb.regions, key=lambda k: rb.regions[k].free()) if r not in ("unpack", "modes")]
        name = f"1-7: pose {i//2} VRAM queue {kind}, buffer {i%2}"
        addr = unpack.stage_put(0x68, data, name, need=False) or rb.alloc(names, data, name)
        defs[f"{kind}{i}"] = f"${addr:06X}"
    name = max(rb.regions, key=lambda k: rb.regions[k].free())
    start = rb.regions[name].cursor
    runs, syms = asar.assemble_into(rb.d, os.path.join(os.path.dirname(ASM), "clown_packets.asm"),
                                    dict(defs, ORG=f"${start:06X}"))
    out = bytearray(rb.d)
    for pos, data in runs:
        if not off(start) <= pos < pos + len(data) <= off(syms["end"]):
            raise BuildError("clown packet code outside its section")
        out[pos:pos+len(data)] = data
    rb.alloc(name, out[off(start):off(syms["end"])], "1-7: copy precomputed packets into the VRAM queue")
    rb.patch(clown["packets"], b"\x22\xff\xff\xff", b"\x22" + rb.le24(start), "1-7: link fast pose loader")


def clown_alloc(rb, bg):
    """The clown's pictures, once free_c8_sheets exists (build.py, right after bombers.free_stock_sheets)."""
    a = rb.alloc(CLOWN_DATA, bg["data"], f"SB1 clown (1-7's boss): {CLOWN_PICS} BG2 pictures (half faces, shared tiles), palettes")
    if a != CLOWN_AT:
        raise BuildError(f"clown: its pictures went to ${a:06X}, the code reads ${CLOWN_AT:06X}")


def code(rb, bg, po, mount_anims=0, sun=None, shots=None):
    from .. import asar
    from .world1 import NEXT_WORLD
    region = rb.regions[CODE_REGION]
    anims, aid = {}, ANIM_FIRST                          # each kind's first animation (apply() hands them out in order)
    for name in ORDER:
        k = KINDS[name]
        if k.get("page", 0) > MOUNT_PAGE and mount_anims is not None:
            aid += mount_anims                           # (the mounts' before page 5's)
            mount_anims = None
        anims[name] = aid
        aid += len(k["anims"])
    for st, names in LOCAL.items():                      # (stage-local kinds: from ANIM_FIRST again)
        aid = ANIM_FIRST
        for name in names:
            anims[name] = aid
            aid += len(KINDS[name]["anims"])
    runs, syms = asar.assemble_into(rb.d, ASM, {"ORG": f"${region.cursor:06X}",
                                                "ASPRING": f"${anims['spring']:02X}", "APOT": f"${anims['pot']:02X}",
                                                "AFACE": f"${anims['clown']:02X}",
                                                "AUFO": f"${anims['ufo']:02X}", "ABOT": f"${anims['robot']:02X}",
                                                "AHORN": f"${anims['horn']:02X}", "AGUR": f"${anims['gurorin']:02X}",
                                                "CLOWN_TYPE": f"${KINDS['clownbody']['type']:02X}",
                                                "CTAB": f"${bg['table']:06X}", "CPAL": f"${bg['pal']:06X}",
                                                "CTILES": f"${bg['tiles'] & 0xFFFF:04X}", "CSINK": str(CLOWN_SINK),
                                                "CFACE": str(CLOWN_FACES - 1), "CFLOOR": str(CLOWN_FLOOR),
                                                "CPICS": str(CLOWN_PICS),
                                                "CBANK": f"${bg['table'] >> 16:02X}", "CPAL1": str(CLOWN_PALS[0]),
                                                "CPAL2": str(CLOWN_PALS[1]),
                                                "COX": str(CLOWN_CENTER[0]), "COY": str(CLOWN_CENTER[1]),
                                                "APTANK": f"${anims['poyotank']:02X}", "APMOLE": f"${anims['poyomole']:02X}",
                                                "TANK_TYPE": f"${KINDS['poyotank']['type']:02X}",
                                                "POSHOT": f"${po['po_shot']:06X}", "PORND": f"${po['po_rnd']:06X}", "POOK": f"${po['po_ok']:06X}",
                                                "CSTAGE": "$68", "CNEXT": f"${NEXT_WORLD:02X}", **sun_defs(sun)})
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"sb1_enemies.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(CODE_REGION, bytes(out[off(start):off(end)]), "SB1 enemies: routines, 1-7's clown (asm/sb1_enemies.asm)")
    from . import world2
    reg = rb.regions[W24_REGION]
    ktiles, kseq, kpic = (rb.alloc(["c0_pad", "free_c7_sheets", W24_REGION], d, f"3-2: a Grein's copies: {n}")   # (read long)
                          for d, n in zip(copies_data(), ("their OBJ page", "a picture a frame", "pictures")))
    runs, wsyms = asar.assemble_into(rb.d, W24_ASM, {
        "ORG": f"${reg.cursor:06X}", "ARED": f"${anims['redmech']:02X}", "AMUN": f"${anims['munchie']:02X}",
        "ABLK": f"${anims['blocker']:02X}", "STAGE": f"${world2.GATE4_STAGE:02X}", "WAIT": str(world2.HIDDEN_WAIT),
        "SHIELD": str(world2.HIDDEN_SHIELD), "FAR": str(world2.HIDDEN_FAR), "ROBO": f"${ROBODASH:02X}",
        "AFIRST": f"${KINDS['redmech']['type']:02X}", "APIKA": f"${anims['pikarin']:02X}", "AKURA": f"${anims['kuragarin']:02X}",
        "AROK": f"${anims['rockun']:02X}", "AGRE": f"${anims['grein']:02X}", "AGAS": f"${anims['gashin']:02X}",
        "AROCK": f"${KINDS['rockun']['type']:02X}", "AGASHIN": f"${KINDS['gashin']['type']:02X}", "AGREIN": f"${KINDS['grein']['type']:02X}",
        "ATOAD": f"${anims['toad']:02X}", "AFLO": f"${anims['flower']:02X}", "ASLI": f"${anims['slime']:02X}",
        "TFLOWER": f"${KINDS['flower']['type']:02X}", "TSLIME": f"${KINDS['slime']['type']:02X}",
        "TOADT": ",".join(str(v) for v in toad_tables()[0]), "TOADH": ",".join(str(v) for v in toad_tables()[1]), "TOADN": str(TOAD_AIR),
        "KTILES": f"${ktiles:06X}", "KSEQ": f"${kseq:06X}", "KPIC": f"${kpic:06X}", "LIGHT": f"${world2.LIGHT:06X}",
        **w3e_defs(anims), **(shots or {})})
    start, end = reg.cursor, wsyms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"w24.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(W24_REGION, bytes(out[off(start):off(end)]), "2-4: its enemies, hidden in soft blocks (asm/w24.asm)")
    SYMS.update(wsyms, cart_anim=anims["cart"], leap_anim=anims["leap"])          # (asm/w3stage.asm: 3-2's mine cart)
    syms = dict(syms, **{k: v for k, v in wsyms.items() if k != "end"})
    return syms


HOP_AIR = 30                     # Unity's BiironMovementController: a jump of 0.5 s, 0.75 tiles high, over 2 cells
KOR_AIR = 48                     # KorobokkuruMovementController: 0.8 s eased out (quad), 1.25 tiles high, over 2 cells


def w3e_defs(anims):
    """asm/w3en.asm's tables, a byte per stage-local type from W3E_FIRST (LOCAL_KINDS), then the IceTower's small ones (MINI)."""
    import math
    by = {k["type"]: (n, k) for n, k in LOCAL_KINDS.items()}
    if sorted(by) != list(range(W3E_FIRST, W3E_FIRST + len(by))):
        raise BuildError("SB1 enemies: the stage-local types must follow each other")
    rows = [by[t] for t in sorted(by)] + [("mini", dict(LOCAL_KINDS["icetower"], stream=None, speed=1))]
    anims = dict(anims, mini=anims["icetower"] + 11)

    def col(f, most=256):
        vals = [f(n, k) for n, k in rows]
        if not all(0 <= v < most for v in vals):
            raise BuildError(f"SB1 enemies: w3en.asm table out of range: {vals}")
        return ",".join(str(v) for v in vals)

    def jump(n, high, at):
        at = [round(32 * at(f / n)) for f in range(n + 1)]
        return (",".join(str(v) for v in [0] + [b - a for a, b in zip(at, at[1:])]),
                ",".join(str(round(high * math.sin(math.pi * f / n))) for f in range(n + 1)))
    hop, kor = jump(HOP_AIR, 12, lambda f: f), jump(KOR_AIR, 20, lambda f: 1 - (1 - f) ** 2)

    def stream(n, k, i):
        return (k.get("stream") or (0, 0, 0))[i]
    return {"TW3": f"${W3E_FIRST:02X}", "TICE": f"${LOCAL_KINDS['icetower']['type']:02X}",
            "W3EP0": col(lambda n, k: max(1, k["first"] // 4)), "W3EP": col(lambda n, k: max(1, k["wait"] // 4)),
            "W3EL1": col(lambda n, k: k["part"]), "W3ESP": col(lambda n, k: round(k["speed"] * 16 * 256 / 60)),
            "W3EWALK": col(lambda n, k: anims[n]), "HOPN": str(HOP_AIR), "HOPT": hop[0], "HOPH": hop[1],
            "KORN": str(KOR_AIR), "KORT": kor[0], "KORH": kor[1],
            # (a streamed kind: its poses' table, its first pose's mapping, its place: first tile, columns of a half)
            "W3ESTAB": col(lambda n, k: W3_DATA[n]["table"] if stream(n, k, 2) else 0, 65536),
            "W3EMAP": col(lambda n, k: W3_FIRSTS[n] if stream(n, k, 2) else 0),
            "W3ETILE": col(lambda n, k: stream(n, k, 1) // 16 * 32 + stream(n, k, 1) % 16), "W3EHALF": col(lambda n, k: stream(n, k, 2)),
            "W3EMPTY": f"${W3_DATA['empty']:06X}"}


TOAD_AIR = 90                    # Unity's FrogEnemyMovementController: 1.5 s over 2 cells, 2 tiles high


def toad_tables():
    """(pixels forward on each frame 0-90: 32 eased out (quad), height on frames 0-45: the rest mirrored) of a Frog's jump."""
    import math
    at = [round(32 * (1 - (1 - f / TOAD_AIR) ** 2)) for f in range(TOAD_AIR + 1)]
    step = [0] + [b - a for a, b in zip(at, at[1:])]
    if sum(step) != 32 or max(step) > 1:
        raise BuildError("a Frog's jump goes over a pixel a frame")
    return step, [round(32 * math.sin(math.pi * f / TOAD_AIR)) for f in range(TOAD_AIR // 2 + 1)]


def sun_defs(sun):
    """asm/sb1_enemies.asm's Sun Mask defines (features/sunmask.py; Unity's SunMaskBoss numbers in frames / pixels:
    a unit = 16 px, 60 frames a second)."""
    from . import sunmask, world2
    a = sun["at"]
    from . import world3
    d = dict(SSTAGE=world2.STAGE7, SNEXT=world2.NEXT_WORLD, W3ENTER=world3.SYMS["w3_enter"], W3STAGE=f"${world3.FIRST:02X}", CORE0=f"${16 * world3.CORES[0][0][1] + world3.CORES[0][0][0]:02X}", CORE1=f"${16 * world3.CORES[1][0][1] + world3.CORES[1][0][0]:02X}", SDATA=a & 0xFFFF, SBANK=a >> 16, SLONG=a,
             SHP=10,                 # Unity's life
             SDOWNT=120, SYTOP=0xD0, SX0=0x78, SY0=0x58,     # 2 s coming down (its intro flow, half Unity's speed: the owner's)
             SDOWN=((0x58 + 0x30) << 8) // 120,
             SINTRO=180, SSPIN=120,  # 1 s still, the eyes turn round in 64 frames, then the rest
             SVXY=0x79,              # 2.5 units / s on the diagonal: 0.47 px a frame on each axis
             SXLO=0x28, SXHI=0xC8, SYLO=0x28, SYHI=0xB0,   # its bounce: a cell further each way, 2 up (the owner's)
             SEVERY=300, SHOLD=60,   # a wink or a kiss every 5 s, its face 1 s
             SHURT=30, SINV=120, SDIE=300, SOUT=60, SRAD=32, SBRAD=41,   # touch: a circle of 2 units (Unity's), bombs + 9
             SFRZ=60, SARAD=20, SACIRC=157, SACSTEP=418, SACHT=300, SASTOP=60, SARET=5,   # angry (Unity's AngryRoutine): 1 s,
             SATMIN=233, SAVNEAR=85, SAVMIN=102,  # a circle of 1.25 units at 3 / s, 5 s after it (2.25 units / s,
                                                  # 220 deg / s; near it x 0.55 / x 0.35, 1.5 units / s at least), 1 s
             SSTAR=8, SSTARD=6, SV=0x199, SVD=0x121,  # stars: 0.5 units out, 6 units / s
             SHDY=0, SHLIFE=360, SHV=0x99, SHVD=0x6C,  # the heart: 2.25 units / s, 6 s
             SEYEX=12, SEYEY=3, SEYEUP=6, SEYEUPH=5, SEYEXH=14, SBLINK=44, SBLKN=6, TEYE=40, TEYEHURT=46, THEART=34,     # sun_fx cells 12-15, 9-11 (tile 32 (j / 8) + 2 (j % 8))
             PWALK=sunmask.WALK, PHURT=sunmask.HURT, PWINK=sunmask.WINK, PKISS=sunmask.KISS, PANGRY=sunmask.ANGRY, PCLOSED=sunmask.CLOSED, SCOLS=2 * sunmask.FACES,
             SOX=sunmask.CENTER[0], SOY=sunmask.CENTER[1],
             SJINGLE=world2.START6_MUSIC, SJMAX=400,   # its descent: when the start jingle is over (SB5's music request)
             MAGT=sun["mag"], MAGC=sun["mag"] + 2048, MAGS=sun["mag"] + 2048 + 30, MAGW=sun["magwait"],
             VSTAGE=world3.VENUS["stage"], VNEXT=world3.VENUS["next"],
             VHP=11)                 # 3-8's Freezer Venus (asm/venus.asm): Unity's life (HARD 14, HARDCORE 12: modes.asm)
    return {k: (f"${v:X}" if k in ("SDATA", "SBANK", "SLONG", "SSTAGE", "SNEXT", "W3ENTER", "SDOWN", "MAGT", "MAGC", "MAGS", "VSTAGE", "VNEXT")
                else str(v))
            for k, v in d.items()} | sun["ven"]


def _record(rb, t, old, new, label):
    if t < 0x40:
        rb.patch(RECORDS + 16 * (t - 1), old, new, label)
    else:
        EXTRA_TYPES[t] = new + b"\x00"


def _grow_set8(rb):
    """Set 8's archive table (bank $E3) copied with one more entry, W24_ARC (RoboDash's flags; size and data set by apply)."""
    at = 0xE30000 + _w(rb, 0xC01C96 + 2 * 8)
    if at != 0xE3BF80 or W24_ARC != SET8_ARCS + 1:
        raise BuildError("SB1 enemies: set 8's archive table is not SB5's")
    tab = bytes(rb.d[off(at):off(at) + 8 * SET8_ARCS])
    more = 7 + len(LOC_ARCS) + 1                  # (+ the Freezer Venus's, VEN_ARC)
    if LOC_ARCS != list(range(0x40, 0x40 + len(LOC_ARCS))) or VEN_ARC != 0x40 + len(LOC_ARCS):
        raise BuildError("SB1 enemies: the stage-local archives must follow $3F")
    a = rb.alloc("e3_tables", tab + tab[8 * (0x11 - 1):8 * 0x11] * more,
                 f"set 8 archive table + 2-4's / 2-5's enemies, 2-7's Sun Mask, 3-2's / 3-1's / World 3's enemies, 3-8's boss (ids $39-${0x38 + more:02X})")
    rb.patch(0xC01C96 + 2 * 8, b"\x80\xbf", rb.le16(a & 0xFFFF), f"set 8 archive table: {more} more entries")


NEW_PAL_DATA = {}                # set 8 palette id (NEW_PALS) -> its entry (apply; grow_pals writes them)
LOCAL_PAL_DATA = {}              # (stage, set 8 palette id) -> a stage-local kind's colors (apply)
PAL_REGIONS = ["free_81_stage2", "free_81_stage45", "free_81", "free_81_tankpal", "bank81"]


def grow_pals(rb):
    """Set 8's palette table (bank $81) copied with NEW_PALS after it, and their colors (after sb1_stages: bank $81's
    regions it frees have room; bank81 itself is the world map's). SB5's table is freed."""
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 8)
    if pt != 0x818862 or sorted(NEW_PAL_DATA) != list(range(SET8_PALS + 1, SET8_PALS + 1 + len(NEW_PALS))):
        raise BuildError("SB1 enemies: set 8's palette table is not SB5's")
    tab = bytes(rb.d[off(pt):off(pt) + 2 * SET8_PALS])
    # (the table in stage 2's old palette, the colors in the smallest rooms: bank81 and free_81 keep room for the
    # world map's 396-byte table and 2-4's palettes)
    a = rb.alloc(PAL_REGIONS, tab + bytes(2 * len(NEW_PAL_DATA)),
                 f"set 8 palette table + 2-5's enemies, 2-7's Sun Mask (ids ${SET8_PALS + 1:02X}-${SET8_PALS + len(NEW_PAL_DATA):02X})")
    rb.patch(0xC00379 + 2 * 8, b"\x62\x88", rb.le16(a & 0xFFFF), f"set 8 palette table: {len(NEW_PAL_DATA)} more entries")
    # SB5's table: read only through that pointer (its entries as this build left them: the copy has them)
    rb.free_old("free_81_set8pal", pt, len(tab), zlib.crc32(tab), "freed SB5 set 8 palette table (copied with 2-5's)")
    for k, i in enumerate(sorted(NEW_PAL_DATA)):        # (3-2's in the rooms left: free_81 keeps 196 bytes for 2-4's)
        e = rb.alloc(["free_81_stage2", "free_81_set8pal", "free_81_pal0c"] if i >= W32_PAL else PAL_REGIONS[1:], NEW_PAL_DATA[i], f"2-5's enemies / 2-7's boss: OBJ palette (set 8 palette ${i:02X})")
        rb.d[off(a) + 2 * SET8_PALS + 2 * k:off(a) + 2 * SET8_PALS + 2 * k + 2] = rb.le16(e & 0xFFFF)


def relocate_types(rb):
    """The enemy records ($C3:005C, types 1-$3F) copied with EXTRA_TYPES after them, read there by SB5's 4 readers
    (last thing in the build: every in-place change of a record is in the copy)."""
    if sorted(EXTRA_TYPES) != list(range(0x40, 0x40 + len(EXTRA_TYPES))):
        raise BuildError("SB1 enemies: new types must follow $3F")
    tab = bytes(rb.d[off(RECORDS):off(RECORDS) + 16 * 0x3F]) + b"".join(EXTRA_TYPES[t] for t in sorted(EXTRA_TYPES))
    a = rb.alloc([W24_REGION, "free_de_battle2", "c2", "bulk"], tab, f"enemy records, types 1-${0x3F + len(EXTRA_TYPES):02X}")
    for at, opc in ((0xC3000A, 0xBF), (0xC3003E, 0xBF), (0xC34284, 0xBF), (0xC34D57, 0xBF)):
        rb.patch(at, bytes([opc, 0x5C, 0x00, 0xC3]), bytes([opc]) + rb.le24(a), "enemy records: the copy with types $40 on")
    return a


def apply(rb, po, mounts):
    """Archives, palettes, records, tables; returns the asm defines for asm/bombers.asm."""
    for name, start, size, crc, purpose in OLD_DATA:      # (the new archives go there first)
        rb.free_old(name, start, size, crc, purpose)
    bg = clown_bg()
    from . import sunmask
    sun = sunmask.sun_bg()
    sun["at"] = unpack.stage_put(0x6A, sun["data"], f"2-7's Sun Mask: {sunmask.FACES} BG2 faces ({sun['tiles']} tiles 8 x 8, "
                         f"flipped ones shared), colors")
    print(f"Sun Mask: {sun['tiles']} tiles, per face {sun['per_face']}, colors {sun['colors']}, merged {len(sun['merged'])}")
    from . import venus                                  # 3-8's boss: its pictures, OBJ sets (asm/venus.asm)
    sun["ven"] = venus.build(rb)
    mag = sunmask.magnet()
    sun["mag"], sun["magwait"] = unpack.stage_put(0x6A, mag["data"], "2-7's end: the Magnet Bomber's death (64 OBJ tiles, "
                                          "its colors, its steps)"), mag["wait"]
    shots = w3_blocks(rb)
    syms = code(rb, bg, po, len(mounts["scripts"]), sun, shots)
    _grow_set8(rb)
    arc_tab = 0xE30000 + _w(rb, 0xC01C96 + 2 * 8)
    pal_tab = 0x810000 + _w(rb, 0xC00379 + 2 * 8)
    base_rec = bytes(rb.d[off(RECORDS + 16 * (BASE_TYPE - 1)):off(RECORDS + 16 * (BASE_TYPE - 1)) + 15])
    pages, all_scripts, info = tuple([] for _ in range(PAGES)), [], {}
    sheets = {}                                          # sheet -> (its first mapping, archive, palette)
    groups = {}                                          # palette group -> set 8 palette of its first kind
    anim_page = [None] * PAGES                           # each page's first animation
    from . import poyo                                   # the mounts Tank and Mole: type 7 objects too

    def add_mounts():
        pages[MOUNT_PAGE].extend(mounts["maps"])
        anim_page[MOUNT_PAGE] = ANIM_FIRST + len(all_scripts)
        poyo.anims(rb, anim_page[MOUNT_PAGE], po)
        all_scripts.extend(b"".join(bytes([MAP_FIRST + m, n]) for m, n in a) + b"\x00\x00" for a in mounts["scripts"])
    firsts = {}                                          # a streamed kind's first pose mapping

    def put_poses(name, k, all_maps, scripts, mfirst, sheet_first):
        """A streamed kind's poses after the mappings so far, its animations."""
        if k.get("stream"):
            firsts[name] = f = mfirst + len(all_maps)
            if f != W3_FIRSTS[name]:
                raise BuildError(f"SB1 enemy {name}: its poses' mappings start at {f}, not {W3_FIRSTS[name]}")
            all_maps += W3_DATA[name]["maps"]
            scripts += [b"".join(bytes([sheet_first + c - 100 if c >= 100 else f + c, n]) for c, n in a) + b"\x00\x00" for a in k["anims"]]

    def put(name, k, all_maps, scripts, mfirst):
        rec = RECORDS + 16 * (k["type"] - 1)
        old = base_rec if k["type"] >= 0x40 else bytes(rb.d[off(rec):off(rec) + 15])
        arc_id, pal_id = k.get("use", (old[0], old[1]))
        if k["sheet"] in sheets:                         # a second kind on the same sheet: its maps, archive, palette
            first, a0, p0 = sheets[k["sheet"]]
            if a0 != arc_id or p0 != pal_id and not k.get("cellpal"):
                raise BuildError(f"SB1 enemy {name}: shares {k['sheet']} but not its archive / palette")
            built = _kind(rb, name, k, first)
            if name == "leap":
                SYMS["leap_maps"] = [built["maps"][c] for c in (16, 17, 18)]      # (asm/w3stage.asm leap_oam)
            if name == "toad":
                SYMS["shadow_map"] = built["maps"][W31_SHADOW]                    # (asm/w3stage.asm toad_oam)
                im = np.asarray(Image.open(os.path.join(ASSETS, k["sheet"] + ".png")).convert("RGBA"))[..., 3]
                SYMS["toad_ground"] = [(built["maps"][c], int(np.nonzero(im[:, c * k["cell"][0]:(c + 1) * k["cell"][0]].any(1))[0][-1])
                                        - k["cell"][3] + PIECE_Y)
                                       for c in (2, 3, 4)]      # pictures on the ground, their lowest lines (features/w3water.py)
            if pal_id != p0 and k["pal"] not in groups and pal_id in NEW_PALS and pal_id not in NEW_PAL_DATA:     # its own colors
                groups[k["pal"]] = pal_id
                stock = 0x810000 + _w(rb, pal_tab + 2 * (0x0F - 1))
                cols = [_w(rb, stock + 4)] + built["colors"] + [0] * (15 - len(built["colors"]))
                NEW_PAL_DATA[pal_id] = struct.pack("<HH", _w(rb, stock), 16) + b"".join(struct.pack("<H", c) for c in cols)
            anim = ANIM_FIRST + len(scripts)
            new = bytes([arc_id, pal_id]) + base_rec[2:4] + bytes([anim + k.get("start", 0)]) + base_rec[5:]
            if k.get("routine") in syms:                     # own actor routine
                r = syms[k["routine"]]
                new = new[:9] + bytes([r & 0xFF, r >> 8 & 0xFF, r >> 16]) + new[12:]
            new = new[:14] + bytes([k.get("hits", new[14])])
            _record(rb, k["type"], old, new, f"SB1 enemy {name}: type ${k['type']:02X} record (type 01's walk, {k['sheet']})")
            scripts += built["scripts"]
            put_poses(name, k, all_maps, scripts, mfirst, first)
            info[name] = dict(type=k["type"], tiles=built["tiles"], frames=0, colors=len(built["colors"]))
            return
        sheets[k["sheet"]] = (mfirst + len(all_maps), arc_id, pal_id)
        built = _kind(rb, name, k, mfirst + len(all_maps))
        own_pal = k.get("pal") not in groups
        if k.get("pal"):
            pal_id = groups.setdefault(k["pal"], pal_id)
        # archive (set 8): same VRAM / flags, new size and source
        e = arc_tab + 8 * (arc_id - 1)
        a = rb.alloc((["stream_ec", "stream_ed", "music_fd"] if k.get("local") else [])        # (World 3's own: banks with room)
                     + [n for n, *_ in OLD_DATA if n.startswith("free_cb")] + ["stream_ee", "bulk"], lz.compress(built["arc"]),
                     f"SB1 enemy {name}: OBJ tiles (set 8 archive {arc_id}, LZ)")
        rb.patch(e + 2, bytes(rb.d[off(e + 2):off(e + 7)]), struct.pack("<H", len(built["arc"])) + a.to_bytes(3, "little"),
                 f"SB1 enemy {name}: set 8 archive {arc_id}")
        # palette (set 8, bank $81): [dest, 16, colors]
        pt = pal_tab + 2 * (pal_id - 1)
        stock = 0x810000 + _w(rb, pal_tab + 2 * (0x0F - 1) if pal_id in NEW_PALS else pt)   # (new: palette $0F's dest)
        size = 8 if k.get("colors8") else 16
        if len(built["colors"]) > size - 1:
            raise BuildError(f"SB1 enemy {name}: {len(built['colors'])} colors ({size - 1} at most)")
        cols = [_w(rb, stock + 4)] + built["colors"] + [0] * (size - 1 - len(built["colors"]))
        data = struct.pack("<HH", _w(rb, stock), size) + b"".join(struct.pack("<H", c) for c in cols)
        if _w(rb, stock + 2) != size:
            raise BuildError(f"SB1 enemy {name}: set 8 palette {pal_id} is not a {size}-color entry")
        if k.get("local"):                            # (a stage's own colors: asm/bombers.asm pal_lookup reads them on that stage;
            LOCAL_PAL_DATA[(k["local"], pal_id)] = data   # the table entry keeps the first stage's)
            NEW_PAL_DATA.setdefault(pal_id, data)
        elif k.get("pal_stage"):                      # (3-8's boss: a stage-local palette too, its mappings the common ones)
            LOCAL_PAL_DATA[(k["pal_stage"], pal_id)] = data
        elif pal_id in NEW_PALS:                      # (the table grows later: grow_pals)
            NEW_PAL_DATA[pal_id] = data
        elif own_pal and pal_id == W24_PAL:              # (its old data is freed by world2: new data)
            a = rb.alloc(["free_81_tankpal", "bank81"], data, f"SB1 enemy {name}: OBJ palette (set 8 palette {pal_id})")
            rb.patch(pt, bytes(rb.d[off(pt):off(pt) + 2]), rb.le16(a & 0xFFFF), f"SB1 enemy {name}: set 8 palette {pal_id}")
        elif own_pal:
            rb.patch(stock, bytes(rb.d[off(stock):off(stock) + len(data)]), data,
                     f"SB1 enemy {name}: OBJ palette (set 8 palette {pal_id}, in place)")
        # record: type 01's, with this kind's archive, palette, animations (shown from its creation: `start`)
        anim = ANIM_FIRST + len(scripts)
        new = bytes([arc_id, pal_id]) + base_rec[2:4] + bytes([anim + k.get("start", 0)]) + base_rec[5:]
        if k.get("routine") in syms:                         # own actor routine (it runs $C3:4B5A itself)
            r = syms[k["routine"]]
            new = new[:9] + bytes([r & 0xFF, r >> 8 & 0xFF, r >> 16]) + new[12:]
        new = new[:14] + bytes([k.get("hits", new[14])])
        _record(rb, k["type"], old, new, f"SB1 enemy {name}: type ${k['type']:02X} record (type 01's walk, own pictures)")
        all_maps += built["maps"]
        scripts += built["scripts"]
        put_poses(name, k, all_maps, scripts, mfirst, sheets[k["sheet"]][0])
        info[name] = dict(type=k["type"], tiles=built["tiles"], frames=len(built["maps"]), colors=len(built["colors"]),
                          rec=rec)

    for name in ORDER:
        k = KINDS[name]
        if k.get("page", 0) > MOUNT_PAGE and anim_page[MOUNT_PAGE] is None:
            add_mounts()
        all_maps = pages[k.get("page", 0)]
        if anim_page[k.get("page", 0)] is None:
            anim_page[k.get("page", 0)] = ANIM_FIRST + len(all_scripts)
        put(name, k, all_maps, all_scripts, MAP_FIRST)
    if anim_page[MOUNT_PAGE] is None:
        add_mounts()
    local = {}                                           # stage -> its own mappings and animations
    for st in sorted(LOCAL):
        maps, scripts = [], []
        for name in LOCAL[st]:
            put(name, KINDS[name], maps, scripts, LOC_MAP_FIRST)
        if LOC_MAP_FIRST + len(maps) > 0x100 or ANIM_FIRST + len(scripts) > ANIM_END:
            raise BuildError(f"SB1 enemies: stage ${st:02X}: too many mappings / animations")
        mtable = _table(rb, maps, f"stage ${st:02X}'s own enemies: T 7 mappings from ${LOC_MAP_FIRST:02X}")
        w3_pointers(rb, st, mtable, {n: f for n, f in firsts.items() if n in LOCAL[st]})
        local[st] = (mtable,
                     _table(rb, scripts, f"stage ${st:02X}'s own enemies: T 7 animations from ${ANIM_FIRST:02X}"))
        print(f"SB1 enemies, stage ${st:02X}: {len(maps)} mappings, {len(scripts)} animations of its own")
    rec = RECORDS + 16 * (ROBODASH - 1) + 9               # 2-4's RoboDash: hidden in a block first (asm/w24.asm)
    rb.patch(rec, b"\x5a\x4b\xc3", rb.le24(syms["w24_robo"]), "2-4: RoboDash (type $0F) hidden in a soft block first")
    print(f"SB1 enemies: animations ${ANIM_FIRST:02X}-${ANIM_FIRST + len(all_scripts) - 1:02X} (of ${ANIM_END - 1:02X}), "
          f"mappings per page {[len(m) for m in pages]} (of {0x100 - MAP_FIRST})")
    if max(MAP_FIRST + len(m) for m in pages) > 0x100 or ANIM_FIRST + len(all_scripts) > ANIM_END:
        raise BuildError("SB1 enemies: too many mappings / animations")
    mt = _table(rb, pages[0], f"SB1 enemies: T 7 mappings from ${MAP_FIRST:02X}")
    mts = [mt] + [_table(rb, pages[n], f"SB1 enemies: T 7 mappings from ${MAP_FIRST:02X}, page {n} (animations from "
                                      f"${anim_page[n]:02X})") for n in range(1, PAGES)]
    at = _table(rb, all_scripts, f"SB1 enemies: T 7 animations from ${ANIM_FIRST:02X}")
    defs = {"ENMAP": f"${mt >> 16:02X}", "ENMAPBASE": f"${(mt - 2 * (MAP_FIRST - 1)) & 0xFFFF:04X}",
            "ENMAPFIRST": f"${MAP_FIRST:02X}", "ENANIM": f"${at >> 16:02X}",
            "ENANIMBASE": f"${(at - 2 * (ANIM_FIRST - 1)) & 0xFFFF:04X}", "ENANIMFIRST": f"${ANIM_FIRST:02X}",
            **{d: v for n in range(1, PAGES) for d, v in (
                (f"ENMAP{n + 1}", f"${mts[n] >> 16:02X}"),
                (f"ENMAPBASE{n + 1}", f"${(mts[n] - 2 * (MAP_FIRST - 1)) & 0xFFFF:04X}"),
                (f"ENANIM{n + 1}", f"${anim_page[n]:02X}"))}}
    # stage-local tables: 6 bytes a stage from LOCST (mapping table bank, base; animation table bank, base; bank 0 = none)
    pstages = set(local) | {k["pal_stage"] for k in KINDS.values() if k.get("pal_stage")}     # (+ 3-8: its boss's colors)
    lo, hi = min(pstages), max(pstages)
    tab = b"".join(struct.pack("<BHBH", m >> 16, (m - 2 * (LOC_MAP_FIRST - 1)) & 0xFFFF, a >> 16, (a - 2 * (ANIM_FIRST - 1)) & 0xFFFF)
                   if (m, a) != (0, 0) else bytes(6) for m, a in (local.get(st, (0, 0)) for st in range(lo, hi + 1)))
    lt = rb.alloc([W24_REGION, "bulk"], tab, "stage-local enemies: their tables, a stage each (asm/bombers.asm enemy_map)")
    # their colors (asm/bombers.asm pal_lookup, set 8 ids LOC_PAL / + 1 on their stage): a word a stage (0 = none), then each
    # stage's 2-word palette table and the colors, in one bank
    n = hi - lo + 1
    parts = {st: [LOCAL_PAL_DATA.get((st, LOC_PAL + j), NEW_PAL_DATA[LOC_PAL + j]) for j in (0, 1)] for st in pstages}
    size = 2 * n + sum(4 + len(a) + len(b) for a, b in parts.values())
    pa = rb.alloc([W24_REGION, "bulk"], bytes(size), "stage-local enemies: their OBJ palettes, a stage each (asm/bombers.asm pal_lookup)")
    blob, at = bytearray(2 * n), pa + 2 * n
    for st in range(lo, hi + 1):
        if st in parts:
            a, b = parts[st]
            blob[2 * (st - lo):2 * (st - lo) + 2] = struct.pack("<H", (at - 2 * (LOC_PAL - 1)) & 0xFFFF)
            blob += struct.pack("<HH", (at + 4) & 0xFFFF, (at + 4 + len(a)) & 0xFFFF) + a + b
            at += 4 + len(a) + len(b)
    rb.d[off(pa):off(pa) + size] = blob
    defs.update(LOCST=f"${lo:02X}", LOCN=str(n), LOCTAB=f"${lt:06X}", LPAL=f"${LOC_PAL:02X}", LPALTAB=f"${pa:06X}")
    print(f"SB1 clown: routine ${syms['clown']:06X}, start ${syms['clown_start']:06X}, contact kill "
          f"${syms['clown_killseats']:06X}, OAM ${syms['clown_oam']:06X}")
    o = syms["clown_oam"]
    SYMS["clown_oam"] = o
    SYMS["clown_ext"] = syms["clown_ext"]                 # (world_map points its JSL at wmap_oam: the map and 3-1 only)
    rb.patch(0xC00B5D, bytes.fromhex("22 59 14 C0"), bytes([0x22, o & 0xFF, o >> 8 & 0xFF, o >> 16]),
             "main loop, OAM builder: then 1-7's clown's shots and explosions (asm/sb1_enemies.asm clown_oam)")
    n = syms["sun_nmi"]
    rb.patch(0xC01528, bytes.fromhex("A9 01 8D 0B 42"), bytes([0x5C, n & 0xFF, n >> 8 & 0xFF, n >> 16, 0xEA]),
             "NMI, OAM DMA: then 2-7's OBJ priority rotation (asm/sb1_enemies.asm sun_nmi; its RTL at $152D stays: "
             "$C0:14FC skips the DMA to it)")
    info["_clown"] = dict(pals=bg["pals"], start=syms["clown_start"], sun=syms["sun_start"], hit=syms["clown_hit"], hold=syms["clown_hold"], venpads=syms["ven_pads"],
                          bg=bg, packets=syms["clown_packets"])
    return defs, info


def stage_enemies(stage):
    """`A2 x y type` scripts of a stage whose enemies are replaced (world1.chain), else None."""
    if stage not in STAGE_ENEMIES:
        return None
    return [bytes([0xA2, x, y, KINDS[k]["type"], 0x00]) for x, y, k in STAGE_ENEMIES[stage]]


# ---------------------------------------------------------------------------
# SB1 3-6's chameleons (1-3): asm/chameleon.asm, built once the characters' tables exist.
CHAM_STAGE = 0x18                # 1-3
NMI_HOOK = 0xC0F41D              # JSL in the NMI after the OAM DMA (bombers' stream_nmi)
STRIDE = 0x80                    # column count bit 7: row 1 of the source is $200 further (a strip), not right after row 0
HALF_COLS = 8                    # a VRAM half: 8 columns x 2 rows of 8x8 tiles
WALK = range(1, 5)               # walk right, down, left, up = facing 1-4
CHAM_DATA = ["pad_d2b", "pad_c2", "pad_d0", "free_c9_sheets", "free_c7_sheets", "free_c8_sheets"]
PIECE = struct.Struct("<hhHB")


def _pose_pixels(tiles, pieces):
    """{(x, y): color index} drawn by pieces [(x, y, tile, attr)]; tiles(tile number) -> 8x8 indices."""
    out = {}
    for x, y, t, a in reversed(pieces):          # (the first piece is on top)
        n = 2 if a & 1 else 1
        for ty in range(n):
            for tx in range(n):
                px = tiles(t + ty * 16 + tx)
                for yy in range(8):
                    for xx in range(8):
                        sx = tx * 8 + xx if not a & 0x40 else (n - 1 - tx) * 8 + 7 - xx
                        sy = ty * 8 + yy if not a & 0x80 else (n - 1 - ty) * 8 + 7 - yy
                        if px[yy][xx]:
                            out[(x + sx, y + sy)] = px[yy][xx]
    return out


def _decode(tile32):
    return [[sum(((tile32[y * 2 + (p & 1) + (p >> 1) * 16] >> (7 - x)) & 1) << p for p in range(4))
             for x in range(8)] for y in range(8)]


def chameleon(rb, binfo, sheets, en_info):
    """CTAB (each character's walk in blocks of <= 8 columns), the routine and its hooks (asm/chameleon.asm).
    Poses streamed for the players already are such blocks (columns of a strip); so are the ones whose tiles are
    within 8 columns of their animation's strip; the others are cut out of it (the columns the pieces use, in
    order). Their pieces are renumbered, and checked pixel by pixel."""
    from .. import asar
    from . import bombers
    t = binfo["tables"]

    def rb8(a):
        return rb.d[off(a)]

    def rw(a):
        return rb.d[off(a)] | rb.d[off(a) + 1] << 8

    def rl(a):
        return rw(a) | rb8(a + 2) << 16

    def sheet_src(s):
        return int.from_bytes(sheets.entries[8 * (s - 1) + 4:8 * (s - 1) + 7], "little")

    blocks, maps, stats = {}, {}, dict(streamed=0, strip=0, cut=0, widest=0)

    def block_addr(data):
        if data not in blocks:
            blocks[data] = unpack.stage_put(0x18, data, f"chameleons: pose tiles ({len(data) // 64} columns)")
        return blocks[data]

    def map_addr(blob):
        if blob not in maps:
            a = rb.alloc(["objmap3", "objmap2", "objmap", "pad_d7"], blob, "chameleons: pose pieces (cut from a strip)")
            maps[blob] = a & 0x3FFFFF | 0x800000
        return maps[blob]

    empty = map_addr(bytes([1]) + PIECE.pack(0x4000, 0, 0, 0x20))
    scripts = {}                                         # (char, facing) -> [(frames, map24, src24, cols)], loop
    for c in bombers.PICK_CHARS:
        mt, at = rl(t["charmap"] + 3 * c), rl(t["charanim"] + 3 * c)
        if not mt or not at:
            raise BuildError(f"chameleons: character {c} has no tables of its own")
        so, sn = rw(t["charstream"] + 3 * c), rb8(t["charstream"] + 3 * c + 2)
        ct = bombers.BOSS_TABLES[c] if c in bombers.EXTRA_CHARS else 0x800000 | rw(0x80BB66 + 2 * c)
        for a in WALK:
            p = at & 0xFF0000 | rw(at + 2 * (a - 1))
            seq = []
            while rb8(p + 1):
                seq.append((rb8(p), rb8(p + 1)))
                p += 2
            loop = rb8(p) // 2
            if not seq or loop >= len(seq):
                raise BuildError(f"chameleons: character {c}, animation {a:02X}: empty or bad loop")
            out = []
            for m, fr in seq:
                if not m:
                    out.append((fr, empty, 0, 0))
                    continue
                mp = mt & 0xFF0000 | rw(mt + 2 * (m - 1))
                e = 0xE40000 | (so + 4 * (m - 1)) if sn and m <= sn else 0
                if e and rb8(e + 3) & 15:
                    w = rb8(e + 3) & 14
                    out.append((fr, mp, rw(e) | (0xEC + (rb8(e + 3) >> 4)) << 16,
                                w | (0 if rb8(e + 3) & 1 else STRIDE)))
                    stats["streamed"] += 1
                    continue
                sheet, row = rb8(ct + 2 * (a - 1)), rb8(ct + 2 * (a - 1) + 1)
                s0 = off(sheet_src(sheet) + row * 0x200)
                strip = bytes(rb.d[s0:s0 + 0x400])
                pieces = [PIECE.unpack_from(rb.d, off(mp) + 1 + 7 * i) for i in range(rb8(mp))]
                if all(x >= 0x1000 for x, *_ in pieces):     # an empty pose (encode_mapping: one piece far right)
                    out.append((fr, empty, 0, 0))
                    continue
                used = set()
                for x, y, tile, attr in pieces:
                    rel = tile - row * 16
                    r, col, n = rel >> 4, rel & 15, 2 if attr & 1 else 1
                    if not (0 <= r and r + n <= 2 and col + n <= 16):
                        raise BuildError(f"chameleons: character {c}, pose {m:02X}: a piece outside its strip")
                    used |= set(range(col, col + n))
                cols = sorted(used)
                in_strip = cols[-1] - cols[0] < HALF_COLS          # side by side: read from the strip itself
                if in_strip:
                    cols = list(range(cols[0], cols[-1] + 1))
                w = len(cols)
                if w > HALF_COLS:
                    raise BuildError(f"chameleons: character {c}, pose {m:02X} uses {w} columns "
                                     f"(a VRAM half holds {HALF_COLS})")
                new = {col: i for i, col in enumerate(cols)}
                data = b"".join(strip[r * 0x200 + col * 32:r * 0x200 + col * 32 + 32] for r in (0, 1) for col in cols)
                npieces = [(x, y, ((tile - row * 16) >> 4) * 16 + new[(tile - row * 16) & 15], attr)
                           for x, y, tile, attr in pieces]
                # the cut pose draws the same pixels as the player's
                old_px = _pose_pixels(lambda n: _decode(strip[((n - row * 16) >> 4) * 0x200 + ((n - row * 16) & 15) * 32:]
                                                        [:32]), pieces)
                new_px = _pose_pixels(lambda n: _decode(data[((n >> 4) * w + (n & 15)) * 32:][:32]), npieces)
                if old_px != new_px:
                    raise BuildError(f"chameleons: character {c}, pose {m:02X} drawn differently once cut")
                blob = bytes([len(npieces)]) + b"".join(PIECE.pack(*q) for q in npieces)
                if in_strip:
                    out.append((fr, map_addr(blob), sheet_src(sheet) + row * 0x200 + 32 * cols[0], w | STRIDE))
                    stats["strip"] += 1
                    continue
                out.append((fr, map_addr(blob), block_addr(data), w))
                stats["cut"] += 1
                stats["widest"] = max(stats["widest"], w)
            scripts[(c, a)] = (out, loop)

    # one bank: 4 words a character (character * 4 + facing - 1) -> entries [frames, map24, src24, cols], [0, loop16]
    region = next(r for r in CHAM_DATA if r in rb.regions and rb.regions[r].free() >= 4096)
    base = rb.regions[region].cursor
    head, body, where = bytearray(), bytearray(), {}
    pos = (base & 0xFFFF) + 8 * len(bombers.PICK_CHARS)
    for c in bombers.PICK_CHARS:
        for a in WALK:
            out, loop = scripts[(c, a)]
            key = (tuple(out), loop)
            if key not in where:
                start = pos + len(body)
                for fr, mp, src, w in out:
                    body += bytes([fr]) + mp.to_bytes(3, "little") + src.to_bytes(3, "little") + bytes([w])
                body += bytes([0]) + (start + 8 * loop).to_bytes(2, "little")
                where[key] = start
            head += where[key].to_bytes(2, "little")
    ctab = rb.alloc(region, bytes(head + body), "chameleons: walk poses of each character and facing (CTAB)")
    if ctab != base or (ctab + len(head) + len(body) - 1) >> 16 != ctab >> 16:
        raise BuildError("chameleons: CTAB moved or crosses a bank")

    hit = bytes(rb.d[off(HIT):off(HIT) + 6])             # JSL gs_enemy (features/game_sfx.py) : NOP NOP
    nmi = bytes(rb.d[off(NMI_HOOK):off(NMI_HOOK) + 4])
    if hit[0] != 0x22 or hit[4:] != bytes.fromhex("EA EA") or nmi[0] != 0x22:
        raise BuildError(f"chameleons: unexpected hooks ({hit.hex()}, {nmi.hex()})")
    region = rb.regions["bulk"]
    runs, syms = asar.assemble_into(rb.d, CHAM_ASM, {
        "ORG": f"${region.cursor:06X}", "GS_ENEMY": f"${int.from_bytes(hit[1:4], 'little'):06X}",
        "NMINEXT": f"${int.from_bytes(nmi[1:4], 'little'):06X}", "CHAM_TYPE": f"${KINDS['frog']['type']:02X}",
        "STAGE": f"${CHAM_STAGE:02X}", "CTAB": f"${ctab:06X}", "CTB": f"${ctab & 0xFF0000:06X}",
        "XSEAT": f"${bombers.EXTRA_SEAT:06X}", "XBASE": str(bombers.EXTRA_BASE), "EMPTY": f"${empty:06X}"})
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"chameleon.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("bulk", bytes(out[off(start):off(end)]), "chameleons: routine, NMI DMA, hit hook (asm/chameleon.asm)")

    def jsl(a):
        return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16])
    rec, r = en_info["frog"]["rec"], syms["chameleon"]
    rb.patch(rec + 9, bytes(rb.d[off(rec + 9):off(rec + 12)]), bytes([r & 0xFF, r >> 8 & 0xFF, r >> 16]),
             "SB1 enemy frog: chameleon actor routine (asm/chameleon.asm)")
    rb.patch(HIT, hit, jsl(syms["cham_hit"]) + hit[4:],
             "enemy hit: a chameleon's own palette slot back first (asm/chameleon.asm cham_hit)")
    rb.patch(NMI_HOOK, nmi, jsl(syms["cham_nmi"]), "NMI: chameleon poses DMA'd with the OAM (asm/chameleon.asm)")
    return dict(stats, blocks=len(blocks), maps=len(maps), scripts=len(where))
