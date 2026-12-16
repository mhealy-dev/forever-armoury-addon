--[[ Cooking Buddy, the Fishing part's Cooking window: the angler at a fire on the shore with the session's catch, a
     skewer a kind, browning as it is cooked. Click a skewer to cook all of that kind. Drawn with Waterline.lua's pieces;
     Fishing.lua makes it and hands over the session, the prices and the recipes (api, below).

     At a stove he stands in a kitchen instead, the night in its window. The game doesn't say what kind of fire is near:
     one you didn't light, indoors, is taken for a stove.

     The stars that are lit are Master Chef's ranks, and the fire burns lower as less is left to cook.

     The game cooks only on a press or a click of yours: step() is what one does. Whether the Cooking window has to be open
     for it isn't written anywhere, so a cook that doesn't start asks for the window, and the next press opens it. ]]

local ADDON, FA = ...
local Campfire = {}
FA.Campfire = Campfire

local TEX = "Interface\\AddOns\\" .. ADDON .. "\\Textures\\"
local W, H, GROUND = 320, 226, 82
local LANES, FOOD = 10, 5                 -- kinds shown, and of a kind at most on the skewer
local COOKING = 185                       -- the skill line
local FIRE, WOOD = 1229737, 4470          -- Basic Campfire, a Cooking recipe, and the Simple Wood it takes
local FIRE_LASTS = 300
local INK = { 0.043, 0.063, 0.125 }
local BROWN = { 0.59, 0.32, 0.15 }

local function mix(a, b, t) return a + (b - a) * t end
local function clamp(v) return math.max(0, math.min(1, v)) end
local function smooth(v) v = clamp(v); return v * v * (3 - 2 * v) end

