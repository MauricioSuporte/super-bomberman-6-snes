"""The credits after 3-8: SB6 Unity's EndingScreenController (its credits roll, then its final message), mode 7 (SB5's
Password screen, freed: features/options.py).

The Freezer Venus's end (asm/sb1_enemies.asm, !VNEXT = 7) leads here. The screen: BG3 only (2bpp, chr `$5000`, map `$4000`
32 x 32, the title's places), Unity's credit lines in its PressStart2P font, centred, in its three colors (green titles, yellow
headings, light gray names; a dark shadow under each glyph), over a dark blue backdrop, rolling up from below the screen at
ROLL px a frame (a row of 8 px written by the NMI as it comes in: asm/credits.asm); Unity's final message rolls up behind
them and stops in the middle (STOP), held HOLD frames or until A / B / Start, then the fade-out and the title. Music: an own
Hudson song (tools/compose_credits.py -> midi_song.py "credm", loaded as a stage's: features/sb1_music.py STAGES mode 7).

Data (one bank): font tiles (2bpp), then the rows: a word per virtual row of 8 px (0 = blank, else the offset of
[length, first column, palette bits, tile numbers...]).
"""
import os
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .. import asar
from ..rombuild import BuildError
from ..romlib import off

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "credits.asm")
FONT = os.path.join(ROOT, "assets", "achievements", "PressStart2P-Regular.ttf")
MODE = 0x07                       # SB5's Password mode, freed (its record: the title's until now)
WRAM = 0x7FE000                   # (the clown's block: no stage runs in mode 7; docs/FREE_SPACE.md)
REGIONS = ["c4", "c0", "bulk"]
CODE_REGIONS = ["c4", "c0", "bulk"]
G, Y, W = 0, 1, 2                 # BG3 palettes: Unity's green titles, yellow headings, names
COLORS = {G: (0x8C, 0xFF, 0x8C), Y: (0xFF, 0xF6, 0x8A), W: (0xE8, 0xE8, 0xE8)}
SHADOW = (0x10, 0x10, 0x30)
BACKDROP = (0x08, 0x08, 0x28)
ROLL = 2                          # frames a pixel (Unity: 80 px / s at its 1080 lines ~ 0.37 of the screen a second)
HOLD = 600                        # frames its final message stays (10 s) unless a button is pressed
# Unity's BuildCreditsMessage (English texts of GameTextDatabase), then BuildEndingMessage's last words; "" = a blank line
LINES = [
    (G, "SUPER BOMBERMAN 6"), (W, "TRIBUTE TO BOMBERMAN"), "",
    (G, "BOMBERMAN"), (W, "COPYRIGHT 1983"), (W, "HUDSON SOFT/KONAMI"), "",
    (G, "SUPER BOMBERMAN 6"), "",
    (Y, "CODING"), (W, "MauricioSuporte"), "",
    (Y, "SPRITE CONTRIBUTION"), (W, "Srplay"), (W, "Joao1417"), (W, "WeirdFoxDreams"), (W, "Juliocesargamesbr"),
    (W, "Kurobon94"), (W, "LeroyUrocyon"), "",
    (Y, "PLAYTESTING/FEEDBACK"), (W, "Kaaos Gameplays"), (W, "Joaololpvp"), (W, "Blackingstar"), (W, "Julio Cesar"),
    (W, "Nico Netsumu"), (W, "Jei"), (W, "Kurobon94"), (W, "Tiago Deficigamer"), (W, "Ruivo"), (W, "Lopez238"),
    (W, "Yamishitsuji"), (W, "Luciandro Gamer"), (W, "Mackson"), (W, "perfig187"), (W, "adrianokof games"),
    (W, "Everton Def"), (W, "Gleydson Retrogen"), (W, "FLPStrike"), (W, "Love Vixen"), (W, "Juliocesargamesbr"),
    (W, "Rangelukaz"), (W, "JonasS JK Ninja"), (W, "Mauh Gamer"), "",
    (Y, "SOUNDS/MUSICS"), (W, "wolfguarder"), "",
    (Y, "BASE OF THE GAME"), (W, "Zigurous"), "",
    (Y, "SNES VERSION"), (W, "A ROM HACK OF"), (W, "SUPER BOMBERMAN 5"), (W, "HUDSON SOFT 1997"),
    "", "", "", "", "", "", "",
    (G, "THANK YOU FOR PLAYING!"),
]
FINAL = len(LINES) - 1            # its last line stops in the middle of the screen


