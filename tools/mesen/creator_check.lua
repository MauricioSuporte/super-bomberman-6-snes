-- The stage creator played by itself (tools/creator_check.py): GAME MODES -> STAGE CREATOR, then the steps of PLAN (a file), one a line:
--   key a|b|x|y|l|r|start|select|up|down|left|right     go X Y (the cursor)     brush FAMILY VARIANT     menu ROW (opened, chosen with A)
--   hold KEY N (frames)     at SEAT X Y (on the map's cell)     vest 0|1 (nobody dies)     trail NAME 0|1 (the seats' cells, a line when one changes)
--   watch NAME ADDR (a line NAME.n with the frame and the byte when it changes)     unwatch
--   press KEY ADDR VALUE (until the byte is that)     side ROW N (right N times)     wait N     until ADDR MASK VALUE N NAME     get NAME ADDR N     shot NAME     poke ADDR VALUE     fall (enemies)     exit (P1 on the exit)
local W, M, OUT = emu.memType.snesWorkRam, emu.memType.snesMemory, os.getenv("SB6_OUT")
local function r(a) return emu.read(a, W) end
local function m(a) return emu.read(a, M) end
local function log(...) local h = io.open(OUT .. ".txt", "a") h:write(string.format(...), "\n") h:close() end
os.remove(OUT .. ".txt")
local plan = {} for l in io.lines(os.getenv("PLAN")) do if l ~= "" then plan[#plan + 1] = l end end
local f, held, i, q, at = 0, nil, 1, {}, nil
local SW = 0x306480
local eyes = {}
emu.addEventCallback(function() local t = {} if held then t[held] = true end emu.setInput(t, 0) end, emu.eventType.inputPolled)
local function key(k) q[#q + 1] = { k, 4 } q[#q + 1] = { nil, 6 } end
local function next() i = i + 1 at = nil end
emu.addEventCallback(function()
  f = f + 1
  if f == 100 and not os.getenv("KEEP") then for a = 0x306400, 0x3073FF do emu.write(a, 0, M) end end
  if f > 60 * 280 then log("TIMEOUT at %s", plan[i] or "end") emu.stop(1) return end
  if i == 1 and not at then                          -- the way there
    if f < 700 then return end
    local mode, k = r(0x1031), f % 40
    if mode == 4 and r(0x1F000) == 0xC5 and r(0x300) == 15 then held = nil at = f + 240 return end
    if mode == 2 and r(0x1036) == 5 and r(0x1032) ~= 2 then held = k < 4 and "down" or nil else held = (k < 4 and mode == 2) and "a" or nil end
    return
  end
  if vest then for s = 0, 4 do emu.write(0x170A + s, 0x40, W) emu.write(0x15A2 + s, r(0x15A2 + s) | 4, W) end end
  if trail then
    local t = {} for s = 0, 4 do t[#t + 1] = string.format("%02X", r(0x15A2 + s) >= 128 and 255 or r(0x16AA + s)) end
    local l = table.concat(t, " ") if l ~= last then log("%s%d %s", trail, count, l) count = count + 1 last = l end
  end
  for k, v in pairs(eyes) do
    local b = m(v.a) if b ~= v.b then log("%s.%d %04X%02X", k, v.n, f & 0xFFFF, b) v.b = b v.n = v.n + 1 end
  end
  if at and f < at then return end
  if #q > 0 then held = q[1][1] q[1][2] = q[1][2] - 1 if q[1][2] <= 0 then table.remove(q, 1) end if #q == 0 then held = nil end return end
  held = nil
  if not plan[i] then log("done") emu.stop(0) return end
  local c = {} for w in string.gmatch(plan[i], "%S+") do c[#c + 1] = w end
  local n = function(k, b) return tonumber(c[k], b or 10) end
  if c[1] == "key" then key(c[2]) next()
  elseif c[1] == "wait" then at = f + n(2) i = i + 1 return
  elseif c[1] == "press" then                        -- press KEY ADDR VALUE: again and again until the byte is that
    pressed = (pressed or 0) + 1
    if m(tonumber(c[3], 16)) == tonumber(c[4], 16) and r(0x300) == 15 then pressed = 0 at = f + 40 i = i + 1
    elseif pressed > 80 then log("LATE press %s (%02X)", c[3], m(tonumber(c[3], 16))) pressed = 0 next()
    else key(c[2]) q[#q + 1] = { nil, 20 } end
  elseif c[1] == "hold" then q[#q + 1] = { c[2], n(3) } q[#q + 1] = { nil, 2 } next()
  elseif c[1] == "watch" then eyes[c[2]] = { a = tonumber(c[3], 16), n = 0 } next()
  elseif c[1] == "unwatch" then eyes = {} next()
  elseif c[1] == "vest" then vest = n(2) == 1 if not vest then for s = 0, 4 do emu.write(0x170A + s, 1, W) end end next()
  elseif c[1] == "trail" then trail = n(3) == 1 and c[2] or nil if trail then count, last = 0, nil end next()
  elseif c[1] == "at" then
    local o = r(0x17FA + n(2)) local px, py = n(3) * 16 - r(0x1D3B) - 256 * r(0x1D3C), n(4) * 16 - r(0x1D3D) - 256 * r(0x1D3E)
    emu.write(0x55F + o, px & 255, W) emu.write(0x560 + o, px >> 8 & 255, W) emu.write(0x5BF + o, py & 255, W) emu.write(0x5C0 + o, py >> 8 & 255, W) next()
  elseif c[1] == "go" then
    local x, y = m(SW + 3), m(SW + 4)
    if x == n(2) and y == n(3) then next()
    elseif x ~= n(2) then key(x < n(2) and "right" or "left") else key(y < n(3) and "down" or "up") end
  elseif c[1] == "brush" then
    if m(SW + 5) == n(2) then if m(SW + 6) == n(3) then next() else key("x") end else key("r") end
  elseif c[1] == "menu" or c[1] == "side" then
    if m(SW + 8) == 0 then key("start")
    elseif m(SW + 9) ~= n(2) then key("down")
    elseif c[1] == "menu" then key("a") next()
    else for _ = 1, n(3) do key("right") end next() end
  elseif c[1] == "get" then local t = {} for k = 0, n(4) - 1 do t[#t + 1] = string.format("%02X", m(tonumber(c[3], 16) + k)) end log("%s %s", c[2], table.concat(t, " ")) next()
  elseif c[1] == "poke" then emu.write(tonumber(c[2], 16), tonumber(c[3], 16), M) next()
  elseif c[1] == "shot" then local h = io.open(OUT .. "_" .. c[2] .. ".png", "wb") h:write(emu.takeScreenshot()) h:close() next()
  elseif c[1] == "fall" then for a = 5, 23 do if r(0x17FA + a) < 0x80 and r(0x16C2 + a) ~= 0 then emu.write(0x15A2 + a, r(0x15A2 + a) | 0x40, W) end end next()
  elseif c[1] == "exit" then
    local o = r(0x17FA) local px, py = 7 * 16 - r(0x1D3B) - 256 * r(0x1D3C), 6 * 16 - r(0x1D3D) - 256 * r(0x1D3E)
    if o < 0x80 then emu.write(0x55F + o, px & 255, W) emu.write(0x560 + o, px >> 8 & 255, W) emu.write(0x5BF + o, py & 255, W) emu.write(0x5C0 + o, py >> 8 & 255, W) end
    if r(0x1031) ~= 0x11 or f > (c.t or 0) + 1e9 then next() end
  elseif c[1] == "until" then
    c.e = c.e or 0
    if (m(tonumber(c[2], 16)) & tonumber(c[3], 16)) == tonumber(c[4], 16) then log("until %s", c[6]) next()
    else waited = (waited or 0) + 1 if waited > n(5) then log("LATE %s (mode %02X)", c[6], r(0x1031)) waited = 0 next() end return end
    waited = 0
  else log("what? %s", plan[i]) emu.stop(1) end
end, emu.eventType.endFrame)
