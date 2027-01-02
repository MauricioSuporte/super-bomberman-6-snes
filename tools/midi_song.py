"""MIDI -> song text for tools/sb6/features/sb1_music.py (the format of tools/sb1_song.py's output).

    python tools/midi_song.py [w1m w2m w3m w4m w5m w6m]

`auto` songs (World 1-4 and 6) are fitted to SB1's song (fit()): the MIDI's ticks a row and time offset, per
track (per note in a drum track) the SB1 sample and transpose with the most notes in common; a note SB1 also
plays there takes SB1's exact pitch and volume, a track the sequencer moved a little gets SB1's time back, a
voice the MIDI leaves out is taken from SB1's song, and notes held longer than SB1's are cut where SB1's song
has fewer voices at once (limit_voices). World 5 (w5m) is mapped by hand (MAPS):

Each MIDI track (or drum note) is played by one of SB1's samples of the stage's sound RAM image
(assets/sound/sb1_stage_<image>.bin): MAPS names, per song, the MIDI file, the sample, the semitones between
the MIDI note and the sample's pitch, SB1's volume and ADSR. The pitch of a MIDI note is SB1's own pitch for
that note where SB1's song (`ref`) plays it (same sample, MIDI note + transpose), else the nearest one's
scaled by semitones. Times: 24 units a row (the MIDI's 16th note), `row` ms each (SB1's tempo), loop and end
from the MIDI's "Start" / "End" markers (the part before Start is the intro).
"""
import math
import os
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SOUND = os.path.join(ROOT, "assets", "sound")

# song name -> MIDI, SB1 reference song, ms a row, the instruments of SB1's song kept (srcn: ADSR1 ADSR2 GAIN),
# tracks: MIDI track index -> (srcn, transpose, vol L/R) or {drum note: (srcn, SB1 pitch, vol)}
MAPS = {
    # SB1 World 5 (1-6): "Super Bomberman - Stage 5" sequenced by Joao Buaes (khinsider level.mid); matched to
    # SB1's song note by note (assets/sound/sb1_w5_song.txt): lead = sample 01, bass = 02, the three chord
    # voices and the held note of track 6 = 07, drums = 04 (snare 38 at SB1's low pitch, 40 + 65 its high one)
    "w5m": dict(midi="SB1 midi/level.mid", ref="sb1_w5_song.txt", row=101.875,
                tracks={2: (0x01, -89, 0x26), 1: (0x02, -56, 0x26), 3: (0x07, -72, 0x22), 4: (0x07, -72, 0x22),
                        5: (0x07, -72, 0x22), 6: (0x07, -72, 0x22),
                        7: {38: (0x04, 0x0799, 0x1E), 40: (0x04, 0x0993, 0x1E), 65: None}}),
    # the other World 1 songs: fitted to SB1's (fit(): `auto`), khinsider's MIDIs of SB1's World 1-4 and 6
    "w1m": dict(midi="SB1 midi/level-1-3-.mid", ref="sb1_w1_song.txt", auto=True),
    "w2m": dict(midi="SB1 midi/level-2.mid", ref="sb1_w2_song.txt", auto=True),
    "w3m": dict(midi="SB1 midi/level-3.mid", ref="sb1_w3_song.txt", auto=True),
    "w4m": dict(midi="SB1 midi/level-4.mid", ref="sb1_w4_song.txt", auto=True),
    "w6m": dict(midi="SB1 midi/level-6.mid", ref="sb1_w6_song.txt", auto=True),
    # SB1's boss song (2-8's clown, 1-7): khinsider's boss-battle.mid fitted to SB1's (sb1_boss_song.txt, a DSP
    # log of SB1 2-8 from its song command $8A)
    "bossm": dict(midi="SB1 midi/boss-battle.mid", ref="sb1_boss_song.txt", auto=True),
    # 2-2 (w22m): the owner's stage-2.mid fitted to SB2's own song of its stage $20 (2-1; a DSP log of SB2, enemies
    # moved away so that the player lives through a whole loop), samples of assets/sound/sb2_world_map.bin. The MIDI
    # is that song note by note (its tracks 2 and 11 double 1 and 5, its drums are other instruments): `exact` writes
    # SB2's notes (sample, pitch, volumes, lengths) of the MIDI's beats and reports the ones the MIDI does not have
    "w22m": dict(midi="SB2 midi/stage-2.mid", ref="sb2_w22_song.txt", auto=True, exact=True, drums=10, gain=1.3),
    # 2-3 (w23m): the owner's stage-3.mid is SB2's own song of its stage $30 (3-1, the springs), as w22m's: 104 beats of
    # intro and the 120 beats the song loops (log cut to one life: the player died at 48 and 158 s)
    "w23m": dict(midi="SB2 midi/stage-3.mid", ref="sb2_w23_song.txt", auto=True, exact=True, drums=8, gain=1.3,
                 swap={0x12: (0x0C, 0x0BC1)}, alias={0x0E: 0x00}),     # (13 samples at most: a drum of 6 notes, a wave like 00's)
    # 2-4 (w24m): the owner's stage-4.mid is SB2's own song of its stage $40 (4-1), as w22m's (sb2_w24_song.txt: a DSP
    # log of SB2 4-1, tools/mesen/sb2_song.lua)
    "w24m": dict(midi="SB2 midi/stage-4.mid", ref="sb2_w24_song.txt", auto=True, exact=True, drums=8, gain=1.3),
    # 2-5 (w25m): the owner's stage-5.mid is SB2's own song of its stage $50 (5-1), as w22m's (sb2_w25_song.txt: a DSP
    # log of SB2 5-1 cut at the song's first note, tools/sb1_song.py --row-range 185 210 --loop 10835: the log shows too
    # little of the repeat for the search; 328 beats, the MIDI's Start / End)
    "w25m": dict(midi="SB2 midi/stage-5.mid", ref="sb2_w25_song.txt", auto=True, exact=True, drums=8, gain=1.3),
}
DRUM_NOTES = 6          # a track with at most this many different notes is fitted note by note (drums)
OFFSETS = range(-48, 49)


def read_ref(path):
    """SB1's song: ({srcn: [(row, semitones from $1000, pitch, vl, vr)]}, {"row", "loop", "end"}, inst lines)."""
    notes, meta, inst = {}, {}, {}
    for line in open(path, encoding="utf-8"):
        p = line.split("#")[0].split()
        if not p:
            continue
        if p[0] in ("row", "loop", "end"):
            meta[p[0]] = float(p[1])
        elif p[0] == "inst":
            inst[int(p[1], 16)] = " ".join(p)
        elif p[0].lstrip("-").isdigit():
            pitch = int(p[3], 16)
            notes.setdefault(int(p[2], 16), []).append(
                (int(p[0]) / 24, 12 * math.log2(pitch / 0x1000), pitch, int(p[4], 16), int(p[5], 16)))
    return notes, meta, inst


