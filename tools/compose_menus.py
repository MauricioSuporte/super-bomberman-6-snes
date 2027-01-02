#!/usr/bin/env python3
"""The menus' songs (original pieces, 2026-12-30): writes assets/sound/compose/{save,battle}_<v>.mid.

    python tools/compose_menus.py [save_a ...]     then  python tools/midi_song.py savem battlem
    python tools/music_fit.py preview save_a OUT.wav                       (a quick render of any version)

They replace the streamed recordings of SB6 Unity's save file music (B major, 144 bpm: I V vi IV) and Battle menu
music (F minor / Ab, 162 bpm), in their mood but with their own tunes, for the Hudson driver on SB2's samples the ROM
already carries. 32 bars each (A A' B A''): the first A has the lead's echo, the second a harmony under it.

    save_a    "compass"   138 bpm, A major: a pop anthem           battle_a  "arena"     160 bpm, F minor: octave bass, stabs
    save_b    "stroll"    118 bpm, F major: a shuffle, walking bass battle_b "showdown"  148 bpm, A minor: riff and square lead
    save_c    "overture"  122 bpm, C / Ab major: a gentle march    battle_c  "carnival"  132 bpm, C dorian: a funky clave

Voices (Hudson channels 2-7, 6 notes at once): lead, echo / harmony, bass, 2 comping, 1 drum.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compose_ach as ca  # noqa: E402
from compose_ach import m, note, N  # noqa: E402

QUAL = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 10), "m7": (0, 3, 10), "maj7": (0, 4, 11), "6": (0, 4, 9),
        "sus": (0, 5, 7), "7sus": (0, 5, 10), "m6": (0, 3, 9), "dim": (0, 3, 6), "9": (4, 10, 14), "m9": (3, 10, 14)}
FULL = {"7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11), "6": (0, 4, 7, 9), "9": (0, 4, 7, 10),
        "m9": (0, 3, 7, 10), "m6": (0, 3, 7, 9), "7sus": (0, 5, 7, 10), "dim": (0, 3, 6, 9)}


def chord(c):
    """'F#m7/C' -> (root class, tone classes, comping classes, bass class)"""
    c, _, b = c.partition("/")
    k = 2 if len(c) > 1 and c[1] in "b#" else 1
    sharp = {"F#": "Gb", "C#": "Db", "G#": "Ab", "D#": "Eb", "A#": "Bb"}
    pc = lambda s: N[sharp.get(s, s)]
    r, q = pc(c[:k]), c[k:]
    return r, [(r + t) % 12 for t in FULL.get(q, QUAL[q])], [(r + t) % 12 for t in QUAL[q]], pc(b) if b else r


def sn(s):
    return note({"F#": "Gb", "C#": "Db", "G#": "Ab", "D#": "Eb", "A#": "Bb"}.get(s[:-1], s[:-1]) + s[-1])


def near(pcs, lo, hi):
    return [n for n in range(lo, hi + 1) if n % 12 in pcs]


def at(prog, pos):
    """prog: bars of 'C' or 'C G' (half bars); -> the chord at 16th `pos`"""
    bar = prog[int(pos // 16)].split()
    return chord(bar[int((pos % 16) // (16 / len(bar)))])


def piece(bpm, prog, mel, bass, comp, drums, fills, grid=16, echo=3, harm=(8, 16, 24, 32), harm_lo=55):
    """mel: bars of m() items on a `grid` a bar; bass / comp / drums: patterns [(pos, len, what)] in 16ths (functions of
    the bar for variations); the harmony plays in bars harm[0]-harm[1] and harm[2]-harm[3], the echo in the others."""
    bars, k = len(prog), 16 / grid
    assert len(mel) == bars, (len(mel), bars)
    lead, second, bs, comp2, dr = [], [], [], [[], []], []
    for b in range(bars):
        t0 = 16 * b
        for s, ln, n in mel[b]:
            lead.append((t0 + s * k, ln * k - 0.35, sn(n), 98))
    for i, (s, ln, n, v) in enumerate(lead):
        b = s // 16
        if harm[0] <= b < harm[1] or harm[2] <= b < harm[3]:      # the closest chord tone 3+ semitones under the lead
            c = [x for x in near(at(prog, s)[1], harm_lo, n - 3)]
            if c:
                second.append((s, ln, c[-1], 86))
        else:                                                    # the echo: the same note later, cut at its next one
            e = s + echo
            end = lead[i + 1][0] + echo if i + 1 < len(lead) else 16 * bars
            ln2 = min(ln, end - e, 16 * bars - e)
            nb = e // 16
            if ln2 >= 0.9 and not (harm[0] <= nb < harm[1] or harm[2] <= nb < harm[3]):
                second.append((e, ln2 - 0.1, n, 62))
    prev = None
    for b in range(bars):
        t0 = 16 * b
        for s, ln, what in bass(b):
            r, full, _, root = at(prog, t0 + s)
            low = min(x for x in range(29, 41) if x % 12 == root)
            tone = {"r": low, "o": low + 12, "5": low + (7 if (root + 7) % 12 in full else 6 if (root + 6) % 12 in full else 7),
                    "3": low + next((d for d in (3, 4, 5) if (root + d) % 12 in full), 7),
                    "7": low + next((d for d in (10, 11, 9) if (root + d) % 12 in full), 12)}
            if what == "a":                                      # a chromatic approach to the next bar's root
                nx = at(prog, (t0 + 16) % (16 * bars))[3]
                want = min(x for x in range(29, 41) if x % 12 == nx)
                x = want - 1 if want > low else want + 1
            else:
                x = tone[what]
            bs.append((t0 + s, ln - 0.3, x, 100 if s % 8 == 0 else 86))
        for s, ln, v in comp(b):
            _, _, cp, _ = at(prog, t0 + s)
            opts = near(cp, 57, 70)                              # two upper tones, the closest to the last ones
            pairs = [(x, y) for x in opts for y in opts if 3 <= y - x <= 9]
            root = at(prog, t0 + s)[0]
            pairs = [p for p in pairs if p[0] % 12 != root or p[1] % 12 != root]
            best = min(pairs, key=lambda p: (0 if prev is None else abs(p[0] - prev[0]) + abs(p[1] - prev[1]),
                                             (p[0] % 12 == root) + (p[1] % 12 == root)))
            prev = best
            for i in (0, 1):
                comp2[i].append((t0 + s, ln - 0.2, best[i], v))
        dr += [(t0 + s, 0.9, n, v) for s, n, v in (fills.get(b) or drums(b))]
    return bpm, bars, [(0, 80, lead), (1, 73, second), (2, 33, bs), (3, 12, comp2[0]), (4, 12, comp2[1]), (9, 0, dr)]


K, S, H = 36, 38, 42


def beat(kicks, snares, hats, soft=()):
    """one drum voice: a kick or a snare takes the hat's place"""
    d = {s: (s, H, 56 if s % 4 else 70) for s in hats}
    d.update({s: (s, S, 60) for s in soft})
    d.update({s: (s, K, 100) for s in kicks})
    d.update({s: (s, S, 96) for s in snares})
    return [d[s] for s in sorted(d)]


