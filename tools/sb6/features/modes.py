"""Difficulties of the Normal Game, the Boss Rush and the Endless mode, as SB6 Unity's (SaveFileMenu, GameManager,
BossRushSession, EndlessRun).

* New Game: after the file, a DIFFICULTY window (EASY, NORMAL, HARD, HARDCORE; NORMAL first) in SB5's own window; the
  file keeps it (battery RAM `$30:7F10`, apart from SB5's files: an old save is NORMAL). HARDCORE is locked until the
  campaign is cleared on HARD.
* ENDLESS (GAME MODES' third item): the character selection, then its window: CONTINUE (the kept run), NORMAL, EASY, the
  records alone and with friends; a run's result is shown there. Rules: the second half of asm/modes.asm (region `endless`).
* BOSS RUSH (GAME MODES' fourth item, once the campaign is cleared): the character selection, then its window: EASY,
  NORMAL, HARD, NIGHTMARE (locked until HARD is cleared), the three best times of each, hard bosses on / off
  (left / right, once the campaign is cleared on HARD).
* The rules (lives, dead seats, enemies, bosses, the run's stages / loadout / time, unlocks): asm/modes.asm.

The code sits at a fixed address (the region `modes`): ENTRY gives the other features its routines whatever the build
order; apply() runs once the achievements' unlock routine is known.
"""
import os
import struct

import numpy as np
from PIL import Image

from . import rooms, unpack
from .. import asar, menufont
from ..mdtable import CODE, CODE2, CODE2_END, CODE_END, ENTRY
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "modes.asm")
OP = 0xF3                                # FF 1A F3 n (asm/picker.asm pick_op)
WRAM = 0x7FFCA0
RUSH = (0x67, 0x68, 0x26, 0x6A, 0x31, 0x6C)     # 1-6, 1-7, 2-6, 2-7, 3-7, 3-8 (BossRushSession)
CLEAR16, STAGE38 = 0x6B, 0x6C
# Endless: the rounds' stages (the first 10 = Worlds 1 and 2: rounds 1-9), the bosses of rounds 10, 20...
CARDS = (0x0D, 0x11, 0x18, 0x10, 0x17, 0x1C, 0x23, 0x24, 0x27, 0x25, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30)

