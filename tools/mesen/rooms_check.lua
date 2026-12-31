-- Endless rooms of one stage (RING of stage_test.lua; run by tools/rooms_check.py): 4 seats join in the picker, the stage
-- ROOMS_STAGE is forced with an Endless run on, the machine is saved before the stage loads its map, and every room is
-- opened from there (!SEED = ROOMS_SEED, !ROUND = n): its start state to ROOMS_OUT, a screenshot of the rooms in ROOMS_SHOTS.
local STG = tonumber(os.getenv("ROOMS_STAGE"), 16)
local OUTF = os.getenv("ROOMS_OUT")
local FIRST, LAST = tonumber(os.getenv("ROOMS_FIRST") or "0"), tonumber(os.getenv("ROOMS_LAST") or "47")
local SHOTS = {}
for v in string.gmatch(os.getenv("ROOMS_SHOTS") or "", "%d+") do SHOTS[tonumber(v)] = true end
local W = emu.memType.snesWorkRam
local function r(a) return emu.read(a, W) end
local function hex(a, n) local t = {} for i = 0, n - 1 do t[#t + 1] = string.format("%02X", r(a + i)) end return table.concat(t) end

local inj, forced, state, n, k, snap, out = {}, false, nil, FIRST, 0, nil, {}
local loadit = false
local function room()
  for a, b in pairs({[0x1FCA3] = 2, [0x1FCA7] = 15, [0x1FCDC] = 15, [0x1FCE0] = 1, [0x1FCE1] = n, [0x1FCE2] = 0, [0x1FCE3] = tonumber(os.getenv("ROOMS_SEED") or "0"),
                     [0x1FCE4] = 0, [0x1FCE5] = 1, [0x1FCE6] = 0, [0x1FCE7] = 0}) do emu.write(a, b, W) end
  k, snap = 0, nil
end
emu.addMemoryCallback(function()
  for seat, v in pairs(inj) do emu.write(0x2C + seat, v[1], W) emu.write(0x31 + seat, v[2], W) emu.write(0x36 + seat, v[3] or 0, W) end
  if loadit then loadit = false emu.loadSavestate(state) room() end
end, emu.callbackType.exec, 0xC00AF9, 0xC00AF9)
emu.addMemoryCallback(function()                            -- the stage's map op (0A): everything before it is loaded once
  if forced and not state then state = emu.createSavestate() room() end
end, emu.callbackType.exec, 0xC20BED, 0xC20BED)
local function force(a, v)
  if not forced and v >= 0x0D and v < 0x74 then forced = true return STG end
end
emu.addMemoryCallback(force, emu.callbackType.write, 0x1031, 0x1031)
emu.addMemoryCallback(force, emu.callbackType.write, 0x7E1031, 0x7E1031)

local cur, t = -1, 0
emu.addEventCallback(function()
  inj = {}
  if r(0x1031) == 4 and r(0x1FC00) == 2 then                -- picker: seat s presses right s times, A
    local s = r(0x1FC03)
    if s ~= cur then cur = s t = 0 end
    t = t + 1
    if s >= 1 and s <= 3 then
      for i = 1, s do if t >= 20 * i and t < 20 * i + 4 then inj[s] = {0, 1} end end
      if t >= 20 * s + 40 and t < 20 * s + 44 then inj[s] = {0x80, 0, t == 20 * s + 40 and 0x80 or 0} end
    end
  end
  if not state or loadit then return end
  k = k + 1
  if not snap and k > 3 and (r(0x1D50) > 0 or k == 240) then snap = k + 60 end
  if k == snap then
    local e, s = {}, {}
    for a = 5, 23 do if r(0x17FA + a) < 0x80 then e[#e + 1] = string.format("%02X:%02X", r(0x16AA + a), r(0x16C2 + a)) end end
    for a = 0, 3 do s[#s + 1] = string.format("%02X", r(0x17FA + a) < 0x80 and r(0x16AA + a) or 0xFF) end
    out[#out + 1] = string.format("room %d\nmap %s\nkeep %s\nseats %s\nenemies %s\nids %s\nfield %s\n", n, hex(0x1052, 256), hex(0x2700, 256),
      table.concat(s, " "), table.concat(e, " "), hex(0x2500, 256), hex(0x2400, 256))
  end
  if snap and k >= (SHOTS[n] and math.max(snap + 1, 260) or snap + 1) then
    if SHOTS[n] then local h = io.open(OUTF .. "_" .. n .. ".png", "wb") h:write(emu.takeScreenshot()) h:close() end
    n = n + 1
    if n > LAST then local h = io.open(OUTF, "w") h:write(table.concat(out)) h:close() emu.stop(0) else loadit = true end
  end
end, emu.eventType.endFrame)
