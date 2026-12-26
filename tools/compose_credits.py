#!/usr/bin/env python3
"""The credits' song (after 3-8; an original piece, 2026-12-21): writes assets/sound/compose/credits.mid.

    python tools/compose_credits.py      then  python tools/midi_song.py credm

In the mood of SB6 Unity's ending music ("144. TitleScreen-v1.mp3", EndingScreenController's endingMusic200AllBombers):
measured there ~131 bpm, a bright vamp of two major chords a whole tone apart (G add9 / F maj9, G mixolydian) and a
bridge that moves down in flats (Eb, Ab, Db, Gb). Its notes are not copied: a new tune on that ground, 32 bars (A A' B A'',
~59 s: the roll's length plus its last message), for the Hudson driver on the SB2 samples the stages already upload
(the achievements' instruments: flute lead $23, marimba arpeggios $0A, sine pad $22, bass $26 = sample $14, kick $0B,
rim $02; never SB2's bass $09 or the $0E "guitar"). 6 voices at most: lead, bass, arpeggio, kick, rim, one pad note.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compose_ach import note, m, track_bytes, OUT_DIR, DIV  # noqa: E402
import struct  # noqa: E402

BPM = 131
VOICE = {"G": "B3", "F": "A3", "Eb": "G3", "Ab": "C4", "Db": "F3", "Gb": "Bb3", "Cm": "Eb4", "D7sus": "C4", "C": "E4"}
ROOT = {"G": "G2", "F": "F2", "Eb": "Eb2", "Ab": "Ab1", "Db": "Db2", "Gb": "Gb1", "Cm": "C2", "D7sus": "D2", "C": "C2"}
ARP = {"G": "G3 D4 A4 B4 D5", "F": "F3 C4 G4 A4 C5", "Eb": "Eb3 Bb3 D4 G4 Bb4", "Ab": "Ab3 Eb4 G4 C5 Eb5",
       "Db": "Db4 Ab4 C5 F5 Ab5", "Gb": "Gb3 Db4 F4 Bb4 Db5", "Cm": "C4 G4 Bb4 D5 Eb5", "D7sus": "D4 A4 C5 D5 G5",
       "C": "C4 G4 D5 E5 G5"}
A = ["G", "F"] * 4
B = ["Eb", "Ab", "Db", "Gb", "Eb", "Ab", "Cm", "D7sus"]
A_MEL = [m("0:6:B4", "6:2:A4", "8:4:G4", "12:4:D5"), m("0:6:C5", "6:2:A4", "8:8:G4"),
         m("0:4:B4", "4:4:D5", "8:4:G5", "12:4:F5"), m("0:12:E5", "12:2:D5", "14:2:C5"),
         m("0:6:D5", "6:2:B4", "8:4:A4", "12:4:B4"), m("0:4:C5", "4:4:A4", "8:4:F4", "12:4:A4"),
         m("0:6:B4", "6:2:D5", "8:8:G5"), m("0:8:A5", "8:4:G5", "12:4:E5")]
A2_MEL = A_MEL[:4] + [m("0:4:D5", "4:4:G5", "8:8:A5"), m("0:6:G5", "6:2:F5", "8:8:E5"),
                      m("0:4:D5", "4:4:B4", "8:4:A4", "12:4:B4"), m("0:12:G4", "12:4:Bb4")]
B_MEL = [m("0:6:G5", "6:2:F5", "8:8:D5"), m("0:6:Eb5", "6:2:C5", "8:8:G4"),
         m("0:6:F5", "6:2:Eb5", "8:8:C5"), m("0:12:Bb4", "12:4:Db5"),
         m("0:4:G5", "4:4:Bb5", "8:8:G5"), m("0:6:Eb5", "6:2:G5", "8:8:C5"),
         m("0:8:Bb4", "8:8:D5"), m("0:8:C5", "8:4:D5", "12:4:A4")]
A3_MEL = A_MEL[:7] + [m("0:4:A4", "4:4:C5", "8:8:D5")]


def song():
    chords = A + A + B + A
    mel = A_MEL + A2_MEL + B_MEL + A3_MEL
    lead, arp, pad, bass, drums = [], [], [], [], []
    pat = (0, 1, 2, 3, 4, 3, 2, 1)                 # 8ths up the chord and back
    for b, c in enumerate(chords):
        t0 = 16 * b
        for s, ln, n in mel[b]:
            lead.append((t0 + s, ln - 0.5, note(n), 96))
        tones = ARP[c].split()
        for k, i in enumerate(pat):
            arp.append((t0 + 2 * k, 2, note(tones[i]), 90 if k % 4 == 0 else 74))
        pad.append((t0, 15.5, note(VOICE[c]), 86))
        r = note(ROOT[c])
        bass += [(t0, 5, r, 100), (t0 + 6, 2, r + 12, 80), (t0 + 8, 5, r, 92), (t0 + 14, 2, r + 7, 78)]
        drums += [(t0, 1, 36, 96), (t0 + 8, 1, 36, 80), (t0 + 10, 1, 36, 60), (t0 + 4, 1, 37, 76), (t0 + 12, 1, 37, 84)]
    return len(chords), [(0, 73, lead), (1, 12, arp), (2, 89, pad), (3, 33, bass), (9, 0, drums)]


def main():
    bars, tracks = song()
    tempo = round(60e6 / BPM)
    chunks = [track_bytes([(0, b"\xFF\x51\x03" + tempo.to_bytes(3, "big")), (0, b"\xFF\x58\x04\x04\x02\x18\x08"),
                           (0, b"\xFF\x06\x05Start"), (bars * 16 * 24, b"\xFF\x06\x03End")])]
    for ch, prog, notes in tracks:
        ev = [(0, bytes([0xC0 | ch, prog])), (0, bytes([0xB0 | ch, 7, 100]))]
        for s, ln, n, vel in notes:
            ev.append((round(s * 24), bytes([0x90 | ch, n, vel])))
            ev.append((round((s + ln) * 24) - 2, bytes([0x80 | ch, n, 0])))
        chunks.append(track_bytes(ev))
    out = os.path.join(OUT_DIR, "credits.mid")
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(out, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), DIV) + b"".join(chunks))
    print(f"{out}: {bars} bars, {BPM} bpm")


if __name__ == "__main__":
    main()
