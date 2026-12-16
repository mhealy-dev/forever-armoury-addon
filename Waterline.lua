--[[ The Fishing part's window, drawn as water: the line and its bobber on the surface, the catch swimming under it, the
     best earner nearest the top. The sun is the lure: it sets as the lure wears off.

     Waterline.New(api) makes it. Fishing.lua runs the part and hands over what the window shows and does (api, below);
     nothing here acts on its own or runs when the file is loaded. The window from before this one is still in Fishing.lua:
     /fa fishing look classic, /fa fishing look waterline.

     The game has no event for a fish biting. view.bite() is the step for it, "Fish on!"; Fishing.lua calls it when the
     bobber itself emotes, the one sign there might be (BiteWatch.lua looks for others). Until then: "Waiting...". ]]

local ADDON, FA = ...
local Waterline = {}
FA.Waterline = Waterline

local HERE = "Interface\\AddOns\\" .. ADDON .. "\\"
local TEX = HERE .. "Textures\\"
local W, H, SEA = 320, 226, 82          -- the window, and how far down the water's surface is
local LANES = 10                        -- kinds of catch shown; more share the last line
local FISH = 7                          -- of a kind, at most, swimming
local BOB_X = 228                       -- where the bobber sits
local FULL_LURE = 600                   -- a lure's ten minutes: the sun's day

------------------------------------------------------------------------
-- what a catch looks like
------------------------------------------------------------------------
local SHAPE = {
  [13888] = "lobster", [13754] = "fish", [13893] = "fish", [13755] = "squid", [13422] = "eel", [13757] = "eel",
  [13760] = "slim", [13889] = "slim", [13759] = "fish", [13758] = "slim", [13756] = "fish",
  [7080] = "drop", [7079] = "drop", [7070] = "drop",
  [5523] = "clam", [5524] = "clam", [7973] = "clam", [15874] = "clam",
  [5503] = "clam", [5504] = "clam", [7974] = "clam", [4655] = "clam",            -- their meat
  [7971] = "pearl_black", [5500] = "pearl_iridescent", [5498] = "pearl_white", [13926] = "pearl_gold", [4611] = "pearl_blue",
}
-- The big ones, "15 Pound Mud Snapper" and the like, look like their kind and are half as big again.
local BIG = {
  { "fish", { 0.66, 0.60, 0.42 }, 6292, 6294, 6295 },                                    -- Mud Snapper
  { "fish", { 0.52, 0.56, 0.60 }, 6309, 6310, 6311, 6363, 6364 },                        -- Catfish
  { "fish", { 0.90, 0.78, 0.36 }, 13876, 13877, 13878, 13879, 13880 },                   -- Yellowtail
  { "slim", { 0.80, 0.42, 0.36 }, 13882, 13883, 13884, 13885, 13886, 13887 },            -- Redgill
  { "slim", { 0.88, 0.64, 0.51 }, 13901, 13902, 13903, 13904, 13905, 13906 },            -- Salmon
  { "lobster", { 0.78, 0.44, 0.33 }, 13907, 13908, 13909, 13910, 13911, 13912, 13913 },  -- Lobster
  { "fish", { 0.36, 0.62, 0.64 }, 13914, 13915, 13916, 13917 },                          -- Mightfish
}
local big = {}
for _, b in ipairs(BIG) do for i = 3, #b do big[b[i]] = b end end
-- Drawn in their own colours, as wide as they are high; the rest are twice as wide as high. Their width in pixels.
local OWN = { clam = 24, pearl_black = 15, pearl_iridescent = 15, pearl_white = 14, pearl_gold = 16, pearl_blue = 14 }
local STILL = { crate = true, drop = true, bubble = true }
local COLOUR = {
  [13888] = { 0.78, 0.44, 0.33 }, [13755] = { 0.58, 0.55, 0.68 }, [13893] = { 0.36, 0.62, 0.64 }, [13754] = { 0.36, 0.62, 0.64 },
  [13760] = { 0.88, 0.64, 0.51 }, [7080] = { 0.62, 0.86, 0.95 },
}
local COLOURS = { { 0.78, 0.52, 0.36 }, { 0.50, 0.68, 0.58 }, { 0.85, 0.72, 0.46 }, { 0.52, 0.64, 0.80 }, { 0.76, 0.50, 0.55 },
                  { 0.66, 0.72, 0.50 }, { 0.64, 0.58, 0.74 }, { 0.44, 0.66, 0.70 } }

