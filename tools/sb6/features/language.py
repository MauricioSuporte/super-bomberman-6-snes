"""The language chosen in the title's OPTIONS (English, Portuguese, Spanish: tools/sb6/texts.py) on the screens drawn with SB5's
arrangements: the title's BG3 menus.

`arr_ptr` (asm/language.asm) replaces the pointer lookup of SB5's arrangement drawer ($C0:002C): in another language an arrangement of
set 5 (the title's own, features/title.py) is the one LN ids further per language, and set 4's 4 (PUSH START BUTTON) is set 5's ARR_PUSH.
The texts are words of BG3 tiles: SB5's menu letters, the ones drawn by title_text and, past those, tiles TILE0 on (set 5 archive 4):
letters SB5's title never had, accents (rows 0-2 of a letter's cell are empty).
"""
import os

from .. import asar, texts
from ..rombuild import BuildError
from ..romlib import off
from . import pause, title_text, unpack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "language.asm")
ARR_PUSH, ARR_LANG, ARR_STAGE, LN = 16, 17, 18, 19      # set 5: PUSH START, the LANGUAGE menu, a stage's "FASE  -", ids of one language
TILE0, TILE_END = 0xA0, 0x100            # BG3 tiles of the letters below (before them: the reset box's)
ARCHIVE = 4                              # set 5's archive with them
W = 18                                   # cells of a menu line
BLANK = 0x2105
ATTR = 0x2000
GOLD, RED, LOCK = (0, 3), (7, 3), (4, 3)  # (BG3 palette, color of the stroke)
WHITE = (0, 2)
# letters SB5's title has not: 16 rows, 1 outline, 2 stroke (title_text.ART's way)
ART = {
    "J": ["........", "........", "........", "....1111", "....1221", "....1221", "....1221", "....1221", "....1221", "....1221",
          "11111221", "12211221", "12211221", ".122221.", "..1111..", "........"],
    "Q": ["........", "........", "........", "..1111..", ".122221.", "12211221", "12211221", "12211221", "12211221", "12211221",
          "12211221", "12222221", "12212221", ".1222221", "..111111", "........"],
    "F": ["........", "........", "........", "1111111.", "1222221.", "1221111.", "1221....", "1221111.", "1222221.", "1221111.",
          "1221....", "1221....", "1221....", "1221....", "1111....", "........"],
}
MARKS = {"~": ("..22.2..", "..2.22.."), "'": ("....22..", "...22..."), "^": ("...22...", "..2..2..")}
ACCENTED = {"Ã": "A~", "Õ": "O~", "Ñ": "N~", "Á": "A'", "É": "E'", "Í": "I'", "Ó": "O'", "Ú": "U'", "Ê": "E^", "Â": "A^", "Ô": "O^"}


def _outline(px):
    for y in range(16):
        for x in range(8):
            if not px[y][x] and any(0 <= y + a < 16 and 0 <= x + b < 8 and px[y + a][x + b] == 2 for a in (-1, 0, 1) for b in (-1, 0, 1)
                                    if not a or not b):
                px[y][x] = 1
    return px


