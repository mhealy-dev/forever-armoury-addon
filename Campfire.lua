--[[ Cooking Buddy, the Fishing part's Cooking window: the angler at a fire on the shore with the session's catch, a
     skewer a kind, browning as it is cooked, and with it what else in the bags can be cooked; a fish you have no recipe
     for hangs there faint. Click a skewer to cook all of that kind. Drawn with Waterline.lua's pieces;
     Fishing.lua makes it and hands over the session, the prices and the recipes (api, below).

     The stars that are lit are Master Chef's ranks, and the fire burns lower as less is left to cook.

     A fire is an item: Simple Wood makes a Basic Campfire Kit, and the kit is used on the ground. The best recipes want
     an Iron Oven too, another item, placed by the fire; then it stands between the fire and him, and he cooks on it.

     At a vendor who has what a line is short of, the next step is to buy it: all the line needs, the top line first.

     The game cooks only on a press or a click of yours: step() is what one does, and using a kit or an oven takes one of
     the game's own secure buttons (the key's in Fishing.lua, the mouse's below). Whether the Cooking window has to be open
     for it isn't written anywhere, so a cook that doesn't start asks for the window, and the next press opens it. ]]

local ADDON, FA = ...
local Campfire = {}
FA.Campfire = Campfire

local TEX = "Interface\\AddOns\\" .. ADDON .. "\\Textures\\"
local W, H, GROUND = 320, 226, 82
local LANES, FOOD = 10, 5                 -- kinds shown, and of a kind at most on the skewer
local COOKING = 185                       -- the skill line
local COOKING_ICON = 133971
local FIRE, WOOD, FLINT = 1229737, 4470, 4471      -- the recipe for a Basic Campfire Kit, its Simple Wood, and the Flint and Tinder to have
local KITS = { { 279981, 1307227 }, { 279961, 1307252 }, { 279974, 1307237 } }       -- Basic, Journeyman and Expert: the kit, and its spell
local OVEN, OVEN_SPELL = 279982, 1307226
local NEVER = { [OVEN] = true, [279957] = true }       -- things for a camp, not dishes: made only when you ask the game
for _, k in ipairs(KITS) do NEVER[k[1]] = true end
-- what goes with a dish, and herbs: having some is not having something to cook
local SIDES = {}
for _, id in ipairs({ 2678, 2692, 3713, 159, 1179, 10284, 4536, 2894, 2596, 1205, 1708, 1645, 8766, 17194, 17196, 9061, 8150,
                      2452, 3821, 2447, 785, 3357, 3818, 8838, 13465 }) do SIDES[id] = true end
local MISSING = 3                         -- kinds without a recipe shown, at most
local LASTS = 900                         -- seconds a fire and an oven stay
-- the recipes that want an Iron Oven (SpellCastingRequirements, focus 2257); the others want any Cooking Fire
local BAKED = {}
for _, id in ipairs({ 18240, 18242, 18244, 18245, 18246, 18247, 24801, 25659, 1250143, 1250144, 1250145, 1250146, 1250147, 1250148,
                      1250149, 1250152, 1250158, 1255241, 1294014 }) do BAKED[id] = true end
local INK = { 0.043, 0.063, 0.125 }
local BROWN = { 0.59, 0.32, 0.15 }

local function mix(a, b, t) return a + (b - a) * t end
local function clamp(v) return math.max(0, math.min(1, v)) end
local function smooth(v) v = clamp(v); return v * v * (3 - 2 * v) end
-- how much of the way to go in dt, the same at any frame rate; and up and down again, slow at both ends
local soft = FA.Waterline.Soft
local function hump(x) local v = math.sin(clamp(x) * math.pi); return v * v end

