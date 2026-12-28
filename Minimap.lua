--[[ Forever Armoury: the minimap icon. Click it for a menu of the addon's tools, each opened or put away from there;
     right-click it for the tool used last, so a window closed with its own X comes back with one click. Drag it round the
     minimap. /fa minimap, or the settings page, takes it away. A tool whose part is off is grey: a click turns it on.
     With the Profession Cooldowns part on, the icon's tooltip lists every character's long cooldowns, and the menu's line says how
     many are ready. ]]
local _, FA = ...
local M = {}
FA.Minimap = M

local ICONS = "Interface\\Icons\\"
local ICON = ICONS .. "Trade_BlackSmithing"        -- the site's own
local SIZE, ROW, WIDE = 31, 26, 178

local function shown(name) return function() local f = _G[name]; return f ~= nil and f:IsShown() == true end end
--[[ The tools: key; part, the switch it goes by; open, to open it or put it away; out, whether it is up. A tool whose part
     this version hasn't got isn't in the menu. ]]
local TOOLS = {
  { key = "plan", part = "plan", name = "Talent builds", icon = "Ability_Marksmanship", open = function() FA.ToggleTalents() end, talents = true },
  { key = "legacy", part = "legacy", name = "Legacy plan", icon = "INV_Misc_Book_09", open = function() FA.ToggleLegacy() end },
  { key = "ledger", part = "ledger", name = "Ledger", icon = "INV_Misc_Coin_02", open = function() FA.ToggleLedger() end, out = shown("ForeverArmouryLedger") },
  { key = "sell", part = "sell", name = "Auction Buddy", icon = "INV_Misc_Coin_01", open = function() FA.Print("Auction Buddy is a tab in the auction house window.") end },
  { key = "fishing", part = "fishing", name = "Fishing Buddy", icon = "Trade_Fishing", open = function() FA.Fishing.Toggle("fishing") end,
    out = function() return FA.Fishing.Showing("fishing") end },
  { key = "cook", part = "fishing", name = "Cooking Buddy", icon = "INV_Misc_Food_15", open = function() FA.Fishing.Toggle("cook") end,
    out = function() return FA.Fishing.Showing("cook") end },
  { key = "prof", part = "prof", name = "Professions", icon = "INV_Misc_Book_11", open = function() FA.ToggleProfGuide() end,
    out = function() return FA.ProfGuideShowing() end },
  { key = "cooldowns", part = "cooldowns", name = "Profession Cooldowns", icon = "INV_Misc_PocketWatch_01", open = function() if FA.ToggleCooldowns then FA.ToggleCooldowns() end end,
    out = function() return FA.CooldownsShown ~= nil and FA.CooldownsShown() end,
    note = function() local ready = FA.Cooldowns and FA.Cooldowns.Summary() or 0; return ready > 0 and (ready .. " ready") or "" end },
}
local function toolOf(key) for _, t in ipairs(TOOLS) do if t.key == key then return t end end end
local function has(tool) for _, p in ipairs(FA.PARTS) do if p.key == tool.part then return true end end return false end
local function out(tool) return FA.PartOn(tool.part) and tool.out ~= nil and tool.out() and true or false end

local function saved()
  local db = FA.db
  if type(db.minimap) ~= "table" then db.minimap = {} end
  return db.minimap
end

-- the tool to bring back with a right-click: the one opened or closed last
function M.Used(key) if FA.db and toolOf(key) then saved().last = key end end
local function last()
  local t = toolOf(saved().last)
  return t and has(t) and FA.PartOn(t.part) and t or nil
end

local function launch(tool)
  M.Used(tool.key)
  if not FA.PartOn(tool.part) then
    FA.SetPart(tool.part, true)
    FA.Print(tool.name .. " on.")
    if out(tool) then return end
  end
  tool.open()
end

------------------------------------------------------------------------
-- the menu
------------------------------------------------------------------------
local menu, talents

