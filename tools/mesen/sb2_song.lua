-- Super Bomberman 2 (USA): S-DSP log of a stage song for tools/sb1_song.py (2-2 / 2-3 / 2-4 references, tools/midi_song.py `exact`).
--   STAGE=<hex> NF=<last frame> SHOT_DIR=<dir> Mesen.exe --testrunner "Super Bomberman 2 (USA).sfc" sb2_song.lua
-- Holds $1A = STAGE from the map on (as sb2_stages.lua), keeps the player alive ($8004 = 0), logs changed S-DSP writes (every
-- KON / KOFF) from frame LOG0 (default 1500) to NF -> dsplog<STAGE>.txt; ARAM, DIR and a screenshot at frame 2400.
local OUT=os.getenv("SHOT_DIR") local f=0 local V=tonumber(os.getenv("STAGE"),16) local NF=tonumber(os.getenv("NF"))
local function ww(a,v) emu.write(a,v&255,emu.memType.snesWorkRam) emu.write(a+1,v>>8,emu.memType.snesWorkRam) end
emu.addEventCallback(function() if f>=300 and f<304 or (f>=1150 and f<1154) then emu.setInput({start=true},0) end end, emu.eventType.inputPolled)
local log={} local cur=0 local reg={} for i=0,127 do reg[i]=-1 end
emu.addMemoryCallback(function(a,v)
 if a==0xF2 then cur=v&0x7F return end
 if f<(tonumber(os.getenv("LOG0")) or 1500) then return end
 if reg[cur]~=v or cur==0x4C or cur==0x5C then reg[cur]=v
  log[#log+1]=string.format("W %d %02X %02X",emu.getState()["spc.cycle"],cur,v) end
end, emu.callbackType.write,0xF2,0xF3,emu.cpuType.spc,emu.memType.spcMemory)
emu.addEventCallback(function() f=f+1
 if f>=1170 and f<1600 then ww(0x1A,V) end
 if f>1700 then ww(0x8004,0) end
 if f==2400 then local t={} for i=0,0xFFFF do t[i+1]=string.char(emu.read(i,emu.memType.spcRam)) end
  local h=io.open(string.format("%s/aram%02X.bin",OUT,V),"wb") h:write(table.concat(t)) h:close()
  h=io.open(string.format("%s/s%02X.png",OUT,V),"wb") h:write(emu.takeScreenshot()) h:close()
  h=io.open(string.format("%s/dir%02X.txt",OUT,V),"w") h:write(string.format("%02X",emu.read(0x5D,emu.memType.spcDspRegisters))) h:close() end
 if f==NF then local h=io.open(string.format("%s/dsplog%02X.txt",OUT,V),"w") h:write("START 0\n"..table.concat(log,"\n")) h:close() emu.stop(0) end
end, emu.eventType.endFrame)
