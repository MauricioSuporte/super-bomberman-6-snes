#!/usr/bin/env python3
"""The achievements scene's song (an original piece, 2026-12-09): writes assets/sound/compose/achievements.mid.

    python tools/compose_ach.py          then  python tools/midi_song.py achm  (TABLE "achm": the Hudson song text)

Mood and tempo after SB6 Unity's "Achievements Menu Music.wav" (a chill loop: 83 bpm, F minor, Fm7 arpeggios
between F3 and Ab4 over a soft kick / snare), written like SB5's menu tunes: electric piano comping, a marimba
melody, a walking bass, light drums. 16 bars (A: 8, B: 8), looped whole; at most 7 notes at once (the Hudson
driver has 8 channels). Edit the lists below (or the MIDI in any sequencer) and run both commands again.
"""
import os
import struct

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets", "sound", "compose", "achievements.mid")
DIV = 96                      # ticks a beat: 24 a 16th note
BPM = 83

N = {n: i for i, n in enumerate("C Db D Eb E F Gb G Ab A Bb B".split())}


def note(s):
    """'Ab4' -> MIDI note"""
    return 12 * (int(s[-1]) + 1) + N[s[:-1]]


# chords a bar: (16th, name) ; voicings (3 notes) and bass roots
VOICE = {"Fm9": "Ab3 Eb4 G4", "Dbmaj7": "Ab3 C4 F4", "Bbm9": "Ab3 Db4 F4", "C7b9": "Bb3 Db4 E4",
         "Gm7b5": "F3 Bb3 Db4", "Cm7": "G3 Bb3 Eb4", "Ebm7": "Gb3 Bb3 Db4", "Ab7": "Gb3 C4 Eb4",
         "Fm7": "Ab3 C4 Eb4", "C7": "Bb3 E4 G4"}
ROOT_OF = {"Fm9": "F2", "Dbmaj7": "Db2", "Bbm9": "Bb1", "C7b9": "C2", "Gm7b5": "G1", "Cm7": "C2", "Ebm7": "Eb2",
           "Ab7": "Ab1", "Fm7": "F2", "C7": "C2"}
BARS = [["Fm9"], ["Dbmaj7"], ["Bbm9"], ["C7b9"], ["Fm9"], ["Dbmaj7"], ["Gm7b5", "C7b9"], ["Fm9"],
        ["Dbmaj7"], ["Cm7"], ["Bbm9"], ["Ebm7", "Ab7"], ["Dbmaj7"], ["C7"], ["Fm7"], ["Gm7b5", "C7b9"]]

