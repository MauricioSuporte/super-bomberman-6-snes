"""Battle Mode's menus as SB6 Unity's (BattleModeMenu.cs), in place of SB5's: SINGLE OR TAG? -> PLAYER SELECT -> CHARACTER
SELECT (features/picker.py) -> TEAM MEMBERS (tag) -> RULE CONFIG -> STAGE SELECT (24 stages, then their 5 layouts) -> SPECIFIC
SETTINGS (handicap, items, Louies, music, START). B goes back one step everywhere.

BG2 = Unity's own 256 x 224 screens (assets/battle/menu/<screen>1.png / 2.png, swapped as Unity's): one set of tiles for every screen
(`backgrounds`), a map each, so that a change of screen is only a map. Texts: BG3 (`font`)."""
import os
import struct

import numpy as np
from PIL import Image

from .. import asar, menubg, texts
from ..mdtable import BMENU
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import arena, battle_minis, unpack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
# BG2: menubg.py's screens (Unity's generator): the grey ones and the stage creator's blue, each in the two pictures it swaps
LOOKS = (("BattleMode", False), ("BattleMode", True), ("StageCreator", False), ("StageCreator", True))
BASES = ("top", "window")       # the screens without a title; then a title's rows over them
BG_PALS = (1, 2, 3)
TITLE_TILES = 96                # two places of so many tiles after the screens' (a title is sent to the one not shown)
# $7F while the menus are up. $1000: a stage's pictures, $3000 the variants' maps (a stage of the creator: its cells)
MAPS, BASE, BGMAP, WORK, LANG_AT, STATE, WORK_END = 0x3000, 0x3400, 0x4380, 0x4A80, 0xB800, 0xCF00, 0xB800
TASK = 0xC68180                 # mode 4's script table: its task 8


# ---- texts, miniatures ----------------------------------------------------
CHECK = "\u2713"               # (a stage won)
GLYPHS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:?!.-+/'>" + texts.ACCENTS + CHECK
ARROW = GLYPHS.index(">")
# BG3 colors (Unity's ruleGreenHex, ruleBlueHex; the chosen row yellow): [clear, letter, -, shadow]
TEXT = ((255, 255, 255), (0, 255, 60), (90, 170, 255), (255, 232, 72))
A_LABEL, A_VALUE, A_SEL = (0x20 | p << 2 for p in (1, 2, 3))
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
        if ch == CHECK:
            m = np.array([[c == "#" for c in r] for r in (".........", ".......#.", "......##.", "#....##..", "##..##...", ".####....", "..##.....", ".........", ".........")])
        m[8], m[:, 8] = False, False
        shadow = np.zeros((9, 9), bool)
        shadow[1:, 1:] = m[:-1, :-1]
        idx = np.where(m, 1, np.where(shadow, 3, 0))[:8, :8]
        for r in idx:
            out += bytes(sum(int(v >> b & 1) << 7 - i for i, v in enumerate(r)) for b in (0, 1))
    return bytes(out)


# ---- choices (!CFG) and screens -------------------------------------------
C = dict(zip("MATCH SEAT TEAM COM WINS TIME SUDDEN REVENGE SHUFFLE STAGE LAYOUT HANDICAP ITEM".split(),
             (1, 2, 7, 12, 13, 14, 15, 16, 17, 18, 19, 20, 25)))
# item, SB5's id, how many Unity hides (GameManager.GetDefaultBattleModeHiddenItemAmount; eggs: its 4 to 8)
ITEMS = (("BOMB", 0x02, 12), ("FIRE", 0x01, 10), ("SKATE", 0x03, 8), ("KICK", 0x0B, 4), ("RED GLOVE", 0x11, 3),
         ("BLUE GLOVE", 0x0C, 3), ("PIERCE BOMB", 0x0D, 1), ("CONTROL", 0x04, 0), ("MAGNET BOMB", 0x0F, 1),
         ("SEARCH BOMB", 0x10, 0), ("BOMB PASS", 0x05, 1), ("VEST", 0x07, 0), ("HEART", 0x14, 0), ("EGG", 0x15, 5),
         ("SKULL", 0x12, 2))
