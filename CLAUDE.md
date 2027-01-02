# CLAUDE.md

Super Bomberman 6: SNES ROM hack of *Super Bomberman 5 (USA)*. See README.md
(Portuguese, for the owner) and docs/.

## Invariants

* Output is always `python tools/build.py` from the untouched base ROM
  (sha1 checked) + this repo. Never hand-edit a ROM; never commit ROMs.
* The ROM stays 4 MB HiROM (repro carts / real hardware). Anything that only
  works in emulators is a bug.
* Change original bytes only with `rb.patch(addr, expected, new, label)`.
* New data/code only with `rb.alloc(region, data, label)` in regions declared
  in `tools/build.py` (verified `$FF`). Bank-bound tables: palettes in `$81`
  (`bank81`), archive tables in `$E3` (`e3_tables`).
* asar output is taken back by diff (`tools/sb6/asar.py`) and must stay inside
  its allocation; symbols come from `print "SYM name ", hex(label)` lines.
* New WRAM/ARAM usage goes in docs/FREE_SPACE.md; new findings in
  docs/ROM_MAP.md.
* When SB6 replaces an SB5 resource (graphics, palette, arrangement, song,
  sample, table), free the old data in the same change: prove nothing reads
  it (every set's tables, script ops, native callers, sound lists), list it
  in the feature's `OLD_DATA` and call `rb.free_old` (CRC32 check, `$FF`,
  region), then run `tools/mesen/loads.lua` with `LOADS_WATCH` = the freed
  ranges (0 reads). In doubt, keep it and note why under "Not freed" in
  docs/FREE_SPACE.md.

## Layout

* `tools/sb6/features/<feature>.py` — one feature per module, `apply(rb, …)`.
* Native code called from a script: op `FF 1A nn` with nn >= `$F0`
  (`pick_op` in `asm/picker.asm`, `$F0-$F4` its own, `$F7` the players menu limit); add new values there (`$F5` is the
  world map's, `$F8-$FB` the animated title's). Scripts cannot spin in a loop (SB5's `FD 0E n 00 00` sleeps n frames, used by
  `features/options.py`): a native op that must wait puts
  its task to sleep (`title_op` `.again`, docs/ROM_MAP.md "Script tasks").
* Title scene (BG1/BG2): `features/title_anim.py` builds pictures, palettes,
  tile slots and per-frame job tables from `assets/title/layout.json`
  (positions and timings copied from the Unity scene); `asm/title_anim.asm`
  plays them from the NMI. `simulate()` replays the tables on a software
  VRAM at build time; new title animation goes through jobs, not arrangements.
  The menu cursor (`assets/title/Cursor.png`: heads, faces) is SB5's sprite 0
  with its tiles and colors rewritten by `cursor` in the same NMI player
  (`cursor_tables` in `features/title.py` holds the Unity sequences).
* `asm/*.asm` 65816, `asm/spc/*.asm` SPC700 (asar 1.91, `asar 1.90` mode).
* Shared: `rombuild.py` (patch/alloc/map), `lz.py` (SB5 compression),
  `snesgfx.py` (4bpp + palettes), `compose.py` (Unity title layout),
  `brr.py` (BRR codec), `romlib.py`.
* Explosions are redrawn over 3 passes of 4 (`features/explosions.py`: even ones, burning blocks, odd ones): new per-flame work goes on the free one.
* Player bomber: `assets/bombers/bomber.png` is a pose sheet (one 64x64 cell
  per pose, `tools/bomber_sheet.py export|check`); `bomber.py` cuts it into
  pieces/strips at build time. Sprite mappings and animation scripts
  (`assets/bombers/bomber_anims.txt`: pose order, frames, loop point) go in
  `objmap` (bank `$B3`), never in a `$C0-$FF` bank.
