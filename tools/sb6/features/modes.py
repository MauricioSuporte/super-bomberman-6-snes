"""Difficulties of the Normal Game and the Boss Rush, as SB6 Unity's (SaveFileMenu, GameManager,
BossRushSession).

* New Game: after the file, a DIFFICULTY window (EASY, NORMAL, HARD, HARDCORE; NORMAL first) in SB5's own window; the
  file keeps it (battery RAM `$30:7F10`, apart from SB5's files: an old save is NORMAL). HARDCORE is locked until the
  campaign is cleared on HARD.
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

from . import unpack, world1, world2, world3
from .. import asar, menufont, texts
from ..mdtable import CODE, CODE_END, ENTRY
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "modes.asm")
OP = 0xF3                                # FF 1A F3 n (asm/picker.asm pick_op)
WRAM = 0x7FFCA0
RUSH = (0x67, 0x68, 0x26, 0x6A, 0x31, 0x6C)     # 1-6, 1-7, 2-6, 2-7, 3-7, 3-8 (BossRushSession)
CLEAR16, STAGE38 = 0x6B, 0x6C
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
ITEM_X, ITEM_Y, ITEM_DY = (96, 40), 64, 18       # item text: x per page, first y, pixels from one to the next
HINT_ROW, HINT_ROWS = 17, 4
ITEMS = (("Easy", "Normal", "Hard", "Hardcore"), ("Easy", "Normal", "Hard", "Nightmare"))      # (texts' names)
_LOADOUTS = ("5443", "4332", "1221", "1110")      # Life, Bombs, Fire, Speed of the Boss Rush's loadouts
# per language: the two windows' titles, the items' hints (the last of each five: locked), the loadout's names, the Boss Rush's other words
TITLES = {"en": ("DIFFICULTY", "BOSS RUSH"), "pt": ("DIFICULDADE", "CORRIDA DE CHEFES"), "es": ("DIFICULTAD", "JEFE RUSH")}
HINTS = {
    "en": (("Infinite lives", "Instant respawn"), ("Infinite lives", ""), ("Stronger enemies", "Limited lives and continues"),
           ("Stronger enemies", "Only 1 life"), ("Locked", "Clear the game on Hard"), *_LOADOUTS,
           ("Locked  Clear Boss Rush on Hard", "")),
    "pt": (("Vidas infinitas", "Volta na mesma hora"), ("Vidas infinitas", ""), ("Inimigos mais fortes", "Vidas limitadas"),
           ("Inimigos mais fortes", "Apenas 1 vida"), ("Bloqueado", "Complete o jogo no Difícil"), *_LOADOUTS,
           ("Complete no Difícil", "")),
    "es": (("Vidas infinitas", "Vuelves al instante"), ("Vidas infinitas", ""), ("Enemigos más fuertes", "Vidas limitadas"),
           ("Enemigos más fuertes", "Solo 1 vida"), ("Bloqueado", "Completa el juego en Difícil"), *_LOADOUTS,
           ("Completa en Difícil", "")),
}
LOADOUT = {"en": ((24, "Life"), (72, "Bombs"), (136, "Fire"), (184, "Speed")), "pt": ((16, "Vida"), (64, "Bombas"), (128, "Fogo"), (176, "Patins")),
           "es": ((16, "Vida"), (64, "Bombas"), (128, "Fuego"), (180, "Patines"))}
RUSH_WORDS = {"en": ("Best times", "Hard bosses", "Off", "On"), "pt": ("Recordes", "Chefes difíceis", "Não", "Sim"),
              "es": ("Récords", "Jefes difíciles", "No", "Sí")}
# SB5's windows of the files in the other languages (its own pictures in English): the Normal Game's menu, Continue's, Erase's and New Game's
# files. (title, item words, their x, the script that draws SB5's: $C7's clear, then FF 8D id 06 01 00 00)
FILES = {
    "pt": (("JOGO NORMAL", ("Novo Jogo", "Continuar", "Apagar Arquivo")), ("CONTINUAR ARQUIVO", "Arquivo"), ("APAGAR ARQUIVO", "Arquivo"),
           ("ESCOLHA O ARQUIVO", "Arquivo")),
    "es": (("JUEGO NORMAL", ("Nuevo Juego", "Continuar", "Borrar Archivo")), ("CONTINUAR ARCHIVO", "Archivo"), ("BORRAR ARCHIVO", "Archivo"),
           ("ELIGE EL ARCHIVO", "Archivo")),
}
FILE_DRAWS = ((0xC70C21, 0xC4), (0xC70D5D, 0xC5), (0xC70EC3, 0xC6), (0xC71012, 0xCA))
HB_ROW = 19                              # the Boss Rush's "Hard bosses" line: rows 19-20
TIMES_ROW, TIMES_COL = 10, 19            # its times: 8 characters, 3 lines of two rows
FONT = "0123456789:.- "


# The time on the stage (Unity's BossRushTimerPresenter: PressStart2P, top right, dark brown outline): BG3 tiles $170-$17B (empty
# on the six stages, past the pause menu's glyphs), palette 6 (brown, white), map row 4 (the HUD's last field row)
CLOCK_TILE, CLOCK_PAL, CLOCK_AT = 0x170, 6, (23, 4)


def clock_tiles():
    from .achievements import text_mask
    out = bytearray()
    for ch in "0123456789:.":
        m = text_mask(ch)
        px = np.zeros((9, 9), np.uint8)
        ys, xs = np.nonzero(m[:8, :8])
        px[ys + 1, xs + 1] = px[ys + 1, xs] = px[ys, xs + 1] = 1
        px[ys, xs] = 3
        for row in px[:8, :8]:
            out += bytes([sum((int(v) & 1) << (7 - x) for x, v in enumerate(row)), sum((int(v) >> 1) << (7 - x) for x, v in enumerate(row))])
    return bytes(out)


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


def frame(w):
    """SB5's window with a title `w` cells wide: {row: 32 words}."""
    left = 15 - w // 2
    side = [0x2921, 0x2922] + [0x2923 + c % 2 for c in range(2, left)]
    flip = [0x6921, 0x6922] + [0x2923 + c % 2 for c in range(2, left)]
    edge = lambda a, mid, b: [BLANK] * left + [a] + mid + [b] + [BLANK] * left
    rows = {4: edge(0x290D, [0x290E] * w, 0x690D), 5: edge(0x290F, [BLANK] * w, 0x2920),
            6: side + [0x2925] + [BLANK] * w + [0x2936] + flip[::-1],
            7: edge(0x2939, [0xA90E] * w, 0x6939), 21: _words(FRAME[21]), 22: _words(FRAME[22])}
    rows[7][:2], rows[7][30:] = _words("2937 2938"), _words("6938 2937")
    return rows


