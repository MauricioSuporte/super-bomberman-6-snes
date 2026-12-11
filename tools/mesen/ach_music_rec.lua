-- Records the achievements scene's music (title -> ACHIEVEMENTS): S-DSP writes from 60 frames after the scene is lit,
-- for tools/spc_render.py. Env: REC_OUT (prefix: .log / .aram / .dsp), REC_FRAMES (frames to record), REC_SKIP (optional:
-- log only from that frame, a second part to join after the first: the testrunner stops at ~100 s).
local OUT = os.getenv("REC_OUT")
local FRAMES = tonumber(os.getenv("REC_FRAMES") or "2900")
local SKIP = tonumber(os.getenv("REC_SKIP") or "0")
local W = emu.memType.snesWorkRam
local function r(a) return emu.read(a, W) end
local F, input, hold, phase, t = 0, nil, 0, 0, 0
local lines, on = {}, false
emu.addEventCallback(function() if input then local x = {} x[input] = true emu.setInput(x, 0) end end, emu.eventType.inputPolled)
local function hook() emu.addMemoryCallback(function(a, v)
  if on then lines[#lines + 1] = string.format("W %d %02X %02X", emu.getState()["spc.cycle"], emu.read(0xF2, emu.memType.spcMemory), v) end
end, emu.callbackType.write, 0xF3, 0xF3, emu.cpuType.spc, emu.memType.spcMemory) end
local function press(b) input = b hold = 6 end
emu.addEventCallback(function()
  F = F + 1
  if hold > 0 then hold = hold - 1 if hold == 0 then input = nil end end
  if phase == 0 and F > 800 and r(0x1031) == 2 and r(0x1036) == 0 and hold == 0 and F % 30 == 0 then
    if r(0x1032) ~= 1 then press("down") else press("a") phase = 1 end
  elseif phase == 1 and r(0x1031) == 0x0B and r(0x1FDA0) == 1 and r(0x0300) == 0x0F then
    t = t + 1
    if t == 60 then
      local q = {} for i = 0, 65535 do q[#q + 1] = string.char(emu.read(i, emu.memType.spcRam)) end
      local h = io.open(OUT .. ".aram", "wb") h:write(table.concat(q)) h:close()
      q = {} for i = 0, 127 do q[#q + 1] = string.char(emu.read(i, emu.memType.spcDspRegisters)) end
      h = io.open(OUT .. ".dsp", "wb") h:write(table.concat(q)) h:close()
      lines[1] = (SKIP > 0 and "# part from " .. SKIP .. " " or "START ") .. emu.getState()["spc.cycle"]
      on = true phase = 2 t = 0
      if SKIP == 0 then hook() end
    end
  elseif phase == 2 then
    t = t + 1
    if SKIP > 0 and t == SKIP then hook() end
    if t >= FRAMES then
      local h = io.open(OUT .. ".log", "w") h:write(table.concat(lines, "\n"), "\n") h:close() emu.stop(0)
    end
  end
  if F > 9000 then local h = io.open(OUT .. ".log", "w") h:write("E timeout phase " .. phase) h:close() emu.stop(1) end
end, emu.eventType.endFrame)
