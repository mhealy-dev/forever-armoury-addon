-- The game as the Sell part meets it: enough of its API to load the addon's spine, the Ledger and its window's file,
-- Sell.lua and SellUI.lua, with bags, an auction house that answers searches and takes posts and cancels, and a clock.
-- test/sell.py runs each scenario in a runtime of its own.
local now = 100
local frames, timers, printed = {}, {}, {}
function chatLines() return printed end
strings = {}
-- items: id -> { name, quality, vendor = copper, class, kind, stack = sold by the piece, ilvl }
items = {
  [2770] = { name = "Copper Ore", quality = 1, vendor = 5, class = 7, kind = "Trade Goods", stack = true, ilvl = 10 },
  [2447] = { name = "Peacebloom", quality = 1, vendor = 10, class = 7, kind = "Trade Goods", stack = true, ilvl = 5 },
  [765] = { name = "Silverleaf", quality = 1, vendor = 10, class = 7, kind = "Trade Goods", stack = true, ilvl = 5 },
  [4306] = { name = "Silk Cloth", quality = 1, vendor = 150, class = 7, kind = "Trade Goods", stack = true, ilvl = 30 },
  [1210] = { name = "Shadowgem", quality = 2, vendor = 250, class = 7, kind = "Trade Goods", stack = true, ilvl = 20 },
  [3299] = { name = "Fractured Canine", quality = 0, vendor = 21, class = 15, kind = "Miscellaneous", stack = true, ilvl = 1 },
  [15215] = { name = "Furious Falchion", quality = 2, vendor = 9000, class = 2, kind = "Weapon", ilvl = 44 },
  [2565] = { name = "Rod of Molten Fire", quality = 3, vendor = 2000, class = 2, kind = "Weapon", ilvl = 28 },
  [6948] = { name = "Hearthstone", quality = 1, vendor = 0, class = 15, kind = "Miscellaneous", nosell = true, ilvl = 1 },
}
bags = { [0] = {}, {}, {}, {}, {} }   -- bag -> slot -> { id, count, bound, suffix, set }
market = {}        -- item id -> { { price, qty, own = "me" | "acct" | nil, suffix }, ... } as the house lists it
ah = { sent = {}, posts = {}, cancels = {}, askAgain = false, refuse = false, throttled = false, queried = 0, noCancel = {} }
owned = {}         -- the character's auctions, as the game lists them
alt = false

