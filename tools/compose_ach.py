#!/usr/bin/env python3
"""The achievements scene's song (original pieces, 2026-12-10): writes assets/sound/compose/achievements_<v>.mid.

    python tools/compose_ach.py          then  python tools/midi_song.py achm  (TABLE "achm" = the version chosen)
    python tools/music_fit.py preview ach_<v> OUT.wav                         (a quick render of any version)

Calm loops in the mood of SB6 Unity's "Achievements Menu Music.wav" (F minor, Fm7 arpeggios, soft beat), for the
Hudson driver on SB2's samples the stages already upload. The first piece (83 bpm, electric piano comping on sample
$0E, a busy marimba, hats) tired the owner after a few loops: these follow cozy / lo-fi advice (slow tempo, slow
chord changes with 7ths / 9ths and common tones held in the same voice, sparse melodies with rests, soft attacks, no
bright timbres) and last 32 bars (A A' B A'') so that the loop comes back less often.

    a  "lo-fi"      72 bpm, F minor: sine pad, marimba melody, round bass, soft kick / rim
    b  "music box"  66 bpm, Ab major: marimba arpeggios, a flute-like sine lead, pad, bass; no drums
    c  "night"      76 bpm, F minor: clarinet-like lead, soft strings, bass, brushed kick / rim / shaker

At most 6 notes at once (the song has Hudson channels 2-7). Edit the lists below (or a MIDI in any sequencer) and
run the commands again.
"""
import os
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT_DIR = os.path.join(ROOT, "assets", "sound", "compose")
DIV = 96                      # ticks a beat: 24 a 16th note

N = {n: i for i, n in enumerate("C Db D Eb E F Gb G Ab A Bb B".split())}


def note(s):
    """'Ab4' -> MIDI note"""
    return 12 * (int(s[-1]) + 1) + N[s[:-1]]


# voicings (3 notes, common tones kept in the same voice where they can) and bass roots
VOICE = {"Dbmaj9": "F3 C4 Eb4", "Fm9": "Ab3 Eb4 G4", "Bbm9": "Ab3 C4 Db4", "Gbmaj7": "F3 Bb3 Db4",
         "C7sus4": "Bb3 F4 G4", "C7": "Bb3 E4 G4", "Cm7": "G3 Bb3 Eb4", "Eb7": "G3 Db4 F4", "Ebm9": "Gb3 Db4 F4",
         "Abmaj9": "G3 C4 Bb4", "Eb7sus4": "Ab3 Db4 F4", "Abmaj7": "G3 C4 Eb4", "Eb9": "G3 Db4 F4"}
ROOT_OF = {"Dbmaj9": "Db2", "Fm9": "F2", "Bbm9": "Bb1", "Gbmaj7": "Gb2", "C7sus4": "C2", "C7": "C2", "Cm7": "C2",
           "Eb7": "Eb2", "Ebm9": "Eb2", "Abmaj9": "Ab1", "Eb7sus4": "Eb2", "Abmaj7": "Ab1", "Eb9": "Eb2"}
# arpeggio tones (version b: low -> high)
ARP = {"Abmaj9": "Ab3 Eb4 G4 Bb4 C5", "Fm9": "F3 C4 Eb4 G4 Ab4", "Dbmaj9": "Db4 Ab4 C5 Eb5 F5",
       "Bbm9": "Bb3 F4 Ab4 C5 Db5", "Eb7sus4": "Eb4 Bb4 Db5 F5 Ab5", "Cm7": "C4 G4 Bb4 Eb5 G5",
       "Gbmaj7": "Gb3 Db4 F4 Bb4 Db5", "Eb7": "Eb4 Bb4 Db5 G5 Bb5"}


def m(*items):
    """melody bar: 'start:length:note' items (16ths)"""
    out = []
    for it in items:
        s, ln, n = it.split(":")
        out.append((float(s), float(ln), n))
    return out


# ---- a: lo-fi -------------------------------------------------------------------------------------------------
A_CHORDS = ["Dbmaj9", "Dbmaj9", "Fm9", "Fm9", "Bbm9", "Bbm9", "Gbmaj7", "C7sus4"]
B_CHORDS = ["Bbm9", "Cm7", "Dbmaj9", "Eb7", "Fm9", "Ebm9", "Dbmaj9", "C7sus4"]
A_MEL = [m("4:2:Ab4", "6:2:C5", "8:6:Eb5"), m("0:2:F5", "2:2:Eb5", "4:8:C5"),
         m("4:2:Ab4", "6:2:C5", "8:4:Eb5", "12:2:F5", "14:2:G5"), m("0:10:Eb5"),
         m("4:2:Db5", "6:2:C5", "8:6:Ab4"), m("0:2:F4", "2:2:Ab4", "4:8:Bb4"),
         m("4:4:Db5", "8:4:F5", "12:4:Eb5"), m("0:12:C5")]
