"""World 2: its seven stages (CHAIN, wired by features/world1.py chain like World 1's) and what 2-1 adds.

2-1 ($1C, SB5's 2-1):
* two magnets (MAGNETS): hard blocks (metatiles MAGNET_ID + way of theme 7, SB6 Unity's sprites: assets/world2/magnet.png) that pull the bombs at
  rest in front of them (asm/magnet.asm sm_pull): each faces a way and turns a quarter clockwise when a flame reaches it
  (asm/world2.asm); a pulled bomb rolls until it is stopped.
* SB5's 1-3 bomb enemy (type 02: that slot is SB1's spring now, so its record, tiles and colors go in type $0B's, SB5's
  furnace enemy, played nowhere): it walks, becomes a bomb, explodes and comes back; immune meanwhile (w2_safe). Its
  tiles are drawn with the statues' OBJ palette (set 8 palette 9, 9 of 16 colors used by SB5), so the stage needs 2
  enemy OBJ palettes with 4 players and Louies.
* its exit: no portal is drawn; once the enemies are dead SB6 Unity's gate (Door2-1, the 3 x 2 cells at the top middle)
  opens as its EndStageGate does (asm/world2.asm w2_gate, sound: voice_sfx.GATE) and the portal object, undrawn
  (portal.py GATE_*), waits in its opening.
2-2 ($23, SB5's 2-8, the furnace):
* SB5's vents (its fixed soft blocks, FF F1 / F4: they rekindle) and boiler hatch (FF F5) with the four corners opened and
  shut in by vents (VENTS; the stage has no random soft blocks).
* SB5's ember and red flame (types $0B / $0C) in one OBJ palette (the ember in type $10's slot: $0B is 2-1's bomb enemy
  now) and SB6 Unity's Gurorin (sb1_enemies.KINDS "gurorin").
* its exit, 2-1's cells: SB6 Unity's 2-2 hatch (assets/world2/hatch_door.png closed / open, hatch.png): 1 s after the clear
  the unlocking sound, 1 s later the hatch (the portal object itself, portal.py HATCH_*) slides away (EndStageGateAnimated)
  with its own sound (portal_sfx.HATCH); the opening is floor 2 s later (asm/world2.asm w2_hatch).
2-3 ($24, SB5's 2-9, the toys):
* SB5's map without the outer ring of springs (OUTER_SPRINGS), the gate of SB6 Unity's 2-3 (assets/world2/door23.png, 3 open
  pictures) in 2-1's cells, opened by the same w2_gate with the same sounds.
* SB6 Unity's PoyoTank / PoyoMole (sb1_enemies.KINDS, features/poyo.py) and their mounts.
2-4 ($27, SB5's 2-12, two arenas and a corridor):
* SB6 Unity's 2-4 gate, 3 x 2 cells with the shutter at (7, 1) as the other World 2 gates (GATE4, assets/world2/door24.png, 8 pictures, BG palette 7), _stage24.
* SB5's RoboDash and SB6 Unity's RedMechaBomb / MunchieJump / Blocker (sb1_enemies.KINDS, asm/w24.asm), hidden in soft
  blocks: they come out as soon as theirs has burnt (HIDDEN_WAIT), blinking and harmless for HIDDEN_SHIELD frames.
2-5 = SB5's 2-10 ($25) redrawn as SB2 5-4 with SB6 Unity's 2-5 tiles (features/sb1_stages.py "sb6_2-5": map $19, own
theme THEME5 through asm/world2.asm w2_theme), Unity's 2-5Gate at 2-4's place (GATE5), a light switch (SWITCH5:
asm/world2.asm w25_light), SB5 3-11's fragile floor in Unity's tiles (FRAGILE5, FF FB list 5 instead of the springs),
SB6 Unity's Pikarin and Kuragarin (ENEMIES, sb1_enemies.KINDS "pikarin" / "kuragarin", asm/w24.asm: twice as fast in the
dark / lit). 2-6 ($26, SB5's 2-11) = SB6 Unity's Stage_2-6 room with its gold rings and the Magnet Bomber (STAGE6 below);
2-7 = the Sun Mask's boss fight in SB5's zone 3 arena $6A (STAGE7, BOSSES). Music: features/sb1_music.py "w21m" - "w27m".
"""
import os
import struct

import numpy as np

from .. import asar, lz
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import start_shield, world3

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "assets", "world2")
ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "asm", "world2.asm")
NEXT_WORLD = 0x2B                  # World 3's first stage (SB5's)
STAGE7 = 0x6A                      # 2-7: the Sun Mask's room = SB5's zone 3 boss arena (as 1-7's $68)
CHAIN = [                          # (stage id, number, next stage): SB5's 2-1 2-8 2-9 (toys) 2-12 2-10 2-11 (toys)
    (0x1C, 1, 0x23), (0x23, 2, 0x24), (0x24, 3, 0x27), (0x27, 4, 0x25), (0x25, 5, 0x26), (0x26, 6, STAGE7),
]
# 2-7 = a boss record as 1-7's (features/world1.py chain: SB5's rival root and its portal roots out, the boss's routine
# ends the stage into NEXT_WORLD): SB6 Unity's Sun Mask (asm/sb1_enemies.asm sun_*, features/sunmask.py) in Unity's
# Stage_2-7 room (tools/unity_stage27.py, features/sb1_stages.py "sb6_2-7")
BOSSES = [(STAGE7, 0xC72066, NEXT_WORLD)]
STAGES = [c[0] for c in CHAIN] + [b[0] for b in BOSSES]      # 2-1 .. 2-7
STATUE, ROBOT, BOMB, TOY, TOY2 = 0x09, 0x0A, 0x0B, 0x0D, 0x0E
PIKA, KURA = 0x43, 0x44          # 2-5's Unity enemies (sb1_enemies.KINDS)
FLAME, EMBER, GURORIN = 0x0C, 0x10, 0x38
PTANK, PMOLE = 0x3B, 0x37
ROBODASH_T = 0x0F
# stages whose enemies are placed here: (x, y, type); 6 or more walking cells away from the four corners
# (tools/coop4_check.py). Stages not listed keep SB5's.
ENEMIES = {
    0x1C: [(7, 3, ROBOT), (9, 5, ROBOT), (5, 8, STATUE), (7, 8, STATUE), (3, 5, BOMB)],
    0x23: [(7, 3, FLAME), (5, 8, FLAME), (9, 4, EMBER), (9, 8, EMBER), (7, 9, GURORIN)],
    0x24: [(9, 7, PTANK), (3, 7, PMOLE), (5, 5, PTANK), (11, 7, PMOLE)],
    # 2-5: SB6 Unity's Pikarin (type $43) and Kuragarin ($44): sb1_enemies.KINDS "pikarin", "kuragarin", asm/w24.asm
    0x25: [(3, 7, PIKA), (11, 7, PIKA), (5, 9, KURA), (9, 9, KURA)],
    # 2-4: Unity's two of each, made in the corridor and hidden there until asm/w24.asm puts them in soft blocks
    0x27: [(7, 6, ROBODASH_T), (7, 6, ROBODASH_T), (7, 6, 0x40), (7, 7, 0x41), (7, 7, 0x42)],
}
# world map markers 2-1..2-7 (centre of each on the screen, like world1.MARKERS): SB6 Unity's WorldMap.unity
# Canvas/SafeFrame4x3/World2/Stage1-7 (anchored at the screen's centre: x 128 + ax, y 112 - ay), moved as the ship
# under it (its SB2 Worlds_n sprite, camera (19, -1)) lies in assets/world_map/zone2_ships.png: 2-1 the bottom ship,
# 2-2 the right one, 2-3 the castle, 2-4 the left one, 2-5 / 2-6 / 2-7 the hub's row
MARKERS = [(128, 174), (180, 117), (128, 64), (80, 119), (108, 117), (128, 117), (148, 117)]

MAGNET_STAGE = 0x1C
MAGNETS = [(5, 5, 0), (9, 7, 3)]   # (x, y, way faced at the start: 0 right 1 down 2 left 3 up); odd cells
SMDIR = 0x7FFBB8                   # a way per magnet, then a byte per magnet (frames until a flame turns it again)
THEME, ARC = 7, 7
THEME_IDS, MAGNET_ID = 28, 28      # theme 7 has ids 0-27; a magnet = MAGNET_ID + way
FLOOR_ID = 16
MAGNET_PAL = 5                     # BG palette (CGRAM $50): it has the sheet's ten colors
MAGNET_PNG = "magnet.png"          # assets/world2 (SB6 Unity's 2-1 tiles 155, 156, 157, 154): right, down, left, up
MAGNET_COLORS = {(0, 0, 0): 1, (72, 24, 8): 2, (192, 32, 24): 4, (240, 88, 64): 5, (248, 144, 120): 6, (40, 40, 40): 11,
                 (120, 120, 120): 12, (200, 200, 200): 13, (96, 128, 64): 14, (248, 248, 248): 15}
DOOR_PNG = "door.png"              # assets/world2 (SB6 Unity's Door2-1): 48 x 32 closed / half open / open
DOOR_PAL = 6                       # BG palette (CGRAM $60): the walls', it has the door's colors (two nearly)
DOOR_COLORS = {(0, 0, 0): 1, (64, 32, 16): 2, (96, 80, 72): 3, (152, 128, 112): 4, (200, 184, 160): 5, (232, 208, 176): 6,
               (248, 248, 224): 7, (64, 96, 56): 11, (80, 128, 64): 12, (64, 128, 72): 12, (96, 128, 64): 12,
               (104, 136, 48): 13, (56, 24, 24): 14}
