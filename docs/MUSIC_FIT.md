# Fitting a stage song to a reference recording (`tools/music_fit.py`)

**First look for the original song in its game**: SB3's (`tools/sb3_song.py`) and SB2's (`tools/sb2_song.py`) play on SB5's driver as they are,
and beat any fit (2-6: 4.8 dB with the fit below, 1.6 dB for SB2's own "Boss", which replaced v5 on 2026-12-13; `$09`, v5's bass, is forbidden now).

How 2-6's music (`w26m`, v5, 2026-12-06) was made to sound like SB6 Unity's `Stage_2-6.wav`, and what to reuse for the
next songs: other SB1 / SB2 songs reworked, or songs for other drivers (SB3, SB4). The owner picks by ear among a few
A/B versions recorded from the real ROM; the measures below only rank them and choose what to try.

## 1. Know the reference

* Look at the spectrum above 16 kHz: a cliff there = an SNES rip (32 kHz), i.e. the original game's own song with its
  own samples; a MIDI render has energy up there. Unity's 2-6 is SB2's "Boss" ripped (it does not play in SB2's scenes
  `$16` / `$17`, 1-7's rival / boss: other tempo).
* When the original song can be found in its game, log it (`tools/mesen/sb2_song.lua`, `tools/sb1_song.py`,
  `midi_song.py` `exact`): its real notes beat any fit. Check by tempo first (onset autocorrelation) and chroma.
* `music_fit.py loop REF MIN MAX`: the loop length -> the row (ms) = loop / beats / 4. 2-6: 68.97 s / 168 beats ->
  102.634 ms, the MIDI's tempo was 1 % slow.
* Check the transcription before touching sounds: the MIDI's lowest note per 8th against the reference's harmonic-sum
  pitch (2-6: the bass agreed bar by bar), so only tempo, mix and timbre are left.

## 2. Tempo in the game

The Hudson driver plays ~1 % slower in game than `sb1_music.tempo_for`'s nominal row (2-6: tempo byte 147 = 101.55 ms
nominal sounded like ~102.6 ms). Write a `row` ~1.3 % shorter than the reference's and check the recording (step 5):
`tempo` must be within ~0.3 %. A recording aligned with a quick render at the reference's row shows the drift best.

## 3. Mix: NNLS of stems

`music_fit.py fit NAME REF --row MS`. Every TABLE track line is rendered alone (quick render: the image's BRR samples,
ADSR, release GAIN, linear interpolation, no echo), cut into a log-band power spectrogram (40 bands 60 Hz - 8 kHz, 50 ms,
smoothed over 4 hops, L and R apart) and the reference's spectrogram of the same span (intro + one loop, aligned at 0) is
fitted as a non-negative sum of them. Weights 1 / (reference + 0.3 x the band's mean): a relative error, so that quiet
bands count. The power weights -> amplitude factors relative to their median, clamped to x0.4..x2.5 (a line with few
notes can get 0), loudness of the whole render kept (`apply_gains`). Compare versions with `fixed_error` (the TABLE's
own gains), not with the free-gain residual (that one refits the gains and only ranks timbres).

## 4. Timbre: sample search

`music_fit.py search NAME REF --row MS`. Lines with the same (entry, period, transpose) are one instrument group; for each,
every looped sample of the bank with an autocorrelation period (octave errors possible, hence -12 / 0 / +12) replaces it
and the free-gain residual decides; two greedy rounds. 2-6: lead $16 -> $04, organ $0E -> $18, bass $22 (saw) -> $09;
brass $05 stayed; electric piano / marimba / hits differed by noise (keep the old ones). Then the gains (step 3) on the
new samples, then listen to the bands: 2-6's 110-200 Hz stayed 4.5 dB under -> bass +3 dB by hand (v5).
The search is greedy and its order and candidates matter: run again with every sample of the bank (`$01` included, its
loop 368 samples = several cycles), it picked bass `$01` and lead `$09` instead of `$09` / `$04` for a similar error
(fixed-gain 42808 -> 23975 with the gains; v5's 24.5 k). Wins under ~1 % are noise (`min_gain`). Treat the top 2-3 of
each group as candidates for A/B versions, not as the answer; the owner's ears decide.

## 5. Record the real thing

Install the version (TABLE -> `python tools/midi_song.py NAME`, `tools/build.py`: check the ARAM left), then
`music_fit.py rec STAGE OUT.wav` (Mesen fixture `voice_fx`, S-DSP log from frame 300: the ARAM dump of frame 1 is from
before the song upload and renders the wrong samples; voices / SFX dropped; echo on) and `music_fit.py eval REF OUT.wav`.
2-6: current 7.16 dB / 0.07 -> v5 4.78 dB spectral distance / 0.72 envelope correlation, tempo -1.5 % -> -0.06 %.
Give the owner trimmed, loudness-matched WAVs of each version and of the reference.

| 2-6 version | spectral distance | envelope corr |
|---|---|---|
| before | 7.16 dB | 0.07 |
| tempo only | 6.64 | 0.36 |
| + NNLS mix | 5.87 | 0.47 |
| + samples (bass $09) | 5.13 | 0.51 |
| + samples, bass saw $22 | 5.38 | 0.50 |
| **v5: + bass +3 dB (chosen)** | **4.78** | **0.72** |

## Other drivers

The method only needs: the bank of samples the driver can play (`SampleBank(image, base, directory)`), the note list
(`notes_of`: time, length, sample, pitch, L / R volume, track line) and the driver's envelope / release in `render`.
For SB3 / SB4 drivers write their `notes_of` from their own sequence format or from a MIDI mapping, and measure their
in-game tempo drift (step 2) once.
