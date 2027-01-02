"""Super Bomberman 1's 1-1 music as a Hudson (SB5 driver) song.

assets/sound/sb1_w1_song.txt (tools/sb1_song.py, from the S-DSP writes of SB1's own driver) lists the
song's notes on its musical grid (24 units per row, the 16th note): start, length until the release,
sample, S-DSP pitch, volumes L/R and SB1's voice. The build turns them into a Hudson song and uploads
SB1's own samples (assets/sound/sb1_stage_w1.bin) with SB1's ADSR and release GAIN:

  * one track per musical line (SB1 deals its notes to voices 3-7 as they come; here the notes of a sample
    group, simultaneous ones split by pitch) on channels 2-7 (CHANNELS: the sparsest line on 2, where
    SB5's stage SFX cut in); a note keeps its length up to the release (Hudson's key-off writes the
    instrument's release GAIN, as SB1 does), then rests; intro, loop point (EB) at the loop row, jump back
    (EC) at the end;
  * pitch: per sample a tuning multiplier (entry $FE00 + 4 * dir) that puts SB1's pitches on Hudson's
    semitones; volume: the Hudson volume / pan pair whose S-DSP VOL L/R is closest to SB1's;
  * bars (16 rows) used more than once by any line become subroutines (DF addr ... FF; they set their
    own instrument / octave / volume / pan), a bar repeated in a row a DD n ... DE loop;
  * tempo: op D1 with Hudson's tick (4 ms * 256 / $38 per unit, $38 from the tempo byte) = row / 24.

It replaces SB5's ZONE1 song (set $2C = its sequence, song 5 = its samples) on the STAGES, uploaded with
it while the stage loads (asm/title_music.asm sb1m_song, hooked at the song upload $C0:0E9C): music id 6
then only sends command 1, as in SB5, with no upload once the stage runs. Commands 2-4 of SB5's song
(the stage start jingle and the others) are kept: their data stays where SB5 has it ($3E00-$4240), with
their samples (directory entries $02, $03, $0B-$0D) moved where there is room. ARAM: the song table at
$3000 (command 1 -> SB1's song, 2-4 -> SB5's), SB1's samples from $8000, the rest (SB1's header, tracks
and subroutines, the jingles' samples) in the free parts of $300C-$43FF and $8000-$F4FF: the song and
the jingles use an echo delay of 1 (buffer $F500-$FCFF; none of them has an echo voice).
"""
import functools
import math
import os
import struct

from .. import brr
from ..rombuild import BuildError
from ..romlib import off
from . import crowd
from . import title_music as tm

# World 1 stages that play SB1 songs: (stage id, song name: assets/sound/sb1_<name>_song.txt, SB1's sound RAM
# assets/sound/sb1_stage_<name>.bin (from $0800), its sample directory there: SB1 DSP register DIR, World 3 has $2400)
# 1-1 to 1-5 play the songs converted from SB1's own driver (sb1_w<n>_song.txt); 1-6 and 1-7 the MIDI ones
STAGES = [(0x0D, "w1", 0x2300), (0x11, "w2", 0x2300), (0x18, "w3", 0x2400), (0x10, "w4", 0x2300), (0x17, "w6", 0x2300),
          (0x67, "w5", 0x2400), (0x69, "w5", 0x2400), (0x6B, "w5", 0x2400),      # 1-6's duels: SB1 World 5 (song $14)
          (0x68, "boss", 0x2400),           # 1-7: SB1's boss song ($0A, 2-8's clown), converted from SB1's driver
          # World 2: SB2's own songs, what Unity's WAVs are rips of: SB2's sequences and samples (SB2_NATIVE; 2-1 = its stage $10's, 2-2
          # $20's, 2-3 $30's, 2-4 $40's, 2-5 $50's, 2-6 "Boss", 2-7 "Boss Machine"; "w21m" - "w27m" = the versions before, unused)
          (0x1C, "w21sb2", 0x5800), (0x23, "w22sb2", 0x5800), (0x24, "w23sb2", 0x5800), (0x27, "w24sb2", 0x5800),
          (0x25, "w25sb2", 0x5800), (0x26, "w26sb2", 0x5800), (0x6A, "w27sb2", 0x5800),
          (0x2B, "w31sb3", 0xFD00),        # 3-1: SB3's own "Swamp Attack" (its music id 12), as 3-2's; "w31m" = the MIDI version
          (0x2C, "w32sb3", 0xFD00),        # 3-2: SB3's own "Firestorm" (its music id 13, what Unity's Stage_3-2Room3.wav is a rip of):
                                           # its sequence and samples (NATIVE; "w32m" = the MIDI version the owner found irritating)
          (0x2D, "w33sb3", 0xFD00),
          (0x30, "w34sb3", 0xFD00),
          (0x2F, "w35sb3", 0xFD00),
          (0x2E, "w36sb3", 0xFD00),
          (0x31, "w37sb3", 0xFD00),
          (0x6C, "w37sb3", 0xFD00),        # 3-8: SB3's only world boss song (id 18, asked by every planet's boss script $C6:3593-371D),
                                           # as 3-7 (the owner, 2027-01-01); id 19 ("w38sb3", unused) is its last boss's
          (0x33, "w3hm", 0x5800),          # the World 3 Hall (a stage, features/world3.py HALL): level-warp-screen.mid
          (0x0B, "achm", 0x5800),          # not a stage: mode $0B, the achievements scene (tools/compose_ach.py, an original piece)
          (0x07, "credm", 0x5800),         # not a stage: mode 7, the credits after 3-8 (tools/compose_credits.py, an original piece)
          # not stages: the Battle arenas' (asm/arena.asm; the player's choice MUSIC, key $D0 + it), Unity's BattleModeMusics: SB2's
          # (its music ids 91, 101, 111) and SB3's (id 34); its two SB5 ones are SB5's own ids $14 / $15
          (0xD0, "bt1sb2", 0x5800), (0xD1, "bt2sb2", 0x5800), (0xD2, "bt3sb2", 0x5800), (0xD3, "btsb3", 0xFD00),
          # a battle's end (asm/battle_win.asm sets the key): SB4's own score board and victory songs (its music ids 21 and 22, what
          # Unity's "09 Scoreboard" and "10 Victory" are rips of; tools/sb3_song.py sb4) and SB1's draw (SB1's driver, as World 1's)
          (0xD6, "score4", 0x5300), (0xD7, "vic4", 0x5300), (0xD8, "draw", 0x2300),
          (0xE2, "savem", 0x5800),         # not a stage: the save files' and character selection's song (tools/compose_menus.py; uploaded by
          (0xE3, "battlem", 0x5800),       # asm/title_music.asm menu_song under the key $E0 + track); the Battle Mode menus'
          (0xE4, "rushm", 0x5800),         # the Boss Rush's menus (and its character selection): track 2 with !BR set
          (0x03, "w3map3", 0xFD00)]        # not a stage: mode 3, the world map's Hudson song (ZONE3 only: ZONE1 / ZONE2 play SB1's /
                                           # SB2's drivers): SB3's own planet map song (its music id 3), played from its sequence
                                           # and samples (NATIVE, sb3_planets.bin) since 2026-12-13; the owner's call 2026-12-12:
                                           # the planet-select.mid versions "w3mapm" were rejected) instead of SB5's map song (set
                                           # $2A song 3, asm/title_music.asm sb1m_song)
# songs made by tools/midi_song.py from a MIDI (sb1_w5m_song.txt: khinsider's level.mid) play the samples of an
# SB1 song's sound RAM image: song name -> image name
IMAGES = {"bossm": "boss", "w1m": "w1", "w2m": "w2", "w3m": "w3", "w4m": "w4", "w5m": "w5", "w6m": "w6"}
# songs whose image is not sb1_stage_<name>.bin (also from $0800), and their drums (one line; default DRUMS)
IMAGE_FILES = {"w21m": "sb2_world_map.bin", "w22m": "sb2_world_map.bin", "w23m": "sb2_world_map.bin", "w24m": "sb2_world_map.bin",
               **{f"w2{n}sb2": "sb2_world_map.bin" for n in range(1, 8)},
               "w25m": "sb2_world_map.bin", "w26m": "sb2_world_map.bin", "w27m": "sb2_world_map.bin",
               "savem": "sb2_world_map.bin", "battlem": "sb2_world_map.bin", "rushm": "sb2_world_map.bin",
               **{f"bt{n}sb2": "sb2_world_map.bin" for n in range(1, 4)}, "btsb3": "sb3_battle.bin",
               "score4": "sb4_scoreboard.bin", "vic4": "sb4_victory.bin",
               "achm": "sb2_world_map.bin", "credm": "sb2_world_map.bin", "w31m": "sb2_world_map.bin", "w32m": "sb2_world_map.bin", "w3hm": "sb2_world_map.bin",
               "w3mapm": "sb2_world_map.bin", "w3map3": "sb3_planets.bin", "w31sb3": "sb3_swamp_attack.bin", "w32sb3": "sb3_firestorm.bin",
               "w33sb3": "sb3_w33.bin", "w34sb3": "sb3_w34.bin", "w35sb3": "sb3_w35.bin", "w36sb3": "sb3_w36.bin", "w37sb3": "sb3_w37.bin", "w38sb3": "sb3_w38.bin"}
SONG_DRUMS = {"w21m": (0x02, 0x0B), "w22m": (0x02, 0x03, 0x07, 0x0B, 0x0C), "w23m": (0x02, 0x07, 0x0B, 0x0C, 0x1C),
              "w24m": (0x02, 0x03, 0x07, 0x0B), "w25m": (0x02,), "w26m": (0x02, 0x0B), "w27m": (0x02, 0x0B),
              "savem": (0x02, 0x07, 0x0B), "battlem": (0x02, 0x07, 0x0B), "rushm": (0x02, 0x07, 0x0B),
              "achm": (0x02, 0x0B), "credm": (0x02, 0x0B), "w31m": (0x02, 0x07, 0x0B), "w32m": (0x02, 0x0B), "w3hm": (), "w3mapm": (0x02, 0x07, 0x0B), "w3map3": ()}
BAR_ROWS = {"w21m": 8, "w22m": 8, "w23m": 8, "w24m": 8, "w25m": 4, "w26m": 8, "w27m": 8,
            "w2": 8, "w3": 8, "w4": 8, "w5": 8, "w6": 4, "boss": 4}      # rows a subroutine covers (default a bar, 16): half bars save 900 bytes there
# 1-6's duels load SB5's boss music (id $0F = set $35 + song $0E, kept for 1-7) and play it after the intro:
# their type 01 scripts' FF A0 0F (load, while the stage loads) and 42 0F 00 (play, ~500 frames in; another id
# than the one loaded would upload it then: ~90 frames frozen) name id 6 instead (ZONE1's, which sb1m_song
# replaces with the list of the stage)
# units a row a song may use (default: 24, 16 or 12, the closest tempo): World 5's 8 channels of dense notes on
# 4.2 ms ticks kept Hudson's driver too busy to answer the CPU's sound commands at once (Hudson's handshake
# $C0:0E7F waits for the echo: 1-6 fell to 47 fps with 4 players); 12 units a row halve its ticks
# songs too long to leave the cornered sound's part B free (World 2's and the boss's driver songs): their
# list takes that ARAM too (gs_song = SB1M_SONG never sends B, the cornered sound plays part A only)
NO_PART_B = {"score4", "vic4", "draw", "bt1sb2", "bt2sb2", "bt3sb2", "btsb3", "savem", "battlem", "rushm", "w2", "boss", "achm", "credm", "w3mapm", "w3map3"}          # achm / w3mapm / w3map3: no stage SFX in the achievements scene / on the map
# SB1 samples kept at a lower rate (song name -> ((srcn, rate factor), ...)), their notes' pitch scaled up.
# Re-encoding to BRR adds noise that grows as the rate drops: at half the rate World 2's piano sounded grainy
# (BRR noise -34 dB), at 0.9 it is -44 dB, and the piano has nothing above 8 kHz to lose (-48 dB).
# Even 0.9 was audible on World 2's piano ($00, 10 KB, what would make room for the cornered sound's part B and
# SB6's voices in 1-2): none kept
SLOW_RATE = {}
# songs that leave the SB6 menu SFX samples' ARAM alone ($B900-$DCFF, title_music.SFX_BASE): the menus'
MENU_SONGS = {"savem", "battlem", "rushm"}
# songs that leave no room for a ring while they play (1-2: 618 bytes): "good" only, its ring = an SB1 sample's
# ARAM (song name -> srcn). The clear jingle is the stage's last sound (the next stage uploads its own song), and
# the song does not play then; no "start" (it plays before the music)
GOOD_RING = {"w2": 0x00}
VOICE_INST_CROWD = 30   # 1-6 (the crowd owns instrument 29 / entry $3E): instrument nothing of its set defines
SONG_UNITS = {"draw": (24,), "savem": (12, 8), "battlem": (12, 8), "rushm": (12, 8), "w5": (12,), "w5m": (12,), "w3m": (16,), "w6m": (12,), "w21m": (12,), "w22m": (12,), "w23m": (12,), "w24m": (12,), "w25m": (12,), "w26m": (12,), "w27m": (12,), "achm": (12,), "credm": (12,), "w31m": (12,), "w32m": (12,), "w3hm": (12,), "w3mapm": (12,)}
MUSIC_SCRIPTS = {0x68: (0xC71D71, 0xC71D80), 0x67: (0xC71B93, 0xC71BA2), 0x69: (0xC71F1D, 0xC71F2C), 0x6B: (0xC7215A, 0xC72169),
                 0x6A: (0xC7200E, 0xC7201D), 0x6C: (0xC722EA, 0xC722F9)}   # (3-8: SB3 id 19)
