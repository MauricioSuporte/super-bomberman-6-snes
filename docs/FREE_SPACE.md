# Free space and ownership

`tools/build.py` registers each region with `add_region()`, which fails the
build if any byte is not `$FF` in the base ROM. Allocations are listed in
`build/sb6.map`.

## ROM

| Region | Size | Owner / rule |
|---|---|---|
| `$C1:FA00-$C1:FFFF` | 1.5 KB | `bank81`: palette tables and colors (must be in bank `$81`). Only free space in that bank. |
| `$E3:E200-$E3:FFFF` | 7680 B | `e3_audio` for World 3 boss samples. |
| `$E3:DD60-$E3:E1FF` | 1184 B | `e3_tables`: graphics archive tables (must be in bank `$E3`). |
| `$D0:6300-$D0:7FFF` | 7.4 KB | `d0`: stage theme tables (metatiles, collisions; must be in bank `$D0`). After theme `$2B`'s metatile table (ends `$D0:62EE`). |
| `$C0:4D70-$C0:5EFF`, `$C1:77F0-$C1:7EFF`, `$C2:4210-$C2:7EFF`, `$C3:7E90-$C3:7FEF`, `$C4:5A40-$C4:7EFF`, `$C5:6FA0-$C5:7EFF` | | `c0`..`c5`: co-op code that must sit in the bank of the routine it hooks (`JSR`/`JMP` targets, seat-loop stubs); `c5` also the magnet bomb (`asm/magnet.asm`) and World 1's item lists (`asm/stage_items.asm`). |
| `$C0:FED0-$C0:FFAF` | 224 B | `c0_hi`: `$FF` padding before the header; code reached by the IRQ entry (`JMP ($006D)` runs in bank `$80`, so above `$8000`): the SB6 HUD's line-23 -> line-31 IRQ stub (46 B). |
| `$E4:0000-$E4:FFFF` | 64 KB | `bulk`: hack code (65816), scripts, arrangements, title tiles. |
| `$E5:0000-$E8:F629` | 253 KB | streamed BRR (title music at 12 kHz), 404 chunks of 162 bytes per bank (`audio_E5`..`audio_E9`): 1601 chunks stored for the 1848 played (`title_music.reuse_chunks`, `TITLE_PHRASE`, 8 x the BRR noise; 2026-11-28, was 292 KB). |
| `$E9:0000-$EB:FFFF` | 192 KB | `free_e9`..`free_eb`: held the menus' streamed music (save file, Battle Mode, a battle's start fanfare: ~205 KB with `music_fd`) until 2026-12-30; those menus now play Hudson songs composed for SB6 (`savem`, `battlem`: `tools/compose_menus.py`, a few KB each on samples already here). Now: characters' HUD heads, sheets and mappings of chars 9 / 12, the packed screens. |
| `$FD:0000-$FF:FFFF` | 192 KB | `music_fd`, `music_fe`, `music_ff`: 2-4's enemy code and records (`music_fe`), songs, packed stage blocks. |
| `$D2:0000-$D2:14FF` | 5376 B | `modes`: `asm/modes.asm` (difficulties, Boss Rush); starts with a table of `JML`s at fixed addresses (`tools/sb6/mdtable.py`). SB5's padding. |
| `$D2:1500-$D2:17FF` | 768 B | `unpack`: `asm/unpack.asm` (packed data -> `$7F`), its table of stage blocks. SB5's padding. |
| `$D2:2200-$D2:3FFF` | 7680 B | `arena`: `asm/arena.asm`; ~800 B left. |
| `$D2:4000-$D2:4FFF` | 4 KB | `bmenu`: `asm/battle_menu.asm`. |
| `$D2:5000-$D2:69FF` | 6656 B | `creator`: `asm/creator.asm`. |
| `$D2:1800-$D2:21FF` | 2560 B | `pad_d2b`: SB5's padding, free (the Endless mode was there). |
| `$EC:0000-$EF:FFFF` | 256 KB | `stream_ec`..`stream_ef`: bomber poses streamed one by one (DMA sources, `asm/bombers.asm`). `stream_ef` currently holds the parts of Super Bomberman 2's sound RAM image the ZONE2 world map music plays (19 KB stored: the samples shared with 2-1's song and the accept recording are read from elsewhere, `world_map.sound` `DRIVERS` keep), `stream_ed` the Hudson upload list of World 1's 1-1 music (SB1's song, 27.7 KB: sequence + samples, `sb1_music.py`). |
| `$F0:0000-$F2:FFFF` | 192 KB | `obj_f0`..`obj_f2`: OBJ sheets (raw 4bpp, 1 KB strips aligned to `$400`: bomber, Louie sheets recolored for palette entries 1-7) and the relocated OBJ sheet table (`tools/sb6/objsheets.py`). |
| `$F3:8000-$F3:FFFF` | 32 KB | `objmap`: sprite mappings and bomber animation scripts, addressed as bank `$B3` (the OAM builder needs WRAM in the data bank). |
| `$F4:8000-$F4:FFFF`, `$F5:8000-$F5:FFFF` | 64 KB | `objmap2`, `objmap3`: mappings/scripts of characters 1-9 (banks `$B4`, `$B5`), used when `objmap` is full. |
| `$F6:0000-$F9:FFFF` | 256 KB | `obj_f6`..`obj_f9`: OBJ sheets of edited characters 1-9 (after `obj_f0`..`obj_f2`). |
| `$FA:0000-$FB:FFFF` | 128 KB | `title_fa`, `title_fb`: animated title (`tools/sb6/features/title_anim.py`): raw tiles and map rows sent by DMA, job/frame tables, `asm/title_anim.asm` (~94 KB used). |
| `$FC:0000-$FC:783B` | 30 KB | `title_fc`: the title intro's sounds (pan + character drops) as streamed BRR chunks (must start the bank; the rest is free). |
| `$F3:0000-$F3:7FFF`, `$F4:0000-$F4:7FFF` | 64 KB | `sb1_f3`, `sb1_f4`: the parts of Super Bomberman 1's sound RAM image the ZONE1 world map music plays and that are not already in the ROM (12.7 KB of 43 KB: driver, SFX / song data, SB6's accept instrument; its samples 2, 4, 6, 7 are read from the World 1 songs' copies and SB6's accept recording is stored here, ZONE2's list reads it; `world_map.sound`). `sb1_f4` is empty (2026-11-28). |
| `$F5:0000-$F5:7FFF` | 32 KB | `wmap_f5`: world map ZONE1/ZONE2 tiles, sea frames, ship light colors, set 1 arrangements (~21 KB used). |
| `$D3:C670-$D3:E50D` | 7838 B | `free_d3`: was SB5's ZONE1/ZONE2 island tiles (set 3 archives `$0F`/`$10`), freed by `world_map.free_old_zones` (also listed as set 0 `$6E`/`$6F`, set 6 `$12`/`$13`: nothing loads them). Unused. |
| `$E2:1371-$E2:1B10` | 1952 B | `free_e2`: was SB5's ZONE1/ZONE2 island arrangements (set 4 `$0F`/`$10`). Unused. |
| `$D3:E50E-$D3:F0D6` | 3017 B | `free_d3_z3`: was SB5's ZONE3 planet tiles (set 3 archive `$11`); ZONE3 is now the World 3 Hall (`features/world3.py`, `world_map.build_zone3`), its only loader was SB5's ZONE3 script (`$C7:14FD`). Unused (2026-12-10). |
| `$E2:1B11-$E2:1E74` | 868 B | `free_e2_z3`: was SB5's ZONE3 arrangement (set 4 `$11`). Unused. |
| `$C1:99A6-$C1:9A69` | 196 B | `free_81_z3`: was SB5's ZONE3 palette (set 3 `$12`); bank `$81`: holds the World 3 Hall's colors (set 1 palette 3). |
| `$C1:985E-$C1:99A5` | 328 B | `free_81`: was SB5's ZONE1/ZONE2 palettes (set 3 `$10`/`$11`, also set 6 `$3E`/`$3F`); bank `$81`, so it can hold palettes. Unused. |
| `$C5:E22D-$C5:EB44` | 2328 B | `free_c5_sheets`: was the stock OBJ sheet table (`$85:E22D`, 291 entries); its only reader `$C5:6B8C` reads the copy in the OBJ banks (`tools/sb6/objsheets.py` frees it in `finish()`, so it is declared after the bomber features have allocated). Also addressable as `$85:E22D`, i.e. fit for data that must sit in a `$80-$BF` bank (sprite mappings). Unused. |
| `$C4:3093-$C4:30C2` | 48 B | `free_c4_mine`: was SB5's mine setup (a bomb of ability `$20`); its only caller, the `JSR` at `$C4:3076`, is jumped over (`features/magnet.py`). Bank `$C4` code. 40 B used: 2-6's AI gate (`world2.ai_gate`: the Magnet Bomber's update without SB5's AI while its start holds the seats or it flees), then `boss_stop`'s stub (`world1.py`, 10 B: `$C4:2DF8`). |
| `$D5:9993-$D5:A544` | 2994 B | `free_d5`: was the Hudson boot logo's tiles (set 3 archive `$46`, LZ; same entry as set 0 `$A5`, set 6 `$49`, set 8 `$81`, stock OBJ sheet 165), freed by `boot_logo.free_old`. Unused. |
| `$DC:501D-$DC:6D0B` | 7407 B | `free_dc_zone1`: were SB5's ZONE1 stage music samples `$25`-`$26` (song 5's own; no other song lists them), freed by `sb1_music.free_old`: every World 1 stage with that music uploads its SB1 list instead of song 5; only SB5's ZONE1 stages outside the chain (`$0E`, `$0F`, `$12`-`$16`) would still upload them (checked in Mesen: 0 reads on 1-1..1-7, the title and the demo). Set `$2C` (the sequence) is kept: the stage scripts still send it and the lists copy its jingles. Unused. |
| `$D9:E464-$D9:EC39` | 2006 B | `free_d9`: was SB5's death voice (sound set `$48` upload list + end mark + jump word), freed by `game_sfx.free_old` once set `$48` points at R. Unused. |
| `$E2:0264-$E2:06B3` | 1104 B | `free_e2_title`: was SB5's title scene and logo arrangements (set 4 #2, #3), freed by `title.free_old`. Unused. |
| `$E2:07A2-$E2:07F3` | 82 B | `free_e2_copy`: was SB5's "(c) 1997 HUDSON SOFT" arrangement (set 4 #6). Unused. |
| `$E2:CAF3-$E2:CBE7` | 245 B | `free_e2_boot`: was the Hudson boot logo's arrangement (set 4 `$D3`). Unused. |
| `$C7:4000-$C7:FFFF`, `$C8:0000-$C8:FFFF`, `$C9:0000-$C9:7FFF` | 144 KB | `free_c7_sheets`, `free_c8_sheets`, `free_c9_sheets`: were SB5's playable characters' OBJ sheets 1-20 (raw 4bpp, set 0 archives 1-`$14`), freed by `bombers.free_stock_sheets` once every character's `[sheet, row]` table names only SB6 sheets (it fails the build otherwise, or if `assets/bomberman/sheet.png` edits them). Boss rivals use the same per-character tables. Louie sheets follow at `$C9:8000`. Free again (they held SB1's World 1 stage sound RAM images while SB1's driver played the stages); `$C7:4000` starts with 1-7's SB1 boss song list (32 KB, `sb1_music.late_alloc`); `$C8:0000` starts with 1-7's clown pictures (10 KB, `sb1_enemies.clown_alloc`: the first thing put there), then the title cursor; the chameleons' poses and the pause menu use `$C9`/`$C7`. |
| `$D6:A3ED-$D6:CAA6` | 9914 B | `free_d6`: was SB5's two title characters (set 3 OBJ archives `$61`/`$62`, LZ), freed by `title.free_old`; the byte at `$D6:A3EC` stays (the decompressor of archive `$60`, the menu cursor, reads it). Archive `$63` (the exit portal's beam, `$D6:CAA7`) follows and is kept (it used to be freed too: portals were invisible). Held `asm/sb1_enemies.asm` until 2-7's Sun Mask (2026-12-04): the code outgrew it and went to `music_fe` (`sb1_enemies.CODE_REGION`); the stage voices (placed last, `voice_sfx.REGIONS`) take it now (9090 B). |
| `$C7:00DE-$C7:0AB1` | 2516 B | `free_c7_options`: were SB5's Options (mode `$0B`), Sound / Sound Test and Password (mode 7) scripts and tables, freed by `options.free_old` (the mode table entries now point at the title's record). Bank `$C7`: fit for scripts. Unused. |
| `$E3:0000-$E3:127F` | 4736 B | `free_e3_options`: was the Options screen's tiles (set 3 archive `$92`, raw). Bank `$E3`, so it can also hold archive tables. Unused. |
| `$D4:9DFE-$D4:AFA8` | 4523 B | `free_d4_options`: was the Options / Password background (set 3 archive `$25`, LZ); its first byte `$D4:9DFD` stays (archive `$24`'s decompressor reads it). Unused. |
| `$E1:9DD9-$E1:A051`, `$E1:C03F-$E1:CC96` | 3793 B | `free_e1_options`, `free_e1_options2`: were the Options frame / menu / Stereo-Mono / Sound Test arrangements (set 6 `$C3`, `$DA-$DD`). Unused. |
| `$E2:C3FB-$E2:C7A2` | 936 B | `free_e2_password`: were the Password arrangements (set 4 `$C6`/`$C7`). Unused (slot `$C6` now points to the stage intro's dash, in `free_e2`). |
| `$D5:C9DB-$D5:CEAA` | 1232 B | `free_d5_font`: was SB5's stage intro / HUD font with ZONE (set 3 archive `$4D`, LZ), replaced by the WORLD one in `bulk` (`world1.text`); its first byte `$D5:C9DA` stays (the decompressor of the archive before may read it). Only that archive entry named it. Unused. |
| `$D9:D641-$D9:D795`, `$DA:CEFE-$DA:CF29` | 385 B | `free_d9_password`, `free_da_password`: were the Password music's sequence (sound set `$41`, music id `$1B`) and song `$1A`'s upload list. Unused. |
| `$CD:0885-$CD:15CC`, `$CD:1F39-$CD:31FA`, `$81:ACE8-$81:AD8B`, `$81:AE10-$81:AF17`, `$D0:A550-$D0:A5F6`, `$D0:A627-$D0:A72B` | 8.9 KB | `free_cd_stage2`, `free_cd_stage45`, `free_81_stage2`, `free_81_stage45`, `free_d0_maps1`, `free_d0_maps2`: were SB5's ZONE1 stage tiles (set 4 archives 2, 4, 5), palettes (set 4 palettes 2, 4, 5) and maps 2-4, 6-11, freed by `sb1_stages.apply` (World 1 uses SB1 4-4/6-4 tiles and its own maps; themes 4 and the other maps belong to stages no longer in the chain). The first byte of each archive/map range is kept: SB5's LZ reader (`$C0:1D46`) reads one command byte past the stream before. Checked with loads.lua / a read watch on stages `$0D $11 $18 $10 $17 $67-$69` and the attract demo: 0 reads. Unused. |
| `$D0:0286-$D0:0385`, `$D0:809C-$D0:80BB` | 288 B | `free_d0_themes45`, `free_d0_coll45`: were SB5's theme 4 and 5 metatile / collision tables (15 + 17 ids), freed by `sb1_stages.apply` (2026-11-21): 1-5 (theme 5) got its own 33-id tables in `d0` (the hard block lights), 1-7 (theme 4) already had its own; no other played stage names themes 4/5. Read watch on 1-4, 1-5, 1-6, 1-7: 0 reads of SB5's tables (1-6 / 1-7 read only their new tables placed here). Used by 1-6's theme `$28` tables and 1-7's collisions. |
| `$CB:0462-$CB:0D85`, `$CB:12E6-$CB:1AC6` | 4.3 KB | `free_cb_enemies1`, `free_cb_enemies2`: were SB5's enemy types 02, 03, 05, 06 OBJ tiles (set 8 archives 4, 5, 7, 8, LZ); now first hold the SB1 enemies' archives, freed by `sb1_enemies.apply` once those types show SB1's enemies. The first byte of each run is kept (SB5's LZ reader reads one byte past the archive before). Read watch on stages `$0D $11 $18 $10 $17 $68` and the attract demo: 0 reads. Unused. |
| `$CB:300E-$CB:345F`, `$CD:3C81-$CD:44FC`, `$D0:A803-$D0:A862`, `$D0:0416-$D0:04F5`, `$D0:80CE-$D0:80E9`, `$81:8A10-$81:8A25` | 3.6 KB | `free_cb_bombenemy`, `free_cd_stage7`, `free_d0_map10`, `free_d0_theme7`, `free_d0_coll7`, `free_81_pal9`: were SB5's bomb enemy tiles (set 8 archive `$0D`), castle tiles (set 4 archive 7), map `$10`, theme 7 metatiles / collisions and set 8 palette 9, all replaced by `world2.apply` (2-1's magnets and bomb enemy). Each is named only by its own table (the stock OBJ sheet table's copies are freed). The first byte of each LZ is kept. Read watch on `$1C $1D $1F $23 $24` (4 players, 900 frames): 0 reads. Unused. |
| `$CB:4B2A-$CB:57DB`, `$CB:3461-$CB:3952`, `$CC:1F28-$CC:24F0`, `$CD:44FE-$CD:6018`, `$D0:AA9A-$D0:AAF2`, `$D0:04F6-$D0:07A5`, `$D0:80EA-$D0:813F`, `$81:8A46-$81:8A83`, `$81:8AEE-$81:8B11` | 13.7 KB | `free_cb_type10`, `free_cb_flame`, `free_cc_type37`, `free_cd_stage8`, `free_d0_map17`, `free_d0_theme8`, `free_d0_coll8`, `free_81_palbc`, `free_81_pal10`: were SB5's type `$10` tiles (set 8 archive `$12`: stages `$1F` / `$22` only, out of the chain), furnace flame tiles (archive `$0E`), types `$37` / `$38` tiles (archive `$32`, placed by no stage), furnace stage tiles (set 4 archive 8), map `$17`, theme 8 metatiles / collisions and set 8 palettes `$0B` / `$0C` / `$10`, all replaced by 2-2 (`world2.apply`). Each is named only by its own table (the stock OBJ sheet table's copies are freed). The first byte of each LZ is kept. Read watch on what is left free, on `$0D $1C $23 $1E $24 $27 $2B` (4 players, ~900 frames): 0 reads (but the LZ reader's one byte past 2-2's own new archives). Partly reused by 2-2 (flame and ember tiles, map, theme); `free_cd_stage8` and `free_cc_type37` are unused. |
| `$CD:601A-$CD:6696`, `$D0:AAF7-$D0:AB28`, `$D0:0A56-$D0:0AE5`, `$D0:8196-$D0:81A7`, `$CC:16C2-$CC:1817` | 2.2 KB | `free_cd_stage9`, `free_d0_map18`, `free_d0_theme10`, `free_d0_coll10`, `free_cc_type3b`: were SB5's toy stage tiles (set 4 archive 9), map `$18`, theme `$0A` metatiles / collisions (2-3 to 2-6's share the copies with the gate added), type `$3B`'s tiles (set 8 archive `$30`; its palette `$34` is rewritten in place), replaced by `world2.apply` / the Poyos. Each is named only by its own table (and the stock OBJ sheet table's copy; no object asks for that sheet). Read watch (2026-11-30, 2-3's and 2-4's load and play with 4 riders): 0 reads. |
| `$D6:CFE2-$D6:D870` | 2.1 KB | `free_d6_faces`: SB5's 18 battle score faces (set 3 archive `$64`, LZ), replaced by SB6's heads (`features/battle_heads.py`: 2 raw OBJ pages in `bulk`). Only its table entry (now the new sheet's) and the stock OBJ sheet table's copy named it; 0 reads in a battle. |
| `$81:893C-$81:897F` | 68 bytes | `free_81_tankpal`: was SB5's tank's 32-color OBJ palette (set 8 palette 4, named only by enemy type 04's record), freed by `sb1_enemies.apply` when type 04 became SB1 4-2's horned robot (palette `$31`, shared with the UFO / bomb robot). Read watch on stage `$10` (and `$0D`) with 4 players: 0 reads. Unused (bank `$81`: palettes). |
| `$C0:6001-$C0:6B89`, `$C0:6B8A-$C0:752F` | 5423 B | `free_c0_flames`, `free_c0_items`: were SB5's flame tiles (set 0 archive `$5D`, LZ) and item tiles (set 0 archive `$5E`, LZ), freed by `explosions.free_old` (2026-11-22); the first byte `$C0:6000` stays (the archive before reads one byte past its stream). Only those two archive entries name them (the stock OBJ sheet table and its copy list them as sheets `$5D`/`$5E`, which no object asks for: loads.lua logged no sheet `$5D`/`$5E`). Checked with a build that put the new archives in `free_c8_sheets`: read watch on `$C0:6001-$C0:752F` through the title, the attract demo and stages 1-1 and `$13` with 4 players dropping bombs: 0 reads (the same watch on the new data's place: 200+ reads at the stage load). Hold SB6's flame tiles (2889 B) and item icons (2440 B), LZ. |
| `$CA:D400-$CA:DDBD` | 2494 B | `free_ca_bombs`: was SB5's bomb sprites (set 0 archive `$23`, LZ), freed by `bombs.free_old` (2026-11-23). Named only by its archive entry (`$E3:BF74`) and the stock OBJ sheet table's copy (`$85:E345`, freed; the relocated copy of `ObjSheets` is pointed at SB6's too). Holds SB6's bomb sprites (2454 B, LZ) at the same address. |
| `$C1:90B8-$C1:90C5` | 14 B | `free_81_fire`: was SB5's fire colors (set 6 palette 2: `[$2B, 5, 5 colors]`, named only by set 6 id 2, loaded by every stage's set-up `$C5:13DC`), replaced by SB6's 6 colors in `bank81` (`explosions.fire_palette`). Unused (bank `$81`). |
| `$D8:FB02-$D8:FFEB` | 1258 B | `free_d8`: was SB5's title song sequence (sound set `$28`), freed by `title_music.free_old`, which also turns the title's `FF A0 02` music loads into skips. Unused. |
| `$D9:941F-$D9:999B`, `$DA:CBCE-$DA:CC49`, `$DE:5DE0-$DE:7267`, `$DE:7EBF-$DE:8A61` | 9764 B | `free_d9_battle`, `free_da_battle`, `free_de_battle1`, `free_de_battle2`: were SB5's Battle menu music (id `$13`: set `$39`'s sequence, song 18's upload list, samples 100 and 102; its other samples are shared), freed by `title_music.free_old`. |
| `$CD:6698-$CD:6EF4`, `$D0:ABCF-$D0:AC07`, `$D0:0AE6-$D0:0C15`, `$D0:81A8-$D0:81CD` | 2540 B | `free_cd_stage10`, `free_d0_map1c`, `free_d0_theme11`, `free_d0_coll11` (`world2.OLD_DATA`, 2026-12-02): were SB5's 2-12 (`$27`) set 4 archive `$0A`, map `$1C`, theme `$0B` metatiles / collisions (only that stage names them; `tools/mesen/loads.lua` through 2-4 with 4 players: 0 reads). 2-4's own went to `free_cd_stage8`, `free_d0_theme8`, `free_d4_options`; `free_d0_theme11` holds its 46 bytes of collisions, the rest is unused. |
| `$D0:AB2D-$D0:AB53`, `$C2:3B9A-$C2:3BA7`, `$81:8862-$81:88CF` | 163 B | `free_d0_map19`, `free_c2_springs6` (`world2.OLD_DATA`), `free_81_set8pal` (`sb1_enemies.grow_pals`), 2026-12-03: were SB5's map `$19` (only 2-5, `$25`, names it; its new map is an LZ of `sb1_stages`), `FF F3` list 6 (2-5's springs: only `$25`'s load script at `$C6:2DD1` named it, left out) and the set 8 palette table (copied into bank `$81` with 2-5's enemies' ids `$38` / `$39`; read only through the set table's pointer `$C0:0389`). The LZ's first byte stays. Read watch through the boot, title, picker and 2-5 with 4 players (900 stage frames): 0 reads. Unused. |
| `$DA:C512-$DA:C585` | 116 B | `free_da`: was song 1's upload list (sample directory / tuning). Unused. |
| `$DB:43FA-$DB:539E`, `$DB:66EC-$DB:84A0` | 11610 B | `free_db_a`, `free_db_b`: were samples 4, 5, 9 and `$0A`, used by song 1 only (its other samples are shared). Unused. |

