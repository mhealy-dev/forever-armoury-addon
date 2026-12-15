--[[ The Ledger: the account's gold and trades, written down as they happen (FA.Ledger).

     The game tells an addon that the character's money changed (PLAYER_MONEY), not why. The why is read from what is
     going on when it changes: a quest just handed in, a trade just done, a repair just asked for, or the window that
     is open (a vendor's, a trainer's, the flight map, the mailbox, the auction house). What fits none of them is "other".

     Saved in ForeverArmouryDB.ledger, for every character of the account:
       gold    { { t = time, ch = "Name-Realm", cat = category, amt = copper (minus for spent), note = text or nil, item = item name or nil }, ... } oldest first
       trades  { { t, ch, who = the other player, money = copper (minus for given), gave = { { name, count, id }, ... }, got = { ... },
                   cast = { name = enchant, on = item, mine = true when it went on this character's item } or nil }, ... } oldest first
       chars   { ["Name-Realm"] = copper on hand when last seen }
       auctions { { t = when first seen, ch, a = the game's auction id, id = item id, name, qty, price = copper each, dep = deposit or nil,
                    k = its item key for a search, ck = when its price was last asked, ends = when it runs out, out = nil while it is up, else "sold" | "expired" | "cancelled", done = when, got = copper from the
                    sale's letter, guess = true for an ending that was worked out, checks, under, ucAt = when first seen undercut, low }, ... }
       reports { { name, m = measure, g = grouping }, ... } the saved reports
       checks  false when the Ledger's own price checks are switched off
       prices  { [item id] = { [day] = the lowest price of somebody else's seen that day } }, 90 days of it
     Coins looted are added up into one line a day for each character, so a night of killing is one line. ]]

local _, FA = ...
local Ledger = {}
FA.Ledger = Ledger

Ledger.MAX = 5000          -- lines of gold kept; the oldest go first
Ledger.MAX_TRADES = 500
Ledger.MAX_AUCTIONS = 3000 -- auctions kept; the oldest that have ended go first, one that is up never
Ledger.DAY = 86400
--[[ The categories, in the order the Ledger lists them, each with its name for gold coming in and gold going out. ]]
Ledger.CATS = {
  { key = "auctions", inn = "Auctions", out = "Auction deposits" },
  -- gold paid at the auction house that isn't a deposit: a buyout or a bid
  { key = "ahbuy", inn = "Auction house", out = "Bought at the auction house" },
  { key = "quests", inn = "Quests", out = "Quests" },
  { key = "loot", inn = "Loot", out = "Loot" },
  { key = "vendor", inn = "Sold to vendors", out = "Bought from vendors" },
  { key = "trades", inn = "Trades", out = "Trades" },
  { key = "mail", inn = "Mail", out = "Postage and mail" },
  -- gold one of the account's characters mailed another: written down, but neither earned nor spent
  { key = "transfer", inn = "From your characters", out = "To your characters" },
  { key = "repair", inn = "Repairs", out = "Repairs" },
  { key = "training", inn = "Training", out = "Training" },
  { key = "flights", inn = "Flights", out = "Flights" },
  { key = "other", inn = "Other", out = "Other" },
}
local CAT = {}
for _, c in ipairs(Ledger.CATS) do CAT[c.key] = c end
function Ledger.CatName(key, amt) local c = CAT[key] or CAT.other; return amt and amt < 0 and c.out or c.inn end

--[[ The game events the Ledger listens to; the addon's event frame registers them and hands them to Ledger.OnEvent. ]]
Ledger.EVENTS = { "PLAYER_ENTERING_WORLD", "PLAYER_MONEY", "MERCHANT_SHOW", "MERCHANT_CLOSED", "TRAINER_SHOW", "TRAINER_CLOSED",
  "TAXIMAP_OPENED", "TAXIMAP_CLOSED", "MAIL_SHOW", "MAIL_CLOSED", "AUCTION_HOUSE_SHOW", "AUCTION_HOUSE_CLOSED",
  "TRADE_SHOW", "TRADE_ACCEPT_UPDATE", "UI_INFO_MESSAGE", "QUEST_TURNED_IN", "CHAT_MSG_MONEY",
  "OWNED_AUCTIONS_UPDATED", "AUCTION_HOUSE_AUCTION_CREATED", "AUCTION_CANCELED", "AUCTION_HOUSE_AUCTIONS_EXPIRED",
  "COMMODITY_SEARCH_RESULTS_UPDATED", "ITEM_SEARCH_RESULTS_UPDATED", "GET_ITEM_INFO_RECEIVED" }
local IS_EVENT = {}
for _, e in ipairs(Ledger.EVENTS) do IS_EVENT[e] = true end
function Ledger.Hears(event) return IS_EVENT[event] == true end

--[[ What is going on, for naming the next change of money: the windows that are open, and things that just happened,
     each good until a moment after (the game's clock, in seconds). ]]
local open, soon, last, pending = {}, {}, nil, nil
local lastDeposit, wantDeposit = nil, nil   -- a deposit just paid with no auction yet, or an auction just made with no deposit yet
local setDeposit, paid, reposted
local forced = false   -- a check of every auction's price asked for by the player: run once, whether the Ledger's own are on or off
local queue, chain, running = {}, 0, false   -- the price checks waiting to be sent, and the timer chain sending them
local GRACE = 3
local function now() return GetTime and GetTime() or 0 end
local function mark(key, note, item) soon[key] = { till = now() + GRACE, note = note, item = item } end
local function fresh(key) local s = soon[key]; if s and s.till >= now() then return s end soon[key] = nil end

local sendMoney, sending = 0, nil   -- the gold put on the letter being written; the letter sent, while its gold is taken
-- the game asks first before gold goes to (or is taken from) a character it doesn't know: the letter waits for Accept
local sendWait, takeWait = nil, nil
function Ledger.Reset() sendMoney, sending, sendWait, takeWait = 0, nil, nil, nil; open, soon, last, pending, lastDeposit, wantDeposit = {}, {}, nil, nil, nil, nil; queue, chain, running = {}, chain + 1, false end

--[[ Whether a name the mailbox gives ("Name", or "Name-Realm" from another realm) is one of the account's characters
     the Ledger has seen; their names as kept ("Name-Realm"). ]]
function Ledger.Own(name)
  if type(name) ~= "string" or name == "" or (issecretvalue and issecretvalue(name)) then return nil end
  name = name:gsub("%s", "")
  local realm = Ledger.Char():match("%-(.+)$")   -- none where the game gives no realm's name: then names are kept bare
  if realm and not name:find("-", 1, true) then name = name .. "-" .. realm:gsub("%s", "") end
  local chars = FA.db and type(FA.db.ledger) == "table" and type(FA.db.ledger.chars) == "table" and FA.db.ledger.chars or {}
  for ch in pairs(chars) do
    if type(ch) == "string" and ch:gsub("%s", ""):lower() == name:lower() then return ch end
  end
end

function Ledger.Char()
  local name = UnitName and UnitName("player") or "?"
  local realm = GetRealmName and GetRealmName() or ""
  return realm ~= "" and (name .. "-" .. realm) or name
end

--[[ The saved ledger, with anything missing or damaged filled in. ]]
function Ledger.Init()
  local db = FA.db
  if type(db.ledger) ~= "table" then db.ledger = {} end
  for _, key in ipairs({ "gold", "trades", "chars", "auctions", "prices" }) do if type(db.ledger[key]) ~= "table" then db.ledger[key] = {} end end
  for _, rec in ipairs(db.ledger.auctions) do if type(rec) == "table" then rec.trend = nil end end   -- left there by an earlier build
  -- an entry that isn't one (a hand edit, a file cut short) is dropped: every list is read on the word of its fields
  local function keep(list, good)
    local n = 0
    for i = 1, #list do
      local e = list[i]
      if type(e) == "table" and type(e.t) == "number" and good(e) then n = n + 1; list[n] = e end
    end
    for i = #list, n + 1, -1 do list[i] = nil end
  end
  keep(db.ledger.gold, function(e) return type(e.amt) == "number" and type(e.cat) == "string" end)
  keep(db.ledger.trades, function(e) return type(e.gave) == "table" and type(e.got) == "table" and type(e.money) == "number" end)
  keep(db.ledger.auctions, function(e) return type(e.name) == "string" and type(e.price) == "number" and type(e.qty) == "number" end)
  -- written by a build that took every auction gone from the list for sold: one put up again within minutes was cancelled
  for _, rec in ipairs(db.ledger.auctions) do
    if rec.out == "sold" and rec.guess and not rec.got and reposted(rec, db.ledger.auctions) then rec.out, rec.guess = "cancelled", nil end
  end
  -- written by a build that took gold mailed between the account's characters for gold spent and earned: a letter's
  -- gold taken from the mailbox that another character sent (its gold out less the 30c postage, at most a month
  -- before) was moved, not earned. The pairs are made once.
  -- moved2: the same again for gold that went through the game's Accept, which the Ledger missed: only gold of 1s or
  -- more, paired with a letter's gold out that isn't a line of postage, the 30c a letter apart
  local again = db.ledger.moved and not db.ledger.moved2
  if not db.ledger.moved or again then
    db.ledger.moved, db.ledger.moved2 = true, true
    local gold, used = db.ledger.gold, {}
    for i, inn in ipairs(gold) do
      if inn.cat == "mail" and inn.amt > 0 and (not again or inn.amt >= 100) then
        for j = 1, i - 1 do
          local out = gold[j]
          local postage = out.cat == "mail" and not used[out] and out.ch ~= inn.ch and (not again or out.note == nil) and -out.amt - inn.amt
          if postage and again and postage % 30 ~= 0 then postage = nil end
          if postage and postage >= 0 and postage <= 100 and inn.t - out.t <= 30 * 86400 then
            used[out] = true
            inn.cat, inn.note = "transfer", out.ch
            out.cat, out.amt, out.note = "transfer", -inn.amt, inn.ch
            if postage > 0 then out.postage = postage end
            break
          end
        end
      end
    end
    -- the postage stays spent: a line of its own beside the gold sent
    for i = #gold, 1, -1 do
      local e = gold[i]
      if e.postage then
        table.insert(gold, i + 1, { t = e.t, ch = e.ch, cat = "mail", amt = -e.postage, note = "Postage" })
        e.postage = nil
      end
    end
  end
  -- gold paid at the auction house that wasn't a deposit was an item bought: kept apart from the deposits since
  if not db.ledger.buys then
    db.ledger.buys = true
    for _, e in ipairs(db.ledger.gold) do if e.cat == "auctions" and e.amt < 0 and e.note == "Paid at the auction house" then e.cat = "ahbuy" end end
  end
  local oldest = math.floor((time and time() or 0) / 86400) - 90
  for item, days in pairs(db.ledger.prices) do
    if type(days) == "table" then
      for day, low in pairs(days) do if type(day) ~= "number" or day < oldest or type(low) ~= "number" then days[day] = nil end end
      if next(days) == nil then db.ledger.prices[item] = nil end
    else db.ledger.prices[item] = nil end
  end
  return db.ledger
end
local function data() return FA.db.ledger or Ledger.Init() end

--[[ Money as the Ledger writes it: "1,840g", "43g 40s", "95s", "8c". The sign is the caller's to add. ]]
function Ledger.Money(copper)
  copper = math.floor(math.abs(copper or 0) + 0.5)
  local g, s, c = math.floor(copper / 10000), math.floor(copper / 100) % 100, copper % 100
  if g > 0 then
    local text = tostring(g)
    while true do local t, n = text:gsub("^(%d+)(%d%d%d)", "%1,%2"); text = t; if n == 0 then break end end
    return text .. "g" .. (s > 0 and (" " .. s .. "s") or "")
  end
  if s > 0 then return s .. "s" .. (c > 0 and (" " .. c .. "c") or "") end
  return c .. "c"
end

local function dayOf(t) return math.floor(t / Ledger.DAY) end

--[[ A line of gold written down. Looted coins join the day's line for the character instead of adding one. ]]
function Ledger.Add(cat, amt, note, item)
  if not amt or amt == 0 then return end
  local gold, t, ch = data().gold, time(), Ledger.Char()
  if cat == "loot" then
    for i = #gold, math.max(1, #gold - 50), -1 do
      local e = gold[i]
      if dayOf(e.t) ~= dayOf(t) then break end
      if e.cat == "loot" and e.ch == ch and (e.amt > 0) == (amt > 0) then
        e.amt = e.amt + amt; e.t = t
        if i < #gold then table.remove(gold, i); gold[#gold + 1] = e end   -- last, as the newest: the list is in order of time
        return e
      end
    end
  end
  local e = { t = t, ch = ch, cat = CAT[cat] and cat or "other", amt = amt, note = note, item = item }
  gold[#gold + 1] = e
  while #gold > Ledger.MAX do table.remove(gold, 1) end
  return e
end

--[[ Why the money changed by this much, from what is going on: the category, a note and an item's name. ]]
function Ledger.Why(delta)
  local s = fresh("quest")
  if s and delta > 0 then soon.quest = nil; return "quests" end
  s = fresh("trade")
  if s then soon.trade = nil; return "trades", s.note end
  s = fresh("repair")
  if s and delta < 0 then soon.repair = nil; return "repair" end
  if open.merchant then return "vendor" end
  if open.trainer and delta < 0 then return "training" end
  if (open.taxi or fresh("taxi")) and delta < 0 then return "flights" end
  if open.auction then
    s = fresh("post")
    if s and delta < 0 then
      soon.post = nil
      if wantDeposit and wantDeposit.till >= now() then setDeposit(wantDeposit.a, -delta) else lastDeposit = -delta end
      wantDeposit = nil
      return "auctions", "Deposit"
    end
    if delta < 0 then return "ahbuy", "Paid at the auction house" end
    return "auctions"
  end
  if open.mail then
    s = fresh("invoice")
    if s then soon.invoice = nil; return "auctions", s.note, s.item end
    s = fresh("transfer")
    if s and delta > 0 then soon.transfer = nil; return "transfer", s.note end
    return "mail"   -- out: postage, gold sent or a C.O.D. paid; the game doesn't say which
  end
  if fresh("loot") and delta > 0 then return "loot" end
  return "other"
end

--[[ The trade as it stands, read while its window is still up: both sides' six items, the enchant slot and the money. ]]
function Ledger.ReadTrade()
  local who = (GetUnitName and GetUnitName("NPC")) or (UnitName and UnitName("NPC"))
  if issecretvalue and issecretvalue(who) then who = nil end   -- a name the game keeps secret can't be kept or written
  local trade = { who = who or "?", gave = {}, got = {} }
  local slots = MAX_TRADE_ITEMS or 7
  for slot = 1, slots - 1 do
    local name, _, count, _, _, _, _, id = GetTradePlayerItemInfo(slot)
    if name and name ~= "" then trade.gave[#trade.gave + 1] = { name = name, count = count or 1, id = id } end
    local theirs, _, theirCount, _, _, _, theirId = GetTradeTargetItemInfo(slot)
    if theirs and theirs ~= "" then trade.got[#trade.got + 1] = { name = theirs, count = theirCount or 1, id = theirId } end
  end
  -- the last slot isn't traded: an item put there is enchanted by the other side and stays its owner's
  local mine, _, _, _, onMine = GetTradePlayerItemInfo(slots)
  local theirs, _, _, _, _, onTheirs = GetTradeTargetItemInfo(slots)
  if mine and mine ~= "" and onMine and onMine ~= "" then trade.cast = { name = onMine, on = mine, mine = true }
  elseif theirs and theirs ~= "" and onTheirs and onTheirs ~= "" then trade.cast = { name = onTheirs, on = theirs, mine = false } end
  trade.money = (tonumber(GetTargetTradeMoney and GetTargetTradeMoney()) or 0) - (tonumber(GetPlayerTradeMoney and GetPlayerTradeMoney()) or 0)
  return trade
end

--[[ The trade went through: what was read when both sides accepted is written down. Its money arrives as a change of
     money a moment later, named a trade with the other player's name. ]]
function Ledger.TradeDone()
  local trade = pending
  pending = nil
  if not trade then return end
  if #trade.gave == 0 and #trade.got == 0 and not trade.cast and trade.money == 0 then return end
  trade.t, trade.ch = time(), Ledger.Char()
  local trades = data().trades
  trades[#trades + 1] = trade
  while #trades > Ledger.MAX_TRADES do table.remove(trades, 1) end
  if trade.money ~= 0 then mark("trade", trade.who) end
  return trade
end

--[[ Money about to be taken from a letter: an auction's invoice names the sale, so the gold is written as that item sold. ]]
function Ledger.MailTaken(index)
  takeWait = nil
  if not GetInboxInvoiceInfo then return end
  local kind, item = GetInboxInvoiceInfo(index)
  if kind == "seller" and item then
    mark("invoice", "Sold", item)
    local _, _, _, bid, _, deposit, cut = GetInboxInvoiceInfo(index)
    bid, cut = tonumber(bid) or 0, tonumber(cut) or 0
    -- the house's cut as the letter states it, kept for the character: the share of the sale price it takes
    if bid >= 100 then data().cuts = data().cuts or {}; data().cuts[Ledger.Char()] = cut / bid end
    paid(item, bid + (tonumber(deposit) or 0) - cut, bid)
    return
  end   -- a "buyer" invoice is an item bought: its letter has the item and no gold
  -- gold another of the account's characters sent: moved, not earned
  if not GetInboxHeaderInfo then return end
  local _, _, sender = GetInboxHeaderInfo(index)   -- its gold may read 0 already: the gain that follows says how much
  local own = Ledger.Own(sender)
  takeWait = own
  if own then mark("transfer", own) end
end
--[[ The game's Accept for a letter's gold, after its warning about a sender or a recipient it doesn't know: the gold
     moves now, however long the warning was up. ]]
function Ledger.TakeAccepted()
  local own = takeWait
  if not own and C_SecureTransfer and C_SecureTransfer.GetMailReceiveInfo then
    local ok, info = pcall(C_SecureTransfer.GetMailReceiveInfo)
    own = ok and type(info) == "table" and Ledger.Own(info.sender) or nil
  end
  if own then mark("transfer", own) end
end
function Ledger.SendAccepted()
  if sendWait then sending = { to = sendWait.to, left = sendWait.left, till = now() + GRACE } end
end

--[[ A letter sent: the gold put on it (SetSendMailMoney comes just before SendMail), when it goes to one of the
     account's characters, is the next gold out, less the postage. ]]
function Ledger.SetSendMoney(copper) sendMoney = tonumber(copper) or 0 end
function Ledger.MailSent(to)
  local own = sendMoney > 0 and Ledger.Own(to)
  sending = own and { to = own, left = sendMoney, till = now() + GRACE } or nil
  sendWait = own and { to = own, left = sendMoney } or nil
  sendMoney = 0
end

local TRADE_DONE = ERR_TRADE_COMPLETE or "Trade complete."

--[[ ---- auctions ----
     The game lists the character's auctions while the auction house is open (OWNED_AUCTIONS_UPDATED). Each time, the list
     is read beside what was written before: one not seen before was posted, one marked sold was sold, and one that has
     gone was sold if its time wasn't up and has run out if it was. A cancel and an expiry the game announces are written
     as told. A sale's letter settles a guess: an auction thought to have run out that the letter says sold. ]]
local function auctionById(auctionID, ch)
  local list = data().auctions
  for i = #list, 1, -1 do
    if list[i].a == auctionID and list[i].ch == ch then return list[i] end
  end
end
--[[ How one of the character's auctions ended ("sold", "expired", "cancelled"), nil while it is up or not known. ]]
function Ledger.Ended(auctionID)
  local rec = auctionID and auctionById(auctionID, Ledger.Char())
  return rec and rec.out or nil
end
setDeposit = function(auctionID, amount)
  local rec = auctionById(auctionID, Ledger.Char())
  if rec then rec.dep = amount else lastDeposit = amount end
end
local cancelAsked = {}   -- auction ids the player asked the game to cancel
function Ledger.CancelAsked(auctionID) if auctionID then cancelAsked[auctionID] = true end end
--[[ Whether an auction now gone was put up again: one of the same item by the same character, first seen within ten
     minutes of this one going. That is a cancel and a new price, not a sale. ]]
local REPOST = 600
reposted = function(rec, list)
  for i = #list, 1, -1 do
    local other = list[i]
    if other ~= rec and other.ch == rec.ch and other.id == rec.id and rec.done and other.t >= rec.done - REPOST and other.t <= rec.done + REPOST and other.t > rec.t then return true end
  end
  return false
end
local function finish(rec, out, guess)
  rec.out, rec.done, rec.guess = out, time(), guess or nil
end

--[[ An item's name. The game knows an item's name only once it has loaded the item, and the list of a character's
     auctions carries no link to read it from; an item not loaded yet is asked for (GET_ITEM_INFO_RECEIVED says when it
     has come) and nil is returned. ]]
local unnamed = {}   -- item ids whose auctions wait for a name
function Ledger.ItemName(id)
  if not id then return nil end
  local name
  if C_Item and C_Item.GetItemNameByID then name = C_Item.GetItemNameByID(id) end
  if not name and C_Item and C_Item.GetItemInfo then name = C_Item.GetItemInfo(id) end
  if not name and GetItemInfo then name = GetItemInfo(id) end
  if type(name) == "string" and name ~= "" then return name end
  if C_Item and C_Item.RequestLoadItemDataByID then C_Item.RequestLoadItemDataByID(id) end
  return nil
end
--[[ The auctions written as "Item 13933" for want of a name, given theirs: all of them, or those of one item. True
     when any was. ]]
function Ledger.NameAuctions(only)
  local fixed = false
  for _, rec in ipairs(data().auctions) do
    if rec.id and (not only or rec.id == only) and rec.name == "Item " .. tostring(rec.id) then
      local name = Ledger.ItemName(rec.id)
      if name then rec.name, fixed = name, true; unnamed[rec.id] = nil else unnamed[rec.id] = true end
    end
  end
  return fixed
end

function Ledger.ReadOwned()
  local AH = C_AuctionHouse
  if not (AH and AH.GetNumOwnedAuctions and AH.GetOwnedAuctionInfo) then return end
  Ledger.NameAuctions()
  local list, ch, t, seen = data().auctions, Ledger.Char(), time(), {}
  local rows, up, incoming, raw = {}, {}, {}, {}
  for i = 1, AH.GetNumOwnedAuctions() or 0 do
    local o = AH.GetOwnedAuctionInfo(i)
    if o and o.auctionID then
      rows[#rows + 1] = o
      if o.status ~= 1 then up[o.auctionID] = true end
      if #raw < 40 then raw[#raw + 1] = { a = o.auctionID, id = o.itemKey and o.itemKey.itemID, s = o.status, q = o.quantity, b = tonumber(o.buyoutAmount), tl = o.timeLeftSeconds } end
    end
  end
  data().lastList = { t = t, ch = ch, rows = raw }   -- the list as the game last gave it, for when a figure has to be explained
  for _, o in ipairs(rows) do
    seen[o.auctionID] = true
    if o.status == 1 then
      -- A sale: the game lists it, apart from what is still up, until its gold goes to the mailbox (within the hour).
      -- Part of a stack sold is a row of its own, the rest of the stack staying up; only a stack none of which is up
      -- any more is sold as a whole. A sale is never taken for an auction posted.
      local id = o.itemKey and o.itemKey.itemID
      local name = (o.itemLink and o.itemLink:match("%[(.-)%]")) or Ledger.ItemName(id) or ("Item " .. tostring(id))
      local rec = auctionById(o.auctionID, ch)
      -- the sale's share of its stack's deposit, which its letter gives back
      local dep = rec and rec.dep and rec.qty and rec.qty > 0 and math.floor(rec.dep * math.min(1, (o.quantity or 1) / rec.qty) + 0.5) or 0
      incoming[#incoming + 1] = { name = name, id = id, qty = o.quantity or 1, amt = tonumber(o.buyoutAmount) or tonumber(o.bidAmount) or 0, dep = dep, by = t + (tonumber(o.timeLeftSeconds) or 3600) }
      if rec and not up[o.auctionID] and (not rec.out or rec.guess) then finish(rec, "sold") end
    else
      local rec = auctionById(o.auctionID, ch)
      if not rec then
        local id = o.itemKey and o.itemKey.itemID
        local name = (o.itemLink and o.itemLink:match("%[(.-)%]")) or Ledger.ItemName(id)
        if not name then name = "Item " .. tostring(id); if id then unnamed[id] = true end end   -- until the game has loaded the item
        rec = { t = t, ch = ch, a = o.auctionID, id = id, k = o.itemKey and { o.itemKey.itemID, o.itemKey.itemLevel or 0, o.itemKey.itemSuffix or 0, o.itemKey.battlePetSpeciesID or 0 }, name = name, qty = o.quantity or 1, price = tonumber(o.buyoutAmount) or tonumber(o.bidAmount) or 0, checks = 0, under = 0 }
        if lastDeposit then rec.dep = lastDeposit; lastDeposit = nil end
        list[#list + 1] = rec
        -- put up again: the one of this item that has just gone was cancelled for it, not sold
        for j = #list - 1, 1, -1 do
          local was = list[j]
          if was.ch == ch and was.id == rec.id and was.out == "sold" and was.guess and not was.got and was.done and t - was.done <= REPOST then was.out, was.guess = "cancelled", nil end
        end
        local i = 1
        while #list > Ledger.MAX_AUCTIONS and i <= #list do
          if list[i].out then table.remove(list, i) else i = i + 1 end
        end
      end
      -- listed after all: an ending that was only worked out (another auction house's list, a list that came empty) is taken back
      if rec.out and rec.guess then rec.out, rec.done, rec.guess = nil, nil, nil end
      if o.timeLeftSeconds then rec.ends = t + o.timeLeftSeconds end
      rec.left = (o.quantity and o.quantity ~= rec.qty) and o.quantity or nil   -- what is left of a stack sold in part
    end
  end
  data().incoming = data().incoming or {}
  data().incoming[ch] = incoming
  if AH.HasFullOwnedAuctionResults and not AH.HasFullOwnedAuctionResults() then return end   -- part of the list: nothing can be called gone
  for i = #list, 1, -1 do
    local rec = list[i]
    if rec.ch == ch and not rec.out and not seen[rec.a] then
      if cancelAsked[rec.a] then cancelAsked[rec.a] = nil; finish(rec, "cancelled")
      elseif rec.ends and rec.ends <= t then finish(rec, "expired", true) else finish(rec, "sold", true) end
    end
  end
end

--[[ Somebody else's lowest price for an item was seen (nil: nobody else is selling it). It is the day's price for the
     trend if it is the lowest seen that day, and a check of each auction of the item that is up: undercut or not. ]]
--[[ A price an item was seen for sale at, for its price history alone: the day's price if it is the lowest seen that
     day. An item's history is the item's, whatever its version ("of the Champion", "of the Boar"). ]]
function Ledger.Price(itemID, low)
  if not itemID or not low or low <= 0 then return end
  local db = data()
  local day = dayOf(time())
  db.prices[itemID] = db.prices[itemID] or {}
  local was = db.prices[itemID][day]
  if not was or low < was then db.prices[itemID][day] = low end
end
function Ledger.Seen(itemID, low, suffix)
  if not itemID then return end
  suffix = suffix or 0
  local db = data()
  Ledger.Price(itemID, low)
  for i = #db.auctions, 1, -1 do
    local rec = db.auctions[i]
    if rec.id == itemID and not rec.out and ((rec.k and rec.k[3]) or 0) == suffix then   -- "of the Eagle" is not "of the Monkey"
      rec.checks, rec.low, rec.ck = (rec.checks or 0) + 1, low, time()
      -- at the same price is counted with cheaper: a buyer has the other seller's to take as well as this one
      if low and low > 0 and low <= rec.price then rec.under = (rec.under or 0) + 1; rec.ucAt = rec.ucAt or time()
      else rec.clr = true end   -- seen with nobody at its price or under: whoever is there later came after it
    end
  end
end

--[[ An item's search that held every version of it ("of the Owl", "of the Bear"...), as the game's Sell page asks for
     equipment: lows = { [suffix] = somebody else's lowest price of that version }. Each auction up is checked against
     its own version, and its lowv kept: the lowest price of any other version, nil when there is none. ]]
function Ledger.SeenAll(itemID, lows)
  local db, done = data(), {}
  for i = #db.auctions, 1, -1 do
    local rec = db.auctions[i]
    local s = (rec.k and rec.k[3]) or 0
    if rec.id == itemID and not rec.out and not done[s] then done[s] = true; Ledger.Seen(itemID, lows[s], s) end
  end
  for _, rec in ipairs(db.auctions) do
    if rec.id == itemID and not rec.out then
      local s, other = (rec.k and rec.k[3]) or 0, nil
      for t, low in pairs(lows) do if t ~= s and (not other or low < other) then other = low end end
      rec.lowv = other
    end
  end
end

--[[ The Ledger's own checks. While the auction house is open it asks the price of each item this character has up,
     one search every CHECK_GAP seconds (the game allows 100 a minute), and each item again once CHECK_EVERY seconds
     have gone by. The answers come back as the same events a search of the player's does. Off with Ledger.SetChecks(false). ]]
Ledger.CHECK_GAP, Ledger.CHECK_EVERY = 3, 300
function Ledger.ChecksOn() return data().checks ~= false end
--[[ A weapon or a piece of armour. These don't sell in the order they were put up (a buyer picks the one he wants),
     so where an auction of one stands says nothing: the undercut scan leaves them out, as Auctionator's does. ]]
function Ledger.IsGear(id)
  local class
  local instant = (C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
  if instant then local ok, _, _, _, _, _, c = pcall(instant, id); if ok then class = c end end
  if class == nil then
    local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
    if info then local ok, c = pcall(function() return (select(12, info(id))) end); if ok then class = c end end
  end
  local W = Enum and Enum.ItemClass and Enum.ItemClass.Weapon or 2
  local A = Enum and Enum.ItemClass and Enum.ItemClass.Armor or 4
  return class == W or class == A
end
local function due()
  local list, ch, t, keys, had = data().auctions, Ledger.Char(), time(), {}, {}
  for i = #list, 1, -1 do
    local rec = list[i]
    local one = rec.k and (rec.id .. ":" .. (rec.k[3] or 0))
    if rec.ch == ch and not rec.out and rec.k and not had[one] and (not rec.ck or t - rec.ck >= Ledger.CHECK_EVERY)
      and not (forced and Ledger.IsGear(rec.id)) then   -- the scan the player asked for: not weapons or armour
      had[one] = true
      keys[#keys + 1] = { itemID = rec.k[1], itemLevel = rec.k[2], itemSuffix = rec.k[3], battlePetSpeciesID = rec.k[4] }
    end
  end
  return keys
end
local function asked(itemID, suffix)   -- sent: not asked again until CHECK_EVERY has gone by, answered or not (suffix nil: every version)
  local list, t = data().auctions, time()
  for i = #list, 1, -1 do
    if list[i].id == itemID and not list[i].out and (suffix == nil or ((list[i].k and list[i].k[3]) or 0) == suffix) then list[i].ck = t end
  end
end
--[[ Whether a search of the Ledger's own would go unseen. The game's lists of an item's or a commodity's auctions are
     redrawn from the top by any search's answer, so none is sent while the player has one of them up; the Ledger's own
     page over them counts as not up. ]]
function Ledger.Quiet()
  local f = AuctionHouseFrame
  if type(f) ~= "table" then return true end
  if type(ForeverArmouryLedgerTabPage) == "table" and ForeverArmouryLedgerTabPage.IsShown and ForeverArmouryLedgerTabPage:IsShown() == true then return true end
  if type(ForeverArmourySellTabPage) == "table" and ForeverArmourySellTabPage.IsShown and ForeverArmourySellTabPage:IsShown() == true then return true end   -- and so does the Post tab's
  for _, name in ipairs({ "CommoditiesBuyFrame", "CommoditiesSellFrame", "ItemBuyFrame", "ItemSellFrame" }) do
    local list = f[name]
    if type(list) == "table" and list.IsShown and list:IsShown() == true then return false end
  end
  return true
end
--[[ The Post tab is up: the Ledger's own checks wait. The game takes no post or cancel while a search is out, so a
     search every few seconds would have the Post button going dim under the player's hand; there the prices are
     checked when the player asks (Scan undercuts), not otherwise. ]]
local function posting()
  return type(ForeverArmourySellTabPage) == "table" and ForeverArmourySellTabPage.IsShown and ForeverArmourySellTabPage:IsShown() == true
end
function Ledger.PlanChecks()
  local AH = C_AuctionHouse
  if not (open.auction and (Ledger.ChecksOn() or forced) and C_Timer and C_Timer.After and AH and AH.SendSearchQuery) then return end
  queue = due()
  if running then return end
  running = true
  local mine = chain
  local sorts = Enum and Enum.AuctionHouseSortOrder and { { sortOrder = Enum.AuctionHouseSortOrder.Price, reverseSort = false } } or {}
  local function step()
    if mine ~= chain then return end
    if not (open.auction and (Ledger.ChecksOn() or forced) and (not FA.PartOn or FA.PartOn("ledger"))) then running, forced = false, false; return end
    queue = due()   -- afresh each step: a price the player looked up meanwhile is not asked again
    local was = forced
    if #queue == 0 then forced = false end
    if #queue > 0 and Ledger.Quiet() and (forced or not posting()) and (not AH.IsThrottledMessageSystemReady or AH.IsThrottledMessageSystemReady()) then
      local key = table.remove(queue, 1)
      if (key.itemSuffix or 0) ~= 0 and AH.SendSellSearchQuery then
        -- an item with versions: asked as the Sell page asks, every version at once, so a cheaper other one is seen
        asked(key.itemID, nil)
        pcall(AH.SendSellSearchQuery, { itemID = key.itemID, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, sorts, false)
      else
        asked(key.itemID, key.itemSuffix)
        pcall(AH.SendSearchQuery, key, sorts, false)
      end
    end
    if was and FA.RefreshSell then FA.RefreshSell(true) end   -- the page that asked shows how far it has got
    if not forced and not Ledger.ChecksOn() then running = false; return end
    C_Timer.After(forced and Ledger.SCAN_GAP or Ledger.CHECK_GAP, step)
  end
  C_Timer.After(forced and Ledger.SCAN_GAP or Ledger.CHECK_GAP, step)   -- not at once: the auction house's own searches go first
end
--[[ Every auction of the character's that is up has its price checked now, a search every SCAN_GAP seconds, however
     lately it was checked and whether the Ledger's own checks are on or off. How many items that is. ]]
Ledger.SCAN_GAP = 1
function Ledger.CheckNow()
  if not open.auction then return 0 end
  local list, ch = data().auctions, Ledger.Char()
  for _, rec in ipairs(list) do if rec.ch == ch and not rec.out then rec.ck = nil end end
  forced = true   -- before the count: the scan asked for leaves weapons and armour out
  local n = #due()
  if n == 0 then forced = false; return 0 end
  if running then chain = chain + 1; running = false end   -- begun anew, at the quicker pace
  Ledger.PlanChecks()
  return n
end
--[[ How many items a check asked for by the player has still to ask about: 0 when none is under way. ]]
function Ledger.CheckLeft() return forced and #due() or 0 end
function Ledger.SetChecks(on)
  data().checks = on and true or false
  if on then Ledger.PlanChecks() end
end

--[[ A search's answer for an item, a commodity's or an item's: the lowest price there that isn't this character's. ]]
--[[ An item search's answer by version: { [suffix] = the lowest price there that isn't this character's }. ]]
local function lowestByVersion(count, get, suffix)
  local lows = {}
  for i = 1, count or 0 do
    local r = get(i)
    if r and not r.containsOwnerItem and not r.containsAccountItem then   -- another character of the account's is no undercutter
      local s = (type(r.itemKey) == "table" and tonumber(r.itemKey.itemSuffix)) or suffix or 0
      local each = tonumber(r.buyoutAmount)
      if each and each > 0 and (not lows[s] or each < lows[s]) then lows[s] = each end
    end
  end
  return lows
end
--[[ A search's answer read in the order the game gives it, which is the order the auctions sell in: for each of the
     character's own auctions there (by its auction id), how many of other sellers' items stand ahead of it. A seller
     at the same price who came later stands ahead. Of an item with versions only the same version counts; another
     character of the account's is not counted. { [auctionID] = items ahead }. ]]
local function aheadOf(count, get, suffix)
  local ahead, by = {}, {}
  for i = 1, count or 0 do
    local r = get(i)
    if r then
      local s = (type(r.itemKey) == "table" and tonumber(r.itemKey.itemSuffix)) or suffix or 0
      ahead[s] = ahead[s] or 0
      if r.containsOwnerItem then
        if r.auctionID then by[r.auctionID] = ahead[s] end
      elseif not r.containsAccountItem then
        ahead[s] = ahead[s] + (tonumber(r.quantity) or 1)
      end
    end
  end
  return by
end
--[[ What a search found of where the character's auctions of an item stand: rec.ahead = other sellers' items that sell
     before it, nil for an auction the answer didn't hold. ]]
local function standings(itemID, by)
  for _, rec in ipairs(data().auctions) do
    if rec.id == itemID and not rec.out then rec.ahead = by[rec.a] end
  end
end
local function lowestOther(count, get)
  local low
  for i = 1, count or 0 do
    local r = get(i)
    if r and not r.containsOwnerItem and not r.containsAccountItem then
      -- a commodity's row has its price for one; an item's row has the buyout of one item (its quantity is how many such auctions there are)
      local each = tonumber(r.unitPrice) or tonumber(r.buyoutAmount)
      if each and each > 0 and (not low or each < low) then low = each end
    end
  end
  return low
end

--[[ A sale's letter: the auction it pays for is marked sold, with the gold the letter carries. ]]
paid = function(item, got, bid)
  local list, ch, found, rank = data().auctions, Ledger.Char(), nil, 0
  for i = #list, 1, -1 do
    local rec = list[i]
    if rec.ch == ch and rec.name == item and not rec.got then
      -- best: a sale at the letter's price; then the newest sale not yet paid; then one whose ending was only worked out
      local same = bid and bid > 0 and math.abs(rec.price * rec.qty - bid) < 1
      local r = (rec.out == "sold" and not rec.guess and 2) or (rec.guess and 1) or 0
      if r > 0 and same then r = r + 2 end
      if r > rank then found, rank = rec, r end
    end
  end
  if found then found.out, found.guess, found.got = "sold", nil, got; return end
  -- No whole sale waits for it: the letter is for part of a stack. Its gold goes to the newest auction of that name,
  -- up, cancelled or paid in part already, which stays as it is.
  for i = #list, 1, -1 do
    local rec = list[i]
    if rec.ch == ch and rec.name == item then rec.got = (rec.got or 0) + got; return end
  end
end

function Ledger.OnEvent(event, a, b, c)
  if FA.PartOn and not FA.PartOn("ledger") then   -- off: nothing is written, and what it missed is not made up after
    last = nil
    -- the windows are still followed, so that switched on again the Ledger knows what is open and what has closed
    local window, shut = event:match("^(%u+)_SHOW$") or event:match("^(%u+)_OPENED$"), event:match("^(%u+)_CLOSED$")
    local key = { MERCHANT = "merchant", TRAINER = "trainer", TAXIMAP = "taxi", MAIL = "mail", AUCTION_HOUSE = "auction" }
    if event == "AUCTION_HOUSE_SHOW" or event == "AUCTION_HOUSE_CLOSED" then open.auction = event == "AUCTION_HOUSE_SHOW" or nil
    elseif window and key[window] then open[key[window]] = true
    elseif shut and key[shut] then open[key[shut]] = nil end
    return
  end
  if event == "PLAYER_MONEY" or event == "PLAYER_ENTERING_WORLD" then
    local have = GetMoney()
    if event == "PLAYER_MONEY" and last and have ~= last then
      local delta = have - last
      if delta < 0 and sending and sending.till >= now() then   -- gold mailed to another character, apart from the postage
        local part, to = math.min(sending.left, -delta), sending.to
        sending.left = sending.left - part
        if sending.left <= 0 then sending, sendWait = nil, nil end
        Ledger.Add("transfer", -part, to)
        delta = delta + part
      end
      if delta ~= 0 then
        local cat, note, item = Ledger.Why(delta)
        Ledger.Add(cat, delta, note, item)
      end
      if FA.RefreshLedger then FA.RefreshLedger() end
    end
    last = have
    data().chars[Ledger.Char()] = have
  elseif event == "MERCHANT_SHOW" then open.merchant = true
  elseif event == "MERCHANT_CLOSED" then open.merchant = nil
  elseif event == "TRAINER_SHOW" then open.trainer = true
  elseif event == "TRAINER_CLOSED" then open.trainer = nil
  elseif event == "TAXIMAP_OPENED" then open.taxi = true
  elseif event == "TAXIMAP_CLOSED" then open.taxi = nil; mark("taxi")   -- the fare is taken as the map closes
  elseif event == "MAIL_SHOW" then open.mail = true
  elseif event == "MAIL_CLOSED" then open.mail = nil
  elseif event == "AUCTION_HOUSE_SHOW" then open.auction = true; Ledger.NameAuctions(); Ledger.PlanChecks()
    if FA.HookAuctionHouse then FA.HookAuctionHouse() end   -- the Ledger tab, if the window wasn't there to hook before
  elseif event == "AUCTION_HOUSE_CLOSED" then open.auction = nil
  elseif event == "TRADE_SHOW" then pending = nil
  elseif event == "TRADE_ACCEPT_UPDATE" then
    if a == 1 and b == 1 then pending = Ledger.ReadTrade() else pending = nil end
  elseif event == "UI_INFO_MESSAGE" then
    if b == TRADE_DONE and Ledger.TradeDone() and FA.RefreshLedger then FA.RefreshLedger() end
  elseif event == "QUEST_TURNED_IN" then
    if (tonumber(c) or 0) > 0 then mark("quest") end
  elseif event == "CHAT_MSG_MONEY" then mark("loot")
  elseif event == "GET_ITEM_INFO_RECEIVED" then   -- sent for every item the game loads: only one that is waited for is looked at
    if a and unnamed[a] then
      unnamed[a] = nil
      if b ~= false and Ledger.NameAuctions(a) and FA.RefreshLedger then FA.RefreshLedger() end
    end
  elseif event == "OWNED_AUCTIONS_UPDATED" then
    Ledger.ReadOwned()
    Ledger.PlanChecks()
    if FA.RefreshLedger then FA.RefreshLedger() end
  elseif event == "AUCTION_HOUSE_AUCTION_CREATED" then
    if lastDeposit then
      local dep = lastDeposit
      lastDeposit = nil
      setDeposit(a, dep)
    else wantDeposit = { a = a, till = now() + GRACE } end   -- its deposit is the next gold out, if it comes at once
  elseif event == "AUCTION_CANCELED" or event == "AUCTION_HOUSE_AUCTIONS_EXPIRED" then
    local rec = auctionById(a, Ledger.Char())
    if rec and (not rec.out or rec.guess) then finish(rec, event == "AUCTION_CANCELED" and "cancelled" or "expired") end
  elseif event == "COMMODITY_SEARCH_RESULTS_UPDATED" then
    local AH = C_AuctionHouse
    if AH and AH.GetNumCommoditySearchResults and a then
      local get = function(i) return AH.GetCommoditySearchResultInfo(a, i) end
      Ledger.Seen(a, lowestOther(AH.GetNumCommoditySearchResults(a), get))
      standings(a, aheadOf(AH.GetNumCommoditySearchResults(a), get))
    end
  elseif event == "ITEM_SEARCH_RESULTS_UPDATED" then
    local AH = C_AuctionHouse
    if AH and AH.GetNumItemSearchResults and type(a) == "table" and a.itemID then
      local s = a.itemSuffix or 0
      local lows = lowestByVersion(AH.GetNumItemSearchResults(a), function(i) return AH.GetItemSearchResultInfo(a, i) end, s)
      -- no level and no version: the Sell page's search (or the Ledger's own), every version of the item at once
      if s == 0 and (a.itemLevel or 0) == 0 then Ledger.SeenAll(a.itemID, lows) else Ledger.Seen(a.itemID, lows[s], s) end
      standings(a.itemID, aheadOf(AH.GetNumItemSearchResults(a), function(i) return AH.GetItemSearchResultInfo(a, i) end, s))
    end
  end
end

--[[ The game's own functions the Ledger watches: a repair asked for, and money taken from a letter. ]]
function Ledger.Hook()
  if not hooksecurefunc then return end
  if RepairAllItems then hooksecurefunc("RepairAllItems", function() mark("repair") end) end
  if TakeInboxMoney then hooksecurefunc("TakeInboxMoney", Ledger.MailTaken) end
  if AutoLootMailItem then hooksecurefunc("AutoLootMailItem", Ledger.MailTaken) end
  if SetSendMailMoney then hooksecurefunc("SetSendMailMoney", Ledger.SetSendMoney) end
  if SendMail then hooksecurefunc("SendMail", Ledger.MailSent) end
  if type(C_SecureTransfer) == "table" then
    if C_SecureTransfer.SendMail then hooksecurefunc(C_SecureTransfer, "SendMail", Ledger.SendAccepted) end
    if C_SecureTransfer.TakeMailMoney then hooksecurefunc(C_SecureTransfer, "TakeMailMoney", Ledger.TakeAccepted) end
  end
  if C_AuctionHouse and C_AuctionHouse.CancelAuction then hooksecurefunc(C_AuctionHouse, "CancelAuction", Ledger.CancelAsked) end
  for _, name in ipairs({ "PostItem", "PostCommodity", "ConfirmPostItem", "ConfirmPostCommodity" }) do   -- the deposit is the next gold out
    if C_AuctionHouse and C_AuctionHouse[name] then hooksecurefunc(C_AuctionHouse, name, function() mark("post") end) end
  end
end

--[[ Reading it back. days is how far back: a number of days to now, nil for all time, or a stretch of the calendar
     { from = time, to = time } (to not in it); ch a character (nil for all). ]]
local function within(e, since, ch, till) return (not since or e.t >= since) and (not till or e.t < till) and (not ch or e.ch == ch) end
--[[ Where a stretch starts and stops (nil: no end); before = true gives the stretch as long just before it. ]]
local function rangeOf(days, before)
  if type(days) == "table" then
    local from, to = days.from, days.to
    if before then return from - (to - from), from end
    return from, to
  end
  if not days then return nil, nil end
  if before then return time() - 2 * days * Ledger.DAY, time() - days * Ledger.DAY end
  return time() - days * Ledger.DAY, nil
end
Ledger.RangeOf = rangeOf

--[[ Gold in and out by category: { earned, spent, net, inn = { cat = copper }, out = { cat = copper } }. before = true
     asks for the same length of time just before, for "more than last week". ]]
function Ledger.Totals(days, ch, before)
  local since, till = rangeOf(days, before)
  local sum = { earned = 0, spent = 0, net = 0, inn = {}, out = {} }
  for _, e in ipairs(data().gold) do
    if within(e, since, ch, till) and e.cat ~= "transfer" then   -- gold moved between characters is neither
      if e.amt > 0 then sum.earned = sum.earned + e.amt; sum.inn[e.cat] = (sum.inn[e.cat] or 0) + e.amt
      else sum.spent = sum.spent - e.amt; sum.out[e.cat] = (sum.out[e.cat] or 0) - e.amt end
    end
  end
  sum.net = sum.earned - sum.spent
  return sum
end

--[[ One side of the totals as rows, largest first: { { key, name, amt }, ... }. ]]
function Ledger.Rows(sum, side)
  local rows = {}
  for _, c in ipairs(Ledger.CATS) do
    local amt = sum[side][c.key]
    if amt and amt > 0 then rows[#rows + 1] = { key = c.key, name = side == "out" and c.out or c.inn, amt = amt } end
  end
  table.sort(rows, function(x, y) return x.amt > y.amt end)
  return rows
end

--[[ The lines of gold, newest first. cat narrows to a category; side to "inn" or "out". ]]
function Ledger.Log(days, ch, cat, side)
  local since, till = rangeOf(days)
  local rows = {}
  local gold = data().gold
  for i = #gold, 1, -1 do
    local e = gold[i]
    if within(e, since, ch, till) and (not cat or e.cat == cat) and (not side or (side == "inn") == (e.amt > 0)) then rows[#rows + 1] = e end
  end
  return rows
end

--[[ The trades, newest first. ]]
function Ledger.Trades(days, ch)
  local since, till = rangeOf(days)
  local rows = {}
  local trades = data().trades
  for i = #trades, 1, -1 do if within(trades[i], since, ch, till) then rows[#rows + 1] = trades[i] end end
  return rows
end

--[[ Gold on hand: the account's total, and each character's, richest first. ]]
function Ledger.OnHand()
  local total, rows = 0, {}
  for ch, copper in pairs(data().chars) do total = total + copper; rows[#rows + 1] = { ch = ch, amt = copper } end
  table.sort(rows, function(x, y) if x.amt ~= y.amt then return x.amt > y.amt end return x.ch < y.ch end)
  return total, rows
end

--[[ "118g more than last week": this stretch's net beside the stretch before it, or nil when there is nothing before. ]]
Ledger.BEFORE = { [1] = "the day before", [7] = "last week", [30] = "last month", [90] = "the last 3 months" }
function Ledger.Compare(days, ch)
  local name = type(days) == "table" and "the days before" or Ledger.BEFORE[days]
  if not name then return nil end
  local was = Ledger.Totals(days, ch, true)
  if was.earned == 0 and was.spent == 0 then return nil end
  local diff = Ledger.Totals(days, ch).net - was.net
  if diff == 0 then return "the same as " .. name end
  return Ledger.Money(diff) .. (diff > 0 and " more than " or " less than ") .. name
end

--[[ A line's words, as the log shows them. ]]
function Ledger.Words(e)
  local text = e.note or Ledger.CatName(e.cat, e.amt)
  if e.item then text = text .. ": " .. e.item end
  if e.cat == "trades" and e.note then text = (e.amt > 0 and "From " or "To ") .. e.note end
  if e.cat == "transfer" and e.note then text = (e.amt > 0 and "From " or "To ") .. (e.note:match("^[^-]+") or e.note) end
  return text
end

--[[ One side of a trade in words: "Large Brilliant Shard x4, Greater Eternal Essence x2", or nil for nothing. ]]
function Ledger.Side(items)
  local out = {}
  for _, it in ipairs(items) do out[#out + 1] = it.name .. ((it.count or 1) > 1 and (" x" .. it.count) or "") end
  return #out > 0 and table.concat(out, ", ") or nil
end

--[[ ---- auctions, read back ---- ]]

--[[ What an auction brought: the gold its letter carried, else its price. ]]
--[[ What an auction brought in: the gold its letters carried. One the game itself listed as sold, with no letter read
     yet, is taken at its price. One only thought sold, because it was gone from the list, is nothing until a letter
     says so: gone is also what a cancelled auction is, and a stack sold in part. ]]
local function broughtIn(rec)
  if rec.got then return rec.got end
  if rec.out == "sold" and not rec.guess then return rec.price * (rec.qty or 1) end
  return 0
end

--[[ The auctions posted in the stretch, newest first; out narrows to an ending, or "live" for those still up. ]]
function Ledger.Auctions(days, ch, out)
  local since, till = rangeOf(days)
  local rows = {}
  local list = data().auctions
  for i = #list, 1, -1 do
    local rec = list[i]
    if within(rec, since, ch, till) and (not out or (out == "live" and not rec.out) or rec.out == out) then rows[#rows + 1] = rec end
  end
  return rows
end

--[[ The ended auctions, newest ending first. ]]
function Ledger.Sales(days, ch)
  local rows = {}
  for _, rec in ipairs(Ledger.Auctions(days, ch)) do if rec.out then rows[#rows + 1] = rec end end
  table.sort(rows, function(x, y) return (x.done or 0) > (y.done or 0) end)
  return rows
end

--[[ An item's price over the stretch, from the days it was seen: { from, to, pct, days = how many days had a price, series, at }, or
     nil with fewer than two. ]]
function Ledger.Trend(itemID, days)
  local seen = data().prices[itemID]
  if not seen then return nil end
  local since, till = rangeOf(days)
  local first, last = since and dayOf(since), till and dayOf(till - 1)
  local list = {}
  for day, low in pairs(seen) do
    if (not first or day >= first) and (not last or day <= last) then list[#list + 1] = { day = day, low = low } end
  end
  if #list < 2 then return nil end
  table.sort(list, function(x, y) return x.day < y.day end)
  local from, to = list[1].low, list[#list].low
  local series, at = {}, {}   -- the prices and the day each was seen, counted from the first, for a chart
  for i, p in ipairs(list) do series[i], at[i] = p.low, p.day - list[1].day end
  return { from = from, to = to, pct = math.floor(100 * (to - from) / from + 0.5), days = #list, series = series, at = at }
end

--[[ The auctions by item, most gold first: { name, id, posted, sold, expired, cancelled, live, earned, dep, avg,
     rate = sold in a hundred ended (nil with none ended), uc = checks undercut in a hundred (nil with no checks), checks }. ]]
function Ledger.Items(days, ch)
  local by, rows = {}, {}
  for _, rec in ipairs(Ledger.Auctions(days, ch)) do
    local it = by[rec.name]
    if not it then
      it = { name = rec.name, id = rec.id, posted = 0, sold = 0, expired = 0, cancelled = 0, live = 0, earned = 0, dep = 0, checks = 0, under = 0 }
      by[rec.name] = it; rows[#rows + 1] = it
    end
    it.recs = it.recs or {}
    it.recs[#it.recs + 1] = rec
    it.posted = it.posted + 1
    it[rec.out or "live"] = it[rec.out or "live"] + 1
    it.earned = it.earned + broughtIn(rec)
    if rec.out == "sold" and broughtIn(rec) > 0 then it.paidN, it.paid = (it.paidN or 0) + 1, (it.paid or 0) + broughtIn(rec) end   -- the sales whose gold is known
    it.dep = it.dep + (rec.dep or 0)
    it.checks, it.under = it.checks + (rec.checks or 0), it.under + (rec.under or 0)
  end
  for _, it in ipairs(rows) do
    it.say = Ledger.Say(it, by[it.name].recs)
    it.recs = nil
    local ended = it.sold + it.expired + it.cancelled
    it.rate = ended > 0 and math.floor(100 * it.sold / ended + 0.5) or nil
    it.uc = it.checks > 0 and math.floor(100 * it.under / it.checks + 0.5) or nil
    it.avg = (it.paidN or 0) > 0 and math.floor(it.paid / it.paidN + 0.5) or nil
  end
  table.sort(rows, function(x, y) if x.earned ~= y.earned then return x.earned > y.earned end return x.name < y.name end)
  return rows
end

--[[ The auctions summed: { posted, sold, expired, cancelled, live, earned, dep, asking, rate, uc, checks }. ]]
function Ledger.AuctionSum(days, ch)
  local sum = { posted = 0, sold = 0, expired = 0, cancelled = 0, live = 0, earned = 0, dep = 0, asking = 0, checks = 0, under = 0 }
  for _, rec in ipairs(Ledger.Auctions(days, ch)) do
    sum.posted = sum.posted + 1
    sum[rec.out or "live"] = sum[rec.out or "live"] + 1
    sum.earned = sum.earned + broughtIn(rec)
    if not rec.out then sum.asking = sum.asking + rec.price * (rec.qty or 1) end
    sum.dep = sum.dep + (rec.dep or 0)
    sum.checks, sum.under = sum.checks + (rec.checks or 0), sum.under + (rec.under or 0)
  end
  local ended = sum.sold + sum.expired + sum.cancelled
  sum.rate = ended > 0 and math.floor(100 * sum.sold / ended + 0.5) or nil
  sum.uc = sum.checks > 0 and math.floor(100 * sum.under / sum.checks + 0.5) or nil
  return sum
end

--[[ "9 in 10 sold" from sold in a hundred. ]]
function Ledger.InTen(rate)
  if not rate then return nil end
  local n = math.floor(rate / 10 + 0.5)
  if n == 0 and rate > 0 then n = 1 end
  if n == 0 then return "None sold" end
  if n == 10 and rate < 100 then n = 9 end
  return n == 10 and "All sold" or (n .. " in 10 sold")
end

--[[ ---- reports ----
     A report is one measure, added up by one grouping, over the stretch and the character the window is on. The gold
     measures read the lines of gold; the auction measures read the auctions. ]]
Ledger.MEASURES = {
  { key = "gnet", name = "Net gold", of = "gold", unit = "signed" },
  { key = "gin", name = "Gross gold", of = "gold", unit = "money" },
  { key = "gout", name = "Expenses", of = "gold", unit = "money" },
  { key = "earned", name = "Gold from auctions", of = "auctions", unit = "money" },
  { key = "sold", name = "Auctions sold", of = "auctions", unit = "count" },
  { key = "posted", name = "Auctions posted", of = "auctions", unit = "count" },
  { key = "pct", name = "Share of auctions sold", of = "auctions", unit = "percent" },
  { key = "dep", name = "Deposits paid", of = "auctions", unit = "money" },
}
Ledger.GROUPS = {
  { key = "kind", name = "kind", of = "gold" }, { key = "item", name = "item", of = "auctions" },
  { key = "ch", name = "character" }, { key = "dow", name = "day of the week" }, { key = "week", name = "week" },
}
local MEASURE, GROUP = {}, {}
for _, m in ipairs(Ledger.MEASURES) do MEASURE[m.key] = m end
for _, g in ipairs(Ledger.GROUPS) do GROUP[g.key] = g end
Ledger.DEFAULT_REPORTS = { { name = "Where gold goes", m = "gout", g = "kind" }, { name = "Net gold by week", m = "gnet", g = "week" },
  { name = "Best sellers", m = "earned", g = "item" }, { name = "Share sold by item", m = "pct", g = "item" } }

--[[ The groupings a measure can be added up by: the gold measures have no items, the auction measures no kinds. ]]
function Ledger.GroupsFor(m)
  local of, keys = (MEASURE[m] or MEASURE.gnet).of, {}
  for _, g in ipairs(Ledger.GROUPS) do if not g.of or g.of == of then keys[#keys + 1] = g.key end end
  return keys
end
function Ledger.ReportName(m, g) return (MEASURE[m] or MEASURE.gnet).name .. " by " .. (GROUP[g] or GROUP.ch).name end

local DAYS = { "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday" }
local function weekday(t) return (tonumber(date("%w", t)) + 6) % 7 + 1 end   -- 1 Monday to 7 Sunday
--[[ The one thing most worth knowing about an item's auctions, from what the Ledger has seen of them, or nil:
     a price it has not sold over, the day it sells best when posted, undercut most of the time, nearly always sells,
     expires more often than it sells. it is a row of Ledger.Items before its shares are worked out; recs its auctions. ]]
function Ledger.Say(it, recs)
  local ended = it.sold + it.expired + it.cancelled
  local top = 0
  for _, rec in ipairs(recs or {}) do if rec.out == "sold" then top = math.max(top, rec.price or 0) end end
  local over = 0
  for _, rec in ipairs(recs or {}) do if rec.out == "expired" and (rec.price or 0) > top then over = over + 1 end end
  if it.sold >= 2 and over >= 2 then return "Has not sold over " .. Ledger.Money(top) end
  local done = it.sold + it.expired
  if done >= 8 and it.sold / done < 0.9 then   -- a day whose auctions sold a fifth more often than the rest
    local by, best, share = {}, nil, it.sold / done + 0.2
    for _, rec in ipairs(recs) do
      if rec.out == "sold" or rec.out == "expired" then
        local d = weekday(rec.t)
        by[d] = by[d] or { 0, 0 }
        by[d][1], by[d][2] = by[d][1] + (rec.out == "sold" and 1 or 0), by[d][2] + 1
      end
    end
    for d = 1, 7 do
      if by[d] and by[d][2] >= 3 and by[d][1] / by[d][2] >= share then best, share = d, by[d][1] / by[d][2] end
    end
    if best then return "Sells best posted on " .. DAYS[best] end
  end
  if it.checks >= 5 and it.under / it.checks >= 0.6 then return "Undercut most of the time" end
  if ended >= 5 and it.sold / ended >= 0.9 then return "Nearly always sells" end
  if ended >= 4 and it.expired > it.sold then return "Expires more often than it sells" end
  return nil
end

--[[ The net gold of each of the last days, the oldest first, by the player's own clock:
     { { day = of the month, month = "Dec", wd = 1 Monday to 7 Sunday, net = copper }, ... }. ]]
function Ledger.Daily(days, ch, last)   -- last: a time in the last day (now, unless given)
  local list, at, now = {}, {}, last or time()
  for i = days - 1, 0, -1 do
    local t = now - i * Ledger.DAY
    local d = { day = tonumber(date("%d", t)), month = date("%b", t), wd = weekday(t), net = 0 }
    list[#list + 1] = d
    at[date("%Y%m%d", t)] = d
  end
  for _, e in ipairs(data().gold) do
    local d = (not ch or e.ch == ch) and e.cat ~= "transfer" and at[date("%Y%m%d", e.t)]
    if d then d.net = d.net + e.amt end
  end
  return list
end

--[[ What a line or an auction is grouped under, and where that group sorts: by its size (nil), or in the calendar's order. ]]
local function groupOf(g, t, ch, kind)
  if g == "ch" then return (ch or ""):match("^[^-]+") or "" end
  if g == "dow" then local d = weekday(t); return DAYS[d], d end
  if g == "week" then
    local monday = t - (weekday(t) - 1) * Ledger.DAY
    return "Week of " .. date("%d %b", monday), dayOf(monday)
  end
  return kind
end

function Ledger.ReportText(m, value)
  local unit = (MEASURE[m] or MEASURE.gnet).unit
  if unit == "signed" then return (value < 0 and "-" or "+") .. Ledger.Money(value) end
  if unit == "money" then return Ledger.Money(value) end
  if unit == "percent" then return value .. "%" end
  return tostring(value)
end

--[[ The report: { rows = { { name, value, text }, ... }, total, text, top = the largest size, for the bars }. Rows are
     largest first, days and weeks in the calendar's order. ]]
function Ledger.Report(m, g, days, ch)
  local measure = MEASURE[m] or MEASURE.gnet
  m = measure.key
  local ok = false
  for _, key in ipairs(Ledger.GroupsFor(m)) do if key == g then ok = true end end
  if not ok then g = Ledger.GroupsFor(m)[1] end
  local by, rows = {}, {}
  local function add(name, order, value, ended)
    if not name then return end
    local row = by[name]
    if not row then row = { name = name, order = order, value = 0, ended = 0 }; by[name] = row; rows[#rows + 1] = row end
    row.value, row.ended = row.value + value, row.ended + (ended or 0)
  end
  local total, ended = 0, 0
  if measure.of == "gold" then
    for _, e in ipairs(Ledger.Log(days, ch, nil, m == "gin" and "inn" or (m == "gout" and "out" or nil))) do
      if e.cat ~= "transfer" then   -- gold moved between the account's characters is neither earned nor spent
        local value = m == "gout" and -e.amt or e.amt
        local name, order = groupOf(g, e.t, e.ch, Ledger.CatName(e.cat, e.amt))
        add(name, order, value)
        total = total + value
      end
    end
  else
    for _, rec in ipairs(Ledger.Auctions(days, ch)) do
      local name, order = groupOf(g, (m ~= "posted" and m ~= "dep" and rec.done) or rec.t, rec.ch, rec.name)
      local sold = rec.out == "sold"
      local value = 0
      if m == "earned" then value = broughtIn(rec)
      elseif m == "sold" or m == "pct" then value = sold and 1 or 0
      elseif m == "posted" then value = 1
      elseif m == "dep" then value = rec.dep or 0 end
      if m ~= "pct" or rec.out then
        add(name, order, value, rec.out and 1 or 0)
        total, ended = total + value, ended + (rec.out and 1 or 0)
      end
    end
  end
  local out, top = {}, 0
  for _, row in ipairs(rows) do
    if m == "pct" then row.value = row.ended > 0 and math.floor(100 * row.value / row.ended + 0.5) or 0 end
    if row.value ~= 0 or m == "pct" or m == "gnet" then
      row.text = Ledger.ReportText(m, row.value)
      top = math.max(top, math.abs(row.value))
      out[#out + 1] = row
    end
  end
  table.sort(out, function(x, y)
    if x.order and y.order and x.order ~= y.order then return x.order < y.order end
    if x.value ~= y.value then return x.value > y.value end
    return x.name < y.name
  end)
  if m == "pct" then total = ended > 0 and math.floor(100 * total / ended + 0.5) or 0 end
  return { rows = out, total = total, text = Ledger.ReportText(m, total), top = top, m = m, g = g }
end

--[[ The saved reports: the four the Ledger starts with until the list is changed. ]]
function Ledger.Reports()
  local db = data()
  if type(db.reports) ~= "table" then
    db.reports = {}
    for i, r in ipairs(Ledger.DEFAULT_REPORTS) do db.reports[i] = { name = r.name, m = r.m, g = r.g } end
  end
  return db.reports
end
function Ledger.SavedReport(m, g)
  for i, r in ipairs(Ledger.Reports()) do if r.m == m and r.g == g then return i, r end end
end
--[[ A name as typed, made fit to keep: no | (the game reads it as a code), no space at either end, 60 letters at most;
     nil for nothing left. ]]
local function cleanName(name)
  name = tostring(name or ""):gsub("|", ""):gsub("^%s+", ""):gsub("%s+$", ""):sub(1, 60)
  return name ~= "" and name or nil
end
function Ledger.SaveReport(m, g, name)
  if Ledger.SavedReport(m, g) then return end
  local list = Ledger.Reports()
  list[#list + 1] = { name = cleanName(name) or Ledger.ReportName(m, g), m = m, g = g }
end
--[[ A saved report named anew; a name with nothing in it gives it back the name of what it is. ]]
function Ledger.RenameReport(m, g, name)
  local _, saved = Ledger.SavedReport(m, g)
  if saved then saved.name = cleanName(name) or Ledger.ReportName(m, g) end
end
function Ledger.RemoveReport(m, g)
  local i = Ledger.SavedReport(m, g)
  if i then table.remove(Ledger.Reports(), i) end
end

--[[ ---- the auctions up right now, for the Ledger tab in the auction house ---- ]]

--[[ How an auction stands against the others' lowest price: "undercut" (by = copper each), "matched" (another seller at
     the same price), "version" (another version of the item is cheaper, by = copper each), "cheapest", or nil when its
     price hasn't been checked. ]]
function Ledger.Standing(rec)
  if (rec.checks or 0) == 0 then return nil end   -- asked is not answered
  if rec.low and rec.low > 0 and rec.low < rec.price then return "undercut", rec.price - rec.low end
  if rec.low and rec.low == rec.price then return "matched", 0 end   -- another seller at the same price
  if rec.lowv and rec.lowv > 0 and rec.lowv < rec.price then return "version", rec.price - rec.lowv end   -- another version is cheaper
  return "cheapest"
end

--[[ The character's auctions that are up, the soonest to end first. ]]
function Ledger.Live(ch)
  local rows = Ledger.Auctions(nil, ch, "live")
  table.sort(rows, function(x, y)
    if (x.ends or math.huge) ~= (y.ends or math.huge) then return (x.ends or math.huge) < (y.ends or math.huge) end
    return x.name < y.name
  end)
  return rows
end

--[[ Them summed: { up, asking, checked, under, soon = ending within two hours, waiting = sales the game lists whose gold is on its way, owed = their gold }. ]]
--[[ How many of a stack are still up. ]]
function Ledger.Left(rec) return rec.left or rec.qty or 1 end

--[[ The sales the game lists as made, whose gold is on its way to the mailbox: { name, id, qty, amt, by = when it is due }. ]]
function Ledger.Incoming(ch)
  local out, t = {}, time()
  for who, rows in pairs(data().incoming or {}) do
    if (not ch or who == ch) and type(rows) == "table" then
      for _, r in ipairs(rows) do if type(r) == "table" and (r.by or 0) > t then out[#out + 1] = r end end
    end
  end
  return out
end

--[[ The share of a sale the auction house keeps: the character's, as its last sale letter stated it, else 5%. The second
     value is true when it is the letter's. ]]
Ledger.CUT = 0.05
function Ledger.CutRate(ch)
  local rate = (data().cuts or {})[ch or Ledger.Char()]
  if type(rate) == "number" and rate >= 0 and rate < 1 then return rate, true end
  return Ledger.CUT, false
end
--[[ What a sale's letter will carry: its price less the cut, and its deposit back. ]]
function Ledger.AfterCut(amt, dep, ch) return math.floor(amt * (1 - (Ledger.CutRate(ch))) + 0.5) + (dep or 0) end

function Ledger.LiveSum(ch)
  local sum, t = { up = 0, asking = 0, checked = 0, under = 0, soon = 0, waiting = 0, owed = 0 }, time()
  for _, rec in ipairs(Ledger.Auctions(nil, ch)) do
    if not rec.out then
      sum.up, sum.asking = sum.up + 1, sum.asking + rec.price * Ledger.Left(rec)
      local standing = Ledger.Standing(rec)
      if standing then sum.checked = sum.checked + 1 end
      if standing == "undercut" or standing == "matched" then sum.under = sum.under + 1 end
      if standing == "version" then sum.version = (sum.version or 0) + 1 end
      if rec.ends and rec.ends - t <= 7200 then sum.soon = sum.soon + 1 end
    end
  end
  sum.net = 0
  for _, r in ipairs(Ledger.Incoming(ch)) do sum.waiting, sum.owed, sum.net = sum.waiting + 1, sum.owed + r.amt, sum.net + Ledger.AfterCut(r.amt, r.dep, ch) end
  return sum
end

--[[ The time an auction has left, in words. ]]
function Ledger.TimeLeft(rec)
  if not rec.ends then return "-" end
  local left = rec.ends - time()
  if left <= 0 then return "Ended" end
  if left < 1800 then return "Under 30 minutes" end
  if left < 5400 then return "1 hour" end
  return math.floor(left / 3600 + 0.5) .. " hours"
end