local function obj(name)
  local o = { scripts = {}, heard = {}, shown = true, name = name }
  local methods = {
    SetScript = function(self, n, f) self.scripts[n] = f end,
    HookScript = function(self, n, f) local old = self.scripts[n]; self.scripts[n] = function(...) if old then old(...) end; f(...) end end,
    GetScript = function(self, n) return self.scripts[n] end,
    Show = function(self) self.shown = true end,
    Hide = function(self) self.shown = false end,
    SetShown = function(self, on) self.shown = on and true or false end,
    IsShown = function(self) return self.shown end,
    GetStringWidth = function(self) return #(self.text or "") * 6 end,
    GetWidth = function(self) return self.w or 800 end,
    GetHeight = function(self) return self.h or 400 end,
    SetSize = function(self, w, h) self.w, self.h = w, h end,
    SetWidth = function(self, w) self.w = w end,
    SetScale = function(self, n) self.scale = n end,
    ClearAllPoints = function(self) self.points = {} end,
    SetPoint = function(self, where, a, b, c, d)
      self.points = rawget(self, "points") or {}
      local x, y = a, b
      if type(a) ~= "number" then x, y = c, d end
      if type(where) == "string" then self.points[where] = { x or 0, y or 0 } end
    end,
    SetHeight = function(self, h) self.h = h end,
    SetText = function(self, t) self.text = t end,
    GetText = function(self) return self.text or "" end,
    HasFocus = function() return false end,
    ClearFocus = function(self) if self.scripts.OnEditFocusLost then self.scripts.OnEditFocusLost(self) end end,
    CreateFontString = function() local t = obj(); strings[#strings + 1] = t; return t end,
    CreateTexture = function() return obj() end,
    CreateLine = function() return obj() end,
    RegisterEvent = function(self, e) self.heard[e] = true end,
    UnregisterEvent = function(self, e) self.heard[e] = nil end,
    AddMessage = function() end,
  }
  return setmetatable(o, { __index = function(_, k) return methods[k] or function() end end })
end
function CreateFrame(_, name) local f = obj(name); frames[#frames + 1] = f; if name then _G[name] = f end return f end
UIParent, WorldFrame, GameTooltip = obj(), obj(), obj()
DEFAULT_CHAT_FRAME = { AddMessage = function(_, text) printed[#printed + 1] = tostring(text) end }
C_AddOns = { IsAddOnLoaded = function() return false end }
function UnitClass() return "Priest", "PRIEST" end
function UnitName() return "Seller" end
function GetRealmName() return "Realm" end
function GetMoney() return 1000000 end
function hooksecurefunc(a, b, c)
  if type(a) == "table" then local old = a[b]; a[b] = function(...) local r = { old(...) }; c(...); return unpack(r) end
  else local old = _G[a]; _G[a] = function(...) local r = { old(...) }; b(...); return unpack(r) end end
end
function GetTime() return now end
local T0 = os.time()
time, date = function() return T0 + math.floor(now or 0) end, os.date   -- the game's clock moves with the test's
function IsAltKeyDown() return alt end
shift, ctrl, mouseDown, combat = false, false, false, false
bindings = {}      -- key -> the button it clicks, while an override binding is on
function IsShiftKeyDown() return shift end
function IsControlKeyDown() return ctrl end
function IsMouseButtonDown() return mouseDown end
function InCombatLockdown() return combat end
function SetOverrideBindingClick(_, _, key, button, as) bindings[key] = button .. ":" .. tostring(as) end
function ClearOverrideBindings() bindings = {} end
function GetBindingAction(key) return bindings[key] and ("CLICK " .. bindings[key]) or "" end
function HandleModifiedItemClick() end
C_Timer = { After = function(d, f) timers[#timers + 1] = { at = now + d, f = f } end }
SlashCmdList = {}
ItemLocation = { CreateFromBagAndSlot = function(_, bag, slot) return { bag = bag, slot = slot } end }
local function linkOf(it) return "|cffffffff|Hitem:" .. it.id .. "::::::" .. (it.suffix or "") .. "|h[" .. items[it.id].name .. "]|h|r" end
C_Container = {
  GetContainerNumSlots = function() return 16 end,
  GetContainerItemInfo = function(b, s)
    local it = bags[b] and bags[b][s]
    if not it then return nil end
    return { itemID = it.id, stackCount = it.count or 1, quality = items[it.id].quality, isBound = it.bound == true, hyperlink = linkOf(it), iconFileID = 134400 }
  end,
  GetContainerItemEquipmentSetInfo = function(b, s) local it = bags[b] and bags[b][s]; return it ~= nil and it.set == true end,
}
C_Item = {
  GetItemInfo = function(x)
    local id = tonumber(x) or tonumber(tostring(x):match("item:(%d+)"))
    local it = id and items[id]
    if it then return it.name, "|Hitem:" .. id .. "|h[" .. it.name .. "]|h", it.quality, it.ilvl, 1, it.kind, "", 20, "", 134400, it.vendor, it.class end
  end,
}
local function at(loc) return bags[loc.bag] and bags[loc.bag][loc.slot] end
C_Item.GetItemGUID = function(loc) local it = at(loc); return it and it.guid end   -- each slot's own id, as give() set it
local function listed(id, suffix)
  local rows = {}
  for _, r in ipairs(market[id] or {}) do if suffix == nil or (r.suffix or 0) == suffix then rows[#rows + 1] = r end end
  if not ah.merged then return rows end
  -- the last search didn't ask for the player's own apart: everybody at one price is one row, with one auction named
  local out, at = {}, {}
  for _, r in ipairs(rows) do
    local key = r.price .. ":" .. (r.suffix or 0)
    local one = at[key]
    if not one then one = { price = r.price, qty = 0, suffix = r.suffix, owners = 0, mine = 0, seen = {} }; at[key] = one; out[#out + 1] = one end
    one.qty = one.qty + r.qty
    local who = r.own or ("s" .. #out .. ":" .. one.qty)
    if not one.seen[who] then one.seen[who] = true; one.owners = one.owners + 1 end
    if r.own == "me" then one.own, one.mine = "me", one.mine + r.qty end
    one.auction = one.auction or r.auction
  end
  return out
end
local function take(id, qty, loc)   -- out of the bags, a slot at a time: the slot named first
  local first = loc and at(loc)
  if first and first.id == id and qty > 0 then
    local n = math.min(qty, first.count or 1)
    first.count, qty = (first.count or 1) - n, qty - n
    if first.count <= 0 then bags[loc.bag][loc.slot] = nil end
  end
  for b = 0, 4 do for s = 1, 16 do
    local it = bags[b][s]
    if it and it.id == id and qty > 0 then
      local n = math.min(qty, it.count or 1)
      it.count, qty = (it.count or 1) - n, qty - n
      if it.count <= 0 then bags[b][s] = nil end
    end
  end end
end
local function put(kind, loc, hours, qty, price)
  local it = at(loc)
  if ah.deaf then return false end   -- the game drops the post without a word
  if ah.stuck then C_Timer.After(0.1, function() fire("AUCTION_HOUSE_AUCTION_CREATED", 1) end) return false end   -- answered, yet nothing leaves the bags
  if ah.refuse then C_Timer.After(0.1, function() fire("AUCTION_HOUSE_POST_ERROR") end) return false end
  ah.posts[#ah.posts + 1] = { kind = kind, id = it.id, hours = hours, qty = qty, price = price }
  market[it.id] = market[it.id] or {}
  table.insert(market[it.id], { price = price, qty = qty, own = "me", suffix = it.suffix })
  take(it.id, qty, loc)
  C_Timer.After(0.1, function() fire("AUCTION_HOUSE_AUCTION_CREATED", 9000 + #ah.posts); fire("BAG_UPDATE_DELAYED") end)
  return false
end
C_AuctionHouse = {
  IsSellItemValid = function(loc) local it = at(loc); return it ~= nil and not items[it.id].nosell end,
  GetItemCommodityStatus = function(loc) local it = at(loc); return it and items[it.id].stack and 2 or 1 end,
  GetItemKeyFromItem = function(loc) local it = at(loc); return { itemID = it.id, itemLevel = 0, itemSuffix = it.suffix or 0, battlePetSpeciesID = 0 } end,
  MakeItemKey = function(id) return { itemID = id, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 } end,
  IsThrottledMessageSystemReady = function() return not ah.throttled end,
  SendSearchQuery = function(key, _, separate)
    ah.sent[#ah.sent + 1] = { id = key.itemID, suffix = key.itemSuffix or 0 }
    if (ah.dropSearch or 0) > 0 then ah.dropSearch = ah.dropSearch - 1; return end   -- the game drops it without a word
    ah.merged = not separate
    C_Timer.After(0.2, function()
      if items[key.itemID].stack then fire("COMMODITY_SEARCH_RESULTS_UPDATED", key.itemID) else fire("ITEM_SEARCH_RESULTS_UPDATED", key) end
    end)
  end,
  SendSellSearchQuery = function(key, _, separate)
    ah.sent[#ah.sent + 1] = { id = key.itemID, every = true }
    ah.merged = not separate
    C_Timer.After(0.2, function() fire("ITEM_SEARCH_RESULTS_UPDATED", key) end)
  end,
  GetNumCommoditySearchResults = function(id) return #listed(id) end,
  GetCommoditySearchResultInfo = function(id, i)
    local r = listed(id)[i]
    return r and { itemID = id, unitPrice = r.price, quantity = r.qty, auctionID = r.auction, containsOwnerItem = r.own == "me", containsAccountItem = r.own == "me" or r.own == "acct",
      totalNumberOfOwners = r.owners or 1, numOwnerItems = r.mine or (r.own == "me" and r.qty or 0) }
  end,
  GetNumItemSearchResults = function(key) return #listed(key.itemID, (key.itemSuffix or 0) ~= 0 and key.itemSuffix or nil) end,
  GetItemSearchResultInfo = function(key, i)
    local r = listed(key.itemID, (key.itemSuffix or 0) ~= 0 and key.itemSuffix or nil)[i]
    return r and { buyoutAmount = r.price, quantity = r.qty, auctionID = r.auction, itemKey = { itemID = key.itemID, itemSuffix = r.suffix or 0 },
      containsOwnerItem = r.own == "me", containsAccountItem = r.own == "me" or r.own == "acct", totalNumberOfOwners = r.owners or 1 }
  end,
  CalculateCommodityDeposit = function(_, hours, qty) return qty * hours end,
  CalculateItemDeposit = function(_, hours, qty) return 100 * hours * qty end,
  PostCommodity = function(loc, hours, qty, price)
    if ah.askAgain then ah.askAgain = false; return true end
    return put("commodity", loc, hours, qty, price)
  end,
  ConfirmPostCommodity = function(loc, hours, qty, price) put("commodity", loc, hours, qty, price) end,
  PostItem = function(loc, hours, qty, bid, price)
    if ah.askAgain then ah.askAgain = false; return true end
    return put("item", loc, hours, qty, price)
  end,
  ConfirmPostItem = function(loc, hours, qty, bid, price) put("item", loc, hours, qty, price) end,
  CanCancelAuction = function(id) return not ah.noCancel[id] end,
  CancelAuction = function(id)
    ah.cancels[#ah.cancels + 1] = id
    if ah.dropCancel then return end   -- the game drops it without a word
    for i, o in ipairs(owned) do if o.auctionID == id then table.remove(owned, i); break end end
    if ah.muteCancel then return end   -- it is down, and the game says nothing of it
    if ah.zeroCancel then C_Timer.After(0.1, function() fire("AUCTION_CANCELED", 0) end); return end   -- or names no auction
    C_Timer.After(0.1, function() fire("AUCTION_CANCELED", id); fire("OWNED_AUCTIONS_UPDATED") end)
  end,
  QueryOwnedAuctions = function() ah.queried = ah.queried + 1; C_Timer.After(0.1, function() fire("OWNED_AUCTIONS_UPDATED") end) end,
  GetNumOwnedAuctions = function() return #owned end,
  GetOwnedAuctionInfo = function(i) return owned[i] end,
  HasFullOwnedAuctionResults = function() return not ah.partial end,   -- ah.partial: the list is not whole yet
}
-- the search for up to 100 items at once, for the tests that have the game know it: a line an item and version
function batch()
  local last = {}
  ah.batches = {}
  C_AuctionHouse.GetItemKeyInfo = function(key) return { isCommodity = items[key.itemID].stack == true } end
  C_AuctionHouse.SearchForItemKeys = function(keys)
    ah.batches[#ah.batches + 1] = #keys
    if ah.dropBatch then return end
    C_Timer.After(0.2, function()
      last = {}
      for _, key in ipairs(keys) do
        local low, qty, mine = nil, 0, false
        for _, r in ipairs(market[key.itemID] or {}) do
          if (r.suffix or 0) == (key.itemSuffix or 0) then low, qty, mine = math.min(low or r.price, r.price), qty + r.qty, mine or r.own == "me" end
        end
        if low then last[#last + 1] = { itemKey = key, minPrice = low, totalQuantity = qty, containsOwnerItem = mine } end
      end
      fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED")
    end)
  end
  C_AuctionHouse.GetBrowseResults = function() return ah.foreign or last end
end
AuctionHouseFrame = obj("AuctionHouseFrame")
AuctionHouseFrame.shown = false
AuctionHouseFrame.Tabs = {}
AuctionHouseFrame.SetDisplayMode = function() end

-- driving it
function advance(sec)
  local steps = math.floor(sec / 0.1 + 0.5)
  for _ = 1, steps do
    now = now + 0.1
    local due = {}
    for i = #timers, 1, -1 do if timers[i].at <= now + 1e-9 then due[#due + 1] = table.remove(timers, i) end end
    table.sort(due, function(a, b) return a.at < b.at end)
    for _, t in ipairs(due) do t.f() end
  end
end
function fire(e, ...)
  for _, f in ipairs(frames) do if f.scripts.OnEvent and f.heard[e] then f.scripts.OnEvent(f, e, ...) end end
end
function openHouse()
  AuctionHouseFrame.shown = true
  fire("AUCTION_HOUSE_SHOW")
  if AuctionHouseFrame.scripts.OnShow then AuctionHouseFrame.scripts.OnShow(AuctionHouseFrame) end
  advance(0.2)
end
function closeHouse()
  AuctionHouseFrame.shown = false
  if AuctionHouseFrame.scripts.OnHide then AuctionHouseFrame.scripts.OnHide(AuctionHouseFrame) end
  fire("AUCTION_HOUSE_CLOSED")
end
function click(name) local b = _G[name]; b.scripts.OnClick(b, "LeftButton", false) end
function slash(msg) SlashCmdList.FOREVERARMOURY(msg) end
function allSaid() return table.concat(printed, "\n") end
local given = 0
function give(bag, slot, id, count, extra)
  given = given + 1
  local it = { id = id, count = count or 1, guid = "Item-1-0-" .. given }   -- a new thing each time, unless extra names it
  for k, v in pairs(extra or {}) do it[k] = v end
  bags[bag][slot] = it
end
function rowOf(rows, name) for _, r in ipairs(rows) do if r.e.name == name then return r end end end