Freeing SB5 data: `rb.free_old(name, start, size, crc32, purpose)` (`tools/sb6/rombuild.py`)
checks the original bytes' CRC32, fills them with `$FF` through `rb.patch` and declares the region;
each feature lists what it replaced in an `OLD_DATA` table (`world_map.OLD_ZONE_DATA`). Before freeing,
check every table that can name the data (archive, palette and arrangement windows of every set, the
stock OBJ sheet table, the sound set / song lists), the script ops and native callers that load it
(docs/ROM_MAP.md "Finding who loads a graphics item"), then run `tools/mesen/loads.lua` with
`LOADS_WATCH` set to the freed ranges (it logs CPU reads of every mirror) through the title (with the OPTIONS
submenu and QR), the attract demo, the Normal Game, the world map zones and a stage: it must report 0 reads.
| `$C2:3BE4-$C2:3BF2` | 15 B | `free_c2_fragptrs` (`world2.OLD_DATA`, 2026-12-03): were SB5's `FF FB` (fragile floor) list pointers, read only by `LDA $C23BE4,X` at `$C1:5388` / `538F` / `5396`, now pointed at `w25_lists` (asm/world2.asm). loads.lua read watch through 2-5 with 4 players (where `FF FB 5` runs): 0 reads. Unused. |

