--[[ Auction Buddy's figure (FA.Buddy): a stick figure with a gavel in a round window, the size of the auctioneer's
     portrait and laid over it. He takes each thing posted in from the bags' side, holds it up, puts it over to the
     auctions' side and knocks it down; one cancelled he takes down and throws back. Scanning, he looks through a
     spyglass. Left alone he has habits and he dances; he looks at the pointer and waves when it comes close.
     Moved as the angler and the cook are (Waterline.lua): a pose is followed softly at any frame rate, elbows and
     knees swing over, he breathes and shifts his weight. Everything here is drawn and nothing is asked of the game. ]]

local ADDON, FA = ...
local Buddy = {}
FA.Buddy = Buddy

local TEX = "Interface\\AddOns\\" .. tostring(ADDON) .. "\\Textures\\"
local K = 0.7                                             -- a pixel to one of his units
local SIZE, FLOOR = 52, 42                                -- his window, and how far down it his ledge is
Buddy.SIZE = SIZE
local HIP, BACK, ARM, LEG, SW, HW, FOOT, HEAD = 18.5, 12, 6.9, 9.7, 2, 1.5, 2.8, 4.6
local INK, RIM = { 0.95, 0.85, 0.56 }, { 0.08, 0.05, 0.02 }
local sin, cos, abs, max, min, pi = math.sin, math.cos, math.abs, math.max, math.min, math.pi

local function soft(dt, rate) return 1 - math.exp(-dt * rate) end
local function mix(a, b, t) return a + (b - a) * t end
local function ease(x) x = max(0, min(1, x)); return x * x * (3 - 2 * x) end
-- two bones of one length from a to b, bent to one side: where the joint is
local function joint(x0, y0, x1, y1, len, side)
  local dx, dy = x1 - x0, y1 - y0
  local d = max(0.01, math.sqrt(dx * dx + dy * dy))
  local h = math.sqrt(max(0, len * len - d * d / 4))
  return (x0 + x1) / 2 - dy / d * h * side, (y0 + y1) / 2 + dx / d * h * side
end
local function reach(x0, y0, x1, y1, len)                 -- no further than the arm is long
  local dx, dy = x1 - x0, y1 - y0
  local d = math.sqrt(dx * dx + dy * dy)
  local s = d > len * 2 and len * 2 / d or 1
  return x0 + dx * s, y0 + dy * s
end
local function Glide()                                    -- going over to something else: left behind little by little
  local was, off, turned, left = {}, {}, false, 1
  return function(i, v)
    if turned and was[i] then off[i] = was[i] - v end
    v = v + (off[i] or 0) * left
    was[i] = v
    return v
  end, function(now, dt) turned, left = now, now and 1 or left * math.exp(-dt * 8) end
end
local function Swing()                                    -- an elbow or a knee swings over to its other side, not at once
  local bends = { {}, {}, {}, {} }
  return function(i, x, y, dt, speed)
    local b = bends[i]
    local dx, dy = x - (b[1] or x), y - (b[2] or y)
    local go = min(1, (speed or 90) * dt / max(0.01, math.sqrt(dx * dx + dy * dy)))
    b[1], b[2] = (b[1] or x) + dx * go, (b[2] or y) + dy * go
    return b[1], b[2]
  end
end

-- gavel hand x, y; free hand x, y; lean (to the auctions is +); knees; the gavel's angle (90 straight up, 0 flat to the right)
local POSES = {
  idle = { 6, 14.5, -5.5, 14.5, 0, 0.6, -76 },
  dip = { 6, 16, -13, 10, -6.5, 3.2, -60 },               -- to the row of the bags
  lift = { 6.5, 15, -1, 41, -1, 0.3, -72 },               -- held up to be seen
  hang = { 4, 15, 11.5, 35, 6, 0.9, -95 },                -- over to the auctions
  raise = { 8, 29, -5, 15, 1, 0.4, 128 },                 -- the gavel up
  strike = { 11, 16.5, -5, 14, 3, 1.6, 4 },               -- and down: sold
  take = { 4, 15, 11.5, 36, 6, 0.6, -95 },                -- off the auctions
  pull = { 6, 15, 3, 23, 0, 1.2, -80 },
  toss = { 6.5, 16, -12, 23, -5, 0.8, -62 },              -- back to the bags
  spy = { 6, 14.5, 3, 33, 0, 0.6, -76 },                  -- a spyglass at the eye
}
local RATE = { idle = 7, dip = 18, lift = 16, hang = 15, raise = 15, strike = 26, take = 16, pull = 15, toss = 18, spy = 8 }
-- what he does when left alone, and how long each takes; UP: the ones he has to be on his feet for
local MOVES = { scratch = 2.4, look = 3, step = 1.1, tap = 2.2, nod = 1.8, stretch = 2.8, coin = 1.9, polish = 2.6, groove = 4.8, disco = 4.5,
  floss = 3.4, kick = 4.3, spin = 1.5, jacks = 3.4, juggle = 2.4, lean = 3.6, wave = 2.2 }
