-- One arena (asm/arena.asm) in Mesen: boots, goes through the Battle menus with two pads, replaces the stage chosen by mode $74
-- with ARENA = "stage,layout" (0-based) in !AR, then writes screenshots and a line of checks.
-- AT = "seat,cell ..." holds seats on cells (hex, $16AA's; "seat,cell@frame": put there once), WATCH = "addr,n ..." (hex, WRAM offsets) logs bytes with each picture
-- env: SB6_OUT (prefix), ARENA, SHOTS (stage frames, "200,400")
local OUT, ST, LAY = os.getenv("SB6_OUT"), string.match(os.getenv("ARENA") or "0,0", "(%d+),(%d+)")
local SHOTS = {} for t in string.gmatch(os.getenv("SHOTS") or "260", "%d+") do SHOTS[tonumber(t)] = true end
local last = 0 for k in pairs(SHOTS) do if k > last then last = k end end
local WR = emu.memType.snesWorkRam
local function r(a) return emu.read(a, WR) end
local f, s0, held = 0, nil, nil
local function log(s) local h = io.open(OUT .. ".txt", "a") h:write(s, "\n") h:close() end
os.remove(OUT .. ".txt")
emu.addEventCallback(function() if held then local t = {} t[held] = true emu.setInput(t, 0) end end, emu.eventType.inputPolled)
emu.addMemoryCallback(function()                       -- pad 2 = pad 1
  for _, a in ipairs({0x2C, 0x31, 0x36, 0x3B}) do emu.write(a + 1, r(a), WR) end
end, emu.callbackType.exec, 0xC00AF9, 0xC00AF9)
local function mode(a, v)
  if f > 700 and v >= 0x74 and v < 0xA8 and (r(0x1031) == 4 or s0) then
    if os.getenv("SONG") then emu.write(0x1EFD8, tonumber(os.getenv("SONG")), WR) end     -- (SONG = 1-6: the Battle menu's MUSIC)
    emu.write(0x1EF80, tonumber(ST), WR) emu.write(0x1EF81, tonumber(LAY), WR)
    if os.getenv("FIVE") then emu.write(0x1EFB6, 1, WR) end      -- (FIVE: a fifth seat, COM)
    if not s0 then s0 = f end
    return 0x74
  end
end
-- DSPLOG = frame: every S-DSP write from there into OUT.log, the ARAM / S-DSP then into OUT_aram.bin / _dsp.bin (tools/spc_render.py)
local dsplog, lines = tonumber(os.getenv("DSPLOG") or ""), nil
local function startlog()
  local t = {} for i = 0, 65535 do t[#t + 1] = string.char(emu.read(i, emu.memType.spcRam)) end
  local h = io.open(OUT .. "_aram.bin", "wb") h:write(table.concat(t)) h:close()
  t = {} for i = 0, 127 do t[#t + 1] = string.char(emu.read(i, emu.memType.spcDspRegisters)) end
  h = io.open(OUT .. "_dsp.bin", "wb") h:write(table.concat(t)) h:close()
  lines = {string.format("START %d", emu.getState()["spc.cycle"])}
end
if dsplog then emu.addMemoryCallback(function(a, v)
  if lines then lines[#lines + 1] = string.format("W %d %02X %02X", emu.getState()["spc.cycle"], emu.read(0xF2, emu.memType.spcMemory), v) end
end, emu.callbackType.write, 0xF3, 0xF3, emu.cpuType.spc, emu.memType.spcMemory) end
for _, b in ipairs({0x001031, 0x7E1031}) do emu.addMemoryCallback(mode, emu.callbackType.write, b, b) end
emu.addEventCallback(function()
  f = f + 1
  if f > 9000 then log("timeout mode " .. r(0x1031)) emu.stop(1) return end
  if not s0 then
    if f < 700 then return end
    local m, k = r(0x1031), f % 60
    if m == 2 and r(0x1036) == 5 and r(0x1032) ~= 1 then held = k < 4 and "down" or nil
    else held = k < 4 and ((f // 60) % 2 == 0 and "a" or "start") or nil end
    return
  end
  held = nil
  if r(0x1F002) == 1 then s0 = s0 + 1 end                -- (a round's countdown holds everything: asm/battle_round.asm)
  local k = f - s0
  if k == dsplog then startlog() end
  if lines and k >= last then local h = io.open(OUT .. ".log", "w") h:write(table.concat(lines, "\n"), "\n") h:close() end
  if k > 300 then
    for a, c, t in string.gmatch(os.getenv("AT") or "", "(%d),(%x+)@?(%d*)") do
     if t == "" or (k >= tonumber(t) and k < tonumber(t) + 24) then
local o, seat = r(0x17FA + tonumber(a)), tonumber(c, 16)
      if o ~= 0xFF then
        local function ww(q, v) emu.write(q, v & 255, WR) emu.write(q + 1, v >> 8 & 255, WR) end
        ww(0x055F + o, (seat & 15) * 16 - r(0x1D3B)) ww(0x05BF + o, (seat >> 4) * 16 - (r(0x1D3D) | r(0x1D3E) << 8))
      end
     end
    end
  end
  if k > 330 then for c in string.gmatch(os.getenv("CLEAR") or "", "%x+") do            -- (CLEAR = cells kept without soft blocks)
    c = 0x1052 + tonumber(c, 16) if r(c) & 0x30 == 0x30 then emu.write(c, 0, WR) end
  end end
  if k >= 420 then                                       -- main loop passes a second ($69), the worst one
    fps = fps or {} calm = calm or 420
    if r(0x1031) ~= 0x74 or r(0x300) ~= 0x0F then calm = k + 240 fps = {} end      -- (between two rounds nothing is measured)
    if k >= calm then fps[k] = r(0x69) end
    if fps[k] and fps[k - 60] then local v = (fps[k] - fps[k - 60]) & 255 if v < (worst or 99) then worst, at = v, k end tot, num = (tot or 0) + v, (num or 0) + 1 end
  end
  local hb, h0, h1 = string.match(os.getenv("HOLD") or "", "(%a+),(%d+),(%d+)")                       -- (HOLD = "left,300,400": P1's pad)
  held = os.getenv("DROP") and k >= tonumber(os.getenv("DROP")) and k < tonumber(os.getenv("DROP")) + 4 and "a" or nil   -- (DROP = frame: P1's bomb)
  if hb and k >= tonumber(h0) and k < tonumber(h1) then held = hb end
  for a, v, t in string.gmatch(os.getenv("POKE") or "", "(%x+)=(%x+)@(%d+)") do     -- (POKE = "addr=value@frame ...", hex, WRAM)
    if k == tonumber(t) then emu.write(tonumber(a, 16), tonumber(v, 16), emu.memType.snesWorkRam) end
  end
  if SHOTS[k] then
    local h = io.open(OUT .. "_" .. k .. ".png", "wb") h:write(emu.takeScreenshot()) h:close()
    local soft, x = 0, {}
    for c = 0, 207 do if emu.read(0x1052 + c, WR) & 0x30 == 0x30 then soft = soft + 1 end end
    for i = 0, 4 do x[#x + 1] = string.format("%X,%X", (r(0x182A + i) + 8) >> 4, (r(0x1872 + i) + 8) >> 4) end
    for a, n in string.gmatch(os.getenv("WATCH") or "", "(%x+),(%d+)") do
      local t = {} for i = 0, tonumber(n) - 1 do t[#t + 1] = string.format("%02X", emu.read(tonumber(a, 16) + i, WR)) end
      log(a .. ": " .. table.concat(t, " "))
    end
    if os.getenv("PC") then local t = emu.getState() log(string.format("PC %02X:%04X X %X Y %X", t["cpu.k"], t["cpu.pc"], t["cpu.x"], t["cpu.y"])) end
    log(string.format("k %d mode %02X soft %d left %d seats %s", k, r(0x1031), soft, r(0x0E1F), table.concat(x, " ")))
  end
  if k >= last then log(string.format("fps worst %s at %s mean %.1f", worst, at, (tot or 0) / (num or 1))) emu.stop(0) end
end, emu.eventType.endFrame)
