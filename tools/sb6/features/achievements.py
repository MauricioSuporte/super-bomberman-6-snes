"""Achievements: SB6 Unity's system (AchievementCatalog, UnlockToastPresenter, AchievementsMenu).

For now the catalog has one entry, Unity's TinyBomber: the cheat "kode" (Konami code: up up down down left
right left right B A, GlobalUnlockController) typed on the title unlocks it. Battle, campaign difficulty and
Boss Rush achievements wait for those modes (the owner's call, 2026-12-07).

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
from PIL import Image, ImageFont

from .. import asar
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import bgr555, encode_4bpp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "achievements.asm")
ASSETS = os.path.join(ROOT, "assets", "achievements")

# Unity's catalog (AchievementCatalog.All, English texts of GameTextDatabase); bit = SRAM flag bit, char = the
# picker's character it unlocks (features/hud.py PORTRAITS order), kind = the list's category icon.
CATALOG = [
    dict(id="TinyBomber", bit=0, icon="TinyBomber.png", name="Tiny Bomber", kind="character", char=2,
         list_icon=("hud", "portraits", "TinyBomber", "1.png"),
         hint='UNLOCKED BY A CHEAT "KODE"', reward="Tiny Bomber",
         toast=("New Character", "Tiny Bomber Unlocked")),
]

SRAM = 0x307F00
WRAM = 0x7FFD80               # docs/FREE_SPACE.md (+$00-$3F)
FLAGS = WRAM + 2              # word: bit n = entry n obtained (valid once the first frame read battery RAM)
SET = 5                       # the hack's graphics set (features/title.py)
ARR_FIRST = 10                # set 5 arrangements 10-12: the reset box (CANCEL / RESET SAVE selected, erased)
SCENE_MODE = 0x0B             # SB5's Options mode, freed (features/options.py)
CODE_REGIONS = ["wmap_f5", "free_c7_sheets", "free_c9_sheets", "free_d6", "c9", "objmap2", "music_fd", "c2", "sb1_f4"]
DATA_REGIONS = ["music_fd", "music_fe", "free_c7_sheets", "music_ff"]


def char_locks():
    """{picker character: flag bit} of the characters an achievement unlocks."""
    return {e["char"]: e["bit"] for e in CATALOG if e.get("char") is not None}


# ---- toast ----------------------------------------------------------------
TOAST_W, TOAST_H = 160, 48
TOAST_X, TOAST_Y = 256 - TOAST_W - 8, 8        # Unity: anchored top right
TOAST_HIDE = -(TOAST_H + 4)                    # Unity: hidden = shown + height + ToastPx(10)
TOAST_IN, TOAST_HOLD, TOAST_OUT = 24, 300, 20  # frames: Unity 0.16 s + an alpha fade; no alpha here, so a slide one can see
TOAST_TILE, TOAST_OAM, TOAST_PALS = 0x100, 88, (6, 7)
TITLE_RGB = (250, 230, 92)                     # Unity's titleColor (0.98, 0.90, 0.36)
SUBTITLE_RGB = (115, 222, 255)                 # subtitleColor (0.45, 0.87, 1)
OUTLINE_RGB = (28, 28, 28)                     # outlineColor (0.11)
OBJ_CHR = 0x6000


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


def toast_picture(entry):
    """(background + text RGBA 160x48, icon RGBA 32x32)."""
    bg = _rgba(os.path.join(ASSETS, "ToastBackground.png"))
    if bg.size != (TOAST_W, TOAST_H):
        raise BuildError("achievements: ToastBackground.png is not 160x48")
    title, subtitle = entry["toast"]
    left = 8 + 32 + 8                            # Unity: padding, icon, gap
    room = TOAST_W - left - 8
    lines = wrap(subtitle, room)                 # TMP wraps the subtitle at a space
    if text_width(title) > room or any(text_width(t) > room for t in lines) or len(lines) > 2:
        raise BuildError(f"achievements: toast text of {entry['id']} does not fit")
    y = 8 if len(lines) == 2 else 12
    put_text(bg, (left, y), title, TITLE_RGB, OUTLINE_RGB)
    for k, t in enumerate(lines):
        put_text(bg, (left, y + 12 + 10 * k), t, SUBTITLE_RGB, OUTLINE_RGB)
    icon = _rgba(os.path.join(ASSETS, entry["icon"]))
    if icon.size != (32, 32):
        icon = icon.resize((32, 32), Image.NEAREST)
    return bg, icon


def toast_data(entry, area):
    """-> (OAM records [dx, dy, tile, attr] for 36 sprites, 64 bytes of palettes 6-7, preview RGBA)."""
    bg, icon = toast_picture(entry)
    pals, recs = {}, []
    for pic, pal_no in ((icon, TOAST_PALS[1]), (bg, TOAST_PALS[0])):     # the icon first: lower OAM index = on top
        counts = _colors(pic)
        reps = reduce_colors(counts, 15)
        pal = sorted(set(reps.values()))
        pals[pal_no] = palette_of(pal)
        idx = _indices(pic, reps, pal)
        ox, oy = (0, 0) if pic is bg else (8, 8)
        for by in range(pic.height // 16):
            for bx in range(pic.width // 16):
                block = idx[by * 16:by * 16 + 16, bx * 16:bx * 16 + 16]
                if not block.any():
                    continue
                t = area.add(block)
                attr = 0x30 | pal_no << 1 | (t >> 8 & 1)
                recs.append((ox + bx * 16, oy + by * 16, t & 0xFF, attr))
    preview = bg.copy()
    preview.alpha_composite(icon, (8, 8))
    return recs, pals[TOAST_PALS[0]] + pals[TOAST_PALS[1]], preview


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
PROG_Y = 32                                    # "Unlocked: n of N": 1 px clear of the title's frame and the bar
BAR = (58, 41, 198, 53)                        # x0, y0, x1, y1 (exclusive): the bar and its percent
LIST = (18, 56, 238, 148)                      # Unity listSize 880 x 440 at (0, 18)
ROW0_Y, ROW_H, ROWS = 58, 22, 4                # a row: two text lines (10 px with their outline) + 1 px each side
ROW_X0, ROW_X1 = 21, 235
CHECK_X, ICON_X, TEXT_X = 26, 44, 64
DETAIL = (18, 150, 238, 202)                   # Unity detailSize 880 x 130 at (0, -275)
D_ICON_X, D_TEXT_X = 22, 58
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
GREY_ICON, GREY_DETAIL = 0.52, 0.55
# the list's icon of an entry: its own 16x16 picture (list_icon: a character's HUD head), the detail's its 32x32 icon
# VRAM (words) and CGRAM of the scene
# All below $4000: the title (mode 2, back from the scene) reloads its BG1 / BG2 but not its BG3 (map $4000-$47FF,
# tiles $5000-$5FFF: the menu text, PUSH START).
SC_BG1_CHR, SC_BG2_CHR = 0x0000, 0x2000        # BG12NBA $20
SC_BG1_MAP = 0x3400                            # 32x32: one map per state, sent at the start
SC_BG2_MAPS = (0x3800, 0x3C00)                 # the two background pictures (BG2SC swaps them)
SC_KEEP = (0x4000, 0x6000)                     # the title's BG3: never written by the scene
SC_BG2_PALS = 3                                # BG palettes 0-2 = the background, 3-7 = BG1
SC_CURSOR_TILE = 0x0C0                         # OBJ $6C00: the cursor's 3 frames (2 blocks each). Not tiles $00-$17 nor
SC_CURSOR_PAL = 1                              # OBJ palette 0: SB5's title cursor object still runs in the scene and
SC_OAM = 0                                     # loads its own tiles / colors there (the cursor turned to black gears)
# The panels' fills are see-through (Unity: alpha over the background, which swaps every 2 s): BG1 holds only what
# is opaque (outlines, text, icons, the bar's fill); BG2 is darkened under the panels by color math (fixed color,
# per line by HDMA channel 6 on CGADSUB / COLDATA, inside color window 1, its left / right per line by channel 7).
SC_HDMA_MATH, SC_HDMA_WIN = 6, 7


def bg_frames():
    out = []
    for n in (1, 2):
        img = _rgba(os.path.join(ASSETS, f"Achievement{n}.png"))
        if img.size != (256, 224):
            raise BuildError(f"achievements: Achievement{n}.png is not 256x224")
        out.append(img)
    return out


def list_icon(entry):
    """16x16 RGBA: the list's icon of an entry (a character: its HUD head, standing on the bottom line)."""
    path = os.path.join(ROOT, "assets", *entry["list_icon"])
    img = _rgba(path)
    a = np.asarray(img)
    ys, xs = np.nonzero(a[..., 3] >= 128)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    img = img.crop(box)
    if img.width > 16 or img.height > 16:
        img = img.crop((0, max(0, img.height - 16), min(16, img.width), img.height))
    out = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    out.alpha_composite(img, ((16 - img.width) // 2, 16 - img.height))
    return out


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


def grey(img, k):
    a = np.asarray(img, dtype=np.float64).copy()
    a[..., :3] *= k
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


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


def scene_picture(entries, flags, base, sel=0):
    """The BG1 layer for these flags with entry `sel` selected (RGBA 256x224, transparent where the
    background shows)."""
    c = Canvas(base)
    got = [e for e in entries if flags >> e["bit"] & 1]
    prog = f"Unlocked: {len(got)} of {len(entries)}"
    c.text((128 - text_width(prog) // 2, PROG_Y), prog, PROG_RGB)
    x0, y0, x1, y1 = BAR
    c.panel(BAR, BAR_BG, GOLD)
    ratio = len(got) / max(1, len(entries))
    fw = round((x1 - x0 - 4) * ratio)
    if fw:
        c.fill(x0 + 2, y0 + 2, x0 + 2 + fw, y1 - 2, BAR_FILL[0])
    pct = f"{round(ratio * 100)}%"
    c.text((128 - text_width(pct) // 2, y0 + 2), pct, PCT_RGB)
    c.panel(LIST, LIST_BG, GOLD)
    for k in range(min(ROWS, len(entries))):
        e = entries[k]
        ry = ROW0_Y + ROW_H * k
        unlocked = flags >> e["bit"] & 1
        c.paste(checkbox(unlocked), (CHECK_X, ry + (ROW_H - 16) // 2))
        icon = list_icon(e)
        c.paste(icon if unlocked else grey(icon, GREY_ICON), (ICON_X, ry + (ROW_H - 16) // 2))
        lines = wrap(e["hint"], ROW_X1 - 3 - TEXT_X)
        if len(lines) > 2:
            raise BuildError(f"achievements: the hint of {e['id']} does not fit its row")
        for n, t in enumerate(lines):
            c.text((TEXT_X, ry + (8 if len(lines) == 1 else 3 + 10 * n)), t, SEL_TEXT if k == sel else TEXT)
    e = entries[sel]
    unlocked = flags >> e["bit"] & 1
    c.panel(DETAIL, DETAIL_BG, DETAIL_GOLD)
    dx0, dy0, dx1, dy1 = DETAIL
    icon = _rgba(os.path.join(ASSETS, e["icon"]))
    if icon.size != (32, 32):
        icon = icon.resize((32, 32), Image.NEAREST)
    c.paste(icon if unlocked else grey(icon, GREY_DETAIL), (D_ICON_X, (dy0 + dy1) // 2 - 16))
    room = dx1 - 3 - D_TEXT_X
    title = f"{e['name']} - {'OBTAINED' if unlocked else 'LOCKED'}"
    hint = wrap(e["hint"], room)
    reward = f"{'Unlocked' if unlocked else 'Unlocks'}: {e['reward']}"
    if text_width(title) > room or text_width(reward) > room or len(hint) > 2:
        raise BuildError(f"achievements: the detail of {e['id']} does not fit its box")
    c.text((D_TEXT_X, dy0 + 4), title, OBTAINED_RGB if unlocked else LOCKED_RGB)
    for n, t in enumerate(hint):
        c.text((D_TEXT_X, dy0 + 16 + 9 * n), t, TEXT)
    c.text((D_TEXT_X, dy0 + 16 + 9 * len(hint) + 3), reward, TEXT)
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


def scene_data():
    """Everything the scene uploads (pure data)."""
    frames = bg_frames()
    full = sum(1 << e["bit"] for e in CATALOG)
    states = [scene_picture(CATALOG, f, frames[0]) for f in (0, full)]
    bt, bmaps, bcols, bmerged = encode_layers(frames, SC_BG2_PALS, 0, "the background")
    setup = math_setup(frames, len(CATALOG))
    hwin, hmath = hdma_tables(setup)
    ft, fmaps, fcols, fmerged = encode_layers(states, 8 - SC_BG2_PALS, SC_BG2_PALS, "the panels", priority=True)
    pals = b"".join(palette_of(c) for c in bcols) + bytes(32 * (SC_BG2_PALS - len(bcols)))
    pals += b"".join(palette_of(c) for c in fcols) + bytes(32 * (8 - SC_BG2_PALS - len(fcols)))
    # backdrop (CGRAM 0): black
    pals = b"\x00\x00" + pals[2:]
    # the cursor: OBJ palette 0, 3 frames x 2 blocks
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
    obj = area.jobs()
    previews = []
    for s in range(2):
        for fr in range(2):
            p = apply_math(render(bt, bmaps[fr], bcols, 0), setup)
            p.alpha_composite(render(ft, fmaps[s], fcols, SC_BG2_PALS))
            for side, x in ((0, CURSOR_LX), (1, CURSOR_RX)):
                f = cur[0] if not side else cur[0].transpose(Image.FLIP_LEFT_RIGHT)
                p.alpha_composite(f.crop((0, 0, 16, 16)), (x, CURSOR_TOP))
                p.alpha_composite(f.crop((0, 16, 16, 32)), (x, CURSOR_BOT))
            previews.append(p)
    return dict(bg_tiles=b"".join(bt), bg_maps=bmaps, fg_tiles=b"".join(ft), fg_maps=fmaps, pals=pals,
                cursor_pal=palette_of(cpal), cursor_tiles=ctiles, obj=obj, previews=previews,
                counts=(len(bt), len(ft)), merged=(bmerged, fmerged), states=states, hdma=(hwin, hmath), math=setup)


# ---- RESET SAVE (BG3 over the dimmed title) --------------------------------------------
# The title's BG3 colors (CGRAM 0-3 as SB5's title leaves them: checked by tools/ach_check.py): backdrop, near
# black, cream, orange.
BG3_CGRAM = (0x3C20, 0x0004, 0x73FF, 0x129F)
BG3_TILES = [(0x001, 0x100)]                   # free BG3 tiles on the title (tile 0 = blank)
BG3_CHR = 0x5000
RESET_BOX = (2, 4, 28, 19)                     # BG3 cells: x, y, w, h (covers PUSH START and the menu)
RESET_LINES = [(6, 'ERASE ALL SAVE DATA?', 3), (8, "ALL NORMAL GAME FILES", 2), (9, "UNLOCKED CHARACTERS", 2),
               (10, "ACHIEVEMENTS", 2), (12, "THIS CANNOT BE UNDONE", 3)]
RESET_ITEMS = [(15, "CANCEL", 2), (17, "RESET SAVE", 3)]   # Unity: RESET_SAVE_IDX_CANCEL = 0
RESET_DONE = (11, "SAVE DATA ERASED", 2)
RESET_DONE_FRAMES = 120


def bg3_colors():
    return [((c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31) for c in BG3_CGRAM]


def reset_picture(state):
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
        line(*RESET_DONE)
    else:
        for row in RESET_LINES:
            line(*row)
        for k, (row, text, color) in enumerate(RESET_ITEMS):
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


def prepare():
    tiles = {}
    words = [bg3_encode(reset_picture(s), RESET_BOX, tiles) for s in range(3)]
    PREP.update(reset_words=words, reset_tiles=sorted(((t, d) for d, t in tiles.items())))
    return PREP


def arrangements(arrangement, rom=None):
    """Set 5 arrangements ARR_FIRST.. (the reset box: CANCEL, RESET SAVE, erased), for title.py's table."""
    if not PREP:
        prepare()
    bx, by, bw, bh = RESET_BOX
    return [arrangement(bw, bh, bx, by, w) for w in PREP["reset_words"]]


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
    # toast (one per catalog entry; all share its VRAM)
    toasts, previews = [], []
    for e in CATALOG:
        area = ObjArea([(TOAST_TILE, 5)])
        recs, pals, prev = toast_data(e, area)
        if len(recs) > 36:
            raise BuildError("achievements: a toast has more than 36 sprites")
        recs += [(0, 0xE0 - TOAST_Y, 0, 0)] * (36 - len(recs))
        toasts.append((recs, pals, area.jobs()))
        previews.append(prev)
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

    for i, (_, _, tj) in enumerate(toasts):
        add_jobs(f"toast{i}", [(OBJ_CHR + 16 * t, d) for t, d in tj])
    add_jobs("reset", _bg3_jobs(PREP["reset_tiles"]))
    # the scene: DMA list run by its setup op in forced blank, [src24, vram, size]; size 0 ends
    def maps_bytes(words):
        return b"".join(struct.pack("<H", w) for w in words)

    for start, size, what in ((SC_BG1_CHR, len(sc["fg_tiles"]), "panel tiles"), (SC_BG2_CHR, len(sc["bg_tiles"]), "background tiles")):
        end = start + size // 2
        clash = [a for a in (SC_BG1_CHR, SC_BG2_CHR, SC_BG1_MAP) + SC_BG2_MAPS if start < a < end]
        if clash or not (end <= SC_KEEP[0] or start >= SC_KEEP[1]):
            raise BuildError(f"achievements: the scene's {what} (VRAM ${start:04X}-${end:04X}) overlap ${clash or SC_KEEP}")
    scene = [(big(sc["bg_tiles"], "scene background tiles"), SC_BG2_CHR, len(sc["bg_tiles"])),
             (big(sc["fg_tiles"], "scene panel tiles"), SC_BG1_CHR, len(sc["fg_tiles"]))]
    for k, m in enumerate(sc["bg_maps"]):
        d = maps_bytes(m)
        scene.append((big(d, f"scene background map {k}"), SC_BG2_MAPS[k], len(d)))
    for t, d in sc["obj"]:
        scene.append((big(d, "scene cursor tiles"), OBJ_CHR + 16 * t, len(d)))
    fgs = [maps_bytes(m) for m in sc["fg_maps"]]       # (one allocation: the code reads them in one bank)
    at = big(b"".join(fgs), f"scene panel maps 0-{len(fgs) - 1}")
    fg_maps = [at + sum(len(d) for d in fgs[:k]) for k in range(len(fgs))]
    if fg_maps[-1] >> 16 != fg_maps[0] >> 16:
        raise BuildError("achievements: the panel maps are not in one bank")
    tables = bytearray()
    lab = {}

    def put(name, data):
        lab[name] = len(tables)
        tables.extend(data)

    put("jobs", jobs)
    put("toast_jobs", b"".join(starts[f"toast{i}"].to_bytes(2, "little") for i in range(len(toasts))))
    put("toast_pals", b"".join(p for _, p, _ in toasts))
    put("toast_oam", b"".join(bytes([dx & 0xFF, (dy) & 0xFF, t, a]) for recs, _, _ in toasts
                              for dx, dy, t, a in recs))
    put("ease_in", bytes(v & 0xFF for v in ease_table(TOAST_IN, TOAST_HIDE, 0, smooth=True)))
    put("ease_out", bytes(v & 0xFF for v in ease_table(TOAST_OUT, 0, TOAST_HIDE)))
    put("bits", b"".join((1 << n).to_bytes(2, "little") for n in range(16)))
    put("konami", bytes([0, 0, 1, 1, 2, 3, 2, 3, 4, 5]))
    put("scene_dma", b"".join(s.to_bytes(3, "little") + v.to_bytes(2, "little") + n.to_bytes(2, "little")
                              for s, v, n in scene) + bytes(7))
    put("scene_pals", sc["pals"] + sc["cursor_pal"])
    put("scene_hwin", sc["hdma"][0])
    put("scene_hmath", sc["hdma"][1])
    put("scene_fgmap", b"".join((a & 0xFFFF).to_bytes(2, "little") for a in fg_maps))
    # cursor: per sequence step, tiles of the top / bottom block
    put("cursor_seq", b"".join(bytes(sc["cursor_tiles"][f]) for f in CURSOR_SEQ))
    taddr = rb.alloc(DATA_REGIONS, bytes(tables), "achievements: tables (jobs, toast, scene DMA list, palettes)")
    pads_next = rb.d[off(0xC00B54) + 1:off(0xC00B54) + 4]
    if rb.d[off(0xC00B54)] != 0x22:
        raise BuildError("achievements: no JSL at $C0:0B54")
    region = next((rb.regions[n] for n in CODE_REGIONS if n in rb.regions and rb.regions[n].free() > 0x1000), None)
    if region is None:
        raise BuildError("achievements: no room for the scene code in " + str(CODE_REGIONS))
    code_addr = region.cursor
    nbg = len(sc["bg_tiles"]) // 32
    defines = dict(CODE=f"${code_addr:06X}", WRAM=f"${WRAM:06X}",
                   SRAM=f"${SRAM:06X}", LIFEUP=f"${music['lifeup']:06X}",
                   AUXN=f"${music_aux_wram():06X}", PADS_NEXT=f"${int.from_bytes(pads_next, 'little'):06X}",
                   NCAT=str(len(CATALOG)), SCENE=f"${SCENE_MODE:02X}",
                   TOAST_X=str(TOAST_X), TOAST_Y=str(TOAST_Y), TOAST_IN=str(TOAST_IN), TOAST_HOLD=str(TOAST_HOLD),
                   TOAST_OUT=str(TOAST_OUT), TOAST_OAMI=str(TOAST_OAM),
                   RESET_JOBS=str(starts["reset"]), FULL=str(sum(1 << e["bit"] for e in CATALOG)),
                   FGBANK=f"${fg_maps[0] >> 16:02X}", BG1MAP=f"${SC_BG1_MAP:04X}",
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
    record = scene_record(rb)
    # previews
    os.makedirs(out_dir, exist_ok=True)
    sheet = Image.new("RGBA", (256 * 4 + 24, 224 * 2 + 16 + TOAST_H), (40, 40, 40, 255))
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
    for i, p in enumerate(previews):
        sheet.alpha_composite(p, (792 + i * 168, 232))
    sheet.save(os.path.join(out_dir, "achievements_preview.png"))
    SYMS.update(syms)
    return dict(syms=syms, record=record, bg_tiles=sc["counts"][0], fg_tiles=sc["counts"][1],
                merged=sc["merged"], reset_tiles=len(PREP["reset_tiles"]),
                toast_sprites=[sum(1 for r in recs if r[3]) for recs, _, _ in toasts])


def scene_record(rb):
    """Mode $0B's record (features/options.py points the mode table at it): label tables as SB5's Options had
    (1 / 2 / 6 run in forced blank, 8 is the task after the fade-in)."""
    op = lambda n: bytes([0xFF, 0x1A, 0xFE, n])
    # 1: as SB5's Options ($C7:00FD) without its music request (the title's music goes on)
    # + FF A0 06: music id 6 loaded while the screen is black (set $2C + song 5: features/sb1_music.py sends the scene's
    # own Hudson song, tools/compose_ach.py, as on a stage: sb1m_song matches mode $0B)
    h1 = bytes.fromhex("FF 04 00 FF 21 01 00 00 00 00 FF 21 02 00 00 00 00 FF 21 03 00 00 00 00 0D 08 13 00 FF A0 06 FF 9F 00")
    h2 = op(0x10) + b"\x00"                       # the scene: VRAM, CGRAM, PPU registers
    empty = b"\x00"
    # 8: the scene until B; then SB5's back sound, the title ($0199 = 2: cursor on ACHIEVEMENTS)
    # 42 06 00: its song (stage SFX asked for by SB5's objects still running here are dropped: asm/title_music.asm
    # sound_hook, mode $0B)
    t8 = bytes.fromhex("42 06 00") + op(0x11) + bytes.fromhex("42 03 02 5B 02 5F 99 01 06 06 0F 02 00")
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