EVENS = tuple(range(0, 16, 2))
FILL = beat((0, 6), (4, 8, 10, 12, 13, 14, 15), (2,))
FILL2 = beat((0, 3, 6), (4, 10, 12, 14), (8,), (11, 13, 15))


# ---- save files -----------------------------------------------------------------------------------------------
def save_a():
    a = ["A", "E/G#", "F#m7", "D E", "A", "E/G#", "D", "E"]
    a2 = a[:6] + ["D E", "A"]
    b = ["F#m7", "C#m7", "Dmaj7", "A", "Bm7", "F#m7", "Dmaj7", "7"]
    b[-1] = "E7sus"
    t = [m("0:3:E5", "3:3:A5", "6:2:B5", "8:6:C#6", "14:2:B5"), m("0:3:B5", "3:3:G#5", "6:2:E5", "8:8:B5"),
         m("0:3:A5", "3:3:C#6", "6:2:E6", "8:4:C#6", "12:4:A5"), m("0:6:A5", "6:2:F#5", "8:4:G#5", "12:4:B5"),
         m("0:3:E5", "3:3:A5", "6:2:B5", "8:6:C#6", "14:2:D6"), m("0:3:E6", "3:3:B5", "6:2:G#5", "8:8:B5"),
         m("0:3:A5", "3:3:F#5", "6:2:A5", "8:4:D6", "12:4:C#6"), m("0:10:B5", "12:2:G#5", "14:2:B5")]
    t2 = t[:4] + [m("0:3:E5", "3:3:A5", "6:2:C#6", "8:6:E6", "14:2:F#6"), m("0:3:E6", "3:3:B5", "6:2:E6", "8:8:G#5"),
                  m("0:3:A5", "3:3:B5", "6:2:D6", "8:4:C#6", "12:4:B5"), m("0:12:A5")]
    u = [m("0:6:C#6", "6:2:B5", "8:8:A5"), m("0:6:G#5", "6:2:A5", "8:8:E5"),
         m("0:4:F#5", "4:4:A5", "8:4:D6", "12:4:F#6"), m("0:12:E6", "12:4:C#6"),
         m("0:6:D6", "6:2:C#6", "8:8:B5"), m("0:6:C#6", "6:2:A5", "8:8:F#5"),
         m("0:4:A5", "4:4:B5", "8:4:C#6", "12:4:D6"), m("0:8:E6", "8:4:D6", "12:4:B5")]

    def bass(n):
        if 16 <= n < 24:
            return [(0, 6, "r"), (6, 2, "5"), (8, 6, "o"), (14, 2, "5")]
        return [(0, 3, "r"), (3, 3, "r"), (6, 2, "o"), (8, 3, "r"), (11, 3, "5"), (14, 2, "a")]

    def comp(n):
        if 16 <= n < 24:
            return [(s, 2, 74) for s in EVENS]
        return [(s, 2, 88 if s in (0, 6, 12) else 66) for s in EVENS]
    dr = lambda n: beat((0, 6, 8), (4, 12), EVENS) if not 16 <= n < 20 else beat((0, 8), (12,), EVENS)
    return piece(138, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {15: FILL2, 23: FILL, 31: FILL2})


