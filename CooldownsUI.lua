--[[ Forever Armoury: the Cooldowns window. One line a cooldown, for every character of the account: its icon and name,
     whose it is in the class's colour, and Ready or the time left; the ready ones first, then the soonest. Drag it
     anywhere; the wheel scrolls a long list; right-click a line to hide it. /fa cooldowns, or the minimap icon. ]]
local _, FA = ...
local C = FA.Cooldowns

local NAME = "ForeverArmouryCooldowns"
local WIDE, ROW, HEAD, PAD, MOST = 330, 24, 34, 8, 14
local QUESTION = "Interface\\Icons\\INV_Misc_QuestionMark"
local window, first = nil, 0

local function text(f, size, heavy, right)
  if FA.Waterline and FA.Waterline.Label then
    local fs = FA.Waterline.Label(f, size, heavy, right and "RIGHT" or nil)
    fs:SetShadowColor(0, 0, 0, 0.8)
    return fs
  end
  local fs = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  fs:SetJustifyH(right and "RIGHT" or "LEFT")
  if fs.SetWordWrap then fs:SetWordWrap(false) end
  return fs
end

local function classColour(class)
  local c = class and RAID_CLASS_COLORS and RAID_CLASS_COLORS[class]
  if c then return c.r, c.g, c.b end
  return 0.85, 0.82, 0.76
end

local function icon(row)
  local ok, tex
  if row.kind == "spell" then ok, tex = pcall(C_Spell and C_Spell.GetSpellTexture or GetSpellTexture or function() end, row.id)
  else ok, tex = pcall(C_Item and C_Item.GetItemIconByID or GetItemIcon or function() end, row.id) end
  return ok and tex or QUESTION
end

local function tip(self)
  local r = self.row
  if not r then return end
  self.hl:Show()
  GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
  GameTooltip:AddLine(r.name, 1, 0.82, 0)
  local cr, cg, cb = classColour(r.class)
  GameTooltip:AddLine(C.ShortName(r.char), cr, cg, cb)
  if r.left == 0 then GameTooltip:AddLine("Ready", 0.4, 0.9, 0.4)
  else GameTooltip:AddLine("Ready in " .. C.Span(r.left) .. ", " .. date("%a %d %b %H:%M", time() + r.left), 1, 1, 1) end
  if r.secs then GameTooltip:AddLine("Cooldown: " .. C.Span(r.secs), 0.75, 0.72, 0.66) end
  if r.n > 1 then GameTooltip:AddLine(r.n .. " recipes share it", 0.75, 0.72, 0.66) end
  GameTooltip:AddLine("Right-click to hide this line", 0.55, 0.52, 0.48)
  GameTooltip:Show()
end

local function line(i)
  local r = window.rows[i]
  if r then return r end
  r = CreateFrame("Button", nil, window)
  r:SetSize(WIDE, ROW); r:SetPoint("TOPLEFT", 0, -(HEAD + (i - 1) * ROW))
  r:RegisterForClicks("RightButtonUp")
  r.hl = r:CreateTexture(nil, "BACKGROUND"); r.hl:SetAllPoints(); r.hl:SetColorTexture(1, 0.82, 0.45, 0.1); r.hl:Hide()
  r.icon = r:CreateTexture(nil, "ARTWORK"); r.icon:SetSize(18, 18); r.icon:SetPoint("LEFT", 10, 0); r.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  r.name = text(r, 15); r.name:SetPoint("LEFT", 36, 0); r.name:SetWidth(128)
  r.who = text(r, 15); r.who:SetPoint("LEFT", 170, 0); r.who:SetWidth(86)
  r.time = text(r, 15, true, true); r.time:SetPoint("RIGHT", -12, 0); r.time:SetWidth(64)
  r:SetScript("OnEnter", tip)
  r:SetScript("OnLeave", function(self) self.hl:Hide(); GameTooltip:Hide() end)
  r:SetScript("OnClick", function(self) if self.row then GameTooltip:Hide(); C.Hide(self.row) end end)
  window.rows[i] = r
  return r
end

