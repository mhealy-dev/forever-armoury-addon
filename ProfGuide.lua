--[[ The Profession Guide (FA.ProfGuide): what to craft next for each of the character's professions, which trainer
     recipes to learn, the vendor's supplies to buy, where a pattern is sold, and the rank to learn before the skill
     stops. A part that starts only when it is on (off until then): off, nothing is heard, hooked or drawn.

     The routes are Data/ProfGuide.lua, written by tools/profguide.py: which recipe over which skills follows the WoW
     Forever guides of wow-professions.com; everything else (reagents, the skills a recipe is learned at and turns
     yellow, green and grey, trainers, sellers, prices) is the game's. How many to craft is worked out here from the
     game's chance of a skill-up at each point, so it is right from any skill.

     What you already hold is taken off every list: the bags and the bank (the game counts the bank from anywhere), and a
     made material you hold (a bolt, a bar) takes its raw materials off too.

     This file is the part without its windows (ProfGuideUI.lua): the reading and the sums, and the three things it does
     in the game on a click: learn from a trainer, buy from a vendor, hand a list to Auctionator.

     Saved for the character in ForeverArmouryCharDB.prof: reach ("step", "rank" or "all": how far ahead the lists look) and
     known[profession][recipe name] = true, the recipes it has, read when its profession window is open. ]]

local ADDON, FA = ...
local G = {}
FA.ProfGuide = G

local D = FA.ProfGuideData
G.ORDER = { "alchemy", "blacksmithing", "enchanting", "engineering", "leatherworking", "tailoring", "herbalism", "mining", "skinning",
            "cooking", "firstaid", "fishing" }
G.TOP = 300
G.NEAR = 10            -- points short of a rank's cap from which the next rank is asked for

local function db()
  local c = FA.char
  if not c then return { reach = "rank", known = {}, goal = {}, goalOn = {} } end
  if type(c.prof) ~= "table" then c.prof = {} end
  if c.prof.reach ~= "step" and c.prof.reach ~= "rank" and c.prof.reach ~= "all" then c.prof.reach = "rank" end
  if type(c.prof.known) ~= "table" then c.prof.known = {} end
  if type(c.prof.goal) ~= "table" then c.prof.goal = {} end
  if type(c.prof.goalOn) ~= "table" then c.prof.goalOn = {} end
  return c.prof
end
G.DB = db

function G.Side()
  local side = UnitFactionGroup and UnitFactionGroup("player")
  return side == "Alliance" and "A" or "H"
end

