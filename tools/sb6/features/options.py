"""Title menus as SB6 Unity's (TitleScreenController: Main, GameModes, Options), instead of SB5's.

SB5's title menu (menu `$1036` = 0: NORMAL GAME / BATTLE GAME / OPTIONS) becomes Unity's main menu, GAME MODES /
ACHIEVEMENTS / OPTIONS (set 5 arrangement 8, drawn where SB5 drew its set 4 arrangement 5):
* GAME MODES: menu 5 (arrangement 9: NORMAL GAME / BATTLE GAME / STAGE CREATOR, 13 with BOSS RUSH); SB5's own checks of menu 0 items 0 / 1
  (players menu / Battle) test menu 5 now. B: the title menu. B in the players menu: GAME MODES.
* ACHIEVEMENTS: the scene, mode `$0B` (features/achievements.py); back on the title with the cursor on it
  (`$0199` = 2, asm/title_anim.asm `s_wait`).
* OPTIONS: menu 3 (arrangement 6: DISCORD / LANGUAGE / RESET SAVE). LANGUAGE: menu 6 (features/language.py). DISCORD shows a QR code (invite to the Super
  Bomberman 6 Discord server, `assets/options/discord_qr.png`) over the title on BG3; any button closes it.
  RESET SAVE: Unity's ResetSaveConfirm box (features/achievements.py: `FF 1A FE $20-$24`): CANCEL / RESET
  SAVE; it erases SB5's save files and the achievements. B: the title menu, cursor on OPTIONS.

Script VM (docs/ROM_MAP.md): the title's task runs `$C7:1872` every frame; an accepted item reaches the menu
checks at `$C7:18A3` after SB5's wait. The OPTIONS check (`$C7:18D5`) becomes a call to `s_confirm` (menus 0
and 3), then the stock checks go on. B: `$C7:19A6` (menu 1 -> SB5's back block) and `$C7:19AD` become one call
to `s_back`. While the QR or the reset box is up the menu is 4: SB5's cursor hop stops and the SB6 cursor
(`asm/title_anim.asm` `cursor`) leaves its confirmation face; the closing press is seen under menu 4 (one frame
before menu 3), so it does not start a new confirmation.

SB5's Options screen (mode `$0B`, with its Sound / Sound Test pages) and the Password screen (mode 7, only
reached from Options) are gone: their scripts, graphics and music are freed (`OLD_DATA`); mode 7 leads to the
title's record, mode `$0B` is the achievements scene.
"""
import os

from PIL import Image

from ..rombuild import BuildError
from .achievements import ARR_FIRST as ARR_RESET, RESET_BOX, RESET_DONE_FRAMES, SCENE_MODE
from . import achievements
from .language import ARR_LANG
from .title_text import text_tiles

SUBMENU, QRMENU, MODES, LANGS = 3, 4, 5, 6   # $1036 values: 0 the title menu, 1 players, 3 OPTIONS, 4 modal, 5 GAME MODES, 6 LANGUAGE
ARR_LOCK, ARR_LOCKED = 14, 15     # GAME MODES with the BOSS RUSH locked (darker), its message
ARR_RUSH = 13                     # after the reset box's (features/achievements.py)
ARR_OPTIONS, ARR_QR, ARR_TOP, ARR_MODES = 6, 7, 8, 9   # set 5 arrangements (features/title.py builds the table)
QR_SCALE = 4                      # pixels per module: one BG3 tile = 2 x 2 modules
QR_TILES = (20, 20)               # arrangement size in tiles (even width, quiet zone >= 4 modules)
QR_POS = (6, 4)                   # tile column / row on BG3 (x 48-207, y 32-191)
QR_LIGHT, QR_DARK = 2, 1          # BG3 palette 0: CGRAM 2 near white, 1 near black (SB5's text colors)
ATTR = 0x2000                     # priority, palette 0
# RESET SAVE in red (the owner's call): its letters are copies drawn with color 3 instead of 2, in BG3 palette 7
# (CGRAM 29 / 31: near black / red of the title's own colors, checked by red_ok against the title's CGRAM).
RED_PAL, RED_WORD = 7, "RESET SAVE"
SB5_TEXT = (3, 0x96, 0x5000)      # SB5's menu letters: set 3 archive $96 (raw, VRAM $5810), BG3 tiles from $5000

