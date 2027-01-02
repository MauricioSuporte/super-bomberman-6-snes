"""The credits after 3-8: SB6 Unity's EndingScreenController (its credits roll, then its final message), mode 7 (SB5's
Password screen, freed: features/options.py).

The Freezer Venus's end (asm/sb1_enemies.asm, !VNEXT = 7) leads here. The screen: Unity's picture (EndCredits3Edited.png) on
BG1, and over it on BG3 (2bpp, chr `$5000`, map `$4000` 32 x 32, the title's places) Unity's credit lines in its PressStart2P
font, centred, in its three colors with its black outline, in the language chosen, rolling up from below the screen at ROLL frames
a px (a row of 8 px written by the NMI as it comes in: asm/credits.asm); Unity's final message (stage completion by difficulty,
achievements obtained and their %) rolls up behind them and stops in the middle (STOP), held HOLD frames or until A / B /
Start, then the fade-out and the title. Music: an own Hudson song (tools/compose_credits.py -> midi_song.py "credm", loaded as
a stage's: features/sb1_music.py STAGES mode 7). The data (tiles, map, every row's 64 bytes) is packed, opened in $7F:1000.
"""
import os
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .. import asar, menubg, texts
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import unpack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "credits.asm")
FONT = os.path.join(ROOT, "assets", "achievements", "PressStart2P-Regular.ttf")
MODE = 0x07                       # SB5's Password mode, freed (its record: the title's until now)
WRAM = 0x7FE000                   # (the clown's block: no stage runs in mode 7; docs/FREE_SPACE.md)
CODE_REGIONS = ["c4", "c0", "bulk"]
PICTURE = os.path.join(ROOT, "assets", "credits", "EndCredits3Edited.png")     # Unity's (Images/), 1152 x 1008
BG1_MAP = 0x3800                  # (VRAM words; its tiles from 0, the text's map at $4000 and tiles at $5000)
BG1_PALS = range(1, 8)            # (palette 0's colors are BG3's)
G, Y, W = 0, 1, 2     # BG3 palettes: Unity's green titles, yellow headings, names
COLORS = {G: (0x8C, 0xFF, 0x8C), Y: (0xFF, 0xF6, 0x8A), W: (0xE8, 0xE8, 0xE8)}
ROLL = 2                          # frames a pixel (Unity: 80 px / s at its 1080 lines ~ 0.37 of the screen a second)
HOLD = 600                        # frames its final message stays (10 s) unless a button is pressed
PERCENT = (100, 100, 103, 105)    # Unity's ComputeCompletionPercent with every stage cleared, by difficulty
SNES = {"SNES": ("SNES VERSION", "VERSÃO DE SNES", "VERSIÓN DE SNES"), "HACK": ("A ROM HACK OF", "ROM HACK DE", "ROM HACK DE"),
        "THANKS": ("THANK YOU FOR PLAYING!", "OBRIGADO POR JOGAR!", "¡GRACIAS POR JUGAR!")}


def lines(lang, ach, diff, total):
    """Unity's BuildCreditsMessage, then BuildEndingMessage's (GameTextDatabase's texts); "" = a blank line."""
    c = lambda k: texts.t("Credits", k, lang)
    own = lambda k: SNES[k][texts.LANGS.index(lang)]
    names = lambda *a: [(W, n) for n in a]
    out = [(G, "SUPER BOMBERMAN 6"), (W, c("Tribute")), "",
           (G, "BOMBERMAN"), *names("COPYRIGHT 1983", "HUDSON SOFT/KONAMI"), "",
           (G, "SUPER BOMBERMAN 6"), "",
           (Y, c("Coding")), *names("MauricioSuporte"), "",
           (Y, c("SpriteContribution")), *names("Srplay", "Joao1417", "WeirdFoxDreams", "Juliocesargamesbr", "Kurobon94", "LeroyUrocyon"), "",
           (Y, c("PlaytestingFeedback")),
           *names("Kaaos Gameplays", "Joaololpvp", "Blackingstar", "Julio Cesar", "Nico Netsumu", "Jei", "Kurobon94", "Tiago Deficigamer",
                  "Ruivo", "Lopez238", "Yamishitsuji", "Luciandro Gamer", "Mackson", "perfig187", "adrianokof games", "Everton Def",
                  "Gleydson Retrogen", "FLPStrike", "Love Vixen", "Juliocesargamesbr", "Rangelukaz", "JonasS JK Ninja", "Mauh Gamer"), "",
           (Y, c("SoundsMusics")), *names("wolfguarder"), "",
           (Y, c("BaseOfTheGame")), *names("Zigurous"), "",
           (Y, own("SNES")), *names(own("HACK"), "SUPER BOMBERMAN 5", "HUDSON SOFT 1997")]
    out += [""] * 12
    mid = len(out) + 3
    out += [(G, own("THANKS")), "", (Y, f"{c('StageCompletion')}: {PERCENT[diff]}%"), (Y, c("AchievementsUnlocked")),
            (Y, f"{ach} {c('Of')} {total}   {round(100 * ach / total)}%"), "", (G, c("PressStart")), (W, c("ReturnToTitle"))]
    return out, mid