def save_b():
    a = ["F6", "D7", "Gm7", "C7", "F6", "Bb Bdim", "F/C D7", "Gm7 C7"]
    a2 = a[:7] + ["C7 F6"]
    b = ["Bb", "Bbm6", "F6", "D7", "G7", "G7", "C7", "C7"]
    t = [m("0:2:A4", "2:1:C5", "3:2:F5", "5:1:A5", "6:5:G5", "11:1:F5"), m("0:3:F#5", "3:3:D5", "6:6:A5"),
         m("0:2:Bb5", "2:1:A5", "3:2:G5", "5:1:D5", "6:5:F5", "11:1:E5"), m("0:3:E5", "3:3:C5", "6:6:G5"),
         m("0:2:A4", "2:1:C5", "3:2:F5", "5:1:A5", "6:5:C6", "11:1:A5"), m("0:3:Bb5", "3:3:D6", "6:3:B5", "9:3:D6"),
         m("0:2:C6", "2:1:A5", "3:3:F5", "6:2:F#5", "8:1:A5", "9:3:C6"), m("0:3:Bb5", "3:3:G5", "6:3:E5", "9:3:C5")]
    t2 = t[:7] + [m("0:3:Bb5", "3:3:E5", "6:5:F5")]
    u = [m("0:6:D6", "6:2:Bb5", "8:1:C6", "9:3:D6"), m("0:6:Db6", "6:3:Bb5", "9:3:G5"),
         m("0:6:C6", "6:2:A5", "8:1:Bb5", "9:3:C6"), m("0:9:A5", "9:3:F#5"),
         m("0:3:B5", "3:3:G5", "6:3:D6", "9:3:B5"), m("0:6:A5", "6:6:F5"),
         m("0:3:E5", "3:3:G5", "6:3:Bb5", "9:3:D6"), m("0:6:C6", "6:2:C5", "8:1:D5", "9:2:E5", "11:1:G5")]
    tr = 4 / 3

    def bass(n):
        half = len((a + a2 + b + a2)[n].split()) == 2
        return [(0, 4, "r"), (4, 4, "3" if not half else "5"), (8, 4, "5" if not half else "r"), (12, 4, "a")]

    def comp(n):
        return [(4, 2, 84), (4 + 2 * tr, 1.2, 60), (12, 2, 84), (12 + 2 * tr, 1.2, 60)]

    def dr(n):
        return [(0, K, 96), (2 * tr, H, 44), (4, S, 80), (4 + 2 * tr, H, 56), (8, K, 86), (8 + 2 * tr, H, 44), (12, S, 84),
                (12 + 2 * tr, H, 56)]
    fill = [(0, K, 96), (4, S, 84), (4 + 2 * tr, S, 60), (8, S, 84), (8 + tr, S, 60), (8 + 2 * tr, S, 70), (12, S, 96)]
    return piece(118, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {15: fill, 23: fill, 31: fill}, grid=12, echo=4)


