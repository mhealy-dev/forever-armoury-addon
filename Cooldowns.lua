--[[ Forever Armoury: the Profession Cooldowns part. The long cooldowns of every character of the account, written down as each
     one plays and read back on any of them: a transmute, Mooncloth, a Salt Shaker. CooldownsUI.lua is the window.

     What is looked for: the profession recipes of Data/Cooldowns.lua (the client's own table of them, an hour or more),
     the items it lists, and any item carried or worn whose cooldown is three hours or more. The game tells a cooldown
     as a start and a length on its own clock, which starts again with the game; it is kept as the moment it ends by the
     server's clock, so it reads the same on every character and after a restart.

     A recipe is listed once the character is seen to know it (the game's word, or the profession window's) or once it
     is seen cooling; from then on it is there, Ready or with its time left. A cooldown is only ever moved by the game
     saying it is running: a moment when the game says nothing, at login, takes nothing away.

     Saved for the account, FA.db.cooldowns:
       chars[<Name-Realm>] = { class = "MAGE", cds = { [<key>] = { ready = <server time it ends, 0 for never used>,
                               secs = <its length as the game told it>, name = <an item's name> } },
                               off = { [<kind>] = true },
                               used = { [<group>] = { spell = <the one of it cast last>, at = <server time> } } }
       skip = { [<kind>] = true }   the cooldowns switched off for every character
       at = { x, y }          where the window was put
     A key is "s" and a spell's id, or "i" and an item's. off: the rows of a character the player hid. A kind is a
     key, or "g" and the group of recipes that share one cooldown (the transmutes).

     A recipe stays once seen: the game has no sure word that a character lost it. An item goes when it is no longer
     carried and its cooldown is over. ]]
local _, FA = ...
local C = {}
FA.Cooldowns = C

C.ITEM_MIN = 3 * 3600        -- an item not in the list is kept from this long a cooldown
local LISTED_MIN = 600       -- a listed one from this: under it the cooldown is another item's, shared
local WRAP = 4294967.296     -- the game's clock in a cooldown's start wraps at 2^32 ms

local BY = {}
for _, s in ipairs(FA.CooldownSpells or {}) do BY["s" .. s.spell] = s end
for _, i in ipairs(FA.CooldownItems or {}) do BY["i" .. i.item] = i end

function C.Now() return GetServerTime and GetServerTime() or time() end

function C.Char()
  local name = UnitName and UnitName("player") or "?"
  local realm = GetRealmName and GetRealmName() or ""
  return realm ~= "" and (name .. "-" .. realm) or name
end

local function saved()
  local db = FA.db
  if type(db.cooldowns) ~= "table" then db.cooldowns = {} end
  if type(db.cooldowns.chars) ~= "table" then db.cooldowns.chars = {} end
  return db.cooldowns
end
C.Saved = saved

--[[ The saved cooldowns, with anything that isn't one dropped (a hand edit, a file cut short). ]]
function C.Init()
  local chars = saved().chars
  if type(saved().skip) ~= "table" then saved().skip = nil end
  for name, rec in pairs(chars) do
    if type(name) ~= "string" or type(rec) ~= "table" or type(rec.cds) ~= "table" then chars[name] = nil
    else
      if type(rec.off) ~= "table" then rec.off = nil end
      if type(rec.used) ~= "table" then rec.used = nil end
      for group, u in pairs(rec.used or {}) do
        if type(u) ~= "table" or type(u.spell) ~= "number" or type(u.at) ~= "number" then rec.used[group] = nil end
      end
      for key, cd in pairs(rec.cds) do
        if type(key) ~= "string" or not key:find("^[si]%d+$") or type(cd) ~= "table" or type(cd.ready) ~= "number"
           or key:sub(1, 1) == "s" and not BY[key]   -- a spell the list no longer has
           or cd.secs ~= nil and type(cd.secs) ~= "number" then rec.cds[key] = nil
        elseif cd.name ~= nil and type(cd.name) ~= "string" then cd.name = nil end
      end
    end
  end
end

local function me()
  local chars, name = saved().chars, C.Char()
  if type(chars[name]) ~= "table" then chars[name] = { cds = {} } end
  local rec = chars[name]
  rec.class = UnitClass and select(2, UnitClass("player")) or rec.class
  return rec
end

--[[ The seconds a cooldown has left and its length, from the start and length the game gives, or nil when it isn't
     running. In a fight the game may hand out numbers an addon can't read: any error is a nil. ]]
local function left(start, length, least)
  local ok, rest, long = pcall(function()
    if type(start) ~= "number" or type(length) ~= "number" or length < least then return nil end
    local now = GetTime()
    -- the start is told on a clock that wraps at 2^32 ms: the turn of it that has the cooldown running now
    local turns = math.floor(now / WRAP)
    for _, k in ipairs({ 0, -1, turns, turns - 1 }) do
      local rest = start + k * WRAP + length - now
      if rest > 1 and rest <= length + 5 then return rest, length end
    end
    return nil
  end)
  if ok then return rest, long end
end
C.Left = left

local function spellLeft(id)
  local start, length
  if C_Spell and C_Spell.GetSpellCooldown then
    local ok, info = pcall(C_Spell.GetSpellCooldown, id)
    if ok and type(info) == "table" then start, length = info.startTime, info.duration end
  elseif GetSpellCooldown then
    local ok, s, l = pcall(GetSpellCooldown, id)
    if ok then start, length = s, l end
  end
  return left(start, length, 60)
end

--[[ A recipe as the profession window has it: whether it is learned, and the seconds its cooldown has left. The
     window answers for the character's own recipes, whichever profession is open; nil when it doesn't answer. ]]
local function recipe(id)
  local T = C_TradeSkillUI
  if not (T and T.GetRecipeInfo) then return nil end
  if T.IsTradeSkillLinked and T.IsTradeSkillLinked() or T.IsTradeSkillGuild and T.IsTradeSkillGuild() then return nil end   -- somebody else's
  local ok, info = pcall(T.GetRecipeInfo, id)
  if not (ok and type(info) == "table" and info.learned == true) then return nil end
  local rest
  if T.GetRecipeCooldown then
    local ok2, secs = pcall(T.GetRecipeCooldown, id)
    if ok2 and type(secs) == "number" and secs > 1 then rest = secs end
  end
  return true, rest
end

local function knows(id)
  for _, ask in ipairs({ IsPlayerSpell or false, C_SpellBook and C_SpellBook.IsSpellKnown or false, IsSpellKnown or false }) do
    if ask then
      local ok, yes = pcall(ask, id)
      if ok and yes == true then return true end
    end
  end
  return false
end

local function itemLeft(id)
  local get = C_Item and C_Item.GetItemCooldown or C_Container and C_Container.GetItemCooldown or GetItemCooldown
  if not get then return nil end
  local ok, start, length, enabled = pcall(get, id)
  if not ok or enabled == 0 or enabled == false then return nil end
  return left(start, length, 60)
end

-- every item carried or worn, once each
local function carried()
  local ids, seen = {}, {}
  local function add(id) if type(id) == "number" and not seen[id] then seen[id] = true; ids[#ids + 1] = id end end
  local B = C_Container
  if B and B.GetContainerNumSlots and B.GetContainerItemID then
    for bag = 0, 4 do
      local ok, n = pcall(B.GetContainerNumSlots, bag)
      for slot = 1, ok and tonumber(n) or 0 do
        local ok2, id = pcall(B.GetContainerItemID, bag, slot)
        if ok2 then add(id) end
      end
    end
  end
  if GetInventoryItemID then
    for slot = 1, 19 do
      local ok, id = pcall(GetInventoryItemID, "player", slot)
      if ok then add(id) end
    end
  end
  return ids
end

local function itemName(id)
  local get = C_Item and C_Item.GetItemInfo or GetItemInfo
  local ok, name = pcall(get or function() end, id)
  return ok and type(name) == "string" and name ~= "" and name or nil
end

--[[ Reads the character's cooldowns from the game and writes down what changed. Says whether anything did. ]]
function C.Scan()
  if not (FA.db and FA.PartOn("cooldowns")) then return false end
  if InCombatLockdown and InCombatLockdown() then return false end
  local rec, now, changed = me(), C.Now(), false
  -- rest: the seconds left, nil for one that is known and isn't running
  local function seen(key, rest, secs)
    local cd = rec.cds[key]
    if not cd then cd = { ready = 0 }; rec.cds[key] = cd; changed = true end
    if rest then
      local ready = math.floor(now + rest + 0.5)
      if math.abs(cd.ready - ready) > 2 then
        cd.ready = ready; changed = true
        cd.secs = nil   -- another cooldown than the one its length was told for
      end
      if secs then cd.secs = math.floor(secs + 0.5) end
    end
    return cd
  end
  for _, s in ipairs(FA.CooldownSpells or {}) do
    local key = "s" .. s.spell
    local rest, secs = spellLeft(s.spell)
    local learned, shown = recipe(s.spell)
    if not rest and shown then rest = shown end
    if rest then seen(key, rest, secs)
    elseif learned or (not rec.cds[key] and knows(s.spell)) then seen(key) end
  end
  local ids, have = carried(), {}
  for _, id in ipairs(ids) do
    local key = "i" .. id
    have[key] = true
    local rest, secs = itemLeft(id)
    local listed = BY[key]
    if rest and secs < (listed and LISTED_MIN or C.ITEM_MIN) then rest = nil end
    if rest or listed then
      local cd = seen(key, rest, secs)
      cd.name = itemName(id) or cd.name
    end
  end
  -- an item no longer carried, its cooldown over: there is nothing to wait for and nothing to use
  if #ids > 0 then
    for key, cd in pairs(rec.cds) do
      if key:sub(1, 1) == "i" and not have[key] and cd.ready <= now then rec.cds[key] = nil; changed = true end
    end
  end
  if changed and FA.RefreshCooldowns then FA.RefreshCooldowns() end
  return changed
end

------------------------------------------------------------------------
-- read back
------------------------------------------------------------------------
--[[ A stretch of time in two parts at most: 2d 4h, 3h 12m, 12m, 45s. ]]
function C.Span(secs)
  secs = math.max(0, math.floor(secs + 0.5))
  local d, h, m = math.floor(secs / 86400), math.floor(secs % 86400 / 3600), math.floor(secs % 3600 / 60)
  if d > 0 then return h > 0 and (d .. "d " .. h .. "h") or (d .. "d") end
  if h > 0 then return m > 0 and (h .. "h " .. m .. "m") or (h .. "h") end
  if m > 0 then return m .. "m" end
  return secs .. "s"
end

local function spellName(id)
  local ok, name = pcall(C_Spell and C_Spell.GetSpellName or GetSpellInfo or function() end, id)
  return ok and type(name) == "string" and name ~= "" and name or nil
end

--[[ A character as a row names it: without its realm on the realm you are on. ]]
function C.ShortName(char)
  local name, realm = tostring(char):match("^(.-)%-(.+)$")
  if name and realm == (GetRealmName and GetRealmName() or "") then return name end
  return tostring(char)
end

--[[ What a cooldown is switched off by, for every character: its key, or its group's for recipes that share one. ]]
local function kind(key)
  local d = BY[key]
  return d and d.group and ("g" .. d.skill .. ":" .. d.group) or key
end
C.Kind = kind

--[[ The recipe a group's row is named by: the one the character was heard to cast last, when it is in the row and the
     row's cooldown began with that cast (or is over); else, with the cooldown's length told by the game, the only one
     of the row that long; else nil, and the row has the group's name. ]]
local function usedOf(rec, g)
  local u = rec.used and rec.used[g.group]
  local d = type(u) == "table" and BY["s" .. tostring(u.spell)] or nil
  if d then
    for _, key in ipairs(g.keys) do
      if key == "s" .. u.spell and (g.left == 0 or math.abs(g.ready - (g.told or d.secs) - u.at) <= 120) then return u.spell end
    end
  end
  if g.left == 0 or not g.told then return nil end
  local n, only = 0, nil
  for _, key in ipairs(g.keys) do
    if math.abs(BY[key].secs - g.told) <= 5 then n = n + 1; only = tonumber(key:sub(2)) end
  end
  return n == 1 and only or nil
end

--[[ Every cooldown of every character as rows, the ready ones first and then the soonest:
       { char, class, name, id, kind = "spell" or "item", left = seconds (0: ready), ready, secs, keys, n,
         shared = the group's name for a row of several recipes }
     Recipes of one group that end together (the transmutes) are one row, named by the recipe that was used, or by
     what their names share when that isn't known. ]]
function C.Rows()
  local now, rows = C.Now(), {}
  local skip = saved().skip or {}
  for char, rec in pairs(saved().chars) do
    local keys, groups = {}, {}
    for key in pairs(rec.cds) do
      local k = kind(key)
      if not (rec.off and (rec.off[key] or rec.off[k])) and not skip[k] then keys[#keys + 1] = key end
    end
    table.sort(keys, function(a, b) return (tonumber(a:sub(2)) or 0) < (tonumber(b:sub(2)) or 0) end)
    for _, key in ipairs(keys) do
      local cd, d = rec.cds[key], BY[key]
      local rest = math.max(0, cd.ready - now)
      local group = d and d.group and (d.skill .. ":" .. d.group) or nil
      local row
      for _, g in ipairs(group and groups or {}) do
        if g.group == group and (g.left == 0 and rest == 0 or math.abs(g.ready - cd.ready) <= 5) then row = g break end
      end
      if row then
        row.keys[#row.keys + 1] = key; row.n = row.n + 1
      else
        local id = tonumber(key:sub(2))
        row = { char = char, class = rec.class, id = id, kind = key:sub(1, 1) == "s" and "spell" or "item", key = key, keys = { key }, n = 1,
                left = rest, ready = cd.ready, secs = cd.secs or d and d.secs, told = cd.secs, group = group }
        if row.kind == "spell" then row.name = spellName(id) or d and d.name or ("Spell " .. id)
        else row.name = cd.name or itemName(id) or d and d.name or ("Item " .. id) end
        rows[#rows + 1] = row
        if group then groups[#groups + 1] = row end
      end
    end
    for _, g in ipairs(groups) do
      if g.n > 1 then
        local by = usedOf(rec, g)
        g.shared = BY[g.key].group
        if by then g.id = by; g.name = spellName(by) or BY["s" .. by].name; g.secs = g.told or BY["s" .. by].secs
        else g.name = g.shared; g.secs = g.told end
      end
    end
  end
  table.sort(rows, function(a, b)
    if (a.left == 0) ~= (b.left == 0) then return a.left == 0 end
    if a.left ~= b.left then return a.left < b.left end
    if a.char ~= b.char then return a.char < b.char end
    return a.name < b.name
  end)
  return rows
end

--[[ How many are ready, how many there are, and the next to come ready. ]]
function C.Summary()
  local ready, coming = 0, nil
  local rows = C.Rows()
  for _, r in ipairs(rows) do
    if r.left == 0 then ready = ready + 1 elseif not coming then coming = r end
  end
  return ready, #rows, coming
end

--[[ A row hidden for its character: the player has no use for it there. A group's row hides the group, so a recipe of
     it learned later stays hidden with the rest. ]]
function C.Hide(row)
  local rec = saved().chars[row.char]
  if not rec then return end
  rec.off = type(rec.off) == "table" and rec.off or {}
  for _, key in ipairs(row.keys) do rec.off[kind(key)] = true end
  if FA.RefreshCooldowns then FA.RefreshCooldowns() end
end

-- how many of the characters' own lines are hidden (a group is one; one switched off as well isn't counted twice);
-- and every one shown again
function C.Hidden()
  local n, skip = 0, saved().skip or {}
  for _, rec in pairs(saved().chars) do
    local had = {}
    for key in pairs(rec.cds) do
      local k = kind(key)
      if rec.off and (rec.off[key] or rec.off[k]) and not skip[k] and not had[k] then had[k] = true; n = n + 1 end
    end
  end
  return n
end
function C.ShowHidden()
  for _, rec in pairs(saved().chars) do rec.off = nil end
  if FA.RefreshCooldowns then FA.RefreshCooldowns() end
end

--[[ Every kind of cooldown any character has, by name, for the window's Choose list:
       { kind, name, id, type = "spell" or "item", off = switched off, chars = how many have it, shared = a group } ]]
function C.Kinds()
  local skip, by, list = saved().skip or {}, {}, {}
  for _, rec in pairs(saved().chars) do
    local had = {}
    for key, cd in pairs(rec.cds) do
      local k, d, id = kind(key), BY[key], tonumber(key:sub(2))
      local e = by[k]
      if not e then
        e = { kind = k, id = id, type = key:sub(1, 1) == "s" and "spell" or "item", off = skip[k] == true, chars = 0, shared = k ~= key }
        if k ~= key then e.name = d.group
        elseif e.type == "spell" then e.name = spellName(id) or d and d.name or ("Spell " .. id)
        else e.name = cd.name or itemName(id) or d and d.name or ("Item " .. id) end
        by[k] = e; list[#list + 1] = e
      end
      if k ~= key and id < e.id then e.id = id end
      if not had[k] then had[k] = true; e.chars = e.chars + 1 end
    end
  end
  table.sort(list, function(a, b) if a.name ~= b.name then return a.name < b.name end return a.kind < b.kind end)
  return list
end

--[[ A kind of cooldown switched off for every character, or on again. It is still written down while it is off. ]]
function C.SetKind(k, on)
  local s = saved()
  s.skip = type(s.skip) == "table" and s.skip or {}
  s.skip[k] = (not on) and true or nil
  if next(s.skip) == nil then s.skip = nil end
  if FA.RefreshCooldowns then FA.RefreshCooldowns() end
end

-- how many kinds are switched off
function C.Skipped()
  local n = 0
  for _, e in ipairs(C.Kinds()) do if e.off then n = n + 1 end end
  return n
end

function C.ShowAll()
  saved().skip = nil
  C.ShowHidden()
end

--[[ A character taken out, by its name with or without the realm, whatever the case: the name it had, or nil; and,
     for a name without its realm that several characters have, nil and their names. ]]
function C.Forget(name)
  local want = tostring(name or ""):lower()
  if want == "" then return nil end
  local chars, exact, bare = saved().chars, nil, {}
  for char in pairs(chars) do
    local l = char:lower()
    if l == want then exact = char elseif l:match("^(.-)%-") == want then bare[#bare + 1] = char end
  end
  local gone = exact or #bare == 1 and bare[1] or nil
  if not gone then
    table.sort(bare)
    return nil, #bare > 1 and bare or nil
  end
  chars[gone] = nil
  if FA.RefreshCooldowns then FA.RefreshCooldowns() end
  return gone
end

------------------------------------------------------------------------
-- the game's events, heard only while the part is on
------------------------------------------------------------------------
local EVENTS = { "SPELL_UPDATE_COOLDOWN", "BAG_UPDATE_COOLDOWN", "TRADE_SKILL_SHOW", "TRADE_SKILL_LIST_UPDATE", "NEW_RECIPE_LEARNED",
  "PLAYER_ENTERING_WORLD", "PLAYER_REGEN_ENABLED", "UNIT_SPELLCAST_SUCCEEDED" }
local ears, waiting

--[[ A cast of the player's that worked: for a recipe of a group, which one it was, so the group's line can say. ]]
local function cast(unit, spell)
  local ok, mine = pcall(function()
    if unit ~= "player" then return false end
    local d = BY["s" .. spell]
    if d and d.group then
      local rec = me()
      rec.used = type(rec.used) == "table" and rec.used or {}
      rec.used[d.skill .. ":" .. d.group] = { spell = spell, at = C.Now() }
    end
    return true
  end)
  return ok and mine == true
end

-- one reading a second however many events come
function C.Soon(wait)
  if waiting then return end
  if not (C_Timer and C_Timer.After) then C.Scan() return end
  waiting = true
  C_Timer.After(wait or 1, function() waiting = false; C.Scan() end)
end

function C.Sync()
  local on = FA.db ~= nil and FA.PartOn("cooldowns")
  if on and not ears then
    ears = CreateFrame("Frame")
    ears:SetScript("OnEvent", function(_, event, unit, _, spell)
      if event == "UNIT_SPELLCAST_SUCCEEDED" and not cast(unit, spell) then return end   -- somebody else's
      C.Soon()
    end)
  end
  if ears and ears.on ~= on then
    ears.on = on
    if on then
      for _, e in ipairs(EVENTS) do pcall(ears.RegisterEvent, ears, e) end   -- a name this game lacks is not heard
      C.Soon()
    else
      ears:UnregisterAllEvents()
    end
  end
  if FA.RefreshCooldowns then FA.RefreshCooldowns() end
end

function C.Login()
  C.Init()
  C.Sync()
end

--[[ /fa cooldowns ... ]]
function C.Command(rest)
  local cmd, arg = tostring(rest or ""):match("^%s*(%S*)%s*(.-)%s*$")
  cmd = cmd:lower()
  if cmd == "" then
    if FA.ToggleCooldowns then FA.ToggleCooldowns() end
  elseif cmd == "list" then
    C.Scan()
    local rows = C.Rows()
    if #rows == 0 then FA.Print("No cooldowns seen yet. Each character is read when you log in on it.") end
    for _, r in ipairs(rows) do
      FA.Print(FA.Esc(r.name) .. ", " .. FA.Esc(C.ShortName(r.char)) .. ": " .. (r.left == 0 and "Ready" or C.Span(r.left)))
    end
  elseif cmd == "forget" then
    local gone, several = C.Forget(arg)
    FA.Print(gone and (FA.Esc(gone) .. " is out of the cooldowns. It comes back when you log in on it.")
      or several and ("More than one " .. FA.Esc(arg) .. ": say which, " .. FA.Esc(table.concat(several, " or ")) .. ".")
      or arg == "" and "/fa cooldowns forget <character> takes a character out." or ("No character " .. FA.Esc(arg) .. " in the cooldowns."))
  elseif cmd == "showall" or cmd == "reset" then
    C.ShowAll()
    FA.Print("Every cooldown hidden or switched off is shown again.")
  else
    FA.Print("/fa cooldowns  the window: every character's long cooldowns")
    FA.Print("/fa cooldowns on|off  the Profession Cooldowns part")
    FA.Print("/fa cooldowns list  the same in the chat")
    FA.Print("/fa cooldowns showall  everything hidden or switched off, shown again")
    FA.Print("/fa cooldowns forget <character>  a character taken out")
  end
end
