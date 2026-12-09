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
local COLS = { 0.27, 0.15, 0.11, 0.13, 0.10, 0.11, 0.13 }
local HEADINGS = { "Item", "What happened", "Auctions", "Price trend", "Undercut", "Deposits", "Earned" }
local PERIODS = { { 7, "7 days" }, { 30, "30 days" }, { 90, "90 days" }, { 0, "All time" } }
local SPAN = { [7] = "the last 7 days", [30] = "the last 30 days", [90] = "the last 90 days", [0] = "all time" }
local MIN_W, MIN_H, PAD, BAR_H = 560, 360, 18, 40
local DEFAULT = { tab = "home", sub = "summary", rm = "gout", rg = "kind", days = 30, w = 760, h = 520, alpha = 1 }
local window, state, scroll = nil, nil, 0

local function win()
  local db = FA.db.ledger or Ledger.Init()
  if type(db.win) ~= "table" then db.win = {} end
  for key, value in pairs(DEFAULT) do if type(db.win[key]) ~= type(value) then db.win[key] = value end end
  return db.win
end
local function days() local d = win().days; return d > 0 and d or nil end
local function short(ch) return (ch or ""):match("^[^-]+") or "" end
local function when(t) return date and date("%d %b, %H:%M", t) or "" end
local function signed(amt) return (amt < 0 and "-" or "+") .. Ledger.Money(amt) end

--[[ The rows of a page. A row is { kind = "stat" | "head" | "line" | "note", left, right, sub, color, bar (0 to 1), icon,
     at = column, of = columns }: rows that share "of" stand side by side, each column filling downward. ]]