# SB5's menu letters (set 4 arrangement 5: NORMAL GAME / BATTLE GAME / OPTIONS, tiles $1xx of BG3 archive $96):
# top / bottom word.
SB5_LETTERS = {"I": (0x2128, 0x2127), "S": (0x2129, 0x212B), "O": (0x2116, 0x211E), "R": (0x2117, 0x211F),
               "A": (0x2119, 0x2121), "E": (0x211C, 0x2124), "M": (0x2118, 0x2120), "N": (0x2115, 0x211D),
               "T": (0x2125, 0x2127), "G": (0x211B, 0x2123), "L": (0x211A, 0x2122), "B": (0x2117, 0x2126),
               "P": (0x2117, 0x212A)}
LOCK_PAL = 4                      # BG3 palette of the locked BOSS RUSH: dark blue outline, grey (color 3)
TITLE_SET = 5                     # title.SET
SUB_W = 14                        # menu arrangements' width (STAGE CREATOR)
# Unity's TitleScreenController menus (Main, GameModes, Options) as far as the hack has them
MENUS = {"top": ("GAME MODES", "ACHIEVEMENTS", "OPTIONS"), "modes": ("NORMAL GAME", "BATTLE GAME", "STAGE CREATOR"),
         "rush": ("NORMAL GAME", "BATTLE GAME", "STAGE CREATOR", "BOSS RUSH"),   # once the Boss Rush is open (features/modes.py)
         "options": ("DISCORD", "LANGUAGE", "RESET SAVE")}

# SB5's menu block (title.py moves it up 7 rows, coop.py makes it 8 rows high): FF 91 x y w h layer.
MENU_CLEAR = bytes.fromhex("FF 91 09 0B 14 0C 03")
MENU_X, MENU_Y = 0x0B, 0x0B       # first menu row (set 4 arrangement 5 row $12 - 7)

# Freed (owner's call, 2026-11-18): everything only the Options (mode $0B) and Password (mode 7)
# screens read. Proofs (docs/FREE_SPACE.md):
#  * scripts $C7:00DE-$C7:0AB1: the mode $0B record ($C7:00DE), its handlers, the Options / Sound /
#    Sound Test scripts and tables, the mode 7 record ($C7:08BD) and the Password scripts, up to the boot
#    logo's record ($C7:0AB2). Only the mode table names them ($C6:0012 = mode 7, $C6:001E = mode $0B,
#    entry n - 1 at $C6:0000 + 3 * (n - 1)): no other script pointer (C6/C7) and no native LDA #$C7 pair
#    points inside; the scripts left in bank C7 do not skip into it. Both entries now point at mode 2's.
#  * set 3 archive $92 (Options tiles, raw, `29 92` at $C7:012A; also set 0 $F1, set 6 $95, set 8 $CD)
#    and archive $25 (Options / Password background, LZ, `29 25` at $C7:0108 and $C7:0905; set 0 $84,
#    set 6 $28, set 8 $60: every other `27/28/29` hit with those ids decodes as data or another set; no
#    native load). $25's first byte stays (the decompressor of archive $24 reads one byte past it).
#  * set 6 arrangements $C3 (frame), $DA (menu), $DB/$DC (Stereo / Mono), $DD (Sound Test page) and
#    set 4 $C6/$C7 (Password), drawn only by `FF 8D` inside the freed scripts; no native caller
#    passes those set 4 / set 6 ids.
#  * Password music, music id $1B: its sequence (sound set $41 = $26 + id, upload list) and song $1A's
#    upload list (directory / tuning, `$DA:CEFE`, no other song record names it); requested only by
#    `42 1B 00` at $C7:093C. The song record and its samples (shared with songs 1, 9, $0C, $0E, $14,
#    $19) stay.
# Kept: set 3 archives $1D, $22, $26, $66 and palettes $1B, $1C, $41 (Battle, the Normal Game menu and
# other scenes load the same ids), set 13 palettes $BB-$C3 (the Password fade; that fade's ids are
# computed, as the $C4-$D5 ones of other screens), menu SFX (shared).
OLD_DATA = [
    ("free_c7_options", 0xC700DE, 2516, 0x9490F331,
     "freed SB5 Options / Sound Test / Password scripts (modes $0B and 7)"),
    ("free_e3_options", 0xE30000, 0x1280, 0x8015F6A4, "freed SB5 Options screen tiles (set 3 archive $92)"),
    ("free_d4_options", 0xD49DFE, 4523, 0x3804E1F1, "freed SB5 Options / Password background (set 3 archive $25)"),
    ("free_e1_options", 0xE19DD9, 633, 0xFFDCD856, "freed SB5 Options frame arrangement (set 6 $C3)"),
    ("free_e1_options2", 0xE1C03F, 3160, 0x481AB2B0,
     "freed SB5 Options / Sound Test arrangements (set 6 $DA-$DD)"),
    ("free_e2_password", 0xE2C3FB, 936, 0x182873DC, "freed SB5 Password arrangements (set 4 $C6/$C7)"),
    ("free_d9_password", 0xD9D641, 341, 0xBA1C584C, "freed SB5 Password music sequence (sound set $41)"),
    ("free_da_password", 0xDACEFE, 44, 0xBCBFF762, "freed SB5 Password song upload list (song $1A)"),
]
MODE_TABLE, TITLE_RECORD = 0xC60000, 0xC7177A