A2_MEL = [m("4:2:Ab4", "6:2:C5", "8:6:Eb5"), m("0:2:F5", "2:2:G5", "4:8:Ab5"),
          m("4:2:G5", "6:2:F5", "8:4:Eb5", "12:4:C5"), m("0:12:Eb5"),
          m("4:2:F5", "6:2:Eb5", "8:6:Db5"), m("0:2:C5", "2:2:Ab4", "4:8:Bb4"),
          m("4:4:Bb4", "8:4:Db5", "12:4:F5"), m("0:6:G4", "6:2:Bb4", "8:8:C5")]
B_MEL = [m("0:6:F5", "6:2:Db5", "8:8:C5"), m("0:6:Eb5", "6:2:Bb4", "8:8:G4"),
         m("0:4:Ab4", "4:4:C5", "8:4:Eb5", "12:4:F5"), m("0:8:G5", "8:4:F5", "12:4:Eb5"),
         m("0:6:Ab5", "6:2:G5", "8:8:Eb5"), m("0:6:Gb5", "6:2:F5", "8:8:Db5"),
         m("0:4:C5", "4:4:Eb5", "8:8:F5"), m("0:12:G5")]
A3_MEL = A_MEL[:7] + [m("0:4:C5", "4:4:Bb4", "8:8:G4")]


def version_a():
    chords = A_CHORDS * 2 + B_CHORDS + A_CHORDS
    mel = A_MEL + A2_MEL + B_MEL + A3_MEL
    lead, pad, bass, drums = [], [], [], []
    for b, c in enumerate(chords):
        t0 = 16 * b
        for s, ln, n in mel[b]:
            lead.append((t0 + s, ln, note(n), 96))
        if b == 0 or chords[b - 1] != c or b % 2 == 0:     # the pad holds a chord as long as it lasts (1 or 2 bars)
            ln = 32 if b % 2 == 0 and b + 1 < len(chords) and chords[b + 1] == c else 16
            for n in VOICE[c].split():
                pad.append((t0, ln - 0.5, note(n), 90))
        r = note(ROOT_OF[c])
        bass.append((t0, 10, r, 100))                      # the root, then a soft fifth (and the octave)
        if b % 2 == 0:
            bass.append((t0 + 10, 4, r + 7, 76))
        else:
            bass += [(t0 + 10, 2, r + 7, 76), (t0 + 14, 2, r + 12, 70)]
        drums += [(t0, 1, 36, 96), (t0 + 10, 1, 36, 70), (t0 + 4, 1, 37, 70), (t0 + 12, 1, 37, 76)]
    return 72, len(chords), [(0, 12, lead), (1, 89, pad), (2, 33, bass), (9, 0, drums)]


# ---- b: music box --------------------------------------------------------------------------------------------
B_A = ["Abmaj9", "Abmaj9", "Fm9", "Fm9", "Dbmaj9", "Dbmaj9", "Bbm9", "Eb7sus4"]
B_A2 = ["Abmaj9", "Abmaj9", "Fm9", "Fm9", "Dbmaj9", "Dbmaj9", "Bbm9", "Eb7"]
B_B = ["Dbmaj9", "Cm7", "Bbm9", "Abmaj9", "Gbmaj7", "Fm9", "Bbm9", "Eb7sus4"]
B_TUNE = [m("0:12:C5", "12:4:Eb5"), m("0:16:Bb4"), m("0:8:Ab4", "8:8:C5"), m("0:16:G4"),
          m("0:12:F4", "12:4:Ab4"), m("0:8:C5", "8:8:Eb5"), m("0:12:Db5", "12:4:C5"), m("0:16:Bb4")]
B_TUNE2 = [m("0:12:C5", "12:4:Eb5"), m("0:8:G5", "8:8:F5"), m("0:8:Eb5", "8:8:C5"), m("0:16:Ab4"),
           m("0:12:F4", "12:4:Ab4"), m("0:8:C5", "8:8:F5"), m("0:8:Db5", "8:4:C5", "12:4:Bb4"), m("0:16:G4")]
B_TUNE3 = [m("0:8:F5", "8:8:Eb5"), m("0:16:G4"), m("0:8:Ab4", "8:8:Db5"), m("0:16:C5"),
           m("0:8:Bb4", "8:8:Db5"), m("0:12:C5", "12:4:Ab4"), m("0:16:F4"), m("0:16:Bb4")]


def version_b():
    chords = B_A + B_A2 + B_B + B_A
    tune = B_TUNE + B_TUNE2 + B_TUNE3 + B_TUNE
    arp, lead, pad, bass = [], [], [], []
    pat = (0, 1, 2, 3, 4, 3, 2, 1)                 # an 8th each: up the chord and back
    for b, c in enumerate(chords):
        t0 = 16 * b
        tones = ARP[c].split()
        for k, i in enumerate(pat):
            arp.append((t0 + 2 * k, 3, note(tones[i]), 88 if k == 0 else (74 if k % 2 else 80)))
        for s, ln, n in tune[b]:
            lead.append((t0 + s, ln - 0.5, note(n) + 12, 92))
        for n in VOICE[c].split()[:2]:             # two pad voices (the arpeggio has the rest)
            pad.append((t0, 15.5, note(n), 88))
        bass.append((t0, 15, note(ROOT_OF[c]), 96))
    return 66, len(chords), [(0, 12, arp), (1, 73, lead), (2, 89, pad), (3, 33, bass)]


