---
name: sb6-compose-music
description: Compose an original song for SB6 in SB5's Hudson driver (menus, scenes, stages) from a MIDI written in Python, on the SB2 samples the ROM already carries - calm, non-grating timbres (never SB2's bass $09 or the $0E "guitar"), the midi_song.py TABLE entry, sb1_music.STAGES, in-game WAVs for the owner. Use when the user asks to compor / criar / ajustar uma música nova, música de menu / tela / cena, uma versão mais calma / relaxante, or says a song "irrita" / tem um som repetitivo.
---

# Composing an SB6 song for the Hudson driver (what we learned doing the achievements scene)

Read CLAUDE.md first (build only with `python tools/build.py`, `rb.alloc`, "Sound gotchas", shared samples in
`sb1_music.song_list`). Answer the owner in Portuguese. The owner picks by ear: always hand over WAVs recorded in
the game, never only a description.

Reference implementation: `tools/compose_ach.py` (three 32-bar pieces) -> `TABLE["ach_a/b/c"]` in
`tools/midi_song.py` -> `sb1_music.STAGES` entry `(0x0B, "achm", 0x5800)`. The owner's favourite is **version
b, "music box"** (66 bpm, Ab major, marimba 8th-note arpeggios, a flute-like sine lead an octave up, a 2-voice
sine pad, a soft sine bass, no drums): start a new calm piece from it.

Energetic menu songs (save files 118-138 bpm, Battle menus 132-160 bpm): `tools/compose_menus.py`, played by `menu_song` in
`asm/title_music.asm` (SFX go on over them), recorded with `tools/mesen/menu_music_rec.lua`.

## 1. Pipeline

1. Write the notes in a `tools/compose_<name>.py` like `compose_ach.py`: chord names -> voicings (`VOICE`),
   roots (`ROOT_OF`), arpeggio tones (`ARP`), melody bars `m("start:len:note", ...)` in 16ths, one MIDI track
   per instrument, `DIV = 96`. It writes `assets/sound/compose/<name>.mid`.
2. Add a `TABLE["<song>"]` in `tools/midi_song.py`: `midi`, `row = 60000 / bpm / 4 * 0.987` (Hudson songs run
   ~1 % slow in game), `level=0x148`, `beats=(0, intro, end)`, `inst`, `release=0xB6`, and `tracks`:
   `(track, entry, period, transpose, gain L, gain R)`; drums: `((track, midi note), entry, None, pitch, gL, gR)`.
   Tracks listed first win a voice when the 6 music voices (Hudson channels 2-7) run out: melody, bass, then the rest.
3. `python tools/midi_song.py <song>` -> `assets/sound/sb1_<song>_song.txt` (it prints notes left out: keep it empty).
4. Hook it up in `tools/sb6/features/sb1_music.py` (`STAGES`, the bank file, part B, `SONG_UNITS`) as `achm` is.
5. `python tools/build.py`, then record it in Mesen (section 4) and give the owner the WAV(s).

## 2. Instruments (SB2 bank `assets/sound/sb2_world_map.bin`, already in the ROM: no new samples)

`inst` maps an entry to `(ADSR1, ADSR2)` or `(ADSR1, ADSR2, sample)`: entries over `$1F` are aliases of a sample
with another envelope. ADSR1 = `$F0 | A` (A = attack: `$5` ~380 ms, `$9` ~64 ms, `$D` ~10 ms, `$F` none); ADSR2
`$E0` = full sustain, no decay; `$F6` / `$F2` = slow fade (plucked). Release GAIN `$B6` (bit 7 must be set).

Soft, approved (period = samples a cycle at pitch `$1000`):

| sample | sound | use | entry in `_ACH_INST` |
|---|---|---|---|
| `$0A` (48.4) | marimba, almost a sine, plucked | arpeggios, music-box melody | `$0A` `(FF, F6)` |
| `$16` (48) | pure sine | pad (attack ~380 ms) | `$22` `(F5, E0, $16)` |
| `$14` (48) | sine + 3rd harmonic | flute lead (~64 ms), **bass** (~10 ms) | `$23` `(F9, E0, $14)`, `$26` `(FD, E0, $14)` |
| `$13` (48) | odd harmonics | clarinet lead | `$24` `(F9, E0, $13)` |
| `$05` (48) | saw-like | quiet strings only (~380 ms) | `$25` `(F5, E0, $05)` |
| `$0B` / `$02` / `$07` | kick / snare-rim (higher) / short noise | soft beat, shaker | own entries |

Never in calm music:
* **`$09`, SB2's bass**: every note opens bright and closes in ~0.25 s (a filter sweep baked into the sample: centroid
  2.3 kHz -> 200 Hz). The owner heard it as a repetitive "quau" / "guitarra" in every version. Bass = `$14` (`$26`).
* **`$0E` / `$21`** (electric piano / organ loop with a strong 2nd harmonic): sounds like an electric guitar, wore the
  owner out as comping.

## 3. Writing calm music (cozy / lo-fi advice the owner liked)

* Slow tempo (66-76 bpm), slow chord changes (one chord a bar or two), 7ths / 9ths, common tones kept in the same
  voice; sparse melodies with rests; no bright or fast-attack timbres on sustained parts.
* Balance: the melody loudest; pad well under it (gains ~.010-.013 against a lead ~.02-.03 for sines; marimba
  ~.17-.34 because its sample is quiet); bass gain for `$14` ~.021-.028. Compare levels in a per-voice render.
* Long loops: 32 bars (A A' B A'') so the loop comes back less often. At most 6 notes at once.

## 4. Recording and checking in Mesen

* Scene / menu songs: `Mesen.exe --testrunner ROM tools/mesen/ach_music_rec.lua` (title -> the achievements scene,
  S-DSP log from 60 frames after it is lit; env `REC_OUT`, `REC_FRAMES`; copy it for another screen), then `python tools/spc_render.py LOG ARAM DSP OUT.wav --voices all --echo
  --seconds S`. Stage songs: `python tools/music_fit.py rec STAGE OUT.wav`.
* The testrunner stops at ~100 s wall clock: past ~3000 frames record in two runs with the same script
  (`REC_SKIP` = where the second part starts, its memory hook added only then) and join: `spc_render.py
  part1.log+part2.log part1.aram part1.dsp ...`.
* Normalize every WAV the owner compares to the same RMS (-21 dBFS) and name them
  `build/SB6 <tela> <versão> <bpm> (driver SB5, gravado no jogo).wav`; delete superseded ones.
* When the owner says a sound bothers them in every song, find it before rewriting anything: render each voice
  (`--voices n`), correlate the owner's clip with each render (it tells the voice and so the instrument), look at
  its spectral centroid over the note. A sound at irregular times that is the same in two runs is a note of the
  song; one that moves between runs is an SFX / game object.

## 5. Done means

Build ok, `python tools/qa_check.py menus` (and the suite of the screen / stage) passes, ARAM left reported by the
build, docs/ROM_MAP.md (the song's paragraph) and README.md updated, the WAVs listed for the owner, no commit unless
asked.