# melody a bar: (16th, length in 16ths, note)
MELODY = [
    [(2, 2, "C5"), (4, 2, "Eb5"), (6, 4, "F5"), (10, 2, "Eb5"), (12, 4, "C5")],
    [(0, 3, "Ab4"), (3, 3, "C5"), (6, 2, "Db5"), (8, 2, "C5"), (10, 6, "Ab4")],
    [(0, 2, "F4"), (2, 2, "Ab4"), (4, 2, "Bb4"), (6, 4, "Db5"), (10, 2, "C5"), (12, 4, "Bb4")],
    [(0, 2, "G4"), (2, 2, "Bb4"), (4, 2, "Db5"), (6, 6, "E5")],
    [(2, 2, "C5"), (4, 2, "Eb5"), (6, 2, "F5"), (8, 2, "G5"), (10, 4, "Ab5"), (14, 2, "G5")],
    [(0, 4, "F5"), (4, 2, "Eb5"), (6, 4, "C5"), (10, 2, "Ab4"), (12, 4, "C5")],
    [(0, 4, "Bb4"), (4, 4, "Db5"), (8, 4, "E5"), (12, 4, "G5")],
    [(0, 10, "F5")],
    [(0, 4, "Ab5"), (4, 2, "F5"), (6, 2, "Eb5"), (8, 4, "C5"), (12, 4, "Db5")],
    [(0, 4, "Eb5"), (4, 2, "G5"), (6, 6, "Bb5"), (12, 4, "G5")],
    [(0, 3, "F5"), (3, 3, "Db5"), (6, 2, "Bb4"), (8, 2, "Db5"), (10, 2, "F5"), (12, 4, "Ab5")],
    [(0, 4, "Gb5"), (4, 2, "F5"), (6, 2, "Eb5"), (8, 4, "C5"), (12, 4, "Eb5")],
    [(0, 2, "F5"), (2, 2, "Ab5"), (4, 6, "C6"), (10, 2, "Bb5"), (12, 4, "Ab5")],
    [(0, 4, "G5"), (4, 4, "E5"), (8, 4, "Db5"), (12, 4, "Bb4")],
    [(0, 2, "C5"), (2, 2, "F5"), (4, 4, "Ab5"), (8, 2, "G5"), (10, 2, "F5"), (12, 4, "Eb5")],
    [(0, 4, "Db5"), (4, 4, "C5"), (8, 2, "Bb4"), (10, 2, "G4"), (12, 4, "E4")],
]
COMP1 = [(0, 5), (6, 4), (11, 5)]                     # electric piano hits, one chord a bar
COMP2 = [(0, 5), (5, 3), (8, 4), (12, 4)]             # two chords: first two hits, then the second chord
BASS1 = [(0, 3, 0), (6, 2, 0), (10, 2, 7), (14, 2, 12)]   # (16th, length, semitones over the root)
BASS2 = [(0, 3, 0), (4, 2, 7), (8, 3, 0), (12, 2, 7)]
DRUMS = [(0, 36, 100), (10, 36, 90), (4, 38, 96), (12, 38, 100),              # kick, snare
         (2, 42, 70), (6, 42, 60), (8, 42, 76), (14, 42, 64), (15, 42, 40)]   # hats (never with a kick / snare)


def tracks():
    lead, ep, bass, drums = [], [], [], []
    for b, chords in enumerate(BARS):
        t0 = 16 * b
        for s, ln, n in MELODY[b]:
            lead.append((t0 + s, ln, note(n), 100))
        if len(chords) == 1:
            hits = [(s, ln, chords[0]) for s, ln in COMP1]
            low = [(s, ln, iv, chords[0]) for s, ln, iv in BASS1]
        else:
            hits = [(s, ln, chords[k >= 2]) for k, (s, ln) in enumerate(COMP2)]
            low = [(s, ln, iv, chords[s >= 8]) for s, ln, iv in BASS2]
        for s, ln, c in hits:
            for n in VOICE[c].split():
                ep.append((t0 + s, ln, note(n), 84 if s else 96))
        for s, ln, iv, c in low:
            bass.append((t0 + s, ln, note(ROOT_OF[c]) + iv, 100))
        for s, n, v in DRUMS:
            drums.append((t0 + s, 1, n, v - (8 if b % 2 else 0)))
    return [(0, 12, lead), (1, 4, ep), (2, 32, bass), (9, 0, drums)]   # (channel, GM program, notes)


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


def main():
    tempo = round(60e6 / BPM)
    chunks = [track_bytes([(0, b"\xFF\x51\x03" + tempo.to_bytes(3, "big")), (0, b"\xFF\x58\x04\x04\x02\x18\x08"),
                           (0, b"\xFF\x06\x05Start"), (16 * 16 * 24, b"\xFF\x06\x03End")])]
    for ch, prog, notes in tracks():
        ev = [(0, bytes([0xC0 | ch, prog])), (0, bytes([0xB0 | ch, 7, 100]))]
        for s, ln, n, v in notes:
            ev.append((s * 24, bytes([0x90 | ch, n, v])))
            ev.append(((s + ln) * 24 - 2, bytes([0x80 | ch, n, 0])))
        chunks.append(track_bytes(ev))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), DIV) + b"".join(chunks))
    print(f"{OUT}: {len(BARS)} bars, {BPM} bpm")


if __name__ == "__main__":
    main()