def free_old(rb):
    for name, start, size, crc, purpose in OLD_DATA:
        rb.free_old(name, start, size, crc, purpose)
    rb.patch(MODE_TABLE + 3 * (7 - 1), rb.le24(0xC708BD), rb.le24(TITLE_RECORD),
             "mode $07 (freed Password screen) -> the title's record")


def _qr_modules(asset_dir):
    img = Image.open(os.path.join(asset_dir, "discord_qr.png")).convert("L")
    w, h = img.size
    if w != h:
        raise BuildError("discord_qr.png: not square")
    px = img.load()
    return [[px[x, y] < 128 for x in range(w)] for y in range(h)]


def red_ok(cgram):
    """True when BG3 palette RED_PAL of the title's CGRAM words has a dark outline (1) and a red (3)."""
    rgb = lambda c: (c & 31, c >> 5 & 31, c >> 10 & 31)
    (r1, g1, b1), (r3, g3, b3) = rgb(cgram[4 * RED_PAL + 1]), rgb(cgram[4 * RED_PAL + 3])
    return max(r1, g1, b1) <= 8 and r3 >= 20 and g3 <= 10 and b3 <= 10


def glyphs(asset_dir, first_tile, rom=None):
    """-> (2bpp tiles from `first_tile`, {menu: arrangement words (SUB_W x 4 or 6)}, QR arrangement words).

    D, C, H and V are drawn (title_text.ART, SB5's letter style); the others are SB5's own menu tiles (set 4
    arrangement 5). The QR uses one tile per 2 x 2 modules (16 tiles)."""
    art, top, bottom = text_tiles("DCHVU", first_tile, ATTR, art=True)
    d, c = (0x2117, bottom[0]), (0x211B, bottom[1])     # tops: SB5's B/R/P and G tiles
    letters = dict(SB5_LETTERS, D=d, C=c, H=(top[2], bottom[2]), V=(top[3], bottom[3]), U=(top[4], bottom[4]))
    blank = 0x2105                                       # SB5's blank cell in the menu text
    menus = {}
    for name, words in MENUS.items():
        rows = []
        for word in words:
            if len(word) > SUB_W:
                raise BuildError(f"options: {word!r} is wider than the menu")
            rows += [[blank if ch == " " else letters[ch][k] for ch in word] + [blank] * (SUB_W - len(word))
                     for k in (0, 1)]
        menus[name] = [w for row in rows for w in row]

    if rom is not None:                                  # RESET SAVE: red copies of its letters' tiles
        gset, arc, chr0 = SB5_TEXT
        a = rom.archive(gset, arc)
        sb5, _ = rom.archive_data(gset, arc)
        n_art = len(art) // 16

        def tile_data(word):
            t = word & 0x3FF
            if first_tile <= t < first_tile + n_art:
                return art[16 * (t - first_tile):16 * (t - first_tile) + 16]
            o = 2 * (chr0 + 8 * t - a["vram"])
            if not 0 <= o <= len(sb5) - 16:
                raise BuildError(f"options: BG3 tile {t:03X} is not in SB5's menu letters")
            return sb5[o:o + 16]

        def red(data):                                   # color 2 -> 3 (bit plane 0 set where plane 1 is)
            return bytes(b | data[i + 1] if i % 2 == 0 else b for i, b in enumerate(data))

        reds, rows = {}, menus["options"]
        k = MENUS["options"].index(RED_WORD)
        for i in range(2 * SUB_W * k, 2 * SUB_W * (k + 1)):
            w = rows[i]
            if w == blank:
                continue
            data = red(tile_data(w))
            if data not in reds:
                reds[data] = first_tile + n_art + len(reds)
            rows[i] = ATTR | RED_PAL << 10 | reds[data]
        rows = menus["rush"]
        for i in range(2 * SUB_W * 3, len(rows)):         # BOSS RUSH locked: the stroke in color 3 (palette LOCK_PAL)
            if rows[i] == blank:
                continue
            data = red(tile_data(rows[i]))
            if data not in reds:
                reds[data] = first_tile + n_art + len(reds)
            menus.setdefault("lock", rows[:2 * SUB_W * 3] + [blank] * 2 * SUB_W)[i] = ATTR | LOCK_PAL << 10 | reds[data]
        art = art + b"".join(reds)
    qr_first = first_tile + len(art) // 16
    tiles = bytearray(art)
    for combo in range(16):                              # bit 0 top left, 1 top right, 2 bottom left, 3 bottom right
        rows8 = []
        for y in range(8):
            r = []
            for x in range(8):
                bit = (x >= 4) | (y >= 4) << 1
                r.append(QR_DARK if combo >> bit & 1 else QR_LIGHT)
            rows8.append(r)
        for row in rows8:
            p0 = sum((v & 1) << (7 - x) for x, v in enumerate(row))
            p1 = sum((v >> 1 & 1) << (7 - x) for x, v in enumerate(row))
            tiles += bytes([p0, p1])
    mods = _qr_modules(asset_dir)
    n = len(mods)
    tw, th = QR_TILES
    ox, oy = (2 * tw - n) // 2, (2 * th - n) // 2
    if min(ox, oy, 2 * tw - n - ox, 2 * th - n - oy) < 4:
        raise BuildError(f"QR code of {n} modules does not fit {tw}x{th} tiles with a 4-module quiet zone")

    def dark(mx, my):
        mx, my = mx - ox, my - oy
        return 0 <= mx < n and 0 <= my < n and mods[my][mx]

    qr = []
    for ty in range(th):
        for tx in range(tw):
            combo = sum(1 << b for b, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1)))
                        if dark(2 * tx + dx, 2 * ty + dy))
            qr.append(ATTR | (qr_first + combo))
    return bytes(tiles), menus, qr