C["MUSIC"] = C["ITEM"] + len(ITEMS)
C["DOMINO"] = C["MUSIC"] + 1    # a kicked bomb that hits another one stops and sends it on (asm/arena.asm)
CFGN = C["DOMINO"] + 1
DEFAULT_AT = [0]        # where the build put them (features/demo.py)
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
# stages 11-24: what opens them (Unity's BattleStageUnlocks; asm/battle_menu.asm is_open): its hint in the texts
LOCKS = (("WinBattleStage10",), ("WinBattleStages7And9",), ("WinAnyBattleStage",), ("ClearCampaignStage", "2-1"), ("ClearCampaignStage", "2-5"),
         ("WinBattleStages", 2), ("WinBattleStages", 3), ("ClearCampaignStage", "2-2"), ("ClearCampaignStage", "3-2"),
         ("ClearCampaignStage", "3-3"), ("ClearCampaignStage", "3-4"), ("ClearCampaignStage", "3-5"), ("ClearCampaignStage", "3-6"),
         ("WinBattleStages", 5))
S = dict(MATCH=0, PLAYERS=1, TEAM=2, RULES=3, STAGE=4, SETTINGS=5, HANDICAP=6, ITEMS=7, SLOT=8, NEW=9, ERASE=10)
ROW_START = 2
CARTITLE_Y, NAME_Y, HINT_Y = 5, 21, 23          # the carousel's lines
MID_AT, SIDE_AT, MAP_AT, CMAP_AT = (9, 6), ((3, 10), (24, 10)), (2, 10), (8, 6)      # BG1 cells: pictures, a variant's map, a creator stage's
VARIANTS = ["Arena", "BombZone", "PowderZone", "SpringZone", "ConveyorZone", "ArrowZone", "PortalZone", "Wetlands", "Minecart", "PowerZone", "PowerZone",
            "PortalRail", "Blackout", "Magnet", "Grate", "Maze", "Tractor", "Boiler", "Volcano", "Reef", "Pyramid", "Ice", "Electric", "Castle"]
TITLES = ("SingleOrTag", "PlayerSelect", "TeamMembers", "RuleConfig", "StageSelect", "SpecificSettings", "SelectHandicap", "SelectItems", "VariantSelect",
          "StageCreator")
OF_SCREEN = (0, 1, 2, 3, 4, 5, 6, 7, 9, 9, 9)            # a screen's title


# (Unity's letters are smaller: variants' names over 13 of them)
SHORT = {"PATRULHA PINGUIM": "PINGUINS", "PATRULLA PINGÜINO": "PINGÜINOS", "PENGUIN PATROL": "PENGUINS", "REAÇÃO EM CADEIA": "EM CADEIA",
         "CHAIN REACTION": "CHAIN", "SALÃO ASSOMBRADO": "ASSOMBRADO", "SALÓN EMBRUJADO": "EMBRUJADO", "BALÕES GIGANTES": "BALÕES",
         "GLOBOS GIGANTES": "GLOBOS", "RECIFE DE CORAL": "RECIFE", "ANILLO DE FUEGO": "ANILLO", "RELOJ DE ARENA": "RELOJ",
         "LAGO CONGELADO": "LAGO", "ALDEA DE IGLÚS": "IGLÚS", "TUMBAS GEMELAS": "TUMBAS"}


def title(name, lang):
    return texts.m("STAGECREATOR", lang) if name == "StageCreator" else texts.t("BattleModeMenu", name, lang)