# 2-1's and 2-2's scripts: load (FF A0 07) and play (42 07 00) music id 7, ZONE2's -> id 6, as World 1's
# 3-1's (SB5's $2B: ZONE3's id 8) load and play, the World 3 Hall's too (its record copies 3-1's scripts: world3.hall_record)
ZONE3_SCRIPTS = {0x2B: (0xC632AE, 0xC632BA), 0x2C: (0xC633A3, 0xC633B3), 0x2D: (0xC634A6, 0xC634B6), 0x2E: (0xC6357B, 0xC63583),
                 0x2F: (0xC63683, 0xC6368B), 0x30: (0xC63802, 0xC6381C), 0x31: (0xC63961, 0xC6396D)}
ZONE3_WAIT = {0x2B: 0x07, 0x2C: 0x08, 0x2D: 0x08, 0x2E: 0x09, 0x2F: 0x09, 0x30: 0x07, 0x31: 0x0A}     # (their load ops' 42 n 04: SB5's wait for its jingle)
ZONE2_SCRIPTS = {0x1C: (0xC62637, 0xC62645), 0x23: (0xC62C24, 0xC62C2C), 0x24: (0xC62D0B, 0xC62D19),
                 0x27: (0xC62F7B, 0xC62F8D), 0x25: (0xC62DC9, 0xC62DD7), 0x26: (0xC62EAA, 0xC62EB8)}
# stages whose music request is made by our code (2-6: asm/world2.asm w26_intro, right after the start jingle): their
# type 0E script (SB5's request ~178 frames after the jingle) ends at once
OWN_START = (0x26,)
SB5_SET, SB5_SONG = 0x2C, 0x05       # SB5's ZONE1 song: its sequence (set), its samples (song)
# SB5 directory entries the jingles name but never play: only the start jingle's percussion records (no key-on
# of it in Mesen, the jingle keeps its percussion off) -> a silent block (2187 bytes saved)
SILENT_DIRS = (0x02,)
# kept when the song leaves room (else an SB1 sample alike plays them): the other jingles' percussion (3 KB)
OPTIONAL_DIRS = (0x03,)


def _zcr(data):
    x = brr.decode(data)
    return sum(1 for a, b in zip(x, x[1:]) if (a < 0) != (b < 0)) / max(1, len(x) - 1)
SEQ_BASE, SEQ_END = 0x3000, 0x4400
SAMPLE_BASE = 0x8000
ECHO_DELAY = 1                       # EDL of the song and of SB5's jingles: echo buffer $F500-$FCFF
ECHO_BASE = 0xFD00 - 0x800 * ECHO_DELAY
# songs with echo (default none): the header's EVOL L / R, EDL, EFB, FIR, and the voices of the original driver that echo
# (its EON: a channel echoes when most of its notes came from them; track op E6 puts its voice in the driver's mask $8D,
# FE 01 takes it out). ZONE3's SB3 map song: SB3's own settings (Mesen: EVOL $15, EDL 3, EFB $60, EON $9F)
SONG_ECHO = {"w3map3": dict(evol=(0x15, 0x15), edl=3, efb=0x60, fir=0, voices=0x9F)}
IMAGE_BASE = 0x0800                  # assets/sound/sb1_stage_w1.bin = SB1's sound RAM from $0800
UNITS_PER_ROW = 24                   # sb1_<name>_song.txt (in ARAM 24, 16 or 12: see build)
ROWS_PER_BAR = 16

# a try-out build for the owner to compare songs: SB6_SONGS="savem=save_b,battlem=battle_c" (then --out another folder)
TRY = dict(p.split("=") for p in os.environ.get("SB6_SONGS", "").split(",") if p)

# Hudson driver, measured in Mesen (docs/ROM_MAP.md "Hudson songs"):
TEMPO_TABLE = [0, 2, 4, 5, 7, 9, 11, 13, 14, 16, 18, 20, 22, 23, 25, 27, 29, 31, 33, 34, 36, 38, 40, 42, 43,
               45]                   # ARAM $12AD: op D1 t -> $38 = t - TABLE[t / 10] - (t % 10 >= 5)
TIMER_MS = 4.0                       # the driver adds $38 / 256 ticks every 4 ms
BASE_PITCH, BASE_MULT, TUNING_TAIL = 0x0430, 0x040C, bytes([0x00, 0xCE])   # note 24, entry "04 0C 00 CE"
# S-DSP VOL of volume v (op D9 0-$50, more = $50) with the pan full on that side; pan p (op DA 0-30):
# L = VOL[v] * PAN[30 - p] / 127, R = VOL[v] * PAN[p] / 127 (rounded down)
VOL = [0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 6, 6, 7, 7, 8, 8, 9,
       9, 10, 10, 11, 12, 13, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23, 25, 26, 28, 29, 31, 33, 35, 37, 39, 42,
       44, 47, 50, 53, 56, 60, 63, 67, 71, 75, 80, 85, 90, 95, 101, 107, 113, 120, 127, 127]
PAN = [0x00, 0x07, 0x0D, 0x14, 0x1A, 0x21, 0x27, 0x2E, 0x34, 0x3A, 0x40, 0x45, 0x4B, 0x50, 0x55, 0x5A, 0x5E,
       0x63, 0x67, 0x6B, 0x6E, 0x71, 0x74, 0x77, 0x79, 0x7B, 0x7C, 0x7D, 0x7E, 0x7F, 0x7F]
# sequence ops and their operand bytes (driver table $17D9)
OPS = {0xD0: 0, 0xD1: 1, 0xD2: 1, 0xD3: 0, 0xD4: 0, 0xD5: 1, 0xD6: 1, 0xD7: 0, 0xD8: 0, 0xD9: 1, 0xDA: 1, 0xDB: 1,
       0xDC: 1, 0xDD: 1, 0xDE: 0, 0xDF: 2, 0xE0: 2, 0xE1: 1, 0xE2: 3, 0xE3: 1, 0xE4: 2, 0xE5: 3, 0xE6: 0, 0xE7: 1,
       0xE8: 1, 0xE9: 3, 0xEA: 0, 0xEB: 0, 0xEC: 0, 0xED: 0, 0xEE: 0, 0xEF: 2, 0xF0: 1, 0xF1: 2, 0xF2: 1, 0xF3: 1,
       0xFE: 1, 0xFF: 0}


