"""Checks the Fishing part (Fishing.lua) with the addon's spine in a game of its own, test/fishing_harness.lua: the key
through lure, food, cast and bobber, the meal, the fishing gear, the catch and what clams hold, and the part's switch:
off, nothing is made, heard or bound. Each scenario gets a fresh Lua runtime. `python test/run.py` runs these too;
`python test/fishing.py` runs them alone (needs `pip install lupa`)."""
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


# The saved variables a scenario didn't set: the part on, with a key. Then the addon loads and the character logs in.
START = r'''
function check(ok, what) if not ok then error("FAILED: " .. what .. "\n--- said:\n" .. allSaid(), 2) end end
ForeverArmouryDB = ForeverArmouryDB or { parts = { fishing = true }, fishing = { key = "F" } }
fire("ADDON_LOADED", "ForeverArmoury")
fire("PLAYER_LOGIN")
advance(2)
DB = ForeverArmouryDB.fishing
'''

SCENARIOS = {
"loads, and with no pole the key is free": r'''
inv[16] = 100
''' + START + r'''
check(binding == nil, "no binding without a pole")
slash(""); slash("gear on"); slash("gloves"); slash("lure"); slash("food"); slash("sound test"); slash("debug"); slash("debug")
advance(2)
''',

"Gear button: pole, hat and enchanted gloves on, then all back": r'''
inv[16], inv[1], inv[10] = 100, 200, 300
bags[0][1], bags[0][2], bags[1][3], bags[1][4] = 900, 901, 902, 903
''' + START + r'''
slash("gear"); swapEvents()
check(inv[16] == 900 and inv[1] == 901 and inv[10] == 902, "fishing gear on: " .. tostring(inv[16]) .. " " .. tostring(inv[1]) .. " " .. tostring(inv[10]))
check(DB.worn and DB.worn[16] == 100 and DB.worn[1] == 200 and DB.worn[10] == 300, "what was worn is remembered")
check(allSaid():find("fishing gear on: Arcanite Fishing Pole, Lucky Fishing Hat, Embersilk Mitts of the Elder", 1, true), "what went on is named")
slash("gear list"); check(allSaid():find("gloves you wear: Embersilk Mitts of the Elder, Fishing +2", 1, true), "/faf gear list")
slash("gear"); swapEvents()            -- already on: nothing changes, nothing forgotten
check(inv[16] == 900 and DB.worn and DB.worn[16] == 100, "a second /faf gear changes nothing")
slash("gloves 903"); swapEvents()      -- another fishing pair over the first: what is remembered is still your own
check(inv[10] == 903, "the pair that was named is on: " .. tostring(inv[10]))
check(DB.worn[10] == 300, "your own gloves are the ones remembered: " .. tostring(DB.worn[10]))
slash("gear back"); swapEvents()
check(inv[16] == 100 and inv[1] == 200 and inv[10] == 300, "own gear back: " .. tostring(inv[16]) .. " " .. tostring(inv[1]) .. " " .. tostring(inv[10]))
check(DB.worn == nil, "nothing left to put back")
''',

"pole put on by hand: the rest follows, and comes back with the weapon": r'''
inv[16], inv[1], inv[10] = 100, 200, 300
bags[0][1], bags[0][2], bags[1][3] = 900, 901, 902
''' + START + r'''
equipFromBag(900, 16); advance(4)
check(inv[1] == 901 and inv[10] == 902, "hat and gloves follow the pole")
check(binding ~= nil, "the key is bound with the pole on")
equipFromBag(100, 16); advance(4)
check(inv[1] == 200 and inv[10] == 300, "hat and gloves back with the staff")
check(DB.worn == nil, "worn list cleared")
check(binding == nil, "the key is free again")
''',

"main hand and off hand both come back": r'''
inv[16], inv[17], inv[1] = 110, 111, 200
bags[0][1], bags[0][2] = 900, 901
''' + START + r'''
slash("gear"); swapEvents()
check(inv[16] == 900 and inv[17] == nil and inv[1] == 901, "pole on, off hand in the bags")
check(DB.worn[16] == 110 and DB.worn[17] == 111, "both hands remembered")
slash("gear back"); swapEvents(); advance(3)
check(allSaid():find("back on: Mace, Orb, Helm", 1, true), "what went back is named")
check(inv[16] == 110, "main hand back")
check(inv[17] == 111, "off hand back: " .. tostring(inv[17]))
check(inv[1] == 200, "helm back")
check(equipErrors == 0, "the off hand was not tried while the pole was on")
check(DB.worn == nil, "worn list cleared")
''',

"the enchanted gloves go on with the pole, and gloves off leaves yours on": r'''
inv[16], inv[10] = 900, 300
bags[0][1], bags[0][2] = 902, 903
''' + START + r'''
check(inv[10] == 902, "the enchanted pair went on by itself at login")
slash("gloves off"); equipFromBag(300, 10); advance(1)      -- your own pair back on by hand
slash("gear"); swapEvents()
check(inv[10] == 300, "gloves off: yours stay on: " .. tostring(inv[10]))
''',

"named gloves: the pair you name goes on whatever it adds": r'''
inv[16], inv[10] = 900, 300
bags[0][1], bags[0][2] = 902, 903
ForeverArmouryDB = { parts = { fishing = true }, fishing = { key = "F", gloves = 903 } }
''' + START + r'''
check(inv[10] == 903, "named pair on: " .. tostring(inv[10]))
''',

"in a fight nothing is changed, and it is done after": r'''
inv[16], inv[1] = 100, 200
bags[0][1], bags[0][2] = 900, 901
''' + START + r'''
combat = true; fire("PLAYER_REGEN_DISABLED")
instantEquip = true; equipFromBag(900, 16); instantEquip = false; advance(1.5)
fire("UNIT_AURA", "player"); advance(1.5)
check(inv[1] == 200, "the hat waits for the fight to end")
check(binding == nil and blocked == 0, "no key is bound in a fight: " .. tostring(binding) .. ", " .. blocked .. " refused")
slash("key G"); check(DB.key == "F", "nor is the key changed in one: " .. DB.key)
combat = false; fire("PLAYER_REGEN_ENABLED"); advance(3)
check(inv[1] == 901, "hat on after the fight")
''',

"something on the cursor is not dropped": r'''
inv[16], inv[1] = 100, 200
bags[0][1], bags[0][2], bags[0][3] = 900, 901, 6358
''' + START + r'''
cursor = { 0, 3 }
slash("gear")
check(cursor ~= nil and cursor[2] == 3, "the held item is still held")
check(inv[16] == 100, "nothing was swapped")
check(DB.worn == nil, "nothing remembered for a swap that didn't happen")
advance(3)
check(allSaid():find("didn't go on: Arcanite Fishing Pole", 1, true), "what didn't go on is named")
-- the same on the way back: what couldn't go back on is still remembered, for the next time
cursor = nil; slash("gear"); swapEvents()
check(inv[16] == 900 and DB.worn[16] == 100, "the pole on, the staff remembered")
cursor = { 0, 3 }; slash("gear back"); swapEvents()
check(inv[16] == 900 and DB.worn and DB.worn[16] == 100, "a staff that couldn't go back is not forgotten")
cursor = nil; slash("gear back"); swapEvents()
check(inv[16] == 100 and DB.worn == nil, "and goes back the next time")
''',

"food, wait, lure, cast, bobber": r'''
inv[16] = 900
bags[0][1], bags[0][2] = 6532, 13930
''' + START + r'''
check(binding == "ForeverArmouryFishingFood", "first the food, though the pole has no lure: " .. tostring(binding))
check(boundKey == "F", "on the key that was chosen: " .. tostring(boundKey))
check(ForeverArmouryFishingFood.macrotext == "/use item:13930", "the food in the bags: " .. tostring(ForeverArmouryFishingFood.macrotext))
press("ForeverArmouryFishingFood"); advance(0.3)
check(binding == "ForeverArmouryFishingWait", "the key waits while eating, and puts no lure on: " .. tostring(binding))
-- the eating buff under a name the addon doesn't know: the meal still gets its 10 seconds
buffList = { { name = "Refreshment", expires = 0 } }; fire("UNIT_AURA", "player"); advance(6)
check(binding == "ForeverArmouryFishingWait", "still waiting at 6 seconds without a known eating buff: " .. tostring(binding))
buffList = { { name = "Well Fed", expires = GetTime() + 900, tip = "Fishing skill increased by 18." } }; fire("UNIT_AURA", "player"); advance(1.2)
check(binding == "ForeverArmouryFishingLure", "Well Fed frees the key, then the lure: " .. tostring(binding))
check(ForeverArmouryFishingLure.macrotext == "/use item:6532\n/use 16", "the lure in the bags, on the pole: " .. tostring(ForeverArmouryFishingLure.macrotext))
press("ForeverArmouryFishingLure"); lureOnPole = true; fire("UNIT_INVENTORY_CHANGED", "player"); advance(1.2)
check(binding == "ForeverArmouryFishingCast", "fed and with a lure on: cast: " .. tostring(binding))
-- another spell of yours that is channelled is no cast of the line
fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 5143); advance(0.5)
check(DB.session.casts == 0 and binding == "ForeverArmouryFishingCast", "another channelled spell is not a cast: " .. DB.session.casts)
fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 5143)
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
check(binding == "INTERACTTARGET" and boundKey == "F", "line out: the bobber, on the same key")
check(cvars.SoftTargetInteract == "3" and cvars.SoftTargetInteractRange == "30", "soft target on")
check(DB.session.casts == 1 and DB.session.state == "running", "the cast is counted")
fire("PLAYER_EQUIPMENT_CHANGED", 1); advance(0.5)      -- the key is looked at again with the line out: your settings stay the ones kept
check(DB.savedCVars.SoftTargetInteract == "0" and DB.savedCVars.SoftTargetInteractRange == "10.000000", "yours are still the ones kept: " .. tostring(DB.savedCVars.SoftTargetInteract))
loot = { { 6358, 2 } }; fishingLoot = true; fire("LOOT_READY"); fire("LOOT_READY"); fire("LOOT_CLOSED"); loot = {}      -- the game says it twice
check(DB.session.catches == 1 and DB.session.fish["Oily Blackmouth"].n == 2 and DB.session.total == 2, "the catch is counted, once: " .. DB.session.fish["Oily Blackmouth"].n)
check(looted == 1, "and looted for you: " .. looted)
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(0.5)
check(binding == "ForeverArmouryFishingCast", "line in: cast")
check(cvars.SoftTargetInteract == "0" and cvars.SoftTargetInteractRange == "10.000000" and DB.savedCVars == nil, "soft target back as it was")
advance(70)
local win = ForeverArmouryFishingWindow
check(win:IsShown(), "window shown")
''',

"a meal you walk away from: the next press eats again": r'''
inv[16] = 900; lureOnPole = true
bags[0][2] = 13930
''' + START + r'''
press("ForeverArmouryFishingFood"); advance(0.3)
buffList = { { name = "Food", expires = GetTime() + 30 } }; fire("UNIT_AURA", "player"); advance(3)
check(binding == "ForeverArmouryFishingWait", "waiting")
buffList = {}; fire("UNIT_AURA", "player"); advance(1.2)
check(binding == "ForeverArmouryFishingFood", "interrupted: eat again: " .. tostring(binding))
-- now the eating buff is known: a food that never goes down frees the key after the short grace
press("ForeverArmouryFishingFood"); advance(4.5)
check(binding == "ForeverArmouryFishingFood", "never started: eat again after the grace: " .. tostring(binding))
''',

"a line that comes in without the game saying so": r'''
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
''' + START + r'''
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
check(binding == "INTERACTTARGET", "bobber")
channel = nil; advance(2.5)
check(binding == "ForeverArmouryFishingCast", "back to cast: " .. tostring(binding))
check(cvars.SoftTargetInteract == "0", "soft target restored")
''',

"clams: the session's are counted, others are not": r'''
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
items[7973] = { "Big-mouth Clam", "", 0, 0, { "<Right Click to Open>" } }; items[7971] = { "Black Pearl", "", 0, 0, {} }
prices[7973], prices[7971] = 300, 2000
items[6291] = { "Raw Brilliant Smallfish", "", 0, 0, {} }
bags[0][1], bags[0][2] = 7973, 6291
''' + START + r'''
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620)
loot = { { 7973, 1 } }; fishingLoot = true; fire("LOOT_READY"); fire("LOOT_CLOSED")
loot = { { 6358, 3 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
advance(1)
check(shown("Total caught |cffffffff4|r"), "total: 3 fish and a clam: " .. tostring(shown("Total caught")))
check(ForeverArmouryFishingWindow.value.text == "1500c", "an unopened clam is worth nothing: " .. tostring(ForeverArmouryFishingWindow.value.text))
check(shown("(1 to open)"), "the unopened clam is noted")
fishingLoot = false
C_Container.UseContainerItem(0, 1); loot = { { 7971, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
check(DB.session.fish["Black Pearl"] and DB.session.fish["Black Pearl"].n == 1, "pearl from the session's clam counted")
check(DB.session.fish["Big-mouth Clam"] == nil, "the opened clam is off the count")
check(DB.session.catches == 2, "opening is not a catch")
advance(1)
check(ForeverArmouryFishingWindow.value.text == "3500c", "the pearl counts once the clam is opened: " .. tostring(ForeverArmouryFishingWindow.value.text))
check(not shown("to open"), "nothing left to open")
check(shown("Total caught |cffffffff4|r"), "the opened clam still counts as caught, the pearl doesn't: " .. tostring(shown("Total caught")))
function GetLootSourceInfo() return "Item-0-1" end
C_Container.UseContainerItem(0, 2); loot = { { 7971, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
check(DB.session.fish["Black Pearl"].n == 1, "a clam not caught this session is not counted")
slash("add 2 Black Pearl"); check(DB.session.fish["Black Pearl"].n == 3, "/faf add")
slash("add -3 Black Pearl"); check(DB.session.fish["Black Pearl"] == nil, "taken away to none: the kind is off the session")
slash("loot off"); looted = 0
function GetLootSourceInfo() return "GameObject-0-1" end
fishingLoot = true; loot = { { 6358, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
check(DB.session.catches == 3 and looted == 0, "loot off: counted, and left for you to take: " .. looted)
DB.session.fish["Odd"] = { n = 1 }      -- a catch kept without a link
advance(2)
''',
}


