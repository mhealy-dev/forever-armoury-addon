--[[ Fishing: one key for fishing, and a window that counts the catch and times the session. A part of its own
     (FA.PartOn("fishing")), off until it is turned on: /fa fishing on, or the options page.

     With a fishing pole on and out of a fight, each press of the fishing key does one thing, the first that applies:
       1. line is out            -> pick up the bobber
       2. no Well Fed buff       -> eat fishing food (15 minutes, so it goes before the 5 minute lure)
       3. pole has no lure       -> put a lure on
       4. otherwise              -> cast Fishing
     Every action is a key press of the player's own; the part only decides what the next press does.

     Nothing in this file acts when it is loaded. boot() holds the whole part: it is run the first time the part is
     on, and what it builds (the key's buttons, the window, the event frame) is then turned on and off with the
     switch. Off, the part hears no event, binds no key and draws nothing; the hooks it could not take back
     (hooksecurefunc) return at once.

     Saved in ForeverArmouryDB.fishing, for the account: the key, the lure, food and gloves settings, the window's
     place, the session, and the game settings and gear it changed and has yet to put back.

     It began as an addon of its own, ForeverArmouryFishing. While that addon is loaded this part stays off, so the
     two don't both take the key, and its saved variables are copied here at each login. ]]

local ADDON, FA = ...
local Fishing = {}
FA.Fishing = Fishing

local STANDALONE = "ForeverArmouryFishing"

local function out(text)
  local chat = DEFAULT_CHAT_FRAME or ChatFrame1
  chat:AddMessage(tostring(text))
end
local function say(msg) out("|cffffd100Forever Armoury|r |cff66c2ffFishing:|r " .. msg) end

local function cvarGet(n) return (C_CVar and C_CVar.GetCVar and C_CVar.GetCVar(n)) or (GetCVar and GetCVar(n)) end
-- "10" and "10.000000" are the same setting
local function cvarSame(a, b)
  return a == b or (tonumber(a) ~= nil and tonumber(a) == tonumber(b))
end
-- true when the setting now has the value
local function cvarSet(n, v)
  if v == nil or cvarGet(n) == nil then return false end
  if C_CVar and C_CVar.SetCVar then pcall(C_CVar.SetCVar, n, tostring(v)) else pcall(SetCVar, n, tostring(v)) end
  return cvarSame(cvarGet(n), tostring(v))
end
local function deepCopy(t)
  if type(t) ~= "table" then return t end
  local copy = {}
  for k, v in pairs(t) do copy[k] = deepCopy(v) end
  return copy
end

--[[ The whole part. Run once, the first time the part is on; answers what turns it on and off and its command. ]]
local function boot()
  if type(FA.db.fishing) ~= "table" then FA.db.fishing = {} end
  local DB = FA.db.fishing

  local DEFAULTS = {
    enabled = true, key = "",      -- no key until you choose one: the part binds nothing on its own word
    lure = "auto",      -- "auto", "off" or an item id
    food = "auto",      -- "auto", "off" or an item id
    autoLoot = true, shown = true,
    gear = true,        -- put the fishing gear on when the pole goes on, and your own back when it comes off
    gloves = "auto",    -- "auto" (the pair with the most Fishing), "off" or an item id
    splash = true,      -- while the pole is on: the bobber heard with the game in the background, other sounds down
    water = true,       -- a sound while the line is out: the reel's clicks, or water (see water.kits)
    lineSound = "reel", waterLevel = 0.5,
    look = "waterline",  -- the window: "waterline" (Waterline.lua) or "classic", the one before it, built below
    log = {},           -- the fishing log: a line a day, place and skill (see logLine)
    -- total: everything the line brought in, clams and crates included; what is in them is not caught
    session = { state = "idle", elapsed = 0, casts = 0, catches = 0, away = 0, total = 0, fish = {} },
  }

  -- lures, best first: item id, Fishing skill needed to use it
  local LURES = { { 6533, 100 }, { 6532, 100 }, { 7307, 100 }, { 6530, 50 }, { 6811, 50 }, { 6529, 0 } }
  -- foods that give Fishing skill in WoW Forever (as Well Fed, for 15 minutes), best first: item id, level needed
  local FOODS = {
    { 8957, 45 },     -- Spinefin Halibut        +18
    { 13930, 35 },    -- Filet of Redgill        +18
    { 4594, 25 },     -- Rockscale Cod           +12
    { 4593, 15 },     -- Bristle Whisker Catfish +8
    { 5476, 5 },      -- Fillet of Frenzy        +5
    { 6316, 5 },      -- Loch Frenzy Delight     +3
  }
  local LURE_BONUS = { [263] = 25, [264] = 50, [265] = 75, [266] = 100 }   -- by the pole's lure enchant
  local WELL_FED = "Well Fed"
  local EATING = "Food"           -- the buff you have while you sit and eat
  local EAT_SECONDS = 10          -- Well Fed comes after 10 seconds of eating
  local EAT_GRACE = 3             -- after the press, how long the eating buff has to show up (once it has been seen at all)

  local function spellName(id)
    return (C_Spell and C_Spell.GetSpellName and C_Spell.GetSpellName(id)) or (GetSpellInfo and GetSpellInfo(id))
  end
  local FISHING = spellName(7620) or "Fishing"
  local ESCAPED = ERR_FISH_ESCAPED or "Your fish got away!"

  ------------------------------------------------------------------------
  -- game helpers
  ------------------------------------------------------------------------
  local function itemCount(id)
    return (C_Item and C_Item.GetItemCount and C_Item.GetItemCount(id)) or (GetItemCount and GetItemCount(id)) or 0
  end
  local function itemInstant(id)
    if C_Item and C_Item.GetItemInfoInstant then return C_Item.GetItemInfoInstant(id) end
    if GetItemInfoInstant then return GetItemInfoInstant(id) end
  end
  local function itemName(id)
    local n = (C_Item and C_Item.GetItemInfo and C_Item.GetItemInfo(id)) or (GetItemInfo and GetItemInfo(id))
    return n or ("item " .. id)
  end
  local function hasPole()
    local id = GetInventoryItemID("player", 16)
    if not id then return false end
    local _, _, _, _, _, class, sub = itemInstant(id)
    return class == 2 and sub == 20
  end
  local function lureOn() return GetWeaponEnchantInfo() == true end
  -- Your buffs. In a fight (and wherever else the game keeps auras secret) an addon may not read
  -- them, and trying raises an error: there the last reading is used instead.
  local function aurasReadable()
    if InCombatLockdown() then return false end
    if C_Secrets and C_Secrets.ShouldAurasBeSecret then
      local ok, secret = pcall(C_Secrets.ShouldAurasBeSecret)
      if not ok or secret then return false end
    end
    return true
  end
  local buffCache, buffCacheAt = { byName = {}, n = 0 }, -1
  local function buffs()
    local now = GetTime()
    if now - buffCacheAt < 0.3 or not aurasReadable() then return buffCache end
    local fresh = { byName = {}, n = 0 }     -- name -> when it runs out (0: it doesn't), and how many there are
    local ok = pcall(function()
      for i = 1, 40 do
        local n, expires
        if C_UnitAuras and C_UnitAuras.GetAuraDataByIndex then
          local a = C_UnitAuras.GetAuraDataByIndex("player", i, "HELPFUL")
          if a then n, expires = a.name, a.expirationTime end
        elseif UnitBuff then
          local _
          n, _, _, _, _, expires = UnitBuff("player", i)
        end
        if not n then break end
        fresh.byName[n] = type(expires) == "number" and expires or 0
        fresh.n = i
      end
    end)
    if ok then buffCache, buffCacheAt = fresh, now end
    return buffCache
  end
  local function hasBuff(name) return buffs().byName[name] ~= nil end
  -- seconds a buff of yours has left; nil when you don't have it
  local function buffLeft(name)
    local expires = buffs().byName[name]
    if expires == nil then return nil end
    return expires > 0 and math.max(0, expires - GetTime()) or 0
  end
  local function fishingSkill()
    -- this client lists professions the newer way; the skill list is the older clients' way
    if GetProfessions and GetProfessionInfo then
      local _, _, _, fish = GetProfessions()
      if fish then
        local _, _, rank, _, _, _, _, bonus = GetProfessionInfo(fish)
        if type(rank) == "number" then return rank, type(bonus) == "number" and bonus or 0 end
      end
    end
    if not (GetNumSkillLines and GetSkillLineInfo) then return nil end
    for i = 1, GetNumSkillLines() do
      local name, _, _, rank, _, bonus = GetSkillLineInfo(i)
      if name == FISHING then return rank, bonus or 0 end
    end
  end

  -- What gear, the lure and buffs add to Fishing. The game's own bonus number is 0 on this client,
  -- so it is read from the tooltips: "Equip: Increased Fishing +35.", "Fishing Lure (+75 Fishing Skill)",
  -- "... gain 18 Fishing Skill".
  local scanTip
  local function tooltipLines(kind, a, b)
    if C_TooltipInfo then
      local data
      if kind == "inv" and C_TooltipInfo.GetInventoryItem then data = C_TooltipInfo.GetInventoryItem("player", a)
      elseif kind == "bag" and C_TooltipInfo.GetBagItem then data = C_TooltipInfo.GetBagItem(a, b)
      elseif kind == "link" and C_TooltipInfo.GetHyperlink then data = C_TooltipInfo.GetHyperlink(a)
      elseif kind == "buff" and C_TooltipInfo.GetUnitBuff then data = C_TooltipInfo.GetUnitBuff("player", a) end
      if data and data.lines then
        local out = {}
        for _, l in ipairs(data.lines) do out[#out + 1] = l.leftText end
        return out
      end
    end
    scanTip = scanTip or CreateFrame("GameTooltip", "ForeverArmouryFishingScan", nil, "GameTooltipTemplate")
    scanTip:SetOwner(WorldFrame, "ANCHOR_NONE"); scanTip:ClearLines()
    if kind == "inv" then scanTip:SetInventoryItem("player", a)
    elseif kind == "bag" then scanTip:SetBagItem(a, b)
    elseif kind == "link" then scanTip:SetHyperlink(a)
    else scanTip:SetUnitBuff("player", a) end
    local out = {}
    for i = 1, scanTip:NumLines() do
      local fs = _G["ForeverArmouryFishingScanTextLeft" .. i]
      out[#out + 1] = fs and fs:GetText()
    end
    return out
  end
  local function fishingLines(kind, a, b)
    local ok, lines = pcall(tooltipLines, kind, a, b)
    local out = {}
    if ok and type(lines) == "table" then
      for _, t in ipairs(lines) do
        if type(t) == "string" and t:find(FISHING, 1, true) and not t:find("^Requires") then out[#out + 1] = t end
      end
    end
    return out
  end
  local bonusAt, bonusWas = 0, nil
  local function fishingBonuses()
    local now = GetTime()
    if bonusWas and now - bonusAt < 1 then return bonusWas end
    local gear, lure, buffs_ = 0, 0, 0
    for slot = 1, 19 do
      if GetInventoryItemID("player", slot) then
        for _, t in ipairs(fishingLines("inv", slot)) do
          if t:find("Lure", 1, true) then
            if slot == 16 then lure = tonumber(t:match("(%d+)")) or 0 end    -- the lure on the pole
          else
            gear = gear + (tonumber(t:match("%+%s*(%d+)")) or 0)
          end
        end
      end
    end
    if lureOn() then
      local _, _, _, enchant = GetWeaponEnchantInfo()
      lure = LURE_BONUS[enchant or 0] or lure
    else
      lure = 0
    end
    if aurasReadable() then
      for i = 1, buffs().n do
        for _, t in ipairs(fishingLines("buff", i)) do
          buffs_ = buffs_ + (tonumber(t:match("(%d+)")) or 0)
          break
        end
      end
    elseif bonusWas then
      buffs_ = bonusWas.buffs       -- can't be read now: as it last was
    end
    bonusAt, bonusWas = now, { gear = gear, lure = lure, buffs = buffs_ }
    return bonusWas
  end

  -- A hat and boots that add to Fishing, worn now: by their tooltips, or by name for the known ones, whose tooltip may not
  -- be there yet. Asked at every move of the figure, so each piece is read once, and one that said nothing every 5 seconds.
  do
    local KNOWN = { [7996] = true, [19972] = true, [259846] = true, [276272] = true, [19969] = true }
    local wornSlot = { [1] = {}, [8] = {} }
    local function wornFor(slot)
      local id, w, now = GetInventoryItemID("player", slot), wornSlot[slot], GetTime()
      if id ~= w.id or not w.yes and now - (w.at or 0) > 5 then
        w.id, w.at, w.yes = id, now, id and KNOWN[id] or false
        if id and not w.yes then
          for _, t in ipairs(fishingLines("inv", slot)) do if t:match("%+%s*%d") then w.yes = true end end
        end
      end
      return w.yes
    end
    if FA.Waterline then
      FA.Waterline.worn = function() return wornFor(1), wornFor(8) end
      FA.Waterline.pole = function() return GetInventoryItemID("player", 16) end
      FA.Waterline.rod = function() return GetInventoryItemID("player", 18) == 5198 end      -- a wand
    end
  end

  local skipLure, skipFood = false, false   -- given up on for now (it kept failing)
  local function pickLure()
    if DB.lure == "off" or skipLure then return nil end
    if type(DB.lure) == "number" then return itemCount(DB.lure) > 0 and DB.lure or nil end
    local skill = fishingSkill()
    for _, l in ipairs(LURES) do
      if itemCount(l[1]) > 0 and (not skill or skill >= l[2]) then return l[1] end
    end
  end
  local function pickFood()
    if DB.food == "off" or skipFood then return nil end
    if type(DB.food) == "number" then return itemCount(DB.food) > 0 and DB.food or nil end
    local level = UnitLevel("player") or 60
    for _, f in ipairs(FOODS) do
      if itemCount(f[1]) > 0 and level >= f[2] then return f[1] end
    end
  end

  ------------------------------------------------------------------------
  -- the key
  ------------------------------------------------------------------------
  local owner = CreateFrame("Frame", "ForeverArmouryFishingBinds", UIParent)
  local function secureButton(name)
    local b = CreateFrame("Button", name, UIParent, "SecureActionButtonTemplate")
    b:RegisterForClicks("AnyUp", "AnyDown")
    return b
  end
  local castBtn = secureButton("ForeverArmouryFishingCast")
  castBtn:SetAttribute("type", "spell")
  castBtn:SetAttribute("spell", FISHING)
  local lureBtn = secureButton("ForeverArmouryFishingLure")
  lureBtn:SetAttribute("type", "macro")
  local foodBtn = secureButton("ForeverArmouryFishingFood")
  foodBtn:SetAttribute("type", "macro")
  local waitBtn = CreateFrame("Button", "ForeverArmouryFishingWait", UIParent)   -- does nothing: the key while you eat

  local on = false             -- the part's switch, as last told: off, nothing below acts
  local channeling = false
  local eatPressedAt           -- a meal is on: when the key ate (nil: not eating)
  local eatStartedAt           -- when the eating buff showed up
  local eatSeenAt              -- when the eating buff was last seen
  local applying = false       -- a lure is going on

  -- A sound when a lure or a meal starts and another when it is done, on the Master channel so they
  -- are heard whatever the effects and music volumes are.
  -- Quiet interface sounds, none of them one the game uses for whispers or alerts.
  local SOUNDS = { bag = 862, click = 856, ping = 3175, coin = 120, quest = 878, auction = 5274, ready = 8960 }
  local CUES = { start = "bag", done = "ping" }
  local function cue(kind)
    if not (DB and DB.sound ~= false and PlaySound) then return end
    local name = DB.cues and DB.cues[kind] or CUES[kind]
    pcall(PlaySound, SOUNDS[name] or SOUNDS[CUES[kind]], "Master")
  end
  local mode                   -- what the key does now: "bobber", "lure", "food", "wait", "cast" or nil
  local modeItem, lastFood     -- the lure or food the key uses now, and the food eaten last (for "wait")
  local refresh                -- asks for the window to be redrawn, set further down
  local gearToggle             -- the Gear button, set further down

  -- The key picks up the bobber with "interact with target", which only reaches objects the game
  -- soft-targets. The game's defaults have that off (SoftTargetInteract 0), only straight ahead
  -- (Arc 0) and only out to 10 yards, and a bobber lands further out than that. So while the line is
  -- out these are turned on, and your own settings are put back when it comes in.
  -- Your settings are kept in the saved variables, not just in memory, so that after a crash or a
  -- disconnect mid-cast they are put back at the next login. Some of these settings can't be changed
  -- in a fight: then they go back when the fight ends.
  local SOFT = { SoftTargetInteract = 3, SoftTargetInteractArc = 2, SoftTargetInteractRange = 30,
                 SoftTargetIconGameObject = 1, SoftTargetIconInteract = 1 }
  local function softTarget(on)
    if not DB then return end
    if on then
      if InCombatLockdown() then return end
      if not DB.savedCVars then
        DB.savedCVars = {}
        for n in pairs(SOFT) do DB.savedCVars[n] = cvarGet(n) end
      end
      for n, v in pairs(SOFT) do cvarSet(n, v) end
    elseif DB.savedCVars then
      if InCombatLockdown() then return end    -- PLAYER_REGEN_ENABLED tries again
      local all = true
      for n, v in pairs(DB.savedCVars) do
        if not cvarSet(n, v) then all = false end
      end
      if all then DB.savedCVars = nil end      -- otherwise kept, to try again later
    end
  end

  -- The splash: while a pole is on, the game keeps playing sound when another window is in front, and music,
  -- ambience, voices, emotes and pets go quiet so the bobber's splash stands out; effects go to full. With a volume
  -- chosen (/fa fishing splash volume), the master volume goes there too. Your own settings are kept in the saved
  -- variables, like the soft-target ones, and put back when the pole comes off, at logout and at the next login
  -- after a crash. A setting this game doesn't have is left alone.
  local SPLASH = { Sound_EnableSoundWhenGameIsInBG = 1, Sound_EnableMusic = 0, Sound_EnableAmbience = 0,
                   Sound_EnableDialog = 0, Sound_EnableEmoteSounds = 0, Sound_EnablePetSounds = 0, Sound_SFXVolume = 1 }
  -- The water (below) plays on the voices' channel, the one with a volume of its own that nothing else uses at the
  -- water's edge: with it on that channel is on, at the water's volume, whether or not the splash is.
  local water = {}            -- the water's sounds and functions, one table: a function holds 200 locals at most
  function water.want()
    local want = {}
    if DB.splash then
      for n, v in pairs(SPLASH) do want[n] = v end
      if DB.splashVolume then want.Sound_MasterVolume = DB.splashVolume end
    end
    if DB.water then
      want.Sound_EnableSoundWhenGameIsInBG = 1
      want.Sound_EnableDialog = 1
      want.Sound_DialogVolume = DB.waterLevel
    end
    return want
  end
  local function splash(on)
    if not DB then return end
    if on and (DB.splash or DB.water) then
      DB.savedSound = DB.savedSound or {}
      local want = water.want()
      for n, v in pairs(DB.savedSound) do      -- what is no longer wanted (the splash or the water turned off) goes back
        if want[n] == nil and cvarSet(n, v) then DB.savedSound[n] = nil end
      end
      for n, v in pairs(want) do
        if DB.savedSound[n] == nil then DB.savedSound[n] = cvarGet(n) end
        cvarSet(n, v)
      end
    elseif DB.savedSound then
      local all = true
      for n, v in pairs(DB.savedSound) do
        if not cvarSet(n, v) then all = false end
      end
      if all then DB.savedSound = nil end      -- otherwise kept, to try again later
    end
  end

  -- At each cast, with the splash on and a pole on: any of its settings put back since (by the game at a login, the
  -- options, another addon) are made the splash's again. Yours, kept when it started, stay as they were kept.
  local function splashKeep()
    if not (DB and (DB.splash or DB.water) and hasPole()) then return end
    for n, v in pairs(water.want()) do
      local now = cvarGet(n)
      if now ~= nil and not cvarSame(now, tostring(v)) then splash(true); return end
    end
  end

  -- The splash switched on or off (the window's speaker button and /fa fishing splash on | off).
  local speaker               -- the window's speaker button, set further down
  local function setSplash(v)
    DB.splash = v and true or false
    splash(hasPole())
    say("splash " .. (DB.splash and "on: with a pole on, the bobber is heard with the game in the background and other sounds go quiet." or "off: your sound settings are as you had them."))
    if speaker then speaker.draw() end
  end

  -- The line's sound, heard from the cast until the line comes in, so that with your eyes elsewhere you know by ear
  -- whether you are fishing: the reel, a few soft clicks about once a second with a longer pause now and then (a
  -- recording of a real one, CC0: tools/reel_sound.py), or one of the game's water loops. The game repeats those by itself; once a second the
  -- window's driver looks whether it is still heard and starts it again if not. The lake is the quiet one, a soft
  -- lapping some 12 dB under the river; the river is steady and loud.
  water.kits = { river = 1113, stream = 1112, lake = 1111, sea = 1114 }
  water.reels = 6             -- Sounds/flyreel1.mp3 ... flyreel6.mp3
  function water.stop(fade)
    water.turning = nil
    if water.handle and StopSound then pcall(StopSound, water.handle, fade or 400) end
    water.handle = nil
  end
  function water.sync()
    if not (DB and PlaySound) then return end
    if not ((on and channeling and DB.water) or water.sample) then water.stop(); return end
    if not water.kits[DB.lineSound] then      -- the reel
      if not water.turning then
        water.turning = {}
        water.reel(water.turning, 0.6)         -- after the cast's own sound
      end
      return
    end
    if water.handle then
      if not (C_Sound and C_Sound.IsPlaying) then return end
      local ok, playing = pcall(C_Sound.IsPlaying, water.handle)
      if not ok or playing then return end
      water.stop(0)
    end
    local ok, will, handle = pcall(PlaySound, water.kits[DB.lineSound], "Dialog")
    water.handle = ok and will and handle or nil
  end
  -- The reel turned after `wait` seconds and again and again, until `turning` is no longer the one at work. Never the
  -- same turn twice running.
  function water.reel(turning, wait)
    C_Timer.After(wait, function()
      if water.turning ~= turning then return end
      local n = math.random(water.reels - 1)
      if n >= (water.lastReel or water.reels) then n = n + 1 end
      water.lastReel = n
      local ok, will, handle = pcall(PlaySoundFile, "Interface\\AddOns\\" .. ADDON .. "\\Sounds\\flyreel" .. n .. ".mp3", "Dialog")
      water.handle = ok and will and handle or nil
      if not (ok and will) and not water.missingSaid then
        water.missingSaid = true
        say("the reel's sound couldn't be played. Type /reload, or close the game and start it again if that doesn't bring it.")
      end
      water.reel(turning, math.random() < 0.25 and 2 + math.random() * 1.5 or 0.85 + math.random() * 0.4)
    end)
  end
  function water.set(v)
    DB.water = v and true or false
    splash(hasPole())
    water.sync()
    say("line sound " .. (DB.water and "on: heard while your line is out, quiet when it comes in." or "off."))
    if speaker then speaker.draw() end
  end
  -- A few seconds of the chosen sound, to pick by ear.
  function water.try()
    water.stop(0)
    local mine = {}
    water.sample = mine
    water.sync()
    C_Timer.After(5, function() if water.sample == mine then water.sample = nil; water.sync() end end)
  end

  -- The meal is followed by its buffs: the key waits while the eating buff is on and Well Fed hasn't
  -- come yet. Well Fed ends the wait (casting then stops the eating, which no longer matters). The
  -- eating buff gone without Well Fed means you stood up or moved: the next press eats again. A food
  -- that was eaten the full 10 seconds and gave no Well Fed, or that never went down, counts against it.
  -- Until the eating buff has been seen once under the name above, a meal with no such buff is not
  -- taken for one that never went down: it gets the full 10 seconds, and Well Fed alone decides.
  local foodTries = 0
  local function foodFailed()
    foodTries = foodTries + 1
    if foodTries >= 2 then
      skipFood = true
      say("no Well Fed buff after eating twice, so the key leaves food alone. /fa fishing food auto to try again.")
    end
  end
  local function eatCheck()
    if not eatPressedAt then return end
    if not aurasReadable() then return end     -- the buffs can't be read now: nothing to go by
    local now = GetTime()
    if hasBuff(WELL_FED) then
      eatPressedAt, eatStartedAt, foodTries = nil, nil, 0
      cue("done")
    elseif hasBuff(EATING) then
      eatStartedAt = eatStartedAt or now
      eatSeenAt = now
      DB.eatingSeen = true
    elseif eatStartedAt then
      if eatSeenAt - eatStartedAt >= EAT_SECONDS + 1 then foodFailed() end   -- ate long enough for it
      eatPressedAt, eatStartedAt = nil, nil                                   -- otherwise only interrupted
    elseif now - eatPressedAt > (DB.eatingSeen and EAT_GRACE or EAT_SECONDS + 1) then
      foodFailed()                                                      -- never started eating
      eatPressedAt = nil
    end
  end

  local function update()
    if InCombatLockdown() then return end
    ClearOverrideBindings(owner)
    mode, modeItem = nil, nil
    local pole = hasPole()
    if water.campSync then water.campSync(pole) end
    if not on or not DB.enabled or DB.key == "" or not pole then
      -- no pole on, and the Cooking window up with something to do: the key cooks
      local cooks = water.campKey and water.campKey(pole)
      if cooks then SetOverrideBindingClick(owner, true, DB.key, cooks) end
      if refresh then refresh(true) end
      return
    end
    local key = DB.key
    eatCheck()
    if channeling then
      mode = "bobber"
      softTarget(true)      -- the bobber has to be the thing the interact key reaches
      SetOverrideBinding(owner, true, key, "INTERACTTARGET")
    else
      -- the meal first: Well Fed lasts 15 minutes and a lure 5, so a lure put on before the meal
      -- would wear off while you eat. The lure waits for the meal to end, too.
      local food = not eatPressedAt and not hasBuff(WELL_FED) and pickFood()
      local lure = not food and not eatPressedAt and not lureOn() and pickLure()
      if food then
        mode, modeItem, lastFood = "food", food, food
        foodBtn:SetAttribute("macrotext", "/use item:" .. food)
        SetOverrideBindingClick(owner, true, key, "ForeverArmouryFishingFood")
      elseif eatPressedAt then
        mode = "wait"
        SetOverrideBindingClick(owner, true, key, "ForeverArmouryFishingWait")
      elseif lure then
        mode, modeItem = "lure", lure
        lureBtn:SetAttribute("macrotext", "/use item:" .. lure .. "\n/use 16")
        SetOverrideBindingClick(owner, true, key, "ForeverArmouryFishingLure")
      else
        mode = "cast"
        SetOverrideBindingClick(owner, true, key, "ForeverArmouryFishingCast")
      end
    end
    if refresh then refresh(true) end
  end

  -- Actions happen on the key press. The buttons get a click when the key goes down and another when
  -- it comes up, and the game's own secure buttons act on the down one while "cast on key down"
  -- (ActionButtonUseKeyDown) is on, as it is by default. The scripts below only note the click that
  -- acts, so that the other one is ignored.
  local function actingClick(down)
    local keyDown = cvarGet("ActionButtonUseKeyDown")
    if keyDown == nil then return true end           -- an older client: the first click is the one
    return (down and true or false) == (keyDown ~= "0")
  end

  -- a lure that keeps failing (wrong skill, an error) must not hold the key for good
  local lureTries, lureAt = 0, 0
  lureBtn:SetScript("PreClick", function(_, _, down)
    if not actingClick(down) then return end
    local now = GetTime()
    if now - lureAt < 7 then return end       -- the same try: putting a lure on takes a few seconds
    lureAt = now
    lureTries = lureTries + 1
    if lureTries > 3 then
      skipLure = true
      say("the lure didn't go on after 3 tries, so the key leaves lures alone. /fa fishing lure auto to try again.")
      C_Timer.After(0, update)
    else
      applying, water.lureAt = true, GetTime()
      cue("start")
    end
  end)

  foodBtn:SetScript("PreClick", function(_, _, down)
    if not actingClick(down) or eatPressedAt then return end
    eatPressedAt, eatStartedAt = GetTime(), nil
    cue("start")
    C_Timer.After(0.1, update)
  end)

  local waitSaid = 0
  waitBtn:RegisterForClicks("AnyDown")
  waitBtn:SetScript("OnClick", function()
    local now = GetTime()
    if eatPressedAt and now - waitSaid > 3 then
      waitSaid = now
      local left = EAT_SECONDS - (now - (eatStartedAt or eatPressedAt))
      say(("eating, %d seconds to Well Fed."):format(math.max(0, math.ceil(left))))
    end
  end)

  ------------------------------------------------------------------------
  -- the session: catch and timer
  ------------------------------------------------------------------------
  local function S() return DB.session end

  local function sessionReset()
    DB.session = deepCopy(DEFAULTS.session)
  end

  local RECENT = 7        -- how many kinds of fish the icon row shows
  -- What a clam, a crate or a trunk caught this session holds counts as the session's too. The item
  -- just opened from the bags is noted, and loot that follows it within a few seconds is its contents.
  local openedName, openedAt = nil, 0
  local function noteOpened(bag, slot)
    if not on then return end
    local getID = (C_Container and C_Container.GetContainerItemID) or GetContainerItemID
    local ok, id = pcall(getID, bag, slot)
    if ok and id then openedName, openedAt = itemName(id), GetTime() end
  end
  if C_Container and C_Container.UseContainerItem then pcall(hooksecurefunc, C_Container, "UseContainerItem", noteOpened) end
  if UseContainerItem then pcall(hooksecurefunc, "UseContainerItem", noteOpened) end
  -- Is the loot now open what an item held? true and the item's name when it is one caught this
  -- session; true alone when the game says the loot is an item's and a pole is on (the opening
  -- wasn't seen); false otherwise.
  local function openedLoot()
    local s = S()
    if s.state ~= "running" then return false end
    if openedName and GetTime() - openedAt < 3 then
      if s.fish[openedName] then return true, openedName end
      return false           -- something else from your bags, not a catch of this session
    end
    if hasPole() and GetLootSourceInfo and GetNumLootItems() > 0 then
      local ok, guid = pcall(GetLootSourceInfo, 1)
      if ok and type(guid) == "string" and guid:find("^Item%-") then return true end
    end
    return false
  end

  local lootSeen = false
  -- from: nil for a catch; otherwise loot out of an opened item, whose name it is when known
  local logLoot, logCaught      -- the day's log takes what was caught (set further down, with the prices)
  water.landed = function() end -- tells the window a fish was landed (its name) or lost (nil), set further down
  local function recordLoot(opened, from)
    if lootSeen then return end
    lootSeen = true
    local s = S()
    if s.state == "running" and not opened then
      s.catches = (s.catches or 0) + 1
      if lureOn() then          -- Luremaster, as it turns out: catches with a lure on, and those that brought two or more
        s.lureCatches = (s.lureCatches or 0) + 1
        local got = 0          -- the extra fish may come in the same slot or a slot of its own
        for i = 1, GetNumLootItems() do got = got + (tonumber(select(3, GetLootSlotInfo(i))) or 1) end
        if got >= 2 then s.lureExtra = (s.lureExtra or 0) + 1 end
      end
    end
    if not opened and logCaught then logCaught() end
    -- the clam or crate opened is used up: its contents take its place in the count
    local box = opened and from and s.fish[from]
    if box then
      box.n = box.n - 1
      if box.n <= 0 then
        s.fish[from] = nil
        for j = #(s.recent or {}), 1, -1 do
          if s.recent[j].name == from then table.remove(s.recent, j) end
        end
      end
    end
    for i = 1, GetNumLootItems() do
      local link = GetLootSlotLink(i)
      local icon, name, qty = GetLootSlotInfo(i)
      if link and name and logLoot then logLoot(link, name, tonumber(qty) or 1, opened) end
      if link and name and s.state == "running" then
        local f = s.fish[name]
        if not f then f = { n = 0, icon = icon, link = link }; s.fish[name] = f end
        f.n = f.n + (tonumber(qty) or 1)
        if not opened then s.total = (s.total or 0) + (tonumber(qty) or 1) end    -- caught, not found in a clam
        -- the icon row: one icon a kind of fish, the kind caught last on the left
        s.recent = s.recent or {}
        for j = #s.recent, 1, -1 do
          if s.recent[j].name == name then table.remove(s.recent, j) end
        end
        table.insert(s.recent, 1, { name = name, icon = icon, link = link })
        s.recent[RECENT + 1] = nil
      end
    end
    if not opened and GetNumLootItems() > 0 then water.landed((select(2, GetLootSlotInfo(1)))) end
    if DB.autoLoot and not opened then
      for i = GetNumLootItems(), 1, -1 do LootSlot(i) end
    end
  end

  ------------------------------------------------------------------------
  -- the window
  ------------------------------------------------------------------------
  local LOG_ROWS, LOG_W = 16, 520
  local LOG_COLS = { { "Date", 10, 70, "LEFT" }, { "Place", 82, 150, "LEFT" }, { "Skill", 234, 40, "RIGHT" },
                     { "Casts", 278, 44, "RIGHT" }, { "Got away", 326, 84, "RIGHT" }, { "Value", 414, 96, "RIGHT" } }
  local logFrame
  local drawLog, drawCook       -- set further down
  local cookErr
  local LINES, W = 12, 300
  local TOP_LINES = 272     -- where the lines of the catch start, from the top of the window
  local win, mini, P = nil, nil, {}       -- P.view: the Waterline window, P.front(): the window in use
  local drawMini, setMini      -- set further down

  local function clock(sec)
    sec = math.floor(sec)
    return ("%d:%02d:%02d"):format(math.floor(sec / 3600), math.floor(sec / 60) % 60, sec % 60)
  end

  local MODE_TEXT = { bobber = "pick up the bobber", lure = "put a lure on", food = "eat fishing food",
                      wait = "eating", cast = "cast" }

  local function money(copper)
    copper = math.floor(copper + 0.5)
    if GetCoinTextureString then return GetCoinTextureString(copper) end
    return ("%dg %ds %dc"):format(math.floor(copper / 10000), math.floor(copper / 100) % 100, copper % 100)
  end
  -- A clam, a crate or a trunk is there to be opened: it counts for nothing itself, and what is in
  -- it counts once it is opened. Told by the "<Right Click to Open>" line of its tooltip.
  -- A locked chest ("Locked" in its tooltip) is opened only once a rogue or a key has unlocked it, often
  -- on another character: it is worth its auction price if it has one, otherwise nothing, and said to be locked.
  local OPEN_LINE = ITEM_OPENABLE or "<Right Click to Open>"
  local LOCKED_LINE = LOCKED or "Locked"
  -- The containers the line brings in, by item id, for when the tooltip isn't there yet or words it otherwise.
  local CONTAINERS = {
    [7973] = "open", [5523] = "open", [5524] = "open", [15874] = "open",          -- clams
    [6351] = "open", [6352] = "open", [6353] = "open", [6357] = "open",           -- crates and a small chest
    [13874] = "open", [21113] = "open", [21150] = "open", [21228] = "open",       -- crates and trunks
    [6354] = "locked", [6355] = "locked", [13875] = "locked", [13918] = "locked", -- locked chests
  }
  local openable = {}
  -- "open", "locked" or false, and whether that is known yet (false while the tooltip hasn't loaded)
  local function opening(link)
    if openable[link] ~= nil then return openable[link], true end
    local found = CONTAINERS[tonumber(tostring(link):match("item:(%d+)")) or 0] or false
    local ok, lines = pcall(tooltipLines, "link", link)
    local ready = ok and type(lines) == "table" and #lines > 1
    if ready then
      for _, t in ipairs(lines) do
        if type(t) == "string" then
          if t:find(LOCKED_LINE, 1, true) == 1 or t:find("Lockpicking", 1, true) then found = "locked"
          elseif not found and (t == OPEN_LINE or t:find("Click to Open", 1, true)) then found = "open" end
        end
      end
      openable[link] = found      -- kept once the tooltip was really there
    end
    return found, ready or found ~= false
  end
  -- What one of an item fetches, and where that price came from: "own" (the Ledger part's prices from your own
  -- auction house searches: the middle of the last 14 days' lowest), "ah" (Auctionator's), "vendor" (the vendor's,
  -- with neither). Nil when the game hasn't the item yet.
  local OWN_DAYS = 14
  local function ownPrice(id)
    local ledger = FA.db and FA.db.ledger
    local seen = type(ledger) == "table" and type(ledger.prices) == "table" and ledger.prices[id]
    if type(seen) ~= "table" then return nil end
    local today, lows = math.floor(time() / 86400), {}
    for day, low in pairs(seen) do
      if type(day) == "number" and type(low) == "number" and low > 0 and day > today - OWN_DAYS then lows[#lows + 1] = low end
    end
    if #lows == 0 then return nil end
    table.sort(lows)
    local mid = math.floor((#lows + 1) / 2)
    if #lows % 2 == 0 then return math.floor((lows[mid] + lows[mid + 1]) / 2 + 0.5) end
    return lows[mid]
  end
  local function priceOf(link)
    local id = tonumber(tostring(link):match("item:(%d+)"))
    local own = id and ownPrice(id)
    if own then return own, "own" end
    local api = Auctionator and Auctionator.API and Auctionator.API.v1
    if api and api.GetAuctionPriceByItemLink then
      local ok, price = pcall(api.GetAuctionPriceByItemLink, ADDON, link)
      if ok and type(price) == "number" and price > 0 then return price, "ah" end
    end
    local sell = tonumber(select(11, (C_Item and C_Item.GetItemInfo or GetItemInfo)(link)))
    return sell or 0, "vendor"
  end

  -- The prices are looked up again only when the catch changes, or every 30 seconds for new scans.
  local VALUE_EVERY = 30
  local valueKey, valueAt, valueWas
  -- each kind's price as last looked up, by name: { each = copper, from = "own" | "ah" | "vendor" | "open" | "locked" }
  local each = {}
  -- What the catch fetches, how many kinds at the vendor's price, how many to open and how many locked.
  local function sessionValue()
    -- the catch as it stands: a clam opened for a pearl leaves the count the same, so every kind is in it
    local parts = {}
    for name, f in pairs(S().fish) do parts[#parts + 1] = name .. "=" .. f.n end
    table.sort(parts)
    local key = tostring(S()) .. ":" .. table.concat(parts, ",")
    if key == valueKey and GetTime() - valueAt < VALUE_EVERY then return unpack(valueWas) end
    local total, vendor, closed, locked = 0, 0, 0, 0
    local unsure = false      -- a tooltip not loaded yet: looked at again in a second, not in 30
    each = {}
    for name, f in pairs(S().fish) do
      local kind, known = false, true
      if f.link then kind, known = opening(f.link) end
      if not known then unsure = true end
      local price, from
      if f.link and kind ~= "open" then price, from = priceOf(f.link) end
      local priced = from == "own" or from == "ah"
      if kind == "open" then
        closed = closed + f.n
        each[name] = { each = 0, from = "open" }         -- worth what is in it
      elseif priced then
        total = total + price * f.n
        each[name] = { each = price, from = from }
      elseif kind == "locked" then
        locked = locked + f.n
        each[name] = { each = 0, from = "locked" }
      elseif f.link then
        total = total + (price or 0) * f.n
        vendor = vendor + 1
        each[name] = { each = price or 0, from = "vendor" }
      end
    end
    valueKey, valueAt, valueWas = key, unsure and (GetTime() - VALUE_EVERY + 1) or GetTime(), { total, vendor, closed, locked }
    return total, vendor, closed, locked
  end

  -- The fishing log: a line a day, place and Fishing skill, kept apart from the session (Reset doesn't touch it), so a
  -- change on the server shows as a step from one day to the next. DB.log = { { d = "2026-12-13", zone, sub, skill
  -- (what fishing was done at: your own + gear + lure + food and buffs), base, gear, lure, buffs, casts, away, caught
  -- (the line came in with something), items, value (copper, at the prices when caught), noPrice = { [name] = true }
  -- (priced at the vendor's: no auction price) }, ... } oldest first. A clam's contents go to the line it is opened on.
  local LOG_DAYS, LOG_MAX = 365, 3000
  local logNow        -- the line the cast now out (or last) counts on
  local function logPrune()
    local cut = date("%Y-%m-%d", time() - LOG_DAYS * 86400)
    while DB.log[1] and (DB.log[1].d < cut or #DB.log > LOG_MAX) do table.remove(DB.log, 1) end
  end
  local function logLine()
    local d = date("%Y-%m-%d")
    local zone = (GetRealZoneText and GetRealZoneText()) or (GetZoneText and GetZoneText()) or "?"
    local sub = (GetSubZoneText and GetSubZoneText()) or ""
    local rank = fishingSkill() or 0
    local b = fishingBonuses()
    local skill = rank + b.gear + b.lure + b.buffs
    for i = #DB.log, math.max(1, #DB.log - 40), -1 do
      local l = DB.log[i]
      if l.d == d and l.zone == zone and l.sub == sub and l.skill == skill then return l end
    end
    local l = { d = d, zone = zone, sub = sub, skill = skill, base = rank, gear = b.gear, lure = b.lure, buffs = b.buffs,
                casts = 0, away = 0, caught = 0, items = 0, value = 0, noPrice = {} }
    DB.log[#DB.log + 1] = l
    logPrune()
    return l
  end
  local function logCast()
    logNow = logLine()
    logNow.casts = logNow.casts + 1
  end
  local function logAway()
    if logNow then logNow.away = logNow.away + 1 end
  end
  logCaught = function()
    if logNow then logNow.caught = logNow.caught + 1 end
  end
  logLoot = function(link, name, qty, opened)
    local l = logNow or DB.log[#DB.log]
    if not l then return end
    local kind = opening(link)
    if not opened then l.items = l.items + qty end
    if kind == "open" then return end              -- worth what is in it, once opened
    local price, from = priceOf(link)
    if kind == "locked" and from == "vendor" then return end
    l.value = l.value + (price or 0) * qty
    if from == "vendor" then l.noPrice[name] = true end
  end

  ------------------------------------------------------------------------
  -- Cooking: Master Chef, and what the catch would fetch cooked
  ------------------------------------------------------------------------
  -- Master Chef is a perk of the Professions Legacy tree (Legacy.lua's table: tree 1187, node 110289). Its rank is the
  -- account's, from the tree; its chance of an extra result is read from the perk's own tooltip at that rank.
  -- Luremaster is in the same tree (node 110293): with a lure on, a chance of an extra fish.
  local CHEF_TREE, CHEF_NODE, LURE_NODE = 1187, 110289, 110293
  local COOKING = 185          -- the Cooking skill line
  local function percentIn(lines)
    local first
    for _, t in ipairs(lines or {}) do
      if type(t) == "string" then
        local v = tonumber(t:match("(%d+%.?%d*)%%"))
        if v and t:lower():find("chance", 1, true) then return v / 100 end
        first = first or v
      end
    end
    return first and first / 100 or nil
  end
  local function chanceOf(config, entry, rank)
    if C_TooltipInfo and C_TooltipInfo.GetTraitEntry then
      local ok, data = pcall(C_TooltipInfo.GetTraitEntry, entry, rank)
      if ok and type(data) == "table" and data.lines then
        local lines = {}
        for _, l in ipairs(data.lines) do lines[#lines + 1] = l.leftText end
        local v = percentIn(lines)
        if v then return v end
      end
    end
    -- the perk's spell, as the game words it
    local T = C_Traits
    local ok, e = pcall(T.GetEntryInfo, config, entry)
    local def = ok and type(e) == "table" and e.definitionID
    local ok2, d = pcall(T.GetDefinitionInfo, def)
    local spell = ok2 and type(d) == "table" and d.spellID
    if spell and C_Spell and C_Spell.GetSpellDescription then
      local ok3, text = pcall(C_Spell.GetSpellDescription, spell)
      if ok3 then return percentIn({ text }) end
    end
    return nil
  end
  local perkAt, perkWas = {}, {}
  -- A perk of the Professions tree: { rank, max, chance (0 to 1, nil when the game won't say), known (the tree was read) }
  local function perk(node)
    if perkWas[node] and GetTime() - perkAt[node] < 30 then return perkWas[node] end
    local out = { rank = 0, max = 5 }
    local T = C_Traits
    if T and T.GetConfigIDByTreeID and T.GetNodeInfo then
      local ok, config = pcall(T.GetConfigIDByTreeID, CHEF_TREE)
      local ok2, info
      if ok and config then ok2, info = pcall(T.GetNodeInfo, config, node) end
      if ok2 and type(info) == "table" and tonumber(info.ranksPurchased) then
        out.known = true
        out.rank = tonumber(info.ranksPurchased)
        out.max = tonumber(info.maxRanks) or out.max
        local entry = (type(info.activeEntry) == "table" and info.activeEntry.entryID) or (info.entryIDs and info.entryIDs[1])
        if out.rank == 0 then out.chance = 0
        elseif entry then out.chance = chanceOf(config, entry, out.rank) end
      end
    end
    perkAt[node], perkWas[node] = GetTime(), out
    return out
  end
  local function masterChef() return perk(CHEF_NODE) end
  local function luremaster() return perk(LURE_NODE) end

  -- What the session's catch fetches raw, and cooked: each kind cooked by the recipe of yours that makes the most of it
  -- (Master Chef's extra results counted at its chance, the recipe's other reagents taken off at their price, what is
  -- left over from a cook sold raw). Rows { name, n, raw, cooked = nil without a recipe, into, unpriced = the dish has
  -- no auction price }, the raw total and the cooked total (raw for what has no recipe).
  local function itemLink(id) return select(2, (C_Item and C_Item.GetItemInfo or GetItemInfo)(id)) or ("item:" .. id) end
  local function itemNameOf(id) return ((C_Item and C_Item.GetItemInfo or GetItemInfo)(id)) or ("item " .. id) end
  -- Gear that makes cooking faster, worn or in the bags, by its tooltip (a line about cooking with a percent in it): the
  -- best of them, { speed (0 to 1), name, worn }, or nil. Worn, a cook takes that much less time: 3 s is 2.25 s with 25%, timed.
  local speedAt, speedWas = -100, nil
  local function cookSpeedOf(lines)
    for _, t in ipairs(lines or {}) do
      if type(t) == "string" and t:lower():find("cook", 1, true) then
        local v = tonumber(t:match("(%d+%.?%d*)%%"))
        if v then return v / 100 end
      end
    end
  end
  local speedOf = {}                                       -- by item id: its tooltip is read once, not all the bags' again and again
  local function cookingGear(wornOnly)
    if not wornOnly and speedWas ~= nil and GetTime() - speedAt < 30 then return speedWas or nil end
    local best
    local function try(kind, a, b, id, worn)
      if not id then return end
      local v = speedOf[id]
      if v == nil then
        local ok, lines = pcall(tooltipLines, kind, a, b)
        v = ok and cookSpeedOf(lines) or id == 5198 and 0.25 or false      -- Cookie's Stirring Rod, its tooltip not read yet
        if ok and type(lines) == "table" and #lines > 1 then speedOf[id] = v end
      end
      if v and (not best or v > best.speed) then best = { speed = v, name = itemNameOf(id), worn = worn } end
    end
    for slot = 1, 19 do try("inv", slot, nil, GetInventoryItemID("player", slot), true) end
    if wornOnly then return best end
    local C = C_Container
    if C and C.GetContainerNumSlots and C.GetContainerItemID then
      for bag = 0, 4 do
        for slot = 1, C.GetContainerNumSlots(bag) or 0 do try("bag", bag, slot, C.GetContainerItemID(bag, slot), false) end
      end
    end
    speedAt, speedWas = GetTime(), best or false
    return best
  end
  function P.gearChanged() speedWas = nil end
  -- A recipe's time to cook without faster gear, in seconds: DB.cookTimes[recipe] = { base, measured = timed on a real
  -- cook }. The game's cast time is taken when the Cooking window is read; a cook you make times it for real.
  local function cookTimeSeen(recipe, sec, measured)
    if not (recipe and sec and sec > 0) then return end
    DB.cookTimes = DB.cookTimes or {}
    local was = DB.cookTimes[recipe]
    if was and was.measured and not measured then return end
    local worn = cookingGear(true)
    if worn and not measured then return end               -- whether the game has taken the gear off already isn't known
    DB.cookTimes[recipe] = { base = sec / (1 - (worn and worn.speed or 0)), measured = measured or nil }
  end
  local function isRecipe(id)
    for _, r in ipairs(DB.cookbook or {}) do if r.recipe == id then return true end end
  end

  -- The recipes you know, read when the Cooking window is open: DB.cookbook = { { recipe, name, out = item id, outN = how
  -- many one cook makes, reagents = { { id, n }, ... } }, ... }, kept until the window is opened again.
  local function readCookbook()
    local T = C_TradeSkillUI
    if not (T and T.GetAllRecipeIDs and T.GetRecipeSchematic and T.GetRecipeInfo) then return end
    if T.IsTradeSkillLinked and T.IsTradeSkillLinked() or T.IsTradeSkillGuild and T.IsTradeSkillGuild() then return end    -- somebody else's
    local okB, base = pcall(T.GetBaseProfessionInfo or function() end)
    if not (okB and type(base) == "table" and (base.professionID == COOKING or base.parentProfessionID == COOKING)) then return end
    local okI, ids = pcall(T.GetAllRecipeIDs)
    if not okI or type(ids) ~= "table" then return end
    local book = {}
    for _, rid in ipairs(ids) do
      local okR, info = pcall(T.GetRecipeInfo, rid)
      if okR and type(info) == "table" and info.learned then
        local okS, sch = pcall(T.GetRecipeSchematic, rid, false)
        if okS and type(sch) == "table" and sch.outputItemID then
          local reagents = {}
          for _, slot in ipairs(sch.reagentSlotSchematics or {}) do
            local r = slot.reagents and slot.reagents[1]
            if r and r.itemID and slot.required ~= false and (slot.reagentType == nil or slot.reagentType == 1) then
              reagents[#reagents + 1] = { id = r.itemID, n = tonumber(slot.quantityRequired) or 1 }
            end
          end
          if #reagents > 0 then
            book[#book + 1] = { recipe = rid, name = info.name, out = sch.outputItemID, outN = tonumber(sch.quantityMin) or 1, reagents = reagents }
            local okC, sp = pcall(C_Spell and C_Spell.GetSpellInfo or function() end, rid)
            if okC and type(sp) == "table" and tonumber(sp.castTime) then cookTimeSeen(rid, sp.castTime / 1000) end
          end
        end
      end
    end
    if #book > 0 then DB.cookbook = book; DB.cookbookAt = time(); if refresh then refresh() end end
  end

  -- stock: { [name] = { link, n } }, the session's catch without one; book: the recipes to go by, yours without one
  local function cookedValue(chance, stock, book)
    local rows, rawTotal, cookedTotal = {}, 0, 0
    for name, f in pairs(stock or S().fish) do
      local id = f.link and tonumber(tostring(f.link):match("item:(%d+)"))
      if id and f.n > 0 and opening(f.link) ~= "open" then
        local each = priceOf(f.link)
        local raw = (each or 0) * f.n
        local best
        for _, r in ipairs(book or DB.cookbook or {}) do
          local need
          for _, g in ipairs(r.reagents) do if g.id == id then need = g.n end end
          if need then
            local cooks = math.floor(f.n / need)
            local dish, from = priceOf(itemLink(r.out))
            local others = 0
            for _, g in ipairs(r.reagents) do if g.id ~= id then others = others + (priceOf(itemLink(g.id)) or 0) * g.n end end
            local made = cooks * r.outN * (1 + (chance or 0))
            local value = made * (dish or 0) - cooks * others + (f.n - cooks * need) * (each or 0)
            if not best or value > best.cooked then
              best = { id = id, need = need, reagents = r.reagents, cooked = value, into = itemNameOf(r.out), out = r.out, made = made, unpriced = from == "vendor", recipe = r.recipe, cooks = cooks }
            end
          end
        end
        local row = { name = name, n = f.n, raw = raw }
        if best then for k, v in pairs(best) do row[k] = v end end
        rows[#rows + 1] = row
        rawTotal = rawTotal + raw
        row.pays = best and best.cooked > raw
        cookedTotal = cookedTotal + (row.pays and best.cooked or raw)
      end
    end
    table.sort(rows, function(a, b) return (a.cooked or a.raw) > (b.cooked or b.raw) end)
    return rows, rawTotal, cookedTotal
  end

  -- the Cooking window: slim, one line a kind of fish you can cook (its icon, the dishes to expect, what they fetch);
  -- hover a line or the total for the details
  local COOK_ROWS, COOK_W = 12, 200
  -- short gold for the estimates: 56.5g, or silver (45s) or copper (8c) below a gold
  local function gold(copper)
    copper = math.floor((copper or 0) + 0.5)
    if copper >= 10000 then return (("%.1f"):format(copper / 10000):gsub("%.0$", "")) .. "g" end
    if copper >= 100 then return math.floor(copper / 100) .. "s" end
    return copper .. "c"
  end
  local cookFrame
  local function cookTip(owner, add)
    GameTooltip:SetOwner(owner, "ANCHOR_RIGHT")
    add()
    GameTooltip:Show()
  end
  drawCook = function()
    if not P.front() or P.camp and P.waterline() then return end      -- the Waterline look has Campfire.lua's
    if not DB.cookShown then if cookFrame then cookFrame:Hide() end return end
    if not cookFrame then
      -- a window of its own: drag it anywhere (the place is kept), close it with its X; it goes with the Fishing window
      cookFrame = CreateFrame("Frame", "ForeverArmouryFishingCooking", UIParent, BackdropTemplateMixin and "BackdropTemplate" or nil)
      cookFrame:SetFrameStrata("MEDIUM"); cookFrame:SetFrameLevel(40); cookFrame:SetToplevel(true)
      cookFrame:SetClampedToScreen(true)
      cookFrame:SetMovable(true); cookFrame:EnableMouse(true); cookFrame:RegisterForDrag("LeftButton")
      cookFrame:SetScript("OnDragStart", cookFrame.StartMoving)
      cookFrame:SetScript("OnDragStop", function(self)
        self:StopMovingOrSizing()
        local point, _, rel, x, y = self:GetPoint(1)
        DB.cookPos = { point, rel, x, y }
      end)
      local pos = DB.cookPos
      if pos then cookFrame:SetPoint(pos[1], UIParent, pos[2], pos[3], pos[4])
      else cookFrame:SetPoint("TOPRIGHT", P.front(), "TOPLEFT", -4, 0) end   -- first time: beside the window, until moved
      if P.view and P.waterline() then P.view.skin(cookFrame)
      elseif cookFrame.SetBackdrop then
        cookFrame:SetBackdrop({ bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
                                edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 14,
                                insets = { left = 3, right = 3, top = 3, bottom = 3 } })
        cookFrame:SetBackdropColor(0, 0, 0, 0.85)
        cookFrame:SetBackdropBorderColor(0.4, 0.6, 0.8, 1)
      end
      local close = CreateFrame("Button", nil, cookFrame, "UIPanelCloseButton")
      close:SetSize(24, 24); close:SetPoint("TOPRIGHT", -2, -2)
      close:SetScript("OnClick", function() DB.cookShown = false; cookFrame:Hide() end)
      for _, w in ipairs({ win, P.view and P.view.frame }) do
        if w.HookScript then w:HookScript("OnHide", function() cookFrame:Hide() end) end
      end
      local title = cookFrame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
      title:SetPoint("TOPLEFT", 10, -8); title:SetText("Cooking")
      cookFrame.chef = cookFrame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
      cookFrame.chef:SetPoint("TOPLEFT", 10, -26); cookFrame.chef:SetWidth(COOK_W - 20); cookFrame.chef:SetJustifyH("LEFT")
      if cookFrame.chef.SetWordWrap then cookFrame.chef:SetWordWrap(false) end
      cookFrame.rows = {}
      for r = 1, COOK_ROWS do
        local row = CreateFrame("Frame", nil, cookFrame)
        row:SetSize(COOK_W - 20, 18); row:SetPoint("TOPLEFT", 10, -44 - (r - 1) * 20)
        row.icon = row:CreateTexture(nil, "ARTWORK"); row.icon:SetSize(18, 18); row.icon:SetPoint("LEFT", 0, 0)
        row.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
        row.made = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        row.made:SetPoint("LEFT", 24, 0); row.made:SetWidth(60); row.made:SetJustifyH("LEFT")
        row.value = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        row.value:SetPoint("RIGHT", 0, 0); row.value:SetWidth(COOK_W - 20 - 88); row.value:SetJustifyH("RIGHT")
        if row.value.SetWordWrap then row.value:SetWordWrap(false) end
        row:EnableMouse(true)
        row:SetScript("OnEnter", function(self)
          local d = self.data
          if not d then return end
          cookTip(self, function()
            GameTooltip:AddLine(("%s x%d into %s"):format(d.name, d.n, d.into), 1, 1, 1)
            GameTooltip:AddDoubleLine("Cooked", gold(d.cooked), 0.8, 0.8, 0.8, 1, 1, 1)
            GameTooltip:AddDoubleLine("Sold raw", gold(d.raw), 0.8, 0.8, 0.8, 1, 1, 1)
            if not d.pays then GameTooltip:AddLine("Sells for more raw", 1, 0.4, 0.4) end
            if d.unpriced then GameTooltip:AddLine("The dish has no auction price yet", 0.6, 0.6, 0.6) end
          end)
        end)
        row:SetScript("OnLeave", function() GameTooltip:Hide() end)
        cookFrame.rows[r] = row
      end
      local foot = CreateFrame("Frame", nil, cookFrame)
      foot:SetSize(COOK_W - 20, 16)
      foot.total = foot:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
      foot.total:SetPoint("LEFT", 0, 0); foot.total:SetJustifyH("LEFT")
      foot.time = foot:CreateFontString(nil, "OVERLAY", "GameFontDisable")
      foot.time:SetPoint("RIGHT", 0, 0); foot.time:SetJustifyH("RIGHT")
      foot:EnableMouse(true)
      foot:SetScript("OnEnter", function(self)
        local d = self.data
        if not d then return end
        cookTip(self, function()
          GameTooltip:AddLine("Cooking what pays, selling the rest raw", 1, 1, 1)
          GameTooltip:AddDoubleLine("All sold raw", gold(d.raw), 0.8, 0.8, 0.8, 1, 1, 1)
          if d.cooks > 0 then
            GameTooltip:AddDoubleLine(("%d cooks"):format(d.cooks), clock(d.sec), 0.8, 0.8, 0.8, 1, 1, 1)
            if d.unknown > 0 then GameTooltip:AddLine(("%d not timed yet: cook one of each"):format(d.unknown), 0.6, 0.6, 0.6) end
          end
          if d.gear then
            GameTooltip:AddLine(("%s: %g%% faster%s"):format(d.gear.name, d.gear.speed * 100, d.gear.worn and "" or " (equip it to cook)"), 0.8, 0.8, 0.8)
          end
          if d.hour then GameTooltip:AddDoubleLine("An hour, cooking included", gold(d.hour), 0.8, 0.8, 0.8, 1, 1, 1) end
          if d.hourRaw then GameTooltip:AddDoubleLine("An hour sold raw", gold(d.hourRaw), 0.8, 0.8, 0.8, 1, 1, 1) end
        end)
      end)
      foot:SetScript("OnLeave", function() GameTooltip:Hide() end)
      cookFrame.foot = foot
      cookFrame.empty = cookFrame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
      cookFrame.empty:SetWidth(COOK_W - 20); cookFrame.empty:SetJustifyH("LEFT")
      if cookFrame.empty.SetWordWrap then cookFrame.empty:SetWordWrap(true) end
    end

    local chef = masterChef()
    if not chef.known then cookFrame.chef:SetText("Master Chef: not read yet")
    elseif chef.chance then cookFrame.chef:SetText(("Master Chef %d/%d: %g%% extra"):format(chef.rank, chef.max, chef.chance * 100))
    else cookFrame.chef:SetText(("Master Chef %d/%d"):format(chef.rank, chef.max)) end

    local all, rawTotal, cookedTotal = cookedValue(chef.chance)
    local rows = {}
    for _, r in ipairs(all) do if r.into then rows[#rows + 1] = r end end
    local shown = 0
    for i = 1, COOK_ROWS do
      local row, d = cookFrame.rows[i], rows[i]
      row.data = d
      if d then
        local f = S().fish[d.name]
        row.icon:SetTexture(f and f.icon or "Interface\\Icons\\Trade_Fishing")
        row.made:SetText(("x%d"):format(math.floor(d.made + 0.5)))
        local colour = d.unpriced and "|cff999999" or (d.pays and "|cff40ff40" or "|cffff6060")
        row.value:SetText(colour .. gold(d.cooked) .. "|r")
        row:Show(); shown = i
      else
        row:Hide()
      end
    end

    local y = -44 - shown * 20 - 4
    local s = S()
    local gear = cookingGear()
    local cooks, sec, unknown = 0, 0, 0
    for _, d in ipairs(rows) do
      if d.pays and d.cooks and d.cooks > 0 then
        cooks = cooks + d.cooks
        local t = DB.cookTimes and DB.cookTimes[d.recipe]
        if t then sec = sec + d.cooks * t.base * (1 - (gear and gear.worn and gear.speed or 0)) else unknown = unknown + d.cooks end
      end
    end
    local foot = cookFrame.foot
    foot.data = { raw = rawTotal, cooks = cooks, sec = sec, unknown = unknown, gear = gear,
                  hour = s.elapsed and s.elapsed > 60 and cookedTotal / (s.elapsed + sec) * 3600 or nil,
                  hourRaw = s.elapsed and s.elapsed > 60 and rawTotal / s.elapsed * 3600 or nil }
    foot.total:SetText("~" .. gold(cookedTotal))
    foot.time:SetText(cooks > 0 and clock(sec) or "")
    cookFrame.empty:ClearAllPoints()
    if not DB.cookbook then
      cookFrame.empty:SetPoint("TOPLEFT", 10, y); cookFrame.empty:SetText("Open your Cooking window once to read your recipes.")
      cookFrame.empty:Show(); foot:Hide()
      y = y - 30
    elseif shown == 0 then
      cookFrame.empty:SetPoint("TOPLEFT", 10, y); cookFrame.empty:SetText("Nothing caught yet that you can cook.")
      cookFrame.empty:Show(); foot:Hide()
      y = y - 30
    else
      cookFrame.empty:Hide()
      foot:ClearAllPoints(); foot:SetPoint("TOPLEFT", 10, y); foot:Show()
      y = y - 18
    end
    cookFrame:SetSize(COOK_W, -y + 6)
    cookFrame:Show()
  end

  -- A log line in words: its place, the got-away share, and the items priced at the vendor's (no auction price).
  local function logPlace(l) return l.sub ~= "" and l.sub ~= l.zone and (l.zone .. ": " .. l.sub) or l.zone end
  local function logAwayText(l)
    if l.casts == 0 then return "-" end
    return ("%d (%.1f%%)"):format(l.away, l.away / l.casts * 100)
  end
  local function logNoPrice(l)
    local names = {}
    for name in pairs(l.noPrice or {}) do names[#names + 1] = name end
    table.sort(names)
    return names
  end
  local function logSkillText(l)
    return ("%d = %d + %d pole/gear + %d lure + %d food/buffs"):format(l.skill, l.base, l.gear, l.lure, l.buffs)
  end

  drawLog = function()
    if not P.front() then return end
    if not DB.logShown then if logFrame then logFrame:Hide() end return end
    if not logFrame then
      logFrame = CreateFrame("Frame", "ForeverArmouryFishingLog", P.front(), BackdropTemplateMixin and "BackdropTemplate" or nil)
      logFrame:SetPoint("TOPLEFT", P.front(), "TOPRIGHT", 4, 0)
      if P.view and P.waterline() then P.view.skin(logFrame)
      elseif logFrame.SetBackdrop then
        logFrame:SetBackdrop({ bgFile = "Interface\\Tooltips\\UI-Tooltip-Background", edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
                               tile = true, tileSize = 16, edgeSize = 16, insets = { left = 4, right = 4, top = 4, bottom = 4 } })
        logFrame:SetBackdropColor(0, 0, 0, 0.85)
      end
      local title = logFrame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
      title:SetPoint("TOPLEFT", 10, -8); title:SetText("Fishing log")
      logFrame.rows = {}
      for r = 0, LOG_ROWS do
        local row = CreateFrame("Frame", nil, logFrame)
        row:SetPoint("TOPLEFT", 0, -28 - r * 16); row:SetSize(LOG_W, 16)
        row.cells = {}
        for c, col in ipairs(LOG_COLS) do
          local fs = row:CreateFontString(nil, "OVERLAY", r == 0 and "GameFontNormalSmall" or "GameFontHighlightSmall")
          fs:SetPoint("TOPLEFT", col[2], 0); fs:SetWidth(col[3]); fs:SetJustifyH(col[4])
          if fs.SetWordWrap then fs:SetWordWrap(false) end
          if r == 0 then fs:SetText(col[1]) end
          row.cells[c] = fs
        end
        if r > 0 then
          row:EnableMouse(true)
          row:SetScript("OnEnter", function(self)
            local l = self.line
            if not l then return end
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:AddLine(l.d .. "  " .. logPlace(l), 1, 1, 1)
            GameTooltip:AddLine("Fishing " .. logSkillText(l), 0.8, 0.8, 0.8)
            GameTooltip:AddLine(("%d casts, %d got away, %d came in with something, %d items"):format(l.casts, l.away, l.caught, l.items), 0.8, 0.8, 0.8)
            local names = logNoPrice(l)
            if #names > 0 then
              GameTooltip:AddLine("No auction price (vendor's used): " .. table.concat(names, ", "), 0.6, 0.6, 0.6, true)
            end
            GameTooltip:Show()
          end)
          row:SetScript("OnLeave", function() GameTooltip:Hide() end)
        end
        logFrame.rows[r] = row
      end
      logFrame.empty = logFrame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
      logFrame.empty:SetPoint("TOPLEFT", 10, -48); logFrame.empty:SetText("Nothing fished yet. Each cast is logged by day, place and skill.")
    end
    local n = #DB.log
    logFrame.empty:SetShown(n == 0)
    local shown = 0
    for r = 1, LOG_ROWS do
      local row, l = logFrame.rows[r], DB.log[n - r + 1]
      row.line = l
      if l then
        local c = row.cells
        c[1]:SetText(l.d); c[2]:SetText(logPlace(l)); c[3]:SetText(l.skill); c[4]:SetText(l.casts)
        c[5]:SetText(logAwayText(l))
        c[6]:SetText(money(l.value) .. (next(l.noPrice or {}) and "|cff999999*|r" or ""))
        row:Show(); shown = r
      else
        row:Hide()
      end
    end
    logFrame:SetSize(LOG_W, 36 + (math.max(shown, 1) + 1) * 16)
    logFrame:Show()
  end

  -- the lure on the pole and how long it has left
  -- Each button says whether the key puts it on (on: green or, under a minute left, red; off: grey) and how long
  -- what is on has left.
  local function stepText(label, used, sec, none)
    local t = sec and ("%d:%02d"):format(math.floor(sec / 60), sec % 60) or none
    if not used then return "|cff808080" .. label .. " off" .. (sec and (" (" .. t .. ")") or "") .. "|r" end
    local colour = not sec and "|cffb0b0b0" or (sec < 60 and "|cffff5a4d" or "|cff80e680")
    return colour .. label .. " " .. t .. "|r"
  end
  local function lureClock()
    if not P.lure then return end
    local on, ms = GetWeaponEnchantInfo()
    local sec = (on == true and hasPole() and type(ms) == "number") and math.floor(ms / 1000) or nil
    P.lure:SetText(stepText("Lure", DB.lure ~= "off", sec, "none on"))
    -- and the food buff
    local left = buffLeft(WELL_FED)
    P.food:SetText(stepText("Food", DB.food ~= "off", left and math.floor(left) or nil, eatPressedAt and "eating" or "none on"))
  end

  -- Many events ask for a redraw, several a second when busy, and a redraw reads tooltips and prices:
  -- refresh() only asks, and the window is drawn at most every REDRAW_EVERY seconds.
  local REDRAW_EVERY = 0.25
  local redrawWanted = false
  refresh = function(same)      -- same: nothing about the catch has changed
    redrawWanted = true
    if not same and P.camp then P.camp.hob.stale() end
  end

  -- The mini view: one icon, what the next press of the key does, with the key on it.
  local FISHING_ICON = "Interface\\Icons\\Trade_Fishing"
  local MINI_LABEL = { bobber = "Bobber", lure = "Lure", food = "Food", wait = "Eating", cast = "Cast" }
  local function itemIcon(id)
    local get = (C_Item and C_Item.GetItemIconByID) or GetItemIcon
    return id and get and get(id) or nil
  end
  drawMini = function()
    local icon, label, dim, ready = FISHING_ICON, MINI_LABEL[mode], false, false
    if mode == "lure" or mode == "food" then icon = itemIcon(modeItem) or icon
    elseif mode == "wait" then icon, dim = itemIcon(lastFood) or icon, true
    elseif mode == "bobber" then ready = true
    elseif not mode then
      dim = true
      label = not hasPole() and "No pole" or (DB.key == "" and "No key" or "Off")
    end
    mini.icon:SetTexture(icon)
    if mini.icon.SetDesaturated then mini.icon:SetDesaturated(dim) end
    mini.label:SetText(label or "")
    mini.key:SetText(DB.key ~= "" and DB.key:gsub("ALT%-", "A-"):gsub("CTRL%-", "C-"):gsub("SHIFT%-", "S-") or "")
    if mini.SetBackdropBorderColor then
      if ready then mini:SetBackdropBorderColor(0.3, 1, 0.3, 1) else mini:SetBackdropBorderColor(0.4, 0.6, 0.8, 1) end
    end
  end

  -- what is beside the window, whichever window it is
  function P.beside()
    drawLog()
    -- the Cooking panel reads the game's Legacy tree and recipes: whatever goes wrong there is said once, not lost
    local ok, err = pcall(drawCook)
    if not ok and err ~= cookErr then cookErr = err; say("the Cooking panel couldn't be drawn: " .. tostring(err)) end
  end
  function P.waterline() return P.view ~= nil and DB.look ~= "classic" end
  function P.front() return P.waterline() and P.view.frame or win end

  local function redraw()
    if P.waterline() then
      P.view.draw()
      if P.view.frame:IsShown() then P.beside() end
      water.campSync(hasPole())
      return
    end
    if mini and mini:IsShown() then drawMini() end
    if not win or not win:IsShown() then return end
    local s = S()
    P.time:SetText(clock(s.elapsed))
    if s.state == "running" then P.time:SetTextColor(1, 1, 1) else P.time:SetTextColor(0.6, 0.6, 0.6) end
    P.toggle:SetText(s.state == "running" and "Stop" or "Start")
    lureClock()
    -- short enough for the button: ALT-CTRL-SHIFT-F12 reads A-C-S-F12 (the tooltip has it in full)
    local short = DB.key:gsub("ALT%-", "A-"):gsub("CTRL%-", "C-"):gsub("SHIFT%-", "S-")
    P.key:SetText(P.capturing and "Press a key" or (DB.key == "" and "Set key" or ("Key: " .. short)))
    P.next:SetText(mode and ("Next press: " .. MODE_TEXT[mode]) or (hasPole() and (DB.key == "" and "No key yet: click Set key" or "Key off") or "No fishing pole on"))
    local list = {}
    for name, f in pairs(s.fish) do list[#list + 1] = { name = name, n = f.n, icon = f.icon } end
    table.sort(list, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.name < b.name end)
    local caught = s.catches or 0
    P.col[1]:SetText(caught)
    P.col[2]:SetText(s.away)
    P.col[3]:SetText(s.elapsed > 60 and math.floor(caught / s.elapsed * 3600 + 0.5) or "-")
    local rank = fishingSkill()
    if rank then
      local b = fishingBonuses()
      local bonus = b.gear + b.lure + b.buffs
      P.skill:SetText(("Fishing %d |cff40ff40+ %d|r = |cffffffff%d|r"):format(rank, bonus, rank + bonus))
      P.skillFrom:SetText(("gear +%d, lure +%d, food and buffs +%d"):format(b.gear, b.lure, b.buffs))
      local lm, s = luremaster(), S()
      local seen = (s.lureCatches or 0) > 0 and (", seen |cffffffff%d%%|r |cff999999of %d|r"):format(
        math.floor((s.lureExtra or 0) / s.lureCatches * 100 + 0.5), s.lureCatches) or ""
      if not lm.known then P.luremaster:SetText("Luremaster: not read yet" .. seen)
      elseif lm.chance then P.luremaster:SetText(("Luremaster %d/%d: |cffffffff%g%%|r extra fish%s"):format(lm.rank, lm.max, lm.chance * 100, seen))
      else P.luremaster:SetText(("Luremaster %d/%d%s"):format(lm.rank, lm.max, seen)) end
    else
      P.skill:SetText("Fishing not learned"); P.skillFrom:SetText("")
    end
    local value, vendor, closed, locked = sessionValue()      -- before the lines: it looks up each kind's price
    if not value then each = {} end
    local used = 0
    for i = 1, LINES do
      local row, line = list[i], P.lines[i]
      local price = P.prices[i]
      if row and (i < LINES or #list == LINES) then
        line:SetText(("|T%s:14|t %s  |cffffffffx%d|r"):format(tostring(row.icon or 134400), row.name, row.n))
        line:Show(); used = i
        local e = each[row.name]
        if not e then price:SetText("")
        elseif e.from == "open" then price:SetText("|cff999999to open|r")
        elseif e.from == "locked" then price:SetText("|cff999999locked|r")
        elseif e.from == "vendor" then price:SetText("|cff999999" .. (e.each > 0 and money(e.each * row.n) or "-") .. "|r")
        else price:SetText(money(e.each * row.n)) end      -- what all of that kind caught fetches
        price:Show()
      elseif row then
        line:SetText(("and %d more kinds"):format(#list - LINES + 1))
        line:Show(); used = i
        price:Hide()
      else
        line:Hide(); price:Hide()
      end
    end
    local note = ""
    if not value then
      P.value:SetText("-"); P.hourly:SetText("-")
    else
      P.value:SetText(money(value))
      P.hourly:SetText(s.elapsed > 60 and money(value / s.elapsed * 3600) or "-")
      if vendor > 0 then note = note .. "  |cff999999(" .. vendor .. " no AH price)|r" end
      if closed > 0 then note = note .. "  |cff999999(" .. closed .. " to open)|r" end
      if locked > 0 then note = note .. "  |cff999999(" .. locked .. " locked)|r" end
    end
    P.total:SetText(("Total caught |cffffffff%d|r"):format(s.total or 0) .. note)
    if not s.recent then      -- a session from before the row was kept by kind: the most caught first
      s.recent = {}
      for i = 1, math.min(RECENT, #list) do
        local f = s.fish[list[i].name]
        s.recent[i] = { name = list[i].name, icon = f.icon, link = f.link }
      end
    end
    for i = 1, RECENT do
      local r, b = s.recent and s.recent[i], P.recent[i]
      if r then
        b.icon:SetTexture(r.icon or 134400)
        local f = s.fish[r.name]
        b.count:SetText(f and f.n or "")
        b.link = r.link
        b:Show()
      else
        b.link = nil
        b:Hide()
      end
    end
    win:SetHeight(TOP_LINES + 6 + used * 16)
    P.beside()
  end

  local function build()
    win = CreateFrame("Frame", "ForeverArmouryFishingWindow", UIParent, BackdropTemplateMixin and "BackdropTemplate" or nil)
    win:SetSize(W, 220)
    win:Hide()
    win:SetFrameStrata("MEDIUM"); win:SetToplevel(true)
    win:SetClampedToScreen(true)
    win:SetMovable(true); win:EnableMouse(true); win:RegisterForDrag("LeftButton")
    win:SetScript("OnDragStart", win.StartMoving)
    win:SetScript("OnDragStop", function(self)
      self:StopMovingOrSizing()
      local point, _, rel, x, y = self:GetPoint(1)
      DB.pos = { point, rel, x, y }
    end)
    if win.SetBackdrop then
      win:SetBackdrop({ bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
                        edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 14,
                        insets = { left = 3, right = 3, top = 3, bottom = 3 } })
      win:SetBackdropColor(0, 0, 0, 0.85)
      win:SetBackdropBorderColor(0.4, 0.6, 0.8, 1)
    end
    local pos = DB.pos
    if pos then win:SetPoint(pos[1], UIParent, pos[2], pos[3], pos[4]) else win:SetPoint("RIGHT", UIParent, "RIGHT", -120, 0) end

    -- Every line of text has a width and doesn't wrap, so nothing reaches past the edge: what doesn't fit ends in "...".
    local function text(font, x, y, width, justify)
      local t = win:CreateFontString(nil, "OVERLAY", font)
      t:SetPoint(justify == "RIGHT" and "TOPRIGHT" or "TOPLEFT", x, y)
      t:SetWidth(width); t:SetJustifyH(justify or "LEFT"); t:SetWordWrap(false)
      return t
    end
    text("GameFontNormal", 10, -8, 58, "LEFT"):SetText("Fishing")
    -- Cook: the Cooking panel to the window's left
    P.cook = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
    P.cook:SetSize(42, 18); P.cook:SetPoint("TOPRIGHT", -188, -5); P.cook:SetText("Cook")
    P.cook:SetScript("OnClick", function() DB.cookShown = not DB.cookShown; refresh() end)
    P.cook:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:SetText("Cooking: your Master Chef rank and its chance,\nand what this catch would fetch cooked.", 1, 1, 1)
      GameTooltip:Show()
    end)
    P.cook:SetScript("OnLeave", function() GameTooltip:Hide() end)
    -- the speaker: the splash on (waves) or off (grey); click to switch
    speaker = CreateFrame("Button", nil, win)
    speaker:SetSize(18, 18); speaker:SetPoint("TOPRIGHT", -166, -5)
    speaker.icon = speaker:CreateTexture(nil, "ARTWORK"); speaker.icon:SetAllPoints()
    speaker.icon:SetTexture("Interface\\Common\\VoiceChat-Speaker")
    speaker.waves = speaker:CreateTexture(nil, "OVERLAY"); speaker.waves:SetAllPoints()
    speaker.waves:SetTexture("Interface\\Common\\VoiceChat-On")
    speaker:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
    speaker.draw = function()
      if DB.splash then
        speaker.waves:Show(); speaker.icon:SetVertexColor(1, 1, 1)
        if speaker.icon.SetDesaturated then speaker.icon:SetDesaturated(false) end
      else
        speaker.waves:Hide(); speaker.icon:SetVertexColor(0.5, 0.5, 0.5)
        if speaker.icon.SetDesaturated then speaker.icon:SetDesaturated(true) end
      end
    end
    speaker:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    speaker:SetScript("OnClick", function(self, button)
      if button == "RightButton" then water.set(not DB.water) else setSplash(not DB.splash) end
      self:GetScript("OnEnter")(self)
    end)
    speaker:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:SetText("Splash: " .. (DB.splash and "on" or "off") .. "\nWith a pole on, the bobber is heard while the game\nis in the background, and other sounds go quiet.\nClick to switch.\n\nLine: " .. (DB.water and "on" or "off") .. "\nA soft " .. (DB.lineSound == "reel" and "reel clicks" or "water sound plays") .. " while your line is out.\nRight-click to switch.", 1, 1, 1)
      GameTooltip:Show()
    end)
    speaker:SetScript("OnLeave", function() GameTooltip:Hide() end)
    speaker.draw()
    local close = CreateFrame("Button", nil, win, "UIPanelCloseButton")
    close:SetSize(24, 24); close:SetPoint("TOPRIGHT", -2, -2)
    close:SetScript("OnClick", function() DB.shown = false; win:Hide() end)
    -- Mini: the window becomes one icon showing what the key does next (right-click the icon for the window)
    local miniBtn = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
    miniBtn:SetSize(40, 18); miniBtn:SetPoint("TOPRIGHT", -120, -5); miniBtn:SetText("Mini")
    miniBtn:SetScript("OnClick", function() setMini(true) end)
    miniBtn:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:SetText("Mini: just one icon, what the fishing key does next:\nthe lure, the food, cast or the bobber.\nRight-click the icon for this window again.", 1, 1, 1)
      GameTooltip:Show()
    end)
    miniBtn:SetScript("OnLeave", function() GameTooltip:Hide() end)

    -- Key: click it, then press the key (with Shift, Ctrl or Alt if you like) that does everything
    P.key = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
    P.key:SetSize(88, 18); P.key:SetPoint("TOPRIGHT", -28, -5)
    P.key:EnableKeyboard(false)
    local MODIFIERS = { LSHIFT = true, RSHIFT = true, LCTRL = true, RCTRL = true, LALT = true, RALT = true,
                        LMETA = true, RMETA = true, UNKNOWN = true }
    local capture
    local function onKey(_, k)
      if not P.capturing or MODIFIERS[k] then return end
      if k == "ESCAPE" or InCombatLockdown() then capture(false) return end
      DB.key = (IsAltKeyDown() and "ALT-" or "") .. (IsControlKeyDown() and "CTRL-" or "")
               .. (IsShiftKeyDown() and "SHIFT-" or "") .. k
      say("the fishing key is " .. DB.key .. ".")
      capture(false)
      update()
    end
    -- the button listens to the keyboard only while it waits for the new key: a frame with a key
    -- script takes every key press, so the script is there only then
    capture = function(on)
      P.capturing = on
      P.key:SetScript("OnKeyDown", on and onKey or nil)
      P.key:EnableKeyboard(on)
      if on and P.key.SetPropagateKeyboardInput then pcall(P.key.SetPropagateKeyboardInput, P.key, false) end
      refresh()
    end
    P.key:SetScript("OnClick", function()
      if InCombatLockdown() then say("not in a fight.") return end
      capture(not P.capturing)
    end)
    P.key:SetScript("OnHide", function() if P.capturing then capture(false) end end)
    P.key:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:SetText("Fishing key: " .. (DB.key ~= "" and DB.key or "none yet") .. "\nClick, then press the key that does everything:\nfood, lure, cast and bobber. Escape cancels.", 1, 1, 1)
      GameTooltip:Show()
    end)
    P.key:SetScript("OnLeave", function() GameTooltip:Hide() end)

    P.time = win:CreateFontString(nil, "OVERLAY", "GameFontHighlightLarge")
    P.time:SetPoint("TOPLEFT", 10, -28)

    P.toggle = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
    P.toggle:SetSize(52, 20); P.toggle:SetPoint("TOPRIGHT", -62, -26)
    P.toggle:SetScript("OnClick", function()
      local s = S()
      s.state = (s.state == "running") and "stopped" or "running"
      refresh()
    end)
    P.reset = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
    P.reset:SetSize(52, 20); P.reset:SetPoint("TOPRIGHT", -8, -26); P.reset:SetText("Reset")
    P.reset:SetScript("OnClick", function() sessionReset(); refresh() end)
    -- Gear: the pole and the rest of the fishing gear on, or (with it on) your own gear back
    P.gear = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
    P.gear:SetSize(46, 20); P.gear:SetPoint("TOPRIGHT", -116, -26); P.gear:SetText("Gear")
    P.gear:SetScript("OnClick", function() gearToggle() end)
    P.gear:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:SetText("Puts on your fishing pole and whatever in your bags\nadds Fishing: hat, boots, enchanted gloves.\nWith it on: puts your own gear back.", 1, 1, 1)
      GameTooltip:Show()
    end)
    P.gear:SetScript("OnLeave", function() GameTooltip:Hide() end)

    -- Log: the fishing log beside the window, a line a day, place and skill, the newest first
    P.log = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
    P.log:SetSize(36, 20); P.log:SetPoint("TOPRIGHT", -166, -26); P.log:SetText("Log")
    P.log:SetScript("OnClick", function() DB.logShown = not DB.logShown; refresh() end)
    P.log:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:SetText("The fishing log: each day and place you fished,\nat each Fishing skill, with casts, fish that got away\nand what the catch was worth. Reset doesn't clear it.", 1, 1, 1)
      GameTooltip:Show()
    end)
    P.log:SetScript("OnLeave", function() GameTooltip:Hide() end)

    P.next = text("GameFontDisableSmall", 10, -54, W - 20)

    -- Lure and Food: whether the key puts them on (click to switch), and how long what is on has left
    -- sized for their words ("Lure off (3:54)" the longest), the pair centred
    function P.step(field)
      if DB[field] == "off" then DB[field] = DB[field .. "Last"] or "auto" else DB[field .. "Last"] = DB[field]; DB[field] = "off" end
      if field == "lure" then skipLure = false; lureTries = 0 else skipFood = false; foodTries = 0 end
      say(field .. (DB[field] == "off" and " off: the key leaves it out." or " on: the key puts it on when it runs out."))
      if not InCombatLockdown() then update() end
      refresh()
    end
    local STEP_W, STEP_GAP = 100, 8
    local stepX = (W - 2 * STEP_W - STEP_GAP) / 2
    local function stepButton(field, x, tip)
      local b = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
      b:SetSize(STEP_W, 20); b:SetPoint("TOPLEFT", x, -70)
      b:SetScript("OnClick", function()
        P.step(field)
        lureClock()
      end)
      b:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_TOP")
        GameTooltip:SetText(tip .. "\nNow: " .. (DB[field] == "off" and "off" or "on") .. ". Click to switch.", 1, 1, 1)
        GameTooltip:Show()
      end)
      b:SetScript("OnLeave", function() GameTooltip:Hide() end)
      return b
    end
    P.lureBtn = stepButton("lure", stepX, "Lure: whether the fishing key puts a lure on\nthe pole when there is none.")
    P.foodBtn = stepButton("food", stepX + STEP_W + STEP_GAP, "Food: whether the fishing key eats fishing food\nwhen you aren't Well Fed.")
    P.lure, P.food = P.lureBtn, P.foodBtn       -- the buttons carry the timers

    -- skill: your own, what gear and consumables add, and the two together
    P.skill = text("GameFontNormal", 10, -98, W - 20)
    P.skillFrom = text("GameFontDisableSmall", 10, -114, W - 20)
    -- Luremaster: its rank and chance of an extra fish with a lure on, and how often this session's catches with a
    -- lure on brought in two or more
    P.luremaster = text("GameFontNormalSmall", 10, -130, W - 20)

    -- caught, got away, an hour: three columns centred at a quarter, a half and three quarters of the width,
    -- each number centred over its label
    P.col = {}
    for i, label in ipairs({ "Caught", "Got away", "Per hour" }) do
      local t = win:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
      t:SetText(label)
      t:SetPoint("TOP", win, "TOPLEFT", W * i / 4, -166)
      local n = win:CreateFontString(nil, "OVERLAY", "GameFontHighlightLarge")
      n:SetPoint("BOTTOM", t, "TOP", 0, 3)
      P.col[i] = n
    end

    -- what the catch is worth at the auction house
    -- (two columns like the row above: the amount over its label, centred at a third and two thirds of the width)
    local function money2(i, label)
      local n = win:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
      n:SetPoint("TOP", win, "TOPLEFT", W * i / 3, -180)
      n:SetWidth(W / 2 - 16); n:SetJustifyH("CENTER"); n:SetWordWrap(false)
      local t = win:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
      t:SetPoint("TOP", n, "BOTTOM", 0, -2); t:SetText(label)
      return n
    end
    P.value = money2(1, "Value")
    P.hourly = money2(2, "Gold per hour")
    win.value, win.hourly = P.value, P.hourly
    -- how many fish and other things were caught in all, and what has no auction price
    P.total = text("GameFontHighlightSmall", 10, -214, W - 20)

    -- one icon a kind of fish with the session's count on it, the kind caught last on the left:
    -- hover one for the item's tooltip
    P.recent = {}
    for i = 1, RECENT do
      local b = CreateFrame("Frame", nil, win)
      b:SetSize(30, 30); b:SetPoint("TOPLEFT", 10 + (i - 1) * 36, -232)
      b:EnableMouse(true)
      b.icon = b:CreateTexture(nil, "ARTWORK"); b.icon:SetAllPoints(); b.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
      b.count = b:CreateFontString(nil, "OVERLAY", "NumberFontNormal")
      b.count:SetPoint("BOTTOMRIGHT", -1, 1)
      b:SetScript("OnEnter", function(self)
        if not self.link then return end
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetHyperlink(self.link)
        GameTooltip:Show()
      end)
      b:SetScript("OnLeave", function() GameTooltip:Hide() end)
      b:Hide()
      P.recent[i] = b
    end

    P.lines = {}
    -- one line a kind: its name and count, and on the right what all of them fetch (grey: at the vendor's price)
    P.prices = {}
    local PRICE_W = 96
    for i = 1, LINES do
      local y = -TOP_LINES + 16 - i * 16
      P.lines[i] = text("GameFontNormalSmall", 10, y, W - 24 - PRICE_W)
      P.prices[i] = text("GameFontHighlightSmall", -10, y, PRICE_W, "RIGHT")
    end

    -- the mini icon: drag to move, right-click for the full window
    mini = CreateFrame("Frame", "ForeverArmouryFishingMini", UIParent, BackdropTemplateMixin and "BackdropTemplate" or nil)
    mini:SetSize(48, 48); mini:Hide()
    mini:SetFrameStrata("MEDIUM"); mini:SetClampedToScreen(true)
    mini:SetMovable(true); mini:EnableMouse(true); mini:RegisterForDrag("LeftButton")
    mini:SetScript("OnDragStart", mini.StartMoving)
    mini:SetScript("OnDragStop", function(self)
      self:StopMovingOrSizing()
      local point, _, rel, x, y = self:GetPoint(1)
      DB.miniPos = { point, rel, x, y }
    end)
    if mini.SetBackdrop then
      mini:SetBackdrop({ edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 12,
                         bgFile = "Interface\\Tooltips\\UI-Tooltip-Background", insets = { left = 2, right = 2, top = 2, bottom = 2 } })
      mini:SetBackdropColor(0, 0, 0, 0.85)
    end
    local mp = DB.miniPos
    if mp then mini:SetPoint(mp[1], UIParent, mp[2], mp[3], mp[4]) else mini:SetPoint("CENTER", UIParent, "CENTER", 0, -160) end
    mini.icon = mini:CreateTexture(nil, "ARTWORK")
    mini.icon:SetPoint("TOPLEFT", 4, -4); mini.icon:SetPoint("BOTTOMRIGHT", -4, 4)
    mini.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
    -- under the icon: what the press does, then the key (a long key like A-C-S-F12 is wider than the icon)
    mini.label = mini:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    mini.label:SetPoint("TOP", mini, "BOTTOM", 0, -1)
    mini.key = mini:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    mini.key:SetPoint("TOP", mini.label, "BOTTOM", 0, -1)
    mini:SetScript("OnMouseUp", function(_, button) if button == "RightButton" then setMini(false) end end)
    mini:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:SetText((mode and ("Next press: " .. MODE_TEXT[mode]) or "The fishing key does nothing now")
        .. "\nDrag to move. Right-click for the full window.", 1, 1, 1)
      GameTooltip:Show()
    end)
    mini:SetScript("OnLeave", function() GameTooltip:Hide() end)

    -- the clock, the waiting redraw, and once a second a look at the lure and the food buff
    local tick, sinceDraw, lureWas, fedWas, perHourTick = 0, 0, nil, nil, 0
    local driver = CreateFrame("Frame")
    driver:SetScript("OnUpdate", function(_, dt)
      if not on then return end
      local s = S()
      if s.state == "running" then s.elapsed = s.elapsed + dt end
      sinceDraw = sinceDraw + dt
      if redrawWanted and sinceDraw >= REDRAW_EVERY then
        redrawWanted, sinceDraw = false, 0
        redraw()
      end
      tick = tick + dt
      if tick < 1 then return end
      tick = 0
      if channeling and UnitChannelInfo and UnitChannelInfo("player") == nil then
        channeling = false       -- the line came in without the game saying so
        softTarget(false)
        update()
      end
      water.sync()
      local lure, fed = lureOn(), hasBuff(WELL_FED)
      if lure ~= lureWas or fed ~= fedWas or eatPressedAt then    -- while eating: every second
        if lure then
          lureTries = 0
          if applying then applying = false; cue("done") end
        end
        lureWas, fedWas = lure, fed
        if not channeling then update() end    -- update() looks at the meal
      end
      if win:IsShown() then P.time:SetText(clock(s.elapsed)); lureClock()
      elseif P.waterline() and P.view.frame:IsShown() then P.view.times() end
      -- the per-hour figures fall while nothing is caught: drawn again every few seconds while the clock runs
      perHourTick = perHourTick + 1
      if s.state == "running" and perHourTick >= 5 then perHourTick = 0; redrawWanted = true end
    end)
  end

  -- The window or the mini icon, as DB.mini says; or neither.
  local show
  show = function(v)
    local big, small = win, mini
    win:Hide(); mini:Hide()
    if P.view then P.view.frame:Hide(); P.view.mini:Hide() end
    if P.waterline() then big, small = P.view.frame, P.view.mini end
    if v then (DB.mini and small or big):Show(); redraw() end
    water.campSync(hasPole())
  end

  --[[ The game's Cooking page: while yours is open the Cooking window stands beside it, past its side tabs, or at its left
       when only that has room, and goes with it when the page is moved. P.page: it is open; P.pageAway: closed there, until
       the page is opened again. DB.cookPage = false: not there at all. DB.campPage = { dx, dy }: dragged, from the page's
       top right corner. Closed, the window is where and as it was. ]]
  local function pageOpen()
    local f, T = ProfessionsFrame, C_TradeSkillUI
    if not (f and T and f:IsShown()) or f.CraftingPage and not f.CraftingPage:IsVisible() then return false end
    for _, other in ipairs({ "IsTradeSkillLinked", "IsTradeSkillGuild" }) do
      if T[other] and T[other]() then return false end
    end
    local ok, base = pcall(T.GetBaseProfessionInfo)
    return ok and type(base) == "table" and (base.professionID == COOKING or base.parentProfessionID == COOKING)
  end
  local function pageSpot()                  -- where it stands by itself: from the page's top right corner, in the window's own units
    local f, page = P.campSmall() and P.camp.mini or P.camp.frame, ProfessionsFrame
    local k = (page:GetEffectiveScale() or 1) / (f:GetEffectiveScale() or 1)
    local tab = page.ProfessionsOverviewTab
    local dx = (tab and tab:IsShown() and tab:GetWidth() or 0) * k + 6
    local left, right, w = (page:GetLeft() or 0) * k, (page:GetRight() or 0) * k, f:GetWidth() or 320
    if right + dx + w > (UIParent:GetWidth() or 0) and left - 6 - w >= 0 then dx = left - right - 6 - w end
    return dx, 0, right, (page:GetTop() or 0) * k
  end
  local function pagePlace()
    local f, at = P.campSmall() and P.camp.mini or P.camp.frame, DB.campPage
    local dx, dy = pageSpot()
    if at then dx, dy = at[1], at[2] end
    f:ClearAllPoints(); f:SetPoint("TOPLEFT", ProfessionsFrame, "TOPRIGHT", dx, dy)
  end
  function P.pageDragged(f)                  -- let go near its own spot it goes back there
    local x, y, right, top = pageSpot()
    local dx, dy = (f:GetLeft() or 0) - right, (f:GetTop() or 0) - top
    DB.campPage = not (math.abs(dx - x) < 30 and math.abs(dy - y) < 30) and { dx, dy } or nil
    pagePlace()
  end
  function P.pageLook()
    if not P.camp then return end
    local page = ProfessionsFrame
    if page and not P.pageHooked then
      P.pageHooked = true
      local part = page.CraftingPage or page
      part:HookScript("OnShow", function() C_Timer.After(0, P.pageLook) end)
      part:HookScript("OnHide", function() C_Timer.After(0, P.pageLook) end)
    end
    local open = on and pageOpen() or false
    if open ~= (P.page or false) then P.page, P.pageAway = open, nil; update() end
  end

  -- Full or Mini, each window by itself: DB.mini is the Fishing window's, DB.campMini the Cooking window's.
  function P.campSmall() if DB.campMini == nil then return DB.mini and true or false end return DB.campMini end
  function P.campResize()
    DB.campMini = not P.campSmall()
    if P.docked then pagePlace() end
    update()
  end

  --[[ The Cooking window: beside the Fishing one, and after the pole comes off for as long as there is something to cook;
       as Mini, in the Fishing porthole's place when that is away, else at its left, until it is dragged. Closed without a pole it stays away until the next one. ]]
  function water.campSync(pole)
    local camp = P.camp
    if not camp then return end
    if pole then P.campAway = nil end
    local free = on and P.waterline() and not InCombatLockdown()
    local docked = free and P.page and not P.pageAway and DB.cookPage ~= false and true or false
    local up = on and DB.cookShown and P.waterline() and not InCombatLockdown()
      and (P.view.frame:IsShown() or P.view.mini:IsShown() or P.campOpen or not pole and DB.shown and not P.campAway and camp.busy())
    P.campUp = up and true or false          -- there without the page too
    if docked ~= (P.docked or false) then
      P.docked = docked
      if docked then pagePlace() else P.campPlace() end
    end
    local small = P.campSmall()
    local by = P.view.mini:IsShown()
    if small and not docked and not DB.campMiniPos and (by ~= P.campBy or not camp.mini:IsShown()) then P.campPlace() end
    P.campBy = by
    camp.mini:SetShown((docked or up) and small and true or false)
    camp.frame:SetShown((docked or up) and not small and true or false)
    local ok, err = pcall(camp.draw)
    if not ok and err ~= cookErr then cookErr = err; say("the Cooking window couldn't be drawn: " .. tostring(err)) end
  end
  -- the button the fishing key presses to cook now, or nil: a secure one to use a campfire kit or the oven
  function water.campKey(pole)
    local camp = P.camp
    if pole or not camp or not on or not DB.enabled or DB.key == "" then return nil end
    if not (camp.frame:IsShown() or camp.mini:IsShown()) then return nil end
    local macro, what = camp.hob.macro()
    if macro and what == "cook" then return "ForeverArmouryFishingUnform" end   -- a form to leave, then the cooking
    if macro then
      if not InCombatLockdown() then P.kitBtn:SetAttribute("macrotext", macro) end
      return "ForeverArmouryFishingKit"
    end
    return (what == "cooking" or what == "cook" or what == "kit" or what == "open" or what == "buy") and "ForeverArmouryFishingCook" or nil
  end

  --[[ The two windows put away with their X, and opened and put away from the minimap icon. A Cooking window opened there
       (P.campOpen) stays until it is closed, with a pole on or not and with nothing to cook too. ]]
  local function used(which) if FA.Minimap then FA.Minimap.Used(which) end end
  function P.closeCamp()
    if P.docked then
      P.pageAway = true
      if not P.campUp then used("cook"); update(); return end
    end
    P.campOpen = nil
    if P.view.frame:IsShown() or P.view.mini:IsShown() then DB.cookShown = false else P.campAway = true end
    used("cook"); update(); refresh()
  end
  function P.closeFish()
    if P.camp and (P.camp.frame:IsShown() or P.camp.mini:IsShown()) then P.campOpen = true end         -- it closes by itself, not with this one
    DB.shown = false; used("fishing"); show(false); update()
  end
  function P.showing(which)
    if which == "cook" then
      if P.waterline() and P.camp then return P.camp.frame:IsShown() or P.camp.mini:IsShown() end
      return cookFrame ~= nil and cookFrame:IsShown() and P.front():IsShown()
    end
    return P.front():IsShown() or (P.waterline() and P.view.mini or mini):IsShown()
  end
  function P.flip(which)
    local up = P.showing(which)
    if which ~= "cook" then
      if up then P.closeFish() else DB.shown = true; show(true); update() end
    elseif not (P.waterline() and P.camp) then
      DB.cookShown = not up
      if DB.cookShown and not P.front():IsShown() then DB.shown, DB.mini = true, false; show(true) end
      refresh()
    elseif up then P.closeCamp()
    else DB.cookShown, P.campAway, P.pageAway = true, nil, nil; if not P.page or DB.cookPage == false then P.campOpen = true end; used("cook"); update(); refresh() end
  end

  -- What the Waterline window shows and does, and its right-click menu.
  local function waterline()
    if not (FA.Waterline and FA.Waterline.New) then return end
    local api = {
      db = function() return DB end, session = S, hasPole = hasPole, out = function() return channeling end,
      value = function()
        local total, vendor, closed, locked = sessionValue()
        return total, vendor, closed, locked, each
      end,
      next = function() return mode, mode == "wait" and lastFood or modeItem end,
      looks = function(f)
        local id = f.link and tonumber(tostring(f.link):match("item:(%d+)"))
        if not id then return nil, false end
        local _, _, _, slot, _, class, sub = itemInstant(id)
        return id, opening(f.link) or false, class, sub, slot
      end,
      skill = function()
        local rank = fishingSkill()
        if rank then return rank, fishingBonuses(), luremaster() end
      end,
      lure = function()
        local has, ms = GetWeaponEnchantInfo()
        return has == true and hasPole() and type(ms) == "number" and math.floor(ms / 1000) or nil
      end,
      food = function() local left = buffLeft(WELL_FED); return left and math.floor(left), eatPressedAt ~= nil end,
      -- pressed just now, or still being put on (a stop halfway leaves applying set)
      luring = function() return applying and (GetTime() - (water.lureAt or 0) < 1 or UnitCastingInfo ~= nil and UnitCastingInfo("player") ~= nil) end,
      clock = function(sec) return sec < 3600 and ("%d:%02d"):format(math.floor(sec / 60), sec % 60) or clock(sec) end,
      gold = gold, itemIcon = itemIcon, say = say, step = P.step, close = P.closeFish, closeCamp = P.closeCamp,
      setKey = function(k) DB.key = k; say("the fishing key is " .. k .. "."); update() end,
      saved = function(field, f)
        if (field == "campPos" or field == "campMiniPos") and P.docked then P.pageDragged(f) return end
        local point, _, rel, x, y = f:GetPoint(1); DB[field] = { point, rel, x, y } end,
      place = function(field, f)
        local pos = DB[field]
        f:ClearAllPoints()
        if pos then f:SetPoint(pos[1], UIParent, pos[2], pos[3], pos[4])
        elseif field == "pos" then f:SetPoint("RIGHT", UIParent, "RIGHT", -120, 0)
        elseif field == "campMiniPos" then
          if P.view.mini:IsShown() then f:SetPoint("RIGHT", P.view.mini, "LEFT", -10, 0) else P.placeAt("miniPos", f) end
        elseif field == "campPos" then f:SetPoint("TOPRIGHT", P.view.frame, "TOPLEFT", -6, 0)
        else f:SetPoint("CENTER", UIParent, "CENTER", 0, -160) end
      end,
    }
    P.placeAt = api.place
    function api.resize() setMini(not DB.mini) end
    api.campResize = P.campResize
    function api.items(capture)
      local s = S()
      local function word(v) return v and "on" or "off" end
      local fishing = P.view.frame:IsShown() or P.view.mini:IsShown()
      local camp = P.camp and (P.camp.frame:IsShown() or P.camp.mini:IsShown())
      local alone = camp and not fishing
      local function cooking()
        if P.docked then P.closeCamp() return end
        if fishing then P.campOpen = nil; DB.cookShown = not DB.cookShown
        elseif camp then P.campOpen = nil; P.campAway = true
        else P.campOpen = true; P.campAway = nil; DB.cookShown = true end
        update(); refresh()
      end
      local function open(field) return function() DB[field] = not DB[field]; if DB.mini then setMini(false) end; refresh() end end
      return {
        { s.state == "running" and "Stop" or "Start", nil, function() s.state = s.state == "running" and "stopped" or "running"; refresh() end },
        { "Reset", nil, function() sessionReset(); refresh() end }, false,
        { "Lure", word(DB.lure ~= "off"), function() P.step("lure") end },
        { "Food", word(DB.food ~= "off"), function() P.step("food") end },
        { hasPole() and DB.worn and "Put your own gear back" or "Put fishing gear on", nil, function() gearToggle() end }, false,
        { "Splash", word(DB.splash), function() setSplash(not DB.splash) end },
        { "Line sound", word(DB.water), function() water.set(not DB.water) end }, false,
        { "Cooking", word(P.docked or alone or fishing and DB.cookShown), cooking },
        { "Cook everything", word(DB.cookAll), function() DB.cookAll = not DB.cookAll; if P.camp then P.camp.hob.stale() end; update(); refresh() end },
        { "On the Cooking page", word(DB.cookPage ~= false), function() DB.cookPage = DB.cookPage == false; P.pageAway = nil; update() end }, { "Log", word(DB.logShown), open("logShown") }, false,
        { "Fishing key", DB.key ~= "" and DB.key or "none", capture },
        { (alone and P.campSmall() or not alone and DB.mini) and "Full size" or "Mini", nil, alone and P.campResize or api.resize },
        { "Close", nil, function()
          used(alone and "cook" or "fishing")
          P.campOpen = nil; P.pageAway = true; DB.shown = false; show(false)
          say("closed. " .. (FA.Minimap and FA.Minimap.Shown() and "The minimap icon" or "/fa fishing") .. " brings it back.")
        end },
      }
    end
    function P.campPlace() api.place("campPos", P.camp.frame); api.place("campMiniPos", P.camp.mini) end
    P.view = FA.Waterline.New(api)
    if FA.Campfire and FA.Campfire.New then
      local more = { water = P.view, cooked = cookedValue, chef = masterChef, speed = function() return cookingGear() end, count = itemCount,
                     link = itemLink, itemName = itemName, pole = hasPole, keyed = function() return water.campKey(hasPole()) end, update = update, secure = secureButton }
      P.camp = FA.Campfire.New(setmetatable(more, { __index = api }))
      P.kitBtn = secureButton("ForeverArmouryFishingKit")
      P.kitBtn:SetAttribute("type", "macro")
      P.kitBtn:SetScript("PreClick", function(_, _, down) if actingClick(down) then P.camp.hob.placing() end end)
      -- in a form the game won't cook in, the key presses this one: it leaves the form, then cooks
      P.formBtn = secureButton("ForeverArmouryFishingUnform")
      P.formBtn:SetAttribute("type", "macro")
      P.formBtn:SetAttribute("macrotext", FA.UNFORM)
      P.formBtn:SetScript("PostClick", function(_, _, down) if actingClick(down) then P.camp.hob.step() end end)
      local btn = CreateFrame("Button", "ForeverArmouryFishingCook", UIParent)
      btn:RegisterForClicks("AnyDown")
      btn:SetScript("OnClick", function(_, _, down) if down ~= false then P.camp.hob.step() end end)
    end
    --[[ What the angler holds up: the first catch ever of a kind, or one worth more than any before. DB.trophies = { kinds =
         { [item id] = true }, best = copper, bestID }; it begins with what the session has, and grey things don't count. ]]
    local function proud()
      local T, pick, pickWorth = DB.trophies, nil, nil
      if not T then
        T = { kinds = {}, best = 0 }
        DB.trophies = T
        for _, f in pairs(S().fish) do
          local id = f.link and tonumber(tostring(f.link):match("item:(%d+)"))
          -- what has just come in is in the session already
          local now
          for i = 1, GetNumLootItems() do now = now or GetLootSlotLink(i) == f.link and f.n <= (tonumber(select(3, GetLootSlotInfo(i))) or 1) end
          if id and not now then
            local worth = priceOf(f.link) or 0
            T.kinds[id] = true
            if worth > T.best then T.best, T.bestID = worth, id end
          end
        end
      end
      for i = 1, GetNumLootItems() do
        local link = GetLootSlotLink(i)
        local id = link and tonumber(tostring(link):match("item:(%d+)"))
        if id and select(5, GetLootSlotInfo(i)) ~= 0 then
          local worth = priceOf(link) or 0
          local new = not T.kinds[id] or worth > T.best and id ~= T.bestID
          T.kinds[id] = true
          if worth > T.best then T.best, T.bestID = worth, id end
          if new and (not pick or worth > pickWorth) then pick, pickWorth = { link = link }, worth end
        end
      end
      return pick
    end
    water.landed = function(name)
      local ok, held = pcall(proud)
      if P.waterline() then P.view.strike(name, ok and held or nil) end
    end
  end
  setMini = function(v)
    if DB.campMini == nil then DB.campMini = DB.mini and true or false end      -- the Cooking window stays as it is
    DB.mini = v and true or false
    DB.shown = true
    show(hasPole() or P.waterline() or not DB.mini)
  end

  ------------------------------------------------------------------------
  -- events
  ------------------------------------------------------------------------
  local ev = CreateFrame("Frame")
  local poleWas = false
  local keyDownSaid = false

  -- "Your fish got away!": whichever way the game says it (an event, or the line in the middle of
  -- the screen), counted once
  local escapedAt = 0
  local function gotAway(from, text)
    if not on or type(text) ~= "string" then return end
    local hit = text == ESCAPED or text:lower():find("fish got away", 1, true) ~= nil
    if DB and DB.debug and (hit or text:lower():find("fish", 1, true)) then
      say(("debug: %s \"%s\" - session %s%s"):format(from, text, S().state, hit and ", a got-away" or ""))
    end
    if not hit or not DB or GetTime() - escapedAt < 1 then return end
    escapedAt = GetTime()
    logAway()
    if S().state ~= "running" then return end
    S().away = S().away + 1
    water.landed(nil)
    if refresh then refresh() end
  end
  if UIErrorsFrame and hooksecurefunc then
    pcall(hooksecurefunc, UIErrorsFrame, "AddMessage", function(_, text) gotAway("screen", text) end)
  end

  ------------------------------------------------------------------------
  -- the fishing gear
  ------------------------------------------------------------------------
  -- When the pole goes on, whatever in your bags adds more Fishing than what you wear in the same
  -- place is put on too: a hat, boots, gloves with a Fishing enchant. What it adds is read from the
  -- item's tooltip, enchant included. What you wore is remembered (in the saved variables) and put
  -- back when the pole comes off. Armour can't be changed in a fight: then it waits for the fight to end.
  local SLOT_OF = { INVTYPE_HEAD = 1, INVTYPE_NECK = 2, INVTYPE_SHOULDER = 3, INVTYPE_CHEST = 5, INVTYPE_ROBE = 5,
                    INVTYPE_WAIST = 6, INVTYPE_LEGS = 7, INVTYPE_FEET = 8, INVTYPE_WRIST = 9, INVTYPE_HAND = 10,
                    INVTYPE_FINGER = 11, INVTYPE_TRINKET = 13, INVTYPE_CLOAK = 15 }
  local HANDS, MAINHAND, OFFHAND = 10, 16, 17

  local function bagSlots(bag)
    return (C_Container and C_Container.GetContainerNumSlots and C_Container.GetContainerNumSlots(bag))
        or (GetContainerNumSlots and GetContainerNumSlots(bag)) or 0
  end
  local function bagItemID(bag, slot)
    if C_Container and C_Container.GetContainerItemID then return C_Container.GetContainerItemID(bag, slot) end
    if GetContainerItemID then return GetContainerItemID(bag, slot) end
  end
  -- what an item adds to Fishing, by its tooltip (the lure on a pole is not the item's own)
  local function fishingOf(kind, a, b)
    local n = 0
    for _, t in ipairs(fishingLines(kind, a, b)) do
      if not t:find("Lure", 1, true) then n = n + (tonumber(t:match("%+%s*(%d+)")) or 0) end
    end
    return n
  end
  local function remember(inv)
    DB.worn = DB.worn or {}
    if DB.worn[inv] == nil then DB.worn[inv] = GetInventoryItemID("player", inv) or false end
  end
  -- true when the item from the bag was sent to its place. keep: what it takes the place of is
  -- remembered, to be put back later
  local function wearFromBag(bag, slot, inv, keep)
    local pick = (C_Container and C_Container.PickupContainerItem) or PickupContainerItem
    if not (pick and EquipCursorItem) then return false end
    if GetCursorInfo and GetCursorInfo() then return false end    -- you are holding something: it isn't dropped
    local ok = pcall(pick, bag, slot)
    if ok and CursorHasItem and not CursorHasItem() then ok = false end
    if ok then
      if keep then
        remember(inv)
        if inv == MAINHAND then remember(OFFHAND) end    -- a pole takes both hands
      end
      ok = pcall(EquipCursorItem, inv)
    end
    if not GetCursorInfo or GetCursorInfo() then ClearCursor() end    -- still held: it didn't go on
    return ok
  end

  local gearWaiting            -- "on" or "back": couldn't be done in the fight, done when it ends

  -- The changes are made one at a time, each when the one before has landed: asked for in the same
  -- moment, only one of them takes.
  -- a job: { id, inv (the place it goes), bag, slot (where it was seen), keep, name }
  local gearJobs, gearBusy, gearDone = {}, false, nil
  local function gearActive() return gearBusy or #gearJobs > 0 end
  local function findInBags(job)
    if job.bag and bagItemID(job.bag, job.slot) == job.id then return job.bag, job.slot end
    for bag = 0, 4 do
      for slot = 1, bagSlots(bag) do
        if bagItemID(bag, slot) == job.id then return bag, slot end
      end
    end
  end
  local gearStep
  local function gearLanded(job, deadline)
    if GetInventoryItemID("player", job.inv) == job.id then
      job.ok = true
    elseif GetTime() < deadline and not InCombatLockdown() then
      C_Timer.After(0.1, function() gearLanded(job, deadline) end)
      return
    end
    gearBusy = false
    gearStep()
  end
  gearStep = function()
    if gearBusy then return end
    local job = table.remove(gearJobs, 1)
    if not job then
      local done = gearDone
      gearDone = nil
      if done then done() end
      return
    end
    if InCombatLockdown() then        -- a fight began: the rest when it ends
      gearWaiting = job.back and "back" or "on"
      gearJobs, gearDone = {}, nil
      return
    end
    if GetInventoryItemID("player", job.inv) == job.id then
      job.ok = true
      return gearStep()
    end
    local bag, slot = findInBags(job)
    if bag and wearFromBag(bag, slot, job.inv, job.keep) then
      gearBusy = true
      gearLanded(job, GetTime() + 2)
    else
      return gearStep()
    end
  end
  local function gearNames(jobs, ok)
    local out = {}
    for _, j in ipairs(jobs) do
      if (j.ok or false) == ok then out[#out + 1] = j.name end
    end
    return table.concat(out, ", ")
  end

  -- what the bags hold for fishing: the best pole, and by place the item that adds the most
  local function gearSee()
    local best, pole, gloves = {}, nil, {}
    local custom = type(DB.gloves) == "number" and DB.gloves or nil
    for bag = 0, 4 do
      for slot = 1, bagSlots(bag) do
        local id = bagItemID(bag, slot)
        if id then
          local _, _, _, loc, _, class, sub = itemInstant(id)
          local inv = loc and SLOT_OF[loc]
          if class == 2 and sub == 20 then
            local n = fishingOf("bag", bag, slot)
            if not pole or n > pole.n then pole = { id = id, bag = bag, slot = slot, n = n, inv = MAINHAND } end
          elseif inv then
            local n = fishingOf("bag", bag, slot)
            if inv == HANDS then gloves[#gloves + 1] = { id = id, n = n } end
            if inv == HANDS and custom then n = (id == custom) and n + 1000 or 0 end   -- the pair you named, whatever it adds
            if inv == HANDS and DB.gloves == "off" then n = 0 end
            if n > 0 and (not best[inv] or n > best[inv].n) then best[inv] = { id = id, bag = bag, slot = slot, n = n, inv = inv } end
          end
        end
      end
    end
    -- what is worn in the same places
    for inv, b in pairs(best) do
      local wornId = GetInventoryItemID("player", inv)
      b.worn = wornId and fishingOf("inv", inv) or 0
      if inv == HANDS and custom then b.worn = (wornId == custom) and b.worn + 1000 or 0 end
    end
    return best, pole, gloves
  end

  -- withPole: also put the best pole on (the Gear button and /fa fishing gear; the pole going on doesn't need it)
  -- loud: say what went on and what didn't
  local function gearOn(withPole, loud)
    if not on or gearActive() then return end
    if InCombatLockdown() then gearWaiting = "on" return end
    gearWaiting = nil
    local best, pole = gearSee()
    local jobs = {}
    if withPole and pole and not hasPole() then
      jobs[#jobs + 1] = pole
    end
    for _, inv in ipairs({ 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 13, 15 }) do
      local b = best[inv]
      if b and b.n > b.worn then jobs[#jobs + 1] = b end
    end
    for _, j in ipairs(jobs) do j.keep, j.name = true, itemName(j.id) end
    if #jobs == 0 then
      if loud then say((hasPole() or not withPole) and "the best fishing gear is already on." or "no fishing pole in your bags.") end
      return
    end
    gearJobs = { unpack(jobs) }      -- the run takes them off its own list
    gearDone = function()
      local on, off = gearNames(jobs, true), gearNames(jobs, false)
      if loud and on ~= "" then say("fishing gear on: " .. on .. ".") end
      if (loud or DB.debug) and off ~= "" then say("didn't go on: " .. off .. ".") end
    end
    gearStep()
  end

  -- your own gear back. weapons: also what the pole took the place of (not when you changed weapon yourself)
  local function gearBack(weapons, loud)
    if not on or gearActive() then return end
    if not DB.worn then
      if loud then say("nothing to put back.") end
      return
    end
    if InCombatLockdown() then gearWaiting = "back" return end
    gearWaiting = nil
    local jobs = {}
    for _, inv in ipairs({ MAINHAND, OFFHAND, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 13, 15 }) do
      local id = DB.worn[inv]
      local weapon = (inv == MAINHAND or inv == OFFHAND)
      if id and GetInventoryItemID("player", inv) ~= id and (weapons or not weapon) then
        jobs[#jobs + 1] = { id = id, inv = inv, back = true, name = itemName(id) }
      end
    end
    gearJobs = { unpack(jobs) }      -- the run takes them off its own list
    gearDone = function()
      local left = false
      for _, j in ipairs(jobs) do
        if not j.ok and itemCount(j.id) > 0 then left = true end   -- still yours but didn't go on: kept for the next time
      end
      if not left then DB.worn = nil end
      local on, off = gearNames(jobs, true), gearNames(jobs, false)
      if loud then say(on ~= "" and ("back on: " .. on .. ".") or "nothing to put back.") end
      if (loud or DB.debug) and off ~= "" then say("didn't go back on: " .. off .. ".") end
    end
    gearStep()
  end

  -- /fa fishing gear list: what the addon sees, to tell why something doesn't go on
  local function gearList()
    local best, pole, gloves = gearSee()
    say("fishing gear as the addon sees it:")
    out("  pole: " .. (hasPole() and "on" or (pole and (itemName(pole.id) .. " in your bags") or "none on, none in your bags")))
    local any = false
    for _, inv in ipairs({ 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 13, 15 }) do
      local b = best[inv]
      if b then
        any = true
        out(("  place %d: %s in your bags adds %d, what you wear adds %d"):format(inv, itemName(b.id), b.n % 1000, b.worn % 1000))
      end
    end
    if not any then out("  nothing else in your bags adds Fishing.") end
    for _, g in ipairs(gloves) do
      out(("  gloves in your bags: %s, Fishing +%d"):format(itemName(g.id), g.n))
    end
    if GetInventoryItemID("player", HANDS) then
      out(("  gloves you wear: %s, Fishing +%d"):format(itemName(GetInventoryItemID("player", HANDS)), fishingOf("inv", HANDS)))
      for _, t in ipairs(fishingLines("inv", HANDS)) do out("    \"" .. t .. "\"") end
    end
    out("  gloves setting: " .. (type(DB.gloves) == "number" and itemName(DB.gloves) or tostring(DB.gloves)))
  end

  gearToggle = function()
    if InCombatLockdown() then say("not in a fight.") return end
    if gearActive() then return end
    if hasPole() and DB.worn then gearBack(true, true) else gearOn(true, true) end
  end

  local function onEquip()
    if not on then return end
    P.gearChanged()
    local pole = hasPole()
    if pole ~= poleWas then
      poleWas = pole
      if DB.gear then
        if pole then gearOn(false) else gearBack(false) end
      end
      if not pole then softTarget(false) end
      splash(pole)
      if DB.shown then show(pole) end
    end
    update()
  end

  -- The saved variables with anything a new version added filled in, and the window.
  for k, v in pairs(DEFAULTS) do if DB[k] == nil then DB[k] = deepCopy(v) end end
  if type(DB.session) ~= "table" or type(DB.session.fish) ~= "table" then sessionReset() end
  if S().recent and S().recent[1] and not S().recent[1].name then S().recent = nil end   -- the row as it was kept before
  if DB.v ~= 2 then      -- earlier versions stopped the session at every reload: let the next cast pick it up
    DB.v = 2
    if S().state == "stopped" then S().state = "paused" end
  end
  if S().total == nil then      -- a session from before the total was kept: what it holds now
    local n = 0
    for _, f in pairs(S().fish) do n = n + f.n end
    S().total = n
  end
  if S().state == "running" then S().state = "paused" end    -- the clock doesn't run while you were away: the next cast picks it up
  build()
  waterline()

  -- What a login does, and the part being turned on: a look at the pole, the gear and the key.
  -- The settings are the account's, the recipes a character's: each has its own list (DB.cookbooks, the others').
  local function ownBook()
    local name = UnitName and UnitName("player")
    if not name then return end
    local me = name .. "-" .. (GetRealmName and GetRealmName() or "")
    if DB.cookTimesV ~= 2 then DB.cookTimes, DB.cookTimesV = nil, 2 end      -- timed with the gear taken off wrongly
    local of = DB.cookbookOf
    if of and of ~= me then
      DB.cookbooks = DB.cookbooks or {}
      DB.cookbooks[of] = DB.cookbook
      DB.cookbook, DB.cookbooks[me] = DB.cookbooks[me], nil
      if P.camp then P.camp.hob.stale() end
    end
    DB.cookbookOf = me
  end
  local function enterWorld()
    ownBook()
    C_Timer.After(1, function()
      if not on then return end
      if channeling and UnitChannelInfo and UnitChannelInfo("player") == nil then channeling = false end
      if not channeling then softTarget(false) end   -- settings left over from a crash mid-cast
      poleWas = not hasPole()      -- so the first look counts as a change
      onEquip()
      if cvarGet("ActionButtonUseKeyDown") == "0" and not keyDownSaid then
        keyDownSaid = true
        say("the game is set to act when a key comes up, so the fishing key does too. To act on the press, turn on \"Cast action keybinds on key down\" in the game's options.")
      end
      if ForeverAnglerDB and ForeverAnglerDB.enabled and DB.enabled and (ForeverAnglerDB.key or "F") == DB.key then
        say("Forever Angler's one-key fishing is on the same key (" .. DB.key .. "). Type /angler off so the two don't fight over it.")
      end
    end)
  end

  ev:SetScript("OnEvent", function(_, e, a1, a2, a3)
    if e == "PLAYER_ENTERING_WORLD" then
      enterWorld()
    elseif e == "UNIT_SPELLCAST_CHANNEL_START" or e == "UNIT_SPELLCAST_CHANNEL_STOP" then
      if not a3 or spellName(a3) ~= FISHING then return end
      channeling = (e == "UNIT_SPELLCAST_CHANNEL_START")
      if channeling then
        local s = S()
        if s.state == "idle" or s.state == "paused" then s.state = "running" end   -- a cast starts the clock, unless you pressed Stop
        if s.state == "running" then s.casts = s.casts + 1 end
        logCast()
        splashKeep()
      else
        softTarget(false)
      end
      water.sync()
      update()
    elseif e == "PLAYER_REGEN_DISABLED" then
      ClearOverrideBindings(owner)       -- in a fight the key is yours again
      if P.camp then P.camp.uncover() end
      mode = nil
      eatPressedAt, eatStartedAt = nil, nil   -- a meal a fight broke into doesn't count against the food
    elseif e == "PLAYER_REGEN_ENABLED" then
      C_Timer.After(0.2, function()
        if not channeling then softTarget(false) end   -- settings that couldn't go back in the fight
        if gearWaiting == "on" and hasPole() then gearOn(false)
        elseif gearWaiting == "back" and not hasPole() then gearBack(false)
        else gearWaiting = nil end
        update()
      end)
    elseif e == "PLAYER_EQUIPMENT_CHANGED" then
      C_Timer.After(0.2, onEquip)
    elseif e == "UNIT_INVENTORY_CHANGED" or e == "UNIT_AURA" or e == "BAG_UPDATE_DELAYED" then
      if lureOn() then
        lureTries = 0
        if applying then applying = false; cue("done") end
      end
      if P.camp and e == "BAG_UPDATE_DELAYED" then P.camp.hob.stale() end
      if not channeling then update() end      -- update() looks at the meal
    elseif e == "UPDATE_SHAPESHIFT_FORM" then
      if not channeling then update() end      -- a form taken or left: the cooking key is another button
    elseif e == "UNIT_SPELLCAST_START" then
      if a3 and isRecipe(a3) and UnitCastingInfo then          -- a cook: its real time
        local _, _, _, from, to = UnitCastingInfo("player")
        if tonumber(from) and tonumber(to) then cookTimeSeen(a3, (to - from) / 1000, true) end
      end
      if a3 and P.camp and (isRecipe(a3) or P.camp.hob.places(a3)) then
        local from, to
        if UnitCastingInfo then from, to = select(4, UnitCastingInfo("player")) end
        P.camp.hob.began(a3, from, to)
        update()
      end
    elseif e == "UNIT_SPELLCAST_SUCCEEDED" or e == "UNIT_SPELLCAST_INTERRUPTED" then
      if a3 and P.camp and (isRecipe(a3) or P.camp.hob.places(a3)) then
        P.camp.hob.ended(a3, e == "UNIT_SPELLCAST_SUCCEEDED")
        C_Timer.After(0.9, update)
      end
    elseif e == "NEW_RECIPE_LEARNED" then
      if P.camp and tonumber(a1) then P.camp.hob.learned(a1); update() end
    elseif e == "TRADE_SKILL_CLOSE" then
      if P.camp then P.camp.hob.window(false); P.pageLook(); update() end
    elseif e == "MERCHANT_SHOW" or e == "MERCHANT_UPDATE" or e == "MERCHANT_CLOSED" then
      if P.camp then P.camp.hob.vendor(e ~= "MERCHANT_CLOSED"); update() end
    elseif e == "TRADE_SKILL_SHOW" or e == "TRADE_SKILL_LIST_UPDATE" then
      C_Timer.After(0, P.pageLook)
      C_Timer.After(0.5, function()
        readCookbook()
        P.pageLook()
        if P.camp and e == "TRADE_SKILL_SHOW" then
          local ok, base = pcall(C_TradeSkillUI.GetBaseProfessionInfo)
          P.camp.hob.window(ok and type(base) == "table" and (base.professionID == COOKING or base.parentProfessionID == COOKING))
          update()
        end
      end)
    elseif e == "SKILL_LINES_CHANGED" then
      refresh()
    elseif e == "LOOT_READY" then
      if IsFishingLoot and IsFishingLoot() then
        recordLoot(); refresh()
      else
        local opened, from = openedLoot()
        if opened then recordLoot(true, from); refresh() end
      end
    elseif e == "LOOT_CLOSED" then
      lootSeen = false
    elseif e == "UI_ERROR_MESSAGE" or e == "UI_INFO_MESSAGE" or e == "CHAT_MSG_SYSTEM" then
      gotAway(e, a1); gotAway(e, a2)
    elseif e == "PLAYER_LOGOUT" then
      softTarget(false)
      water.stop(0)
      splash(false)      -- the game writes its settings at logout: yours, not the splash's
    end
  end)

  -- The part's switch. On: the events are heard and the pole is looked at. Off: nothing is heard, the key is yours
  -- again, the game's settings are as you had them and the window is away. What was built stays, unused.
  local function turnOn()
    if on then return end
    on = true
    for _, name in ipairs({ "PLAYER_ENTERING_WORLD", "PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED",
                            "PLAYER_EQUIPMENT_CHANGED", "BAG_UPDATE_DELAYED", "MERCHANT_SHOW", "MERCHANT_UPDATE", "MERCHANT_CLOSED", "TRADE_SKILL_SHOW", "TRADE_SKILL_CLOSE", "TRADE_SKILL_LIST_UPDATE", "NEW_RECIPE_LEARNED", "LOOT_READY", "LOOT_CLOSED",
                            "UI_ERROR_MESSAGE", "UI_INFO_MESSAGE", "CHAT_MSG_SYSTEM", "PLAYER_LOGOUT", "SKILL_LINES_CHANGED", "UPDATE_SHAPESHIFT_FORM" }) do pcall(ev.RegisterEvent, ev, name) end
    for _, name in ipairs({ "UNIT_SPELLCAST_CHANNEL_START", "UNIT_SPELLCAST_CHANNEL_STOP", "UNIT_SPELLCAST_START", "UNIT_SPELLCAST_SUCCEEDED",
                            "UNIT_SPELLCAST_INTERRUPTED", "UNIT_INVENTORY_CHANGED",
                            "UNIT_AURA" }) do pcall(ev.RegisterUnitEvent, ev, name, "player") end
    enterWorld()
  end
  local function turnOff()
    if not on then return end
    on = false
    ev:UnregisterAllEvents()
    channeling, eatPressedAt, eatStartedAt, applying = false, nil, nil, false
    gearJobs, gearBusy, gearDone, gearWaiting = {}, false, nil, nil
    mode = nil
    if not InCombatLockdown() then
      ClearOverrideBindings(owner)
      softTarget(false)
    end
    water.sample = nil
    water.stop()
    splash(false)
    if S().state == "running" then S().state = "paused" end
    show(false)
  end

  ------------------------------------------------------------------------
  -- /fa fishing
  ------------------------------------------------------------------------
  local function setItem(field, arg, list)
    if arg == "" then
      local v = DB[field]
      say(field .. ": " .. (type(v) == "number" and itemName(v) or v))
      return
    end
    if arg == "auto" or arg == "off" then
      DB[field] = arg
    else
      local id = tonumber(arg:match("item:(%d+)") or arg)
      if not id then
        for _, row in ipairs(list) do
          if itemName(row[1]):lower() == arg:lower() then id = row[1] break end
        end
      end
      if not id then say("shift-click the item into the chat line after /fa fishing " .. field .. ", or use auto or off.") return end
      DB[field] = id
    end
    if field == "lure" then skipLure = false; lureTries = 0 else skipFood = false; foodTries = 0 end
    local v = DB[field]
    say(field .. ": " .. (type(v) == "number" and itemName(v) or v))
    update()
  end

  local function command(msg)
    msg = (msg or ""):gsub("^%s+", ""):gsub("%s+$", "")
    local cmd, arg = msg:match("^(%S*)%s*(.-)$")
    cmd = cmd:lower()
    if cmd == "" then
      DB.shown = true; show(true)
    elseif cmd == "key" and (arg:lower() == "on" or arg:lower() == "off") then
      if InCombatLockdown() then say("not in a fight.") return end
      DB.enabled = (arg:lower() == "on")
      say("the fishing key is " .. arg:lower() .. ".")
      update()
    elseif cmd == "key" and arg ~= "" then
      if InCombatLockdown() then say("not in a fight.") return end
      DB.key = arg:upper()
      say("the fishing key is " .. DB.key .. ".")
      update()
    elseif cmd == "lure" then setItem("lure", arg, LURES)
    elseif cmd == "food" then setItem("food", arg, FOODS)
    elseif cmd == "gear" and (arg == "on" or arg == "off") then
      DB.gear = (arg == "on")
      say("fishing gear with the pole: " .. arg .. ".")
      if DB.gear and hasPole() then gearOn(false) end
    elseif cmd == "gear" and arg == "back" then
      if InCombatLockdown() then say("not in a fight.") return end
      gearBack(true, true)
    elseif cmd == "gear" and arg == "list" then
      gearList()
    elseif cmd == "gear" then
      if InCombatLockdown() then say("not in a fight.") return end
      gearOn(true, true)
    elseif cmd == "gloves" then
      if arg == "auto" or arg == "off" then
        DB.gloves = arg
      elseif arg ~= "" then
        local id = tonumber(arg:match("item:(%d+)") or arg)
        local _, _, _, loc
        if id then _, _, _, loc = itemInstant(id) end
        if loc ~= "INVTYPE_HAND" then say("shift-click a pair of gloves into the chat line after /fa fishing gloves, or use auto or off.") return end
        DB.gloves = id
      end
      local v = DB.gloves
      say("fishing gloves: " .. (type(v) == "number" and itemName(v) or v))
      if arg ~= "" and DB.gear and hasPole() then gearOn(false) end
    elseif cmd == "loot" and (arg == "on" or arg == "off") then
      DB.autoLoot = (arg == "on"); say("looting the catch by itself: " .. arg .. ".")
    elseif cmd == "mini" and (arg == "on" or arg == "off" or arg == "") then
      setMini(arg == "" and not DB.mini or arg == "on")
      say(DB.mini and "mini: one icon shows what the key does next. Right-click it for the window." or "the full window.")
    elseif cmd == "log" then
      local n = tonumber(arg) or 10
      if #DB.log == 0 then say("the log is empty: each cast is logged by day, place and Fishing skill.") end
      for i = math.max(1, #DB.log - n + 1), #DB.log do
        local l = DB.log[i]
        local names = logNoPrice(l)
        say(("%s %s, skill %s: %d casts, got away %s, worth %s%s"):format(l.d, logPlace(l), logSkillText(l), l.casts,
          logAwayText(l), money(l.value), #names > 0 and (" (no auction price: " .. table.concat(names, ", ") .. ")") or ""))
      end
    elseif cmd == "look" and (arg == "classic" or arg == "waterline") then
      DB.look = arg
      for _, f in ipairs({ logFrame or false, cookFrame or false }) do if f then f:Hide() end end
      logFrame, cookFrame = nil, nil       -- made again in the new look's colours, beside its window
      if arg == "waterline" and not P.view then say("the Waterline window isn't there: close the game and start it again.") end
      local pos = DB.pos           -- where the other one was dragged to
      if pos then local f = P.front(); f:ClearAllPoints(); f:SetPoint(pos[1], UIParent, pos[2], pos[3], pos[4]) end
      DB.shown = true; show(true)
      say("the " .. arg .. " window. /fa fishing look " .. (arg == "classic" and "waterline" or "classic") .. " for the other.")
    elseif cmd == "look" then say("look: " .. DB.look .. ". /fa fishing look waterline | classic")
    elseif cmd == "cook" or cmd == "cooking" then
      DB.cookShown = not DB.cookShown
      P.campAway = nil
      if DB.cookShown and not P.front():IsShown() then DB.shown, DB.mini = true, false; show(true) end
      update(); refresh()
    elseif cmd == "show" then DB.shown = true; show(true)
    elseif cmd == "hide" then DB.shown = false; show(false)
    elseif cmd == "start" then S().state = "running"; refresh()
    elseif cmd == "stop" then S().state = "stopped"; refresh()
    elseif cmd == "reset" then sessionReset(); refresh(); say("session cleared.")
    elseif cmd == "splash" and (arg == "on" or arg == "off") then
      setSplash(arg == "on")
    elseif cmd == "splash" and arg:match("^volume") then
      local v = arg:match("^volume%s+(%S+)$")
      local n = tonumber(v)
      if v == "off" then
        DB.splashVolume = nil
        if hasPole() and DB.savedSound and DB.savedSound.Sound_MasterVolume then
          cvarSet("Sound_MasterVolume", DB.savedSound.Sound_MasterVolume); DB.savedSound.Sound_MasterVolume = nil
        end
        say("splash volume off: the master volume is left as you set it.")
      elseif n and n >= 0 and n <= 100 then
        DB.splashVolume = n / 100
        if hasPole() then splash(true) end
        say("splash volume " .. n .. "%: the master volume while a pole is on.")
      else
        say("/fa fishing splash volume <0-100> | off")
      end
    elseif cmd == "splash" then
      say("splash " .. (DB.splash and "on" or "off") .. ", volume " .. (DB.splashVolume and (math.floor(DB.splashVolume * 100 + 0.5) .. "%") or "as you set it") .. ". /fa fishing splash on | off, /fa fishing splash volume <0-100> | off")
    elseif (cmd == "line" or cmd == "water") and (arg == "on" or arg == "off") then
      water.set(arg == "on")
    elseif (cmd == "line" or cmd == "water") and (arg == "reel" or water.kits[arg]) then
      DB.lineSound = arg
      water.try()
      say("line sound: " .. arg .. ", heard for a few seconds now.")
    elseif (cmd == "line" or cmd == "water") and arg:match("^volume") then
      local n = tonumber(arg:match("^volume%s+(%d+)$"))
      if n and n <= 100 then
        DB.waterLevel = n / 100
        splash(hasPole())
        water.try()
        say("line volume " .. n .. "%" .. (hasPole() and ", heard for a few seconds now." or ": it takes hold with a pole on."))
      else
        say("/fa fishing line volume <0-100>")
      end
    elseif cmd == "line" or cmd == "water" then
      say(("line sound %s: %s, volume %d%%. /fa fishing line on | off, /fa fishing line reel | lake | stream | river | sea, /fa fishing line volume <0-100>"):format(
        DB.water and "on" or "off", DB.lineSound, math.floor(DB.waterLevel * 100 + 0.5)))
    elseif cmd == "sound" and (arg == "on" or arg == "off") then
      DB.sound = (arg == "on"); say("sounds for lures and food: " .. arg .. ".")
      if DB.sound then cue("done") end
    elseif cmd == "sound" and arg == "test" then
      say("the start sound, then the done sound.")
      cue("start"); C_Timer.After(1.5, function() cue("done") end)
    elseif cmd == "sound" then
      -- /fa fishing sound start bag, /fa fishing sound done coin
      local kind, name = arg:lower():match("^(%S+)%s+(%S+)$")
      if (kind == "start" or kind == "done") and SOUNDS[name] then
        DB.cues = DB.cues or {}
        DB.cues[kind] = name
        say("the " .. kind .. " sound is " .. name .. ".")
        cue(kind)
      else
        say("/fa fishing sound on | off | test, or /fa fishing sound start <name> and /fa fishing sound done <name>. Names: bag, click, ping, coin, quest, auction, ready.")
      end
    elseif cmd == "add" then
      -- /fa fishing add 2 Golden Pearl, /fa fishing add -3 [Big-mouth Clam]: put right what the session missed
      local n, what = arg:match("^(-?%d+)%s+(.+)$")
      n = tonumber(n)
      local info = C_Item and C_Item.GetItemInfo or GetItemInfo
      local name, link, _, _, _, _, _, _, _, icon
      if what then name, link, _, _, _, _, _, _, _, icon = info(what) end
      if not n or n == 0 or not name then
        say("/fa fishing add <how many> <item>: shift-click the item, or type its name while one is in your bags. A number under 0 takes away.")
        return
      end
      local sess = S()
      local f = sess.fish[name]
      if not f then f = { n = 0, icon = icon, link = link }; sess.fish[name] = f end
      f.n = f.n + n
      sess.recent = sess.recent or {}
      for j = #sess.recent, 1, -1 do
        if sess.recent[j].name == name then table.remove(sess.recent, j) end
      end
      if f.n <= 0 then
        sess.fish[name] = nil
        say(name .. " is off the session.")
      else
        table.insert(sess.recent, 1, { name = name, icon = icon, link = link })
        sess.recent[RECENT + 1] = nil
        say(name .. ": " .. f.n .. " this session.")
      end
      refresh()
    elseif cmd == "debug" then
      DB.debug = not DB.debug
      say("debug " .. (DB.debug and "on: fishing messages the addon sees are printed here." or "off."))
    else
      say("key " .. (DB.key ~= "" and DB.key or "none yet") .. (DB.enabled and "" or " (off)") .. ". Commands:")
      out("  /fa fishing key G - change the key")
      out("  /fa fishing on | off - the whole Fishing part")
      out("  /fa fishing key on | off - the fishing key")
      out("  /fa fishing lure auto | off | [item] - which lure goes on")
      out("  /fa fishing food auto | off | [item] - which food is eaten")
      out("  /fa fishing gear - put the fishing gear on now; /fa fishing gear back - your own gear back")
      out("  /fa fishing gear list - what the addon sees as fishing gear")
      out("  /fa fishing gear on | off - the fishing gear goes on with the pole")
      out("  /fa fishing gloves auto | off | [item] - which gloves count as fishing gloves")
      out("  /fa fishing loot on | off - loot the catch by itself")
      out("  /fa fishing sound on | off | test - a sound when a lure or a meal starts and is done")
      out("  /fa fishing sound start <name> | done <name> - pick them: bag, click, ping, coin, quest, auction, ready")
      out("  /fa fishing splash on | off - with a pole on, hear the bobber with the game in the background, other sounds quiet")
      out("  /fa fishing splash volume <0-100> | off - the master volume while a pole is on")
      out("  /fa fishing line on | off - a sound while your line is out")
      out("  /fa fishing line reel | lake | stream | river | sea - which: a reel's clicks or water; /fa fishing line volume <0-100>")
      out("  /fa fishing show | hide - the window")
      out("  /fa fishing look waterline | classic - which window")
      out("  /fa fishing log [n] - the last n lines of the fishing log (10 if not said): day, place, skill, casts, got away, worth")
      out("  /fa fishing mini [on | off] - just one icon, what the key does next (right-click it for the window)")
      out("  /fa fishing cook - the Cooking window: what the catch is worth cooked, and cooking it: click a fish, or the key with the pole off")
      out("  /fa fishing start | stop | reset - the session")
      out("  /fa fishing add <how many> <item> - add to the session's catch (under 0 takes away)")
    end
  end

  return { on = turnOn, off = turnOff, command = command, toggle = P.flip, showing = P.showing }
end

local part          -- what boot() answered, once the part has been started
local waiting       -- a start put off by a fight

--[[ Whether the addon this part began as is loaded too. ]]
function Fishing.Standalone()
  local loaded = (C_AddOns and C_AddOns.IsAddOnLoaded) or IsAddOnLoaded
  return (loaded and loaded(STANDALONE)) and true or false
end

--[[ The standalone addon's settings and session, copied while it is loaded: at each login, so that the day it is
     turned off this part carries on from where it stopped. The first copy turns the part on. True when copied. ]]
local PART_ONLY = { "splash", "splashVolume", "water", "lineSound", "waterLevel", "look", "mini", "miniPos", "campMini", "campMiniPos", "log", "logShown", "lureLast", "foodLast", "cookbook", "cookbookAt", "cookbookOf", "cookbooks", "trophies", "cookPage", "campPage", "cookShown", "cookPos", "cookTimes", "cookTimesV", "cookAll", "campPos" }
function Fishing.Import()
  local old = _G[STANDALONE .. "DB"]
  if not (Fishing.Standalone() and type(old) == "table") then return false end
  local first = type(FA.db.fishing) ~= "table" or not FA.db.fishing.imported
  -- what only this part has (the other addon knows nothing of them) is kept, not wiped by the copy
  local mine = {}
  if type(FA.db.fishing) == "table" then
    for _, k in ipairs(PART_ONLY) do mine[k] = FA.db.fishing[k] end
  end
  FA.db.fishing = deepCopy(old)
  for _, k in ipairs(PART_ONLY) do FA.db.fishing[k] = mine[k] end
  FA.db.fishing.imported = true
  FA.db.fishing.savedCVars, FA.db.fishing.savedSound, FA.db.fishing.worn = nil, nil, nil   -- the other addon's to put back, not this part's
  if first then FA.db.parts.fishing = true end
  return true
end

--[[ The part as its switch says: started and on, or off. A start waits for a fight to end (the key's buttons can't
     be made in one). With the part never started, game settings it left changed in an earlier session are put back. ]]
function Fishing.Sync()
  if not FA.db then return end
  local want = FA.PartOn("fishing") and not Fishing.Standalone()
  if want then
    if not part then
      if InCombatLockdown() then
        if not waiting and C_Timer and C_Timer.After then
          waiting = true
          C_Timer.After(1, function() waiting = false; Fishing.Sync() end)
        end
        return
      end
      part = boot()
    end
    part.on()
  elseif part then
    part.off()
  elseif not Fishing.Standalone() and not InCombatLockdown() then
    local db = FA.db.fishing
    if type(db) == "table" and type(db.savedCVars) == "table" then
      local all = true
      for n, v in pairs(db.savedCVars) do
        if not cvarSet(n, v) then all = false end
      end
      if all then db.savedCVars = nil end
    end
    if type(db) == "table" and type(db.savedSound) == "table" then
      local all = true
      for n, v in pairs(db.savedSound) do
        if not cvarSet(n, v) then all = false end
      end
      if all then db.savedSound = nil end
    end
  end
end

--[[ At login: the standalone addon's saved variables if it is loaded, then the switch. ]]
function Fishing.Login()
  if Fishing.Import() then
    FA.Print("The separate ForeverArmoury Fishing addon is loaded too, so the Fishing part here stays out of its way. Its settings and session are copied: turn that addon off in the AddOns list and this part carries on from them.")
  end
  Fishing.Sync()
end

--[[ A window of this part, "fishing" or "cook": whether it is up, and opened or put away (the minimap icon's menu). ]]
function Fishing.Showing(which) return part ~= nil and FA.PartOn("fishing") and part.showing(which) and true or false end
function Fishing.Toggle(which)
  if Fishing.Standalone() or not part then Fishing.Command(which == "cook" and "cook" or "") return end
  if InCombatLockdown() and which == "cook" then FA.Print("Cooking Buddy is away in a fight.") return end
  part.toggle(which)
end

--[[ /fa fishing <words>, with the part on. ]]
function Fishing.Command(rest)
  if Fishing.Standalone() then
    FA.Print("The separate ForeverArmoury Fishing addon is loaded, so the Fishing part here is idle. Turn that addon off in the AddOns list, or use its /faf.")
    return
  end
  if not part then Fishing.Sync() end
  if part then part.command(rest) else FA.Print("The Fishing part starts when the fight is over.") end
end
