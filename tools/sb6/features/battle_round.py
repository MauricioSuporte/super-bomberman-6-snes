"""The start of a Battle round as SB6 Unity's (StageIntro/BattleRoundEntrance.cs): the arena stops while the fanfare "Battle Start"
plays with 3, 2, 1 in the middle of the screen, a "1P".. cursor goes from each human player's HUD portrait to over their head and
moves up and down there, then "start", the music and the round. asm/battle_round.asm has the details; the fanfare and the voice
are features/voice_sfx.py's (BATTLE). Unity's numbers: BattleCountdownSeconds, CursorTravelSeconds, EntranceCursorSway, a dim of 20 %."""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .. import asar
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "battle_round.asm")
ASSETS = os.path.join(ROOT, "assets", "battle", "round")      # Unity's Sprites/CharacterSelect/Cursor, Fonts/Retro Gaming.ttf
FPS = 60.0988
SECONDS = 83520 / 22050
TOTAL = round(SECONDS * FPS)
TRAVEL = round(0.37 * FPS)
VOICE_AT = 210              # the fanfare falls under -40 dB at 3.62 s: "start" keys on ~7 frames after it is asked for
WHITE, DARK, GOLD = 15, 14, 5          # in OBJ palette 0 (features/bombs.py's $58)
PORTRAIT_Y = 5


def tiles():
    """32 tiles: 3, 2, 1 (16 x 32 each, tiles 4k and 4k + 2 as 16 x 16 pieces), "P" $0C, 1-5 $0D-$0F $1C-$1D, the arrow $1E."""
    page = np.zeros((16, 128), np.uint8)

    font = ImageFont.truetype(os.path.join(ASSETS, "Retro Gaming.ttf"), 22)
    for k, ch in enumerate("321"):
        img = Image.new("1", (16, 32))
        x0, y0, x1, y1 = font.getbbox(ch)
        ImageDraw.Draw(img).text(((15 - (x1 - x0)) // 2 - x0, (31 - (y1 - y0)) // 2 - y0), ch, font=font, fill=1)
        m = np.zeros((32, 16), np.uint8)
        a = np.array(img)
        m[1:, 1:][a[:-1, :-1]] = DARK
        m[a] = WHITE
        page[0:16, 32 * k:32 * k + 16], page[0:16, 32 * k + 16:32 * k + 32] = m[:16], m[16:]

    def small(mask, tile, color):
        x, y = 8 * (tile % 16), 8 * (tile // 16)
        m = np.zeros((9, 9), np.uint8)
        m[1:, 1:][mask] = DARK
        m[:8, :8][mask] = color
        page[y:y + 8, x:x + 8] = m[:8, :8]
    for name, t in zip("P12345", (12, 13, 14, 15, 28, 29)):
        small(np.array(Image.open(os.path.join(ASSETS, name + ".png")).convert("RGBA"))[..., 3] > 127, t, WHITE)
    small(np.array([[c == "#" for c in r] for r in (".#####..", "..###...", "...#....") + ("........",) * 5]), 30, GOLD)
    return b"".join(encode_4bpp(page[y:y + 8, x:x + 8]) for y in (0, 8) for x in range(0, 128, 8))


def apply(rb, w1, bh_tick):
    data = rb.alloc([r for r in rb.regions if r.startswith(("pad_", "free_"))], tiles(), "Battle round: countdown, players' cursors (OBJ)")
    call = w1["round_call"]
    stub = bytes(rb.d[off(call):off(call) + 4])
    if stub[0] != 0x22:
        raise BuildError("battle round: no JSL at its hook")
    region = max((r for r in rb.regions if r.startswith(("pad_", "free_"))), key=lambda r: rb.regions[r].free())
    start = rb.regions[region].cursor
    dbs = lambda v: ",".join(str(x & 0xFF) for x in v)
    defs = dict(ORG=f"${start:06X}", TILES=f"${data:06X}", BHTICK=f"${bh_tick:06X}", TOTAL=str(TOTAL), BEAT=str(-(-TOTAL // 3)),
                VOICEAT=str(VOICE_AT), CTRAVEL=str(TRAVEL), OFX="9", OFY="$FC", PORTY=str(PORTRAIT_Y),
                WAY=dbs(min(255, round(256 * (1 - t / TRAVEL))) for t in range(TRAVEL)),
                SWAY=dbs(round(1 - math.cos((t - TRAVEL) * 2 * math.pi / 63)) for t in range(63)))
    runs, s = asar.assemble_into(rb.d, ASM, defs)
    code = bytearray(rb.d[off(start):off(s["end"])])
    for o, x in runs:
        if not (off(start) <= o and o + len(x) <= off(s["end"])):
            raise BuildError("battle_round.asm wrote outside its section")
        code[o - off(start):o - off(start) + len(x)] = x
    if rb.alloc(region, bytes(code), "Battle round: its start (asm/battle_round.asm)") != start:
        raise BuildError("battle round: code moved")
    jsl = lambda a: b"\x22" + a.to_bytes(3, "little")
    rb.patch(call, stub, jsl(s["br_pads"]), "main loop: a Battle round's countdown holds everything")
    return dict(code=len(code))