def save_c():
    a = ["Cmaj7", "Am7", "Fmaj7", "G7sus", "Em7", "Am7", "Dm7", "G7"]
    a2 = a[:6] + ["Dm7 G7", "C6"]
    b = ["Abmaj7", "Bb", "Gm7", "Cm7", "Abmaj7", "Bb", "C6", "G7"]
    t = [m("0:6:G5", "6:2:E5", "8:4:C5", "12:4:D5"), m("0:6:E5", "6:2:G5", "8:8:A5"),
         m("0:6:A5", "6:2:G5", "8:4:E5", "12:4:C5"), m("0:8:D5", "8:4:F5", "12:4:G5"),
         m("0:6:G5", "6:2:B5", "8:4:D6", "12:4:B5"), m("0:8:C6", "8:4:B5", "12:4:A5"),
         m("0:6:A5", "6:2:F5", "8:4:D5", "12:4:F5"), m("0:8:G5", "8:4:F5", "12:4:D5")]
    t2 = t[:6] + [m("0:6:A5", "6:2:F5", "8:4:B5", "12:4:D6"), m("0:12:C6")]
    u = [m("0:8:Eb6", "8:4:C6", "12:4:Ab5"), m("0:8:D6", "8:4:Bb5", "12:4:F5"), m("0:6:Bb5", "6:2:C6", "8:8:D6"),
         m("0:12:Eb6", "12:4:D6"), m("0:8:C6", "8:4:Eb6", "12:4:G6"), m("0:8:F6", "8:4:D6", "12:4:Bb5"),
         m("0:8:E6", "8:4:D6", "12:4:C6"), m("0:10:D6", "12:4:B5")]
    bass = lambda n: [(0, 6, "r"), (6, 2, "r"), (8, 4, "5"), (12, 2, "o"), (14, 2, "a")]
    comp = lambda n: ([(s, 4, 80) for s in (0, 4, 8, 12)] if 16 <= n < 24 else
                      [(s, 2, 84 if s in (0, 6, 12) else 64) for s in (0, 4, 6, 8, 12, 14)])
    dr = lambda n: beat((0, 8), (4, 12), (2, 6, 10, 14), (15,) if n % 2 else (7,))
    return piece(122, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {15: FILL2, 23: FILL, 31: FILL2}, echo=4)


