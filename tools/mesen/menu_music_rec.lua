-- Records a menu's Hudson song (tools/compose_menus.py): title -> players count -> character selection (REC_SCREEN=save)
-- or title -> Battle Mode's menu (REC_SCREEN=battle): S-DSP writes from the song's upload (asm/title_music.asm menu_song) on,
-- for tools/spc_render.py. Env: REC_OUT (prefix: .log / .aram / .dsp), REC_FRAMES (frames to record), REC_SKIP (log only from that
-- frame: a second part to join after the first, the testrunner stops at ~100 s).
local OUT, BATTLE = os.getenv("REC_OUT"), os.getenv("REC_SCREEN") == "battle"
local RUSH = os.getenv("REC_SCREEN") == "rush"      -- (the Boss Rush's: the Normal Game's screens with $7F:FCA3 = 1)
local FRAMES = tonumber(os.getenv("REC_FRAMES") or "3600")
local SKIP = tonumber(os.getenv("REC_SKIP") or "0")
local W = emu.memType.snesWorkRam
local function r(a) return emu.read(a, W) end
local F, input, hold, t, next = 0, nil, 0, 0, 0
local lines, on = {}, false
emu.addEventCallback(function() if input then emu.setInput({[input] = true}, 0) end end, emu.eventType.inputPolled)
local function hook()
  emu.addMemoryCallback(function(a, v)
      lines[#lines + 1] = string.format("W %d %02X %02X", emu.getState()["spc.cycle"], emu.read(0xF2, emu.memType.spcMemory), v)
  end, emu.callbackType.write, 0xF3, 0xF3, emu.cpuType.spc, emu.memType.spcMemory)
end
local function press(b) input = b hold = 6 next = F + 40 end
emu.addEventCallback(function()
  F = F + 1
  if hold > 0 then hold = hold - 1 if hold == 0 then input = nil end end
  if on then
    t = t + 1
    if SKIP > 0 and t == SKIP then hook() end
    if t >= FRAMES then
      local h = io.open(OUT .. ".log", "w") h:write(table.concat(lines, "\n"), "\n") h:close() emu.stop(0)
    end
    return
  end
  if RUSH and F > 400 then emu.write(0x1FCA3, 1, W) end
  if r(0x019C) == 1 then
    local q = {} for i = 0, 65535 do q[#q + 1] = string.char(emu.read(i, emu.memType.spcRam)) end
    local h = io.open(OUT .. ".aram", "wb") h:write(table.concat(q)) h:close()
    q = {} for i = 0, 127 do q[#q + 1] = string.char(emu.read(i, emu.memType.spcDspRegisters)) end
    h = io.open(OUT .. ".dsp", "wb") h:write(table.concat(q)) h:close()
    lines[1] = (SKIP > 0 and "# part from " .. SKIP .. " " or "START ") .. emu.getState()["spc.cycle"]
    on = true
    if SKIP == 0 then hook() end
  elseif F > 800 and r(0x1031) == 2 and hold == 0 and F >= next then
    local menu, item = r(0x1036), r(0x1032)
    if menu == 5 and BATTLE and item ~= 1 then press("down") else press("a") end
  end
  if F > 4000 then local h = io.open(OUT .. ".log", "w") h:write("E timeout") h:close() emu.stop(1) end
end, emu.eventType.endFrame)