def arrangements(arrangement, menus, qr):
    """Set 5 arrangements 6 (OPTIONS), 7 (QR), 8 (title menu), 9 (GAME MODES) for title.arrangement's table."""
    arr = lambda name: arrangement(SUB_W, 2 * len(MENUS[name]), MENU_X, MENU_Y, menus[name])
    return [arr("options"), arrangement(QR_TILES[0], QR_TILES[1], QR_POS[0], QR_POS[1], qr), arr("top"), arr("modes")]


def late_arrangements(arrangement, menus):
    """Arrangements ARR_RUSH (GAME MODES), ARR_LOCK, ARR_LOCKED."""
    bx, by, bw, bh = achievements.LOCKED_BOX
    return [arrangement(SUB_W, 2 * len(MENUS["rush"]), MENU_X, MENU_Y, ws) for ws in (menus["rush"], menus["lock"])] \
        + [arrangement(bw, bh, bx, by, achievements.PREP["reset_words"][3])]


def accept_script(s_accept):
    """An accepted title item: the cursor's confirmation (title_anim's s_accept); the locked BOSS RUSH: SB5's refusal sound and
    Unity's message for 2 s or until a button."""
    md = lambda n: bytes([0xFF, 0x1A, 0xF3, n])          # asm/modes.asm
    ach = lambda n: bytes([0xFF, 0x1A, 0xFE, n])         # asm/achievements.asm
    refuse = (bytes.fromhex("42 03 02") + ach(0x25) + ach(0x21) + bytes([0xFF, 0x8D, ARR_LOCKED, TITLE_SET, 3, 0, 0]) + md(0x37)
              + bytes([0xFF, 0x91, *achievements.LOCKED_BOX, 3]) + b"\x00")
    return md(0x36) + bytes([0x49, len(refuse)]) + refuse + bytes([0x24]) + s_accept.to_bytes(3, "little") + b"\x00"