GATE = (7, 1)                      # the opening's cell (bottom middle of the 3 x 2 cells (6, 0)-(8, 1))
GATE_WAIT, GATE_MID = 60, 11       # frames: Unity's EndStageGate openDelay 1 s, midStepDelay 0.18 s
GATE_TIME = 0x7FFBBC
GATE_IDS = []                      # (filled by _stage: the half open frame's metatiles, then the open one's)
# 2-3
GATE3_STAGE = 0x24
GATE3_PNG = "door23.png"           # assets/world2: 48 x 32 closed / two steps / open (SB6 Unity's 2-3 tiles and 2-3Gate)
GATE3_PAL = 4                      # BG palette (CGRAM $40): the walls'; SB5 leaves its entries 1-6 unused: the slabs'
GATE3_COLORS = [(40, 104, 168), (88, 144, 200), (128, 200, 240), (192, 96, 48), (232, 136, 88), (248, 192, 136)]
GATE3_IDS = []                     # (filled by _stage23: the two steps' metatiles, then the open picture's)
THEME3, ARC3, MAP3_PTR, THEME3_IDS = 10, 9, 0xD0A2DC, 18
# 2-4 (SB5's 2-12, stage $27: map $1C, theme $0B, set 4 archive / palette $0A): SB6 Unity's 2-4 gate, 3 x 2 cells as
# Unity's Stage_2-4 draws them ((6, 0)-(8, 1): BigLigthRigth and DoorDOwn's first pictures over 2-4Tiles 41 / 42 / 41 flipped)
# with the shutter (2-4Tiles 50-53, 66-69: closed, then rolled up a step each 4 frames, Unity's openAnimSeconds 0.5) in the
# bottom middle one (GATE4 = (7, 1), the other World 2 gates' door cell); its 20 colors made 15 (assets/world2/door24.png,
# grays a step apart merged) in BG palette 7; its enemies all come out of soft blocks (HIDDEN: Unity's
# EnemySpawnDestructibleTileHandler)
GATE4_STAGE = 0x27
GATE4 = (7, 1)
GATE4_PAL, GATE4_PICS = 7, 8
GATE4_STEP = 4
GATE4_PNG = "door24.png"           # assets/world2: 48 x 256, the 8 pictures of the 3 x 2 cells
THEME4, ARC4, MAP4_PTR, MAP4, THEME4_IDS = 11, 10, 0xD0A2E8, 0xD0ABCE, 38
GATE4_IDS = []                     # (filled by _stage24: the 8 pictures' metatile at GATE4, the shutter's cell)
# 2-5 ($25, SB5's 2-10, a toy stage): SB2 5-4 in SB6 Unity's 2-5 tiles, built by features/sb1_stages.py "sb6_2-5" (theme
# THEME5 past SB5's: w2_theme gives its tables, THEME5_TABLES = (metatiles, collisions) set by build.py). SB5's springs (FF F3
# list 6, a row of them, then FF E3) are gone: its script ends there now
STAGE5 = 0x25
THEME5 = 0x2C
THEME5_TABLES = []
STAGE5_INFO = {}                   # (build.py: sb1_stages' result for "sb6_2-5": its variants' metatile ids)
# SB6 Unity's 2-5 mechanics (tools/unity_stage25.py draws them; sb1_stages gives each changed cell a metatile):
# * the light switch (Unity's SwapGroundTileBlackoutHandler: 2-5 tiles_1 while the stage is dark, tiles_0 lit): a flame
#   on it toggles the light (asm/world2.asm w25_light); the stage starts dark, as Unity's (tiles_1 on its ground); the
#   dark is SB5's Battle stage 4 without its spotlights (DARK_SUB below)
# * fragile floor (Unity's FragileFloor: 2-5 tiles_31 cracked, tiles_30 the hole, an indestructible): SB5's own (3-11's
#   FF FB n: SB5 cracks a cell the 1st time a bomber walks onto it, makes it a wall the 2nd) with list FRAGILE_LIST
#   (pointer table relocated) and theme $2C's ids (asm/world2.asm w25_crack)
# * the gate: SB6 Unity's 2-5Gate (stairs, Assets/Sprites/Tiles/2-5/2-5Gate.png, 48 x 32) over the wall cells (6, 0)-(8, 1)
#   as 2-4's (its opening (7, 1)); Unity's EndStageGateAnimated: the stairs sink (pictures 1-4) then are gone
SWITCH5 = (7, 6)
FRAGILE5 = [(3, 10), (5, 10), (9, 10), (11, 10), (7, 4), (5, 6), (9, 6), (7, 8)]
GATE5 = (7, 1)
GATE5_PICS, GATE5_STEP = 5, 6      # pictures after the closed one (the last = open), frames each (Unity: 0.5 s in all)
FRAGILE_PTRS, FRAGILE_LIST = 0xC23BE4, 5     # SB5's FF FB list pointers (lists 0-4: zone 3's), 2-5's = list 5
LIGHT = 0x7FEAA4                   # 1 lit, 0 dark (read by asm/w24.asm's 2-5 enemies)
# 2-5's darkness = SB5's Battle stage 4 ("Two Spotlights", asm/world2.asm w25_light) without its spotlights (the owner's
# call): the fixed color DARK_SUB (each channel, SB5's FF 27 1C 1C 1C) subtracted from BG2 / BG3 / the backdrop outside
# window 1, which covers only the HUD's lines (DARK_HUD: lines, then the lives tab's lines; HDMA channel 7, a fixed table).
DARK_SUB = 0x1C
DARK_HUD = (24, 8)                 # (as 1-7's darkness, asm/sb1_enemies.asm !CHUDL / !CTABL)


def _dark_defs():
    from . import hud
    return {"DKC": f"${DARK_SUB:02X}", "HUDL": str(DARK_HUD[0]), "TABL": str(DARK_HUD[1]), "TOP": str(sum(DARK_HUD)),
            "TABX0": str(hud.TAB_X), "TABX1": str(hud.TAB_X + hud.TAB_W - 1)}
GATE5_IDS = []                     # (filled by _stage25: pictures 1 .. GATE5_PICS, the six cells' metatiles each)
# 2-6 ($26, SB5's 2-11, a toy stage): SB6 Unity's Stage_2-6 top room (tools/unity_stage26.py, features/sb1_stages.py
# "sb6_2-6": theme THEME6 past SB5's, w2_theme), a field of 13 x 9 (rows 3-11). Unity's 14 gold rings (Destructible_2-5,
# never back) = SB5's fixed soft blocks: list RING_LIST of op FF F1 (SB5's zone-2 list 0, $20's) then FF F2 (no random
# scatter, $0E24); its items (Unity's StageSettings: bomb, fire, skate, power glove) in them. The boss: SB6 Unity's
# Magnet Bomber = SB5's rival bomber (op FF 7C, seat 4, character MAGNET_RIVAL for SB5's tables) drawn as character 10
# (features/bombers.py BOSS_CHARS, tools/boss_sheet.py): 3 hits (the owner's call; Unity's prefab has 6), fire 5, kick;
# its last hit sends it away (ESC6_*): $1D50 goes to 0 and the gate (Unity's 2-5Gate at (6, 1)-(8, 2), its opening GATE6)
# opens as 2-5's, it walks into it.
STAGE6 = 0x26
THEME6 = 0x2D
THEME6_TABLES = []
STAGE6_INFO = {}
RINGS6 = [(5, 4), (9, 4), (2, 5), (4, 5), (10, 5), (12, 5), (2, 7), (12, 7), (2, 9), (4, 9), (10, 9), (12, 9), (5, 10),
          (9, 10)]
# a rival's start (SB5 $C5:3D0E, once the stage plays) runs the record's type 08 script, which only boss records had (their
# `02 00`: op 02, $0AEE = $80, no pause): 2-6 gets an empty one (a missing type ran a script at $00:0000: a crash), so it
# keeps its pause
STAGE_ROOTS = {STAGE6: [(0x08, b"\x00")]}
RING_LIST = 0                      # FF F1's list 0 (SB5's $20 = zone 2's 2-2, not played): repointed to RINGS6
RING_PTRS = 0xC239D6
GATE6 = (7, 2)
GATE6_IDS = []
SPAWN6 = 0xC62F43                  # $26's op 21 (P1 x y, P2 x y)
START6 = ((5, 9), (9, 9))          # P1 / P2's start: 1-6's boss fight spots (the owner's call); P3 (3, 9), P4 (11, 9)
MAGNET_AT = (7, 7)                 # where FF 7C puts it (Unity's boss starts in the middle of the room)
MAGNET_RIVAL = 5                   # (SB5's AI / stats tables of character 5, as 1-6's rivals: asm/world1.asm rival_stats)
MAGNET_STATS = (3, 5, 3, False, 1, 3)      # (no kick: only its magnet bombs) hits, fire, bombs, kick, AI level (Battle's NORMAL), speed (world1.RIVAL_STATS' order)
MAGNET_BOMBS = True                        # every bomb of it is SB6's magnet bomb, pulled toward the players (asm/magnet.asm)
# 2-6's start (asm/world2.asm w26_intro): the music START6_MUSIC frames after the start jingle's request (SB5's own
# music request, ~178 frames in: the jingle's last note rings until then), everyone held START6_HOLD frames more (1 s, the
# owner's call), the four seats facing up (1-6's hold_up); no "start" voice (voice_sfx.NO_START), no start shield
START6_MUSIC, START6_HOLD = 178, 60
# its last hit (Unity's BossEscapeOnLastLife, asm/world2.asm w26_*): the players stop, nobody can be hit; ESC6_DROP frames
# on (and no ticking bomb left) its magnet bomb item drops where it stands and the gate opens (its sounds); ESC6_GO frames
# after the gate is open it walks to the gate cell (a path around walls, blocks and bombs) and is gone, then the players go on
ESC6_DROP, ESC6_GO, ESC6_GIVEUP = 60, 30, 0x400          # frames (GIVEUP: no way to the gate, gone where it stands)
SPRINGS5 = (0xC62DD1, "FF F3 06 FF E3", f"FF FB {FRAGILE_LIST:02X} 00 00")   # (a type 06 root: its fragile floor, as 3-11's)
# hidden enemies: (type, how many) -> random soft blocks 6 or more walking cells from every corner (asm/w24.asm)
ROBODASH = 0x0F
HIDDEN_WAIT, HIDDEN_SHIELD = 1, 120    # frames: block gone -> enemy out (at once: the owner's call, Unity waits 0.5 s);
                                       # blinking, untouchable (2 s)
