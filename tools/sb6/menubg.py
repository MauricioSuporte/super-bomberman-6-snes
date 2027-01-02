"""Menu screens as SB6 Unity makes them (MenuBackgroundGenerator.cs, MenuBitmapFont.cs): a checker of heads in the screen's two
colors (swapped every 2 s), a shade, a frame, and a plate as wide as the title, which is written in the current language.
Pictures: assets/menubg (Unity's Resources/MenuBackgrounds).

A pixel is kept as its colors in every look wanted (a style x its two frames), so that one set of tiles serves them all and a
swap or another style is only other colors in CGRAM."""
import os
import unicodedata

import numpy as np
from PIL import Image

from . import memo
from .rombuild import BuildError
from .snesgfx import encode_4bpp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ART = os.path.join(ROOT, "assets", "menubg")
SOURCE = [(48, 40, 140), (75, 49, 165)]                  # the checker's squares
H, W = 224, 256


def _rgb(*v):
    return [tuple(v[i:i + 3]) for i in range(0, len(v), 3)]


# the source palette's order is the one of MenuBackgroundStyle.SourcePalette (read by `_source_palette`)
STYLES = {
    "SaveFile": dict(shade=191, colors=_rgb(28, 128, 52, 36, 152, 62), palette=_rgb(
        38, 116, 54, 52, 160, 78, 18, 84, 34, 72, 178, 92, 8, 66, 24, 14, 80, 32, 92, 200, 110, 120, 216, 136, 160, 234, 170, 72, 176, 92, 204, 248, 210)),
    "BattleMode": dict(shade=207, colors=_rgb(146, 146, 146, 128, 128, 128), palette=_rgb(
        123, 123, 123, 154, 154, 154, 98, 98, 98, 181, 181, 181, 80, 80, 80, 92, 92, 92, 205, 205, 205, 229, 229, 229, 255, 255, 255, 181, 181, 181,
        255, 255, 255)),
    "Achievements": dict(shade=207, colors=_rgb(214, 183, 31, 253, 221, 40), palette=_rgb(
        161, 133, 0, 214, 182, 19, 186, 155, 0, 255, 233, 56, 116, 89, 0, 155, 125, 0, 247, 229, 69, 254, 242, 98, 247, 247, 101, 225, 194, 25,
        248, 249, 173)),
    "BossRush": dict(shade=191, colors=_rgb(113, 51, 52, 97, 55, 51), palette=_rgb(
        90, 58, 67, 115, 65, 80, 74, 40, 49, 134, 90, 80, 66, 16, 29, 74, 24, 37, 150, 96, 104, 166, 114, 123, 190, 140, 149, 134, 80, 88,
        223, 189, 194)),
    "SkinSelect": dict(shade=166, colors=_rgb(82, 113, 83, 74, 97, 77), palette=_rgb(
        78, 90, 74, 96, 115, 90, 61, 74, 57, 107, 134, 114, 46, 66, 41, 54, 74, 49, 126, 150, 123, 143, 166, 140, 168, 190, 165, 110, 134, 107,
        208, 223, 206)),
    "StageCreator": dict(shade=204, colors=_rgb(44, 88, 168, 54, 106, 196), palette=_rgb(
        48, 84, 150, 74, 128, 206, 24, 52, 112, 108, 160, 232, 20, 44, 96, 30, 60, 122, 120, 172, 236, 140, 190, 244, 176, 214, 250, 100, 148, 214,
        214, 236, 254)),
}
SOURCE_PALETTE = _rgb(76, 65, 115, 82, 89, 132, 33, 7, 107, 112, 98, 198, 68, 50, 82, 60, 49, 99, 110, 108, 156, 118, 107, 173, 157, 141, 189, 109, 90, 140, 188, 182, 214)
FRAMES = {"top": ("MenuFrameTop", 6), "low": ("MenuFrameLow", 10), "window": ("MenuFrameWindow", 54)}     # its picture, the plate's top
PADDING, MAX_PLATE, CENTER, TITLE_DY = 4, 248, 128, 6
SPACE = 8                                                # MenuBackgroundStyle.TitleSpaceWidth
ROWS = ("ABCDEFGHIJKLMNOP", "QRSTUVWXYZ&(_-~", "0123456789:/\u00bf?\u00a1!", "\u25c6.,", "\u00c7\u0301\u0300\u0302\u0303\u0308")
MARK_GAP = 1


