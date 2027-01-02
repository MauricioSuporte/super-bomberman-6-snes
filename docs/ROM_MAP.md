# Super Bomberman 5 (USA) — ROM notes

What the hack relies on, verified with Mesen 2 traces and disassembly
(`tools/disasm65816.py`, `tools/spc700dis.py`). Addresses are SNES (HiROM:
file offset = address & `$3FFFFF`). See also the recomp's `AGENTS.md`.

## Hardware setup

* HiROM, 4 MB, header at file `$FFC0` (title), checksum `$FFDC-$FFDF`.
* Native vectors: RESET `$C0:F348` (S = `$01FF`, D = 0), NMI `$C0:F3BA`
  (→ `$80:F3BE`; increments `$68` at `$C0:F431`), IRQ `$C0:F468`.
* Main loop `$C0:0B2C`: if `$03BF` = 0 wait for NMI (`$C0:F496`), then
  `$C0:0B3E` tasks. Runs once per frame on the title.

## Compressed data (`$C0:1CB0` / `$C0:1CCC`)

Control byte = mode (bits 5-7) + count-1 (bits 0-4). Modes: 0 literal,
1 previous+1, 2 previous, 3-7 copy from 2/4/16/32/64 bytes back (256-byte
ring). Encoder: `tools/sb6/lz.py`.
* Seen in Mesen: the first archive sent after Battle's character picker
  (`29 22 F0 08` from a new script) reaches VRAM wrong, the same archive
  sent again after others is right (the Normal menu always sends `$0C`
  first). Cause not traced; `asm/picker.asm` sends `$22` twice.

## Graphics sets

`26 n` (script op) selects set `$0AE7`. Per set:

| What | Table | Entry |
|---|---|---|
| Archives (`27 n`, `$C0:1B04`) | word at `$C0:1C96 + 2*set`, bank `$E3` | 8 bytes: VRAM word, size, src24, flags (bit 7 raw, low bits type: 2 BG, 5 OBJ) |
| Palettes (`2A n`, `$C0:01AC`) | word at `$C0:0379 + 2*set`, bank `$81` | word at table + 2*(id-1) → `[dest, count, colors…]` into CGRAM shadow `$7E2910` |
| Arrangements (`FF 8D arr set layer x y`, drawer `$C0:001B`) | long at `$C0:8000 + 3*set` | words in the table's bank → parts `[w, h, x, y, mode]` + LZ low stream (+ high stream if mode 0), until a 0 width byte. Width must be even (`$C0:0135` writes 2 entries per step). |

Set 3 = SB5 title graphics, set 4 = SB5 arrangements. **Set 5 was null in all
three tables and now belongs to the hack** (archives 1-2 BG3 glyphs, 3 boot
logo; palettes 1 title, 2 boot logo; arrangements 3 version, 4 1-4 PLAYER
GAME, 5 boot logo; 1-2 are unused copies of 3). Sets 1 and 2 are also
null. The archive set table ends at `$C0:1CAF` (13 sets).

### Finding who loads a graphics item (checked when freeing SB5 data)

* Archives are one array of 8-byte entries, `$E3:BE60-$E3:C82F` (314 entries); every set is a window
  of up to 255 ids into it (set 0 from `$BE60`, 8 `$BF80`, 6 `$C140`, 3 `$C158`, 4 `$C608`), so one
  entry has several names (set 3 `$46` = set 0 `$A5` = set 6 `$49` = set 8 `$81`). The stock OBJ sheet
  table `$85:E22D` (291 entries, read only by `$C5:6B8C`) is another copy of the same entries (the
  first 106 identical). Script ops: `27 n`, `28 n` (`$C0:18F6`, OBJ), `29 n vram16` (`$C0:17F3`);
  native `JSL $C0:180F` / `$C0:18F6` with `LDA #n` (set 3: `$47` at `$C0:329D`; `$49`-`$4F` in
  `$C5:0555-$C5:3C1D`).
* Palette word tables (bank `$81`) exist for sets 0, 3, 4, 6, 8 and 12-15 (`$C0:0379` holds 16
  words: 12 `$C6A8`, 13 `$D55E`, 14 `$E4D8`, 15 `$F8A4`); windows overlap like the archives (set 6 id
  `$3E` = set 3 id `$10`). Loads: `2A n`, native `JSL $C0:01AC` / `$C0:01C8`, and object palettes
  through the slot allocator `$C0:0295` with ids from object data (the title's `$3B`/`$3C` come that
  way: no `2A` names them), which is why unreferenced-looking palettes are hard to prove unused.
* Arrangements name their set in the op: `FF 8D/8E/8F/90 id set ...` (`$C1:74E5-$C1:7511`; drawer
  entries `$C0:0000` / `$0009` / `$0012` / `$001B`, set in `$0340`), `FF 49 ... set base` (numbers:
  ids base + digit). Native callers pass set 4 ids `$15`, `$1B`+, `$D4`, `$DC-$E3`, `$E7-$EA`+ and
  set 6 digit ids `$0B`+.
* Raw byte searches give many false hits (`2A 2B` appears 40 times, mostly in data): decode the script
  around a hit (`tools/scriptdis.py`; valid ops are `00-$A9`, `FE`, `FF`) and find its `26 n`.
  `tools/mesen/loads.lua` logs every load (kind, set, id, mode) and CPU reads of given ROM ranges.

## Script VM

Dispatch `$C2:0230`; op table `$C2:04F8 + 2*op`; operand lengths
`$C2:0AF5 + op - 1`; `FF xx` ops at `$C2:0650 + 3*(xx-1)` (lengths
`$C2:09D8`), `FE xx` at `$C2:094D` (lengths `$C2:0AD7`, pointer at `$C2:09D6`). Ops used by the hack: `24 a24` call,
`00` return, `45 n` skip n bytes, `26 n` set, `27 n` archive, `2A n` palette,
`28 n` OBJ archive, `2C n 02` start task, `3A …` create object,
`42 id group` sound request, `FF 8D arr set layer x y` draw arrangement,
`FF 91 x y w h layer` clear rectangle, `FF 21 layer x16 y16` BG scroll
(shadows `$0319+2(l-1)` H, `$031F+2(l-1)` V), `FF 0C x0 y0 x1 y1 2` window
of the HDMA blink (WH2/WH3). `5D a` / `61 n` / `AE` are arithmetic on the
script accumulator (`61` = add).
* The BG3 drawers (`FF 8D`, `FF 91`) add the layer scroll back, so scrolling
  a layer does **not** move text drawn with them; move the arrangement rows.

## Boot (Hudson logo, intro)

* Mode `$01` shows the Hudson logo: script `$C7:0AC4`
  (`26 03 27 46 2A 2B` set 3 archive `$46` + palette `$2B` (32 colors at
  `$81:A34A`), `0D 08`, `FF BB 00`, `FF 8D D3 04 01 00 00` arrangement `$D3`
  of set 4 on BG1). Mode 1, BG1 only (map `$3000`, chr `$0000`).
* `$C7:0AF5` `0F A9` switches to mode `$A9` (intro, then the title). Start
  during the intro goes to mode 2 (title without intro).
* The hack loads the new logo from set 5 (archive 3, palette 2 with 128
  colors, arrangement 5) and changes `0F A9` to `0F 02`, so the intro is
  skipped (`tools/sb6/features/boot_logo.py`, `title.py`). The Hudson logo's
  tiles (set 3 archive `$46`, `$D5:9993`) and arrangement (set 4 `$D3`,
  `$E2:CAF3`) are freed (docs/FREE_SPACE.md); its palette `$2B` stays.
* Mode `$A9` is SB5's story intro (frames ~526-5900 of a base-ROM boot, then
  the title with its intro), only reached from the boot script. Its graphics
  (set 3 archives 3-6, `$57-$5F`; palettes 4-7, `$32-$3A`; sets 13/14 fade
  palettes; set 4 arrangement 1, set 6 `$EB-$EF`) are also loaded by the
  scripts at `$C6:6Cxx-$C6:6Fxx` and `$C6:EAxx-$C6:EFxx` (another scene,
  probably the ending), so they are kept.
* Script pointer of the running script: `[$0A]` (fetch at `$C2:0397`).

## Title screen

* Mode 1. Cartridge: BG1 logo (map `$3000`), BG2 scene (map `$3800`), BG3
  text (map `$4000`, chr `$5000`, CGRAM 0-3 = palette 8 of set 3), BG1/BG2
  chr at `$0000`, OBJ `$6000` (all maps 64x32: screen configuration 0 of
  `$80:8015`, 8 bytes per configuration = OBSEL, `$210B`, `$210C`,
  `$2107-$210A`; set by `$C0:076F`, shadows `$0368+`, only `$2109` is
  rewritten every NMI). On the title only OBJ tiles `$00-$17` (the menu
  cursor) and VRAM `$4000-$47FF`, `$5800-$5BFF` (BG3) are used.
* Hack, animated title (`tools/sb6/features/title_anim.py`,
  `asm/title_anim.asm`; the Unity title's pan, drops, logo and alternate
  poses): while its state is on, the NMI sets BG1 = map `$4800` 32x64 + chr
  `$6000` (tiles `$18-$1FF`: blank, logo, two areas for the falling waves),
  BG2 = map `$3800` 32x64 + chr `$0000` (tiles 0-`$37F`: BG1's old map is
  tile space), writes both V scrolls (-1 at rest: screen line 1 = map line
  0) and `$212C` (BG3 hidden until the logo lands), and runs one job per
  frame (rows of DMA, <= 2560 bytes; the NMI then ends at scanline <= 257).
  The logo's 6 frames are 2 BG palettes (6-7) rewritten every 5 frames
  straight into CGRAM (the shadow `$7E2910` keeps frame 1). It turns itself
  off, restoring `$2107/$2108/$210B`, on the first blanked frame of another
  mode. Script ops `FF 1A F8` start (finished scene when the intro was
  already seen since the last boot logo / stage), `F9` / `FA` put the task
  to sleep until the tiles are loaded / the logo has landed (see "Script
  tasks" below), `FB` starts the intro's sound stream (pan + character
  drops, `asm/title_music.asm` `pre_start`) when the intro is going to play.
  Start or A (raw pad words `$19`/`$1B`; the actions in `$2C+` are not
  decoded during the intro) skips to the finished scene. Checked in Mesen:
  VRAM after the intro equal to the build's simulation, skip, the OPTIONS
  submenu and QR, Normal Game to stage 1, attract demo and back.
* OBSEL on the title is `$63` (`$C0:F5F1` every NMI): small sprites = 16x16, large = 32x32, base `$6000`, gap 0.
  The menu cursor and the achievements' sprites are small (high table size bit 0). BG3's V scroll is 0, so BG3
  shows one line higher than a sprite at the same Y (sprites at Y show from line Y + 1).
* Title menus as Unity's (`features/options.py`): menu 0 = GAME MODES / ACHIEVEMENTS / OPTIONS (set 5
  arrangement 8, where SB5 drew set 4 arrangement 5), menu 5 = GAME MODES (arrangement 9: NORMAL GAME / BATTLE
  GAME; SB5's item checks `$C7:18A8` / `$C7:1941` test menu 5), menu 3 = OPTIONS (arrangement 6: DISCORD / RESET
  SAVE in red: copies of its letters' tiles with color 2 -> 3, BG3 palette 7 = the title's CGRAM 28-31, whose 1 / 3 are
  near black / red, checked at build time by `options.red_ok`), menu 4 = QR or RESET SAVE box. `$C7:18D5` calls `s_confirm`, then ends the task at `$C7:1AA3` when it
  left `$1036` = 4 with a mode switch (ACHIEVEMENTS: `06 06 0F 0B`, as SB5's OPTIONS); B: `$C7:19A6` falls through
  to `$C7:19AD`, a call to `s_back` (players menu -> GAME MODES -> menu 0, OPTIONS -> menu 0 on item 2). The title's
  task 8 clears the item at `$C7:1863` after the fade-in: a call there puts the cursor on ACHIEVEMENTS when
  `$0199` = 2 (back from the scene). Native ops that wait for a pad read `$3B+seat` / `$36+seat` and clear them
  (they stay set until a script input op reads them).
* Achievements (`tools/sb6/features/achievements.py`, `asm/achievements.asm`; Unity's AchievementCatalog /
  GlobalUnlockController / UnlockToastPresenter / AchievementsMenu): the cheat "kode" on the idle title menu
  (`ach_pads`, chained at `$C0:0B54` after the pad reader; new directions `$3B+seat`, actions `$36+seat`)
  unlocks TinyBomber (battery RAM `$30:7F00`), the last A is cleared from `$36-$3A`. Its toast: OAM 88-123, OBJ
  tiles `$100-$19F` (BG1's wave areas, unused once the title idles), palettes 6-7, sent by `ach_nmi` (from
  `pick_nmi`, 512-byte DMA pieces while the V counter is 225-249: the title's own NMI work ends ~line 230-257);
  `ach_tick` (from `e4_tick` after the OAM builder) moves it by NMI frames (the title's main loop runs at 30 or
  60 Hz); it slides down in `TOAST_IN` frames (smoothstep: Unity's cubic without its alpha fade looked like a pop).
  The scene = mode `$0B` (SB5's Options' slot; record in `free_c7_options`, `scene_record`: 24-bit table pointers
  ended by a 24-bit 0): handler 2 `FF 1A FE 10` (`scene_setup`: mode 1, OBSEL `$63`, BG1 = panels with priority,
  BG2 = Unity's two yellow pictures swapped every 2 s through BG2SC, written by `ach_nmi`; VRAM below `$4000`: the
  title reloads its BG1 / BG2 when it comes back but not its BG3, map `$4000`, tiles `$5000-$5FFF`), task 8
  `FF 1A FE 11` (cursor sprites OAM 0-3, B) then mode 2 with `$0199` = 2. SB5's title cursor object (and another
  type-9 object) keeps running in the scene and loads its tiles into OBJ `$6000` / colors into OBJ palette 0 ~2 s in
  (the scene's cursor turned into black gears): the scene's cursor uses OBJ tiles `$C0+` and palette 1. Its fade-out
  hides every sprite (`hide_all`, until `$0300` is forced blank): on B that object hops into OAM 0 (gears over the
  fading scene). SB5's random animated cells (`$C1:6DB6` spawns up to 2 tasks `$C1:6E11`: a cell's metatile redrawn
  through `$C0:420A` for 9 steps) also keep running from the title: they wrote into the second picture (VRAM
  `$3000-$33FF`: black / white pixels); in mode `$0B` none is spawned and running ones wait (`cells_spawn` /
  `cells_step`). The panels'
  fills are see-through as Unity's (the background swaps under them): BG1 holds only outlines, text, icons and the
  bar's fill; under the panels BG2 goes through color math with the fixed color (`$0313` = `$10`: inside color
  window 1, `$0308` = `$20`), CGADSUB / COLDATA per line from HDMA channel 6 (mode 3 on `$2131`), WH0 / WH1 from
  channel 7 (`$033E` / `$0AEA` bits 6-7; `scene_off` clears them, and `$0313` / `$0308` if still the scene's, the
  first frame back on the title); mode and fixed color of each band fitted to Unity's alpha on both pictures
  (`math_setup`, previews through `apply_math`). Music: a Hudson song (`achm`, version b "music box" (the owner's pick), one of the calm pieces of
  `tools/compose_ach.py` -> `assets/sound/compose/achievements_<v>.mid` -> `midi_song.py` (`ACH_VERSION`) -> `sb1_music.STAGES` entry for
  mode `$0B`): handler 1 `FF A0 06` (loaded black, as a stage), task 8 `42 06 00`; the title's `42 02 00` brings its
  stream back. SB5 objects still running there ask for SFX `$73` (no data with that song: the driver ran into its
  samples ~4 s in): `sound_hook` drops group 2 ids `$20+` in mode `$0B` while Hudson's driver runs. RESET SAVE (`FF 1A FE 20-24`): a BG3
  box (set 5 arrangements 10-12, BG3 tiles `$001+`) over the title halved by color math (CGADSUB `$E3`; shadows
  `$0313-$0317` saved and restored); erase = SB5's `$C0:4804` (JSR'd through `pea $47CE`, the RTL at `$C0:47CF`,
  with DB `$C0`, D 0, `$30:6000` = 1 / 0 around it) and no achievement. Picker (`asm/picker.asm`): a character whose
  achievement is not obtained (`pk_lockbit`) gets its dimmed portrait at rest (`pk_lockp`, `nmi_lock` once loaded),
  no cursor face, stands still, A refused (SFX 3).
* Script op `5D addr 86 v 49 n` (skip n bytes unless [addr] = v): n is signed, a body of 128+ bytes jumps back
  (`options._skip_if_not` refuses it). The stream driver's entry (the JMP over the loader's RET) is its `entry`
  symbol (`asm/spc/stream.asm`), after the directory; it used to be `$7004`, reached by NOPs (zero entries).
* Title flow in mode 2: task 5 runs the handlers (forced blank from the end
  of the boot logo's fade), fade-in over 16 frames, then the task at
  `$C7:1847` (`06 04`, `42 02 00` music, cursor Y, `24 D3 1A C7` PUSH START
  loop) - the hack makes it wait for the intro first. SB5's Options was mode
  `$0B` (gone, below), the Normal menu 3, the attract demos `$0D`/`$74`; the mode byte changes
  when the fade-out starts.
* Bomber palette ids: the cartridge's set 0 ends at `$59`; the SB6
  palettes are ids `$5A`+ (`OWN_ID`, `pal_lookup` / picker `upload`): ids
  `$5A-$FB` name table entries 0-161 directly; the table holds up to 256
  (char7 has 51 colors) and an entry past them is reached through the
  per-seat ids `$FC` + seat, whose entry the picker's `palid` keeps in
  `$7F:FC48` + seat (`SEAT_ID` / `SEAT_IDX` in features/bombers.py; set at
  every stage spawn by `pick_apply`, the player row resends its palette when
  the entry changes). Battle's stock ids (xlat, first 6 colors) must stay
  direct. Characters with their own key colors
  (`char<n>_pallete.png` column 0 differs from Bomberman's) get their own
  15-color layout; characters with the same picture share it (and its
  palette entries) when their colors fit together.
* Title menu cursor: one 16x16 sprite, the first in OAM (shadow
  `$08BF` X, `$08C0` Y, `$08C1` tile, `$08C2` attributes `$20`), OBJ
  palette 0 (CGRAM 128-143), tile 0 at rest; after an accepted option it
  hops: tiles `02 04 02 06` and Y +1/-5, a 25-frame loop that goes on until
  the menu changes. SB6
  (`cursor` in `asm/title_anim.asm`, tables from `cursor_tables` in
  `features/title.py`, art `assets/title/Cursor.png`) sends the fan game's
  pose (4 tiles, 63 poses = 7 faces x 9 heads) to whichever of the frames
  0/2/4/6 the shadow asks for (VRAM `$6000 + $20*tile`, lower row `+$100`)
  and its 15 colors to CGRAM 129-143, from the NMI while the title idles;
  the confirmation starts when the game accepts an item (`FF 1A FD` in
  `s_accept`), not on the pad, and plays to its end;
  SB5's hop is the cursor object's own script (`$C0:C99D`: animation `$5A`,
  ~64 frames, then `$59`), started by the accept and outliving the hack's
  shorter wait into the next menu: while the sprite frame is not 0 the SB6
  cursor writes `$1034` minus the rest offset it measured at frame 0 (`$11`)
  to the shadow and to OAM (no hop). Looks around after 180 frames without
  input; pads read from `$19-$1C` (pad 2 = `$FFFF` when unplugged).
  The game loads its own cursor tiles through its VRAM queue (`$C0:0580`,
  8 x 32 bytes per NMI) and its colors through the CGRAM copy `$7E:2910`
  (sent whole when dirty): SB6 writes its colors into that copy too and
  re-sends its pose the frame the sprite appears (Y < `$E0`). A confirmed
  face goes back to rest when the menu `$1036` changes (Normal Game ->
  players). The mode-2 wait script creates the cursor (`24 D3 1A C7`)
  before the music upload (which holds the main loop ~0.5 s), waiting six
  frames (`FF 1A FC`) so the game's tile queue and the upload do not share
  an NMI.
* Script tasks: a script runs to its end inside one frame unless it sleeps
  with `FD 0E n 00 00` (n frames; see the title menu below) (`05/06/07/08 n` set / clear / toggle / test flag n of
  `$7E:2900`). The interpreter loop is `$C2:0222`; after every op the next
  op's address is saved in `$0C87/$0CAF/$0CD7 + task`; `00` returns from a
  `24` call and, at depth -1 (`$0CFF + task`), ends the task. The task
  runner `$C0:22F0` keeps its stack pointer in `$75` and calls each task at
  its resume address `$0BBF/$0BE7/$0C0F + task` (`$0B97 + task` = frames to
  skip first). So a native op that must wait rewinds the saved script
  pointer to itself, sets the resume address to `$C2:0211` (reloads that
  pointer and continues), sets S = `$75` - 3 and `RTL`s to the runner
  (`title_op` `.again`). Looping inside the script instead holds the whole
  main loop (nothing else runs, e.g. the stream feeder).
* Mode table `$C6:0000`: mode n -> `$C6:0000 + 3*(n-1)` = record of 3-byte
  pointers (handler list, task scripts, label tables, `00` end; mode 2 =
  `$C7:177A`: handlers `$C7:1786`, task `$C7:183E`, labels `$C7:1AA4`). Mode 7
  (Password) was `$C7:08BD`, mode `$0B` (Options) `$C7:00DE`.
* Script op `FD 0E n 00 00` puts the task to sleep n frames (SB5's wait loop
  `$C7:1B0B`, `$103A` frames, `FD 0E 01` at `$C7:1B36`): a script may wait
  this way; an accepted title item waits 64 frames there (`$C7:1AEA`) with
  the cursor hopping, then reaches the menu checks at `$C7:18A3` (74 frames
  from the press). The hack waits 20 (`5B 40` at `$C7:1AFD`, `ACCEPT_WAIT` in
  `features/title.py`): 30 frames from the press, the cursor's confirmation;
  `$C7:189C` (SFX 4 + `$C7:1AEA`) calls `s_accept`, whose `FF 1A FD` starts
  that confirmation (`!cgo`), so presses the game ignores do not.
* Title menu (task `$C7:1872`, every frame): `$1036` menu (0 NORMAL / BATTLE
  / OPTIONS, 1 players, 2 unused in the title), `$1032` item, `$1037` last
  item (set per menu at `$C7:19D3`). A/Start: `$C7:189C` SFX 4 + `$C7:1AEA`,
  then menu 0 item 0 -> players menu (`$C7:18A3`), `$C7:18D5` menu 0 item 2
  -> mode `$0B`, `$C7:18ED`.. the other menus (menu 0 item 1 -> Battle, mode
  4 at `$C7:1941`), `$C7:19A2` B (menus 1/2 -> back block `$C7:19B4`),
  `$C7:19F7`/`$C7:1A47` down/up. Attract demo: native task `$C5:6ECA`,
  30 x 64 frames without a new action/direction (`$C5:6F2C`/`$6F3B`), then
  `$C5:6EF3` picks a demo mode from `$C5:6F1C`.
* Hack, OPTIONS submenu (`tools/sb6/features/options.py`): `$C7:18D5` calls
  `s_confirm` (menu 0 item 2: menu 3 = DISCORD, set 5 arrangement 6; menu 3:
  menu 4 + QR code = set 5 arrangement 7, 20x20 BG3 tiles of 2x2 modules
  over the title, BG3 window shadow `$0307` off while it is up, any new
  button closes it), `$C7:19AD` calls `s_back` (menu 2 as before, menu 3
  -> main menu with the cursor on OPTIONS). `$C5:6ECA`'s input test reports
  input while mode 2 shows menu 3/4 (no attract demo during a QR scan).
  SB5's Options / Sound Test / Password screens are freed; mode table
  entries 7 and `$0B` point at mode 2's record.
* Intro path (mode `$A9`) setup script `$C6:FC93`; title without intro (mode
  2) handler list `$C7:1783` (2 = `$C7:17D1` load, 4 = `$C7:17DE` OBJ
  archives, 6 = `$C7:17E3` draw).
* Menu cursor Y is `$1034`: set to `$A0` when the title appears
  (`5B A0 60 34 10` at `$C6:FE6F` intro path, `$C7:184C` mode 2) and
  recomputed as item * 16 + `$A0` on each move (`$C7:1ABF`). The hack moves
  all three up with the text.
* SB5's title arrangements set 4 #2 (scene), #3 (logo) and #6 (© line) are
  no longer drawn and are freed (`title.free_old`, docs/FREE_SPACE.md); #4, #5
  and #7 stay.
* SB5 extras removed by the hack: palette-cycling tasks `2C 12/13/14 02`
  (`$C6:FCBB`, `$C7:1832`) and the two characters (`$C6:FD7C`, `$C6:FDC9`,
  `$C7:1821`). Details in `tools/sb6/features/title.py`.
* BG3 text is art, not a font: tiles `$102-$13A` of set 3 archive `$96`
  (raw 2bpp, VRAM `$5810`). Letters are 8x16 (two tiles): stroke color 2,
  1-px outline color 1. Set 4 arrangements (table at `$C0:8000+3*4`):
  #4 `$E2:06B4` PUSH START (row `$10`), #5 `$E2:0706` menu (row `$12`),
  #6 `$E2:07A2` © HUDSON (row `$19`), #7 `$E2:07F4` menu variant (row `$12`).
  Header = `w h x y attr`.
* Menu clear blocks `FF 91 09 12 10 06 03` at `$C7:18B6`, `$C7:19B7`;
  PUSH START blink window `FF 0C 30 80 D0 90 02` at `$C6:FE63` (intro) and
  `$C7:181A` (mode 2); © draw `FF 8D 06 04 03 00 00` at `$C6:FE50`,
  `$C7:1802`. Cursor Y = item*16 + `$A0` (`61 A0` at `$C7:1ABF`).

## Sound (CPU side)

Menu music since 2026-12-30: only the title is streamed. The save files / character selection play `savem` and the Battle menus
`battlem`, Hudson songs composed for SB6 (`tools/compose_menus.py`: three versions each, `SB6_SONGS="savem=save_b,battlem=battle_c"`
picks others; the owner approved a / a, the default, on 2026-12-30); a battle starts with SB5's own jingle (the song's command 2). `menu_song` in
`asm/title_music.asm` uploads them; `!mm` (`$019C`) = 1 while one plays. Paragraphs below that speak of streamed tracks 2-4 describe the former version.

* API `$C0:0CED` (JSL; A = id, B = group, 8-bit):
  * group 2: menu SFX, command from `$80:86D0 + id` via `$C0:0E7F` (port 0,
    bit-7 toggle, waits for the echo);
  * group 3: queues a data stream (`$03C4`, sent by `$C0:106C`, command `$31`);
  * group 4: `$C0:114C` loads up to 3 sample sets from `$80:8789`;
  * group `$10`: driver commands on port 1 (`$1001` = stop);
  * others: `$80:8655 + 3*id` = `[set, song, cmd]` → `$C0:0E31` set upload
    (if ≠ `$03CE`), `$C0:0E9C` song upload (if ≠ `$03CD`), then the command
    twice through `$C0:0E7F`.
* Port-1 transfer (command `$31`, `$C0:106C`; SPC side `$1042`): ports 2-3 = ARAM address, port 1 =
  `$31` | `$03C1` (bit-7 toggle), answered with `$31 ^ $80`; then each word in ports 2-3 with the byte count in
  port 1 (echoed), an odd count ends it (the SPC writes `$AA` to port 2), port 1 = `$7F`, `$03C1` toggled. The
  SPC handler also returns at once when it reads `$7F` (SB5 gives a command up that way on a lag frame,
  `$C0:1126`). Measured in Mesen (1-1, music playing): Hudson's main loop (`$08C6`) looks at port 1 only every
  ~100 scanlines (the answer came after 2-214 lines), a word costs ~1.2 lines (CPU + SPC handshake), and the
  words may go on past 64 bytes (the SPC's index carries into the address high byte). The main loop's sound
  hook `$C0:0B2C` (`loop_hook`) runs after the frame's tasks, just before SB5 waits for the NMI
  (`$80:F496`); a pass that reaches that wait after line ~220 loses the next frame. Stage start in 1-1 (4
  players): song upload ~186 frames after the stage mode, the players move with the start jingle (request
  0/`$20`, command 2) ~100 frames later, its last note ~84 frames in, the stage music (command 1) ~178 frames after the jingle; the clear
  jingle is request 0/`$21` (command 3). SB6's stage voices (`features/voice_sfx.py`) use all of this.
  With 4 players running and bombing (coop4_check), the main loop reaches `loop_hook` at lines ~180-220: no idle
  time is left, so any port-1 transfer then costs frames (a voice that streams while the stage runs must be in
  ARAM before it plays, or mostly). In 1-5 right after the start jingle Hudson's driver also stays away from its
  port poll (SPC PC in `$1xxx-$2Fxx` / `$FFxx`, not the `$0A08` / `$08CF` loop) for ~12 frames at a time, with or
  without SB6's voices: a transfer started then gets no answer.
* Group 3 in detail: `$80:8765 + 2*id` = `[set, command]`; the task at
  `$C0:0FEC` takes the set's first upload block and sends it with port-1
  command `$31` (`$C0:106C`, at most `$40` bytes per main-loop pass, skipped
  on lag frames), then sends the command as an SFX (`$03C3`, `$C0:1135`).
  Every set targets ARAM `$5900` (the voice buffer, up to `$70F1`). Id 1 =
  player death (set `$48`, `$7CE` bytes, SFX `$4F`; callers `$C4:3674`
  Battle, `$C4:3684` Normal): ~32 frames of transfer before the sound, the
  "late" death sound (the hack points set `$48` at its R list and frees the
  original list `$D9:E464-$D9:EC39`; no other request, group-4 entry or music
  id names set `$48`). Ids 2 (`$C4:2FA3`), 3 (`$C4:33F6`, Battle), 4
  (`$C5:08C8`); 5-13 = SFX `$26-$2E`, 14-17 = SFX `$68`.
* SFX command c (port 0, `$C0:0E7F`) = entry c - `$21` of Hudson's pointer
  table `$4410` (priority `$4550 + entry`). Group 2 id `$33` = enemy death
  (`$C5:3BD6`, SFX `$57`), id `$0C` explosion (`$2C`), id 6 bomb drop
  (`$26`). Commands `$5D-$66` are referenced by no table (entries `$3D-$45`
  all point at one sequence). SB5's stage SFX use channel masks 1/2/4 only.
* Stage music: script ops `42 id 00` with ids 6-`$0E` (worlds), `$0F`,
  `$14`, `$15` (songs 5-14, 19, 20).
* Hack, in-game SFX (`tools/sb6/features/game_sfx.py`, `asm/game_sfx.asm`):
  SFX `$5E` cornered (recording), `$5F` enemy death and `$60` player death
  (Super Bomberman 1's samples and notes: its sound commands `$16` / `$1F`
  via `$C4:8522`, voice 0, ADSR `$DF/$94`; death = 8 key-ons alternating
  pitch `$09C4` / `$05DC`, enemy = one at `$04B0`). Group 3 id 1 is answered
  by `gs_sound` (the death sound now starts with animation `$16`), animation
  `$21` of a seat bomber by `gs_anim`. The object code never talks to the
  SPC: `gs_anim`/`gs_enemy` leave the command in `$018C` and `gs_tick`
  (main loop) sends it; waiting for the SPC inside the setter delayed the
  frame and characters 1/4 lost the tile DMA of animation `$21`. Enemy hit: `$C3:4D41` (the enemy object becomes type 0 with
  its death "puff", animation from `$C3:B930`) calls `gs_enemy`; SB5's own
  enemy sound, group 2 id `$33` (`$C5:3BD6`), comes ~70 frames later with
  the score and is now silent. Set `$48`
  now uploads R (used to restore it after another group-3 voice). Hudson
  note n (12 * octave + note) with tuning `04 0C 00 CE` plays at
  ~1011 * 2^((n-24)/12).
* Script music load `$C0:1171` uploads its song unconditionally.
* Battle Mode menus (mode 4, record `$C6:8080`): `1001`, `041C`, then SB5's song 18 (`FF A0 13` at
  `$C6:813C`) and `0013` (`$C6:81A0`); their SFX are group 2 ids 1-4
  (2 = refused, `$C6:9FBD`: plays the back sound while streaming, `SFX_ALIAS`). Starting a battle sends `0024`
  (`$C6:A2E4`: song 18's command 2, a 4 s fanfare; the script sleeps 300 frames), the battle (modes `$74`+)
  then `1001`, `0420`. Hack: track 3 (Unity's Battle Mode Menu.wav) from `041C` in mode 4 on, switched in place from /
  to the title like the save files; `0024` switches to track 4 (the fanfare: Unity's Battle Mode Start.wav records
  that same one), the battle's `1001` releases. After a battle (no stream) the set is loaded and the track starts
  like the save music's. The song upload is skipped (`45 01`): the menu takes input ~87 frames sooner. Song 18 is
  freed. Every track is started with the same driver upload (the title's volumes), tracks 2-4 then switched to.
* Title flow: `0401` (sets), `$C0:1171` song 1, `0002` = play title music.
  SB5's Options (gone): `0204` → `1001` → `0401` → song 1 → `0002`. The song 1 load is
  script `FF A0 02` (op `$A0` = `$C0:1171`, music id 2 = set `$28` + song 1;
  table `$80:8655` + 3 * id: [set, song, ?]) at `$C7:17B8` (title, also after
  Options) and `$C6:FCFF` (intro path); the hack turns both into `45 01`
  (skip) and frees the song (`title_music.free_old`), so the title comes up
  ~88 frames sooner.
* Normal Game menu (mode 3, file lists and the picker): `1001` then `041C`
  (sets) and no music in SB5; the stage then sends `1001`, `0004`. Hack:
  `041C` in mode 3 plays stream track 2 (Unity's Save File Menu Music.wav),
  the character selection's music too (it had its own, track 3, until
  2026-11-29: removed for its 164 KB). Coming from
  another menu's stream (title, picker, save files: modes 2-4) the track
  switches in place (`switch`: stream driver command 31 keys the music voice
  off, empties the ring and sets the track's volumes; the CPU feeds the new
  track's segments; the driver keeps running, so an accept / back SFX plays
  to its end, and nothing is uploaded): the menus' `1001` and their sets
  (`0401` title: switches to the title music, `041C`) are swallowed (Hudson
  plays nothing while a menu streams). The music comes back 40-65 frames
  after a switch (the scene loads hold the main loop that feeds the ring),
  always before the next screen is lit. Without a stream (from a stage) the
  set is loaded and the track starts on the next main-loop pass (an upload
  of ~27 frames). Any other request releases the stream (SB5's `0004` song
  before the stage, a stage set); `release` first waits for the last SFX it
  sent to end (`$019A` end frame, `sfx_lens` per slot; frames counted on the
  vblank flag). Both streams (title too) run at 12 kHz.
  Tracks are segment runs (`segs` in `asm/title_music.asm`): the save music
  starts in the tail of the title's last bank.
* All APU port accesses are in `$C0:0DC0-$C0:1130`.

* Menu SFX (group 2): `1` cursor move, `4` accept, `3` back. SB5 plays
  them on voice 0, sample `$20` (DIR `$FD`), ADSR `$FF/$E0`, a tick every
  ~16 ms (seen with `tools/mesen/sfx_capture.lua` / `tools/capture_sfx.py`,
  research tools the build no longer uses). Mesen's `spc.cycle` counts at
  **2.048 MHz**. The hack replaces the three with recordings (below).
* Uploads: `$C0:0F13` handshake (port 1 = `$10`, waits `$AA`/`$BB`, kick
  `$4B` = `$CC`), `$C0:0F62` sends the list at `[$48]` = blocks `[length,
  ARAM address, data]` until a zero length (`$03D1` = 1: one raw block of
  `$4C` bytes to `$03CF`), `$C0:0F35` ends the session (jump address = the
  two bytes after the list; Hudson's loader ignores it). All end in `RTS`.
  Sets: `$85:F69B + 3*set` -> list. Songs: `$DA:C2E0 + 2*song` -> record in
  bank `$DA` = [list pointer, first sample address, sample ids, `$FF`];
  samples `$DA:D042 + 3*id` (sizes `$DA:D1BF + 2*id`) are sent one after
  the other. Music id n = set `$26 + n` (its sequence, at `$3000`) + song
  n - 1.

## Sound driver (Hudson, ARAM)

* Uploaded at boot through the IPL ROM, entry `$0800` → init `$0880`. Main
  loop `$08C6`. Uses timer 1 (enable shadow `$1E`, targets `$1F+X`), stack
  in page 1 (SP `$3F`), echo buffer `$DD00` (EDL 4), sample directories
  `$FD00`/`$FE00`, `PCALL` routines at `$FF00-$FFBF`.
* Port 1 = `$10` enters **Hudson's own loader at `$0FF0`** (calls `$0965`,
  which clears the input ports, then signals `$AA`/`$BB`). It speaks the IPL
  protocol, but the final "jump" command just returns (`RET` at `$1041`) to
  the driver. The ROM image of `$0FF0` is at `$DF:2B3A`.
* `$0ADC` `JMP $FFC0` (real IPL) is a different, full-reset path.
* ARAM while the title is up (SB5): sets `$3000-$5924`, title song 1 at
  `$7000-$CFDF` (the hack no longer uploads song 1; the stream owns ARAM).
* ARAM map from the upload lists: song sequences `$3000-$4240` (sets
  `$27-$3F`); SFX tables and sequences `$4400-$554C` (common set 1: header
  `$4400` = pointers to the SFX pointer table `$4410`, the instruments
  `$44D0` (4 bytes: sample, ADSR1, ADSR2, gain; 0-1 common, 4-27 world
  sets from `$44E0`) and the priorities `$4550`; world sets 2-14 continue
  those tables); voice sets `$5600-$575E`; SFX samples `$5800-$5847`
  (common), `$5900+` / `$6580-$7FB1` (world); song samples from `$5900`,
  `$7000`, `$8000` or `$9000` up to `$E0F4` at most; directory `$FD00 +
  4*n` and tuning `$FE00 + 4*n` (songs use entries 0-`$14`, sets
  `$20-$38`). Echo buffer = `$FD00 - $800 * EDL`; EDL comes from the song
  header (op `07 00 volL volR EDL feedback FIR flags`; `07 nn` = defaults,
  EDL 1; boot jingle 11, most songs 3-4).
* Song header (first word list at `$3000`, then ops at driver `$1398`):
  `00` end, `01 mask + pointers` tracks, `02 n`, `03 n + 4n` instruments,
  `04 n + 4n`, `05/06/09 n + 2n`, `07` echo, `08 n`.
* SFX engine (driver `$28B2`, 4 channels, state at `$0679-$06EC`): an SFX =
  [channel mask, track pointer per set bit]. Track bytes below `$D0` are
  notes (high nibble 1-12 = note, 0 = rest; with default length 0 the next
  byte is the length in ticks, else length = default * (low nibble + 1));
  `D0` end, `D1 n` default length, `D2 n` octave, `D3`/`D4` octave up /
  down, `D5` tie, `D6 n` volume (max `$4F`), `D7 n` volume add, `D8 n` pan
  (0-`$1F`), `D9 n` pan add, `DA n` detune, `DB n` detune add, `DC n`
  pitch slide, `DD n` instrument, `DE n` transpose, `E0 n` ... `E1` loop,
  `E2 n` transpose add, `E3`/`E4` echo on / off, `E5 a16` jump, `E8 lo hi
  len` raw pitch (needs a note played before on that channel), `E9 n len`
  raw pitch add. Pitch of a note = table(note + 12 * octave + tuning byte
  2 + transpose) scaled by tuning bytes 0-1, + detune. A note (or `E8` / `E9`) keys on again
  unless `D5` comes before it; a 1-tick one with no `D5` after it is keyed off instead (`$2F33`: never heard).
* Hack, SB6 menu SFX (`tools/sb6/features/title_music.py`): the three
  recordings are BRR samples at ARAM `$B900-$DCFF` (directory / tuning
  entries `$39-$3B`, instruments 28-30 at `$4540`); SFX 1/3/4 become
  `01 ptr, D1 00, DD inst, D2 octave, D8 0F, D6 4F, note, ticks, D0`
  written over SB5's sequences. Notes (octave 2 note 7, octave 2 note 4,
  octave 1 note 12) give pitches `$05E9`, `$04FA`, `$03F3` (read from
  voice 0 in Mesen), and each recording is resampled to its pitch. Only
  songs that leave the area alone keep them (3 Normal menu, 18 Battle
  menu, 26, 10, 16, 20, 28, 29, 31, 32: samples end below `$B900` and EDL
  <= 4); loading any other song puts SB5's sequences back, so stages still
  beep - except song 0 (the boot jingle): its voice sample sits at
  `$3400-$94C8`, over the SFX tables, so nothing is written there (doing
  it cut "By Hudson" short; set 1 is loaded afterwards anyway). Not covered: a song that changes EDL in a track, the group-3 data
  stream.

## Hooks installed by the hack

| Address | Original | Purpose |
|---|---|---|
| `$C0:0CED` | `85 9F EB C9 10` | title music stream (`asm/title_music.asm`) |
| `$C0:0B2C` | `AD BF 03 D0 04` | stream feeder, once per main-loop pass |
| `$C0:0E58` | `20 62 0F 20 35 0F` | set upload: SB6 menu SFX definitions again (`set_hook`) |
| `$C0:0F0A` | `20 35 0F 9C D1 03` | song upload: SB6 menu SFX samples + definitions, or SB5's back (`song_hook`) |
| `$C0:11EC` | `99 9F 07 A9 00` | animation setter: cornered `$21` of a seat bomber plays SFX `$5E` (`gs_anim`, `asm/game_sfx.asm`) |
| `$C3:4D41` | `BD C2 16 8D 51 1D` | enemy hit: SB1's enemy death SFX `$5F` (`gs_enemy`) |
| `$85:F69B + 3*$48` | set `$48` pointer | group-3 set of SB5's death voice -> upload list of R (in-game SFX) |
| title scripts | see `tools/sb6/features/title.py` | SB6 title graphics |
| `$C7:1847` | `06 04 42 02 00 5B A0 60 34 10` | title: music and PUSH START wait for the intro |
| `$C7:18D5`, `$C7:19AD` | OPTIONS -> mode `$0B`; B test of menu 2 | OPTIONS submenu / DISCORD QR (`tools/sb6/features/options.py`) |
| `$C5:6ECA` | `20 2C 6F` | attract demo timer: no demo while the OPTIONS submenu / QR is up |
| `$C6:0012`, `$C6:001E` | modes 7 / `$0B` | mode table: mode 7 (the freed Password) = the credits after 3-8 (`credits.py`), `$0B` = the achievements scene |
| co-op | see `tools/sb6/features/coop.py` | 3/4-player Normal Game (below) |
| `$C7:10E2`, `$C7:0E27` | `24 4C 12 C7` | file confirm -> character selection (`asm/picker.asm`, below) |
| `$C2:069B` | `7C 46 C1` | script op `FF 1A nn`: nn >= `$F0` runs `pick_op` |
| `$C0:F421` | `22 E0 04 C0` | NMI: the SB6 picker's VRAM loads, portrait swaps and poses (`pick_nmi`), which first calls `title_nmi`; its screen load starts only with SB5's VRAM queue empty (SB5's setup queues full BG1 rows with the 2P panel: sent after ours they stayed over the top row, seen in Snes9x) |
| `$C5:0058` | `A9 01 8D 1D 1D` | pause entry: also opens the SB6 pause menu in the Normal Game (`pm_open`, `asm/pause.asm`) |
| `$C5:0088`, `$C5:0029` | `A9 10` | `BRA +7`: the music keeps playing through the pause (SB5's driver commands `$10`/6 pause, `$10`/7 resume skipped; `features/pause.py`) |
| `$C5:009E` | `20 B7 00 F0` | each paused frame: the pause menu (`pm_tick`) instead of SB5's Start test (Battle keeps it) |
| `$C0:01FA` | `A9 81 85 AA C2 30` | palette lookup: ids `$80+` of set 0 = bomber palettes (`pal_lookup`, `asm/bombers.asm`) |
| `$C7:1481` | zone setup script (19 bytes) | calls a copy that runs `FF 1A F5` first (`wmap_op`: map animation, `$0314`, `$0321`, map music driver) |
| `$C7:14A9`, `$C7:14B9` | zone 1 map script | ZONE1 world map = SB1's (`tools/sb6/features/world_map.py`, below) |
| `$C7:14D2`, `$C7:14EB` | zone 2 map script | ZONE2 world map = SB2's |
| `$C0:1C98`, `$C0:037B`, `$C0:8003` | set 1 (null) | world map archive / palette / arrangement tables |
| `$C5:054A` | `AD 1A 1D 29 08 F0 01 6B` | stage HUD task start: SB6 HUD off (`hud_begin`, `asm/hud.asm`) |
| `$C5:05C6` | Battle `$49` / Normal `$4A` HUD tiles | Normal Game: SB6 HUD tiles and rows queued instead (`hud_load`) |
| `$C5:06CD` | `AD 69 00 49 10 89 1F D0 63` | HUD task frame: SB6 HUD update instead of the score redraw (`hud_tick`) |
| `$C0:F0A7`, `$C0:F140` | line-0 BG3 / BG2 (/ BG1) V scroll | stage IRQ: the HUD lines show the SB6 HUD's rows (`hud_irq`, `hud_irq_b`) |
| `$C0:F0F1` | `A9 17 8D 09 42` | stage IRQ line 21 (Normal Game), after SB5's writes: BG1 back to the field, window 2 for the lives heart (`hud_l21`) |
| `$C0:F07F` | `C2 20 A9 8D F0 ... 60` | stage IRQ line 23: `JMP` to the `c0_hi` stub, which chains a line-31 IRQ (window settings back from `$0306`/`$0311`/`$0312`/`$030D`) before line 0 |
| `$C5:042E` | `AF AD 34 7E` | clock task: stops while the SB6 HUD is on (`time_gate`, no time limit in the Normal Game) |

## Script VM details, pads, OAM (found for the character selection)

* Fetch `$C2:038F`: the operand pointer is `[$0D]`, `$0A-$0C` already
  points at the next op when the handler runs (and is saved per task in
  `$0C87/$0CAF/$0CD7 + task`, so task 9 reads `$0C90/$0CB8/$0CE0`). Plain
  ops are `JSR`-called (word table), `FF` ops are entered with
  `JML [$00BD]` (3-byte pointers at `$C2:0650 + 3*(n-1)`, all 255 used),
  X = task (`$73`), Y = 1, M/X 8-bit, return `RTL`.
* Call `24 a24` (`$C2:1714`) pushes the 3-byte return address on the script
  stack `$7E:2000 + $10` and increments `$0CFF + task`; `00` pops it
  (`$C2:02FE`). A script whose bank is below `$C6` is dropped
  (`$C2:0254`).
* Tests set a flag (`$0373/$0374`, `$C1:74D1`): `86 v` acc == v, `8A v`
  acc != v, `96 v` acc < v; `49 n` skips n bytes when false, `47 n` when
  true, `45 n` always; `44/48/46 rel16` the same with a word. `30 n` selects
  the pad (`$1042`, `$FF` = any), `31 mask` tests new actions (`$36+pad`),
  `34 mask` directions.
* Pad reader `$C0:0A56` (raw words at `$19 + 2*pad`): `$2C+pad` held actions
  = A `$80`, X `$40`, L `$20`, R `$10`, B `$08`, Y `$04`, Select `$02`,
  Start `$01`; `$31+pad` directions (up 8, down 4, left 2, right 1);
  `$36+pad` new actions, `$3B+pad` new directions, `$40+pad` repeats.
* Main loop: `$C0:0B41` pad reader, `$C0:0B44` `JSL $C022F0` runs every
  task (scripts, objects, the OAM builder `$C0:1459`). OAM shadow `$08BF`
  (x, y, tile, attributes x 128), high bits `$0ABF`; the builder fills from
  sprite 0 and hides only the sprites it used the frame before (`$03D5` =
  sprites left free), y = `$E0`.
* NMI `$C0:F3BE`: forced blank, the frame's transfers, `JSL $C004E0` (VRAM
  queue) last, then the screen is turned back on.

## Character selection (Battle's picker, used by the Normal Game)

* Script `$C6:89CF`, ends with `00` after its fade-out, so it can be called
  with `24`. Inputs: `$6269+seat` (1 = human, 0 = not playing: an X in the
  portrait row; the recomp uses 2 = CPU), `$1038` = 0. Outputs:
  `$625F+seat` choice (1-9), `$6264+seat` color, `$1040` = `$FF` when it was
  left with B (any pad). It counts the seats in `$1039` and ends by itself
  when `$1038` (confirmed) reaches it. Mode `$1031` must be 4.
* State while it runs: `$62AB+pad` seat of the pad's cursor, `$62B5+seat`
  0 pending / 1 choosing / `$FF` confirmed, `$62BF+seat` portrait object,
  `$62C9+cell` character of the 10 grid cells, `$62D3+cell` its color.
  Main loop at `$C6:8E68` (the pc of task 9 while it waits); the main part
  is `$C6:8B48-$C6:8EE3`.
* Colors: portrait = palette id `$80:BB4E[char] + color` (set 0) in the OBJ
  palette slot of the portrait object; grid cell = 8-color BG strip, id
  `$C2:130B + 7*char + color`, CGRAM index `$C2:1301 + cell` (an index with
  bit 3 set shares its first entry with the strip below: skip it).
* Screen: OBJ tiles at `$6000`; the cursor sheet uses tiles `$01-$23` of the
  first page, portraits take pages from tile `$100`. Cursor label: tiles
  `6+2n` (digit) and `7+2n` ("P"), attributes `$3C`, the "P" one sprite
  before the digit; ink colors 15, 3, 9, 11 (P1-P4), outline 1.
* It replaces the Normal menu's VRAM `$08F0-$15EF` and BG2 map; the menu's
  loader script is `$C7:0B47` (mode 3 init steps: `$C7:0B24`, `$C7:0B47`,
  `$C7:0B6E`, `$C7:0B71`).
* Normal menu: state machine `$C7:0BB9` on `$1037`, each state a called
  script (`$C7:100E` New Game file list, `$C7:0D59` Continue file list).
  File confirm: `42 04 02 / 24 4C 12 C7` (`$C7:124C` = 64-frame fade) at
  `$C7:10DF` and `$C7:0E24`; what follows uses `$1032` (file).
* Menu states (`$C7:0BC6` `FF A6 00 06 01 0C` + 16-bit targets): `FF A6`
  takes a target below the op's own address as the next bank's (the
  `CMP $0A / INC $0C` at `$C2:1EC4`), and `44 rel16` adds a signed word
  with the carry into the bank, so it reaches only +-32 KB: a state in
  another place of bank `$C7` is reached from SB5's own state script, not
  from the table. Mode 3 fades: the mode switch fades the screen in by
  itself (`$C1:0838`, after handler 3 `FF 6F`); `FD 07` fades in, `FD 08`
  fades out (FD table `$C2:09A7`, `$C1:0838` / `$C1:084B`, INIDISP shadow
  `$0300`); task 7 fades out at `$C7:0BB1` before the states run. `$C7:11AC`
  (leaving a menu) fades out unless `$103A` = 0, removes objects
  (`FF 1A 00`), clears BG1/BG3 and sets `$104A` = 1; the NORMAL MODE menu
  fades in after its window opens (`$C7:0CAA`) only while `$104A` = 0.
* Hack (`asm/picker.asm`, `tools/sb6/features/picker.py` `flow`), as the
  fan game: players count -> character selection -> NORMAL MODE menu.
  The players confirm (`coop.py`) sets `$0197` = 1; SB5's states 0 and 1
  (`$C7:0BD8`, `$C7:0BE0`) jump (`44`) to ours in `free_c7_options`.
  State 1: with `$0197` set, `s_pick` (op F0: saves `$1032-$104F` and
  `$1D20-$1D3F`; Battle's picker script for
  its screen; op F1: restores, or `$0199` = 1 when left
  with B), then `menu_gfx` (the menu's graphics again) and, with `$104A` = 1
  (no fade-in), the menu (`$C7:0C1D`); left with B -> state 0. State
  0: after a picker (`$0198`) -> `$0197` = 2 (the cursors start on the last
  choices), state 1 again. Between the picker and the menu the screen stays
  lit, both ways (2026-11-29): BG2's map and tiles (VRAM below `$08F0`) are
  the same on both, only BG2 shows (`$030F` = 2) and it is not darkened
  (`$0314` = 0, CGADSUB's shadow; the windows set `$C2`) while the graphics
  load (`bg_only`). State 0 without a picker: mode 2 at once (SB5
  slept 30 frames). The title's `s_wait` opens the players menu when
  `$0199` = 1. SB5's accept (`$C7:124C`: every choice of the NORMAL MODE
  menu and its file lists, after SFX 4) slept 64 frames, now 1
  (`picker.menu_speed`). Measured: A on New Game / Continue / Erase File ->
  its file list taking input 47 frames (was ~111: wait 65, leaving the menu
  `$C7:11AC` / state switch ~10, list ~10, the hand's slide 19,
  `$C7:1220`'s 4-frame sleep), B -> the menu 43. The hand cursor:
  `$C7:123D` `4F 46` pushes its sprite (animation `$46`: one 16x16 sprite,
  tile `$02`, attributes `$2E`, at X `$1038`, Y `$1034` - 17), `4A 3A`
  creates it and slides it in (19 frames; another value than `$46` draws a
  wrong tile), `4A 3C` (`$C7:1220`) only moves an existing one.
  Confirmed choices go to `$16C2+seat` / `$16DA+seat` and are applied again
  after the player reset (`$C4:28B4`, co-op `c4_tail`) and at the stage
  spawn (`$C2:1697`, not in boss stages). Task 7's fade-out before the
  states (`$C7:0BB1` `FD 08`) is replaced by "dark at once" while the picker
  comes first. Measured (Mesen, 1 player, frames at 60 Hz;
  `tools/menu_check.py`): players confirm -> picker lit 194 (title accept 28,
  mode 3 load ~65 with its own fade-in of a black screen, SB5's picker setup
  ~85, fade in 10); last confirm -> the NORMAL MODE menu takes input 72 + the
  rest of the confirmation's animation (below); B on the save
  files -> picker choosing ~83 (lit all along, the music goes on); B on the picker -> dark at once,
  title lit ~58 with its players menu. Every accept / back sound plays to
  its end (~43 frames) meanwhile.
* SB6 screen (the SB6 fan game's SkinSelect): SB5's setup runs with only BG2
  shown (`$030F` = 2, about 70 frames); when task 9 reaches `$C6:8E68` its
  saved pointer is set to `pk_loop` (`FF 1A F4`, sleeps every frame), so
  SB5's loop and objects never run (their OAM is overwritten every frame
  by `pick_tick`). The NMI then loads, one group per frame: BG1 rows 5-24
  (map `$3000`, cols 2-29), portrait tiles at `$1600` (BG tile `$160`+, the
  menu's archive `$93` tail, reloaded by `menu_gfx`), glyph and player
  cursor tiles at OBJ `$6000` (tiles 0-11, 16+); the static colors go to BG
  palettes 3, 4, 7 and OBJ palette 4. Afterwards, once the first pose and
  the colors are in (`!ready`), `$030F` = `$13`. When all
  seats confirm, the outputs `$625F/$6264` are written and the picker
  hides its picture once every seat's animation `$20` has ended, its last pose
  shown to its end too (`!stop`; `WIN_FRAMES` = 30 frames for every character; then 2 ticks, `!WAITF`: the poses show 1-3 frames late;
  the background stays lit), and the task goes on at
  `$C6:8EC4` (no fade there: `00` back to `s_pick`); B on the first seat
  sets `$1040` = `$FF`, `$0300` = `$80` at once and does the same. The
  picker opens dark from the title and `lightup` brings the screen in (3 steps per tick)
  once it is ready (state 2). The close op hides all 128 OAM entries (the
  builder only hides its own).
* Grid (since 2026-12-30: 11 characters in 2 rows of 6, Grampa Bomber = char 9 and Bonsaber Bomber = char 12 among them): one cell per
  character, in order: a column of `CharacterSelectPortrait.png`, or for a character of
  `picker.POSE_PORTRAITS` (char7, the picture has no column for it) a stand-in: its front stand pose
  (animation `$47`) at 1x in its in-game colors; at rest its colors that
  do not fit the 3 shared palettes take their closest (the build lists
  them). When that is not enough (char8, 2026-11-27) one color of one 8x8 tile of a portrait at rest takes the
  closest color that makes them fit (`_tile_merge`, exact search `_exact`; char8 tile 11: `B8D0F8 -> D8E0E8`; the
  portrait under the cursor keeps it). 6 per row. Resting portraits use the default color (BG palettes 3/4/7,
  shared); the cell under the cursor is swapped by the NMI to its cursor
  face (16 tiles + 16 map words per cell) in BG palettes 5/6, whose 30
  colors are chosen per character and color (`pk_hcol`). Cursor: OBJ
  palette 4, entry 2 = the skin's tint (`pk_tint`), corners breathing
  0/1/2/1 every 30 frames, "L / R" above, digit + "P" below.
* Player row: per seat a cursor (Unity P1-P4 Cursor, 3 brightness steps
  pending / choosing / confirmed) and the character as up to 8 16x16
  sprites from the second OBJ table (tiles `$40*seat + $20*half`, VRAM
  `$7000 + $400*seat + $200*half`, double buffered; one pose per NMI, none
  when a portrait was swapped), OBJ palette = seat (`chpal + color`, the
  choosing seat's colors halved toward the background). Walk down (anim 2)
  loops while choosing; the victory (anim 20) plays once and holds its last
  pose. Timing in video frames (NMI count `$7F:FC76`, the picker's logic
  runs at 30 Hz): the step `$C0:1254` takes 1 off the timer per call and a
  walking bomber is stepped twice a frame (1-1: 4 frames per walk pose,
  8 when pushing a wall), so walk = script frames / 2, victory = script
  frames (`ROW_DIV`). Pose records: `[n, n x (dx, dy), top tiles, bottom tiles]`.
* Sounds: move 1, accept 4, back / taken 3, color change `$1E` (Unity
  `Sounds/Skin/change.wav`, stream driver slot 4, ARAM directory `$3E`).
  Tested in Mesen: 1, 2 and 4 players, B undoing the previous player, B to
  the title's players menu, B on the save files back to the picker, wraps,
  same character with another color, stage receiving the choices. Not
  tested: Continue (needs a save), real hardware.
* Menu background (checkerboard + heads): palette 0 of set 3 id 14
  (`$81:9796`, Normal menu, orange) or id 70 (`$81:A9F6`, Battle's picker,
  green checker, grey heads, entry 6 = the grid's red X); the checker
  scrolls by swapping entries 3-4 from cycle tables at `$81:E216` (orange,
  18 records `[3, 2, c, c]`) and `$81:E2A6` (green), i.e. set `$0D` ids
  196-213 / 214-231, loaded step by step by the palette task (`2C 14 01`,
  `$C1:09B0` -> `JSL $C001AC`). The Normal picker showed Battle's green
  until the menu's cycle wrote orange again. Inside its frame the picker
  darkens the background by 10 per 5-bit channel (color math), so a color
  that must show as c there is c + 10. Hack
  (`tools/sb6/features/menu_bg.py`): a blue copy of id 14 (its cycle table
  recolored in place); `pal_lookup` returns it for id 14 in mode 3 and for id
  70 while `$7F:FF00` = 1 (id 70's colors 16-47 are id 14's; the picker was
  green, with its own palettes, until 2026-11-29).
* Palette lookup `$C0:01DE` (A = id, set `$0AE7`): `[$A8]` = `$81:` word of
  the set's table (`$C0:0379 + 2*set`) at `2*(id-1)`; every loader goes
  through it (`$C0:01AC`, `$C0:01C8`, the slot allocator `$C0:0295`, which
  takes 16 colors when the palette's count says so). Hack: with
  `BombermanPallete.png`, ids `$80 + n` of set 0 are the picture's columns
  (n = 0 is column 1; table and data in `$E4`, the hook also sets the bank
  in `$AA`); ids 1-6 are replaced in place by columns 1-6, so Battle and
  the co-op defaults keep working. A Bomberman chosen in the picker uses
  `$16DA` = `$80 + color`.
* Grid figures of SB5's picker: BG1 (map `$3000`), 2x3 tiles mirrored
  (`2C91 6C91 / 2CA1 6CA1 / 2CA0 6CA0` for the first cell at tiles 5-6 x
  16-18; empty tile `$211C`), 8 colors each (replaced by the SB6 screen).
* CGRAM upload vs the VRAM queue: `$0351` = 1 makes the NMI (`$C0:0244`) DMA
  512 bytes of CGRAM from `$7E2910` and spend `$02C0` of the frame's DMA
  budget `$0365`; the VRAM queue (`$C0:04E0`, entries at `$7E:8000`, read
  `$0355` / write `$0357`) then stops early and splits the portrait's
  two-pass transfers (`$2115` = 00 then 80): the top box shows garbage that
  looks like a blinking cursor. The picker only sets `$0351` when
  `$0355` = `$0357` (`palflush`, flag `$7F:FF69`).

## Difficulties and Boss Rush (`tools/sb6/features/modes.py`, `asm/modes.asm`)

SB6 Unity's (SaveFileMenu, GameManager, BossRushSession, StageUnlockProgress). `asm/modes.asm` sits at `$D2:0000` and starts with
a table of `JML`s (`mdtable.ENTRY`, `!MD_<NAME>` in every source).

* New Game opens a DIFFICULTY window after the file; the file keeps it (`$30:7F12+file`).
  EASY: lives without end, a dead seat back at once. NORMAL: lives without end, a dead seat waits for the next stage or the party's
  defeat (the stage again). HARD: 3 lives for the party (a defeat or a dead seat's Start takes one: Start is SB5's rejoin, kept),
  GAME OVER with CONTINUE; enemies 1.5 times as fast with one more hit. HARDCORE (locked until a HARD clear): HARD's
  enemies, no life, dead seats out for good, a defeat = GAME OVER with END only and the file emptied.
* Enemy speed: SB5's own enemies (routine in bank `$C3`) get `$15D2 / $15EA` x 1.5 when they are made (`enemy`, `$C3:04F3`). SB6's
  own move by their own steps, so their routine runs twice every other pass (`actor`, `$C4:223F`), odd and even actors on
  different passes, only while the pass is early (first frame, before line `!HLINE` = 40) and not for 30 stage frames after a late one (`!COOL`;
  it took HARD's 3-1 / 3-2 from 46 / 49 to 56 / 54 fps): all at once took 1-2, 1-4, 3-1..3-4
  to 39-42 fps with 4 players bombing. On a busy screen they are therefore a little slower than x 1.5.
* Bosses on HARD / HARDCORE or with a Boss Rush's hard bosses: 1-6, 2-6, 3-7 one more hit; 1-7 and 2-7 two more, 1-7's clown x 1.5 fast (2-7's
  Sun Mask keeps its speed: not ported); 3-8 three more (HARDCORE one).
* SB5 saves again on the way out of GAME OVER (modes 8 / 9, script op at `$C0:48CA`): `no_save` (`$C0:48D6`) stops it on HARDCORE.
* Boss Rush (GAME MODES' fourth item once the campaign is cleared): picker, then its window (4 difficulties, three best times, L / R
  = hard bosses once HARD is cleared), its own song (`menu_song` track 2 with `!BRUSH` set -> key `$E4`, `midi_song.RUSH_VERSION` a / b / c); stages 1-6, 1-7, 2-6, 2-7, 3-7, 3-8 in a row, life / bombs / fire / speed 5/4/4/3, 4/3/3/2, 1/2/2/1,
  1/1/1/0; the party's defeat ends the run on every difficulty: back to the Boss Rush window (Unity). The clock is in the HUD's tab; nothing saved in the files.
  Locked, its title item is shown darker; choosing it refuses and tells how to open it.
* Unlocks (`features/achievements.py` CATALOG, 13 entries): Mecha = 1-6 on HARD, Miner and the Boss Rush = the campaign, Kamikaze, hard bosses and
  HARDCORE = the campaign on HARD, Cossack = on HARDCORE, Grampa = Boss Rush EASY, Bookworm = Boss Rush HARD under 10:00, NIGHTMARE = Boss Rush HARD, Big Bomber = NIGHTMARE,
  Tiny = the cheat, Bonsaber = the Boss Rush on NORMAL (Unity: its Endless mode). Lady and
  Bomberman are open.
* Checked by `qa_check.py modes` (one player, menus, battery RAM, a whole Boss Rush a difficulty, unlocks) and `rules` (4 players);
  frame rate on HARD: `COOP4_DIFF=2 python tools/coop4_check.py`.

## Arenas: Battle stages, made rooms, kept stages (`features/arena.py`, `arena_rooms.py`, `gimmicks.py`, `asm/arena.asm`)

One engine for Battle Mode (Unity's 24 stages x 5 layouts), the made rooms (the creator's RANDOM) and the creator's stages.

* Modes: `$74` = a Battle arena (SB5's Battle modes `$75-$A7` name its record; their maps, metatiles and most tiles are freed,
  `arena.OLD_DATA`, list made by `tools/battle_old_data.py`), `$11` = the carrier of made rooms (`arena.CARRIER`, 1-2's record). State `!AR` = `$7F:EF80`:
  stage - 1, layout, `!GMODE` (+6), `$B6` = a made room (+8), its room (+$0A), the song (+$0F).
* A map = 13 x 11 metatile ids that mean the same in every theme (0-9 floors, walls, soft block; the border; `gimmicks.P_*`). A theme = tiles
  (set 4 archive id `$DF`), colors (the same id), metatiles + collisions, opened into `$7F:1000` (`unpack`) by `ar_theme`; made from
  `assets/battle` (`tools/unity_battle_assets.py`).
* Script ops: `FF 1A EF n`: 0 soft blocks, 1 starts and mechanisms (`gm_start`), 2-4 the carrier's, 5 / 6 load / start the chosen song.
  `FF 1A EE n`: `$10-$15` Battle menus, `$40-$45` creator. A script must be in a bank from `$C6` on (below, it is found and
  never run). SB5's tasks may run with a DB where `$2500` is not WRAM: `lda.l $7E2500,x`. The NMI writes the pads to `$19-$1C`: no scratch there.
  Every extra `jsl` in `pick_nmi` costs VBlank: test `$102F` first.
* Rooms (`arena_rooms.make`): the build draws them (symmetry, pillars out / joined, one mechanism, the middle and the corners free) and checks them; the
  game picks room x mirroring x theme x cast and scatters the soft blocks (`ar_new`, seed = `$0069` there; `!AR+4` is overwritten by `layout`).
* Mechanisms: `gm_task`, every frame while `!GHEAD+1` is not 0 (`gimmicks.head`; a stage whose mechanism has no metatile must be listed there).
  `gm_flames` looks at 8 of the listed cells a frame and calls `gm_lit` with the cell's effect (`E_*`).
  Belts (`$0F64` = 1), arrows, springs (SB5's), portals, bushes / igloos, powder, lights (2-5's dark), dynamite, power ground,
  thin ice, magnets (`asm/magnet.asm` sm_pull), grates, shocks, sand / currents, geysers; machines at `!GM`: volcanoes, boilers + fuse, pyramids' worm;
  mushrooms that grow back (16); SB5's mine cart on Unity's rails with its button (9, 12; the cart runs in mode `$74` too).
  - 11 impulse rope (`gm_rope`): 15 frames of pushing the border = SB5's spring flight (`$C4:4989`, `$1D14`) the other way, 8 cells (`ROPEFAR`, `ar_rope`).
  - 17 tractors (`gm_tractors`), 22 snowballs and penguins' rockets (`gm_snow`): positions at `!GM`, drawn after SB5's OAM builder (`ar_oam`) in the
    tiles / colors of an object of theirs (set 8 ids `$40` / `$41`, colors `$3F` / `$40` in mode `$74` only). An OBJ archive is a list of 8 x 16 columns:
    `arena._obj_blocks`. A snowball rests on a soft block of its own, put once the scatter is over.
  - 24 push blocks (`gm_slide`): one cell away from the fire, if that cell is free. Its enemies (`arena.CASTLE`) are the campaign's:
    one kind a layout (OBJ colors), fewer where 4 players fell under 50 fps.
  - Who walks: SB5's belts' step (`$8F` = `$2813`) read the way of rails and arrows too and pushed walkers back: set only with belts, and
    `ar_way` (`$C4:281A`) answers 0 on a rail / an arrow. Canopies: only the pillars of the grid under them are walls.
  - 9 / 12 mine carts: `arena.carts` (Unity's ways, `tools/battle_carts.py`) -> `T_CARTS`, walked by `ar_step` (`$C4:41CC`): 1.5 s a ride / 0.5 s a leg;
    the button waits for the cart.
  - What falls (`asm/arena2.asm`, region `arena.FAR`; `!ST` = `$7F:3400`, 16 things of 4 bytes): 2, 10-4, 11-4 bombs (mark 2 s, three at a time on
    10-4 / 11-4 by Unity's `SalvoTarget`), 19 volcanoes' rocks (5, 3 s in the air), 22's and the rocket blocks' (`rocketK`, 23 / 24) rockets. Sprites: set 8 sheet
    `$42` / colors `$41` (`arena.falls`). A blast of range 0 went on to the next wall in SB5 (`$C5:1E13`): `ar_arm`, now its own cell only.
  - 18: the fuse waits for a bomb on the socket (`st_laid`, `$C5:189E` takes it), then a cell a frame, again every 5 s.
  - Springs: the match's start clears `$1152` bit `$20`: `st_run` puts one back a frame (`!SPRS`). Flights = `ar_fly` (`$C4:3E5F`) and `ar_hop`
    (`$C4:3F27`): 4 = a random cell up to 3 free steps away, off the screen, 48 frames; geysers / springboards = 4 cells the way held, round the edges, 45 frames.
  - Portals: clockwise (`st_exit`); a bomb on one comes out of the next, thrown 3 cells toward the one after it (`st_bombs`; `$C5:24CA` A = a bomb's
    cell -> cell `$A6`, `$C5:2500` A = its cell, `$A5` = way: the boxing glove's throw).
  - Shocks: each pair of poles by itself (`!SK`), 5-10 s then every 8-14 s, balls blinking 1 s, 2 s on. Thin ice: first step cracks, the second sinks it when left.
* The end of a match = script `$C6:77FE` (mode 5, score board); `$7E:35C2` the winner. `won` (`asm/battle_menu.asm`) keeps the stage in battery RAM
  `$30:7FA0`; stages 11-24 open as in Unity (`battle_menu.LOCKS`, `is_open`; campaign clears through `BM_PASS`).
* Songs (`battle_menu` MUSIC): SB2's three battle songs and SB3's, native (`sb1_music.STAGES` keys `$D0-$D3`), SB5's A / B. SB3's needs two stand-in
  samples (`stand=`: 16 fit, it has 18). SB1's and SB4's battle songs of Unity are not there.
* `tools/battle_gimmick_check.py [stage | stage-layout ...] [--tests=walk,...]`: every free cell of Unity's drawings walked with pads, and each mechanism's
  rules and times (`tools/mesen/battle_tests.lua`).
* Tools: `tools/mesen/arena_shot.lua` (pictures, seats' cells, bytes, fps of any layout; env in its header), `tools/arena_check.py`, `rounds_check.py`.

## Battle menus (`features/battle_menu.py`, `asm/battle_menu.asm`)

Mode 4, op `FF 1A EE $10-$18` (mode 5's end screens: `$16-$18`). SINGLE OR TAG -> PLAYER SELECT -> the picker -> TEAM MEMBERS (tag) -> RULE CONFIG ->
STAGE SELECT -> its 5 layouts -> SPECIFIC SETTINGS (handicap, items, START); B goes back one step. Choices `!CFG` = `$7F:EFB0` (`battle_menu.C`), kept until
the power goes. After the 24 stages the carousel offers the creator's Battle stages.

* Backgrounds (`tools/sb6/menubg.py`, a port of Unity's MenuBackgroundGenerator, `assets/menubg`): the checker in two colors that swap by CGRAM, the
  see-through frame (color math), the titles drawn in Unity's fonts at the build, one set a language.
* Rules: DOMINO (`la_roll` in `asm/louie_abilities.asm`: a bomb a kicked bomb meets rolls on), COM LEVEL by its name, and the rest as Unity's BattleModeRules.
* Thumbnails (`features/battle_minis.py`): a stage's layout drawn from 8 x 8 icons, one a metatile (rails, belts, portals ...), the stage's number over it.
* The VRAM queue (`$0355` / `$0357`): advance `$0357` only after the entry's data is written (the NMI may come between); `$85` in the
  entry's mode byte = a column (VMAIN).

## Battle: a round, the HUD, the end of a round

* Start (`features/battle_round.py`, `asm/battle_round.asm`): SB5's start jingle is gone. The round is held by SB5's own pause (`$1D1D`), 20 % darker, while the
  fanfare and 3, 2, 1 play, then "start"; a `1P`.. cursor goes from each human's HUD portrait to their bomber and sways. The song is asked for at the end
  (`$C0:0CED`): a test must wait for the countdown.
* HUD (`features/battle_hud.py`, `asm/battle_hud.asm`): Unity's BattleModeHud, a panel a seat (portrait with its expressions, the 9 items), teams' colors,
  the clock's tab (`$C5:0C3E`). `hud_load`'s Battle branch in `asm/hud.asm` is not run any more.
* End (`features/battle_win.py`, `asm/battle_win.asm`): the score board, VICTORY!, DRAW and TIME UP! as Unity's, in mode 5 (its own record). Songs: SB4's
  score board and victory (`sb1_music` `score4`, `vic4`, `tools/sb3_song.py` `sb4`: SB4's driver is SB3's family; song request `$C0:0394`, sets `$C0:0190`, songs
  `$DA:17D2`, samples `$DA:2118` / `$DA:2238`, sequences at ARAM `$4300`, directory `$5300`, tunings `$5400`) and SB1's draw jingle; the winner's voice = group 3 ids 5-13.
* REVENGE (`features/battle_cart.py`, `asm/battle_cart.asm`): one cart for everybody, only the head of who rides it; state `$7F:F010`.
* Mine carts (9, 12) sound: SB5's Battle set `$21` has its cart's sound (`ar_cart`).
* Sudden death starts at 1:00 left (`$7E:625C` not 0: `$C5:044D`), at 0:40 with no option set.

## Themes, score bar

Arena themes (`arena._rgb(..., ground=True)`): the see-through pixels of a wall / block show the theme's ground, as in Unity (they were black). Stage 13's border
is only its top row in Unity too. A block destroyed = Unity's own pictures (`breakEffect` of each theme, `assets/battle/burn_<n>.png`: 5 of them, one palette of 15
colors) over the ground; the build stops on a see-through pixel in a field tile (`_theme` `holes`: it would show CGRAM 0).

Battle score bar: `features/battle_heads.py` (SB6's heads in each bomber's own colors; `head` in `asm/battle_heads.asm` = the object's tile + the character's place in
the sheet). In a battle the seats own OBJ palette slots 1-5, the castle's foes ask for 6 / 7 (`foepal`).

## Stage creator (`features/creator.py`, `asm/creator.asm`)

GAME MODES -> STAGE CREATOR. 12 stages in battery RAM (`$30:6480-$71FF`; `$6500` = the draft, slot n at `$6500 + 256 n`). A stage = a made room + its starts, so
it is played by the arenas' engine, as a Battle stage or a Normal Game one (exit in the middle). `tools/creator_check.py`.

PASSAGE (Unity's StageEdgePassages): a piece (`gimmicks` "pass") placed at both ends of a row or a column, 8 at most. `ar_grid` opens the border beside it
(id "passB", floor); `st_pass` (`asm/arena2.asm`, state `$7F:34D0-$7F:3524`): a seat in an opening that pushes outward comes out of the other one (`gm_move`), so does a
rolling bomb (`$C5:24CA`), and a blast goes on there with what is left of its range. The first hard block in front of either end (sudden
death) shuts both; who is still in one dies (the owner's rule; Unity pushes them in). COMs and enemies do not use it.
`gm_move` clears `$1152` bit 3 (a bomber) of the cell left: it stayed set after a portal, and bombs stopped in front of that portal for good.

## Languages (`features/language.py`, `asm/language.asm`, `tools/sb6/texts.py`)

OPTIONS -> LANGUAGE: English, Portuguese, Spanish (Unity's GameTextDatabase, `tools/unity_texts.py` -> `assets/texts.json`; no Japanese: no kana in our fonts).
Battery RAM `$30:7F60` = the value, `$7F61` its complement; `JSL !MD_LANG` -> A (M / X 8-bit, the high byte of A is junk: mask it before `TAX`).

* Arrangements: `arr_ptr` at `$C0:002C` (SB5's drawer) swaps an id's picture: set 5 archive 4 (the title), set 4 `$E0` (the stage label: FASE w-s, `ARR_STAGE` 18, `LN` 19).
* Windows (difficulty, Boss Rush, save files): `FF 1A F3 n` ops `$38` keep, `$39` the cursor on the language, `$3A`, `$40-$43`. Picker titles / hints: `pk_langs` (a blob
  a language). Pause: a table of rows a language (`features/pause.py` WORDS). World map: MUNDO over ZONE's BG3 tiles. Creator: one string list a language.
* Left in English: GAME OVER (CONTINUE / END), PUSH START / TIME UP! of the stage HUD, ROUND n, the stages' names.
* `asar`: in 16-bit code write `ldy.w #!DEFINE`: a define in decimal assembles as 8 bits.

## Attract demo (`features/demo.py`, `asm/demo.asm`)

32 s on the title without a pad: in turn a stage of Worlds 1-3 with the Normal Game's HUD, or one of Battle's 24 stages and 5 layouts with the Battle HUD;
four COMs, characters and colors at random (locked ones too). SB5's began at the same place (`$C5:6EF3`). Saves and achievements are not touched. `qa_check.py demo`.

## Credits (`features/credits.py`, `asm/credits.asm`)

Unity's EndCredits3Edited.png behind the roll (the title's tile fit), then the stages' % (Unity's: 100, 103 on HARD, 105 on HARDCORE) and the achievements
obtained; packed, opened at `$7F:1000`. The file select's % reaches 100 once 3-8 is cleared.

## Achievements shown in the game (`asm/achievements.asm`, suite `note`)

What a stage, a campaign, a Boss Rush or a battle unlocks is shown at once on a black screen (mode `$0B` with its own state), then the game goes on: gate at
`$C0:313F`. 27 entries (Unity's Battle stages 11-24 too). LifeUp = sound RAM `$9000-$B8E0`, `FIGHT_SFX[0x0B]`.

## Packed graphics (`tools/sb6/pack.py`, `tools/sb6/features/unpack.py`, `asm/unpack.asm`)

LZ4-like blocks opened into `$7F:1000-$DFFF` while a screen or stage loads, never while it runs: 384,400 bytes -> 172,900. Packed: the HUD,
animated stage tiles, 1-7 / 2-7 / 3-8's boss pictures, chameleons, Bubble Chips, weather, rain, heat and wave tables, the
picker, the achievements scene, the title's sky / maps / cursor / Yellow's poses, the difficulty and Boss Rush windows, ZONE3's planets; the map tiles, ZONE3's OBJ
and the boot logo are SB5 LZ archives. The title stays black up to ~24 frames more, a stage 7-9 (1-1 is lit at frame 282 of its mode, was 275). Not packed (sent pose by pose while playing: opening
them would cost frames): characters', Louies' and mounts' sheets, the picker's player row, the title's other poses.
HUD: `hud_load` runs before the stage init, so it opens its own block (`!UNPACKH`); `blockw` (its BG3 rows) stays in the code's bank.

## World map (Normal Game, mode 3)

* Script `$C7:1440` in task 9 (idle loop around `$C7:13AC`; `$0CB8`/`$0CE0`
  = task 9's script pointer high byte / bank). Every zone: set 3, archive
  `$0E` (lava tiles, VRAM `$0000`) + arrangement `$0E` of set 4 on BG2, BG3
  archives `$4C`, `$4D`, `$0D`, palette `$0F` (CGRAM 0-15: lava palette 0,
  whose entries 1-11 are also the BG3 text colors), then `5D 36 10` /
  `FF A6 00 06` jump on the zone `$1036` (word table `$C7:149B`, entries
  0-6). Zone 1 (`$C7:14A9`): archive `$0F` (island, VRAM `$1000`), palette
  `$10` (CGRAM 16-95), arrangement `$0F` on BG1, `FD 0E 01 00 00`,
  `2C 02 01` / `2C 03 01` (lava palette cycles: set `$0D` palettes `$06-$14`
  -> CGRAM `$11-$15`, `$15-$23` -> `$16-$1A`, every ~4 frames),
  `2C 09 01` (stage marker blink, palettes `$4C-$4F` -> OBJ CGRAM `$92-$95`),
  `FF 8D 48 04 03 00 00` (ZONE text, BG3). Map music: request group 0 id 4,
  after `1001`.
* Screen: mode 1, BG1 map `$3000`, BG2 map `$3800` (64x32, 8x8 tiles, chr
  `$0000`), BG3 map `$4000` chr `$5000` (ZONE n - m, the "R" arrow), V scroll
  0 (screen line y = map line y + 1). Stage markers and the zone badge are
  OBJ. CGADSUB shadow `$0314` = `$C2` (BG2 subtract-half with COLDATA
  `$0315-$0317` = 10/10/10: the dark lava); the PPU shadows `$0300+` are
  copied by the NMI at `$C0:F6xx` with D = `$0300`.
* `$1036` = zone - 1 here. L / R re-run the script from `$C7:1481` (lava,
  BG3, then the zone jump) while the screen is dark; no music request is
  sent on a zone change. SB5 reloads per zone only tiles 0-`$40` (lava,
  archive `$0E`) and from `$100` (the island archive); tiles `$41-$FF`
  (archive `$0C` and others) and `$200+` are loaded once per map. The lava
  arrangement (`FF 8D 0E 04 02`) is drawn relative to BG2's V scroll
  `$0321`: it must be 0 first. The stages do not reload tiles 0-`$40` and
  their BG3 map is mostly tile 0: it must stay blank.
* Hack: `$C7:1481` calls a copy of the setup that first runs `FF 1A F5`
  (`wmap_op`, `asm/world_map.asm`): per zone the animation, `$0314` (0 on
  ZONE1/ZONE2), `$0321` = 0 and the music driver (`map_music`). Zones 1 and
  2 call a script that loads set 1 (archives = raw tiles at `$100-$1FF`
  then 1-`$40`, palette n = BG palettes 1-5 / 1-7, arrangements: ZONE1 1 sea
  on BG2 / 2 island on BG1, ZONE2 3 stars on BG2 (32x32) / 4 ships on BG1);
  their lava cycles are skipped. SB5's own ZONE1/ZONE2 data (set 3 archives
  `$0F`/`$10`, palettes `$10`/`$11`, set 4 arrangements `$0F`/`$10`) is
  filled with `$FF` and free (docs/FREE_SPACE.md); the copies in sets 0 / 6
  are table entries only, no script loads them. ZONE1's sea is one 16x16 tile (`$101-$104`)
  whose 7 frames `asm/world_map.asm` DMAs every 12 frames; ZONE2's stars
  scroll up 1 line every 2 frames (`$0321`) and the ship lights write 8 CGRAM
  entries per frame (64-frame cycle). Both from `pick_nmi` while mode 3 and
  task 9 is in `$C7:1300-$C7:17FF`.
* Stage markers: `$C2:1070` = 3-byte pointers per zone (0-5) to entries
  `x y stage n` ending with `00 00 00 00` (zone 1 `$C2:1082`). Script op
  `$18` (`$C2:0EBD`, zone) creates object `$48` per entry (8x8 flag at
  x, y - 9; OBJ palette 6 = `$4DB2`, 7 = cleared, 5 otherwise); op `$19`
  (`$C2:0F76`, zone x y) returns the stage whose box `[x-8, x+12)` x
  `[y-8, y+12)` holds the cursor (`$103A`, `$103C`) and draws the label
  "- n" (`$C5:0DA7`: set 4 arrangement `$1B + n - 1`); op `$1A`
  (`$C2:100B`) puts the cursor on a stage (`$7E:4DBA`/`$4DBC`). The map
  script (`$C7:128B`) plays the marker under the cursor on START when it is
  the zone's first stage (`$1046`), `$4DB2`, or cleared (op `08`: bit
  stage + 3 of `$7E:2900`); the cursor moves freely.
* Sprite sheet loads: `$C0:18F6` (= `JSL $C0:1F03`) clears `$0AE4`/`$0AE5`
  and takes the width (`$0AE4` tiles; `$C0:1A3C` reserves (`$0AE4`-1)/2+1
  columns of `$7E:2FAA`, the upload sends that many) from the archive's size
  `$AB`; `$C0:18FC` (= `JSL $C0:1F09`) keeps a width the caller preset (the
  script op `$C2:2721` clears or sets it first). Op `$18` called `$C0:1F09`
  for the marker sheet (set 3 archive `$16`) without presetting it: the
  width was the stage's last sprite load's (1-1, 1-2, 1-4, 1-5, 1-7: wide
  enough); through the pause's RETURN TO WORLD MAP from 1-3 it was
  `$0C` (6 columns, set at the stage start): the open stages' flags (OBJ
  tile `$0C`, column 12) showed leftover stage tiles. Hack: `$C2:0F54` calls
  `$C0:1F03` (16 columns, the whole sheet); `qa_check.py wmap` checks it on
  every stage with a pause.
* Hack (`features/world1.py` `markers`): zone 1 = 7 markers 1-1..1-7
  (`$0D $11 $18 $10 $17 $67 $68`, n = 1-7) where
  `assets/world_map/zone1_stages.png` has its digits; ZONE2 loses `$68`/`$69`
  and ZONE3 `$6B` (World 1's stages now).
* SB1's map (for reference): BG1 map `$5000` (island, clouds; 16x16 tiles),
  BG2 map `$5400` (tile `$200` everywhere, palette 1), V scroll -1, the
  center tower is OBJ (tiles `$180-$1C2`, palette 4); only the sea tile
  changes (VRAM `$2000-$211F`), the clouds do not move. Shown ~250 frames,
  then the stage.


## Pause (stages)

* SB5's pause is the native task `$C5:0000` (registered with the stage
  tasks by `$C5:3A30`; not in stages with `$1D1A` = 8, e.g. 1-6): from its
  loop `$C5:003B` it waits for Start (`JSR $00B7`: OR of `$36+s` of the
  seats whose object `$17FA+s` is not `$FF`, bit 0) while `$0AEE & $7F`,
  `$1D1C` = 0 and `$1D1E` bit 2 clear. Pause (`$C5:0058`): `$1D1D` = 1
  (the stage freezes), BG3 arrangement `$DF` (PAUSE!, rows 14-15) at
  `$1D28`/`$1D2A`, WORLD n - nn (rows 11-12, `$C5:00CD`, stages
  `$0D-$66`; digits `$1CB7` world, `$1CB9`/`$1CBA` stage, from
  `$80:8A8A` + 2 * `$102F` through `JSL $C04672`), sound group `$10` id 6 (pauses the music; skipped by the hack, the music plays on) + group 2 id 5; then every frame
  `$C5:009E` tests Start -> `$C5:000C`: `$1D1D` = 0, `$C0:09CC` fills BG3
  rows 3-31 (`$1D2A` first row, `$1D35` rows: queue fill entries; the hack: rows 5-31, `features/hud.py`, since rows 2-4
  are the SB6 HUD's panel bottom and lives tab, which vanished ~1 s after every resume), group `$10` id 7 (resumes the music; skipped by the hack) + group 2 id 5. Task
  yield = `JSL $C02160` (the return address becomes the task's resume
  point); a plain `RTL` keeps the old one.
* Flags 5 / 6 of `$7E:2900` (`$C2:0372`): set by the title script (frame
  ~729, cleared when the Normal Game opens); either one forces a
  one-player session at `$C4:28B4` (co-op's `c4_tail`) and skips the stage
  tasks at `$C5:3A2D`. A save written while one was set brought it back
  with the save (`$C0:49C8`, the loader): every stage picked on the map
  after a game over or the pause's world map started with one player.
  `save_flags` (`asm/world1.asm`) clears them on load.
* Stage end: `$1D1E` bit 2 (op `0F n` = `$1031` n + bit 2). The end task
  (`$C5:3AA7`) then checks `$1D1E & $22` (deaths: lives, game over mode
  8), else `JSR $3D19` (clear flag of `$102F` only when `$1D1A` bit 6),
  `$1046` = `$102F`, `JSL $C048CC` (save), fade, mode `$1031`. Mode 3 with
  `$7E:631A` = 1 starts the Normal Game menu in state 4 (world map,
  `$C7:0B95`; also used by `$C6:E8F7` after a zone); the script clears it.
* PPU shadows (copied by the NMI at `$C0:F685` with D = `$0300`): `$0302`
  `$2105`, `$0306-$0312` `$2123-$212F`, `$0313` CGWSEL, `$0314` CGADSUB,
  `$0315-$0317` COLDATA r/g/b.
* BG3 in a stage: tiles `$5000` (2bpp, HUD `$00-$3F`, font `$80-$F8`;
  `$100-$1FF` = leftovers of other screens), map `$4000` 32x64; palettes
  0 (HUD: `$18C6` / `$35AD` / `$7FFF`) and 6 (`$00BF` / `$01FF` / `$033F`)
  are the same in every stage checked (1-1, 1-3, 1-4, 1-7).
* The VRAM queue can run past the VBlank (e.g. the unpause's fills): the
  NMI then turns the screen on before the hooks after `$C0:04E0` run, and
  their VRAM writes are lost; `asm/pause.asm` waits for `$0355` = `$0357`.
  A hook's own DMAs can also start inside the VBlank and end past it:
  `pause_nmi` tests `$4212` bit 7 before each part (and `room`, line < 253, before the 7 text rows: a DMA each since the languages, they ran into
  the picture on 3-1's first paused NMI) (the pause's frame /
  STAGE / text rows, and at the resume the blank rows and the stage's BG3
  tiles back, which went in at lines 2-9 before). The HUD's redraw after a
  pause / the stage load is queued in 4 parts, one per check (`full_part`).
  QA: `dmalog a b` steps log every DMA with its line ("DM": where an NMI's time goes); `vramlate` steps log every DMA into VRAM on a visible line ("DL").
  VRAM reads (`$2139`/`$213A`, VMAIN `$80`): the first word after setting
  the address comes twice, so one dummy word read first.
* Hack (`tools/sb6/features/pause.py`, `asm/pause.asm`): in the Normal
  Game the pause shows the SB6 fan game's menu under PAUSE! (RESUME /
  RETURN TO WORLD MAP / RETURN TO TITLE, then RETURN TO ...? NO / YES) on
  BG3 rows 17-21 with an own 8x8 font in tiles `$100-$111` and a frame
  (BG3 palette 6, tiles `$112-$119`, rows 9-23 x columns 3-28; all saved
  and put back by the NMI); WORLD n - nn is redrawn every NMI as STAGE
  n-m (letters S/T/A/G/E of the stage font, tiles `$A6-$AA` / `$B6-$BA`,
  palette 1, SB5's digits `$82-$8C`; bosses `$67-$70` from World 1's
  numbers; the rows are built in `!lbuf` by the main loop and sent by
  DMA: building them in the NMI ran past the VBlank and lost the glyph
  upload, and the NMI part now quits when `$4212` bit 7 is clear). Darkened
  panel: inside color window 1 BG1/BG2/OBJ are masked from the main
  screen (`$0306` = `$0308` = `$22`, TMW `$13`) and drawn on the
  subscreen (TS `$13`), the main screen is BG3 over the backdrop (CGRAM
  color 0 made black by the NMI, put back after), and color math adds
  half the subscreen on the backdrop (`$0313` = `$12`, `$0314` = `$60`,
  fixed color 0): the scene at half brightness, every OBJ palette
  included (color math on OBJ only reaches palettes 4-7, which left
  1-4's tanks bright); the window's left/right per line come from
  HDMA channel 7 on `$2126`/`$2127` (`$0AEA` = `$80` while paused, kept
  by the NMI since SB5 reloads it from `$033E`); the stage's own windows,
  color math (1-4 uses `$0308` = `$20`, `$0313`/`$0314`) and HDMA channels
  are saved and put back on resume. Yes: `$1D1A` bit 6 off, `$631A` = 1 + mode 3
  or mode 2 (with `asm/title_anim.asm`'s intro-seen flag `$7F:FD03` = 1:
  the title comes back without its intro, as in SB6), `$1D1D` = 0,
  `$1D1E` bit 2. World map: lives, characters and
  colors are kept; about 5 s of black screen (the Normal menu's loading
  and the map driver upload, as after a zone); the save menu music is not
  started on that way in (`asm/title_music.asm` checks `$631A`).

## Stages: records, portals, clear (World 1)

* Mode table `$C6:0000 + 3*(stage-1)` -> record = 3-byte pointers to roots
  (`000000` ends); root = `[type][ptr24]`... `00`. `$C2:00D7` (A = type)
  runs that type's script of every root, one after the other in **one
  task** (a sleep in a type `04` script holds the rest of the stage setup).
  Types seen: `01` setup (`10 nn`, `42 set group` sounds, `FF A0 id` music),
  `0E` music on, `06` palette cycling, `02` map (`2A pal 27 arc 0A map`),
  `04` stage start (enemies `A2 x y type`, items `21 ...`), `0D` all enemies
  dead, `0B` portal exit (`0F dest` = next mode), `0C` portal touch test.
* Stage `$0D` (1-1) record `$C6:1ADB`; bosses `$67-$70` in bank `$C7`
  (`$67` `$C7:1B47`, rival boss index by `FF 7C 03 07 03 n`; portals behind
  route flags `08 f 49 n`, `83` = not).
* World 1's 1-6 (`features/world1.py` RIVALS, `asm/world1.asm`): stages
  `$67` -> `$69` -> `$6B` -> `$68`, each one rival in seat 4. Rival set-up
  `$C4:3CCF` (A = character, X = seat; from op `FF 7C 03 slot x y char`,
  `$C2:16EE` -> `$C4:3CB5`): `$16C2` = character, `$16DA` = palette id
  (`$80:BB4E[char]` + 7; hook `rival_pal` at `$C4:3CD5`: character 5, ids
  `$5A`/`$5B`/`$6D` = columns 2/3/21 of the palette picture), then the
  character's stats from the table at `$C0:B9D4` (word per character ->
  `$1D26`, hearts + 1 -> `$1662`, bombs `$7E:4EBD`, fire `$17CA`, speed
  `$15D2`/`$15EA`, abilities `$7E:4ED5`, `$167A`; hook `rival_stats` at
  `$C4:3D28`). A bomber with hearts (`$1662`) loses one per hit and blinks.
  Kick = `$167A` bit 6 + `$7E:4ED5` bit 1 (item `$0B`, `$C5:43AB`); item
  handlers: table `$C5:4195` (item id - 1). Boss start op `$C2:16E6`
  (`LDA [$0D] / JSL $C43C60`) runs before the rival set-up. Stats table
  entry: `$1D26` (AI level), hearts + 1, bombs (max 8), fire (range, max
  8; items 1 / `$0E` raise `$17CA`, whose picture is the fire), speed lo/hi, `$7E:4ED5`, `$167A`; the players start with speed
  `$00E0`. Character 1's entry has `$7E:4ED5` = `$20` (SB5's mine bomb):
  `rival_stats` now writes every stat (`world1.RIVAL_STATS`: white 1 bomb /
  1 fire / speed `$E0`, black 2/2/`$100`, golden 3/3/`$120` + 3 hits +
  kick; skate item `$C5:4232` = speed + `$20`, max `$200`; down `$C5:421C`,
  min `$80`). AI level `$1D26` = Battle's COM level (`$7E:625B` - 1: 0 EASY,
  1 NORMAL, 2 HARD, 3 SUPER; the menu's last level `$7E:6247` is 3, 4 once
  SUPER is unlocked); the three rivals use 0 (EASY).
* 1-6's next duel: boss stages with a rival skip SB5's clear task
  (`$C5:3A2D`, `$1D1A` = 8); a dead rival (`$C4:3D98`: `$15A2` bit 7 and
  `$17FA` = `$FF`) only drops its item (`$C4:3DED`) and decrements `$1D50`,
  so no portal ever came. The kept portal root (`$C71BE3` / `$C71F6D` /
  `$C721AD`) also tests route flag 4 in its `0D` / `0C` scripts (`08 04
  49 04 11 ...`; SB5 picks one of six portals by flags). With the clear
  task (`$C5:3B4E`) and flag 4 the portal works as in SB5: entering it ->
  `$C5:02AB` (`$1D1E` bit 0, type `0A`, `$C0:4637`, win sound `$22`, ends
  the task), ~475 frames later a script runs `0F next` (`$C2:0C20`:
  `$1031` = next, `$1D1E` = 4) and `$C5:3AAC` leaves the stage. SB6 plays
  the three duels in stage `$67` alone, as SB1 (`world1.asm` next_rival):
  90 frames after the rival's object is gone (`$17FA` = `$FF`) seat 4 is
  set empty (`$15A2` = `$80`, else the new rival comes out dead) and made
  again as op `FF 7C` does (`$C2:16EE`: `$1D28` / `$1D2A` = cell (7, 1), A
  = character, X = 4, `JSL $C4:3CB5`: set-up, object `$C4:2A69`, `$1D50`
  + 1, death task `$C4:3D94`); `rival_pal` / `rival_stats` read the duel
  (`$7F:FBFD`) while `$7F:FBFE` = 1; the gate opens (its open map words
  follow the closed ones), intro_task walks it in. Before the Golden the
  stands blink first with nobody in seat 4 (intro phase 3: intro_pads
  holds the players' pads), then golden_wait makes it and opens the gate.
  In the last blackout spawn_reset puts every living seat back on its
  start (kept at the first intro, keep_spawn; a seat out of the stage then, P3/P4 joining later with
  Start, keeps its spawn cell `$4E8D`/`$4EA5` x 16): a bomber's x / y are its object's
  (`$055F,obj` / `$05BF,obj`, obj = `$17FA,seat`; `$C4:31BD` makes
  `$182A` / `$1872` from them + `$1D3B` / `$1D3D` every frame), pose `$46`
  facing up. A rival's death item (`$C4:3E10`, table `$C4:B9CA` by
  character) goes through rival_item: in 1-6 the white and black drop
  nothing, the Golden the kick (`$0B`); the stage ends 420 frames after
  the Golden's object went away (time to pick it up): 300 frames after
  its death, or as soon as no item is left on the field (`$1152` bit 7,
  checked from 30 frames on).
* SB1 World 5's crowd: SB1 sounds `$0D` / `$12` (World 5's set only: it
  adds sample 9, `$C5:8DD4` in SB1's ROM, 3627 bytes, looped whole), voice
  0, pitch `$0674`, ADSR `$CC/$EC`, VOL `$4F`, released after 3.4 s.
  SB6 plays the fan game's Audience.mp3 instead (`assets/sound/audience.wav`,
  2.8 s at 8 kHz, ~14.7 KB, no loop), in two pieces around the cornered
  sound's part B (`$D7B1-$DCFF`): sequence + first part ending at `$D7B1`
  (its last block END+LOOP, the directory's loop address = the second
  part), second part from `$DD00` (`crowd.layout`). Every SB1 stage list
  keeps `[B, $DD00)` free (`sb1_music.build` `b_lo`; SB1 samples that do
  not fit below it go above `$DD00`): before, the 18 KB crowd in 1-6 and
  the SB1 samples of 1-1, 1-2, 1-4 and 1-5 ran over part B (the cornered
  sound was cut). Hudson SFX `$61` (`features/crowd.py`; SB5's entries `$61-$66`
  point at a dummy), instrument 29 (garbage in 1-6's set, no SFX there uses
  it), directory `$3E`; sequence + sample at the top of 1-6's music list
  (under the echo buffer, `$F500`), table entries sent by game_sfx's
  upload while `$1031` = `$67`. World 1's portal (1-1 to 1-5): Hudson SFX `$62`
  (`features/portal_sfx.py`), SB1's bell (sample `$06` of the stage's SB1 song) through instrument 30 /
  directory `$3B`, its 50-byte track in the song's list, the stage's entries (pointer, instrument, directory,
  tuning; priority in game_sfx's patch list) sent by game_sfx's upload while an SB1 song is loaded; the
  portal asks for SB5's group 2 `$33` with `$7F:FB14` = 2 and `gs_sound` sends `$62` instead (SB5's `$57`
  when R is not in ARAM). A bomber's death sound (`$C4:367F`) goes
  through rival_sfx: 1-6's white and black mechas ask for `$61` (game_sfx's
  pending byte `$018C`), every other bomber gets the death sound.
* SB5's flame tiles have two sets: one drawn on the field's own layer
  (palette 2 entries 5-10 = its grass around the fire, 1 and 4 its
  shadow, sparks in the grass) and one drawn on BG1 over a BG2 field
  (color 0 around the fire; 1-1, 1-2, 1-5). Both are replaced by SB6's
  see-through set (`features/explosions.py`, fire in palette 2 entries
  8-14; the arenas' copy has the floor in entries 1-7).
* Explosions (SB6, `features/explosions.py`): the flames are BG tiles
  `$010-$07F` (set 0 archive `$5D`, array index `$5C`, VRAM word `$0100`):
  7 kinds x 4 frames (`$10 + 16 kind + 4 frame`: right end, down end,
  left end, up end, horizontal middle, vertical middle, center; tile n in
  quadrant n & 3, never flipped). Word table `$80:8BE6` (8 words per
  kind: `$0910` = none, f0 f1 f2 f3 f2 f1 f0), redrawn every 4 frames by
  `$C5:1E77` -> `$C5:1EFA` (stack: explosion index, then cell, both
  8-bit), which adds the stage's bits at `$C5:1F58` (`PHP / ORA $0F62 /
  PLP`, flags of `CMP #$0910` kept) and calls `$C0:420A`. Pierce:
  `$0ECC + explosion` bit `$10`. The fire colors come from set 6 palette
  2, loaded by every stage's set-up (`$C5:13DC`: set 6 archives 1, 2,
  palettes 1 (the items') and 2) after the stage's palettes; SB5's had 5
  colors for entries 11-15, SB6's 6 go to 8-13. No pink pierce flames: palette 0's
  entries 8-15 are BG3 palettes 2-3 (HUD, pause menu) and every other BG palette is
  taken in a stage (a swap there recolored the HUD and the pause menu).
  A cell's flame is left out at `$C5:1F28` only when the flames are on the field's layer and `$1152`
  bit 7; a pierce bomb's flames go through soft blocks, whose cell keeps `$1052` bit `$20` while it burns
  (`$30` -> `$2n`), so on BG1 over a BG2 field (World 1) a flame covered the burning block. Now a JSR
  (bank `$C5`, `explosions.SKIP_CODE`) also leaves out cells with bit `$20`: only the block burns there.
  Redraw pass: SB5 redraws explosion X when `($0EFC,X + 1) & 3` = 0 and a burning block (`$13D3` from `$1C` down) on the same pass:
  4 bombs at once = one pass of 1.2 frames, three half empty. `explosions.apply`: odd explosions 2 passes later (`$C5:1E81`), burning
  blocks 1 pass later (`$C5:444D` = `$1D`): 3-2's worst second 49 -> 54-55 fps, every stage gains.
* `$C5:441D` (A = cell): a soft block starts to burn as in a blast (a flame's `$C5:1E67`): `$1052` bit 4 off, 28 frames of pictures,
  then its item or the floor.
* A group 2 sound asked again in the same frame (4 bombs dropped / going off together) is sent once (`gs_sound`, `!DUP`; not while a voice plays): each request
  waits for the driver, 0.01 - 0.3 of a frame.
* `$C0:420A` (A = word or metatile id, `$AE` = cell) writes a field
  metatile: at `$C0:427D` `LDA $A6 / BNE` picks `$C0:42A4` (a tile word:
  A-2..A+1 into the 4 map words) or `$C0:42C0` (a metatile id: table
  `$047E + 4 id`), both ending with RTS; `$C0:42A3` is its RTL (a word
  in palette 0 with a tile < `$100` would be taken for an id). Items: `$C5:4557` (A = item, `$AE` = cell)
  draws item i as tiles `$07C + 4i .. +3` in palette 1 (set 0 archive
  `$5E`, index `$5D`, VRAM `$0800`; palette 1 = `$81:9094`, also set 6
  id 1), item ids: 1 fire, 2 bomb, 3 skate, 4 remote, 5 bomb pass, 6 wall
  pass, 7 vest, 8 clock, 9 1-up, `$0A` geta, `$0B` kick, `$0C` power
  glove, `$0D` pierce, `$0E` full fire, `$0F` mine, `$10` search bomb,
  `$11` boxing glove, `$12`/`$13` skull, `$14` heart, `$15` egg (a
  sprite). SB6 icons (`features/items.py`): `$10` = SB6's search bomb,
  `$0E` Full Fire without the ring (no pixel in entry 2). The items' border is palette 1 entry 2, animated by the
  palette task `$C1:09B0` (script table `$85:EDA1`, the items' script
  `$85:EDCF`: [frames, id]... 0 = loop; ids 1-5 = single colors at
  `$81:D756 + 6 (id - 1)`, `[$12, 1, color]`). Every step sets `$0351`
  (whole CGRAM sent, `$2C0` of the DMA budget): 1-frame steps cost fps.
* The egg (mount character 9, `[sheet $1A, row 2]`, Louie sheet at
  `$CA:0800`, raw): body = sheet tiles 6, 7 of rows 2-3 (OBJ `$86`
  16 x 16), shadow = tiles 8, 9 of row 2 (two 8 x 8, 11 lines lower at
  rest); its palette id is `$80:C40B + 9` and also `LDA #id / JSR $53EB`
  at `$C4:5078` (an egg out of a block) and `$C4:5140` (`$52` in SB5,
  `$51` now, `features/eggs.py`). It is a type 0 object in animation `$15`
  (script `$85:8825`: mappings `$40 $41 $42 $41`, 8/7 frames: a bob; type 0
  mapping ids are 1-based, `$85:8000 + 2 (id - 1)`, every one of 1-`$F7` in
  use). Lines 2-3 of sheet `$1A`: columns 0-5 character 2's animations, 6-9
  the egg, 10-15 empty. Now: SB6's idle loop in its own tables (`objmap`),
  given by `asm/bombers.asm` (`enemy_map` / `enemy_anim` `.egg`) to type 0
  objects in animation `$15`; 3 bodies + 4 shadows in columns 6-15.
* Bombs: 16 x 16 OBJ pieces of type 0 (animation 1 normal: mappings 1 2 3 2,
  12 frames: tiles `$10C`/`$10E`/`$120`; pierce `$128`/`$12A`/`$12C`; remote
  `$122`/`$124`/`$126`, 8 frames; ability `$40` (search bomb: chases the
  nearest rival within 3 cells, `$C5:16D2` / `$C5:2614` / `$C5:1710`, target
  `$0F7A`) `$EC` 30 / `$EE` 10 frames; mine `$12E`) from set 0 archive `$23` (index `$22`, LZ,
  `$CA:D400`, 96 tiles from OBJ `$0E0`, column pairs: archive tile
  `32r + 2c + line`; also stock OBJ sheet `$23`), OBJ palette 0 = set 0
  palette id `$58` (`$81:881A`): entries 1-4 used by the bombs only (OBJ
  flames 5-8 and 15, smoke 10-15, mine 1-3, 7, 14, 15; 9 only by SB5's remote
  and search bombs). SB6's pictures, blues in 1-4, a gray in 9 and a neutral
  outline in 14: `features/bombs.py`. Type 0 animation scripts: pairs
  [mapping, frames], 0 frames = restart, mapping 0 = nothing drawn, `$FF` =
  hold. Now: control bomb 1 2 3, magnet bomb `$100` / `$12E` / `$100` /
  `$102` (medium large medium small; script in `free_c5_sheets`, mappings 16
  17 rewritten), search bomb 4 frames of 8 x 8 pieces (mappings 11-14 in
  `free_c5_sheets`, 13-15 px up: SB5's float); the enemy death puff
  (animation 6) starts at its small smoke (8 x 8, moved to `$0FB`) and its
  last frame (mapping 23, `$102`) shows nothing; `$101`/`$110`/`$111`/`$102`/
  `$103`/`$112`/`$113` were theirs. The shadow (animation `$0A`, mapping 39:
  mounting a Louie and the Pink Louie's jump, `$1782` bit 1) lost its lower
  half `$0FB` and is drawn from its top left quarter `$0EB` 4 times, flipped
  (`bombs.remap`). Type 0 animations `$16-$37` / `$38-$59` are the Red /
  Green Louies' (object type 0 = `$80:C401[0/1]`, base `$1692`): their
  mappings (67+) count tiles from the Louie's page, not from `$0E0`, so the
  remap only touches mappings of animations 1-`$15` (it once cut pieces of
  the Red Louie's walk: QA `l_red_walk` and the mapping comparison).
* SB1's MIDIs (`assets/SB1 midi`, khinsider): melodic 8-interval n-grams
  of each voice of `assets/sound/sb1_w<n>_song.txt` against each MIDI
  track: W1 `level-1-3-`, W2 `level-2`, W3 `level-3`, W4 `level-4`, W5
  (1-6) `level.mid`, W6 `level-6`. After the Golden: `victory_load`, `JML $C5:02AB`, 450 frames later
  `$1031` = `$68` / `$1D1E` = 4 written directly (exit_task). Running type
  `0B` through `$C2:00D7` from our task ended it twice and hung SB5.
  Stages `$69` / `$6B` stay in the ROM (records unchanged) but nothing
  leads there.
* Bomber facing: `JSL $C4:3C24` (A = animation - `$1692,x`, Y = facing 1
  right 2 down 3 left 4 up, X = actor) sets `$1632` and the animation
  `$179A` + facing - 1. Stage start pose `$46-$49` (SB5 shows `$47` with
  `$1632` already 4); when play starts SB5 sets `$15` (front only). The
  animation base of a seat's state: `$C4:42EC` (input after standing:
  `$17E2` = 0; `$1782` bit 7 = on a Louie -> `$C4:4346`: base `$80:BB58`
  indexed by the Louie's character `$16C2 + seat + $0128`; bit 3 = carrying
  -> `$2E`; else 0 = walk). A Louie copies its rider's facing in its own
  routine (`$C4:5289`) and sets its animation (`$C4:547F`, bank-local);
  that routine runs from stage frame ~100 (the fade in). While an intro
  holds the pads (1-6: a rival walks in / the stands blink, `intro_pads`;
  1-7: the clown's intro, phase < 3, `start_up`, from the first frame the
  bombers exist, before the fade in) `hold_up` keeps each seat facing up in
  the stand pose of its state (`up_base`: on a Louie its riding animation,
  else `$46`) and `$17E2` = 0 (no idle), asking for a new animation only
  when `$079F` shows another one (one every frame cost 3 fps with 4
  players); death, getting on / thrown off a Louie, time up, victory and a
  carried bomb are left alone. Before: riders kept facing down in 1-7, and
  in 1-6 showed SB5's idle on a Louie (`$3F`/`$40`) through the stands'
  blink and got the pose on foot `$49` from `spawn_reset` (now `up_base`
  too). After the intro the players are free. SB5 starts play during the intro (~stage frame
  511, lights still out) and sets its idle `$15` (front): `start_up` turns it
  back to the pose up (`$179A - $1692` = `$14`), so nobody idles until the fight.
* Boss victory (1-6, 1-7): SB5 plays it with sound `$22` (`$C5:02D9`,
  stages `$67-$70`; `$21` elsewhere) = command 3 of the song in ARAM; after
  ZONE1-A that is set `$35` + song `$0E` (music id `$0F`, the boss music),
  whose command 3 is the boss victory ("major victory", ~433 frames). The
  SB1 lists of 1-6/1-7 hold only ZONE1's jingles (their command 3 is the
  normal clear) and have no room for its ~15 KB of samples, so
  `victory_load` (world1.asm, sb1_enemies.asm) requests music id `$0F`
  through `$C0:0CED` right before `$C5:02AB` (~80 frames of upload while
  the players stand; its command 1 is replaced by the victory a frame
  later). Calling `$C0:0E31` / `$C0:0E9C` directly instead (past the
  hooks of `$C0:0CED`) crashed into data at `$C0:C77C`.
* 1-6's type `0E` script (`42 j 03` boss jingle, `FD 0E 40 00 00`,
  music, `01`) is `42 06 00 01 00`: the music right after the stage
  intro jingle (`sb1_music.MUSIC_SCRIPTS`).
* 1-6's items like SB1 World 5 (`asm/world1.asm` item_task, from the
  rival's arrival): SB1 5-1's routine `$C4:3523` (SB1 ROM) places one item
  every 640 frames (`$0280`) while fewer than `$20` are on the field
  (`$0C91`), on a random free cell (`$C4:3B6E`, retried next frame), from
  the 16-entry table `$C4:3553` [1,1,2,2,3,4,5,A,B,C,D,9,9,9,F,F] (SB1 ids,
  pictures from `$C3:0870`: 1 bomb, 2 fire, 3 heart, 4 skate, 5 vest, 6
  1-up, 7 bomb with speed lines, 8 wall pass, 9 clock, A full fire, B
  remote, C kick, D boxing glove, E rice ball, F skull). SB5 places a
  visible item with `$C5:4557` (A = item, `$AE` = cell, 8-bit; `$145A` =
  item, `$1052` = `$10`, `$1152` bit 7, metatile `$047E` + 4 x item via
  `$C0:420A`, pushed on the `$4DF0` list). SB5 item ids (pictures checked
  in the 1-6 arena; 1-6 spawns only 2, 1, 3, `$0C`, `$11`, `$0B`, 5): 1 fire, 2 bomb, 3 skate, 4 remote (red bomb), 5
  bomb pass?, 6 wall pass (bricks), 7 vest, 8 clock, 9 1-up (Bomberman's
  head), `$0A` (power glove), `$0B` kick, `$0C` punch (blue glove), `$0D`
  line bomb, `$0E` full fire, `$0F` pierce?, `$10` mine?, `$11` boxing
  glove, `$12`/`$13` skull, `$14` heart, `$15` egg. Random number: `JSL
  $C0:1DEB` with A = n gives 0..n.
* Character abilities of CPU bombers (`$C4:01FE`): `$7D` = character
  (`$16C2 & $0F`, 0 for a pad bomber), `JMP ($C4:0205,X)`: entry 2
  (`$C4:029B`) puts soft blocks (`$C4:2161` -> `$C4:218F` -> `$C0:4383`,
  `$30` in the cell `$0FBA`, every `$28` frames, `$1029`) in front of the
  bomber; entries 1, 3, 5 = `RTS`, 4 `$0310`, 6 `$0459`, 7 `$04F0`, 8
  `$05D7`, 9 `$03F4`. A 1-6 rival as character 2 filled the arena with
  soft blocks drawn as the floor (the arena's soft block picture): the
  rivals are character 5 (`RTS`).
* 1-6's intro (SB1 World 5): `FF 7C 03 07 03 n` (`$C7:1D1E`, `$C7:1FC1`,
  `$C7:2294`, x 7 y 3) now puts the rival at (7, 1) in the stands'
  corridor; `FF 1A F6 07` starts `intro_task`: `$101F+4` = 0 (the rival
  becomes a pad-driven bomber, no AI) until the map is in (and, in `$6B`,
  the stands stopped blinking), corridor cells `$1052+$17/$27` = 0, then
  `intro_pads` (`$C0:0B54`, the main loop's `JSL $C04733` after the pad
  reader; objects run before the tasks, `$C0:0B44`) empties seats 0-3's
  pads and holds down on the rival's (`$31+4`) until `$1872+4` >= `$50`
  (7, 5); then `$101F+4` = 1, the corridor walls again and the closed gate
  (SB1's doors, BG1 map words) is queued. The type 01 script's `10 10`
  (16 random soft blocks, drawn as the floor: invisible) is dropped.
* Bomber death sound (Normal Game, `$C4:367F`): `LDA $101F,X / BNE` skipped
  group 3 id 1 for CPU bombers; NOPed: rivals die with SB1's death sound
  (`gs_sound` -> SFX `$60`), as in SB1. A death while R is missing (being
  restored after another group-3 voice) waits for it, up to 150 main-loop
  passes (`$0196`), instead of being dropped.
* Arena field = BG1, map at VRAM word `$3000` (32 wide; cell (c, r) TL at
  `$3000 + 64r + 2c`), BG tiles from word `$1000` (tile `$100`); an arena
  draws columns 0-14. 1-6 = theme `$28` (named by no SB5 script; only ops
  `0A`/`0B` write `$1B7D`) with set 4 archive / palette `$F0`: ids past
  SB5's tables, through `arc_entry` (`$C0:1B0E`, the archive loader
  `$C0:1B04`: A = id, `$0AE7` set, entry `[$C6] + 8*(id-1)` in bank `$E3`)
  and `pal_lookup` (`asm/bombers.asm`, the palette's word table + colors in
  `bulk`).
* SB5's VRAM queue (main thread): `$C0:0478` opens an entry (`$AE` = VRAM
  word address, header word `$0352` = mode, `$0084` = words, VMAIN `$80`),
  `$C0:0497` appends the word in `$A5`, `$C0:04AC` closes it (size, write
  offset `$0357`); all three start with PHX and end SEP #$30 / PLX, so call
  them with X 8-bit. Ring `$7E:8000-$BFFF` (entries are written straight
  past its end and the offsets masked with `$3FFF`): header mode, size,
  VRAM address, then the data. The NMI (`$C0:04E0`) sends entries while the
  scanline allows it (size < 8: CPU writes, else DMA channel 0). SB5 started
  an entry up to line 259 (`$C0:04F2`); the hack stops at 250
  (`pause.QUEUE_LAST_LINE`): the NMI must end before line 0, where HDMA is
  initialised (it writes HDMAEN 0 first and `$0AEA` at its end), else
  channel 7 runs uninitialised that frame (1-7's darkness, the pause panel:
  stray lines). SB5's bomber strips (`$C5:6AAF`) cost 1 KB of vblank per
  pose sent: a seat's frames-standing count `$17E2` = 0 runs SB5's "just
  stopped" (`$C4:43A4` -> `$C4:4318`, a new stand pose and strip) every
  frame; held seats keep it at 1 (`hold_up`, asm/world1.asm). QA:
  `OPS.hdmawatch` (HDMAEN turned on on a visible line). The NMI
  hook `stream_nmi` (`asm/bombers.asm`) runs before `$C5:6AAF`, which
  relies on channel 0's registers and on the vblank time left: a long DMA
  there corrupts the later transfers (flames, HUD).
* 1-6's stands (`stand_task`): fade to black through the INIDISP shadow
  `$0300`, the stands' BG1 map words queued (SB1 5-1's crowd / 5-8's stone),
  fade back; 1-7's electric
  fence (`asm/stage_anim.asm`): SB1 4-8 sends a second picture of 27
  tiles every 2 frames; the hack keeps the fence's tiles in one block of
  slots at the archive's end (29 tiles) and a task queues the frame due
  (entries of 256 bytes) every 2 frames. 1-4's soft blocks (SB1 4-4's
  bumpers, their lights turn): SB1 rewrites BG tiles 2/3/`$12`/`$13` (and
  6/7/`$16`/`$17`, the same bumper over a shadow) with 5 pictures, 3 frames
  each (`assets/stages/sb1_4-4_soft_anim.png`, from SB1's VRAM); the soft
  block's 4 tiles get their own slots and the same task plays them. The
  task's table (`[stage, frames held, pictures, VRAM word, size, first
  picture]`) is started by world1's op `FF 1A F6 05` (1-7) / `06` (1-4,
  1-5, 1-6). 1-6's crowd (SB1 World 5): SB1 swaps BG tiles `$20-$27` /
  `$30-$37` (4 blocks of 16x16) between 2 pictures, each block at its own
  pace: 16, 24 and 19 frames (the last two blocks together, the side
  columns); a stage can have several rows in the task's table, one per
  animation (`anim_groups`, `anim_stages` in `sb1_stages.STAGES`), each
  with its own counter.
* Flames' layer: an explosion cell (`$C5:1E77`) selects layer `$0F61`
  (`JSL $C007B8`: `$036F` = that layer's map base, `$C0:420A` queues the
  cell's 4 words at `$7F:0400-$0CFF`, sent by `$C0:42EB`); `$0F61` = 3 -
  `$1B7C` at the stage start (`$C5:1381`; 1 = BG1 over the field), or op
  `FF 79 n` (`$C2:16CD`, also `$1D1A` |= 2 when n != `$1B7C`). Flames are
  BG tiles `$010-$07F` (palette 2, tile n always in quadrant n & 3 of its
  cell, never flipped). SB5's stage `$10` put them on BG2 (`FF 79 02`; BG1
  held its clouds: `FF 21 01` scroll, `FF 42 01` drift, `FF 26 41 02 12`
  color math BG1 + half the subscreen), replacing the floor cell: on SB1's
  floors that showed SB5's grass and its shadows. Hack: 1-4 drops those
  ops (`world1.DROP_OPS`) and draws its flames on BG1 like 1-1; the
  animation task (`asm/stage_anim.asm`, once, 60 frames after its start:
  SB5's set-up `$C5:140D`, skipped when `$1D1A` bit 1, rewrites the end
  tiles `$010-$01F` 25-35 frames in, mixed with SB5's floor tile
  `$7E:35D3`, which showed as dots at the flames' ends; 256 bytes a
  frame; checked by `tools/flame_check.py`) sends the BG1 set to 1-4 and 1-5, and to the arenas (1-6, 1-7:
  field = BG1, flames on it) the BG1 set with its color 0 pixels taken
  from the floor cell (colors in palette 2 entries 5-10). One set draws
  one floor: in 1-7 a flame over a cell under a block hides SB1's shadow
  row there (the arena's most common floor cell is drawn instead).
* Burning soft blocks (SB1 stages): SB1 draws them on BG1 (tiles `$1C0-$1CA`,
  palette 7, 6 pictures of 12/10/8/6/4/2 frames); `sb1_stages` puts 5 of them
  (`assets/stages/<stage>_burn.png`, from SB1's VRAM) in SB5's 5 burning
  frames (palette 3).
* Stage `$17`'s type `06` script: `FF DF` (`$C5:4A94`, theme 5's version of
  `FF DD`; `$C5:4AB6` rewrites tiles `$12C-$12F`, the 1-5 borders): dropped.
* Stage `$10`'s type `06` script: `FF DD` (`$C5:49A1`) creates SB5's
  decoration objects; one (`$C5:49D7`) rewrites tiles `$12C-$12F` every
  ~100 frames (the SB1 pillars there turned into arches): dropped, with
  the clouds (see "Flames' layer").
* Stage IRQ (`$C0:F08D`, vector `JMP ($006D)`, `$033D` = `$A1`): line 0
  draws the HUD (TM `$16`, BG2 = its background: map `$3A` (`$3800`, 32 x
  64), scroll 0); line `$15` writes BG2SC = `$0369`, TM = `$030F` and BG3's
  scroll for the field; line `$17` BG2's scroll from `$0333`/`$0339` (low
  bytes of the NMI copies of `$031B`/`$0321`). BG12NBA is not split (0).
  In stage `$68` VRAM `$3400-$37FF` (BG1's lower screen, 32 x 64 map at
  `$3000`, never shown) and `$4800-$4FFF` were zero; BG2's HUD rows above
  line 21 come from the lower screen of its map (`$3C00-$3C5F`, written
  over -> garbage in the HUD), its upper screen `$3800-$3BFF` (the theme's
  margin pattern) is never shown in `$68`, where `$0369` is the clown's.
* 1-7's clown (`asm/sb1_enemies.asm` `clown*`, `features/sb1_enemies.py`
  `clown_bg`; SB1's boss: "SB1 2-8's clown" below): 23 pictures of
  `assets/enemies/sb1_2-8_clown_frames.png` (`tools/sb1_clown_frames.py`,
  drawn from SB1's own frame tables; row 1 = SB1's red flash palette) on
  BG2 below the HUD through the IRQ above, double-buffered: tiles
  `$340-$37F` (`$3400`) + map `$4800`, tiles `$380-$3BF` (`$3800`) + map
  `$4C00` (64 tiles each, 16 x 15 map words; a picture goes into the buffer
  not shown through the VRAM queue `$7E:8000` and `$0369` switches once the
  queue's read pointer `$0355` passed it); scroll `$031B`/`$0321`, hidden
  by `$030F` bit 1; colors in BG palettes 3 and 6 (`extra_pals` of
  "sb1_4-8"), a color = its normal and its red value (23 pairs). Pictures
  and both palette sets: 10 KB at `$C8:0000` (`free_c8_sheets`, put
  there by `clown_alloc` after `bombers.free_stock_sheets`; the code, in
  `music_fe` since 2-7's Sun Mask (`free_d6` was too small), is assembled first with that address). Body = enemy type 07
  (record: routine `clown`, empty mapping; its OBJ tiles / palette are the
  shots' and explosions', `assets/enemies/sb1_2-8_fx.png`, drawn by
  `clown_oam` into OAM slots 104-127 after SB5's builder, `JSL` at
  `$C0:0B5D`): placed on the clown's center every frame (`$C3:4CFC`); SB1's
  rules (states, tables, speeds, hits) run in its routine, contact kills go
  through SB5's `$C3:47C9` with the seat distances (`$0110+`) set to 0 for
  the seats touched. 8 hits (SB1 18); after a hit it is stunned `!HITT` =
  96 frames (as SB1), invulnerable `!INVT` = 192 frames (`!CINV`, `inv_tick`: no
  flame counts, also once it moves again) and blinks meanwhile with its white
  silhouettes (pictures 7-10, `!CWH`: no red flash), 4 frames on / off (a
  blink swaps BG2SC between the two picture buffers, no upload); SB1's own
  white flash after the stun (states `$14` / `$18`: N and white N in turns)
  shows as N meanwhile (`pic_tick`, `normal_of`), else it stayed white 9
  frames in 14. After the
  stun SB1's sequence ends in state `$0C` (crying, twice the speed toward
  the players for 128 frames); a hit during it (`!CHURT`) shows the hurt
  face D (picture 3) through the stun, other hits keep N. Below half its hits
  it keeps SB1's red colors softened (`hp_pal`; `CLOWN_RED` = 0.4 of the red over its own). The sinking shows every picture
  (the next one waits until the queue sent it). The body is never killed
  (SB5's enemy death sound / burst and, with `$1D50` = 0, the clear task's
  door are not wanted): the routine stops drawing it and starts
  `clown_win`, SB5's stage end as 1-6's after the Golden Bomber (`$C5:02AB`:
  `$1D1E` bit 0, type 0A script = win pose, sound `$22`, after `victory_load`), and `clown_task`
  ends the stage into `$1C` 450 frames later (the whole victory; `!CTIM` is a word, written 16-bit) (`$1031`, `$1D1E` = 4: what op
  0F does). `clown_stop` (stage over) puts `$0369` back but leaves BG2 off:
  turned on, BG2 showed its HUD map's upper screen over the fading field,
  where buffer 1's tiles now are (a screen of garbage at the end). The dark
  (SB1: subscreen BG2 subtracted, with a hole around the face): the fixed
  color (`$0315-$0317`, up to (20, 22, 10) in 24 steps, back in 8)
  subtracted from BG1, BG3 and the backdrop (`$0313` = `$20`, `$0314` =
  `$A5`) except inside color window 1 (`$0308` = `$20`), whose left/right
  per line come from HDMA channel 7 (`!CHT`, `$033E`/`$0AEA` bit 7): the
  HUD lines (0-20) and, once the face shows, an oval 88 x 104 around it;
  OBJ palettes dimmed in CGRAM alike (math reaches OBJ palettes 4-7 only),
  For pictures 0-10, `clown_packets` prepares both VRAM buffers at build time.
  The 22 pairs of streams contain the 8-tile groups and mirrored map rows. The reader
  in `asm/clown_packets.asm` publishes each complete entry to the queue before
  wrapping its write pointer. This avoids decoding the face during a hit.
  Pictures 11-22 still use the moving floor cutoff in `loadpic`.
  Stored form (`clown_bg`, which the build draws back with `clown_draw` and compares with
  the sheet): every picture is symmetric, so only its left half is kept
  (the right one = the same tiles flipped) as a first column per tile row
  and a word per cell (format, palette, tile); a tile used by several
  pictures is there once (407 tiles); pictures 11-22 (sinking) are not
  stored: picture 6's cells 1-12 rows lower, cut at row 14; the white
  silhouettes 7-10 keep one bitplane (8 bytes a tile) sent to all four
  (color 15); a tile whose plane 3, or planes 2 and 3, are the same on all
  its pixels is kept without them (24 / 16 bytes). The order of the colors
  in the two palettes (`CLOWN_SLOTS`, some colors twice) was searched to
  make that happen most (`tools/clown_palette.py`: 8360 of 10688 bytes).
  What did not pay: rotated copies (2 tiles of 401; the PPU cannot rotate a
  tile), SB5's LZ (about the same bytes, but far too slow to decode during
  the fight). Picture 6 has 67 half tiles for a 64-tile buffer: its 3
  emptiest (9 pixels a side in all) are left blank.
  colors SB5 writes meanwhile (the start blink's restore `$C1:0035` every
  frame) taken as the new originals (`obj_watch`). Players face up
  from the stage's first frame to the end of the intro (`start_up`) and their pads are held (`intro_pads`, `$7F:E019` =
  `$A5`) during the intro and the death. Started by `FF 1A F6 05` (with
  the fence). Music: SB1's boss song converted from SB1's driver
  (`sb1_boss_song.txt`), no SB5 boss jingle.
* Boss stages: `$C5:3A2D` skips SB5's stage tasks (`$C4:221D`, `$C5:024D`,
  `$C5:0000`, the clear task `$C5:3B4E`) when `$1D1A` = 8; stage `$68`
  without its rival runs them (`$1D1A` = `$40`). Op `FF 7C slot x y char`
  (`$C2:16E6`) = `JSL $C43C60` (boss start: the rival's AI task `$C4:007B`)
  then the rival set-up. Op `10 n` (`$C2:0C32`) = `$0E1F`, the soft blocks
  scattered at random (`$C5:0160`, map id 2 at `$7E:2400`, unless `$1D1A &
  $0C` or `$0E24`); SB5's arenas have `10 10` in their type 01 script.
* Enemies alive `$1D50` (+1 `$C3:050B`, -1 in the death routine
  `$C3:0649-$065A`). The clear check is a native task `$C5:3B4E` (started by
  `$C5:3A58` `JSL $C020A1 / dl`): `$1D50` = 0 -> `LDA #$0D / JSL $C200D7`
  (type `0D` scripts), then it becomes the portal processor `$C5:3B60`.
  Poking `$1D50` = 0 in a test clears the stage (the enemies stay).
* Portal queue `$7E:4DA3` (5 slots, `$FF` free; state `$41`/`$42` from
  `JSL $C20372` with op `$11`'s first operand; x `$4DA8`, y `$4DAD`). Op
  `11 label x y` (`$C2:0C38`) queues; the processor waits while the cell has
  `$1052 & $E0` (soft block) or `$1152 & $C0`, then creates the portal
  (object `$04FF` = 6, `$04A0` = `$26`), SFX group 2 `$33`, archive set 3
  `$63` (its beam tiles, OBJ `$160+`, `$D6:CAA7`). Op `12 x y`
  (`$C2:0C67`): sum of seat + 1 of the bombers on the cell -> `$0373`,
  `JSL $C174D1`. Player cell = (`$182A`+8)>>4, ((`$1872`+8)&`$F0`)>>4.
* Object kinds (`$C2:265C`, A = kind, DBR `$80`): 10 bytes at `$80:CDE0 + 10*(kind-1)`, pointer built at
  `$C2:26AF` (`$C9/$CA`): [0] draw group -> `$03D7` (`$38` = y-sorted with the bombers, `$48` SB5's floor
  objects, drawn after = under them, `$10`/`$20` others), [1] set (`$0AE7`: archive / palette set), [2] OBJ
  palette slot mask (`$0348`), [3] palette id, [4] archive id, [5] `$04A0` (low nibble -> type `$04FF`), [6]
  first animation, [7] 0, [8-9] object script (bank `$80`). Returns the object slot in A (carry set: none);
  `$199A,slot` = the object, its x / y `$055F` / `$05BF` (screen: `$C0:1F78` from cell `$1D28`/`$1D2A`,
  back with `$C0:1FE2`). SB5's portal = kind `$41` `38 03 30 3D 63 26 01 00 1A D5`; object script
  `$80:D51A` waits for its first animation's end (timer `$FF`), sets animation 2 and `$80:D525` marks the
  cell a portal (`$1152` bit 6). Stepping on it (`$C4:2C30`): `$1D1E` bit 0, `$1CC8` = seat | `$80`; the
  portal object runs its root's (`$037C-$037E` when made) `0C` test ~200 frames later, `0B` if it passes.
  Archive / palette sets 2, 7, 9, 10, 11 are null in SB5. Hack (World 1, `features/portal.py`,
  `asm/world1.asm` portal_task): SB1's portal at the middle cell, own kind (set 7: archive / palette 1,
  6 OBJ columns, slots 3-7, group `$48`, type 6 animations `$70` appear / `$71` open through
  `asm/bombers.asm` enemy_map / enemy_anim) made after the clear once the cell is free.
* Soft block scatter `$C5:0141` (op `10 n`): `$7E:2700` per cell, `$80`
  wall (`$1052` is filled later), `$10` kept clear (`$C5:01B4`: row 12, each
  enemy's cell, the 3x3 around each bomber, offsets at `$80:8A7A`), `$90`
  soft block placed; `$0E1F` blocks go to random cells without `$F0`. Hack:
  `c5_reserve` at `$C5:0171` (`JSR $01B4`) -> `e4_reserve` also keeps clear,
  per seat, the shortest straight run of 1-4 free cells with a free cell
  beside its end (bomb on the start, hide around the corner: safe for any
  fire range); 1-2's lower-left corner (extra walls) needs 4. Then
  `shield` (same file) walls each seat's pocket in: from the seat's cell it
  walks up to 6 steps through cells kept clear (`$10`, no `$80`) and puts a
  soft block (`$7E:2400` = 2, `$7E:2700 |= $90`, one of the `$0E1F` random
  ones) on every free neighbour of the pocket, so no enemy can walk in
  before the seat bombs its way out (only while the scatter runs, `$1D1A &
  $0C` = 0). `coop4_check.py` checks it on the CHAIN stages ("shut in": every
  free edge cell of the pocket is a soft block, no enemy starts inside).
* Soft blocks are random each play (`$1052` = `$30`, walls `$80`); the
  collision map is filled ~50 frames after the type `04` scripts. Items:
  `$145A` + cell. RNG: `JSL $C01DC4` (A = random byte).
* Native tasks: `JSL $C020A1` + inline `dl routine` registers one (called
  every frame by the runner, M/X 8-bit); it returns one byte past the `dl`
  (SB5's callers put an `RTS` there that never runs: leave a filler byte).
  `JSL $C021CE` ends the current one.
* Script op at `$C0:1171` (stage records' music entries): set + song from
  the table `$80:8655` (3 bytes per id) straight into Hudson's driver; it
  returns with M/X 8-bit.
* Enemies: one routine `$C3:4B5A` for all (type `$16C2,x`, cell `$16AA,x`,
  facing `$1632,x` 1 right 2 down 3 left 4 up, HP `$1662,x`); flame test
  `$C3:49EC` (Y = cell): `$1052 & 4` = flame (`& 7`: 7 center, 5
  horizontal arm, 6 vertical; walls hit by flame `$83`, bombs `$50`), then a hit costs 1 HP and gives 180 frames
  (`$085F`) of grace; 0 HP -> `SEC` -> death `$C3:4D1C`/`$4D41`. Knights
  (type `$08`, SB5 1-11 = `$17`) have 4 HP (type record byte 14, `$C3:00DA`; the hack: 2). Hack: `knight_hit`
  (`asm/world1.asm`) skips the hit on 1-5 only when a knight stands on an
  arm along the way it faces and the center is ahead (checked every frame:
  a knight turned away mid-explosion is hit); 1-5 keeps only its two knights (SB1 6-4).
* Enemy type records: 16 bytes at `$C3:005C + 16*(type-1)`, 15 copied to
  `$1D41+` by `$C3:0000` (`[arc, pal, slot mask, T|flags, first anim, ...,
  routine24 ($C3:4B5A), data16, ...]`): set 8 archive (OBJ tiles, LZ; tile
  2i = VRAM tile i of a 16-tile row, 2i+1 the one under it, 32 per page),
  set 8 palette (16 colors), palette slots `$38` (3-5: at most 3 enemy
  palettes at once), object type T (7 for walkers), animation base `$1692`;
  a walker shows base + facing - 1. Stage use of types (`A2 x y type`):
  01 `$0D/$0E`, 02 `$0F/$12`, 03 `$13/$14/$16`, 04 `$10`, 05 `$11/$12/$16`,
  06 `$14`, 07 `$18-$1B`, 08 `$15/$17`. T 7: animations 1-`$27`, mappings
  1-`$D5`.
* Hack (`features/sb1_enemies.py`, `tools/sb1_enemy_frames.py`): types 02,
  03, 06 = type 01's record with SB1 2-1's spring head / pot / clown face
  (archives 4, 5, 8 and palettes 2, 3, 6 of set 8 rewritten; T 7
  animations `$60+` and mappings `$D6+` in `objmap`, read through
  `enemy_anim` / `enemy_map` in `asm/bombers.asm`; these three are mapping
  page 1: a second table with the same ids, chosen by `enemy_map` when the
  object's animation is `!ENANIM2` or above) and SB1's routines
  (`sb1_spring` / `sb1_pot` / `sb1_face`, `asm/sb1_enemies.asm`, below);
  1-2 (`$11`) places 2 springs, 2 pots, 2 clowns on SB1's start cells (SB1 has 4 springs: 8 enemies dipped to 44 fps with 4 players)
  (`STAGE_ENEMIES`). 1-4 (`$10`) places 3 of SB1
  4-4's 4 UFOs, its bomb robot and 2 of SB1 4-2's horned robots instead of
  SB5's 2 tanks: types `$35` / `$36` (placed by no SB5 stage; they share set
  8 archive and palette `$31`, one sheet) and type `04` (SB5's tank, only in
  `$10`: archive 6 rewritten, its 32-color palette 4 freed); the three share
  palette `$31` (pal group `w14`, 27 colors merged to 15: 1 enemy OBJ slot),
  mapping page 2 (`!ENANIM3`), routines `sb1_ufo` / `sb1_bot` / `sb1_horn`. Type 05 = SB1 3-6's
  chameleon (1-3 = `$18`, 7 of them): record routine `chameleon`
  (`asm/chameleon.asm`, built after the characters by `sb1_enemies.chameleon`). Actor routine pointer =
  record bytes 9-11 (called through `JML [$A5]`, X = actor, M/X 8-bit, RTL).
* SB1's 2-1 enemies (SB1 ROM, scene `$08`, objects `$1000+$40*n`, list from `$0F40` linked by `+$06`;
  `$00` routine24, `$08` animation (+1), `$0B` entries, `$0C` entry, `$0D` frames left, `$0E` priority,
  `$0F` tile slot, `$10-$11` x (sub, px), `$13-$14` y, `$16` direction table (4 animation words, bank `$18`),
  `$19` speed, `$1E`/`$1F` palette add, `$20` direction 0 up 1 right 2 down 3 left, `$21` timer, `$22`
  direction of the animation shown): create (stage list, cell center `(x & $F0) | 8`, `$20` = 2) ->
  init (`$16`, first animation, `$21`, `$22` = `$FF`, `$19` = 0) -> routine: brain, flame `$C6:0BDE`,
  contact `$C6:34FC` with `$40` = `$0C0C` (a player within 12 px both ways dies), draw `$C6:2576`.
  Spring head `$C6:6428` (brain `$C6:3947`, table `$C6:7D1B`, animations `$C6:4386/43A7/43C8/43E9` by
  direction: 8 entries, 5 pictures, frames 16 3 4 6 8 6 4 3), pot `$C6:653A` (brain `$C6:37B0`, `$21` =
  `$40`, `$C6:448A`: 8 pictures x 9), clown face `$C6:7181` (brain `$C6:3774`, `$21` = 3, `$C6:4AFC`: 13
  entries, 8 pictures, 21 7 7 7 7 7 21 10 12 10 21 13 12). Animation = [count] + [frame24, frames]; frame
  = [count] + [dx, dy, slot, tile, attr] (`$C6:25EA`, see `tools/sb1_enemy_frames.py`); `$C6:2814`
  restarts it (every turn after a step, even to the same animation). Way shut `$C6:3495` (`$42` bits of
  the cell word at `$0916 + 64 * row + 2 * column`, `$80` wall, `$40` soft block, `$20` bomb; tested
  cells `$C6:1562` up (x, y - 9), `$15CE` right (x + 8, y), `$1586` down (x, y + 8), `$15AA` left (x - 9,
  y)): `$E0` for spring and face, `$A0` for the pot (it walks through soft blocks). Step `$C6:360E`:
  speed table `$C6:36BB` (speed 0 = `$80` = 1/2 px), first 1 px toward the column's (row's) center, then
  `$C6:34BD`: another listed object within 16 px both ways -> position back, a random direction equal to
  its own or the way shut -> turned around, carry set (no animation update). Brains: spring = way shut
  -> nearest live player (`$C6:39C0`, P1 / P2 by |dx| + |dy|) -> across toward it (`$C6:35EA`
  right / left, `$C6:35FD` down / up; in line = quarter turn clockwise), taken if open, else quarter turn
  clockwise; pot = `$21` - 1, at 0 on a cell's center (`$C4:23F7`) `$21` = 16-79 and a random direction,
  way shut -> random direction; face = way shut -> `$21` - 1: not 0 = turn around, 0 = quarter turn
  clockwise and `$21` = 3-6. Death `$C6:33C0`: 32 frames standing, palette `$0E` every other frame.
* SB1's 4-2 / 4-4 enemies (objects as above; creates in the stage lists at `$C3:0Dxx`, a create sets `$1A`
  extra hits, `$20` = 2; init sets `$16`, `$19` speed, `$21`, `$22` = `$FF`, `$3D` score rank): UFO (4-4)
  `$C6:74C5`, table `$C6:7DA3` (one animation `$C6:5842`, 4 pictures x 12), `$1A` = 1, `$21` = 1, `$1C` =
  `$E0`, brain `$C6:383A`: on a cell's center (`$C4:23F7`) or at a shut way, nearest player (`$C6:39C0`);
  `$21` = 0 -> `$21` = 1, straight on; else `$21` = 0 and across toward the player (`$C6:35EA` / `$35FD`) if
  open and not in line, else straight on, a quarter turn clockwise if shut. Bomb robot (4-4) `$C6:5FDE`,
  table `$C6:7D13` (up `$41BE`, right `$41CF`, down `$41E0`, left `$41F1`: 4 pictures x 1 frame), `$1A` = 4,
  `$19` = 2, `$21` = `$40`, the clown face's brain `$C6:3774`. Horned robot (4-2) `$C6:5A34` (create
  `$C6:59F8` area, init `$C6:5A0A`), table `$C6:7D03` (up `$3E7E` 3 pictures x 2, right `$3E8F` / down
  `$3EB8` / left `$3EE5` 6 pictures 16 3 3 3 3 16 ...), 40 px wide sideways, brain `$C6:3ADF`: for P1, P2
  (`$C6:3B64`): a live player within `$0C` across and `$50` along the axis it goes on (`$C6:359F`), else
  the other axis; the way toward it (`$C6:35E2`) unless that is behind it or shut -> taken; seen -> on the
  center across its way `$30` + 1, at `$20` speed + 1 for that step (`$30` stays `$1F`), else no step;
  not seen -> `$30` = 0, straight on, at a wall `$C6:3807` (the face's turn). Speeds `$C6:36BB` (32 bytes
  each, 4 directions x (dx, dy) words): 0 = `$80`, 1 = `$100`, 2 = `$180` sub-pixels a frame. Flames
  `$C6:0BDE`: `$1A` > 0 -> `$1A` - 1 and 32 frames (`$1B`) blinking. The 4-2 yellow saucers that open are
  `$C6:6202` (table `$C6:7DAB`), the dark ones that hide `$C6:7C94` (pot brain).
* Hack, SB1 2-1's enemies (`asm/sb1_enemies.asm` `sb1w`): stop-watch -> `$C3:4C13`; else SB5's
  `$C3:4B7B` (contact, flames: SB5's rule, |dx| and |dy| < 8 (`$C3:47C9`), not SB1's 12), SB1's brain and
  step on SB5's coordinates (SB1's - 8: centers at `& $0F` = 0; `$1812`/`$185A` the sub-pixels), the
  other enemies = actors 5-`$198C` with `$16C2` != 0, alive; masks `$E8` / `$C8` of `$1052` (SB5's
  enemy mask, without `$20` soft blocks for the pot), SB5 facing from the direction, then `$C3:4CFC`.
  Bank `$C3` RTS routines are called by pushing `$4B79` (the RTL at `$C3:4B7A`) and the return address.
  Animations: kind's first + facing - 1 (`$C0:11EC`). Sheets from SB1's tables (32 x 64 cells; SB1
  piece (dx, dy) = SB5 piece (dx, dy - 1)), cut on the grid that needs the fewest new tiles, then into
  16x16 pieces (`_cover` / `_kind_big`) within the OBJ pages the 8x8 cut takes: about 2 sprites per enemy
  instead of 6-10 (with 4 players and 8 enemies `$C0:152E`, the OAM builder, made the main loop miss
  every other frame). Pot and clown share one OBJ palette (set 8 palette 3, `pal` in `KINDS`, 25 colors
  merged to 15 by `_group_colors`; the clown's palette 6 keeps SB5's colors, unread): with 4 players 1-2
  needs stage, 4 bombers and the Louie palette (an egg appears only if a slot 3-7 is free,
  `louie_egg_ok`), which leaves 2 slots for its enemies.
* SB1's chameleon (SB1 ROM, scene `$15` = 3-6, objects `$1140+$40*n`): walk state `$C6:69FB` (timer
  `$30` = 192-255 from `$C6:69ED`, form `$31`: 1 frog, 0 bomber), change `$C6:6AE3` -> `$C6:6B29`
  (standing, `$C6:6B64`): `$36` = 32 frames, then the 32 entries `[frog?, frames]` of `$C6:6BFC`
  (read backwards when it becomes a bomber), each switching palette `$1F` / tile base `$0F` (frog: own;
  bomber: P1's or P2's palette at random and the players' tiles, `$C4:293B + 2*dir`) and the animation's
  first frame. Seen in Mesen: 63 frames as before, new 1 / old 3 x3, new 1 / old 2 x3, 1 / 1 x3,
  new 2 / old 1 x3, new 3 / old 1 x3, new 32, then it walks (143 frames). A flame (`$C6:0BDE`) kills a
  frog or a changing chameleon (`$C6:33C0`); a bomber blinks 32 frames (`$C6:6A93`, palette `$0E`) and
  changes back into a frog.
* SB5 enemy details used by `asm/chameleon.asm`: `$C3:4C13` is the stop-watch routine (enemies frozen
  by `$0E20/$0E21`): contact and flames (`$C3:4B7B` with `$1FF3` = `$FF`) without moving, and
  `$0800,obj` = 0; `$0800,obj` = script steps per frame (1 at creation `$C0:132D`, 2 for a walking
  bomber); `$15A2,x` bit 2 skips the walker's flame test (`$C3:4BB2`); a flame death sets `$15A2` bit 7
  and the actor routine `$C3:4D0E` (`$C4:2374`). Main loop `$C0:0B4A` clears `$03D3`, `$C0:0B59` builds
  the OAM and sets it: the NMI sends the OAM (`$C0:14F9`) only when it is set, so a DMA done in the same
  NMI only when `$03D3` != 0 matches the OAM shown (`cham_nmi`).
* Hack, chameleons (`asm/chameleon.asm`): frog walk (`$C3:4B5A`), change (`$C3:4C13`, FLICK = SB1's
  table without its final 32 standing frames), copy walk (`$C3:4B5A`; a flame kills the copy too, unlike
  SB1). The copy is drawn only with the pose whose tiles are in its half (`HLOAD`), the frog until one is.
  The copy: a live seat at random, its character's walk 01-04 by
  facing from CTAB (per character and facing `[frames, mapping24, source24, columns]`; poses streamed
  for the players are reused, the others are cut out of the animation's strip: the columns its pieces
  use, renumbered, checked pixel by pixel; at most 5 columns), tiles in a VRAM half of its own (OBJ
  pages 12-15 = tiles `$180-$1FF`, 8 halves of 8 x 2 tiles, owner `$7D` set by the first chameleon:
  1-3's static sprites end at page 9; co-op's `lend_pages` only lends `$7E` pages), at most 3 pose DMAs
  queued per frame, sent by `cham_nmi` (JSL at `$C0:F41D`, then the bombers' `stream_nmi`); the
  player's palette slot; own script held (`$07A0` = `$FF`). `cham_hit` (JSL at `$C3:4D41`, then
  `gs_enemy`) restores the own slot of one killed outside its routine. Checked in Mesen frame by frame
  (Bomberman = cut poses, character 1 = streamed poses): no frame with the wrong tiles.
  Unseen copies (fixed): the OAM builder (`$C0:146F`) skips an object whose mapping id `$049F` is 0 (and
  one whose blink count `$085F` is odd). `$C3:4C13` is SB5's stop-watch routine: after the contact /
  flame test it blinks the enemy by clearing `$049F` on the frames its table (`$B934`, by `$0E20` and the
  frame counter `$0069`) says; with no stop watch running (`$0E20` = 0) it still reaches that table, so a
  changing chameleon was blanked every few frames, and a copy whose change ended on such a frame walked
  with id 0 (its script is held) until it turned: up to 35 frames unseen. `show_copy` now puts the frog's
  last id (`$1E7E`) back when `$049F` is 0 and no stop watch runs. `tools/qa_check.py chameleons` checks
  every chameleon has sprites on its spot every frame.
* Stage field (BG2), type `02` script `2A n 27 n 0A map theme` (set 4):
  op `0A` (`$C2:0BED`, `$1B7E` map, `$1B7D` theme; `$C0:3550`/`$357B`).
  Map m = 16 x 13 metatile ids (LZ, row 13 = 0) at the first 24-bit
  pointer of the list named by the 3 bytes at `$D0:A000 + 3*(m-1)`. Theme t:
  metatile table at word `$D0:0000 + 2*(t-1)` (bank `$D0`, 4 BG2 words TL TR
  BL BR per id; table size = up to the next theme's), collision table at
  word `$D0:8000 + 2*(t-1)` (`$80` wall, `$30` soft, `$00` floor per id).
  Id 2 = the soft block scattered at random; a burnt block shows the map's
  id again. Burning frames: tiles `$126`, `$122`, `$11E`, `$11A`, `$116`
  (4 each) in palette 3, ~8 frames apiece; flames = tiles `$050-$07B`
  palette 2. Set 4 archive n = BG tiles from `$100` (LZ; theme 2 `$1600`
  bytes), palette n = CGRAM `$20`/`$30` + 80/64 colors (palettes 2/3-6).
  Theme 2 = stages `$0F`/`$10`, 5 = `$15-$17`, 4 = `$13`/`$14`. Stage
  `$10`'s type `06` script draws SB5's clouds on BG1 (`FF 8D DA 04`,
  `FF 8D DB 04`, set 4 arrangements).
* Hack (`features/sb1_stages.py`, pictures from `tools/sb1_stage_assets.py`):
  1-4 (`$10`) = SB1 4-4, 1-5 (`$17`) = SB1 6-4: new map, metatiles,
  collisions, archive and palette for themes 2 / 5 (5's tables are new
  ones in bank `$D0`, 33 ids); SB1 draws its stages on BG1 in 16x16-tile mode, 17
  x 13 entries (walls 2 wide): SB5 column c = SB1 column c + 1. SB5 shows
  BG2 8 pixels to the right (column 0 at screen x 8): screen x 0-7 is the
  right half of column 15 wrapped around, so that half gets SB1 column 0's
  right half (`wrap`, 1-4 / 1-5 / 1-6). 1-5's hard blocks blink like SB1
  6-4's (SB1 swaps BG tiles `$14`/`$15`: light off 16 frames, lit 32;
  `asm/stage_anim.asm`, op `FF 1A F6 06`). 1-7
  (`$68`, boss arena: `2A 1B 27 1F 0B 27 0C 8F`, op `0B` = theme, `0C` =
  map + draw without soft blocks; theme `$27`, archive `$1F`, palette `$1B`
  are shared by all arenas `$67-$73`, `$9C-$9F`) = SB1 4-8: its script now
  names archive / palette 4 (freed slots) and theme 4, whose tables are new
  ones in freed bank `$D0` room (`free_d0_maps*`).
* Stage intro text (task `$C5:0CD9`, `$0D` <= `$102F` < `$67`): set 4
  arrangement `$E0` centred on column `$10` (`JSL $C00000`), digits = set 4
  `$EA + digit` at columns `$11`, `$15`, `$16` row `$0E` (`JSL $C00009`) from
  the decimal word `$80:8A8A + 2*$102F` (1001 = "1 - 01"; split by
  `$C0:4672` into `$1CB6-$1CBA`). Font = BG3 set 3 archive `$4D` (LZ, VRAM
  `$5400`, tiles `$80-$F6`: digits, PAUSE!, ZONE `$A6-$AB`, START, TIME,
  HURRY UP!). World map label "ZONE" + digit: BG3 tiles 1-8 / `$11-$18` +
  `$0A`+ of set 3 archive `$0D` (raw, `$E3:D110`).
* Hack (`tools/sb6/features/world1.py`, `asm/world1.asm`): the stage
  intro and the pause read STAGE w-s: archive `$4D` re-packed in `bulk`
  with S T A G E (8 x 16, `features/pause.py` LETTERS) in tiles
  `$A6-$AA` / `$B6-$BA`, arrangement `$E0` = "STAGE  -" (8 wide, in
  `free_e2`), placed with the digits by `intro_label` (`asm/pause.asm`,
  `JSL` + `BRA` at `$C5:0CEB`: centred on column 16, the stage without
  its leading 0; SB5's digit arrangements `$EA+` are 2 wide, digit +
  blank, so the world digit's blank covers `$E0`'s dash and the dash is
  drawn again after it as set 4 `$C6` = "-" + blank, the slot of the
  freed Password arrangement; a 1-wide arrangement hangs `$C0:0009`); "WORLD" on the world map label (archive `$0D` tiles
  redrawn in place); World 1 = `$0D`, `$11`, `$18`, `$10`, `$17` (1-1..1-5, one door
  each: op `FF 1A F6 n`, the door hides in a random soft block, picked by a
  native task once the map is in), then bosses `$67` -> `$69` (1-6) -> `$68`
  (1-7) -> `$1C`. 1-7 has no rival (its `FF 7C` root and the portal root
  are dropped, so is `10 10`, and the World 1 door root): the clown (type 07
  at 7, 4); its routine ends the stage into `$1C`. A cleared stage's end stores
  the stage it leads to in `$1046` (`stage_last`, `$C5:3ADC`), so the map
  (and a reloaded save) opens 1-7 after 1-6.

## World 2 (`tools/sb6/features/world2.py`, `asm/world2.asm`)

* Chain (`world2.CHAIN` + `world2.BOSSES`, wired by `world1.chain`: doors, portal, numbers 2000 + n): `$1C $23 $24 $27 $25 $26`
  = 2-1..2-6, then 2-7 = `$6A` (a boss record, as 1-7's `$68`), then `$2B`. SB5's other zone 2 stages (`$1D-$22`) are left out:
  `$20` / `$21` place their soft blocks from a fixed list (`$0E24` set, no random scatter), and P3 / P4 have no safe start on
  any of them; their maps `$11-$16` are freed (`free_d0_maps11`). ZONE2's markers (`$C21070` index 1) list only these
  seven, at SB6 Unity's world map positions.
* Enemies placed by `world2.ENEMIES` (`A2 x y type`): `$1C`, `$23`, `$24`, `$25` (SB5's had starts within 6 cells of a corner).
* Magnets (2-1): theme 7's ids 28-31 (collision `$80`, hard) = facing right / down / left / up, tiles `$165-$174` of set 4
  archive 7, palette 5, SB6 Unity's 2-1 tiles 155, 156, 157, 154 (`assets/world2/magnet.png`, its ten colors are the palette's). A resting bomb on the side a magnet faces, in its row / column, 2+ cells away, with a clear way,
  gets SB5's kick toward it (`sm_pull`, from `mg_rest`). A flame reaching a magnet turns it a quarter clockwise
  (`w2_magnets`, a task started by the stage's `FF 1A F6 08`; a blast's arm ORs 3 into a hard cell's `$1052` and SB5 never
  clears it: the task does, and counts one turn per blast, 40 frames); the metatile is redrawn with `$C0:420A` and kept in
  `$7E:2400/$2500`.
* Bomb enemy (type `$0B` = SB5's type `$02` of its 1-3: record, tiles and colors captured by `world2.capture` before the SB1
  enemies replace them; tiles redrawn with the statues' palette, set 8 palette 9): `$C3:0F09` walk timer over, 50% ->
  `$0F1E` transformation (animation `$0A`), `$0F4B` bomb (animation 9, fuse `$40`), `$0F7C` explosion (`$C5:197A`, fire 4,
  owner = its actor), `$0FA3` hidden until its cell has no flame, `$0FC7` back (animation `$0B`). `$15A2` bit 2 = no flame
  test (`$C3:4BB2`): `w2_safe` sets it at `$0F1E`, `w2_back` clears it at `$0FE0` (SB5: from the bomb to `$0FB8`, where the
  last flame of its own explosion killed it).
* World 2's music (`w21sb2` - `w27sb2`, since 2026-12-13) = SB2's own songs from its sequences and samples: "SB2's songs on SB5's driver" below.
  2-1's scripts load / play music id 6 instead of 7 (`ZONE2_SCRIPTS`), so that `sb1m_song` uploads the list. The map driver
  (`world_map.sound`) reads the samples it shares from the lists. The converted versions `w21m` - `w27m` (MIDI or DSP log) are kept unused.
* 2-1's exit (no portal drawn): cells (6, 0)-(8, 1) are SB6 Unity's Door2-1 (`assets/world2/door.png`, palette 6, tiles after
  the magnets', theme 7 ids `$20`+, collision `$80`). The clear op starts `w2_gate` (`asm/world2.asm`): 60 frames, Exit Open,
  60 frames, half open + Gate Opening (2-2's slide sound, below), 11 frames, open and cell (7, 1) floor (EndStageGate, with the
  two sounds of 2-2 as the owner asked); `portal_task`'s door is that cell, it makes the
  portal there with the kind `GATEKIND` (type 6 animations `$72/$73`, one piece off the screen). The sound (Exit Open.mp3) is
  clip 5 of 2-1's voice record (`voice_sfx.GATE`, `vs_gate`), asked as group 2 `$33` with `$7F:FB14` = 3 (load) / 2 (play).
* 2-1's voices ("start", "good"): ring `$C998`, 552 blocks with part B, every clip whole.
* SB5's stage `$1C` grows side crosses on an explosion's arms (a seat's bomb too, same in the build before World 2's
  changes): SB5's own, kept.
* A resting bomb's pull has a 45 frame wait (`$7F:FB2C`, low 7 bits) and none into a cell someone stands on: kicked into an
  enemy every frame, each kick's sound (an SPC handshake) cost 15 fps.
* Toy stages (`$24-$26`): SB5's kicked soft block (Yellow Louie; `$80:C21C` = `18 2B 2D`) takes a 32-color OBJ palette (two
  free slots; with 4 players and a Louie none, so no kick); now `13 2B 2D` and set 4 palette `$2B` = its second row only.
* 2-2 = SB5's 2-8 (`$23`, map `$17`, theme 8, set 4 archive 8). Its soft blocks are list 3 of `FF F1` / `FF F4` (pointer
  table `$C2:39D6`, entry 3 `$C2:39DF`: cells, 0 = end; map id `$4F`, the vents that rekindle; at most 32, `FF F4`'s slots):
  `world2.VENTS` shuts the four corners in, `MAP2` opens P3's / P4's. `coop4_check.FIXED` judges its starts on the map itself.
* 2-2's OBJ palettes: SB5's ember (type `$0B`'s record in type `$10`'s slot, tiles in set 8 archive `$12`) and flame (`$0C`,
  archive `$0E`) in one (set 8 palette `$0C`, 18 colors merged to 15, `world2._fires`); the Gurorin and the boiler's door
  (object kind 6 = `$C0:CE12`, T 3 mappings 3, 2, `$21`, `$22` = the first 4 pictures of set 4 archive `$2C`) in the other (set 8
  palette `$32`): the door's pictures go first in the Gurorin's archive `$32` (`sb1_enemies.PRE`, 16 tiles) and `w1_kind` gives
  stage `$23`'s kind 6 its own record (`BOILERKIND`: set 8, archive / palette `$32`).
* Gurorin (type `$38`, `asm/sb1_enemies.asm` `sb6_gurorin`; T 7 animations of a fourth mapping page, `!ENMAP4`): 90 frames of
  joke, then a random open way (`$C3:456E`: `$1FEC` = direction, C = open) at 3, 3, 2 pixels (10 cells a second, as Unity's) until a
  cell with 3 ways or more (`$C3:4610` -> `$A5`), a dead end or a shut way; a bomb put ahead in the first half of a step
  turns it back.
* 2-2's exit (cells (6, 0)-(8, 1), as 2-1's; `assets/world2/hatch_door.png` / `hatch.png`, BG palette 5, theme 8 ids 86+, tiles in
  archive 8's unused ones and `$1F1+`): `w2_hatch` (`asm/world2.asm`): 60 frames, unlocking sound (the gate's clip), 60 frames, then
  `portal_task` (`HATCH_REQ`) makes the portal object of kind `HATCHKIND` (type 6 animation `$74`, set 7 archive / palette 2): it is
  the hatch, sliding as EndStageGateAnimated moves it (`portal.HATCH_STEPS`), once an OBJ slot is free. 9 frames later the open picture and the
  slide's sound (SFX `$62` with a tone of its own, `portal_sfx.HATCH`, in 2-1's and 2-2's songs, its bytes once in the ROM, asked as `$33` with `$7F:FB14` = 4), 120 frames later the floor.
* SB5's Yellow Louie kicks no soft block in stages `$20-$23` (`$C4:577D`: the vents are the furnace's): kept on 2-2.
* 2-3 = SB5's 2-9 (`$24`, map `$18`, theme `$0A`, set 4 archive 9; `world2._stage23`): the outer 18 springs are floor (the cells without a
  random soft block, `FF F3` list 5 at `$C2:3B7D`, shrink with them), the gate of SB6 Unity's 2-3 at (6, 0)-(8, 1) (palette 4's six
  spare colors); `w2_gate` draws three pictures, 11 frames apart, with 2-1's sounds (`gate_sound`: no new sound in the ROM).
* 2-3's enemies (`sb6_poyo`, asm/sb1_enemies.asm; SB6 Unity's PoyoTank / PoyoMole simplified): types `$3B` / `$37` (placed by no SB5 stage),
  one sheet (set 8 archive `$30`, palette `$34`, 128 tiles = 4 OBJ pages: with 4 riders only pages 5-9 are free for a stage's enemies,
  a fifth page would cost a rider its mount's tiles). 2 hits: the first throws the Poyo (32 frames to a random free cell far from the players) and leaves its mount
  on the cell; the second kills it. Tank: a player in line up to 10 cells away with nothing between -> a rolling bomb, 5 s without. Mole:
  after 10 s digs, sinks, 1 s away, out at a random cell more than 3 away.
* The mounts (`asm/poyo.asm`, `features/poyo.py`): SB5's mount characters 7 (Mole) and 8 (Tank) were empty entries of its tables
  (`$80:C3ED/C3F7/C401/C40B/C415`, ability `$C4:551B`, riders' animations `$80:BB58/BB5F`, now 9 entries in `bulk`). Object type 7, mappings of page 4
  (`!ENMAP5`), 4 walks + burnt; their colors = half a Louie palette (palette id `$F0`, `load_half`). A mount on the map = an actor + item
  `$15`, as an egg (`po_drop`, waits for flames, an OBJ page and Louie colors); `louie_hatch` gives the character taken. Y: Tank = a fire 1
  bomb kicked ahead that explodes where it stops (`!SHOT`, `mg_rest`; needs 2 free cells, 10 s between two), Mole = SB6 Unity's dig (180 frames: drill 60, sink 30, dust 30, under the ground 30, rise 30; held; invincible and its
  rider hidden from the sink on), out at a random free cell more than 3 away, not a spring, with no enemy on or beside it. Always
  behind the rider (`$C4:54C0`, put back every 16 frames: `front`). SB5's animation requests of a digging Mole are dropped (`po_base`).
* A Poyo thrown by the first hit lands 5 cells (across + down, `!PFAR`) or more from every live player, on the farthest cell there is if
  none is (`po_thrown`: every arena cell once, 37 apart, from one draw; SB5's generator `$C0:1DC4` repeats itself when drawn many times a frame).
* A Tank cooling down shows red: 4 more walks (animations 5-8) from a sheet of its own whose tiles are the Tank's redrawn with OBJ palette
  0's fire reds (`poyo.RED`), so only that seat's Tank turns red and no slot is used; `red` follows the animation on the screen
  (`$079F`) with the object's palette (the tiles come some frames after the request).
* A Tank / Mole lost turns into SB5's enemy death puff (`puff`, `$C4:4FDA`; type 0 animation 6, palette `$58`, sheet `$23`).
* Springs: `$1152` bit `$20` of the cell (tested at `$C5:6189`). Any item there clears it (`$C0:435B`, `$C5:4532`, `$C5:458D`, `$C4:5B9F`):
  on 2-3 `po_tick` puts it back on the cells of the springs' list every 8 frames once they have no item. A jump out of the arena wraps
  through the map's rows 13-15, so a compressed collision map must be all 256 cells (208 left floor there: riders stayed outside).
* Riders of a Tank / Mole: the mine cart's animations `$23-$26` (walk and idle base `$22` in the riders' table; `po_idle` keeps the facing),
  drawn 6 / 3 pixels higher, 4 / 1 facing up (1 lower while a Mole drills, empty once it sinks; a mapping changed by hand needs `$2F4B` = `$FF` too: `remap`) by mappings of their own (`bombers._ride_maps`, `bomber_map`). SB5 lets nobody walk or bomb while the
  animation's frame count `$07A0` is held (`$80` up, `$C4:3173` / `$C4:2C55`): `po_tick` keeps theirs under `$80`.
* Their sounds (`features/poyo_sfx.py`, `gs_poyo`): Hudson SFX `$65` drill (a looped 132 ms = 6 strokes), `$66` mount lost, `$5D` shot (the hurt sample
  lower), in ARAM on every stage (`AREAS`, docs/FREE_SPACE.md "ARAM"; sent with game_sfx's R). SB5's `$38` / `$22` / `$07` only when R cannot be there. A mount taken from the map is silent (`po_item` `$C5:4122`,
  `po_cry` `$C4:5160`); `po_hurt` is `$C4:51B3`.
* The shot's picture: Unity's TankShot.png in palette 0 (OBJ tiles `$11A` / `$11B`, two specks of the death puff's last frame), a type 7
  animation of the mounts' (`poyo.build` `shot`).
* Colors: on 2-3 a Tank / Mole takes the Louies' spare palette first (half 3), so it goes with two other Louies and nobody's changes
  (`louies.asm` `acquire`, `louie_mount_ok`). The other stages have no slot for it: a mount made there with a color that cannot be had
  becomes one of the two there (`louie_fit`, `$C4:4F51`; never Louies alone).
* A bomber's place = its object's screen place (`$055F/$0560`, `$05BF/$05C0` = cell x 16 - scroll `$1D3B` / `$1D3D`); an enemy's =
  `$182A` / `$1872` (`$C3:4416`).
* `lend_w1` (asm/coop_e4.asm) lists `$24`: no portal object there, so its free OBJ pages 12-14 go to the mounts' pool.
* World 2's portal sound is SB5's `$33` (`gs_sound` sends SB1's bell only below stage `$1C`: it lives in the SB1 songs).
* 2-4 = SB5's 2-12 (`$27`: type 02 `0a 1b 0b 0c 1c` = map `$1B` theme `$0B`, op `0C` map `$1C`: two arenas and a corridor,
  only this stage uses map `$1C` / theme `$0B` / set 4 archive `$0A`, which `world2._stage24` rewrites: SB5's tiles at
  `$CD6698` / `$D0ABCF` / `$D00AE6` / `$D081A8` freed, `OLD_DATA`). Gate: 3 x 2 cells (6, 0)-(8, 1) as Unity's Stage_2-4 draws them (BigLigthRigth / DoorDOwn first pictures over
  2-4Tiles 41 / 42 / 41 flipped) with the shutter (2-4Tiles 50-53 / 66-69) in `GATE4` = (7, 1), the other World 2 gates'
  door cell (`assets/world2/door24.png`, 8 pictures of 48 x 32, 20 colors made 15, BG palette 7: set 4 palette `$0A` grown
  from 80 to 96 colors, a copy in bank `$81`; nothing in the stage draws with palette 7, its CGRAM was the last screen's;
  (6, 1) / (8, 1) are walls now; the side columns closed into pillars by `tools/unity_gate24.py`: the owner's call, Unity's are pieces of a wall
  that goes on). 2-4's backdrop (CGRAM 0) is black (the gaps between its arenas): `hud_l21` / `hud_l23` add the HUD's blue as
  the fixed color on the backdrop inside window 2 (the lives tab) on lines 22-30 when CGRAM 0 is black, no pause, no stage
  color math (SB5's line-23 handler writes CGADSUB from `$0314`; line 31 puts CGWSEL / CGADSUB back from `$0313` / `$0314`); `w2_gate` (STAGE4) plays Exit Open at `GATEWAIT`, Gate Opening at `GATEWAIT+GATESTEP` with the first picture,
  then the shutter's next picture every `GATE4STEP` (4) frames (only (7, 1) changes); the last makes the cell floor (`$1052` 0). The portal is the undrawn
  `GATEKIND` (`world1.asm` `center`: row `GATEROW4` = 1).
* 2-4's enemies (`asm/w24.asm`, `sb1_enemies` KINDS `redmech` / `munchie` / `blocker` = types `$40-$42`, sheet
  `assets/enemies/sb6_w24.png` made by `tools/unity_enemy_sheet.py`, set 8 archive `$39` (the set 8 table, ids 1-`$38`, grown
  into `e3_tables`), palette id `$10` (unused since 2-2), mapping page 6 (`ENANIM6`)) and SB5's RoboDash (type `$0F`, 2 of them, record
  routine -> `w24_robo`, which calls `$C3:4B5A`). Types past `$3F`: `sb1_enemies.relocate_types` copies the 63 records + the
  new ones into `music_fe` at the end of the build and points the 4 readers (`$C3:000A`, `$C3:003E`, `$C3:4284`, `$C3:4D57`,
  `LDA $C3005C,X`) at the copy.
  Hidden in soft blocks (Unity's EnemySpawnDestructibleTileHandler): 5 `A2` roots at (7, 6) / (7, 7) (2 RoboDash, one of each other kind: the owner's count) make them at the start
  (graphics load, `$1D50` counts them); `!HST` (`$7F:EA00`) `$80` = hidden: `$15A2 |= $0C` (bit 3 = no contact, `$C3:47C9`;
  bit 2 = no flame test), mapping low byte `$049F,obj` = 0 every frame (the OAM builder skips it; the high byte is its OAM
  priority: keep it), the routine stops. `hide_start` (world1 op `FF 1A F6 9`) runs `hide_task`: once the soft block count
  is unchanged for 8 frames each hidden one moves itself (`hide_one`) into a random soft block with no item, >= `FAR` (6)
  cells across + down from every corner, one each (`$81`); its start cell loses its enemy bit (`$C3:4B1E`). Block gone
  (`$1052` bit `$20` clear) -> `$82`, `WAIT` (1) frame -> `$83`: out at once (owner, 2026-12-03; Unity waits 0.5 s) at the cell's center, blinking (blank every other 4
  frames), no contact / flames for `SHIELD` (120) frames, walking. RedMech: 1 px / 2 frames, every 7-8 s its ability (240
  frames, no flame test, 16 pictures of 15 frames, SB5's bomb enemy explosion `$C5:197A` fire 5 at frame 150, `$AE` = `$10` (bomb type `$0ECC`: a pierce
  bomb's, through soft blocks, as Unity's): it kills other enemies too), 2 hits. Munchie: looks 10 cells each way for a bomb (stops at `$1052 & $A8`), turns to it, eats it next to it
  (`$C5:189E`). Blocker: straight on until shut, then another open way, a soft block on its own cell (`$C0:4383`; not on a
  player / item / flame) and 30 frames still. `$C0:4383` / `$C5:189E` / `$C0:1DC4` clobber X (`phx` / `plx`).
* 2-4's unlocking sound (Exit Open, voice clip 5) came ~32 frames late while its converted song left a ring of 516 blocks; since SB2's own song
  (ring 1406 blocks) it waits in the ring below part B (`vs_room`), as on the other gates, once "start" is over.
* 2-5 = SB5's 2-10 (`$25`: load script `$C6:2DC9`, type 02 `$C6:2DDB` `2a 09 27 09 0a 19 0a` -> `2a f4 27 f4 0a 19 2c`):
  SB2 5-4's open 13 x 11 drawn with SB6 Unity's `Sprites/Tiles/2-5` (`tools/unity_stage25.py` -> `assets/stages/sb6_2-5_*.png`,
  `sb1_stages.STAGES["sb6_2-5"]`). Its own theme `$2C` (SB5 has `$01-$2B`): the theme's only reader `$C0:3638` (A/X 16-bit:
  `$99` = metatile table, `$9C` = collision table of `$1B7D`) is a `JSL w2_theme` (asm/world2.asm), which gives theme `$2C`
  the tables `sb1_stages` built (`world2.THEME5_TABLES`, set by build.py) and the others SB5's `$D0` words. Set 4 archive /
  palette `$F4` (`arc_entry` / `pal_lookup`, W1ARC / W1PAL: `ext_late` entries appended after the kicked blocks'), kicked soft
  block `$F3` (`$80:C21C + 3 * ($25 - $0D)` = anim `$0C`, `$F3`, `$F3`). SB5's springs (`FF F3 06` / `FF E3` at
  `$C6:2DD1`, list 6 at `$C2:3B9A`) are left out (that type 06 root now runs `FF FB 05 00 00`: the fragile floor); map `$19` (only `$25`'s) is a new
  LZ, SB5's freed. Top two rows = Unity's wall around its exit (y 16 / 15), the exit = 2-4's place: 3 x 2 cells (6, 0)-(8, 1),
  2-5Gate's stairs over them; (6..8, 1) are walls (`coll` `$80`) until it opens, door (7, 1). `sb1_stages` "variants"
  (`sb6_2-5_<v>_field.png`: only some cells differ) give each changed cell a metatile of the same theme: the switch lit, the
  fragile floor cracked / a hole, gate pictures 1-5. Not brought from Unity's Stage_2-5 (a tall 12 x 25 stage): its land
  mines and invisible mines.
* 2-5's gate (`asm/world2.asm` `w2_gate` `.five`, world1's gate checks with `!GATESTAGE5`): as 2-4's sounds (load, Exit Open,
  Gate Opening; `voice_sfx.GATE_STAGES`, `game_sfx.asm` `GATE_STAGE5`), then from the Gate Opening sound the six cells'
  pictures 1-5 every `GATE5_STEP` frames (Unity's openAnimSeconds 0.5), the door cell floor at the last. `gate_cells` holds
  the six cells once per picture of `gate_ids` (`gate_draw` reads both with the same index).
* 2-5's light (`world2.SWITCH5` = (7, 6), Unity's SwapGroundTileBlackoutHandler): op `FF 1A F6 10` (world1 `STAGE_OPS`,
  type 04 root) -> `w25_light_start`: `!LIGHT` ($7F:EAA4) = 0 (dark, as Unity's start), task `w25_light`: a flame coming onto
  the switch cell (`$1052 & 7` from 0) toggles the light and the switch's metatile (`$7E:2400` / `2500` + `$C0:420A`).
  Dark = SB5's Battle stage 4 ("Two Spotlights", load script type 06 at `$C6:10D7`: `FF 27 1C 1C 1C` = `$0315-$0317`,
  `FF 22 00 00 30 00 00` = `$0306-$0308` / `$030D` / `$030E`, `FF 26 C3 1F 00` = `$0314` / `$0313` / `$0310`; task `$C1:694E`
  / `$C1:6980`: two spotlights, one a frame (x `$0C5F` / `$0CAF`, y `$0C87` / `$0CD7`, speeds `$0CFF` / `$0D27` / `$0D4F` /
  `$0D77`), each moving its speed every other frame inside x `$24-$E0`, y `$38-$C0`, a new speed of 1-2 at random
  (`JSL $C01DEB`) at an edge; `$C1:29ED` draws its circle into SB5's window HDMA tables, `$0F94` = table pair): here
  `w25_dark` keeps `$0308` / `$0313-$0317`, sets color window = window 1, `$0313` = `$20`, `$0314` = `$A2` (subtract the
  fixed color `DARK_SUB` from BG2 and the backdrop: the flames, on BG1, every sprite and BG3 stay lit; BG3 holds the stage
  intro's STAGE 2-5 and the pause menu's text, which `$A6` darkened too: the pause draws no panel while HDMA 7 is ours) and HDMA channel 7
  (`$033E` / `$0AEA` bit 7) indirect on WH0/WH1 from the fixed table `w25_win` (ROM, its pairs in the same bank: the HUD's
  lines whole, the lives tab's columns, then no window down to line 224). SB5's spotlights were tried and taken out (the
  owner's call). `w25_lit` puts the registers back; the next stage's set-up (`$C0:322E`) clears `$033E` and the color
  math anyway. The pause menu finds channel 7 busy: no darkened panel while dark (as 1-7's).
* SB5's fragile floor, op `FF FB n` (handler `$C1:5356`, per frame `$C1:53B9`; 3-11 uses `FF FB 00 00`): the list pointer
  of n at `$C2:3BE4 + 3n` (read only by the three `LDA $C23BE4,X` at `$C1:5388` / `538F` / `5396`; lists 0-4 at `$C2:3BF3..`,
  cells, 0-terminated, 16 at most) is copied to `$7E:6197`; per cell `$7E:6157` = visits (bit 7 = none), `$6177` = a bomber on
  it (latch). A bomber coming onto it (`$1152` bit `$08`, the cell without `$80` / `$30`): visit 1 = cracked metatile, 2 = a
  hole (`$1052` = `$80`, sound group 2 `$60` = Hudson SFX `$68`: zone 3's set has the crack there (sample `$2C`, its
  sequence at `$D8:E4A5`), zone 2's another sound: 2-5 gets zone 3's through `portal_sfx.crack_entries`), 3 = `$FF`; the metatile comes from `$C2:3C16[visits]` (`LDA $C23C16,X` at
  `$C1:5409`, now `JSL w25_crack`: theme `$2C` has its own ids). The pointers moved to `w25_lists` (SB5's 5 + list 5 =
  `world2.FRAGILE5`), SB5's 15 bytes freed. Collision `$40` in a theme's table: `$7E:2700` gets `$40` (no random soft block
  there, as 3-11's igloo), `$1052` stays 0 (2-5's switch and fragile cells). `FF D6 x y` (handler `$C5:01F4`) only sets
  `$7E:2700` bit `$10` (no soft block either).
* 2-5's enemies: SB6 Unity's Pikarin (`pikarin`, type `$43`) and Kuragarin (`kuragarin`, `$44`), 2 each, sheets
  `assets/enemies/sb6_w25a.png` / `sb6_w25b.png` (`tools/unity_enemy_sheet.py` reads the frames' rects from the PNGs' .meta),
  set 8 archives `$3A` / `$3B` (the grown table: `$39-$3B` after SB5's `$38`), palettes `$38` / `$39` (`sb1_enemies.grow_pals`
  copies the set 8 palette table, `$81:8862`, 55 ids, into bank `$81` room `sb1_stages` freed, with 2 more ids; SB5's is
  freed), mapping page 6 (a 7th mapping table: `asm/bombers.asm` `enemy_map` `.seven`, animations from `!ENANIM7`; pages 0-5 are
  full). `asm/w24.asm` `sb6_pika` / `sb6_kura` (one body, Unity's LightSensitiveEnemyMovementController): cell to cell as
  `w24_ways`, never going after a player (Unity's vision left out: the owner's call). Energized (`!WSPD` = 1,
  Unity's "Charge" pictures = animations 4-7) = the Kuragarin while lit, the Pikarin while dark (`!LIGHT`): 4 quarter pixels a
  frame instead of 2 (the owner asked for twice, Unity's multiplier is 3). 2 hits each. Not brought: Curansee and Electro (its
  electric ability): no third OBJ palette slot for a stage's enemies (4 seats + Louies).
* 2-6 (`$26`, SB5's 2-11; `world2.STAGE6`): SB6 Unity's Stage_2-6 top room (`tools/unity_stage26.py`, `sb1_stages` "sb6_2-6",
  theme `$2D` through `w2_theme`), a 13 x 9 field (rows 3-11). Unity's 14 gold rings = SB5's fixed soft blocks (op `FF F1`
  list 0, SB5's `$20`'s, repointed to `RINGS6`, then `FF F2`: no random scatter) holding one each of bomb, skate, fire and
  SB6's blue glove (power glove `$0C`; `stage_items` had `$0A`, the geta, by mistake). The boss = SB6 Unity's Magnet Bomber: SB5's rival (op `FF 7C`, seat 4, SB5's tables of character 5) drawn as
  character 10 (`bombers.BOSS_CHARS`, `tools/boss_sheet.py`, `assets/bombers/char10_*`), 3 hits, fire 5, no kick (only its magnet
  bombs), AI level 1 (Battle's NORMAL). Its last hit does not kill it (Unity's BossEscapeOnLastLife, `world2.ESC6_*`, `asm/world2.asm` `w26_*`,
  `!ESC` = `$7F:FB05`): `$C4:2D36` (hearts / death) -> `w26_hit` sets `!ESC` = 1; from then `$C4:2CF0` (a bomber's hit test)
  -> `w26_guard` gives nobody a hit, `w26_escape` (from `w26_intro`) empties the seats' pads and the boss's update runs
  without SB5's AI (`world2.ai_gate`: `$C4:0152` is a bomber's whole update, JSR `$0164` hit flag, `$2C26` cell, `$0174`
  the AI, `$2F1F` pad, `$30DD` move; only `$0174` is skipped, `w26_ai` sets its pad). `ESC6_DROP` frames on, with no bomb
  ticking (`$0E40` other than 0 / a remote's `$FF`) and no flame or bomb (`$1152` bit 4; bit 3 = a bomber) on its cell,
  its magnet bomb item `$0F` drops there (`$C5:4557`, `$AE` = cell) and `$1D50` goes to 0: SB5's clear task
  (`$C5:3B4E`, once) runs the clear script, the door op opens Unity's 2-5Gate (`GATE6`, (6, 1)-(8, 2)) as 2-5's, with
  its sounds, and makes the portal (`!ESC` 2). `ESC6_GO` frames after the gate cell (7, 2) is floor it walks there
  (3: `w26_walk`, breadth-first distances `w26_bfs` in `$7F:EB00`, queue `$7F:EE00`; walls, blocks (`$1052 & $E8`), bombs
  in the way; again every 32 frames; no way for `ESC6_GIVEUP` frames: gone where it stands); at the cell's middle (4)
  `w26_guard` ends it as SB5's death state's last frame (`$C4:36D2`, `$164A` = 1, `$15A2` bit 7, out through `$C4:2D68`;
  no death animation or sound, its sprite hidden: `$085F` odd) and the seats go on (5). On its way `$C4:2C45` ->
  `w26_cell` hides the cell's item and portal bits (`$1CCB`) from it; its death task's `DEC $1D50` / item
  (`$C4:3DB3`) -> `w26_dead` skips both. Checked by `qa_check.py w2` `s26_end`. A rival's start runs the record's type 08
  script, which only boss records had: 2-6 gets an empty one (`STAGE_ROOTS`). Its seats start at 1-6's spots (the owner's
  call): P1 / P2 at `world2.START6` (5, 9) / (9, 9) through the record's op `21`, P3 / P4 two cells beside them (`anchors`'
  boss path; `e4_boss_check` counts `$26` as a boss stage). SB5's springs (type 06 `FF F3 7`) and their tile animation
  (`FF E3`, it rewrote the gate's stairs) are dropped (`world1.DROP_OPS`). Every bomb of the Magnet Bomber is SB6's magnet
  bomb (`world2.MAGNET_BOMBS`: its abilities `$20`, `world1` ABIL4; `asm/magnet.asm`: seat 4's bombs are all magnet bombs,
  `mg_place` / `mg_anim` at `$C5:1C46`, and `mg_find` looks for the players, seats 0-3, for a bomb whose owner `$0E68` is 4:
  Unity's MagnetBomb targetLayer "Player"). Start (Unity's boss intro, `asm/world2.asm` `w26_intro` from `intro_pads`,
  `!W26` = `$7F:FB04`): no "start" voice (`voice_sfx.NO_START`: clip 0 count 0, the load puts the cornered sound's part B
  at the ring's top), the music `START6_MUSIC` (178) frames after the start jingle's request, SB5's own timing (the
  jingle's notes key on up to ~85 frames in but its last one rings until ~150-178: at 100 the music cut it; SB5's request,
  the type 0E script, is gone: `sb1_music.OWN_START`), the four seats' pads and the Magnet Bomber's held `START6_HOLD`
  (60) frames more, the seats facing up until then (`w26_intro` carry -> world1's `hold_up`, as 1-6) and the Magnet
  Bomber on its idle `$15` facing down from the fade in (world1's `boss_idle`, set as SB5's own idle `$C4:3A5E`: way 1
  picks `$14` + base 1 = `$15`, then facing 2 again; way 2 would give `$16`, its death; `w26_shield` again when SB5 starts play).
  Its own `$15` (Unity's Idle 0-1-2-3-2) has an end, after which SB5 gave it its stand pose (`$C4:2DF8`: `$07A0` = `$FF`
  -> `JSR $4318`, the start pose `$46` + facing - 1, queued as a strip): through a bank `$C4` stub (`free_c4_mine`)
  world1's `boss_stop` asks for the idle again instead, so it loops until the release. `!W26` / `!ESC` are cleared at
  each load of the stage (`w2_theme`'s 2-6 path: a round again may come without a song upload); SB5's AI writes the
  rival's pad after `intro_pads`, so `world2.ai_gate` (in SB5's freed mine setup, bank `$C4`) runs seat 4's update without
  it meanwhile. No start shield (`$C4:2B16` -> `w26_shield`; SB5's rejoin shield `$C4:28CF` stays). Checked by
  `qa_check.py w2` (`s26_start`). Music `w26sb2` = SB2's own "Boss" (since 2026-12-13; see "SB2's songs on SB5's
  driver" below).
* 2-7 (`$6A`, `world2.STAGE7`): SB5's zone 3 boss arena record (`$C7:2066`) without its rival root and portal roots
  (`world1.chain`; `world1.DROP_OPS`: type 01's `10`, type 04's `FF F1`; SB5's boss start `FF 7B 04`, two rivals, becomes 1-7's
  `FF 7B 02`), its type 02 script `2A 12 27 13 0B 09 0C 91` = SB6 Unity's Stage_2-7 room (`tools/unity_stage27.py`,
  `sb1_stages` "sb6_2-7": theme 9, archive `$13`, palette `$12`, map `$91`, flames drawn over the floor: `flames_only`).
  Its type 06 `FF F3 04` (SB5's springs on the field's outer ring, `$1152` bit `$20`: a bomber touching one teetered and
  fell) is dropped too (`world1.DROP_OPS`): the whole field is floor.
  Four seats fight (co-op's three-seat rule of SB5's `$6A` is gone: `c4_boss_slots`). Started by `FF 1A F6 0B` (world1
  `STAGE_OPS`, op 11: `ANIMSTART` then `sun_start`). The boss: SB6 Unity's Sun Mask on 1-7's clown engine
  (`asm/sb1_enemies.asm` `sun_*`, `!CKIND` = 1; faces `features/sunmask.py` from `assets/enemies/sb6_sunmask.png`: 7 faces
  of 96 x 96 cut in 8 x 8 tiles, a tile equal to another flipped stored once, BG palettes 3 / 6, a face over 64 tiles gets
  its most alike ones merged; stars, heart, eyes = `assets/enemies/sb6_sun_fx.png` by `tools/sun_assets.py`). Phases
  (`!CPH`): 0 hidden until the start jingle is over (`sp_wait`: `SJINGLE` = `world2.START6_MUSIC` frames after its request,
  `$7F:FB04` set by `vs_ask` and cleared by `sun_start`; at most `SJMAX` frames), 1 down from behind the HUD (120 frames, y
  `$D0` -> `$58`; BG2's 256 lines would show the face's top part at the bottom of the screen: `swin_on` puts BG2 in
  window 1 (`$0306` / `$0311` shadows) with HDMA 7 (`sun_win`, table `$7F:E200` rebuilt every frame from `$0321`) over
  lines 21-23 and from the face's wrapped top line t (-`$0321` over 160) down; `swin_off` at its place), 2 intro (180
  frames: its eyes look down, turn round once in 64 frames, look down, then a blink of both eyes (`!SBLINK` frames
  before the fight: its closed face 7 = Unity's Closed.png, `!SBLKN` frames on the screen, open again); players held:
  `$7F:E019` = `$A5`; the descent and the intro at half Unity's speed, the owner's call), 3 fight (diagonal bounce at `$79` per axis inside x `$28-$C8`, y
  `$28-$B0`: a cell further each way than SB5's arena would say, 2 up; every 300 frames a wink = 8 stars, or a kiss = a
  heart that homes on the nearest seat for 360 frames; a flame on a cell under any corner of the heart, in the fight or
  its hurt (the same flame often hurts it next frame: a hit no longer clears it) -> angry (`angry`, Unity's
  AngryRoutine, states `$7F:E0E0`: its angry faces 4-6 in turns, the next once the last is on the screen (a face takes
  4 frames into the hidden BG2 buffer; Unity 3); 60 frames still, a clockwise circle of 20 px (1.25 units) from where it
  is toward its target in 157 frames (3 units / s), 300 frames after the target (the nearest seat when it got angry;
  aim taken every 5 frames, `aim`: hardware divider + `atantab`; it turns at most 233 + 4 x distance 1/65536 of a turn a
  frame and moves at 85 + 5/8 x distance 1/256 px a frame, at least 102, the distance up to 112 px: under a walking
  bomber's speed near it, `mulsin` with the hardware multiplier + `sintab`; off its box it comes back in, its way
  mirrored), 60 still (its walking face the last 30), then the bounce), 4 hurt (30
  frames), 5 dying (300 frames of explosions), 6 blink, 7 its end as Unity's EndStageAfterMagnetRunner (`sp_magnet`:
  `mag_load` sends 64 tiles of `assets/enemies/sb6_magnet_death.png` (Unity's MagnetBomber frames 19-22, `sunmask.magnet()`)
  into its OBJ page (VRAM `$6000` + 16 x `$073F`: the stars / heart / eyes are gone) through SB5's VRAM queue and its 15
  colors into its OBJ palette; `sun_moam` draws 4 16x16 OBJ on its center through the prefab's 25 death steps of 1/14 s,
  the last ones blinking; 3 s after it showed (2 s death + 1 s)) 8 = 1-7's end (`ph_sunk`, victory, `$2B`). No "start"
  voice (2-7 has no voice record). 10 hits, invulnerable 120 frames after one
  (BG2 blinks), red below half. Touch (`sun_touch`, every phase it fights or is hurt): a seat whose center is under 32 px
  from its center dies (Unity's CircleCollider2D, 2 units: dx^2 + dy^2 with the hardware multiplier, `dist2`); every
  3rd frame a bomb at rest under 41 px (its cell's center) is gone without its fire and given back to its owner (Unity's
  destroyBombsOnTouch): SB5's `$C5:189E` (JSL, A = the cell: frees the object, `DEC $1752,owner`, clears the cell's
  bomb bits, unlinks the slot; callers `$C0:2EB5`, `$C5:0BB0`...). Eyes = OBJ (priority 2, behind the face's priority-1
  tiles) at the center +-12 x, -3 y, chosen from the face on the screen (`!CPIC` of `!CSHOW`, not the one wanted): the
  angry faces' eye holes are 6 px higher (`!SEYEUP`), the damaged face's 5 higher and 2 further apart (`!SEYEUPH`,
  `!SEYEXH` = 14: its mirrored damaged eye covers the whole hole), 8 directions; from its fatal hit on its death eyes
  (looking down) only. Eyes, BG2's buffer and BG2's main-screen bit all come from `sun_oam` (the main loop's OAM
  builder, after the tasks), which leaves the last two in `+$F5` / `+$F6` with `+$F4` = 1; `sun_nmi` copies them to
  SB5's shadows `$0369` / `$030F` only right after an OAM DMA (SB5's NMI sends OAM only when `$03D3` says the main loop
  built it, but its line IRQ `$C0:F0CD` writes BG2SC / TM from the shadows every frame: on a lag frame the face blinked
  without its eyes, the eyes alone in its death); `pic_tick` starts no new upload while `+$F4` waits, `clown_task`
  leaves `$030F` alone for the sun. `sun_nmi` tests `!CKIND` first (one test on every other stage: the voice ring's
  main-loop passes have no room for more). Its heart first in the OAM (over its eyes), and while
  `sun_oam` draws, `sun_nmi` (after SB5's OAM DMA, `$C0:1528`: `$2102` = `$D0`, `$2103` = `$80`, OBJ priority
  rotation) makes OAM entry 104 the first: a bomber's OBJ (entries 0-103, priority 2) over its heart (priority 3)
  won the OBJ pixel and then went behind the face's priority-1 tiles (its heart under its face). A hit while angry
  (`sp_fight` `.hit`, `!SANG` > 0) only blinks it (invulnerable, red below half): angry goes on, no hurt face, no stop
  (the owner's call). Its intro shows "STAGE 2-7": SB5's `$C5:0CC6` makes the stage intro task for `$102F` in
  `$0D-$66` only; `intro_which` (`asm/pause.asm`, `pause.INTRO_BOSS`) adds `$6A`, numbers table `$80:8A8A` + 2 x `$6A`
  = 2007. The task's countdown (`DEC $0CFF,X` at `$C5:0D4D`, 157 frames) goes through `intro_tick`: on 2-7 the text
  stays until the Sun Mask starts down (`!CB` phase past 0, ~176 frames) and is erased then (the owner's call; its
  `$0AEE` is the boss record's `$80`, no pause, not the text). `qa.lua` `readvr` (VRAM words): BG3 rows 14-15. No start shield (`w26_shield`: 2-7 as 2-6, a rejoin's stays). Music `w27sb2` = SB2's own "Boss Machine" (see "SB2's songs on SB5's driver");
  "good" with the boss clear jingle
  (`voice_sfx.END_STAGES`). QA: `qa_check.py boss27` (also screenshots of every frame, `tools/qa/sun_screen.py`: no
  floor through its eye holes, never eyes without the face or the face without eyes, no face gone outside its blinks,
  its heart over its face; `stick` keeps a seat at a distance for its radius, a bomb under it).

## World 3 (`tools/sb6/features/world3.py`, `asm/world3.asm`)

* ZONE3 of the world map (`$1036` = 2) = SB6 Unity's World 3 map (Scenes/WorldMap.unity, GameplayRoot/Stage/World3;
  `tools/unity_w3map.py` -> `assets/world_map/zone3_*.png`, `zone3_map.json`; `world_map.build_zone3`). SB5's ZONE3 lines
  `$C7:14FD-$C7:1539` (planets, arrows, label, objects, lava cycles) -> a call of ours: set 1 archives + an OBJ archive
  (word `$7000` on = OBJ tiles `$100-$17F`: frame 0 of each planet, the passing star's 4 tiles), palette 3, Unity's
  BackgroundWorldMap stars on BG2 (two arrangements: both 32 x 32 screens of the 64-wide map), BG1 cleared, L arrow
  and label `$49` / `$48`, `FF 91 1C 0B 04 05 03` (no R arrow: the last zone). R: `$C7:1395` `5D 36 10 8A 05 49 07`
  -> `8A 02` at `$C7:1398`. `ZONE_TABLE[2]` = `!WZ` 5 (Hudson's driver). `asm/world_map.asm`: `wmap_op` resets the
  state (`z3_reset`: float counters = Unity's phases); the main loop's `wmap_oam` (JSL from `clown_oam`'s mode test,
  `asm/sb1_enemies.asm`: only on the map and 3-1) puts the planets' 6 OBJ palettes (2-7) in SB5's CGRAM copy once
  (`$7E:2910`, `$0351` = 1), scrolls BG2 left to right (`$031B`: 1, 1, 2 px every 3 frames = Unity's 5 units a
  second), steps each planet's AnimatedSpriteRenderer sequence (`zone3_map.json`: frames 0.1 / 0.2 s) and its
  WorldMapFloatingSprite float (2 px, own cycle and phase), draws them as 16 x 16 sprites in OAM slots 40-67
  (priority 2, `Z3_PRIO`) and Unity's WorldMapPassingStars star (slot 68, 2 px a frame, every 3-7 s, `$C0:1DC4` random);
  a planet whose frame changed is sent by the NMI (`z3_nmi`, one planet a frame: 4 tile rows of DMA); leaving ZONE3
  hides the slots once (SB5's builder leaves unused slots as they are). Markers = `world3.markers()`: each stage's
  flag on its planet (3-7 / 3-8 on the left / right end of 3-6's ship). Music: request group 0 id 4 (set `$2A` song 3) in mode 3 -> SB3's own
  planet map song (`sb1_music.STAGES` mode 3 "w3map3": its music id 3, played from its own
  sequence since 2026-12-13 (`NATIVE`, `assets/sound/sb3_planets.bin`: its pans, slides and pitch envelopes), with its echo (`SONG_ECHO`: EVOL `$15`, EDL 3, EFB `$60`; the
  voices with op `E6`); `sb1m_song` takes song 3 when `$1031` = 3; the owner rejected the
  planet-select.mid versions `w3mapm`, kept in `midi_song`). Its samples reach `$B900-$DCFF`: ZONE3's move / accept are
  SB5's beeps (title_music `song_hook`). Its list (26 KB) is a `LATE` one in `free_c7_sheets` after 1-7's. ZONE1 /
  ZONE2 keep their drivers.
* Unlock (Unity's World3HallPortalSelectionController): `w3_locked` (A = stage) for 3-1..3-8 = `$2B-$32`: World 3
  open = 2-7's clear flag (`$7E:2900` bit `$6A + 3`, set by `w3_enter`, `JSL $C2033A`); 3-1..3-5 then, 3-6 once
  3-1..3-5 are cleared, 3-7 after 3-6, 3-8 after 3-7; a stage not made (`world3.MADE`) never. Clear flag test
  `$C2:0372` (A = bit, C = set; bit n = byte `$2900 + n / 8`, `1 << (n & 7)`).
* Markers: ZONE3's `$C2:1070` table = `world3.markers()` (the planets). Op `$18` (`$C2:0EBD`): at
  `$C2:0EF6` `TXA / CLC / ADC #3` (X = the entry's stage) -> `JSL w3_mark` (closed: the entry is skipped, `JML
  $C20EDE`). Op `$19` (`$C2:0F76`, the stage under the cursor): `$C2:0FD3-$C2:0FE2` -> `JSL w3_pick` / `BCS` none
  (`$C2:0FEB`) / `BRA $C2:0FE3`. START (`$C7:12A0` rule script): `$C7:12A8` `5D 38 10 86 0D 47 17 5D 38 10 88 B2 4D
  47 0F` -> `24 <s>` (s = `FF 1A F6 0C` = `w3_play`: 1-1 or an open World 3 stage, else SB5's "up to `$4DB2`" test)
  `47 18` (accept `$C7:12C6`) `45 07` (SB5's cleared test `$C7:12B7`).
* The Hall is also a stage of its own (`world3.HALL` = `$33`, SB5's 3-9; `world3.hall_record`, `asm/w3hall.asm`), as SB6
  Unity's Stage_World3Hall with World3HallPortalSelectionController: the map's START on an open World 3 stage (`w3_play`)
  plays it (`$1038` = `$33`, `!FOCUS` = the stage); its field = Unity's room (`sb1_stages` "sb6_hall3", `open`: no hard
  blocks, theme `$2F`, set 4 archive / palette `$F8`), 3-1's set-up / music roots, the seats at Unity's spots (P1 / P2
  op `21` (5, 10) (9, 10); P3 / P4 two cells beside: `coop_e4.asm` `anchors`), no soft block (type 01 `10 00`), no enemy
  (`$1D50` + `$40`: SB5's clear task never runs), no STAGE w-s intro (`pause.asm` `intro_which`). Op `FF 1A F6 0F`
  (`hall_start`) starts `anim_start` (the beams' tiles, `world3.hall_beams`: BG1 tiles `$010-$07F` as a stage's flames,
  one shared palette 3, leaving field palettes 4-6 intact. Palette 2 carries EXIT and its corner brackets. The Unity ring and the stage label share palette 3 with the portals: 15 colors in all.
  The portals = Unity's `assets/stages/World3HallPortal.png` (`world3.hall_sheet`): 5 pictures of 22x64, 8 ticks each, their
  19 pinks in 10 (`HALL_PINK`), their tiles shared by every portal; the chosen one's foot has the ring drawn into each
  picture (tiles of its own), so it goes on moving. The tiles are split into animation rows of 16 (the ROM's last free holes).
  The low-priority beams occupy separate cells. Each overlay has a paired restore metatile. The ring covers the last 16 lines
  of its beam. The chosen stage's label = Unity's WorldMapStageLabelStyle, "WORLD 3-n" in PressStart2P under the HUD
  (`world3.hall_label`: cells $00-$02 = "WORLD 3", list 17, erased with EXIT or nothing chosen; cell $03 = "-n", in each
  portal's overlay; dark outline, the portal's pinks from light to strong). On the Hall `anim_start` waits 6 task frames instead of 60, `!FASTST`: SB5 writes `$010-$01F` there before
  the map is in) and `hall_task`: 22 frames after the map, once those tiles are all sent (`$7F:FBE7` = 0, `$7F:FBE3` >=
  `!FLSIZE`), every open portal's beam is drawn on BG1 (before: 100 frames, ~1.1 s after the screen lit)
  through `$C0:420A` with the metatile pointer `[$99]` set to the beams' own words (then the field's layer and pointer
  back); the selected portal has a blue ring. EXIT and the chip use blue corners. `hall_pads` (JSL first in world1's `intro_pads`, after the pad reader):
  P1 uses the Unity directional neighbors. EXIT + A / Start or B returns to the map. Portal changes (held direction and repeat counter at $7F:E02E/F, 26 frames then every 12), A / Start = every seat walks (their pads: column first,
  then row, as Unity's PlayPortalEntry) to the portal's base cell (`world3.HALL_CELLS`), hidden there (its object's and,
  mounted, its Louie's `$085F` = `$FE`: the object update counts it down to an odd value before the OAM builder);
  all in (or 250 frames): `$1031` = the stage, `$1D1E` = 4 (op `0F`'s way: items and Louies kept). B: the map
  (`$631A` = 1, `$1031` = 3). `stage_last` (`hall_fix`) never makes the Hall the map's stage: `!FOCUS` instead.
  The seats face up while P1 chooses (`hall_pads` returns carry set while they are held: world1's `intro_pads` calls
  `hold_up`), no start shield (`w26_shield`: `world3.HALL`), the music asked for by `hall_task` as soon as the map is
  in (group 0 id 6; `hall_record` drops 3-1's type 0E root, ~178 frames after the jingle).
* The Hall's chip (Unity's World3HallChipAssembly, its 7 ChipPart_n at (-0.5, -0.5), order -1): `sb1_stages` builds
  the Hall with a one-shot animation `sb6_hall3_chip` (every part drawn; `anim_unique`: its tiles never shared, its
  halves mirror) = 36 BG tiles of their own; `world3.hall_chip` stores per tile its picture for each set of the parts
  touching it (128 pictures, 4 KB). `chip` (in `hall_task`, 20 frames after the map) works out the parts shown (a
  cleared stage's: `$C20372` bit stage + 3; the cursor's, not cleared, blinking with `$69` bit 4) and `chipdraw`
  queues the tiles whose picture changes (32-byte VRAM queue entries). A first clear (`world3.PEND` = `$80` + part,
  set by the stage's start when its clear flag is not set, read and cleared by `chip_start`): the part hidden, the
  reverse celebration round the chip (y 111), 6 blinks of 8 frames, Unity's World3HallChipReveal (two chimes: `portal_sfx.CHIME`, SFX `$62` in the Hall's song list
  on the 2-x hatch's sine; group 2 `$3F` there was an explosion of the Hall's set), then shown; P1's
  choice waits meanwhile (Unity's PresentationBlocked).
* Stage end: a World 3 stage's door script `FF 1A F6 0D` (`w3_exit`: `!FOCUS` = this stage) `0F 33 00`: the Hall again.
  2-7's end (`asm/sb1_enemies.asm`) calls `w3_enter` (A = 3, World 3 open, `!W3FLAG`): `stage_last` then sets `$1046` = 3-1.
* Items kept on the map: every way into the world map runs script `$C7:0B6D` `FF 6F 00` = SB5's player reset
  `$C4:286F` (op table entry `$C2:079A`, patched to `w3_reset`): from a stage (`$631A` = 1: the Hall's B, the pause's
  RETURN TO WORLD MAP) the seats' fire, bombs, speed, abilities, hearts and the lives are kept around it (`!KEEP`), as
  Unity's PlayerPersistentStats.
* 3-1 (`$2B`, SB5's own 3-1) = SB6 Unity's Stage_3-1 room 3 only (`tools/unity_stage31.py`, `sb1_stages` "sb6_3-1": theme
  `$2E` (w2_theme now a table of the themes past SB5's, `$2C-$2E`), set 4 archive / palette `$F7`, map `$23`); the
  water's 6 pictures (8 frames each, world1 op `FF 1A F6 6`); its colors fitted to 3 BG palettes by k-means over tiles
  (SB5's packing kept the water's blues only), still tiles 6 pixels apart merged (BG slots: 152 of 155). SB5's 3-1
  plays its stream on a second field: type 01 `09 01` (`$1B7C` = 1: the field whose cells are played is that one) and
  type 02 `0C 24` (op `$C2:0C0F`: map `$24` on that field); without them map `$23` (ours) was never copied to
  `$7E:2400` and the soft block scatter (`$C5:0160`) looped forever. Also dropped: its color cycles (type 03 `2C 1` /
  `2C 2`), tile animation `FF DB`, waterfall objects `FF D3`, color math `FF 26`, wooden cage `FF 7D 6 6`. The Bubble
  Chip is drawn still on the pedestal (BG2): no OBJ palette is left for it.
* 3-1's end = SB6 Unity's (and SB3's) rule: its two CoreMechanisms (Unity (39, -4) / (47, 2) = cells (3, 9) / (11, 3),
  soft-block cells `$30` drawn as Unity's animated core, 5 pictures) burnt, not its enemies: `w3s_start` (op `FF 1A F6
  0E`) adds `$40` to `$1D50` once the map is in; `w3s_task` watches the two cells (`$1052` != `$30` = burnt: the core's
  cell and the one above get the "nocore" picture's water, in the water's animation: `sb1_stages` `variant_anim`,
  pictures `sb6_3-1_nocore_w1..w5`), both gone -> the portal sound, `$1D50` = 0 (SB5's clear
  task then runs the type 0D clear script). `w3s_open` (from world1's `.queue`): 60 frames later the room opens
  (World3GateOpenedSequenceController): `stage_anim`'s manual row (frames held 0: `!PIC` = picture | `$80` sends it) puts
  the pedestal without the bubble and with its ladder, the roof cells whose priority changes get their "after" ids,
  the ladder cells (7, 5) / (7, 6) become floor, and the Bubble Chip's crash starts (`crash_start`, Unity's values,
  `world3.crash_data`): its piece (BubbleCrash.png, OBJ palette 0 = the bombs' `$58`, entries 4 / 3) goes into a free
  OBJ page (`$1D00` = `$FF`, from 15 down, marked `$7E` while it runs) through SB5's VRAM queue; `w3s_oam` (from
  `wmap_oam` in 3-1) draws OAM slots 112-119: 6 pieces around the chip 60 frames (the upper ones under the roof:
  priority 2), their blink (15 frames), then the crash sound and 8 pieces thrown (2 tiles away with a 4-tile arc, 2
  tiles more with 3 bounces; hidden above line 24, the HUD), their blink, the page free again. The crash sound = Unity's
  "World 3 Buble Crash.wav" as clip 5 across 3-1 through 3-6 (`voice_sfx.GATE_SOUND`).
  PKIND 3 finishes loading it when the pieces show, 2 plays it when they fly. The cores use PKIND 0.
  In 3-3 through 3-6, `GATE_ONLY` preloads the clip below part B during the initial SPC upload.
  The unused start pointer holds the preloaded block count. These stages keep their original jingles.
  The door in 3-1 is (7, 5) (`world3.DOOR`),
  never drawn (world1's GATEKIND).
* A core burnt = an enemy's death (the owner's call: no OBJ page or colors of its own): SB5's enemy death puff (type 0
  animation 6 as `bombs.remap` leaves it, read by `world3.puff_data`: tiles `$0FB` / `$104-$10B` of sheet `$23`, moved
  to where SB5 loaded it (`pbase`: its page in `$7E:30AA` / `$30EA`, the tile base `$C0:1F03` gives; `$C0` on 3-1, so `$0DB` / `$0E4-$0EB`),
  OBJ palette 0) drawn by `w3s_death` (a task of its own: SB5 holds the main loop's sprite pass once the stage is clear)
  in OAM slots 120-123 (2 a core, priority 2: under the leaves), 4 px over an enemy's spot, and SB1's enemy death sound
  (`game_sfx.CMD_ENEMY` through `$018C`, as `gs_enemy`).
* The exit (`w3s_seq` then watches it: `exitw`): a seat on it (`$1CC8` bit 7) on the stage's first clear
  (`world3.PEND`) starts the celebration (`features/w3celeb.py`, `asm/w3celeb.asm`, Unity's
  World3EndStageCelebrationEffect, 141 frames): its triangles = color math (`$0313` = `$10`, `$0314` = `$33`: add the
  fixed color, Unity's cyan x alpha, on BG1 / BG2 / OBJ / backdrop) inside window 1 (`$0308` bit 5), left / right per
  pair of lines by HDMA 7 from a WRAM table rebuilt every 2 frames (`$7F:E200` / `$7F:E300`: the lines over the
  triangles window off, then their ROM body; `$0314` != 0 keeps the HUD's line-31 IRQ off the color math); its stars
  = 16 x 16 OBJ pieces (a small / big star, OBJ palette 0 entries 4 / 15) in a free OBJ page (tried again every frame
  until one is free), OAM slots 112-121, priority 3. The crash, if still on, is over then. Everything is given back at
  its end or when the stage changes.
* Roof: Unity's Roof tilemap (the bushes, the Bubble Chip; order 10, the bombers 5, the Indestructibles 1) = its own
  pixels only, on BG1 (`sb1_stages` `roof_bg1`; its colors from `sb6_3-1_roof.png` / `_roof_open.png`, quantized by
  `tools/unity_stage31.py` in the field's 3 palettes as units of their own): metatiles of the roof's pixels over a
  see-through background, their tiles in set 4 archive `$F9` (`ROOF_ARC`, loaded by 3-1's type 02 `27 F9` instead of SB5's
  `0C 24`) at VRAM `$1B00` (tiles `$1B0+`, `ROOF_TILE`; BG1's map is `$4000`, BG3's `$3000`), BG priority set: only the
  green leaves cover the bombers (OBJ priority 2); cells under it are `$40` (no soft block scattered there). The BG2 field is drawn without the roof, so the water moves under the
  leaves and the bubble. `w3s_task` draws the roof as the screen starts lighting up (INIDISP shadow `$0300` off forced
  blank, ~18 frames after the map is in; `$7F:0000` is SB5's decompression buffer before that, where the cell queue is);
  the room's opening draws the cells whose roof changes (`roof_after`). Flames: on the BG2 field under the roof, as the
  sprites (owner's request; the one stage whose flames are not on BG1): `w3s_task` sets `$0F61` = 2 and clears `$1D1A`
  bit 1 with the roof (a flame gone then draws the field's metatile, `$C5:1F71`), the flame tiles drawn over the water
  cell in its 7 most used colors (`sb1_stages` `flames_field`, palette 2 entries 1-7); `w3s_none` / `w3s_dense` /
  `w3s_flame` (hooks `$C5:1F68`, `explosions.SKIP_JSL`, `$C5:1F77`) do nothing on 3-1 now (empty quadrant table).
* The soft block over the moving water: `sb6_3-1_soft_anim.png` (the soft block over the water cell of each of the
  water's 6 pictures) in the water's animation group (`sb1_stages` `soft_group`). The water moves everywhere else too
  (`tools/unity_stage31.py`): round the stumps, in the bushes' gaps, by the cores and the pedestal, but in the 8 x 8
  tiles the cores' animation or the opening changes; a cell can mix animations by quadrant (`sb1_stages` `squad`).
  43 tiles x 6 pictures: `stage_anim`'s blocks are allocated a stage at a time, up to 4 banks (`mvnb`).
* The Bubble Chip bobs (Unity's BubbleChipFloatBobber: round(2 sin(2 pi t / 1.6 s)) px up): `sb1_stages` `roof_float`
  (picture tiles x 14-18, y 5-10) gives those BG1 tiles a run of 30 free slots of the field's archive (column after
  column) and metatiles of their own (the same before / after the opening); `world3.stage_code` stores its two pictures
  (with / without the bubble) as per-column streams (planes 0-1, then 2-3, 2 bytes a pixel row, 2 rows of padding over
  and under), and `bobtick` (every frame from `w3s_task`, then from `w3s_seq`: SB5 ends the stage's tasks at its clear) sends the 5
  columns, 2 a frame, through SB5's VRAM queue whenever the height or the bubble changes (bubble gone once `!STEP` >= 2;
  the chip gone, blank columns, once a seat is on the exit: `!STEP` 4, `w3s_seq` ends after sending them).
* A World 3 stage's exit (Unity's World3EndStagePortalEnemyCleanup): once a seat is on it (`$1CC8` bit 7 and `!STEP` >= 4)
  every enemy still alive dies as by a flame: `knight_hit` (asm/world1.asm, SB5's enemy flame test `$C3:49EC`) gives it
  its last hit (`$1662,x` = 1, `$085F` = 0, on through `$C3:49F3`: SB5's death, puff and sound). Checked by the w31 scenario.
* 3-1's rain (Unity's Stage31RainEffect; `features/w3rain.py`, `w3s_rain` in `asm/w3stage.asm`): on BG3's field rows 5-27
  (blank in a stage but "STAGE n-m" on rows 14-15, columns 11-20, until the fight starts, `$0AEE`, and the pause: it starts as
  the screen lights up, and a frame's words on that text, last in its list, are not sent before the fight), priority tiles, no new
  color: BG3 palette 7 entry 2 (CGRAM 30, 232 240 248) for a drop's body and palette 2 entry 3 (CGRAM 11, 120 192 248) for
  its fainter pixels. 48 tiles at BG3 `$1A0` (VRAM `$5D00-$5E7F`), 17.6 KB in `title_fc`: 96 drops laid out over 160 frames
  that repeat; per frame only the map words that change, `[address, word]`, sent by one general DMA of mode 4 to `$2116`
  (A -> `$2116-$2119`: scattered VRAM words without a CPU loop; ~90 bytes a frame). Ripples (3 words at most a frame) are
  written by the CPU only over a free cell (`$1052` = 0). First in the NMI chain of `$C0:F41D`, before SB5's VRAM queue; the
  pause clears PAUSE!'s rows in the NMI that sends it, the panel's rows 10 / 13 / 16 one NMI after the menu's first (no `sea` before: the menu's first NMI needs the whole VBlank), so its text goes over them, and it rains on round the menu's panel
  (`w3s_rainp`, called by `pause_nmi` after the menu's rows; a frame's words are sorted: off the panel, on it, on the start's
  text). `$7F:FDFA` 0 off / 1 tiles / 2 on / 3 pause.
* 3-1's players in the water (Unity's World3WaterRippleTrail / PlayerWaterSubmersionEffect; `features/w3water.py`,
  `asm/w3water.asm`, unpaused main loop passes from `w3s_oam`: the bodies every second one): (1) a seat leaving a cell of open free water leaves a wake
  there (U open behind it, 4 pictures, ~0.65 s), drawn once its body is wholly off the cell and gone as soon as a seat comes
  over it: BG1 (the roof's layer, see-through there; cell (c, r) = `$3000 + 64 r + 2 c`) without priority = over the BG2
  field, under every sprite; 22 tiles at `$340` (VRAM `$3400`, BG1's lower screen, never shown) in the rain's colors (CGRAM 30
  = palette 1 entry 14, CGRAM 11 = palette 0 entry 11), 12 slots of 4 `[address, word]` sent whole by a mode 4 DMA after the
  rain's (an unused slot points at BG3 map row 31, never shown). (2) the lower 8 lines of
  each bomber half water: windows 1 / 2 from HDMA 6 (mode 4 on `$2126`, 2 tables in WRAM) around them, where OBJ is off
  the main screen (TMW) and on the subscreen (`$0310` = `$10`) and BG2 is averaged with it (`$0308` = `$AA`, `$0313` = `$12`,
  `$0314` = `$42`): translucent in any OBJ palette, in the sprite's own shape; only sprites change in a window, so one
  window can cover several seats on the same lines (more than 2 at once). None on a Louie, a bomb, a soft block, the
  opened ladder, dead. Off while paused (the panel's windows) and from the moment a seat is on the exit (the celebration's).
* While `$1D1D` = 1 SB5 skips the tasks whose type (`$0AF1,slot`: the byte after the `dl` of `JSL $C020A1`) is `$11-$7C`
  (`$C0:2303`); `$7D-$7F` and up to `$10` (the pause's own) run on. 3-1's water moves on
  during the pause (Unity's) because the NMI sends it (`sea` in `asm/w3stage.asm`): straight from ROM, 4 parts of a picture in
  its first 4 frames of 8, so it also skips the copy into SB5's VRAM queue (172 bytes of MVN a frame).
* Music: 3-1 = SB3's own "Swamp Attack" (`w31sb3`, below, 3-2's music; the MIDI version `w31m` is kept unused), the Hall = level-warp-screen.mid (`w3hm`), by
  instrument on SB2's samples as 2-6's, the bass on entry `$26` (never SB2's `$09`, the owner's rule); the Hall plays no
  start jingle (`gs_sound` swallows group 0 `$20` in mode `$33`, Unity's has none); 3-1's type 01 `FF A0 08` / type 0E `42 08 00` (`$C632AE` / `$C632BA`, copied
  into the Hall's record too) -> id 6 (`sb1_music.ZONE3_SCRIPTS`), `sb1m_song` uploads the stage's own list.
* 3-1's flies pass over the soft blocks (Unity's FlyMovimentController is a ghost's, SB3's too): `sb6_fly`
  (`asm/sb1_enemies.asm`) takes bit 5 out of the actor's cell mask `$167A` (`$E8`; `$C3:4DD9`, `$C3:457E`) before SB5's walker
  `$C3:4B5A`; with a core right ahead the bit is back (Unity's CoreMechanisms are no Destructibles).
* 3-1 at 4 players: the room's crash sound streamed at the cores' end was a third of every frame (34-41 fps for a second);
  a gate's sound that fits the voice ring below part B (`vs_room`) is now loaded on idle time after "start" and waits there.
* 3-1's enemies = Unity's room 3, one each, near the middle (`world3.ENEMIES`: 4, as SB5's 4 flies before): Fly (SB5's type `$11`, object
  type 9, now type 01's walker record), Frog (`toad`, `$4B`), Flower (`$4C`), BusterSlime (`slime`, `$4D`); Unity's Trent and LizardMan left out
  (32 x 32 pictures: no OBJ pages). One sheet `sb6_w31` (128 tiles = 4 pages, set 8 archive `$3F`), two palettes: `$3D` Fly + BusterSlime,
  `$3E` Frog + Flower (`sb1_enemies.W31_CELLS`), mapping page 0. `asm/w24.asm`: `sb6_flower` (Flower, BusterSlime: 1.5 cells a second, one animation
  for the 4 ways); `sb6_toad` (0.25 s still, a jump of 2 cells in 90 frames, 32 px high (`$0680`), onto a cell without wall, bomb, soft block or core;
  in the air `$15A2` bits 2, 3: no flame, no contact; every 3 jumps its joke); its shadow = 2 sprites after SB5's OAM
  (`toad_oam`, asm/w3stage.asm). The exit's cleanup kills a Frog in the air as it lands. On the ground its 3 lowest lines are under the water as the
  players' 8 (`toad` in asm/w3water.asm, a 5th body in its windows; `TOAD_LINES`). With the 4 pages no OBJ page was left for the Bubble
  Chip's crash: the exit portal takes the enemies' tiles and colors as 3-2's (`exit_kind`, `EXITKIND1`) and 3-1 is in `lend_w1` (the 3 pages
  kept for the portal go to the pool). 58 fps with 4 players.
* 3-2 (`$2C`, SB5's own 3-2) = SB6 Unity's Stage_3-2 room 1 with 3-1's rule (two CoreMechanisms, the Bubble Chip on its 3 x 3
  pedestal, the ladder, the crash, the exit and its celebration): `sb1_stages` "sb6_3-2" (theme `$30`, set 4 archive / palette
  `$F9`, roof tiles `$FB`; pictures by `tools/unity_stage32.py` from a local copy of the Unity project), the room's own exit replaced by the pedestal
  (owner's request). `asm/w3stage.asm` is assembled once a stage (`world3.SPECS`, `!S32`); the hooks point at 3-2's copy, whose
  entries go on to 3-1's on any other stage. Cores (13, 3) / (1, 6), door (4, 3) (`world3.SPECS`). The volcanoes, the lava and the cores move by
  `stage_anim`; a cell can mix animations by quadrant (`spread`).
* 3-2's cores are 24 high: no soft block on the cell above each (`FF D6`, `world3.CORETOPS32`; one hid the core's glass).
* 3-2's exit portal is never drawn, and in the enemies' tiles and colors (`world3.exit_kind`): the real portal's 12 tiles and
  palette found no room (both enemy sheets, the bombs, 4 players + Louies): `$C0:18F6` scanned the OBJ map again every
  frame (30 fps for good, no way out). Same reason: the cart and the leaps ask for palette slots 3-5 (`$0348` = `$38`), where the
  enemies' copy is, never 6 / 7 (P4's, the Louies').
* 3-2's mine cart = SB5's own (Battle Stage 8's task `$C5:5D06`) on Unity's BattleMode9MinecartController route (`world3.rails32`,
  written into `$1BB2`: 1 right, 2 down, 4 left, 8 up): A (12, 7) .. (13, 12), out of the bottom, in at the top, (13, 0) .. (1, 1) ..
  (4, 11), over the lava to B (10, 11) and back. `cart_obj` (`$C5:5F35`): tiles of sheet `sb6_w32a` (Unity's MineCartHorizontal /
  MineCartVertical, its 11 colors in 5 of its own + black + white of the Grein's palette `w32g`: `unity_enemy_sheet.W32G`; the curves show the first). `cart_tick` (`$C5:5DB8`, every frame of a ride): the wrap (object y -/+ 192; upward 5
  pixels early: SB5 looks for a rail over row 0 there) and the 80-pixel jump (`$0680` = height, up to 32, SFX `$23`). Its
  stations and the cells its rider gets off on never hold a soft block (`FF D6`: else SB5 bounces the rider over the walls).
  Rolling sound `$59` (Hudson SFX `$6B`, `$56B0` in the zone's set): SB5's 4 strokes asked again every 10 frames; here, as Unity's 0.2 s
  clip looped without a gap, a sequence of 3 strokes x 5 over SB5's bytes (`portal_sfx.ROLL`, sent with the stage's song), asked again
  by `cart_tick` every 35 frames (before its end), silent in the jump, at once after it; `cart_roll` (`$C5:5FE3`) mutes SB5's request there.
  `cart_burn` (`$C4:4219`): a soft block under it burns as in a blast (`$C5:441D`); SB5's frees it at once with a puff (object kind `$6F`).
  `cart_hits` (`$C4:4289`): who the rider hits, every other frame on 3-2.
* 3-2's flame leaps (Unity's Stage32VulcanFlameLeap: one at a time, (4, 8) - (6, 6) or (12, 6) - (12, 8), either way, 4 flames, no hit):
  `w3s_leap` keeps the time, `leap_oam` adds the flames to the OAM after SB5's builder from `world3.leap_table` (x, y, tile, flips per
  way and frame). SB5's own (4 objects of kind `$0C`, `FF F7`, dropped) cost 5-8 fps with 4 players; one of them is made once, never
  drawn, to keep the tiles and colors loaded. `world3.lava_kinds`: the kind's own
  record, read by world1's `w1_kind`.
* 3-2's heat (Unity's heat wobble): BG2 and BG1 scrolled -1 / 0 / 1 pixel by runs of lines, HDMA channels 3 / 4 (`$210F` / `$210D`), 20 tables
  (`world3.heat_tables`, a step every 6 frames, lines 26-223: the HUD and its IRQs stay out), set in the NMI at `$C0:F438`
  (SB5's `$420C` write); in the pause too; nothing on another stage. Sprites do not move.
* 3-2's enemies = Unity's room 3 (`sb1_enemies.KINDS`, `asm/w24.asm`): Rockun (walks 5 s, then a rock 2 s, no flame hurts it), Gashin
  (a bomb next to it or put ahead of it: onto its cell, mouth shut, then Unity's 6 `eatFrames`, `!WSPD` 2 / 1) and Grein: every 5-9 s copies of it on the open cells 1 and 2 away in 4 ways (the far ones 15 frames
  later), 165 frames; they hit the players only (`gr_touch`, one seat a frame: `$15A2` bit 6), never an enemy. The copies are no objects:
  `gr_send` queues their 32 tiles (sheet `sb6_w32c`, 4 a frame) into a free OBJ page (15 down to 5, given back after), `grein_oam` adds
  their pieces after SB5's builder; state `$7F:E120`. Sheets `sb6_w32a` / `sb6_w32b`, 2 palettes shared with the cart and the leaps. Four
  enemies (`world3.ENEMIES`: a Rockun in the middle of the seats, the others outside): six and the cart took 4 bombing players to
  ~40 fps. The sheets have `room`: more tiles for 16 x 16 pieces (half the sprites).
* 3-2's music (`w32sb3`) = SB3's own "Firestorm" (its music id 13): what Unity's Stage_3-2Room3.wav is a recording of (two bars more of intro).
  SB3 (J) uses an older build of SB5's Hudson driver, so its sequence is played as it is (`sb1_music.NATIVE`, `sb3_song`; ARAM image
  `assets/sound/sb3_firestorm.bin`, header `$400E`), its ops rewritten (`sb3_track`): SB3 `D9` / `DC` and percussion volumes are S-DSP
  values and `EE n` a volume too, SB5's an index 0-`$4F`; `E2` has 2 arguments there (the waveform is op `FE 5-7`), 3 here, and the speed of `E2` / `E9` the other way (`old_rate`); pan runs
  the other way (30 - p); song header `[mask][8 pointers]`, `01` timebase, `04 n` instruments, `03` percussion, `00`. Pitches, lengths, tuning
  equal (checked note by note on the S-DSP log). Its 1.8 s drum loop (16 KB) is at 0.6 of its rate to fit. Mix: gains per sample from an NNLS
  of SB3's stems against Unity's WAV (kick x 0.7, bass / hits x 1.15, organ x 0.8). The MIDI version `w32m` is kept unused (the owner: irritating).
  `F1 n` (slide): SB3 forgets the note before it, SB5 does not, so a section's first note slid from the last section's, another instrument's
  (0.1 s of hiss at 21 s): `sb3_track` writes `F1 n` after that note.
* 3-3 through 3-8 use the same conversion as 3-2. Run `tools/sb3_song.py extract ID NAME` with
  (14, w33), (17, w34), (16, w35), (15, w36), (18, w37), (19, w38) from the local Japanese cartridge dump.
  The last three are musical choices. The Unity finale did not have a clear match. World 3 hall and credits stay unchanged.
  `sb1_music.NATIVE` keeps the SB3 sequences and resamples individual BRR instruments to fit stage voices.
  Both boss lists share sample blocks under different SRCN indices. The earlier MIDI scores remain available offline.
* 3-1's music (`w31sb3`) = SB3's "Swamp Attack" (its music id 12), the same way (`assets/sound/sb3_swamp_attack.bin`; loop 71.4 s). It has subroutines
  (`DF addr .. FF`: `sb3_track` / `sb3_calls`). Samples 33 -> 19 KB: `NATIVE` `slow` (hat `$16` at 0.3 of its rate: it plays at 3.8 x the S-DSP's;
  `$11` / `$18` 0.6, `$15` 0.8: -27 dB or less cut; drum loop `$1A` 0.55); 244 bytes of ARAM left. Every gain x 1.5 (as loud as the other stages').
  ROM: a 6 KB list + 17 KB of samples at `$C8:B800` (`RAW_TAIL`, region `free_c8_sb3`, sent raw). Finding and taking SB3's songs (`$C0:07A1`,
  A = id): `tools/sb3_song.py`, `.claude/skills/sb6-sb3-music`.
  Id 6 through `$C6:33A3` (`42 08 04 FF A0 08`) / `$C6:33B3`.
* Seat starts on 3-2 = Unity's inner square, (3, 5) (7, 5) (3, 9) (7, 9) (`world3.SPAWN32`: P1 / P2 in `$C6:3462`, P3 / P4 in
  asm/coop_e4.asm `anchors`). `e4_reserve` keeps only each seat's 3 x 3 clear there, so that the soft blocks close the middle, where
  the Rockun starts; `coop4_check` takes an enemy inside the square only if soft blocks keep it from the seat.

* In 3-2, `e4_reserve` sets bit $10 at $7E:2771 before the random soft blocks. This leaves the Gashin
  at (1,8) a free step to (1,7) even when (1,9) has a block. Covered by `w32en`.
* 3-3 .. 3-5 (`$2D-$2F`) = SB6 Unity's room 3 of each stage (`tools/unity_room3.py` -> `assets/stages/sb6_3-N_*`; `world3.ROOM3`:
  grid, pedestal = `door`, 2 cores, set 4 archive / palette ids `$FC-$FF`, `$E0-$E3`, themes `$31-$34`; SB5's own scripts minus
  `world3._room3_drops`), 3-1's rule (`asm/w3stage.asm` KIND 2 + gimmicks `asm/w3gim.asm`, chosen by `gim_defs` / `iglu_defs` /
  `elec_defs`). Enemies are stage-local (`sb1_enemies.LOCAL_KINDS`, types `$4E-$5E`, set 8 archives `$40-$47`, palettes `$3F` /
  `$40` per stage: `LOCTAB` / `LPALTAB` in asm/bombers.asm), one routine `sb6_w3e` (asm/w3en.asm: a state machine a kind);
  SB5 holds a stage's start for ever with more than 5 enemy kinds. SB3 IDs 14, 15, 16, 17 in stage order. Gimmicks:
  3-3 geysers (SB5's launch physics, `$1152` bit `$20`, Unity spray kept outside reef tile reduction), water pushers (`gim_pads`, cells $32 and $87 between solid rotors), turbulence (BG1 / BG2 waving lines by HDMA 3 / 4), a school of fish (4 pixels across and 1 up per tick) and bubbles from broken blocks (asm/ocean.asm: 90 frames, 1 px a frame up to the HUD, blinking in their second half; SB5 leaves free OAM entries as they
  were, so the last 8 are put off the screen each pass);
  3-4 quicksand (SB5's conveyors on `$1BB2`), sandstorm; 3-5 snow, igloo roofs (a bomb's centre flame on `IGT`: the roof as OBJ, OAM
  124-127, jumps 2 s; BG1 roof cells blanked meanwhile: `iglu_cell`); weather (`features/w3weather.py`): BG3 map rows 28-55, tiles
  `$1A0+`, HDMA 3 mode 3 on `$2111` (a 40-line period, scrolled by `wx_nmi`), only while the fight is on (`$0AEE & $7F`), map sent
  again 20 frames after a pause.
* 3-6 (`$30`) uses SB5 ZONE 3-12 (mode `$36`). `sb1_stages.factory` decodes map `$33`, theme `$12`
  and archive/palette `$10` from the base ROM. Transparent pixels of soft tile 2 show floor tile 3 on BG2. The shared World 3 loader adds the two cores and the
  3x3 Bubble Chip pedestal. `world1.py` keeps the three original type 06 `FF F6` roots and their SB5
  routine at `$C5:58FF`. Their sound is the stage's own SFX `$61`: group 2 ID 62
  locks the SPC with this music bank.
  The rebuilt theme reserves conductor IDs `$2B` and `$3E`. The two music asset names identify the original
  imports: 3-4 plays w36sb3 (ID 15), 3-6 plays w34sb3 (ID 17).
* Enemies of 3-3 to 3-6 (`asm/w3en.asm`, `asm/w3fx.asm`, state in `asm/w3defs.asm`): Unity's controllers, kind by kind (times and
  ranges in `LOCAL_KINDS`; speeds in 1/256 pixel a frame, `w24_step`). Shots (web, star, spear, rocket, snow, ball and chain, fire, shadow,
  blast, the IceTower's 4 small ones 0.5 s after its death) are 8 places drawn by `fx_oam` after SB5's OAM builder from the enemies' own
  sheets (`W3_FX`): no object, no OBJ page. Poses that do not fit 96 tiles are streamed (`stream`): unpacked in `$7F:1000-`, sent 4 tiles
  at a time through SB5's VRAM queue (`$0355` / `$0357`), the two halves swapped once the queue has passed them. The small IceTowers
  need no stream. SB5's own animation step may change a streamed actor's mapping on a pass when `st_tick` does not run (a broken jumper for a frame):
  `st_fix` (JSL from `asm/oam.asm`) puts the shown pose's back just before the drawing. `%ek` leaves the flags of X, not of A.
* 3-6's enemies are Unity's (Gurun, MechaBomb, Machinda, Dash: types `$5C`, `$5B`, `$5D`, `$5E`); SB5's `$19` / `$1A` are no longer there.
* `$7E:012A` is 4 on every stage whoever plays (a seat may join): `e4_spawn` counts the seats' objects to leave the Fishman (3-3) and the
  Faroh (3-4) out with 4 seats (42 / 41 fps with them, 54 / 56 without). 3-4's Crawler too (`coop4_check.py 2E`: 43 fps with it, 58 without). Known: `portal` `w3play` still finds one second at 43 fps in 3-4 (4 seats bombing while both cores open: the web's pieces); 3-5 49-54 fps. Before, nobody ever met them.
  3-4 stays with 2 enemies at 4 players for now (the owner, 2027-01-02).
  Checks: `qa_check.py portal --tag=w3foes`.

* 3-3 .. 3-6 in Unity's colors (2027-01-01): `sb1_stages` `fit`: the pictures keep Unity's own 5-bit colors (`tools/unity_room3.py`
  no longer cuts them to 3 palettes) and the build fits BG palettes 4-7 (`tools/sb6/palfit.py`: k-means over the 8 x 8 tiles, a color
  dropped where it costs least; `_fit_stage` weights: cores 12, geysers / currents 6, pedestal 3, soft block 20, scenery with
  only walls round it 0.25). BG palette 7 (CGRAM 112-127) was unused on these stages (the character select's leftovers, same in
  the pause). Their roof archives go on into VRAM `$2000-$2FFF` (tiles `$200-$2FF`, `ROOF_MAX` `$150`: no map named them).
  3-6: cores laid over SB5's floor by their own pixels (`factory` `overlay`), no scenery round them any more.
* 3-6's belts: `$1BB2` / `$0F64` / `$8F` as 3-4's quicksand, `ROOM3[$30]["conv"]` = SB5's `FF 80 03` lists (`$80:ABFC` / `$80:AC19`) less
  the belt ending under the pedestal (floor now: `BELT_OUT`); stripes = an animation group of 4 pictures, 12 frames each (Unity's
  5 fps; SB5's color cycle 9 turned into tiles). Bombers and bombs ride at SB5's 0.5 px a frame (Unity: 1.25 tiles / s); as in
  Unity, enemies do not.
* 3-6's lightning (`world1.shock_timing`): SFX `$61` = Unity's Shock.mp3 (`sb1_music.WORLD3_SFX`), conductors lit 7 x 8 frames, 120 frames
  of lightning, 10-18 s apart, each pair on its own (Unity: 1 s, 2 s, 10-20 s).
* 3-5's igloos: Unity's TopIglu (order 10) is on the roof layer under IgluRoof (order 11); while a roof jumps its cells show their
  ids without it (`roof_base`, `igc0` = [cell, id, id without the roof, quadrants]); the OBJ roof is the first OBJ then (`iglu_nmi`,
  `$2102` / `$2103` = `$F8` / `$80` after the OAM DMA), over the bombers; SFX `$61` = RoofIgluFly.wav as the bounce starts. P1 / P2 start at
  (7, 1) / (13, 3): Unity's World3RoomTwoTransition.

* 3-7 (`$31`, SB5's 3-7: map `$2D` its own; `world3.BOSS3`) = SB6 Unity's 3-7 (World3HallStageSevenSequence): the Hall with the hard
  blocks its sequence drops (`tools/unity_hall37.py` -> `assets/stages/sb6_3-7_field.png`: rows 1-2 walls, SB5's pillars on rows
  3-11; `sb1_stages` "sb6_3-7", theme `$35`, set 4 archive / palette `$E4`, flames on BG1 by its own `FF 79 01`), Unity's 14
  DestructibleCells as fixed soft blocks (`FF F1` list 1 = SB5's `$21`'s, zone 2, out of the chain: pointer `$C2:39D9` repointed,
  SB5's 24-byte list kept; `FF F2`: no random ones). The Pretty Bomber = SB5's rival (`FF 7B 01`, `FF 7C 03 7 5 5`: seat 4,
  character 5's AI and stats tables, type 08 root `00` as 2-6's) drawn as character 11 (`bombers.BOSS_CHARS` / `BOSS_STAGES`,
  `tools/boss_sheet.py 11` -> `assets/bombers/char11_*` from PrettyBomber.png, `bomber_ours` `BOSSCH2`, `world1.asm` `boss_row`
  `!BOSSTAB2`). Rival 5 of `rival_pal` / `rival_stats` takes 3 hits (Unity 6; the owner) and has fire 5, three search bombs, no kick and
  Battle's NORMAL AI. `e4_boss_check` (asm/coop.asm) makes it a boss stage (the rival in slot 4, P3 / P4
  two cells beside P1 (5, 9) / P2 (9, 9): Unity's row, one above the Hall's). Its record (world1.chain, `world3.STAGE_ROOTS`): no door; a type 04 root `FF 1A F6 10`
  starts `boss_end` (asm/world1.asm): once seat 4 is dead (`$15A2` bit 7) and its object gone, `$1D50` = 0 (SB5's clear:
  `$1D1A` bit 6, the clear flag at the end), `world3.BOSS_END` frames later `w3_exit`, `$1031` = the Hall, `$1D1E` = 4. SB5's
  death task never lowers `$1D50` for a rival. Music uses SB3 ID 18 (`w37sb3`). Pretty uses search on all three bombs with a 138-tick fuse.
  `qa_check.py portal` `s31_boss3` (also three real hits).
* 3-7 and 3-8 are fought in the Hall (2027-01-01, `features/w3fight.py`, `asm/w3fight.asm`; Unity's World3HallStageSevenSequence):
  no black screen, no STAGE w-s, no start jingle / voice / shield, their song at once.
  Field: `sb1_stages` `family`: both stages use the Hall's archive, metatiles and field colors (`build_member`; their blocks are the
  Hall's `variants`; the field in two palettes, `_two_palettes`, as BG palette 6 is the Venus's in 3-8); only the map, palettes 2 / 3 and the archive's entry
  are theirs. 3-7's burning block = `sb6_3-7_burn.png` (Unity's Destructible_2-3 over the Hall's floor; see-through pixels showed the blue backdrop).
  Held load: `closing` (asm/w3hall.asm, state 4) takes the portals away, sets `$7F:F01C` = 1; the NMI hook at `$C0:F403` copies the OAM shown and its
  tiles (VRAM -> `$7F:1000-$2BFF` -> OBJ tiles `$0C0`, `$140`, `$180-$1FF`, which no stage load writes) and leaves CGRAM / OAM alone from then on
  (`$80`). Meanwhile no fade (`$C1:084B`), no forced blank (`$C0:0642`), the PPU shadows kept (`$C0:31C9`), no map clear (`$C5:39D3`), the
  LZ decoder's output (`$C0:1B86`) to VRAM `$1000-$5FFF` read but not sent (the same tiles), the rest through the VRAM queue in 1 KB pieces; the HUD stays
  (asm/hud.asm). The fade-in task (`$C1:0838`) ends it in one frame. ~190 frames of still picture (the song's upload is most of it), 0 dark frames (184 / 201 before).
  Start: `map_draw` (`$C0:357B`) draws the Hall's floor, `$1052` loses the blocks on pass 1 and gets each back as it lands; 45 frames a fall, 135 from the first to the last
  (Unity's diagonals), OBJ page = one of `$1D00+13..15` once SB5 frees them (pass ~24), OBJ palette 3 borrowed and put back. The seats dance from row 10 to 9 (`dance`, their
  objects placed before the OAM builder). 3-7: the magic ellipse, she comes up, 363 passes in all; 3-8: `$7F:FB04` = 1 (what the start jingle did) at pass 35, so that the
  Venus's part starts once all is down (pass 213): first the Pretty Bomber comes up through the magic ellipse (`asm/venus.asm` `o_rise`, pictures
  `venus.rise_cells`, 3 x `!RISE` + 9 frames, her palette set again: the blocks' fall had put another back over it), then the Venus comes down and the beam takes her. From a black screen (Boss Rush, a retry) the same start, the chip's parts by `chip_show`.
  Sounds: a landing = command `$29` (a bomb's bounce), 7-8 frames apart; the entrance = SFX `$61`, Unity's World3HallBossEntrance (`sb1_music.FIGHT_SFX`, in
  the sound RAM its song leaves), in 3-8 also `$62-$64` the Venus's tornado, ice and invocations; her death = 1-7's clown's explosion every 16 frames.
  3-7's end: no death sound, she falls, sinks back into the ellipse, leaves the search bomb item. `qa_check.py hallfight`; fps 56 / 59 (coop4), ~33 for a second while 64 blocks fall with four Louies.
* Search bombs hover 6 px (1 up and down) over their cell, their shadow on the ground (`features/search_shadow.py`, `asm/search_shadow.asm`, hook `$C0:0B5D`): four times SB5's
  quarter shadow tile, at ground height while thrown, none while carried.
* Stage voices (2026-12-21): a ring's head of "start" is no longer a copy per stage: its list holds raw entries
  `[length, ARAM, ROM long]` after its end word (then `00 00`), sent by `vs_reset` with Hudson's raw mode as `sb1m_song`'s
  shared blocks: the blocks of 'start''s image but the last (the same bytes), then that last one (its own END / LOOP flags,
  9 bytes, stored once per kind) in ring order (`qa_check.py voice` follows the ring's writes in order). 90 -> 48 KB.

* 3-8 (stage `$6C`, SB5's zone 4 boss arena: its field on BG1, BG2 free; 2026-12-21): Unity's Stage_3-8 room
  (`sb1_stages` "sb6_3-8": pillars on even cells 2-12 x 2-10, the pit in the middle, theme `$36`, archive / palette `$E5`,
  no soft block: `world3.DROP_OPS`), its record `world3.VENUS` (op `FF 1A F6 0B` as 2-7's, `world3.BOSSES`), music
  SB3 ID 18 as 3-7 (2027-01-01; ID 19 is SB3's final boss. ID 18 = the song every planet boss's script asks for, `75 12 00` at `$C6:3593`, `35EC`, `3635`, `367E`, `36C7`, `371D`). Unity's Freezer Venus / Queen Oyobee = `asm/venus.asm`
  (rewritten 2027-01-01, `!CKIND` = 2 of 1-7's / 2-7's block, body type `$5F`; its head comment lists the phases and Unity's numbers).
  - Pictures: 37 of 96 x 128 at most on BG2 (22 hers, 15 the queen's, `tools/venus_assets.py`, `features/venus.py`) in the stage's unpacked block;
    `v_pic` keeps two buffers of 96 tiles and sends only the tiles that change (the next picture ahead). BG palettes 3, and 7 for the queen.
  - OBJ: her sheet (one page) + one of 4 sets in pages 12-14 (`v_set`: entrance, dolls, queen, death; raw in ROM), page 15 is lent to the Louies
    (`lend_w1`, `!objmax` = 14: with 4 Louies there is no other page). Her sprites are the LAST of OAM, without 2-7's rotation: a full line drops its first
    sprites (34 tiles, fetched from the last). Rotated to the front, ice and tornado lost up to 11 of 16 lines beside four seats and their bombs,
    and were white / gray on a white floor: the "invisible ice". The tornado is drawn in two blues (Unity: two grays), its harmless trail in gray.
  - Her ground point starts at y -8 (BG2's line past the mask): at -48 the picture wrapped round to the bottom lines. `v_place` does not call `$C3:4CFC`.
  - Hit and touch = Unity's 14 x 8 px at her feet (old: 28 px higher, on her body). 11 hits (HARD 14, HARDCORE 12).
  - Tornado: cell by cell on the free cells (`t_best`), turns back at a bomb, ends in a flame, on a player, after 6 s. Ice: over the pillars, gone off the floor (Unity).
  - Queen (HARD, or P1's L + R in the entrance; below half the hits): ice wave, snow, crown on a path of dots shown 0.7 s (every other dot each frame).
    A frozen seat's pads are emptied by `ven_pads` (from `intro_pads`).
  - Less than Unity: 4 snowflakes follow the players (6), no snowfall, no own cast sounds, the crown's tip under the HUD on row 3.
  `qa_check.py boss38`. Its death -> `$1031` = 7: the credits.
* Credits (mode 7, SB5's freed Password; `tools/sb6/features/credits.py`, `asm/credits.asm`; 2026-12-21): SB6 Unity's
  ending text (63 lines: titles green, headings yellow, names white; + the SNES version's lines) in PressStart2P 8 x 8
  (2bpp, shadowed), BG3 only (map `$4000`, chr `$5000`), rolled 1 px every 2 frames (`ROLL`), each 8-px row written as it
  comes in at the bottom (`cr_roll` builds it, `cr_nmi` sends it: JSL from `pick_nmi`), held `HOLD` frames (or a press
  after 0.5 s) at the end, then the title. Record (`credits.scene_record`, `free_c7_options`): handler 1 = SB5's screen
  clear + `42 06 00` (its song; `FF A0 06 FF 9F`, the achievements' way from the title, came back from the upload one
  byte too far when reached from a stage: the VM then ran `FE 30` as an SB5 op and the CPU ran into WRAM), 2 = `FF 1A FE
  30` (setup), 3 = SB5's `FF 6F`, task 8 = `FF 1A FE 31` (the roll; ops `$30+` of `ach_op` go to `cr_op`), then `06 06
  0F 02`. Its song `credm`: an original piece (`tools/compose_credits.py`, 131 bpm, in the mood of Unity's ending music
  "144. TitleScreen-v1.mp3": a G mixolydian vamp, a bridge in flats) on the achievements' instruments, `sb1_music.STAGES`
  mode 7. `qa_check.py boss38` (its last checks).
## SB5's OAM builder, faster (`tools/sb6/features/oam.py`, `asm/oam.asm`)

* `$C0:146A` (the loop over the objects, `$049B` list) goes to `oam_loop`: blink, place, colors, mapping (`$C0:152E`), pieces
  (`$C0:15AB` new, `$C0:1640` unchanged since last frame), the animation timer's common case (`$C0:1254`), back at `$C0:14A3`. Same OAM,
  high bits and counters; ~40 % less time, every stage. SB5's `$C0:146F-$14A2` and `$C0:152E-$168C` no longer run (kept: they sit
  between live routines).
* `oam_in`: unrolled path of an object wholly on the screen (x 32-224, y 44-208, at most 16 pieces); the others = `oam_new`. The
  "draw nothing" mappings have a first piece at x `$4000` / -250: they stay on `oam_new`. A piece's tile offset may be negative: `clc`
  before the next one is added (else torn sprites).
* `c4_page` (asm/coop.asm) = `c5_dedupe`'s two searches ($1CD6, $1D00), unrolled.

## SB1 2-8's clown (Super Bomberman (USA), HiROM, file offset = address & `$3FFFFF`)

* Object `$1000`, created at `$C7:3CDA`: x `$88`, y `$5E` (obj; the face's
  center is y - `$20`), 18 hits (`$32`), `$0314` |= 8 (players and timer
  frozen), obj `$0E` = `$30`, `$0F` = 4, `$1E` = 8 (OBJ palettes 4-6, the
  white silhouettes 7). SB1 draws every piece 8 px left of obj x.
* Intro: `$3D21` 224 frames, then the field goes dark by color math
  (CGADSUB `$9F` subtracting subscreen BG2: field about -(20, 22, 10) in
  5-bit, the clown -(4, 4, 0), the bombers untouched), `$3D4E` 128 frames,
  animation `$3A58` (N16 N6 I6 N4 I4 N4 I4 I6 N6 I10 N44, I = the eye
  glint), lights on, state `$24`, main routine `$3DBC`.
* `$3DBC`: target = nearest player (`$C6:39C0`); per axis acceleration +-1
  (x: + when the player's x >= its own; y: + when its y - `$20` < the
  player's) up to speed +-`$40` (1/256 px a frame; both doubled in state
  `$0C`), added unless the speed already equals the cap; position x
  clamped to `$3F00-$D000`, obj y to `$5000-$C000`. Flames: `$C6:370B`
  with `$2020` (cells within 32 px of the center); contact `$C6:353D` with
  `$1010` (16 px). Animation end (`$C6:2576`) -> `$C7:3EC9`: state =
  next[state], animation = anim[state] (tables `$C7:425C` word + next byte
  per state / 4, after-hit `$C7:428E`): 0 N255; 4 intro; 8 D10 E7 F13 ->
  `$0C` (hit `$2C`); `$0C` F128 (crying, fast) -> `$24` (hit `$2C`; speeds
  zeroed at its end); `$10` G255; `$14`/`$18`/`$1C`/`$20` N/D/E/G
  alternating with their white silhouettes 3 + 3 frames, 10 times (G 12)
  -> 8 (`$20` -> `$10`); `$24` N28 O22 loop (hit `$28`); `$28` N255 ->
  `$14`; `$2C` N255 -> `$18`. Pictures N `$2B58`, O `$3452`, I `$2C0D`,
  D `$2D7D`, E `$2E32`, F `$2EFB`, G `$2FC4`, white `$308D` `$3142`
  `$31F7` `$3389`.
* Hit (`$3EF1`): hits - 1 (0: death `$3FF8`), `$16` = `$60` stunned frames
  (`$3F6B`: no move, no flames, contact on, its animation plays, OBJ
  palettes `$0C-$0E` = `$C7:3FF0` (`0D 10 11` / red `12 12 12`) by stun &
  2), state = after-hit[state], 8 shots (`$C7:412A`, directions 0-7: speeds
  `$C7:421C` (0, -`$F0`), (`$A0`, -`$A0`), (`$F0`, 0) ..., offsets from the
  center `$C7:423C` (0, -48), (29, -35), (40, -8), (29, 19), (0, 32) ...;
  routine `$C7:4158`, OBJ palette 0, animation `$3C2E` 4 pictures 3/1/3/1
  frames, gone off the screen, contact `$C6:34FC` 8 px, over walls). Red
  palette: `7C1F 007F 0018 001F 000C 0013 001A 0119 0011 0017 0011 0012
  000C 053F 0011 01DF`.
* The dark seen in Mesen: CGWSEL `$02` / CGADSUB `$9F` all along; BG2
  (map `$5400`, palette 1) is a darkness layer, color 4 = (20, 20, 11)
  with an oval hole about 41 x 48 px with a 2-color soft edge (colors 1-2:
  (4, 4, 1), ...) on the face; its colors step down over ~24 frames
  (frames 1562-1586 of a run) and back up over ~8 (1786-1792).
* Death (`$3FF8`): `$0314` |= 8, 385 frames of `$3B8F` (G / white G) and
  the red flash, explosions (`$C6:31D7` with `$C7:40AA`: one every 4
  frames at the center +- (random & `$3F`, minus when bit 0 is clear) on
  each axis, animation `$C6:2F23` 5/4/2/1/1 frames, 32 x 32 = one 16 x 16
  tile mirrored, sounds `$15` every 16 frames, `$1B` every 32), then
  `$3BF9` sinks (G13 then 12 frames `$3507`-`$3A1C`, sound `$18`), the
  players' win pose (`$C4:1AD8`), 128 frames, the map.

## Super Bomberman 1's sound driver (ZONE1 map music)

* Boot: IPL upload to `$0800`, a second stage loader, then cold start
  `$0812` (clears `$0000-$07FF`, inits, writes `$68`/`$09` to ports 2/3,
  main loop `$0846`). All songs and samples stay in ARAM (`$0800-$A1BB`; SB1
  never writes above, Mesen fills it with power-on garbage); per-stage data
  is uploaded later. No echo on the map song (EDL 0, FLG `$20`).
* Port 0 = music / control, port 1 = SFX: a command is new when its bit 7
  differs from the last one; the driver echoes it. Port 0 `$37`-`$3F`: table
  `$0890` (`$37` = stop, IPL ROM on, `JMP $FFC0`; `$3A` / `$3B` fade in /
  out; `$3E` cold restart); lower values = songs (`$87`: world map song,
  ~60 s loop). Port 1: SFX 0 = cursor move, 1 = accept.
* Hack (`asm/title_music.asm` `sb1_*`, data from `world_map.sound`): on the
  ZONE1 map's music request Hudson's loader gets a stub at `$1100` (FLG
  `$E0`, `$F1` = `$B0`, `JMP $FFC0`) and `JMP $1100` over its `RET` at
  `$1041`; the IPL ROM gets a loader at `$0200` that takes 3 bytes per
  handshake (limited by the SPC loop) into the segments of its table and
  jumps to `$0812`; then `$87`. Only what the map plays is uploaded
  (`world_map.py` `DRIVERS` keep, 23 KB): `$0800-$231F` (driver, tables),
  samples 2, 4, 7 (song) and 6 (SFX 0) read from the World 1 songs'
  copies, SFX data `$89F0-$8B0F`, `$9D00-$A1BB` (map song `$9DDE-$9EE3`,
  maps), `$A200` on (SB6's accept instrument, directory, recording read
  from the accept player's). Samples 0, 1, 3, 5 and the other songs
  (`$8B10-$9CFF`) are not uploaded: in 120 s of the song + both SFX the
  SPC700 reads none of them (`tools/mesen/qa.lua` `aramuse`); only silent
  voices' BRR fetches pass there. The next non-SFX request sends `$37` and calls
  `$C0:0CCF` (SB5's own power-on sound init: sets `$58`, `$56`, `$03CD` /
  `$03CE` = `$FF`); the in-game SFX state `$0188-$018C` is cleared.
  Checked in Mesen: the key-on sequence and timing equal SB1's; stage
  music and in-game SFX after the map.
* World 1 stages play on Hudson's driver with SB5's stage SFX (SB1's player and enemy deaths: game_sfx). 1-1
  (stage `$0D`), 1-2 (`$11`), 1-3 (`$18`), 1-4 (`$10`) and 1-5 (`$17`) play SB1's World 1, 2, 3, 4 and 6 songs
  converted to Hudson songs (`tools/sb6/features/sb1_music.py` `STAGES`,
  see "Hudson songs"; `asm/title_music.asm` `sb1m_song`, table
  `SB1M_TABLE` = [stage, list] ... `$FF`), hooked at the start of Hudson's
  song upload `$C0:0E9C` (A = song; `PHY PHX`, then `$C0:0EA2`, ends with
  `PLX PLY RTS` at `$C0:0F10`), uploads its list instead of song 5 (SB5's
  ZONE1 samples) on that stage; the stage script loads set `$2C` + song 5
  unconditionally (`$C0:1171`) while the screen is black, so music id 6
  (`[$2C, 5, 1]`) and the start jingle (group 0 `$20`: command 2) only send
  commands. The list keeps SB5's commands 2-4 (jingles, `$3E00-$4240` with
  their samples) and makes command 1 SB1's song. Uploading it at music id 6
  instead (after the jingle) froze the game ~80 frames. SB5's percussion
  sample (directory 2) of the start jingle never sounds (silent block in
  the lists); directory 3 (other jingles' percussion) is kept when there
  is room, else it names SB1's most alike sample (1-2: SB1's kick). The
  1-1 to 1-5 play SB1's own songs converted from Mesen DSP logs of SB1 (`sb1_w<n>_song.txt`,
  `tools/sb1_song.py`; 2026-11-22: back from the MIDI versions, which stay in `sb1_w<n>m_song.txt`
  for reference); 1-7 also plays SB1's own boss song (`sb1_boss_song.txt`, the owner's choice over the
  MIDI `sb1_bossm_song.txt`) and so does 1-6 (below). The boss song (1-7) and World 2's (1-2) are too long to leave the cornered
  sound's part B free (`NO_PART_B`): their lists take that ARAM too, which is safe because gs_song = SB1M_SONG
  never sends B (the cornered sound plays part A only there). World 2's piano (SB1 sample
  `$00`, nothing above 8 kHz) at a lower rate (`SLOW_RATE`) would free room, but re-encoding it to BRR is audible:
  grainy at half the rate (BRR noise -34 dB), still heard by the owner at 0.9 (-44 dB); it stays as it is. The clear
  jingle (0/`$21`) is a World 1 stage's last sound: it replaces the song (SB5's jingle samples only) and the next stage
  uploads its own list, so 1-2's "good" streams into the piano's ARAM then (`sb1_music.GOOD_RING`).
  coop4_check with the driver songs: 1-1..1-5 at 52-55 fps, 1-7 at 54.
  Since 2026-12-13 `tools/sb1_song.py` also takes what SB1 does to a held note (1-2's and 1-3's piano fades, 1-4's glides: the song text's
  `units:pitch:L:R` after the voice), played as pieces tied together (bit 3 of the note byte) with `D9` / `DA` / `D2` between them; vibratos
  under 50 cents (a few long notes of 1-1 and 1-3) are left out. Against Unity's WAVs: 2.3-2.6 dB, tempo within 0.5 %.
  1-6's duels (`$67`/`$69`/`$6B`) play SB1's World 5 song (`sb1_w5_song.txt`, song `$14`, command `$94`: half a bar of pickup + its 20 bars
  looped, 703 notes; `sb1_song.py --loop 2716.6667 --loop-start 60 --row-range 95 110`). Before: khinsider's `level.mid` (`sb1_w5m_song.txt`, unused),
  which had ~90 wrong notes, the kick and the snare swapped among them (`sb1_music.IMAGES`); the converter
  also takes channels 1 and 0 when a song needs them, as SB5's own songs do; at 12 units a row, `sb1_music.SONG_UNITS`: at 24 its
  4.2 ms ticks kept Hudson's driver so busy that the CPU's handshake `$C0:0E7F` waited up to ~20 ms per
  sound command, 1-6 at 47 fps with 4 players); their type 01 scripts load and play SB5's boss music (id
  `$0F` = set `$35` + song `$0E`, `FF A0 0F` while loading, `42 0F 00` after the intro): both name id 6
  now (`sb1_music.MUSIC_SCRIPTS`; a play op naming another id than the one loaded uploads it then, ~90
  frames frozen). 1-7 (`$68`) plays SB1's boss song the same way (`boss`: `sb1_boss_song.txt`, a DSP log of SB1 2-8 from its
  song command `$8A`; the MIDI version `bossm`, khinsider's `boss-battle.mid`, is kept unused; SB1 loops it over
  24.5 bars, so its sequence is cut in half bars; samples from `sb1_stage_boss.bin` = SB1 2-8's sound RAM;
  its 32 KB list is the first thing in `free_c7_sheets`, `sb1_music.LATE`). SB5's boss music (set `$35`,
  song `$0E`) is no longer played by a World 1 stage;
  SB5's ZONE1 song is no longer heard; its own samples (`$25`, `$26`) are freed (`free_dc_zone1`). The list overwrites set
  `$2C`'s sequence while `$03CE` still says `$2C` (set to `$FF`, music id 6
  would send the set again over the list): `sb1m_song` marks `SB1M_FLAG`
  and, on the next upload of song 5 for a stage without SB1 music, sends set
  `$2C` first (else that stage ran SB1's tracks over SB5's samples: random
  SPC code, a black screen after 1-2's door). Shared blocks (2026-11-28): a block of 64+ bytes that
  several songs upload with the same bytes (SB1's samples, SB5's jingles' samples) is stored once
  (`sb1_music.song_list`, label "block shared by ..."); a song's list = its own blocks, end word, jump
  address, then `[length, ARAM address, ROM address (long)]` ... `0000`, which `sb1m_song` sends one by
  one in Hudson's raw mode (`$03D1` = 1: `$4C` bytes from `[$48]` to ARAM `$03CF`, as `$C0:0EF9` sends a
  song's samples; `$4F-$51` = the entry pointer). The build decodes every list (`sent`) and fails unless
  it sends exactly the song's blocks; the 7 lists went from 225 KB to 82 KB. SB1's sample directory is
  DSP DIR `$2300` (World 3: `$2400`). World 4's song (SB1 song `$0B`) has
  fast runs of 30 ms notes: `tools/sb1_song.py --grid 8` puts the key-ons
  that would land on their voice's previous one on an 8-step grid. SB1's per-world sound RAM images
  (`assets/sound/sb1_stage_*.bin`, Mesen snapshot at SB1's first stage
  command) stay as the source of SB1's samples and of future conversions.
* Hudson songs (measured in Mesen on SB5's driver):
  * Song table at ARAM `$3000`: word -> table of header pointers (command
    1 = entry 0). Header ops: `01 mask` + a track pointer per channel,
    `02 shift` timebase, `03 n` + n instruments `[dir, ADSR1, ADSR2,
    release GAIN]`, `04` percussion, `07 0 EVOL-L EVOL-R EDL EFB FIR EON`,
    `08 0` no velocity byte, `00` end. The release GAIN must have bit 7
    set: the key-on code (`$1E61`) reads an instrument whose byte 3 is
    below `$80` as a 2-byte record and loads garbage SRCN/ADSR.
  * Notes: `key << 4 | tie 8 | length index` (index 0: a length byte
    follows; key 0 = rest); note = 12 * octave (`D2`) + key - 1. Ops
    (table at `$17D9`, `op - $D0`): `D1` tempo, `D5` quantize (8 = full),
    `D6` instrument, `D9` volume, `DA` pan (0-30), `DD n`..`DE` repeat,
    `DF addr` call / `FF` return, `EB` loop point, `EC` jump to it, `E1`
    detune, `E7` transpose. `FE n` (sub-op table `$1839`): 3 / 4 set /
    clear bit 3 of `$AE+x` (percussion mode), 0 clears bit 7, 1 / `E6`
    clear / set the voice in mask `$8D`. These survive a new song: a track
    that does not use them must reset them (`FE 04`, `FE 01`).
  * Time: the 4 ms timer adds `$38` / 256 ticks per period;
    `$38` = t - `[$12AD + t / 10]` - (t % 10 >= 5) for `D1 t` (table `00
    02 04 05 07 09 0B 0D 0E 10 12 14 16 17 19 1B 1D 1F 21 22 24 26 28 2A
    2B 2D`), >> timebase. t = 224 -> 5.565 ms per unit. A busy driver loses
    ticks (SB1's song runs 0.1-0.9 % slow).
  * Pitch with tuning entry `04 0C 00 CE` (`$FE00 + 4 * dir`): note 24 =
    `$0430`, linear in the big-endian multiplier (bytes 0-1); fine byte
    `00` vs `CE` ~0.75 %.
  * Volume `D9 v` (0-`$50`) at full pan on one side gives S-DSP VOL
    0,0,0,1,1,1,1,1,1,1,1,2,2,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,6,6,7,7,8,8,9,9,
    10,10,11,12,13,13,14,15,16,17,18,19,20,22,23,25,26,28,29,31,33,35,37,
    39,42,44,47,50,53,56,60,63,67,71,75,80,85,90,95,101,107,113,120,127,127;
    pan p: R = VOL * PT[p] / 127, L = VOL * PT[30 - p] / 127, PT = 00 07 0D
    14 1A 21 27 2E 34 3A 40 45 4B 50 55 5A 5E 63 67 6B 6E 71 74 77 79 7B 7C
    7D 7E 7F 7F. MVOL `$60` (as SB1).
* SB1's stage songs (`tools/sb1_song.py`, from a DSP log of a .spc of
  SB1 restarted at the song: Mesen snapshot of SB1 in the stage, port 0's
  toggle bit flipped; World 1 = song `$02`, World 2 = `$04`): music on
  voices 2-7, every note ends with ADSR1 = 0 and its release GAIN (`$B4`;
  0 for the drum samples 3-5). Key-ons jitter +-11 ms around the rows on
  SB1's 12 ms timer. World 1: rows of 133.547 ms, 128 rows of intro, 512
  looped; World 2: 101.875 ms, 32 + 768. The converter regroups the notes
  into musical lines (by sample, the drums together, simultaneous notes
  split by pitch), packs lines that never overlap into at most 6 channels,
  bars used twice become subroutines, then repeated runs of bars too
  (calling the bar ones: the driver's call / loop stack is 16 bytes per
  channel, `$03AC + 16 * ch`, depth `$03A4 + ch`), runs of one bar
  `DD`/`DE`; 24, 16 or 12 units a row, whichever tempo is closest.
* Super Bomberman 3 (J) sound (research for ZONE3's song): music request `$C0:07A1` (A = id, B = 0), table `$80:8070`
  (3 bytes per id: sequence upload id, sample set, play command); uploads `$C0:0888` (id -> long `$81:E30B + 3 id`:
  [length, ARAM] blocks, IPL protocol after port 1 `$10`; its loader runs at ARAM `$0F87-$0FAF`), sample sets
  `$C0:08E8` (`$D1:0000` table), play `$C0:08CB` (port 0, bit 7 toggled, echoed). The planet map song = id 3 (sequence
  4 at `$4000`, set 2; 97.7 bpm, 16 bars, DIR `$FD00`, echo EDL 3). Captured by forcing the request from a WRAM stub
  with NMIs off (`$4200` = 0) on the title.
* Research: `tools/spc_render.py --voices all --echo` renders a DSP log
  (several logs joined with `+`); the map song capture needed the CPU
  frozen (the map lasts ~4 s in SB1) and runs of < 100 s per Mesen call.

* Super Bomberman 2's map (frames ~1170-1500 after Start at 300 and 1150):
  stars on BG1 (256x512 map repeating every 256 lines, V scroll +1 every 2
  frames), ships all OBJ (chr `$C000`, palettes 1-5; Bomberman palette 0),
  lights = CGRAM 156-158, 172-173, 220-222 cycled with a 64-frame period.

* SB1's sound RAM layout: header at `$0800` = instrument table `$2200`
  (6 words -> 16-byte records, byte 12 = sample index), directory `$2300`
  (DIR `$23`, set at `$1FA6`), SFX `$89F0`, SFX map `$A03C`, instrument map
  `$A0BC`, sample map `$A13C`. Port 1 command -> `$0202`; SFX n = sequence
  at word `$89F2 + 2*[$A03C+n]`: `8B` instrument, `86` volume L R, `89`
  ADSR2 ADSR1, `80` raw pitch, `8D` key on, `91 n` wait (~22 ms ticks), `8E`
  key off, `92` end. SFX 0/1 play on voice 0, the map song on 1-7.
* Hack (`world_map._sb1_accept`): instrument table moved to `$A200` (+
  instrument 6 = record `$A210`, sample 8), directory moved to `$A300`
  (+ entry 8 = SB6's accept recording at `$A330`), SFX 1 = one note of it.

## Super Bomberman 1's stages (reference for porting)

* Scene index `$0D10` (object at `$0D00`: `$C4:694F` `LDA $C32EEF,X`, word
  table of scene scripts in bank `$C3`, X = scene * 2): `$00-$2F` = stages
  (world * 8 + stage - 1; stage 8 = boss), `$30` battle, `$31` title,
  `$39` world map. `$C4:63A9` copies `$00A4` (the scene to play next, set by
  the map) into `$0D10` (old one to `$0D16`). Writing `$00A4` on the map
  (frame ~1100 after Start x9 from frame 300) plays any stage, boss included;
  `tools/mesen/sb1_stages.lua` does it and screenshots (output of all 48:
  `build/sb1_stages/`, README there lists themes / enemies).
* Stage grid: `$C4:7B33` unpacks the layout from the scene script pointer
  `[$53]` to `$7E:4800` (cells) / `$7E:4A00`, then 13 rows x 17 into
  `$0916+` (collision, 2 bytes per cell, row stride `$40`) and `$04F4`/`$0514`.
* Animated BG tiles: 6-4's hard block light = tiles `$14`/`$15` (BG1 chars
  at VRAM 0) rewritten in VRAM, off 16 frames / lit 32 (no CGRAM change).
* Music (port 0, value & `$7F`; bit 7 toggles per command): world 1 `$02`,
  2 `$04`, 3 `$06`, 4 `$0B`, 5 `$14`, 6 `$08`. Boss stages send `$3E` (cold
  restart, new upload) and then `$0A` (1-8, 2-8), `$17` (3-8), `$18` (4-8),
  `$19` (5-8), `$1A` (6-8) from the uploaded set.

## Super Bomberman 2's stages (reference)

* Scene `$1A` (word): `world << 4 | stage - 1` (`$10-$15` = 1-1..1-6, `$16` = 1-7's rival, `$17` its boss; worlds 1-5; next
  scene `$C1:27B1`, ending `$60`); time table `$C1:CED6`. Holding it from frame 1170 to 1600 (Start at 300 and 1150) plays any.
* Objects `$7E:8000 + $100*n` (0-3 players): +4 flags (`$C000` = hidden under a block), +`$10` x, +`$18` y, +`$7E` kind.
  Stages n-2 / n-5 are two pages wide (240 pixels apart), n-3 / n-6 two pages tall. Field = BG2 (world 5: sub screen, dark).
* `tools/mesen/sb2_stages.lua`; output in `build/sb2_stages/` (SB5's own zone 2, `$1C-$2A`, `$68`, `$69`: `build/sb5_zone2/`).

## Super Bomberman 2's sound driver (ZONE2 map music)

* Cold start `$0800`; ready = ports 2/3 `$AA`/`$AA`. Port 0: values
  1-`$40` = song value-1 (map: 2), `$41+` = SFX (move `$51`, accept `$52`);
  a command is new when it differs from the last, echoed xor `$80`. Port 1
  command 6 = FLG `$E0`, `JMP $FFC0`; SB2 turns the IPL ROM off (`$F1` =
  `$33`), so the hack uploads a copy of the IPL ROM to RAM `$FFC0` (with the
  `$FF00-$FF38` PCALL routines). Image: ARAM `$0800-$E6DF` taken on the map
  (`tools/extract_world_map.py zone2`, `tools/mesen/sb2_world_map.lua`);
  uploaded (36 KB): `$0800-$3DFF` (driver, map song `$32C0-$3DA9`),
  directory `$5800-$59FF`, samples 2-13 `$640E-$A9BB`, `$BC80-$BCAF`,
  SB6's accept recording at `$A9BC`; samples 0, 1, `$10-$13` and `$3E00-$57FF` are
  not read in 120 s of the song + SFX `$51` / `$52`.
* SFX n (port 0 `$41` + n): word `$2206 + 2n` -> mask of SFX voices (0-3 = S-DSP 0-3; the map song plays on 1-7),
  a sequence pointer each. Notes `< $D0`: high nibble = note (0 rest), low = length in units of `D1`'s value, or the
  next byte is the length (`D1 00`); `D0` end, `D2` octave, `D5` tie, `D6` volume, `D8` pan, `DA` detune (raw S-DSP
  pitch), `DD` instrument (`$2A72 + 4n`: sample, ADSR1, ADSR2), `E0 n`..`E1` loop, `E5` jump. Pitch = note table
  `$1023`/`$102F` (octave 5) x the sample's multiplier (`$5900 + 4n`: 8.8, 0 = none; transpose; fine); volume = pan
  table `$1048` (its middle is `$55`) x volume. Priorities `$2AD6 + n` (move and accept 3).
* Hack (`world_map._sb2_accept`): SFX `$52` = one note on voice 0 of instrument 5, whose sample `$13` is SB6's accept
  recording at `$A9BC` (over samples `$0E` / `$0F`), 1:1 pitch, pan `$79` (code bytes `$EE` / `$EF` past the pan
  table) so that its voice volume is `$7F`.
* Hack: `asm/title_music.asm` `fd_*` handles both foreign drivers through a
  table per driver (`world_map.sound`, 12 bytes): upload list, part list
  (ROM address, triples; the loader's segment table has the same ARAM
  parts), ready values, song, echo, SFX. QA: `qa_check.py wmap`
  (`wmap_music`: each zone's driver, its song's samples, the move SFX). A zone change switches drivers in `map_music`
  (SB1 <-> SB2 directly through the IPL ROM, ~0.6-0.9 s; back to Hudson's via
  `$C0:0CCF` and SB5's map song request). Accept (SFX 4, a stage is
  chosen): on ZONE1 SB1's own SFX 1, which the build makes play SB6's
  recording (above), so the map song goes on; on ZONE2 SB2's SFX `$52` does (`_sb2_accept`: until 2026-11-29 a
  "driver 3" replaced SB2's there and cut the song).
  Reloading Hudson's driver there instead blocks ~2 s and
  its SFX 4 does not sound before a set/song is loaded. Move stays the
  foreign driver's own SFX.
* The map song of World 2 (SB2's set 1, song 2, played by SB2's driver) had its bass on sample `$09` too: `world_map._sb2_bass` puts it on
  sample `$01` (`$5A36-$640D`, uploaded instead of 9), volume x 0.8, in the image before its parts are cut. Map 1 = SB1's driver, untouched.
* SB2's songs on SB5's driver (`w21sb2` - `w27sb2`, World 2's stages; `sb1_music.SB2_NATIVE`, `sb2_song`, `sb2_track`; `tools/sb2_song.py`): the driver is an
  older build of SB5's Hudson driver (op table `$12BC`, note format, length / tempo / pan tables, instruments, percussion and tunings
  `$5900 + 4n` the same), so the sequences are played as they are. Differences: `E2` takes 2 arguments (SB5 3: the shape, 0);
  the speed of `E2` (vibrato) and `E9` (pitch envelope) is counted backwards in SB5 (`$80 - v`, `old_rate`; SB5 `$254A` / `$2656`, SB2 `$196B` / `$19F7`,
  SB3 `$1C5E` / `$1D34`): copied as they were, 2-x's, 3-1's and 3-2's vibratos ran 5-20 times too slow (found by `tools/song_check.py`); `D9` / percussion volumes are
  linear (S-DSP VOL = volume x pan / 256; SB5 an index into a curve); header `[mask][pointers]`, `01` timebase, `02 bytes` instruments,
  `03 bytes` percussion, `00`. Echo (EDL 3, 6 KB of ARAM) left out.
  Sound sets: 15 lists of 3 ROM pointers at `$C3:A24F` (12 bytes each; loader `$C3:A385`, the command ring `$0900` sent by `$C3:A436`): samples
  (the same ones for sets 0-13, all in sb2_world_map.bin), SFX `$2200`, sequences `$2E00` on (word = the list of songs; port 0 command n = song n).
  Set 12 = "Boss" (3711 bytes), set 13 = "Boss Machine" (8589): what Unity's Stage_2-6.wav / Stage_2-7.wav are rips of (chroma 0.97 / 0.98, the
  same tempo). Scene `$16` (1-7) loads "Boss" ~6 s in, when its fight starts; `$17` (1-8) "Boss Machine" at once.
  Stages 2-1 to 2-5 = song 3 of sets 3, 4, 5, 6, 8 (SB2's stages `$10`-`$50`; MIDIs match 59-296 notes in a row, the next id 24 at most).
  Sample `$09` (the "quau" the owner forbids) was 2-1's and 2-4's main bass and a part of 2-5's and 2-7's: on `$01` (the bass of the others),
  volumes x 0.8. Channels permuted (`channels`): SB5's stage SFX cut in on 0-2, which took a third of 2-6's bass double and 72 % of its
  brass harmony. In the game against Unity's WAVs (`music_fit.py eval`): tempo within 0.03 %, 2.2-4.1 dB. The way to do another one:
  `.claude/skills/sb6-sb2-music`.

## Normal Game co-op (1-4 players)

Ported from the recomp's `normal_coop_mod.c` / `coop_corner_spawns_mod.c`
(`docs/NORMAL_COOP.md` there). Every Normal Game campaign stage runs it with
4 seats (`!roster` 4, ZONE3 - D 3), also with 1-2 players: the seats not
chosen on the title start out of the stage (`!pmask` = the chosen ones,
lives = players + 2 as SB5's), their corners kept clear, and join with
Start; `pick_apply` (asm/picker.asm `unchosen`) makes them Bomberman in the
first color no other Bomberman wears from the seat's own (P2 black, P3 red,
P4 blue; the HUD heads read the same choices; SB6's blue head has no blue in
the HUD's palettes and shows its purple). SB5's forced one-player sessions
(flags 5/6 of `$7E:2900`, `!solo` `$015D`), Battle and a count never chosen
take the stock path (roster 2, actor base `$18`, mount offset from `$1CBF`). A boss stage started by one
player has P1 (and P2's spawn) in SB5's middle cell (7,9), 5 cells below
1-7's clown: `pair` (coop_e4.asm) moves them to the two-player cells (5,9)
/ (9,9), P3/P4's anchors follow (3,9) / (11,9).

* Pads: `$C0:0A56` already reads 5 seats (multitap BIOS `$C0:F1D7`, raw
  `$19-$27`). Per seat: held actions `$2C+s`, held dirs `$31+s`, new actions
  `$36+s`, new dirs `$3B+s`; bits A `$80` X `$40` L `$20` R `$10` B `$08`
  Y `$04` Select `$02` Start `$01`.
* Title players menu: `$1036` menu (1 = players), `$1032` cursor, `$1037`
  limit, confirm script at `$C7:18ED` (patched at `$C7:18F4`). Pad types
  `$23+seat` (1 = pad plugged in, rewritten every frame by the multitap
  BIOS; the reader zeroes a seat's input otherwise). Down / up in that menu
  ran a 44-byte block (`$C7:1A02` / `$C7:1A52`) keeping the cursor on 1
  PLAYER while pad 2 was missing; now `FF 1A F7` (`pick_op`) sets `$1037` to
  the pads plugged in a row - 1 (N PLAYER GAME needs pads 1-N), then the
  stock move wraps there. QA scripts write `$25/$26` = 1 on the title.
* Stage: `$1031` mode/stage (bosses `$67-$6E`), `$1D1A` bit 0 Battle,
  `$1D25` participant mask, `$1D24` 1/3, `$1D23` shared lives, `$1CBF`
  bomber slots + mount offset. Per seat: `$17FA` object (`$FF` none),
  `$15A2` status (`$80` dead), `$16AA` cell, `$4E8D/$4EA5` spawn tile,
  `$16C2/$16DA` character/palette id (`$C0:BB4E`: 1 white 2 black 3 red
  4 blue). Collision `$1052` static, `$1152` dynamic (16 columns).
* Stock rejoin `$C5:060E-$065C` (Start held, `JSR $065D`, `JSL $C42A69`
  spawn, `JSL $C428CF`, `DEC $1D23`); replaced by `e4_frame` in co-op.
* Seat loops bounded by 2 (22 sites) jump through stubs comparing with the
  roster; 28 mount-offset operands read `$0128`; the 6 distance arrays at
  `$C3` were moved to `$0110`.
* OBJ palette slots (`$C0:0295`: `$0346` palette id, `$0347` slots
  needed, `$0348` mask; per slot `$2B10` id, `$2B18` set, `$2B20` run,
  `$0349` references; object slot `$06DF+obj`; release `$C0:0345`; failure
  `$C0:0303`). Stock use: 0 stage (bombs, items: set 0 id `$58`), 1/2 P1/P2,
  3-5 enemies (`$38`), 6-7 (`$C0`) player effects `$C4:4C23`/`$C4:4D82`
  (set 4 palettes `$30`, `$38` = 32 colors, two slots) and large stage
  objects (`$C4:57C5`, table `$80:C21C` by stage). Bomber colors:
  `$C4:37B0`. Mounts and eggs: "Mounts (Louies) and eggs" below.
* Co-op palettes: P3/P4 ask for mask `$F0` (slots 4/5 when free, so 6/7 stay
  for the Louie palettes; `$D0` in boss stages, where slot 5 belongs to the
  rival in seat 4 and its mount: sharing it let the intro blink restore
  `$C1:0035` paint P4's reclaimed slot black). In 3-8 ($6C) Venus uses BG2 and has no rival.
  Both `c4_palmask` and the reclaim loop allow slot 5, leaving 6/7 together for Louies.
  The original arena's type 06 script had `FE 17 55 FE 17 59` ($C1:7343). Flames near either cell
  spawned kind $3E ($C1:739B) with a two-slot palette (set 4 id $3D). Both triggers are omitted in 3-8.
  Test with `python tools/coop4_check.py 6C` and repeat with `COOP4_HEARTS=1` for normal hit blinking.
  When a stage request fails, `c0_palfail` moves P3/P4
  off the slots it needs onto P1's slot (they show P1's colors; `$C4:37B0`
  does not repaint it) and searches again; `e4_tick` (main loop `$C0:0B44`)
  gives them a free slot 4-7 back every 16 frames, and saves that slot's blink backup (`$C1:0015`):
  the death / blink restore `$C1:0035` copies it back, and without it a P3/P4 that reclaimed slot 6/7
  (1-2: its 3 enemy palettes take 3-5) died black. A one-slot request whose mask leaves out a free slot 3
  (the exit portal asks for `$30` = slots 4/5, P3/P4's) gets slot 3 first (`c0_palfail`): P3 kept P1's colors
  for ~20 frames when 1-1's portal appeared.
* `$C3:46CC` (distances from enemy X to seat Y into the `$0110+` arrays, 4 seats x every enemy x every
  frame) -> `c3_near`: while `$7F:F76F` = 1 a seat 16 px or more away on either axis keeps `$FF`. Set
  around `$C3:4B7B` by the SB1 enemies (`sb1w`) and by SB5's walker `$C3:4B5A` (`c3_walk`), whose moves
  (`$C3:4DA2`, `$C3:4610`) never read the arrays; only the contact test `$C3:47C9` (< 8 px) does. The states
  that read them (called by `$C3:4B7B` itself through `$C3:4CC6`, or after it) run `c3_full` first (every seat's full
  distances): the ranged attacks `$C3:1126`, `$C3:1332` (2-2's flame, type `$0C`: frames 52-76 of `$1EDD`, seat ahead under 56 px and
  4 px aside gets `$15A2` bit 6), `$C3:2C18` and the chasers' nearest seat `$C3:4641`. Until 2026-11-30 they saw `$FF` (no hit) past 16 px.
  1-2 with 4 players dropping bombs: 35 -> 50-60 fps. 1-3's chameleons set it around their change (`$C3:4C13`,
  `changing` in `asm/chameleon.asm`): 4 players on Louies with the chameleons went from 48 to 54 fps at worst
  (the full distances were ~6% of the frame; measured with `Scenario.profile`).
* `$C3:475C` (clears the 24 bytes of seat distances at `$0110`, every enemy every frame) is unrolled
  in co-op's `c3_fill`. `$C5:060E` is not a
  per-frame hook: that task only runs while a player is dead.
* OBJ tile pages: `$1D00-$1D0F` owner of each 1 KB page at VRAM
  `$6000+$200*i` (object id, `$FF` free, `$7F` pending free, `$7E`
  static); `$1D10` pool size (init `$C5:6A14`: 5 in stages via `$C5:69DF`,
  8 via `$C5:6A00`), allocator `$C5:6AF5`, release loop `$C5:6B08` (from
  index `$1D10` down). Stage static sprites (bombs, items, enemies) are
  queued at pages 5+ and DMA'd by `$C0:0540` (`$0361` VRAM, `$035F` bytes)
  ~130 frames after the stage hook; how many pages they take depends on the
  stage (5 to all 11: stages `$41`,`$42`,`$44-$46`,`$60-$62` use all 16).
* Co-op pages: four bombers take four of the five pool pages, so eggs and
  Louies were drawn with a bomber's tiles. `c0_vmadd` (`$C0:0573`) records
  the highest static page written; at count 32 of `$0154` (it runs once the
  start blink is over; the static loads end by count 2-6) `e4_tick` frees
  every `$7E` page above it and sets `$1D10` = 15. The lent pages are marked
  used (`$7E`) in SB5's OBJ VRAM map `$7E:2FAA` (16 columns per page, `$FF`
  free, first fit from `$0AE8` by `$C0:1A3C`, freed by owner through
  `$C0:196D` when an enemy kind's last object goes), so no later load lands
  on them. The exit portal (created by `$C5:3B60`, 38 columns in one run)
  fits in the columns the dead enemies free in 1-2 to 1-5; in 1-1 they free
  only 2 pages, so 1-1 (and any stage not in `lend_w1`) keeps the first 3
  free pages above the static ones for it (before: it was loaded at
  `$7400-$79FF`, over P3's page, ~60 frames of garbage).
* OBJ page allocator in co-op (`asm/coop.asm`): SB5's rule (`$C5:6AF5`) is a
  double buffer: an object gets a free page, its old one becomes `$7F` and
  is freed at the next upload, so the page on screen is never written. With
  four bombers no `$FF` page is left: `c5_alloc` takes a `$7F` page too, and
  only with neither reloads the object's own page. SB5 queues a walking
  bomber's strip again every frame (`$C4:3A27` -> `$C5:6A6B`) and the NMI
  sends one 1 KB strip per frame (`$C5:6AAF`, round robin from `$1CFE`):
  `c5_dedupe` (`$C5:6A72`) does not queue a strip already in the object's
  page (`c5_record` keeps owner / sheet `$1CCC` / row `$1CEA` per page at
  `$7F:FE80`) and sets its animation at once, as the upload would
  (`$C5:6B56`: `$1CF4` bit 7 -> `$C0:11DD` keep the frame, else `$C0:11EC`).
  Animation 0 requests (getting on a Louie) are never served by SB5 (`$1CE0`
  = 0 is a free entry) and are left alone. With every page taken (4 bombers
  + 4 Louies) `c5_urgent` (`$C5:6AA7`) puts one in-place strip per frame
  first (`$1CFE`) and sets its tile base (`$073F` = (page * 2 - row) << 4,
  sign-extended, as `$C5:6B36`) and animation before the OAM is built
  (in a frame the strip requests run before the OAM builder), and
  `c5_service` keeps it in that page even if one was freed since.
  Only one strip per frame can be prepared that way: when several riders
  change animation in the same frame (4 riders turning together) the
  others were sent in place by a later NMI whose OAM still showed their
  old pose (a Louie with another pose's tiles for 1 frame, 22 frames in
  8 runs of 4 riders walking). `c5_defer` (NMI, `c5_service`): an in-place
  strip that `c5_urgent` did not prepare is not sent; it is prepared
  (`c5_prep`: `$1CFE`, `!URG`, tile base, animation) and sent first by the
  next NMI, with the OAM built for it. `c5_urgent` prepares the same entry
  again when SB5 replaces its request. Checked by `qa_check.py louies`
  (`l_mount_walk`: every mount frame, `poses.mount_glitches`).
  A kept strip whose animation is the one shown and kept going (`$AE` bit 7)
  calls nothing: `$C0:11DD` resolves the mapping again, and for a streamed
  character queues its pose again; with 4 bombers walking every frame 1-3
  (chameleons, Louies, characters 3/4/6/5) fell to 34 fps (now 51-55).
  Measured (4 bombers walking, 1-1): VRAM bytes per NMI 2052 -> 1047 on
  average, last DMA of the NMI ending at line 253 -> 238 on average, worst
  261 -> 258 (vblank ends at 261).
* P3/P4 spawn in the lower corners (moved to the nearest safe floor after
  the map copy, `$C5:3D5B`), use red/blue, and rejoin with Start at the
  nearest safe cell for one shared life.
* Boss stages `$67-$6E` (`!bossst`): script ops `$C2:16B8/$C2:16EE`
  (`LDA [$0D] / DEC A / TAX`, 1-based bomber slot) create the rival; boss
  start `$C2:16E6` → `$C4:3C60` (A = boss index 0-8, tables `$C0:B9A5`
  graphics, `$B9AE` `$1CBF` = 3, or 4 for index 4 = two rivals, `$B9B7`
  rival mount type, `$FF` none): `$C4:3C7F JSR $3D30` saves P1/P2 mounts
  (literal actors `$16C4/$16C5`, `$16DC/$16DD`), `$C4:3C82` equips slot 2
  (`$3C8B` slot 3 when Y = 4), `$C4:3C97` seats the mounted rival (slot 2,
  mount `2 + $1CBF`). Choreography `$C5:2600-$C5:39FF` names the rival by
  literal: 57 `LDX #2` before `JSL $C4:3C24/$C4:3BDE`, 23 `LDA #2` before
  `JSL $C4:2B3A/$C4:3BA3`, 18 `LDA $17FC` (slot 3: 6 + 3 + 3 operands).
  The hack moves the slot-2 rival to slot 4 (P5) in every one of them, boss
  stages always use the five-slot layout (`$1CBF` = 5, mounts rider + 19,
  rival mount 23, mount backups +17) and P3/P4 fight (spawn two tiles left
  of P1 / right of P2, then the nearest safe floor). `$6A` (two rivals,
  slots 3/4): P4 sits out with its fields saved for the next stage.
  Rival flags `$101F+seat` of seats 2-4 are cleared at the player reset.

## Object sprites (bombers)

* Per object type `T` (`$04FF+obj`; every bomber is `$10`): animation table
  `$C0:171D + 3T` (long) -> word per animation id (`$079F+obj`, 1-based) ->
  script of `[mapping, frames]` pairs, a zero frame count restarts it
  (`$C0:11F8` loads the pair at offset `$07FF+obj` into `$049F`/`$07A0` and
  makes the table's bank the data bank, so scripts also need a `$80-$BF`
  bank; step `$C0:1254`: timer `$07A0` counts down, `$FF` = hold forever, so
  `[0, $FF]` ends an animation with nothing drawn, e.g. death `$16`; the
  game itself waits 60 frames after a death starts); mapping table `$C0:16CC + 3T` (long) -> word
  per mapping id (`$049F+obj`) -> `[count]` + count x `[x16, y16, tile16,
  attr]` (`$C0:1289` stores the pointer in `$7E:2EEA+obj`, bank `$7E:2F4A`).
  attr: bit 0 = 16x16 (OBSEL 8x8/16x16), `$40`/`$80` flips, `$20` in every
  stock piece. A count of 0 loops 256 times.
* OAM builder `$C0:152E`: sets DBR to the mapping's bank and keeps using
  absolute WRAM addresses, so **mappings must sit in `$80-$BF`** (upper half
  of a ROM bank), never in `$C0-$FF`. Tile = mapping tile + `$073F+obj`.
* Bomber tiles are dynamic: `$C4:3A27` (A = animation, X = seat) reads
  `[sheet, row]` at `($80:BB66 + 2*char) + 2*(anim - $1692+seat)` and queues
  it (`$C5:6A6B`: `$1CCC` sheet, `$1CEA` row, `$1CD6` object, `$1CE0`
  animation). `$C5:6B77` DMAs **1 KB (32 tiles = 2 rows of 16)** from
  `sheet source + row*$200` to the object's page; `$C5:6B36` sets
  `$073F = (page*2 - row) * 16`, so mapping tiles are numbered from the top
  of the sheet. All poses of one animation share those 32 tiles.
  While a bomber walks the stock code queues its animation again every
  frame: each NMI loads the strip into a newly allocated page (they rotate,
  e.g. 0-1-2) and `$C0:11DD` re-runs the current step, so the OAM shown in
  a frame uses the page allocated one NMI before.
* Hack, streamed poses (`asm/bombers.asm`): an animation whose poses do not
  fit 32 tiles together gets one block per pose (<= 16 tiles, 8 columns x 2
  rows, region `stream_ec`+ or columns of another strip). The page is a double buffer: `bomber_stream`
  (from `bomber_map`, each mapping resolve) moves `$073F` to the other half
  and queues the pose; `stream_nmi` (replaces `JSL $C56AAF` at `$C0:F41D`,
  right after the OAM DMA of the same vblank) DMAs both rows. Pending DMAs
  are per half: after the stock reload of the page in the NMI, the half
  still shown needs its pose again in the same NMI as the next pose.
  Checked in Mesen frame by frame (OAM + VRAM rebuilt): character 1 walking
  in all four directions, every frame a complete pose.
* Hack, packing (`sb6/bomber.py` `convert`, `_tight`, `_Strips`): an
  animation's poses are cut on the 16-pixel grid that needs the fewest tiles
  without one more sprite than the plain cut (kept in build/cache); whole
  animations are then packed in strips (stands and rides `$05-$14` first,
  `TOGETHER`: spread over strips, every turn would load one and 4 seats'
  loads delay each other), best of `PACK_TRIES` greedy tries,
  any 8x8 or 16x16 tile of a strip (a quarter of a 16x16 one, flipped too)
  drawn by any animation there; a pose equal to a streamed one takes its
  pieces; a streamed pose whose columns fit in a strip's room is stored
  there (entry column count even: row 1 is `$200` further in the source),
  else as a block (count + 1: row 1 follows row 0). The strip `[sheet, row]`
  of a streamed animation was never shown (a page just loaded is taken as
  "half A shown", so the pose goes to half B and `$073F` there; a strip's
  row is not 0 as the streamed pieces'): the same blank strip serves all of
  them, under a sheet id of its own per animation (`bombers._blank_strip`):
  `c5_dedupe` does not load again the (sheet, row) a page records, so it
  must not be another animation's (its tiles are under the streamed poses).
  Mapping and script data equal to another's in the same bank is stored once
  (`bombers._table`). The chameleons read a walk pose from its strip when
  its tiles are within 8 columns (CTAB column count bit 7).
* OBJ sheet table `$85:E22D`, 8 bytes per sheet (1-based): `[0, 0, size16,
  source24, $85]`. White bomber = character 0 = sheets 1/2 (`$C7:4000`
  `$2000` bytes, `$C7:6000` `$1800`, raw 4bpp); characters 1-9 use sheets
  3-20. Louies: `$C4:5442`, table `$80:C415`. In the hack every character's
  `[sheet, row]` table (`$80:BB66` + 2 * char) names SB6 sheets only, and
  sheets 1-20 (`$C7:4000-$C9:7FFF`) are freed (`bombers.free_stock_sheets`).
  Boss rivals (`$C4:3C60`, tables `$C0:B9A5`) use the same per-character
  tables.
* Bomber type `$10`: animations 1-`$4D`, mappings 1-`$A3` (none shared
  between animations), groups of four animations = right, down, left, up.
  Art uses colors 1-8 only (9-15 of the slot are the ridden Louie's).
* Character n (0-9) is object type `$80:BB44[n]` = `$10 + n`, each with its
  own mapping and script tables (same animation numbers 1-`$4D`, 161-195
  mappings, up to 12 poses in one animation). In every type the mapping word
  table is followed directly by the animation word table (that is how its
  length is known) and every script ends in `00 00`. Palette ids
  `$80:BB4E[n] + color` (colors 0-5; +6 burnt, +7 one more variant).
  The cartridge overlaps pieces and even the tiles of 16x16 pieces, so some
  animations use all 32 tiles: the converter edits those on the cartridge's
  own tiles (`bomber._stock_anim`) instead of cutting them again.
* Hack, characters 1-9 (`char<n>_sb6.png`): `bomber_map` / `bomber_anim`
  read one long per character (`0` = stock) for seat bombers whose type
  matches the seat's character; `bomber_loop` covers types `$10-$19`.
  Edited palettes are 16-color entries after Bomberman's in the `pal_lookup`
  table; a byte per stock id 1-`$50` (0 = stock) redirects the id, and
  `bomber_palcount` loads 16 colors for redirected ids. Tested in Mesen:
  characters 1, 2 and 5 with recolored art / changed palettes, 1 player.
* Hack (`tools/sb6/objsheets.py`, `features/bombers.py`): the sheet table
  is copied to `$F0` with new sheets from id 97 (`$C5:6B86`, `$C5:6B8C`, its
  only reader; the stock table `$85:E22D-$85:EB44` is then freed;
  Louie copies first, then the bomber's), `$80:BB7A` is
  rewritten, and `bomber_map` (hook at `$C0:12A4`) gives seat bombers of
  character 0 a new mapping table in `$B3:8000+`.
* Hack, `assets/bombers/bomber_anims.txt` (optional): the same bombers get
  their own script table, also in `objmap` (`bomber_anim`, replaces
  `LDA $C0171F,X` at `$C0:120E`), with new mapping ids from `$F1` for poses
  the cartridge does not have. `bomber_loop` (`$C0:126A`) makes the first
  byte of a type `$10` terminator the offset to restart at (every stock
  type `$10` script ends in `00 00`; other types have junk there and keep
  restarting at 0).
* Bomber colors `$C4:37B0` (A = palette id of set 0, Y = object): copies
  **9** colors (`LDA #$09 / STA $AB` at `$C4:37C1`) of the entry
  `[dest16, count16, colors]` at `($81:8000 + 2*(id-1))` to CGRAM
  `$80 + slot*16`. Ids 1-4 = white, black, red, blue (`$81:80B2`, 22 bytes
  each). With `assets/bombers/bomber_sb6.png` + `BombermanPallete.png` the
  hack repoints ids 1-4 to 16-color entries in `bank81` and `bomber_palcount`
  loads 16 colors for them (mounts no longer write there, see below).
* Death `$C4:3690`: when the cell has a flame (`$1052` bit 2 and bits 0-1,
  not bit 7) the bomber is repainted with palette id `$C0:BB4E[char] + 6`
  (burnt colors, `JSR $37B0` at `$C4:36B7`), then animation `$15` for 60
  frames. The hack removes the repaint.
* Invincibility blink `$C4:2E90` (every 8 frames): `$C1:0059` fills colors
  0-7 of the bomber's palette with black (`LDA #$07` at `$C4:2EB7`, the
  hack makes it `$0F`), `$C4:2EC3` copies the palette back from the backup
  `$7E:2CEA + 32*n` (`$C1:0035`; saved by `$C1:0015`, A = 8 + slot).

## Mounts (Louies) and eggs

* Actors: a mount is actor rider + `$1CBF`; an egg on the map is a mount
  actor too (character 9, `$C4:500A`, X = cell; any free actor of
  `[$1CBF, 2*$1CBF)`). `$1D38` counts eggs + mounts; the cartridge lets an
  egg appear only while it is < 2. Per mount character (`$16C2+actor`, 0-9):
  `$80:C3ED` first animation, `$C3F7` object flags, `$C401` object type,
  `$C40B` palette id of set 0 (`$50`-`$56`, 8 colors each, the first one is
  the same dark outline `$1466` in all of them; egg = `$52`, the pink
  Louie), `$C415` word -> `[sheet, row]` per animation (sheets `$15-$22`;
  egg: sheet `$1A` row 2). The tiles only use pixels 0 and 8-15.
* Bomber animations seen: `$15` idle, `$47` stage start, `$21` cornered
  (a bomb and no way out; set by `JSL $C0:11EC` with A = `$21`, e.g.
  `$C0:3013`, `$C1:1099`, `$C3:1485`), `$16` death. At a script loop point the
  mapping resolver `$C0:1289` runs once with a stray id before the real pose
  (same frame): hooks on it must not act on that first call.
* Stage items: list per campaign stage at `$C4:E5C7` (`[item, count, count
  with two players]`, 0 ends a stage), spread by `$C5:404C`; `$C5:40DE` (A =
  item) hides one item in a random soft block. Ids:
  `$0C` power glove, `$11` boxing glove, `$15` egg. Test items:
  `TEST_ITEMS` in tools/sb6/features/louies.py.
* Item spreading (`$C5:3F85`, called from the stage start `$C5:3CDA` unless
  `$1D1A & $38`; DB = `$84`): the stage's list = the (`$102F` - `$0C`)th of
  `$C4:E5C7`, items while `$0E1F` (soft blocks to scatter, saved / restored)
  lasts; runs over the stage's first frames (the QA fixtures' frames 1-2).
  Every Normal Game stage (`features/stage_items.py` `ITEMS`, `asm/stage_items.asm`): `$C5:3FEF`
  jumps to our lists (one of each, any player count: bomb, fire, skate and the
  stage's own items of SB6 Unity). Item effects: 7 vest = `$170A` 960 frames of
  invincibility, 8 clock = every enemy actor (5-`$17`) frozen, `$0E20` =
  `$3C0` frames.
* Bomb slots (20, `$C5:1A68` / `$C5:1B28` allocate): `$0E2C` object, `$0E40`
  fuse (0 = free), `$0E68` owner, `$0E7C` cell, `$0E90` motion (low 3 bits
  direction 1-4; `$10` rolling, `$20` airborne, `$40` carried, `$80` landed
  hop), `$0ECC` type (1 remote, `$10` pierce, `$20` mine, `$40` search bomb),
  `$0F10` arc step, `$0F24` hop frames, `$0F38` pixels left in the cell
  (rolling). Update `$C5:1FC0` (DB = `$80`): rolling `$C5:2167` tests the
  cell ahead at `$C5:2182` (`$C5:221B`, carry = taken: stop); `$C5:21F5`
  reverses the direction and tests that way. Airborne `$C5:1FED`, landing
  `$C5:2243` (`$80`, 4 hop frames); `$C5:210D` on the landing cell: taken
  -> hop, then `$C5:2015` bounce sound + airborne + `$C5:2135` (one-cell arc
  `$0F10` = `$38`); free -> `$C5:212B` stays. Animation by the owner's
  abilities `$C5:1C1C` (type 0 animations 1 normal, 2 remote, 3 pierce, 4
  mine (first bomb only in SB5), 5 search bomb; table `$C5:81EE`, mappings
  `$85:8000`). Mine: `$C4:3072` (first bomb), set up `$C4:3093`.
* Magnet bomb (`features/magnet.py`, `asm/magnet.asm`; a stage's rival, seat 4 of 1-6 / 2-6 / 3-7, pulls it too, never an arena's seat 4): ability `$20` /
  item `$0F` (SB5's mine) = SB6's magnet bomb; no mine is made any more
  (`$C4:3072` jumps over the call, SB5's mine setup `$C4:3093-$C4:30C2` is
  freed); like the search bomb only its owner's first bomb out (`$1752` = 1
  after the drop, `mg_place`; SB5's own `$C5:1C46` test for the animation)
  is a magnet bomb, the others are normal; it shows animation 4 (OBJ `$12E` / `$100` /
  `$102`, `assets/bombs/MagnetBomb.png`), a byte per slot at `$7F:FB2C`. At
  rest (`$C5:1FEA`, the bomb update's no-motion path) it looks along its row
  and column (enemies = actors 5 to `$198C` alive and below the mounts' `$012D`: a Louie, ridden or not, is no
  enemy; cell `$16AA`; the view
  stops at `$1052 & $E8` or a bomber) and the nearest enemy 2-12 cells away
  gets it kicked that way (SB5's kick fields, `$C5:22E6`: `$0E90` |= `$10` +
  way, `$0F38` = `$10`, `$0F4C` = 2, `$0EE0` bit 0 clear, sound 2/`$07`); it
  rolls until stopped (next to the enemy), waits 60 frames, looks every 4.
  SB5's clock freezes each enemy through `$C4:22CC` with task `$C5:4319`
  (`$0E20` alone does not). Checked by `qa_check.py items` (qa.lua `align`).
* Power Glove lift: `$C5:2395` (bomb under the bomber, `$0E90` |= `$40`,
  carried) sets the bomb's height `$0680,Y` from `$C5:2403`: seats < 5 not on
  a Louie read `$C5:242C[$16C2]` (one byte per character 0-9, stock
  `13 0B 18 18 14 1C 12 12 12 12`); on a Louie `$12` (`$1A` character 5),
  others `$1A`. While carried `$C5:20B9` copies the owner's x/y (y + 1) into
  the bomb. The build sets each inserted character's byte to Bomberman's +
  (his head top - the character's) over the carry poses `$2F-$3A`
  (`tools/sb6/features/bombers.py`, `_carry_top`).
* Egg item = `$15` in the item map `$145A+cell` (`$1152+cell` bit 7 = item
  on the cell, copied to `$1CCB` for the player's cell). Hidden in soft
  blocks (`$C5:40D1` places two); when the block burns `$C5:457D` calls
  `$C4:500A` and removes the item if it fails. Pickup `$C4:2DD1` ->
  `$C4:50A6` (egg actor removed) -> task `$C4:5148`: `JSL $C01DEB` with
  A = 5 (random 0-5, inclusive) = Louie character, cry `$28 + n`,
  `$C4:4F25` creates the mount (A = character, X = rider). Not picked up
  while riding (`$C5:4111`). SB6 draws 0-6 (`louie_hatch` in `asm/louies.asm`): the
  Black Louie (type 6, palette id `$56`, SB5's bosses' Louie) hatches too.
* `$C4:4F25` first moves whatever sits in the rider's mount actor (an egg)
  to another free actor (`$C4:50DB`). A rider that is hit loses the mount
  (`$C4:51AB` -> `$C4:4FC3`: 48 frames, palette `$2E` when the cell burns).
  A mount is kept for the next stage (`$C4:2BF2`: `$1782+seat` bit 7).
* Colors, stock: `$C4:53EB` (A = palette id, X = actor, Y = object, four
  callers) copies 8 colors to entries 8-15 of OBJ slot `$16DA+actor` + 1
  (the rider's, or a player's for an egg) and gives the object that slot.
* Colors, hack (`asm/louies.asm`, `tools/sb6/features/louies.py`): the
  bombers use all 15 colors, so `$C4:53EB` now hands out halves of a Louie
  palette: an OBJ slot taken from the top (7 down to 3, marked with palette
  id `$FF` / set `$FF` in `$2B10`/`$2B18`) with entries 8-15 for one palette
  id (stock tiles) and entries 1-7 (+ the shared outline in 8) for another,
  drawn with copies of sheets `$15-$22` whose pixels 9-15 became 1-7 (sheet
  id + delta, chosen at `$C4:5458`). Actors with the same palette id share a
  half. An egg needs a half with `$52` (or a free one, or a second "spare"
  palette if a slot is free), otherwise it does not appear (`$C4:500C`; the
  count limit stays only in Battle). At `$C4:5148` a Louie whose colors are
  not loaded and finds no free half becomes one of the two Louies of the
  palette. Halves are released when their actor loses its object
  (`louie_tick`, once per frame from `e4_tick`), the slot when both are
  free; the burn palette `$2E` is ignored. Not handled yet: stages that
  need the top slots for something else (bosses, zone 5): whoever asks last
  gets no slot.

The full list with sizes is generated in `build/sb6.map`.

## Louie abilities (`tools/sb6/features/louie_abilities.py`, `asm/louie_abilities.asm`)

* Y on a Louie: `$C4:54F6` (each seat, `$1782 & $7F` = 0, Y new in `$36,X`) sets `$1D39` = the Louie, the
  ability animation, then `JSR ($551B,X)` by the Louie's type `$16C2` (`$8D` = the rider, DB `$80`): type 0
  red `$5530` (punch: a player on the cell ahead gets `$15BA` |= facing, sound group 2 `$38`; the cell ahead is
  `$16AA + $C1FB[$1632]`, `$C4:5582` finds the player, carry clear), 1 green `$56DB` (dash: `$1782` |= 1,
  task `$C4:5722`, sound `$24`), 2 pink `$566C` (jump: `$1782` |= 2, sound `$23`), 3 yellow `$577D` (the soft
  block ahead `$1052` = `$30` -> task `$C4:57B8`: `$0C5F` cell, `$0C87` direction * 2; at its stop `$C4:5973`
  tests the next cell for `$30` and goes on; the sliding block is one 16 x 16 OBJ piece at the object's x - 10,
  y - 8: object type 3, animation / set 4 palette / set 4 archive from `$80:C21C + 3 * ($102F - $0D)` with `$0AE7` = 4;
  SB5's archives `$25-$29` are one block each, 4 tiles TL BL TR BR, LZ; palettes `$23-$27` dest 0, 16 colors;
  1-4 / 1-5 use World 1 ids `$F1` / `$F2` with SB1's soft block, `sb1_stages.kick_blocks`), 4 `$55A7` (the bomb ahead thrown, `$C5:2500`, sound `$25`), 5
  `$55EB` (a bomb under the rider, `$C4:300C`; later ones get longer fuses, `$1752`), 6-9 `$552F` (RTS).
* Enemy routines: the actor loop `$C4:2223` calls each actor's routine `[$155A/$1572/$158A]` (`JML [$A5]`, X
  actor, Y object). `$C4:22CC` (A low, B high, `$B0` bank, `$8D` actor) keeps the current one on a 32-entry
  list and installs another; `$C4:2319` gives it back. SB5's clock installs `$C5:4319` on every enemy: it runs
  `$C3:4C13` (contact and flames, animation stopped) while `$0E20` / `$0E21` are not 0 (`$0E21` frozen, `$0E20`
  blinking near the end, 1 = walking speed back).
* Rolling bombs (`$C5:2167`): while `$0F38` (pixels left) >= 9, `$C5:2084` gives the cell ahead (`$8A`) and
  `$C5:221B` tests it (`$1052 & $68`, `$1152 & $18`: taken = carry), then the bomb's cell `$0E7C` = `$8A`. Y = the
  bomb's object there (`STY $20`), used after the test. Kick `$C5:2293` (A = direction 1-4, `$8A` = the kicker's
  cell; the bomb on the next cell, the one after it free): `$0E90` = `$10` | direction, `$0F38` = `$10`, `$0F4C` = 2,
  `$0EE0` bit 0 cleared, sound group 2 `$07`; carry clear = kicked.
* Walking: `$C4:317D` `JSR $3231` = pixels this frame, `STA $1CC2` at `$C4:3180`.
* SB6 hooks: `$C4:5560` `la_red` (enemies on the punched cell frozen 180 frames: `la_frozen` through `$C4:22CC`,
  SB5's clock routine with `$0E20`/`$0E21` borrowed, not in Battle / 1-6 / 1-7), `$C4:5527` (table entry 6) `la_black`,
  `$C4:3180` `la_speed`, `$C4:5797` `la_yahead`, `$C4:5973` `la_bnext`, `$C5:2182` `la_roll_t`, `$C0:0B54` `la_pads`
  (then the old target, world1's `intro_pads`), `$C0:0B5D` `la_oam` (then the clown's `clown_oam`).
* Afterimages: the OAM builder (`$C0:1459`, called through `$C0:0B5D`) leaves `$57` = free entries and `$58` = the
  next entry's offset (shadow `$08BF`, high bits `$0ABF`); the NMI copies `$57` to `$03D5` and the next build hides
  the entries used before. `la_oam` adds copies of the rider's / Louie's entries (their palettes `$06DF+obj`, within
  64 x 64 pixels of the rider's object) moved by the position 6 or 12 frames ago, below entry 104 (1-7's clown uses
  104-127), and lowers `$57`.
* Black Louie's dash: `$170A` (vest timer) >= 2 and `$15A2` bit 2 (no flame test) while it lasts, so the rider
  blinks as with the vest. `$15A2` bit 2 is also SB5's start shield: the QA test clears it first.
* Start shield (`$C4:2B0E`, not in Battle): `$15A2` bit 2 for `$170A` + 256 * `$1722` frames, counted down by
  `$C4:2E05` from the first frame the seats move; SB5's `$0168` (360) is a bomb's fuse in SB6 (`$0EF6` = `$96`,
  `features/start_shield.py`); `$C4:2B22` (`$1BA3` bit 2) gives `$5A`. Joining with Start: SB5's rejoin shield
  `$C4:28CF` (after the spawn, `asm/coop_e4.asm`) wrote `$0168` again; also the fuse now.
* Stop watch (clock item): `$0E20` / `$0E21` (word, `$03C0`); enemies on SB5's frozen routine `$C3:4C13` get
  `$0800,obj` = 0 (script stopped) and 1 back on the frame `$0E20` = 1. The clock task's start `$C5:0404` zeroes
  both: `si_clock` (`asm/stage_items.asm`) first sets `$0800` = 1 on every enemy object when a watch came from the
  stage before (1-2's enemies kept one picture).
* Black Louie (character 6, object type `$0F`, sheets `$21`/`$22`): 34 animations, mappings 1-99 all used; `$1F-$22`
  (`$1E` + the facing base `$1692`, as the Red Louie's punch at `$C4:5538`) are a shoulder charge, 6 poses
  (`$21` rows 4/6/4/8), used only by SB5's boss. SB6's dash plays them (`la_black` -> `louie_anim`, `$C4:547F`) and
  sets the walk (base + 0) again when it ends; while `!DASH` / `!IMP` last, `la_lanim` (at `$C4:5427`, SB5's mount
  animation setter) drops every other animation request, so Y alone also shows the charge. After a push the dash
  holds `IMP_T` = 15 frames on the charge's last pose (pair 7, `$07A0` = `$FF`, `shoulder_hold`) where it hit. Pose sheet: `tools/louie_sheet.py 6` -> `assets/louies/louie6_sb5.png`.
  Mount animations: `$1692` of a Louie is its kind's first animation (not the facing); `$C4:5427` adds `$1632` - 1,
  so walk = base + 0-3, SB5's Louie idle (front) base + 4, stand base + `$1A`-`$1D` (`$C4:4318`). While an intro
  holds the seats (1-6, 1-7: `hold_up`, `$17E2` = 1 so SB5's stop never runs) `mount_stand` (`asm/world1.asm`) turns
  a walk / idle into the stand (`$C4:547F` called from bank `$E4` through the RTL at `$C4:3C31`).
* Opponent bombers: SB5's Red punch already stuns any bomber of `$1CBF` (5 in boss stages and Battle: the 1-6
  rivals, Battle's opponents). The Black dash, with no enemy ahead, takes the first opponent bomber in its lane
  (`bomber_hit`; Battle: every other seat, Normal Game: a seat >= `!roster` `$012A`, i.e. a boss rival; never a
  teammate): `$15BA` |= the direction (the punch's stun) and `!PUSH` / `!PDIR` of that actor (0-4) make `la_pads`
  (`bomber_push`, before the objects) move it `PUSH_T` x 2 pixels with `push_step` (its object, and its Louie's when
  riding; SB5 makes `$182A` / `$16AA` from the object). QA: `louies` (`l_rival` in 1-6, `l_battle_push` /
  `l_mate_push` with `$1D1A` bit 0 poked in 1-1).

## Bomberman sprites (`tools/sb6/features/bomberman_sprites.py`)

* Archive table `$85:E22D + (n-1)*8`: VRAM word, size, src24, flags (`$85`
  raw OBJ for `$01-$22`, compressed from `$23`). Bomberman's art is raw
  archives `$01` (`$C7:4000`, `$2000`) and `$02` (`$C7:6000`, `$1800`), no
  longer drawn and freed: edit `assets/bombers` instead of `sheet.png`; bomber
  pages hold (archive, half) per animation (`$1CCC/$1CEA`, upload `$C5:6B77`).
  Louies `$15-$22` (table `$C0:C415`). Frame pieces: count + 7 bytes
  (dx, dy, tile, attr; attr bit 0 = 16x16, `$40/$80` flips); sets `$C0:16CC`,
  animations `$C0:171D` (bomber object set `$10`).
* Bomber palettes: set 0 (`$81:8000`), id = `$C0:BB4E[char] + color`;
  Bomberman ids 1-7, `[dest $80, count 9, colors]`.

## Stage HUD (SB6 HUD: `tools/sb6/features/hud.py`, `asm/hud.asm`)

* Stage IRQ `$C0:F08D` (`$C0:F12A` also sets BG1; D = `$2100`): line 0 TM `$16`, BG2SC `$3A` (map `$3800`,
  32 x 64), BG3 VOFS `$FFFC`, BG2 VOFS `$0100` (lower screen `$3C00`), H scroll 0; line `$15` (21) puts the
  field's settings back. BG3 has priority (`$2105` = `$09`). Screen line 0 is never shown: the HUD is lines 1-20.
  SB6: `hud_irq` writes TM `$07` (OBJ off) on the HUD lines, so the bombers and their Louies pass under the HUD
  (SB5's line 21 puts TM `$030F` back); the lives tab (lines 22-30) hides OBJ through window 2 too (`hud_l21`:
  TMW/TSW `$13`, WOBJSEL `$0308` | 8, WOBJLOG `$030E` & `$FC`; the line-31 IRQ puts `$0308`/`$030E` back).
  Checked by `qa_check.py hud` (`hud_top`: every stage, on foot and on Louies).
* HUD task `$C5:054A` (every stage; returns at once when `$1D1A` bit 3): demo path `$0552-$05B4`; set 3
  archives `$4C` (BG3 HUD tiles `$5000`) and `$4D` (font), then `$49` (Battle) / `$4A` (Normal) = BG2 tiles
  `$D0-$F9` at VRAM `$0D00` (`$C5:05C6-$05DA`), palette set 3 id 1, `JSL $C42491` (arrangement), lives
  `$C5:0C86`; loop `$C5:05F5`: `$1D1E & $A7`, lives change, `JSR $06CD` (score every 32 frames, BG3 rows
  0-1), `JSR $066C` (participant masks `$1D25`/`$1D24`, heads), `e4_frame` (co-op).
* Clock: `$0E1E` minutes, `$0E1D` seconds, `$0E1C` frames; task `$C5:0400` (resumes at `$0411`), `$C5:042E`
  `LDA $7E34AD` then hurry (`$C5:0440`) and countdown (`$0460-$048F`), time up `$C5:0495`, printer `$C5:0BEF`.
  The stage sets 3:00 a few frames after the stage start (QA fixtures' frame ~200).
* Seat stats: `$17CA` fire (Full Fire = 8), `$7E:4EBD` bombs, `$15D2`/`$15EA` speed (start `$E0`, +`$20` per
  skate, `$80-$200`), `$7E:4ED5` abilities (01 remote, 02 kick, 04 power glove, 08 boxing glove, 10 pierce,
  20 mine, 40 search bomb), `$167A` (`$E0`; bit 6 clear = bomb pass, the kick sets it; bit 5 clear = soft block
  pass), `$1662` hearts, `$1D23` shared lives. Item handlers: table `$C5:4195` (item + 1).
* SB6 HUD: BG2 / BG3 V scroll 484 / 450 (rows 28-31 of BG2's lower screen, rows 56-59 of BG3: HUD line y = BG3
  row 56 line y + 4, so PUSH START's last lines and the panel's bottom border, other BG3 palettes, are in different
  cells), BG1 (seats 2 and
  3) BG1SC `$3C`, V scroll 196 (rows 24-27 of map `$3C00`), H scroll -4, TM `$17`: screen line s shows BG line
  VOFS + 1 + s, HUD line y on screen line y + 1 (lines 1-23). Seats at x 8 / 68 / 132 / 192 (56 pixels each)
  do not fit one layer's 8-pixel cells, so seats 1 / 4 are on BG2 and 2 / 3 on BG1 shifted 4 pixels. Line 21's
  handler gives screen lines 22-23 the field's BG3 (scroll 0: screen line s = BG3 line s + 1), so HUD lines
  20-22 and the lives tab (lines 21-30, x 116-139) are drawn in the field's BG3 rows 2-4 (blank in every stage);
  `hud_l21` (after SB5's writes, so the BG1 restore lands late harmlessly: BG1's HUD rows are see-through from
  HUD line 20) puts BG1 back and opens window 2 (x 120-135, BG1 / BG2 on the main and sub screens, BG logic
  forced to OR: SB5 leaves BG2's AND, `$212A` = `$04`, which with the pause's window 1 hid nothing) so the
  heart's see-through pixels show the backdrop; line 23's handler chains a line-31 IRQ (`c0_hi`, the IRQ entry
  jumps through `$006D` in bank `$80`: handlers must be at `$8000+`) that puts `$2123`/`$212A`/`$212E`/`$212F`
  back without an H-blank wait (the tab's bottom line covers the window on that line; the wait cost fps). During the pause the backdrop (CGRAM 0) is black, so the heart sits on black. On busy frames (1-2, 1-6,
  the pause menu) line 21's writes land after line 21 starts: up to 16 pixels at its left show HUD line 21.
  The blue is opaque (BG palette 0 entry 4 / palette 1 entry 12) and the pause menu rewrites BG3 rows, so
  `hud_irq` asks for every row again while `$1D1D` is set. A seat out of the stage blinks SB6's PUSH START (Unity's
  `HUD/Push_start.png`, BG3 palette 0: dark $18C6, grey $35AD, white; `$0069` bit 6 in its record so the change
  redraws it), or GAME OVER when no life is left (`$1D23` = 0: record byte 1 = 2, BG3 block state 3,
  `assets/hud/GameOver.png` in PUSH START's letters, blinking the same way; a life again brings PUSH START back),
  centered in the blue between the seat's dividers / borders (`hud.TEXT_X`, checked by the build). CGRAM 15 (SB5's pink, BG3 palette 3, unused by the Normal
  Game) is a purple in Normal Game stages (`hud.PURPLE`, put in the CGRAM copy by `hud_load` / `hud_tick`): SB6's purple
  skins had no near color; of CGRAM 8-15 it costs the icons least (3 pixels). Heads fill columns 0-14 of their 16 (a wider portrait cut evenly; `hud.HEAD_GAP`: 1 pixel of
  blue before the grid in every seat, checked by the build); head colors are the Lab
  nearest of palettes 0 / 1 (an RGB distance turned greys into the items' greens). Code and tables: bank `$C8`.
* Character select choices (`$7F:FF02+seat` = character + 1, `$7F:FF08+seat` = color) -> heads: SB6's HUD
  portraits (`assets/hud/portraits/<character>/<skin>.png`, skin = color + 1; char7 = CossackBomber's skins
  1-51, the small form; char8 = BigBomber 1-25, made by `tools/hud_head.py` from its pose `$47`), a 16 x 16 window per character (one 256-byte template for every seat: seats 2-4 had a
  second one, equal since the seats share the window) with one color class per pixel and a 21-byte record per skin.
* 1-7's darkness (`asm/sb1_enemies.asm` `hdma_build`): window 1 = whole lines 0-23 (`!CHUDL`), then x 116-139
  on lines 24-31 (`!CTABL`, the tab). Note: `!CTAB` is the clown's picture table (passed by the build): a define
  with that name in the asm replaced it and froze 1-7.

## Gameplay ids measured for the QA suites (`tools/qa_check.py`, Mesen, 1-1 with 4 players)

* Bomber animations (`$079F+obj`), d = 0 right, 1 down, 2 left, 3 up: walk `1+d`, stand `$46+d`, punch
  (boxing glove, Y) `$27+d`, lift (power glove, A held on the bomb) `$2C`, carry walk `$2F+d`, carry stand
  `$4A+d`, throw `$33+d`, idle `$15`, death `$16`, jump onto / thrown off a Louie `$17-$1A` (by facing),
  riding `$05-$14` (four per Louie kind: `$05-$08`, `$09-$0C`, `$0D-$10`, `$11-$14`), cornered `$21`,
  victory `$20`, time up `$1F` (all seats; then they die and the stage restarts). Louie actors = seat +
  `$0128` (19-22 with 4 players): their own walk / idle ids by kind (e.g. `$23-$26`, `$3D-$40`).
* Idle: `$17E2+seat` counts frames standing (input resets it); SB5 sets `$15` when it runs out (~210
  frames). 1-7's `start_up` (asm/world1.asm) zeroes it while the intro holds the pads: seat 2 comes out
  ~40 frames before the others and showed `$15` for 4 frames at stage frame ~412.
* Walking in place (char7, Cossack Bomber; Unity `AnimateFootstepsAtRest`): `bombers.WALK_AT_REST` makes its
  stand animations `$46-$49` the walk `$01-$04` (same `[sheet, row]`, the walk's mappings, every pose half as
  long: a standing bomber runs 1 script step per frame, a walking one 2), so it keeps its feet moving at the
  walk's pace until SB5's idle `$15` (its own 1 2 3 4 5 4 3 2). The stage start pose `$46-$49` walks in place
  too. Test: `walk_capture.lua` `TEST=rest` (`IDLE_AT=200` brings the idle sooner).
* Sounds (command sent by `$C0:0E7F`): bomb `$26`, kick `$27`, punch `$28`, bounce `$29` (once per
  landing, again on each taken cell it hops over), explosion `$2A` + fire range (request group 2 id `$0A`
  + range), pierce bomb's explosion `$34` + range (id `$14` + range), item `$3F`, lift = group 3 id 2
  (stream) then `$50`, Louie cry `$48` + kind (id `$28` + n), Louie hit `$42`, time up `$58` + `$55`,
  stage clear = request (0, `$21`) (command 3).
* Abilities `$7E:4ED5+seat`: `01` remote (B), `02` kick (item `$0B`), `04` power glove (item `$0C`),
  `08` boxing glove (item `$11`), `10` pierce (item `$0D`), `20` mine (item `$0F`; SB6's magnet bomb now), `40` item `$10`
  (later fuse). Items `05` / `06` clear `$167A` bits 6 / 5. Fire range `$17CA+seat`.
* Time: `$0E1E` minutes, `$0E1D` seconds, `$0E1C` frames.
* 1-6's Golden drops the kick at its cell 60 frames after its death (`$C4:3E10` -> `$C5:4557`); a bomb of
  its own going off there 6 frames later burnt it in the QA run (as any item in a flame).

## Known 4-player failures

* 2027-01-02: 3-3 (`coop4_check.py`) has one second at 45-49 fps, 3-4 (`portal` `w3play`) one at 41-52 and 3-5 up to three at 40-50, all while the cores / the Bubble Chip
  open with 4 seats bombing; the other seconds 51-60. Battle layouts: 120 of 120 over 50 fps with 4 bombers when nothing else runs on the PC.
* 3-3 (`portal`): 48-49 fps in the second in which the room opens (frame 1019) in about 1 start of 5, 50+ in the others; 2-1 (`coop4_check.py`): 48 in about 4 runs of
  10 (52-57 in the others). Same with the ROM that still had the Roguelike and Endless modes (2026-12-31).
* 3-1, 4 players bombing (`coop4_check.py`): the lowest second depends on where the bombs fall: 41-59 fps over builds and bomb rhythms (also before the
  difficulties); its other seconds 53-60. On generated runs, 41-42 in the second in which the last
  core goes and the Bubble Chip opens (the stage is won; no second step runs then), in half of the runs.
  Two checks of the suites fail on that margin with the build of 2026-12-30: `portal` 3-1 while the Bubble Chip opens (48; 55 in 6 of 7 runs started a few
  frames apart) and `voice` 1-4 (one main-loop pass lost at frame 446; none in 4 other runs).
* Checks that depend on the random soft blocks / the boot's frame (compared 2026-12-30 over 8 different ways through the picker, the build before the
  Endless mode against the one with it: same rates): `voice` 1-4 "start" loses 1-4 main-loop passes in 3 of 8 (both builds), 1-5 in 0-1 of 8;
  `portal` 3-1's rain is on at frame 50 or 52 (the check wants 50; 2-3 of 8 fail); `fx` 3-3's P4 sometimes cannot walk past the chip (0-1 of 8); `voice` 2-5 "good" loses passes in 1-2 of 8 (both). To tell a real
  regression, vary the fixture's `picks`: moving only `ready` keeps the same stage and says nothing.

Louie bumping into another Louie (1-1, 4 riders): the frame before the bump's star shows the walking Louie
with a piece missing / moved (seen once, `$C4` walk -> animation `$1B`; no strip upload that frame, the OAM
built by SB5 itself). Not a page problem (`c5_*`); not fixed.

Objects without a page at the stage start (1-1, 4 riders on Louies kept from the stage before; seen in QA's
`s0D_4p_la` state 300 frames into the stage): while the stage loads OBJ pages 13-15 are `$7E`, so P4 and two
Louies get no page (`c5_alloc` finds none: `$C5:6B04` with Y = `$7F`); pages 13-15 are `$FF` ~120 frames later,
but those objects keep `$073F` = 0 and draw P1's tiles until their next animation change (walking). Not fixed
(QA's Louie fixtures start at frame 200, before it shows).

Torn bomber poses (fixed): with 4 players some frames showed a bomber with tiles of another pose (walking
streamed characters 17-34 of 84 frames, Bomberman 2-3; lift / throw starts; ~40 frames when 1-1's exit portal
appeared; getting on / thrown off Louies). Measured causes: no free OBJ page with 4 bombers, so SB5's strip
upload rewrote the page on screen (`c5_alloc` took its own page); the portal loaded over P3's lent page; with
4 Louies too every page is taken. See "Co-op pages" / "OBJ page allocator in co-op" above.
`tools/qa_check.py anims` checks every frame; a bomber at the top edge of the screen (SB5 hides the pieces
above line 0, as with one player) is accepted when what is left is part of a pose.

Seats out of the stage at its start (a seat of the roster that died without a life; `!pmask` bit clear)
join with Start while a life is left (`e4_frame` -> `revive`: the nearest safe floor to the seat's spawn
cell `$4E8D`/`$4EA5`). Before, nothing set that cell for P3/P4 out of the stage (it read (0,0)), so they came
in next to P1 in the top left corner, and their corners got no keep-clear area: `e4_spawn_all` now sets it
to their anchor (corner), and `e4_reserve` / `shield` treat a seat out of the stage at that cell like a
bomber (SB5's 3x3, the bomb-and-hide run, shut in by soft blocks; `seat_cell` / `seat_out` / `keep3x3`).
`tools/qa_check.py spawn` checks it on every stage (`Fixture.absent`).

Game over in co-op: SB5's game over (`$C5:3B37`, `$1D23` < 0) runs the player reset `$C4:286F`, whose tail
(`c4_tail`) took the player count from `$1D25`, but in co-op `$1D25` is the participants' mask (`e4_set_masks`):
only the last seat to die. P3 last left `$1D25` = `$04` and `!count` 1: after Continue the stage started with no
bomber and was retried forever (P1 last: a one-player game). `c4_tail` now restores `$1D25` / `$1D24` from the
count chosen on the title (1 player: 1, else 3) and takes the co-op path (lives, `!pmask` = the chosen seats).
QA: `spawn` `gameover`.

Start safety (`tools/coop4_check.py` spawn_safety) passes on every World 1 stage: SB1 enemy starts next to the
lower corners were moved (1-2 spring (13,9) -> (11,7); 1-3 chameleons (13,8), (1,8), (11,11) -> (11,7), (3,7),
(7,11); 1-4 UFOs (3,9), (11,11) -> (5,7), (7,11); 1-4's horned robots at (7,3), (9,9)). 1-4 leaves out the
UFO at (5,7): with SB1 4-4's 4 UFOs, its bomb robot and the 2 horned robots (7 enemies) 4 players measured
45-49 fps. The 3-UFO layout remains for 1-3 players. With four players it dipped to 46 fps,
so `e4_spawn` caps type $35 at two in stage $10, as it caps chameleons in 1-3. Both other enemy types remain.

1-3's chameleons are created by number of players: `coop.CHAMELEONS` (by roster `$012A`: 2 = 1-2 players
-> 7, 3 -> 6, 4 -> 5), `c3_spawn` at `$C3:0452` (the enemy creation `$C3:0450`, A = type) -> `e4_spawn`: a
type 05 in stage `$18` past the count fails as with no free actor (`$C3:0512`, not counted in `$1D50`).
P3/P4 join `$1D25` only after the spawns. Measured (4 players, 6 chameleons): 50-52 fps; 7 with 3: 47.

`python tools/coop4_check.py` (4 seats, nobody dies, everyone walks and drops a bomb a second; 2026-11-21):
every World 1 stage passes (worst second 52-57 fps; 1-4 53 with one enemy OBJ palette).

| Stage | Worst | Why | Proposal |
|---|---|---|---|
| (none) | | | |

### World 3 water effects and Bubble Chip priority

- Floating chip tiles use BG1 high priority over players and bombs. Sparse quadrants give way to fire and are restored after the blast.
- The current doubles the movement step in `la_speed` only while the seat's forced direction at `$7FE140,X` is nonzero on 3-3. Permanent speed stats stay unchanged.
- On 3-3 the Hudson queue at `$018C` receives command `$61` on current entry and `$62` on launch. The spring hook at `$C44A25` retains group 2 ID `$37` elsewhere. The stage upload uses ARAM `$3600-$3DFF` for two sequences and BRR excerpts of Unity's WaterCyrcleCurrent.wav and Geyser.wav. Instruments 28/30 use SRCN $39/$3B.
- Run `python tools/qa_check.py fx --tag=chipwalk --tag=waterprobe --tag=w3visible`. The snow bank behind 3-5 is solid. Only the layer probe opens that corridor, after testing the normal path below.