local UP = { groove = true, disco = true, floss = true, kick = true, spin = true, jacks = true, juggle = true, lean = true, step = true, tap = true,
  stretch = true, scratch = true, polish = true }
local DANCES = { "groove", "disco", "floss", "kick", "jacks" }
local HABITS = { "scratch", "look", "step", "tap", "nod", "stretch", "coin", "polish", "juggle", "juggle", "lean", "spin" }
for _ = 1, 2 do for _, d in ipairs(DANCES) do HABITS[#HABITS + 1] = d end end
Buddy.MOVES = MOVES
-- one thing posted or cancelled: pose, how long, what happens as it starts
local POST = { { "dip", 0.17 }, { "lift", 0.27, "pick" }, { "hang", 0.22 }, { "raise", 0.13, "put" }, { "strike", 0.33, "knock" } }
local CANCEL = { { "take", 0.22 }, { "pull", 0.26, "pick" }, { "toss", 0.2 }, { "toss", 0.2, "put" } }

local M = { K = K, HIP = HIP, BACK = BACK, ARM = ARM, LEG = LEG, SW = SW, HW = HW, FOOT = FOOT, HEAD = HEAD, sin = sin, cos = cos, abs = abs, max = max, min = min, pi = pi, soft = soft, mix = mix, ease = ease, joint = joint, reach = reach, POSES = POSES, RATE = RATE, MOVES = MOVES, UP = UP, DANCES = DANCES, HABITS = HABITS }
local function free(...)                                  -- drawn where it is, between two pixels too
  for i = 1, select("#", ...) do
    local t = select(i, ...)
    if t and t.SetSnapToPixelGrid then t:SetSnapToPixelGrid(false); t:SetTexelSnappingBias(0) end
  end
end

--[[ parent: what his window is on; b.frame is the window, for the caller to place. b.Post(icon), b.Cancel(icon): the
     thing's icon, which comes in at one side of the window and leaves at the other. b.Scan(), b.Found(bad), b.Rest(on): nothing left to do. b.Act(name): one of Buddy.MOVES now.
     b.Hint("post" or "cancel" or nil): the pointer is on that button. ]]
function Buddy.New(parent)
  local f = CreateFrame("Frame", nil, parent)
  f:SetSize(SIZE, SIZE)
  if f.SetClipsChildren then f:SetClipsChildren(true) end
  if f.SetFrameLevel and parent.GetFrameLevel then pcall(function() f:SetFrameLevel((parent:GetFrameLevel() or 0) + 40) end) end
  local b = { frame = f }
  -- the window's ground: dark and round, a little lit from above
  local ground, lit = f:CreateTexture(nil, "BACKGROUND", nil, 0), f:CreateTexture(nil, "BACKGROUND", nil, 1)
  ground:SetTexture(TEX .. "disc"); ground:SetAllPoints(); ground:SetVertexColor(0.13, 0.08, 0.03, 1)
  lit:SetTexture(TEX .. "disc"); lit:SetSize(SIZE * 0.72, SIZE * 0.72); lit:SetPoint("CENTER", 0, 3); lit:SetVertexColor(0.5, 0.3, 0.1, 0.3)
  local function tex(name, sub)
    local t = f:CreateTexture(nil, "ARTWORK", nil, sub or 0)
    if name then t:SetTexture(TEX .. name) end
    free(t)
    return t
  end
  local function tint(t, c, a) if t.SetVertexColor then t:SetVertexColor(c[1], c[2], c[3], a or 1) end end

  local ox, oy, placed = 0, 0, false                      -- where his feet are
  local home = { SIZE / 2, FLOOR }
  local sx, jump = 1, 0
  local function at(x, y) return ox + x * K * sx, oy - jump - y * K end

  -- the ledge
  local plank, under = f:CreateTexture(nil, "ARTWORK", nil, -2), f:CreateTexture(nil, "ARTWORK", nil, -2)
  plank:SetColorTexture(0.54, 0.38, 0.19, 1); under:SetColorTexture(0.16, 0.10, 0.04, 1)
  plank:SetSize(22, 2); under:SetSize(22, 1.5); free(plank, under)

  -- a limb: a line with a round end, once dark and a little fatter and once in his own colour
  local limbs, n = {}, 0
  local function limb(x0, y0, x1, y1, thick)
    n = n + 1
    local l = limbs[n]
    if not l then
      l = { rim = f.CreateLine and f:CreateLine(nil, "ARTWORK", nil, 1), ink = f.CreateLine and f:CreateLine(nil, "ARTWORK", nil, 3), rdot = tex("disc", 1), dot = tex("disc", 3) }
      for _, x in ipairs({ l.rim, l.ink }) do if x then x:SetTexture(TEX .. "limb") end end
      tint(l.rdot, RIM); tint(l.dot, INK)
      if l.rim then tint(l.rim, RIM); tint(l.ink, INK); free(l.rim, l.ink) end
      limbs[n] = l
    end
    local ax, ay = at(x0, y0)
    local bx, by = at(x1, y1)
    if l.rim then
      l.rim:SetThickness(thick * 1.25 + 2.4); l.ink:SetThickness(thick * 1.25)
      for _, x in ipairs({ l.rim, l.ink }) do x:SetStartPoint("TOPLEFT", f, ax, -ay); x:SetEndPoint("TOPLEFT", f, bx, -by); x:Show() end
    end
    l.rdot:SetSize(thick * 1.07 + 2.2, thick * 1.07 + 2.2); l.dot:SetSize(thick * 1.07, thick * 1.07)
    for _, x in ipairs({ l.rdot, l.dot }) do x:ClearAllPoints(); x:SetPoint("CENTER", f, "TOPLEFT", bx, -by); x:Show() end
  end
  local function disc(sub, c) local t = tex("disc", sub); tint(t, c); return t end
  local head, headRim = disc(3, INK), disc(1, RIM)
  head:SetSize(HEAD * 2 * K, HEAD * 2 * K); headRim:SetSize(HEAD * 2 * K + 2.2, HEAD * 2 * K + 2.2)
  local hands = { { disc(3, INK), disc(1, RIM) }, { disc(3, INK), disc(1, RIM) } }
  for _, h in ipairs(hands) do h[1]:SetSize(2.5 * K, 2.5 * K); h[2]:SetSize(2.5 * K + 2.2, 2.5 * K + 2.2) end
  -- the gavel's head: a short fat line across the end of its handle
  local mallet, malletRim = f.CreateLine and f:CreateLine(nil, "ARTWORK", nil, 4), f.CreateLine and f:CreateLine(nil, "ARTWORK", nil, 2)
  if mallet then
    mallet:SetColorTexture(INK[1], INK[2], INK[3], 1); malletRim:SetColorTexture(RIM[1], RIM[2], RIM[3], 1)
    mallet:SetThickness(3.6 * K); malletRim:SetThickness(3.6 * K + 2.2); free(mallet, malletRim)
  end
  -- the spyglass, a coin, the knock, and what he carries
  local glass = { f.CreateLine and f:CreateLine(nil, "ARTWORK", nil, 5), f.CreateLine and f:CreateLine(nil, "ARTWORK", nil, 5) }
  if glass[1] then
    glass[1]:SetColorTexture(INK[1], INK[2], INK[3], 1); glass[2]:SetColorTexture(0.79, 0.64, 0.29, 1)
    glass[1]:SetThickness(2.8); glass[2]:SetThickness(3.8); free(glass[1], glass[2])
  end
  local penny = tex("disc", 5); tint(penny, { 1, 0.85, 0.29 }); penny:Hide()
  local sparks = {}
  for i = 1, 3 do
    sparks[i] = f.CreateLine and f:CreateLine(nil, "ARTWORK", nil, 5)
    if sparks[i] then sparks[i]:SetColorTexture(1, 0.93, 0.67, 1); sparks[i]:SetThickness(1.2); sparks[i]:Hide() end
  end
  local carried, carriedBack = f:CreateTexture(nil, "OVERLAY", nil, 2), f:CreateTexture(nil, "OVERLAY", nil, 1)
  carriedBack:SetColorTexture(0, 0, 0, 1); carried:Hide(); carriedBack:Hide(); free(carried, carriedBack)
  local function showIcon(icon, x, y, size, alpha)
    carried:SetTexture(icon); carried:SetSize(size, size); carriedBack:SetSize(size + 2, size + 2)
    for _, t in ipairs({ carried, carriedBack }) do t:ClearAllPoints(); t:SetPoint("CENTER", f, "TOPLEFT", x, -y); t:SetAlpha(alpha); t:Show() end
  end

  local pose, aim, feet = { unpack(POSES.idle) }, { unpack(POSES.idle) }, { -4, 4.5 }
  local glide, turn = Glide()
  local swing = Swing()
  local t, stage, began, doing = 0, "idle", 0, nil
  local script, si, stepAt, kind, item, carrying, fly = nil, 1, nil, "post", nil, false, nil
  local knock, knockAt, verdict, resting = 0, nil, nil, false
  local hop, crouch = nil, 0
  local breathing, effort = math.random() * 6, 0
  local habit, hBegan, hEase, pause, stepTo = nil, 0, 0, 2, { 1, 0 }
  local dangle, forced, hint, waved = 0, nil, nil, 0

  local function fire(what)
    if what == "pick" and item then carrying = true; item.t0 = t; item.dur = 0.17 + min(0.1, math.sqrt((item.from[1] - ox) ^ 2 + (item.from[2] - oy) ^ 2) / 2400)
    elseif what == "put" and item then fly = { icon = item.icon, t0 = t, to = item.to }; carrying = false; item = nil
    elseif what == "knock" then knockAt = t + 0.06 end
  end

  -- a function reaches no more than 60 names outside itself: the numbers and the pieces go in by two tables
  local A = { head = head, headRim = headRim, hands = hands, mallet = mallet, malletRim = malletRim, glass = glass, penny = penny, sparks = sparks, carried = carried, carriedBack = carriedBack, plank = plank, under = under }
  local function frame(dt)
    local K, HIP, BACK, ARM, LEG, SW, HW, FOOT, HEAD, sin, cos, abs, max, min, pi, soft, mix, ease, joint, reach, POSES, RATE, MOVES, UP, DANCES, HABITS = M.K, M.HIP, M.BACK, M.ARM, M.LEG, M.SW, M.HW, M.FOOT, M.HEAD, M.sin, M.cos, M.abs, M.max, M.min, M.pi, M.soft, M.mix, M.ease, M.joint, M.reach, M.POSES, M.RATE, M.MOVES, M.UP, M.DANCES, M.HABITS
    local head, headRim, hands, mallet, malletRim, glass, penny, sparks, carried, carriedBack, plank, under = A.head, A.headRim, A.hands, A.mallet, A.malletRim, A.glass, A.penny, A.sparks, A.carried, A.carriedBack, A.plank, A.under
    dt = max(0.001, min(0.05, dt)); t = t + dt
    -- what he is doing, and which pose that is just now
    local name = "idle"
    if script then
      local step = script[si]
      if not stepAt then stepAt = t; fire(step[3]) end
      name = step[1]
      if t - stepAt >= step[2] then
        si, stepAt = si + 1, nil
        if si > #script then script = nil; stage = resting and "sit" or "idle" end
      end
    elseif stage == "scan" then name = "spy"
    elseif stage ~= "sit" and hint and not habit then name = hint == "post" and "raise" or "take" end
    local pan = stage == "scan" and not script and sin((t - began) * 2.2 - 1.2) or 0
    if knockAt and t >= knockAt then knock, knockAt = 1, nil end
    if verdict and t - verdict.t0 > 1.3 then verdict = nil end
    knock = max(0, knock - dt * 7)
    -- getting to his ledge: a hop
    if not placed then ox, oy, placed = home[1], home[2], true end
    local air = 0
    if hop then
      local q = (t - hop.t0) / hop.dur
      local z = ease(q)
      air = sin(pi * min(1, q))
      ox, oy = mix(hop.x0, hop.x1, z), mix(hop.y0, hop.y1, z) - air * hop.h
      if q >= 1 then ox, oy, hop, crouch = hop.x1, hop.y1, nil, 3.6 end
    elseif abs(home[2] - oy) > 2.5 or abs(home[1] - ox) > 2.5 then
      local d = math.sqrt((home[1] - ox) ^ 2 + (home[2] - oy) ^ 2)
      hop = { x0 = ox, y0 = oy, x1 = home[1], y1 = home[2], t0 = t, dur = 0.26 + min(0.22, d / 700), h = 7 + min(9, d * 0.08) }
      crouch = 2.4
    end
    crouch = crouch * math.exp(-dt * 9)

    local to, rate = POSES[name], soft(dt, RATE[name] * 2)
    for i = 1, 7 do aim[i] = aim[i] + (to[i] - aim[i]) * rate; pose[i] = pose[i] + (aim[i] - pose[i]) * rate end
    local ax, ay, bx, by, lean, knees, gav = pose[1], pose[2], pose[3], pose[4], pose[5], pose[6], pose[7]
    turn(name ~= doing, dt)
    doing = name
    if forced and not script and not hop then habit, hBegan, forced, stepTo = { forced, MOVES[forced] }, t, nil, { 1, 0 } end
    local busy = script ~= nil
    local taken = busy or stage == "scan" or verdict ~= nil or hop ~= nil or (hint ~= nil and stage ~= "sit")
    local sit = stage == "sit" and not hop and not (habit and UP[habit[1]])
    dangle = dangle + ((sit and 1 or 0) - dangle) * soft(dt, 6)
    -- the pointer: he looks at it, and waves when it comes close
    local lookX, lookY, near = 0, 0, false
    if not busy and GetCursorPosition and f.GetLeft and f:IsVisible() then
      local ok, mx, my = pcall(function()
        local cx, cy = GetCursorPosition()
        local s = f:GetEffectiveScale()
        return cx / s - f:GetLeft() - ox, (f:GetTop() - cy / s) - (oy - 28 * K)
      end)
      if ok and type(mx) == "number" and type(my) == "number" and abs(mx) < 400 and abs(my) < 400 then
        lookX, lookY = max(-1, min(1, mx / 80)) * 1.3, max(-1, min(1, -my / 120)) * 0.7
        near = math.sqrt(mx * mx + my * my) < 50
      end
    end
    effort = busy and min(1, effort + dt * 1.5) or effort * max(0, 1 - dt * 0.22)
    breathing = breathing + dt * (1.6 + effort * 2.6)
    local breath = sin(breathing) * (0.75 + effort * 0.55)
    -- a habit: taken up and let go of softly, and dropped when there is work
    if habit and (taken or (sit and UP[habit[1]]) or t - hBegan > habit[2]) then
      hEase = hEase - dt * 4
      if hEase <= 0 then habit, hEase, pause = nil, 0, t + 1.5 + math.random() * 4 end
    elseif habit then hEase = min(1, hEase + dt * 4)
    elseif not taken and near and t > waved then habit, hBegan, waved = { "wave", MOVES.wave }, t, t + 14
    elseif not taken and t > pause then
      local pick = HABITS[math.random(#HABITS)]
      if not sit or not UP[pick] then
        habit, hBegan = { pick, MOVES[pick] }, t
        if pick == "step" then stepTo = { math.random(2), math.random() * 2.2 - 1.1 } end
        if pick == "look" then stepTo = { math.random() < 0.5 and -1 or 1, 0 } end
      end
    end
    local does, e, since = habit and habit[1], ease(hEase), t - hBegan
    local calm = busy and 0.2 or 1
    local sway = (sin(t * 0.47) + 0.6 * sin(t * 0.31 + 2) + 0.3 * sin(t * 1.07)) * 0.8 * (sit and 0.25 or calm)
    local headX, headY = sin(t * 0.39 + 1) * 0.7 * calm + sin(t * 0.83) * 0.3 * calm + lookX, lookY
    local lift, toe, coin = 0, 0, nil
    gav = gav + sin(t * 0.6) * 1.6 * calm + breath * 0.8
    -- sat on the ledge, the legs over the edge and the gavel laid down
    if dangle > 0.01 then
      knees, ax, ay, gav = mix(knees, HIP - 1.2, dangle), mix(ax, 5.5, dangle), mix(ay, 2.6, dangle), mix(gav, 8, dangle)
      bx, by, lean = mix(bx, -5, dangle), mix(by, 1.8, dangle), mix(lean, -2, dangle)
    end
    local fdx, fup, out, gdy, gspin = { 0, 0 }, { 0, 0 }, 0, 0, 0
    local beat = since * 13.2
    local function shY0() return HIP - knees + BACK - 2 end
    sx, jump = 1, 0
    if does == "look" then lean = lean + 3.2 * e * stepTo[1]; headX = headX + 1.6 * e * stepTo[1]; headY = headY - 0.8 * e
    elseif does == "nod" then headY = headY - abs(sin(since * 3.4)) * 1.3 * e
    elseif does == "stretch" then lean = lean - 2.4 * e; by = by + 20 * e; bx = bx - 3 * e; ay = ay + 9 * e; gav = gav + 30 * e; knees = knees - 0.5 * e; headY = headY + 0.6 * e
    elseif does == "tap" then toe = max(0, sin(since * 11)) * 1.5 * e
    elseif does == "step" then
      local i, want = stepTo[1], (stepTo[1] == 1 and -4 or 4.5) + stepTo[2]
      feet[i] = feet[i] + (want - feet[i]) * soft(dt, 6)
      lift = max(0, sin(min(1, since / 0.8) * pi)) * 2 * e
      sway = sway + (i == 1 and 1.2 or -1.2) * e
    elseif does == "scratch" then bx = mix(bx, -3.4 + sin(since * 15) * 0.8, e); by = mix(by, HIP + BACK + 6.5 - knees + sin(since * 15) * 0.7, e)
    elseif does == "polish" then
      bx = mix(bx, ax + 2.5 + sin(since * 13) * 1.6, e); by = mix(by, ay + 6 + cos(since * 13) * 0.8, e); ay = ay + 5 * e; gav = mix(gav, 62, e)
      headX = headX + 1.2 * e; headY = headY - 0.9 * e
    elseif does == "coin" then                            -- a coin flicked up off the thumb, watched, and caught
      local q = since / habit[2]
      local up = max(0, min(1, (q - 0.22) / 0.5))
      local flick = ease(min(1, q / 0.22)) * (1 - ease(max(0, (q - 0.22) / 0.12))) + ease(max(0, (q - 0.66) / 0.1)) * (1 - ease(max(0, (q - 0.8) / 0.2)))
      bx = mix(bx, -6.5, e); by = mix(by, 19 + flick * 3.5, e)
      if q > 0.2 and q < 0.74 then coin = { -6.5, 23 + 4 * up * (1 - up) * 19 } end
      headY = headY + (0.5 + 4 * up * (1 - up) * 1.3) * e; headX = headX - 0.9 * e
    elseif does == "groove" then                          -- a bounce on the beat, the hips from side to side, the arms pumping
      local s2 = sin(beat / 2)
      knees = knees + (0.4 + abs(s2) * 2.2) * e; sway = sway + s2 * 2.8 * e; lean = lean + s2 * 1.2 * e
      ax = mix(ax, 8, e); ay = mix(ay, 23 + sin(beat) * 3.5, e); bx = mix(bx, -8, e); by = mix(by, 23 - sin(beat) * 3.5, e); gav = mix(gav, 80 + sin(beat) * 25, e)
      headX = headX + s2 * 0.9 * e; headY = headY - abs(s2) * 0.9 * e
    elseif does == "disco" then                           -- the gavel pointed up and out, then down and across, a hand on the hip
      local u = ease((max(-1, min(1, sin(beat / 2) * 2.4)) + 1) / 2)
      local d = u * 2 - 1
      ax = mix(ax, mix(-3, 10, u), e); ay = mix(ay, mix(12, 42, u), e); gav = mix(gav, mix(-125, 62, u), e); bx = mix(bx, -5.5, e); by = mix(by, 19, e)
      sway = sway - d * 2.4 * e; lean = lean + d * 1.6 * e; knees = knees + (0.6 + abs(cos(beat / 2)) * 1.4) * e; headX = headX + d * 1.2 * e
      fup[2] = max(0, -d) * 1.2 * e
    elseif does == "floss" then                           -- both arms to one side, the hips to the other, fast
      local fl = sin(since * 10)
      ax = mix(ax, 2 + fl * 8, e); ay = mix(ay, 15.5, e); bx = mix(bx, -2 + fl * 8, e); by = mix(by, 15.5, e); gav = mix(gav, -90 + fl * 30, e)
      sway = sway - fl * 3 * e; knees = knees + 1.2 * e; headX = headX - fl * 0.4 * e
    elseif does == "kick" then                            -- down on his haunches, the arms out, one leg kicked out and then the other
      local k = sin(since * 7.5)
      out = e; knees = knees + (6.2 + abs(k) * 1.2) * e
      ax = mix(ax, 12, e); ay = mix(ay, shY0() - 1, e); bx = mix(bx, -12, e); by = mix(by, shY0() - 1, e); gav = mix(gav, 90, e)
      fdx[1], fup[1], fdx[2], fup[2] = -max(0, k) * 7 * e, max(0, k) * 3 * e, max(0, -k) * 7 * e, max(0, -k) * 3 * e
    elseif does == "spin" then                            -- once round on his toes, the arms up
      local q = min(1, since / 1.1)
      local a = sin(pi * q) * e
      sx = cos(ease(q) * pi * 2); ay = ay + 12 * a; by = by + 22 * a; bx = bx - 2 * a; knees = knees - 0.4 * a; jump = a * 2 * K
    elseif does == "jacks" then                           -- jumping jacks
      local j = (1 - cos(since * 11)) / 2 * e
      ax = mix(ax, 9, j); ay = mix(ay, 41, j); bx = mix(bx, -9, j); by = mix(by, 41, j); gav = mix(gav, 90, j)
      fdx[1], fdx[2], out = -3.5 * j, 3.5 * j, e
      jump = abs(sin(since * 5.5)) * 3 * K * e
    elseif does == "juggle" then                          -- the gavel thrown up, turning twice, and caught
      local q = since / habit[2]
      local u = max(0, min(1, (q - 0.2) / 0.6))
      local arc = 4 * u * (1 - u)
      gav = mix(gav, 90, e)
      ay = ay + (ease(min(1, q / 0.2)) * (1 - ease(u * 6)) * 5 - ease(max(0, (u - 0.93) / 0.07)) * (1 - ease(max(0, (q - 0.8) / 0.2))) * 3) * e
      gdy, gspin = arc * 26, u * 720
      headY = headY + arc * 1.7 * e; headX = headX + 0.7 * e * arc
    elseif does == "lean" then                            -- leant on the gavel like a stick, a hand on the hip
      ax = mix(ax, 8.5, e); ay = mix(ay, 9.5, e); gav = mix(gav, -90, e); lean = lean + 4 * e; sway = sway + 1.4 * e; knees = knees + 3 * e
      bx = mix(bx, -4.5, e); by = mix(by, shY0() - 9, e); fup[1], fdx[1] = 0.8 * e, 1.5 * e; headX = headX + 0.8 * e
    elseif does == "wave" then
      bx = mix(bx, -9 + sin(since * 12) * 2.4, e); by = mix(by, shY0() + 12 + cos(since * 12) * 0.8, e); lean = lean - e; headY = headY + 0.4 * e
    end
    if stage == "scan" and not script then lean = lean + pan * 3.4; headX = headX + pan * 1.5; bx = 3.2 * pan + headX; by = by + breath * 0.3 end
    if verdict then
      local q = (t - verdict.t0) / 1.3
      local v = sin(pi * min(1, q * 1.15))
      if verdict.bad then headX = headX + sin(q * 26) * 1.5 * v; ay = ay + 4 * v; gav = gav + sin(q * 26 + 1) * 14 * v
      else headY = headY - abs(sin(q * 11)) * 1.4 * v end
    end
    if name == "lift" then headY = headY + 0.9; headX = headX - 0.5 end
    -- in the air the legs tucked
    if hop then lean = lean + (hop.x1 > hop.x0 and 2 or hop.x1 < hop.x0 and -2 or 0) * air end
    knees = knees + crouch + 2.2 * air
    ay, by = ay + breath * 0.5, by + breath * 0.6
    lean, headX, headY = glide(1, lean), glide(2, headX), glide(3, headY)

    -- the bones: hips and shoulders a little apart, a spine with a bend in it, a neck, hands and feet
    n = 0
    local thick, thin = max(1.2, 2.1 * K), max(1.1, 1.8 * K)
    local hipX, hipY = sway - lean * 0.4, HIP - knees - abs(sway) * 0.2
    local neckX, neckY = hipX + lean - sway * 0.45, hipY + BACK + breath * 0.6
    plank:ClearAllPoints(); plank:SetPoint("TOP", f, "TOPLEFT", ox, -oy)
    under:ClearAllPoints(); under:SetPoint("TOP", plank, "BOTTOM")
    for i, foot in ipairs(feet) do
      local sgn = i == 1 and 1 or -1
      local hx, hy = hipX - sgn * HW, hipY - 0.5
      local fx = foot * (1 - 0.35 * air) + fdx[i]
      local up = 0.6 + (does == "step" and stepTo[1] == i and lift or i == 2 and toe or 0) + 2.5 * air + fup[i]
      if dangle > 0.01 then
        fx = mix(fx, (i == 2 and 9.6 or 8) + sin(t * 2.1 + i * 2.4) * 1.8, dangle)
        up = mix(up, -8.2 + cos(t * 2.1 + i * 2.4) * 0.5, dangle)
      end
      local kx, ky = joint(hx, hy, fx, up, LEG, out > 0.5 and -sgn or 1)
      kx, ky = swing(i + 2, kx - hx, ky - hy, dt, hop and 260 or 90)
      kx, ky = hx + kx, hy + ky
      limb(hipX, hipY, hx, hy, thick); limb(hx, hy, kx, ky, thick); limb(kx, ky, fx, up, thick)
      local fd, droop = out > 0.5 and -sgn or 1, dangle > 0.5 and 1.9 or min(1.5, max(0, up - 0.6) * 0.55)
      limb(fx, up, fx + fd * FOOT * (dangle > 0.5 and 0.55 or 1), up - droop, thick)
    end
    local cx, cy = (hipX + neckX) / 2 + 0.9 - lean * 0.08, (hipY + neckY) / 2 + 0.5
    limb(hipX, hipY, cx, cy, thick); limb(cx, cy, neckX, neckY, thick)
    local hdX, hdY = neckX + lean * 0.15 + headX, neckY + 1.3 + HEAD + headY + breath * 0.2
    limb(neckX, neckY, hdX, hdY, thick)
    local px, py = at(hdX, hdY)
    for _, x in ipairs({ head, headRim }) do x:ClearAllPoints(); x:SetPoint("CENTER", f, "TOPLEFT", px, -py) end
    local shY, sh = neckY - 1.5, { neckX + SW, neckX - SW }
    ax, ay = reach(sh[1], shY, glide(4, ax), glide(5, ay), ARM)
    bx, by = reach(sh[2], shY, glide(6, bx), glide(7, by), ARM)
    for i = 1, 2 do
      local x, y = i == 1 and ax or bx, i == 1 and ay or by
      local ex, ey = joint(sh[i], shY, x, y, ARM, (i == 1 and 1 or -1) * (y <= shY and 1 or -1))
      ex, ey = swing(i, ex - sh[i], ey - shY, dt, busy and 300 or 90)
      ex, ey = sh[i] + ex, shY + ey
      limb(neckX, neckY, sh[i], shY, thin); limb(sh[i], shY, ex, ey, thin); limb(ex, ey, x, y, thin)
      local qx, qy = at(x, y)
      for _, d in ipairs(hands[i]) do d:ClearAllPoints(); d:SetPoint("CENTER", f, "TOPLEFT", qx, -qy) end
    end
    -- the gavel, in the hand on the auctions' side
    local ga = gav + gspin
    local c, s, gy = cos(math.rad(ga)), sin(math.rad(ga)), ay + gdy
    limb(ax - c * 1.5, gy - s * 1.5, ax + c * 9, gy + s * 9, max(1, 1.4 * K))
    local mx, my = at(ax + c * 9, gy + s * 9)
    if mallet then
      local ux, uy = at(ax + c * 9 - s * 3.4, gy + s * 9 + c * 3.4)
      local vx, vy = at(ax + c * 9 + s * 3.4, gy + s * 9 - c * 3.4)
      local ex, ey = (vx - ux) * 0.16, (vy - uy) * 0.16   -- the rim a little longer at each end
      mallet:SetStartPoint("TOPLEFT", f, ux, -uy); mallet:SetEndPoint("TOPLEFT", f, vx, -vy)
      malletRim:SetStartPoint("TOPLEFT", f, ux - ex, -(uy - ey)); malletRim:SetEndPoint("TOPLEFT", f, vx + ex, -(vy + ey))
    end
    for i = n + 1, #limbs do local l = limbs[i]; for _, x in pairs(l) do x:Hide() end end
    for i, sp in ipairs(sparks) do
      if sp then
        sp:SetShown(knock > 0.05)
        if knock > 0.05 then
          local a, r0 = pi / 2 + (i - 2) * 0.75, 5 + (1 - knock) * 5
          sp:SetStartPoint("TOPLEFT", f, mx + 2 + cos(a) * r0, -(my - 1 - sin(a) * r0)); sp:SetEndPoint("TOPLEFT", f, mx + 2 + cos(a) * (r0 + 4), -(my - 1 - sin(a) * (r0 + 4)))
          sp:SetAlpha(knock)
        end
      end
    end
    -- the spyglass, the coin, and what he carries
    local spying = stage == "scan" and not script
    if glass[1] then
      glass[1]:SetShown(spying); glass[2]:SetShown(spying)
      if spying then
        local d, m = pan >= 0 and 1 or -1, abs(pan) * 0.5 + 0.5
        local x0, y0 = at(bx, by + 1)
        local x1, y1 = at(bx + d * 6 * m, by + 1.6)
        local x2, y2 = at(bx + d * 9.5 * m, by + 1.9)
        glass[1]:SetStartPoint("TOPLEFT", f, x0, -y0); glass[1]:SetEndPoint("TOPLEFT", f, x1, -y1)
        glass[2]:SetStartPoint("TOPLEFT", f, x1, -y1); glass[2]:SetEndPoint("TOPLEFT", f, x2, -y2)
      end
    end
    penny:SetShown(coin ~= nil)
    if coin then
      local x, y = at(coin[1], coin[2])
      penny:SetSize(abs(cos(since * 22)) * 4.4 + 1, 4.8); penny:ClearAllPoints(); penny:SetPoint("CENTER", f, "TOPLEFT", x, -y)
    end
    local handX, handY = at(bx, by)
    handY = handY - 8
    if carrying and item then
      local z = ease((t - item.t0) / item.dur)
      showIcon(item.icon, mix(item.from[1], handX, z), mix(item.from[2], handY, z) - sin(z * pi) * 5, 10, 1)
    elseif fly then
      fly.x0, fly.y0 = fly.x0 or handX, fly.y0 or handY
      local far = math.sqrt((fly.to[1] - fly.x0) ^ 2 + (fly.to[2] - fly.y0) ^ 2)
      local q = (t - fly.t0) / (0.36 + min(0.25, far / 900))
      if q >= 1 then fly = nil; carried:Hide(); carriedBack:Hide()
      else
        local z = ease(q)
        showIcon(fly.icon, mix(fly.x0, fly.to[1], z), mix(fly.y0, fly.to[2], z) - sin(q * pi) * (9 + far * 0.06), 10, 1 - q * q * q * 0.6)
      end
    else carried:Hide(); carriedBack:Hide() end
  end
  b.frame_ = frame                                        -- for the tests: a frame of it drawn
  f:SetScript("OnUpdate", function(_, dt) if type(dt) == "number" then frame(dt) end end)

  local function start(k, icon, from, to)
    kind, stage, began = k, k, t
    local bags, up = { -8, FLOOR - 12 }, { SIZE + 8, FLOOR - 22 }   -- outside the window: the bags to the left, the auctions to the right
    item = { icon = icon, from = from or (k == "post" and bags or up), to = to or (k == "post" and up or bags) }
    fly, carrying, si, stepAt = nil, false, 1, nil
    script = k == "post" and POST or CANCEL
  end
  function b.Home(x, y) home[1], home[2] = x, y end
  -- a click on him: a dance
  if f.EnableMouse then f:EnableMouse(true); f:SetScript("OnMouseUp", function() b.Act(DANCES[math.random(#DANCES)]) end) end
  function b.Post(icon, from, to) start("post", icon, from, to) end
  function b.Cancel(icon, from, to) start("cancel", icon, from, to) end
  function b.Scan() if stage ~= "scan" then stage, began = "scan", t end end
  function b.Found(bad) if stage == "scan" then stage = resting and "sit" or "idle"; verdict = { bad = bad, t0 = t } end end
  function b.Rest(on)
    on = on == true
    if on and not resting and stage ~= "sit" then forced = DANCES[math.random(#DANCES)] end
    resting = on
    if stage == "idle" and on then stage = "sit" elseif stage == "sit" and not on then stage = "idle" end
  end
  function b.Act(name) if MOVES[name] then forced, habit, hEase = name, nil, 0 end end
  function b.Hint(k) hint = k end
  function b.Doing() return stage, script ~= nil, habit and habit[1] or nil end
  return b
end