------------------------------------------------------------------------
-- what there is to cook, and cooking it
------------------------------------------------------------------------
--[[ api, all functions:
       db() session() gold(copper) say(text) update()
       cooked(chance)     rows, raw total, cooked total (Fishing.lua's cookedValue)
       chef()             Master Chef { rank, max, chance, known }
       speed()            the cooking gear's { speed, name, worn }, or nil
       count(id) itemName(id) ]]
function Campfire.Hob(api)
  local hob = {}
  local cast, castEnds, hold, lit = nil, 0, 0, nil         -- the recipe being cooked, the pause between two, when the fire was lit
  local started, opened, mustOpen = 0, false, false
  local asked = -1                                         -- when the last cook was asked for: the game takes a moment to start it
  local tries, skip = {}, {}
  local run = {}                                           -- cooks of one dish in a row: { recipe, out, outN, had, made, extra, at }
  local chosen                                             -- the kind that was clicked
  local cache, cacheAt, cacheOf

  function hob.stale() cache = nil end

  --[[ The kinds you have a recipe for, best first, as cookedValue has them, and: done, how many are cooked; left, how many
       are still in the bags; batches, how many cooks that makes; can, how many of those the other reagents are there for;
       mats, each of them with { id, name, have, want }; short, the one that runs out first. ]]
  function hob.rows()
    if cache and cacheOf == api.session() and GetTime() - cacheAt < 10 then return cache end
    local out = { list = {} }
    local all, raw, cooked = api.cooked(api.chef().chance)
    out.raw, out.cooked = raw, cooked
    local done = api.session().cooked or {}
    for _, r in ipairs(all) do
      if r.into then
        r.done = math.min(done[r.name] or 0, r.n)
        r.left = math.max(0, math.min(r.n - r.done, api.count(r.id)))
        r.batches = math.floor(r.left / r.need)
        r.can, r.mats = r.batches, {}
        for _, g in ipairs(r.reagents) do
          if g.id ~= r.id then
            local m = { id = g.id, name = api.itemName(g.id), have = api.count(g.id), want = g.n * r.batches }
            r.mats[#r.mats + 1] = m
            local n = math.floor(m.have / g.n)
            if n < r.can then r.can, r.short = n, m end
          end
        end
        out.list[#out.list + 1] = r
      end
    end
    cache, cacheAt, cacheOf = out, GetTime(), api.session()
    return out
  end

  -- What is still to get to cook everything that pays, kinds that share a spice counted together: { { name, n }, ... }
  function hob.shopping()
    local want, order, buy = {}, {}, {}
    for _, r in ipairs(hob.rows().list) do
      if r.pays then
        for _, m in ipairs(r.mats) do
          if not want[m.id] then want[m.id] = { name = m.name, n = -m.have }; order[#order + 1] = want[m.id] end
          want[m.id].n = want[m.id].n + m.want
        end
      end
    end
    for _, w in ipairs(order) do if w.n > 0 then buy[#buy + 1] = w end end
    return buy
  end

  -- cooks and seconds left, of what pays; and how much of it is still raw (0 to 1)
  function hob.left()
    local cooks, sec, raw, all = 0, 0, 0, 0
    local gear = api.speed()
    local times = api.db().cookTimes or {}
    for _, r in ipairs(hob.rows().list) do
      if r.pays then
        cooks = cooks + r.batches
        sec = sec + r.batches * (times[r.recipe] and times[r.recipe].base or 3) / (1 + (gear and gear.speed or 0))
        raw, all = raw + r.left, all + r.n
      end
    end
    return cooks, sec, all > 0 and raw / all or 0
  end

  function hob.cooking()
    if cast and GetTime() > castEnds + 1 then cast = nil end
    return cast ~= nil or GetTime() < hold or asked > started and GetTime() - asked < 0.7
  end
  -- the recipe being cooked and how far through it
  function hob.now() return cast, cast and clamp((GetTime() - started) / math.max(0.1, castEnds - started)) or 0 end

  -- A fire to cook at: the game's word for it, or one lit here not long ago. The game's is about profession tables as
  -- much as fires, so a no isn't taken as certain: without wood the cook is tried anyway.
  local tells, proved = false, nil       -- the game has said yes to a fire before; a dish was begun at one not lit here
  function hob.fire()
    local T = C_TradeSkillUI
    if T and T.IsNearProfessionSpellFocus then
      local ok, near = pcall(T.IsNearProfessionSpellFocus, Enum and Enum.Profession and Enum.Profession.Cooking or 5)
      if ok and near == true then tells = true; return true end
      if tells and lit and GetTime() - lit > 3 then lit = nil end      -- walked away from the one lit here
    end
    return lit ~= nil and GetTime() - lit < FIRE_LASTS
  end
  function hob.stove()
    local near = hob.fire()
    if lit and GetTime() - lit < FIRE_LASTS or not (IsIndoors and IsIndoors()) then return false end
    return near or proved ~= nil and GetTime() - proved < 60
  end

  local function knows(recipe)
    for _, r in ipairs(api.db().cookbook or {}) do if r.recipe == recipe then return true end end
  end

  --[[ What the next press does: "cooking" (nothing: it is under way), "open" the Cooking window, "light" a fire, "cook",
       "short" of a reagent; "done", or nil with nothing to cook. With it the row it is about. Only what pays is cooked,
       unless you click a kind yourself. ]]
  function hob.next()
    if hob.cooking() then return "cooking" end
    if not api.db().cookbook then return next(api.session().fish) and "open" or nil end
    local list = hob.rows().list
    local pick, short, some
    for _, r in ipairs(list) do
      if r.name == chosen and (r.can == 0 or skip[r.recipe]) then chosen = nil end
    end
    for _, r in ipairs(list) do
      if r.done > 0 then some = true end
      if r.can > 0 and not skip[r.recipe] and (r.name == chosen or r.pays and not pick and not chosen) then pick = r end
      if r.pays and r.batches > 0 and r.can == 0 then short = short or r end
    end
    if not pick then
      if short then return "short", short end
      return some and "done" or nil
    end
    if mustOpen and not opened then return "open", pick end
    if not hob.fire() and not skip[FIRE] and knows(FIRE) and api.count(WOOD) > 0 and not (IsResting and IsResting()) then return "light", pick end
    return "cook", pick
  end

  local function craft(recipe, n)
    local T, at = C_TradeSkillUI, GetTime()
    if not (T and T.CraftRecipe) then return end
    asked = at
    pcall(T.CraftRecipe, recipe, n)
    C_Timer.After(0.8, function()
      if started >= at then return end                     -- it is cooking
      if GetUnitSpeed and (GetUnitSpeed("player") or 0) > 0 then return end      -- walking: the game has said so
      if not opened then mustOpen = true
      else
        tries[recipe] = (tries[recipe] or 0) + 1
        lit = nil
        if tries[recipe] >= 3 then
          skip[recipe] = true
          api.say("the cooking didn't start after 3 tries. Open Cooking again to try it once more.")
        end
      end
      api.update()
    end)
  end

  -- One press or click. name: the kind that was clicked.
  function hob.step(name)
    if InCombatLockdown() or hob.cooking() then return end
    if name then
      for _, r in ipairs(hob.rows().list) do
        if r.name == name then
          if r.batches == 0 then return end
          if r.can == 0 then api.say(("%s needs %s x%d, and you have %d."):format(r.into, r.short.name, r.short.want, r.short.have)) return end
          chosen, skip[r.recipe] = name, nil
        end
      end
    end
    local what, row = hob.next()
    if what == "open" then
      local T = C_TradeSkillUI
      if T and T.OpenTradeSkill then pcall(T.OpenTradeSkill, COOKING) end
    elseif what == "light" then craft(FIRE, 1)
    elseif what == "cook" then craft(row.recipe, row.can) end
    api.update()
  end

  -- the Cooking window opened or closed
  function hob.window(open)
    opened = open
    if open then tries, skip = {}, {} end
    hob.stale()
  end

  -- A recipe's cast began, or ended: whole or not.
  function hob.began(recipe, from, to)
    cast, started = recipe, GetTime()
    castEnds = started + ((tonumber(from) and tonumber(to)) and (to - from) / 1000 or 3)
    tries[recipe] = nil
    if not opened then mustOpen = false end
    if recipe == FIRE then return end
    proved = started
    if run.recipe ~= recipe or started - run.at > 8 then
      for _, r in ipairs(api.db().cookbook or {}) do
        if r.recipe == recipe then run = { recipe = recipe, out = r.out, outN = r.outN, had = api.count(r.out), made = 0, extra = 0 } end
      end
    end
    run.at = castEnds
  end
  function hob.ended(recipe, whole)
    if cast ~= recipe then return end
    cast = nil
    if not whole then hold, chosen = 0, nil; hob.stale(); return end
    if recipe == FIRE then lit = GetTime(); return end
    hold = GetTime() + 0.8                                 -- the next of the row follows at once
    local s = api.session()
    s.cooked = s.cooked or {}
    s.cooks = (s.cooks or 0) + 1
    for _, r in ipairs(api.db().cookbook or {}) do
      if r.recipe == recipe then
        for name, f in pairs(s.fish) do
          local id = f.link and tonumber(tostring(f.link):match("item:(%d+)"))
          for _, g in ipairs(r.reagents) do
            if g.id == id then s.cooked[name] = math.min(f.n, (s.cooked[name] or 0) + g.n) end
          end
        end
      end
    end
    hob.stale()
    -- the dishes are in the bags a moment later: more than were cooked are Master Chef's
    if run.recipe ~= recipe then return end
    run.made = run.made + 1
    local this = run
    C_Timer.After(0.4, function()
      hob.stale()
      local more = api.count(this.out) - this.had - this.made * this.outN
      if more > this.extra then
        s.extras = (s.extras or 0) + more - this.extra
        this.extra = more
        if hob.extra then hob.extra(recipe) end
      end
    end)
  end
  return hob
end

------------------------------------------------------------------------
-- the figure
------------------------------------------------------------------------
--[[ Measured like the angler: from between the feet, x towards the fire and y up. A pose is where the far hand is, how
     far the body leans to the fire, how deep the knees bend, and where the feet are. ]]
local HIP, BACK, ARM, LEG = 17, 13, 6.6, 8.8
local POSES = {
  idle = { 12, 12, 2, 9, 7, 11 },         -- sat on the log, a stick in the fire
  light = { 11, 7, 6, 12, 5, -6 },        -- down on one knee
  cook = { 13, 17, 2, 1.5, -4, 4.5 },
  extra = { 13, 21, -2, 0.5, -4, 4.5 },
  done = { 6, 15, -3, 9.4, 7, 11 },       -- sat again, eating one
}
-- at the stove he stands
local STANDING = { idle = { 3, 16, 0, 0.6, -4, 4.5 }, done = { 6, 24, -2, 0.6, -4, 4.5 } }
local HABITS = { { "warm", 2.8 }, { "stars", 3.2 }, { "scratch", 2.2 }, { "yawn", 2.6 }, { "poke", 2.4 } }

local function figure(f, tex, o)
  local k, n = o.k, 0
  local a, pose, limbs = {}, { unpack(POSES.idle) }, {}
  local joint, reach = FA.Waterline.Joint, FA.Waterline.Reach
  local breathing, habit, began, ease, pause = math.random() * 6, nil, 0, 0, 3
  local stage0, since0 = nil, 0
  local rimX, rimY = 0.9 * math.max(0.8, k), 0.3
  local function at(x, y) return o.x - x * k, o.ground - y * k end
  local rimHead, head = tex("disc", "BORDER", 1), tex("disc", "BORDER", 2)
  for _, h in ipairs({ rimHead, head }) do h:SetSize(9.8 * k, 9.8 * k) end
  head:SetVertexColor(INK[1], INK[2], INK[3])
  local rim = { 1, 0.6, 0.35, 0.4 }

  -- a line with a round end, and behind it the same line lit by the fire
  local function limb(x0, y0, x1, y1, thick, bare)
    n = n + 1
    local l = limbs[n]
    if not l then
      l = {}
      for i = 1, bare and 1 or 2 do
        local p = { line = f.CreateLine and f:CreateLine(nil, "BORDER", nil, 3 - i), dot = not bare and tex("disc", "BORDER", 3 - i) }
        if p.line then p.line:SetTexture(TEX .. "limb"); p.line:SetThickness(thick * 1.25); p.line:SetVertexColor(INK[1], INK[2], INK[3]) end
        if p.dot then p.dot:SetSize(thick * 1.07, thick * 1.07); p.dot:SetVertexColor(INK[1], INK[2], INK[3]) end
        l[i] = p
      end
      limbs[n] = l
    end
    local ax, ay = at(x0, y0)
    local bx, by = at(x1, y1)
    for i, p in ipairs(l) do
      local dx, dy = i == 2 and rimX or 0, i == 2 and rimY or 0
      if p.line then p.line:SetStartPoint("TOPLEFT", f, ax - dx, -(ay - dy)); p.line:SetEndPoint("TOPLEFT", f, bx - dx, -(by - dy)) end
      if p.dot then p.dot:ClearAllPoints(); p.dot:SetPoint("CENTER", f, "TOPLEFT", bx - dx, -(by - dy)) end
      if i == 2 then
        if p.line then p.line:SetVertexColor(unpack(rim)) end
        if p.dot then p.dot:SetVertexColor(unpack(rim)) end
      end
    end
    return l
  end

  -- q: how far through the cast; glow: the fire, 0 to 1; shout: seconds since an extra dish, or nil
  function a.move(t, dt, stage, q, glow, shout)
    if stage ~= stage0 then stage0, since0 = stage, t end
    local at0 = t - since0
    local name = shout and stage == "cook" and "extra" or stage
    local to, rate = a.stove and STANDING[name] or POSES[name], math.min(1, dt * 7)
    for i = 1, 6 do pose[i] = pose[i] + (to[i] - pose[i]) * rate end
    rim[2], rim[4] = 0.58 + 0.12 * glow, 0.3 + 0.6 * glow
    local hx, hy, lean, knees = pose[1], pose[2], pose[3], pose[4]
    breathing = breathing + dt * 1.7
    local breath = math.sin(breathing) * 0.8
    local calm = stage == "idle" or stage == "done"
    if habit and (not calm or t - began > habit[2]) then
      ease = ease - dt * 4
      if ease <= 0 then habit, ease, pause = nil, 0, t + 1.5 + math.random() * 4 end
    elseif habit then ease = math.min(1, ease + dt * 4)
    elseif calm and t > pause then habit, began = HABITS[math.random(#HABITS)], t end
    local does, e, since = habit and habit[1], smooth(ease), t - began

    local headX, headY = math.sin(t * 0.39) * 0.6, 0
    lean = lean + math.sin(t * 0.6) * 0.6
    if does == "stars" then lean = lean - 3 * e; headX = headX - 2 * e
    elseif does == "yawn" then lean = lean - 2.5 * e; hy = hy + 9 * e; hx = hx - 4 * e; headX = headX - 1.5 * e; headY = 0.8 * e
    elseif does == "poke" then hx = hx + (2 + math.sin(since * 6) * 1.5) * e; hy = hy - 2 * e end
    local sway = (math.sin(t * 0.47) + 0.6 * math.sin(t * 0.31 + 2)) * 0.6 * (stage == "cook" and 0.6 or 0.2)
    local hipX, hipY = sway - lean * 0.35, HIP - knees
    local neckX, neckY = hipX + lean, hipY + BACK + breath * 0.6
    local shX, shY = neckX, neckY - 2
    if stage == "cook" then                               -- the toss, and the pan never quite still
      hy = hy + math.sin(clamp((q - 0.2) / 0.16) * math.pi) * 5 + (a.stove and 0 or math.sin(t * 7) * 0.35)
      hx = hx + math.sin(t * 3.5) * (a.stove and 0.2 or 0.6)
    end
    hx, hy = reach(shX, shY, hx, hy + breath * 0.5, ARM)

    local nx, ny = hx - 3, hy - 1.5                       -- the near hand, with the far one on the pan
    local strike = stage == "light" and q < 0.5 and math.abs(math.sin(at0 * 12)) or nil
    if strike then nx, ny = hx - 2.5 - strike * 3.5, hy + 1 + strike * 3.5
    elseif stage == "light" then nx, ny = hx - 1 + math.sin(t * 9) * 0.8, hy + 2
    elseif calm then
      nx, ny = 2, shY - 9
      if a.stove and does == "warm" then hx, hy = reach(shX, shY, mix(hx, shX + 12, e), mix(hy, shY - 4 + math.sin(t * 5 + 1) * 0.5, e), ARM) end
      if does == "warm" then nx, ny = mix(nx, shX + 11, e), mix(ny, shY - 2 + math.sin(t * 5) * 0.5, e)
      elseif does == "scratch" then
        nx, ny = mix(nx, neckX + headX - 3.4 + math.sin(since * 15) * 0.8, e), mix(ny, neckY + 6.5 + math.sin(since * 15) * 0.7, e)
      end
      if stage == "done" then                             -- the far hand brings it to the mouth, then it is chewed
        local round = (at0 % 3) / 3
        local bite = at0 > 0.8 and smooth(math.min(round / 0.15, (0.5 - round) / 0.15)) or 0
        hx, hy = mix(hx, neckX + headX + 5, bite), mix(hy, neckY + 1.5, bite)
        hx, hy = reach(shX, shY, hx, hy, ARM)
        headY = headY - 0.5 * bite + (round > 0.45 and math.sin(at0 * 15) * 0.4 or 0)
      end
    end
    if shout then
      local up = smooth(shout * 5) * smooth((1.5 - shout) * 5)
      nx, ny = mix(nx, shX - 4, up), mix(ny, shY + 13 + math.sin(t * 14) * 0.8, up)
    end
    nx, ny = reach(shX, shY, nx, ny, ARM)

    n = 0
    local thick = math.max(1.3, 2.5 * k)
    for i = 5, 6 do
      local kx, ky = joint(hipX, hipY, pose[i], 0.6, LEG, 1)
      limb(hipX, hipY, kx, ky, thick); limb(kx, ky, pose[i], 0.6, thick)
    end
    limb(hipX, hipY, neckX, neckY, thick)
    for i = 1, 2 do
      local x, y = i == 1 and hx or nx, i == 1 and hy or ny
      local ex, ey = joint(shX, shY, x, y, ARM, x >= shX and -1 or 1)
      limb(shX, shY, ex, ey, thick); limb(ex, ey, x, y, thick)
    end
    local hdX, hdY = at(neckX + lean * 0.15 + 0.6 + headX, neckY + 5 + headY + breath * 0.2)
    head:ClearAllPoints(); head:SetPoint("CENTER", f, "TOPLEFT", hdX, -hdY)
    rimHead:ClearAllPoints(); rimHead:SetPoint("CENTER", f, "TOPLEFT", hdX - rimX, -(hdY - rimY)); rimHead:SetVertexColor(unpack(rim))

    -- what the far hand holds: the stick in the fire, the one with his supper on, or the pan's handle
    local tipX, tipY = (o.x - o.fire) / k - 3, 5
    if stage == "done" then tipX, tipY = hx + 6, hy + 6
    elseif stage == "cook" then tipX, tipY = (o.x - o.fire) / k - 7, hy end
    local stick = limb(hx, hy, tipX, tipY, math.max(1, 1.5 * k), true)
    if stick[1].line then stick[1].line:SetShown(stage ~= "light" and not (a.stove and stage == "idle")) end
    a.handX, a.handY = at(hx, hy)
    a.tipX, a.tipY = at(tipX, tipY)
    a.spark = strike and strike < 0.25
  end
  return a
end

------------------------------------------------------------------------
-- the shore at night
------------------------------------------------------------------------
local SPARKS = 10
local function scene(f, w, o)
  local s, g, k, fx = { fire = 0.1 }, o.ground, o.k, o.fire
  local mask = f.CreateMaskTexture and f:CreateMaskTexture()
  if mask then mask:SetTexture(o.mask, "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE"); mask:SetAllPoints(f) end
  local function tex(file, layer, sub, wrap)
    local t = f:CreateTexture(nil, layer, nil, sub)
    if wrap then t:SetTexture(TEX .. file, "REPEAT", "CLAMP") else t:SetTexture(TEX .. file) end
    if mask and t.AddMaskTexture then t:AddMaskTexture(mask) end
    return t
  end
  s.tex = tex
  local function band(file, layer, sub, top, bottom)
    local t = tex(file, layer, sub)
    t:SetPoint("TOPLEFT", 0, -top)
    if bottom then t:SetPoint("BOTTOMRIGHT", f, "TOPRIGHT", 0, -bottom) else t:SetPoint("BOTTOMRIGHT", 0, 0) end
    return t
  end
  band("sky_night", "BACKGROUND", -8, 0, g)
  local shoreBits, kitchen = {}, {}                  -- what is drawn only outside, and only indoors
  local function out(t) shoreBits[#shoreBits + 1] = t; return t end
  out(band("plank", "BACKGROUND", -6, g - 9 * k, g + 7)):SetVertexColor(0.15, 0.21, 0.35)      -- the water, far off
  s.stars = {}
  for i, p in ipairs(o.stars) do
    s.stars[i] = tex("star", "BACKGROUND", -5)
    s.stars[i]:SetPoint("CENTER", f, "TOPLEFT", p[1], -p[2])
  end
  local glow = tex("glow", "BACKGROUND", -4)
  glow:SetPoint("CENTER", f, "TOPLEFT", fx, -(g - 8 * k)); glow:SetSize(200 * k, 200 * k); glow:SetVertexColor(1, 0.6, 0.28)
  local sand = out(tex("wave", "BORDER", -8, true))
  sand:SetPoint("TOPLEFT", 0, -(g - 5)); sand:SetSize(w, 16); sand:SetTexCoord(0.2, 0.2 + w / 512, 0, 1); sand:SetVertexColor(0.30, 0.19, 0.20)
  band("embers", "BORDER", -7, g + 5)
  -- the log, and the wood
  local log = out(tex("plank", "BORDER", -5))
  log:SetPoint("TOPLEFT", o.x - 4 * k, -(g - 7 * k)); log:SetSize(17 * k, 7 * k); log:SetVertexColor(0.10, 0.07, 0.09)
  for _, x in ipairs({ -4, 13 }) do
    local e = out(tex("disc", "BORDER", -5))
    e:SetSize(7.4 * k, 7.4 * k); e:SetPoint("CENTER", f, "TOPLEFT", o.x + x * k, -(g - 3.5 * k)); e:SetVertexColor(0.10, 0.07, 0.09)
  end
  if f.CreateLine then
    for _, d in ipairs({ 1, -1 }) do
      local l = out(f:CreateLine(nil, "BORDER", nil, -4))
      l:SetTexture(TEX .. "limb"); l:SetVertexColor(0.14, 0.08, 0.10); l:SetThickness(4 * k)
      l:SetStartPoint("TOPLEFT", f, fx - 9 * k * d, -g); l:SetEndPoint("TOPLEFT", f, fx + 7 * k * d, -(g - 4 * k))
    end
  end
  -- the kitchen: a boarded wall with a window, a shelf of jars, the floor, and the stove with its pipe
  local function box(layer, sub, x, y, wide, high, r, gr, b, file)
    local t = tex(file or "plank", layer, sub)
    t:SetPoint("TOPLEFT", x, -y); t:SetSize(wide, high); t:SetVertexColor(r, gr, b); t:Hide()
    kitchen[#kitchen + 1] = t
    return t
  end
  local wx, wy, ww, wh, bar = unpack(o.window)          -- bar: the one down its middle, clear of the stars
  for _, b in ipairs({ { 0, 0, w, wy }, { 0, wy, wx, wh }, { wx + ww, wy, w - wx - ww, wh }, { 0, wy + wh, w, g + 2 - wy - wh } }) do
    box("BACKGROUND", -7, b[1], b[2], b[3], b[4], 0.23, 0.155, 0.15)
  end
  for x = 13 * k, w, 27 * k do                         -- the seams, not across the window
    if x < wx or x > wx + ww then box("BACKGROUND", -6, x, 0, math.max(0.8, k), g, 0.17, 0.11, 0.11)
    else box("BACKGROUND", -6, x, wy + wh, math.max(0.8, k), g - wy - wh, 0.17, 0.11, 0.11) end
  end
  local fr = math.max(1.2, 2 * k)
  box("BACKGROUND", -3, wx - fr, wy - fr, ww + 2 * fr, fr, 0.36, 0.24, 0.19)
  box("BACKGROUND", -3, wx - 2 * fr, wy + wh, ww + 4 * fr, fr * 1.3, 0.40, 0.27, 0.21)
  for _, x in ipairs({ wx - fr, bar - fr * 0.4, wx + ww }) do box("BACKGROUND", -3, x, wy, x > wx and x < wx + ww and fr * 0.8 or fr, wh, 0.36, 0.24, 0.19) end
  if o.shelf then
    local sx, sy = o.shelf[1], o.shelf[2]
    box("BACKGROUND", -3, sx, sy, 48, 2, 0.40, 0.27, 0.21)
    for i, c in ipairs({ { 0.55, 0.30, 0.20 }, { 0.42, 0.46, 0.30 }, { 0.62, 0.50, 0.30 }, { 0.36, 0.40, 0.50 } }) do
      local high = i % 2 == 0 and 9 or 7
      box("BACKGROUND", -3, sx + 4 + (i - 1) * 11, sy - high, 7, high, c[1], c[2], c[3])
      box("BACKGROUND", -2, sx + 3.5 + (i - 1) * 11, sy - high - 1.5, 8, 2, 0.30, 0.20, 0.16)
    end
  end
  box("BORDER", -8, 0, g - 1.5 * k, w, 7 + 1.5 * k, 0.33, 0.215, 0.17)
  box("BACKGROUND", -2, o.pipe, 0, 5 * k, g - 14 * k, 0.10, 0.10, 0.13)
  for _, y in ipairs({ 0.3, 0.72 }) do box("BACKGROUND", -1, o.pipe - 0.6 * k, (g - 14 * k) * y, 6.2 * k, 1.6 * k, 0.19, 0.19, 0.23) end
  box("BORDER", -2, fx - 18 * k, g - 14.8 * k, 36 * k, 2 * k, 0.24, 0.24, 0.29)
  box("BORDER", -3, fx - 15.5 * k, g - 13 * k, 31 * k, 10.5 * k, 0.13, 0.13, 0.165)
  for _, x in ipairs({ -14, 11.5 }) do box("BORDER", -3, fx + x * k, g - 3 * k, 2.5 * k, 3 * k, 0.10, 0.10, 0.13) end
  local mouth = box("BORDER", -1, fx - 9 * k, g - 11.2 * k, 18 * k, 7 * k, 0.30, 0.09, 0.05)
  for i = 0, 5 do box("BORDER", 7, fx + (-9.4 + i * 3.6) * k, g - 11.6 * k, math.max(0.6, 0.8 * k), 7.8 * k, 0.10, 0.10, 0.13) end
  box("BORDER", 7, fx - 9.4 * k, g - 11.8 * k, 18.8 * k, math.max(0.7, 0.9 * k), 0.10, 0.10, 0.13)

  local flames = {}
  for i, c in ipairs({ { 1, 0.89, 0.35, 0.16 }, { 0.7, 0.97, 0.60, 0.24 }, { 0.42, 1, 0.88, 0.54 } }) do
    local t = tex("flame", "BORDER", 2 + i)
    t:SetVertexColor(c[2], c[3], c[4])
    flames[i] = { tex = t, m = c[1] }
  end
  local pan = tex("pan", "BORDER", 6); pan:SetSize(20 * k, 5 * k); pan:SetVertexColor(INK[1], INK[2], INK[3]); pan:Hide()
  local flash = tex("star", "BORDER", 7); flash:SetSize(11 * k, 11 * k); flash:SetVertexColor(1, 0.91, 0.62); flash:Hide()
  local sparks = {}
  for i = 1, SPARKS do
    local t = tex("disc", "BORDER", 7)
    t:SetSize(math.max(1.2, 1.8 * k), math.max(1.2, 1.8 * k)); t:SetVertexColor(1, 0.77, 0.42); t:Hide()
    sparks[i] = { tex = t, life = 0 }
  end

  -- a piece of food: its shape, browner as it is done, and the marks of the grill on it
  local function piece(layer, sub)
    local p = { tex = tex("fish", layer, sub), sear = tex("sear", layer, sub + 1) }
    function p.hide() p.tex:Hide(); p.sear:Hide() end
    function p.place(look, x, y, size, done, turn, alpha)
      if p.shape ~= look[1] then p.shape = look[1]; p.tex:SetTexture(TEX .. look[1]) end
      local c, round = look[2], FA.Waterline.Round(look[1])
      p.tex:SetVertexColor(mix(c[1], BROWN[1], done), mix(c[2], BROWN[2], done), mix(c[3], BROWN[3], done))
      for i, t in ipairs({ p.tex, p.sear }) do
        local wide = round and size * 0.6 or size
        t:SetSize(wide, round and wide or wide / 2)
        t:ClearAllPoints(); t:SetPoint("CENTER", f, "TOPLEFT", x, -y)
        if t.SetRotation then t:SetRotation(turn or 0) end
        t:SetAlpha((alpha or 1) * (i == 2 and clamp((done - 0.4) * 1.5) or 1))
        t:Show()
      end
    end
    p.hide()
    return p
  end
  s.piece = piece
  local tossed, flying, burst = piece("BORDER", 5), { piece("ARTWORK", 6), piece("ARTWORK", 6) }, {}
  for i = 1, 6 do burst[i] = tex("star", "ARTWORK", 7); burst[i]:SetVertexColor(1, 0.88, 0.54); burst[i]:Hide() end
  s.man = figure(f, tex, { x = o.x, ground = g - 0.5 * k, k = k, fire = fx })

  -- Master Chef's rank in stars; the others are small and grey
  function s.light(rank)
    for i, st in ipairs(s.stars) do
      st.on = i <= rank
      local size = (st.on and 10 or 5) * math.max(0.7, k)
      st:SetSize(size, size)
      if st.on then st:SetVertexColor(1, 0.91, 0.66) else st:SetVertexColor(0.60, 0.64, 0.80) end
      st:SetAlpha(st.on and 0.9 or 0.35)
    end
  end

  -- indoors at a stove, or out on the shore
  function s.indoors(v)
    v = v and true or false
    if s.man.stove == v then return end
    s.man.stove, s.tall = v, nil
    for _, t in ipairs(shoreBits) do t:SetShown(not v) end
    for _, t in ipairs(kitchen) do t:SetShown(v) end
  end

  -- want: how high the fire burns; look: what is in the pan; shout: seconds since an extra dish, or nil
  function s.move(t, dt, stage, q, want, look, shout)
    s.fire = s.fire + (want - s.fire) * math.min(1, dt * 2.5)
    local fire = s.fire
    for i, st in ipairs(s.stars) do if st.on then st:SetAlpha(0.8 + 0.2 * math.sin(t * 2 + i * 2)) end end
    glow:SetAlpha(0.62 * fire * (0.92 + 0.08 * math.sin(t * 13)))
    s.man.move(t, dt, stage, q, fire, shout)
    local px, py, stove = fx, s.man.handY - 0.5 * k, s.man.stove
    -- the flames: under the pan while there is one, and up again when it is gone
    local tall, frying = (6 + 29 * fire) * k, stage == "cook"
    if frying then
      tall = math.max(4 * k, g - py - 4.5 * k) * (0.6 + 0.32 * fire)
      s.tall = math.min(s.tall or tall, tall)
    end
    if stove then tall = (2.6 + 3.4 * fire) * k; mouth:SetVertexColor(0.16 + 0.5 * fire, 0.05 + 0.17 * fire, 0.05) end
    s.tall = s.tall and s.tall + (tall - s.tall) * math.min(1, dt * 5) or tall
    for i, fl in ipairs(flames) do
      fl.tex:SetSize((stove and 8 + 6 * fire or 9 + 13 * fire) * k * fl.m * (1 + 0.06 * math.sin(t * 8 + i)), s.tall * fl.m * (1 + 0.08 * math.sin(t * 12 + i * 1.7)))
      fl.tex:ClearAllPoints(); fl.tex:SetPoint("BOTTOM", f, "TOPLEFT", fx + math.sin(t * 9 + i * 2) * 0.8 * k, -(g - (stove and 4.4 or 1.5) * k))
      if fl.tex.SetRotation then fl.tex:SetRotation(math.sin(t * 5 + i * 1.3) * 0.07) end
    end
    for _, p in ipairs(sparks) do
      if stove then p.life = 0
      elseif p.life <= 0 and math.random() < dt * fire * 1.6 then
        p.life, p.x, p.y, p.vx, p.vy = 1, (math.random() - 0.5) * 9, 6, (math.random() - 0.5) * 8, 18 + math.random() * 22
        if frying then p.x = (p.x < 0 and -1 or 1) * (11 + math.random() * 2); p.vx = p.x * 0.5 end      -- past the pan's sides
      end
      if frying and p.life > 0 and math.abs(p.x) < 11 then p.life = 0 end
      p.tex:SetShown(p.life > 0)
      if p.life > 0 then
        p.life = p.life - dt * 0.9
        p.x, p.y = p.x + (p.vx + math.sin(t * 5 + p.vy) * 7) * dt, p.y + p.vy * dt
        p.tex:SetAlpha(clamp(p.life))
        p.tex:ClearAllPoints(); p.tex:SetPoint("CENTER", f, "TOPLEFT", fx + p.x * k, -(g - p.y * k))
      end
    end
    pan:SetShown(frying)
    pan:ClearAllPoints(); pan:SetPoint("CENTER", f, "TOPLEFT", px, -py)
    flash:SetShown(s.man.spark and true or false)
    flash:ClearAllPoints(); flash:SetPoint("CENTER", f, "TOPLEFT", s.man.handX - 2 * k, -(s.man.handY - k))
    if stage == "cook" and look then
      local up = clamp((q - 0.25) / 0.3)
      tossed.place(look, px, py - 3 * k - math.sin(up * math.pi) * 21 * k, 24 * k, clamp((q - 0.1) / 0.7), up * math.pi * 2)
    elseif stage == "done" and look then tossed.place(look, s.man.tipX, s.man.tipY, 15 * k, 1, 0.8)
    else tossed.hide() end
    local m = shout and shout / 1.5
    for i, p in ipairs(flying) do
      if m and look then
        p.place(look, px + (i == 1 and -1 or 1) * (6 + m * 12) * k, py - (10 + math.sin(clamp(m * 1.2) * math.pi / 2) * 20) * k, 20 * k, 1, 0, clamp((1 - m) * 4))
      else p.hide() end
    end
    for i, b in ipairs(burst) do
      b:SetShown(m ~= nil)
      if m then
        local z = i * math.pi / 3 + shout * 1.3
        b:SetSize(6 * k, 6 * k); b:SetAlpha(clamp((1 - m) * 3))
        b:ClearAllPoints(); b:SetPoint("CENTER", f, "TOPLEFT", px + math.cos(z) * (10 + m * 16) * k, -(py - 28 * k + math.sin(z) * (6 + m * 11) * k))
      end
    end
  end
  return s
end

------------------------------------------------------------------------
-- the window
------------------------------------------------------------------------
--[[ api, besides what Hob takes: water (the Waterline window: its menu, dragging and tips), looks(fish), pole() whether
     one is on, keyed() whether the fishing key cooks now. ]]
function Campfire.New(api)
  local camp, hob = {}, Campfire.Hob(api)
  camp.hob = hob
  local water, label = api.water, FA.Waterline.Label
  local time_, shoutAt, shoutLook, workAt = 0, nil, nil, nil
  local SAY = { open = "Open Cooking", light = "Light a fire", cook = "Cook" }

  local win = CreateFrame("Frame", "ForeverArmouryFishingCampfire", UIParent)
  win:SetSize(W, H); win:Hide()
  water.movable(win, "campPos")
  camp.frame = win
  local shore = scene(win, W, { mask = TEX .. "mask_box", ground = GROUND, x = 282, fire = 246, k = 1,
                                stars = { { 126, 13 }, { 150, 24 }, { 174, 11 }, { 200, 21 }, { 224, 12 } },
                                window = { 114, 5, 117, 28, 187 }, pipe = 232, shelf = { 262, 28 } })
  local big, gain, clock = label(win, 25, true), label(win, 15), label(win, 15)
  big:SetPoint("TOPLEFT", 13, -8); gain:SetPoint("TOPLEFT", 13, -36); clock:SetPoint("TOPLEFT", 13, -54)
  local nextText = label(win, 15, true, "CENTER"); nextText:SetPoint("BOTTOM", win, "TOPLEFT", 166, -(GROUND - 5))
  local empty = label(win, 15, false, "CENTER"); empty:SetPoint("TOP", win, "TOPLEFT", W / 2, -(GROUND + 52)); empty:SetTextColor(0.93, 0.86, 0.82)

  local function act() hob.step() end
  local function pair(t, a, b) t:AddDoubleLine(a, b, 0.7, 0.8, 0.82, 1, 1, 1) end
  local function totals(t)
    local rows, s = hob.rows(), api.session()
    t:AddLine(api.gold(rows.cooked) .. " with what pays cooked", 1, 0.85, 0.5)
    pair(t, "All sold raw", api.gold(rows.raw))
    local chef = api.chef()
    if chef.known then pair(t, ("Master Chef %d/%d"):format(chef.rank, chef.max), chef.chance and ("%g%% extra"):format(chef.chance * 100) or "") end
    if (s.cooks or 0) > 0 then pair(t, "Extra dishes", ("%d in %d cooks"):format(s.extras or 0, s.cooks)) end
    local cooks, sec = hob.left()
    if cooks > 0 then pair(t, cooks .. (cooks == 1 and " cook left" or " cooks left"), water.ms(sec)) end
    local gear = api.speed()
    if gear then t:AddLine(("%s: %g%% faster%s"):format(gear.name, gear.speed * 100, gear.worn and "" or " (equip it to cook)"), 0.7, 0.8, 0.82) end
    local buy = hob.shopping()
    if #buy > 0 then
      t:AddLine("Still needed", 1, 0.85, 0.5)
      for _, b in ipairs(buy) do pair(t, b.name, "x" .. b.n) end
    end
  end
  local function nextTip(t)
    local what, row = hob.next()
    if SAY[what] then
      t:AddLine("Click: " .. (what == "cook" and ("cook %s x%d"):format(row.name, row.can * row.need) or (SAY[what]:gsub("^%u", string.lower))), 1, 1, 1)
      if api.keyed() then t:AddLine("So does " .. api.db().key, 0.6, 0.6, 0.6)
      elseif api.pole() then t:AddLine("The fishing key cooks once the pole is off", 0.6, 0.6, 0.6) end
    elseif what == "short" then t:AddLine(("%s needs %s"):format(row.into, row.short.name), 1, 1, 1) end
    t:AddLine("Right-click for the menu", 0.6, 0.6, 0.6)
  end
  local function area(x, w, click, fill)
    local a = CreateFrame("Frame", nil, win)
    a:SetPoint("TOPLEFT", x, 0); a:SetSize(w, GROUND)
    win.handle(a, click); water.tip(a, fill)
    return a
  end
  area(0, 118, nil, totals)
  camp.sky = area(118, W - 118, act, nextTip)

  -- a skewer a kind: click it to cook all of that kind
  local lanes = {}
  camp.lanes = lanes
  for i = 1, LANES do
    local l = CreateFrame("Frame", nil, win)
    l:SetSize(W, 22)
    l.warm = shore.tex("glow", "BORDER", -3); l.warm:SetVertexColor(1, 0.42, 0.16)
    l.rod = shore.tex("plank", "ARTWORK", 0); l.rod:SetVertexColor(0.75, 0.65, 0.55)
    l.food = {}
    for j = 1, FOOD do l.food[j] = shore.piece("ARTWORK", 1) end
    l.hl = l:CreateTexture(nil, "BACKGROUND"); l.hl:SetAllPoints(); l.hl:SetColorTexture(1, 0.8, 0.6, 0.08); l.hl:Hide()
    l.icon = l:CreateTexture(nil, "OVERLAY"); l.icon:SetSize(18, 18); l.icon:SetPoint("LEFT", 13, 0); l.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
    l.count = label(l, 15); l.count:SetPoint("LEFT", 38, 0)
    l.worth = label(l, 15, false, "RIGHT"); l.worth:SetPoint("RIGHT", -13, 0)
    l.mat = l:CreateTexture(nil, "OVERLAY"); l.mat:SetSize(16, 16); l.mat:SetPoint("RIGHT", -13, 0); l.mat:SetTexCoord(0.08, 0.92, 0.08, 0.92)
    win.handle(l, function() if l.data then hob.step(l.data.name) end end)
    water.tip(l, function(t)
      local d = l.data
      if not d then return end
      t:AddLine(("%s x%d into %s"):format(d.name, d.n, d.into), 1, 0.85, 0.5)
      pair(t, "Cooked", api.gold(d.cooked)); pair(t, "Sold raw", api.gold(d.raw))
      if not d.pays then t:AddLine("Sells for more raw", 1, 0.5, 0.4) end
      if d.unpriced then t:AddLine("The dish has no auction price yet", 0.6, 0.6, 0.6) end
      if d.batches > 0 then
        for _, m in ipairs(d.mats) do
          local short = m.have < m.want
          t:AddDoubleLine(m.name, m.have .. " / " .. m.want, 0.7, 0.8, 0.82, 1, short and 0.5 or 1, short and 0.4 or 1)
        end
        if d.can > 0 and not hob.cooking() then
          t:AddLine(("Click: %scook %d"):format(hob.next() == "light" and "light a fire, then " or "", d.can * d.need), 0.6, 0.6, 0.6)
        end
      end
    end, "ANCHOR_RIGHT")
    l:HookScript("OnEnter", function() l.hl:SetShown(l.data ~= nil and l.data.can > 0) end)
    l:HookScript("OnLeave", function() l.hl:Hide() end)
    l:Hide()
    lanes[i] = l
  end

  local function lookOf(name)
    local shape, colour = FA.Waterline.Looks(api.looks(api.session().fish[name or ""] or {}))
    return { shape, colour }
  end
  local function lookOfRecipe(recipe)
    for _, r in ipairs(hob.rows().list) do if r.recipe == recipe then return lookOf(r.name), r.name end end
  end

  local shown, panLook, panName = 0, nil, nil
  function camp.draw()
    if not win:IsShown() and not camp.mini:IsShown() then return end
    local rank = api.chef().rank or 0
    shore.light(rank); camp.small.light(rank)
    local what, row = hob.next()
    local say = SAY[what] or what == "short" and ("Needs " .. row.short.name) or ""
    camp.mini.text:SetText(say)
    if not win:IsShown() then return end
    nextText:SetText(water.capturing() and "Press a key" or api.pole() and "" or (SAY[what] and api.keyed() and water.shortKey() .. ": " or "") .. say)
    local rows = hob.rows()
    local more = rows.cooked - rows.raw
    big:SetText(api.gold(rows.cooked))
    gain:SetText(more > 0 and ("+" .. api.gold(more) .. " cooked") or "")
    local cooks, sec = hob.left()
    clock:SetText(cooks > 0 and water.ms(math.ceil(sec)) or what == "done" and "Done" or "")
    local list = rows.list
    shown = math.min(LANES, #list)
    local height = math.max(H, GROUND + 16 + shown * 22)
    win:SetHeight(height)
    local step = math.min(31, (height - GROUND - 16) / math.max(1, shown))
    empty:SetShown(shown == 0)
    empty:SetText(api.db().cookbook and "Nothing to cook yet" or "Open Cooking once to read your recipes")
    for i, l in ipairs(lanes) do
      local d = list[i]
      l.data = d
      l:SetShown(d ~= nil); l.rod:SetShown(d ~= nil); l.warm:SetShown(d ~= nil)
      local n = d and math.min(FOOD, math.ceil(math.sqrt(d.n) / 1.2)) or 0
      if d then
        local y = GROUND + 23 + (i - 1) * step
        local f = api.session().fish[d.name]
        local raw = not d.pays and d.done == 0
        local short = d.short and d.pays
        l.dim = (raw or short and d.can == 0) and 0.5 or 1
        l:ClearAllPoints(); l:SetPoint("LEFT", win, "TOPLEFT", 0, -y); l:SetHeight(step)
        l.icon:SetTexture(f and f.icon or 134400); l.icon:SetAlpha(l.dim)
        l.count:SetText("x" .. (d.left > 0 and d.left or d.n)); l.count:SetAlpha(l.dim)
        l.worth:SetText(short and ("needs %d"):format(d.short.want - d.short.have) or raw and "sell raw" or api.gold(d.cooked))
        -- what it is short of, in the place the end of the skewer has otherwise
        l.worth:ClearAllPoints(); l.worth:SetPoint("RIGHT", short and -33 or -13, 0)
        l.mat:SetShown(short and true or false)
        if short then l.mat:SetTexture(api.itemIcon(d.short.id)) end
        local long = short and 136 or 174
        if short then l.worth:SetTextColor(1, 0.78, 0.45)
        elseif raw or d.unpriced then l.worth:SetTextColor(0.72, 0.64, 0.62)
        else l.worth:SetTextColor(0.95, 0.92, 0.90) end
        l.rod:ClearAllPoints(); l.rod:SetPoint("LEFT", win, "TOPLEFT", 80, -y); l.rod:SetSize(long, 1.4); l.rod:SetAlpha(l.dim)
        l.warm:ClearAllPoints(); l.warm:SetPoint("CENTER", win, "TOPLEFT", 167, -y); l.warm:SetSize(220, step * 1.5)
        local look = lookOf(d.name)
        for j = 1, n do
          l.food[j].place(look, 100 + (long - 40) * (n == 1 and 0.5 or (j - 1) / (n - 1)), y, 29, clamp(d.done / d.n * n - j + 1), 0, l.dim)
        end
      end
      for j = n + 1, FOOD do l.food[j].hide() end
    end
  end

  hob.extra = function(recipe)
    shoutAt, shoutLook = time_, (lookOfRecipe(recipe))
    camp.draw()
  end

  -- Is there something to do at the fire, or was there a moment ago? Without a pole the window stays up for as long.
  function camp.busy()
    local what = hob.next()
    if what == "cooking" or what == "cook" or what == "light" or what == "open" and api.db().cookbook then workAt = GetTime(); return true end
    return what == "done" and workAt ~= nil and GetTime() - workAt < 12
  end

  local near, warmAt, stove
  local function moment(dt)
    time_ = time_ + dt
    local recipe, q = hob.now()
    local cooking = hob.cooking()
    local stage = "idle"
    if recipe == FIRE then stage = "light"
    elseif cooking then
      stage = "cook"
      if recipe then panLook, panName = lookOfRecipe(recipe) else q = 1 end
    elseif hob.next() == "done" then stage = "done" end
    local shout = shoutAt and time_ - shoutAt or nil
    if shout and shout > 1.5 then shout, shoutAt = nil, nil end
    local _, _, raw = hob.left()
    local lit = hob.fire()
    local want = stage == "light" and (q < 0.5 and 0.06 or q * 0.95) or stage == "cook" and 0.45 + 0.55 * raw or lit and 0.28 + 0.4 * raw or 0.1
    local look = shout and shoutLook or panLook or lookOf((hob.rows().list[1] or {}).name)
    if camp.mini:IsShown() then camp.small.move(time_, dt, stage, q, want, look, shout) end
    if win:IsShown() then
      shore.move(time_, dt, stage, q, want, look, shout)
      nextText:SetAlpha(stage == "idle" and 1 or 0)
      for i = 1, shown do
        local l = lanes[i]
        local hot = stage == "cook" and l.data and panName == l.data.name
        l.warm:SetAlpha((hot and 0.5 or 0.16) * (0.4 + shore.fire * 0.6) * (l.dim or 1))
        if hot then l.count:SetTextColor(1, 0.91, 0.65) else l.count:SetTextColor(0.95, 0.92, 0.90) end
      end
    end
    -- walked up to a fire or away from one, a cook that stopped halfway, or nothing left to stay up for
    if not warmAt or time_ - warmAt > 0.5 then
      warmAt = time_
      stove = hob.stove()
      shore.indoors(stove); camp.small.indoors(stove)
      local here = (lit and 1 or 0) + (cooking and 2 or 0) + (camp.busy() and 4 or 0)
      if here ~= near then near = here; api.update() end
    end
  end
  local since = 0
  local function tick(_, dt)
    since = since + dt
    if since < 0.033 then return end
    moment(math.min(since, 0.1))
    since = 0
  end
  win:SetScript("OnUpdate", tick)

  local mini = CreateFrame("Frame", "ForeverArmouryFishingCampfireMini", UIParent)
  mini:SetSize(64, 64); mini:Hide()
  camp.mini = mini
  water.movable(mini, "miniPos")
  camp.small = scene(mini, 64, { mask = TEX .. "disc", ground = 44, x = 43, fire = 22, k = 0.56,
                                 stars = { { 18, 14 }, { 26, 9 }, { 34, 13 }, { 42, 8 }, { 49, 15 } }, window = { 12, 4, 42, 17, 30 }, pipe = 11.8 })
  mini.text = label(mini, 14, false, "CENTER"); mini.text:SetPoint("TOP", mini, "BOTTOM", 0, -1)
  mini.handle(mini, act)
  water.tip(mini, function(t) totals(t); nextTip(t) end)
  mini:SetScript("OnUpdate", tick)
  return camp
end