class Letters:
    def __init__(self, rom, sb5, letters, extra, first):
        """sb5 = options.SB5_TEXT, letters = {char: (top word, bottom word)}; extra = 2bpp tiles already drawn from tile `first` on."""
        gset, arc, chr0 = sb5
        vram = rom.archive(gset, arc)["vram"]
        data, _ = rom.archive_data(gset, arc)
        tile = {first + o // 16: bytes(extra[o:o + 16]) for o in range(0, len(extra), 16)}
        tile.update({(vram - chr0) // 8 + o // 16: bytes(data[o:o + 16]) for o in range(0, len(data), 16)})
        self.index, self.new = {d: t for t, d in tile.items()}, []
        self.px = {c: self._decode(tile[a & 0x3FF]) + self._decode(tile[b & 0x3FF]) for c, (a, b) in letters.items()}
        for c, rows in {**{k: title_text.ART[k] for k in "34DHCUV"}, **ART}.items():
            self.px.setdefault(c, [[".12".index(v) for v in r] for r in rows])

    @staticmethod
    def _decode(d):
        return [[(d[2 * y] >> 7 - x & 1) | (d[2 * y + 1] >> 7 - x & 1) << 1 for x in range(8)] for y in range(8)]

    def picture(self, c):
        if c == "Ç":
            px = [list(r) for r in self.px["C"]]
            px[13], px[14], px[15] = [".12".index(v) for v in ".1222221"[:7] + "."], [0, 1, 1, 2, 2, 1, 1, 0], [0, 0, 1, 2, 1, 0, 0, 0]
            return px
        if c in ACCENTED:
            base, mark = ACCENTED[c]
            px = [list(r) for r in self.px[base]]
            for y, row in enumerate(MARKS[mark]):
                for x, v in enumerate(row):
                    if v == "2":
                        px[1 + y][x] = 2
            return _outline(px)
        if c not in self.px:
            raise BuildError(f"language: the title has no letter {c!r}")
        return self.px[c]

    def words(self, text, look=WHITE, width=W):
        """-> (top row words, bottom row words) of `width` cells."""
        pal, color = look
        if len(text) > width:
            raise BuildError(f"language: {text!r} is wider than the title's menu")
        rows = [[], []]
        for c in text.ljust(width):
            if c == " ":
                rows[0].append(BLANK), rows[1].append(BLANK)
                continue
            px = [[color if v == 2 else v for v in r] for r in self.picture(c)]
            for k in (0, 1):
                d = title_text.encode_2bpp(px[8 * k:8 * k + 8])
                if d not in self.index:
                    self.index[d] = TILE0 + len(self.new)
                    self.new.append(d)
                rows[k].append(ATTR | pal << 10 | self.index[d])
        if TILE0 + len(self.new) > TILE_END:
            raise BuildError("language: the title's letters need more BG3 tiles")
        return rows


def title_arrangements(arrangement, rom, options, tiles, first, english, box):
    """-> (arrangement blobs of every language, LN each, letters' tiles). english = title.py's list (ids 1-15), box(lang) = the reset box's 3 and
    the locked message (ids 10-12, 15)."""
    lt = Letters(rom, options.SB5_TEXT, {**options.SB5_LETTERS, "1": (0x212E, 0x2127), "2": (0x2116, 0x213A)}, tiles, first)
    t = lambda name, lang: texts.t("Title", name, lang)
    block = lambda rows, x=options.MENU_X, y=options.MENU_Y: arrangement(W, 2 * len(rows), x, y, [w for r in rows for half in lt.words(*r) for w in half])
    out = []
    for lang in texts.LANGS:
        arrs = list(english) + [english[2]] * (LN - len(english))
        if lang != "en":
            modes = [(t(n, lang),) for n in ("NormalGame", "BattleMode")] + [(texts.m("STAGECREATOR", lang),)]
            arrs[options.ARR_TOP - 1] = block([(t(n, lang),) for n in ("GameModes", "Achievements", "Options")])
            arrs[options.ARR_MODES - 1] = block(modes)
            arrs[options.ARR_RUSH - 1] = block(modes + [(t("BossRush", lang),)])
            arrs[options.ARR_LOCK - 1] = block(modes + [(t("BossRush", lang), LOCK)])
            arrs[options.ARR_OPTIONS - 1] = block([("DISCORD",), (t("Language", lang),), (t("ResetSave", lang), RED)])
            arrs[3] = block([(t(f"Player{n}", lang),) for n in (1, 2, 3, 4)])
            text = " ".join(t("PushStart", lang).split())
            arrs[ARR_PUSH - 1] = arrangement(W, 2, 8, 9, [w for half in lt.words(text.center(W), GOLD) for w in half])
            a = pause.LABEL_TILE
            a = [0x2080] + [0x2000 | pause.PAL_LABEL << 10 | a + k for k in (5, 2, 0, 4)] + [0x2080] * 2 + [0x208C]     # (features/world1.py: F is the 6th letter)
            arrs[ARR_STAGE - 1] = arrangement(8, 2, 0, 0, a + [v if v == 0x2080 else v + 0x10 for v in a])
            b = box(lang)
            arrs[options.ARR_RESET - 1:options.ARR_RESET + 2] = b[:3]
            arrs[options.ARR_LOCKED - 1] = b[3]
        names = [(n, GOLD if k == texts.LANGS.index(lang) else WHITE) for k, n in enumerate(texts.NAMES)]
        arrs[ARR_LANG - 1] = block(names)
        out += arrs
    return out, b"".join(lt.new)


def apply(rb, title_set):
    defs = dict(SET=str(title_set), PUSH=str(ARR_PUSH), STAGE=str(ARR_STAGE), LN=str(LN))
    r = next(rb.regions[n] for n in reversed(unpack._regions(rb)) if rb.regions[n].free() >= 160)
    defs["ORG"] = f"${r.cursor:06X}"
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    a, e = r.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not off(a) <= o <= off(e) - len(d):
            raise BuildError("language.asm wrote outside its section")
        out[o:o + len(d)] = d
    if rb.alloc(r.name, bytes(out[off(a):off(e)]), "arrangements in the language chosen (asm/language.asm)") != a:
        raise BuildError("language: code moved")
    # $C0:002C PHA, LDA $0340 (set), x 3, TAX ... $0051 SEP #$30: the pointer of arrangement A (id - 1) -> $A5
    rb.patch(0xC0002C, bytes.fromhex("48 AD 40 03 0A 6D"), bytes([0x22]) + rb.le24(a) + bytes([0x80, 0x51 - 0x32]),
             "arrangement drawer: the language (asm/language.asm arr_ptr)")