def _skip_if_not(addr, value, body):
    """`5D addr 86 value 49 n` + body: body runs when [addr] == value."""
    if len(body) > 127:                 # the skip is signed: 128+ jumps back
        raise BuildError(f"options script block too long ({len(body)} bytes)")
    return bytes([0x5D, addr & 0xFF, addr >> 8, 0x86, value, 0x49, len(body)]) + body


def _set(addr, value):
    return bytes([0x5B, value, 0x5F, addr & 0xFF, addr >> 8])


def _jump(at, to):
    """`44 rel16` at offset `at` of a script to offset `to` (relative to the op's end)."""
    rel = to - (at + 3)
    return bytes([0x44, rel & 0xFF, rel >> 8 & 0xFF])


def apply(rb, title_set, scene_record):
    """Patches the title menu script (after title.py and coop.py); mode $0B -> the achievements scene."""
    cursor_y = bytes.fromhex("24 B5 1A C7")          # $C7:1AB5: cursor Y = item * 16 + base
    draw = lambda arr, s=title_set: bytes([0xFF, 0x8D, arr, s, 0x03, 0x00, 0x00])
    wait1 = bytes.fromhex("FD 0E 01 00 00")           # sleep one frame (as SB5's $C7:1B36)
    push_start = bytes.fromhex("FF 8D 04 04 03 00 00")
    back_sfx = bytes.fromhex("42 03 02")
    if bytes(rb.d[0x0718B6:0x0718BD]) != MENU_CLEAR:
        raise BuildError("options: the title's menu clear block is not the expected one")
    rb.patch(MODE_TABLE + 3 * (SCENE_MODE - 1), rb.le24(0xC700DE), rb.le24(scene_record),
             "mode $0B (SB5's Options, freed) -> the achievements scene")
    # SB5's main menu draws (mode 2 setup, intro path, back block) -> Unity's title menu
    for at in (0xC6FE49, 0xC717FB, 0xC719BE):
        rb.patch(at, bytes.fromhex("FF 8D 05 04 03 00 00"), draw(ARR_TOP), "title: Unity's menu (GAME MODES ...)")
    # SB5's NORMAL GAME / BATTLE GAME items: menu 0 -> GAME MODES (menu 5)
    rb.patch(0xC718A8, bytes.fromhex("5D 36 10 86 00"), bytes([0x5D, 0x36, 0x10, 0x86, MODES]),
             "title: NORMAL GAME is GAME MODES' item 0")
    rb.patch(0xC71941, bytes.fromhex("5D 36 10 86 00"), bytes([0x5D, 0x36, 0x10, 0x86, MODES]),
             "title: BATTLE GAME is GAME MODES' item 1")

    def menu(arr, m, item, last):
        return MENU_CLEAR + draw(arr) + _set(0x1036, m) + _set(0x1032, item) + _set(0x1037, last) + cursor_y

    md = lambda n, fill=b"": bytes([0xFF, 0x1A, 0xF3, n]) + fill          # asm/modes.asm
    four = menu(ARR_RUSH, MODES, 0, 3)
    three = menu(ARR_LOCK, MODES, 0, 3)             # locked: shown all the same, darker (Unity's bossRushLockedAlpha)
    open_modes = md(0x33) + bytes([0x49, len(four) + 2]) + four + bytes([0x45, len(three)]) + three
    # GAME MODES' items: all but BATTLE GAME and STAGE CREATOR open the players menu; the op keeps which one
    rb.patch(0xC718AF, bytes.fromhex("5D 32 10 86 00"), md(0x34, b"\x00"),
             "title: BOSS RUSH is GAME MODES' item 3 (asm/modes.asm)")
    open_opts = menu(ARR_OPTIONS, SUBMENU, 0, 2)
    # LANGUAGE: each one in its own words, the cursor and the gold on the one chosen ($39); A: kept ($38), OPTIONS again in it
    open_langs = MENU_CLEAR + draw(ARR_LANG) + _set(0x1036, LANGS) + md(0x39) + _set(0x1037, 2) + cursor_y
    set_lang = md(0x38) + push_start + menu(ARR_OPTIONS, SUBMENU, 1, 2)
    # ACHIEVEMENTS: the scene (as SB5's OPTIONS did: flag 6, the mode, then the task waits for the fade-out)
    # ($1036 = 4 on the way back: the call site ends the task at $C7:1AA3 as SB5's OPTIONS did)
    to_scene = _set(0x1036, QRMENU) + bytes([0x06, 0x06, 0x0F, SCENE_MODE, 0x00])
    qx, qy = QR_POS
    # W34SEL shadow $0307: $08 (BG3 window 2, the PUSH START blink, set at $C1:46D6) would cut a band out of the QR
    show = _set(0x1036, QRMENU) + _set(0x0307, 0x00) + draw(ARR_QR)
    loop = wait1 + bytes.fromhex("30 FF 31 FF")       # any pad, any new button
    back = -(len(loop) + 3)
    loop += bytes([0x48, back & 0xFF, back >> 8 & 0xFF])   # none: wait again
    close = (bytes([0xFF, 0x91, qx, qy, QR_TILES[0], QR_TILES[1], 0x03]) + push_start
             + draw(ARR_OPTIONS) + _set(0x0307, 0x08) + wait1 + _set(0x1036, SUBMENU) + _set(0x1032, 0) + cursor_y)
    s_reset = rb.alloc("bulk", reset_script(draw, wait1, push_start, cursor_y),
                       "script: title RESET SAVE box (features/options.py)")
    confirm = (_skip_if_not(0x1036, 0, _skip_if_not(0x1032, 0, open_modes + b"\x00"))
               + _skip_if_not(0x1036, 0, _skip_if_not(0x1032, 1, to_scene))
               + _skip_if_not(0x1036, 0, _skip_if_not(0x1032, 2, open_opts + b"\x00"))
               + _skip_if_not(0x1036, SUBMENU, _skip_if_not(0x1032, 0, show + loop + close + b"\x00"))
               + _skip_if_not(0x1036, SUBMENU, _skip_if_not(0x1032, 1, open_langs + b"\x00"))
               + _skip_if_not(0x1036, LANGS, set_lang + b"\x00")
               + _skip_if_not(0x1036, SUBMENU, _skip_if_not(0x1032, 2, bytes([0x24]) + rb.le24(s_reset)))
               + b"\x00")
    s_confirm = rb.alloc("free_c7_options", confirm, "script: title menus (features/options.py)")

    # $C7:18D5: 5D 36 10 86 00 49 11 5D 32 10 86 02 49 0A 06 06 0F 0B 44 B9 01 (OPTIONS -> mode $0B)
    old = bytes.fromhex("5D 36 10 86 00 49 11 5D 32 10 86 02 49 0A 06 06 0F 0B 44 B9 01")
    # then on to $C7:18ED (the other menus' checks), as the stock 49 skips did ($C7:18EA jumps to the loop)
    new = bytes([0x24]) + rb.le24(s_confirm) + bytes([0x5D, 0x36, 0x10, 0x86, QRMENU, 0x49, 0x03])
    new += bytes([0x44]) + (0x1AA3 - (0x18D5 + len(new) + 3)).to_bytes(2, "little", signed=True)
    new += bytes([0x45, 0x18ED - (0x18D5 + len(new) + 2)])
    if bytes(rb.d[0x071AA3:0x071AA4]) != b"\x00":
        raise BuildError("options: $C7:1AA3 is not the title task's end")
    rb.patch(0xC718D5, old, new + b"\xFF" * (len(old) - len(new)), "title: the SB6 menus' items")

    # B: $C7:19A6 5D 36 10 86 01 47 07 (menu 1 -> back block $C7:19B4), $C7:19AD 5D 36 10 86 02 49 1F
    stock_back = bytes(rb.d[0x0719B4:0x0719D3])
    if stock_back[:3] != back_sfx or stock_back[-4:] != cursor_y:
        raise BuildError("options: unexpected back block at $C7:19B4")
    back_s = (_skip_if_not(0x1036, 2, stock_back + b"\x00")
              + _skip_if_not(0x1036, 1, back_sfx + open_modes + b"\x00")
              + _skip_if_not(0x1036, MODES, back_sfx + menu(ARR_TOP, 0, 0, 2) + b"\x00")
              + _skip_if_not(0x1036, LANGS, back_sfx + menu(ARR_OPTIONS, SUBMENU, 1, 2) + b"\x00")
              + _skip_if_not(0x1036, SUBMENU, back_sfx + menu(ARR_TOP, 0, 2, 2)) + b"\x00")
    s_back = rb.alloc("free_c7_options", back_s, "script: title B in the SB6 menus (features/options.py)")
    # Attract demo: SB5's title timer ($C5:6ECA, 30 x 64 frames without new input, then $C5:6EF3
    # switches to a demo mode) would cut a QR scan short. Its "new action?" test (JSR $6F2C) answers
    # yes while the title (mode 2) shows menu 3 or more (OPTIONS, QR / box, GAME MODES). M 8-bit, DBR in WRAM range.
    stub = bytes.fromhex("AD 31 10 C9 02 D0 0A AD 36 10 C9 03 90 03 A9 01 60 4C 2C 6F")
    at = rb.alloc("c5", stub, "title: no attract demo in the SB6 submenus (features/options.py)")
    rb.patch(0xC56ECA, bytes.fromhex("20 2C 6F"), bytes([0x20, at & 0xFF, at >> 8 & 0xFF]),
             "title: attract demo timer waits in the SB6 submenus")
    rel = 0xC719D3 - 0xC719B4
    rb.patch(0xC719A6, bytes.fromhex("5D 36 10 86 01 47 07"), bytes.fromhex("45 05 FF FF FF FF FF"),
             "title: B in the players menu -> s_back")
    rb.patch(0xC719AD, bytes.fromhex("5D 36 10 86 02 49 1F"),
             bytes([0x24]) + rb.le24(s_back) + bytes([0x44, rel, 0x00]), "title: B in the SB6 menus")
    # Back from the achievements scene ([$0199] = 2, set by its task): the cursor on GAME MODES, as from any screen. The title's task 8
    # clears the item after the fade-in ($C7:1863 5B 00 5F 32 10 5B 00 5F 38 10), after s_wait: it is done there.
    clear = bytes.fromhex("5B 00 5F 32 10 5B 00 5F 38 10")
    ach_back = clear + _skip_if_not(0x0199, 2, _set(0x0199, 0)) + b"\x00"
    s_ach = rb.alloc("bulk", ach_back, "script: title cursor back from the achievements (features/options.py)")
    rb.patch(0xC71863, clear, bytes([0x24]) + rb.le24(s_ach) + bytes([0x45, 0x04]) + b"\xFF" * 4,
             "title: cursor on ACHIEVEMENTS back from its scene")
    return dict(s_confirm=s_confirm, s_back=s_back, s_reset=s_reset)


