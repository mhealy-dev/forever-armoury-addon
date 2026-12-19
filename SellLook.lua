--[[ What the Post tab is drawn with (FA.SellLook): the auction house's own pieces. Its stone and its inset, tabs along the
     top as its Auctions and Bids are, column headings, striped rows with the gold one lit, red buttons, drop-downs,
     boxes to type in and the thin scroll bar. Every picture is the game's, asked for by name, so it is whatever skin
     the game wears; one the game lacks is left out. The page itself is SellUI.lua's. ]]

local _, FA = ...
local L = {}
FA.SellLook = L

L.GOLD, L.WHITE, L.GREY, L.DIM = { 1, 0.82, 0 }, { 1, 1, 1 }, { 0.71, 0.71, 0.71 }, { 0.5, 0.5, 0.5 }
L.GOOD, L.BAD = { 0.125, 1, 0.125 }, { 1, 0.31, 0.25 }
L.ROW, L.NUM = 20, "Number14FontWhite"   -- the auction house's own row height and letters

local function art(tex, name) pcall(tex.SetAtlas, tex, name) return tex end
local function ink(fs, c) fs:SetTextColor(c[1], c[2], c[3]) end
L.art, L.ink = art, ink
local function piece(parent, layer, name, sub)
  local t = parent:CreateTexture(nil, layer, nil, sub)
  if name then art(t, name) end
  return t
end
--[[ Words on one line whatever their length: too long for the room, the game ends them in dots. ]]
function L.Words(parent, font, c)
  local fs = parent:CreateFontString(nil, "OVERLAY", font or "GameFontHighlightSmall")
  if fs.SetWordWrap then fs:SetWordWrap(false) end
  if fs.SetMaxLines then fs:SetMaxLines(1) end
  fs:SetJustifyH("LEFT")
  ink(fs, c or L.WHITE)
  return fs
end
function L.Width(fs, words, per)
  local ok, w = pcall(fs.GetStringWidth, fs)
  return ok and type(w) == "number" and w > 0 and math.ceil(w) or #(words or "") * (per or 6)
end

--[[ ---- the ground ---- ]]
--[[ The auction house's stone, for K.ground to lay: a piece at x, y from the page's corner, its picture carried on from
     the pieces beside it. With no size it is a wide piece, tiled. ]]
local ROCK = "Interface\\FrameGeneral\\UI-Background-Rock"
function L.Stone(tex, x, y, w, h)
  tex:SetTexture(ROCK, "REPEAT", "REPEAT")
  if w then tex:SetTexCoord(x / 256, (x + w) / 256, y / 256, (y + h) / 256)
  else
    if tex.SetHorizTile then tex:SetHorizTile(true) end
    if tex.SetVertTile then tex:SetVertTile(true) end
  end
end
function L.Inset(parent)
  local ok, f = pcall(CreateFrame, "Frame", nil, parent, "InsetFrameTemplate")
  if not ok or not f then f = CreateFrame("Frame", nil, parent) end
  f.dark = piece(f, "BACKGROUND", "auctionhouse-background-index", 1)
  return f
end

--[[ ---- money ---- ]]
local COINS = { { "g", "auctionhouse-icon-coin-gold" }, { "s", "auctionhouse-icon-coin-silver" }, { "c", "auctionhouse-icon-coin-copper" } }
--[[ A sum in words ("2g 5s 1c") with the coins' pictures for its letters. ]]
function L.Coins(words)
  for _, coin in ipairs(COINS) do words = words:gsub("(%d)" .. coin[1] .. "%f[%s%z,]", "%1|A:" .. coin[2] .. ":11:11|a") end
  return words
end
--[[ A sum set against its right edge, each coin under the coin above it. ]]
function L.Purse(parent)
  local m = { parts = {} }
  for i, coin in ipairs(COINS) do
    local fs = L.Words(parent, L.NUM)
    fs:SetJustifyH("RIGHT")
    local t = piece(parent, "ARTWORK", coin[2])
    t:SetSize(11, 11)
    m.parts[i] = { fs = fs, coin = t }
  end
  function m.Hide() for _, p in ipairs(m.parts) do p.fs:Hide(); p.coin:Hide() end end
  function m.Set(_, copper, right, alpha)   -- right: how far in from the parent's left the sum ends
    copper = math.floor(copper + 0.5)
    local n = { math.floor(copper / 10000), math.floor(copper / 100) % 100, copper % 100 }
    for i, p in ipairs(m.parts) do
      local on = i == 3 or copper >= (i == 1 and 10000 or 100)
      p.fs:SetShown(on); p.coin:SetShown(on)
      if on then
        local x = right - (3 - i) * 30
        p.coin:ClearAllPoints(); p.coin:SetPoint("LEFT", parent, "LEFT", x - 11, 0)
        p.fs:ClearAllPoints(); p.fs:SetPoint("RIGHT", parent, "LEFT", x - 12, 0)
        p.fs:SetText(tostring(n[i]))
        p.fs:SetAlpha(alpha or 1); p.coin:SetAlpha(alpha or 1)
      end
    end
  end
  return m
end

--[[ ---- controls ---- ]]
local FACE = { up = "Interface\\Buttons\\UI-Panel-Button-Up", down = "Interface\\Buttons\\UI-Panel-Button-Down", off = "Interface\\Buttons\\UI-Panel-Button-Disabled" }
--[[ A red button, cut as the game cuts its own. One that does nothing is drawn so and still hears its click, so a key
     on it can say why (b:Light(false)). ]]
function L.Button(parent, name)
  local b = CreateFrame("Button", name, parent)
  b.face = {}
  for i, c in ipairs({ { 0, 0.09375 }, { 0.09375, 0.53125 }, { 0.53125, 0.625 } }) do
    b.face[i] = piece(b, "BACKGROUND")
    b.face[i].cut = c
  end
  b.face[1]:SetPoint("TOPLEFT"); b.face[1]:SetPoint("BOTTOMLEFT"); b.face[1]:SetWidth(12)
  b.face[3]:SetPoint("TOPRIGHT"); b.face[3]:SetPoint("BOTTOMRIGHT"); b.face[3]:SetWidth(12)
  b.face[2]:SetPoint("TOPLEFT", b.face[1], "TOPRIGHT"); b.face[2]:SetPoint("BOTTOMRIGHT", b.face[3], "BOTTOMLEFT")
  b.label = L.Words(b, "GameFontNormalSmall", L.GOLD)
  b.label:SetPoint("CENTER")
  b.look = { on = true }
  local function draw()
    local s = b.look
    for _, t in ipairs(b.face) do
      t:SetTexture(not s.on and FACE.off or s.down and FACE.down or FACE.up)
      t:SetTexCoord(t.cut[1], t.cut[2], 0, 0.6875)
    end
    ink(b.label, not s.on and L.DIM or s.over and L.WHITE or L.GOLD)
    b.label:ClearAllPoints()
    b.label:SetPoint("CENTER", (s.on and s.down) and 1 or 0, (s.on and s.down) and -1 or 0)
  end
  function b.Light(self, on) self.look.on = on == true; draw() end
  function b.Say(self, words, on, least)   -- its words, whether it does anything, and no narrower than this
    self.label:SetText(words)
    self.w = math.max(least or 0, L.Width(self.label, words) + 26)
    self:SetSize(self.w, 22)
    self:Light(on)
  end
  b:SetScript("OnEnter", function() b.look.over = true; draw() end)
  b:SetScript("OnLeave", function() b.look.over, b.look.down = false, false; draw() end)
  b:SetScript("OnMouseDown", function() b.look.down = true; draw() end)
  b:SetScript("OnMouseUp", function() b.look.down = false; draw() end)
  b:SetScript("OnHide", function() b.look.over, b.look.down = false, false end)
  draw()
  return b
end

--[[ A drop-down: the choice in force, and the list of them at a click. ]]
function L.Drop(parent)
  local b = CreateFrame("Button", nil, parent)
  b.back = piece(b, "BACKGROUND", "common-dropdown-textholder")
  b.back:SetPoint("TOPLEFT", -8, 7); b.back:SetPoint("BOTTOMRIGHT", 8, -9)
  b.arrow = piece(b, "ARTWORK", "common-dropdown-a-button")
  b.arrow:SetSize(27, 27); b.arrow:SetPoint("RIGHT", 1, -3)
  b.label = L.Words(b, "GameFontHighlightSmall")
  b.label:SetPoint("LEFT", 8, 0); b.label:SetPoint("RIGHT", -24, 0)
  function b.Say(self, words, _, width)
    self.label:SetText(words)
    self.w = width or 190
    self:SetSize(self.w, 25)
  end
  b:SetScript("OnEnter", function() art(b.arrow, "common-dropdown-a-button-hover"); ink(b.label, L.GOLD) end)
  b:SetScript("OnLeave", function() art(b.arrow, "common-dropdown-a-button"); ink(b.label, L.WHITE) end)
  return b
end

--[[ A box to tick. ]]
function L.Tick(parent)
  local b = CreateFrame("Button", nil, parent)
  b.box = piece(b, "ARTWORK", "common-dropdown-ticksquare")
  b.box:SetSize(12, 12); b.box:SetPoint("LEFT", 1, 0)
  b.mark = piece(b, "OVERLAY", "common-dropdown-icon-checkmark-yellow")
  b.mark:SetSize(15, 14); b.mark:SetPoint("CENTER", b.box, "CENTER", 2, 1)
  b.label = L.Words(b, L.NUM)
  b.label:SetPoint("LEFT", 18, 0)
  function b.Say(self, words, on)
    self.label:SetText(words)
    self.mark:SetShown(on == true)
    self.w = L.Width(self.label, words, 7) + 24
    self:SetSize(self.w, 20)
  end
  b:SetScript("OnEnter", function() ink(b.label, L.GOLD) end)
  b:SetScript("OnLeave", function() ink(b.label, L.WHITE) end)
  return b
end

--[[ A box to type in. What is typed is kept when it is left (e.commit), and dropped by Escape. ]]
function L.Edit(parent, width)
  local e = CreateFrame("EditBox", nil, parent)
  e:SetAutoFocus(false)
  e:SetFontObject("GameFontHighlight")
  e:SetMaxLetters(24)
  e:SetSize(width, 20)
  if e.SetTextInsets then e:SetTextInsets(7, 5, 0, 0) end
  local a, b, c = piece(e, "BACKGROUND", "common-search-border-left"), piece(e, "BACKGROUND", "common-search-border-middle"), piece(e, "BACKGROUND", "common-search-border-right")
  a:SetSize(8, 20); a:SetPoint("LEFT")
  c:SetSize(8, 20); c:SetPoint("RIGHT")
  b:SetHeight(20); b:SetPoint("LEFT", a, "RIGHT"); b:SetPoint("RIGHT", c, "LEFT")
  e.hint = L.Words(e, "GameFontDisableSmall", L.DIM)
  e.hint:SetPoint("LEFT", 8, 0); e.hint:Hide()
  e:SetScript("OnEscapePressed", function(self) self.dropped = true; self:ClearFocus() end)
  e:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
  e:SetScript("OnEditFocusLost", function(self)
    local dropped = self.dropped
    self.dropped = nil
    if self.commit and not dropped then self.commit(self:GetText()) elseif FA.RefreshSell then FA.RefreshSell() end
  end)
  return e
end

--[[ A tab along the page's top, as the game's Auctions and Bids are. ]]
function L.Tab(parent)
  local ok, b = pcall(CreateFrame, "Button", nil, parent, "PanelTopTabButtonTemplate")
  if not ok or not b then b = CreateFrame("Button", nil, parent) end
  function b.Say(self, words, on)
    if rawget(self, "said") ~= words then
      self.said = words
      self:SetText(words)
      if PanelTemplates_TabResize then pcall(PanelTemplates_TabResize, self, 0, nil, 66) else self:SetSize(66, 32) end
    end
    if rawget(self, "lit") ~= on then
      self.lit = on
      local turn = on and PanelTemplates_SelectTab or PanelTemplates_DeselectTab
      if turn then pcall(turn, self) end
    end
  end
  return b
end

--[[ A column's heading, with the game's arrow when the list was put in order by it. ]]
function L.Head(parent)
  local ok, b = pcall(CreateFrame, "Button", nil, parent, "ColumnDisplayButtonShortTemplate")
  if not ok or not b then b = CreateFrame("Button", nil, parent) end
  b:SetHeight(19)
  b.arrow = piece(b, "OVERLAY", "auctionhouse-ui-sortarrow")
  b.arrow:SetSize(9, 8)
  b.arrow:Hide()
  function b.Say(self, words, click, sorted)   -- click: what a click does, or nil; sorted: "asc", "desc" or nil
    self:SetText(words)
    self:EnableMouse(click ~= nil)
    self:SetScript("OnClick", click)
    self.arrow:SetShown(sorted ~= nil)
    if not sorted then return end
    local fs = self.GetFontString and self:GetFontString()
    self.arrow:ClearAllPoints()
    if type(fs) == "table" then self.arrow:SetPoint("LEFT", fs, "RIGHT", 3, 0) else self.arrow:SetPoint("LEFT", 12 + #words * 6, 0) end
    self.arrow:SetTexCoord(0, 1, sorted == "asc" and 1 or 0, sorted == "asc" and 0 or 1)   -- as the game turns its own
  end
  return b
end

--[[ The thin scroll bar at the list's right: a click on an end moves the list, and its thumb is dragged. ]]
function L.Scroll(parent, moved)   -- moved(to): the list is to show from there
  local s = CreateFrame("Frame", nil, parent)
  s:SetWidth(17)
  local function arrow(name, where, by)
    local b = CreateFrame("Button", nil, s)
    b:SetSize(17, 11); b:SetPoint(where)
    local t = piece(b, "ARTWORK", name)
    t:SetAllPoints()
    b:SetScript("OnClick", function() moved((s.at or 0) + by * L.ROW * 3) end)
  end
  arrow("minimal-scrollbar-arrow-top", "TOP", -1)
  arrow("minimal-scrollbar-arrow-bottom", "BOTTOM", 1)
  local track = CreateFrame("Frame", nil, s)
  track:SetWidth(8); track:SetPoint("TOP", 0, -15); track:SetPoint("BOTTOM", 0, 15)
  local a, b, c = piece(track, "BACKGROUND", "minimal-scrollbar-track-top"), piece(track, "BACKGROUND", "!minimal-scrollbar-track-middle"), piece(track, "BACKGROUND", "minimal-scrollbar-track-bottom")
  a:SetSize(8, 8); a:SetPoint("TOP"); c:SetSize(8, 8); c:SetPoint("BOTTOM")
  b:SetPoint("TOPLEFT", a, "BOTTOMLEFT"); b:SetPoint("BOTTOMRIGHT", c, "TOPRIGHT")
  local thumb = CreateFrame("Frame", nil, track)
  thumb:SetWidth(8); thumb:EnableMouse(true)
  if thumb.SetHitRectInsets then thumb:SetHitRectInsets(-4, -4, -4, -4) end
  local x, y, z = piece(thumb, "ARTWORK", "minimal-scrollbar-small-thumb-top"), piece(thumb, "ARTWORK", "minimal-scrollbar-small-thumb-middle"), piece(thumb, "ARTWORK", "minimal-scrollbar-small-thumb-bottom")
  x:SetSize(8, 8); x:SetPoint("TOP"); z:SetSize(8, 8); z:SetPoint("BOTTOM")
  y:SetPoint("TOPLEFT", x, "BOTTOMLEFT"); y:SetPoint("BOTTOMRIGHT", z, "TOPRIGHT")
  local from, start
  local function cursor()
    local _, cy = GetCursorPosition()
    return cy / track:GetEffectiveScale()
  end
  thumb:SetScript("OnMouseDown", function()
    from, start = cursor(), s.at or 0
    thumb:SetScript("OnUpdate", function()
      if IsMouseButtonDown and not IsMouseButtonDown("LeftButton") then thumb:SetScript("OnUpdate", nil); return end
      if (s.free or 0) > 0 then moved(start + (from - cursor()) * s.most / s.free) end
    end)
  end)
  thumb:SetScript("OnMouseUp", function() thumb:SetScript("OnUpdate", nil) end)
  thumb:SetScript("OnHide", function() thumb:SetScript("OnUpdate", nil) end)
  s.thumb = thumb
  function s.Set(_, at, total, shown)
    local room = math.max(1, shown - 30)
    s.at, s.most = at, math.max(0, total - shown)
    thumb:SetShown(s.most > 0)
    if s.most <= 0 then return end
    local h = math.max(23, room * shown / total)
    s.free = math.max(0, room - h)
    thumb:SetHeight(h)
    thumb:ClearAllPoints(); thumb:SetPoint("TOP", 0, -s.free * at / s.most)
  end
  return s
end

--[[ A list that drops from a control: its ground, and (L.Choice) a line for each choice with its radio button. ]]
function L.Menu(parent)
  local menu = CreateFrame("Frame", nil, parent)
  if menu.SetClampedToScreen then menu:SetClampedToScreen(true) end
  menu:EnableMouse(true)
  local dark = menu:CreateTexture(nil, "BACKGROUND", nil, -1)
  dark:SetPoint("TOPLEFT", 1, -3); dark:SetPoint("BOTTOMRIGHT", -1, 5)
  dark:SetColorTexture(0.05, 0.045, 0.04, 0.95)
  local back = piece(menu, "BACKGROUND", "common-dropdown-bg")
  back:SetPoint("TOPLEFT", -10, 3); back:SetPoint("BOTTOMRIGHT", 10, -3)
  menu.words = {}
  menu:Hide()
  return menu
end
function L.Choice(menu)
  local b = CreateFrame("Button", nil, menu)
  b.dot = piece(b, "ARTWORK", "common-dropdown-tickradial"); b.dot:SetSize(16, 16); b.dot:SetPoint("LEFT", 0, 0)
  b.on = piece(b, "OVERLAY", "common-dropdown-icon-radialtick-yellow"); b.on:SetSize(16, 16); b.on:SetPoint("LEFT", 0, 0)
  b.label = L.Words(b, "GameFontHighlightSmall")
  b.label:SetPoint("LEFT", 18, 0)
  function b.Say(self, words, on)
    self.label:SetText(words); self.on:SetShown(on == true)
    self.w = L.Width(self.label, words) + 24
  end
  b:SetScript("OnEnter", function() ink(b.label, L.GOLD) end)
  b:SetScript("OnLeave", function() ink(b.label, L.WHITE) end)
  return b
end

--[[ ---- a row of the list ---- ]]
L.COLS = { 108, 108, 84, 178 }   -- the columns after the item, which takes the rest
L.COLS_UP = { 108, 108, 108 }    -- the Undercut page's: one fewer
L.HEIGHT = { cells = L.ROW, head = 22, opt = 26, line = 26, note = 22 }
function L.Columns(width, n, own)   -- each column's left edge and width, of a list with n columns (the Sell page's five by default), or with its own widths
  local cols, out, x = own or (n == #L.COLS_UP + 1 and L.COLS_UP or L.COLS), {}, width
  for i = #cols, 1, -1 do x = x - cols[i]; out[i + 1] = { x, cols[i] } end
  out[1] = { 0, math.max(40, x) }
  return out
end

--[[ One row, made once and drawn as whatever it is next. Its ground, the gold of the row being posted or cancelled
     (f.now) and the blue of the one under the pointer (f.glow) are the auction house's own. ]]
function L.Row(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.stripe = piece(f, "BACKGROUND", "auctionhouse-rowstripe-1"); f.stripe:SetAllPoints()
  f.now = f:CreateTexture(nil, "BACKGROUND", nil, 1); f.now:SetAllPoints(); f.now:SetColorTexture(0.42, 0.33, 0.10, 1)
  f.shine = piece(f, "BORDER", "auctionhouse-ui-row-select"); f.shine:SetAllPoints()
  if f.shine.SetBlendMode then f.shine:SetBlendMode("ADD") end
  f.edges = {}
  for i, at in ipairs({ "TOP", "BOTTOM" }) do
    local t = f:CreateTexture(nil, "BORDER", nil, 1)
    t:SetPoint(at .. "LEFT"); t:SetPoint(at .. "RIGHT"); t:SetColorTexture(0.80, 0.62, 0.20, 1); FA.Hair(t, "h")
    f.edges[i] = t
  end
  f.glow = piece(f, "BORDER", "auctionhouse-ui-row-highlight", 2); f.glow:SetAllPoints()
  if f.glow.SetBlendMode then f.glow:SetBlendMode("ADD") end
  f.icon = f:CreateTexture(nil, "ARTWORK"); f.icon:SetSize(14, 14); f.icon:SetPoint("LEFT", 9, 0)
  f.ring = piece(f, "OVERLAY", "auctionhouse-itemicon-small-border"); f.ring:SetSize(16, 16); f.ring:SetPoint("CENTER", f.icon, "CENTER")
  f.cells, f.money = {}, {}
  for i = 1, #L.COLS + 1 do f.cells[i] = L.Words(f, L.NUM) end
  f.left, f.right = L.Words(f, "GameFontNormalSmall", L.GOLD), L.Words(f, "GameFontHighlightSmall", L.GREY)
  f.right:SetJustifyH("RIGHT")
  f:SetScript("OnMouseUp", function(self, button, inside) if self.click and inside ~= false then self.click(button) end end)   -- let go off the row: no click
  f:SetScript("OnEnter", function(self)
    if rawget(self, "lit") then self.glow:Show() end
    -- said in full under the pointer: what the line had no room for, and why a row stands as it does
    local tip, cut = rawget(self, "full"), false
    for _, c in ipairs(self.cells) do if c:IsShown() and c.IsTruncated and c:IsTruncated() == true then cut = true end end
    if tip and (cut or self.say or tip[3]) and GameTooltip then
      GameTooltip:SetOwner(self, "ANCHOR_BOTTOMRIGHT", -L.COLS[4], 0)
      GameTooltip:SetText(tip[1], 1, 1, 1)
      for i = 2, 6 do if tip[i] then GameTooltip:AddLine(tip[i], 0.71, 0.71, 0.71, true) end end
      GameTooltip:Show()
    end
  end)
  f:SetScript("OnLeave", function(self) self.glow:Hide(); if rawget(self, "full") and GameTooltip then GameTooltip:Hide() end end)
  f.glow:Hide()
  return f
end

local function put(fs, x, w, words, c, alpha, right)
  fs:ClearAllPoints(); fs:SetPoint("LEFT", x, 0); fs:SetWidth(math.max(1, w))
  fs:SetJustifyH(right and "RIGHT" or "LEFT")
  fs:SetText(words); ink(fs, c); fs:SetAlpha(alpha or 1); fs:Show()
end
--[[ r: { kind = "cells", cells = { { words, color, money = copper, word = true for one said in words though not last, num = true for a last one that is a number }, ... }, cols = its own columns' widths, icon, dim, now, odd, full = { name, why, its
     list } in whole, tip = true to say it though nothing is cut } and the plainer kinds: head { left, right }, opt { left }, line { icon, left, right }, note { left }. ]]
function L.Draw(f, r, width)
  for _, c in ipairs(f.cells) do c:Hide() end
  for _, m in pairs(f.money) do m.Hide() end
  f.left:Hide(); f.right:Hide()
  local now = r.now == true
  f.stripe:SetShown(r.odd == true); f.now:SetShown(now); f.shine:SetShown(now)
  for _, t in ipairs(f.edges) do t:SetShown(now) end
  local icon = r.icon ~= nil
  f.icon:SetShown(icon and r.icon ~= false); f.ring:SetShown(icon)
  if r.icon then f.icon:SetTexture(r.icon) end
  f.full, f.say = r.full, r.tip == true
  local start = icon and 28 or 8
  if r.kind == "cells" then
    local at, alpha = L.Columns(width, #r.cells, r.cols), (r.dim and not now) and 0.6 or 1
    f.icon:SetAlpha(alpha)
    for i, cell in ipairs(r.cells) do
      local x, w = at[i][1], at[i][2]
      if cell.money then
        if not f.money[i] then f.money[i] = L.Purse(f) end
        f.money[i]:Set(cell.money, x + w - 8, alpha)
      elseif i == 1 then put(f.cells[1], start, w - start - 6, cell[1], cell[2] or L.WHITE, alpha)
      elseif cell.word or (i == #r.cells and not cell.num) then put(f.cells[i], x + 8, w - 12, cell[1], now and L.WHITE or cell[2] or L.GREY, 1)   -- white on the gold: red and green are lost on it
      else put(f.cells[i], x, w - 8, cell[1], cell[2] or L.GREY, alpha, true) end
    end
    return
  end
  f.icon:SetAlpha(1)
  if r.kind == "line" or r.kind == "note" then put(f.cells[1], start, width - start - (r.kind == "line" and 290 or 8), r.left, r.kind == "note" and L.GREY or L.WHITE)
  else put(f.left, 8, r.kind == "opt" and 180 or width - 120, r.left, L.GOLD) end
  if r.right and r.right ~= "" then
    f.right:ClearAllPoints(); f.right:SetPoint("RIGHT", r.kind == "line" and -114 or -8, 0); f.right:SetText(r.right); f.right:Show()
  end
end
