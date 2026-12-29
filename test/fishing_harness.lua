-- The game as the Fishing part meets it: enough of its API to load the addon's spine and Fishing.lua and walk the
-- part through its states. test/fishing.py runs each scenario in a runtime of its own.
local now = 100
local frames, timers, printed = {}, {}, {}
strings = {}
function shown(text) for _, t in ipairs(strings) do if type(t.text) == 'string' and t.text:find(text, 1, true) then return t.text end end end
combat, channel = false, nil
cvars = { SoftTargetInteract = "0", SoftTargetInteractArc = "0", SoftTargetInteractRange = "10.000000",
          SoftTargetIconGameObject = "0", SoftTargetIconInteract = "1", ActionButtonUseKeyDown = "1",
          -- the sound settings the splash changes; Sound_EnablePetSounds is missing on purpose: a setting this game lacks
          Sound_EnableSoundWhenGameIsInBG = "0", Sound_EnableMusic = "1", Sound_EnableAmbience = "1", Sound_EnableDialog = "1", Sound_DialogVolume = "1",
          Sound_EnableEmoteSounds = "1", Sound_SFXVolume = "0.5", Sound_MasterVolume = "0.1" }
binding = nil
buffList = {}          -- { name=, expires=, tip= }
lureOnPole = false
-- items: id -> { name, loc, class, sub, lines, twoHand }
items = {
  [100] = { "Staff", "INVTYPE_2HWEAPON", 2, 10, {}, true },
  [110] = { "Mace", "INVTYPE_WEAPONMAINHAND", 2, 4, {} },
  [111] = { "Orb", "INVTYPE_HOLDABLE", 4, 0, {} },
  [200] = { "Helm", "INVTYPE_HEAD", 4, 1, {} },
  [300] = { "Gloves", "INVTYPE_HAND", 4, 1, {} },
  [900] = { "Arcanite Fishing Pole", "INVTYPE_2HWEAPON", 2, 20, { "Fishing Pole", "Equip: Increased Fishing +35." }, true },
  [901] = { "Lucky Fishing Hat", "INVTYPE_HEAD", 4, 1, { "Equip: Increased Fishing +5." } },
  [902] = { "Embersilk Mitts of the Elder", "INVTYPE_HAND", 4, 1, { "+2 Fishing" } },
  [903] = { "Plain Gloves", "INVTYPE_HAND", 4, 1, {} },
  [6532] = { "Bright Baubles", "", 0, 0, {} },
  [13930] = { "Filet of Redgill", "", 0, 0, {} },
  [6358] = { "Oily Blackmouth", "", 7, 0, {} },
}
inv = {}               -- slot -> id
bags = { [0] = {}, {}, {}, {}, {} }   -- bag -> slot -> id (16 slots each)
cursor = nil
loot = {}
refuseOffhandWithTwoHand = true

