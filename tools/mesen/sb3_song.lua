-- Super Bomberman 3 (J): plays music id SB3_ID by hand (its request routine $C0:07A1, A = id) and logs the S-DSP
-- (tools/sb3_song.py runs it). Files: SB3_OUT.txt (START / W lines, for tools/spc_render.py), .aram, .dsp
local OUT, ID = os.getenv("SB3_OUT"), tonumber(os.getenv("SB3_ID"))
local REQ = tonumber(os.getenv("SB3_REQ") or "0xC007A1")
local T0, N = 1100, tonumber(os.getenv("SB3_FRAMES") or "2400")
local f, on, pend = 0, false, false
local log = io.open(OUT .. ".txt", "w")
local cur, reg = 0, {}
for i = 0, 127 do reg[i] = -1 end
emu.addMemoryCallback(function(a, v)
  if a == 0xF2 then cur = v & 0x7F return end
  if not on then return end
  if reg[cur] ~= v or cur == 0x4C or cur == 0x5C then
    reg[cur] = v
    log:write(string.format("W %d %02X %02X\n", emu.getState()["spc.cycle"], cur, v))
  end
end, emu.callbackType.write, 0xF2, 0xF3, emu.cpuType.spc, emu.memType.spcMemory)
emu.addEventCallback(function()
  if not pend then return end
  pend = false
  -- SEI, NMI off, A = id, JSL $C007A1, BRA itself
  local code = {0x78, 0xE2, 0x30, 0xA9, 0x00, 0x8F, 0x00, 0x42, 0x00, 0xA9, ID, 0xEB, 0xA9, 0x00, 0xEB,
                0x22, REQ & 255, REQ >> 8 & 255, REQ >> 16, 0x80, 0xFE}
  for i, b in ipairs(code) do emu.write(0x1FFB0 + i - 1, b, emu.memType.snesWorkRam) end
  local s = emu.getState()
  s["cpu.k"], s["cpu.pc"], s["cpu.d"], s["cpu.dbr"], s["cpu.ps"] = 0x7F, 0xFFB0, 0, 0x80, 0x34
  emu.setState(s)
  log:write(string.format("START %d\n", emu.getState()["spc.cycle"]))
  on = true
end, emu.eventType.startFrame)
local function dump(ext, n, mem)
  local t = {}
  for i = 0, n - 1 do t[#t + 1] = string.char(emu.read(i, mem)) end
  local h = io.open(OUT .. ext, "wb") h:write(table.concat(t)) h:close()
end
emu.addEventCallback(function()
  f = f + 1
  if f == T0 then pend = true end
  if f == T0 + N then
    dump(".aram", 65536, emu.memType.spcRam)
    dump(".dsp", 128, emu.memType.spcDspRegisters)
    log:close() emu.stop(0)
  end
end, emu.eventType.endFrame)