HIDDEN_FAR = 6                     # cells across + down from the nearest corner
REDMECH, MUNCHIE, BLOCKER = 0x40, 0x41, 0x42
SPRING_ID, FLOOR3_ID = 0x11, 0x03
# SB5's outer ring of springs, gone (the inner ten stay)
OUTER_SPRINGS = [(x, y) for y in (2, 10) for x in (3, 5, 7, 9, 11)] + [(x, y) for x in (2, 12) for y in (3, 5, 7, 9)]
SPRING_LIST = 0xC23B7D             # FF F3 5: cells without a random soft block (the springs)
# 2-2
HATCH_STAGE = 0x23
HATCH_PNG = "hatch_door.png"       # assets/world2: 48 x 32 closed / open (SB6 Unity's 2-2 tiles and 2-2Gate)
HATCH_PAL = 5                      # BG palette (CGRAM $50): the boiler's, it has every color
HATCH_WAIT, HATCH_STEP = 60, 60    # frames: clear -> unlocking sound (1 s) -> the hatch slides (1 s)
HATCH_LOAD, HATCH_PASS = 9, 120    # frames: object made -> its tiles are in VRAM, the open picture; -> floor (2 s)
HATCH_REQ, HATCH_MADE = 0x7FFBBD, 0x7FFBBE     # 1 = portal_task may make the object; frames since it did
HATCH_IDS = []                     # (filled by _stage22: the open picture's metatiles)
THEME2, ARC2, MAP2_PTR = 8, 8, 0xD0A2D9
THEME2_IDS = 86
# tiles of archive 8 no id of map $17 (nor the fire along the pipe, the vents, the animated tiles) draws: the hatch's
SPARE_TILES = [0x108, 0x109, 0x15E, 0x15F, 0x162, 0x163, 0x164, 0x165, 0x16A, 0x16B, 0x172, 0x173, 0x174, 0x175, 0x17A, 0x17B,
               0x1CC, 0x1CD, 0x1DC, 0x1DD, 0x1EA, 0x1EB, 0x1EC, 0x1ED, 0x1EE, 0x1EF, 0x1F0, *range(0x1F1, 0x200)]
VENT_ID, FLOOR2_ID = 0x4F, 0x03
# SB5's list 3 ($C2:3A44: FF F1 / F4) with the corners shut in; (7, 2) is floor now (the exit's way)
VENTS = [(1, 3), (11, 2), (3, 2), (5, 2), (9, 2), (12, 3), (6, 5), (12, 5), (1, 7), (8, 7), (12, 7), (2, 9), (12, 9),
         (3, 10), (5, 10), (7, 10), (9, 10), (11, 10),
         (3, 1), (11, 1), (13, 3), (1, 9), (13, 9), (3, 11), (11, 11)]
MAP2 = {(1, 11): FLOOR2_ID, (0, 11): 0x2E, (0, 12): 0x1F, (14, 11): 0x2F, (15, 11): 0x3F, (15, 12): 0x20,
        (7, 2): FLOOR2_ID}
VENT_LIST = 0xC239D6 + 3 * 3
EMBER_ARC, FIRE_PAL = 0x12, 0x0C
TYPE10_REC = bytes.fromhex("121038082c010634005a4bc361080202")
ENEMY_ARC, ENEMY_PAL, STATUE_PAL = 0x0D, 0x0B, 0x09
RECORDS = 0xC3005C
BOMB_REC = bytes.fromhex("0402380705010600005a4bc386070103")    # SB5's type 02
ORANGE_REC = bytes.fromhex("0d0b38080b000800005a4bc318080202")  # SB5's type $0B
TOY_STAGES, TOY_KICK_PAL = (0x24,), 0x2B   # (2-5 / 2-6 have their own: sb1_stages.KICK)
OLD_DATA = [  # (region, start, size, crc32, purpose); an LZ's first byte stays (the decompressor of the data before
              # it reads it). Named only by their tables (and the freed stock OBJ sheet table)
    ("free_cb_bombenemy", 0xCB300E, 1106, 0x533C096F, "freed SB5 bomb enemy tiles (set 8 archive $0D)"),
    ("free_cd_stage7", 0xCD3C81, 2172, 0x58E96E52, "freed SB5 castle stage tiles (set 4 archive 7)"),
    ("free_d0_map10", 0xD0A803, 96, 0x7EC17A86, "freed SB5 stage map $10"),
    ("free_d0_theme7", 0xD00416, 224, 0x0F759973, "freed SB5 theme 7 metatiles"),
    ("free_d0_coll7", 0xD080CE, 28, 0xC50037C9, "freed SB5 theme 7 collision"),
    ("free_81_pal9", 0xC18A10, 22, 0xF91D5426, "freed SB5 set 8 palette 9, bank $81"),
    ("free_cb_type10", 0xCB4B2A, 3250, 0x1E87C323, "freed SB5 type $10 tiles (set 8 archive $12; SB5 2-4 / 2-7, out of the chain)"),
    ("free_cb_flame", 0xCB3461, 1266, 0x1351B897, "freed SB5 furnace flame tiles (set 8 archive $0E)"),
    ("free_cc_type37", 0xCC1F28, 1481, 0x40D8987F, "freed SB5 types $37 / $38 tiles (set 8 archive $32; placed by no stage)"),
    ("free_cd_stage8", 0xCD44FE, 6939, 0x89A623FB, "freed SB5 furnace stage tiles (set 4 archive 8)"),
    ("free_d0_map17", 0xD0AA9A, 89, 0x9B84EDD6, "freed SB5 stage map $17"),
    ("free_d0_theme8", 0xD004F6, 688, 0xC0E035D6, "freed SB5 theme 8 metatiles"),
    ("free_d0_coll8", 0xD080EA, 86, 0xC9B2A529, "freed SB5 theme 8 collision"),
    ("free_81_palbc", 0xC18A46, 62, 0x6830B752, "freed SB5 set 8 palettes $0B / $0C, bank $81"),
    ("free_81_pal10", 0xC18AEE, 36, 0xB66976CF, "freed SB5 set 8 palette $10, bank $81"),
    ("free_cd_stage9", 0xCD601A, 1661, 0xFF07D83C, "freed SB5 toy stage tiles (set 4 archive 9)"),
    ("free_d0_map18", 0xD0AAF7, 50, 0x372145E9, "freed SB5 stage map $18"),
    ("free_d0_theme10", 0xD00A56, 144, 0xB61D0C7F, "freed SB5 theme $0A metatiles"),
    ("free_cc_type3b", 0xCC16C2, 342, 0x78CFC6F4, "freed SB5 type $3B tiles (set 8 archive $30; placed by no stage)"),
    ("free_d0_coll10", 0xD08196, 18, 0xB94F4AE9, "freed SB5 theme $0A collision"),
    ("free_d0_map19", 0xD0AB2D, 39, 0x015C02A1, "freed SB5 stage map $19 (2-5's, now sb1_stages' picture)"),
    ("free_c2_springs6", 0xC23B9A, 14, 0xBFDA2D88, "freed SB5 FF F3 list 6 (2-5's springs, named only by its script)"),
    ("free_c2_fragptrs", FRAGILE_PTRS, 15, 0x9122017D, "freed SB5 FF FB list pointers (read only at $C1:5388-$5396: asm/world2.asm w25_lists)"),
    ("free_cd_stage10", 0xCD6698, 2141, 0x4710A119, "freed SB5 2-12 stage tiles (set 4 archive $0A)"),
    ("free_d0_map1c", 0xD0ABCF, 57, 0x159430E7, "freed SB5 stage map $1C"),
    ("free_d0_theme11", 0xD00AE6, 304, 0xA26D588E, "freed SB5 theme $0B metatiles"),
    # SB5's 2-2 to 2-7 maps $11-$16 (LZ, one after another): named only by the type 02 scripts of SB5's stages $1D-$22,
    # which no SB6 stage, world map marker or demo reaches (World 2 = $1C, $23-$27, $6A)
    ("free_d0_maps11", 0xD0A867, 562, 0xAF40B421, "freed SB5 stage maps $11-$16 (stages $1D-$22, out of the chain)"),
    ("free_d0_coll11", 0xD081A8, 38, 0x06D79DD0, "freed SB5 theme $0B collision"),
]
STAGE_DATA = ("free_cd_stage7", "free_d0_map10", "free_d0_theme7", "free_d0_coll7")


def _w(rb, a):
    return rb.d[off(a)] | rb.d[off(a) + 1] << 8


def _lz(rb, src, size):
    return lz.decompress(bytes(rb.d[off(src):off(src) + 0x2000]), size)[0]


def _free(rb, names):
    for name, s, n, crc, what in OLD_DATA:
        if name in names:
            rb.free_old(name, s, n, crc, what)


def magnet_pixels(way):
    """The magnet facing `way`, 16 x 16 palette entries (14 = the floor's green)."""
    from PIL import Image
    im = Image.open(os.path.join(ASSETS, MAGNET_PNG)).convert("RGB")
    if im.size != (64, 16):
        raise BuildError("assets/world2/magnet.png must be 64 x 16")
    px = np.array(im)[:, 16 * way:16 * way + 16]
    try:
        return np.array([[MAGNET_COLORS[tuple(int(c) for c in p)] for p in row] for row in px], np.uint8)
    except KeyError as e:
        raise BuildError(f"magnet.png: color {e} is not in 2-1's palette {MAGNET_PAL}")


