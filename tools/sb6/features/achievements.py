"""Achievements: SB6 Unity's system (AchievementCatalog, UnlockToastPresenter, AchievementsMenu).

CATALOG: 13 entries: the cheat "kode" (TinyBomber: Konami code up up down down left right left right B A, GlobalUnlockController, typed
on the title), the campaign by difficulty and the Boss Rush (asm/modes.asm unlocks them). Unity's Battle ones
are not here; Bonsaber's = the Boss Rush on NORMAL (Unity: round 30 of its Endless mode).

* Saved apart from SB5's files, in battery RAM `$30:7F00` (SB5 uses `$30:6000-$61EA`): "SB6A", the flags
  (word, bit n = achievement n), a check byte (lo + hi + $5A) and its complement; anything else reads as 0.
* Locked characters (`CATALOG` entries with `char`): the Normal Game's picker (features/picker.py) shows the
  character dimmed (its portrait at rest, darkened in its own colors: `locked_portrait`), without its cursor
  face or walk, and refuses it (SB5's back sound) until the achievement is obtained (Unity's lockedTint).
* The code (konami, unlock, toast, scene, reset): asm/achievements.asm. Konami: after the pad reader (a JSL
  chained at `$C0:0B54`), on the idle title (mode 2, the animated title's state 4, any menu but a modal one),
  tokens as Unity's (up, down, left, right, B, A from the new presses of every seat, others ignored; a wrong
  token restarts at 1 when it is up); the last A is swallowed (no menu item is accepted by it).
* Toast (Unity's 160x48 ToastBackground + 32x32 icon + PressStart2P text, "New Character" in yellow and
  "Tiny Bomber Unlocked" in light blue): 34 16x16 sprites (OAM 88-121, OBJ palettes 6 / 7, tiles `$100-$19F`
  = the animated title's falling wave areas, free once it idles) at the top right, sliding down from above in
  10 frames (Unity's ease out), 5 s, back up in 12; shown only on the idle title (a toast pending elsewhere
  waits for it); with Unity's LifeUp.wav (title_music `lifeup`: the stream driver's aux sample).
* ACHIEVEMENTS (second item of the title menu, features/options.py) is a scene of its own, mode `$0B` (SB5's
  Options screen, freed): Unity's Achievements scene. BG2 = Unity's gold background (MenuBackgroundGenerator
  "Achievements": Achievement1.png / Achievement2.png, swapped every 2 s), BG1 = the progress, the list (rows
  of checkbox, category icon - a character's head for a character - and hint) and the detail of the selected
  entry (its own icon, name - OBTAINED / LOCKED, hint, reward), drawn over the background's first picture
  (one map per state: locked / unlocked); sprites = Unity's item cursor (Cursor.png, frames 0 1 2 1, 0.1 s)
  on both sides of the selected row. B: SB5's back sound and the title, the cursor on ACHIEVEMENTS.
* RESET SAVE (OPTIONS, Unity's ResetSaveConfirm): a box over the dimmed title on BG3 (tiles `$001-$0FF`, free
  on the title; SB5's BG3 colors: near black, cream, orange for Unity's warnings), CANCEL / RESET SAVE; RESET
  SAVE runs SB5's own battery RAM initialisation (`$C0:4804`, its files) and clears the achievements.
"""
import os
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import title_music, unpack
from .. import asar
from .. import texts
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import bgr555, encode_4bpp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "achievements.asm")
ASSETS = os.path.join(ROOT, "assets", "achievements")

# Unity's catalog (AchievementCatalog.All, in its order; English texts of GameTextDatabase); entry n = SRAM flag bit n; char =
# the picker's character it unlocks; hint = the two lines of its row; toast = title, two lines.
def _entry(icon, name, hint, reward, toast, char=None):
    return dict(id=icon, name=name, hint=hint, reward=reward, toast=toast, char=char)


NEW = "New Character"
CATALOG = [
    _entry("TinyBomber", "Tiny Bomber", ('UNLOCKED BY A CHEAT', '"KODE"'), "Tiny Bomber", (NEW, "Tiny Bomber", "Unlocked"), 2),
    _entry("MechaBomber", "Mecha Bomber", ("CLEAR STAGE 1-6 ON", "HARD DIFFICULTY"), "Mecha Bomber",
           (NEW, "Mecha Bomber", "Unlocked"), 5),
    _entry("MinerBomber", "Miner Bomber", ("CLEAR NORMAL GAME ON", "ANY DIFFICULTY"), "Miner Bomber",
           (NEW, "Miner Bomber", "Unlocked"), 6),
    _entry("KamikazeBomber", "Kamikaze Bomber", ("CLEAR NORMAL GAME ON", "HARD DIFFICULTY"), "Kamikaze Bomber",
           (NEW, "Kamikaze", "Bomber"), 4),
    _entry("BigBomber", "Big Bomber", ("CLEAR BOSS RUSH ON", "NIGHTMARE"), "Big Bomber", (NEW, "Big Bomber", "Unlocked"), 8),
    _entry("Bookworm", "Bookworm Bomber", ("CLEAR BOSS RUSH ON", "HARD UNDER 10:00"), "Bookworm Bomber",
           (NEW, "Bookworm", "Bomber"), 3),
    _entry("CossackBomber", "Cossack Bomber", ("CLEAR NORMAL GAME ON", "HARDCORE DIFFICULTY"), "Cossack Bomber",
           (NEW, "Cossack", "Bomber"), 7),
    _entry("GrampaBomber", "Grampa Bomber", ("CLEAR BOSS RUSH ON", "EASY"), "Grampa Bomber",
           (NEW, "Grampa Bomber", "Unlocked"), 9),
    _entry("BonsaberBomber", "Bonsaber Bomber", ("CLEAR BOSS RUSH ON", "NORMAL"), "Bonsaber Bomber",
           (NEW, "Bonsaber", "Bomber"), 10),
    _entry("BossRush", "BOSS RUSH", ("CLEAR NORMAL GAME ON", "ANY DIFFICULTY"), "Boss Rush Mode",
           ("New Mode", "Boss Rush", "Unlocked")),
    _entry("BossRushHard", "HARD BOSSES", ("CLEAR NORMAL GAME ON", "HARD DIFFICULTY"), "Boss Rush Hard Bosses",
           ("Boss Rush", "Hard Bosses", "Unlocked")),
    _entry("NightmareDifficulty", "BOSS RUSH NIGHTMARE", ("CLEAR BOSS RUSH ON", "HARD"), "Nightmare Difficulty",
           ("Boss Rush", "Nightmare", "Unlocked")),
    _entry("Hardcore", "HARDCORE", ("CLEAR NORMAL GAME ON", "HARD DIFFICULTY"), "Hardcore Difficulty",
           ("Difficulty", "Hardcore", "Unlocked")),
]
# the Battle Mode's stages 11-24 (Unity's AchievementCatalog.BattleStage): obtained = open in the STAGE SELECT
# (asm/battle_menu.asm is_open; battery RAM $30:7FA0), nothing of them in the achievements' own block
FIRST_ARENA = len(CATALOG)
_WIN = {"WinBattleStage10": (("WIN STAGE 10 IN", "BATTLE MODE"), ("VENÇA O ESTÁGIO 10", "NO MODO BATALHA"), ("GANA EL ESCENARIO 10", "EN MODO BATALLA")),
        "WinBattleStages7And9": (("WIN STAGES 7 AND 9 IN", "BATTLE MODE"), ("VENÇA OS ESTÁGIOS 7", "E 9 NO MODO BATALHA"),
                                 ("GANA LOS ESCENARIOS 7", "Y 9 EN MODO BATALLA")),
        "WinAnyBattleStage": (("WIN ANY STAGE IN", "BATTLE MODE"), ("VENÇA UM ESTÁGIO", "NO MODO BATALHA"), ("GANA UN ESCENARIO", "EN MODO BATALLA")),
        "WinBattleStages": (("WIN {0} DIFFERENT", "STAGES IN BATTLE MODE"), ("VENÇA {0} ESTÁGIOS", "NO MODO BATALHA"), ("GANA {0} ESCENARIOS", "EN MODO BATALLA")),
        "ClearCampaignStage": (("CLEAR STAGE {0} OF", "THE NORMAL GAME"), ("PASSE DA FASE {0}", "DO JOGO NORMAL"), ("SUPERA LA FASE {0}", "DEL JUEGO NORMAL"))}
for _k in range(11, 25):
    CATALOG.append(_entry(f"Stage{_k}", f"BATTLE STAGE {_k}", None, f"Battle Mode Stage {_k}", ("New Stage", "Battle Mode", f"Stage {_k}")))
for _n, _e in enumerate(CATALOG):
    _e["bit"] = _n

# The other languages (sb6/texts.py LANGS: en, pt, es), shortened to the rows' and the toast's widths
_HINTS = {("UNLOCKED BY A CHEAT", '"KODE"'): (("LIBERADO POR UM", '"KODIGO"'), ("DESBLOQUEADO CON EL", 'TRUCO "KODE"')),
          ("CLEAR STAGE 1-6 ON", "HARD DIFFICULTY"): (("PASSE DA FASE 1-6", "NO DIFÍCIL"), ("SUPERA LA FASE 1-6", "EN DIFÍCIL")),
          ("CLEAR NORMAL GAME ON", "ANY DIFFICULTY"): (("COMPLETE O JOGO EM", "QUALQUER DIFICULDADE"), ("COMPLETA EL JUEGO EN", "CUALQUIER DIFICULTAD")),
          ("CLEAR NORMAL GAME ON", "HARD DIFFICULTY"): (("COMPLETE O JOGO", "NORMAL NO DIFÍCIL"), ("COMPLETA EL JUEGO", "NORMAL EN DIFÍCIL")),
          ("CLEAR NORMAL GAME ON", "HARDCORE DIFFICULTY"): (("COMPLETE O JOGO", "NORMAL NO EXTREMO"), ("COMPLETA EL JUEGO", "NORMAL EN EXTREMO")),
          ("CLEAR BOSS RUSH ON", "NIGHTMARE"): (("VENÇA A CORRIDA DE", "CHEFES NO PESADELO"), ("COMPLETA JEFE RUSH", "EN PESADILLA")),
          ("CLEAR BOSS RUSH ON", "HARD UNDER 10:00"): (("CHEFES NO DIFÍCIL EM", "MENOS DE 10:00"), ("JEFE RUSH DIFÍCIL EN", "MENOS DE 10:00")),
          ("CLEAR BOSS RUSH ON", "EASY"): (("VENÇA A CORRIDA DE", "CHEFES NO FÁCIL"), ("COMPLETA JEFE RUSH", "EN FÁCIL")),
          ("CLEAR BOSS RUSH ON", "NORMAL"): (("VENÇA A CORRIDA DE", "CHEFES NO NORMAL"), ("COMPLETA JEFE RUSH", "EN NORMAL")),
          ("CLEAR BOSS RUSH ON", "HARD"): (("VENÇA A CORRIDA DE", "CHEFES NO DIFÍCIL"), ("COMPLETA JEFE RUSH", "EN DIFÍCIL"))}