--[[ Money as the game writes it in a line of text: 1g 20s 5c, each letter in its metal. ]]
function G.Money(copper)
  copper = math.max(0, math.floor((tonumber(copper) or 0) + 0.5))
  local g, s, c = math.floor(copper / 10000), math.floor(copper / 100) % 100, copper % 100
  local out = {}
  if g > 0 then out[#out + 1] = g .. "|cffffd100g|r" end
  if s > 0 then out[#out + 1] = s .. "|cffc7c7cfs|r" end
  if c > 0 or #out == 0 then out[#out + 1] = c .. "|cffeda55fc|r" end
  return table.concat(out, " ")
end

--[[ An item's name: the game's when it has it, else the data's. ]]
function G.ItemName(id)
  local name
  if C_Item and C_Item.GetItemNameByID then local ok, n = pcall(C_Item.GetItemNameByID, id); name = ok and n or nil end
  if not name and GetItemInfo then local ok, n = pcall(GetItemInfo, id); name = ok and n or nil end
  return type(name) == "string" and name ~= "" and name or D.items[id] or ("item " .. tostring(id))
end

--[[ How many of an item the character holds, bags and bank. ]]
function G.Have(id)
  local count = C_Item and C_Item.GetItemCount or GetItemCount
  if not count then return 0 end
  local ok, n = pcall(count, id, true)
  return ok and tonumber(n) or 0
end

--[[ How many are in the bags alone: what a craft can use. ]]
function G.InBags(id)
  local count = C_Item and C_Item.GetItemCount or GetItemCount
  if not count then return 0 end
  local ok, n = pcall(count, id, false)
  return ok and tonumber(n) or 0
end

--[[ A profession's skill and the cap of its rank, as the game says; nil when the character hasn't the profession. ]]
function G.Skill(key)
  local p = D.profs[key]
  if not p then return nil end
  local T = C_TradeSkillUI
  if T and T.GetProfessionInfoBySkillLineID then
    local ok, info = pcall(T.GetProfessionInfoBySkillLineID, p.line)
    if ok and type(info) == "table" and (tonumber(info.maxSkillLevel) or 0) > 0 then
      return tonumber(info.skillLevel) or 0, tonumber(info.maxSkillLevel)
    end
  end
  if GetProfessions and GetProfessionInfo then
    for _, index in pairs({ GetProfessions() }) do
      local ok, _, _, skill, cap, _, _, line = pcall(GetProfessionInfo, index)
      if ok and line == p.line and (tonumber(cap) or 0) > 0 then return tonumber(skill) or 0, tonumber(cap) end
    end
  end
  return nil
end

--[[ The character's professions that have a route, in the guide's order: { key, skill, cap }. ]]
function G.Mine()
  local out = {}
  for _, key in ipairs(G.ORDER) do
    local skill, cap = G.Skill(key)
    if skill then out[#out + 1] = { key = key, skill = skill, cap = cap } end
  end
  return out
end

--[[ The profession the game's skill line is, by its id. ]]
function G.ByLine(line)
  for key, p in pairs(D.profs) do if p.line == line then return key end end
end

--[[ A route's steps for the character's side, a recipe's neighbouring stretches as one. ]]
local stepsOf = {}
function G.Steps(key)
  local side = G.Side()
  local id = key .. side
  if not stepsOf[id] then
    local out = {}
    for _, st in ipairs(D.profs[key].steps) do
      if not st.side or st.side == side then
        local last = out[#out]
        if last and st.r and last.r == st.r and last.to == st.from then
          -- the data splits a stretch where an alternative begins: one step here, with every alternative
          local alts, has = {}, {}
          for _, list in ipairs({ last.alts or false, st.alts or false }) do
            if list then for _, a in ipairs(list) do if not has[a] then has[a] = true; alts[#alts + 1] = a end end end
          end
          out[#out] = { from = last.from, to = st.to, r = st.r, alts = #alts > 0 and alts or nil }
        else
          out[#out + 1] = st
        end
      end
    end
    stepsOf[id] = out
  end
  return stepsOf[id]
end

--[[ The step a skill is in, and its place in the route; nil past the route's end. ]]
function G.StepAt(key, skill)
  for i, st in ipairs(G.Steps(key)) do
    if skill >= st.from and skill < st.to then return st, i end
  end
end

function G.Recipe(key, index) return index and D.profs[key].recipes[index] or nil end

--[[ The chance a craft at skill s raises the skill, the game's: every craft until the recipe turns yellow, then falling
     to nothing where it turns grey. ]]
function G.Chance(r, s)
  if s < r.learn or (r.grey > 0 and s >= r.grey) then return 0 end
  if s < r.yellow or r.grey <= r.yellow then return 1 end
  return (r.grey - s) / (r.grey - r.yellow)
end

--[[ The crafts to expect from skill a to skill b, rounded up. A point the recipe can't give (grey) counts for nothing. ]]
function G.Crafts(r, a, b)
  local n = 0
  for s = a, b - 1 do
    local c = G.Chance(r, s)
    if c > 0 then n = n + 1 / c end
  end
  return n > 1e-9 and math.ceil(n - 1e-9) or 0
end

--[[ How far ahead the lists look from a skill: the end of the step, the cap of the rank (the next rank's when the skill
     is at the cap), or the end of the route. ]]
local function reachOf(reach, key, skill, cap)
  local st = G.StepAt(key, skill)
  if reach == "all" then return G.TOP end
  if reach == "step" then return st and st.to or G.TOP end
  local to = cap or G.TOP
  if to <= skill then
    to = G.TOP
    for _, rank in ipairs(D.profs[key].ranks) do
      if rank[3] > skill and rank[3] < to then to = rank[3] end
    end
  end
  return math.min(G.TOP, math.max(to, st and math.min(st.to, to) or to))
end
function G.Reach(key, skill, cap)
  local goal = G.Goal(key)
  if goal then return goal end
  return reachOf(db().reach, key, skill, cap)
end

--[[ How far ahead a vendor's buying looks. It has a choice of its own, "step", "rank" or "all", so that supplies can be
     bought to the rank's cap while the route's lists stop at a skill of the player's own; until one is made (nil) it
     looks as far as the route's lists do, that skill included. ]]
function G.Buy()
  local how = db().buy
  return (how == "step" or how == "rank" or how == "all") and how or nil
end
function G.BuyReach(key, skill, cap)
  local how = G.Buy()
  if not how then return G.Reach(key, skill, cap) end
  return reachOf(how, key, skill, cap)
end
function G.SetBuy(how)
  db().buy = (how == "step" or how == "rank" or how == "all") and how or nil
  if G.Changed then G.Changed() end
end
--[[ key: the profession whose window the choice was made in. Its own skill to stop at, if it has one, steps aside. ]]
function G.SetReach(reach, key)
  db().reach = reach
  if key then db().goalOn[key] = nil end
  if G.Changed then G.Changed() end
end

--[[ A skill of the player's own to stop at, for one profession: 230 Tailoring, 275 Alchemy. While it is on, that
     profession's lists look to it and no further, whatever the choice for the rest; a vendor's patterns for recipes
     past it are left out. G.Goal is the skill while it is on, G.GoalSet the last one typed, on or not. ]]
function G.Goal(key)
  local d = db()
  local n = d.goalOn[key] and tonumber(d.goal[key])
  return n or nil
end
function G.GoalSet(key) return tonumber(db().goal[key]) end
function G.SetGoal(key, n)
  local d = db()
  n = tonumber(n)
  if n then
    d.goal[key] = math.max(1, math.min(G.TOP, math.floor(n)))
    d.goalOn[key] = true
  else
    d.goalOn[key] = nil
  end
  if G.Changed then G.Changed() end
end
--[[ A profession by what was typed: its key or its name, spaces or not. ]]
function G.Named(text)
  text = (text or ""):lower():gsub("%s+", "")
  for _, key in ipairs(G.ORDER) do
    if text == key or text == D.profs[key].name:lower():gsub("%s+", "") then return key end
  end
end

--[[ What the route from skill to `to` takes, after what is held: a list of { id, name, total, short, vendor }, in the
     order the route first needs them. total is what the stretch uses of it, short what is still to get, vendor the
     copper a vendor asks for one (nil when none always sells it). A material this profession makes itself (a bolt) is
     counted as what makes it, unless it is held; what a step makes is there for the steps after it. Not so a thing
     that is gathered or made on a cooldown (a leather, a transmute: raw in the data), which is asked for as itself.
     stock, when given, is what is left of the holdings after other lists took theirs ({ [item] = n }, filled as items
     are first looked at): two professions sharing a thread or a cloth don't both count the same ones.
     The list's `make` is what the stretch has still to be made of such materials, which no step of the route makes
     for it and which give no skill (the bolts the later steps use): { id, name, r, n, runs }, n of the thing by
     `runs` crafts of recipe r, after what is held and what the route's own steps leave over, a thing made of
     another before the one that takes it. ]]
function G.Needs(key, skill, to, stock)
  local p, side = D.profs[key], G.Side()
  local made, total, short, order = {}, {}, {}, {}
  local makeN, makeOrder = {}, {}
  stock = stock or {}
  for _, r in ipairs(p.recipes) do
    if r.out and not r.raw and not made[r.out] and (not r.side or r.side == side) then made[r.out] = r end
  end
  local function held(id)
    if stock[id] == nil then stock[id] = G.Have(id) end
    return stock[id]
  end
  local function use(id, k, depth)
    local h = math.min(held(id), k)
    local r = made[id]
    local makes = r and depth < 4
    if h > 0 then
      stock[id] = stock[id] - h
      k = k - h
      if not makes then
        if not total[id] then total[id] = 0; order[#order + 1] = id end
        total[id] = total[id] + h
      end
    end
    if k <= 0 then return end
    if makes then
      local runs = math.ceil(k / r.makes)
      stock[id] = stock[id] + runs * r.makes - k
      for _, g in ipairs(r.reagents) do use(g[1], g[2] * runs, depth + 1) end
      if not makeN[id] then makeN[id] = 0; makeOrder[#makeOrder + 1] = id end
      makeN[id] = makeN[id] + runs
    else
      if not total[id] then total[id] = 0; order[#order + 1] = id end
      total[id] = total[id] + k
      short[id] = (short[id] or 0) + k
    end
  end
  for _, st in ipairs(G.Steps(key)) do
    local r = G.Recipe(key, st.r)
    if r and st.to > skill and st.from < to then
      local k = G.Crafts(r, math.max(st.from, skill), math.min(st.to, to))
      if k > 0 then
        for _, g in ipairs(r.reagents) do use(g[1], g[2] * k, 0) end
        if r.out then stock[r.out] = held(r.out) + k * r.makes end
      end
    end
  end
  local out = {}
  for _, id in ipairs(order) do
    out[#out + 1] = { id = id, name = G.ItemName(id), total = total[id], short = short[id] or 0, vendor = D.vendor[id] }
  end
  out.make = {}
  for _, id in ipairs(makeOrder) do
    local r = made[id]
    out.make[#out.make + 1] = { id = id, name = G.ItemName(id), r = r, n = makeN[id] * r.makes, runs = makeN[id] }
  end
  return out
end

--[[ A profession's needs as far as its lists look, after the character's professions before it in the guide's order
     took what they need from the same bags and bank. ]]
function G.NeedsOf(key, skill, cap)
  local stock = {}
  for _, mine in ipairs(G.Mine()) do
    local list = G.Needs(mine.key, mine.skill, G.Reach(mine.key, mine.skill, mine.cap), stock)
    if mine.key == key then return list end
  end
  return G.Needs(key, skill, G.Reach(key, skill, cap))
end

--[[ How many of a recipe the held materials make, bags and bank; with `bags`, what the bags alone make: what can be
     crafted now. ]]
function G.CanMake(r, bags)
  local n
  for _, g in ipairs(r.reagents) do
    local k = math.floor((bags and G.InBags or G.Have)(g[1]) / g[2])
    n = n and math.min(n, k) or k
  end
  return n or 0
end

--[[ Whether the character has a recipe: true or false once its profession window has been read, nil before. ]]
function G.Knows(key, r)
  local known = db().known[key]
  if type(known) ~= "table" then return nil end
  return known[r.name] == true
end

--[[ The recipes of the profession window that is open, kept for Knows. Nothing when the window is somebody else's. ]]
function G.ReadKnown()
  local T = C_TradeSkillUI
  if not (T and T.GetAllRecipeIDs and T.GetRecipeInfo and T.GetBaseProfessionInfo) then return nil end
  if T.IsTradeSkillLinked and T.IsTradeSkillLinked() or T.IsTradeSkillGuild and T.IsTradeSkillGuild() then return nil end
  local okB, base = pcall(T.GetBaseProfessionInfo)
  if not (okB and type(base) == "table") then return nil end
  local key = G.ByLine(base.professionID) or G.ByLine(base.parentProfessionID)
  if not key then return nil end
  local okI, ids = pcall(T.GetAllRecipeIDs)
  if not okI or type(ids) ~= "table" or #ids == 0 then return key end
  local known, any, byName = {}, false, {}
  for _, id in ipairs(ids) do
    local ok, info = pcall(T.GetRecipeInfo, id)
    if ok and type(info) == "table" and info.learned and type(info.name) == "string" then known[info.name] = true; byName[info.name] = id; any = true end
  end
  if any then db().known[key] = known; G.ids[key] = byName end
  return key
end

------------------------------------------------------------------------
-- crafting the step
------------------------------------------------------------------------
--[[ The game's number for each recipe of a profession whose window has been read this session, by name: what its
     craft call takes. ]]
G.ids = {}

local function stopper()
  local T = C_TradeSkillUI
  return T and T.StopRecipeRepeat or StopTradeSkillRepeat
end
local crafting

--[[ The crafts a click makes of the step a skill is on: { key, r, id, n, to, why }, or nil when there is nothing to
     craft with (the recipe isn't known or its window not read, nothing in the bags for it, the skill can't rise).
     It ends where the skill should stop: the step's end, the rank's cap, or the player's own skill to stop at (why
     "step", "cap", "goal"). Where the game can be told to stop a repeated craft, n is the crafts to expect and the
     crafting is stopped as the skill gets there (G.CraftWatch); where it can't, n is the points still to go, the
     fewest crafts that could do it, so nothing is made past the end. An enchant, which wants an item to go on, is
     left to the player. ]]
function G.CraftPlan(key, skill, cap)
  local T = C_TradeSkillUI
  local st = G.StepAt(key, skill)
  local r = st and G.Recipe(key, st.r)
  if not r or not (T and T.CraftRecipe) then return nil end
  if key == "enchanting" and not r.out then return nil end
  local id = G.ids[key] and G.ids[key][r.name]
  if not id then return nil end
  local to, why = st.to, "step"
  if cap and cap < to then to, why = cap, "cap" end
  local goal = G.Goal(key)
  if goal and goal < to then to, why = goal, "goal" end
  if to <= skill then return nil end
  local can
  if T.GetCraftableCount then local ok, n = pcall(T.GetCraftableCount, id); can = ok and tonumber(n) or nil end
  if not can then
    for _, g in ipairs(r.reagents) do
      local k = math.floor(G.InBags(g[1]) / g[2])
      can = can and math.min(can, k) or k
    end
  end
  if not can or can <= 0 then return nil end
  local want = stopper() and G.Crafts(r, skill, to) or (to - skill)
  return { key = key, r = r, id = id, n = math.max(1, math.min(can, want)), to = to, why = why }
end

--[[ The click: the step crafted, as many as the plan says. The crafts made, or nil. ]]
function G.Craft(key)
  local skill, cap = G.Skill(key)
  local plan = skill and G.CraftPlan(key, skill, cap)
  if not plan then return nil end
  local ok = pcall(C_TradeSkillUI.CraftRecipe, plan.id, plan.n)
  if not ok then FA.Print("The game refused to craft " .. plan.r.name .. ".") return nil end
  crafting = plan
  return plan.n
end

--[[ The crafts a click makes of a material the later steps use (an entry of a needs list's `make`): { id, n, r }, n
     the crafts still to make or as many of them as the bags' materials allow; nil when its recipe isn't known or its
     window not read, or the bags have nothing for it. No skill is waited on: these are made for what they are. ]]
function G.MakePlan(key, m)
  local T = C_TradeSkillUI
  if not (m and m.r and T and T.CraftRecipe) then return nil end
  local id = G.ids[key] and G.ids[key][m.r.name]
  if not id then return nil end
  local can
  if T.GetCraftableCount then local ok, n = pcall(T.GetCraftableCount, id); can = ok and tonumber(n) or nil end
  if not can then can = G.CanMake(m.r, true) end
  if can <= 0 or m.runs <= 0 then return nil end
  return { id = id, n = math.min(can, m.runs), r = m.r }
end
--[[ The click: that material made, as many as the plan says. The crafts started, or nil. ]]
function G.Make(key, item)
  local skill, cap = G.Skill(key)
  if not skill then return nil end
  for _, m in ipairs(G.NeedsOf(key, skill, cap).make) do
    if m.id == item then
      local plan = G.MakePlan(key, m)
      if not plan then return nil end
      local ok = pcall(C_TradeSkillUI.CraftRecipe, plan.id, plan.n)
      if not ok then FA.Print("The game refused to craft " .. m.r.name .. ".") return nil end
      return plan.n
    end
  end
  return nil
end

--[[ As the skill rises: crafting this part started is stopped where it should end, and a line says why. ]]
function G.CraftWatch()
  if not crafting then return end
  local skill = G.Skill(crafting.key)
  if not skill or skill < crafting.to then return end
  local plan, stop, T = crafting, stopper(), C_TradeSkillUI
  crafting = nil
  local left
  if T and T.GetRemainingRecasts then local ok, n = pcall(T.GetRemainingRecasts); left = ok and tonumber(n) or nil end
  if not stop or left == 0 then return end
  pcall(stop)
  FA.Print(D.profs[plan.key].name .. " " .. skill .. ": crafting stopped, " ..
    (plan.why == "goal" and "the skill you set" or plan.why == "cap" and "your rank's cap" or "the end of this step") .. ".")
end
--[[ The crafting is over, however it ended (done, moved, out of materials, the window shut): nothing of this part's
     is left to stop, so crafting the player starts next is theirs alone. ]]
function G.CraftEnd() crafting = nil end

------------------------------------------------------------------------
-- the way to a trainer, a vendor, a seller
------------------------------------------------------------------------
--[[ Where the character stands: continent, world x, world y, as the data's spots have them; nil where the game
     won't say (inside a dungeon). ]]
function G.Here()
  local M = C_Map
  if M and M.GetBestMapForUnit and M.GetPlayerMapPosition and M.GetWorldPosFromMapPos then
    local ok, cont, x, y = pcall(function()
      local map = M.GetBestMapForUnit("player")
      local pos = map and M.GetPlayerMapPosition(map, "player")
      if not pos then return nil end
      local c, w = M.GetWorldPosFromMapPos(map, pos)
      if not (c and w) then return nil end
      local wx, wy = w:GetXY()
      return c, wx, wy
    end)
    if ok and cont and x and y then return cont, x, y end
  end
  if UnitPosition then
    local ok, x, y, _, cont = pcall(UnitPosition, "player")
    if ok and x and y and cont then return cont, x, y end
  end
  return nil
end

--[[ The nearest of some NPCs the data has a spot for: its id and the yards to it, or its id and nil when none is on
     this continent or the game won't say where the character is. count, when given, says how much each is worth: the
     most worth wins, the nearest among those. Whose side each is on is the caller's to have seen to. ]]
function G.Nearest(ids, count)
  local cont, x, y = G.Here()
  local best, bestD, bestN, other, otherN
  for _, id in ipairs(ids) do
    local s = D.spots[id]
    if s then
      local n = count and count[id] or 1
      if cont and s[6] == cont then
        local d = math.sqrt((s[7] - x) ^ 2 + (s[8] - y) ^ 2)
        if not best or n > bestN or n == bestN and d < bestD then best, bestD, bestN = id, d, n end
      elseif not other or n > otherN then
        other, otherN = id, n
      end
    end
  end
  if best then return best, math.floor(bestD + 0.5) end
  return other, nil
end

function G.ZoneName(map)
  local ok, info = pcall(function() return C_Map.GetMapInfo(map) end)
  return ok and type(info) == "table" and info.name or nil
end

--[[ A spot marked for the player to go to: TomTom's arrow when TomTom is there, else the game's own map pin, followed
     on the screen. "tomtom", "map", or nil when neither took it. ]]
function G.Mark(id, title)
  local s = D.spots[id]
  if not s then return nil end
  if TomTom and TomTom.AddWaypoint then
    -- the one before goes: one mark of this part's at a time; crazy has TomTom's arrow point at it whatever its settings
    if G.tomLast and TomTom.RemoveWaypoint then pcall(TomTom.RemoveWaypoint, TomTom, G.tomLast) end
    G.tomLast = nil
    local ok, uid = pcall(TomTom.AddWaypoint, TomTom, s[3], s[4], s[5],
      { title = title or s[1], persistent = false, crazy = true, from = "Forever Armoury" })
    if ok and uid then G.tomLast = uid; return "tomtom" end
  end
  local M = C_Map
  if M and M.SetUserWaypoint and UiMapPoint and UiMapPoint.CreateFromCoordinates then
    if M.CanSetUserWaypointOnMap then
      local okC, can = pcall(M.CanSetUserWaypointOnMap, s[3])
      if okC and can == false then return nil end
    end
    local ok = pcall(function() M.SetUserWaypoint(UiMapPoint.CreateFromCoordinates(s[3], s[4], s[5])) end)
    if not ok then return nil end
    if M.HasUserWaypoint then
      local okH, has = pcall(M.HasUserWaypoint)
      if okH and has == false then return nil end   -- the game didn't take it
    end
    if C_SuperTrack and C_SuperTrack.SetSuperTrackedUserWaypoint then pcall(C_SuperTrack.SetSuperTrackedUserWaypoint, true) end
    return "map"
  end
  return nil
end

--[[ The way shown to the nearest of some NPCs, and a line in chat saying who, where and how far. what: "trainer",
     "vendor", "seller", for the line when there is nobody to show. True when somebody was marked. ]]
function G.Go(ids, what, count)
  local id, yards = G.Nearest(ids or {}, count)
  if not id then
    FA.Print("No " .. what .. " with a known spot for your side.")
    return false
  end
  local s = D.spots[id]
  local zone = G.ZoneName(s[3])
  local who = s[1] .. (zone and ", " .. zone or "")
  local at = math.floor(s[4] * 1000 + 0.5) / 10 .. ", " .. math.floor(s[5] * 1000 + 0.5) / 10
  local how = G.Mark(id, s[1])
  if not how then
    FA.Print(who .. ": at " .. at .. ".")
    return false
  end
  FA.Print(who .. " (" .. at .. "): " .. (how == "tomtom" and "TomTom points the way" or "marked on your map") ..
    (yards and ", " .. yards .. " yards" or "") .. ".")
  return true
end

local function spotsOf(t, out)
  local side = G.Side()
  if type(t) ~= "table" then return out end
  for _, list in ipairs({ t[side] or false, t.both or false }) do
    if list then for _, w in ipairs(list) do if w[3] and D.spots[w[3]] then out[#out + 1] = w[3] end end end
  end
  return out
end

--[[ Who to go to for a profession. The skill about to stop: whoever gives the next rank, its trainer (or one of a
     higher rank, who teaches it too), its book's seller or its quest's giver. Else, for recipes: the trainers of the
     rank the character has and of the higher ones. A rank had from a book or a quest has no trainer: its seller or
     giver is nobody to learn recipes from, nor anybody to go to for another rank. ]]
local function taught(t) return type(t) == "table" and not t.book and not t.quest end
function G.TrainerIds(key, skill, cap)
  local p, out = D.profs[key], {}
  if p.trainers.any then return spotsOf(p.trainers.any, out) end
  local rank = G.NextRank(key, skill, cap)
  if rank and rank.near then
    spotsOf(p.trainers[rank.name], out)
    if taught(p.trainers[rank.name]) then
      for _, r in ipairs(p.ranks) do
        if r[3] > rank.cap and taught(p.trainers[r[1]]) then spotsOf(p.trainers[r[1]], out) end
      end
    end
    return out
  end
  for _, r in ipairs(p.ranks) do
    if r[3] >= cap and taught(p.trainers[r[1]]) then spotsOf(p.trainers[r[1]], out) end
  end
  if #out == 0 then
    for _, r in ipairs(p.ranks) do
      if taught(p.trainers[r[1]]) then spotsOf(p.trainers[r[1]], out) end
    end
  end
  return out
end

--[[ Who a recipe is had from, of those with a spot: its pattern's sellers, or its quest giver. ]]
function G.SellerIds(r)
  local side, out = G.Side(), {}
  for _, s in ipairs(r.sold or {}) do
    if s[6] and D.spots[s[6]] and (s[3] == side or s[3] ~= "A" and s[3] ~= "H") then out[#out + 1] = s[6] end
  end
  if #out == 0 and r.at then spotsOf(r.at, out) end
  return out
end

--[[ The vendors selling a supply the profession's stretch is still short of, and how many of those supplies each
     sells: the one with the most is the one to go to. ]]
function G.ShopIds(key, skill, cap)
  local out, count, side = {}, {}, G.Side()
  for _, n in ipairs(G.NeedsOf(key, skill, cap)) do
    if n.short > 0 and n.vendor then
      for _, id in ipairs(D.shops[n.id] or {}) do
        local s = D.spots[id]
        if s and (s[2] == "N" or s[2] == side) then
          if not count[id] then count[id] = 0; out[#out + 1] = id end
          count[id] = count[id] + 1
        end
      end
    end
  end
  return out, count
end

function G.GoTrainer(key)
  local skill, cap = G.Skill(key)
  if not skill then return false end
  return G.Go(G.TrainerIds(key, skill, cap), "trainer")
end
function G.GoVendor(key)
  local skill, cap = G.Skill(key)
  if not skill then return false end
  local ids, count = G.ShopIds(key, skill, cap)
  if #ids == 0 then FA.Print("Nothing a vendor sells is missing for this stretch.") return false end
  return G.Go(ids, "vendor", count)
end
function G.GoSeller(r) return G.Go(G.SellerIds(r), "seller") end
--[[ The way to whoever gives the next rank: its trainer, its book's seller, its quest's giver. ]]
function G.GoRank(key)
  local skill, cap = G.Skill(key)
  local step = skill and G.RankStep(key, skill, cap)
  if not step then return false end
  return G.Go(step.ids, "trainer")
end

--[[ How a recipe is come by, in a line: a trainer's cost, the nearest seller of its pattern for the character's side,
     or that it drops. nil for one that comes with the profession. ]]
function G.Source(r)
  local side = G.Side()
  if r.sold then
    local best
    for _, s in ipairs(r.sold) do
      if s[3] == side or s[3] ~= "A" and s[3] ~= "H" then
        if not best or s[5] < best[5] or s[5] == best[5] and s[4] < best[4] then best = s end
      end
    end
    if best then
      return "Sold by " .. best[1] .. ", " .. best[2] .. " \194\183 " .. G.Money(best[4]) .. (best[5] == 1 and " \194\183 limited stock" or "")
    end
  end
  if r.at then
    local who = {}
    for _, list in ipairs({ r.at[side] or false, r.at.both or false }) do
      if list then for _, w in ipairs(list) do who[#who + 1] = w[2] .. ", " .. w[1] end end
    end
    if #who > 0 then return "From " .. table.concat(who, "; ", 1, math.min(#who, 2)) end
  end
  if r.src == "T" then
    if r.cost then return "Learn at " .. r.learn .. " from a trainer \194\183 " .. G.Money(r.cost) end
    return nil
  end
  if r.src == "Q" then return "From a quest" end
  if r.src == "D" or r.src == "F" or r.src == "V" then return "A drop: look in the auction house" end
  return nil
end

--[[ The rank after the one the character has: { name, from, cap, level, cost, book, can (the skill allows it), near (the
     skill is about to stop), where (a line: who teaches it, or the book or quest) }; nil at the last rank. ]]
function G.NextRank(key, skill, cap)
  local p, side = D.profs[key], G.Side()
  local rank
  for _, r in ipairs(p.ranks) do
    if r[3] > cap and (not rank or r[3] < rank[3]) then rank = r end
  end
  if not rank then return nil end
  local out = { name = rank[1], from = rank[2], cap = rank[3], level = rank[4] or 0, cost = rank[5] or 0, book = rank[6] and true or false,
                can = skill >= rank[2], near = skill >= cap - G.NEAR }
  local t = p.trainers[rank[1]] or p.trainers.any
  if type(t) == "table" then
    local who = {}
    for _, list in ipairs({ t[side] or false, t.both or false }) do
      if list then for _, w in ipairs(list) do who[#who + 1] = w end end
    end
    local said = {}
    if #who > 0 and #who <= 2 then
      for _, w in ipairs(who) do said[#said + 1] = w[2] .. ", " .. w[1] end
    else
      for i = 1, math.min(#who, 4) do said[#said + 1] = who[i][1] end
    end
    out.where = table.concat(said, #who <= 2 and "; " or ", ")
    if t.book then out.where = t.book .. (out.where ~= "" and " \194\183 " .. out.where or "") end
    if t.quest then out.where = "Quest: " .. t.quest .. (out.where ~= "" and " \194\183 " .. out.where or "") end
  end
  return out
end

--[[ The rank's own line: "Level 35 · 5g · Daryl Stack, Tarren Mill". ]]
--[[ The next rank as a step of the route, in a sentence: "Go to Doctor Herbert Halsey in Undercity and learn Expert
     Alchemy." Who: of those giving the rank to the character's side, the nearest with a known spot, else the first the
     data names. A rank had from a book is bought and read, one from a quest is done. A character too low in level or
     skill for it is told from when. nil at the last rank. { rank, text, sub (its cost), ids (who has a spot), stopped
     (the skill is at its cap: nothing more is gained until this is done), ready (it can be learned now) } ]]
function G.RankStep(key, skill, cap)
  local rank = G.NextRank(key, skill, cap)
  if not rank then return nil end
  local p, side = D.profs[key], G.Side()
  local t = p.trainers[rank.name] or p.trainers.any
  local rows, ids = {}, {}
  local function take(from)
    if type(from) ~= "table" then return end
    for _, list in ipairs({ from[side] or false, from.both or false }) do
      if list then
        for _, w in ipairs(list) do
          rows[#rows + 1] = w
          if w[3] and D.spots[w[3]] then ids[#ids + 1] = w[3] end
        end
      end
    end
  end
  take(t)
  -- a trainer of a higher rank teaches this one too
  if t ~= p.trainers.any and type(t) == "table" and not t.book and not t.quest then
    for _, r in ipairs(p.ranks) do
      local higher = p.trainers[r[1]]
      if r[3] > rank.cap and type(higher) == "table" and not higher.book and not higher.quest then take(higher) end
    end
  end
  local near = G.Nearest(ids)
  local who = rows[1]
  for _, w in ipairs(rows) do if near and w[3] == near then who = w; break end end
  local whom = who and (who[2] .. " in " .. who[1]) or nil
  local what = rank.name .. " " .. p.name
  local text
  if type(t) == "table" and t.book then
    text = "buy " .. t.book .. (whom and " from " .. whom or "") .. " and read it to learn " .. what
  elseif type(t) == "table" and t.quest then
    text = "do the quest " .. t.quest .. (whom and " from " .. whom or "") .. " to learn " .. what
  else
    text = "go to " .. (whom or "a " .. p.name .. " trainer") .. " and learn " .. what
  end
  local level = UnitLevel and tonumber(UnitLevel("player")) or nil
  local when = {}
  if level and rank.level > level then when[#when + 1] = "level " .. rank.level end
  if not rank.can then when[#when + 1] = "skill " .. rank.from end
  if #when > 0 then text = "At " .. table.concat(when, " and ") .. ", " .. text .. "."
  else text = text:sub(1, 1):upper() .. text:sub(2) .. "." end
  return { rank = rank, text = text, sub = rank.cost > 0 and G.Money(rank.cost) or "", ids = ids, stopped = skill >= cap,
           ready = #when == 0 }
end

function G.RankLine(rank)
  local said = {}
  if rank.level > 0 then said[#said + 1] = "Level " .. rank.level end
  if rank.cost > 0 then said[#said + 1] = G.Money(rank.cost) end
  if rank.where and rank.where ~= "" then said[#said + 1] = rank.where end
  return table.concat(said, " \194\183 ")
end

--[[ A step in words: its name ("Azure Silk Hood", or what to gather), how many to make from a skill, and where. ]]
function G.StepLine(key, st, skill)
  local r = G.Recipe(key, st.r)
  if r then
    local n = G.Crafts(r, math.max(st.from, skill), st.to)
    return r.name .. (n > 0 and " \195\151 " .. n or ""), r, n
  end
  return table.concat(st.what or {}, ", ")
end
function G.Where(st)
  if not st.where then return nil end
  local side, said = G.Side(), {}
  for _, list in ipairs({ st.where[side] or false, st.where.both or false }) do
    if list then for _, z in ipairs(list) do said[#said + 1] = z end end
  end
  return #said > 0 and table.concat(said, ", ") or nil
end

------------------------------------------------------------------------
-- at a trainer
------------------------------------------------------------------------
--[[ The route recipes of the character's professions still ahead, by name: { key, r, from }. A recipe a later step's
     material is made with (a bolt) counts as on the route. ]]
function G.Ahead()
  local out = {}
  for _, mine in ipairs(G.Mine()) do
    local p = D.profs[mine.key]
    local function add(r, from, depth)
      if not r or out[r.name] and out[r.name].from <= from then return end
      out[r.name] = { key = mine.key, r = r, from = from }
      if depth < 3 then
        for _, g in ipairs(r.reagents) do
          for _, m in ipairs(p.recipes) do if m.out == g[1] and m ~= r and not m.raw then add(m, from, depth + 1) end end
        end
      end
    end
    local goal = G.Goal(mine.key)
    for _, st in ipairs(G.Steps(mine.key)) do
      if st.r and st.to > mine.skill and (not goal or st.from < goal) then add(G.Recipe(mine.key, st.r), st.from, 0) end
    end
  end
  return out
end

--[[ The trainer who is open: now, the route's recipes to learn this minute { index, name, cost }, their cost, and later,
     the route's recipes this trainer teaches at a skill still to come { name, at }. marks[name] = "now" or "later".
     can and canCost: how many of now the character's money learns, as Learn would, and what those cost. ]]
function G.Trainer()
  local out = { now = {}, later = {}, cost = 0, marks = {}, can = 0, canCost = 0 }
  if not (GetNumTrainerServices and GetTrainerServiceInfo) then return out end
  local ahead = G.Ahead()
  for i = 1, GetNumTrainerServices() or 0 do
    local name, kind = GetTrainerServiceInfo(i)
    local on = name and ahead[name]
    if on and G.Knows(on.key, on.r) ~= true then
      if kind == "available" then
        local cost = GetTrainerServiceCost and tonumber((GetTrainerServiceCost(i))) or 0
        out.now[#out.now + 1] = { index = i, name = name, cost = cost }
        out.cost = out.cost + cost
        out.marks[name] = "now"
      elseif kind == "unavailable" then
        out.later[#out.later + 1] = { name = name, at = on.r.learn }
        out.marks[name] = "later"
      end
    end
  end
  table.sort(out.later, function(a, b) if a.at ~= b.at then return a.at < b.at end return a.name < b.name end)
  local purse = GetMoney and GetMoney() or 0
  for i = #out.now, 1, -1 do
    local s = out.now[i]
    if s.cost <= purse then purse = purse - s.cost; out.can = out.can + 1; out.canCost = out.canCost + s.cost end
  end
  return out
end

--[[ The next rank of the open trainer's profession, as the trainer has it: { index, name, kind, cost, can }. The game
     keeps it apart from the recipes, as the trainer's "step" (GetTrainerServiceStepIndex); kind is "available" once
     the character's level and skill allow it, can whether its money reaches too. nil at no trainer, at one with no
     rank left to teach the character, or in a game without that call. Learning is only ever done at the trainer:
     the game has no way to learn from afar. ]]
function G.RankHere()
  if not (GetTrainerServiceStepIndex and GetTrainerServiceInfo) then return nil end
  local ok, i = pcall(GetTrainerServiceStepIndex)
  i = ok and tonumber(i) or nil
  if not i or i < 1 or i > (GetNumTrainerServices and GetNumTrainerServices() or 0) then return nil end
  local name, kind = GetTrainerServiceInfo(i)
  if not name or (kind ~= "available" and kind ~= "unavailable") then return nil end
  local cost = GetTrainerServiceCost and tonumber((GetTrainerServiceCost(i))) or 0
  return { index = i, name = name, kind = kind, cost = cost, can = kind == "available" and cost <= (GetMoney and GetMoney() or 0) }
end
--[[ The click: that rank learned. Whether it was asked of the game. ]]
function G.LearnRank()
  local here = G.RankHere()
  if not (here and here.can and BuyTrainerService) then return false end
  BuyTrainerService(here.index)
  return true
end

--[[ Learns the route's recipes the trainer has for the character now, as far as its money goes. Returns how many. ]]
function G.Learn()
  if not BuyTrainerService then return 0 end
  local t, purse, n = G.Trainer(), GetMoney and GetMoney() or 0, 0
  for i = #t.now, 1, -1 do
    local s = t.now[i]
    if s.cost <= purse then
      BuyTrainerService(s.index)
      purse = purse - s.cost
      n = n + 1
    end
  end
  return n
end

------------------------------------------------------------------------
-- at a vendor
------------------------------------------------------------------------
--[[ What the vendor who is open sells for money alone: { [item id] = { at, per, price, stock } }, per being how many come
     for the price and stock -1 for no limit; nil away from one. ]]
function G.Wares()
  if not (MerchantFrame and MerchantFrame.IsShown and MerchantFrame:IsShown() and GetMerchantNumItems and GetMerchantItemID) then return nil end
  local wares, info = {}, C_MerchantFrame and C_MerchantFrame.GetItemInfo
  for i = 1, GetMerchantNumItems() or 0 do
    local id, price, per, stock, can, other = GetMerchantItemID(i), nil, nil, nil, nil, nil
    if info then
      local d = info(i)
      if d then price, per, stock, can, other = d.price, d.stackCount, d.numAvailable, d.isPurchasable, d.hasExtendedCost or d.currencyID end
    elseif GetMerchantItemInfo then
      local _, _, p, s, a, c, _, ext, cur = GetMerchantItemInfo(i)
      price, per, stock, can, other = p, s, a, c, ext or cur
    end
    if id and price and can ~= false and not other then
      wares[id] = { at = i, per = math.max(1, tonumber(per) or 1), price = price, stock = tonumber(stock) or -1 }
    end
  end
  return wares
end

-- what was just bought and isn't in the bags yet: { [id] = { n, at } }, so a second click doesn't buy it twice
local coming = {}
local function onTheWay(id)
  local c = coming[id]
  if not c then return 0 end
  if GetTime() - c.at > 3 or G.Have(id) >= c.was + c.n then coming[id] = nil; return 0 end
  return math.max(0, c.was + c.n - G.Have(id))
end

--[[ What to buy from the vendor who is open, for every profession of the character's as far as the reach goes:
       lines   { id, name, total, have, short, buy, cost, at, per, out }: a supply sold here, short what is still
               missing, buy what of it to buy in whole bundles of the vendor's (0 when nothing is, or the vendor has
               none left: out)
       cost    what the lot costs
       patterns { name, key, from, to, price, at, limited, alt, unsure }: a pattern sold here for a recipe ahead on a
               route as far as the lists look (and the step that begins where they end; never past a skill of the
               player's own to stop at), alt for one the route only names as an alternative, unsure while the
               profession's window hasn't been read and the recipe may be known already
       away    { name, short }: supplies a vendor sells, not this one
     nil away from a vendor. ]]
function G.Vendor()
  local wares = G.Wares()
  if not wares then return nil end
  local out = { lines = {}, cost = 0, patterns = {}, away = {} }
  local byId, order, stock = {}, {}, {}
  for _, mine in ipairs(G.Mine()) do
    local reach = G.BuyReach(mine.key, mine.skill, mine.cap)
    for _, n in ipairs(G.Needs(mine.key, mine.skill, reach, stock)) do
      if n.vendor or wares[n.id] then
        if not byId[n.id] then byId[n.id] = { id = n.id, name = n.name, total = 0, short = 0 }; order[#order + 1] = n.id end
        byId[n.id].total = byId[n.id].total + n.total
        byId[n.id].short = byId[n.id].short + n.short
      end
    end
    for _, st in ipairs(G.Steps(mine.key)) do
      local list = { st.r or false }
      for _, a in ipairs(st.alts or {}) do list[#list + 1] = a end
      for i, index in ipairs(list) do
        local r = G.Recipe(mine.key, index or nil)
        local goal = not G.Buy() and G.Goal(mine.key) or nil   -- the buying's own choice sets the player's skill aside
        local ahead = st.to > mine.skill and (goal and st.from < goal and goal > mine.skill or not goal and st.from <= reach)
        local w = r and r.pattern and ahead and wares[r.pattern]
        local knows = r and G.Knows(mine.key, r)
        if w and knows ~= true and G.Have(r.pattern) == 0 and onTheWay(r.pattern) == 0 then
          local seen
          for _, pat in ipairs(out.patterns) do if pat.id == r.pattern then seen = true end end
          if not seen then
            out.patterns[#out.patterns + 1] = { id = r.pattern, name = r.name, key = mine.key, from = st.from, to = st.to, price = w.price,
                                                at = w.at, limited = w.stock >= 0, alt = i > 1, unsure = knows == nil }
          end
        end
      end
    end
  end
  for _, id in ipairs(order) do
    local n, w = byId[id], wares[id]
    if w then
      local short = math.max(0, n.short - onTheWay(id))
      local times = math.ceil(short / w.per)
      if w.stock >= 0 then times = math.min(times, w.stock) end
      n.have, n.buy, n.cost, n.at, n.per = G.Have(id), times * w.per, times * w.price, w.at, w.per
      n.short, n.out = short, short > 0 and times == 0
      out.lines[#out.lines + 1] = n
      out.cost = out.cost + n.cost
    elseif n.short > 0 then
      out.away[#out.away + 1] = { name = n.name, short = n.short }
    end
  end
  return out
end

local function buyAt(at, id, n, per)
  if n <= 0 or GetMerchantItemID(at) ~= id then return end
  local most = GetMerchantItemMaxStack and tonumber(GetMerchantItemMaxStack(at)) or per
  most = math.max(per, math.floor(most / per) * per)
  coming[id] = { was = G.Have(id), n = n + onTheWay(id), at = GetTime() }
  while n > 0 do
    local k = math.min(n, most)
    BuyMerchantItem(at, k)
    n = n - k
  end
end

--[[ Buys what is missing of the supplies sold here, as far as the money goes, a line at a time from the top. Returns
     what was spent. ]]
function G.BuySupplies()
  local v = G.Vendor()
  if not v or not BuyMerchantItem then return 0 end
  local purse, spent = GetMoney and GetMoney() or 0, 0
  for _, n in ipairs(v.lines) do
    if n.buy > 0 then
      local each = n.cost / (n.buy / n.per)
      local times = math.min(n.buy / n.per, each > 0 and math.floor((purse - spent) / each) or n.buy / n.per)
      if times > 0 then
        buyAt(n.at, n.id, times * n.per, n.per)
        spent = spent + times * each
      end
    end
  end
  return spent
end

--[[ Buys the patterns sold here for the route's own recipes still ahead (an alternative's is yours to choose, and so
     is one that may be known already: unsure). Returns how many. ]]
function G.BuyPatterns()
  local v = G.Vendor()
  if not v or not BuyMerchantItem then return 0 end
  local purse, n = GetMoney and GetMoney() or 0, 0
  for _, pat in ipairs(v.patterns) do
    if not pat.alt and not pat.unsure and pat.price <= purse then
      buyAt(pat.at, pat.id, 1, 1)
      purse = purse - pat.price
      n = n + 1
    end
  end
  return n
end

------------------------------------------------------------------------
-- the list for the auction house
------------------------------------------------------------------------
--[[ What is still to get for a profession that no vendor always sells: { name, n }. ]]
function G.ToBuy(key, skill, cap)
  local out = {}
  for _, n in ipairs(G.NeedsOf(key, skill, cap)) do
    if n.short > 0 and not n.vendor then out[#out + 1] = { name = n.name, n = n.short } end
  end
  return out
end

--[[ The list as Auctionator imports it: Name^"Item";;;;;;;;;;;;;quantity^... ]]
function G.ListText(listName, list)
  local parts = { listName }
  for _, it in ipairs(list) do parts[#parts + 1] = '"' .. it.name .. '"' .. string.rep(";", 13) .. it.n end
  return table.concat(parts, "^")
end

--[[ Hands a profession's list to Auctionator as a shopping list of its own. Returns "made" and the list's name, "none"
     when nothing is missing, or "text" with the list as text to paste into Auctionator's import when it isn't there to
     take it. ]]
function G.SendList(key, skill, cap)
  local list = G.ToBuy(key, skill, cap)
  if #list == 0 then return "none" end
  local name = "Forever Armoury: " .. D.profs[key].name
  local api = Auctionator and Auctionator.API and Auctionator.API.v1
  if api and api.CreateShoppingList and api.ConvertToSearchString then
    local terms, ok = {}, true
    for _, it in ipairs(list) do
      local good, term = pcall(api.ConvertToSearchString, ADDON, { searchString = it.name, isExact = true, quantity = it.n })
      if good and type(term) == "string" then terms[#terms + 1] = term else ok = false end
    end
    if ok and pcall(api.CreateShoppingList, ADDON, name, terms) then return "made", name end
  end
  return "text", G.ListText(name, list)
end

------------------------------------------------------------------------
-- a word in chat as the skill rises
------------------------------------------------------------------------
local seen, said = {}, {}
--[[ Looks at the skills again. A rank about to stop the skill is said once a session; so is the next recipe on the route
     as a step ends, with how it is come by. ]]
function G.Watch(quiet)
  for _, mine in ipairs(G.Mine()) do
    local key, was = mine.key, seen[mine.key]
    seen[key] = mine.skill
    if not quiet and was and mine.skill > was then
      local name = D.profs[key].name
      local rank = G.NextRank(key, mine.skill, mine.cap)
      if rank and rank.near and not said[key .. rank.name] then
        said[key .. rank.name] = true
        FA.Print(name .. " stops at " .. mine.cap .. ". " .. (rank.book and "Next is " or "Learn ") .. rank.name ..
          (rank.can and "" or " from " .. rank.from) .. ": " .. G.RankLine(rank) .. ".")
      end
      local st, i = G.StepAt(key, mine.skill)
      local _, before = G.StepAt(key, was)
      if st and before and i ~= before and not said[key .. i] then
        said[key .. i] = true
        local line, r = G.StepLine(key, st, mine.skill)
        local how = r and G.Knows(key, r) ~= true and G.Source(r) or (not r and G.Where(st)) or nil
        FA.Print(name .. " " .. mine.skill .. ": next on your route, " .. line .. "." .. (how and " " .. how .. "." or ""))
      end
    end
  end
end

------------------------------------------------------------------------
-- the part's switch
------------------------------------------------------------------------
local EVENTS = { "SKILL_LINES_CHANGED", "TRADE_SKILL_SHOW", "TRADE_SKILL_LIST_UPDATE", "TRADE_SKILL_CLOSE", "NEW_RECIPE_LEARNED",
  "TRAINER_SHOW", "TRAINER_UPDATE", "TRAINER_CLOSED", "MERCHANT_SHOW", "MERCHANT_UPDATE", "MERCHANT_CLOSED", "BAG_UPDATE_DELAYED",
  "PLAYER_MONEY", "UPDATE_TRADESKILL_CAST_STOPPED" }
local frame, hearing, pending

--[[ The windows drawn again, once a frame however many events came. ]]
function G.Changed()
  if pending or not FA.RefreshProfGuide then return end
  if not (C_Timer and C_Timer.After) then FA.RefreshProfGuide() return end
  pending = true
  C_Timer.After(0, function() pending = false; if FA.RefreshProfGuide then FA.RefreshProfGuide() end end)
end

local function heard(_, event)
  if event == "TRADE_SKILL_SHOW" or event == "TRADE_SKILL_LIST_UPDATE" or event == "NEW_RECIPE_LEARNED" then G.ReadKnown() end
  if event == "SKILL_LINES_CHANGED" then G.Watch(); G.CraftWatch() end
  if event == "TRADE_SKILL_CLOSE" or event == "UPDATE_TRADESKILL_CAST_STOPPED" then G.CraftEnd() end
  G.Changed()
end

--[[ The part on or off, as its switch says: on, it hears the game; off, it hears nothing and its windows are away. ]]
function G.Sync()
  local on = FA.PartOn("prof")
  if on and not hearing then
    frame = frame or CreateFrame("Frame")
    for _, e in ipairs(EVENTS) do pcall(frame.RegisterEvent, frame, e) end
    frame:SetScript("OnEvent", heard)
    hearing = true
    G.Watch(true)
    -- recipes and trainers' lists are matched by their English names
    local locale = GetLocale and GetLocale()
    if type(locale) == "string" and not locale:match("^en") and not G.toldLocale then
      G.toldLocale = true
      FA.Print("The Profession Guide knows recipes by their English names: on this client its trainer marks, Craft button and pattern checks will not work.")
    end
  elseif not on and hearing then
    for _, e in ipairs(EVENTS) do pcall(frame.UnregisterEvent, frame, e) end
    hearing = false
  end
  if FA.RefreshProfGuide then FA.RefreshProfGuide() end
end
function G.Login() G.Sync() end

--[[ /fa prof: the window of every profession, or a word. ]]
function G.Command(rest)
  rest = (rest or ""):lower()
  local buy = rest:match("^buy%s+(%a+)$")
  if buy == "step" or buy == "rank" or buy == "all" or buy == "route" then
    G.SetBuy(buy)
    FA.Print("At a vendor the Profession Guide buys " .. (buy == "step" and "to the end of the step" or buy == "rank" and "to your rank's cap"
      or buy == "all" and "to 300" or "as far as your route's lists look") .. ".")
    return
  end
  if rest == "step" or rest == "rank" or rest == "all" then
    G.SetReach(rest)
    FA.Print("The Profession Guide's lists look " .. (rest == "step" and "to the end of the step" or rest == "rank" and "to your rank's cap" or "to 300") .. ".")
  elseif rest:match("^(.-)%s+(%S+)$") and G.Named((rest:match("^(.-)%s+%S+$"))) then
    local key, to = G.Named((rest:match("^(.-)%s+%S+$"))), rest:match("(%S+)$")
    local name = D.profs[key].name
    if tonumber(to) and tonumber(to) >= 1 then
      G.SetGoal(key, to)
      FA.Print(name .. ": the lists look up to " .. G.Goal(key) .. ".")
    elseif to == "clear" or to == "none" then
      G.SetGoal(key, nil)
      FA.Print(name .. ": no skill of your own to stop at.")
    else
      FA.Print("/fa prof " .. key .. " 230 sets the skill " .. name .. "'s lists look up to; /fa prof " .. key .. " clear takes it away.")
    end
  elseif G.Named(rest) then
    local key = G.Named(rest)
    FA.Print("/fa prof " .. key .. " 230 sets the skill " .. D.profs[key].name .. "'s lists look up to; /fa prof trainer " .. key ..
      " and /fa prof vendor " .. key .. " show the way to one.")
  elseif rest:match("^trainers?%f[%A]") or rest:match("^vendors?%f[%A]") then
    local what, name = rest:match("^(%a+)%s*(.-)$")
    what = what:gsub("s$", "")
    local key = G.Named(name)
    if not key then
      local mine = G.Mine()
      if name == "" and #mine == 1 then key = mine[1].key end
    end
    if not key or not G.Skill(key) then
      FA.Print("/fa prof " .. what .. " tailoring  the way to the nearest " .. what .. " for one of your professions")
    elseif what == "trainer" then G.GoTrainer(key) else G.GoVendor(key) end
  elseif rest == "help" then
    FA.Print("/fa prof  the Professions window: the next step of each of your professions")
    FA.Print("/fa prof step | rank | all  how far ahead the lists of materials look")
    FA.Print("/fa prof tailoring 230  a skill of your own for one profession's lists to stop at; clear takes it away")
    FA.Print("/fa prof trainer tailoring | vendor tailoring  the way to the nearest trainer, or vendor of what is missing")
    FA.Print("/fa prof on | off  the Profession Guide part")
    FA.Print("Routes after the WoW Forever guides of " .. D.credit .. ".")
  elseif FA.ToggleProfGuide then
    FA.ToggleProfGuide()
  end
end