def door_frames():
    """Closed, half open, open: 32 x 48 palette entries each."""
    from PIL import Image
    im = Image.open(os.path.join(ASSETS, DOOR_PNG)).convert("RGBA")
    if im.size != (48, 96):
        raise BuildError("assets/world2/door.png must be 48 x 96")
    try:
        px = np.array([[DOOR_COLORS[tuple(int(c) for c in p[:3])] for p in row] for row in np.array(im)], np.uint8)
    except KeyError as e:
        raise BuildError(f"door.png: color {e} is not in 2-1's palette {DOOR_PAL}")
    return [px[32 * k:32 * k + 32] for k in range(3)]


def _door(tiles, frames=None, pal=DOOR_PAL, first=MAGNET_ID + 4, spare=None):
    """-> (tiles + the door's, its metatiles' words, ids of the three frames' six cells): 8 x 8 tiles stored once,
    flips included, and metatiles too. spare: tile numbers to use (else after the others)."""
    tiles = bytearray(tiles)
    have = {}
    spare = list(spare) if spare else None

    def word(g):
        for hf, vf in ((0, 0), (1, 0), (0, 1), (1, 1)):
            f = g[::-1 if vf else 1, ::-1 if hf else 1]
            t = have.get(f.tobytes())
            if t is not None:
                return t | pal << 10 | hf << 14 | vf << 15
        if spare is None:
            t = 0x100 + len(tiles) // 32
        elif spare:
            t = spare.pop(0)
        else:
            raise BuildError("world2: no spare tile left for the door")
        have[g.tobytes()] = t
        o = 32 * (t - 0x100)
        if len(tiles) < o + 32:
            tiles.extend(bytes(o + 32 - len(tiles)))
        tiles[o:o + 32] = encode_4bpp(g)
        return t | pal << 10
    meta, ids = [], []
    for fr in frames or door_frames():
        for cy in range(0, fr.shape[0], 16):
            for cx in range(0, fr.shape[1], 16):
                w = tuple(word(fr[cy + y:cy + y + 8, cx + x:cx + x + 8].copy()) for y in (0, 8) for x in (0, 8))
                if w not in meta:
                    meta.append(w)
                ids.append(first + meta.index(w))
    return bytes(tiles), [x for w in meta for x in w], ids


def _tile(t):
    return [[sum((t[y * 2 + (p & 1) + (p >> 1) * 16] >> (7 - x) & 1) << p for p in range(4)) for x in range(8)]
            for y in range(8)]


def _arc_patch(rb, e, data, regions, label):
    a = rb.alloc(regions, lz.compress(data), label)
    rb.patch(e + 2, bytes(rb.d[off(e + 2):off(e + 7)]), struct.pack("<H", len(data)) + a.to_bytes(3, "little"), label)
    return a


def gate_cells():
    return [16 * y + x for y in (GATE[1] - 1, GATE[1]) for x in (GATE[0] - 1, GATE[0], GATE[0] + 1)]