* Characters (1-9 and 12, `tools/unity_char.py` ports one from Unity; object type `$10 + n`, own mapping/script tables) are laid
  out like Bomberman: `char<n>_sb6.png` = bomber_sb6.png's layout, colors and
  sequences (`bomber_sheet.py template`), `char<n>_pallete.png` =
  BombermanPallete.png's format, `char<n>_anims.txt` overrides
  bomber_anims.txt per animation. Every character with a sheet is inserted
  (in game and in the picker grid), even one still equal to Bomberman's
  (then it costs only its tables; the grid needs a portrait column or, like char7 for now, a stand-in
  of its pose `$47` in `picker.POSE_PORTRAITS`: the picture's columns skip it); char8 = Big Bomber (Bomberman's
  colors, every walk / carry / idle / victory streamed; HUD heads made by `tools/hud_head.py` from its pose `$47`,
  Unity has none; QA fixture `FX_D` plays it twice); char7 = Cossack Bomber (small only), whose stand
  animations play its walk (`bombers.WALK_AT_REST`, Unity's AnimateFootstepsAtRest) until the idle `$15`;
  palette ids past `$FB` are per seat (`$FC`+seat, docs/ROM_MAP.md); animations equal to his reuse his `[sheet, row]` and pieces,
  edited ones get new tiles. Palettes equal to his share his ids `$5A + n`.
  Animations over 32 tiles are streamed pose by pose (<= 16 tiles each,
  double-buffered page, `bomber_stream` / `stream_nmi` in asm/bombers.asm).
* World 2: `features/world2.py` (`CHAIN`, `ENEMIES`, 2-1's magnets, bomb enemy and exit gate = no portal; 2-2 = SB5's furnace `$23`: vents, the Gurorin, its hatch; 2-3 = SB5's toys `$24`: inner springs, its gate, PoyoTank / PoyoMole and their mounts = `features/poyo.py` + `asm/poyo.asm`, Louie characters 8 / 7, sounds `features/poyo_sfx.py` (ARAM kept on every stage); 2-4 = SB5's 2-12 `$27`: Unity's 3 x 2 gate (BG palette 7) with its shutter at (7, 1)
  as the others, 2 RoboDash + one each of Unity's RedMech / Munchie / Blocker (types `$40-$42`, records relocated by `sb1_enemies.relocate_types`)
  hidden in soft blocks, `asm/w24.asm`; 2-5 = SB5's 2-10 `$25` redrawn as SB2 5-4 with Unity's 2-5 tiles (`sb1_stages`
  "sb6_2-5", own theme `$2C` through `w2_theme`), 2-4's gate place with Unity's 2-5Gate stairs (`w2_gate` `.five`), Unity's
  Pikarin / Kuragarin (types `$43` / `$44`, set 8 palettes `$38` / `$39`: `sb1_enemies.grow_pals`; mapping page 6; they never go after a
  player, twice as fast while the light favours them), a light switch (`world2.SWITCH5`, `w25_light`: a flame toggles
  `!LIGHT`; dark = SB5's Battle stage 4 without its spotlights (the owner's call): color math outside window 1 = the HUD's lines,
  HDMA 7 indirect, fixed table `w25_win`),
  SB5 3-11's fragile floor (`FF FB 5`, `world2.FRAGILE5`, own metatiles through `w25_crack`, zone 3's crack SFX:
  `portal_sfx.CRACK_*`), music `w25sb2`; docs/ROM_MAP.md "World 2");
  2-6 = SB5's 2-11 `$26` as Unity's Stage_2-6 room (`sb1_stages` "sb6_2-6", theme `$2D`): gold rings = fixed soft blocks,
  Unity's Magnet Bomber = SB5's rival drawn as character 10 (`bombers.BOSS_CHARS`, 3 hits, Battle's NORMAL AI), every bomb of
  it a magnet bomb aimed at the players (`asm/magnet.asm`), seats at 1-6's spots facing up, Unity's boss intro (no "start" voice,
  music after the jingle, everyone held 1 s more, no start shield: `w26_intro`, `ai_gate`, `qa_check.py w2` `s26_start`); its
  last hit: Unity's escape (players held, nobody hit, its magnet bomb item, the gate opens, it walks into it and is gone:
  `w26_*`, `ESC6_*`, `s26_end`), music `w26sb2` = SB2's own "Boss" (its sequence and samples, `sb1_music.SB2_NATIVE`, `tools/sb2_song.py`: SB2's driver is an older build
  of SB5's; bass = sample `$01`, never `$09`);
  2-7 = stage `$6A` (SB5's zone 3 arena, a boss record as 1-7's, op `FF 1A F6 0B`): Unity's Sun Mask on 1-7's clown engine
  (`sun_*` in `asm/sb1_enemies.asm`, `!CKIND` = 1; faces `features/sunmask.py`: 8x8 tiles, flipped ones shared; down after
  the start jingle behind an HDMA 7 window (descent and intro at half Unity's speed), no "start" voice, no start shield,
  a blink (closed face 7) before the fight, a broken heart -> Unity's angry (still, a circle, a lagging chase: `angry`, `aim`,
  `mulsin`; hit while angry = only the blink, angry goes on), "STAGE 2-7" in its intro until it starts down (`pause.intro_which`, `intro_tick`), a circle of 32 px kills, bombs it touches are gone and given back (`sun_touch`, SB5's `$C5:189E`); eyes, BG2 buffer
  and BG2 on / off decided together in `sun_oam` (eyes from the face on the screen), applied by `sun_nmi` after SB5's OAM DMA
  (a lag frame keeps both; one `!CKIND` test on other stages: the voice ring has no NMI time to spare), which also rotates
  OBJ priority (its heart over a bomber over its face); its end = the Magnet Bomber's death
  in its OBJ page: `sp_magnet`, `sunmask.magnet()`; SB5's ring of springs dropped), its
  room `sb6_2-7` (`flames_only`), music `w27sb2` = SB2's own "Boss Machine", as 2-6's, then World 3 (`$2B`);
  `qa_check.py boss27` (screenshots of every frame: `tools/qa/sun_screen.py`). SB5's
  other zone 2 stages `$1D-$22` are out (their maps freed). Its stages go through every stage suite, coop4 and flames.
* 3-1's rain (`features/w3rain.py`, BG3, two HUD colors), wakes (BG1, under the sprites) and bodies under water (`features/w3water.py`, `asm/w3water.asm`)
  and its moving water (`sea`) run from the NMI (`w3s_rain` in `asm/w3stage.asm`), rain and water in the pause too;
  details in docs/ROM_MAP.md; `qa_check.py portal` (`w31rain`, `w31water`, `w31wet`, `w31fps` = 4 seats bombing, >= 50 fps, `w31fly`: its Fly
  passes over soft blocks, `sb6_fly`); its enemies = Unity's room 3, one each near the middle: Fly, Frog, Flower, BusterSlime (one 128-tile sheet, 2 palettes:
  `sb1_enemies.W31`, `asm/w24.asm`; `w31kill`, `w31toad`).
* 3-2 (`$2C`) = Unity's Stage_3-2 room 1 with 3-1's rule (cores, Bubble Chip pedestal in place of the room's exit; `asm/w3stage.asm` assembled
  once a stage from `world3.SPECS`, 3-2's copy first in the hooks): SB5's mine cart (Unity's pictures) on Unity's route (`rails32`, wraps round the screen, jumps the
  lava, burns soft blocks as a blast: `cart_burn`; its rolling sound a loop: `portal_sfx.ROLL`), flame leaps (drawn from a table by `leap_oam`, no hit, as Unity's), no soft block over a core's top (`CORETOPS32`), heat = BG1 / BG2 scrolled by HDMA 3 / 4, seats at Unity's
  inner square (`SPAWN32`) round a Rockun, Grein (its copies hit players only, `grein_oam`) / Gashin (walks onto a bomb and eats it) outside (4 enemies, 2
  OBJ palettes shared with the cart and the leaps, slots 3-5 only), exit portal in the enemies' tiles (`exit_kind`: no OBJ room for its own), music
  `w32sb3` = SB3's own sequence and samples (3-1's `w31sb3` too; `sb1_music.NATIVE`: SB3's Hudson driver is nearly SB5's; the way to take SB3 songs); docs/ROM_MAP.md; `qa_check.py portal` (`w32`, `w32cart`, `w32heat`, `w32en`, `w32copy`, `w32leap`, `w32play` = 4 seats bombing + the cart, >= 50 fps).
  The next World 3 stages: a `SPECS` entry each.
* 3-3 to 3-6 (`$2D-$30`) = `world3.SPECS` entries as 3-2 (Unity's room 3 each, cores, Bubble Chip pedestal, weather `features/w3weather.py`,
  gimmicks `asm/w3gim.asm`, enemies `asm/w3en.asm`); 3-6 = SB5's 3-12 rule; the Hall opens portals 6-8 one by one. 3-7 (`$31`) = the
  Pretty Bomber (search bombs, rival 5, character 11: `boss_end`); 3-8 (`$6C`) = Unity's Freezer Venus as kind 2 of 2-7's engine (`v_*`,
  `sunmask.sun_bg(VENUS, VENUS_TILES)`, hold L+R on entry for the Queen transformation below 7 HP), its death -> mode 7 = the credits (`features/credits.py`, `asm/credits.asm`, song
  `tools/compose_credits.py` -> `credm`); docs/ROM_MAP.md; `qa_check.py boss38`. A mode reached from a stage asks its music
  with `42 id 00` in handler 1 (not `FF A0` + `FF 9F`: that came back one byte too far there).
* World 3 stages 3-3 through 3-8 play native SB3 sequences and BRR samples on the SB5 driver (IDs 14, 15, 16, 17, 18, 19). See docs/ROM_MAP.md and .claude/skills/sb6-sb3-music/SKILL.md. The MIDI arrangements are inactive.
* Four-seat spawns (`asm/coop.asm`, e4_spawn) keep two UFOs in 1-4 and omit Fishman in 3-3 and Faroh in 3-4 to leave
  time for explosions and the Bubble Chip opening. The smaller rosters retain all three.
* OAM builder (`features/oam.py` + `asm/oam.asm`): SB5's loops over objects and sprites rewritten (~40 % less time, same OAM), every stage.
  Empty mappings must skip the piece loop. Decrementing zero wraps and overwrites the tasks after OAM (Poyo SFX regression).
* Title menus as Unity's: `features/options.py` (menu `$1036` 0 = GAME MODES / ACHIEVEMENTS / OPTIONS, 5 = GAME
  MODES -> NORMAL GAME / BATTLE GAME / STAGE CREATOR (/ BOSS RUSH), 3 = OPTIONS: LANGUAGE (`features/language.py`: EN / PT / ES, battery RAM `$30:7F60`; texts `assets/texts.json`, `sb6/texts.py`: a new
  text goes there in the three languages), DISCORD -> QR code from `assets/options/discord_qr.png`, RESET SAVE -> Unity's confirm box; a locked BOSS RUSH is
  shown dark and refused; the title always comes back on GAME MODES; 4 = QR / box; BG3 set 5 arrangements 6-12); new options go in OPTIONS. SB5's Options,
  Sound Test and Password screens are freed (mode 7 runs the credits and returns to the title, `$0B` is the achievements scene). Scripts
  that walk the title press A twice (menu 0 then 5) and set `$7F:FD82` = `$FFFF` (no locked character).
* Difficulties and Boss Rush: `features/modes.py` + `asm/modes.asm` (Unity's rules and unlocks; fixed entry table `sb6/mdtable.py`, `!MD_<NAME>` in every
  source; state `$7F:FCA0`, battery RAM `$30:7F10`); a new enemy with its own routine is made faster on HARD by `actor` (a second step, only
  early in the pass). `qa_check.py modes rules`, `COOP4_DIFF=2 python tools/coop4_check.py`; docs/ROM_MAP.md "Difficulties and Boss Rush".
  Its menu's song = `rushm` (`midi_song.RUSH_VERSION` a / b / c, a in the ROM until the owner chooses).
* Arenas (`features/arena.py`, `arena_rooms.py`, `gimmicks.py`, `asm/arena.asm`): one engine for Battle Mode's 24 stages x 5 layouts (Unity's: art, mechanisms,
  unlocks, songs), the made rooms and the creator's stages; metatile ids mean the same in every theme. A new mechanism = a `Piece` + an `E_*` effect
  in `gm_lit`, or a routine of `gm_task` (list its stage in `gimmicks.head`); sprites of its own in `ar_oam`. Look at a layout: `tools/mesen/arena_shot.lua`; all 120: `tools/battle_check.py [stage | stage-layout ...]` (fps, starts; `FIVE=1` = 5 bombers).
* Battle menus (`features/battle_menu.py`, `asm/battle_menu.asm`), stage creator (`features/creator.py`, `asm/creator.asm`; `tools/creator_check.py`): docs/ROM_MAP.md has a section each.
  A Battle's start, HUD, end and revenge carts are Unity's (`features/battle_round.py`, `battle_hud.py`, `battle_win.py`, `battle_cart.py`); side exits =
  PASSAGE in the creator (`st_pass` in `asm/arena2.asm`); pad walks through the menus, languages and a whole match: `tools/screens_check.py`.
  QA agents: `.claude/agents/sb6-qa-tecnico.md`, `sb6-juiz-fidelidade.md`.
* Packed data (`features/unpack.py`, `asm/unpack.asm`, `sb6/pack.py`): graphics a screen / stage only needs once it is loaded are stored packed and opened
  in `$7F:1000-$DFFF` while it is black, never during play. New per-stage graphics go through `unpack.stage_put`, a screen's through `unpack.wram` + `store`;
  `qa_check.py wram` proves nobody else writes there.
* Achievements: `features/achievements.py` + `asm/achievements.asm` (Unity's catalog, 27 entries, 14 of them the Battle stages';
  TinyBomber = the cheat "kode" on the title; battery RAM `$30:7F00`): its toast (OBJ, OAM 88-123, slides down) on a black
  screen between a stage / a match and what comes next (`note_gate`, `$C0:313F`; `qa_check.py note`), the cheat's on the title, with Unity's LifeUp.wav as the stream driver's aux sample (`title_music.lifeup`, command 30, ARAM
  `$DD00-$FCFF`); ACHIEVEMENTS = its own scene, mode `$0B` (Unity's yellow pictures, list rows with a category icon,
  the detail box with the achievement's icon; VRAM below `$4000`: the title does not reload its BG3; music = an original
  calm Hudson song, `tools/compose_ach.py` (versions a / b / c, `midi_song.ACH_VERSION`; no SB2 bass `$09`: its "quau") -> `midi_song.py achm`, loaded as a
  stage's through `sb1_music.STAGES` mode `$0B`; see-through panels = color math on BG2 by HDMA 6 / 7; its cursor in OBJ
  tiles `$C0+` / palette 1: SB5's title cursor object still runs there, hidden in the fade-out; SB5's random animated
  cells `$C1:6DB6` held there); a character
  whose achievement is not obtained is locked in the picker (`char_locks`: darker, its hint below, A refused). RESET SAVE erases
  SB5's files (its own init) and the achievements. OBSEL on the title is `$63`: small sprites are 16x16. `qa_check.py ach`.
