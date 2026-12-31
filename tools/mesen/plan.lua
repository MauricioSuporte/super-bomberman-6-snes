-- Plan runner (tools/modes_check.py): a list of steps drives the pads and the memory, screenshots and logs.
-- env: PLAN (file, one step a line), SB6_OUT (log path), SHOTS (screenshot prefix, optional), SRAM0 (hex written over battery
-- RAM $7F00.. before the boot, optional; everything else starts blank).
-- steps: press <button> [frames] | wait <n> | until <addr> <mask> <value> <limit> <name> (M8; fails the plan after limit)
--   poke <addr> <hex bytes> | get <name> <addr> <n> | sram <name> <offset> <n> | spoke <offset> <hex> | shot <name>
--   hold <button|none> | watch <addr> <n> (a line "V f hex" whenever it changes) | pads <seat> <hex held> (P1-P4 injected)
--   vram <name> <word> <n bytes> | fill <addr> <hex size> (a pattern) | chk <name> <addr> <hex size> (its pages written since)
-- addresses: $7E / $7F long. log: "S f step" as each step starts, "G name hex", "E f ok" / "E f stuck <name>".
local OUT = os.getenv("SB6_OUT")
local SHOTS = os.getenv("SHOTS")
local log = {}
local function L(s) log[#log + 1] = s end
local W, SR, VR = emu.memType.snesWorkRam, emu.memType.snesSaveRam, emu.memType.snesVideoRam
local function off(a) a = tonumber(a, 16) return a >= 0x7E0000 and a - 0x7E0000 or a end
local function rd(a) return emu.read(a, W) end
local function fin(msg)
  L(msg)
  local h = io.open(OUT, "w") h:write(table.concat(log, "\n"), "\n") h:close() emu.stop(0)
end
local function unhex(s) local t = {} for b in s:gmatch("%x%x") do t[#t + 1] = tonumber(b, 16) end return t end
local function hexof(mem, a, n) local t = {} for i = 0, n - 1 do t[#t + 1] = string.format("%02X", emu.read(a + i, mem)) end return table.concat(t) end
local plan = {}
for line in io.lines(os.getenv("PLAN")) do
  local t = {} for w in line:gmatch("%S+") do t[#t + 1] = w end
  if #t > 0 then plan[#plan + 1] = t end
end
local F, pi, wait, input, hold = 0, 1, 0, nil, nil
local watch, lastw = nil, nil
local seats = {}
-- the battery RAM as a new cartridge (SB5 and asm/modes.asm set theirs up again), then SRAM0
for i = 0, 0x1FF do emu.write(i, 0, SR) end
for i = 0x1F00, 0x1FBF do emu.write(i, 0, SR) end
local s0 = os.getenv("SRAM0")
if s0 then for i, b in ipairs(unhex(s0)) do emu.write(0x1F00 + i - 1, b, SR) end end
emu.addEventCallback(function()
  local t = {}
  if input then t[input] = true end
  if hold then t[hold] = true end
  emu.setInput(t, 0)
end, emu.eventType.inputPolled)
emu.addMemoryCallback(function()        -- the end of SB5's pad reader: seats' held actions / directions (Mesen has no multitap here)
  for s, v in pairs(seats) do emu.write(0x2C + s, v, W) end
end, emu.callbackType.exec, 0xC00AF9, 0xC00AF9, emu.cpuType.snes)
local press_left, gap = 0, 0
emu.addEventCallback(function()
  F = F + 1
  if watch then
    local h = hexof(W, watch[1], watch[2])
    if h ~= lastw then L("V " .. F .. " " .. h) lastw = h end
  end
  if press_left > 0 then
    press_left = press_left - 1
    if press_left == 0 then input = nil gap = 4 end
    return
  end
  if gap > 0 then gap = gap - 1 return end
  if wait > 0 then wait = wait - 1 return end
  while true do
    local s = plan[pi]
    if not s then return fin("E " .. F .. " ok") end
    local k = s[1]
    if not s.t then s.t = F L("S " .. F .. " " .. table.concat(s, " ")) end
    if k == "press" then input = s[2] press_left = tonumber(s[3] or 3) pi = pi + 1 return
    elseif k == "wait" then wait = tonumber(s[2]) pi = pi + 1 return
    elseif k == "until" then
      if rd(off(s[2])) & tonumber(s[3], 16) == tonumber(s[4], 16) then pi = pi + 1
      elseif F - s.t > tonumber(s[5]) then
        if SHOTS then local h = io.open(SHOTS .. "stuck.png", "wb") h:write(emu.takeScreenshot()) h:close() end
        return fin("E " .. F .. " stuck " .. (s[6] or "?") .. " value " .. rd(off(s[2])))
      else return end
    else
      if k == "poke" then for i, b in ipairs(unhex(s[3])) do emu.write(off(s[2]) + i - 1, b, W) end
      elseif k == "spoke" then for i, b in ipairs(unhex(s[3])) do emu.write(tonumber(s[2], 16) + i - 1, b, SR) end
      elseif k == "get" then L("G " .. s[2] .. " " .. hexof(W, off(s[3]), tonumber(s[4])))
      elseif k == "sram" then L("G " .. s[2] .. " " .. hexof(SR, tonumber(s[3], 16), tonumber(s[4])))
      elseif k == "fill" then local a = off(s[2]) for i = a, a + tonumber(s[3], 16) - 1 do emu.write(i, (i * 7 + (i >> 8)) & 0xFF, W) end
      elseif k == "chk" then local a, t, run = off(s[3]), {}, nil    -- 256-byte pages of a filled area written since
        for pg = a, a + tonumber(s[4], 16) - 1, 256 do
          local d = false
          for i = pg, pg + 255 do if rd(i) ~= (i * 7 + (i >> 8)) & 0xFF then d = true break end end
          if d then t[#t + 1] = string.format("%03X", pg >> 8) end
        end
        L("G " .. s[2] .. " " .. #t .. " pages: " .. table.concat(t, " "))
      elseif k == "vram" then L("G " .. s[2] .. " " .. hexof(VR, 2 * tonumber(s[3], 16), tonumber(s[4])))
      elseif k == "pc" then local st = emu.getState() L(string.format("G pc %02X%04X spc %04X q %04X %04X", st["cpu.k"], st["cpu.pc"], st["spc.pc"] or 0, rd(0x355) + 256 * rd(0x356), rd(0x357) + 256 * rd(0x358)))
      elseif k == "stack" then local sp = emu.getState()["cpu.sp"] L("G stack " .. hexof(W, sp + 1, 24))
      elseif k == "shot" then if SHOTS then local h = io.open(SHOTS .. s[2] .. ".png", "wb") h:write(emu.takeScreenshot()) h:close() end
      elseif k == "hold" then hold = s[2] ~= "none" and s[2] or nil
      elseif k == "pads" then seats[tonumber(s[2])] = s[3] ~= "off" and tonumber(s[3], 16) or nil
      elseif k == "watch" then watch = {off(s[2]), tonumber(s[3])} lastw = nil
      end
      pi = pi + 1
    end
  end
end, emu.eventType.endFrame)
