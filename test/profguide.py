"""Checks the Profession Guide (Data/ProfGuide.lua, ProfGuide.lua, ProfGuideUI.lua) with the addon's spine in a game of
its own: the routes whole for both sides, the crafts to expect, the materials after bags and bank, the trainer's and
the vendor's lists and what a click does there, the list for Auctionator, the words in chat, and the part's switch:
off, nothing is made or heard. Each scenario gets a fresh Lua runtime. `python test/run.py` runs these too;
`python test/profguide.py` runs them alone (needs `pip install lupa`)."""
import io
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def runtime():
    for name in ("lua51", "luajit21", "luajit20"):
        try:
            mod = __import__("lupa." + name, fromlist=["LuaRuntime"])
            return mod.LuaRuntime(unpack_returned_tuples=True)
        except ImportError:
            pass
    from lupa import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


def read(*path):
    with io.open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


# The game as the part meets it: frames that take any call, skills, bags, a trainer, a vendor, money and a clock.
GAME = r'''
local now = 100
printed, frames, timers, events = {}, {}, {}, {}
skills = {}        -- skill line -> { skill, cap }
bags = {}          -- item id -> count, in the bags
bank = {}          -- item id -> count, in the bank
money = 1000000
faction = "Horde"
services = {}      -- the trainer's: { name, kind, cost, line }
wares = {}         -- the vendor's: { id, price, per, stock, cannot =, token =, stack = }
bought, learned = {}, {}
refused = 0       -- what the trainer wouldn't teach: not the money for it
hooked = {}       -- the game's functions hooked, by name
recipesKnown = nil -- { line = n, names = { ... } }: the profession window that is open; unlearned = { [name] = true }
                   -- for the ones it lists without the character having them, sub for a line under the profession's
function allSaid() return table.concat(printed, "\n") end
function said(text) for _, l in ipairs(printed) do if l:find(text, 1, true) then return true end end return false end

-- The game's own method names, by what a thing is: a call of any other name is a call of nothing, and raises as it
-- would in the game. A name here that the stub does nothing for does nothing; a field it hasn't got is nil.
local function names(...)
  local set = {}
  for _, list in ipairs({ ... }) do for word in list:gmatch("%S+") do set[word] = true end end
  return set
end
local REGION = "Show Hide SetShown IsShown IsVisible SetPoint ClearAllPoints SetAllPoints SetSize SetWidth SetHeight GetWidth GetHeight "
  .. "GetLeft GetRight GetTop GetBottom GetCenter GetName GetParent SetParent SetAlpha GetAlpha GetEffectiveScale SetScale GetScale"
local TEXT = " SetText GetText SetFontObject SetTextColor SetJustifyH SetJustifyV SetWordWrap GetStringWidth GetStringHeight"
local FRAME = REGION .. " SetScript GetScript HookScript RegisterEvent UnregisterEvent CreateFontString CreateTexture SetFrameStrata "
  .. "SetFrameLevel GetFrameLevel EnableMouse SetMovable RegisterForDrag StartMoving StopMovingOrSizing SetClampedToScreen "
  .. "SetUserPlaced SetAttribute GetAttribute Raise Lower SetID GetID"
local BUTTON = FRAME .. " SetText GetText GetTextWidth Enable Disable IsEnabled Click RegisterForClicks SetHighlightTexture "
  .. "GetHighlightTexture SetNormalTexture SetPushedTexture GetFontString SetNormalFontObject LockHighlight UnlockHighlight"
local KINDS = {
  FontString = names(REGION, TEXT),
  Texture = names(REGION, "SetTexture SetColorTexture SetTexCoord SetRotation SetBlendMode SetVertexColor SetDesaturated SetAtlas SetDrawLayer"),
  Frame = names(FRAME),
  Button = names(BUTTON),
  EditBox = names(FRAME, TEXT, "SetAutoFocus SetNumeric SetMaxLetters SetFocus ClearFocus HasFocus HighlightText GetNumber SetNumber"),
}
local function nothing() return nil end
local function obj(name, kind)
  local o = { scripts = {}, shown = true, name = name, heard = {}, made = {}, kind = kind or "Frame" }
  local own = {
    SetScript = function(self, n, f) self.scripts[n] = f end,
    GetScript = function(self, n) return self.scripts[n] end,
    HookScript = function(self, n, f) local old = self.scripts[n]; self.scripts[n] = function(...) if old then old(...) end; f(...) end end,
    Show = function(self) self.shown = true end,
    Hide = function(self) self.shown = false end,
    SetShown = function(self, on) self.shown = on and true or false end,
    IsShown = function(self) return self.shown end,
    SetTexCoord = function(self, ...) self.coords = { ... } end,
    SetAttribute = function(self, k, v) self.attrs = self.attrs or {}; self.attrs[k] = v end,
    GetAttribute = function(self, k) return self.attrs and self.attrs[k] end,
    SetText = function(self, t) self.text = t end,
    GetText = function(self) return self.text end,
    SetHeight = function(self, h) self.h = h end,
    GetHeight = function(self) return self.h end,
    SetWidth = function(self, w) self.w = w end,
    GetWidth = function(self) return self.w or 300 end,
    SetAlpha = function(self, a) self.alpha = a end,
    GetAlpha = function(self) return self.alpha or 1 end,
    Enable = function(self) self.off = false end,
    Disable = function(self) self.off = true end,
    IsEnabled = function(self) return not self.off end,
    RegisterEvent = function(self, e) self.heard[e] = true; events[e] = self end,
    UnregisterEvent = function(self, e) self.heard[e] = nil; if events[e] == self then events[e] = nil end end,
    CreateFontString = function(self) local s = obj(nil, "FontString"); self.made[#self.made + 1] = s; return s end,
    CreateTexture = function(self) local t = obj(nil, "Texture"); self.made[#self.made + 1] = t; return t end,
    Click = function(self) if self.scripts.OnClick and not self.off then self.scripts.OnClick(self) end end,
  }
  local real = KINDS[o.kind] or KINDS.Frame
  return setmetatable(o, { __index = function(_, k)
    if real[k] then return own[k] or nothing end
    return nil
  end })
end
function CreateFrame(kind, name, parent, template)
  local f = obj(name, kind)
  f.parent, f.template = parent, template
  if template == "BasicFrameTemplateWithInset" then f.TitleText = obj(nil, "FontString"); f.CloseButton = obj(nil, "Button") end
  if name then _G[name] = f end
  if parent and parent.made then parent.made[#parent.made + 1] = f end
  frames[#frames + 1] = f
  return f
end
-- every text a frame shows, itself and what it made, as one string
function texts(f, out)
  out = out or {}
  if f.shown and type(rawget(f, "text")) == "string" then out[#out + 1] = f.text end
  if f.shown and rawget(f, "TitleText") and type(rawget(f.TitleText, "text")) == "string" then out[#out + 1] = f.TitleText.text end
  if f.shown then for _, c in ipairs(f.made) do texts(c, out) end end
  return table.concat(out, "\n")
end
-- a shown thing in a frame, however deep, that the test says is the one
function find(f, is)
  for _, c in ipairs(f.made) do
    if c.shown then
      if is(c) then return c end
      local deeper = find(c, is)
      if deeper then return deeper end
    end
  end
end
function button(f, label) return find(f, function(c) return c.kind == "Button" and c.text == label end) end
UIParent = obj("UIParent", "Frame")
UISpecialFrames = {}
tinsert = table.insert
-- a window that couldn't be drawn says so in chat: kept apart, so a scenario emptying the chat doesn't lose it
undrawn = {}
DEFAULT_CHAT_FRAME = { AddMessage = function(_, t)
  printed[#printed + 1] = t
  if tostring(t):find("couldn't draw", 1, true) then undrawn[#undrawn + 1] = t end
end }
SlashCmdList = {}
C_AddOns = { GetAddOnMetadata = function() return "@project-version@" end }
C_Timer = { After = function(_, f) timers[#timers + 1] = f end }
function run() local t = timers; timers = {}; for _, f in ipairs(t) do f() end end
function GetTime() return now end
function wait(s) now = now + s end
function GetMoney() return money end
function UnitFactionGroup() return faction end
level = 60
function UnitLevel() return level end
function UnitClass() return "Mage", "MAGE" end
function hooksecurefunc(a, b, c) if type(a) == "string" then hooked[a] = b else hooked[b] = c end end
function GetPhysicalScreenSize() return 1920, 1080 end
C_Item = { GetItemCount = function(id, withBank) return (bags[id] or 0) + (withBank and bank[id] or 0) end, GetItemNameByID = function() return nil end }
C_TradeSkillUI = {
  GetProfessionInfoBySkillLineID = function(line)
    local s = skills[line]
    return { skillLevel = s and s[1] or 0, maxSkillLevel = s and s[2] or 0 }
  end,
  GetBaseProfessionInfo = function()
    local k = recipesKnown
    return { professionID = k and (k.sub or k.line), parentProfessionID = k and k.sub and k.line or nil }
  end,
  GetAllRecipeIDs = function() local ids = {}; for i in ipairs(recipesKnown and recipesKnown.names or {}) do ids[i] = i end; return ids end,
  GetRecipeInfo = function(i)
    local name = recipesKnown.names[i]
    return { name = name, learned = not (recipesKnown.unlearned and recipesKnown.unlearned[name]) }
  end,
}
function GetNumTrainerServices() return #services end
function GetTrainerServiceInfo(i) local s = services[i]; return s[1], s[2] end
function GetTrainerServiceCost(i) return services[i][3] end
function GetTrainerServiceSkillLine(i) return services[i][4] end
function IsTradeskillTrainer() return true end
function BuyTrainerService(i)
  if services[i][3] > money then refused = refused + 1 return end
  learned[#learned + 1] = services[i][1]; money = money - services[i][3]
end
function GetMerchantNumItems() return #wares end
function GetMerchantItemID(i) return wares[i] and wares[i][1] end
-- a ware with cannot = true is not for this character, one with token = true costs more than money
function GetMerchantItemInfo(i) local w = wares[i]; return "x", 1, w[2], w[3] or 1, w[4] or -1, not w.cannot, nil, w.token end
function GetMerchantItemMaxStack(i) return wares[i].stack or 20 end
function BuyMerchantItem(i, n) bought[#bought + 1] = { wares[i][1], n } end
function boughtOf(id) local n = 0; for _, b in ipairs(bought) do if b[1] == id then n = n + b[2] end end return n end
function fire(event, ...) local f = events[event]; if f and f.scripts.OnEvent then f.scripts.OnEvent(f, event, ...) end end
function check(ok, what) if not ok then error("FAILED: " .. tostring(what) .. "\n--- said:\n" .. allSaid(), 2) end end
function eq(got, want, what) if got ~= want then error("FAILED: " .. what .. ": got " .. tostring(got) .. ", wanted " .. tostring(want) .. "\n--- said:\n" .. allSaid(), 2) end end
'''

# The saved variables a scenario didn't set: the part on. Then the addon loads and the character logs in.
START = r'''
ForeverArmouryDB = ForeverArmouryDB or { parts = { prof = true } }
fire("ADDON_LOADED", "ForeverArmoury")
fire("PLAYER_LOGIN")
FA, G, D = ForeverArmoury, ForeverArmoury.ProfGuide, ForeverArmoury.ProfGuideData
T = D.profs.tailoring
function R(key, name) for _, r in ipairs(D.profs[key].recipes) do if r.name == name then return r end end error("no recipe " .. name) end
function need(list, name) for _, n in ipairs(list) do if n.name == name then return n end end end
'''

