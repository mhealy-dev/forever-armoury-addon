"""Checks the Profession Cooldowns part (Cooldowns.lua, CooldownsUI.lua, Data/Cooldowns.lua) with the addon's spine and the minimap
icon, in the Fishing part's game (test/fishing_harness.lua) with cooldowns added to it: a recipe's cooldown written down
as the moment it ends and read back on another character and after the game's clock starts again, the transmutes as
one line, items, what is known and never used, the part's switch, the window's lines and the minimap icon's tooltip.
Each scenario gets a fresh Lua runtime. `python test/run.py` runs these too; `python test/cooldowns.py` runs them alone
(needs `pip install lupa`)."""
import io
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def runtime():
    for name in ("lua51", "luajit21", "luajit20"):      # the game's Lua is 5.1: its limits are the ones to meet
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


# What the Fishing part's game lacks: who is playing, and cooldowns. spellCD[id] and itemCD[id] = { start, length } on the
# game's clock; learned[id] = true for a recipe the profession window shows as learned; known[id] for IsPlayerSpell.
GAME = r'''
WHO, REALM, CLASS = "Alda", "Doomhowl", "MAGE"
function UnitName() return WHO end
function GetRealmName() return REALM end
function UnitClass() return CLASS, CLASS end
function GetServerTime() return time() end
RAID_CLASS_COLORS = { MAGE = { r = 0.25, g = 0.78, b = 0.92 }, PRIEST = { r = 1, g = 1, b = 1 } }
UISpecialFrames = {}
Minimap = CreateFrame("Frame", "Minimap")
tinsert = table.insert
spellCD, itemCD, learned, known = {}, {}, {}, {}
SPELL_NAMES = { [17187] = "Transmute: Arcanite", [17559] = "Transmute: Air to Fire", [17560] = "Transmute: Fire to Earth", [18560] = "Mooncloth" }
C_Spell.GetSpellName = function(id) return SPELL_NAMES[id] end
C_Spell.GetSpellCooldown = function(id) local c = spellCD[id]; return { startTime = c and c[1] or 0, duration = c and c[2] or 0, isEnabled = true } end
C_Spell.GetSpellTexture = function(id) return "spellicon" .. id end
C_Item.GetItemCooldown = function(id) local c = itemCD[id]; if c then return c[1], c[2], 1 end return 0, 0, 1 end
C_Item.GetItemIconByID = function(id) return "itemicon" .. id end
function IsPlayerSpell(id) return known[id] == true end
C_TradeSkillUI.GetRecipeInfo = function(id) if learned[id] ~= nil then return { learned = learned[id] } end end
items[15846] = { "Salt Shaker", "", 7, 0, {} }
items[7777] = { "Odd Trinket", "INVTYPE_TRINKET", 4, 0, {} }
function fa(msg) SlashCmdList.FOREVERARMOURY(msg) end
function check(ok, what) if not ok then error("FAILED: " .. tostring(what) .. "\n--- said:\n" .. allSaid(), 2) end end
function use(id, length) spellCD[id] = { GetTime(), length } end
function login()
  fire("ADDON_LOADED", "ForeverArmoury"); fire("PLAYER_LOGIN"); advance(2)
  C = ForeverArmoury.Cooldowns
end
-- another character of the account logs in: the saved variables stay, the game's cooldowns are its own
function relog(who, class)
  WHO, CLASS = who, class or CLASS
  spellCD, itemCD, learned, known = {}, {}, {}, {}
  inv = {}; bags = { [0] = {}, {}, {}, {}, {} }
  C.Scan()
end
function row(name, char)
  for _, r in ipairs(C.Rows()) do if r.name == name and (not char or r.char == char) then return r end end
end
function rowNames() local t = {}; for i, r in ipairs(C.Rows()) do t[i] = r.name .. "/" .. C.ShortName(r.char) .. "/" .. (r.left == 0 and "Ready" or C.Span(r.left)) end return table.concat(t, " | ") end
WIN = function() return ForeverArmouryCooldowns end
'''

