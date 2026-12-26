--[[ The Ledger window (FA.ToggleLedger, /fa ledger): Overview, Gold, Trades, Auctions (Summary, Sales, Items) and Reports, drawn from what Ledger.lua wrote down.

     Its own window on the screen: dragged by its top bar, resized by its bottom right corner, faded with the slider in
     the bar. Its controls are plain words with a gold line under the one that is on; nothing is boxed. A page is a list
     of rows (FA.LedgerRows builds it; FA.LedgerTabRows the Ledger tab's in the auction house, so the tests can read it) laid out top to bottom, side by side where rows say so,
     and scrolled with the wheel. ForeverArmouryDB.ledger.win keeps the tab, the stretch of days, the size and the fade. ]]

local _, FA = ...
local Ledger = FA.Ledger

local C = {
  bg = { 0.078, 0.071, 0.063 }, deep = { 0.063, 0.055, 0.047 }, tx = { 0.894, 0.867, 0.816 }, hi = { 0.965, 0.941, 0.890 },
  mut = { 0.588, 0.553, 0.494 }, rule = { 0.169, 0.149, 0.129 }, gold = { 0.851, 0.698, 0.373 }, good = { 0.549, 0.749, 0.478 },
  bad = { 0.824, 0.439, 0.373 }, track = { 0.149, 0.133, 0.114 },
}
local TABS = { { "home", "Overview" }, { "gold", "Gold" }, { "trades", "Trades" }, { "auctions", "Auctions" }, { "reports", "Reports" } }
local SUBS = { { "summary", "Summary" }, { "sales", "Sales" }, { "items", "Items" } }
local SUB_H = 28
--[[ The columns of Your items, each a share of the width; the first is the item, the rest stand to the right. ]]
local CELLS = 9   -- the most columns a table row has: the item and eight more
local CUSTOM = -1   -- win().days for a stretch of the calendar the player sets, win().from to win().to
local PERIODS = { { 1, "1 day" }, { 7, "7 days" }, { 30, "30 days" }, { 90, "90 days" }, { 0, "All time" }, { CUSTOM, "Custom" } }
local SPAN = { [1] = "the last day", [7] = "the last 7 days", [30] = "the last 30 days", [90] = "the last 90 days", [0] = "all time", [CUSTOM] = "" }
local MIN_W, MIN_H, PAD, BAR_H = 680, 360, 18, 64
local DEFAULT = { tab = "home", tsort = "left", tdesc = false, tquick = "all", sub = "summary", rm = "gout", rg = "kind", isort = "earned", idesc = true, quick = "all", days = 30, w = 760, h = 520, alpha = 1 }
local window, state, scroll = nil, nil, 0

local function win()
  local db = FA.db.ledger or Ledger.Init()
  if type(db.win) ~= "table" then db.win = {} end
  local w = db.win
  for key, value in pairs(DEFAULT) do if type(w[key]) ~= type(value) then w[key] = value end end
  -- of the right kind is not enough: a number of days the window has no words for, a tab there isn't, a window faded to nothing
  if not SPAN[w.days] then w.days = DEFAULT.days end
  if w.days == CUSTOM and not (type(w.from) == "number" and type(w.to) == "number" and w.from <= w.to) then w.days = DEFAULT.days end
  local tab = false
  for _, t in ipairs(TABS) do if t[1] == w.tab then tab = true end end
  if not tab then w.tab = DEFAULT.tab end
  w.alpha = math.max(0.25, math.min(1, w.alpha))
  w.w, w.h = math.max(MIN_W, w.w), math.max(MIN_H, w.h)
  return w
end
--[[ The size the window can have on this screen: its saved one, no bigger than the screen less a margin (a size kept from
     a bigger screen or a smaller UI scale would leave its bar or its corner off the screen), with that largest size. ]]
local SCREEN_MARGIN = 20
local function onScreen(w, h)
  local ok, sw, sh = pcall(function() return UIParent:GetWidth(), UIParent:GetHeight() end)
  if not (ok and type(sw) == "number" and type(sh) == "number" and sw > 0 and sh > 0) then return w, h end
  local s = FA.Size() / 100   -- drawn bigger, the screen holds less of it
  sw, sh = sw / s, sh / s
  local mw, mh = math.max(MIN_W, math.floor(sw - SCREEN_MARGIN)), math.max(MIN_H, math.floor(sh - SCREEN_MARGIN))
  return math.min(w, mw), math.min(h, mh), mw, mh
end
--[[ The start of the day a time is in, by the player's clock, moved on by add days. ]]
local function dayStart(t, add)
  local d = date("*t", t)
  return time({ year = d.year, month = d.month, day = d.day + (add or 0), hour = 0 })
end
local function dayName(t)
  local s = tonumber(date("%d", t)) .. " " .. date("%b", t)
  if date("%Y", t) ~= date("%Y", time()) then s = s .. " " .. date("%Y", t) end
  return s
end
--[[ The stretch the window shows, as the Ledger reads it: a number of days, nil for all time, or the custom days. ]]
local function days()
  local w = win()
  if w.days == CUSTOM then return { from = dayStart(w.from), to = dayStart(w.to, 1) } end
  return w.days > 0 and w.days or nil
end
--[[ The stretch in words: under a figure ("the last 7 days", "2 Dec to 9 Dec"), and after "Nothing" ("in the last 7
     days", "between 2 Dec and 9 Dec", "on 9 Dec"). ]]
local function spanText()
  local w = win()
  if w.days ~= CUSTOM then return SPAN[w.days] end
  local a, b = dayName(w.from), dayName(w.to)
  return a == b and a or (a .. " to " .. b)
end
local function inSpan()
  local w = win()
  if w.days ~= CUSTOM then return "in " .. SPAN[w.days] end
  local a, b = dayName(w.from), dayName(w.to)
  return a == b and ("on " .. a) or ("between " .. a .. " and " .. b)
end
--[[ Moves one end of the custom days by add days: never past today, and the other end moved with it to keep them in order. ]]
local function stepRange(which, add)
  local w, today = win(), dayStart(time())
  local t = math.min(today, dayStart(w[which], add))
  w[which] = t
  if which == "from" and w.to < t then w.to = t end
  if which == "to" and w.from > t then w.from = t end
  scroll = 0
  FA.RefreshLedger()
end
local function short(ch) return (ch or ""):match("^[^-]+") or "" end
local function when(t) return date and date("%d %b, %H:%M", t) or "" end
local function signed(amt) return (amt < 0 and "-" or "+") .. Ledger.Money(amt) end

--[[ The rows of a page. A row is { kind = "stat" | "head" | "line" | "note", left, right, sub, color, bar (0 to 1), icon,
     at = column, of = columns }: rows that share "of" stand side by side, each column filling downward. ]]
--[[ ---- the Overview's modules ----
     The Overview is a grid four slots across. A module fills one slot or more (across by down); the modules stand in
     the order they are kept in, each in the first slots that hold it. Customize adds and removes them, moves one by
     dragging it onto another, and resizes one by dragging its corner. A saved report can be a module ("rep:measure:grouping").
     ForeverArmouryDB.ledger.win.home is the list of modules, .size the sizes that were changed. ]]
local CELL_H, CELL_GAP, GUTTER = 70, 10, 24
local HOME_START = { "hand", "net", "cin", "cout", "from", "went", "chars" }
local MOD_ORDER = { "net", "hand", "cin", "cout", "from", "went", "chars", "look", "trades", "agold", "sold", "adep", "under", "up", "cal" }

local function listRows(title, list, total, right, color)
  local rows = { { kind = "head", left = title, right = right, color = color } }
  if #list == 0 then rows[2] = { kind = "note", left = "Nothing " .. inSpan() .. "." } end
  for _, r in ipairs(list) do
    rows[#rows + 1] = { kind = "line", left = r.name, right = r.text or Ledger.Money(r.amt), bar = total > 0 and math.abs(r.amt) / total or 0, gold = r.gold, color = r.color }
  end
  return rows
end
--[[ Gold in a day's square, where there is room for a few letters: "118g", "40s", "-12g". ]]
local function shortMoney(copper)
  local a, sign = math.abs(copper), copper < 0 and "-" or ""
  if a >= 10000 then return sign .. math.floor(a / 10000 + 0.5) .. "g" end
  if a >= 100 then return sign .. math.floor(a / 100 + 0.5) .. "s" end
  return sign .. a .. "c"
end
--[[ The calendar: a square a day, a week a row from Monday, gold for a day that made money and red for one that cost
     more than it made, stronger the more it was. ]]
local function calendarRows(title, ch, d)
  local list
  if type(d) == "table" then   -- the custom days, their last 30 at most
    list = Ledger.Daily(math.max(1, math.min(30, math.floor((d.to - d.from) / Ledger.DAY + 0.5))), ch, d.to - 1)
  else list = Ledger.Daily(math.min(d or 30, 30), ch) end
  local top = 0
  for _, day in ipairs(list) do top = math.max(top, math.abs(day.net)) end
  local first, last = list[1], list[#list]
  local rows = { { kind = "head", left = title, right = first.day .. " " .. first.month .. " to " .. last.day .. " " .. last.month } }
  local caps = { kind = "cells", header = true, cols = {}, cells = {} }
  for i, name in ipairs({ "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun" }) do caps.cols[i], caps.cells[i] = 1 / 7, { name } end
  rows[2] = caps
  local week
  for _, day in ipairs(list) do
    if not week or day.wd == 1 then week = { kind = "week", days = {} }; rows[#rows + 1] = week end
    week.days[day.wd] = { day = day.day, net = day.net, text = day.net ~= 0 and shortMoney(day.net) or "", alpha = day.net == 0 and 0.06 or (0.12 + 0.7 * math.abs(day.net) / top) }
  end
  return rows
end
local function stat(left, right, sub, color) return { { kind = "stat", left = left, right = right, sub = sub, color = color } } end

--[[ A module: { title, slots across, slots down, its rows for a character, a stretch of days and that stretch in words }. ]]
local MODS = {
  net = { "Net gold", 1, 1, function(ch, d, span)
    local sum = Ledger.Totals(d, ch)
    return stat("Net gold", signed(sum.net), Ledger.Compare(d, ch) or span, sum.net < 0 and C.bad or C.good)
  end },
  hand = { "Gold on hand", 1, 1, function()
    local total, chars = Ledger.OnHand()
    return stat("Gold on hand", Ledger.Money(total), #chars == 1 and "1 character" or (#chars .. " characters"))
  end },
  cin = { "Gross gold", 1, 1, function(ch, d, span) return stat("Gross gold", Ledger.Money(Ledger.Totals(d, ch).earned), span) end },
  cout = { "Expenses", 1, 1, function(ch, d, span) return stat("Expenses", Ledger.Money(Ledger.Totals(d, ch).spent), span) end },
  from = { "Where gold came from", 2, 3, function(ch, d)
    local sum = Ledger.Totals(d, ch)
    return listRows("Where gold came from", Ledger.Rows(sum, "inn"), sum.earned)
  end },
  went = { "Where it went", 2, 3, function(ch, d)
    local sum = Ledger.Totals(d, ch)
    return listRows("Where it went", Ledger.Rows(sum, "out"), sum.spent)
  end },
  cal = { "Net gold each day", 2, 3, function(ch, d) return calendarRows("Net gold each day", ch, d) end },
  chars = { "Gold by character", 2, 2, function()
    local _, chars = Ledger.OnHand()
    local list = {}
    for i, r in ipairs(chars) do list[i] = { name = short(r.ch), amt = r.amt, gold = true } end
    return listRows("Gold by character", list, chars[1] and chars[1].amt or 0)
  end },
  look = { "Latest gold", 2, 3, function(ch, d)
    local log, list = Ledger.Log(d, ch), {}
    for i = 1, math.min(#log, 12) do list[i] = { name = Ledger.Words(log[i]), amt = 0, text = signed(log[i].amt), color = log[i].cat == "transfer" and C.mut or (log[i].amt < 0 and C.bad or C.good) } end
    local rows = listRows("Latest gold", list, 0)
    for _, r in ipairs(rows) do r.bar = nil end
    return rows
  end },
  trades = { "Latest trades", 2, 2, function(ch, d)
    local trades, list = Ledger.Trades(d, ch), {}
    for i = 1, math.min(#trades, 8) do
      local t = trades[i]
      local things = #t.gave + #t.got + (t.cast and 1 or 0)
      list[i] = { name = t.who, amt = 0, text = t.money ~= 0 and signed(t.money) or (things == 1 and "1 item" or (things .. " items")), color = t.money < 0 and C.bad or (t.money > 0 and C.good or C.mut) }
    end
    local rows = listRows("Latest trades", list, 0)
    for _, r in ipairs(rows) do r.bar = nil end
    return rows
  end },
  agold = { "Earned from auctions", 1, 1, function(ch, d, span) return stat("Earned from auctions", Ledger.Money(Ledger.AuctionSum(d, ch).earned), span) end },
  sold = { "Auctions sold", 1, 1, function(ch, d)
    local sum = Ledger.AuctionSum(d, ch)
    return stat("Auctions sold", Ledger.InTen(sum.rate) or "None ended", sum.sold .. " of " .. (sum.sold + sum.expired + sum.cancelled) .. " ended")
  end },
  adep = { "Deposits paid", 1, 1, function(ch, d, span) return stat("Deposits paid", Ledger.Money(Ledger.AuctionSum(d, ch).dep), span) end },
  under = { "Time undercut", 1, 1, function(ch, d)
    local sum = Ledger.AuctionSum(d, ch)
    return stat("Time undercut", sum.uc and (sum.uc .. "%") or "No checks", sum.checks == 1 and "from 1 check" or ("from " .. sum.checks .. " checks"), sum.uc and sum.uc >= 50 and C.bad or nil)
  end },
  up = { "Up for sale now", 1, 1, function(ch)
    local sum = Ledger.LiveSum(ch)
    return stat("Up for sale now", sum.up == 1 and "1 auction" or (sum.up .. " auctions"), "asking " .. Ledger.Money(sum.asking) .. " in all")
  end },
}
local function modOf(key)
  if MODS[key] then return MODS[key] end
  local m, g = tostring(key):match("^rep:(%w+):(%w+)$")
  if not m then return nil end
  local _, saved = Ledger.SavedReport(m, g)
  local title = saved and saved.name or Ledger.ReportName(m, g)
  return { title, 2, 3, function(ch, d)
    local report = Ledger.Report(m, g, d, ch)
    local list = {}
    for i, r in ipairs(report.rows) do list[i] = { name = r.name, amt = m == "pct" and r.value * (report.top > 0 and 1 or 0) or r.value, text = r.text, gold = true, color = r.value < 0 and C.bad or nil } end
    return listRows(title, list, m == "pct" and 100 or report.top, report.text, C.hi)
  end }
end

local Home = {}
FA.LedgerHome = Home
local function homeList()
  local w = win()
  if type(w.home) ~= "table" then w.home = {}; for i, key in ipairs(HOME_START) do w.home[i] = key end end
  if type(w.size) ~= "table" then w.size = {} end
  -- gold on hand stands first now: an Overview kept from before, with net gold ahead of it, has the two swapped once
  if not w.handFirst then
    w.handFirst = true
    local n, h
    for i, key in ipairs(w.home) do if key == "net" then n = i elseif key == "hand" then h = i end end
    if n and h and n < h then w.home[n], w.home[h] = "hand", "net" end
  end
  return w.home, w.size
end
local function indexOf(key) for i, k in ipairs((homeList())) do if k == key then return i end end end
function Home.Has(key) return indexOf(key) ~= nil end
function Home.Add(key) if modOf(key) and not indexOf(key) then local list = homeList(); list[#list + 1] = key end end
function Home.Remove(key) local i = indexOf(key); if i then table.remove((homeList()), i) end end
--[[ Dropped onto another module: it takes that one's place, and that one and the rest move along. ]]
function Home.Move(key, onto)
  local from, to = indexOf(key), indexOf(onto)
  if not (from and to) or from == to then return end
  local list = homeList()
  table.remove(list, from)
  table.insert(list, to, key)
end
function Home.Size(key)
  local _, sizes = homeList()
  local mod, size = modOf(key), sizes[key]
  if type(size) == "table" and tonumber(size[1]) and tonumber(size[2]) then return math.max(1, math.min(4, size[1])), math.max(1, math.min(4, size[2])) end
  return mod[2], mod[3]
end
function Home.Resize(key, across, down)
  if not indexOf(key) then return end
  local _, sizes = homeList()
  sizes[key] = { math.max(1, math.min(4, math.floor(across + 0.5))), math.max(1, math.min(4, math.floor(down + 0.5))) }
end
function Home.Reset() local w = win(); w.home, w.size = nil, nil; homeList() end
--[[ The modules that aren't on the Overview, to add: the Ledger's own, then the saved reports. ]]
function Home.Tray()
  local tray = {}
  for _, key in ipairs(MOD_ORDER) do if not indexOf(key) then tray[#tray + 1] = { key = key, title = MODS[key][1] } end end
  for _, r in ipairs(Ledger.Reports()) do
    local key = "rep:" .. r.m .. ":" .. r.g
    if not indexOf(key) then tray[#tray + 1] = { key = key, title = "Report: " .. r.name } end
  end
  return tray
end
--[[ Where each module stands: the first slots, row by row, that hold it. { { key, col, row, across, down, x, y, w, h }, ... }, and the grid's height. ]]
function Home.Place(width)
  local list, taken, placed, bottom = homeList(), {}, {}, 0
  local cw = (width - GUTTER * 3) / 4
  local function free(col, row, across, down)
    for r = row, row + down - 1 do for c = col, col + across - 1 do if taken[r * 4 + c] then return false end end end
    return true
  end
  for _, key in ipairs(list) do
    if modOf(key) then
      local across, down = Home.Size(key)
      local row, col = 0, nil
      while not col do
        for c = 0, 4 - across do if free(c, row, across, down) then col = c; break end end
        if not col then row = row + 1 end
      end
      for r = row, row + down - 1 do for c = col, col + across - 1 do taken[r * 4 + c] = true end end
      placed[#placed + 1] = { key = key, col = col, row = row, across = across, down = down, x = col * (cw + GUTTER), y = row * (CELL_H + CELL_GAP),
        w = across * cw + (across - 1) * GUTTER, h = down * CELL_H + (down - 1) * CELL_GAP }
      bottom = math.max(bottom, (row + down) * (CELL_H + CELL_GAP) - CELL_GAP)
    end
  end
  return placed, bottom
end
--[[ The module at a point of the grid (from its top left), and what a drop or a pull of the corner there does. ]]
function Home.At(px, py, width)
  for _, p in ipairs((Home.Place(width))) do
    if px >= p.x and px <= p.x + p.w and py >= p.y and py <= p.y + p.h then return p.key end
  end
end
function Home.Drop(key, px, py, width)
  local onto = Home.At(px, py, width)
  if onto and onto ~= key then Home.Move(key, onto); return true end
end
function Home.Span(key, px, py, width)
  local cw = (width - GUTTER * 3) / 4
  for _, p in ipairs((Home.Place(width))) do
    if p.key == key then
      Home.Resize(key, math.ceil((px - p.x + GUTTER) / (cw + GUTTER)), math.ceil((py - p.y + CELL_GAP) / (CELL_H + CELL_GAP)))
      return true
    end
  end
end
--[[ The Overview's modules, placed, each with its title and its rows. ]]
function FA.LedgerModules(ch, width)
  local d, span = days(), spanText()
  local placed, bottom = Home.Place(width or (win().w - PAD * 2))
  for _, p in ipairs(placed) do
    local mod = modOf(p.key)
    p.title, p.rows = mod[1], mod[4](ch, d, span)
  end
  return placed, bottom
end

local PAGE = {}
--[[ Under the grid while Customize is on: the modules that can be added, a click each. ]]
function PAGE.home(rows)
  if not (state and state.edit) then return end
  rows[#rows + 1] = { kind = "head", left = "Add a module" }
  local tray = Home.Tray()
  if #tray == 0 then rows[#rows + 1] = { kind = "note", left = "Every module is on the Overview." } end
  for i, t in ipairs(tray) do
    rows[#rows + 1] = { kind = "line", left = t.title, right = "Add", color = C.gold, at = (i - 1) % 3 + 1, of = 3,
      click = function() Home.Add(t.key); FA.RefreshLedger() end }
  end
end
function PAGE.gold(rows, ch)
  local log = Ledger.Log(days(), ch)
  rows[#rows + 1] = { kind = "head", left = "Every change of gold, newest first" }
  if #log == 0 then rows[#rows + 1] = { kind = "note", left = "Nothing " .. inSpan() .. "." } end
  for i = 1, math.min(#log, 400) do
    local e = log[i]
    rows[#rows + 1] = { kind = "line", left = Ledger.Words(e), sub = when(e.t) .. "  " .. short(e.ch), right = signed(e.amt), color = e.cat == "transfer" and C.mut or (e.amt < 0 and C.bad or C.good) }
  end
end
function PAGE.trades(rows, ch)
  local trades = Ledger.Trades(days(), ch)
  if #trades == 0 then rows[#rows + 1] = { kind = "note", left = "No trades " .. inSpan() .. "." } end
  local icon = C_Item and C_Item.GetItemIconByID or GetItemIcon
  for _, t in ipairs(trades) do
    rows[#rows + 1] = { kind = "head", left = t.who .. "  " .. when(t.t) .. "  " .. short(t.ch),
      right = t.money ~= 0 and signed(t.money) or nil, color = t.money < 0 and C.bad or C.good }
    for _, side in ipairs({ { t.gave, "You gave" }, { t.got, "You got" } }) do
      for _, it in ipairs(side[1]) do
        rows[#rows + 1] = { kind = "line", left = it.name .. ((it.count or 1) > 1 and (" x" .. it.count) or ""), right = side[2], icon = it.id and icon and icon(it.id) or false }
      end
    end
    if t.cast then
      rows[#rows + 1] = { kind = "line", left = t.cast.name, sub = "cast on " .. (t.cast.mine and "your " or (t.who .. "'s ")) .. t.cast.on, right = t.cast.mine and "You got" or "You gave" }
    end
  end
end

local function itemIcon(id)
  local icon = C_Item and C_Item.GetItemIconByID or GetItemIcon
  return id and icon and icon(id) or false
end
local function trendWords(trend)
  if not trend then return "-" end
  if trend.pct == 0 then return "Level" end
  return (trend.pct > 0 and "Up " or "Down ") .. math.abs(trend.pct) .. "%"
end
local function trendColor(trend) return trend and trend.pct ~= 0 and (trend.pct > 0 and C.good or C.bad) or C.mut end

local AUCTIONS = {}
function AUCTIONS.summary(rows, ch)
  local d, span = days(), spanText()
  local sum, items = Ledger.AuctionSum(d, ch), Ledger.Items(d, ch)
  local ended = sum.sold + sum.expired + sum.cancelled
  rows[#rows + 1] = { kind = "stat", left = "Earned from auctions", right = Ledger.Money(sum.earned), sub = span, at = 1, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Auctions sold", right = Ledger.InTen(sum.rate) or "None ended", sub = sum.sold .. " of " .. ended .. " ended", at = 2, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Deposits paid", right = Ledger.Money(sum.dep), sub = sum.live == 1 and "1 auction up now" or (sum.live .. " auctions up now"), at = 3, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Time undercut", right = sum.uc and (sum.uc .. "%") or "No checks", color = sum.uc and sum.uc >= 50 and C.bad or nil,
    sub = sum.checks == 1 and "from 1 check at the auction house" or ("from " .. sum.checks .. " checks at the auction house"), at = 4, of = 4 }
  rows[#rows + 1] = { kind = "head", left = "Your items" }
  if #items == 0 then rows[#rows + 1] = { kind = "note", left = "No auctions in " .. span .. "." }; return end
  FA.LedgerItems.Rows(rows, items, d)
end

--[[ ---- Your items: its columns, its order and its quick filters ----
     The item is always the first column. The rest are chosen from ICOL (Columns opens the list), up to eight. A click
     on a heading sorts by it, highest first, and again turns it round. The quick filters narrow the items.
     ForeverArmouryDB.ledger.win keeps icols (the columns), isort and idesc (the order) and quick (the filter). ]]
local function pctOrDash(n) return n and (n .. "%") or "-" end
local ICOL = {
  what = { "What happened", function(it) return it.rate or -1 end, function(it) return { Ledger.InTen(it.rate) or "Still up" } end },
  auctions = { "Auctions", function(it) return it.posted end, function(it) return { it.sold .. " of " .. it.posted } end },
  trend = { "Price trend", function(it) return it.trend and it.trend.pct or -math.huge end, function(it) return { trendWords(it.trend), trendColor(it.trend), spark = it.trend } end },
  uc = { "Undercut", function(it) return it.uc or -1 end, function(it) return { pctOrDash(it.uc), it.uc and it.uc >= 50 and C.bad or nil } end },
  dep = { "Deposits", function(it) return it.dep end, function(it) return { Ledger.Money(it.dep) } end },
  earned = { "Earned", function(it) return it.earned end, function(it) return { it.earned > 0 and Ledger.Money(it.earned) or "-", C.hi } end },
  avg = { "Usual price", function(it) return it.avg or 0 end, function(it) return { it.avg and Ledger.Money(it.avg) or "-" } end },
  live = { "Up now", function(it) return it.live end, function(it) return { tostring(it.live) } end },
  expired = { "Expired", function(it) return it.expired end, function(it) return { tostring(it.expired), it.expired > 0 and C.bad or nil } end },
  cancelled = { "Cancelled", function(it) return it.cancelled end, function(it) return { tostring(it.cancelled) } end },
  say = { "Worth knowing", function(it) return it.say or "" end, function(it) return { it.say or "-", it.say and C.tx or C.mut } end },
}
local ICOL_WIDE = { trend = 1.5, say = 2.4 }   -- the columns that need more room than a number
local ICOL_ORDER = { "what", "auctions", "trend", "uc", "dep", "earned", "avg", "live", "expired", "cancelled", "say" }
local ICOL_START = { "what", "auctions", "trend", "uc", "dep", "earned" }
local QUICK = {
  { "all", "All" },
  { "well", "Selling well", function(it) return it.rate and it.rate >= 75 end },
  { "slow", "Selling slowly", function(it) return it.rate and it.rate >= 45 and it.rate < 75 end },
  { "dead", "Not selling", function(it) return it.rate and it.rate < 45 end },
  { "under", "Undercut", function(it) return it.uc and it.uc >= 50 end },
}
local Items = { ORDER = ICOL_ORDER, MAX = CELLS - 1 }
FA.LedgerItems = Items
function Items.Title(key) return ICOL[key] and ICOL[key][1] end
function Items.Cols()
  local w = win()
  if type(w.icols) ~= "table" then w.icols = {}; for i, key in ipairs(ICOL_START) do w.icols[i] = key end end
  for i = #w.icols, 1, -1 do if not ICOL[w.icols[i]] or i > Items.MAX then table.remove(w.icols, i) end end
  return w.icols
end
function Items.Shown(key) for i, k in ipairs(Items.Cols()) do if k == key then return i end end end
--[[ A column on or off. One switched on goes where the list has it, not at the end. ]]
function Items.Set(key, on)
  if not ICOL[key] then return end
  local cols, at = Items.Cols(), Items.Shown(key)
  if on and not at and #cols < Items.MAX then
    local want = {}
    for _, k in ipairs(cols) do want[k] = true end
    want[key] = true
    for i = #cols, 1, -1 do cols[i] = nil end
    for _, k in ipairs(ICOL_ORDER) do if want[k] then cols[#cols + 1] = k end end
  elseif not on and at then
    table.remove(cols, at)
    if win().isort == key then win().isort, win().idesc = "earned", true end
  end
end
function Items.Sort(key)
  local w = win()
  if key ~= "item" and not ICOL[key] then return end
  if w.isort == key then w.idesc = not w.idesc else w.isort, w.idesc = key, key ~= "item" end
end
function Items.Quick(key) for _, q in ipairs(QUICK) do if q[1] == key then win().quick = key end end end
function Items.Reset() local w = win(); w.icols, w.isort, w.idesc, w.quick, w.rules = nil, "earned", true, "all", nil end

--[[ The player's own rules: a figure, over or under, an amount ("Earned over 5g", "Share sold under 50%"). An item is
     kept when it fits every rule; one whose figure isn't known yet fits none. ForeverArmouryDB.ledger.win.rules keeps
     them: { { k = the figure, op = "over" or "under", val = the amount }, ... }. Gold is in gold, shares in percent. ]]
local RULE = {
  what = { function(it) return it.rate end, "%", "Share sold" },
  auctions = { function(it) return it.posted end, "" },
  trend = { function(it) return it.trend and it.trend.pct end, "%" },
  uc = { function(it) return it.uc end, "%" },
  dep = { function(it) return it.dep / 10000 end, "g" },
  earned = { function(it) return it.earned / 10000 end, "g" },
  avg = { function(it) return it.avg and it.avg / 10000 end, "g" },
  live = { function(it) return it.live end, "" },
  expired = { function(it) return it.expired end, "" },
  cancelled = { function(it) return it.cancelled end, "" },
}
Items.RULES, Items.MAX_RULES = {}, 6
for _, key in ipairs(ICOL_ORDER) do if RULE[key] then Items.RULES[#Items.RULES + 1] = key end end
function Items.RuleName(key) return RULE[key] and (RULE[key][3] or ICOL[key][1]) end
function Items.RuleUnit(key) return RULE[key] and RULE[key][2] end
function Items.Rules()
  local w = win()
  if type(w.rules) ~= "table" then w.rules = {} end
  for i = #w.rules, 1, -1 do
    local r = w.rules[i]
    if type(r) ~= "table" or not RULE[r.k] or (r.op ~= "over" and r.op ~= "under") or type(r.val) ~= "number" then table.remove(w.rules, i) end
  end
  return w.rules
end
function Items.AddRule(key, op, val)
  val = tonumber(val)
  if not RULE[key] or (op ~= "over" and op ~= "under") or not val or val ~= val or math.abs(val) > 1e9 then return false end
  local rules = Items.Rules()
  if #rules >= Items.MAX_RULES then return false end
  rules[#rules + 1] = { k = key, op = op, val = val }
  return true
end
function Items.RemoveRule(i) if Items.Rules()[i] then table.remove(Items.Rules(), i) end end
function Items.RuleText(r)
  local val = r.val == math.floor(r.val) and string.format("%d", r.val) or tostring(r.val)
  return Items.RuleName(r.k) .. " " .. r.op .. " " .. val .. RULE[r.k][2]
end
local function fitsRules(it, rules)
  for _, r in ipairs(rules) do
    local v = RULE[r.k][1](it)
    if not v then return false end
    if r.op == "over" then if not (v > r.val) then return false end elseif not (v < r.val) then return false end
  end
  return true
end

--[[ The table's rows: the filters and Columns, the headings, then the items the filter keeps, in the order chosen. ]]
function Items.Rows(rows, items, d)
  local w, cols = win(), Items.Cols()
  local words = {}
  for _, q in ipairs(QUICK) do words[#words + 1] = { q[2], w.quick == q[1], function() Items.Quick(q[1]); scroll = 0; FA.RefreshLedger() end } end
  local rules = Items.Rules()
  words[#words + 1] = { "Columns", state and state.pick == true, function() state.pick = not state.pick; state.rules = nil; FA.RefreshLedger() end, right = true }
  words[#words + 1] = { #rules > 0 and ("Rules (" .. #rules .. ")") or "Rules", state and state.rules == true or #rules > 0, function() state.rules = not state.rules; state.pick = nil; FA.RefreshLedger() end, right = true }
  rows[#rows + 1] = { kind = "words", words = words, tools = true }
  local widths, shares = { 0.27 }, 0   -- the trend's column is half as wide again, for its line
  for _, key in ipairs(cols) do shares = shares + (ICOL_WIDE[key] or 1) end
  for i, key in ipairs(cols) do widths[i + 1] = 0.73 * (ICOL_WIDE[key] or 1) / math.max(1, shares) end
  local function heading(key, title)
    local sorted = w.isort == key
    return { title, sorted and C.gold or nil, function() Items.Sort(key); FA.RefreshLedger() end, sorted = sorted and (w.idesc and "desc" or "asc") or nil }
  end
  local header = { kind = "cells", header = true, cols = widths, cells = { heading("item", "Item") } }
  for _, key in ipairs(cols) do header.cells[#header.cells + 1] = heading(key, ICOL[key][1]) end
  rows[#rows + 1] = header
  local keep, test = {}, nil
  for _, q in ipairs(QUICK) do if q[1] == w.quick then test = q[3] end end
  for _, it in ipairs(items) do
    it.trend = Ledger.Trend(it.id, d)
    if (not test or test(it)) and fitsRules(it, rules) then keep[#keep + 1] = it end
  end
  local value = w.isort == "item" and function(it) return it.name end or (ICOL[w.isort] or ICOL.earned)[2]
  table.sort(keep, function(x, y)
    local a, b = value(x), value(y)
    if a ~= b then if w.idesc then return a > b end return a < b end
    return x.name < y.name
  end)
  if #keep == 0 then rows[#rows + 1] = { kind = "note", left = "None of your items fit this filter." } end
  for _, it in ipairs(keep) do
    local row = { kind = "cells", cols = widths, icon = itemIcon(it.id), bar = it.rate and it.rate / 100 or nil, cells = { { it.name } } }
    for _, key in ipairs(cols) do row.cells[#row.cells + 1] = ICOL[key][3](it) end
    rows[#rows + 1] = row
  end
end

local ENDED = { sold = "Sold", expired = "Expired", cancelled = "Cancelled" }
function AUCTIONS.sales(rows, ch)
  local sales = Ledger.Sales(days(), ch)
  rows[#rows + 1] = { kind = "head", left = "Every auction that ended, newest first" }
  if #sales == 0 then rows[#rows + 1] = { kind = "note", left = "No auctions ended " .. inSpan() .. "." } end
  for i = 1, math.min(#sales, 400) do
    local rec = sales[i]
    local sold = rec.out == "sold"
    rows[#rows + 1] = { kind = "line", icon = itemIcon(rec.id), left = rec.name .. ((rec.qty or 1) > 1 and (" x" .. rec.qty) or ""),
      sub = ENDED[rec.out] .. "  " .. when(rec.done) .. "  " .. short(rec.ch),
      right = sold and ("+" .. Ledger.Money(rec.got or rec.price * (rec.qty or 1))) or ENDED[rec.out], color = sold and C.good or (rec.out == "expired" and C.bad or C.mut) }
  end
end
function AUCTIONS.items(rows, ch)
  local d = days()
  local items = Ledger.Items(d, ch)
  if #items == 0 then rows[#rows + 1] = { kind = "note", left = "No auctions " .. inSpan() .. "." } end
  for _, it in ipairs(items) do
    local trend = Ledger.Trend(it.id, d)
    rows[#rows + 1] = { kind = "head", left = it.name, right = Ledger.InTen(it.rate) or "Still up", color = it.rate and (it.rate >= 75 and C.good or (it.rate < 45 and C.bad or C.gold)) or C.mut }
    rows[#rows + 1] = { kind = "line", icon = itemIcon(it.id), left = "Sold " .. it.sold .. " of " .. it.posted .. (it.avg and (", for about " .. Ledger.Money(it.avg)) or ""),
      sub = it.expired .. " expired  " .. it.cancelled .. " cancelled  " .. it.live .. " up now  " .. Ledger.Money(it.dep) .. " in deposits",
      right = it.earned > 0 and Ledger.Money(it.earned) or "-", color = C.hi, bar = it.rate and it.rate / 100 or nil }
    rows[#rows + 1] = { kind = trend and "chart" or "line", left = "Price trend", spark = trend, right = trend and (trendWords(trend) .. ", from " .. Ledger.Money(trend.from) .. " to " .. Ledger.Money(trend.to)) or "Not seen on two days yet", color = trendColor(trend) }
    rows[#rows + 1] = { kind = "line", left = "Time undercut", right = it.uc and (it.uc .. "% of " .. it.checks .. (it.checks == 1 and " check" or " checks")) or "No checks yet", color = it.uc and it.uc >= 50 and C.bad or C.mut }
  end
end
--[[ Reports: the saved ones, each a click away, then the one being shown. The measure and the grouping are the words
     under the bar: a click on either goes to its next. ]]
function PAGE.reports(rows, ch)
  local w = win()
  local report = Ledger.Report(w.rm, w.rg, days(), ch)
  w.rm, w.rg = report.m, report.g
  rows[#rows + 1] = { kind = "head", left = "Saved reports" }
  local saved = Ledger.Reports()
  if #saved == 0 then rows[#rows + 1] = { kind = "note", left = "None saved. Save keeps the report that is showing." } end
  for _, r in ipairs(saved) do
    local showing = r.m == w.rm and r.g == w.rg
    rows[#rows + 1] = { kind = "line", left = r.name, right = showing and "Showing" or "", color = showing and C.gold or C.mut,
      click = function() w.rm, w.rg = r.m, r.g; scroll = 0; FA.RefreshLedger() end }
  end
  local _, known = Ledger.SavedReport(w.rm, w.rg)
  rows[#rows + 1] = { kind = "head", left = (known and known.name or Ledger.ReportName(w.rm, w.rg)) .. ", " .. spanText(), right = report.text, color = C.hi }
  if #report.rows == 0 then rows[#rows + 1] = { kind = "note", left = "Nothing " .. inSpan() .. "." } end
  for _, r in ipairs(report.rows) do
    rows[#rows + 1] = { kind = "line", left = r.name, right = r.text, color = r.value < 0 and C.bad or C.hi, gold = true,
      bar = w.rm == "pct" and r.value / 100 or (report.top > 0 and math.abs(r.value) / report.top or 0) }
  end
end

function PAGE.auctions(rows, ch) AUCTIONS[AUCTIONS[win().sub] and win().sub or "summary"](rows, ch) end

function FA.LedgerRows(tab, ch)
  local rows = {}
  win()   -- the saved choices, filled in
  PAGE[PAGE[tab] and tab or "home"](rows, ch)
  return rows
end

--[[ ---- the window ---- ]]
local function paint(tex, c, a) tex:SetColorTexture(c[1], c[2], c[3], a or 1) end
local function text(parent, template, c)
  local fs = parent:CreateFontString(nil, "OVERLAY", template or "GameFontHighlightSmall")
  fs:SetTextColor(c[1], c[2], c[3])
  fs:SetJustifyH("LEFT")
  return fs
end

--[[ A control that is only its words: muted, bright with a gold line under it while it is on. ]]
--[[ How wide a font string's words are drawn, with 4 to spare: measured, so it holds with any font an addon swaps in;
     guessed from the letters (per, a letter's width) only while the game can't say. ]]
local function textW(fs, label, per)
  local ok, w = pcall(function() return fs:GetStringWidth() end)
  if ok and type(w) == "number" and w > 0 then return math.ceil(w) + 4 end
  return #(label or "") * per + 4
end
local function word(parent, label, onClick)
  local b = CreateFrame("Button", nil, parent)
  b.label = text(b, "GameFontHighlightSmall", C.mut)
  b.label:SetPoint("LEFT")
  if b.label.SetWordWrap then b.label:SetWordWrap(false) end
  b.label:SetText(label)
  b.line = b:CreateTexture(nil, "ARTWORK")
  paint(b.line, C.gold)
  b.line:SetPoint("BOTTOMLEFT", 0, 0)
  b.line:SetPoint("BOTTOMRIGHT", 0, 0)
  FA.Hair(b.line, "h")
  b.w = textW(b.label, label, 6.4)
  b:SetSize(b.w, 20)
  b:SetScript("OnClick", onClick)
  function b.Light(self, on)
    self.line:SetShown(on)
    local c = on and C.hi or C.mut
    self.label:SetTextColor(c[1], c[2], c[3])
  end
  b:Light(false)
  return b
end

local ROW_H = { stat = 70, head = 30, line = 22, note = 24, cells = 24, words = 28, chart = 74, week = 29 }
local function rowHeight(r)   -- tall: a table row with a cell on two lines
  return ROW_H[r.kind] + ((r.kind == "line" and r.sub) and 12 or 0) + ((r.kind ~= "stat" and r.bar) and 7 or 0) + ((r.kind == "cells" and r.tall) and (12 + 14 * math.max(0, (r.lines or 2) - 2)) or 0)
end

local function makeRow(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.icon = f:CreateTexture(nil, "ARTWORK")
  f.icon:SetSize(16, 16)
  f.left, f.right, f.sub = text(f, "GameFontHighlight", C.tx), text(f, "GameFontHighlight", C.tx), text(f, "GameFontHighlightSmall", C.mut)
  f.big = text(f, "GameFontHighlightLarge", C.hi)
  f.right:SetJustifyH("RIGHT")
  for _, fs in ipairs({ f.left, f.right, f.big }) do if fs.SetWordWrap then fs:SetWordWrap(false) end end   -- one line: a long one is cut, not run onto the row below
  f.unders = {}   -- the line under each lit word of a row of words
  f.rule, f.track, f.fill = f:CreateTexture(nil, "BACKGROUND"), f:CreateTexture(nil, "BACKGROUND"), f:CreateTexture(nil, "ARTWORK")
  paint(f.rule, C.rule); paint(f.track, C.track)
  FA.Hair(f.rule, "h"); f.track:SetHeight(3); f.fill:SetHeight(3)
  f.cells = {}
  f:SetScript("OnMouseUp", function(self, button) if self.click then self.click(button) end end)   -- a row that does something when clicked
  for i = 1, CELLS do
    f.cells[i] = text(f, "GameFontHighlightSmall", C.tx)
    if f.cells[i].SetWordWrap then f.cells[i]:SetWordWrap(false) end
  end
  f.lines = {}   -- the strokes of a chart
  f.dayBg, f.dayText = {}, {}   -- a calendar week's squares and their days of the month
  f.hits, f.used = {}, {}   -- buttons over the parts of a row that are clicked on their own: a heading, a filter
  f.arrow = f:CreateTexture(nil, "ARTWORK")
  f.arrow:SetTexture("Interface\\Buttons\\UI-SortArrow")
  f.arrow:SetSize(8, 8)
  return f
end

--[[ A price line's points in a box w by h: across by the day each price was seen, up by the price, the lowest at the
     bottom and the highest at the top (a level price runs along the middle). { { x, y from the top }, ... }. ]]
local function sparkPoints(trend, w, h)
  local series, at = trend.series, trend.at
  local lo, hi, last = math.huge, -math.huge, at[#at]
  for _, v in ipairs(series) do lo, hi = math.min(lo, v), math.max(hi, v) end
  local points = {}
  for i, v in ipairs(series) do
    points[i] = { last > 0 and at[i] / last * w or 0, hi > lo and (h - 2 - (v - lo) / (hi - lo) * (h - 4)) or h / 2 }
  end
  return points
end
FA.LedgerSpark = sparkPoints

--[[ The line drawn in a row, its box's top left at x, y from the row's. A client that draws no lines draws none. ]]
local function drawSpark(f, trend, x, y, w, h, color, thick)
  if not (trend and trend.series and #trend.series > 1 and f.CreateLine) then return 0 end
  local points = sparkPoints(trend, w, h)
  for i = 1, #points - 1 do
    local line = f.lines[i]
    if not line then line = f:CreateLine(nil, "ARTWORK"); f.lines[i] = line end
    line:SetColorTexture(color[1], color[2], color[3], 1)
    line:SetThickness(thick or 1.5)
    line:SetStartPoint("TOPLEFT", f, x + points[i][1], -(y + points[i][2]))
    line:SetEndPoint("TOPLEFT", f, x + points[i + 1][1], -(y + points[i + 1][2]))
    line:Show()
  end
  return #points - 1
end

--[[ A button's look, put on a Button that has its words in b.label: a dark face with an edge, the edge gold and the
     face lighter under the pointer, the face darker and the words a step down and right while it is pressed, all of
     it dim when it does nothing (b:Light(false)). ]]
local GAME_GOLD = { 1, 0.82, 0 }   -- the yellow of the game's own headings and buttons (GameFontNormal)
local FACE = { up = { 0.165, 0.145, 0.122 }, over = { 0.235, 0.204, 0.165 }, down = { 0.110, 0.098, 0.082 }, off = { 0.102, 0.090, 0.078 },
  edge = { 0.380, 0.325, 0.243 }, edgeOff = { 0.169, 0.149, 0.129 } }
local function dress(b)
  if rawget(b, "dressed") then return b end
  b.dressed = true
  b.edge = b:CreateTexture(nil, "BACKGROUND"); b.edge:SetAllPoints()
  b.face = b:CreateTexture(nil, "BORDER"); b.face:SetPoint("TOPLEFT", 1, -1); b.face:SetPoint("BOTTOMRIGHT", -1, 1)
  if rawget(b, "line") then b.line:Hide() end
  b.look = { on = true, over = false, down = false }
  local function draw()
    local s = b.look
    paint(b.edge, not s.on and FACE.edgeOff or s.over and C.gold or FACE.edge)
    paint(b.face, not s.on and FACE.off or s.down and FACE.down or s.over and FACE.over or FACE.up)
    local c = s.on and GAME_GOLD or C.mut   -- the game's own gold, as on its buttons
    b.label:SetTextColor(c[1], c[2], c[3])
    b.label:ClearAllPoints()
    b.label:SetPoint("CENTER", (s.on and s.down) and 1 or 0, (s.on and s.down) and -1 or 0)
  end
  function b.Light(self, on) self.look.on = on == true; if rawget(self, "line") then self.line:Hide() end; draw() end
  b:HookScript("OnEnter", function() b.look.over = true; draw() end)
  b:HookScript("OnLeave", function() b.look.over, b.look.down = false, false; draw() end)
  b:HookScript("OnMouseDown", function() b.look.down = true; draw() end)
  b:HookScript("OnMouseUp", function() b.look.down = false; draw() end)
  b:HookScript("OnHide", function() b.look.over, b.look.down = false, false end)
  draw()
  return b
end
local GRID = { head = { 0.200, 0.176, 0.145 }, odd = { 0.118, 0.106, 0.092 }, even = { 0.086, 0.078, 0.068 }, line = { 0.255, 0.224, 0.184 }, pad = 6 }
--[[ A row's mark, in a narrow column of its own at the table's left (r.marks: the table has the column; r.mark: this
     row's): the game's own ready-check pictures and its alert sign. ]]
local MARK_W = 24
local MARKS = { ok = { atlas = "UI-LFG-ReadyMark" }, no = { atlas = "UI-LFG-DeclineMark" }, wait = { atlas = "UI-LFG-PendingMark" },
  warn = { file = "Interface\\DialogFrame\\UI-Dialog-Icon-AlertNew" },
  dash = { dash = true } }   -- a short grey line: looked at, and nothing to do or done
local BUTTON_PAD = 20   -- a button is this much wider than its words

--[[ Whether the game has a picture of this name in its atlas: one it lacks is never asked for. ]]
local function hasAtlas(name)
  if not (name and C_Texture and C_Texture.GetAtlasInfo) then return false end
  local ok, info = pcall(C_Texture.GetAtlasInfo, name)
  return ok and info ~= nil
end
local function hit(f, i, x, w, h, click, label, icon, tip)
  local b = f.hits[i]
  if not b then b = CreateFrame("Button", nil, f); f.hits[i] = b end
  f.used[i] = true
  b.tip = tip
  if tip and not rawget(b, "tipped") then   -- what a button with only a picture does, said under the pointer
    b.tipped = true
    b:HookScript("OnEnter", function(self)
      local t = rawget(self, "tip")
      if t and GameTooltip then GameTooltip:SetOwner(self, "ANCHOR_BOTTOM"); GameTooltip:SetText(t, 1, 1, 1); GameTooltip:Show() end
    end)
    b:HookScript("OnLeave", function(self) if rawget(self, "tip") and GameTooltip then GameTooltip:Hide() end end)
  end
  if rawget(b, "icon") then b.icon:Hide() end
  b:ClearAllPoints()
  b:SetPoint("TOPLEFT", x, label and -3 or 0)
  b:SetSize(w, label and 22 or h)
  b:SetScript("OnClick", click)
  if label then   -- drawn as a button, with its own words
    if not rawget(b, "label") then b.label = text(b, "GameFontHighlightSmall", C.hi); if b.label.SetWordWrap then b.label:SetWordWrap(false) end end
    dress(b)
    b.label:SetText(icon and "" or label); b.label:Show(); b.edge:Show(); b.face:Show()
    b:Light(true)
    if icon then   -- a small square button with the game's own picture on it
      if not rawget(b, "icon") then b.icon = b:CreateTexture(nil, "OVERLAY"); b.icon:SetPoint("CENTER"); b.icon:SetSize(14, 14) end
      pcall(b.icon.SetAtlas, b.icon, icon)
      b.icon:Show()
    end
  elseif rawget(b, "dressed") then b.label:Hide(); b.edge:Hide(); b.face:Hide() end
  b:Show()
end

local function paintRow(f, r, width)
  for _, line in ipairs(f.lines) do line:Hide() end
  f.drawn = 0
  for i = 1, 7 do if f.dayBg[i] then f.dayBg[i]:Hide(); f.dayText[i]:Hide() end end
  f.arrow:Hide(); f.arrow:ClearAllPoints()
  if rawget(f, "mark") then f.mark:Hide() end
  paint(f.rule, C.rule)
  for _, part in ipairs({ f.icon, f.left, f.right, f.sub, f.big, f.rule, f.track, f.fill }) do part:Hide(); part:ClearAllPoints() end
  for _, cell in ipairs(f.cells) do cell:Hide(); cell:ClearAllPoints() end
  local grid = rawget(f, "grid")
  if grid then   -- a row last drawn as part of a grid: its ground, lines and bigger letters are taken off
    grid.ground:Hide(); grid.under:Hide(); grid.glow:Hide()
    for _, s in ipairs(grid.seps) do s:Hide() end
    if grid.lead then grid.lead:Hide() end
    for _, cell in ipairs(f.cells) do if cell.SetFontObject then cell:SetFontObject("GameFontHighlightSmall") end end
  end
  for _, fs in ipairs({ f.left, f.right, f.big }) do fs:SetWidth(0) end   -- as wide as its words, unless this kind of row says otherwise
  for _, line in pairs(f.unders) do line:Hide() end   -- pairs: only the lit words have one
  local c = r.color or C.tx
  if r.kind == "words" then   -- controls that are only their words, left to right; one marked right stands at the right edge
    local x, rx = 0, width
    for i, wd in ipairs(r.words) do
      local fs = f.cells[i]
      fs:SetWidth(0)
      fs:SetText(wd[1])
      local w = textW(fs, wd[1], 6.2) + (wd.button and BUTTON_PAD or 0)
      local icon = wd.button and hasAtlas(wd.icon) and wd.icon or nil   -- without the picture, its word
      if icon then w = 22 end
      local at = wd.right and (rx - w) or x
      if wd.right then rx = at - (wd.button and 8 or 18) end
      if wd.button then   -- a word that does something, drawn as a button
        hit(f, i, at, w, 24, wd[3], wd[1], icon, wd.tip)
        if not wd.right then x = x + w + 8 end
      else
      local tone = wd[2] and C.hi or C.mut
      fs:SetJustifyH("LEFT")
      fs:SetPoint("TOPLEFT", at, -6)
      fs:SetWidth(w + 12)
      fs:SetTextColor(tone[1], tone[2], tone[3])
      fs:Show()
      hit(f, i, at, w, 24, wd[3])
      if wd[2] then   -- a line of its own under each lit word
        local line = f.unders[i]
        if not line then line = f:CreateTexture(nil, "ARTWORK"); FA.Hair(line, "h"); f.unders[i] = line end
        paint(line, C.gold); line:ClearAllPoints(); line:SetPoint("TOPLEFT", at, -22); line:SetWidth(w); line:Show()
      end
      if not wd.right then x = x + w + 16 end
      end
    end
    return
  end
  if r.kind == "cells" then   -- a row of the table: the item at the left, the other columns each against its right edge
    local lead = r.marks and MARK_W or 0   -- the marks' column, before the item
    local cw = width - lead
    local x = lead
    local g = r.grid == true
    local m = r.marks and not r.header and MARKS[r.mark]
    if m and (m.dash or m.file or hasAtlas(m.atlas)) then
      if not rawget(f, "mark") then f.mark = f:CreateTexture(nil, "ARTWORK") end
      f.mark:ClearAllPoints()
      if m.dash then
        f.mark:SetSize(8, 2); f.mark:SetPoint("TOPLEFT", (MARK_W - 8) / 2, g and -11 or -10)
        f.mark:SetColorTexture(C.mut[1], C.mut[2], C.mut[3], 1)
      else
        f.mark:SetSize(14, 14); f.mark:SetPoint("TOPLEFT", (MARK_W - 14) / 2, g and -5 or -4)
        if f.mark.SetTexCoord then f.mark:SetTexCoord(0, 1, 0, 1) end
        if m.file then f.mark:SetTexture(m.file) else pcall(f.mark.SetAtlas, f.mark, m.atlas) end
      end
      f.mark:Show()
    end
    if g then
      --[[ A table drawn as a grid (r.grid): every other row on a lighter ground (r.odd), the heading on a band of
           its own, a line under each row and between the columns, bigger letters, and the words clear of the lines. ]]
      if not grid then
        grid = { seps = {} }
        grid.ground = f:CreateTexture(nil, "BACKGROUND"); grid.ground:SetAllPoints()
        grid.under = f:CreateTexture(nil, "BORDER"); grid.under:SetPoint("BOTTOMLEFT"); grid.under:SetPoint("BOTTOMRIGHT"); FA.Hair(grid.under, "h")
        grid.glow = f:CreateTexture(nil, "BORDER"); grid.glow:SetAllPoints(); paint(grid.glow, C.gold, 0.10)
        f.grid = grid
      end
      paint(grid.ground, r.header and GRID.head or r.odd and GRID.odd or GRID.even)
      paint(grid.under, GRID.line)
      grid.ground:Show(); grid.under:Show()
      local sx = lead
      if lead > 0 then   -- the line between the marks and the items
        if not grid.lead then grid.lead = f:CreateTexture(nil, "BORDER"); FA.Hair(grid.lead, "w") end
        paint(grid.lead, GRID.line)
        grid.lead:ClearAllPoints(); grid.lead:SetPoint("TOPLEFT", lead, 0); grid.lead:SetPoint("BOTTOMLEFT", lead, 0); grid.lead:Show()
      elseif grid.lead then grid.lead:Hide() end
      for i = 1, #r.cells - 1 do
        sx = sx + r.cols[i] * cw
        local s = grid.seps[i]
        if not s then s = f:CreateTexture(nil, "BORDER"); FA.Hair(s, "w"); grid.seps[i] = s end
        paint(s, GRID.line)
        s:ClearAllPoints(); s:SetPoint("TOPLEFT", sx, 0); s:SetPoint("BOTTOMLEFT", sx, 0); s:Show()
      end
    end
    for i, cell in ipairs(r.cells) do
      local fs, w = f.cells[i], r.cols[i] * cw
      local tone = r.header and C.mut or cell[2] or (i == 1 and C.tx or C.mut)
      local inset = (i == 1 and r.icon ~= nil) and 22 or 0
      fs:SetJustifyH(i == 1 and "LEFT" or "RIGHT")
      if fs.SetWordWrap then fs:SetWordWrap(cell.wrap == true) end   -- a cell told to runs onto a second line of a tall row
      if g and fs.SetFontObject then fs:SetFontObject(r.header and "GameFontNormalSmall" or "GameFontHighlight") end
      if g and r.header then tone = GAME_GOLD end   -- a grid's headings in the game's gold, as the game writes its own
      fs:SetPoint("TOPLEFT", x + inset + ((g and i == 1) and GRID.pad or 0), g and -6 or -5)
      fs:SetWidth(w - inset - (i == 1 and 8 or 0) - (cell.sorted and 11 or 0) - (g and (i == 1 and GRID.pad or 8) or 0))
      if cell.spark and w >= 96 and f.drawn == 0 then   -- the trend's line in the left of its cell, its words at the right
        f.drawn = drawSpark(f, cell.spark, x + 8, 5, w - 70, 14, cell[2] or C.mut)
      end
      if cell[3] then hit(f, i, x, w, 24, cell[3]) end
      if cell.sorted then   -- the heading the table is sorted by: its arrow at the column's right edge, turned for lowest first
        f.arrow:SetPoint("TOPLEFT", x + w - 9, -7)
        if cell.sorted == "desc" then f.arrow:SetTexCoord(0, 0.5625, 0, 1) else f.arrow:SetTexCoord(0, 0.5625, 1, 0) end
        f.arrow:Show()
      end
      local words = (r.header and not g) and cell[1]:upper() or cell[1]
      if g and i > 1 and not r.header then   -- a price's g, s and c in the colours of the coins
        words = words:gsub("(%d)g%f[%s%z]", "%1|cffffd100g|r"):gsub("(%d)s%f[%s%z]", "%1|cffc7c7cfs|r"):gsub("(%d)c%f[%s%z]", "%1|cffeda55fc|r")
      end
      fs:SetText(words)
      fs:SetTextColor(tone[1], tone[2], tone[3])
      fs:Show()
      x = x + w
    end
    if r.icon then f.icon:SetPoint("TOPLEFT", lead + (g and GRID.pad or 0), g and -4 or -3); f.icon:SetTexture(r.icon); f.icon:Show() end
    if r.header then f.rule:SetPoint("BOTTOMLEFT", 0, 1); f.rule:SetPoint("BOTTOMRIGHT", 0, 1); f.rule:Show() end
    if r.bar then
      f.track:SetPoint("BOTTOMLEFT", 0, 3); f.track:SetPoint("BOTTOMRIGHT", 0, 3); f.track:Show()
      paint(f.fill, C.good); f.fill:SetPoint("BOTTOMLEFT", 0, 3); f.fill:SetWidth(math.max(1, width * math.min(1, r.bar))); f.fill:Show()
    end
    return
  end
  if r.kind == "week" then   -- a week of the calendar: a square a day, its day of the month and what it made
    local w = (width - 6 * 3) / 7
    for i = 1, 7 do
      local d = r.days[i]
      if d then
        if not f.dayBg[i] then f.dayBg[i], f.dayText[i] = f:CreateTexture(nil, "BACKGROUND"), text(f, "GameFontHighlightSmall", C.mut) end
        local bg, num, amt = f.dayBg[i], f.dayText[i], f.cells[i]
        local tint = d.net < 0 and C.bad or C.gold
        local ink = d.alpha > 0.55 and C.deep or C.tx
        bg:ClearAllPoints(); bg:SetPoint("TOPLEFT", (i - 1) * (w + 3), -1); bg:SetSize(w, ROW_H.week - 3)
        paint(bg, tint, d.alpha); bg:Show()
        num:ClearAllPoints(); num:SetPoint("TOPLEFT", bg, "TOPLEFT", 3, -2); num:SetText(tostring(d.day))
        num:SetTextColor(ink[1], ink[2], ink[3]); num:Show()
        amt:SetPoint("BOTTOMRIGHT", bg, "BOTTOMRIGHT", -3, 2); amt:SetWidth(w - 6); amt:SetJustifyH("RIGHT"); amt:SetText(d.text)
        amt:SetTextColor(ink[1], ink[2], ink[3]); amt:Show()
      end
    end
    return
  end
  if r.kind == "chart" then   -- a price chart: what it is and what it says above, the line under
    f.left:SetPoint("TOPLEFT", 0, -4); f.left:SetText(r.left); f.left:SetTextColor(C.tx[1], C.tx[2], C.tx[3]); f.left:Show()
    f.right:SetPoint("TOPRIGHT", 0, -4); f.right:SetText(r.right or ""); f.right:SetTextColor(c[1], c[2], c[3]); f.right:Show()
    f.rule:SetPoint("BOTTOMLEFT", 0, 4); f.rule:SetPoint("BOTTOMRIGHT", 0, 4); f.rule:Show()
    f.drawn = drawSpark(f, r.spark, 0, 24, width, 42, c, 2)
    return
  end
  if r.kind == "stat" then   -- no wider than the slot: in a narrow one the words are cut, not run into the next module
    f.left:SetWidth(width - 8); f.big:SetWidth(width - 8)
    f.left:SetPoint("TOPLEFT", 0, -8); f.left:SetText(r.left:upper()); f.left:SetTextColor(C.mut[1], C.mut[2], C.mut[3]); f.left:Show()
    c = r.color or C.hi
    f.big:SetPoint("TOPLEFT", 0, -26); f.big:SetText(r.right); f.big:SetTextColor(c[1], c[2], c[3]); f.big:Show()
    f.sub:SetPoint("TOPLEFT", 0, -48); f.sub:SetWidth(width - 8); f.sub:SetText(r.sub or ""); f.sub:Show()
  elseif r.kind == "head" then
    f.left:SetPoint("BOTTOMLEFT", 0, 7); f.left:SetText(r.left:upper()); f.left:SetTextColor(C.mut[1], C.mut[2], C.mut[3]); f.left:Show()
    if r.right then f.right:SetPoint("BOTTOMRIGHT", 0, 7); f.right:SetText(r.right); f.right:SetTextColor(c[1], c[2], c[3]); f.right:Show() end
    f.left:SetWidth(math.max(20, width - (r.right and textW(f.right, r.right, 6.4) or 0) - 8))   -- clear of what stands at the right
    f.rule:SetPoint("BOTTOMLEFT", 0, 2); f.rule:SetPoint("BOTTOMRIGHT", 0, 2); f.rule:Show()
  elseif r.kind == "note" then
    f.left:SetPoint("TOPLEFT", 0, -4); f.left:SetWidth(width); f.left:SetText(r.left); f.left:SetTextColor(C.mut[1], C.mut[2], C.mut[3]); f.left:Show()
  else
    local x = 0
    if r.icon ~= nil then   -- an item: its icon, or the space for one
      f.icon:SetPoint("TOPLEFT", 0, -3)
      if r.icon then f.icon:SetTexture(r.icon); f.icon:Show() end
      x = 22
    end
    f.left:SetPoint("TOPLEFT", x, -4); f.left:SetWidth(width - x - 110); f.left:SetText(r.left); f.left:SetTextColor(C.tx[1], C.tx[2], C.tx[3]); f.left:Show()
    local tone = r.color or (r.bar and C.hi) or C.mut
    f.right:SetPoint("TOPRIGHT", 0, -4); f.right:SetText(r.right or ""); f.right:SetTextColor(tone[1], tone[2], tone[3]); f.right:Show()
    if r.sub then f.sub:SetPoint("TOPLEFT", x, -19); f.sub:SetWidth(width - x); f.sub:SetText(r.sub); f.sub:Show() end
    if r.bar then
      local fillC = r.gold and C.gold or C.mut
      f.track:SetPoint("BOTTOMLEFT", 0, 3); f.track:SetPoint("BOTTOMRIGHT", 0, 3); f.track:Show()
      paint(f.fill, fillC); f.fill:SetPoint("BOTTOMLEFT", 0, 3); f.fill:SetWidth(math.max(1, (width) * math.min(1, r.bar))); f.fill:Show()
    end
  end
end
--[[ The row's buttons stay up through a redraw, and only those it no longer has are hidden after it: the game drops a
     click whose button is hidden between the press and the release, even when it is shown again at once. ]]
local function drawRow(f, r, width)
  f.used = {}
  paintRow(f, r, width)
  for i, b in pairs(f.hits) do if not f.used[i] then b:Hide() end end
end

--[[ The rows put on the page: a band of rows that share "of" stands in columns, and the next full row starts under the tallest. ]]
local function layout(rows, width)
  local y, band, placed = 0, nil, {}
  for i, r in ipairs(rows) do
    local of = r.of or 1
    if not band or band.of ~= of or of == 1 then
      if band then for _, by in ipairs(band.y) do y = math.max(y, by) end end
      band = { of = of, y = {} }
      for n = 1, of do band.y[n] = y end
    end
    local at = r.at or 1
    local w = (width - GUTTER * (of - 1)) / of
    placed[i] = { x = (at - 1) * (w + GUTTER), y = band.y[at], w = w, h = rowHeight(r) }
    band.y[at] = band.y[at] + placed[i].h
  end
  if band then for _, by in ipairs(band.y) do y = math.max(y, by) end end
  return placed, y
end
FA.LedgerLayout = layout

local function refreshWindow()
  if not window or window:IsShown() == false then return end
  local w = win()
  if not FA.PartOn("ledger") then window:Hide(); return end
  local chars = select(2, Ledger.OnHand())
  if state.ch then
    local known = false
    for _, r in ipairs(chars) do if r.ch == state.ch then known = true end end
    if not known then state.ch = nil end
  end
  for _, b in ipairs(window.tabs) do b:Light(b.key == w.tab) end
  for _, b in ipairs(window.periods) do b:Light(b.key == w.days) end
  window.range:SetShown(w.days == CUSTOM)
  if w.days == CUSTOM then
    window.range.from.label:SetText(dayName(w.from)); window.range.to.label:SetText(dayName(w.to))
  end
  window.who.label:SetText(state.ch and short(state.ch) or "All characters")
  -- a list dropped from a word stays for the redraw that opened it, and goes at the next
  if state.menuNew then state.menuNew = nil else state.menu = nil end
  window.menu:SetShown(state.menu ~= nil)
  local subs = w.tab == "auctions"
  for _, b in ipairs(window.subs) do b:SetShown(subs); b:Light(b.key == w.sub) end
  local reports = w.tab == "reports"
  if reports then
    local report = Ledger.Report(w.rm, w.rg)   -- settles a grouping the measure doesn't have
    w.rm, w.rg = report.m, report.g
    local measure, group = "", ""
    for _, m in ipairs(Ledger.MEASURES) do if m.key == w.rm then measure = m.name end end
    for _, g in ipairs(Ledger.GROUPS) do if g.key == w.rg then group = g.name end end
    window.rep.measure.label:SetText("Show: " .. measure)
    window.rep.group.label:SetText("By: " .. group)
    local _, saved = Ledger.SavedReport(w.rm, w.rg)
    window.rep.save.label:SetText(saved and "Remove" or "Save")
    local box = window.rep.name
    if not (box.HasFocus and box:HasFocus() == true) then   -- not while a name is being typed: a redraw would wipe it
      box:SetText(saved and saved.name or Ledger.ReportName(w.rm, w.rg))
      if box.SetCursorPosition then box:SetCursorPosition(0) end   -- a long name shows its start
    end
  end
  for _, b in pairs(window.rep) do b:SetShown(reports) end
  local home = w.tab == "home"
  window.edit:SetShown(home)
  window.edit.label:SetText(state.edit and "Done" or "Customize")
  window.edit:Light(home and state.edit == true)
  window.reset:SetShown(home and state.edit == true)
  local top = BAR_H + PAD + ((subs or reports or home) and SUB_H or 0)
  window.view:ClearAllPoints()
  window.view:SetPoint("TOPLEFT", PAD, -top)
  window.view:SetPoint("BOTTOMRIGHT", -PAD, PAD)
  local rows = FA.LedgerRows(w.tab, state.ch)
  local width, height = w.w - PAD * 2, w.h - top - PAD
  local placed, total = layout(rows, width)
  -- the Overview: its modules in their slots, and anything else on the page under them
  local mods, under = {}, 0
  if home then
    mods, under = FA.LedgerModules(state.ch, width)
    under = under + 16
  end
  for i, m in ipairs(mods) do
    local f = window.mods[i]
    if not f then f = window.makeMod(); window.mods[i] = f end
    f.key = m.key
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", m.x, -m.y)
    f:SetSize(m.w, m.h)
    local at = layout(m.rows, m.w)
    for n, r in ipairs(m.rows) do
      local row = f.rows[n]
      if not row then row = makeRow(f); f.rows[n] = row end
      row:ClearAllPoints()
      row:SetPoint("TOPLEFT", at[n].x, -at[n].y)
      row:SetSize(at[n].w, at[n].h)
      drawRow(row, r, at[n].w)
      row:SetShown(at[n].y + at[n].h <= m.h + 1)   -- what the slots don't hold is left out
    end
    for n = #m.rows + 1, #f.rows do f.rows[n]:Hide() end
    for _, part in ipairs(f.editing) do part:SetShown(state.edit == true) end
    f:EnableMouse(state.edit == true)
    f:Show()
  end
  for i = #mods + 1, #window.mods do window.mods[i]:Hide() end
  window.shownMods = mods
  total = total + under
  scroll = math.max(0, math.min(scroll, total - height))
  window.total, window.viewH = total, height   -- for the wheel: how far the rows can go
  window.content:ClearAllPoints()
  window.content:SetPoint("TOPLEFT", 0, scroll)
  window.content:SetSize(width, math.max(1, total))
  for i, r in ipairs(rows) do
    local f = window.rows[i]
    if not f then f = makeRow(window.content); window.rows[i] = f end
    local p = placed[i]
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", p.x, -p.y - under)
    f:SetSize(p.w, p.h)
    drawRow(f, r, p.w)
    f.click = r.click
    f:EnableMouse(r.click ~= nil)
    f:Show()
  end
  for i = #rows + 1, #window.rows do window.rows[i]:Hide() end
  window.shownRows = rows
  -- the list of columns, under Your items' Columns word while it is on
  local toolsY
  for i, r in ipairs(rows) do if r.tools then toolsY = placed[i].y end end
  local picking = state.pick == true and toolsY ~= nil
  if not toolsY then state.pick = nil end
  window.pick:SetShown(picking)
  if picking then
    window.pick:ClearAllPoints()
    window.pick:SetPoint("TOPRIGHT", window, "TOPRIGHT", -PAD, -(top + toolsY + under - scroll + 26))
    for _, b in ipairs(window.pick.words) do b:Light(FA.LedgerItems.Shown(b.key) ~= nil) end
  end
  -- the player's own rules, under the Rules word while it is on
  local ruling = state.rules == true and toolsY ~= nil
  if not toolsY then state.rules = nil end
  local box = window.rules
  box:SetShown(ruling)
  if ruling then
    local Items = FA.LedgerItems
    local key = Items.RuleName(state.rk) and state.rk or "earned"
    state.rk = key
    box:ClearAllPoints()
    box:SetPoint("TOPRIGHT", window, "TOPRIGHT", -PAD, -(top + toolsY + under - scroll + 26))
    local function relabel(b, label) b.label:SetText(label); b.w = textW(b.label, label, 6.4); b:SetSize(b.w, 20) end
    relabel(box.col, Items.RuleName(key)); box.col:Light(true)
    relabel(box.op, state.rop == "under" and "is under" or "is over"); box.op:Light(true)
    box.unit:SetText(Items.RuleUnit(key) == "g" and "gold" or Items.RuleUnit(key))
    local list = Items.Rules()
    for i, b in ipairs(box.list) do
      b:SetShown(list[i] ~= nil)
      if list[i] then relabel(b, Items.RuleText(list[i])) end
    end
    box.hint:SetText(#list == 0 and "No rules yet." or "Click a rule to remove it.")
  end
end

local function build()
  local w = win()
  local f = CreateFrame("Frame", "ForeverArmouryLedger", UIParent)
  local width, height, maxW, maxH = onScreen(w.w, w.h)
  if f.SetScale then f:SetScale(FA.Size() / 100) end
  f:SetSize(width, height)
  f:SetPoint("CENTER")
  f:SetFrameStrata("MEDIUM")
  if f.SetToplevel then f:SetToplevel(true) end   -- a click brings it over the game's windows, as theirs do
  f:SetAlpha(w.alpha)
  f:EnableMouse(true)
  f:SetMovable(true)
  f:SetResizable(true)
  f:SetClampedToScreen(true)
  if f.SetResizeBounds then pcall(f.SetResizeBounds, f, MIN_W, MIN_H, maxW, maxH) end
  local bg = f:CreateTexture(nil, "BACKGROUND")
  bg:SetAllPoints(); paint(bg, C.bg)
  local edge = { { "TOPLEFT", "TOPRIGHT", 0, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, 1 }, { "TOPLEFT", "BOTTOMLEFT", 1, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", 1, 0 } }
  for _, e in ipairs(edge) do
    local t = f:CreateTexture(nil, "BORDER")
    paint(t, C.rule); t:SetPoint(e[1]); t:SetPoint(e[2])
    FA.Hair(t, e[3] > 0 and "w" or "h")
  end

  --[[ The top bar, dragged to move the window, in two lines so that nothing meets at the window's least width: the name,
       the tabs, the fade and the close; under them the character and the stretch of days. BAR_FIT is the width the
       first line needs, the second less. ]]
  local bar = CreateFrame("Frame", nil, f)
  bar:SetPoint("TOPLEFT"); bar:SetPoint("TOPRIGHT"); bar:SetHeight(BAR_H)
  bar:EnableMouse(true)
  bar:RegisterForDrag("LeftButton")
  bar:SetScript("OnDragStart", function() f:StartMoving() end)
  bar:SetScript("OnDragStop", function() f:StopMovingOrSizing() end)
  local under = bar:CreateTexture(nil, "BORDER")
  paint(under, C.rule); under:SetPoint("BOTTOMLEFT"); under:SetPoint("BOTTOMRIGHT"); FA.Hair(under, "h")
  local name = text(bar, "GameFontNormal", C.hi)
  name:SetPoint("TOPLEFT", PAD, -12); name:SetText("Ledger")
  f.tabs, f.periods = {}, {}
  local x = PAD + 64
  for _, t in ipairs(TABS) do
    local b = word(bar, t[2], function() win().tab = t[1]; scroll = 0; FA.RefreshLedger() end)
    b.key = t[1]
    b:SetPoint("TOPLEFT", x, -8)
    x = x + b.w + 18
    f.tabs[#f.tabs + 1] = b
  end
  f.barFit = x + 64 + 16 + 44 + PAD   -- the tabs, then the fade and the close
  local close = word(bar, "Close", function() f:Hide() end)
  close:SetPoint("TOPRIGHT", -PAD + 4, -8)
  f.close = close
  x = -PAD - 44
  local fade = CreateFrame("Slider", nil, bar)
  fade:SetOrientation("HORIZONTAL")
  fade:SetSize(64, 12)
  fade:SetPoint("TOPRIGHT", x, -12)
  fade:SetMinMaxValues(0.25, 1)
  fade:SetValueStep(0.05)
  local groove = fade:CreateTexture(nil, "BACKGROUND")
  paint(groove, C.track); groove:SetPoint("LEFT"); groove:SetPoint("RIGHT"); groove:SetHeight(2)
  local thumb = fade:CreateTexture(nil, "ARTWORK")
  paint(thumb, C.gold); thumb:SetSize(6, 12)
  fade:SetThumbTexture(thumb)
  fade:SetValue(w.alpha)
  fade:SetScript("OnValueChanged", function(_, value)
    if type(value) ~= "number" then return end
    value = math.max(0.25, math.min(1, value))
    win().alpha = value
    f:SetAlpha(value)
  end)
  fade:SetScript("OnEnter", function(self) GameTooltip:SetOwner(self, "ANCHOR_BOTTOM"); GameTooltip:SetText("Fade the window", 1, 1, 1); GameTooltip:Show() end)
  fade:SetScript("OnLeave", function() GameTooltip:Hide() end)
  f.fade = fade
  x = PAD + 96 + 16   -- the second line: the character, then the stretches of days
  for _, p in ipairs(PERIODS) do
    local b = word(bar, p[2], function()
      local w = win()
      if p[1] == CUSTOM and w.days ~= CUSTOM then   -- it starts as the stretch that was shown, all time as the last 90 days
        local today = dayStart(time())
        w.to, w.from = today, dayStart(time(), -math.max(1, w.days > 0 and w.days or 90) + 1)
      end
      w.days = p[1]; scroll = 0; FA.RefreshLedger()
    end)
    b.key = p[1]
    b:SetPoint("TOPLEFT", x, -36)
    x = x + b.w + 12
    f.periods[#f.periods + 1] = b
  end
  --[[ The custom days, after Custom while it is chosen: each end a day, the arrows a day back and on (shifted, a week),
       the wheel over a day as well. ]]
  local range = CreateFrame("Frame", nil, bar)
  range:SetPoint("TOPLEFT", x + 4, -36)
  range:SetSize(200, 20)
  f.range = range
  local rx = 0
  local function piece(label, onClick)
    local b = word(range, label, onClick)
    b:SetPoint("TOPLEFT", rx, 0)
    rx = rx + b.w + 4
    return b
  end
  local function stepper(which)
    local back = piece("<", function() stepRange(which, IsShiftKeyDown and IsShiftKeyDown() and -7 or -1) end)
    local day = piece("30 Sep", nil)
    day.label:SetTextColor(C.hi[1], C.hi[2], C.hi[3])
    day:EnableMouseWheel(true)
    day:SetScript("OnMouseWheel", function(_, delta) if type(delta) == "number" then stepRange(which, delta > 0 and 1 or -1) end end)
    local on = piece(">", function() stepRange(which, IsShiftKeyDown and IsShiftKeyDown() and 7 or 1) end)
    return day
  end
  range.from = stepper("from")
  local to = range:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  to:SetPoint("TOPLEFT", rx + 2, -4); to:SetText("to"); to:SetTextColor(C.mut[1], C.mut[2], C.mut[3])
  rx = rx + 20
  range.to = stepper("to")
  range:Hide()
  -- the character whose gold is shown: a click goes to the next, and round to all of them
  --[[ A list that drops from one of the window's words: a word a choice, the one in force lit; a click picks it and
       shuts the list, and so does anything else that redraws the window. ]]
  local menu = CreateFrame("Frame", nil, f)
  menu:SetFrameLevel(60)
  menu:SetClampedToScreen(true)   -- near the screen's bottom it goes up, not off it
  menu:EnableMouse(true)
  local mbg = menu:CreateTexture(nil, "BACKGROUND")
  mbg:SetAllPoints(); paint(mbg, C.deep)
  for _, e in ipairs({ { "TOPLEFT", "TOPRIGHT", 0, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, 1 }, { "TOPLEFT", "BOTTOMLEFT", 1, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", 1, 0 } }) do
    local t = menu:CreateTexture(nil, "BORDER")
    paint(t, C.rule); t:SetPoint(e[1]); t:SetPoint(e[2])
    FA.Hair(t, e[3] > 0 and "w" or "h")
  end
  menu.words = {}
  menu:Hide()
  f.menu = menu
  local function openMenu(anchor, entries, pick)
    if state.menu == anchor then state.menu = nil; FA.RefreshLedger(); return end   -- its word clicked again: shut
    local widest = 0
    for i, e in ipairs(entries) do
      local b = menu.words[i]
      if not b then
        b = word(menu, "", function() end)
        b:SetPoint("TOPLEFT", 12, -8 - (i - 1) * 20)
        menu.words[i] = b
      end
      b.label:SetText(e[2])
      b.w = textW(b.label, e[2], 6.4)
      b:SetSize(b.w, 20)
      b:Light(e[3] == true)
      b:SetScript("OnClick", function() state.menu = nil; pick(e[1]); scroll = 0; FA.RefreshLedger() end)
      b:Show()
      widest = math.max(widest, b.w)
    end
    for i = #entries + 1, #menu.words do menu.words[i]:Hide() end
    menu.count = #entries
    menu:SetSize(widest + 24, #entries * 20 + 16)
    menu:ClearAllPoints()
    menu:SetPoint("TOPLEFT", anchor, "BOTTOMLEFT", -12, -2)
    state.menu, state.menuNew = anchor, true
    FA.RefreshLedger()
  end
  -- the character whose gold is shown: all of them, or one
  f.who = word(bar, "All characters", function()
    local entries = { { false, "All characters", state.ch == nil } }
    for _, r in ipairs(select(2, Ledger.OnHand())) do entries[#entries + 1] = { r.ch, short(r.ch), state.ch == r.ch } end
    openMenu(f.who, entries, function(ch) state.ch = ch or nil end)
  end)
  f.who:SetSize(96, 20)
  f.who:SetPoint("TOPLEFT", PAD, -36)

  -- the page: clipped to the window, scrolled with the wheel
  local view = CreateFrame("Frame", nil, f)
  view:SetPoint("TOPLEFT", PAD, -BAR_H - PAD)
  view:SetPoint("BOTTOMRIGHT", -PAD, PAD)
  if view.SetClipsChildren then view:SetClipsChildren(true) end
  view:EnableMouseWheel(true)
  view:SetScript("OnMouseWheel", function(_, delta)
    if type(delta) ~= "number" then return end
    scroll = math.max(0, scroll - delta * 44)
    if state.pick or state.rules or state.menu or type(f.total) ~= "number" then
      state.pick, state.rules = nil, nil   -- the lists hang from a row: they go as the rows move
      refreshWindow()
      return
    end
    -- The rows are drawn already: the wheel only moves them. Nothing is read or laid out again.
    scroll = math.max(0, math.min(scroll, f.total - f.viewH))
    f.content:ClearAllPoints()
    f.content:SetPoint("TOPLEFT", 0, scroll)
  end)
  f.content = CreateFrame("Frame", nil, view)
  f.view = view
  -- the Overview's words under the bar: Customize (Done while it is on) and, while it is on, Reset
  f.edit = word(f, "Customize", function() state.edit = not state.edit; FA.RefreshLedger() end)
  f.edit:SetPoint("TOPLEFT", PAD, -BAR_H - 8)
  f.reset = word(f, "Reset", function() Home.Reset(); FA.RefreshLedger() end)
  f.reset:SetPoint("TOPLEFT", PAD + 90, -BAR_H - 8)
  --[[ A module's frame. While Customize is on it has an outline, Remove, and a gold corner: the frame dragged onto
       another module takes its place, the corner dragged sets how many slots it fills. Where the pointer is let go
       is read against the grid's top left. ]]
  f.mods = {}
  local function pointer()
    if not GetCursorPosition then return nil end
    local x, y = GetCursorPosition()
    local scale, left, top = f:GetEffectiveScale(), f.content:GetLeft(), f.content:GetTop()
    if type(x) ~= "number" or type(scale) ~= "number" or type(left) ~= "number" or type(top) ~= "number" then return nil end
    return x / scale - left, top - y / scale
  end
  function f.makeMod()
    local m = CreateFrame("Frame", nil, f.content)
    m.rows, m.editing = {}, {}
    for _, e in ipairs({ { "TOPLEFT", "TOPRIGHT", 0, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, 1 }, { "TOPLEFT", "BOTTOMLEFT", 1, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", 1, 0 } }) do
      local t = m:CreateTexture(nil, "BORDER")
      paint(t, C.rule); t:SetPoint(e[1], e[3] > 0 and (e[1] == "TOPLEFT" and -8 or 8) or -8, e[4] > 0 and (e[1] == "TOPLEFT" and 4 or -4) or 4)
      t:SetPoint(e[2], e[3] > 0 and (e[1] == "TOPLEFT" and -8 or 8) or 8, e[4] > 0 and (e[1] == "TOPLEFT" and 4 or -4) or -4)
      FA.Hair(t, e[3] > 0 and "w" or "h")
      m.editing[#m.editing + 1] = t
    end
    m.remove = word(m, "Remove", function() Home.Remove(m.key); FA.RefreshLedger() end)
    m.remove:SetPoint("TOPRIGHT", 0, 2)
    m.remove:SetFrameLevel(20)
    m.editing[#m.editing + 1] = m.remove
    m.grip = CreateFrame("Button", nil, m)
    m.grip:SetSize(14, 14)
    m.grip:SetPoint("BOTTOMRIGHT", 8, -4)
    m.grip:SetFrameLevel(20)
    local a, b = m.grip:CreateTexture(nil, "OVERLAY"), m.grip:CreateTexture(nil, "OVERLAY")
    paint(a, C.gold); a:SetSize(10, 2); a:SetPoint("BOTTOMRIGHT")
    paint(b, C.gold); b:SetSize(2, 10); b:SetPoint("BOTTOMRIGHT")
    m.grip:SetScript("OnMouseDown", function() m.gripX, m.gripY = pointer() end)
    m.grip:SetScript("OnMouseUp", function()
      local px, py = pointer()
      local moved = px and type(m.gripX) == "number" and math.abs(px - m.gripX) + math.abs(py - m.gripY) or 0
      m.gripX, m.gripY = nil, nil
      if moved < 6 then return end   -- a click on the corner changes nothing: it overhangs the module, so a click would grow it
      if px and Home.Span(m.key, px, py, win().w - PAD * 2) then FA.RefreshLedger() end
    end)
    m.editing[#m.editing + 1] = m.grip
    m:RegisterForDrag("LeftButton")
    m:SetScript("OnDragStop", function()
      local px, py = pointer()
      if px and Home.Drop(m.key, px, py, win().w - PAD * 2) then FA.RefreshLedger() end
    end)
    return m
  end
  -- the Reports tab's words under the bar: what is measured, what it is added up by, and Save or Remove
  f.rep = {}
  f.rep.measure = word(f, "Show: Share of auctions sold", function()
    local entries = {}
    for i, m in ipairs(Ledger.MEASURES) do entries[i] = { m.key, m.name, win().rm == m.key } end
    openMenu(f.rep.measure, entries, function(key) win().rm = key end)
  end)
  f.rep.measure:SetPoint("TOPLEFT", PAD, -BAR_H - 8)
  f.rep.group = word(f, "By: day of the week", function()
    local entries = {}
    for i, key in ipairs(Ledger.GroupsFor(win().rm)) do
      for _, g in ipairs(Ledger.GROUPS) do if g.key == key then entries[i] = { key, g.name, win().rg == key } end end
    end
    openMenu(f.rep.group, entries, function(key) win().rg = key end)
  end)
  f.rep.group:SetPoint("TOPLEFT", PAD + 185, -BAR_H - 8)
  --[[ The report's name, to type over: Enter keeps it (saving the report if it wasn't), Escape puts it back. Only a line
       under it, as the window's other controls. ]]
  local name = CreateFrame("EditBox", nil, f)
  name:SetAutoFocus(false)
  name:SetFontObject("GameFontHighlightSmall")
  name:SetTextColor(C.tx[1], C.tx[2], C.tx[3])
  name:SetMaxLetters(60)
  name:SetSize(150, 20)
  name:SetPoint("TOPLEFT", PAD + 325, -BAR_H - 8)
  local line = name:CreateTexture(nil, "ARTWORK")
  paint(line, C.rule); line:SetPoint("BOTTOMLEFT"); line:SetPoint("BOTTOMRIGHT"); FA.Hair(line, "h")
  name:SetScript("OnEnterPressed", function(self)
    local w, typed = win(), self:GetText()
    if Ledger.SavedReport(w.rm, w.rg) then Ledger.RenameReport(w.rm, w.rg, typed) else Ledger.SaveReport(w.rm, w.rg, typed) end
    self:ClearFocus()
    FA.RefreshLedger()
  end)
  name:SetScript("OnEscapePressed", function(self) self:ClearFocus(); FA.RefreshLedger() end)
  name:SetScript("OnEnter", function(self) GameTooltip:SetOwner(self, "ANCHOR_BOTTOM"); GameTooltip:SetText("The report's name. Type one and press Enter.", 1, 1, 1); GameTooltip:Show() end)
  name:SetScript("OnLeave", function() GameTooltip:Hide() end)
  f.rep.name = name
  f.rep.save = word(f, "Remove", function()
    local w = win()
    if Ledger.SavedReport(w.rm, w.rg) then Ledger.RemoveReport(w.rm, w.rg) else Ledger.SaveReport(w.rm, w.rg) end
    FA.RefreshLedger()
  end)
  f.rep.save:SetPoint("TOPLEFT", PAD + 490, -BAR_H - 8)
  -- Your items' columns: a small list over the page, a word a column, lit while it is shown
  local pick = CreateFrame("Frame", nil, f)
  pick:SetFrameLevel(50)
  pick:SetClampedToScreen(true)
  pick:EnableMouse(true)
  pick:SetSize(150, #FA.LedgerItems.ORDER * 20 + 40)
  local pbg = pick:CreateTexture(nil, "BACKGROUND")
  pbg:SetAllPoints(); paint(pbg, C.deep)
  for _, e in ipairs({ { "TOPLEFT", "TOPRIGHT", 0, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, 1 }, { "TOPLEFT", "BOTTOMLEFT", 1, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", 1, 0 } }) do
    local t = pick:CreateTexture(nil, "BORDER")
    paint(t, C.rule); t:SetPoint(e[1]); t:SetPoint(e[2])
    FA.Hair(t, e[3] > 0 and "w" or "h")
  end
  pick.words = {}
  for i, key in ipairs(FA.LedgerItems.ORDER) do
    local b = word(pick, FA.LedgerItems.Title(key), function() FA.LedgerItems.Set(key, not FA.LedgerItems.Shown(key)); FA.RefreshLedger() end)
    b.key = key
    b:SetPoint("TOPLEFT", 12, -8 - (i - 1) * 20)
    pick.words[i] = b
  end
  pick.reset = word(pick, "Reset", function() FA.LedgerItems.Reset(); FA.RefreshLedger() end)
  pick.reset:SetPoint("BOTTOMLEFT", 12, 6)
  pick:Hide()
  f.pick = pick
  --[[ The player's own rules: the figure (a list drops from it), over or under, an amount to type, Add rule; then the
       rules there are, each taken out by a click. ]]
  local rules = CreateFrame("Frame", nil, f)
  rules:SetFrameLevel(50)
  rules:SetClampedToScreen(true)
  rules:EnableMouse(true)
  rules:SetSize(290, 62 + FA.LedgerItems.MAX_RULES * 20 + 26)
  local rbg = rules:CreateTexture(nil, "BACKGROUND")
  rbg:SetAllPoints(); paint(rbg, C.deep)
  for _, e in ipairs({ { "TOPLEFT", "TOPRIGHT", 0, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, 1 }, { "TOPLEFT", "BOTTOMLEFT", 1, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", 1, 0 } }) do
    local t = rules:CreateTexture(nil, "BORDER")
    paint(t, C.rule); t:SetPoint(e[1]); t:SetPoint(e[2])
    FA.Hair(t, e[3] > 0 and "w" or "h")
  end
  rules.col = word(rules, "Earned", function()
    local entries = {}
    for i, key in ipairs(FA.LedgerItems.RULES) do entries[i] = { key, FA.LedgerItems.RuleName(key), state.rk == key } end
    openMenu(rules.col, entries, function(key) state.rk = key end)
  end)
  rules.col:SetPoint("TOPLEFT", 12, -8)
  rules.op = word(rules, "is over", function() state.rop = state.rop == "under" and "over" or "under"; FA.RefreshLedger() end)
  rules.op:SetPoint("TOPLEFT", 12, -32)
  local amount = CreateFrame("EditBox", nil, rules)
  amount:SetAutoFocus(false)
  amount:SetFontObject("GameFontHighlightSmall")
  amount:SetTextColor(C.tx[1], C.tx[2], C.tx[3])
  amount:SetMaxLetters(10)
  amount:SetSize(60, 20)
  amount:SetPoint("TOPLEFT", 84, -32)
  local under = amount:CreateTexture(nil, "ARTWORK")
  paint(under, C.rule); under:SetPoint("BOTTOMLEFT"); under:SetPoint("BOTTOMRIGHT"); FA.Hair(under, "h")
  rules.amount = amount
  rules.unit = text(rules, "GameFontHighlightSmall", C.mut)
  rules.unit:SetPoint("LEFT", amount, "RIGHT", 6, 0)
  local function addRule()
    if FA.LedgerItems.AddRule(state.rk or "earned", state.rop or "over", amount:GetText()) then amount:SetText("") end
    amount:ClearFocus()
    scroll = 0
    FA.RefreshLedger()
  end
  rules.add = word(rules, "Add rule", addRule)
  rules.add:SetPoint("TOPLEFT", 200, -32)
  rules.add:Light(true)
  amount:SetScript("OnEnterPressed", addRule)
  amount:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
  rules.list = {}
  for i = 1, FA.LedgerItems.MAX_RULES do
    local b = word(rules, "", function() FA.LedgerItems.RemoveRule(i); scroll = 0; FA.RefreshLedger() end)
    b:SetPoint("TOPLEFT", 12, -62 - (i - 1) * 20)
    b:Light(true)
    rules.list[i] = b
  end
  rules.hint = text(rules, "GameFontHighlightSmall", C.mut)
  rules.hint:SetPoint("BOTTOMLEFT", 12, 8)
  rules:Hide()
  f.rules = rules
  -- the Auctions tab's own pages, as words under the bar
  f.subs = {}
  local sx = PAD
  for _, t in ipairs(SUBS) do
    local b = word(f, t[2], function() win().sub = t[1]; scroll = 0; FA.RefreshLedger() end)
    b.key = t[1]
    b:SetPoint("TOPLEFT", sx, -BAR_H - 8)
    sx = sx + b.w + 18
    f.subs[#f.subs + 1] = b
  end
  f.rows = {}

  -- the corner: dragged to resize
  local grip = CreateFrame("Button", nil, f)
  grip:SetSize(14, 14)
  grip:SetPoint("BOTTOMRIGHT", -2, 2)
  local corner = grip:CreateTexture(nil, "OVERLAY")
  paint(corner, C.gold, 0.7); corner:SetSize(8, 2); corner:SetPoint("BOTTOMRIGHT")
  local corner2 = grip:CreateTexture(nil, "OVERLAY")
  paint(corner2, C.gold, 0.7); corner2:SetSize(2, 8); corner2:SetPoint("BOTTOMRIGHT")
  grip:SetScript("OnMouseDown", function() f:StartSizing("BOTTOMRIGHT") end)
  grip:SetScript("OnMouseUp", function() f:StopMovingOrSizing() end)
  f:SetScript("OnSizeChanged", function(_, width, height)
    if type(width) ~= "number" or type(height) ~= "number" then return end
    local saved = win()
    saved.w, saved.h = math.max(MIN_W, math.floor(width + 0.5)), math.max(MIN_H, math.floor(height + 0.5))
    FA.RefreshLedger()
  end)
  f:SetScript("OnShow", function() FA.RefreshLedger() end)
  if UISpecialFrames then tinsert(UISpecialFrames, "ForeverArmouryLedger") end   -- Escape closes it
  f:Hide()
  return f
end

--[[ The window's layer: the game's windows' own, except while the Ledger tab's page is up, which is a layer above the
     auction house's (its favourite stars are in HIGH): then one above that, or the page would lie over the window. ]]
local function layer()
  if not (window and window.SetFrameStrata) then return end
  local page = _G.ForeverArmouryLedgerTabPage
  window:SetFrameStrata(page and page:IsShown() and "DIALOG" or "MEDIUM")
end

function FA.ToggleLedger()
  if FA.LEDGER == false then return end   -- not released: a packaged copy has no Ledger window
  if not window then state = {}; window = build() end
  if window:IsShown() then window:Hide() else
    layer()
    -- the screen may have changed since (its size, the UI scale): the window no bigger than it now is
    local w = win()
    local width, height, maxW, maxH = onScreen(w.w, w.h)
    if window.SetResizeBounds then pcall(window.SetResizeBounds, window, MIN_W, MIN_H, maxW, maxH) end
    window:SetSize(width, height)
    window:Show()
    if window.Raise then window:Raise() end   -- over what is open, the auction house too
    FA.RefreshLedger()
  end
end

--[[ ---- the Ledger tab in the auction house ----
     A tab after the game's own (Buy, Sell, Auctions) that lays one page over the window: the character's auctions as they
     stand right now. The game's frames under it are left as they are, and its own tabs are only made to look unselected,
     so nothing of the game's is changed that its buying and posting read. A click on one of the game's tabs, or the
     window closing, puts the page away. ]]
--[[ The tab is the player's to arrange, as Your items is: Columns lists the table's columns, Sections the figures across
     the top and the lists under the table; a heading clicked sorts, and the words above the table narrow it.
     ForeverArmouryDB.ledger.win keeps tcols, tsecs, tsort, tdesc and tquick. ]]
local ahTab, ahPage
local TREND = setmetatable({}, { __mode = "k" })   -- an auction's price trend, kept beside its record: the records are the saved ones
local tabScroll = 0
local tabState = {}   -- which of the two lists is open: "cols" or "secs"
local function standingOf(rec)
  local standing, by = Ledger.Standing(rec)
  if standing == "undercut" then return { "Undercut by " .. Ledger.Money(by), C.bad } end
  if standing == "matched" then return { "Matched", C.bad } end
  if standing == "version" then return { "Other version " .. Ledger.Money(by) .. " less", C.gold } end
  return { standing and "Cheapest" or "Not checked yet", standing and C.good or C.mut }
end
local TCOL = {
  price = { "Your price", function(r) return r.price end, function(r) return { Ledger.Money(r.price), C.hi } end },
  low = { "Lowest other", function(r) return r.low or 0 end, function(r) return { r.low and Ledger.Money(r.low) or "-" } end },
  trend = { "Trend, 7 days", function(r) return TREND[r] and TREND[r].pct or -math.huge end, function(r) return { trendWords(TREND[r]), trendColor(TREND[r]), spark = TREND[r] } end },
  lowv = { "Other versions", function(r) return r.lowv or 0 end, function(r) return { r.lowv and Ledger.Money(r.lowv) or "-" } end },
  stand = { "Standing", function(r)
    local st, by = Ledger.Standing(r)
    if st == "undercut" then return 3e9 + by elseif st == "matched" then return 2e9 elseif st == "version" then return 1e9 + by end
    return st and 0 or -1
  end, standingOf },
  left = { "Time left", function(r) return r.ends or math.huge end, function(r) return { Ledger.TimeLeft(r), r.ends and r.ends - time() <= 7200 and C.gold or nil } end },
  total = { "Asking in all", function(r) return r.price * Ledger.Left(r) end, function(r) return { Ledger.Money(r.price * Ledger.Left(r)) } end },
  dep = { "Deposit", function(r) return r.dep or 0 end, function(r) return { r.dep and Ledger.Money(r.dep) or "-" } end },
  uc = { "Undercut", function(r) return (r.checks or 0) > 0 and r.under / r.checks or -1 end,
    function(r) local n = (r.checks or 0) > 0 and math.floor(100 * (r.under or 0) / r.checks + 0.5) or nil; return { n and (n .. "%") or "-", n and n >= 50 and C.bad or nil } end },
  checks = { "Checks", function(r) return r.checks or 0 end, function(r) return { tostring(r.checks or 0) } end },
}
local TCOL_ORDER = { "price", "low", "lowv", "trend", "stand", "left", "total", "dep", "uc", "checks" }
local TCOL_START = { "price", "low", "trend", "stand", "left" }
local TQUICK = {
  { "all", "All" },
  { "under", "Undercut", function(r) local st = Ledger.Standing(r); return st == "undercut" or st == "matched" end },
  { "version", "Other versions", function(r) return Ledger.Standing(r) == "version" end },
  { "best", "Cheapest", function(r) return Ledger.Standing(r) == "cheapest" end },
  { "soon", "Ending soon", function(r) return r.ends and r.ends - time() <= 7200 end },
}
local function count(n) return n == 1 and "1 auction" or (n .. " auctions") end
--[[ The sections: the figures across the top (four to a row), then the lists under the table. ]]
local TSEC = {
  up = { "Up for sale now", function(sum) return { right = count(sum.up), sub = "asking " .. Ledger.Money(sum.asking) .. " in all" } end },
  under = { "Undercut right now", function(sum) return { right = sum.under .. " of " .. sum.up, color = sum.under > 0 and C.bad or nil, sub = (sum.version and sum.version > 0 and (sum.version .. " with a cheaper version, ") or "") .. (sum.checked == sum.up and "all checked" or (sum.checked .. " checked so far")) } end },
  waiting = { "Sold, gold on its way", function(sum, _, ch)
    local rate = Ledger.CutRate(ch)
    local pct = (math.floor(rate * 1000 + 0.5) / 10) .. "%"
    return { right = Ledger.Money(sum.net or 0),
      sub = (sum.waiting == 1 and "1 sale" or (sum.waiting .. " sales")) .. ", after the " .. pct .. " cut" } end },
  soon = { "Ending soon", function(sum) return { right = count(sum.soon), sub = "within 2 hours" } end },
  stake = { "Deposits at stake", function(_, live) local dep = 0; for _, r in ipairs(live) do dep = dep + (r.dep or 0) end; return { right = Ledger.Money(dep), sub = "lost if they don't sell" } end },
  month = { "Earned from auctions", function(_, _, ch) return { right = Ledger.Money(Ledger.AuctionSum(30, ch).earned), sub = "the last 30 days" } end },
  share = { "Time undercut", function(_, _, ch) local a = Ledger.AuctionSum(30, ch); return { right = a.uc and (a.uc .. "%") or "No checks", color = a.uc and a.uc >= 50 and C.bad or nil, sub = "the last 30 days" } end },
  movers = { "Price movers, 7 days", list = true },
}
local TSEC_ORDER = { "up", "under", "waiting", "soon", "stake", "month", "share", "movers" }
local TSEC_START = { "up", "under", "waiting", "soon" }

local Tab = { COLS = TCOL_ORDER, SECS = TSEC_ORDER, MAX = CELLS - 1 }
FA.LedgerTab = Tab
local function kept(field, known, start, max)
  local w = win()
  if type(w[field]) ~= "table" then w[field] = {}; for i, key in ipairs(start) do w[field][i] = key end end
  for i = #w[field], 1, -1 do if not known[w[field][i]] or (max and i > max) then table.remove(w[field], i) end end
  return w[field]
end
local function has(list, key) for i, k in ipairs(list) do if k == key then return i end end end
local function switch(list, order, key, on, max)   -- on: in the place the order has it; off: out
  local at = has(list, key)
  if on and not at and (not max or #list < max) then
    local want = { [key] = true }
    for _, k in ipairs(list) do want[k] = true end
    for i = #list, 1, -1 do list[i] = nil end
    for _, k in ipairs(order) do if want[k] then list[#list + 1] = k end end
  elseif not on and at then table.remove(list, at) end
end
function Tab.Cols() return kept("tcols", TCOL, TCOL_START, Tab.MAX) end
function Tab.Secs() return kept("tsecs", TSEC, TSEC_START) end
function Tab.ColTitle(key) return TCOL[key] and TCOL[key][1] end
function Tab.SecTitle(key) return TSEC[key] and TSEC[key][1] end
function Tab.ColShown(key) return has(Tab.Cols(), key) end
function Tab.SecShown(key) return has(Tab.Secs(), key) end
function Tab.SetCol(key, on)
  if not TCOL[key] then return end
  switch(Tab.Cols(), TCOL_ORDER, key, on, Tab.MAX)
  if not on and win().tsort == key then win().tsort, win().tdesc = "left", false end
end
function Tab.SetSec(key, on) if TSEC[key] then switch(Tab.Secs(), TSEC_ORDER, key, on) end end
function Tab.Sort(key)
  local w = win()
  if key ~= "item" and not TCOL[key] then return end
  if w.tsort == key then w.tdesc = not w.tdesc else w.tsort, w.tdesc = key, not (key == "item" or key == "left") end
end
function Tab.Quick(key) for _, q in ipairs(TQUICK) do if q[1] == key then win().tquick = key end end end
function Tab.Reset() local w = win(); w.tcols, w.tsecs, w.tsort, w.tdesc, w.tquick = nil, nil, "left", false, "all" end

--[[ The tab's auctions as its table shows them: those the filter keeps, in the order of the heading clicked. ]]
local function listed(live)
  local w, keep, test = win(), {}, nil
  for _, q in ipairs(TQUICK) do if q[1] == w.tquick then test = q[3] end end
  for _, rec in ipairs(live) do
    TREND[rec] = TREND[rec] or Ledger.Trend(rec.id, 7)
    if not test or test(rec) then keep[#keep + 1] = rec end
  end
  local value = w.tsort == "item" and function(r) return r.name end or (TCOL[w.tsort] or TCOL.left)[2]
  table.sort(keep, function(x, y)
    local a, b = value(x), value(y)
    if a ~= b then if w.tdesc then return a > b end return a < b end
    if x.name ~= y.name then return x.name < y.name end
    return (x.a or 0) < (y.a or 0)
  end)
  return keep
end
--[[ The auctions in the order the page that is up lists them, for a scan to run down; nil with neither page up. ]]
function FA.ScanOrder()
  if FA.SellTabShown and FA.SellTabShown() then return FA.Sell.UpOrder() end
  if ahPage and ahPage:IsShown() == true then return listed(Ledger.Live(Ledger.Char())) end
end

function FA.LedgerTabRows()
  local w, ch = win(), Ledger.Char()
  local sum, live = Ledger.LiveSum(ch), Ledger.Live(ch)
  local cols, secs = Tab.Cols(), Tab.Secs()
  local rows, n = {}, 0
  for _, key in ipairs(secs) do
    if not TSEC[key].list then
      n = n + 1
      local fig = TSEC[key][2](sum, live, ch)
      rows[#rows + 1] = { kind = "stat", left = TSEC[key][1], right = fig.right, sub = fig.sub, color = fig.color, at = (n - 1) % 4 + 1, of = 4 }
    end
  end
  rows[#rows + 1] = { kind = "head", left = "Your auctions right now" }
  local function redraw() FA.RefreshLedger() end
  local words = {}
  for _, q in ipairs(TQUICK) do words[#words + 1] = { q[2], w.tquick == q[1], function() Tab.Quick(q[1]); redraw() end } end
  words[#words + 1] = { "Columns", tabState.open == "cols", function() tabState.open = tabState.open ~= "cols" and "cols" or nil; redraw() end, right = true }
  words[#words + 1] = { "Sections", tabState.open == "secs", function() tabState.open = tabState.open ~= "secs" and "secs" or nil; redraw() end, right = true }
  rows[#rows + 1] = { kind = "words", words = words, tools = true }
  for _, rec in ipairs(live) do TREND[rec] = Ledger.Trend(rec.id, 7) end
  if #live == 0 then
    rows[#rows + 1] = { kind = "note", left = "Nothing up for sale on " .. short(ch) .. "." }
  else
    local widths, shares = { 0.30 }, 0
    for _, key in ipairs(cols) do shares = shares + (key == "trend" and 1.5 or 1) end
    for i, key in ipairs(cols) do widths[i + 1] = 0.70 * (key == "trend" and 1.5 or 1) / math.max(1, shares) end
    local function heading(key, title)
      local sorted = w.tsort == key
      return { title, sorted and C.gold or nil, function() Tab.Sort(key); redraw() end, sorted = sorted and (w.tdesc and "desc" or "asc") or nil }
    end
    local header = { kind = "cells", header = true, cols = widths, cells = { heading("item", "Item") } }
    for _, key in ipairs(cols) do header.cells[#header.cells + 1] = heading(key, TCOL[key][1]) end
    rows[#rows + 1] = header
    local keep = listed(live)
    if #keep == 0 then rows[#rows + 1] = { kind = "note", left = "None of your auctions fit this filter." } end
    local chosen
    for _, rec in ipairs(live) do if rec.a == tabState.pick then chosen = rec end end
    if not chosen then tabState.pick = nil end
    for _, rec in ipairs(keep) do
      local row = { kind = "cells", cols = widths, icon = itemIcon(rec.id), cells = { { rec.name .. (Ledger.Left(rec) > 1 and (" x" .. Ledger.Left(rec)) or ""), rec == chosen and C.gold or nil } },
        click = function() tabState.pick = tabState.pick ~= rec.a and rec.a or nil; redraw() end }
      for _, key in ipairs(cols) do row.cells[#row.cells + 1] = TCOL[key][3](rec) end
      rows[#rows + 1] = row
    end
    if chosen then   -- about the auction clicked: its price over the week, how the item has sold, what is worth knowing
      local trend, it = TREND[chosen], nil
      for _, x in ipairs(Ledger.Items(30, ch)) do if x.name == chosen.name then it = x end end
      rows[#rows + 1] = { kind = "head", left = "About " .. chosen.name }
      rows[#rows + 1] = { kind = trend and "chart" or "line", left = "Lowest price, last 7 days", spark = trend, color = trendColor(trend),
        right = trend and (trendWords(trend) .. ", from " .. Ledger.Money(trend.from) .. " to " .. Ledger.Money(trend.to)) or "Not seen on two days yet" }
      rows[#rows + 1] = { kind = "line", left = "From your ledger, last 30 days",
        right = it and it.rate and (Ledger.InTen(it.rate) .. (it.avg and (", usually at " .. Ledger.Money(it.avg)) or "")) or "None ended yet" }
      rows[#rows + 1] = { kind = "line", left = "Worth knowing", right = it and it.say or "-", color = it and it.say and C.tx or C.mut }
      rows[#rows + 1] = { kind = "words", words = { { "Open in the Ledger window", false, function()
        local saved = win()
        saved.tab, saved.sub = "auctions", "items"
        if not (window and window:IsShown()) then FA.ToggleLedger() else FA.RefreshLedger() end
      end } } }
    end
  end
  if has(secs, "movers") then   -- the items up whose price moved most over the week
    rows[#rows + 1] = { kind = "head", left = TSEC.movers[1] }
    local moved, had = {}, {}
    for _, rec in ipairs(live) do
      if TREND[rec] and TREND[rec].pct ~= 0 and not had[rec.id] then had[rec.id] = true; moved[#moved + 1] = rec end
    end
    table.sort(moved, function(x, y) return math.abs(TREND[x].pct) > math.abs(TREND[y].pct) end)
    if #moved == 0 then rows[#rows + 1] = { kind = "note", left = "No price of yours has moved." } end
    for i = 1, math.min(#moved, 6) do
      local rec = moved[i]
      rows[#rows + 1] = { kind = "line", icon = itemIcon(rec.id), left = rec.name, right = trendWords(TREND[rec]) .. ", from " .. Ledger.Money(TREND[rec].from) .. " to " .. Ledger.Money(TREND[rec].to), color = trendColor(TREND[rec]) }
    end
  end
  return rows
end

-- the auction house window's size, from the game's layout: the page is the window less its title; the rows start 36
-- down and stop PAD short. Used until the game has laid the page out, and for an auction house another addon resized,
-- the page's own view is measured instead.
local AH_W, AH_H = 800, 538
local TAB_VIEW_W, TAB_VIEW_H = AH_W - 6 - PAD * 2, AH_H - 25 - 36 - PAD
local function tabView()
  local view = ahPage and ahPage.view
  local ok, w, h = pcall(function() return view:GetWidth(), view:GetHeight() end)
  w = ok and type(w) == "number" and w > 1 and w or TAB_VIEW_W
  h = ok and type(h) == "number" and h > 1 and h or TAB_VIEW_H
  return w, h
end
local function refreshTab()
  if not ahPage or ahPage:IsShown() == false then return end
  if not FA.PartOn("ledger") then ahPage:Hide(); return end
  local rows = FA.LedgerTabRows()
  local width, viewH = tabView()
  local placed, total = layout(rows, width)
  ahPage.content:SetSize(width, math.max(1, total))
  tabScroll = math.max(0, math.min(tabScroll, total - viewH))
  ahPage.content:ClearAllPoints()
  ahPage.content:SetPoint("TOPLEFT", 0, tabScroll)
  ahPage.scroll, ahPage.total = tabScroll, total
  for i, r in ipairs(rows) do
    local f = ahPage.rows[i]
    if not f then f = makeRow(ahPage.content); ahPage.rows[i] = f end
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", placed[i].x, -placed[i].y)
    f:SetSize(placed[i].w, placed[i].h)
    drawRow(f, r, placed[i].w)
    f.click = r.click
    f:EnableMouse(r.click ~= nil)
    f:Show()
  end
  for i = #rows + 1, #ahPage.rows do ahPage.rows[i]:Hide() end
  ahPage.shownRows = rows
  -- the list that is open, under the words that open it
  local toolsY = 0
  for i, r in ipairs(rows) do if r.tools then toolsY = placed[i].y end end
  for key, list in pairs(ahPage.lists) do
    list:SetShown(tabState.open == key)
    list:ClearAllPoints()
    list:SetPoint("TOPRIGHT", ahPage, "TOPRIGHT", -PAD, -(36 + toolsY - tabScroll + 26))
    for _, b in ipairs(list.words) do b:Light(list.isOn(b.key) ~= nil) end
  end
end

function FA.RefreshLedger()
  refreshWindow()
  refreshTab()
end

local gameTabs, otherTabs
local function showTab(on)
  if not ahPage then return end
  ahPage:SetShown(on)
  if on then
    if FA.ShowSellTab then FA.ShowSellTab(false) end   -- one page of the addon's at a time
    for _, tab in ipairs(gameTabs()) do if PanelTemplates_DeselectTab then pcall(PanelTemplates_DeselectTab, tab) end end
    for _, tab in ipairs(otherTabs()) do if PanelTemplates_DeselectTab then pcall(PanelTemplates_DeselectTab, tab) end end
    if PanelTemplates_SelectTab then pcall(PanelTemplates_SelectTab, ahTab) end
    refreshTab()
  else
    if PanelTemplates_DeselectTab then pcall(PanelTemplates_DeselectTab, ahTab) end
    if PanelTemplates_UpdateTabs then pcall(PanelTemplates_UpdateTabs, AuctionHouseFrame) end   -- the game's own selection, as it was
  end
end
FA.ShowLedgerTab = showTab

--[[ Made once the auction house's window exists (it loads when first opened). An error making it costs the tab and
     nothing else. ]]
--[[ Other addons' tabs: most are made by the library LibAHTab, which lines its tabs up after the game's last. Ours goes
     after the last of those (or after the game's last when there are none), and is put there again whenever the auction
     house opens, since those tabs are made as it opens. ]]
function otherTabs()
  local lib = type(LibStub) == "table" and LibStub.GetLibrary and select(2, pcall(LibStub.GetLibrary, LibStub, "LibAHTab-1-0", true))
  local state = type(lib) == "table" and lib.internalState
  return type(state) == "table" and type(state.Tabs) == "table" and state.Tabs or {}
end
function gameTabs() return type(AuctionHouseFrame.Tabs) == "table" and AuctionHouseFrame.Tabs or {} end
--[[ With other addons' tabs the row can run past the auction house's right edge, or the screen's: a tab that does
     starts a row of its own, under the game's first tab. ]]
local function wrapTab(tab)
  local ok, right, edge, s, u, screen = pcall(function()
    return tab:GetRight(), AuctionHouseFrame:GetRight(), tab:GetEffectiveScale(), UIParent:GetEffectiveScale(), UIParent:GetRight()
  end)
  local first = gameTabs()[1]
  if not ok or type(right) ~= "number" or type(first) ~= "table" then return end
  local past = type(edge) == "number" and right > edge + 2
  if not past and type(s) == "number" and type(u) == "number" and u > 0 and type(screen) == "number" then past = right * s / u > screen end
  if past then
    tab:ClearAllPoints()
    tab:SetPoint("TOPLEFT", first, "BOTTOMLEFT", 0, 2)
  end
end
local function placeTab()
  if not ahTab then return end
  local others, game = otherTabs(), gameTabs()
  local after = others[#others] or (type(AuctionHouseFrame.AuctionsTab) == "table" and AuctionHouseFrame.AuctionsTab) or game[#game]
  local gap = (WOW_PROJECT_ID ~= nil and (WOW_PROJECT_ID == WOW_PROJECT_MAINLINE or WOW_PROJECT_ID == WOW_PROJECT_CAMELOT)) and 3 or -14   -- the library's own spacing
  ahTab:ClearAllPoints()
  if after then ahTab:SetPoint("TOPLEFT", after, "TOPRIGHT", gap, 0) else ahTab:SetPoint("BOTTOMLEFT", AuctionHouseFrame, "BOTTOMLEFT", 300, -28) end
  wrapTab(ahTab)
end
FA.PlaceLedgerTab = placeTab

--[[ What the Ledger tab is drawn with, for the addon's other tab in the auction house (SellUI.lua): the colours, the
     words that are controls, the rows and their layout, and the other tabs there are. ]]
FA.TabKit = { GRID = GRID, MARK_W = MARK_W, dress = dress, BUTTON_PAD = BUTTON_PAD, C = C, PAD = PAD, paint = paint, text = text, textW = textW, word = word, makeRow = makeRow, drawRow = drawRow,
  layout = layout, gameTabs = function() return gameTabs() end, otherTabs = function() return otherTabs() end,
  ledgerTab = function() return ahTab end, wrapTab = wrapTab, viewW = TAB_VIEW_W, viewH = TAB_VIEW_H }

function FA.TabKit.ground(page, lay)   -- lay(texture, x, y, w, h): what its pieces are drawn with, when not the page's plain colour; no w and h: the wide ones
  lay = lay or function(t) paint(t, C.bg) end
  -- The page's ground, less a round hole for the auctioneer's portrait, which hangs down over the window's top left.
  -- Measured in the game: the ring's centre is 21 right of the page's corner and 1 above it, and its outer edge 31
  -- from the centre. Beside and under the ring, the ground is laid in rows a pixel high, each stopping at that circle.
  local CX, CY, R = 21, 1, 31
  local NOTCH_W, NOTCH_H = math.ceil(CX + R), math.ceil(R - CY)
  -- The ground is a frame of its own under the page's: the page is drawn at the player's Size, the ground never, so the
  -- hole stays round the portrait.
  local own = page
  page = CreateFrame("Frame", nil, own)
  page:SetAllPoints(own)
  if page.SetFrameLevel and own.GetFrameLevel then pcall(function() page:SetFrameLevel(own:GetFrameLevel()) end) end
  own.back = page
  local band = page:CreateTexture(nil, "BACKGROUND")
  band:SetPoint("TOPLEFT", NOTCH_W, 0); band:SetPoint("TOPRIGHT"); band:SetHeight(NOTCH_H); lay(band, NOTCH_W, 0)
  local bg = page:CreateTexture(nil, "BACKGROUND")
  bg:SetPoint("TOPLEFT", 0, -NOTCH_H); bg:SetPoint("BOTTOMRIGHT"); lay(bg, 0, NOTCH_H)
  own.band, own.ground, own.rim, own.hole = band, bg, {}, { CX, CY, R }
  local function fill(x1, x2, y, h)   -- ground from x1 to x2, h rows from y down
    if x2 - x1 < 1 then return end
    local t = page:CreateTexture(nil, "BACKGROUND")
    t:SetPoint("TOPLEFT", x1, -y); t:SetSize(x2 - x1, h); lay(t, x1, y, x2 - x1, h)
    own.rim[#own.rim + 1] = { x1, x2, y, h }
  end
  local runL, runR, runY, runH
  for y = 0, NOTCH_H - 1 do
    local dy = (-(y + 0.5)) - CY   -- the row's middle, from the circle's centre
    local left, right = 0, 0       -- the ground on either side of the circle in this row
    if math.abs(dy) < R then
      local dx = math.sqrt(R * R - dy * dy)
      left, right = math.max(0, math.floor(CX - dx + 0.5)), math.min(NOTCH_W, math.ceil(CX + dx - 0.5))
    else left, right = NOTCH_W, NOTCH_W end
    if runY and runL == left and runR == right then runH = runH + 1
    else
      if runY then fill(0, runL, runY, runH); fill(runR, NOTCH_W, runY, runH) end
      runL, runR, runY, runH = left, right, y, 1
    end
  end
  if runY then fill(0, runL, runY, runH); fill(runR, NOTCH_W, runY, runH) end
end

--[[ A page drawn at the player's Size: the page and all on it scaled, inside the same part of the auction house window
     (its edges are given in its own, scaled, measure), with its ground left at the window's own scale. ]]
function FA.TabKit.size(page)
  if not (page and page.SetScale) then return end
  local s = FA.Size() / 100
  page:SetScale(s)
  if page.back and page.back.SetScale then page.back:SetScale(1 / s) end
  page:ClearAllPoints()
  page:SetPoint("TOPLEFT", 3 / s, -22 / s)
  page:SetPoint("BOTTOMRIGHT", -3 / s, 3 / s)
end
--[[ The Size was changed: the Ledger window and both pages are drawn anew at it. ]]
function FA.ApplySize()
  if window and window.SetScale then
    window:SetScale(FA.Size() / 100)
    local w = win()
    local width, height = onScreen(w.w, w.h)
    window:SetSize(width, height)
  end
  FA.TabKit.size(ahPage)
  FA.TabKit.size(_G.ForeverArmourySellTabPage)
  tabScroll = 0
  if FA.RefreshLedger then FA.RefreshLedger() end
  if FA.RefreshSell then FA.RefreshSell() end
end

local ahFailed
function FA.HookAuctionHouse()
  if FA.LEDGER == false then return end   -- not released: a packaged copy has no Ledger tab
  if ahTab or ahFailed or not AuctionHouseFrame then return end
  ahFailed = true   -- till it is made: a second try after half a tab would make its frames and hooks twice
  local ok = pcall(function()
    -- The tab's template adds each tab to its parent's list of tabs. Ours has a parent of its own, so the game's list
    -- stays the game's.
    local root = CreateFrame("Frame", nil, AuctionHouseFrame)
    root:SetSize(10, 10)
    root:SetPoint("BOTTOMLEFT")
    local tab
    for _, template in ipairs({ "AuctionHouseFrameDisplayModeTabTemplate", "AuctionHouseFrameTabTemplate", "PanelTabButtonTemplate" }) do
      local made, button = pcall(CreateFrame, "Button", "ForeverArmouryLedgerTab", root, template)
      if made and button then tab = button; break end
    end
    tab:SetText("Ledger")
    if PanelTemplates_TabResize then pcall(PanelTemplates_TabResize, tab, 20, nil, 70) end
    if PanelTemplates_DeselectTab then pcall(PanelTemplates_DeselectTab, tab) end

    local page = CreateFrame("Frame", "ForeverArmouryLedgerTabPage", AuctionHouseFrame)
    page:SetPoint("TOPLEFT", 3, -22)
    page:SetPoint("BOTTOMRIGHT", -3, 3)
    -- over everything of the auction house's: its sell page's buttons are at levels 300 and 350, its favourite stars in HIGH
    if page.SetFrameStrata then page:SetFrameStrata("HIGH") end
    page:SetFrameLevel(600)
    page:HookScript("OnShow", layer)
    page:HookScript("OnHide", layer)
    page:EnableMouse(true)   -- clicks stop here, not on the game's buttons underneath
    page:EnableMouseWheel(true)   -- and the wheel: the rows that don't fit are scrolled to
    page:SetScript("OnMouseWheel", function(_, delta)
      if type(delta) ~= "number" then return end
      tabScroll = math.max(0, tabScroll - delta * 44)
      if tabState.open or type(page.total) ~= "number" then tabState.open = nil; refreshTab(); return end   -- an open list goes with the rows
      tabScroll = math.max(0, math.min(tabScroll, page.total - select(2, tabView())))   -- else the drawn rows are only moved
      page.content:ClearAllPoints()
      page.content:SetPoint("TOPLEFT", 0, tabScroll)
      page.scroll = tabScroll
    end)
    FA.TabKit.ground(page)
    FA.TabKit.size(page)
    local open = word(page, "Open the Ledger window", function() if not (window and window:IsShown()) then FA.ToggleLedger() end end)
    open:SetPoint("TOPRIGHT", -PAD, -8)
    page.view = CreateFrame("Frame", nil, page)   -- what shows of the rows: the rest is cut off, not drawn over the window's edge
    page.view:SetPoint("TOPLEFT", PAD, -36)
    page.view:SetPoint("BOTTOMRIGHT", -PAD, PAD)
    if page.view.SetClipsChildren then page.view:SetClipsChildren(true) end
    page.view:SetScript("OnSizeChanged", function() refreshTab() end)   -- laid out, or the auction house resized
    page.content = CreateFrame("Frame", nil, page.view)
    page.content:SetPoint("TOPLEFT", 0, 0)
    page.rows = {}
    -- the two lists: the table's columns and the tab's sections, a word each, lit while it is shown
    local function listOf(keys, title, isOn, set)
      local list = CreateFrame("Frame", nil, page)
      list:SetFrameLevel(650)
      list:EnableMouse(true)
      list:SetSize(180, #keys * 20 + 40)
      local lbg = list:CreateTexture(nil, "BACKGROUND")
      lbg:SetAllPoints(); paint(lbg, C.deep)
      for _, e in ipairs({ { "TOPLEFT", "TOPRIGHT", 0, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, 1 }, { "TOPLEFT", "BOTTOMLEFT", 1, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", 1, 0 } }) do
        local t = list:CreateTexture(nil, "BORDER")
        paint(t, C.rule); t:SetPoint(e[1]); t:SetPoint(e[2])
        FA.Hair(t, e[3] > 0 and "w" or "h")
      end
      list.words, list.isOn = {}, isOn
      for i, key in ipairs(keys) do
        local b = word(list, title(key), function() set(key, not isOn(key)); FA.RefreshLedger() end)
        b.key = key
        b:SetPoint("TOPLEFT", 12, -8 - (i - 1) * 20)
        list.words[i] = b
      end
      list.reset = word(list, "Reset", function() Tab.Reset(); FA.RefreshLedger() end)
      list.reset:SetPoint("BOTTOMLEFT", 12, 6)
      list:Hide()
      return list
    end
    page.lists = { cols = listOf(Tab.COLS, Tab.ColTitle, Tab.ColShown, Tab.SetCol), secs = listOf(Tab.SECS, Tab.SecTitle, Tab.SecShown, Tab.SetSec) }
    page:Hide()

    tab:SetScript("OnClick", function()
      if not FA.PartOn("ledger") then FA.Print("The Ledger part is off. /fa ledger on turns it on."); return end
      showTab(true)
    end)
    if hooksecurefunc then hooksecurefunc(AuctionHouseFrame, "SetDisplayMode", function() if page:IsShown() then showTab(false) end end) end
    AuctionHouseFrame:HookScript("OnHide", function() if page:IsShown() then showTab(false) end end)
    -- as the auction house opens, and once more when the addons that make their tabs as it opens have made them
    AuctionHouseFrame:HookScript("OnShow", function() placeTab(); if C_Timer and C_Timer.After then C_Timer.After(0, placeTab) end end)
    ahTab, ahPage = tab, page
    placeTab()
    if C_Timer and C_Timer.After then C_Timer.After(0, placeTab) end
  end)
  return ok and ahTab ~= nil
end