SCENARIOS = {
"every route runs from 1 to 300 for both sides, on recipes and items the data has": START + r'''
for _, side in ipairs({ "Horde", "Alliance" }) do
  faction = side
  for _, key in ipairs(G.ORDER) do
    local at = 1
    for _, st in ipairs(G.Steps(key)) do
      eq(st.from, at, key .. " " .. side .. ": a step starts where the last ended")
      at = st.to
      if st.r then
        local r = G.Recipe(key, st.r)
        check(r and r.learn <= st.from, key .. ": " .. tostring(r and r.name) .. " is learned by " .. st.from)
        check(r.grey == 0 or r.grey > st.to - 1, key .. ": " .. r.name .. " still gives skill at " .. (st.to - 1))
        check(G.Crafts(r, st.from, st.to) >= st.to - st.from, key .. ": " .. r.name .. " has crafts to expect")
        for _, g in ipairs(r.reagents) do check(D.items[g[1]], key .. ": " .. r.name .. "'s reagent " .. g[1] .. " has a name") end
        for _, a in ipairs(st.alts or {}) do check(G.Recipe(key, a), key .. ": an alternative is a recipe") end
      else
        check(type(st.what) == "table" and #st.what > 0, key .. ": a step with no recipe says what to gather")
      end
    end
    eq(at, 300, key .. " " .. side .. ": the route's end")
    check(#D.profs[key].ranks == 4, key .. ": four ranks")
    check(D.profs[key].source:find("wow%-professions%.com"), key .. ": its guide is named")
  end
end
eq(#G.ORDER, 12, "twelve professions")
''',

"the crafts to expect: one a point while orange, more as a recipe fades": START + r'''
local r = { learn = 120, yellow = 130, green = 135, grey = 140 }
eq(G.Chance(r, 125), 1, "orange"); eq(G.Chance(r, 135), 0.5, "half way to grey"); eq(G.Chance(r, 140), 0, "grey"); eq(G.Chance(r, 100), 0, "not learned")
eq(G.Crafts(r, 120, 130), 10, "ten points orange, ten crafts")
eq(G.Crafts(r, 130, 134), 5, "1 + 10/9 + 10/8 + 10/7 = 4.8, rounded up")
eq(G.Crafts(r, 134, 134), 0, "nothing for no points")
eq(G.Money(12345), "1|cffffd100g|r 23|cffc7c7cfs|r 45|cffeda55fc|r", "money in the game's letters")
''',

"the materials for a stretch, after what the bags and the bank hold": START + r'''
skills[197] = { 122, 225 }
local hood = R("tailoring", "Azure Silk Hood")
local st = G.StepAt("tailoring", 122)
eq(G.Recipe("tailoring", st.r), hood, "at 122 the route is on the Azure Silk Hood")
local k = G.Crafts(hood, 122, st.to)
local list = G.Needs("tailoring", 122, st.to)
-- 2 bolts (4 Silk Cloth each), 2 Blue Dye, 1 Fine Thread a hood
eq(need(list, "Silk Cloth").short, 8 * k, "the bolts are counted as their cloth")
eq(need(list, "Blue Dye").short, 2 * k, "dye"); eq(need(list, "Blue Dye").vendor, 50, "which a vendor sells")
eq(need(list, "Fine Thread").short, k, "thread")
check(not need(list, "Bolt of Silk Cloth"), "no line for the bolts")
-- holding some: taken off; a held bolt takes its cloth off
bags[6260] = 3; bags[4305] = 2; bags[2321] = 1000
list = G.Needs("tailoring", 122, st.to)
eq(need(list, "Blue Dye").short, 2 * k - 3, "dye held is taken off"); eq(need(list, "Blue Dye").total, 2 * k, "the stretch's use stays")
eq(need(list, "Silk Cloth").short, 8 * k - 8, "two bolts held: eight cloth less")
eq(need(list, "Fine Thread").short, 0, "thread enough")
eq(G.CanMake(hood), 1, "two bolts, three dye: one hood")
-- how far the lists look
eq(G.Reach("tailoring", 122, 225), 225, "to the rank's cap"); G.SetReach("step"); eq(G.Reach("tailoring", 122, 225), st.to, "to the step's end")
G.SetReach("all"); eq(G.Reach("tailoring", 122, 225), 300, "to 300"); G.SetReach("rank")
eq(G.Reach("tailoring", 225, 225), 300, "at the cap: the next rank's")
-- a skill of your own to stop at, for the one profession
bags = {}
G.SetGoal("tailoring", 230)
eq(G.Goal("tailoring"), 230, "the skill set"); eq(G.Goal("alchemy"), nil, "for that profession alone")
eq(G.Reach("tailoring", 122, 225), 230, "the lists look to it"); G.SetReach("all"); eq(G.Reach("tailoring", 122, 225), 230, "whatever the choice for the rest")
eq(G.Reach("alchemy", 122, 225), 300, "the rest keep their choice")
local short, whole = G.Needs("tailoring", 122, 230), G.Needs("tailoring", 122, 300)
check(need(whole, "Ironweb Spider Silk") and not need(short, "Ironweb Spider Silk"), "nothing past it is asked for")
eq(#G.Needs("tailoring", 230, G.Reach("tailoring", 230, 300)), 0, "at it: nothing more")
G.SetReach("rank", "tailoring"); eq(G.Goal("tailoring"), nil, "another choice in its window puts it aside")
eq(G.GoalSet("tailoring"), 230, "and it is remembered"); eq(G.Reach("tailoring", 122, 225), 225, "the rank's cap again")
G.SetGoal("tailoring", 999); eq(G.Goal("tailoring"), 300, "no further than the route"); G.SetGoal("tailoring", nil)
SlashCmdList.FOREVERARMOURY("prof first aid 275"); eq(G.Goal("firstaid"), 275, "/fa prof first aid 275")
SlashCmdList.FOREVERARMOURY("prof Tailoring 230"); eq(G.Goal("tailoring"), 230, "/fa prof tailoring 230")
SlashCmdList.FOREVERARMOURY("prof tailoring clear"); eq(G.Goal("tailoring"), nil, "/fa prof tailoring clear")
bags = {}
local all = G.Needs("tailoring", 1, 300)
check(need(all, "Linen Cloth").short > 0 and need(all, "Runecloth").short > 0, "the whole route's cloth")
-- a material made two at a time: 150 to 166 is 16 Elixirs of Fire Power, two Fire Oil each; the 32 oil are 16 crafts
-- of 2 Firefin Snapper and a vial
local oil = G.Needs("alchemy", 150, 166)
eq(need(oil, "Firefin Snapper").total, 32, "snapper for 16 crafts of oil, not 32"); eq(need(oil, "Empty Vial").total, 16, "a vial a craft of oil")
eq(need(oil, "Kingsblood").total, 16, "the elixirs' own"); check(not need(oil, "Fire Oil"), "no line for the oil")
-- held oil comes off before the crafts are counted: 29 still to make is 15 crafts
bags[6371] = 3; oil = G.Needs("alchemy", 150, 166)
eq(need(oil, "Firefin Snapper").total, 30, "three oil held: a craft less"); eq(need(oil, "Empty Vial").total, 15, "and its vial"); bags = {}
-- what a step makes is there for the steps after it: 130 to 150 is 20 crafts of Fire Oil, 40 oil, more than the 32
-- the elixirs take
oil = G.Needs("alchemy", 130, 166)
eq(need(oil, "Firefin Snapper").total, 40, "the oil step's snapper and no more for the elixirs"); eq(need(oil, "Empty Vial").total, 20, "nor vials")
-- 170 to 195: two crafts of Gold Power Core make six, five go into Gyrochronatoms, the three after want one craft more
eq(need(G.Needs("engineering", 170, 195), "Gold Bar").total, 3, "the cores a step made are used before more are made")
''',

"a trainer: the route's recipes marked and learned in a click": START + r'''
skills[197] = { 131, 225 }
ClassTrainerFrame = CreateFrame("Frame", "ClassTrainerFrame"); ClassTrainerFrame:Show()
services = { { "Azure Silk Vest", "available", 750, "Tailoring" }, { "Small Silk Pack", "available", 800, "Tailoring" },
  { "Crimson Silk Vest", "unavailable", 2500, "Tailoring" }, { "Bolt of Mageweave", "unavailable", 1000, "Tailoring" },
  { "Bolt of Silk Cloth", "used", 500, "Tailoring" }, { "Earthen Vest", "unavailable", 900, "Tailoring" } }
local t = G.Trainer()
eq(#t.now, 1, "one to learn now"); eq(t.now[1].name, "Small Silk Pack", "the pack"); eq(t.cost, 800, "its cost")
eq(t.marks["Small Silk Pack"], "now", "marked bright"); eq(t.marks["Crimson Silk Vest"], "later", "marked faint"); eq(t.marks["Azure Silk Vest"], nil, "off the route: no mark")
eq(t.later[1].name, "Bolt of Mageweave", "later, the earliest first"); eq(t.later[2].name, "Crimson Silk Vest", "then the vest")
fire("TRAINER_SHOW"); run()
local w = ForeverArmouryProfTrainer
check(w and w:IsShown(), "the window at the trainer's side")
local said = texts(w)
check(said:find("Tailoring route", 1, true) and said:find("131 / 225", 1, true), "its title and skill")
check(said:find("Small Silk Pack", 1, true) and said:find("Crimson Silk Vest", 1, true) and not said:find("Azure Silk Vest", 1, true), "the route's recipes only")
check(said:find("Artisan", 1, true) and said:find("Daryl Stack, Tarren Mill", 1, true), "the next rank and who teaches it")
button(w, "Learn 1"):Click()
eq(#learned, 1, "one learned"); eq(learned[1], "Small Silk Pack", "the pack")
-- a recipe the character has is not asked for again
recipesKnown = { line = 197, names = { "Small Silk Pack" } }; fire("TRADE_SKILL_SHOW")
eq(#G.Trainer().now, 0, "known: nothing to learn")
-- no money, no learning
recipesKnown = { line = 197, names = { "Linen Belt" } }; fire("TRADE_SKILL_SHOW")
money = 10; learned = {}; eq(G.Learn(), 0, "nothing learned without the money"); eq(#learned, 0, "nothing sent")
-- the button says what the money learns, as the click would
G.DB().known.tailoring = nil
services = { { "Small Silk Pack", "available", 100, "Tailoring" }, { "Bolt of Mageweave", "available", 900000, "Tailoring" } }
skills[197] = { 131, 225 }; money = 500; fire("TRAINER_UPDATE"); run()
local t2 = G.Trainer(); eq(#t2.now, 2, "two on the route"); eq(t2.can, 1, "the money reaches one"); eq(t2.canCost, 100, "its cost")
local b = button(w, "Learn 1"); check(b and b:IsEnabled(), "Learn 1, and it can be clicked"); check(texts(w):find("Your money reaches 1 of 2", 1, true), "said so")
learned = {}; b:Click(); eq(#learned, 1, "one learned"); eq(learned[1], "Small Silk Pack", "the one in reach")
money = 50; fire("PLAYER_MONEY"); run(); check(not button(w, "Learn 2"):IsEnabled(), "no money for any: not to be clicked")
-- a skill of your own to stop at: nothing past it is learned
money = 10000000; services = { { "Runecloth Belt", "available", 9000, "Tailoring" } }; skills[197] = { 215, 225 }
eq(#G.Trainer().now, 1, "the belt, of 225 to 240, is on the route"); G.SetGoal("tailoring", 220); eq(#G.Trainer().now, 0, "not with 220 set")
G.SetGoal("tailoring", 225); eq(#G.Trainer().now, 0, "nor with 225, where the belt begins")
G.SetGoal("tailoring", nil)
-- somebody else's trainer: a profession the character hasn't
skills = {}; fire("TRAINER_UPDATE"); run(); check(not w:IsShown(), "no window for a profession you haven't")
skills[197] = { 215, 225 }; fire("TRAINER_UPDATE"); run(); check(w:IsShown(), "back at a trainer of your own profession")
''',

"a vendor: what is missing bought in a click, in the vendor's bundles, and the route's pattern": START + r'''
skills[197] = { 131, 225 }
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show()
-- Fine Thread, Red Dye in fives, Silken Thread with two left, the Azure Silk Cloak pattern (an alternative), and something else
wares = { { 2321, 100 }, { 2604, 250, 5 }, { 4291, 500, 1, 2 }, { 7089, 1500, 1, 1 }, { 159, 5 } }
bags[2321] = 6
local v = G.Vendor()
local function line(name) for _, n in ipairs(v.lines) do if n.name == name then return n end end end
local all = G.Needs("tailoring", 131, 225)
eq(line("Fine Thread").total, need(all, "Fine Thread").total, "thread: what the stretch uses"); eq(line("Fine Thread").have, 6, "what is held")
eq(line("Fine Thread").buy, need(all, "Fine Thread").total - 6, "what is missing")
eq(line("Red Dye").buy % 5, 0, "dye in the vendor's fives"); check(line("Red Dye").buy >= need(all, "Red Dye").short, "and enough of them")
check(need(all, "Silken Thread").short > 2, "more silken thread wanted than the vendor has"); eq(line("Silken Thread").buy, 2, "no more than the vendor has")
eq(#v.patterns, 1, "the pattern"); eq(v.patterns[1].name, "Azure Silk Cloak", "of the cloak"); check(v.patterns[1].limited, "in limited stock")
check(v.patterns[1].alt, "which the route names as an alternative")
check(#v.away > 0, "what a vendor sells, but not this one")
fire("MERCHANT_SHOW"); run()
local w = ForeverArmouryProfVendor
check(w and w:IsShown(), "the window at the vendor's side")
local said = texts(w)
check(said:find("Fine Thread", 1, true) and said:find("Azure Silk Cloak", 1, true) and said:find("Not sold here", 1, true), "its lines")
check(said:find("an alternative", 1, true), "an alternative's pattern is named as one")
local wanted = line("Fine Thread").buy
button(w, "Buy what's missing"):Click()
eq(boughtOf(2321), wanted, "the thread bought"); eq(boughtOf(159), 0, "nothing the route doesn't use"); eq(boughtOf(7089), 0, "nor a pattern")
for _, b in ipairs(bought) do check(b[2] <= 20, "no more than a stack at a time") end
-- a second click before the bags have it buys nothing more
G.BuySupplies(); eq(boughtOf(2321), wanted, "not bought twice")
-- once it is in the bags the line is done
bags[2321] = 6 + wanted; wait(4); eq(G.Vendor().lines[1].buy, 0, "nothing missing")
-- the route's own pattern is bought in a click: Runecloth Gloves, crafted from 240
skills[197] = { 236, 300 }; wares = { { 14481, 16000, 1, 1 } }; fire("MERCHANT_UPDATE"); run()
check(texts(w):find("Runecloth Gloves", 1, true), "the gloves' pattern")
-- a skill of your own short of the gloves: their pattern is left out
G.SetGoal("tailoring", 238); run(); check(not texts(w):find("Runecloth Gloves", 1, true), "no pattern past the skill set")
G.SetGoal("tailoring", nil); run(); check(texts(w):find("Runecloth Gloves", 1, true), "back without it")
-- which recipes are known is read from the profession's window: until it has been, the pattern is not bought for you
check(not button(w, "Buy the pattern"), "the window not read: no button"); check(texts(w):find("Open your Tailoring window once", 1, true), "and said why")
eq(G.BuyPatterns(), 0, "nor bought by the call"); eq(boughtOf(14481), 0, "nothing bought")
recipesKnown = { line = 197, names = { "Bolt of Runecloth", "Runecloth Gloves" } }; fire("TRADE_SKILL_SHOW"); run()
check(not texts(w):find("Runecloth Gloves", 1, true), "known: not offered")
recipesKnown = { line = 197, names = { "Bolt of Runecloth" } }; fire("NEW_RECIPE_LEARNED"); G.DB().known.tailoring = { ["Bolt of Runecloth"] = true }; fire("MERCHANT_UPDATE"); run()
-- as far as the lists look, and the step that begins where they end: never one further on
G.SetReach("step"); skills[197] = { 100, 300 }; fire("MERCHANT_UPDATE"); run()
check(not texts(w):find("Runecloth Gloves", 1, true), "next step: no pattern of 240"); eq(G.BuyPatterns(), 0, "none bought")
skills[197] = { 236, 300 }; fire("MERCHANT_UPDATE"); run(); check(texts(w):find("Runecloth Gloves", 1, true), "the step after this one: its pattern")
G.SetReach("rank")
-- at or past a skill of your own: nothing further
skills[197] = { 245, 300 }; G.SetGoal("tailoring", 243); run(); eq(#G.Vendor().patterns, 0, "past the skill set: no pattern")
G.SetGoal("tailoring", nil); skills[197] = { 236, 300 }; fire("MERCHANT_UPDATE"); run()
button(w, "Buy the pattern"):Click(); eq(boughtOf(14481), 1, "the pattern bought")
bags[14481] = 1; eq(#G.Vendor().patterns, 0, "held: not offered again")
-- a supply the vendor has run out of is not called done
wares = { { 2321, 100, 1, 0 } }; bags = {}; skills[197] = { 131, 225 }; fire("MERCHANT_UPDATE"); run()
local gone = G.Vendor().lines[1]
eq(gone.buy, 0, "none to buy"); check(gone.short > 0 and gone.out, "but still short, the vendor being out")
check(texts(w):find("sold out", 1, true) and not texts(w):find("|cff40c040ok|r", 1, true), "said sold out, not ok")
-- a vendor with nothing for the route: no window
wares = { { 159, 5 } }; fire("MERCHANT_UPDATE"); run(); check(not w:IsShown(), "nothing sold here for the route")
-- away from a vendor
MerchantFrame:Hide(); eq(G.Vendor(), nil, "no vendor, no list")
''',

"the profession window: the step, what follows, what is still to get, the next rank": START + r'''
skills[197] = { 131, 225 }
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Small Silk Pack", "Bolt of Silk Cloth" } }
fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
check(w and w:IsShown(), "the window at the profession's side")
-- what the bags make is said, and the bank's share apart: a craft takes from the bags alone
do
  local pack, bags0, bank0 = R("tailoring", "Small Silk Pack"), bags, bank
  local function with(inBags, inBank)
    bags, bank = {}, {}
    for _, g in ipairs(pack.reagents) do bags[g[1]] = g[2] * inBags; bank[g[1]] = g[2] * inBank end
    fire("BAG_UPDATE_DELAYED"); run()
    return texts(w)
  end
  check(with(0, 9):find("The materials for 9 are in the bank", 1, true), "none in the bags: where they are")
  check(with(2, 9):find("You have the materials for 2 (9 more in the bank)", 1, true), "the bags' count, the bank's apart")
  local said = with(2, 0)
  check(said:find("You have the materials for 2", 1, true) and not said:find("in the bank", 1, true), "no bank: the count alone")
  bags, bank = bags0, bank0; fire("BAG_UPDATE_DELAYED"); run()
end
local said = texts(w)
check(said:find("Small Silk Pack \195\151 ", 1, true), "what to craft and how many")
check(said:find("Then", 1, true) and said:find("Still to get", 1, true) and said:find("Silk Cloth", 1, true), "what follows and what is missing")
check(said:find("vendor", 1, true), "a vendor's supply is marked")
check(said:find("At skill 200, go to Daryl Stack in Tarren Mill, Hillsbrad Foothills and learn Artisan Tailoring.", 1, true), "the next rank, and who gives it")
eq(G.Knows("tailoring", R("tailoring", "Small Silk Pack")), true, "the window's recipes are read")
eq(G.Knows("tailoring", R("tailoring", "Azure Silk Cloak")), false, "and what isn't among them")
-- the X puts it away until the window is opened again
w.CloseButton:Click(); check(not w:IsShown(), "put away"); fire("BAG_UPDATE_DELAYED"); run(); check(not w:IsShown(), "and it stays away")
ProfessionsFrame.scripts.OnHide(ProfessionsFrame); fire("TRADE_SKILL_SHOW"); run(); check(w:IsShown(), "back when the window is opened again")
-- near the cap the rank is asked for
skills[197] = { 220, 225 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
check(texts(w):find("Your skill stops at 225", 1, true), "the skill is about to stop")
-- at the last rank the rank's cap is the route's end: that choice is there once
skills[197] = { 250, 300 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
local choices = texts(w):match("\nnext step\n(.*)") or ""
local n = 0; for line in (choices .. "\n"):gmatch("(.-)\n") do if line == "to 300" then n = n + 1 end end
eq(n, 1, "to 300 once among the choices")
-- up to a skill of your own: offered in the window, and the list stops there
check(texts(w):find("\nup to", 1, true), "up to is offered"); check(texts(w):find("Ironweb Spider Silk", 1, true), "silk asked for to 300")
G.SetGoal("tailoring", 250); run()
check(texts(w):find("Your skill is at the 250 you set", 1, true), "at the skill set: said so")
skills[197] = { 240, 300 }; G.SetGoal("tailoring", 245); fire("TRADE_SKILL_LIST_UPDATE"); run()
check(texts(w):find("Rugged Leather", 1, true) and not texts(w):find("Ironweb Spider Silk", 1, true), "to 245 and nothing past it")
G.SetGoal("tailoring", nil)
-- a gathering profession has its own words
skills[182] = { 141, 150 }; recipesKnown = { line = 182, names = {} }; fire("TRADE_SKILL_SHOW"); run()
check(texts(w):find("Herbalism route", 1, true), "herbalism")
''',

"the next rank is a step of the route: who to go to and what to learn there": START + r'''
local GOLD = "|cffffd100g|r"
-- a trainer's rank: the character's side, and from what skill and level
skills[197] = { 131, 225 }
local s = G.RankStep("tailoring", 131, 225)
eq(s.text, "At skill 200, go to Daryl Stack in Tarren Mill, Hillsbrad Foothills and learn Artisan Tailoring.", "from a skill")
check(not s.ready and not s.stopped, "not yet"); eq(s.sub, "5" .. GOLD, "its cost"); eq(s.ids[1], 2399, "his spot")
s = G.RankStep("tailoring", 210, 225)
eq(s.text, "Go to Daryl Stack in Tarren Mill, Hillsbrad Foothills and learn Artisan Tailoring.", "the skill there"); check(s.ready and not s.stopped, "to be learned now")
level = 30
eq(G.RankStep("tailoring", 210, 225).text, "At level 35, go to Daryl Stack in Tarren Mill, Hillsbrad Foothills and learn Artisan Tailoring.", "a level short")
check(not G.RankStep("tailoring", 210, 225).ready, "which is not yet")
eq(G.RankStep("tailoring", 131, 225).text, "At level 35 and skill 200, go to Daryl Stack in Tarren Mill, Hillsbrad Foothills and learn Artisan Tailoring.", "both short")
level = 35; check(G.RankStep("tailoring", 210, 225).ready, "the level exactly: enough")
level = 60
check(G.RankStep("tailoring", 225, 225).stopped, "at the cap: stopped"); check(not G.RankStep("tailoring", 224, 225).stopped, "a point under it: not")
eq(G.RankStep("tailoring", 290, 300), nil, "the last rank: none after it")
-- the rank the character is at decides whose it is
eq(G.RankStep("tailoring", 140, 150).text, "Go to Josef Gregorian in Undercity and learn Expert Tailoring.", "Expert, of its own trainer")
-- who can be gone to for it: its own trainer and one of a higher rank, who teaches it too; none of a lower
local has = {}; for _, id in ipairs(G.RankStep("tailoring", 140, 150).ids) do has[id] = true end
check(has[4576] and has[2399], "Expert's and Artisan's")
local lower = 0
for _, w in ipairs(D.profs.tailoring.trainers.Journeyman.H) do if D.spots[w[3]] and w[3] ~= 4576 and w[3] ~= 2399 then lower = lower + 1; check(not has[w[3]], w[2] .. ", of Journeyman, does not teach Expert") end end
check(lower > 0, "a Journeyman trainer with a spot")
faction = "Alliance"
eq(G.RankStep("tailoring", 210, 225).text, "Go to Timothy Worthington in Theramore Isle, Dustwallow Marsh and learn Artisan Tailoring.", "the Alliance's")
eq(G.RankStep("tailoring", 140, 150).text, "Go to Georgio Bolero in Stormwind City and learn Expert Tailoring.", "and its Expert")
faction = "Horde"
-- a rank from a book, and one from a quest
eq(G.RankStep("cooking", 140, 150).text, "Buy Expert Cookbook from Wulan in Shadowprey Village, Desolace and read it to learn Expert Cooking.", "a book")
eq(G.RankStep("cooking", 225, 225).text, "Do the quest Clamlette Surprise from Dirge Quikcleave in Gadgetzan, Tanaris to learn Artisan Cooking.", "a quest")
eq(G.RankStep("cooking", 140, 150).sub, "", "no cost said for it")
-- of several who give it, the nearest
local here = { 0, 0, 0 }
function UnitPosition() return here[2], here[3], 0, here[1] end
local rows, far = D.profs.herbalism.trainers.any.H, nil
for _, w in ipairs(rows) do if D.spots[w[3]] then far = w end end
check(far and far ~= rows[1], "a later trainer with a spot")
local spot = D.spots[far[3]]; here = { spot[6], spot[7], spot[8] }
eq(G.RankStep("herbalism", 140, 150).text, "Go to " .. far[2] .. " in " .. far[1] .. " and learn Expert Herbalism.", "the one stood by")
local first = D.spots[rows[1][3]]; here = { first[6], first[7], first[8] }
eq(G.RankStep("herbalism", 140, 150).text, "Go to " .. rows[1][2] .. " in " .. rows[1][1] .. " and learn Expert Herbalism.", "and another, stood by that one")

-- in the route's window: the step the route is at once the skill has stopped
local marks = {}
UiMapPoint = { CreateFromCoordinates = function(map, x, y) return { map, x, y } end }
C_Map = { SetUserWaypoint = function(p) marks[#marks + 1] = p end, GetMapInfo = function(map) return { name = "Zone " .. map } end }
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Bolt of Silk Cloth" } }
skills[197] = { 225, 225 }; fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
local t = texts(w)
local go = "Go to Daryl Stack in Tarren Mill, Hillsbrad Foothills and learn Artisan Tailoring."
local at, thenAt = t:find(go, 1, true), t:find("\nThen\n", 1, true)
check(at and thenAt and at < thenAt, "first, before what follows"); check(t:find("Your skill stops at 225 until you do", 1, true), "and why")
check(not t:find("Next rank", 1, true), "not a second time at the foot")
local b = button(w, "Way to the trainer"); check(b, "the way to him"); b:Click(); eq(#marks, 1, "marked"); eq(marks[1][1], D.spots[2399][3], "his map")
-- about to stop: among the steps, before the first that needs it
skills[197] = { 218, 225 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
t = texts(w); at, thenAt = t:find(go, 1, true), t:find("\nThen\n", 1, true)
check(at and thenAt and at > thenAt, "after the step the route is at"); check(t:find("Your skill stops at 225\n", 1, true), "said, without the until")
check(button(w, "Way to the trainer"), "the way to him")
local steps, needs = G.Steps("tailoring"), nil
for _, st in ipairs(steps) do if st.to > 225 and not needs then needs = G.Recipe("tailoring", st.r).name end end
eq(needs, "Runecloth Belt", "the step that passes 225"); local belt = t:find("Runecloth Belt \195\151", 1, true)   -- its own line, not the alternative named above
check(belt and belt > at, "the rank comes before it")
-- far from it: at the foot, with from when, and no way offered yet
skills[197] = { 131, 225 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
t = texts(w); local foot = t:find("Next rank", 1, true)
check(foot and t:find("At skill 200, go to Daryl Stack", 1, true) > foot, "under Next rank"); check(not button(w, "Way to the trainer"), "no way yet")
check(not t:find("Your skill stops", 1, true), "nor a warning")
''',

"at a trainer or a vendor with the profession window open: one window, theirs within the route": START + r'''
skills[197] = { 131, 225 }
ClassTrainerFrame = CreateFrame("Frame", "ClassTrainerFrame"); ClassTrainerFrame:Show()
services = { { "Small Silk Pack", "available", 800, "Tailoring" }, { "Crimson Silk Vest", "unavailable", 2500, "Tailoring" } }
fire("TRAINER_SHOW"); run()
local tw = ForeverArmouryProfTrainer
check(tw and tw:IsShown(), "the trainer's window, alone")
local point
tw.SetPoint = function(_, a, to, b) point = { a, to, b } end
fire("TRAINER_UPDATE"); run(); eq(point[1], "TOPLEFT", "at the trainer's right"); eq(point[2], ClassTrainerFrame, "the trainer's")
-- the profession window opens: the trainer's rows go into the route, and its own window goes
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Bolt of Silk Cloth" } }
fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
check(w and w:IsShown(), "the route"); check(not tw:IsShown(), "the trainer's own window away")
local t = texts(w)
local a, b, c = t:find("At this trainer\n", 1, true), t:find("Small Silk Pack", 1, true), t:find("Your route\n", 1, true)
check(a and b and c and a < b and b < c, "the trainer's rows first, then the route")
check(t:find("Later, from this trainer", 1, true) and t:find("Crimson Silk Vest", 1, true), "what comes later from them")
learned = {}; button(w, "Learn 1"):Click(); eq(#learned, 1, "learned from the route's window"); eq(learned[1], "Small Silk Pack", "the pack")
-- a trainer of another profession is named
skills[165] = { 60, 150 }; services = { { "Fine Leather Gloves", "available", 100, "Leatherworking" } }; fire("TRAINER_UPDATE"); run()
check(texts(w):find("At this trainer \194\183 Leatherworking\n", 1, true), "whose trainer it is")
services = { { "Small Silk Pack", "available", 800, "Tailoring" } }; skills[165] = nil; fire("TRAINER_UPDATE"); run()
-- the route stands beside whichever window is outermost
local by
w.SetPoint = function(_, a, to, b) by = { a, to, b } end
ProfessionsFrame.GetRight = function() return 500 end; ClassTrainerFrame.GetRight = function() return 900 end
fire("TRAINER_UPDATE"); run(); eq(by[2], ClassTrainerFrame, "the trainer's, further right"); eq(by[1], "TOPLEFT", "at its right")
ProfessionsFrame.GetRight = function() return 900 end; ClassTrainerFrame.GetRight = function() return 500 end
fire("TRAINER_UPDATE"); run(); eq(by[2], ProfessionsFrame, "the profession window, further right")
-- the route put away by its X: the trainer's window comes back, on the side away from the profession window
w.CloseButton:Click(); run()
check(not w:IsShown() and tw:IsShown(), "the trainer's own again"); eq(point[1], "TOPRIGHT", "at the trainer's left"); eq(point[3], "TOPLEFT", "its left edge")
ProfessionsFrame.GetLeft = function() return 100 end; ClassTrainerFrame.GetLeft = function() return 600 end
fire("TRAINER_UPDATE"); run(); eq(point[1], "TOPLEFT", "at its right, the profession window being at its left")
-- the profession window shut and opened: together again
ProfessionsFrame.scripts.OnHide(ProfessionsFrame); fire("TRADE_SKILL_SHOW"); run()
check(w:IsShown() and not tw:IsShown(), "one window again")
-- the trainer left: the route alone, with no rows of theirs
ClassTrainerFrame:Hide(); fire("TRAINER_CLOSED"); run()
t = texts(w); check(not t:find("At this trainer", 1, true) and not t:find("Your route\n", 1, true), "the route as it was")
eq(by[2], ProfessionsFrame, "beside the profession window")

-- a vendor: the same
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show()
wares = { { 2321, 100 } }; fire("MERCHANT_SHOW"); run()
local vw = ForeverArmouryProfVendor
check(not (vw and vw:IsShown()), "no vendor's window of its own")
t = texts(w); a, b, c = t:find("At this vendor", 1, true), t:find("Fine Thread", 1, true), t:find("Your route\n", 1, true)
check(a and b and c and a < b and b < c, "the vendor's rows first")
local want = need(G.NeedsOf("tailoring", 131, 225), "Fine Thread").short
check(want > 0, "thread is wanted"); button(w, "Buy what's missing"):Click(); eq(boughtOf(2321), want, "bought from the route's window")
-- the profession window shut: the vendor's own window
ProfessionsFrame:Hide(); ProfessionsFrame.scripts.OnHide(ProfessionsFrame); fire("TRADE_SKILL_CLOSE"); run()
vw = ForeverArmouryProfVendor
check(vw and vw:IsShown() and not w:IsShown(), "the vendor's own"); check(texts(vw):find("Sold here", 1, true), "with its own heading")
''',

"Professions, the window of its own, and the words in chat": START + r'''
skills[197] = { 131, 225 }; skills[182] = { 141, 150 }; skills[185] = { 98, 150 }
SlashCmdList.FOREVERARMOURY("prof")
local w = ForeverArmouryProfessions
check(w and w:IsShown(), "/fa prof opens it")
local said = texts(w)
check(said:find("Tailoring", 1, true) and said:find("Herbalism", 1, true) and said:find("Cooking", 1, true), "a head a profession")
check(said:find("and learn Expert Herbalism.", 1, true) and said:find("Your skill stops at 150", 1, true), "herbalism is about to stop: who to go to")
check(said:find("wow-professions.com", 1, true), "the guides are credited")
SlashCmdList.FOREVERARMOURY("prof"); check(not w:IsShown(), "and puts it away")
-- the skill rises: the rank, once
fire("SKILL_LINES_CHANGED"); printed = {}
skills[182] = { 142, 150 }; fire("SKILL_LINES_CHANGED")
check(allSaid():find("Herbalism stops at 150. Learn Expert", 1, true), "the rank is said")
check(not allSaid():find("next on your route", 1, true), "a point within a step: no next step said")
local n = #printed
skills[182] = { 143, 150 }; fire("SKILL_LINES_CHANGED"); eq(#printed, n, "once a session")
-- a step ends: the next recipe and how it is come by
local st = G.StepAt("tailoring", 131)
skills[197] = { st.to, 225 }; fire("SKILL_LINES_CHANGED")
check(allSaid():find("Tailoring " .. st.to .. ": next on your route", 1, true), "the next step is said")
check(allSaid():find("Bolt of Mageweave", 1, true) and allSaid():find("Learn at 140 from a trainer", 1, true), "its recipe, and how it is come by")
SlashCmdList.FOREVERARMOURY("prof step"); eq(G.DB().reach, "step", "/fa prof step")
''',

"the step crafted in a click, and stopped where the skill should stop": START + r'''
local crafted, stops = {}, 0
C_TradeSkillUI.CraftRecipe = function(id, n) crafted[#crafted + 1] = { id, n } end
skills[197] = { 131, 225 }
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Bolt of Silk Cloth", "Small Silk Pack" } }
fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
local pack = R("tailoring", "Small Silk Pack")
local function craftButton() return find(w, function(c) return c.kind == "Button" and type(c.text) == "string" and c.text:find("^Craft ") end) end
check(not craftButton(), "nothing in the bags: no button")
for _, g in ipairs(pack.reagents) do bags[g[1]] = g[2] * 5 end
fire("BAG_UPDATE_DELAYED"); run()
-- the game can't be told to stop here: the points still to go at most, so nothing is made past the end
eq(craftButton().text, "Craft 5", "what the bags allow")
for _, g in ipairs(pack.reagents) do bags[g[1]] = g[2] * 50 end
fire("BAG_UPDATE_DELAYED"); run()
local st = G.StepAt("tailoring", 131)
eq(craftButton().text, "Craft " .. (st.to - 131), "the points to the step's end")
G.SetGoal("tailoring", 134); run(); eq(craftButton().text, "Craft 3", "to the skill set")
craftButton():Click(); eq(#crafted, 1, "one call"); eq(crafted[1][1], 2, "the pack's own number"); eq(crafted[1][2], 3, "three of it")
G.SetGoal("tailoring", 131); run(); check(not craftButton(), "at the skill set: no button")
-- the game can be told to stop: the crafts to expect, stopped as the skill gets there
C_TradeSkillUI.StopRecipeRepeat = function() stops = stops + 1 end
C_TradeSkillUI.GetRemainingRecasts = function() return 4 end
G.SetGoal("tailoring", 134); run()
eq(craftButton().text, "Craft 3", "the crafts to expect: orange, one a point")
craftButton():Click()
skills[197] = { 133, 225 }; fire("SKILL_LINES_CHANGED"); eq(stops, 0, "not yet")
skills[197] = { 134, 225 }; fire("SKILL_LINES_CHANGED"); eq(stops, 1, "stopped at the skill set")
check(allSaid():find("Tailoring 134: crafting stopped, the skill you set.", 1, true), "and said why")
skills[197] = { 135, 225 }; fire("SKILL_LINES_CHANGED"); eq(stops, 1, "once")
-- the rank's cap ends it too
G.SetGoal("tailoring", nil); skills[197] = { 137, 138 }; fire("SKILL_LINES_CHANGED"); run()
craftButton():Click(); skills[197] = { 138, 138 }; fire("SKILL_LINES_CHANGED"); eq(stops, 2, "stopped at the cap")
check(allSaid():find("your rank's cap", 1, true), "said so"); run(); check(not craftButton(), "no button at the cap")
''',

"the way to the nearest trainer, vendor or seller": START + r'''
-- the data: every spot is on its map, every row's NPC has a spot
for id, s in pairs(D.spots) do
  check(type(s[1]) == "string" and (s[2] == "A" or s[2] == "H" or s[2] == "N"), "spot " .. id .. ": a name and a side")
  check(s[4] >= 0 and s[4] <= 1 and s[5] >= 0 and s[5] <= 1 and s[3] > 0, "spot " .. id .. ": on its map")
end
for item, ids in pairs(D.shops) do
  check(D.vendor[item], "a shop's item is a vendor's supply")
  for _, id in ipairs(ids) do check(D.spots[id], "a shop has a spot") end
end
for item in pairs(D.vendor) do check(D.shops[item] and #D.shops[item] > 0, "somebody sells supply " .. item) end
-- where the character stands, and what the game is told
local here, marks, tom = { 1, 0, 0 }, {}, {}
function UnitPosition() return here[2], here[3], 0, here[1] end
UiMapPoint = { CreateFromCoordinates = function(map, x, y) return { map, x, y } end }
C_Map = { SetUserWaypoint = function(p) marks[#marks + 1] = p end, CanSetUserWaypointOnMap = function() return true end,
          GetMapInfo = function(map) return { name = "Zone " .. map } end }
local tracked; C_SuperTrack = { SetSuperTrackedUserWaypoint = function(on) tracked = on end }
skills[197] = { 215, 225 }
-- trainers: the next rank's when the skill is about to stop, the nearest of them, the character's side only
local ids = G.TrainerIds("tailoring", 215, 225)
check(#ids > 0, "trainers with a spot")
for _, id in ipairs(ids) do check(D.spots[id][2] ~= "A", "none of the other side") end
local far = ids[#ids]; local s = D.spots[far]
here = { s[6], s[7] + 30, s[8] + 40 }
local id, yards = G.Nearest(ids); eq(id, far, "the one stood by"); eq(yards, 50, "fifty yards off")
check(G.GoTrainer("tailoring"), "the way is shown"); eq(#marks, 1, "one mark")
eq(marks[1][1], s[3], "on its map"); eq(marks[1][2], s[4], "at its x"); eq(marks[1][3], s[5], "at its y"); eq(tracked, true, "and followed")
check(allSaid():find(s[1] .. ", Zone " .. s[3], 1, true) and allSaid():find("marked on your map, 50 yards.", 1, true), "said who, where and how far")
-- on another continent: still shown, with no distance
here = { 9999, 0, 0 }
id, yards = G.Nearest(ids); check(id and yards == nil, "one all the same, no yards")
-- the game won't say where: the same
UnitPosition = function() return nil end
id, yards = G.Nearest(ids); check(id and yards == nil, "nowhere: one all the same")
UnitPosition = function() return here[2], here[3], 0, here[1] end
-- a vendor of what is missing: the one selling the most of it
bags = {}
local shops, count = G.ShopIds("tailoring", 215, 225)
check(#shops > 0, "vendors of what is missing")
check(G.GoVendor("tailoring"), "the way to a vendor"); eq(#marks, 2, "marked")
-- holding everything a vendor sells: nothing to go for
for item in pairs(D.vendor) do bags[item] = 100000 end
eq(#G.ShopIds("tailoring", 215, 225), 0, "nothing missing"); check(not G.GoVendor("tailoring"), "nowhere to go"); eq(#marks, 2, "no mark")
bags = {}
-- a pattern's seller
local gloves = R("tailoring", "Runecloth Gloves")
local spotted = 0
for _, key in ipairs(G.ORDER) do for _, r in ipairs(D.profs[key].recipes) do
  for _, row in ipairs(r.sold or {}) do if row[6] then spotted = spotted + 1; check(D.spots[row[6]], "a seller's spot is there") end end
end end
check(spotted > 40, "the data has sellers with a spot")
eq(#G.SellerIds(gloves), 0, "the map has no spot for the gloves' seller: no way to show")
D.spots[99999] = { gloves.sold[1][1], "N", 1452, 0.5, 0.5, 1, 6700, -4600 }; gloves.sold[1][6] = 99999   -- say it had one
local sellers = G.SellerIds(gloves)
check(#sellers > 0, "the gloves' seller, with a spot"); check(G.GoSeller(gloves), "the way to the seller"); eq(#marks, 3, "marked")
eq(#G.SellerIds(R("tailoring", "Bolt of Silk Cloth")), 0, "a trainer's recipe has no seller")
-- TomTom, when it is there, gets it
TomTom = { AddWaypoint = function(self, map, x, y, opts) tom[#tom + 1] = { map, x, y, opts.title }; return {} end }
check(G.GoSeller(gloves), "by TomTom"); eq(#tom, 1, "TomTom has it"); eq(#marks, 3, "the game's pin is left alone")
eq(tom[1][4], D.spots[G.Nearest(sellers)][1], "under the seller's name"); check(allSaid():find("TomTom points the way", 1, true), "said so")
TomTom = nil
-- the buttons beside the profession window
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Bolt of Silk Cloth" } }
fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
check(button(w, "Way to a vendor"), "a vendor's button"); check(button(w, "Way to the trainer"), "the trainer's, the skill about to stop")
button(w, "Way to the trainer"):Click(); eq(#marks, 4, "the trainer's click marks")
button(w, "Way to a vendor"):Click(); eq(#marks, 5, "the vendor's click marks")
-- the cap far off, a rank still to come: no trainer's button
skills[197] = { 131, 225 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
check(texts(w):find("Artisan", 1, true) and not button(w, "Way to the trainer"), "no trainer's away from the cap")
skills[197] = { 236, 300 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
check(button(w, "Way to the seller"), "the seller's, a pattern being wanted")
button(w, "Way to the seller"):Click(); eq(#marks, 6, "the seller's click marks"); eq(marks[6][1], 1452, "at the seller's spot")
-- by command
SlashCmdList.FOREVERARMOURY("prof vendor tailoring"); eq(#marks, 7, "/fa prof vendor tailoring")
SlashCmdList.FOREVERARMOURY("prof trainer"); eq(#marks, 8, "/fa prof trainer, the one profession")
SlashCmdList.FOREVERARMOURY("prof trainer alchemy"); eq(#marks, 8, "not a profession of the character's")
-- neither TomTom nor a pin: the spot is said
C_Map.SetUserWaypoint = nil
check(not G.GoSeller(gloves), "nothing to mark with"); check(allSaid():find(": at %d", 1) , "the spot said")
''',

"what an adversarial review found": START + r'''
-- a leather is got, not made of the leather below it
skills[165] = { 150, 225 }
local lw = G.Needs("leatherworking", 150, 185)
check(need(lw, "Heavy Leather"), "heavy leather asked for as itself"); check(not need(lw, "Medium Leather") or need(lw, "Medium Leather").total < need(lw, "Heavy Leather").total * 5, "not as five medium each")
local early = G.Needs("leatherworking", 30, 55)
check(need(early, "Light Leather") and not need(early, "Ruined Leather Scraps"), "light leather, not scraps")
for _, key in ipairs(G.ORDER) do for _, r in ipairs(D.profs[key].recipes) do
  if r.raw then for _, n in ipairs(G.Needs(key, 1, 300)) do for _, g in ipairs(r.reagents) do
    local used; for _, o in ipairs(D.profs[key].recipes) do if o ~= r then for _, x in ipairs(o.reagents) do if x[1] == g[1] then used = true end end end end
    local step; for _, st in ipairs(G.Steps(key)) do if G.Recipe(key, st.r) == r then step = true end end
    check(n.id ~= g[1] or used or step, key .. ": nothing is asked for only to make " .. r.name)
  end end end
end end
-- two professions sharing a supply don't both count the same held ones
skills[197] = { 60, 150 }; skills[165] = { 60, 150 }
local a, b = G.Needs("tailoring", 60, 150), G.Needs("leatherworking", 60, 150)
local shared
for _, n in ipairs(a) do if n.vendor and need(b, n.name) then shared = n end end
check(shared, "a supply both use")
local both = shared.total + need(b, shared.name).total
bags[shared.id] = 40; check(both > 80, "more than is held, twice over")
local stock = {}
local sa, sb = need(G.Needs("tailoring", 60, 150, stock), shared.name), need(G.Needs("leatherworking", 60, 150, stock), shared.name)
eq(sa.short + sb.short, both - 40, "the forty taken off once")
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show(); wares = { { shared.id, 100 } }
eq(G.Vendor().lines[1].buy, both - 40, "the vendor buys what both still need")
-- leatherworking comes before tailoring in the guide's order: it takes its share first
eq(need(G.NeedsOf("leatherworking", 60, 150), shared.name).short, math.max(0, need(b, shared.name).total - 40), "the first profession's list: the forty off")
eq(need(G.NeedsOf("tailoring", 60, 150), shared.name).short, shared.total - math.max(0, 40 - need(b, shared.name).total), "the second's: what the first left")
MerchantFrame:Hide(); bags = {}; skills[197] = nil; skills[165] = nil
-- the bank's materials are counted for lists, not for crafting
skills[197] = { 131, 225 }
local pack = R("tailoring", "Small Silk Pack")
for _, g in ipairs(pack.reagents) do bank[g[1]] = g[2] * 9 end
eq(G.CanMake(pack), 9, "held for nine, in the bank"); eq(G.InBags(pack.reagents[1][1]), 0, "none in the bags")
C_TradeSkillUI.CraftRecipe = function() end
recipesKnown = { line = 197, names = { "Small Silk Pack" } }; fire("TRADE_SKILL_SHOW")
eq(G.CraftPlan("tailoring", 131, 225), nil, "nothing to craft from the bank")
eq(G.CanMake(pack, true), 0, "the bags alone make none")
for _, g in ipairs(pack.reagents) do bags[g[1]] = g[2] * 2 end
eq(G.CanMake(pack), 11, "eleven with the bank"); eq(G.CanMake(pack, true), 2, "two from the bags")
bags = {}
bank = {}
-- crafting of this part's that ended is forgotten: the player's own crafting afterwards is not stopped
local stops = 0
C_TradeSkillUI.StopRecipeRepeat = function() stops = stops + 1 end
C_TradeSkillUI.GetRemainingRecasts = function() return 17 end
for _, g in ipairs(pack.reagents) do bags[g[1]] = g[2] * 50 end
check(G.Craft("tailoring"), "crafting started"); fire("UPDATE_TRADESKILL_CAST_STOPPED")
local to = G.StepAt("tailoring", 131).to
skills[197] = { to, 225 }; fire("SKILL_LINES_CHANGED"); eq(stops, 0, "ended before: nothing stopped at the step's end")
skills[197] = { 131, 225 }; C_TradeSkillUI.CraftRecipe = function() error("no") end
eq(G.Craft("tailoring"), nil, "the game refusing"); check(allSaid():find("The game refused to craft Small Silk Pack.", 1, true), "is said")
bags = {}
-- who to go to: a rank had from a book or a quest is nobody's to teach
skills[197] = nil; skills[185] = { 141, 150 }
local function names(ids) local t = {}; for _, id in ipairs(ids) do t[D.spots[id][1]] = true end; return t end
local ranks = D.profs.cooking.trainers
local function rows(t) local out = {}; for _, list in ipairs({ t.H or false, t.both or false }) do if list then for _, w in ipairs(list) do out[w[2]] = true end end end; return out end
local near = names(G.TrainerIds("cooking", 141, 150))
for name in pairs(near) do check(rows(ranks.Expert)[name], name .. " gives Expert") end
for rank, t in pairs(ranks) do if rank ~= "Expert" and (t.book or t.quest) then for name in pairs(rows(t)) do
  check(not near[name] or rows(ranks.Expert)[name], name .. " of " .. rank .. " is not who gives Expert")
end end end
local far = names(G.TrainerIds("cooking", 100, 150))
for rank, t in pairs(ranks) do if t.book or t.quest then for name in pairs(rows(t)) do
  local teaches; for other, o in pairs(ranks) do if not (o.book or o.quest) and rows(o)[name] then teaches = true end end
  check(not far[name] or teaches, name .. ", a book's seller or quest's giver, is no recipe trainer")
end end end
skills[185] = { 240, 300 }; check(#G.TrainerIds("cooking", 240, 300) > 0, "past the trained ranks: the trainers there are")
skills[185] = nil
-- a trainer for both sides is offered to both, whatever side its spot is marked
skills[171] = { 10, 75 }
local seen = names(G.TrainerIds("alchemy", 10, 75))
for _, w in ipairs(D.profs.alchemy.trainers.Apprentice.both or {}) do if w[3] then check(seen[w[2]], w[2] .. " is offered to the Horde") end end
skills[171] = nil
-- vendors of the other side are not counted as somewhere to go
skills[197] = { 131, 225 }
local marks = 0
UnitPosition = function() return 0, 0, 0, 0 end
C_Map = { SetUserWaypoint = function() marks = marks + 1 end, HasUserWaypoint = function() return true end }
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { m, x, y } end }
for _, id in ipairs((G.ShopIds("tailoring", 131, 225))) do check(D.spots[id][2] ~= "A", "no Alliance vendor for the Horde") end
-- the commands
SlashCmdList.FOREVERARMOURY("prof trainers tailoring"); eq(marks, 1, "/fa prof trainers: a trainer")
check(allSaid():find("marked on your map", 1, true), "marked"); check(not allSaid():find("Nothing a vendor sells", 1, true), "not taken for a vendor")
SlashCmdList.FOREVERARMOURY("prof vendors tailoring"); eq(marks, 2, "/fa prof vendors")
SlashCmdList.FOREVERARMOURY("prof tailoring -5"); eq(G.Goal("tailoring"), nil, "no skill below 1"); SlashCmdList.FOREVERARMOURY("prof tailoring 0"); eq(G.Goal("tailoring"), nil, "nor 0")
SlashCmdList.FOREVERARMOURY("prof tailoring"); check(allSaid():find("/fa prof tailoring 230 sets the skill", 1, true), "a profession alone: how to use it")
check(not (ForeverArmouryProfessions and ForeverArmouryProfessions:IsShown()), "and no window opened by it")
-- the game not taking the pin is not called marked
C_Map.HasUserWaypoint = function() return false end
local before = #printed; check(not G.GoTrainer("tailoring"), "the pin refused")
check(not printed[#printed]:find("marked on your map", 1, true) and #printed > before, "the spot is said, not that it was marked")
-- TomTom's arrow is asked for, and the mark before is taken away
local added, removed = {}, {}
TomTom = { AddWaypoint = function(self, m, x, y, o) added[#added + 1] = o; return { n = #added } end, RemoveWaypoint = function(self, uid) removed[#removed + 1] = uid.n end }
G.GoTrainer("tailoring"); G.GoTrainer("tailoring")
eq(added[1].crazy, true, "the arrow asked for"); eq(#removed, 1, "the first mark removed"); eq(removed[1], 1, "the one before")
TomTom = nil
-- the box of a skill to stop at
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Small Silk Pack" } }; fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
local box = find(w, function(c) return c.kind == "EditBox" end)
check(box, "the box"); local text, focus = "", false
box.GetText = function() return text end; box.SetText = function(_, t) text = t end; box.HasFocus = function() return focus end
box.Hide = function(self) self.shown = false; if focus then focus = false; self.scripts.OnEditFocusLost(self) end end
box.ClearFocus = function(self) if focus then focus = false; self.scripts.OnEditFocusLost(self) end end
local function click() focus = true; box.scripts.OnEditFocusGained(box) end
-- clicked into and out of with nothing typed: nothing set
click(); box:ClearFocus(); eq(G.Goal("tailoring"), nil, "in and out: no skill set")
-- typing survives the window being drawn again
click(); text = "2"; fire("BAG_UPDATE_DELAYED"); run(); check(focus, "still being typed into"); eq(G.Goal("tailoring"), nil, "nothing set half way")
eq(text, "2", "and what was typed is still there")
text = "230"; box.scripts.OnEnterPressed(box); eq(G.Goal("tailoring"), 230, "Enter sets it")
-- Escape leaves things as they were
G.SetReach("rank", "tailoring"); run(); eq(G.Goal("tailoring"), nil, "put aside")
click(); text = "150"; box.scripts.OnEscapePressed(box); eq(G.Goal("tailoring"), nil, "Escape: still aside"); eq(text, "230", "the number back")
-- clicked into and out of with the old number left as it was: still aside
click(); box:ClearFocus(); eq(G.Goal("tailoring"), nil, "in and out, the number untouched: not put back on")
-- emptied, the skill set is taken away
click(); text = "240"; box.scripts.OnEnterPressed(box); eq(G.Goal("tailoring"), 240, "a new number sets it")
click(); text = ""; box:ClearFocus(); eq(G.Goal("tailoring"), nil, "emptied: taken away")
-- the window's own page of professions: the route is put away
ProfessionsFrame.BookPage = CreateFrame("Frame", nil, ProfessionsFrame); ProfessionsFrame.BookPage:Hide()
fire("BAG_UPDATE_DELAYED"); run(); check(w:IsShown(), "shown by the crafting page")
ProfessionsFrame.BookPage:Show(); fire("BAG_UPDATE_DELAYED"); run(); check(not w:IsShown(), "away by the page of professions")
''',

'a vendor\'s buying looks as far as its own choice, apart from the route\'s': START + r'''
skills[197] = { 131, 225 }
local function thread(to) local n = need(G.Needs("tailoring", 131, to), "Fine Thread"); return n and n.total or 0 end
local step = G.StepAt("tailoring", 131).to
check(thread(134) < thread(225), "more thread to the cap than to 134: " .. thread(134) .. ", " .. thread(225))
local function reach() return G.BuyReach("tailoring", 131, 225) end
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show()
wares = { { 2321, 100 } }; fire("MERCHANT_SHOW"); run()
local vw = ForeverArmouryProfVendor
local function pick(w, label) for _, b in ipairs(w.buys) do if b:IsShown() and b.label.text == label then return b end end end
local function lit(w) for _, b in ipairs(w.buys) do if b:IsShown() and b.dot.coords and b.dot.coords[1] == 0.25 then return b.label.text end end end
local function total() return G.Vendor().lines[1].total end
-- no choice made: as far as the route's lists look, a skill of the player's own included
eq(G.Buy(), nil, "no choice yet"); eq(lit(vw), "as the route", "the route's dot lit"); check(pick(vw, "as the route") and pick(vw, "next step") and pick(vw, "to 225") and pick(vw, "to 300"), "the four choices")
eq(total(), thread(225), "the route's reach, the rank's cap")
G.SetGoal("tailoring", 134); run(); eq(total(), thread(134), "and its skill to stop at")
-- to the cap for the buying, the route still stopping at 134
pick(vw, "to 225"):Click(); run()
eq(G.Buy(), "rank", "the buying's own choice"); eq(lit(vw), "to 225", "its dot lit"); eq(reach(), 225, "to the cap"); eq(total(), thread(225), "bought for to the cap")
eq(G.Goal("tailoring"), 134, "the route's skill untouched"); eq(G.DB().reach, "rank", "and its reach")
eq(need(G.NeedsOf("tailoring", 131, 225), "Fine Thread").total, thread(134), "the route's own list still stops at 134")
local want = need(G.Needs("tailoring", 131, 225), "Fine Thread").short
button(vw, "Buy what's missing"):Click(); eq(boughtOf(2321), want, "and that is what the click buys")
bought = {}
pick(vw, "to 300"):Click(); run(); eq(G.Buy(), "all", "to the end"); eq(reach(), 300, "to 300"); eq(total(), thread(300), "all of it")
pick(vw, "next step"):Click(); run(); eq(G.Buy(), "step", "the step"); eq(reach(), step, "to the step's end"); eq(total(), thread(step), "the step's")
pick(vw, "as the route"):Click(); run(); eq(G.Buy(), nil, "back with the route"); eq(reach(), 134, "its 134"); eq(total(), thread(134), "its 134 again")
-- the route's choice changes nothing of the buying's
G.SetBuy("rank"); G.SetReach("all", "tailoring"); run(); eq(G.Buy(), "rank", "kept"); eq(total(), thread(225), "the cap still")
G.SetReach("rank"); G.SetGoal("tailoring", 134)
-- a pattern past the player's skill: left out with the route, offered once the buying looks further
skills[197] = { 236, 300 }; G.SetGoal("tailoring", 238); G.SetBuy(nil); wares = { { 14481, 16000, 1, 1 } }; fire("MERCHANT_UPDATE"); run()
eq(G.Vendor().patterns[1], nil, "as the route, stopping at 238: no pattern of 240")
G.SetBuy("all"); run(); eq(G.Vendor().patterns[1] and G.Vendor().patterns[1].id, 14481, "to 300: its pattern")
-- at the last rank the cap is the route's end: that choice is there once
local n = 0; for _, b in ipairs(vw.buys) do if b:IsShown() and b.label.text == "to 300" then n = n + 1 end end
eq(n, 1, "to 300 once"); check(not pick(vw, "to cap") and #vw.buys >= 3, "and no second cap")
-- by command
SlashCmdList.FOREVERARMOURY("prof buy rank"); eq(G.Buy(), "rank", "/fa prof buy rank"); check(said("buys to your rank's cap"), "said")
SlashCmdList.FOREVERARMOURY("prof buy route"); eq(G.Buy(), nil, "/fa prof buy route"); check(said("as far as your route's lists look"), "said")
-- a saved value that is no choice is none
G.DB().buy = "everything"; eq(G.Buy(), nil, "not a choice")
G.SetBuy("everything"); eq(G.DB().buy, nil, "nor kept as one")
-- in the route's window, at the vendor: the vendor's rows have the buying's choice, the route its own
skills[197] = { 131, 225 }; G.SetGoal("tailoring", 134); G.DB().buy = nil; wares = { { 2321, 100 } }
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Bolt of Silk Cloth" } }; fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
check(w:IsShown() and not vw:IsShown(), "one window"); check(pick(w, "to 225") and pick(w, "as the route"), "the buying's choices in it")
pick(w, "to 225"):Click(); run()
eq(G.Buy(), "rank", "set from there"); eq(G.Goal("tailoring"), 134, "the route still at 134"); eq(total(), thread(225), "the vendor's rows to the cap")
check(texts(w):find("At this vendor", 1, true), "under the vendor's heading")
-- the trainer's rows have no such choice, nor the route alone
MerchantFrame:Hide(); fire("MERCHANT_CLOSED"); run(); check(not pick(w, "as the route"), "gone with the vendor")
''',

'what later steps use and no step makes: how many to make, and a click that makes them': START + r'''
local crafted = {}
C_TradeSkillUI.CraftRecipe = function(id, n) crafted[#crafted + 1] = { id, n } end
skills[197] = { 122, 225 }
local hood, bolt = R("tailoring", "Azure Silk Hood"), R("tailoring", "Bolt of Silk Cloth")
local st = G.StepAt("tailoring", 122)
local k = G.Crafts(hood, 122, st.to)
local function made(list, name) for _, m in ipairs(list.make) do if m.name == name then return m end end end
-- 2 bolts a hood, and no step makes them: all of them are to be made
local list = G.Needs("tailoring", 122, st.to)
local m = made(list, "Bolt of Silk Cloth")
eq(m.n, 2 * k, "two bolts a hood"); eq(m.runs, 2 * k, "a bolt a craft"); eq(m.r, bolt, "by its recipe"); eq(m.id, 4305, "the bolt")
eq(need(list, "Silk Cloth").short, 8 * k, "and their cloth is still on the list to get")
-- bolts held are taken off; cloth held changes nothing of what is to be made
bags[4305] = 3; eq(made(G.Needs("tailoring", 122, st.to), "Bolt of Silk Cloth").n, 2 * k - 3, "three held")
bags[4306] = 1000; list = G.Needs("tailoring", 122, st.to)
eq(made(list, "Bolt of Silk Cloth").n, 2 * k - 3, "cloth held: the bolts are still to make"); eq(need(list, "Silk Cloth").short, 0, "and no cloth to get")
bags[4305] = 2 * k; eq(made(G.Needs("tailoring", 122, st.to), "Bolt of Silk Cloth"), nil, "all held: nothing to make")
bags = {}
-- the bolts a step of the route makes are that step's: only the rest is to be made besides
local bs; for _, s in ipairs(G.Steps("tailoring")) do if G.Recipe("tailoring", s.r) == bolt then bs = s end end
check(bs, "the route has a step of silk bolts")
list = G.Needs("tailoring", bs.from, 225)
local own = G.Crafts(bolt, bs.from, bs.to) * bolt.makes
m = made(list, "Bolt of Silk Cloth")
check(m and m.n > 0, "more bolts than the step makes: " .. tostring(m and m.n))
eq(need(list, "Silk Cloth").total, 4 * (own + m.n), "the step's bolts and the rest, together all the cloth")
-- a longer stretch takes more of them
check(made(G.Needs("tailoring", 122, 225), "Bolt of Silk Cloth").n > 2 * k, "to the cap: more than the step's")
-- in the window: how many, and what a bolt takes while there is no cloth
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Azure Silk Hood", "Bolt of Silk Cloth" } }
G.SetReach("step"); fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
local function makeButton() return find(w, function(c) return c.kind == "Button" and c:IsShown() and type(c.text) == "string" and c.text:find("^Make ") end) end
local said = texts(w)
check(said:find("To make for later steps", 1, true) and said:find("to " .. st.to, 1, true), "the heading, and how far it looks")
check(said:find("Bolt of Silk Cloth", 1, true) and said:find("Each takes Silk Cloth ×4", 1, true), "the bolts, and what one takes")
check(not makeButton(), "nothing to make them of: no button")
-- cloth for some in the bags: a button for those, and its click asks the game for them
bags[4306] = 4 * 5 + 3; fire("BAG_UPDATE_DELAYED"); run()
check(texts(w):find("You have the materials for 5", 1, true), "five can be made")
eq(makeButton().text, "Make 5", "the button"); makeButton():Click()
eq(#crafted, 1, "one call"); eq(crafted[1][1], 2, "the bolt's recipe"); eq(crafted[1][2], 5, "five of it")
-- more cloth than is wanted: no more than the bolts still to make
bags[4306] = 4000; fire("BAG_UPDATE_DELAYED"); run()
eq(makeButton().text, "Make " .. 2 * k, "all of them, and no more"); check(not texts(w):find("You have the materials for 1000", 1, true), "and no count of what the cloth could make beyond them")
-- the bank's cloth is said, not crafted with
bags[4306] = nil; bank[4306] = 40; fire("BAG_UPDATE_DELAYED"); run()
check(texts(w):find("The materials for " .. math.min(10, 2 * k) .. " are in the bank", 1, true), "the bank's"); check(not makeButton(), "and no button for it")
bank = {}
-- the recipe not learnt: no button
bags[4306] = 40; recipesKnown.unlearned = { ["Bolt of Silk Cloth"] = true }; G.ids.tailoring = nil; fire("TRADE_SKILL_LIST_UPDATE"); run()
check(not makeButton(), "a recipe the character hasn't: no button")
recipesKnown.unlearned = nil; fire("TRADE_SKILL_LIST_UPDATE"); run(); check(makeButton(), "learnt: back")
-- the game refusing is said
C_TradeSkillUI.CraftRecipe = function() error("no") end
eq(G.Make("tailoring", 4305), nil, "refused"); check(said and _G.said("The game refused to craft Bolt of Silk Cloth"), "and said")
eq(G.Make("tailoring", 1), nil, "a thing that isn't to be made: nothing")
-- all the bolts held: the rows are gone
bags[4305] = 2 * k; fire("BAG_UPDATE_DELAYED"); run()
check(not texts(w):find("To make for later steps", 1, true), "nothing to make: no heading")
''',

'at a trainer who has the next rank: learned in a click': START + r'''
skills[197] = { 220, 225 }; money = 1000000
ClassTrainerFrame = CreateFrame("Frame", "ClassTrainerFrame"); ClassTrainerFrame:Show()
services = { { "Small Silk Pack", "used", 800, "Tailoring" }, { "Artisan", "available", 45000, "Tailoring" } }
local step = nil
function GetTrainerServiceStepIndex() return step end
local function learn(w) return find(w, function(c) return c.kind == "Button" and c:IsShown() and type(c.text) == "string" and c.text:find("^Learn Artisan") end) end
-- a trainer with no rank for the character: the way to one, as before
eq(G.RankHere(), nil, "no step at this trainer"); eq(G.LearnRank(), false, "nothing to learn")
fire("TRAINER_SHOW"); run()
local tw = ForeverArmouryProfTrainer
check(tw:IsShown() and not learn(tw), "no Learn"); check(button(tw, "Way to the trainer"), "the way to one who has it")
-- the trainer has it, and level, skill and money allow
step = 2; fire("TRAINER_UPDATE"); run()
local here = G.RankHere()
eq(here.index, 2, "the trainer's step"); eq(here.kind, "available", "to be learned"); eq(here.cost, 45000, "its cost"); check(here.can, "the money reaches")
local b = learn(tw); check(b and b:IsEnabled(), "Learn, in the trainer's window"); eq(b.text, "Learn Artisan", "named for the rank")
check(not button(tw, "Way to the trainer"), "and no way to go: this is the trainer")
local beside; for _, x in ipairs(tw.buttons) do if x == b then beside = x.money.text end end
eq(beside, G.Money(45000), "its cost beside it")
b:Click(); eq(learned[#learned], "Artisan", "the click learns the rank"); eq(#learned, 1, "and nothing else")
-- money short: the button is there, dimmed, and says why; a click asks nothing of the game
money = 100; fire("TRAINER_UPDATE"); run()
b = learn(tw); check(b and not b:IsEnabled(), "dimmed"); check(texts(tw):find("Your money doesn't reach it", 1, true), "and why")
eq(G.LearnRank(), false, "nothing asked"); eq(#learned, 1, "nor learned"); eq(refused, 0, "the game not troubled")
money = 1000000
-- level or skill short: taught here, with its cost, and no button
services[2][2] = "unavailable"; fire("TRAINER_UPDATE"); run()
check(not learn(tw), "not yet: no button"); check(texts(tw):find("Taught here", 1, true), "but taught here"); eq(G.LearnRank(), false, "and not learned")
-- learned already, or a step that isn't in the list: none
services[2][2] = "used"; eq(G.RankHere(), nil, "learned: none")
services[2][2] = "available"; step = 9; eq(G.RankHere(), nil, "no such service"); step = 0; eq(G.RankHere(), nil, "nor a zero")
-- a game without the call: as before
step = 2; local call = GetTrainerServiceStepIndex; GetTrainerServiceStepIndex = nil
eq(G.RankHere(), nil, "no call, no step"); fire("TRAINER_UPDATE"); run(); check(not learn(tw), "no button")
GetTrainerServiceStepIndex = call
-- with the profession window open: on the route's rank step, in the one window
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Bolt of Silk Cloth" } }; fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
check(w:IsShown() and not tw:IsShown(), "one window"); b = learn(w); check(b and b:IsEnabled(), "Learn on the route's step")
check(not button(w, "Way to the trainer"), "in place of the way")
b:Click(); eq(learned[#learned], "Artisan", "learned from there"); eq(#learned, 2, "once")
-- the skill stopped at the cap: the step is first, and its button is Learn
skills[197] = { 225, 225 }; fire("SKILL_LINES_CHANGED"); run()
check(learn(w), "at the cap: Learn"); check(texts(w):find("Your skill stops at 225 until you do", 1, true), "under what it stops")
-- a trainer of another profession: his step is not this route's
services = { { "Expert", "available", 5000, "Leatherworking" } }; step = 1; fire("TRAINER_UPDATE"); run()
check(not learn(w), "another profession's trainer: no Learn on this route")
-- away from the trainer: the way again
ClassTrainerFrame:Hide(); fire("TRAINER_CLOSED"); run()
check(not learn(w) and button(w, "Way to the trainer"), "the trainer left: the way to one")
''',

'in a form the game won\'t craft in, Craft leaves it first': START + r'''
local crafted = {}
C_TradeSkillUI.CraftRecipe = function(id, n) crafted[#crafted + 1] = { id, n } end
local form, fight = 1, false
function GetShapeshiftForm() return form end
function InCombatLockdown() return fight end
local function class(name) UnitClass = function() return name, name:upper() end; FA.SetClass() end
skills[197] = { 131, 225 }
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Bolt of Silk Cloth", "Small Silk Pack" } }
for _, g in ipairs(R("tailoring", "Small Silk Pack").reagents) do bags[g[1]] = g[2] * 5 end
fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
local function craftButton() return find(w, function(c) return c.kind == "Button" and type(c.text) == "string" and c.text:find("^Craft ") end) end
local b = craftButton(); check(b, "Craft")
b.GetLeft = function() return 400 end; b.GetBottom = function() return 300 end; b.GetWidth = function() return 90 end; b.GetHeight = function() return 22 end
-- a mage: nothing lies over it, whatever the game says of a form
class("Mage"); b.scripts.OnEnter(b); check(not ForeverArmouryProfCraftClick, "no secure button for a mage")
-- a druid out of form: nothing either
class("Druid"); form = 0; b.scripts.OnEnter(b); check(not (ForeverArmouryProfCraftClick and ForeverArmouryProfCraftClick:IsShown()), "nor for a druid out of form")
b:Click(); eq(#crafted, 1, "the plain click crafts")
-- in a form: the game's secure button over Craft, with the macro that leaves it
form = 1; b.scripts.OnEnter(b)
local cover = ForeverArmouryProfCraftClick
check(cover and cover:IsShown(), "laid over Craft"); eq(cover.template, "SecureActionButtonTemplate", "the game's secure button"); eq(cover.parent, UIParent, "on the screen, not in the window")
eq(cover.attrs.type1, "macro", "a macro"); eq(cover.attrs.macrotext1, "/cancelform", "that leaves the form")
local at, size
cover.SetPoint = function(_, a, to, c, x, y) at = { a, to, c, x, y } end; cover.SetSize = function(_, x, y) size = { x, y } end
b.scripts.OnEnter(b); eq(at[2], UIParent, "placed on the screen"); eq(at[4], 400, "at Craft's left"); eq(at[5], 300, "and bottom"); eq(size[1], 90, "its width"); eq(size[2], 22, "its height")
-- a window drawn smaller: the same place on the screen
b.GetEffectiveScale = function() return 0.5 end; UIParent.GetEffectiveScale = function() return 1 end
b.scripts.OnEnter(b); eq(at[4], 200, "half as far, in the screen's measure"); eq(size[1], 45, "and half as wide")
b.GetEffectiveScale = nil
-- its click, the form left by the game, crafts; another mouse button doesn't
cover.scripts.PostClick(cover, "RightButton"); eq(#crafted, 1, "a right click crafts nothing")
b.scripts.OnEnter(b); cover.scripts.PostClick(cover, "LeftButton"); eq(#crafted, 2, "the click crafts"); eq(crafted[2][1], crafted[1][1], "the same recipe as the plain click")
check(not cover:IsShown(), "and it is put away")
-- the mouse gone: away
b.scripts.OnEnter(b); check(cover:IsShown(), "back under the mouse"); cover.scripts.OnLeave(cover); check(not cover:IsShown(), "away with the mouse")
-- a shaman's Ghost Wolf: the same; a priest's Shadowform is left alone
class("Shaman"); b.scripts.OnEnter(b); check(cover:IsShown(), "a shaman's form"); cover.scripts.OnLeave(cover)
class("Priest"); b.scripts.OnEnter(b); check(not cover:IsShown(), "a priest's is left")
-- a fight: never laid, moved or put away in one, and put away as one begins
class("Druid"); b.scripts.OnEnter(b); check(cover:IsShown(), "laid")
fire("PLAYER_REGEN_DISABLED"); check(not cover:IsShown(), "away as the fight begins")
fight = true; local moved = 0; cover.Show = function() moved = moved + 1 end; cover.Hide = function() moved = moved + 1 end; cover.SetPoint = function() moved = moved + 1 end
b.scripts.OnEnter(b); cover.scripts.OnLeave(cover); eq(moved, 0, "untouched in the fight")
cover.Show, cover.Hide = nil, nil; fight = false
-- Make, for the bolts later steps use, is covered the same way, and its click makes them
fight = false; bags[4306] = 40; fire("BAG_UPDATE_DELAYED"); run()
local mk = find(w, function(c) return c.kind == "Button" and c:IsShown() and type(c.text) == "string" and c.text:find("^Make ") end)
check(mk, "Make"); mk.GetLeft = function() return 400 end; mk.GetBottom = function() return 200 end; mk.GetWidth = function() return 90 end; mk.GetHeight = function() return 22 end
local before = #crafted
form = 0; mk.scripts.OnEnter(mk); check(not cover:IsShown(), "out of form: nothing over Make")
form = 1; mk.scripts.OnEnter(mk); check(cover:IsShown(), "in a form: laid over Make")
cover.scripts.PostClick(cover, "LeftButton"); eq(#crafted, before + 1, "its click makes"); eq(crafted[#crafted][1], 1, "the bolts, not the step's craft")
-- the window's other buttons have nothing of it
local other = button(w, "Way to a vendor") or button(w, "Send to Auctionator")
check(other and other.scripts.OnEnter == nil, "no other button lays it")
-- the buttons are used again from one draw to the next: the one that was Craft, now another, lays nothing
bags = {}; fire("BAG_UPDATE_DELAYED"); run()
check(not craftButton() and b:IsShown() and b.text ~= nil and not b.text:find("^Craft "), "Craft's button, now " .. tostring(b.text))
eq(b.scripts.OnEnter, nil, "with nothing of Craft's left on it")
''',

"the list for Auctionator: handed over, or as text to paste": START + r'''
skills[197] = { 131, 225 }
local list = G.ToBuy("tailoring", 131, 225)
check(#list > 0, "something to buy")
for _, it in ipairs(list) do check(it.name ~= "Fine Thread" and it.name ~= "Blue Dye", "no vendor supplies in it") end
local how, text = G.SendList("tailoring", 131, 225)
eq(how, "text", "no Auctionator: text")
check(text:find('^Forever Armoury: Tailoring%^"Silk Cloth";;;;;;;;;;;;;%d+'), "as Auctionator imports it: " .. text)
local got
Auctionator = { API = { v1 = { ConvertToSearchString = function(_, term) return term.searchString .. "=" .. term.quantity end,
  CreateShoppingList = function(_, name, terms) got = { name, terms } end } } }
how, text = G.SendList("tailoring", 131, 225)
eq(how, "made", "handed over"); eq(got[1], "Forever Armoury: Tailoring", "under its name"); eq(#got[2], #list, "every line")
-- 131 to 225 takes 684 Silk Cloth; with 84 held, 600 are asked for
eq(got[2][1], "Silk Cloth=684", "how many, handed over")
bags[4306] = 84
G.SendList("tailoring", 131, 225); eq(got[2][1], "Silk Cloth=600", "less what is held")
Auctionator = nil
how, text = G.SendList("tailoring", 131, 225)
check(text:find('^Forever Armoury: Tailoring%^"Silk Cloth";;;;;;;;;;;;;600%^'), "and so in the text: " .. text)
Auctionator = { API = { v1 = { ConvertToSearchString = function() return "x" end, CreateShoppingList = function() end } } }
setmetatable(bags, { __index = function() return 100000 end })
eq((G.SendList("tailoring", 131, 200)), "none", "everything held: nothing to send")
''',

"an Alliance character gets its own trainers and sellers": START + r'''
check(G.Source(R("tailoring", "Azure Silk Cloak")):find("Jun'ha, Arathi Highlands", 1, true), "the Horde's seller for the Horde")
faction = "Alliance"
skills[197] = { 131, 225 }
check(G.NextRank("tailoring", 131, 225).where:find("Timothy Worthington", 1, true), "the Alliance's Artisan trainer")
check(not G.Source(R("tailoring", "Azure Silk Cloak")):find("Jun'ha", 1, true), "not the Horde's seller")
check(G.Source(R("tailoring", "Azure Silk Cloak")):find("Norvin Alderman", 1, true), "of the Alliance's two, the one who always has it")
''',

"a vendor's click buys the bundles whole, as far as the money goes, and leaves an alternative's pattern": START + r'''
skills[197] = { 131, 225 }
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show()
recipesKnown = { line = 197, names = { "Small Silk Pack" } }; fire("TRADE_SKILL_SHOW")
-- 131 to 225 uses 69 Fine Thread (6 held), 102 Red Dye (sold in fives, stacking to 12) and 93 Silken Thread (two left)
wares = { { 2321, 100 }, { 2604, 250, 5, stack = 12 }, { 4291, 500, 1, 2 }, { 7089, 1500, 1, 1 } }
bags[2321] = 6
local v = G.Vendor()
eq(v.lines[1].name, "Fine Thread", "thread first"); eq(v.lines[1].buy, 63, "63 thread")
eq(v.lines[2].buy, 105, "21 fives of dye"); eq(v.lines[2].cost, 5250, "at 2s 50c the five"); eq(v.lines[3].buy, 2, "the two silken thread")
eq(v.cost, 12550, "63 x 1s + 21 x 2s 50c + 2 x 5s")
fire("MERCHANT_SHOW"); run()
local w = ForeverArmouryProfVendor
check(texts(w):find("1|cffffd100g|r 25|cffc7c7cfs|r 50|cffeda55fc|r", 1, true), "the cost beside the button")
-- the window has been read and the cloak isn't known: its pattern is an alternative's, named and left to the player
eq(#v.patterns, 1, "the cloak's pattern"); check(v.patterns[1].alt and not v.patterns[1].unsure, "an alternative, and not known")
check(texts(w):find("an alternative", 1, true), "named as one")
check(not button(w, "Buy the pattern") and not button(w, "Buy the patterns"), "no button for an alternative's pattern")
eq(G.BuyPatterns(), 0, "nor bought by the call"); eq(boughtOf(7089), 0, "none bought")
-- no money: the button is not to be clicked
money = 0; fire("PLAYER_MONEY"); run(); check(not button(w, "Buy what's missing"):IsEnabled(), "no money: not to be clicked")
-- ten silver: ten thread from the top line, and nothing of the next
money = 1000; fire("PLAYER_MONEY"); run()
eq(G.BuySupplies(), 1000, "what was spent"); eq(boughtOf(2321), 10, "ten thread"); eq(boughtOf(2604), 0, "no dye: the money is gone")
-- the thread arrives; with money the rest is bought, the dye in its fives
bags[2321] = 16; bought = {}; money = 1000000; fire("PLAYER_MONEY"); run()
button(w, "Buy what's missing"):Click()
eq(boughtOf(2321), 53, "the rest of the thread"); eq(boughtOf(2604), 105, "105 dye"); eq(boughtOf(4291), 2, "the vendor's two"); eq(boughtOf(7089), 0, "no pattern")
for _, b in ipairs(bought) do check(b[1] ~= 2604 or b[2] == 10 or b[2] == 5, "dye by whole fives, two to a stack of 12") end
wait(4); bags = {}; bought = {}
-- what isn't for this character, or costs more than money, is not sold here as far as the lists go
wares = { { 2321, 100, token = true }, { 2604, 250, 5, cannot = true }, { 4291, 500 } }
v = G.Vendor()
eq(#v.lines, 1, "one line"); eq(v.lines[1].name, "Silken Thread", "the one sold for money")
local away = {}; for _, n in ipairs(v.away) do away[n.name] = true end
check(away["Fine Thread"] and away["Red Dye"], "the others are to be had elsewhere")
eq(G.BuySupplies(), 46500, "93 silken thread"); eq(boughtOf(2321), 0, "no thread"); eq(boughtOf(2604), 0, "no dye")
wait(4); bought = {}
-- a pattern for a step gone by is not offered: the gloves are crafted from 240 to 250 and an alternative to 270
wares = { { 14481, 16000, 1, 1 } }
skills[197] = { 275, 300 }; eq(#G.Vendor().patterns, 0, "past the gloves: no pattern")
-- the route's own pattern: not without its price, and once
skills[197] = { 236, 300 }
money = 15999; eq(G.BuyPatterns(), 0, "a copper short: not bought"); eq(boughtOf(14481), 0, "nothing sent")
money = 16000; eq(G.BuyPatterns(), 1, "with its price: bought"); eq(G.BuyPatterns(), 0, "a second click before it is in the bags buys nothing")
eq(boughtOf(14481), 1, "one pattern")
''',

"a trainer: nothing for steps gone by, a material's recipe, the money for one of two, and the gold marks": START + r'''
skills[197] = { 131, 225 }
recipesKnown = { line = 197, names = { "Small Silk Pack" } }; fire("TRADE_SKILL_SHOW")
ClassTrainerFrame = CreateFrame("Frame", "ClassTrainerFrame"); ClassTrainerFrame:Show()
function ClassTrainerFrame_InitServiceButton() end
-- the hood's step (120 to 125) is behind; the bolts are what the pack (125 to 140) is made of; the vest comes at 150
services = { { "Azure Silk Hood", "available", 300, "Tailoring" }, { "Bolt of Silk Cloth", "available", 300, "Tailoring" },
  { "Bolt of Mageweave", "available", 400, "Tailoring" }, { "Crimson Silk Vest", "unavailable", 2500, "Tailoring" } }
local t = G.Trainer()
eq(#t.now, 2, "two to learn"); eq(t.now[1].name, "Bolt of Silk Cloth", "the bolts a step ahead is made of"); eq(t.now[2].name, "Bolt of Mageweave", "and the next step's")
eq(t.marks["Azure Silk Hood"], nil, "a step gone by: no mark")
-- money for either, not for both: one is learned and the trainer is not asked for the other
money = 500; t = G.Trainer()
eq(t.can, 1, "the money reaches one"); eq(t.canCost, 400, "its cost")
eq(G.Learn(), 1, "one learned"); eq(#learned, 1, "one sent"); eq(refused, 0, "none asked for without the money")
-- the marks in the trainer's own list: bright, faint, none
money = 1000000; learned = {}
local rows = {}
for i, name in ipairs({ "Bolt of Silk Cloth", "|cff808080Crimson Silk Vest|r", "Azure Silk Hood" }) do
  rows[i] = CreateFrame("Button"); rows[i].name = rows[i]:CreateFontString(); rows[i].name:SetText(name)
end
ClassTrainerFrame.ScrollBox = { ForEachFrame = function(_, fn) for _, b in ipairs(rows) do fn(b) end end }
fire("TRAINER_SHOW"); run()
local function mark(i) local m = rows[i].ForeverArmouryMark; return m and m:IsShown() and m:GetAlpha() or nil end
eq(mark(1), 1, "bright on one to learn now"); eq(mark(2), 0.4, "faint on one for later, whatever colour its name"); eq(mark(3), nil, "none off the route")
-- the game filling a row again asks for its mark again
check(hooked.ClassTrainerFrame_InitServiceButton, "the game's row-filling is followed")
rows[1].name:SetText("Azure Silk Hood"); hooked.ClassTrainerFrame_InitServiceButton(rows[1]); eq(mark(1), nil, "the row is another recipe's now: its mark is gone")
''',

"crafting a recipe gone yellow, crafting that is over, and an enchant": START + r'''
local crafted, stops = {}, 0
C_TradeSkillUI.CraftRecipe = function(id, n) crafted[#crafted + 1] = { id, n } end
skills[197] = { 181, 225 }
recipesKnown = { line = 197, names = { "Crimson Silk Pantaloons" } }; fire("TRADE_SKILL_SHOW")
for _, g in ipairs(R("tailoring", "Crimson Silk Pantaloons").reagents) do bags[g[1]] = g[2] * 50 end
-- the pantaloons are yellow from 180 and grey at 200; the step ends at 185. From 181: 20/19 + 20/18 + 20/17 + 20/16 =
-- 4.6, five crafts to expect for the four points
eq(G.CraftPlan("tailoring", 181, 225).n, 4, "the game can't be told to stop: the four points and no more")
C_TradeSkillUI.StopRecipeRepeat = function() stops = stops + 1 end
eq(G.CraftPlan("tailoring", 181, 225).n, 5, "it can: the five crafts to expect")
-- the game's own count of what can be made is believed
C_TradeSkillUI.GetCraftableCount = function() return 2 end
eq(G.CraftPlan("tailoring", 181, 225).n, 2, "the game says two can be made")
C_TradeSkillUI.GetCraftableCount = nil
-- the last craft of the run gave the point: nothing is left to stop, and nothing is said
C_TradeSkillUI.GetRemainingRecasts = function() return 0 end
eq(G.Craft("tailoring"), 5, "five started"); eq(crafted[1][2], 5, "five asked of the game")
skills[197] = { 185, 225 }; fire("SKILL_LINES_CHANGED")
eq(stops, 0, "none left: not stopped"); check(not said("crafting stopped"), "and not said")
-- the profession window shut: the crafting is over, and what the player crafts next is theirs
C_TradeSkillUI.GetRemainingRecasts = function() return 3 end
skills[197] = { 181, 225 }; fire("SKILL_LINES_CHANGED")
eq(G.Craft("tailoring"), 5, "started again"); fire("TRADE_SKILL_CLOSE")
skills[197] = { 185, 225 }; fire("SKILL_LINES_CHANGED"); eq(stops, 0, "the window shut before: nothing stopped")
-- an enchant wants an item to go on: left to the player, though its recipe is known and its dust is in the bags
skills[333] = { 5, 75 }; bags[247786] = 50; bags[6217] = 5
recipesKnown = { line = 333, names = { "Enchant Bracer - Inferior Stamina", "Runed Copper Rod" } }; fire("TRADE_SKILL_SHOW")
check(G.ids.enchanting["Enchant Bracer - Inferior Stamina"], "the enchant's number is read")
eq(G.CraftPlan("enchanting", 5, 75), nil, "no crafting of an enchant")
check(G.CraftPlan("enchanting", 1, 75), "the rod, a thing made, is crafted like any other")
''',

"the nearest of several, the one worth most, and nobody of the other side": START + r'''
local here = { 1, 0, 0 }
function UnitPosition() return here[2], here[3], 0, here[1] end
D.spots[90001] = { "Near", "N", 11, 0.1, 0.2, 1, 100, 0 }
D.spots[90002] = { "Far", "H", 12, 0.3, 0.4, 1, 500, 0 }
D.spots[90003] = { "Abroad", "N", 13, 0.5, 0.6, 0, 0, 0 }
D.spots[90004] = { "Abroad too", "A", 14, 0.7, 0.8, 0, 0, 0 }
local id, yards = G.Nearest({ 90002, 90001, 90003 }); eq(id, 90001, "the nearest, last in the list or not"); eq(yards, 100, "a hundred yards")
eq((G.Nearest({ 90001, 90002, 90003 })), 90001, "or first")
id, yards = G.Nearest({ 90001, 90002 }, { [90001] = 1, [90002] = 2 }); eq(id, 90002, "the one worth more, though further"); eq(yards, 500, "its yards")
eq((G.Nearest({ 90002, 90001 }, { [90001] = 2, [90002] = 2 })), 90001, "worth the same: the nearer")
here = { 5, 0, 0 }
id, yards = G.Nearest({ 90003, 90004 }, { [90003] = 1, [90004] = 3 }); eq(id, 90004, "none on this continent: the one worth most"); eq(yards, nil, "and no yards")
eq((G.Nearest({ 90004, 90003 }, { [90003] = 1, [90004] = 3 })), 90004, "whichever comes first")
here = { 1, 0, 0 }
-- a pattern's sellers: the character's side and both sides', never the other's
local gloves = R("tailoring", "Runecloth Gloves")
gloves.sold = { { "Ally", "X", "A", 100, 0, 90004 }, { "Hordie", "Y", "H", 100, 0, 90002 }, { "Anyone", "Z", "N", 100, 0, 90003 } }
eq(table.concat(G.SellerIds(gloves), ","), "90002,90003", "the Horde's seller and the one for both")
-- recipes' trainers away from the cap: those of the character's rank and above (Expert and Artisan), no beginner's
skills[197] = { 131, 225 }
local ids = G.TrainerIds("tailoring", 131, 225); table.sort(ids)
eq(table.concat(ids, ","), "2399,4576", "Daryl Stack and Josef Gregorian")
-- TomTom is given the spot's map and place
local tom = {}
TomTom = { AddWaypoint = function(self, map, x, y, opts) tom[#tom + 1] = { map, x, y }; return {} end }
eq(G.Mark(90001), "tomtom", "by TomTom"); eq(tom[1][1], 11, "its map"); eq(tom[1][2], 0.1, "its x"); eq(tom[1][3], 0.2, "its y")
TomTom = nil
-- a map the game takes no pin on: not marked, and not said to be
local marks = 0
UiMapPoint = { CreateFromCoordinates = function(map, x, y) return { map, x, y } end }
C_Map = { SetUserWaypoint = function() marks = marks + 1 end, CanSetUserWaypointOnMap = function(map) return map ~= 11 end }
eq(G.Mark(90001), nil, "no pin on that map"); eq(marks, 0, "none set")
check(not G.Go({ 90001 }, "trainer"), "nothing marked"); check(said("Near: at 10, 20.") and not said("marked on your map"), "the spot is said instead")
eq(G.Mark(90002), "map", "a pin where the game takes one"); eq(marks, 1, "set")
''',

"the window's choices and buttons do what they say": START + r'''
skills[197] = { 131, 225 }
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Small Silk Pack", "Bolt of Silk Cloth" } }
fire("TRADE_SKILL_SHOW"); run()
local w = ForeverArmouryProfWindow
local function pick(label) return find(w, function(c) return c.kind == "Button" and c.label and c.label.text == label end) end
-- how far the lists look: each choice sets its own
pick("next step"):Click(); eq(G.DB().reach, "step", "next step"); run()
pick("to 300"):Click(); eq(G.DB().reach, "all", "to 300"); run()
pick("to 225"):Click(); eq(G.DB().reach, "rank", "to the rank's cap"); run()
-- up to: the skill typed before is put back on; another choice puts it aside
G.SetGoal("tailoring", 200); run(); pick("to 225"):Click(); run(); eq(G.Goal("tailoring"), nil, "another choice: aside")
pick("up to"):Click(); eq(G.Goal("tailoring"), 200, "up to: the 200 again"); run()
G.SetGoal("tailoring", nil); run()
-- Send to Auctionator without Auctionator: the list as text to copy
find(w, function(c) return c.kind == "Button" and c.text == "Send to Auctionator" end):Click()
local copy = ForeverArmouryProfCopy
check(copy and copy:IsShown(), "a window to copy from")
local edit = find(copy, function(c) return c.kind == "EditBox" end)
check(edit and tostring(edit.text):find('^Forever Armoury: Tailoring%^"Silk Cloth";;;;;;;;;;;;;%d+'), "holding the list: " .. tostring(edit and edit.text))
-- with it: handed over, and said
local got
Auctionator = { API = { v1 = { ConvertToSearchString = function(_, term) return term.searchString end,
  CreateShoppingList = function(_, name, terms) got = { name, terms } end } } }
button(w, "Send to Auctionator"):Click()
check(got and got[2][1] == "Silk Cloth", "Auctionator has it"); check(said('Auctionator has the shopping list "Forever Armoury: Tailoring".'), "and it is said")
-- a shorter window leaves no line of the longer one behind: at 300 there is no step after and no rank
check(texts(w):find("\nThen\n", 1, true) and texts(w):find("Next rank", 1, true), "what follows and the next rank, at 131")
skills[197] = { 280, 300 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
check(not texts(w):find("\nThen\n", 1, true) and not texts(w):find("Next rank", 1, true), "neither at 280 of 300")
check(not texts(w):find("Small Silk Pack", 1, true), "nor the step that was")
''',

"the game's other ways of saying the same": START + r'''
skills[197] = { 131, 225 }
local pack, cloak = R("tailoring", "Small Silk Pack"), R("tailoring", "Azure Silk Cloak")
-- a recipe the profession window lists without the character having it is not known
recipesKnown = { line = 197, names = { "Small Silk Pack", "Azure Silk Cloak" }, unlearned = { ["Azure Silk Cloak"] = true } }; fire("TRADE_SKILL_SHOW")
eq(G.Knows("tailoring", pack), true, "the pack is known"); eq(G.Knows("tailoring", cloak), false, "the cloak is listed, not learned")
-- somebody else's window, linked in chat, is not read as the character's
C_TradeSkillUI.IsTradeSkillLinked = function() return true end
recipesKnown = { line = 197, names = { "Azure Silk Cloak" } }; fire("TRADE_SKILL_SHOW")
eq(G.Knows("tailoring", cloak), false, "a linked window's recipes are not the character's"); eq(G.Knows("tailoring", pack), true, "whose own stay")
C_TradeSkillUI.IsTradeSkillLinked = nil
-- the window open on a line under the profession's: read for the profession
recipesKnown = { line = 197, sub = 2540, names = { "Azure Silk Cloak" } }; fire("TRADE_SKILL_SHOW")
eq(G.Knows("tailoring", cloak), true, "read by the profession above the line")
-- the vendor's wares from the game's newer table
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show()
bags[2321] = 6
wares = { { 2321 }, { 2604 }, { 4291 }, { 8343 }, { 6260 } }
local rows = { { price = 100, stackCount = 1, numAvailable = -1, isPurchasable = true }, { price = 250, stackCount = 5, numAvailable = -1, isPurchasable = true },
  { price = 500, stackCount = 1, numAvailable = 2, isPurchasable = true }, { price = 2000, stackCount = 1, numAvailable = -1, isPurchasable = true, hasExtendedCost = true },
  { price = 50, stackCount = 1, numAvailable = -1, isPurchasable = false } }
C_MerchantFrame = { GetItemInfo = function(i) return rows[i] end }
local ware = G.Wares()
eq(ware[2604].per, 5, "the bundle"); eq(ware[2604].price, 250, "its price"); eq(ware[4291].stock, 2, "what is left"); eq(ware[2321].stock, -1, "no limit")
eq(ware[8343], nil, "not what costs more than money"); eq(ware[6260], nil, "nor what the character can't buy")
local v = G.Vendor()
eq(#v.lines, 3, "three lines"); eq(v.lines[1].buy, 63, "thread"); eq(v.lines[2].buy, 105, "dye in fives"); eq(v.lines[3].buy, 2, "the two left"); eq(v.cost, 12550, "the cost")
MerchantFrame:Hide(); C_MerchantFrame = nil
-- the skill from the game's older list of professions
C_TradeSkillUI.GetProfessionInfoBySkillLineID = nil
function GetProfessions() return 1, 2 end
function GetProfessionInfo(i) if i == 1 then return "Tailoring", nil, 131, 225, 0, 0, 197 end return "Herbalism", nil, 10, 75, 0, 0, 182 end
local skill, cap = G.Skill("tailoring"); eq(skill, 131, "the skill"); eq(cap, 225, "the cap")
skill, cap = G.Skill("herbalism"); eq(skill, 10, "each its own"); eq(cap, 75, "and its cap"); eq(G.Skill("alchemy"), nil, "none for a profession not had")
-- where the character stands, from the map
D.spots[90001] = { "Near", "N", 11, 0.1, 0.2, 1, 100, 0 }
C_Map = { GetBestMapForUnit = function() return 7 end, GetPlayerMapPosition = function() return {} end,
  GetWorldPosFromMapPos = function() return 1, { GetXY = function() return 100, 40 end } end }
local c, x, y = G.Here(); eq(c, 1, "the continent"); eq(x, 100, "x"); eq(y, 40, "y")
local id, yards = G.Nearest({ 90001 }); eq(yards, 40, "forty yards from the spot")
''',

"the part off: nothing made, heard or said": r'''
ForeverArmouryDB = { parts = {} }
fire("ADDON_LOADED", "ForeverArmoury")
fire("PLAYER_LOGIN")
FA, G = ForeverArmoury, ForeverArmoury.ProfGuide
check(not FA.PartOn("prof"), "off until it is turned on")
check(not events.MERCHANT_SHOW and not events.TRAINER_SHOW and not events.SKILL_LINES_CHANGED, "it hears nothing")
skills[197] = { 131, 225 }
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show(); wares = { { 2321, 100 } }
FA.RefreshAll(); run()
check(not ForeverArmouryProfVendor, "no window")
SlashCmdList.FOREVERARMOURY("prof"); check(said("The Profession Guide is off"), "/fa prof says it is off")
check(not ForeverArmouryProfessions, "and opens nothing")
GetLocale = function() return "deDE" end
SlashCmdList.FOREVERARMOURY("prof on"); run()
check(events.MERCHANT_SHOW, "on: it hears the game"); check(ForeverArmouryProfVendor and ForeverArmouryProfVendor:IsShown(), "and stands by the vendor")
check(said("knows recipes by their English names"), "a client in another language is told what won't work")
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:Show()
recipesKnown = { line = 197, names = { "Small Silk Pack" } }; fire("TRADE_SKILL_SHOW"); run()
SlashCmdList.FOREVERARMOURY("prof")
check(ForeverArmouryProfWindow:IsShown() and ForeverArmouryProfessions:IsShown(), "and by the profession window, and Professions opens")
SlashCmdList.FOREVERARMOURY("prof off"); run()
check(not events.MERCHANT_SHOW, "off again: nothing heard"); check(not ForeverArmouryProfVendor:IsShown(), "and its window is away")
check(not ForeverArmouryProfWindow:IsShown(), "the profession's too"); check(not ForeverArmouryProfessions:IsShown(), "and Professions")
''',
}