if any(frame(20)[r] != _words(FRAME[r]) for r in FRAME):
    raise BuildError("modes: the window's frame is not SB5's")


def _title(pg, s):
    """-> the window's rows with the title `s` in."""
    w = 20
    while 8 * w < menufont.title_width(s) + 4:
        w += 2
    rows = frame(w)
    for j, r in enumerate(pg.rows(menufont.title(s, 8 * w), TITLE_ATTR)):
        rows[5 + j][16 - w // 2:16 + w // 2] = r
    return rows


def file_page(lang, k):
    """A window of the files -> (tiles, map), as SB5's arrangement of it."""
    pg = Page(TILE0)
    name, items = FILES[lang][k]
    rows = _title(pg, name)
    x = 96 if isinstance(items, tuple) else 72
    body = _canvas(13)                                   # rows 8-20
    for i in range(3):
        menufont.text(body, x, 16 + 24 * i, items[i] if isinstance(items, tuple) else f"{items} {i + 1}")
    for j, r in enumerate(_inner(pg.rows(body, TEXT_ATTR))):
        rows[8 + j] = r
    if TILE0 + len(pg.tiles) > TILE_END:
        raise BuildError(f"modes: {name} needs {len(pg.tiles)} tiles")
    return b"".join(pg.tiles), b"".join(struct.pack("<32H", *rows[r]) for r in range(ROW0, ROW0 + ROWS))


def build_page(k, lang="en"):
    pg = Page(TILE0)
    frame_rows = _title(pg, TITLES[lang][k])
    name_of = lambda n: texts.t("Common", n, lang).capitalize()
    words = RUSH_WORDS[lang]
    maps = []
    for locked in (0, 1):
        body = _canvas(9)                                # rows 8-16
        for i, name in enumerate(ITEMS[k]):
            menufont.text(body, ITEM_X[k], ITEM_Y + ITEM_DY * i - 64, name_of(name), fill=2 if locked and i == 3 else 4)
        if k == 1:
            menufont.text(body, 8 * TIMES_COL - 4, 1, words[0])
        rows = {r: list(w) for r, w in frame_rows.items()}
        for j, r in enumerate(_inner(pg.rows(body, TEXT_ATTR))):
            rows[8 + j] = r
        for r in range(17, 21):
            rows[r] = _words(SIDE)
        maps.append(b"".join(struct.pack("<32H", *rows[r]) for r in range(ROW0, ROW0 + ROWS)))
    hints = []
    for h in HINTS[lang][5 * k:5 * k + 5]:
        c = _canvas(HINT_ROWS if k == 0 else 2)
        if isinstance(h, str):
            for (x, name), n in zip(LOADOUT[lang], h):         # (whole tiles: the four hints share them)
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
        for v in words[2:]:
            c = _canvas(2)
            x = (256 - menufont.text_width(f"L R  {words[1]}  {words[2]}")) // 2          # (one place for both: shared tiles)
            x = menufont.text(c, x, 0, f"L R  {words[1]}")
            menufont.text(c, (x + 15) // 8 * 8, 0, v)
            hb.append(b"".join(struct.pack("<32H", *r) for r in _inner(pg.rows(c, TEXT_ATTR))))
    if TILE0 + len(pg.tiles) > TILE_END:
        raise BuildError(f"modes: page {k} needs {len(pg.tiles)} tiles, {TILE_END - TILE0} free")
    return pg, maps, hints, struct.pack(f"<{len(font)}H", *font), hb


def _window_data(pages, ntiles):
    """-> (the two pages' data, where each part of it is)."""
    blob, at = bytearray(), {}

    def add(name, data):
        at[name] = len(blob)
        blob.extend(data)
    for k, (pg, maps, hints, font, hb) in enumerate(pages):
        add(f"TILES{k}", b"".join(pg.tiles).ljust(32 * ntiles[k], b"\0"))
        for v in (0, 1):
            add(f"MAP{k}{v}", maps[v])
        for i, h in enumerate(hints):
            add(f"H{5 * k + i}", h.ljust(64 * HINT_ROWS, b"\0") if k == 0 else h)
        if font:
            add("FONTMAP", font)
            add("HB0", hb[0])
            add("HB1", hb[1])
    if len(blob) - at["HB1"] - len(pages[1][4][1]) or at["HB0"] != at["FONTMAP"] + 4 * (len(FONT) - 1):
        raise BuildError("modes: the Boss Rush page's number font moved")
    return bytes(blob), at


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
    accept = (bytes.fromhex("24 4C 12 C7 FD 08 FF 6F") + _op(0x22) + bytes([0x0F, RUSH[0]]) + b"\x00")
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
    every = {lang: [build_page(k, lang) for k in (0, 1)] for lang in texts.LANGS}
    pages = every["en"]
    ntiles = [max(len(p[k][0].tiles) for p in every.values()) for k in (0, 1)]       # (the same places in every language's data)
    blobs = {lang: _window_data(p, ntiles) for lang, p in every.items()}
    blob, at = blobs["en"]
    if any(a != at for _, a in blobs.values()):
        raise BuildError("modes: the languages' windows are laid out differently")
    data = unpack.wram(len(blob))
    fsize = [max(len(file_page(lang, k)[0]) for lang in FILES) for k in range(4)]
    fat = [64 * ROWS * 4 + sum(fsize[:k]) for k in range(4)]                         # the files' windows: maps, then tiles
    stored = [(blobs[lang][0], f"difficulty / Boss Rush windows, {lang}") for lang in texts.LANGS]
    for lang in texts.LANGS[1:]:
        fp = [file_page(lang, k) for k in range(4)]
        stored.append((b"".join(m for _, m in fp) + b"".join(t.ljust(n, b"\0") for (t, _), n in zip(fp, fsize)), f"file windows, {lang}"))
    unpack.wram(max(len(b) for b, _ in stored))
    windows = [unpack.store(rb, ["pad_d2", "free_e9", "free_ea", "free_eb"] + unpack._regions(rb), b, data, label) for b, label in stored]
    lo = lambda n: f"${(data + at[n]) & 0xFFFF:04X}"
    defs = dict(CODE=f"${CODE:06X}", DATA=f"${data & 0xFF0000:06X}", TILEV=f"${16 * TILE0:04X}",
                NTILES0=f"${32 * ntiles[0]:04X}", NTILES1=f"${32 * ntiles[1]:04X}",
                MAPBYTES=f"${64 * ROWS:04X}", MAPV=f"${MAP + 32 * ROW0:04X}", HINTV=f"${MAP + 32 * HINT_ROW:04X}",
                HINTBYTES0=f"${64 * HINT_ROWS:04X}", HINTBYTES1="$0080", HBBYTES="$0080", HBV=f"${MAP + 32 * HB_ROW:04X}",
                TIMEV=f"${MAP + 32 * TIMES_ROW + TIMES_COL:04X}", FONTMAP=f"${data + at['FONTMAP']:06X}",
                HINTS=",".join(lo(f"H{i}") for i in range(10)), RUSH=",".join(f"${s:02X}" for s in RUSH),
                CLEAR16=f"${CLEAR16:02X}", STAGE38=f"${STAGE38:02X}", UNLOCK=f"${ach['ach_unlock']:06X}",
                AFLAGS=f"${ach['flags']:06X}")
    pct = [s for s, *_ in world1.CHAIN] + [0x67, 0x68] + list(world2.STAGES) + list(world3.STAGES)      # SB6's stages (1-6: its first duel)
    defs.update(NPCT=str(len(pct)), PCTSTAGES=",".join(f"${s:02X}" for s in pct),
                PCTS=",".join(str(round(100 * k / len(pct))) for k in range(len(pct))) + ",100,100,103,105")
    for n in ("TILES0", "TILES1", "MAP00", "MAP01", "MAP10", "MAP11", "HB0", "HB1"):
        defs[n] = lo(n)
    defs.update(WINS=",".join(f"{src},{bank}" for bank, src, _ in windows), WIN_DST=windows[0][2],
                FSRC=",".join(f"${data + a & 0xFFFF:04X},0" for a in fat), FN=",".join(f"${n:04X},0" for n in fsize),
                FMAPS=",".join(f"${data + 64 * ROWS * k & 0xFFFF:04X}" for k in range(4)))
    clock = rb.alloc("bulk", clock_tiles(), "Boss Rush: the time's digits (BG3 2bpp)")
    defs.update(CLOCKT=f"${clock:06X}", CLOCKV=f"${0x5000 + 8 * CLOCK_TILE:04X}", CLOCKM=f"${0x4000 + 32 * CLOCK_AT[1] + CLOCK_AT[0]:04X}",
                CLOCKA=f"${0x2000 | CLOCK_PAL << 10 | CLOCK_TILE:04X}")
    for name, bit in ach["bits"].items():
        defs.update({"A_" + name: f"${bit:02X}", "B_" + name: str(bit // 8), "M_" + name: f"${1 << bit % 8:02X}"})
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    parts = [("modes", CODE, syms["end"], CODE_END, "difficulties, Boss Rush, unlocks (asm/modes.asm)")]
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
    a = syms["percent"]
    rb.patch(0xC04986, bytes.fromhex("DA A2 00 A9 10"), bytes([0x22]) + rb.le24(a) + b"\x60", "a file's %: SB6's stages (asm/modes.asm percent)")
    for a in (0xC20C01, 0xC20C1B):      # (ops 0A and 0C: 2-4's field comes with the second)
        rb.patch(a, bytes.fromhex("22 7B 35 C0"), bytes([0x22]) + rb.le24(ENTRY["room"]),
                 "a made room: the stage's map changed before it is drawn")
    s_new = rb.alloc("free_c7_options", script_new_game(), "script: New Game's difficulty (features/modes.py)")
    # $C7:10DF (a free file accepted): SFX, the 64-frame accept, FF 4F, $6258, $6257, $1046, $1037, $35B2, $103A, 45 72
    rb.patch(0xC710DF, bytes.fromhex("42 04 02 24 4C 12 C7"), bytes([0x24]) + rb.le24(s_new) + bytes([0x45, 0x20, 0xFF]),
             "New Game: the difficulty after the file")
    for k, (a, arr) in enumerate(FILE_DRAWS):
        sb5 = bytes([0xFF, 0x8D, arr, 6, 1, 0, 0])
        s = rb.alloc(["bulk", "free_c7_options"] + unpack._regions(rb), _op(0x3A) + bytes([0x49, len(sb5) + 1]) + sb5 + b"\0" + _op(0x40 + k) + b"\0",
                     "script: a window of the files in the language chosen (features/modes.py)")
        rb.patch(a, sb5, bytes([0x24]) + rb.le24(s) + bytes([0x45, 0x01, 0xFF]), f"Normal Game: window {k} of the files in the language chosen")
    for lang in texts.LANGS:
        preview(os.path.join(out, f"modes_preview_{lang}.png"), every[lang])
    return dict(syms, tiles=ntiles, bytes=len(blob),
                code=syms["end"] - CODE)