# ---- Battle menus ---------------------------------------------------------------------------------------------
def battle_a():
    a = ["Fm7", "Fm7", "Db", "Eb", "Fm7", "Fm7", "Db", "C7"]
    a2 = a[:6] + ["Db Eb", "Fm"]
    b = ["Bbm7", "Eb7", "Abmaj7", "Db", "Bbm7", "C7", "Fm", "C7"]
    t = [m("0:2:C5", "2:2:F5", "4:3:G5", "7:5:Ab5", "12:2:G5", "14:2:F5"), m("0:3:Eb5", "3:3:F5", "6:2:C5", "8:6:Eb5", "14:2:F5"),
         m("0:3:F5", "3:3:Ab5", "6:2:Db6", "8:4:C6", "12:4:Ab5"), m("0:3:Bb5", "3:3:G5", "6:2:Eb5", "8:8:Bb5"),
         m("0:2:C5", "2:2:F5", "4:3:G5", "7:5:Ab5", "12:2:Bb5", "14:2:C6"), m("0:3:Eb6", "3:3:C6", "6:2:Ab5", "8:6:C6", "14:2:Bb5"),
         m("0:3:Ab5", "3:3:F5", "6:2:Ab5", "8:4:Bb5", "12:4:Db6"), m("0:6:C6", "6:2:Bb5", "8:4:G5", "12:4:E5")]
    t2 = t[:6] + [m("0:3:Ab5", "3:3:F5", "6:2:Ab5", "8:3:Bb5", "11:3:Db6", "14:2:Eb6"), m("0:10:F6")]
    u = [m("0:3:Db6", "3:3:Bb5", "6:2:F5", "8:8:Ab5"), m("0:3:G5", "3:3:Bb5", "6:2:Db6", "8:8:Eb6"),
         m("0:3:C6", "3:3:Ab5", "6:2:Eb5", "8:8:G5"), m("0:3:Ab5", "3:3:F5", "6:2:Ab5", "8:4:Db6", "12:4:F6"),
         m("0:4:Eb6", "4:4:Db6", "8:4:Bb5", "12:4:F5"), m("0:4:E5", "4:4:G5", "8:4:Bb5", "12:4:Db6"),
         m("0:6:C6", "6:2:Ab5", "8:8:F5"), m("0:2:G5", "2:2:G5", "4:2:Bb5", "6:2:Bb5", "8:2:C6", "10:2:C6", "12:4:E6")]
    bass = lambda n: [(s, 2, "r" if s % 4 == 0 else "o") for s in range(0, 12, 2)] + [(12, 2, "5"), (14, 2, "a")]
    comp = lambda n: ([(0, 6, 80), (8, 6, 80)] if 16 <= n < 20 else
                      [(0, 1.5, 88), (3, 1.5, 80), (6, 1.5, 88), (10, 1.5, 80), (12, 1.5, 84)])
    dr = lambda n: beat((0, 6, 8), (4, 12), EVENS, (15,) if n % 4 == 3 else ())
    return piece(160, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {15: FILL, 23: FILL, 31: FILL2})


def battle_b():
    a = ["Am", "Am7", "F", "G", "Am", "C", "Dm", "E7"]
    a2 = a[:6] + ["F G", "Am"]
    b = ["F", "G", "Em", "Am", "F", "G", "A", "E7"]
    t = [m("0:6:A5", "6:2:E5", "8:2:A5", "10:2:B5", "12:4:C6"), m("0:6:B5", "6:2:A5", "8:4:G5", "12:4:E5"),
         m("0:6:F5", "6:2:A5", "8:2:C6", "10:2:B5", "12:4:A5"), m("0:6:G5", "6:2:B5", "8:8:D6"),
         m("0:6:E6", "6:2:D6", "8:2:C6", "10:2:B5", "12:4:A5"), m("0:6:G5", "6:2:C6", "8:8:E6"),
         m("0:4:F6", "4:4:D6", "8:4:A5", "12:4:D6"), m("0:6:E6", "6:2:D6", "8:4:B5", "12:4:G#5")]
    t2 = t[:6] + [m("0:3:F6", "3:3:C6", "6:2:A5", "8:3:B5", "11:3:D6", "14:2:G5"), m("0:10:A5", "12:2:E5", "14:2:G5")]
    u = [m("0:4:C6", "4:2:A5", "6:2:C6", "8:8:F6"), m("0:4:D6", "4:2:B5", "6:2:D6", "8:8:G6"),
         m("0:4:B5", "4:2:G5", "6:2:B5", "8:8:E6"), m("0:4:C6", "4:4:B5", "8:8:A5"),
         m("0:4:A5", "4:2:C6", "6:2:F6", "8:8:E6"), m("0:4:D6", "4:2:G6", "6:2:F6", "8:8:D6"),
         m("0:12:C#6", "12:4:E6"), m("0:4:D6", "4:4:B5", "8:4:G#5", "12:4:E5")]
    bass = lambda n: [(0, 2, "r"), (2, 1, "r"), (3, 1, "r"), (4, 2, "o"), (6, 2, "7"), (8, 2, "r"), (10, 1, "r"), (11, 1, "r"),
                      (12, 2, "5"), (14, 2, "a")]
    comp = lambda n: ([(s, 2, 80) for s in EVENS] if 16 <= n < 24 else [(0, 3, 88), (6, 2, 80), (8, 3, 84), (14, 2, 76)])
    dr = lambda n: beat((0, 3, 8, 10), (4, 12), EVENS)
    return piece(148, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {15: FILL, 23: FILL, 31: FILL2})


