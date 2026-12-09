--[[ The Ledger window (FA.ToggleLedger, /fa ledger): Overview, Gold and Trades, drawn from what Ledger.lua wrote down.

     Its own window on the screen: dragged by its top bar, resized by its bottom right corner, faded with the slider in
     the bar. Its controls are plain words with a gold line under the one that is on; nothing is boxed. A page is a list
     of rows (FA.LedgerRows builds it, so the tests can read it) laid out top to bottom, side by side where rows say so,
     and scrolled with the wheel. ForeverArmouryDB.ledger.win keeps the tab, the stretch of days, the size and the fade. ]]

local _, FA = ...
local Ledger = FA.Ledger

local C = {
  bg = { 0.078, 0.071, 0.063 }, deep = { 0.063, 0.055, 0.047 }, tx = { 0.894, 0.867, 0.816 }, hi = { 0.965, 0.941, 0.890 },
  mut = { 0.588, 0.553, 0.494 }, rule = { 0.169, 0.149, 0.129 }, gold = { 0.851, 0.698, 0.373 }, good = { 0.549, 0.749, 0.478 },
  bad = { 0.824, 0.439, 0.373 }, track = { 0.149, 0.133, 0.114 },
}
local TABS = { { "home", "Overview" }, { "gold", "Gold" }, { "trades", "Trades" } }
local PERIODS = { { 7, "7 days" }, { 30, "30 days" }, { 90, "90 days" }, { 0, "All time" } }
local SPAN = { [7] = "the last 7 days", [30] = "the last 30 days", [90] = "the last 90 days", [0] = "all time" }
local MIN_W, MIN_H, PAD, BAR_H = 560, 360, 18, 40
local DEFAULT = { tab = "home", days = 30, w = 760, h = 520, alpha = 1 }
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

local ROW_H = { stat = 70, head = 30, line = 22, note = 24 }
local function rowHeight(r) return ROW_H[r.kind] + ((r.kind == "line" and r.sub) and 12 or 0) + ((r.kind == "line" and r.bar) and 7 or 0) end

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
  return f
end

local function drawRow(f, r, width)
  for _, part in ipairs({ f.icon, f.left, f.right, f.sub, f.big, f.rule, f.track, f.fill }) do part:Hide(); part:ClearAllPoints() end
  local c = r.color or C.tx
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

function FA.RefreshLedger()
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
  local rows = FA.LedgerRows(w.tab, state.ch)
  local width, height = w.w - PAD * 2, w.h - BAR_H - PAD * 2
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
