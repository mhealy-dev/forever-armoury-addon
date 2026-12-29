--[[ Forever Armoury, the addon: the site's talent builds in the game (forever-armoury#280, #871).

     This file is the addon's spine: its namespace, its saved variables, the parts that can be turned on and off, the
     /fa command and the game events it listens to. The other files add to the namespace:
       BuildCode.lua   a build code as the site writes it, read and written (FA.Code)
       Talents.lua     the game's talents as three trees of cells, and its talent window (FA.Talents)
       Builds.lua      the saved builds, the character's active one, and where it is on it (FA.Progress)
       Strip.lua       the strip of icons beside a window, shared by the talent window and the Legacy window, and the highlights in the trees (FA.Strip)
       TalentUI.lua    the panel beside the talent window and its side of the strip, the import box, the settings
       LegacyCode.lua  a Legacy plan code as the site writes it, read and written (FA.LegacyCode)
       Legacy.lua      the account's Legacy plans, where it is on one, and what Apply buys in the three Legacy trees (FA.Legacy)
       LegacyUI.lua    the strip and the panel beside the game's Legacy window listing them
       Ledger.lua      the account's gold and trades, written down as they happen and read back (FA.Ledger)
       LedgerUI.lua    the Ledger window: Overview, Gold and Trades
       Sell.lua        the bags priced against the cheapest auction and posted a click at a time, a part that starts only when it is on (FA.Sell)
       SellUI.lua      Auction Buddy's tab in the auction house
       Fishing.lua     one key for fishing and the window that counts the catch, a part that starts only when it is on (FA.Fishing)
       ProfGuide.lua   what to craft next for each profession, the trainer's recipes, the vendor's supplies, a part that starts only when it is on (FA.ProfGuide)
       ProfGuideUI.lua the Profession Guide's windows at the side of the trainer's, the vendor's and the profession window
       Data/Cooldowns.lua the recipes and items with a long cooldown, written by tools/cooldowns.py (FA.CooldownSpells, FA.CooldownItems)
       Cooldowns.lua   every character's long cooldowns, a transmute or Mooncloth, written down as each plays (FA.Cooldowns)
       CooldownsUI.lua the Profession Cooldowns window
       Minimap.lua     the minimap icon and its menu of the tools (FA.Minimap)

     Saved variables: ForeverArmouryDB for the account (every build, by class, every Legacy plan, whether the Legacy panel's plan list is open, the parts' switches, and shown, whether each part's panel is out or put away)
     and ForeverArmouryCharDB for the character (which build it follows and whether the panel's build list is open). Besides the parts' switches the account has strip, where the strips start and how big their icons are. ]]

local ADDON, FA = ...
_G.ForeverArmoury = FA

local meta = C_AddOns and C_AddOns.GetAddOnMetadata or GetAddOnMetadata
FA.VERSION = meta and meta(ADDON, "Version") or "dev"
if FA.VERSION:find("^@") then FA.VERSION = "dev" end   -- a checkout, not a package: @project-version@ unfilled

--[[ Point n of a build is taken at level n + FA.FirstLevel() - 1. The site's builds start at level 10, FIRST_LEVEL;
     the Legacy perk Talented (forever-armoury#512) moves the first point a level earlier for each rank, so the
     character's first level is 10 minus its rank. The perk is a node of the Legacy system's Adventure tree, read from
     the game. When the game won't say, the build's own rank is used (a FAT3- code carries it, forever-armoury#1540),
     and 10 when neither is known. ]]
FA.FIRST_LEVEL = 10
local LEGACY = Constants and Constants.LegacyConsts or {}
FA.TALENTED_TREE = LEGACY.LEGACY_TREE_ADVENTURE_ID or 1188
FA.TALENTED_NODE = LEGACY.LEGACY_TREE_ADVENTURE_TALENTED_NODE_ID or 110298

--[[ The ranks of Talented the character has, as the game says, or nil when it won't (no Legacy config, no node, no
     rank in the answer: a 0 the game does give is a 0). ]]
function FA.GameTalentedRank()
  if not (C_Traits and C_Traits.GetConfigIDByTreeID and C_Traits.GetNodeInfo) then return nil end
  local configID = C_Traits.GetConfigIDByTreeID(FA.TALENTED_TREE)
  local info = configID and C_Traits.GetNodeInfo(configID, FA.TALENTED_NODE)
  local rank = info and tonumber(info.ranksPurchased)
  return rank and math.max(0, math.min(FA.FIRST_LEVEL - 1, rank))
end

--[[ The rank of Talented to count levels by, and where it came from: the game's ("game"), else the build's own
     ("build", for a build given and one that knows its rank), else 0 ("none"). ]]
function FA.TalentedRank(build)
  local game = FA.GameTalentedRank()
  if game then return game, "game" end
  local own = build and tonumber(build.talented)
  if own then return math.max(0, math.min(FA.FIRST_LEVEL - 1, own)), "build" end
  return 0, "none"
end
function FA.FirstLevel(build) return FA.FIRST_LEVEL - (FA.TalentedRank(build)) end

--[[ The addon's parts, each with its own switch (FA.PartOn). The level plan and the Legacy plans are the first;
     BIS lists, macros and the UI layout may follow. A part that is off draws nothing and hooks nothing it can avoid.
     A part is on unless DEFAULTS.parts says otherwise: Sell, Fishing and the Profession Guide are off until they are turned on.

     The Ledger is not released (FA.LEDGER). A packaged copy, the zip CurseForge gets, has no Ledger part: no switch, no
     window, no tab in the auction house, no command. Auction Buddy lists your auctions from the Ledger's record, so in a
     packaged copy that record is kept while Auction Buddy is on, and the Ledger sends no price checks of its own. A
     checkout has the Ledger whole: the packager takes the line between the two debug marks out. ]]
FA.LEDGER = false
--@debug@
FA.LEDGER = true
--@end-debug@
FA.PARTS = {
  { key = "plan", name = "Level plan", panel = "the level plan", text = "Your builds beside the talent window, with the next talent to take" },
  { key = "legacy", name = "Legacy plans", panel = "the Legacy plan", text = "The site's Legacy plan beside the Legacy window: a strip of its ranks, the perks still to buy, and Apply buying them" },
  { key = "ledger", name = "Ledger", panel = "the Ledger", text = "Your account's gold and trades written down as they happen: where gold came from, where it went, and what was traded" },
  { key = "sell", name = "Auction Buddy", panel = "the Auction Buddy tab", text = "A tab in the auction house: your bags priced under the cheapest auction, never under your floor, and posted a click at a time" },
  { key = "fishing", name = "Fishing Buddy", panel = "the fishing window", text = "One key that puts a lure on, eats fishing food, casts and picks up the bobber, and a window that counts the catch" },
  { key = "prof", name = "Profession Guide", panel = "the Profession Guide", text = "What to craft next for each profession, the trainer's recipes to learn, the vendor's supplies bought in a click, and where patterns are sold" },
  { key = "cooldowns", name = "Profession Cooldowns", panel = "the Profession Cooldowns window", text = "Every character's long cooldowns in one window: transmutes, Mooncloth, Dedicated Study, a Salt Shaker, each Ready or with its time left" },
}
if not FA.LEDGER then
  for i = #FA.PARTS, 1, -1 do if FA.PARTS[i].key == "ledger" then table.remove(FA.PARTS, i) end end
end

--[[ Where the strips beside the talent window and the Legacy window start their view: the points taken above the next, and the points coming kept in
     view after it. And the size of its icons, in pixels. ]]
FA.STRIP_MAX = { past = 5, coming = 8 }
FA.STRIP_SIZE = { min = 34, max = 56 }
local DEFAULTS = { builds = {}, legacy = {}, nextId = 1, parts = { plan = true, legacy = true, ledger = true, sell = false, fishing = false, prof = false, cooldowns = true }, shown = { plan = true, legacy = true }, strip = { past = 3, coming = 5, size = 44 } }

function FA.Print(text)
  (DEFAULT_CHAT_FRAME or ChatFrame1):AddMessage("|cffffd100Forever Armoury:|r " .. tostring(text))
end

--[[ A name as text to draw: a | in it is doubled, so a |c or |H in a build's name shows as typed instead of taking effect. ]]
function FA.Esc(text) return (tostring(text or ""):gsub("|", "||")) end

--[[ A build's name to draw: escaped, and "Unnamed" for none. ]]
function FA.ShownName(build) return build.name ~= "" and FA.Esc(build.name) or "Unnamed" end

--[[ The character's class as the site names it ("warrior"). ]]
function FA.SetClass() FA.class = (select(2, UnitClass("player")) or ""):lower() end

--[[ Whether the character is in a form the game won't craft in, and that /cancelform leaves: a druid's shapes, a
     shaman's Ghost Wolf. Leaving one is the game's to do: only a secure button's click may (its macro, "/cancelform"),
     so a part that crafts lays one over its own button while this holds. Other classes' forms (a priest's Shadowform,
     a rogue's Stealth, a warrior's stances) are left alone. ]]
FA.UNFORM = "/cancelform"
function FA.Shifted()
  local class = FA.class
  if class == nil and UnitClass then class = (select(2, UnitClass("player")) or ""):lower() end
  if class ~= "druid" and class ~= "shaman" then return false end
  if not GetShapeshiftForm then return false end
  local ok, form = pcall(GetShapeshiftForm)
  return ok and (tonumber(form) or 0) > 0
end

--[[ The saved variables, with anything a new version added filled in. ]]
function FA.Init()
  ForeverArmouryDB = ForeverArmouryDB or {}
  local db = ForeverArmouryDB
  if type(db.builds) ~= "table" then db.builds = {} end
  if type(db.legacy) ~= "table" then db.legacy = {} end
  if type(db.nextId) ~= "number" then db.nextId = DEFAULTS.nextId end
  if type(db.parts) ~= "table" then db.parts = {} end
  for key, on in pairs(DEFAULTS.parts) do if db.parts[key] == nil then db.parts[key] = on end end
  if type(db.shown) ~= "table" then db.shown = {} end
  for key, on in pairs(DEFAULTS.shown) do if db.shown[key] == nil then db.shown[key] = on end end
  if type(db.strip) ~= "table" then db.strip = {} end
  for key, n in pairs(DEFAULTS.strip) do if type(db.strip[key]) ~= "number" then db.strip[key] = n end end
  ForeverArmouryCharDB = ForeverArmouryCharDB or {}
  FA.db, FA.char = db, ForeverArmouryCharDB
  FA.SetClass()   -- not at PLAYER_LOGIN: an import before it needs the class
  if FA.Ledger then FA.Ledger.Init() end
  if FA.Sell then FA.Sell.Init() end
  if FA.RepairBuilds then
    local dropped, repaired = FA.RepairBuilds()
    if dropped > 0 or repaired > 0 then
      local said = {}
      if dropped > 0 then said[#said + 1] = "dropped " .. dropped .. (dropped == 1 and " saved build" or " saved builds") .. " it couldn't read" end
      if repaired > 0 then said[#said + 1] = "repaired " .. repaired .. (repaired == 1 and " saved build" or " saved builds") .. " with a missing name or id" end
      FA.Print("Your saved builds were damaged: " .. table.concat(said, ", and ") .. ".")
    end
  end
  if FA.Legacy then
    local dropped, repaired = FA.Legacy.Repair()
    if dropped > 0 or repaired > 0 then
      local said = {}
      if dropped > 0 then said[#said + 1] = "dropped " .. dropped .. (dropped == 1 and " saved Legacy plan" or " saved Legacy plans") .. " it couldn't read" end
      if repaired > 0 then said[#said + 1] = "repaired " .. repaired .. (repaired == 1 and " saved Legacy plan" or " saved Legacy plans") .. " with a missing name, build or id" end
      FA.Print("Your saved Legacy plans were damaged: " .. table.concat(said, ", and ") .. ".")
    end
  end
end

--[[ A strip count from the settings ("past" or "coming"), a whole number within what the strip has room for. ]]
function FA.StripCount(key)
  return math.max(0, math.min(FA.STRIP_MAX[key], math.floor(FA.db.strip[key] + 0.5)))
end

--[[ The size of the strip's icons from the settings, a whole number of pixels from the smallest to the largest. ]]
function FA.StripSize()
  return math.max(FA.STRIP_SIZE.min, math.min(FA.STRIP_SIZE.max, math.floor(FA.db.strip.size + 0.5)))
end

function FA.PartOn(key)
  if key == "ledger" and not FA.LEDGER then key = "sell" end   -- not released: its record is kept for Auction Buddy
  return FA.db and FA.db.parts[key] ~= false
end

--[[ Whether a part's panel is out, apart from its switch: the button on the part's window puts it away and brings it back
     (forever-armoury#1604), and the choice is the account's, kept across sessions. A panel shows when its part is on, it is
     not put away, and its window is open (FA.PanelWanted is the first two). ]]
function FA.PanelShown(key) return not (FA.db and FA.db.shown and FA.db.shown[key] == false) end
function FA.PanelWanted(key) return FA.PartOn(key) and FA.PanelShown(key) end

--[[ Size: how big the Ledger window and the addon's auction house pages (Ledger, Post) are drawn, text and all, as a
     percent of the game's own UI scale. Kept in db.size. ]]
FA.SIZE = { min = 80, max = 150, step = 5 }
function FA.Size()
  local n = FA.db and tonumber(FA.db.size) or 100
  if n ~= n then n = 100 end
  return math.max(FA.SIZE.min, math.min(FA.SIZE.max, math.floor(n / FA.SIZE.step + 0.5) * FA.SIZE.step))
end
function FA.SetSize(n)
  if not FA.db or type(tonumber(n)) ~= "number" then return end
  FA.db.size = tonumber(n)
  FA.db.size = FA.Size()
  if FA.ApplySize then FA.ApplySize() end
end

function FA.RefreshAll()
  if FA.Refresh then FA.Refresh() end
  if FA.RefreshLegacy then FA.RefreshLegacy() end
  if FA.RefreshLedger then FA.RefreshLedger() end
  if FA.Sell then FA.Sell.Sync() end
  if FA.Fishing then FA.Fishing.Sync() end
  if FA.ProfGuide then FA.ProfGuide.Sync() end
  if FA.Cooldowns then FA.Cooldowns.Sync() end
end

--[[ A part on or off. Turning one on brings its panel back if it was put away, so a switch (the options page, /fa legacy on)
     always ends with the panel out. ]]
function FA.SetPart(key, on)
  FA.db.parts[key] = on and true or false
  if on then FA.db.shown[key] = true end
  FA.RefreshAll()
end
--[[ ---- panels docked beside a game window ----
     A panel goes to the window's right; where the screen has no room there and the window's left has, to its left. The
     player can drag it anywhere: where it was put, as an offset from where it docks, is kept (FA.db.dock[key]), and
     /fa dock reset puts every panel back. place(side, dx, dy) is the panel's own: it sets its points for a side
     ("right" or "left") moved by dx, dy. ]]
--[[ ---- lines a pixel thick ----
     A line 1 unit thick is 0.64 of a pixel at a UI scale of 0.64 (then 0 or 1 pixel, by where it falls, so it flickers as
     a page scrolls) and 3 at 4K at 1.15. FA.Hair(texture, "h" or "w") makes it one pixel of the screen, and again when
     the screen or the UI scale changes. ]]
local hairs = setmetatable({}, { __mode = "k" })
local function onePixel(t)
  local ok, _, high = pcall(GetPhysicalScreenSize)
  local ok2, scale = pcall(function() return t:GetEffectiveScale() end)
  if ok and type(high) == "number" and high > 0 and ok2 and type(scale) == "number" and scale > 0 then
    return 768 / high / scale
  end
  return 1
end
function FA.Hair(t, axis)
  hairs[t] = axis
  if axis == "w" then t:SetWidth(onePixel(t)) else t:SetHeight(onePixel(t)) end
end
do
  local watch = CreateFrame("Frame")
  watch:RegisterEvent("UI_SCALE_CHANGED")
  watch:RegisterEvent("DISPLAY_SIZE_CHANGED")
  watch:SetScript("OnEvent", function() for t, axis in pairs(hairs) do FA.Hair(t, axis) end end)
end

local docked = {}
local function num(v) return type(v) == "number" and v or nil end
--[[ A frame's left and right edges in UIParent's units, or nil before the game has laid it out. ]]
local function edges(frame)
  local ok, l, r, s, u = pcall(function()
    return frame:GetLeft(), frame:GetRight(), frame:GetEffectiveScale(), UIParent:GetEffectiveScale()
  end)
  if not (ok and num(l) and num(r) and num(s) and num(u) and u > 0) then return nil end
  return l * s / u, r * s / u
end
local function screenRight()
  local ok, r = pcall(function() return UIParent:GetRight() end)
  return ok and num(r) or nil
end
local function kept(key)
  local all = FA.db and FA.db.dock
  local k = type(all) == "table" and all[key]
  return type(k) == "table" and k or nil
end
--[[ Docks a panel again: where the player put it, else on the window's right, else on its left when only that has room. ]]
function FA.DockFit(panel)
  local d = docked[panel]
  if not d then return end
  local k = kept(d.key)
  if k then
    d.side = k.side == "left" and "left" or "right"
    d.place(d.side, num(k.dx) or 0, num(k.dy) or 0)
    return
  end
  d.side = "right"
  d.place("right", 0, 0)
  local pl, pr = edges(panel)
  local screen = screenRight()
  local winLeft = d.window and (edges(d.window))
  if pl and screen and winLeft and pr > screen + 0.5 and winLeft - (pr - pl) >= 0 then
    d.side = "left"
    d.place("left", 0, 0)
  end
end
function FA.Dock(panel, key, window, place)
  docked[panel] = { key = key, window = window, place = place, side = "right" }
  panel:SetMovable(true)
  panel:EnableMouse(true)
  panel:RegisterForDrag("LeftButton")
  panel:SetScript("OnDragStart", function(self) self:StartMoving() end)
  panel:SetScript("OnDragStop", function(self)
    self:StopMovingOrSizing()
    if self.SetUserPlaced then self:SetUserPlaced(false) end   -- the addon keeps the place, not the game
    local d = docked[self]
    local l, t = num(self:GetLeft()), num(self:GetTop())
    place(d.side, 0, 0)   -- where it docks, to measure the offset from
    local l0, t0 = num(self:GetLeft()), num(self:GetTop())
    if l and t and l0 and t0 then
      FA.db.dock = type(FA.db.dock) == "table" and FA.db.dock or {}
      FA.db.dock[key] = { side = d.side, dx = math.floor(l - l0 + 0.5), dy = math.floor(t - t0 + 0.5) }
    end
    FA.DockFit(self)
  end)
  -- the game sets the window's size and scale as it opens it: fit now and again once it has
  panel:HookScript("OnShow", function(self)
    FA.DockFit(self)
    if C_Timer and C_Timer.After then C_Timer.After(0, function() FA.DockFit(self) end) end
  end)
end
function FA.DockReset()
  if FA.db then FA.db.dock = nil end
  for panel in pairs(docked) do FA.DockFit(panel) end
end

function FA.SetPanelShown(key, on)
  FA.db.shown[key] = on and true or false
  FA.RefreshAll()
end

--[[ A click on a window's button: a panel that is out is put away and one that is put away comes back; with the part off the
     click turns it on, which shows the panel. ]]
function FA.TogglePanel(key)
  if not FA.PartOn(key) then FA.SetPart(key, true) else FA.SetPanelShown(key, not FA.PanelShown(key)) end
end

--[[ ---- the button on each game window ---- ]]
local BUTTON_SIZE, BUTTON_GAP = 20, 2
local WINDOW_BUTTONS = {}   -- part key -> its button

local function partOf(key) for _, part in ipairs(FA.PARTS) do if part.key == key then return part end end end

--[[ The window's own close button, as the frame names it (Blizzard's frame templates name it CloseButton or
     ClosePanelButton), else the global the older frames are known by (CharacterFrameCloseButton); nil when there is none. ]]
local function closeButtonOf(window)
  local named, name = pcall(function() return window:GetName() end)   -- a read the client refuses is no name
  if not named then name = nil end
  for _, found in ipairs({ window.CloseButton or false, window.ClosePanelButton or false,
    type(name) == "string" and _G[name .. "CloseButton"] or false, type(name) == "string" and _G[name .. "ClosePanelButton"] or false }) do
    if type(found) == "table" and found.SetPoint then return found end
  end
end

local function buttonTip(button)
  GameTooltip:SetOwner(button, "ANCHOR_BOTTOM")
  GameTooltip:SetText("Forever Armoury \226\128\148 " .. (FA.PanelWanted(button.key) and "hide " or "show ") .. partOf(button.key).panel, 1, 1, 1)
  GameTooltip:Show()
end

--[[ The button looks lit while the panel is out: a gold wash and gold letters; otherwise a dark square with grey letters. ]]
function FA.SyncWindowButton(key)
  local button = WINDOW_BUTTONS[key]
  if not button then return end
  local lit = FA.PanelWanted(key)
  button.lit:SetShown(lit)
  if lit then button.label:SetTextColor(1, 0.82, 0) else button.label:SetTextColor(0.6, 0.6, 0.6) end
end

--[[ The small square button at the top right of a game window, left of its close button, that puts the part's panel away
     and brings it back. One a part; made when the window is hooked. The addon ships no icon, so it carries "FA". ]]
local function makeWindowButton(key, window)
  local close = closeButtonOf(window)
  local button = CreateFrame("Button", "ForeverArmoury" .. key:sub(1, 1):upper() .. key:sub(2) .. "Button", window)
  button.key = key
  button:SetSize(BUTTON_SIZE, BUTTON_SIZE)
  -- left of the close button, or of the window's maximise button while that shows (the spell book's, beside its close)
  local maxi = type(window.MaximizeMinimizeButton) == "table" and window.MaximizeMinimizeButton or nil
  local function anchor()
    button:ClearAllPoints()
    local by = maxi and maxi:IsShown() and maxi or close
    if by then button:SetPoint("RIGHT", by, "LEFT", -BUTTON_GAP, 0) else button:SetPoint("TOPRIGHT", window, "TOPRIGHT", -34, -6) end
  end
  anchor()
  if maxi and maxi.HookScript then maxi:HookScript("OnShow", anchor); maxi:HookScript("OnHide", anchor) end
  local ok, level = pcall(function() return (close or window):GetFrameLevel() end)
  if ok and type(level) == "number" then button:SetFrameLevel(level + (close and 0 or 10)) end
  button:RegisterForClicks("LeftButtonUp")
  local back = button:CreateTexture(nil, "BACKGROUND")
  back:SetAllPoints()
  back:SetColorTexture(0.06, 0.05, 0.03, 0.85)
  button.lit = button:CreateTexture(nil, "BORDER")
  button.lit:SetAllPoints()
  button.lit:SetColorTexture(1, 0.82, 0, 0.3)
  button.label = button:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  button.label:SetPoint("CENTER", 0, 0)
  button.label:SetText("FA")
  button:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square")
  button:GetHighlightTexture():SetBlendMode("ADD")
  button:SetScript("OnEnter", buttonTip)
  button:SetScript("OnLeave", function() GameTooltip:Hide() end)
  button:SetScript("OnClick", function(self)
    FA.TogglePanel(self.key)
    if GameTooltip.IsOwned and GameTooltip:IsOwned(self) then buttonTip(self) end   -- the tooltip says what the next click does
  end)
  WINDOW_BUTTONS[key] = button
  FA.SyncWindowButton(key)
  return button
end

--[[ The hooks that make the window's panel come after this, so a client that errors on any of it costs the button and
     nothing else: the error is dropped and there is no button. ]]
function FA.WindowButton(key, window)
  if WINDOW_BUTTONS[key] then return WINDOW_BUTTONS[key] end
  if not (window and partOf(key)) then return nil end
  local ok, button = pcall(makeWindowButton, key, window)
  return ok and button or nil
end

--[[ /fa: the panel, the import box, the switches. ]]
local HELP = {
  "/fa  your builds, beside the talent window when you open it",
  "/fa import  paste a build code from the site",
  "/fa apply  spend your unspent points as the build you follow says",
  "/fa export  the code for every build of your class, to paste into the site",
  "/fa list  your builds for this class",
  "/fa plan on|off  the level plan part",
  "/fa legacy  the Legacy window with your Legacy plan beside it",
  "/fa legacy on|off  the Legacy plans part",
  "/fa ledger  the Ledger: your account's gold and trades",
  "/fa ledger on|off  the Ledger part",
  "/fa ledger checks on|off  the Ledger's own price checks of your auctions",
  "/fa sell on|off  Auction Buddy: posts your bags and cancels undercut auctions, a tab in the auction house",
  "/fa sell help  Auction Buddy's commands",
  "/fa fishing  the fishing window: the catch and the session",
  "/fa fishing on|off  the Fishing part",
  "/fa fishing help  the fishing key, lure, food and gear commands",
  "/fa prof  the Professions window: the next step of each of your professions",
  "/fa prof on|off  the Profession Guide part",
  "/fa prof tailoring 230  a skill of your own for one profession's lists to stop at",
  "/fa prof help  the Profession Guide's commands",
  "/fa cooldowns  every character's long cooldowns: transmutes, Mooncloth and the like",
  "/fa cooldowns on|off  the Profession Cooldowns part",
  "/fa cooldowns help  the Profession Cooldowns commands",
  "/fa minimap  the minimap icon, shown or hidden",
  "/fa dock reset  the panels you dragged, back beside their windows",
  "/fa size 80-150  how big " .. (FA.LEDGER and "the Ledger window and " or "") .. "the auction house pages are drawn, in percent",
  "/fa options  the addon's settings",
  "/fa debug  every talent by tree, row and column, as the addon reads them from the game's positions",
  "/fa debug nodes  every node of your talent trees as the game gives it, and the tree the addon put it in",
}
if not FA.LEDGER then
  for i = #HELP, 1, -1 do if HELP[i]:find("^/fa ledger") then table.remove(HELP, i) end end
end
SLASH_FOREVERARMOURY1 = "/fa"
SLASH_FOREVERARMOURY2 = "/armoury"
SlashCmdList.FOREVERARMOURY = function(msg)
  local cmd, rest = (msg or ""):match("^%s*(%S*)%s*(.-)%s*$")
  cmd = cmd:lower()
  if cmd == "" or cmd == "builds" or cmd == "talents" then
    if FA.ToggleTalents then FA.ToggleTalents() end
  elseif cmd == "import" then
    if FA.OpenImport then FA.OpenImport() end
  elseif cmd == "apply" then
    if FA.AskApply then FA.AskApply() end
  elseif cmd == "export" then
    local code = FA.ExportCode and FA.ExportCode()
    if not code then FA.Print("No builds for this class yet. /fa import to paste some in.")
    elseif FA.OpenImport then FA.OpenImport(code) else FA.Print(code) end
  elseif cmd == "list" then
    local list = FA.BuildsFor and FA.BuildsFor(FA.class) or {}
    if #list == 0 then FA.Print("No builds for this class yet. /fa import to paste some in.") end
    local active = FA.ActiveBuild and FA.ActiveBuild()
    for _, b in ipairs(list) do FA.Print((active == b and "> " or "  ") .. FA.ShownName(b) .. " (" .. math.floor(#b.picks / 2) .. " points)") end
  elseif cmd == "plan" then
    local on = rest:lower()
    if on == "on" then FA.SetPart("plan", true) elseif on == "off" then FA.SetPart("plan", false) else FA.SetPart("plan", not FA.PartOn("plan")) end
    FA.Print("Level plan " .. (FA.PartOn("plan") and "on" or "off") .. ".")
  elseif cmd == "legacy" then
    local on = rest:lower()
    if on == "on" then FA.SetPart("legacy", true); FA.Print("Legacy plans on.")
    elseif on == "off" then FA.SetPart("legacy", false); FA.Print("Legacy plans off.")
    elseif not FA.PartOn("legacy") then FA.Print("The Legacy plans part is off. /fa legacy on turns it on.")
    elseif FA.ToggleLegacy then FA.ToggleLegacy() end
  elseif cmd == "ledger" and FA.LEDGER then
    local on = rest:lower()
    if on == "checks on" or on == "checks off" then
      FA.Ledger.SetChecks(on == "checks on")
      FA.Print(on == "checks on" and "The Ledger asks the price of your auctions while the auction house is open." or "The Ledger sends no searches of its own. Undercut and price trend come only from prices you look up.")
    elseif on == "on" then FA.SetPart("ledger", true); FA.Print("Ledger on.")
    elseif on == "off" then FA.SetPart("ledger", false); FA.Print("Ledger off. Nothing is written down while it is off.")
    elseif not FA.PartOn("ledger") then FA.Print("The Ledger part is off. /fa ledger on turns it on.")
    elseif FA.ToggleLedger then FA.ToggleLedger() end
  elseif cmd == "sell" or cmd == "auction" or cmd == "buddy" then
    local on = rest:lower()
    if on == "on" then FA.SetPart("sell", true); FA.Print("Auction Buddy on. Its tab is in the auction house window.")
    elseif on == "off" then FA.SetPart("sell", false); FA.Print("Auction Buddy off. Its tab does nothing while it is off.")
    elseif not FA.PartOn("sell") then FA.Print("Auction Buddy is off. /fa sell on turns it on.")
    elseif FA.Sell then FA.Sell.Command(rest) end
  elseif cmd == "fishing" or cmd == "fish" then
    local on = rest:lower()
    if on == "on" then FA.SetPart("fishing", true); FA.Print("Fishing Buddy on.")
    elseif on == "off" then FA.SetPart("fishing", false); FA.Print("Fishing Buddy off. The key is yours again, and nothing is counted while it is off.")
    elseif not FA.PartOn("fishing") then FA.Print("Fishing Buddy is off. /fa fishing on turns it on.")
    elseif FA.Fishing then FA.Fishing.Command(rest) end
  elseif cmd == "prof" or cmd == "profession" or cmd == "professions" then
    local on = rest:lower()
    if on == "on" then FA.SetPart("prof", true); FA.Print("Profession Guide on. Open a profession, a trainer or a vendor, or /fa prof.")
    elseif on == "off" then FA.SetPart("prof", false); FA.Print("Profession Guide off.")
    elseif not FA.PartOn("prof") then FA.Print("The Profession Guide is off. /fa prof on turns it on.")
    elseif FA.ProfGuide then FA.ProfGuide.Command(rest) end
  elseif cmd == "cooldowns" or cmd == "cooldown" or cmd == "cd" or cmd == "cds" then
    local on = rest:lower()
    if on == "on" then FA.SetPart("cooldowns", true); FA.Print("Profession Cooldowns on.")
    elseif on == "off" then FA.SetPart("cooldowns", false); FA.Print("Profession Cooldowns off. Nothing is written down while it is off.")
    elseif not FA.PartOn("cooldowns") then FA.Print("Profession Cooldowns is off. /fa cooldowns on turns it on.")
    elseif FA.Cooldowns then FA.Cooldowns.Command(rest) end
  elseif cmd == "dock" and rest:lower() == "reset" then
    FA.DockReset()
    FA.Print("The panels are back beside their windows.")
  elseif cmd == "size" then
    local n = tonumber((rest:gsub("%%", "")))
    if n then FA.SetSize(n) end
    FA.Print("Size: " .. FA.Size() .. "%. /fa size 80 to 150 changes it.")
  elseif cmd == "minimap" then
    if FA.Minimap then
      FA.Minimap.Set(not FA.Minimap.Shown())
      FA.Print(FA.Minimap.Shown() and "The minimap icon is shown." or "The minimap icon is hidden. /fa minimap shows it again.")
    end
  elseif cmd == "options" or cmd == "settings" then
    if FA.OpenOptions then FA.OpenOptions() end
  elseif cmd == "debug" and rest:lower() == "nodes" then
    for _, line in ipairs(FA.Talents.DumpNodes()) do FA.Print(line) end
  elseif cmd == "debug" then
    FA.Talents.Forget()
    for _, line in ipairs(FA.Talents.Dump()) do FA.Print(line) end
    local active = FA.ActiveBuild and FA.ActiveBuild()
    local rank, from = FA.TalentedRank(active)
    FA.Print("Talented rank " .. rank .. ", " .. (from == "game" and "read from the game" or
      from == "build" and ("the build " .. FA.ShownName(active) .. "'s own: the game won't say") or
      "neither the game nor a build says") .. "; the first point comes at level " .. FA.FirstLevel(active) .. ".")
  else
    FA.Print("Forever Armoury " .. FA.VERSION)
    for _, line in ipairs(HELP) do FA.Print(line) end
  end
end

--[[ The trainer's reset: once it's accepted, what Apply does after it. The reset itself, and its cost, stay the game's
     own dialog, Blizzard's CONFIRM_TALENT_WIPE popup; this is hooked after the popup's OnAccept, so a cancelled dialog
     says nothing. ]]
function FA.TrainerReset()
  local build = FA.PartOn("plan") and FA.ActiveBuild()
  local due = build and FA.PointsAfterReset(build)
  if due then
    FA.Print("After the reset, open your talents and press Apply: it spends " .. due .. (due == 1 and " point" or " points") .. " as " ..
      (build.name ~= "" and FA.Esc(build.name) or "your build") .. " says.")
  end
end
function FA.HookWipe()
  local dialog = StaticPopupDialogs and StaticPopupDialogs.CONFIRM_TALENT_WIPE
  if not (dialog and type(dialog.OnAccept) == "function" and hooksecurefunc) then
    FA.Print("The trainer's reset dialog (CONFIRM_TALENT_WIPE) isn't there, so the addon won't say what Apply spends after a reset.")
    return
  end
  hooksecurefunc(dialog, "OnAccept", FA.TrainerReset)
end

--[[ The panel redraws once a frame however many events come: a burst of TRAIT_NODE_CHANGED while points are staged, or
     one event after another at a login. What's cached is dropped at once, so a read in between asks the game. ]]
local refreshing
function FA.RefreshSoon()
  FA.Talents.Forget()
  if refreshing then return end
  if not (C_Timer and C_Timer.After) then
    if FA.Refresh then FA.Refresh() end
    if FA.RefreshLegacy then FA.RefreshLegacy() end
    return
  end
  refreshing = true
  C_Timer.After(0, function()
    refreshing = false
    if FA.Refresh then FA.Refresh() end
    if FA.RefreshLegacy then FA.RefreshLegacy() end
  end)
end

--[[ Events: the saved variables once this addon has loaded, the talent window once Blizzard's talent UI has (it
     loads on demand), and the character's points, level and combat as they change. A name the game doesn't know is
     said in chat, since registering it fails without a word. ]]
local EVENTS = { "PLAYER_LEVEL_UP", "PLAYER_TALENT_UPDATE", "TRAIT_NODE_CHANGED", "TRAIT_CONFIG_UPDATED",
  "ACTIVE_TALENT_GROUP_CHANGED", "ACTIVE_COMBAT_CONFIG_CHANGED", "CHARACTER_POINTS_CHANGED", "CONFIG_COMMIT_FAILED",
  "PLAYER_REGEN_ENABLED", "PLAYER_REGEN_DISABLED" }
local events = CreateFrame("Frame")
events:RegisterEvent("ADDON_LOADED")
events:RegisterEvent("PLAYER_LOGIN")
events:SetScript("OnEvent", function(_, event, arg1, arg2, arg3)
  if event == "ADDON_LOADED" then
    if arg1 == ADDON then FA.Init()
    elseif arg1 == "Blizzard_AuctionHouseUI" then
      if FA.HookAuctionHouse and FA.LEDGER and FA.PartOn("ledger") then FA.HookAuctionHouse() end
      if FA.Sell then FA.Sell.Hook() end
    elseif FA.Talents.Loaded(arg1) and FA.HookTalentFrame then FA.HookTalentFrame()
    elseif FA.Legacy.Loaded(arg1) and FA.HookLegacyFrame then FA.HookLegacyFrame() end
  elseif event == "PLAYER_LOGIN" then
    for _, e in ipairs(EVENTS) do
      if not pcall(events.RegisterEvent, events, e) then FA.Print("The game has no event " .. e .. ", so the addon won't hear it.") end
    end
    if FA.Ledger then
      for _, e in ipairs(FA.Ledger.EVENTS) do
        if not pcall(events.RegisterEvent, events, e) then FA.Print("The game has no event " .. e .. ", so " .. (FA.LEDGER and "the Ledger" or "the addon") .. " won't hear it.") end
      end
      FA.Ledger.Hook()
    end
    FA.HookWipe()
    if FA.HookTalentFrame then FA.HookTalentFrame() end
    if FA.HookLegacyFrame then FA.HookLegacyFrame() end
    if FA.HookAuctionHouse and FA.LEDGER and FA.PartOn("ledger") then FA.HookAuctionHouse() end
    if FA.Sell and AuctionHouseFrame then FA.Sell.Hook() end
    if FA.Fishing then FA.Fishing.Login() end
    if FA.ProfGuide then FA.ProfGuide.Login() end
    if FA.Cooldowns then FA.Cooldowns.Login() end
    if FA.Minimap then FA.Minimap.Login() end
    if FA.SetupOptions then FA.SetupOptions() end
  elseif FA.Ledger and FA.Ledger.Hears(event) then
    FA.Ledger.OnEvent(event, arg1, arg2, arg3)
  elseif event == "CONFIG_COMMIT_FAILED" then
    --[[ The commit is a cast, so the game can turn it down after CommitConfig said yes: what the addon staged is
         rolled back here. A commit of the window's own is the window's to report. ]]
    if FA.Talents.CommitFailed(arg1) then FA.Print("The game didn't apply the talents, so they were rolled back. Nothing was spent.") end
    if FA.Legacy.CommitFailed(arg1) then FA.Print("The game didn't apply the Legacy perks, so they were rolled back. Nothing was bought.") end
    FA.RefreshSoon()
  else
    if event == "TRAIT_CONFIG_UPDATED" then
      FA.Talents.Committed(arg1); FA.Legacy.Committed(arg1)
      if FA.StripFollow then FA.StripFollow() end
    end
    FA.RefreshSoon()
  end
end)