SCENARIOS.update({
"the part is off unless it is turned on, and off it makes nothing": r"""
inv[16] = 900
ForeverArmouryDB = nil
""" + START.replace('ForeverArmouryDB = ForeverArmouryDB or { parts = { fishing = true }, fishing = { key = "F" } }', '') + r"""
check(ForeverArmouryDB.parts.fishing == false, "off by default")
check(ForeverArmouryFishingWindow == nil and ForeverArmouryFishingCast == nil and ForeverArmouryFishingBinds == nil, "no frame is made")
check(binding == nil, "no key is bound")
check(not hears("UNIT_AURA") and not hears("LOOT_READY"), "no event is heard")
slash("key G")
check(lastSaid():find("Fishing Buddy is off", 1, true), "a command says the part is off: " .. lastSaid())
check(ForeverArmouryDB.fishing == nil, "nothing is saved")
""",

"turned off it lets go of everything, and on again it carries on": r"""
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
""" + START + r"""
check(binding == "ForeverArmouryFishingCast", "on: the key casts")
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
check(cvars.SoftTargetInteract == "3", "line out: soft target on")
check(cvars.Sound_EnableMusic == "0" and DB.savedSound, "and the splash, with the pole")
slash("off"); advance(2)
check(binding == nil, "off: the key is free")
check(cvars.SoftTargetInteract == "0" and DB.savedCVars == nil, "off: the game's settings are back")
check(cvars.Sound_EnableMusic == "1" and cvars.Sound_EnableAmbience == "1" and cvars.Sound_EnableSoundWhenGameIsInBG == "0" and DB.savedSound == nil, "off: your sound too")
check(not ForeverArmouryFishingWindow:IsShown(), "off: the window is away")
check(not hears("UNIT_AURA") and not hears("PLAYER_EQUIPMENT_CHANGED"), "off: no event is heard")
local casts = DB.session.casts
channel = nil
fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); fire("UNIT_AURA", "player"); advance(2)
check(DB.session.casts == casts and binding == nil, "off: a cast is not counted and nothing is bound")
UIErrorsFrame:AddMessage("Your fish got away!")
check(DB.session.away == 0 and DB.log[#DB.log].away == 0, "off: nor a fish that got away")
check(DB.session.state ~= "running", "off: the clock is stopped")
slash("on"); advance(2)
check(binding == "ForeverArmouryFishingCast", "on again: the key casts")
check(ForeverArmouryFishingWindow:IsShown(), "on again: the window is back")
""",

"no key until one is chosen": r"""
inv[16] = 900; lureOnPole = true
ForeverArmouryDB = { parts = { fishing = true } }
""" + START + r"""
check(binding == nil, "nothing is bound without a key")
check(shown("No key yet"), "the window says so")
slash("key g"); advance(0.5)
check(binding ~= nil and DB.key == "G" and boundKey == "G", "a key chosen is bound: " .. tostring(boundKey))
slash("key off"); check(binding == nil and DB.enabled == false, "/fa fishing key off frees the key")
slash("key on"); check(binding ~= nil, "/fa fishing key on binds it again")
""",

"the standalone addon is loaded: its settings are copied and the part keeps out of its way": r"""
inv[16] = 900
standalone = true
ForeverArmouryFishingDB = { key = "ALT-CTRL-SHIFT-F12", gloves = 902, savedCVars = { SoftTargetInteract = "0" },
  session = { state = "paused", elapsed = 60, casts = 4, catches = 3, away = 1, total = 5, fish = {} } }
ForeverArmouryDB = nil
""" + START.replace('ForeverArmouryDB = ForeverArmouryDB or { parts = { fishing = true }, fishing = { key = "F" } }', '') + r"""
check(DB and DB.key == "ALT-CTRL-SHIFT-F12" and DB.gloves == 902 and DB.session.casts == 4, "settings and session copied")
check(DB.savedCVars == nil, "the other addon's unfinished business is not taken over")
check(ForeverArmouryDB.parts.fishing == true, "the first copy turns the part on")
check(ForeverArmouryFishingWindow == nil and binding == nil, "but it makes and binds nothing while the other is loaded")
check(allSaid():find("turn that addon off", 1, true), "and says what to do")
slash("gear"); check(lastSaid():find("is idle", 1, true), "a command says so too")
ForeverArmouryFishingDB.session.casts = 9      -- the other addon carried on
check(DB.session.casts == 4, "a copy: what the other addon does next is not this part's")
""",

"the standalone addon loaded again later: the copy keeps what only this part has": r"""
inv[16] = 900
standalone = true
ForeverArmouryFishingDB = { key = "ALT-CTRL-SHIFT-F12", session = { state = "paused", elapsed = 60, casts = 4, catches = 3, away = 1, total = 5, fish = {} } }
ForeverArmouryDB = { parts = { fishing = false }, fishing = { key = "F", imported = true, splash = false, splashVolume = 40, mini = true,
  miniPos = { "CENTER", 10, 20 }, log = { { d = "2026-12-10", zone = "Azshara", sub = "Bay of Storms", skill = 460, casts = 9, away = 1 } },
  logShown = true, lureLast = 6533, foodLast = 13933, cookbook = { { recipe = 1, name = "Lobster Stew" } }, trophies = { kinds = {}, best = 700 } } }
""" + START.replace('ForeverArmouryDB = ForeverArmouryDB or { parts = { fishing = true }, fishing = { key = "F" } }', '') + r"""
check(DB.key == "ALT-CTRL-SHIFT-F12" and DB.session.casts == 4, "the other addon's settings and session copied")
check(DB.splash == false and DB.splashVolume == 40, "the splash choice kept")
check(DB.mini == true and DB.miniPos[2] == 10 and DB.logShown == true, "Mini, its place and the log panel kept")
check(#DB.log == 1 and DB.log[1].casts == 9, "the fishing log kept")
check(DB.lureLast == 6533 and DB.foodLast == 13933, "the lure and food last chosen kept")
check(DB.cookbook and DB.cookbook[1].name == "Lobster Stew" and DB.trophies and DB.trophies.best == 700, "the recipes read and the best catch kept")
check(ForeverArmouryDB.parts.fishing == false, "a part you turned off since the first copy stays off")
""",

"splash: a setting put back while the pole is on is made the splash's again at the next cast": r"""
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
""" + START + r"""
check(cvars.Sound_EnableAmbience == "0" and cvars.Sound_EnableSoundWhenGameIsInBG == "1", "the splash is on with the pole")
local kept = DB.savedSound.Sound_EnableAmbience
cvars.Sound_EnableAmbience = "1"; cvars.Sound_EnableSoundWhenGameIsInBG = "0"     -- put back behind the part's back
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
check(cvars.Sound_EnableAmbience == "0" and cvars.Sound_EnableSoundWhenGameIsInBG == "1", "the cast puts the splash back")
check(DB.savedSound.Sound_EnableAmbience == kept, "yours as kept at the start, not the put-back value")
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(0.5)
setSplashOff = true; slash("splash off"); cvars.Sound_EnableAmbience = "1"
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
check(cvars.Sound_EnableAmbience == "1", "with the splash off a cast changes nothing")
""",

"splash: with a pole on the bobber is heard in the background and other sounds go quiet; yours come back": r"""
inv[16] = 100
bags[0][1] = 900
""" + START + r"""
check(cvars.Sound_EnableSoundWhenGameIsInBG == "0" and cvars.Sound_EnableMusic == "1", "nothing changed without a pole")
check(DB.savedSound == nil, "nothing kept without a pole")
equipFromBag(900, 16); swapEvents()
check(cvars.Sound_EnableSoundWhenGameIsInBG == "1", "heard in the background")
check(cvars.Sound_EnableMusic == "0" and cvars.Sound_EnableAmbience == "0" and cvars.Sound_EnableDialog == "1"
      and cvars.Sound_EnableEmoteSounds == "0", "other sounds quiet, the voices' channel kept for the water")
check(cvars.Sound_DialogVolume == "0.5", "at the water's volume")
check(cvars.Sound_SFXVolume == "1", "effects full")
check(cvars.Sound_MasterVolume == "0.1", "master volume left alone without a volume chosen")
check(cvars.Sound_EnablePetSounds == nil, "a setting the game lacks is not made up")
check(DB.savedSound and DB.savedSound.Sound_EnableMusic == "1" and DB.savedSound.Sound_SFXVolume == "0.5", "yours kept")
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(0.5)
check(cvars.Sound_EnableAmbience == "0", "still quiet between casts")
equipFromBag(100, 16); swapEvents()
check(inv[16] == 100, "pole off")
check(cvars.Sound_EnableSoundWhenGameIsInBG == "0" and cvars.Sound_EnableMusic == "1" and cvars.Sound_EnableAmbience == "1"
      and cvars.Sound_EnableDialog == "1" and cvars.Sound_DialogVolume == "1" and cvars.Sound_EnableEmoteSounds == "1" and cvars.Sound_SFXVolume == "0.5", "yours back")
check(DB.savedSound == nil, "and forgotten")
""",

"splash: a volume, off and on again, and logout": r"""
inv[16] = 900
""" + START + r"""
check(cvars.Sound_EnableSoundWhenGameIsInBG == "1", "a pole on at login: splash on")
slash("water off")
check(cvars.Sound_EnableDialog == "0" and cvars.Sound_DialogVolume == "1", "without the water the voices go quiet too")
slash("splash volume 45")
check(cvars.Sound_MasterVolume == "0.45", "master volume chosen: " .. tostring(cvars.Sound_MasterVolume))
slash("splash volume loud"); check(lastSaid():find("0-100", 1, true), "a wrong volume is explained")
slash("splash")
check(lastSaid():find("volume 45%", 1, true), "/fa fishing splash says how it stands: " .. lastSaid())
slash("splash volume off")
check(cvars.Sound_MasterVolume == "0.1" and DB.splashVolume == nil, "volume off: master back")
slash("splash volume 45")
slash("splash off")
check(cvars.Sound_MasterVolume == "0.1" and cvars.Sound_EnableMusic == "1" and cvars.Sound_EnableSoundWhenGameIsInBG == "0", "off: all back")
check(DB.savedSound == nil, "nothing kept")
slash("splash on")
check(cvars.Sound_EnableMusic == "0" and cvars.Sound_MasterVolume == "0.45", "on again with the pole on")
fire("PLAYER_LOGOUT")
check(cvars.Sound_EnableMusic == "1" and cvars.Sound_MasterVolume == "0.1", "logout: the game saves yours")
local speaker = speakerButton()
check(speaker and speaker.waves.shown, "the speaker shows waves with the splash on")
speaker.scripts.OnClick(speaker)
check(DB.splash == false and not speaker.waves.shown and cvars.Sound_EnableMusic == "1", "click: splash off, yours back")
speaker.scripts.OnClick(speaker)
check(DB.splash == true and speaker.waves.shown and cvars.Sound_EnableMusic == "0", "click again: splash on with the pole on")
""",

"reel: clicks at an uneven pace while the line is out": r"""
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
local function cast() channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620) end
local function reel() channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620) end
""" + START + r"""
check(DB.lineSound == "reel" and DB.water, "the reel to start with")
advance(3); check(#files == 0, "quiet before the cast")
cast(); for _ = 1, 300 do advance(0.1) end
check(#files >= 12 and #files <= 34, "about one a second, with pauses, over 30 seconds: " .. #files)
check(water() == "", "no water with it")
local short, long = 9, 0
for i = 2, #files do
  local gap = files[i].at - files[i - 1].at
  short, long = math.min(short, gap), math.max(long, gap)
  check(files[i].path ~= files[i - 1].path, "not the same turn twice running")
end
check(short > 0.8 and long < 3.8 and long > short, ("the gaps: %.2f to %.2f"):format(short, long))
check(files[1].path:find("^Interface\\AddOns\\ForeverArmoury\\Sounds\\flyreel%d%.mp3$") and files[1].channel == "Dialog", files[1].path)
local n = #files
reel(); advance(5); check(#files == n, "quiet when the line is in")
cast(); advance(0.3); reel(); advance(0.1); cast(); for _ = 1, 100 do advance(0.1) end
check(#files - n <= 12, "cast again at once: one reel, not two: " .. (#files - n))
slash("line off"); n = #files; advance(5); check(#files == n, "off")
slash("line on"); advance(5); check(#files > n, "on again")
slash("line lake"); n = #files; advance(6); check(#files == n and water() == "1111", "water in its place")
slash("line reel"); advance(6); check(#files > n and water() == "", "and back")
noFiles = true; advance(8); check(lastSaid():find("start it again", 1, true), "sounds not found yet: " .. lastSaid())
""",

"water: heard from the cast until the line comes in": r"""
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
local function cast() channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5) end
local function reel() channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(0.5) end
""" + START + r"""
DB.lineSound = "lake"
check(water() == "", "nothing heard before the cast")
cast(); check(water() == "1111", "the lake while the line is out: " .. water())
advance(3); check(water() == "1111", "one sound, not one a second: " .. water())
cast(); check(water() == "1111", "cast again over the last one: still one: " .. water())
playing = {}; advance(2); check(water() == "1111", "started again if the game stopped it: " .. water())
reel(); check(water() == "", "quiet when the line is in")
cast(); channel = nil; advance(2); check(water() == "", "quiet when the line came in without the game saying so")
-- off and on mid-cast, by command and by the speaker's right click
cast(); slash("water off"); check(water() == "" and DB.water == false, "off at once")
check(cvars.Sound_EnableMusic == "0", "the splash stays on")
local speaker = speakerButton()
speaker.scripts.OnClick(speaker, "RightButton")
check(water() == "1111" and DB.water and DB.splash, "right-click: the water back, the splash as it was")
-- which water and how loud
slash("water stream"); check(water() == "1112", "the stream, at once: " .. water())
advance(6); check(water() == "1112", "goes on after the sample while the line is out")
slash("water volume 30"); check(cvars.Sound_DialogVolume == "0.3", "its volume")
slash("water volume loud"); check(lastSaid():find("0-100", 1, true), "a wrong volume is explained")
slash("water"); check(lastSaid():find("stream, volume 30%", 1, true), "how it stands: " .. lastSaid())
reel(); advance(6); check(water() == "", "quiet again")
slash("water river"); check(water() == "1113", "a sample with the line in")
advance(6); check(water() == "", "for a few seconds")
-- without the splash it still plays with the game in the background, and the rest is as you had it
slash("splash off")
check(cvars.Sound_EnableSoundWhenGameIsInBG == "1" and cvars.Sound_EnableMusic == "1" and cvars.Sound_SFXVolume == "0.5", "only what the water needs")
cast(); check(water() == "1113", "heard without the splash")
check(cvars.SoftTargetInteract == "3", "the line is out")
fire("PLAYER_LOGOUT")
check(water() == "" and cvars.Sound_DialogVolume == "1" and cvars.Sound_EnableSoundWhenGameIsInBG == "0" and DB.savedSound == nil, "logout: yours back")
check(cvars.SoftTargetInteract == "0" and DB.savedCVars == nil, "logout with the line out: the soft target too")
""",

"splash: settings a crash left changed are put back even with the part off": r"""
cvars.Sound_EnableSoundWhenGameIsInBG, cvars.Sound_EnableMusic = "1", "0"
ForeverArmouryDB = { parts = { fishing = false }, fishing = { key = "F", savedSound = { Sound_EnableSoundWhenGameIsInBG = "0", Sound_EnableMusic = "1" } } }
""" + START + r"""
check(cvars.Sound_EnableSoundWhenGameIsInBG == "0" and cvars.Sound_EnableMusic == "1", "put back")
check(DB.savedSound == nil, "and forgotten")
""",

"window: Lure and Food buttons take a step in or out of the key": r"""
inv[16] = 900
bags[0][1], bags[0][2], bags[0][3] = 6532, 13930, 6533
""" + START + r"""
advance(1)
check(binding == "ForeverArmouryFishingFood", "the food first: " .. tostring(binding))
local food = button("Food")
food.scripts.OnClick(food); advance(1)
check(DB.food == "off" and binding == "ForeverArmouryFishingLure", "food off: the key goes on to the lure: " .. tostring(binding))
check(ForeverArmouryFishingLure.macrotext:find("item:6533", 1, true), "left to itself, the best lure in the bags: " .. tostring(ForeverArmouryFishingLure.macrotext))
local lure = button("Lure")
check(lure and plain(lure.text) == "Lure none on", "the Lure button says none is on: " .. tostring(lure and lure.text))
lure.scripts.OnClick(lure); advance(1)
check(DB.lure == "off" and plain(lure.text) == "Lure off", "Lure off: " .. tostring(lure.text))
check(binding == "ForeverArmouryFishingCast", "lure off too: the key casts: " .. tostring(binding))
lure.scripts.OnClick(lure); advance(1)
check(DB.lure == "auto" and binding == "ForeverArmouryFishingLure", "lure back on as it was: " .. tostring(binding))
slash("lure 6532"); lure.scripts.OnClick(lure); lure.scripts.OnClick(lure)
check(DB.lure == 6532, "a chosen lure is kept through off and on: " .. tostring(DB.lure))
advance(1)
check(binding == "ForeverArmouryFishingLure" and ForeverArmouryFishingLure.macrotext:find("item:6532", 1, true), "and it is the one the key puts on: " .. tostring(ForeverArmouryFishingLure.macrotext))
""",

"window: each kind of catch shows its price": r"""
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
items[7973] = { "Big-mouth Clam", "", 0, 0, { "<Right Click to Open>" } }
items[6291] = { "Raw Brilliant Smallfish", "", 0, 0, {} }
items[13918] = { "Reinforced Locked Chest", "", 0, 0, { "Locked", "<Right Click to Open>" } }
items[13875] = { "Ironbound Locked Chest", "", 0, 0, { "Locked", "<Right Click to Open>" } }
prices[13875] = 900
items[13874] = { "Heavy Crate", "", 0, 0, {} }      -- its tooltip not loaded yet: known by its id
""" + START + r"""
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620)
loot = { { 13918, 1 } }; fishingLoot = true; fire("LOOT_READY"); fire("LOOT_CLOSED")
loot = { { 13875, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
loot = { { 13874, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
loot = { { 6358, 3 } }; fishingLoot = true; fire("LOOT_READY"); fire("LOOT_CLOSED")
loot = { { 7973, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
loot = { { 6291, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
advance(1)
check(shown("Oily Blackmouth  |cffffffffx3|r"), "the line")
local line = 0
for i, t in ipairs(strings) do if rawget(t, "text") == "|T134400:14|t Oily Blackmouth  |cffffffffx3|r" then line = i end end
check(line > 0 and rawget(strings[line + 1], "text") == "1500c", "the line's price is all three: " .. tostring(line > 0 and rawget(strings[line + 1], "text")))
check(shown("|cff999999to open|r"), "a clam is to open")
check(shown("|cff99999925c|r"), "no auction price: the vendor's, in grey")
check(shown("|cff999999locked|r"), "a locked chest with no auction price is locked")
check(shown("(1 locked)"), "and noted")
check(shown("(2 to open)"), "a crate whose tooltip isn't there yet is to open too: " .. tostring(shown("to open)")))
check(shown("900c"), "a locked chest with an auction price is worth it")
check(ForeverArmouryFishingWindow.value.text == "2425c", "the value: " .. tostring(ForeverArmouryFishingWindow.value.text))
""",

"mini: one icon shows what the key does next": r"""
inv[16] = 900
bags[0][1], bags[0][2] = 6532, 13930
""" + START + r"""
local mini = ForeverArmouryFishingMini
check(mini and not mini.shown, "no mini until asked")
slash("mini"); advance(1)
check(DB.mini == true and mini.shown and not ForeverArmouryFishingWindow.shown, "mini instead of the window")
check(mini.icon.texture == "icon13930", "the food's own icon: " .. tostring(mini.icon.texture))
check(mini.label.text == "Food" and mini.key.text == "F", "labelled Food, key F")
slash("food off"); advance(1)
check(mini.label.text == "Lure" and mini.icon.texture == "icon6532", "then the lure, with its own icon: " .. tostring(mini.label.text))
DB.lure = "off"; slash("lure off"); advance(1)
check(mini.label.text == "Cast", "then cast: " .. tostring(mini.label.text))
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(1)
check(mini.label.text == "Bobber", "line out: the bobber: " .. tostring(mini.label.text))
mini.scripts.OnMouseUp(mini, "RightButton"); advance(1)
check(DB.mini == false and ForeverArmouryFishingWindow.shown and not mini.shown, "right-click: the window again")
slash("mini on"); slash("hide")
check(not mini.shown and not ForeverArmouryFishingWindow.shown, "hide hides the mini too")
""",

"settings a session left changed are put back even with the part off": r"""
cvars.SoftTargetInteract, cvars.SoftTargetInteractRange = "3", "30"
ForeverArmouryDB = { parts = { fishing = false }, fishing = { key = "F", savedCVars = { SoftTargetInteract = "0", SoftTargetInteractRange = "10.000000" } } }
""" + START + r"""
check(cvars.SoftTargetInteract == "0" and cvars.SoftTargetInteractRange == "10.000000", "put back")
check(DB.savedCVars == nil, "and forgotten")
check(ForeverArmouryFishingWindow == nil, "without starting the part")
""",
})


