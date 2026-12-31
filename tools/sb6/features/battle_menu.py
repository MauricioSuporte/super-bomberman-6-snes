"""Battle Mode's menus as SB6 Unity's (BattleModeMenu.cs), in place of SB5's: SINGLE OR TAG? -> PLAYER SELECT -> CHARACTER
SELECT (features/picker.py) -> TEAM MEMBERS (tag) -> RULE CONFIG -> STAGE SELECT (24 stages, then their 5 layouts) -> SPECIFIC
SETTINGS (handicap, items, Louies, music, START). B goes back one step everywhere.

BG2 = Unity's own 256 x 224 screens (assets/battle/menu/<screen>1.png / 2.png, swapped as Unity's): one set of tiles for every screen
(`backgrounds`), a map each, so that a change of screen is only a map. Texts: BG3 (`font`)."""
import os
import struct

import numpy as np
from PIL import Image

from .. import asar, memo
from ..mdtable import BMENU
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import arena, unpack
from .arena import _two_palettes

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASSETS = os.path.join(ROOT, "assets", "battle", "menu")
SCREENS = ("SingleOrTagMenu", "PlayerSelectMenu", "TeamMembers", "RuleConfig", "StageSelect", "SpecifcSettings",
           "Select Handicap", "Select Items", "Select Louies", "Select Music")     # (Unity's file names)
BG_PALS = (2, 3)                # their BG palettes
MAX_TILES = 512
WORK, MINIBUF = 0x1C00, 0xB800     # $7F while the menus are up ($1000: a stage's layouts, $D000 / $D800: BG3's and BG1's maps)
TASK = 0xC68180                 # mode 4's script table: its task 8


@memo.disk("sb6.features.arena", "sb6.snesgfx")
def _backgrounds(pics):
    """(tiles, 2 palettes, a 32 x 28 map of words a picture) of 224 x 256 pictures of BGR15 colors."""
    quads = [(n, y, x, p[y:y + 8, x:x + 8]) for n, p in enumerate(pics) for y in range(0, 224, 8) for x in range(0, 256, 8)]
    pals, near = _two_palettes([t for *_, t in quads])
    luts = [{c: i + 1 for i, c in enumerate(p)} for p in pals]
    tiles, known, maps = bytearray(), {}, [bytearray() for _ in pics]
    for n, _, _, t in quads:
        t = np.vectorize(lambda c: near.get(c, c))(t)
        p = next(k for k, l in enumerate(luts) if all(c in l for c in t.reshape(-1).tolist()))
        idx = np.vectorize(luts[p].get)(t).astype(np.uint8)
        for k, f in enumerate((idx, idx[:, ::-1], idx[::-1], idx[::-1, ::-1])):
            e = encode_4bpp(f)
            if e in known:
                word = known[e] | k << 14
                break
        else:
            word = known[encode_4bpp(idx)] = len(tiles) // 32
            tiles += encode_4bpp(idx)
        maps[n] += (word | BG_PALS[p] << 10).to_bytes(2, "little")
    return bytes(tiles), pals, [bytes(m) for m in maps]


def backgrounds():
    pics = []
    for s in SCREENS:
        for k in (1, 2):
            a = np.asarray(Image.open(os.path.join(ASSETS, f"{s}{k}.png")).convert("RGB")).astype(np.int32) >> 3
            if a.shape != (224, 256, 3):
                raise BuildError(f"{s}{k}.png: 256 x 224 expected")
            pics.append(a[..., 0] | a[..., 1] << 5 | a[..., 2] << 10)
    tiles, pals, maps = _backgrounds(pics)
    if len(tiles) > 32 * MAX_TILES:
        raise BuildError(f"battle menus: {len(tiles) // 32} background tiles, {MAX_TILES} at most")
    return tiles, pals, maps