def rows(lang):
    """{screen: ([(label, choice, its values, the first one's number, the screen it opens)], first line, lines a row, column, the values' column)}."""
    u = lambda n: texts.t("BattleModeMenu", n, lang)
    c = lambda n: texts.t("Common", n, lang)
    o = lambda n, *a: texts.m(n, lang, *a)
    digits = lambda a, b: [str(i) for i in range(a, b + 1)]
    seats = lambda values, key: [(f"{i + 1}P", C[key] + i, values, 0, 0) for i in range(5)]
    plain = lambda *names: [(o(n), 0, (), 0, 0) for n in names]
    return {
        "MATCH": ([(u("SingleMatch"), 0, (), 0, 0), (u("TagMatch"), 0, (), 0, 0)], 11, 3, 7, 0),
        "PLAYERS": (seats((u("Man"), u("Com"), c("Off")), "SEAT"), 7, 3, 9, 6),
        "TEAM": (seats((o("TEAMRED"), o("TEAMBLUE")), "TEAM"), 7, 3, 8, 6),
        "RULES": ([(o("COMLEVEL"), C["COM"], (c("Easy"), c("Normal"), c("Hard")), 0, 0), (o("WINS"), C["WINS"], digits(1, 5), 1, 0),
                   (o("TIME"), C["TIME"], ("1:00", "2:00", "3:00", "4:00", "5:00", o("NOLIMIT")), 0, 0),
                   (u("SuddenDeath"), C["SUDDEN"], (c("Off"), c("On"), c("Random")), 0, 0),
                   (o("REVENGE"), C["REVENGE"], (c("Off"), c("On"), o("SUPER")), 0, 0),
                   (u("ShufflePlayers"), C["SHUFFLE"], (c("No"), c("Yes")), 0, 0), (u("Domino"), C["DOMINO"], (c("No"), c("Yes")), 0, 0),
                   (u("Music"), C["MUSIC"], (c("Random"), "SB2 A", "SB2 B", "SB2 C", "SB3", "SB5 A", "SB5 B"), 0, 0)], 6, 2, 4, 16),
        "STAGE": ([], 0, 0, 0, 0),
        "SETTINGS": ([(u("Handicap"), 0, (), 0, S["HANDICAP"]), (u("Items"), 0, (), 0, S["ITEMS"]), (u("Start"), 0, (), 0, 0)], 8, 3, 12, 0),
        "HANDICAP": (seats((o("NONE"), o("HEART"), *(o("HEARTS", i) for i in (2, 3, 4))), "HANDICAP"), 7, 3, 7, 6),
        "ITEMS": ([(o("HEARTITEM" if n == "HEART" else n), C["ITEM"] + i, digits(0, 15), 0, 0) for i, (n, *_) in enumerate(ITEMS)], 6, 1, 7, 15),
        # the stage creator's (asm/creator.asm cr_accept)
        "SLOT": (plain("EDIT", "PLAY", "COPY", "ERASE"), 8, 3, 13, 0),
        "NEW": (plain("FORBATTLE", "FORNORMAL"), 10, 4, 7, 0),
        "ERASE": (plain("KEEPIT", "ERASEIT"), 10, 4, 12, 0),
    }