_MODES = {"BossRush": (("CORRIDA DE CHEFES", "Modo Corrida de Chefes", ("Novo modo", "Corrida de", "Chefes")),
                       ("JEFE RUSH", "Modo Jefe Rush", ("Nuevo modo", "Jefe Rush", "desbloqueado"))),
          "BossRushHard": (("CHEFES DIFÍCEIS", "Chefes do Difícil", ("Chefes", "do Difícil", "liberados")),
                           ("JEFES DIFÍCILES", "Jefes difíciles", ("Jefes", "difíciles", "liberados"))),
          "NightmareDifficulty": (("CHEFES: PESADELO", "Dificuldade Pesadelo", ("Dificuldade", "Pesadelo", "liberada")),
                                  ("JEFE RUSH PESADILLA", "Dificultad Pesadilla", ("Dificultad", "Pesadilla", "desbloqueada"))),
          "Hardcore": (("EXTREMO", "Dificuldade Extremo", ("Dificuldade", "Extremo", "liberada")),
                       ("EXTREMO", "Dificultad Extrema", ("Dificultad", "Extrema", "desbloqueada")))}
WORDS = (("LOCKED", "OBTAINED", "Unlocks:", "Unlocked:", ""), ("BLOQUEADA", "OBTIDA", "Libera:", "Liberado:", ""),
         ("BLOQUEADO", "OBTENIDO", "Desbloquea:", "Desbloqueado:", ""))
PROGRESS = (("Unlocked:", "of"), ("Liberadas:", "de"), ("Logros:", "de"))
TITLES = ("ACHIEVEMENTS", "CONQUISTAS", "LOGROS")


def _words(e, lang):
    """(name, its two hint lines, reward, the toast's three lines) in language number `lang`."""
    n = e["bit"]
    if n >= FIRST_ARENA:
        from .battle_menu import LOCKS
        kind, *arg = LOCKS[n - FIRST_ARENA]
        k = 11 + n - FIRST_ARENA
        name, reward, toast = ((e["name"], e["reward"], e["toast"]),
                               (f"ESTÁGIO BATALHA {k}", f"Estágio de Batalha {k}", ("Novo estágio", "Modo Batalha", f"Estágio {k}")),
                               (f"ESCENARIO BATALLA {k}", f"Escenario Batalla {k}", ("Nueva arena", "Modo Batalla", f"Escenario {k}")))[lang]
        return name, tuple(h.format(*arg) for h in _WIN[kind][lang]), reward, toast
    if not lang:
        return e["name"], e["hint"], e["reward"], e["toast"]
    hint = _HINTS[e["hint"]][lang - 1]
    if e["id"] in _MODES:
        name, reward, toast = _MODES[e["id"]][lang - 1]
        return name, hint, reward, toast
    last = ("liberado", "desbloqueado")[lang - 1]
    return e["name"], hint, e["reward"], (("Novo Bomber", "Nuevo Bomber")[lang - 1], e["toast"][1], e["toast"][2] if e["toast"][2] == "Bomber" else last)

# asm/modes.asm unlocks these: name (A_<name>) -> flag bit
BITS = dict(TINY=0, MECHA=1, MINER=2, KAMIKAZE=3, BIGBOMBER=4, BOOKWORM=5, COSSACK=6, GRAMPA=7, BONSABER=8,
            BOSSRUSH=9, HARDBOSS=10, NIGHTMARE=11, HARDCORE=12)

SRAM = 0x307F00
WRAM = 0x7FFD80               # docs/FREE_SPACE.md (+$00-$3F)
FLAGS = WRAM + 2              # word: bit n = entry n obtained (valid once the first frame read battery RAM)
SET = 5                       # the hack's graphics set (features/title.py)
ARR_FIRST = 10                # set 5 arrangements 10-12: the reset box (CANCEL / RESET SAVE selected, erased)
SCENE_MODE = 0x0B             # SB5's Options mode, freed (features/options.py)
CODE_REGIONS = ["wmap_f5", "free_c7_sheets", "free_c9_sheets", "free_d6", "c9", "objmap2", "music_fd", "c2", "sb1_f4"]
DATA_REGIONS = ["music_fd", "music_fe", "free_c7_sheets", "music_ff"] + title_music.SONG_ROOM


def char_locks():
    """{picker character: flag bit} of the characters an achievement unlocks."""
    return {e["char"]: e["bit"] for e in CATALOG if e.get("char") is not None}


# ---- toast ----------------------------------------------------------------
TOAST_W, TOAST_H = 160, 48
TOAST_X, TOAST_Y = 256 - TOAST_W - 8, 8        # Unity: anchored top right
NOTE_X, NOTE_Y = (256 - TOAST_W) // 2, 88      # the same on the black screen after a stage (note_*), slid down 3 x as far
NOTE_HOLD = 210                                # frames there (A / B / START: at once)
TOAST_HIDE = -(TOAST_H + 4)                    # Unity: hidden = shown + height + ToastPx(10)
TOAST_IN, TOAST_HOLD, TOAST_OUT = 24, 300, 20  # frames: Unity 0.16 s + an alpha fade; no alpha here, so a slide one can see
TOAST_TILE, TOAST_OAM, TOAST_PALS = 0x100, 88, (6, 7)
TITLE_RGB = (250, 230, 92)                     # Unity's titleColor (0.98, 0.90, 0.36)
SUBTITLE_RGB = (115, 222, 255)                 # subtitleColor (0.45, 0.87, 1)
OUTLINE_RGB = (28, 28, 28)                     # outlineColor (0.11)
OBJ_CHR = 0x6000


LOCK_HINTS = {6: ("CLEAR NORMAL GAME", "COMPLETE O JOGO NORMAL", "COMPLETA EL JUEGO NORMAL")}


def lock_hint(e, lang=0):
    """One line for the character select (Unity's SkinUnlockHintCatalog)."""
    if e["char"] in LOCK_HINTS:
        return LOCK_HINTS[e["char"]][lang]
    return " ".join(_words(e, lang)[1]).replace(" ON ANY DIFFICULTY", "").replace(" DIFFICULTY", "")


def _font(size=8, name="PressStart2P-Regular.ttf"):
    return ImageFont.truetype(os.path.join(ASSETS, name), size)


def text_mask(text, font=None):
    """Bool array (8 rows for PressStart2P 8) of the text, 1 bit per pixel, no anti-aliasing."""
    font = font or _font()
    m = font.getmask(text, mode="1")
    w, h = m.size
    a = np.array(m, dtype=np.uint8).reshape(h, w) > 0
    return a


def put_text(img, xy, text, rgb, outline=None, font=None, mask=None):
    """Draws `text` into an RGBA image (pixels), optional 1-pixel outline (8 neighbours); `mask` (bool array of
    the image) gets the pixels drawn."""
    a = text_mask(text, font)
    h, w = a.shape
    px = img.load()
    x0, y0 = xy

    def put(xx, yy, c):
        if 0 <= xx < img.width and 0 <= yy < img.height:
            px[xx, yy] = c + (255,)
            if mask is not None:
                mask[yy, xx] = True

    if outline is not None:
        o = np.zeros((h + 2, w + 2), bool)
        for dy in range(3):
            for dx in range(3):
                o[dy:dy + h, dx:dx + w] |= a
        for y in range(h + 2):
            for x in range(w + 2):
                if o[y, x]:
                    put(x0 + x - 1, y0 + y - 1, outline)
    for y in range(h):
        for x in range(w):
            if a[y, x]:
                put(x0 + x, y0 + y, rgb)
    return w


def wrap(text, width, font=None):
    """Lines of `text` (split at spaces) no wider than `width` pixels."""
    lines = [""]
    for w in text.split():
        t = (lines[-1] + " " + w).strip()
        if text_width(t, font) <= width or not lines[-1]:
            lines[-1] = t
        else:
            lines.append(w)
    return lines


def text_width(text, font=None):
    return text_mask(text, font).shape[1]


