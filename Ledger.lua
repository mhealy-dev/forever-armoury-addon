--[[ The Ledger: the account's gold and trades, written down as they happen (FA.Ledger).

     The game tells an addon that the character's money changed (PLAYER_MONEY), not why. The why is read from what is
     going on when it changes: a quest just handed in, a trade just done, a repair just asked for, or the window that
     is open (a vendor's, a trainer's, the flight map, the mailbox, the auction house). What fits none of them is "other".

     Saved in ForeverArmouryDB.ledger, for every character of the account:
       gold    { { t = time, ch = "Name-Realm", cat = category, amt = copper (minus for spent), note = text or nil, item = item name or nil }, ... } oldest first
       trades  { { t, ch, who = the other player, money = copper (minus for given), gave = { { name, count, id }, ... }, got = { ... },
                   cast = { name = enchant, on = item, mine = true when it went on this character's item } or nil }, ... } oldest first
       chars   { ["Name-Realm"] = copper on hand when last seen }
     Coins looted are added up into one line a day for each character, so a night of killing is one line. ]]

local _, FA = ...
local Ledger = {}
FA.Ledger = Ledger

Ledger.MAX = 5000          -- lines of gold kept; the oldest go first
Ledger.MAX_TRADES = 500
Ledger.DAY = 86400
--[[ The categories, in the order the Ledger lists them, each with its name for gold coming in and gold going out. ]]
Ledger.CATS = {
  { key = "auctions", inn = "Auctions", out = "Auction fees and bids" },
  { key = "quests", inn = "Quests", out = "Quests" },
  { key = "loot", inn = "Loot", out = "Loot" },
  { key = "vendor", inn = "Sold to vendors", out = "Bought from vendors" },
  { key = "trades", inn = "Trades", out = "Trades" },
  { key = "mail", inn = "Mail", out = "Postage and mail" },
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
  "TRADE_SHOW", "TRADE_ACCEPT_UPDATE", "UI_INFO_MESSAGE", "QUEST_TURNED_IN", "CHAT_MSG_MONEY" }
local IS_EVENT = {}
for _, e in ipairs(Ledger.EVENTS) do IS_EVENT[e] = true end
function Ledger.Hears(event) return IS_EVENT[event] == true end

--[[ What is going on, for naming the next change of money: the windows that are open, and things that just happened,
     each good until a moment after (the game's clock, in seconds). ]]
local open, soon, last, pending = {}, {}, nil, nil
local GRACE = 3
local function now() return GetTime and GetTime() or 0 end
local function mark(key, note, item) soon[key] = { till = now() + GRACE, note = note, item = item } end
local function fresh(key) local s = soon[key]; if s and s.till >= now() then return s end soon[key] = nil end

function Ledger.Reset() open, soon, last, pending = {}, {}, nil, nil end

function Ledger.Char()
  local name = UnitName and UnitName("player") or "?"
  local realm = GetRealmName and GetRealmName() or ""
  return realm ~= "" and (name .. "-" .. realm) or name
end

--[[ The saved ledger, with anything missing or damaged filled in. ]]
function Ledger.Init()
  local db = FA.db
  if type(db.ledger) ~= "table" then db.ledger = {} end
  for _, key in ipairs({ "gold", "trades", "chars" }) do if type(db.ledger[key]) ~= "table" then db.ledger[key] = {} end end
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
      if e.cat == "loot" and e.ch == ch and (e.amt > 0) == (amt > 0) then e.amt = e.amt + amt; e.t = t; return e end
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
  if open.auction then return "auctions", delta < 0 and "Paid at the auction house" or nil end
  if open.mail then
    s = fresh("invoice")
    if s then soon.invoice = nil; return "auctions", s.note, s.item end
    return "mail", delta < 0 and "Postage" or nil
  end
  if fresh("loot") and delta > 0 then return "loot" end
  return "other"
end

--[[ The trade as it stands, read while its window is still up: both sides' six items, the enchant slot and the money. ]]
function Ledger.ReadTrade()
  local trade = { who = (GetUnitName and GetUnitName("NPC")) or (UnitName and UnitName("NPC")) or "?", gave = {}, got = {} }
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
  if not GetInboxInvoiceInfo then return end
  local kind, item = GetInboxInvoiceInfo(index)
  if kind == "seller" and item then mark("invoice", "Sold", item)
  elseif kind == "buyer" and item then mark("invoice", "Outbid, gold returned", item) end
end

local TRADE_DONE = ERR_TRADE_COMPLETE or "Trade complete."

function Ledger.OnEvent(event, a, b, c)
  if FA.PartOn and not FA.PartOn("ledger") then last = nil; return end   -- off: nothing is written, and what it missed is not made up after
  if event == "PLAYER_MONEY" or event == "PLAYER_ENTERING_WORLD" then
    local have = GetMoney()
    if event == "PLAYER_MONEY" and last and have ~= last then
      local cat, note, item = Ledger.Why(have - last)
      Ledger.Add(cat, have - last, note, item)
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
  elseif event == "AUCTION_HOUSE_SHOW" then open.auction = true
  elseif event == "AUCTION_HOUSE_CLOSED" then open.auction = nil
  elseif event == "TRADE_SHOW" then pending = nil
  elseif event == "TRADE_ACCEPT_UPDATE" then
    if a == 1 and b == 1 then pending = Ledger.ReadTrade() else pending = nil end
  elseif event == "UI_INFO_MESSAGE" then
    if b == TRADE_DONE and Ledger.TradeDone() and FA.RefreshLedger then FA.RefreshLedger() end
  elseif event == "QUEST_TURNED_IN" then
    if (tonumber(c) or 0) > 0 then mark("quest") end
  elseif event == "CHAT_MSG_MONEY" then mark("loot")
  end
end

--[[ The game's own functions the Ledger watches: a repair asked for, and money taken from a letter. ]]
function Ledger.Hook()
  if not hooksecurefunc then return end
  if RepairAllItems then hooksecurefunc("RepairAllItems", function() mark("repair") end) end
  if TakeInboxMoney then hooksecurefunc("TakeInboxMoney", Ledger.MailTaken) end
  if AutoLootMailItem then hooksecurefunc("AutoLootMailItem", Ledger.MailTaken) end
end

--[[ Reading it back. days is how far back (nil for all time), ch a character (nil for all). ]]
local function within(e, since, ch) return (not since or e.t >= since) and (not ch or e.ch == ch) end
local function sinceOf(days, offset) return days and (time() - (days + (offset or 0)) * Ledger.DAY) or nil end

--[[ Gold in and out by category: { earned, spent, net, inn = { cat = copper }, out = { cat = copper } }. before = true
     asks for the same length of time just before, for "more than last week". ]]
function Ledger.Totals(days, ch, before)
  local since, till = sinceOf(days, before and days or 0), before and sinceOf(days) or nil
  local sum = { earned = 0, spent = 0, net = 0, inn = {}, out = {} }
  for _, e in ipairs(data().gold) do
    if within(e, since, ch) and (not till or e.t < till) then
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
  local since, rows = sinceOf(days), {}
  local gold = data().gold
  for i = #gold, 1, -1 do
    local e = gold[i]
    if within(e, since, ch) and (not cat or e.cat == cat) and (not side or (side == "inn") == (e.amt > 0)) then rows[#rows + 1] = e end
  end
  return rows
end

--[[ The trades, newest first. ]]
function Ledger.Trades(days, ch)
  local since, rows = sinceOf(days), {}
  local trades = data().trades
  for i = #trades, 1, -1 do if within(trades[i], since, ch) then rows[#rows + 1] = trades[i] end end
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
Ledger.BEFORE = { [7] = "last week", [30] = "last month", [90] = "the last 3 months" }
function Ledger.Compare(days, ch)
  local name = Ledger.BEFORE[days]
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
  return text
end

--[[ One side of a trade in words: "Large Brilliant Shard x4, Greater Eternal Essence x2", or nil for nothing. ]]
function Ledger.Side(items)
  local out = {}
  for _, it in ipairs(items) do out[#out + 1] = it.name .. ((it.count or 1) > 1 and (" x" .. it.count) or "") end
  return #out > 0 and table.concat(out, ", ") or nil
end