SCENARIOS = {
"a transmute is written down as the moment it ends, and counts down": r'''
login()
check(#C.Rows() == 0, "nothing before anything is seen: " .. rowNames())
use(17559, 82800); fire("SPELL_UPDATE_COOLDOWN"); advance(2)
local r = row("Transmute: Air to Fire")
check(r and r.char == "Alda-Doomhowl" and r.class == "MAGE", "the row is the character's")
check(r.left > 82790 and r.left <= 82800, "23 hours left: " .. tostring(r.left))
check(r.ready > time() + 82790, "kept by the server's clock")
check(C.Span(r.left) == "22h 59m", C.Span(r.left))
advance(3600, 60)
check(C.Span(row("Transmute: Air to Fire").left) == "21h 59m", "an hour on: " .. rowNames())
''',

"the transmutes are one line; Mooncloth is its own": r'''
login()
for _, id in ipairs({ 17187, 17559, 17560 }) do use(id, 169200) end
use(18560, 342000); fire("SPELL_UPDATE_COOLDOWN"); advance(2)
local rows = C.Rows()
check(#rows == 2, "two lines: " .. rowNames())
check(rows[1].name == "Transmute: Arcanite" and rows[1].n == 3 and rows[1].id == 17187, "the transmutes share one, named by the only one that long: " .. rowNames())
check(rows[2].name == "Mooncloth" and C.Span(rows[2].left) == "3d 22h", rowNames())
''',

"another character sees it, and it is Ready once its time is up": r'''
login()
use(18560, 342000); fire("SPELL_UPDATE_COOLDOWN"); advance(2)
relog("Bram", "PRIEST")
use(17559, 82800); C.Scan()
check(rowNames() == "Transmute: Air to Fire/Bram/23h | Mooncloth/Alda/3d 22h", rowNames())
check(#C.Rows() == 2 and C.Rows()[1].char == "Bram-Doomhowl", "the sooner first: " .. rowNames())
advance(82800, 600)
check(rowNames():find("Transmute: Air to Fire/Bram/Ready", 1, true) == 1, "ready ones lead: " .. rowNames())
local ready, all, coming = C.Summary()
check(ready == 1 and all == 2 and coming.name == "Mooncloth", "the summary")
''',

"the game's clock starting again, or the game saying nothing, takes nothing away": r'''
login()
use(18560, 342000); fire("SPELL_UPDATE_COOLDOWN"); advance(2)
local was = row("Mooncloth").ready
spellCD = {}; fire("PLAYER_ENTERING_WORLD"); advance(3)
check(row("Mooncloth").ready == was, "nothing said, nothing moved")
-- the cooldown began before the game's clock did: its start is told wrapped round 2^32 ms
spellCD[18560] = { GetTime() - 5000 + 4294967.296, 342000 }; C.Scan()
local r = row("Mooncloth")
check(math.abs(r.left - (342000 - 5000)) < 3, "a wrapped start is read: " .. tostring(r.left))
''',

"a recipe known and never used is Ready": r'''
login()
known[18560] = true; learned[17559] = true; learned[17560] = true; learned[17187] = false
fire("TRADE_SKILL_SHOW"); advance(2)
check(rowNames() == "Mooncloth/Alda/Ready | Transmute/Alda/Ready", rowNames())
check(row("Transmute").n == 2, "only the learned ones")
use(17559, 82800); use(17560, 82800); C.Scan()
check(rowNames() == "Mooncloth/Alda/Ready | Transmute/Alda/23h", rowNames())
''',

"items: a Salt Shaker carried, and any item with three hours or more": r'''
login()
bags[0][1], bags[0][2], inv[13] = 15846, 6532, 7777
fire("BAG_UPDATE_COOLDOWN"); advance(2)
check(rowNames() == "Salt Shaker/Alda/Ready", "a listed item is there once carried: " .. rowNames())
itemCD[15846] = { GetTime(), 255600 }; itemCD[7777] = { GetTime(), 120 }; itemCD[6532] = { GetTime(), 4 * 3600 }
C.Scan()
check(rowNames() == "Bright Baubles/Alda/4h | Salt Shaker/Alda/2d 23h", "two minutes is not long: " .. rowNames())
check(row("Salt Shaker").kind == "item" and row("Salt Shaker").id == 15846, "an item's row")
-- another item's short cooldown, shared, doesn't shorten it
itemCD[15846] = { GetTime(), 30 }; C.Scan()
check(C.Span(row("Salt Shaker").left) == "2d 23h", "a shared 30 seconds changes nothing")
''',

"off: nothing is heard or written, and no window; on again it reads": r'''
ForeverArmouryDB = { parts = { cooldowns = false } }
login()
check(not hears("SPELL_UPDATE_COOLDOWN"), "no event heard")
use(18560, 342000); fire("SPELL_UPDATE_COOLDOWN"); advance(2)
check(ForeverArmouryDB.cooldowns == nil or next(ForeverArmouryDB.cooldowns.chars) == nil, "nothing written")
fa("cooldowns"); check(WIN() == nil and lastSaid():find("Profession Cooldowns is off", 1, true), "no window: " .. lastSaid())
fa("cooldowns on"); advance(2)
check(hears("SPELL_UPDATE_COOLDOWN") and row("Mooncloth"), "on: heard and read")
fa("cooldowns"); check(WIN():IsShown(), "the window")
fa("cooldowns off"); check(not WIN():IsShown() and not hears("SPELL_UPDATE_COOLDOWN"), "off puts it away")
''',

"a fight: nothing is read until it is over": r'''
login()
combat = true; use(18560, 342000); fire("SPELL_UPDATE_COOLDOWN"); advance(2)
check(#C.Rows() == 0, "not in a fight")
combat = false; fire("PLAYER_REGEN_ENABLED"); advance(2)
check(row("Mooncloth"), "after it")
''',

"the window: a line each, Ready in green first, hidden by a right-click": r'''
login()
use(18560, 342000); known[17559] = true; C.Scan()
relog("Bram", "PRIEST"); use(17559, 600); C.Scan()
fa("cooldowns")
local w = WIN()
check(w:IsShown(), "open")
check(w.rows[1].name.text == "Transmute: Air to Fire" and w.rows[1].who.text == "Alda" and w.rows[1].time.text == "Ready", "first line: " .. tostring(w.rows[1].name.text))
check(w.rows[2].who.text == "Bram" and w.rows[2].time.text == "10m", "second: " .. tostring(w.rows[2].time.text))
check(w.rows[3].name.text == "Mooncloth" and w.rows[3].time.text == "3d 23h", "third: " .. tostring(w.rows[3].time.text))
check(w.count.text == "1 ready", "the count: " .. tostring(w.count.text))
check(w.rows[1].icon.texture == "spellicon17559", "its icon")
advance(601, 1)
check(w.rows[2].time.text == "Ready" and w.count.text == "2 ready", "it counts down while up: " .. tostring(w.rows[2].time.text))
w.rows[1].scripts.OnEnter(w.rows[1]); check(tipText():find("Right-click to hide it for Alda", 1, true) and tipText():find("Alda", 1, true), "the line's tooltip: " .. tipText())
w.rows[1].scripts.OnClick(w.rows[1], "RightButton")
check(not row("Transmute: Air to Fire", "Alda-Doomhowl") and #C.Rows() == 2, "hidden: " .. rowNames())
check(w.foot.text:find("1 not shown: Choose", 1, true), "and said: " .. tostring(w.foot.text))
relog("Alda", "MAGE"); known[17559] = true; C.Scan()
check(#C.Rows() == 2, "it stays hidden when its character is read again")
fa("cooldowns showall"); check(#C.Rows() == 3, "shown again")
fa("cooldowns forget bram"); check(#C.Rows() == 2 and not ForeverArmouryDB.cooldowns.chars["Bram-Doomhowl"], "a character taken out: " .. lastSaid())
fa("cooldowns list"); check(allSaid():find("Mooncloth, Alda: 3d 2", 1, true), "the list in chat")
fa("cooldowns"); check(not w:IsShown(), "and away again")
''',

"the shared line is named by the transmute that was cast": r'''
login()
for _, id in ipairs({ 17559, 17560, 17187 }) do learned[id] = true end
fire("TRADE_SKILL_SHOW"); advance(2)
check(rowNames() == "Transmute/Alda/Ready", "nothing cast yet: " .. rowNames())
fire("UNIT_SPELLCAST_SUCCEEDED", "party1", "x", 17560); advance(2)
check(rowNames() == "Transmute/Alda/Ready", "somebody else's cast is not hers: " .. rowNames())
for _, id in ipairs({ 17559, 17560, 17187 }) do use(id, 82800) end
fire("UNIT_SPELLCAST_SUCCEEDED", "player", "x", 17560); advance(2)
local r = row("Transmute: Fire to Earth")
check(r and r.n == 3 and r.id == 17560 and C.Span(r.left) == "22h 59m", "named by the cast: " .. rowNames())
advance(82800, 600)
check(rowNames() == "Transmute: Fire to Earth/Alda/Ready", "and still once it is ready: " .. rowNames())
-- a cooldown of another length than the one heard last: the cast was missed, the length says which
for _, id in ipairs({ 17559, 17560, 17187 }) do use(id, 169200) end
C.Scan()
check(row("Transmute: Arcanite"), "the length tells it: " .. rowNames())
ForeverArmouryDB.cooldowns.chars["Alda-Doomhowl"].used = "x"; C.Init()
check(row("Transmute: Arcanite"), "a bad note of it is dropped")
''',

"Choose: a cooldown switched off for every character, and on again": r'''
login()
for _, id in ipairs({ 17559, 17560 }) do learned[id] = true end
use(18560, 342000); fire("TRADE_SKILL_SHOW"); advance(2)
relog("Bram", "PRIEST"); known[18560] = true; bags[0][1] = 15846; C.Scan()
check(#C.Rows() == 4, rowNames())
fa("cooldowns")
local w = WIN()
w.choose.scripts.OnClick(w.choose)
check(w.title.text == "Cooldowns to show" and w.choose.label.text == "Done", "the list of them: " .. tostring(w.title.text))
check(w.rows[1].name.text == "Mooncloth" and w.rows[1].time.text == "Shown", "by name: " .. tostring(w.rows[1].name.text))
check(w.rows[2].name.text == "Salt Shaker" and w.rows[3].name.text == "Transmute" and w.rows[3].who.text == "shared" and not w.rows[4]:IsShown(), "one line a kind")
w.rows[1].scripts.OnEnter(w.rows[1]); check(tipText():find("2 characters have it", 1, true) and tipText():find("Click to switch it off", 1, true), tipText())
w.rows[1].scripts.OnClick(w.rows[1], "LeftButton")
check(w.rows[1].time.text == "Off" and ForeverArmouryDB.cooldowns.skip.s18560, "off: " .. tostring(w.rows[1].time.text))
w.rows[3].scripts.OnClick(w.rows[3], "LeftButton")
w.choose.scripts.OnClick(w.choose)
check(w.title.text == "Profession Cooldowns" and rowNames() == "Salt Shaker/Bram/Ready", "gone for both characters: " .. rowNames())
check(w.foot.text:find("2 not shown: Choose", 1, true) and w.count.text == "1 ready", tostring(w.foot.text))
-- still written down while off
use(18560, 342000); C.Scan()
check(ForeverArmouryDB.cooldowns.chars["Bram-Doomhowl"].cds.s18560.ready > time(), "kept while off")
local M = ForeverArmoury.Minimap
M.button.scripts.OnEnter(M.button); check(not tipText():find("Mooncloth", 1, true), "not in the icon's tooltip either: " .. tipText())
-- a line hidden by a right-click has its own line in the list
w.rows[1].scripts.OnClick(w.rows[1], "RightButton")
check(#C.Rows() == 0, "hidden")
w.choose.scripts.OnClick(w.choose)
check(w.rows[4].name.text == "1 line hidden by a right-click" and w.rows[4].time.text == "Show", tostring(w.rows[4] and w.rows[4].name.text))
w.rows[1].scripts.OnClick(w.rows[1], "LeftButton")
check(w.rows[1].time.text == "Shown" and ForeverArmouryDB.cooldowns.skip.s18560 == nil, "on again")
w.rows[4].scripts.OnClick(w.rows[4], "LeftButton")
check(not w.rows[4]:IsShown(), "the hidden line is back and its line gone")
w.choose.scripts.OnClick(w.choose)
check(#C.Rows() == 3, "Mooncloth twice and the shaker: " .. rowNames())
fa("cooldowns showall"); check(#C.Rows() == 4 and ForeverArmouryDB.cooldowns.skip == nil, "showall brings the rest: " .. rowNames())
ForeverArmouryDB.cooldowns.skip = 4; C.Init(); check(#C.Rows() == 4, "a bad list of them is dropped")
''',

"a hidden shared line stays hidden when another recipe of it is learned, and counts as one": r'''
login()
learned[17559] = true; learned[17560] = true
fire("TRADE_SKILL_SHOW"); advance(2)
fa("cooldowns")
local w = WIN()
check(w.rows[1].name.text == "Transmute", "the shared line")
w.rows[1].scripts.OnEnter(w.rows[1]); check(tipText():find("One cooldown for every transmute", 1, true), tipText())
w.rows[1].scripts.OnClick(w.rows[1], "RightButton")
check(#C.Rows() == 0 and w.foot.text:find("1 not shown", 1, true), "one line hidden, not two: " .. tostring(w.foot.text))
learned[17561] = true; fire("TRADE_SKILL_LIST_UPDATE"); advance(2)
check(#C.Rows() == 0, "the new recipe is hidden with its group: " .. rowNames())
for _, id in ipairs({ 17559, 17560, 17561 }) do use(id, 82800) end
C.Scan()
check(#C.Rows() == 0 and C.Hidden() == 1, "and cooling: " .. rowNames())
-- hidden and switched off as well is not counted twice
C.SetKind("gAlchemy:Transmute", false)
check(C.Hidden() == 0 and C.Skipped() == 1 and w.foot.text:find("1 not shown", 1, true), tostring(w.foot.text))
''',

"a cooldown read from the profession window alone is not named by a guess": r'''
login()
local rest = {}
C_TradeSkillUI.GetRecipeCooldown = function(id) return rest[id] end
learned[17187] = true; learned[17560] = true
fire("TRADE_SKILL_SHOW"); advance(2)
fire("UNIT_SPELLCAST_SUCCEEDED", "player", "x", 17560)
rest[17187] = 82790; rest[17560] = 82790
advance(2)
local r = row("Transmute: Fire to Earth")
check(r and r.id == 17560 and r.secs == 82800, "the cast heard names it, with its own length: " .. rowNames())
-- on another character the cast was not heard and the game told no length: no guess
relog("Bram", "PRIEST"); learned[17187] = true; learned[17560] = true; C.Scan()
local b = row("Transmute", "Bram-Doomhowl")
check(b and b.secs == nil and C.Span(b.left) == "22h 59m", "plain Transmute: " .. rowNames())
''',

"a cast heard long ago does not name a later cooldown": r'''
login()
learned[17559] = true; learned[17560] = true
use(17559, 82800); use(17560, 82800)
fire("UNIT_SPELLCAST_SUCCEEDED", "player", "x", 17560); advance(2)
check(row("Transmute: Fire to Earth"), rowNames())
advance(90000, 600)
-- the next one was made with the part off: nothing heard
use(17559, 82800); use(17560, 82800); C.Scan()
check(rowNames() == "Transmute/Alda/23h", "two that long and none heard: " .. rowNames())
''',

"an item no longer carried goes once its cooldown is over": r'''
login()
bags[0][1], bags[0][2] = 15846, 6532
itemCD[15846] = { GetTime(), 255600 }
fire("BAG_UPDATE_COOLDOWN"); advance(2)
check(rowNames() == "Salt Shaker/Alda/2d 22h", rowNames())
bags[0][1] = nil; C.Scan()
check(rowNames() == "Salt Shaker/Alda/2d 22h", "put in the bank, still cooling: it stays: " .. rowNames())
advance(255700, 600); itemCD = {}; C.Scan()
check(#C.Rows() == 0, "over and not carried: gone: " .. rowNames())
bags[0][1] = 15846; C.Scan()
check(rowNames() == "Salt Shaker/Alda/Ready", "carried again: " .. rowNames())
''',

"forget: a name two realms have is asked for with its realm": r'''
login()
ForeverArmouryDB.cooldowns.chars = { ["Alda-Doomhowl"] = { class = "MAGE", cds = { s18560 = { ready = 0 } } }, ["Alda-Other"] = { class = "MAGE", cds = { s18560 = { ready = 0 } } } }
fa("cooldowns forget alda")
check(#C.Rows() == 2 and lastSaid():find("say which, Alda-Doomhowl or Alda-Other", 1, true), lastSaid())
fa("cooldowns forget alda-other")
check(#C.Rows() == 1 and C.Rows()[1].char == "Alda-Doomhowl", "the one named: " .. lastSaid())
fa("cooldowns forget ALDA"); check(#C.Rows() == 0, "one left of that name: " .. lastSaid())
''',

"a game clock past its wrap still reads a cooldown": r'''
login()
advance(4300000, 100000)
check(GetTime() > 4294968, "the clock is past 2^32 ms")
spellCD[18560] = { GetTime() - 100 - 4294967.296, 342000 }; C.Scan()
local r = row("Mooncloth")
check(r and math.abs(r.left - 341900) < 3, "read: " .. tostring(r and r.left))
''',

"Dedicated Study: a line of its own, apart from the transmutes": r'''
login()
known[1225469] = true; learned[17559] = true; learned[17560] = true
fire("TRADE_SKILL_SHOW"); advance(2)
check(rowNames() == "Dedicated Study/Alda/Ready | Transmute/Alda/Ready", rowNames())
use(1225469, 82800); fire("SPELL_UPDATE_COOLDOWN"); advance(2)
check(rowNames() == "Transmute/Alda/Ready | Dedicated Study/Alda/22h 59m", "its own cooldown, the transmutes still ready: " .. rowNames())
local r = row("Dedicated Study")
check(r.kind == "spell" and r.id == 1225469 and r.secs == 82800 and r.n == 1 and not r.shared, "its row")
check(C.Kind("s1225469") == "s1225469", "a kind of its own in Choose")
C.SetKind("s1225469", false); check(rowNames() == "Transmute/Alda/Ready", "switched off: " .. rowNames())
''',

"a long list scrolls with the wheel": r'''
login()
local chars = {}
for i = 1, 20 do chars[("Alt%02d-Doomhowl"):format(i)] = { class = "MAGE", cds = { s18560 = { ready = time() + i * 1000, secs = 342000 } } } end
ForeverArmouryDB.cooldowns.chars = chars
fa("cooldowns")
local w = WIN()
check(w.rows[14]:IsShown() and w.rows[15] == nil, "fourteen lines at most")
check(w.rows[1].who.text == "Alt01" and w.foot.text:find("1 to 14 of 20", 1, true), tostring(w.foot.text))
for _ = 1, 30 do w.scripts.OnMouseWheel(w, -1) end
check(w.rows[14].who.text == "Alt20" and w.foot.text:find("7 to 20 of 20", 1, true), "the end: " .. tostring(w.foot.text))
''',

"the minimap icon: the menu's line says how many are ready, the tooltip lists them": r'''
login()
known[18560] = true; use(17559, 82800); C.Scan()
local M = ForeverArmoury.Minimap
M.button.scripts.OnEnter(M.button)
check(tipText():find("Mooncloth  |cff3fc6eaAlda|r: Ready", 1, true), "the tooltip: " .. tipText())
check(tipText():find("Transmute: Air to Fire", 1, true) and tipText():find(": 23h", 1, true), "and what is coming: " .. tipText())
M.Open()
local line
for _, r in ipairs(ForeverArmouryMinimapMenu.rows) do if r.name.text == "Profession Cooldowns" then line = r end end
check(line and line.state.text == "1 ready", "the menu's line: " .. tostring(line and line.state.text))
line.scripts.OnClick(line)
check(WIN():IsShown(), "a click opens the window")
M.Open(); check(line.state.text == "open", "and says so")
check(ForeverArmouryDB.minimap.last == "cooldowns", "right-click brings it back")
''',

"saved cooldowns that aren't ones are dropped": r'''
ForeverArmouryDB = { cooldowns = { chars = { ["Alda-Doomhowl"] = { class = "MAGE", cds = { s18560 = { ready = 5 }, bad = { ready = 1 }, s17559 = "x", i9999 = { ready = "soon" }, s17560 = { ready = 5, secs = "x" }, i15846 = { ready = 5, name = 7 } }, off = 3, used = { ["Alchemy:Transmute"] = 17560 } },
  ["Cut-Short"] = 7, ["No-Cds"] = { class = "MAGE" } } } }
login()
check(rowNames() == "Mooncloth/Alda/Ready | Salt Shaker/Alda/Ready", rowNames())
check(next(ForeverArmouryDB.cooldowns.chars["Alda-Doomhowl"].used) == nil, "a cast noted the old way is dropped")
fa("cooldowns help"); check(lastSaid():find("forget <character>", 1, true), "its help")
''',

"a stretch of time in two parts": r'''
login()
for secs, want in pairs({ [0] = "0s", [45] = "45s", [60] = "1m", [3599] = "59m", [3600] = "1h", [3660] = "1h 1m", [86400] = "1d", [90000] = "1d 1h", [342000] = "3d 23h" }) do
  check(C.Span(secs) == want, secs .. ": " .. C.Span(secs) .. ", not " .. want)
end
''',
}


