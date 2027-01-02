-- The Battle menus (asm/battle_menu.asm) in Mesen: boots, opens BATTLE GAME, plays KEYS (a, b, start, up, down, left, right, l, r,
-- a number = frames to wait, or ADDRESS=BYTE to write, both hex, ADDRESS?BYTE to wait for it, or vram to dump) and writes a screenshot before each key and the choices ($7F:EFB0) in a log.
-- env: SB6_OUT (prefix), KEYS ("a,down,a,120,b"), GAP (frames between two keys, 24)
local OUT, GAP = os.getenv("SB6_OUT"), tonumber(os.getenv("GAP") or "24")
local WR = emu.memType.snesWorkRam
local function r(a) return emu.read(a, WR) end
local keys = {} for k in string.gmatch(os.getenv("KEYS") or "a", "[^,]+") do keys[#keys + 1] = k end
local f, held, i, at = 0, nil, 0, nil
local function log(s) local h = io.open(OUT .. ".txt", "a") h:write(s, "\n") h:close() end
os.remove(OUT .. ".txt")
local L = tonumber(os.getenv("LANG6") or "")          -- the language (asm/modes.asm `lang`)
emu.addEventCallback(function() local t = {} if held then t[held] = true end emu.setInput(t, 0) end, emu.eventType.inputPolled)
local function shot(n)
  local h = io.open(string.format("%s_%02d.png", OUT, n), "wb") h:write(emu.takeScreenshot()) h:close()
  local c = {} for k = 0, 40 do c[#c + 1] = string.format("%02X", r(0x1EFB0 + k)) end
  log(string.format("%d %s f %d mode %02X scr %d row %d bright %02X choices %s", n, keys[n] or "end", f, r(0x1031), r(0x1EF91), r(0x1EF92), r(0x300), table.concat(c, " ")))
end
emu.addEventCallback(function()
  f = f + 1
  if L and f == 600 then emu.write(0x307F60, L, emu.memType.snesDebug) emu.write(0x307F61, 255 - L, emu.memType.snesDebug) end
  if f > 9000 then log("timeout") emu.stop(1) return end
  if not at then
    if f < 700 then return end
    local m, k = r(0x1031), f % 60
    if m == 4 then held = nil if r(0x1EF90) == 0xB6 and r(0x300) == 0x0F then at = f + 30 i = 1 end return end
    if m == 2 and r(0x1036) == 5 and r(0x1032) ~= 1 then held = k < 4 and "down" or nil
    else held = k < 4 and ((f // 60) % 2 == 0 and "a" or "start") or nil end
    return
  end
  if f < at then return end
  local wa, wv = (keys[i] or ""):match("^(%x+)%?(%x+)$")          -- ADDRESS?BYTE: waits for it
  if wa then if emu.read(tonumber(wa, 16), emu.memType.snesDebug) ~= tonumber(wv, 16) then at = f + 1 return end i = i + 1 at = f + 1 return end
  if f == at then
    shot(i)
    if i > #keys then emu.stop(0) return end
    local a, v = keys[i]:match("^(%x+)=(%x+)$")          -- (hex address in the SNES's map = a byte)
    if a then emu.write(tonumber(a, 16), tonumber(v, 16), emu.memType.snesDebug) at = f + 1 i = i + 1 return end
    if keys[i] == "vram" then                            -- VRAM, CGRAM, WRAM to <prefix>_<n>.bin
      local h = io.open(string.format("%s_%02d.bin", OUT, i), "wb")
      local function d(t, n) local b = {} for k = 0, n - 1 do b[#b + 1] = string.char(emu.read(k, t)) end h:write(table.concat(b)) end
      d(emu.memType.snesVideoRam, 0x10000) d(emu.memType.snesCgRam, 512) d(emu.memType.snesWorkRam, 0x20000) h:close()
      at = f + 1 i = i + 1 return
    end
    local n = tonumber(keys[i])
    if n then at = f + n i = i + 1 return end
    held = keys[i]
  elseif f == at + 4 then held = nil
  elseif f >= at + GAP then at = f + 1 i = i + 1 end
end, emu.eventType.endFrame)