def _glyphs(text_lines):
    font = ImageFont.truetype(FONT, 8)
    chars = sorted({c for ln in text_lines if ln for c in ln[1] if c != " "})
    tiles = {}
    for c in chars:
        im = Image.new("L", (8, 8), 0)
        ImageDraw.Draw(im).text((0, 0), c, font=font, fill=255)
        a = np.asarray(im) >= 128
        idx = np.zeros((8, 8), np.uint8)
        sh = np.zeros((8, 8), bool)
        sh[1:, 1:] = a[:-1, :-1]
        idx[sh & ~a] = 2
        idx[a] = 1
        tiles[c] = idx
    return tiles


def _2bpp(idx):
    out = bytearray()
    for y in range(8):
        lo = hi = 0
        for x in range(8):
            v = int(idx[y, x])
            lo |= (v & 1) << (7 - x)
            hi |= (v >> 1 & 1) << (7 - x)
        out += bytes([lo, hi])
    return bytes(out)


def _bgr(c):
    r, g, b = (v >> 3 for v in c)
    return r | g << 5 | b << 10


def data():
    glyphs = _glyphs(LINES)
    order = sorted(glyphs)
    num = {c: i + 1 for i, c in enumerate(order)}           # (tile 0: blank)
    if len(order) + 1 > 256:
        raise BuildError("credits: too many glyphs")
    tiles = bytes(16) + b"".join(_2bpp(glyphs[c]) for c in order)
    rows = []                                               # virtual rows of 8 px: a line, then a blank row
    for ln in LINES:
        if not ln:
            rows += [None, None]
            continue
        pal, text = ln
        if len(text) > 32:
            raise BuildError(f"credits: {text!r} is wider than the screen")
        col = (32 - len(text)) // 2
        rows += [(pal, col, [num.get(c, 0) for c in text]), None]
    head = 2 * len(rows)
    body, ptrs = bytearray(), []
    for r in rows:
        if r is None:
            ptrs.append(0)
            continue
        pal, col, t = r
        ptrs.append(head + len(body))
        body += bytes([len(t), col, 0x20 | pal << 2]) + bytes(t)     # (priority 1)
    pals = []
    for p in (G, Y, W):
        pals += [_bgr(BACKDROP) if p == G else 0, _bgr(COLORS[p]), _bgr(SHADOW), 0]
    stop = 16 * FINAL + 4 - 112                              # the scroll that puts its last line in the middle (row 2 FINAL)
    return dict(tiles=tiles, rows=struct.pack(f"<{len(rows)}H", *ptrs) + bytes(body), nrows=len(rows),
                pals=struct.pack("<12H", *pals), stop=stop, glyphs=len(order))


SYMS = {}


def apply(rb):
    """The credits' data and code (asm/credits.asm); its record is scene_record()'s (options.py points mode 7 at it)."""
    d = data()
    blob = d["pals"] + d["tiles"] + d["rows"]
    at = rb.alloc(REGIONS, blob, f"credits: BG3 colors, font ({d['glyphs']} glyphs), {d['nrows']} rows")
    if (at & 0xFFFF) + len(blob) > 0x10000:
        raise BuildError("credits: its data crosses a bank")
    region = next(rb.regions[n] for n in CODE_REGIONS if rb.regions[n].end - rb.regions[n].cursor > 0x400)
    code = region.cursor
    defs = dict(CODE=f"${code:06X}", WRAM=f"${WRAM:06X}", MODE=f"${MODE:02X}", PALS=f"${at:06X}",
                TILES=f"${at + len(d['pals']):06X}", NTILES=str(len(d["tiles"])),
                ROWS=f"${at + len(d['pals']) + len(d['tiles']):06X}", NROWS=str(d["nrows"]),
                STOP=str(d["stop"]), ROLL=str(ROLL), HOLD=str(HOLD))
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    lo, hi = off(code), off(syms["end"])
    out = bytearray(rb.d[lo:hi])
    for o, x in runs:
        if o < lo or o + len(x) > hi:
            raise BuildError(f"credits.asm wrote outside its allocation at file offset {o:06X}")
        out[o - lo:o - lo + len(x)] = x
    if rb.alloc(region.name, bytes(out), "credits: setup, roll, NMI rows (asm/credits.asm)") != code:
        raise BuildError("credits: code allocation moved")
    SYMS.update(syms)
    SYMS["record"] = scene_record(rb)
    print(f"credits: {len(LINES)} lines, {d['glyphs']} glyphs, {d['nrows']} rows, stop at scroll {d['stop']}, "
          f"data ${at:06X} ({len(blob)} bytes), code ${code:06X}-${syms['end']:06X}")
    return SYMS