SCENARIOS.update({
"the fishing log: a line a day, place and skill, kept through Reset": r"""
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
items[6291] = { "Raw Brilliant Smallfish", "", 0, 0, {} }; items[13888] = { "Darkclaw Lobster", "", 0, 0, {} }
items[7973] = { "Big-mouth Clam", "", 0, 0, { "<Right Click to Open>" } }
prices[6291] = nil
""" + START + r"""
local function castAndCatch(id, n)
  channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
  if id then loot = { { id, n or 1 } }; fishingLoot = true; fire("LOOT_READY"); fire("LOOT_CLOSED") end
  channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(0.5)
end
local function escape()
  channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
  UIErrorsFrame:AddMessage("Your fish got away!"); fire("UI_ERROR_MESSAGE", 1, "Your fish got away!")     -- said both ways: one fish
  channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(1.5)
end
-- your own auction prices (the Ledger part's) come first, then Auctionator's, then the vendor's
local today = math.floor(time() / 86400)
ForeverArmouryDB.ledger = { prices = { [13888] = { [today] = 1000, [today - 1] = 1400, [today - 2] = 1200, [today - 30] = 1 } } }
prices[13888] = 5      -- Auctionator's: not used, there is an own price
castAndCatch(13888, 2); castAndCatch(6291); escape(); castAndCatch(7973)
check(#DB.log == 1, "one line: " .. #DB.log)
local l = DB.log[1]
check(l.d == date("%Y-%m-%d") and l.zone == "Azshara" and l.sub == "Bay of Storms", "dated and placed: " .. l.d .. " " .. l.zone .. "/" .. l.sub)
check(l.casts == 4 and l.away == 1 and l.caught == 3 and l.items == 4, ("counted: %d casts, %d away, %d caught, %d items"):format(l.casts, l.away, l.caught, l.items))
check(DB.session.away == 1, "and once in the session: " .. DB.session.away)
check(l.lure == 75 and l.base == 300 and l.skill == 300 + l.gear + 75 + l.buffs, "skill with its parts: " .. l.skill)
check(l.value == 2 * 1200 + 25, "lobster at the 14 days' middle of own prices, smallfish at the vendor's, the clam nothing: " .. l.value)
check(l.noPrice["Raw Brilliant Smallfish"] and not l.noPrice["Darkclaw Lobster"], "the item with no auction price is named")
-- the session window priced the same way
advance(31)
check(ForeverArmouryFishingWindow.value.text == "2425c", "the window's value from own prices: " .. tostring(ForeverArmouryFishingWindow.value.text))
check(shown("(1 no AH price)"), "the window says how many had no auction price")
-- the lure runs out: the same day and place, apart by skill
lureOnPole = false; advance(2)
castAndCatch(13888)
check(#DB.log == 2 and DB.log[2].lure == 0 and DB.log[2].skill == l.skill - 75 and DB.log[2].casts == 1, "a new line at the lower skill")
-- the clam opened later counts on the line it is opened on
fishingLoot = false; function GetLootSourceInfo() return "Item-0-1" end
items[7971] = { "Black Pearl", "", 0, 0, {} }; prices[7971] = 2000
bags[0][1] = 7973; C_Container.UseContainerItem(0, 1); loot = { { 7971, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
check(DB.log[2].value == 1200 + 2000 and DB.log[2].items == 1, "the pearl's worth on the line it was opened on: " .. DB.log[2].value)
function GetLootSourceInfo() return "GameObject-0-1" end
-- Reset clears the session, not the log
button("Reset").scripts.OnClick(button("Reset"))
check(#DB.log == 2 and DB.log[1].casts == 4, "the log outlives Reset")
-- another place, then another day
SUBZONE = "Ruins of Eldarath"; castAndCatch(13888)
check(#DB.log == 3 and DB.log[3].sub == "Ruins of Eldarath", "a new line for a new place")
SUBZONE = "Bay of Storms"; CLOCK = CLOCK + 86400; castAndCatch(13888)
check(#DB.log == 4 and DB.log[4].d ~= DB.log[2].d, "a new line for a new day")
-- the panel and the chat command
check(not ForeverArmouryFishingLog, "no log panel until asked")
button("Log").scripts.OnClick(button("Log")); advance(1)
check(ForeverArmouryFishingLog and ForeverArmouryFishingLog:IsShown(), "the Log button shows the panel")
check(shown("Ruins of Eldarath") and shown("1 (25.0%)"), "the panel's lines: place and got-away share")
slash("log 4")
check(allSaid():find("Bay of Storms, skill " .. l.skill .. " = 300 +", 1, true), "/fa fishing log says the skill and its parts")
check(allSaid():find("got away 1 (25.0%)", 1, true) and allSaid():find("no auction price: Raw Brilliant Smallfish", 1, true), "and the got-aways and unpriced items")
button("Log").scripts.OnClick(button("Log")); advance(1)
check(not ForeverArmouryFishingLog:IsShown(), "the Log button hides it again")
""",
})


SCENARIOS.update({
"cooking: Master Chef from the Legacy tree, recipes from the Cooking window, the catch's worth cooked": r"""
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
items[13888] = { "Darkclaw Lobster", "", 0, 0, {} }; items[13933] = { "Lobster Stew", "", 0, 0, {} }
items[13422] = { "Stonescale Eel", "", 0, 0, {} }; items[4603] = { "Raw Spotted Yellowtail", "", 0, 0, {} }
items[6887] = { "Spotted Yellowtail", "", 0, 0, {} }; items[2678] = { "Mild Spices", "", 0, 0, {} }
prices[13888], prices[13933], prices[4603], prices[6887], prices[2678], prices[13422] = 100000, 200000, 50000, 30000, 1000, 80000
""" + START + r"""
check(not ForeverArmouryFishingCooking, "no Cooking panel until asked")
button("Cook").scripts.OnClick(button("Cook")); advance(1)
check(ForeverArmouryFishingCooking and ForeverArmouryFishingCooking:IsShown(), "the Cook button shows the panel")
check(shown("Master Chef 5/5: 30% extra"), "Master Chef's rank and chance: " .. tostring(shown("Master Chef")))
check(shown("Open your Cooking window once to read your recipes."), "asks for the Cooking window before it knows the recipes")
-- the Cooking window: lobster stew (1 lobster), yellowtail (1 + a spice), a recipe not learned, the eel has none
cookbook = {
  { recipe = 1, name = "Lobster Stew", learned = true, out = 13933, reagents = { { 13888, 1 } } },
  { recipe = 2, name = "Spotted Yellowtail", learned = true, out = 6887, reagents = { { 4603, 1 }, { 2678, 1 } } },
  { recipe = 3, name = "Unlearned", learned = false, out = 99, reagents = { { 13422, 1 } } },
}
castTimes[1] = 3000
tradeSkill = 185; fire("TRADE_SKILL_SHOW"); advance(1)
check(DB.cookbook and #DB.cookbook == 2, "the learned recipes are read: " .. tostring(DB.cookbook and #DB.cookbook))
local yours = cookbook
tradeSkill = 164; cookbook = { { recipe = 7, name = "Iron Buckle", learned = true, out = 98, reagents = { { 13422, 1 } } } }; fire("TRADE_SKILL_SHOW"); advance(1)
check(#DB.cookbook == 2 and DB.cookbook[1].name == "Lobster Stew", "another profession's window leaves them be: " .. tostring(DB.cookbook[1].name))
cookbook = yours
-- a catch: 4 lobster, 2 yellowtail, 1 eel
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
loot = { { 13888, 4 }, { 4603, 2 }, { 13422, 1 } }; fishingLoot = true; fire("LOOT_READY"); fire("LOOT_CLOSED")
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(31)
check(shown("x5") and shown("x3"), "the dishes to expect: 4 x 1.3 and 2 x 1.3")
-- lobster: 4 x 1.3 x 2000 = 10400 (raw 4000); yellowtail: 2 x 1.3 x 300 - 2 x 10 = 760 (raw 1000); eel raw 800
check(shown("|cff40ff40104g|r"), "cooking the lobster pays, in green, short gold: " .. tostring(shown("|cff40ff40")))
check(shown("|cffff60607.6g|r"), "cooking the yellowtail doesn't, in red")
check(not ForeverArmouryFishingCooking.rows[3]:IsShown(), "the eel has no recipe of yours: no line")
local foot = ForeverArmouryFishingCooking.foot
check(foot.total:GetText() == "~122g", "cooking what pays, the yellowtail sold raw: " .. tostring(foot.total:GetText()))
check(ForeverArmouryFishingCooking.foot.data.raw == 580000, "all raw in the total's tooltip")
-- the time to cook: the stew's cast time from the game (3 s), 25% less with a stirring rod on, not with it in the bags
check(foot.time:GetText() == "0:00:12", "4 cooks of 3 seconds without gear: " .. tostring(foot.time:GetText()))
items[11111] = { "Test Stirring Rod", "", 2, 0, { "Equip: Increases cooking speed by 25%." } }; bags[0][3] = 11111
advance(31); fire("SKILL_LINES_CHANGED"); advance(1)
local g = ForeverArmouryFishingCooking.foot.data.gear
check(foot.time:GetText() == "0:00:12" and g and g.name == "Test Stirring Rod" and g.speed == 0.25 and not g.worn, "with the rod in the bags: " .. tostring(foot.time:GetText()))
inv[18] = 11111; fire("PLAYER_EQUIPMENT_CHANGED", 18); advance(1); fire("SKILL_LINES_CHANGED"); advance(1)
check(foot.time:GetText() == "0:00:09", "put on: at once, a quarter less: " .. tostring(foot.time:GetText()))
casting = { 1000, 3250 }; fire("UNIT_SPELLCAST_START", "player", "x", 1); casting = nil
check(math.abs(DB.cookTimes[1].base - 3) < 0.001, "2.25 s with the rod on is 3 s without: " .. tostring(DB.cookTimes[1].base))
inv[18] = nil; fire("PLAYER_EQUIPMENT_CHANGED", 18); advance(1)
-- a real cook times it: 2.4 s with the rod not worn
casting = { 1000, 3400 }; fire("UNIT_SPELLCAST_START", "player", "x", 1); casting = nil
check(DB.cookTimes[1].measured and math.abs(DB.cookTimes[1].base - 2.4) < 0.001, "the real cook's time kept: " .. tostring(DB.cookTimes[1].base))
tradeSkill = 185; cookbook = { { recipe = 1, name = "Lobster Stew", learned = true, out = 13933, reagents = { { 13888, 1 } } },
  { recipe = 2, name = "Spotted Yellowtail", learned = true, out = 6887, reagents = { { 4603, 1 }, { 2678, 1 } } } }
fire("TRADE_SKILL_SHOW"); advance(1)
check(#DB.cookbook == 2 and math.abs(DB.cookTimes[1].base - 2.4) < 0.001, "the game's cast time doesn't replace a timed one")
fire("SKILL_LINES_CHANGED"); advance(1)
check(foot.time:GetText() == "0:00:09", "4 x 2.4 = 9.6 s: " .. tostring(foot.time:GetText()))
check(foot.data.hour and not shown("an hour"), "per hour with the cooking time, in the tooltip only")
-- Luremaster: 2/2 at 25% a rank, and as seen
check(shown("Luremaster 2/2: |cffffffff50%|r extra fish, seen"), "Luremaster's rank and chance: " .. tostring(shown("Luremaster")))
check(shown("seen |cffffffff100%|r |cff999999of 1|r"), "the one catch with a lure brought in more than one: " .. tostring(shown("Luremaster")))
lureOnPole = false
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
loot = { { 13888, 2 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(1)
check(DB.session.lureCatches == 1, "a catch without a lure isn't Luremaster's")
lureOnPole = true
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
loot = { { 13888, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(1)
check(DB.session.lureCatches == 2 and DB.session.lureExtra == 1, "one fish with a lure: no extra")
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(0.5)
loot = { { 13888, 1 }, { 13888, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED")
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", "x", 7620); advance(1)
check(DB.session.lureCatches == 3 and DB.session.lureExtra == 2, "the extra fish in a slot of its own counts too")
check(shown("seen |cffffffff67%|r |cff999999of 3|r"), "seen 67% of 3: " .. tostring(shown("Luremaster")))
-- a perk not bought, and a game that won't say
perkRank[110289] = 0; advance(31); fire("SKILL_LINES_CHANGED"); advance(1)
check(shown("Master Chef 0/5: 0% extra"), "no Master Chef: no extra dish: " .. tostring(shown("Master Chef")))
C_Traits.GetConfigIDByTreeID = function() return nil end; advance(31); fire("SKILL_LINES_CHANGED"); advance(1)
check(shown("Master Chef: not read yet"), "the tree not given yet")
button("Cook").scripts.OnClick(button("Cook")); advance(1)
check(not ForeverArmouryFishingCooking:IsShown(), "the Cook button hides it again")
-- its own window: moved, the place is kept; its X closes it; it goes when the Fishing window does
button("Cook").scripts.OnClick(button("Cook")); advance(1)
local cf = ForeverArmouryFishingCooking
cf.GetPoint = function() return "TOPLEFT", nil, "TOPLEFT", 50, -60 end
cf.scripts.OnDragStart(cf); cf.scripts.OnDragStop(cf)
check(DB.cookPos and DB.cookPos[1] == "TOPLEFT" and DB.cookPos[3] == 50 and DB.cookPos[4] == -60, "the place it is dragged to is kept")
ForeverArmouryFishingWindow:Hide()
check(not cf:IsShown(), "it goes with the Fishing window")
ForeverArmouryFishingWindow:Show(); fire("SKILL_LINES_CHANGED"); advance(1)
check(cf:IsShown(), "and comes back with it")
""",
})


SCENARIOS.update({
"a lure or a food you can't use yet is passed over": r"""
inv[16] = 900
bags[0][1], bags[0][2], bags[0][3], bags[0][4] = 6533, 6530, 13930, 4593
function GetProfessionInfo() return "Fishing", 1, 60, 75, 0, 0, 356, 0 end      -- Fishing 60: the lure that wants 100 is no use
function UnitLevel() return 20 end                                               -- level 20: the food that wants 35 neither
""" + START + r"""
check(binding == "ForeverArmouryFishingFood" and ForeverArmouryFishingFood.macrotext == "/use item:4593", "the food your level can eat: " .. tostring(ForeverArmouryFishingFood.macrotext))
advance(0.5); buffList = { { name = "Well Fed", expires = GetTime() + 900, tip = "Fishing skill increased by 5." } }; fire("UNIT_AURA", "player"); advance(1.2)
check(binding == "ForeverArmouryFishingLure" and ForeverArmouryFishingLure.macrotext == "/use item:6530\n/use 16", "the lure your skill can use: " .. tostring(ForeverArmouryFishingLure.macrotext))
""",

"a lure that won't go on is left alone after three tries": r"""
inv[16] = 900
bags[0][1] = 6532
buffList = { { name = "Well Fed", expires = 1e9 } }
""" + START + r"""
for try = 1, 3 do
  press("ForeverArmouryFishingLure"); advance(8)
  check(binding == "ForeverArmouryFishingLure", "tried again, " .. try .. ": " .. tostring(binding))
end
press("ForeverArmouryFishingLure"); advance(1)
check(binding == "ForeverArmouryFishingCast", "after three the key goes on to cast: " .. tostring(binding))
check(allSaid():find("didn't go on after 3 tries", 1, true), "and says so")
slash("lure auto"); check(binding == "ForeverArmouryFishingLure", "/fa fishing lure auto tries again")
""",

"a weapon you put on yourself is left in your hands": r"""
inv[16], inv[1] = 110, 200
bags[0][1], bags[0][2], bags[0][3] = 900, 901, 100
""" + START + r"""
slash("gear"); swapEvents()
check(inv[16] == 900 and inv[1] == 901 and DB.worn[16] == 110, "fishing gear on, the mace remembered")
equipFromBag(100, 16); advance(4)      -- not the mace: the staff, by hand
check(inv[1] == 200, "the helm back with it")
check(inv[16] == 100, "the staff you chose stays: " .. tostring(inv[16]))
""",

"gear off: the pole goes on alone": r"""
inv[16], inv[1] = 100, 200
bags[0][1], bags[0][2] = 900, 901
""" + START + r"""
slash("gear off")
equipFromBag(900, 16); advance(4)
check(inv[16] == 900 and inv[1] == 200 and DB.worn == nil, "the hat stays in the bags: " .. tostring(inv[1]))
slash("gear on"); swapEvents()
check(inv[1] == 901, "gear on: it follows at once")
""",

"a session left running is paused at login": r"""
inv[16] = 900; lureOnPole = true
buffList = { { name = "Well Fed", expires = 1e9 } }
ForeverArmouryDB = { parts = { fishing = true }, fishing = { key = "F", v = 2,
  session = { state = "running", elapsed = 50, casts = 3, catches = 2, away = 0, total = 2, fish = {} } } }
""" + START + r"""
advance(20)
check(DB.session.state == "paused" and DB.session.elapsed == 50, "the clock didn't run while you were away: " .. DB.session.elapsed)
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", "x", 7620); advance(1)
check(DB.session.state == "running" and DB.session.casts == 4 and DB.session.elapsed > 50, "the next cast picks it up")
""",
})