def reset_script(draw, wait1, push_start, cursor_y):
    """RESET SAVE (called from s_confirm, menu 3 item 2): the box until CANCEL / B, or RESET SAVE (erase, "SAVE
    DATA ERASED" for RESET_DONE_FRAMES); then OPTIONS again, cursor on RESET SAVE."""
    op = lambda n: bytes([0xFF, 0x1A, 0xFE, n])
    s = bytearray(_set(0x1036, QRMENU) + _set(0x0307, 0x00) + op(0x20) + op(0x21))
    top = len(s)
    s += _skip_if_not(0x1032, 0, draw(ARR_RESET)) + _skip_if_not(0x1032, 1, draw(ARR_RESET + 1)) + op(0x22)
    # $1037: 0 moved (draw again), 1 erase, 2 leave
    body = _jump(len(s) + 7, top)
    s += _skip_if_not(0x1037, 0, body)
    s += _skip_if_not(0x1037, 1, op(0x23) + draw(ARR_RESET + 2) + bytes([0xFD, 0x0E, RESET_DONE_FRAMES, 0, 0]))
    bx, by, bw, bh = RESET_BOX
    s += (op(0x24) + bytes([0xFF, 0x91, bx, by, bw, bh, 0x03]) + push_start + draw(ARR_OPTIONS)
          + _set(0x0307, 0x08) + wait1 + _set(0x1036, SUBMENU) + _set(0x1032, 2) + _set(0x1037, 2) + cursor_y + b"\x00")
    return bytes(s)