# ---- texts, miniatures ----------------------------------------------------
GLYPHS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:?!.-+/'>"
ARROW = GLYPHS.index(">")
# BG3 colors (Unity's ruleGreenHex, ruleBlueHex; the chosen row yellow): [clear, letter, -, shadow]
TEXT = ((255, 255, 255), (0, 255, 60), (90, 170, 255), (255, 232, 72))
A_LABEL, A_VALUE, A_SEL = (0x20 | p << 2 for p in (1, 2, 3))
VALUE_X = 15                    # a value's column after its label's
MINI = 224                      # a stage's miniature: 6 tiles, 16 colors
KINDS = 6                       # ground, soft block, wall, other wall, border, start


def _c15(c):
    return (c[0] >> 3) | (c[1] >> 3) << 5 | (c[2] >> 3) << 10


def text(s):
    if any(ch not in GLYPHS for ch in s):
        raise BuildError(f"battle menus: no letter for {s!r}")
    return bytes(GLYPHS.index(ch) for ch in s) + b"\xFF"


def font(glyphs=GLYPHS):
    """2bpp tiles of the letters (PressStart2P 8): color 1, its shadow 3."""
    from PIL import ImageDraw
    from .achievements import _font
    out = bytearray()
    for ch in glyphs:
        im = Image.new("1", (9, 9))
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((0, 0), ch, fill=1, font=_font())            # (at its place on the line: the dot and the comma low)
        m = np.array(im, bool)
        m[8], m[:, 8] = False, False
        shadow = np.zeros((9, 9), bool)
        shadow[1:, 1:] = m[:-1, :-1]
        idx = np.where(m, 1, np.where(shadow, 3, 0))[:8, :8]
        for r in idx:
            out += bytes(sum(int(v >> b & 1) << 7 - i for i, v in enumerate(r)) for b in (0, 1))
    return bytes(out)


def _mini(stage):
    """A stage's miniature: 8 x 8 tiles of its ground, soft block, walls, border and start; 16 colors."""
    ids = list(range(1, 5)) + [arena.FRAME]
    g = np.full((13, 16), arena.GROUND, np.uint8)
    for k, n in enumerate(ids[:4]):
        g[6, 2 + 2 * k] = n
    bd = np.frombuffer(arena.border(), np.uint8).reshape(13, 16)
    g[6, 0] = bd[6, 0]
    g[0, 8] = bd[0, 8]
    p = arena.picture(str(stage), g).astype(np.int32)
    cell = lambda r, c: p[16 * r:16 * r + 16, 16 * c:16 * c + 16].reshape(8, 2, 8, 2, 3).mean((1, 3))
    pics = [cell(6, 2 + 2 * k) for k in range(4)] + [cell(0, 8)]
    if stage not in arena.WALLS2:
        pics[3] = pics[2]
    start = pics[0].copy()
    yy, xx = np.mgrid[0:8, 0:8]
    d = (yy - 3.5) ** 2 + (xx - 3.5) ** 2
    start[d < 13] = (20, 20, 20)
    start[d < 8] = (255, 255, 255)
    pics.append(start)
    im = Image.fromarray(np.concatenate(pics).clip(0, 255).astype(np.uint8)).quantize(15, dither=Image.Dither.NONE)
    pal = im.getpalette()[:45] + [0] * 45
    idx = np.asarray(im) + 1
    tiles = b"".join(encode_4bpp(idx[8 * k:8 * k + 8]) for k in range(KINDS))
    return tiles + struct.pack("<16H", 0, *(_c15(pal[3 * i:3 * i + 3]) for i in range(15)))


@memo.disk("sb6.features.arena", "sb6.snesgfx")
def _minis(_key):
    return b"".join(_mini(n) for n in range(1, 25))


# ---- choices (!CFG) and screens -------------------------------------------
C = dict(zip("MATCH SEAT TEAM COM WINS TIME SUDDEN REVENGE SHUFFLE STAGE LAYOUT HANDICAP ITEM".split(),
             (1, 2, 7, 12, 13, 14, 15, 16, 17, 18, 19, 20, 25)))