# ---- c: night ------------------------------------------------------------------------------------------------
C_A = ["Fm9", "Fm9", "Dbmaj9", "Dbmaj9", "Bbm9", "Eb9", "Abmaj7", "C7sus4"]
C_A2 = ["Fm9", "Fm9", "Dbmaj9", "Dbmaj9", "Bbm9", "Eb9", "Abmaj7", "C7"]
C_B = ["Dbmaj9", "C7", "Fm9", "Eb9", "Dbmaj9", "Cm7", "Bbm9", "C7sus4"]
C_MEL = [m("0:6:C5", "6:2:Ab4", "8:8:G4"), m("4:4:Ab4", "8:4:C5", "12:4:Eb5"),
         m("0:12:F5", "12:4:Eb5"), m("0:6:C5", "6:2:Db5", "8:8:C5"),
         m("0:6:Db5", "6:2:C5", "8:8:Ab4"), m("4:4:G4", "8:4:Bb4", "12:4:Db5"),
         m("0:12:C5", "12:4:Bb4"), m("0:16:G4")]
C_MEL2 = [m("0:6:C5", "6:2:Ab4", "8:8:G4"), m("4:4:Ab4", "8:4:C5", "12:4:F5"),
          m("0:12:Ab5", "12:4:G5"), m("0:6:F5", "6:2:Eb5", "8:8:C5"),
          m("0:6:Db5", "6:2:F5", "8:8:Ab5"), m("0:8:G5", "8:4:F5", "12:4:Db5"),
          m("0:12:Eb5", "12:4:C5"), m("0:8:Bb4", "8:8:E5")]
C_MEL3 = [m("0:8:F5", "8:4:Eb5", "12:4:C5"), m("0:8:E5", "8:8:G5"),
          m("0:12:Ab5", "12:4:G5"), m("0:8:F5", "8:8:Db5"),
          m("0:8:C5", "8:4:Ab4", "12:4:F4"), m("0:8:G4", "8:8:Bb4"),
          m("0:12:Db5", "12:4:C5"), m("0:16:C5")]


def version_c():
    chords = C_A + C_A2 + C_B + C_A
    mel = C_MEL + C_MEL2 + C_MEL3 + C_MEL
    lead, pad, bass, drums = [], [], [], []
    for b, c in enumerate(chords):
        t0 = 16 * b
        for s, ln, n in mel[b]:
            lead.append((t0 + s, ln - 0.5, note(n), 94))
        for n in VOICE[c].split():
            pad.append((t0, 15.5, note(n), 86))
        r = note(ROOT_OF[c])
        bass += [(t0, 6, r, 100), (t0 + 8, 6, r + (7 if b % 2 else 12), 82)]
        drums += [(t0, 1, 36, 90), (t0 + 8, 1, 36, 64), (t0 + 4, 1, 37, 62), (t0 + 12, 1, 37, 70)]
        drums += [(t0 + s, 1, 70, 50 if s % 4 == 2 else 34) for s in (2, 6, 10, 14)]
    return 76, len(chords), [(0, 71, lead), (1, 49, pad), (2, 33, bass), (9, 0, drums)]


VERSIONS = {"a": version_a, "b": version_b, "c": version_c}


def vlq(n):
    out = [n & 0x7F]
    while n > 0x7F:
        n >>= 7
        out.insert(0, n & 0x7F | 0x80)
    return bytes(out)


def track_bytes(events):
    """events: (tick, bytes); -> MTrk chunk"""
    data, last = bytearray(), 0
    for t, ev in sorted(events, key=lambda e: (e[0], e[1][0] & 0xF0 != 0x80)):
        data += vlq(t - last) + ev
        last = t
    data += b"\x00\xFF\x2F\x00"
    return b"MTrk" + struct.pack(">I", len(data)) + data


def write(v, name=None):
    bpm, bars, tracks = VERSIONS[v]()
    tempo = round(60e6 / bpm)
    chunks = [track_bytes([(0, b"\xFF\x51\x03" + tempo.to_bytes(3, "big")), (0, b"\xFF\x58\x04\x04\x02\x18\x08"),
                           (0, b"\xFF\x06\x05Start"), (bars * 16 * 24, b"\xFF\x06\x03End")])]
    for ch, prog, notes in tracks:
        ev = [(0, bytes([0xC0 | ch, prog])), (0, bytes([0xB0 | ch, 7, 100]))]
        for s, ln, n, vel in notes:
            ev.append((round(s * 24), bytes([0x90 | ch, n, vel])))
            ev.append((round((s + ln) * 24) - 2, bytes([0x80 | ch, n, 0])))
        chunks.append(track_bytes(ev))
    out = os.path.join(OUT_DIR, f"{name or 'achievements_' + v}.mid")
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(out, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), DIV) + b"".join(chunks))
    print(f"{out}: {bars} bars, {bpm} bpm")


def main():
    for v in sys.argv[1:] or VERSIONS:
        write(v)


if __name__ == "__main__":
    main()