Reused for 2-1 theme 7 metatiles and collision data (450 bytes). Freed (2026-12-04, `world2` `free_d0_maps11`, `$D0:A867-$D0:AA98`, 562 bytes): SB5's maps `$11-$16`, named only by the type 02
scripts of SB5's stages `$1D-$22` (zone 2, out of the chain; the old 2-7 `$1E` among them). Read watch (title, attract
demo): 0 reads; every World 2 stage loads its own map. Their enemies' types (9, `$0A`, `$0B`, `$0C`, `$10`) are World 2's
now, their themes / archives / palettes (7, 8) were 2-1's / 2-2's: nothing else of theirs is only theirs but their records'
scripts (bank `$C6`, a few bytes each, kept).

Freed (2026-12-21): `$CD:6EF6-$CD:AD1B` (`free_cd_zone3`, 15.9 KB: SB5's set 4 archives `$0B-$0F`, ZONE 3's stage tiles; the first
byte of `$0B` stays for the LZ reader), `$81:B1CC-$81:B24F` / `$81:B2D4-$81:B377` (`free_81_pal0b` / `free_81_pal0d`: set 4 palettes
`$0B` / `$0D`), by `sb1_stages.OLD_DATA`. Named only by the type 02 scripts of stages `$2B-$35` (3-1 .. 3-6 load their own, `27 Ex` /
`27 Fx`; `$31` / `$32` = 3-7 / 3-8, locked in the Hall until made; `$34` / `$35` out of the chain) and by their table entries
(`$E3:C658+`, `$81:ABF6` / `$81:ABFA`, the only pointers: a byte scan of the ROM finds no other). Palette `$0E` is kept (stage 3's
script names it). Used by voice clips / rings and animated tiles. Also 2026-12-21: the Bubble Chip's crash data is stored once
(its pieces over the HUD hidden at run time, asm/w3stage.asm), the stages' voice rings with the same bytes once (`voice_sfx._heads`).

Not freed (2026-12-21): `FF F1` list 1 (SB5's stage `$21`, zone 2, not played: 24 bytes at `$C2:3A1A`): its pointer names 3-7's
soft blocks now; the old list stays (small, between other lists). 2026-12-21 also: the stage voices' heads point into the clips'
images (42 KB back, docs/ROM_MAP.md "Stage voices"); the picker's poses may go to `title_fc` / `c2` / `bulk`, the pause menu's
tables to `obj_f7` / `free_c8_sheets` / `bulk` (their banks were full).

Not freed (2026-12-13): SB5's 3-2 resources: theme `$0D`, set 4 archive / palette `$0C` and type 02 / 03 scripts' kind are SB5's 3-3's too
(`$C6:34BA` `2A 0C 27 0C 0A 28 0D`), map `$27` has another `0C 27` in bank `$C6` (`$C6:F51A`) not traced; the mine cart's set 4 archive
`$30`, palette `$2E` and music id 8 are Battle Stage 8's and other stages'. SB5's OAM builder loops (`$C0:146F-$14A2`, `$C0:152E-$168C`,
`$C4:428E-$42EB`) no longer run (`features/oam.py`, `cart_hits`) but sit between live routines, kept.

Not freed (2026-12-13): set 8 archive `$13` / palette `$11` (SB5's fly, type `$11`): its record now names archive `$3F` / palette `$3D`
(3-1's enemies); whether another table or a native caller names them was not traced (20 bytes of colors, SB5's LZ tiles).

Not freed (2026-12-11, before that): SB5's fly tiles (set 8 archive `$13`, type `$11`, 3-1's enemy): the archive entry now names SB6
Unity's Fly (`sb1_enemies.KINDS` "fly"); the old LZ data stays, as type 04's, until bank `$C5`'s archive table is proven
not to name it.

Not freed (2026-12-04): SB5's `FF F3` list 4 (springs on a field's outer ring), left out of 2-7's load script: the zone 3
arena records at `$C7:21A3`, `$C7:2333`, `$C7:249E`, `$C7:2608` name it too.

Not freed (2026-12-03): 2-5's SB5 theme `$0A`, set 4 archive / palette 9: stages `$24` (2-3) and `$26` (2-6) name them too
(`2A 09 27 09 0A 18 0A` / `0A 1A 0A`).

Not freed (2026-12-03): 2-4's BG palette record, set 4 palette `$0A` (`$81:B128`, 164 bytes): `world2._stage24` points the id at a
copy grown to palette 7 (the gate's colors); stage `$27` is the only one seen loading it, but the type 02 scripts' `2A` ops and
`$80:C21C`'s object table were not all traced, so the old record stays.

Not freed, and why (checked 2026-11-16): SB5's intro (mode `$A9`, skipped since the boot logo goes to
mode 2) loads set 3 archives 3-6 / `$57-$5F`, palettes 4-7 / `$32-$3A`, sets 13-14 palettes, set 4
arrangement 1 and set 6 `$EB-$EF`, but the same items are loaded by scripts at `$C6:6Cxx-$C6:6Fxx` and
`$C6:EAxx-$C6:EFxx` (another scene, probably the ending) or through object data that was not traced;
the Hudson logo's palette (set 3 `$2B`, 68 bytes in bank `$81`) and the title characters' palette
(`$3C`) for the same reasons; the stock menu palettes outside mode 3 / the Normal Game picker. Options / Password (2026-11-18, `options.py`), kept because other screens load the same
ids: set 3 archives `$1D`, `$22`, `$26` (the Password characters; a Battle script loads `27 26` too), `$66`,
palettes `$1B`, `$1C`, `$41`, the Password fade palettes (set 13 `$BB-$C3`, ids computed like the
`$C4-$D5` fades of other screens), the Password song's samples (shared with songs 1, 9, `$0C`, `$0E`,
`$14`, `$19`) and the menu SFX. Freed
2026-11-18 (owner's call): SB5's title song and characters, and the character sheets 1-20, which
boss rivals would also show (they will be replaced).
Yellow Louie kick (2026-11-28, `sb1_stages.kick_blocks`): 1-4 / 1-5's kicked soft block uses set 4 archives /
palettes `$F1` / `$F2`; SB5's set 4 archives `$26` / `$29` and palettes `$24` / `$27` stay, the kick table's
entries of stages `$0F`, `$15`, `$16` still name them and stage scripts' `27 n` / `2A n` loads were not traced.
SB6 HUD (2026-11-23, `features/hud.py`): SB5's HUD tiles for the Normal Game (set 3 archive `$4A`) are no
longer loaded by the HUD task, but `$C5:1144` (routine `$C5:1133`) loads `$4A` too, and the head art is cut
from it at build time; SB5's HUD arrangement, score / clock / lives printers (`$C4:2491`, `$C5:06CD`,
`$C5:0BEF`, `$C5:0C86`) still run for Battle and still write their (now hidden) rows in the Normal Game.
World 1's 1-6 (2026-11-19): SB5's arena maps `$8E`, `$90`, `$92` (stages `$67`/`$69`/`$6B`, 30-31 bytes LZ each at `$D0:CBA7`, `$D0:CBE3`, `$D0:CC20`): `$8E`'s list entry now names the 1-6 map, the others are no longer named by a played stage; too small to be worth a free (and `$90`/`$92` would still be read if SB5's own zone stages came back). Theme `$27`, set 4 archive `$1F` and palettes `$1B`/`$1C` stay: SB5's other arenas use them. 1-7's clown (2026-11-19): enemy type 07 now shows an empty picture, but its stock OBJ tiles (set 8 archive 9, LZ at `$CB:1AC7`) are also named by another archive table entry (set 0 entry `$2D`), so they stay; type 07's palette 7 of set 8 is rewritten in place. 1-4's UFO / robot (2026-11-19): set 8 archive `$31` (types `$35`/`$36`, LZ at `$CC:1818`, 1807 bytes) now points at the SB1 sheet, but another archive table (bank `$C5`, entry at `$C5:E4CD`) names the same data, so it stays. 1-4's horned robot (2026-11-21): SB5's tank tiles (set 8 archive 6, LZ at `$CB:0D86-$CB:12E5`) are no longer named by type 04's archive entry, but bank `$C5`'s archive table names them too (`$C5:E379`), so they stay.
`tools/mesen/loads.lua` also logs OBJ sheet pages (`sheet`), sound set and song uploads.

2026-11-29: the character selection plays the save file music over the save file background; its own music
(164 KB), its green palettes and the ROM space for both are free: ~789 KB stayed free in all regions (~701 KB after
the Battle menus' music, 2026-11-29; one whole bank left, `music_fe`; then `stream_ee` 60 KB, `music_ff` 56 KB).

Budget note: streamed audio costs ~6.75 KB per second (12 kHz mono; 16 kHz
~9 KB/s). The title, save file and character selection music (~118 s; the last removed 2026-11-29) took
most of the free ROM: after them ~172 KB stays free in all regions (2026-11-26),
the largest `objmap3` (31 KB, sprite mappings) and `c2` (15 KB, code), so
streaming is for menus only;
in-game music should be converted to sequences for Hudson's driver (or a new
sequenced driver).

