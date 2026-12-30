--[[ The Fishing part's window, drawn as water: the line and its bobber on the surface, the catch swimming under it, the
     best earner nearest the top. The sun is the lure: it sets as the lure wears off.

     Waterline.New(api) makes it. Fishing.lua runs the part and hands over what the window shows and does (api, below);
     nothing here acts on its own or runs when the file is loaded. The window from before this one is still in Fishing.lua:
     /fa fishing look classic, /fa fishing look waterline.

     The angler on the jetty does what the line does: stands idle, swings back and casts, waits, and reels in when the
     line comes in. The game tells an addon nothing when a fish bites, so there is no pose for that. ]]

local ADDON, FA = ...
local Waterline = {}
FA.Waterline = Waterline

local HERE = "Interface\\AddOns\\" .. ADDON .. "\\"
local TEX = HERE .. "Textures\\"
local W, H, SEA = 320, 226, 82          -- the window, and how far down the water's surface is
local LANES = 10                        -- kinds of catch shown; more share the last line
local FISH = 7                          -- of a kind, at most, swimming
local BOB_X = 222                       -- where the bobber sits
local CAST, REEL = 0.95, 1.1            -- seconds: a cast from the backswing to the splash, and the reeling in
local PROUD = 3.2                       -- seconds a catch is held up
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
-- What never swam, each as itself (tools/waterline_art.py draws them): the colour of each, and a size of its own.
-- Those as wide as they are high: their width in pixels.
local THING = {
  bar = { 0.78, 0.80, 0.84 }, ore = { 0.68, 0.61, 0.54 }, stone = { 0.64, 0.64, 0.61 }, coin = { 0.94, 0.80, 0.36 },
  vial = { 0.80, 0.90, 0.92 }, bottle = { 0.52, 0.72, 0.52 }, scroll = { 0.93, 0.86, 0.68 }, book = { 0.66, 0.42, 0.34 },
  chest = { 0.74, 0.54, 0.32 }, crate = { 0.76, 0.58, 0.38 }, bag = { 0.68, 0.52, 0.40 }, sack = { 0.80, 0.70, 0.52 },
  key = { 0.88, 0.76, 0.42 }, cloth = { 0.86, 0.84, 0.80 }, hide = { 0.72, 0.54, 0.38 }, scale = { 0.52, 0.68, 0.54 },
  herb = { 0.50, 0.76, 0.42 }, dust = { 0.80, 0.68, 0.92 }, essence = { 0.72, 0.62, 0.97 }, shard = { 0.62, 0.74, 0.98 },
  mote = { 0.80, 0.74, 0.94 }, cog = { 0.74, 0.68, 0.50 }, bone = { 0.91, 0.89, 0.80 }, skull = { 0.91, 0.89, 0.80 },
  bones = { 0.91, 0.89, 0.80 }, egg = { 0.93, 0.89, 0.78 }, shell = { 0.93, 0.79, 0.73 }, feather = { 0.80, 0.84, 0.90 },
  hook = { 0.82, 0.84, 0.88 }, meat = { 0.80, 0.44, 0.38 },
  sword = { 0.80, 0.82, 0.86 }, dagger = { 0.80, 0.82, 0.86 }, axe = { 0.76, 0.78, 0.82 }, mace = { 0.74, 0.76, 0.80 },
  staff = { 0.70, 0.54, 0.38 }, wand = { 0.76, 0.58, 0.88 }, bow = { 0.70, 0.54, 0.38 }, gun = { 0.64, 0.60, 0.58 },
  shield = { 0.72, 0.68, 0.62 }, ring = { 0.94, 0.80, 0.40 }, necklace = { 0.94, 0.80, 0.40 }, cloak = { 0.64, 0.52, 0.72 },
  helm = true, shoulder = true, tunic = true, pants = true, boot = true, glove = true, bracer = true, belt = true,   -- armour: by what it is made of
  gem = false, potion = false, bloated = false,       -- as many colours as there are kinds
}
local SIZE = { bar = 0.8, dagger = 0.8, key = 0.8, scroll = 0.9, feather = 0.9, bloated = 1.15, belt = 0.9 }
local SQUARE = { chest = 21, ore = 20, stone = 20, skull = 20, sack = 20, bag = 20, tunic = 20, shield = 20, hook = 17, coin = 17 }
local ROUND = { bubble = 13 }
for shape, w in pairs(OWN) do ROUND[shape] = w end
for _, shape in ipairs({ "ore", "stone", "gem", "shard", "coin", "potion", "vial", "bottle", "book", "chest", "bag", "sack", "cloth",
                         "hide", "scale", "herb", "dust", "essence", "mote", "cog", "bone", "skull", "egg", "shell", "hook", "helm",
                         "shoulder", "tunic", "pants", "boot", "glove", "bracer", "cloak", "shield", "ring", "necklace" }) do
  ROUND[shape] = SQUARE[shape] or 19
end
local STILL = { drop = true, bubble = true }
for shape in pairs(THING) do STILL[shape] = true end
STILL.bloated = nil                                   -- a bloated fish swims
local MADE_OF = { [1] = { 0.72, 0.64, 0.88 }, [2] = { 0.70, 0.52, 0.38 }, [3] = { 0.68, 0.74, 0.80 }, [4] = { 0.80, 0.82, 0.88 } }
-- A picture from the item's class, subclass and the slot it is worn in: what the game says of every item.
local WEAPON = { [0] = "axe", [1] = "axe", [2] = "bow", [18] = "bow", [3] = "gun", [4] = "mace", [5] = "mace", [6] = "staff",
                 [17] = "staff", [10] = "staff", [20] = "staff", [13] = "dagger", [15] = "dagger", [16] = "dagger", [19] = "wand" }
local WORN = { INVTYPE_HEAD = "helm", INVTYPE_NECK = "necklace", INVTYPE_SHOULDER = "shoulder", INVTYPE_BODY = "tunic",
               INVTYPE_CHEST = "tunic", INVTYPE_ROBE = "tunic", INVTYPE_TABARD = "tunic", INVTYPE_WAIST = "belt",
               INVTYPE_LEGS = "pants", INVTYPE_FEET = "boot", INVTYPE_WRIST = "bracer", INVTYPE_HAND = "glove",
               INVTYPE_FINGER = "ring", INVTYPE_TRINKET = "gem", INVTYPE_CLOAK = "cloak", INVTYPE_SHIELD = "shield",
               INVTYPE_HOLDABLE = "mote", INVTYPE_RELIC = "book" }
local USED = { [1] = "potion", [2] = "potion", [3] = "potion", [13] = "potion", [15] = "potion", [4] = "scroll", [6] = "scroll",
               [5] = "meat", [7] = "cloth", [14] = "cog" }