def battle_c():
    a = ["Cm9", "F9", "Cm9", "F9", "Abmaj7", "Bb", "Cm9", "G7"]
    a2 = a[:6] + ["G7", "Cm7"]
    b = ["Fm7", "Bb7", "Ebmaj7", "Cm7", "Abmaj7", "D7", "G7", "G7"]
    t = [m("2:2:G5", "4:2:Bb5", "6:3:C6", "9:3:Bb5", "12:4:G5"), m("2:2:F5", "4:2:A5", "6:6:C6"),
         m("2:2:G5", "4:2:Bb5", "6:3:C6", "9:3:Eb6", "12:4:D6"), m("0:3:C6", "3:3:A5", "6:6:F5"),
         m("0:3:C6", "3:3:Eb6", "6:2:C6", "8:6:G5"), m("0:3:D6", "3:3:F6", "6:2:D6", "8:6:Bb5"),
         m("0:3:Eb6", "3:3:D6", "6:2:C6", "8:4:G5", "12:4:Eb5"), m("0:3:F5", "3:3:G5", "6:2:B5", "8:6:D6")]
    t2 = t[:6] + [m("0:3:F6", "3:3:D6", "6:2:B5", "8:3:G5", "11:3:B5", "14:2:D6"), m("0:3:Eb6", "3:3:C6", "6:6:C6")]
    u = [m("0:6:Ab5", "6:2:C6", "8:8:Eb6"), m("0:6:D6", "6:2:Bb5", "8:8:F5"), m("0:6:G5", "6:2:Bb5", "8:8:D6"),
         m("0:6:C6", "6:2:Bb5", "8:8:G5"), m("0:3:C6", "3:3:Eb6", "6:2:G6", "8:8:Eb6"), m("0:3:F#5", "3:3:A5", "6:2:C6", "8:8:D6"),
         m("0:2:B5", "2:2:B5", "4:2:D6", "6:2:D6", "8:2:F6", "10:2:F6", "12:4:G6"), m("4:2:G5", "6:2:G5", "10:2:G5", "12:4:G5")]
    bass = lambda n: [(0, 3, "r"), (3, 3, "5"), (6, 2, "o"), (10, 2, "7"), (12, 2, "5"), (14, 2, "a")]
    comp = lambda n: [(0, 1.6, 84), (3, 1.6, 80), (6, 1.6, 84), (10, 1.6, 80), (12, 1.6, 84)]
    dr = lambda n: beat((0, 6, 10), (4, 12), EVENS, (7, 15))
    return piece(132, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {15: FILL2, 23: FILL2, 31: FILL2})


# ---- the Boss Rush's menu (2027-01-02): a challenge, faster and darker than the save files' song --------------------------
GALLOP = [(s + o, n, w) for s, w in ((0, "r"), (4, "r"), (8, "r"), (12, "5")) for o, n in ((0, 2), (2, 1), (3, 1))]


