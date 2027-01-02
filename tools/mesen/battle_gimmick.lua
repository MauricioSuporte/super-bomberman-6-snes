-- Battle Mode's arenas driven by real pads (run by tools/battle_gimmick_check.py; never by hand). One process = many arenas:
--   GIM_STATE  a savestate taken in the Battle menus just before the arena loads (made by the first run of a ROM, then loaded)
--   GIM_PLAN   a Lua file returning {arenas = {{st, lay, rows, tests = {"name", ...}}, ...}, lib = path, shots = bool}
--   GIM_OUT    the log: "A st lay" an arena starts, "F test text" a failure, "I test text" information, "K test n" its checks done
-- Tests are coroutines (tools/mesen/battle_tests.lua): they place a seat, hold its pad, drop bombs and look at the WRAM.
local PLAN = dofile(os.getenv("GIM_PLAN"))
local WR = emu.memType.snesWorkRam
G = {}
local out = io.open(os.getenv("GIM_OUT"), "w")
function G.W(s) out:write(s, "\n") out:flush() end
function G.r(a) return emu.read(a, WR) end
function G.w(a, v) emu.write(a, v & 255, WR) end
local r, w, W = G.r, G.w, G.W
local STATEF = os.getenv("GIM_STATE")
local BTN = {a = {0x80, 0}, x = {0x40, 0}, l = {0x20, 0}, r = {0x10, 0}, b = {0x08, 0}, y = {0x04, 0},
             right = {0, 1}, left = {0, 2}, down = {0, 4}, up = {0, 8}}
-- ---- pads: every seat injected after the pad reader
local held, prev, ai = {}, {}, false
function G.hold(seat, names) held[seat] = names or "" end
function G.let_ai(on) ai = on end
emu.addMemoryCallback(function()
  for _, a in ipairs({0x2C, 0x31, 0x36, 0x3B}) do if not G.arena then w(a + 1, r(a)) end end      -- (menus: pad 2 = pad 1)
  if not G.arena or ai then return end
  for seat = 0, 4 do
    local a, d = 0, 0
    for n in (held[seat] or ""):gmatch("[^+]+") do local b = BTN[n] a, d = a | b[1], d | b[2] end
    local p = prev[seat] or {0, 0}
    w(0x2C + seat, a) w(0x31 + seat, d) w(0x36 + seat, a & ~p[1]) w(0x3B + seat, d & ~p[2]) w(0x40 + seat, d & ~p[2])
    prev[seat] = {a, d}
  end
end, emu.callbackType.exec, 0xC00AF9, 0xC00AF9)
-- nobody dies unless a test asks ($C4:2D2B's "still invincible" path)
G.mortal = {}
emu.addMemoryCallback(function()
  if not G.arena then return end
  local s = emu.getState()
  local x = s["cpu.x"] & 0xFF
  if x < 5 then
    if G.mortal[x] then G.hit = G.hit or {} G.hit[x] = (G.hit[x] or 0) + 1 end
    s["cpu.pc"] = 0x2D3E emu.setState(s)
  end
end, emu.callbackType.exec, 0xC42D2B, 0xC42D2B)
-- ---- boot: title -> Battle menus (as arena_shot.lua), then the arena asked for in place of the menus'
local f, s0, hold1, want, saved, lastgood = 0, nil, nil, nil, nil, nil
local at, co = 0, nil
emu.addEventCallback(function() if hold1 then local t = {} t[hold1] = true emu.setInput(t, 0) end end, emu.eventType.inputPolled)
local function mode(a, v)
  if f > 700 and v >= 0x74 and v < 0xA8 and (r(0x1031) == 4 or s0) then
    local A = PLAN.arenas[math.max(at, 1)]
    w(0x1EF80, A.st) w(0x1EF81, A.lay)
    for s = 0, 4 do w(0x6269 + s, s < (A.seats or 4) and (A.com and A.com[s + 1] and 2 or 1) or 0) end
    w(0x625C, 5) w(0x625D, 0)                            -- (no time limit, no sudden death, no revenge)
    if not s0 then s0 = f end
    return 0x74
  end
end
for _, b in ipairs({0x001031, 0x7E1031}) do emu.addMemoryCallback(mode, emu.callbackType.write, b, b) end
emu.addMemoryCallback(function()
  if want == "load" then
    want = nil
    emu.loadSavestate(saved) s0 = nil G.arena = nil held = {} prev = {} G.mortal = {} G.hit = {} ai = false
    f = 1000
    if PLAN.arenas[at] == nil then W("END") out:close() emu.stop(0) end
  elseif not saved and not s0 and r(0x1031) == 4 and f % 20 == 0 then lastgood = emu.createSavestate() end
end, emu.callbackType.exec, 0xC00B4A, 0xC00B4A)
if io.open(STATEF, "rb") then local h = io.open(STATEF, "rb") saved = h:read("a") h:close() end
dofile(os.getenv("GIM_LIB"))
function G.shot(name) local h = io.open(os.getenv("GIM_OUT") .. "_" .. name .. ".png", "wb") h:write(emu.takeScreenshot()) h:close() end
local function next_arena() at = at + 1 want = "load" end
emu.addEventCallback(function()
  f = f + 1
  if saved and at == 0 then if f == 3 then next_arena() end return end
  if f > 9000 and not G.arena then W("F boot timeout mode " .. r(0x1031)) emu.stop(1) return end
  if not s0 then
    if f < 700 then return end
    local m, k = r(0x1031), f % 60
    if m == 2 and r(0x1036) == 5 and r(0x1032) ~= 1 then hold1 = k < 4 and "down" or nil
    else hold1 = k < 4 and ((f // 60) % 2 == 0 and "a" or "start") or nil end
    return
  end
  hold1 = nil
  if r(0x1F002) == 1 then s0 = s0 + 1 end                -- (a round's countdown holds everything: asm/battle_round.asm)
  local k = f - s0
  if not saved then                                      -- (the first run: keep the state, then the first arena)
    saved = lastgood
    local h = io.open(STATEF, "wb") h:write(saved) h:close()
    next_arena() f = 0 return
  end
  if k == 300 then
    local A = PLAN.arenas[at]
    G.arena, G.k = A, 0
    W(string.format("A %d %d", A.st + 1, A.lay + 1))
    co = coroutine.create(function()
      for _, t in ipairs(A.tests) do
        G.checks = 0
        if G.T[t] then G.T[t](A) else W("F " .. t .. " unknown test") end
        W(string.format("K %s %d", t, G.checks))
      end
    end)
  end
  if G.arena and k > 300 then
    G.k = G.k + 1
    local ok, e = coroutine.resume(co)
    if not ok then W("F lua " .. tostring(e)) end
    if coroutine.status(co) == "dead" then G.arena = nil next_arena() end
  end
end, emu.eventType.endFrame)
