-- Achievements (tools/ach_check.py): TinyBomber locked in the picker, the ACHIEVEMENTS scene, the cheat "kode"
-- (battery RAM, toast, LifeUp), the scene and the picker again, OPTIONS: DISCORD's QR, RESET SAVE (cancel, erase).
-- env: SB6_OUT (log path), SHOTS (screenshot path prefix, optional).
-- log: "K f name" marks, "P f button" presses, "W f tst tim toy pend flags 1036 1032 pan jbusy" when the toast /
--   panel state changes, "M f sram hex" (the block at $30:7F00, every 60 frames), "V f srcn envx pitch" voice 0
--   (the SFX voice) while it sounds, "A f hex" ARAM $DD00.. (every 30 frames), "Q f name oam" (544 bytes),
--   "C f name cgram" (512 bytes), "R f name 0313-0317" (color math shadows), "E f msg";
--   "G f name act hov cell kind stop mode" picker, "N f name 1036 1032 1037" menu, "S f name hex" SRAM $0000-$01FF;
--   SHOTS: <name>.png screenshots, <name>.vram dumps (toast).
local OUT = os.getenv("SB6_OUT") or "build/ach_check.txt"
local SHOTS = os.getenv("SHOTS")
local log = {}
local function L(s) log[#log + 1] = s end
local W, SRAM = emu.memType.snesWorkRam, emu.memType.snesSaveRam
local function r(a) return emu.read(a, W) end
local BLOCK = 0x1F00
local sram0 = nil
local function fin(code)
  if sram0 then for i = 0, #sram0 do emu.write(i, sram0[i], SRAM) end end
  local h = io.open(OUT, "w") h:write(table.concat(log, "\n"), "\n") h:close() emu.stop(code or 0)
end
local function hex(get, a, n)
  local t = {} for i = 0, n - 1 do t[#t + 1] = string.format("%02X", get(a + i)) end return table.concat(t)
end
local function shot(name)
  if not SHOTS then return end
  local png = emu.takeScreenshot()
  local h = io.open(SHOTS .. name .. ".png", "wb") h:write(png) h:close()
end
local function oam(name)
  local o = function(a) return emu.read(a, emu.memType.snesSpriteRam) end
  L(string.format("Q %d %s %s", F, name, hex(o, 0, 544)))
end

F = 0
local input, plan, pi, wait = nil, {}, 1, 0
local KONAMI = {"up", "up", "down", "down", "left", "right", "left", "right", "b", "a"}
emu.addEventCallback(function()
  if input then local t = {} t[input] = true emu.setInput(t, 0) end
end, emu.eventType.inputPolled)

local last = ""
local lastmode = -1
local function state()
  if r(0x1031) ~= lastmode then lastmode = r(0x1031) L(string.format("Y %d mode %02X 0300 %02X scn %d", F, lastmode, r(0x0300), r(0x1FDA0))) end
  local s = string.format("%d %d %d %04X %04X %d %d %d %d", r(0x1FD85), r(0x1FD86) + 256 * r(0x1FD87), (r(0x1FD97) + 128) % 256 - 128,
    r(0x1FD88) + 256 * r(0x1FD89), r(0x1FD82) + 256 * r(0x1FD83), r(0x1036), r(0x1032), r(0x1FD91), r(0x1FD8B))
  if s ~= last then L("W " .. F .. " " .. s) last = s end
end
local function idle_title()
  return r(0x1031) == 2 and r(0x1FD00) == 0xA5 and r(0x1FD01) == 0x5A and r(0x1FD02) == 4 and r(0x1FD04) == 1
end
local function press(b) plan[#plan + 1] = {"press", b} end
local function waitf(n) plan[#plan + 1] = {"wait", n} end
local function mark(n) plan[#plan + 1] = {"mark", n} end
local function until_(fn, name, limit) plan[#plan + 1] = {"until", fn, name, limit or 1200} end

local function op(...) plan[#plan + 1] = {...} end
local function item(n)              -- the menu's cursor to item n
  plan[#plan + 1] = {"item", n}
end
local function rm(a) return emu.read(a, emu.memType.snesMemory) end
local function menu(m, name) until_(function() return idle_title() and r(0x0300) == 0x0F and r(0x1036) == m end, name, 400) waitf(30) end
local function picker(name, unlocked)  -- GAME MODES -> NORMAL GAME -> 1 player -> the picker, TinyBomber's cell (2), A
  item(0) press("a") menu(5, name .. " game modes")
  op("shot", name .. "_modes")
  item(0) press("a") menu(1, name .. " players")
  item(0) press("a")
  until_(function() return r(0x1031) == 4 and rm(0x7FFC00) == 2 end, name .. " picker", 600)
  waitf(60)
  press("right") waitf(16) press("right") waitf(40)
  op("shot", name) op("pk", name)
  press("a") waitf(60)
  op("pk", name .. "_a")
  if unlocked then
    until_(function() return r(0x1031) == 3 end, name .. " save files", 400) waitf(40)
    press("b")
    until_(function() return r(0x1031) == 4 and rm(0x7FFC00) == 2 end, name .. " picker again", 600) waitf(40)
  end
  press("b") menu(0, name .. " back title")          -- (always the first menu)
end
local function scene(name)          -- ACHIEVEMENTS: the scene (mode $0B), B back to the title
  item(1) press("a")
  until_(function() return r(0x1031) == 0x0B and r(0x1FDA0) == 1 and r(0x0300) == 0x0F end, name, 400)
  waitf(30)
  op("shot", name) op("oam", name) op("cg", name)
  waitf(100)
  op("shot", name .. "_2") op("snd", name)
  press("b")
  until_(function() return idle_title() and r(0x1036) == 0 and r(0x0100) == 1 end, name .. " closed", 600)   -- its Hudson song gone, the title's stream back
  waitf(20)
  op("menu", name .. "_closed") op("snd", name .. "_closed")
end

until_(idle_title, "title idle", 1500)
waitf(60)
mark("title")
op("shot", "title") op("cg", "title") op("ppu", "title")
picker("pick_locked", false)
scene("locked")
mark("konami")
for _, b in ipairs(KONAMI) do press(b) end
until_(function() return r(0x1FD85) == 2 end, "toast in", 200)
op("oam", "toast_in")
until_(function() return r(0x1FD85) == 3 end, "toast shown", 200)
waitf(20)
op("shot", "toast") op("oam", "toast") op("vram", "toast") op("cg", "toast")
until_(function() return r(0x1FD85) == 0 end, "toast gone", 500)
waitf(10)
op("oam", "after")
scene("unlocked")
picker("pick_unlocked", true)
-- OPTIONS: DISCORD (QR), RESET SAVE (CANCEL, then RESET SAVE)
item(2) press("a") menu(3, "options")
op("shot", "options")
press("a")
until_(function() return r(0x1036) == 4 end, "qr", 200)
waitf(20)
op("shot", "qr")
press("b") menu(3, "qr closed")
op("menu", "qr_closed")
-- LANGUAGE: PORTUGUES and back to ENGLISH (battery RAM $30:7F60 = the value, then its complement)
item(1) press("a") menu(6, "languages")
item(1) press("a") waitf(40)
op("lang", "pt") op("shot", "lang_pt")
menu(3, "languages closed")                      -- (choosing one goes back to OPTIONS, drawn in it)
op("menu", "lang_closed") op("shot", "options_pt")
item(1) press("a") menu(6, "languages again")
item(0) press("a") waitf(40)
op("lang", "en")
menu(3, "languages closed again")
item(2) press("a")
until_(function() return r(0x1FD91) == 1 end, "reset box", 200)
waitf(20)
op("shot", "reset0") op("ppu", "reset0")
press("a") menu(3, "reset cancelled")
op("menu", "reset_cancel") op("ppu", "reset_cancel")
press("a")
until_(function() return r(0x1FD91) == 1 end, "reset box again", 200)
waitf(20)
press("down") waitf(20)
op("shot", "reset1")
press("a")
until_(function() return r(0x1FD82) == 0 end, "reset done", 200)
waitf(20)
op("shot", "reset2") op("sram", "reset")
menu(3, "reset closed")
op("menu", "reset_closed") op("ppu", "reset_closed") op("shot", "reset_closed")
press("b") menu(0, "options closed")
op("menu", "options_closed")
mark("end")

local hold = 0
emu.addEventCallback(function()
  F = F + 1
  if F == 1 then
    local n = emu.getMemorySize(SRAM)
    sram0 = {}
    for i = 0, n - 1 do sram0[i] = emu.read(i, SRAM) end
    for i = 0, 15 do emu.write(BLOCK + i, 0, SRAM) end
    for i = 0x30, 0x6F do emu.write(i, 0x55, SRAM) end       -- a mark in SB5's save file 1 (RESET SAVE clears it)
    L("X sram " .. n)
  end
  state()
  local v = function(a) return emu.read(a, emu.memType.spcDspRegisters) end
  if v(0x08) > 0 then L(string.format("V %d %02X %02X %04X", F, v(0x04), v(0x08), v(0x02) + 256 * v(0x03))) end
  if F % 30 == 0 then L("A " .. F .. " " .. hex(function(a) return emu.read(a, emu.memType.spcRam) end, 0xDD00, 16)) end
  if F % 60 == 0 then L("M " .. F .. " " .. hex(function(a) return emu.read(a, SRAM) end, BLOCK, 8)) end
  if hold > 0 then
    hold = hold - 1
    if hold == 8 then input = nil end
    return
  end
  local p = plan[pi]
  if not p then L("K " .. F .. " done") fin(0) return end
  if p[1] == "press" then input = p[2] hold = 12 pi = pi + 1 L("P " .. F .. " " .. p[2])
  elseif p[1] == "item" then
    if r(0x1032) == p[2] then pi = pi + 1 wait = 0
    else
      input = "down" hold = 12 L("P " .. F .. " down")
      wait = wait + 1
      if wait > 10 then L("E " .. F .. " menu item " .. p[2]) fin(1) return end
    end
  elseif p[1] == "wait" then
    wait = wait + 1
    if wait >= p[2] then wait = 0 pi = pi + 1 end
  elseif p[1] == "mark" then L("K " .. F .. " " .. p[2]) pi = pi + 1
  elseif p[1] == "shot" then shot(p[2]) pi = pi + 1
  elseif p[1] == "oam" then oam(p[2]) pi = pi + 1
  elseif p[1] == "cg" then
    L(string.format("C %d %s %s", F, p[2], hex(function(a) return emu.read(a, emu.memType.snesCgRam) end, 0, 512)))
    pi = pi + 1
  elseif p[1] == "vram" then
    if SHOTS then
      local t = {} for i = 0, 0xFFFF do t[#t + 1] = string.char(emu.read(i, emu.memType.snesVideoRam)) end
      local h = io.open(SHOTS .. p[2] .. ".vram", "wb") h:write(table.concat(t)) h:close()
    end
    pi = pi + 1
  elseif p[1] == "pk" then         -- picker: seat choosing, hover cell, seat 0's cell / kind / stop, mode
    L(string.format("G %d %s %02X %02X %02X %02X %02X %02X", F, p[2], rm(0x7FFC03), rm(0x7FFC04), rm(0x7FFC14), rm(0x7FFC20),
      rm(0x7FFC44), r(0x1031)))
    pi = pi + 1
  elseif p[1] == "menu" then L(string.format("N %d %s %02X %02X %02X", F, p[2], r(0x1036), r(0x1032), r(0x1037))) pi = pi + 1
  elseif p[1] == "lang" then L(string.format("L %d %s %02X%02X", F, p[2], rm(0x307F60), rm(0x307F61))) pi = pi + 1
  elseif p[1] == "sram" then L(string.format("S %d %s %s", F, p[2], hex(function(a) return emu.read(a, SRAM) end, 0, 0x200)))
    pi = pi + 1
  elseif p[1] == "snd" then        -- sound: $0100 (stream on), SPC PC, the envelopes of voices 1-7
    local e = {} for v = 1, 7 do e[#e + 1] = string.format("%02X", emu.read(0x10 * v + 8, emu.memType.spcDspRegisters)) end
    L(string.format("U %d %s %02X %04X %s", F, p[2], r(0x0100), emu.getState()["spc.pc"], table.concat(e)))
    pi = pi + 1
  elseif p[1] == "ppu" then L(string.format("R %d %s %s", F, p[2], hex(r, 0x313, 5))) pi = pi + 1
  elseif p[1] == "until" then
    if p[2]() then wait = 0 pi = pi + 1 L("K " .. F .. " " .. p[3])
    else
      wait = wait + 1
      if wait > p[4] then L("E " .. F .. " timeout: " .. p[3]) fin(1) return end
    end
  end
  if F > 12000 then L("E " .. F .. " too long") fin(1) end
end, emu.eventType.endFrame)