def rush_a():
    """"gauntlet": D minor, a galloping bass and a tune that climbs"""
    a = ["Dm", "Dm", "Bb", "C", "Dm", "F", "Gm", "A7"]
    a2 = a[:6] + ["Bb C", "Dm"]
    b = ["Bb", "C", "Am", "Dm", "Gm", "C", "F", "A7"]
    t = [m("0:3:D5", "3:3:F5", "6:2:A5", "8:6:D6", "14:2:C6"), m("0:3:A5", "3:3:F5", "6:2:E5", "8:4:F5", "12:2:G5", "14:2:A5"),
         m("0:3:Bb5", "3:3:A5", "6:2:Bb5", "8:4:D6", "12:4:F6"), m("0:3:E6", "3:3:D6", "6:2:C6", "8:8:G5"),
         m("0:3:D5", "3:3:F5", "6:2:A5", "8:6:D6", "14:2:E6"), m("0:3:F6", "3:3:E6", "6:2:C6", "8:8:A5"),
         m("0:3:Bb5", "3:3:D6", "6:2:G6", "8:4:F6", "12:4:D6"), m("0:3:E6", "3:3:C#6", "6:2:A5", "8:4:E5", "12:4:G5")]
    t2 = t[:6] + [m("0:3:D6", "3:3:Bb5", "6:2:D6", "8:3:E6", "11:3:C6", "14:2:E6"), m("0:10:D6", "12:2:A5", "14:2:C6")]
    u = [m("0:6:D6", "6:2:F6", "8:8:Bb5"), m("0:6:E6", "6:2:G6", "8:8:C6"), m("0:6:C6", "6:2:E6", "8:8:A5"), m("0:4:F6", "4:4:E6", "8:4:D6", "12:4:A5"),
         m("0:2:G5", "2:2:G5", "4:2:Bb5", "6:2:D6", "8:8:G6"), m("0:2:G5", "2:2:G5", "4:2:C6", "6:2:E6", "8:8:G6"),
         m("0:2:A5", "2:2:A5", "4:2:C6", "6:2:F6", "8:8:A6"), m("0:3:G6", "3:3:E6", "6:2:C#6", "8:2:A5", "10:2:B5", "12:2:C#6", "14:2:E6")]
    bass = lambda n: [(s, 2, "r" if s % 4 == 0 else "o") for s in EVENS] if 16 <= n < 20 else GALLOP[:-2] + [(14, 2, "a")]
    comp = lambda n: ([(0, 6, 84), (8, 6, 80)] if 16 <= n < 20 else [(0, 2, 90), (6, 2, 82), (8, 2, 88), (14, 2, 82)])
    dr = lambda n: beat((0, 3, 8, 11), (4, 12), EVENS, (15,) if n % 2 else ())
    return piece(168, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {7: FILL2, 15: FILL, 23: FILL, 31: FILL2})


def rush_b():
    """"countdown": E minor, short calls answered by stabs, a pedal under it"""
    a = ["Em", "Em", "C", "D", "Em", "G", "Am", "B7"]
    a2 = a[:6] + ["C D", "Em"]
    b = ["C", "D", "Bm", "Em", "Am", "D", "G", "B7"]
    t = [m("0:2:E5", "2:2:E5", "4:2:G5", "6:4:B5", "12:2:A5", "14:2:G5"), m("0:2:A5", "2:2:B5", "4:6:E5", "12:2:D5", "14:2:E5"),
         m("0:2:G5", "2:2:G5", "4:2:C6", "6:4:E6", "12:2:D6", "14:2:C6"), m("0:2:D6", "2:2:C6", "4:6:A5", "12:2:B5", "14:2:C6"),
         m("0:2:B5", "2:2:B5", "4:2:E6", "6:4:G6", "12:2:F#6", "14:2:E6"), m("0:2:D6", "2:2:B5", "4:6:G5", "12:2:A5", "14:2:B5"),
         m("0:2:C6", "2:2:B5", "4:2:C6", "6:4:E6", "12:4:A5"), m("0:3:B5", "3:3:D#6", "6:4:F#6", "12:4:A5")]
    t2 = t[:6] + [m("0:3:G5", "3:3:C6", "6:2:E6", "8:3:F#6", "11:3:D6", "14:2:F#6"), m("0:10:E6", "12:2:B5", "14:2:D6")]
    u = [m("0:12:E6", "12:4:G6"), m("0:12:F#6", "12:4:D6"), m("0:12:D6", "12:4:F#6"), m("0:8:E6", "8:4:B5", "12:4:G5"),
         m("0:4:A5", "4:4:C6", "8:8:E6"), m("0:4:A5", "4:4:D6", "8:8:F#6"), m("0:4:B5", "4:4:D6", "8:8:G6"),
         m("0:2:F#6", "2:2:F#6", "4:2:D#6", "6:2:D#6", "8:2:B5", "10:2:B5", "12:2:C#6", "14:2:D#6")]
    bass = lambda n: [(0, 2, "r"), (2, 2, "r"), (4, 2, "o"), (6, 2, "r"), (8, 2, "r"), (10, 2, "7"), (12, 2, "5"), (14, 2, "a")]
    comp = lambda n: ([(s, 1.5, 84) for s in (0, 3, 6, 9, 12, 14)] if 16 <= n < 24 else [(0, 1.5, 88), (6, 1.5, 84), (10, 2, 88), (14, 1.5, 78)])
    dr = lambda n: beat((0, 6, 10), (4, 12), EVENS, (7,) if n % 2 else ())
    return piece(152, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {7: FILL2, 15: FILL, 23: FILL, 31: FILL2})