def run(body, waterline=False):
    """One scenario; with the Waterline window's file loaded too, or without it (the classic window)."""
    lua = runtime()
    lua.execute(read("test", "fishing_harness.lua"))
    load = lua.eval("function(src, name) local f, e = loadstring(src, name); if not f then error(e) end; return f end")
    fa = lua.eval("{}")
    load(read("ForeverArmoury.lua"), "ForeverArmoury.lua")("ForeverArmoury", fa)
    # the spine alone with this one part: the other parts' files are not loaded, and what it asks of them is a no
    lua.execute("""
      local FA = ForeverArmoury
      FA.Talents = { Forget = function() end, Loaded = function() return false end, Committed = function() end, CommitFailed = function() end }
      FA.Legacy = { Loaded = function() return false end, Committed = function() end, CommitFailed = function() end, Repair = function() return 0, 0 end }
    """)
    if waterline:
        load(read("Data/CatchArt.lua"), "Data/CatchArt.lua")("ForeverArmoury", fa)
        load(read("Waterline.lua"), "Waterline.lua")("ForeverArmoury", fa)
        load(read("Data/Recipes.lua"), "Data/Recipes.lua")("ForeverArmoury", fa)
        load(read("Campfire.lua"), "Campfire.lua")("ForeverArmoury", fa)
    load(read("Fishing.lua"), "Fishing.lua")("ForeverArmoury", fa)
    load(read("Minimap.lua"), "Minimap.lua")("ForeverArmoury", fa)
    lua.execute(body)
    return lua


# The Waterline window, with its file loaded: what it shows and does, and the way back to the classic one.
CATCH = r"""
function catch(id, n)
  channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", nil, 7620); advance(1)
  channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", nil, 7620)
  fishingLoot = true; loot = { { id, n } }; fire("LOOT_READY"); fire("LOOT_CLOSED"); loot = {}
end
function over(f, i) f.scripts.OnEnter(f); return tipText() end
local real = C_Spell.GetSpellName
C_Spell.GetSpellName = function(id) return id == 7620 and "Fishing" or real(id) end
function menuLine(label)
  local m = ForeverArmouryFishingMenu
  for _, r in ipairs(m and m.rows or {}) do if r.shown and r.left.text == label then return r end end
end
function rightClick(f) f.scripts.OnMouseUp(f, "RightButton") end
function pick(label) rightClick(W); local r = menuLine(label); check(r, "the menu has " .. label); r.scripts.OnClick(r); advance(0.6) end
"""
WATER = START + CATCH + "W, M = ForeverArmouryFishingWaterline, ForeverArmouryFishingPorthole\n"
WATERLINE = {
"the window: shown with the pole, the catch by worth, the lure's sun": r"""
inv[16] = 900; lureOnPole = true; prices[13930] = 2000
""" + WATER + r"""
check(W:IsShown() and not ForeverArmouryFishingWindow:IsShown() and not M:IsShown(), "Waterline, not the classic window")
check(shown("F: Cast"), "what the key does next")
check(shown("Nothing caught yet"), "nothing yet")
catch(6358, 3); catch(13930, 1); advance(1)
check(shown("x3") and shown("x1"), "a line a kind")
check(shown("35s"), "the worth: 1500 + 2000")
check(not shown("10:00"), "the sun says how the lure is doing, not a clock")
for _, k in ipairs(kids) do if rawget(k, "data") and k.data.n == 1 and k.data.name == "Filet of Redgill" then first = k end end
for _, k in ipairs(kids) do if rawget(k, "data") and k.data.name == "Oily Blackmouth" then second = k end end
check(first and second and first.y < second.y, "the best earner nearest the top")
check(over(first):find("item:13930", 1, true), "hover: the item's tooltip")
fire("UI_ERROR_MESSAGE", 1, "Your fish got away!"); advance(1)
check(DB.session.away == 1, "a fish got away")
""",
"many kinds: the water gets deeper, and the last line has the rest": r"""
inv[16] = 900
for i = 1, 14 do items[5000 + i] = { "Fish " .. i, "", 7, 0, {} }; prices[5000 + i] = i * 100 end
""" + WATER + r"""
for i = 1, 14 do catch(5000 + i, 1) end
advance(1)
check(W.h == 82 + 16 + 10 * 22, "ten lines deep: " .. tostring(W.h))
check(shown("5 more kinds"), "the rest on the last line")
local last; for _, k in ipairs(kids) do if rawget(k, "data") and k.data.more then last = k end end
check(over(last):find("Fish 5 x1: 5s", 1, true), "and named when hovered: " .. tipText())
""",
"the menu: stop, reset, lure, food, cooking, log, mini": r"""
inv[16] = 900
""" + WATER + r"""
catch(6358, 2); advance(1)
pick("Stop"); check(DB.session.state == "stopped", "stopped")
local casts = DB.session.casts
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", nil, 7620); advance(1)
fire("UI_ERROR_MESSAGE", 1, "Your fish got away!")
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", nil, 7620); advance(1)
check(DB.session.state == "stopped" and DB.session.casts == casts and DB.session.away == 0, "stopped by you: a cast doesn't start it again, and nothing is counted")
pick("Start"); check(DB.session.state == "running", "started")
pick("Lure"); check(DB.lure == "off" and not shown("Lure off"), "the lure out of the key")
pick("Lure"); check(DB.lure == "auto", "and back")
pick("Food"); check(DB.food == "off", "the food out of the key")
pick("Line sound"); check(DB.water == false, "the line's sound off")
pick("Cooking"); check(ForeverArmouryFishingCampfire:IsShown(), "Cooking beside the window")
pick("Log"); check(ForeverArmouryFishingLog:IsShown() and ForeverArmouryFishingLog.parent == W, "the log beside it")
pick("Mini"); check(M:IsShown() and not W:IsShown() and ForeverArmouryFishingCampfire:IsShown(), "the porthole, Cooking as it was")
rightClick(M); local r = menuLine("Full size"); r.scripts.OnClick(r); advance(0.6)
check(W:IsShown() and not M:IsShown(), "the window again")
pick("Reset"); check(next(DB.session.fish) == nil and shown("Nothing caught yet"), "reset")
pick("Close"); check(not W:IsShown() and DB.shown == false, "closed")
slash(""); check(W:IsShown(), "/fa fishing brings it back")
slash("off"); check(not W:IsShown() and not M:IsShown() and not ForeverArmouryFishingWindow:IsShown(), "the part off: no window")
""",
"setting the key: click the sky, press it; Escape leaves it": r"""
ForeverArmouryDB = { parts = { fishing = true }, fishing = { key = "" } }
inv[16] = 900
""" + WATER + r"""
check(shown("Click to set a key"), "asks for one")
local ears, sky
for _, k in ipairs(kids) do if k.kind == "frame" and k.parent == W and k.points[1] and k.points[1][2] == 190 then sky = k end end
local function listening() for _, k in ipairs(kids) do if k.scripts.OnKeyDown then return k end end end
sky.scripts.OnMouseDown(sky); sky.scripts.OnMouseUp(sky, "LeftButton")
ears = listening(); check(ears, "listens")
ears.scripts.OnKeyDown(ears, "LSHIFT"); check(listening(), "a modifier alone is not the key")
ears.scripts.OnKeyDown(ears, "ESCAPE"); check(DB.key == "" and not listening(), "Escape: none set, and it listens no more")
combat = true; sky.scripts.OnMouseDown(sky); sky.scripts.OnMouseUp(sky, "LeftButton")
check(not listening() and lastSaid():find("not in a fight", 1, true), "not in a fight: " .. lastSaid()); combat = false
sky.scripts.OnMouseDown(sky); sky.scripts.OnMouseUp(sky, "LeftButton")
ears = listening(); ears.scripts.OnKeyDown(ears, "G"); advance(0.5)
check(DB.key == "G" and binding and shown("G: Cast"), "the key is G")
""",
"the classic window is a command away, and comes back": r"""
inv[16] = 900
""" + WATER + r"""
catch(6358, 2); advance(1)
slash("look classic"); advance(0.5)
check(DB.look == "classic" and ForeverArmouryFishingWindow:IsShown() and not W:IsShown(), "classic")
check(ForeverArmouryFishingWindow.value.text == "1000c", "with the session's catch")
button("Log").scripts.OnClick(button("Log")); advance(1)
check(ForeverArmouryFishingLog.parent == ForeverArmouryFishingWindow, "its log is its own")
slash("look waterline"); advance(0.5)
check(W:IsShown() and not ForeverArmouryFishingWindow:IsShown(), "Waterline again")
check(ForeverArmouryFishingLog.parent == W, "with the log beside it")
""",
"big fish, clams and pearls each look like themselves": r"""
inv[16] = 900
""" + WATER + r"""
local looks = ForeverArmoury.Waterline.Looks
for id, want in pairs({ [6295] = "fish_33", [13901] = "fish_02", [13907] = "lobster", [13914] = "head_02", [5524] = "clam", [7974] = "clam",
                        [13926] = "pearl_gold", [7971] = "pearl_black", [5498] = "pearl_white", [5500] = "pearl_iridescent", [4611] = "pearl_blue" }) do
  local shape, colour, size = looks(id, false, id == 7971 and 7 or 15)
  check(shape == want, id .. " is drawn as " .. shape)
  check(((want:find("fish_") or want:find("head_") or want == "lobster") and true or false) == (size > 1), id .. "'s size")
  if want:find("pearl") or want:find("_") then check(colour[1] == 1 and colour[2] == 1 and colour[3] == 1, "a pearl and a painted fish keep their own colours") end
end
check(looks(13888, false, 7) == "lobster" and select(3, looks(13888, false, 7)) == 1, "an ordinary one is its usual size")
check(looks(6352, "open") == "crate", "a crate")
-- a fish is painted after its icon; the same kind bloated is the fat one, and neither is a tinted shape
check(looks(13758, false, 7, 8) == "fish_06" and looks(13881, "open", 15, 4) == "fish_06_fat", "a Redgill, and a bloated one")
check(select(3, looks(13758, false, 7, 8)) == 1 and select(3, looks(13887, false, 15, 0)) == 1.5, "a 52 Pound Redgill is the big one")
check(looks(13759, false, 7, 8) ~= looks(13760, false, 7, 8), "a Nightfin and a Sunscale are not one picture")
check(looks(9999001, false, 7, 8) == "fish" or looks(9999001, false, 7, 8) == "slim", "a fish the addon has never heard of is still a fish")
""",
"what never swam is drawn as itself in the water": r"""
inv[16] = 900
items[12359] = { "Thorium Bar", "", 7, 7, {}, 600 }
items[10620] = { "Thorium Ore", "", 7, 7, {}, 250 }
items[13446] = { "Major Healing Potion", "", 0, 1, {}, 250 }
items[9999001] = { "Something New", "", 15, 0, {}, 5 }       -- on no list
items[9999002] = { "Unheard-of Blade", "INVTYPE_WEAPON", 2, 7, {}, 5 }
""" + WATER + r"""
local function swims(shape)
  local n = 0
  for _, k in ipairs(kids) do
    if k.shown and k.parent == W and type(k.texture) == "string" then
      check(not k.texture:find("bubble", 1, true), "no ring in the water")
      if k.texture:match("Textures\\(%w+)$") == shape then n = n + 1 end
    end
  end
  return n
end
for id, shape in pairs({ [12359] = "bar", [10620] = "ore", [13446] = "potion", [9999001] = "sack", [9999002] = "sword" }) do
  catch(id, 1); advance(2)
  check(swims(shape) > 0, items[id][1] .. " is a " .. shape .. " in the water")
end
check(swims("fish") == 0 and swims("slim") == 0, "and none of them a fish")
""",
"the angler: idle, the cast, waiting, reeling in": r"""
inv[16] = 900
""" + WATER + r"""
local stage = ForeverArmoury.Waterline.Stage
for _, c in ipairs({ { "idle", false }, { "cast", true, 0 }, { "cast", true, 0.9 }, { "wait", true, 2 }, { "reel", false, 9, 0.1 }, { "idle", false, 9, 3 },
                     { "cast", true, 0.1, 0.3 }, { "lure", false, nil, nil, "lure" }, { "eat", false, nil, 3, "eat" }, { "wait", true, 2, nil, "eat" } }) do
  local got = stage(c[2], c[3], c[4], c[5]); check(got == c[1], c[1] .. ", not " .. got)
end
local bobber
for _, k in ipairs(kids) do local t = rawget(k, "texture"); if k.parent == W and type(t) == "string" and t:find("bobber", 1, true) then bobber = k end end
local function x() return bobber.points[1][4] end
local function y() return -bobber.points[1][5] end
advance(1); local rest, high = x(), y()
check(rest > 262 and high < 50, "idle: the bobber hangs from the rod: " .. rest .. ", " .. high)
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", nil, 7620); advance(0.25)
check(x() > rest, "the rod swings back first: " .. x())
advance(2); check(not shown("F: Cast") and not shown("Waiting...") and math.abs(x() - 222) < 1 and y() > 76, "then it is in the water: " .. x() .. ", " .. y())
channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", nil, 7620)
fishingLoot = true; loot = { { 6358, 1 } }; fire("LOOT_READY"); fire("LOOT_CLOSED"); loot = {}
advance(0.4); check(x() > 226 and x() < 270 and y() > 70, "reeled along the water: " .. x() .. ", " .. y())
advance(2); check(x() > 262 and y() < 50 and shown("F: Cast"), "and up, ready for the next")
channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", nil, 7620); advance(2)
pick("Mini"); check(M.text.text == "", "and Mini says nothing while the line is out: " .. tostring(M.text.text))
""",
}

