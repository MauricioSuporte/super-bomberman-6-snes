-- Super Bomberman 2 (USA) stage capture (reference; docs/ROM_MAP.md "Super Bomberman 2's stages").
--   STAGE=<hex 10-17, 20-27 ... 50-57> Q=<1-5> SHOT_DIR=<dir> Mesen.exe --testrunner "Super Bomberman 2 (USA).sfc" sb2_stages.lua
-- Holds $1A = STAGE from the map on. Q: where the player is put from frame 2060, so that the camera shows another page
-- (1 top left, 2 right, 3 bottom, 4 bottom right; 5 = left alone). One screenshot <STAGE>_c<Q>.png, N frames later (45).
-- Enemies hidden under blocks (flags $C000 at object + 4) are shown; <STAGE>_<Q>.txt lists them ("hid ...") and the scrolls.
-- LIT=1: worlds 5's dark stages with the main screen layers on and no color math (still dim: scale the colors x 2.3).
local OUT=os.getenv("SHOT_DIR") local f=0 local log={}
local V=tonumber(os.getenv("STAGE"),16)
local function rw(a) return emu.read(a,emu.memType.snesWorkRam)|emu.read(a+1,emu.memType.snesWorkRam)<<8 end
local function ww(a,v) emu.write(a,v&255,emu.memType.snesWorkRam) emu.write(a+1,v>>8,emu.memType.snesWorkRam) end
emu.addEventCallback(function() if f>=300 and f<304 or (f>=1150 and f<1154) then emu.setInput({start=true},0) end end, emu.eventType.inputPolled)
local Q=tonumber(os.getenv("Q")) local C={({{16,16},{496,16},{16,496},{496,496},{0,0},{16,256}})[Q]}
emu.addMemoryCallback(function(a,v) if os.getenv("LIT") and V>=0x50 and f>1840 then return 0 end end,emu.callbackType.write,0x2131,0x2131) emu.addMemoryCallback(function(a,v) if os.getenv("LIT") and f>1840 then return 0xE0 end end,emu.callbackType.write,0x2132,0x2132)
emu.addMemoryCallback(function(a,v) if os.getenv("LIT") and f>1840 then return 0x16 end end,emu.callbackType.write,0x212C,0x212C)
local base=2060 local N=tonumber(os.getenv("N") or "45")
emu.addEventCallback(function() f=f+1
 if f>=1170 and f<1600 then ww(0x1A,V) end
 if f>1840 and f<=base+tonumber(os.getenv("N") or "45") then for p=0x8400,0xAF00,0x100 do local k=rw(p+0x7E) if rw(p+4)&0xC000~=0 and k>=0x80 and k<0xC0 then log[#log+1]=string.format("hid %X k%02X f%04X %d %d",p,k,rw(p+4),rw(p+0x10),rw(p+0x18)) if f>=1990 then ww(p+4,rw(p+4)&0x3FFF) end end end end
 if f>base then local i=(f-base-1)//N+1 local k=(f-base-1)%N
  if C[i] then
   if Q~=5 then ww(0x8010,C[i][1]) ww(0x8012,C[i][1]) ww(0x8018,C[i][2]) end
   if k==N-1 then local s=emu.getState()
    log[#log+1]=string.format("%d %d %d %d %d %d %d",Q,s["ppu.layers[0].hscroll"],s["ppu.layers[0].vscroll"],s["ppu.layers[1].hscroll"],s["ppu.layers[1].vscroll"],rw(0x8010),rw(0x8018))
    local h=io.open(string.format("%s/%02X_c%d.png",OUT,V,Q),"wb") h:write(emu.takeScreenshot()) h:close() end
  else local h=io.open(string.format("%s/%02X_%d.txt",OUT,V,Q),"w") h:write(table.concat(log,"\n")) h:close() emu.stop(0) end end
end, emu.eventType.endFrame)