def _art(name):
    return np.asarray(Image.open(os.path.join(ART, name + ".png")).convert("RGBA")).astype(np.int32)


class Font:
    """MenuBitmapFont: 8 x 16 cells, proportional, marks above the capitals."""

    def __init__(self, name="MenuTitleFont"):
        a = _art(name)
        self.glyphs = {}
        for r, row in enumerate(ROWS):
            for c, ch in enumerate(row):
                cell = a[16 * r:16 * r + 16, 8 * c:8 * c + 8]
                cols = np.nonzero(cell[..., 3].any(0))[0]
                if not len(cols):
                    continue
                h = 16
                if unicodedata.combining(ch):
                    h = np.nonzero(cell[..., 3].any(1))[0][-1] + 1
                self.glyphs[ch] = cell[:h, cols[0]:cols[-1] + 1]
        self.rise = max(g.shape[0] + MARK_GAP for ch, g in self.glyphs.items() if unicodedata.combining(ch))

    def layout(self, text):
        out = []
        for ch in unicodedata.normalize("NFC", text.upper()):
            if ch == " " or ch in self.glyphs:
                out.append((ch, None))
                continue
            d = unicodedata.normalize("NFD", ch)
            if d[0] not in self.glyphs:
                return None                              # (kana, kanji: Unity shows the English title)
            out.append((d[0], next((m for m in d[1:] if m in self.glyphs), None)))
        return out

    def measure(self, text):
        return sum(SPACE if c == " " else self.glyphs[c].shape[1] + 1 for c, _ in self.layout(text)) - 1

    def left(self, text):
        return CENTER - (self.measure(text) + 1) // 2

    def marks(self, text):
        return any(m for _, m in self.layout(text))

    def draw(self, img, text, top):
        x = self.left(text)
        for c, m in self.layout(text):
            if c == " ":
                x += SPACE
                continue
            g = self.glyphs[c]
            _over(img, g, x, top)
            if m:
                k = self.glyphs[m]
                _over(img, k, x + (g.shape[1] - k.shape[1]) // 2, top - k.shape[0] - MARK_GAP)
            x += g.shape[1] + 1


def _over(img, src, x, y):
    for sy in range(src.shape[0]):
        for sx in range(src.shape[1]):
            r, g, b, a = (int(v) for v in src[sy, sx])
            if a and 0 <= y + sy < H and 0 <= x + sx < W:
                d = img[y + sy, x + sx]
                img[y + sy, x + sx] = [int(p) + int((q - int(p)) * a / 255) for p, q in zip(d, (r, g, b))]


def _plate(img, rect):
    p = _art("MenuTitlePlate")
    n, mid = p.shape[1], p.shape[1] // 2
    same = lambda a, b: (p[:, a] == p[:, b]).all()
    lc = next(i for i in range(mid + 1) if same(i, mid))
    rc = next(i for i in range(n - mid) if same(n - 1 - i, mid))
    x, y, w, h = rect(lc, rc, p.shape[0])
    extra = h - p.shape[0]
    row = next(r for r in range(max(1, p.shape[0] // 3), p.shape[0]) if (p[r] == p[r - 1]).all())
    cols = [i if i < lc else n - (w - i) if i >= w - rc else mid for i in range(w)]
    lines = [i if i < row else row if i < row + extra else i - extra for i in range(h)]
    _over(img, p[lines][:, cols], x, y)


def compose(style, frame, title=None, alt=False, font=None):
    """The 224 x 256 x 3 picture of a screen (Unity's Compose), without plate when `title` is None."""
    st = STYLES[style]
    bg = _art("MenuCheckerBackground")[..., :3]
    a, b = st["colors"][::-1] if alt else st["colors"]
    table = dict(zip(SOURCE_PALETTE, st["palette"]))
    table[SOURCE[0]], table[SOURCE[1]] = a, b
    out = bg.copy()
    for src, dst in table.items():
        out[(bg == src).all(-1)] = dst
    name, plate_top = FRAMES[frame]
    f = _art(name).copy()
    shade = (f[..., :3] == 0).all(-1) & (f[..., 3] > 0) & (f[..., 3] < 255)
    f[shade, 3] = st["shade"]
    al = f[..., 3:]
    diff = (f[..., :3] - out) * al
    out = out + np.where(diff >= 0, diff // 255, -(-diff // 255))
    if title is not None:
        font = font or Font()
        extra = font.rise if font.marks(title) else 0

        def rect(lc, rc, ph):
            w = font.measure(title) + 2 * PADDING + lc + rc
            x = font.left(title) - PADDING - lc
            if w > MAX_PLATE:
                w = MAX_PLATE
                x = CENTER - w // 2
            return x, plate_top - extra, w, ph + extra
        _plate(out, rect)
        font.draw(out, title, plate_top + TITLE_DY)
    return out


def _c15(a):
    a = a >> 3
    return a[..., 0] | a[..., 1] << 5 | a[..., 2] << 10


def _fit(hist, colors, slots, cap=15, starts=6):
    """`slots` palettes of `cap` keys with the least error for the tiles' histograms (a local search, as picker._fit_rest)."""
    n = len(colors)
    dist = ((colors[:, None] - colors[None]) ** 2).sum(-1).astype(float)
    if n <= cap:
        return [list(range(n))] + [[] for _ in range(slots - 1)], np.zeros(len(hist), int), dist
    rnd, best = np.random.default_rng(1), None
    cost = lambda pal: hist @ dist[:, pal].min(1)
    for _ in range(starts):
        pals = []
        left = hist.sum(1)                               # seeded by the worst tile left
        for k in range(slots):
            t = int(rnd.choice(len(hist), p=left / left.sum())) if left.sum() else 0
            p = list(np.argsort(-hist[t])[:cap])
            pals.append(p)
            left = np.minimum(left, cost(p))
        costs = np.array([cost(p) for p in pals])
        total, moved = costs.min(0).sum(), True
        while moved and total:
            moved = False
            for k in range(slots):
                others = np.delete(costs, k, 0).min(0, initial=np.inf)
                for w in range(cap):
                    near = dist[:, pals[k][:w] + pals[k][w + 1:]].min(1)
                    trial = np.minimum(hist @ np.minimum(near[:, None], dist), others[:, None]).sum(0)
                    c = int(trial.argmin())
                    if trial[c] < total - 1e-6:
                        pals[k][w], total, moved = c, trial[c], True
                costs[k] = cost(pals[k])
        if best is None or total < best[0]:
            best = total, [sorted(set(p)) for p in pals], costs.argmin(0)
    return best[1], best[2], dist


@memo.disk("sb6.snesgfx")
def build(looks, bases, titles, pals):
    """looks: ((style, alt), ...) the colors a pixel must have; bases: frames; titles: ((frame, text), ...); pals: CGRAM palettes.
    -> dict(tiles = bytes shared by the bases (tile 0 empty), maps = [32 x 28 words a base], titles = [(first row, rows,
    map words with tile numbers from 0 | $2000 when the title's own, its own tiles)], colors = [per look: {palette: 16 words}],
    error = the sum of squared errors, 5 bits a channel)."""
    font = Font()
    pics = []
    for fr, title in [(b, None) for b in bases] + list(titles):
        if title is not None and font.layout(title) is None:
            raise BuildError(f"menubg: {title!r} has letters the title font lacks")
        pics.append(np.stack([_c15(compose(s, fr, title, alt, font)) for s, alt in looks], -1))
    every = np.stack(pics)
    flat = every.reshape(-1, len(looks))
    keys, at = np.unique(flat, axis=0, return_inverse=True)
    at = at.reshape(len(pics), H, W)
    cells = at.reshape(len(pics), 28, 8, 32, 8).transpose(0, 1, 3, 2, 4).reshape(-1, 64)
    uniq, which = np.unique(cells, axis=0, return_inverse=True)
    which = which.reshape(len(pics), 28, 32)
    hist = np.zeros((len(uniq), len(keys)))
    for i, u in enumerate(uniq):
        np.add.at(hist[i], u, 1)
    rgb = np.stack([keys & 31, keys >> 5 & 31, keys >> 10 & 31], -1).reshape(len(keys), -1)
    pal, pick, dist = _fit(hist, rgb, len(pals))
    err = float(sum(hist[i] @ dist[:, pal[k]].min(1) for i, k in enumerate(pick)))
    lut = [np.argmin(dist[:, p], 1) + 1 if p else np.zeros(len(keys), int) for p in pal]
    tiles, known, words = bytearray(32), {bytes(32): 0}, {}

    def word(i, store, table, base):
        idx = lut[pick[i]][uniq[i]].reshape(8, 8).astype(np.uint8)
        for k, f in enumerate((idx, idx[:, ::-1], idx[::-1], idx[::-1, ::-1])):
            e = encode_4bpp(f)
            for tb, flag in ((known, 0), (table, base)):
                if e in tb:
                    return tb[e] | flag | k << 14 | pals[pick[i]] << 10
        e = encode_4bpp(idx)
        table[e] = len(store) // 32
        store += e
        return table[e] | base | pals[pick[i]] << 10
    maps = [[word(i, tiles, known, 0) for i in which[b].reshape(-1)] for b in range(len(bases))]
    strips = []
    for n, (fr, _) in enumerate(titles):
        w, b = which[len(bases) + n], which[list(bases).index(fr)]
        rows = np.nonzero((w != b).any(1))[0]
        r0, r1 = int(rows[0]), int(rows[-1]) + 1
        own, table = bytearray(), {}
        strips.append((r0, r1 - r0, [word(i, own, table, 0x2000) for i in w[r0:r1].reshape(-1)], own))
    colors = [{pals[k]: [0] + [int(keys[i][n]) for i in p] + [0] * (15 - len(p)) for k, p in enumerate(pal)} for n in range(len(looks))]
    return dict(tiles=bytes(tiles), maps=maps, titles=[(a, b, c, bytes(d)) for a, b, c, d in strips], colors=colors, error=err,
                error_px=float((hist.sum(0) > 0).sum()))


def render(res, look, base, title=None):
    """The picture as the SNES shows it (checks)."""
    words, own = list(res["maps"][base]), b""
    if title is not None:
        r0, n, strip, own = res["titles"][title]
        words[32 * r0:32 * (r0 + n)] = strip
    out = np.zeros((H, W, 3), np.uint8)
    for i, w in enumerate(words):
        src = own if w & 0x2000 else res["tiles"]
        t = src[32 * (w & 0x3FF):32 * (w & 0x3FF) + 32]
        pal = res["colors"][look][w >> 10 & 7]
        for y in range(8):
            for x in range(8):
                sx, sy = 7 - x if w & 0x4000 else x, 7 - y if w & 0x8000 else y
                v = sum((t[2 * sy + (p & 1) + 16 * (p >> 1)] >> (7 - sx) & 1) << p for p in range(4))
                c = pal[v]
                out[i // 32 * 8 + y, i % 32 * 8 + x] = [(c >> s & 31) * 255 // 31 for s in (0, 5, 10)]
    return out
