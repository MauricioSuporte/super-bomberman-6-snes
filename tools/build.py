#!/usr/bin/env python3
"""Builds "Super Bomberman 6.sfc" from the Super Bomberman 5 (USA) ROM.

    python tools/build.py [--base "Super Bomberman 5 (USA).sfc"] [--out build]

The output keeps the original 4 MB HiROM layout (repro-cart friendly). All
new data goes to free space listed below; every overwritten byte is verified
against the base ROM first. See docs/FREE_SPACE.md and build/sb6.map.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sb6.rombuild import RomBuild, BuildError  # noqa: E402
from sb6.features import achievements, arena, demo, battle_heads, battle_hud, battle_cart, battle_menu, battle_round, battle_win, bomberman_sprites, credits, modes, bombers, bombs, boot_logo, coop, creator, eggs, explosions, search_shadow, w3fight, game_sfx, hud, items, language, louie_abilities, louies, menu_bg, oam, options, start_shield, pause, picker, portal, magnet, poyo, sb1_enemies, sb1_music, sb1_stages, stage_items, title, title_music, unpack, voice_sfx, world1, world2, world3, world_map  # noqa: E402
from sb6 import bomber as sprite_bomber  # noqa: E402
from sb6.objsheets import ObjSheets  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "build", "cache")      # (the same for every --out: only what was computed before)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=os.path.join(ROOT, "Super Bomberman 5 (USA).sfc"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build"))
    ap.add_argument("--search", action="store_true",
                    help="try many palette-quantizer starts and print the best (slow)")
    args = ap.parse_args()

    cfg_path = os.path.join(ROOT, "assets", "title", "convert.json")
    with open(cfg_path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    starts = [tuple(s) for s in cfg["palette_starts"]]
    if args.search:
        starts = [(seed, init) for init in ("mean", "hist") for seed in range(1, 17)]

    with open(args.base, "rb") as fh:
        base_rom = fh.read()
    rb = RomBuild(base_rom)
    world2.capture(rb)               # (SB5's 1-3 enemy, before SB1's replace it)

    # Free space (verified to be unused $FF in the base ROM).
    rb.add_region("bulk", 0xE40000, 0xE50000, "hack code, scripts and small data (E4); streamed audio from $E5")
    rb.add_region("e3_audio", 0xE3E200, 0xE40000, "World 3 boss samples after the archive tables")
    rb.add_region("e3_tables", 0xE3DD60, 0xE3E200, "graphics archive tables (must be in bank $E3)")
    rb.add_region("bank81", 0xC1FA00, 0xC20000, "palette tables/colors (must be in bank $81)")
    rb.add_region("d0", 0xD06300, 0xD08000, "stage theme tables (metatiles, collisions: must be in bank $D0)")
    for bank in range(0xF0, 0xF3):
        rb.add_region(f"obj_f{bank & 15}", bank << 16, (bank + 1) << 16, "OBJ sheets: raw 4bpp strips (bombers)")
    for bank in range(0xEC, 0xF0):
        rb.add_region(f"stream_{bank:02x}", bank << 16, (bank + 1) << 16, "bomber poses streamed one by one (DMA source)")
    rb.add_region("title_fc", 0xFC0000, 0xFD0000, "title intro: pan and drop sounds (streamed BRR, one bank); "
                  "menu music after them")
    for bank in range(0xFD, 0x100):
        rb.add_region(f"music_{bank:02x}", bank << 16, (bank + 1) << 16, "free banks (the boot logo's tiles in $FF)")
    for bank in (0xFA, 0xFB):
        rb.add_region(f"title_f{bank & 15:x}", bank << 16, (bank + 1) << 16,
                      "animated title: tiles, maps, tables, code (DMA sources)")
    rb.add_region("objmap", 0xF38000, 0xF40000, "sprite mappings, used through bank $B3 (the drawer needs WRAM in DBR)")
    rb.add_region("objmap2", 0xF48000, 0xF50000, "sprite mappings of more characters (bank $B4)")
    rb.add_region("objmap3", 0xF58000, 0xF60000, "sprite mappings of more characters (bank $B5)")
    for bank in range(0xF6, 0xFA):
        rb.add_region(f"obj_f{bank & 15}", bank << 16, (bank + 1) << 16, "OBJ sheets: raw 4bpp strips (other characters)")
    # lower halves of $F3-$F5 (the upper halves are the sprite mappings)
    rb.add_region("sb1_f3", 0xF30000, 0xF38000, "SB1's sound RAM image (world map music), part 1")
    rb.add_region("sb1_f4", 0xF40000, 0xF48000, "SB1's sound RAM image, part 2; world map graphics")
    rb.add_region("wmap_f5", 0xF50000, 0xF58000, "world map graphics (ZONE1, ZONE2)")
    # $FF padding inside the code banks: code reached by JSR/JMP from the bank's own routines.
    # SB5's own padding at the end of banks and half banks ($FF in the base ROM; the first 16 bytes of each left out in
    # case they end its data; tools/mesen/loads.lua: no read of them, 2026-12-30)
    for name, start, end in (
        ("pad_c0", 0xC078FF, 0xC08000),
        ("pad_c2", 0xC2E276, 0xC30000),
        ("pad_c4", 0xC4F54C, 0xC50000),
        ("pad_c5", 0xC5F7B6, 0xC60000),
        ("pad_c7", 0xC728F2, 0xC74000),
        ("pad_ca", 0xCAE410, 0xCB0000),
        ("pad_cc", 0xCCC5CB, 0xCD0000),
        ("pad_cf", 0xCF4713, 0xCF8000),
        ("pad_cfb", 0xCFF6BB, 0xD00000),
        ("pad_d0", 0xD08CB9, 0xD0A000),
        ("pad_d0b", 0xD0E369, 0xD10000),
        ("pad_d1", 0xD198B8, 0xD1A000),
        ("pad_d1b", 0xD1EFDF, 0xD20000),
        ("modes", 0xD20000, 0xD21500),
        ("unpack", 0xD21500, 0xD21800),
        ("pad_d2b", 0xD21800, 0xD22200),
        ("arena", 0xD22200, 0xD24000),
        ("creator", 0xD24000, 0xD26A00),
        ("pad_d2", 0xD26A00, 0xD28000),
        ("pad_d2b", 0xD2D981, 0xD30000),
        ("pad_d7", 0xD7AD4B, 0xD80000),
        ("pad_df", 0xDF4B92, 0xDF8000),
        ("pad_dfb", 0xDF9FE5, 0xE00000),
    ):
        rb.add_region(name, start, end, "SB5's padding")
    rb.add_region("bmenu", 0xEBD400, 0xEC0000, "the Battle menus' code (asm/battle_menu.asm)")
    for bank in range(0xE9, 0xEC):
        rb.add_region(f"free_{bank:02x}", bank << 16, (bank + 1 << 16) - (0x2C00 if bank == 0xEB else 0), "free banks (the menus' streamed music until 2026-12-30)")
    rb.add_region("c0", 0xC04D70, 0xC05F00, "bank C0 code (co-op)")
    rb.add_region("c0_hi", 0xC0FED0, 0xC0FFB0, "bank C0 code above $8000 (IRQ handlers: they run in bank $80)")
    # ($FF padding between SB5's bank C0 modules: its code ends with an RTS at $C0:DAC5, the next module starts at $C0:F000)
    rb.add_region("c0_pad", 0xC0DAC6, 0xC0F000, "bank C0 above $8000: object kinds (read through bank $80)")
    rb.add_region("c1", 0xC177F0, 0xC17F00, "bank C1 code (co-op)")
    rb.add_region("c2", 0xC24210, 0xC27F00, "bank C2 code (co-op)")
    rb.add_region("c3", 0xC37E90, 0xC37FF0, "bank C3 code (co-op)")
    rb.add_region("c4", 0xC45A40, 0xC47F00, "bank C4 code (co-op)")
    rb.add_region("c5", 0xC56FA0, 0xC57F00, "bank C5 code (co-op)")
    # SB5 data nothing reads any more (docs/FREE_SPACE.md); more is freed below once its pointers move
    world_map.free_old_zones(rb)     # SB5's ZONE1/ZONE2 data, replaced by the SB1 / SB2 maps
    boot_logo.free_old(rb)           # the Hudson logo's tiles and arrangement (boot logo in set 5)
    title.free_old(rb)               # SB5's title scene / logo / (c) arrangements (animated title)
    options.free_old(rb)             # SB5's Options screen tiles / arrangements (OPTIONS is a title submenu)
    explosions.free_old(rb)          # SB5's flame and item tiles (set 0 archives $5D / $5E: SB6's replace them)
    bombs.free_old(rb)               # SB5's bomb sprites (set 0 archive $23: SB6's replace them)

    boot = boot_logo.convert(os.path.join(ROOT, "assets", "HU3DSON LOGO.png"))
    print(f"boot logo: {boot['count']} tiles, palette error {boot['error']:.0f}")
    boot["preview"].save(os.path.join(args.out, "boot_logo_preview.png"))
    # in-game SFX (cornered, deaths): code called from the sound hooks of title_music
    gsfx = game_sfx.apply(rb, os.path.join(ROOT, "assets", "sound"), CACHE)
    game_sfx.free_old(rb)            # SB5's death voice (set $48 now uploads R)
    title_music.free_songs(rb)       # the songs of SB5's stages that are not in SB6
    print(f"game SFX: R = {gsfx['r_bytes']} bytes of ARAM $5900 (SB1 death {gsfx['death']}, enemy {gsfx['enemy']}); "
          f"cornered {gsfx['corner_seconds']:.2f} s at {gsfx['corner_rate']:.0f} Hz = {gsfx['a']} + {gsfx['b']} bytes "
          f"(B at ${gsfx['b1']:04X} / ${gsfx['b2']:04X}), cut short in songs {gsfx['short']}")
    # World 1's 1-1: SB1's music as a Hudson song (uploaded by title_music's sound hook)
    sb1m_defs, sb1m = sb1_music.apply(rb, os.path.join(ROOT, "assets", "sound"), gsfx["b1"], gsfx["portal_table"],
                                       gsfx["voice_table"], gsfx["corner_table"])
    # world map music: SB1's / SB2's own drivers and songs (switched by title_music's sound hook); after
    # sb1_music: SB1's map samples are read from its songs' copies
    maps = world_map.sound(rb, os.path.join(ROOT, "assets", "sound"), [["sb1_f3", "sb1_f4"], ["stream_ef"]],
                              CACHE)
    maps["defs"].update(sb1m_defs, SB1M_SONG=gsfx["sb1m_song"])
    for m in sb1m:
        print(f"stage ${m['stage']:02X} music (SB1 {m['name']}, Hudson song): {m['notes']} notes, sequence "
              f"{m['seq']} bytes ({m['subs']} subroutines), samples {m['samples']} bytes, tempo {m['tempo']} "
              f"({m['unit_ms'] * m['units']:.2f} ms rows, SB1 {m['row_ms']:.2f}), pitch within {m['cents']:.1f} "
              f"cents; SB5's jingles + {m['jingle_samples']} bytes of samples"
              + (f" (SB1 samples for SB5's {m['aliased']})" if m['aliased'] else "")
              + f"; {m['aram_left']} bytes of ARAM left; list {m['list']} bytes")
    sb1_music.free_old(rb)           # SB5's ZONE1 stage music samples (song 5's own; the SB1 lists replace it)
    print("world map music: " + ", ".join(f"{n}'s sound RAM ({b} bytes: {u} uploaded in {p} parts, {o} stored, "
                                          f"{sh} read from other data)" for n, b, u, o, sh, p in maps["drivers"]))
    # the music first: the title intro starts its pan sound through the stream code
    music = title_music.apply(rb, os.path.join(ROOT, "assets", "title", "title_music.wav"),
                              os.path.join(ROOT, "assets", "sound"), CACHE, gsfx["syms"],
                              drop_frames=title.drop_frames(os.path.join(ROOT, "assets", "title")),
                              regions=["pad_df", "pad_dfb", "free_eb"], sb1=maps)
    title_music.free_old(rb)         # SB5's title song: no longer uploaded (set $28, song 1, its own samples)
    print(f"title music: {music['seconds']:.1f} s, {music['bytes']} bytes BRR in banks "
          f"{', '.join(f'${b:02X}' for b in music['banks'])}; driver {music['driver']} B, ring {music['ring']} chunks, "
          f"CPU code {music['code']} B; intro sounds {music['pan']} bytes; SB6 menu SFX {music['sfx']} in "
          f"{music['sfx_bytes']} bytes of ARAM, kept by songs {music['safe']}")

    sprite_bomber.CACHE = CACHE
    bomber = bomberman_sprites.apply(rb, os.path.join(ROOT, "assets", "bomberman"))
    print(f"bomberman: {bomber['tiles']} tiles and {bomber['palettes']} palettes changed")

    sheets = ObjSheets(rb)
    egg_defs = eggs.apply(rb)        # SB6's egg (sheet $1A tiles, own frames, palette id $51): before the Louie half copies
    bo = bombs.apply(rb, base_rom, sheets, preview=os.path.join(args.out, "bombs_preview.png"))
    print(f"bombs: {bo['pictures']} SB6 bomb pictures ({bo['lz']} bytes LZ at ${bo['at']:06X}), SB6 blues in "
          f"palette $58, mean error {bo['error']:.1f} (Lab; build/bombs_preview.png)")
    mounts = poyo.build(sheets)      # SB6 Unity's Tank and Mole mounts
    louie = louies.apply(rb, base_rom, sheets, mounts)
    print(f"louies: palette halves, {louies.LAST - louies.FIRST + 1} sheets recolored for the low half")

    # bomber_sb6.png + BombermanPallete.png (SB6 art, own palettes) wins over bomber.png (SB5 colors)
    bdir = os.path.join(ROOT, "assets", "bombers")
    sb6_sheet, sb6_pal = os.path.join(bdir, "bomber_sb6.png"), os.path.join(bdir, "BombermanPallete.png")
    own_palettes = os.path.exists(sb6_sheet) and os.path.exists(sb6_pal)

    # Normal menu / character selection background in blue (palettes returned by the bombers' palette hook)
    mbg = menu_bg.apply(rb)
    print(f"menu background: blue checker ${mbg['checker'][0]:04X} / ${mbg['checker'][1]:04X}")
    world3.code(rb)                  # the World 3 Hall's rules (2-7's end calls w3_enter: before sb1_enemies)
    po = poyo.code(rb, mounts, louie, gsfx["syms"]["gs_poyo"])            # the mounts' code: the Poyo enemies call it
    en_defs, en_info = sb1_enemies.apply(rb, po, mounts)     # World 1's SB1 enemies (their tables go through the bombers' hooks)
    en_defs.update(egg_defs)                     # the egg's frames: the same hooks
    portal_defs, portal_w1, pinfo = portal.apply(rb)   # World 1's exit portal (SB1's): its type 6 tables too
    en_defs.update(portal_defs)
    print(f"portal: SB1's exit ({pinfo['colors']} colors, {pinfo['bytes']} bytes of tiles), set 7 archive / palette 1")
    clown = en_info.pop("_clown")                # 1-7's clown boss: its BG2 colors go into the arena's palette
    sb1_stages.STAGES["sb1_4-8"]["extra_pals"] = dict(zip(sb1_enemies.CLOWN_PALS, clown["pals"]))
    stages = sb1_stages.apply(rb)                # World 1's SB1 / SB6 stage pictures (1-6's palette id: pal_lookup)
    sb1_enemies.grow_pals(rb)                    # set 8's palette table with 2-5's enemies (in the bank $81 room sb1_stages frees)
    en_defs["W1PAL"] = f"${stages['sb1_5-1']['ext']['pal']:06X}"
    anim_start = stages.pop("anim")              # 1-7's electric fence (asm/stage_anim.asm, started by world1's op)
    kicks = stages.pop("kicks")
    print("Yellow Louie kick: the kicked soft block drawn as the stage's own in "
          + ", ".join(f"${k['stage']:02X} (set 4 archive / palette ${k['id']:02X})" for k in kicks))
    print("SB1 enemies: " + ", ".join(f"{n} = type ${i['type']:02X} ({i['frames']} frames, {i['tiles']} tiles, "
                                      f"{i['colors']} colors)" for n, i in en_info.items()))
    if own_palettes:
        info = bombers.apply(rb, base_rom, sheets, sb6_sheet, sb6_pal, os.path.join(bdir, "bomber_anims.txt"), bdir,
                             menu_bg=mbg, enemies=en_defs)
    else:
        info = bombers.apply(rb, base_rom, sheets, os.path.join(bdir, "bomber.png"), chars_dir=bdir, menu_bg=mbg,
                             enemies=en_defs)
    sheets.finish()                  # also frees the stock OBJ sheet table (free_c5_sheets)
    brm = bombs.remap(rb)            # magnet bomb animation (free_c5_sheets), mappings off its freed tiles
    print(f"bombs: magnet bomb animation at ${brm['anim']:06X}; mappings moved off its tiles: {brm['mappings']}")
    bombers.free_stock_sheets(rb, base_rom)  # SB5's character sheets 1-20 (every character uses SB6 sheets)
    sb1_music.late_alloc(rb)                     # 1-7's boss song: first thing in free_c7_sheets
    sb1_enemies.clown_alloc(rb, clown["bg"])  # 1-7's clown pictures (first in free_c8_sheets)
    cham = sb1_enemies.chameleon(rb, info, sheets, en_info)   # 1-3's chameleons walk as the characters
    print(f"chameleons: {cham['streamed']} streamed poses reused, {cham['strip']} read from strips, {cham['cut']} cut from strips "
          f"({cham['blocks']} blocks, up to {cham['widest']} columns), {cham['scripts']} walk scripts")

    # SB6's explosions (flame tiles, fire colors in every stage palette) and items (icons,
    # palette 1, the border's blink: its script in free_c5_sheets); after sb1_stages (World 1's palettes)
    fx = explosions.apply(rb)
    explosions.fire_palette(rb)
    it = items.apply(rb, preview=os.path.join(args.out, "items_preview.png"))
    print(f"explosions: SB6 flame tiles ({fx['lz']} bytes LZ), fire colors (set 6 palette 2); "
          f"items: {it['tiles'] // 128} SB6 icons ({it['lz']} bytes LZ) in "
          f"{it['colors']} colors + the blinking border, mean error {it['error']:.1f} (Lab; build/items_preview.png)")
    world2.THEME5_TABLES[:] = stages["sb6_2-5"]["ext"]["theme"]   # 2-5's theme past SB5's (asm/world2.asm w2_theme)
    world2.STAGE5_INFO.update(stages["sb6_2-5"])                   # its gate / switch / fragile floor metatiles
    world2.THEME6_TABLES[:] = stages["sb6_2-6"]["ext"]["theme"]   # 2-6's theme (w2_theme)
    world3.THEME_TABLES[:] = stages["sb6_3-1"]["ext"]["theme"]   # 3-1's theme (w2_theme)
    world3.THEME32_TABLES[:] = stages["sb6_3-2"]["ext"]["theme"]  # 3-2's
    world3.HALL_TABLES[:] = stages["sb6_hall3"]["ext"]["theme"]  # the World 3 Hall's theme (w2_theme)
    world2.STAGE6_INFO.update(stages["sb6_2-6"])                   # its gate's metatiles
    world3.stage_code(rb, stages["sb6_3-1"])                       # 3-1's cores and Bubble Chip (asm/w3stage.asm; world1's ops call it)
    world3.stage_code(rb, stages["sb6_3-2"], world3.SECOND)        # 3-2's: its own copy, going on to 3-1's
    for st, r in world3.ROOM3.items():                             # 3-3 on: theirs (the last one: the hooks')
        world3.ROOM3_TABLES[st][:] = stages[f"sb6_{r['name']}"]["ext"]["theme"]
        world3.stage_code(rb, stages[f"sb6_{r['name']}"], st)
    for st, b in world3.BOSS3.items():                             # 3-7 / 3-8: their themes (w2_theme)
        world3.BOSS3_TABLES[st][:] = stages[f"sb6_{b['name']}"]["ext"]["theme"]
    world3.VENUS_TABLES[:] = stages[f"sb6_{world3.VENUS['name']}"]["ext"]["theme"]
    world3.boss3(rb)                                               # 3-7's fixed soft blocks (FF F1 list)
    world3.hall_code(rb, stages["sb6_hall3"], anim_start)          # the Hall's choice, walk, beams (asm/w3hall.asm)
    world3.cart_code(rb)                                           # 3-2's mine cart and heat (hooks)
    oam.apply(rb)                                                  # SB5's OAM builder, faster (every stage)
    w2 = world2.apply(rb)
    print(f"world 2: 2-1's magnets at {world2.MAGNETS}, SB5's bomb enemy in the statues' palette (mean error "
          f"{w2['err']:.1f}, 5-bit squared); 2-2's fires: {w2['fires'][1]} colors merged to 15 (mean error {w2['fires'][0]:.1f})")
    mag = magnet.apply(rb)
    world2.ai_gate(rb)               # (in the mine setup magnet.apply frees)
    sit = stage_items.apply(rb)
    print("magnet bomb: item $0F (SB5's mine, freed) -> SB6's magnet bomb (kicked toward an enemy in its row / "
          f"column); code ${mag['mg_alloc']:06X}-${mag['end_c5']:06X}")
    print("stage items: " + "; ".join(f"{s} " + ", ".join(v) for s, v in sit.items()))

    # after the stock sheets are freed: the title's alternate pose steps also use free_c8_sheets
    tinfo = title.apply(rb, os.path.join(ROOT, "assets", "title"), args.out, starts, cfg["version_text"], boot,
                        CACHE, music["pre_start"])
    st = tinfo["stats"]
    print(f"title: sky {st['sky']} tiles, scene {st['scene']} + 2 x {st['scratch']} for alternate poses, "
          f"logo {st['logo']}, falling waves {st['waves']}; {st['frames']} intro frames, {st['jobs']} transfers; "
          f"palette error {tinfo['error']:.0f} + logo {tinfo['logo_error']:.0f} (start {tinfo['start']})")

    wmap = world_map.apply(rb, os.path.join(ROOT, "assets", "world_map"), args.out, ["wmap_f5", "sb1_f4"],
                           music["map_music"])
    print("world map: ZONE1 = SB1's World 1 map + SB5's START sign, ZONE2 = SB2's map: "
          + ", ".join(f"ZONE{i + 1} {t} tiles / {p} BG palettes" for i, (t, p) in enumerate(wmap["zones"]))
          + f"; sea in {wmap['frames']} frames, {wmap['lights']} light colors (preview build/world_map_preview.png)")

    w1 = world1.code(rb, stages["sb1_5-1"], anim_start, clown, portal_w1)
    print("world 1: stages " + ", ".join(world1.chain(rb)))
    world3.hall_record(rb, world1._roots, world1.MODE_TABLE, world1.NUMBERS)   # (after the chain: 3-1's roots)
    print("world 1: map markers " + ", ".join(world1.markers(rb)))
    for n, i in stages.items():
        print(f"world 1: {n} = {i['metatiles']} metatiles, {i['tiles']} tiles, {i['palettes']} palettes "
              f"({i['approx']} pixels approximated), {i['bytes']} bytes LZ")
    cred = credits.apply(rb)                          # the credits after 3-8 (mode 7): before achievements / picker
    ach = achievements.apply(rb, music, args.out)     # before picker / coop: they call its NMI / op / tick
    md = modes.apply(rb, ach, args.out)
    print(f"modes: difficulties and Boss Rush, windows of {md['tiles']} tiles, {md['bytes']} bytes, code {md['code']} bytes "
          f"(preview build/modes_preview.png)")
    li = music["lifeup_info"]
    print(f"achievements: {len(achievements.CATALOG)} (konami -> TinyBomber), toast {ach['toast_sprites']} sprites, "
          f"scene (mode $0B) {ach['bg_tiles']} + {ach['fg_tiles']} tiles ({ach['merged']} colors merged), "
          f"reset box {ach['reset_tiles']} BG3 tiles; LifeUp {li['chunks']} chunks ({li['bytes']} bytes, "
          f"{li['rate']} Hz, {li['frames']} frames); preview build/achievements_preview.png")
    pz = pause.apply(rb)             # in-stage pause menu (Normal Game): its NMI part goes through pick_nmi
    print(f"pause: RESUME / RETURN TO WORLD MAP / RETURN TO TITLE in the Normal Game ({pz['tiles']} BG3 glyphs)")
    hz = hud.apply(rb, base_rom, os.path.join(args.out, "hud_preview.png"))
    print(f"hud: SB6 status HUD in the Normal Game ({hz['bg3_tiles']} BG3 tiles; clock stopped), "
          f"preview build/hud_preview.png")
    bh = battle_heads.apply(rb, base_rom, {0: info["palettes"], **{c["char"]: c["palettes"] for c in info["chars"]}}, bombers.PICK_CHARS)
    print(f"battle score bar: {bh['heads']} SB6 heads ({bh['bytes']} bytes of OBJ tiles)")
    pick = picker.apply(rb, base_rom, info, tinfo["syms"], wmap["wmap_nmi"], wmap["wmap_op"], w1["w1_op"],
                        pz["pause_nmi"])
    print(f"picker: character + color (L/R) selection in the Normal Game, {pick['bomber_colors']} colors for Bomberman")

    coop.apply(rb, louie["louie_tick"], pick)
    print("co-op: Normal Game for 1-4 players (multitap on port 2)")
    options.apply(rb, title.SET, ach["record"])
    language.apply(rb, title.SET)
    rb.patch(options.MODE_TABLE + 3 * (credits.MODE - 1), rb.le24(options.TITLE_RECORD), rb.le24(cred["record"]),
             "mode 7 (SB5's Password, freed) -> the credits after 3-8")
    print("options: title menu GAME MODES / ACHIEVEMENTS / OPTIONS (DISCORD -> QR code, RESET SAVE); SB5's Options, Sound Test and Password screens freed")
    la = louie_abilities.apply(rb)   # after world1 / sb1_enemies: chains their main-loop JSLs
    print("louie abilities: Red stuns enemies, Yellow kicks bomb trains, Black Louie hatches and dashes, "
          f"Green / Black afterimages; code ${la['la_red'] & 0xFFFFFF:06X}-${la['end_c4']:06X}")
    poyo.hook(rb, po)
    world3.pad_hook(rb)                 # (after every other hook of the pad reader: 3-3's water pushers)
    sh = start_shield.apply(rb)
    print(f"start shield: {sh['frames']} frames (a bomb's fuse)")
    world1.text(rb, base_rom, args.out)
    print("world 1: STAGE w-s in the stage intro, WORLD instead of ZONE on the world map label (preview build/world_text_preview.png)")
    for ch in info["chars"] if info else []:
        n = ch["notes"]
        print(f"char{ch['char']}: Bomberman's layout, {n['edited']} animations redrawn in {ch['strips']} KB of tiles, "
              f"the others his; {ch['colors']} colors"
              + (" (his palettes)" if ch["shared"] else f" (own palettes from {ch['pal0']}"
                 + (", own key colors)" if n.get("own") else ")"))
              + (" - SHEET NOT PAINTED YET: Bomberman's art" if n.get("blank") else "")
              + ("".join(f"\n    more than 15 colors: {m}" for m in n.get("merged", [])))
              + (f", {ch['scripts']} own sequences" if ch["scripts"] else "")
              + (f"; {n['snapped']} pixels off-palette (nearest color used)" if n["snapped"] else ""))
    if info and info["sheet"]:
        n = info["notes"]
        print(f"bomber: {info['poses']} poses in {info['strips']} KB of tiles, up to {info['max_pieces']} sprites per pose"
              + (f"; {n['edited']} poses from bomber_sb6.png ({n['colors']} colors), {n['legacy']} still SB5 art" if n else "")
              + (f"; {info['inexact']} pixels off-palette (nearest color used)" if info["inexact"] else ""))
    else:
        print("bomber: no sheet in assets/bombers, SB5 sprites kept (tools/bomber_sheet.py export --edit)")

    # SB6's stage voices (start / good): their clips in what is left
    vo = voice_sfx.late(rb, os.path.join(ROOT, "assets", "sound"), gsfx["part_b"])
    print(f"stage voices: start / good1-3 ({', '.join(f'{s:.2f}' for s in vo['seconds'])} s) at {vo['rate']:.0f} Hz, "
          f"{vo['bytes']} bytes of ROM; rings " + ", ".join(f"${r:04X} ({n} blocks{', with B' if sh else ''}{f', start {lw} semitones lower' if lw else ''})"
                                                for r, n, sh, lw in vo["rings"]))

    ar = arena.apply(rb)
    bm = battle_menu.apply(rb, ar, pick["s_pick"], b"")
    cr = creator.apply(rb, ar)
    search_shadow.apply(rb)                     # after the other OAM hooks
    fi = w3fight.apply(rb, stages["sb6_hall3"], w1)    # 3-7 / 3-8 in the Hall: its picture held while they load, the blocks' fall
    bz = battle_hud.apply(rb, {0: info["palettes"], **{c["char"]: c["palettes"] for c in info["chars"]}}, bombers.PICK_CHARS,
                          os.path.join(args.out, "battle_hud_preview.png"))
    print(f"Battle HUD: {bz['tiles']} tiles, heads {bz['heads']} B, code {bz['code']} B, preview build/battle_hud_preview.png")
    battle_cart.apply(rb, ar["syms"])                                # REVENGE: Unity's cart
    battle_round.apply(rb, w1, bz["syms"]["bh_tick"])                # a Battle round's countdown
    bw = battle_win.apply(rb, bz, bm["syms"]["bw_vec"], bm["syms"]["won"])   # its end: score board, victory, draw
    colors = {0: info["palcount"], **{c["char"]: c["colors"] for c in info["chars"]}}
    demo.apply(rb, [colors[c] for c in bombers.PICK_CHARS])          # the title's attract demo (after the gates it goes before)
    print(f"Battle's end: {bw['tiles']} background tiles, code {bw['code']} B, crowd colors sharing a palette {bw['trios']}")
    print(f"World 3 Hall fights: {fi['tables']} B of tables, {fi['code']} B of code")
    print(f"stage creator: {cr['families']} brushes, tables {cr['tables']} B, code {cr['code']} B")
    print(f"Battle menus: {bm['tiles']} tiles, tables {bm['tables']} B, code {bm['code']} B")
    print(f"arenas: 24 battle stages of 5 layouts, themes {ar['themes']} B, maps {ar['blobs']} B, code {ar['code']} B")
    recs = sb1_enemies.relocate_types(rb)       # enemy records with types $40 on (2-4's), after every change of one
    print(f"enemy records: types 1-${0x3F + len(sb1_enemies.EXTRA_TYPES):02X} at ${recs:06X}")
    sb1_enemies.clown_packets(rb, clown)
    print(unpack.finish(rb))
    print(f"Battle menus: {battle_menu.late(rb)} bytes of pictures, titles and texts, packed")
    rb.set_title("SUPER BOMBERMAN 6")
    world_map.check_shared(rb)                  # the map drivers' parts read from other data
    rb.fix_checksum()
    os.makedirs(args.out, exist_ok=True)
    out_rom = os.path.join(args.out, "Super Bomberman 6.sfc")
    with open(out_rom, "wb") as fh:
        fh.write(rb.d)
    with open(os.path.join(args.out, "sb6.map"), "w", encoding="utf-8") as fh:
        fh.write(rb.map_text())
    print(f"wrote {out_rom} ({len(rb.d)} bytes)")
    if os.environ.get("SB6_FREE"):
        print("FREE END", sum(r.free() for r in rb.regions.values()), sorted(((r.free(), n) for n, r in rb.regions.items()), reverse=True)[:30])


if __name__ == "__main__":
    try:
        main()
    except BuildError as e:
        sys.exit(f"build failed: {e}")