# VRAM (words): the Normal Game menu's screen leaves tiles $1F2-$2FF free (Battle's picker art, not loaded there);
# BG1 map $3000. Window: SB5's "SELECT A FILE" (arrangement set 6 $CA).
TILE0, TILE_END = 0x1F4, 0x300
MAP, ROW0, ROWS = 0x3000, 4, 19
BLANK = 0x210C
TEXT_ATTR, TITLE_ATTR = 0x3000, 0x2800   # palettes 4 (green text) and 2 (the title), priority
FRAME = {
    4: "210c 210c 210c 210c 210c 290d" + " 290e" * 20 + " 690d 210c 210c 210c 210c 210c",
    5: "210c 210c 210c 210c 210c 290f" + " 210c" * 20 + " 2920 210c 210c 210c 210c 210c",
    6: "2921 2922 2923 2924 2923 2925" + " 210c" * 20 + " 2936 2923 2924 2923 6922 6921",
    7: "2937 2938 210c 210c 210c 2939" + " a90e" * 20 + " 6939 210c 210c 210c 6938 2937",
    21: "2966 2967 2923 2924 2923 2924 2923 2924 2923 2968" + " 2969" * 12
        + " 6968 2923 2924 2923 2924 2923 2924 2923 6967 6966",
    22: "210c " * 9 + "296a" + " 2969" * 12 + " 696a" + " 210c" * 9,
}
SIDE = "2937 2938" + " 210c" * 28 + " 6938 2937"
ITEM_X, ITEM_Y, ITEM_DY = (96, 40, 40), 64, 18       # item text: x per page, first y, pixels from one to the next
HINT_ROW, HINT_ROWS = 17, 4
ITEMS = (("Easy", "Normal", "Hard", "Hardcore"), ("Easy", "Normal", "Hard", "Nightmare"), ("Continue", "Normal", "Easy"))
TITLES = ("DIFFICULTY", "BOSS RUSH", "ENDLESS")
HINTS = (
    ("Infinite lives", "Instant respawn"), ("Infinite lives", ""),
    ("Stronger enemies", "Limited lives and continues"), ("Stronger enemies", "Only 1 life"),
    ("Locked", "Clear the game on Hard"),
    "5443", "4332", "1221", "1110",      # Life, Bombs, Fire, Speed of the Boss Rush's loadouts
    ("Locked  Clear Boss Rush on Hard", ""),
)
LOADOUT = ((24, "Life"), (72, "Bombs"), (136, "Fire"), (184, "Speed"))
HB_ROW = 19                              # the Boss Rush's "Hard bosses" line: rows 19-20
TIMES_ROW, TIMES_COL = 10, 19            # its times: 8 characters, 3 lines of two rows
FONT = "0123456789:.- "
# Endless: its two hint lines have tiles of their own, sent with them (asm/modes.asm `line`). Numbers: 8 characters from
# column NUMCOL on (a round's 3 digits at their right)
SLOT_TILES = 54                          # a line's tiles
SLOT1 = TILE_END - 2 * SLOT_TILES
NUMCOL = 19
LINES = ("Back to the saved run", "Who falls is back after a boss", "Who falls is back next round", "No saved run",
         "Easy is for 2 to 4 players", "How far can you get", "Rounds cleared", "The saved run will be lost", "Round", "Time",
         "New record")
LEFT = {"Rounds cleared": 8 * NUMCOL - 8, "Round": 8 * NUMCOL - 8, "Time": 8 * NUMCOL - 8, "New record": 8 * NUMCOL - 8}   # right ends
EHINTS = ((0, 8), (1,), (2,), (3,), (4,), (1, 7), (2, 7), (5,), (5, 7), (6, 9), (6, 10))    # asm/modes.asm ehint's numbers
RECORDS = ((0, "Solo"), (1, "Time"), (2, "Team"), (3, "Time"))


class Page:
    """Color-index pictures cut into 4bpp tiles, equal ones once."""

    def __init__(self, tile0):
        self.t0, self.tiles, self.index = tile0, [], {}

    def cell(self, block, attr):
        if not block.any():
            return BLANK
        data = encode_4bpp(block)
        if data not in self.index:
            self.index[data] = self.t0 + len(self.tiles)
            self.tiles.append(data)
        return attr | self.index[data]

    def rows(self, canvas, attr):
        h, w = canvas.shape
        return [[self.cell(canvas[y:y + 8, x:x + 8], attr) for x in range(0, w, 8)] for y in range(0, h, 8)]


def _words(s):
    return [int(w, 16) for w in s.split()]


def _canvas(rows):
    return np.zeros((8 * rows, 256), np.uint8)


