---
name: sb6-sb2-music
description: Put an original Super Bomberman 2 song into SB6 on SB5's driver (its own sequence and samples, as World 2's stages 2-1 to 2-7) - find the song from a MIDI or Unity WAV, extract it, drop the forbidden bass $09 ("quau"), choose its channels, fit it, check it against SB2's log. Also how SB1's songs (World 1, from DSP logs, with their fades and glides) and the world maps' songs are done. Use when the user asks for an SB2 or SB1 song, "musica igual a 2-6 / 2-7", "tira o quau", or to replace a MIDI version by the original.
---

# An SB2 song in SB6 (the owner, 2026-12-13, on 2-6 / 2-7: "ficou muito bom", then asked for it on all of World 2)

SB2 (USA) runs an older build of SB5's Hudson driver: play SB2's own sequence and samples, never a MIDI. Unity's WAVs of World 2 are
rips of these songs. Answer the owner in Portuguese.

1. **Which song.** `python tools/sb2_song.py capture` (every song, ~10 min, kept in `build/sb2`), then `find X.mid` and / or
   `find .../Assets/Sounds/X.wav`. Id = 10 x sound set + song. Known: 12 = map (World 2's map plays it), 33 = 2-1, 43 = 2-2, 53 = 2-3,
   63 = 2-4, 83 = 2-5, 121 = "Boss" (2-6), 131 = "Boss Machine" (2-7). The right id has many times the notes in a row of the next one.
2. **Take it.** `python tools/sb2_song.py extract ID name` -> `assets/sound/sb2_name_seq.bin`, `build/sb2/name.wav` (the reference), `.txt` (its
   S-DSP log), and the notes of each sample. Every set uses the samples of `sb2_world_map.bin`: they are already in the ROM.
3. **Add it** in `tools/sb6/features/sb1_music.py`: `STAGES` (stage, "w2nsb2", `0x5800`), `IMAGE_FILES`, `SB2_NATIVE` (`seq`, `song` = the id's last
   digit - 1, `gain` 1.2).
   * Sample `$09` is forbidden (the "quau"): `swap=_NO_QUAU` puts it on `$01`, the bass of SB2's other songs, at 0.8 of the volume.
   * `channels` {SB6's: SB2's}: SB5's stage SFX cut in on channels 0-2, 1 the most: put there what is missed least (a second voice, an
     arpeggio, sparse hits), never the tune, the bass or the drums.
4. **Record and compare** (never trust the build alone): `python tools/music_fit.py rec NN build/x.wav 3000` (3600 frames may hit Mesen's
   ~100 s limit: `KeyError: 'rec'`, run it again shorter), `music_fit.py eval UNITY.wav build/x.wav` (tempo 0.0 %, 2-4 dB), and
   `python tools/song_check.py build/sb2/name.txt build/x.wav.log build/qa/musicfit.log_rec_dsp.bin`: every voice matched, bends of the same
   range and speed. On channels 0-2 the notes missing are the SFX's.
5. **Check**: `qa_check.py music voice w2`, `coop4_check.py NN` (>= 50 fps).
6. Give the owner WAV pairs in `build/` (game / Unity); the owner decides by ear.

Differences between the drivers (done by `sb2_track`; SB3's by `sb3_track`): volumes linear there, an index here; `E2` (vibrato) takes 2
arguments there, 3 here; **the speed of `E2` and `E9` is counted backwards in SB5** (`old_rate`: `$80 - v`; else vibratos 5-20 times too slow);
echo (`E4-E6`) left out: no ARAM. Another op: compare its handler in both drivers (`tools/spc700dis.py`; op tables: SB5 `$17D9`, SB2 `$12BC`,
SB3 `$14B1`). Details: docs/ROM_MAP.md "SB2's songs on SB5's driver".

## SB1's songs (World 1)

SB1's driver is not Hudson's: the song is converted from a log of its S-DSP writes, `tools/sb1_song.py LOG OUT.txt` (the real notes, volumes,
instruments and, since 2026-12-13, what it does to a note while it is held: fades and glides, as pieces tied together). `bar_rows` (`BAR_ROWS`)
8 or 4 makes the sequence smaller. The log: a .spc from SB1's sound RAM (`assets/sound/sb1_stage_*.bin` from `$0800`, the low page and the PC of a
Mesen snapshot of a stage), played by `tools/mesen/spc_log.lua` with `SPC_CMD` = `$80` + the song (`$94` World 5, `$8A` boss). Unity's WAVs of
World 1 are rips too: `eval` gives 2.3-2.6 dB. Too short a log for the loop search: `--loop TICKS --loop-start TICK` (1-6: 2716.6667, 60).

## World maps

Maps 1 and 2 run SB1's / SB2's driver itself (`features/world_map.py`; map 2's bass `$09` -> `$01` in `_sb2_bass`), map 3 SB3's sequence on SB5's
driver with its echo (`NATIVE` "w3map3", `SONG_ECHO`). `music_fit.py rec map1|map2|map3 out.wav 1900` records them.