local function draw()
  if not (window and window:IsShown()) then return end
  local rows = C.Rows()
  local fit = math.min(MOST, #rows)
  first = math.max(0, math.min(first, #rows - fit))
  local ready = 0
  for _, r in ipairs(rows) do if r.left == 0 then ready = ready + 1 end end
  window.count:SetText(#rows == 0 and "" or ready > 0 and (ready .. " ready") or "None ready")
  if ready > 0 then window.count:SetTextColor(0.4, 0.9, 0.4) else window.count:SetTextColor(0.62, 0.56, 0.48) end
  for i = 1, fit do
    local r, l = rows[first + i], line(i)
    l.row = r
    l.icon:SetTexture(icon(r))
    l.name:SetText(FA.Esc(r.name)); l.who:SetText(FA.Esc(C.ShortName(r.char)))
    l.who:SetTextColor(classColour(r.class))
    if r.left == 0 then
      l.time:SetText("Ready"); l.time:SetTextColor(0.4, 0.9, 0.4); l.name:SetTextColor(1, 0.82, 0.45)
    else
      l.time:SetText(C.Span(r.left)); l.name:SetTextColor(0.95, 0.92, 0.88)
      if r.left < 3600 then l.time:SetTextColor(1, 0.82, 0.45) else l.time:SetTextColor(0.85, 0.82, 0.76) end
    end
    l:Show()
  end
  for i = fit + 1, #window.rows do window.rows[i].row = nil; window.rows[i]:Hide() end
  local hidden, more = C.Hidden(), #rows - fit
  local foot = {}
  if more > 0 then foot[#foot + 1] = (first + 1) .. " to " .. (first + fit) .. " of " .. #rows .. ", the wheel scrolls" end
  if hidden > 0 then foot[#foot + 1] = hidden .. " hidden: /fa cooldowns showall" end
  window.none:SetShown(#rows == 0)
  window.foot:SetText(table.concat(foot, "   "))
  window.foot:SetShown(#foot > 0)
  local high = HEAD + (#rows == 0 and 62 or fit * ROW) + (#foot > 0 and 22 or 0) + PAD
  window:SetHeight(high)
end

local function build()
  local f = CreateFrame("Frame", NAME, UIParent)
  f:SetSize(WIDE, HEAD + PAD); f:SetFrameStrata("MEDIUM"); f:SetClampedToScreen(true)
  f:SetMovable(true); f:EnableMouse(true); f:RegisterForDrag("LeftButton")
  local at = C.Saved().at
  if type(at) == "table" and type(at.x) == "number" and type(at.y) == "number" then f:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", at.x, at.y)
  else f:SetPoint("CENTER", UIParent, "CENTER", 0, 120) end
  f:SetScript("OnDragStart", function(self) self:StartMoving() end)
  f:SetScript("OnDragStop", function(self)
    self:StopMovingOrSizing()
    if self.SetUserPlaced then self:SetUserPlaced(false) end   -- the addon keeps the place, not the game
    local x, y = self:GetLeft(), self:GetTop()
    if type(x) == "number" and type(y) == "number" then
      C.Saved().at = { x = math.floor(x + 0.5), y = math.floor(y + 0.5) }
      self:ClearAllPoints(); self:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", x, y)
    end
  end)
  local edge = f:CreateTexture(nil, "BACKGROUND", nil, -8)
  edge:SetPoint("TOPLEFT", -1, 1); edge:SetPoint("BOTTOMRIGHT", 1, -1); edge:SetColorTexture(0.36, 0.27, 0.15, 1)
  local bg = f:CreateTexture(nil, "BACKGROUND", nil, -7)
  bg:SetAllPoints(); bg:SetColorTexture(0.07, 0.06, 0.06, 0.96)
  local title = text(f, 17, true); title:SetPoint("TOPLEFT", 12, -9); title:SetText("Cooldowns"); title:SetTextColor(1, 0.82, 0.45)
  f.count = text(f, 14, false, true); f.count:SetPoint("TOPRIGHT", -34, -11)
  local rule = f:CreateTexture(nil, "ARTWORK"); rule:SetPoint("TOPLEFT", 10, -(HEAD - 4)); rule:SetPoint("TOPRIGHT", -10, -(HEAD - 4))
  rule:SetColorTexture(0.3, 0.24, 0.16, 1)
  if FA.Hair then FA.Hair(rule, "h") else rule:SetHeight(1) end
  f.none = text(f, 14); f.none:SetPoint("TOPLEFT", 12, -(HEAD + 6)); f.none:SetWidth(WIDE - 24)
  if f.none.SetWordWrap then f.none:SetWordWrap(true) end
  f.none:SetText("No cooldowns seen yet.\nEach character is read when you log in on it.\nA recipe is found once it is used, or its profession window is opened.")
  f.none:SetTextColor(0.75, 0.72, 0.66)
  f.foot = text(f, 13); f.foot:SetPoint("BOTTOMLEFT", 12, 9); f.foot:SetTextColor(0.62, 0.56, 0.48)
  if FA.Waterline and FA.Waterline.Close then FA.Waterline.Close(f, 0.5, function() f:Hide() end)
  else
    local x = CreateFrame("Button", nil, f, "UIPanelCloseButton"); x:SetPoint("TOPRIGHT", 2, 2)
    x:SetScript("OnClick", function() f:Hide() end)
  end
  f.rows = {}
  f:EnableMouseWheel(true)
  f:SetScript("OnMouseWheel", function(_, by) first = first - (by > 0 and 1 or -1); draw() end)
  -- the times count down while it is up: a look a second
  local since = 0
  f:SetScript("OnUpdate", function(_, dt)
    since = since + dt
    if since >= 1 then since = 0; draw() end
  end)
  f:SetScript("OnShow", function() first = 0; C.Scan(); draw() end)
  if UISpecialFrames then tinsert(UISpecialFrames, NAME) end   -- Escape closes it
  f:Hide()
  return f
end

function FA.RefreshCooldowns()
  if not window then return end
  if not FA.PartOn("cooldowns") then window:Hide() return end
  draw()
end

function FA.CooldownsShown() return window ~= nil and window:IsShown() == true end

function FA.ToggleCooldowns()
  if not FA.PartOn("cooldowns") then return end
  window = window or build()
  if window:IsShown() then window:Hide() else window:Show() end
  if FA.Minimap then FA.Minimap.Used("cooldowns") end
end