def rush_c():
    """"last stand": C minor, long notes of a hymn over a running bass"""
    a = ["Cm", "Ab", "Bb", "Cm", "Cm", "Ab", "Fm", "G7"]
    a2 = a[:6] + ["Ab Bb", "Cm"]
    b = ["Ab", "Bb", "Eb", "Cm", "Fm", "Bb", "G7", "G7"]
    t = [m("0:6:G5", "6:2:C6", "8:8:Eb6"), m("0:6:D6", "6:2:C6", "8:8:Ab5"), m("0:6:F5", "6:2:Bb5", "8:8:D6"), m("0:6:Eb6", "6:2:D6", "8:8:C6"),
         m("0:6:G5", "6:2:C6", "8:8:G6"), m("0:6:F6", "6:2:Eb6", "8:8:C6"), m("0:4:Ab5", "4:4:C6", "8:4:F6", "12:4:Eb6"), m("0:8:D6", "8:4:B5", "12:4:G5")]
    t2 = t[:6] + [m("0:3:C6", "3:3:Eb6", "6:2:Ab6", "8:3:G6", "11:3:F6", "14:2:D6"), m("0:12:C6", "12:2:D6", "14:2:Eb6")]
    u = [m("0:3:C6", "3:3:Ab5", "6:2:C6", "8:3:Eb6", "11:5:C6"), m("0:3:D6", "3:3:Bb5", "6:2:D6", "8:3:F6", "11:5:D6"),
         m("0:3:Eb6", "3:3:Bb5", "6:2:Eb6", "8:3:G6", "11:5:Eb6"), m("0:3:D6", "3:3:Eb6", "6:2:D6", "8:8:C6"),
         m("0:3:C6", "3:3:Ab5", "6:2:C6", "8:3:F6", "11:5:C6"), m("0:3:D6", "3:3:Bb5", "6:2:D6", "8:3:Ab6", "11:5:F6"),
         m("0:4:G6", "4:4:F6", "8:4:D6", "12:4:B5"), m("0:2:G5", "2:2:A5", "4:2:B5", "6:2:C6", "8:2:D6", "10:2:F6", "12:4:G6")]
    bass = lambda n: [(0, 2, "r"), (2, 2, "r"), (4, 2, "5"), (6, 2, "r"), (8, 2, "o"), (10, 2, "r"), (12, 2, "5"), (14, 2, "a")]
    comp = lambda n: [(0, 1.5, 88), (3, 1.5, 80), (6, 1.5, 86), (8, 1.5, 84), (11, 1.5, 80), (14, 1.5, 84)]
    dr = lambda n: beat((0, 2, 8, 10), (4, 12), EVENS, (15,) if n % 4 == 3 else ())
    return piece(174, a + a2 + b + a2, t + t2 + u + t2, bass, comp, dr, {7: FILL, 15: FILL2, 23: FILL, 31: FILL2})


VERSIONS = {f.__name__: f for f in (save_a, save_b, save_c, battle_a, battle_b, battle_c, rush_a, rush_b, rush_c)}


def main():
    ca.VERSIONS = VERSIONS
    for v in sys.argv[1:] or VERSIONS:
        ca.write(v, v)


if __name__ == "__main__":
    main()
