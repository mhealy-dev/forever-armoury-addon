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
bags = {}          -- item id -> count, bags and bank
money = 1000000
faction = "Horde"
services = {}      -- the trainer's: { name, kind, cost, line }
wares = {}         -- the vendor's: { id, price, per, stock }
bought, learned = {}, {}
recipesKnown = nil -- { line = n, names = { ... } }: the profession window that is open
function allSaid() return table.concat(printed, "\n") end
function said(text) for _, l in ipairs(printed) do if l:find(text, 1, true) then return true end end return false end

local function obj(name)
  local o = { scripts = {}, shown = true, name = name, heard = {}, made = {} }
  local own = {
    SetScript = function(self, n, f) self.scripts[n] = f end,
    GetScript = function(self, n) return self.scripts[n] end,
    HookScript = function(self, n, f) local old = self.scripts[n]; self.scripts[n] = function(...) if old then old(...) end; f(...) end end,
    Show = function(self) self.shown = true end,
    Hide = function(self) self.shown = false end,
    SetShown = function(self, on) self.shown = on and true or false end,
    IsShown = function(self) return self.shown end,
    SetText = function(self, t) self.text = t end,
    GetText = function(self) return self.text end,
    SetHeight = function(self, h) self.h = h end,
    GetHeight = function(self) return self.h end,
    SetWidth = function(self, w) self.w = w end,
    GetWidth = function(self) return self.w or 300 end,
    Enable = function(self) self.off = false end,
    Disable = function(self) self.off = true end,
    IsEnabled = function(self) return not self.off end,
    RegisterEvent = function(self, e) self.heard[e] = true; events[e] = self end,
    UnregisterEvent = function(self, e) self.heard[e] = nil; if events[e] == self then events[e] = nil end end,
    CreateFontString = function(self) local s = obj(); self.made[#self.made + 1] = s; return s end,
    CreateTexture = function(self) local t = obj(); self.made[#self.made + 1] = t; return t end,
    Click = function(self) if self.scripts.OnClick and not self.off then self.scripts.OnClick(self) end end,
  }
  -- a method the stub hasn't got does nothing; a field it hasn't got is nil
  local verbs = { "Set", "Get", "Clear", "Register", "Unregister", "Enable", "Is", "Start", "Stop", "Highlight" }
  return setmetatable(o, { __index = function(_, k)
    if own[k] then return own[k] end
    for _, v in ipairs(verbs) do if type(k) == "string" and k:sub(1, #v) == v then return function() return nil end end end
    return nil
  end })
end
function CreateFrame(kind, name, parent, template)
  local f = obj(name)
  f.kind, f.parent, f.template = kind, parent, template
  if template == "BasicFrameTemplateWithInset" then f.TitleText = obj(); f.CloseButton = obj() end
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
function button(f, label)
  for _, c in ipairs(f.made) do if c.shown and c.kind == "Button" and c.text == label then return c end end
end
UIParent = obj("UIParent")
UISpecialFrames = {}
tinsert = table.insert
DEFAULT_CHAT_FRAME = { AddMessage = function(_, t) printed[#printed + 1] = t end }
SlashCmdList = {}
C_AddOns = { GetAddOnMetadata = function() return "@project-version@" end }
C_Timer = { After = function(_, f) timers[#timers + 1] = f end }
function run() local t = timers; timers = {}; for _, f in ipairs(t) do f() end end
function GetTime() return now end
function wait(s) now = now + s end
function GetMoney() return money end
function UnitFactionGroup() return faction end
function UnitClass() return "Mage", "MAGE" end
function hooksecurefunc() end
function GetPhysicalScreenSize() return 1920, 1080 end
C_Item = { GetItemCount = function(id) return bags[id] or 0 end, GetItemNameByID = function() return nil end }
C_TradeSkillUI = {
  GetProfessionInfoBySkillLineID = function(line)
    local s = skills[line]
    return { skillLevel = s and s[1] or 0, maxSkillLevel = s and s[2] or 0 }
  end,
  GetBaseProfessionInfo = function() return { professionID = recipesKnown and recipesKnown.line } end,
  GetAllRecipeIDs = function() local ids = {}; for i in ipairs(recipesKnown and recipesKnown.names or {}) do ids[i] = i end; return ids end,
  GetRecipeInfo = function(i) return { name = recipesKnown.names[i], learned = true } end,
}
function GetNumTrainerServices() return #services end
function GetTrainerServiceInfo(i) local s = services[i]; return s[1], s[2] end
function GetTrainerServiceCost(i) return services[i][3] end
function GetTrainerServiceSkillLine(i) return services[i][4] end
function IsTradeskillTrainer() return true end
function BuyTrainerService(i) learned[#learned + 1] = services[i][1]; money = money - services[i][3] end
function GetMerchantNumItems() return #wares end
function GetMerchantItemID(i) return wares[i] and wares[i][1] end
function GetMerchantItemInfo(i) local w = wares[i]; return "x", 1, w[2], w[3] or 1, w[4] or -1, true end
function GetMerchantItemMaxStack(i) return 20 end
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
-- what a step makes is there for the steps after it
bags = {}
local all = G.Needs("tailoring", 1, 300)
check(need(all, "Linen Cloth").short > 0 and need(all, "Runecloth").short > 0, "the whole route's cloth")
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
-- somebody else's trainer: a profession the character hasn't
skills = {}; fire("TRAINER_UPDATE"); run(); check(not w:IsShown(), "no window for a profession you haven't")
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
check(said:find("an alternative", 1, true) and not button(w, "Buy the pattern"), "an alternative's pattern is named, not bought for you")
local wanted = line("Fine Thread").buy
button(w, "Buy what's missing"):Click()
eq(boughtOf(2321), wanted, "the thread bought"); eq(boughtOf(159), 0, "nothing the route doesn't use"); eq(boughtOf(7089), 0, "nor the alternative's pattern")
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
button(w, "Buy the pattern"):Click(); eq(boughtOf(14481), 1, "the pattern bought")
bags[14481] = 1; eq(#G.Vendor().patterns, 0, "held: not offered again")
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
local said = texts(w)
check(said:find("Small Silk Pack \195\151 ", 1, true), "what to craft and how many")
check(said:find("Then", 1, true) and said:find("Still to get", 1, true) and said:find("Silk Cloth", 1, true), "what follows and what is missing")
check(said:find("vendor", 1, true), "a vendor's supply is marked")
check(said:find("Artisan", 1, true) and said:find("at 200", 1, true), "the next rank")
eq(G.Knows("tailoring", R("tailoring", "Small Silk Pack")), true, "the window's recipes are read")
eq(G.Knows("tailoring", R("tailoring", "Azure Silk Cloak")), false, "and what isn't among them")
-- the X puts it away until the window is opened again
w.CloseButton:Click(); check(not w:IsShown(), "put away"); fire("BAG_UPDATE_DELAYED"); run(); check(not w:IsShown(), "and it stays away")
ProfessionsFrame.scripts.OnHide(ProfessionsFrame); fire("TRADE_SKILL_SHOW"); run(); check(w:IsShown(), "back when the window is opened again")
-- near the cap the rank is asked for
skills[197] = { 220, 225 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
check(texts(w):find("your skill stops at 225", 1, true), "the skill is about to stop")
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

"Professions, the window of its own, and the words in chat": START + r'''
skills[197] = { 131, 225 }; skills[182] = { 141, 150 }; skills[185] = { 98, 150 }
SlashCmdList.FOREVERARMOURY("prof")
local w = ForeverArmouryProfessions
check(w and w:IsShown(), "/fa prof opens it")
local said = texts(w)
check(said:find("Tailoring", 1, true) and said:find("Herbalism", 1, true) and said:find("Cooking", 1, true), "a head a profession")
check(said:find("Learn Expert now: your skill stops at 150", 1, true), "herbalism is about to stop")
check(said:find("wow-professions.com", 1, true), "the guides are credited")
SlashCmdList.FOREVERARMOURY("prof"); check(not w:IsShown(), "and puts it away")
-- the skill rises: the rank, once
fire("SKILL_LINES_CHANGED"); printed = {}
skills[182] = { 142, 150 }; fire("SKILL_LINES_CHANGED")
check(said and allSaid():find("Herbalism stops at 150. Learn Expert", 1, true), "the rank is said")
local n = #printed
skills[182] = { 143, 150 }; fire("SKILL_LINES_CHANGED"); eq(#printed, n, "once a session")
-- a step ends: the next recipe and how it is come by
local st = G.StepAt("tailoring", 131)
skills[197] = { st.to, 225 }; fire("SKILL_LINES_CHANGED")
check(allSaid():find("Tailoring " .. st.to .. ": next on your route", 1, true), "the next step is said")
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
local function craftButton() for _, c in ipairs(w.made) do if c.shown and c.kind == "Button" and type(c.text) == "string" and c.text:find("^Craft ") then return c end end end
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
eq(craftButton().text, "Craft " .. math.min(50, G.Crafts(pack, 131, 134)), "the crafts to expect")
craftButton():Click()
skills[197] = { 133, 225 }; fire("SKILL_LINES_CHANGED"); eq(stops, 0, "not yet")
skills[197] = { 134, 225 }; fire("SKILL_LINES_CHANGED"); eq(stops, 1, "stopped at the skill set")
check(allSaid():find("Tailoring 134: crafting stopped, the skill you set.", 1, true), "and said why")
skills[197] = { 135, 225 }; fire("SKILL_LINES_CHANGED"); eq(stops, 1, "once")
-- the rank's cap ends it too
G.SetGoal("tailoring", nil); skills[197] = { 137, 138 }; fire("SKILL_LINES_CHANGED"); run()
craftButton():Click(); skills[197] = { 138, 138 }; fire("SKILL_LINES_CHANGED"); eq(stops, 2, "stopped at the cap")
check(allSaid():find("your rank's cap", 1, true), "said so"); run(); check(not craftButton(), "no button at the cap")
-- an enchant wants an item to go on: left to the player
eq(G.CraftPlan("enchanting", 5, 75), nil, "no button for an enchant")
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
local most = 0; for _, n in pairs(count) do most = math.max(most, n) end
local pick = G.Nearest(shops, count); eq(count[pick], most, "the one with the most of it")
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
skills[197] = { 236, 300 }; fire("TRADE_SKILL_LIST_UPDATE"); run()
check(button(w, "Way to the seller"), "the seller's, a pattern being wanted"); check(not button(w, "Way to the trainer"), "no trainer's away from the cap")
-- by command
SlashCmdList.FOREVERARMOURY("prof vendor tailoring"); eq(#marks, 5, "/fa prof vendor tailoring")
SlashCmdList.FOREVERARMOURY("prof trainer"); eq(#marks, 6, "/fa prof trainer, the one profession")
SlashCmdList.FOREVERARMOURY("prof trainer alchemy"); eq(#marks, 6, "not a profession of the character's")
-- neither TomTom nor a pin: the spot is said
C_Map.SetUserWaypoint = nil
check(not G.GoSeller(gloves), "nothing to mark with"); check(allSaid():find(": at %d", 1) , "the spot said")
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
setmetatable(bags, { __index = function() return 100000 end })
eq((G.SendList("tailoring", 131, 200)), "none", "everything held: nothing to send")
''',

"an Alliance character gets its own trainers and sellers": START + r'''
faction = "Alliance"
skills[197] = { 131, 225 }
check(G.NextRank("tailoring", 131, 225).where:find("Timothy Worthington", 1, true), "the Alliance's Artisan trainer")
check(not G.Source(R("tailoring", "Azure Silk Cloak")):find("Jun'ha", 1, true), "not the Horde's seller")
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
SlashCmdList.FOREVERARMOURY("prof on"); run()
check(events.MERCHANT_SHOW, "on: it hears the game"); check(ForeverArmouryProfVendor and ForeverArmouryProfVendor:IsShown(), "and stands by the vendor")
SlashCmdList.FOREVERARMOURY("prof off"); run()
check(not events.MERCHANT_SHOW, "off again: nothing heard"); check(not ForeverArmouryProfVendor:IsShown(), "and its window is away")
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
        fresh().execute(code)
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
