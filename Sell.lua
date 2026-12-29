--[[ Sell: what is in the bags priced against the cheapest auction and posted a click at a time (FA.Sell). A part of
     its own (FA.PartOn("sell")), off until it is turned on: /fa sell on, or the options page.

     With the auction house open, the Post tab lists what the bags hold that can be sold, less what the filters leave
     out. Check prices asks the house for each item's auctions, one search a second (the game allows 100 a minute).
     Each item then gets a price from its rule: under the lowest of somebody else's, never under its floor. Post puts
     up the next one. The game takes a post, and a cancel, only from a click or a key press of the player's own, so
     every auction is a click: the part decides only what the next click does.

     The game's auction house here is the one of C_AuctionHouse: things that stack are sold by the piece at one price
     each (PostCommodity), the rest one by one (PostItem). There are no stacks to size.

     Nothing in this file acts when it is loaded, and nothing is heard until the part is on and the auction house has
     been opened (Sell.Hook).

     Saved in ForeverArmouryDB.sell, for the account:
       rule    the price rule for everything no list has its own for (the fields of Sell.DEFAULT)
       ask     a price under this many hundredths of the item's usual price is asked about first (0: never)
       lists   { { name, items = { [item id] = true }, rule = { the fields this list sets itself } }, ... }
       never   { [item id] = true } never offered, on any character
       neverCh { ["Name-Realm"] = { [item id] = true } } never offered on that character
       quick   { grey = false, junk = true (grey is the player's own choice), sets = true, kinds = { [item class] = true } } what the quick filters leave out
       skips   { { k = a figure, op = "over" or "under", val = number }, ... } the player's own rules
       view    the tab's page last open
       cancelKey  the key that cancels the next undercut auction: "CWHEEL" for the wheel with Ctrl held, a key's name, nil
       key     the key that clicks Post (and Cancel) while its page is up: "SWHEEL" for the mouse wheel either way with
               Shift held, "WHEEL" for the wheel alone, a key's name as the game binds it ("F", "ALT-Q"), nil for none
       only    the list the Sell and Undercut pages are narrowed to: a list's name, "" for what is in no list, nil for everything
     The usual price of an item is the middle one of the lowest prices seen a day over the last 14 days, from the
     Ledger's prices (ForeverArmouryDB.ledger.prices), which this part adds to when the Ledger is off. ]]

local _, FA = ...
local Sell = {}
FA.Sell = Sell
local Ledger = FA.Ledger

Sell.GAP = 0.1          -- how often a check looks whether the answer is in, and the next search can go
Sell.THINK = 0.5        -- after a yes to a price far under the usual: the same flick of the wheel doesn't post it too
Sell.ANSWER = 4           -- a search unanswered this long was dropped: it is sent once more
Sell.FRESH = 300        -- Sell.Check(false) leaves a price checked this lately alone (the page itself asks only when Check prices is clicked)
Sell.LEFT = 30          -- a piece gone from the bags within this long of its item's post went up with it
Sell.STAY = 6           -- a post still all in the bags this long after was not put up: it is offered again
Sell.OLD = 900          -- a price checked longer ago than this is not acted on: not posted under, not cancelled for
Sell.BUSY = 3           -- the game busy (taking no requests) for longer than this no longer holds a post or a cancel back
Sell.HOLD = 2.5         -- a click of Post while the auctions are being checked holds that check back this long
Sell.WAIT = 2           -- after a post or a cancel, the next click waits this long for the game's answer
Sell.USUAL_DAYS = 14
Sell.HOURS = { 2, 8, 24 }   -- what Forever's auction house offers; the game takes the place in this list
Sell.MAX_LISTS, Sell.MAX_SKIPS = 12, 6

--[[ The price rule. cut: "one" (a copper under), "amount" (cutAmount copper under), "pct" (cutPct hundredths under) or
     "match" (the lowest price itself: posted after it, the auction is sold before it).
     floor: "none", "fixed" (floorFixed copper), "vendor" (the vendor's price and floorVendor hundredths more) or
     "usual" (floorUsual hundredths of the usual price). under, when the lowest is below the floor: "hold", "floor" or
     "usual". alone, when nobody else sells it: "usual" (aloneUsual hundredths of the usual price) or "fixed"
     (aloneFixed copper). suggest: with nobody selling it and no price history, it goes up at the price the game's own
     Sell page suggests (Sell.Suggested) rather than being held. own: the account's other characters' auctions are matched, not undercut. bait: the first
     this many items for sale are passed over. hours: 1, 2 or 3 of Sell.HOURS. keep: this many stay in the bags.
     most: no more than this many are up at once, counting the character's auctions of it that are up already (0: no limit). ]]
Sell.DEFAULT = { cut = "one", cutAmount = 100, cutPct = 1, floor = "vendor", floorFixed = 0, floorVendor = 10, floorUsual = 60,
  under = "hold", alone = "usual", aloneUsual = 100, aloneFixed = 0, suggest = true, own = true, bait = 1, hours = 3, keep = 0, most = 0,
  tries = 0,    -- tries: what has run out unsold this many times is posted no more (0: no limit): each piece of gear by itself, what is sold by the piece since one of it last sold
  --[[ The cancel rule, of the same rule: when an auction that is undercut is offered for cancelling. cAhead: "any",
       or "more" (only with more than cAheadN of other sellers' items ahead of it). cGap: "any", "pct" (only when the
       lowest is more than cGapPct hundredths under its price) or "amount" (more than cGapAmount copper under).
       cSame: a seller at its price who posted after it counts as undercutting. Never when: cDep "cap", its deposit
       is over cDepPct hundredths of its price; cLeft "short" or "medium", it has under 30 minutes or 2 hours left;
       cFloor, the lowest is under the floor; cOwn, another character of the account sells the item; cOne, it is the
       character's last auction of the item; its price is under cLeast copper (0: no limit). cUp: one that is the
       cheapest is offered too when posted again it would get cUpBy hundredths more, or better. cEnd "short" or
       "medium": one with under 30 minutes or 2 hours left is offered, undercut or not, to go up afresh; cLeft
       says nothing of those. ]]
  cAhead = "any", cAheadN = 10, cGap = "any", cGapPct = 2, cGapAmount = 100, cSame = true, cDep = "any", cDepPct = 5, cLeft = "any",
  cFloor = true, cOwn = true, cOne = false, cLeast = 0, cUp = false, cUpBy = 5, cEnd = "no" }
local BOOL = { own = true, suggest = true, cSame = true, cFloor = true, cOwn = true, cOne = true, cUp = true }
local CHOICE = {
  cut = { one = true, amount = true, pct = true, match = true }, floor = { none = true, fixed = true, vendor = true, usual = true },
  under = { hold = true, floor = true, usual = true }, alone = { usual = true, fixed = true },
  cAhead = { any = true, more = true }, cGap = { any = true, pct = true, amount = true }, cDep = { any = true, cap = true },
  cLeft = { any = true, short = true, medium = true }, cEnd = { no = true, short = true, medium = true },
}
local LIMIT = { cutAmount = { 1, 1e9 }, cutPct = { 0, 90 }, floorFixed = { 0, 1e10 }, floorVendor = { 0, 10000 }, floorUsual = { 0, 1000 },
  aloneUsual = { 1, 10000 }, aloneFixed = { 0, 1e10 }, bait = { 1, 100000 }, hours = { 1, 3 }, keep = { 0, 100000 }, most = { 0, 100000 }, tries = { 0, 1000 },
  cAheadN = { 0, 1e6 }, cGapPct = { 0, 100 }, cGapAmount = { 1, 1e10 }, cDepPct = { 0, 1000 }, cLeast = { 0, 1e10 }, cUpBy = { 0, 10000 } }
local WHOLE = { cutAmount = true, floorFixed = true, aloneFixed = true, bait = true, hours = true, keep = true, most = true, tries = true,
  cAheadN = true, cGapAmount = true, cLeast = true }

--[[ A value a rule's field can have, or nil: one of its choices, a number within its limits (whole where it counts
     things or copper), true or false. ]]
local function fit(field, value)
  if CHOICE[field] then return CHOICE[field][value] and value or nil end
  if BOOL[field] then if type(value) == "boolean" then return value end return nil end
  local lim = LIMIT[field]
  if not lim or type(value) ~= "number" or value ~= value then return nil end
  if WHOLE[field] then value = math.floor(value + 0.5) end
  return math.max(lim[1], math.min(lim[2], value))
end

local function char() return Ledger.Char() end

--[[ The saved settings, with anything missing or damaged put right. ]]
function Sell.Init()
  local db = FA.db
  if type(db.sell) ~= "table" then db.sell = {} end
  local s = db.sell
  if type(s.rule) ~= "table" then s.rule = {} end
  for field, value in pairs(Sell.DEFAULT) do
    local kept = fit(field, s.rule[field])
    if kept == nil then kept = value end
    s.rule[field] = kept
  end
  for field in pairs(s.rule) do if Sell.DEFAULT[field] == nil then s.rule[field] = nil end end
  if type(s.ask) ~= "number" or s.ask ~= s.ask then s.ask = 50 end
  s.ask = math.max(0, math.min(100, math.floor(s.ask + 0.5)))
  -- auctions put up under everybody else's price, by auction id -> when: a seller at the same price came later
  if type(s.lead) ~= "table" then s.lead = {} end
  if type(s.again) ~= "table" then s.again = {} end   -- item id -> when its unsold runs were forgotten
  -- the pieces put up, by the game's own id of each -> { id = item id, runs = times it came back unsold, up = when it
  -- was put up (while it is away), t = when it was last put up or came back }; one not heard of in 60 days is forgotten
  if type(s.pieces) ~= "table" then s.pieces = {} end
  for g, p in pairs(s.pieces) do
    if type(g) ~= "string" or type(p) ~= "table" or time() - (tonumber(p.t) or 0) > 60 * 86400 then s.pieces[g] = nil end
  end
  for a, t in pairs(s.lead) do if type(a) ~= "number" or type(t) ~= "number" or time() - t > 3 * 86400 then s.lead[a] = nil end end
  if type(s.lists) ~= "table" then s.lists = {} end
  for i = #s.lists, 1, -1 do
    local l = s.lists[i]
    if type(l) ~= "table" or type(l.name) ~= "string" or l.name == "" then table.remove(s.lists, i)
    else
      if type(l.items) ~= "table" then l.items = {} end
      if type(l.rule) ~= "table" then l.rule = {} end
      for field, value in pairs(l.rule) do if Sell.DEFAULT[field] == nil or fit(field, value) == nil then l.rule[field] = nil end end
    end
  end
  for _, key in ipairs({ "never", "neverCh", "quick", "skips" }) do if type(s[key]) ~= "table" then s[key] = {} end end
  -- junk is sold like anything else (people buy it for its looks) unless it is filtered out; it once was left out
  -- from the start, so what an earlier build set by itself is undone, once
  if s.quick.junk ~= true then s.quick.grey, s.quick.junk = false, true end
  if s.quick.sets == nil then s.quick.sets = true end
  if type(s.quick.kinds) ~= "table" then s.quick.kinds = {} end
  for i = #s.skips, 1, -1 do
    local r = s.skips[i]
    if type(r) ~= "table" or not Sell.SKIP[r.k] or (r.op ~= "over" and r.op ~= "under") or type(r.val) ~= "number" then table.remove(s.skips, i) end
  end
  return s
end
local function data()
  local s = FA.db.sell
  if type(s) ~= "table" or type(s.rule) ~= "table" or type(s.lists) ~= "table" or type(s.quick) ~= "table" then s = Sell.Init() end
  return s
end

--[[ ---- money ----
     To the copper, since a price is posted to the copper: "1g 20s 5c", "95s", "8c". And read back from what is typed:
     "1g 20s", "45s 10c", "300c"; a bare number is gold ("1.5" is 1g 50s). nil for what isn't money. ]]
function Sell.Money(copper)
  copper = math.floor(math.abs(copper or 0) + 0.5)
  local g, s, c = math.floor(copper / 10000), math.floor(copper / 100) % 100, copper % 100
  local parts = {}
  if g > 0 then
    local text = tostring(g)
    while true do local t, n = text:gsub("^(%d+)(%d%d%d)", "%1,%2"); text = t; if n == 0 then break end end
    parts[#parts + 1] = text .. "g"
  end
  if s > 0 then parts[#parts + 1] = s .. "s" end
  if c > 0 or #parts == 0 then parts[#parts + 1] = c .. "c" end
  return table.concat(parts, " ")
end
function Sell.ReadMoney(text)
  if type(text) ~= "string" then return nil end
  text = text:lower():gsub(",", ""):gsub("%s+", "")
  if text == "" then return nil end
  local bare = tonumber(text)
  if bare then
    if bare ~= bare or bare < 0 or bare > 1e6 then return nil end
    return math.floor(bare * 10000 + 0.5)
  end
  local total, rest = 0, text
  for _, unit in ipairs({ { "g", 10000 }, { "s", 100 }, { "c", 1 } }) do
    local n, after = rest:match("^(%d+%.?%d*)" .. unit[1] .. "(.*)$")
    if n then total, rest = total + tonumber(n) * unit[2], after end
  end
  if rest ~= "" or total > 1e10 then return nil end
  return math.floor(total + 0.5)
end

--[[ ---- lists, never sell, the quick filters, the player's own rules ---- ]]
function Sell.Lists() return data().lists end
function Sell.ListOf(id)
  for i, l in ipairs(data().lists) do if l.items[id] then return i, l end end
end
local function cleanName(name)
  if type(name) ~= "string" then return nil end
  name = name:gsub("|", ""):gsub("^%s+", ""):gsub("%s+$", ""):sub(1, 24)
  return name ~= "" and name or nil
end
function Sell.AddList(name)
  name = cleanName(name)
  local lists = data().lists
  if not name or #lists >= Sell.MAX_LISTS then return false end
  for _, l in ipairs(lists) do if l.name:lower() == name:lower() then return false end end
  lists[#lists + 1] = { name = name, items = {}, rule = {} }
  return #lists
end
function Sell.RemoveList(i) if data().lists[i] then table.remove(data().lists, i) end end
--[[ An item into a list (i), out of whichever it was in; nil for none. ]]
function Sell.SetList(id, i)
  if type(id) ~= "number" then return end
  for _, l in ipairs(data().lists) do l.items[id] = nil end
  local l = i and data().lists[i]
  if l then l.items[id] = true end
end

--[[ The list the Sell and Undercut pages are narrowed to: nil for everything, "" for what is in no list, or a list's
     name. Narrowed, only that list's items are shown, have their prices checked, and are posted or cancelled. A list
     that has gone narrows nothing. ]]
function Sell.Only()
  local s = data()
  if s.only == "" then return "" end
  if type(s.only) == "string" then
    for _, l in ipairs(s.lists) do if l.name == s.only then return s.only end end
  end
  s.only = nil
end
function Sell.SetOnly(name) data().only = type(name) == "string" and name or nil end
local function shownIn(id, only)
  if only == nil then return true end
  local _, l = Sell.ListOf(id)
  if only == "" then return l == nil end
  return l ~= nil and l.name == only
end

--[[ The key that clicks Post, and Cancel on the Undercut page, while that page is up: "SWHEEL" (the mouse wheel, up or
     down, with Shift held: the wheel alone still scrolls the list), "WHEEL" (the wheel alone: Shift scrolls), a key as
     the game names it for a binding, or nil. It is bound only while the page shows, over whatever the
     key does otherwise, and given back when the page goes. ]]
function Sell.Key()
  local k = data().key
  if type(k) == "string" and k ~= "" and #k <= 40 then return k end
end
function Sell.SetKey(k) data().key = (type(k) == "string" and k ~= "") and k:upper():sub(1, 40) or nil end
function Sell.KeyName()
  local k = Sell.Key()
  if not k then return "none" end
  return (k == "SWHEEL" and "Shift + mouse wheel") or (k == "WHEEL" and "mouse wheel") or k
end
function Sell.KeyIsWheel() local k = Sell.Key(); return k == "WHEEL" or k == "SWHEEL" end
--[[ The key that cancels the next undercut auction while the Sell or the Undercut page is up: "CWHEEL" (the mouse
     wheel, up or down, with Ctrl held), a key as the game names it for a binding, or nil. Bound as the Post key is. ]]
function Sell.CancelKey()
  local k = data().cancelKey
  if type(k) == "string" and k ~= "" and #k <= 40 then return k end
end
function Sell.SetCancelKey(k) data().cancelKey = (type(k) == "string" and k ~= "") and k:upper():sub(1, 40) or nil end
function Sell.CancelKeyName()
  local k = Sell.CancelKey()
  if not k then return "none" end
  return k == "CWHEEL" and "Ctrl + mouse wheel" or k
end

--[[ Whether an item is never offered: "account", "char" or nil. And set: scope "account", "char" or nil for offered again. ]]
function Sell.Never(id)
  local s = data()
  if s.never[id] then return "account" end
  local mine = s.neverCh[char()]
  if type(mine) == "table" and mine[id] then return "char" end
end
function Sell.SetNever(id, scope)
  if type(id) ~= "number" then return end
  local s, ch = data(), char()
  s.never[id] = nil
  if type(s.neverCh[ch]) == "table" then s.neverCh[ch][id] = nil; if next(s.neverCh[ch]) == nil then s.neverCh[ch] = nil end end
  if scope == "account" then s.never[id] = true
  elseif scope == "char" then
    if type(s.neverCh[ch]) ~= "table" then s.neverCh[ch] = {} end
    s.neverCh[ch][id] = true
  end
end
--[[ Every item never offered here: { { id, scope }, ... } by id. ]]
function Sell.NeverList()
  local s, out = data(), {}
  for id in pairs(s.never) do if type(id) == "number" then out[#out + 1] = { id = id, scope = "account" } end end
  local mine = s.neverCh[char()]
  if type(mine) == "table" then for id in pairs(mine) do if type(id) == "number" then out[#out + 1] = { id = id, scope = "char" } end end end
  table.sort(out, function(x, y) return x.id < y.id end)
  return out
end

function Sell.Quick(key) return data().quick[key] == true end
function Sell.SetQuick(key, on) if key == "grey" or key == "sets" then data().quick[key] = on and true or false end end
function Sell.KindOut(class) return data().quick.kinds[class] == true end
function Sell.SetKind(class, out) if type(class) == "number" then data().quick.kinds[class] = out and true or nil end end

--[[ The player's own rules: a figure, over or under, an amount. An item that fits one is left out; one whose figure
     isn't known fits none. Worth is the price it would be posted at, else its usual price, else the vendor's. ]]
local function worth(row) return row.price or row.e.usual or row.e.vendor end
Sell.SKIP = {
  worth = { "Worth each", function(row) return worth(row) end, "money" },
  total = { "Worth in all", function(row) local w = worth(row); return w and w * row.e.count end, "money" },
  count = { "How many you have", function(row) return row.e.count end },
  quality = { "Quality", function(row) return row.e.quality end },
  ilvl = { "Item level", function(row) return row.e.ilvl end },
}
Sell.SKIPS = { "worth", "total", "count", "quality", "ilvl" }
Sell.QUALITY = { [0] = "Poor", "Common", "Uncommon", "Rare", "Epic", "Legendary" }
function Sell.SkipName(key) return Sell.SKIP[key] and Sell.SKIP[key][1] end
function Sell.SkipIsMoney(key) return Sell.SKIP[key] ~= nil and Sell.SKIP[key][3] == "money" end
function Sell.Skips() return data().skips end
function Sell.AddSkip(key, op, val)
  if Sell.SkipIsMoney(key) and type(val) == "string" then val = Sell.ReadMoney(val) else val = tonumber(val) end
  if not Sell.SKIP[key] or (op ~= "over" and op ~= "under") or not val or val ~= val or math.abs(val) > 1e10 then return false end
  local skips = data().skips
  if #skips >= Sell.MAX_SKIPS then return false end
  skips[#skips + 1] = { k = key, op = op, val = val }
  Sell.rulesChanged = true
  return true
end
function Sell.RemoveSkip(i) Sell.rulesChanged = true; if data().skips[i] then table.remove(data().skips, i) end end
function Sell.SkipText(r)
  local val
  if Sell.SkipIsMoney(r.k) then val = Sell.Money(r.val)
  elseif r.k == "quality" then val = Sell.QUALITY[r.val] or tostring(r.val)
  else val = r.val == math.floor(r.val) and string.format("%d", r.val) or tostring(r.val) end
  return Sell.SkipName(r.k) .. " " .. r.op .. " " .. val
end
local function skipped(row)
  for _, r in ipairs(data().skips) do
    local v = Sell.SKIP[r.k][2](row)
    if v then
      if r.op == "over" then if v > r.val then return r end elseif v < r.val then return r end
    end
  end
end

--[[ ---- sharing ----
     A Sell code is the price rules and lists as text, to send to somebody else with the addon: "FAS1" and then, each
     after a semicolon, R: the main rule's fields, A: the share a price is asked about under, L: a list (its name, the
     fields its own rule sets, its items' numbers, a | between them), K: one of the player's own rules. A name's
     letters that aren't letters or digits are written %XX. Never sell is not in it: that is the player's own.
     Sell.Export(i) writes one list, Sell.Export() everything. Sell.Read gives what a code holds, every value checked
     as a saved one is, or nil when it isn't a Sell code. ]]
Sell.CODE = "FAS1"
Sell.MAX_ITEMS = 2000   -- items read into a list from a code
local FIELDS = {}
for field in pairs(Sell.DEFAULT) do FIELDS[#FIELDS + 1] = field end
table.sort(FIELDS)
local function enc(name) return (name:gsub("[^%w]", function(c) return string.format("%%%02X", c:byte()) end)) end
local function dec(text) return (text:gsub("%%(%x%x)", function(h) return string.char(tonumber(h, 16)) end)) end
local function writeRule(rule)
  local parts = {}
  for _, field in ipairs(FIELDS) do
    local v = rule[field]
    if type(v) == "boolean" then parts[#parts + 1] = field .. "=" .. (v and "1" or "0")
    elseif v ~= nil then parts[#parts + 1] = field .. "=" .. tostring(v) end
  end
  return table.concat(parts, ",")
end
local function readRule(text)
  local rule = {}
  for field, v in text:gmatch("(%a+)=([^,]*)") do
    if Sell.DEFAULT[field] ~= nil then
      local value
      if BOOL[field] then if v == "1" then value = true elseif v == "0" then value = false end
      elseif CHOICE[field] then value = v
      else value = tonumber(v) end
      if value ~= nil then value = fit(field, value) end
      if value ~= nil then rule[field] = value end
    end
  end
  return rule
end
local function writeList(l)
  local ids = {}
  for id in pairs(l.items) do if type(id) == "number" then ids[#ids + 1] = id end end
  table.sort(ids)
  return "L:" .. enc(l.name) .. "|" .. writeRule(l.rule) .. "|" .. table.concat(ids, ",")
end
function Sell.Export(i)
  local s, parts = data(), { Sell.CODE }
  if i then
    if not s.lists[i] then return nil end
    parts[2] = writeList(s.lists[i])
  else
    parts[#parts + 1] = "R:" .. writeRule(s.rule)
    parts[#parts + 1] = "A:" .. s.ask
    for _, l in ipairs(s.lists) do parts[#parts + 1] = writeList(l) end
    for _, r in ipairs(s.skips) do parts[#parts + 1] = "K:" .. r.k .. "," .. r.op .. "," .. tostring(r.val) end
  end
  return table.concat(parts, ";")
end
--[[ What a code holds: { rule = the main rule's fields or nil, ask, lists = { { name, rule, items = { ids } }, ... },
     skips = { { k, op, val }, ... } }, or nil. ]]
function Sell.Read(text)
  if type(text) ~= "string" then return nil end
  text = text:gsub("%s+", "")
  if text:sub(1, #Sell.CODE + 1) ~= Sell.CODE .. ";" then return nil end
  local got, any = { lists = {}, skips = {} }, false
  for part in text:sub(#Sell.CODE + 2):gmatch("[^;]+") do
    local tag, body = part:sub(1, 2), part:sub(3)
    if tag == "R:" then
      local rule = readRule(body)
      if next(rule) ~= nil then got.rule, any = rule, true end
    elseif tag == "A:" then
      local n = tonumber(body)
      if n and n == n then got.ask = math.max(0, math.min(100, math.floor(n + 0.5))) end
    elseif tag == "L:" then
      local name, rule, ids = body:match("^([^|]*)|([^|]*)|([^|]*)$")
      name = name and cleanName(dec(name))
      if name and #got.lists < Sell.MAX_LISTS then
        local items, had = {}, {}
        for id in ids:gmatch("%d+") do
          id = tonumber(id)
          if id and id > 0 and id < 1e7 and not had[id] and #items < Sell.MAX_ITEMS then had[id] = true; items[#items + 1] = id end
        end
        got.lists[#got.lists + 1] = { name = name, rule = readRule(rule), items = items }
        any = true
      end
    elseif tag == "K:" then
      local k, op, val = body:match("^(%a+),(%a+),(.+)$")
      val = tonumber(val)
      if k and Sell.SKIP[k] and (op == "over" or op == "under") and val and val == val and math.abs(val) <= 1e10 and #got.skips < Sell.MAX_SKIPS then
        got.skips[#got.skips + 1] = { k = k, op = op, val = val }
        any = true
      end
    end
  end
  return any and got or nil
end
--[[ What a code holds, taken in. Its lists are added; one whose name there is a list of already goes into that list:
     its items join it and its rule takes the place of that list's. Its own rules are added where there is room and
     no such rule yet. With main true its main rule takes the place of the player's. Answers { added, merged, items,
     full = lists there was no room for, skips, main }. ]]
function Sell.Import(got, main)
  local s = data()
  local did = { added = 0, merged = 0, items = 0, full = 0, skips = 0, main = false }
  if type(got) ~= "table" then return did end
  for _, l in ipairs(got.lists or {}) do
    local at
    for i, mine in ipairs(s.lists) do if mine.name:lower() == l.name:lower() then at = i end end
    if at then did.merged = did.merged + 1
    else
      at = Sell.AddList(l.name)
      if at then did.added = did.added + 1 else did.full = did.full + 1 end
    end
    if at then
      s.lists[at].rule = {}
      for field, value in pairs(l.rule) do s.lists[at].rule[field] = value end
      for _, id in ipairs(l.items) do Sell.SetList(id, at); did.items = did.items + 1 end
    end
  end
  for _, r in ipairs(got.skips or {}) do
    local same = false
    for _, mine in ipairs(s.skips) do if mine.k == r.k and mine.op == r.op and mine.val == r.val then same = true end end
    if not same and #s.skips < Sell.MAX_SKIPS then s.skips[#s.skips + 1] = { k = r.k, op = r.op, val = r.val }; did.skips = did.skips + 1; Sell.rulesChanged = true end
  end
  if main and got.rule then
    for field, value in pairs(got.rule) do s.rule[field] = value end
    if got.ask then s.ask = got.ask end
    did.main = true
  end
  return did
end

--[[ ---- the price rule ---- ]]
--[[ The rule an item is priced by: the main rule, with what its list sets itself. ]]
function Sell.Rule(id)
  local rule, _, list = {}, Sell.ListOf(id)
  for field in pairs(Sell.DEFAULT) do
    local own = list and list.rule[field]
    if own ~= nil then rule[field] = own else rule[field] = data().rule[field] end
  end
  rule.ask = data().ask
  return rule
end
--[[ A field of the main rule (list nil) or of a list's: what it is, and whether the list sets it itself. ]]
function Sell.Get(list, field)
  local l = list and data().lists[list]
  if field == "ask" then return data().ask, false end
  if l and l.rule[field] ~= nil then return l.rule[field], true end
  return data().rule[field], false
end
function Sell.Set(list, field, value)
  if field == "ask" then
    if type(value) ~= "number" or value ~= value then return false end
    data().ask = math.max(0, math.min(100, math.floor(value + 0.5)))
    return true
  end
  value = fit(field, value)
  if value == nil then return false end
  local l = list and data().lists[list]
  if list and not l then return false end
  if l then l.rule[field] = value else data().rule[field] = value end
  if field == "keep" then Sell.rulesChanged = true end
  return true
end
--[[ A list's rule back to the main one. ]]
function Sell.ClearRule(list) local l = data().lists[list]; if l then l.rule = {} end end

local function pct(n) return (n == math.floor(n) and string.format("%d", n) or tostring(n)) .. "%" end

--[[ The price an item goes up at. f: low = the lowest price of somebody else's that counts, mine = the lowest of the
     player's own that is up, vendor = what a vendor pays, usual = its usual price; any may be nil. Answers
     { price, why, ask = true when it is far under the usual price, floor } or { hold = why it is not posted, floor }. ]]
--[[ The price the game's own Sell page fills in for an item it finds none of for sale: what a vendor pays and half as
     much again, up to the next whole silver (AuctionHouseSellFrameMixin:GetDefaultPrice). Nil for an item no vendor
     buys: the game then says a silver, which is no price for anything. ]]
function Sell.Suggested(vendor)
  if type(vendor) ~= "number" or vendor <= 0 then return nil end
  local times = type(Constants) == "table" and type(Constants.AuctionConstants) == "table" and tonumber(Constants.AuctionConstants.DEFAULT_AUCTION_PRICE_MULTIPLIER) or 1.5
  local price = math.floor(vendor * times)
  return price + (100 - price % 100)
end
function Sell.Price(rule, f)
  local vendor = f.vendor and f.vendor > 0 and f.vendor or nil
  local usual = f.usual and f.usual > 0 and f.usual or nil
  local floor
  if rule.floor == "fixed" then floor = rule.floorFixed > 0 and rule.floorFixed or nil
  elseif rule.floor == "vendor" then floor = vendor and math.ceil(vendor * (100 + rule.floorVendor) / 100)
  elseif rule.floor == "usual" then floor = usual and math.ceil(usual * rule.floorUsual / 100) end
  local price, why
  if f.mine and (not f.low or f.mine <= f.low) then
    price, why = f.mine, "Matches yours"
  elseif f.low then
    if rule.cut == "amount" then price, why = f.low - rule.cutAmount, Sell.Money(rule.cutAmount) .. " under lowest"
    elseif rule.cut == "pct" then price, why = math.floor(f.low * (1 - rule.cutPct / 100)), pct(rule.cutPct) .. " under lowest"
    elseif rule.cut == "match" then price, why = f.low, "Matches lowest"
    else price, why = f.low - 1, "1c under lowest" end
    if price < 1 then return { hold = "Held: cut exceeds the lowest", floor = floor } end
  elseif rule.alone == "fixed" and rule.aloneFixed > 0 then
    price, why = rule.aloneFixed, "No sellers: your set price"
  elseif usual then
    price = math.max(1, math.ceil(usual * rule.aloneUsual / 100))
    why = "No sellers: " .. (rule.aloneUsual == 100 and "usual price" or (pct(rule.aloneUsual) .. " of usual"))
    -- one of an item's versions: the history is the base item's, every version's
    if f.versioned then why = why .. ", any version" end
  elseif rule.suggest ~= false and Sell.Suggested(vendor) then
    price, why = Sell.Suggested(vendor), "No sellers: game's suggested price"
  else
    return { hold = "Held: no sellers, no price history", floor = floor }
  end
  if floor and price < floor then
    if rule.under == "floor" then price, why = floor, "At your floor"
    elseif rule.under == "usual" and usual and usual >= floor then price, why = usual, "At usual price: lowest under floor"
    else return { hold = "Held: lowest under your floor", floor = floor } end
  end
  if vendor and price <= vendor then return { hold = "Held: vendor pays as much", floor = floor } end
  local ask = usual ~= nil and (rule.ask or 0) > 0 and price * 100 < usual * rule.ask
  return { price = price, why = why, ask = ask or nil, floor = floor }
end

--[[ An item's usual price: the middle one of the day's lowest prices seen over the last Sell.USUAL_DAYS days. ]]
function Sell.Usual(id)
  local ledger = FA.db.ledger
  local seen = type(ledger) == "table" and type(ledger.prices) == "table" and ledger.prices[id]
  if type(seen) ~= "table" then return nil end
  local today, lows = math.floor(time() / 86400), {}
  for day, low in pairs(seen) do
    if type(day) == "number" and type(low) == "number" and low > 0 and day > today - Sell.USUAL_DAYS then lows[#lows + 1] = low end
  end
  if #lows == 0 then return nil end
  table.sort(lows)
  local mid = math.floor((#lows + 1) / 2)
  if #lows % 2 == 0 then return math.floor((lows[mid] + lows[mid + 1]) / 2 + 0.5) end
  return lows[mid]
end

--[[ ---- what the game says ----
     scans[key] = { t = when, rows = { { price = copper each, qty, own = "me" (this character's), "acct" (another of the
     account's) or nil, n = how many of them are this character's }, ... } cheapest first }: an item's auctions as the
     last search gave them. ]]
local have, scans = {}, {}
local queue, chain, running, total = {}, 0, false, 0
local out                -- the search that is out: { key, id, till, again = it is the second try }
local began, size, since, swept = 0, 0, 0, false -- the check under way: when it began (and by the clock), of how many items, its one request made
local posted, confirmed, cancelled = {}, {}, {}
local gone = {}   -- auctions the game has said are cancelled
local asks = {}   -- cancels the game has yet to answer: auction id -> { at, name, seen = when its list still had it, quiet }
local passed, passedUp = {}, {}   -- items (by key) and auctions (by id) the player skipped: till the auction house is shut
local waitTill, gameAsks = 0, nil
local sent   -- the post the game has yet to answer: { key, name, price, qty, n = which post it is }
local sentN = 0
local actedAt = -60   -- when the last post or cancel was asked of the game
local isOpen, frame, hooked = false, nil, false
--[[ One visit to the auction house, from its window opening to its closing. Nothing on a page moves while it lasts:
     each item and each auction has the place it was first given, what is new goes after the last, and what was put up
     or taken down stays where it was. The next visit starts afresh, from what the bags hold then. ]]
local seat, kept, away, last, shownAt = {}, {}, {}, {}, {}   -- by item key: its place; the item as last seen; whether it is out of the bags; what was put up of it; listed by the rules in force
local seats, rulesNow = 0, 0
local upSeat, upOrder, upRec, upLeft = {}, {}, {}, {}        -- by auction id: its place; the ids in their order; its record; how many it held
local sorted = {}                                           -- by page: the heading its list was last put in order by
local refused, cancelling = {}, nil                         -- auctions the game won't cancel; the one whose cancel was asked for last
local function newVisit()
  seat, kept, away, last, shownAt, seats = {}, {}, {}, {}, {}, 0
  upSeat, upOrder, upRec, upLeft, cancelling = {}, {}, {}, {}, nil
  passed, passedUp, have, sorted = {}, {}, {}, {}
  confirmed, out = {}, nil
end
local function seated(list)   -- the list in its order: each in its place, the new ones after them
  local here = {}
  for _, e in ipairs(list) do
    if not seat[e.key] then seats = seats + 1; seat[e.key] = seats end
    kept[e.key], here[e.key] = e, true
  end
  for key in pairs(kept) do away[key] = not here[key] or nil end
  table.sort(list, function(x, y) return seat[x.key] < seat[y.key] end)
  return list
end
--[[ Whether the auction house is open: the game said so, or its window is up. The window is asked too because the
     first opening of a session is not heard: the game loads its auction house, and with it this part's ear, while it
     is already telling of that opening. ]]
local function houseOpen()
  if isOpen then return true end
  local f = AuctionHouseFrame
  return type(f) == "table" and f.IsShown ~= nil and f:IsShown() == true
end

local function now() return GetTime and GetTime() or 0 end
local function redraw() if FA.RefreshSell then FA.RefreshSell(true) end end   -- true: not the player's act, an open menu stays

function Sell.Reset()
  have, scans, queue, total, posted, confirmed, cancelled = {}, {}, {}, 0, {}, {}, {}
  gone, asks, refused, actedAt = {}, {}, {}, -60
  newVisit()
  chain, running, waitTill, gameAsks = chain + 1, false, 0, nil
end
function Sell.Open() return houseOpen() end

--[[ What an item's rule makes of its auctions: the lowest of somebody else's once the first rule.bait items are passed
     over (where less than that is for sale, the dearest of them), the lowest of the player's own, and up: how many of
     the item this character has up. ]]
function Sell.Facts(e, rule)
  local scan = scans[e.key]
  local low, mine, last, got, up = nil, nil, nil, 0, 0
  if scan then
    local need = math.max(1, rule.bait or 1)
    for _, r in ipairs(scan.rows) do
      -- one of the player's own that has since come down (cancelled, sold, run out) is up no longer: it is not
      -- counted, nor matched
      local down = r.own == "me" and r.a ~= nil and (gone[r.a] or cancelled[r.a] or (FA.PartOn("ledger") and Ledger.Ended(r.a) ~= nil))
      if down then
      elseif r.own == "me" then up = up + (r.n or r.qty or 1) end
      if down then
      elseif r.own == "me" or (r.own == "acct" and rule.own) then
        if not mine or r.price < mine then mine = r.price end
      elseif not low then
        got, last = got + r.qty, r.price
        if got >= need then low = r.price end
      end
    end
    low = low or last
  end
  -- the usual price as it is now: a check just made may have written the day's price
  return { low = low, mine = mine, vendor = e.vendor, usual = Sell.Usual(e.id) or e.usual, up = up,
    versioned = e.k ~= nil and (e.k.itemSuffix or 0) ~= 0 and not e.commodity }
end

local function location(bag, slot)
  if type(ItemLocation) == "table" and ItemLocation.CreateFromBagAndSlot then return ItemLocation:CreateFromBagAndSlot(bag, slot) end
end
local function itemInfo(what)
  local get = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  if get then return get(what) end
end

--[[ The pieces. What is not sold by the piece (gear) is told apart piece by piece, by the id the game gives each one
     (C_Item.GetItemGUID), so that twenty like pairs of trousers are twenty things to the rule's Stop posting after:
     each is counted by itself, and a new one starts at nothing. A piece that leaves the bags just after a post of its
     item is up (pending says which were there to go). One that is back in the bags was not sold: it ran out, a run,
     unless the Ledger has an auction of the item cancelled since that no piece has answered for yet. Like pieces
     being like, which of them answers for which auction makes no difference to the count. ]]
local pending = {}   -- by item key: { id, guids = the pieces in the bags as it was posted, qty = how many went, at }
local function pieceRuns(x)
  local p = x.guid and data().pieces[x.guid]
  return p and p.runs or 0
end
local function cameBack(e, p)
  if FA.PartOn("ledger") then
    local suffix = (e.k and e.k.itemSuffix) or 0
    for _, rec in ipairs(Ledger.Auctions(nil, char())) do
      if rec.id == e.id and ((rec.k and rec.k[3]) or 0) == suffix and rec.out == "cancelled" and not rec.back and (rec.done or 0) >= p.up - 5 then
        rec.back = true   -- taken down, not left to run out: no run
        return
      end
    end
  end
  p.runs = (p.runs or 0) + 1
end
local function piecesSeen(list)
  local store, here = data().pieces, {}
  for _, e in ipairs(list) do
    for _, x in ipairs(e.pieces or {}) do
      if x.guid then
        here[x.guid] = true
        local p = store[x.guid]
        if p and p.up then cameBack(e, p); p.up, p.t = nil, time() end
      end
    end
  end
  for key, w in pairs(pending) do
    if time() - w.at > Sell.LEFT then pending[key] = nil   -- what leaves the bags later left some other way
    else
      for guid in pairs(w.guids) do
        if not here[guid] and w.qty > 0 then
          local p = store[guid] or { id = w.id, runs = 0 }
          p.up, p.t = w.at, time()
          store[guid] = p
          w.guids[guid], w.qty = nil, w.qty - 1
        end
      end
      if w.qty <= 0 then pending[key] = nil end
    end
  end
end

--[[ The bags, read: one entry an item, { key, id, name, link, icon, quality, count, bag, slot = where the first of it is,
     pieces = { { bag, slot, guid }, ... } each one of what is not sold by the piece,
     commodity = sold by the piece, k = its item key for a search, vendor, usual, class, kind, ilvl, set = in an
     equipment set }. What is bound, or what the auction house won't take, is not in it. Things sold by the piece are
     one entry however many slots they fill; the rest are one entry for each different link. ]]
function Sell.ReadBags()
  local C, AH = C_Container, C_AuctionHouse
  local list, by = {}, {}
  if not (C and C.GetContainerNumSlots and C.GetContainerItemInfo and AH) then have = list; return list end
  local last = NUM_TOTAL_EQUIPPED_BAG_SLOTS or NUM_BAG_SLOTS or 4
  local COMMODITY = Enum and Enum.ItemCommodityStatus and Enum.ItemCommodityStatus.Commodity or 2
  for bag = 0, last do
    for slot = 1, C.GetContainerNumSlots(bag) or 0 do
      local info = C.GetContainerItemInfo(bag, slot)
      local id = type(info) == "table" and info.itemID
      if id and not info.isBound and not info.isLocked then
        local loc = location(bag, slot)
        local ok, valid = pcall(function() return loc ~= nil and AH.IsSellItemValid ~= nil and AH.IsSellItemValid(loc, false) end)
        if ok and valid then
          local okC, status = pcall(function() return AH.GetItemCommodityStatus and AH.GetItemCommodityStatus(loc) end)
          local commodity = okC and status == COMMODITY
          local link = type(info.hyperlink) == "string" and info.hyperlink or nil
          local key = commodity and ("c:" .. id) or ("i:" .. (link and link:match("item:[%-%d:]+") or id))
          local e = by[key]
          if not e then
            local name, _, quality, ilvl, _, kind, _, _, _, icon, vendor, class = itemInfo(link or id)
            local okK, k = pcall(function() return AH.GetItemKeyFromItem and AH.GetItemKeyFromItem(loc) end)
            local inSet = false
            if C.GetContainerItemEquipmentSetInfo then
              local okS, set = pcall(C.GetContainerItemEquipmentSetInfo, bag, slot)
              inSet = okS and set == true
            end
            e = { key = key, id = id, link = link, name = name or (link and link:match("%[(.+)%]")) or ("Item " .. id),
              icon = info.iconFileID or icon, quality = info.quality or quality or 1, count = 0, bag = bag, slot = slot,
              commodity = commodity, k = okK and type(k) == "table" and k or nil, vendor = tonumber(vendor), usual = Sell.Usual(id),
              class = class, kind = kind, ilvl = tonumber(ilvl), set = inSet, pieces = not commodity and {} or nil }
            by[key] = e
            list[#list + 1] = e
          end
          e.count = e.count + (info.stackCount or 1)
          if e.pieces then
            local okG, guid = pcall(function() return C_Item and C_Item.GetItemGUID and C_Item.GetItemGUID(loc) end)
            e.pieces[#e.pieces + 1] = { bag = bag, slot = slot, guid = okG and type(guid) == "string" and guid or nil }
          end
        end
      end
    end
  end
  piecesSeen(list)
  table.sort(list, function(x, y)
    if (x.quality == 0) ~= (y.quality == 0) then return y.quality == 0 end   -- junk after everything else: posted last
    if x.name ~= y.name then return x.name < y.name end
    return x.key < y.key
  end)
  have = seated(list)
  -- a post that is still in the bags a while after was turned down: it is offered again
  for key, at in pairs(posted) do if now() - at > Sell.STAY + 1 then posted[key] = nil end end
  return list
end
function Sell.Have() return have end
--[[ What a vendor pays for an item, or nil while the game has yet to load it: not known is not "nothing", and a price
     worked out without it would have no floor under it. The page is looked at again till it is known. ]]
local loading = false
local function vendorOf(what)
  local vendor = tonumber((select(11, itemInfo(what))))
  if vendor == nil and not loading and C_Timer and C_Timer.After then
    loading = true
    C_Timer.After(1, function() loading = false; if houseOpen() and FA.PartOn("sell") then redraw() end end)
  end
  return vendor
end
--[[ The player puts a page's list in another order, by a click on a heading: keys are its rows' (item keys on the Sell
     page, auction ids on Undercut) as they are to stand. They share out the places they had among them, so what the
     page isn't showing keeps its own; after it every row stays put again, and a check under way goes on in the new order. ]]
function Sell.Reorder(v, keys, col, desc)
  local places, at = v == "undercut" and upSeat or seat, {}
  for i, key in ipairs(keys) do at[i] = places[key] end
  table.sort(at)
  for i, key in ipairs(keys) do
    places[key] = at[i]
    if v == "undercut" then upOrder[at[i]] = key end
  end
  sorted[v] = { col = col, desc = desc == true }
  if v == "undercut" then return end
  table.sort(have, function(x, y) return seat[x.key] < seat[y.key] end)
  table.sort(queue, function(x, y) return seat[x] < seat[y] end)
end
function Sell.Sorted(v) return sorted[v] end   -- { col = which heading, desc }, or nil: by name, as it opened
function Sell.SetHave(list) have = seated(list) end   -- for the tests
function Sell.SetScan(key, rows) scans[key] = rows and { t = time(), rows = rows } or nil end
function Sell.Scan(key) return scans[key] end

--[[ Why an entry is left out of the list, or nil: the words for it. ]]
function Sell.Out(e)
  local s = data()
  local never = Sell.Never(e.id)
  if never then return never == "account" and "Never sell" or "Never sell on this character" end
  if s.quick.grey and e.quality == 0 then return "Poor quality" end
  if s.quick.sets and e.set then return "In an equipment set" end
  if e.class and s.quick.kinds[e.class] then return e.kind or "Its kind" end
end

local function deposit(e, hours, qty)
  local AH = C_AuctionHouse
  if not AH then return nil end
  local ok, dep = pcall(function()
    if e.commodity then return AH.CalculateCommodityDeposit and AH.CalculateCommodityDeposit(e.id, hours, qty) end
    return AH.CalculateItemDeposit and AH.CalculateItemDeposit(location(e.bag, e.slot), hours, qty)
  end)
  return ok and tonumber(dep) or nil
end

--[[ Unsold runs of what is sold by the piece (ore, herbs, cloth: one lot is like another, so the item is counted):
     how many times its auctions ran out with nobody buying since one of it last sold, from the Ledger's record of
     this character's auctions. An auction cancelled is no run: it was taken down, not left to run out. By item and
     version, "id:suffix" -> count. Gear is counted piece by piece instead (The pieces, above). Sell.Unsold(e) is an
     entry's runs, those of all its pieces together; Sell.Again(id) forgets an item's runs up to now. ]]
local function unsoldRuns()
  local runs = {}
  if not FA.PartOn("ledger") then return runs end
  local again, sold, ends = data().again, {}, {}
  for _, rec in ipairs(Ledger.Auctions(nil, char())) do
    local key = rec.id .. ":" .. ((rec.k and rec.k[3]) or 0)
    if rec.out == "sold" then sold[key] = math.max(sold[key] or 0, rec.done or 0)
    elseif rec.out == "expired" then ends[key] = ends[key] or {}; ends[key][#ends[key] + 1] = { rec.id, rec.done or 0 } end
  end
  for key, list in pairs(ends) do
    for _, x in ipairs(list) do
      if x[2] > (sold[key] or 0) and x[2] > (again[x[1]] or 0) then runs[key] = (runs[key] or 0) + 1 end
    end
  end
  return runs
end
local function runKey(e) return e.id .. ":" .. ((e.k and e.k.itemSuffix) or 0) end
function Sell.Unsold(e)
  if not e.pieces then return unsoldRuns()[runKey(e)] or 0 end
  local n = 0
  for _, x in ipairs(e.pieces) do n = n + pieceRuns(x) end
  return n
end
function Sell.Again(id)
  data().again[id] = time()
  for _, p in pairs(data().pieces) do if p.id == id then p.runs = 0 end end
  redraw()
end
--[[ The list: a row for each entry the filters keep, { e, qty = how many go up, up = how many are up already, list =
     its list's name, rule, checked, price, why, hold, ask, dep, state = "post", "ask", "hold", "wait" (price not
     checked yet), "sent" (put up this visit), "gone" (out of the bags some other way) or "full" (as many up already as
     its rule allows) }, each in the place it has had since it was first listed this visit; how many
     entries the filters left out; and how many are in other lists than the one the page is narrowed to. ]]
local still, stillRows, stillPlan = 0, nil, nil   -- see Sell.Still
local function planNow()
  local rows, out, only, shown, other = {}, 0, Sell.Only(), {}, 0
  if Sell.rulesChanged then rulesNow, Sell.rulesChanged = rulesNow + 1, nil end
  for _, e in ipairs(have) do
    if shownIn(e.id, only) then shown[#shown + 1] = e else other = other + 1 end
  end
  -- what was on the list and is out of the bags now keeps its place: put up, or gone some other way
  for key in pairs(away) do
    if (last[key] or shownAt[key]) and shownIn(kept[key].id, only) then shown[#shown + 1] = kept[key] end
  end
  table.sort(shown, function(x, y) return seat[x.key] < seat[y.key] end)
  local runs = unsoldRuns()
  for _, e in ipairs(shown) do
    local rule, was = Sell.Rule(e.id), last[e.key]
    local facts = Sell.Facts(e, rule)
    local spare = e.count - rule.keep
    local qty, full = spare, false
    if rule.most > 0 then   -- what is up already counts: with the most up, none of it is posted
      qty = math.min(spare, rule.most - facts.up)
      full = spare > 0 and qty <= 0
    end
    -- a price checked long ago is no price to post under: the item waits for Check prices again
    local scan = scans[e.key]
    local row = { e = e, put = was, qty = math.max(0, qty), up = facts.up, rule = rule, checked = scan ~= nil and time() - scan.t <= Sell.OLD and not (scan.brief and (rule.bait or 1) > 1) }
    local _, list = Sell.ListOf(e.id)
    row.list = list and list.name or nil
    -- run out unsold too often: posted no more. Gear a piece at a time: with some pieces spent and some not, one goes
    -- up at a time, from a piece that may (the game chooses for itself among like pieces when asked for several)
    local spent
    if rule.tries > 0 then
      if e.pieces then
        local fresh, least = {}, nil
        for _, x in ipairs(e.pieces) do
          local n = pieceRuns(x)
          if n < rule.tries then fresh[#fresh + 1] = x end
          least = math.min(least or n, n)
        end
        if #fresh == 0 and #e.pieces > 0 then spent = least
        elseif #fresh < #e.pieces then row.from, row.qty = fresh[1], math.min(row.qty, 1) end
      elseif (runs[runKey(e)] or 0) >= rule.tries then spent = runs[runKey(e)] end
    end
    if row.checked then
      if e.vendor == nil then e.vendor = vendorOf(e.link or e.id); facts.vendor = e.vendor end
      local p = e.vendor == nil and { hold = "Held: item still loading" } or Sell.Price(rule, facts)
      row.price, row.why, row.hold, row.ask, row.floor = p.price, p.why, p.hold, p.ask, p.floor
      row.low = facts.low
    end
    local up = was ~= nil and (away[e.key] or posted[e.key] or spare <= 0)   -- put up this visit, with nothing more of it to post
    local cut = not up and not away[e.key] and skipped(row)
    if Sell.Out(e) then if not away[e.key] then out = out + 1 end
    elseif not up and not away[e.key] and (spare <= 0 or cut) and shownAt[e.key] ~= rulesNow then out = out + 1
    else
      if up then   -- as it was put up
        row.state, row.qty, row.price, row.low, row.dep, row.checked = "sent", was.qty, was.price, was.low, was.dep, true
      elseif away[e.key] then row.state, row.price, row.low = "gone", nil, nil
      elseif passed[e.key] then row.state = "skip"
      elseif full then row.state = "full"
      elseif spare <= 0 and not posted[e.key] then row.state, row.hold = "hold", "Held: kept in your bags"   -- listed already: it stays where it is
      elseif posted[e.key] then row.state = "sent"
      elseif cut then row.state, row.hold = "hold", "Held: left out by your rules"   -- its price, just found, says so: it was listed, and stays
      elseif spent then
        row.state, row.unsold = "hold", spent
        row.hold = "Held: unsold " .. row.unsold .. (row.unsold == 1 and " time" or " times")
      elseif not row.checked then row.state = "wait"
      elseif row.hold then row.state = "hold"
      elseif row.ask and confirmed[e.key] ~= row.price then row.state = "ask"
      else row.state = "post" end
      if row.state ~= "sent" and row.state ~= "gone" and row.price and row.qty > 0 then row.dep = deposit(e, rule.hours, row.qty) end
      shownAt[e.key] = rulesNow
      rows[#rows + 1] = row
    end
  end
  return rows, out, other
end
function Sell.Plan()
  if still > 0 and stillPlan then return stillPlan[1], stillPlan[2], stillPlan[3] end
  local rows, out, other = planNow()
  if still > 0 then stillPlan = { rows, out, other } end
  return rows, out, other
end
--[[ The item the page lights (its key): the one whose post the game has yet to answer, else the one Post acts on next. ]]
function Sell.Current(rows)
  if sent then return sent.key, true end
  local n = Sell.Next(rows)
  return n and n.row.e.key or nil, false
end

--[[ The list summed: { post = auctions a click each will put up, held, wait = not checked yet, dep = their deposits,
     worth = what they ask in all }. ]]
function Sell.Sum(rows)
  local sum = { post = 0, held = 0, wait = 0, dep = 0, worth = 0 }
  for _, row in ipairs(rows) do
    if row.state == "post" or row.state == "ask" then
      sum.post, sum.dep, sum.worth = sum.post + 1, sum.dep + (row.dep or 0), sum.worth + row.price * row.qty
    elseif row.state == "hold" then sum.held = sum.held + 1
    elseif row.state == "wait" then sum.wait = sum.wait + 1 end
  end
  return sum
end

--[[ ---- checking prices ---- ]]
local SORTS
local function sorts()
  if not SORTS then SORTS = Enum and Enum.AuctionHouseSortOrder and { { sortOrder = Enum.AuctionHouseSortOrder.Price, reverseSort = false } } or {} end
  return SORTS
end
local function send(e)   -- true: the character's own auctions as rows of their own (see Ledger.PlanChecks)
  local AH = C_AuctionHouse
  if e.commodity or not e.k then
    local key = (AH.MakeItemKey and AH.MakeItemKey(e.id)) or { itemID = e.id, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }
    pcall(AH.SendSearchQuery, key, sorts(), true)
  elseif (e.k.itemSuffix or 0) ~= 0 and AH.SendSellSearchQuery then
    -- an item with versions ("of the Owl"): asked as the game's Sell page asks, every version at once
    pcall(AH.SendSellSearchQuery, { itemID = e.id, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, sorts(), true)
  else
    pcall(AH.SendSearchQuery, e.k, sorts(), true)
  end
end
local function oneOf(e) return e.id .. ":" .. (not e.commodity and e.k and e.k.itemSuffix or 0) end   -- as the Ledger names an item and version
local function step(mine)
  if mine ~= chain then return end
  local AH = C_AuctionHouse
  if not (houseOpen() and FA.PartOn("sell") and AH and AH.SendSearchQuery) or (#queue == 0 and not out) then
    if running and #queue == 0 then Ledger.NoteScan("prices", size, 0, now() - began) end
    running, out = false, nil
    redraw()
    return
  end
  if out and now() >= out.till then   -- dropped without a word
    local was = out
    out = nil
    if not was.again then table.insert(queue, 1, was.key); queue.again = was.key end
  end
  if not swept and not Ledger.Sweeping() then   -- all of them at once first
    swept = true
    local waiting, keys, had = {}, {}, {}
    for _, key in ipairs(queue) do waiting[key] = true end
    for _, e in ipairs(have) do
      local one = oneOf(e)
      if waiting[e.key] and not had[one] then
        had[one] = true
        keys[#keys + 1] = e.k or (AH.MakeItemKey and AH.MakeItemKey(e.id)) or { itemID = e.id, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }
      end
    end
    Ledger.Sweep(keys, sorts())
  end
  if not out and #queue > 0 and not Ledger.Sweeping() and Ledger.MaySend() and (not AH.IsThrottledMessageSystemReady or AH.IsThrottledMessageSystemReady()) then
    local key = table.remove(queue, 1)
    for _, e in ipairs(have) do
      if e.key == key then
        out = { key = key, id = e.id, till = now() + Sell.ANSWER, again = queue.again == key }
        Ledger.NoteSend()
        send(e)
        break
      end
    end
    redraw()
  end
  C_Timer.After(Sell.GAP, function() step(mine) end)
end
--[[ An answer has come: the search that was out is done with, and what it answered needs no search of its own. ]]
local function came(id, keys)
  if out and out.id == id then out, queue.again = nil, nil end
  for i = #queue, 1, -1 do if keys[queue[i]] then table.remove(queue, i) end end
end
--[[ An item's search has come back with nothing in it. The game gives such answers now and then for an item that is
     there, and one believed would have it posted at its usual price whatever the others ask. It stands for nobody
     selling when the request for many left the item out as well, or when it comes twice; never for an item that request
     had. One that nobody here asked for says nothing. ]]
local function nothing(id)
  if not (out and out.id == id) then return false end
  local was, listed = out, nil
  for _, e in ipairs(have) do
    if e.id == id then
      local l = Ledger.Listed(oneOf(e))
      if l or listed == nil then listed = l end
    end
  end
  if listed == false or (listed == nil and was.again) then return true end
  out = nil
  if not was.again then table.insert(queue, 1, was.key); queue.again = was.key end
  return false
end
--[[ The answer to one request for many items (Ledger.Sweep): by "id:suffix", { low, qty = how many are for sale, mine }.
     What it settles is priced and taken off the check; the rest are searched one by one. ]]
function Sell.Settle(lines)
  local ledger, done = FA.PartOn("ledger"), {}
  local unlisted = Ledger.Unlisted()
  for _, e in ipairs(have) do
    local one = oneOf(e)
    local f, scan = lines[one], scans[e.key]
    local same = f and Ledger.Unchanged(one, f)
    if same and scan and not scan.brief and scan.t >= same then scan.t, done[e.key] = time(), true
    elseif f and e.commodity and (Sell.Rule(e.id).bait or 1) <= 1 and not Ledger.AltHas(e.id) and ((ledger and not unlisted) or not f.mine) then
      local rows, mine, qty, low = {}, {}, 0, nil
      if f.mine then mine, qty, low = Ledger.Mine(one) end
      for _, rec in ipairs(mine) do rows[#rows + 1] = { price = rec.price, qty = Ledger.Left(rec), own = "me", n = Ledger.Left(rec), a = rec.a } end
      local others = not f.mine or (low ~= nil and f.low < low)
      if others then rows[#rows + 1] = { price = f.low, qty = math.max(1, f.qty - qty) } end
      if others or (low == f.low and qty == f.qty) then
        table.sort(rows, function(x, y) return x.price < y.price end)
        scans[e.key], done[e.key] = { t = time(), rows = rows, brief = true }, true   -- brief: the lowest price, not who is above it
        if others then Ledger.Price(e.id, f.low); e.usual = Sell.Usual(e.id) or e.usual end
      end
    end
  end
  came(nil, done)
end
--[[ Ask the price of everything in the list; with all false, only of what hasn't been asked in the last Sell.FRESH
     seconds. Answers how many searches wait. ]]
function Sell.Check(all)
  if not (houseOpen() and C_Timer and C_Timer.After and C_AuctionHouse and C_AuctionHouse.SendSearchQuery) then return 0 end
  local waiting = {}
  for _, key in ipairs(queue) do waiting[key] = true end
  if out then waiting[out.key] = true end
  local only = Sell.Only()
  for _, e in ipairs(have) do
    local scan = scans[e.key]
    if not waiting[e.key] and shownIn(e.id, only) and not Sell.Out(e) and ((all and not (running and scan and scan.t >= since)) or not scan or time() - scan.t >= Sell.FRESH) then
      queue[#queue + 1] = e.key
      waiting[e.key] = true
    end
  end
  total = running and math.max(total, #queue) or #queue
  if not running and #queue > 0 then
    running, began, size, out, queue.again = true, now(), #queue, nil, nil
    since, swept = time(), false
    local mine = chain
    C_Timer.After(0, function() step(mine) end)
  end
  return #queue
end
--[[ How the check stands: searches still to send, and of how many. ]]
function Sell.Checking() return #queue + (out and 1 or 0), total, running end

local function ownOf(r) return (r.containsOwnerItem and "me") or (r.containsAccountItem and "acct") or nil end
local function sortRows(rows) table.sort(rows, function(x, y) return x.price < y.price end) return rows end
local function feed(id, rows)   -- the day's lowest of somebody else's, for the usual price, when the Ledger isn't writing it
  if FA.PartOn("ledger") then return end
  for _, r in ipairs(rows) do if not r.own then Ledger.Seen(id, r.price); return end end
end
function Sell.CommodityResults(id)
  local AH = C_AuctionHouse
  if (AH.GetNumCommoditySearchResults(id) or 0) == 0 and not nothing(id) then return end
  local rows = {}
  for i = 1, AH.GetNumCommoditySearchResults(id) or 0 do
    local r = AH.GetCommoditySearchResultInfo(id, i)
    local price = r and tonumber(r.unitPrice)
    if price and price > 0 then
      local own = ownOf(r)
      local qty, others = r.quantity or 1, own and Ledger.Others(r) or 0
      if others > 0 then rows[#rows + 1] = { price = price, qty = others } end   -- sellers who share the row
      if qty > others then rows[#rows + 1] = { price = price, qty = qty - others, own = own, n = own == "me" and (qty - others) or nil } end
    end
  end
  sortRows(rows)
  for _, e in ipairs(have) do
    if e.id == id and e.commodity then scans[e.key] = { t = time(), rows = rows }; e.usual = Sell.Usual(id) or e.usual end
  end
  feed(id, rows)
  local done = {}
  for _, e in ipairs(have) do if e.id == id and e.commodity then done[e.key] = true end end
  came(id, done)
end
function Sell.ItemResults(key)
  local AH = C_AuctionHouse
  if (AH.GetNumItemSearchResults(key) or 0) == 0 and not nothing(key.itemID) then return end
  local every = (key.itemSuffix or 0) == 0 and (key.itemLevel or 0) == 0   -- a search of every version of the item
  local by, done = {}, {}
  for i = 1, AH.GetNumItemSearchResults(key) or 0 do
    local r = AH.GetItemSearchResultInfo(key, i)
    local price = r and tonumber(r.buyoutAmount)
    if price and price > 0 then
      local suffix = (type(r.itemKey) == "table" and tonumber(r.itemKey.itemSuffix)) or key.itemSuffix or 0
      by[suffix] = by[suffix] or {}
      local own = ownOf(r)
      local qty, others = r.quantity or 1, own and Ledger.Others(r) or 0
      if others > 0 then by[suffix][#by[suffix] + 1] = { price = price, qty = others } end
      if qty > others then by[suffix][#by[suffix] + 1] = { price = price, qty = qty - others, own = own, n = own == "me" and (qty - others) or nil,
        a = own == "me" and r.auctionID or nil } end   -- which auction: so it stops counting once it comes down
    end
  end
  for _, e in ipairs(have) do
    if e.id == key.itemID and not e.commodity then
      local suffix = e.k and e.k.itemSuffix or 0
      if every or suffix == (key.itemSuffix or 0) then scans[e.key] = { t = time(), rows = sortRows(by[suffix] or {}) }; done[e.key] = true end
    end
  end
  came(key.itemID, done)
  if by[0] then feed(key.itemID, by[0]) end
  -- The item's price history is the base item's: the lowest of any version that isn't the player's own goes into it,
  -- so a version nobody is selling can go up at what the others go for.
  local lowest
  for _, rows in pairs(by) do
    for _, r in ipairs(rows) do if not r.own and (not lowest or r.price < lowest) then lowest = r.price end end
  end
  Ledger.Price(key.itemID, lowest)
end

--[[ ---- posting ---- ]]
--[[ No post or cancel yet: the game's answer to the last one is awaited, or the game is not taking requests just now
     (one sent then is dropped without a word). ]]
local busySince, watching = nil, false
local function held()
  local AH = C_AuctionHouse
  if AH and AH.IsThrottledMessageSystemReady and AH.IsThrottledMessageSystemReady() == false then
    busySince = busySince or now()
    if now() - busySince < Sell.BUSY then return true end
  else busySince = nil end
  return now() < waitTill
end
--[[ The wait ends with no event to tell of it: the page is looked at again till it has, so its button never stays
     dim over a wait that is past. ]]
local function waiting()
  local wait = held()
  if wait and not watching and C_Timer and C_Timer.After then
    watching = true
    C_Timer.After(0.25, function()
      watching = false
      if houseOpen() and FA.PartOn("sell") then redraw() end
    end)
  end
  return wait
end
--[[ A scan is under way: the prices of what is in the bags are being asked for ("prices"), or those of the character's
     auctions at the player's asking ("undercuts"); nil with neither. Nothing is posted while the bags' prices are
     asked for, and nothing cancelled during either. A post goes ahead during the auctions' check, which stands back
     for it (Ledger.Hold): the game takes no post while it answers a search. ]]
function Sell.Scanning()
  local what = ((#queue > 0 or running) and "prices") or (FA.PartOn("ledger") and Ledger.CheckLeft() > 0 and "undercuts") or nil
  if what and not watching and C_Timer and C_Timer.After then   -- looked at again till it is over
    watching = true
    C_Timer.After(0.25, function()
      watching = false
      if houseOpen() and FA.PartOn("sell") then redraw() end
    end)
  end
  return what
end
local SCANNING = { prices = "Checking prices...", undercuts = "Checking auctions..." }
--[[ What the next click of Post does: { row, step = "ask" (say yes to a price far under the usual), "confirm" (the game
     asked again) or "post" }, or nil with nothing to post. ]]
function Sell.Next(rows, key)   -- key: that item only (its row clicked), whatever comes before it
  rows = rows or (Sell.Plan())
  for _, row in ipairs(rows) do
    if key ~= nil and row.e.key ~= key then   -- another item's row
    elseif row.state == "ask" then return { row = row, step = "ask" }
    elseif row.state == "post" then
      return { row = row, step = (gameAsks and gameAsks.key == row.e.key and gameAsks.price == row.price) and "confirm" or "post" }
    end
  end
end
--[[ The words on the Post button, and whether a click does anything. ]]
function Sell.NextText(rows)
  rows = rows or (Sell.Plan())
  -- the bags' prices are what a post waits for: with those in, it goes ahead while the auctions are still checked
  if Sell.Scanning() == "prices" then return SCANNING.prices, false end
  local n = Sell.Next(rows)
  if not n then
    local sum = Sell.Sum(rows)
    if sum.wait > 0 then return "Check prices first", false end
    return "Nothing to post", false
  end
  local e, row = n.row.e, n.row
  local what = (row.qty > 1 and (row.qty .. " ") or "") .. e.name .. " at " .. Sell.Money(row.price) .. (row.qty > 1 and " each" or "")
  if n.step == "ask" then return "Yes, post " .. what .. ": under " .. pct(row.rule.ask) .. " of its usual " .. Sell.Money(e.usual), not waiting() end
  if n.step == "confirm" then return "The game asks again. Confirm " .. what, not waiting() end
  return "Post " .. what, not waiting()
end
local lateAt = -60   -- when a press was last told it came while a search was out
--[[ A click of Post, or of an item's row (key: that item's). True when something was asked of the game or settled. ]]
function Sell.Post(key)
  local AH = C_AuctionHouse
  local scanning = Sell.Scanning()
  if not (houseOpen() and FA.PartOn("sell") and AH) or scanning == "prices" then return false end
  local n = Sell.Next(nil, type(key) == "string" and key or nil)
  if not n then return false end
  if scanning == "undercuts" then   -- the auctions' check stands back; with a search of its out, the next click posts
    Ledger.Hold(Sell.HOLD)
    if Ledger.Out() then   -- said, so a press that is heard is never taken for one that isn't
      if now() - lateAt >= 3 then lateAt = now(); FA.Print("Nothing posted: your auctions are being checked. Press again.") end
      return false
    end
  end
  local row, e = n.row, n.row.e
  if waiting() then return false end   -- the question too: it isn't answered by a click meant for the post before it
  if n.step == "ask" then confirmed[e.key], waitTill = row.price, now() + Sell.THINK; redraw(); return true end
  local from = row.from or e
  local loc = location(from.bag, from.slot)
  if not loc then return false end
  local hours, ok, need = row.rule.hours, nil, nil
  if n.step == "confirm" then
    if e.commodity then ok = pcall(AH.ConfirmPostCommodity, loc, hours, row.qty, row.price)
    else ok = pcall(AH.ConfirmPostItem, loc, hours, row.qty, nil, row.price) end
  elseif e.commodity then ok, need = pcall(AH.PostCommodity, loc, hours, row.qty, row.price)
  else ok, need = pcall(AH.PostItem, loc, hours, row.qty, nil, row.price) end
  if not ok then actedAt = now(); FA.Print("The game didn't take the post of " .. FA.Esc(e.name) .. "."); return false end
  if need == true then gameAsks = { key = e.key, price = row.price }; redraw(); return true end
  gameAsks = nil
  local at, had = now(), e.count
  posted[e.key] = at
  if e.pieces then   -- which pieces were there to go: those gone from the bags next are up
    local guids = {}
    for _, x in ipairs(e.pieces) do if x.guid then guids[x.guid] = true end end
    pending[e.key] = { id = e.id, guids = guids, qty = row.qty, at = time() }
  end
  last[e.key] = { qty = row.qty, price = row.price, low = row.low, dep = row.dep }
  waitTill, actedAt = now() + Sell.WAIT, now()
  -- It is up once the game says so (AUCTION_HOUSE_AUCTION_CREATED). The game drops without a word a post it doesn't
  -- take for the player's own act: with no answer in time, the item is offered again and the player told.
  sentN = sentN + 1
  sent = { key = e.key, name = e.name, price = row.price, qty = row.qty, n = sentN,
    lead = row.low == nil or row.price < row.low }   -- under everybody else's: whoever matches it comes after
  local mine = sentN
  C_Timer.After(Sell.WAIT + 0.1, function()
    if not (sent and sent.n == mine) then return end
    posted[sent.key], last[sent.key] = nil, nil
    FA.Print("The game gave no answer to the post of " .. FA.Esc(sent.name) .. ": it is not up." ..
      (Sell.KeyIsWheel() and " With the wheel as the Post key, turn it with the pointer off the auction house window." or ""))
    sent = nil
    redraw()
  end)
  -- The bags have the last word. What is still all there a while after was not put up, whatever was heard: it is
  -- offered again, and the auction counted as the player's own is taken back out of what was found.
  C_Timer.After(Sell.STAY, function()
    if posted[e.key] ~= at or not houseOpen() then return end
    Sell.ReadBags()
    posted[e.key] = nil
    local count = 0
    for _, x in ipairs(have) do if x.key == e.key then count = x.count end end
    if count >= had then
      last[e.key] = nil
      local scan = scans[e.key]
      if scan then for i = #scan.rows, 1, -1 do if scan.rows[i].post == mine then table.remove(scan.rows, i) end end end
      if sent and sent.n == mine then sent = nil end
      FA.Print(FA.Esc(e.name) .. " is still in your bags: the game did not put it up. It is offered again.")
    end
    redraw()
  end)
  redraw()
  return true
end

--[[ ---- the auctions that are undercut ----
     From the Ledger's record of the character's auctions and its checks of their prices. One that is undercut is
     offered for cancelling when posting it again would get a price: not when the lowest is under its floor.
     { { rec, standing, by, cancel = true or false, why }, ... }, each in its place. ]]
local function seatUps()   -- a place for each auction up that has none yet: by name, after those that have
  local new = {}
  for _, rec in ipairs(Ledger.Live(char())) do
    if rec.a then
      if not upSeat[rec.a] and not gone[rec.a] then new[#new + 1] = rec end
      upRec[rec.a], upLeft[rec.a] = rec, Ledger.Left(rec)
    end
  end
  table.sort(new, function(x, y)
    if x.name ~= y.name then return x.name < y.name end
    return x.a < y.a
  end)
  for _, rec in ipairs(new) do upOrder[#upOrder + 1] = rec.a; upSeat[rec.a] = #upOrder end
end
local function inPlace(x, y) return (upSeat[x.rec.a] or 0) < (upSeat[y.rec.a] or 0) end
--[[ Why the cancel rule leaves an auction up whatever is ahead of it, in words; nil when it doesn't. ]]
local function keptUp(rec, rule, alts, ending)   -- alts: the items other characters sell, read once for the whole list; ending: it comes down for its time left, so cLeft is not asked
  if rule.cLeast > 0 and rec.price < rule.cLeast then return "Left up: priced under " .. Sell.Money(rule.cLeast) end
  local left = not ending and rec.ends and rec.ends - time()
  if left and rule.cLeft == "short" and left < 1800 then return "Left up: under 30 minutes left" end
  if left and rule.cLeft == "medium" and left < 7200 then return "Left up: under 2 hours left" end
  local whole = rec.price * (rec.qty or 1)
  if rule.cDep == "cap" and rec.dep and rec.dep > 0 and whole > 0 and rec.dep * 100 > whole * rule.cDepPct then return "Left up: deposit over " .. pct(rule.cDepPct) .. " of its price" end
  if rule.cOwn and alts()[rec.id] then return "Left up: your other character sells it" end
end
--[[ An auction that is the cheapest, and would get enough more posted again (the rule's cUp and cUpBy): its row,
     { rec, standing = "cheapest", raise = true, cancel, why, price }; nil for any other. ]]
local function raiseOf(rec, standing, alts)
  if standing ~= "cheapest" or not rec.ck or time() - rec.ck > Sell.OLD or Sell.Never(rec.id) then return nil end
  local rule = Sell.Rule(rec.id)
  if not rule.cUp then return nil end
  local vendor = vendorOf(rec.id)
  if vendor == nil then return nil end
  local p = Sell.Price(rule, { low = rec.low, vendor = vendor, usual = Sell.Usual(rec.id) })
  if p.hold or not p.price or p.price <= rec.price or p.price * 100 < rec.price * (100 + rule.cUpBy) then return nil end
  local row = { rec = rec, standing = standing, raise = true, cancel = true, why = "Could go up to " .. Sell.Money(p.price), price = p.price }
  local kept = keptUp(rec, rule, alts)
  if kept then row.cancel, row.kept, row.why = false, true, kept end
  return row
end
--[[ An auction about to run out, which the rule (cEnd) takes down to go up afresh, undercut or not: its row,
     { rec, standing, ending = true, cancel, why, old = true when its price isn't known }; nil for any other. ]]
local function endOf(rec, standing, alts)
  local left = rec.ends and rec.ends - time()
  if not left or left <= 0 or Sell.Never(rec.id) then return nil end
  local rule = Sell.Rule(rec.id)
  if not ((rule.cEnd == "short" and left < 1800) or (rule.cEnd == "medium" and left < 7200)) then return nil end
  local row = { rec = rec, standing = standing, ending = true, cancel = true, why = "Runs out in under " .. (rule.cEnd == "short" and "30 minutes" or "2 hours") }
  if standing == nil or not rec.ck or time() - rec.ck > Sell.OLD then row.old = true end
  local kept = keptUp(rec, rule, alts, true)
  if kept then row.cancel, row.kept, row.why = false, true, kept end
  return row
end
local function altsOnce()   -- the Ledger's record is long: read once, and only when a rule asks
  local ids
  return function() ids = ids or Ledger.AltItems(); return ids end
end
--[[ While a page is drawn (Sell.Still(true) ... Sell.Still(false)) nothing changes, and the list of auctions and the
     plan for the bags are each worked out once however many parts of the page ask for them. ]]
function Sell.Still(on)
  still = math.max(0, still + (on and 1 or -1))
  stillRows, stillPlan = nil, nil
end
function Sell.Undercut()
  if still > 0 and stillRows then return stillRows end
  local rows = {}
  if not FA.PartOn("ledger") then return rows end
  seatUps()
  local only = Sell.Only()
  local alts, live = altsOnce(), Ledger.Live(char())
  local ups = {}   -- item id -> how many of the character's auctions of it are up
  for _, rec in ipairs(live) do if not cancelled[rec.a] then ups[rec.id] = (ups[rec.id] or 0) + 1 end end
  for _, rec in ipairs(live) do
    local standing, by = Ledger.Standing(rec)
    local raise = not cancelled[rec.a] and shownIn(rec.id, only) and (endOf(rec, standing, alts) or raiseOf(rec, standing, alts)) or nil
    if raise then
      if raise.cancel and passedUp[rec.a] then raise.cancel, raise.skip, raise.why = false, true, "Skipped" end
      rows[#rows + 1] = raise
    elseif (standing == "undercut" or standing == "matched") and not cancelled[rec.a] and shownIn(rec.id, only) then
      local row = { rec = rec, standing = standing, by = by, cancel = false }
      local rule = Sell.Rule(rec.id)
      -- A seller at the same price who came after counts as undercutting, wherever the search lists them (the
      -- player's rule, 2026-12-15 and 16): rec.later, by the auctions' ids. So does one listed ahead, who sells first
      -- (rec.ahead). Where the answer didn't hold the auction, two signs stand in: it went up under everybody's
      -- price, or was once seen with nobody at its price.
      local later
      if rec.later or rec.ahead ~= nil then later = standing == "matched" and (rec.later == true or rec.ahead > 0)
      else later = standing == "matched" and (rec.clr == true or Sell.Lead(rec.a)) end
      if later and not rule.cSame then later, row.same = false, true end   -- the rule leaves a seller at its price alone
      if later then row.standing, row.matched = "undercut", true end
      if standing == "matched" and not later then row.why = row.same and "Left up: same price" or rec.ahead == 0 and "Matched: they posted before you" or "Matched by another seller"
      elseif not rec.ck or time() - rec.ck > Sell.OLD then row.old, row.why = true, "Stale price: Check prices"
      elseif Sell.Never(rec.id) then row.why = "Left up: Never sell"
      else
        local vendor = vendorOf(rec.id)
        local p = vendor == nil and { loading = true, hold = "" } or Sell.Price(rule, { low = rec.low, vendor = vendor, usual = Sell.Usual(rec.id) })
        local kept
        if p.loading then row.why = "Left up: item still loading"
        elseif p.hold and rule.cFloor then row.why = "Left up: lowest under floor"
        elseif rule.cAhead == "more" and rec.ahead ~= nil and rec.ahead <= rule.cAheadN then kept = "Left up: only " .. rec.ahead .. " ahead"
        elseif not later and rule.cGap == "pct" and by * 100 <= rec.price * rule.cGapPct then kept = "Left up: undercut by " .. pct(rule.cGapPct) .. " or less"
        elseif not later and rule.cGap == "amount" and by <= rule.cGapAmount then kept = "Left up: undercut by " .. Sell.Money(rule.cGapAmount) .. " or less"
        else
          kept = keptUp(rec, rule, alts)
          if not kept then
            row.cancel, row.why = true, later and "Matched by a later seller" or ("Undercut by " .. Sell.Money(by))
            if not p.hold then row.price = p.price end
          end
        end
        if kept then row.kept, row.why = true, kept end
      end
      if row.cancel and passedUp[rec.a] then row.cancel, row.skip, row.why = false, true, "Skipped" end
      rows[#rows + 1] = row
    end
  end
  table.sort(rows, inPlace)
  -- the last one up of an item stays up where the rule says so: with every auction of it to come down, the last in
  -- the list is kept, and comes down once another is up again
  local down = {}
  for _, row in ipairs(rows) do if row.cancel then down[row.rec.id] = (down[row.rec.id] or 0) + 1 end end
  for i = #rows, 1, -1 do
    local row = rows[i]
    local id = row.rec.id
    if row.cancel and down[id] and down[id] >= (ups[id] or 0) and Sell.Rule(id).cOne then
      row.cancel, row.kept, row.why, row.price = false, true, "Left up: your last one up", nil
      down[id] = nil
    end
  end
  if still > 0 then stillRows = rows end
  return rows
end
--[[ The character's auctions that are up and not in Sell.Undercut's list: { { rec, standing = "cheapest", "version" or
     nil (its price not checked yet), old = true when the check is long past }, ... }, by name. With that list they
     are every auction the character has up, each with how it stands. ]]
function Sell.Lead(a) return a ~= nil and data().lead[a] ~= nil end
function Sell.SetLead(a) if a then data().lead[a] = time() end end
function Sell.Fine()
  local rows = {}
  if not FA.PartOn("ledger") then return rows end
  local only, alts = Sell.Only(), altsOnce()
  for _, rec in ipairs(Ledger.Live(char())) do
    local standing = Ledger.Standing(rec)
    if standing ~= "undercut" and standing ~= "matched" and not cancelled[rec.a] and shownIn(rec.id, only) and not endOf(rec, standing, alts) and not raiseOf(rec, standing, alts) then
      rows[#rows + 1] = { rec = rec, standing = standing, old = standing ~= nil and (not rec.ck or time() - rec.ck > Sell.OLD) or nil }
    end
  end
  table.sort(rows, inPlace)
  return rows
end
--[[ Every auction the character has had up this visit, each in its place: Sell.Undercut's and Sell.Fine's rows, with
     under = true or false (undercut or not; nil while its price isn't known), and those no longer offered, with
     state = "cancelling", "cancelled", "refused" (the game won't cancel it) or "ended" (sold, or run out), left =
     how many it holds, or held. ]]
function Sell.Up()
  local rows, by = {}, {}
  if not FA.PartOn("ledger") then return rows end
  local only = Sell.Only()
  for _, row in ipairs(Sell.Undercut()) do
    if row.rec.a then by[row.rec.a] = row end
    if not row.old then row.under = row.standing == "undercut" end
  end
  for _, row in ipairs(Sell.Fine()) do
    if row.rec.a then by[row.rec.a] = row end
    if row.standing ~= nil and not row.old then row.under = false end
  end
  for _, a in ipairs(upOrder) do
    local rec = upRec[a]
    if shownIn(rec.id, only) then
      local row = by[a]
      if not row then
        row = { rec = rec, state = refused[a] and "refused" or gone[a] and "cancelled" or cancelled[a] and "cancelling" or "ended" }
        if row.state == "refused" then row.under = true end
      end
      row.left = upLeft[a]
      rows[#rows + 1] = row
    end
  end
  return rows
end
--[[ The records of the auctions up, as the Undercut page lists them, and after those the ones it is narrowed past. ]]
function Sell.UpOrder()
  seatUps()
  local out, rest, only = {}, {}, Sell.Only()
  for _, a in ipairs(upOrder) do
    local to = shownIn(upRec[a].id, only) and out or rest
    to[#to + 1] = upRec[a]
  end
  for _, rec in ipairs(rest) do out[#out + 1] = rec end
  return out
end
--[[ The auction the page lights (its id): the one whose cancel the game has yet to answer, else the one Cancel takes next. ]]
function Sell.CurrentUp(rows)
  if cancelling and asks[cancelling] and not gone[cancelling] and now() < waitTill then return cancelling, true end
  local row = Sell.NextCancel(rows)
  return row and row.rec.a or nil, false
end
--[[ How long ago an auction's price was checked, in a few letters: "now", "4 min", "2 h"; "-" when it never was. ]]
function Sell.Ago(t)
  if not t then return "-" end
  local s = math.max(0, time() - t)
  if s < 60 then return "now" end
  if s < 3600 then return math.floor(s / 60) .. " min" end
  return math.floor(s / 3600) .. " h"
end
--[[ Skipping, for the visit: an item is passed over by Post, an auction by Cancel, till the auction house is shut or
     the skips are dropped. Sell.SkipNext and Sell.SkipCancel skip what the next click would act on. ]]
function Sell.Passed(key) return passed[key] == true end
function Sell.Pass(key, on) passed[key] = on and true or nil; redraw() end
function Sell.PassCount()
  local n = 0
  for _ in pairs(passed) do n = n + 1 end
  for _ in pairs(passedUp) do n = n + 1 end
  return n
end
function Sell.DropSkips() passed, passedUp = {}, {}; redraw() end
function Sell.SkipNext()
  local n = Sell.Next()
  if not n then return false end
  passed[n.row.e.key] = true
  gameAsks = nil
  redraw()
  return true
end
function Sell.SkipCancel()
  local row
  for _, r in ipairs(Sell.Undercut()) do if r.cancel then row = r; break end end
  if not row then return false end
  passedUp[row.rec.a] = true
  redraw()
  return true
end
function Sell.NextCancel(rows, id)   -- id: that auction only (its row clicked)
  for _, row in ipairs(rows or Sell.Undercut()) do if row.cancel and (id == nil or row.rec.a == id) then return row end end
end
function Sell.CancelText(rows)
  local scanning = Sell.Scanning()
  if scanning then return SCANNING[scanning], false end
  local row = Sell.NextCancel(rows)
  if not row then return "Nothing to cancel", false end
  local rec = row.rec
  local left = Ledger.Left(rec)
  return "Cancel " .. (left > 1 and (left .. " ") or "") .. rec.name .. " at " .. Sell.Money(rec.price), not waiting()
end
--[[ One of the character's auctions is down by the player's own cancelling. ]]
local function takenDown(id)
  asks[id] = nil
  if gone[id] then return end
  gone[id] = true
  -- A stackable item's auctions are one row a price, with no auction named: what was cancelled is taken off it.
  local rec
  for _, r in ipairs(FA.PartOn("ledger") and Ledger.Auctions(nil, char()) or {}) do if r.a == id then rec = r end end
  if rec then
    local n = Ledger.Left(rec)
    for _, e in ipairs(have) do
      local scan = e.commodity and e.id == rec.id and scans[e.key]
      local named = false   -- a row that is this very auction, put up since the check: it stops counting by itself
      for _, r in ipairs(scan and scan.rows or {}) do if r.a == id then named = true end end
      if scan and not named then
        for i = #scan.rows, 1, -1 do
          local r = scan.rows[i]
          if n > 0 and r.own == "me" and r.a == nil and r.price == rec.price then
            local off = math.min(n, r.n or r.qty or 0)
            n = n - off
            r.n, r.qty = (r.n or r.qty or 0) - off, (r.qty or 0) - off
            if r.qty <= 0 then table.remove(scan.rows, i) elseif r.n <= 0 then r.own, r.n = nil, nil end
          end
        end
      end
    end
  end
end
--[[ A cancel is over when the game says so (AUCTION_CANCELED), or when its list of the character's auctions, asked for
     anew, has the auction no longer. The event doesn't always come, and what was written of the auction before is no
     proof that it is still up: only the game's own list is. ]]
local function askList() if C_AuctionHouse and C_AuctionHouse.QueryOwnedAuctions then pcall(C_AuctionHouse.QueryOwnedAuctions, {}) end end
local function watchCancel(id, at, left)
  if not (C_Timer and C_Timer.After) then return end
  C_Timer.After(Sell.STAY, function()
    if not asks[id] or asks[id].at ~= at or not houseOpen() then return end
    askList()
    if left > 1 then watchCancel(id, at, left - 1) end
  end)
end
--[[ The game's list has come. A cancelled auction that is gone from it is down. One the list still has a good while
     after, and again at a second look, was not cancelled: it is offered again, and the player told (not of a cancel
     from before the auction house was last shut). ]]
local function settleCancels()
  local AH = C_AuctionHouse
  if next(asks) == nil or not (houseOpen() and AH and AH.GetNumOwnedAuctions and AH.GetOwnedAuctionInfo) then return end
  local up = {}
  for i = 1, AH.GetNumOwnedAuctions() or 0 do
    local o = AH.GetOwnedAuctionInfo(i)
    if o and o.auctionID and o.status ~= 1 then up[o.auctionID] = true end
  end
  local full = not AH.HasFullOwnedAuctionResults or AH.HasFullOwnedAuctionResults() == true
  local over, t = {}, now()
  for id, ask in pairs(asks) do
    if not up[id] then
      if full then over[#over + 1] = id end
    elseif t - ask.at >= Sell.STAY then
      if not ask.seen and not ask.quiet then ask.seen = t
      elseif ask.quiet or t - ask.seen >= Sell.STAY - 1 then
        asks[id], cancelled[id] = nil, nil
        if not ask.quiet then FA.Print("The game did not cancel the auction of " .. FA.Esc(ask.name) .. ": it is offered again.") end
      end
    end
  end
  for _, id in ipairs(over) do takenDown(id) end
end

--[[ A click of Cancel: the next undercut auction is taken down. A click of an undercut auction's row (only: its
     auction id): that one is. ]]
function Sell.Cancel(only)
  local AH = C_AuctionHouse
  if not (houseOpen() and FA.PartOn("sell") and AH and AH.CancelAuction) or Sell.Scanning() or waiting() then return false end
  local row = Sell.NextCancel(nil, type(only) == "number" and only or nil)
  if not row then return false end
  local id = row.rec.a
  if AH.CanCancelAuction then
    local ok, can = pcall(AH.CanCancelAuction, id)
    if ok and can == false then
      cancelled[id], actedAt, refused[id] = now(), now(), true
      FA.Print("The game won't cancel the auction of " .. FA.Esc(row.rec.name) .. " (it may have a bid, or be sold already).")
      redraw()
      return false
    end
  end
  if not pcall(AH.CancelAuction, id) then return false end
  local at, name = now(), row.rec.name
  cancelled[id] = at
  waitTill, actedAt = now() + Sell.WAIT, now()
  asks[id], cancelling = { at = at, name = name }, id
  watchCancel(id, at, 5)
  redraw()
  return true
end

--[[ Why a press of the Post key (cancel: of the Cancel key) did nothing, in words; nil while the answer to the last post
     or cancel is awaited, or one was just made: the wheel turns faster than the game answers. ]]
function Sell.WhyNot(cancel)
  if not houseOpen() then return nil end
  local scanning = Sell.Scanning()
  if scanning == "prices" then return "prices are still being checked." end
  if scanning and cancel then return "your auctions are still being checked." end
  if scanning then return nil end
  if sent or now() < waitTill or now() - actedAt < 5 then return nil end
  if cancel then
    if not Sell.NextCancel() then return "no auction of yours is known to be undercut. Check prices looks again." end
  else
    local rows = Sell.Plan()
    if not Sell.Next(rows) then
      return Sell.Sum(rows).wait > 0 and "click Check prices first." or "no item in the list is ready to post."
    end
  end
  return "the auction house is busy. Try again in a moment."
end

--[[ ---- the game's events ---- ]]
Sell.EVENTS = { "AUCTION_HOUSE_SHOW", "AUCTION_HOUSE_CLOSED", "BAG_UPDATE_DELAYED", "COMMODITY_SEARCH_RESULTS_UPDATED",
  "ITEM_SEARCH_RESULTS_UPDATED", "AUCTION_HOUSE_AUCTION_CREATED", "AUCTION_HOUSE_POST_ERROR", "AUCTION_CANCELED", "OWNED_AUCTIONS_UPDATED",
  "AUCTION_HOUSE_THROTTLED_SYSTEM_READY" }
function Sell.OnEvent(event, a)
  if not FA.PartOn("sell") then
    if event == "AUCTION_HOUSE_SHOW" then isOpen = true elseif event == "AUCTION_HOUSE_CLOSED" then isOpen, scans = false, {}; newVisit() end
    return
  end
  if event == "AUCTION_HOUSE_SHOW" then
    if not isOpen then newVisit() end
    isOpen = true
    if FA.HookSellTab then FA.HookSellTab() end   -- the tab, if the window wasn't there to put it on before
    Sell.ReadBags()
  elseif event == "AUCTION_HOUSE_CLOSED" then
    isOpen = false
    newVisit()
    queue, total, running, chain, gameAsks = {}, 0, false, chain + 1, nil
    for _, ask in pairs(asks) do ask.quiet, ask.seen = true, nil end
    scans = {}   -- the prices found are the visit's: the next visit checks again
  elseif event == "BAG_UPDATE_DELAYED" then
    if not houseOpen() then return end
    local before, after = {}, {}
    for _, e in ipairs(have) do before[e.key] = e.count end
    Sell.ReadBags()
    for _, e in ipairs(have) do after[e.key] = e.count end
    -- what was posted and has left the bags, or is fewer now, is up: the rest of it can go next
    for key in pairs(posted) do if after[key] ~= before[key] then posted[key] = nil end end
  elseif event == "COMMODITY_SEARCH_RESULTS_UPDATED" then
    if a and C_AuctionHouse and C_AuctionHouse.GetNumCommoditySearchResults then Sell.CommodityResults(a) end
  elseif event == "ITEM_SEARCH_RESULTS_UPDATED" then
    if type(a) == "table" and a.itemID and C_AuctionHouse and C_AuctionHouse.GetNumItemSearchResults then Sell.ItemResults(a) end
  elseif event == "AUCTION_HOUSE_AUCTION_CREATED" then
    waitTill = 0
    if sent and sent.lead and type(a) == "number" then Sell.SetLead(a) end
    if sent then
      -- the auction just put up is the player's own lowest: what is left of the item matches it
      local scan = scans[sent.key]
      if scan then scan.rows[#scan.rows + 1] = { price = sent.price, qty = sent.qty, own = "me", n = sent.qty, post = sent.n, a = type(a) == "number" and a or nil }; sortRows(scan.rows) end
      sent = nil
      redraw()
    end
  elseif event == "AUCTION_CANCELED" then
    waitTill = 0
    if a and (asks[a] or next(asks) == nil) then takenDown(a)
    elseif next(asks) ~= nil then   -- another auction named than the one asked for: the list says which are still up
      if a then takenDown(a) end
      askList()
    end
  elseif event == "OWNED_AUCTIONS_UPDATED" then
    settleCancels()
  elseif event == "AUCTION_HOUSE_POST_ERROR" then
    if sent then last[sent.key] = nil end
    waitTill, gameAsks, posted, sent = 0, nil, {}, nil
  end
  redraw()
end

--[[ The part's own ear, made the first time it is on with the auction house there: till then nothing is heard. ]]
function Sell.Hook()
  if hooked or not FA.PartOn("sell") then return hooked end
  hooked = true
  frame = CreateFrame("Frame")
  for _, e in ipairs(Sell.EVENTS) do
    if not pcall(frame.RegisterEvent, frame, e) then FA.Print("The game has no event " .. e .. ", so Auction Buddy won't hear it.") end
  end
  frame:SetScript("OnEvent", function(_, event, a) Sell.OnEvent(event, a) end)
  -- made as the auction house opens: its opening has been heard by others already
  local shown = type(AuctionHouseFrame) == "table" and AuctionHouseFrame.IsShown and AuctionHouseFrame:IsShown() == true
  if shown then Sell.OnEvent("AUCTION_HOUSE_SHOW") end
  if FA.HookSellTab then FA.HookSellTab() end
  return true
end
--[[ The switch turned: on, the part starts if the auction house is there; off, its page goes and its searches stop. ]]
function Sell.Sync()
  if FA.PartOn("sell") then
    if type(AuctionHouseFrame) == "table" then Sell.Hook() end
    if FA.HookSellTab then FA.HookSellTab() end
  else
    queue, total, running, chain, gameAsks, out = {}, 0, false, chain + 1, nil, nil
    if FA.HookSellTab then FA.HookSellTab() end   -- its tab, if there is one, is put away
  end
  redraw()
end

--[[ /fa sell ...: the words after it. ]]
function Sell.Command(rest)
  local cmd, arg = (rest or ""):match("^%s*(%S*)%s*(.-)%s*$")
  cmd = cmd:lower()
  if cmd == "check" then
    if not houseOpen() then FA.Print("Open the auction house first.") else FA.Print("Checking " .. Sell.Check(true) .. " prices.") end
  elseif cmd == "never" then
    local id = tonumber(arg) or tonumber((arg:match("item:(%d+)")))
    if not id then FA.Print("/fa sell never, then an item's link (shift-click it) or its number.")
    elseif Sell.Never(id) then Sell.SetNever(id, nil); FA.Print("It is offered for sale again."); redraw()
    else Sell.SetNever(id, "account"); FA.Print("It is never offered for sale. The same command again takes that back."); redraw() end
  else
    FA.Print("Auction Buddy is a tab in the auction house window, after its own tabs.")
    FA.Print("/fa sell check  ask the price of everything in the list")
    FA.Print("/fa sell never [item]  never offer an item, or offer it again")
    FA.Print("Post key, on the Sell page: Shift + mouse wheel, the wheel alone, or a key, clicks Post while the page is up")
    FA.Print("/click ForeverArmourySellPost  in a macro, the Post button")
  end
end