def to5c(rgb):
    return tuple((int(c) * 31 + 127) // 255 for c in rgb[:3])


def from5c(c):
    return tuple(v * 255 // 31 for v in c)


def reduce_colors(counts, n):
    """{5-bit color: pixels} -> {color: representative} with at most n representatives (merges the closest pair,
    weighted by the smaller count, until it fits)."""
    reps = {c: c for c in counts}
    groups = {c: [c] for c in counts}
    weight = dict(counts)
    w = np.array([3.0, 4.0, 2.0])
    while len(groups) > n:
        keys = list(groups)
        arr = np.array(keys, dtype=np.float64)
        wt = np.array([weight[k] for k in keys], dtype=np.float64)
        d = (((arr[:, None, :] - arr[None, :, :]) ** 2) * w).sum(-1) * np.minimum(wt[:, None], wt[None, :])
        np.fill_diagonal(d, np.inf)
        i, j = np.unravel_index(np.argmin(d), d.shape)
        a, b = keys[i], keys[j]
        keep, gone = (a, b) if weight[a] >= weight[b] else (b, a)
        groups[keep] += groups.pop(gone)
        weight[keep] += weight.pop(gone)
    for rep, members in groups.items():
        for c in members:
            reps[c] = rep
    return reps


def palette_of(colors):
    """15 colors -> 32 bytes of CGRAM (entry 0 = transparent)."""
    cols = [(0, 0, 0)] + list(colors)
    cols += [(0, 0, 0)] * (16 - len(cols))
    return b"".join(struct.pack("<H", bgr555(c)) for c in cols)


def obj_block_tiles(idx16):
    """16x16 index array -> 4 4bpp tiles (top left, top right, bottom left, bottom right)."""
    return [encode_4bpp(idx16[y:y + 8, x:x + 8]) for y in (0, 8) for x in (0, 8)]


class ObjArea:
    """16x16 sprite blocks laid out in VRAM double rows (block k uses tiles t, t+1, t+16, t+17)."""

    def __init__(self, areas):
        self.slots = [first + 32 * r + 2 * c for first, rows in areas for r in range(rows) for c in range(8)]
        self.areas = areas
        self.tiles = {}          # tile number -> 32 bytes
        self.lookup = {}         # 128 bytes of the block -> tile number
        self.used = 0

    def add(self, idx16):
        quad = obj_block_tiles(idx16)
        key = b"".join(quad)
        if key in self.lookup:
            return self.lookup[key]
        if self.used >= len(self.slots):
            raise BuildError(f"achievements: more than {len(self.slots)} sprite blocks")
        t = self.slots[self.used]
        self.used += 1
        for k, data in zip((0, 1, 16, 17), quad):
            self.tiles[t + k] = data
        self.lookup[key] = t
        return t

    def jobs(self):
        """[(first tile, bytes)] of each area's used part (contiguous, blanks in the holes)."""
        out = []
        for first, rows in self.areas:
            tiles = [t for t in self.tiles if first <= t < first + 32 * rows]
            if not tiles:
                continue
            last = max(tiles)
            out.append((first, b"".join(self.tiles.get(t, bytes(32)) for t in range(first, last + 1))))
        return out


def _rgba(path):
    return Image.open(path).convert("RGBA")


def _colors(img, box=None):
    a = np.asarray(img if box is None else img.crop(box), dtype=np.int32)
    out = {}
    for px in a.reshape(-1, 4):
        if px[3] >= 128:
            c = to5c(px)
            out[c] = out.get(c, 0) + 1
    return out


def _indices(img, reps, pal):
    """RGBA image -> index array in `pal` (colors via reps; transparent = 0)."""
    a = np.asarray(img, dtype=np.int32)
    h, w = a.shape[:2]
    idx = np.zeros((h, w), np.uint8)
    pos = {c: i + 1 for i, c in enumerate(pal)}
    for y in range(h):
        for x in range(w):
            if a[y, x, 3] >= 128:
                idx[y, x] = pos[reps[to5c(a[y, x])]]
    return idx


# ---- text (8x8 cells, one tile a character) -----------------------------------------------
LANGS = range(3)
CHARS = [" "] + sorted({c for g in LANGS for e in CATALOG for n, h, r, t in [_words(e, g)] for s in (n, r, *h, *t) for c in s}
                       | set("0123456789%" + "".join(w for p in WORDS + PROGRESS for w in p)) - {" "})
CODE_OF = {c: k for k, c in enumerate(CHARS)}


def codes(text, width):
    if len(text) > width:
        raise BuildError(f"achievements: {text!r} is over {width} characters")
    return bytes(CODE_OF[c] for c in text.ljust(width))


def glyph(ch):
    """8x8 bool array of PressStart2P (7x7, the last column and row free)."""
    out = np.zeros((8, 8), bool)
    if ch != " ":
        im = Image.new("1", (8, 8), 0)
        ImageDraw.Draw(im).text((0, 0), ch, font=_font(), fill=1)
        out = np.array(im, dtype=bool)
    return out


def text_tile(ch):
    """4bpp tile: 1 = the letter, 2 = its shadow (right, below)."""
    g = glyph(ch)
    sh = np.zeros((9, 9), bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1)):
        sh[dy:dy + 8, dx:dx + 8] |= g
    return encode_4bpp(np.where(g, 1, np.where(sh[:8, :8], 2, 0)).astype(np.uint8))


TG_ROWS = 10                                   # a toast letter: outline, 8 rows, outline


def toast_glyph(ch):
    """(mask, letter) bytes of the 10 rows of a letter with its outline (cut at its 8-pixel cell)."""
    g = glyph(ch)
    big = np.zeros((TG_ROWS, 10), bool)
    for dy in range(3):
        for dx in range(3):
            big[dy:dy + 8, dx:dx + 8] |= g
    mask = big[:, 1:9]
    let = np.zeros((TG_ROWS, 8), bool)
    let[1:9] = g
    pack = lambda a: bytes(int("".join("1" if v else "0" for v in r), 2) for r in a)
    return pack(mask), pack(let)


# The toast's OBJ tiles: rows 0-5 of its columns 6-19 at $100 + 16 * row (its texts, columns 6-18 of rows 1-4, are drawn
# over the background in WRAM TOAST_BUF by asm/achievements.asm toast_text), columns 0-5 in slots $160-$16F and $188,
# the icon in $180-$187 / $190-$197. Palette 6: 1 outline, 2 title, 3 subtitle, 4-15 the background.
TOAST_BUF = 0x7FE000                           # 4 rows x 13 tiles (stage-only WRAM, free on the title)
T_COL, T_COLS, T_ROW, T_ROWS = 6, 13, 1, 4
TOAST_LINES = (9, 20, 30)                      # each line's first pixel row


def icon_pictures(entry):
    """(32x32, 16x16) RGBA of an entry (Unity's UI/Unlocks Icons / Small)."""
    big, small = (_rgba(os.path.join(ASSETS, d, entry["id"] + ".png")) for d in ("icons", "small"))
    if big.size != (32, 32) or small.size != (16, 16):
        raise BuildError(f"achievements: the icons of {entry['id']} are not 32x32 / 16x16")
    return big, small


def icon_data(entry):
    """-> (index 32x32, index 16x16, 15 colors both share)."""
    big, small = icon_pictures(entry)
    counts = _colors(big)
    for c, n in _colors(small).items():
        counts[c] = counts.get(c, 0) + 3 * n
    reps = reduce_colors(counts, 15)
    pal = sorted(set(reps.values()))
    return _indices(big, reps, pal), _indices(small, reps, pal), pal


def toast_base():
    """-> (tiles {number: 32 bytes}, OAM records without the icon's, palette 6 colors, index 48x160)."""
    bg = _rgba(os.path.join(ASSETS, "ToastBackground.png"))
    if bg.size != (TOAST_W, TOAST_H):
        raise BuildError("achievements: ToastBackground.png is not 160x48")
    reps = reduce_colors(_colors(bg), 12)
    pal = sorted(set(reps.values()))
    idx = _indices(bg, reps, pal)
    idx = np.where(idx > 0, idx + 3, 0).astype(np.uint8)
    tiles, recs = {}, []
    left = [0x160 + 2 * k for k in range(8)] + [0x188]
    for by in range(3):
        for bx in range(10):
            t = 0x100 + 32 * by + 2 * bx - T_COL if bx >= 3 else left[3 * by + bx]
            for k, (dy, dx) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
                y, x = 16 * by + dy, 16 * bx + dx
                tiles[t + (0, 1, 16, 17)[k]] = encode_4bpp(idx[y:y + 8, x:x + 8])
            recs.append((16 * bx, 16 * by, t & 0xFF, 0x30 | TOAST_PALS[0] << 1 | t >> 8))
    return tiles, recs, [to5c(OUTLINE_RGB), to5c(TITLE_RGB), to5c(SUBTITLE_RGB)] + pal, idx


ICON_RECS = [(8 + 16 * (k & 1), 8 + 16 * (k >> 1), 0x80 + 2 * k, 0x31 | TOAST_PALS[1] << 1) for k in range(4)]


def toast_preview(entry, idx, pal, big, bigpal, lang=0):
    idx = idx.copy()
    for line, (text, y0) in enumerate(zip(_words(entry, lang)[3], TOAST_LINES)):
        for c, ch in enumerate(text):
            mask, let = toast_glyph(ch)
            for r in range(TG_ROWS):
                for b in range(8):
                    if mask[r] >> (7 - b) & 1:
                        idx[y0 - 1 + r, 8 * (T_COL + c) + b] = (3 if line else 2) if let[r] >> (7 - b) & 1 else 1
    out = Image.new("RGBA", (TOAST_W, TOAST_H))
    px = out.load()
    for y in range(TOAST_H):
        for x in range(TOAST_W):
            v = idx[y, x]
            if v:
                px[x, y] = from5c(pal[v - 1]) + (255,)
            if 8 <= x < 40 and 8 <= y < 40 and big[y - 8, x - 8]:
                px[x, y] = from5c(bigpal[big[y - 8, x - 8] - 1]) + (255,)
    return out


def ease_table(frames, start, end, smooth=False):
    """Unity's AnimateToast position: lerp(start, end, 1 - (1 - p)^3), p = t / frames, t = 1..frames.
    smooth: p^2 (3 - 2p) instead (the slide in: Unity's cubic moves a quarter of the way in the first frame and,
    without Unity's alpha fade, looked like a toast popping up; this one is seen coming down from the top)."""
    out = []
    for t in range(1, frames + 1):
        p = t / frames
        e = p * p * (3 - 2 * p) if smooth else 1 - (1 - p) ** 3
        out.append(round(start + (end - start) * e))
    return out


# ---- the scene (mode $0B) -------------------------------------------------------
# Unity's AchievementsMenu at 256x224 (its design units / 4), with an 8-pixel font: rows of 20 pixels, a taller
# detail box (its texts are two to three times Unity's size).
# All its text sits on the 8-pixel grid (one map cell a character, asm/achievements.asm draws it); the outlines and the rows'
# see-through bands sit 4 pixels off it, so two lines are centered in a row of 24.
PROG_CELL = (4, 4)                             # "Unlocked: nn of 13 ppp%"
BAR_CELL, BAR_CELLS = (7, 5), 18               # the bar: 18 cells, 6 pixels high
BAR = (55, 40, 201, 48)                        # x0, y0, x1, y1 (exclusive)
LIST = (18, 51, 238, 150)
ROW0_Y, ROW_H, ROWS = 52, 24, 4
CHECK_X, ICON_X, TEXT_X = 24, 44, 64
LIST_CELL, LIST_CHARS = (8, 7), 21             # a row's lines: map rows 7 + 3 k, 8 + 3 k
DETAIL = (18, 152, 238, 203)
DET_CELL, DET_CHARS = (7, 20), 22              # its lines: name, OBTAINED / LOCKED, -, "Unlocks:", reward
D_ICON_X, D_ICON_Y = 21, 162
CURSOR_LX, CURSOR_RX = 3, 238                  # the frames' left edges: the brackets just outside the list's frame
CURSOR_TOP, CURSOR_BOT = ROW0_Y - 10, ROW0_Y + ROW_H - 6   # top / bottom 16x16 halves: corners 2 px outside the row
CURSOR_SEQ, CURSOR_FRAMES = (0, 1, 2, 1), 6    # Unity itemSelectCursorFrameSequence, 0.1 s
SWAP_FRAMES = 120                              # Unity backgroundSwapInterval 2 s
TEXT = (245, 232, 184)                         # Unity's text color (0.96, 0.91, 0.72)
SEL_TEXT = (255, 242, 82)                      # the selected row's label (1, 0.95, 0.32)
PROG_RGB = (255, 230, 71)                      # (1, 0.9, 0.28)
PCT_RGB = (255, 247, 184)                      # (1, 0.97, 0.72)
GOLD = (242, 184, 13)                          # panel outlines (0.95, 0.72, 0.05)
DETAIL_GOLD = (255, 194, 20)                   # (1, 0.76, 0.08)
OBTAINED_RGB, LOCKED_RGB = (115, 255, 107), (255, 224, 61)
BLACK = (0, 0, 0)
LIST_BG = ((15, 14, 4), 0.72)
ROW_BG = (((48, 41, 8), 0.72), ((28, 23, 5), 0.72))
ROW_SEL = ((112, 87, 10), 0.84)
DETAIL_BG = ((51, 46, 28), 0.92)
BAR_BG = ((15, 14, 4), 0.82)
BAR_FILL = ((255, 199, 20), 0.95)
# VRAM (words) and CGRAM of the scene
# All below $4000: the title (mode 2, back from the scene) reloads its BG1 / BG2 but not its BG3 (map $4000-$47FF,
# tiles $5000-$5FFF: the menu text, PUSH START).
SC_BG1_CHR, SC_BG2_CHR = 0x0000, 0x1000        # BG12NBA $10
SC_BG1_MAP = 0x3400                            # 32x32: one map per state, sent at the start
SC_BG2_MAPS = (0x3800, 0x3C00)                 # the two background pictures (BG2SC swaps them)
SC_KEEP = (0x4000, 0x6000)                     # the title's BG3: never written by the scene
SC_BG2_PALS = 3                                # BG palettes 0-2 = the background, 3-7 = BG1
SC_CURSOR_TILE = 0x0C0                         # OBJ $6C00: the cursor's 3 frames (2 blocks each). Not tiles $00-$17 nor
SC_SMALL_TILE, SC_BIG_TILE = 0x0E0, 0x180       # the entries' icons: 8 of 16x16 a double row; the selected one's 32x32 (as the
                                               # toast's: sent when the selection changes)
SC_ICON_PAL = 2                                # OBJ palettes 2-5: the 4 rows' icons (the detail's is its row's)
SC_TEXT_PALS = 4                               # BG palettes 4-7: text, selected, obtained, locked
SC_CURSOR_PAL = 1                              # OBJ palette 0: SB5's title cursor object still runs in the scene and
SC_OAM = 0                                     # loads its own tiles / colors there (the cursor turned to black gears)
# The panels' fills are see-through (Unity: alpha over the background, which swaps every 2 s): BG1 holds only what
# is opaque (outlines, text, icons, the bar's fill); BG2 is darkened under the panels by color math (fixed color,
# per line by HDMA channel 6 on CGADSUB / COLDATA, inside color window 1, its left / right per line by channel 7).
SC_HDMA_MATH, SC_HDMA_WIN = 6, 7


TITLE_ROWS = 5                                 # map rows the screen's title is in (its plate): sent again for each language


def bg_frames(lang=0):
    """The two background pictures (Unity's MenuBackgroundGenerator, its yellow ones) with the title in a language."""
    from .. import menubg
    return [Image.fromarray(np.dstack([menubg.compose("Achievements", "top", TITLES[lang], alt), np.full((224, 256), 255)]).astype(np.uint8), "RGBA")
            for alt in (False, True)]


def checkbox(checked):
    """Unity's CreateCheckboxSprite (32x32) at 16x16: its rectangles halved."""
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    px = img.load()

    def fill(x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if 0 <= xx < 32 and 0 <= yy < 32:
                    px[xx, 31 - yy] = c          # Unity's y goes up

    def rect(x, y, w, h, c):
        fill(x, y, w, 1, c)
        fill(x, y + h - 1, w, 1, c)
        fill(x, y, 1, h, c)
        fill(x + w - 1, y, 1, h, c)

    def line(x0, y0, x1, y1, c, th):
        n = max(abs(x1 - x0), abs(y1 - y0))
        for i in range(n + 1):
            x = round(x0 + (x1 - x0) * i / n)
            y = round(y0 + (y1 - y0) * i / n)
            fill(x - th // 2, y - th // 2, th, th, c)

    shadow, dark = (8, 6, 3, 255), (18, 14, 4, 255)
    gold, bright = (255, 199, 20, 255), (255, 242, 87, 255)
    check, check_sh = (107, 255, 92, 255), (5, 31, 5, 255)
    fill(3, 2, 27, 26, shadow)
    fill(2, 4, 26, 26, gold)
    fill(5, 7, 20, 20, dark)
    rect(4, 6, 22, 22, bright)
    if checked:
        line(9, 15, 13, 11, check_sh, 3)
        line(13, 11, 23, 22, check_sh, 3)
        line(8, 16, 12, 12, check, 3)
        line(12, 12, 22, 23, check, 3)
    return img.resize((16, 16), Image.NEAREST)


class Canvas:
    """The scene's BG1 layer drawn over the first background picture: RGB pixels + the mask of what it drew."""

    def __init__(self, base):
        self.img = base.convert("RGBA").copy()
        self.mask = np.zeros((224, 256), bool)

    def blend(self, x0, y0, x1, y1, rgb, alpha):
        a = np.asarray(self.img, dtype=np.float64).copy()
        a[y0:y1, x0:x1, :3] = a[y0:y1, x0:x1, :3] * (1 - alpha) + np.array(rgb) * alpha
        self.img = Image.fromarray(np.clip(np.round(a), 0, 255).astype(np.uint8), "RGBA").copy()
        self.mask[y0:y1, x0:x1] = True

    def fill(self, x0, y0, x1, y1, rgb):
        self.blend(x0, y0, x1, y1, rgb, 1.0)

    def frame(self, x0, y0, x1, y1, rgb):
        self.fill(x0, y0, x1, y0 + 1, rgb)
        self.fill(x0, y1 - 1, x1, y1, rgb)
        self.fill(x0, y0, x0 + 1, y1, rgb)
        self.fill(x1 - 1, y0, x1, y1, rgb)

    def panel(self, box, color, outline):
        """The outline (BG1); the fill is color math on BG2 (math_bands)."""
        self.frame(*box, outline)

    def text(self, xy, t, rgb, outline=BLACK):
        return put_text(self.img, xy, t, rgb, outline, mask=self.mask)

    def paste(self, pic, xy):
        self.img.alpha_composite(pic, xy)
        a = np.asarray(pic)[..., 3] >= 128
        x, y = xy
        self.mask[y:y + pic.height, x:x + pic.width] |= a

    def layer(self):
        """RGBA with only what was drawn (the rest transparent: BG2 shows)."""
        a = np.asarray(self.img).copy()
        a[..., 3] = np.where(self.mask, 255, 0)
        return Image.fromarray(a, "RGBA")


def scene_picture(base):
    """The BG1 layer without its texts (RGBA 256x224): outlines and the empty bar."""
    c = Canvas(base)
    c.panel(BAR, BAR_BG, GOLD)
    c.panel(LIST, LIST_BG, GOLD)
    c.panel(DETAIL, DETAIL_BG, DETAIL_GOLD)
    return c.layer()


def math_bands(n_entries, sel=0):
    """The see-through fills: [(y0, y1, x0, x1, (rgb, alpha))] in picture rows / columns (exclusive ends); a
    line has one fill (one fixed color): a row's covers the list inside its outline."""
    out = [(BAR[1] + 1, BAR[3] - 1, BAR[0] + 1, BAR[2] - 1, BAR_BG)]
    lx0, ly0, lx1, ly1 = LIST
    y = ly0 + 1
    for k in range(min(ROWS, n_entries)):
        ry = ROW0_Y + ROW_H * k
        out.append((y, ry, lx0 + 1, lx1 - 1, LIST_BG))
        out.append((ry, ry + ROW_H, lx0 + 1, lx1 - 1, ROW_SEL if k == sel else ROW_BG[k % 2]))
        y = ry + ROW_H
    if y < ly1 - 1:
        out.append((y, ly1 - 1, lx0 + 1, lx1 - 1, LIST_BG))
    dx0, dy0, dx1, dy1 = DETAIL
    out.append((dy0 + 1, dy1 - 1, dx0 + 1, dx1 - 1, DETAIL_BG))
    return [b for b in out if b[1] > b[0]]


def snes_math(c5, mode, f5):
    """The S-PPU's color math of one channel (5-bit main color, fixed color f5): mode = (subtract, half)."""
    sub, half = mode
    v = np.maximum(c5 - f5, 0) if sub else c5 + f5
    return v >> 1 if half else np.minimum(v, 31)


def fit_math(bg5, rgb, alpha):
    """Best (subtract, half) mode and fixed color for these BG2 pixels (N x 3, 5-bit) to look like Unity's
    alpha blend; two COLDATA writes: one value for two channels, one for the third.
    -> (mode, (r, g, b), group: the channel that has its own value)."""
    p8 = bg5 * 255 / 31
    target = p8 * (1 - alpha) + np.array(rgb) * alpha
    best = None
    for mode in ((True, True), (True, False), (False, True), (False, False)):
        err = np.array([[(((snes_math(bg5[:, ch], mode, f) * 255 / 31) - target[:, ch]) ** 2).sum()
                         for f in range(32)] for ch in range(3)])            # [channel][f]
        for alone in range(3):
            pair = [ch for ch in range(3) if ch != alone]
            fp = int(np.argmin(err[pair[0]] + err[pair[1]]))
            fa = int(np.argmin(err[alone]))
            e = err[pair[0]][fp] + err[pair[1]][fp] + err[alone][fa]
            if best is None or e < best[0]:
                f = [fp] * 3
                f[alone] = fa
                best = (e, mode, tuple(f), alone)
    return best[1:]


def math_setup(frames, n_entries, sel=0):
    """[(y0, y1, x0, x1, mode, fixed, alone)] fitted on both background pictures."""
    out = []
    for y0, y1, x0, x1, (rgb, alpha) in math_bands(n_entries, sel):
        px = np.concatenate([np.asarray(f.convert("RGB"), dtype=np.int64)[y0:y1, x0:x1].reshape(-1, 3) for f in frames])
        mode, fixed, alone = fit_math(px >> 3, rgb, alpha)
        out.append((y0, y1, x0, x1, mode, fixed, alone))
    return out


def apply_math(img, setup):
    """A background picture (RGBA, as the S-PPU shows it: 5-bit colors) with the fills' math."""
    a = np.asarray(img, dtype=np.int64).copy()
    for y0, y1, x0, x1, mode, fixed, _ in setup:
        part = a[y0:y1, x0:x1, :3] >> 3
        for ch in range(3):
            part[..., ch] = snes_math(part[..., ch], mode, fixed[ch])
        a[y0:y1, x0:x1, :3] = part << 3 | part >> 2
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def hdma_tables(setup, vshift=1):
    """HDMA tables (window: WH0 / WH1; math: CGADSUB x 2, COLDATA x 2) for screen lines 0-224; picture row r shows
    on line r + vshift (the scene's V scroll is -1)."""
    win, math = [], []
    for line in range(225):
        row = line - vshift
        band = next((b for b in setup if b[0] <= row < b[1]), None)
        if band is None:
            win.append(bytes([0xFF, 0x00]))
            math.append(bytes([0, 0, 0xE0, 0xE0]))
            continue
        y0, y1, x0, x1, (sub, half), fixed, alone = band
        cg = 0x02 | (0x80 if sub else 0) | (0x40 if half else 0)       # BG2 only
        pair = [ch for ch in range(3) if ch != alone][0]
        win.append(bytes([x0, x1 - 1]))
        math.append(bytes([cg, cg, 0xE0 | fixed[pair], (0x20 << alone) | fixed[alone]]))

    def rle(vals):
        out, k = bytearray(), 0
        while k < len(vals):
            n = 1
            while k + n < len(vals) and vals[k + n] == vals[k] and n < 127:
                n += 1
            out += bytes([n]) + vals[k]
            k += n
        return bytes(out + b"\x00")

    return rle(win), rle(math)


def cursor_frames():
    """3 frames (16x32 RGBA) of Unity's item cursor (Cursor.png 48x32: the left one; the right one is it
    mirrored)."""
    sheet = _rgba(os.path.join(ASSETS, "Cursor.png"))
    if sheet.size != (48, 32):
        raise BuildError("achievements: Cursor.png is not 48x32")
    return [sheet.crop((16 * f, 0, 16 * f + 16, 32)) for f in range(3)]


# ---- BG encoding -------------------------------------------------------------------
def _tile_sets(img):
    """{(tx, ty): {color: pixels}} of the opaque pixels of each 8x8 cell."""
    a = np.asarray(img, dtype=np.int32)
    out = {}
    for ty in range(a.shape[0] // 8):
        for tx in range(a.shape[1] // 8):
            cell = a[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8].reshape(-1, 4)
            cs = {}
            for p in cell:
                if p[3] >= 128:
                    k = to5c(p)
                    cs[k] = cs.get(k, 0) + 1
            if cs:
                out[(tx, ty)] = cs
    return out


def partition(cellsets, npal, what):
    """Cells' color counts -> (palette index per cell, [15 colors] per palette, reps per palette): greedy on the
    largest sets; a palette past 15 colors merges its closest ones (pixel-weighted)."""
    keys = sorted(cellsets, key=lambda k: -len(cellsets[k]))
    pals, counts, where = [], [], {}
    for k in keys:
        cs = set(cellsets[k])
        best, grow = None, None
        for i, p in enumerate(pals):
            u = len(p | cs)
            if u <= 15 and (best is None or u - len(p) < grow):
                best, grow = i, u - len(p)
        if best is None:
            if len(pals) < npal:
                pals.append(set())
                counts.append({})
                best = len(pals) - 1
            else:
                best = min(range(len(pals)), key=lambda i: len(pals[i] | cs))
        pals[best] |= cs
        for col, n in cellsets[k].items():
            counts[best][col] = counts[best].get(col, 0) + n
        where[k] = best
    reps = [reduce_colors(cn, 15) for cn in counts]
    colors = [sorted(set(r.values())) for r in reps]
    merged = sum(max(0, len(p) - 15) for p in pals)
    return where, colors, reps, merged


def _nearest(c, pal):
    w = np.array([3.0, 4.0, 2.0])
    arr = np.array(pal, dtype=np.float64)
    d = (((arr - np.array(c)) ** 2) * w).sum(-1)
    return int(np.argmin(d))


def encode_layers(images, npal, pal_base, what, priority=False):
    """RGBA 256x224 pictures of one BG layer (transparent = index 0) -> (4bpp tiles, [map words] per picture,
    [colors] per palette, merged colors). Tiles are shared between the pictures (flips included)."""
    sets = {}
    for n, img in enumerate(images):
        for k, cs in _tile_sets(img).items():
            sets[(n,) + k] = cs
    where, colors, reps, merged = partition(sets, npal, what)
    tiles, lookup = [bytes(32)], {bytes(32): (0, 0)}
    maps = []
    for n, img in enumerate(images):
        a = np.asarray(img, dtype=np.int32)
        words = []
        for ty in range(32):
            for tx in range(32):
                if (n, tx, ty) not in where:
                    words.append(0)
                    continue
                p = where[(n, tx, ty)]
                pal = colors[p]
                pos = {col: i + 1 for i, col in enumerate(pal)}
                cell = a[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
                idx = np.zeros((8, 8), np.uint8)
                for y in range(8):
                    for x in range(8):
                        px = cell[y, x]
                        if px[3] >= 128:
                            col = reps[p].get(to5c(px))
                            idx[y, x] = pos[col] if col in pos else _nearest(to5c(px), pal) + 1
                found = None
                for flip, v in ((0, idx), (0x4000, idx[:, ::-1]), (0x8000, idx[::-1, :]), (0xC000, idx[::-1, ::-1])):
                    d = encode_4bpp(np.ascontiguousarray(v))
                    if d in lookup:
                        found = lookup[d][0] | flip
                        break
                if found is None:
                    d = encode_4bpp(idx)
                    lookup[d] = (len(tiles), 0)
                    found = len(tiles)
                    tiles.append(d)
                words.append(found | (pal_base + p) << 10 | (0x2000 if priority else 0))
        maps.append(words)
    if len(tiles) > 1024:
        raise BuildError(f"achievements: {what} needs {len(tiles)} tiles (1024 at most)")
    return tiles, maps, colors, merged


def render(tiles, words, colors, pal_base, rows=28):
    """Decodes a map back to RGBA (preview / QA)."""
    out = np.zeros((rows * 8, 256, 4), np.uint8)
    for ty in range(rows):
        for tx in range(32):
            w = words[ty * 32 + tx]
            t, p = w & 0x3FF, (w >> 10 & 7) - pal_base
            d = tiles[t]
            for y in range(8):
                b = [d[2 * y], d[2 * y + 1], d[16 + 2 * y], d[17 + 2 * y]]
                for x in range(8):
                    v = sum((b[k] >> (7 - x) & 1) << k for k in range(4))
                    if v:
                        xx = 7 - x if w & 0x4000 else x
                        yy = 7 - y if w & 0x8000 else y
                        out[ty * 8 + yy, tx * 8 + xx] = from5c(colors[p][v - 1]) + (255,)
    return Image.fromarray(out, "RGBA")


def _obj_rows(blocks_per_row, tiles_of):
    """OBJ tile rows: tiles_of = [(slot tile offset, index picture)] -> bytes of the whole area."""
    out = {}
    for t, idx in tiles_of:
        h, w = idx.shape
        for y in range(0, h, 8):
            for x in range(0, w, 8):
                out[t + 2 * y + x // 8] = encode_4bpp(np.ascontiguousarray(idx[y:y + 8, x:x + 8]))
    return b"".join(out.get(t, bytes(32)) for t in range(32 * ((max(out) + 32) // 32)))


def scene_data():
    """Everything the scene uploads (pure data)."""
    frames = bg_frames()
    bt, bmaps, bcols, bmerged = encode_layers(frames + [f for g in LANGS[1:] for f in bg_frames(g)], SC_BG2_PALS, 0, "the background")
    for k in range(2, len(bmaps)):
        if bmaps[k][32 * TITLE_ROWS:] != bmaps[k & 1][32 * TITLE_ROWS:]:
            raise BuildError("achievements: a language's title is not in the first rows of the background")
    setups = [math_setup(frames, len(CATALOG), k) for k in range(ROWS)]
    hdma = [hdma_tables(x) for x in setups]
    # BG1's own tiles: outlines (palette 3, with the checkboxes' and the bar's colors), then the boxes, the bar, the letters
    fixed = Image.new("RGBA", (256, 224), (0, 0, 0, 0))
    fixed.alpha_composite(checkbox(False), (0, 208))
    fixed.alpha_composite(checkbox(True), (16, 208))
    for x in range(9):                                    # bar cells filled 0-8 pixels
        if x:
            fixed.paste(BAR_FILL[0] + (255,), (32 + 8 * x, 209, 32 + 9 * x, 215))
        fixed.paste(GOLD + (255,), (32 + 8 * x, 208, 40 + 8 * x, 209))
        fixed.paste(GOLD + (255,), (32 + 8 * x, 215, 40 + 8 * x, 216))
    ft, fmaps, fcols, fmerged = encode_layers([scene_picture(frames[0]), fixed], 1, SC_BG2_PALS, "the panels", priority=True)
    fmap = list(fmaps[0])
    at = lambda x, y: fmaps[1][32 * y + x]
    boxes = [[at(2 * v + c, 26 + r) for r in (0, 1) for c in (0, 1)] for v in (0, 1)]      # 2 x (top 2, bottom 2) words
    bar = [at(4 + k, 26) for k in range(9)]
    font = len(ft)
    ft = ft + [text_tile(c) for c in CHARS]
    word = lambda ch, pal=SC_TEXT_PALS: font + CODE_OF[ch] | pal << 10 | 0x2000

    def put(m, xy, text, pal):
        for k, ch in enumerate(text):
            m[32 * xy[1] + xy[0] + k] = word(ch, pal) if ch != " " else 0
    n = len(CATALOG)
    prog = [f"{a:<10}   {b} {n}".ljust(DET_CHARS) for a, b in PROGRESS]
    pct = [f"{round(100 * k / n)}%".rjust(4) for k in range(n + 1)]
    bars = []
    for k in range(n + 1):
        w = round(8 * BAR_CELLS * k / n)
        bars.append([bar[max(0, min(8, w - 8 * c))] for c in range(BAR_CELLS)])
    dark = lambda c: [c, BLACK]
    pals = b"".join(palette_of(c) for c in bcols) + bytes(32 * (SC_BG2_PALS - len(bcols)))
    pals += palette_of(fcols[0]) + b"".join(palette_of([to5c(x) for x in dark(c)]) for c in (TEXT, SEL_TEXT, OBTAINED_RGB, LOCKED_RGB))
    pals = b"\x00\x00" + pals[2:]                          # backdrop (CGRAM 0): black
    # the cursor: OBJ palette 1, 3 frames x 2 blocks
    cur = cursor_frames()
    counts = {}
    for f in cur:
        for k, v in _colors(f).items():
            counts[k] = counts.get(k, 0) + v
    reps = reduce_colors(counts, 15)
    cpal = sorted(set(reps.values()))
    area = ObjArea([(SC_CURSOR_TILE, 1)])
    ctiles = []
    for f in cur:
        idx = _indices(f, reps, cpal)
        ctiles.append([area.add(idx[0:16]), area.add(idx[16:32])])
    icons = [icon_data(e) for e in CATALOG]
    small = _obj_rows(8, [(32 * (k // 8) + 2 * (k % 8), s) for k, (_, s, _) in enumerate(icons)])
    big = _obj_rows(2, [(32 * (k // 2) + 8 * (k % 2) + 32 * 0 + 2 * b, i[16 * (b >> 1):16 * (b >> 1) + 16, 16 * (b & 1):16 * (b & 1) + 16])
                        for k, (i, _, _) in enumerate(icons) for b in range(4)])
    if len(small) > 32 * (SC_BIG_TILE - SC_SMALL_TILE):
        raise BuildError("achievements: too many icons for the scene's sprites")
    d = dict(bg_tiles=b"".join(bt), bg_maps=bmaps, fg_tiles=b"".join(ft), fg_map=fmap, pals=pals, cursor_pal=palette_of(cpal),
             cursor_tiles=ctiles, obj=area.jobs(), small=small, big=big, icons=icons, counts=(len(bt), len(ft)),
             merged=(bmerged, fmerged), hdma=hdma, boxes=boxes, bars=bars, pct=pct, font=font, prog=prog)

    def shot(flags, sel, fr=0, lang=0):
        """The scene as the S-PPU shows it (the asm's drawing repeated here: preview, QA)."""
        top = max(0, min(sel - 1, n - ROWS))
        m = list(fmap)
        got = [bool(flags >> k & 1) for k in range(n)]
        put(m, PROG_CELL, prog[lang][:18], SC_TEXT_PALS + 1)
        put(m, (PROG_CELL[0] + 10, PROG_CELL[1]), str(sum(got)).rjust(2), SC_TEXT_PALS + 1)
        put(m, (PROG_CELL[0] + 19, PROG_CELL[1]), pct[sum(got)], SC_TEXT_PALS + 1)
        for c in range(BAR_CELLS):
            m[32 * BAR_CELL[1] + BAR_CELL[0] + c] = bars[sum(got)][c]
        for r in range(ROWS):
            hint, y = _words(CATALOG[top + r], lang)[1], LIST_CELL[1] + 3 * r
            for j in (0, 1):
                m[32 * (y + j) + 3:32 * (y + j) + 5] = boxes[got[top + r]][2 * j:2 * j + 2]
                put(m, (LIST_CELL[0], y + j), hint[j].ljust(LIST_CHARS), SC_TEXT_PALS + (top + r == sel))
        name, _, reward, _ = _words(CATALOG[sel], lang)
        for r, (t, p) in enumerate(((name, 1), (WORDS[lang][got[sel]], 3 - got[sel]), ("", 0), (WORDS[lang][2 + got[sel]], 0), (reward, 0))):
            put(m, (DET_CELL[0], DET_CELL[1] + r), t.ljust(DET_CHARS), SC_TEXT_PALS + p)
        img = apply_math(render(bt, bmaps[2 * lang + fr], bcols, 0), setups[sel - top])
        img.alpha_composite(render(ft, m, fcols + [[to5c(x) for x in dark(c)] for c in (TEXT, SEL_TEXT, OBTAINED_RGB, LOCKED_RGB)],
                                   SC_BG2_PALS))

        def spr(idx, pal, x0, y0, lit):
            for y in range(idx.shape[0]):
                for x in range(idx.shape[1]):
                    if idx[y, x]:
                        img.putpixel((x0 + x, y0 + y), from5c([v if lit else v >> 1 for v in pal[idx[y, x] - 1]]) + (255,))
        for r in range(ROWS):
            b, s, p = icons[top + r]
            spr(s, p, ICON_X, ROW0_Y + 4 + ROW_H * r, got[top + r])
        spr(icons[sel][0], icons[sel][2], D_ICON_X, D_ICON_Y, got[sel])
        for x, f in ((CURSOR_LX, cur[0]), (CURSOR_RX, cur[0].transpose(Image.FLIP_LEFT_RIGHT))):
            img.alpha_composite(f.crop((0, 0, 16, 16)), (x, CURSOR_TOP + ROW_H * (sel - top)))
            img.alpha_composite(f.crop((0, 16, 16, 32)), (x, CURSOR_BOT + ROW_H * (sel - top)))
        return img
    d["shot"] = shot
    d["previews"] = [shot(0, 0), shot((1 << n) - 1, 5, 0, 1), shot(0x245, 24, 0, 2), shot(0x245, 2, 1)]
    return d


# ---- RESET SAVE (BG3 over the dimmed title) --------------------------------------------
# The title's BG3 colors (CGRAM 0-3 as SB5's title leaves them: checked by tools/ach_check.py): backdrop, near
# black, cream, orange.
BG3_CGRAM = (0x3C20, 0x0004, 0x73FF, 0x129F)
BG3_TILES = [(0x001, 0x0A0)]                   # free BG3 tiles on the title (tile 0 = blank; from $A0 on features/language.py's)
BG3_CHR = 0x5000
RESET_BOX = (2, 4, 28, 19)                     # BG3 cells: x, y, w, h (covers PUSH START and the menu)
# the box's texts per language (Unity's GameTextDatabase, and what this ROM erases)
RESET_LINES = {
    "en": [(6, "ERASE ALL SAVE DATA?", 3), (8, "ALL NORMAL GAME FILES", 2), (9, "UNLOCKED CHARACTERS", 2), (10, "ACHIEVEMENTS", 2)],
    "pt": [(6, "APAGAR TODOS OS DADOS?", 3), (8, "TODOS OS ARQUIVOS", 2), (9, "PERSONAGENS LIBERADOS", 2), (10, "CONQUISTAS", 2)],
    "es": [(6, "¿BORRAR TODOS LOS DATOS?", 3), (8, "TODAS LAS PARTIDAS", 2), (9, "PERSONAJES LIBERADOS", 2), (10, "LOGROS", 2)]}
RESET_DONE_FRAMES = 120
LOCKED_BOX = (5, 23, 22, 2)
LOCKED_LINES = {"en": ("UNLOCKED BY CLEARING", "NORMAL GAME"), "pt": ("LIBERADO AO COMPLETAR", "O JOGO NORMAL"),
                "es": ("SE DESBLOQUEA AL", "COMPLETAR JUEGO NORMAL")}
LOCKED_PAL = 7                 # the title's BG3 palette with a dark and a red (options.red_ok)


def bg3_colors():
    return [((c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31) for c in BG3_CGRAM]


def reset_picture(state, lang="en"):
    """BG3 color index array (224 x 256) of the reset box: state 0 / 1 = CANCEL / RESET SAVE selected, 2 = done."""
    idx = np.zeros((224, 256), np.uint8)
    bx, by, bw, bh = RESET_BOX
    x0, y0, x1, y1 = 8 * bx, 8 * by, 8 * (bx + bw), 8 * (by + bh)
    idx[y0:y1, x0:x1] = 1
    idx[y0 + 2, x0 + 2:x1 - 2] = idx[y1 - 3, x0 + 2:x1 - 2] = 2
    idx[y0 + 2:y1 - 2, x0 + 2] = idx[y0 + 2:y1 - 2, x1 - 3] = 2

    def line(row, text, color):
        m = text_mask(text)
        x = 8 * ((32 - len(text)) // 2)
        idx[8 * row:8 * row + m.shape[0], x:x + m.shape[1]][m] = color

    if state == 2:
        line(11, texts.t("Title", "SaveDataErased", lang), 2)
    else:
        for row in RESET_LINES[lang] + [(12, texts.t("Title", "ResetPermanent", lang), 3)]:
            line(*row)
        # (Unity: RESET_SAVE_IDX_CANCEL = 0)
        for k, (row, text, color) in enumerate(((15, texts.t("Title", "Cancel", lang), 2), (17, texts.t("Title", "ResetSave", lang), 3))):
            line(row, f"> {text} <" if k == state else text, color)
    return idx


def bg3_encode(idx, box, tiles):
    """Cells of `box` -> arrangement words; new 2bpp tiles into `tiles` {data: number}."""
    bx, by, bw, bh = box
    free = [t for lo, hi in BG3_TILES for t in range(lo, hi)]
    words = []
    for ty in range(by, by + bh):
        for tx in range(bx, bx + bw):
            cell = idx[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            data = bytearray(16)
            for y in range(8):
                for x in range(8):
                    v = int(cell[y, x])
                    data[2 * y] |= (v & 1) << (7 - x)
                    data[2 * y + 1] |= (v >> 1 & 1) << (7 - x)
            data = bytes(data)
            if not any(data):
                words.append(0x2000)
                continue
            if data not in tiles:
                if len(tiles) >= len(free):
                    raise BuildError("achievements: the reset box needs more BG3 tiles than the title has free")
                tiles[data] = free[len(tiles)]
            words.append(0x2000 | tiles[data])
    return words


PREP = {}


def locked_picture(lang="en"):
    """GAME MODES' message for the locked BOSS RUSH (GameTextDatabase BossRushLocked): red on a dark band."""
    idx = np.zeros((224, 256), np.uint8)
    bx, by, bw, bh = LOCKED_BOX
    idx[8 * by - 1:8 * (by + bh), 8 * bx:8 * (bx + bw)] = 1
    for k, text in enumerate(LOCKED_LINES[lang]):
        m = text_mask(text)
        x, y = 8 * ((32 - len(text)) // 2), 8 * (by + k)
        idx[y:y + m.shape[0], x:x + m.shape[1]][m] = 3
    return idx


def prepare():
    tiles = {}
    for lang in texts.LANGS:
        words = [bg3_encode(reset_picture(s, lang), RESET_BOX, tiles) for s in range(3)]
        words.append([w | LOCKED_PAL << 10 for w in bg3_encode(locked_picture(lang), LOCKED_BOX, tiles)])
        PREP[lang] = words
    PREP.update(reset_words=PREP["en"], reset_tiles=sorted(((t, d) for d, t in tiles.items())))
    return PREP


def locked_arrangement(arrangement, lang):
    bx, by, bw, bh = LOCKED_BOX
    return arrangement(bw, bh, bx, by, PREP[lang][3])


def arrangements(arrangement, lang="en"):
    """Set 5 arrangements ARR_FIRST.. (the reset box: CANCEL, RESET SAVE, erased), for title.py's table."""
    if not PREP:
        prepare()
    bx, by, bw, bh = RESET_BOX
    return [arrangement(bw, bh, bx, by, w) for w in PREP[lang][:3]]


def _bg3_jobs(bg3):
    """[(vram word, bytes)] for the BG3 tiles (runs of consecutive tile numbers)."""
    out, run = [], None
    for t, d in bg3:
        if run and t == run[0] + len(run[1]) // 16:
            run[1] += d
        else:
            run = [t, bytearray(d)]
            out.append(run)
    return [(BG3_CHR + 8 * t, bytes(b)) for t, b in out]


# ---- locked characters in the picker ---------------------------------------------------
def locked_portrait(grid, pal_of_tile, palettes, k=0.38):
    """A portrait at rest (RGB grid 32x32, None = transparent) darkened, in its own tiles' palettes:
    -> index array (32x32) for the same palette per tile (features/picker.py)."""
    idx = np.zeros((32, 32), np.uint8)
    for y in range(32):
        for x in range(32):
            v = grid[y][x]
            if v is None:
                continue
            t = (y // 8) * 4 + x // 8
            pal = [to5c(c) for c in palettes[pal_of_tile[t]]]
            dark = to5c(tuple(int(ch * k) for ch in v))
            idx[y, x] = _nearest(dark, pal) + 1
    return idx


# ---- build -------------------------------------------------------------------
def _sram_init_ok(rom):
    """SB5's battery RAM initialisation ($C0:4804, JSR'd by the boot check $C0:4795 with DB = $C0, M/X 8-bit:
    signature, files cleared, their defaults and checks) and an RTL in bank $C0 ($C0:47CF) to return through."""
    if bytes(rom[off(0xC047B7):off(0xC047C6)]) != bytes.fromhex("A9 01 8F 00 60 30 20 04 48 A9 00 8F 00 60 30"):
        raise BuildError("achievements: SB5's battery RAM init call is not at $C0:47B7")
    if rom[off(0xC047CF)] != 0x6B:
        raise BuildError("achievements: no RTL at $C0:47CF")


def apply(rb, music, out_dir):
    """Allocates the data and asm/achievements.asm; hooks $C0:0B54 (after the pad reader). Returns the symbols
    (ach_tick / ach_nmi / ach_op for coop.py / picker.py) and the scene's mode record."""
    if any(e["bit"] != k for k, e in enumerate(CATALOG)):
        raise BuildError("achievements: entry n must be flag bit n (the toast tables are per entry)")
    if not PREP:
        prepare()
    _sram_init_ok(rb.d)
    sc = scene_data()
    # data: one table blob (bank-bound reads: everything the code indexes sits in its bank)
    jobs = bytearray()
    starts = {}

    def big(data, label):
        src = rb.alloc(DATA_REGIONS, data, f"achievements: {label} ({len(data)} bytes)")
        if (src & 0xFFFF) + len(data) > 0x10000:
            raise BuildError("achievements: a transfer crosses a bank")
        return src

    def add_jobs(name, items):
        starts[name] = len(jobs)
        for vram, data in items:
            src = big(data, f"{name} to VRAM ${vram:04X}")
            jobs.extend(src.to_bytes(3, "little") + vram.to_bytes(2, "little") + len(data).to_bytes(2, "little"))
        jobs.extend(bytes(7))                     # size 0 ends the list

    # the toast's icon on the title is always TinyBomber's (the cheat): in ROM; the others are packed with the scene
    icon0 = big(sc["big"][:256] + sc["big"][512:768], "Tiny Bomber's icon 32x32")
    ttiles, trecs, tpal, tidx = toast_base()
    text_cells = {0x100 + 16 * r + c for r in range(T_ROW, T_ROW + T_ROWS) for c in range(T_COLS)}
    runs_ = []
    for t in sorted(set(ttiles) - text_cells):
        if runs_ and t == runs_[-1][0] + len(runs_[-1][1]) // 32:
            runs_[-1][1].extend(ttiles[t])
        else:
            runs_.append([t, bytearray(ttiles[t])])
    fixed = [(big(bytes(d), "toast background"), OBJ_CHR + 16 * t, len(d)) for t, d in runs_]
    text_base = big(b"".join(ttiles[0x100 + 16 * r + c] for r in range(T_ROW, T_ROW + T_ROWS) for c in range(T_COLS)),
                    "toast background under the texts")
    def job_list(name, items):
        starts[name] = len(jobs)
        for a, v, n in items:
            jobs.extend(a.to_bytes(3, "little") + v.to_bytes(2, "little") + n.to_bytes(2, "little"))
        jobs.extend(bytes(7))

    icon_to = lambda a, b: [(a, OBJ_CHR + 16 * 0x180, 256), (b, OBJ_CHR + 16 * 0x190, 256)]
    texts_to = [(TOAST_BUF + 32 * T_COLS * r, OBJ_CHR + 16 * (0x100 + 16 * (T_ROW + r)), 32 * T_COLS) for r in range(T_ROWS)]
    job_list("toast", fixed + texts_to)                        # then one of:
    job_list("icon_title", icon_to(icon0, icon0 + 256))
    add_jobs("reset", _bg3_jobs(PREP["reset_tiles"]))
    # the scene: DMA list run by its setup op in forced blank, [src24, vram, size]; size 0 ends
    def maps_bytes(words):
        return b"".join(struct.pack("<H", w) for w in words)

    for start, size, what in ((SC_BG1_CHR, len(sc["fg_tiles"]), "panel tiles"), (SC_BG2_CHR, len(sc["bg_tiles"]), "background tiles")):
        end = start + size // 2
        clash = [a for a in (SC_BG1_CHR, SC_BG2_CHR, SC_BG1_MAP) + SC_BG2_MAPS if start < a < end]
        if clash or not (end <= SC_KEEP[0] or start >= SC_KEEP[1]):
            raise BuildError(f"achievements: the scene's {what} (VRAM ${start:04X}-${end:04X}) overlap ${clash or SC_KEEP}")
    pack_ = bytearray()                                    # the scene's own data: packed, unpacked by its setup op

    def big(data, label, keep=big):
        pack_.extend(data)
        return unpack.wram(len(pack_)) + len(pack_) - len(data)

    scene = [(big(sc["bg_tiles"], "scene background tiles"), SC_BG2_CHR, len(sc["bg_tiles"])),
             (big(sc["fg_tiles"], "scene panel tiles"), SC_BG1_CHR, len(sc["fg_tiles"]))]
    for k, m in enumerate(sc["bg_maps"][:2]):
        d = maps_bytes(m)
        scene.append((big(d, f"scene background map {k}"), SC_BG2_MAPS[k], len(d)))
    for t, d in sc["obj"]:
        scene.append((big(d, "scene cursor tiles"), OBJ_CHR + 16 * t, len(d)))
    scene.append((big(sc["small"], "icons 16x16"), OBJ_CHR + 16 * SC_SMALL_TILE, len(sc["small"])))
    icons_at = big(sc["big"], "icons 32x32")
    for i in range(len(CATALOG)):
        src = icons_at + 1024 * (i // 2) + 256 * (i % 2)
        job_list(f"icon{i}", icon_to(src, src + 512))
    titles_at = big(b"".join(maps_bytes(m[:32 * TITLE_ROWS]) for m in sc["bg_maps"]), "titles")
    texts = bytearray()                                    # the texts: see T_REC
    tlab = {}

    def text(name, data):
        tlab[name] = len(texts)
        texts.extend(data)

    words_ = [[_words(e, g) for e in CATALOG] for g in LANGS]
    text("rec", b"".join(codes(h[0], LIST_CHARS) + codes(h[1], LIST_CHARS) + codes(n, DET_CHARS) + codes(r, DET_CHARS)
                         for g in LANGS for n, h, r, _ in words_[g]))      # per entry two hint lines, the name, the reward (REC bytes)
    text("words", b"".join(codes(t, DET_CHARS) for g in LANGS for t in WORDS[g] + (sc["prog"][g],)))
    text("num", b"".join(codes(str(k).rjust(2), 2) for k in range(len(CATALOG) + 1)))
    text("pct", b"".join(codes(p, 4) for p in sc["pct"]))
    text("bars", b"".join(maps_bytes(b) for b in sc["bars"]))
    text("boxes", b"".join(maps_bytes(b) for b in sc["boxes"]))
    texts_at = big(bytes(texts), "texts")
    d = maps_bytes(sc["fg_map"])
    scene.append((big(d, "scene panel map"), SC_BG1_MAP, len(d)))
    spack = unpack.store(rb, DATA_REGIONS, pack_, unpack.wram(len(pack_)), "achievements: the scene's tiles, maps, small icons")
    tables = bytearray()
    lab = {}

    def put(name, data):
        lab[name] = len(tables)
        tables.extend(data)

    put("jobs", jobs)
    n = len(CATALOG)
    put("icon_jobs", b"".join(starts[f"icon{i}"].to_bytes(2, "little") for i in range(n)))
    put("toast_pal", palette_of(tpal))
    put("icon_pals", b"".join(palette_of(p) for _, _, p in sc["icons"]))
    recs = ICON_RECS + trecs                              # (the icon first: lower OAM index = on top)
    recs += [(0, 0xE0 - TOAST_Y, 0, 0)] * (36 - len(recs))
    put("toast_oam", b"".join(bytes([dx & 0xFF, dy & 0xFF, t, a]) for dx, dy, t, a in recs))
    put("toast_text", b"".join(codes(t, T_COLS) for g in LANGS for w in words_[g] for t in w[3]))
    glyphs = [toast_glyph(c) for c in CHARS]
    put("tg_mask", b"".join(m for m, _ in glyphs))
    put("tg_let", b"".join(g for _, g in glyphs))
    put("tg_rows", b"".join(struct.pack("<H", ((y - 1 + r) // 8 - T_ROW) * 32 * T_COLS + 2 * ((y - 1 + r) % 8))
                            for y in TOAST_LINES for r in range(TG_ROWS)))
    put("ease_in", bytes(v & 0xFF for v in ease_table(TOAST_IN, TOAST_HIDE, 0, smooth=True)))
    put("ease_out", bytes(v & 0xFF for v in ease_table(TOAST_OUT, 0, TOAST_HIDE)))
    put("bits", b"".join((1 << n).to_bytes(2, "little") for n in range(16)))
    put("konami", bytes([0, 0, 1, 1, 2, 3, 2, 3, 4, 5]))
    put("scene_dma", b"".join(s.to_bytes(3, "little") + v.to_bytes(2, "little") + n.to_bytes(2, "little")
                              for s, v, n in scene) + bytes(7))
    put("scene_pals", sc["pals"] + sc["cursor_pal"])
    hw = []
    for k, (win, math) in enumerate(sc["hdma"]):           # one pair per selected row
        put(f"hwin{k}", win)
        put(f"hmath{k}", math)
        hw.append((lab[f"hwin{k}"], lab[f"hmath{k}"]))
    # cursor: per sequence step, tiles of the top / bottom block
    put("cursor_seq", b"".join(bytes(sc["cursor_tiles"][f]) for f in CURSOR_SEQ))
    taddr = rb.alloc(DATA_REGIONS, bytes(tables), "achievements: tables (jobs, toast, scene DMA list, palettes)")
    hd = rb.alloc(DATA_REGIONS, b"".join(struct.pack("<2H", (taddr + a) & 0xFFFF, (taddr + b) & 0xFFFF) for a, b in hw),
                  "achievements: HDMA tables per selected row")
    pads_next = rb.d[off(0xC00B54) + 1:off(0xC00B54) + 4]
    if rb.d[off(0xC00B54)] != 0x22:
        raise BuildError("achievements: no JSL at $C0:0B54")
    region = next((rb.regions[n] for n in CODE_REGIONS if n in rb.regions and rb.regions[n].free() > 0x1000), None)
    if region is None:
        raise BuildError("achievements: no room for the scene code in " + str(CODE_REGIONS))
    code_addr = region.cursor
    nbg = len(sc["bg_tiles"]) // 32
    defines = dict(**unpack.defs("SPK", spack), CODE=f"${code_addr:06X}", WRAM=f"${WRAM:06X}",
                   SRAM=f"${SRAM:06X}", LIFEUP=f"${music['lifeup']:06X}",
                   AUXN=f"${music_aux_wram():06X}", PADS_NEXT=f"${int.from_bytes(pads_next, 'little'):06X}",
                   NCAT=str(len(CATALOG)), SCENE=f"${SCENE_MODE:02X}",
                   TOAST_X=str(TOAST_X), TOAST_Y=str(TOAST_Y), TOAST_IN=str(TOAST_IN), TOAST_HOLD=str(TOAST_HOLD),
                   TOAST_OUT=str(TOAST_OUT), TOAST_OAMI=str(TOAST_OAM),
                   RESET_JOBS=str(starts["reset"]), TOAST_JOBS=str(starts["toast"]), ICON0_JOBS=str(starts["icon_title"]),
                   NOTE_DX=str(NOTE_X - TOAST_X), NOTE_DY=str(NOTE_Y - TOAST_Y), NOTE_HOLD=str(NOTE_HOLD),
                   T_TITLES=f"${titles_at:06X}", TITLEN=str(64 * TITLE_ROWS), PROGV=f"${SC_BG1_MAP + 32 * PROG_CELL[1] + PROG_CELL[0]:04X}",
                   NEXT_SKIP=str(NOTE_SKIPS[0]), LOOP_SKIP=str(NOTE_SKIPS[1]), LIFE_SFX="$61",
                   RECL=str(len(CATALOG) * (2 * LIST_CHARS + 2 * DET_CHARS)), WORDL=str(6 * DET_CHARS), TTL=str(3 * T_COLS * len(CATALOG)),
                   **{f"T_{k.upper()}": f"${texts_at + v:06X}" for k, v in tlab.items()}, T_HDMA=f"${hd:06X}",
                   TBASE=f"${text_base:06X}", TBUF=f"${TOAST_BUF:06X}", TCOLS=str(T_COLS), TGROWS=str(TG_ROWS),
                   LISTN=str(LIST_CHARS), DETN=str(DET_CHARS), REC=str(2 * LIST_CHARS + 2 * DET_CHARS),
                   FONTW=f"${sc['font'] | SC_TEXT_PALS << 10 | 0x2000:04X}",
                   LISTV=f"${SC_BG1_MAP + 32 * LIST_CELL[1] + LIST_CELL[0]:04X}", BOXV=f"${SC_BG1_MAP + 32 * LIST_CELL[1] + 3:04X}",
                   DETV=f"${SC_BG1_MAP + 32 * DET_CELL[1] + DET_CELL[0]:04X}",
                   NUMV=f"${SC_BG1_MAP + 32 * PROG_CELL[1] + PROG_CELL[0] + 10:04X}",
                   PCTV=f"${SC_BG1_MAP + 32 * PROG_CELL[1] + PROG_CELL[0] + 19:04X}",
                   BARV=f"${SC_BG1_MAP + 32 * BAR_CELL[1] + BAR_CELL[0]:04X}", BARN=str(BAR_CELLS),
                   ROWH=str(ROW_H), ROWS=str(ROWS), ICONX=str(ICON_X), ICONY=str(ROW0_Y + 4), DICONX=str(D_ICON_X),
                   DICONY=str(D_ICON_Y), SMALLT=f"${SC_SMALL_TILE:03X}", BIGT=f"${SC_BIG_TILE:03X}", ICONPAL=str(SC_ICON_PAL),
                   BG1MAP=f"${SC_BG1_MAP:04X}",
                   BG1SC=f"${SC_BG1_MAP >> 8:02X}", BG2SCA=f"${SC_BG2_MAPS[0] >> 8:02X}",
                   BG2SCB=f"${SC_BG2_MAPS[1] >> 8:02X}", NBA=f"${SC_BG2_CHR >> 12 << 4 | SC_BG1_CHR >> 12:02X}",
                   SWAP=str(SWAP_FRAMES), CURF=str(CURSOR_FRAMES), CURN=str(len(CURSOR_SEQ)),
                   CURLX=str(CURSOR_LX), CURRX=str(CURSOR_RX), CURY=str(CURSOR_TOP), CURYB=str(CURSOR_BOT),
                   SC_OAM=str(SC_OAM), CURPAL=str(SC_CURSOR_PAL), HMATH=str(SC_HDMA_MATH), HWIN=str(SC_HDMA_WIN),
                   DONE_FRAMES=str(RESET_DONE_FRAMES),
                   CRED_OP=f"${_cred('cr_op'):06X}",     # (the credits: features/credits.py, built before)
                   **{f"T_{k.upper()}": f"${taddr + v:06X}" for k, v in lab.items()})
    runs, syms = asar.assemble_into(rb.d, ASM, defines)
    lo, hi = off(code_addr), off(syms["end"])
    for o, data in runs:
        if o < lo or o + len(data) > hi:
            raise BuildError(f"achievements.asm wrote outside its allocation at file offset {o:06X}")
    code = bytearray(rb.d[lo:hi])
    for o, data in runs:
        code[o - lo:o - lo + len(data)] = data
    if rb.alloc(region.name, bytes(code), "achievements: konami, unlock, toast, scene, reset "
                                          "(asm/achievements.asm)") != code_addr:
        raise BuildError("achievements: code allocation moved")
    t = syms["ach_pads"]
    rb.patch(0xC00B54, bytes([0x22]) + pads_next, bytes([0x22, t & 0xFF, t >> 8 & 0xFF, t >> 16]),
             "achievements: konami code on the title (ach_pads, after the pad reader)")
    jsl = lambda t: bytes([0x22, t & 0xFF, t >> 8 & 0xFF, t >> 16])
    rb.patch(0xC16DB6, bytes.fromhex("ADA21BC902"), jsl(syms["cells_spawn"]) + bytes([0xEA]),
             "achievements: SB5's random animated cells not spawned in the scene (cells_spawn)")
    rb.patch(0xC16E11, bytes.fromhex("FEAF0CBDAF0C"), jsl(syms["cells_step"]) + bytes([0xEA, 0xEA]),
             "achievements: SB5's animated cells wait in the scene (cells_step)")
    t = syms["note_gate"]
    rb.patch(0xC0313F, bytes.fromhex("22 F9 30 C0"), jsl(t), "achievements: the black screen with the new ones before the next mode (note_gate)")
    record = scene_record(rb)
    # previews
    os.makedirs(out_dir, exist_ok=True)
    sheet = Image.new("RGBA", (256 * 4 + 24, 224 * 2 + 16 + 6 * (TOAST_H + 8)), (40, 40, 40, 255))
    for k, p in enumerate(sc["previews"]):
        sheet.alpha_composite(p, ((k % 2) * 264, (k // 2) * 232))
    cols = bg3_colors()
    for s in range(3):
        idx = reset_picture(s)
        a = np.zeros((224, 256, 4), np.uint8)
        a[..., :3] = (60, 60, 80)
        a[..., 3] = 255
        for v in (1, 2, 3):
            a[idx == v, :3] = cols[v]
        img = Image.fromarray(a, "RGBA")
        if s < 2:
            sheet.alpha_composite(img, (528 + s * 264, 0))
        else:
            sheet.alpha_composite(img, (528, 232))
    for i, (e, (b, _, p)) in enumerate(zip(CATALOG, sc["icons"])):
        sheet.alpha_composite(toast_preview(e, tidx, tpal, b, p, i % 3), (8 + (i % 6) * 168, 464 + (i // 6) * 56))
    sheet.save(os.path.join(out_dir, "achievements_preview.png"))
    SYMS.update(syms)
    return dict(syms=syms, record=record, ach_unlock=syms["ach_unlock"], flags=FLAGS, bits=BITS, bg_tiles=sc["counts"][0], fg_tiles=sc["counts"][1],
                merged=sc["merged"], reset_tiles=len(PREP["reset_tiles"]),
                toast_sprites=[len(ICON_RECS + trecs)])


NOTE_SKIPS = (7, 20)


def scene_record(rb):
    """Mode $0B's record (features/options.py points the mode table at it): label tables as SB5's Options had
    (1 / 2 / 6 run in forced blank, 8 is the task after the fade-in)."""
    op = lambda n: bytes([0xFF, 0x1A, 0xFE, n])
    # 1: as SB5's Options ($C7:00FD) without its music request (the title's music goes on)
    # + FF A0 06: music id 6 loaded while the screen is black (set $2C + song 5: features/sb1_music.py sends the scene's
    # own Hudson song, tools/compose_ach.py, as on a stage: sb1m_song matches mode $0B)
    h1 = bytes.fromhex("FF 04 00 FF 21 01 00 00 00 00 FF 21 02 00 00 00 00 FF 21 03 00 00 00 00 0D 08 13 00") + op(0x13)
    h1 += bytes.fromhex("FF A0 06 FF 9F 00 00 42 06 00 00")     # (op $13: a note skips NOTE_SKIPS[0] bytes: from a stage the music is
    #                                                 asked for with 42 06 00, docs/ROM_MAP.md; the title's way has its own)
    h2 = op(0x10) + b"\x00"                       # the scene: VRAM, CGRAM, PPU registers
    empty = b"\x00"
    # 8: the scene until B; then SB5's back sound, the title ($0199 = 2: cursor on ACHIEVEMENTS)
    # 42 06 00: its song (stage SFX asked for by SB5's objects still running here are dropped: asm/title_music.asm
    # sound_hook, mode $0B)
    # op $12: a note's own loop, then it skips NOTE_SKIPS[1] bytes to the fade-out (the mode is note_gate's)
    main = bytes.fromhex("42 06 00") + op(0x11) + bytes.fromhex("42 03 02 5B 02 5F 99 01 06 06 0F 02 00")
    if len(main) != NOTE_SKIPS[1]:
        raise BuildError("achievements: NOTE_SKIPS")
    t8 = op(0x12) + main + bytes.fromhex("06 06 0F 02 00")
    blob = bytearray()
    parts = {}
    for name, data in (("h1", h1), ("h2", h2), ("empty", empty), ("t8", t8)):
        parts[name] = len(blob)
        blob += data
    # tables after the scripts (their addresses known once allocated): [id, ptr24]..., 00
    base = rb.regions["free_c7_options"].cursor
    a = lambda name: base + parts[name]
    htab_off = len(blob)
    blob += bytes([1]) + rb.le24(a("h1")) + bytes([2]) + rb.le24(a("h2")) + bytes([6]) + rb.le24(a("empty")) + b"\x00"
    ttab_off = len(blob)
    blob += bytes([7]) + rb.le24(a("empty")) + bytes([8]) + rb.le24(a("t8")) + b"\x00"
    rec_off = len(blob)
    blob += rb.le24(base + htab_off) + rb.le24(base + ttab_off) + bytes(3)   # 24-bit pointers: a 24-bit 0 ends
    if rb.alloc("free_c7_options", bytes(blob), "achievements scene: mode $0B record, handlers, task") != base:
        raise BuildError("achievements: the scene record moved")
    return base + rec_off


def music_aux_wram():
    from .title_music import AUX_WRAM
    return AUX_WRAM


SYMS = {}


def _cred(name):
    from . import credits
    return credits.SYMS.get(name, 0)
