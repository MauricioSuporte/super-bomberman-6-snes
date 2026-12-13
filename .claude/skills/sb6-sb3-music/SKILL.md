---
name: sb6-sb3-music
description: Put an original Super Bomberman 3 song into SB6 on SB5's driver (its own sequence and samples, as 3-1 "Swamp Attack" and 3-2 "Firestorm") - find the song's id from a MIDI or Unity WAV, extract it, fit it in the sound RAM, place it in the ROM, check it. The owner's preferred way for World 3's songs. Use when the user asks for the music of a World 3 stage (3-3 on), "musica igual a 3-1 / 3-2", an SB3 song, or to replace a MIDI version that sounds wrong.
---

# An SB3 song in SB6 (the owner, 2026-12-13: "ficou mt bom", to be used for World 3's other songs)

SB3 (J) runs an older build of SB5's Hudson driver: do not rebuild the song from a MIDI, play SB3's own sequence and
samples. The MIDI / Unity WAV only tells which song it is. Answer the owner in Portuguese.

1. **Which song.** `python tools/sb3_song.py capture` (ids 1-35, ~5 min, kept in `build/sb3`), then
   `find "assets/SB6 midi/x.mid"` and / or `find .../Assets/Sounds/Stage_3-nRoomm.wav` (the WAV the stage's Unity room
   plays). Known: 3 = planet map, 12 = Swamp Attack (3-1), 13 = Firestorm (3-2). A MIDI can match two ids
   (stage-2-firestorm.mid gives 85 for 12 and 36 for 13; the WAV says 13): let the WAV decide, or listen. No clear
   winner: the song may not be SB3's, ask the owner.
2. **Take it.** `python tools/sb3_song.py extract ID name` -> `assets/sound/sb3_name.bin`, `build/sb3/name.wav` (SB3's own
   sound, the reference) and its sample table (`info name` again later).
3. **Add it** in `tools/sb6/features/sb1_music.py`: `STAGES` (stage, "w3nsb3", `0xFD00`), `IMAGE_FILES`, `NATIVE` (head, gain,
   slow, unused), `ZONE3_SCRIPTS` (the stage's music ops -> id 6) if the stage has none yet. An unknown op stops the
   build: compare its handler in both drivers (`tools/spc700dis.py` on the two ARAM dumps; op tables: SB5 `$17D9`, SB3 `$14B1`).
4. **Make it fit** (~19 KB of samples on a stage with voices and a gate sound, or the gate's sound is streamed and 3-1
   fell to 34-41 fps): first `unused`, then `slow` = (sample, rate): samples played above 1 x 32 kHz lose nothing down to
   1 / that pitch, then those with -25 dB or less in the band cut, the long drum loop last (0.55-0.6 was accepted).
   Keep `info`'s total under that; the build prints the ARAM left.
5. **Place it in the ROM**: own list ~6-12 KB + samples. "crosses a bank" / "no room" / "panel maps": samples over a size go
   raw to another bank (`RAW_OVER`; `RAW_TAIL` = the end of `$C8`, 1.5 KB left there: the next song needs another
   region, see build/sb6.map and docs/FREE_SPACE.md).
6. **Level**: `python tools/music_fit.py rec 0xNN out.wav 4300`; its WAVs are normalized, so compare RMS x the printed peak
   (about 0.055-0.11 of full scale on the other stages); one factor in `gain={0: x}`. When Unity's WAV is the same
   recording in tempo, fit a gain per sample (docs/MUSIC_FIT.md); else keep SB3's own mix.
7. **Check**: notes against `build/sb3/name.txt` (same pitches and times; key-ons with a pitch many times too high = a state
   left by the section before, as SB5's slide `F1` did: 0.1 s of hiss), the loop (a second `rec` started late: over ~5000
   frames from one start Mesen's time limit cuts the run), `qa_check.py music` and `voice`, `coop4_check.py NN`. A song with a
   sparse intro needs an entry in `SPARSE` (tools/qa/suites.py).
8. Give the owner the in-game WAV in `build/`, with the size; the owner decides by ear. Echo is left out (no ARAM).

What differs between the drivers (done by `sb3_track`): volumes (raw there, an index here), pan reversed, `E2` / `FE 5-7`
vibrato, `F1` slide, subroutines `DF` relocated. Details: docs/ROM_MAP.md, "3-2's music" / "3-1's music".
SB4: not looked at. SB1 / SB2: other drivers (`tools/sb1_song.py`, `tools/midi_song.py`).