def tempo_38(t):
    t = max(t, 10)
    return t - TEMPO_TABLE[t // 10] - (1 if t % 10 >= 5 else 0)


def tempo_for(unit_ms):
    want = 1024.0 / unit_ms          # $38
    best = min(range(10, 256), key=lambda t: abs(tempo_38(t) - want))
    return best, TIMER_MS * 256 / tempo_38(best)


def pitch_of(note, mult):
    return BASE_PITCH * 2 ** ((note - 24) / 12) * mult / BASE_MULT


@functools.lru_cache(None)
def volume_pan(vl, vr):
    """Hudson (volume, pan) whose S-DSP VOL L/R is closest to (vl, vr)."""
    best = None
    for v in range(0x51):
        for p in range(31):
            l, r = VOL[v] * PAN[30 - p] // 127, VOL[v] * PAN[p] // 127
            e = (l - vl) ** 2 + (r - vr) ** 2
            if best is None or e < best[0]:
                best = (e, v, p)
    return best[1], best[2]


# ---------------------------------------------------------------------------------------------------------
# Input

def read_song(path):
    notes, meta = [], {"inst": {}, "alias": {}}
    for line in open(path, encoding="utf-8"):
        line = line.split("#")[0].strip()
        if not line:
            continue
        p = line.split()
        if p[0] in ("loop", "end"):
            meta[p[0]] = int(p[1])
        elif p[0] == "row":
            meta["row"] = float(p[1])
        elif p[0] == "inst":
            meta["inst"][int(p[1], 16)] = tuple(int(x, 16) for x in p[2:5])
            if len(p) > 5:          # an entry of its own for the image's sample p[5] (another ADSR)
                meta["alias"][int(p[1], 16)] = int(p[5], 16)
        else:
            t, d, s, pitch, vl, vr, v, *held = p
            notes.append(dict(t=int(t), d=int(d), srcn=int(s, 16), pitch=int(pitch, 16), vl=int(vl, 16),
                              vr=int(vr, 16), voice=int(v),
                              held=[(int(u), *(int(x, 16) for x in q)) for u, *q in (h.split(":") for h in held)]))
    return notes, meta


def sb1_samples(image, srcns, sb1_dir, alias=None):
    """{srcn: (BRR bytes, loop offset)} from SB1's sound RAM image."""
    a = bytearray(0x10000)
    a[IMAGE_BASE:IMAGE_BASE + len(image)] = image
    out = {}
    for s in srcns:
        start, loop = struct.unpack_from("<HH", a, sb1_dir + 4 * (alias or {}).get(s, s))
        p = start
        while not a[p] & 1:
            p += 9
        out[s] = (bytes(a[start:p + 9]), loop - start)
    return out


# ---------------------------------------------------------------------------------------------------------
# SB5's ZONE1 song (kept: its commands 2.., the jingles)

def _w(rom, a):
    return struct.unpack_from("<H", rom, off(a))[0]


def _long(rom, a):
    return int.from_bytes(rom[off(a):off(a) + 3], "little")


def sb5_zone1(rom):
    """-> (ARAM image of set $2C + song 5, {directory entry: (address, bytes)} of song 5's samples)."""
    img = bytearray(0x10000)
    for dest, data in tm._blocks(rom, _long(rom, tm.SET_TABLE + 3 * SB5_SET)):
        img[dest:dest + len(data)] = data
    rec = 0xDA0000 | _w(rom, tm.SONG_TABLE + 2 * SB5_SONG)
    for dest, data in tm._blocks(rom, 0xDA0000 | _w(rom, rec)):         # its directory / tuning entries
        img[dest:dest + len(data)] = data
    a, q, samples = _w(rom, rec + 2), rec + 4, {}
    while rom[off(q)] != 0xFF:
        i = rom[off(q)]
        n = _w(rom, tm.SAMPLE_SIZES + 2 * i)
        src = _long(rom, tm.SAMPLE_PTRS + 3 * i)
        img[a:a + n] = rom[off(src):off(src) + n]
        samples[len(samples)] = (a, n)
        a, q = a + n, q + 1
    for d, (a, n) in samples.items():
        if struct.unpack_from("<H", img, 0xFD00 + 4 * d)[0] != a:
            raise BuildError(f"SB1 music: SB5 song {SB5_SONG} directory entry {d:02X} is not its sample {d}")
    return img, samples


def song_heads(img):
    table = struct.unpack_from("<H", img, SEQ_BASE)[0]
    heads = []
    while struct.unpack_from("<H", img, table + 2 * len(heads))[0]:
        heads.append(struct.unpack_from("<H", img, table + 2 * len(heads))[0])
    return heads


def sb5_jingles(img):
    """SB5's commands 2..: (the ARAM range of their headers, tracks and data, the directory entries
    their instruments / percussion use, addresses of their echo delay bytes)."""
    lo, hi, dirs, edl = 0x10000, 0, set(), []
    for h in song_heads(img)[1:]:
        p, tracks = h, []
        while img[p]:
            op = img[p]
            if op == 1:
                m = img[p + 1]
                p += 2
                for ch in range(8):
                    if m >> ch & 1:
                        tracks.append(struct.unpack_from("<H", img, p)[0])
                        p += 2
            elif op in (2, 8):
                p += 2
            elif op in (3, 4):                     # instruments / percussion: n records, byte 0 = directory
                n = img[p + 1]
                dirs |= {img[p + 2 + 4 * i] for i in range(n)}
                p += 2 + 4 * n
            elif op in (5, 6, 9):                  # n pointers to data
                n = img[p + 1]
                for i in range(n):
                    x = struct.unpack_from("<H", img, p + 2 + 2 * i)[0]
                    lo, hi = min(lo, x), max(hi, x + 1)
                p += 2 + 2 * n
            elif op == 7:
                if img[p + 1] == 0:
                    edl.append(p + 4)
                    p += 8
                else:
                    p += 2
            else:
                raise BuildError(f"SB1 music: SB5 song header op {op:02X} at ${p:04X}")
        lo, hi = min(lo, h), max(hi, p + 1)
        todo, seen = list(tracks), set()
        while todo:
            t = todo.pop()
            if t in seen:
                continue
            seen.add(t)
            i = t
            while True:
                b = img[i]
                if b >= 0xD0:
                    if b not in OPS:
                        raise BuildError(f"SB1 music: SB5 song op {b:02X} at ${i:04X}")
                    if b in (0xDF, 0xE0):
                        todo.append(struct.unpack_from("<H", img, i + 1)[0])
                    i += 1 + OPS[b]
                    if b in (0xFF, 0xEC, 0xE0):
                        break
                else:
                    i += 2 if b & 7 == 0 else 1
            lo, hi = min(lo, t), max(hi, i)
    return (lo, hi), sorted(dirs), edl


# ---------------------------------------------------------------------------------------------------------
# Hudson sequence

def header(tracks, instruments, echo=None, shift=0, perc=()):
    """Hudson V2 song header (tracks: {channel: address}; echo: SONG_ECHO's; shift: the timebase; perc: percussion records)."""
    mask, ptrs = 0, b""
    for ch in sorted(tracks):
        mask |= 1 << ch
        ptrs += struct.pack("<H", tracks[ch])
    h = bytes([0x01, mask]) + ptrs
    h += bytes([0x02, shift])                      # timebase: 0 = lengths as written
    h += bytes([0x08, 0x00])                       # no velocity byte
    h += bytes([0x03, len(instruments)]) + b"".join(instruments)
    if perc:
        h += bytes([0x04, len(perc)]) + b"".join(bytes(r) for r in perc)
    if echo:
        h += bytes([0x07, 0x00, echo["evol"][0], echo["evol"][1], echo["edl"], echo["efb"], echo["fir"], 0x00])
    else:
        h += bytes([0x07, 0x00, 0x00, 0x00, ECHO_DELAY, 0x00, 0x00, 0x00])   # echo: silent, no voice
    return h + bytes([0x00])


def _lengths(n):
    while n > 0:
        k = min(n, 255)
        yield k
        n -= k


DRUMS = (3, 4, 5)                    # SB1's drum samples: one line
CHANNELS = (7, 6, 5, 4, 3, 2)        # busiest line first; 2 (shared with SB5's stage SFX) gets the sparsest
# a song with more lines (SB1 World 5's: 8 voices) also takes channels 1 and 0, as SB5's own songs do (mask
# $FF; its stage SFX take channels 0-2 over them for a moment)
MORE_CHANNELS = (1, 0)


def lines_of(notes, drums=DRUMS):
    """Musical lines: per sample (the drums together), simultaneous notes split by pitch, highest first."""
    srcns = sorted({n["srcn"] for n in notes})
    groups = [tuple(x for x in srcns if x in drums)] + [(x,) for x in srcns if x not in drums]
    out = {}
    for g in groups:
        ends = []
        for n in sorted((n for n in notes if n["srcn"] in g), key=lambda n: (n["t"], -n["pitch"])):
            for i, e in enumerate(ends):
                if e <= n["t"]:
                    ends[i] = n["t"] + n["d"]
                    break
            else:
                i = len(ends)
                ends.append(n["t"] + n["d"])
            out.setdefault((g, i), []).append(n)
    return out


def channels_of(lines):
    """Lines -> {channel: notes}: busiest lines first, a line joins a channel whose notes it never overlaps."""
    chans = []
    for ln in sorted(lines, key=lambda ln: (-len(lines[ln]), ln)):
        ns = lines[ln]
        for c in chans:
            if all(n["t"] + n["d"] <= m["t"] or m["t"] + m["d"] <= n["t"] for n in ns for m in c):
                c.extend(ns)
                break
        else:
            chans.append(list(ns))
    order = CHANNELS + (MORE_CHANNELS if len(chans) > len(CHANNELS) else ())
    chans.sort(key=lambda c: -len(c))
    dropped = 0
    while len(chans) > len(order):  # still too many: the sparsest line's notes go to any channel free then
        for n in chans.pop():       # (SB1 World 5's fourth chord note); one that fits nowhere is left out
            for c in chans:
                if all(n["t"] + n["d"] <= m["t"] or m["t"] + m["d"] <= n["t"] for m in c):
                    c.append(n)
                    break
            else:
                dropped += 1
    if dropped > 8:
        raise BuildError(f"SB1 music: {dropped} notes find no channel")
    channels_of.dropped = dropped
    return {order[i]: sorted(c, key=lambda n: n["t"]) for i, c in enumerate(chans)}


def bar_bytes(key, st, bar):
    """key = (overhang in, ((t, d, inst, octave, key, vol, pan, tied to the next), ...)); st = state before (None =
    unknown) -> (bytes, state after)."""
    over, notes = key
    st = list(st) if st else [None] * 4
    out = bytearray()
    cur = over
    for t, d, ins, octave, k, v, p, tied in notes:
        if t > cur:
            for x in _lengths(t - cur):
                out += bytes([0x00, x])
        for i, (val, op) in enumerate(((ins, 0xD6), (octave, 0xD2), (v, 0xD9), (p, 0xDA))):
            if st[i] != val:
                out += bytes([op, val])
                st[i] = val
        parts = list(_lengths(d))
        for j, x in enumerate(parts):
            out += bytes([k << 4 | (0x08 if tied or j < len(parts) - 1 else 0), x])
        cur = t + d
    if cur < bar:
        for x in _lengths(bar - cur):
            out += bytes([0x00, x])
    return bytes(out), tuple(st)


def line_bars(notes, nbars, inst_of, tune, volpan, bar):
    """Bar keys of one line (overhang in, notes relative to the bar)."""
    by = {}
    for n in notes:
        by.setdefault(n["t"] // bar, []).append(n)
    keys, over = [], 0
    for b in range(nbars):
        ns = []
        end = b * bar + over
        for n in sorted(by.get(b, []), key=lambda n: n["t"]):
            # a note that fades or glides while held: pieces tied together (the driver keys on the first only)
            steps = [(0, n["pitch"], n["vl"], n["vr"])] + [h for h in n.get("held", ()) if 0 < h[0] < n["d"]]
            for (u, pitch, vl, vr), to in zip(steps, [h[0] for h in steps[1:]] + [n["d"]]):
                note = tune[n["srcn"]][1][pitch]
                v, p = volpan[(vl, vr)]
                ns.append((n["t"] - b * bar + u, to - u, inst_of[n["srcn"]], note // 12, note % 12 + 1, v, p, to < n["d"]))
            end = max(end, n["t"] + n["d"])
        keys.append((over, tuple(ns)))
        over = max(0, end - (b + 1) * bar)
    return keys


def assemble(lines_keys, loop_bar, tempo, bar, echo_chans=()):
    """lines_keys: {channel: [bar key]} -> (tracks(sub addresses) -> {channel: bytes}, {channel: size},
    [subroutine bytes]). A bar repeated in a row becomes a DD n .. DE loop (an item); a bar used more than
    once (any channel) a subroutine; then stretches of items found more than once become subroutines
    (DF addr .. FF) that may call the bar ones (the driver keeps a 16-byte call / loop stack per channel:
    at most DF, DD, DF here), chosen greedily by the bytes they save."""
    seqs = {}
    for ch, keys in lines_keys.items():
        items, b = [], 0
        while b < len(keys):
            r = 1
            while b + r < len(keys) and keys[b + r] == keys[b] and not (b < loop_bar <= b + r):
                r += 1
            items.append((keys[b], r, b))
            b += r
        seqs[ch] = items

    uses = {}
    for items in seqs.values():
        for it in items:
            uses[it[0]] = uses.get(it[0], 0) + 1
    body = {k: bar_bytes(k, None, bar) for k in uses}
    single = [k for k, n in uses.items() if n >= 2 and len(body[k][0]) > 4]
    single_index = {k: i for i, k in enumerate(single)}
    addr = {}                                    # subroutine index -> ARAM address (set by tracks())

    def item_bytes(it, st):
        k, r = it[0], it[1]
        if k in single_index:
            a = addr.get(single_index[k], 0)
            inner, st = bytes([0xDF, a & 0xFF, a >> 8]), body[k][1]
        else:
            inner, st = bar_bytes(k, None if r > 1 else st, bar)
        if r > 1:
            return bytes([0xDD, r]) + inner + bytes([0xDE]), st
        return inner, st

    def seg_bytes(seg):
        out, st = bytearray(), None
        for it in seg:
            data, st = item_bytes(it, st)
            out += data
        return bytes(out) + bytes([0xFF]), st

    subs = [((k, 1),) for k in single]          # segments of (key, r); the bar subroutines first
    MAXLEN = 16
    while True:
        occ = {}
        for ch, items in seqs.items():
            for i in range(len(items)):
                for n in range(2, MAXLEN + 1):
                    seg = items[i:i + n]
                    if len(seg) < n or any(it[0] == "call" for it in seg):
                        break
                    if any(it[2] == loop_bar for it in seg[1:]):
                        break
                    occ.setdefault(tuple((it[0], it[1]) for it in seg), []).append((ch, i))
        best = None
        for seg, where in occ.items():
            used, last = 0, {}
            for ch, i in where:                 # non-overlapping, left to right
                if i >= last.get(ch, -1):
                    used += 1
                    last[ch] = i + len(seg)
            if used < 2:
                continue
            size = len(seg_bytes(seg)[0])
            gain = used * (size - 1) - size - 3 * used
            if gain > 0 and (best is None or gain > best[0]):
                best = (gain, seg)
        if best is None:
            break
        seg = best[1]
        idx = len(subs)
        subs.append(seg)
        n = len(seg)
        for ch, items in seqs.items():
            out, i = [], 0
            while i < len(items):
                if tuple((it[0], it[1]) for it in items[i:i + n]) == seg and \
                        all(it[0] != "call" for it in items[i:i + n]):
                    out.append(("call", idx, items[i][2]))
                    i += n
                else:
                    out.append(items[i])
                    i += 1
            seqs[ch] = out

    def sub_body(i):
        if i < len(single):
            return body[single[i]][0] + bytes([0xFF]), body[single[i]][1]
        return seg_bytes(subs[i])

    def tracks(sub_addr):
        addr.update(enumerate(sub_addr))
        out = {}
        for ch, items in sorted(seqs.items()):
            t = bytearray()
            if ch == max(seqs):
                t += bytes([0xD1, tempo])
            # full-length notes, no transpose / detune; FE 04: percussion mode off, FE 01: voice out of the
            # $8D mask (both are channel state the previous song may leave on)
            t += bytes([0xD5, 0x08, 0xE7, 0x00, 0xE1, 0x00, 0xFE, 0x04])
            t += bytes([0xE6]) if ch in echo_chans else bytes([0xFE, 0x01])     # (E6: its voice echoes)
            st = None
            for it in items:
                if it[2] == loop_bar:
                    t.append(0xEB)
                if it[0] == "call":
                    a = sub_addr[it[1]]
                    t += bytes([0xDF, a & 0xFF, a >> 8])
                    st = sub_body(it[1])[1]
                else:
                    data, st = item_bytes(it, st)
                    t += data
            t.append(0xEC)
            out[ch] = bytes(t)
        return out

    sizes = {ch: len(t) for ch, t in tracks([0] * len(subs)).items()}
    sub_sizes = [len(sub_body(i)[0]) for i in range(len(subs))]

    def build_all(sub_addr):
        """-> ({channel: bytes}, [subroutine bytes]) with the subroutines at sub_addr."""
        tr = tracks(sub_addr)
        return tr, [sub_body(i)[0] for i in range(len(subs))]

    return build_all, sizes, sub_sizes


class Space:
    """Free ARAM ranges; alloc() takes the smallest range the block fits in."""

    def __init__(self, ranges):
        self.ranges = [list(r) for r in ranges if r[1] > r[0]]

    def alloc(self, size, what):
        fit = [r for r in self.ranges if r[1] - r[0] >= size]
        if not fit:
            raise BuildError(f"SB1 music: no ARAM left for {what} ({size} bytes, {self.free()} free)")
        r = min(fit, key=lambda r: r[1] - r[0])
        r[0] += size
        return r[0] - size

    def free(self):
        return sum(e - s for s, e in self.ranges)


# ---------------------------------------------------------------------------------------------------------
# SB3's songs: the same Hudson driver, an older version ($14B1 = its op table), so its sequences are played as they are

# song name -> its header in the ARAM image, (one-shot sample (its 1.8 s drum loop, 16 KB at half the S-DSP's rate), rate factor),
# gain per sample (default 0): Firestorm's mix in Unity's WAV (NNLS of SB3's stems: half of the way, its mix is SB3's but for these)
# Swamp Attack: its samples have next to nothing in the band cut (-27 dB or less; its hat $16 plays at 3.8 x the S-DSP's rate), its 15 KB drum loop
# -20 dB: 33 -> 19 KB
NATIVE = {"w31sb3": dict(head=0x400E, slow=((0x11, 0.6), (0x15, 0.8), (0x16, 0.3), (0x18, 0.6), (0x1A, 0.55)), gain={0: 1.5}, unused=(0x13, 0x19)),
          # ZONE3's map (SB3's planet map, its music id 3), with SB3's echo (SONG_ECHO)
          "w3map3": dict(head=0x400A, gain={0: 1.0}, unused=(0x14,)),
          "w32sb3": dict(head=0x400E, slow=((0x18, 0.6),), gain={0x10: 1.15, 0x11: 0.7, 0x12: 1.15, 0x15: 0.8, 0: 1.0}),
          # 3-3 to 3-5 (sb3_song.py info: what each sample loses in the band cut): 24.2 / 22.7 / 25.4 -> ~18 KB
          "w33sb3": dict(head=0x400E, slow=((0x10, 0.3), (0x14, 0.8), (0x16, 0.8)), gain={0: 1.2}),
          # (a sample several SB3 songs play is the same bytes there: the same rate here, so that it is stored once, song_list:
          # w34 $10 = 3-1's $16, w35 $13 = 3-1's $18, w33 $11 / w34 $12 / $17 / w35 $14 = 3-2's, w33 $14 = w35 $11, w33 $18 = the map's)
          "w34sb3": dict(head=0x400E, slow=((0x11, 0.3), (0x13, 0.3), (0x18, 0.6), (0x10, 0.3)), gain={0: 1.1}),
          "w35sb3": dict(head=0x400E, slow=((0x10, 0.3), (0x13, 0.6), (0x11, 0.8)), gain={0: 1.15}),
          "w36sb3": dict(head=0x400E, slow=((0x11, 0.3), (0x12, 0.3), (0x19, 0.5), (0x1A, 0.5), (0x17, 0.8)), gain={0: 1.1}),
          "w37sb3": dict(head=0x400C, slow=((0x10, 0.3), (0x12, 0.5), (0x13, 0.5), (0x14, 0.8), (0x16, 0.6), (0x19, 0.6), (0x17, 0.8)),
                         gain={0: 1.0}),
          "btsb3": dict(head=0x400A, stand=((0x1A, 0x1F), (0x22, 0x18)), slow=((0x10, 0.3), (0x11, 0.3), (0x12, 0.6), (0x13, 0.5), (0x14, 0.8), (0x15, 0.5), (0x18, 0.3),
                                           (0x1D, 0.3), (0x20, 0.3), (0x21, 0.5), (0x16, 0.6)), gain={0: 1.0}, unused=(0x19,)),
          # SB3 id 19 shares five instruments with id 18 under different sample numbers.
          "w38sb3": dict(head=0x400C, slide_scale={0x13: 0.5, 0x16: 0.5}, slow=((0x10, 0.6), (0x11, 0.5), (0x13, 0.5), (0x15, 0.6),
                                           (0x16, 0.5), (0x17, 0.5), (0x19, 0.8)), gain={0: 1.0})}
# SB3's EE n (volume, ARAM $2049): raw 0-255; its D9 / percussion volumes are raw too. SB5's volumes = an index into VOL
SB3_VOL = [0, 1] + [2] * 8 + [3] * 6 + [4] * 4 + [5] * 4 + [6] * 3 + [7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 13, 14, 14, 15, 16, 17, 18,
           19, 20, 21, 23, 24, 26, 27, 29, 30, 32, 34, 36, 38, 40, 43, 45, 48, 51, 54, 57, 60, 64, 68, 72, 76, 81, 85, 90,
           96, 102, 108, 114, 121, 128, 135, 143, 152, 161, 170, 181, 191, 203, 215, 227, 241, 255]
SB3_GAIN = 0.485                      # SB5's VOL for SB3's raw volume (same S-DSP VOL: measured in Mesen)
SB3_OPS = dict(OPS) | {0xE2: 2, 0xEE: 1}


def old_rate(v):
    """SB2's / SB3's speed of a vibrato (E2) or a pitch envelope (E9), in SB5's: SB5 counts it backwards ($80 - v; 0 = off in all:
    read in the drivers, SB5 $254A / $2656, SB2 $196B / $19F7, SB3 $1C5E / $1D34). As it is, a vibrato ran ~5-20 times too slow."""
    return -v & 0x7F


def sb3_volume(raw, gain=1.0):
    return min(range(0x50), key=lambda v: (abs(VOL[v] - raw * SB3_GAIN * gain), v))


def sb3_track(a, p, gains, subs, st=None, echo=False, slide_rates=()):
    """SB3's track at p -> SB5's (gains: volume factor per instrument; its ops that differ: volumes, vibrato's third byte = SB3's FE 5-7; no echo: SB6 keeps 2 KB
    for the driver's buffer, SB3's song 6 KB). subs: the subroutines found, {(address, state before): (index, bytes, state after)}
    (DF's operand = the index, build() puts the addresses in); st: the state a subroutine starts with. -> bytes, tempo, state"""
    out, tempo = bytearray(), None
    if st is None:
        out += bytes([0xD5, 0x08, 0xE7, 0x00, 0xE1, 0x00, 0xFE, 0x04, 0xFE, 0x01])
    vib, raw, gain, slide, rate = st or (0, None, 1.0, b"", 1.0)
    while True:
        b = a[p]
        if b < 0xD0:
            n = 2 if b & 7 == 0 else 1
            out += a[p:p + n]
            p += n
            if b >= 0x10:                 # (a note) SB3's F1 forgets the note before: its first note does not slide; SB5's slid
                out += slide              # from the last section's, another instrument's: 1 s of hiss. So: on after that note
                slide = b""
            continue
        arg = a[p + 1:p + 1 + SB3_OPS.get(b, 99)]
        p += 1 + len(arg)
        if b == 0xEE:
            raw = SB3_VOL[arg[0]]
            out += bytes([0xD9, sb3_volume(raw, gain)])
        elif b == 0xD9:
            raw = arg[0]
            out += bytes([0xD9, sb3_volume(raw, gain)])
        elif b == 0xDC:
            raw = max(0, min(255, raw + (arg[0] - 256 if arg[0] & 0x80 else arg[0])))
            out += bytes([0xD9, sb3_volume(raw, gain)])
        elif b == 0xDA:                   # its pan goes the other way
            out += bytes([0xDA, 30 - min(30, arg[0])])
        elif b == 0xF1:
            # F1 increments absolute DSP pitch by (n+1) times the octave
            # factor. Scale the increment too when using half-rate BRR.
            if arg[0] and rate != 1:
                arg[0] = max(1, round((arg[0] + 1) * rate) - 1)
            slide = bytes([b, *arg]) if arg[0] else b""
            out += bytes([b, 0, 0])
        elif b == 0xFE and arg[0] >= 5:
            vib = min(1, arg[0] - 5)      # (its shape: 0 both ways, 1 up only; SB3's 2 = 1, SB5's goes down)
        elif b == 0xE2:
            out += bytes([0xE2, old_rate(arg[0]), arg[1], vib])
        elif b == 0xE9:
            out += bytes([0xE9, old_rate(arg[0]), *arg[1:]])
        elif b in (0xE4, 0xE5, 0xE6):     # (echo: SONG_ECHO's header sets it, E6 = this voice echoes)
            if b == 0xE6 and echo:
                out.append(b)
        elif b == 0xDF:
            key = (arg[0] | arg[1] << 8, (vib, raw, gain, slide, rate))
            if key not in subs:
                data, t, after = sb3_track(a, key[0], gains, subs, key[1], echo, slide_rates)
                tempo = t or tempo
                subs[key] = (len(subs), data, after)
            vib, raw, gain, slide, rate = subs[key][2]
            out += bytes([0xDF, subs[key][0], 0])
        elif b == 0xE0 or b not in SB3_OPS:
            raise BuildError(f"SB3 song: op {b:02X} not handled")
        else:
            out += bytes([b, *arg])
            if b == 0xD1:
                tempo = arg[0]
            if b == 0xD6:
                gain = gains[arg[0]]
                if slide_rates:
                    rate = slide_rates[arg[0]]
        if b in (0xEC, 0xFF):
            return bytes(out), tempo, (vib, raw, gain, slide, rate)


# SB2 (USA)'s songs: its driver is an older build of the same one ($12BC = its op table), its ops are SB5's but for E2 (vibrato: no
# third byte) and the volumes (D9, percussion): linear (S-DSP VOL = volume x pan / 256), not an index into VOL. All its sound sets
# (tools/sb2_song.py) share the samples of sb2_world_map.bin; a set's own part is its sequences, ARAM $2E00 on.
# song name -> its sequences (assets/sound), the song's number in them, volume factor, instruments' samples replaced. SB2's bass $09 is
# the "quau" the owner forbids (2-1's and 2-4's main bass, a part of 2-5 and 2-7): on $01, the bass of its other songs ($01 is 5 dB
# louder: its volumes x 0.8, as loud as the parts around).
# SB4's songs (1996): SB5's own format, header and track ops, another place in the sound RAM
SB4_NATIVE = {"score4": dict(sb4=True), "vic4": dict(sb4=True)}
SB4_SEQ, SB4_TUNING = 0x4300, 0x5400


def sb4_song(image):
    """sb3_song's dict from SB4's sound RAM: header 01 mask + pointers, 02 timebase, 03 n + instruments, 04 n + percussion, 05-08, 00."""
    a = bytearray(IMAGE_BASE) + bytearray(image) + bytearray(0x10000 - IMAGE_BASE - len(image))
    w = lambda x: a[x] | a[x + 1] << 8
    p, song, subs = w(w(SB4_SEQ)), dict(perc=[], inst=[]), {}

    def track(q):
        out, tempo = bytearray(), None
        while True:
            b = a[q]
            if b < 0xD0:
                n = 2 if b & 7 == 0 else 1
                out += a[q:q + n]
                q += n
                continue
            arg = a[q + 1:q + 1 + OPS[b]]
            q += 1 + len(arg)
            if b in (0xE4, 0xE5, 0xE6):
                continue                  # (no echo)
            if b == 0xDF:
                d = arg[0] | arg[1] << 8
                if d not in subs:
                    subs[d] = [len(subs), b""]
                    subs[d][1], t = track(d)
                    tempo = t or tempo
                arg = bytes([subs[d][0], 0])
            if b == 0xD1:
                tempo = arg[0]
            out += bytes([b, *arg])
            if b in (0xD0, 0xEC, 0xFF):
                return bytes(out), tempo

    while a[p]:
        op = a[p]
        if op == 1:
            used = [ch for ch in range(8) if a[p + 1] >> ch & 1]
            ptrs = {ch: w(p + 2 + 2 * k) for k, ch in enumerate(used)}
            p += 2 + 2 * len(used)
        elif op == 2:
            song["shift"] = a[p + 1]
            p += 2
        elif op in (3, 4):
            song[("inst", "perc")[op - 3]] = [tuple(a[k:k + 4]) for k in range(p + 2, p + 2 + 4 * a[p + 1], 4)]
            p += 2 + 4 * a[p + 1]
        elif op in (5, 6):
            if a[p + 1]:
                raise BuildError(f"SB4 song: header op {op}")
            p += 2
        elif op == 7:
            p += 8
        elif op == 8:
            p += 2
        else:
            raise BuildError(f"SB4 song: header {bytes(a[p:p + 4]).hex(' ')}")
    tracks, tempo = {}, None
    for ch, q in ptrs.items():
        data, t = track(q)
        tracks[ch] = bytes([0xD5, 0x08, 0xE7, 0x00, 0xE1, 0x00, 0xFE, 0x04, 0xFE, 0x01]) + data
        tempo = t or tempo
    return dict(song, tracks=tracks, tempo=tempo, subs=[d for _, d in sorted(subs.values())],
                tunings={i[0]: bytes(a[SB4_TUNING + 4 * i[0]:SB4_TUNING + 4 + 4 * i[0]]) for i in song["inst"]})


# channels {SB6's: SB2's}: SB5's stage SFX cut in on 0-2, 1 the most (2-6 with bombs: 72 % of its notes lost, a third of 0's and 2's):
# each song's least important lines go there (sparse hits, quiet arpeggios, lower harmonies), never the tune, the bass or the drums
_NO_QUAU = {0x09: (0x01, 0.8)}
SB2_NATIVE = {"w21sb2": dict(seq="sb2_stage1_seq.bin", song=2, gain=1.2, channels={1: 3, 2: 1, 3: 2}, swap=_NO_QUAU),
              "w22sb2": dict(seq="sb2_stage2_seq.bin", song=2, gain=1.2, channels={0: 1, 1: 2, 2: 0}),
              "w23sb2": dict(seq="sb2_stage3_seq.bin", song=2, gain=1.2, channels={1: 5, 5: 1}),
              "w24sb2": dict(seq="sb2_stage4_seq.bin", song=2, gain=1.2, channels={0: 2, 1: 0, 2: 1}, swap=_NO_QUAU),
              "w25sb2": dict(seq="sb2_stage5_seq.bin", song=2, gain=1.2, channels={1: 2, 2: 1}, swap=_NO_QUAU),
              "w26sb2": dict(seq="sb2_boss_seq.bin", song=0, gain=1.2, channels={0: 4, 1: 2, 2: 5, 4: 0, 5: 1}),
              "w27sb2": dict(seq="sb2_boss_machine_seq.bin", song=0, gain=1.2, channels={1: 5, 5: 1}, swap=_NO_QUAU),
              "bt1sb2": dict(seq="sb2_battle1_seq.bin", song=0, gain=1.2, swap=_NO_QUAU),
              "bt2sb2": dict(seq="sb2_battle2_seq.bin", song=0, gain=1.2, swap=_NO_QUAU),
              "bt3sb2": dict(seq="sb2_battle3_seq.bin", song=0, gain=1.2)}
SB2_SEQ, SB2_TUNING = 0x2E00, 0x5900
SB2_OPS = dict(OPS) | {0xE2: 2}


def sb2_volume(v, gain=1.0):
    """SB5's volume with the S-DSP VOLs closest to SB2's volume v at the pans its songs use (SB2 rounds down twice)."""
    want = [(v * PAN[p] >> 8) * 255 / 256 * gain for p in (5, 10, 15, 20, 25)]
    return min(range(0x50), key=lambda x: (sum(abs(VOL[x] * PAN[p] // 127 - w) for p, w in zip((5, 10, 15, 20, 25), want)), x))


def ops_of(data):
    """(op, its first operand or None) of a track or subroutine in SB5's format."""
    p = 0
    while p < len(data):
        b = data[p]
        if b < 0xD0:
            p += 2 if b & 7 == 0 else 1
            continue
        yield b, data[p + 1] if OPS[b] else None
        p += 1 + OPS[b]


def sb2_track(a, p, gain, subs, quiet=None):
    """SB2's track (or subroutine) at p -> SB5's, no echo (SB2's takes 6 KB). subs: {address: [index, bytes]}; quiet: {instrument:
    factor of the volumes the track sets while it plays it}. -> bytes, tempo"""
    out, tempo, factor = bytearray(), None, 1.0
    while True:
        b = a[p]
        if b < 0xD0:
            n = 2 if b & 7 == 0 else 1
            out += a[p:p + n]
            p += n
            continue
        if b not in SB2_OPS:
            raise BuildError(f"SB2 song: op {b:02X} not handled")
        arg = a[p + 1:p + 1 + SB2_OPS[b]]
        p += 1 + len(arg)
        if b == 0xD9:
            out += bytes([b, sb2_volume(arg[0], gain * factor)])
        elif b == 0xE2:
            out += bytes([b, old_rate(arg[0]), arg[1], 0])
        elif b == 0xE9:
            out += bytes([b, old_rate(arg[0]), *arg[1:]])
        elif b in (0xE4, 0xE5, 0xE6):
            pass
        elif b == 0xDF:
            q = arg[0] | arg[1] << 8
            if q not in subs:
                subs[q] = [len(subs), b""]
                subs[q][1], t = sb2_track(a, q, gain, subs, quiet)
                tempo = t or tempo
            out += bytes([b, subs[q][0], 0])
        elif b in (0xDC, 0xE0):
            raise BuildError(f"SB2 song: op {b:02X} not handled")
        else:
            out += bytes([b, *arg])
            if b == 0xD1:
                tempo = arg[0]
            elif b == 0xD6:
                factor = (quiet or {}).get(arg[0], 1.0)
        if b in (0xEC, 0xFF):
            return bytes(out), tempo


def sb2_song(a, song, gain, swap, channels):
    """sb3_song's dict from SB2's sound RAM `a`: header [mask][pointers] 01 timebase, 02 bytes + instruments, 03 bytes + percussion, 00."""
    w = lambda x: struct.unpack_from("<H", a, x)[0]
    p = w(w(SB2_SEQ) + 2 * song)
    used = [ch for ch in range(8) if a[p] >> ch & 1]
    ptrs = {ch: w(p + 1 + 2 * k) for k, ch in enumerate(used)}
    p += 1 + 2 * len(used)
    if a[p] != 1 or a[p + 2] != 2:
        raise BuildError(f"SB2 song: header {bytes(a[p:p + 4]).hex(' ')}")
    shift, n = a[p + 1], a[p + 3]
    inst = [tuple(a[k:k + 4]) for k in range(p + 4, p + 4 + n, 4)]
    quiet = {k: swap[i[0]][1] for k, i in enumerate(inst) if i[0] in swap}
    inst = [(swap[i[0]][0] if i[0] in swap else i[0], *i[1:]) for i in inst]
    p += 4 + n
    if a[p] != 3 or a[p + 2 + a[p + 1]] != 0:
        raise BuildError("SB2 song: percussion")
    perc = [tuple(a[k:k + 4]) for k in range(p + 2, p + 2 + a[p + 1], 4)]
    perc = [(i, note, sb2_volume(v, gain), min(30, pan)) for i, note, v, pan in perc]
    tracks, tempo, subs = {}, None, {}
    for ch in used:
        data, t = sb2_track(a, ptrs[channels.get(ch, ch)], gain, subs, quiet)
        tracks[ch] = bytes([0xD5, 0x08, 0xE7, 0x00, 0xE1, 0x00, 0xFE, 0x04, 0xFE, 0x01]) + data
        tempo = t or tempo
    played = {x for d in [*tracks.values(), *(d for _, d in subs.values())] for op, x in ops_of(d) if op == 0xD6}
    played = {inst[k][0] for k in played | {r[0] for r in perc}}
    return dict(unused={i[0] for i in inst} - played, inst=inst, perc=perc, shift=shift, tracks=tracks, tempo=tempo, subs=[d for _, d in sorted(subs.values())],
                tunings={i[0]: bytes(a[SB2_TUNING + 4 * i[0]:SB2_TUNING + 4 + 4 * i[0]]) for i in inst})


def sb3_calls(data, sub_addr):
    """A track or subroutine of sb3_track with the subroutines' ARAM addresses put in its DF ops."""
    out, p = bytearray(data), 0
    while p < len(out):
        b = out[p]
        if b < 0xD0:
            p += 2 if b & 7 == 0 else 1
            continue
        if b == 0xDF:
            out[p + 1:p + 3] = struct.pack("<H", sub_addr[out[p + 1]])
        p += 1 + OPS[b]
    return bytes(out)


def sb3_song(image, head, gain, echo=False, slide_scale=None):
    """-> dict: instruments [(dir, ADSR1, ADSR2, GAIN)], percussion [(inst, note, SB5 volume, pan)], timebase, tracks {channel: bytes},
    tempo, tunings {dir: 4 bytes}, from the header at `head` ([mask][pointers] 01 timebase, 02, 04 n + instruments, 03 bytes + percussion, 00)."""
    a = bytearray(0x10000)
    a[IMAGE_BASE:IMAGE_BASE + len(image)] = image
    mask, p, tracks, tempo, subs = a[head], head + 1, {}, None, {}
    ptrs = {ch: struct.unpack_from("<H", a, p + 2 * k)[0] for k, ch in enumerate(c for c in range(8) if mask >> c & 1)}
    p += 2 * len(ptrs)
    if a[p] != 1 or a[p + 2] != 4:
        raise BuildError(f"SB3 song: header {bytes(a[p:p + 4]).hex(' ')}")
    shift, n = a[p + 1], a[p + 3]
    inst = [tuple(a[p + 4 + 4 * k:p + 8 + 4 * k]) for k in range(n)]
    gains = [gain.get(i[0], gain[0]) for i in inst]
    for ch, q in ptrs.items():
        rates = [slide_scale.get(i[0], 1.0) for i in inst] if slide_scale else ()
        tracks[ch], t, _ = sb3_track(a, q, gains, subs, None, echo, rates)
        tempo = t or tempo
    p += 4 + 4 * n
    if a[p] != 3 or a[p + 2 + a[p + 1]] != 0:
        raise BuildError("SB3 song: percussion")
    perc = [tuple(a[p + 2 + 4 * k:p + 6 + 4 * k]) for k in range(a[p + 1] // 4)]
    perc = [(i, note, sb3_volume(v, gains[i] if i < len(gains) else gain[0]), 30 - min(30, pan)) for i, note, v, pan in perc]
    return dict(inst=inst, perc=perc, shift=shift, tracks=tracks, tempo=tempo, subs=[d for _, d, _ in sorted(subs.values())],
                tunings={i[0]: bytes(a[0xFE00 + 4 * i[0]:0xFE04 + 4 * i[0]]) for i in inst})


def slow_shot(data, q):
    """A one-shot BRR sample at q times its rate: (BRR bytes, 0, pitch factor)."""
    from fractions import Fraction
    from scipy.signal import resample_poly
    import numpy as np
    r = Fraction(q).limit_denominator(100)
    y = resample_poly(np.array(brr.decode(data), dtype=np.float64), r.numerator, r.denominator)
    y = y[:len(y) // 16 * 16]
    out = bytearray(tm.encoded_pcm(np.clip(np.rint(y), -32768, 32767).astype(np.int64), os.path.join(tm.ROOT, "build", "cache"), "sb3_slow"))
    out[-9] = out[-9] & ~2 | 1
    return bytes(out), 0, float(r)


def slow_rate(data, loop_off, q):
    """A looping BRR sample at ~q times its rate: (BRR bytes, loop offset, pitch factor). The loop keeps a whole
    number of blocks (the ratio is chosen for it); its start is the first block boundary where the resampled
    signal repeats."""
    from fractions import Fraction
    from scipy.signal import resample_poly
    import numpy as np
    x = np.array(brr.decode(data), dtype=np.float64)
    a, L = loop_off // 9 * 16, len(x) - loop_off // 9 * 16
    L2 = 16 * round(L * q / 16)
    r = Fraction(L2, L)
    y = resample_poly(np.concatenate([x[:a]] + [x[a:]] * 4), r.numerator, r.denominator)
    s = -(-int(a * r + 64) // 16) * 16
    pcm = np.clip(np.rint(y[:s + L2]), -32768, 32767).astype(np.int64)
    os.makedirs(os.path.join(tm.ROOT, "build", "cache"), exist_ok=True)
    out = bytearray(tm.encoded_pcm(pcm, os.path.join(tm.ROOT, "build", "cache"), "sb1_half"))
    out[-9] |= 0x03
    return bytes(out), s // 16 * 9, float(1 / r)


def build(image, path, rom, sb1_dir, unit_choices=(24, 16, 12), cheer_dir=None, b_lo=None, portal=None,
          voice_dir=None, voice_steps=0, slow=(), good_ring=None, drums=DRUMS, bar_rows=ROWS_PER_BAR, echo=None,
          native=None):
    """cheer_dir: also the crowd SFX (features/crowd.py). b_lo: start of game_sfx's cornered part B, kept free
    up to crowd.HIGH_LO ($DD00): gs_song sends it after the song (song 5 has room for B there). portal: also
    World 1's portal sound track (features/portal_sfx.py: it plays this song's SB1 bell). voice_dir: also the
    SB6 stage voices (features/voice_sfx.py): their SFX sequence, and their ring = the free ARAM right below
    $DD00 (B's ARAM included: an SB1 song never sends B); the ring's contents are a list of their own.
    native: NATIVE's / SB2_NATIVE's entry (an SB3 / SB2 song played from its own sequence: no note list)."""
    if native:
        if "sb4" in native:
            song = sb4_song(image)
        elif "seq" in native:             # SB2's: the song's sequences over the image's
            a = bytearray(IMAGE_BASE) + bytearray(image) + bytearray(0x10000 - IMAGE_BASE - len(image))
            own = open(os.path.join(os.path.dirname(path), native["seq"]), "rb").read()
            a[SB2_SEQ:SB2_SEQ + len(own)] = own
            song = sb2_song(a, native["song"], native["gain"], native.get("swap", {}), native.get("channels", {}))
        else:
            song = sb3_song(image, native["head"], native["gain"], bool(echo), native.get("slide_scale"))
        notes, meta = [], dict(alias={})
        loop = end = row = 0
    else:
        notes, meta = read_song(path)
        loop, end, row = meta["loop"], meta["end"], meta["row"]
    edl = echo["edl"] if echo else ECHO_DELAY
    echo_base = 0xFD00 - 0x800 * edl        # (the echo buffer up to the directory)
    srcns = sorted({n["srcn"] for n in notes}) if not native else sorted({i[0] for i in song["inst"]} - set(native.get("unused", song.get("unused", ()))))
    smp = sb1_samples(image, srcns, sb1_dir, meta["alias"])
    for s, q in native.get("slow", ()) if native else ():
        if smp[s][0][-9] & 2:             # (a looping one: slow_rate's factor is the other way round)
            data, lp, f = slow_rate(*smp[s], q)
            f = 1 / f
        else:
            data, lp, f = slow_shot(smp[s][0], q)
        smp[s] = (data, lp)
        song["tunings"][s] = struct.pack(">H", round(struct.unpack(">H", song["tunings"][s][:2])[0] * f)) + song["tunings"][s][2:]
    for s, t in native.get("stand", ()) if native else ():      # (a sample a few notes play: another one in its place)
        smp[s], song["tunings"][s] = smp[t], song["tunings"][t]
    for s, q in slow:
        data, lp, f = slow_rate(*smp[s], q)
        smp[s] = (data, lp)
        for n in notes:
            if n["srcn"] == s:
                n["pitch"] = round(n["pitch"] * f)
                n["held"] = [(h[0], round(h[1] * f), *h[2:]) for h in n.get("held", ())]
    zimg, zsamples = sb5_zone1(rom)
    heads = song_heads(zimg)
    (jlo, jhi), jdirs, jedl = sb5_jingles(zimg)
    table_end = SEQ_BASE + 2 + 2 * (len(heads) + 1)
    if jlo < table_end or jhi > SEQ_END:
        raise BuildError(f"SB1 music: SB5's jingles at ${jlo:04X}-${jhi:04X} leave no room for the table")
    n_dirs = 0x15 if native else 0x12       # (entries 0-$14 are the songs', docs/ROM_MAP.md; more than $12 only where needed)
    free_dirs = [d for d in range(n_dirs) if d not in jdirs]
    # BRR bytes can be shared, but 3-4's $15 and $16 are tuned two octaves apart.
    root = {s: next(r for r in srcns if smp[r] == smp[s] and
                    (not native or song["tunings"][r] == song["tunings"][s])) for s in srcns}
    if len(set(root.values())) > len(free_dirs):
        raise BuildError(f"SB1 music: too many samples ({len(set(root.values()))}, {len(free_dirs)} fit)")
    dir_of = {s: free_dirs[k] for k, s in enumerate(sorted(set(root.values())))}
    dir_of = {s: dir_of[root[s]] for s in srcns}
    dirs, tunings = bytearray(4 * n_dirs), bytearray(4 * n_dirs)
    # the crowd around the cornered sound's part B (1-6), then SB1's samples from $8000 up to it (those that
    # do not fit there above B, from crowd.HIGH_LO)
    blocks = []
    low_top, high_lo = (b_lo, crowd.HIGH_LO) if b_lo is not None else (echo_base, echo_base)
    if cheer_dir:
        cblocks, _, _ = crowd.layout(cheer_dir, b_lo)
        blocks += cblocks
        low_top = cblocks[0][0]
        if len(cblocks) > 1:
            high_lo = cblocks[1][0] + len(cblocks[1][1])
    lo, hi, n_smp = SAMPLE_BASE, high_lo, 0
    uploaded = {}
    for s in srcns if not native else sorted(srcns, key=lambda s: -len(smp[s][0])):
        data, loop_off = smp[s]
        if root[s] != s:
            continue
        key = (bytes(data), loop_off)
        if key in uploaded:
            a = uploaded[key]
            struct.pack_into("<HH", dirs, 4 * dir_of[s], a, a + loop_off)
            continue
        # (an SB3 song: above B first, so that the range below it stays for the voices' ring)
        if lo + len(data) <= low_top and not (native and hi + len(data) <= echo_base):
            a, lo = lo, lo + len(data)
        elif hi + len(data) <= echo_base:
            a, hi = hi, hi + len(data)
        else:
            raise BuildError(f"SB1 music {os.path.basename(path)}: no room for SB1 sample {s:02X} "
                             f"around the cornered sound's part B")
        struct.pack_into("<HH", dirs, 4 * dir_of[s], a, a + loop_off)
        uploaded[key] = a
        blocks.append((a, bytes(data)))
        n_smp += len(data)
    space = Space([(table_end, jlo), (jhi, SEQ_END), (lo, low_top), (hi, echo_base)])
    # SB5's jingles where SB5 has them (echo delay 1), their samples wherever they fit
    jimg = bytearray(zimg[jlo:jhi])
    for p in jedl:
        jimg[p - jlo] = edl
    blocks.append((jlo, bytes(jimg)))
    jbytes, silent, aliased = 0, None, {}

    def put_sb5(d):
        start, n = zsamples[d]
        loop_off = struct.unpack_from("<H", zimg, 0xFD00 + 4 * d + 2)[0] - start
        a = space.alloc(n, f"SB5 sample {d:02X}")
        blocks.append((a, bytes(zimg[start:start + n])))
        struct.pack_into("<HH", dirs, 4 * d, a, a + loop_off)
        return n

    for d in jdirs:
        tunings[4 * d:4 * d + 4] = zimg[0xFE00 + 4 * d:0xFE04 + 4 * d]
        if d in OPTIONAL_DIRS:
            continue
        if d in SILENT_DIRS:
            if silent is None:
                silent = space.alloc(9, "a silent block")
                blocks.append((silent, bytes([0x03]) + bytes(8)))
            struct.pack_into("<HH", dirs, 4 * d, silent, silent)
            continue
        jbytes += put_sb5(d)
    # tuning: multiplier per sample, note per pitch
    tune, worst = {}, 0.0
    for s in srcns if native else ():
        tunings[4 * dir_of[s]:4 * dir_of[s] + 4] = song["tunings"][s]
    for s in srcns if not native else ():
        ps = sorted({n["pitch"] for n in notes if root[n["srcn"]] == root[s]})
        glides = {h[1] for n in notes if root[n["srcn"]] == root[s] for h in n.get("held", ())} - set(ps)
        semis = [12 * math.log2(p / BASE_PITCH) for p in ps]
        c = math.atan2(sum(math.sin(2 * math.pi * x) for x in semis), sum(math.cos(2 * math.pi * x) for x in semis))
        c /= 2 * math.pi
        while round(semis[0] - c) < -24:      # (2-2's bass: below Hudson's note 0) the notes an octave up
            c -= 12
        mult = round(BASE_MULT * 2 ** (c / 12))
        notemap = {}
        for p, x in zip(ps, semis):
            n = 24 + round(x - c)
            if not 0 <= n < 96:
                raise BuildError(f"SB1 music: sample {s:02X} pitch {p:04X} out of Hudson's range")
            notemap[p] = n
            worst = max(worst, abs(1200 * math.log2(pitch_of(n, mult) / p)))
        for p in glides:              # (on the way to a note: the closest semitone)
            notemap[p] = min(max(24 + round(12 * math.log2(p / BASE_PITCH) - c), 0), 95)
        tune[s] = (mult, notemap)
        tunings[4 * dir_of[s]:4 * dir_of[s] + 4] = struct.pack(">H", mult) + TUNING_TAIL
    # instruments: one per sample (its directory entry, SB1's ADSR and release GAIN)
    inst_of, instruments = {}, []
    for s, a1, a2, gain in song["inst"] if native else ():
        instruments.append(bytes([dir_of.get(s, 0), a1, a2, gain]))
    for k, s in enumerate(srcns) if not native else ():
        a1, a2, gain = meta["inst"][s]
        if not gain & 0x80:
            # Hudson reads an instrument with a release GAIN under $80 another way (byte 3 must have bit 7):
            # SB1's 00 (direct, volume 0) becomes $9F, the fastest linear decrease (~2 ms)
            gain = 0x9F
        instruments.append(bytes([dir_of[s], a1, a2, gain]))
        inst_of[s] = k
    volpan = {lr: volume_pan(*lr) for n in notes for lr in ((n["vl"], n["vr"]), *(h[2:] for h in n.get("held", ())))}
    if native:
        keys, worst = song["tracks"], 0.0
        sizes, sub_sizes = {ch: len(t) for ch, t in keys.items()}, [len(d) for d in song["subs"]]
        tempo, units = song["tempo"], 12 >> song["shift"]
        unit_ms = TIMER_MS * 256 / (tempo_38(tempo) >> song["shift"])
        row = units * unit_ms
        channels_of.dropped = 0
    else:
        # units a row: 24 (as written), 16 or 12, whichever has the tempo closest to SB1's (the driver's tempo
        # byte is coarse, and too fast tempos need fewer units)
        best = None
        for units in unit_choices:
            if any(n["t"] * units % UNITS_PER_ROW for n in notes):
                continue
            tempo, unit_ms = tempo_for(row / units)
            err = abs(unit_ms * units / row - 1)
            if best is None or err < best[0] - 1e-4:
                best = (err, units, tempo, unit_ms)
        err, units, tempo, unit_ms = best
        if err > 0.01:
            raise BuildError(f"SB1 music: no tempo within 1 % of SB1's ({err * 100:.1f} %)")
        if units != UNITS_PER_ROW:
            for n in notes:
                n["t"] = n["t"] * units // UNITS_PER_ROW
                n["d"] = max(1, round(n["d"] * units / UNITS_PER_ROW))
                n["held"] = sorted({round(h[0] * units / UNITS_PER_ROW): (round(h[0] * units / UNITS_PER_ROW), *h[1:])
                                    for h in n.get("held", ())}.values())
            loop, end = loop * units // UNITS_PER_ROW, end * units // UNITS_PER_ROW
            if any(n["t"] + n["d"] > m["t"] for ns in lines_of(notes, drums).values() for n, m in zip(ns, ns[1:])):
                raise BuildError(f"SB1 music: notes overlap at {units} units a row")
        bar = bar_rows * units
        if (end - loop) % bar:  # SB1's boss song loops over 24.5 bars: chunks of half a bar
            bar //= 2
        if loop % bar:          # a loop point inside a bar (World 6: row 9): the song starts with a rest up to it
            pad = bar - loop % bar
            for n in notes:
                n["t"] += pad
            loop, end = loop + pad, end + pad
        if loop % bar or end % bar:
            raise BuildError("SB1 music: loop / end not on a bar")
        chans = channels_of(lines_of(notes, drums))
        keys = {ch: line_bars(ns, end // bar, inst_of, tune, volpan, bar) for ch, ns in chans.items()}
        # echo: the channels whose notes came mostly from the original's echo voices
        echo_chans = {ch for ch, ns in chans.items()
                      if echo and 2 * sum(1 for n in ns if echo["voices"] >> n["voice"] & 1) > len(ns)}
        build_all, sizes, sub_sizes = assemble(keys, loop // bar, tempo, bar, echo_chans)
    extra = (song["shift"], song["perc"]) if native else (0, ())
    hl = len(header({ch: 0 for ch in keys}, instruments, echo, *extra))
    # header, tracks and subroutines wherever they fit (the free ARAM is in pieces), largest first
    taddr, sub_addr = {}, [0] * len(sub_sizes)
    parts = ([(hl, "the song's header", None)] + [(sizes[ch], f"track {ch}", ("t", ch)) for ch in sizes]
             + [(n, "a subroutine", ("s", i)) for i, n in enumerate(sub_sizes)])
    for n, what, key in sorted(parts, key=lambda p: -p[0]):
        a = space.alloc(n, what)
        if key is None:
            head = a
        elif key[0] == "t":
            taddr[key[1]] = a
        else:
            sub_addr[key[1]] = a
    tr, subs = (({ch: sb3_calls(t, sub_addr) for ch, t in song["tracks"].items()}, [sb3_calls(d, sub_addr) for d in song["subs"]])
                if native else build_all(sub_addr))
    for a, data in zip(sub_addr, subs):
        blocks.append((a, data))
    portal_info = None
    if portal:
        from . import portal_sfx
    if portal in ("hatch", "chime"):    # 2-1's, 2-2's gate, the Hall's chip: its own tone (a directory entry of
        sq = portal_sfx.hatch_sequence if portal == "hatch" else portal_sfx.chime_sequence  # portal_sfx's, no song sample)
        n = len(sq(0))
        pa, ta = space.alloc(n, f"the {portal}'s sound"), space.alloc(len(portal_sfx.tone()), f"the {portal}'s tone")
        seq = sq(pa)                    # (the header has its address: apart, so that the songs share the rest)
        blocks += [(pa, seq[:3]), (pa + 3, seq[3:]), (ta, portal_sfx.tone())]
        portal_info = (pa, struct.pack("<HH", ta, ta))
    elif portal:
        if portal_sfx.BELL not in dir_of:
            raise BuildError(f"SB1 music {os.path.basename(path)}: no SB1 bell (sample {portal_sfx.BELL:02X}) for "
                             "the portal sound")
        n = len(portal_sfx.sequence(0))
        pa = space.alloc(n, "the portal sound")
        blocks.append((pa, portal_sfx.sequence(pa)))
        portal_info = (pa, bytes(dirs[4 * dir_of[portal_sfx.BELL]:4 * dir_of[portal_sfx.BELL] + 4]))
    # SB5 samples kept only when there is room; else the SB1 sample of the song that sounds most alike
    # (zero-crossing rate) plays in their place
    for d in OPTIONAL_DIRS:
        if d not in jdirs:
            continue
        try:
            jbytes += put_sb5(d)
        except BuildError:
            start, n = zsamples[d]
            z = _zcr(bytes(zimg[start:start + n]))
            s = min(srcns, key=lambda s: abs(_zcr(smp[s][0]) - z))
            dirs[4 * d:4 * d + 4] = dirs[4 * dir_of[s]:4 * dir_of[s] + 4]
            aliased[d] = s
    voice_info = None
    if voice_dir:
        from . import voice_sfx
        # instrument / directory entry: 29 / $3E, or (the crowd's there) 30 / a directory entry of the song's
        # range it leaves blank; their SFX sequences first (the ring takes what is left below B)
        inst, src = voice_sfx.INST, voice_sfx.SRC
        if cheer_dir:
            inst = VOICE_INST_CROWD
            src = max(d for d in free_dirs if d not in dir_of.values() and d not in jdirs)
        va, vseq = [], []
        for good in (False, True):
            sq = voice_sfx.sequence(0, voice_dir, good, voice_steps, inst)
            a = space.alloc(len(sq), "the stage voices' SFX")
            vseq.append((a, voice_sfx.sequence(a, voice_dir, good, voice_steps, inst)))
            blocks.append(vseq[-1])
            va.append(a)
    if voice_dir and good_ring is not None:
        # "good" only, from the ARAM of SB1 sample good_ring (the song is over when the clear jingle plays); the
        # head list = the sequences again (no "start" blocks)
        ring = struct.unpack_from("<H", dirs, 4 * dir_of[good_ring])[0]
        nr = len(smp[good_ring][0]) // 9 & ~1
        if nr < voice_sfx.MIN_RING:
            raise BuildError(f"SB1 music {os.path.basename(path)}: sample {good_ring:02X} too short for a ring")
        voice_info = (tuple(va), ring, nr, False, voice_steps, inst, src, tuple(vseq))
    elif voice_dir:
        # the ring: the free ARAM right below $DD00 with the cornered sound's part B (shared: B goes back to its
        # top after a voice), or a free range of its own if that is bigger (B then stays). With the crowd (1-6)
        # around B: B's ARAM only
        below = [r for r in space.ranges if r[1] == low_top and not cheer_dir]
        lo_ring = below[0][0] if below else b_lo
        nr = (crowd.HIGH_LO - lo_ring) // 9 & ~1 if b_lo is not None else 0      # (a song over part B: a range of its own)
        own = max(space.ranges, key=lambda r: r[1] - r[0])
        if (own[1] - own[0]) // 9 & ~1 > nr:
            nr = (own[1] - own[0]) // 9 & ~1
            ring, shared = own[1] - 9 * nr, False
            own[1] = ring
        else:
            ring, shared = crowd.HIGH_LO - 9 * nr, True
            if below and ring < below[0][1]:
                below[0][1] = ring
        if nr < voice_sfx.MIN_RING or (shared and (crowd.HIGH_LO - b_lo) % 18):
            raise BuildError(f"SB1 music {os.path.basename(path)}: ring ${ring:04X} for the stage voices")
        voice_info = (tuple(va), ring, nr, shared, voice_steps, inst, src, None)
    if os.path.basename(path) == "sb1_w33sb3_song.txt":
        if not any(lo <= 0x3600 and hi >= 0x3E00 for lo,hi in space.ranges):
            raise BuildError("3-3 needs ARAM $3600-$3DFF for the water effects")
    blocks.append((head, header(taddr, instruments, echo, *extra)))
    blocks += [(taddr[ch], tr[ch]) for ch in sorted(tr)]
    # song table: command 1 = SB1's song, 2.. = SB5's (their headers where SB5 has them)
    blocks.append((SEQ_BASE, struct.pack(f"<{len(heads) + 2}H", SEQ_BASE + 2, head, *heads[1:], 0)))
    blocks += [(0xFD00, bytes(dirs)), (0xFE00, bytes(tunings))]
    seq = hl + sum(sizes.values()) + sum(map(len, subs))
    info = dict(seq=seq, samples=n_smp, notes=len(notes), tempo=tempo, unit_ms=unit_ms, row_ms=row,
                cents=worst, channels=sorted(keys), subs=len(subs), units=units, jingles=(jlo, jhi), jingle_dirs=jdirs,
                jingle_samples=jbytes, aram_left=space.free(), head=head, aliased=aliased,
                dropped=channels_of.dropped, portal=portal_info, voice=voice_info)
    spans = sorted((a, a + len(d)) for a, d in blocks)
    if any(p[1] > q[0] for p, q in zip(spans, spans[1:])):
        raise BuildError(f"SB1 music {os.path.basename(path)}: upload blocks overlap in ARAM (their order matters)")
    return blocks, info


# Blocks of this size or more that several songs upload with the same bytes (SB1's samples, SB5's jingles'
# samples) are stored once in ROM: a song's list names them after its own blocks (raw_entries) and sb1m_song
# sends each with Hudson's raw mode ($03D1 = 1), as Hudson sends a song's samples.
SHARE_MIN = 64


def raw_entries(entries):
    """[(ARAM address, length, ROM address)] -> the part after the list's end word and jump address:
    [length, ARAM address, ROM address (long)] ..., then a zero length."""
    return b"".join(struct.pack("<HH", n, a) + rom_a.to_bytes(3, "little") for a, n, rom_a in entries) + b"\x00\x00"


def sent(lst, rom):
    """What sb1m_song uploads from a song_list (the shared blocks read from the ROM): [(ARAM address, data)]."""
    out, p = [], 0
    while True:
        n, a = struct.unpack_from("<HH", lst, p)
        if n == 0:
            break
        out.append((a, bytes(lst[p + 4:p + 4 + n])))
        p += 4 + n
    p += 4                              # end word, jump address
    while True:
        n = struct.unpack_from("<H", lst, p)[0]
        if n == 0:
            return out
        a = struct.unpack_from("<H", lst, p + 2)[0]
        o = off(int.from_bytes(lst[p + 4:p + 7], "little"))
        out.append((a, bytes(rom[o:o + n])))
        p += 7


def song_list(blocks, shared, pool):
    """A song's upload list: its own blocks, end word, jump address, then the shared ones (raw_entries)."""
    own = [(a, d) for a, d in blocks if d not in shared]
    raw = [(a, len(d), pool.get(d, 0)) for a, d in blocks if d in shared]
    return tm._list(own, bytes([0x00, 0x08])) + raw_entries(raw)


# SB5's ZONE1 stage music (music id 6 = set $2C + song 5): every World 1 stage with it now uploads its SB1
# list instead of song 5 (sb1m_song); song 5's own samples ($25, $26: directories 5, 6, no other song lists
# them, the jingles kept in the lists use 2, 3, 11-13) are only uploaded by SB5's ZONE1 stages left out of
# World 1's chain ($0E, $0F, $12-$16). Set $2C stays (the stage scripts still send it; the lists keep its
# jingles).
OLD_DATA = [("free_dc_zone1", 0xDC501D, 3690 + 3717, 0xEEEAE4CE,
             "freed SB5 ZONE1 music samples $25-$26 (song 5)")]


def free_old(rb):
    """After apply() (the lists copy the jingles' samples from song 5): SB5's ZONE1-only samples -> $FF."""
    for name, start, size, crc, purpose in OLD_DATA:
        rb.free_old(name, start, size, crc, purpose)


# Where each list goes: banks $EC-$EF are also the only place for streamed bomber poses, so at most two lists
# there per bank as before (stream_ef stays for the poses)
LIST_REGION = {"w1": "stream_ed", "w3": "stream_ed", "w2": "stream_ec", "w4": "stream_ee", "w6": "obj_f8",
               "w1m": "stream_ed", "w3m": "stream_ed", "w2m": "stream_ec", "w4m": "stream_ee",
               "savem": "pad_cc", "battlem": "pad_cc", "vic4": "free_song_dd6", "score4": "free_song_d9b", "draw": "free_song_dd6",
               "w5": "obj_f7", "w6m": "obj_f8", "w33sb3": "free_d6", "w34sb3": "music_fd", "w35sb3": "c2", "w36sb3": "sb1_f4", "w37sb3": "c2"}


# Original scores, generated by compose_world3.py and midi_song.py.
for _n, _region in enumerate(("free_d6", "music_fd", "c2", "sb1_f4", "c2", "obj_f8"), 3):
    _name = f"w3{_n}m"
    IMAGE_FILES[_name] = "sb2_world_map.bin"
    SONG_DRUMS[_name] = (0x02, 0x0B)
    SONG_UNITS[_name] = (12,)
    LIST_REGION[_name] = _region


# lists put in a region that only exists after bombers.free_stock_sheets (the first thing there, at that
# address): 1-7's boss song (no room left in the OBJ / stream banks)
# (address None: right after the list before it there; ZONE3's SB3 song: its samples take 25 KB)
LATE = {"boss": ("free_c7_sheets", 0xC74000), "w3map3": ("free_c7_sheets", None), "w32sb3": ("free_c7_sheets", None),
        "w38sb3": ("free_c7_sheets", None)}
# SB3 songs' big samples: sent raw from another bank (the list then stays in one): those over this size, their region
# (None: RAW_TAIL, the end of $C8, free only after bombers.free_stock_sheets: late_alloc puts them there)
RAW_OVER = {"vic4": (6000, "free_song_d9"), "w31sb3": (1500, None), "w32sb3": (8192, "music_fd"), "w33sb3": (1500, "objmap2"), "w34sb3": (1500, "c9"),
            "w35sb3": (1500, None), "w36sb3": (500, None), "w37sb3": (1500, "e3_audio"), "w38sb3": (1500, "e3_audio")}
# the late tails (key: RAW_OVER's region): (region cut, its first address, the new region's name, its end)
RAW_TAILS = {None: ("free_c8_sheets", 0xC88C00, "free_c8_sb3", 0xC90000),
             "c9": ("free_c9_sheets", 0xC95C00, "free_c9_sb3", 0xC98000)}
RAW_TAIL = RAW_TAILS[None]
RAW_MORE = ["objmap2", "title_fc", "c0", "c4", "sb1_f4", "wmap_f5"]     # (an SB3 song's raw samples a tail has no room for)
_late_raw = []
_late = []


def late_alloc(rb):
    """After bombers.free_stock_sheets: the LATE lists and RAW_TAIL's samples at their addresses."""
    for key, (region, at, name, end) in RAW_TAILS.items():
        rb.regions[region].end = at
        rb.add_region(name, at, end, "SB3 songs' samples (the end of freed SB5 character OBJ sheets)")
        for d, song, k in _late_raw:
            if k == key:
                rb.alloc(name, d, f"SB1 music: samples of {song} ({len(d)} B, sent raw)")
    for name, lst, stage in _late:
        region, at = LATE[name]
        a = rb.alloc(region, lst, f"SB1 music {name} (stage ${stage:02X}...): Hudson upload list (sequence, samples)")
        if a != at:
            raise BuildError(f"SB1 music {name}: list at ${a:06X}, not ${at:06X} (allocate it first in {region})")
    _late.clear()


def apply(rb, sound_dir, b_lo, portal_table=None, voice_table=None, corner_table=None):
    """-> (asm defines, [info per stage]). SB1M_TABLE: per stage [stage id, upload list (long)], then $FF.
    portal_table: game_sfx's PORTAL table (filled here: per stage of portal_sfx.STAGES [stage id, its list of the
    portal sound's entries (long)], then $FF)."""
    from . import portal_sfx
    table, infos, lists, pinfo = bytearray(), [], {}, {}
    portal_songs = {name: "hatch" if stage in portal_sfx.HATCH_STAGES else
                    "chime" if stage in portal_sfx.CHIME_STAGES else "bell"
                    for stage, name, _ in STAGES if stage in portal_sfx.STAGES}
    from . import voice_sfx
    voice_songs = {name for stage, name, _ in STAGES if stage in voice_sfx.RING_STAGES}
    vinfo, built = {}, {}
    for stage, name, sb1_dir in STAGES:
        if name not in built:       # one list per song, shared by its stages
            image = open(os.path.join(sound_dir, IMAGE_FILES.get(name, f"sb1_stage_{IMAGES.get(name, name)}.bin")), "rb").read()
            blocks, info = build(image, os.path.join(sound_dir, f"sb1_{TRY.get(name, name)}_song.txt"), rb.d, sb1_dir,
                                 SONG_UNITS.get(name, (24, 16, 12)),
                                 sound_dir if name in crowd.SONGS else None,
                                 tm.SFX_BASE if name in MENU_SONGS else None if name in NO_PART_B else b_lo,
                                 portal=portal_songs.get(name),
                                 voice_dir=sound_dir if name in voice_songs else None,
                                 voice_steps=voice_sfx.START_STEPS.get(stage, 0), slow=SLOW_RATE.get(name, ()),
                                 good_ring=GOOD_RING.get(name), drums=SONG_DRUMS.get(name, DRUMS),
                                 bar_rows=BAR_ROWS.get(name, ROWS_PER_BAR), echo=SONG_ECHO.get(name),
                                 native=NATIVE.get(name) or SB2_NATIVE.get(name) or SB4_NATIVE.get(name))
            pinfo[name] = info["portal"]
            vinfo[name] = info["voice"]
            built[name] = (stage, blocks, info)
    # blocks uploaded with the same bytes by several songs: stored once (song_list)
    users = {}
    for name, (_, blocks, _) in built.items():
        for _, d in blocks:
            if len(d) >= SHARE_MIN:
                users.setdefault(d, set()).add(name)
    # (an SB3 song's big samples too: sent raw from another bank, its list then stays in one)
    shared = {d for d, names in users.items() if len(names) > 1 or any(len(d) > RAW_OVER[n][0] for n in names & set(RAW_OVER))}
    # the lists first (their size does not depend on where the shared blocks go), then the shared blocks in
    # the same regions, then the lists' final bytes
    regions = list(dict.fromkeys([LIST_REGION.get(n, "obj_f8") for n in built] + ["obj_f8", "obj_f7"]))
    late_at = {}
    for name, (stage, blocks, info) in built.items():
        lst = song_list(blocks, shared, {})
        if name in LATE:        # a region freed later in the build (late_alloc puts it there, in this order)
            region, a = LATE[name]
            a = a if a is not None else late_at[region]
            late_at[region] = a + len(lst)
            LATE[name] = (region, a)
        else:
            a = rb.alloc([LIST_REGION.get(name, "obj_f8"), "obj_f8", "obj_f7"], lst,
                         f"SB1 music {name} (stage ${stage:02X}...): Hudson upload list (sequence, own samples)")
        if (a & 0xFFFF) + len(lst) > 0x10000:
            raise BuildError("SB1 music: an upload list crosses a bank")
        lists[name] = a
        own = sum(len(d) for _, d in blocks if d not in shared)
        infos.append(dict(info, stage=stage, name=name, list=len(lst), own=own,
                          shared=sum(len(d) for _, d in blocks if d in shared)))
    pool = {}
    for d in sorted(shared, key=lambda d: (-len(d), d)):     # a fixed order (the build is reproducible)
        names = sorted(users[d])
        if names[0] in RAW_OVER and RAW_OVER[names[0]][1] in RAW_TAILS:
            key = RAW_OVER[names[0]][1]
            at = RAW_TAILS[key][1] + sum(len(x) for x, _, k in _late_raw if k == key)
            if at + len(d) <= RAW_TAILS[key][3]:
                pool[d] = at
                _late_raw.append((d, names[0], key))
                continue
        over = [RAW_OVER[names[0]][1]] if names[0] in RAW_OVER and RAW_OVER[names[0]][1] not in RAW_TAILS else []
        pool[d] = rb.alloc(over + (RAW_MORE if names[0] in RAW_OVER else []) + regions, d,
                           f"SB1 music: block shared by {' '.join(names)} ({len(d)} B, sent raw)")
    later = bytearray(rb.d)
    for key, (_, at, _, end) in RAW_TAILS.items():
        tail = b"".join(d for d, _, k in _late_raw if k == key)
        later[off(at):off(at) + len(tail)] = tail
        if at + len(tail) > end:
            raise BuildError(f"SB1 music: the raw tail at ${at:06X} is full ({len(tail)} B)")
    for name, (stage, blocks, _) in built.items():
        lst = song_list(blocks, shared, pool)
        if sorted(sent(lst, later)) != sorted(blocks):
            raise BuildError(f"SB1 music {name}: the list with shared blocks does not send what the song needs")
        if name in LATE:
            _late.append((name, lst, stage))
        else:
            o = off(lists[name])
            rb.d[o:o + len(lst)] = lst
    for stage, name, _ in STAGES:
        table += bytes([stage]) + lists[name].to_bytes(3, "little")
    for stage, (load, play) in MUSIC_SCRIPTS.items():
        rb.patch(load, bytes.fromhex("FF A0 0F"), bytes.fromhex("FF A0 06"),
                 f"stage ${stage:02X} loads music id 6 (its SB1 song through sb1m_song)")
        # type 0E script: `42 j 03` (SB5's boss jingle) `FD 0E 40 00 00` (64 frames) `42 0F 00` `01` `00`: the
        # owner wants only the stage intro jingle, then the music (no boss jingle, no wait)
        o = play - 8
        old = bytes(rb.d[o & 0x3FFFFF:(o & 0x3FFFFF) + 13])
        if old[0] != 0x42 or old[2:] != bytes.fromhex("03 FD 0E 40 00 00 42 0F 00 01 00"):
            raise BuildError(f"stage ${stage:02X}: type 0E script at ${o:06X} is {old.hex(' ')}")
        rb.patch(o, old, bytes.fromhex("42 06 00 01 00") + bytes(8),
                 f"stage ${stage:02X} plays music id 6 at once (no boss jingle)")
    for stage, (load, play) in ZONE2_SCRIPTS.items():
        rb.patch(load, bytes.fromhex("42 06 04 FF A0 07"), bytes.fromhex("42 06 04 FF A0 06"),
                 f"stage ${stage:02X} loads music id 6 (its own song through sb1m_song)")
        if stage in OWN_START:
            rb.patch(play, bytes.fromhex("42 07 00"), bytes(3),
                     f"stage ${stage:02X}: no music request from its script (asm/world2.asm w26_intro asks for id 6)")
        else:
            rb.patch(play, bytes.fromhex("42 07 00"), bytes.fromhex("42 06 00"), f"stage ${stage:02X} plays music id 6")
    for stage, (load, play) in ZONE3_SCRIPTS.items():
        wait = bytes([0x42, ZONE3_WAIT[stage], 0x04, 0xFF, 0xA0])
        rb.patch(load, wait + b"\x08", wait + b"\x06",
                 f"stage ${stage:02X} (and the World 3 Hall) loads music id 6 (its own song through sb1m_song)")
        rb.patch(play, bytes.fromhex("42 08 00"), bytes.fromhex("42 06 00"), f"stage ${stage:02X} (and the Hall) plays music id 6")
    table.append(0xFF)
    t = rb.alloc("bulk", bytes(table), "SB1 music: stage -> upload list")
    if corner_table is not None:      # stages whose song keeps B free, without voices: B sent with the song
        cst = [stage for stage, name, _ in STAGES if name not in NO_PART_B
               and (stage not in voice_sfx.RING_STAGES or not vinfo[name][3])]
        if len(cst) >= 16:
            raise BuildError("SB1 music: CORNER_TAB too small")
        rb.d[corner_table & 0x3FFFFF:(corner_table & 0x3FFFFF) + len(cst) + 1] = bytes(cst) + b"\xFF"
    if voice_table is not None:
        voice_sfx.fill(rb, voice_table, [(stage, vinfo[name]) for stage, name, _ in STAGES
                                         if stage in voice_sfx.RING_STAGES], sound_dir)
    if portal_table is not None:
        ptab = bytearray()
        for stage, name, _ in STAGES:
            if stage in portal_sfx.STAGES:
                seq, bell = pinfo[name]
                pl = rb.alloc("bulk", tm._list(portal_sfx.entries(seq, bell, stage)
                                               + (portal_sfx.crack_entries(rb) if stage in portal_sfx.CRACK_STAGES else [])),
                              f"World 1 portal sound: stage ${stage:02X} entries (SFX ${portal_sfx.CMD:02X}, SB1 bell)")
                ptab += bytes([stage]) + pl.to_bytes(3, "little")
        for stage in portal_sfx.ROLL_STAGES:
            if stage in WORLD3_SFX:
                continue                        # (3-5's snowball: with its own sounds below)
            pl = rb.alloc("bulk", tm._list(portal_sfx.roll_entries(rb)), f"stage ${stage:02X}: its mine cart's rolling sound (portal_sfx.ROLL)")
            ptab += bytes([stage]) + pl.to_bytes(3, "little")
        for stage, names in WORLD3_SFX.items():
            song = next(n for s, n, _ in STAGES if s == stage)
            got = water_entries(sound_dir, names, 0x3780 if stage == 0x2F else 0x3600)
            for a, d in got[::6]:               # (its samples: over nothing of its song's)
                if any(a < b + len(x) and b < a + len(d) for b, x in built[song][1]):
                    raise BuildError(f"stage ${stage:02X}'s own sounds over its song's blocks {[(hex(b), len(x)) for b, x in sorted(built[song][1])]}")
            if stage in portal_sfx.ROLL_STAGES:
                got += portal_sfx.roll_entries(rb)
            pl = rb.alloc(["c0", "sb1_f4", "music_fd"], tm._list(got), f"stage ${stage:02X}: Unity's {', '.join(n for n, *_ in names)} (SFX $61 on)")
            ptab += bytes([stage]) + pl.to_bytes(3, "little")
        for stage, clips in FIGHT_SFX.items():
            song = next(n for s, n, _ in STAGES if s == stage)
            got = fight_entries(sound_dir, clips, built[song][1])
            pl = rb.alloc(["c0", "sb1_f4", "music_fd", "bulk"], tm._list(got), f"stage ${stage:02X}: Unity's {', '.join(c[0][0] for c in clips)} (SFX $61 on)")
            ptab += bytes([stage]) + pl.to_bytes(3, "little")
        ptab.append(0xFF)
        at, size = portal_table
        if len(ptab) > size:
            raise BuildError("portal sound: game_sfx's PORTAL table is too small")
        o = off(at)
        if any(b != 0xFF for b in rb.d[o:o + size]):
            raise BuildError("portal sound: game_sfx's PORTAL table is not blank")
        rb.d[o:o + len(ptab)] = ptab
    defs = {"SB1M_SB5SONG": f"${SB5_SONG:02X}", "SB1M_SB5SET": f"${SB5_SET:02X}", "SB1M_TABLE": f"${t:06X}",
            "SB1M_FLAG": "$7FFBFA"}       # docs/FREE_SPACE.md
    return defs, infos

# Unity's own stage sounds (assets/sound/<name>.wav), SFX $61 on: (name, sample rate, seconds kept)
WORLD3_SFX = {0x2D: (("WaterCyrcleCurrent", 4600, 0.386), ("Geyser", 4600, 0.386)),
              0x2F: (("RoofIgluFly", 4600, 0.52),),         # 3-5: an igloo's roof lands (asm/w3gim.asm)
              0x30: (("Shock", 6400, 0.55),)}               # 3-6: its crackle (the whistle after it left out)


# 3-7's and 3-8's own sounds, in the sound RAM their song leaves ($B8E2 up to the cornered sound's part B, and the gap between
# the sequences): (wav files played together, rate, seconds, where), SFX $61 on. $61 the Pretty Bomber's entrance (Unity's
# World3HallStageSevenSequence), $62-$64 the Freezer Venus's attacks (FreezerVenusBoss: tornado, ice, invocations; $63 / $64 are
# the voices' from the victory music on: game_sfx sends theirs last)
FIGHT_SFX = {0x31: ((("World3HallBossEntrance",), 5000, 0.95, 0xB8E2),),
             0x0B: ((("lifeup",), 10600, 1.53, 0x9000),),         # the achievements' black screen (asm/achievements.asm note_*)
             0x6C: ((("World3HallBossEntrance",), 4000, 0.90, 0xB8E2), (("TornadoCast",), 3600, 1.0, None),
                    (("IceCast", "Ice"), 8600, 0.65, None), (("SummonCast",), 5600, 0.60, 0x367D))}
FIGHT_SLOT = ((28, 0x39), (30, 0x3B), (27, 0x3A), (29, 0x3E))      # instrument, directory entry (no stage set defines them)
FIGHT_TOP = {0x9000: 0xB8E0, 0xB8E2: 0xD7BA, 0x367D: 0x3E00}


def fight_entries(sound_dir, clips, blocks):
    import numpy as np
    from . import poyo_sfx as ps
    entries, at, top = [], 0, 0
    for i, (names, hz, secs, where) in enumerate(clips):
        if where is not None:
            at, top = where, FIGHT_TOP[where]
        mix = 0
        for n in names:
            rate, x = tm.read_wav(os.path.join(sound_dir, n + ".wav"))
            x = np.pad(tm.resampled(x.astype(float), rate, hz), (0, hz * 2))[:round(hz * secs) // 16 * 16]
            mix = mix + x
        mix = mix.copy()
        fade = len(mix) // 6
        mix[-fade:] *= np.linspace(1, 0, fade)
        pcm = np.rint(mix * (28000 / abs(mix).max())).astype(np.int64)
        sample = bytearray(tm.encoded_pcm(pcm, ps.CACHE, names[0]))
        sample[-9] = (sample[-9] & 0xFC) | 1
        cmd, (inst, src) = 0x61 + i, FIGHT_SLOT[i]
        seq = bytearray(ps.sequence(ps.HURT, at))
        seq[0], seq[6], seq[-2] = (8 if i else 4), inst, round((1000 * secs + 15) / tm.SFX_TICK_MS)
        start = at + len(seq)
        end = start + len(sample)
        if end > top or any(at < b + len(x) and b < end for b, x in blocks):
            raise BuildError(f"{names[0]}: sound RAM ${at:04X}-${end:04X} is not free")
        mult = round(ps.BASE_MULT * hz * 4096 / 32000 / (ps.SFX_PITCH24 * 2 ** ((ps.NOTE - 24) / 12)))
        entries += [(at, bytes(seq + sample)), (0x4410 + 2 * (cmd - 0x21), struct.pack("<H", at)),
                    (0x4550 + cmd - 0x21, bytes([0x12])), (0x44D0 + 4 * inst, bytes([src, 0xFF, 0xE0, 0x9E])),
                    (0xFD00 + 4 * src, struct.pack("<HH", start, start)),
                    (0xFE00 + 4 * src, struct.pack(">H", mult) + bytes([0, 0xCE]))]
        at = end
    return entries


def water_entries(sound_dir, names=WORLD3_SFX[0x2D], base=0x3600):
    """Stage-local Hudson effects in the gap between the song and the jingle sequences (`base`-$3DFF)."""
    import numpy as np
    from . import poyo_sfx as ps
    entries = []
    for i, (name, hz, secs) in enumerate(names):
        addr, cmd = base + i*1024, 0x61+i
        inst, src = (28, 30)[i], (0x39, 0x3B)[i]
        rate, x = tm.read_wav(os.path.join(sound_dir, name+".wav"))
        x = x.astype(float)
        x = x[np.flatnonzero(abs(x) > .015*abs(x).max())[0]:]
        pcm = tm.resampled(x, rate, hz)[:round(hz*secs) // 16 * 16]
        pcm[-200:] *= np.linspace(1,0,200)
        pcm = np.rint(pcm * (26000/abs(pcm).max())).astype(np.int64)
        sample = bytearray(tm.encoded_pcm(pcm, ps.CACHE, name))
        sample[-9] = (sample[-9] & 0xFC) | 1
        seq = bytearray(ps.sequence(ps.HURT, addr))
        seq[0], seq[6], seq[-2] = (4,8)[i], inst, round(max(400, 1000*secs + 15)/tm.SFX_TICK_MS)
        start = addr + len(seq)
        mult = round(ps.BASE_MULT * hz*4096/32000 / (ps.SFX_PITCH24 * 2**((ps.NOTE-24)/12)))
        if len(seq) + len(sample) > (0x3E00 - base) // len(names):
            raise BuildError(f"{name}: {len(seq) + len(sample)} bytes of sound")
        entries += [(addr, bytes(seq+sample)),
                    (0x4410+2*(cmd-0x21), struct.pack("<H", addr)),
                    (0x4550+cmd-0x21, bytes([0x12])),
                    (0x44D0+4*inst, bytes([src,0xFF,0xE0,0x9E])),
                    (0xFD00+4*src, struct.pack("<HH", start,start)),
                    (0xFE00+4*src, struct.pack(">H",mult)+bytes([0,0xCE]))]
    return entries
