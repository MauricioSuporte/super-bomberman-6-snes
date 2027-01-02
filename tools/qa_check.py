#!/usr/bin/env python3
"""SB6 quality / regression tests in Mesen 2 headless (no AI involved): the Normal Game with 4 players.

    python tools/qa_check.py                 every suite but the slow ones (perf, flames)
    python tools/qa_check.py all             everything
    python tools/qa_check.py anims sfx       some suites
    python tools/qa_check.py --list          the suites
    python tools/qa_check.py -v ...          every check, not only the failures

Suites (tools/qa/suites.py has the scenarios and the ids they look for):
  picker   each seat's character and colors in the stage = what it picked (9 characters, 4 starts; char7 also on color 31,
           char8 twice)
  anims    walk, idle $15, punch / kick / lift-carry-throw in 4 directions, cornered $21, death $16, time up $1F,
           victory $20 + next stage, Louies (get on, ride 4 ways, thrown off, their palettes, 2 colors at once),
           and every frame of each bomber = a pose of its character's sheet (tools/qa/poses.py)
  sfx      bomb, explosion by fire range, pierce bomb, enemy death, item, remote
  spawn    every stage: the 4 seats start in their corners, safe (bomb + hide with any soft blocks, no enemy
           within 6 cells, shut in by soft blocks), nobody dies standing still; and with P3/P4 out of the stage at
           its start (they join with Start): their spawn cells in their corners and as safe, Start brings them there;
           a one-player game the same for P2-P4 (Bomberman, P2 black / P3 red / P4 blue, the HUD's choices too);
           the start shield lasts a bomb's fuse, after joining with Start too
  music    each World 1 stage's music plays (Hudson driver), the title / save menu music, fps without input
  boss16   1-6: intro (players held, rival walks in), white -> black -> Golden, crowd / death sounds, items,
           the kick drop, victory, 1-7 next
  boss38   3-8: the Freezer Venus (asm/venus.asm: entrance, no jumps, what hurts is drawn, tornado and walls / bombs, 1 and 4 players, the queen, 11 hits), its end -> the credits roll, hold for 600 frames, return to the title
  hallfight 3-7 / 3-8 from the World 3 Hall (asm/w3fight.asm): no dark frame, every block falls in, the seats' places
  boss27   2-7: the Sun Mask (intro hold, STAGE 2-7 until it comes down, descent once the start jingle is over behind its HDMA 7 window, no
           "start" voice, no start shield, no springs, its box, the intro's blink, eyes (higher on hurt / angry faces,
           blinking with its face, death eyes from the fatal hit), winks / kisses, angry (a flame on its heart: still, a
           circle, the chase; a hit while angry: only the blink, the chase goes on), its 32 px radius, bombs it touches gone, hits, red, death, the Magnet Bomber's death
           (its tiles / colors, steps, 3 s), win, World 3, its faces in VRAM = the sheet; screenshots of every frame:
           no floor through its eye holes, eyes and face together, no face gone, its heart over its face)
  boss17   1-7: intro (players held facing up, no idle), lights out with the hole (1P and 4P: no lit lines,
           the NMI ends in the vblank), 8 hits, red below half,
           death explosions, victory, mode $1C
           (1-6 and 1-7, on foot and with every seat on a Louie from the stage before: while an intro holds the
           players each one faces up in its stand / riding pose, its Louie too, never SB5's idle)
  chameleons 1-3 with 4 players on Louies (2 sets of characters): every chameleon drawn every frame (frog,
           copy of a player, changing), >= 50 fps
  fx       SB6's items (icons, colors, the border's blink, Full Fire without border, search bomb icon), explosions
           (flame tiles, fire colors), bombs (pictures, blues, on screen) and egg (pictures, colors, its idle loop
           and timing); every stage: a pierce bomb's flames in the normal colors, the HUD's colors (CGRAM 0-31)
           unchanged meanwhile, then the pause menu (opens, same colors / tiles / map as without a bomb) and resume
  hud      SB6's HUD (features/hud.py): every stage's HUD lines on screen = each seat's stats (fire, speed, bombs,
           bomb type, power-ups) and the lives, the clock stopped (no time up), >= 50 fps; 1-1: items picked up change
           the cells, P3/P4 out of the stage: empty blocks until they join; the heads of the characters / colors chosen
           (4 sets), the HUD during and after the pause menu; every stage again with 4 other characters / colors
           (all 9 characters over World 1) and every seat given items; every stage, on foot and on Louies: the
           seats walk into the top row (two under the lives tab) and pass under the HUD (no sprite pixel in it)
  rules    1-1 with 4 players on each difficulty and in a Boss Rush: a dead seat back at once (EASY), out (NORMAL, HARDCORE,
           Boss Rush), back with Start for a life (HARD); everybody dead: the stage again, or GAME OVER (HARDCORE)
  modes    the title's side of them with one player (tools/modes_check.py): the difficulty page and its locks, the save file,
           lives, enemies' hits and speed, GAME OVER / CONTINUE, the whole Boss Rush on 4 difficulties (order, loadout, time,
           best times in battery RAM), every achievement / character these unlock
  wram     nothing writes the WRAM where a stage's packed data is opened ($7F:1000-$DFFF, features/unpack.py)
  wmap     every stage with a pause: RETURN TO WORLD MAP -> YES, the map's 7 stage markers drawn from the
           marker sheet (SB5 loaded it with the stage's last sprite width: 1-3 showed stage tiles); the map
           music: ZONE1 on SB1's driver (its song's samples, the move SFX), ZONE2 (R) on SB2's
  w3       the World 3 Hall (ZONE3 of the map): R stops there, closed until 2-7 is cleared (no portal / marker,
           START plays nothing), open: 3-1's portal and marker, START opens the Hall (a stage: the seats walk into the
           chosen portal on A, B goes back to the map), again once cleared; 3-2's portal chosen with right: 3-2 plays; the stages
           themselves: portal suite (3-1: w31*: cores, rain, water, flies, fps; 3-2: w32*: cores, mine cart, heat, enemies, fps)
  portal   World 1's exit portal (1-1 to 1-5): none while the middle cell holds a soft block, then SB1's portal
           there once every enemy is dead: appears (off / blank 3 frames x5, off 30), blinks on 3 / off 3, SB5's
           portal sound once, the cell becomes a portal, a player on it leads to the next stage; 1-1's clock still
           running at the portal: 1-2's enemies animate; 2-1's gate (world2.py) instead of a portal
  items    every stage hides its items (features/stage_items.py); the magnet bomb (item $0F): pulled toward a frozen
           enemy 4 cells away in each direction (not through a soft block), the item gives ability $20 and its picture
  w2       (2-4: its 5 enemies hidden in soft blocks, never drawn there, out 30 frames after the block, blinking and
           harmless 120 frames, then walking; a Blocker's soft block, a RedMech's explosion)
           (2-3: Tank / Mole colors with two Louies, riders' mine cart poses, sounds, spring under a mount, jumps that wrap)
           2-1's magnets (a bomb rolls to each from its open sides, not through a soft block) and bomb enemy (burnt,
           it becomes a lit bomb of no seat and leaves)
  louies   every Louie's Y (features/louie_abilities.py): Red stuns an enemy ahead 180 frames (its routine ours, then
           SB5's again; one punch sound) and still stuns a player; Green dashes, Pink jumps, type 4 throws the bomb ahead,
           type 5 drops one; Yellow: a row of bombs rolls together, takes a resting bomb along, stops at a soft block and
           kicks it on, SB5's soft block kick stops at a bomb and kicks it; Black: hatches out of an egg (colors, cry,
           ridden), dashes 3 cells (sound), invincible meanwhile (a flame: Louie kept; without the dash: lost), pushes an
           enemy 2 cells and stops on it; Green / Black dashes leave afterimages (every frame shown, 6 / 12 frames
           behind, below OAM 104, gone after); Red stuns and Black pushes a boss rival (1-6) and, in Battle, any
           other bomber (with its Louie), never a Normal Game teammate; 1-1 to 1-5 with 4 seats on Louies: the Yellow
           Louie's soft block kick slides to the wall, drawn as the stage's own soft block every frame, one again at its stop
  voice    SB6's stage voices (features/voice_sfx.py: 1-1 to 1-5, 1-6; 1-2 good only): "start" between the stage start jingle and
           the music, a random "good" with the clear jingle: the SFX and its key-on, every block in the ring before it
           plays and none written over an unplayed one, played to its END, no main-loop pass lost, the cornered
           sound's part B back in the ring afterwards; the cornered sound plays through part B to its end
  (every scenario: SB5's static graphics queue never writes an OBJ page a bomber / Louie / egg owns)
  screens  tools/screens_check.py (the menus and the pause in the 3 languages, a whole Battle match)
  menus    tools/menu_check.py (one player, the Normal Game menus: every accept / back sound plays to its end, each
           screen's music (stream tracks switched in place), the character selection's last confirmation shows
           before its fade, NORMAL MODE items -> their file lists and back in ~0.5 s, a file -> the stage; ~15 s)
  ach      tools/ach_check.py (achievements: TinyBomber locked in the picker, the ACHIEVEMENTS scene locked /
           unlocked as built, the cheat "kode" saves TinyBomber, LifeUp and the toast sliding down on time and on the
           screen, OPTIONS: DISCORD's QR, RESET SAVE's box (cancel, erase); ~40 s)
  demo     tools/demo_check.py (the title's attract demo: a stage of SB6 or a battle played by four COMs, then the title, the
           menus' choices as they were; a button ends it; `tools/demo_check.py all`: every stage of it)
  perf     tools/coop4_check.py (fps >= 50, Louie colors, P3/P4 colors, safe starts; ~1 min)
  rooms    tools/arena_check.py (24 made rooms, every theme and enemy cast: 4 players bombing, fps, colors, safe starts; ~1 min)
  creator  tools/creator_check.py (the stage creator: painting, checks, saving, testing, playing)
  battle   tools/battle_check.py (Battle Mode's 24 stages x 5 layouts with 4 COM: fps, safe starts, the match goes on)
  flames   tools/flame_check.py (explosions look like 1-1's on every stage; ~1 min)

The first run after a build boots each fixture once (~10 s each, in parallel) and keeps its savestate in
build/qa/states (by the ROM's sha1); later runs only play the scenarios. Run after changing the ROM (not part of
tools/build.py). Exit code 1 when a check fails; build/qa/report.txt has every check.
Env: MESEN, SB6_ROM, JOBS (parallel Mesen processes, default 6).
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qa import engine, suites as S  # noqa: E402
from sb6.features import stage_items as SI  # noqa: E402

ROOT = engine.ROOT
JOBS = int(os.environ.get("JOBS", "6"))
SLOW = {"perf", "flames", "battle"}
EXTERNAL = {"perf": ["tools/coop4_check.py"], "flames": ["tools/flame_check.py"], "menus": ["tools/menu_check.py"],
            "ach": ["tools/ach_check.py"], "demo": ["tools/demo_check.py"], "modes": ["tools/modes_check.py"], "rooms": ["tools/arena_check.py"],
            "creator": ["tools/creator_check.py"], "battle": ["tools/battle_check.py"], "screens": ["tools/screens_check.py"]}


def _jobs():
    """suite -> [(fixture, scenarios, evaluator, tag)] (one Mesen process each)."""
    out = {}
    for fx in S.CHAR_FX:
        out.setdefault("picker", []).append((fx, S.picker_scenarios(), S.picker_eval(fx)))
        sc = S.anim_scenarios()
        ev = S.anim_eval(fx)
        third = (len(sc) + 2) // 3
        for i in range(3):            # (split: three processes per start)
            part = sc[i * third:(i + 1) * third]
            out.setdefault("anims", []).append((fx, part, ev, f"{fx.name}_anims{i}"))
    out["sfx"] = [(S.FX_A, S.sfx_scenarios(), S.sfx_eval(S.FX_A))]
    out["music"] = [(S.stage_fx(st), S.music_scenarios(), S.music_eval(st)) for st in S.STAGES]
    out["music"] += [(S.stage_fx(st), S.music_pause_scenarios(st), S.music_pause_eval(st), f"s{st:02X}_mpause")
                     for st in S.PAUSE_STAGES]
    out["spawn"] = [(S.stage_fx(st), S.spawn_scenarios(), S.spawn_eval(st)) for st in S.STAGES]
    out["spawn"] += [(S.out_fx(st), S.spawn_out_scenarios(st), S.spawn_out_eval(st)) for st in S.STAGES]
    out["spawn"].append((S.FX_A, S.gameover_scenarios(), S.gameover_eval(S.FX_A), "gameover_spawn"))
    out["spawn"] += [(S.one_fx(st), S.spawn_out_scenarios(st, (1, 2, 3)), S.spawn_out_eval(st, (1, 2, 3)))
                     for st in S.STAGES]
    out["boss16"] = [(S.stage_fx(0x67), S.b16_scenarios(), S.b16_eval(None))]
    out["boss16"].append((S.out_fx(0x67), S.b16_out_scenarios(), S.b16_out_eval(None), "s67_out_boss16"))
    out["boss17"] = [(S.stage_fx(0x68), S.b17_scenarios(), S.b17_eval(None)),
                     (S.B17_1P, S.b17_dark_scenarios(), S.b17_dark_eval(None))]
    out["boss27"] = [(S.stage_fx(S.SUN_STAGE), S.b27_scenarios(), S.b27_eval(None))]
    # Separate runs keep the two credit rolls and the uninterrupted casts below Mesen's time limit.
    out["boss38"] = [(S.venus_fx(sc.name), [sc], S.b38_eval(),
                      "s6C_boss38" if sc.name == "b38" else f"s6C_{sc.name}") for sc in S.b38_scenarios()]
    out["boss27"] += [(S.stage_fx(S.SUN_STAGE), scs, S.b27_shot_eval(i), f"s6A_4p_shots{i + 1}")
                      for i, scs in enumerate(S.b27_shot_scenarios())]
    for st in (0x67, 0x68, 0x6A):
        name = {0x67: "boss16", 0x68: "boss17", 0x6A: "boss27"}[st]
        sc = {0x67: S.hold16_scenarios, 0x68: S.hold17_scenarios, 0x6A: S.hold27_scenarios}[st]()
        for fx in (S.Fixture(f"s{st:02X}_4p_hold", stage=st, ready=30), S.mount_fx(st), S.black_fx(st)):
            out[name].append((fx, sc, S.hold_eval_for(st, fx), f"{fx.name}_{name}"))
    out["fx"] = [(S.FX_A, S.fx_scenarios(), S.fx_eval(S.FX_A))]
    out["fx"] += [(S.stage_fx(st), S.chip_crossing(st), S.chip_crossing_eval(st),
                   f"s{st:02X}_chipwalk") for st in range(0x2B,0x31)]
    out["fx"].append((S.stage_fx(0x2D), S.water_probe(), S.water_eval, "s2D_waterprobe"))
    out["fx"].append((S.stage_fx(0x2F), S.igloo_scenarios(), S.igloo_eval, "s2F_igloo"))
    out["fx"].append((S.stage_fx(0x30), S.belt_scenarios(), S.belt_eval, "s30_belts"))
    out["fx"] += [(S.stage_fx(st), S.w3look_scenarios(), S.w3look_eval(st), f"s{st:02X}_w3look") for st in range(0x2D, 0x31)]
    out["fx"] += [(S.stage_fx(st), S.w3_visibility(st), S.w3_visibility_eval(st),
                   f"s{st:02X}_w3visible") for st in (*range(0x2B,0x32), 0x6C)]
    out["fx"] += [(S.stage_fx(st), S.pierce_scenarios(st), S.pierce_eval(st), f"s{st:02X}_4p_pierce") for st in S.STAGES]
    out["rules"] = [(S.stage_fx(0x0D), S.rules_scenarios(v), S.rules_eval(v), f"s0D_4p_rules_{v}") for v in S.RULES]
    out["wram"] = [(S.stage_fx(st), S.wram_scenarios(st), S.wram_eval(st), f"s{st:02X}_4p_wram") for st in S.STAGES]
    out["hud"] = [(S.stage_fx(st), S.hud_scenarios(st), S.hud_eval(st), f"s{st:02X}_4p_hud") for st in S.STAGES]
    out["hud"].append((S.out_fx(0x0D), S.hud_out_scenarios(), S.hud_out_eval, "s0D_4p_hud_out"))
    out["hud"].append((S.stage_fx(0x0D), S.hud_dead_scenarios(), S.hud_dead_eval, "s0D_4p_hud_dead"))
    out["hud"] += [(S.hud_var_fx(st), S.hud_var_scenarios(st), S.hud_var_eval(st), f"s{st:02X}_4p_hudvar") for st in S.STAGES]
    for fx in S.CHAR_FX:
        out["hud"].append((fx, S.hud_pause_scenarios(), S.hud_pause_eval, f"{fx.name}_hud_pause"))
    for st in S.STAGES:             # sprites pass under the HUD, on foot and on Louies
        for m in (False, True):
            fx = S.top_fx(st, m)
            out["hud"].append((fx, S.hud_top_scenarios(st), S.hud_top_eval(st, m), f"{fx.name}_hud_top"))
    out["chameleons"] = [(fx, S.cham_scenarios(), S.cham_eval(fx)) for fx in S.CHAM_FX]
    out["wmap"] = [(S.stage_fx(st), S.wmap_scenarios(st), S.wmap_eval(st), f"s{st:02X}_4p_wmap")
                   for st in S.PAUSE_STAGES]
    out["note"] = [(S.stage_fx(0x0D), S.note_scenarios(), S.note_eval, "s0D_note")]
    out["wmap"].append((S.stage_fx(0x0D), S.wmap_music_scenarios(), S.wmap_music_eval, "s0D_wmap_music"))
    # (a Mesen run per scenario: ~3000 frames each with every read, two of them pass its ~100 s wall-clock cap)
    out["w3"] = [(S.stage_fx(0x0D), [sc], S.w3_eval, f"s0D_w3_{sc.name}") for sc in S.w3_scenarios()]
    out["portal"] = [(S.portal_fx(st), S.portal_scenarios(st), {S.GATE_STAGE: S.gate_eval, S.HATCH_STAGE: S.hatch_eval, S.GATE3_STAGE: S.gate3_eval, S.GATE4_STAGE: S.gate4_eval, S.GATE5_STAGE: S.gate5_eval, S.GATE6_STAGE: S.gate6_eval}.get(st) or S.portal_eval(st), f"s{st:02X}_portal")
                     for st in S.PORTAL_NEXT]
    out["portal"].append((S.portal_fx(0x0D), S.clock_carry_scenarios(), S.clock_carry_eval, "s0D_clock_carry"))
    out["portal"].append((S.stage_fx(0x2B), S.w31_scenarios(), S.w31_eval, "s2B_w31"))
    out["portal"].append((S.stage_fx(0x2B), S.w31_play_scenarios(), S.w31_play_eval, "s2B_w31play"))
    out["portal"] += [(S.stage_fx(S.W32_STAGE), [sc], S.w32_eval, f"s2C_{sc.name}") for sc in S.w32_scenarios()]
    out["portal"].append((S.stage_fx(S.W32_STAGE), S.w32_fps_scenarios(), S.w32_fps_eval, "s2C_w32play"))
    for st in (0x2D, 0x2E, 0x2F, 0x30):     # 3-3 on (features/world3.py ROOM3)
        out["portal"].append((S.stage_fx(st), S.room3_scenarios(st), S.room3_eval(st), f"s{st:02X}_w3room"))
        out["portal"].append((S.stage_fx(st), S.room3_fps_scenarios(st), S.room3_fps_eval(st), f"s{st:02X}_w3play"))
        if st <= 0x30:
            out["portal"].append((S.w3_enemy_fx(st), S.w3_enemy_scenarios(st), S.w3_enemy_eval(st), f"s{st:02X}_w3foes"))
    out["portal"].append((S.stage_fx(0x2F), S.ball_scenarios(), S.ball_eval(), "s2F_ball"))
    for st in (0x31,):                     # 3-7 on (features/world3.py BOSS3): the boss's end
        out["portal"].append((S.stage_fx(st), S.boss3_scenarios(st), S.boss3_eval(st), f"s{st:02X}_boss3"))
    for st in (0x31, S.VENUS_STAGE):
        out["hallfight"] = out.get("hallfight", []) + [(S.stage_fx(0x2B), S.hallfight_scenarios(st), S.hallfight_eval(st), f"s2B_hallfight{st:02X}")]
    out["spawn"].append((S.SHIELD_FX, S.shield_scenarios(), S.shield_eval, "s0D_shield"))
    out["spawn"].append((S.out_fx(0x0D), S.shield_rejoin_scenarios(), S.shield_rejoin_eval, "s0D_shield_rejoin"))
    out["items"] = [(S.stage_fx(st), S.items_scenarios(), S.items_eval(st), f"s{st:02X}_4p_items")
                    for st in SI.ITEMS]
    out["w2"] = [(S.portal_fx(0x1C), S.w2_scenarios(), S.w2_eval, "s1C_w2"),
                 (S.voice_fx(0x26), S.start26_scenarios(), S.start26_eval, "s26_start"),
                 (S.voice_fx(0x26), S.end26_scenarios(), S.end26_eval, "s26_end"),
                 (S.w24_fx(), S.w24_scenarios(), S.w24_eval, "s27_w24"),
                 (S.w25_fx(), S.w25_scenarios(), S.w25_eval, "s25_w25"),
                 (S.portal_fx(0x23), S.gur_scenarios(), S.gur_eval, "s23_w2"),
                 (S.portal_fx(0x23), S.flame_scenarios(), S.flame_eval, "s23_flame"),
                 (S.PO_FX, S.po_far_scenarios(), S.po_far_eval, "s24_poyo_far"),
                 (S.out_fx(S.PO_STAGE), S.poyo_scenarios(), S.poyo_eval, "s24_poyo"),
                 (S.PO_FX, S.poyo_ride_scenarios(), S.poyo_ride_eval, "s24_poyo_ride"),
                 (S.PO_FX, S.po_ride_anim_scenarios(), S.po_ride_anim_eval, "s24_poyo_poses"),
                 (S.PO_FX, S.po_look_scenarios(), S.po_look_eval, "s24_poyo_look"),
                 (S.PO_LOUIE_FX, S.po_louie_scenarios(), S.po_louie_eval, "s24_poyo_louies"),
                 (S.PO_LOUIE_FX, S.po_spring_scenarios(), S.po_spring_eval, "s24_poyo_spring"),
                 (S.PO_FX, S.po_spring_scenarios()[1:], S.po_jump_eval, "s24_poyo_jump"),
                 (S.PO_MIX_FX[1], S.po_spring_scenarios()[1:], S.po_jump_eval, "s24_louie_jump")] + [
                 (f, S.po_mix_scenarios(), S.po_mix_eval(f.mounts, f in S.PO_MIX_FX), f.name) for f in S.PO_MIX_FX + S.PO_NEXT_FX] + [
                 (f, S.po_sfx_scenarios(400 if f.stage in (0x68, S.SUN_STAGE, S.VENUS_STAGE, 0x31) else 0, f.stage in (S.SUN_STAGE, S.VENUS_STAGE),
                                                3 if f.stage in (0x26, S.SUN_STAGE, S.VENUS_STAGE) else 1, f.stage in (0x26, 0x31),
                                                f.stage in (0x10, 0x11, 0x25, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30)), S.po_sfx_eval(f.stage), f"{f.name}_sfx") for f in S.PO_SFX_FX]
    out["items"].append((S.FX_A, S.magnet_scenarios(), S.magnet_eval(S.FX_A), f"{S.FX_A.name}_magnet"))
    for st in S.MAG_RIVALS:
        out["items"].append((S.stage_fx(st), S.magnet_rival_scenarios(st), S.magnet_rival_eval(st), f"s{st:02X}_magnet"))
    out["items"].append((S.LA_FX, S.magnet_louie_scenarios(), S.magnet_louie_eval, "s0D_la_magnet"))
    out["louies"] = [(S.LA_FX, S.louie_scenarios_a(), S.louie_eval("a")), (S.LB_FX, S.louie_scenarios_b(), S.louie_eval("b")),
                     (S.FX_A, S.louie_egg_scenarios(), S.louie_egg_eval(), f"{S.FX_A.name}_louie_egg")]
    out["louies"].append((S.LR_FX, S.louie_rival_scenarios(), S.louie_rival_eval(None), "s67_louie_rival"))
    out["louies"].append((S.LA_FX, S.louie_battle_scenarios(), S.louie_rival_eval(None), "s0D_louie_battle"))
    out["louies"] += [(S.yellow_kick_fx(st), S.yellow_kick_scenarios(st), S.yellow_kick_eval(st), f"s{st:02X}_yellow_kick")
                      for st in S.PORTAL_NEXT if st != S.HATCH_STAGE]     # (SB5: no kick in the furnace, $C4:577D)
    from sb6.features import voice_sfx, crowd
    b_lo = crowd.HIGH_LO - len(S._part_b())
    out["voice"] = []
    for st in voice_sfx.STAGES:
        plan = S.voice_plan(st)
        ring = (plan["ring"], plan["ring"] + 9 * plan["nr"] - 1)
        out["voice"].append((S.voice_fx(st), S.voice_start_scenarios(ring, st), S.voice_eval("start", st, f"s{st:02X}_voice_start"),
                             f"s{st:02X}_voice_start"))
        if st == 0x67:                   # 1-6: no clear jingle (the next duel / the boss victory music); the intro
            # holds the seats until the rival is in
            fx = S.Fixture(f"s{st:02X}_4p_r700", stage=st, ready=700)
            out["voice"].append((fx, S.corner_scenarios(b_lo), S.corner_eval(st, f"s{st:02X}_voice_corner"),
                                 f"s{st:02X}_voice_corner"))
            continue
        if st not in S.WORLD3:           # (3-1: its cores end it, no clear jingle; its clip 5 = the Bubble Chip's
            out["voice"].append((S.portal_fx(st), S.voice_clear_scenarios(st, ring),     # crash: portal's w31)
                                 S.voice_eval("clear", st, f"s{st:02X}_voice_clear"), f"s{st:02X}_voice_clear"))
        if not plan.get("good_only"):    # (1-2: its song takes B's ARAM, the cornered sound plays part A only)
            out["voice"].append((S.portal_fx(st), S.corner_scenarios(b_lo), S.corner_eval(st, f"s{st:02X}_voice_corner"),
                                 f"s{st:02X}_voice_corner"))
    end = S.voice_plan(voice_sfx.END_KEY)
    for st in voice_sfx.END_STAGES:      # the boss stages' end: "good" with the boss clear jingle
        out["voice"].append((S.stage_fx(st),
                             S.voice_end_scenarios(st, (end["ring"], end["ring"] + 9 * end["nr"] - 1)),
                             S.voice_eval("end", st, f"s{st:02X}_voice_end"), f"s{st:02X}_voice_end"))
    norm = {}
    for name, js in out.items():
        norm[name] = [(j[0], j[1], j[2], j[3] if len(j) > 3 else f"{j[0].name}_{name}") for j in js]
    return norm


def _boot_values(msgs):
    vals = {}
    for m in msgs:
        f = m.split()
        if f[0] == "V" and len(f) > 3:
            vals[f[2]] = bytes.fromhex(f[3])
    return vals


def _external(cmd):
    t = time.time()
    p = subprocess.run([sys.executable] + cmd, cwd=ROOT, capture_output=True, text=True)
    res = S.Result()
    for line in p.stdout.splitlines():
        if line.strip():
            res.ok(line.strip()[:60], " FAIL " not in f" {line} ", line.strip())
    if p.returncode and all(ok for _, ok, _ in res):
        res.ok(" ".join(cmd), False, (p.stderr or p.stdout)[-400:])
    return res, time.time() - t


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    verbose = "-v" in sys.argv
    jobs = _jobs()
    names = list(jobs) + list(EXTERNAL)
    if "--list" in sys.argv:
        print(__doc__.split("Suites")[1].split("The first run")[0])
        return
    if args == ["all"]:
        want = names
    else:
        want = args or [n for n in names if n not in SLOW]
    bad_names = [n for n in want if n not in names]
    if bad_names:
        sys.exit(f"unknown suite(s) {bad_names}; --list")
    if not os.path.exists(engine.ROM):
        sys.exit(f"no ROM {engine.ROM}: python tools/build.py")
    t0 = time.time()
    todo = [(n, j) for n in want if n in jobs for j in jobs[n]]
    only = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--tag=")]
    if only:                               # (--tag=TEXT: only the runs whose tag holds TEXT)
        todo = [(n, j) for n, j in todo if any(o in (j[3] if len(j) > 3 else j[0].name) for o in only)]
    # 1. fixtures without a savestate of this ROM: boot them once (parallel)
    sha = engine.rom_sha1()
    sdir = os.path.join(engine.OUT, "states")
    for f in os.listdir(sdir) if os.path.isdir(sdir) else []:
        if not f.startswith(sha):          # savestates of older ROMs
            os.remove(os.path.join(sdir, f))
    fixtures = {j[0].name: j[0] for _, j in todo}
    need = [fx for fx in fixtures.values()
            if not os.path.exists(engine.state_path(fx))]
    if need:
        engine.fresh_sram()
        print(f"booting {len(need)} fixture(s): {', '.join(f.name for f in need)}", flush=True)
        with ThreadPoolExecutor(JOBS) as ex:
            list(ex.map(lambda fx: engine.run(fx, [], tag=f"{fx.name}_boot"), need))
    # 2. the scenarios
    results = {}

    def one(item):
        name, (fx, scs, ev, tag) = item
        t = time.time()
        logs, msgs = engine.run(fx, scs, tag=tag)
        boot = _boot_values(msgs)
        missing = [s.name for s in scs if s.name not in logs]
        if missing:
            r = S.Result()
            r.ok(f"{tag}: scenarios ran", False, f"missing {missing} (Mesen stopped? build/qa/{tag}.log)")
            return name, r, time.time() - t
        try:
            r = ev(logs, boot, tag) if ev.__code__.co_argcount == 3 else ev(logs, boot)
            hits = [(n, c) for n, l in logs.items() for c in l.clobber]
            r.ok(f"{tag}: no static graphics written over a bomber's / Louie's / egg's page", not hits,
                 ", ".join(f"{n} k{k} page {pg} (owner ${o:02X}) VRAM ${v:04X}" for n, (k, pg, o, v) in hits[:4]))
        except Exception as e:      # an evaluator bug must not hide the other suites
            import traceback
            r = S.Result()
            r.ok(f"{tag}: evaluation", False, traceback.format_exc(limit=3)[-600:])
        return name, r, time.time() - t

    ext = [n for n in want if n in EXTERNAL]
    with ThreadPoolExecutor(JOBS) as ex:
        futs = [ex.submit(one, it) for it in todo]
        for f in futs:
            name, r, dt = f.result()
            results.setdefault(name, []).extend(r)
    for n in ext:                   # one at a time: each starts its own Mesens (all at once took 14, the PC's memory)
        r, dt = _external(EXTERNAL[n])
        results.setdefault(n, []).extend(r)
    # 3. report
    lines, fails, total = [], 0, 0
    for name in want:
        res = results.get(name, [])
        nb = sum(1 for _, ok, _ in res if not ok)
        fails += nb
        total += len(res)
        lines.append(f"== {name}: {len(res) - nb}/{len(res)} ok")
        for check, ok, detail in res:
            if verbose or not ok:
                lines.append(f"  {'ok  ' if ok else 'FAIL'}  {check}" + (f"  ({detail})" if detail else ""))
    full = []
    for name in want:
        for check, ok, detail in results.get(name, []):
            full.append(f"{name:7} {'ok  ' if ok else 'FAIL'}  {check}  {detail}")
    os.makedirs(engine.OUT, exist_ok=True)
    with open(os.path.join(engine.OUT, "report.txt"), "w") as h:
        h.write("\n".join(full) + "\n")
    print("\n".join(lines))
    print(f"{total - fails}/{total} checks ok, {fails} failed, {time.time() - t0:.0f} s  (build/qa/report.txt)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