def _canvas(ls):
    """The lines as rows of 32 cells of 8 x 8 (0 see-through, 1 the letter, 2 Unity's black outline), and each row's palette."""
    font = ImageFont.truetype(FONT, 8)
    h = 16 * len(ls) + 16
    im = Image.new("L", (256, h), 0)
    dr = ImageDraw.Draw(im)
    pals = [W] * (h // 8)
    for k, ln in enumerate(ls):
        if ln:
            if len(ln[1]) > 32:
                raise BuildError(f"credits: {ln[1]!r} is wider than the screen")
            dr.text((8 * ((32 - len(ln[1])) // 2), 16 * k + 8), ln[1], font=font, fill=255)
            pals[2 * k + 1] = ln[0]
    a = np.asarray(im) >= 128
    o = np.zeros_like(a)
    p = np.pad(a, 1)
    for dy in range(3):
        for dx in range(3):
            o |= p[dy:dy + h, dx:dx + 256]
    return np.where(a, 1, np.where(o, 2, 0)).astype(np.uint8).reshape(h // 8, 8, 32, 8).transpose(0, 2, 1, 3), pals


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


def picture():
    """Unity's picture on BG1: (tiles, 1024 map words, 128 CGRAM words)."""
    src = Image.open(PICTURE).convert("RGB")
    flat = src.resize((256, 224), Image.NEAREST).quantize(40, method=Image.MEDIANCUT, dither=0)     # (its own colors)
    small = np.asarray(src.resize((256, 224), Image.BOX).quantize(palette=flat, dither=0).convert("RGB")).astype(int) >> 3
    keys, at = np.unique(small[..., 0] | small[..., 1] << 5 | small[..., 2] << 10, return_inverse=True)
    cells = at.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    uniq, which = np.unique(cells, axis=0, return_inverse=True)
    hist = np.zeros((len(uniq), len(keys)))
    for i, u in enumerate(uniq):
        np.add.at(hist[i], u, 1)
    pal, pick, dist = menubg._fit(hist, np.stack([keys & 31, keys >> 5 & 31, keys >> 10 & 31], -1), len(BG1_PALS))
    tiles, known, words = bytearray(), {}, []
    for i in which.reshape(-1):
        k = pick[i]
        b = encode_4bpp((np.argmin(dist[:, pal[k]], 1) + 1)[uniq[i]].reshape(8, 8).astype(np.uint8))
        if b not in known:
            known[b] = len(tiles) // 32
            tiles += b
        words.append(known[b] | BG1_PALS[k] << 10)
    words += [words[-32 + i % 32] for i in range(128)]
    cg = [0] * 128
    for k, p in zip(BG1_PALS, pal):
        cg[16 * k + 1:16 * k + 1 + len(p)] = [int(keys[i]) for i in p]
    if len(tiles) // 2 > BG1_MAP:
        raise BuildError(f"credits: {len(tiles) // 32} picture tiles")
    return bytes(tiles), words, cg


def data(total):
    """Everything as it goes to VRAM, in $7F: T_LANG: a word per language: its row table (a word per row: the address of its 64
    bytes; 1 / 2 = the row depends on the achievements obtained / on the difficulty: the next word = the table of its addresses)."""
    tiles, known = bytearray(16), {bytes(16): 0}
    store, at, langs, nrows, stop = bytearray(), {}, [], 0, 0

    def row(cells, pal):
        words = []
        for c in cells:
            b = _2bpp(c)
            if b not in known:
                known[b] = len(tiles) // 16
                tiles.extend(b)
            words.append(known[b] | pal << 10 | 0x2000)
        b = struct.pack("<32H", *words)
        if b not in at:
            at[b] = len(store)
            store.extend(b)
        return at[b]
    for lang in texts.LANGS:
        base, mid = lines(lang, 0, 0, total)
        cells, pals = _canvas(base)
        var = {1: [_canvas(lines(lang, a, 0, total)[0])[0] for a in range(total + 1)], 2: [_canvas(lines(lang, 0, d, total)[0])[0] for d in range(4)]}
        out = []
        for r in range(len(cells)):
            kind = [k for k in var if any((v[r] != cells[r]).any() for v in var[k])]
            if len(kind) > 1:
                raise BuildError("credits: a row depends on two things")
            out.append((kind[0], [row(v[r], pals[r]) for v in var[kind[0]]]) if kind else row(cells[r], pals[r]))
        if nrows not in (0, len(out)):
            raise BuildError("credits: the languages' lengths differ")
        nrows, stop = len(out), 16 * mid + 12 - 112
        langs.append(out)
    if len(tiles) > 0x2000:
        raise BuildError(f"credits: {len(tiles) // 16} letter tiles")
    pals = [0] * 128
    for p in (G, Y, W):
        pals[4 * p + 1:4 * p + 3] = [_bgr(COLORS[p]), 0]
    return dict(tiles=bytes(tiles), store=bytes(store), langs=langs, nrows=nrows, stop=stop, pals=pals)


def layout(d, pic, base):
    """(blob for $7F:base, its parts' addresses)."""
    parts, blob = {}, bytearray()

    def put(name, b):
        parts[name] = base + len(blob)
        blob.extend(b)
    ptiles, pmap, pcol = pic
    put("PTILES", ptiles)
    put("PMAP", struct.pack("<1024H", *pmap))
    put("PALS", struct.pack("<128H", *[a or b for a, b in zip(d["pals"], pcol)]))
    put("TILES", d["tiles"])
    put("STORE", d["store"])
    tabs = []
    for out in d["langs"]:
        extra, words = bytearray(), []
        at = base + len(blob)
        for r in out:
            if isinstance(r, tuple):
                words += [r[0], at + 4 * len(out) + len(extra)]
                extra += struct.pack(f"<{len(r[1])}H", *(parts["STORE"] + x for x in r[1]))
            else:
                words += [0, parts["STORE"] + r]
        tabs.append(at)
        blob.extend(struct.pack(f"<{len(words)}H", *words) + extra)
    put("LANGS", struct.pack(f"<{len(tabs)}H", *tabs))
    return bytes(blob), parts


SYMS = {}


def apply(rb):
    """The credits' data and code (asm/credits.asm); its record is scene_record()'s (options.py points mode 7 at it)."""
    from .achievements import CATALOG
    total = len(CATALOG)
    d, pic = data(total), picture()
    blob, parts = layout(d, pic, unpack.UNPACK_BASE)
    unpack.wram(len(blob))
    cut = len(pic[0]) // 2 & ~31                              # (three packed pieces: the free places are small)
    cuts = [0, cut, 2 * cut, len(blob)]
    region = next(rb.regions[n] for n in CODE_REGIONS if rb.regions[n].end - rb.regions[n].cursor > 0x400)
    code = region.cursor
    defs = {k: f"$7F{v:04X}" for k, v in parts.items()}
    for i in range(3):
        defs.update(unpack.defs(f"CP{i}", unpack.store(rb, unpack._regions(rb), blob[cuts[i]:cuts[i + 1]], unpack.UNPACK_BASE + cuts[i],
                                                       f"credits: picture and text {i + 1}/3")))
    defs.update(CODE=f"${code:06X}", WRAM=f"${WRAM:06X}", MODE=f"${MODE:02X}", NPTILES=str(len(pic[0])), NTILES=str(len(d["tiles"])),
                BGMAP=f"${BG1_MAP:04X}", NROWS=str(d["nrows"]), TOTAL=str(total), STOP=str(d["stop"]), ROLL=str(ROLL), HOLD=str(HOLD))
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
    print(f"credits: {len(d['tiles']) // 16} letter tiles, {len(pic[0]) // 32} picture tiles, {d['nrows']} rows, stop at scroll {d['stop']}, "
          f"data {len(blob)} bytes in $7F, code ${code:06X}-${syms['end']:06X}")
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