def run(body):
    lua = runtime()
    lua.execute(read("test", "fishing_harness.lua"))
    lua.execute(GAME)
    load = lua.eval("function(src, name) local f, e = loadstring(src, name); if not f then error(e) end; return f end")
    fa = lua.eval("{}")
    load(read("ForeverArmoury.lua"), "ForeverArmoury.lua")("ForeverArmoury", fa)
    # the spine alone with this one part: the other parts' files are not loaded, and what it asks of them is a no
    lua.execute("""
      local FA = ForeverArmoury
      FA.Talents = { Forget = function() end, Loaded = function() return false end, Committed = function() end, CommitFailed = function() end }
      FA.Legacy = { Loaded = function() return false end, Committed = function() end, CommitFailed = function() end, Repair = function() return 0, 0 end }
    """)
    for name in ("Data/Cooldowns.lua", "Cooldowns.lua", "CooldownsUI.lua", "Minimap.lua"):
        load(read(*name.split("/")), name)("ForeverArmoury", fa)
    lua.execute(body)
    return lua


class CooldownsPart(unittest.TestCase):
    def test_the_list_is_the_tools(self):
        """Data/Cooldowns.lua is what tools/cooldowns.py writes: Forever's transmutes and Mooncloth are in it, grouped."""
        lua = runtime()
        fa = lua.eval("{}")
        lua.eval("function(src) return loadstring(src) end")(read("Data", "Cooldowns.lua"))("ForeverArmoury", fa)
        spells = {s.spell: s for s in fa.CooldownSpells.values()}
        self.assertEqual(spells[18560].secs, 342000)
        self.assertEqual(spells[17187].group, "Transmute")
        self.assertEqual(spells[18560].group, None)
        self.assertEqual((spells[1225469].name, spells[1225469].secs, spells[1225469].skill), ("Dedicated Study", 82800, None))
        self.assertTrue(all(s.secs >= 3600 for s in spells.values()))
        for use in (4073, 12749, 19804):        # a Dragonling's summoning, hung on Engineering: no recipes
            self.assertNotIn(use, spells)
        self.assertIn(15846, [i.item for i in fa.CooldownItems.values()])


def _case(body):
    def case(self):
        run(body)
    return case


for _n, (_name, _body) in enumerate(SCENARIOS.items()):
    setattr(CooldownsPart, "test_%02d_%s" % (_n, "".join(c if c.isalnum() else "_" for c in _name)[:70]), _case(_body))

if __name__ == "__main__":
    unittest.main(verbosity=1)