* Character select (Normal Game): `features/picker.py` + `asm/picker.asm`
  redraw SB5's Battle picker like the SB6 fan game's SkinSelect: SB5's
  script sets the screen up, then its task sleeps in `pk_loop` while
  `pick_tick` (logic, OAM) and `pick_nmi` (VRAM) run ours. Grid = the
  columns of `assets/picker/CharacterSelectPortrait.png`; one seat chooses
  at a time; top row = animations 02 / 20 of each character (<= 8 16x16
  sprites per pose). Rule: every character's animation 20 lasts 0.5 s there (`picker.WIN_FRAMES` = 30, scaled
  by the build whatever its poses; max 30 poses) and plays whole before the save files open; a new
  character never gets its own time. State in `$7F:FC00` (docs/FREE_SPACE.md). It comes
  before the file selection on the save file screen: players count -> picker -> NORMAL MODE menu
  (`flow` in picker.py: mode 3 states 0 / 1; B goes back one step: picker
  -> title players menu, save files -> picker with the last choices);
  the save files' blue background (`features/menu_bg.py`) and music (stream track 2) go on from one to the other,
  both ways, the screen lit (`bg_only`).
* Bomber colors: every column of `BombermanPallete.png` after the first is
  palette id `$5A + n` of set 0 (`OWN_ID`, `pal_lookup`); columns 1-6 also
  replace the stock ids 1-6. A `char<n>_pallete.png` whose first column is
  not Bomberman's (e.g. 44-column pictures with extra rows) means the sheet
  is painted with those key colors: own 15-color layout (`own_layout` in
  `sb6/bomber.py`; over 15 colors the least used entries are merged into
  the closest, listed by the build), shared by characters with the same
  picture. Cells still equal to bomber_sb6.png are drawn with the nearest
  colors.
