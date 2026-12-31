-- Boots, opens item ITEM of GAME MODES with one player (A through the character select), then plays KEYS (a, b, start, up, down,
-- left, right, l, r, x, y, a number = frames to wait, "clear" = every enemy falls and the seats walk into the exit) with a screenshot before each.
-- env: SB6_OUT (prefix), ITEM (2), KEYS, GAP (24), WAITMODE (4: the mode to be in before the keys), POKES ("addr=value,...": $7E/$7F or battery RAM, once at the start)
local OUT, GAP = os.getenv("SB6_OUT"), tonumber(os.getenv("GAP") or "24")
local ITEM, WAITMODE = tonumber(os.getenv("ITEM") or "2"), tonumber(os.getenv("WAITMODE") or "4")
local M = emu.memType.snesMemory
local WR = emu.memType.snesWorkRam
local function r(a) return emu.read(a, WR) end
local keys = {} for k in string.gmatch(os.getenv("KEYS") or "a", "[^,]+") do keys[#keys + 1] = k end
local f, held, i, at, clear, since = 0, nil, 0, nil, nil, 0
local function log(s) local h = io.open(OUT .. ".txt", "a") h:write(s, "\n") h:close() end
os.remove(OUT .. ".txt")
emu.addEventCallback(function() local t = {} if held then t[held] = true end emu.setInput(t, 0) end, emu.eventType.inputPolled)
-- a flame on every enemy's cell for 4 frames (kill: its health is 1 first)
local back = {}
function flames(kill)
  for a = 4, 23 do
    local c = r(0x16AA + a)
    if r(0x17FA + a) < 0x80 and (r(0x1E490 + a) & 4) ~= 0 then
      if kill then emu.write(0x1E400 + 2 * a, 1, WR) emu.write(0x1E401 + 2 * a, 0, WR) emu.write(0x1E460 + 2 * a, 0, WR) emu.write(0x1E461 + 2 * a, 0, WR) end
      if not back[c] then back[c] = { r(0x1052 + c), f + 4 } end
      emu.write(0x1052 + c, 5, WR)
    end
  end
end
local function fall()       -- the stage creator's (no health): SB5's own hit
  for a = 5, 23 do if r(0x17FA + a) < 0x80 and r(0x16C2 + a) ~= 0 then emu.write(0x15A2 + a, r(0x15A2 + a) | 0x40, WR) end end
end
local function shot(n)
  local h = io.open(string.format("%s_%02d.png", OUT, n), "wb") h:write(emu.takeScreenshot()) h:close()
  local c = {} for k = 0, 0x3F do c[#c + 1] = string.format("%02X", r(0x1F000 + k)) end
  log(string.format("%d %s f %d mode %02X bright %02X enemies %d run %s", n, keys[n] or "end", f, r(0x1031), r(0x300), r(0x1D50), table.concat(c, " ")))
end
emu.addEventCallback(function()
  f = f + 1
  if f == 600 and os.getenv("POKES") then
    for a, v in string.gmatch(os.getenv("POKES"), "(%x+)=(%x+)") do emu.write(tonumber(a, 16), tonumber(v, 16), M) end
  end
  if f > 60 * tonumber(os.getenv("LIMIT") or "200") then log("timeout mode " .. string.format("%02X", r(0x1031))) emu.stop(1) return end
  if not at then
    if f < 700 then return end
    local m, k = r(0x1031), f % 40
    if m == WAITMODE and (m ~= 4 or (r(0x1F053) == 0xB6 or r(0x1F000) == 0xC5 or r(0x1F000) == 0)) then held = nil if r(0x300) >= 8 and r(0x300) < 0x80 and (WAITMODE ~= 4 or (r(0x1F053) == 0xB6 or r(0x1F000) == 0xC5 or r(0x1F000) == 0)) then since = since + 1 if since > 30 then at = f + 1 i = 1 end end return end
    since = 0
    if m == 2 and r(0x1036) == 5 and r(0x1032) ~= ITEM then held = k < 4 and "down" or nil
    else held = k < 4 and "a" or nil end
    return
  end
  for c, b in pairs(back) do if f >= b[2] then emu.write(0x1052 + c, b[1], WR) back[c] = nil end end
  if f < at then return end
  if clear then                             -- until the stage is over
    clear = clear + 1
    if clear > 330 and clear % 70 == 0 and r(0x1D50) > 0 then if r(0x1F001) == 0xB6 then flames(true) else fall() end end
    if clear > 330 and r(0x1D50) == 0 and clear % 400 == 399 then emu.write(0x1D1A, 0x40, WR) emu.write(0x1D1E, 4, WR) end
    if r(0x1031) == 4 and r(0x300) == 15 and (r(0x1F053) == 0xB6 or r(0x1F000) == 0xC5 or r(0x1F000) == 0) and clear > 400 then clear = nil i = i + 1 at = f + 30 end
    if clear and clear > 6000 then log("not cleared") emu.stop(1) end
    return
  end
  if f == at then
    shot(i)
    if i > #keys then emu.stop(0) return end
    if keys[i] == "clear" then clear = 0 return end
    if keys[i] == "burn" then flames(false) at = f + 6 i = i + 1 return end
    local n = tonumber(keys[i])
    if n then at = f + n i = i + 1 return end
    held = keys[i]
  elseif f == at + 4 then held = nil
  elseif f >= at + GAP then at = f + 1 i = i + 1 end
end, emu.eventType.endFrame)