def _stage(rb):
    """2-1's magnets: archive 7 + 4 tiles, theme 7 + an id, map $10 with the magnets."""
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (ARC - 1)
    if int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little") != 0xCD3C80:
        raise BuildError("world2: set 4 archive 7 is not SB5's")
    tiles = _lz(rb, 0xCD3C80, 0xCA0)
    first = 0x100 + len(tiles) // 32
    if len(tiles) // 32 != 0x65:
        raise BuildError("world2: set 4 archive 7 is not 101 tiles")
    newtiles = tiles
    for way in range(4):
        g = magnet_pixels(way)
        newtiles += b"".join(encode_4bpp(g[y:y + 8, x:x + 8]) for y in (0, 8) for x in (0, 8))
    mt, ct = _w(rb, 0xD00000 + 2 * (THEME - 1)), _w(rb, 0xD08000 + 2 * (THEME - 1))
    meta = bytes(rb.d[off(0xD00000 + mt):off(0xD00000 + mt) + 8 * THEME_IDS])
    meta += struct.pack("<16H", *(first + k | MAGNET_PAL << 10 for k in range(16)))
    newtiles, words, ids = _door(newtiles)
    meta += struct.pack(f"<{len(words)}H", *words)
    GATE_IDS[:] = ids[6:]
    coll = bytes(rb.d[off(0xD00000 + ct):off(0xD00000 + ct) + THEME_IDS]) + b"\x80" * (4 + len(words) // 4)
    src = int.from_bytes(rb.d[off(0xD0A2C4):off(0xD0A2C4) + 3], "little")
    if src != 0xD0A802:
        raise BuildError("world2: map $10 is not SB5's")
    grid = bytearray(_lz(rb, src, 256))
    for x, y, way in MAGNETS:
        if grid[16 * y + x] != FLOOR_ID:
            raise BuildError(f"world2: magnet cell ({x}, {y}) is not floor (id {grid[16 * y + x]})")
        grid[16 * y + x] = MAGNET_ID + way
    for k, c in enumerate(gate_cells()):
        grid[c] = ids[k]
    _free(rb, STAGE_DATA + ("free_d0_maps11",))
    regs = ["free_cd_stage7", "free_d4_options", "free_d0_map10", "bulk"]
    _arc_patch(rb, e, newtiles, regs, "2-1: castle tiles (set 4 archive 7) + the magnet")
    for at, data, what in ((0xD00000 + 2 * (THEME - 1), meta, "metatiles"),
                           (0xD08000 + 2 * (THEME - 1), coll, "collisions")):
        a = rb.alloc(["free_d0_maps11", "d0"], data, f"2-1: theme 7 {what} + the magnet")
        rb.patch(at, bytes(rb.d[off(at):off(at) + 2]), rb.le16(a & 0xFFFF), f"2-1: theme 7 {what}")
    a = rb.alloc(["free_d0_map10", "free_d4_options", "bulk"], lz.compress(bytes(grid)), "2-1: map $10 with the magnets")
    rb.patch(0xD0A2C4, b"\x02\xa8\xd0", rb.le24(a), "2-1: map $10")


def hatch_frames(colors):
    """Closed, open: 32 x 48 palette entries each (colors: BG palette HATCH_PAL's 16 words)."""
    from PIL import Image
    im = Image.open(os.path.join(ASSETS, HATCH_PNG)).convert("RGB")
    if im.size != (48, 64):
        raise BuildError("assets/world2/hatch_door.png must be 48 x 64")
    lut = {c: k for k, c in reversed(list(enumerate(colors))) if k}
    px = np.array([[lut.get((int(p[0]) >> 3) | (int(p[1]) >> 3) << 5 | (int(p[2]) >> 3) << 10, 0) for p in row]
                   for row in np.array(im)], np.uint8)
    if not px.all():
        raise BuildError("hatch_door.png: a color is not in 2-2's palette 5")
    return [px[:32], px[32:]]


def _stage22(rb):
    """2-2: archive 8 + the hatch's tiles, theme 8 + its metatiles, map $17 with the hatch, the corners and VENTS."""
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (ARC2 - 1)
    if int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little") != 0xCD44FD:
        raise BuildError("world2: set 4 archive 8 is not SB5's")
    tiles = _lz(rb, 0xCD44FD, 7712)
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 4)
    p = 0x810000 + _w(rb, pt + 2 * (ARC2 - 1))
    if (_w(rb, p), _w(rb, p + 2)) != (48, 64):
        raise BuildError("world2: set 4 palette 8 is not SB5's")
    colors = [_w(rb, p + 4 + 2 * (16 * (HATCH_PAL - 3) + k)) for k in range(16)]
    newtiles, words, ids = _door(tiles, hatch_frames(colors), HATCH_PAL, THEME2_IDS, SPARE_TILES)
    HATCH_IDS[:] = ids[6:]
    mt, ct = _w(rb, 0xD00000 + 2 * (THEME2 - 1)), _w(rb, 0xD08000 + 2 * (THEME2 - 1))
    if (mt, ct) != (0x04F6, 0x80EA):
        raise BuildError("world2: theme 8 is not SB5's")
    meta = bytes(rb.d[off(0xD00000 + mt):off(0xD00000 + mt) + 8 * THEME2_IDS]) + struct.pack(f"<{len(words)}H", *words)
    coll = bytes(rb.d[off(0xD00000 + ct):off(0xD00000 + ct) + THEME2_IDS]) + b"\x80" * (len(words) // 4)
    if int.from_bytes(rb.d[off(MAP2_PTR):off(MAP2_PTR) + 3], "little") != 0xD0AA99:
        raise BuildError("world2: map $17 is not SB5's")
    grid = bytearray(_lz(rb, 0xD0AA99, 256))
    for (x, y), i in MAP2.items():
        grid[16 * y + x] = i
    for x, y in VENTS:
        if grid[16 * y + x] not in (FLOOR2_ID, VENT_ID):
            raise BuildError(f"world2: vent ({x}, {y}) is not on floor (id {grid[16 * y + x]:02X})")
        grid[16 * y + x] = VENT_ID
    if sorted(16 * y + x for x, y in VENTS) != [c for c in range(208) if grid[c] == VENT_ID] or len(VENTS) > 32:
        raise BuildError("world2: VENTS are not map $17's")      # (32: FF F4's slots)
    for k, c in enumerate(gate_cells()):
        grid[c] = ids[k]
    _free(rb, ("free_cd_stage8", "free_d0_map17", "free_d0_theme8", "free_d0_coll8"))
    _arc_patch(rb, e, newtiles, ["free_cd_stage8", "free_c9_sheets"], "2-2: furnace tiles (set 4 archive 8) + the hatch")
    for at, data, what, reg in ((0xD00000 + 2 * (THEME2 - 1), meta, "metatiles", "free_d0_theme8"),
                                (0xD08000 + 2 * (THEME2 - 1), coll, "collisions", "free_d0_coll8")):
        a = rb.alloc([reg, "d0"], data, f"2-2: theme 8 {what} + the hatch")
        rb.patch(at, bytes(rb.d[off(at):off(at) + 2]), rb.le16(a & 0xFFFF), f"2-2: theme 8 {what}")
    a = rb.alloc(["free_d0_map17", "free_d4_options", "bulk"], lz.compress(bytes(grid)), "2-2: map $17 (corners, vents, hatch)")
    rb.patch(MAP2_PTR, b"\x99\xaa\xd0", rb.le24(a), "2-2: map $17")
    a = rb.alloc(["free_d0_map17", "free_d4_options"], bytes(16 * y + x for x, y in sorted(VENTS, key=lambda v: (v[1], v[0]))) + b"\x00", "2-2: its vents (FF F1 / F4 list 3)")
    rb.patch(VENT_LIST, bytes.fromhex("44 3A C2"), rb.le24(a), "2-2: vent list 3")


def _stage23(rb):
    """2-3: map $18 without the outer springs and with the gate, theme $0A (also SB5's 2-10 / 2-11) + its metatiles, archive 9
    + its tiles, palette 9 + its slabs' colors."""
    from PIL import Image
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (ARC3 - 1)
    if int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little") != 0xCD6019 or _w(rb, e + 2) != 0x960:
        raise BuildError("world2: set 4 archive 9 is not SB5's")
    tiles = _lz(rb, 0xCD6019, 0x960)
    p = 0x810000 + _w(rb, 0x810000 + _w(rb, 0xC00379 + 2 * 4) + 2 * (ARC3 - 1))
    if (_w(rb, p), _w(rb, p + 2)) != (48, 64):
        raise BuildError("world2: set 4 palette 9 is not SB5's")
    at = p + 4 + 2 * 16 * (GATE3_PAL - 3)
    old = bytes(rb.d[off(at + 2):off(at + 14)])
    if old != b"\xe0\x03" * 6:
        raise BuildError("world2: set 4 palette 9's spare colors are not SB5's")
    for i in range(THEME3_IDS):                       # nothing is drawn with them
        for k in range(4):
            w = _w(rb, 0xD00A56 + 8 * i + 2 * k)
            if w >> 10 & 7 == GATE3_PAL:
                o = 32 * ((w & 0x3FF) - 0x100)
                if {v for row in _tile(tiles[o:o + 32]) for v in row} & set(range(1, 7)):
                    raise BuildError("world2: theme $0A draws with palette 4's spare colors")
    rb.patch(at + 2, old, struct.pack("<6H", *(r >> 3 | g >> 3 << 5 | b >> 3 << 10 for r, g, b in GATE3_COLORS)),
             "2-3: the gate's slabs in palette 4's spare colors")
    words = [_w(rb, at + 2 * k) for k in range(16)]
    im = Image.open(os.path.join(ASSETS, GATE3_PNG)).convert("RGB")
    if im.size != (48, 128):
        raise BuildError("assets/world2/door23.png must be 48 x 128")

    def entry(c):                                     # (the walls' colors are a step off Unity's)
        c = tuple(int(v) >> 3 for v in c)
        d, k = min((sum((v - (words[k] >> s & 31)) ** 2 for v, s in zip(c, (0, 5, 10))), k) for k in range(1, 16))
        if d > 8:
            raise BuildError(f"door23.png: color {c} is not in 2-3's palette {GATE3_PAL}")
        return k
    px = np.array([[entry(c) for c in row] for row in np.array(im)], np.uint8)
    newtiles, meta, ids = _door(tiles, [px[32 * k:32 * k + 32] for k in range(4)], GATE3_PAL, THEME3_IDS)
    GATE3_IDS[:] = ids[6:]
    mt, ct = _w(rb, 0xD00000 + 2 * (THEME3 - 1)), _w(rb, 0xD08000 + 2 * (THEME3 - 1))
    if (mt, ct) != (0x0A56, 0x8196):
        raise BuildError("world2: theme $0A is not SB5's")
    mdata = bytes(rb.d[off(0xD00000 + mt):off(0xD00000 + mt) + 8 * THEME3_IDS]) + struct.pack(f"<{len(meta)}H", *meta)
    coll = bytes(rb.d[off(0xD00000 + ct):off(0xD00000 + ct) + THEME3_IDS]) + b"\x80" * (len(meta) // 4)
    if int.from_bytes(rb.d[off(MAP3_PTR):off(MAP3_PTR) + 3], "little") != 0xD0AAF6:
        raise BuildError("world2: map $18 is not SB5's")
    grid = bytearray(_lz(rb, 0xD0AAF6, 256))
    for x, y in OUTER_SPRINGS:
        if grid[16 * y + x] != SPRING_ID:
            raise BuildError(f"world2: ({x}, {y}) is not a spring of map $18")
        grid[16 * y + x] = FLOOR3_ID
    for k, c in enumerate(gate_cells()):
        grid[c] = ids[k]
    springs = bytes(c for c in range(208) if grid[c] == SPRING_ID)
    n = rb.d[off(SPRING_LIST):off(SPRING_LIST) + 64].index(0)
    lst = bytes(rb.d[off(SPRING_LIST):off(SPRING_LIST) + n])
    if set(lst) - {16 * y + x for x, y in OUTER_SPRINGS} != set(springs):
        raise BuildError("world2: FF F3's list 5 is not map $18's springs")
    rb.patch(SPRING_LIST, lst, springs.ljust(n, b"\x00"), "2-3: FF F3 list 5 = the inner springs")
    _free(rb, ("free_cd_stage9", "free_d0_map18", "free_d0_theme10", "free_d0_coll10"))
    _arc_patch(rb, e, newtiles, ["free_cd_stage9", "free_cd_stage8", "free_c9_sheets"], "2-3: toy stage tiles (set 4 archive 9) + the gate")
    for a0, data, what, reg in ((0xD00000 + 2 * (THEME3 - 1), mdata, "metatiles", "free_d0_theme10"),
                                (0xD08000 + 2 * (THEME3 - 1), coll, "collisions", "free_d0_coll10")):
        order = ["free_d0_coll8", "free_d0_theme8"] if what == "collisions" else ["free_d0_theme8", "free_d0_coll8"]
        a = rb.alloc([reg] + order + ["d0"], data, f"2-3: theme $0A {what} + the gate")   # (theme 8's room left whole for 2-4)
        rb.patch(a0, bytes(rb.d[off(a0):off(a0) + 2]), rb.le16(a & 0xFFFF), f"2-3: theme $0A {what}")
    a = rb.alloc(["free_d0_map18", "free_d0_map17", "free_d4_options", "bulk"], lz.compress(bytes(grid)), "2-3: map $18 (inner springs, gate)")
    rb.patch(MAP3_PTR, b"\xf6\xaa\xd0", rb.le24(a), "2-3: map $18")


def _stage24(rb):
    """2-4: the gate's 3 x 2 cells (8 pictures: the shutter rolls up in the bottom middle one) as tiles of set 4 archive $0A
    (after its own) and metatiles of theme $0B (after its own), its 15 colors in BG palette 7 (set 4 palette $0A grown
    to it: nothing in the stage draws with it); map $1C with the closed picture at gate4_cells()."""
    from PIL import Image
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (ARC4 - 1)
    size, src = _w(rb, e + 2), int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little")
    if (size, src) != (0xB80, 0xCD6697):
        raise BuildError("world2: set 4 archive $0A is not SB5's")
    tiles = _lz(rb, src, size)
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 4) + 2 * (ARC4 - 1)
    p = 0x810000 + _w(rb, pt)
    if (_w(rb, p), _w(rb, p + 2)) != (32, 80):
        raise BuildError("world2: set 4 palette $0A is not SB5's")
    mt, ct = _w(rb, 0xD00000 + 2 * (THEME4 - 1)), _w(rb, 0xD08000 + 2 * (THEME4 - 1))
    if (mt, ct) != (0x0AE6, 0x81A8):
        raise BuildError("world2: theme $0B is not SB5's")
    ids = THEME4_IDS
    if any(_w(rb, 0xD00000 + mt + 8 * i + 2 * k) >> 10 & 7 == GATE4_PAL for i in range(ids) for k in range(4)):
        raise BuildError(f"world2: theme $0B draws with palette {GATE4_PAL}")
    im = Image.open(os.path.join(ASSETS, GATE4_PNG)).convert("RGB")
    if im.size != (48, 32 * GATE4_PICS):
        raise BuildError(f"assets/world2/{GATE4_PNG} must be 48 x {32 * GATE4_PICS}")
    px = np.array(im).astype(int) >> 3
    colors = sorted({tuple(int(v) for v in c) for row in px for c in row}, key=sum)
    if len(colors) > 15:
        raise BuildError(f"{GATE4_PNG}: {len(colors)} colors (15 at most)")
    pal = [0] + [r | g << 5 | b << 10 for r, g, b in colors] + [0] * (15 - len(colors))
    old = bytes(rb.d[off(p):off(p) + 4 + 2 * 80])
    a = rb.alloc(["free_81_stage45", "free_81_stage2", "free_81", "free_81_tankpal", "bank81"], struct.pack("<HH", 32, 96) + old[4:] + struct.pack("<16H", *pal),
                 f"2-4: set 4 palette $0A + palette {GATE4_PAL} (the gate's colors)")
    rb.patch(pt, rb.le16(p & 0xFFFF), rb.le16(a & 0xFFFF), "2-4: set 4 palette $0A (grown to palette 7)")
    idx = np.array([[1 + colors.index(tuple(int(v) for v in c)) for c in row] for row in px], np.uint8)
    newtiles, meta, cells = _door(tiles, [idx[32 * k:32 * k + 32] for k in range(GATE4_PICS)], GATE4_PAL, ids)
    GATE4_IDS[:] = cells[4::6]                       # (the bottom middle cell: the shutter)
    if any(cells[6 * k + c] != cells[c] for k in range(GATE4_PICS) for c in (0, 1, 2, 3, 5)):
        raise BuildError(f"{GATE4_PNG}: only the bottom middle cell may change between the pictures")
    mdata = bytes(rb.d[off(0xD00000 + mt):off(0xD00000 + mt) + 8 * ids]) + struct.pack(f"<{len(meta)}H", *meta)
    coll = bytes(rb.d[off(0xD00000 + ct):off(0xD00000 + ct) + ids]) + b"\x80" * (len(meta) // 4)
    if int.from_bytes(rb.d[off(MAP4_PTR):off(MAP4_PTR) + 3], "little") != MAP4:
        raise BuildError("world2: map $1C is not SB5's")
    grid = bytearray(_lz(rb, MAP4, 256))
    gc = gate4_cells()
    if [grid[c] for c in gc] != [0x04, 0x04, 0x04, 0x03, 0x03, 0x03]:
        raise BuildError("world2: 2-4's gate cells are not top wall over floor")
    for k, c in enumerate(gc):
        grid[c] = cells[k]
    _free(rb, ("free_cd_stage10", "free_d0_map1c", "free_d0_theme11", "free_d0_coll11"))
    _arc_patch(rb, e, newtiles, ["free_cd_stage10", "free_cd_stage9", "free_cd_stage8", "free_c9_sheets"], "2-4: stage tiles (set 4 archive $0A) + the gate")
    for a0, data, what in ((0xD00000 + 2 * (THEME4 - 1), mdata, "metatiles"), (0xD08000 + 2 * (THEME4 - 1), coll, "collisions")):
        a = rb.alloc(["free_d0_theme11", "free_d0_coll11", "free_d0_theme8", "free_d0_coll8", "d0"], data,
                     f"2-4: theme $0B {what} + the gate")
        rb.patch(a0, bytes(rb.d[off(a0):off(a0) + 2]), rb.le16(a & 0xFFFF), f"2-4: theme $0B {what}")
    a = rb.alloc(["free_d0_map1c", "free_d0_map18", "free_d0_map17", "free_d4_options", "bulk"], lz.compress(bytes(grid)),
                 "2-4: map $1C (gate)")
    rb.patch(MAP4_PTR, rb.le24(MAP4), rb.le24(a), "2-4: map $1C")


def _stage25(rb):
    """2-5: its gate pictures' metatiles (GATE5_IDS), the switch's and the fragile floor's (sb1_stages' variants), SB5's
    fragile floor (FF FB) pointed at a list table with 2-5's list and its metatiles through w25_crack."""
    info = STAGE5_INFO
    if "variants" not in info:
        raise BuildError("world2: 2-5's stage pictures are not set (build.py, from sb1_stages)")
    v, grid = info["variants"], info["grid"]
    gate = [(c & 15, c >> 4) for c in gate_cells()]
    ids = []
    for k in range(1, GATE5_PICS + 1):
        got = v[f"sb6_2-5_gate{k}"]
        if set(got) - set(gate):
            raise BuildError(f"world2: 2-5's gate picture {k} changes cells out of the gate's: {sorted(set(got) - set(gate))}")
        ids += [got.get(xy, int(grid[xy[1], xy[0]])) for xy in gate]
    GATE5_IDS[:] = ids
    lit, crack, hole = v["sb6_2-5_lit"], v["sb6_2-5_crack"], v["sb6_2-5_hole"]
    if set(lit) != {SWITCH5} or set(crack) != set(FRAGILE5) or set(hole) != set(FRAGILE5):
        raise BuildError("world2: 2-5's switch / fragile floor pictures are not at SWITCH5 / FRAGILE5")
    if len(set(crack.values())) != 1 or len(set(hole.values())) != 1:
        raise BuildError("world2: 2-5's fragile floor cells must look alike (one cracked id, one hole id: SB5's FF FB)")
    if len(FRAGILE5) > 16:
        raise BuildError("world2: SB5's FF FB holds 16 cells")
    ptrs = bytes(rb.d[off(FRAGILE_PTRS):off(FRAGILE_PTRS) + 15])
    return dict(sw_lit=lit[SWITCH5], sw_dark=int(grid[SWITCH5[1], SWITCH5[0]]), crack=next(iter(crack.values())),
                hole=next(iter(hole.values())), ptrs=ptrs)


def _stage26(rb):
    """2-6: its gate pictures' metatiles (GATE6_IDS, cells gate6_cells()), FF F1's list RING_LIST = its rings."""
    info = STAGE6_INFO
    if "variants" not in info:
        raise BuildError("world2: 2-6's stage pictures are not set (build.py, from sb1_stages)")
    v, grid = info["variants"], info["grid"]
    gate = [(c & 15, c >> 4) for c in gate6_cells()]
    ids = []
    for k in range(1, GATE5_PICS + 1):
        got = v[f"sb6_2-6_gate{k}"]
        if set(got) - set(gate):
            raise BuildError(f"world2: 2-6's gate picture {k} changes cells out of the gate's: {sorted(set(got) - set(gate))}")
        ids += [got.get(xy, int(grid[xy[1], xy[0]])) for xy in gate]
    GATE6_IDS[:] = ids
    rb.patch(SPAWN6, bytes.fromhex("21 01 01 0D 01"), bytes([0x21, *START6[0], *START6[1]]),
             "2-6: P1 / P2 start as 1-6's (P3 / P4 two cells beside them: asm/coop_e4.asm anchors' boss spots)")
    for x, y in RINGS6:
        if grid[y, x] in (0,) or (x % 2 == 0 and y % 2 == 0) or not (1 <= x <= 13 and 3 <= y <= 11):
            raise BuildError(f"world2: 2-6's ring ({x}, {y}) is not on its floor")
    at = RING_PTRS + 3 * RING_LIST
    lst = bytes(16 * y + x for x, y in sorted(RINGS6, key=lambda v: (v[1], v[0]))) + b"\x00"
    a = rb.alloc("bulk", lst, "2-6: its gold rings (FF F1 list 0)")
    rb.patch(at, bytes.fromhex("093AC2"), rb.le24(a), "FF F1 list 0 (SB5's $20, not played) -> 2-6's rings")


def gate6_cells():
    return [16 * y + x for y in (GATE6[1] - 1, GATE6[1]) for x in (GATE6[0] - 1, GATE6[0], GATE6[0] + 1)]


def gate4_cells():
    return [16 * y + x for y in (GATE4[1] - 1, GATE4[1]) for x in (GATE4[0] - 1, GATE4[0], GATE4[0] + 1)]


def _fires(rb):
    """SB5's ember (type $0B's record, tiles, colors) in type $10's slot and its red flame (type $0C) in one 15-color
    palette: the cheapest pair of colors (pixels of the rarer one x distance) merged until 15 are left."""
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 8)
    pc = 0x810000 + _w(rb, pt + 2 * (FIRE_PAL - 1))
    at = 0xE30000 + _w(rb, 0xC01C96 + 2 * 8)
    ef, ee = at + 8 * (0x0E - 1), at + 8 * (EMBER_ARC - 1)
    if (pc, _w(rb, pc + 2)) != (0x818A64, 14) or int.from_bytes(rb.d[off(ef) + 4:off(ef) + 7], "little") != 0xCB3460 or \
            int.from_bytes(rb.d[off(ee) + 4:off(ee) + 7], "little") != 0xCB4B29:
        raise BuildError("world2: SB5's flame (type $0C) or type $10 is not SB5's")
    sets = [(BASE["ember"], BASE["ember_colors"]), (_lz(rb, 0xCB3460, 1920), [_w(rb, pc + 4 + 2 * k) for k in range(14)])]
    tiles = [[_tile(t[32 * i:32 * i + 32]) for i in range(len(t) // 32)] for t, _ in sets]
    count = {}
    for ts, (_, cs) in zip(tiles, sets):
        for t in ts:
            for row in t:
                for v in row:
                    if v:
                        count[cs[v]] = count.get(cs[v], 0) + 1
    rgb = lambda c: (c & 31, c >> 5 & 31, c >> 10 & 31)
    left, into = dict(count), {c: c for c in count}
    while len(left) > 15:
        a, b = min(((a, b) for a in left for b in left if a < b),
                   key=lambda p: min(left[p[0]], left[p[1]]) * sum((x - y) ** 2 for x, y in zip(rgb(p[0]), rgb(p[1]))))
        if left[a] < left[b]:
            a, b = b, a
        left[a] += left.pop(b)
        into = {c: a if k == b else k for c, k in into.items()}
    colors = sorted(left)
    err = sum(n * sum((x - y) ** 2 for x, y in zip(rgb(c), rgb(into[c]))) for c, n in count.items()) / sum(count.values())
    out = [b"".join(encode_4bpp(np.array([[colors.index(into[cs[v]]) + 1 if v else 0 for v in row] for row in t], np.uint8)) for t in ts)
           for ts, (_, cs) in zip(tiles, sets)]
    entry = struct.pack("<HH", _w(rb, pc), 16) + struct.pack("<16H", 0, *colors, *[0] * (15 - len(colors)))
    _free(rb, ("free_cb_type10", "free_cb_flame", "free_81_palbc", "free_81_pal10"))
    regs = ["free_cb_flame", "free_cb_type10", "free_d4_options", "bulk"]
    _arc_patch(rb, ef, out[1], regs, "2-2's flame tiles (set 8 archive $0E), the fires' palette")
    _arc_patch(rb, ee, out[0], regs, "2-2's ember tiles (set 8 archive $12), the fires' palette")
    a = rb.alloc(["free_81_palbc", "bank81"], entry, "2-2's fires: OBJ palette (set 8 palette $0C, 16 colors)")
    rb.patch(pt + 2 * (FIRE_PAL - 1), b"\x64\x8a", rb.le16(a & 0xFFFF), "set 8 palette $0C: 16 colors")
    rec = RECORDS + 16 * (EMBER - 1)
    rb.patch(rec, TYPE10_REC, bytes([EMBER_ARC, FIRE_PAL]) + ORANGE_REC[2:], "2-2's ember: SB5's type $0B record in type $10's slot")
    return err, len(count)


def boiler_kind(rb):
    """SB5's object kind 6 (the boiler's door, set 4 archive $2C / palette $2A) in the Gurorin's set 8 archive / palette."""
    old = bytes(rb.d[off(0xC0CE12):off(0xC0CE12) + 10])
    if old != bytes.fromhex("4904c02a2c23150024d7"):
        raise BuildError("world2: object kind 6 is not SB5's")
    return rb.alloc("c0_hi", old[:1] + bytes([8, 0x38, 0x32, 0x32]) + old[5:], "2-2: its boiler door's object kind")


def _enemy(rb):
    """SB5's 1-3 bomb enemy in the statues' palette (entries 9-15 get its colors, the others the nearest)."""
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 8)
    ps = 0x810000 + _w(rb, pt + 2 * (STATUE_PAL - 1))
    ns = _w(rb, ps + 2)
    cs = [_w(rb, ps + 4 + 2 * k) for k in range(ns)]
    cb = BASE["colors"]
    if ps & 0xFFFF != 0x8A10 or ns != 9:
        raise BuildError("world2: set 8 palette 9 is not SB5's")
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 8) + 8 * (ENEMY_ARC - 1)
    if int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little") != 0xCB300D:
        raise BuildError("world2: set 8 archive $0D is not SB5's")
    data = BASE["tiles"]
    tiles = [_tile(data[32 * i:32 * i + 32]) for i in range(len(data) // 32)]
    use = {}
    for t in tiles:
        for row in t:
            for v in row:
                if v:
                    use[v] = use.get(v, 0) + 1

    def dist(a, b):
        return sum(((a >> s & 31) - (b >> s & 31)) ** 2 for s in (0, 5, 10))
    have = {k: cs[k] for k in range(1, 9)}
    for _ in range(7):                                   # each free entry: the color that gains most
        best = max(use, key=lambda v: use[v] * min(dist(cb[v], c) for c in have.values()))
        have[max(have) + 1] = cb[best]
    lut = {v: min(have, key=lambda k: dist(cb[v], have[k])) for v in use}
    err = sum(use[v] * dist(cb[v], have[lut[v]]) for v in use) / sum(use.values())
    out = b"".join(encode_4bpp(np.array([[lut.get(v, 0) for v in row] for row in t], np.uint8)) for t in tiles)
    entry = struct.pack("<HH", _w(rb, ps), 16) + struct.pack("<16H", cs[0], *(have[k] for k in range(1, 16)))
    _free(rb, ("free_cb_bombenemy", "free_81_pal9"))
    _arc_patch(rb, e, out, ["free_cb_bombenemy", "free_d4_options", "bulk"],
               "2-1's bomb enemy tiles (SB5's type 02; set 8 archive $0D), statues' palette")
    a = rb.alloc(["free_81", "bank81"], entry, "statues' and bomb enemy's OBJ palette (set 8 palette 9, 16 colors)")
    rb.patch(pt + 2 * (STATUE_PAL - 1), b"\x10\x8a", rb.le16(a & 0xFFFF), "set 8 palette 9: 16 colors")
    rec = RECORDS + 16 * (BOMB - 1)
    rb.patch(rec, ORANGE_REC, bytes([ENEMY_ARC, STATUE_PAL]) + BOMB_REC[2:], "2-1's bomb enemy: SB5's type 02 record in type $0B's slot")
    return err


def _toy_kick(rb):
    """The toy stages' ($24-$26) kicked soft block: SB5's palette (set 4 $2B, 32 colors) needs two free OBJ slots, which
    4 players and a Louie never leave (no kick at all); its piece only uses the second row: that row alone, 16 colors,
    and the animation that draws with the slot's own palette ($13, as the castle's)."""
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 4) + 2 * (TOY_KICK_PAL - 1)
    e = 0x810000 + _w(rb, pt)
    rec = bytes(rb.d[off(e):off(e) + 68])
    if rec[:4] != bytes([0, 0, 32, 0]):
        raise BuildError("world2: set 4 palette $2B is not SB5's 32 colors")
    rb.patch(e, rec, struct.pack("<HH", 0, 16) + rec[36:68], "toy stages' kicked soft block: 16 colors")
    for stage in TOY_STAGES:
        at = 0x80C21C + 3 * (stage - 0x0D)
        rb.patch(at, bytes([0x18, TOY_KICK_PAL, 0x2D]), bytes([0x13]), f"stage ${stage:02X}: kicked soft block's animation")


BASE = {}
SYMS = {}


def capture(rb):
    """SB5's type 02 (record, tiles, colors) before the SB1 enemies replace them (tools/build.py: first)."""
    if bytes(rb.d[off(RECORDS + 16):off(RECORDS + 32)]) != BOMB_REC:
        raise BuildError("world2: SB5's type 02 record is not the expected one")
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 8) + 8 * (BOMB_REC[0] - 1)
    size, src = _w(rb, e + 2), int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little")
    if (size, src) != (0x400, 0xCB0461):
        raise BuildError("world2: set 8 archive 4 is not SB5's")
    BASE["tiles"] = _lz(rb, src, size)
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 8)
    p = 0x810000 + _w(rb, pt + 2 * (BOMB_REC[1] - 1))
    BASE["colors"] = [_w(rb, p + 4 + 2 * k) for k in range(16)]
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 8) + 8 * (ENEMY_ARC - 1)      # SB5's ember (type $0B)
    if (_w(rb, e + 2), int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little")) != (1600, 0xCB300D):
        raise BuildError("world2: set 8 archive $0D is not SB5's")
    BASE["ember"] = _lz(rb, 0xCB300D, 1600)
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (0x2C - 1)           # SB5's boiler door (object kind 6: T 3 mappings 3, 2,
    if int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little") != 0xCF173C:    # $21, $22 = its first 4 pictures)
        raise BuildError("world2: set 4 archive $2C is not SB5's")
    p = 0x810000 + _w(rb, 0x810000 + _w(rb, 0xC00379 + 2 * 4) + 2 * (0x2A - 1))
    words, t = [0] + [_w(rb, p + 4 + 2 * k) for k in range(1, 16)], _lz(rb, 0xCF173C, 1024)
    pics = []
    for k in range(4):
        tl, bl, tr, br = (np.array(_tile(t[32 * (4 * k + i):32 * (4 * k + i) + 32])) for i in range(4))
        pics.append(np.array(words)[np.block([[tl, tr], [bl, br]])])
    from . import sb1_enemies
    sb1_enemies.PRE["boiler"] = [np.where(a == 0, 0, a) for a in pics]
    p = 0x810000 + _w(rb, pt + 2 * (ENEMY_PAL - 1))
    BASE["ember_colors"] = [_w(rb, p + 4 + 2 * k) for k in range(_w(rb, p + 2))]


def ai_gate(rb):
    """(After magnet.apply, which frees the mine setup.) 2-6: a bomber's update ($C4:0152, JSL'd every frame for each
    bomber, $8D = seat: JSR $0164 hit flag, JSR $2C26 cell, JSR $0174 SB5's AI (its pad), JSR $2F1F pad, JSR $30DD move)
    runs without the AI for the Magnet Bomber while its start holds the seats or while it flees: asm/world2.asm w26_ai
    (carry) sets its pad instead. Bank $C4 code (JSR from $C4:0152), in SB5's freed mine setup (features/magnet.py):
        jsr $0164 / lda $8D / cmp #4 / bne back / jsl w26_ai / bcc back
        jsr $2C26 / bcs out / jsr $2F1F / jsr $30DD     ; $C4:0155-$0163 without the AI
    out: pla / pla / rtl                                ; (out of $C4:0152)
    back: rts"""
    ai = SYMS["ai6"]
    code = bytes([0x20, 0x64, 0x01, 0xA5, 0x8D, 0xC9, 0x04, 0xD0, 20, 0x22, ai & 0xFF, ai >> 8 & 0xFF, ai >> 16,
                  0x90, 14, 0x20, 0x26, 0x2C, 0xB0, 6, 0x20, 0x1F, 0x2F, 0x20, 0xDD, 0x30, 0x68, 0x68, 0x6B, 0x60])
    if code[29] != 0x60 or code[26] != 0x68:
        raise BuildError("2-6: AI gate layout")
    at = rb.alloc("free_c4_mine", code, "2-6: the Magnet Bomber's update without SB5's AI while its start holds the "
                                        "seats or it flees (asm/world2.asm w26_ai)")
    if at >> 16 != 0xC4:
        raise BuildError("2-6: the AI gate must be in bank $C4")
    rb.patch(0xC40152, bytes.fromhex("20 64 01"), bytes([0x20, at & 0xFF, at >> 8 & 0xFF]),
             "a bomber's update: through 2-6's gate (world2.ai_gate)")


def _jsl(a):
    return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16])