* Items, explosions, bombs, eggs drawn like SB6 (Unity sheets `assets/items/sb6_items_sheet.png` =
  Itens.png, `assets/eggs`): `features/items.py` (icons in palette 1, the border's blink: set 0 archive `$5E`,
  script at `$85:EDA1`; Full Fire without border), `features/explosions.py` (flame tiles `$010-$07F` from
  Itens.png's Explosion* cells, fire in palette 2 entries 8-13 from set 6 palette 2; a pierce bomb's flames are
  the normal ones: no BG palette is free, palette 0 entries 8-15 are the HUD's / pause's BG3 colors),
  `features/bombs.py` (OBJ archive `$23`, blues in palette `$58` entries 1-4, gray 9, outline 14; a pierce
  flame never covers a burning soft block: `explosions.SKIP_CODE`), `features/eggs.py` (sheet `$1A`
  columns 6-15, SB6's idle loop in own tables via `asm/bombers.asm`, palette id `$51`).
  Checked by `qa_check.py fx` (also the HUD colors and the pause menu on every stage).
* Stage HUD (Normal Game): `features/hud.py` + `asm/hud.asm` draw SB6 Unity's NormalGameHud (`assets/hud`)
  on BG2 / BG1 (seats 2-3, 4 pixels right) tiles `$D0-$F9` / BG3 tiles `$42-$7F` in hidden map rows that SB5's
  stage IRQ scrolls to (no clock, no score: the clock task stops); dividers, PUSH START blinking for a seat out
  of the stage; its last lines and the lives tab are in the field's BG3 rows 2-4 (heart over the backdrop through
  window 2: `hud_l21`, a line-31 IRQ in `c0_hi`; IRQ handlers run in bank `$80`, so above `$8000`); heads = the
  picker's character / color (`assets/hud/portraits`, drawn at the stage load; CGRAM 15 = a purple for them in the Normal Game); `hud_tick` checks one seat every
  4th frame, queues only changes and redraws every row after a pause. Battle has its own (`battle_hud.py`). Checked by
  `qa_check.py hud` (screen = `hud.render()` of the seats' RAM and picks on every stage, during / after a pause).
* OBJ palettes: a bomber owns all 16 colors of its slot. Louies and eggs
  live in halves of a Louie palette (`asm/louies.asm`, at most two Louie
  colors at once); new OBJ sheets are registered in `objsheets.ObjSheets`.

## Testing

**After changing the ROM run `python tools/qa_check.py`** (`all` adds coop4 + flames, `--list`, `-v`): the
regression suites in Mesen headless, no AI tokens (tools/qa/suites.py: picker colors, every animation in 4
directions with a frame-by-frame pose check, SFX ids, music, every stage's 4 starts (also with P3/P4 out of the
stage, joining with Start: `Fixture.absent`), 1-6 / 1-7 flows and their
intro holds on foot and on Louies (`Fixture.mounts`: Louies kept from the stage before), 1-3's chameleons drawn
every frame; every
scenario fails if SB5's static graphics queue writes a page a bomber / Louie / egg owns). Fixtures (4 players, picks,
stage) are booted once per ROM sha1 and kept as savestates (`build/qa/states`); scenarios load them
(`tools/mesen/qa.lua` steps: pad, poke, place, item, burn, blast, door, louie_type...). A scenario's `profile=(from, to)`
counts the instructions run per 16-byte code block in those frames (`Log.prof`; `$80:F490` is the NMI wait):
find what costs fps there before optimizing. A new feature gets
a scenario + checks there; ids and addresses it relies on are listed at the top of tools/qa/suites.py.