-- Frames and what is drawn on them keep their place, size, texture and colour, for test/draw.py to make a picture of.
kids = {}             -- every frame, texture, line and text, in the order made
local function obj(name, kind, parent, layer, sub)
  local o = { scripts = {}, heard = {}, shown = true, name = name, kind = kind, parent = parent, layer = layer, sub = sub, points = {}, masks = {}, alpha = 1 }
  kids[#kids + 1] = o
  local methods = {
    SetScript = function(self, n, f) self.scripts[n] = f end,
    GetScript = function(self, n) return self.scripts[n] end,
    HookScript = function(self, n, f) local old = self.scripts[n]; self.scripts[n] = function(...) if old then old(...) end; f(...) end end,
    Show = function(self) local was = self.shown; self.shown = true; if not was and self.scripts.OnShow then self.scripts.OnShow(self) end end,
    -- as in the game: a frame is one level above its parent, and its children move with it
    GetFrameLevel = function(self) return rawget(self, "level") or 0 end,
    SetFrameLevel = function(self, n)
      local by = n - (rawget(self, "level") or 0)
      self.level = n
      for _, k in ipairs(kids) do if k.kind == "frame" and rawget(k, "parent") == self then k:SetFrameLevel(k:GetFrameLevel() + by) end end
    end,
    Hide = function(self) self.shown = false; if self.scripts.OnHide then self.scripts.OnHide(self) end end,
    IsShown = function(self) return self.shown end,
    GetStringWidth = function() return 40 end,
    NumLines = function() return 0 end,
    GetPoint = function() return "CENTER", nil, "CENTER", 0, 0 end,
    SetText = function(self, t) self.text = t end,
    GetText = function(self) return self.text end,
    SetAttribute = function(self, k, v) self[k] = v end,
    CreateFontString = function(self, _, layer) local t = obj(nil, "text", self, layer or "ARTWORK", 0); strings[#strings + 1] = t; return t end,
    CreateTexture = function(self, _, layer, _, sub) return obj(nil, "texture", self, layer or "ARTWORK", sub or 0) end,
    CreateMaskTexture = function(self) return obj(nil, "mask", self) end,
    CreateLine = function(self, _, layer, _, sub) return obj(nil, "line", self, layer or "ARTWORK", sub or 0) end,
    SetPoint = function(self, ...) self.points[#self.points + 1] = { n = select("#", ...), ... } end,
    ClearAllPoints = function(self) self.points = {} end,
    SetAllPoints = function(self, to) self.points = { { n = 1, all = to or self.parent or false } } end,
    SetSize = function(self, w, h) self.w, self.h = w, h end,
    SetWidth = function(self, w) self.w = w end,
    SetHeight = function(self, h) self.h = h end,
    SetShown = function(self, v) if v then self:Show() else self:Hide() end end,
    SetTexture = function(self, t) self.texture, self.solid = t, nil end,
    SetColorTexture = function(self, r, g, b, a) self.solid = { r, g, b, a or 1 } end,
    SetVertexColor = function(self, r, g, b, a) self.colour = { r, g, b, a or 1 } end,
    SetTextColor = function(self, r, g, b, a) self.colour = { r, g, b, a or 1 } end,
    SetAlpha = function(self, a) self.alpha = a end,
    SetRotation = function(self, a) self.rotation = a end,
    SetTexCoord = function(self, l, r, t, b) self.coord = { l, r, t, b } end,
    AddMaskTexture = function(self, m) self.masks[#self.masks + 1] = m end,
    SetFont = function(self, file, size) self.font, self.size = file, size; return true end,
    SetJustifyH = function(self, j) self.justify = j end,
    SetStartPoint = function(self, _, _, x, y) self.from = { x, y } end,
    SetEndPoint = function(self, _, _, x, y) self.to = { x, y } end,
    SetSnapToPixelGrid = function(self, v) self.snap = v end,
    SetThickness = function(self, t) self.thick = t end,
    SetClipsChildren = function(self, v) self.clips = v end,
    GetEffectiveScale = function() return 1 end,
    RegisterEvent = function(self, e) self.heard[e] = true end,
    RegisterUnitEvent = function(self, e) self.heard[e] = true end,
    UnregisterEvent = function(self, e) self.heard[e] = nil end,
    UnregisterAllEvents = function(self) for e in pairs(self.heard) do self.heard[e] = nil end end,
    AddMessage = function() end,
  }
  return setmetatable(o, { __index = function(_, k) return methods[k] or function() end end })
end
function CreateFrame(_, name, parent) local f = obj(name, "frame", parent); f.level = (parent and rawget(parent, "level") or 0) + 1; frames[#frames + 1] = f; if name then _G[name] = f end return f end
UIParent, WorldFrame, GameTooltip, UIErrorsFrame = obj(), obj(), obj(), obj()
DEFAULT_CHAT_FRAME = { AddMessage = function(_, text) printed[#printed + 1] = tostring(text) end }
standalone = false     -- whether the addon the part began as is loaded too
C_AddOns = { IsAddOnLoaded = function(name) return name == "ForeverArmouryFishing" and standalone end }
function UnitClass() return "Priest", "PRIEST" end
function hooksecurefunc(a, b, c)
  if type(a) == "table" then local old = a[b]; a[b] = function(...) local r = { old(...) }; c(...); return unpack(r) end
  else local old = _G[a]; _G[a] = function(...) local r = { old(...) }; b(...); return unpack(r) end end
end
function print(...) local t = {}; for i = 1, select("#", ...) do t[i] = tostring(select(i, ...)) end; printed[#printed + 1] = table.concat(t, " ") end
function GetTime() return now end
function GetCursorPosition() return 500, 400 end
tipLines = {}         -- the tooltip's lines, since it was last given an owner
GameTooltip.SetOwner = function() tipLines = {} end
GameTooltip.AddLine = function(_, t) tipLines[#tipLines + 1] = tostring(t) end
GameTooltip.AddDoubleLine = function(_, a, b) tipLines[#tipLines + 1] = tostring(a) .. ": " .. tostring(b) end
GameTooltip.SetText = function(_, t) tipLines[#tipLines + 1] = tostring(t) end
GameTooltip.SetHyperlink = function(_, t) tipLines[#tipLines + 1] = t end
function tipText() return table.concat(tipLines, "\n") end
function InCombatLockdown() return combat end
C_Timer = { After = function(d, f) timers[#timers + 1] = { at = now + d, f = f } end }
C_CVar = { GetCVar = function(n) return cvars[n] end, SetCVar = function(n, v) cvars[n] = tostring(v) end }
C_Spell = { GetSpellName = function(id) return id == 7620 and "Fishing" or ("spell" .. id) end }
C_Secrets = { ShouldAurasBeSecret = function() return combat end }
C_UnitAuras = { GetAuraDataByIndex = function(_, i)
  if combat then error("Auras cannot be accessed when secret") end
  local b = buffList[i]; if b then return { name = b.name, expirationTime = b.expires } end end }
C_TooltipInfo = {
  GetInventoryItem = function(_, slot) local it = items[inv[slot] or 0]; if not it then return nil end
    local l = { { leftText = it[1] } }; for _, t in ipairs(it[5]) do l[#l + 1] = { leftText = t } end
    if slot == 16 and lureOnPole then l[#l + 1] = { leftText = "Fishing Lure +75 (10 min)" } end
    return { lines = l } end,
  GetBagItem = function(bag, slot) local it = items[bags[bag][slot] or 0]; if not it then return nil end
    local l = { { leftText = it[1] } }; for _, t in ipairs(it[5]) do l[#l + 1] = { leftText = t } end
    return { lines = l } end,
  GetHyperlink = function(link) local it = items[tonumber(link:match("item:(%d+)"))]; if not it then return nil end
    local l = { { leftText = it[1] }, { leftText = "Item" } }; for _, t in ipairs(it[5]) do l[#l + 1] = { leftText = t } end
    return { lines = l } end,
  GetUnitBuff = function(_, i) local b = buffList[i]; if not b then return nil end
    return { lines = { { leftText = b.name }, { leftText = b.tip or "" } } } end,
}
C_Item = {
  GetItemInfoInstant = function(id) local it = items[id]; if it then return id, "", "", it[2], 1, it[3], it[4] end end,
  GetItemInfo = function(x) local id = tonumber(x) or tonumber(tostring(x):match("item:(%d+)"))
    if not id then for k, it in pairs(items) do if it[1] == x then id = k end end end
    local it = id and items[id]; if it then return it[1], "|Hitem:" .. id .. "|h[" .. it[1] .. "]|h", 1, 1, 1, "", "", 1, it[2], 134400, 25 end end,
  GetItemCount = function(id) local n = 0
    for b = 0, 4 do for s = 1, 16 do if bags[b][s] == id then n = n + 1 end end end
    for _, v in pairs(inv) do if v == id then n = n + 1 end end
    return n end,
}
C_Container = {
  GetContainerNumSlots = function() return 16 end,
  GetContainerItemID = function(b, s) return bags[b][s] end,
  PickupContainerItem = function(b, s) if bags[b][s] then cursor = { b, s } end end,
  UseContainerItem = function() end,
}
function GetCursorInfo() if cursor then return "item" end end
function CursorHasItem() return cursor ~= nil end
function ClearCursor() cursor = nil end
equipErrors = 0
-- A change of gear lands a moment after it is asked for, and one asked for while another is still
-- on its way replaces it: only the last of several asked for together takes.
pending = nil
local function land(p)
  local b, s, slot = p[1], p[2], p[3]
  local id = bags[b][s]
  if not id then return end
  if slot == 17 and refuseOffhandWithTwoHand and inv[16] and items[inv[16]][6] then equipErrors = equipErrors + 1 return end
  bags[b][s] = inv[slot]
  inv[slot] = id
  if slot == 16 and items[id][6] and inv[17] then       -- two hands: the off hand goes to a free bag slot
    for bb = 0, 4 do for ss = 1, 16 do if inv[17] and not bags[bb][ss] then bags[bb][ss] = inv[17]; inv[17] = nil end end end
  end
  fire("PLAYER_EQUIPMENT_CHANGED", slot)
end
function EquipCursorItem(slot)
  if not cursor then return end
  local p = { cursor[1], cursor[2], slot }
  cursor = nil
  if instantEquip then land(p) return end
  pending = p
  C_Timer.After(0.2, function() if pending == p then pending = nil; land(p) end end)
end
function GetInventoryItemID(_, slot) return inv[slot] end
function GetWeaponEnchantInfo() if lureOnPole then return true, 600000, 0, 265 end return false end
function GetProfessions() return nil, nil, nil, 1 end
function GetProfessionInfo() return "Fishing", 1, 300, 300, 0, 0, 356, 0 end
function UnitLevel() return 60 end
function UnitChannelInfo() return channel end
-- the sounds playing: handle -> { kit, channel }; loops on until StopSound
playing, lastHandle = {}, 0
function PlaySound(kit, channel) lastHandle = lastHandle + 1; playing[lastHandle] = { kit, channel }; return true, lastHandle end
-- the addon's own files, played once each; none is found while noFiles is set
files, noFiles = {}, false
function PlaySoundFile(path, channel)
  if noFiles then return nil end
  files[#files + 1] = { path = path, channel = channel, at = now }
  lastHandle = lastHandle + 1
  return true, lastHandle
end
function StopSound(h) playing[h] = nil end
C_Sound = { IsPlaying = function(h) return playing[h] ~= nil end }
-- the water heard now: its kits, joined
function water()
  local t = {}
  for _, p in pairs(playing) do if p[2] == "Dialog" then t[#t + 1] = p[1] end end
  return table.concat(t, ",")
end
-- the key that is bound (boundKey) and what it does (binding); the game refuses a binding made in a fight: counted in blocked
boundKey, blocked = nil, 0
function SetOverrideBinding(_, _, key, action) if combat then blocked = blocked + 1 return end binding, boundKey = action, key end
function SetOverrideBindingClick(_, _, key, btn) if combat then blocked = blocked + 1 return end binding, boundKey = btn, key end
function ClearOverrideBindings() binding, boundKey = nil, nil end
function IsAltKeyDown() end function IsControlKeyDown() end function IsShiftKeyDown() end
function GetNumLootItems() return #loot end
function GetLootSlotLink(i) return "|Hitem:" .. loot[i][1] .. "|h[" .. items[loot[i][1]][1] .. "]|h" end
function GetLootSlotInfo(i) return 134400, items[loot[i][1]][1], loot[i][2] end
looted = 0           -- how many slots were looted for you
function LootSlot() looted = looted + 1 end
function IsFishingLoot() return fishingLoot end
function GetLootSourceInfo() return "GameObject-0-1" end
function GetCoinTextureString(c) return c .. "c" end
function GetItemIcon(id) return "icon" .. id end
-- a frame by the text on it, colour codes left out (the window's buttons have no names)
function plain(t) return (tostring(t or ""):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
function speakerButton() for _, f in ipairs(frames) do if rawget(f, "waves") then return f end end end
function button(prefix) for _, f in ipairs(frames) do if f.scripts.OnClick and plain(f.text):sub(1, #prefix) == prefix then return f end end end
prices = { [6358] = 500 }
Auctionator = { API = { v1 = { GetAuctionPriceByItemLink = function(_, link) return prices[tonumber(link:match("item:(%d+)"))] end } } }
SlashCmdList = {}

-- driving it
function advance(sec, frame)        -- frame: how long each is, a tenth of a second if not said
  frame = frame or 0.1
  local steps = math.floor(sec / frame + 0.5)
  for _ = 1, steps do
    now = now + frame
    local due = {}
    for i = #timers, 1, -1 do if timers[i].at <= now then due[#due + 1] = table.remove(timers, i) end end
    table.sort(due, function(a, b) return a.at < b.at end)
    for _, t in ipairs(due) do t.f() end
    for _, f in ipairs(frames) do if f.scripts.OnUpdate and f.shown then f.scripts.OnUpdate(f, frame) end end   -- the game leaves hidden ones be
  end
end
function fire(e, ...)
  for _, f in ipairs(frames) do if f.scripts.OnEvent and f.heard[e] then f.scripts.OnEvent(f, e, ...) end end
end
function slash(msg) SlashCmdList.FOREVERARMOURY("fishing " .. msg) end
function hears(e) for _, f in ipairs(frames) do if f.heard[e] then return true end end return false end
function press(name)
  local b = _G[name]
  for _, f in ipairs({ b.scripts.PreClick or b.scripts.OnClick or false, b.scripts.PostClick or false }) do
    if f then f(b, "LeftButton", true); f(b, "LeftButton", false) end
  end
end
function lastSaid() return printed[#printed] or "" end
function allSaid() return table.concat(printed, "\n") end
function equipFromBag(id, slot)       -- the player doing it by hand
  for b = 0, 4 do for s = 1, 16 do if bags[b][s] == id then cursor = { b, s }; EquipCursorItem(slot); return end end end
  error("not in bags: " .. id)
end
function swapEvents() advance(4) end

-- the calendar and where you are: CLOCK is the day's start (a Saturday at noon UTC), moved on by the game's clock
CLOCK = 1765627200
function time() return CLOCK + math.floor(now) end
function date(fmt, t) return os.date("!" .. (fmt or "%c"), t or time()) end
ZONE, SUBZONE = "Azshara", "Bay of Storms"
function GetRealZoneText() return ZONE end
function GetZoneText() return ZONE end
function GetSubZoneText() return SUBZONE end

-- the Legacy trees: perkRank[node] the account's rank; each perk's tooltip says its chance at a rank (perkPer[node] a rank)
perkRank, perkPer = { [110289] = 5, [110293] = 2 }, { [110289] = 6, [110293] = 25 }
C_Traits = {
  GetConfigIDByTreeID = function(tree) if tree == 1187 then return 77 end end,
  GetNodeInfo = function(config, node) if config ~= 77 or not perkRank[node] then return nil end
    return { ranksPurchased = perkRank[node], maxRanks = node == 110289 and 5 or 2, entryIDs = { node * 10 } } end,
}
C_TooltipInfo.GetTraitEntry = function(entry, rank)
  local node = math.floor(entry / 10)
  return { lines = { { leftText = "Perk" }, { leftText = ("A %d%% chance to do it."):format(perkPer[node] * rank) } } }
end
-- the Cooking window: cookbook = { { recipe, name, learned, out, outN, reagents = { { id, n }, ... } }, ... }
cookbook, tradeSkill = {}, nil
C_TradeSkillUI = {
  GetBaseProfessionInfo = function() return tradeSkill and { professionID = tradeSkill } end,
  GetAllRecipeIDs = function() local t = {}; for i, r in ipairs(cookbook) do t[i] = r.recipe end; return t end,
  GetRecipeInfo = function(id) for _, r in ipairs(cookbook) do if r.recipe == id then return { name = r.name, learned = r.learned } end end end,
  GetRecipeSchematic = function(id) for _, r in ipairs(cookbook) do if r.recipe == id then
    local slots = {}
    for i, g in ipairs(r.reagents) do slots[i] = { reagents = { { itemID = g[1] } }, quantityRequired = g[2], required = true, reagentType = 1 } end
    return { outputItemID = r.out, quantityMin = r.outN or 1, reagentSlotSchematics = slots } end end end,
}

-- spells' cast times (castTimes[id] ms) and the cast now going (casting = { from, to } ms)
castTimes, casting = {}, nil
C_Spell.GetSpellInfo = function(id) if castTimes[id] then return { castTime = castTimes[id] } end end
function UnitCastingInfo() if casting then return "Cook", "", 0, casting[1], casting[2] end end