local GOODS = { [1] = "cog", [5] = "cloth", [6] = "hide", [7] = "ore", [9] = "herb", [10] = "mote", [12] = "dust" }
local function byClass(id, class, sub, slot)
  if class == 2 then return WEAPON[sub] or "sword" end
  if class == 4 then return WORN[slot] or (sub == 6 and "shield" or "tunic") end
  if class == 1 or class == 11 then return "bag" end
  if class == 9 then return sub == 0 and "book" or "scroll" end
  if class == 0 then return USED[sub] or "sack" end
  if class == 7 then
    if sub == 8 then return (id % 3 == 0) and "slim" or "fish" end      -- what is cooked: fish, here
    return GOODS[sub] or "sack"
  end
  if class == 3 then return "gem" end
  if class == 13 then return "key" end
  return "sack"
end
-- By item, where the class can't tell a bar from an ore (Data/CatchArt.lua, read once: tools/catch_art.py writes it).
local named, tinted
local function byItem(id)
  if not named then
    named, tinted = {}, {}
    local art = FA.CatchArt or {}
    for shape, ids in pairs(art.shapes or {}) do
      for one in ids:gmatch("%d+") do named[tonumber(one)] = shape end
    end
    for _, t in pairs(art.tints or {}) do
      for one in t[4]:gmatch("%d+") do tinted[tonumber(one)] = t end
    end
  end
  return named[id], tinted[id]
end
local COLOUR = {
  [13888] = { 0.78, 0.44, 0.33 }, [13893] = { 0.36, 0.62, 0.64 }, [13754] = { 0.36, 0.62, 0.64 },
  [13760] = { 0.88, 0.64, 0.51 }, [7080] = { 0.62, 0.86, 0.95 },
  [13755] = { 0.74, 0.38, 0.80 }, [13422] = { 0.56, 0.62, 0.30 }, [13757] = { 0.36, 0.40, 0.78 },     -- after their icons: a purple squid, an olive eel, a blue one
}
local COLOURS = { { 0.78, 0.52, 0.36 }, { 0.50, 0.68, 0.58 }, { 0.85, 0.72, 0.46 }, { 0.52, 0.64, 0.80 }, { 0.76, 0.50, 0.55 },
                  { 0.66, 0.72, 0.50 }, { 0.64, 0.58, 0.74 }, { 0.44, 0.66, 0.70 } }