-- The item's shape, colour and size (1 the usual). kind: "open" or "locked" for a clam, a crate or a chest, false otherwise.
function Waterline.Looks(id, kind, class)
  id = id or 0
  if big[id] then return big[id][1], big[id][2], 1.5 end
  local shape = SHAPE[id]
  if OWN[shape] then return shape, { 1, 1, 1 }, 1 end
  if not shape then
    if kind then shape = "crate"
    elseif class == 7 or class == 0 then shape = (id % 3 == 0) and "slim" or "fish"      -- fish are trade goods or food
    else shape = "bubble" end
  end
  return shape, COLOUR[id] or COLOURS[id % #COLOURS + 1], 1
end

local function mix(a, b, t) return a + (b - a) * t end

------------------------------------------------------------------------
-- fonts
------------------------------------------------------------------------
-- The font that comes with the addon has no Cyrillic, Chinese or Korean: those clients keep the game's own.
local OWN_FONT = { koKR = false, zhCN = false, zhTW = false, ruRU = false }
local function font(fs, size, heavy)
  local ok = OWN_FONT[GetLocale and GetLocale() or "enUS"] ~= false
    and fs:SetFont(HERE .. "Fonts\\BarlowSemiCondensed-" .. (heavy and "SemiBold" or "Medium") .. ".ttf", size, "")
  if ok == false then
    local file = NumberFontNormal and NumberFontNormal.GetFont and NumberFontNormal:GetFont()
    fs:SetFont(file or "Fonts\\ARIALN.TTF", size, "")
  end
  fs:SetShadowColor(0.04, 0.14, 0.19, 0.8)
  fs:SetShadowOffset(1, -1)
end
local function label(parent, size, heavy, justify)
  local fs = parent:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  font(fs, size, heavy)
  fs:SetJustifyH(justify or "LEFT")
  if fs.SetWordWrap then fs:SetWordWrap(false) end
  return fs
end

------------------------------------------------------------------------
-- the water, drawn in the window and in the small round view
------------------------------------------------------------------------
local LINE_PARTS = 10
local function scene(f, w, h, sea, o)
  local s = { w = w, h = h, sea = sea, bob = 0, scroll = 0 }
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
  band("sky_day", "BACKGROUND", -8, 0, sea + 6)
  s.skyDusk = band("sky_dusk", "BACKGROUND", -7, 0, sea + 6)
  s.sun = tex("disc", "BACKGROUND", -6)
  s.sun:SetSize(o.sun, o.sun)
  local function wave(layer, sub, a)
    local body, light = tex("wave", layer, sub, true), tex("wave_light", layer, sub + 1, true)
    for _, t in ipairs({ body, light }) do
      t:SetPoint("TOPLEFT", 0, -(sea - 6)); t:SetSize(w, 16)
      t:SetAlpha(a)
    end
    return { body = body, light = light, span = w / 256 }
  end
  s.back = wave("BORDER", -8, 0.45)
  s.parts = {}
  if f.CreateLine then
    for i = 1, LINE_PARTS do
      local l = f:CreateLine(nil, "BORDER", nil, -4)
      l:SetColorTexture(1, 1, 1, 0.75); l:SetThickness(1.1)
      s.parts[i] = l
    end
  end
  s.bobber = tex("bobber", "BORDER", -2)
  s.bobber:SetSize(o.bobber, o.bobber)
  s.front = wave("ARTWORK", -8, 0.94)
  s.front.light:SetAlpha(0.62)
  band("sea_day", "ARTWORK", -6, sea + 9)
  s.seaDusk = band("sea_dusk", "ARTWORK", -5, sea + 9)
  s.rings = { tex("ripple", "ARTWORK", 6), tex("ripple", "ARTWORK", 6) }

  -- the sun's height and the light. day: 1 with a fresh lure, 0 with none
  function s.light(day, sunOn)
    local late = 1 - day
    s.skyDusk:SetAlpha(late * late)
    s.seaDusk:SetAlpha(late)
    local r, g, b = mix(0.184, 0.173, late), mix(0.541, 0.353, late), mix(0.58, 0.431, late)
    s.front.body:SetVertexColor(r, g, b)
    s.back.body:SetVertexColor(mix(r, 1, 0.12), mix(g, 1, 0.12), mix(b, 1, 0.12))
    s.sun:SetShown(sunOn and true or false)
    s.sun:SetVertexColor(mix(1, 0.95, late), mix(0.95, 0.51, late), mix(0.77, 0.30, late))
    s.sun:ClearAllPoints()
    s.sun:SetPoint("CENTER", f, "TOPLEFT", o.sunX, -mix(o.sunTop, sea + o.sun * 0.35, late))
  end

  -- the line from the corner to the bobber, or hanging slack when it isn't out
  local function draw(x0, y0, cx, cy, x1, y1)
    local px, py = x0, y0
    for i, l in ipairs(s.parts) do
      local t = i / LINE_PARTS
      local u = 1 - t
      local x, y = u * u * x0 + 2 * u * t * cx + t * t * x1, u * u * y0 + 2 * u * t * cy + t * t * y1
      l:SetStartPoint("TOPLEFT", f, px, -py)
      l:SetEndPoint("TOPLEFT", f, x, -y)
      px, py = x, y
    end
  end

  -- one moment: t the clock, dt since the last, out: the line is out, pull: 0 to 1 through a fish being landed or lost
  function s.move(t, dt, out, pull)
    s.scroll = (s.scroll + dt * 0.035) % 1
    local a = s.scroll
    for _, x in ipairs({ s.front.body, s.front.light }) do x:SetTexCoord(a, a + s.front.span, 0, 1) end
    local b = (1.37 - a * 2) % 1
    for _, x in ipairs({ s.back.body, s.back.light }) do x:SetTexCoord(b, b + s.back.span, 0, 1) end
    local show = out or pull
    s.bobber:SetShown(show and true or false)
    local want = pull and (math.sin(math.min(1, pull * 1.6) * math.pi) * o.bobber * 0.8) or (math.sin(t * 2) * 1.2)
    s.bob = s.bob + (want - s.bob) * math.min(1, dt * 14)
    local y = sea - o.bobber * 0.16 + s.bob
    if show then
      s.bobber:ClearAllPoints()
      s.bobber:SetPoint("CENTER", f, "TOPLEFT", o.bobX, -y)
      local taut = pull and 0.35 or 0.85
      draw(o.lineX, o.lineY, mix(o.bobX, o.lineX, 0.45), sea * taut, o.bobX, y - o.bobber * 0.45)
    else
      draw(o.lineX, o.lineY, o.lineX - o.slack * 0.6, o.lineY + o.slack * 0.5, o.lineX - o.slack * 0.5, o.lineY + o.slack * 1.2 + math.sin(t * 2) * 1.5)
    end
    for i, ring in ipairs(s.rings) do
      local q = pull and (pull * 1.5 + (i - 1) * 0.5) % 1 or ((t * 0.28 + (i - 1) * 0.5) % 1)
      ring:SetShown(show and true or false)
      local size = o.bobber * (0.9 + q * (pull and 3.6 or 1.9))
      ring:SetSize(size, size)
      ring:SetAlpha((1 - q) * (pull and 0.8 or 0.35))
      ring:ClearAllPoints(); ring:SetPoint("CENTER", f, "TOPLEFT", o.bobX, -(sea + 2))
    end
  end
  return s
end

------------------------------------------------------------------------
-- the right-click menu
------------------------------------------------------------------------
-- One small frame of lines: { label, value, what it does }, or false for a rule. A click anywhere else closes it.
local function menuFrame()
  local away = CreateFrame("Button", nil, UIParent)
  away:SetAllPoints(UIParent); away:SetFrameStrata("FULLSCREEN_DIALOG"); away:Hide()
  away:RegisterForClicks("AnyDown")
  local m = CreateFrame("Frame", "ForeverArmouryFishingMenu", away)
  m:SetFrameStrata("FULLSCREEN_DIALOG"); m:SetClampedToScreen(true); m:EnableMouse(true)
  local edge = m:CreateTexture(nil, "BACKGROUND", nil, -8)
  edge:SetPoint("TOPLEFT", -1, 1); edge:SetPoint("BOTTOMRIGHT", 1, -1); edge:SetColorTexture(0.16, 0.33, 0.38, 1)
  local bg = m:CreateTexture(nil, "BACKGROUND", nil, -7)
  bg:SetAllPoints(); bg:SetColorTexture(0.04, 0.13, 0.17, 1)
  away:SetScript("OnClick", function() away:Hide() end)
  m.rows, m.rules = {}, {}
  local function row(i)
    local r = m.rows[i]
    if r then return r end
    r = CreateFrame("Button", nil, m)
    r:SetHeight(20)
    r.hl = r:CreateTexture(nil, "BACKGROUND"); r.hl:SetAllPoints(); r.hl:SetColorTexture(1, 1, 1, 0.09); r.hl:Hide()
    r.left = label(r, 14); r.left:SetPoint("LEFT", 12, 0)
    r.right = label(r, 14, false, "RIGHT"); r.right:SetPoint("RIGHT", -12, 0); r.right:SetTextColor(0.55, 0.70, 0.72)
    r:SetScript("OnEnter", function(self) self.hl:Show() end)
    r:SetScript("OnLeave", function(self) self.hl:Hide() end)
    r:SetScript("OnClick", function(self) self.hl:Hide(); away:Hide(); self.act() end)
    m.rows[i] = r
    return r
  end
  function m.open(items)
    local y, n, k, wide = 6, 0, 0, 0
    for _, it in ipairs(items) do
      if it then
        n = n + 1
        local r = row(n)
        r.left:SetText(it[1]); r.right:SetText(it[2] or ""); r.act = it[3]
        r:ClearAllPoints(); r:SetPoint("TOPLEFT", 0, -y); r:SetPoint("TOPRIGHT", 0, -y); r:Show()
        wide = math.max(wide, r.left:GetStringWidth() + r.right:GetStringWidth())
        y = y + 20
      else
        k = k + 1
        local t = m.rules[k]
        if not t then t = m:CreateTexture(nil, "ARTWORK"); t:SetHeight(1); t:SetColorTexture(0.16, 0.33, 0.38, 1); m.rules[k] = t end
        t:ClearAllPoints(); t:SetPoint("TOPLEFT", 12, -(y + 4)); t:SetPoint("TOPRIGHT", -12, -(y + 4)); t:Show()
        y = y + 9
      end
    end
    for i = n + 1, #m.rows do m.rows[i]:Hide() end
    for i = k + 1, #m.rules do m.rules[i]:Hide() end
    m:SetSize(math.max(150, wide + 48), y + 6)
    local scale = UIParent:GetEffectiveScale()
    local x, cy = GetCursorPosition()
    m:ClearAllPoints(); m:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", x / scale, cy / scale)
    away:Show()
  end
  m.away = away
  return m
end

------------------------------------------------------------------------
-- the window
------------------------------------------------------------------------
--[[ api, all functions:
       db() session()            the part's saved variables and its session
       next()                    what the key does next: mode ("bobber", "lure", "food", "wait", "cast" or nil), its item
       hasPole() out() hooked()  a pole is on; the line is out; a fish has bitten
       value()                   total, kinds at the vendor's price, to open, locked, and each kind's { each, from }
       looks(f)                  a caught kind's id, "open" | "locked" | false, and item class
       skill()                   your Fishing, { gear, lure, buffs }, Luremaster { rank, max, chance, known }; nil unlearned
       lure() food()             seconds left, or nil (food: also whether you are eating)
       clock(sec) gold(copper) itemIcon(id) say(text)
       step(field)               "lure" or "food" in or out of the key
       items(menu's own)         the right-click menu's lines
       setKey(key)
       saved(field, frame)       keeps a frame's place, dragged
       place(field, frame)       puts it back there ]]
function Waterline.New(api)
  local view = {}
  local time_, pulled, pullName, bitten, capturing = 0, nil, nil, nil, false
  local menu

  local function shortKey()
    return (api.db().key:gsub("ALT%-", "A-"):gsub("CTRL%-", "C-"):gsub("SHIFT%-", "S-"))
  end
  local NEXT = { bobber = "Waiting...", lure = "Lure", food = "Eat", wait = "Eating", cast = "Cast" }
  local function step(mode) return mode == "bobber" and api.hooked() and "Fish on!" or NEXT[mode] end
  local NEXT_LONG = { bobber = "reel in", lure = "put a lure on", food = "eat fishing food", wait = "eating", cast = "cast" }

  -- "Click to set a key": the next key pressed is the fishing key
  local ears = CreateFrame("Frame", nil, UIParent)
  ears:Hide()
  local HELD = { LSHIFT = true, RSHIFT = true, LCTRL = true, RCTRL = true, LALT = true, RALT = true, LMETA = true, RMETA = true, UNKNOWN = true }
  local function capture(v)
    if v and InCombatLockdown() then api.say("not in a fight.") return end
    capturing = v
    ears:SetScript("OnKeyDown", v and function(_, k)
      if HELD[k] then return end
      capture(false)
      if k == "ESCAPE" or InCombatLockdown() then return end
      api.setKey((IsAltKeyDown() and "ALT-" or "") .. (IsControlKeyDown() and "CTRL-" or "") .. (IsShiftKeyDown() and "SHIFT-" or "") .. k)
    end or nil)
    ears:EnableKeyboard(v)
    if v and ears.SetPropagateKeyboardInput then pcall(ears.SetPropagateKeyboardInput, ears, false) end
    ears:SetShown(v)
    view.draw()
  end
  view.capture = capture

  local function openMenu()
    GameTooltip:Hide()
    menu = menu or menuFrame()
    menu.open(api.items(function() capture(true) end))
  end

  -- a frame you can drag by any part of it and right-click anywhere
  local function movable(f, field)
    f:SetFrameStrata("MEDIUM"); f:SetClampedToScreen(true); f:SetMovable(true)
    f.handle = function(part, click)
      part:EnableMouse(true); part:RegisterForDrag("LeftButton")
      part:SetScript("OnDragStart", function() GameTooltip:Hide(); f.dragged = true; f:StartMoving() end)
      part:SetScript("OnDragStop", function() f:StopMovingOrSizing(); api.saved(field, f) end)
      part:SetScript("OnMouseDown", function() f.dragged = false end)
      part:SetScript("OnMouseUp", function(_, button)
        if button == "RightButton" then openMenu() elseif not f.dragged and click then click() end
      end)
    end
    f.handle(f)
    api.place(field, f)
  end
  local function tip(part, fill, anchor)
    part:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, anchor or "ANCHOR_TOP")
      fill(GameTooltip)
      GameTooltip:Show()
    end)
    part:SetScript("OnLeave", function() GameTooltip:Hide() end)
  end
  local function pair(t, a, b) t:AddDoubleLine(a, b, 0.7, 0.8, 0.82, 1, 1, 1) end

  local win = CreateFrame("Frame", "ForeverArmouryFishingWaterline", UIParent)
  win:SetSize(W, H); win:Hide()
  movable(win, "pos")
  view.frame = win
  local sea = scene(win, W, H, SEA, { mask = TEX .. "mask_box", sun = 24, sunX = W / 2, sunTop = 18, bobber = 15, bobX = BOB_X,
                                      lineX = W - 3, lineY = 4, slack = 24 })

  -- in the sky: the worth, an hour's, the clock; the lure under the sun; what the key does next
  local big, hour, clock = label(win, 25, true), label(win, 15), label(win, 15)
  big:SetPoint("TOPLEFT", 13, -8); hour:SetPoint("TOPLEFT", 13, -36); clock:SetPoint("TOPLEFT", 13, -54)
  local lure = label(win, 15, false, "CENTER"); lure:SetPoint("BOTTOM", win, "TOPLEFT", W / 2, -(SEA - 5))
  local nextIcon = win:CreateTexture(nil, "OVERLAY"); nextIcon:SetSize(18, 18); nextIcon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  local nextText = label(win, 15, true, "CENTER"); nextText:SetPoint("BOTTOM", win, "TOPLEFT", BOB_X + 14, -(SEA - 5))
  nextIcon:SetPoint("BOTTOM", nextText, "TOP", 0, 3)
  local empty = label(win, 15, false, "CENTER"); empty:SetPoint("TOP", win, "TOPLEFT", W / 2, -(SEA + 52)); empty:SetText("Nothing caught yet")
  empty:SetTextColor(0.81, 0.9, 0.89)

  local function area(x, w, click, fill)
    local a = CreateFrame("Frame", nil, win)
    a:SetPoint("TOPLEFT", x, 0); a:SetSize(w, SEA)
    win.handle(a, click); tip(a, fill)
    return a
  end
  area(0, 118, nil, function(t)
    local s = api.session()
    local total, vendor, closed, locked = api.value()
    t:AddLine(api.gold(total) .. (s.state == "running" and "" or ", stopped"), 1, 0.85, 0.5)
    pair(t, "Caught", (s.total or 0) .. " in " .. (s.catches or 0) .. " casts")
    pair(t, "Got away", s.away)
    if s.elapsed > 60 then pair(t, "Catches an hour", math.floor((s.catches or 0) / s.elapsed * 3600 + 0.5)) end
    if vendor > 0 then t:AddLine(vendor .. (vendor == 1 and " kind has" or " kinds have") .. " no auction price: the vendor's is used", 0.6, 0.6, 0.6) end
    if closed > 0 then t:AddLine(closed .. " to open", 0.6, 0.6, 0.6) end
    if locked > 0 then t:AddLine(locked .. " locked", 0.6, 0.6, 0.6) end
  end)
  area(118, 72, function() api.step("lure") end, function(t)
    local db = api.db()
    local rank, b, lm = api.skill()
    if rank then
      t:AddLine("Fishing " .. (rank + b.gear + b.lure + b.buffs), 1, 0.85, 0.5)
      pair(t, "Level", rank); pair(t, "Gear", "+" .. b.gear); pair(t, "Lure", "+" .. b.lure); pair(t, "Food and buffs", "+" .. b.buffs)
    end
    local sec = api.lure()
    pair(t, "Lure left", db.lure == "off" and "off" or (sec and view.ms(sec) or "none on"))
    local left, eating = api.food()
    pair(t, "Food left", db.food == "off" and "off" or (left and view.ms(left) or (eating and "eating" or "none on")))
    if lm and lm.known then
      local s = api.session()
      pair(t, ("Luremaster %d/%d"):format(lm.rank, lm.max), (lm.chance and ("%g%% extra fish"):format(lm.chance * 100) or "")
        .. ((s.lureCatches or 0) > 0 and (", seen %d%% of %d"):format(math.floor((s.lureExtra or 0) / s.lureCatches * 100 + 0.5), s.lureCatches) or ""))
    end
    t:AddLine("Click: the key " .. (db.lure == "off" and "puts lures on again" or "leaves lures out"), 0.6, 0.6, 0.6)
  end)
  area(190, W - 190, function() if api.db().key == "" then capture(true) end end, function(t)
    local db, mode = api.db(), api.next()
    if db.key == "" then t:AddLine("Click, then press the key to fish with", 1, 1, 1)
    elseif mode then t:AddDoubleLine(NEXT_LONG[mode]:gsub("^%l", string.upper), db.key, 1, 0.85, 0.5, 1, 1, 1)
    else t:AddLine(api.hasPole() and "The fishing key is off" or "No fishing pole on", 1, 1, 1) end
    t:AddLine("Right-click for the menu", 0.6, 0.6, 0.6)
  end)

  function view.ms(sec) return ("%d:%02d"):format(math.floor(sec / 60), sec % 60) end

  -- under it: a lane a kind
  local lanes, swimmers = {}, {}
  for i = 1, LANES do
    local l = CreateFrame("Frame", nil, win)
    l:SetPoint("LEFT", win, "LEFT"); l:SetSize(W, 22)
    l.icon = l:CreateTexture(nil, "OVERLAY"); l.icon:SetSize(18, 18); l.icon:SetPoint("LEFT", 13, 0); l.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
    l.count = label(l, 15); l.count:SetPoint("LEFT", 38, 0)
    l.worth = label(l, 15, false, "RIGHT"); l.worth:SetPoint("RIGHT", -13, 0)
    win.handle(l)
    tip(l, function(t)
      local d = l.data
      if not d then return end
      if d.more then
        for _, m in ipairs(d.more) do t:AddDoubleLine(m.name .. " x" .. m.n, api.gold(m.worth), 1, 1, 1, 1, 1, 1) end
      elseif d.link then
        t:SetHyperlink(d.link)
      else t:AddLine(d.name, 1, 1, 1) end
    end, "ANCHOR_RIGHT")
    l:Hide()
    lanes[i] = l
  end

  local function swimmer(lane, i)
    swimmers[lane] = swimmers[lane] or {}
    local f = swimmers[lane][i]
    if not f then
      f = { tex = sea.tex("fish", "ARTWORK", 0), x = (i * 0.382 + lane * 0.17 + math.random() * 0.12) % 1, y = math.random() - 0.5, size = 0.8 + math.random() * 0.4,
            v = (0.016 + math.random() * 0.018) * (i % 2 == 0 and -1 or 1), p = math.random() * 6 }
      swimmers[lane][i] = f
    end
    return f
  end

  local leap = { tex = sea.tex("fish", "ARTWORK", 5) }
  leap.tex:Hide()

  local function rowsOf()
    local s = api.session()
    local total, _, _, _, each = api.value()
    local list = {}
    for name, f in pairs(s.fish) do
      local e = each[name]
      list[#list + 1] = { name = name, n = f.n, icon = f.icon, link = f.link, from = e and e.from, worth = (e and e.each or 0) * f.n, f = f }
    end
    table.sort(list, function(a, b)
      if a.worth ~= b.worth then return a.worth > b.worth end
      if a.n ~= b.n then return a.n > b.n end
      return a.name < b.name
    end)
    return list, total, s
  end

  local shown = 0
  function view.draw()
    local small = view.mini:IsShown()
    if not win:IsShown() and not small then return end
    local db = api.db()
    local sec = api.lure()
    local day = db.lure ~= "off" and sec and math.max(0, math.min(1, sec / FULL_LURE)) or 0
    sea.light(day, day > 0)
    view.small.light(day, day > 0)
    local mode, item = api.next()
    local icon = (mode == "lure" or mode == "food" or mode == "wait") and api.itemIcon(item) or nil
    view.mini.icon:SetShown(icon ~= nil)
    if icon then view.mini.icon:SetTexture(icon) end
    view.mini.text:SetText(capturing and "Press a key" or db.key == "" and "Set key" or mode and step(mode) or not api.hasPole() and "No pole" or "Key off")
    if not win:IsShown() then return end

    local list, total, s = rowsOf()
    big:SetText(api.gold(total))
    big:SetTextColor(1, 1, 1, s.state == "running" and 1 or 0.65)
    hour:SetText(s.elapsed > 60 and (api.gold(total / s.elapsed * 3600) .. " an hour") or "")
    view.times()
    local line = mode == "bobber"
    nextText:SetText(capturing and "Press a key" or db.key == "" and "Click to set a key"
      or line and (api.hooked() and shortKey() .. ": Fish on!" or step(mode)) or mode and (shortKey() .. ": " .. NEXT[mode]) or (api.hasPole() and "Key off" or "No pole on"))
    nextText:ClearAllPoints()      -- clear of the bobber and its line while that is out
    if line then nextText:SetPoint("BOTTOM", win, "TOPLEFT", BOB_X, -(SEA - 24)) else nextText:SetPoint("BOTTOM", win, "TOPLEFT", BOB_X + 14, -(SEA - 5)) end
    nextText:SetTextColor(1, line and api.hooked() and 0.91 or 1, line and api.hooked() and 0.65 or 1)
    nextIcon:SetShown(icon ~= nil and not capturing and db.key ~= "")
    if icon then nextIcon:SetTexture(icon) end

    shown = math.min(LANES, #list)
    local height = math.max(H, SEA + 16 + shown * 22)
    win:SetHeight(height)
    local step = math.min(27, (height - SEA - 16) / math.max(1, shown))
    empty:SetShown(shown == 0)
    for i = 1, LANES do
      local l, d = lanes[i], list[i]
      if d and i == LANES and #list > LANES then
        d = { name = "more", more = {}, worth = 0, n = #list - LANES + 1 }
        for j = LANES, #list do d.more[#d.more + 1] = list[j]; d.worth = d.worth + list[j].worth end
      end
      l.data = d
      local y = SEA + 20 + (i - 1) * step
      l.y = y
      if d then
        l:ClearAllPoints(); l:SetPoint("LEFT", win, "TOPLEFT", 0, -y); l:SetHeight(step)
        l.icon:SetShown(not d.more); l.icon:SetTexture(d.icon or 134400)
        l.count:SetText(d.more and (d.n .. " more kinds") or ("x" .. d.n))
        l.worth:SetText(d.from == "open" and "to open" or d.from == "locked" and "locked" or api.gold(d.worth))
        local grey = d.from == "open" or d.from == "locked" or d.from == "vendor"
        l.worth:SetTextColor(grey and 0.62 or 0.91, grey and 0.74 or 0.95, grey and 0.76 or 0.94)
        l:Show()
        local id, kind, class = nil, false, nil
        if not d.more then id, kind, class = api.looks(d.f) end
        local shape, c, large = Waterline.Looks(id, kind, class)
        local n = d.more and 0 or math.min(FISH, math.ceil(math.sqrt(d.n) / 1.4))
        for k = 1, math.max(n, swimmers[i] and #swimmers[i] or 0) do
          local f = swimmer(i, k)
          if k <= n then
            if f.shape ~= shape then f.shape = shape; f.tex:SetTexture(TEX .. shape) end
            f.still, f.large = STILL[shape] or OWN[shape], large
            f.tex:SetVertexColor(c[1], c[2], c[3]); f.tex:Show()
          else f.tex:Hide() end
          f.on = k <= n
        end
      else
        l:Hide()
        for _, f in ipairs(swimmers[i] or {}) do f.on = false; f.tex:Hide() end
      end
    end
  end

  -- the clock and the lure's time, once a second
  function view.times()
    local db, s = api.db(), api.session()
    clock:SetText(api.clock(s.elapsed))
    local sec = api.lure()
    lure:SetText(db.lure == "off" and "Lure off" or (sec and view.ms(sec) or "No lure"))
    if sec and sec < 60 and db.lure ~= "off" then lure:SetTextColor(1, 0.62, 0.5) else lure:SetTextColor(1, 1, 1) end
  end

  -- A fish has bitten: the bobber is tugged under, again and again, until the line comes in.
  function view.bite() bitten = time_; view.draw() end

  -- A fish landed (its name) or lost (nil): the bobber goes under, and what was caught jumps in.
  function view.strike(name)
    pulled, pullName, bitten = time_, name, nil
    local f = name and api.session().fish[name]
    if f then
      local shape, c, large = Waterline.Looks(api.looks(f))
      leap.w = OWN[shape] or shape == "bubble" and 13 or 38 * large
      leap.h = (OWN[shape] or shape == "bubble") and leap.w or leap.w / 2
      leap.tex:SetTexture(TEX .. shape); leap.tex:SetVertexColor(c[1], c[2], c[3])
      leap.on = true
    end
  end

  local PULL = 0.9
  local function moment(dt)
    time_ = time_ + dt
    local pull = pulled and (time_ - pulled) / PULL or nil
    if pull and pull >= 1 then pull = nil; if time_ - pulled > 1.6 then pulled = nil end end
    local out = api.out()
    if out and api.hooked() and bitten and not pull then pull = ((time_ - bitten) / PULL) % 1 end
    if view.mini:IsShown() then view.small.move(time_, dt, out, pull) end
    if not win:IsShown() then return end
    sea.move(time_, dt, out, pull)
    nextText:SetAlpha(pulled and pull and 0 or 1); nextIcon:SetAlpha(pulled and pull and 0 or 1)
    for i = 1, shown do
      local l = lanes[i]
      local new = pulled and l.data and l.data.name == pullName
      if new ~= l.new then
        l.new = new
        if new then l.count:SetTextColor(1, 0.91, 0.65) else l.count:SetTextColor(0.91, 0.95, 0.94) end
      end
      for _, f in ipairs(swimmers[i] or {}) do
        if f.on then
          f.x = f.x + f.v * dt * (f.still and 0.35 or 1)
          if f.still then      -- it drifts to and fro, so that a lone pearl is always in sight
            if f.x > 0.85 then f.x, f.v = 0.85, -math.abs(f.v) elseif f.x < 0.15 then f.x, f.v = 0.15, math.abs(f.v) end
          elseif f.x > 1.08 then f.x = -0.08 elseif f.x < -0.08 then f.x = 1.08 end
          local edge = math.max(0, math.min(1, math.min(f.x, 1 - f.x) * 7))
          local w = (OWN[f.shape] or f.shape == "bubble" and 13 or 36 * f.large) * f.size
          f.tex:SetSize(w, (OWN[f.shape] or f.shape == "bubble") and w or w / 2)
          if f.v < 0 and not f.still then f.tex:SetTexCoord(1, 0, 0, 1) else f.tex:SetTexCoord(0, 1, 0, 1) end
          f.tex:SetAlpha(edge * (1 - (i - 1) * 0.05) * 0.95)
          f.tex:ClearAllPoints()
          f.tex:SetPoint("CENTER", win, "TOPLEFT", 108 + f.x * 144, -(l.y + f.y * 8 + math.sin(time_ * 1.6 + f.p) * 1.2))
        end
      end
    end
    if leap.on then
      local q = (time_ - (pulled or 0)) / PULL
      if not pulled or q >= 1 then leap.on = false; leap.tex:Hide()
      else
        -- up out of the water beside the bobber and down again
        leap.tex:SetSize(leap.w, leap.h); leap.tex:SetTexCoord(1, 0, 0, 1)
        if leap.tex.SetRotation then leap.tex:SetRotation((q - 0.5) * 1.5) end
        leap.tex:SetAlpha(math.min(1, (1 - q) * 4))
        leap.tex:ClearAllPoints()
        leap.tex:SetPoint("CENTER", win, "TOPLEFT", BOB_X - 8 - q * 26, -(SEA + 8 - math.sin(q * math.pi) * 42))
        leap.tex:Show()
      end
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
  win:SetScript("OnHide", function() if capturing then capture(false) end end)

  -- Mini: a porthole. The line and its bobber, or what the key puts on next.
  local mini = CreateFrame("Frame", "ForeverArmouryFishingPorthole", UIParent)
  mini:SetSize(64, 64); mini:Hide()
  view.mini = mini
  movable(mini, "miniPos")
  view.small = scene(mini, 64, 64, 36, { mask = TEX .. "disc", sun = 11, sunX = 19, sunTop = 18, bobber = 13, bobX = 33,
                                         lineX = 56, lineY = 12, slack = 9 })
  mini.icon = mini:CreateTexture(nil, "OVERLAY"); mini.icon:SetSize(26, 26); mini.icon:SetPoint("CENTER")
  mini.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  if mini.CreateMaskTexture and mini.icon.AddMaskTexture then
    local round = mini:CreateMaskTexture()
    round:SetTexture(TEX .. "disc", "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE"); round:SetAllPoints(mini.icon)
    mini.icon:AddMaskTexture(round)
  end
  mini.text = label(mini, 14, false, "CENTER"); mini.text:SetPoint("TOP", mini, "BOTTOM", 0, -1)
  mini.handle(mini, function() if api.db().key == "" then capture(true) end end)
  tip(mini, function(t)
    local mode = api.next()
    t:AddLine(mode and ("Next press: " .. NEXT_LONG[mode]) or "The fishing key does nothing now", 1, 1, 1)
    t:AddLine("Right-click for the menu", 0.6, 0.6, 0.6)
  end)
  mini:SetScript("OnUpdate", tick)

  -- the Cooking window and the log beside this one, in its colours
  function view.skin(f)
    if not f.SetBackdrop then return end
    f:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
    f:SetBackdropColor(0.055, 0.184, 0.235, 0.96)
    f:SetBackdropBorderColor(0.16, 0.33, 0.38, 1)
  end
  return view
end