def _centered(c, y, s):
    w = menufont.text_width(s)
    if w > 224:
        raise BuildError(f"modes: {s!r} is {w} pixels wide")
    menufont.text(c, (256 - w) // 2, y, s)


def _inner(rows):
    """Keeps the window's sides in rows of map words."""
    side = _words(SIDE)
    return [[side[c] if c in (0, 1, 30, 31) else r[c] for c in range(32)] for r in rows]


def build_page(k):
    pg = Page(TILE0)
    ttl = pg.rows(menufont.title(TITLES[k], 160), TITLE_ATTR)
    maps = []
    for locked in (0, 1):
        body = _canvas(9)                                # rows 8-16
        for i, name in enumerate(ITEMS[k]):
            menufont.text(body, ITEM_X[k], ITEM_Y + ITEM_DY * i - 64, name, fill=2 if locked and i == 3 else 4)
        if k == 1:
            menufont.text(body, 8 * TIMES_COL - 4, 1, "Best times")
        rows = {r: _words(FRAME[r]) for r in FRAME}
        for j in (0, 1):
            rows[5 + j][6:26] = ttl[j]
        for j, r in enumerate(_inner(pg.rows(body, TEXT_ATTR))):
            rows[8 + j] = r
        for r in range(17, 21):
            rows[r] = _words(SIDE)
        maps.append(b"".join(struct.pack("<32H", *rows[r]) for r in range(ROW0, ROW0 + ROWS)))
    hints = []
    for h in HINTS[5 * k:5 * k + 5]:
        c = _canvas(HINT_ROWS if k == 0 else 2)
        if isinstance(h, str):
            for (x, name), n in zip(LOADOUT, h):         # (whole tiles: the four hints share them)
                menufont.text(c, x, 0, name)
                menufont.text(c, (x + menufont.text_width(name) + 9) // 8 * 8, 0, n)
        a, b = ("", "") if isinstance(h, str) else h
        if a:
            _centered(c, 0, a)
        if b:
            _centered(c, 16, b)
        rows = _inner(pg.rows(c, TEXT_ATTR))
        hints.append(b"".join(struct.pack("<32H", *r) for r in rows).ljust(64 * HINT_ROWS, b"\0")[:64 * (HINT_ROWS if k == 0 else 2)])
    font, hb = [], []
    if k == 1:
        for ch in FONT[:-1]:
            c = np.zeros((16, 8), np.uint8)
            w = menufont.glyph(ch).shape[1] + 2
            menufont.text(c, (8 - w + 1) // 2, 0, ch)
            font += [r[0] for r in pg.rows(c, TEXT_ATTR)]
        for v in ("Off", "On"):
            c = _canvas(2)
            _centered(c, 0, f"L R  Hard bosses  {v}")
            hb.append(b"".join(struct.pack("<32H", *r) for r in _inner(pg.rows(c, TEXT_ATTR))))
    if TILE0 + len(pg.tiles) > TILE_END:
        raise BuildError(f"modes: page {k} needs {len(pg.tiles)} tiles, {TILE_END - TILE0} free")
    return pg, maps, hints, struct.pack(f"<{len(font)}H", *font), hb


def build_endless():
    """-> (static tiles, 4 maps [run kept / not, alone], number font, [(tiles, map) a line])."""
    pg = Page(TILE0)
    ttl = pg.rows(menufont.title(TITLES[2], 160), TITLE_ATTR)
    maps = []
    for var in range(4):
        body = _canvas(9)
        for i, name in enumerate(ITEMS[2]):
            off_ = i == 0 and var & 1 or i == 2 and var & 2
            menufont.text(body, ITEM_X[2], ITEM_Y + ITEM_DY * i - 64, name, fill=2 if off_ else 4)
        for k, name in RECORDS:
            menufont.text(body, 8 * NUMCOL - 8 - menufont.text_width(name), 16 * k, name)
        rows = {r: _words(FRAME[r]) for r in FRAME}
        for j in (0, 1):
            rows[5 + j][6:26] = ttl[j]
        for j, r in enumerate(_inner(pg.rows(body, TEXT_ATTR))):
            rows[8 + j] = r
        for r in range(17, 21):
            rows[r] = _words(SIDE)
        maps.append(b"".join(struct.pack("<32H", *rows[r]) for r in range(ROW0, ROW0 + ROWS)))
    font = []
    for ch in FONT:
        c = np.zeros((16, 8), np.uint8)
        if ch != " ":
            menufont.text(c, (8 - menufont.glyph(ch).shape[1] - 2 + 1) // 2, 0, ch)
        font += [r[0] for r in pg.rows(c, TEXT_ATTR)]
    if TILE0 + len(pg.tiles) > SLOT1:
        raise BuildError(f"modes: Endless' page needs {len(pg.tiles)} tiles, {SLOT1 - TILE0} free")
    lines = []
    for i, s in enumerate(LINES):
        lower = any(len(h) == 2 and h[1] == i for h in EHINTS)
        lp = Page(SLOT1 + SLOT_TILES * lower)
        c = _canvas(2)
        if s in LEFT:
            menufont.text(c, LEFT[s] - menufont.text_width(s), 0, s)
        else:
            _centered(c, 0, s)
        m = b"".join(struct.pack("<32H", *r) for r in _inner(lp.rows(c, TEXT_ATTR)))
        if len(lp.tiles) > SLOT_TILES:
            raise BuildError(f"modes: {s!r} needs {len(lp.tiles)} tiles, {SLOT_TILES} free")
        lines.append((b"".join(lp.tiles), m))
    return pg, maps, struct.pack(f"<{len(font)}H", *font), lines


def preview(path, pages, cgram=None):
    pals = {4: [(0, 24, 40), (0, 48, 0), (144, 144, 144), (0, 176, 32), (16, 248, 64)],
            2: [(0, 24, 40), (0, 8, 56), (144, 144, 144), (32, 128, 208), (104, 208, 248), (32, 16, 48), (0, 48, 104),
                (48, 152, 248), (64, 64, 64), (104, 104, 104), (152, 168, 176), (216, 232, 240)]}
    im = Image.new("RGB", (512, 8 * ROWS * 2), (0, 24, 40))
    for k, (pg, maps, hints, font, hb) in enumerate(pages):
        for v in (0, 1):
            m = list(struct.unpack(f"<{32 * ROWS}H", maps[v]))
            h = hints[4 if v else k]
            m[32 * (HINT_ROW - ROW0):32 * (HINT_ROW - ROW0) + len(h) // 2] = struct.unpack(f"<{len(h) // 2}H", h)
            if hb:
                x = struct.unpack("<64H", hb[v])
                m[32 * (HB_ROW - ROW0):32 * (HB_ROW - ROW0) + 64] = x
                f = struct.unpack(f"<{len(font) // 2}H", font)
                for line in range(3):
                    for i, ch in enumerate((0, 4, 10, 3, 2, 11, 9, 7)):
                        for j in (0, 1):
                            m[32 * (TIMES_ROW + 2 * line + j - ROW0) + TIMES_COL + i] = f[2 * ch + j]
            for i, w in enumerate(m):
                t = (w & 0x3FF) - TILE0
                if not 0 <= t < len(pg.tiles):
                    continue
                b, pal = pg.tiles[t], pals[w >> 10 & 7]
                for y in range(8):
                    for x in range(8):
                        c = sum((b[o] >> (7 - x) & 1) << p for p, o in enumerate((2 * y, 2 * y + 1, 16 + 2 * y, 17 + 2 * y)))
                        im.putpixel((256 * k + i % 32 * 8 + x, 8 * ROWS * v + i // 32 * 8 + y), pal[c])
    im.save(path)


# ---- scripts ----------------------------------------------------------------------------
def _op(n):
    return bytes([0xFF, 0x1A, OP, n])


def _set8(a, v):
    return bytes([0x5B, v, 0x5F, a & 0xFF, a >> 8])


def _set16(a, v):
    return bytes([0x5B, v, 0x60, a & 0xFF, a >> 8])


HOLE = bytes.fromhex("44 AA 55")
IS_RUSH = _op(0x30)                              # script flag = a Boss Rush
CLOSE_WINDOW = bytes.fromhex("24 AC 11 C7")      # erases the window and its hand
CLEAR_WINDOW = bytes.fromhex("24 8B 11 C7")
CURSOR_Y = bytes.fromhex("24 20 12 C7")
SFX_ACCEPT = bytes.fromhex("42 04 02")


def menu_script(page, accept, back):
    """The window of a page, its input loop; then `accept` or `back` (scripts)."""
    x = ITEM_X[page] - 72 + 0x30                  # SB5's file list: text at 72, hand at $30
    y = ITEM_Y - 80 + 0x60                        # ... at 80, $60
    s = bytearray(CLEAR_WINDOW + _op(0x10 if page == 0 else 0x20))
    s += (_set16(0x1038, x) + _set16(0x1034, y) + _set8(0x103E, y) + _set8(0x103F, ITEM_DY)
          + bytes.fromhex("24 3D 12 C7") + CURSOR_Y
          + _set8(0x103A, 0x08) + _set8(0x103B, 0xF8) + _set8(0x103C, 0x37) + _set8(0x103D, 0xAF)
          + bytes.fromhex("24 E0 11 C7") + _set8(0x103A, 0))
    s += bytes.fromhex("5D 4A 10 86 00 49 02 FD 07")   # (the first window of a black screen: fade in, as SB5's menu)
    top = len(s)
    s += _op(0x11) + CURSOR_Y
    rel = lambda at: (top - (at + 3)) & 0xFFFF
    s += bytes.fromhex("5D 37 10 86 00 49 03")
    r = rel(len(s))
    s += bytes([0x44, r & 0xFF, r >> 8])
    if len(back) > 127:
        raise BuildError("modes: back script too long")
    s += bytes.fromhex("5D 37 10 86 02 49") + bytes([len(back)]) + back
    return bytes(s) + accept


def script_new_game():
    """Called ($C7:10DF) with a free file chosen in New Game's list; $1037 left for the menu's state machine."""
    accept = bytes.fromhex("24 4C 12 C7 FF 4F") + _op(0x12) + b"\x00"
    back = _set8(0x1037, 4) + b"\x00"              # (the next state is 5: the file list again)
    return SFX_ACCEPT + _op(0x01) + CLOSE_WINDOW + menu_script(0, accept, back)


def script_rush():
    """State 1 of the menu in a Boss Rush, after the character selection (jumped to by features/picker.py: `00` ends the
    task; HOLE = the way back, patched there). The start: SB5's fade, player reset, the loadout, the first stage."""
    accept = (bytes.fromhex("24 4C 12 C7 FD 08 FF 6F") + _op(0x22) + bytes([0x0F, RUSH[0]]) + _op(0x24) + b"\x00")
    return menu_script(1, accept, HOLE)


def patches(rb):
    """The hooks of the rules (every caller of ENTRY outside the asm of other features)."""
    jsl = lambda n: b"\x22" + rb.le24(ENTRY[n])
    rb.patch(0xC049AA, bytes.fromhex("A7 0D 0A A8"), jsl("slot_load"), "a file loaded: its difficulty (asm/modes.asm)")
    rb.patch(0xC048D6, bytes.fromhex("AF 74 62 7E 29 80"), jsl("no_save") + b"\xEA\xEA",
             "SB5's save: not on HARDCORE's GAME OVER (asm/modes.asm no_save)")
    rb.patch(0xC5027B, bytes.fromhex("22 F2 02 C5"), jsl("alive"), "stage: no defeat on EASY (asm/modes.asm alive)")
    rb.patch(0xC53B1C, bytes.fromhex("AD 25 1D 89 01 F0"), jsl("defeat") + bytes([0x80, 0x0E]),
             "defeat: lives by the difficulty (asm/modes.asm defeat)")
    for a in (0xC53AE6, 0xC53B18):
        rb.patch(a, bytes.fromhex("22 CC 48 C0"), jsl("save"), "stage end: no file saved in a Boss Rush (asm/modes.asm save)")
    # GAME OVER ($C6:E7F2): on HARDCORE only END ($1032 = 1 from the start, up / down keep it)
    first = rb.alloc("free_c7_options", _op(0x35) + b"\0" + _set8(0x1037, 1) + bytes.fromhex("24 18 E8 C6 00"),
                     "script: GAME OVER's first item and its hand (features/modes.py)")
    rb.patch(0xC6E8BB, bytes.fromhex("5B 00 5F 32 10 5B 01 5F 37 10"),
             bytes([0x24]) + rb.le24(first) + bytes([0x45, 4]) + b"\xFF" * 4, "GAME OVER: the first item (asm/modes.asm)")
    for a in (0xC6E949, 0xC6E95D):
        rb.patch(a, bytes.fromhex("5D 32 10"), bytes([0xFF, 0x1A, 0xF2]), "GAME OVER: up / down (asm/modes.asm gameover)")
    rb.patch(0xC304F3, bytes.fromhex("AD 4F 1D 9D 62 16"), jsl("enemy") + b"\xEA\xEA",
             "enemy made: HARD's hits and speed (asm/modes.asm enemy)")
    rb.patch(0xC4223F, bytes.fromhex("22 4F 22 C4"), jsl("actor"), "actors: HARD's enemies with a routine of ours, 1.5 times")


def apply(rb, ach, out):
    pages = [build_page(k) for k in (0, 1)]
    blob, at = bytearray(), {}

    def add(name, data):
        at[name] = len(blob)
        blob.extend(data)
    for k, (pg, maps, hints, font, hb) in enumerate(pages):
        add(f"TILES{k}", b"".join(pg.tiles))
        for v in (0, 1):
            add(f"MAP{k}{v}", maps[v])
        for i, h in enumerate(hints):
            add(f"H{5 * k + i}", h.ljust(64 * HINT_ROWS, b"\0") if k == 0 else h)
        if font:
            add("FONTMAP", font)
            add("HB0", hb[0])
            add("HB1", hb[1])
    epg, emaps, efont, elines = build_endless()
    if len(blob) - at["HB1"] - len(pages[1][4][1]) or at["HB0"] != at["FONTMAP"] + 4 * (len(FONT) - 1):
        raise BuildError("modes: the Boss Rush page's number font moved")
    add("TILES2", b"".join(epg.tiles))
    add("FONTMAP2", efont)
    for v in range(4):
        add(f"MAP2{v}", emaps[v])
    add("BLANKROWS", b"".join(struct.pack("<32H", *_words(SIDE)) for _ in range(HINT_ROWS)))
    for i, (t, m) in enumerate(elines):
        add(f"LT{i}", t)
        add(f"LM{i}", m)
    data = unpack.wram(len(blob))
    packed = unpack.store(rb, ["pad_d2", "free_e9", "free_ea", "free_eb"], blob, data, "difficulty / Boss Rush windows")
    lo = lambda n: f"${(data + at[n]) & 0xFFFF:04X}"
    defs = dict(CODE=f"${CODE:06X}", DATA=f"${data & 0xFF0000:06X}", TILEV=f"${16 * TILE0:04X}",
                NTILES0=f"${32 * len(pages[0][0].tiles):04X}", NTILES1=f"${32 * len(pages[1][0].tiles):04X}",
                MAPBYTES=f"${64 * ROWS:04X}", MAPV=f"${MAP + 32 * ROW0:04X}", HINTV=f"${MAP + 32 * HINT_ROW:04X}",
                HINTBYTES0=f"${64 * HINT_ROWS:04X}", HINTBYTES1="$0080", HBBYTES="$0080", HBV=f"${MAP + 32 * HB_ROW:04X}",
                TIMEV=f"${MAP + 32 * TIMES_ROW + TIMES_COL:04X}", FONTMAP=f"${data + at['FONTMAP']:06X}",
                HINTS=",".join(lo(f"H{i}") for i in range(10)), RUSH=",".join(f"${s:02X}" for s in RUSH),
                CLEAR16=f"${CLEAR16:02X}", STAGE38=f"${STAGE38:02X}", UNLOCK=f"${ach['ach_unlock']:06X}",
                AFLAGS=f"${ach['flags']:06X}", CODE2=f"${CODE2:06X}", NTILES2=f"${32 * len(epg.tiles):04X}",
                FONT2=str(at["FONTMAP2"] - at["FONTMAP"]), LINEROWS=str(64 * HINT_ROWS), NUMCOL=str(NUMCOL), RECV=f"${MAP + 32 * 8 + NUMCOL:04X}",
                SLOTV1=f"${16 * SLOT1:04X}", SLOTV2=f"${16 * (SLOT1 + SLOT_TILES):04X}",
                CARDS=",".join(f"${s:02X}" for s in CARDS), BOSSES=",".join(f"${s:02X}" for s in RUSH),
                LINES=",".join(f"{h[0] + 1},{h[1] + 1 if len(h) == 2 else 0}" for h in EHINTS),
                LINETAB=",".join(f"{lo(f'LT{i}')},{len(t)},{lo(f'LM{i}')}" for i, (t, _) in enumerate(elines)))
    for n in ("TILES0", "TILES1", "MAP00", "MAP01", "MAP10", "MAP11", "HB0", "HB1", "TILES2", "MAP20", "MAP21", "MAP22",
              "MAP23", "BLANKROWS"):
        defs[n] = lo(n)
    defs.update(unpack.defs("WIN", packed))
    for name, bit in ach["bits"].items():
        defs.update({"A_" + name: f"${bit:02X}", "B_" + name: str(bit // 8), "M_" + name: f"${1 << bit % 8:02X}"})
    endless_rooms = rooms.apply(rb, CARDS)
    defs["ROOMS"] = f"${endless_rooms['base']:06X}"
    for i, n in enumerate(("RB", "RB1", "RB2", "RB3")):       # a record's first bytes, their bank
        defs[n] = f"${(endless_rooms['base'] & 0xFF0000) + i:06X}"
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    parts = [("modes", CODE, syms["end"], CODE_END, "difficulties, Boss Rush, unlocks (asm/modes.asm)"),
             ("endless", CODE2, syms["end2"], CODE2_END, "the Endless mode (asm/modes.asm)")]
    out_ = bytearray(rb.d)
    for o, x in runs:
        if not any(off(a) <= o and o + len(x) <= off(e) for _, a, e, _, _ in parts):
            raise BuildError(f"modes.asm wrote outside its regions at file offset {o:06X}")
        out_[o:o + len(x)] = x
    for region, a, e, limit, label in parts:
        if e > limit:
            raise BuildError(f"modes.asm does not fit region {region}: {e - limit} bytes over")
        if rb.alloc(region, bytes(out_[off(a):off(e)]), label) != a:
            raise BuildError("modes: code moved")
    patches(rb)
    for a in (0xC20C01, 0xC20C1B):      # (ops 0A and 0C: 2-4's field comes with the second)
        rb.patch(a, bytes.fromhex("22 7B 35 C0"), bytes([0x22]) + rb.le24(ENTRY["room"]),
                 "Endless rooms: the stage's map changed before it is drawn")
    s_new = rb.alloc("free_c7_options", script_new_game(), "script: New Game's difficulty (features/modes.py)")
    # $C7:10DF (a free file accepted): SFX, the 64-frame accept, FF 4F, $6258, $6257, $1046, $1037, $35B2, $103A, 45 72
    rb.patch(0xC710DF, bytes.fromhex("42 04 02 24 4C 12 C7"), bytes([0x24]) + rb.le24(s_new) + bytes([0x45, 0x20, 0xFF]),
             "New Game: the difficulty after the file")
    preview(os.path.join(out, "modes_preview.png"), pages)
    return dict(syms, tiles=[len(p[0].tiles) for p in pages] + [len(epg.tiles)], bytes=len(blob),
                code=syms["end"] - CODE + syms["end2"] - CODE2, rooms=endless_rooms)