-- The item's shape, colour and size (1 the usual). kind: "open" or "locked" for a clam, a crate or a chest, false otherwise;
-- class, sub, slot: the game's class and subclass ids and the slot it is worn in (GetItemInfoInstant's).
-- Everything is drawn as something: by item where the addon knows it, otherwise from its class, and a sack when the
-- game says nothing of it.
function Waterline.Looks(id, kind, class, sub, slot)
  id = id or 0
  local shape, tint = byItem(id)
  -- a fish painted after its icon in the game, in its own colours (fish_NN and head_NN: tools/waterline_art.py)
  if shape and (shape:find("^fish_") or shape:find("^head_")) then return shape, { 1, 1, 1 }, big[id] and 1.5 or 1 end
  if big[id] then return big[id][1], big[id][2], 1.5 end
  shape = SHAPE[id]
  if OWN[shape] then return shape, { 1, 1, 1 }, 1 end
  if not shape then
    shape, tint = byItem(id)
    if OWN[shape] then return shape, { 1, 1, 1 }, 1 end
    if not shape then
      if kind and (class == nil or class == 15) then shape = kind == "locked" and "chest" or "crate"
      else shape = byClass(id, class, sub, slot) end
    end
  end
  local colour = tint or COLOUR[id] or THING[shape]
  if colour == true then colour = MADE_OF[sub] or MADE_OF[3] end
  return shape, colour or COLOURS[id % #COLOURS + 1], SIZE[shape] or 1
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

-- for the Cooking window (Campfire.lua) too; Round: a shape drawn as wide as it is high
Waterline.Label = label
function Waterline.Round(shape) return ROUND[shape] ~= nil end

------------------------------------------------------------------------
-- the water, drawn in the window and in the small round view
------------------------------------------------------------------------
local LINE_PARTS = 10
local INK = { 0.04, 0.15, 0.20 }

-- What the angler is doing, and how far through it (0 to 1). cast, pulled: seconds since the line went out and came in;
-- doing: "lure" while one goes on the line, "eat" during a meal.
function Waterline.Stage(out, cast, pulled, doing)
  if out then
    if cast and cast < CAST then return "cast", cast / CAST end
    return "wait", 0
  end
  if pulled and pulled < REEL then return "reel", pulled / REEL end
  return doing or "idle", 0
end

-- two bones of one length from a to b, bent to one side: where the joint is
local function joint(x0, y0, x1, y1, len, side)
  local dx, dy = x1 - x0, y1 - y0
  local d = math.max(0.01, math.sqrt(dx * dx + dy * dy))
  local h = math.sqrt(math.max(0, len * len - d * d / 4))
  return (x0 + x1) / 2 - dy / d * h * side, (y0 + y1) / 2 + dx / d * h * side
end
local function reach(x0, y0, x1, y1, len)     -- no further than the arm is long
  local dx, dy = x1 - x0, y1 - y0
  local d = math.sqrt(dx * dx + dy * dy)
  local s = d > len * 2 and len * 2 / d or 1
  return x0 + dx * s, y0 + dy * s
end
Waterline.Joint, Waterline.Reach = joint, reach

-- How much of the way to go in dt, the same at any frame rate.
local function soft(dt, rate) return 1 - math.exp(-dt * rate) end
Waterline.Soft = soft
--[[ Going over to something else: where a thing was is left behind little by little, not at once. Each frame: turn(whether it
     is something else now, dt), then glide(i, v) for every thing i, v being where it should be; it gives where it is. ]]
function Waterline.Glide()
  local was, off, turned, left = {}, {}, false, 1
  return function(i, v)
    if turned and was[i] then off[i] = was[i] - v end
    v = v + (off[i] or 0) * left
    was[i] = v
    return v
  end, function(now, dt) turned, left = now, now and 1 or left * math.exp(-dt * 8) end
end
-- An elbow (1, 2) or a knee (3, 4), from the shoulder or the hip: it swings over to its other side, not at once.
function Waterline.Swing()
  local bends = { {}, {}, {}, {} }
  return function(i, x, y, dt, speed)
    local b = bends[i]
    local dx, dy = x - (b[1] or x), y - (b[2] or y)
    local go = math.min(1, (speed or 90) * dt / math.max(0.01, math.sqrt(dx * dx + dy * dy)))
    b[1], b[2] = (b[1] or x) + dx * go, (b[2] or y) + dy * go
    return b[1], b[2]
  end
end

--[[ What the figure wears, here and at the campfire: a hat and boots while you wear ones that add to Fishing.
     Waterline.worn() says which: hat, boots (Fishing.lua's). The figure looks to the left. ]]
Waterline.worn = function() return false, false end
Waterline.pole = function() end                  -- the item id of the pole in the hand: the better ones have their own look
local POLES = { [6366] = "pole_darkwood", [6367] = "pole_iron", [19022] = "pole_pagle", [19970] = "pole_arcanite" }
Waterline.rod = function() return false end      -- Cookie's Stirring Rod equipped: the cook's stick
-- What moves is drawn where it is, between two pixels too: snapped to whole ones it would go in little jumps.
function Waterline.Free(...)
  for i = 1, select("#", ...) do
    local t = select(i, ...)
    if t and t.SetSnapToPixelGrid then t:SetSnapToPixelGrid(false); t:SetTexelSnappingBias(0) end
  end
end
function Waterline.Dress(f, tex, k)
  local hat, boots = tex("hat", "BORDER", 4), { tex("boot", "BORDER", 3), tex("boot", "BORDER", 3) }
  hat:SetVertexColor(0.86, 0.68, 0.38); hat:SetSize(18 * k, 9 * k); hat:Hide()
  for _, b in ipairs(boots) do b:SetVertexColor(0.66, 0.43, 0.22); b:SetSize(9 * k, 9 * k); b:SetTexCoord(1, 0, 0, 1); b:Hide() end
  Waterline.Free(hat, boots[1], boots[2])
  local d = {}
  -- the middle of the head, in pixels from the frame's top left, and the body's lean
  function d.head(x, y, lean)
    d.hat, d.boots = Waterline.worn()
    hat:SetShown(d.hat and true or false)
    if not d.hat then return end
    hat:ClearAllPoints(); hat:SetPoint("CENTER", f, "TOPLEFT", x, -(y - 4.1 * k))
    if hat.SetRotation then hat:SetRotation(math.rad(math.max(-14, math.min(14, (lean or 0) * 1.6)))) end
  end
  function d.foot(i, x, y)
    local b = boots[i]
    b:SetShown(d.boots and true or false)
    if d.boots then b:ClearAllPoints(); b:SetPoint("CENTER", f, "TOPLEFT", x - 0.9 * k, -(y - 2.4 * k)) end
  end
  return d
end

--[[ The angler: a stick figure on a jetty at the right, facing the water. Measured from between the feet, x towards the
     water and y up, in the window's pixels (k makes it smaller). A pose is where the hands hold the rod, the rod's angle
     (0 level towards the water, 90 straight up), how far the body leans to the water, and how deep the knees bend. ]]
local ROD, HIP, BACK, ARM, LEG = 36, 17, 13, 6.6, 8.8
local POSES = {                       -- hand x, y, rod, lean, knees
  idle = { 7, 20, 74, 0, 0.6 },
  back = { -2, 32, 124, -3.5, 1.5 },  -- the swing back
  throw = { 13, 25, 12, 5, 2 },       -- and forward
  wait = { 9, 23, 36, 1, 0.5 },
  reel = { 6, 23, 66, -3, 2.5 },
  lure = { 8, 18, 79, 1, 1 },       -- the rod in the crook of one arm, the line's end in the other hand
  eat = { 6, 12, 62, -1, 13.6 },      -- sat on the jetty, the rod across the knees
}
local RATE = { idle = 7, back = 15, throw = 20, wait = 8, reel = 13, lure = 7, eat = 5 }      -- how fast each is taken up
-- What is done now and then while nothing else is, one at a time: how long it takes, and when.
local HABITS = {
  { "scratch", 2.4 }, { "look", 3.0 }, { "step", 1.1 }, { "tap", 2.2 }, { "nod", 1.8 },
  { "stretch", 2.8, "idle" }, { "jig", 1.5, "wait" }, { "jig", 1.5, "wait" },
}
local function angler(f, tex, o)
  local k, fx, deck = o.k, o.x, o.deck
  local a, pose, n = { tipX = fx, tipY = deck }, { unpack(POSES.idle) }, 0
  local aim = { unpack(POSES.idle) }                     -- what the pose follows: so it sets off softly too
  local glide, turn = Waterline.Glide()
  local swing, hadPole = Waterline.Swing(), nil
  local feet = { -4, 4.5 }
  local own, ownLook = tex("disc", "BORDER", 1), nil     -- a pole with its own look, in place of the plain line; his hands are over it
  own:SetSize(46 * k, 11.5 * k); own:Hide()
  local dab = tex("disc", "BORDER", 3)                   -- what the free hand holds: the lure, or a bite to eat
  dab:Hide()
  Waterline.Free(own, dab)
  local doing, since0 = nil, 0
  local breathing, effort = math.random() * 6, 0         -- where in a breath; out of breath, 1 to 0
  local habit, began, ease, pause, stepTo = nil, 0, 0, 2, nil
  local function at(x, y) return fx - x * k, deck - y * k end
  -- the jetty: a plank, and posts that go into the water
  for i, x in ipairs(o.posts) do
    local post = tex("plank", "BORDER", -3)
    post:SetPoint("TOPLEFT", x, -deck); post:SetSize(math.max(2, 3.5 * k), o.sea + 10 - deck)
    post:SetVertexColor(INK[1], INK[2], INK[3], 0.8 - i * 0.1)
  end
  local plank = tex("plank", "BORDER", -1)
  plank:SetPoint("TOPLEFT", o.from, -deck); plank:SetPoint("BOTTOMRIGHT", f, "TOPRIGHT", 0, -(deck + math.max(2, 3 * k)))
  plank:SetVertexColor(INK[1], INK[2], INK[3])
  local head = tex("disc", "BORDER", 2)
  local dress = Waterline.Dress(f, tex, k)
  head:SetSize(10 * k, 10 * k); head:SetVertexColor(INK[1], INK[2], INK[3]); Waterline.Free(head)

  -- a limb: a line with a round end, so that a bent knee or elbow has no gap
  local limbs = {}
  local function limb(x0, y0, x1, y1, thick, bare)
    n = n + 1
    local l = limbs[n]
    if not l then
      l = { line = f.CreateLine and f:CreateLine(nil, "BORDER", nil, 2), dot = not bare and tex("disc", "BORDER", 2) }
      if l.line then l.line:SetTexture(TEX .. "limb"); l.line:SetVertexColor(INK[1], INK[2], INK[3]); l.line:SetThickness(thick * 1.25) end
      if l.dot then l.dot:SetSize(thick * 1.07, thick * 1.07); l.dot:SetVertexColor(INK[1], INK[2], INK[3]) end
      Waterline.Free(l.line, l.dot)
      limbs[n] = l
    end
    local ax, ay = at(x0, y0)
    local bx, by = at(x1, y1)
    if l.line then l.line:SetStartPoint("TOPLEFT", f, ax, -ay); l.line:SetEndPoint("TOPLEFT", f, bx, -by) end
    if l.dot then l.dot:ClearAllPoints(); l.dot:SetPoint("CENTER", f, "TOPLEFT", bx, -by) end
    return l
  end
  -- what he holds up: its shape, colour and width (twice its height, or as wide as high when round)
  local shine, prize = tex("glow", "BORDER", 1), tex("fish", "BORDER", 5)
  shine:SetVertexColor(1, 0.86, 0.45); shine:Hide(); prize:Hide(); Waterline.Free(shine, prize)
  local prizeW, round = 24, false
  function a.prize(shape, c, w, isRound)
    prize:SetTexture(TEX .. shape); prize:SetVertexColor(c[1], c[2], c[3]); Waterline.Free(prize)
    prizeW, round = w * k, isRound
    prize:SetSize(prizeW, round and prizeW or prizeW / 2)
    if prize.SetRotation then prize:SetRotation(round and 0 or 1.45) end
    shine:SetSize(prizeW * 2.4, prizeW * 2.4)
  end
  -- up: how far a catch is held out to be seen, 0 to 1
  function a.move(t, dt, stage, q, pole, up)
    up = up or 0
    local name = stage
    if stage == "cast" then name = q < 0.36 and "back" or q < 0.72 and "throw" or "wait" end
    local to, rate = POSES[name], soft(dt, RATE[name] * 2)
    for i = 1, 5 do aim[i] = aim[i] + (to[i] - aim[i]) * rate; pose[i] = pose[i] + (aim[i] - pose[i]) * rate end
    local hx, hy, rod, lean, knees = pose[1], pose[2], pose[3], pose[4], pose[5]
    turn(stage ~= doing or pole ~= hadPole, dt)
    hadPole = pole
    if stage ~= doing then doing, since0 = stage, t end
    local at0 = t - since0                               -- how long this has been going on
    local busy = stage == "cast" or stage == "reel"
    local hands = busy or stage == "lure" or stage == "eat" or up > 0
    -- down on the jetty with the legs out, and up again
    local sit = stage == "eat"
    if sit or feet[1] > -2.8 then
      local by = soft(dt, 6)
      feet[1] = feet[1] + ((sit and 7 or -4) - feet[1]) * by; feet[2] = feet[2] + ((sit and 10.5 or 4.5) - feet[2]) * by
    end
    effort = busy and math.min(1, effort + dt * 1.5) or effort * math.max(0, 1 - dt * 0.22)
    breathing = breathing + dt * (1.6 + effort * 2.6)
    local breath = math.sin(breathing) * (0.75 + effort * 0.55)

    -- a habit: taken up and let go of softly, and dropped when there is fishing to do
    if habit and (hands or habit[3] and habit[3] ~= stage or t - began > habit[2]) then
      ease = ease - dt * 4
      if ease <= 0 then habit, ease, pause = nil, 0, t + 1.5 + math.random() * 4 end
    elseif habit then ease = math.min(1, ease + dt * 4)
    elseif not hands and t > pause then
      local pick = HABITS[math.random(#HABITS)]
      if not pick[3] or pick[3] == stage then
        habit, began = pick, t
        if pick[1] == "step" then stepTo = { math.random(2), math.random() * 2.2 - 1.1 } end
      end
    end
    local does, e, since = habit and habit[1], ease * ease * (3 - 2 * ease), t - began

    -- the weight going from one foot to the other, never quite the same twice; the head a little behind
    local calm = busy and 0.2 or 1
    local sway = (math.sin(t * 0.47) + 0.6 * math.sin(t * 0.31 + 2) + 0.3 * math.sin(t * 1.07)) * 0.8 * (sit and 0.25 or calm)
    local headX, headY = math.sin(t * 0.39 + 1) * 0.7 * calm + math.sin(t * 0.83) * 0.3 * calm, 0
    rod = rod + math.sin(t * 0.6) * 1.6 * calm + breath * 0.8
    local lift, toe = 0, 0
    if does == "look" then lean = lean + 3.2 * e; headX = headX + 1.6 * e; headY = -0.8 * e                     -- into the water
    elseif does == "nod" then headY = -math.abs(math.sin(since * 3.4)) * 1.3 * e; headX = headX + 0.5 * e
    elseif does == "stretch" then lean = lean - 3.4 * e; headX = headX - 1.5 * e; hy = hy + 7 * e; hx = hx - 2 * e; rod = rod + 16 * e; knees = knees - 0.5 * e
    elseif does == "jig" then rod = rod + math.max(0, math.sin(since * 8.4)) * 9 * e; hy = hy + math.max(0, math.sin(since * 8.4)) * 1.2 * e
    elseif does == "tap" then toe = math.max(0, math.sin(since * 11)) * 1.5 * e
    elseif does == "step" then
      local i, want = stepTo[1], (stepTo[1] == 1 and -4 or 4.5) + stepTo[2]
      feet[i] = feet[i] + (want - feet[i]) * soft(dt, 6)
      lift = math.max(0, math.sin(math.min(1, since / 0.8) * math.pi)) * 2 * e
      sway = sway + (i == 1 and 1.2 or -1.2) * e
    end
    -- the lure: out of the pocket, on to the line, and twisted tight. A bite: from the lap to the mouth, then chewed.
    local ate = math.max(0, at0 - 0.6)
    local took, bite = math.max(0, math.min(1, (at0 - 0.35) / 0.5)), 0
    took = took * took * (3 - 2 * took)
    if stage == "lure" then headX = headX + 1.6 * took; headY = headY - 1.4 * took
    elseif sit then
      local round = (ate % 2.6) / 2.6
      bite = math.max(0, math.min(1, round < 0.3 and round / 0.2 or (0.5 - round) / 0.2))
      bite = bite * bite * (3 - 2 * bite)
      headY = headY - 0.6 * bite + math.sin(at0 * 15) * 0.45 * math.max(0, math.min(1, (round - 0.45) * 12, (1 - round) * 12))
    end
    lean, headX, headY = lean - 1.6 * up, headX - 1.4 * up, headY + (0.6 + math.sin(t * 5) * 0.4) * up      -- he looks at it
    if stage == "reel" then rod = rod + math.sin(q * 19) * 7; lean = lean - math.sin(q * 19) end
    hy = hy + breath * 0.7
    lean, headX, headY = glide(1, lean), glide(2, headX), glide(3, headY)
    n = 0
    local thick = math.max(1.3, 2.5 * k)
    local hipX, hipY = sway - lean * 0.4, HIP - knees - math.abs(sway) * 0.2
    local neckX, neckY = hipX + lean - sway * 0.45, hipY + BACK + breath * 0.6
    for i, foot in ipairs(feet) do
      local up = 0.6 + (does == "step" and stepTo[1] == i and lift or i == 2 and toe or 0)
      local kx, ky = joint(hipX, hipY, foot, up, LEG, 1)
      kx, ky = swing(i + 2, kx - hipX, ky - hipY, dt)
      kx, ky = hipX + kx, hipY + ky
      limb(hipX, hipY, kx, ky, thick); limb(kx, ky, foot, up, thick)
      dress.foot(i, at(foot, up))
    end
    limb(hipX, hipY, neckX, neckY, thick)
    local hdX, hdY = at(neckX + lean * 0.15 + 0.6 + headX, neckY + 5 + headY + breath * 0.2)
    head:ClearAllPoints(); head:SetPoint("CENTER", f, "TOPLEFT", hdX, -hdY)
    dress.head(hdX, hdY, lean)

    -- both hands on the rod; without one they hang. Reeling, the near hand turns the reel.
    local c, s = math.cos(math.rad(rod)), math.sin(math.rad(rod))
    local shX, shY = neckX, neckY - 2
    if not pole then hx, hy, c, s = 3, shY - 12 + breath, 0, 1 end
    hx, hy = reach(shX, shY, glide(4, hx), glide(5, hy), ARM)
    local nx, ny = hx - c * 5, hy - s * 5
    if not pole then nx, ny = -2.5, shY - 12.2
    elseif stage == "reel" then nx, ny = hx - c * 3 + math.cos(t * 17) * 2.4 + s, hy - s * 3 + math.sin(t * 17) * 2.4 - c end
    if does == "scratch" then          -- the near hand off the rod and up to the back of the head
      nx = mix(nx, neckX + headX - 3.4 + math.sin(since * 15) * 0.8, e); ny = mix(ny, neckY + 6.5 + math.sin(since * 15) * 0.7, e)
    end
    if stage == "lure" then
      nx = mix(-2.5, 8.5 + math.cos(t * 9) * 0.8, took); ny = mix(hipY + 1, shY - 3.5 + math.sin(t * 9) * 0.8, took)
    elseif sit then nx = mix(4, neckX + headX + 3.6, bite); ny = mix(hipY + 4, neckY + 3.6 + headY, bite) end
    nx, ny = mix(nx, shX - 12, up), mix(ny, shY + 5.5 + math.sin(t * 5) * 0.5 * up, up)
    nx, ny = reach(shX, shY, glide(6, nx), glide(7, ny), ARM)
    a.handX, a.handY = at(nx, ny)
    a.took = took
    prize:SetShown(up > 0.05); shine:SetShown(up > 0.05)
    if up > 0.05 then
      local y = a.handY + (round and -prizeW * 0.3 or prizeW * 0.42)      -- by the mouth, hanging; a round one on the palm
      prize:SetAlpha(math.min(1, up * 1.6)); shine:SetAlpha((0.5 + 0.15 * math.sin(t * 4)) * up)
      for _, x in ipairs({ prize, shine }) do x:ClearAllPoints(); x:SetPoint("CENTER", f, "TOPLEFT", a.handX + (round and 0 or 1.5 * k), -y) end
    end
    dab:SetShown(stage == "lure" and at0 > 0.3 or sit and at0 > 0.6)
    if stage == "lure" or sit then
      local left = sit and 1 - math.floor((ate % 10.4) / 2.6 + 0.55) * 0.2 or 0.75       -- four bites to a piece
      dab:SetSize(5.2 * k * left, 5.2 * k * left)
      if sit then dab:SetVertexColor(0.93, 0.75, 0.48) else dab:SetVertexColor(1, 0.83, 0.35) end
      dab:ClearAllPoints(); dab:SetPoint("CENTER", f, "TOPLEFT", a.handX - 1.5 * k, -(a.handY - 1 * k))
    end
    for i = 1, 2 do
      local x, y = i == 1 and hx or nx, i == 1 and hy or ny
      local ex, ey = joint(shX, shY, x, y, ARM, x >= shX and -1 or 1)
      ex, ey = swing(i, ex - shX, ey - shY, dt, busy and 300 or 90)
      ex, ey = shX + ex, shY + ey
      limb(shX, shY, ex, ey, thick); limb(ex, ey, x, y, thick)
    end
    local tx, ty = hx + c * ROD, hy + s * ROD
    local r = limb(hx - c * 7, hy - s * 7, tx, ty, math.max(1, 1.4 * k), true)
    a.tipX, a.tipY = at(tx, ty)
    local look = pole and POLES[Waterline.pole() or 0] or nil
    if r.line then r.line:SetShown(pole and not look or false) end
    own:SetShown(look ~= nil)
    if look then
      if look ~= ownLook then ownLook = look; own:SetTexture(TEX .. look); Waterline.Free(own) end
      local bx, by = at(hx - c * 7, hy - s * 7)
      own:ClearAllPoints(); own:SetPoint("CENTER", f, "TOPLEFT", (a.tipX + bx) / 2, -(a.tipY + by) / 2)
      if own.SetRotation then own:SetRotation(math.atan2(a.tipY - by, bx - a.tipX)) end
    end
  end
  return a
end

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
  s.ring, s.wet = 0, 0                -- how far the rings have spread; how much of them is to be seen
  Waterline.Free(s.bobber, s.rings[1], s.rings[2], s.front.body, s.front.light, s.back.body, s.back.light)
  Waterline.Free(unpack(s.parts))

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

  o.angler.sea = sea
  s.angler = angler(f, tex, o.angler)
  local hang = o.bobber * 1.1         -- how far the bobber hangs from the rod's tip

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

  -- one moment: t the clock, dt since the last, what the angler is doing and how far through it, and whether a pole is on
  local wasPole
  local glide, turn = Waterline.Glide()
  local lastStage
  local swing, speed, lastTip = 0, 0, nil        -- the bobber, hanging: how far out of plumb, and its speed
  function s.move(t, dt, stage, q, pole, up)
    s.scroll = (s.scroll + dt * 0.035) % 1
    local a = s.scroll
    for _, x in ipairs({ s.front.body, s.front.light }) do x:SetTexCoord(a, a + s.front.span, 0, 1) end
    local b = (1.37 - a * 2) % 1
    for _, x in ipairs({ s.back.body, s.back.light }) do x:SetTexCoord(b, b + s.back.span, 0, 1) end
    pole = pole or stage ~= "idle"
    s.angler.move(t, dt, stage, q, pole, up)
    if pole ~= wasPole then
      wasPole = pole
      s.bobber:SetShown(pole)
      for _, l in ipairs(s.parts) do l:SetShown(pole) end
    end

    local tipX, tipY = s.angler.tipX, s.angler.tipY
    local float = sea - o.bobber * 0.16
    -- it hangs from the tip and swings when the tip moves
    local moved = lastTip and (tipX - lastTip) / hang or 0
    lastTip = tipX
    if stage == "wait" then swing, speed = 0, 0
    else
      speed = (speed - swing * 42 * dt) * math.max(0, 1 - 1.3 * dt)
      swing = math.max(-1, math.min(1, swing - moved * 0.7 + speed * dt))
    end
    local downX, downY = tipX + math.sin(swing) * hang, tipY + math.cos(swing) * hang
    local x, y, sag, wet, stir
    if stage == "wait" then
      x, y, sag, wet = o.bobX, float + math.sin(t * 2) * 1.2, 0.55, 1
      s.since = (s.since or 0) + dt
      stir = math.max(0, 1 - s.since * 1.4)                                             -- the splash dying down
    elseif stage == "cast" then
      local fly = math.max(0, math.min(1, (q - 0.45) / 0.55))
      if fly == 0 then x, y = downX, downY; s.fromX, s.fromY = x, y
      else
        x = mix(s.fromX or downX, o.bobX, fly)
        y = mix(s.fromY or downY, float, fly * fly) - math.sin(fly * math.pi) * o.bobber * 0.5
      end
      sag, s.since = -0.25 * fly, 0
    elseif stage == "reel" then
      -- along the water to the jetty, then up out of it
      local along, up = math.min(1, q / 0.6), math.max(0, (q - 0.6) / 0.4)
      along = along * along * (3 - 2 * along); up = up * (2 - up)
      local shore = math.min(tipX, o.angler.from - o.bobber * 0.7)
      x = mix(mix(o.bobX, shore, along), downX, up)
      y = mix(float + math.abs(math.sin(q * 19)) * o.bobber * 0.35, downY, up)
      sag = 0
      if up == 0 then wet, stir = 1, 1 end
    else
      x, y, sag = downX, downY, 0
      -- the line's end drawn in to the hand that puts the lure on, and let go again
      s.held = math.max(0, math.min(1, (s.held or 0) + (stage == "lure" and s.dabbing and 2.5 or -3) * dt))
      if s.held > 0 then
        local h = s.held * s.held * (3 - 2 * s.held)
        x, y = mix(x, s.angler.handX - o.bobber * 0.35, h), mix(y, s.angler.handY + o.bobber * 0.3, h)
        if h > 0.5 then local still = 1 - soft(dt, 12); swing, speed = swing * still, speed * still end
      end
    end
    s.dabbing = stage == "lure" and s.angler.took > 0.7
    turn(stage ~= lastStage, dt)
    lastStage = stage
    x, y, sag = glide(1, x), glide(2, y), glide(3, sag)
    s.bobX, s.bobY = x, y
    s.bobber:ClearAllPoints()
    s.bobber:SetPoint("CENTER", f, "TOPLEFT", x, -y)
    local endY = y - o.bobber * 0.45
    draw(tipX, tipY, (tipX + x) / 2, (tipY + endY) / 2 + (sea - tipY) * 0.5 * sag, x, endY)
    s.stir = (s.stir or 0) + ((wet and stir or s.stir or 0) - (s.stir or 0)) * soft(dt, 12)
    stir = s.stir
    s.ring = (s.ring + dt * mix(0.28, 1.6, stir)) % 1
    s.wet = s.wet + ((wet or 0) - s.wet) * soft(dt, 14)
    for i, ring in ipairs(s.rings) do
      ring:SetShown(s.wet > 0.02)
      if s.wet > 0.02 then
        local p = (s.ring + (i - 1) * 0.5) % 1
        local size = o.bobber * (0.9 + p * mix(1.9, 3.2, stir))
        ring:SetSize(size, size)
        ring:SetAlpha((1 - p) * mix(0.35, 0.8, stir) * s.wet)
        ring:ClearAllPoints(); ring:SetPoint("CENTER", f, "TOPLEFT", x, -(sea + 2))
      end
    end
  end
  return s
end

------------------------------------------------------------------------
-- the right-click menu
------------------------------------------------------------------------
-- One small frame of lines: { label, value, what it does }, or false for a rule. A click anywhere else closes it, and so
-- does a line that does something; one that is on or off changes and leaves it open for the next.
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
  local source, fill, read, wide = nil, nil, 0, 0         -- what gives the lines; seconds since they were read; the widest yet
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
    r:SetScript("OnClick", function(self)
      local value = self.right:GetText()
      if value == "on" or value == "off" then self.act(); fill() return end
      self.hl:Hide(); away:Hide(); self.act()
    end)
    m.rows[i] = r
    return r
  end
  function fill()
    local y, n, k = 6, 0, 0
    read = 0
    for _, it in ipairs(source()) do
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
  end
  m:SetScript("OnUpdate", function(_, dt)                  -- what a click changed may take a moment to show
    read = read + dt
    if read > 0.2 and source then fill() end
  end)
  function m.open(items)
    source, wide = items, 0
    fill()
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
       hasPole() out()           a pole is on; the line is out
       value()                   total, kinds at the vendor's price, to open, locked, and each kind's { each, from }
       looks(f)                  a caught kind's id, "open" | "locked" | false, and item class
       skill()                   your Fishing, { gear, lure, buffs }, Luremaster { rank, max, chance, known }; nil unlearned
       lure() food()             seconds left, or nil (food: also whether you are eating)
       luring()                  a lure is going on
       clock(sec) gold(copper) itemIcon(id) say(text)
       step(field)               "lure" or "food" in or out of the key
       items(menu's own)         the right-click menu's lines
       setKey(key)
       saved(field, frame)       keeps a frame's place, dragged
       place(field, frame)       puts it back there ]]
--[[ A window's own X, in its top right corner: thin and faint, there once the mouse is on the window, bright under it.
     rest: how much of it shows with the mouse elsewhere. ]]
local function corner(f, rest, act, strokes, point, x)
  local b = CreateFrame("Button", nil, f)
  b:SetSize(22, 22); b:SetPoint(point, f, point, x, -3)
  b:SetFrameLevel((f:GetFrameLevel() or 1) + 30)
  b:RegisterForClicks("LeftButtonUp")
  if b.CreateLine then
    for _, s in ipairs(strokes) do
      local l = b:CreateLine(nil, "OVERLAY", nil, 6)
      l:SetTexture(TEX .. "limb"); l:SetThickness(strokes.thick); l:SetVertexColor(1, 1, 1)
      l:SetStartPoint("TOPLEFT", b, s[1], -s[2]); l:SetEndPoint("TOPLEFT", b, s[3], -s[4])
    end
  end
  local on, alpha = false, rest
  b:SetAlpha(rest)
  b:SetScript("OnUpdate", function(_, dt)
    local want = on and 1 or f:IsMouseOver() and 0.65 or rest
    if want ~= alpha then
      alpha = want > alpha and math.min(want, alpha + dt * 5) or math.max(want, alpha - dt * 3)
      b:SetAlpha(alpha)
    end
  end)
  b:SetScript("OnEnter", function() on = true; GameTooltip:Hide() end)      -- the window's own, if it is still up
  b:SetScript("OnLeave", function() on = false end)
  b:SetScript("OnClick", function() on = false; act() end)
  return b
end
function Waterline.Close(f, rest, act)
  return corner(f, rest, act, { thick = 1.8, { 7, 7, 15, 15 }, { 7, 15, 15, 7 } }, "TOPRIGHT", -3)
end
-- The one beside it, as a program's window has it: two squares make the window Mini, one square makes Mini the window.
function Waterline.Size(f, rest, act, small)
  if small then
    return corner(f, rest, act, { thick = 1.6, { 7, 7, 15, 7 }, { 15, 7, 15, 15 }, { 15, 15, 7, 15 }, { 7, 15, 7, 7 } }, "TOPLEFT", 3)
  end
  return corner(f, rest, act, { thick = 1.6, { 6, 9.5, 12.5, 9.5 }, { 12.5, 9.5, 12.5, 16 }, { 12.5, 16, 6, 16 }, { 6, 16, 6, 9.5 },
                                { 9, 6.5, 15.5, 6.5 }, { 15.5, 6.5, 15.5, 13 }, { 9, 6.5, 9, 9 }, { 15.5, 13, 13, 13 } }, "TOPRIGHT", -25)
end

--[[ The windows and the portholes, the one behind first. Windows on one level are drawn as one, all their backgrounds
     and then all their text; so each has levels of its own, and the one shown or clicked last is in front. ]]
local stack = {}
function Waterline.Front(f)
  if stack[#stack] == f then return end
  for i = #stack, 1, -1 do if stack[i] == f then table.remove(stack, i) end end
  stack[#stack + 1] = f
  for i, w in ipairs(stack) do w:SetFrameLevel(i * 40) end       -- the X is the highest in a window, 30 up
  for _, w in ipairs(stack) do local moved = rawget(w, "restacked"); if moved then moved() end end
end

function Waterline.New(api)
  local view = {}
  local time_, castAt, pulled, pullName, capturing = 0, nil, nil, nil, false
  local menu

  local function shortKey()
    return (api.db().key:gsub("ALT%-", "A-"):gsub("CTRL%-", "C-"):gsub("SHIFT%-", "S-"))
  end
  local NEXT = { bobber = "", lure = "Lure", food = "Eat", wait = "Eating", cast = "Cast" }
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
    menu.open(function() return api.items(function() capture(true) end) end)
  end

  -- a frame you can drag by any part of it and right-click anywhere
  local function movable(f, field)
    f:SetFrameStrata("MEDIUM"); f:SetClampedToScreen(true); f:SetMovable(true)
    Waterline.Front(f)
    f:HookScript("OnShow", Waterline.Front)
    f.handle = function(part, click)
      part:EnableMouse(true); part:RegisterForDrag("LeftButton")
      part:SetScript("OnDragStart", function() GameTooltip:Hide(); f.dragged = true; f:StartMoving() end)
      part:SetScript("OnDragStop", function() f:StopMovingOrSizing(); api.saved(field, f) end)
      part:SetScript("OnMouseDown", function() f.dragged = false; Waterline.Front(f) end)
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

  -- for the Cooking window
  view.movable, view.tip, view.shortKey = movable, tip, shortKey
  function view.capturing() return capturing end
  view.menu = openMenu

  local win = CreateFrame("Frame", "ForeverArmouryFishingWaterline", UIParent)
  win:SetSize(W, H); win:Hide()
  movable(win, "pos")
  view.frame = win
  view.size = Waterline.Size(win, 0.28, api.resize)
  view.close = Waterline.Close(win, 0.28, api.close)
  local sea = scene(win, W, H, SEA, { mask = TEX .. "mask_box", sun = 24, sunX = W / 2, sunTop = 18, bobber = 11, bobX = BOB_X,
                                      angler = { x = 294, deck = 73, k = 1, from = 272, posts = { 278, 308 } } })

  -- in the sky: the worth, an hour's, the clock; what the key does next
  local big, hour, clock = label(win, 25, true), label(win, 15), label(win, 15)
  big:SetPoint("TOPLEFT", 13, -8); hour:SetPoint("TOPLEFT", 13, -36); clock:SetPoint("TOPLEFT", 13, -54)
  local nextIcon = win:CreateTexture(nil, "OVERLAY"); nextIcon:SetSize(18, 18); nextIcon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  local nextText = label(win, 15, true, "CENTER");   nextIcon:SetPoint("BOTTOM", nextText, "TOP", 0, 3)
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
      Waterline.Free(f.tex)
      swimmers[lane][i] = f
    end
    return f
  end

  local proudFor, proudUp = 0, 0             -- how long he still holds a catch up, and how far it is up
  local leap = { tex = sea.tex("fish", "ARTWORK", 5) }
  leap.tex:Hide(); Waterline.Free(leap.tex)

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
    view.mini.text:SetText(capturing and "Press a key" or db.key == "" and "Set key" or mode and NEXT[mode] or not api.hasPole() and "No pole" or "Key off")
    if not win:IsShown() then return end

    local list, total, s = rowsOf()
    big:SetText(api.gold(total))
    big:SetTextColor(1, 1, 1, s.state == "running" and 1 or 0.65)
    hour:SetText(s.elapsed > 60 and (api.gold(total / s.elapsed * 3600) .. " an hour") or "")
    view.times()
    nextText:SetText(capturing and "Press a key" or db.key == "" and "Click to set a key"
      or mode == "bobber" and "" or mode and (shortKey() .. ": " .. NEXT[mode]) or (api.hasPole() and "Key off" or "No pole on"))
    nextText:ClearAllPoints()
    if capturing or db.key == "" then nextText:SetPoint("BOTTOM", win, "TOPLEFT", 206, -(SEA - 5))
    else nextText:SetPoint("BOTTOM", win, "TOPLEFT", 222, -(SEA - 5)) end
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
        local id, kind, class, sub, slot = nil, false, nil, nil, nil
        if not d.more then id, kind, class, sub, slot = api.looks(d.f) end
        local shape, c, large = Waterline.Looks(id, kind, class, sub, slot)
        local n = d.more and 0 or math.min(FISH, math.ceil(math.sqrt(d.n) / 1.4))
        for k = 1, math.max(n, swimmers[i] and #swimmers[i] or 0) do
          local f = swimmer(i, k)
          if k <= n then
            if f.shape ~= shape then f.shape = shape; f.tex:SetTexture(TEX .. shape); Waterline.Free(f.tex) end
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

  -- the clock, once a second
  function view.times()
    clock:SetText(api.clock(api.session().elapsed))
  end

  -- A fish landed (its name) or lost (nil): the angler reels in, and what was caught comes in on the line.
  -- proud: the catch to hold up after that, as a session's fish ({ link }), or nil.
  function view.strike(name, proud)
    if proud then
      local shape, c, large = Waterline.Looks(api.looks(proud))
      local own = ROUND[shape]
      for _, a in ipairs({ sea.angler, view.small.angler }) do a.prize(shape, c, own and own * 0.75 or 24 * large, own and true or false) end
      proudFor = PROUD
    end
    if not pulled or time_ - pulled > 0.5 then pulled = time_ end      -- the line coming in has started it already
    pullName = name
    local f = name and api.session().fish[name]
    if f then
      local shape, c, large = Waterline.Looks(api.looks(f))
      leap.w = ROUND[shape] or 38 * large
      leap.h = ROUND[shape] and leap.w or leap.w / 2
      leap.tex:SetTexture(TEX .. shape); Waterline.Free(leap.tex); leap.tex:SetVertexColor(c[1], c[2], c[3])
      leap.on = true
    end
  end

  local wasOut, doing, doneAt = false, nil, 0
  local quiet, askedAt, luring, eating, pole = 1, nil, nil, nil, nil     -- the lure, the food and the pole: asked ten times a second
  local function moment(dt)
    time_ = time_ + dt
    local out = api.out() and true or false
    if out ~= wasOut then
      wasOut = out
      if out then castAt, pulled = time_, nil
      elseif not pulled then pulled, pullName = time_, nil end
    end
    if pulled and time_ - pulled > 1.6 then pulled = nil end
    if not askedAt or time_ - askedAt >= 0.1 then
      askedAt = time_
      local _, eats = api.food()
      luring, eating, pole = api.luring(), eats, api.hasPole()
    end
    local now = luring and "lure" or eating and "eat" or nil
    if now and now ~= doing then doing, doneAt = now, time_ + 1.6          -- long enough to see, however quick it was
    elseif not now and time_ > doneAt then doing = nil end
    local stage, q = Waterline.Stage(out, castAt and time_ - castAt, pulled and time_ - pulled, doing)
    -- held up while nothing else is in hand: a cast in between puts it off, so that it is seen however fast you fish
    local holds = proudFor > 0 and pole and (stage == "idle" or stage == "wait")
    if holds then proudFor = proudFor - dt end
    proudUp = math.max(0, math.min(1, proudUp + (holds and 4 or -5) * dt))
    local up = proudUp * proudUp * (3 - 2 * proudUp)
    if view.mini:IsShown() then view.small.move(time_, dt, stage, q, pole, up) end
    if not win:IsShown() then return end
    sea.move(time_, dt, stage, q, pole, up)
    quiet = quiet + (((stage == "reel" or stage == "cast") and 0 or 1) - quiet) * soft(dt, 14)
    nextText:SetAlpha(quiet); nextIcon:SetAlpha(quiet)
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
          local w = (ROUND[f.shape] or 36 * f.large) * f.size
          f.tex:SetSize(w, ROUND[f.shape] and w or w / 2)
          if f.v < 0 and not f.still then f.tex:SetTexCoord(1, 0, 0, 1) else f.tex:SetTexCoord(0, 1, 0, 1) end
          f.tex:SetAlpha(edge * (1 - (i - 1) * 0.05) * 0.95)
          f.tex:ClearAllPoints()
          f.tex:SetPoint("CENTER", win, "TOPLEFT", 108 + f.x * 144, -(l.y + f.y * 8 + math.sin(time_ * 1.6 + f.p) * 1.2))
        end
      end
    end
    if leap.on then
      if stage ~= "reel" then leap.on = false; leap.tex:Hide()
      else
        -- behind the bobber along the water, then hanging from the line
        local up = math.max(0, math.min(1, (q - 0.55) / 0.2))
        leap.tex:SetSize(leap.w, leap.h); leap.tex:SetTexCoord(0, 1, 0, 1)
        if leap.tex.SetRotation then leap.tex:SetRotation(math.sin(q * 30) * 0.2 + up * 1.45) end
        leap.tex:SetAlpha(math.min(1, q * 8, (1 - q) * 6))
        leap.tex:ClearAllPoints()
        leap.tex:SetPoint("CENTER", win, "TOPLEFT", sea.bobX - mix(leap.w * 0.6, 0, up), -(sea.bobY + mix(4, 5 + leap.w * 0.5, up)))
        leap.tex:Show()
      end
    end
  end
  local function tick(_, dt) moment(math.min(dt, 0.1)) end
  win:SetScript("OnUpdate", tick)
  win:SetScript("OnHide", function() if capturing then capture(false) end end)

  -- Mini: a porthole. The angler and the line, and below them what the key puts on next.
  local mini = CreateFrame("Frame", "ForeverArmouryFishingPorthole", UIParent)
  mini:SetSize(64, 64); mini:Hide()
  view.mini = mini
  movable(mini, "miniPos")
  view.small = scene(mini, 64, 64, 42, { mask = TEX .. "disc", sun = 11, sunX = 17, sunTop = 19, bobber = 6.5, bobX = 14,
                                         angler = { x = 43, deck = 39, k = 0.5, from = 33, posts = { 36, 52 } } })
  mini.icon = mini:CreateTexture(nil, "OVERLAY"); mini.icon:SetSize(18, 18)
  mini.icon:SetPoint("CENTER", mini, "BOTTOM", 0, 7)      -- in the water, below the angler
  mini.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  if mini.CreateMaskTexture and mini.icon.AddMaskTexture then
    local round = mini:CreateMaskTexture()
    round:SetTexture(TEX .. "disc", "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE"); round:SetAllPoints(mini.icon)
    mini.icon:AddMaskTexture(round)
  end
  mini.text = label(mini, 14, false, "CENTER"); mini.text:SetPoint("TOP", mini, "BOTTOM", 0, -4)
  mini.handle(mini, function() if api.db().key == "" then capture(true) end end)
  tip(mini, function(t)
    local mode = api.next()
    t:AddLine(mode and ("Next press: " .. NEXT_LONG[mode]) or "The fishing key does nothing now", 1, 1, 1)
    t:AddLine("Right-click for the menu", 0.6, 0.6, 0.6)
  end)
  view.grow = Waterline.Size(mini, 0, api.resize, true)
  Waterline.Close(mini, 0, api.close)
  mini:SetScript("OnUpdate", tick)

  -- the log beside this one, in its colours
  function view.skin(f)
    if not f.SetBackdrop then return end
    f:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
    f:SetBackdropColor(0.055, 0.184, 0.235, 0.96)
    f:SetBackdropBorderColor(0.16, 0.33, 0.38, 1)
  end
  return view
end