def scene_record(rb):
    """Mode 7's record (as the achievements scene's, features/achievements.py scene_record): handler 1 = SB5's screen clear
    + its music (id 6: sb1m_song sends our song for mode 7), 2 = asm/credits.asm's setup (forced blank), 3 = SB5's
    FF 6F, task 8 = the roll until its end, then the fade-out and the title."""
    op = lambda n: bytes([0xFF, 0x1A, 0xFE, n])
    # (its music with 42 06 00, as SB5's map record, also reached from a stage: FF A0 06 + FF 9F, the achievements' way
    # from the title, came back from its upload one byte too far there and the VM ran FE 30 as an SB5 op)
    h1 = bytes.fromhex("FF 04 00 FF 21 01 00 00 00 00 FF 21 02 00 00 00 00 FF 21 03 00 00 00 00 0D 08 13 00 42 06 00 00")
    h2 = op(0x30) + b"\x00"
    empty = b"\x00"
    h3 = bytes.fromhex("FF 6F 00")              # (as every SB5 record's handler 3)
    # 8: the roll until its end, then the title ($0199 = 0: the title's cursor where it starts; 06 06 0F 02 =
    # fade-out, mode 2, as the achievements scene's way back)
    t8 = op(0x31) + bytes.fromhex("5B 00 5F 99 01 06 06 0F 02 00")
    blob = bytearray()
    parts = {}
    for name, x in (("h1", h1), ("h2", h2), ("h3", h3), ("empty", empty), ("t8", t8)):
        parts[name] = len(blob)
        blob += x
    reg = next(n for n in ("free_c7_options", "bulk") if rb.regions[n].end - rb.regions[n].cursor >= len(blob) + 40)
    base = rb.regions[reg].cursor
    a = lambda name: base + parts[name]
    htab = len(blob)
    blob += (bytes([1]) + rb.le24(a("h1")) + bytes([2]) + rb.le24(a("h2")) + bytes([3]) + rb.le24(a("h3")) + bytes([6])
             + rb.le24(a("empty")) + b"\x00")
    ttab = len(blob)
    blob += bytes([7]) + rb.le24(a("empty")) + bytes([8]) + rb.le24(a("t8")) + b"\x00"
    rec = len(blob)
    blob += rb.le24(base + htab) + rb.le24(base + ttab) + bytes(3)
    if rb.alloc(reg, bytes(blob), "credits: mode 7 record, handlers, task") != base:
        raise BuildError("credits: the record moved")
    return base + rec


def preview(path):
    """The whole roll as a picture (build/credits_preview.png)."""
    d = data()
    glyphs = _glyphs(LINES)
    h = 8 * d["nrows"]
    img = Image.new("RGB", (256, h), BACKDROP)
    px = img.load()
    for k, ln in enumerate(LINES):
        if not ln:
            continue
        pal, text = ln
        col = (32 - len(text)) // 2
        for i, c in enumerate(text):
            if c == " ":
                continue
            g = glyphs[c]
            for y in range(8):
                for x in range(8):
                    if g[y, x]:
                        px[8 * (col + i) + x, 16 * k + y] = COLORS[pal] if g[y, x] == 1 else SHADOW
    img.save(path)