def words(lang, base):
    """The texts of a language at `base` ($7F while the menus are up): tables of the same size in every one, then the strings."""
    tables, strings, blob = [], {}, bytearray()
    mid = lambda s, line: 64 * line + 2 * (16 - len(s) // 2)
    sizes = dict(T_SCREENS=8 * len(S), T_ROWS=8 * sum(len(r[0]) for r in rows(lang).values()), T_VALUES=2 * 64, T_STRS=2 * 3, T_TITLES=4 * 24, T_NAMES=4 * 36,
                 T_KNAMES=4 * 3, T_LOCK=8 * 14, T_VNAMES=4 * 120)
    defs, at = {}, base
    for k, n in sizes.items():
        defs[k], at = at, at + n
    text_base = at

    def string(s):
        if s not in strings:
            strings[s] = text_base + len(blob)
            blob.extend(text(s))
        return strings[s]
    line = lambda s, y: struct.pack("<HH", string(s), mid(s, y))
    recs, values, lists, screens = bytearray(), [], {}, bytearray()
    for name in S:
        items, first, step, col, at_x = rows(lang)[name]
        screens += struct.pack("<HBBBBBB", defs["T_ROWS"] + len(recs), len(items), first, 0, step, col, at_x)
        for lb, ch, vals, low, sub in items:
            vals = tuple(vals)
            if vals and vals not in lists:
                lists[vals] = defs["T_VALUES"] + 2 * len(values)
                values += [string(v) for v in vals]
            widest = col + at_x + max(map(len, vals)) if vals else col + len(lb)
            if widest > 30 or (vals and len(lb) >= at_x):
                raise BuildError(f"battle menus ({lang}): {lb!r} does not fit")
            recs += struct.pack("<HBBHBB", string(lb), ch, len(vals), lists.get(vals, 0), low, sub)
    tables = dict(T_SCREENS=bytes(screens), T_ROWS=bytes(recs), T_VALUES=struct.pack(f"<{len(values)}H", *values).ljust(sizes["T_VALUES"], b"\0"))
    start = texts.t("BattleModeMenu", "Start", lang)
    tables["T_STRS"] = struct.pack("<3H", string(start), string(" " * len(start)), string(texts.t("Common", "Off", lang)))
    tables["T_TITLES"] = b"".join(line(texts.t("Common", "BattleStage", lang, n), CARTITLE_Y) for n in range(1, 25))
    tables["T_NAMES"] = b"".join(line(n, NAME_Y) for n in [*NAMES, *(texts.m("MYSTAGE", lang, i + 1) for i in range(12))])
    tables["T_KNAMES"] = b"".join(line(texts.m(n, lang), HINT_Y) for n in ("FORBATTLE", "FORNORMAL", "EMPTY"))
    lock = b""
    for n, *args in LOCKS:
        for i, s in enumerate(texts.wrap(texts.t("Unlocks", "Hint" + n, lang, *args), 27, 2)):
            lock += line(s, HINT_Y + i)
    tables["T_LOCK"] = lock
    v = b""
    for n in VARIANTS:
        for i, s in enumerate(texts.t("BattleModeMenu", n + "Variants", lang)):
            s = SHORT.get(s, s)
            if len(s) > 13:
                raise BuildError(f"battle menus ({lang}): {s!r} is over 13 letters")
            v += struct.pack("<HH", string(s), 64 * (MAP_AT[1] + 3 * i) + 2 * (18 if len(s) < 13 else 17))
    tables["T_VNAMES"] = v
    out = bytearray()
    for k, n in sizes.items():
        if len(tables[k]) != n:
            raise BuildError(f"battle menus: {k} is {len(tables[k])} bytes, not {n}")
        out += tables[k]
    return bytes(out + blob), {k: a for k, a in defs.items()}


def data(base):
    """The menus' own tables at `base` (one bank), no texts -> (bytes, defines)."""
    out, defs = bytearray(), {}
    _, icon, _ = battle_minis.icons()

    def table(name, b):
        defs[name] = base + len(out)
        out.extend(b)
    table("T_DEFAULT", bytes(DEFAULT))
    table("T_ITEMS", bytes(i for _, i, _ in ITEMS))
    table("T_ICON", icon)
    table("T_TITLE", bytes(v for i, n in enumerate(OF_SCREEN) for v in (n, 1 if n == 0 else 0)))
    return bytes(out), defs


def titles(res):
    """A language's titles: [offset of the map rows, of the tiles, bytes of tiles, first map cell (words)] each, rows, tiles."""
    head, body = bytearray(), bytearray()
    for r0, n, strip, own in res["titles"]:
        if n != 4 or len(own) > 32 * TITLE_TILES:
            raise BuildError(f"battle menus: a title of {n} rows, {len(own) // 32} tiles")
        a = 8 * len(res["titles"]) + len(body)
        body += struct.pack("<128H", *strip)
        head += struct.pack("<4H", a, a + 256, len(own), 32 * r0)
        body += own
    return bytes(head + body)


# ---- ROM ------------------------------------------------------------------
ASM = os.path.join(ROOT, "asm", "battle_menu.asm")
BLINK = 90
SWAP = 120                      # backgroundSwapInterval: 2 s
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
    out += op(0x10) + bytes.fromhex("FD 0E 18 00 00 FD 07") + op(0x11)
    out += test(3, op(0x13) + bytes.fromhex("FD 08") + op(0x14) + bytes([0x0F, arena.MODE, 0x00]))
    out += bytes.fromhex("FD 08") + test(1, bytes.fromhex("0F 02 00")) + creator.plays()
    out += test(4, jump(len(out) + 7, start))
    # the character select: the Normal Game menus' set-up ($C7:0B24 registers, $C7:0B47 graphics), then features/picker.py's
    out += bytes.fromhex("FF 04 00 FD 0E 01 00 00 FF 21 01 00 00 00 00 FF 21 02 00 00 00 00 FF 21 03 00 00 00 00 0D 08 5B 00 60 3C 10"
                         "5B 03 5F 01 03 5B 17 5F 11 03 24 47 0B C7 2C 14 01")
    out += b"\x24" + s_pick.to_bytes(3, "little") + op(0x12)
    out += b"\x44" + (setup - len(out) - 3 & 0xFFFF).to_bytes(2, "little") + b"\x00"
    return bytes(out)


LATE, TABLE = [], [0]


PIECE = 0x2000          # what is longer is packed in pieces (asm/battle_menu.asm `opened`): the ROM's last free places are small


def late(rb):
    """The packed data, in what every other feature leaves (after unpack.finish)."""
    at = off(TABLE[0])
    todo, n = [], len(LATE)                 # (entry, bytes, address, label, the entry its next piece has)
    for i, (b, to, label) in enumerate(LATE):
        parts = [b[k:k + PIECE] for k in range(0, len(b), PIECE)]
        where = [i] + list(range(n, n + len(parts) - 1))
        n += len(parts) - 1
        todo += [(w, p, to + PIECE * k, label if len(parts) == 1 else f"{label} {k + 1}/{len(parts)}", (where + [0])[k + 1])
                 for k, (w, p) in enumerate(zip(where, parts))]
    if n > 256:
        raise BuildError("battle menus: over 256 packed pieces")
    for i, b, to, label, nxt in sorted(todo, key=lambda t: -len(t[1])):
        names = sorted((r for r in rb.regions if r.startswith(("pad_", "free_", "sb1_f", "title_f", "stream_", "music_", "obj_f"))
                        and rb.regions[r].cursor >> 16 >= 0xC6), key=lambda r: rb.regions[r].free())
        bank, src, _ = unpack.store(rb, names, b, to, label)
        rb.d[at + 4 * i:at + 4 * i + 4] = struct.pack("<HBB", int(src[1:], 16), int(bank[1:], 16), nxt)
    return sum(len(b) for b, *_ in LATE)


def apply(rb, ar, s_pick, others=b""):
    """`ar`: arena.apply's result, `s_pick`: the picker's script. Mode 4 = SB6's Battle menus."""
    M = battle_minis
    ft = font()
    regs = lambda n: sorted((r for r in rb.regions if r.startswith(("pad_", "free_", "sb1_f4", "title_f", "stream_", "music_"))
                             and rb.regions[r].cursor >> 16 >= 0xC6 and rb.regions[r].free() >= n), key=lambda r: rb.regions[r].free())
    probe, _ = data(0xD00000)
    region = regs(len(probe))[0]
    base = rb.regions[region].cursor
    blob, tables = data(base)
    if rb.alloc(region, blob, "Battle menus: tables") != base:
        raise BuildError("battle menus: the tables moved")
    # the screens: one set of tiles for every language, a title's own ones apart
    every = [(BASES[n == 0], title(t, lang)) for lang in texts.LANGS for n, t in enumerate(TITLES)]
    res = menubg.build(LOOKS, BASES, tuple(every), BG_PALS)
    tiles = res["tiles"]
    first = len(tiles) // 32
    if first + 2 * TITLE_TILES > 512:
        raise BuildError(f"battle menus: {first} background tiles")
    screens = b"".join(struct.pack("<896H", *m) for m in res["maps"]) + b"".join(
        struct.pack("<16H", *look[p]) for look in res["colors"] for p in BG_PALS)
    LATE.clear()                            # [(bytes, address in $7F, label)]: what the table T_LANG points to (`late`)
    put = lambda b, at, label: LATE.append((b, at, "Battle menus: " + label)) or 4 * len(LATE) - 4
    put(tiles + ft, WORK, "BG2 tiles, letters")
    put(screens, BASE, "BG2 screens, colors")
    defs = {}
    langs, sizes, wdefs = [], [], None
    for i, lang in enumerate(texts.LANGS):
        n = len(TITLES)
        t = titles(dict(titles=res["titles"][n * i:n * i + n]))
        w, d = words(lang, LANG_AT)
        if wdefs not in (None, d):
            raise BuildError("battle menus: the languages' tables differ")
        wdefs = d
        if WORK + len(t) > WORK_END or LANG_AT + len(w) > STATE:
            raise BuildError(f"battle menus ({lang}): $7F is full ({len(t)}, {len(w)})")
        langs.append(put(t, WORK, f"titles ({lang})"))
        put(w, LANG_AT, f"texts ({lang})")
        sizes.append(len(t))
    icon, _, ipals = M.icons()
    pics = [put(M.big(n) if n else b"".join(struct.pack("<16H", *p) for p in ipals) + icon, 0x1000, f"stage {n}'s picture" if n else "the variants' icons")
            for n in range(25)]
    small = [put(M.small(n), 0x1000, f"stage {n}'s small picture") for n in range(25)]
    vmap = [put(M.maps(n), MAPS, f"stage {n}'s variants") for n in range(1, 25)]
    slots = sum(-(-len(b) // PIECE) for b, *_ in LATE)
    TABLE[0] = ptr = rb.alloc(regs(4 * slots), bytes(4 * slots), "Battle menus: where the packed data is")
    defs.update({k: f"${ptr + n:06X}" for k, n in (("T_GFX", 0), ("T_BAS", 4), ("T_LANG", langs[0]), ("T_PICS", pics[0]), ("T_SMALL", small[0]),
                                                   ("T_VMAP", vmap[0]))})
    white = lambda c: [0, _c15(c), 0, _c15((24, 24, 32))]
    col = rb.alloc(regs(32), struct.pack("<16H", *(v for c in TEXT for v in white(c))), "Battle menus: the letters' colors")
    defs.update({k: f"${v:06X}" for k, v in tables.items()})
    DEFAULT_AT[0] = tables["T_DEFAULT"]
    defs.update({k: f"$7F{v:04X}" for k, v in wdefs.items()})
    defs.update({f"C_{k}": str(v) for k, v in C.items()})
    defs.update({f"S_{k}": str(v) for k, v in S.items()})
    at = lambda c: str(64 * c[1] + 2 * c[0])
    start = rows("en")["SETTINGS"]
    defs.update(GFX_TILES=str(len(tiles)), GFX_FONT=str(len(ft)), T_COLORS=f"${col:06X}",
                CFGN=str(CFGN), NITEM=str(len(ITEMS)), ARROW=f"${ARROW | A_SEL << 8:04X}", A_LABEL=f"${A_LABEL:02X}",
                A_VALUE=f"${A_VALUE:02X}", A_SEL=f"${A_SEL:02X}", ROW_START=str(ROW_START), CHECK=f"${GLYPHS.index(CHECK) | A_LABEL << 8:04X}",
                START_Y=str(start[1] + ROW_START * start[2]), START_X=str(start[3]), BLINK=str(BLINK), SWAP=str(SWAP),
                SFX_MOVE="1", SFX_BACK="3", SFX_OK="4",
                BASE=f"${BASE:04X}", BGMAP=f"${BGMAP:04X}", TTL=f"${WORK:04X}", MAPS=f"${MAPS:04X}", STATE=f"$7F{STATE:04X}", TFIRST=str(first), TTILES=str(TITLE_TILES),
                MID=str(M.MID), SIDE=str(M.SIDE), MID_AT=at(MID_AT), SIDE0_AT=at(SIDE_AT[0]), SIDE1_AT=at(SIDE_AT[1]), MAP_AT=at(MAP_AT), CMAP_AT=at(CMAP_AT),
                THUMB_AT=at((2, 4)), ICONS_LEN=str(len(icon)), T_CREATOR=str(len(TITLES) - 1), T_VARIANT=str(len(TITLES) - 2), ID_RIM=f"${M.RIM:02X}",
                ID_START=f"${M.START:02X}")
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
    rb.patch(TASK, bytes.fromhex("A0 81 C6"), rb.le24(at), "mode 4: SB6's Battle menus, not SB5's")
    return dict(code=len(code), tables=len(blob), tiles=first, syms=syms)