--[[ The talent window is opened by the game's own button. Opened by an addon it stays marked as the addon's, and spells
     clicked in the spell book are blocked after that (FA.ToggleTalents). So over that line lies a secure button that presses
     the Talents button of the micro menu. It is laid on the screen, not tied to the menu, so a fight can't lock the menu. ]]
local function talentButton()
  if talents or not _G.TalentMicroButton then return talents end
  talents = CreateFrame("Button", "ForeverArmouryMinimapTalents", UIParent, "SecureActionButtonTemplate")
  talents:RegisterForClicks("LeftButtonUp")
  talents:SetAttribute("useOnKeyDown", false)
  talents:SetAttribute("type", "click"); talents:SetAttribute("clickbutton", _G.TalentMicroButton)
  talents:SetFrameStrata("FULLSCREEN_DIALOG"); talents:SetFrameLevel(200); talents:Hide()
  talents:SetScript("PreClick", function()
    M.Used("plan")
    if not FA.PartOn("plan") then FA.SetPart("plan", true) end
    FA.db.shown.plan = true
  end)
  talents:SetScript("PostClick", function() M.Close() end)
  talents:SetScript("OnEnter", function() if menu.plan then menu.plan.hl:Show() end end)
  talents:SetScript("OnLeave", function() if menu.plan then menu.plan.hl:Hide() end end)
  return talents
end
local function lay()
  if InCombatLockdown() then return end
  local row = menu and menu.away:IsShown() and menu.plan
  local b = row and talentButton() or talents
  if not b then return end
  if not row then b:Hide() return end
  b:ClearAllPoints(); b:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", row:GetLeft() or 0, row:GetBottom() or 0)
  b:SetSize(WIDE, ROW); b:Show()
end

local function text(f, size, right)
  if FA.Waterline and FA.Waterline.Label then return FA.Waterline.Label(f, size, false, right and "RIGHT" or nil) end
  return f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
end

local function build()
  local away = CreateFrame("Button", nil, UIParent)          -- a click anywhere else closes it
  away:SetAllPoints(); away:SetFrameStrata("FULLSCREEN_DIALOG"); away:Hide()
  away:RegisterForClicks("AnyDown")
  away:SetScript("OnClick", function() M.Close() end)
  local m = CreateFrame("Frame", "ForeverArmouryMinimapMenu", away)
  m:SetFrameLevel(100); m:SetClampedToScreen(true); m:EnableMouse(true)
  local edge = m:CreateTexture(nil, "BACKGROUND", nil, -8)
  edge:SetPoint("TOPLEFT", -1, 1); edge:SetPoint("BOTTOMRIGHT", 1, -1); edge:SetColorTexture(0.36, 0.27, 0.15, 1)
  local bg = m:CreateTexture(nil, "BACKGROUND", nil, -7)
  bg:SetAllPoints(); bg:SetColorTexture(0.07, 0.06, 0.06, 1)
  m.rule = m:CreateTexture(nil, "ARTWORK"); m.rule:SetSize(WIDE - 20, 1); m.rule:SetColorTexture(0.3, 0.24, 0.16, 1)
  m.away, m.rows = away, {}
  return m
end

local function row(i)
  local r = menu.rows[i]
  if r then return r end
  r = CreateFrame("Button", nil, menu)
  r:SetSize(WIDE, ROW)
  r.hl = r:CreateTexture(nil, "BACKGROUND"); r.hl:SetAllPoints(); r.hl:SetColorTexture(1, 0.82, 0.45, 0.13); r.hl:Hide()
  r.icon = r:CreateTexture(nil, "ARTWORK"); r.icon:SetSize(18, 18); r.icon:SetPoint("LEFT", 10, 0); r.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  r.name = text(r, 15); r.name:SetPoint("LEFT", 36, 0)
  r.state = text(r, 13, true); r.state:SetPoint("RIGHT", -10, 0); r.state:SetTextColor(0.62, 0.56, 0.48)
  r:SetScript("OnEnter", function(self) self.hl:Show() end)
  r:SetScript("OnLeave", function(self) self.hl:Hide() end)
  r:SetScript("OnClick", function(self) M.Close(); self.act() end)
  menu.rows[i] = r
  return r
end

function M.Close()
  if not menu then return end
  for _, r in ipairs(menu.rows) do r.hl:Hide() end
  menu.away:Hide()
  lay()
end

function M.Open()
  menu = menu or build()
  GameTooltip:Hide()
  local y, n = 6, 0
  local function line(name, icon, act)
    n = n + 1
    local r = row(n)
    -- written afresh at each opening: the game skips words it thinks are there already, and a line it once drew
    -- empty would stay so
    r.name:SetText(""); r.name:SetText(name); r.icon:SetTexture(ICONS .. icon); r.act = act
    r:ClearAllPoints(); r:SetPoint("TOPLEFT", 0, -y); r:Show()
    y = y + ROW
    return r
  end
  menu.plan = nil
  for _, t in ipairs(TOOLS) do
    if has(t) then
      local on, up = FA.PartOn(t.part), out(t)
      local r = line(t.name, t.icon, function() launch(t) end)
      r.state:SetText(not on and "off" or up and "open" or t.note and t.note() or "")
      r.icon:SetAlpha(on and 1 or 0.45)
      if not on then r.name:SetTextColor(0.55, 0.52, 0.48) elseif up then r.name:SetTextColor(1, 0.82, 0.45) else r.name:SetTextColor(0.95, 0.92, 0.88) end
      if t.talents then menu.plan = r end
    end
  end
  menu.rule:ClearAllPoints(); menu.rule:SetPoint("TOPLEFT", 10, -(y + 4)); y = y + 9
  local r = line("Settings", "INV_Misc_Gear_01", function() if FA.OpenOptions then FA.OpenOptions() end end)
  r.state:SetText(""); r.icon:SetAlpha(1); r.name:SetTextColor(0.95, 0.92, 0.88)
  for i = n + 1, #menu.rows do menu.rows[i]:Hide() end
  -- as wide as its longest line: a name, and what is said at its right
  local wide = WIDE
  for i = 1, n do
    local l = menu.rows[i]
    local said = l.state:GetText()
    wide = math.max(wide, 36 + l.name:GetStringWidth() + (said and said ~= "" and l.state:GetStringWidth() + 14 or 0) + 12)
  end
  wide = math.floor(wide + 0.5)
  for i = 1, n do menu.rows[i]:SetWidth(wide) end
  menu.rule:SetWidth(wide - 20)
  menu:SetSize(wide, y + 6)
  menu:ClearAllPoints(); menu:SetPoint("TOPRIGHT", M.button, "BOTTOMLEFT", 8, 8)
  menu.away:Show()
  lay()
end

------------------------------------------------------------------------
-- the icon
------------------------------------------------------------------------
-- at its angle on the minimap's edge; a square minimap (an addon's, which says so) has its corners
local function place()
  local a = math.rad(tonumber(saved().angle) or 205)
  local x, y = math.cos(a), math.sin(a)
  local w, h = (Minimap:GetWidth() or 140) / 2 + 5, (Minimap:GetHeight() or 140) / 2 + 5
  if GetMinimapShape and GetMinimapShape() == "SQUARE" then
    local far = math.max(math.abs(x), math.abs(y))
    x, y = x / far, y / far
  end
  M.button:ClearAllPoints(); M.button:SetPoint("CENTER", Minimap, "CENTER", x * w, y * h)
end

local function follow()
  local mx, my = Minimap:GetCenter()
  local x, y = GetCursorPosition()
  local scale = Minimap:GetEffectiveScale()
  if not (mx and x and scale and scale > 0) then return end
  saved().angle = math.deg(math.atan2(y / scale - my, x / scale - mx)) % 360
  place()
end

-- every character's long cooldowns under the icon's own lines, ten at most
local TIP_MOST = 10
local function cooldowns()
  local C = FA.Cooldowns
  if not (C and FA.PartOn("cooldowns")) then return end
  local rows = C.Rows()
  if #rows == 0 then return end
  GameTooltip:AddLine(" ")
  for i = 1, math.min(TIP_MOST, #rows) do
    local r = rows[i]
    local c = r.class and RAID_CLASS_COLORS and RAID_CLASS_COLORS[r.class]
    local who = FA.Esc(C.ShortName(r.char))
    if c then who = ("|cff%02x%02x%02x%s|r"):format(c.r * 255, c.g * 255, c.b * 255, who) end
    if r.left == 0 then GameTooltip:AddDoubleLine(FA.Esc(r.name) .. "  " .. who, "Ready", 1, 0.82, 0.45, 0.4, 0.9, 0.4)
    else GameTooltip:AddDoubleLine(FA.Esc(r.name) .. "  " .. who, C.Span(r.left), 0.95, 0.92, 0.88, 0.85, 0.82, 0.76) end
  end
  if #rows > TIP_MOST then GameTooltip:AddLine((#rows - TIP_MOST) .. " more in the Profession Cooldowns window", 0.62, 0.56, 0.48) end
end

local function tip(self)
  GameTooltip:SetOwner(self, "ANCHOR_LEFT")
  GameTooltip:AddLine("Forever Armoury", 1, 0.82, 0)
  GameTooltip:AddLine("Click for the tools", 1, 1, 1)
  local t = last()
  if t then GameTooltip:AddLine("Right-click: " .. (out(t) and "close " or "open ") .. t.name, 1, 1, 1) end
  cooldowns()
  GameTooltip:Show()
end

local function make()
  local b = CreateFrame("Button", "ForeverArmouryMinimapButton", Minimap)
  M.button = b
  b:SetSize(SIZE, SIZE); b:SetFrameStrata("MEDIUM"); b:SetFrameLevel(8)
  b:RegisterForClicks("LeftButtonUp", "RightButtonUp"); b:RegisterForDrag("LeftButton")
  local back = b:CreateTexture(nil, "BACKGROUND"); back:SetTexture("Interface\\Minimap\\UI-Minimap-Background")
  back:SetSize(20, 20); back:SetPoint("TOPLEFT", 7, -5)
  b.icon = b:CreateTexture(nil, "ARTWORK"); b.icon:SetTexture(ICON); b.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  b.icon:SetSize(18, 18); b.icon:SetPoint("TOPLEFT", 7, -6)
  local ring = b:CreateTexture(nil, "OVERLAY"); ring:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
  ring:SetSize(53, 53); ring:SetPoint("TOPLEFT")
  b:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
  b:SetScript("OnEnter", tip)
  b:SetScript("OnLeave", function() GameTooltip:Hide() end)
  b:SetScript("OnDragStart", function(self) GameTooltip:Hide(); self:SetScript("OnUpdate", follow) end)
  b:SetScript("OnDragStop", function(self) self:SetScript("OnUpdate", nil) end)
  b:SetScript("OnClick", function(_, button)
    GameTooltip:Hide()
    local t = button == "RightButton" and last()
    if t and t.talents then t = nil end                    -- its window takes the menu's secure line
    if t then launch(t) else M.Open() end
  end)
end

function M.Shown() return FA.db ~= nil and not saved().hide end
function M.Set(on)
  saved().hide = not on or nil
  if on and not M.button and Minimap then make() end
  if M.button then M.button:SetShown(on and true or false); if on then place() end end
end

--[[ At login. ]]
function M.Login()
  if not Minimap then return end
  M.Set(M.Shown())
  local ev = CreateFrame("Frame")
  ev:RegisterEvent("PLAYER_REGEN_DISABLED"); ev:RegisterEvent("PLAYER_REGEN_ENABLED")
  ev:SetScript("OnEvent", function(_, event)
    if event == "PLAYER_REGEN_DISABLED" then if talents then talents:Hide() end else lay() end
  end)
end