# Cooking Buddy (Campfire.lua): a game where recipes cook. needsWindow: only with the Cooking window open; nearFire: a fire
# is there; every extraEvery-th dish is a double one.
CAMP = START + CATCH + r"""
W, C, CM = ForeverArmouryFishingWaterline, ForeverArmouryFishingCampfire, ForeverArmouryFishingCampfireMini
items[13888] = { "Darkclaw Lobster", "", 7, 0, {} }; items[13933] = { "Lobster Stew", "", 0, 0, {} }; items[159] = { "Refreshing Spring Water", "", 0, 0, {} }
items[4603] = { "Raw Spotted Yellowtail", "", 7, 0, {} }; items[6887] = { "Spotted Yellowtail", "", 0, 0, {} }
items[13755] = { "Winter Squid", "", 7, 0, {} }; items[13928] = { "Grilled Squid", "", 0, 0, {} }; items[3713] = { "Soothing Spices", "", 0, 0, {} }
items[4470] = { "Simple Wood", "", 7, 0, {} }; items[279981] = { "Basic Campfire Kit", "", 0, 0, {} }; items[279982] = { "Iron Oven", "", 0, 0, {} }
for id, p in pairs({ [13888] = 1000, [13933] = 2000, [159] = 5, [4603] = 500, [6887] = 300, [13755] = 400, [13928] = 900, [3713] = 20 }) do prices[id] = p end
cookbook = {
  { recipe = 13933, name = "Lobster Stew", learned = true, out = 13933, reagents = { { 13888, 1 }, { 159, 1 } } },
  { recipe = 6887, name = "Spotted Yellowtail", learned = true, out = 6887, reagents = { { 4603, 1 } } },
  { recipe = 13928, name = "Grilled Squid", learned = true, out = 13928, reagents = { { 13755, 1 }, { 3713, 1 } } },
  { recipe = 1229737, name = "Basic Campfire", learned = true, out = 279981, reagents = { { 4470, 1 } } },
}
crafted, windowOpened, needsWindow, nearFire, extraEvery, dishes = {}, 0, false, false, nil, 0
held = {}                                   -- stacks: what the bags hold, by item
local slots = C_Item.GetItemCount
C_Item.GetItemCount = function(id) return held[id] or slots(id) end
function has(id, n) held[id] = n; fire("BAG_UPDATE_DELAYED") end
C_TradeSkillUI.IsNearProfessionSpellFocus = function(p) return p == 5 and nearFire end
C_TradeSkillUI.OpenTradeSkill = function(id) windowOpened = windowOpened + 1; tradeSkill = id; fire("TRADE_SKILL_SHOW"); return true end
C_TradeSkillUI.CraftRecipe = function(id, n)
  crafted[#crafted + 1] = id .. "x" .. n
  if needsWindow and tradeSkill ~= 185 then return end
  local recipe; for _, r in ipairs(cookbook) do if r.recipe == id then recipe = r end end
  if id ~= 1229737 and not nearFire then return end
  local function one(left)
    for _, g in ipairs(recipe.reagents) do if (held[g[1]] or 0) < g[2] then return end end
    casting = { GetTime() * 1000, GetTime() * 1000 + 3000 }
    fire("UNIT_SPELLCAST_START", "player", "guid", id)
    local this = {}; stopCook = function() this.off = true; casting = nil; fire("UNIT_SPELLCAST_INTERRUPTED", "player", "guid", id) end
    C_Timer.After(3, function()
      if this.off then return end
      casting = nil
      fire("UNIT_SPELLCAST_SUCCEEDED", "player", "guid", id)
      for _, g in ipairs(recipe.reagents) do held[g[1]] = held[g[1]] - g[2] end
      if id == 1229737 then held[279981] = (held[279981] or 0) + 1
      else dishes = dishes + 1; held[recipe.out] = (held[recipe.out] or 0) + ((extraEvery and dishes % extraEvery == 0) and 2 or 1) end
      fire("BAG_UPDATE_DELAYED")
      if left > 1 then C_Timer.After(0.1, function() one(left - 1) end) end
    end)
  end
  one(n)
end
held[4471] = 1                             -- Flint and Tinder
-- a kit or the oven used: ten seconds to put up
local function put(spell, item, done)
  casting = { GetTime() * 1000, GetTime() * 1000 + 10000 }
  fire("UNIT_SPELLCAST_START", "player", "guid", spell)
  C_Timer.After(10, function() casting = nil; held[item] = held[item] - 1; done(); fire("UNIT_SPELLCAST_SUCCEEDED", "player", "guid", spell); fire("BAG_UPDATE_DELAYED") end)
end
function light() put(1307227, 279981, function() nearFire = true end) end
function use()                              -- the key, on the secure button
  check(binding == "ForeverArmouryFishingKit", "the key uses an item: " .. tostring(binding))
  local item = _G[binding].macrotext
  press(binding)
  if item == "/use item:279981" then light() elseif item == "/use item:279982" then put(1307226, 279982, function() end) end
  advance(0.3)
end
function readBook() tradeSkill = 185; fire("TRADE_SKILL_SHOW"); advance(0.7); tradeSkill = nil; fire("TRADE_SKILL_CLOSE"); advance(0.3) end
function fished(id, n) catch(id, n); has(id, (held[id] or 0) + n); advance(0.5) end
function poleOff() inv[16] = 100; fire("PLAYER_EQUIPMENT_CHANGED", 16); advance(1) end
function lane(name) for _, l in ipairs(C == nil and {} or kids) do local d = rawget(l, "data"); if type(d) == "table" and d.name == name and d.mats then return l end end end
function click(f) f.scripts.OnMouseDown(f); f.scripts.OnMouseUp(f, "LeftButton"); advance(0.3) end
"""
WATERLINE.update({
"cooking buddy: the key lights a fire, then cooks what pays best, all of it": r"""
inv[16] = 900
""" + CAMP + r"""
readBook(); pick("Cooking")
check(C:IsShown() and W:IsShown() and shown("Nothing to cook yet"), "beside the Fishing window")
fished(13888, 3); fished(4603, 2); has(159, 20); has(4470, 2); advance(1)
check(binding == "ForeverArmouryFishingCast", "with the pole on the key fishes: " .. tostring(binding))
local y = lane("Raw Spotted Yellowtail"); check(y.worth.text == "7s" and y.worth.colour[2] < 0.65 and y.dim == 1, "the yellowtail is worth more raw: its value in red: " .. y.worth.text)
local s = lane("Darkclaw Lobster"); check(s.worth.colour[2] > 0.9, "the stew's isn't")
poleOff()
check(C:IsShown() and not W:IsShown(), "the pole off: the fire stays up alone")
check(binding == "ForeverArmouryFishingCook" and shown("F: Make a campfire kit"), "and the key makes a kit: " .. tostring(binding))
press(binding); advance(1); check(crafted[1] == "1229737x1" and #crafted == 1, "a kit: " .. tostring(crafted[1]))
press(binding); check(#crafted == 1, "a press while it is being made does nothing")
advance(3.5); check(shown("F: Light a fire") and not nearFire, "then lights it")
local cooling = true
C_Item.GetItemCooldown = function(id) if cooling and id == 279981 then return GetTime(), 300, 1 end return 0, 0, 1 end
fire("BAG_UPDATE_DELAYED"); advance(1); check(binding == nil and not shown("F: Light a fire"), "a kit that is cooling down is not used: " .. tostring(binding))
cooling = false; fire("BAG_UPDATE_DELAYED"); advance(1); check(binding == "ForeverArmouryFishingKit", "and is when it is ready")
use(); advance(11); check(nearFire and held[279981] == 0 and shown("F: Cook"), "then cooks")
press(binding); advance(1); check(crafted[2] == "13933x3", "all the lobster: " .. tostring(crafted[2]))
advance(6); check(DB.session.cooked["Darkclaw Lobster"] == 2 and lane("Darkclaw Lobster").count.text == "x1", "two done, one to go")
advance(5); check(DB.session.cooks == 3 and shown("Done"), "all three")
check(binding == nil and held[4603] == 2, "nothing else pays: the key is free, the yellowtail left raw")
advance(14); check(not C:IsShown(), "and the window goes by itself")
""",
"cooking buddy: a click on a fish cooks all of it, as far as the materials go": r"""
inv[16] = 100
""" + CAMP + r"""
inv[16] = 900; fire("PLAYER_EQUIPMENT_CHANGED", 16); advance(1); readBook(); pick("Cooking")
fished(13888, 5); fished(4603, 4); fished(13755, 6); has(159, 2); nearFire = true; advance(1)
local lob, squid = lane("Darkclaw Lobster"), lane("Winter Squid")
check(lob.need.text == 3 and lob.mat.shown and lob.mat.texture == "icon159" and lob.dim == 0.5 and lob.worth.text == "1.3g", "three waters short, faint, and its value still there: " .. lob.worth.text)
check(squid.need.text == 6 and squid.dim == 0.5 and squid.worth.text == "69s", "no spices at all: " .. squid.worth.text)
local tip = over(lane("Darkclaw Lobster"))
check(tip:find("Refreshing Spring Water: 2 / 5", 1, true) and tip:find("Lobster Stew\nDarkclaw Lobster: 5", 1, true) == 1 and not tip:find("Sold raw", 1, true), "have and need on the tooltip: " .. tip)
local sky; for _, k in ipairs(kids) do if k.kind == "frame" and k.parent == C and k.w == 118 then sky = k end end
tip = over(sky); check(tip:find("Still needed", 1, true) and tip:find("Refreshing Spring Water: x3", 1, true) and tip:find("Soothing Spices: x6", 1, true), "what to buy: " .. tip)
click(lane("Winter Squid")); check(#crafted == 0 and lastSaid():find("Grilled Squid needs Soothing Spices x6, and you have 0", 1, true), "a click says what is missing: " .. lastSaid())
click(lane("Raw Spotted Yellowtail")); check(crafted[1] == "6887x4", "a kind that doesn't pay is cooked when clicked: " .. tostring(crafted[1]))
click(lane("Darkclaw Lobster")); check(#crafted == 1, "one at a time")
advance(14); check(DB.session.cooked["Raw Spotted Yellowtail"] == 4, "all four")
click(lane("Darkclaw Lobster")); check(crafted[2] == "13933x2", "as many as there is water for: " .. tostring(crafted[2]))
advance(8); check(lane("Darkclaw Lobster").count.text == "x3", "three left")
has(159, 9); advance(1); check(not lane("Darkclaw Lobster").mat.shown and lane("Darkclaw Lobster").need.text == "" and lane("Darkclaw Lobster").dim == 1, "bought: nothing missing")
-- dragging is not a click
local l = lane("Darkclaw Lobster"); l.scripts.OnMouseDown(l); l.scripts.OnDragStart(l); l.scripts.OnDragStop(l); l.scripts.OnMouseUp(l, "LeftButton"); advance(0.3)
check(#crafted == 2 and DB.campPos, "a drag moves it and cooks nothing")
""",
"cooking buddy: the fish that was clicked is the one cooked once the fire is lit": r"""
inv[16] = 900
""" + CAMP + r"""
readBook(); pick("Cooking"); fished(13888, 2); fished(4603, 3); has(159, 9); has(4470, 1); advance(1)
click(lane("Raw Spotted Yellowtail")); check(crafted[1] == "1229737x1", "the kit first")
advance(4); poleOff(); use(); advance(11); press(binding); check(crafted[2] == "6887x3", "then the kind that was picked: " .. tostring(crafted[2]))
advance(1.5); stopCook(); advance(1.5)
check((DB.session.cooked or {})["Raw Spotted Yellowtail"] == nil, "a cook broken off cooks nothing")
press(binding); check(crafted[3] == "13933x2", "and the key goes back to what pays: " .. tostring(crafted[3]))
""",
"cooking buddy: Master Chef's extra dishes are counted": r"""
inv[16] = 900
""" + CAMP + r"""
extraEvery = 2; nearFire = true
readBook(); pick("Cooking"); fished(13888, 4); has(159, 9); has(13933, 7); poleOff(); press(binding); advance(16)
check(DB.session.cooks == 4 and DB.session.extras == 2, "two extra in four: " .. tostring(DB.session.extras))
""",
"cooking buddy: what else the bags hold is cooked too, after the catch": r"""
inv[16] = 900
""" + CAMP + r"""
items[2672] = { "Stringy Wolf Meat", "", 7, 0, {} }; items[2680] = { "Spiced Wolf Meat", "", 0, 0, {} }; items[2678] = { "Mild Spices", "", 0, 0, {} }
prices[2672], prices[2680], prices[2678] = 100, 900, 5
cookbook[#cookbook + 1] = { recipe = 2539, name = "Spiced Wolf Meat", learned = true, out = 2680, reagents = { { 2678, 1 }, { 2672, 1 } } }
nearFire = true; readBook(); pick("Cooking")
has(2678, 9); has(4470, 5); advance(1); check(shown("Nothing to cook yet"), "spices and wood are nothing to cook")
has(2672, 4); fished(13888, 2); has(159, 9); advance(1)
local wolf, lob = lane("Stringy Wolf Meat"), lane("Darkclaw Lobster")
check(wolf and wolf.count.text == "x4" and wolf.dish.on, "the meat hangs there too")
check(lob.data.caught and not wolf.data.caught, "and is no catch")
poleOff(); press(binding); advance(1); check(crafted[1] == "13933x2", "the catch first: " .. tostring(crafted[1]))
advance(8); press(binding); advance(1); check(crafted[2] == "2539x4", "then the rest: " .. tostring(crafted[2]))
advance(6); check(lane("Stringy Wolf Meat").count.text == "x2" and lane("Stringy Wolf Meat").data.n == 4, "two of four done")
advance(8); check(DB.session.cooked["Stringy Wolf Meat"] == 4 and shown("Done"), "all of it")
advance(14); check(not C:IsShown(), "and away")
has(2672, 6); poleOff(); advance(3); check(not C:IsShown() and binding == nil, "meat in the bags alone doesn't bring the window up")
""",
"cooking buddy: fish caught another day is there after a reset": r"""
inv[16] = 100
""" + CAMP + r"""
nearFire = true; held[13888] = 5; held[159] = 9; readBook()
ForeverArmoury.Fishing.Toggle("cook"); advance(1)
check(C:IsShown() and lane("Darkclaw Lobster").count.text == "x5", "opened without a pole or a session")
click(lane("Darkclaw Lobster")); check(crafted[1] == "13933x5", "and cooked: " .. tostring(crafted[1]))
""",
"cooking buddy: a fish without a recipe says where to learn it": r"""
inv[16] = 900; UnitFactionGroup = function() return "Horde" end; GetRealZoneText = function() return "Thunder Bluff" end
""" + CAMP + r"""
items[6308] = { "Raw Bristle Whisker Catfish", "", 7, 0, {} }; items[4593] = { "Bristle Whisker Catfish", "", 0, 0, {} }; prices[6308], prices[4593] = 100, 700
nearFire = true; fished(6308, 4); pick("Cooking"); check(not lane("Raw Bristle Whisker Catfish"), "not before the recipes are read")
readBook(); fished(13888, 2); has(159, 9); advance(1)
local cat = lane("Raw Bristle Whisker Catfish")
check(cat and cat.worth.text == "36s" and cat.dim == 0.38 and cat.icon.texture == "icon4593" and not cat.dish.on, "faint, with the dish")
local tip = over(cat)
check(tip:find("You don't know this recipe", 1, true) and tip:find("Cooking skill: 100", 1, true), "what it takes: " .. tip)
check(tip:find("Naal Mistrunner: Thunder Bluff", 1, true) and tip:find("Kilxx: The Barrens", 1, true) and not tip:find("Stormwind", 1, true), "your side's sellers: " .. tip)
check(tip:find("Naal", 1, true) < tip:find("Kilxx", 1, true) and not tip:find("item ", 1, true), "the ones here first")
click(cat); check(#crafted == 0, "a click on it cooks nothing")
fire("NEW_RECIPE_LEARNED", 7755); advance(1)
cat = lane("Raw Bristle Whisker Catfish"); check(cat.dim == 1 and cat.dish.on, "learned: " .. tostring(cat.worth.text))
click(cat); check(crafted[1] == "7755x4", "and cooked: " .. tostring(crafted[1]))
""",
"cooking buddy: every character has recipes of their own": r"""
inv[16] = 900; me = "Anna"; UnitName = function() return me end; GetRealmName = function() return "Realm" end
""" + CAMP + r"""
readBook(); local n = #DB.cookbook; check(n > 0 and DB.cookbookOf == "Anna-Realm", "Anna's")
me = "Bert"; fire("PLAYER_ENTERING_WORLD"); advance(2); check(DB.cookbook == nil, "Bert has none read")
me = "Anna"; fire("PLAYER_ENTERING_WORLD"); advance(2); check(DB.cookbook and #DB.cookbook == n, "and Anna's are still there")
""",
"the angler holds up the first of a kind, and the most valuable yet": r"""
inv[16] = 900
""" + CAMP + r"""
local function prize() for _, k in ipairs(kids) do if k.parent == W and k.layer == "BORDER" and k.sub == 5 and rawget(k, "texture") then return k end end end
local P0 = prize(); check(P0 and not P0.shown, "nothing to show")
-- the line comes in with a catch, and goes out again straight away
local function cast() channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", nil, 7620); advance(0.1) end
local function land(id) channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", nil, 7620); catch(id, 1) end
cast(); advance(3); land(4603); advance(0.5); check(not P0.shown, "still reeling in")
advance(1.2); check(P0.shown, "then held up")
cast(); advance(0.5); check(not P0.shown, "down for the cast")
advance(1.2); check(P0.shown, "and up again while the line is out"); advance(4); check(not P0.shown, "for a moment")
land(4603); advance(2); check(not P0.shown, "the second is just a fish")
cast(); advance(2); land(13888); advance(2); check(P0.shown and DB.trophies.bestID == 13888, "a new kind")
advance(4); prices[4603] = 5000; cast(); advance(2); land(4603); advance(2); check(P0.shown and DB.trophies.best == 5000, "worth more than any before")
advance(4); ForeverArmouryDB.fishing.session.fish = {}; cast(); advance(2); land(13888); advance(2); check(not P0.shown, "a reset doesn't make them new")
""",
"the two windows on one spot: one of them is wholly in front, the one shown or clicked last": r"""
inv[16] = 900
""" + CAMP + r"""
readBook(); fished(13888, 3); fished(4603, 2); has(159, 9); pick("Cooking"); advance(1)
local function inside(k, f) while k do if k == f then return true end k = rawget(k, "parent") end end
local function span(f)
  local lo, hi = 1e9, 0
  for _, k in ipairs(kids) do if k.kind == "frame" and inside(k, f) then lo, hi = math.min(lo, k:GetFrameLevel()), math.max(hi, k:GetFrameLevel()) end end
  return lo, hi
end
local function front(a, b, why) local lo, hi = span(a); local _, under = span(b); check(lo > under, why .. ": from " .. lo .. ", the other up to " .. under); check(hi < 1000, "no climbing") end
front(C, W, "Cooking, opened last")
W.scripts.OnMouseDown(W); front(W, C, "Fishing, clicked")
local l = lane("Darkclaw Lobster"); l.scripts.OnMouseDown(l); front(C, W, "Cooking, a skewer clicked")
for _ = 1, 50 do W.scripts.OnMouseDown(W); C.scripts.OnMouseDown(C) end; front(C, W, "over and over")
has(279981, 1); advance(1); l.scripts.OnEnter(l)
local cover = ForeverArmouryFishingKitClick; local _, under = span(W); local lo = span(C)
local x; for _, k in ipairs(kids) do if k.kind == "frame" and k.parent == C and k.w == 22 then x = k end end
check(cover.shown and cover:GetFrameLevel() > l:GetFrameLevel() and cover:GetFrameLevel() < x:GetFrameLevel(), "the secure button over the skewers and under the X: " .. cover:GetFrameLevel())
W.scripts.OnMouseDown(W); local top = span(W); check(not cover.shown or cover:GetFrameLevel() < top, "and never over the window in front")
""",
"cooking buddy: beside the game's Cooking page while it is open": r"""
inv[16] = 100; inv[17] = nil
UIParent.GetWidth = function() return 1400 end
""" + CAMP + r"""
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame", UIParent); ProfessionsFrame:Hide()
local page = CreateFrame("Frame", nil, ProfessionsFrame); ProfessionsFrame.CraftingPage = page
page.IsVisible = function() return ProfessionsFrame.shown and page.shown end
local tab = CreateFrame("Frame", nil, ProfessionsFrame); tab.GetWidth = function() return 50 end; ProfessionsFrame.ProfessionsOverviewTab = tab
local left = 16
ProfessionsFrame.GetLeft = function() return left end; ProfessionsFrame.GetRight = function() return left + 673 end; ProfessionsFrame.GetTop = function() return 600 end
C.GetWidth = function() return 320 end
function open(id) tradeSkill = id; ProfessionsFrame:Show(); fire("TRADE_SKILL_SHOW"); advance(0.7) end
function shut() ProfessionsFrame:Hide(); tradeSkill = nil; fire("TRADE_SKILL_CLOSE"); advance(0.3) end
local function at() local p = C.points[1]; return p[2] == ProfessionsFrame and p[4] or nil end
check(not C:IsShown(), "away"); open(185)
check(C:IsShown() and at() == 56 and C.points[1][5] == 0, "beside it, past the tabs: " .. tostring(at()))
shut(); check(not C:IsShown() and at() == nil, "and away with it")
open(164); check(not C:IsShown(), "not for another profession"); shut()
left = 700; open(185); check(at() == -673 - 6 - 320, "no room at the right: the left: " .. tostring(at())); left = 16; shut()
open(185); page:Hide(); page.scripts.OnHide(page); advance(0.1); check(not C:IsShown(), "another tab of the window"); page:Show(); advance(0.1); check(C:IsShown(), "and back")
local x; for _, k in ipairs(kids) do if k.kind == "frame" and k.parent == C and k.w == 22 and k.scripts.OnClick then x = k end end
x.scripts.OnClick(x); advance(0.3); check(not C:IsShown(), "closed there"); shut(); open(185); check(C:IsShown(), "until the page is opened again")
C.GetLeft = function() return 900 end; C.GetTop = function() return 300 end
C.scripts.OnDragStop(C); check(at() == 900 - 689 and C.points[1][5] == -300 and not DB.campPos, "dragged: kept from the page"); shut(); open(185); check(at() == 211, "the next time too")
C.GetLeft = function() return 750 end; C.GetTop = function() return 590 end; C.scripts.OnDragStop(C); check(at() == 56 and not DB.campPage, "let go near its place: back there")
local grow; for _, k in ipairs(kids) do if k.kind == "frame" and k.w == 22 and k.scripts.OnClick and k.points[1][4] ~= -3 then if k.parent == C then k.scripts.OnClick(k); advance(0.3) elseif k.parent == CM then grow = k end end end
check(CM:IsShown() and not C:IsShown() and CM.points[1][2] == ProfessionsFrame, "small at the page"); grow.scripts.OnClick(grow); advance(0.3); check(C:IsShown() and at() == 56, "and full")
pick("On the Cooking page", C); check(not C:IsShown() and DB.cookPage == false, "turned off"); shut(); open(185); check(not C:IsShown(), "for good")
ForeverArmoury.Fishing.Toggle("cook"); advance(0.3); check(C:IsShown() and not at(), "opened all the same, in its own place"); ForeverArmoury.Fishing.Toggle("cook"); advance(0.3)
DB.cookPage = nil; DB.cookShown = false; shut()
-- a window that was up anyway goes back to its own place
inv[16] = 900; fire("PLAYER_EQUIPMENT_CHANGED", 16); advance(1); pick("Cooking"); check(C:IsShown() and not at(), "beside the Fishing window")
open(185); check(at() == 56, "at the page"); shut(); check(C:IsShown() and not at(), "and back beside the Fishing window")
C_TradeSkillUI.IsTradeSkillLinked = function() return true end; local n = #DB.cookbook; cookbook = { cookbook[1] }; open(185)
check(not at() and #DB.cookbook == n, "somebody else's Cooking is left alone")
""",
"the button beside the X: full or Mini, each window by itself": r"""
inv[16] = 900
""" + CAMP + r"""
M = ForeverArmouryFishingPorthole; nearFire = true; readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); advance(1)
-- the button of a window that isn't its X: beside it, or in a porthole's other corner
local function size(f) for _, k in ipairs(kids) do if k.kind == "frame" and k.parent == f and k.w == 22 and k.scripts.OnClick and k.points[1][4] ~= -3 then k.scripts.OnClick(k); advance(0.4) return end end error("no button") end
size(W); check(M:IsShown() and not W:IsShown() and C:IsShown() and not CM:IsShown(), "Fishing small, Cooking as it was")
size(C); check(CM:IsShown() and not C:IsShown() and M:IsShown(), "both small")
check(CM.points[1][2] == M, "side by side, not on one spot")
size(M); check(W:IsShown() and not M:IsShown() and CM:IsShown(), "Fishing full again")
poleOff(); check(CM:IsShown() and not M:IsShown() and not W:IsShown(), "the pole off: Cooking stays small")
size(CM); check(C:IsShown() and not CM:IsShown() and DB.campMini == false, "and full")
DB.shown = true; ForeverArmoury.Fishing.Toggle("fishing"); advance(0.4); check(W:IsShown(), "Fishing without a pole")
size(W); check(M:IsShown(), "small without one too"); size(M); check(W:IsShown(), "and back")
""",
"the angler wears your fishing hat and boots, at the water and at the fire": r"""
inv[16] = 900; inv[1] = 200; inv[8] = nil
items[19969] = { "Nat Pagle's Extreme Anglin' Boots", "INVTYPE_FEET", 4, 1, { "Equip: Increased Fishing +5." } }
items[903901] = { "Plain Boots", "INVTYPE_FEET", 4, 1, {} }
""" + CAMP + r"""
DB.gear = false
local function parts(f, name) local n = 0; for _, k in ipairs(kids) do local t = k.parent == f and rawget(k, "texture"); if t and t:find("\\" .. name .. "$") and k.shown then n = n + 1 end end return n end
nearFire = true; readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); advance(1)
check(parts(W, "hat") == 0 and parts(W, "boot") == 0, "a helm and bare feet: neither")
inv[1] = 901; advance(0.2); check(parts(W, "hat") == 1 and parts(W, "boot") == 0 and parts(C, "hat") == 1, "the hat, in both windows")
inv[8] = 19969; advance(0.2); check(parts(W, "boot") == 2 and parts(C, "boot") == 2, "and both boots")
inv[1], inv[8] = 200, 903901; advance(0.2); check(parts(W, "hat") == 0 and parts(W, "boot") == 0 and parts(C, "boot") == 0, "off again")
inv[1] = 901; pick("Mini"); check(parts(ForeverArmouryFishingPorthole, "hat") == 1, "in Mini too")
""",
"cooking buddy: he and the fire stand on the beach, not in the sea": r"""
inv[16] = 900
""" + CAMP + r"""
readBook(); pick("Cooking"); advance(1)
local sea, beach
for _, k in ipairs(kids) do
  local t = k.parent == C and rawget(k, "texture")
  if t and t:find("plank", 1, true) and k.points[1] and k.points[1][1] == "TOPLEFT" and k.points[1][2] == 0 then
    if k.layer == "BACKGROUND" then sea = k elseif k.sub == -8 then beach = k end
  end
end
check(sea and beach, "both are there")
check(-beach.points[1][3] <= 82 - 4 and -beach.points[2][5] >= 87, "solid ground from behind his feet down to the coals: " .. beach.points[1][3] .. " to " .. beach.points[2][5])
check(-sea.points[1][3] < -beach.points[1][3] - 8, "the sea behind it")
""",
"the cook's stick is Cookie's Stirring Rod while you have it equipped": r"""
inv[16] = 900
items[5198] = { "Cookie's Stirring Rod", "INVTYPE_RANGEDRIGHT", 2, 19, {} }
items[905198] = { "Plain Wand", "INVTYPE_RANGEDRIGHT", 2, 19, {} }
""" + CAMP + r"""
DB.gear = false
local rod
for _, k in ipairs(kids) do local t = k.parent == C and rawget(k, "texture"); if t and t:find("\\rod$") then rod = k end end
nearFire = true; readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); advance(1)
check(rod and not rod.shown, "not without it")
check(shown("0:06"), "two cooks of 3 s")
inv[18] = 905198; advance(0.2); check(not rod.shown, "nor with another wand")
inv[18] = 5198; advance(0.2); check(rod.shown, "by the fire")
fire("PLAYER_EQUIPMENT_CHANGED", 18); advance(1); check(shown("0:05"), "a quarter less with it: 4.5 s")
press("ForeverArmouryFishingCook"); advance(1); check(rod.shown, "and while he cooks")
inv[18] = nil; advance(0.2); check(not rod.shown, "put away")
""",
"waterline, Mini: the lure's icon is below the angler": WATER + r"""
pick("Mini"); advance(1)
local i, jetty = M.icon.points[1], 0
for _, k in ipairs(kids) do
  local t, p = k.parent == M and rawget(k, "texture"), rawget(k, "points")
  if t and tostring(t):find("\\plank$") and p and p[1] then jetty = math.max(jetty, -p[1][3]) end
end
check(jetty > 0 and 64 - i[5] - 9 > jetty + 5, "the jetty at " .. jetty .. ", the icon from " .. (64 - i[5] - 9))
""",
"cooking buddy, Mini: the icon is below the camp": r"""
inv[16] = 900
""" + CAMP + r"""
nearFire = true; readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); advance(1)
DB.campMini = true; fire("PLAYER_EQUIPMENT_CHANGED", 16); advance(1)
local M, lowest, top = ForeverArmouryFishingCampfireMini, 0, nil
for _, k in ipairs(kids) do
  local t, p = k.parent == M and rawget(k, "texture"), rawget(k, "points")
  if t and tostring(t):find("\\flame$") and k.shown and p and p[1] then lowest = math.max(lowest, -p[1][5]) end
end
local i = M.go.icon.points[1]
top = 64 - i[5] - (M.go.icon.h or 18) / 2 - 2
check(lowest > 0 and top > lowest + 4, "the fire down to " .. lowest .. ", the icon from " .. top)
""",
"the angler's pole looks like the one you have on": "inv[16] = 900\n" + WATER + r"""
DB.gear = false
local own, plain
for _, k in ipairs(kids) do if k.parent == W and k.w == 46 and k.h == 11.5 then own = k end end
check(own, "there is one to show"); if not own then return end
inv[16] = 900; advance(0.2); check(not own.shown, "a plain pole is the plain line")
for id, look in pairs({ [6366] = "darkwood", [6367] = "iron", [19022] = "pagle", [19970] = "arcanite" }) do
  items[id] = items[id] or { look, "INVTYPE_2HWEAPON", 2, 20, {} }
  inv[16] = id; advance(0.2); check(own.shown and own.texture:find("pole_" .. look, 1, true), look .. ": " .. tostring(own.texture))
end
inv[16] = 900; advance(0.2); check(not own.shown, "and plain again")
""",
"cooking buddy: only the icon takes the click, the rest of the window is to drag it by": r"""
inv[16] = 900
""" + CAMP + r"""
nearFire = true; readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); poleOff(); advance(1)
local sky, hit, mini
for _, k in ipairs(kids) do
  if k.kind == "frame" then
    if k.parent == C and k.w and k.w > 118 and k.points[1] and k.points[1][2] == 118 then sky = k end
    if k.w == 28 and k.h == 28 then hit = k elseif k.w == 22 and k.h == 22 and k.parent == CM then mini = k end
  end
end
check(sky and hit and mini, "the sky, the icon and Mini's icon")
click(sky); click(CM); check(#crafted == 0, "a click beside it cooks nothing")
local moved = 0; C.StartMoving = function() moved = moved + 1 end
for _, part in ipairs({ sky, hit }) do part.scripts.OnMouseDown(part); part.scripts.OnDragStart(part); part.scripts.OnMouseUp(part, "LeftButton") end
check(moved == 2 and #crafted == 0, "both drag the window, and a drag is no click: " .. moved)
check(hit.shown and over(sky):find("Click the icon", 1, true), "the sky says where: " .. tipText())
click(hit); check(#crafted == 1, "the icon cooks: " .. #crafted)
""",
"the menu stays open on what is on or off, and shows the change": "inv[16] = 900\n" + WATER + r"""
local away
local function hit(label) local r = menuLine(label); check(r, "the menu has " .. label); r.scripts.OnClick(r) end
local function says(label) return menuLine(label).right:GetText() end
rightClick(W); away = ForeverArmouryFishingMenu.parent; check(away:IsShown(), "open")
for _, label in ipairs({ "Lure", "Food", "Splash", "Line sound", "On the Cooking page", "Cooking", "Log" }) do
  local was = says(label); hit(label); advance(0.5)
  check(away:IsShown() and says(label) ~= was and (says(label) == "on" or says(label) == "off"), label .. " changed and the menu is still there: " .. was .. " to " .. tostring(says(label)))
  hit(label); advance(0.5); check(away:IsShown() and says(label) == was, label .. " and back")
end
hit("Reset"); check(not away:IsShown(), "a thing it does closes it")
""",
"the menu, with only the Cooking window there": r"""
inv[16] = 900
""" + CAMP + r"""
nearFire = true; readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); poleOff(); advance(1)
W:Hide(); DB.shown = false; advance(0.6)
if C:IsShown() and not W:IsShown() then
  rightClick(C); check(menuLine("Cooking").right:GetText() == "on", "Cooking is there, so it is on")
  menuLine("Cooking").scripts.OnClick(menuLine("Cooking")); advance(1)
  check(not C:IsShown() and menuLine("Cooking").right:GetText() == "off" and ForeverArmouryFishingMenu.parent:IsShown(), "off, and the menu is still there")
  menuLine("Cooking").scripts.OnClick(menuLine("Cooking")); advance(1)
  check(C:IsShown() and menuLine("Cooking").right:GetText() == "on", "and on again")
else error("the scene isn't set: " .. tostring(C:IsShown()) .. tostring(W:IsShown())) end
""",
"cooking buddy: at a vendor the button buys what a line is short of, from the top": r"""
inv[16] = 900
""" + CAMP + r"""
cookbook[#cookbook + 1] = { recipe = 6887001, name = "Spiced Yellowtail", learned = true, out = 6887001, reagents = { { 4603, 1 }, { 3713, 1 } } }
table.remove(cookbook, 2)
items[6887001] = { "Spiced Yellowtail", "", 0, 0, {} }; prices[6887001] = 900
nearFire = true; readBook(); pick("Cooking"); fished(13888, 7); fished(13755, 4); fished(4603, 3); has(159, 0); has(3713, 1); poleOff(); advance(1)
local bought, money, arrives = {}, 100000, true
local goods = { { 2880, 100, 1, -1 }, { 159, 25, 5, -1 }, { 3713, 40, 1, -1 } }
GetMoney = function() return money end
GetMerchantNumItems = function() return #goods end
GetMerchantItemID = function(i) return goods[i] and goods[i][1] end
GetMerchantItemMaxStack = function() return 5 end
C_MerchantFrame = { GetItemInfo = function(i) local g = goods[i]; return { name = "x", price = g[2], stackCount = g[3], numAvailable = g[4], isPurchasable = not g.shut, hasExtendedCost = g.tokens or false } end }
BuyMerchantItem = function(i, n)
  local id = goods[i][1]; bought[#bought + 1] = id .. "x" .. n; money = money - n / goods[i][3] * goods[i][2]
  if arrives then C_Timer.After(0.4, function() has(id, (held[id] or 0) + n) end) end
end
local function log() local s = table.concat(bought, " "); bought = {}; return s end
check(binding == "ForeverArmouryFishingCook" and shown("F: Cook"), "away from a vendor: cook")
fire("MERCHANT_SHOW"); advance(0.2)
check(shown("F: Buy x10") and binding == "ForeverArmouryFishingCook", "the lobsters' water, in fives")
press(binding); check(log() == "159x5 159x5", "ten for seven, a stack at a time")
check(shown("F: Buy x3"), "on the way: the next line at once, with the spice already there taken off")
press(binding); check(log() == "3713x3", "the squid's")
check(shown("F: Buy x3"), "the yellowtail shares the spice, and needs its own")
advance(1); press(binding); check(log() == "3713x3", "and gets it")
advance(1); check(held[159] == 10 and held[3713] == 7 and shown("F: Cook"), "all there: cook")
press(binding); advance(0.2); check(log() == "" and #crafted == 1, "nothing more is bought")
stopCook(); has(3713, 0); has(159, 0); advance(2)
click(lane("Winter Squid")); check(log() == "3713x4", "a click on a line buys for that one"); advance(1)
has(3713, 0); money = 85; advance(1); fire("MERCHANT_UPDATE"); click(lane("Winter Squid")); check(log() == "3713x2", "what the money is enough for")
advance(1); has(3713, 0); has(159, 0); money = 100000; arrives = false; advance(1)
click(lane("Winter Squid")); click(lane("Winter Squid")); check(log() == "3713x4", "two clicks buy it once"); advance(3.5)
click(lane("Winter Squid")); check(log() == "3713x4", "what never came can be bought again"); advance(3.5)
goods[2][4], goods[3][4] = 1, 0; fire("MERCHANT_UPDATE"); check(shown("F: Buy x5"), "no more than the vendor has")
fire("MERCHANT_CLOSED"); advance(0.3); check(not shown("Buy"), "away from the vendor again")
-- wares that aren't sold for money, or not to you, are not bought
advance(3.5); has(159, 0); has(3713, 0)
goods = { { 159, 25, 5, -1, tokens = true }, { 3713, 40, 1, -1, shut = true } }
fire("MERCHANT_SHOW"); advance(0.3)
check(not shown("Buy"), "nothing here to buy with money")
click(lane("Winter Squid")); press("ForeverArmouryFishingCook"); check(log() == "", "and nothing is bought")
-- the vendor's list changed since it was read: the ware now in that place is not bought for the one that was
goods = { { 2880, 100, 1, -1 }, { 159, 25, 5, -1 }, { 3713, 40, 1, -1 } }
fire("MERCHANT_UPDATE"); advance(0.3); check(shown("Buy"), "sold for money again")
goods[2], goods[3] = goods[3], goods[2]
click(lane("Winter Squid")); check(log() == "", "another ware in its place is not bought")
""",
"the water moves a little every frame, and nothing in it jumps": r"""
inv[16] = 900; math.randomseed(4); bags[0][1] = 6532
""" + WATER + r"""
catch(6358, 3); advance(3)
local rings = {}; for i, k in ipairs(kids) do if k.parent == W and tostring(rawget(k, "texture")):find("ripple") then rings[#rings + 1] = k end end
local function where()
  local at = {}
  for i, k in ipairs(kids) do
    if k.parent == W and k.shown and k.alpha > 0.2 then
      if k.kind == "line" and rawget(k, "from") then at[i] = { k.from[1], k.from[2] }; at[-i] = { k.to[1], k.to[2] }
      elseif k.kind == "texture" and #k.points == 1 and k.points[1].n == 5 then at[i] = { k.points[1][4], k.points[1][5] } end
    end
  end
  return at
end
-- at 240 frames a second even the throw moves the rod's tip no more than this: what is more is a jump
local last, size = where(), {}
local function play(sec, what)
  for i = 1, sec * 240 do
    advance(1 / 240, 1 / 240)
    local at, moved = where(), false
    for k, p in pairs(at) do
      local q = last[k]
      local d = q and math.sqrt((p[1] - q[1]) ^ 2 + (p[2] - q[2]) ^ 2) or 0
      if d > 0 then moved = true; check(kids[math.abs(k)].snap == false, "not held to whole pixels: " .. tostring(kids[math.abs(k)].texture)) end
      check(d < 5.6, what .. ": a jump of " .. d .. " " .. tostring(kids[math.abs(k)].texture))
    end
    check(moved, what .. ": a frame like the one before")
    for j, r in ipairs(rings) do
      local by = r.shown and size[j] and r.w - size[j] or 0
      check(math.abs(by) < 1 or by < -15, what .. ": a ring spreads, and begins again: " .. by)
      size[j] = r.shown and r.w or nil
    end
    last = at
  end
end
local function cast(sec) channel = "Fishing"; fire("UNIT_SPELLCAST_CHANNEL_START", "player", nil, 7620); play(sec, "cast") end
local function pull(sec) channel = nil; fire("UNIT_SPELLCAST_CHANNEL_STOP", "player", nil, 7620); play(sec, "reel") end
play(3, "idle"); cast(3); pull(2); cast(2); pull(0.3); cast(0.5); pull(2)
press("ForeverArmouryFishingLure"); play(3, "lure")
buffList = { { name = "Food", expires = GetTime() + 30 } }; fire("UNIT_AURA", "player"); play(5, "a meal")
buffList = {}; fire("UNIT_AURA", "player"); play(3, "up again")
""",
"the camp moves a little every frame, and nothing in it jumps": r"""
inv[16] = 900; math.randomseed(4)
""" + CAMP + r"""
nearFire = true; readBook(); pick("Cooking"); fished(13888, 3); has(159, 20); poleOff(); advance(2)
local function where()
  local at = {}
  for i, k in ipairs(kids) do
    local spark = k.kind == "texture" and k.w == k.h and (k.w or 9) < 2.5
    if k.parent == C and k.shown and k.alpha > 0.2 and not spark then
      if k.kind == "line" and rawget(k, "from") then at[i] = { k.from[1], k.from[2] }; at[-i] = { k.to[1], k.to[2] }
      elseif k.kind == "texture" and #k.points == 1 and k.points[1].n == 5 then at[i] = { k.points[1][4], k.points[1][5] } end
    end
  end
  return at
end
press(binding)
local last, most = where(), 0
for i = 1, 60 * 14 do
  advance(1 / 60, 1 / 60)
  local at, moved = where(), false
  for k, p in pairs(at) do
    local q = last[k]
    local d = q and math.sqrt((p[1] - q[1]) ^ 2 + (p[2] - q[2]) ^ 2) or 0
    if d > 0 then moved = true; check(kids[math.abs(k)].snap == false, "not held to whole pixels: " .. tostring(kids[math.abs(k)].texture)) end
    most = math.max(most, d)
  end
  check(moved, "a frame like the one before: " .. i)
  last = at
end
check(DB.session.cooks == 3 and shown("Done"), "through lighting up, three cooks and a meal")
check(most < 2.5, "a jump of " .. most)
""",
"cook everything: what is worth more raw is cooked too": r"""
inv[16] = 900
""" + CAMP + r"""
nearFire = true; readBook(); pick("Cooking"); fished(4603, 2); poleOff(); ForeverArmoury.Fishing.Toggle("cook"); advance(1)
if not C:IsShown() then ForeverArmoury.Fishing.Toggle("cook"); advance(1) end
local yel = lane("Raw Spotted Yellowtail")
check(C:IsShown() and not shown("F: Cook") and not yel.dish.on and shown("10s"), "off: left raw")
rightClick(C); local m = menuLine("Cook everything"); check(m and m.right:GetText() == "off", "in the menu")
m.scripts.OnClick(m); advance(1)
check(DB.cookAll and shown("F: Cook") and yel.dish.on, "on: the next thing to cook")
check(yel.worth.text == "7s" and yel.worth.colour[2] < 0.65, "its value still red")
press(binding); advance(1); check(crafted[1] == "6887x2", "the key cooks it: " .. tostring(crafted[1]))
""",
"cooking buddy: the fire and its sparks stay under the pan": r"""
inv[16] = 900
""" + CAMP + r"""
nearFire = true; readBook(); pick("Cooking"); fished(13888, 4); has(159, 9); poleOff()
local pan, fire, sparks = nil, {}, {}
for _, k in ipairs(kids) do
  local t = k.parent == C and rawget(k, "texture") or nil
  if t and t:find("pan", 1, true) then pan = k elseif t and t:find("flame", 1, true) and k.shown then fire[#fire + 1] = k
  elseif t and t:find("disc", 1, true) and k.sub == 7 then sparks[#sparks + 1] = k end
end
check(pan and #fire == 3 and #sparks > 0, "the pan, the flames and the sparks")
press(binding); local seen = 0
for _ = 1, 115 do
  advance(0.1)
  if pan.shown then
    seen = seen + 1
    local bottom = -pan.points[1][5] + pan.h / 2
    for _, fl in ipairs(fire) do check(-fl.points[1][5] - fl.h >= bottom - 0.5, "a flame through the pan: " .. (-fl.points[1][5] - fl.h) .. " over " .. bottom) end
    for _, sp in ipairs(sparks) do check(not sp.shown or math.abs(sp.points[1][4] - 246) > 10, "a spark through the pan") end
  end
end
check(seen > 90, "it was cooking: " .. seen)
""",
"cooking buddy: the Iron Oven goes down by the fire, for the dishes that want one": r"""
inv[16] = 900
""" + CAMP + r"""
cookbook[1].recipe = 18245                        -- Lobster Stew, which wants an oven
readBook(); pick("Cooking"); fished(13888, 3); fished(13755, 2); has(159, 9); has(3713, 9); has(279981, 2); advance(1)
local bars = {}
for _, k in ipairs(kids) do local t = k.parent == C and rawget(k, "texture") or nil; if t and t:find("plank", 1, true) and k.sub == 7 then bars[#bars + 1] = k end end
check(lane("Darkclaw Lobster").dim == 0.5 and lane("Darkclaw Lobster").mat.shown and lane("Darkclaw Lobster").mat.texture == "icon279982", "no oven: that is what it needs")
check(over(lane("Darkclaw Lobster")):find("Iron Oven: needed", 1, true), "and on its tooltip: " .. tipText())
poleOff(); use(); advance(11); press(binding); advance(1)
check(crafted[1] == "13928x2", "without an oven the key cooks what it can: " .. tostring(crafted[1]))
advance(8); check(C:IsShown() and shown("Needs Iron Oven") and binding == nil, "then says what is missing")
has(279982, 1); advance(1); check(shown("F: Place the oven") and binding == "ForeverArmouryFishingKit", "one in the bags: " .. tostring(binding))
check(not bars[1].shown, "not there yet")
use(); check(ForeverArmouryFishingKit.macrotext == "/use item:279982", "the item is used"); advance(11.5)
check(bars[1].shown and shown("F: Cook"), "it stands by the fire")
check(over(lane("Darkclaw Lobster")):find("Iron Oven", 1, true) == nil, "nothing more to say of it: " .. tipText())
press(binding); advance(1); check(crafted[2] == "18245x3", "and the stew is cooked: " .. tostring(crafted[2]))
""",
"cooking buddy: what the game says a recipe is missing is believed": r"""
inv[16] = 900
""" + CAMP + r"""
cookbook[1].recipe = 18245; ovenNear = false
C_TradeSkillUI.IsNearProfessionSpellFocus = nil
C_TradeSkillUI.GetRecipeRequirements = function(id) return { { name = "x", met = id == 18245 and ovenNear or id ~= 18245 and nearFire } } end
readBook(); pick("Cooking"); fished(13888, 3); has(159, 9); has(279981, 2); poleOff()
check(binding == nil and not C:IsShown(), "no oven here, nothing to do")
nearFire = true; ovenNear = true; advance(3); check(C:IsShown() and shown("F: Cook") and binding == "ForeverArmouryFishingCook", "somebody else's fire and oven")
ovenNear = false; advance(4); check(shown("Needs Iron Oven"), "and away from them")
""",
"cooking buddy: an oven that won't go down is left alone": r"""
inv[16] = 900
""" + CAMP + r"""
cookbook[1].recipe = 18245; nearFire = true
readBook(); pick("Cooking"); fished(13888, 3); has(159, 9); has(279982, 1); poleOff()
for _ = 1, 2 do check(binding == "ForeverArmouryFishingKit", "tries"); press(binding); advance(1.5) end
check(binding == nil and allSaid():find("the oven wouldn't go down", 1, true), "let go after two: " .. tostring(binding))
""",
"cooking buddy: the mouse: the secure button lies where a click uses a kit, and only there": r"""
inv[16] = 900
""" + CAMP + r"""
readBook(); pick("Cooking"); fished(13888, 2); fished(4603, 3); has(159, 9); has(279981, 1); advance(1)
local cover, l = ForeverArmouryFishingKitClick, lane("Raw Spotted Yellowtail")
check(not cover.shown, "away until the mouse is there")
l.scripts.OnEnter(l); check(cover.shown and cover.macrotext1 == "/use item:279981", "over the skewer: " .. tostring(cover.macrotext1))
l.scripts.OnLeave(l); cover.scripts.OnEnter(cover); check(cover.shown, "it stays under the mouse")
cover.scripts.PreClick(cover, "LeftButton"); light(); advance(11)
check(not cover.shown, "the fire lit: a plain click cooks")
click(l); check(crafted[1] == "4603" or crafted[1] == "6887x3", "the kind that was picked: " .. tostring(crafted[1])); advance(12)
nearFire = false; placedAway = true; has(279981, 1)
l = lane("Darkclaw Lobster"); l.scripts.OnEnter(l)
fire("PLAYER_REGEN_DISABLED"); check(not cover.shown, "gone before a fight")
""",
"cooking buddy: the dish's icon, and the glow where a click starts the cooking": r"""
inv[16] = 900
""" + CAMP + r"""
nearFire = true; readBook(); pick("Cooking"); fished(13888, 3); fished(4603, 2); fished(13755, 2); has(159, 9); advance(1)
local lob, yel, squid = lane("Darkclaw Lobster"), lane("Raw Spotted Yellowtail"), lane("Winter Squid")
check(lob.icon.texture == "icon13933", "the stew, not the lobster: " .. tostring(lob.icon.texture))
check(lob.dish.on and lob.dish.glow.shown, "a click cooks it")
check(not squid.dish.on and not yel.dish.on, "no spices; better sold raw")
check(not squid.dish.glow.shown and not yel.dish.glow.shown, "and no glow on them")
check(shown("Cook") and not shown("F: Cook"), "with the pole on a click cooks, the key fishes")
lob.scripts.OnEnter(lob); local worth = lob.worth.text; check(lob.count.text == "Cook 3", "under the mouse: " .. tostring(lob.count.text))
lob.scripts.OnLeave(lob); check(lob.count.text == "x3" and lob.worth.text == worth, "and away, the value there all along")
yel.scripts.OnEnter(yel); check(yel.count.text == "Cook 2" and yel.dish.on, "cooked anyway if you want")
yel.scripts.OnLeave(yel)
click(lob); check(crafted[1] == "13933x3" and not lob.dish.on, "cooking: nothing to click")
""",
"the X: each window closes by itself, and the minimap icon brings it back": r"""
Minimap = CreateFrame("Frame", "TheMinimap"); Minimap.GetWidth = function() return 140 end; Minimap.GetHeight = Minimap.GetWidth
TalentMicroButton = CreateFrame("Button", "TalentMicroButton")
inv[16] = 900
""" + CAMP + r"""
local B = ForeverArmouryMinimapButton
function line(name) B.scripts.OnClick(B, "LeftButton"); for _, r in ipairs(ForeverArmouryMinimapMenu.rows) do if r.shown and r.name.text == name then return r end end end
function pickTool(name) local r = line(name); check(r, "the menu has " .. name); r.scripts.OnClick(r); advance(0.6) end
readBook(); pickTool("Cooking Buddy"); check(C:IsShown() and W:IsShown(), "Cooking beside Fishing")
check(line("Fishing Buddy").state.text == "open" and line("Ledger").state.text == "", "what is open says so")
check(ForeverArmouryMinimapTalents.shown and ForeverArmouryMinimapTalents.clickbutton == TalentMicroButton, "the game's own Talents button under the talents line")
fire("PLAYER_REGEN_DISABLED"); check(not ForeverArmouryMinimapTalents.shown, "away in a fight"); ForeverArmoury.Minimap.Close()
local x = ForeverArmoury.Fishing
local closeFish, closeCook
for _, k in ipairs(kids) do if k.kind == "frame" and k.scripts.OnClick and k.w == 22 then if k.parent == W then closeFish = k elseif k.parent == C then closeCook = k end end end
check(closeFish and closeCook, "an X on both")
closeFish.scripts.OnClick(closeFish); advance(0.6)
check(not W:IsShown() and C:IsShown(), "Fishing closed, Cooking stays")
check(binding == "ForeverArmouryFishingCast", "the key still fishes: " .. tostring(binding))
B.scripts.OnClick(B, "RightButton"); advance(0.6); check(W:IsShown(), "a right-click brings back the last one")
closeCook.scripts.OnClick(closeCook); advance(0.6); check(W:IsShown() and not C:IsShown(), "Cooking closed, Fishing stays")
B.scripts.OnClick(B, "RightButton"); advance(0.6); check(C:IsShown(), "and back")
closeFish.scripts.OnClick(closeFish); poleOff(); check(C:IsShown() and not W:IsShown(), "open with nothing to cook and no pole")
pickTool("Cooking Buddy"); check(not C:IsShown(), "put away from the menu")
DB.campMini = true; pickTool("Cooking Buddy"); check(CM:IsShown() and not C:IsShown(), "Mini when Mini is chosen"); pickTool("Cooking Buddy"); DB.campMini = false; pickTool("Cooking Buddy")
pickTool("Cooking Buddy"); ForeverArmoury.SetPart("fishing", false)
check(line("Fishing Buddy").state.text == "off", "a part that is off")
pickTool("Fishing Buddy"); check(ForeverArmoury.PartOn("fishing") and W:IsShown(), "a click turns it on and opens it")
slash2 = SlashCmdList.FOREVERARMOURY; slash2("minimap"); check(not B.shown, "hidden"); slash2("minimap"); check(B.shown, "and shown")
""",
"cooking buddy: a game that cooks only with its Cooking window open": r"""
inv[16] = 900
""" + CAMP + r"""
needsWindow, nearFire = true, true
readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); poleOff()
press(binding); advance(1.5); check(#crafted == 1 and shown("F: Open Cooking"), "the cook didn't start: the next press opens the window")
press(binding); advance(1); check(windowOpened == 1 and shown("F: Cook"), "opened")
press(binding); advance(8); check(DB.session.cooks == 2, "and it cooks: " .. tostring(DB.session.cooks))
""",
"cooking buddy: cooking that never starts doesn't hold the key": r"""
inv[16] = 900
""" + CAMP + r"""
readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); poleOff()
for _ = 1, 5 do if binding then press(binding); advance(1.5) end end
check(binding == nil and allSaid():find("didn't start after 3 tries", 1, true), "let go after three: " .. tostring(binding))
""",
"cooking buddy: closed it frees the key until the next pole; Mini; a fight; no key set": r"""
inv[16] = 900
""" + CAMP + r"""
nearFire = true; readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); poleOff()
check(binding == "ForeverArmouryFishingCook", "the key cooks")
combat = true; fire("PLAYER_REGEN_DISABLED"); check(binding == nil, "not in a fight")
click(lane("Darkclaw Lobster")); check(#crafted == 0, "nor does a click cook in one")
combat = false; fire("PLAYER_REGEN_ENABLED"); advance(1); check(binding == "ForeverArmouryFishingCook", "and again after it")
rightClick(C); local r = menuLine("Mini"); r.scripts.OnClick(r); advance(1)
check(CM:IsShown() and not C:IsShown() and not W:IsShown() and CM.text.text == "Cook", "Mini")
rightClick(CM); r = menuLine("Full size"); r.scripts.OnClick(r); advance(1)
check(C:IsShown() and not CM:IsShown() and not W:IsShown(), "full size")
rightClick(C); r = menuLine("Cooking"); r.scripts.OnClick(r); advance(1)
check(not C:IsShown() and binding == nil and DB.cookShown, "closed, the key free")
inv[16] = 900; fire("PLAYER_EQUIPMENT_CHANGED", 16); advance(1); check(C:IsShown(), "back with the pole")
poleOff(); check(C:IsShown() and binding, "and at the fire after it")
slash("key off"); check(binding == nil, "with the key off it is free")
click(lane("Darkclaw Lobster")); check(crafted[1] == "13933x2", "and a click still cooks")
slash("off"); check(not C:IsShown(), "the part off: gone")
""",
"cooking buddy: a dish that takes two of a fish": r"""
inv[16] = 900
""" + CAMP + r"""
cookbook[1].reagents[1][2] = 2                    -- Lobster Stew of two lobsters
nearFire = true; readBook(); pick("Cooking"); fished(13888, 5); has(159, 9); poleOff()
press(binding); advance(1); check(crafted[1] == "13933x2", "two cooks of five lobsters: " .. tostring(crafted[1]))
advance(4); check(DB.session.cooked["Darkclaw Lobster"] == 2 and lane("Darkclaw Lobster").count.text == "x3", "one cook: two of them done, three left: " .. tostring(lane("Darkclaw Lobster").count.text))
advance(8); check(DB.session.cooks == 2 and DB.session.cooked["Darkclaw Lobster"] == 4 and held[13888] == 1, "both: four done, one left over")
""",
"cooking buddy: in a form the game won't cook in, the key and the click leave it first": r"""
inv[16] = 900
""" + CAMP + r"""
local form = 0
function GetShapeshiftForm() return form end
local function class(name) UnitClass = function() return name, name:upper() end; ForeverArmoury.SetClass() end
nearFire = true; readBook(); pick("Cooking"); fished(13888, 3); has(159, 9); poleOff()
check(binding == "ForeverArmouryFishingCook", "no form: the plain button: " .. tostring(binding))
-- a druid in a shape: the key presses the game's own button, which leaves the shape and then cooks
class("Druid"); form = 1; fire("UPDATE_SHAPESHIFT_FORM"); advance(1)
check(binding == "ForeverArmouryFishingUnform", "the button that leaves the form: " .. tostring(binding))
local b = ForeverArmouryFishingUnform
check(b.type == "macro" and b.macrotext == "/cancelform", "its macro: " .. tostring(b.macrotext))
press(binding); advance(1); check(#crafted == 1 and crafted[1] == "13933x3", "and the cooking, in the same press: " .. tostring(crafted[1]))
advance(14); fished(13888, 2)
-- a click on the dish: the secure button lies over it
local l = lane("Darkclaw Lobster"); l.scripts.OnEnter(l)
local cover = ForeverArmouryFishingKitClick
check(cover.shown and cover.macrotext1 == "/cancelform", "over the dish, to leave the form: " .. tostring(cover.macrotext1))
cover.scripts.PreClick(cover, "RightButton"); cover.scripts.PostClick(cover, "RightButton"); advance(1); check(#crafted == 1, "a right click cooks nothing")
l.scripts.OnEnter(l); cover.scripts.PreClick(cover, "LeftButton"); cover.scripts.PostClick(cover, "LeftButton"); advance(1)
check(#crafted == 2 and crafted[2] == "13933x2", "and its click cooks: " .. tostring(crafted[2])); check(not cover.shown, "put away after")
advance(14); fished(13888, 1)
-- out of the shape again: the plain button, and no cover over the dish
form = 0; fire("UPDATE_SHAPESHIFT_FORM"); advance(1); check(binding == "ForeverArmouryFishingCook", "out of it: " .. tostring(binding))
l = lane("Darkclaw Lobster"); l.scripts.OnEnter(l); check(not cover.shown, "nothing over the dish")
-- a shaman's Ghost Wolf is such a form; a priest's Shadowform and a rogue's Stealth are left alone
form = 1
class("Shaman"); fire("UPDATE_SHAPESHIFT_FORM"); advance(1); check(binding == "ForeverArmouryFishingUnform", "a shaman's: " .. tostring(binding))
class("Priest"); fire("UPDATE_SHAPESHIFT_FORM"); advance(1); check(binding == "ForeverArmouryFishingCook", "a priest's is left: " .. tostring(binding))
class("Rogue"); fire("UPDATE_SHAPESHIFT_FORM"); advance(1); check(binding == "ForeverArmouryFishingCook", "a rogue's too")
l.scripts.OnEnter(l); check(not cover.shown, "and no cover for them")
-- a kit to use comes before the form: its own button and macro, as ever
class("Druid"); nearFire = false; has(279981, 1); fire("UPDATE_SHAPESHIFT_FORM"); advance(1)
check(binding == "ForeverArmouryFishingKit" and ForeverArmouryFishingKit.macrotext == "/use item:279981", "a kit first: " .. tostring(binding))
""",
"the X on Fishing leaves a Cooking window opened from its menu": r"""
inv[16] = 900
""" + CAMP + r"""
readBook(); pick("Cooking"); fished(13888, 2); has(159, 9); advance(1)
local x
for _, k in ipairs(kids) do if k.kind == "frame" and k.scripts.OnClick and k.w == 22 and k.parent == W and k.points[1][4] == -3 then x = k end end
check(x and C:IsShown() and W:IsShown(), "both up")
x.scripts.OnClick(x); advance(0.6)
check(not W:IsShown() and C:IsShown(), "Fishing closed, Cooking stays")
""",
})