# item, SB5's id, how many Unity hides (GameManager.GetDefaultBattleModeHiddenItemAmount; eggs: its 4 to 8)
ITEMS = (("BOMB", 0x02, 12), ("FIRE", 0x01, 10), ("SKATE", 0x03, 8), ("KICK", 0x0B, 4), ("RED GLOVE", 0x11, 3),
         ("BLUE GLOVE", 0x0C, 3), ("PIERCE BOMB", 0x0D, 1), ("CONTROL", 0x04, 0), ("MAGNET BOMB", 0x0F, 1),
         ("SEARCH BOMB", 0x10, 0), ("BOMB PASS", 0x05, 1), ("VEST", 0x07, 0), ("HEART", 0x14, 0), ("EGG", 0x15, 5),
         ("SKULL", 0x12, 2))
C["MUSIC"] = C["ITEM"] + len(ITEMS)
CFGN = C["MUSIC"] + 1
DEFAULT = bytearray(CFGN)
DEFAULT[0] = 0xB6
DEFAULT[C["SEAT"]:C["SEAT"] + 5] = bytes((0, 1, 1, 1, 2))            # 1P a player, three COMs
DEFAULT[C["TEAM"]:C["TEAM"] + 5] = bytes((0, 1, 0, 1, 0))
DEFAULT[C["COM"]], DEFAULT[C["WINS"]], DEFAULT[C["TIME"]] = 1, 3, 1
DEFAULT[C["SUDDEN"]], DEFAULT[C["REVENGE"]] = 1, 1
DEFAULT[C["ITEM"]:C["MUSIC"]] = bytes(n for *_, n in ITEMS)

NAMES = ("NORMAL ZONE", "BOMB ZONE", "OIL SHOCK", "JUMP ZONE", "CONVEYOR BELT II", "CURVE BOMB", "CHOCOLATE WARP",
         "SECRET FLOWER ZONE", "DRIVE MY CART", "POWER ZONE", "GIN GIN DEATHMATCH", "MYSTERY CARTS", "LIGHT ZONE",
         "CASTLE ZONE", "HOLE ZONE", "HOPPING MAZE", "TRACTOR FIELD", "BOILER ROOM", "VOLCANO", "CORAL REEF", "PYRAMID",
         "FROZEN ZONE", "ELECTRIC ZONE", "BALLOON CASTLE")              # BattleModeMenu's battleStageNames
# stages 11-24: what opens them (Unity's BattleStageUnlocks; asm/battle_menu.asm is_open)
LOCKS = ("WIN STAGE 10", "WIN 7 AND 9", "WIN A STAGE", "CLEAR 2-1", "CLEAR 2-5", "WIN 2 STAGES", "WIN 3 STAGES", "CLEAR 2-2",
         "CLEAR 3-2", "CLEAR 3-3", "CLEAR 3-4", "CLEAR 3-5", "CLEAR 3-6", "WIN 5 STAGES")