local function sideRows(rows, title, list, total, column)
  rows[#rows + 1] = { kind = "head", left = title, at = column, of = 2 }
  if #list == 0 then rows[#rows + 1] = { kind = "note", left = "Nothing in " .. SPAN[win().days] .. ".", at = column, of = 2 } end
  for _, r in ipairs(list) do
    rows[#rows + 1] = { kind = "line", left = r.name, right = Ledger.Money(r.amt), bar = total > 0 and r.amt / total or 0, at = column, of = 2 }
  end
end

local PAGE = {}
function PAGE.home(rows, ch)
  local d = days()
  local sum, onHand, chars = Ledger.Totals(d, ch), Ledger.OnHand()
  local span = SPAN[win().days]
  rows[#rows + 1] = { kind = "stat", left = "Net gold", right = signed(sum.net), color = sum.net < 0 and C.bad or C.good, sub = Ledger.Compare(d, ch) or span, at = 1, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Gold on hand", right = Ledger.Money(onHand), sub = #chars == 1 and "1 character" or (#chars .. " characters"), at = 2, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Gold in", right = Ledger.Money(sum.earned), sub = span, at = 3, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Gold out", right = Ledger.Money(sum.spent), sub = span, at = 4, of = 4 }
  sideRows(rows, "Where gold came from", Ledger.Rows(sum, "inn"), sum.earned, 1)
  sideRows(rows, "Where it went", Ledger.Rows(sum, "out"), sum.spent, 2)
  rows[#rows + 1] = { kind = "head", left = "Gold by character" }
  local top = chars[1] and chars[1].amt or 0
  for _, r in ipairs(chars) do rows[#rows + 1] = { kind = "line", left = short(r.ch), right = Ledger.Money(r.amt), bar = top > 0 and r.amt / top or 0, gold = true } end
end
function PAGE.gold(rows, ch)
  local log = Ledger.Log(days(), ch)
  rows[#rows + 1] = { kind = "head", left = "Every change of gold, newest first" }
  if #log == 0 then rows[#rows + 1] = { kind = "note", left = "Nothing in " .. SPAN[win().days] .. "." } end
  for i = 1, math.min(#log, 400) do
    local e = log[i]
    rows[#rows + 1] = { kind = "line", left = Ledger.Words(e), sub = when(e.t) .. "  " .. short(e.ch), right = signed(e.amt), color = e.amt < 0 and C.bad or C.good }
  end
end
function PAGE.trades(rows, ch)
  local trades = Ledger.Trades(days(), ch)
  if #trades == 0 then rows[#rows + 1] = { kind = "note", left = "No trades in " .. SPAN[win().days] .. "." } end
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
  local d, span = days(), SPAN[win().days]
  local sum, items = Ledger.AuctionSum(d, ch), Ledger.Items(d, ch)
  local ended = sum.sold + sum.expired + sum.cancelled
  rows[#rows + 1] = { kind = "stat", left = "Earned from auctions", right = Ledger.Money(sum.earned), sub = span, at = 1, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Auctions sold", right = Ledger.InTen(sum.rate) or "None ended", sub = sum.sold .. " of " .. ended .. " ended", at = 2, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Deposits paid", right = Ledger.Money(sum.dep), sub = sum.live == 1 and "1 auction up now" or (sum.live .. " auctions up now"), at = 3, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Time undercut", right = sum.uc and (sum.uc .. "%") or "No checks", color = sum.uc and sum.uc >= 50 and C.bad or nil,
    sub = sum.checks == 1 and "from 1 check at the auction house" or ("from " .. sum.checks .. " checks at the auction house"), at = 4, of = 4 }
  rows[#rows + 1] = { kind = "head", left = "Your items" }
  if #items == 0 then rows[#rows + 1] = { kind = "note", left = "No auctions in " .. span .. "." }; return end
  local header = { kind = "cells", header = true, cells = {} }
  for i, title in ipairs(HEADINGS) do header.cells[i] = { title } end
  rows[#rows + 1] = header
  for _, it in ipairs(items) do
    local trend = Ledger.Trend(it.id, d)
    rows[#rows + 1] = { kind = "cells", icon = itemIcon(it.id), bar = it.rate and it.rate / 100 or nil, cells = {
      { it.name }, { Ledger.InTen(it.rate) or "Still up" }, { it.sold .. " of " .. it.posted }, { trendWords(trend), trendColor(trend) },
      { it.uc and (it.uc .. "%") or "-", it.uc and it.uc >= 50 and C.bad or nil }, { Ledger.Money(it.dep) }, { it.earned > 0 and Ledger.Money(it.earned) or "-", C.hi } } }
  end
end
local ENDED = { sold = "Sold", expired = "Expired", cancelled = "Cancelled" }
function AUCTIONS.sales(rows, ch)
  local sales = Ledger.Sales(days(), ch)
  rows[#rows + 1] = { kind = "head", left = "Every auction that ended, newest first" }
  if #sales == 0 then rows[#rows + 1] = { kind = "note", left = "No auctions ended in " .. SPAN[win().days] .. "." } end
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
  if #items == 0 then rows[#rows + 1] = { kind = "note", left = "No auctions in " .. SPAN[win().days] .. "." } end
  for _, it in ipairs(items) do
    local trend = Ledger.Trend(it.id, d)
    rows[#rows + 1] = { kind = "head", left = it.name, right = Ledger.InTen(it.rate) or "Still up", color = it.rate and (it.rate >= 75 and C.good or (it.rate < 45 and C.bad or C.gold)) or C.mut }
    rows[#rows + 1] = { kind = "line", icon = itemIcon(it.id), left = "Sold " .. it.sold .. " of " .. it.posted .. (it.avg and (", for about " .. Ledger.Money(it.avg)) or ""),
      sub = it.expired .. " expired  " .. it.cancelled .. " cancelled  " .. it.live .. " up now  " .. Ledger.Money(it.dep) .. " in deposits",
      right = it.earned > 0 and Ledger.Money(it.earned) or "-", color = C.hi, bar = it.rate and it.rate / 100 or nil }
    rows[#rows + 1] = { kind = "line", left = "Price trend", right = trend and (trendWords(trend) .. ", from " .. Ledger.Money(trend.from) .. " to " .. Ledger.Money(trend.to)) or "Not seen on two days yet", color = trendColor(trend) }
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
  rows[#rows + 1] = { kind = "head", left = (known and known.name or Ledger.ReportName(w.rm, w.rg)) .. ", " .. SPAN[w.days], right = report.text, color = C.hi }
  if #report.rows == 0 then rows[#rows + 1] = { kind = "note", left = "Nothing in " .. SPAN[w.days] .. "." } end
  for _, r in ipairs(report.rows) do
    rows[#rows + 1] = { kind = "line", left = r.name, right = r.text, color = r.value < 0 and C.bad or C.hi, gold = true,
      bar = w.rm == "pct" and r.value / 100 or (report.top > 0 and math.abs(r.value) / report.top or 0) }
  end
end

function PAGE.auctions(rows, ch) AUCTIONS[AUCTIONS[win().sub] and win().sub or "summary"](rows, ch) end

function FA.LedgerRows(tab, ch)
  local rows = {}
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
local function word(parent, label, onClick)
  local b = CreateFrame("Button", nil, parent)
  b.label = text(b, "GameFontHighlightSmall", C.mut)
  b.label:SetPoint("LEFT")
  b.label:SetText(label)
  b.line = b:CreateTexture(nil, "ARTWORK")
  paint(b.line, C.gold)
  b.line:SetPoint("BOTTOMLEFT", 0, 0)
  b.line:SetPoint("BOTTOMRIGHT", 0, 0)
  b.line:SetHeight(1)
  b:SetSize(#label * 6.4 + 4, 20)
  b:SetScript("OnClick", onClick)
  function b.Light(self, on)
    self.line:SetShown(on)
    local c = on and C.hi or C.mut
    self.label:SetTextColor(c[1], c[2], c[3])
  end
  b:Light(false)
  return b
end

local ROW_H = { stat = 70, head = 30, line = 22, note = 24, cells = 24 }
local function rowHeight(r) return ROW_H[r.kind] + ((r.kind == "line" and r.sub) and 12 or 0) + ((r.kind ~= "stat" and r.bar) and 7 or 0) end

local function makeRow(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.icon = f:CreateTexture(nil, "ARTWORK")
  f.icon:SetSize(16, 16)
  f.left, f.right, f.sub = text(f, "GameFontHighlight", C.tx), text(f, "GameFontHighlight", C.tx), text(f, "GameFontHighlightSmall", C.mut)
  f.big = text(f, "GameFontHighlightLarge", C.hi)
  f.right:SetJustifyH("RIGHT")
  f.rule, f.track, f.fill = f:CreateTexture(nil, "BACKGROUND"), f:CreateTexture(nil, "BACKGROUND"), f:CreateTexture(nil, "ARTWORK")
  paint(f.rule, C.rule); paint(f.track, C.track)
  f.rule:SetHeight(1); f.track:SetHeight(3); f.fill:SetHeight(3)
  f.cells = {}
  f:SetScript("OnMouseUp", function(self) if self.click then self.click() end end)   -- a row that does something when clicked
  for i = 1, #COLS do f.cells[i] = text(f, "GameFontHighlightSmall", C.tx) end
  return f
end

local function drawRow(f, r, width)
  for _, part in ipairs({ f.icon, f.left, f.right, f.sub, f.big, f.rule, f.track, f.fill }) do part:Hide(); part:ClearAllPoints() end
  for _, cell in ipairs(f.cells) do cell:Hide(); cell:ClearAllPoints() end
  local c = r.color or C.tx
  if r.kind == "cells" then   -- a row of the table: the item at the left, the other columns each against its right edge
    local x = 0
    for i, cell in ipairs(r.cells) do
      local fs, w = f.cells[i], (r.cols or COLS)[i] * width
      local tone = r.header and C.mut or cell[2] or (i == 1 and C.tx or C.mut)
      local inset = (i == 1 and r.icon ~= nil) and 22 or 0
      fs:SetJustifyH(i == 1 and "LEFT" or "RIGHT")
      fs:SetPoint("TOPLEFT", x + inset, -5)
      fs:SetWidth(w - inset - (i == 1 and 8 or 0))
      fs:SetText(r.header and cell[1]:upper() or cell[1])
      fs:SetTextColor(tone[1], tone[2], tone[3])
      fs:Show()
      x = x + w
    end
    if r.icon then f.icon:SetPoint("TOPLEFT", 0, -3); f.icon:SetTexture(r.icon); f.icon:Show() end
    if r.header then f.rule:SetPoint("BOTTOMLEFT", 0, 1); f.rule:SetPoint("BOTTOMRIGHT", 0, 1); f.rule:Show() end
    if r.bar then
      f.track:SetPoint("BOTTOMLEFT", 0, 3); f.track:SetPoint("BOTTOMRIGHT", 0, 3); f.track:Show()
      paint(f.fill, C.good); f.fill:SetPoint("BOTTOMLEFT", 0, 3); f.fill:SetWidth(math.max(1, width * math.min(1, r.bar))); f.fill:Show()
    end
    return
  end
  if r.kind == "stat" then
    f.left:SetPoint("TOPLEFT", 0, -8); f.left:SetText(r.left:upper()); f.left:SetTextColor(C.mut[1], C.mut[2], C.mut[3]); f.left:Show()
    c = r.color or C.hi
    f.big:SetPoint("TOPLEFT", 0, -26); f.big:SetText(r.right); f.big:SetTextColor(c[1], c[2], c[3]); f.big:Show()
    f.sub:SetPoint("TOPLEFT", 0, -48); f.sub:SetWidth(width - 8); f.sub:SetText(r.sub or ""); f.sub:Show()
  elseif r.kind == "head" then
    f.left:SetPoint("BOTTOMLEFT", 0, 7); f.left:SetText(r.left:upper()); f.left:SetTextColor(C.mut[1], C.mut[2], C.mut[3]); f.left:Show()
    if r.right then f.right:SetPoint("BOTTOMRIGHT", 0, 7); f.right:SetText(r.right); f.right:SetTextColor(c[1], c[2], c[3]); f.right:Show() end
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

--[[ The rows put on the page: a band of rows that share "of" stands in columns, and the next full row starts under the tallest. ]]
local GUTTER = 24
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
  window.who.label:SetText(state.ch and short(state.ch) or "All characters")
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
    window.rep.save.label:SetText(Ledger.SavedReport(w.rm, w.rg) and "Remove" or "Save")
  end
  for _, b in pairs(window.rep) do b:SetShown(reports) end
  local top = BAR_H + PAD + ((subs or reports) and SUB_H or 0)
  window.view:ClearAllPoints()
  window.view:SetPoint("TOPLEFT", PAD, -top)
  window.view:SetPoint("BOTTOMRIGHT", -PAD, PAD)
  local rows = FA.LedgerRows(w.tab, state.ch)
  local width, height = w.w - PAD * 2, w.h - top - PAD
  local placed, total = layout(rows, width)
  scroll = math.max(0, math.min(scroll, total - height))
  window.content:ClearAllPoints()
  window.content:SetPoint("TOPLEFT", 0, scroll)
  window.content:SetSize(width, math.max(1, total))
  for i, r in ipairs(rows) do
    local f = window.rows[i]
    if not f then f = makeRow(window.content); window.rows[i] = f end
    local p = placed[i]
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", p.x, -p.y)
    f:SetSize(p.w, p.h)
    drawRow(f, r, p.w)
    f.click = r.click
    f:EnableMouse(r.click ~= nil)
    f:Show()
  end
  for i = #rows + 1, #window.rows do window.rows[i]:Hide() end
  window.shownRows = rows
end

local function build()
  local w = win()
  local f = CreateFrame("Frame", "ForeverArmouryLedger", UIParent)
  f:SetSize(w.w, w.h)
  f:SetPoint("CENTER")
  f:SetFrameStrata("MEDIUM")
  f:SetAlpha(w.alpha)
  f:EnableMouse(true)
  f:SetMovable(true)
  f:SetResizable(true)
  f:SetClampedToScreen(true)
  if f.SetResizeBounds then pcall(f.SetResizeBounds, f, MIN_W, MIN_H) end
  local bg = f:CreateTexture(nil, "BACKGROUND")
  bg:SetAllPoints(); paint(bg, C.bg)
  local edge = { { "TOPLEFT", "TOPRIGHT", 0, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, 1 }, { "TOPLEFT", "BOTTOMLEFT", 1, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", 1, 0 } }
  for _, e in ipairs(edge) do
    local t = f:CreateTexture(nil, "BORDER")
    paint(t, C.rule); t:SetPoint(e[1]); t:SetPoint(e[2])
    if e[3] > 0 then t:SetWidth(1) else t:SetHeight(1) end
  end

  -- the top bar: dragged to move the window; the name, the tabs, then the character, the stretch of days, the fade and the close
  local bar = CreateFrame("Frame", nil, f)
  bar:SetPoint("TOPLEFT"); bar:SetPoint("TOPRIGHT"); bar:SetHeight(BAR_H)
  bar:EnableMouse(true)
  bar:RegisterForDrag("LeftButton")
  bar:SetScript("OnDragStart", function() f:StartMoving() end)
  bar:SetScript("OnDragStop", function() f:StopMovingOrSizing() end)
  local under = bar:CreateTexture(nil, "BORDER")
  paint(under, C.rule); under:SetPoint("BOTTOMLEFT"); under:SetPoint("BOTTOMRIGHT"); under:SetHeight(1)
  local name = text(bar, "GameFontNormal", C.hi)
  name:SetPoint("LEFT", PAD, 0); name:SetText("Ledger")
  f.tabs, f.periods = {}, {}
  local x = PAD + 64
  for _, t in ipairs(TABS) do
    local b = word(bar, t[2], function() win().tab = t[1]; scroll = 0; FA.RefreshLedger() end)
    b.key = t[1]
    b:SetPoint("LEFT", x, 0)
    x = x + #t[2] * 6.4 + 22
    f.tabs[#f.tabs + 1] = b
  end
  local close = word(bar, "Close", function() f:Hide() end)
  close:SetPoint("RIGHT", -PAD + 4, 0)
  x = -PAD - 44
  local fade = CreateFrame("Slider", nil, bar)
  fade:SetOrientation("HORIZONTAL")
  fade:SetSize(64, 12)
  fade:SetPoint("RIGHT", x, 0)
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
  x = x - 64 - 16
  for i = #PERIODS, 1, -1 do
    local p = PERIODS[i]
    local b = word(bar, p[2], function() win().days = p[1]; scroll = 0; FA.RefreshLedger() end)
    b.key = p[1]
    x = x - #p[2] * 6.4 - 4
    b:SetPoint("LEFT", bar, "RIGHT", x, 0)
    x = x - 12
    f.periods[#f.periods + 1] = b
  end
  -- the character whose gold is shown: a click goes to the next, and round to all of them
  f.who = word(bar, "All characters", function()
    local chars = select(2, Ledger.OnHand())
    local nextOne = chars[1] and chars[1].ch
    for i, r in ipairs(chars) do if r.ch == state.ch then nextOne = chars[i + 1] and chars[i + 1].ch end end
    if not state.ch then nextOne = chars[1] and chars[1].ch end
    state.ch = nextOne
    scroll = 0
    FA.RefreshLedger()
  end)
  f.who:SetSize(96, 20)
  f.who:SetPoint("LEFT", bar, "RIGHT", x - 96, 0)

  -- the page: clipped to the window, scrolled with the wheel
  local view = CreateFrame("Frame", nil, f)
  view:SetPoint("TOPLEFT", PAD, -BAR_H - PAD)
  view:SetPoint("BOTTOMRIGHT", -PAD, PAD)
  if view.SetClipsChildren then view:SetClipsChildren(true) end
  view:EnableMouseWheel(true)
  view:SetScript("OnMouseWheel", function(_, delta)
    if type(delta) ~= "number" then return end
    scroll = math.max(0, scroll - delta * 44)
    FA.RefreshLedger()
  end)
  f.content = CreateFrame("Frame", nil, view)
  f.view = view
  -- the Reports tab's words under the bar: what is measured, what it is added up by, and Save or Remove
  local function nextOf(list, key)
    for i, k in ipairs(list) do if k == key then return list[i % #list + 1] end end
    return list[1]
  end
  f.rep = {}
  f.rep.measure = word(f, "Show: Share of auctions sold", function()
    local keys = {}
    for i, m in ipairs(Ledger.MEASURES) do keys[i] = m.key end
    win().rm = nextOf(keys, win().rm); scroll = 0; FA.RefreshLedger()
  end)
  f.rep.measure:SetPoint("TOPLEFT", PAD, -BAR_H - 8)
  f.rep.group = word(f, "By: day of the week", function() win().rg = nextOf(Ledger.GroupsFor(win().rm), win().rg); scroll = 0; FA.RefreshLedger() end)
  f.rep.group:SetPoint("TOPLEFT", PAD + 200, -BAR_H - 8)
  f.rep.save = word(f, "Remove", function()
    local w = win()
    if Ledger.SavedReport(w.rm, w.rg) then Ledger.RemoveReport(w.rm, w.rg) else Ledger.SaveReport(w.rm, w.rg) end
    FA.RefreshLedger()
  end)
  f.rep.save:SetPoint("TOPLEFT", PAD + 350, -BAR_H - 8)
  -- the Auctions tab's own pages, as words under the bar
  f.subs = {}
  local sx = PAD
  for _, t in ipairs(SUBS) do
    local b = word(f, t[2], function() win().sub = t[1]; scroll = 0; FA.RefreshLedger() end)
    b.key = t[1]
    b:SetPoint("TOPLEFT", sx, -BAR_H - 8)
    sx = sx + #t[2] * 6.4 + 22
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

function FA.ToggleLedger()
  if not window then state = {}; window = build() end
  if window:IsShown() then window:Hide() else window:Show(); FA.RefreshLedger() end
end

--[[ ---- the Ledger tab in the auction house ----
     A tab after the game's own (Buy, Sell, Auctions) that lays one page over the window: the character's auctions as they
     stand right now. The game's frames under it are left as they are, and its own tabs are only made to look unselected,
     so nothing of the game's is changed that its buying and posting read. A click on one of the game's tabs, or the
     window closing, puts the page away. ]]
local TAB_COLS = { 0.30, 0.13, 0.14, 0.13, 0.17, 0.13 }
local TAB_HEADINGS = { "Item", "Your price", "Lowest other", "Trend, 7 days", "Standing", "Time left" }
local ahTab, ahPage

function FA.LedgerTabRows()
  local ch = Ledger.Char()
  local sum, live = Ledger.LiveSum(ch), Ledger.Live(ch)
  local rows = {}
  local function count(n) return n == 1 and "1 auction" or (n .. " auctions") end
  rows[#rows + 1] = { kind = "stat", left = "Up for sale now", right = count(sum.up), sub = "asking " .. Ledger.Money(sum.asking) .. " in all", at = 1, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Undercut right now", right = sum.under .. " of " .. sum.up, color = sum.under > 0 and C.bad or nil,
    sub = sum.checked == sum.up and "all checked" or (sum.checked .. " checked so far"), at = 2, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Sold, not yet collected", right = count(sum.waiting), sub = Ledger.Money(sum.owed) .. " before the auction house's cut", at = 3, of = 4 }
  rows[#rows + 1] = { kind = "stat", left = "Ending soon", right = count(sum.soon), sub = "within 2 hours", at = 4, of = 4 }
  rows[#rows + 1] = { kind = "head", left = "Your auctions right now" }
  if #live == 0 then rows[#rows + 1] = { kind = "note", left = "Nothing up for sale on " .. short(ch) .. "." }; return rows end
  local header = { kind = "cells", header = true, cols = TAB_COLS, cells = {} }
  for i, title in ipairs(TAB_HEADINGS) do header.cells[i] = { title } end
  rows[#rows + 1] = header
  for _, rec in ipairs(live) do
    local standing, by = Ledger.Standing(rec)
    local trend = Ledger.Trend(rec.id, 7)
    rows[#rows + 1] = { kind = "cells", cols = TAB_COLS, icon = itemIcon(rec.id), cells = {
      { rec.name .. ((rec.qty or 1) > 1 and (" x" .. rec.qty) or "") }, { Ledger.Money(rec.price), C.hi },
      { rec.low and Ledger.Money(rec.low) or "-" }, { trendWords(trend), trendColor(trend) },
      { standing == "undercut" and ("Undercut by " .. Ledger.Money(by)) or (standing and "Cheapest" or "Not checked yet"), standing == "undercut" and C.bad or (standing and C.good or C.mut) },
      { Ledger.TimeLeft(rec), rec.ends and rec.ends - time() <= 7200 and C.gold or nil } } }
  end
  return rows
end

local AH_W, AH_H = 800, 538   -- the auction house window's size, from the game's layout
local function refreshTab()
  if not ahPage or ahPage:IsShown() == false then return end
  if not FA.PartOn("ledger") then ahPage:Hide(); return end
  local rows = FA.LedgerTabRows()
  local width = AH_W - 6 - PAD * 2
  local placed, total = layout(rows, width)
  ahPage.content:SetSize(width, math.max(1, total))
  for i, r in ipairs(rows) do
    local f = ahPage.rows[i]
    if not f then f = makeRow(ahPage.content); ahPage.rows[i] = f end
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", placed[i].x, -placed[i].y)
    f:SetSize(placed[i].w, placed[i].h)
    drawRow(f, r, placed[i].w)
    f:Show()
  end
  for i = #rows + 1, #ahPage.rows do ahPage.rows[i]:Hide() end
  ahPage.shownRows = rows
end

function FA.RefreshLedger()
  refreshWindow()
  refreshTab()
end

local function showTab(on)
  if not ahPage then return end
  ahPage:SetShown(on)
  if on then
    for _, tab in ipairs(AuctionHouseFrame.Tabs or {}) do if PanelTemplates_DeselectTab then pcall(PanelTemplates_DeselectTab, tab) end end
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
function FA.HookAuctionHouse()
  if ahTab or not AuctionHouseFrame then return end
  local ok = pcall(function()
    local made, tab = pcall(CreateFrame, "Button", "ForeverArmouryLedgerTab", AuctionHouseFrame, "AuctionHouseFrameTabTemplate")
    if not made then tab = CreateFrame("Button", "ForeverArmouryLedgerTab", AuctionHouseFrame, "PanelTabButtonTemplate") end
    tab:SetText("Ledger")
    local after = AuctionHouseFrame.AuctionsTab or (AuctionHouseFrame.Tabs and AuctionHouseFrame.Tabs[#AuctionHouseFrame.Tabs])
    if after then tab:SetPoint("LEFT", after, "RIGHT", -15, 0) else tab:SetPoint("BOTTOMLEFT", 300, -28) end
    if PanelTemplates_TabResize then pcall(PanelTemplates_TabResize, tab, 20, nil, 70) end
    if PanelTemplates_DeselectTab then pcall(PanelTemplates_DeselectTab, tab) end

    local page = CreateFrame("Frame", "ForeverArmouryLedgerTabPage", AuctionHouseFrame)
    page:SetPoint("TOPLEFT", 3, -22)
    page:SetPoint("BOTTOMRIGHT", -3, 3)
    page:SetFrameLevel(100)
    page:EnableMouse(true)   -- clicks stop here, not on the game's buttons underneath
    local bg = page:CreateTexture(nil, "BACKGROUND")
    bg:SetAllPoints(); paint(bg, C.bg)
    local open = word(page, "Open the Ledger window", function() if not (window and window:IsShown()) then FA.ToggleLedger() end end)
    open:SetPoint("TOPRIGHT", -PAD, -8)
    page.content = CreateFrame("Frame", nil, page)
    page.content:SetPoint("TOPLEFT", PAD, -36)
    page.rows = {}
    page:Hide()

    tab:SetScript("OnClick", function()
      if not FA.PartOn("ledger") then FA.Print("The Ledger part is off. /fa ledger on turns it on."); return end
      showTab(true)
    end)
    if hooksecurefunc then hooksecurefunc(AuctionHouseFrame, "SetDisplayMode", function() if page:IsShown() then showTab(false) end end) end
    AuctionHouseFrame:HookScript("OnHide", function() if page:IsShown() then showTab(false) end end)
    ahTab, ahPage = tab, page
  end)
  return ok and ahTab ~= nil
end
