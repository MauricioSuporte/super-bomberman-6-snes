-- Tests of tools/mesen/battle_gimmick.lua (G.T[name](arena), coroutines: one frame a yield)
local r, w, W = G.r, G.w, G.W
local T = {} G.T = T
local function fail(t, ...) W("F " .. t .. " " .. string.format(...)) end
local function info(t, ...) W("I " .. t .. " " .. string.format(...)) end
local function ok() G.checks = (G.checks or 0) + 1 end
local function expect(c, t, ...) if c then ok() else fail(t, ...) end return c end
local function wait(n) for _ = 1, n or 1 do coroutine.yield() end end
local DIR = {right = 1, left = -1, down = 16, up = -16}
local BACK = {right = "left", left = "right", down = "up", up = "down"}
local WAY = {"right", "down", "left", "up"}                 -- SB5's ways 1-4
-- ---- the field
local function cell(s) return r(0x16AA + s) end
local function px(s) return r(0x182A + s), r(0x1872 + s) end
local function at(c) return ((c & 0xF0) + 0) | (c & 15) end
local function sym(A, c) local x, y = c & 15, c >> 4 if x < 1 or x > 13 or y < 1 or y > 11 then return "#" end return A.rows[y]:sub(x, x) end
local function free(A, c) local x, y = c & 15, c >> 4 if x < 1 or x > 13 or y < 1 or y > 11 then return false end return A.free[y]:sub(x, x) ~= "#" end
local function kind(A, c) local x, y = c & 15, c >> 4 if x < 1 or x > 13 or y < 1 or y > 11 then return "#" end return A.free[y]:sub(x, x) end
local function cells(A, f) local t = {} for y = 1, 11 do for x = 1, 13 do if f(y * 16 + x) then t[#t + 1] = y * 16 + x end end end return t end
local function find(A, chars) return cells(A, function(c) return chars:find(sym(A, c), 1, true) end) end
local function place(s, c)
  local o = r(0x17FA + s)
  if o == 0xFF then return end
  w(0x1152 + cell(s), r(0x1152 + cell(s)) & 0xF7)       -- (nobody's any more)
  local function ww(q, v) w(q, v) w(q + 1, v >> 8) end
  ww(0x055F + o, ((c & 15) * 16 - r(0x1D3B)) & 0xFFFF)
  ww(0x05BF + o, ((c >> 4) * 16 - (r(0x1D3D) | r(0x1D3E) << 8)) & 0xFFFF)
end
local function hold(s, d) G.hold(s, d) end
-- what moves by itself set aside: the soft blocks out (drawn as the ground), the seats alone
local function clear(A)
  for c = 0, 207 do
    if r(0x1052 + c) & 0x30 == 0x30 then w(0x1052 + c, 0) w(0x2500 + c, 1) w(0x2400 + c, 1) end
    w(0x145A + c, 0)
    if r(0x1152 + c) & 0x80 ~= 0 then w(0x1152 + c, r(0x1152 + c) & 0x7F) end
  end
end
local function flame(c, n) local v = r(0x1052 + c) for _ = 1, n or 20 do w(0x1052 + c, v | 5) wait() end w(0x1052 + c, v) end
local function bombs() local t = {} for i = 0, 0x13 do if r(0x0E40 + i) ~= 0 then t[#t + 1] = {i, r(0x0E7C + i)} end end return t end
local function bomb_at(c) for _, b in ipairs(bombs()) do if b[2] == c then return b[1] end end end
G.X = {cell = cell, px = px, sym = sym, free = free, cells = cells, find = find, place = place, hold = hold, clear = clear, flame = flame, bombs = bombs, bomb_at = bomb_at, wait = wait, expect = expect, fail = fail, info = info, DIR = DIR, BACK = BACK, WAY = WAY, kind = kind, ok = ok}
-- ---- every free cell walked, both ways, along rows and columns (4 seats at once)
local function runs(A)
  local t = {}
  local function line(c0, d, n, a)
    local s = nil
    for i = 0, n do
      local c = c0 + d * i
      if i < n and kind(A, c) == "." then s = s or c
      elseif s then t[#t + 1] = {s, c - d, a} t[#t + 1] = {c - d, s, BACK[a]} s = nil end
    end
  end
  for y = 1, 11 do line(y * 16 + 1, 1, 13, "right") end
  for x = 1, 13 do line(16 + x, 16, 11, "down") end
  return t
end
function T.map(A)
  clear(A)
  for y = 1, 11 do
    local a, b, c, d = {}, {}, {}, {}
    for x = 1, 13 do local i = y * 16 + x a[#a + 1] = string.format("%02X", r(0x1052 + i)) b[#b + 1] = string.format("%02X", r(0x1152 + i)) c[#c + 1] = string.format("%02X", r(0x2500 + i)) d[#d + 1] = string.format("%02X", r(0x1BB2 + i)) end
    W("M " .. table.concat(a, " ") .. " | " .. table.concat(b, " ") .. " | " .. table.concat(c, " ") .. " | " .. table.concat(d, " "))
  end
end
function T.walk(A)
  clear(A) wait(5)
  local todo, n = runs(A), 0
  if A.st == 23 then                                     -- (the castle's enemies burnt first: 24-5's pull who is in line with them)
    for _ = 1, 600 do
      local left = false
      for a = 5, 0x17 do if r(0x17FA + a) < 0x80 then left = true local c = r(0x16AA + a) if r(0x1052 + c) == 0 then w(0x1052 + c, 5) wait() w(0x1052 + c, 0) end end end
      if not left then break end
      wait()
    end
  end
  local seats = {}
  for s = 0, (A.walkers or 4) - 1 do seats[s] = {} end
  local live, walked = true, {}
  w(0x13016, 0)                                          -- (no mushroom grows back: gm_grow looks for the soft blocks again)
  while live do
    for i = 0, 15 do w(0x13403 + 4 * i, 0) end             -- (nothing falls)
    live = false
    if G.k % 30 == 0 then clear(A) end
    if A.st == 23 then for a = 5, 0x17 do place(a, 0x10) end end   -- (the castle's enemies out of the way)
    for s, e in pairs(seats) do
      if not e.run and #todo > 0 then e.run = table.remove(todo, 1) e.t = 0 place(s, e.run[1]) hold(s, "") e.still = 0 e.bad = nil end
      if e.run then
        live = true
        e.t = e.t + 1
        local a, b, d = e.run[1], e.run[2], e.run[3]
        if e.t == 6 then
          if cell(s) ~= a then fail("walk", "P%d cannot stand on %02X (is on %02X)", s + 1, a, cell(s)) e.run = nil end
        elseif e.t > 6 then
          hold(s, e.ends and (kind(A, b + DIR[d]) == "*" or A.st == 10 and e.t > e.ends + 8) and "" or d)   -- (11: the rope throws who leans on it)
          local x, y = px(s)
          local c = cell(s)
          walked[c] = true
          e.still = (x == e.x and y == e.y) and e.still + 1 or 0
          e.x, e.y = x, y
          if c == b and not e.ends then e.ends = e.t end
          if e.ends and e.t > e.ends + 20 then
            if c ~= b then fail("walk", "%02X %s: went past %02X into %02X (%s)", a, d, b, c, kind(A, b + DIR[d])) else ok() end
            e.run, e.ends = nil, nil hold(s, "")
          elseif e.still > 24 or e.t > 900 then
            fail("walk", "stuck at %02X on the way %s from %02X to %02X: next cell %02X $1052=%02X $1152=%02X id=%02X way=%02X", c, d, a, b, c + DIR[d], r(0x1052 + c + DIR[d]), r(0x1152 + c + DIR[d]), r(0x2500 + c + DIR[d]), r(0x1BB2 + c + DIR[d]))
            e.run, e.ends = nil, nil hold(s, "")
          end
        end
      end
    end
    wait()
  end
  for _, c in ipairs(cells(A, function(c) return kind(A, c) == "." end)) do if not walked[c] then fail("walk", "%02X never walked", c) end end
  for s = 0, 4 do hold(s, "") end
end
function T.pic(A) G.shot(string.format("%d_%d", A.st + 1, A.lay + 1)) end
-- ---- the mine carts (9, 12): every ride cell by cell, where it drops the rider, the button (data: tools/battle_carts.py)
local function H(t) local o = {} for _, c in ipairs(t) do o[#o + 1] = string.format("%02X", c) end return table.concat(o, " ") end
local function ride(A, s, limit)           -- the cells of the ride that starts now, the frames it takes
  local p, n = {}, 0
  while r(0x1782 + s) & 0x20 == 0 and n < 90 do n = n + 1 wait() end
  if r(0x1782 + s) & 0x20 == 0 then return nil end
  local t = 0
  while r(0x1782 + s) & 0x20 ~= 0 and t < (limit or 900) do
    if p[#p] ~= cell(s) then p[#p + 1] = cell(s) end
    t = t + 1 wait()
  end
  for _ = 1, 90 do wait() if r(0x1782 + s) & 0x22 == 0 and _ > 12 then break end end
  return p, t
end
local function same(a, b) if #a ~= #b then return false end for i = 1, #a do if a[i] ~= b[i] then return false end end return true end
function T.cart(A)
  clear(A) for s = 1, 3 do place(s, s == 1 and 0x1D or s == 2 and 0xB1 or 0xBD) end wait(10)
  local at, routes = 1, nil
  for i, st in ipairs(A.data) do
    clear(A)
    if st["do"] == "press" then
      place(0, st.cell) wait(40)
      local id = r(0x2500 + st.cell)
      info("cart", "pressed %02X, id %02X", st.cell, id) ok()
    elseif st["do"] == "ride" then
      place(0, st.path[1]) local p, t = ride(A, 0)
      if not p then fail("cart", "step %d: no ride from %02X (P1 on %02X)", i, st.path[1], cell(0)) return end
      local c = cell(0)
      if same(p, st.path) then ok() else fail("cart", "step %d: way %s, Unity's %s", i, H(p), H(st.path)) end
      expect(c == st.out, "cart", "step %d: dropped on %02X, Unity's %02X", i, c, st.out)
      info("cart", "step %d: %d cells in %d frames", i, #p, t)
      place(0, 0x11) wait(10)
    else
      local R = st.routes
      local from, seen = 1, {}
      for n = 1, 14 do
        clear(A)
        place(0, R[from][1]) local p, t = ride(A, 0)
        if not p then fail("cart", "ride %d: none from %02X (P1 on %02X)", n, R[from][1], cell(0)) return end
        local to
        for k = 1, #R do if k ~= from then
          local w = {} for _, c in ipairs(R[from]) do w[#w + 1] = c end for j = #R[k], 1, -1 do w[#w + 1] = R[k][j] end
          if same(p, w) then to = k end
        end end
        if not to then fail("cart", "ride %d from %02X: way %s is none of Unity's", n, R[from][1], H(p)) return end
        ok() seen[from * 8 + to] = true
        info("cart", "ride %d: %d to %d, %d cells in %d frames", n, from, to, #p, t)
        local out = 2 * R[to][1] - R[to][2]
        expect(cell(0) == out, "cart", "ride %d: dropped on %02X, Unity's %02X", n, cell(0), out)
        place(0, 0x11) wait(10) from = to
      end
      local n = 0 for _ in pairs(seen) do n = n + 1 end
      expect(n >= 5, "cart", "only %d different ways in 14 rides (Unity: any other station)", n)
    end
  end
end

-- ---- what falls from the sky (asm/arena2.asm !ST) : 2, 10-4, 11-4, 19 and the rocket blocks
local ST, FL = 0x13400, 0x1052
local function strikes(k) local t = {} for i = 0, 15 do if r(ST + 4 * i + 3) ~= 0 and r(ST + 4 * i + 2) == k then t[#t + 1] = {i = i, from = r(ST + 4 * i), to = r(ST + 4 * i + 1), age = r(ST + 4 * i + 3)} end end return t end
local function until_(c, n) local t = 0 while t < n do local v = c() if v then return v, t end t = t + 1 wait() end end
local function far_seats(c) for s = 0, 3 do place(s, (c & 15) < 8 and 0x1D or 0x11) end end
local function burning(c) return r(FL + c) & 7 ~= 0 end
local function salvo(c)                     -- Unity's SalvoTarget
  local x, y = (c & 15) - 1, (c >> 4) - 1
  local o = (x + y) % 2 == 0 and 3 or 4
  local t = {c}
  for i = 1, 2 do
    local a, b = (x + (i == 1 and 4 or 9)) % 13, (y + (i == 1 and o or 11 - o)) % 11
    if a & b & 1 ~= 0 then b = b + 1 end
    t[#t + 1] = (b + 1) * 16 + a + 1
  end
  return t
end
function T.falls(A)
  clear(A)
  local n0 = A.st == 1 and 1 or 3
  local last
  for round = 1, 3 do
    local t, n = until_(function() local t = strikes(1) return #t > 0 and t end, 900)
    if not t then fail("falls", "round %d: nothing came in 900 frames", round) return end
    if round == 1 then clear(A) end
    local k0 = G.k
    if last then expect(math.abs(k0 - last - 242) < 24, "falls", "round %d: %d frames after the one before (Unity 240)", round, k0 - last) end
    last = k0
    table.sort(t, function(a, b) return a.i > b.i end)
    expect(#t == n0, "falls", "%d marks, Unity %d", #t, n0)
    if n0 == 3 then local u = salvo(t[1].to) for i = 2, 3 do expect(t[i] and t[i].to == u[i], "falls", "mark %d on %02X, Unity %02X", i, t[i] and t[i].to or 0, u[i]) end end
    for _, q in ipairs(t) do expect(free(A, q.to), "falls", "a mark on a wall %02X", q.to) end
    far_seats(t[1].to)
    wait(20) if round == 1 then G.shot("falls_mark_" .. A.st + 1) end
    until_(function() return r(ST + 4 * t[1].i + 3) >= 64 end, 200)
    if round == 1 then G.shot("falls_down_" .. A.st + 1) end
    local _, d = until_(function() return bomb_at(t[1].to) end, 60)
    expect(d, "falls", "no bomb landed on %02X", t[1].to)
    if d then
      local b = bomb_at(t[1].to)
      expect(r(0x0E54 + b) & 15 == 1, "falls", "its range %02X", r(0x0E54 + b))
      expect(math.abs(G.k - k0 - 144) < 8, "falls", "it landed after %d frames", G.k - k0)
      local _, e = until_(function() return burning(t[1].to) end, 160)
      expect(e and math.abs(G.k - k0 - 240) < 14, "falls", "it burst after %d frames (Unity 240)", G.k - k0)
    end
  end
end
function T.volcano(A)
  clear(A)
  local eyes = until_(function() local t = strikes(3) return #t > 0 and t end, 1100)
  if not eyes then fail("volcano", "no volcano woke") return end
  local k0, got = G.k, {}
  expect(sym(A, eyes[1].from) == "O", "volcano", "eyes on %02X", eyes[1].from)
  wait(16) G.shot("volcano_eyes")
  local seen = {}
  for _ = 1, 130 do
    for _, q in ipairs(strikes(2)) do if q.age < 3 and not seen[q.i] then seen[q.i] = true got[#got + 1] = {G.k - k0, q.to, q.i} if #got == 2 then G.shot("volcano_up") end end end
    wait()
  end
  local two = #find(A, "O") > 1
  expect(#got == 5 or two and #got > 5, "volcano", "%d rocks, Unity 5", #got)
  if #got == 0 then return end
  info("volcano", "rocks at %s", table.concat((function() local o = {} for _, g in ipairs(got) do o[#o + 1] = string.format("%d:%02X", g[1], g[2]) end return o end)(), " "))
  local g = got[#got]
  until_(function() return r(ST + 4 * g[3] + 3) >= 78 end, 300) G.shot("volcano_down")
  place(0, g[2]) G.mortal[0] = nil
  local _, t = until_(function() return burning(g[2]) or r(FL + g[2]) & 0x10 ~= 0 and r(FL + g[2]) & 0x20 ~= 0 end, 80)
  expect(t, "volcano", "nothing burned on %02X", g[2])
  expect(two or math.abs(G.k - k0 - g[1] - 180) < 10, "volcano", "a rock fell after %d frames (Unity 180)", G.k - k0 - g[1])
  for _, d in ipairs({1, -1, 16, -16}) do if free(A, g[2] + d) then local near = false for _, h in ipairs(got) do if h[2] == g[2] + d then near = true end end if not near then expect(not burning(g[2] + d), "volcano", "its fire went to %02X", g[2] + d) end end end
end
function T.rocket(A)
  clear(A)
  for n, c in ipairs(find(A, "K")) do if n > 2 then break end
    far_seats(c)
    if r(FL + c) & 0x80 == 0 then break end
    local side for _, d in ipairs({1, -1, 16, -16}) do if kind(A, c + d) ~= "#" then side = c + d end end
    flame(side, 1) local v = r(FL + c) w(FL + c, v | 5) wait(12) if r(FL + c) ~= 0 then w(FL + c, v) end
    local q = until_(function() local t = strikes(0) return t[1] end, 20)
    if not expect(q, "rocket", "no rocket from %02X ($1052=%02X id %02X)", c, r(FL + c), r(0x2500 + c)) then return end
    local k0 = G.k
    expect(r(FL + c) & 0x80 == 0, "rocket", "the block %02X still stands", c)
    wait(15) G.shot("rocket_up") wait(100) G.shot("rocket_mark")
    until_(function() return r(ST + 4 * q.i + 3) >= 195 end, 400) G.shot("rocket_down")
    local _, t = until_(function() return burning(q.to) end, 60)
    expect(t and math.abs(G.k - k0 - 360) < 16, "rocket", "it fell after %d frames (Unity 360)", G.k - k0)
    wait(60)
  end
end
-- ---- dynamite / explosives: the cells their fire reaches
function T.blast(A)
  for n, c in ipairs(find(A, A.st == 13 and "D" or "X")) do if n > 2 then break end
    clear(A) far_seats(c) wait(4)
    if r(FL + c) & 0x80 == 0 then break end               -- (the first one's fire set it off)
    local want, x5 = {}, A.st ~= 13
    local function ray(o, n) want[o] = true for _, d in ipairs({1, -1, 16, -16}) do for i = 1, n do local q = o + d * i if not free(A, q) and q ~= c then break end want[q] = true end end end
    if x5 then ray(c, 5) else ray(c, 2) for _, d in ipairs({2, -2, 32, -32}) do if free(A, c + d) then ray(c + d, 2) end end end
    local v = r(FL + c) w(FL + c, v | 5) wait(9) if r(FL + c) & 0x80 ~= 0 then w(FL + c, v) end
    local got = {}
    for _ = 1, 50 do for y = 1, 11 do for x = 1, 13 do if (y * 16 + x == c or free(A, y * 16 + x)) and burning(y * 16 + x) then got[y * 16 + x] = true end end end if _ == 14 then G.shot("blast_" .. A.st + 1) end wait() end
    local a, b = {}, {}
    for q in pairs(want) do if not got[q] then a[#a + 1] = string.format("%02X", q) end end
    for q in pairs(got) do if not want[q] then b[#b + 1] = string.format("%02X", q) end end
    if not x5 or #find(A, "XK") > 1 then b = {} end      -- (what its fire sets off burns too)
    expect(#a == 0 and #b == 0, "blast", "%02X: no fire on %s; too much on %s", c, table.concat(a, " "), table.concat(b, " "))
  end
end
function T.boiler(A)
  clear(A) for s = 1, 3 do place(s, 0x1D) end
  local so = find(A, "!")
  local fire = function() for _, c in ipairs(cells(A, function(c) local q = sym(A, c) return q >= "a" and q <= "z" end)) do if burning(c) then return c end end end
  for _ = 1, 400 do if fire() then fail("boiler", "the fuse burns with no bomb in the boiler") break end wait() end
  for n, c in ipairs(so) do if n > 1 then break end
    place(0, c) wait(8) hold(0, "a") wait(4) hold(0, "") wait(4)
    if not expect(bomb_at(c), "boiler", "no bomb laid on the socket %02X", c) then return end
    local k0 = G.k place(0, 0x1D)
    local _, t = until_(function() return not bomb_at(c) end, 200)
    expect(t and t < 50, "boiler", "the bomb was taken after %s frames (Unity 30)", tostring(t))
    local f, t2 = until_(fire, 300)
    if not expect(f, "boiler", "no fire on the fuse") then return end
    expect(sym(A, f) == "a", "boiler", "the fire starts at %s, Unity a", sym(A, f))
    info("boiler", "fire %d frames after the bomb (Unity 173)", G.k - k0)
    local k1, last, max = G.k, "a", 0
    local seen = {a = 0}
    for _ = 1, 80 do for _, q in ipairs(cells(A, function(q) local z = sym(A, q) return z >= "a" and z <= "z" end)) do if burning(q) and not seen[sym(A, q)] then seen[sym(A, q)] = G.k - k1 end end if _ == 20 then G.shot("boiler") end wait() end
    for z = 97, 122 do local ch = string.char(z) if #find(A, ch) > 0 then expect(seen[ch], "boiler", "%s did not burn", ch) max = math.max(max, seen[ch] or 0) end end
    info("boiler", "the last cell after %d frames", max)
    until_(function() return not fire() end, 100) local k2 = G.k
    local f2 = until_(fire, 500)
    expect(f2, "boiler", "no second fire") info("boiler", "again %d frames later (Unity 378)", G.k - k2)
  end
end
function T.shock(A)
  local at = find(A, "ey")
  clear(A) for s = 0, 3 do place(s, 0x1D) end
  local first, times, state = {}, {}, {}
  for _ = 1, 2400 do
    for _, c in ipairs(at) do local on = r(0x2500 + c) >= A.shockid and r(0x2500 + c) <= A.shockid + 1
      if on and not state[c] then first[c] = first[c] or {} table.insert(first[c], G.k) if #times == 0 then G.shot("shock") times[1] = 1 end
      elseif not on and state[c] then first[c].len = G.k - first[c][#first[c]] end
      state[c] = on end
    if _ % 60 == 0 then clear(A) end
    wait()
  end
  local starts = {}
  for _, c in ipairs(at) do
    local f = first[c]
    if expect(f and #f >= 2, "shock", "%02X sparked %d times in 2400 frames", c, f and #f or 0) then
      starts[f[1]] = true
      expect(f.len and math.abs(f.len - 120) < 8, "shock", "%02X: on for %s frames (Unity 120)", c, tostring(f.len))
      for i = 2, #f do expect(f[i] - f[i - 1] > 450 and f[i] - f[i - 1] < 870, "shock", "%02X: again after %d frames (Unity 480-840)", c, f[i] - f[i - 1]) end
    end
  end
  local n = 0 for _ in pairs(starts) do n = n + 1 end expect(n > 1 or #at == 1, "shock", "all at once")
  local c = at[1] G.mortal[0] = true G.hit = {}
  place(0, c) for _ = 1, 1000 do wait() place(0, c) if G.hit[0] then break end end
  expect(G.hit[0], "shock", "nobody hurt on %02X", c) G.mortal[0] = nil
end
function T.worm(A)
  clear(A) for s = 0, 3 do place(s, 0x1D) end
  local W0, n, ok4, k, seen = A.wormid, 0, {}, {}, {}
  for _, c in ipairs(find(A, "W")) do for _, d in ipairs({2, -2, 32, -32}) do ok4[c + d] = true end end
  for t = 1, 1500 do
    for y = 1, 11 do for x = 1, 13 do local c = y * 16 + x
      local on = r(0x2500 + c) == W0 + 1
      if on and not seen[c] then n = n + 1 k[#k + 1] = G.k expect(ok4[c], "worm", "a head on %02X", c) if n == 1 then G.shot("worm") end end
      seen[c] = on end end
    wait()
  end
  expect(n >= 3, "worm", "%d bites in 1500 frames", n)
  info("worm", "%d bites: %s", n, table.concat(k, " "))
end
function T.portal(A)
  clear(A) for s = 1, 3 do place(s, 0xBD - s) end
  for _, ch in ipairs({"B", "R", "G"}) do
    local t = find(A, ch)
    if #t == 4 then t[3], t[4] = t[4], t[3] end
    for i, c in ipairs(t) do
      local side, d for n, v in pairs(DIR) do if kind(A, c + v) == "." then side, d = c + v, BACK[n] end end
      place(0, side) wait(8) hold(0, d)
      local q = until_(function() return cell(0) ~= side and cell(0) ~= c and cell(0) end, 60) hold(0, "")
      expect(q == t[i % #t + 1], "portal", "%s %02X leads to %s, Unity %02X", ch, c, q and string.format("%02X", q) or "nowhere", t[i % #t + 1]) wait(10)
    end
  end
end
function T.ice(A)
  clear(A) for s = 1, 3 do place(s, 0x1D) end
  local z = find(A, "z") local n = 0
  for _, c in ipairs(z) do
    local side, d for nm, v in pairs(DIR) do if kind(A, c + v) == "." then side, d = c + v, BACK[nm] end end
    if side and n < 3 then n = n + 1
      local id0 = r(0x2500 + c)
      place(0, side) wait(8) hold(0, d) until_(function() return cell(0) == c end, 60) wait(12) hold(0, "") wait(3)
      local id1 = r(0x2500 + c) expect(id1 == A.iceid + 1, "ice", "%02X: id %02X after the first step (was %02X)", c, id1, id0)
      hold(0, BACK[d]) until_(function() return cell(0) == side end, 60) wait(8) hold(0, "") wait(3)
      expect(r(0x2500 + c) == A.iceid + 1, "ice", "%02X: id %02X when first left, Unity only cracked", c, r(0x2500 + c)) if n == 1 then G.shot("ice_crack") end
      hold(0, d) until_(function() return cell(0) == c end, 60) wait(8) hold(0, BACK[d]) until_(function() return cell(0) == side end, 60) wait(10) hold(0, "")
      expect(r(0x2500 + c) == A.iceid + 2 and r(FL + c) ~= 0, "ice", "%02X: id %02X $1052=%02X after the second step", c, r(0x2500 + c), r(FL + c)) if n == 1 then G.shot("ice_hole") end
      hold(0, d) wait(40) hold(0, "") expect(cell(0) == side, "ice", "he walks into the hole %02X", c)
    end
  end
  expect(n > 0, "ice", "no ice to test")
end
-- ---- springs: 4 = a random cell up to 3 steps away, off the screen; the geysers and springboards = 4 cells the way he holds
function T.spring(A)
  clear(A) for s = 1, 3 do place(s, 0x1D) end wait(4)
  local S0 = A.st == 3
  local park = cells(A, function(c) if kind(A, c) ~= "." then return false end for _, v in ipairs({1, -1, 16, -16}) do if kind(A, c + v) == "*" then return false end end return true end)[1]
  local at = find(A, S0 and "S" or A.st == 19 and "G" or "s")
  local landed = {}
  for n, c in ipairs(at) do if n > 4 then break end
    for _, d in ipairs(S0 and {"", "", ""} or {"", "right", "left", "up", "down"}) do
      clear(A) if n + #d > 1 and r(0x1782) & 2 ~= 0 then   -- he bounces in place on a geyser: a way held must take him off it
        local w0, off = cell(0)
        for _, e in ipairs({"right", "left", "down", "up"}) do hold(0, e) _, off = until_(function() return cell(0) ~= w0 and r(0x1782) & 2 == 0 end, 260) if off then break end end
        if not expect(off, "spring", "%02X: no way held takes him off it", w0) then return end
      end
      hold(0, "") until_(function() if r(0x0680 + r(0x17FA)) == 0 then place(0, park) end return r(0x1782) & 2 == 0 and cell(0) == park end, 200) wait(8)
      hold(0, d) wait(2) place(0, c)   -- (the way held when it throws)
      local _, t = until_(function() return r(0x1782) & 2 ~= 0 end, 30)
      if not expect(t, "spring", "%02X does not throw (on %02X, $1152=%02X $1782=%02X $15A2=%02X id %02X)", c, cell(0), r(0x1152 + c), r(0x1782), r(0x15A2), r(0x2500 + c)) then return end
      hold(0, d)
      local hmax, k0, fly = 0, G.k, nil
      local _, t2 = until_(function() local h = r(0x0680 + r(0x17FA)) hmax = math.max(hmax, h) if h > 20 and not fly then fly = G.k end if n == 1 and h > 40 and not landed.shot then landed.shot = true G.shot("spring_" .. A.st + 1) end return fly and h == 0 end, 200)
      hold(0, "") local q = cell(0)
      if not expect(t2, "spring", "%02X: he never lands", c) then return end
      if S0 then
        local dist = {[c] = 0} local todo = {c}
        while #todo > 0 do local a = table.remove(todo, 1) for _, v in ipairs({1, -1, 16, -16}) do if free(A, a + v) and not dist[a + v] then dist[a + v] = dist[a] + 1 todo[#todo + 1] = a + v end end end
        expect(dist[q] and dist[q] <= 3 and q ~= c, "spring", "%02X threw him onto %02X, %s steps away", c, q, tostring(dist[q]))
        expect(hmax > 200, "spring", "only %d pixels high", hmax) landed[q] = true
      else
        local x, y = c & 15, c >> 4
        if d == "right" then x = x + 4 elseif d == "left" then x = x - 4 elseif d == "up" then y = y - 4 elseif d == "down" then y = y + 4 end
        if x > 13 then x = x - 13 elseif x < 1 then x = x + 13 end
        if y > 11 then y = 1 elseif y < 1 then y = 11 end
        if free(A, y * 16 + x) and kind(A, y * 16 + x) == "." then expect(q == y * 16 + x, "spring", "%02X held %s: lands on %02X, Unity %02X", c, d, q, y * 16 + x) end
      end
      info("spring", "%02X %s: %02X, %d frames, %d pixels high", c, d, q, t2, hmax)
      local px0, py0 = px(0) expect((px0 - (q & 15) * 16) % 16 == (px0 & 15) , "spring", "") wait(4)
    end
  end
end
-- a bomb kicked into a portal comes out of the next one, thrown toward the one after it
function T.portalbomb(A)
  clear(A) for s = 1, 3 do place(s, 0x67) end
  local did = 0
  for _, ch in ipairs({"B", "R", "G"}) do
    local t = find(A, ch) if #t == 4 then t[3], t[4] = t[4], t[3] end
    for i, c in ipairs(t) do
      local d, v for n, q in pairs(DIR) do if kind(A, c + q) == "." and kind(A, c + 2 * q) == "." and kind(A, c + 3 * q) == "." then d, v = BACK[n], q end end
      if d and did < 6 then did = did + 1
        clear(A) hold(0, "") w(0x4ED5, r(0x4ED5) | 2)
        place(0, c + 2 * v) wait(6) hold(0, "a") wait(4) hold(0, "") wait(3) hold(0, BACK[d]) until_(function() return cell(0) == c + 3 * v end, 60) wait(8)
        hold(0, d)
        local b = bomb_at(c + 2 * v) if not expect(b, "portalbomb", "no bomb on %02X", c + 2 * v) then return end
        local dest, nxt = t[i % #t + 1], t[(i + 1) % #t + 1]
        local dx, dy = (nxt & 15) - (dest & 15), (nxt >> 4) - (dest >> 4)
        local step = math.abs(dx) >= math.abs(dy) and (dx > 0 and 1 or -1) or (dy > 0 and 16 or -16)
        local q = until_(function() local z = r(0x0E7C + b) return z == dest and z end, 90) hold(0, "")
        if expect(q, "portalbomb", "%s: kicked into %02X, never on %02X (now %02X)", ch, c, dest, r(0x0E7C + b)) then
          until_(function() return r(0x0E90 + b) & 0xF8 ~= 0 end, 10)
          if did == 1 then wait(8) G.shot("portal_bomb") end
          until_(function() return r(0x0E90 + b) & 0xF8 == 0 or r(0x0E40 + b) == 0 end, 90)
          local e = r(0x0E7C + b) local far = (e - dest) / step
          expect(r(0x0E40 + b) ~= 0 and far == math.floor(far) and far >= 3 or not free(A, dest + 3 * step), "portalbomb", "%s: out of %02X onto %02X, Unity 3 cells %+d", ch, dest, e, step)
          info("portalbomb", "%s %02X -> %02X -> %02X", ch, c, dest, e)
        end
        until_(function() return #bombs() == 0 end, 300) wait(40)
      end
    end
  end
  expect(did > 0, "portalbomb", "no portal with a straight way in")
end