def fit(m):
    """Fits the MIDI to SB1's song: the MIDI ticks a row (a 32nd, 16th or 8th note), one time offset, and per
    track (per note in a drum track) SB1's sample and transpose with the most notes in common (same row, same
    pitch); a note SB1 also plays there takes SB1's pitch and volume, the others the track's transpose and the
    sample's usual volume. -> (notes [(unit, length, srcn, pitch, vl, vr)], loop unit, end unit, inst lines)."""
    div, tracks, markers = read_midi(os.path.join(ROOT, "assets", m["midi"]))
    ref, meta, inst = read_ref(os.path.join(SOUND, m["ref"]))
    at = {s: {} for s in ref}
    for s, l in ref.items():
        for r, x, pitch, vl, vr in l:
            at[s].setdefault(round(r), []).append((x, pitch, vl, vr))

    def score(ml, s, off):
        cnt = {}
        for r, n in ml:
            for x, *_ in at[s].get(round(r) + off, ()):
                k = round(x - n)
                cnt[k] = cnt.get(k, 0) + 1
        return max(((c, k) for k, c in cnt.items()), default=(0, 0))

    def groups(tpr):
        for k, ns in enumerate(tracks):
            if not ns:
                continue
            keys = sorted({n for _, n, _ in ns})
            if len(keys) <= DRUM_NOTES:
                for n in keys:
                    yield (k, n), [x for x in ns if x[1] == n]
            else:
                yield (k, None), ns

    best = None
    for tpr in (div // 8, div // 4, div // 2):
        for off in OFFSETS:
            tot = sum(max(score([(t / tpr, n) for t, n, _ in g], s, off)[0] for s in ref)
                      for _, g in groups(tpr))
            if best is None or tot > best[0]:
                best = (tot, tpr, off)
    _, tpr, off0 = best
    notes, report, pairs = [], [], []
    chosen = []
    for key, g in groups(tpr):
        ml = [(t / tpr, n) for t, n, _ in g]
        # a track the sequencer moved a little (SB1 World 2's second voice: 2 rows late) keeps SB1's time
        (c, tr), s, off = max(((score(ml, s, o), s, o) for s in ref for o in range(off0 - 4, off0 + 5)),
                              key=lambda x: (x[0][0] - (x[2] != off0) * len(ml) // 4, x[2] == off0))
        chosen.append((key, g, ml, c, tr, s, off))
        pairs.append((s, tr))
    for key, g, ml, c, tr, s, off in chosen:
        vol = max(set((vl, vr) for *_, vl, vr in ref[s]), key=[(vl, vr) for *_, vl, vr in ref[s]].count)
        report.append(f"track {key[0]}{'' if key[1] is None else f' note {key[1]}'}: sample {s:02X} "
                      f"{tr:+d}{'' if off == off0 else f' (moved {off - off0:+d} rows)'}, {c}/{len(g)} notes as SB1's")
        drum_pitch = None
        if key[1] is not None:          # a drum: SB1's pitch it matched most
            hits = [p for r, n in ml for x, p, *_ in at[s].get(round(r) + off, ()) if round(x - n) == tr]
            drum_pitch = max(set(hits), key=hits.count) if hits else pitch_for(s, key[1] + tr, ref_pitches(ref))
        for t, n, d in g:
            r = t / tpr + off
            same = [x for x in at[s].get(round(r), ()) if round(x[0] - n) == tr]
            if not same and key[1] is None:     # SB1 plays this note there with another sample of the song
                for s2, tr2 in pairs:
                    same = [x for x in at[s2].get(round(r), ()) if round(x[0] - n) == tr2]
                    if same:
                        break
            else:
                s2 = s
            if same:
                _, pitch, vl, vr = same[0]
                notes.append((round(r * 24), max(1, round(d * 24 / tpr)), s2, pitch, vl, vr))
                continue
            else:
                pitch = drum_pitch or pitch_for(s, n + tr, ref_pitches(ref))
                vl, vr = vol
            notes.append((round(r * 24), max(1, round(d * 24 / tpr)), s, pitch, vl, vr))
    if "Start" in markers and "End" in markers:
        loop, end = (round((markers[x] / tpr + off0) * 24) for x in ("Start", "End"))
    else:
        loop, end = int(meta["loop"]), int(meta["end"])
    notes = [n for n in notes if n[0] < end]
    # a voice of SB1's song the MIDI leaves out (World 1's sample 00, 4's and 6's 01: under a fifth of its
    # notes in the MIDI): SB1's own notes, as tools/sb1_song.py logged them
    have = {}
    for t, d, s, pitch, *_ in notes:
        have.setdefault(s, set()).add((t, pitch))
    lengths = sb1_lengths(os.path.join(SOUND, m["ref"]))
    for s, l in ref.items():
        mine = [x for x in l if x[0] * 24 < end]
        hit = sum(1 for r, x, pitch, *_ in mine if (round(r * 24), pitch) in have.get(s, ()))
        if mine and hit < len(mine) / 5:
            notes += [(round(r * 24), lengths[(round(r * 24), s, pitch)], s, pitch, vl, vr)
                      for r, x, pitch, vl, vr in mine]
            report.append(f"sample {s:02X}: SB1's {len(mine)} notes (not in the MIDI)")
    if m.get("exact"):
        # the MIDI's melodic notes (within a 32nd) that SB2 plays, over the part of the MIDI the song loops
        mine = {}
        for k, ns in enumerate(tracks):
            for t, n, _ in ns if k != m["drums"] else ():
                r = round(t / tpr) + off0
                if r * 24 < end:
                    mine[(k, r, n)] = any(round(x - n) == tr for (s, tr) in pairs
                                          for e in (-1, 0, 1) for x, *_ in at[s].get(r + e, ()))
        print(f"{m['midi']}: {sum(mine.values())} of {len(mine)} melodic notes are the reference's")
        # (SB2 releases a note a tick or two before the next: up to the quarter row, one event in Hudson's track)
        return [(round(r * 24), -(-lengths[(round(r * 24), s, p)] // 6) * 6, s, p, vl, vr) for s, l in ref.items()
                for r, _, p, vl, vr in l if round(r * 24) < end], loop, end, meta["row"], inst
    notes = limit_voices(notes, os.path.join(SOUND, m["ref"]))
    print(f"{m['midi']}: {tpr} ticks a row, offset {off0} rows; " + "; ".join(report))
    return notes, loop, end, meta["row"], inst


DRUM_SAMPLES = (3, 4, 5)        # one line in sb1_music (DRUMS)


def _poly(ns):
    ev = sorted([(t, 1) for t, d in ns] + [(t + d, -1) for t, d in ns])
    cur = top = 0
    for _, e in ev:
        cur += e
        top = max(top, cur)
    return top


def limit_voices(notes, ref_path):
    """MIDI notes held longer than SB1's overlap more: per sample (SB1's drums together) at most as many at
    once as SB1's song has; a note that would be one too many cuts the one ending first."""
    group = lambda s: -1 if s in DRUM_SAMPLES else s
    cap = {}
    for (t, s, pitch), d in sb1_lengths(ref_path).items():
        cap.setdefault(group(s), []).append((t, d))
    cap = {g: _poly(ns) for g, ns in cap.items()}
    out, active = [], {}
    for n in sorted(notes, key=lambda n: (n[0], -n[3])):
        g = group(n[2])
        act = [x for x in active.get(g, []) if out[x] and out[x][0] + out[x][1] > n[0]]
        if len(act) >= cap.get(g, 1) and all(out[x][0] == n[0] for x in act):
            out.append(None)            # as many starting together already (SB1 World 6's layered snares)
            continue
        while len(act) >= cap.get(g, 1):
            i = min((x for x in act if out[x][0] < n[0]), key=lambda x: out[x][0] + out[x][1])
            out[i] = (out[i][0], max(1, n[0] - out[i][0])) + out[i][2:]
            act.remove(i)
        out.append(n)
        active[g] = act + [len(out) - 1]
    return [n for n in out if n]


def sb1_lengths(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        p = line.split("#")[0].split()
        if p and p[0].lstrip("-").isdigit():
            out[(int(p[0]), int(p[2], 16), int(p[3], 16))] = int(p[1])
    return out


def ref_pitches(ref):
    return {s: {p for _, _, p, _, _ in l} for s, l in ref.items()}


def _vlq(d, i):
    v = 0
    while True:
        b = d[i]
        i += 1
        v = v << 7 | b & 0x7F
        if not b & 0x80:
            return v, i


def read_midi(path):
    """-> (ticks a quarter, [[(start, note, length)] per track], {marker: tick})."""
    d = open(path, "rb").read()
    div = struct.unpack(">H", d[12:14])[0]
    i, tracks, markers = 14, [], {}
    while i < len(d):
        ln = struct.unpack(">I", d[i + 4:i + 8])[0]
        i += 8
        end, t, run, on, notes = i + ln, 0, 0, {}, []
        while i < end:
            dt, i = _vlq(d, i)
            t += dt
            st = d[i]
            if st == 0xFF:
                n, j = _vlq(d, i + 2)
                if d[i + 1] == 6:
                    markers[d[j:j + n].decode("latin-1")] = t
                i = j + n
                continue
            if st in (0xF0, 0xF7):
                n, j = _vlq(d, i + 1)
                i = j + n
                continue
            if st & 0x80:
                run = st
                i += 1
            ty, ch = run & 0xF0, run & 15
            if ty in (0xC0, 0xD0):
                i += 1
                continue
            a, b = d[i], d[i + 1]
            i += 2
            if ty == 0x90 and b:
                on[(ch, a)] = t
            elif ty in (0x80, 0x90) and (ch, a) in on:
                s = on.pop((ch, a))
                notes.append((s, a, t - s))
        tracks.append(sorted(notes))
        i = end
    return div, tracks, markers


def midi_programs(path):
    """[[(tick, program)] per track] (program changes, in order)."""
    d, i, out = open(path, "rb").read(), 14, []
    while i < len(d):
        ln = struct.unpack(">I", d[i + 4:i + 8])[0]
        i += 8
        end, t, run, pr = i + ln, 0, 0, []
        while i < end:
            dt, i = _vlq(d, i)
            t += dt
            st = d[i]
            if st == 0xFF:
                n, j = _vlq(d, i + 2)
                i = j + n
                continue
            if st in (0xF0, 0xF7):
                n, j = _vlq(d, i + 1)
                i = j + n
                continue
            if st & 0x80:
                run = st
                i += 1
            if run & 0xF0 in (0xC0, 0xD0):
                if run & 0xF0 == 0xC0:
                    pr.append((t, d[i]))
                i += 1
                continue
            i += 2
        out.append(pr)
        i = end
    return out


def program_at(progs, t):
    """The program a track plays a note starting at tick t with (a change a tick or two late still counts)."""
    p = progs[0][1] if progs else 0
    for at, v in progs:
        if at <= t + 2:
            p = v
    return p


def ref_song(path):
    inst, pitches = {}, {}
    for line in open(path, encoding="utf-8"):
        p = line.split("#")[0].split()
        if not p:
            continue
        if p[0] == "inst":
            inst[int(p[1], 16)] = line.split("#")[0].strip()
        elif p[0].lstrip("-").isdigit():
            pitches.setdefault(int(p[2], 16), set()).add(int(p[3], 16))
    return inst, pitches


def pitch_for(srcn, note, pitches):
    """SB1's pitch for semitone `note` of sample srcn: its pitches are numbered round(semitones from $1000 - c),
    c = their common detune (SB1 tunes each sample a fraction of a semitone off)."""
    xs = {p: 12 * math.log2(p / 0x1000) for p in pitches[srcn]}
    c = math.atan2(sum(math.sin(2 * math.pi * x) for x in xs.values()),
                   sum(math.cos(2 * math.pi * x) for x in xs.values())) / (2 * math.pi)
    known = {round(x - c): p for p, x in xs.items()}
    best = min(known, key=lambda k: abs(k - note))
    return round(known[best] * 2 ** ((note - best) / 12))


# 2-1 (w21m): the owner's stage-1.mid, no reference song: its instruments were fitted to SB6 Unity's Stage_2-1Loop.wav
# (spectrograms of every track with every sample of assets/sound/sb2_world_map.bin, whose directory $5800 entries 2-$0D
# the world map's driver already keeps in the ROM; NNLS gains a side). Beats 0-4 = the intro (Unity's Intro.wav), 4-180
# the loop (44 bars; the MIDI plays it twice). track: (entry, samples a period at pitch $1000 or None = drum,
# transpose / drum pitch, gain L, gain R). Entries over $1F = the same sample with another ADSR.
TABLE = {
    "w21m": dict(
        midi="SB2 midi/stage-1.mid", row=4335412 / 44100 / 176 / 4 * 1000, level=0x148, beats=(0, 4, 180),
        inst={0x0E: (0xFF, 0xE0), 0x21: (0xFF, 0xF2, 0x0E), 0x05: (0xFF, 0xEC), 0x0A: (0xFF, 0xF6),
              0x06: (0xFF, 0xF2), 0x15: (0xFF, 0xF4), 0x09: (0xFF, 0xE0), 0x0B: (0xFF, 0xE0), 0x02: (0xFF, 0xE0),
              0x16: (0xFF, 0xF2), 0x1B: (0xFF, 0xF8)}, release=0xBA,
        # highest priority first (8 voices: a note that finds none free is left out)
        tracks=[(9, 0x09, 191.2, 0, .086, .081), ((10, 40), 0x02, None, 1.018, .119, .123),
                ((10, 27), 0x0B, None, .36, .103, .094), (3, 0x05, 48, 0, .075, .078), (5, 0x0A, 48.4, 0, .026, .095),
                (8, 0x15, 48, 0, .032, .107), (6, 0x06, 64, -18, .122, .121), (7, 0x06, 64, -8, .076, .147),
                (11, 0x16, 48, 0, .082, .014), (4, 0x21, 48, 0, .040, .021), (1, 0x0E, 48, 0, .045, .022),
                (2, 0x0E, 48, 0, .049, .012), ((10, 42), 0x02, None, 2.42, .160, .048), (13, 0x1B, 48, 0, .054, .009),
                (12, 0x21, 48, 0, .026, .024)]),
}
# (UNUSED since 2026-12-13: 2-6 / 2-7 play SB2's own sequences, sb1_music.SB2_NATIVE; these two use the bass $09 the owner forbids)
# 2-6 (w26m, boss.mid: SB2's "Boss", the Dastardly Bombers' duels) and 2-7 (w27m, boss-machine.mid: "Boss Machine"),
# khinsider's MIDIs by Joao Buaes: no reference song, mapped by
# instrument as w21m's entries play the same General MIDI programs there: 37 / 38 bass -> $09, 57 brass and 81 saw
# lead -> $05, 16 organ -> $0E, 5 electric piano -> $21, 12 marimba -> $0A, 55 orchestra hit -> $06, 69 English horn
# (the lead) -> $16; drums: 38 snare -> $02, 35 kick -> $0B, hats (42 / 44 / 46) and the splash 55 -> $02 high, 28
# and the toms (45 / 47 / 48) -> $0B higher. A key (track, None, programs) takes the notes the track plays with them.
_BASS, _LEAD, _BRASS, _ORGAN, _EP, _MAR, _HIT = (0x09, 191.2, 0), (0x16, 48, 0), (0x05, 48, 0), (0x0E, 48, 0), \
    (0x21, 48, 0), (0x0A, 48.4, 0), (0x06, 64, -12)


def _boss_tracks(drums, kit, lines):
    """lines: (track, programs, (entry, period, transpose), gain L, gain R), highest priority first."""
    out = [((t, None, p), e, per, tr, gl, gr) for t, p, (e, per, tr), gl, gr in lines[:2]]
    out += [((drums, n), e, None, pitch, g, g) for n, e, pitch, g in kit]
    out += [((t, None, p), e, per, tr, gl, gr) for t, p, (e, per, tr), gl, gr in lines[2:]]
    return out


# 2-6 (v5 of 2026-12-06, the owner's pick of five A/B versions; method: tools/music_fit.py, docs/MUSIC_FIT.md). Unity's
# Stage_2-6.wav is an SNES rip of SB2's "Boss" (16 kHz cutoff; loop 68.97 s = 168 beats): rows of 68.97 / 168 / 4 s, written
# 1.3 % shorter (101.554 ms: tempo 147) because the driver plays ~1 % slower than its nominal tempo in game (measured: within
# 0.2 % of Unity's). Samples searched per instrument group against Unity (NNLS over a log-band spectrogram): lead $04 (was
# $16), organ $18 (was $0E, still an octave lower), bass $09 (+3 dB after the fit: 110-200 Hz were 4.5 dB under Unity);
# brass $05, electric piano $21, marimba $0A, hits $06 kept. L / R gains = NNLS fit (clamped to x0.4..x2.5, loudness kept):
# hats louder, lead and organ quieter than before. Spectral distance to Unity 7.2 -> 4.8 dB, envelope correlation 0.07 -> 0.72.
# (Before: bass on the saw $05, entry $22: $09 had sounded dull next to Unity; in the v5 fit $09 wins with the louder mix.)
_BOSS_INST = {0x02: (0xFF, 0xE0), 0x0B: (0xFF, 0xE0), 0x16: (0xFF, 0xF2), 0x05: (0xFF, 0xEC), 0x0E: (0xFF, 0xE0),
              0x21: (0xFF, 0xF2, 0x0E), 0x0A: (0xFF, 0xF6), 0x06: (0xFF, 0xF2)}
_BASS26, _LEAD26, _ORGAN26, _HIT26 = (0x09, 191.2, 0), (0x04, 48, 0), (0x18, 48, -12), (0x06, 64, 0)
TABLE["w26m"] = dict(
    midi="SB2 midi/boss.mid", row=101.554, level=0x148, beats=(0, 4, 172),
    inst={**_BOSS_INST, 0x09: (0xFF, 0xE0), 0x04: (0xFF, 0xF2), 0x18: (0xFF, 0xE0)}, release=0xBA,
    tracks=[((1, None, (37, 38)), *_BASS26, .1438, .1485), ((2, None, 69), *_LEAD26, .0696, .0319),
            ((8, 38), 0x02, None, 1.018, .0659, .064), ((8, 35), 0x0B, None, .36, .0927, .0969),
            ((8, 46), 0x02, None, 2.42, .1122, .1585), ((8, 44), 0x02, None, 2.6, .0181, .0962),
            ((8, 42), 0x02, None, 2.42, .0954, .0844), ((8, 28), 0x0B, None, .5, .0869, .0396),
            ((3, None, 57), *_BRASS, .0578, .054), ((5, None, (57, 69)), *_BRASS, .041, .0563),
            ((4, None, 57), *_BRASS, .0522, .053), ((6, None, (69, 55)), *_LEAD26, .0574, .0919),
            ((7, None, 55), *_HIT26, .0671, .0956), ((3, None, 16), *_ORGAN26, .0218, .0165),
            ((4, None, 16), *_ORGAN26, .0263, .0169), ((5, None, 16), *_ORGAN26, .0349, .0199),
            ((6, None, 16), *_ORGAN26, .0109, .0145), ((4, None, 5), *_EP, .0145, .024), ((5, None, 5), *_EP, .0145, .0145),
            ((6, None, 12), *_MAR, .0109, .0493), ((5, None, 12), *_MAR, .0554, .0638), ((5, None, 55), *_HIT26, .122, .0743),
            ((1, None, 69), *_LEAD26, .0815, .0448)])
# 2-7's treble was too loud (the owner's call) next to SB6 Unity's Stage_2-7.wav (aligned, music-only renders, 0-30 s):
# 1-2 kHz +3.3 dB, 2-4 kHz +3.7 dB over Unity's share; its organ arpeggios (program 16, notes 64-102, sample $0E) made
# half of 1-4 kHz: an octave lower as 2-6's and 9 dB quieter, the electric piano (same sample) too, the brass / saw
# lead ($05) 4 dB, the snare 2.4 dB, hats / splash 5 dB -> 1-2 kHz +0.6, 2-4 kHz -0.3 (above 5 kHz the renderer's
# cubic interpolation, brighter than the S-DSP's Gaussian one, keeps no reference)
# Its organ (program 16, ~2000 notes of 1/3 beat, notes 64-102, every part of the song) sounded like a laser next to
# Unity's pipe organ (the owner's call): sample $0E (a loop with a strong 2nd harmonic, 0.82, and another wave before
# it) with an instant attack zapped on each note. Now $08 (the same SB2 set: a hollow wave, odd harmonics 1 / 0.25 /
# 0.10, a stopped pipe's) with a 24 ms attack (ADSR A = $B: a pipe's speech), an octave lower as before.
_ORGAN27 = (0x08, 48, -12)
TABLE["w27m"] = dict(
    midi="SB2 midi/boss-machine.mid", row=352941 / 4000, level=0x148, beats=(0, 0, 232),
    inst={0x09: (0xFF, 0xE0), 0x08: (0xFB, 0xE0), **_BOSS_INST},
    release=0xBA,
    tracks=_boss_tracks(8, [(38, 0x02, 1.018, .090), (35, 0x0B, .36, .103), (28, 0x0B, .5, .080), (55, 0x02, 2.0, .033),
                            (47, 0x0B, .6, .070), (48, 0x0B, .7, .070), (42, 0x02, 2.42, .033), (45, 0x0B, .55, .070)],
                        [(1, (37, 38), _BASS, .095, .090), (2, 69, _LEAD, .060, .070),
                         (3, (57, 81), _BRASS, .035, .029), (4, 81, _BRASS, .029, .035), (5, 57, _BRASS, .032, .026),
                         (6, 69, _LEAD, .045, .050), (7, 55, _HIT, .090, .090), (3, 69, _LEAD, .040, .040),
                         (4, (69, 57), _BRASS, .026, .026), (4, 5, _EP, .014, .014), (6, 5, _EP, .014, .014),
                         (7, 5, _EP, .014, .014), (5, 16, _ORGAN27, .014, .011), (6, 16, _ORGAN27, .011, .014),
                         (7, 16, _ORGAN27, .013, .013), (5, 12, _MAR, .030, .050), (6, 12, _MAR, .050, .030),
                         (7, 12, _MAR, .040, .040)]))

# World 3 (features/world3.py): the owner's MIDIs (assets/SB6 midi, SB6 Unity's songs), mapped by instrument as w26m /
# w27m on the SB2 samples the stages already upload. 3-1 (w31m, stage-1-swamp-attack.mid, 108 bpm): its Start / End
# markers (32 beats of intro, 128 looped); program 80 (the low square bass, notes 21-43) -> SB2's bass $09 an octave up,
# 105 banjo -> marimba $0A, 79 ocarina -> the sine lead $16; drums (channel 10): 35 kick / 41 tom -> $0B, 51 ride, the
# congas 62 / 63, timbale 65, claves 75 -> $02 (high), tambourine 54, guiros 73 / 74 -> noise $07.
# The World 3 Hall (w3hm, level-warp-screen.mid, 121 bpm, 288 beats looped whole): 73 flute -> $16, 38 synth bass ->
# $09, 80 square arpeggios -> brass / saw $05 (quiet), 54 synth voice (the lead's echo) -> the slow sine pad (entry $22).
_W3_INST = {**_BOSS_INST, 0x07: (0xFF, 0xE0), 0x22: (0xF5, 0xE0, 0x16), 0x26: (0xFD, 0xE0, 0x14)}
# (World 3: never SB2's bass $09, the owner's forbidden "quau": bass = $14 through entry $26, as the achievements')
_PAD3 = (0x22, 48, 0)
TABLE["w31m"] = dict(
    midi="SB6 midi/stage-1-swamp-attack.mid", row=60000 / 108 / 4 * 0.987, level=0x148, beats=(0, 32, 160),
    inst=_W3_INST, release=0xBA,
    tracks=[((6, None, 79), *_LEAD, .060, .060), ((1, None, 80), 0x26, 48, 12, .030, .030),
            ((7, 35), 0x0B, None, .36, .100, .100), ((7, 41), 0x0B, None, .5, .070, .060),
            ((5, None, 79), *_LEAD, .040, .050), ((2, None, 105), *_MAR, .090, .110),
            ((4, None, 79), *_LEAD, .050, .040), ((4, None, 105), *_MAR, .070, .090),
            ((7, 62), 0x02, None, 1.6, .045, .030), ((7, 63), 0x02, None, 1.4, .030, .045),
            ((7, 65), 0x02, None, 1.9, .035, .035), ((7, 75), 0x02, None, 2.6, .025, .025),
            ((7, 54), 0x07, None, 1.0, .025, .025)])
# (its banjo chords of tracks 3 / 5, the ride 51 and the guiros 73 / 74 left out: 8 channels at most)
TABLE["w3hm"] = dict(
    midi="SB6 midi/level-warp-screen.mid", row=60000 / 121 / 4 * 0.987, level=0x148, beats=(0, 0, 288),
    inst=_W3_INST, release=0xBA,
    tracks=[(2, *_LEAD, .060, .060), (3, 0x26, 48, 0, .030, .030), (5, *_BRASS, .030, .030),
            (7, *_PAD3, .020, .026)])
# (its tracks 4, 6 and 8 are echoes of 3, 5 and 7 an eighth / 3/4 beat later: left out, one channel each saved)

# 3-2 (w32m, stage-2-firestorm.mid: SB3's "Firestorm"; its Start / End markers: 8 beats of intro, 96 looped): SB6 Unity's
# Stage_3-2Room3.wav is that song ripped from SB3 (16 kHz cutoff; loop 43.76 s -> 113.96 ms a row, written 1.3 % shorter): fitted
# to it as 2-6's (docs/MUSIC_FIT.md; $09 and $0E left out of the search): bass 38 -> saw $05 (entry $25), leads 84 / 80 -> $04,
# 79 ocarina -> $1B an octave lower, drums $0B / $02 (after a recording in the game: hats -4.5 dB, snare -1.7 dB, bass +1.8 dB)
_B32, _L32, _O32 = (0x25, 48, 0), (0x04, 48, 0), (0x1B, 48, -12)
TABLE["w32m"] = dict(
    midi="SB6 midi/stage-2-firestorm.mid", row=112.48, level=0x148, beats=(0, 8, 104),
    inst={0x25: (0xFD, 0xE0, 0x05), 0x04: (0xFF, 0xF2), 0x1B: (0xFF, 0xF2), 0x02: (0xFF, 0xE0), 0x0B: (0xFF, 0xE0)}, release=0xBA,
    tracks=[((1, None, 38), *_B32, .086, .084), ((2, None, (84, 80)), *_L32, .0240, .0210),
            ((7, 35), 0x0B, None, .36, .060, .058), ((7, 38), 0x02, None, 1.018, .072, .081),
            ((7, 40), 0x02, None, 1.2, .063, .073), ((7, 41), 0x0B, None, .5, .0795, .0753),
            ((7, 44), 0x02, None, 2.6, .031, .039), ((7, 42), 0x02, None, 2.42, .041, .043),
            ((4, None, (84, 80)), *_L32, .0215, .0205), ((4, None, 79), *_O32, .0438, .0477),
            ((3, None, (84, 80)), *_L32, .0235, .0210), ((5, None, (84, 80)), *_L32, .0245, .0205),
            ((5, None, 79), *_O32, .0433, .044), ((7, 43), 0x0B, None, .55, .0402, .0462),
            ((7, 65), 0x02, None, 1.9, .055, .050), ((6, None, 79), *_O32, .0502, .0471)])

# The achievements scene (mode $0B, achm): original pieces (tools/compose_ach.py -> assets/sound/compose/
# achievements_<v>.mid), calm loops of 32 bars in the mood of SB6 Unity's "Achievements Menu Music.wav", on the SB2
# samples the stages already upload (each row written 1.3 % shorter, as 2-6's). The first piece's electric piano
# (sample $0E: a loop with a strong 2nd harmonic, "a guitar") tired the owner: soft timbres only, slow attacks.
#   marimba $0A; sine $16 (pad, attack ~380 ms: entry $22); sine + 3rd $14 (flute, ~64 ms: $23); odd harmonics $13
#   (clarinet, $24); $05 (saw-like, ~380 ms, quiet: strings, $25); bass = $14 again (~10 ms: $26); kick $0B, rim $02
#   (higher), shaker $07. Not SB2's bass $09: each of its notes opens bright and closes in ~0.25 s (spectral centroid
#   2.3 kHz -> 200 Hz), the "quau" the owner heard in every version.
_ACH_INST = {0x0A: (0xFF, 0xF6), 0x22: (0xF5, 0xE0, 0x16), 0x23: (0xF9, 0xE0, 0x14), 0x24: (0xF9, 0xE0, 0x13),
             0x25: (0xF5, 0xE0, 0x05), 0x26: (0xFD, 0xE0, 0x14), 0x0B: (0xFF, 0xE0), 0x02: (0xFF, 0xE0), 0x07: (0xFF, 0xE0)}
_ach_row = lambda bpm: 60000 / bpm / 4 * 0.987
TABLE["ach_a"] = dict(          # lo-fi: 72 bpm, F minor; track 1 marimba, 2 pad, 3 bass, 4 kick / rim
    midi="sound/compose/achievements_a.mid", row=_ach_row(72), level=0x148, beats=(0, 0, 128), inst=_ACH_INST,
    release=0xB6,
    tracks=[(1, 0x0A, 48.4, 0, .34, .30), (3, 0x26, 48, 0, .028, .028), ((4, 36), 0x0B, None, .36, .09, .09),
            (2, 0x22, 48, 0, .011, .010), ((4, 37), 0x02, None, 1.36, .040, .034)])
TABLE["ach_b"] = dict(          # music box: 66 bpm, Ab major; track 1 marimba arpeggios, 2 flute, 3 pad, 4 bass
    midi="sound/compose/achievements_b.mid", row=_ach_row(66), level=0x148, beats=(0, 0, 128), inst=_ACH_INST,
    release=0xB6,
    tracks=[(2, 0x23, 48, 0, .019, .023), (4, 0x26, 48, 0, .021, .021), (1, 0x0A, 48.4, 0, .17, .134),
            (3, 0x22, 48, 0, .013, .013)])
TABLE["ach_c"] = dict(          # night: 76 bpm, F minor; track 1 clarinet, 2 strings, 3 bass, 4 kick / rim / shaker
    midi="sound/compose/achievements_c.mid", row=_ach_row(76), level=0x148, beats=(0, 0, 128), inst=_ACH_INST,
    release=0xB6,
    tracks=[(1, 0x24, 48, 0, .025, .022), (3, 0x26, 48, 0, .027, .027), ((4, 36), 0x0B, None, .36, .09, .09),
            (2, 0x25, 48, 0, .013, .013), ((4, 37), 0x02, None, 1.36, .065, .054), ((4, 70), 0x07, None, 1.0, .028, .039)])
# The world map's ZONE3 (World 3, SB6 Unity's WorldMap World3): the owner's planet-select.mid, played as Unity's
# "Select 1" (the owner's reference MP3: 92.6 bpm by onsets, not the MIDI's 95; a 128-beat loop of 82.9 s; same key).
# Its tracks 2-5 change program every 32 beats: chords on the new-age pad (88) for 32 beats, then the tune for 32 (2 / 3
# calliope lead 83 in thirds, 4 charang 84 an octave over them, 5 clavinet 7 under them); the first version played the
# tune on the slow sine pad too, quiet and smeared (the owner: "bem errada"). Now: pads (88) -> sine pad ($22), tune
# (83) -> odd harmonics ($24, the calliope's square), 84 -> flute ($23), clavinet -> marimba ($0A), track 6 calliope
# (82) -> $24, bass 38 -> $14 bass ($26); drums 35 kick, 41 tom -> rim, 73 guiro -> shaker. No SB2 bass $09, no $0E / $21.
# A: those timbres with the gains fitted to the MP3 (music_fit fit, NNLS: 48.7 k -> 43.4 k); B: the sample search's picks
# (music_fit search: tune and pads on SB2's lead $04, the charang on $1B an octave down; 39.4 k), the bass kept on $26.
_MAP3 = dict(midi="SB6 midi/planet-select.mid", row=60000 / 92.6 / 4 * 0.987, level=0x148, beats=(0, 0, 128),
             release=0xB6)
TABLE["w3map_a"] = dict(_MAP3, inst={**_ACH_INST, 0x24: (0xFD, 0xE0, 0x13)},
    tracks=[((2, None, 83), 0x24, 48, 0, .0118, .0118), (1, 0x26, 48, 12, .0125, .0124),
            ((8, 35), 0x0B, None, .36, .1475, .1403), ((3, None, 83), 0x24, 48, 0, .0142, .0143),
            ((4, None, 84), 0x23, 48, 0, .019, .0185), ((5, None, 7), 0x0A, 48.4, 0, .1064, .1133),
            ((6, None, 82), 0x24, 48, 0, .0187, .0141),
            ((2, None, 88), 0x22, 48, 0, .0166, .0121), ((3, None, 88), 0x22, 48, 0, .0104, .0078),
            ((4, None, 88), 0x22, 48, 0, .0111, .0095), ((8, 41), 0x02, None, 1.36, .0675, .0528),
            ((8, 73), 0x07, None, 1.0, .0518, .0526), ((5, None, 88), 0x22, 48, 0, .0196, .0169)])
TABLE["w3map_b"] = dict(_MAP3, inst={**_ACH_INST, 0x04: (0xFF, 0xF2), 0x1B: (0xFF, 0xE0)},
    tracks=[((2, None, 83), 0x04, 48, 0, .0281, .0265), (1, 0x26, 48, 12, .026, .026),
            ((8, 35), 0x0B, None, .36, .0693, .0683), ((3, None, 83), 0x04, 48, 0, .0385, .0331),
            ((4, None, 84), 0x1B, 48, -12, .0189, .010), ((5, None, 7), 0x0A, 48.4, 0, .0626, .0689),
            ((6, None, 82), 0x04, 48, 0, .0133, .0097),
            ((2, None, 88), 0x04, 48, -12, .0233, .0168), ((3, None, 88), 0x04, 48, -12, .0211, .0193),
            ((4, None, 88), 0x04, 48, -12, .0253, .0263), ((8, 41), 0x02, None, 1.36, .0377, .0257),
            ((8, 73), 0x07, None, 1.0, .0273, .0266), ((5, None, 88), 0x04, 48, -12, .0304, .0300)])
MAP3_VERSION = "a"              # the one in the ROM (the owner picks by ear)
TABLE["w3mapm"] = TABLE["w3map_" + MAP3_VERSION]
ACH_VERSION = "b"               # the one in the ROM (the owner picks by ear)
TABLE["achm"] = TABLE["ach_" + ACH_VERSION]
# The credits after 3-8 (mode 7, credm): an original piece in the mood of SB6 Unity's ending music (tools/compose_credits.py:
# 131 bpm, G mixolydian vamp, a bridge in flats); track 1 flute lead, 2 marimba arpeggios, 3 pad, 4 bass, 5 kick / rim
TABLE["credm"] = dict(
    midi="sound/compose/credits.mid", row=_ach_row(131), level=0x148, beats=(0, 0, 128), inst=_ACH_INST, release=0xB6,
    tracks=[(1, 0x23, 48, 0, .024, .021), (4, 0x26, 48, 0, .026, .026), (2, 0x0A, 48.4, 0, .19, .15),
            ((5, 36), 0x0B, None, .36, .10, .10), ((5, 37), 0x02, None, 1.36, .055, .046), (3, 0x22, 48, 0, .012, .012)])


# The menus' songs (tools/compose_menus.py: original pieces in the mood of SB6 Unity's save file / Battle menu music, which
# they replace: 2026-12-30). Tracks: 1 lead, 2 echo / harmony, 3 bass, 4-5 comping, 6 kick / snare / hat. Leads: odd
# harmonics $13 ($24, ~10 ms attack: $27), saw-like $05 ($28), SB2's lead $04 ($04); flute $14 ($29); gains balanced by the voices' own loudness.
_MENU_INST = {**_ACH_INST, 0x27: (0xFD, 0xE0, 0x13), 0x28: (0xFD, 0xE0, 0x05), 0x29: (0xFB, 0xE0, 0x14),
              0x2A: (0xFF, 0xF0, 0x05), 0x04: (0xFF, 0xF2)}
_MENU_GAIN = {     # (per track line, A-weighted loudness of each voice)
    "battle_a": [0.0603, 0.0545, 0.11, 0.129, 0.018, 0.1116, 0.11, 0.0779],
    "battle_b": [0.029, 0.0622, 0.11, 0.1271, 0.0355, 0.0613, 0.0441, 0.0779],
    "battle_c": [0.1173, 0.0641, 0.11, 0.1536, 0.0183, 0.1137, 0.1147, 0.0779],
    "save_a": [0.0292, 0.0429, 0.085, 0.1088, 0.0172, 0.1105, 0.1032, 0.0619],
    "save_b": [0.0323, 0.0549, 0.085, 0.1404, 0.0186, 0.1184, 0.1236, 0.0743],
    "rush_a": [0.0603, 0.0575, 0.11, 0.127, 0.020, 0.0613, 0.0441, 0.0779],      # (battle_a's and battle_b's voices)
    "rush_b": [0.029, 0.0622, 0.11, 0.1271, 0.0355, 0.1116, 0.11, 0.0779],
    "rush_c": [0.1173, 0.0641, 0.11, 0.1290, 0.0183, 0.0613, 0.0441, 0.0779],
    "save_c": [0.032, 0.0469, 0.085, 0.1196, 0.018, 0.1163, 0.1171, 0.0619],
}


def _menu(name, bpm, lead, second, comp, snare=1.0):
    g = _MENU_GAIN.get(name, [.02] * 8)
    per = lambda e: 48.4 if e == 0x0A else 48
    return dict(midi=f"sound/compose/{name}.mid", row=_ach_row(bpm), level=0x148, beats=(0, 0, 128), inst=_MENU_INST,
                release=0xB6,
                tracks=[(1, lead, per(lead), 0, g[0] * .96, g[0]), (3, 0x26, 48, 0, g[1], g[1]),
                        ((6, 36), 0x0B, None, .40, g[2], g[2]), ((6, 38), 0x02, None, snare, g[3], g[3] * .92),
                        (2, second, per(second), 0, g[4] * .7, g[4] * 1.2), (4, comp, per(comp), 0, g[5] * 1.2, g[5] * .8),
                        (5, comp, per(comp), 0, g[6] * 1.2, g[6] * .8), ((6, 42), 0x07, None, 1.7, g[7] * .8, g[7] * 1.1)])


for _n, _a in {"save_a": (138, 0x27, 0x29, 0x0A), "save_b": (118, 0x24, 0x29, 0x0A), "save_c": (122, 0x23, 0x24, 0x0A),
               "battle_a": (160, 0x28, 0x27, 0x0A), "battle_b": (148, 0x27, 0x28, 0x2A),
               "battle_c": (132, 0x04, 0x27, 0x0A), "rush_a": (168, 0x28, 0x27, 0x2A), "rush_b": (152, 0x27, 0x28, 0x0A),
               "rush_c": (174, 0x04, 0x27, 0x2A)}.items():
    TABLE[_n] = _menu(_n, *_a)
SAVE_VERSION, BATTLE_VERSION, RUSH_VERSION = "a", "a", "a"     # the ones in the ROM (the owner picks by ear)
TABLE["rushm"] = TABLE["rush_" + RUSH_VERSION]
TABLE["savem"], TABLE["battlem"] = TABLE["save_" + SAVE_VERSION], TABLE["battle_" + BATTLE_VERSION]


# World 3: 6 independent voices. The mallet and pad flank the centred melody.
for _stage, _tempo, _lead, _pad, _rim in (
        (3,108,0x23,0x22,1.08), (4,126,0x24,0x25,1.54), (5,116,0x0A,0x22,1.68),
        (6,142,0x24,0x22,0.91), (7,148,0x23,0x25,1.42), (8,156,0x24,0x25,1.16)):
    _mel = (0x0A,48.4,0,.30,.30) if _stage == 5 else (_lead,48,0,.024,.023)
    _arp = (0x23,48,0,.012,.014) if _stage == 5 else (0x0A,48.4,0,.15,.185)
    TABLE[f"w3{_stage}m"] = dict(
        midi=f"sound/compose/w3{_stage}.mid", row=_ach_row(_tempo), level=0x148,
        beats=(0,0,128), inst=_ACH_INST, release=0xB6,
        tracks=[(1,*_mel), (4,0x26,48,0,.026,.026), (2,*_arp),
                ((5,36),0x0B,None,.36,.108,.108), ((5,37),0x02,None,_rim,.053,.045),
                (3,_pad,48,0,.012,.010)])


def midi_levels(path):
    """[{(tick, note): velocity x volume x expression, 0-1} a track]"""
    d, i, out = open(path, "rb").read(), 14, []
    while i < len(d):
        ln = struct.unpack(">I", d[i + 4:i + 8])[0]
        i += 8
        end, t, run, v, vol, ex = i + ln, 0, 0, {}, 100, 127
        while i < end:
            dt, i = _vlq(d, i)
            t += dt
            if d[i] in (0xFF, 0xF0, 0xF7):
                n, j = _vlq(d, i + (2 if d[i] == 0xFF else 1))
                i = j + n
                continue
            if d[i] & 0x80:
                run = d[i]
                i += 1
            if run & 0xF0 in (0xC0, 0xD0):
                i += 1
                continue
            a, b = d[i], d[i + 1]
            i += 2
            if run & 0xF0 == 0xB0 and a in (7, 11):
                vol, ex = (b, ex) if a == 7 else (vol, b)
            if run & 0xF0 == 0x90 and b:
                v[(t, a)] = b * vol * ex / 127 ** 3
        out.append(v)
        i = end
    return out


def convert_table(name):
    m = TABLE[name]
    path = os.path.join(ROOT, "assets", m["midi"])
    div, tracks, _ = read_midi(path)
    lev = midi_levels(path)
    b0, b1, b2 = m["beats"]
    unit = lambda t: round((t - b0 * div) * 96 / div)
    busy, voices, out, dropped = [], [], [], {}
    progs = midi_programs(path)
    for prio, (key, srcn, per, tr, gl, gr) in enumerate(m["tracks"]):
        k, drum, prog = (key + (None,))[:3] if isinstance(key, tuple) else (key, None, None)
        for t, n, d in tracks[k]:
            if not b0 * div <= t < b2 * div or drum is not None and n != drum:
                continue
            if prog is not None and program_at(progs[k], t) not in (prog if isinstance(prog, tuple) else (prog,)):
                continue
            u, du = unit(t), max(8, round(d * 96 / div))
            pitch = round(0x1000 * (tr if per is None else 440 * 2 ** ((n + tr - 69) / 12) * per / 32000))
            v = round(lev[k][(t, n)] * 8) / 8 or 1 / 8       # (few levels: each change costs sequence bytes)
            vl, vr = (max(1, min(0x7F, round(g * m["level"] * v))) for g in (gl, gr))
            over = [x for x in out if x[0] < u + du and u < x[0] + x[1]]
            steps = sorted({u, *(x[0] for x in over if u < x[0] < u + du)})
            for q in steps:
                if sum(1 for x in over if x[0] <= q < x[0] + x[1]) >= 8:
                    if q - u >= 8:
                        du = q - u          # cut where the voices run out
                    else:
                        du = 0
                    break
            if du:
                out.append((u, du, srcn, pitch, vl, vr))
            else:
                dropped[key] = dropped.get(key, 0) + 1
    txt = [f"# {name}: from assets/{m['midi']} by tools/midi_song.py (TABLE; samples of sb2_world_map.bin)"]
    used = {x[2] for x in out}
    for s, (a1, a2, *al) in m["inst"].items():
        if s in used:
            txt.append(f"inst {s:02X} {a1:02X} {a2:02X} {m['release']:02X}" + (f" {al[0]:02X}" if al else ""))
    txt += [f"row {m['row']:.4f}", f"loop {unit(b1 * div)}", f"end {unit(b2 * div)}"]
    for x in sorted(out, key=lambda x: (x[0], x[2], -x[3])):
        txt.append("%d %d %02X %04X %02X %02X 0" % x)
    path = os.path.join(SOUND, f"sb1_{name}_song.txt")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(txt) + "\n")
    print(f"{path}: {len(out)} notes, {len(used)} entries, left out {dropped}")


def convert(name):
    if name in TABLE:
        convert_table(name)
        return
    m = MAPS[name]
    if m.get("auto"):
        notes, loop, end, row, inst = fit(m)
        shift = max(0, -min(t for t, *_ in notes))
        for s, (s2, p2) in m.get("swap", {}).items():
            notes = [(t, d, s2, p2, vl, vr) if x == s else (t, d, x, p, vl, vr) for t, d, x, p, vl, vr in notes]
        used = sorted({x[2] for x in notes})
        for s, s2 in m.get("alias", {}).items():
            inst[s] += f" {s2:02X}"
        out = [f"# {name}: from assets/{m['midi']} by tools/midi_song.py (fitted to {m['ref']}: SB1's samples)"]
        out += [inst[s] for s in used]
        out += [f"row {row}", f"loop {loop + shift}", f"end {end + shift}"]
        for t, d, srcn, pitch, vl, vr in sorted(notes, key=lambda x: (x[0], x[2], -x[3])):
            vl, vr = (min(0x7F, round(v * m.get("gain", 1))) for v in (vl, vr))     # (gain: as loud as the other stages)
            out.append(f"{t + shift} {d} {srcn:02X} {pitch:04X} {vl:02X} {vr:02X} 0")
        path = os.path.join(SOUND, f"sb1_{name}_song.txt")
        open(path, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
        print(f"{path}: {len(notes)} notes, samples {used}, loop {loop + shift} end {end + shift}")
        return
    div, tracks, markers = read_midi(os.path.join(ROOT, "assets", m["midi"]))
    inst, pitches = ref_song(os.path.join(SOUND, m["ref"]))
    tick16 = div // 4
    start, loop, end = None, markers["Start"], markers["End"]
    notes = []
    for k, spec in m["tracks"].items():
        for s, n, d in tracks[k]:
            if s >= end:                       # the MIDI writes the loop twice
                continue
            if isinstance(spec, dict):
                x = spec[n]
                if x is None:                  # layered with another drum note
                    continue
                srcn, pitch, vol = x
            else:
                srcn, tr, vol = spec
                pitch = pitch_for(srcn, n + tr, pitches)
            notes.append((s, d, srcn, pitch, vol))
    start = min(s for s, *_ in notes)
    unit = lambda t: (t - start) * 24 // tick16          # 24 units a row
    used = sorted({x[2] for x in notes})
    out = [f"# {name}: from assets/{m['midi']} by tools/midi_song.py (SB1's samples, as {m['ref']})"]
    out += [inst[s] for s in used]
    out += [f"row {m['row']}", f"loop {unit(loop)}", f"end {unit(end)}"]
    for s, d, srcn, pitch, vol in sorted(notes, key=lambda x: (x[0], x[2], -x[3])):
        out.append(f"{unit(s)} {max(1, d * 24 // tick16)} {srcn:02X} {pitch:04X} {vol:02X} {vol:02X} 0")
    path = os.path.join(SOUND, f"sb1_{name}_song.txt")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    print(f"{path}: {len(notes)} notes, samples {used}, loop {unit(loop)} end {unit(end)}")


if __name__ == "__main__":
    for name in sys.argv[1:] or [*MAPS, *TABLE]:
        convert(name)