def _escape(rb, syms):
    """2-6's end (ESC6_*, asm/world2.asm w26_*): SB5's bomber hit, death and cell code send the Magnet Bomber away."""
    rb.patch(0xC42D36, bytes.fromhex("BD 62 16 F0 15 DE 62 16"), _jsl(syms["w26_hit"]) + bytes.fromhex("B0 14 EA EA"),
             "2-6: the Magnet Bomber's last hit sends it away (w26_hit; BCS $2D50 = death)")
    rb.patch(0xC42CF0, bytes.fromhex("BD A2 15 89 04"), _jsl(syms["w26_guard"]) + bytes([0xEA]),
             "2-6: nobody is hit while the Magnet Bomber flees; its end at the gate (w26_guard)")
    rb.patch(0xC42C45, bytes.fromhex("8D CB 1C 89 40 F0 32"), _jsl(syms["w26_cell"]) + bytes.fromhex("F0 33 EA"),
             "2-6: the fleeing Magnet Bomber takes no item, no portal (w26_cell)")
    rb.patch(0xC43DB3, bytes.fromhex("CE 50 1D 20 ED 3D"), _jsl(syms["w26_dead"]) + bytes.fromhex("EA EA"),
             "2-6: the Magnet Bomber that fled leaves $1D50 alone (w26_dead)")


