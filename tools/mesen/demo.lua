-- The title's attract demo (tools/demo_check.py). env: SB6_OUT (log), SEED (the battery's word before it starts: even = a stage of
-- Worlds 1-3 next, odd = Battle), FORCE (hex mode: that stage), PRESS (frames after the picture is on: Start pressed)
local WR = emu.memType.snesWorkRam
local H = io.open(os.getenv("SB6_OUT"), "w")
local seed, force, press = tonumber(os.getenv("SEED") or "0"), tonumber(os.getenv("FORCE") or "", 16), tonumber(os.getenv("PRESS") or "")
local f, lit, hit, pad, over = 0, 0, false, false, nil
local function r(a) return emu.read(a, WR) end
local function picks() local t = {} for a = 0x1FF01, 0x1FF0D do t[#t + 1] = string.format("%02X", r(a)) end for a = 0x1EFB0, 0x1EFD9 do t[#t + 1] = string.format("%02X", r(a)) end return table.concat(t) end
emu.addMemoryCallback(function()
  if r(0x1F0A8) == 0xD1 and force and not hit then hit = true emu.write(0x1031, force, WR) end
  H:write(string.format("gate %d %02X %02X\n", f, r(0x1F0A8), r(0x1031)))
end, emu.callbackType.exec, 0xC0313F, 0xC0313F, emu.cpuType.snes, emu.memType.snesMemory)
emu.addEventCallback(function() emu.setInput({start = pad or nil}, 0) end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  f = f + 1
  if f == 800 then
    emu.write(0x307F62, seed & 255, emu.memType.snesDebug) emu.write(0x307F63, seed >> 8, emu.memType.snesDebug)
    H:write("before " .. picks() .. string.format(" %02X %02X\n", r(0x0129), r(0x1FCA2)))
  end
  local d = r(0x1F0A8)
  if d == 0xD2 and r(0x300) == 0x0F then
    lit = lit + 1
    if lit % 30 == 1 then
      local t = {} for i = 0, 3 do t[#t + 1] = string.format("%02X:%02X", r(0x15A2 + i), r(0x17FA + i)) end
      H:write(string.format("on %d %02X %s\n", lit, r(0x1031), table.concat(t, " ")))
    end
    pad = press ~= nil and lit >= press
  elseif d ~= 0xD2 then pad = false end
  if lit > 0 and d ~= 0xD2 and d ~= 0xD3 and r(0x1031) == 2 and not over then over = f end
  if over and f == over + 200 then
    H:write(string.format("title %d %02X b%02X\n", f, r(0x1031), r(0x300)))
    H:write("after " .. picks() .. string.format(" %02X %02X\n", r(0x0129), r(0x1FCA2))) H:close() emu.stop(0)
  elseif f > 6500 then H:write("timeout\n") H:close() emu.stop(1) end
end, emu.eventType.endFrame)