**SB6 is played as the Normal Game with 4 players and Louies: every stage has
to stay playable that way.** OBJ palette slots: 0 stage, P1-P4 one each, one
Louie palette (two Louie colors at once, `asm/louies.asm`) -> at most 2 slots
for a stage's enemies (kinds can share one, `pal` in `sb1_enemies.KINDS`).
Per-frame cost matters as much (4 bombers, their bombs, the enemies: 16x16
pieces, no per-frame loops over every actor). After changing a stage, its
enemies or per-frame code, run `python tools/coop4_check.py [stage ...]`
(Mesen, 4 seats, nobody dies, everyone bombs; fails under 50 fps, without
Louie colors, with P3/P4 on borrowed colors, or with an unsafe start). A stage that cannot pass is
not shipped quietly: propose a change to the owner (fewer enemies, shared
palettes, simpler poses) and list it under "Known 4-player failures" in
docs/ROM_MAP.md.

**Every seat's start must be safe (all 4 corners, every stage).** No seat may
start where it has to die to open a way, or next to an enemy. The check
fails a seat that, with every random soft block it could get, cannot drop a
bomb and hide from it (any fire range) within 5 + 5 cells, or that has an
enemy starting fewer than 6 walking cells away (soft blocks ignored). A seat out of the stage (it joins with Start)
is judged at its spawn cell (`$4E8D`/`$4EA5`), which must be its corner.
`e4_reserve` (asm/coop.asm) keeps a bomb-and-hide run clear for each seat
when the soft blocks are scattered; enemy starts go where the check allows
(`sb1_enemies.STAGE_ENEMIES`). Never ship a stage failing this.