def apply(rb):
    err = _enemy(rb)
    _toy_kick(rb)
    _stage(rb)
    fires = _fires(rb)
    _stage22(rb)
    _stage23(rb)
    _stage24(rb)
    s5 = _stage25(rb)
    _stage26(rb)
    _free(rb, ("free_cc_type37", "free_cc_type3b"))   # (the Gurorin replaced set 8 archive $32, the Poyos
    #   archive $30: sb1_enemies.apply)
    if len(THEME5_TABLES) != 2 or len(THEME6_TABLES) != 2:
        raise BuildError("world2: 2-5's / 2-6's theme tables are not set (build.py, from sb1_stages)")
    at, old, new = SPRINGS5
    rb.patch(at, bytes.fromhex(old), bytes.fromhex(new), "2-5: no springs (SB5's FF F3 6 / FF E3 left out)")
    _free(rb, ("free_d0_map19", "free_c2_springs6", "free_c2_fragptrs"))
    # the themes past SB5's, in id order from THEME5: their tables' words in bank $D0 (asm/world2.asm w2_theme)
    themes = [THEME5_TABLES, THEME6_TABLES, world3.THEME_TABLES, world3.HALL_TABLES, world3.THEME32_TABLES,
              *world3.ROOM3_TABLES.values(), *world3.BOSS3_TABLES.values(), world3.VENUS_TABLES]
    ids = [THEME5, THEME6, world3.THEME, world3.HALL_THEME, world3.THEME32, *(r["theme"] for r in world3.ROOM3.values()),
           *(b["theme"] for b in world3.BOSS3.values()), world3.VENUS["theme"]]
    if ids != list(range(THEME5, THEME5 + len(ids))) or any(len(t) != 2 for t in themes):
        raise BuildError("world2: the themes past SB5's must follow each other, their tables set")
    theme_tab = rb.alloc("bulk", struct.pack(f"<{2 * len(themes)}H", *[t[0] & 0xFFFF for t in themes],
                                             *[t[1] & 0xFFFF for t in themes]),
                         "themes past SB5's (2-5, 2-6, 3-1, the World 3 Hall, 3-2, 3-3 on): metatile / collision table words (w2_theme)")
    reg = rb.regions["c5"]
    runs, syms = asar.assemble_into(rb.d, ASM, {
        "THEMEX": f"${THEME5:02X}", "THEMEMT": f"${THEME5_TABLES[0] & 0xFFFF:04X}", "THEMECT": f"${THEME5_TABLES[1] & 0xFFFF:04X}",
        "C5": f"${reg.cursor:06X}", "STAGE": f"${MAGNET_STAGE:02X}", "SMDIR": f"${SMDIR:06X}", "COUNT": str(len(MAGNETS)),
        "FIRST": str(MAGNET_ID), "CELLS": ",".join(f"${16 * y + x:02X}" for x, y, _ in MAGNETS),
        "WAYS": ",".join(str(w) for _, _, w in MAGNETS),
        "GATETIME": f"${GATE_TIME:06X}", "GATEWAIT": str(GATE_WAIT), "GATEMID": str(GATE_MID),
        "GATECELL": f"${16 * GATE[1] + GATE[0]:02X}", "GATECELLS": ",".join(f"${c:02X}" for c in gate_cells() * (len(GATE_IDS + HATCH_IDS + GATE3_IDS + GATE5_IDS) // 6)
                                                       + gate6_cells() * (len(GATE6_IDS) // 6)),
        "GATEIDS": ",".join(str(i) for i in GATE_IDS + HATCH_IDS + GATE3_IDS + GATE5_IDS + GATE6_IDS),
        "STAGE6": f"${STAGE6:02X}", "STAGE7": f"${STAGE7:02X}", "STAGE8": f"${world3.VENUS['stage']:02X}", "HALL3": f"${world3.HALL:02X}", "GATE6OFF": str(len(GATE_IDS + HATCH_IDS + GATE3_IDS + GATE5_IDS)),
        "GATECELL6": f"${16 * GATE6[1] + GATE6[0]:02X}", "THEMEX6": f"${THEME6:02X}",
        "THEMETAB": f"${theme_tab:06X}", "THEMEN": str(len(themes)), "STAGE3": f"${GATE3_STAGE:02X}", "STAGE2": f"${HATCH_STAGE:02X}",
        "STAGE4": f"${GATE4_STAGE:02X}", "GATECELL4": f"${16 * GATE4[1] + GATE4[0]:02X}", "GATE4STEP": str(GATE4_STEP),
        "GATE4IDS": ",".join(str(i) for i in GATE4_IDS),
        "HREQ": f"${HATCH_REQ:06X}", "HMADE": f"${HATCH_MADE:06X}", "GATESTEP": str(HATCH_STEP), "HWAIT": str(HATCH_WAIT), "HSTEP": str(HATCH_STEP),
        "HLOAD": str(HATCH_LOAD), "HPASS": str(HATCH_PASS),
        "STAGE5": f"${STAGE5:02X}", "GATE5OFF": str(len(GATE_IDS + HATCH_IDS + GATE3_IDS)), "GATE5STEP": str(GATE5_STEP),
        "GATE5PICS": str(GATE5_PICS), "LIGHT": f"${LIGHT:06X}", **_dark_defs(),
        "SWCELL": f"${16 * SWITCH5[1] + SWITCH5[0]:02X}", "SWLIT": f"${s5['sw_lit']:02X}", "SWDARK": f"${s5['sw_dark']:02X}",
        "CRACKID": f"${s5['crack']:02X}", "HOLEID": f"${s5['hole']:02X}",
        "FRAGPTRS": ",".join(f"${b:02X}" for b in s5["ptrs"]),
        "FRAGCELLS": ",".join(f"${16 * y + x:02X}" for x, y in FRAGILE5),
        "W26MUSIC": str(START6_MUSIC), "W26GO": str(START6_MUSIC + START6_HOLD), "FUSE": f"${start_shield.FUSE:02X}",
        "ESCDROP": str(ESC6_DROP), "ESCGO": str(ESC6_GO), "ESCGIVEUP": str(ESC6_GIVEUP >> 6), "MAGITEM": "$0F",
        "GATEY6": f"${16 * GATE6[1]:02X}"})   # noqa
    start, end = reg.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"world2.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("c5", bytes(out[off(start):off(end)]), "2-1's bomb enemy and magnets (asm/world2.asm)")
    rb.patch(0xC30F1E, bytes.fromhex("A9 00 9D 4A 16"), b"\x22" + rb.le24(syms["w2_safe"]) + b"\xEA",
             "bomb enemy: immune from its transformation's start (asm/world2.asm w2_safe)")
    rb.patch(0xC30FB8, bytes.fromhex("A9 FB 3D A2 15 9D A2 15"), b"\xEA" * 8,"bomb enemy: still immune while it comes back")
    rb.patch(0xC30FE0, bytes.fromhex("A9 02 9D DD 1E"), b"\x22" + rb.le24(syms["w2_back"]) + b"\xEA",
             "bomb enemy: back, vulnerable again (asm/world2.asm w2_back)")
    rb.patch(0xC03638, bytes.fromhex("AD 7D 1B 20 5E 36 85 99 AD 7D 1B 29 FF 00 3A 0A AA BF 00 80 D0 85 9C"),
             b"\x22" + rb.le24(syms["w2_theme"]) + b"\xEA" * 19,"field set-up: theme tables (asm/world2.asm w2_theme: 2-5's theme)")
    SYMS["start"], SYMS["gate"], SYMS["hatch"] = syms["w2_magnets_start"], syms["w2_gate_start"], syms["w2_hatch_start"]
    SYMS["light"] = syms["w25_light_start"]
    SYMS.update(darkl=syms["w25_darkl"], litl=syms["w25_litl"])
    SYMS["intro6"], SYMS["shield6"], SYMS["ai6"] = syms["w26_intro"], syms["w26_shield"], syms["w26_ai"]  # (start_shield.py: shield6)
    _escape(rb, syms)
    for at in (0xC15389, 0xC15390, 0xC15397):     # (LDA $C23BE4,X: the list's 3 bytes)
        rb.patch(at, rb.le24(FRAGILE_PTRS), rb.le24(syms["w25_lists"]), "FF FB (fragile floor): list pointers with 2-5's (asm/world2.asm w25_lists)")
    rb.patch(0xC15409, bytes.fromhex("BF 16 3C C2"), bytes([0x22]) + rb.le24(syms["w25_crack"]),
             "FF FB (fragile floor): the cracked / hole metatiles of 2-5's theme (asm/world2.asm w25_crack)")
    return dict(err=err, fires=fires)


def stage_enemies(stage):
    """`A2 x y type` scripts of a World 2 stage whose enemies are placed here, else None (2-6: its rival, the Magnet Bomber
    (FF 7C seat - 1, x, y, character), and its rings (FF F1 list, FF F2: no random soft block))."""
    if stage == STAGE6:
        # FF 7B 1 first (SB5's boss start $C4:3C60, as 1-6's first duel: the rival's AI pointers $0FEA/$0FEF + seat;
        # without it the AI jumped through $0000)
        return [bytes([0xFF, 0x7B, 0x01, 0xFF, 0x7C, 0x03, MAGNET_AT[0], MAGNET_AT[1], MAGNET_RIVAL, 0x00]),
                bytes([0xFF, 0xF1, RING_LIST, 0xFF, 0xF2, 0x00])]
    if stage not in ENEMIES:
        return None
    return [bytes([0xA2, x, y, t, 0x00]) for x, y, t in ENEMIES[stage]]
