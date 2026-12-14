-- Plays a .spc and logs its S-DSP writes (tools/sb2_song.py): SPC_OUT.txt (START / W lines, for tools/spc_render.py).
--   SPC_OUT, SPC_FRAMES, SPC_CMD (port 0's value from frame 3 on: the driver clears its ports when it starts)
local OUT, N, CMD = os.getenv("SPC_OUT"), tonumber(os.getenv("SPC_FRAMES")), tonumber(os.getenv("SPC_CMD"))
local f, log, cur, reg = 0, {"START 0"}, 0, {}
emu.addMemoryCallback(function() return f >= 3 and CMD or 0 end, emu.callbackType.read, 0xF4, 0xF4, emu.cpuType.spc, emu.memType.spcMemory)
emu.addMemoryCallback(function(a, v)
  if a == 0xF2 then cur = v & 0x7F return end
  if reg[cur] ~= v or cur == 0x4C or cur == 0x5C then
    reg[cur] = v
    log[#log + 1] = string.format("W %d %02X %02X", emu.getState()["spc.cycle"], cur, v)
  end
end, emu.callbackType.write, 0xF2, 0xF3, emu.cpuType.spc, emu.memType.spcMemory)
emu.addEventCallback(function()
  f = f + 1
  if f == N then
    local h = io.open(OUT .. ".txt", "w") h:write(table.concat(log, "\n") .. "\n") h:close() emu.stop(0)
  end
end, emu.eventType.endFrame)