class FishingPart(unittest.TestCase):
    pass


class CatchArt(unittest.TestCase):
    """What fishing brings up (tools/catch/list.json, written by tools/catch_art.py) and the picture each is drawn as."""

    @classmethod
    def setUpClass(cls):
        import json
        cls.listed = json.loads(read("tools", "catch", "list.json"))["items"]
        cls.source = json.loads(read("tools", "catch", "wowhead-fishing.json"))
        lua = runtime()
        lua.execute("function GetLocale() return 'enUS' end")
        load = lua.eval("function(src, name) local f, e = loadstring(src, name); if not f then error(e) end; return f end")
        fa = lua.eval("{}")
        load(read("Data/CatchArt.lua"), "Data/CatchArt.lua")("ForeverArmoury", fa)
        load(read("Waterline.lua"), "Waterline.lua")("ForeverArmoury", fa)
        cls.fa = fa
        cls.looks = staticmethod(lua.eval("function(fa, id, kind, class, sub, slot) return fa.Waterline.Looks(id, kind, class, sub, slot) end"))

    def look(self, id, kind=False, cls=None, sub=None, slot=None):
        shape, colour, size = self.looks(self.fa, id, kind, cls, sub, slot)
        return shape, [colour[1], colour[2], colour[3]], size

    def drawn(self, shape, what):
        self.assertNotEqual(shape, "bubble", what)
        self.assertTrue(os.path.exists(os.path.join(ROOT, "Textures", shape + ".tga")), "%s: no picture named %s" % (what, shape))

    def test_every_item_wowhead_lists_is_on_the_list(self):
        have = set(it["id"] for it in self.listed)
        self.assertEqual(sorted(set(self.source["items"]) - have), [])
        self.assertEqual(len(have), len(self.listed), "an item twice")
        self.assertGreater(len(self.listed), 900)
        self.assertEqual(set(it["from"] for it in self.listed), {"wowhead", "addon", "client"})
        zones = set(int(z) for z in self.source["zones"]) | set(self.source["none"]) | set(self.source["unread"])
        self.assertEqual(len(zones), 143, "each of Wowhead's zones is read, has no list or is still to read")

    def test_every_item_on_the_list_is_drawn_as_the_list_says(self):
        for it in self.listed:
            shape, colour, size = self.look(it["id"], False, it["class"], it["sub"], it["slot"])
            self.assertEqual(shape, it["shape"], it["name"])
            self.drawn(shape, it["name"])
            self.assertTrue(all(0 <= c <= 1 for c in colour) and size > 0, it["name"])
            # and the same when its tooltip says it opens: only what nothing else is known of becomes a crate
            if it["class"] != 15:
                self.assertEqual(self.look(it["id"], "open", it["class"], it["sub"], it["slot"])[0], shape, it["name"])

    def test_each_kind_looks_like_what_it_is(self):
        by_name = dict((it["name"], it) for it in self.listed)
        for name, shape in {
                "Thorium Bar": "bar", "Mithril Bar": "bar", "Gold Bar": "bar", "Thorium Ore": "ore", "Iron Ore": "ore",
                "Dense Stone": "stone", "Major Healing Potion": "potion", "Superior Mana Potion": "potion",
                "Crystal Vial": "vial", "Stonescale Oil": "vial", "Star Ruby": "gem", "Rugged Leather": "hide",
                "Thick Hide": "hide", "Black Whelp Scale": "scale", "Runecloth": "cloth", "Bolt of Mageweave": "cloth",
                "Dreamfoil": "herb", "Stranglekelp": "herb", "Illusion Dust": "dust", "Greater Eternal Essence": "essence",
                "Large Brilliant Shard": "shard", "Elemental Fire": "mote", "Essence of Water": "drop",
                "Plans: Radiant Boots": "scroll", "Recipe: Draught of Water Walking": "scroll", "Scroll of Spirit II": "scroll",
                "Mithril Bound Trunk": "chest", "Sturdy Locked Chest": "chest", "Waterlogged Crate": "crate",
                "Bloated Redgill": "fish_06_fat", "Bloated Rockscale Cod": "fish_04_fat", "Raw Redgill": "fish_06",
                "52 Pound Redgill": "fish_06", "Raw Sunscale Salmon": "fish_19", "Raw Whitescale Salmon": "fish_20",
                "Raw Bristle Whisker Catfish": "fish_30", "Firefin Snapper": "head_01", "Raw Glossy Mightfish": "head_03",
                "103 Pound Mightfish": "head_02", "Darkclaw Lobster": "lobster", "Raw Winter Squid": "squid", "Big-mouth Clam": "clam", "Golden Pearl": "pearl_gold",
                "Small Lustrous Pearl": "pearl_white", "Raw Nightfin Snapper": "fish_23", "Oily Blackmouth": "head_04",
                "Stonescale Eel": "eel", "22 Pound Lobster": "lobster", "Clean Fishbones": "bones", "Old Skull": "skull",
                "Message in a Bottle": "bottle", "Rumsey Rum Black Label": "bottle", "Traveler's Backpack": "bag",
                "Rusted Engineering Parts": "cog", "Silver Hook": "hook", "Warrior's Shield": "shield",
                "Journeyman's Pants": "pants", "Burnt Leather Boots": "boot", "Seer's Gloves": "glove",
                "Notched Shortsword": "sword", "Lumberjack Axe": "axe", "Flanged Mace": "mace", "Long Bo Staff": "staff",
                "Heavy Shortbow": "bow", "Compact Shotgun": "gun", "Carving Knife": "dagger", "Warrior's Cloak": "cloak"}.items():
            self.assertIn(name, by_name)
            self.assertEqual(by_name[name]["shape"], shape, name)
        fishy = [it["name"] for it in self.listed if (it["shape"] in ("fish", "slim", "bloated", "eel", "squid", "lobster") or it["shape"][:5] in ("fish_", "head_"))
                 and __import__("re").search(r"\b(Bar|Ore|Potion|Stone|Leather|Cloth|Vial|Dust)\b", it["name"])]
        self.assertEqual(fishy, [], "drawn as fish")

    def test_a_metal_and_a_potion_have_their_own_colour(self):
        _, thorium, small = self.look(12359, False, 7, 7, "")
        self.assertEqual(thorium, self.look(10620, False, 7, 7, "")[1], "the bar and the ore of one metal")
        self.assertNotEqual(thorium, self.look(3860, False, 7, 7, "")[1], "thorium and mithril")
        self.assertLess(small, 1, "a bar is smaller than a fish")
        healing, mana = self.look(13446, False, 0, 1, "")[1], self.look(13443, False, 0, 1, "")[1]
        self.assertGreater(healing[0], healing[2])
        self.assertGreater(mana[2], mana[0])

    def test_an_item_on_no_list_is_drawn_from_its_class_and_never_as_a_ring(self):
        new = 9999001
        for (cls, sub, slot), shape in {
                (7, 7, ""): "ore", (7, 5, ""): "cloth", (7, 6, ""): "hide", (7, 9, ""): "herb", (7, 12, ""): "dust",
                (7, 10, ""): "mote", (7, 1, ""): "cog", (7, 11, ""): "sack", (0, 1, ""): "potion", (0, 2, ""): "potion",
                (0, 4, ""): "scroll", (0, 5, ""): "meat", (9, 4, ""): "scroll", (9, 0, ""): "book", (1, 0, "INVTYPE_BAG"): "bag",
                (3, 0, ""): "gem", (13, 0, ""): "key", (12, 0, ""): "sack", (15, 0, ""): "sack", (99, 3, ""): "sack",
                (2, 7, "INVTYPE_WEAPON"): "sword", (2, 1, "INVTYPE_2HWEAPON"): "axe", (2, 19, "INVTYPE_RANGEDRIGHT"): "wand",
                (2, 2, "INVTYPE_RANGED"): "bow", (4, 3, "INVTYPE_HEAD"): "helm", (4, 2, "INVTYPE_SHOULDER"): "shoulder",
                (4, 1, "INVTYPE_ROBE"): "tunic", (4, 4, "INVTYPE_WAIST"): "belt", (4, 1, "INVTYPE_WRIST"): "bracer",
                (4, 0, "INVTYPE_FINGER"): "ring", (4, 0, "INVTYPE_NECK"): "necklace", (4, 6, "INVTYPE_SHIELD"): "shield",
                (4, 1, "INVTYPE_CLOAK"): "cloak", (4, 0, ""): "tunic"}.items():
            got = self.look(new, False, cls, sub, slot)[0]
            self.assertEqual(got, shape, "class %d.%d %s" % (cls, sub, slot))
            self.drawn(got, "class %d.%d" % (cls, sub))
        self.assertIn(self.look(new, False, 7, 8, "")[0], ("fish", "slim"), "what is cooked is a fish")
        self.assertEqual(self.look(new)[0], "sack", "the game knows nothing of it")
        self.assertEqual(self.look(None)[0], "sack", "nor is it an item")
        self.assertEqual(self.look(new, "open", 15, 4, "")[0], "crate", "something to open")
        self.assertEqual(self.look(new, "locked", 15, 4, "")[0], "chest", "something locked")
        self.assertEqual(self.look(new, "open")[0], "crate")
        # every class, subclass and slot there could be
        slots = ["", "INVTYPE_HEAD", "INVTYPE_TRINKET", "INVTYPE_HOLDABLE", "INVTYPE_RELIC", "INVTYPE_AMMO", "INVTYPE_THROWN", "INVTYPE_QUIVER"]
        for cls in list(range(0, 21)) + [None]:
            for sub in list(range(-1, 22)) + [None]:
                for slot in slots:
                    for kind in (False, "open", "locked"):
                        self.drawn(self.look(new + (sub or 0), kind, cls, sub, slot)[0], "class %s.%s %s" % (cls, sub, slot))

    def test_a_fish_is_painted_after_its_icon(self):
        fish = [it for it in self.listed if __import__("re").match(r"inv_misc_fish_\d+$", it["icon"]) and it["class"] in (7, 12, 15)
                and it["shape"] not in ("eel", "squid", "lobster", "slim", "fish")]
        self.assertGreater(len(fish), 50)
        for it in fish:
            self.assertEqual(it["shape"][:7], "fish_" + it["icon"][-2:], it["name"])
            self.assertEqual(self.look(it["id"], False, it["class"], it["sub"], it["slot"])[1], [1, 1, 1], it["name"] + " keeps its own colours")
        plain = [it["name"] for it in self.listed if it["from"] == "wowhead" and it["shape"] in ("fish", "slim", "bloated")]
        self.assertEqual(plain, [], "a fish Wowhead lists with no picture of its own")

    def test_mail_and_cloth_are_coloured_by_what_they_are_made_of(self):
        self.assertNotEqual(self.look(9999001, False, 4, 1, "INVTYPE_LEGS")[1], self.look(9999001, False, 4, 3, "INVTYPE_LEGS")[1])

    def test_the_file_of_pictures_names_only_pictures_there_are(self):
        import re
        text = read("Data", "CatchArt.lua")
        shapes = re.findall(r"^    (\w+) = \"", text, re.M)
        self.assertGreater(len(shapes), 40)
        for shape in shapes:
            self.drawn(shape, shape)
        ids = re.findall(r"\d+", " ".join(re.findall(r'"([\d ]*)"', text[text.index("shapes = {"):text.index("tints = {")])))
        self.assertEqual(len(ids), len(set(ids)), "an item with two pictures")


def _case(body, waterline=False):
    def case(self):
        run(body, waterline)
    return case


for _n, (_name, _body) in enumerate(SCENARIOS.items()):
    setattr(FishingPart, "test_%02d_%s" % (_n, "".join(c if c.isalnum() else "_" for c in _name)[:70]), _case(_body))

for _n, (_name, _body) in enumerate(WATERLINE.items()):
    setattr(FishingPart, "test_w%02d_%s" % (_n, "".join(c if c.isalnum() else "_" for c in _name)[:70]), _case(_body, True))
# every scenario that doesn't look at the classic window's own pieces holds with Waterline too
for _n, (_name, _body) in enumerate(SCENARIOS.items()):
    if "ForeverArmouryFishingWindow" not in _body and "button(" not in _body and "Mini" not in _body and "speakerButton" not in _body and "No key yet" not in _body:
        setattr(FishingPart, "test_y%02d_%s" % (_n, "".join(c if c.isalnum() else "_" for c in _name)[:70]), _case(_body, True))

if __name__ == "__main__":
    unittest.main(verbosity=1)