S = dict(MATCH=0, PLAYERS=1, TEAM=2, RULES=3, STAGE=4, SETTINGS=5, HANDICAP=6, ITEMS=7, SLOT=8, NEW=9, ERASE=10)
OF_SCREEN = (0, 1, 2, 3, 4, 5, 6, 7, 4, 4, 4)                                    # their pictures in SCREENS
seats = lambda values, key, low=0: [(f"{i + 1}P", C[key] + i, values, low, 0) for i in range(5)]
digits = lambda a, b: [str(i) for i in range(a, b + 1)]
ROWS = {                        # (label, choice, its values, the first one's number, the screen it opens); first line, lines a row, column
    "MATCH": ([("SINGLE MATCH", 0, (), 0, 0), ("TAG MATCH", 0, (), 0, 0)], 13, 3, 11),
    "PLAYERS": (seats(("MAN", "COM", "OFF"), "SEAT"), 7, 3, 8),
    "TEAM": (seats(("RED TEAM", "BLUE TEAM"), "TEAM"), 7, 3, 6),
    "RULES": ([("COM LEVEL", C["COM"], digits(1, 3), 0, 0), ("WINS", C["WINS"], digits(1, 5), 1, 0),
               ("TIME", C["TIME"], ("1:00", "2:00", "3:00", "4:00", "5:00", "NO LIMIT"), 0, 0),
               ("SUDDEN DEATH", C["SUDDEN"], ("OFF", "ON", "RANDOM"), 0, 0),
               ("REVENGE", C["REVENGE"], ("OFF", "ON", "SUPER"), 0, 0),
               ("SHUFFLE", C["SHUFFLE"], ("NO", "YES"), 0, 0),
               ("MUSIC", C["MUSIC"], ("RANDOM", "SB2 A", "SB2 B", "SB2 C", "SB3", "SB5 A", "SB5 B"), 0, 0)], 5, 3, 5),
    "STAGE": ([], 0, 0, 0),
    "SETTINGS": ([("HANDICAP", 0, (), 0, S["HANDICAP"]), ("ITEMS", 0, (), 0, S["ITEMS"]),
                  ("START", 0, (), 0, 0)], 8, 3, 12),
    "HANDICAP": (seats(("NONE", "1 HEART", "2 HEARTS", "3 HEARTS", "4 HEARTS"), "HANDICAP"), 7, 3, 5),
    "ITEMS": ([(n, C["ITEM"] + i, digits(0, 15), 0, 0) for i, (n, *_) in enumerate(ITEMS)], 6, 1, 7),
    # the stage creator's (asm/creator.asm cr_accept)
    "SLOT": ([(s, 0, (), 0, 0) for s in ("EDIT", "PLAY", "COPY", "ERASE")], 8, 3, 13),
    "NEW": ([(s, 0, (), 0, 0) for s in ("FOR BATTLE MODE", "FOR NORMAL GAME")], 10, 4, 8),
    "ERASE": ([(s, 0, (), 0, 0) for s in ("KEEP IT", "ERASE IT")], 10, 4, 12),
}
ROW_START = 2
NAME_Y = 20
LAYOUT_Y = 22
# (corner column and line of the miniatures: middle, left, right)
MAT = (8 | 5 << 8, 0xF8 | 5 << 8, 24 | 5 << 8)