def fresh():
    lua = runtime()
    lua.execute(GAME)
    fa = lua.eval("{ Talents = { Loaded = function() end, Forget = function() end, Committed = function() end, CommitFailed = function() end }, "
                  "Legacy = { Loaded = function() end, Committed = function() end, CommitFailed = function() end, Repair = function() return 0, 0 end } }")
    for name in ("ForeverArmoury.lua", os.path.join("Data", "ProfGuide.lua"), "ProfGuide.lua", "ProfGuideUI.lua", "Minimap.lua"):
        lua.eval("function(code, name, fa) return assert(loadstring(code, name))('ForeverArmoury', fa) end")(read(name), name, fa)
    return lua


class ProfGuidePart(unittest.TestCase):
    pass


def _case(code):
    def test(self):
        lua = fresh()
        lua.execute(code)
        lua.execute('if #undrawn > 0 then error("FAILED: a window could not be drawn: " .. table.concat(undrawn, " | "), 0) end')
    return test


for _name, _code in SCENARIOS.items():
    setattr(ProfGuidePart, "test_" + "".join(c if c.isalnum() else "_" for c in _name), _case(_code))


class ProfGuideRoutes(unittest.TestCase):
    """The route files the data was built from: one a profession, each with its guide and no text of the guide's."""

    def test_a_route_a_profession(self):
        folder = os.path.join(ROOT, "tools", "profguide")
        names = sorted(f for f in os.listdir(folder) if f.endswith(".json"))
        self.assertEqual(len(names), 12)
        for name in names:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                route = json.load(f)
            self.assertEqual(route["prof"] + ".json", name)
            self.assertTrue(route["source"].startswith("https://www.wow-professions.com/forever/"))
            for st in route["steps"]:
                for key in st:
                    self.assertIn(key, ("from", "to", "recipe", "alts", "side", "guideCount", "what", "where"), name)
                for word in st.get("what", []):
                    self.assertLess(len(word), 40, "%s: a name, not a sentence: %s" % (name, word))


if __name__ == "__main__":
    unittest.main(verbosity=1)