------------------------------------------------------------------------
-- what there is to cook, and cooking it
------------------------------------------------------------------------
--[[ api, all functions:
       db() session() gold(copper) say(text) update()
       cooked(chance, stock, book)     rows, raw total, cooked total (Fishing.lua's cookedValue) of a stock
                          { [name] = { link, n } } and the recipes in book (nil: yours)
       link(id)           an item's link
       chef()             Master Chef { rank, max, chance, known }
       speed()            the cooking gear's { speed, name, worn }, or nil
       count(id) itemName(id) ]]
function Campfire.Hob(api)
  local hob = {}
  local cast, castEnds, hold = nil, 0, 0                   -- the spell under way, the pause between two
  local placed, seen, told = {}, {}, {}                    -- "fire" and "oven": when placed here, when one was cooked at, the game says when one is near
  local refused = 0                                        -- the oven wouldn't go down: left alone until then
  local started, opened, mustOpen = 0, false, false
  local asked = -1                                         -- when the last cook was asked for: the game takes a moment to start it
  local tries, skip = {}, {}
  local run = {}                                           -- cooks of one dish in a row: { recipe, out, outN, had, made, extra, at }
  local chosen                                             -- the kind that was clicked
  local cache, cacheAt, cacheOf

  local before, eaten = {}, {}                             -- the bags when a cook began; what it used, until the bags say so too

  function hob.stale() cache = nil end

  local function idOf(link) return link and tonumber(tostring(link):match("item:(%d+)")) end
  local function mainOf(r)
    for _, g in ipairs(r.reagents) do if not SIDES[g.id] then return g.id, g.n end end
  end
  -- how many are in the bags; right after a cook the game still counts what went into it
  local function held(id)
    local n, e = api.count(id), eaten[id]
    if e and n == e.was and GetTime() - e.at < 1.5 then n = n - e.n end
    return math.max(0, n)
  end

  --[[ The kinds you have a recipe for, as cookedValue has them: the session's catch first (caught), then what else is in
       the bags, each best first. And: n, how many there are, cooked this session or in the bags; done, how many are cooked;
       left, how many are still in the bags; batches, how many cooks that makes; can, how many of those the other reagents are there for;
       mats, each of them with { id, name, have, want }; short, the one that runs out first.
       missing: the same for fish you have and no recipe for, learn being the recipe (Data/Recipes.lua). ]]
  function hob.rows()
    if cache and cacheOf == api.session() and GetTime() - cacheAt < 10 then return cache end
    local out = { list = {}, missing = {}, kinds = {} }
    local done, book = api.session().cooked or {}, api.db().cookbook
    local stock, name = {}, {}                             -- name: of an item id, as the session has it
    for kind, f in pairs(api.session().fish) do
      local id = idOf(f.link)
      local n = id and (done[kind] or 0) + held(id) or 0
      if id then name[id] = kind end
      if n > 0 then stock[kind] = { link = f.link, n = n, caught = true } end
    end
    for _, r in ipairs(book or {}) do
      local id, need = mainOf(r)
      if id and not name[id] and not NEVER[r.out] then
        local kind, n = api.itemName(id), held(id)
        if n >= need or done[kind] then name[id] = kind; stock[kind] = { link = api.link(id), n = n + (done[kind] or 0) } end
      end
    end
    local all, raw, cooked = api.cooked(api.chef().chance, stock)
    out.raw, out.cooked = raw, cooked
    local every = api.db().cookAll                         -- what is worth more raw is cooked too
    for _, r in ipairs(all) do
      if r.into then
        if every and not r.pays then r.pays = true; out.cooked = out.cooked + r.cooked - r.raw end
        r.caught, r.link = stock[r.name].caught or false, stock[r.name].link
        out.kinds[r.id] = r.name
        r.done = done[r.name] or 0
        r.left = r.n - r.done
        r.batches = math.floor(r.left / r.need)
        r.can, r.mats, r.oven = r.batches, {}, BAKED[r.recipe]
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
    local order = {}
    for i, r in ipairs(out.list) do order[r] = (r.caught and 0 or r.pays and 1000 or 2000) + i end
    table.sort(out.list, function(a, b) return order[a] < order[b] end)
    -- fish without a recipe of yours
    local lack, want, byRecipe = {}, {}, {}
    for _, r in ipairs(book and FA.FishRecipes or {}) do
      local id = r.reagents[1].id
      if not out.kinds[id] and held(id) > 0 then
        local kind = name[id] or api.itemName(id)
        lack[#lack + 1], byRecipe[r.recipe] = r, r
        want[kind] = { link = api.link(id), n = held(id), caught = stock[kind] and stock[kind].caught }
      end
    end
    if #lack > 0 then
      for _, r in ipairs((api.cooked(api.chef().chance, want, lack))) do
        if r.into then
          r.learn, r.link, r.caught = byRecipe[r.recipe], want[r.name].link, want[r.name].caught
          r.done, r.left, r.batches, r.can, r.mats = 0, r.n, 0, 0, {}
          out.missing[#out.missing + 1] = r
        end
      end
    end
    cache, cacheAt, cacheOf = out, GetTime(), api.session()
    return out
  end

  -- The skewers to show, so many at most: the catch, what else there is to cook, and last the fish without a recipe.
  function hob.lanes(most)
    local rows, out = hob.rows(), {}
    local lack = math.min(MISSING, #rows.missing)
    for i = 1, math.min(#rows.list, most - lack) do out[i] = rows.list[i] end
    for i = 1, lack do out[#out + 1] = rows.missing[i] end
    return out
  end

  -- Where a recipe is learned, for a tooltip: { { who, where }, ... }, what it costs, and how many more sell it. Your side's
  -- sellers only, the ones in the zone you are in first.
  function hob.source(r)
    if r.trainer then return { { "Cooking trainer", "" } }, r.trainer, 0 end
    if r.drop then return #r.drop > 0 and r.drop or { { "A recipe that drops", "" } }, nil, 0 end
    local side = UnitFactionGroup and UnitFactionGroup("player")
    side = side == "Alliance" and "A" or side == "Horde" and "H" or nil
    local zone = GetRealZoneText and GetRealZoneText() or ""
    local near, far, cost = {}, {}, nil
    for _, s in ipairs(r.sold or {}) do
      local who = FA.FishSellers[s[1]]
      if not (side and who[3] and who[3] ~= side) then
        cost = math.min(cost or s[2], s[2])
        local to = who[2] == zone and near or far
        to[#to + 1] = who
      end
    end
    for _, who in ipairs(far) do near[#near + 1] = who end
    local out = {}
    for i = 1, math.min(4, #near) do out[i] = near[i] end
    return out, cost, #near - #out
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
    for _, r in ipairs(hob.rows().list) do
      if r.pays and r.batches > 0 and hob.ovenless(r) then buy[#buy + 1] = { name = api.itemName(OVEN), n = 1 } break end
    end
    return buy
  end

  --[[ The vendor you are at: what is sold there for money, { [item id] = { at, per, price, stock } }, per being how many
       come at once for the price; nil away from one. ]]
  local shop
  function hob.vendor(open)
    shop = nil
    local info = C_MerchantFrame and C_MerchantFrame.GetItemInfo
    if not open or not GetMerchantNumItems or not GetMerchantItemID then return end
    shop = {}
    for i = 1, GetMerchantNumItems() or 0 do
      local id, price, per, stock, sold, other = GetMerchantItemID(i), nil, nil, nil, nil, nil
      if info then
        local d = info(i)
        if d then price, per, stock, sold, other = d.price, d.stackCount, d.numAvailable, d.isPurchasable, d.hasExtendedCost or d.currencyID end
      elseif GetMerchantItemInfo then
        local _, _, p, s, a, can, _, ext, cur = GetMerchantItemInfo(i)
        price, per, stock, sold, other = p, s, a, can, ext or cur
      end
      if id and price and sold ~= false and not other then shop[id] = { at = i, per = math.max(1, per or 1), price = price, stock = stock or -1 } end
    end
  end
  -- what is in the bags, with what was just bought and isn't there yet
  local coming = {}
  local function owned(id)
    local n, c = api.count(id), coming[id]
    if not c then return n end
    if n >= c.was + c.n or GetTime() - c.at > 3 then coming[id] = nil; return n end
    return c.was + c.n
  end
  --[[ What a click buys here, for each kind { row, items = { { id, name, n, cost, at } }, cost }, and the topmost that pays.
       A line takes what it needs of a spice before the lines under it. Whole bundles, what the vendor has, what you can pay. ]]
  function hob.buys()
    local by, first, pool = {}, nil, {}
    if not shop or not api.db().cookbook then return by end
    for _, r in ipairs(hob.rows().list) do
      local buy, purse = { row = r, items = {}, cost = 0 }, GetMoney and GetMoney() or 0
      for _, m in ipairs(r.mats) do
        pool[m.id] = pool[m.id] or owned(m.id)
        local s, need = shop[m.id], m.want - pool[m.id]
        if s and need > 0 then
          local times = math.ceil(need / s.per)
          if s.stock >= 0 then times = math.min(times, s.stock) end
          if s.price > 0 then times = math.min(times, math.floor((purse - buy.cost) / s.price)) end
          if times > 0 then
            buy.items[#buy.items + 1] = { id = m.id, name = m.name, n = times * s.per, cost = times * s.price, at = s.at, per = s.per }
            buy.cost = buy.cost + times * s.price
          end
        end
        if r.pays then pool[m.id] = math.max(0, pool[m.id] - m.want) end
      end
      if #buy.items > 0 then
        by[r.name] = buy
        if r.pays then first = first or buy end
      end
    end
    return by, first
  end
  local function purchase(buy)
    for _, it in ipairs(buy.items) do
      if GetMerchantItemID(it.at) == it.id then
        local most = GetMerchantItemMaxStack and GetMerchantItemMaxStack(it.at) or it.per
        most = math.max(it.per, math.floor(most / it.per) * it.per)
        local was, left = owned(it.id), it.n
        coming[it.id] = { was = was, n = it.n, at = GetTime() }
        while left > 0 do
          local n = math.min(left, most)
          BuyMerchantItem(it.at, n)
          left = left - n
        end
      end
    end
    C_Timer.After(3.1, function() api.update() end)        -- what didn't come is there to be bought again
  end

  -- cooks and seconds left, of what pays; and how much of it is still raw (0 to 1)
  function hob.left()
    local cooks, sec, raw, all = 0, 0, 0, 0
    local gear = api.speed()
    local times = api.db().cookTimes or {}
    for _, r in ipairs(hob.rows().list) do
      if r.pays then
        cooks = cooks + r.batches
        sec = sec + r.batches * (times[r.recipe] and times[r.recipe].base or 3) * (1 - (gear and gear.worn and gear.speed or 0))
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

  -- What the game says of a fire or an oven near you, by what a recipe that wants one is missing: true, false or nil.
  local function asks(kind)
    local T = C_TradeSkillUI
    if not T then return nil end
    if kind == "fire" and T.IsNearProfessionSpellFocus then
      local ok, near = pcall(T.IsNearProfessionSpellFocus, Enum and Enum.Profession and Enum.Profession.Cooking or 5)
      if ok and near == true then return true end
    end
    if T.GetRecipeRequirements then
      for _, r in ipairs(api.db().cookbook or {}) do
        if r.recipe ~= FIRE and (BAKED[r.recipe] or false) == (kind == "oven") and r.out ~= OVEN then
          local ok, needs = pcall(T.GetRecipeRequirements, r.recipe)
          if ok and type(needs) == "table" and #needs > 0 then
            for _, n in ipairs(needs) do if not n.met then return false end end
            return true
          end
        end
      end
    end
    return nil
  end
  local word = { fire = {}, oven = {} }                    -- its last answers: asked three times a second at most
  local function says(kind)
    local w, now = word[kind], GetTime()
    if not w.at or now - w.at > 0.3 then w.at, w.v = now, asks(kind) end
    return w.v
  end
  --[[ Is one near? The game's word when it has one; else one placed here in the last quarter of an hour, or cooked at a
       moment ago. Its no counts against those only once it has been heard to say yes. ]]
  local function near(kind)
    local now = GetTime()
    local v = says(kind)
    if v then told[kind] = true; return true end
    if told[kind] then
      if placed[kind] and now - placed[kind] > 3 then placed[kind] = nil end
      if seen[kind] and now - seen[kind] > 3 then seen[kind] = nil end
    end
    return placed[kind] ~= nil and now - placed[kind] < LASTS or seen[kind] ~= nil and now - seen[kind] < 60
  end
  function hob.oven() return near("oven") end
  function hob.fire() return near("fire") or near("oven") end

  local function ready(item)
    if api.count(item) == 0 then return false end
    local get = C_Item and C_Item.GetItemCooldown or C_Container and C_Container.GetItemCooldown or GetItemCooldown
    if not get then return true end
    local ok, start, length = pcall(get, item)
    return not (ok and tonumber(start) and tonumber(length)) or start == 0 or length < 2
  end
  -- a dish that wants an oven, with none near and none to place
  function hob.ovenless(r)
    return r.oven and not near("oven") and not (ready(OVEN) and GetTime() >= refused) or false
  end

  local function knows(recipe)
    for _, r in ipairs(api.db().cookbook or {}) do if r.recipe == recipe then return true end end
  end

  --[[ What the next press does: "cooking" (nothing: it is under way), "open" the Cooking window, "kit" (make one), "light"
       the fire, "wait" for a kit's cooldown, place the "oven", "cook", "short" of something, "buy" it here; "done", or nil with
       nothing to cook. With it the row it is about, for "light" and "oven" the item to use, for "buy" what is bought. Only what pays is cooked, unless you
       click a kind yourself; want: the kind it would be about if you did. ]]
  function hob.next(want)
    if hob.cooking() then return "cooking" end
    if not api.db().cookbook then return "open" end
    local by, first = hob.buys()
    local buy = first
    if want then buy = by[want] end
    if buy then return "buy", buy.row, buy end
    local list = hob.rows().list
    local pick, short, some
    for _, r in ipairs(list) do
      if r.name == chosen and (r.can == 0 or skip[r.recipe]) then chosen = nil end
    end
    want = want or chosen
    for _, r in ipairs(list) do
      if r.done > 0 then some = true end
      local without = hob.ovenless(r)
      if r.can > 0 and not skip[r.recipe] and (r.name == want or r.pays and not pick and not want and not without) then pick = r end
      if r.pays and r.batches > 0 and (r.can == 0 or without) then short = short or r end
    end
    if not pick then
      if short then return "short", short end
      return some and "done" or nil
    end
    if mustOpen and not opened then return "open", pick end
    if pick.oven and (near("oven") or hob.ovenless(pick)) then return "cook", pick end      -- without one the game says so
    if not hob.fire() and not (IsResting and IsResting()) then
      local cooling
      for _, k in ipairs(KITS) do
        if ready(k[1]) then return "light", pick, k[1] end
        cooling = cooling or api.count(k[1]) > 0
      end
      if cooling then return "wait", pick end
      if knows(FIRE) and not skip[FIRE] and api.count(WOOD) > 0 and api.count(FLINT) > 0 then return "kit", pick end
    elseif pick.oven then return "oven", pick, OVEN end
    return "cook", pick
  end
  -- what a secure button has to say to use the item the next press is for, or nil
  -- The macro a secure button's click runs for the next step, and the step: a kit or the oven used, or, in a form
  -- the game won't cook in (a druid's shapes, a shaman's Ghost Wolf), the form left before the cooking.
  function hob.macro(want)
    local what, _, item = hob.next(want)
    if what == "cook" and FA.Shifted and FA.Shifted() then return FA.UNFORM, what end
    return (what == "light" or what == "oven") and "/use item:" .. item or nil, what
  end
  function hob.choose(name) chosen = name end
  -- The session's catch, or a kind you clicked: the window stays up for those by itself, not for all the bags hold.
  function hob.wanted(row) return row ~= nil and (row.caught or row.name == chosen) end
  -- A recipe learned: yours from now on, without opening the Cooking window for it.
  function hob.learned(recipe)
    local book = api.db().cookbook
    if not book or knows(recipe) then return end
    for _, r in ipairs(FA.FishRecipes or {}) do
      if r.recipe == recipe then book[#book + 1] = { recipe = recipe, name = r.name, out = r.out, outN = r.outN, reagents = r.reagents } end
    end
    hob.stale()
  end
  -- The oven was used: if it doesn't start going down, twice, the dishes that want it are left for now.
  function hob.placing()
    local at = GetTime()
    if hob.next() ~= "oven" then return end
    C_Timer.After(1.2, function()
      if started >= at then return end
      tries.oven = (tries.oven or 0) + 1
      if tries.oven >= 2 then
        tries.oven, refused = nil, GetTime() + 120
        api.say("the oven wouldn't go down here. It needs a campfire beside it, and room.")
      end
      api.update()
    end)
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
        placed, seen = {}, {}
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
          local buy = hob.buys()[name]
          if buy then purchase(buy); api.update() return end
          if r.can == 0 then api.say(("%s needs %s x%d, and you have %d."):format(r.into, r.short.name, r.short.want, r.short.have)) return end
          chosen, skip[r.recipe] = name, nil
        end
      end
    end
    local what, row, item = hob.next(name)
    if what == "open" then
      local T = C_TradeSkillUI
      if T and T.OpenTradeSkill then pcall(T.OpenTradeSkill, COOKING) end
    elseif what == "buy" then purchase(item)
    elseif what == "kit" then craft(FIRE, 1)
    elseif what == "cook" then craft(row.recipe, row.can) end
    api.update()
  end

  -- the Cooking window opened or closed
  function hob.window(open)
    opened = open
    if open then tries, skip = {}, {} end
    hob.stale()
  end

  -- A spell that lights a fire or places the oven
  function hob.places(spell)
    if spell == OVEN_SPELL then return "oven" end
    for _, k in ipairs(KITS) do if spell == k[2] then return "fire" end end
  end
  -- A recipe's cast, or one of those, began; or ended: whole or not.
  function hob.began(recipe, from, to)
    cast, started = recipe, GetTime()
    castEnds = started + ((tonumber(from) and tonumber(to)) and (to - from) / 1000 or 3)
    tries[recipe] = nil
    if not opened then mustOpen = false end
    if recipe == FIRE or hob.places(recipe) then return end
    seen[BAKED[recipe] and "oven" or "fire"] = started
    before = {}
    for _, r in ipairs(api.db().cookbook or {}) do
      if r.recipe == recipe then for _, g in ipairs(r.reagents) do before[g.id] = api.count(g.id) end end
    end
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
    local thing = hob.places(recipe)
    if thing then placed[thing], tries.oven = GetTime(), nil; hob.stale(); return end
    if recipe == FIRE then hob.stale(); return end
    seen[BAKED[recipe] and "oven" or "fire"] = GetTime()
    hold = GetTime() + 0.8                                 -- the next of the row follows at once
    local s = api.session()
    s.cooked = s.cooked or {}
    s.cooks = (s.cooks or 0) + 1
    local kinds = hob.rows().kinds
    for _, r in ipairs(api.db().cookbook or {}) do
      if r.recipe == recipe then
        for _, g in ipairs(r.reagents) do
          local name = kinds[g.id]
          if name then s.cooked[name] = (s.cooked[name] or 0) + g.n end
          if before[g.id] then eaten[g.id] = { was = before[g.id], n = g.n, at = GetTime() } end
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
  make = { 10, 7, 5, 12, 5, -6 },         -- the same, putting a kit or the oven together
  cook = { 13, 17, 2, 1.5, -4, 4.5 },
  extra = { 13, 21, -2, 0.5, -4, 4.5 },
  done = { 6, 15, -3, 9.4, 7, 11 },       -- sat again, eating one
}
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
  for _, h in ipairs({ rimHead, head }) do h:SetSize(9.8 * k, 9.8 * k); FA.Waterline.Free(h) end
  head:SetVertexColor(INK[1], INK[2], INK[3])
  local dress = FA.Waterline.Dress(f, tex, k)
  local rim = { 1, 0.6, 0.35, 0.4 }
  -- Cookie's Stirring Rod, from the hand to its tip, its knob past the hand
  local rod = tex("rod", "BORDER", 3)
  rod:SetVertexColor(0.93, 0.73, 0.36); rod:Hide(); FA.Waterline.Free(rod)
  local glide, turn = FA.Waterline.Glide()
  local swing = FA.Waterline.Swing()
  local function holdRod(x, y, tipX, tipY)
    local ax, ay = at(x, y)
    local bx, by = at(tipX, tipY)
    local dx, dy = ax - bx, ay - by                       -- from the tip to the hand
    local far = math.max(0.1, math.sqrt(dx * dx + dy * dy))
    local long = math.max(far + 5 * k, 17 * k)
    rod:SetSize(long, long / 4); rod:ClearAllPoints()
    rod:SetPoint("CENTER", f, "TOPLEFT", bx + dx / far * long / 2, -(by + dy / far * long / 2))
    if rod.SetRotation then rod:SetRotation(math.atan2(-dy, dx)) end
  end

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
        FA.Waterline.Free(p.line, p.dot)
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
    local hasRod = FA.Waterline.rod() and true or false
    local doing = stage .. (hasRod and "+" or "") .. (a.oven and "o" or "")
    turn(doing ~= a.doing, dt)
    a.doing = doing
    if stage ~= stage0 then stage0, since0 = stage, t end
    local at0 = t - since0
    local to, rate = POSES[shout and stage == "cook" and "extra" or stage], soft(dt, 7)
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
      hy = hy + hump((q - 0.2) / 0.16) * 5 + (a.oven and 0 or math.sin(t * 7) * 0.35)
      hx = hx + math.sin(t * 3.5) * (a.oven and 0.2 or 0.6)
    end
    hx, hy = reach(shX, shY, hx, hy + breath * 0.5, ARM)

    local nx, ny = hx - 3, hy - 1.5                       -- the near hand, with the far one on the pan
    local strike = stage == "light" and q < 0.5 and math.abs(math.sin(at0 * 12)) or nil
    if strike then nx, ny = hx - 2.5 - strike * 3.5, hy + 1 + strike * 3.5
    elseif stage == "make" then nx, ny = hx - 3 + math.sin(at0 * 5) * 1.5, hy + 1 + math.abs(math.sin(at0 * 10)) * 3
    elseif stage == "light" then nx, ny = hx - 1 + math.sin(t * 9) * 0.8, hy + 2
    elseif calm then
      nx, ny = 2, shY - 9
      if does == "warm" then nx, ny = mix(nx, shX + 11, e), mix(ny, shY - 2 + math.sin(t * 5) * 0.5, e)
      elseif does == "scratch" then
        nx, ny = mix(nx, neckX + headX - 3.4 + math.sin(since * 15) * 0.8, e), mix(ny, neckY + 6.5 + math.sin(since * 15) * 0.7, e)
      end
      if stage == "done" then                             -- the far hand brings it to the mouth, then it is chewed
        local round = (math.max(0, at0 - 0.8) % 3) / 3
        local bite = smooth(math.min(round / 0.15, (0.5 - round) / 0.15))
        hx, hy = mix(hx, neckX + headX + 5, bite), mix(hy, neckY + 1.5, bite)
        hx, hy = reach(shX, shY, hx, hy, ARM)
        headY = headY - 0.5 * bite + math.sin(at0 * 15) * 0.4 * clamp((round - 0.45) * 12) * clamp((1 - round) * 12)
      end
    end
    if shout then
      local up = smooth(shout * 5) * smooth((1.5 - shout) * 5)
      nx, ny = mix(nx, shX - 4, up), mix(ny, shY + 13 + math.sin(t * 14) * 0.8, up)
    end
    -- with the rod he holds the pan in one hand and stirs with the other, out of the way of the toss
    local stirs, stirX, stirY = hasRod and stage == "cook", 0, 0
    if stirs then
      local up = shout and smooth(shout * 5) * smooth((1.5 - shout) * 5) or 0
      local away = hump((q - 0.18) / 0.44)
      stirX = (o.x - o.fire) / k - 2 + math.sin(t * 6) * 3 - 6 * away
      stirY = hy + 2 + math.cos(t * 6) * 0.6 + 7 * away
      nx, ny = mix(hx - 2 + math.sin(t * 6) * 1.2, nx, up), mix(hy + 7, ny, up)
      stirX, stirY = mix(stirX, nx + 9, up), mix(stirY, ny + 16, up)
    end
    hx, hy = reach(shX, shY, glide(1, hx), glide(2, hy), ARM)
    nx, ny = reach(shX, shY, glide(3, nx), glide(4, ny), ARM)
    headY = glide(5, headY)

    n = 0
    local thick = math.max(1.3, 2.5 * k)
    for i = 5, 6 do
      local kx, ky = joint(hipX, hipY, pose[i], 0.6, LEG, 1)
      kx, ky = swing(i - 2, kx - hipX, ky - hipY, dt)
      kx, ky = hipX + kx, hipY + ky
      limb(hipX, hipY, kx, ky, thick); limb(kx, ky, pose[i], 0.6, thick)
      dress.foot(i - 4, at(pose[i], 0.6))
    end
    limb(hipX, hipY, neckX, neckY, thick)
    for i = 1, 2 do
      local x, y = i == 1 and hx or nx, i == 1 and hy or ny
      local ex, ey = joint(shX, shY, x, y, ARM, x >= shX and -1 or 1)
      ex, ey = swing(i, ex - shX, ey - shY, dt)
      ex, ey = shX + ex, shY + ey
      limb(shX, shY, ex, ey, thick); limb(ex, ey, x, y, thick)
    end
    local hdX, hdY = at(neckX + lean * 0.15 + 0.6 + headX, neckY + 5 + headY + breath * 0.2)
    head:ClearAllPoints(); head:SetPoint("CENTER", f, "TOPLEFT", hdX, -hdY)
    dress.head(hdX, hdY, lean)
    rimHead:ClearAllPoints(); rimHead:SetPoint("CENTER", f, "TOPLEFT", hdX - rimX, -(hdY - rimY)); rimHead:SetVertexColor(unpack(rim))

    -- what the far hand holds: the stick in the fire, the one with his supper on, or the pan's handle
    local tipX, tipY = (o.x - o.fire) / k - 3, 5
    if stage == "done" then tipX, tipY = hx + 6, hy + 6
    elseif stage == "cook" then tipX, tipY = (o.x - o.fire) / k - 7, hy end
    tipX, tipY = glide(6, tipX), glide(7, tipY)
    local stick = limb(hx, hy, tipX, tipY, math.max(1, 1.5 * k), true)
    if stick[1].line then stick[1].line:SetShown(stage ~= "light" and stage ~= "make" and not (a.oven and stage == "idle") and not (hasRod and stage ~= "cook")) end
    rod:SetShown(hasRod and stage ~= "light" and stage ~= "make")
    local rx, ry, ex, ey = hx, hy, tipX, tipY
    if stirs then rx, ry, ex, ey = nx, ny, stirX, stirY
    elseif a.oven and stage == "idle" then ex, ey = hx + 8, hy + 15 end          -- no fire to poke: just held
    holdRod(glide(8, rx), glide(9, ry), glide(10, ex), glide(11, ey))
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
  local hx = fx                           -- where the fire is: in front of him, or further along with the oven there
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
  band("plank", "BACKGROUND", -6, g - 17 * k, g + 7):SetVertexColor(0.15, 0.21, 0.35)      -- the water, far off
  s.stars = {}
  for i, p in ipairs(o.stars) do
    s.stars[i] = tex("star", "BACKGROUND", -5)
    s.stars[i]:SetPoint("CENTER", f, "TOPLEFT", p[1], -p[2])
  end
  local glow = tex("glow", "BACKGROUND", -4)
  glow:SetSize(200 * k, 200 * k); glow:SetVertexColor(1, 0.6, 0.28)
  -- the beach: it begins behind him, so that he and the fire stand on it; under its uneven edge it is solid all the way
  local sand = tex("wave", "BORDER", -8, true)
  sand:SetPoint("TOPLEFT", 0, -(g - 13 * k)); sand:SetSize(w, 16 * k); sand:SetTexCoord(0.2, 0.2 + w / 512, 0, 1); sand:SetVertexColor(0.36, 0.23, 0.22)
  band("plank", "BORDER", -8, g - 5 * k, g + 7):SetVertexColor(0.36, 0.23, 0.22)
  band("embers", "BORDER", -7, g + 5)
  -- the log, and the wood
  local log = tex("plank", "BORDER", -5)
  log:SetPoint("TOPLEFT", o.x - 4 * k, -(g - 7 * k)); log:SetSize(17 * k, 7 * k); log:SetVertexColor(0.10, 0.07, 0.09)
  for _, x in ipairs({ -4, 13 }) do
    local e = tex("disc", "BORDER", -5)
    e:SetSize(7.4 * k, 7.4 * k); e:SetPoint("CENTER", f, "TOPLEFT", o.x + x * k, -(g - 3.5 * k)); e:SetVertexColor(0.10, 0.07, 0.09)
  end
  local wood = {}
  if f.CreateLine then
    for i = 1, 2 do
      wood[i] = f:CreateLine(nil, "BORDER", nil, -4)
      wood[i]:SetTexture(TEX .. "limb"); wood[i]:SetVertexColor(0.14, 0.08, 0.10); wood[i]:SetThickness(4 * k)
    end
  end
  -- the oven: an iron box on legs with the fire behind its bars, and a short pipe that smokes
  local oven = {}
  local function box(sub, x, y, wide, high, r, gr, b)
    local t = tex("plank", "BORDER", sub)
    t:SetPoint("TOPLEFT", fx + x * k, -(g - y * k)); t:SetSize(math.max(0.7, wide * k), math.max(0.7, high * k)); t:SetVertexColor(r, gr, b); t:Hide()
    oven[#oven + 1] = t
    return t
  end
  box(-4, -14, 33, 5, 19, 0.10, 0.10, 0.13)
  box(-3, -15, 34.5, 7, 2, 0.19, 0.19, 0.23); box(-3, -14.6, 23, 6.2, 1.6, 0.19, 0.19, 0.23)
  box(-2, -18, 14.8, 36, 2, 0.27, 0.27, 0.32)
  box(-3, -15.5, 13, 31, 10.5, 0.15, 0.15, 0.19)
  box(-3, -14, 3, 2.5, 3, 0.10, 0.10, 0.13); box(-3, 11.5, 3, 2.5, 3, 0.10, 0.10, 0.13)
  local mouth = box(-1, -9, 11.2, 18, 7, 0.30, 0.09, 0.05)
  for i = 0, 5 do box(7, -9.4 + i * 3.6, 11.6, 0.8, 7.8, 0.10, 0.10, 0.13) end
  box(7, -9.4, 11.8, 18.8, 0.9, 0.10, 0.10, 0.13)
  local coals, smoke = {}, {}
  for i = 1, 3 do smoke[i] = tex("disc", "BACKGROUND", -3); smoke[i]:SetVertexColor(0.55, 0.55, 0.62); smoke[i]:Hide() end
  local flames = {}
  for i, c in ipairs({ { 1, 0.89, 0.35, 0.16 }, { 0.7, 0.97, 0.60, 0.24 }, { 0.42, 1, 0.88, 0.54 } }) do
    local t = tex("flame", "BORDER", 2 + i)
    t:SetVertexColor(c[2], c[3], c[4])
    flames[i] = { tex = t, m = c[1] }
    coals[i] = tex("flame", "BORDER", 2 + i); coals[i]:SetVertexColor(c[2], c[3], c[4]); coals[i]:Hide()
  end
  local pan = tex("pan", "BORDER", 6); pan:SetSize(20 * k, 5 * k); pan:SetVertexColor(INK[1], INK[2], INK[3]); pan:Hide()
  local flash = tex("star", "BORDER", 7); flash:SetSize(11 * k, 11 * k); flash:SetVertexColor(1, 0.91, 0.62); flash:Hide()
  local sparks = {}
  for i = 1, SPARKS do
    local t = tex("disc", "BORDER", 7)
    t:SetSize(math.max(1.2, 1.8 * k), math.max(1.2, 1.8 * k)); t:SetVertexColor(1, 0.77, 0.42); t:Hide()
    sparks[i] = { tex = t, life = 0 }
  end

  for i = 1, 3 do FA.Waterline.Free(flames[i].tex, coals[i], smoke[i]) end
  for i = 1, SPARKS do FA.Waterline.Free(sparks[i].tex) end
  FA.Waterline.Free(pan, flash)
  local served = 0                                         -- what he eats, coming onto the stick
  local panA = 0                                           -- the pan comes and goes in a moment

  -- a piece of food: its shape, browner as it is done, and the marks of the grill on it
  local function piece(layer, sub)
    local p = { tex = tex("fish", layer, sub), sear = tex("sear", layer, sub + 1) }
    function p.hide() p.tex:Hide(); p.sear:Hide() end
    function p.free() p.moves = true; FA.Waterline.Free(p.tex, p.sear) end
    function p.place(look, x, y, size, done, turn, alpha)
      if p.shape ~= look[1] then p.shape = look[1]; p.tex:SetTexture(TEX .. look[1]); if p.moves then p.free() end end
      local c, round = look[2], FA.Waterline.Round(look[1])
      p.tex:SetVertexColor(mix(c[1], BROWN[1], done), mix(c[2], BROWN[2], done), mix(c[3], BROWN[3], done))
      for i = 1, 2 do
        local t = i == 1 and p.tex or p.sear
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
  for _, p in ipairs({ tossed, flying[1], flying[2] }) do p.free() end
  for i = 1, 6 do FA.Waterline.Free(burst[i]) end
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

  -- with the oven out the fire is further along, and he cooks on the oven
  function s.oven(v)
    v = v and true or false
    if s.man.oven == v then return end
    s.man.oven, s.tall = v, nil
    hx = v and fx - o.away or fx
    for _, t in ipairs(oven) do t:SetShown(v) end
    for i = 1, 3 do coals[i]:SetShown(v); smoke[i]:SetShown(v) end
    glow:ClearAllPoints(); glow:SetPoint("CENTER", f, "TOPLEFT", hx + (v and 8 * k or 0), -(g - 8 * k))
    for i, l in ipairs(wood) do
      local d = i == 1 and 1 or -1
      l:SetStartPoint("TOPLEFT", f, hx - 9 * k * d, -g); l:SetEndPoint("TOPLEFT", f, hx + 7 * k * d, -(g - 4 * k))
    end
  end

  -- want: how high the fire burns; look: what is in the pan; shout: seconds since an extra dish, or nil
  function s.move(t, dt, stage, q, want, look, shout)
    s.fire = s.fire + (want - s.fire) * soft(dt, 2.5)
    local fire = s.fire
    for i, st in ipairs(s.stars) do if st.on then st:SetAlpha(0.8 + 0.2 * math.sin(t * 2 + i * 2)) end end
    glow:SetAlpha(0.62 * fire * (0.92 + 0.08 * math.sin(t * 13)))
    s.man.move(t, dt, stage, q, fire, shout)
    local px, py = fx, s.man.handY - 0.5 * k
    panA = panA + ((stage == "cook" and 1 or 0) - panA) * soft(dt, 14)
    if panA < 0.02 and stage ~= "cook" then panA = 0 end
    -- the flames: under the pan while there is one, and up again when it is gone
    local tall, frying = (6 + 29 * fire) * k, stage == "cook"
    local over = frying and not s.man.oven
    if over then
      tall = math.max(4 * k, g - py - 4.5 * k) * (0.6 + 0.32 * fire)
    end
    s.tall = s.tall and s.tall + (tall - s.tall) * soft(dt, over and 20 or 5) or tall
    local high = over and mix(s.tall, math.min(s.tall, tall), clamp(panA * 1.6)) or s.tall      -- not through the pan, as it comes
    for i, fl in ipairs(flames) do
      fl.tex:SetSize((9 + 13 * fire) * k * fl.m * (1 + 0.06 * math.sin(t * 8 + i)), high * fl.m * (1 + 0.08 * math.sin(t * 12 + i * 1.7)))
      fl.tex:ClearAllPoints(); fl.tex:SetPoint("BOTTOM", f, "TOPLEFT", hx + math.sin(t * 9 + i * 2) * 0.8 * k, -(g - 1.5 * k))
      if fl.tex.SetRotation then fl.tex:SetRotation(math.sin(t * 5 + i * 1.3) * 0.07) end
    end
    if s.man.oven then
      mouth:SetVertexColor(0.16 + 0.5 * fire, 0.05 + 0.17 * fire, 0.05)
      for i, c in ipairs(coals) do
        local m = flames[i].m
        c:SetSize((8 + 6 * fire) * k * m * (1 + 0.06 * math.sin(t * 7 + i)), (2.6 + 3.4 * fire) * k * m * (1 + 0.08 * math.sin(t * 11 + i * 1.7)))
        c:ClearAllPoints(); c:SetPoint("BOTTOM", f, "TOPLEFT", fx + math.sin(t * 8 + i * 2) * 0.6 * k, -(g - 4.4 * k))
      end
      for i, p in ipairs(smoke) do
        local m = (t * 0.22 + i / 3) % 1
        p:SetSize((4 + 9 * m) * k, (4 + 9 * m) * k)
        p:SetAlpha(0.26 * math.min(1, m * 6) * (1 - m))
        p:ClearAllPoints(); p:SetPoint("CENTER", f, "TOPLEFT", fx - (11.5 + m * 7 + math.sin(t + i * 2)) * k, -(g - (36 + m * 24) * k))
      end
    end
    for _, p in ipairs(sparks) do
      if p.life <= 0 and math.random() < dt * fire * 1.6 then
        p.life, p.x, p.y, p.vx, p.vy = 1, (math.random() - 0.5) * 9, 6, (math.random() - 0.5) * 8, 18 + math.random() * 22
        if over then p.x = (p.x < 0 and -1 or 1) * (11 + math.random() * 2); p.vx = p.x * 0.5 end      -- past the pan's sides
      end
      if over and p.life > 0 and math.abs(p.x) < 11 then p.life = 0 end
      p.tex:SetShown(p.life > 0)
      if p.life > 0 then
        p.life = p.life - dt * 0.9
        p.x, p.y = p.x + (p.vx + math.sin(t * 5 + p.vy) * 7) * dt, p.y + p.vy * dt
        p.tex:SetAlpha(clamp(p.life))
        p.tex:ClearAllPoints(); p.tex:SetPoint("CENTER", f, "TOPLEFT", hx + p.x * k, -(g - p.y * k))
      end
    end
    pan:SetShown(panA > 0); pan:SetAlpha(panA)
    pan:ClearAllPoints(); pan:SetPoint("CENTER", f, "TOPLEFT", px, -py)
    flash:SetShown(s.man.spark and true or false)
    flash:ClearAllPoints(); flash:SetPoint("CENTER", f, "TOPLEFT", s.man.handX - 2 * k, -(s.man.handY - k))
    served = stage == "done" and served + (1 - served) * soft(dt, 8) or 0
    if stage == "cook" and look then
      local up = clamp((q - 0.25) / 0.3)
      tossed.place(look, px, py - 3 * k - math.sin(up * math.pi) * 21 * k, 24 * k, clamp((q - 0.1) / 0.7), up * math.pi * 2, math.min(clamp(q * 12), clamp((1 - q) * 14)))
    elseif stage == "done" and look then tossed.place(look, s.man.tipX, s.man.tipY, 15 * k, 1, 0.8, served)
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
-- an icon that is there to be clicked: a gold frame and a glow when it would do something
------------------------------------------------------------------------
local function badge(f, size, glow)
  local b = {}
  b.glow = f:CreateTexture(nil, "ARTWORK", nil, 5)
  b.glow:SetTexture(TEX .. "glow"); b.glow:SetVertexColor(1, 0.72, 0.25); b.glow:SetSize(size * glow, size * glow)
  b.edge = f:CreateTexture(nil, "OVERLAY", nil, 1); b.edge:SetSize(size + 4, size + 4)
  b.back = f:CreateTexture(nil, "OVERLAY", nil, 2); b.back:SetSize(size + 1, size + 1); b.back:SetColorTexture(0.08, 0.05, 0.06, 1)
  b.icon = f:CreateTexture(nil, "OVERLAY", nil, 3); b.icon:SetSize(size, size); b.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  b.glow:SetPoint("CENTER", b.icon); b.edge:SetPoint("CENTER", b.icon); b.back:SetPoint("CENTER", b.icon)
  -- icon: nil for none; on: a click does something; hover: the mouse is on it
  function b.set(icon, on, hover, dim)
    b.on = icon and on or false
    b.icon:SetShown(icon ~= nil); b.back:SetShown(icon ~= nil); b.edge:SetShown(b.on); b.glow:SetShown(b.on)
    if icon then b.icon:SetTexture(icon); b.icon:SetAlpha(dim or 1) end
    if hover then b.edge:SetColorTexture(1, 0.95, 0.78, 1) else b.edge:SetColorTexture(0.95, 0.68, 0.24, 1) end
  end
  function b.pulse(t, m) if b.on then b.glow:SetAlpha((0.55 + 0.35 * math.sin(t * 3.6)) * m) end end
  function b.fade(a) for _, k in ipairs({ "icon", "back", "edge", "glow" }) do b[k]:SetAlpha(a) end end
  b.set(nil)
  return b
end

------------------------------------------------------------------------
-- the window
------------------------------------------------------------------------
--[[ api, besides what Hob takes: water (the Waterline window: its menu, dragging and tips), looks(fish), pole() whether
     one is on, keyed() whether the fishing key cooks now, secure(name) makes a secure button. ]]
function Campfire.New(api)
  local camp, hob = {}, Campfire.Hob(api)
  camp.hob = hob
  local water, label = api.water, FA.Waterline.Label
  local time_, shoutAt, shoutLook, workAt = 0, nil, nil, nil
  local SAY = { open = "Open Cooking", kit = "Make a campfire kit", light = "Light a fire", oven = "Place the oven", cook = "Cook" }

  local win = CreateFrame("Frame", "ForeverArmouryFishingCampfire", UIParent)
  win:SetSize(W, H); win:Hide()
  water.movable(win, "campPos")
  camp.frame = win
  local shore = scene(win, W, { mask = TEX .. "mask_box", ground = GROUND, x = 282, fire = 246, k = 1,
                                stars = { { 126, 13 }, { 150, 24 }, { 174, 11 }, { 200, 21 }, { 224, 12 } }, away = 40 })
  local big, gain, clock = label(win, 25, true), label(win, 15), label(win, 15)
  big:SetPoint("TOPLEFT", 13, -8); gain:SetPoint("TOPLEFT", 13, -36); clock:SetPoint("TOPLEFT", 13, -54)
  local nextText = label(win, 15, true, "CENTER"); nextText:SetPoint("BOTTOM", win, "TOPLEFT", 160, -(GROUND - 5))
  local go, goOver = badge(win, 24, 3), false            -- what a click on the scene does next, as an icon
  go.icon:SetPoint("CENTER", win, "TOPLEFT", 160, -45)
  camp.go = go
  -- the icon of the next step: the dish, the kit, the oven
  local function stepIcon(what, row, item)
    if what == "cook" then return api.itemIcon(row.out) end
    if what == "light" or what == "oven" then return api.itemIcon(item) end
    if what == "buy" then return api.itemIcon(item.items[1].id) end
    if what == "kit" then return api.itemIcon(KITS[1][1]) end
    if what == "open" then return COOKING_ICON end
  end
  local empty = label(win, 15, false, "CENTER"); empty:SetPoint("TOP", win, "TOPLEFT", W / 2, -(GROUND + 52)); empty:SetTextColor(0.93, 0.86, 0.82)

  --[[ Where the mouse is, while a click there would use a kit or the oven, the game's secure button lies over the window
       and takes the click. It is laid on the screen, not tied to the window, so that a fight doesn't lock the window. ]]
  local cover = api.secure("ForeverArmouryFishingKitClick")
  cover:RegisterForClicks("AnyUp"); cover:RegisterForDrag("LeftButton")
  cover:SetAttribute("useOnKeyDown", false); cover:SetAttribute("type1", "macro")
  cover:SetFrameStrata("MEDIUM"); cover:Hide()
  camp.cover = cover
  local over, dragging                                   -- the part of the window the mouse is on: { part, name }
  local covered                                          -- the step the cover's click is for: "cook" after leaving a form
  local function lay()
    if InCombatLockdown() or dragging then return end
    local name = over and over.name and over.name()
    local macro
    covered = nil
    if over and over.part:IsShown() and not (over.name and not name) then macro, covered = hob.macro(name) end
    if not macro then cover:Hide() return end
    local p = over.part
    cover:SetAttribute("macrotext1", macro)
    -- above the window's parts, under its X and whatever lies in front of the window
    cover:SetFrameLevel(p.home:GetFrameLevel() + 20)
    cover:ClearAllPoints(); cover:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", p:GetLeft() or 0, p:GetBottom() or 0)
    cover:SetSize(p:GetWidth() or W, p:GetHeight() or 22)
    cover:Show()
  end
  win.restacked = lay
  camp.size = FA.Waterline.Size(win, 0.28, api.campResize)
  camp.close = FA.Waterline.Close(win, 0.28, api.closeCamp)
  function camp.uncover() over, dragging = nil, nil; cover:Hide() end
  local function watch(part, name)
    part:HookScript("OnEnter", function() over = { part = part, name = name }; lay() end)
    part:HookScript("OnLeave", function() if not cover:IsShown() then over = nil end end)
  end
  local function pass(script) return function(_, ...) if over then local f = over.part:GetScript(script); if f then f(over.part, ...) end end end end
  cover:SetScript("OnEnter", pass("OnEnter"))
  cover:SetScript("OnLeave", function()
    if dragging or InCombatLockdown() then return end
    pass("OnLeave")(); over = nil; cover:Hide()
  end)
  cover:SetScript("OnDragStart", function(...) dragging = true; pass("OnDragStart")(...) end)
  cover:SetScript("OnDragStop", function(...) pass("OnDragStop")(...); if not InCombatLockdown() then camp.uncover() end end)
  cover:SetScript("PreClick", function(_, button)
    if not over then return end
    FA.Waterline.Front(over.part.home)
    if button ~= "LeftButton" then return end
    if over.name then hob.choose(over.name()) end
    hob.placing()
  end)
  cover:SetScript("PostClick", function(_, button)
    if button == "RightButton" then water.menu() return end
    -- the form left by the click: the cooking it was for, as a click on the part itself would have started
    if button == "LeftButton" and covered == "cook" then
      local name = over and over.name and over.name() or nil
      if not InCombatLockdown() then cover:Hide() end
      hob.step(name)
    end
  end)

  local function act() hob.step() end
  local function pair(t, a, b) t:AddDoubleLine(a, b, 0.7, 0.8, 0.82, 1, 1, 1) end
  local function totals(t)
    local rows, s = hob.rows(), api.session()
    t:AddLine(api.gold(rows.cooked) .. (api.db().cookAll and " all cooked" or " with what pays cooked"), 1, 0.85, 0.5)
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
      for i = 1, math.min(8, #buy) do pair(t, buy[i].name, "x" .. buy[i].n) end
      if #buy > 8 then t:AddLine("and " .. #buy - 8 .. " more", 0.6, 0.6, 0.6) end
    end
  end
  -- on: the mouse is on the icon, which is what takes the click
  local function nextTip(t, on)
    local what, row, item = hob.next()
    if what == "buy" then
      t:AddLine((on and "Click: " or "Click the icon: ") .. "buy for " .. row.into, 1, 1, 1)
      for _, it in ipairs(item.items) do pair(t, it.name, "x" .. it.n) end
      pair(t, "Costs", api.gold(item.cost))
      if api.keyed() then t:AddLine("So does " .. api.db().key, 0.6, 0.6, 0.6) end
    elseif SAY[what] then
      t:AddLine((on and "Click: " or "Click the icon: ") .. (what == "cook" and ("cook %s x%d"):format(row.name, row.can * row.need) or (SAY[what]:gsub("^%u", string.lower))), 1, 1, 1)
      if api.keyed() then t:AddLine("So does " .. api.db().key, 0.6, 0.6, 0.6)
      elseif api.pole() then t:AddLine("The fishing key cooks once the pole is off", 0.6, 0.6, 0.6) end
      if what == "light" then t:AddLine("Then click the ground beside you", 0.6, 0.6, 0.6) end
    elseif what == "wait" then t:AddLine("The campfire kit isn't ready yet", 1, 1, 1)
    elseif what == "short" then t:AddLine(("%s needs %s"):format(row.into, hob.ovenless(row) and "an Iron Oven" or row.short.name), 1, 1, 1) end
    t:AddLine("Right-click for the menu", 0.6, 0.6, 0.6)
  end
  local function area(x, w, click, fill)
    local a = CreateFrame("Frame", nil, win)
    a:SetPoint("TOPLEFT", x, 0); a:SetSize(w, GROUND)
    win.handle(a, click); water.tip(a, fill)
    return a
  end
  area(0, 118, nil, totals)
  local sky = area(118, W - 118, nil, function(t) nextTip(t) end)
  -- The icon of the next step takes the click, and nothing around it: the rest is there to drag the window by.
  local function button(parent, home, icon, size, fill)
    local b = CreateFrame("Frame", nil, parent)
    b:SetSize(size, size); b:SetPoint("CENTER", icon); b:Hide()
    b.home = home
    home.handle(b, act); water.tip(b, fill); watch(b)
    return b
  end
  camp.hit = button(sky, win, go.icon, 28, function(t) nextTip(t, true) end)
  camp.hit:HookScript("OnEnter", function() goOver = true; camp.draw() end)
  camp.hit:HookScript("OnLeave", function() goOver = false; camp.draw() end)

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
    l.dish = badge(l, 18, 2.2); l.icon = l.dish.icon; l.icon:SetPoint("LEFT", 13, 0)         -- the dish it makes
    l.count = label(l, 15); l.count:SetPoint("LEFT", 40, 0)
    l.worth = label(l, 15, false, "RIGHT"); l.worth:SetPoint("RIGHT", -13, 0)
    l.mat = l:CreateTexture(nil, "OVERLAY"); l.mat:SetSize(16, 16); l.mat:SetPoint("RIGHT", -66, 0); l.mat:SetTexCoord(0.08, 0.92, 0.08, 0.92)
    l.need = label(l, 15, false, "RIGHT"); l.need:SetPoint("RIGHT", l.mat, "LEFT", -3, 0); l.need:SetTextColor(1, 0.78, 0.45)
    l.home = win
    win.handle(l, function() if l.data and not l.data.learn then hob.step(l.data.name) end end)
    water.tip(l, function(t)
      local d = l.data
      if not d then return end
      t:AddLine(d.into, 1, 0.85, 0.5)
      -- the ingredients: how many of the fish, and of the rest what you have and what all of it takes
      local function item(name, n, short) t:AddDoubleLine(name, n, 0.7, 0.8, 0.82, 1, short and 0.5 or 1, short and 0.4 or 1) end
      item(d.name, d.left)
      for _, g in ipairs(d.reagents) do
        if g.id ~= d.id then
          local have, want = api.count(g.id), g.n * math.floor(d.left / d.need)
          item(api.itemName(g.id), want > 0 and have .. " / " .. want or have, have < want)
        end
      end
      if d.learn then
        local from, cost, more = hob.source(d.learn)
        t:AddLine("You don't know this recipe", 1, 0.78, 0.45)
        pair(t, "Cooking skill", d.learn.skill)
        if cost then pair(t, "Costs", api.gold(cost)) end
        for _, w in ipairs(from) do pair(t, w[1], w[2]) end
        if more > 0 then t:AddLine("and " .. more .. " more", 0.6, 0.6, 0.6) end
      elseif d.batches > 0 and hob.ovenless(d) then item(api.itemName(OVEN), "needed", true) end
    end, "ANCHOR_RIGHT")
    l:HookScript("OnEnter", function() l.over = true; l.hl:SetShown(l.data ~= nil and (l.data.can > 0 or hob.buys()[l.data.name] ~= nil)); camp.draw() end)
    l:HookScript("OnLeave", function() l.over = false; l.hl:Hide(); camp.draw() end)
    watch(l, function() return l.data and l.data.can > 0 and l.data.name or nil end)
    l.over = false
    l:Hide()
    lanes[i] = l
  end

  local fishy = {}
  for _, r in ipairs(FA.FishRecipes or {}) do fishy[r.reagents[1].id] = true end
  local MEAT = { { 0.80, 0.44, 0.38 }, { 0.72, 0.38, 0.34 }, { 0.84, 0.56, 0.46 } }
  local function lookOf(d)
    if d and not d.caught and not fishy[d.id] then return { "meat", MEAT[d.id % #MEAT + 1] } end
    local shape, colour = FA.Waterline.Looks(api.looks(d and { link = d.link } or {}))
    return { shape, colour }
  end
  local function lookOfRecipe(recipe)
    for _, r in ipairs(hob.rows().list) do if r.recipe == recipe then return lookOf(r), r.name end end
  end

  local shown, panLook, panName = 0, nil, nil
  function camp.draw()
    lay()
    if not win:IsShown() and not camp.mini:IsShown() then return end
    local rank = api.chef().rank or 0
    shore.light(rank); camp.small.light(rank)
    local what, row, item = hob.next()
    local aim = SpellIsTargeting and SpellIsTargeting() and what == "light"
    local act = SAY[what] or what == "buy" and (#item.items == 1 and "Buy x" .. item.items[1].n or "Buy ingredients")
    local say = aim and "Click the ground" or act or what == "wait" and "Campfire not ready"
      or what == "short" and ("Needs " .. (hob.ovenless(row) and api.itemName(OVEN) or row.short.name)) or ""
    camp.mini.text:SetText(say)
    local icon = not aim and stepIcon(what, row, item) or nil
    camp.mini.go.set(icon, true)
    go.set(not water.capturing() and icon or nil, true, goOver)
    camp.hit:SetShown(go.on); camp.mini.hit:SetShown(icon ~= nil)
    if not win:IsShown() then return end
    nextText:SetText(water.capturing() and "Press a key" or (act and not aim and api.keyed() and water.shortKey() .. ": " or "") .. say)
    local rows = hob.rows()
    local more = rows.cooked - rows.raw
    big:SetText(api.gold(rows.cooked))
    gain:SetText(more > 0 and ("+" .. api.gold(more) .. " cooked") or "")
    local cooks, sec = hob.left()
    clock:SetText(cooks > 0 and water.ms(math.ceil(sec)) or what == "done" and "Done" or "")
    local list, buys = hob.lanes(LANES), hob.cooking() and {} or hob.buys()
    shown = #list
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
        local bare = not d.learn and d.batches > 0 and hob.ovenless(d)     -- the oven is what it wants first
        local short = not d.learn and (bare or d.short)
        l.dim = d.learn and 0.38 or short and 0.5 or 1                     -- faint until all of it is there
        l:ClearAllPoints(); l:SetPoint("LEFT", win, "TOPLEFT", 0, -y); l:SetHeight(step)
        local can = d.can > 0 and not hob.cooking()
        local buy = not d.learn and buys[d.name]
        l.dish.set(api.itemIcon(d.out) or f and f.icon or 134400, (can or buy) and (d.pays or l.over), l.over, l.dim)
        -- how many; with the mouse on the line, what a click does
        local does = l.over and (buy and (#buy.items == 1 and "Buy " .. buy.items[1].n or "Buy") or can and "Cook " .. d.can * d.need)
        l.does = does and true or false
        l.count:SetText(does or "x" .. (d.left > 0 and d.left or d.n)); l.count:SetAlpha(does and 1 or l.dim)
        if does then l.count:SetTextColor(1, 0.85, 0.5) else l.count:SetTextColor(0.95, 0.92, 0.90) end
        -- what it fetches cooked: the redder, the more of what it fetches raw is lost
        local lost = d.raw > d.cooked and clamp((d.raw - d.cooked) / d.raw) or 0
        l.worth:SetText(api.gold(math.max(0, d.cooked)))
        if lost > 0 then
          local red = clamp(0.2 + lost * 1.2)
          l.worth:SetTextColor(mix(0.95, 1, red), mix(0.88, 0.22, red), mix(0.84, 0.18, red))
        elseif d.unpriced or d.learn then l.worth:SetTextColor(0.72, 0.64, 0.62)
        else l.worth:SetTextColor(0.95, 0.92, 0.90) end
        -- what it is short of, where the end of the skewer is otherwise
        l.mat:SetShown(short and true or false)
        l.need:SetText(short and not bare and d.short.want - d.short.have or "")
        if short then l.mat:SetTexture(api.itemIcon(bare and OVEN or d.short.id)) end
        local long = short and 118 or 160
        l.rod:ClearAllPoints(); l.rod:SetPoint("LEFT", win, "TOPLEFT", 80, -y); l.rod:SetSize(long, 1.4); l.rod:SetAlpha(l.dim)
        l.warm:ClearAllPoints(); l.warm:SetPoint("CENTER", win, "TOPLEFT", 167, -y); l.warm:SetSize(220, step * 1.5)
        local look = lookOf(d)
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
    local what, row = hob.next()
    if what == "cooking" or what ~= "short" and hob.wanted(row) then workAt = GetTime(); return true end
    return what ~= nil and api.db().cookbook ~= nil and workAt ~= nil and GetTime() - workAt < 12
  end

  -- with the window away, a dish waiting for an oven brings it back where there is one
  local function look()
    C_Timer.After(2, look)
    if win:IsShown() or camp.mini:IsShown() or not api.db().cookbook or not next(api.session().fish) then return end
    local what, row = hob.next()
    if hob.oven() and hob.wanted(row) and (what == "cook" or what == "open") then api.update() end
  end
  C_Timer.After(2, look)

  local near, warmAt
  -- What there is to do is looked up ten times a second, and at once when a cook begins or ends; the drawing is every frame.
  local slowAt, wasCooking, finished, raw, lit, first = nil, nil, false, 0, false, nil
  local idle, heat = 1, {}
  local function lookUp(cooking)
    if slowAt and time_ - slowAt < 0.1 and cooking == wasCooking then return end
    slowAt, wasCooking = time_, cooking
    finished = not cooking and hob.next() == "done"
    local _, _, r = hob.left()
    raw, lit, first = r, hob.fire(), lookOf(hob.rows().list[1])
  end
  local function moment(dt)
    time_ = time_ + dt
    local recipe, q = hob.now()
    local cooking = hob.cooking()
    lookUp(cooking)
    local stage = "idle"
    local thing = recipe and hob.places(recipe)
    if thing == "fire" then stage = "light"
    elseif thing or recipe == FIRE then stage = "make"
    elseif cooking then
      stage = "cook"
      if recipe then panLook, panName = lookOfRecipe(recipe) else q = 1 end
    elseif finished then stage = "done" end
    local shout = shoutAt and time_ - shoutAt or nil
    if shout and shout > 1.5 then shout, shoutAt = nil, nil end
    local want = stage == "light" and (q < 0.5 and 0.06 or q * 0.95) or stage == "cook" and 0.45 + 0.55 * raw or lit and 0.28 + 0.4 * raw or 0.1
    local look = shout and shoutLook or panLook or first
    idle = idle + ((stage == "idle" and 1 or 0) - idle) * soft(dt, 10)
    if camp.mini:IsShown() then
      camp.small.move(time_, dt, stage, q, want, look, shout)
      camp.mini.go.fade(idle); camp.mini.go.pulse(time_, idle)
    end
    if win:IsShown() then
      shore.move(time_, dt, stage, q, want, look, shout)
      nextText:SetAlpha(idle); go.fade(idle); go.pulse(time_, idle)
      for i = 1, shown do
        local l = lanes[i]
        l.dish.pulse(time_ - i * 0.3, 0.55)
        local hot = stage == "cook" and l.data and panName == l.data.name
        heat[i] = (heat[i] or 0) + ((hot and 1 or 0) - (heat[i] or 0)) * soft(dt, 6)
        l.warm:SetAlpha((0.16 + 0.34 * heat[i]) * (0.4 + shore.fire * 0.6) * (l.dim or 1))
        if not l.does then
          if hot then l.count:SetTextColor(1, 0.91, 0.65) else l.count:SetTextColor(0.95, 0.92, 0.90) end
        end
      end
    end
    -- walked up to a fire or away from one, a cook that stopped halfway, or nothing left to stay up for
    if not warmAt or time_ - warmAt > 0.5 then
      warmAt = time_
      local oven = hob.oven()
      shore.oven(oven); camp.small.oven(oven)
      local here = (lit and 1 or 0) + (cooking and 2 or 0) + (camp.busy() and 4 or 0) + (oven and 8 or 0) + (SpellIsTargeting and SpellIsTargeting() and 16 or 0)
      if here ~= near then near = here; api.update() end
    end
  end
  local function tick(_, dt) moment(math.min(dt, 0.1)) end
  win:SetScript("OnUpdate", tick)

  local mini = CreateFrame("Frame", "ForeverArmouryFishingCampfireMini", UIParent)
  mini:SetSize(64, 64); mini:Hide()
  camp.mini = mini
  water.movable(mini, "campMiniPos")
  camp.small = scene(mini, 64, { mask = TEX .. "disc", ground = 39, x = 47, fire = 26, k = 0.56, away = 16.5,
                                 stars = { { 18, 14 }, { 26, 9 }, { 34, 13 }, { 42, 8 }, { 49, 15 } } })
  mini.text = label(mini, 14, false, "CENTER"); mini.text:SetPoint("TOP", mini, "BOTTOM", 0, -4)
  mini.go = badge(mini, 18, 1.7); mini.go.icon:SetPoint("CENTER", mini, "BOTTOM", 0, 7)      -- in the sand, below the camp
  water.tip(mini, function(t) totals(t); nextTip(t) end)
  mini.hit = button(mini, mini, mini.go.icon, 22, function(t) totals(t); nextTip(t, true) end)
  shore.oven(false); camp.small.oven(false)
  camp.grow = FA.Waterline.Size(mini, 0, api.campResize, true)
  mini.close = FA.Waterline.Close(mini, 0, api.closeCamp)
  mini:SetScript("OnUpdate", tick)
  return camp
end