def data(base):
    """The menus' tables at `base` (one bank) -> (bytes, defines)."""
    out, defs, strings, lists = bytearray(), {}, {}, {}
    here = lambda: base + len(out)

    def string(s):
        if s not in strings:
            strings[s] = here() & 0xFFFF
            out.extend(text(s))
        return strings[s]

    def values(v):
        v = tuple(v)
        if v and v not in lists:
            at = [string(x) for x in v]
            lists[v] = here() & 0xFFFF
            out.extend(struct.pack(f"<{len(at)}H", *at))
        return lists.get(v, 0)

    screens = bytearray()
    for name in S:
        rows, line, step, col = ROWS[name]
        recs = b"".join(struct.pack("<HBBHBB", string(lb), c, len(v), values(v), low, sub) for lb, c, v, low, sub in rows)
        screens += struct.pack("<HBBBBBB", here() & 0xFFFF, len(rows), line, 0, step, col, 0)
        out.extend(recs)
    every = NAMES + tuple(f"MY STAGE {i + 1}" for i in range(12))
    names = [string(n) for n in every]
    lay = [string(str(k + 1)) for k in range(5)]
    string_at = {n: string(n) for n in ("FOR BATTLE MODE", "FOR NORMAL GAME", "EMPTY", *(f"LOCKED   {h}" for h in LOCKS))}
    defs["T_START"] = string("START") & 0xFFFF
    defs["T_START_OFF"] = string("     ") & 0xFFFF
    defs["T_OFF"] = string("OFF") & 0xFFFF

    def table(name, b):
        defs[name] = here()
        out.extend(b)
    table("T_SCREENS", screens)
    table("T_NAMES", b"".join(struct.pack("<HH", a, 64 * NAME_Y + 2 * (16 - len(n) // 2)) for a, n in zip(names, every)))
    kinds = ("FOR BATTLE MODE", "FOR NORMAL GAME", "EMPTY")
    table("T_KNAMES", b"".join(struct.pack("<HH", string_at[n], 64 * LAYOUT_Y + 2 * (16 - len(n) // 2)) for n in kinds))
    lock = [f"LOCKED   {h}" for h in LOCKS]
    table("T_LOCK", b"".join(struct.pack("<HH", string_at[n], 64 * LAYOUT_Y + 2 * (16 - len(n) // 2)) for n in lock))
    table("T_LAYOUTS", b"".join(struct.pack("<HH", lay[k], 64 * LAYOUT_Y + 2 * (9 + 3 * k)) for k in range(5)))
    table("T_DEFAULT", bytes(DEFAULT))
    table("T_ITEMS", bytes(i for _, i, _ in ITEMS))
    kind = bytearray(256)
    for n, k in ((arena.SOFT, 1), (arena.WALL, 2), (arena.WALL2, 3)):
        kind[n] = k
    for n, i in arena.gm.ID.items():
        kind[i] = 2 if arena.gm.PIECES[i - arena.gm.FIRST].col == arena.gm.WALLED else 0
    table("T_KIND", kind)
    table("T_MATTR", struct.pack("<3H", *(1 + KINDS * k | 4 + k << 10 for k in range(3))))
    table("T_MAT", struct.pack("<3H", *MAT))
    table("T_MINI", _minis(memo_key()))
    return bytes(out), defs


def memo_key():
    """What the miniatures are made from (memo.disk keys by arguments and sources)."""
    import hashlib
    h = hashlib.sha1()
    for n in range(1, 25):
        h.update(open(os.path.join(arena.ASSETS, f"theme_{n}.png"), "rb").read())
    return h.hexdigest()


# ---- ROM ------------------------------------------------------------------
ASM = os.path.join(ROOT, "asm", "battle_menu.asm")
BLINK = 90
SCENE = 0xC6785C                 # the score board's script once a match is won
OP = 0xEE


def test(v, body):
    """Script: body if the menus left with v ($1037)."""
    return bytes([0x5D, 0x37, 0x10, 0x86, v, 0x49, len(body)]) + body


def script(base, s_pick, others=b""):
    """Mode 4's task (in place of SB5's $C6:81A0), at `base`: relative jumps inside the bank."""
    op = lambda n: bytes([0xFF, 0x1A, OP, n])
    from . import creator
    jump = lambda a, b: b"\x44" + (b - a - 3 & 0xFFFF).to_bytes(2, "little")
    out = bytearray(others + bytes.fromhex("42 13 00"))
    bench = len(out) + 6 + 3                         # the creator's workbench, right after its test
    out += op(0x40) + bytes([0x49, 3]) + jump(len(out) + 6, bench + 3) + b""
    out += b"\x44\0\0"
    hole = len(out) - 3
    part = creator.script(lambda n: b"\x44\0\0")
    start = len(out)
    out += part
    setup = len(out)
    out[setup - 3:setup] = jump(setup - 3, setup)
    out[hole:hole + 3] = jump(hole, setup)
    out += op(0x10) + bytes.fromhex("FD 0E 0A 00 00 FD 07") + op(0x11)
    out += test(3, bytes.fromhex("42 24 00") + op(0x13) + bytes.fromhex("FD 08") + op(0x14) + bytes([0x0F, arena.MODE, 0x00]))
    out += bytes.fromhex("FD 08") + test(1, bytes.fromhex("0F 02 00")) + creator.plays()
    out += test(4, jump(len(out) + 7, start))
    # the character select: the Normal Game menus' set-up ($C7:0B24 registers, $C7:0B47 graphics), then features/picker.py's
    out += bytes.fromhex("FF 04 00 FD 0E 01 00 00 FF 21 01 00 00 00 00 FF 21 02 00 00 00 00 FF 21 03 00 00 00 00 0D 08 5B 00 60 3C 10"
                         "5B 03 5F 01 03 5B 17 5F 11 03 24 47 0B C7 2C 14 01")
    out += b"\x24" + s_pick.to_bytes(3, "little") + op(0x12)
    out += b"\x44" + (setup - len(out) - 3 & 0xFFFF).to_bytes(2, "little") + b"\x00"
    return bytes(out)


def _winner(rb, regs):
    """The score board's script (mode 5), when a match is won: the stage won is noted (asm/battle_menu.asm `won`), then its scene."""
    new = rb.alloc(regs(5), bytes([0xFF, 0x1A, OP, 0x15, 0x00]), "Battle menus: a match is won")
    rb.patch(0xC677FF, rb.le24(SCENE), rb.le24(new), "score board: the stage won is noted")


def apply(rb, ar, s_pick, others=b""):
    """`ar`: arena.apply's result, `s_pick`: the picker's script. Mode 4 = SB6's Battle menus."""
    tiles, pals, maps = backgrounds()
    ft = font()
    regs = lambda n: sorted((r for r in rb.regions if r.startswith(("pad_", "free_c", "free_e", "sb1_f4", "title_f", "stream_"))
                             and rb.regions[r].cursor >> 16 >= 0xC6 and rb.regions[r].free() >= n), key=lambda r: rb.regions[r].free())
    probe, _ = data(0xD00000)
    region = regs(len(probe))[0]
    base = rb.regions[region].cursor
    blob, tables = data(base)
    if rb.alloc(region, blob, "Battle menus: texts, screens, miniatures") != base:
        raise BuildError("battle menus: the tables moved")
    white = lambda c: [0, _c15(c), 0, _c15((24, 24, 32))]
    colors = [v for c in TEXT for v in white(c)] + [0] * 16
    for p in pals:
        colors += [0] + list(p) + [0] * (15 - len(p))
    order = [maps[2 * i + k] for i in OF_SCREEN for k in (0, 1)]
    col = rb.alloc(regs(128), struct.pack("<64H", *colors), "Battle menus: colors")
    gfx = unpack.store(rb, regs(1500)[::-1], tiles + ft, WORK, "Battle menus: BG2 tiles, letters")
    mp = unpack.store(rb, regs(1500)[::-1], b"".join(order), WORK, "Battle menus: BG2 maps")
    if WORK + max(len(tiles) + len(ft), len(b"".join(order))) > MINIBUF:
        raise BuildError("battle menus: $7F is full")
    defs = {k: f"${v:06X}" if v > 0xFFFF else f"${v:04X}" for k, v in tables.items()}
    defs.update(unpack.defs("GFX", gfx))
    defs.update(unpack.defs("MAP", mp))
    defs.update({f"C_{k}": str(v) for k, v in C.items()})
    defs.update({f"S_{k}": str(v) for k, v in S.items()})
    defs.update(DATA=f"${base:06X}", GFX_TILES=str(len(tiles)), GFX_FONT=str(len(ft)), T_COLORS=f"${col:06X}", MINIBUF=f"${MINIBUF:04X}",
                CFGN=str(CFGN), NITEM=str(len(ITEMS)), VALUE_X=str(VALUE_X), ARROW=f"${ARROW | A_SEL << 8:04X}", A_LABEL=f"${A_LABEL:02X}",
                A_VALUE=f"${A_VALUE:02X}", A_SEL=f"${A_SEL:02X}", ROW_START=str(ROW_START),
                START_Y=str(ROWS["SETTINGS"][1] + ROW_START * ROWS["SETTINGS"][2]), START_X=str(ROWS["SETTINGS"][3]), BLINK=str(BLINK),
                SCENE=f"${SCENE:06X}", AT_SRC=ar["src"], AT_BANK=ar["bank"], SFX_MOVE="1", SFX_BACK="3", SFX_OK="4")
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    code = bytearray(rb.d[off(BMENU):off(syms["end"])])
    for o, x in runs:
        if o < off(BMENU) or o + len(x) > off(syms["end"]):
            raise BuildError("battle_menu.asm wrote outside its section")
        code[o - off(BMENU):o - off(BMENU) + len(x)] = x
    if rb.alloc("bmenu", bytes(code), "the Battle menus (asm/battle_menu.asm)") != BMENU:
        raise BuildError("battle_menu.asm moved")
    s = script(0, s_pick, others)
    at = rb.alloc(regs(len(s)), s, "Battle menus: mode 4's task")
    _winner(rb, regs)
    rb.patch(TASK, bytes.fromhex("A0 81 C6"), rb.le24(at), "mode 4: SB6's Battle menus, not SB5's")
    return dict(code=len(code), tables=len(blob), tiles=len(tiles) // 32)