**Explosions must look like 1-1's on every stage.** After changing a stage's
tiles, palettes, BG layers, scripts or `asm/stage_anim.asm`, run
`python tools/flame_check.py [stage ...]` (Mesen, 4 seats dropping bombs):
every flame tile on screen must keep SB6's fire pixels and colors
(`features/explosions.py` `tiles()`, a pierce bomb's too), show the place's own floor around the
fire (see-through on BG1 over a BG2 field; an arena drawing flames on its
field layer may show its most common floor), scroll with the field and sit
on flame cells. A new stage draws its flames on BG1 over the field (`$0F61`
= 1, SB5's see-through set) unless its field is BG1. (3-1 is the exception the owner
asked for: its roof is BG1, so its flames go on the BG2 field under the leaves, `sb1_stages` `flames_field`.)

New songs (menus, scenes, stages) in the Hudson driver: follow `.claude/skills/sb6-compose-music/SKILL.md`.
SB3's own songs (World 3's stages, the owner's preferred way): `.claude/skills/sb6-sb3-music/SKILL.md`, `tools/sb3_song.py`; SB2's own songs the
same way: `.claude/skills/sb6-sb2-music/SKILL.md`, `tools/sb2_song.py` (capture / find / extract), `SB2_NATIVE` (2-1 to 2-7). Never SB2's bass `$09`. After taking a
song, compare it note by note with the original's log: `tools/song_check.py` (notes, vibratos, slides).

New/edited characters: follow `.claude/skills/sb6-character/SKILL.md`
(walk test: `tools/mesen/walk_capture.lua` + `tools/walk_check.py`).

Mesen 2 headless: `Mesen.exe --testrunner ROM script.lua` (portable
`settings.json` with `AllowIoOsAccess` and SNES controllers on ports 1-2).
Lua: `emu.read(a, emu.memType.snesDebug | spcRam | spcDspRegisters)`,
`emu.getState()["spc.pc"]`, write callbacks on WRAM use bank-00 addresses,
input via `emu.setInput` in the `inputPolled` event. The boot logo (mode 1)
shows at frames ~56-410, then the hack goes straight to the title (mode 2,
SB5's intro is skipped; the title's own intro runs at frames ~450-670,
music and pads from ~730); an attract demo of SB6's stages / Battle layouts starts ~32 s later (`features/demo.py`, `tools/demo_check.py`). Old scripts that
wait for frame ~5650 still work (the title is already up). Check: title music streams (`$0100` = 1, SPC PC in `$70xx`), OPTIONS opens
the DISCORD submenu / QR on the title (`features/options.py`; SB5's Options
and Password screens are gone), Normal Game opens the picker with the save menu music (`$010A` = 2, voice 7 pitch `$0600`),
which goes on in the save files, the stage
releases it (Hudson PC `$08xx`, stage music). `python tools/qa_check.py menus` (`tools/menu_check.py`)
drives those menus with one player: sounds played to their end across screens, each screen's track, the
NORMAL MODE menu's answers (~0.8 s) and its hand cursor's sprite.

The testrunner ignores the multitap setting (every port lands on P1), so
P3/P4 input is injected by Lua with `emu.write` to `$2C/$31/$36+seat` from an
exec callback at `$C0:0AF9` (end of the pad reader).

## Sound gotchas

* Hudson's `$10` loader returns instead of jumping; the stream driver is
  started by patching its `RET` at `$1041` and returns through it.
* While streaming, every non-SFX request must release first; SFX go to the stream driver (move/accept/back) or are dropped.
* `$03CD` (song in ARAM) is set to `$FF` when the ring overwrites song 1.
* Menu SFX 1/4/3 (move/accept/back) are recordings (`assets/sound/menu_*.wav`)
  kept as samples at ARAM `$B900-$DCFF`; Hudson's definitions of those SFX
  are swapped in and out by the song/set upload hooks (`song_hook`,
  `set_hook` in `asm/title_music.asm`), the stream driver plays the same
  samples from scripts. A song whose samples or echo buffer reach that
  area gets SB5's beeps back; changing the notes in `MENU_SFX` means
  reading the new pitch from voice 0 in Mesen (`SFX_PITCH`).
* In-game SFX (cornered, SB1's player and enemy deaths: `features/game_sfx.py`,
  `asm/game_sfx.asm`; World 1's portal: `features/portal_sfx.py`, SFX `$62` on the SB1 song's bell; every other
  stage sound is SB5's) are Hudson SFX `$5E-$60` whose data sits in ARAM
  `$5900-$657F` (SB5's group-3 voice buffer) + a part below the echo buffer;
  title_music's sound/set/song/loop hooks call `gs_*`. Only send them while
  `$0188` = 1 (R in ARAM). Research: `tools/spc_render.py` turns a Mesen log
  of S-DSP writes into a WAV.
* SB6's stage voices (1-1, 1-3 to 1-5, 1-6's first duel, 2-1 to 2-3 with their gates' sound as clip 5; 1-2 "good" only, from its piano's ARAM after the song: `GOOD_RING`; "start" `START_DELAY` passes after the start jingle 0/`$20`, between
  it and the music, a random "good" with the clear jingle 0/`$21`, or 0/`$22` after the bosses of 1-6, 1-7, 2-7 and 3-8 (a ring
  in what SB5's boss victory music leaves, `END_*`); `features/voice_sfx.py`, `vs_*` in
  `asm/game_sfx.asm`) play from a ring of BRR blocks (the cornered sound's part B ARAM below `$DD00`, B goes back
  after each voice; 1-3 / 1-6: a range of its own) that the main loop refills with Hudson's port-1 transfer, on idle
  time unless the voice is about to catch up (the driver answers port 1 every ~100 lines: start under line 185,
  give up at 195, stop at 200). With 4 players there is no idle time: "start" is `START_STEPS` semitones lower
  where its ring is small. A gate's sound that fits the ring below part B (`vs_room`)
  is loaded once "start" is over and waits there: streamed, it took 3-1 to 34-41 fps. `qa_check.py voice` checks no underrun / overwrite, no lost pass, part B back and the
  cornered sound played to its end.
* Stage music is Hudson's (World 1 included). 1-1 to 1-5 and 1-7 play SB1's World 1-4 and 6 songs and its boss song
  converted to Hudson songs (`features/sb1_music.py` `STAGES`, from `assets/sound/sb1_w<n>_song.txt`,
  made by `tools/sb1_song.py` from a Mesen DSP log of SB1; fades and glides of held notes included; 1-6 plays SB1's World 5 song the same way, `w5`; the `*m_song.txt` MIDI versions are kept unused): `sb1m_song` in
  `asm/title_music.asm` uploads it instead of SB5's ZONE1 samples while the
  stage loads (never while a stage runs: an upload freezes the game), with
  SB5's jingles kept as commands 2-4; Hudson still counts set `$2C` as loaded, so the
  next stage's ZONE1 sequence is sent again by `sb1m_song` (`SB1M_FLAG`). Hudson instruments need release GAIN bit 7 set, and a
  track must reset channel state left by the previous song (`FE 04`, `FE 01`).
  A block several songs upload with the same bytes (samples) is stored once: a list = own blocks, end word,
  jump address, then raw entries `[length, ARAM, ROM long]` that `sb1m_song` sends (`sb1_music.song_list`,
  checked by `sent`; World 1: 225 -> 82 KB, no audible change). New songs go through it and reuse SB1's
  samples byte for byte so they dedupe.
* Fitting a song to a reference WAV (Unity's): `tools/music_fit.py` (loop -> row, NNLS gains, sample search, Mesen
  `rec` from fixture frame 300, `eval`), method in docs/MUSIC_FIT.md; in game Hudson songs run ~1 % slower than their
  nominal row. Owner picks among A/B WAVs.
* Streamed music shares the chunks that sound like the same place of an earlier bar
  (`title_music.reuse_chunks`, `*_REUSE_TOL` x the chunk's BRR noise, decoded from the S-DSP's real
  history; `phrase_pcm` cuts the WAV to whole phrases, so that a bar is a whole number of chunks; the playlist goes
  into the segment table). Title (`TITLE_PHRASE`,
  8 x): 292 -> 253 KB. The save file
  and Battle menus are Hudson songs since 2026-12-30 (`tools/compose_menus.py`, `savem` / `battlem`, three versions each, a / a approved by the owner, `SB6_SONGS`). New streamed music: measure the WAV's phrase
  period first, make A/B WAVs, the owner listens.
* The title intro's sounds (pan, drops) are one pre-mixed stream in bank
  `$FC`; `PAN_LEAD_FRAMES` is the measured wait from its start to the pan.
  Mesen `spc.cycle` runs at 2.048 MHz.