2026-11-27, char8 (Big Bomber, +63 KB: 35 KB of strips, ~23 KB of streamed poses, 7 KB of mappings): the ROM is
practically full. To fit it the boot logo's 8 KB of tiles moved from `bulk` to `music_ff`, identical streamed pose
blocks (any character) and identical first-pose strips are stored once (`bombers._stream_blocks`,
`bomber.convert`), the character selection music may also take the leftovers of `c4`, `objmap3` and `c2`
(`title_music.CHAR_REGIONS`, 29 segments) and the stage voices (placed after it) those of `bulk`, `d0`, `c0` and
`e3_tables` (`voice_sfx.REGIONS`). Both are placed last, so a feature that needs those regions still gets them
first, but then the voices / music no longer fit: a new character (char9) or feature needs room made first
(e.g. the character selection music at a lower rate: ~6.75 KB per second at 12 kHz).

2026-11-28: the 7 World 1 song lists store the blocks they share (SB1's samples, SB5's jingles' samples) once
(`sb1_music.song_list`, ROM_MAP "Shared blocks"): 225 KB -> 82 KB. ~177 KB stays free in all regions after the
character selection music (now 9 segments), the largest `objmap3` (30 KB, sprite mappings), `stream_ed` (22 KB),
`obj_f7` (16 KB), `e3_tables`, `stream_ef`, `obj_f1`, `bulk` (7 KB each).
Same day: the character selection music shares the chunks that repeat an earlier bar (`title_music.reuse_chunks`):
220 -> 164 KB. Its recording's 4 phrases differ above ~200 Hz (-13 dB between them), so exact repeats are few; a
note-for-note conversion (basic-pitch transcription on SB1 samples) was tried and rejected by the owner. The title
music the same way: 292 -> 253 KB (its 6 phrases differ more: 13 % shared at 8 x, the owner's choice; 7 % at 4 x).
The save file music too: 263 -> 103 KB (61 % shared at 4 x). ~430 KB stays free in all regions after the three.
Same day: the world map drivers upload only what the map plays (`world_map.sound`, `DRIVERS` keep, measured with
`tools/mesen/qa.lua` `aramuse`: 120 s of each map song + its SFX read nothing else): SB1 43 -> 8.6 KB stored (its
samples read from the World 1 songs' copies), SB2 57 -> 32 KB. ~488 KB stays free in all regions.
Same day: 1-7's clown (`sb1_enemies.clown_bg`, ROM_MAP "1-7's clown"): 40.1 -> 10.4 KB (+0.8 KB of code, which
leaves 25 bytes in `free_d6`). ~517 KB stays free in all regions; `free_c8_sheets` has 11 KB in one piece (its end, `$C8:B800-$C8:FFFF`, is `free_c8_sb3`: 3-1's song samples, `sb1_music.RAW_TAIL`).
2026-11-28, every character's tiles and tables (ROM_MAP "Object sprites", packing): ~636 KB stays free in all regions
(+107 KB). char8: 58.1 -> 41.4 KB (tiles 49.2 -> 35.1, mappings 7.6 -> 5.5, scripts 0.7 -> 0.2, stream table 0.7).

## WRAM

| Address | Owner |
|---|---|
| `$7F:1000-$7F:DFFF` | Unpacked data (`tools/sb6/features/unpack.py`, `asm/unpack.asm`): nothing else writes it on any screen or stage (measured with 4 players on the 22 stages and in a pause: `qa_check.py wram`). A stage: its own block from `$1000` (at most ~37 KB), the HUD's at `$A200-$DFFF`. A screen (title, picker, achievements, map, Boss Rush / difficulty windows) opens its own from `$1000`. Opened only while the screen is black or the stage loads, read from there as it was read from ROM. A new user of this area goes through `unpack.wram` / `stage_put`. |
| `$7F:FC94-$7F:FC9B` | `asm/unpack.asm`: scratch. |
| `$7F:FCE0-$7F:FCF7` | `asm/modes.asm` / `asm/creator.asm`: `+$00` 2 = a stage of the creator is played, `+$0A` its number's 3 digits, `+$14` stage frames without second steps (HARD); the rest free. |
| `$7F:FCA0-$7F:FCDF` | difficulties and Boss Rush (`asm/modes.asm` `!W`, names there): `+$00` `$5AA5` once set up, `+$02` difficulty (0 EASY .. 3 HARDCORE), `+$03` Boss Rush (0 off, 1 its menu, 2 running, 3 its end), `+$04` its difficulty, `+$05` hard bosses, `+$06` New Game's file, `+$07` seats taking part, `+$08` seats that died, `+$09` the run's frames (3 bytes), `+$0D` the run's place, `+$24` 24 bytes: bank of the enemies that take a second step on HARD, `+$3C`, `+$3D` the run's seats / list. |
| `$7F:E000-$7F:E687` (title only) | the animated title's copies used by its opening (`asm/title_anim.asm`). |
| `$019C` | 1 = a menu's Hudson song plays (`asm/title_music.asm` `!mm`): `$010A` = 2 save menu, 3 Battle menus, 4 battle start. |
| `$0100-$010D` | title music stream (active, sequence, pointer, bank, loader kick, frame, SFX toggle `$0107`), SB6 menu SFX (`$0108` samples in ARAM, `$0109` SB6 definitions active), `$010A` track (streamed 0 intro, 1 title; Hudson's 2 save menu, 3 Battle menus, 4 battle start), `$010B` segment offset (word), `$010D` track to start once the last SFX has ended (1-3, 0 = none; cleared when the title's intro starts the stream itself: started twice it hung the loader). Bottom of the stack page: in a 12 000-frame run (intro, title, menus, Zone 1) the stack never went below `$01B3`. The recomp's co-op mod also treats this area as free (`$011E`); keep new variables after `$0110`. |
| `$0110-$015D` | co-op (`asm/coop.asm`): `$0110` 6x4 distance arrays, `$0128` mount offset, `$0129` player count, `$012A` roster (word), `$012C` participant mask, `$012D` actor base, `$012E` co-op stage flag, `$012F` spawn check, `$0130-$0143` P3/P4 fields saved while benched, `$0144` benched seats (bit = 1 << seat), `$0145-$014E` scratch, `$014F-$0152` OBJ palette arbitration scratch, `$0153` highest static OBJ page, `$0154` co-op stage frame timer, `$0155` boss stage flag (word), `$0157` bench scratch (word), `$0159-$015A` P3/P4 spawn anchor x, `$015B-$015C` anchor y, `$015D` SB5's forced one-player session (stock rules, `!solo`). Set by the boot hook after the reset clear. |
| `$7F:FE00-$7F:FE66` | streamed bomber poses (`asm/bombers.asm`): `+$00` mapping in each seat's page, `+$06` pending DMA per slot (2 * seat + half, `$A5`), `+$10` `$073F` set per seat, `+$1A` table entry per slot, `+$2E` VRAM per slot, `+$42` `$5AA5` once cleared (from the title, `pick_tick`), `+$44-$57` scratch, `+$58` stock `$073F` per seat (restored when another animation's pose follows), `+$62` animation of each seat's streamed pose. Ignored by the NMI until cleared. |
| `$7F:FE80-$7F:FEB2` | co-op OBJ pages (`asm/coop.asm`): `+$00` object whose strip `c5_record` saw sent to each of the 16 pages (`$FF` none; reset by SB5's page setup `$C5:6A14`), `+$10` its sheet, `+$20` its row, `+$30` `$A5` while an in-place strip waits for the NMI (`c5_urgent`), `+$31` its page * 2, `+$32` its queue entry. |
| `$7F:FF00-$7F:FF7F` | character selection (`asm/picker.asm`): `+$00` picker running, `+$01` choices valid, `+$02` choice of 5 seats, `+$08` color of 5 seats (also the color under each seat's cursor while choosing), `+$10` saved `$1032-$104F`, `+$30` saved `$1D20-$1D3F`, `+$58-$5B` scratch, `+$60` word scratch, `+$69` CGRAM shadow changed (sent when the VRAM queue is empty), `+$6A` fade the file list in (back from the picker). `$7F:E000-$7F:FFFF` was never written in a 12 000-frame run (title, menus, picker, Zone 1); flags are compared with exact values and cleared on the title, so they do not depend on the reset contents. |
| `$7F:FC00-$7F:FC7F` | SB6 character selection screen (`asm/picker.asm`, names `!st`...): `+$00` state (0 waiting for SB5's setup, 1 loading, 2 choosing, 3 all chosen, 4 leaving), `+$01` next VRAM job, `+$03` seat choosing, `+$04`/`+$05`/`+$06` cell with its cursor face / next / swap pending, `+$07`/`+$08` hover palettes' character / color, `+$09` cursor timer, `+$0A` exit wait, `+$0B` cursor tint, `+$10`-`+$47` per seat (4 bytes each: confirmed, cursor cell, chosen character, chosen color, row animation, its character, step, frames left, pose wanted, pose in VRAM, VRAM half, OBJ palette id, dimmed, victory held), `+$50-$60` OAM builder / scratch of the main loop, `+$48-$4B` palette table entry of the per-seat palette ids `$FC`+seat (`palid`, read in game by `pal_lookup`: kept after the picker), `+$70-$75` NMI scratch, `+$76` NMI count, `+$77` count at the last tick, `+$78` row steps left, `+$79` the picture may show. Cleared by the open op. |
| `$7F:FD00-$7F:FD43` | animated title (`asm/title_anim.asm`): `+$00` `$5AA5` once started, `+$02` state (0 off, 1 loading, 2 waiting for the fade-in, 3 intro, 4 idle), `+$03` intro seen, `+$04` logo landed, `+$05` main screen layers, `+$06` list/frame offset, `+$08` loading the finished scene, `+$0A`/`+$0C` BG1/BG2 V scroll, `+$0E` pad held, `+$0F`-`+$15` idle counters and RNG, `+$16`-`+$1D` the two alternate-pose areas, `+$1E` 7 character timers, `+$26`-`+$2D` scratch, `+$2E`-`+$39` menu cursor (frames without input, animation 0 rest / 1-4 look around / 5 confirming / 6 confirmed, its frame and face, pose and sprite frame in VRAM, refresh counter, scratch, `$1034` minus the cursor's Y at rest, menu `$1036` when the confirmation began, `+$39` unused), `+$3A` cursor visible last frame, `+$3B` forced resend, `+$3C` `FF 1A FC` frame wait, `+$3D` a pose in several steps holds both areas, `+$3E` the game accepted a title item (`FF 1A FD`), `+$40` 2 words: each area's pending step record; `+$1C`-`+$1D` unused). Only read after the signature matches. |
| `$7F:FD80-$7F:FDBF` | achievements (`asm/achievements.asm`): `+$00` `$5AA5` once read from battery RAM (the first frame), `+$02` flags (word, bit n = entry n; the picker locks a character on them), `+$04` konami step, `+$05` toast state (0 off, 1 loading, 2 in, 3 shown, 4 out), `+$06` its frames (word), `+$08` toasts waiting (word), `+$0A` toast entry, `+$0B` NMI job list running, `+$0C` current job / `+$0E` its bytes sent (words), `+$10` bit 0: the toast's OBJ palettes for CGRAM, `+$11` RESET SAVE box up (the title's cursor hidden), `+$12-$16` `$0313-$0317` saved while the box dims the title, `+$17` toast Y offset, `+$1A` scratch (word), `+$1C` counter, `+$1D` color math saved, `+$1E` NMI count at the last tick, `+$1F` frames to step, `+$20` the scene (mode `$0B`) is set up, `+$21` frames to its next background picture, `+$22` BG2SC shown, `+$23` / `+$24` the cursor's timer / step, `+$25` scene state (0 locked, 1 all obtained), `+$26` the scene fading out (sprites hidden); `+$27-$2F` and `+$3B-$3F` free (cleared with the rest at boot; `+$30-$3A` = World 3's, rows below). |
| `$7F:FDB0` | World 3 (`asm/world3.asm` `!W3FLAG`): `$A5` = 2-7 just ended (`w3_enter`), world1's `stage_last` then makes 3-1 the map's stage (`$1046`) so the map opens on the World 3 Hall, and clears it. |
| `$7F:FDB1-$7F:FDB3` | 3-1 (`asm/w3stage.asm`): step of the Bubble Chip's opening, its CoreMechanisms gone (bit per core), frames since the opening began. Set by `FF 1A F6 0E`. |
| `$7F:FDBB-$7F:FDBF` | 3-1 (`asm/w3stage.asm`): `!RT` 0, `$FF` once its roof is drawn, `!RQ` scratch (word), `!DT` each core's death puff frames (core 0 / core 1, 0 = none). |
| `$7F:FDF0-$7F:FDF9` | 3-1's Bubble Chip bob (`asm/w3stage.asm` `bobtick`): picture wanted (height + 2, `$80` = without the bubble, `$FF` none yet), next column to send, frame in its 96-frame cycle, scratch, scratch words (2); `$FDF8` the crash's tile copy count (word: `qent`; at `$FDBA` it overwrote `!RT`). |
| `$7F:FDEE`, `$7F:FDFA-$7F:FDFE` | 3-1's rain (`asm/w3stage.asm` `w3s_rain`): state (0 off, 1 its tiles to send, 2 on, 3 paused: round the menu's panel), frame x 10 (word), end of the frame's ripples (word, scratch). VRAM `$5D00-$5E7F` (BG3 tiles `$1A0-$1CF`); the wakes' `$3400-$35FF` (BG1 tiles `$340` on) in 3-1. |
| `$7F:E100-$7F:E2BF` (3-1 only) | 3-1's players in the water (`asm/w3water.asm`), in 1-7's / 2-7's clown block: state (`$E100-$E15F`: on, windows ours, table, seats' cells, the water's frame `$E107`, sorted lines, wake slots), each body's last line + 1 and scratch (`$E180-$E190`), 2 HDMA 6 tables (`$E400`, `$E460`: to `$E4BF`), the wakes' map words (`$E200`, 192 bytes). |
| `$7F:E107-$7F:E11E` (3-2 only) | 3-2 (`asm/w3stage.asm`, the same clown block): lava picture `$E108`, the heat's frames in a step `$E109` and HDMA table (word) `$E10A`, the flame leaps `$E110-$E116` (frames to the next (word), which and its way, its frame + 1, scratch (word), the object that keeps their tiles + 1), the cart's last rolling sound `$E11D`. HDMA channels 3 / 4 while 3-2 runs. The other `$7F:FDB1-$7F:FDFE` rows of 3-1 are 3-2's too (one of them runs at a time). |
| `$7F:E0E6-$7F:E0E7`, `$7F:E100-$7F:E201`, `$7F:E400-$7F:E5AF`, `$7F:EB00-$7F:EBBF`, `$7F:EE00-$7F:EEBB` (3-8 only, `asm/venus.asm`, venus38) | The Freezer Venus in 1-7's clown block: hard entry, queen; her state, projectiles and seats (`!v`), the light's HDMA table at `$E200`; the tiles each BG2 buffer holds; the crown's path and the frozen seats' colors; the snow. |
| `$7F:E0FC` (2-7, 3-8) | `!SROTV`: the OAM entry OBJ priority starts at (`sun_nmi`). |
| `$7F:E400-$7F:E4CF` (3-3) | Soft block history for ocean bubbles. Timer, coordinates and first scan flag at E1B0-E1B3. Fish share the 3-6 page loader at E1C2-E1CB. |
| `$7F:E140-$7F:E1CB` (3-3 .. 3-6 only) | `asm/w3gim.asm` (cleared by `gim_start`): the water pushers `$E140-$E155`, the stage-local enemies' arrays `$E160-$E1AF` (asm/w3en.asm), the weather `$E1B0-$E1C1` (3-4 / 3-5: `!XS` chunk, `!XR`, `!XH` / `!XV` scrolls, `!XT` its HDMA 3 table), 3-5's igloo roofs `$E1C2-$E1CB` (`!IGS`..`!IGE`) = 3-6's electricity there (`!ELS` state, pair, OBJ page, pairs sent, frames (word), scratch). BG3 map rows 28-55 = the weather's (3-4 / 3-5), OAM entries 124-127 = the igloo roof / the lightning (124-126). |
| ARAM `$3600-$3DFF` (3-3, 3-6), `$3780-$3DFF` (3-5); VRAM words `$2000-$2FFF` (3-3 .. 3-6); CGRAM 112-127 (3-3 .. 3-6) | (stages36) Unity's stage sounds, SFX `$61` / `$62` (`sb1_music.WORLD3_SFX`, checked against the song's blocks); the roof archive's tiles `$200-$2FF`; BG palette 7 = a 4th field palette (`sb1_stages` `fit`). |
| `$7F:E500-$7F:E6FF` (3-3 .. 3-6 only) | stage35: the room enemies' states, streamed poses and the 8 shots (`asm/w3defs.asm`; 1-7's / 2-7's clown block's end). `$E1AE`: 1 once the shots are cleared. |
| `$7F:E120-$7F:E13F` (3-2 only) | The Grein's copies (`asm/w24.asm`): on `$E120`, how many `$E121`, frame `$E122`, its actor, OBJ page, upload `$E123-$E125`, scratch `$E126-$E12B`, their cells `$E130` (8), first frames `$E138` (8). |
| `$7F:FDEF` | World 3 (`world3.PEND`): `$80` + part = the World 3 stage played was not cleared when it started (`w3s_start`): its exit's celebration, the Hall's reveal of that part (`chip_start` clears it). |
| `$7F:E000-$7F:E02F`, `$7F:E200-$7F:E3FF` (World 3's stages only) | (`$E012-$E016`: the centre's x, 128 - x, the body's lines to skip: 3-2's chip is not in the middle) 1-7's / 2-7's clown block, never used on World 3's stages: the celebration (`asm/w3celeb.asm`): `+$00` on, mode, frames, centre y, OBJ page, saved `$0308` / `$0313-$0317`, HDMA buffer written next, stage, scratch (word), step, `+$10` scratch (word); `$7F:E200` / `$7F:E300` its two HDMA 7 tables. The Hall's chip (`asm/w3hall.asm`): `+$20` parts shown, cleared, revealed (`$80` + part), its frames (word), `+$25-$2C` `chipdraw` scratch, `+$2E-$2F` held direction and repeat timer. |
| `$7F:FDB4-$7F:FDB9` | 3-1's Bubble Chip crash (`asm/w3stage.asm`): on, its OBJ page (`$1D00` index), its frames (word), scratch (word: VRAM word / tile name bit). Off at the stage start. |
| `$7F:FD50-$7F:FD7A` | the world map's ZONE3 (`asm/world_map.asm` `!Z3`): 6 float counters, 6 float offsets, 6 sequence steps, 6 frames to the next step, planets whose frame the NMI sends (bits), scroll step, passing star (on, y, x word, tile, frames to the next word), colors set, scratch (word), NMI scratch (planet, row bytes word, sequence entry word); `+$2A` its sprites in the OAM. Cleared by `wmap_op` (except `+$2A`). |
| `$7F:FDC4-$7F:FDE0` | World 3 (`asm/world3.asm` `w3_reset`, `!KEEP`): the seats' items (fire `$17CA`, bombs `$4EBD`, speed `$15D2` / `$15EA`, abilities `$4ED5` / `$167A`, hearts `$1662`: 4 bytes each) and the lives `$1D23`, kept around SB5's player reset `$C4:286F` when the world map is entered from a stage (`$631A` = 1). |
| `$7F:FDE1-$7F:FDE2` | 3-1 (`asm/w3stage.asm` `pbase`): the cores' death puff's tile offset (word: sheet `$23`'s tile base - `$E0`; `$C0` on 3-1). |
| `$7F:FDE3` | Animated stage tiles (`asm/stage_anim.asm` `!SRCB`): the bank of the row being sent (`mvnb`). |
| `$7F:FDE4-$7F:FDED` | the World 3 Hall stage (`asm/w3hall.asm`): state (0 waiting for the map, 1 choosing, 2 walking, 3 leaving), chosen portal, frames, seats gone into the portal (bits), `!FOCUS` (the stage chosen: set by the map's START `w3_play` and a World 3 stage's end `w3_exit`), the portal's cell, 2 scratch, frames before the beams are drawn, cursor index (8 for EXIT, `$FF` none). |
| `$7F:EF00-$7F:EF40` | Animated stage tiles (`asm/stage_anim.asm` `!RT`): the stage's rows of the animation table (up to 4 x 16 bytes, then `$FF`), copied by `anim_start` (the table is past 256 bytes). |
| `$7F:FDC0-$7F:FDC3` | the stream driver's aux sample (`asm/title_music.asm` `lifeup`, `AUX_WRAM`): chunks still to send, command 30 sent, offset in the sample (word). Cleared by `start_stream` / `release`. |
| `$0188-$018C`, `$0196` | in-game SFX (`asm/game_sfx.asm`): `$0188` R in ARAM, `$0189` restore state, `$018A` restore wait, `$018B` song last uploaded, `$018C` command waiting for the next main-loop pass (cornered / enemy hit). `$0196`: a death sound waiting for R to come back (main-loop passes left, 0 = none). Zero after reset (0 = song 0, whose samples cover R). |
| `$019A-$019B` | menu stream SFX (`asm/title_music.asm`): `$019A` NMI frame count (`$68`) when the last SFX sent to the stream driver ends, `$019B` 1 while it may still play (`release` waits for it; cleared by the main-loop hook once it ended). |
| `$0197-$0199` | Normal Game menu flow (`tools/sb6/features/picker.py` `flow`, `asm/picker.asm`): `$0197` the character selection comes first (1, set by the players count confirm in `coop.py`; 2 = again from the save files, the cursors start on the last choices; cleared once it ran), `$0198` the save files came after the picker (B there goes back to it), `$0199` the picker was left with B (the title opens its players menu, `s_wait` in `asm/title_anim.asm`). |
| `$018D-$0195` | world map music (`asm/title_music.asm`): `$018D` foreign driver running (0 Hudson's, 1 SB1's, 2 SB2's, 3 the accept SFX player, the SPC waiting in the IPL ROM), `$018E` the map's driver (set by `map_music`), `$018F` last port-0 command sent to it, `$0191` last port-1 command, `$0192` scratch (also `asm/world_map.asm`), `$0193` the map music was requested and plays, `$0194` the upload's current part's source bank, `$0195` upload sequence; `$0190` map animation 0 off / 1-2 sea / 3-4 stars (`asm/world_map.asm`). Zero after reset. |
| `$7F:E000-$7F:E5FD` | 1-7's clown boss (`asm/sb1_enemies.asm` `clown`, `!CB`): `+$00` phase, `+$01` frames left (word), `+$03` SB1 state, `+$04` animation entry (word), `+$06` its frames, `+$07` picture wanted, `+$08` hits left, `+$0A`/`+$0C` center x / y (pixel . 1/256), `+$0E`/`+$10` speeds, `+$12` BG2 buffer shown, `+$13` picture in each buffer, `+$15` buffer being sent, `+$16` queue pointer after it, `+$18` red colors on, `+$19` players held (`$A5`, read by world1's `intro_pads`), `+$1A` BG2 on, `+$1B` (unused now), `+$1C` body's OBJ tile base, `+$1E` its palette slot, `+$1F` `$A5` while `clown_oam` draws, `+$20-$2D` scratch, seats to kill, touch box, explosion timer, body actor, `+$2E` white blink, `+$2F` picture shown, `+$30-$37` queue scratch, `+$38` (unused now: `hold_up` compares the animation shown), `+$39-$3B` darkness level / wanted / on, `+$3C` invulnerable frames left after a hit (`inv_tick`), `+$3D` 1 = hit while running (the stun shows picture D), `+$40-$87` 8 shots (x, y, speeds, animation), `+$88-$9B` 4 explosions (x, y, age), `+$A0-$B0` OAM scratch, `+$B2-$B7` saved `$0308`, `$0313-$0317`; `$7F:E100-$7F:E1FF` OBJ palettes before the dark, `$7F:E200-$7F:E3FF` HDMA table (window 1), `$7F:E400-$7F:E4FF` OBJ palettes as dimmed, `$7F:E500-$7F:E5FD` `loadpic`: the picture's left half's map words (240 bytes) and its counters / pointers. Cleared by `clown_start` (`FF 1A F6 05`); `clown_oam` acts only in stage `$68` with `+$1F` = `$A5`. 2-7's Sun Mask (`sun_*`, same block, `sun_start` from `FF 1A F6 0B`, stage `$6A`): `+$3E` kind (1 = the sun), `+$B8` frames to its next wink / kiss (word), `+$BA` 1 = a kiss next, `+$BB` frames its wink / kiss face stays, `+$BC` angry frames left (word), `+$BE` its eyes' direction, `+$BF` 1 = hurt eyes, `+$C0`/`+$C2` the heart's x / y (words), `+$C4` 0 none / 1 flying / 2-17 breaking, `+$C6` its life (word), `+$C8` angry animation frames, `+$CA` frames since `sun_start` (word), `+$CC-$CF` its end: the Magnet Bomber's death step, frames left, picture, on, `+$D0` 1 = HDMA 7 window over BG2 while it comes down, `+$D1-$D2` saved `$0306` / `$0311`, 3-8's Freezer Venus (kind 2, `v_*`): `+$E0` its state (0 flying, 1 casting, 2 after its attack), `+$E3` attacks so far, `+$E8`/`+$EA` where it flies (words), `+$F7` the flames' half side (0 = `$20`), `+$F8` its pictures' data (word), `+$FA` their bank, `+$FB` the flames' y offset; `+$E0-$F0` angry (`angry`): state, its frames (word), the chase's way (word), frames to the next aim, the angle wanted, the target seat, the circle's center x / y (words), how far round (word), its start angle, the distance, scratch, `+$F1` frames its intro's
blink (closed face) was on the screen, `+$F2` frames to its next look for bombs it touches, `+$F3` NMIs left with OBJ
priority rotation (`sun_nmi`), `+$F4` 1 = `sun_nmi` applies `+$F5` (BG2SC `$0369`: its face's buffer) and `+$F6` (BG2 on
/ off in `$030F`) after the next OAM DMA; `$7F:E200` (1-7's window table) is its descent's HDMA 7 table. |
| `$7F:FB00-$7F:FB03` | world map animation (`asm/world_map.asm`): sea frames left, sea frame, ship light frame, star half-line. |
| `$7F:FB40-$7F:FBAF` | SB6 stage HUD (`asm/hud.asm`): `+$00` `$A5` = SB6 HUD shown (cleared by every stage's HUD task, `hud_begin`; the stage IRQ, `hud_tick` and `time_gate` test it), `+$01` lives shown, `+$02` seat checked last, `+$03` seat, `+$04` its record (11 bytes: in the game, fire, speed, bombs, bomb type icon, 6 power-up icons), `+$0F` scratch, `+$10` the 4 records shown (`$FF` = draw again), `+$3C-$51` queue / copy scratch, `+$52` rows to queue (after the load / a pause), `+$53` each seat's head tile palettes, `+$57` queue source in bank `$7F`, `+$58-$69` head drawing scratch, `+$6A` each seat's BG3 block state drawn (redrawn only when it changes), `+$6E` parts of the rows left to queue (one per check: field rows, BG2, BG1, BG3), `+$6F` after a pause: `$A5` its rows next (field rows + BG3 in one check; BG2 / BG1 are not written by the pause), `$5A` then the four seats in one check. `$7F:EC00-$7F:EDFF`: the 4 seats' heads drawn at the stage load (128 bytes each, `build_heads`). VRAM while it is on (Normal Game stages): BG2 tiles `$D0-$F9` (SB5's HUD tiles, archive `$4A`, not loaded then; BG1 uses them too), BG2 map rows 28-31 of the lower screen (`$3F80-$3FFF`, cleared by SB5 at the stage load), BG1 map rows 24-27 of the same screen (`$3F00-$3F7F`, zero in every stage; BG1SC `$3C` in the HUD lines), BG3 tiles `$42-$7F` (`$5210-$53FF`: from `$59` zero in every World 1 stage; `$42-$58` are SB5's HUD tiles, archive `$4C`, only shown by its hidden HUD rows 63, 0-1), BG3 map rows 56-59 (`$4700-$477F`, SB5 fills rows 32-62 with blanks) and the field's BG3 rows 2-4 (`$4040-$409F`, blank in every World 1 stage: the panel's last lines and the lives tab). CGRAM 25-28 (items palette entries 9-12, `items.FIXED`): the heart's dark red, red, white (BG3 palette 6 = the heart) and the HUD's blue (palette 1 entry 12). CGRAM 15 (SB5's pink `$3DBF`, BG3 palette 3: unused by the Normal Game's BG3, the pause menu uses palettes 0 / 1 / 6) = the HUD's purple `hud.PURPLE` in Normal Game stages (`purple` in `asm/hud.asm` writes it to the CGRAM copy `$7E:2910` and sets `$0351`; Battle keeps the pink). |
| `$7F:FB04` | 2-6's start (`asm/world2.asm` `w26_intro`, `!W26`): 0 from the stage load (`asm/game_sfx.asm` `vs_reset`), 1 at the start jingle's request (`vs_ask`, any stage), then + 1 a frame on 2-6 up to `START6_MUSIC + START6_HOLD`, then `$FF`. |
| `$7F:FB05-$7F:FB0C` | 2-6's end (`asm/world2.asm` `w26_*`): `!ESC` (0, 1 hit, 2 gate opening, 3 walking, 4 at the gate, 5 gone; 0 at the start jingle and each song upload), frames in the state (word), the boss's pad while it walks, `w26_bfs` queue head / tail / cell / distance. |
| `$7F:EB00-$7F:EBFF`, `$7F:EE00-$7F:EEFF` | 2-6's end (`asm/world2.asm` `w26_bfs`): walking cells from the gate cell per cell, the breadth-first queue (only while the Magnet Bomber flees). |
| `$7F:FB10-$7F:FB13` | World 1 exit door (`asm/world1.asm`): door x (0 = not chosen), y (1-1 to 1-5: the middle cell (7, 6)), scratch (count, index). Reset by the stage's `FF 1A F6 03`. |
| `$7F:FB14-$7F:FB17` | World 1 portal (`asm/world1.asm` portal_task): `$FB14` = 1 while it makes the portal (`w1_kind` at `$C2:26AF` reads our kind), 2 while it asks for its sound (group 2 `$33`, which `asm/game_sfx.asm` mutes as a dead enemy's score), 0 from the stage start, `$FB15-$FB17` the door root (`$037C-$037E` at the clear op). |
| `$7F:F100-$7F:F6DF` | stage pause menu (`asm/pause.asm`): `$F100-$F5FF` BG3 tiles `$100+` saved while the menu's glyphs are in VRAM (416 bytes used), `$F600` `$5A` once a pause was opened, `+$01` state (0 none / Battle, 1 menu, 2 leaving the stage), `+$02` menu, `+$03` line, `+$04` text rows wanted, `+$06` glyphs in VRAM, `+$07` panel set by us, `+$08` CGRAM color 0 blacked (`+$09` word: its color), `+$0D`/`+$0E` new actions / directions, `+$0F` NMI scratch, `+$11` saved `$0AEA`, `+$20-$31` saved `$0306-$0317`, `+$40-$6F` STAGE label cells (top / bottom words), `+$70` cells, `+$71` first column, `+$72-$74` digits, `+$80-$DF` STAGE rows sent by the NMI. Set by `pm_open` at every pause; the NMI acts only after the signature. VRAM: BG3 tiles `$100-$119` (`$5800-$58CF`, glyphs + frame) only while the menu is up (their contents are put back); HDMA channel 7 (panel window) while the menu is up. |
| `$7F:F76F` | 1 while SB5's `$C3:4B7B` runs for an SB1 enemy or SB5's walker (`asm/sb1_enemies.asm` `sb1w`, `asm/coop.asm` `c3_walk`): `c3_near` skips the distances of far seats. |
| `$7F:F7CC-$7F:F7FF` | Start shield (`asm/coop.asm` `shield`, stage start only): `$F7CC-$F7CF` scratch (queue head, length, cell, direction), `$F7D0` pocket queue (24 cells), `$F7E8` its distances. |
| `$7F:1000-$7F:1DFF`, `$7F:3000-$7F:34CF` (arenas, made rooms) | `asm/arena.asm`: the opened theme / layouts, then `!G` = `$7F:3000` mechanisms: `+$00-$1F` state, `+$20` colors, `+$40` / `+$90` listed cells and their fire, `+$E0-$FF` `!GM` machines / tractors / snow / ropes (`+$F8` rails), `$3200` the boiler's fuse / the mine cart's ride, `$3240` magnets' cells, `$3300-$33FF` mushrooms, a byte a cell, `$3400-$34CF` `asm/arena2.asm`: what falls, the sprites' object, ice, portals, shocks, springs, `$34D0-$3524` the creator's passages. |
| `$7F:EF80-$7F:EF8F` | The arenas (`asm/arena.asm` `!AR`): stage, layout, mode, made room, song. |
| `$7F:EF90-$7F:EFEF` | Battle menus (`asm/battle_menu.asm`): `$EF90` screen state, `$EFB0-$EFD8` the choices (`$B6` first), `$EFE0` scratch, `$EFEB` the key of the song in ARAM (`asm/title_music.asm` `sb1m_song`). |
| `$7F:F000` | `$C5` while the stage creator is on (`asm/modes.asm`); `$F002-$F00F` a Battle round's start (`asm/battle_round.asm`), `$F010-$F015` REVENGE's carts (`asm/battle_cart.asm`; 3-7 / 3-8 use the same bytes), `$F0A0-$F0E9` the attract demo (`asm/demo.asm`); `$F001`, `$F0EA-$F0FF` free. |
| `$7F:F010-$7F:F09F` | 3-7 / 3-8 in the Hall (`asm/w3fight.asm`, names there): `$F01C` the held picture (0 off, 1 asked, 3-9 sprites put aside, `$80` held), `$F010-$F01B` scratch, `$F020` their start (0 none, 1 loading, 2 on), `$F022` its pass, `$F030` OBJ palette 3 kept, `$F050` the blocks' `$1052`. `$7F:1000-$2BFF` for ~6 frames at the end of the Hall: the OAM and tiles put aside. |
| `$7F:F770-$7F:F7CB` | SB1 enemies (`asm/sb1_enemies.asm`): `$F770` speed per actor (SB1 `$19`: 0-2), `$F788` horned robot's frames seeing a player per actor (SB1 `$30`), `$F7A0-$F7A4` scratch (|dx|, |dy|, signs, seat), `$F7AE` `$0069` when the enemy list was built, `$F7AF` `$A5` = built, `$F7B0-$F7C8` enemy actors of this main loop pass (`$FF`-terminated). Cleared with `$7F:F700+` by World 1's stage start op. |
| `$7F:F700-$7F:F76E` | SB1 2-1's enemies in 1-2 (`asm/sb1_enemies.asm` `sb1w`): per actor (24 bytes each, from `+$00`): set up (`$A5`), SB1 direction, SB1 `$21` timer, direction of the animation shown; `+$60-$6E` scratch (kind, mask, saved position, direction tried, nearest seat and distance, word, own x / y / actor). Cleared with the chameleons' by World 1's stage start op (`asm/world1.asm`). |
| `$7F:F800-$7F:FAFF` | SB1 chameleons (`asm/chameleon.asm`): per actor (24 bytes each, from `+$000`): set up, phase, frames left, seat, own tile base low / high, own slot, changing into, FLICK entry, its frames, VRAM half, pose entry low / high, pose frames, facing, character; per VRAM half (words from `+$1A0`): owner, DMA pending, source, bank, columns, entry loaded; `+$200` DMAs queued this frame, `+$201` `$5A` halves set up, `+$202-$20E` scratch (`+$20D` the NMI's). Cleared by World 1's stage start op (`asm/world1.asm`); read by the NMI only in 1-3 after the signature. |
| `$7F:FB20-$7F:FB28` | World 1's 1-6 (`asm/world1.asm`): each seat's start x (`$FB20+seat`) and y (`$FB24+seat`), kept at the first rival's intro (a seat out of the stage then: its spawn cell `$4E8D`/`$4EA5` x 16; spawn_reset puts them back before the Golden Bomber); `$FB28` frames / 256 since the Golden Bomber died (with `$FBFC`). |
| `$7F:FBD0-$7F:FBD3` | World 1's 1-6 stands blink (`asm/world1.asm` stand_task): phase, frames left, cycle, brightness. Set by `FF 1A F6 04`. |
| `$7F:FBD4-$7F:FBD6` | World 1's 1-6 rival intro (`asm/world1.asm` intro_task, intro_pads): phase (0 hold, 1 walking, 2 done), frames left once moving, the stage. Set by `FF 1A F6 07`. |
| `$7F:FB2C-$7F:FB3F` | Magnet bomb (`asm/magnet.asm`): a byte per bomb slot (0 normal, `$80` + frames before it looks for enemies again); cleared by both bomb allocators. |
| `$7F:E000-$7F:E05F` (mode 7 only) | the credits (`asm/credits.asm`, in the clown block, free outside the stages): `+$00` `$5AA5` = on, `+$02` BG3 V scroll (word), `+$04` frames to the next px, `+$06` next row (word), `+$08` 1 = a row waits for the NMI, `+$0A` its VRAM address, `+$0C` frames held (word), `+$0E` the NMI count at the last tick, `+$20-$5F` the row (64 bytes), `+$60-$62` scratch. |
| `$7F:E800-$7F:E9F8` | Louie abilities (`asm/louie_abilities.asm`): `+$00` frames each actor (24) stays frozen by `la_frozen`, `+$18` push frames left, `+$30` push direction (actors 0-4: an opponent bomber pushed by the Black dash, `bomber_push`), `+$48` each seat's (5) Black dash frames, `+$4D` dash cooldown, `+$52` dash direction, `+$57` impact hold, `+$5C` invincible frames after the dash, `+$61` `$15A2` bit 2 set by us, `+$66` afterimage frames left, `+$6B` positions in the history, `+$70` history index, `+$75` something to draw (read by `la_oam`), `+$80` 5 x 16 words of x, `+$120` 5 x 16 words of y (the last frames' positions), `+$1C0` a byte per bomb slot (20): rolls in a Yellow Louie train (cleared by both bomb allocators, `mg_alloc`), `+$1E0-$1F7` scratch, `+$1F8` the next egg's Louie in the egg test stage (`la_hatch`). Cleared during the first 2 frames of every co-op stage (`$0154` < 2). `$7F:E000-$7F:FFFF` was never written by SB5 (see `$7F:FF00` above). |
| `$7F:FBC0-$7F:FBCF` | Animated stage tiles (`asm/stage_anim.asm`): frame counter (`$FBC0+n`) and picture (`$FBC8+n`) of the stage's animation n (up to 8; 1-6's crowd has 3). |
| `$7F:FBDA-$7F:FBE7` | Animated stage tiles (`asm/stage_anim.asm`, 1-4's bumpers, 1-5's lights, 1-6's crowd, 1-7's electric fence): scratch (source, VRAM address, bytes left, entry size), the stage's first table row, `$FBE3` flame tile bytes sent (word), `$FBE5`/`$FBE6` row / animation being run, `$FBE7` frames before the flame tiles are sent (1-6's duels only: there SB5 writes tiles `$010-$01F` itself ~25 frames after the stage script; 0 elsewhere). |
| `$7F:FBFC` | World 1's 1-6: frames since the rival's object went away (next_rival), then since the stage end after the Golden (exit_task). |
| `$7F:FBFD-$7F:FBFE` | World 1's 1-6: the duel being fought (its old stage id `$67`/`$69`/`$6B`; all three are played in stage `$67`), 1 while next_rival makes the rival (`asm/world1.asm`). |
| `$7F:FBFB` | World 1's 1-6: seats whose start pose was turned up (`asm/world1.asm` face_up_start), bit per seat. Set by `FF 1A F6 07`. |
| `$7F:FBD7-$7F:FBD9` | World 1's 1-6 items (`asm/world1.asm` item_task): the stage, frames before the next item (word). Set by `FF 1A F6 07`. |
| `$7F:FBB0-$7F:FBB2` | SB6 stage voices (`asm/game_sfx.asm`): `vs_delay` main-loop passes before "start" is asked for (set to `voice_sfx.START_DELAY` by the start jingle's request, cleared by `vs_reset`; 0 = none), `vs_bok` 1 = the cornered sound's part B is in ARAM (a stage whose ring is B's ARAM: 0 from the load / a voice's switch to the end of B's reload; the cornered sound is not sent meanwhile), `vs_lat` frames after a voice's SFX command not counted as played (Hudson keys on later). |
| `$7F:FBB3-$7F:FBB4` | SB6 stage voices (`asm/game_sfx.asm`): `vs_key` stage byte of the record in use (a stage, or `voice_sfx.END_KEY` `$FE` = the boss stages' end), `vs_song` the `gs_song` it was found for (its entries are sent again only after uploads while that song is loaded). |
| `$7F:FC92-$7F:FC93` | The last group 2 sound asked for (`asm/game_sfx.asm` `!DUP`): its id, `$0069` then (the same again in that frame is not sent). |
| `$7F:FC80-$7F:FC91` | SB6 stage voices (`asm/game_sfx.asm` `vs_edge`): a ring's last two blocks with END + LOOP set, sent from here (the clips are stored as they are). |
| `$7F:FBE8-$7F:FBF9` | SB6 stage voices (`asm/game_sfx.asm` `vs_*`, `features/voice_sfx.py`): `+$00` `$A5` = the stage was loaded with its voices (set by `vs_reset` at every song upload, else 0), `+$01` its `VOICE_TAB` record (offset / 2), `+$02` clip in the ring (0 start, 1-3 good, 4 the cornered sound's part B, `$FF` none), `+$03` its blocks sent (word), `+$05` ring block the next one goes to (word), `+$07` 1 playing / 2 nothing to do, `+$08` NMI count at the last pass, `+$09` blocks played x 256 (3 bytes), `+$0C` clip asked for (`$FF` none), `+$0D` passes it may wait, `+$0E` / `+$10` scratch words (blocks the ring may / must hold). Only read while `+$00` = `$A5`. |
| `$7F:EA7F` | 3-1's Frog (`asm/w24.asm` `sb6_toad`): its actor, for its shadow (`toad_oam`). |
| `$7F:EAA4-$7F:EAA7` | 2-5's light (`asm/world2.asm`): `!LIGHT` (0 dark, 1 lit; read by asm/w24.asm), a flame on the switch last frame, lit palettes kept, scratch of `w2_gate`'s 2-5 path. |
| `$7F:EAA8-$7F:EAA9` | 2-5's enemies (`asm/w24.asm` `sb6_pika` / `sb6_kura`): scratch (energized, the kind's first animation). |
| `$7F:EAB0-$7F:EAB5` | 2-5's darkness (`asm/world2.asm` `w25_dark` / `w25_lit`): saved `$0308`, `$0313-$0317`. |
| `$7F:EA00-$7F:EA65` | 2-4's hidden enemies (`asm/w24.asm`): `+$00` state of each actor (24: 0 out, `$80` hidden at its start, `$81` in its block, `$82` block gone, `$83` shield), `+$18` its frames (`$82` / `$83`), `+$30` soft blocks counted last frame, `+$31` frames unchanged, `+$32` / `+$33` scratch, `+$34` 24 cells given, `+$4C` how many, `+$4D` 1 = soft blocks all in, `+$4E` 24 bytes: RedMech's ability / Blocker's pause frames. `hide_start` (stage op) clears the task's bytes; each actor's state is set on its first frame (`$7F:F700` signature). |
| `$7F:E700-$7F:E7D3` | Poyo enemies and mounts (`asm/poyo.asm`, `sb6_poyo`): `+$00` a byte per bomb slot (20): a tank shot, `+$14` actor (24) is a mount left on the map, `+$2C` / `+$44` cell / character of the mount each enemy has to leave, `+$5C` / `+$5D` cell / character of the mount just taken, `+$5E` a mount waits, `+$5F` frames `po_tick` still looks at every seat, `+$D0` (4 seats) the Tank's red walks asked for, `+$60` / `+$64` / `+$68` seats' (4) shot cooldown, digging frames, `$15A2` bit 2 set by us, `+$6C` scratch, `+$70` 24 x 4 bytes of jump steps. Cleared at a stage's start. |
| `$7F:FBBC` | 2-1's / 2-2's / 2-3's gate (`asm/world2.asm` `w2_gate`, `w2_hatch`): frames since the clear. |
| `$7F:FBBD-$7F:FBBE` | 2-2's hatch (`asm/world2.asm` `w2_hatch`): `HATCH_REQ` 1 = `portal_task` may make the object, `HATCH_MADE` frames since it did (0 = not yet). |
| `$7F:FBB8-$7F:FBBB` | 2-1's magnets (`asm/world2.asm`, `world2.SMDIR`): the way each of the 2 faces (0 right 1 down 2 left 3 up), then frames until a flame may turn each again. Set by `FF 1A F6 08`. |
| `$7F:FBFA` | World 1's SB1 music (`asm/title_music.asm` `sb1m_song`, `SB1M_FLAG`): `$A5` = an SB1 song list overwrote set `$2C`'s sequence in ARAM (sent again before the next stage's ZONE1 samples). Any other value = no. |
| `$0160-$0187` | Louie palettes (`asm/louies.asm`): `$0160` half of each actor (24 bytes, 0 = none), `$0178` users of the 3 halves, `$017B` palette id in each half, `$017E` OBJ slot of the main / spare palette (0 = none), `$0180-$0187` scratch. Zero after reset; forgotten when the slot table loses the `$FF` mark (new stage). |

## Battery RAM (SRAM, 8 KB at `$30:6000-$7FFF`)

SB5 uses `$30:6000` (write in progress), `$6010-$602F` (signature) and `$6030-$61EA` (its save files; its init
clears only that far). `$30:7F00-$7F07`: SB6 achievements (`features/achievements.py`): "SB6A", flags (word),
lo + hi + `$5A`, its complement; any other content reads as no achievement. Saved at once when one is obtained. OPTIONS -> RESET SAVE
runs SB5's own init (`$C0:4804`: signature, files) and saves the block with no achievement.
`$30:7F10-$30:7F5E`: difficulties and Boss Rush (`asm/modes.asm` `!S`): signature, each file's difficulty (3 bytes), the best
three times of each difficulty with normal / hard bosses (4 x 2 x 3 x 3 bytes, frames), a sum and its complement; other
content = NORMAL files, no time. `$30:7F60-$30:7F94`: free. HARDCORE's GAME OVER empties SB5's file and blocks the save SB5 makes afterwards (`no_save`).

`$30:6400-$30:647B`: free. `$30:6480-$30:71FF`: the stage creator (state, draft, 12 stages). `$30:7FA0-$30:7FA8`: Battle stages ("BW",
3 bytes of stages won, 3 opened by the campaign, their XOR ^ `$5A`). RESET SAVE clears the Battle stages, not the creator's.

SB5's Battle stages (tiles, metatiles, maps: ~24 KB, `arena.OLD_DATA`) are free regions `free_ce_bt*`, `free_cf_bt*`, `free_d0_bt*`. New data goes there at once, so the
proof (`tools/mesen/loads.lua`) needs a ROM built with `SB6_NO_REUSE=_bt` (those regions stay empty): 0 reads in 72 arenas and 23 stages (2026-12-31).

## ARAM (sound RAM)

On the ZONE1 / ZONE2 world map the whole SPC belongs to Super Bomberman 1's
driver (sound RAM `$0800-$A1BB`, plus the hack's tables and SB6's accept
recording at `$A200-$B283`) or Super Bomberman 2's (`$0800-$E6DF`,
`$FF00-$FF38`, a copy of the IPL ROM at `$FFC0`; echo buffer `$E700-$FEFF`),
uploaded through the IPL ROM with a loader at `$0200` (docs/ROM_MAP.md "World
map"); Hudson's driver is uploaded again, as at power-on, by the next non-SFX
request or on a zone without foreign music. Choosing a stage on ZONE2 uploads a
small player at `$0800-$1864` (SB6's accept recording on voice 0) that
returns to the IPL ROM. Nothing below survives that.

SB6 menu SFX: samples at `$B900-$DCFF` (~9 KB used), directory entries
`$39-$3B` (`$FDE4-$FDEF`) and `$3E` (`$FDF8`, the picker's color change,
only played by the stream driver: no instrument or Hudson definition), tuning `$FEE4-$FEEF` / `$FEF8`, instruments 28-30
(`$4540-$454B`), and the first 16 bytes of SB5's SFX 1/3/4 sequences
(`$45B0`, `$45F8`, `$4618`). Present only while the stream or a song that
leaves `$B900-$DCFF` alone is loaded (docs/ROM_MAP.md, "Sound").

Achievements' unlock sound (Unity's LifeUp.wav, `title_music.LIFEUP_*`): while a menu streams, `$DD00-$FCFF`
(Hudson's echo buffer; the stream driver keeps echo writes off and EVOL / EON at 0) takes it on demand (command 30:
48 chunks of 162 bytes, directory entry 5 of the driver = 1 + MAX_SRC, SFX slot 4); the driver zeroes the area on
release when it was used (Hudson's echo starts silent) and the CPU marks the song in ARAM as gone (`$03CD` = `$FF`).

In-game SFX (`tools/sb6/features/game_sfx.py`): R = `$5900-$6579`
(SB5's group-3 voice buffer; sequences of SFX `$5E-$60`, a silent END block,
the SB1 death and enemy samples, part A of the cornered recording) while the
current song leaves it alone; part B of the recording (1359 bytes) right
below `$DD00` (echo buffer), or below `$B900` for songs that keep the menu
SFX. Pointer table entries `$448A-$448F`, priorities `$458D-$458F`,
instruments 2-3 (`$44D8`) and 31 (`$454C`), directory / tuning entries `$1F`,
`$3C`, `$3D`. Sizes are printed by the build.

World 1's SB1 music (`tools/sb6/features/sb1_music.py`, SB1's songs as Hudson songs, uploaded instead of
SB5's ZONE1 samples while the stage loads): song table `$3000-$300B` (command 1 = SB1's song, 2-4 = SB5's
jingles), SB5's jingles where SB5 has them (`$3E00-$4240`), SB1's samples from `$8000`; SB1's header, tracks
and subroutines and the jingles' samples (SB5 directory entries 2, 3, `$0B-$0D`, 5.5 KB) in the rest of
`$300C-$43FF` and `$8000-$F4FF`: the song and the jingles use echo delay 1 (buffer `$F500-$FCFF`). The build
prints the ARAM left per stage (1-1 ~3.1 KB, 1-2 ~0.7 KB, 1-3 ~5.3 KB, 1-4 ~1.5 KB, 1-5 ~1.9 KB). ROM: one upload list per stage (~30-35 KB) in
`stream_ed` / `stream_ec` / `stream_ee` (build/sb6.map), the stage table in `bulk`. Directory / tuning entries 0-`$11` (SB1's samples take the ones the jingles do not use).
It covers part B of the cornered recording (`$D841`), so while it is loaded `gs_song` = `SB1M_SONG` (R kept,
no B: the cornered sound is cut short, as in songs 15, 16, 21, 23-26).
A song of `sb1_music.SONG_ECHO` has its own echo delay: ZONE3's SB3 map song ("w3map3") EDL 3, buffer `$E500-$FCFF`,
its SB3 samples `$8000-$DB31` (over the menu SFX samples `$B900-$DCFF`), ~1.6 KB left.

World 1's portal sound (`tools/sb6/features/portal_sfx.py`, 1-1 to 1-5): Hudson SFX `$62` (pointer `$4492`,
priority `$4591`), instrument 30 (`$4548`), directory / tuning entry `$3B` = the stage's copy of SB1's bell
(sample `$06` of its song, already uploaded by the SB1 music: no sample bytes of its own); its 50-byte track
in the SB1 song's list (`sb1_music.build` `portal`, from the ARAM the song leaves). Instrument 30 and entry `$3B`
are also the SB6 menu SFX's: `asm/game_sfx.asm` sends the portal's entries (after every set / song upload)
only while `gs_song` = `SB1M_SONG` on a stage of its table, when the menu SFX samples cannot be in ARAM.

Tank / Mole sounds (`tools/sb6/features/poyo_sfx.py`, every stage): Hudson SFX `$5D`, `$65`, `$66`, instruments 22-23, directory / tuning
entries `$22-$23`; `$0490-$0677` (sequences, hurt part 1), `$5450-$55FF` (the drill's loop), `$5848-$58FF` (hurt part 2), sent with R. Why
they are free: no operand of Hudson's driver names `$0480-$0678`, no SB5 set or song list writes the three ranges (set `$02` alone,
then `SETS` sends them again), the SPC read none of them in 900 frames of 2-3, 2-4, 1-1, 1-6, 1-7, 2-5, 2-7 (`aramuse`). Not used: `$5600-$575F` (World songs' SFX
sequences), `$7F06-$7FFF` (other sets' samples). 2-3's song list lost its ~3.6 KB (its voice ring is bigger).

SB6 stage voices (`tools/sb6/features/voice_sfx.py`, 1-1 to 1-5, 1-6's first duel `$67`): Hudson SFX `$63` ("start") and `$64` (the good
ones; pointers `$4494-$4497`, priorities `$4592-$4593`), instrument 29 (`$4544`), directory / tuning entry `$3E`, all sent with
the stage's entries list after every set / song upload while `gs_song` = `SB1M_SONG` on a stage of `VOICE_TAB` (instrument
29 / entry `$3E` are the SB6 menu SFX's elsewhere, entry `$3E` also 1-6's crowd); their 18-byte sequences in the SB1
song's list. The ring (`sb1_music.build`): the free ARAM right below `$DD00` with the cornered sound's part B at its top
(1-1 `$D2F2-$DCFF`, 286 blocks; 1-4 / 1-5 `$D7BA-$DCFF` = part B only, 150 blocks: B goes back there after
each voice, `vs_bok`), or a free range of its own when that is bigger (1-3 `$E8E8-$F4FF`, 344 blocks; 1-6 `$3308-$3DE7`,
312 blocks, in the sequence area World 5's short song leaves; B stays). 1-2 ("good" only, `sb1_music.GOOD_RING`: its
song leaves 618 bytes): the ring is World 2's piano sample (`$8000-$A891`, 1154 blocks), written only after the
clear jingle (the song is over then, the next stage uploads its own); its record has no "start" (count 0:
`vs_ask` ignores the start jingle) and its head list is the two sequences again. 1-6's crowd owns instrument 29 / entry `$3E`
there: its voices use instrument 30 and directory entry `$11` (a song entry its song leaves blank). `VOICE_TAB`
holds up to 11 records (`vs_rec` = offset / 2).

Boss stages' end (1-6 after the Golden, 1-7; `voice_sfx.END_*`): the boss's death uploads SB5's boss victory music
(music id `$0F` = set `$35` + song `$0E`); its record (stage byte `$FE`, found by `vs_reset` when `gs_song` = `$0E`
and `$1031` = `$67` / `$68`) puts the two voice sequences at `$39C1-$39F1` (after set `$35`'s sequences) and the ring
at `$39F2-$43FF` (286 blocks, up to Hudson's SFX tables); a random "good" plays with the boss clear jingle (0/`$22`),
streamed through the ring (no "start", part B where SB5's songs keep it). Filled at the
stage load with "start"'s first blocks (a list of its own, `vs_reset`), then by `vs_tick` (Hudson's port-1 transfer,
command `$31`) behind the voice. ROM: the clips as they are (one copy each, "start" also 7 / 9 / 12 semitones lower for
1-3 / 1-5 / 1-4), part B, the head lists (~40 KB, `voice_sfx.late`).

Cornered sound in World 1 (`features/game_sfx.py` part B, 1-1, 1-3 to 1-6): the SB1 songs keep B's ARAM (`$D7BA-$DCFF`)
free except 1-2's and 1-7's (`NO_PART_B`: their songs need it; the cornered sound stops after part A there). 1-2's
song with its piano as it is leaves 618 bytes (`$F296-$F4FF`): no part B, no "start" (its "good" plays from the piano's
ARAM after the clear jingle). Keeping World 2's piano (SB1
sample `$00`) at a lower rate (`sb1_music.SLOW_RATE`) would make room (0.9: both fit), but the owner heard it even at
0.9 (BRR noise -44 dB; -34 dB at half the rate). A stage of
`CORNER_TAB` (1-3, 1-6's duels: B not in a voice ring) gets B with its song (`gs_song`); a voice stage gets it back
into its ring after "start"; part A's directory entry loops into B (`L_DIR1`) in both.

While the title music streams, the stream driver owns `$7000-$B8FF`
(driver + SFX scripts `$7000-$72FF`, ring `$7300-$B89B`,
110 chunks; sizes are computed by the build), inside SB5's title-song
area; everything else (Hudson's code, sets, directories, echo buffer) is
untouched. The stream uses voice 7 and timer 0; the menu SFX samples are played
on voice 0 with timer 2 (4 ms ticks, `$FC = 0`). Release restores the DSP
registers it touched, `$F1` from Hudson's shadow `$1E` and `$FC` from `$21`.

## Battle screens, languages, demo (2027-01-02)

| Where | What |
|---|---|
| `$7F:E000-$7F:E3FF` in mode 5 | the end of a Battle round (`asm/battle_win.asm`), its sprites `$E100` (no stage runs) |
| `$7F:FB40-$7F:FBAB`, `$7F:EC00-$7F:EC7F` in a battle | the Battle HUD (`asm/battle_hud.asm`), as the Normal Game's |
| `$7F:EFB0-$7F:EFD9` | the Battle menus' choices (`!CFG`) |
| `$30:7F60-$30:7F61` (battery) | the language and its complement |
| ARAM `$9000-$B8E0` in mode `$0B` | LifeUp on the black screen |

Freed in this round (`OLD_DATA` of `features/arena.py`): SB5 set 4 archives `$10-$12`, `$14`, `$17`, themes' metatiles `$10`, `$12-$16`, `$18`, `$19`, `$1B`, `$1D`,
`$1F`, `$25`, `$27` (regions `free_cd_st10`, `free_cd_st14`, `free_ce_st17`, `free_d0_st*`): only stages out of SB6's chains name them (static check, `tools/battle_old_data.py`).
`LOADS_WATCH` over them in 24 `qa_check.py` suites (every stage): the only reads are 2-7's (and its World Map step's) of `$D080D4-$D0819B` (`$C0:36C4`,
`$C5:3D64`), always with X >= `$E9`: map rows 14-15, outside the 13-row arena, garbage in SB5 too. Nothing on the screen comes from them.
Still possible: SB5's maps `$0D-$8D` no stage uses (~7 KB), old stage records and scripts in `$C6`, songs 7 / 8, set 3 archive `$49`.
