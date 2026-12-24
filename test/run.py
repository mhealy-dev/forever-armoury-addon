"""Checks the addon's pure parts, BuildCode.lua, Talents.lua, Builds.lua, GearCode.lua, Gear.lua, LegacyCode.lua and
Legacy.lua, in a Lua runtime with the game's talent, Legacy, item and bag APIs stubbed: a build code, a gear route code and
a Legacy plan code read and written, the game's trait nodes turned into trees of cells, the next-talent walk over a made-up
talent tree, the next pieces of a gear route against what the character wears and carries, and a Legacy plan bought across
the three Legacy trees' configs. Run with `python test/run.py` (needs `pip install lupa`). The game's Lua
is 5.1; LuaJIT's is used when lupa has it, else lupa's default."""
import glob
import importlib.util
import json
import locale
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def runtime():
    for name in ("luajit21", "luajit20", "lua51", "lua54"):
        try:
            mod = __import__("lupa." + name, fromlist=["LuaRuntime"])
            return mod.LuaRuntime(unpack_returned_tuples=True), name
        except ImportError:
            pass
    from lupa import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True), "default"


# The game, as much of it as these files touch. TREE[tab][index] = { name, tier, column, rank, max }: a few talents of a
# warrior, served two ways, as the Forever client's trait nodes (C_Traits) and as the old API (GetTalentInfo).
STUB = r"""
TREE = {
  { { "Deflection", 1, 2, 0, 5 }, { "Improved Heroic Strike", 1, 3, 0, 3 }, { "Tactical Mastery", 2, 1, 0, 5 }, { "Anger Management", 2, 3, 0, 1 }, { "Sweeping Strikes", 3, 4, 0, 1 } },
  { { "Booming Voice", 1, 2, 0, 5 }, { "Cruelty", 1, 3, 0, 5 } },   -- nothing in its first column: its origin comes from the full trees' spacing
  { { "Shield Specialization", 1, 2, 0, 5 }, { "Anticipation", 1, 3, 0, 5 }, { "Toughness", 2, 1, 0, 5 }, { "Last Stand", 3, 4, 0, 1 } },
}
TREE_SMALL = TREE   -- RESET puts it back after a test swaps in the whole warrior
TREE_NAMES = { "Arms", "Fury", "Protection" }
PLAYER = { level = 60, class = "WARRIOR" }
API = "traits"   -- or "legacy"

-- the old API
function GetNumTalentTabs() if API ~= "legacy" then return nil end return #TREE end
function GetNumTalents(t) return #TREE[t] end
function GetTalentTabInfo(t) return TREE_NAMES[t], "icon" end
function GetTalentInfo(t, i)
  local x = TREE[t] and TREE[t][i]
  if not x then return nil end
  return x[1], "icon", x[2], x[3], x[4], x[5], false, true
end

-- the trait system: node ids 101.., placed on a grid, each tree's own: GRID[tab] = { x of column 1, column pitch, y of
-- tier 1, row pitch }, by default 600 apart and trees 4000 apart. The second tree is listed first so the group order
-- comes from orderIndex, not the list. EXTRA(tab, posX, posY, name) adds a node off the talent list, as a misplaced one.
-- The live client gives less than the docs say: NO_MAX answers maxRanks 0 (with TOTAL, totalMaxRanks has the count, else the
-- node's entry does, unless NO_ENTRY), NO_GROUP[node] = true (or .all) answers groupIDs empty, and HIDDEN[node] = true
-- isVisible false; UNKNOWN_GROUP[node] = a group id the tree's list doesn't have. MANY_GROUPS gives every node four groups,
-- its tree's the third (the beta's dump: 3 to 7 a node, and groupIDs[1] not the display group); BOTH_TREES[node] = true gives
-- a node the groups of its own tree and the next.
NO_MAX, TOTAL, NO_ENTRY, NO_GROUP, HIDDEN, UNKNOWN_GROUP, MANY_GROUPS, BOTH_TREES = false, false, false, {}, {}, {}, false, {}
NO_POSY = {}   -- NO_POSY[node] = true: the node has an x and no y
NODES, DEFS = {}, {}
function NODES_FROM(grid)
  NODES, DEFS = {}, {}
  local id = 100
  for t, tab in ipairs(TREE) do for i, x in ipairs(tab) do
    id = id + 1
    local g = grid and grid[t] or { (t - 1) * 4000 + 300, 600, 1500, 600 }
    NODES[id] = { tab = t, talent = x, posX = g[1] + (x[3] - 1) * g[2], posY = g[3] + (x[2] - 1) * g[4] }
    DEFS[id] = { spellID = id * 10, overrideName = nil }
  end end
end
NODES_FROM()
function EXTRA(tab, posX, posY, name)
  local id = 900
  while NODES[id] do id = id + 1 end
  NODES[id] = { tab = tab, talent = { name, 1, 1, 0, 1 }, posX = posX, posY = posY }
  DEFS[id] = { spellID = id * 10 }
  return id
end
-- Config 7 is the active spec: its committed ranks are TREE's, and STAGED holds what's bought but not applied. Config 8
-- is the other spec (dual spec), its ranks in OTHER. A rank can be bought with a point to spend, below the talent's
-- max, and with (tier - 1) * 5 points already in its tree, as the game's trees gate them. Config 99 is the Legacy
-- Adventure tree (1188), where TALENTED is the rank of Talented (node 110298); false, and the game won't say.
-- FAIL_COMMIT: true, CommitConfig says no; "late", it starts the cast and the test fails it with CONFIG_COMMIT_FAILED;
-- "now", the game fails it inside the call. NO_ACTIVE: GetActiveConfigID answers nil, as it can early on. NO_CHANGE:
-- why CanChangeTalents says no once something is staged (it says no before, as the client's docs say).
STAGED, OTHER, LOG = {}, {}, {}
SPEC = { active = 1, groups = 1 }
COMBAT, FAIL_COMMIT, NO_ACTIVE, NO_CHANGE, TALENTED, BONUS = false, false, false, false, 0, 0   -- BONUS: points the game gives that the level doesn't
local function rankOf(configID, nodeID)
  if configID == 8 then return OTHER[nodeID] or 0 end
  return NODES[nodeID].talent[4] + (STAGED[nodeID] or 0)
end
local function spentIn(configID, tab)
  local s = 0
  for id, n in pairs(NODES) do if not tab or n.tab == tab then s = s + rankOf(configID, id) end end
  return s
end
function UNSPENT() return math.max(0, PLAYER.level - 9 + (TALENTED or 0)) + BONUS - spentIn(7) end
C_ClassTalents = {
  GetActiveConfigID = function() if API ~= "traits" or NO_ACTIVE then return nil end return SPEC.active == 1 and 7 or 8 end,
  CommitConfig = function(saved)
    LOG[#LOG + 1] = "commit"
    if FAIL_COMMIT == "late" then return true end
    if FAIL_COMMIT == "now" then ON_EVENT(nil, "CONFIG_COMMIT_FAILED", 7); return true end
    if FAIL_COMMIT then return false end
    for id, n in pairs(STAGED) do NODES[id].talent[4] = NODES[id].talent[4] + n end
    STAGED = {}
    return true
  end,
  CanChangeTalents = function()
    if next(STAGED) == nil then return false, false, nil end
    if NO_CHANGE then return false, false, NO_CHANGE end
    return true, true, nil
  end,
}
C_SpecializationInfo = {
  GetActiveSpecGroup = function() return SPEC.active end,
  GetCombatConfigIDForSpecGroup = function(g) if API ~= "traits" then return nil end return g == 1 and 7 or 8 end,
}
function GetNumSpecGroups() return SPEC.groups end
function InCombatLockdown() return COMBAT end
SHIFT = false   -- the shift key, for IsShiftKeyDown
function IsShiftKeyDown() return SHIFT end
C_Traits = {
  GetConfigInfo = function(configID) return { ID = configID, treeIDs = { 55 }, name = "Primary" } end,
  GetConfigIDByTreeID = function(treeID) if treeID == 1188 and TALENTED then return 99 end return nil end,
  GetGroupDisplayInfoByTreeID = function(treeID)
    return { { groupID = 20, orderIndex = 2, displayName = "Fury", icon = 2 }, { groupID = 10, orderIndex = 1, displayName = "Arms", icon = 1 }, { groupID = 30, orderIndex = 3, displayName = "Protection", icon = 3 } }
  end,
  GetTreeNodes = function(treeID) local ids = {} for k in pairs(NODES) do ids[#ids + 1] = k end table.sort(ids) return ids end,
  GetNodeInfo = function(configID, nodeID)
    if configID == 99 then return nodeID == 110298 and { ID = nodeID, ranksPurchased = TALENTED, maxRanks = 5 } or nil end
    local n = NODES[nodeID]
    local groups = (NO_GROUP.all or NO_GROUP[nodeID]) and {} or UNKNOWN_GROUP[nodeID] and { UNKNOWN_GROUP[nodeID] } or
      BOTH_TREES[nodeID] and { n.tab * 10, n.tab * 10 % 30 + 10 } or MANY_GROUPS and { 5001, 5002, n.tab * 10, 5003 } or { n.tab * 10 }
    local info = { ID = nodeID, posX = n.posX, posY = n.posY, groupIDs = groups, entryIDs = { nodeID * 2 }, ranksPurchased = rankOf(configID, nodeID),
      maxRanks = not NO_MAX and n.talent[5] or 0, totalMaxRanks = NO_MAX and TOTAL and n.talent[5] or nil, isVisible = not HIDDEN[nodeID], type = 0 }
    if NO_POSY[nodeID] then info.posY = nil end
    return info
  end,
  GetEntryInfo = function(configID, entryID) return { definitionID = entryID / 2, maxRanks = not NO_ENTRY and NODES[entryID / 2].talent[5] or nil } end,
  GetDefinitionInfo = function(defID) return DEFS[defID] end,
  GetTreeCurrencyInfo = function(configID, treeID, excludeStaged) return { { traitCurrencyID = 1, quantity = UNSPENT(), spent = spentIn(7) } } end,
  ConfigHasStagedChanges = function(configID) return next(STAGED) ~= nil end,
  PurchaseRank = function(configID, nodeID)
    local n = NODES[nodeID]
    local ok = configID == 7 and UNSPENT() > 0 and rankOf(7, nodeID) < n.talent[5] and spentIn(7, n.tab) >= (n.talent[2] - 1) * 5
    LOG[#LOG + 1] = (ok and "buy " or "refused ") .. n.talent[1]
    if ok then STAGED[nodeID] = (STAGED[nodeID] or 0) + 1 end
    return ok
  end,
  RollbackConfig = function(configID) LOG[#LOG + 1] = "rollback"; STAGED = {} end,
}
-- The Legacy trees (account-wide): with LEGACY_ON, GetConfigIDByTreeID gives trees 1187, 1188 and 1189 configs 201, 202
-- and 203, whose nodes are the 27 perks (structure from the addon's own table). LEG[node] is a perk's committed rank,
-- LSTAGED[config][node] what's bought and not applied, LPOINTS the points available (nil: the game says nothing) and
-- LCAP the most that can be spent in all. A rank is bought as the game's rules have it: not a locked perk, not past the
-- perk's max, its prerequisite full first, its need of points on the tree's other perks met (unless begun), a point to
-- spend (staged ones count), under the cap. LREFUSE is a node the game turns down; LFAIL_COMMIT is false, or true (the
-- commit says no), or "late" (it starts the cast, the test fails it with CONFIG_COMMIT_FAILED), or "now" (the game fails
-- it inside the call), or "updated" (it succeeds, and TRAIT_CONFIG_UPDATED comes inside the call), or a config's number for that tree's commit alone.
LEGACY_ON, LEG, LSTAGED, LPOINTS, LCAP, LREFUSE, LFAIL_COMMIT = false, {}, {}, 16, 16, nil, false
LCONFIG = { [1187] = 201, [1188] = 202, [1189] = 203 }
LTREE = { [201] = 1187, [202] = 1188, [203] = 1189 }
local base = {}
for k, v in pairs(C_Traits) do base[k] = v end
local function perkOf(configID, nodeID)
  for i, p in ipairs(FA.Legacy.PERKS) do if p.node == nodeID and p.tree == LTREE[configID] then return p, i end end
end
local function lrank(configID, nodeID) return (LEG[nodeID] or 0) + ((LSTAGED[configID] or {})[nodeID] or 0) end
local function lstaged() local n = 0 for _, st in pairs(LSTAGED) do for _, k in pairs(st) do n = n + k end end return n end
local function lspent() local n = 0 for _, k in pairs(LEG) do n = n + k end return n + lstaged() end
function LAVAILABLE() return LPOINTS and (LPOINTS - lstaged()) end
function C_Traits.GetConfigIDByTreeID(treeID) if LEGACY_ON and LCONFIG[treeID] then return LCONFIG[treeID] end return base.GetConfigIDByTreeID(treeID) end
-- With LDEFS, a Legacy node has an entry whose definition LDEF[node] = { overrideName, overrideIcon, spellID } names, as the
-- game's do (the strip draws the game's name and icon, else the table's)
LDEFS, LDEF = false, {}
function C_Traits.GetNodeInfo(configID, nodeID)
  if not LTREE[configID] then return base.GetNodeInfo(configID, nodeID) end
  local p = perkOf(configID, nodeID)
  return p and { ID = nodeID, ranksPurchased = lrank(configID, nodeID), maxRanks = p.max, entryIDs = LDEFS and { nodeID * 2 } or nil } or nil
end
function C_Traits.GetEntryInfo(configID, entryID)
  if LTREE[configID] then return { definitionID = entryID / 2 } end
  return base.GetEntryInfo(configID, entryID)
end
function C_Traits.GetDefinitionInfo(defID) return LDEF[defID] or base.GetDefinitionInfo(defID) end
function C_Traits.GetTreeCurrencyInfo(configID, treeID, excludeStaged)
  if not LTREE[configID] then return base.GetTreeCurrencyInfo(configID, treeID, excludeStaged) end
  if not LPOINTS then return {} end
  return { { traitCurrencyID = 4225, quantity = LAVAILABLE(), maxQuantity = LCAP, spentInTree = 0 } }
end
function C_Traits.ConfigHasStagedChanges(configID)
  if not LTREE[configID] then return base.ConfigHasStagedChanges(configID) end
  return next(LSTAGED[configID] or {}) ~= nil
end
function C_Traits.PurchaseRank(configID, nodeID)
  if not LTREE[configID] then return base.PurchaseRank(configID, nodeID) end
  local p, i = perkOf(configID, nodeID)
  local ok = p and not p.locked and nodeID ~= LREFUSE and lrank(configID, nodeID) < p.max and (LAVAILABLE() or 1) > 0 and lspent() < LCAP
  if ok and p.afterIndex then ok = lrank(configID, FA.Legacy.PERKS[p.afterIndex].node) >= FA.Legacy.PERKS[p.afterIndex].max end
  if ok and p.need > 0 and lrank(configID, nodeID) == 0 then
    local others = 0
    for _, q in ipairs(FA.Legacy.PERKS) do if q.tree == p.tree and q ~= p then others = others + lrank(configID, q.node) end end
    ok = others >= p.need
  end
  LOG[#LOG + 1] = (ok and "buy " or "refused ") .. (p and p.name or nodeID)
  if ok then LSTAGED[configID] = LSTAGED[configID] or {}; LSTAGED[configID][nodeID] = (LSTAGED[configID][nodeID] or 0) + 1 end
  return ok
end
function C_Traits.RollbackConfig(configID)
  if not LTREE[configID] then return base.RollbackConfig(configID) end
  LOG[#LOG + 1] = "rollback " .. LTREE[configID]
  LSTAGED[configID] = nil
end
function C_Traits.CommitConfig(configID)
  LOG[#LOG + 1] = "commit " .. tostring(LTREE[configID] or configID)
  if LFAIL_COMMIT == "late" then return true end
  if LFAIL_COMMIT == "now" then ON_EVENT(nil, "CONFIG_COMMIT_FAILED", configID); return true end
  if LFAIL_COMMIT == true or LFAIL_COMMIT == configID then return false end
  if LFAIL_COMMIT == "updated" then ON_EVENT(nil, "TRAIT_CONFIG_UPDATED", configID) end   -- the game answers inside the call, and succeeds
  for node, n in pairs(LSTAGED[configID] or {}) do LEG[node] = (LEG[node] or 0) + n; LPOINTS = LPOINTS and (LPOINTS - n) end
  LSTAGED[configID] = nil
  return true
end
-- a plan's ranks from perk names: LRANKS{ ["Master Chef"] = 1, ... } as the code's 27 characters
function LPLAN(byName)
  local out = {}
  for i, p in ipairs(FA.Legacy.PERKS) do out[i] = string.format("%d", byName[p.name] or 0) end
  return table.concat(out)
end
-- the account's ranks, by name, committed
function LSET(byName) for _, p in ipairs(FA.Legacy.PERKS) do if byName[p.name] then LEG[p.node] = byName[p.name] end end end
function LRANKSOF(name) for _, p in ipairs(FA.Legacy.PERKS) do if p.name == name then return LEG[p.node] or 0 end end end

C_Spell = { GetSpellName = function(spellID) return NODES[spellID / 10].talent[1] end, GetSpellTexture = function(spellID) return spellID end }

function UnitLevel() return PLAYER.level end
function GetBuildInfo() return "1.60.1.70170", "70170", "Oct  2 2026", 16001 end   -- the build a code carries (#1215)
function UnitClass() return "Warrior", PLAYER.class end
-- the character's side, what it wears (EQUIPPED[slot] = item id) and carries (BAGS[bag][slot] = item id), and the items
-- the game has loaded: ITEMS[id] = { name, equip location }; one it hasn't is nil from GetItemInfo, as in the game
FACTION, EQUIPPED, BAGS, ITEMS = "Alliance", {}, {}, {}
function UnitFactionGroup() return FACTION end
function GetInventoryItemID(unit, slot) return EQUIPPED[slot] end
C_Container = {
  GetContainerNumSlots = function(bag) return BAGS[bag] and 16 or 0 end,
  GetContainerItemID = function(bag, slot) return BAGS[bag] and BAGS[bag][slot] end,
}
function GetItemInfo(id)
  local x = ITEMS[id]
  if not x then return nil end
  return x[1], "|cffffffff|Hitem:" .. id .. "::::::::60:::::|h[" .. x[1] .. "]|h|r", 1, 10, 10, "Armor", "Plate", 1, x[2]
end
-- the addon's event frame: ON_EVENT is its handler, for the tests to send it the game's events. REGISTERED are the events
-- it asked for, and BAD_EVENTS the names this game would refuse, as it does an event it doesn't have (an error).
REGISTERED, BAD_EVENTS = {}, {}
function CreateFrame()
  return {
    RegisterEvent = function(_, e) if BAD_EVENTS[e] then error('Attempt to register unknown event "' .. e .. '"') end REGISTERED[e] = true end,
    SetScript = function(_, k, fn) if k == "OnEvent" then ON_EVENT = fn end end,
  }
end
function EVENT(name, ...) ON_EVENT(nil, name, ...) end
-- C_Timer.After(0, fn) is queued for FLUSH() to run, as the next frame would
TIMERS = {}
C_Timer = { After = function(_, fn) TIMERS[#TIMERS + 1] = fn end }
function FLUSH() local t = TIMERS; TIMERS = {}; for _, fn in ipairs(t) do fn() end end
-- hooksecurefunc(name, hook) for a global or (table, name, hook): the hook runs after the function
function hooksecurefunc(a, b, c)
  local tbl, name, hook = _G, a, b
  if type(a) == "table" then tbl, name, hook = a, b, c end
  local orig = tbl[name]
  tbl[name] = function(...) local r = { orig(...) }; hook(...); return unpack(r) end
end
StaticPopupDialogs = {}
SlashCmdList = {}
DEFAULT_CHAT_FRAME = { AddMessage = function(_, text) PRINTED = (PRINTED or "") .. text .. "\n" end }
FA = {}
local function file(name)
  local f = assert(io.open(ROOT .. "/" .. name, "rb")); local src = f:read("*a"); f:close()
  local chunk = assert((loadstring or load)(src, "@" .. name))
  return chunk("ForeverArmoury", FA)
end
file("ForeverArmoury.lua")
file("BuildCode.lua")
file("Talents.lua")
file("Builds.lua")
file("GearCode.lua")
file("Data/Routes.lua")
SHIPPED = FA.RouteData   -- the shipped routes; a test that swaps them has RESET put them back
file("Gear.lua")
file("LegacyCode.lua")
file("Legacy.lua")
file("Ledger.lua")
ForeverArmouryDB, ForeverArmouryCharDB = nil, nil
FA.Init()
FA.class = "warrior"
function RESET(api)
  FLUSH()
  API = api or "traits"
  ForeverArmouryDB, ForeverArmouryCharDB = nil, nil; FA.Init(); FA.Talents.Forget(); PLAYER.level = 60
  TREE, NO_MAX, TOTAL, NO_ENTRY, NO_GROUP, HIDDEN, UNKNOWN_GROUP, MANY_GROUPS, BOTH_TREES, NO_POSY = TREE_SMALL, false, false, false, {}, {}, {}, false, {}, {}
  for _, tab in ipairs(TREE) do for _, t in ipairs(tab) do t[4] = 0 end end
  NODES_FROM()
  STAGED, OTHER, LOG, PRINTED, SHIFT = {}, {}, {}, "", false
  SPEC.active, SPEC.groups, COMBAT, FAIL_COMMIT, NO_ACTIVE, NO_CHANGE, TALENTED, BONUS = 1, 1, false, false, false, false, 0, 0
  REGISTERED, BAD_EVENTS = {}, {}
  FACTION, EQUIPPED, BAGS, ITEMS = "Alliance", {}, {}, {}
  FA.RouteData = SHIPPED
  LEGACY_ON, LEG, LSTAGED, LPOINTS, LCAP, LREFUSE, LFAIL_COMMIT = false, {}, {}, 16, 16, nil, false
  LDEFS, LDEF = false, {}
end
-- a node's id by tree and talent index, for setting OTHER
function NODE(tab, index) for id, n in pairs(NODES) do if n.tab == tab and n.talent == TREE[tab][index] then return id end end end
"""


class Lua:
    def __init__(self):
        self.lua, self.flavour = runtime()
        self.lua.globals().ROOT = ROOT.replace("\\", "/")
        self.lua.execute(STUB)

    def eval(self, src):
        return self.lua.eval(src)

    def run(self, src):
        return self.lua.execute(src)


L = Lua()
PICKS = "0101010202021c1c"   # eight well-formed points; the code reader checks their shape, not the trees


class BuildCode(unittest.TestCase):
    def read(self, text):
        return L.eval("function(t) local b, e, n = FA.Code.Read(t); return b, e, n end")(text)

    def builds(self, text):
        b, e, n = self.read(text)
        self.assertIsNone(e, text)
        return [(x.cls, x.name, x.picks) for x in b.values()], list(n.values())

    def test_writes_and_reads_back(self):
        write = L.eval("function(cls, name, picks) return FA.Code.Write({ { cls = cls, name = name, picks = picks } }) end")
        self.assertEqual(write("warrior", "Arms PvP", PICKS), "FAT3-70170-warrior-Arms%20PvP-" + PICKS + "-0")
        self.assertEqual(write("mage", "", "0a"), "FAT3-70170-mage--0a-0")
        for name in ["Arms PvP", "", "Mage's build, 31/0/20!", "Ünïcödé 🙂 名前", "a" * 40, "50% crit", "-leading-dashes-", "dots.in.name", "  Two   words "]:
            code = write("warrior", name, PICKS)
            self.assertRegex(code, r"^FAT3-70170-warrior-[A-Za-z0-9%]*-[0-9a-r]+-[0-5]$")
            builds, notes = self.builds(code)
            self.assertEqual(builds, [("warrior", " ".join(name.split()), PICKS)], name)
            self.assertEqual(notes, [])

    def test_several_builds_and_codes_in_a_text(self):
        two = "FAT2-70170-warrior-Arms%20PvP-" + PICKS + ".warrior-Fury-1a1a1b"
        self.assertEqual(self.builds(two)[0], [("warrior", "Arms PvP", PICKS), ("warrior", "Fury", "1a1a1b")])
        for pasted in [two, "  " + two + "\n", "`" + two + "`", "here: " + two + ". Enjoy!", "<" + two + ">", "\"" + two + "\"", "**" + two + "**"]:
            self.assertEqual(len(self.builds(pasted)[0]), 2, pasted)
        both = "FAT2-70170-warrior-A-0a and FAT1-mage-B-1b"   # a code from before the build was written in reads too
        self.assertEqual(self.builds(both)[0], [("warrior", "A", "0a"), ("mage", "B", "1b")])

    def test_empty_builds(self):
        self.assertEqual(self.builds("FAT2-70170-warrior-Empty-.warrior-Fury-1a1a1b"), ([("warrior", "Fury", "1a1a1b")], ["Left out a build with no talent points."]))
        self.assertEqual(self.read("FAT2-70170-warrior-Empty-")[1], "That build has no talent points.")
        self.assertEqual(self.read("FAT2-70170-warrior-A-.warrior-B-")[1], "Those builds have no talent points.")

    def test_the_build_a_code_is_from(self):
        build = L.eval("function(t) local b = assert(FA.Code.Read(t)); return b[1].build end")
        self.assertEqual(build("FAT2-70170-warrior-A-0a"), 70170)
        self.assertEqual(build("FAT2-70009-warrior-A-0a"), 70009)
        self.assertIsNone(build("FAT1-warrior-A-0a"))

    def test_write_with_a_build(self):
        write = L.eval("function(build) return FA.Code.Write({ { cls = 'warrior', name = 'A', picks = '0a' } }, build) end")
        self.assertEqual(write(70009), "FAT3-70009-warrior-A-0a-0")
        self.assertEqual(write(None), "FAT3-70170-warrior-A-0a-0")   # the game's
        self.assertEqual(write(False), "FAT3-0-warrior-A-0a-0")      # from before codes carried one: build 0, which reads as none

    def test_names_encode_the_same_under_every_locale(self):
        # %w follows the C locale, and under a UTF-8 one takes bytes above 127 for letters: Python sets LC_CTYPE from
        # the environment at start, so a run without LC_ALL=C has one. Each UTF-8 locale this machine has is tried.
        write = L.eval("function(name) return FA.Code.Write({ { cls = 'warrior', name = name, picks = '0a' } }) end")
        before = locale.setlocale(locale.LC_CTYPE)
        tried = []
        try:
            for name in ["C", "en_US.UTF-8", "C.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8", "ja_JP.UTF-8"]:
                try:
                    locale.setlocale(locale.LC_CTYPE, name)
                except locale.Error:
                    continue
                tried.append(name)
                self.assertEqual(write("Ünï 名"), "FAT3-70170-warrior-%C3%9Cn%C3%AF%20%E5%90%8D-0a-0", name)
                builds, _ = self.builds("FAT2-70170-warrior-A-0a—and more")   # a code with a dash of another script after it
                self.assertEqual(builds, [("warrior", "A", "0a")], name)
        finally:
            locale.setlocale(locale.LC_CTYPE, before)
        self.assertIn("C", tried)

    def test_errors(self):
        def say(text):
            b, e, _ = self.read(text)
            self.assertIsNone(b, text)
            return e
        self.assertIn("Paste a build code", say(""))
        self.assertIn("Paste a build code", say("  \n"))
        self.assertIn("isn't a build code", say("hello there"))
        self.assertIn("isn't a build code", say("FAT-warrior-Arms-0a"))
        self.assertIn("isn't a build code", say("FAT0-warrior-Arms-0a"))
        self.assertIn("newer version", say("FAT4-70170-warrior-Arms-0a-0"))
        for bad in ["FAT2-", "FAT2-70170", "FAT2-warrior-Arms-0a", "FAT2-x-warrior-Arms-0a"]:
            self.assertRegex(say(bad), r"doesn't read", bad)
        for bad in ["FAT2-70170-warrior", "FAT2-70170-warrior-Arms", "FAT2-70170-knight-Arms-0a", "FAT2-70170-warrior-Arms-0a0", "FAT2-70170-warrior-Arms-3a", "FAT2-70170-warrior-Arms-0z", "FAT2-70170-warrior-Arms-" + "0a" * 52, "FAT1-", "FAT1-knight-Arms-0a"]:
            self.assertRegex(say(bad), r"Build 1 .* doesn't read", bad)
        self.assertRegex(say("FAT2-70170-warrior-Arms-0a.warrior-Fury"), r"Build 2 .* doesn't read")
        self.assertRegex(say("FAT2-70170-warrior-Arms-0a..warrior-Fury-1a"), r"Build 2")
        for bad in ["FAT2-70170-warrior-Ar%2-0a", "FAT2-70170-warrior-Ar%ZZms-0a"]:
            self.assertRegex(say(bad), r"name of build 1 .* cut off", bad)

    # ---- parity with the site's reader (public/content/build-code.js, test/build-code.test.cjs in forever-armoury)
    def test_a_long_name_is_cut_to_40_characters_with_a_note(self):
        cut = L.eval("function(t) local b, e, n = FA.Code.Read(t); return b[1].name, n[1], #n end")
        name, note, count = cut("FAT2-70170-rogue-" + "a" * 50 + "-0a")
        self.assertEqual((name, note, count), ("a" * 40, "The name of build 1 was cut to 40 characters.", 1))
        # forty characters stay as they are, with no note
        self.assertEqual(cut("FAT2-70170-rogue-" + "a" * 40 + "-0a"), ("a" * 40, None, 0))
        # characters, not bytes: 50 of a two-byte one, and of a three-byte one, cut between characters
        self.assertEqual(cut("FAT2-70170-rogue-" + "%C3%A9" * 50 + "-0a")[0], "é" * 40)
        self.assertEqual(cut("FAT2-70170-rogue-" + "%E5%90%8D" * 50 + "-0a")[0], "名" * 40)
        # the cut keeps no space at its end, as the site's trim does
        self.assertEqual(cut("FAT2-70170-rogue-" + "a" * 39 + "%20" + "b" * 5 + "-0a")[0], "a" * 39)
        # the note names the build: the second here, after one with no points
        self.assertEqual(cut("FAT2-70170-rogue-E-.rogue-" + "a" * 50 + "-0a")[1], "The name of build 2 was cut to 40 characters.")
        self.assertEqual(cut("FAT2-70170-rogue-" + "a" * 50 + "-0a.rogue-" + "b" * 50 + "-0a")[2], 2)

    def test_the_writer_cuts_a_name_to_40_characters_as_the_site_does(self):
        write = L.eval("function(name) return FA.Code.Write({ { cls = 'rogue', name = name, picks = '0a' } }) end")
        self.assertEqual(write("a" * 41), "FAT3-70170-rogue-" + "a" * 40 + "-0a-0")
        self.assertEqual(write("a" * 40), "FAT3-70170-rogue-" + "a" * 40 + "-0a-0")
        self.assertEqual(write("é" * 41), "FAT3-70170-rogue-" + "%C3%A9" * 40 + "-0a-0")   # characters, not bytes
        # what it writes reads back whole, with no note
        read = L.eval("function(t) local b, e, n = FA.Code.Read(t); return b[1].name, #n end")
        self.assertEqual(read(write("b" * 60)), ("b" * 40, 0))

    def test_whitespace_of_every_kind_collapses(self):
        name = L.eval("function(t) local b = assert(FA.Code.Read(t)); return b[1].name end")
        self.assertEqual(name("FAT2-70170-rogue-%20%20Two%20%20%20words%20-0a"), "Two words")
        self.assertEqual(name("FAT2-70170-rogue-Tab%09and%0Anewline%0D%0Aand%0Bform%0Cfeed-0a"), "Tab and newline and form feed")
        # JavaScript's \s, which the site collapses: no-break, Ogham, en/em/thin and the rest of U+2000-200A, the line and
        # paragraph separators, narrow no-break, medium mathematical, ideographic and the byte order mark
        for spaces in ["%C2%A0", "%E1%9A%80", "%E2%80%80", "%E2%80%83", "%E2%80%8A", "%E2%80%A8", "%E2%80%A9", "%E2%80%AF", "%E2%81%9F", "%E3%80%80", "%EF%BB%BF"]:
            self.assertEqual(name("FAT2-70170-rogue-Two" + spaces * 3 + "%20words-0a"), "Two words", spaces)
            self.assertEqual(name("FAT2-70170-rogue-" + spaces + "Two" + spaces + "-0a"), "Two", spaces)
        # what \s doesn't take stays: the next line control, the zero width space, and the letters beside the spaces
        self.assertEqual(name("FAT2-70170-rogue-a%C2%85b-0a"), "a\u0085b")
        self.assertEqual(name("FAT2-70170-rogue-a%E2%80%8Bb-0a"), "a\u200bb")
        self.assertEqual(name("FAT2-70170-rogue-%E2%80%80%E2%80%8B%E2%80%80-0a"), "\u200b")
        self.assertEqual(name("FAT2-70170-rogue-%C3%A0%C2%A0%C3%A1-0a"), "à á")
        # and the writer says it the same way
        write = L.eval("function(name) return FA.Code.Write({ { cls = 'rogue', name = name, picks = '0a' } }) end")
        self.assertEqual(write("\u00a0Two\u3000\u3000words\ufeff"), "FAT3-70170-rogue-Two%20words-0a-0")

    def test_a_name_that_isnt_utf8_is_refused(self):
        read = L.eval("function(t) local b, e = FA.Code.Read(t); return b and b[1].name, e end")
        for bad in ["%FF%FE", "%80", "%C3", "%E2%82", "%C0%80", "%C1%BF", "%E0%80%80", "%ED%A0%80", "%ED%BF%BF", "%F4%90%80%80", "%F5%80%80%80", "%F0%9F%99", "a%C3%28", "%C3%A9%A9"]:
            name, err = read("FAT2-70170-warrior-A" + bad + "-0a")
            self.assertIsNone(name, bad)
            self.assertRegex(err, r"name of build 1 .* cut off", bad)
        # what is UTF-8 reads: two, three and four bytes, and the edges of each
        for good, text in [("%C3%9C", "Ü"), ("%C2%80", "\u0080"), ("%E5%90%8D", "名"), ("%E0%A0%80", "\u0800"), ("%ED%9F%BF", "\ud7ff"),
                           ("%EE%80%80", "\ue000"), ("%F0%9F%99%82", "🙂"), ("%F0%90%80%80", "\U00010000"), ("%F4%8F%BF%BF", "\U0010ffff")]:
            self.assertEqual(read("FAT2-70170-warrior-A" + good + "-0a")[0], "A" + text, good)

    def test_a_version_has_three_digits_at_most_and_a_build_eight(self):
        read = L.eval("function(t) local b, e = FA.Code.Read(t); return b and b[1].build, e end")
        self.assertIn("isn't a build code", read("FAT1234-70170-warrior-A-0a")[1])
        self.assertIn("newer version", read("FAT999-70170-warrior-A-0a-0")[1])
        self.assertIn("newer version", read("FAT100-70170-warrior-A-0a")[1])
        self.assertEqual(read("FAT2-12345678-warrior-A-0a"), (12345678, None))
        self.assertIn("doesn't read", read("FAT2-123456789-warrior-A-0a")[1])
        self.assertIn("doesn't read", read("FAT2-00000000000000000070170-warrior-A-0a")[1])

    def test_a_long_run_of_dots_reads_at_once(self):
        # "%.+$" tries every run of dots in a long code, and is quadratic: 200,000 of them took the site half a minute (#926)
        timed = L.eval("function(t) local c = os.clock(); local b, e = FA.Code.Read(t); return b, e, os.clock() - c end")
        for text in ["FAT2-" + "." * 200000 + "a", "FAT2-70170-warrior-A-0a" + "." * 200000 + "a", "FAT2-70170-warrior-A-0a" + "." * 200000]:
            builds, err, seconds = timed(text)
            self.assertLess(seconds, 1, text[:30])
        self.assertIsNone(timed("FAT2-" + "." * 200000 + "a")[0])
        self.assertEqual(timed("FAT2-70170-warrior-A-0a" + "." * 200000)[0][1].name, "A")   # a code's trailing full stops still go
        self.assertEqual(self.builds("FAT2-70170-warrior-Arms-0a....")[0], [("warrior", "Arms", "0a")])
        self.assertEqual(self.builds("Enjoy FAT2-70170-warrior-Arms-0a.")[0], [("warrior", "Arms", "0a")])

    # ---- version 3, the Talented rank (forever-armoury #1540; the cases are the site's, in test/build-code.test.cjs)
    def ranked(self, text):
        b, e, n = self.read(text)
        self.assertIsNone(e, text)
        return [(x.cls, x.name, x.picks, x.build, x.talented) for x in b.values()], list(n.values())

    def test_the_site_sample_round_trips_byte_for_byte(self):
        # forever-armoury PR 1586: warrior "Arms PvP", game build 70170, eight points, Talented rank 3
        sample = "FAT3-70170-warrior-Arms%20PvP-0a0a0a0b0b0b1c1c-3"
        self.assertEqual(self.ranked(sample), ([("warrior", "Arms PvP", "0a0a0a0b0b0b1c1c", 70170, 3)], []))
        write = L.eval("function(b) return FA.Code.Write({ b }, 70170) end")
        self.assertEqual(write({"cls": "warrior", "name": "Arms PvP", "picks": "0a0a0a0b0b0b1c1c", "talented": 3}), sample)
        write = L.eval("function(text) return FA.Code.Write(assert(FA.Code.Read(text)), 70170) end")
        self.assertEqual(write(sample), sample)

    def test_the_talented_rank_round_trips_zero_to_five(self):
        write = L.eval("function(rank) return FA.Code.Write({ { cls = 'warrior', name = 'Arms PvP', picks = '0a0a0a0b0b0b1c1c', talented = rank } }) end")
        for rank in range(6):
            code = write(rank)
            self.assertEqual(code, "FAT3-70170-warrior-Arms%20PvP-0a0a0a0b0b0b1c1c-" + str(rank))
            self.assertEqual(self.ranked(code)[0], [("warrior", "Arms PvP", "0a0a0a0b0b0b1c1c", 70170, rank)])
        # every build of a paste has its own
        paste = "FAT3-70170-warrior-Arms-0a-3.warrior-Fury-1a1a1b-0.warrior-Prot-2a-5"
        self.assertEqual([b[4] for b in self.ranked(paste)[0]], [3, 0, 5])
        self.assertEqual([b[4] for b in self.ranked(paste + " and " + "FAT3-70170-warrior-Fury-1a1a1b-2")[0]], [3, 0, 5, 2])
        # a build with no points is left out whatever its rank
        self.assertEqual(self.ranked("FAT3-70170-warrior-Empty--4.warrior-Fury-1a1a1b-2"),
                         ([("warrior", "Fury", "1a1a1b", 70170, 2)], ["Left out a build with no talent points."]))

    def test_a_rank_that_is_not_0_to_5_is_written_as_0(self):
        write = L.eval("function(rank) return FA.Code.Write({ { cls = 'mage', name = '', picks = '0a', talented = rank } }) end")
        for bad in [6, -1, 2.5, "3", 10]:
            self.assertEqual(write(bad), "FAT3-70170-mage--0a-0", str(bad))
        self.assertEqual(L.eval("FA.Code.Write({ { cls = 'mage', name = '', picks = '0a' } })"), "FAT3-70170-mage--0a-0")   # none given
        self.assertEqual(L.eval("FA.Code.Write({ { cls = 'mage', name = '', picks = '0a', talented = 5 } }, false)"), "FAT3-0-mage--0a-5")

    def test_older_codes_read_with_rank_0(self):
        self.assertEqual(self.ranked("FAT2-70170-warrior-Arms-0a.warrior-Fury-1a1a1b")[0],
                         [("warrior", "Arms", "0a", 70170, 0), ("warrior", "Fury", "1a1a1b", 70170, 0)])
        self.assertEqual(self.ranked("FAT1-warrior-Arms-0a")[0], [("warrior", "Arms", "0a", None, 0)])
        # a FAT3 build of 0, which is what Write gives for a FAT1- build, is no build
        self.assertEqual(self.ranked("FAT3-0-warrior-Arms-0a-2")[0], [("warrior", "Arms", "0a", None, 2)])

    def test_a_dash_after_a_version_3_code_is_not_part_of_it(self):
        code = "FAT3-70170-warrior-Arms-0a-3"
        for pasted in [code, "here it is - " + code + "-", "here: " + code + ".-", code + ".-.-", "here: " + code + ".", "<" + code + ">"]:
            self.assertEqual(self.ranked(pasted)[0], [("warrior", "Arms", "0a", 70170, 3)], pasted)
        # a version 2 code keeps its dash: it is the name's or picks' end, and the reader refuses it as cut off
        self.assertRegex(self.read("FAT2-70170-warrior-Arms-0a-")[1], r"Build 1 .* doesn't read")

    def test_version_3_errors(self):
        def say(text):
            b, e, _ = self.read(text)
            self.assertIsNone(b, text)
            return e
        for bad in ["FAT3-", "FAT3-70170", "FAT3-warrior-Arms-0a-0", "FAT3-x-warrior-Arms-0a-0"]:
            self.assertRegex(say(bad), r"doesn't read", bad)
        for bad in ["FAT3-70170-warrior-Arms-0a",           # no rank: cut off, or a FAT2 code with its version changed
                    "FAT3-70170-warrior-Arms-0a-0-0", "FAT3-70170-knight-Arms-0a-0", "FAT3-70170-warrior-Arms-0a0-0", "FAT3-70170-warrior-Arms-3a-0"]:
            self.assertRegex(say(bad), r"Build 1 .* doesn't read", bad)
        self.assertRegex(say("FAT3-70170-warrior-Arms-0a-0.warrior-Fury-1a"), r"Build 2 .* doesn't read")
        self.assertRegex(say("FAT3-70170-warrior-Ar%2-0a-0"), r"name of build 1 .* cut off")
        for rank in ["6", "9", "x", "10", "00", "a", "%30"]:
            self.assertEqual(say("FAT3-70170-warrior-Arms-0a-" + rank),
                             "The Talented rank of build 1 in that code isn't a number from 0 to 5. Copy the whole code again.", rank)
        self.assertEqual(say("FAT3-70170-warrior-Arms-0a-0.warrior-Fury-1a-7"),
                         "The Talented rank of build 2 in that code isn't a number from 0 to 5. Copy the whole code again.")
        # the version stays three digits at most, and 4 is from a newer addon
        self.assertIn("newer version", say("FAT4-70170-warrior-Arms-0a-0"))
        self.assertIn("isn't a build code", say("FAT1234-70170-warrior-Arms-0a-0"))
        # a long run of dots and dashes is read at once
        timed = L.eval("function(t) local c = os.clock(); local b, e = FA.Code.Read(t); return b, e, os.clock() - c end")
        builds, err, seconds = timed("FAT3-" + ".-" * 100000 + "a")
        self.assertIsNone(builds)
        self.assertLess(seconds, 1)
        self.assertEqual(len(self.ranked("FAT3-70170-warrior-Arms-0a-0.-.-")[0]), 1)

    def test_points(self):
        points = L.eval("function(p) local t = FA.Code.Points(p); if not t then return nil end local out = {} for i, x in ipairs(t) do out[i] = x.tab .. ':' .. x.cell end return table.concat(out, ' ') end")
        self.assertEqual(points("0001121r"), "1:0 1:1 2:2 2:27")
        self.assertIsNone(points("0"))
        self.assertIsNone(points("3a"))
        self.assertIsNone(points("0s"))


class Talents(unittest.TestCase):
    """The game's talents as trees of cells, from the trait system and from the old API alike."""

    def at(self, tab, cell):
        return L.eval("function(tab, cell) local t = FA.Talents.At(tab, cell); if not t then return nil end return t.name .. ' ' .. t.row .. ',' .. t.col .. ' ' .. t.rank .. '/' .. t.max .. ' #' .. t.node end")(tab, cell)

    def check_trees(self):
        self.assertTrue(L.eval("FA.Talents.Ready()"))
        self.assertEqual(L.eval("function() local out = {} for i, t in ipairs(FA.Talents.Trees()) do out[i] = t.name end return table.concat(out, ' ') end")(), "Arms Fury Protection")
        self.assertRegex(self.at(1, 1), r"^Deflection 1,2 0/5 #")        # tier 1 column 2 -> cell 1
        self.assertRegex(self.at(1, 2), r"^Improved Heroic Strike 1,3 0/3")
        self.assertRegex(self.at(1, 4), r"^Tactical Mastery 2,1")         # tier 2 column 1
        self.assertRegex(self.at(1, 6), r"^Anger Management 2,3")
        self.assertRegex(self.at(1, 11), r"^Sweeping Strikes 3,4")        # a lone talent in column 4
        self.assertRegex(self.at(2, 2), r"^Cruelty 1,3")
        self.assertRegex(self.at(3, 1), r"^Shield Specialization 1,2")
        self.assertRegex(self.at(3, 4), r"^Toughness 2,1")
        self.assertRegex(self.at(3, 11), r"^Last Stand 3,4")
        self.assertIsNone(self.at(1, 0))
        self.assertIsNone(self.at(2, 0))   # Fury's empty first column stays empty
        self.assertIsNone(self.at(4, 1))
        L.run("TREE[1][1][4] = 2; FA.Talents.Forget()")
        self.assertRegex(self.at(1, 1), r"^Deflection 1,2 2/5")
        self.assertEqual(L.eval("FA.Talents.Spent()"), 2)

    def test_trait_nodes_become_cells_by_position(self):
        L.run("RESET('traits')")
        self.check_trees()
        self.assertRegex(self.at(1, 1), r"#101$")   # the node id, for the window's button

    def test_the_old_api_gives_the_same_trees(self):
        L.run("RESET('legacy')")
        self.check_trees()
        self.assertRegex(self.at(1, 1), r"#1$")     # the talent index
        L.run("RESET('traits')")

    def test_not_ready_before_the_game_answers(self):
        L.run("RESET('traits'); API = 'none'")
        self.assertFalse(L.eval("FA.Talents.Ready()"))
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)
        p, why = L.eval("function() local p, why = FA.Progress({ picks = '01' }); return p, why end")()
        self.assertIsNone(p)
        self.assertIn("hasn't given its talents", why)
        L.run("RESET('traits')")

    def test_each_tree_has_its_own_grid(self):
        # Protection drawn closer: with the smallest gap of all three trees, Arms and Fury would sort on its spacing
        L.run("RESET('traits'); NODES_FROM({ { 300, 600, 1500, 600 }, { 4300, 600, 1500, 600 }, { 8300, 500, 1400, 450 } }); FA.Talents.Forget()")
        self.check_trees()

    def test_an_off_grid_node_only_touches_its_own_tree(self):
        L.run("RESET('traits'); NODES[NODE(3, 2)].posX = NODES[NODE(3, 2)].posX + 300; FA.Talents.Forget()")
        self.assertRegex(self.at(1, 1), r"^Deflection 1,2")
        self.assertRegex(self.at(1, 11), r"^Sweeping Strikes 3,4")
        self.assertRegex(self.at(2, 2), r"^Cruelty 1,3")
        dropped = L.eval("function() local out = {} for _, d in ipairs(FA.Talents.View().dropped[3]) do out[#out + 1] = d.talent.name end return table.concat(out, ',') end")()
        # Protection's step halves, so its third and fourth columns land past the fourth, and chat says so
        self.assertEqual(dropped, "Anticipation,Last Stand")
        self.assertIn("2 talents didn't sort into the trees", L.eval("PRINTED"))
        L.run("RESET('traits')")

    def test_the_active_config_falls_back_to_the_spec_group(self):
        L.run("RESET('traits'); NO_ACTIVE = true")
        self.check_trees()
        self.assertEqual(L.eval("FA.Talents.View().configID"), 7)
        ok, said = L.eval("function() return FA.Apply({ picks = '010101' }) end")()   # check_trees left two in Deflection
        self.assertTrue(ok, said)
        self.assertEqual(L.eval("UNSPENT()"), 48)
        L.run("RESET('traits')")

    def test_a_trait_function_the_client_lacks_is_said_once_and_raises_nothing(self):
        L.run("RESET('traits')")
        run = L.eval("""function(ns, name)
          local saved = _G[ns][name]; _G[ns][name] = nil
          local errors = {}
          PRINTED = ""
          SPEC.groups = 2; FAIL_COMMIT = true
          for round = 1, 2 do
            FA.Talents.Forget()
            local ok, err = pcall(function()
              FA.Talents.View(); FA.Talents.Unspent(); FA.Talents.HasStaged(); FA.Talents.OtherSpec(); FA.Talents.Dump()
              FA.Apply({ picks = "0101" }); FA.Talents.CommitFailed(7)
            end)
            if not ok then errors[#errors + 1] = err end
          end
          _G[ns][name] = saved; SPEC.groups = 1; FAIL_COMMIT = false
          return table.concat(errors, "; "), PRINTED
        end""")
        for ns, name in [("C_Traits", n) for n in ["GetConfigInfo", "GetGroupDisplayInfoByTreeID", "GetTreeNodes", "GetNodeInfo", "GetEntryInfo",
                                                    "GetDefinitionInfo", "PurchaseRank", "RollbackConfig"]] + \
                         [("C_ClassTalents", "CommitConfig"), ("C_SpecializationInfo", "GetCombatConfigIDForSpecGroup")]:
            errors, said = run(ns, name)
            self.assertEqual(errors, "", ns + "." + name)
            self.assertEqual(said.count(ns + "." + name), 1, ns + "." + name + ": " + said)
            self.assertIn("This client has no " + ns + "." + name + ", so", said)
            L.run("RESET('traits')")
        # two the addon does without by design, with no line in chat and the fallbacks used
        for name in ["GetTreeCurrencyInfo", "ConfigHasStagedChanges"]:
            errors, said = run("C_Traits", name)
            self.assertEqual((errors, said), ("", ""), name)
            L.run("RESET('traits')")
        # the functions are back: the trees read and Apply spends
        self.assertTrue(L.eval("FA.Talents.Ready()"))
        ok, said = L.eval("function() return FA.Apply({ picks = '0101' }) end")()
        self.assertTrue(ok, said)

    def test_talents_left_out_are_reported(self):
        L.run("RESET('traits')")
        stray = L.eval("EXTRA(1, 300 + 4 * 600, 1500, 'Stray')")         # Arms, column 5
        twin = L.eval("EXTRA(1, 900, 1500, 'Twin')")                       # on Deflection's cell
        deep = L.eval("EXTRA(3, 8300, 1500 + 7 * 600, 'Deep')")            # Protection, row 8
        L.run("FA.Talents.Forget()")
        self.check_trees()                                                  # the rest sorts as before
        dropped = L.eval("function(t) local out = {} for _, d in ipairs(FA.Talents.View().dropped[t]) do out[#out + 1] = d.talent.name .. ': ' .. d.why end return table.concat(out, '; ') end")
        self.assertEqual(dropped(1), "Stray: column 5, outside the four; Twin: on 1,2 with Deflection (node 101)")
        self.assertEqual(dropped(2), "")
        self.assertEqual(dropped(3), "Deep: row 8, below the seventh")
        self.assertIn("3 talents didn't sort into the trees, so builds can't use them. /fa debug lists them.", L.eval("PRINTED"))
        lines = list(L.eval("FA.Talents.Dump()").values())
        self.assertEqual(lines[0], "1. Arms")
        self.assertEqual(lines[1], "   columns 600 apart from x 300 (a full tree's leftmost talent), rows 600 apart from y 1500")
        self.assertIn("   1,2 (1) Deflection 2/5 at 900,1500, node 101", lines)   # check_trees spent two
        self.assertIn("   left out: 1,5 Stray 0/1 at 2700,1500, node %d: column 5, outside the four" % stray, lines)
        self.assertIn("   left out: 1,2 Twin 0/1 at 900,1500, node %d: on 1,2 with Deflection (node 101)" % twin, lines)
        self.assertIn("   left out: 8,1 Deep 0/1 at 8300,5700, node %d: row 8, below the seventh" % deep, lines)
        self.assertIn("   columns 600 apart from x 4300 (from the full trees' spacing), rows 600 apart from y 1500 (rows spaced as another tree's)", lines)
        self.assertEqual(lines[-1], "3 talents left out, marked above.")
        L.run("RESET('traits')")
        lines = list(L.eval("FA.Talents.Dump()").values())
        self.assertEqual(lines[-1], "Every talent has a cell of its own.")


# The warrior's three trees as the site lays them out (public/data/talents.js in forever-armoury, client build 1.60.1.70425): each
# talent is (row, column, max rank, name). The game's window draws the same cells.
SITE_WARRIOR = [
    [  # Arms
        (1, 1, 3, "Improved Heroic Strike"), (1, 2, 5, "Deflection"), (1, 3, 3, "Improved Rend"),
        (2, 1, 2, "Improved Charge"), (2, 2, 5, "Improved Tactical Mastery"), (2, 4, 2, "Improved Overpower"),
        (3, 2, 1, "Anger Management"), (3, 3, 3, "Deep Wounds"), (4, 1, 1, "Spearing Strike"),
        (4, 2, 3, "Two-Handed Weapon Specialization"), (4, 3, 2, "Impale"), (5, 1, 5, "Bloodthrill"),
        (5, 2, 1, "Sweeping Strikes"), (5, 3, 5, "Weaponmaster"), (6, 1, 2, "Improved Slam"),
        (6, 3, 3, "Improved Hamstring"), (7, 2, 1, "Mortal Strike"),
    ],
    [  # Fury
        (1, 2, 5, "Booming Voice"), (1, 3, 5, "Cruelty"), (2, 2, 5, "Lingering Rage"),
        (2, 3, 5, "Unbridled Wrath"), (3, 1, 3, "Furious Precision"), (3, 2, 1, "Piercing Howl"),
        (3, 3, 3, "Blood Craze"), (4, 1, 5, "Dual Wield Specialization"), (4, 2, 1, "Raging Blows"),
        (4, 3, 5, "Enrage"), (4, 4, 2, "Improved Execute"), (5, 1, 2, "Improved Berserker Rage"),
        (5, 2, 1, "Death Wish"), (5, 4, 2, "Improved Intercept"), (6, 2, 5, "Flurry"),
        (6, 3, 2, "Gore Drinker"), (7, 2, 1, "Bloodthirst"),
    ],
    [  # Protection
        (1, 1, 2, "Improved Bloodrage"), (1, 2, 5, "Shield Specialization"), (1, 3, 5, "Iron Will"),
        (2, 1, 5, "Anticipation"), (2, 3, 3, "Improved Revenge"), (2, 4, 3, "Improved Thunder Clap"),
        (3, 1, 1, "Last Stand"), (3, 2, 2, "Master of Defense"), (3, 3, 3, "Improved Disarm"),
        (3, 4, 3, "Defiance"), (4, 1, 3, "Improved Sunder Armor"), (4, 2, 1, "Vanguard"),
        (4, 3, 2, "Improved Shield Bash"), (5, 1, 2, "Improved Shield Wall"), (5, 2, 1, "Concussion Blow"),
        (5, 3, 3, "Focused Rage"), (6, 3, 5, "Bastion"), (7, 2, 1, "Shield Slam"),
    ],
]


# Where the trees' first columns sit in the live client's positions (the debug output of the first beta try): 600 apart, the
# trees thousands apart.
LIVE_GRID = "{ { 1020, 600, 1500, 600 }, { 5020, 600, 1500, 600 }, { 9080, 600, 1500, 600 } }"


def live_warrior(max_ranks=False, groups=True, entry=True, total=False):
    """Swaps the whole warrior into the game stub, placed as the live client has it: groups True (one a node), "many" (four a
    node, the tree's the third: what the beta gave) or False (none); max_ranks True for no maxRanks (the count only in the
    entry, or totalMaxRanks)."""
    trees = "{" + ",".join("{" + ",".join('{ %s, %d, %d, 0, %d }' % (json.dumps(name), row, col, mx) for row, col, mx, name in tree) + "}"
                           for tree in SITE_WARRIOR) + "}"
    L.run("TREE = %s; NODES_FROM(%s); NO_MAX = %s; TOTAL = %s; NO_ENTRY = %s; NO_GROUP = %s; FA.Talents.Forget()" % (
        trees, LIVE_GRID, "true" if max_ranks else "false", "true" if total else "false", "false" if entry else "true",
        "{ all = true }" if groups is False else "{}"))
    L.run("MANY_GROUPS = %s" % ("true" if groups == "many" else "false"))


def site_node(tab, row, col):
    return L.eval("function(tab, row, col) for id, n in pairs(NODES) do if n.tab == tab and n.talent[2] == row and n.talent[3] == col then return id end end end")(tab, row, col)


class EveryNode(unittest.TestCase):
    """Issue #1590: the live client's nodes have maxRanks 0 and no groups, and every one is still read and sorted."""

    def setUp(self):
        L.run("RESET('traits')")

    def check_site(self, counts=(17, 17, 18), max_known=True):
        """Every talent of the site's warrior is at the cell the site names, with its name and rank count."""
        self.assertEqual([len(t) for t in SITE_WARRIOR], list(counts))
        at = L.eval("function(tab, cell) local t = FA.Talents.At(tab, cell); if not t then return nil end return t.name, t.max, t.row, t.col end")
        for tab, tree in enumerate(SITE_WARRIOR, 1):
            for row, col, mx, name in tree:
                self.assertEqual(tuple(at(tab, (row - 1) * 4 + col - 1)), (name, mx if max_known else None, row, col), (tab, row, col, name))
        view_cells = L.eval("function() local out = {} for tab, cells in ipairs(FA.Talents.View().cells) do local n = 0 for _ in pairs(cells) do n = n + 1 end out[tab] = n end return out[1], out[2], out[3] end")()
        self.assertEqual(tuple(view_cells), counts)
        self.assertEqual(L.eval("function() local out = {} for t = 1, 3 do out[t] = #FA.Talents.View().dropped[t] end return table.concat(out, ',') end")(), "0,0,0")

    def test_a_node_with_several_groups_goes_to_the_tree_whose_group_is_among_them(self):
        # the beta's dump: every node has maxRanks and is visible, but has 3 to 7 groups, the display group not the first
        live_warrior(groups="many")
        self.check_site()
        counts = L.eval("function() local v = FA.Talents.View(); return v.byPosition[1], v.byPosition[2], v.byPosition[3], #v.skipped end")()
        self.assertEqual(tuple(counts), (0, 0, 0, 0))
        nodes = list(L.eval("FA.Talents.DumpNodes()").values())
        self.assertEqual(nodes[1], "node 101 posX 1020 posY 1500 maxRanks 3 totalMaxRanks nil groupIDs 4 [5001 5002 10=Arms 5003] entryIDs 1 isVisible true type 0 subTreeID nil -> tree 1 Arms (group 10)")
        self.assertEqual(L.eval("FA.Talents.Dump()[#FA.Talents.Dump()]"), "Every talent has a cell of its own.")
        # a node whose groups name two of the trees takes the first, and /fa debug nodes says so
        node = site_node(2, 4, 3)   # Enrage
        L.run("BOTH_TREES[%d] = true; FA.Talents.Forget()" % node)
        self.check_site()
        line = [l for l in L.eval("FA.Talents.DumpNodes()").values() if l.startswith("node %d " % node)][0]
        self.assertIn("groupIDs 2 [20=Fury 30=Protection]", line)
        self.assertTrue(line.endswith("-> tree 2 Fury (group 20, the first of its groups that is a tree's; group 30 is another tree's too)"), line)

    def test_a_tree_whose_nodes_all_lack_a_group_still_sorts_when_the_others_have_them(self):
        for lacking in (3, 2, 1):   # Protection (the last tree), Fury (the middle), Arms (the first)
            live_warrior(max_ranks=True)
            for row, col, _, _ in SITE_WARRIOR[lacking - 1]:
                L.run("NO_GROUP[%d] = true" % site_node(lacking, row, col))
            L.run("FA.Talents.Forget()")
            self.check_site()
            by_position = tuple(L.eval("function() local v = FA.Talents.View(); return v.byPosition[1], v.byPosition[2], v.byPosition[3] end")())
            self.assertEqual(by_position, tuple(len(t) if i == lacking - 1 else 0 for i, t in enumerate(SITE_WARRIOR)))
            first = [l for l in L.eval("FA.Talents.DumpNodes()").values() if l.startswith("node %d " % site_node(lacking, *SITE_WARRIOR[lacking - 1][0][:2]))][0]
            self.assertIn("no group, and no node of tree %d has one: split by the widest gaps in x" % lacking, first)
        # and its leftmost node, and a node of another tree that sits next to the gap, keep to their own trees
        live_warrior(max_ranks=True)
        for row, col, _, _ in SITE_WARRIOR[2]:
            L.run("NO_GROUP[%d] = true" % site_node(3, row, col))
        L.run("NO_GROUP[%d] = true; FA.Talents.Forget()" % site_node(2, 3, 1))   # Furious Precision, Fury's column 1
        self.check_site()

    def test_a_node_with_an_x_and_no_y_is_left_unread_without_a_lua_error(self):
        live_warrior(max_ranks=True)
        node = site_node(1, 4, 2)
        L.run("NO_POSY[%d] = true; FA.Talents.Forget()" % node)
        lines = list(L.eval("FA.Talents.Dump()").values())
        self.assertIn("left unread: node %d: no position" % node, lines)
        self.assertEqual(sum(1 for l in L.eval("FA.Talents.DumpNodes()").values() if "not read: no position" in l), 1)

    def test_nodes_with_no_maxranks_and_no_group_read_and_sort(self):
        live_warrior(max_ranks=True, groups=False)
        self.check_site()
        counts = L.eval("function() local v = FA.Talents.View(); return v.byPosition[1], v.byPosition[2], v.byPosition[3], #v.skipped end")()
        self.assertEqual(tuple(counts), (17, 17, 18, 0))   # every node went by its x
        lines = list(L.eval("FA.Talents.Dump()").values())
        self.assertIn("   17 nodes here had no group the game's list knows, so went by position (/fa debug nodes says why)", lines)
        self.assertEqual(lines[-1], "Every talent has a cell of its own.")
        self.assertNotIn("didn't sort", L.eval("PRINTED"))

    def test_the_leftmost_node_having_no_group_leaves_its_tree_starting_at_column_1(self):
        # the nodes that give each tree its first column have no group: Improved Heroic Strike (Arms 1,1), Furious Precision
        # (Fury 3,1), Improved Bloodrage (Protection 1,1); the rest of the trees keep theirs
        live_warrior(max_ranks=True)
        for tab, row, col in ((1, 1, 1), (2, 3, 1), (3, 1, 1)):
            L.run("NO_GROUP[%d] = true" % site_node(tab, row, col))
        L.run("FA.Talents.Forget()")
        self.check_site()
        self.assertEqual(tuple(L.eval("function() local v = FA.Talents.View(); return v.byPosition[1], v.byPosition[2], v.byPosition[3] end")()), (1, 1, 1))
        self.assertEqual(L.eval("FA.Talents.View().grid[2].originX"), 5020)   # Fury's column 1, not Cruelty's
        self.assertEqual(L.eval("FA.Talents.At(2, 2).name"), "Cruelty")             # column 3 in the window: cell 2, not cell 0
        self.assertEqual(L.eval("FA.Talents.At(2, 8).name"), "Furious Precision")   # row 3, column 1

    def test_a_group_the_trees_list_doesnt_have_goes_by_position(self):
        live_warrior(max_ranks=True)
        node = site_node(3, 5, 2)   # Concussion Blow
        L.run("UNKNOWN_GROUP[%d] = 777; FA.Talents.Forget()" % node)
        self.check_site()
        line = [l for l in L.eval("FA.Talents.DumpNodes()").values() if l.startswith("node %d " % node)][0]
        self.assertIn("-> tree 3 Protection (its group is not one of the trees', so by x: within 9080 to 10880)", line)

    def test_the_rank_count_comes_from_maxranks_else_totalmaxranks_else_the_entry(self):
        live_warrior(max_ranks=False)
        self.check_site()                                   # maxRanks as the docs have it
        live_warrior(max_ranks=True, total=True, entry=False)
        self.check_site()                                   # maxRanks 0, totalMaxRanks has it
        live_warrior(max_ranks=True)
        self.check_site()                                   # maxRanks 0 and no total: the entry's
        live_warrior(max_ranks=True, entry=False)
        self.check_site(max_known=False)                    # no count anywhere: every cell is there, its max unknown
        lines = list(L.eval("FA.Talents.Dump()").values())
        self.assertIn("   1,2 (1) Deflection 0/? at 1620,1500, node %d" % site_node(1, 1, 2), lines)

    def test_a_node_the_window_skips_is_left_unread_and_said(self):
        live_warrior(max_ranks=True, groups=False)
        node = site_node(3, 7, 2)   # Shield Slam
        L.run("HIDDEN[%d] = true; FA.Talents.Forget()" % node)
        self.assertIsNone(L.eval("FA.Talents.At(3, 25)"))
        self.assertEqual(L.eval("#FA.Talents.View().skipped"), 1)
        lines = list(L.eval("FA.Talents.Dump()").values())
        self.assertIn("left unread: node %d at 9680,5100: isVisible is false, which the window skips too" % node, lines)
        self.assertEqual(lines[-1], "Every talent has a cell of its own.")   # the rest sorts
        nodes = list(L.eval("FA.Talents.DumpNodes()").values())
        self.assertTrue(any(n.startswith("node %d " % node) and n.endswith("-> not read: isVisible is false, which the window skips too") for n in nodes))

    def test_every_node_is_split_by_the_widest_gaps_when_none_has_a_group(self):
        live_warrior(max_ranks=True, groups=False)
        # Fury's first column is empty in the small tree; here the whole trees are in, and the gaps between trees are the widest
        why = [l for l in L.eval("FA.Talents.DumpNodes()").values() if l.startswith("node %d " % site_node(2, 1, 3))][0]
        self.assertTrue(why.endswith("-> tree 2 Fury (no group, and no node has one: split by the widest gaps in x)"), why)

    def test_debug_nodes_prints_every_node_raw(self):
        live_warrior(max_ranks=True, groups=False)
        L.run("PRINTED = ''; SlashCmdList.FOREVERARMOURY('debug nodes')")
        printed = [l.replace("|cffffd100Forever Armoury:|r ", "") for l in L.eval("PRINTED").strip().split("\n")]
        self.assertEqual(printed[0], "52 nodes in config 7's tree; in groupIDs a tree's group is marked with its name.")
        node_lines = [l for l in printed if l.startswith("node ")]
        self.assertEqual(len(node_lines), 52)
        self.assertEqual(node_lines[0], "node 101 posX 1020 posY 1500 maxRanks 0 totalMaxRanks nil groupIDs 0 entryIDs 1 isVisible true type 0 subTreeID nil"
                                        " -> tree 1 Arms (no group, and no node has one: split by the widest gaps in x)")
        self.assertEqual(len({l.split(" ")[1] for l in node_lines}), 52)
        # with the groups in place it says the group
        live_warrior(max_ranks=False)
        first = L.eval("FA.Talents.DumpNodes()[2]")
        self.assertEqual(first, "node 101 posX 1020 posY 1500 maxRanks 3 totalMaxRanks nil groupIDs 1 [10=Arms] entryIDs 1 isVisible true type 0 subTreeID nil -> tree 1 Arms (group 10)")
        # and /fa debug stays what it was
        L.run("PRINTED = ''; SlashCmdList.FOREVERARMOURY('debug')")
        self.assertIn("1. Arms", L.eval("PRINTED"))
        self.assertNotIn("posX", L.eval("PRINTED"))
        self.assertIn("/fa debug nodes", L.eval("(function() PRINTED = ''; SlashCmdList.FOREVERARMOURY('help'); return PRINTED end)()"))

    def test_debug_nodes_before_the_game_answers(self):
        L.run("API = 'none'")
        self.assertIn("hasn't given its talents", L.eval("FA.Talents.DumpNodes()[1]"))
        L.run("RESET('traits')")

    def test_builds_follow_on_the_live_nodes(self):
        live_warrior(max_ranks=True, groups=False)
        # Fury 3,1 is cell 8 of tree 2: before, with the leftmost nodes missing, Fury's cells were two columns off
        plan = L.eval("function() local list = assert(FA.PlanApply({ picks = '1218' })); local out = {} for i, t in ipairs(list) do out[i] = t.name end return table.concat(out, ',') end")()
        self.assertEqual(plan, "Cruelty,Furious Precision")
        L.run("PLAYER.level = 60")
        ok, said = L.eval("function() return FA.Apply({ picks = '1211' }) end")()   # (the game's tiers keep a third-row talent for later)
        self.assertTrue(ok, said)
        self.assertEqual(said, "Cruelty, Booming Voice")
        L.run("FA.Talents.Committed(7)")   # the game says the commit went through
        # Shield Slam isn't there (the window skips it): the pick is marked, the others carry on
        node = site_node(3, 7, 2)
        live_warrior(max_ranks=True, groups=False)
        L.run("HIDDEN[%d] = true; FA.Talents.Forget()" % node)
        p = L.eval("function() local p = FA.Progress({ picks = '12' .. '2p' .. '18' }); return #p.unplaced, p.unplaced[1].n, p.unplaced[1].tab, p.unplaced[1].cell, #p.left, p.next.talent.name end")()
        self.assertEqual(tuple(p), (1, 2, 3, 25, 2, "Cruelty"))


class Unplaced(unittest.TestCase):
    """A pick that doesn't place is marked, not fatal: Progress, the strip's plan and Apply carry on with the rest."""

    def setUp(self):
        L.run("RESET('traits'); PLAYER.level = 60")

    def progress(self, picks):
        return L.eval("""function(picks)
          local p, why = FA.Progress({ picks = picks })
          if not p then return why end
          local un, left = {}, {}
          for i, u in ipairs(p.unplaced) do un[i] = u.n .. '@' .. u.tab .. ':' .. u.cell .. '/' .. u.level end
          for i, x in ipairs(p.left) do left[i] = x.n end
          return table.concat(un, ' ') .. '|' .. table.concat(left, ' ') .. '|' .. (p.next and p.next.n or '-') .. '|' .. (p.blocked and p.blocked.n or '-') .. '|' .. p.points .. '|' .. p.off
        end""")(picks)

    # Arms in the small tree: cell 0 and cell 12 have no talent; Deflection is cell 1, Tactical Mastery cell 4
    def test_progress_lists_what_it_cant_place_and_keeps_the_rest(self):
        self.assertEqual(self.progress("01" + "00" + "01" + "0c"), "2@1:0/11 4@1:12/13|1 3|1|2|4|0")
        self.assertEqual(self.progress("0101"), "|1 2|1|-|2|0")

    def test_several_unplaced_picks_and_taken_points(self):
        L.run("TREE[1][1][4] = 1; FA.Talents.Forget()")   # Deflection 1/5
        self.assertEqual(self.progress("00" + "01" + "01" + "1f" + "04"), "1@1:0/10 4@2:15/13|3 5|3|1|5|0")
        # the unplaced picks don't count as points the character has off the build
        L.run("TREE[1][2][4] = 1; FA.Talents.Forget()")
        self.assertEqual(L.eval("FA.Progress({ picks = '0001' }).off"), 1)

    def test_a_pick_of_another_build_number_that_isnt_in_the_trees(self):
        # a code from a newer client with a talent this one lacks in tree 3: the build still works
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT3-70200-warrior-Newer-0101" + "2r" + "0404-0')))")
        build = L.eval("FA.BuildsFor('warrior')[1]")
        p = L.eval("function(b) local p = FA.Progress(b); return #p.unplaced, p.unplaced[1].tab, p.unplaced[1].cell, p.next.talent.name end")(build)
        self.assertEqual(tuple(p), (1, 3, 27, "Deflection"))

    def test_apply_stops_at_the_first_unplaced_pick(self):
        L.run("PLAYER.level = 14")   # five points
        plan = L.eval("""function(picks)
          local list, why, p, stopped = FA.PlanApply({ picks = picks })
          if not list then return nil, why end
          local out = {} for i, t in ipairs(list) do out[i] = t.name end
          return table.concat(out, ','), stopped and (stopped.tab .. ':' .. stopped.cell) or 'none'
        end""")
        self.assertEqual(tuple(plan("01" + "01" + "00" + "01" + "0c")), ("Deflection,Deflection", "1:0"))
        self.assertEqual(tuple(plan("01" + "01")), ("Deflection,Deflection", "none"))       # nothing off the trees: not cut
        self.assertEqual(tuple(plan("01" + "01" + "00")), ("Deflection,Deflection", "none"))  # nothing after it to be cut
        text = plan("00" + "01")
        self.assertEqual(text[0], None)
        self.assertEqual(text[1], "Apply stops at Arms row 1, column 1, a talent your trees don't have, so there is nothing to spend before it.")
        ok, said, stopped = L.eval("function() local ok, said, stopped = FA.Apply({ picks = '01010001' }); return ok, said, stopped and stopped.cell end")()
        self.assertTrue(ok, said)
        self.assertEqual((said, stopped), ("Deflection x2", 0))
        self.assertEqual(L.eval("FA.Talents.Spent()"), 2)    # only the two before the pick off the trees
        self.assertEqual(list(L.eval("LOG").values()), ["buy Deflection", "buy Deflection", "commit"])
        L.run("FA.Talents.Committed(7)")

    def test_the_unplaced_text_counts_talents_once_each(self):
        text = L.eval("function(picks) return FA.UnplacedText(FA.Progress({ picks = picks }).unplaced) end")
        self.assertEqual(text("00"), "1 talent of this build isn't in your trees: Arms row 1, column 1")
        self.assertEqual(text("000000" + "0c"), "4 points on 2 talents of this build aren't in your trees: Arms row 1, column 1; Arms row 4, column 1")
        self.assertEqual(text("00" + "0c" + "0d" + "0e" + "0e"), "5 points on 4 talents of this build aren't in your trees: Arms row 1, column 1; Arms row 4, column 1; Arms row 4, column 2; and 1 more")
        self.assertIsNone(text("0101"))

    def test_every_pick_placed_is_unchanged(self):
        ok, said = L.eval("function() return FA.Apply({ picks = '0101' }) end")()    # two answers, not three
        self.assertEqual((ok, said), (True, "Deflection x2"))
        L.run("FA.Talents.Committed(7)")

    def test_the_strip_plan_has_the_unplaced_picks_in_their_place(self):
        L.run("TREE[1][1][4] = 1; FA.Talents.Forget()")
        plan = L.eval("""function(picks, offset, count)
          local p = FA.Progress({ picks = picks })
          local list, above, below, nextAt, total = FA.StripPlan(p, offset, count)
          local out = {}
          for i, e in ipairs(list) do out[i] = e.kind .. ':' .. e.n .. (e.talent and '' or ('@' .. e.tab .. ',' .. e.cell)) end
          return table.concat(out, ' '), above, below, nextAt, total
        end""")
        picks = "01" + "00" + "01" + "01" + "0c" + "01"
        self.assertEqual(tuple(plan(picks, 0, 9)), ("taken:1 unplaced:2@1,0 next:3 coming:4 unplaced:5@1,12 coming:6", 0, 0, 3, 6))
        # from an offset, a count of them; the offset is held to what the order has room for
        self.assertEqual(tuple(plan(picks, 1, 3)), ("unplaced:2@1,0 next:3 coming:4", 1, 2, 3, 6))
        self.assertEqual(tuple(plan(picks, 4, 3)), ("coming:4 unplaced:5@1,12 coming:6", 3, 0, 3, 6))
        self.assertEqual(tuple(plan(picks, -2, 2)), ("taken:1 unplaced:2@1,0", 0, 4, 3, 6))
        self.assertEqual(tuple(plan(picks, 0, 0)), ("", 0, 6, 3, 6))   # none asked for: where the next is, and how many there are
        self.assertEqual(tuple(plan("01" + "01", 0, 5)), ("taken:1 next:2", 0, 0, 2, 2))
        # every point taken: no next
        L.run("TREE[1][1][4] = 2; FA.Talents.Forget()")
        self.assertEqual(tuple(plan("01" + "01", 0, 5)), ("taken:1 taken:2", 0, 0, None, 2))


class Builds(unittest.TestCase):
    def setUp(self):
        L.run("RESET('traits')")

    def test_add_find_forget_and_export(self):
        add = L.eval("function(text) local b = assert(FA.Code.Read(text)); return FA.AddBuilds(b) end")
        self.assertEqual(add("FAT1-warrior-Arms-0101.warrior-Fury-1a1a.mage-Frost-2b"), (2, 1))
        names = L.eval("function() local out = {} for _, b in ipairs(FA.BuildsFor('warrior')) do out[#out + 1] = b.id .. '=' .. b.name .. ':' .. b.picks end return table.concat(out, ' ') end")
        self.assertEqual(names(), "1=Arms:0101 2=Fury:1a1a")
        # the same name and points again is the same build, with its id
        self.assertEqual(add("FAT1-warrior-Arms-0101"), (1, 0))
        self.assertEqual(names(), "1=Arms:0101 2=Fury:1a1a")
        # the same name with other points is another build
        self.assertEqual(add("FAT1-warrior-Arms-010102"), (1, 0))
        self.assertEqual(names(), "1=Arms:0101 2=Fury:1a1a 4=Arms:010102")
        self.assertEqual(L.eval("FA.ExportCode()"), "FAT3-0-warrior-Arms-0101-0.warrior-Fury-1a1a-0.warrior-Arms-010102-0")   # FAT1- in, FAT3- out, build 0 and rank 0
        L.run("FA.SetActive(2)")
        self.assertEqual(L.eval("FA.ActiveBuild().name"), "Fury")
        self.assertTrue(L.eval("FA.ForgetBuild('warrior', 2)"))
        self.assertIsNone(L.eval("FA.ActiveBuild()"))
        self.assertEqual(names(), "1=Arms:0101 4=Arms:010102")
        self.assertFalse(L.eval("FA.ForgetBuild('warrior', 9)"))

    def test_builds_with_one_name_keep_each_their_picks(self):
        add = L.eval("function(text) local b = assert(FA.Code.Read(text)); return FA.AddBuilds(b) end")
        names = L.eval("function() local out = {} for _, b in ipairs(FA.BuildsFor('warrior')) do out[#out + 1] = b.id .. '=' .. b.name .. ':' .. b.picks .. '@' .. tostring(b.build) end return table.concat(out, ' ') end")
        # two builds of one name in one code, and then in another
        self.assertEqual(add("FAT2-70170-warrior-Arms-0101.warrior-Arms-0202"), (2, 0))
        self.assertEqual(names(), "1=Arms:0101@70170 2=Arms:0202@70170")
        self.assertEqual(add("FAT2-70170-warrior-Arms-0303"), (1, 0))
        self.assertEqual(names(), "1=Arms:0101@70170 2=Arms:0202@70170 3=Arms:0303@70170")
        # the same name and points updates the one, its game build with it, and keeps its id
        self.assertEqual(add("FAT2-70200-warrior-Arms-0202"), (1, 0))
        self.assertEqual(names(), "1=Arms:0101@70170 2=Arms:0202@70200 3=Arms:0303@70170")
        # builds with no name are told apart by their points too
        self.assertEqual(add("FAT1-warrior--0a0a.warrior--0b0b"), (2, 0))
        self.assertEqual(add("FAT1-warrior--0a0a"), (1, 0))
        self.assertEqual(names(), "1=Arms:0101@70170 2=Arms:0202@70200 3=Arms:0303@70170 4=:0a0a@false 5=:0b0b@false")

    def test_import_keeps_each_builds_game_build(self):
        add = L.eval("function(text) local b = assert(FA.Code.Read(text)); return FA.AddBuilds(b) end")
        add("FAT2-70009-warrior-Arms-0101.warrior-Prot-2121 FAT2-70170-warrior-Fury-1a1a FAT1-warrior-Old-0202")
        builds = L.eval("function() local out = {} for _, b in ipairs(FA.BuildsFor('warrior')) do out[#out + 1] = b.name .. '@' .. tostring(b.build) end return table.concat(out, ' ') end")
        self.assertEqual(builds(), "Arms@70009 Prot@70009 Fury@70170 Old@false")
        # a code per game build, a line each, in the order the first of each comes
        self.assertEqual(L.eval("FA.ExportCode()").split("\n"), [
            "FAT3-70009-warrior-Arms-0101-0.warrior-Prot-2121-0", "FAT3-70170-warrior-Fury-1a1a-0", "FAT3-0-warrior-Old-0202-0"])
        # Export reads back as it came: every build, each with its build
        back = L.eval("function() local out = {} for _, b in ipairs(assert(FA.Code.Read(FA.ExportCode()))) do out[#out + 1] = b.name .. '@' .. tostring(b.build) end return table.concat(out, ' ') end")
        self.assertEqual(back(), "Arms@70009 Prot@70009 Fury@70170 Old@nil")
        # pasting Arms again from the game's build moves it to that build's code
        add("FAT2-70170-warrior-Arms-0101")
        self.assertEqual(L.eval("FA.ExportCode()").split("\n"), [
            "FAT3-70170-warrior-Arms-0101-0.warrior-Fury-1a1a-0", "FAT3-70009-warrior-Prot-2121-0", "FAT3-0-warrior-Old-0202-0"])
        # a build kept before builds were (0.2) is the game's, in the game build's code
        L.run("table.insert(FA.BuildsFor('warrior'), { id = 99, name = 'Kept', picks = '0303' })")
        self.assertEqual(L.eval("FA.ExportCode()").split("\n")[0], "FAT3-70170-warrior-Arms-0101-0.warrior-Fury-1a1a-0.warrior-Kept-0303-0")

    def progress(self, picks):
        return L.eval("function(picks) local p, why = FA.Progress({ picks = picks }); if not p then return nil, why end "
                      "return { n = p.next and p.next.n, name = p.next and p.next.talent.name, rank = p.next and p.next.rank, level = p.next and p.next.level, "
                      "tab = p.next and p.next.talent.tab, points = p.points, spent = p.spent, off = p.off, due = p.due } end")(picks)

    def test_next_talent_walks_the_build_in_order(self):
        # three Deflection, one Improved Heroic Strike, two Cruelty
        picks = "010101021212"
        p = self.progress(picks)
        self.assertEqual((p.n, p.name, p.rank, p.level, p.tab, p.points, p.spent, p.off, p.due), (1, "Deflection", 1, 10, 1, 6, 0, 0, 6))
        L.run("TREE[1][1][4] = 2; FA.Talents.Forget()")   # two points in Deflection
        p = self.progress(picks)
        self.assertEqual((p.n, p.name, p.rank, p.level, p.spent, p.off), (3, "Deflection", 3, 12, 2, 0))
        L.run("TREE[1][1][4] = 3; TREE[1][2][4] = 1; FA.Talents.Forget()")
        p = self.progress(picks)
        self.assertEqual((p.n, p.name, p.rank, p.level, p.tab), (5, "Cruelty", 1, 14, 2))
        L.run("TREE[2][2][4] = 2; FA.Talents.Forget()")
        p = self.progress(picks)
        self.assertIsNone(p.n)
        self.assertEqual((p.spent, p.off), (6, 0))

    def test_points_outside_the_build_are_counted(self):
        L.run("TREE[1][1][4] = 1; TREE[3][1][4] = 2; FA.Talents.Forget()")   # one planned, two not
        p = self.progress("010101")
        self.assertEqual((p.n, p.spent, p.off), (2, 3, 2))
        L.run("TREE[1][1][4] = 4; FA.Talents.Forget()")   # a rank past the plan's three
        p = self.progress("010101")
        self.assertEqual((p.n, p.spent, p.off), (None, 6, 3))

    def test_due_follows_the_level(self):
        L.run("PLAYER.level = 11")
        p = self.progress("010101")
        self.assertEqual((p.due, p.n, p.level), (2, 1, 10))
        L.run("PLAYER.level = 5")
        self.assertEqual(self.progress("010101").due, 0)

    def test_talented_moves_the_first_point_earlier(self):
        self.assertEqual(L.eval("FA.FirstLevel()"), 10)
        L.run("TALENTED = 3; PLAYER.level = 8")   # three ranks: the first point at level 7
        self.assertEqual(self.rank(), (3, "game"))
        p = self.progress("010101")
        self.assertEqual((p.due, p.n, p.level), (2, 1, 7))
        L.run("TALENTED = 5; PLAYER.level = 5")
        self.assertEqual(self.progress("010101").due, 1)
        names = L.eval("function() local list = assert(FA.PlanApply({ picks = '010101' })); return #list end")()
        self.assertEqual(names, 1)
        L.run("TALENTED = false")                 # the game won't say, and the build doesn't: no ranks
        self.assertEqual(L.eval("FA.FirstLevel()"), 10)
        self.assertEqual(self.progress("010101").due, 0)

    def rank(self, build="nil"):
        return L.eval("function() return FA.TalentedRank(" + build + ") end")()

    def test_import_keeps_each_builds_talented_rank(self):
        add = L.eval("function(text) local b = assert(FA.Code.Read(text)); return FA.AddBuilds(b) end")
        ranks = L.eval("function() local out = {} for _, b in ipairs(FA.BuildsFor('warrior')) do out[#out + 1] = b.name .. '=' .. tostring(b.talented) end return table.concat(out, ' ') end")
        add("FAT3-70170-warrior-Arms-0101-3.warrior-Fury-1a1a-0 FAT2-70170-warrior-Old-0202 FAT1-warrior-Older-0303")
        self.assertEqual(ranks(), "Arms=3 Fury=0 Old=0 Older=0")
        # the same name and points again updates the rank, as it does the game build, and keeps the id
        add("FAT3-70170-warrior-Arms-0101-5")
        self.assertEqual(ranks(), "Arms=5 Fury=0 Old=0 Older=0")
        self.assertEqual(L.eval("FA.BuildsFor('warrior')[1].id"), 1)
        # a build kept by an older addon has none
        L.run("table.insert(FA.BuildsFor('warrior'), { id = 99, name = 'Kept', picks = '0404' })")
        self.assertIn("Kept=nil", ranks())

    def test_export_writes_each_builds_talented_rank(self):
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT3-70170-warrior-Arms-0101-3.warrior-Fury-1a1a-0.warrior-Prot-2121-5 FAT2-70170-warrior-Old-0202 FAT1-warrior-Older-0303')))")
        self.assertEqual(L.eval("FA.ExportCode()").split("\n"), [
            "FAT3-70170-warrior-Arms-0101-3.warrior-Fury-1a1a-0.warrior-Prot-2121-5.warrior-Old-0202-0", "FAT3-0-warrior-Older-0303-0"])
        # and it reads back with the same ranks
        back = L.eval("function() local out = {} for _, b in ipairs(assert(FA.Code.Read(FA.ExportCode()))) do out[#out + 1] = b.name .. '=' .. b.talented end return table.concat(out, ' ') end")
        self.assertEqual(back(), "Arms=3 Fury=0 Prot=5 Old=0 Older=0")
        # a build kept before ranks were is written with 0
        L.run("table.insert(FA.BuildsFor('warrior'), { id = 99, name = 'Kept', picks = '0404' })")
        self.assertIn("warrior-Kept-0404-0", L.eval("FA.ExportCode()"))

    def test_a_damaged_talented_rank_is_dropped(self):
        L.run("FA.db.builds.warrior = { { id = 1, name = 'A', picks = '0101', talented = 9 }, { id = 2, name = 'B', picks = '0101', talented = 'x' }, "
              "{ id = 3, name = 'C', picks = '0101', talented = 2.5 }, { id = 4, name = 'D', picks = '0101', talented = 4 } }")
        self.assertEqual(tuple(L.eval("function() return FA.RepairBuilds() end")()), (0, 3))
        self.assertEqual(L.eval("function() local out = {} for _, b in ipairs(FA.db.builds.warrior) do out[#out + 1] = tostring(b.talented) end return table.concat(out, ' ') end")(), "nil nil nil 4")

    def test_the_due_level_uses_the_games_rank_then_the_builds_then_none(self):
        self.assertEqual(self.rank("{ talented = 2 }"), (0, "game"))        # the game says 0: a 0 it gives is a 0
        L.run("TALENTED = 3")
        self.assertEqual(self.rank("{ talented = 1 }"), (3, "game"))        # the game over the build
        self.assertEqual(self.rank(), (3, "game"))
        L.run("TALENTED = false")                                           # the game won't say
        self.assertEqual(self.rank("{ talented = 4 }"), (4, "build"))
        self.assertEqual(self.rank("{ talented = 0 }"), (0, "build"))
        self.assertEqual(self.rank("{}"), (0, "none"))                      # a build that doesn't know its rank
        self.assertEqual(self.rank(), (0, "none"))                          # no build
        L.run("PLAYER.level = 8")
        L.run("function BUILD(r) return { picks = '010101', talented = r } end")
        self.assertEqual(tuple(L.eval("function() return (function(p) return p.next.level, p.due end)(FA.Progress(BUILD(3))) end")()), (7, 2))
        self.assertEqual(tuple(L.eval("function() return (function(p) return p.next.level, p.due end)(FA.Progress(BUILD(0))) end")()), (10, 0))
        self.assertEqual(tuple(L.eval("function() return (function(p) return p.next.level, p.due end)(FA.Progress(BUILD(nil))) end")()), (10, 0))
        # the game's rank wins over the build's
        L.run("TALENTED = 5")
        self.assertEqual(tuple(L.eval("function() return (function(p) return p.next.level, p.due end)(FA.Progress(BUILD(0))) end")()), (5, 3))   # three points in the build
        # the trainer reset's count by level (the game won't say how many points it has) uses the same first level
        L.run("TALENTED = false; PLAYER.level = 8; C_Traits.GetTreeCurrencyInfo, KEEP = function() end, C_Traits.GetTreeCurrencyInfo; FA.Talents.Forget()")
        try:
            self.assertEqual(L.eval("FA.PointsAfterReset(BUILD(3))"), 2)
            self.assertEqual(L.eval("FA.PointsAfterReset(BUILD(nil))"), 0)
            L.run("TALENTED = 5")
            self.assertEqual(L.eval("FA.PointsAfterReset(BUILD(0))"), 3)
        finally:
            L.run("C_Traits.GetTreeCurrencyInfo = KEEP")

    def test_debug_says_which_rank_is_in_use_and_where_it_came_from(self):
        debug = lambda: (L.run("PRINTED = ''; SlashCmdList.FOREVERARMOURY('debug')"), L.eval("PRINTED"))[1]
        L.run("TALENTED = 2")
        self.assertIn("Talented rank 2, read from the game; the first point comes at level 8.", debug())
        L.run("TALENTED = false")
        self.assertIn("Talented rank 0, neither the game nor a build says; the first point comes at level 10.", debug())
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT3-70170-warrior-Arms-0101-4'))); FA.SetActive(1)")
        self.assertIn("Talented rank 4, the build Arms's own: the game won't say; the first point comes at level 6.", debug())
        L.run("TALENTED = 1")
        self.assertIn("Talented rank 1, read from the game; the first point comes at level 9.", debug())

    def test_the_trainer_reset_counts_talented(self):
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT2-70170-warrior-Arms-" + GATED + "'))); FA.SetActive(1)")
        L.run("StaticPopupDialogs.CONFIRM_TALENT_WIPE = { OnAccept = function() end }; FA.HookWipe()")
        accept = lambda: L.run("StaticPopupDialogs.CONFIRM_TALENT_WIPE.OnAccept()")
        L.run("PLAYER.level = 12; TALENTED = 5")
        accept()
        self.assertIn("it spends 8 points as Arms says", L.eval("PRINTED"))
        L.run("PRINTED = ''; TALENTED = 0")
        accept()
        self.assertIn("it spends 3 points as Arms says", L.eval("PRINTED"))

    def accept_wipe(self):
        L.run("StaticPopupDialogs.CONFIRM_TALENT_WIPE.OnAccept()")

    def hook_wipe(self):
        L.run("ACCEPTED = 0; StaticPopupDialogs.CONFIRM_TALENT_WIPE = { OnAccept = function() ACCEPTED = ACCEPTED + 1 end }; FA.HookWipe()")

    def test_the_trainer_reset_is_said_once_accepted_not_when_cancelled(self):
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT2-70170-warrior-Arms-" + GATED + "'))); FA.SetActive(1); PLAYER.level = 12")
        self.hook_wipe()
        # the trainer asks, the dialog is up: nothing is said, and cancelling it (its OnAccept never runs) says nothing
        L.run("EVENT('CONFIRM_TALENT_WIPE', 10000)")
        self.assertEqual(L.eval("PRINTED"), "")
        # accepted: the game's own OnAccept still runs, and chat says what Apply will spend
        self.accept_wipe()
        self.assertEqual(L.eval("ACCEPTED"), 1)
        self.assertIn("After the reset, open your talents and press Apply: it spends 3 points as Arms says.", L.eval("PRINTED"))

    def test_the_trainer_reset_counts_the_points_apply_would_spend(self):
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT2-70170-warrior-Arms-" + GATED + "'))); FA.SetActive(1); PLAYER.level = 12")
        self.hook_wipe()
        said = lambda: (self.accept_wipe(), L.eval("PRINTED"))[1].split("it spends ")[-1].split(" as Arms")[0]
        self.assertEqual(said(), "3 points")
        # points the level doesn't give, which the game counts: the build's 13 at most
        L.run("PRINTED = ''; BONUS = 2"); self.assertEqual(said(), "5 points")
        L.run("PRINTED = ''; BONUS = 40"); self.assertEqual(said(), "13 points")
        # spent ones count too, since the reset makes them all unspent
        L.run("PRINTED = ''; BONUS = 0; TREE[1][1][4] = 2; FA.Talents.Forget()"); self.assertEqual(said(), "3 points")
        L.run("PRINTED = ''; BONUS = 2; FA.Talents.Forget()"); self.assertEqual(said(), "5 points")
        # when the game won't say how many it has, the level does
        L.run("PRINTED = ''; BONUS = 2; TREE[1][1][4] = 0; FA.Talents.Forget(); C_Traits.GetTreeCurrencyInfo, KEEP = function() end, C_Traits.GetTreeCurrencyInfo")
        try:
            self.assertEqual(said(), "3 points")
        finally:
            L.run("C_Traits.GetTreeCurrencyInfo = KEEP")
        L.run("PRINTED = ''; BONUS = 0; PLAYER.level = 10"); self.assertEqual(said(), "1 point")

    def test_the_trainer_reset_says_nothing_without_a_build_followed(self):
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT2-70170-warrior-Arms-" + GATED + "'))); PLAYER.level = 12")
        self.hook_wipe()
        self.accept_wipe()
        self.assertEqual(L.eval("PRINTED"), "")                      # no build followed
        L.run("FA.SetActive(1); FA.db.parts.plan = false")
        self.accept_wipe()
        self.assertEqual(L.eval("PRINTED"), "")                      # the level plan part is off
        L.run("FA.db.parts.plan = true; FA.SetActive(1)")
        self.accept_wipe()
        self.assertIn("it spends 3 points as Arms says", L.eval("PRINTED"))

    def test_a_trainer_dialog_the_addon_cant_find_is_said(self):
        L.run("local saved = StaticPopupDialogs; StaticPopupDialogs = {}; FA.HookWipe(); StaticPopupDialogs = saved")
        self.assertIn("CONFIRM_TALENT_WIPE", L.eval("PRINTED"))

    def test_a_name_with_a_colour_escape_is_drawn_as_typed(self):
        self.assertEqual(L.eval("FA.Esc('A|cffff0000Red|r |Hx|h')"), "A||cffff0000Red||r ||Hx||h")
        self.assertEqual(L.eval("FA.Esc('plain')"), "plain")
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT2-70170-warrior-A%7CcffFF0000Red-" + GATED + "'))); FA.SetActive(1); PLAYER.level = 12")
        self.assertEqual(L.eval("FA.ActiveBuild().name"), "A|cffFF0000Red")   # kept as it is: it is only drawn escaped
        self.hook_wipe()
        self.accept_wipe()
        self.assertIn("as A||cffFF0000Red says", L.eval("PRINTED"))
        L.run("PRINTED = ''; SlashCmdList.FOREVERARMOURY('list')")
        self.assertIn("> A||cffFF0000Red (13 points)", L.eval("PRINTED"))

    def test_the_class_is_known_from_init(self):
        # an import before PLAYER_LOGIN needs it
        L.run("FA.class = nil; ForeverArmouryDB, ForeverArmouryCharDB = nil, nil; FA.Init()")
        self.assertEqual(L.eval("FA.class"), "warrior")
        self.assertEqual(L.eval("function() return FA.AddBuilds(assert(FA.Code.Read('FAT1-warrior-A-0101.mage-B-0101'))) end")(), (1, 1))
        L.run("PLAYER.class = 'MAGE'; FA.Init()")
        self.assertEqual(L.eval("FA.class"), "mage")
        L.run("PLAYER.class = 'WARRIOR'; FA.Init()")

    def test_damaged_saved_builds_are_dropped_or_repaired(self):
        L.run("""
          ForeverArmouryDB = { nextId = 3, builds = { warrior = {
            { id = 1, name = "Good", picks = "0101", build = 70170 },
            { id = 2, name = "No picks" },
            "junk",
            { id = 4, name = "Odd", picks = 10 },   -- not text
            { id = 5, name = "Empty", picks = "" },
            { id = 1, name = "Same id", picks = "0202", build = false },
            { name = 7, picks = "0303", build = "x" },
          }, mage = "not a list" } }
          ForeverArmouryCharDB = { build = 5 }
          PRINTED = ""
          FA.Init()
        """)
        built = L.eval("function() local out = {} for _, b in ipairs(FA.BuildsFor('warrior')) do out[#out + 1] = b.id .. '=' .. b.name .. ':' .. b.picks .. '@' .. tostring(b.build) end return table.concat(out, ' ') end")
        self.assertEqual(built(), "1=Good:0101@70170 3=Same id:0202@false 4=:0303@nil")
        self.assertEqual(L.eval("#FA.BuildsFor('mage')"), 0)
        self.assertEqual(L.eval("FA.db.nextId"), 5)
        self.assertIsNone(L.eval("FA.char.build"))                        # the build it followed was dropped
        self.assertIn("Your saved builds were damaged: dropped 5 saved builds it couldn't read, and repaired 2 saved builds with a missing name or id.", L.eval("PRINTED"))
        # what's left works: the list, a new build's id past every other
        L.run("SlashCmdList.FOREVERARMOURY('list')")
        self.assertIn("Good (2 points)", L.eval("PRINTED"))
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT1-warrior-New-0a')))")
        self.assertEqual(L.eval("FA.BuildsFor('warrior')[4].id"), 5)
        # sound ones are left alone, and say nothing
        L.run("PRINTED = ''; FA.Init()")
        self.assertEqual(L.eval("PRINTED"), "")
        self.assertEqual(L.eval("#FA.BuildsFor('warrior')"), 4)

    def test_a_cell_with_no_talent_is_marked_not_fatal(self):
        p, why = L.eval("function() local p, why = FA.Progress({ picks = '00' }); return p, why end")()
        self.assertIsNone(why)
        self.assertEqual(L.eval("function(p) return #p.unplaced, p.unplaced[1].n, p.unplaced[1].tab, p.unplaced[1].cell, p.blocked == p.unplaced[1], p.points, p.next end")(p), (1, 1, 1, 0, True, 1, None))

    def test_extra_names_the_points_the_build_lacks(self):
        L.run("TREE[1][1][4] = 1; TREE[3][1][4] = 2; FA.Talents.Forget()")
        extra = L.eval("function() local p = FA.Progress({ picks = '010101' }); local out = {} for i, x in ipairs(p.extra) do out[i] = x.talent.name .. ' ' .. x.over end return table.concat(out, ', ') end")()
        self.assertEqual(extra, "Shield Specialization 2")


# A warrior build that respects the tiers: five in Deflection, then Tactical Mastery (tier 2), then Sweeping Strikes
# (tier 3, needs 10 in Arms), then Cruelty.
GATED = "0101010101" + "0404040404" + "0b" + "1212"


class Apply(unittest.TestCase):
    def setUp(self):
        L.run("RESET('traits')")

    def plan(self, picks):
        return L.eval("function(picks) local list, why = FA.PlanApply({ picks = picks }); if not list then return nil, why end "
                      "local out = {} for i, t in ipairs(list) do out[i] = t.name end return table.concat(out, ','), nil end")(picks)

    def apply(self, picks):
        return L.eval("function(picks) return FA.Apply({ picks = picks }) end")(picks)

    def log(self):
        return list(L.eval("LOG").values())

    def test_plan_takes_as_many_points_as_are_unspent(self):
        L.run("PLAYER.level = 12")   # three points
        names, why = self.plan(GATED)
        self.assertEqual(names, "Deflection,Deflection,Deflection")
        L.run("PLAYER.level = 60")
        names, _ = self.plan(GATED)
        self.assertEqual(names.split(","), ["Deflection"] * 5 + ["Tactical Mastery"] * 5 + ["Sweeping Strikes", "Cruelty", "Cruelty"])

    def test_apply_spends_in_order_and_commits_once(self):
        L.run("PLAYER.level = 22")   # thirteen points: the whole build
        ok, said = self.apply(GATED)
        self.assertTrue(ok, said)
        self.assertEqual(said, "Deflection x5, Tactical Mastery x5, Sweeping Strikes, Cruelty x2")
        self.assertEqual(self.log()[-1], "commit")
        self.assertEqual(self.log().count("commit"), 1)
        self.assertEqual(L.eval("FA.Talents.Spent()"), 13)
        self.assertEqual(L.eval("UNSPENT()"), 0)
        ok, why = self.apply(GATED)
        self.assertFalse(ok)
        self.assertIn("Every point of this build is spent", why)

    def test_apply_continues_a_build_part_spent(self):
        L.run("PLAYER.level = 14; TREE[1][1][4] = 3; FA.Talents.Forget()")   # five points, three spent as the build says
        names, _ = self.plan(GATED)
        self.assertEqual(names, "Deflection,Deflection")
        ok, _ = self.apply(GATED)
        self.assertTrue(ok)
        self.assertEqual(L.eval("TREE[1][1][4]"), 5)

    def test_a_point_the_game_refuses_spends_nothing(self):
        # Sweeping Strikes before ten points in Arms: the game refuses it, and the points before it are rolled back
        ok, why = self.apply("0101" + "0b")
        self.assertFalse(ok)
        self.assertIn("point 3 (Sweeping Strikes)", why)
        self.assertEqual(self.log()[-1], "rollback")
        self.assertNotIn("commit", self.log())
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)

    def test_a_failed_commit_spends_nothing(self):
        L.run("FAIL_COMMIT = true")
        ok, why = self.apply(GATED)
        self.assertFalse(ok)
        self.assertIn("wouldn't apply", why)
        self.assertEqual(self.log()[-1], "rollback")
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)

    def test_the_game_is_asked_whether_talents_can_change_once_a_point_is_staged(self):
        # CanChangeTalents is false with nothing staged, as the client's docs say: Apply doesn't ask it then
        self.assertEqual(L.eval("C_ClassTalents.CanChangeTalents()"), (False, False, None))
        self.assertTrue(L.eval("FA.Talents.CanChange()"))
        ok, said = self.apply(GATED)
        self.assertTrue(ok, said)
        # and once a point is staged, its no stops Apply before the commit
        L.run("RESET('traits'); NO_CHANGE = 'You can only change talents in a rested area'")
        ok, why = self.apply(GATED)
        self.assertFalse(ok)
        self.assertEqual(why, "You can only change talents in a rested area. Nothing was spent.")
        self.assertEqual(self.log(), ["buy Deflection", "rollback"])
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)

    def test_a_late_commit_failure_is_rolled_back(self):
        # CommitConfig starts the cast; the game fails it after
        L.run("FAIL_COMMIT = 'late'")
        ok, _ = self.apply(GATED)
        self.assertTrue(ok)
        self.assertTrue(L.eval("next(STAGED) ~= nil"))
        L.run("EVENT('CONFIG_COMMIT_FAILED', 7)")
        self.assertEqual(self.log()[-1], "rollback")
        self.assertFalse(L.eval("next(STAGED) ~= nil"))
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)
        self.assertIn("The game didn't apply the talents, so they were rolled back. Nothing was spent.", L.eval("PRINTED"))
        # a failure of the window's own commit, with none of the addon's casting, is the window's
        L.run("PRINTED = ''; STAGED[NODE(1, 1)] = 1; EVENT('CONFIG_COMMIT_FAILED', 7)")
        self.assertEqual(self.log().count("rollback"), 1)
        self.assertTrue(L.eval("next(STAGED) ~= nil"))
        self.assertNotIn("rolled back", L.eval("PRINTED"))

    def test_a_commit_that_went_through_isnt_rolled_back(self):
        ok, _ = self.apply(GATED)
        self.assertTrue(ok)
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); STAGED[NODE(1, 1)] = 1; EVENT('CONFIG_COMMIT_FAILED', 7)")
        self.assertNotIn("rollback", self.log())

    def test_a_commit_the_game_fails_at_once_is_said_once(self):
        L.run("FAIL_COMMIT = 'now'")
        ok, why = self.apply(GATED)
        self.assertFalse(ok)
        self.assertIn("wouldn't apply", why)
        self.assertEqual(self.log().count("rollback"), 1)
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)
        self.assertNotIn("rolled back", L.eval("PRINTED"))

    def test_apply_refuses_points_off_the_build(self):
        L.run("TREE[3][1][4] = 2; FA.Talents.Forget()")
        names, why = self.plan(GATED)
        self.assertIsNone(names)
        self.assertIn("2 points this build doesn't", why)

    def test_apply_waits_for_a_level_with_a_point(self):
        L.run("PLAYER.level = 10; TREE[1][1][4] = 1; FA.Talents.Forget()")
        names, why = self.plan(GATED)
        self.assertIsNone(names)
        self.assertEqual(why, "Your next point comes at level 11.")

    def test_apply_refuses_in_combat_and_over_staged_changes(self):
        L.run("COMBAT = true")
        ok, why = self.apply(GATED)
        self.assertFalse(ok)
        self.assertIn("combat", why)
        L.run("COMBAT = false; STAGED[NODE(2, 1)] = 1")
        ok, why = self.apply(GATED)
        self.assertFalse(ok)
        self.assertIn("changes waiting", why)

    def test_summary_groups_and_cuts(self):
        summary = L.eval("function(picks, limit) local list = FA.PlanApply({ picks = picks }); return FA.Summary(list, limit) end")
        self.assertEqual(summary(GATED, None), "Deflection x5, Tactical Mastery x5, Sweeping Strikes, Cruelty x2")
        self.assertEqual(summary(GATED, 2), "Deflection x5, Tactical Mastery x5, and 2 more")


class Events(unittest.TestCase):
    """The addon's event frame: refreshes coalesced to one a frame, the events it listens for, and a name the game refuses."""

    def setUp(self):
        L.run("RESET('traits'); COUNT, FORGETS = 0, 0; SAVED = { FA.Refresh, FA.Talents.Forget }")
        L.run("FA.Refresh = function() COUNT = COUNT + 1 end; local forget = FA.Talents.Forget; FA.Talents.Forget = function() FORGETS = FORGETS + 1; forget() end")

    def tearDown(self):
        L.run("FA.Refresh, FA.Talents.Forget = SAVED[1], SAVED[2]; FLUSH()")

    def test_a_burst_of_events_redraws_once_a_frame(self):
        L.run("for i = 1, 20 do EVENT('TRAIT_NODE_CHANGED') end; EVENT('PLAYER_LEVEL_UP'); EVENT('TRAIT_CONFIG_UPDATED', 7); EVENT('CONFIG_COMMIT_FAILED', 7)")
        self.assertEqual(L.eval("COUNT"), 0)       # not inside an event
        self.assertEqual(L.eval("FORGETS"), 23)    # what's cached is dropped at once, so a read in between asks the game
        L.run("FLUSH()")
        self.assertEqual(L.eval("COUNT"), 1)
        L.run("FLUSH()")
        self.assertEqual(L.eval("COUNT"), 1)
        L.run("EVENT('PLAYER_REGEN_ENABLED'); EVENT('PLAYER_REGEN_DISABLED'); EVENT('ACTIVE_COMBAT_CONFIG_CHANGED'); FLUSH()")
        self.assertEqual(L.eval("COUNT"), 2)       # the next frame's own

    def test_a_client_without_a_timer_redraws_at_once(self):
        L.run("SAVED_TIMER = C_Timer; C_Timer = nil; EVENT('TRAIT_NODE_CHANGED'); EVENT('TRAIT_NODE_CHANGED'); C_Timer = SAVED_TIMER")
        self.assertEqual(L.eval("COUNT"), 2)

    def test_login_listens_for_the_talent_and_combat_events(self):
        L.run("StaticPopupDialogs.CONFIRM_TALENT_WIPE = { OnAccept = function() end }; EVENT('PLAYER_LOGIN')")
        for e in ["PLAYER_LEVEL_UP", "PLAYER_TALENT_UPDATE", "TRAIT_NODE_CHANGED", "TRAIT_CONFIG_UPDATED", "ACTIVE_TALENT_GROUP_CHANGED",
                  "ACTIVE_COMBAT_CONFIG_CHANGED", "CHARACTER_POINTS_CHANGED", "CONFIG_COMMIT_FAILED", "PLAYER_REGEN_ENABLED", "PLAYER_REGEN_DISABLED"]:
            self.assertTrue(L.eval("REGISTERED." + e), e)
        self.assertNotIn("The game has no event", L.eval("PRINTED"))

    def test_an_event_the_game_refuses_is_named_in_chat(self):
        L.run("BAD_EVENTS = { ACTIVE_COMBAT_CONFIG_CHANGED = true, PLAYER_REGEN_ENABLED = true }; StaticPopupDialogs.CONFIRM_TALENT_WIPE = { OnAccept = function() end }; EVENT('PLAYER_LOGIN')")
        said = L.eval("PRINTED")
        self.assertIn("The game has no event ACTIVE_COMBAT_CONFIG_CHANGED, so the addon won't hear it.", said)
        self.assertIn("The game has no event PLAYER_REGEN_ENABLED, so the addon won't hear it.", said)
        self.assertNotIn("PLAYER_REGEN_DISABLED", said)
        self.assertTrue(L.eval("REGISTERED.PLAYER_REGEN_DISABLED"))   # the rest are still registered
        self.assertTrue(L.eval("REGISTERED.TRAIT_NODE_CHANGED"))


class Swap(unittest.TestCase):
    def setUp(self):
        L.run("RESET('traits')")

    def advice(self, picks):
        return L.eval("function(picks) return FA.SwapAdvice({ picks = picks }) end")(picks)

    def test_no_advice_when_the_points_fit(self):
        L.run("TREE[1][1][4] = 2; FA.Talents.Forget()")
        self.assertIsNone(self.advice(GATED))

    def test_a_reset_without_dual_spec(self):
        L.run("TREE[3][1][4] = 2; FA.Talents.Forget()")
        self.assertEqual(self.advice(GATED), "Reset your talents at a class trainer, then Apply spends every point in order.")

    def test_the_other_spec_when_it_fits(self):
        L.run("TREE[3][1][4] = 2; SPEC.groups = 2; OTHER[NODE(1, 1)] = 3; FA.Talents.Forget()")
        self.assertEqual(self.advice(GATED), "Your Secondary spec fits this build: activate it in the talent window, then Apply.")
        L.run("OTHER[NODE(2, 1)] = 1; FA.Talents.Forget()")   # the other spec has a point off the build too
        self.assertIn("Reset your talents", self.advice(GATED))

    def test_the_other_spec_is_read_from_its_own_config(self):
        L.run("SPEC.groups = 2; OTHER[NODE(1, 1)] = 4; FA.Talents.Forget()")
        view_spent = L.eval("function() local v, n = FA.Talents.OtherSpec(); return FA.Talents.Spent(v), n end")()
        self.assertEqual(tuple(view_spent), (4, 2))
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)


# The first six pieces of the site's Arms warrior route for the Alliance (public/content/route/warrior.json), and the
# whole route as the code the design note's encoder writes for it (docs/gear-route.md): four drops from The Hall of Thanes
# (dungeon 3065), a quest two-hander, then a Deadmines drop.
ROUTE = [(271097, 13, "back", ("drop", 3065, 3493)), (270231, 13, "hands", ("drop", 3065, 3495)), (270260, 13, "legs", ("drop", 3065, 3496)),
         (270229, 13, "feet", ("drop", 3065, 3494)), (279895, 14, "mainhand", ("quest", 96393)), (273088, 17, "neck", ("drop", 43, 585))]
ROUTE_CODE = "FAG1-warrior-0-alliance-18wxddd0Nr0Ul18izdgd0Nr0Un18j2did0Nr0Uo18ixdjd0Nr0Um1aOreoqp4J192Ehbd00H09r"
WARRIOR_ARMS = ("FAG1-warrior-0-alliance-18wxddd0Nr0Ul18izdgd0Nr0Un18j2did0Nr0Uo18ixdjd0Nr0Um1aOreoqp4J192Ehbd00H09r02HJhed00A0Ij01Gchhd00H09s"
                "1c4bhkd00A0Ih00iEhld00A0If01SCiod00A0Ih01paicd00H09r02HUjid00H09s01DQmdd00x0Iq01OXmfq0kz19bEmjd00x0Ip01DXnld00x0Im19ecocd00y0Is"
                "01Noogd00M0Iz18fmsfq0jm01JRtod00L0IM01JQtad00L0IM19istbd01s0IH00o0ted00L0IO00Auvkd0330IP020vBad03307e02NMBcd0250IU054EBfd03307f"
                "01MaCoq0gZ02GCDid03307e02sQJcd03n09G04CCJgq1Pz02tLJlq0IE04BINfd05D06V04BHNkd05D06V0338Qed03I03I033rQgd03I03R033dQjd03I03I037yRoq14y"
                "03taWdd05j07O03u8Wfd05j07E03pYWhd03H0Nv04lSWid05j07O")


def lua_route(pieces, cls="warrior", spec=0, side="alliance"):
    """A route as a Lua table literal, pieces as ROUTE's tuples."""
    out = []
    for id_, level, slot, src in pieces:
        out.append("{ id = %d, level = %d, slot = '%s', from = { %s } }" % (id_, level, slot, ", ".join("'%s'" % x if isinstance(x, str) else str(x) for x in src)))
    return "{ cls = '%s', spec = %d, side = '%s', pieces = { %s } }" % (cls, spec, side, ", ".join(out))


class GearCode(unittest.TestCase):
    def read(self, text):
        return L.eval("function(t) local r, e, n = FA.GearCode.Read(t); return r, e, n end")(text)

    def routes(self, text):
        r, e, n = self.read(text)
        self.assertIsNone(e, text)
        out = []
        for route in r.values():
            pieces = [(p.id, p.level, p.slot, tuple(p["from"].values())) for p in route.pieces.values()]
            out.append((route.cls, route.spec, route.side, pieces))
        return out, list(n.values())

    def test_writes_and_reads_back(self):
        code = L.eval("function(r) return FA.GearCode.Write(r) end")(L.eval(lua_route(ROUTE)))
        self.assertEqual(code, ROUTE_CODE)
        routes, notes = self.routes(code)
        self.assertEqual(routes, [("warrior", 0, "alliance", ROUTE)])
        self.assertEqual(notes, [])

    def test_the_site_route_round_trips(self):
        routes, _ = self.routes(WARRIOR_ARMS)
        cls, spec, side, pieces = routes[0]
        self.assertEqual((cls, spec, side, len(pieces)), ("warrior", 0, "alliance", 43))
        self.assertEqual(pieces[:6], ROUTE)
        self.assertEqual(pieces[-1], (16732, 58, "legs", ("drop", 329, 484)))   # Stratholme; Forever's own ids, above 270000 and 2900, are in ROUTE
        self.assertEqual(L.eval("function(t) return FA.GearCode.Write((FA.GearCode.Read(t))[1]) end")(WARRIOR_ARMS), WARRIOR_ARMS)
        self.assertLess(len(WARRIOR_ARMS), 700)

    def test_every_slot_and_the_fields_edges(self):
        slots = list(L.eval("FA.GearCode.SLOTS").values())
        self.assertEqual(len(slots), 17)
        pieces = [(14776335, 60, slot, ("quest", 238327)) for slot in slots] + [(1, 1, "head", ("drop", 1, 238327))]
        code = L.eval("function(r) return FA.GearCode.Write(r) end")(L.eval(lua_route(pieces, "druid", 2, "horde")))
        self.assertRegex(code, r"^FAG1-druid-2-horde-[0-9A-Za-z]+$")
        self.assertEqual(code[len("FAG1-druid-2-horde-"):][:10], "ZZZZYaqZZZ")   # the biggest id, level 60, head, a quest
        self.assertEqual(self.routes(code)[0], [("druid", 2, "horde", pieces)])

    def test_several_codes_in_a_text(self):
        two = ROUTE_CODE + " and FAG1-warrior-1-horde-18wxddd0Nr0Ul"
        self.assertEqual([r[:3] for r in self.routes(two)[0]], [("warrior", 0, "alliance"), ("warrior", 1, "horde")])
        for pasted in [two, "  " + two + "\n", "`" + two + "`", "here: " + two + ". Enjoy!", "<" + two + ">", "\"" + two + "\"", "**" + two + "**", two + "-"]:
            self.assertEqual(len(self.routes(pasted)[0]), 2, pasted)
        both = "FAT2-70170-warrior-A-0a " + ROUTE_CODE   # a build code beside it is left to the build reader
        self.assertEqual(len(self.routes(both)[0]), 1)
        self.assertTrue(L.eval("function(t) return FA.GearCode.Find(t) end")(both))
        self.assertFalse(L.eval("function(t) return FA.GearCode.Find(t) end")("FAT2-70170-warrior-A-0a"))

    def test_write_refuses_what_the_code_cant_carry(self):
        write = L.eval("function(r) return FA.GearCode.Write(r) end")
        for pieces, why in [([(14776336, 13, "back", ("drop", 1, 1))], "item id"), ([(5, 0, "back", ("drop", 1, 1))], "no level"),
                            ([(5, 61, "back", ("drop", 1, 1))], "no level"), ([(5, 13, "tabard", ("drop", 1, 1))], "slot"),
                            ([(5, 13, "back", ("vendor", 1))], "somewhere"), ([(5, 13, "back", ("drop", 238328, 1))], "source id")]:
            code, err = write(L.eval(lua_route(pieces)))
            self.assertIsNone(code, pieces)
            self.assertIn(why, err)
        self.assertIn("no class", write(L.eval("{ cls = 'knight', spec = 0, side = 'alliance', pieces = {} }"))[1])
        self.assertIn("no spec", write(L.eval("{ cls = 'warrior', spec = 3, side = 'alliance', pieces = {} }"))[1])

    def test_too_many_pieces_are_cut(self):
        pieces = [(100 + i, 1 + i % 60, "back", ("quest", 7)) for i in range(125)]
        code = L.eval("function(r) return FA.GearCode.Write(r) end")(L.eval(lua_route(pieces)))
        routes, notes = self.routes(code)
        self.assertEqual(len(routes[0][3]), 120)
        self.assertEqual(notes, ["A route has 120 pieces at most, so the last 5 of route 1 were left out."])

    def test_errors(self):
        def say(text):
            r, e, _ = self.read(text)
            self.assertIsNone(r, text)
            return e
        self.assertIn("Paste a gear code", say(""))
        self.assertIn("isn't a gear code", say("hello"))
        self.assertIn("isn't a gear code", say("FAT2-70170-warrior-A-0a"))
        self.assertIn("isn't a gear code", say("FAG0-warrior-0-alliance-18wxddd0Nr0Ul"))
        self.assertIn("newer version", say("FAG2-warrior-0-alliance-18wxddd0Nr0Ul"))
        for bad in ["FAG1-", "FAG1-warrior", "FAG1-warrior-0", "FAG1-knight-0-alliance-18wxddd0Nr0Ul", "FAG1-warrior-3-alliance-18wxddd0Nr0Ul",
                    "FAG1-warrior-0-neutral-18wxddd0Nr0Ul", "FAG1-warrior-0-alliance-18wx.ddd"]:
            self.assertRegex(say(bad), r"Route 1 .* doesn't read", bad)
        self.assertEqual(say("FAG1-warrior-0-alliance-"), "Route 1 of that code has no pieces.")
        for cut in ["FAG1-warrior-0-alliance-18wxddd0Nr0U", "FAG1-warrior-0-alliance-18wxd", "FAG1-warrior-0-alliance-18wxddd0Nr0Ul1aOreoqp4"]:
            self.assertRegex(say(cut), r"Piece \d of route 1 .* cut off", cut)
        self.assertRegex(say("FAG1-warrior-0-alliance-18wxddd0Nr0Ul1aOreoqp4J192Ehbd00H09"), r"Piece 3 of route 1 .* cut off")
        for bad in ["FAG1-warrior-0-alliance-18wxdzd0Nr0Ul", "FAG1-warrior-0-alliance-18wxdxd0Nr0Ul", "FAG1-warrior-0-alliance-0000ddd0Nr0Ul", "FAG1-warrior-0-alliance-18wx0dd0Nr0Ul"]:
            self.assertRegex(say(bad), r"Piece 1 of route 1 .* doesn't read", bad)   # a slot past q, a level past 60, item 0, level 0


class Gear(unittest.TestCase):
    def setUp(self):
        L.run("RESET('traits')")

    def add(self, text):
        return L.eval("function(t) return FA.Gear.Add((assert(FA.GearCode.Read(t)))) end")(text)

    def test_add_find_and_forget(self):
        self.assertEqual(self.add(ROUTE_CODE + " FAG1-warrior-1-horde-18wxddd0Nr0Ul FAG1-mage-0-alliance-18wxddd0Nr0Ul"), (2, 1))
        kept = L.eval("function() local out = {} for _, r in ipairs(FA.Gear.RoutesFor('warrior')) do out[#out + 1] = r.spec .. '/' .. r.side .. ':' .. #r.pieces end return table.concat(out, ' ') end")
        self.assertEqual(kept(), "0/alliance:6 1/horde:1")
        self.assertEqual(self.add("FAG1-warrior-0-alliance-18wxddd0Nr0Ul"), (1, 0))   # the same spec and side again replaces it
        self.assertEqual(kept(), "0/alliance:1 1/horde:1")
        self.assertTrue(L.eval("FA.Gear.Forget('warrior', 1, 'horde')"))
        self.assertFalse(L.eval("FA.Gear.Forget('warrior', 1, 'horde')"))
        self.assertEqual(kept(), "0/alliance:1")
        self.assertEqual(L.eval("#FA.Gear.RoutesFor('mage')"), 1)

    def test_the_spec_is_the_builds_heaviest_tree(self):
        spec = L.eval("function(picks) return FA.Gear.BuildSpec({ picks = picks }) end")
        self.assertEqual(spec("010101" + "1212"), 0)
        self.assertEqual(spec("0101" + "121212" + "2b"), 1)
        self.assertEqual(spec("2b2b2b"), 2)
        self.assertIsNone(spec("0101" + "1212"))   # a tie
        self.assertIsNone(spec(""))
        self.assertIsNone(spec("zz"))
        self.assertIsNone(L.eval("FA.Gear.BuildSpec(nil)"))
        # the character's: the build it follows, or the one it chose
        self.assertEqual(L.eval("function() return FA.Gear.Spec() end")(), (None, None))
        L.run("FA.AddBuilds(assert(FA.Code.Read('FAT1-warrior-Fury-1212120101'))); FA.SetActive(1)")
        self.assertEqual(L.eval("function() return FA.Gear.Spec() end")(), (1, "build"))
        L.run("FA.Gear.SetSpec(2)")
        self.assertEqual(L.eval("function() return FA.Gear.Spec() end")(), (2, "chosen"))
        L.run("FA.Gear.SetSpec(nil)")
        self.assertEqual(L.eval("function() return FA.Gear.Spec() end")(), (1, "build"))
        self.assertEqual(L.eval("FA.Gear.SpecName(1)"), "Fury")
        L.run("API = 'none'; FA.Talents.Forget()")
        self.assertEqual(L.eval("FA.Gear.SpecName(1)"), "spec 2")
        L.run("API = 'traits'; FA.Talents.Forget()")

    def test_the_characters_route(self):
        why = L.eval("function() local r, why = FA.Gear.Route(); return r and 'route' or why end")
        L.run("FA.RouteData = { routes = {} }")   # a build with no shipped routes: only what's pasted
        self.assertIn("No gear route for this class yet", why())
        self.add(ROUTE_CODE)
        self.assertIn("Pick a spec", why())
        L.run("FA.Gear.SetSpec(1)")
        self.assertIn("No Fury route for Alliance here yet", why())
        L.run("FA.Gear.SetSpec(0)")
        self.assertEqual(why(), "route")
        L.run("FACTION = 'Horde'")
        self.assertIn("No Arms route for Horde", why())
        L.run("FACTION = nil")
        self.assertIn("hasn't said which side", why())
        self.assertEqual(L.eval("FA.Gear.Side()"), None)
        L.run("FACTION = 'Horde'")
        self.assertEqual(L.eval("FA.Gear.Side()"), "horde")

    # ---- the routes the addon ships (Data/Routes.lua, written by tools/routes.py)
    CLASSES = ("druid", "hunter", "mage", "paladin", "priest", "rogue", "shaman", "warlock", "warrior")

    def test_the_shipped_table_has_every_route(self):
        shipped = L.eval("function(cls, spec, side) local r = FA.Gear.Shipped(cls, spec, side); return r and #r.pieces or 0 end")
        counts = [shipped(c, spec, side) for c in self.CLASSES for spec in range(3) for side in ("alliance", "horde")]
        self.assertEqual(len(counts), 54)
        self.assertTrue(all(1 <= n <= 80 for n in counts), counts)   # a route is 1 to 80 pieces, as the site's test has it
        # a route with nothing else in the table: no fourth spec, no other side, no other class
        for args in (("warrior", 3, "alliance"), ("warrior", 0, "neutral"), ("deathknight", 0, "horde")):
            self.assertEqual(shipped(*args), 0)

    def test_every_shipped_piece_is_in_the_shape_a_pasted_one_is(self):
        bad = L.eval("""function(classes)
          local bad, slots = {}, {}
          for i, s in ipairs(FA.GearCode.SLOTS) do slots[s] = i end
          for _, cls in ipairs(classes) do for spec = 0, 2 do for _, side in ipairs({ 'alliance', 'horde' }) do
            local r = FA.Gear.Shipped(cls, spec, side)
            local last = 0
            if not (r.cls == cls and r.spec == spec and r.side == side) then bad[#bad + 1] = cls .. spec .. side end
            for i, p in ipairs(r.pieces) do
              local from, name = p.from, cls .. spec .. side .. '#' .. i
              local ok = type(p.id) == 'number' and p.id > 0 and p.id == math.floor(p.id)
                and type(p.level) == 'number' and p.level >= 1 and p.level <= 60 and p.level >= last
                and slots[p.slot] ~= nil
                and ((from[1] == 'drop' and #from == 3 and type(from[2]) == 'number' and type(from[3]) == 'number')
                  or (from[1] == 'quest' and #from == 2 and type(from[2]) == 'number'))
              if not ok then bad[#bad + 1] = name end
              last = p.level
            end
          end end end
          return table.concat(bad, ' ')
        end""")(L.lua.table(*self.CLASSES))
        self.assertEqual(bad, "")

    def test_the_toc_loads_the_routes_before_gear(self):
        with open(os.path.join(ROOT, "ForeverArmoury.toc")) as f:
            files = [line.strip() for line in f if line.strip() and not line.startswith("#")]
        self.assertIn("Data/Routes.lua", files)
        self.assertLess(files.index("Data/Routes.lua"), files.index("Gear.lua"))
        for name in files:
            self.assertTrue(os.path.exists(os.path.join(ROOT, name)), name)

    def test_the_shipped_slots_are_the_codes_slots(self):
        # tools/routes.py numbers the slots as this list does, and Data/Routes.lua keeps the numbers
        spec = importlib.util.spec_from_file_location("routes_tool", os.path.join(ROOT, "tools", "routes.py"))
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        self.assertEqual(list(tool.SLOTS), list(L.eval("FA.GearCode.SLOTS").values()))
        self.assertEqual(list(tool.CLASSES), sorted(self.CLASSES))

    def test_a_piece_is_expanded_as_the_site_has_it(self):
        L.run("FA.RouteData = { routes = { warrior = { [0] = { alliance = { {271097,13,4,1,3065,3493}, {279895,14,15,2,96393}, {1,2,99,1,3,4}, {1,2,3,9,3} } } } } }")
        got = L.eval("""function() local r = FA.Gear.Shipped('warrior', 0, 'alliance'); local out = {}
          for _, p in ipairs(r.pieces) do out[#out + 1] = p.id .. ' ' .. p.level .. ' ' .. p.slot .. ' ' .. table.concat(p.from, ',') end
          return table.concat(out, ' / ') end""")()
        self.assertEqual(got, "271097 13 back drop,3065,3493 / 279895 14 mainhand quest,96393")   # a slot or a kind it doesn't know is left out
        self.assertEqual(L.eval("FA.Gear.Shipped('warrior', 0, 'alliance') == FA.Gear.Shipped('warrior', 0, 'alliance')"), True)   # made once

    def test_a_fresh_character_sees_the_shipped_route(self):
        why = L.eval("function() local r, from = FA.Gear.Route(); return r and (#r.pieces .. ' ' .. from) or from end")
        self.assertIn("Pick a spec", why())
        L.run("FA.Gear.SetSpec(2)")
        self.assertTrue(L.eval("FA.db.gear.warrior == nil or #FA.db.gear.warrior == 0"))   # nothing pasted
        self.assertRegex(why(), r"^\d+ shipped$")
        L.run("FACTION = 'Horde'")
        self.assertRegex(why(), r"^\d+ shipped$")
        # the spec a followed build points to
        L.run("FA.Gear.SetSpec(nil); FA.AddBuilds(assert(FA.Code.Read('FAT1-warrior-Fury-1212120101'))); FA.SetActive(1)")
        self.assertEqual(L.eval("function() local r = FA.Gear.Route(); return r.spec .. r.side end")(), "1horde")
        # a class the addon ships none for, and none pasted, says so
        L.run("FA.class = 'deathknight'")
        self.assertIn("No gear route for this class yet", why())
        L.run("FA.class = 'warrior'")

    def test_a_pasted_route_wins_over_the_shipped_one(self):
        lookup = L.eval("function(spec) local r, from = FA.Gear.Lookup('warrior', spec, 'alliance'); return from, r and #r.pieces end")
        shipped = lookup(0)
        self.assertEqual(shipped[0], "shipped")
        n = shipped[1]
        self.add(ROUTE_CODE)   # Arms, Alliance, six pieces
        self.assertEqual(tuple(lookup(0)), ("pasted", 6))
        self.assertEqual(lookup(1)[0], "shipped")   # other specs and sides stay the shipped ones
        L.run("FA.Gear.SetSpec(0)")
        self.assertEqual(L.eval("function() local r, from = FA.Gear.Route(); return from, #r.pieces end")(), ("pasted", 6))
        L.run("FACTION = 'Horde'")
        self.assertEqual(L.eval("function() local r, from = FA.Gear.Route(); return from end")(), "shipped")
        # forgetting the pasted one brings the shipped one back
        L.run("FACTION = 'Alliance'")
        self.assertTrue(L.eval("FA.Gear.Forget('warrior', 0, 'alliance')"))
        self.assertEqual(tuple(lookup(0)), ("shipped", n))

    def test_owned_is_what_is_worn_and_carried(self):
        L.run("EQUIPPED = { [1] = 6686, [16] = 6687 }; BAGS = { [0] = { 1156, nil, 7003 }, [3] = { [16] = 2262 } }")
        owned = L.eval("function() local out = {} for id in pairs(FA.Gear.Owned()) do out[#out + 1] = id end table.sort(out) return table.concat(out, ' ') end")
        self.assertEqual(owned(), "1156 2262 6686 6687 7003")
        L.run("EQUIPPED, BAGS = {}, {}")
        self.assertEqual(owned(), "")

    # A made-up route: two one-handers and a shield, then a two-hander at 20 that puts the shield away, a second shield at
    # 23, and a head piece at 30
    PLAN = [(11, 10, "mainhand", ("quest", 1)), (12, 12, "offhand", ("drop", 36, 2747)), (13, 15, "mainhand", ("drop", 36, 2745)),
            (14, 20, "mainhand", ("quest", 2)), (15, 23, "offhand", ("quest", 3)), (16, 30, "head", ("drop", 43, 585))]

    def plan(self, level):
        return L.eval("function(route, level) local p = FA.Gear.Plan(route, level); local out = { worn = p.worn, had = p.had, get = {}, coming = {}, slots = {} } "
                      "for i, x in ipairs(p.get) do out.get[i] = x.id end for i, x in ipairs(p.coming) do out.coming[i] = x.id end "
                      "for slot, s in pairs(p.slots) do if s.now or s.next then out.slots[slot] = (s.now and s.now.id or '-') .. '/' .. (s.next and s.next.id or '-') .. (s.had and ' had' or '') end end return out end")(
            L.eval(lua_route(self.PLAN)), level)

    def slots(self, p):
        return dict(p.slots.items())

    def test_next_pieces_at_a_level(self):
        L.run("ITEMS = { [14] = { 'Big Axe', 'INVTYPE_2HWEAPON' }, [11] = { 'Sword', 'INVTYPE_WEAPON' } }")
        p = self.plan(9)
        self.assertEqual((p.worn, p.had, list(p.get.values()), list(p.coming.values())), (0, 0, [], [11, 12, 13, 14, 15, 16]))
        self.assertEqual(self.slots(p), {"mainhand": "-/11", "offhand": "-/12", "head": "-/16"})
        p = self.plan(12)
        self.assertEqual(self.slots(p), {"mainhand": "11/13", "offhand": "12/15", "head": "-/16"})
        self.assertEqual((list(p.get.values()), list(p.coming.values()), p.worn), ([11, 12], [13, 14, 15, 16], 2))
        p = self.plan(15)
        self.assertEqual(self.slots(p)["mainhand"], "13/14")
        # the two-hander at 20 puts the shield away, until the next shield at 23
        p = self.plan(21)
        self.assertEqual(self.slots(p), {"mainhand": "14/-", "offhand": "-/15", "head": "-/16"})
        self.assertEqual((list(p.get.values()), p.worn), ([14], 1))
        p = self.plan(23)
        self.assertEqual(self.slots(p), {"mainhand": "14/-", "offhand": "15/-", "head": "-/16"})
        p = self.plan(60)
        self.assertEqual(self.slots(p), {"mainhand": "14/-", "offhand": "15/-", "head": "16/-"})
        self.assertEqual((list(p.get.values()), list(p.coming.values())), ([14, 15, 16], []))
        # a main hand the game hasn't loaded yet counts as one-handed, so the shield shows
        L.run("ITEMS = {}")
        self.assertEqual(self.slots(self.plan(21))["offhand"], "12/15")

    def test_had_is_worn_or_carried(self):
        L.run("ITEMS = { [14] = { 'Big Axe', 'INVTYPE_2HWEAPON' } }; EQUIPPED = { [16] = 14 }; BAGS = { [0] = { 16 } }")
        p = self.plan(60)
        self.assertEqual(self.slots(p), {"mainhand": "14/- had", "offhand": "15/-", "head": "16/- had"})
        self.assertEqual((p.worn, p.had, list(p.get.values())), (3, 2, [15]))
        # the sets can be given, as the panel's tests do
        given = L.eval("function(route) local p = FA.Gear.Plan(route, 60, { [15] = true }, function() return false end); return p.had, p.slots.offhand.had, p.slots.mainhand.had end")(L.eval(lua_route(self.PLAN)))
        self.assertEqual(given, (1, True, False))

    def test_where_a_piece_comes_from(self):
        text = L.eval("function(p, names) return FA.Gear.SourceText(p, names) end")
        drop = L.eval("{ from = { 'drop', 36, 2747 } }")
        quest = L.eval("{ from = { 'quest', 1275 } }")
        names = L.eval("{ dungeon = function(id) return id == 36 and 'Deadmines' or nil end, npc = function(id) return id == 2747 and 'Edwin VanCleef' or nil end, quest = function(id) return 'The Defias Brotherhood' end }")
        self.assertEqual(text(drop, names), "Deadmines: Edwin VanCleef")
        self.assertEqual(text(quest, names), "Quest: The Defias Brotherhood")
        self.assertEqual(text(L.eval("{ from = { 'drop', 3065, 3493 } }"), names), "dungeon 3065: NPC 3493")
        # without the game's names (none of its lookups here), the ids
        self.assertEqual(text(drop, None), "dungeon 36: NPC 2747")
        self.assertEqual(text(quest, None), "Quest: #1275")
        self.assertEqual(text(L.eval("{ from = { 'vendor', 1 } }"), None), "?")


UI_STUB = r"""
-- Any frame: every method answers a new frame, except the few whose answers get used as numbers, text or flags. What the
-- addon sets is kept for the tests to read: text, shown, size, alpha, vertex colour, texture, anchors, scripts, and the
-- frames and regions a frame has (children, regions), so an overlay on a talent's button can be found.
local ANSWERS = { GetFrameLevel = 1, GetWidth = 400, GetText = "", GetChecked = true, GetID = 1 }
SHOWN, POPUPS, HOOKS = {}, {}, {}
local frame
local function keep(field) return function(self, ...) rawset(self, field, (...)) end end
local function region(self)
  local r = frame()
  rawset(r, "parent", self)
  self.regions[#self.regions + 1] = r
  return r
end
frame = function(name)
  local f = { name = name, children = {}, regions = {}, points = {} }
  return setmetatable(f, { __index = function(t, k)
    if ANSWERS[k] ~= nil then return function() return ANSWERS[k] end end
    if k == "IsShown" then return function(self) return rawget(self, "shown") ~= false end end
    if k == "GetName" then return function(self) return rawget(self, "name") end end
    if k == "SetText" then return keep("text") end
    if k == "SetAlpha" then return keep("alpha") end
    if k == "SetDesaturated" then return keep("desaturated") end
    if k == "SetTexture" then return keep("texture") end
    if k == "SetHeight" then return keep("height") end
    if k == "SetFont" then return function(self, path, size, flags) rawset(self, "font", { path, size, flags }) end end
    if k == "GetFont" then return function() return "Fonts\\FRIZQT__.TTF", 10, "" end end
    if k == "SetWidth" then return keep("width") end
    if k == "SetFrameLevel" then return keep("level") end
    if k == "SetVertexColor" then return function(self, r, g, b) rawset(self, "color", { r, g, b }) end end
    if k == "SetColorTexture" then return function(self, r, g, b) rawset(self, "texture", "color"); rawset(self, "color", { r, g, b }) end end
    if k == "SetSize" then return function(self, w, h) rawset(self, "width", w); rawset(self, "height", h) end end
    if k == "SetShown" then return function(self, on) rawset(self, "shown", on and true or false) end end
    if k == "SetPoint" then return function(self, ...) self.points[#self.points + 1] = { ... } end end
    if k == "ClearAllPoints" then return function(self) rawset(self, "points", {}) end end
    if k == "CreateTexture" or k == "CreateFontString" then return region end
    if k == "EnableMouse" then return keep("mouse") end
    if k == "Enable" then return function(self) rawset(self, "enabled", true) end end
    if k == "Disable" then return function(self) rawset(self, "enabled", false) end end
    if k == "Show" then return function(self) rawset(self, "shown", true) end end
    if k == "Hide" then return function(self) rawset(self, "shown", false) end end
    if k == "SetScript" then return function(self, event, fn) local s = rawget(self, "scripts") or {}; rawset(self, "scripts", s); s[event] = fn end end
    if k == "HookScript" then return function(self, event, fn) HOOKS[#HOOKS + 1] = fn end end
    return function() return frame() end
  end })
end
CreateFrame = function(kind, name, parent)
  local f = frame(name)
  rawset(f, "kind", kind)
  if parent then rawset(f, "parent", parent); parent.children[#parent.children + 1] = f end
  if name then _G[name] = f end
  return f
end
UIParent, GameTooltip, ChatFontNormal = frame("UIParent"), frame("GameTooltip"), frame()
-- the tooltip keeps what was put in it: TIP = { owner, spell, text, lines = { ... }, shown }
TIP = { lines = {} }
GameTooltip.SetOwner = function(_, owner) TIP = { owner = owner, lines = {} } end
GameTooltip.SetSpellByID = function(_, id) TIP.spell = id end
GameTooltip.SetItemByID = function(_, id) TIP.item = id end
GameTooltip.SetHyperlink = function(_, link) TIP.link = link end
GameTooltip.SetText = function(_, text) TIP.text = text end
GameTooltip.AddLine = function(_, text) TIP.lines[#TIP.lines + 1] = text end
GameTooltip.Show = function() TIP.shown = true end
GameTooltip.Hide = function() TIP.shown = false end
GameTooltip.IsOwned = function(_, frame) return TIP.owner == frame end
-- the game's comparison with what's worn, placed as TooltipComparisonManager does: AnchorShoppingTooltips shows the
-- tooltips it is given and then sets their points (left of the tooltip when SIDE is "left", else right of it), after
-- Initialize cleared them; COMPARE(first, second) is the game building or rebuilding the comparison for GameTooltip
ShoppingTooltip1, ShoppingTooltip2 = frame("ShoppingTooltip1"), frame("ShoppingTooltip2")
SIDE = "left"
TooltipComparisonManager = {}
function TooltipComparisonManager:AnchorShoppingTooltips(first, second)
  for i, shown in ipairs({ first, second }) do
    local tip = i == 1 and ShoppingTooltip1 or ShoppingTooltip2
    tip:SetShown(shown)
    tip:SetPoint("TOP", self.tooltip, "TOP")
    tip:SetPoint(SIDE == "left" and "RIGHT" or "LEFT", self.tooltip, SIDE == "left" and "LEFT" or "RIGHT")
  end
end
function COMPARE(first, second, tooltip)
  TooltipComparisonManager.tooltip = tooltip or GameTooltip
  ShoppingTooltip1:ClearAllPoints(); ShoppingTooltip2:ClearAllPoints()
  TooltipComparisonManager:AnchorShoppingTooltips(first, second)
end
UISpecialFrames = {}
tinsert = table.insert
local hook = hooksecurefunc
hooksecurefunc = function(a, b, c) HOOKS[#HOOKS + 1] = c or b; return hook(a, b, c) end
StaticPopup_Show = function(which, text, _, data) POPUPS[#POPUPS + 1] = { which = which, text = text, data = data } end
PlayerSpellsFrame = frame("PlayerSpellsFrame")
PlayerSpellsFrame.TalentsFrame = frame("TalentsFrame")
-- the talent window's buttons are pooled: one a node, the same each time it's asked for. LIT is the node last asked for.
BUTTONS = {}
PlayerSpellsFrame.TalentsFrame.GetTalentButtonByNodeID = function(self, nodeID)
  LIT = nodeID
  BUTTONS[nodeID] = BUTTONS[nodeID] or frame()
  return BUTTONS[nodeID]
end
Settings = { RegisterCanvasLayoutCategory = function() return frame() end, RegisterAddOnCategory = function() end, OpenToCategory = function() end }
-- the captions the slider template gives its slider (the template names them $parentLow and so on): the first and third
-- sliders' are here and the second's aren't, so the settings page is tried with a template that has them and one that doesn't
ForeverArmouryStripPastLow, ForeverArmouryStripPastHigh, ForeverArmouryStripPastText = frame(), frame(), frame()
ForeverArmouryStripSizeLow, ForeverArmouryStripSizeHigh, ForeverArmouryStripSizeText = frame(), frame(), frame()
-- the Legacy window: its tree panel shows one tree (LSHOWN_TREE) and has a button for that tree's perks only, pooled by
-- node as the talent window's are; LBUTTONS[node] is the button. ToggleLegacySystemUI opens or closes the window.
LegacySystemFrame = frame("LegacySystemFrame")
LegacySystemFrame.LegacyRewardTrackTab = frame("LegacyRewardTrackTab")   -- the side tabs hang off the window's right edge
LegacySystemFrame.LegacyRewardTrackTab.GetWidth = function() return 42 end
LegacySystemFrame.LegacyTreeTab = frame("LegacyTreeTab")                 -- the lowest tab ends 300 below the window's top
LegacySystemFrame.GetTop = function() return 1000 end
LegacySystemFrame.LegacyTreeTab.GetBottom = function() return 700 end
LegacySystemFrame.TreePage = { LegacyTreeTraitPanel = frame("LegacyTreeTraitPanel") }
LBUTTONS, LSHOWN_TREE = {}, 1187
LegacySystemFrame.TreePage.LegacyTreeTraitPanel.GetTalentButtonByNodeID = function(self, nodeID)
  for _, p in ipairs(FA.Legacy.PERKS) do
    if p.node == nodeID and p.tree == LSHOWN_TREE then LBUTTONS[nodeID] = LBUTTONS[nodeID] or frame(); return LBUTTONS[nodeID] end
  end
  return nil
end
ToggleLegacySystemUI = function()
  LTOGGLED = (LTOGGLED or 0) + 1
  if LegacySystemFrame.shown == false then LegacySystemFrame:Show() else LegacySystemFrame:Hide() end
end
CharacterFrame = frame("CharacterFrame")
-- the windows' own close buttons, as the client names them: the talent window's is a field (CloseButton), the character
-- window's a global (CharacterFrameCloseButton), and the Legacy window's is nowhere (the button falls back to its top right)
PlayerSpellsFrame.CloseButton = frame("PlayerSpellsFrameCloseButton")
CharacterFrameCloseButton = frame("CharacterFrameCloseButton")
ToggleCharacter = function() TOGGLED = (TOGGLED or 0) + 1 end
"""


def lua_table(d):
    """A dict of perk name -> rank as the Lua table literal the stub's LPLAN and LSET take."""
    return "{ " + ", ".join('["%s"] = %d' % (k, v) for k, v in d.items()) + " }"


SAMPLE = "FAL1-71427-Gatherer%27s%20Path-150000000051000000030001000"   # forever-armoury PR 1585, byte for byte
SAMPLE_RANKS = "150000000051000000030001000"
SAMPLE_2 = "FAL1-71427-Second-" + "0" * 19 + "1" + "0" * 7                                      # Gourmand, one rank
GATHERER = {"Master Chef": 1, "Working Overtime": 5, "Well Rested": 5, "Talented": 1, "Gourmand": 3, "The Quick and the Dead": 1}


class LegacyCode(unittest.TestCase):
    """LegacyCode.lua: a Legacy plan code as the site's public/content/legacy-code.js writes it (forever-armoury #1566)."""

    def setUp(self):
        L.run("RESET('traits')")

    def read(self, text):
        return L.eval("""function(t)
          local plans, err, notes = FA.LegacyCode.Read(t)
          if not plans then return nil, err, '' end
          local out = {}
          for i, p in ipairs(plans) do out[i] = p.name .. '|' .. p.ranks .. '|' .. p.build end
          return table.concat(out, '\\n'), nil, table.concat(notes, '\\n')
        end""")(text)

    def plans(self, text):
        got, err, notes = self.read(text)
        self.assertIsNone(err, text)
        return got.split("\n"), notes

    def error(self, text):
        got, err, _ = self.read(text)
        self.assertIsNone(got, text)
        return err

    def write(self, name, ranks=SAMPLE_RANKS, build=None):
        return L.eval("function(name, ranks, build) return FA.LegacyCode.Write({ { name = name, ranks = ranks } }, build) end")(name, ranks, build)

    def test_the_sites_sample_reads_and_writes_byte_for_byte(self):
        self.assertEqual(self.plans(SAMPLE), (["Gatherer's Path|" + SAMPLE_RANKS + "|71427"], ""))
        self.assertEqual(self.write("Gatherer's Path"), SAMPLE)
        write = L.eval("function(t) return FA.LegacyCode.Write(assert(FA.LegacyCode.Read(t))) end")
        self.assertEqual(write(SAMPLE), SAMPLE)

    def test_round_trips_names_and_an_empty_plan(self):
        for name in ["Gatherer's Path", "", "Mage's build, 31/0/20!", "Ünïcödé 🙂 名前", "a" * 40, "50% crit", "-leading-dashes-", "dots.in.name", "  Two   words "]:
            code = self.write(name)
            self.assertRegex(code, r"^FAL1-71427-[A-Za-z0-9%]*-[0-9a-z]{27}$", name)
            self.assertEqual(self.plans(code), (["%s|%s|71427" % (" ".join(name.split()), SAMPLE_RANKS)], ""), name)
        empty = "0" * 27
        self.assertEqual(self.write("", empty), "FAL1-71427--" + empty)
        self.assertEqual(self.plans("FAL1-71427--" + empty), (["|" + empty + "|71427"], ""))
        # every character a chat would format comes out as %XX, and a name with spaces keeps one
        code = self.write("*bold* _it_ ||spoil|| `c` [a](b) https://a.b/c é 🙂")
        self.assertRegex(code, r"^FAL1-71427-[A-Za-z0-9%]*-[0-9a-z]{27}$")

    def test_write_with_a_build(self):
        self.assertEqual(self.write("A", SAMPLE_RANKS, 70001), "FAL1-70001-A-" + SAMPLE_RANKS)
        self.assertEqual(self.plans("FAL1-70001-A-" + SAMPLE_RANKS)[0], ["A|" + SAMPLE_RANKS + "|70001"])
        write = L.eval("function(a, b) return FA.LegacyCode.Write({ { name = 'A', ranks = a }, { name = 'B', ranks = b } }) end")
        self.assertEqual(write(SAMPLE_RANKS, "0" * 27), "FAL1-71427-A-" + SAMPLE_RANKS + ".B-" + "0" * 27)

    def test_the_writer_refuses_ranks_without_the_shape(self):
        for bad in ["", "0" * 26, "0" * 28, "A" * 27, "0" * 26 + "-", "0" * 26 + "%"]:
            code, why = L.eval("function(r) return FA.LegacyCode.Write({ { name = 'A', ranks = r } }) end")(bad)
            self.assertIsNone(code, bad)
            self.assertIn("doesn't have 27 ranks", why)

    def test_a_long_name_is_cut_to_40_characters_with_a_note(self):
        got, notes = self.plans("FAL1-71427-" + "a" * 50 + "-" + SAMPLE_RANKS)
        self.assertEqual(got, ["a" * 40 + "|" + SAMPLE_RANKS + "|71427"])
        self.assertEqual(notes, "The name of plan 1 was cut to 40 characters.")
        self.assertEqual(self.plans("FAL1-71427-" + "%C3%A9" * 50 + "-" + SAMPLE_RANKS)[0], ["é" * 40 + "|" + SAMPLE_RANKS + "|71427"])
        self.assertEqual(self.plans("FAL1-71427-" + "a" * 40 + "-" + SAMPLE_RANKS)[1], "")
        self.assertEqual(self.write("a" * 60), "FAL1-71427-" + "a" * 40 + "-" + SAMPLE_RANKS)

    def test_a_paste_around_the_code(self):
        for pasted in [SAMPLE, "  " + SAMPLE + "\n", "`" + SAMPLE + "`", "here: " + SAMPLE + ". Enjoy!", "<" + SAMPLE + ">", "\"" + SAMPLE + "\"",
                       "Plan\n" + SAMPLE + "\nthanks", "**" + SAMPLE + "**", "here it is - " + SAMPLE + "-", SAMPLE + ".-.-"]:
            self.assertEqual(self.plans(pasted)[0], ["Gatherer's Path|" + SAMPLE_RANKS + "|71427"], pasted)

    def test_several_plans_in_one_code_or_in_a_paste(self):
        fisher = "0000" + "5" + "0" * 22
        one = "FAL1-71427-Gatherer%27s%20Path-" + SAMPLE_RANKS + ".Fisher-" + fisher + "." + "-" + "0" * 27
        self.assertEqual(self.plans(one)[0], ["Gatherer's Path|%s|71427" % SAMPLE_RANKS, "Fisher|%s|71427" % fisher, "|%s|71427" % ("0" * 27)])
        two = SAMPLE + " and\n" + "FAL1-70001-Fisher-" + fisher
        self.assertEqual(self.plans(two)[0], ["Gatherer's Path|%s|71427" % SAMPLE_RANKS, "Fisher|%s|70001" % fisher])

    def test_a_code_from_another_build_reads_and_carries_its_build(self):
        # the ranks of another build can't be checked against this one's perks
        over = "9" * 27
        self.assertEqual(self.plans("FAL1-70001-Old-" + over)[0], ["Old|" + over + "|70001"])
        self.assertEqual(self.plans("FAL1-12345678-Old-" + SAMPLE_RANKS)[0], ["Old|%s|12345678" % SAMPLE_RANKS])

    def test_a_rank_past_what_its_perk_takes_is_refused_for_the_build_the_addon_knows(self):
        err = self.error("FAL1-71427-Over-" + "6" + "0" * 26)
        self.assertEqual(err, "Plan 1 of that code has more ranks of Master Chef than the perk takes (5). Copy the whole code again.")
        # Bartering (the third) takes 2; the most of every perk is fine
        self.assertIn("Bartering", self.error("FAL1-71427-Over-00" + "3" + "0" * 24))
        full = L.eval("function() local out = {} for i, p in ipairs(FA.Legacy.PERKS) do out[i] = string.format('%d', p.max) end return table.concat(out) end")()
        self.assertEqual(self.plans("FAL1-71427-Full-" + full)[0], ["Full|%s|71427" % full])

    def test_errors_say_why(self):
        say = self.error
        self.assertIn("Paste a Legacy plan code", say(""))
        self.assertIn("Paste a Legacy plan code", say("  \n"))
        self.assertIn("isn't a Legacy plan code", say("hello there"))
        self.assertIn("isn't a Legacy plan code", say("https://foreverarmoury.app/legacy/" + SAMPLE_RANKS))
        self.assertIn("isn't a Legacy plan code", say("FAT3-70170-warrior-Arms-0a-0"))
        self.assertIn("isn't a Legacy plan code", say("FAL-Gatherer-" + SAMPLE_RANKS))
        self.assertIn("isn't a Legacy plan code", say("FAL0-71427--" + SAMPLE_RANKS))
        self.assertIn("newer version", say("FAL2-71427--" + SAMPLE_RANKS))
        self.assertIn("newer version", say("FAL999-71427--" + SAMPLE_RANKS))
        for bad in ["FAL1-", "FAL1-71427", "FAL1-Gatherer-" + SAMPLE_RANKS, "FAL1-x-Gatherer-" + SAMPLE_RANKS, "FAL1-123456789-A-" + SAMPLE_RANKS,
                    "FAL1-71427-Gatherer", "FAL1-71427-" + SAMPLE_RANKS]:
            self.assertRegex(say(bad), r"doesn't read.*cut off", bad)
        whole = SAMPLE
        self.assertRegex(say(whole[:-1]), r"Plan 1 .* doesn't read.*cut off")          # one rank short
        self.assertRegex(say(whole[:-12]), r"Plan 1 .* doesn't read")                  # cut off in the ranks
        self.assertRegex(say(whole[:whole.index("-", 6) + 4]), r"doesn't read")        # cut off in the name
        self.assertRegex(say(whole + "0"), r"Plan 1 .* doesn't read")                  # one rank too many
        self.assertRegex(say("FAL1-71427-Gatherer-" + SAMPLE_RANKS.upper().replace("0", "Z")), r"Plan 1 .* doesn't read")
        self.assertRegex(say(whole + ".Fisher"), r"Plan 2 .* doesn't read")
        self.assertRegex(say(whole + ".Fisher-" + SAMPLE_RANKS + "0"), r"Plan 2 .* doesn't read")
        self.assertRegex(say(whole + "..Fisher-" + SAMPLE_RANKS), r"Plan 2 .* doesn't read")
        for bad in ["Gath%2", "Ga%ZZth", "%FF%FE", "%C3"]:
            self.assertRegex(say("FAL1-71427-" + bad + "-" + SAMPLE_RANKS), r"name of plan 1 .* cut off", bad)
        # a good plan after a bad one in a paste doesn't hide it
        self.assertRegex(say(whole[:-1] + " " + whole), r"Plan 1 .* doesn't read")

    def test_find_says_whether_a_text_has_a_legacy_code(self):
        find = L.eval("function(t) return FA.LegacyCode.Find(t) end")
        self.assertTrue(find("see " + SAMPLE))
        self.assertTrue(find("FAL9-"))
        self.assertFalse(find("FAT3-70170-warrior-A-0a-0 FAG1-warrior-0"))
        self.assertFalse(find(""))

    def test_a_long_run_of_dots_reads_at_once(self):
        timed = L.eval("function(t) local c = os.clock(); local p, e = FA.LegacyCode.Read(t); return p and #p, e, os.clock() - c end")
        n, err, seconds = timed(SAMPLE + "." * 200000)
        self.assertEqual(n, 1)
        self.assertLess(seconds, 1)
        n, err, seconds = timed("FAL1-" + ".-" * 100000 + "a")
        self.assertIsNone(n)
        self.assertLess(seconds, 1)

    def test_names_encode_the_same_under_every_locale(self):
        # %w follows the C locale: under a UTF-8 one it takes bytes above 127 for letters (as BuildCode's test says)
        before = locale.setlocale(locale.LC_CTYPE)
        tried = []
        try:
            for name in ["C", "en_US.UTF-8", "C.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8", "ja_JP.UTF-8"]:
                try:
                    locale.setlocale(locale.LC_CTYPE, name)
                except locale.Error:
                    continue
                tried.append(name)
                self.assertEqual(self.write("Ünï 名"), "FAL1-71427-%C3%9Cn%C3%AF%20%E5%90%8D-" + SAMPLE_RANKS, name)
                self.assertEqual(self.plans(SAMPLE + "—and more")[0], ["Gatherer's Path|%s|71427" % SAMPLE_RANKS], name)
        finally:
            locale.setlocale(locale.LC_CTYPE, before)
        self.assertIn("C", tried)


class Legacy(unittest.TestCase):
    """Legacy.lua: the account's plans, where it is on one, and Apply across the three Legacy trees' configs."""

    def setUp(self):
        L.run("RESET('traits'); LEGACY_ON = true")

    def steps(self, byName, build=71427):
        """The steps Progress lists for a plan, a line each: tree, perk and the rank it makes."""
        return L.eval("""function(build)
          local p, why = FA.Legacy.Progress({ name = 'P', ranks = LPLAN(%s), build = build })
          if not p then return nil, why end
          local out = {}
          for i, s in ipairs(p.steps) do out[i] = s.tree.name:sub(1, 3) .. ' ' .. s.name .. ' ' .. s.rank end
          return table.concat(out, '\\n'), p.over, #p.blocked
        end""" % lua_table(byName))(build)

    def apply(self, byName, build=71427):
        return L.eval("function(build) return FA.ApplyLegacy({ name = 'P', id = 1, ranks = LPLAN(%s), build = build }) end" % lua_table(byName))(build)

    def log(self):
        return [v for _, v in sorted(L.eval("LOG").items())]

    def account(self):
        """The account's committed ranks by perk name, those above 0."""
        return {k: v for k, v in L.eval("function() local out = {} for _, p in ipairs(FA.Legacy.PERKS) do if (LEG[p.node] or 0) > 0 then out[p.name] = LEG[p.node] end end return out end")().items()}

    # ---- the perks
    def test_the_table_is_of_the_sites_build_and_order(self):
        self.assertEqual(L.eval("FA.Legacy.BUILD"), 71427)
        self.assertEqual(L.eval("FA.Legacy.CLIENT"), "1.60.1.71427")
        self.assertEqual(L.eval("#FA.Legacy.PERKS"), 27)
        names = L.eval("function() local out = {} for i, p in ipairs(FA.Legacy.PERKS) do out[i] = p.name end return out end")()
        at = lambda i: names[i]
        # the sample plan's places, as the site's own test checks them in the data
        self.assertEqual([at(1), at(2), at(11), at(12), at(20), at(24)], ["Master Chef", "Working Overtime", "Well Rested", "Talented", "Gourmand", "The Quick and the Dead"])
        trees = L.eval("function() local out = {} for i, p in ipairs(FA.Legacy.PERKS) do out[i] = p.tree end return table.concat(out, ',') end")()
        self.assertEqual(trees, ",".join(["1187"] * 9 + ["1188"] * 9 + ["1189"] * 9))
        # nodes, max ranks and the locked ones (the game's "Unknown" perks)
        node = lambda i: L.eval("FA.Legacy.PERKS[%d].node" % i)
        self.assertEqual([node(1), node(2), node(12), node(19), node(27)], [110289, 110290, 110298, 110319, 110314])
        self.assertEqual(L.eval("FA.Legacy.PERKS[12].node"), L.eval("FA.TALENTED_NODE"))   # the perk the addon reads for the first level
        self.assertEqual(sum(L.eval("FA.Legacy.PERKS[%d].max" % i) for i in range(1, 28)), 5 + 5 + 2 + 1 + 5 + 3 + 1 + 1 + 2 + 2 + 5 + 5 + 1 + 1 + 5 + 3 + 1 + 2 + 5 + 3 + 2 + 1 + 1 + 2 + 1 + 5 + 5)
        self.assertEqual([i for i in range(1, 28) if L.eval("FA.Legacy.PERKS[%d].locked" % i)], [7, 8, 13, 14, 22, 23])
        # a perk's prerequisite is another perk of its tree
        self.assertEqual(L.eval("FA.Legacy.PERKS[4].afterIndex"), 3)    # Dedicated Study after Bartering
        self.assertEqual(L.eval("FA.Legacy.PERKS[12].afterIndex"), 11)  # Talented after Well Rested
        self.assertIsNone(L.eval("FA.Legacy.PERKS[1].afterIndex"))

    # ---- what the strip is drawn from (#1594)
    def test_every_perk_has_the_sites_icon_and_every_tree_a_short_name(self):
        icons = L.eval("function() local out = {} for i, p in ipairs(FA.Legacy.PERKS) do out[i] = p.icon end return out end")()
        self.assertEqual(len(icons), 27)
        self.assertTrue(all(isinstance(v, str) and v for v in icons.values()))
        self.assertEqual((icons[1], icons[2], icons[12], icons[27]), ("achievement_profession_chefhat", "inv_misc_pocketwatch_03", "ability_marksmanship", "inv_scroll_03"))
        self.assertEqual([t.short for t in L.eval("FA.Legacy.TREES").values()], ["Prof", "Adv", "Res"])

    def order(self, byName, build=71427):
        return L.eval("""function(build)
          local out = {}
          for i, s in ipairs(FA.Legacy.Order({ name = 'P', ranks = LPLAN(%s), build = build })) do out[i] = s.tree.name:sub(1, 3) .. ' ' .. s.name .. ' ' .. s.rank end
          return table.concat(out, '\\n')
        end""" % lua_table(byName))(build)

    def test_order_is_every_rank_of_the_plan_from_nothing_in_the_buying_order(self):
        order = self.order(GATHERER).split("\n")
        self.assertEqual(len(order), 16)
        self.assertEqual(order[:7], ["Pro Working Overtime %d" % n for n in range(1, 6)] + ["Pro Master Chef 1", "Adv Well Rested 1"])
        self.assertEqual(order[-5:], ["Adv Talented 1", "Res Gourmand 1", "Res Gourmand 2", "Res Gourmand 3", "Res The Quick and the Dead 1"])
        # it is what Progress lists for an account with nothing, and doesn't read the account
        self.assertEqual(self.steps(GATHERER)[0], self.order(GATHERER))
        L.run("LSET({ ['Working Overtime'] = 5, ['Well Rested'] = 2 })")
        self.assertEqual(self.order(GATHERER).split("\n"), order)
        # a perk the plan can't buy as it stands has no rank in it, and a plan from another build has none
        self.assertEqual(self.order({"Master Chef": 1}), "")
        self.assertEqual(self.order(GATHERER, 70001), "")

    def test_apply_with_a_limit_buys_that_many_ranks_of_the_first_tree(self):
        ok, said = self.apply_limit(GATHERER, 1)
        self.assertEqual((ok, said), (True, "Working Overtime"))
        self.assertEqual(self.log(), ["buy Working Overtime", "commit 1187"])
        self.assertEqual(self.account(), {"Working Overtime": 1})
        # more than the plan has left is what it has; none refused is not asked for
        L.run("LOG = {}")
        ok, said = self.apply_limit(GATHERER, 99)
        self.assertEqual(said.split(", ")[0], "Working Overtime x4")
        self.assertEqual(self.account(), GATHERER)

    def apply_limit(self, byName, limit):
        return L.eval("function(limit) return FA.ApplyLegacy({ name = 'P', id = 1, ranks = LPLAN(%s), build = 71427 }, limit) end" % lua_table(byName))(limit)

    def test_a_refused_single_rank_rolls_back_its_tree(self):
        L.run("LREFUSE = 110290")
        ok, said = self.apply_limit(GATHERER, 1)
        self.assertEqual((ok, said), (False, "The game wouldn't take Working Overtime rank 1 (Professions). Nothing was bought in Professions."))
        self.assertEqual(self.log(), ["refused Working Overtime", "rollback 1187"])
        self.assertEqual(self.account(), {})
        L.run("LREFUSE = nil; LOG = {}; LFAIL_COMMIT = true")
        ok, said = self.apply_limit(GATHERER, 1)
        self.assertEqual((ok, said), (False, "The game wouldn't apply the Professions perks. Nothing was bought in Professions."))
        self.assertEqual(self.log(), ["buy Working Overtime", "commit 1187", "rollback 1187"])

    def test_applying_is_true_while_the_addons_commit_casts(self):
        self.assertFalse(L.eval("FA.Legacy.Applying()"))
        L.run("LFAIL_COMMIT = 'late'")
        self.apply_limit(GATHERER, 1)
        self.assertTrue(L.eval("FA.Legacy.Applying()"))       # staged, and the game hasn't answered
        L.run("EVENT('CONFIG_COMMIT_FAILED', 201)")
        self.assertFalse(L.eval("FA.Legacy.Applying()"))
        L.run("LFAIL_COMMIT = 'late'")
        self.apply_limit(GATHERER, 1)
        L.run("LSTAGED = {}")                                  # the event never came, but nothing is staged any more
        self.assertFalse(L.eval("FA.Legacy.Applying()"))

    # ---- the plans kept for the account
    def test_plans_are_kept_for_the_account_and_one_is_followed(self):
        L.run("FA.Legacy.Add({ { name = 'A', ranks = LPLAN({ ['Working Overtime'] = 5 }), build = 71427 }, { name = 'B', ranks = LPLAN({}), build = 70001 } })")
        self.assertEqual(L.eval("#FA.Legacy.Plans()"), 2)
        self.assertEqual(L.eval("FA.Legacy.Plans()[1].id"), 1)
        L.run("FA.Legacy.SetActive(2)")
        self.assertEqual(L.eval("FA.Legacy.Active().name"), "B")
        # pasting a plan again as the site has it now updates its build and keeps its id, and the follow
        L.run("FA.Legacy.Add({ { name = 'B', ranks = LPLAN({}), build = 71427 } })")
        self.assertEqual((L.eval("#FA.Legacy.Plans()"), L.eval("FA.Legacy.Active().build"), L.eval("FA.Legacy.Active().id")), (2, 71427, 2))
        # the same ranks under another name is another plan
        L.run("FA.Legacy.Add({ { name = 'C', ranks = LPLAN({}), build = 71427 } })")
        self.assertEqual(L.eval("#FA.Legacy.Plans()"), 3)
        self.assertTrue(L.eval("FA.Legacy.Forget(2)"))
        self.assertIsNone(L.eval("FA.Legacy.Active()"))
        self.assertFalse(L.eval("FA.Legacy.Forget(99)"))
        self.assertEqual(L.eval("FA.Legacy.Plans()[2].name"), "C")

    def test_plans_are_account_wide_not_a_classes(self):
        L.run("FA.Legacy.Add({ { name = 'A', ranks = LPLAN({}), build = 71427 } }); FA.class = 'mage'")
        self.assertEqual(L.eval("#FA.Legacy.Plans()"), 1)
        L.run("FA.class = 'warrior'")

    def test_saved_plans_that_are_damaged_are_dropped_or_repaired_at_load(self):
        ranks = SAMPLE_RANKS
        L.run("""FA.db.legacy = {
          'junk', { name = 'Short', ranks = '0101', build = 71427 }, { name = 'Caps', ranks = '%s', build = 71427 },
          { name = 5, ranks = '%s', build = 'x', id = 4 }, { name = 'Dup', ranks = '%s', build = 70001, id = 4 }, { name = 'Fine', ranks = '%s', build = 71427, id = 9 } }
          FA.db.legacyFollow = 9; FA.db.nextId = 2""" % ("A" * 27, ranks, ranks, ranks))
        dropped, repaired = L.eval("function() return FA.Legacy.Repair() end")()
        self.assertEqual((dropped, repaired), (3, 2))
        names = [(p.name, p.build) for p in L.eval("FA.db.legacy").values()]
        self.assertEqual(names, [("", 0), ("Dup", 70001), ("Fine", 71427)])
        ids = [p.id for p in L.eval("FA.db.legacy").values()]
        self.assertEqual(len(set(ids)), 3)
        self.assertGreater(L.eval("FA.db.nextId"), max(ids))
        self.assertEqual(L.eval("FA.db.legacyFollow"), 9)
        L.run("FA.db.legacyFollow = 777; FA.Legacy.Repair()")
        self.assertIsNone(L.eval("FA.db.legacyFollow"))
        # at load, FA.Init says so
        L.run("PRINTED = ''; ForeverArmouryDB = { legacy = { 'junk', { name = 'A', ranks = '%s', build = 71427 } } }; FA.Init()" % ranks)
        self.assertIn("Your saved Legacy plans were damaged: dropped 1 saved Legacy plan it couldn't read, and repaired 1 saved Legacy plan with a missing name, build or id.", L.eval("PRINTED"))
        L.run("ForeverArmouryDB = { legacy = 5 }; FA.Init()")
        self.assertEqual(L.eval("#FA.db.legacy"), 0)

    def test_export_gives_a_code_a_build(self):
        self.assertIsNone(L.eval("FA.Legacy.Export()"))
        L.run("""FA.Legacy.Add({ { name = "Gatherer's Path", ranks = '%s', build = 71427 }, { name = 'Old', ranks = LPLAN({}), build = 70001 },
          { name = 'Second', ranks = LPLAN({ Gourmand = 1 }), build = 71427 } })""" % SAMPLE_RANKS)
        lines = L.eval("FA.Legacy.Export()").split("\n")
        self.assertEqual(lines, [SAMPLE + ".Second-" + "0" * 19 + "1" + "0" * 7, "FAL1-70001-Old-" + "0" * 27])
        # and it reads back as the plans that were kept
        got = L.eval("function(t) local plans = FA.LegacyCode.Read(t); return #plans end")("\n".join(lines))
        self.assertEqual(got, 3)

    # ---- where the account is on a plan
    def test_a_plan_from_nothing_lists_every_rank_in_an_order_the_game_takes(self):
        L.run("LEGACY_ON = true")
        steps, over, blocked = self.steps(GATHERER)
        self.assertEqual(steps.split("\n"),
                         ["Pro Working Overtime 1", "Pro Working Overtime 2", "Pro Working Overtime 3", "Pro Working Overtime 4", "Pro Working Overtime 5", "Pro Master Chef 1",   # Master Chef wants 5 points on the tree first
                          "Adv Well Rested 1", "Adv Well Rested 2", "Adv Well Rested 3", "Adv Well Rested 4", "Adv Well Rested 5", "Adv Talented 1",                            # and Talented a full Well Rested
                          "Res Gourmand 1", "Res Gourmand 2", "Res Gourmand 3", "Res The Quick and the Dead 1"])
        self.assertEqual((over, blocked), (0, 0))
        p = L.eval("""function() local p = FA.Legacy.Progress({ ranks = LPLAN({ ['Master Chef'] = 1, ['Working Overtime'] = 5 }), build = 71427 })
          return p.wanted, p.had, p.spent, p.perks[1].want, p.perks[2].want, p.perks[2].have end""")()
        self.assertEqual(p, (6, 0, 0, 1, 5, 0))

    def test_a_perk_waits_for_its_points_and_rows_come_in_order(self):
        # Bartering (row 2) wants 5 points on the tree first, which Working Overtime gives; Bountiful Harvest (row 3) wants none
        steps, _, blocked = self.steps({"Working Overtime": 5, "Bountiful Harvest": 2, "Bartering": 2})
        self.assertEqual(steps.split("\n"), ["Pro Working Overtime %d" % n for n in range(1, 6)] + ["Pro Bartering 1", "Pro Bartering 2", "Pro Bountiful Harvest 1", "Pro Bountiful Harvest 2"])
        self.assertEqual(blocked, 0)
        # Dedicated Study wants a full Bartering and 10 points on the tree
        # Dedicated Study (row 2) wants a full Bartering and 10 points on the tree's other perks: it comes the moment they are
        # there, ahead of the rest of Bountiful Harvest (row 3), which has been taking the points meanwhile
        steps, _, blocked = self.steps({"Working Overtime": 5, "Bountiful Harvest": 5, "Bartering": 2, "Dedicated Study": 1})
        lines = steps.split("\n")
        self.assertEqual(lines[lines.index("Pro Bountiful Harvest 3") + 1:], ["Pro Dedicated Study 1", "Pro Bountiful Harvest 4", "Pro Bountiful Harvest 5"])
        self.assertEqual(blocked, 0)

    def test_a_part_done_plan_lists_what_is_left(self):
        L.run("LSET({ ['Working Overtime'] = 5, ['Well Rested'] = 2 })")
        steps, over, blocked = self.steps(GATHERER)
        lines = steps.split("\n")
        self.assertEqual(lines[0], "Pro Master Chef 1")
        self.assertEqual(lines[1:4], ["Adv Well Rested 3", "Adv Well Rested 4", "Adv Well Rested 5"])
        self.assertEqual(len(lines), 16 - 7)
        # more than the plan has: counted, never taken back
        L.run("LSET({ ['Reinforce'] = 3, ['Field Guide'] = 1 })")
        steps, over, blocked = self.steps(GATHERER)
        self.assertEqual(over, 4)
        self.assertEqual(len(steps.split("\n")), 9)
        # a plan that is done has no steps
        L.run("LSET({ ['Master Chef'] = 1, ['Well Rested'] = 5, ['Talented'] = 1, ['Gourmand'] = 3, ['The Quick and the Dead'] = 1 })")
        self.assertEqual(self.steps(GATHERER)[0], "")

    def test_a_plan_that_cant_be_bought_as_it_stands_says_so(self):
        # Master Chef wants 5 points on the tree first, which the plan doesn't give; Talented wants a full Well Rested
        blocked = L.eval("""function() local p = FA.Legacy.Progress({ ranks = LPLAN({ ['Master Chef'] = 1, ['Talented'] = 1, ['Well Rested'] = 2 }), build = 71427 })
          local out = {} for i, b in ipairs(p.blocked) do out[i] = FA.Legacy.PERKS[b.perk].name .. ': ' .. b.why end
          return table.concat(out, '|'), #p.steps end""")()
        self.assertEqual(blocked, ("Master Chef: the plan has too few points in Professions before it|Talented: the plan doesn't fill Well Rested first", 2))
        # a perk the game doesn't sell yet (one of the Unknown ones)
        ranks = "0" * 6 + "1" + "0" * 20
        blocked = L.eval("function(r) local p = FA.Legacy.Progress({ ranks = r, build = 71427 }); return FA.Legacy.PERKS[p.blocked[1].perk].node, p.blocked[1].why, #p.steps end")(ranks)
        self.assertEqual(blocked, (113508, "the game doesn't sell it yet", 0))

    def test_a_plan_from_another_build_is_shown_and_never_followed(self):
        steps, why = self.steps(GATHERER, 70001)
        self.assertIsNone(steps)
        self.assertIn("client build 70001", why)
        self.assertIn("71427", why)
        _, why = self.steps(GATHERER, 0)
        self.assertIn("client build unknown", why)
        self.assertTrue(L.eval("FA.Legacy.Differs({ build = 70001 })"))
        self.assertFalse(L.eval("FA.Legacy.Differs({ build = 70425 })"))
        # the site's build moves with every refresh of the game's data, and the perks stayed as they were: a plan from
        # any build that had this table is the same plan (a new code from the site said it was another's)
        self.assertFalse(L.eval("FA.Legacy.Differs({ build = 71427 })"))
        self.assertFalse(L.eval("FA.Legacy.Differs({ build = 70755 })"))
        self.assertTrue(L.eval("FA.Legacy.Differs({ build = 71428 })"))   # one the addon hasn't seen is not taken on trust
        self.assertTrue(L.eval("FA.Legacy.SAME[FA.Legacy.BUILD]"))
        for build in (70425, 70755, 71427):
            self.assertIsNotNone(self.steps(GATHERER, build)[0], build)   # and Apply has steps for it, not a refusal
        ok, said = self.apply(GATHERER, 70001)
        self.assertFalse(ok)
        self.assertIn("70001", said)
        self.assertEqual(self.log(), [])

    def test_the_game_hasnt_given_the_trees_yet(self):
        L.run("LEGACY_ON = false")
        steps, why = self.steps(GATHERER)
        self.assertIsNone(steps)
        self.assertIn("hasn't given the Legacy trees yet", why)
        L.run("LEGACY_ON = true; local f = C_Traits.GetNodeInfo; C_Traits.GetNodeInfo = function(c, n) if n == 110298 then return nil end return f(c, n) end; SAVED = f")
        steps, why = self.steps(GATHERER)
        L.run("C_Traits.GetNodeInfo = SAVED")
        self.assertIsNone(steps)
        self.assertIn("doesn't know the Legacy perk Talented (node 110298)", why)

    # ---- the points
    def test_the_points_and_the_cap_come_from_the_games_currency(self):
        self.assertEqual(L.eval("function() return FA.Legacy.Points() end")(), (16, 16))
        L.run("LPOINTS, LCAP = 7, 20")
        self.assertEqual(L.eval("function() local a, c = FA.Legacy.Points(); return a .. '/' .. c end")(), "7/20")
        L.run("LPOINTS = nil")   # the game says nothing
        self.assertEqual(L.eval("function() local a, c = FA.Legacy.Points(); return a == nil and c == nil end")(), True)
        L.run("LEGACY_ON = false")
        self.assertEqual(L.eval("function() local a, c = FA.Legacy.Points(); return a == nil and c == nil end")(), True)

    def plan_size(self, byName=GATHERER):
        return L.eval("function() local list, p, held = FA.Legacy.Plan({ ranks = LPLAN(%s), build = 71427 }); return list and #list, list and held, (not list) and p or nil end" % lua_table(byName))()

    def test_the_points_available_stop_the_list(self):
        self.assertEqual(self.plan_size(), (16, 0, None))
        L.run("LPOINTS = 4")
        self.assertEqual(self.plan_size(), (4, 12, None))
        L.run("LPOINTS = 0")
        self.assertEqual(self.plan_size(), (None, None, "You have no Legacy points to spend."))
        # the game saying nothing: the cap alone limits it, and the game turns down what it won't sell
        L.run("LPOINTS = nil")
        self.assertEqual(self.plan_size(), (16, 0, None))

    def test_the_cap_stops_the_list(self):
        L.run("LSET({ ['Bountiful Harvest'] = 5, ['Thrill of Adventure'] = 5, ['Reinforce'] = 5 }); LPOINTS = 16")   # 15 spent elsewhere
        self.assertEqual(self.plan_size(), (1, 15, None))
        L.run("LSET({ ['Diplomat'] = 1 })")
        self.assertEqual(self.plan_size(), (None, None, "You have spent the seasonal cap of 16 Legacy points."))
        # the cap is the game's when it says one
        L.run("LCAP = 18")
        self.assertEqual(self.plan_size()[0:2], (2, 14))
        L.run("LCAP = nil")   # not told: the table's 16
        self.assertEqual(self.plan_size(), (None, None, "You have spent the seasonal cap of 16 Legacy points."))

    def test_nothing_to_buy_says_why(self):
        L.run("LSET({ ['Master Chef'] = 1, ['Working Overtime'] = 5, ['Well Rested'] = 5, ['Talented'] = 1, ['Gourmand'] = 3, ['The Quick and the Dead'] = 1 })")
        self.assertEqual(self.plan_size(), (None, None, "Every rank of this plan is bought."))
        got = self.plan_size({"Master Chef": 1})[2]
        self.assertEqual(got, "Every rank of this plan is bought.")   # Master Chef is had; the rest is empty
        L.run("LEG = {}")
        self.assertIn("Master Chef, the plan has too few points", self.plan_size({"Master Chef": 1})[2])

    # ---- Apply
    def test_apply_buys_a_plan_from_nothing_tree_by_tree(self):
        ok, said = self.apply(GATHERER)
        self.assertTrue(ok)
        self.assertEqual(said, "Working Overtime x5, Master Chef, Well Rested x5, Talented, Gourmand x3, The Quick and the Dead")
        log = self.log()
        self.assertEqual(log, ["buy Working Overtime"] * 5 + ["buy Master Chef", "commit 1187"] + ["buy Well Rested"] * 5 + ["buy Talented", "commit 1188"] +
                         ["buy Gourmand"] * 3 + ["buy The Quick and the Dead", "commit 1189"])
        self.assertEqual(self.account(), GATHERER)
        self.assertEqual(L.eval("LAVAILABLE()"), 0)
        # the plan is done: nothing more to buy
        self.assertEqual(self.apply(GATHERER), (False, "Every rank of this plan is bought."))

    def test_apply_buys_what_a_part_done_plan_still_needs(self):
        L.run("LSET({ ['Working Overtime'] = 5, ['Well Rested'] = 2 }); LPOINTS = 9")
        ok, said = self.apply(GATHERER)
        self.assertTrue(ok)
        self.assertEqual(said, "Master Chef, Well Rested x3, Talented, Gourmand x3, The Quick and the Dead")
        self.assertEqual(self.account(), GATHERER)

    def test_apply_stops_at_the_points_available_and_the_cap(self):
        L.run("LPOINTS = 7")
        ok, said = self.apply(GATHERER)
        self.assertTrue(ok)
        self.assertEqual(said, "Working Overtime x5, Master Chef, Well Rested")   # the first seven, in order
        self.assertEqual(self.account(), {"Working Overtime": 5, "Master Chef": 1, "Well Rested": 1})
        self.assertEqual(L.eval("LAVAILABLE()"), 0)
        # under the cap: 12 spent elsewhere, 4 left of it, and 9 points to spend
        L.run("LEG = {}; LOG = {}; LSET({ ['Diplomat'] = 5, ['Thrill of Adventure'] = 5, ['Reinforce'] = 2 }); LPOINTS = 9")
        ok, said = self.apply(GATHERER)
        self.assertTrue(ok)
        self.assertEqual(said, "Working Overtime x4")
        self.assertEqual(self.account()["Working Overtime"], 4)
        self.assertEqual(self.log(), ["buy Working Overtime"] * 4 + ["commit 1187"])   # no tree past the first was touched

    def test_a_refused_purchase_rolls_back_that_tree_only(self):
        L.run("LREFUSE = 110298")   # the game turns down Talented
        ok, said = self.apply(GATHERER)
        self.assertFalse(ok)
        self.assertIn("The game wouldn't take Talented rank 1 (Adventure). Nothing was bought in Adventure.", said)
        self.assertIn("Bought: Working Overtime x5, Master Chef, Gourmand x3, The Quick and the Dead.", said)
        self.assertEqual(self.account(), {"Working Overtime": 5, "Master Chef": 1, "Gourmand": 3, "The Quick and the Dead": 1})
        log = self.log()
        self.assertEqual(log[log.index("refused Talented") + 1], "rollback 1188")
        self.assertNotIn("commit 1188", log)
        self.assertIn("commit 1187", log)
        self.assertIn("commit 1189", log)
        self.assertIsNone(L.eval("LSTAGED[202]"))
        # a rank counted in the message: the second of a perk with more than one
        L.run("LEG = {}; LOG = {}; LPOINTS = 16; LREFUSE = 110301")   # Well Rested
        ok, said = self.apply(GATHERER)
        self.assertIn("The game wouldn't take Well Rested rank 1 (Adventure)", said)

    def test_a_commit_the_game_turns_down_is_rolled_back(self):
        L.run("LFAIL_COMMIT = true")   # every tree's
        ok, said = self.apply(GATHERER)
        self.assertFalse(ok)
        self.assertEqual(said.count("Nothing was bought in"), 3)
        self.assertIn("The game wouldn't apply the Professions perks. Nothing was bought in Professions.", said)
        self.assertEqual(self.account(), {})
        self.assertEqual([x for x in self.log() if x.startswith("rollback")], ["rollback 1187", "rollback 1188", "rollback 1189"])
        self.assertEqual(L.eval("next(LSTAGED)"), None)
        # one tree's alone
        L.run("LOG = {}; LFAIL_COMMIT = 202")
        ok, said = self.apply(GATHERER)
        self.assertFalse(ok)
        self.assertIn("Adventure perks", said)
        self.assertNotIn("Professions perks", said)
        self.assertEqual(self.account(), {"Working Overtime": 5, "Master Chef": 1, "Gourmand": 3, "The Quick and the Dead": 1})
        self.assertIn("Bought: Working Overtime x5, Master Chef, Gourmand x3, The Quick and the Dead.", said)

    def test_a_commit_the_game_fails_after_it_started_is_rolled_back_by_the_event(self):
        L.run("LFAIL_COMMIT = 'late'")   # the cast starts; nothing is applied
        ok, said = self.apply({"Working Overtime": 2})
        self.assertTrue(ok)   # started
        self.assertEqual(L.eval("LSTAGED[201][110290]"), 2)
        L.run("PRINTED = ''; EVENT('CONFIG_COMMIT_FAILED', 201); FLUSH()")
        self.assertIsNone(L.eval("LSTAGED[201]"))
        self.assertEqual(self.log()[-1], "rollback 1187")
        self.assertIn("The game didn't apply the Legacy perks, so they were rolled back. Nothing was bought.", L.eval("PRINTED"))
        # an event for a config the addon didn't commit, or after the game said yes, is the game's
        L.run("PRINTED = ''; LOG = {}; EVENT('CONFIG_COMMIT_FAILED', 201); EVENT('CONFIG_COMMIT_FAILED', 202); EVENT('CONFIG_COMMIT_FAILED')")
        self.assertEqual(self.log(), [])
        self.assertNotIn("Legacy perks", L.eval("PRINTED"))
        L.run("LFAIL_COMMIT = false; LOG = {}")
        ok, said = self.apply({"Working Overtime": 2})
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 201); PRINTED = ''; EVENT('CONFIG_COMMIT_FAILED', 201)")
        self.assertEqual([x for x in self.log() if x.startswith("rollback")], [])
        self.assertNotIn("Legacy perks", L.eval("PRINTED"))
        # no config in the event: the commit in flight is the one
        L.run("LFAIL_COMMIT = 'late'; LOG = {}")
        self.apply({"Well Rested": 1})
        L.run("PRINTED = ''; EVENT('CONFIG_COMMIT_FAILED')")
        self.assertEqual(self.log()[-1], "rollback 1188")
        self.assertIn("The game didn't apply the Legacy perks", L.eval("PRINTED"))

    def test_a_commit_the_game_fails_inside_the_call_is_said_by_apply(self):
        L.run("LFAIL_COMMIT = 'now'; PRINTED = ''")
        ok, said = self.apply({"Working Overtime": 2})
        self.assertFalse(ok)
        self.assertIn("The game wouldn't apply the Professions perks. Nothing was bought in Professions.", said)
        self.assertEqual(self.log()[-1], "rollback 1187")
        self.assertNotIn("Legacy perks, so they were rolled back", L.eval("PRINTED"))   # apply says it, the event doesn't say it twice
        self.assertIsNone(L.eval("LSTAGED[201]"))

    def test_a_commit_the_game_confirms_inside_the_call_is_a_success(self):
        L.run("LFAIL_COMMIT = 'updated'; PRINTED = ''")
        ok, said = self.apply(GATHERER)
        self.assertTrue(ok, said)
        self.assertEqual(said, "Working Overtime x5, Master Chef, Well Rested x5, Talented, Gourmand x3, The Quick and the Dead")
        self.assertEqual(self.account(), GATHERER)
        self.assertEqual([x for x in self.log() if x.startswith("rollback")], [])
        # and a late failure event after it is the game's, not the addon's
        L.run("EVENT('CONFIG_COMMIT_FAILED', 201)")
        self.assertEqual([x for x in self.log() if x.startswith("rollback")], [])
        self.assertNotIn("Legacy perks", L.eval("PRINTED"))

    def test_apply_refuses_in_combat(self):
        L.run("COMBAT = true")
        ok, said = self.apply(GATHERER)
        self.assertEqual((ok, said), (False, "You can't change Legacy perks in combat."))
        self.assertEqual(self.log(), [])

    def test_apply_leaves_the_legacy_windows_own_staged_changes_alone(self):
        L.run("LSTAGED[202] = { [110301] = 1 }")   # a rank bought in the window and not applied
        ok, said = self.apply(GATHERER)
        self.assertEqual((ok, said), (False, "The Legacy window has changes waiting. Apply or undo them there first."))
        self.assertEqual(self.log(), [])
        self.assertEqual(L.eval("LSTAGED[202][110301]"), 1)   # and not rolled back

    def test_apply_with_no_plan_to_buy_buys_nothing(self):
        ok, said = self.apply({})
        self.assertEqual((ok, said), (False, "Every rank of this plan is bought."))
        self.assertEqual(self.log(), [])

    def test_a_missing_trait_function_is_said_not_an_error(self):
        L.run("SAVED = C_Traits.ConfigHasStagedChanges; C_Traits.ConfigHasStagedChanges = nil")
        self.assertFalse(L.eval("FA.Legacy.HasStaged()"))   # nothing to ask: the game's own refusals roll back
        L.run("C_Traits.ConfigHasStagedChanges = SAVED")


class UI(unittest.TestCase):
    """TalentUI.lua and GearUI.lua run against a mock of the frame API: every path draws without a Lua error."""

    @classmethod
    def setUpClass(cls):
        L.run("RESET('traits')")
        L.run(UI_STUB)
        for name in ("Strip.lua", "TalentUI.lua", "GearUI.lua", "LegacyUI.lua"):
            L.run("""
              local f = assert(io.open(ROOT .. '/%s', 'rb')); local src = f:read('*a'); f:close()
              assert((loadstring or load)(src, '@%s'))('ForeverArmoury', FA)
            """ % (name, name))
        L.run("FA.HookTalentFrame(); FA.HookCharacterFrame(); FA.HookLegacyFrame(); FA.SetupOptions()")

    TALL = 76 + 63 * 16   # a strip of 16 slots at 44 px: header and footer, then 16 times the pitch

    def setUp(self):
        L.run("TALL = %d" % self.TALL)
        L.run("RESET('traits'); POPUPS = {}; LIT = nil; LSHOWN_TREE = 1187; LegacySystemFrame:Show(); ForeverArmouryTalentStrip.GetHeight = function() return TALL end; ForeverArmouryLegacyStrip.GetHeight = function() return TALL end; FA.Refresh(); FA.RefreshLegacy()")   # TALL: a window that holds the small builds and the 16-rank plan whole; the refresh puts out what a test left lit
        L.run("for _, t in ipairs({ ShoppingTooltip1, ShoppingTooltip2 }) do t:Hide(); t:ClearAllPoints(); t.GetLeft = nil end; ForeverArmouryGearPanel.GetRight = nil; SIDE = 'left'")

    def panel(self, key):
        return L.eval("function(k) local p = ForeverArmouryTalentPanel; if k == 'status' then return p.status.text end "
                      "if k == 'apply' then return p.apply.text, p.apply.enabled, p.apply.why end end")(key)

    def test_no_builds(self):
        L.run("FA.Refresh()")
        self.assertIn("No builds for this class yet", self.panel("status"))
        self.assertEqual(self.panel("apply")[1], False)

    def test_import_follow_light_and_apply(self):
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAT1-warrior-Arms-" + GATED)
        self.assertTrue(ok)
        self.assertIn("1 Warrior build imported. Following Arms.", said)
        L.run("PLAYER.level = 12; FA.Talents.Forget(); FA.Refresh()")
        self.assertIn("Next: |cffffd100Deflection|r 1/5 (Arms), now.", self.panel("status"))
        self.assertEqual(L.eval("LIT"), L.eval("NODE(1, 1)"))
        text, enabled, why = self.panel("apply")
        self.assertEqual((text, enabled, why), ("Apply 3 points", True, "Deflection x3"))
        L.run("FA.AskApply()")
        popup = L.eval("POPUPS[1]")
        self.assertEqual(popup.which, "FOREVERARMOURY_APPLY")
        self.assertIn("Spend 3 points as Arms says?", popup.text)
        L.run("StaticPopupDialogs.FOREVERARMOURY_APPLY.OnAccept(nil, POPUPS[1].data)")
        self.assertEqual(L.eval("FA.Talents.Spent()"), 3)
        self.assertIn("Spent as Arms says: Deflection x3.", L.eval("PRINTED"))
        L.run("FA.Refresh()")
        text, enabled, why = self.panel("apply")
        self.assertEqual((text, enabled), ("Apply", False))
        self.assertEqual(why, "Your next point comes at level 13.")

    def rows(self):
        return L.eval("function() local out = {} for i, r in ipairs(ForeverArmouryTalentPanel.rows) do out[i] = (r.shown and (r.text.text or '') or false) end return out end")()

    def controls(self):
        return L.eval("function() local p = ForeverArmouryTalentPanel; return p.up.shown, p.up.enabled, p.down.shown, p.down.enabled, p.more.text end")()

    def test_the_build_list_scrolls_to_every_build(self):
        names = ["B%d" % n for n in range(1, 26)]
        L.run("FA.char.buildsOpen = true")   # picking a build closes the list unless it was opened on purpose
        L.run("FA.ImportText('" + " ".join("FAT1-warrior-%s-01%02x" % (n, i) for i, n in enumerate(names)) + "')")
        self.assertEqual(L.eval("#FA.BuildsFor('warrior')"), 25)
        rows = lambda: [r for r in L.eval("function() local out = {} for i, r in ipairs(ForeverArmouryTalentPanel.rows) do out[i] = r.text.text end return out end")().values()]
        self.assertEqual(rows(), names[:10])
        self.assertEqual(self.controls(), (True, False, True, True, "1-10 of 25"))     # at the top: up is off
        press = lambda key: L.run("local b = ForeverArmouryTalentPanel.%s; b.scripts.OnClick(b)" % key)
        press("down")
        self.assertEqual(rows(), names[9:19])                                          # a page, one row kept to read by
        self.assertEqual(self.controls(), (True, True, True, True, "10-19 of 25"))
        press("down"); press("down")
        self.assertEqual(rows(), names[15:25])                                         # as far as it goes: the 25th is a row
        self.assertEqual(self.controls(), (True, True, True, False, "16-25 of 25"))
        # a row picked from down there is the build under it
        L.run("local r = ForeverArmouryTalentPanel.rows[10]; r.scripts.OnClick(r)")
        self.assertEqual(L.eval("FA.ActiveBuild().name"), "B25")
        press("up")
        self.assertEqual(rows(), names[6:16])
        # the mouse wheel moves it a row
        L.run("local p = ForeverArmouryTalentPanel; p.scripts.OnMouseWheel(p, -1)")
        self.assertEqual(rows()[0], "B8")
        L.run("local p = ForeverArmouryTalentPanel; p.scripts.OnMouseWheel(p, 1); p.scripts.OnMouseWheel(p, 1); p.scripts.OnMouseWheel(p, 1)")
        self.assertEqual(rows()[0], "B5")
        L.run("for i = 1, 20 do local p = ForeverArmouryTalentPanel; p.scripts.OnMouseWheel(p, 1) end")
        self.assertEqual(rows(), names[:10])                                           # not past the top
        self.assertEqual(self.controls()[1], False)
        # forgetting builds from the end brings the list back up, and 10 or fewer need no arrows
        L.run("FA.ScrollBuilds(100)")
        self.assertEqual(rows()[0], "B16")
        L.run("for i = 25, 13, -1 do FA.ForgetBuild('warrior', i) end; FA.Refresh()")
        self.assertEqual(rows(), names[2:12])
        self.assertEqual(self.controls(), (True, True, True, False, "3-12 of 12"))
        L.run("FA.ForgetBuild('warrior', 11); FA.ForgetBuild('warrior', 12); FA.Refresh()")
        self.assertEqual(rows(), names[:10])
        self.assertEqual(self.controls()[0:3:2], (False, False))
        self.assertEqual(L.eval("ForeverArmouryTalentPanel.more.shown"), False)

    def test_an_eleventh_build_is_reachable(self):
        L.run("FA.char.buildsOpen = true")
        L.run("FA.ImportText('" + " ".join("FAT1-warrior-B%d-01%02x" % (i, i) for i in range(1, 12)) + "')")
        self.assertEqual(L.eval("ForeverArmouryTalentPanel.rows[10].text.text"), "B10")
        L.run("FA.ScrollBuilds(1)")
        self.assertEqual(L.eval("ForeverArmouryTalentPanel.rows[10].text.text"), "B11")
        L.run("local r = ForeverArmouryTalentPanel.rows[10]; r.scripts.OnClick(r)")
        self.assertEqual(L.eval("FA.ActiveBuild().name"), "B11")

    def test_a_colour_escape_in_a_name_is_drawn_as_typed(self):
        L.run("FA.char.buildsOpen = true")
        L.run("FA.ImportText('FAT1-warrior-A%7CcffFF0000Red%7Cr-" + GATED + "')")
        self.assertEqual(L.eval("FA.ActiveBuild().name"), "A|cffFF0000Red|r")
        self.assertEqual(L.eval("ForeverArmouryTalentPanel.rows[1].text.text"), "A||cffFF0000Red||r")
        self.assertIn("Following A||cffFF0000Red||r.", L.eval("PRINTED"))
        L.run("PLAYER.level = 12; FA.Talents.Forget(); FA.AskApply()")
        self.assertIn("Spend 3 points as A||cffFF0000Red||r says?", L.eval("POPUPS[1].text"))
        L.run("StaticPopupDialogs.FOREVERARMOURY_APPLY.OnAccept(nil, POPUPS[1].data)")
        self.assertIn("Spent as A||cffFF0000Red||r says", L.eval("PRINTED"))
        L.run("FA.ImportText('FAT1-warrior-%7CHplain%7Ch-0a')")
        self.assertEqual(L.eval("ForeverArmouryTalentPanel.rows[2].text.text"), "||Hplain||h")

    def test_an_unnamed_build_is_called_unnamed(self):
        L.run("FA.char.buildsOpen = true")
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAT1-warrior--" + GATED)
        self.assertIn("Following Unnamed.", said)
        self.assertEqual(L.eval("ForeverArmouryTalentPanel.rows[1].text.text"), "Unnamed")
        L.run("local r = ForeverArmouryTalentPanel.rows[1]; r.forget.scripts.OnClick({ GetParent = function() return r end })")
        self.assertEqual(L.eval("POPUPS[1].which"), "FOREVERARMOURY_FORGET")
        self.assertEqual(L.eval("POPUPS[1].text"), "Unnamed")   # the %s of "Forget the build %s on this account?"
        L.run("PRINTED = ''; SlashCmdList.FOREVERARMOURY('list')")
        self.assertIn("> Unnamed (13 points)", L.eval("PRINTED"))

    def test_an_import_before_login_works(self):
        L.run("FA.class = nil; ForeverArmouryDB, ForeverArmouryCharDB = nil, nil; FA.Init()")   # ADDON_LOADED, not yet PLAYER_LOGIN
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAT1-warrior-Arms-" + GATED)
        self.assertTrue(ok)
        self.assertIn("1 Warrior build imported. Following Arms.", said)

    def test_the_apply_button_follows_combat(self):
        L.run("FA.ImportText('FAT1-warrior-Arms-" + GATED + "'); PLAYER.level = 12; FA.Talents.Forget(); FA.Refresh()")
        self.assertEqual(self.panel("apply"), ("Apply 3 points", True, "Deflection x3"))
        # the fight starts: the button waits for the frame, then says why not
        L.run("COMBAT = true; EVENT('PLAYER_REGEN_DISABLED')")
        self.assertEqual(self.panel("apply")[1], True)
        L.run("FLUSH()")
        self.assertEqual(self.panel("apply"), ("Apply", False, "You can't change talents in combat."))
        self.assertIn("Next: |cffffd100Deflection|r", self.panel("status"))   # the rest of the panel is as it was
        L.run("COMBAT = false; EVENT('PLAYER_REGEN_ENABLED'); FLUSH()")
        self.assertEqual(self.panel("apply"), ("Apply 3 points", True, "Deflection x3"))
        L.run("COMBAT = true; EVENT('ACTIVE_COMBAT_CONFIG_CHANGED'); FLUSH()")
        self.assertEqual(self.panel("apply")[1], False)
        L.run("COMBAT = false; FA.Refresh()")

    def test_off_build_points_show_the_swap(self):
        L.run("FA.ImportText('FAT1-warrior-Arms-" + GATED + "'); TREE[3][1][4] = 2; FA.Talents.Forget(); FA.Refresh()")
        status = self.panel("status")
        self.assertIn("2 points aren't in this build|r (Shield Specialization x2).", status)
        self.assertIn("Reset your talents at a class trainer", status)
        self.assertEqual(self.panel("apply")[1], False)

    # ---- a pick that doesn't place is marked, not fatal (#1590)
    OFF = "01" + "00" + "01" + "0c" + "01"   # Deflection, a pick off the trees (Arms 1,1), Deflection, another (Arms 4,1), Deflection

    def follow_off(self, picks=OFF, level=14):
        L.run("PRINTED = ''; FA.ImportText('FAT1-warrior-Arms-%s'); PLAYER.level = %d; FA.Talents.Forget()" % (picks, level))
        L.run("local l = FA.BuildsFor('warrior'); FA.SetActive(l[#l].id); FA.Refresh()")

    def test_import_says_once_which_picks_arent_in_the_trees(self):
        L.run("PRINTED = ''")
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAT1-warrior-Arms-" + self.OFF)
        self.assertTrue(ok)
        self.assertIn("1 Warrior build imported. Following Arms. Arms: 2 talents of this build aren't in your trees: "
                      "Arms row 1, column 1; Arms row 4, column 1. The rest of it works; Apply stops at the first of them.", said)
        self.assertEqual(L.eval("PRINTED").count("aren't in your trees"), 1)
        # a build whose picks all place says nothing of it, and one pick is said in the singular
        L.run("PRINTED = ''")
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAT1-warrior-Fury-0101 FAT1-warrior-Prot-0100")
        self.assertIn("Prot: 1 talent of this build isn't in your trees: Arms row 1, column 1.", said)
        self.assertNotIn("Fury: ", said)
        # a code for another class has no trees here to check
        L.run("PRINTED = ''")
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAT1-mage-Frost-0001")
        self.assertNotIn("trees", said)

    def test_the_panel_lights_the_next_placeable_talent_and_names_the_rest(self):
        self.follow_off()
        status = self.panel("status")
        self.assertIn("|cffff6060" + "2 talents of this build aren't in your trees: Arms row 1, column 1; Arms row 4, column 1|r.", status)
        self.assertIn("Next: |cffffd100Deflection|r 1/5 (Arms), now.", status)
        self.assertEqual(L.eval("LIT"), L.eval("NODE(1, 1)"))
        # more than three are counted, three named
        self.follow_off("00" + "0c" + "0d" + "0e" + "0f" + "01")
        self.assertIn("5 talents of this build aren't in your trees: Arms row 1, column 1; Arms row 4, column 1; Arms row 4, column 2; and 2 more|r.", self.panel("status"))
        # every point the trees have taken: the build isn't "spent" while picks wait that can't be placed
        self.follow_off("0100", 60)
        L.run("TREE[1][1][4] = 1; FA.Talents.Forget(); FA.Refresh()")
        self.assertIn("Every point of this build that your trees have is spent.", self.panel("status"))
        self.assertEqual(self.panel("apply")[1:], (False, "Every point of this build that your trees have is spent."))

    def test_the_strip_shows_an_unplaced_pick_as_a_greyed_question_mark(self):
        self.follow_off()
        self.assertEqual(self.strip(), [
            "next Deflection 1/5|[Now] edge",
            "unplaced off the trees|@11 a=0.5",
            "coming Deflection 2/5|@12",
            "unplaced off the trees|@13 a=0.5",
            "coming Deflection 3/5|@14"])
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[2].tex.texture"), "Interface\\Icons\\INV_Misc_QuestionMark")
        self.assertTrue(L.eval("ForeverArmouryTalentStrip.icons[2].tex.desaturated"))
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.icons[1].tex.desaturated"))
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[2].rank.text"), "")
        self.assertEqual(self.strip_y("divider"), self.HEAD + self.SLOT - 2)   # one line, above the first point after the next: not another after each unplaced pick
        # its tooltip names the cell, and a click does nothing
        tip = self.tip(2)
        self.assertEqual(L.eval("TIP.text"), "Not in your trees")
        self.assertEqual(tip[:2], ["Arms row 1, column 1", "Level 11"])
        self.assertFalse(self.highlighted(2))
        L.run("PRINTED = ''; LOG = {}")
        self.click(2)
        self.click(2, shift=True)
        self.nothing_happened()
        self.hover(2, "OnLeave")

    def test_a_talent_with_no_known_rank_count_shows_a_question_mark(self):
        L.run("NO_MAX = true; NO_ENTRY = true; FA.Talents.Forget()")
        self.follow_off("0101", 12)
        self.assertIn("Next: |cffffd100Deflection|r 1/? (Arms), now.", self.panel("status"))
        self.assertEqual(self.strip(), ["next Deflection 1/?|[Now] edge", "coming Deflection 2/?|@11"])
        self.assertEqual(self.tip(1)[0], "Level 10 \u00b7 Rank 1 of ?")

    def test_apply_spends_the_placeable_points_and_stops_at_the_first_unplaced(self):
        self.follow_off("01" + "01" + "00" + "01" + "01", 14)
        text, enabled, why = self.panel("apply")
        self.assertEqual((text, enabled), ("Apply 2 points", True))
        self.assertEqual(why, "Deflection x2\nStops at Arms row 1, column 1, a talent your trees don't have.")
        L.run("PRINTED = ''; FA.AskApply()")
        self.assertIn("Spend 2 points as Arms says?\n\nDeflection x2\n\nIt stops at Arms row 1, column 1, a talent your trees don't have.", L.eval("POPUPS[1].text"))
        L.run("StaticPopupDialogs.FOREVERARMOURY_APPLY.OnAccept(nil, POPUPS[1].data)")
        self.assertEqual(L.eval("FA.Talents.Spent()"), 2)
        self.assertEqual(self.said(), "Spent as Arms says: Deflection x2. It stopped at Arms row 1, column 1, a talent your trees don't have.")
        # the next point is past the pick that can't place: the panel and the strip's click say why there is nothing to spend
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); PRINTED = ''; FA.Refresh()")
        text, enabled, why = self.panel("apply")
        self.assertEqual((text, enabled), ("Apply", False))
        self.assertEqual(why, "Apply stops at Arms row 1, column 1, a talent your trees don't have, so there is nothing to spend before it.")
        self.assertIn("Next: |cffffd100Deflection|r 3/5", self.panel("status"))
        i = self.icon("next", "Deflection", "3/5")
        self.assertEqual(self.tip(i)[-1], why)
        self.assertFalse(self.highlighted(i))
        L.run("LOG = {}")
        self.click(i)
        self.assertEqual(self.said(), "")
        self.assertEqual(self.trace(), [])

    def test_a_strip_click_takes_the_point_before_the_unplaced_one(self):
        self.follow_off()
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); PRINTED = ''; LOG = {}")
        i = self.icon("next", "Deflection", "1/5")
        self.assertTrue(self.highlighted(i))
        self.assertEqual(self.tip(i)[-1], "Click to take it")   # the one point before the pick off the trees: no "take all"
        self.click(i)
        self.assertEqual(self.said(), "Spent as Arms says: Deflection.")   # one point asked for, one before the pick off the trees

    # ---- the strip of icons beside the talent window (#1562) and its hover (#1563)
    def strip(self):
        """What the strip shows, an icon a line: kind, talent and rank, then | and its level badge (@), label under it ([]), check (v), gold border and alpha."""
        text = L.eval("""function()
          local out = {}
          for i, ic in ipairs(ForeverArmouryTalentStrip.icons) do
            if ic.entry and ic.shown then
              local e, rank = ic.entry, ic.rank.text or ''
              local decor = {}
              if ic.level.shown then decor[#decor + 1] = '@' .. ic.level.text end
              if ic.label.shown then decor[#decor + 1] = '[' .. ic.label.text .. ']' end
              if ic.check.shown then decor[#decor + 1] = 'v' end
              if ic.edge.shown then decor[#decor + 1] = 'edge' end
              if ic.tex.alpha ~= 1 then decor[#decor + 1] = 'a=' .. ic.tex.alpha end
              out[#out + 1] = e.kind .. ' ' .. (e.talent and e.talent.name or 'off the trees') .. (rank ~= '' and (' ' .. rank) or '') .. '|' .. table.concat(decor, ' ')
            end
          end
          return table.concat(out, '\\n')
        end""")()
        return text.split("\n") if text else []

    def follow(self, level=60, ranks=()):
        """Imports GATED, follows it, and sets the character to a level with ranks: (tree, index, rank) triples."""
        L.run("FA.ImportText('FAT1-warrior-Arms-" + GATED + "'); PLAYER.level = %d" % level)
        for tab, index, rank in ranks:
            L.run("TREE[%d][%d][4] = %d" % (tab, index, rank))
        L.run("FA.Talents.Forget(); FA.Refresh()")

    MID = ((1, 1, 5), (1, 3, 2))   # Deflection 5/5, Tactical Mastery 2/5: seven points of the build's thirteen

    def more(self):
        return L.eval("ForeverArmouryTalentStrip.more.shown"), L.eval("ForeverArmouryTalentStrip.more.count")

    def test_no_strip_without_a_build(self):
        L.run("FA.Refresh()")
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.shown"))
        L.run("FA.ImportText('FAT1-warrior-Arms-" + GATED + " FAT1-warrior-Fury-0101')")
        self.assertIsNone(L.eval("FA.ActiveBuild()"))   # two builds: none followed yet
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.shown"))
        self.assertTrue(L.eval("ForeverArmouryTalentPanel.points[1][2] == PlayerSpellsFrame"))   # the panel is against the window
        L.run("FA.SetActive(FA.BuildsFor('warrior')[1].id); FA.Refresh()")
        self.assertTrue(L.eval("ForeverArmouryTalentStrip.shown"))
        # the strip is its icons' size and 14 wide against the window's right edge, and the panel against the strip's
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.width"), 58)
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.points[1][2] == PlayerSpellsFrame and ForeverArmouryTalentStrip.points[1][3]"), "TOPRIGHT")
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.points[2][2] == PlayerSpellsFrame and ForeverArmouryTalentStrip.points[2][3]"), "BOTTOMRIGHT")
        self.assertTrue(L.eval("ForeverArmouryTalentPanel.points[1][2] == ForeverArmouryTalentStrip"))
        L.run("FA.SetActive(nil); FA.Refresh()")
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.shown"))
        self.assertEqual(L.eval("#ForeverArmouryTalentPanel.points"), 1)   # moved, not added to
        self.assertTrue(L.eval("ForeverArmouryTalentPanel.points[1][2] == PlayerSpellsFrame"))

    def test_strip_at_no_points(self):
        self.follow()
        self.assertEqual(self.strip(), [
            "next Deflection 1/5|[Now] edge",
            "coming Deflection 2/5|@11", "coming Deflection 3/5|@12", "coming Deflection 4/5|@13",
            "coming Deflection 5/5|@14", "coming Tactical Mastery 1/5|@15", "coming Tactical Mastery 2/5|@16",
            "coming Tactical Mastery 3/5|@17", "coming Tactical Mastery 4/5|@18", "coming Tactical Mastery 5/5|@19",
            "coming Sweeping Strikes|@20", "coming Cruelty 1/5|@21", "coming Cruelty 2/5|@22"])
        self.assertEqual(self.more(), (False, 0))   # thirteen points fit the strip: the whole build
        # the icon and name are the game's
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[1].tex.texture"), L.eval("NODE(1, 1) * 10"))
        self.assertTrue(L.eval("ForeverArmouryTalentStrip.icons[1].glow.shown"))
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.icons[2].glow.shown"))

    def test_strip_mid_build(self):
        self.follow(16, self.MID)
        self.assertEqual(self.strip(), [
            "taken Deflection 1/5|v a=0.45", "taken Deflection 2/5|v a=0.45", "taken Deflection 3/5|v a=0.45", "taken Deflection 4/5|v a=0.45",
            "taken Deflection 5/5|v a=0.45", "taken Tactical Mastery 1/5|v a=0.45", "taken Tactical Mastery 2/5|v a=0.45",
            "next Tactical Mastery 3/5|[L17] edge",   # the level isn't here yet: its level, not Now
            "coming Tactical Mastery 4/5|@18", "coming Tactical Mastery 5/5|@19", "coming Sweeping Strikes|@20",
            "coming Cruelty 1/5|@21", "coming Cruelty 2/5|@22"])   # a talent with one rank has no r/m
        self.assertEqual(self.more(), (False, 0))
        # the level comes: Now
        L.run("PLAYER.level = 17; FA.Refresh()")
        self.assertIn("next Tactical Mastery 3/5|[Now] edge", self.strip())

    def test_strip_of_a_finished_build(self):
        self.follow(60, ((1, 1, 5), (1, 3, 5), (1, 5, 1), (2, 2, 2)))
        lines = self.strip()
        self.assertEqual(len(lines), 13)   # the whole build, every point taken
        self.assertEqual(lines[-3:], ["taken Sweeping Strikes|v a=0.45", "taken Cruelty 1/5|v a=0.45", "taken Cruelty 2/5|v a=0.45"])
        self.assertEqual(self.more(), (False, 0))
        self.assertIn("Every point of this build is spent.", self.panel("status"))
        self.assertFalse(any("Now" in line for line in self.strip()))

    def test_strip_of_a_build_off_its_order(self):
        self.follow(60, ((1, 1, 2), (3, 4, 1)))   # Deflection 2, and Last Stand, which the build doesn't have
        lines = self.strip()
        self.assertEqual(lines[:3], ["taken Deflection 1/5|v a=0.45", "taken Deflection 2/5|v a=0.45", "next Deflection 3/5|[L12] edge"])
        self.assertEqual(len(lines), 13)   # two taken, the next, ten coming: the whole build
        self.assertFalse(any("Last Stand" in line for line in lines))
        self.assertIn("1 point isn't in this build", self.panel("status"))

    def test_the_strip_follows_the_character(self):
        self.follow(12)
        self.assertEqual(self.strip()[0], "next Deflection 1/5|[Now] edge")
        L.run("FA.AskApply(); StaticPopupDialogs.FOREVERARMOURY_APPLY.OnAccept(nil, POPUPS[1].data)")
        self.assertEqual(L.eval("FA.Talents.Spent()"), 3)
        L.run("FLUSH(); FA.Refresh()")
        self.assertEqual(self.strip()[:4], ["taken Deflection 1/5|v a=0.45", "taken Deflection 2/5|v a=0.45", "taken Deflection 3/5|v a=0.45",
                                            "next Deflection 4/5|[L13] edge"])
        # a level up and an event: one redraw a frame, with the new level
        L.run("PLAYER.level = 13; EVENT('PLAYER_LEVEL_UP'); FLUSH()")
        self.assertEqual(self.strip()[3], "next Deflection 4/5|[Now] edge")
        # the other spec: the strip follows the one that's active
        L.run("SPEC.groups = 2; OTHER[NODE(1, 1)] = 5; SPEC.active = 2; EVENT('ACTIVE_TALENT_GROUP_CHANGED'); FLUSH()")
        self.assertEqual(self.strip()[2:5], ["taken Deflection 3/5|v a=0.45", "taken Deflection 4/5|v a=0.45", "taken Deflection 5/5|v a=0.45"])
        self.assertEqual(self.strip()[5], "next Tactical Mastery 1/5|[L15] edge")   # level 13: its point is at 15

    def height_for(self, n, size=44):
        """The height of a strip with n slots: 30 for the header, 46 for the footer, and n times the slot pitch (the icon, the label row under it and 4)."""
        return 30 + 46 + n * (size + round(size * 0.3) + 2 + 4)

    def fit(self, n, size=44):
        """Gives the strip the height that holds n icons of a size (with the arrows a scrolling strip has), and draws it."""
        L.run("ForeverArmouryTalentStrip.GetHeight = function() return %d end; FA.Refresh()" % self.height_for(n, size))

    def test_the_strip_counts_are_settings(self):
        self.assertEqual(L.eval("FA.db.strip.past"), 3)
        self.assertEqual(L.eval("FA.db.strip.coming"), 5)
        self.assertEqual(L.eval("FA.db.strip.size"), 44)
        self.follow(16, self.MID)   # thirteen points, seven taken
        self.fit(6)
        names = lambda: [line.split("|")[0] for line in self.strip()]
        # the view starts at the next with the coming points kept in view: five coming want the next at the top of six icons
        self.assertEqual(names()[0], "next Tactical Mastery 3/5")
        L.run("FA.db.strip.past, FA.db.strip.coming = 1, 2; FA.Refresh()")
        self.assertEqual(names(), ["taken Tactical Mastery 2/5", "next Tactical Mastery 3/5", "coming Tactical Mastery 4/5", "coming Tactical Mastery 5/5", "coming Sweeping Strikes", "coming Cruelty 1/5"])
        L.run("FA.db.strip.past, FA.db.strip.coming = 0, 0; FA.Refresh()")
        self.assertEqual(names()[0], "next Tactical Mastery 3/5")
        L.run("FA.db.strip.past, FA.db.strip.coming = 3, 0; FA.Refresh()")
        self.assertEqual(names()[:4], ["taken Deflection 5/5", "taken Tactical Mastery 1/5", "taken Tactical Mastery 2/5", "next Tactical Mastery 3/5"])
        # more than the strip has room for is the most it has, and fewer than none is none
        L.run("FA.db.strip.past, FA.db.strip.coming = 99, -4; FA.Refresh()")
        self.assertEqual((L.eval("FA.StripCount('past')"), L.eval("FA.StripCount('coming')")), (5, 0))
        self.assertEqual(names()[5], "next Tactical Mastery 3/5")   # five taken above it, and the next is the sixth of six
        L.run("FA.db.strip.past, FA.db.strip.coming = 99, 99; FA.Refresh()")
        self.assertEqual((L.eval("FA.StripCount('past')"), L.eval("FA.StripCount('coming')")), (5, 8))
        # a saved value that isn't a number is replaced by the default at load; one that is is kept
        L.run("ForeverArmouryDB = { strip = { past = 'x', coming = 2 } }; FA.Init()")
        self.assertEqual((L.eval("FA.db.strip.past"), L.eval("FA.db.strip.coming"), L.eval("FA.db.strip.size")), (3, 2, 44))
        L.run("ForeverArmouryDB = { strip = 7 }; FA.Init()")
        self.assertEqual((L.eval("FA.db.strip.past"), L.eval("FA.db.strip.coming"), L.eval("FA.db.strip.size")), (3, 5, 44))
        L.run("ForeverArmouryDB = { strip = { size = 'big' } }; FA.Init()")
        self.assertEqual(L.eval("FA.db.strip.size"), 44)
        # the size is held to what the strip can draw
        for saved, shown in ((10, 34), (34, 34), (44.4, 44), (56, 56), (99, 56)):
            L.run("FA.db.strip.size = %s" % saved)
            self.assertEqual(L.eval("FA.StripSize()"), shown)

    def test_the_settings_page_sets_the_counts(self):
        self.follow(16, self.MID)
        self.fit(6)
        L.run("local s = ForeverArmouryStripPast; s.scripts.OnValueChanged(s, 1); s = ForeverArmouryStripComing; s.scripts.OnValueChanged(s, 2)")
        self.assertEqual((L.eval("FA.db.strip.past"), L.eval("FA.db.strip.coming")), (1, 2))
        lines = self.strip()
        self.assertEqual((len(lines), lines[0]), (6, "taken Tactical Mastery 2/5|v a=0.45"))
        self.assertEqual(L.eval("ForeverArmouryStripPast.kind"), "Slider")
        # a count set after the strip was scrolled is where the view starts again
        L.run("local s = ForeverArmouryTalentStrip; s.scripts.OnMouseWheel(s, 1)")
        self.assertEqual(self.strip()[0], "taken Tactical Mastery 1/5|v a=0.45")
        L.run("local s = ForeverArmouryStripPast; s.scripts.OnValueChanged(s, 0)")
        self.assertEqual(self.strip()[0], "next Tactical Mastery 3/5|[L17] edge")

    def test_the_settings_page_sets_the_size(self):
        self.follow(16, self.MID)
        s = "ForeverArmouryStripSize"
        self.assertEqual((L.eval(s + ".kind"), L.eval(s + ".points[1][2]")), ("Slider", 20))
        L.run("local s = %s; s.scripts.OnValueChanged(s, 52)" % s)
        self.assertEqual(L.eval("FA.db.strip.size"), 52)
        self.assertEqual((L.eval("ForeverArmouryTalentStrip.width"), L.eval("ForeverArmouryTalentStrip.icons[1].width")), (66, 52))

    def test_the_sliders_caption_themselves(self):
        self.assertEqual(L.eval("ForeverArmouryStripPastLow.text"), "0")
        self.assertEqual(L.eval("ForeverArmouryStripPastHigh.text"), "5")
        self.assertEqual(L.eval("ForeverArmouryStripPastText.text"), "Taken points above the next at the start")
        self.assertEqual((L.eval("ForeverArmouryStripSizeLow.text"), L.eval("ForeverArmouryStripSizeHigh.text")), ("34", "56"))
        self.assertEqual(L.eval("ForeverArmouryStripSizeText.text"), "Icon size")
        self.assertIsNone(L.eval("rawget(_G, 'ForeverArmouryStripComingLow')"))   # no captions to set: the page still built

    # ---- the strip fills the window's height and scrolls (#1593)
    def big_picks(self):
        """A 51-point build over the site's warrior: all of Arms (47 points, in the order the site lists it) and four of Booming Voice."""
        picks, order = "", []
        for index, (row, col, mx, name) in enumerate(SITE_WARRIOR[0], 1):
            picks += ("0" + "0123456789abcdefghijklmnopqr"[(row - 1) * 4 + col - 1]) * mx
            order += [(1, index)] * mx
        picks += "11" * 4
        order += [(2, 1)] * 4
        return picks, order

    def big(self, spent=0, height=850, size=None):
        """Follows the 51-point build with its first `spent` points taken, in a strip `height` high."""
        L.run("BUTTONS = {}")   # the nodes of the live warrior are not those of the small one
        self.addCleanup(L.run, "BUTTONS = {}")
        live_warrior()
        picks, order = self.big_picks()
        self.assertEqual(len(order), 51)
        L.run("FA.ImportText('FAT1-warrior-Big-%s'); PLAYER.level = 60" % picks)
        for tab, index in order[:spent]:
            L.run("TREE[%d][%d][4] = TREE[%d][%d][4] + 1" % (tab, index, tab, index))
        if size:
            L.run("FA.db.strip.size = %d" % size)
        L.run("ForeverArmouryTalentStrip.GetHeight = function() return %d end; FA.Talents.Forget(); FA.Refresh()" % height)

    def spend_point(self, n):
        """The character takes the build's nth point in the window (not through the strip), and the addon is told."""
        tab, index = self.big_picks()[1][n - 1]
        L.run("TREE[%d][%d][4] = TREE[%d][%d][4] + 1; FA.Talents.Forget()" % (tab, index, tab, index))

    def ns(self):
        """The build's points the strip shows, by their place in the build's order (1 to 51)."""
        return list(L.eval("""function()
          local out = {}
          for _, ic in ipairs(ForeverArmouryTalentStrip.icons) do if ic.entry and ic.shown then out[#out + 1] = ic.entry.n end end
          return out
        end""")().values())

    def wheel(self, delta, times=1):
        L.run("local s = ForeverArmouryTalentStrip; for _ = 1, %d do s.scripts.OnMouseWheel(s, %d) end" % (times, delta))

    def slot_ys(self, name="Talent"):
        """How far below the strip's top each shown icon sits, top to bottom."""
        out = L.eval("""function(name)
          local out = {}
          for _, ic in ipairs(_G['ForeverArmoury' .. name .. 'Strip'].icons) do
            if ic.entry and ic.shown then out[#out + 1] = -ic.points[1][5] end
          end
          return out
        end""")(name)
        return list(out.values())

    def arrow(self, which):
        L.run("local b = ForeverArmouryTalentStrip.%s; b.scripts.OnClick(b)" % which)

    def arrows(self):
        """Whether the up and down arrows show, and whether each is enabled (None for an arrow that is hidden)."""
        return L.eval("""function()
          local s = ForeverArmouryTalentStrip
          local function state(b) return b.shown ~= false and (b.enabled ~= false and 'on' or 'off') or 'hidden' end
          return state(s.up) .. ' ' .. state(s.down)
        end""")()

    def test_the_strip_shows_what_fits_its_height_and_scrolls_to_the_rest(self):
        self.big()
        # 850 high at 44 px: the header and the footer keep their room, and twelve slots of 63 (the icon, its label row and a gap of 4) fit the rest
        self.assertEqual(self.ns(), list(range(1, 13)))
        self.assertEqual(self.more(), (True, 39))
        self.assertEqual(self.arrows(), "off on")   # at the top: nothing above
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[1].width"), 44)
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.width"), 58)
        # the wheel moves one icon a notch, down and up
        self.wheel(-1)
        self.assertEqual(self.ns(), list(range(2, 14)))
        self.assertEqual(self.arrows(), "on on")
        self.wheel(1)
        self.assertEqual(self.ns()[0], 1)
        self.wheel(1, 5)   # past the top stays at the top
        self.assertEqual(self.ns()[0], 1)
        self.wheel(-1, 100)   # and past the end stays at the end: the last twelve
        self.assertEqual(self.ns(), list(range(40, 52)))
        self.assertEqual(self.more(), (False, 0))
        self.assertEqual(self.arrows(), "on off")
        # the arrows move a page less one, and stop at the ends
        self.arrow("up")
        self.assertEqual(self.ns()[0], 29)
        self.arrow("up"); self.arrow("up"); self.arrow("up")
        self.assertEqual(self.ns()[0], 1)
        self.arrow("down")
        self.assertEqual(self.ns()[0], 12)
        # every icon at every offset is placed top to bottom within the strip: the dots under the last when points follow
        self.wheel(1, 100)
        self.assertEqual(self.more()[0], True)
        ys = self.slot_ys()
        self.assertEqual(ys, sorted(ys))   # each lower than the last
        self.assertLess(ys[-1] + 44, 850 - 18 - 8)      # and the last ends above the arrow at the bottom

    # ---- the strip's slots keep their places while it scrolls (#1601)
    SLOT = 63   # a 44 px icon, the label row under it (13 + 2) and the gap of 4
    HEAD = 30   # the strip's top to the first slot: the up arrow's place, kept whether or not the arrows show

    def strip_y(self, part, name="Talent"):
        """How far below the strip's top its divider or dots sit (None when hidden)."""
        return L.eval("""function(part, name)
          local p = _G['ForeverArmoury' .. name .. 'Strip'][part]
          return p.shown ~= false and -p.points[1][5] or nil
        end""")(part, name)

    def test_every_slot_is_at_the_same_y_at_every_offset(self):
        self.big(spent=20)   # the next is point 21
        slots = [self.HEAD + i * self.SLOT for i in range(12)]
        seen = {}
        for where, scroll in (("start", lambda: self.wheel(1, 100)), ("mid", lambda: self.wheel(-1, 17)), ("end", lambda: self.wheel(-1, 100))):
            scroll()
            seen[where] = self.slot_ys()
            self.assertEqual(seen[where], slots, where)
        self.assertEqual(self.ns(), list(range(40, 52)))   # the last page is the end of the build and full
        # the next icon's label row is in every slot's pitch, whether or not the icon has a label: the icon above and below it are a slot away
        self.big(spent=20)
        self.assertEqual(self.ns()[3], 21)
        self.assertTrue(L.eval("ForeverArmouryTalentStrip.icons[4].label.shown"))
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.icons[3].label.shown"))
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.icons[5].label.shown"))
        ys = self.slot_ys()
        self.assertEqual([b - a for a, b in zip(ys, ys[1:])], [self.SLOT] * 11)
        # the first slot is the same with the arrows or without them
        self.big(spent=20)
        self.assertEqual(self.arrows(), "on on")
        self.assertEqual(self.slot_ys()[0], self.HEAD)
        self.fit(51)
        self.assertEqual(self.arrows(), "hidden hidden")
        self.assertEqual(self.slot_ys()[:12], [slots[0] + i * self.SLOT for i in range(12)])

    def test_the_last_page_fills_from_the_top_and_keeps_the_next_in_view(self):
        self.big(spent=49)   # the next is point 50, in the last page: from = 51 - 12 = 39, not 50 - 3
        self.assertEqual(self.ns(), list(range(40, 52)))
        self.assertEqual(self.ns()[self.ns().index(50)], 50)
        self.assertEqual(self.slot_ys()[0], self.HEAD)
        self.assertEqual(len(self.slot_ys()), 12)
        # a plan with fewer points than slots fills from the top and leaves the slots under it empty
        self.big(spent=20, height=self.height_for(60))
        self.assertEqual(self.slot_ys(), [self.HEAD + i * self.SLOT for i in range(51)])

    def test_a_build_that_fits_fills_from_the_top(self):
        self.follow()
        self.fit(16)
        self.assertEqual(self.slot_ys(), [self.HEAD + i * self.SLOT for i in range(13)])
        self.assertEqual(self.arrows(), "hidden hidden")
        self.assertEqual(self.more(), (False, 0))

    def test_the_separator_is_drawn_inside_the_pitch_and_moves_no_icon(self):
        self.big(spent=20)   # three taken, the next, eight coming
        divider = self.strip_y("divider")
        self.assertEqual(divider, self.HEAD + 4 * self.SLOT - 2)   # above the first coming point, in the gap under the next one's label row
        ys = self.slot_ys()
        self.assertTrue(ys[3] + 44 < divider < ys[4])
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.divider.height"), 1)
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.divider.width"), 44)
        # scrolled to points that are all coming, or all taken, there is none and nothing has moved
        self.wheel(-1, 100)
        self.assertIsNone(self.strip_y("divider"))
        self.assertEqual(self.slot_ys(), ys)
        self.big(spent=51)
        self.assertIsNone(self.strip_y("divider"))
        self.assertEqual(self.slot_ys(), ys)
        # it follows a scroll by a slot with the icons
        self.big(spent=20)
        self.wheel(-1)
        self.assertEqual(self.strip_y("divider"), divider - self.SLOT)
        # and a view that starts at the next has none above the first icon
        self.big(spent=20)
        L.run("FA.db.strip.past = 0; FA.Refresh()")
        self.assertEqual(self.strip_y("divider"), self.HEAD + self.SLOT - 2)

    def test_an_unplaced_pick_among_the_coming_ones_is_not_another_boundary(self):
        self.follow_off("0101010001")   # the next, two coming, a pick off the trees, one coming
        self.assertEqual([line.split("|")[0].split(" ")[0] for line in self.strip()], ["next", "coming", "coming", "unplaced", "coming"])
        self.assertEqual(self.strip_y("divider"), self.HEAD + self.SLOT - 2)   # above the first coming only

    def test_the_dots_are_in_a_fixed_footer_slot(self):
        self.big()
        foot = self.HEAD + 12 * self.SLOT
        self.assertEqual(self.strip_y("more"), foot)   # under the last slot
        for n in (1, 5, 17, 38):
            self.wheel(1, 100)
            self.wheel(-1, n)
            self.assertEqual(self.strip_y("more"), foot)
        self.wheel(-1, 100)
        self.assertIsNone(self.strip_y("more"))   # the last page: nothing follows
        self.assertLessEqual(foot + 16, 850 - 30)   # the footer is above the down arrow's place
        # the arrows are where they were: the up arrow's place is under the strip's top whether or not it shows
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.up.points[1][3]"), -8)
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.down.points[1][3]"), 8)

    def test_the_legacy_strips_slots_keep_their_places_too(self):
        self.follow_legacy()
        self.fit_legacy(12)
        slots = [self.HEAD + i * self.SLOT for i in range(12)]
        foot = self.HEAD + 12 * self.SLOT
        for scroll in ("L.run('local s = ForeverArmouryLegacyStrip; for _ = 1, 100 do s.scripts.OnMouseWheel(s, 1) end')",
                       "L.run('local s = ForeverArmouryLegacyStrip; s.scripts.OnMouseWheel(s, -1)')",
                       "L.run('local s = ForeverArmouryLegacyStrip; for _ = 1, 100 do s.scripts.OnMouseWheel(s, -1) end')"):
            eval(scroll)
            self.assertEqual(self.slot_ys("Legacy"), slots)
            ended = self.lstrip()[-1].startswith("coming The Quick and the Dead")
            self.assertEqual(self.strip_y("more", "Legacy"), None if ended else foot)
        # the next icon's "Now" is in its slot's pitch; the line between it and the ranks coming is not extra height
        L.run("local s = ForeverArmouryLegacyStrip; for _ = 1, 100 do s.scripts.OnMouseWheel(s, 1) end")
        self.assertEqual(self.lstrip()[0], "next Working Overtime 1/5|[Now] edge")
        self.assertEqual(self.strip_y("divider", "Legacy"), self.HEAD + self.SLOT - 2)
        self.assertEqual(self.slot_ys("Legacy"), slots)
        L.run("local s = ForeverArmouryLegacyStrip; s.scripts.OnMouseWheel(s, -1)")
        self.assertIsNone(self.strip_y("divider", "Legacy"))
        self.assertEqual(self.slot_ys("Legacy"), slots)

    def test_the_view_starts_at_the_next_with_taken_points_above_it(self):
        self.big(spent=20)   # the next is point 21
        self.assertEqual(self.ns(), list(range(18, 30)))   # three taken above it (the setting's), and the rest of the window below
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[4].entry.kind"), "next")
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[4].entry.n"), 21)
        L.run("FA.db.strip.past = 0; FA.Refresh()")
        self.assertEqual(self.ns()[0], 21)
        L.run("FA.db.strip.past = 5; FA.Refresh()")
        self.assertEqual(self.ns()[0], 16)
        # the end of the build: the last window, not an empty one
        self.big(spent=50)
        self.assertEqual(self.ns(), list(range(40, 52)))
        self.big(spent=51)
        self.assertEqual(self.ns(), list(range(40, 52)))
        self.assertFalse(any("Now" in line for line in self.strip()))

    def test_the_next_icon_stays_in_view_as_points_are_spent(self):
        self.big(spent=20)
        self.spend_point(21)
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); FLUSH()")
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[4].entry.n"), 22)   # one more taken: the view moved with it
        self.assertEqual(self.ns()[0], 19)
        # a click on the next icon takes the point and the view goes on
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); PRINTED = ''; LOG = {}")
        self.click(4)
        self.assertEqual(self.said(), "Spent as Big says: Deep Wounds.")  
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[4].entry.n"), 23)
        self.assertEqual(self.ns()[0], 20)

    def test_a_scroll_by_the_player_stays_until_their_points_change(self):
        self.big(spent=20)
        self.wheel(-1, 10)
        self.assertEqual(self.ns()[0], 28)
        L.run("FA.Refresh()")   # redraws of the window or the panel leave it be
        L.run("PLAYER.level = 60; EVENT('PLAYER_LEVEL_UP'); FLUSH()")
        self.assertEqual(self.ns()[0], 28)
        self.assertEqual(self.arrows(), "on on")
        # a point is spent, by the strip's click, the window or Apply: the view finds the next again
        self.spend_point(21)
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); FLUSH()")
        self.assertEqual(self.ns()[0], 19)
        self.wheel(1, 4)
        self.assertEqual(self.ns()[0], 15)
        self.spend_point(22)
        L.run("FA.Refresh()")
        self.assertEqual(self.ns()[0], 20)   # the points changed without an event (the window's own button): the same
        # the strip's own click also brings the view back
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); PRINTED = ''")
        self.wheel(1, 4)
        self.assertEqual(self.ns()[0], 16)
        self.click(self.ns().index(23) + 1)
        self.assertEqual(self.ns()[0], 21)
        # another build starts at its own next
        self.wheel(-1, 3)
        L.run("FA.ImportText('FAT1-warrior-Other-0101010101'); FA.SetActive(FA.BuildsFor('warrior')[2].id); FA.Refresh()")
        self.assertEqual(self.ns()[0], 1)

    def test_the_arrows_hide_when_the_build_fits(self):
        self.follow(16, self.MID)   # thirteen points
        self.assertEqual(self.arrows(), "hidden hidden")
        self.assertEqual(self.more(), (False, 0))
        self.wheel(-1, 3)   # nothing to scroll
        self.assertEqual(len(self.strip()), 13)
        self.assertEqual(self.strip()[0], "taken Deflection 1/5|v a=0.45")
        # a height too small for it, and they show
        self.fit(6)
        self.assertNotEqual(self.arrows(), "hidden hidden")
        self.assertEqual(len(self.strip()), 6)
        # a height that holds it without them: the whole build, no arrows, no room lost to them
        L.run("ForeverArmouryTalentStrip.GetHeight = function() return %d end; FA.Refresh()" % self.height_for(13))
        self.assertEqual((self.arrows(), len(self.strip())), ("hidden hidden", 13))
        L.run("ForeverArmouryTalentStrip.GetHeight = function() return %d end; FA.Refresh()" % (self.height_for(13) - 1))
        self.assertNotEqual(self.arrows(), "hidden hidden")

    def test_the_height_is_read_from_the_strip_with_a_fallback_and_follows_a_resize(self):
        self.big(height=0)   # the game hasn't laid it out: 850 is the live window's
        self.assertEqual(len(self.strip()), 12)
        self.big(height=self.height_for(9))
        self.assertEqual(len(self.strip()), 9)
        # laid out later: the game says the size changed, and the strip draws again for it
        L.run("local s = ForeverArmouryTalentStrip; s.GetHeight = function() return %d end" % self.height_for(12))
        self.assertEqual(len(self.strip()), 9)
        L.run("local s = ForeverArmouryTalentStrip; s.scripts.OnSizeChanged(s, 58, %d); FLUSH()" % self.height_for(12))
        self.assertEqual(len(self.strip()), 12)
        # the same height again draws nothing more
        L.run("FA.Refresh(); local s = ForeverArmouryTalentStrip; s.scripts.OnSizeChanged(s, 58, %d)" % self.height_for(12))
        self.assertEqual(len(self.strip()), 12)

    def test_the_size_setting_sets_the_icons_and_how_many_fit(self):
        for size, count in ((34, 15), (44, 12), (56, 9)):
            self.big(size=size)
            self.assertEqual(len(self.strip()), count, size)
            self.assertEqual(L.eval("ForeverArmouryTalentStrip.width"), size + 14)
            icon = "ForeverArmouryTalentStrip.icons[%d]"
            self.assertEqual((L.eval(icon % 1 + ".width"), L.eval(icon % count + ".height")), (size, size))
            # the glow, check, badge and the texts scale with it
            k = size / 34
            self.assertEqual(L.eval(icon % 1 + ".check.width"), round(16 * k))
            self.assertEqual(L.eval(icon % 2 + ".levelBg.width"), round(18 * k))
            self.assertEqual(L.eval(icon % 2 + ".levelBg.height"), round(12 * k))
            self.assertEqual(L.eval(icon % 1 + ".glow.points[1][3]"), round(4 * k))
            self.assertEqual(L.eval(icon % 1 + ".glow.points[1][2]"), -round(4 * k))
            px = round(size * 0.3)
            for text in ("rank", "level", "label"):
                self.assertEqual(L.eval(icon % 2 + "." + text + ".font[2]"), px, (size, text))
            self.assertEqual(L.eval(icon % 2 + ".label.font[1]"), "Fonts\\FRIZQT__.TTF")
            # no icon overruns the strip
            self.assertEqual(L.eval("ForeverArmouryTalentPanel.points[1][2] == ForeverArmouryTalentStrip"), True)
        # the size is set again and the same icons are drawn again at it
        self.big(size=34)
        L.run("FA.db.strip.size = 50; FA.Refresh()")
        self.assertEqual((L.eval("ForeverArmouryTalentStrip.icons[1].width"), len(self.strip())), (50, 10))

    def test_hover_and_click_work_on_an_icon_that_has_been_scrolled(self):
        self.big(spent=30)   # the next is point 31
        self.wheel(-1, 2)
        n = self.ns()
        self.assertEqual(n[0], 30)
        # the icons are bound again to the entries they show now
        for i, e in enumerate(n, 1):
            self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[%d].entry.n" % i), e)
        # hover lights the talent in the tree of the point the icon shows now, with its tooltip
        picks, order = self.big_picks()
        tab, index = order[39 - 1]   # point 39 is the tenth icon
        i = 39 - n[0] + 1
        self.hover(i)
        self.assertEqual(self.overlays(tab, index), "hover=true")
        self.assertTrue(L.eval("TIP.owner == ForeverArmouryTalentStrip.icons[%d]" % i))
        self.assertEqual(L.eval("TIP.spell"), L.eval("NODE(%d, %d) * 10" % (tab, index)))
        self.assertIn("Level 48 \u00b7 Rank", list(L.eval("TIP.lines").values())[0])   # the build's first level is 10
        # a scroll while the mouse is on an icon: the icon shows another point, and the tooltip and the light follow it
        self.wheel(1)
        self.assertTrue(L.eval("TIP.owner == ForeverArmouryTalentStrip.icons[%d]" % i))
        self.assertIn("Level 47 \u00b7 Rank", list(L.eval("TIP.lines").values())[0])
        self.hover(i, "OnLeave")
        # the next icon, scrolled to a place it wasn't, takes a click
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); PRINTED = ''; LOG = {}")
        j = 31 - self.ns()[0] + 1
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[%d].entry.kind" % j), "next")
        self.assertTrue(self.highlighted(j))
        self.assertEqual(self.tip(j)[-2:], ["Click to take it", "Shift-click to take all 21"])
        self.click(j)
        self.assertEqual(L.eval("FA.Talents.Spent()"), 31)
        # and an icon that isn't the next one does nothing, scrolled or not
        L.run("LOG = {}; PRINTED = ''")
        self.click(1)
        self.click(1, shift=True)
        self.nothing_happened()

    def test_the_overlays_follow_a_recycled_buttons_level(self):
        self.follow(16, self.MID)
        self.hover(self.icon("coming", "Cruelty", "1/5"))
        level = lambda tab, i, kind: L.eval("function(node, kind) for _, c in ipairs(BUTTONS[node].children) do if (rawget(c.regions[1], 'color') and 'hover' or 'glow') == kind then return c.level end end end")(L.eval("NODE(%d, %d)" % (tab, i)), kind)
        self.assertEqual((level(2, 2, "hover"), level(1, 3, "glow")), (6, 6))   # the hover's and the next talent's glow: the button's level and five
        L.run("for _, b in pairs(BUTTONS) do b.GetFrameLevel = function() return 10 end end; FA.Refresh()")
        self.assertEqual((level(2, 2, "hover"), level(1, 3, "glow")), (15, 15))   # the game gave the buttons new levels
        L.run("for _, b in pairs(BUTTONS) do b.GetFrameLevel = nil end")

    def test_an_icon_the_game_has_not_given_is_a_question_mark(self):
        L.run("DEFS[NODE(1, 1)] = { overrideName = 'Plain' }")   # a definition with a name and neither icon nor spell
        self.follow()
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[1].tex.texture"), "Interface\\Icons\\INV_Misc_QuestionMark")
        self.assertEqual(L.eval("ForeverArmouryTalentStrip.icons[6].tex.texture"), L.eval("NODE(1, 3) * 10"))   # the others have theirs
        L.run("local ic = ForeverArmouryTalentStrip.icons[1]; ic.scripts.OnEnter(ic)")
        self.assertEqual((L.eval("TIP.text"), L.eval("TIP.spell")), ("Plain", None))   # no spell: the name
        L.run("DEFS[NODE(1, 1)] = nil; FA.Talents.Forget(); FA.Refresh(); local ic = ForeverArmouryTalentStrip.icons[1]; ic.scripts.OnEnter(ic)")
        self.assertEqual(L.eval("TIP.text"), "Unknown talent")

    def icon(self, kind, name, rank):
        for i, line in enumerate(self.strip(), 1):
            if line.split("|")[0] == "%s %s %s" % (kind, name, rank):
                return i
        self.fail("no %s %s %s in %s" % (kind, name, rank, self.strip()))

    def hover(self, i, event="OnEnter"):
        L.run("local ic = ForeverArmouryTalentStrip.icons[%d]; ic.scripts.%s(ic)" % (i, event))

    def overlays(self, tab, index):
        """The addon's overlays on a talent's button in the tree: "glow=true hover=false", the next-talent glow and the hover's."""
        return L.eval("""function(node)
          local b = BUTTONS[node]; local out = {}
          for _, c in ipairs(b and b.children or {}) do out[#out + 1] = (rawget(c.regions[1], 'color') and 'hover=' or 'glow=') .. tostring(c.shown) end
          table.sort(out)
          return table.concat(out, ' ')
        end""")(L.eval("NODE(%d, %d)" % (tab, index)))

    def test_hover_lights_the_talent_and_leaves_the_next_ones_glow(self):
        self.follow(16, self.MID)
        self.assertEqual(self.overlays(1, 3), "glow=true")        # Tactical Mastery is next
        self.assertEqual(self.overlays(2, 2), "")                  # Cruelty has nothing
        self.hover(self.icon("coming", "Cruelty", "1/5"))
        self.assertEqual(self.overlays(2, 2), "hover=true")
        self.assertEqual(self.overlays(1, 3), "glow=true")        # the next stays lit
        # the overlay is a blue of the addon's own, not the glow's
        self.assertEqual(L.eval("BUTTONS[NODE(2, 2)].children[1].regions[1].color[3]"), 1)
        self.hover(self.icon("coming", "Cruelty", "1/5"), "OnLeave")
        self.assertEqual(self.overlays(2, 2), "hover=false")
        self.assertEqual(self.overlays(1, 3), "glow=true")
        # the next one's own icon lights its button over the glow, and leaving leaves the glow
        self.hover(self.icon("next", "Tactical Mastery", "3/5"))
        self.assertEqual(self.overlays(1, 3), "glow=true hover=true")
        self.hover(self.icon("next", "Tactical Mastery", "3/5"), "OnLeave")
        self.assertEqual(self.overlays(1, 3), "glow=true hover=false")
        # one overlay at a time
        self.hover(self.icon("taken", "Deflection", "5/5"))
        self.hover(self.icon("coming", "Cruelty", "2/5"))
        self.assertEqual((self.overlays(1, 1), self.overlays(2, 2)), ("glow=false hover=false", "hover=true"))   # Deflection had the glow once, in an earlier test

    def test_hover_writes_nothing_on_the_games_button(self):
        self.follow(16, self.MID)
        self.hover(self.icon("coming", "Cruelty", "1/5"))
        self.hover(self.icon("next", "Tactical Mastery", "3/5"))
        # the button has only what the mock gave it, and our overlay is a child frame of ours
        keys = L.eval("function() local out = {} for k in pairs(BUTTONS[NODE(2, 2)]) do out[#out + 1] = k end table.sort(out) return table.concat(out, ',') end")()
        self.assertEqual(keys, "children,points,regions")
        self.assertTrue(L.eval("BUTTONS[NODE(2, 2)].children[1].parent == BUTTONS[NODE(2, 2)]"))

    def test_hover_shows_the_talents_tooltip(self):
        self.follow(16, self.MID)
        i = self.icon("coming", "Cruelty", "1/5")
        self.hover(i)
        self.assertTrue(L.eval("TIP.owner == ForeverArmouryTalentStrip.icons[%d]" % i))
        self.assertEqual(L.eval("TIP.spell"), L.eval("NODE(2, 2) * 10"))   # the trait definition's spell
        self.assertEqual(list(L.eval("TIP.lines").values()), ["Level 21 · Rank 1 of 5"])
        self.assertTrue(L.eval("TIP.shown"))
        self.hover(i, "OnLeave")
        self.assertFalse(L.eval("TIP.shown"))
        # a taken rank says so
        self.hover(self.icon("taken", "Tactical Mastery", "2/5"))
        self.assertEqual(list(L.eval("TIP.lines").values()), ["Level 16 · Rank 2 of 5", "Taken"])
        self.assertEqual(L.eval("TIP.spell"), L.eval("NODE(1, 3) * 10"))

    def test_hover_survives_a_redraw_and_ends_with_the_strip(self):
        self.follow(16, self.MID)
        self.hover(self.icon("coming", "Cruelty", "1/5"))
        L.run("FA.Refresh()")   # the game redraws its window while the mouse is on the icon
        self.assertEqual(self.overlays(2, 2), "hover=true")
        self.assertTrue(L.eval("TIP.shown"))
        L.run("FA.SetActive(nil); FA.Refresh()")   # the build is let go with the mouse still there
        self.assertEqual(self.overlays(2, 2), "hover=false")
        self.assertFalse(L.eval("TIP.shown"))
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.shown"))
        self.follow(16, self.MID)
        L.run("FA.SetActive(FA.BuildsFor('warrior')[1].id); FA.Refresh()")
        self.hover(self.icon("coming", "Cruelty", "1/5"))
        L.run("FA.SetPart('plan', false)")
        self.assertEqual(self.overlays(2, 2), "hover=false")
        L.run("FA.SetPart('plan', true)")

    # ---- a click on the strip's next icon takes its point (#1564)
    def ready(self, level, ranks=()):
        """follow, with chat and the log emptied of the import."""
        self.follow(level, ranks)
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); PRINTED = ''; LOG = {}")   # and an earlier test's commit is over

    def said(self):
        return L.eval("PRINTED").replace("|cffffd100Forever Armoury:|r ", "").strip()

    def click(self, i, shift=False):
        L.run("SHIFT = %s; local ic = ForeverArmouryTalentStrip.icons[%d]; ic.scripts.OnClick(ic, 'LeftButton'); SHIFT = false" % ("true" if shift else "false", i))

    def highlighted(self, i):
        """Whether the icon's highlight would show under the mouse (its alpha is 1)."""
        return L.eval("ForeverArmouryTalentStrip.icons[%d].highlight.alpha" % i) == 1

    def trace(self):
        return list(L.eval("LOG").values())

    def tip(self, i):
        self.hover(i)
        return list(L.eval("TIP.lines").values())

    def nothing_happened(self):
        self.assertEqual(self.trace(), [])
        self.assertEqual(L.eval("#POPUPS"), 0)
        self.assertEqual(self.said(), "")

    def test_a_click_takes_the_next_point_and_commits_it(self):
        self.ready(12)   # three points to spend, all Deflection
        i = self.icon("next", "Deflection", "1/5")
        self.assertTrue(self.highlighted(i))
        self.assertEqual(self.tip(i)[-2:], ["Click to take it", "Shift-click to take all 3"])
        self.click(i)
        self.assertEqual(self.trace(), ["buy Deflection", "commit"])   # one rank, not the three Apply would
        self.assertEqual(L.eval("FA.Talents.Spent()"), 1)
        self.assertEqual(L.eval("TREE[1][1][4]"), 1)
        self.assertEqual(L.eval("#POPUPS"), 0)   # no confirm for one point
        self.assertEqual(self.said(), "Spent as Arms says: Deflection.")
        # the strip has moved on, through the refresh
        self.assertEqual(self.strip()[:2], ["taken Deflection 1/5|v a=0.45", "next Deflection 2/5|[Now] edge"])
        self.assertTrue(self.highlighted(self.icon("next", "Deflection", "2/5")))

    def test_the_tooltip_offers_only_a_click_for_a_last_point(self):
        self.ready(10)   # one point to spend
        self.assertEqual(self.tip(self.icon("next", "Deflection", "1/5"))[-1], "Click to take it")

    def test_only_the_next_icon_takes_a_click(self):
        self.ready(18, self.MID)   # two points to spend; Tactical Mastery 3/5 is next
        for kind, name, rank in (("taken", "Deflection", "5/5"), ("coming", "Tactical Mastery", "4/5")):
            i = self.icon(kind, name, rank)
            self.assertEqual(self.tip(i)[-1], {"taken": "Taken", "coming": "Level 18 \u00b7 Rank 4 of 5"}[kind])
            self.assertFalse(self.highlighted(i))
            self.click(i)
            self.click(i, shift=True)
        self.nothing_happened()
        self.assertTrue(self.highlighted(self.icon("next", "Tactical Mastery", "3/5")))

    def test_a_click_without_a_point_does_nothing_and_the_tooltip_says_why(self):
        self.ready(9)   # no point until level 10
        i = self.icon("next", "Deflection", "1/5")
        self.assertFalse(self.highlighted(i))
        self.assertEqual(self.tip(i)[-1], "Your next point comes at level 10.")
        self.click(i)
        self.click(i, shift=True)
        self.nothing_happened()

    def test_a_click_in_combat_does_nothing(self):
        self.ready(12)
        L.run("COMBAT = true; FA.Refresh()")
        i = self.icon("next", "Deflection", "1/5")
        self.assertFalse(self.highlighted(i))
        self.assertEqual(self.tip(i)[-1], "You can't change talents in combat.")
        self.click(i)
        self.click(i, shift=True)
        self.nothing_happened()
        L.run("COMBAT = false; FA.Refresh()")   # the fight ends: the icon works again
        self.assertTrue(self.highlighted(i))
        self.click(i)
        self.assertEqual(L.eval("FA.Talents.Spent()"), 1)

    def test_a_click_leaves_the_windows_own_changes_alone(self):
        self.ready(12)
        L.run("STAGED[NODE(2, 2)] = 1; FA.Talents.Forget(); FA.Refresh()")   # a point bought in the window, not applied
        i = self.icon("next", "Deflection", "1/5")
        self.assertFalse(self.highlighted(i))
        self.assertEqual(self.tip(i)[-1], L.eval("FA.Talents.STAGED"))
        self.click(i)
        self.click(i, shift=True)
        self.assertEqual(self.trace(), [])
        self.assertEqual((L.eval("#POPUPS"), self.said()), (0, ""))
        self.assertTrue(L.eval("STAGED[NODE(2, 2)] == 1"))   # still there

    def test_a_click_on_a_build_off_its_order_does_nothing(self):
        self.ready(60, ((1, 1, 2), (3, 4, 1)))   # Last Stand, which the build doesn't have
        i = self.icon("next", "Deflection", "3/5")
        self.assertFalse(self.highlighted(i))
        self.assertEqual(self.tip(i)[-1], "You have 1 point this build doesn't, so Apply can't follow it.")
        self.click(i)
        self.click(i, shift=True)
        self.assertEqual(self.trace(), [])
        self.assertEqual((L.eval("#POPUPS"), self.said()), (0, ""))
        self.assertEqual(L.eval("FA.Talents.Spent()"), 3)

    def test_shift_click_asks_to_spend_every_point_due(self):
        self.ready(12)
        self.click(self.icon("next", "Deflection", "1/5"), shift=True)
        self.assertEqual(L.eval("#POPUPS"), 1)
        self.assertEqual(L.eval("POPUPS[1].which"), "FOREVERARMOURY_APPLY")
        self.assertIn("Spend 3 points as Arms says?", L.eval("POPUPS[1].text"))
        self.assertIn("Deflection x3", L.eval("POPUPS[1].text"))
        self.assertEqual(self.trace(), [])   # nothing until the confirm
        L.run("StaticPopupDialogs.FOREVERARMOURY_APPLY.OnAccept(nil, POPUPS[1].data)")
        self.assertEqual(L.eval("FA.Talents.Spent()"), 3)
        self.assertEqual(self.trace(), ["buy Deflection", "buy Deflection", "buy Deflection", "commit"])
        self.assertEqual(self.said(), "Spent as Arms says: Deflection x3.")

    def test_a_point_the_game_refuses_is_rolled_back_and_said(self):
        L.run("FA.ImportText('FAT1-warrior-Arms-0b'); PLAYER.level = 12; FA.Talents.Forget(); FA.Refresh(); PRINTED = ''")   # Sweeping Strikes first: gated behind five points in Arms
        i = 1   # the first icon: nothing is taken
        self.click(i)
        self.assertEqual(self.trace(), ["refused Sweeping Strikes", "rollback"])
        self.assertEqual(self.said(), "The game wouldn't take point 1 (Sweeping Strikes). Nothing was spent.")
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)
        self.assertFalse(L.eval("next(STAGED) ~= nil"))

    def test_a_failed_commit_is_rolled_back_and_said(self):
        self.ready(12)
        L.run("FAIL_COMMIT = true")
        self.click(self.icon("next", "Deflection", "1/5"))
        self.assertEqual(self.trace(), ["buy Deflection", "commit", "rollback"])
        self.assertEqual(self.said(), "The game wouldn't apply the talents. Nothing was spent.")
        self.assertEqual(L.eval("FA.Talents.Spent()"), 0)

    def test_a_click_while_the_commit_casts_is_ignored(self):
        self.ready(12)
        L.run("FAIL_COMMIT = 'late'")   # the cast starts and has not answered
        i = self.icon("next", "Deflection", "1/5")
        self.click(i)
        self.assertEqual(self.trace(), ["buy Deflection", "commit"])
        i = self.icon("next", "Deflection", "2/5")   # the staged rank counts as taken
        self.assertTrue(L.eval("FA.Talents.Applying()"))
        self.assertFalse(self.highlighted(i))
        self.assertEqual(self.tip(i)[-1], "That point is being applied.")
        L.run("PRINTED = ''")
        self.click(i)
        self.click(i, shift=True)
        self.assertEqual(self.trace(), ["buy Deflection", "commit"])   # no second purchase, no confirm
        self.assertEqual((L.eval("#POPUPS"), self.said()), (0, ""))
        # the game fails the cast: rolled back, and the icon is a button again
        L.run("EVENT('CONFIG_COMMIT_FAILED', 7); FLUSH()")
        self.assertEqual(self.trace()[-1], "rollback")
        self.assertFalse(L.eval("FA.Talents.Applying()"))
        i = self.icon("next", "Deflection", "1/5")   # the rank is no longer staged
        self.assertTrue(self.highlighted(i))
        L.run("FAIL_COMMIT = false")
        self.click(i)
        self.assertEqual(L.eval("FA.Talents.Spent()"), 1)

    def test_a_commit_that_went_through_frees_the_icon(self):
        self.ready(12)
        self.click(self.icon("next", "Deflection", "1/5"))
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 7); FLUSH()")
        self.assertFalse(L.eval("FA.Talents.Applying()"))
        self.click(self.icon("next", "Deflection", "2/5"))
        self.assertEqual(L.eval("FA.Talents.Spent()"), 2)

    # ---- the panel's build list as a section
    def header(self):
        return L.eval("function() local h = ForeverArmouryTalentPanel.header; return h.text.text, h.sign.texture end")()

    def listed(self):
        return L.eval("function() local n = 0 for _, r in ipairs(ForeverArmouryTalentPanel.rows) do if r.shown then n = n + 1 end end return n end")()

    def height(self):
        return L.eval("ForeverArmouryTalentPanel.height")

    PLUS, MINUS = "Interface\\Buttons\\UI-PlusButton-Up", "Interface\\Buttons\\UI-MinusButton-Up"

    def test_the_build_list_is_open_until_a_build_is_followed(self):
        L.run("FA.Refresh()")
        self.assertEqual(self.header(), ("Builds (0)", self.MINUS))
        L.run("FA.ImportText('FAT1-warrior-Arms-" + GATED + " FAT1-warrior-Fury-0101 FAT1-warrior-Prot-0a')")
        self.assertEqual(self.header(), ("Builds (3)", self.MINUS))   # a new user sees the list
        self.assertEqual(self.listed(), 3)
        self.assertEqual(self.height(), 152 + 3 * 21 + 50)
        # picking one closes it, to the followed build's name
        L.run("local r = ForeverArmouryTalentPanel.rows[2]; r.scripts.OnClick(r)")
        self.assertEqual(L.eval("FA.ActiveBuild().name"), "Fury")
        self.assertEqual(self.header(), ("Fury", self.PLUS))
        self.assertEqual(self.listed(), 0)
        self.assertEqual(self.height(), 202)
        self.assertFalse(L.eval("ForeverArmouryTalentPanel.up.shown"))
        self.assertIn("Next:", self.panel("status"))   # the status and Apply stay
        self.assertEqual(self.panel("apply")[0], "Apply 2 points")

    def test_the_header_opens_and_closes_the_list_for_the_character(self):
        L.run("FA.ImportText('FAT1-warrior-Arms-" + GATED + " FAT1-warrior-Fury-0101')")
        L.run("FA.SetActive(FA.BuildsFor('warrior')[1].id); FA.Refresh()")
        self.assertEqual((self.header(), self.listed()), (("Arms", self.PLUS), 0))
        self.assertIsNone(L.eval("FA.char.buildsOpen"))   # nobody has chosen: the default is derived
        press = lambda: L.run("local h = ForeverArmouryTalentPanel.header; h.scripts.OnClick(h)")
        press()
        self.assertEqual((self.header(), self.listed(), self.height()), (("Builds (2)", self.MINUS), 2, 152 + 2 * 21 + 50))
        self.assertTrue(L.eval("FA.char.buildsOpen"))
        # open on purpose, it stays open when another build is picked
        L.run("local r = ForeverArmouryTalentPanel.rows[2]; r.scripts.OnClick(r)")
        self.assertEqual((self.header()[0], self.listed()), ("Builds (2)", 2))
        press()
        self.assertEqual((self.header(), self.listed()), (("Fury", self.PLUS), 0))
        self.assertEqual(L.eval("FA.char.buildsOpen"), False)
        # closed on purpose, it stays closed with no build followed: the header says how many there are
        L.run("FA.SetActive(nil); FA.Refresh()")
        self.assertEqual((self.header(), self.listed()), (("Builds (2)", self.PLUS), 0))
        # another character has its own
        L.run("ForeverArmouryCharDB = {}; FA.char = ForeverArmouryCharDB; FA.Refresh()")
        self.assertEqual((self.header(), self.listed()), (("Builds (2)", self.MINUS), 2))

    def test_the_collapsed_header_names_the_build_as_typed(self):
        L.run("FA.ImportText('FAT1-warrior-A%7CcffFF0000Red%7Cr-" + GATED + " FAT1-warrior--0a')")   # one named with a colour escape, one not at all
        L.run("FA.SetActive(FA.BuildsFor('warrior')[1].id); FA.Refresh()")
        self.assertEqual(self.header()[0], "A||cffFF0000Red||r")
        L.run("FA.SetActive(FA.BuildsFor('warrior')[2].id); FA.Refresh()")
        self.assertEqual(self.header()[0], "Unnamed")

    def test_a_long_list_collapses_with_its_arrows(self):
        L.run("FA.ImportText('" + " ".join("FAT1-warrior-B%d-01%02x" % (n, n) for n in range(1, 26)) + "')")
        self.assertEqual((self.header()[0], self.listed(), self.height()), ("Builds (25)", 10, 152 + 210 + 22 + 50))
        self.assertTrue(L.eval("ForeverArmouryTalentPanel.down.shown"))
        L.run("local r = ForeverArmouryTalentPanel.rows[3]; r.scripts.OnClick(r)")
        self.assertEqual((self.header()[0], self.listed(), self.height()), ("B3", 0, 202))
        self.assertFalse(L.eval("ForeverArmouryTalentPanel.down.shown"))
        self.assertFalse(L.eval("ForeverArmouryTalentPanel.more.shown"))
        L.run("local h = ForeverArmouryTalentPanel.header; h.scripts.OnClick(h)")
        self.assertEqual((self.listed(), L.eval("ForeverArmouryTalentPanel.down.shown")), (10, True))

    def test_import_errors_and_export(self):
        ok, err = L.eval("function(t) return FA.ImportText(t) end")("nonsense")
        self.assertFalse(ok)
        self.assertIn("isn't a build code", err)
        L.run("FA.ImportText('FAT1-warrior-Arms-0101.mage-Frost-0a'); FA.OpenImport(FA.ExportCode())")
        self.assertEqual(L.eval("ForeverArmouryImportText.text"), "FAT3-0-warrior-Arms-0101-0")

    def test_the_part_switch_hides_the_panel(self):
        L.run("FA.SetPart('plan', false)")
        self.assertFalse(L.eval("ForeverArmouryTalentPanel.shown"))
        L.run("FA.SetPart('plan', true)")
        self.assertTrue(L.eval("ForeverArmouryTalentPanel.shown"))

    def test_slash_commands_run(self):
        for cmd in ["", "help", "list", "export", "import", "apply", "plan off", "plan on", "gear", "gear off", "gear", "gear on", "options", "debug"]:
            L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")(cmd)
        self.assertIn("Leveling gear off.", L.eval("PRINTED"))
        self.assertIn("The leveling gear part is off.", L.eval("PRINTED"))
        self.assertEqual(L.eval("TOGGLED"), 1)   # the second /fa gear found the part off

    # ---- the button on each window (forever-armoury#1604)
    BUTTONS_OF = {"plan": ("ForeverArmouryPlanButton", "ForeverArmouryTalentPanel", "PlayerSpellsFrame"),
                  "gear": ("ForeverArmouryGearButton", "ForeverArmouryGearPanel", "CharacterFrame"),
                  "legacy": ("ForeverArmouryLegacyButton", "ForeverArmouryLegacyPanel", "LegacySystemFrame")}

    def press(self, key):
        L.run("local b = %s; b.scripts.OnClick(b)" % self.BUTTONS_OF[key][0])

    def out(self, key):
        """Whether the part's panel and its button's lit wash are shown."""
        return L.eval("%s.shown" % self.BUTTONS_OF[key][1]), L.eval("%s.lit.shown" % self.BUTTONS_OF[key][0])

    def test_each_hooked_window_has_a_small_square_button(self):
        for key, (button, _, window) in self.BUTTONS_OF.items():
            self.assertTrue(L.eval("%s.parent == %s" % (button, window)), key)
            self.assertEqual((L.eval("%s.width" % button), L.eval("%s.height" % button), L.eval("%s.label.text" % button)), (20, 20, "FA"), key)
            self.assertEqual(L.eval("#%s.points" % button), 1, key)
        # left of the window's own close button, from its field or from its global, else at the window's top right
        self.assertEqual(L.eval("PlayerSpellsFrame.CloseButton == ForeverArmouryPlanButton.points[1][2] and ForeverArmouryPlanButton.points[1][3]"), "LEFT")
        self.assertEqual(L.eval("ForeverArmouryPlanButton.points[1][1]"), "RIGHT")
        self.assertEqual(L.eval("CharacterFrameCloseButton == ForeverArmouryGearButton.points[1][2] and ForeverArmouryGearButton.points[1][3]"), "LEFT")
        self.assertEqual(L.eval("ForeverArmouryGearButton.points[1][1]"), "RIGHT")
        self.assertEqual(L.eval("ForeverArmouryLegacyButton.points[1][1]"), "TOPRIGHT")
        self.assertEqual(L.eval("ForeverArmouryLegacyButton.points[1][2] == LegacySystemFrame"), True)
        # drawn at the close button's frame level, the window's plus a margin without one
        self.assertEqual(L.eval("ForeverArmouryPlanButton.level"), 1)
        self.assertEqual(L.eval("ForeverArmouryLegacyButton.level"), 11)

    def test_a_button_is_made_once_per_window(self):
        before = L.eval("ForeverArmouryGearButton")
        L.run("FA.WindowButton('gear', CharacterFrame)")
        self.assertTrue(L.eval("function(b) return ForeverArmouryGearButton == b end")(before))

    def test_a_click_puts_the_panel_away_and_brings_it_back(self):
        for key in self.BUTTONS_OF:
            self.assertEqual(L.eval("FA.PanelShown('%s')" % key), True, key)   # shown unless put away
            self.assertEqual(self.out(key), (True, True), key)
            self.press(key)
            self.assertEqual(L.eval("FA.db.shown.%s" % key), False, key)
            self.assertEqual(self.out(key), (False, False), key)
            self.press(key)
            self.assertEqual(L.eval("FA.db.shown.%s" % key), True, key)
            self.assertEqual(self.out(key), (True, True), key)

    def test_each_part_has_its_own_flag(self):
        self.press("gear")
        self.assertEqual([L.eval("FA.PanelShown('%s')" % k) for k in ("plan", "gear", "legacy")], [True, False, True])
        self.assertEqual([self.out(k)[0] for k in ("plan", "gear", "legacy")], [True, False, True])

    def test_a_panel_put_away_stays_away_on_a_refresh_and_a_window_that_shows_again(self):
        for key in self.BUTTONS_OF:
            self.press(key)
        L.run("FA.Refresh(); FA.RefreshGear(); FA.RefreshLegacy(); FA.RefreshSoon(); FLUSH()")
        for key in self.BUTTONS_OF:
            self.assertEqual(self.out(key), (False, False), key)
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.shown"))
        self.assertFalse(L.eval("ForeverArmouryLegacyStrip.shown"))
        L.run("for _, fn in ipairs(HOOKS) do pcall(fn) end")   # the windows' OnShow and OnHide hooks
        for key in self.BUTTONS_OF:
            self.assertEqual(self.out(key), (False, False), key)
        # and the buttons stay, whatever the panels do
        self.assertTrue(L.eval("ForeverArmouryPlanButton.shown ~= false and ForeverArmouryGearButton.shown ~= false and ForeverArmouryLegacyButton.shown ~= false"))

    def test_the_panel_comes_back_with_its_strip(self):
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("")   # no build: no strip to show; only the panel is checked
        self.press("plan")
        self.press("plan")
        self.assertEqual(self.out("plan"), (True, True))
        L.run("FA.ImportText('FAL1-71427-Gatherers-" + SAMPLE_RANKS + "'); FA.Legacy.SetActive(FA.Legacy.Plans()[1].id); LEGACY_ON = true; LSET({}); FA.RefreshLegacy()")
        self.press("legacy")
        self.assertFalse(L.eval("ForeverArmouryLegacyStrip.shown"))
        self.press("legacy")
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.shown"))

    def test_a_click_with_the_part_off_turns_it_on_and_shows_the_panel(self):
        for key in self.BUTTONS_OF:
            L.run("FA.SetPart('%s', false)" % key)
            self.assertEqual(self.out(key), (False, False), key)
            self.assertTrue(L.eval("ForeverArmouryPlanButton.shown ~= false and ForeverArmouryGearButton.shown ~= false and ForeverArmouryLegacyButton.shown ~= false"))
            self.press(key)
            self.assertTrue(L.eval("FA.PartOn('%s')" % key), key)
            self.assertEqual(self.out(key), (True, True), key)
        # a part off and its panel put away: one click brings the panel
        L.run("FA.SetPanelShown('gear', false); FA.db.parts.gear = false; FA.RefreshAll()")
        self.press("gear")
        self.assertEqual((L.eval("FA.PartOn('gear')"), self.out("gear")), (True, (True, True)))

    def test_the_part_switches_still_work_and_bring_a_panel_back(self):
        self.press("plan")
        L.run("FA.SetPart('plan', false)")
        self.assertEqual(self.out("plan"), (False, False))
        L.run("FA.SetPart('plan', true)")
        self.assertEqual(self.out("plan"), (True, True))
        self.press("legacy")
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("legacy on")
        self.assertEqual(self.out("legacy"), (True, True))

    def test_the_tooltip_names_the_addon_and_what_a_click_does(self):
        names = {"plan": "the level plan", "gear": "the leveling gear", "legacy": "the Legacy plan"}
        L.run("GameTooltip.IsOwned = function(_, f) return TIP.owner == f end")   # an earlier test leaves it false
        for key, (button, _, _) in self.BUTTONS_OF.items():
            L.run("local b = %s; b.scripts.OnEnter(b)" % button)
            self.assertEqual(L.eval("TIP.owner == %s" % button), True)
            self.assertEqual(L.eval("TIP.text"), "Forever Armoury \u2014 hide " + names[key], key)
            L.run("local b = %s; b.scripts.OnClick(b)" % button)   # the tooltip is up: it says what the next click does
            self.assertEqual(L.eval("TIP.text"), "Forever Armoury \u2014 show " + names[key], key)
            L.run("FA.SetPart('%s', false)" % key)
            L.run("local b = %s; b.scripts.OnEnter(b)" % button)
            self.assertEqual(L.eval("TIP.text"), "Forever Armoury \u2014 show " + names[key], key)   # the part off: a click turns it on
            L.run("local b = %s; b.scripts.OnLeave(b)" % button)
            self.assertFalse(L.eval("TIP.shown"))

    def test_slash_gear_and_legacy_bring_a_panel_back(self):
        say = L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")
        # the window open, the panel put away: the command brings it back and leaves the window
        self.press("gear")
        L.run("TOGGLED = 0")
        say("gear")
        self.assertEqual((L.eval("TOGGLED"), self.out("gear")), (0, (True, True)))
        say("gear")   # out: the command is the window's toggle, as it was
        self.assertEqual(L.eval("TOGGLED"), 1)
        self.press("legacy")
        L.run("LTOGGLED = 0; LegacySystemFrame:Show()")
        say("legacy")
        self.assertEqual((L.eval("LTOGGLED"), self.out("legacy")), (0, (True, True)))
        # the window shut, the panel put away: the command opens the window and the panel comes with it
        self.press("legacy")
        L.run("LegacySystemFrame:Hide()")
        say("legacy")
        self.assertEqual((L.eval("LTOGGLED"), L.eval("LegacySystemFrame.shown"), L.eval("FA.PanelShown('legacy')")), (1, True, True))
        L.run("FA.SetPanelShown('plan', false); TOGGLED_TALENTS = 0; PlayerSpellsUtil = { ToggleClassTalentFrame = function() TOGGLED_TALENTS = TOGGLED_TALENTS + 1 end }")
        say("")
        self.assertEqual((L.eval("TOGGLED_TALENTS"), self.out("plan")), (0, (True, True)))
        # the talent window shut: the addon never opens it (that would block the spell book's spells); it says where the builds are
        frame = "PlayerSpellsFrame" if L.eval("FA.Talents.Frame() == PlayerSpellsFrame") else "FA.Talents.Frame()"
        L.run("WAS_SHOWN = FA.Talents.Frame():IsShown(); FA.Talents.Frame():Hide(); PRINTED = ''; FA.SetPanelShown('plan', false)")
        say("")
        self.assertEqual((L.eval("TOGGLED_TALENTS"), L.eval("FA.PanelShown('plan')")), (0, True))
        self.assertIn("Open your talents", L.eval("PRINTED"))
        L.run("if WAS_SHOWN then FA.Talents.Frame():Show() end; PlayerSpellsUtil = nil")
        # in a fight the other two commands leave the game's windows alone
        L.run("COMBAT = true; TOGGLED = 0; LTOGGLED = 0; PRINTED = ''; WAS_C, WAS_L = CharacterFrame:IsShown(), LegacySystemFrame:IsShown(); CharacterFrame:Hide(); LegacySystemFrame:Hide()")
        say("gear"); say("legacy")
        self.assertEqual((L.eval("TOGGLED"), L.eval("LTOGGLED"), L.eval("PRINTED").count("Not in combat")), (0, 0, 2))
        L.run("COMBAT = false; if WAS_C then CharacterFrame:Show() end; if WAS_L then LegacySystemFrame:Show() end; FA.RefreshGear()")

    def test_the_flag_is_saved_and_filled_in_for_an_older_save(self):
        self.press("plan")
        self.assertEqual(L.eval("ForeverArmouryDB.shown.plan"), False)
        L.run("FA.Init()")   # a reload: the saved variables are read again
        self.assertEqual([L.eval("FA.PanelShown('%s')" % k) for k in ("plan", "gear", "legacy")], [False, True, True])
        L.run("ForeverArmouryDB.shown = nil; FA.Init()")   # saved by a version without the flag
        self.assertEqual([L.eval("FA.PanelShown('%s')" % k) for k in ("plan", "gear", "legacy")], [True, True, True])
        L.run("ForeverArmouryDB.shown = 'x'; FA.Init()")
        self.assertEqual(L.eval("FA.db.shown.legacy"), True)

    def test_a_button_for_something_that_is_not_a_part_is_refused(self):
        L.run("MADE = FA.WindowButton('nowhere', CharacterFrame)")
        self.assertIsNone(L.eval("MADE"))   # not a part

    def test_the_button_stands_clear_of_a_maximise_button(self):
        other = self.hooked_with("PlayerSpellsFrame.MaximizeMinimizeButton = CreateFrame('Frame', 'Maxi'); PlayerSpellsFrame.MaximizeMinimizeButton.shown = true")
        self.assertTrue(other.eval("ForeverArmouryPlanButton.points[1][2] == PlayerSpellsFrame.MaximizeMinimizeButton"))
        other.run("PlayerSpellsFrame.MaximizeMinimizeButton.shown = false; for _, fn in ipairs(HOOKS) do pcall(fn) end")
        self.assertTrue(other.eval("ForeverArmouryPlanButton.points[1][2] == PlayerSpellsFrame.CloseButton"))
        self.assertEqual(other.eval("#ForeverArmouryPlanButton.points"), 1)

    def hooked_with(self, before):
        """The three windows hooked in a runtime of their own, `before` (Lua) having run first; the window hooks it installs are run as the game would."""
        other = Lua()
        other.run("RESET('traits')")
        other.run(UI_STUB)
        for name in ("Strip.lua", "TalentUI.lua", "GearUI.lua", "LegacyUI.lua"):
            other.run("""
              local f = assert(io.open(ROOT .. '/%s', 'rb')); local src = f:read('*a'); f:close()
              assert((loadstring or load)(src, '@%s'))('ForeverArmoury', FA)
            """ % (name, name))
        other.run(before)
        other.run("FA.HookTalentFrame(); FA.HookCharacterFrame(); FA.HookLegacyFrame(); for _, fn in ipairs(HOOKS) do pcall(fn) end")
        return other

    def check_panels_without_buttons(self, other):
        self.assertTrue(other.eval("ForeverArmouryTalentPanel.shown and ForeverArmouryGearPanel.shown and ForeverArmouryLegacyPanel.shown"))
        other.run("CharacterFrame.shown = false; for _, fn in ipairs(HOOKS) do pcall(fn) end")   # the window's OnHide hooks are installed too
        self.assertFalse(other.eval("ForeverArmouryGearPanel.shown"))

    def test_a_window_whose_name_cant_be_read_still_gets_its_panel_and_a_button(self):
        other = self.hooked_with("for _, w in ipairs({ PlayerSpellsFrame, CharacterFrame, LegacySystemFrame }) do w.GetName = function() error('no name') end end")
        self.check_panels_without_buttons(other)
        self.assertTrue(other.eval("ForeverArmouryGearButton ~= nil and ForeverArmouryGearButton.points[1][1] == 'TOPRIGHT'"))   # no name, no global: the corner

    def test_a_window_whose_frame_level_cant_be_read_still_gets_its_panel_and_a_button(self):
        other = self.hooked_with("for _, w in ipairs({ PlayerSpellsFrame, CharacterFrame, LegacySystemFrame }) do w.GetFrameLevel = function() error('no level') end end; "
                                 "PlayerSpellsFrame.CloseButton.GetFrameLevel = function() error('no level') end; CharacterFrameCloseButton.GetFrameLevel = function() error('no level') end")
        self.check_panels_without_buttons(other)
        self.assertTrue(other.eval("ForeverArmouryPlanButton ~= nil and ForeverArmouryLegacyButton ~= nil"))

    def test_a_button_the_client_cant_make_leaves_the_panels_alone(self):
        other = self.hooked_with("local make = CreateFrame; CreateFrame = function(kind, name, ...) if kind == 'Button' and name and name:find('Window') == nil and name:find('Button$') then error('no button') end return make(kind, name, ...) end")
        self.assertTrue(other.eval("ForeverArmouryPlanButton == nil and ForeverArmouryGearButton == nil and ForeverArmouryLegacyButton == nil"))
        self.check_panels_without_buttons(other)

    # ---- the gear panel
    def gear(self):
        return L.eval("function() local p = ForeverArmouryGearPanel; local rows = {} for i, r in ipairs(p.rows) do if r.shown then rows[i] = (r.slot.text or '') .. ' ' .. (r.item.text or '') .. ' ' .. (r.state.text or '') .. ' | ' .. (r.from.text or '') end end "
                      "return p.shown, p.status.text, p.spec.text, rows end")()

    def test_gear_panel_without_a_route(self):
        L.run("FA.RouteData = { routes = {} }; FA.RefreshGear()")   # nothing shipped for the class, nothing pasted
        shown, status, spec, rows = self.gear()
        self.assertTrue(shown)
        self.assertIn("No gear route for this class yet", status)
        self.assertEqual(spec, "Pick a spec")
        self.assertEqual(len(rows), 0)

    def test_gear_panel_on_a_fresh_install_shows_the_shipped_route(self):
        L.run("PLAYER.level = 14; FA.Gear.SetSpec(0); FA.RefreshGear()")   # nothing pasted
        shown, status, spec, rows = self.gear()
        self.assertTrue(shown)
        self.assertEqual(spec, "Spec: Arms")
        self.assertIn("Arms, Alliance, level 14:", status)
        self.assertIn("Route shipped with the addon.", status)
        self.assertNotIn("from the site", status)
        self.assertGreater(len(rows), 0)
        first = rows[min(rows.keys())]
        self.assertIn("Back |cff808080item 271097|r |cffff8080get|r | dungeon 3065: NPC 3493", first)   # the site's Arms route starts with its cloak
        # a pasted route for the same class, spec and side takes its place, and the panel says where it's from
        L.run("FA.ImportText('" + ROUTE_CODE + "')")
        shown, status, spec, rows = self.gear()
        self.assertIn("Route from the site.", status)
        self.assertNotIn("shipped", status)
        self.assertEqual(len(rows), 6)
        # the other spec is still the shipped one
        L.run("FA.Gear.SetSpec(1); FA.RefreshGear()")
        self.assertIn("Fury, Alliance", self.gear()[1])
        self.assertIn("Route shipped with the addon.", self.gear()[1])

    def test_one_paste_imports_a_build_and_a_route(self):
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAT1-warrior-Arms-" + GATED + "\n" + ROUTE_CODE)
        self.assertTrue(ok)
        self.assertEqual(said, "1 Warrior build imported. Following Arms. 1 Warrior gear route imported.")   # the build followed first, so the route has its spec
        L.run("PLAYER.level = 14; ITEMS = { [271097] = { 'Spiritwraith Drape', 'INVTYPE_CLOAK' }, [279895] = { 'Ironforge Greathammer', 'INVTYPE_2HWEAPON' } }; "
              "EQUIPPED = { [15] = 271097 }; FA.RefreshGear()")
        shown, status, spec, rows = self.gear()
        self.assertEqual(spec, "Build: Arms")
        self.assertIn("Arms, Alliance, level 14: 1 of 5 pieces of your level had.", status)
        self.assertIn("To get now, then what's coming:", status)
        rows = [rows[i] for i in sorted(rows.keys())]
        self.assertEqual(len(rows), 5)   # four to get, one coming
        self.assertEqual(rows[0], "Hands |cff808080item 270231|r |cffff8080get|r | dungeon 3065: NPC 3495")   # not loaded yet: its id
        self.assertIn("Main hand |cffffffff|Hitem:279895::::::::60:::::|h[Ironforge Greathammer]|h|r |cffff8080get|r | Quest: #96393", rows)
        self.assertEqual(rows[4], "Neck |cff808080item 273088|r at 17 | dungeon 43: NPC 585")
        # with everything of its level had, and at 60 with the whole route
        L.run("EQUIPPED = { [15] = 271097, [10] = 270231, [7] = 270260, [8] = 270229, [16] = 279895 }; FA.RefreshGear()")
        self.assertIn("Nothing to get at this level. Coming next:", self.gear()[1])
        L.run("PLAYER.level = 60; BAGS = { [0] = { 273088 } }; FA.RefreshGear()")
        self.assertIn("Every piece of the route is yours.", self.gear()[1])
        self.assertEqual(len(self.gear()[3]), 0)

    def test_the_spec_button_cycles_and_the_part_switch_hides_the_panel(self):
        L.run("FA.ImportText('" + ROUTE_CODE + "')")
        self.assertIn("Follow a build, or pick the route's spec", L.eval("PRINTED"))
        self.assertEqual(self.gear()[2], "Pick a spec")
        press = L.eval("function() FA.CycleGearSpec(); return ForeverArmouryGearPanel.spec.text, ForeverArmouryGearPanel.status.text end")
        self.assertEqual(press()[0], "Spec: Arms")
        self.assertIn("Arms, Alliance, level 60", self.gear()[1])
        self.assertEqual(press()[0], "Spec: Fury")
        self.assertIn("Fury, Alliance, level 60", self.gear()[1])   # the shipped route; the pasted one is Arms's only
        L.run("FA.RouteData = { routes = {} }; FA.RefreshGear()")
        self.assertIn("No Fury route for Alliance here yet", self.gear()[1])
        L.run("FA.RouteData = SHIPPED; FA.RefreshGear()")
        self.assertEqual(press()[0], "Spec: Protection")
        self.assertEqual(press()[0], "Pick a spec")
        L.run("FA.SetPart('gear', false)")
        self.assertFalse(L.eval("ForeverArmouryGearPanel.shown"))
        L.run("FA.SetPart('gear', true)")
        self.assertTrue(L.eval("ForeverArmouryGearPanel.shown"))
        L.run("CharacterFrame.IsShown = function() return false end; FA.RefreshGear()")
        self.assertFalse(L.eval("ForeverArmouryGearPanel.shown"))
        L.run("CharacterFrame.IsShown = nil; FA.RefreshGear()")
        self.assertTrue(L.eval("ForeverArmouryGearPanel.shown"))

    # ---- the panel's height and its scrolling list (forever-armoury#1606)
    def tall(self, window_height, pieces=12):
        """The character window `window_height` tall (nil: it gives none) and a route of `pieces` pieces, 3 to get and the rest
        coming; the panel redrawn. Put back when the test ends."""
        L.run("SAVED_PLAN = SAVED_PLAN or FA.Gear.Plan; FA.Gear.SetSpec(0); PLAYER.level = 14; "
              "FA.Gear.Plan = function(route) local get, coming = {}, {} "
              "for i = 1, %d do (i <= 3 and get or coming)[#(i <= 3 and get or coming) + 1] = route.pieces[i] end "
              "return { get = get, coming = coming, worn = %d, had = 0 } end" % (pieces, pieces))
        L.run("CharacterFrame.GetHeight = function() return %s end; FA.RefreshGear()" % (window_height if window_height else "nil"))

        def put_back():
            L.run("FA.Gear.Plan = SAVED_PLAN or FA.Gear.Plan; SAVED_PLAN = nil; CharacterFrame.GetHeight = nil; FA.ScrollGear(-100); FA.RefreshGear()")
        self.addCleanup(put_back)

    def shown_rows(self):
        """The shown rows of the gear panel, top to bottom, as (item id, mark)."""
        return [tuple(r.values()) for r in L.eval(
            "function() local out = {} for i, r in ipairs(ForeverArmouryGearPanel.rows) do "
            "if r.shown then out[#out + 1] = { r.piece.id, r.mark.text } end end return out end")(
        ).values()]

    ROW = 32
    TOP = 122
    MORE = "\u22ee"

    def test_the_gear_panel_ends_where_the_character_window_does(self):
        points = L.eval("function() local out = {} for i, p in ipairs(ForeverArmouryGearPanel.points) do "
                        "out[i] = p[1] .. ' ' .. p[3] .. ' ' .. p[4] .. ' ' .. p[5] end return out end")()
        self.assertEqual(list(points.values()), ["TOPLEFT TOPRIGHT -2 -12", "BOTTOMLEFT BOTTOMRIGHT -2 0"])
        self.assertTrue(L.eval("ForeverArmouryGearPanel.points[2][2] == CharacterFrame"))
        # no height from the window: today's fixed size, 12 rows
        self.tall(None)
        self.assertEqual(L.eval("ForeverArmouryGearPanel.height"), self.TOP + 12 * self.ROW + 20)
        self.assertEqual(len(self.shown_rows()), 12)
        # a height: the panel's is the window's less the 12 the panel hangs under its top
        L.run("CharacterFrame.GetHeight = function() return 442 end; FA.RefreshGear()")
        self.assertEqual(L.eval("ForeverArmouryGearPanel.height"), 430)
        # a window that throws or answers with something else keeps the fixed size
        L.run("CharacterFrame.GetHeight = function() error('no height') end; FA.RefreshGear()")
        self.assertEqual(L.eval("ForeverArmouryGearPanel.height"), self.TOP + 12 * self.ROW + 20)

    def test_the_rows_that_fit_follow_the_panels_height(self):
        self.tall(None)
        for window, rows in [(442, 9), (self.TOP + 12 + 20 + 32 * 5 - 1, 4), (self.TOP + 12 + 20 + 32 * 5, 5), (100, 1), (12, 12)]:
            L.run("CharacterFrame.GetHeight = function() return %d end; FA.RefreshGear()" % window)
            self.assertEqual(len(self.shown_rows()), rows, window)
        # the game resizes the panel: OnSizeChanged fits the rows to its new height, up and down, and never to none
        L.run("CharacterFrame.GetHeight = nil; FA.RefreshGear()")
        resize = L.eval("function(h) local p = ForeverArmouryGearPanel; p.scripts.OnSizeChanged(p, 300, h) end")
        for height, rows in [(self.TOP + 20 + 32 * 10, 10), (self.TOP + 20 + 32 * 3, 3), (0, 1), (self.TOP + 20 + 32 * 12, 12)]:
            resize(height)
            self.assertEqual(len(self.shown_rows()), rows, height)
        L.run("local p = ForeverArmouryGearPanel; p.scripts.OnSizeChanged(p, 300, nil)")   # a client that gives none
        self.assertEqual(len(self.shown_rows()), 12)
        # a row hidden by a smaller panel comes back with its piece
        resize(self.TOP + 20 + 32 * 2)
        resize(self.TOP + 20 + 32 * 4)
        self.assertEqual(len(self.shown_rows()), 4)

    def test_a_route_longer_than_the_rows_scrolls_by_the_wheel_with_markers(self):
        self.tall(self.TOP + 20 + 12 + 32 * 10)   # ten rows
        ids = L.eval("function() local r = FA.Gear.Route(); local out = {} for i = 1, 12 do out[i] = r.pieces[i].id end return out end")()
        ids = list(ids.values())
        rows = self.shown_rows()
        self.assertEqual([r[0] for r in rows], ids[:10])
        self.assertEqual([r[1] for r in rows], [""] * 9 + [self.MORE + " 2 more"])   # the pieces to get stay first, 2 below
        wheel = L.eval("function(d) local p = ForeverArmouryGearPanel; p.scripts.OnMouseWheel(p, d) end")
        wheel(-1)   # down by one row
        rows = self.shown_rows()
        self.assertEqual([r[0] for r in rows], ids[1:11])
        self.assertEqual([r[1] for r in rows], [self.MORE] + [""] * 8 + [self.MORE + " 1 more"])
        wheel(-1)
        rows = self.shown_rows()
        self.assertEqual([r[0] for r in rows], ids[2:12])   # the last two are there
        self.assertEqual([r[1] for r in rows], [self.MORE] + [""] * 9)
        wheel(-1)   # kept in range
        self.assertEqual([r[0] for r in self.shown_rows()], ids[2:12])
        wheel(1)    # and back
        self.assertEqual([r[0] for r in self.shown_rows()], ids[1:11])
        wheel(1); wheel(1)
        rows = self.shown_rows()
        self.assertEqual([r[0] for r in rows], ids[:10])
        self.assertEqual(rows[0][1], "")   # nothing above: no marker
        # a panel that grows takes the offset back in range
        wheel(-1); wheel(-1)
        L.run("local p = ForeverArmouryGearPanel; p.scripts.OnSizeChanged(p, 300, %d)" % (self.TOP + 20 + 32 * 12))
        rows = self.shown_rows()
        self.assertEqual([r[0] for r in rows], ids)
        self.assertEqual([r[1] for r in rows], [""] * 12)

    def test_a_route_that_fits_shows_no_markers_and_the_wheel_does_nothing(self):
        self.tall(None, pieces=7)
        rows = self.shown_rows()
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[1] for r in rows], [""] * 7)
        L.run("ForeverArmouryGearPanel.scripts.OnMouseWheel(ForeverArmouryGearPanel, -1)")
        self.assertEqual(self.shown_rows(), rows)
        # exactly as many as rows fit: still no marker
        self.tall(self.TOP + 20 + 12 + 32 * 7, pieces=7)
        self.assertEqual([r[1] for r in self.shown_rows()], [""] * 7)

    def test_a_route_that_shrinks_while_scrolled_keeps_the_rows_and_the_offset_in_range(self):
        window = self.TOP + 20 + 12 + 32 * 5   # five rows
        self.tall(window)
        L.run("ForeverArmouryGearPanel.scripts.OnMouseWheel(ForeverArmouryGearPanel, -1)")
        for _ in range(10):
            L.run("FA.ScrollGear(1)")
        self.assertEqual([r[1] for r in self.shown_rows()], [self.MORE] + [""] * 4)   # the end of 12
        self.tall(window, pieces=7)
        rows = self.shown_rows()
        ids = list(L.eval("function() local r = FA.Gear.Route(); local out = {} for i = 1, 7 do out[i] = r.pieces[i].id end return out end")().values())
        self.assertEqual([r[0] for r in rows], ids[2:7])   # offset 2
        self.assertEqual([r[1] for r in rows], [self.MORE] + [""] * 4)
        self.tall(window, pieces=1)
        rows = self.shown_rows()
        self.assertEqual([r[0] for r in rows], ids[:1])
        self.assertEqual([r[1] for r in rows], [""])
        # a panel whose own height is known is fitted to that, not to the window's
        L.run("ForeverArmouryGearPanel.GetHeight = function() return %d end" % (self.TOP + 20 + 32 * 2))
        self.addCleanup(L.run, "ForeverArmouryGearPanel.GetHeight = nil")
        self.tall(window, pieces=7)
        self.assertEqual(len(self.shown_rows()), 2)

    def test_one_row_that_has_pieces_above_and_below_says_how_many_below(self):
        self.tall(100)
        L.run("ForeverArmouryGearPanel.scripts.OnMouseWheel(ForeverArmouryGearPanel, -1)")
        self.assertEqual([r[1] for r in self.shown_rows()], [self.MORE + " 10 more"])

    # ---- hovering a piece (forever-armoury#1592)
    def piece_row(self, text):
        """The gear panel's row whose item text has `text`."""
        return L.eval("function(text) for _, r in ipairs(ForeverArmouryGearPanel.rows) do if r.shown and r.piece and r.item.text:find(text, 1, true) then return r end end end")(text)

    def gear_hover(self, row, event="OnEnter"):
        L.eval("function(r, e) r.scripts[e](r) end")(row, event)

    def route_at(self, level=14):
        L.run("FA.ImportText('" + ROUTE_CODE + "'); FA.Gear.SetSpec(0); PLAYER.level = %d; "
              "ITEMS = { [279895] = { 'Ironforge Greathammer', 'INVTYPE_2HWEAPON' } }; FA.RefreshGear()" % level)

    def test_hovering_a_piece_shows_the_items_tooltip_with_where_it_comes_from(self):
        self.route_at()
        row = self.piece_row("Ironforge Greathammer")
        self.gear_hover(row)
        tip = L.eval("function() return TIP.shown, TIP.item, TIP.link, TIP.owner == ForeverArmouryGearPanel.rows[2] or TIP.owner ~= nil, table.concat(TIP.lines, '|') end")()
        self.assertEqual(tip[:3], (True, 279895, None))
        self.assertEqual(tip[4], " |Quest: #96393|On the route at level 14.")
        # to the right of the panel, not over it
        point = L.eval("function() local p = GameTooltip.points[#GameTooltip.points]; return p[1], p[2] == ForeverArmouryGearPanel, p[3] end")
        self.assertEqual(point(), ("TOPLEFT", True, "TOPRIGHT"))
        # a boss: the dungeon and the boss as the row has them
        self.gear_hover(self.piece_row("item 270231"))
        self.assertEqual(L.eval("TIP.item"), 270231)
        self.assertEqual(L.eval("TIP.lines[2]"), "dungeon 3065: NPC 3495")
        # the level is the route's
        self.assertEqual(L.eval("TIP.lines[3]"), "On the route at level 13.")
        # the tooltip stays on the right whatever the screen: the panel's and the screen's positions don't move it
        L.run("ForeverArmouryGearPanel.GetRight = function() return 1200 end; UIParent.GetRight = function() return 1500 end")
        self.gear_hover(row)
        self.assertEqual(point(), ("TOPLEFT", True, "TOPRIGHT"))
        L.run("ForeverArmouryGearPanel.GetRight = nil; UIParent.GetRight = nil")
        # leaving hides it
        self.gear_hover(row, "OnLeave")
        self.assertFalse(L.eval("TIP.shown"))

    # ---- the game's comparison with what's worn, when it would cover the panel (forever-armoury#1592)
    def compare_points(self, tip):
        """Where the tip hangs, one anchor as "POINT frame RELATIVEPOINT x y" (the offsets when it has them); "" when it has none."""
        return L.eval("""function(tip) local out = {}
          for _, p in ipairs(_G[tip].points) do
            out[#out + 1] = p[1] .. " " .. (p[2] and p[2].name or "?") .. " " .. p[3] .. (p[5] and (" " .. p[4] .. " " .. p[5]) or "")
          end
          return table.concat(out, ";") end""")(tip)

    GAMES = "TOP GameTooltip TOP;RIGHT GameTooltip LEFT"   # where the game puts a comparison when it goes left of the tooltip

    def compare(self, first_left, second_left=None, panel_right="1200", tooltip="GameTooltip"):
        """The game builds the comparison (COMPARE): the first comparison tooltip's left edge is the Lua expression
        `first_left`, the second's `second_left` (shown only when given), the panel's right edge `panel_right`."""
        L.run("ForeverArmouryGearPanel.GetRight = function() return %s end; ShoppingTooltip1.GetLeft = function() return %s end; "
              "ShoppingTooltip2.GetLeft = function() return %s end; COMPARE(true, %s, %s)"
              % (panel_right, first_left, second_left or "nil", "true" if second_left else "false", tooltip))

    ROW1 = "TOPLEFT GameTooltip TOPRIGHT 4 0"          # the first comparison, right of the item tooltip
    ROW2 = "TOPLEFT ShoppingTooltip1 TOPRIGHT 4 0"     # the second, right of the first
    HUNG = "TOPLEFT ForeverArmouryGearPanel TOPRIGHT 0 0"   # where the item tooltip hangs

    def widths(self, tooltip=300, first=200, second=200, screen=1920):
        """The tooltips' widths and the screen's right edge; the panel's right edge is 1200 (compare())."""
        L.run("GameTooltip.GetWidth = function() return %s end; ShoppingTooltip1.GetWidth = function() return %s end; "
              "ShoppingTooltip2.GetWidth = function() return %s end; UIParent.GetRight = function() return %s end"
              % (tooltip, first, second, screen))
        self.addCleanup(L.run, "GameTooltip.GetWidth = nil; ShoppingTooltip1.GetWidth = nil; ShoppingTooltip2.GetWidth = nil; UIParent.GetRight = nil")

    def tooltip_point(self):
        return self.compare_points("GameTooltip")

    def test_a_comparison_over_the_panel_goes_in_a_row_right_of_the_tooltip(self):
        self.route_at()
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        self.widths()
        self.compare("900")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.ROW1)
        # a second piece goes right of the first
        self.compare("900", "600")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.ROW1)
        self.assertEqual(self.compare_points("ShoppingTooltip2"), self.ROW2)
        # a rebuild (the game placed it again, the tooltips already shown) is laid in the row again
        self.compare("900", "600")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.ROW1)
        self.assertEqual(self.compare_points("ShoppingTooltip2"), self.ROW2)

    def test_a_row_that_fits_the_screen_leaves_the_tooltip_where_it_hangs(self):
        self.route_at()
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        self.assertEqual(self.tooltip_point(), self.HUNG)
        # 1200 + 300 + 4 + 200 + 4 + 200 = 1908, under 1920; and one that ends exactly on the edge
        self.widths()
        self.compare("900", "600")
        self.assertEqual(self.tooltip_point(), self.HUNG)
        self.widths(screen=1908)
        self.compare("900", "600")
        self.assertEqual(self.tooltip_point(), self.HUNG)

    def test_a_row_too_wide_moves_the_tooltip_left_by_the_overflow(self):
        self.route_at()
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        self.widths(screen=1708)   # the row of two is 1908: 200 too wide
        self.compare("900", "600")
        self.assertEqual(self.tooltip_point(), "TOPLEFT ForeverArmouryGearPanel TOPRIGHT -200 0")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.ROW1)   # they follow the tooltip
        self.assertEqual(self.compare_points("ShoppingTooltip2"), self.ROW2)
        # asked again (the same game call, then our Show) it stays 200, not 400
        self.compare("900", "600")
        self.assertEqual(self.tooltip_point(), "TOPLEFT ForeverArmouryGearPanel TOPRIGHT -200 0")
        # one comparison: the row is 1704, which fits 1708, so the tooltip is back where it hangs
        self.compare("900")
        self.assertEqual(self.tooltip_point(), self.HUNG)
        self.widths(screen=1600)   # and 104 too wide
        self.compare("900")
        self.assertEqual(self.tooltip_point(), "TOPLEFT ForeverArmouryGearPanel TOPRIGHT -104 0")
        self.widths(screen=1708)
        # the screen's width when the parent frame has no right edge
        L.run("UIParent.GetRight = nil; GetScreenWidth = function() return 1708 end")
        self.addCleanup(L.run, "GetScreenWidth = nil")
        self.compare("900", "600")
        self.assertEqual(self.tooltip_point(), "TOPLEFT ForeverArmouryGearPanel TOPRIGHT -200 0")

    def test_a_repeated_hook_call_leaves_the_tooltips_anchor_set_once(self):
        self.route_at()
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        self.widths(screen=1708)
        L.run("SETS = 0; local set = GameTooltip.SetPoint; GameTooltip.SetPoint = function(...) SETS = SETS + 1; return set(...) end")
        self.addCleanup(L.run, "GameTooltip.SetPoint = nil")
        self.compare("900", "600")
        self.assertEqual(L.eval("SETS"), 1)
        # the same call again (the game's manager, then our Show): same offset, nothing set
        self.compare("900", "600")
        self.compare("900", "600")
        self.assertEqual(L.eval("SETS"), 1)
        self.assertEqual(self.tooltip_point(), "TOPLEFT ForeverArmouryGearPanel TOPRIGHT -200 0")

    def test_the_tooltips_offset_is_worked_out_on_every_hover(self):
        self.route_at()
        row = self.piece_row("Ironforge Greathammer")
        self.gear_hover(row)
        self.widths(screen=1708)
        self.compare("900", "600")
        self.assertEqual(self.tooltip_point(), "TOPLEFT ForeverArmouryGearPanel TOPRIGHT -200 0")
        # leaving the piece and coming to one with nothing to compare (the game hides the comparison): back where it hangs
        self.gear_hover(row, "OnLeave")
        L.run("ShoppingTooltip1:Hide(); ShoppingTooltip2:Hide()")
        self.gear_hover(self.piece_row("item 270231"))
        self.assertEqual(self.tooltip_point(), self.HUNG)
        # and the same hover again, narrower this time, with the game's comparison already shown: the row fits, so it is not moved
        self.gear_hover(row)
        self.widths(first=100, second=96, screen=1708)   # 1200 + 300 + 4 + 100 + 4 + 96 = 1704
        self.compare("900", "600")
        self.assertEqual(self.tooltip_point(), self.HUNG)

    def test_a_client_that_gives_no_widths_or_edge_keeps_the_tooltip_where_it_hangs(self):
        self.route_at()
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        for what in ("GameTooltip.GetWidth = function() error('secret') end",
                     "ShoppingTooltip2.GetWidth = function() error('secret') end",
                     "ShoppingTooltip1.GetWidth = function() return nil end",
                     "UIParent.GetRight = function() error('secret') end",
                     "UIParent.GetRight = function() return nil end"):
            self.widths(screen=1708)
            L.run(what)
            self.compare("900", "600")
            self.assertEqual(self.tooltip_point(), self.HUNG, what)
            self.assertEqual(self.compare_points("ShoppingTooltip1"), self.ROW1, what)   # the row itself is still laid
            self.assertEqual(self.compare_points("ShoppingTooltip2"), self.ROW2, what)
        # the panel without a right edge gives no overflow either (and then no comparison is over it)
        self.widths(screen=1708)
        self.compare("900", "600", panel_right="error('secret')")
        self.assertEqual(self.tooltip_point(), self.HUNG)

    def test_only_the_second_over_the_panel_goes_beside_the_tooltip_when_the_first_is_hidden(self):
        self.route_at()
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        L.run("ShoppingTooltip2.GetLeft = function() return 600 end; ShoppingTooltip1.GetLeft = function() return 900 end; "
              "ForeverArmouryGearPanel.GetRight = function() return 1200 end; COMPARE(false, true)")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.GAMES)   # hidden: not touched
        self.assertEqual(self.compare_points("ShoppingTooltip2"), self.ROW1)

    def test_a_comparison_right_of_the_panel_is_left_alone(self):
        self.route_at()
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        L.run("SIDE = 'right'")
        self.compare("1200", "1700")   # the panel's edge: not over it
        right = "TOP GameTooltip TOP;LEFT GameTooltip RIGHT"
        self.assertEqual(self.compare_points("ShoppingTooltip1"), right)
        self.assertEqual(self.compare_points("ShoppingTooltip2"), right)

    def test_a_client_that_wont_give_the_positions_keeps_the_games_placement(self):
        self.route_at()
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        for left in ("error('secret')", "nil", "'secret'"):
            self.compare(left)
            self.assertEqual(self.compare_points("ShoppingTooltip1"), self.GAMES, left)
        self.compare("900", panel_right="error('secret')")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.GAMES)

    def test_a_comparison_for_another_tooltip_is_left_alone(self):
        self.route_at()
        row = self.piece_row("Ironforge Greathammer")
        # after leaving the row: a bag item's comparison
        self.gear_hover(row)
        self.gear_hover(row, "OnLeave")
        self.compare("900")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.GAMES)
        # the tooltip taken over by another owner while the row's flag is up
        self.gear_hover(row)
        L.run("GameTooltip:SetOwner(UIParent, 'ANCHOR_RIGHT')")
        self.compare("900")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.GAMES)
        # a comparison the game builds for a tooltip that isn't GameTooltip
        self.gear_hover(row)
        L.run("OTHER = { name = 'OtherTooltip' }")
        self.compare("900", tooltip="OTHER")
        self.assertEqual(self.compare_points("ShoppingTooltip1"), "TOP OtherTooltip TOP;RIGHT OtherTooltip LEFT")

    def test_a_comparison_the_game_places_while_the_item_is_drawn_is_caught_after_show(self):
        self.route_at()
        # the game draws the comparison inside SetItemByID, when the tooltip has no position yet; the position is there at Show()
        L.run("SAVED_DRAW, SAVED_SHOW = GameTooltip.SetItemByID, GameTooltip.Show")
        self.addCleanup(L.run, "GameTooltip.SetItemByID, GameTooltip.Show = SAVED_DRAW, SAVED_SHOW")
        L.run("""GameTooltip.SetItemByID = function(_, id)
                   TIP.item = id
                   ForeverArmouryGearPanel.GetRight = function() return 1200 end
                   ShoppingTooltip1.GetLeft = function() return nil end
                   COMPARE(true, false)
                 end
                 GameTooltip.Show = function() TIP.shown = true; ShoppingTooltip1.GetLeft = function() return 900 end end""")
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        self.assertEqual(self.compare_points("ShoppingTooltip1"), self.ROW1)

    def test_the_comparison_is_hooked_once_on_the_games_manager(self):
        self.route_at()
        hooks = L.eval("#HOOKS")
        L.run("FA.HookCharacterFrame()")
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        self.assertEqual(L.eval("#HOOKS"), hooks)

    def test_the_hover_names_the_source_in_full_as_the_game_has_it(self):
        self.route_at()
        L.run("FA.Gear.NAMES = { dungeon = function() return 'Deadmines' end, npc = function() return 'Edwin VanCleef' end, quest = function() return 'The Defias Brotherhood' end }")
        self.gear_hover(self.piece_row("item 273088"))
        self.assertEqual(L.eval("TIP.lines[2]"), "Deadmines: Edwin VanCleef")
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        self.assertEqual(L.eval("TIP.lines[2]"), "Quest: The Defias Brotherhood")   # not the cached text of the row

    def test_the_hover_works_while_the_game_has_no_item_by_id_call(self):
        self.route_at()
        L.run("SAVED = GameTooltip.SetItemByID; GameTooltip.SetItemByID = false")
        self.gear_hover(self.piece_row("Ironforge Greathammer"))
        self.assertEqual(L.eval("TIP.link"), "|cffffffff|Hitem:279895::::::::60:::::|h[Ironforge Greathammer]|h|r")   # the link the game gave
        self.gear_hover(self.piece_row("item 270231"), "OnLeave")
        self.gear_hover(self.piece_row("item 270231"))
        self.assertEqual(L.eval("TIP.link"), "item:270231")   # an item the game hasn't loaded
        # and a call that fails leaves the name and id
        L.run("GameTooltip.SetHyperlink = function() error('no such item') end")
        self.gear_hover(self.piece_row("item 270231"))
        self.assertEqual(L.eval("TIP.text"), "|cff808080item 270231|r")
        self.assertTrue(L.eval("TIP.shown"))
        L.run("GameTooltip.SetItemByID = SAVED; GameTooltip.SetHyperlink = function(_, link) TIP.link = link end")

    def test_a_row_takes_the_mouse_and_a_hidden_row_takes_its_tooltip_with_it(self):
        self.route_at()
        rows = L.eval("ForeverArmouryGearPanel.rows")
        self.assertTrue(all(L.eval("function(r) return r.kind == 'Button' and r.mouse == true end")(r) for r in rows.values()))
        row = self.piece_row("Ironforge Greathammer")
        self.gear_hover(row)
        L.run("GameTooltip.IsOwned = function(_, f) return TIP.owner == f end")
        L.eval("function(r) r.scripts.OnHide(r) end")(row)
        self.assertFalse(L.eval("TIP.shown"))
        L.run("GameTooltip.IsOwned = false")

    def test_a_redraw_leaves_the_row_under_the_mouse_shown(self):
        self.route_at()
        row = self.piece_row("Ironforge Greathammer")
        L.run("HIDES = 0; for _, r in ipairs(ForeverArmouryGearPanel.rows) do local h = r.Hide; r.Hide = function(self) HIDES = HIDES + 1; return h(self) end end")
        L.run("FA.RefreshGear()")   # as GET_ITEM_INFO_RECEIVED does
        self.assertEqual(L.eval("HIDES"), 12 - 6)   # only the rows past the route's six pieces
        L.run("for _, r in ipairs(ForeverArmouryGearPanel.rows) do r.Hide = nil end")

    def test_shift_click_links_the_item_in_chat(self):
        self.route_at()
        L.run("INSERTED, MODIFIED = {}, true; IsModifiedClick = function(which) return MODIFIED and (which == nil or which == 'CHATLINK') end; "
              "ChatEdit_InsertLink = function(link) INSERTED[#INSERTED + 1] = link; return true end")
        click = lambda text: L.eval("function(r) r.scripts.OnClick(r, 'LeftButton') end")(self.piece_row(text))
        click("Ironforge Greathammer")
        self.assertEqual(list(L.eval("INSERTED").values()), ["|cffffffff|Hitem:279895::::::::60:::::|h[Ironforge Greathammer]|h|r"])
        click("item 270231")   # not loaded, so no link to give
        self.assertEqual(len(L.eval("INSERTED")), 1)
        # the game's own handler takes the click when it has one (it links, or tries the item on)
        L.run("HANDLED = {}; HandleModifiedItemClick = function(link) HANDLED[#HANDLED + 1] = link; return true end")
        click("Ironforge Greathammer")
        self.assertEqual((len(L.eval("HANDLED")), len(L.eval("INSERTED"))), (1, 1))
        # a plain click does nothing
        L.run("MODIFIED = false")
        click("Ironforge Greathammer")
        self.assertEqual((len(L.eval("HANDLED")), len(L.eval("INSERTED"))), (1, 1))
        L.run("IsModifiedClick, ChatEdit_InsertLink, HandleModifiedItemClick = nil, nil, nil")

    # ---- the Legacy panel
    def legacy(self):
        """What the Legacy panel says: shown, status, Apply's text, whether it's enabled and its tooltip, the plan rows and the perk rows."""
        return L.eval("""function()
          local p = ForeverArmouryLegacyPanel
          local plans, perks = {}, {}
          for i, r in ipairs(p.rows) do if r.shown then plans[#plans + 1] = (r.mark.shown and '> ' or '  ') .. r.text.text end end
          for i, r in ipairs(p.perks) do if r.shown then perks[#perks + 1] = r.name.text .. ' ' .. (r.ranks.text or '') end end
          return p.shown, p.status.text, p.apply.text, p.apply.enabled, p.apply.why, table.concat(plans, '\\n'), table.concat(perks, '\\n')
        end""")()

    def lit(self):
        """The perks whose button has our glow showing, by name."""
        return sorted(L.eval("""function()
          local out = {}
          for _, p in ipairs(FA.Legacy.PERKS) do
            local b = LBUTTONS[p.node]
            if b then for _, c in ipairs(b.children) do if c.shown then out[#out + 1] = p.name end end end
          end
          return out
        end""")().values())

    def test_legacy_panel_without_plans(self):
        shown, status, apply, enabled, why, plans, perks = self.legacy()
        self.assertTrue(shown)
        self.assertIn("Pick a plan to follow.", status)
        self.assertIn("Legacy points: not told by the game, cap 16.", status)   # the trees are not there (no configs)
        self.assertEqual((apply, enabled, why, plans, perks), ("Apply", False, "Pick a plan to follow first.", "", ""))
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.plansHeader.text.text"), "Plans (0)")
        # it sits beside the Legacy window
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.points[1][2] == LegacySystemFrame.LegacyTreeTab"))
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][3]"), "BOTTOMLEFT")
        # hanging right under the window's lowest side tab, on its edge
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][4]"), -2)
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][5]"), -4)

    def test_a_line_is_one_pixel_of_the_screen(self):
        L.run("""HAIR = { GetEffectiveScale = function() return 0.64 end,
                          SetHeight = function(self, h) self.h = h end, SetWidth = function(self, w) self.w = w end }
          GetPhysicalScreenSize = function() return 2560, 1440 end
          FA.Hair(HAIR, 'h')""")
        self.addCleanup(L.run, "GetPhysicalScreenSize = nil; HAIR = nil")
        self.assertAlmostEqual(L.eval("HAIR.h"), 768 / 1440 / 0.64)
        L.run("GetPhysicalScreenSize = function() return 3840, 2160 end; HAIR.GetEffectiveScale = function() return 1.15 end; FA.Hair(HAIR, 'w')")
        self.assertAlmostEqual(L.eval("HAIR.w"), 768 / 2160 / 1.15)
        L.run("GetPhysicalScreenSize = nil; FA.Hair(HAIR, 'h')")   # no screen size from the game: a unit, as before
        self.assertEqual(L.eval("HAIR.h"), 1)

    def test_a_docked_panel_goes_left_when_the_screen_has_no_room_on_the_right(self):
        self.legacy()
        L.run("""
          local P = ForeverArmouryLegacyPanel
          WIN_LEFT = 300
          local function left() return P.points[1] and P.points[1][1] == "TOPRIGHT" end
          P.GetLeft = function() return left() and WIN_LEFT - 230 or 1000 end
          P.GetRight = function() return left() and WIN_LEFT or 1230 end
          P.GetTop = function() return 700 end
          P.GetEffectiveScale = function() return 1 end
          LegacySystemFrame.GetLeft = function() return WIN_LEFT end
          LegacySystemFrame.GetRight = function() return 1000 end
          LegacySystemFrame.GetEffectiveScale = function() return 1 end
          UIParent.GetRight = function() return 1024 end
          UIParent.GetEffectiveScale = function() return 1 end
          FA.db.dock = nil""")
        def clean():
            L.run("""local P = ForeverArmouryLegacyPanel
              P.GetLeft, P.GetRight, P.GetTop, P.GetEffectiveScale = nil, nil, nil, nil
              LegacySystemFrame.GetLeft, LegacySystemFrame.GetRight, LegacySystemFrame.GetEffectiveScale = nil, nil, nil
              UIParent.GetRight, UIParent.GetEffectiveScale = nil, nil
              FA.db.dock = nil; FA.DockFit(P)""")
        self.addCleanup(clean)
        L.run("FA.DockFit(ForeverArmouryLegacyPanel)")
        # 1230 is past the screen's 1024 and the window's left has 300: the panel goes to the window's left
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][1]"), "TOPRIGHT")
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.points[1][2] == LegacySystemFrame"))
        self.assertEqual(L.eval("#ForeverArmouryLegacyPanel.points"), 1)
        # with no room on the left either it stays on the right, where the game keeps it on the screen
        L.run("WIN_LEFT = 100; FA.DockFit(ForeverArmouryLegacyPanel)")
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][1]"), "TOPLEFT")
        # a place the player dragged it to is kept, as an offset from where it docks
        L.run("FA.db.dock = { legacy = { side = 'right', dx = -40, dy = 12 } }; FA.DockFit(ForeverArmouryLegacyPanel)")
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][4]"), -42)
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][5]"), 8)
        L.run("FA.db.dock = { legacy = 'junk' }; FA.DockFit(ForeverArmouryLegacyPanel)")   # a broken entry is passed over
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][4]"), -2)
        # dragging it keeps where it was dropped
        L.run("""FA.db.dock = nil; FA.DockFit(ForeverArmouryLegacyPanel)
          local P = ForeverArmouryLegacyPanel; local gl, gt = P.GetLeft, P.GetTop
          P.GetLeft = function() return 950 end; P.GetTop = function() return 720 end
          local stop = P.scripts.OnDragStop
          P.StopMovingOrSizing = function() end
          P.GetLeft, P.GetTop = function() return 950 end, function() return 720 end
          local real = P.ClearAllPoints
          P.ClearAllPoints = function(self) self.GetLeft, self.GetTop = gl, gt; return real(self) end
          stop(P)
          P.ClearAllPoints = real""")
        self.assertEqual(L.eval("FA.db.dock.legacy.side"), "right")
        self.assertEqual((L.eval("FA.db.dock.legacy.dx"), L.eval("FA.db.dock.legacy.dy")), (-50, 20))
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][4]"), -52)
        # /fa dock reset puts it back
        L.run("SlashCmdList.FOREVERARMOURY('dock reset')")
        self.assertIsNone(L.eval("FA.db.dock"))
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][4]"), -2)

    def test_the_perks_listed_fit_above_the_screens_bottom(self):
        L.run("LEGACY_ON = true")
        ok, _ = L.eval("function(t) return FA.ImportText(t) end")(SAMPLE)
        self.assertTrue(ok)
        shown = "(function() local n = 0 for _, r in ipairs(ForeverArmouryLegacyPanel.perks) do if r:IsShown() then n = n + 1 end end return n end)()"
        L.run("FA.RefreshLegacy()")
        full = L.eval(shown)
        self.assertGreater(full, 4)
        # the side tabs end low on a short screen: three perks, and a line for the rest
        L.run("LegacySystemFrame.LegacyTreeTab.GetBottom = function() return 10 end; FA.RefreshLegacy()")
        self.addCleanup(L.run, "LegacySystemFrame.LegacyTreeTab.GetBottom = function() return 700 end; FA.RefreshLegacy()")
        self.assertEqual(L.eval(shown), 4)
        self.assertIn("more", L.eval("ForeverArmouryLegacyPanel.perks[4].name.text"))

    def test_import_follow_light_and_apply_a_legacy_plan(self):
        L.run("LEGACY_ON = true")
        ok, said = L.eval("function(t) return FA.ImportText(t) end")(SAMPLE)
        self.assertTrue(ok)
        self.assertEqual(said, "1 Legacy plan imported for the account. Following Gatherer's Path.")
        L.run("FA.db.legacyPlansOpen = true; FA.RefreshLegacy()")   # following a plan closes the list unless it was opened on purpose
        shown, status, apply, enabled, why, plans, perks = self.legacy()
        self.assertEqual(plans, "> Gatherer's Path")
        self.assertIn("Following |cffffd100Gatherer's Path|r.", status)
        self.assertIn("Legacy points: 16 available, 0 of 16 spent.", status)
        self.assertIn("Next: |cffffd100Working Overtime|r 1/5 (Professions).", status)
        self.assertEqual((apply, enabled), ("Apply 16 ranks", True))
        self.assertEqual(why, "Working Overtime x5, Master Chef, Well Rested x5, Talented, Gourmand x3, The Quick and the Dead")
        # the perks the plan wants, in the trees' order; the next of the tree is gold, and the rest white
        self.assertEqual(perks.split("\n"), [
            "|cffffffffMaster Chef|r |cffffffff0/1|r", "|cffffd100Working Overtime|r |cffffd1000/5|r", "|cffffffffWell Rested|r |cffffffff0/5|r",
            "|cffffffffTalented|r |cffffffff0/1|r", "|cffffffffGourmand|r |cffffffff0/3|r", "|cffffffffThe Quick and the Dead|r |cffffffff0/1|r"])
        # the tree shown is Professions: its next perk is lit, the other trees' have no button
        self.assertEqual(self.lit(), ["Working Overtime"])
        L.run("LSHOWN_TREE = 1188; FA.RefreshLegacy()")
        self.assertEqual(self.lit(), ["Well Rested"])
        L.run("LSHOWN_TREE = 1189; FA.RefreshLegacy()")
        self.assertEqual(self.lit(), ["Gourmand"])
        # Apply: one confirm naming the perks, then the buying
        L.run("FA.AskApplyLegacy()")
        popup = L.eval("POPUPS[1]")
        self.assertEqual(popup.which, "FOREVERARMOURY_LEGACY_APPLY")
        self.assertEqual(popup.text, "Buy 16 Legacy ranks as Gatherer's Path says?\n\nWorking Overtime x5, Master Chef, Well Rested x5, Talented, Gourmand x3, The Quick and the Dead")
        self.assertEqual(L.eval("#LOG"), 0)   # nothing is bought before the confirm
        L.run("StaticPopupDialogs.FOREVERARMOURY_LEGACY_APPLY.OnAccept(nil, POPUPS[1].data)")
        self.assertIn("Bought as Gatherer's Path says: Working Overtime x5", L.eval("PRINTED"))
        self.assertEqual(L.eval("LEG[110290]"), 5)
        shown, status, apply, enabled, why, plans, perks = self.legacy()
        self.assertIn("Every rank of this plan is bought.", status)
        self.assertIn("Legacy points: 0 available, 16 of 16 spent.", status)
        self.assertEqual((apply, enabled, why), ("Apply", False, "Every rank of this plan is bought."))
        self.assertTrue(all("|cff40ff40" in line for line in perks.split("\n")))
        self.assertEqual(self.lit(), [])

    def test_the_apply_button_follows_the_points_the_window_and_combat(self):
        L.run("LEGACY_ON = true; FA.ImportText('%s'); LPOINTS = 4; FA.RefreshLegacy()" % SAMPLE)
        text, enabled, why = self.legacy()[2:5]
        self.assertEqual((text, enabled), ("Apply 4 ranks", True))
        self.assertEqual(why, "Working Overtime x4\n12 more when you have the points.")
        L.run("LPOINTS = 0; FA.RefreshLegacy()")
        self.assertEqual(self.legacy()[2:5], ("Apply", False, "You have no Legacy points to spend."))
        L.run("LPOINTS = 16; COMBAT = true; EVENT('PLAYER_REGEN_DISABLED'); FLUSH()")
        self.assertEqual(self.legacy()[2:5], ("Apply", False, "You can't change Legacy perks in combat."))
        self.assertIn("Next: |cffffd100Working Overtime|r", self.legacy()[1])   # the rest of the panel is as it was
        L.run("COMBAT = false; EVENT('PLAYER_REGEN_ENABLED'); FLUSH(); LSTAGED[202] = { [110301] = 1 }; FA.RefreshLegacy()")
        self.assertEqual(self.legacy()[2:5], ("Apply", False, "The Legacy window has changes waiting. Apply or undo them there first."))
        L.run("LSTAGED = {}; EVENT('TRAIT_NODE_CHANGED'); FLUSH()")
        self.assertEqual(self.legacy()[2:4], ("Apply 16 ranks", True))
        # pressing Apply with nothing to buy says why in chat and opens no confirm
        L.run("LPOINTS = 0; POPUPS = {}; PRINTED = ''; FA.AskApplyLegacy()")
        self.assertEqual(L.eval("#POPUPS"), 0)
        self.assertIn("You have no Legacy points to spend.", L.eval("PRINTED"))

    def test_a_refused_buy_is_said_in_chat_and_the_panel_follows(self):
        L.run("LEGACY_ON = true; LREFUSE = 110298; FA.ImportText('%s'); FA.AskApplyLegacy()" % SAMPLE)
        L.run("StaticPopupDialogs.FOREVERARMOURY_LEGACY_APPLY.OnAccept(nil, POPUPS[1].data)")
        printed = L.eval("PRINTED")
        self.assertIn("The game wouldn't take Talented rank 1 (Adventure). Nothing was bought in Adventure.", printed)
        self.assertIn("Bought: Working Overtime x5, Master Chef, Gourmand x3, The Quick and the Dead.", printed)
        self.assertIn("Next: |cffffd100Well Rested|r 1/5 (Adventure).", self.legacy()[1])

    def test_a_plan_from_another_build_is_shown_and_never_bought(self):
        L.run("LEGACY_ON = true")
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAL1-70001-Old-" + SAMPLE_RANKS)
        self.assertTrue(ok)
        self.assertIn("1 Legacy plan imported for the account. 1 is from another client build than the addon's Legacy perks (71427), so it is shown and never bought. Following Old.", said)
        L.run("FA.db.legacyPlansOpen = true; FA.RefreshLegacy()")
        shown, status, apply, enabled, why, plans, perks = self.legacy()
        self.assertEqual(plans, "> |cffff6060! |rOld")
        self.assertIn("client build 70001", status)
        self.assertEqual((apply, enabled), ("Apply", False))
        self.assertIn("client build 70001", why)
        # its perks show with the ranks wanted and no ranks had
        self.assertEqual(perks.split("\n")[0], "|cff909090Master Chef|r |cff9090901|r")
        self.assertEqual(self.lit(), [])
        L.run("POPUPS = {}; FA.AskApplyLegacy()")
        self.assertEqual(L.eval("#POPUPS"), 0)

    def test_the_plan_list_follows_forgets_and_scrolls(self):
        codes = " ".join("FAL1-71427-P%d-%s" % (n, "0" * 26 + str(n % 6)) for n in range(1, 9))
        L.run("FA.db.legacyPlansOpen = true")   # picking a plan closes the list unless it was opened on purpose
        L.run("FA.ImportText('%s')" % codes)
        self.assertEqual(L.eval("#FA.Legacy.Plans()"), 8)
        self.assertIsNone(L.eval("FA.Legacy.Active()"))   # eight at once: none is followed for the account
        plans = self.legacy()[5].split("\n")
        self.assertEqual(plans, ["  P1", "  P2", "  P3", "  P4", "  P5"])
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.more.text"), "1-5 of 8")
        self.assertEqual((L.eval("ForeverArmouryLegacyPanel.up.enabled"), L.eval("ForeverArmouryLegacyPanel.down.enabled")), (False, True))
        L.run("local r = ForeverArmouryLegacyPanel.rows[2]; r.scripts.OnClick(r)")
        self.assertEqual(L.eval("FA.Legacy.Active().name"), "P2")
        self.assertEqual(self.legacy()[5].split("\n")[1], "> P2")
        L.run("local r = ForeverArmouryLegacyPanel.rows[2]; r.scripts.OnClick(r)")   # a second press stops following it
        self.assertIsNone(L.eval("FA.Legacy.Active()"))
        L.run("local b = ForeverArmouryLegacyPanel.down; b.scripts.OnClick(b)")
        self.assertEqual(self.legacy()[5].split("\n"), ["  P4", "  P5", "  P6", "  P7", "  P8"])   # the page, 4 on; it stops at the end
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.more.text"), "4-8 of 8")
        L.run("local p = ForeverArmouryLegacyPanel; p.scripts.OnMouseWheel(p, 1)")
        self.assertEqual(self.legacy()[5].split("\n")[0], "  P3")
        # forgetting asks, and a colour escape in a name is drawn as typed
        L.run("FA.ImportText('FAL1-71427-A%7CcffFF0000Red%7Cr-" + SAMPLE_RANKS + "')")
        self.assertEqual(L.eval("FA.Legacy.Plans()[9].name"), "A|cffFF0000Red|r")
        L.run("FA.ScrollLegacy(100)")
        self.assertEqual(self.legacy()[5].split("\n")[-1], "  A||cffFF0000Red||r")
        L.run("local r = ForeverArmouryLegacyPanel.rows[5]; r.forget.scripts.OnClick({ GetParent = function() return r end })")
        self.assertEqual(L.eval("POPUPS[1].which"), "FOREVERARMOURY_FORGET_LEGACY")
        self.assertEqual(L.eval("POPUPS[1].text"), "A||cffFF0000Red||r")
        L.run("StaticPopupDialogs.FOREVERARMOURY_FORGET_LEGACY.OnAccept(nil, POPUPS[1].data)")
        self.assertEqual(L.eval("#FA.Legacy.Plans()"), 8)

    def test_a_perk_the_plan_cant_buy_is_red(self):
        L.run("LEGACY_ON = true; FA.ImportText('FAL1-71427-Odd-" + "1" + "0" * 26 + "')")
        shown, status, *_ = self.legacy()
        self.assertIn("Master Chef can't be bought: the plan has too few points in Professions before it.", status)
        self.assertEqual(self.legacy()[2:4], ("Apply", False))
        self.assertIn("|cffff6060Master Chef|r", self.legacy()[6])

    def test_ranks_the_account_has_beyond_the_plan_are_said(self):
        L.run("LEGACY_ON = true; LSET({ ['Reinforce'] = 3 }); FA.ImportText('%s')" % SAMPLE)
        self.assertIn("3 ranks aren't in this plan; Apply never takes points back.", self.legacy()[1])

    def test_the_legacy_panel_follows_the_window_and_the_part_switch(self):
        L.run("LegacySystemFrame:Hide(); FA.RefreshLegacy()")
        self.assertFalse(L.eval("ForeverArmouryLegacyPanel.shown"))
        L.run("LegacySystemFrame:Show(); FA.RefreshLegacy()")
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.shown"))
        L.run("FA.SetPart('legacy', false)")
        self.assertFalse(L.eval("ForeverArmouryLegacyPanel.shown"))
        self.assertTrue(L.eval("ForeverArmouryTalentPanel.shown"))   # the others are as they were
        L.run("FA.SetPart('legacy', true)")
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.shown"))
        self.assertTrue(L.eval("FA.PartOn('legacy')"))   # on by default
        self.assertEqual(L.eval("FA.PARTS[3].key"), "legacy")
        # the window loading later hooks it once
        hooks = L.eval("#HOOKS")
        L.run("EVENT('ADDON_LOADED', 'Blizzard_LegacySystem')")
        self.assertEqual(L.eval("#HOOKS"), hooks)

    def test_the_glow_waits_for_the_tree_to_show_its_button(self):
        L.run("LEGACY_ON = true; FA.ImportText('%s')" % SAMPLE)
        self.assertEqual(self.lit(), ["Working Overtime"])
        L.run("LBUTTONS[110290].shown = false; FA.RefreshLegacy()")   # a button the tree hides
        self.assertEqual(self.lit(), [])
        # no tree panel, or no tree page: no glow, no error
        L.run("LBUTTONS[110290].shown = true; SAVED = LegacySystemFrame.TreePage; LegacySystemFrame.TreePage = {}; FA.RefreshLegacy()")
        self.assertEqual(self.lit(), [])
        L.run("LegacySystemFrame.TreePage = false; FA.RefreshLegacy()")   # (the mock answers a function for a key that is nil)
        self.assertEqual(self.lit(), [])
        L.run("LegacySystemFrame.TreePage = SAVED; FA.RefreshLegacy()")
        self.assertEqual(self.lit(), ["Working Overtime"])

    def test_the_trees_are_switched_by_the_games_event_or_the_panels_own_method(self):
        # no window panel at all: nothing to switch
        L.run("SAVEDP = LegacySystemFrame.TreePage; LegacySystemFrame.TreePage = false")   # (the mock answers a function for a key that is nil)
        self.addCleanup(L.run, "LegacySystemFrame.TreePage = SAVEDP")
        self.assertFalse(L.eval("FA.Legacy.CanShowTree()"))
        self.assertFalse(L.eval("FA.Legacy.ShowTree(FA.Legacy.TREES[2])"))
        L.run("LegacySystemFrame.TreePage = SAVEDP")
        panel = "LegacySystemFrame.TreePage.LegacyTreeTraitPanel"
        # the panel's SelectTree, with its index in the game's list (the table's place when the game's list isn't there)
        L.run("SELECTED = nil; %s.SelectTree = function(self, index) SELECTED = index end" % panel)
        self.assertTrue(L.eval("FA.Legacy.CanShowTree()"))
        self.assertTrue(L.eval("FA.Legacy.ShowTree(FA.Legacy.TREES[2])"))
        self.assertEqual(L.eval("SELECTED"), 2)
        # the game's list says where a tree is
        L.run("LegacyTreeData = { { treeID = 1189 }, { treeID = 1187 }, { treeID = 1188 } }")
        self.addCleanup(L.run, "LegacyTreeData = nil; %s.SelectTree = nil; EventRegistry = nil; %s.IsVisible = nil" % (panel, panel))
        L.eval("FA.Legacy.ShowTree(FA.Legacy.TREES[2])")
        self.assertEqual(L.eval("SELECTED"), 3)
        # the event, which the tree tabs send, when there is one: the trees page first if the window shows another
        L.run("SENT = {}; EventRegistry = { TriggerEvent = function(_, name, a) SENT[#SENT + 1] = name .. ':' .. tostring(a) end }; SELECTED = nil")
        L.run("%s.IsVisible = function() return false end" % panel)
        self.assertTrue(L.eval("FA.Legacy.ShowTree(FA.Legacy.TREES[3])"))
        self.assertEqual(list(L.eval("SENT").values()), ["Legacy.SelectPage:3", "Legacy.SelectTree:1"])
        self.assertIsNone(L.eval("SELECTED"))
        L.run("%s.SelectTree = false" % panel)
        self.assertTrue(L.eval("FA.Legacy.CanShowTree()"))   # the event alone does it
        L.run("EventRegistry = nil")
        self.assertFalse(L.eval("FA.Legacy.CanShowTree()"))
        self.assertFalse(L.eval("FA.Legacy.ShowTree(FA.Legacy.TREES[2])"))
        # a tree is on show when the panel has buttons for its perks
        L.run("LSHOWN_TREE = 1188")
        self.assertEqual([L.eval("FA.Legacy.TreeShown(FA.Legacy.TREES[%d])" % t) for t in (1, 2, 3)], [False, True, False])

    # ---- the strip of icons beside the Legacy window (#1594)
    def follow_legacy(self, code=SAMPLE):
        L.run("LEGACY_ON = true; FA.ImportText('%s'); PRINTED = ''; LOG = {}" % code)
        L.run("for _, config in pairs(LCONFIG) do EVENT('TRAIT_CONFIG_UPDATED', config) end")   # an earlier test's commit is over

    def lstrip(self):
        """What the Legacy strip shows, an icon a line: kind, perk and rank, then | and its tree badge (@), label under it ([]), check (v), gold border and alpha."""
        text = L.eval("""function()
          local out = {}
          for i, ic in ipairs(ForeverArmouryLegacyStrip.icons) do
            if ic.entry and ic.shown then
              local e, rank = ic.entry, ic.rank.text or ''
              local decor = {}
              if ic.level.shown then decor[#decor + 1] = '@' .. ic.level.text end
              if ic.label.shown then decor[#decor + 1] = '[' .. ic.label.text .. ']' end
              if ic.check.shown then decor[#decor + 1] = 'v' end
              if ic.edge.shown then decor[#decor + 1] = 'edge' end
              if ic.tex.alpha ~= 1 then decor[#decor + 1] = 'a=' .. ic.tex.alpha end
              out[#out + 1] = e.kind .. ' ' .. e.name .. (rank ~= '' and (' ' .. rank) or '') .. '|' .. table.concat(decor, ' ')
            end
          end
          return table.concat(out, '\\n')
        end""")()
        return text.split("\n") if text else []

    def licon(self, kind, name, rank=""):
        for i, line in enumerate(self.lstrip(), 1):
            if line.split("|")[0] == " ".join(x for x in (kind, name, rank) if x):
                return i
        self.fail("no %s %s %s in %s" % (kind, name, rank, self.lstrip()))

    def lhover(self, i, event="OnEnter"):
        L.run("local ic = ForeverArmouryLegacyStrip.icons[%d]; ic.scripts.%s(ic)" % (i, event))

    def ltip(self, i):
        self.lhover(i)
        return list(L.eval("TIP.lines").values())

    def lclick(self, i, shift=False):
        L.run("SHIFT = %s; local ic = ForeverArmouryLegacyStrip.icons[%d]; ic.scripts.OnClick(ic, 'LeftButton'); SHIFT = false" % ("true" if shift else "false", i))

    def lhighlighted(self, i):
        return L.eval("ForeverArmouryLegacyStrip.icons[%d].highlight.alpha" % i) == 1

    def loverlay(self, name):
        """The addon's overlays on a perk's button in the tree: "glow=true hover=false", the next-perk glow and the hover's."""
        return L.eval("""function(name)
          local node
          for _, p in ipairs(FA.Legacy.PERKS) do if p.name == name then node = p.node end end
          local b = LBUTTONS[node]; local out = {}
          for _, c in ipairs(b and b.children or {}) do out[#out + 1] = (rawget(c.regions[1], 'color') and 'hover=' or 'glow=') .. tostring(c.shown) end
          table.sort(out)
          return table.concat(out, ' ')
        end""")(name)

    def lnext(self):
        for i, line in enumerate(self.lstrip(), 1):
            if line.startswith("next "):
                return i
        self.fail("no next icon in %s" % self.lstrip())

    def nothing_bought(self):
        self.assertEqual(list(L.eval("LOG").values()), [])
        self.assertEqual(L.eval("#POPUPS"), 0)
        self.assertEqual(self.said(), "")

    GATHERER_STRIP = (["next Working Overtime 1/5|[Now] edge"] + ["coming Working Overtime %d/5|@Prof" % n for n in range(2, 6)] +
                      ["coming Master Chef 1/5|@Prof"] + ["coming Well Rested %d/5|@Adv" % n for n in range(1, 6)] + ["coming Talented 1/5|@Adv"] +
                      ["coming Gourmand %d/3|@Res" % n for n in range(1, 4)] + ["coming The Quick and the Dead 1/2|@Res"])

    def test_the_legacy_strip_shows_the_plans_ranks_in_the_buying_order(self):
        self.assertFalse(L.eval("ForeverArmouryLegacyStrip.shown"))   # no plan: no strip, and the panel under the window's tab
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.points[1][2] == LegacySystemFrame.LegacyTreeTab"))
        self.follow_legacy()
        self.assertTrue(L.eval("ForeverArmouryLegacyStrip.shown"))
        self.assertEqual(self.lstrip(), self.GATHERER_STRIP)
        self.assertEqual(len(self.lstrip()), 16)
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.more.shown"), False)
        # it hangs right under the window's lowest side tab, a strip's width wide; the panel against the strip
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.width"), 58)
        self.assertTrue(L.eval("ForeverArmouryLegacyStrip.points[1][2] == LegacySystemFrame.LegacyTreeTab"))
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.points[1][3]"), "BOTTOMLEFT")
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.points[1][4]"), -2)
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.points[1][5]"), -4)
        # and down to the window's bottom, not past it
        self.assertEqual(L.eval("#ForeverArmouryLegacyStrip.points"), 2)
        self.assertTrue(L.eval("ForeverArmouryLegacyStrip.points[2][2] == LegacySystemFrame"))
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.points[2][3]"), "BOTTOMRIGHT")
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.points[1][2] == ForeverArmouryLegacyStrip"))
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][5]"), 0)   # level with the strip's top
        self.assertEqual(L.eval("#ForeverArmouryLegacyPanel.points"), 1)   # moved, not added to
        # the talent window's strip is its own
        self.assertFalse(L.eval("ForeverArmouryTalentStrip.shown"))
        # the glow on the next perk of the tree on show is the panel's, as before
        self.assertEqual(self.lit(), ["Working Overtime"])
        # no plan followed again: the strip goes and the panel is against the window
        L.run("FA.Legacy.SetActive(nil); FA.RefreshLegacy()")
        self.assertFalse(L.eval("ForeverArmouryLegacyStrip.shown"))
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.points[1][2] == LegacySystemFrame.LegacyTreeTab"))
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.points[1][5]"), -4)

    def test_the_legacy_strip_marks_the_ranks_the_account_has_as_taken(self):
        self.follow_legacy()
        L.run("LSET({ ['Working Overtime'] = 5, ['Master Chef'] = 1, ['Well Rested'] = 2 }); LPOINTS = 8; FA.RefreshLegacy()")
        lines = self.lstrip()
        self.assertEqual(lines[:8], ["taken Working Overtime %d/5|v a=0.45" % n for n in range(1, 6)] + ["taken Master Chef 1/5|v a=0.45"] + ["taken Well Rested %d/5|v a=0.45" % n for n in (1, 2)])
        self.assertEqual(lines[8], "next Well Rested 3/5|[Now] edge")
        self.assertEqual(lines[9:11], ["coming Well Rested 4/5|@Adv", "coming Well Rested 5/5|@Adv"])
        self.assertEqual(len(lines), 16)
        # the ranks taken are the ones the account has, whatever order it bought them in: the rest is what Apply buys
        L.run("LEG = {}; LSET({ ['Gourmand'] = 3 }); LPOINTS = 13; FA.RefreshLegacy()")
        lines = self.lstrip()
        self.assertEqual(lines[:3], ["taken Gourmand %d/3|v a=0.45" % n for n in (1, 2, 3)])
        self.assertEqual(lines[3], "next Working Overtime 1/5|[Now] edge")
        self.assertEqual(len(lines), 16)
        # every rank bought: the whole plan taken, no next, no Now
        L.run("LEG = {}; LSET({ ['Working Overtime'] = 5, ['Master Chef'] = 1, ['Well Rested'] = 5, ['Talented'] = 1, ['Gourmand'] = 3, ['The Quick and the Dead'] = 1 }); LPOINTS = 0; FA.RefreshLegacy()")
        lines = self.lstrip()
        self.assertEqual(len(lines), 16)
        self.assertTrue(all(line.endswith("|v a=0.45") for line in lines))
        self.assertIn("Every rank of this plan is bought.", self.legacy()[1])

    def test_the_next_icon_says_now_with_a_point_and_under_the_cap_else_wait(self):
        self.follow_legacy()
        self.assertEqual(self.lstrip()[0], "next Working Overtime 1/5|[Now] edge")
        L.run("LPOINTS = 0; FA.RefreshLegacy()")
        self.assertEqual(self.lstrip()[0], "next Working Overtime 1/5|[wait] edge")
        L.run("LPOINTS = nil; FA.RefreshLegacy()")   # the game won't say: the cap is what limits
        self.assertEqual(self.lstrip()[0], "next Working Overtime 1/5|[Now] edge")
        L.run("LPOINTS = 5; LCAP = 2; LSET({ ['Reinforce'] = 2 }); FA.RefreshLegacy()")   # the cap is spent on a perk the plan doesn't have
        self.assertEqual(self.lstrip()[0], "next Working Overtime 1/5|[wait] edge")
        self.assertFalse(self.lhighlighted(1))

    def test_the_legacy_strip_is_for_a_plan_that_can_be_followed(self):
        L.run("LEGACY_ON = true")
        L.run("FA.ImportText('FAL1-70001-Old-" + SAMPLE_RANKS + "')")   # another client build: shown in the list, never bought
        self.assertFalse(L.eval("ForeverArmouryLegacyStrip.shown"))
        L.run("LEGACY_ON = false; FA.ImportText('%s'); FA.Legacy.SetActive(FA.Legacy.Plans()[2].id); FA.RefreshLegacy()" % SAMPLE)   # the game gives no trees yet
        self.assertFalse(L.eval("ForeverArmouryLegacyStrip.shown"))
        L.run("LEGACY_ON = true; FA.RefreshLegacy()")
        self.assertTrue(L.eval("ForeverArmouryLegacyStrip.shown"))

    def test_the_legacy_strip_follows_the_window_and_the_part_switch(self):
        self.follow_legacy()
        self.lhover(1)
        self.assertEqual(self.loverlay("Working Overtime"), "glow=true hover=true")
        L.run("LegacySystemFrame:Hide(); FA.RefreshLegacy()")
        self.assertFalse(L.eval("ForeverArmouryLegacyStrip.shown"))
        self.assertEqual(self.loverlay("Working Overtime"), "glow=false hover=false")
        self.assertFalse(L.eval("TIP.shown"))
        L.run("LegacySystemFrame:Show(); FA.RefreshLegacy()")
        self.assertTrue(L.eval("ForeverArmouryLegacyStrip.shown"))
        L.run("FA.SetPart('legacy', false)")
        self.assertFalse(L.eval("ForeverArmouryLegacyStrip.shown"))
        L.run("FA.SetPart('legacy', true)")
        self.assertTrue(L.eval("ForeverArmouryLegacyStrip.shown"))

    # ---- the icons and names are the game's, else the site's
    def test_the_icons_and_names_are_the_games_else_the_sites(self):
        self.follow_legacy()
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.icons[1].tex.texture"), "Interface\\Icons\\inv_misc_pocketwatch_03")
        L.run("LDEFS = true; LDEF = { [110290] = { overrideName = 'Overtime', overrideIcon = 1234, spellID = 5555 } }; FA.RefreshLegacy()")
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.icons[1].tex.texture"), 1234)
        self.assertEqual(self.lstrip()[0], "next Overtime 1/5|[Now] edge")
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.icons[1].entry.name"), "Overtime")
        # a perk whose definition the game doesn't give is the site's
        i = self.licon("coming", "Well Rested", "1/5")
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.icons[%d].tex.texture" % i), "Interface\\Icons\\spell_nature_sleep")
        # a definition with a name and no icon takes the site's icon
        L.run("LDEF[110290] = { overrideName = 'Overtime' }; FA.RefreshLegacy()")
        self.assertEqual(L.eval("ForeverArmouryLegacyStrip.icons[1].tex.texture"), "Interface\\Icons\\inv_misc_pocketwatch_03")

    # ---- hover (#1594)
    def test_hover_lights_the_perk_when_its_tree_is_on_show(self):
        self.follow_legacy()
        i = self.licon("next", "Working Overtime", "1/5")
        self.lhover(i)
        self.assertEqual(self.loverlay("Working Overtime"), "glow=true hover=true")   # over the next perk's glow, which stays
        self.assertEqual(L.eval("function() for _, c in ipairs(LBUTTONS[110290].children) do local col = rawget(c.regions[1], 'color'); if col then return col[3] end end end")(), 1)   # the blue
        self.lhover(i, "OnLeave")
        self.assertEqual(self.loverlay("Working Overtime"), "glow=true hover=false")
        # a perk of the tree on show that isn't the next: only the hover
        j = self.licon("coming", "Working Overtime", "3/5")
        self.lhover(j)
        self.assertEqual(self.loverlay("Working Overtime"), "glow=true hover=true")
        self.lhover(j, "OnLeave")
        # a perk of a tree that isn't on show has no button: nothing lit, no error
        k = self.licon("coming", "Well Rested", "1/5")
        self.lhover(k)
        self.assertNotIn("true", self.loverlay("Well Rested"))
        self.assertEqual(self.loverlay("Working Overtime"), "glow=true hover=false")
        self.lhover(k, "OnLeave")
        # shown, the tree's perks light
        L.run("LSHOWN_TREE = 1188; FA.RefreshLegacy()")
        self.lhover(k)
        self.assertEqual(self.loverlay("Well Rested"), "glow=true hover=true")
        self.lhover(k, "OnLeave")

    def test_hover_writes_nothing_on_the_games_button(self):
        self.follow_legacy()
        self.lhover(self.licon("next", "Working Overtime", "1/5"))
        keys = L.eval("function() local out = {} for k in pairs(LBUTTONS[110290]) do out[#out + 1] = k end table.sort(out) return table.concat(out, ',') end")()
        self.assertEqual(keys, "children,points,regions")
        self.assertTrue(L.eval("function() for _, c in ipairs(LBUTTONS[110290].children) do if c.parent ~= LBUTTONS[110290] then return false end end return #LBUTTONS[110290].children >= 2 end")())

    def test_hover_shows_the_perks_tooltip(self):
        self.follow_legacy()
        i = self.licon("coming", "Working Overtime", "2/5")
        lines = self.ltip(i)
        self.assertTrue(L.eval("TIP.owner == ForeverArmouryLegacyStrip.icons[%d]" % i))
        self.assertEqual(L.eval("TIP.text"), "Working Overtime")   # the game gave no spell: the name
        self.assertIsNone(L.eval("TIP.spell"))
        self.assertEqual(lines, ["Rank 2 of 5"])              # its tree is on show; a coming rank has no click
        self.assertTrue(L.eval("TIP.shown"))
        self.lhover(i, "OnLeave")
        self.assertFalse(L.eval("TIP.shown"))
        # a perk of a tree that isn't on show says where it is
        self.assertEqual(self.ltip(self.licon("coming", "Gourmand", "2/3")), ["Rank 2 of 3", "In the Resourcefulness tree"])
        # the game's tooltip for the perk when its definition has a spell
        L.run("LDEFS = true; LDEF = { [110291] = {}, [110290] = { overrideName = 'Overtime', overrideIcon = 1, spellID = 5555 } }; FA.RefreshLegacy()")
        self.ltip(self.licon("next", "Overtime", "1/5"))
        self.assertEqual(L.eval("TIP.spell"), 5555)
        # a taken rank says so
        L.run("LSET({ ['Working Overtime'] = 2 }); LPOINTS = 14; FA.RefreshLegacy()")
        self.assertEqual(self.ltip(self.licon("taken", "Overtime", "2/5"))[:2], ["Rank 2 of 5", "Taken"])

    def test_hover_survives_a_redraw_and_follows_the_tree_on_show(self):
        self.follow_legacy()
        k = self.licon("coming", "Well Rested", "1/5")
        self.lhover(k)
        self.assertNotIn("true", self.loverlay("Well Rested"))
        # the person picks the Adventure tree with the mouse on the icon: the game says so, the strip lights the perk
        L.run("LSHOWN_TREE = 1188; EVENT('TRAIT_NODE_CHANGED'); FLUSH()")
        self.assertEqual(self.loverlay("Well Rested"), "glow=true hover=true")
        self.assertTrue(L.eval("TIP.shown"))
        self.assertEqual(list(L.eval("TIP.lines").values()), ["Rank 1 of 5"])   # and no longer says where it is
        L.run("FA.RefreshLegacy()")   # the game redraws while the mouse is on the icon
        self.assertEqual(self.loverlay("Well Rested"), "glow=true hover=true")
        # the plan let go with the mouse still there
        L.run("FA.Legacy.SetActive(nil); FA.RefreshLegacy()")
        self.assertEqual(self.loverlay("Well Rested"), "glow=false hover=false")
        self.assertFalse(L.eval("TIP.shown"))

    # ---- a click on the strip's next icon buys its rank (#1594)
    def test_a_click_buys_the_next_rank_and_commits_its_tree(self):
        self.follow_legacy()
        i = self.licon("next", "Working Overtime", "1/5")
        self.assertTrue(self.lhighlighted(i))
        self.assertEqual(self.ltip(i), ["Rank 1 of 5", "Click to buy it", "Shift-click to buy all 16"])
        self.lclick(i)
        self.assertEqual(list(L.eval("LOG").values()), ["buy Working Overtime", "commit 1187"])   # one rank, not the sixteen Apply would
        self.assertEqual(L.eval("LEG[110290]"), 1)
        self.assertEqual(L.eval("#POPUPS"), 0)   # no confirm for one rank
        self.assertEqual(self.said(), "Bought as Gatherer's Path says: Working Overtime.")
        # the strip has moved on, through the refresh
        lines = self.lstrip()
        self.assertEqual(lines[:2], ["taken Working Overtime 1/5|v a=0.45", "next Working Overtime 2/5|[Now] edge"])
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 201); PRINTED = ''; LOG = {}")
        self.lclick(self.licon("next", "Working Overtime", "2/5"))
        self.assertEqual(L.eval("LEG[110290]"), 2)
        self.assertEqual(self.said(), "Bought as Gatherer's Path says: Working Overtime.")

    def test_a_click_on_any_other_icon_does_nothing(self):
        self.follow_legacy()
        for kind, name, rank in (("coming", "Working Overtime", "2/5"), ("coming", "Well Rested", "1/5")):
            i = self.licon(kind, name, rank)
            self.assertFalse(self.lhighlighted(i))
            self.assertNotIn("Click to buy it", self.ltip(i))
            self.lclick(i)
            self.lclick(i, shift=True)
        self.nothing_bought()
        L.run("LSET({ ['Working Overtime'] = 1 }); LPOINTS = 15; FA.RefreshLegacy()")
        i = self.licon("taken", "Working Overtime", "1/5")
        self.assertNotIn("Click to buy it", self.ltip(i))
        self.lclick(i)
        self.nothing_bought()

    def test_a_shift_click_is_apply_through_its_confirm(self):
        self.follow_legacy()
        self.lclick(1, shift=True)
        popup = L.eval("POPUPS[1]")
        self.assertEqual(popup.which, "FOREVERARMOURY_LEGACY_APPLY")
        self.assertEqual(popup.text, "Buy 16 Legacy ranks as Gatherer's Path says?\n\nWorking Overtime x5, Master Chef, Well Rested x5, Talented, Gourmand x3, The Quick and the Dead")
        self.assertEqual(L.eval("#LOG"), 0)   # nothing is bought before the confirm
        L.run("StaticPopupDialogs.FOREVERARMOURY_LEGACY_APPLY.OnAccept(nil, POPUPS[1].data)")
        self.assertEqual(L.eval("LEG[110301]"), 5)
        self.assertIn("Bought as Gatherer's Path says: Working Overtime x5", self.said())
        self.assertEqual(len(self.lstrip()), 16)
        self.assertTrue(all(line.endswith("|v a=0.45") for line in self.lstrip()))

    def test_a_refused_purchase_rolls_back_its_tree_and_is_said(self):
        self.follow_legacy()
        L.run("LREFUSE = 110290")
        self.lclick(1)
        self.assertEqual(list(L.eval("LOG").values()), ["refused Working Overtime", "rollback 1187"])
        self.assertEqual(self.said(), "The game wouldn't take Working Overtime rank 1 (Professions). Nothing was bought in Professions.")
        self.assertIsNone(L.eval("LEG[110290]"))
        self.assertEqual(self.lstrip()[0], "next Working Overtime 1/5|[Now] edge")   # as it was
        L.run("LREFUSE = nil; LOG = {}; PRINTED = ''; LFAIL_COMMIT = true")
        self.lclick(1)
        self.assertEqual(list(L.eval("LOG").values()), ["buy Working Overtime", "commit 1187", "rollback 1187"])
        self.assertEqual(self.said(), "The game wouldn't apply the Professions perks. Nothing was bought in Professions.")
        self.assertIsNone(L.eval("LEG[110290]"))
        # a commit the game fails later is rolled back by its event, and said
        L.run("LFAIL_COMMIT = 'late'; LOG = {}; PRINTED = ''")
        self.lclick(1)
        self.assertEqual(self.said(), "Bought as Gatherer's Path says: Working Overtime.")   # the cast started: as Apply says
        L.run("EVENT('CONFIG_COMMIT_FAILED', 201); FLUSH()")
        self.assertIn("The game didn't apply the Legacy perks, so they were rolled back. Nothing was bought.", self.said())
        self.assertIsNone(L.eval("LSTAGED[201]"))
        self.assertEqual(self.lstrip()[0], "next Working Overtime 1/5|[Now] edge")

    def test_a_click_that_cant_buy_says_why_as_the_tooltips_last_line(self):
        self.follow_legacy()
        why = lambda: self.ltip(self.lnext())[-1]
        L.run("LPOINTS = 0; FA.RefreshLegacy()")
        self.assertEqual(why(), "You have no Legacy points to spend.")
        self.assertFalse(self.lhighlighted(1))
        self.lclick(1)
        self.nothing_bought()
        L.run("LPOINTS = 5; LCAP = 2; LSET({ ['Reinforce'] = 2 }); FA.RefreshLegacy()")
        self.assertEqual(why(), "You have spent the seasonal cap of 2 Legacy points.")
        L.run("LPOINTS = 16; LCAP = 16; LEG = {}; COMBAT = true; EVENT('PLAYER_REGEN_DISABLED'); FLUSH()")
        self.assertEqual(why(), "You can't change Legacy perks in combat.")
        self.lclick(self.lnext())
        self.nothing_bought()
        L.run("COMBAT = false; EVENT('PLAYER_REGEN_ENABLED'); FLUSH(); LSTAGED[202] = { [110301] = 1 }; FA.RefreshLegacy()")
        self.assertEqual(why(), "The Legacy window has changes waiting. Apply or undo them there first.")   # (a rank staged counts as had: the next icon is further down)
        self.lclick(self.lnext())
        self.nothing_bought()
        L.run("LSTAGED = {}; EVENT('TRAIT_NODE_CHANGED'); FLUSH()")
        self.assertEqual(self.ltip(self.lnext())[-2:], ["Click to buy it", "Shift-click to buy all 16"])
        # a second click while the first rank's commit casts finds the ranks staged and is ignored
        L.run("LFAIL_COMMIT = 'late'")
        self.lclick(self.lnext())
        self.assertEqual(L.eval("#LOG"), 2)
        self.assertEqual(why(), "That rank is being bought.")
        self.assertFalse(self.lhighlighted(self.lnext()))
        L.run("LOG = {}; POPUPS = {}")
        self.lclick(self.lnext())
        self.lclick(self.lnext(), shift=True)
        self.assertEqual(list(L.eval("LOG").values()), [])
        self.assertEqual(L.eval("#POPUPS"), 0)

    # ---- a click on a rank of a tree that isn't on show switches the window to it
    ADVENTURE = "FAL1-71427-Adventure-" + "0" * 10 + "3" + "0" * 16   # three ranks of Well Rested

    def test_a_click_switches_to_the_perks_tree_and_buys(self):
        self.follow_legacy(self.ADVENTURE)
        panel = "LegacySystemFrame.TreePage.LegacyTreeTraitPanel"
        L.run("SENT = {}; EventRegistry = { TriggerEvent = function(_, name, a) SENT[#SENT + 1] = name .. ':' .. tostring(a); if name == 'Legacy.SelectTree' then LSHOWN_TREE = ({ 1187, 1188, 1189 })[a] end end }")
        self.addCleanup(L.run, "EventRegistry = nil; %s.SelectTree = nil; %s.IsVisible = nil; SENT = nil" % (panel, panel))
        i = self.licon("next", "Well Rested", "1/5")
        self.assertEqual(self.ltip(i), ["Rank 1 of 5", "In the Adventure tree", "Click to buy it", "Shift-click to buy all 3"])
        self.assertTrue(self.lhighlighted(i))
        self.lclick(i)
        self.assertEqual(list(L.eval("SENT").values()), ["Legacy.SelectTree:2"])   # the game's own event, the way its tabs send it
        self.assertEqual(L.eval("LSHOWN_TREE"), 1188)
        self.assertEqual(list(L.eval("LOG").values()), ["buy Well Rested", "commit 1188"])
        self.assertEqual(L.eval("LEG[110301]"), 1)
        self.assertEqual(self.said(), "Bought as Adventure says: Well Rested.")
        # the tree is on show now: the next click doesn't switch, and the perk is lit
        L.run("SENT = {}; LOG = {}; PRINTED = ''; EVENT('TRAIT_CONFIG_UPDATED', 202)")
        self.lclick(self.licon("next", "Well Rested", "2/5"))
        self.assertEqual(len(L.eval("SENT")), 0)
        self.assertEqual(list(L.eval("LOG").values()), ["buy Well Rested", "commit 1188"])
        # the window on another page: the trees page first
        L.run("LSHOWN_TREE = 1187; SENT = {}; LOG = {}; EVENT('TRAIT_CONFIG_UPDATED', 202); FLUSH(); FA.RefreshLegacy(); %s.IsVisible = function() return false end" % panel)
        self.lclick(self.licon("next", "Well Rested", "3/5"))
        self.assertEqual(list(L.eval("SENT").values()), ["Legacy.SelectPage:3", "Legacy.SelectTree:2"])
        self.assertEqual(L.eval("LEG[110301]"), 3)

    def test_a_click_asks_the_panel_when_there_is_no_event(self):
        self.follow_legacy(self.ADVENTURE)
        panel = "LegacySystemFrame.TreePage.LegacyTreeTraitPanel"
        L.run("SELECTED = nil; %s.SelectTree = function(self, index) SELECTED = index; LSHOWN_TREE = ({ 1187, 1188, 1189 })[index] end" % panel)
        self.addCleanup(L.run, "%s.SelectTree = nil" % panel)
        self.lclick(self.licon("next", "Well Rested", "1/5"))
        self.assertEqual(L.eval("SELECTED"), 2)
        self.assertEqual(list(L.eval("LOG").values()), ["buy Well Rested", "commit 1188"])

    def test_when_the_tree_cant_be_switched_the_tooltip_names_the_tab_and_the_click_does_nothing(self):
        self.follow_legacy(self.ADVENTURE)
        panel = "LegacySystemFrame.TreePage.LegacyTreeTraitPanel"
        L.run("%s.SelectTree = false" % panel)   # no event, no method
        self.addCleanup(L.run, "%s.SelectTree = nil" % panel)
        i = self.licon("next", "Well Rested", "1/5")
        self.assertEqual(self.ltip(i), ["Rank 1 of 5", "In the Adventure tree", "Open the Adventure tab in the Legacy window to buy it."])
        self.assertFalse(self.lhighlighted(i))
        self.lclick(i)
        self.lclick(i, shift=True)
        self.nothing_bought()
        # the person opens the tab: it works without a switch
        L.run("LSHOWN_TREE = 1188; FA.RefreshLegacy()")
        self.assertEqual(self.ltip(i)[-2:], ["Click to buy it", "Shift-click to buy all 3"])
        self.lclick(i)
        self.assertEqual(L.eval("LEG[110301]"), 1)

    # ---- the strip is shared: its size and its scroll are the settings of both
    def fit_legacy(self, n, size=44):
        L.run("ForeverArmouryLegacyStrip.GetHeight = function() return %d end; FA.RefreshLegacy()" % self.height_for(n, size))

    def test_the_legacy_strip_scrolls_and_follows_the_size_setting(self):
        self.follow_legacy()
        self.fit_legacy(6)
        names = lambda: [line.split("|")[0] for line in self.lstrip()]
        self.assertEqual(names(), ["next Working Overtime 1/5", "coming Working Overtime 2/5", "coming Working Overtime 3/5", "coming Working Overtime 4/5", "coming Working Overtime 5/5", "coming Master Chef 1/5"])
        self.assertEqual((L.eval("ForeverArmouryLegacyStrip.more.shown"), L.eval("ForeverArmouryLegacyStrip.more.count")), (True, 10))
        self.assertEqual((L.eval("ForeverArmouryLegacyStrip.up.shown"), L.eval("ForeverArmouryLegacyStrip.down.shown")), (True, True))
        L.run("local s = ForeverArmouryLegacyStrip; s.scripts.OnMouseWheel(s, -1)")
        self.assertEqual(names()[0], "coming Working Overtime 2/5")
        L.run("for _ = 1, 100 do local s = ForeverArmouryLegacyStrip; s.scripts.OnMouseWheel(s, -1) end")
        self.assertEqual(names()[-1], "coming The Quick and the Dead 1/2")
        L.run("local b = ForeverArmouryLegacyStrip.up; b.scripts.OnClick(b)")   # a page less one
        self.assertEqual(names()[-1], "coming Well Rested 5/5")
        # the points changing (a click's commit) takes the view back to the next
        L.run("EVENT('TRAIT_CONFIG_UPDATED', 201)")
        L.run("FA.RefreshLegacy()")
        self.assertEqual(names()[0], "next Working Overtime 1/5")
        # the settings are the talent strip's too
        L.run("local s = ForeverArmouryStripSize; s.scripts.OnValueChanged(s, 52)")
        self.assertEqual(L.eval("FA.db.strip.size"), 52)
        self.assertEqual((L.eval("ForeverArmouryLegacyStrip.width"), L.eval("ForeverArmouryLegacyStrip.icons[1].width")), (66, 52))
        L.run("local s = ForeverArmouryStripComing; s.scripts.OnValueChanged(s, 0); s = ForeverArmouryStripPast; s.scripts.OnValueChanged(s, 0)")
        self.fit_legacy(6, 52)
        self.assertEqual(names()[0], "next Working Overtime 1/5")

    # ---- the plans section (#1594)
    def test_the_plans_list_is_a_section_that_opens_and_closes(self):
        MINUS, PLUS = "Interface\\Buttons\\UI-MinusButton-Up", "Interface\\Buttons\\UI-PlusButton-Up"
        header = lambda: L.eval("function() local h = ForeverArmouryLegacyPanel.plansHeader; return h.text.text, h.sign.texture end")()
        listed = lambda: L.eval("function() local n = 0 for _, r in ipairs(ForeverArmouryLegacyPanel.rows) do if r.shown then n = n + 1 end end return n end")()
        height = lambda: L.eval("ForeverArmouryLegacyPanel.height")
        press = lambda: L.run("local h = ForeverArmouryLegacyPanel.plansHeader; h.scripts.OnClick(h)")
        self.assertEqual((header(), listed()), (("Plans (0)", MINUS), 0))
        L.run("FA.ImportText('FAL1-71427-A-%s FAL1-71427-B-%s')" % (SAMPLE_RANKS, "0" * 27))
        self.assertIsNone(L.eval("FA.Legacy.Active()"))
        self.assertEqual((header(), listed()), (("Plans (2)", MINUS), 2))   # open until a plan is followed
        self.assertIsNone(L.eval("FA.db.legacyPlansOpen"))                    # nobody has chosen: the default is derived
        # following one closes it, and the header says which
        L.run("local r = ForeverArmouryLegacyPanel.rows[1]; r.scripts.OnClick(r)")
        self.assertEqual((header(), listed()), (("A", PLUS), 0))
        self.assertEqual((L.eval("ForeverArmouryLegacyPanel.up.shown"), L.eval("ForeverArmouryLegacyPanel.more.shown")), (False, False))
        closed = height()
        self.assertIsNone(L.eval("FA.db.legacyPlansOpen"))
        press()
        self.assertEqual((header(), listed()), (("Plans (2)", MINUS), 2))
        self.assertTrue(L.eval("FA.db.legacyPlansOpen"))
        self.assertEqual(height() - closed, 2 * 21)   # the panel is as tall as what it shows
        self.assertEqual(L.eval("ForeverArmouryLegacyPanel.perks[1].shown"), True)   # the perks stay under it
        self.assertIn("Master Chef", L.eval("ForeverArmouryLegacyPanel.perks[1].name.text") + L.eval("ForeverArmouryLegacyPanel.perks[2].name.text"))
        press()
        self.assertEqual((header(), listed()), (("A", PLUS), 0))
        self.assertEqual(L.eval("FA.db.legacyPlansOpen"), False)
        # kept for the account: a chosen state outlasts a plan being followed or let go
        L.run("FA.Legacy.SetActive(nil); FA.RefreshLegacy()")
        self.assertEqual((header(), listed()), (("Plans (2)", PLUS), 0))
        L.run("FA.db.legacyPlansOpen = 'yes'; FA.RefreshLegacy()")   # a saved value that isn't a choice is no choice
        self.assertEqual(header()[1], MINUS)
        # a name is drawn as typed
        L.run("FA.db.legacyPlansOpen = nil; FA.ImportText('FAL1-71427-A%7CcffFF0000Red%7Cr-" + SAMPLE_RANKS + "'); FA.Legacy.SetActive(FA.Legacy.Plans()[3].id); FA.RefreshLegacy()")
        self.assertEqual(header()[0], "A||cffFF0000Red||r")

    def test_the_closed_plans_list_leaves_the_arrows_and_the_wheel_alone(self):
        L.run("FA.db.legacyPlansOpen = true")
        L.run("FA.ImportText('" + " ".join("FAL1-71427-P%d-%s" % (n, "0" * 26 + str(n % 6)) for n in range(1, 9)) + "')")
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.down.shown"))
        L.run("FA.db.legacyPlansOpen = false; FA.RefreshLegacy()")
        self.assertEqual((L.eval("ForeverArmouryLegacyPanel.up.shown"), L.eval("ForeverArmouryLegacyPanel.down.shown"), L.eval("ForeverArmouryLegacyPanel.more.shown")), (False, False, False))
        L.run("FA.db.legacyPlansOpen = true; FA.RefreshLegacy()")
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.down.shown"))

    def test_slash_legacy(self):
        L.run("LTOGGLED = 0; LegacySystemFrame:Show()")
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("legacy")
        self.assertEqual(L.eval("LTOGGLED"), 1)
        self.assertFalse(L.eval("LegacySystemFrame.shown"))
        # opened again, it goes to the trees page (the game's event for it), once, not when it was already open
        L.run("EventRegistry = { TriggerEvent = function(_, name, id) PAGES = (PAGES or '') .. name .. id .. ' ' end }; PAGES = ''")
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("legacy")
        self.assertEqual(L.eval("PAGES"), "Legacy.SelectPage3 ")
        L.run("EventRegistry = nil")
        self.assertEqual(L.eval("LTOGGLED"), 2)
        self.assertTrue(L.eval("ForeverArmouryLegacyPanel.shown"))
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("legacy off")
        self.assertIn("Legacy plans off.", L.eval("PRINTED"))
        self.assertFalse(L.eval("ForeverArmouryLegacyPanel.shown"))
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("legacy")
        self.assertIn("The Legacy plans part is off. /fa legacy on turns it on.", L.eval("PRINTED"))
        self.assertEqual(L.eval("LTOGGLED"), 2)
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("legacy on")
        self.assertIn("Legacy plans on.", L.eval("PRINTED"))
        self.assertTrue(L.eval("FA.PartOn('legacy')"))
        # the game's opener doing nothing (the Legacy track hasn't begun): said
        L.run("SAVED = ToggleLegacySystemUI; ToggleLegacySystemUI = function() end; LegacySystemFrame:Hide(); PRINTED = ''")
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("legacy")
        self.assertIn("The game didn't open the Legacy window.", L.eval("PRINTED"))
        # a client with no opener at all, and no window
        L.run("ToggleLegacySystemUI = nil; SAVEDF = LegacySystemFrame; LegacySystemFrame = nil; PRINTED = ''")
        L.eval("function(c) SlashCmdList.FOREVERARMOURY(c) end")("legacy")
        self.assertIn("This client has no Legacy window to open.", L.eval("PRINTED"))
        L.run("ToggleLegacySystemUI = SAVED; LegacySystemFrame = SAVEDF")

    def test_one_paste_imports_a_build_and_a_legacy_plan(self):
        L.run("LEGACY_ON = true")
        ok, said = L.eval("function(t) return FA.ImportText(t) end")("FAT1-warrior-Arms-" + GATED + "\n" + SAMPLE)
        self.assertTrue(ok)
        self.assertEqual(said, "1 Warrior build imported. Following Arms. 1 Legacy plan imported for the account. Following Gatherer's Path.")
        # with a gear route too, and in that order
        ok, said = L.eval("function(t) return FA.ImportText(t) end")(ROUTE_CODE + " " + SAMPLE_2)
        self.assertEqual(said, "1 Warrior gear route imported. 1 Legacy plan imported for the account.")   # Second is a plan more: the one followed stays
        self.assertEqual(L.eval("FA.Legacy.Active().name"), "Gatherer's Path")

    def test_import_errors_name_the_legacy_code_pasted(self):
        imp = L.eval("function(t) return FA.ImportText(t) end")
        self.assertIn("isn't a build code", imp("nonsense")[1])
        self.assertIn("Plan 1 of that code doesn't read", imp("FAL1-71427-A-0101")[1])   # only a Legacy code: its error
        self.assertIn("newer version", imp("FAL2-71427-A-" + SAMPLE_RANKS)[1])
        self.assertIn("Build 1 of that code doesn't read", imp("FAT2-70170-warrior-A-0a0 FAL1-71427-A-0101")[1])   # both broken: the build code's error
        ok, said = imp("FAT1-warrior-Arms-0101 FAL1-71427-A-0101")   # the build reads, the plan doesn't: both said
        self.assertTrue(ok)
        self.assertIn("1 Warrior build imported.", said)
        self.assertIn("Plan 1 of that code doesn't read", said)
        self.assertEqual(L.eval("#FA.Legacy.Plans()"), 0)
        ok, said = imp("FAT1-warrior-Arms-0z " + SAMPLE)   # the plan reads, the build doesn't
        self.assertTrue(ok)
        self.assertIn("1 Legacy plan imported for the account.", said)
        self.assertIn("Build 1 of that code doesn't read", said)
        ok, said = imp("FAG1-warrior-0 " + SAMPLE)   # a broken gear route beside a good plan
        self.assertTrue(ok)
        self.assertIn("Route 1 of that code doesn't read", said)

    def test_export_puts_the_plans_in_the_box(self):
        L.run("PRINTED = ''")
        exportBtn = "for _, f in ipairs(ForeverArmouryLegacyPanel.children) do if f.kind == 'Button' and f.text == 'Export' then f.scripts.OnClick(f) end end"
        L.run(exportBtn)
        self.assertIn("No Legacy plans yet.", L.eval("PRINTED"))
        L.run("FA.ImportText('%s')" % SAMPLE)
        L.run(exportBtn)
        self.assertEqual(L.eval("ForeverArmouryImportText.text"), SAMPLE)
        self.assertIn("Every Legacy plan.", L.eval("ForeverArmouryImport.status.text"))
        # the box's own Export gives the class's builds and the account's plans, one a line
        L.run("FA.ImportText('FAT1-warrior-Arms-" + GATED + "')")
        L.run("for _, f in ipairs(ForeverArmouryImport.children) do if f.kind == 'Button' and f.text == 'Export' then f.scripts.OnClick(f) end end")
        text = L.eval("ForeverArmouryImportText.text")
        self.assertEqual(text.split("\n"), ["FAT3-0-warrior-Arms-" + GATED + "-0", SAMPLE])   # a FAT1 build is written with build 0
        self.assertIn("Every build of your class and every Legacy plan.", L.eval("ForeverArmouryImport.status.text"))

    def test_import_errors_name_the_code_pasted(self):
        imp = L.eval("function(t) return FA.ImportText(t) end")
        self.assertIn("isn't a build code", imp("nonsense")[1])
        self.assertIn("Route 1 of that code doesn't read", imp("FAG1-warrior-0")[1])
        self.assertIn("Build 1 of that code doesn't read", imp("FAT2-70170-warrior-A-0a0 FAG1-warrior-0")[1])   # both broken: the build code's error
        ok, said = imp("FAT1-warrior-Arms-0101 FAG1-warrior-0")   # the build reads, the route doesn't: both said
        self.assertTrue(ok)
        self.assertIn("1 Warrior build imported.", said)
        self.assertIn("Route 1 of that code doesn't read", said)
        ok, said = imp("FAT1-warrior-Arms-0z " + ROUTE_CODE)
        self.assertTrue(ok)
        self.assertIn("1 Warrior gear route imported.", said)
        self.assertIn("Build 1 of that code doesn't read", said)


# The game as the Ledger sees it: the clock (NOW, in seconds, for time() and GetTime()), the character and its money,
# a trade's two sides (TRADE = { who, mine = { [slot] = { name, count, id, enchant } }, theirs = { ... }, give, get }),
# and the mailbox's invoices (INVOICE[index] = { kind, item }). PAY(copper) changes the money and sends PLAYER_MONEY.
LEDGER_STUB = r"""
NOW, MONEY, WHO, REALM = 1800000000, 1000000, "Aldwyn", "Stormforge"
TRADE, INVOICE = { mine = {}, theirs = {} }, {}
function time(t) if t then return os.time(t) end return NOW end   -- with a date, that date's time, as the game's does
function GetTime() return NOW end
date = os.date
function GetMoney() return MONEY end
function UnitName(unit) if unit == "player" then return WHO end return TRADE.who end
function GetUnitName(unit) return UnitName(unit) end
function GetRealmName() return REALM end
function GetTradePlayerItemInfo(slot) local x = TRADE.mine[slot]; if not x then return nil end return x.name, "icon", x.count, 1, x.enchant, false, false, x.id end
function GetTradeTargetItemInfo(slot) local x = TRADE.theirs[slot]; if not x then return nil end return x.name, "icon", x.count, 1, true, x.enchant, x.id end
function GetPlayerTradeMoney() return TRADE.give or 0 end
function GetTargetTradeMoney() return TRADE.get or 0 end
function GetInboxInvoiceInfo(index) local x = INVOICE[index]; if not x then return nil end return x.kind, x.item, "Buyer", x.bid or 0, 0, x.deposit or 0, x.cut or 0 end
function SetSendMailMoney() end
function SendMail() end
function RepairAllItems() end
function TakeInboxMoney() end
function AutoLootMailItem() end
function PAY(copper) MONEY = MONEY + copper; EVENT("PLAYER_MONEY") end
function LEDGER_RESET()
  RESET("traits")
  NOW, MONEY, WHO, REALM = 1800000000, 1000000, "Aldwyn", "Stormforge"
  TRADE, INVOICE = { mine = {}, theirs = {} }, {}
  FA.Ledger.Reset()
  EVENT("PLAYER_ENTERING_WORLD")
end
function GOLD(i) local g = FA.db.ledger.gold; return g[i or #g] end
"""


class Ledger(unittest.TestCase):
    """Ledger.lua: a change of money named from what is going on, trades written down with their items, and the sums read back."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run("FA.Ledger.Hook()")

    def setUp(self):
        L.run("LEDGER_RESET()")

    def gold(self, i=None):
        e = L.eval("GOLD(%s)" % ("" if i is None else i))
        return (e.cat, e.amt, e.note, e.item)

    def count(self):
        return L.eval("#FA.db.ledger.gold")

    def test_money_is_written_as_the_ledger_writes_it(self):
        money = L.eval("FA.Ledger.Money")
        self.assertEqual(money(18400000), "1,840g")
        self.assertEqual(money(12345678), "1,234g 56s")
        self.assertEqual(money(434000), "43g 40s")
        self.assertEqual(money(9500), "95s")
        self.assertEqual(money(9508), "95s 8c")
        self.assertEqual(money(8), "8c")
        self.assertEqual(money(-25900), "2g 59s")
        self.assertEqual(money(0), "0c")

    def test_the_first_sight_of_a_character_writes_nothing(self):
        self.assertEqual(self.count(), 0)
        self.assertEqual(L.eval("FA.db.ledger.chars['Aldwyn-Stormforge']"), 1000000)

    def test_a_vendor_window_names_sales_and_purchases(self):
        L.run("EVENT('MERCHANT_SHOW'); PAY(1200); PAY(-300); EVENT('MERCHANT_CLOSED')")
        self.assertEqual(self.gold(1), ("vendor", 1200, None, None))
        self.assertEqual(self.gold(2), ("vendor", -300, None, None))
        self.assertEqual(L.eval("FA.Ledger.Words(GOLD(1))"), "Sold to vendors")
        self.assertEqual(L.eval("FA.Ledger.Words(GOLD(2))"), "Bought from vendors")
        L.run("PAY(-50)")
        self.assertEqual(self.gold()[0], "other")   # the window is shut

    def test_a_repair_at_a_vendor_is_a_repair(self):
        L.run("EVENT('MERCHANT_SHOW'); RepairAllItems(); PAY(-4200); PAY(-100)")
        self.assertEqual(self.gold(1), ("repair", -4200, None, None))
        self.assertEqual(self.gold(2)[0], "vendor")   # the one change, not the next

    def test_training_and_a_flight(self):
        L.run("EVENT('TRAINER_SHOW'); PAY(-18000); EVENT('TRAINER_CLOSED')")
        self.assertEqual(self.gold()[0], "training")
        L.run("EVENT('TAXIMAP_OPENED', 1); EVENT('TAXIMAP_CLOSED'); NOW = NOW + 1; PAY(-630)")   # the fare comes off as the map shuts
        self.assertEqual(self.gold(), ("flights", -630, None, None))
        L.run("NOW = NOW + 60; PAY(-10)")
        self.assertEqual(self.gold()[0], "other")

    def test_a_quest_reward(self):
        L.run("EVENT('QUEST_TURNED_IN', 4321, 900, 0); PAY(-5)")
        self.assertEqual(self.gold()[0], "other")   # no money in the reward
        L.run("EVENT('QUEST_TURNED_IN', 4321, 900, 8500); PAY(8500)")
        self.assertEqual(self.gold(), ("quests", 8500, None, None))

    def test_looted_coins_are_one_line_a_day_for_each_character(self):
        L.run("for i = 1, 5 do EVENT('CHAT_MSG_MONEY', 'You loot 3 Silver'); PAY(300) end")
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.gold(), ("loot", 1500, None, None))
        L.run("EVENT('MERCHANT_SHOW'); PAY(40); EVENT('MERCHANT_CLOSED'); EVENT('CHAT_MSG_MONEY'); PAY(200)")
        self.assertEqual(self.count(), 2)            # joined across the vendor's line
        self.assertEqual((self.gold()[1], L.eval("FA.db.ledger.gold[1].cat")), (1700, "vendor"))   # and last, as the newest
        L.run("NOW = NOW + 86400; EVENT('CHAT_MSG_MONEY'); PAY(100)")
        self.assertEqual(self.count(), 3)            # the next day has its own
        L.run("WHO = 'Bankalot'; EVENT('PLAYER_ENTERING_WORLD'); EVENT('CHAT_MSG_MONEY'); PAY(100)")
        self.assertEqual(self.count(), 4)            # and so has another character

    def test_gold_from_an_auction_letter_names_the_item(self):
        L.run("INVOICE[2] = { kind = 'seller', item = 'Arcanite Bar' }; EVENT('MAIL_SHOW'); TakeInboxMoney(2); PAY(310000)")
        self.assertEqual(self.gold(), ("auctions", 310000, "Sold", "Arcanite Bar"))
        self.assertEqual(L.eval("FA.Ledger.Words(GOLD())"), "Sold: Arcanite Bar")
        L.run("TakeInboxMoney(5); PAY(700)")          # a letter with no invoice: a friend's gold
        self.assertEqual(self.gold(), ("mail", 700, None, None))
        L.run("PAY(-30)")
        self.assertEqual(self.gold(), ("mail", -30, None, None))             # postage, gold sent or a C.O.D.: the game doesn't say
        L.run("INVOICE[1] = { kind = 'buyer', item = 'Thorium Bar' }; AutoLootMailItem(1); PAY(27500)")
        self.assertEqual(self.gold(), ("mail", 27500, None, None))           # a "buyer" invoice is an item bought: it names no gold

    def test_money_at_the_auction_house(self):
        L.run("EVENT('AUCTION_HOUSE_SHOW'); PAY(-1500); EVENT('AUCTION_HOUSE_CLOSED')")
        self.assertEqual(self.gold(), ("ahbuy", -1500, "Paid at the auction house", None))

    def test_a_trade_is_written_with_its_items_and_its_gold(self):
        L.run("""TRADE = { who = 'Brakk', give = 0, get = 120000,
          mine = { { name = 'Large Brilliant Shard', count = 4, id = 14344 }, { name = 'Greater Eternal Essence', count = 2, id = 16203 } },
          theirs = { { name = 'Thorium Bar', count = 20, id = 12359 } } }
          EVENT('TRADE_SHOW'); EVENT('TRADE_ACCEPT_UPDATE', 1, 0)""")
        L.run("EVENT('UI_INFO_MESSAGE', 1, 'Trade complete.')")
        self.assertEqual(L.eval("#FA.db.ledger.trades"), 0)    # only one side had accepted: nothing was read
        L.run("EVENT('TRADE_ACCEPT_UPDATE', 1, 1); EVENT('UI_INFO_MESSAGE', 1, 'Trade complete.'); PAY(120000)")
        t = L.eval("FA.db.ledger.trades[1]")
        self.assertEqual((t.who, t.money, t.ch), ("Brakk", 120000, "Aldwyn-Stormforge"))
        self.assertEqual(L.eval("FA.Ledger.Side(FA.db.ledger.trades[1].gave)"), "Large Brilliant Shard x4, Greater Eternal Essence x2")
        self.assertEqual(L.eval("FA.Ledger.Side(FA.db.ledger.trades[1].got)"), "Thorium Bar x20")
        self.assertEqual(L.eval("FA.db.ledger.trades[1].gave[1].id"), 14344)
        self.assertEqual(self.gold(), ("trades", 120000, "Brakk", None))
        self.assertEqual(L.eval("FA.Ledger.Words(GOLD())"), "From Brakk")

    def test_an_enchant_in_a_trade_names_the_enchant_and_the_item(self):
        L.run("""TRADE = { who = 'Ilyra', give = 0, get = 0, theirs = {},
          mine = { { name = 'Large Brilliant Shard', count = 4, id = 14344 }, [7] = { name = 'Krol Blade', count = 1, id = 2244, enchant = 'Crusader' } } }
          EVENT('TRADE_ACCEPT_UPDATE', 1, 1); EVENT('UI_INFO_MESSAGE', 1, 'Trade complete.')""")
        cast = L.eval("FA.db.ledger.trades[1].cast")
        self.assertEqual((cast.name, cast.on, cast.mine), ("Crusader", "Krol Blade", True))
        self.assertEqual(L.eval("#FA.db.ledger.trades[1].gave"), 1)   # the blade stays its owner's
        L.run("""TRADE = { who = 'Ilyra', give = 0, get = 50000, mine = {}, theirs = { [7] = { name = 'Bonecrusher', count = 1, id = 18420, enchant = 'Fiery Weapon' } } }
          EVENT('TRADE_ACCEPT_UPDATE', 1, 1); EVENT('UI_INFO_MESSAGE', 1, 'Trade complete.')""")
        cast = L.eval("FA.db.ledger.trades[2].cast")
        self.assertEqual((cast.name, cast.on, cast.mine), ("Fiery Weapon", "Bonecrusher", False))

    def test_a_trade_called_off_or_empty_writes_nothing(self):
        L.run("TRADE = { who = 'Brakk', give = 500, get = 0, mine = {}, theirs = {} }; EVENT('TRADE_ACCEPT_UPDATE', 1, 1); EVENT('TRADE_ACCEPT_UPDATE', 0, 1); EVENT('UI_INFO_MESSAGE', 1, 'Trade complete.')")
        self.assertEqual(L.eval("#FA.db.ledger.trades"), 0)
        L.run("TRADE = { who = 'Brakk', mine = {}, theirs = {} }; EVENT('TRADE_ACCEPT_UPDATE', 1, 1); EVENT('UI_INFO_MESSAGE', 1, 'Trade complete.')")
        self.assertEqual(L.eval("#FA.db.ledger.trades"), 0)

    def test_the_sums_by_category_stretch_and_character(self):
        L.run("EVENT('MERCHANT_SHOW'); PAY(5000); PAY(-2000); EVENT('MERCHANT_CLOSED'); EVENT('TRAINER_SHOW'); PAY(-10000); EVENT('TRAINER_CLOSED')")
        L.run("NOW = NOW + 10 * 86400; EVENT('QUEST_TURNED_IN', 1, 0, 30000); PAY(30000)")
        L.run("WHO = 'Bankalot'; MONEY = 70000; EVENT('PLAYER_ENTERING_WORLD'); EVENT('AUCTION_HOUSE_SHOW'); PAY(-500); EVENT('AUCTION_HOUSE_CLOSED')")
        s = L.eval("FA.Ledger.Totals()")
        self.assertEqual((s.earned, s.spent, s.net), (35000, 12500, 22500))
        self.assertEqual((s.inn.vendor, s.inn.quests, s.out.training, s.out.vendor, s.out.ahbuy), (5000, 30000, 10000, 2000, 500))
        s = L.eval("FA.Ledger.Totals(7)")
        self.assertEqual((s.earned, s.spent), (30000, 500))
        s = L.eval("FA.Ledger.Totals(7, 'Aldwyn-Stormforge')")
        self.assertEqual((s.earned, s.spent), (30000, 0))
        s = L.eval("FA.Ledger.Totals(7, nil, true)")              # the seven days before
        self.assertEqual((s.earned, s.spent), (5000, 12000))
        rows = L.eval("FA.Ledger.Rows(FA.Ledger.Totals(), 'out')")
        self.assertEqual([(rows[i].name, rows[i].amt) for i in (1, 2, 3)], [("Training", 10000), ("Bought from vendors", 2000), ("Bought at the auction house", 500)])
        self.assertEqual(L.eval("FA.Ledger.Compare(7)"), "3g 65s more than last week")   # 29,500 net beside -7,000
        self.assertEqual(L.eval("FA.Ledger.Compare(30)"), None)   # nothing in the month before
        self.assertEqual(L.eval("FA.Ledger.Compare()"), None)     # all time has no before
        self.assertEqual(L.eval("#FA.Ledger.Log()"), 5)
        self.assertEqual(L.eval("FA.Ledger.Log()[1].cat"), "ahbuy")   # newest first
        self.assertEqual(L.eval("#FA.Ledger.Log(nil, nil, 'vendor')"), 2)
        self.assertEqual(L.eval("#FA.Ledger.Log(nil, nil, nil, 'out')"), 3)
        total, rows = L.eval("FA.Ledger.OnHand()")
        self.assertEqual(total, 1023000 + 69500)
        self.assertEqual((rows[1].ch, rows[2].ch), ("Aldwyn-Stormforge", "Bankalot-Stormforge"))

    def test_less_than_the_stretch_before(self):
        L.run("EVENT('MERCHANT_SHOW'); PAY(90000); NOW = NOW + 31 * 86400; PAY(20000)")
        self.assertEqual(L.eval("FA.Ledger.Compare(30)"), "7g less than last month")
        self.assertEqual(L.eval("FA.Ledger.Compare(90)"), None)

    def test_the_oldest_lines_go_once_the_ledger_is_full(self):
        L.run("FA.Ledger.MAX = 3; EVENT('MERCHANT_SHOW'); for i = 1, 5 do PAY(i) end; FA.Ledger.MAX = 5000")
        self.assertEqual(self.count(), 3)
        self.assertEqual(self.gold(1)[1], 3)

    def test_the_part_switched_off_writes_nothing(self):
        L.run("FA.SetPart('ledger', false); EVENT('MERCHANT_SHOW'); PAY(500)")
        self.assertEqual(self.count(), 0)
        L.run("FA.SetPart('ledger', true); PAY(700)")
        self.assertEqual(self.count(), 0)                 # the first change after is where it starts again: no line for what it missed
        L.run("PAY(100)")
        self.assertEqual(self.gold()[1], 100)

    def test_a_damaged_ledger_is_filled_in(self):
        L.run("FA.db.ledger = { gold = 'x' }; FA.Ledger.Init()")
        self.assertEqual(L.eval("#FA.db.ledger.gold"), 0)
        self.assertEqual(L.eval("type(FA.db.ledger.trades)"), "table")

    def test_login_listens_for_the_ledgers_events(self):
        L.run("StaticPopupDialogs.CONFIRM_TALENT_WIPE = { OnAccept = function() end }; BAD_EVENTS = { TAXIMAP_CLOSED = true }; EVENT('PLAYER_LOGIN')")
        for e in ["PLAYER_MONEY", "MERCHANT_SHOW", "TRADE_ACCEPT_UPDATE", "UI_INFO_MESSAGE", "QUEST_TURNED_IN", "CHAT_MSG_MONEY", "MAIL_SHOW"]:
            self.assertTrue(L.eval("REGISTERED." + e), e)
        self.assertIn("The game has no event TAXIMAP_CLOSED, so the Ledger won't hear it.", L.eval("PRINTED"))

    def test_a_ledger_event_doesnt_redraw_the_talent_panel(self):
        L.run("COUNT = 0; local keep = FA.Refresh; FA.Refresh = function() COUNT = COUNT + 1 end; EVENT('MERCHANT_SHOW'); PAY(5); FLUSH(); FA.Refresh = keep")
        self.assertEqual(L.eval("COUNT"), 0)

    def test_a_stretch_of_the_calendar(self):
        L.run("EVENT('MERCHANT_SHOW'); PAY(1000); NOW = NOW + 86400; PAY(-300); NOW = NOW + 86400; PAY(5000); EVENT('MERCHANT_CLOSED')")
        L.run("FA.Ledger.Seen(12360, 100); NOW = NOW - 86400; FA.Ledger.Seen(12360, 200); NOW = NOW + 86400")
        middle = "{ from = NOW - 86400 - 10, to = NOW - 10 }"   # the second day only
        sum = L.eval("FA.Ledger.Totals(%s)" % middle)
        self.assertEqual((sum.earned, sum.spent), (0, 300))
        self.assertEqual(L.eval("#FA.Ledger.Log(%s)" % middle), 1)
        self.assertEqual(L.eval("FA.Ledger.Report('gout', 'kind', %s).total" % middle), 300)
        self.assertEqual(L.eval("FA.Ledger.Compare(%s)" % middle), "13s less than the days before")
        self.assertIsNone(L.eval("FA.Ledger.Trend(12360, { from = NOW - 10, to = NOW + 10 })"))   # one price in it: no trend
        self.assertEqual(L.eval("FA.Ledger.Trend(12360, { from = NOW - 86400 - 10, to = NOW + 10 }).pct"), -50)

    def test_gold_mailed_to_another_character_is_moved_not_spent(self):
        L.run("FA.db.ledger.chars['Bongar-Stormforge'] = 5")
        # the game sets the letter's gold, then sends it; the gold and the 30c postage go together
        L.run("EVENT('MAIL_SHOW'); FA.Ledger.SetSendMoney(450000); FA.Ledger.MailSent('bongar'); PAY(-450030); EVENT('MAIL_CLOSED')")
        self.assertEqual(self.gold(-1 + self.count()), ("transfer", -450000, "Bongar-Stormforge", None))
        self.assertEqual(self.gold(), ("mail", -30, "Postage", None))
        self.assertEqual(L.eval("FA.Ledger.Words(GOLD(#FA.db.ledger.gold - 1))"), "To Bongar")
        sum = L.eval("FA.Ledger.Totals(7)")
        self.assertEqual((sum.earned, sum.spent), (0, 30))   # the postage is spent; the gold is still the account's
        # to somebody else it is gold out, as before
        L.run("EVENT('MAIL_SHOW'); FA.Ledger.SetSendMoney(1000); FA.Ledger.MailSent('Stranger'); PAY(-1030); EVENT('MAIL_CLOSED')")
        self.assertEqual(self.gold(-1 + self.count()), ("mail", -1000, "Sent to Stranger", None))
        self.assertEqual(self.gold(), ("mail", -30, "Postage", None))
        # a letter with no gold on it is only postage
        L.run("EVENT('MAIL_SHOW'); FA.Ledger.SetSendMoney(0); FA.Ledger.MailSent('Bongar'); PAY(-30); EVENT('MAIL_CLOSED')")
        self.assertEqual(self.gold(), ("mail", -30, "Postage", None))

    def test_gold_taken_from_another_characters_letter_is_moved_not_earned(self):
        L.run("""FA.db.ledger.chars['Bongar-Stormforge'] = 5
          MAILS = { { 'Bongar', 450000 }, { 'Stranger', 2000 }, { 'Bongar-Stormforge', 100 } }
          function GetInboxHeaderInfo(i) local m = MAILS[i]; return 'icon', 'paper', m[1], 'subject', m[2], 0 end""")
        self.addCleanup(L.run, "GetInboxHeaderInfo = nil; MAILS = nil")
        L.run("EVENT('MAIL_SHOW'); TakeInboxMoney(1); PAY(450000)")
        self.assertEqual(self.gold(), ("transfer", 450000, "Bongar-Stormforge", None))
        self.assertEqual(L.eval("FA.Ledger.Words(GOLD())"), "From Bongar")
        L.run("FA.Ledger.MailTaken(2); PAY(2000)")
        self.assertEqual(self.gold(), ("mail", 2000, "From Stranger", None))
        L.run("FA.Ledger.MailTaken(3); PAY(100); EVENT('MAIL_CLOSED')")   # a name with its realm
        self.assertEqual(self.gold()[0], "transfer")
        self.assertEqual(L.eval("FA.Ledger.Totals(7).earned"), 2000)
        self.assertEqual(L.eval("FA.Ledger.Daily(1)[1].net"), 2000)
        self.assertEqual(L.eval("FA.Ledger.Report('gin', 'cat', 7).total"), 2000)

    def test_gold_mailed_between_characters_before_is_put_right_once(self):
        L.run("""local g = FA.db.ledger.gold
          for i = #g, 1, -1 do g[i] = nil end
          g[1] = { t = NOW - 7200, ch = 'Ugnar', cat = 'mail', amt = -450030 }
          g[2] = { t = NOW - 3600, ch = 'Maltheus', cat = 'mail', amt = -60 }
          g[3] = { t = NOW - 1800, ch = 'Latoosha', cat = 'mail', amt = 450000 }
          g[4] = { t = NOW - 900, ch = 'Latoosha', cat = 'mail', amt = 50088 }
          FA.db.ledger.moved = nil; FA.Ledger.Init()""")
        rows = [L.eval("FA.db.ledger.gold[%d]" % i) for i in range(1, 6)]
        self.assertEqual([(r.ch, r.cat, r.amt, r.note) for r in rows], [
            ("Ugnar", "transfer", -450000, "Latoosha"), ("Ugnar", "mail", -30, "Postage"), ("Maltheus", "mail", -60, None),
            ("Latoosha", "transfer", 450000, "Ugnar"), ("Latoosha", "mail", 50088, None)])
        L.run("FA.db.ledger.gold[5].cat = 'mail'; FA.db.ledger.gold[6] = { t = NOW, ch = 'Ugnar', cat = 'mail', amt = -50118 }; FA.Ledger.Init()")
        self.assertEqual(L.eval("FA.db.ledger.gold[6].cat"), "mail")   # once: lines written since are left as they are

    def test_gold_that_waits_for_the_games_accept_is_still_moved(self):
        L.run("FA.db.ledger.chars['Bongar-Stormforge'] = 5")
        # the game warns first and the gold goes when Accept is clicked, long after the letter was sent: no addon hears the click
        L.run("EVENT('MAIL_SHOW'); SetSendMailMoney(980000); SendMail('Bongar'); NOW = NOW + 40; PAY(-980030); EVENT('MAIL_CLOSED')")
        self.assertEqual(self.gold(-1 + self.count()), ("transfer", -980000, "Bongar-Stormforge", None))
        self.assertEqual(self.gold(), ("mail", -30, "Postage", None))
        # one that didn't go leaves the next gold alone
        L.run("EVENT('MAIL_SHOW'); SetSendMailMoney(980000); SendMail('Bongar'); EVENT('MAIL_FAILED'); PAY(-980030)")
        self.assertEqual(self.gold()[0], "mail")
        L.run("""MAILS = { { 'Bongar', 980000 }, { 'Stranger', 2000 } }
          function GetInboxHeaderInfo(i) local m = MAILS[i]; return 'icon', 'paper', m[1], 'subject', m[2], 0 end""")
        self.addCleanup(L.run, "GetInboxHeaderInfo = nil; MAILS = nil")
        L.run("EVENT('MAIL_SHOW'); TakeInboxMoney(1); NOW = NOW + 40; PAY(980000); EVENT('MAIL_CLOSED')")
        self.assertEqual(self.gold(), ("transfer", 980000, "Bongar-Stormforge", None))

    def test_a_character_is_known_by_the_surname_the_mailbox_gives(self):
        # the game gives no realm's name here: characters are kept as "Ugnar", and the mailbox writes "Ugnar Smashface"
        L.run("""KEEP = GetRealmName; function GetRealmName() return '' end; WHO = 'Latoosha'
          FA.db.ledger.chars = { Ugnar = 5, Yerth = 5 }; FA.db.ledger.sur = { Ugnar = 'Smashface' }; EVENT('PLAYER_ENTERING_WORLD')""")
        self.addCleanup(L.run, "GetRealmName = KEEP; GetInboxHeaderInfo = nil")
        own = L.eval("FA.Ledger.Own")
        for name in ("Ugnar", "ugnar", "Ugnar Smashface", "Ugnar-Smashface", "ugnar smashface"): self.assertEqual(own(name), "Ugnar", name)
        self.assertIsNone(own("Ugnar Stranger"))
        self.assertEqual(own("Yerth Furyclaw"), "Yerth")   # its surname not learned yet
        for name in ("", "Ugna", "Smashface", None): self.assertIsNone(own(name))
        L.run("function GetInboxHeaderInfo(i) return 'icon', 'paper', 'Ugnar Smashface', 'gold', 2500000, 0 end")
        L.run("EVENT('MAIL_SHOW'); TakeInboxMoney(1); PAY(2500000); SetSendMailMoney(50000); SendMail('Yerth Furyclaw'); PAY(-50030)")
        self.assertEqual(self.gold(1), ("transfer", 2500000, "Ugnar", None))
        self.assertEqual(self.gold(2), ("transfer", -50000, "Yerth", None))
        sum = L.eval("FA.Ledger.Totals(7)")
        self.assertEqual((sum.earned, sum.spent), (0, 30))

    def test_gold_sent_to_a_character_not_seen_yet_is_moved_once_it_is(self):
        L.run("EVENT('MAIL_SHOW'); SetSendMailMoney(70000); SendMail('Bankalot'); PAY(-70030)")
        self.assertEqual(self.gold(1), ("mail", -70000, "Sent to Bankalot", None))
        L.run("WHO = 'Bankalot'; EVENT('PLAYER_ENTERING_WORLD')")
        self.assertEqual(self.gold(1), ("transfer", -70000, "Bankalot-Stormforge", None))

    def test_a_mailbox_whose_closing_was_never_told_is_not_open(self):
        L.run("""Enum = Enum or {}; KEEP = Enum.PlayerInteractionType; Enum.PlayerInteractionType = { Merchant = 5, MailInfo = 17 }
          AT = 17; C_PlayerInteractionManager = { IsInteractingWithNpcOfType = function(k) return AT == k end }""")
        self.addCleanup(L.run, "Enum.PlayerInteractionType = KEEP; C_PlayerInteractionManager = nil")
        L.run("EVENT('MAIL_SHOW'); PAY(-30); AT = nil; PAY(57)")
        self.assertEqual([self.gold(1)[0], self.gold(2)[0]], ["mail", "other"])
        L.run("AT = 17; EVENT('MAIL_SHOW'); EVENT('PLAYER_INTERACTION_MANAGER_FRAME_HIDE', 17); PAY(58)")
        self.assertEqual(self.gold()[0], "other")
        L.run("C_PlayerInteractionManager = nil; EVENT('MAIL_SHOW'); EVENT('PLAYER_ENTERING_WORLD'); PAY(59)")
        self.assertEqual(self.gold()[0], "other")
        L.run("EVENT('MAIL_SHOW'); EVENT('MERCHANT_SHOW'); EVENT('MERCHANT_CLOSED'); PAY(60)")   # one window at a time
        self.assertEqual(self.gold()[0], "other")

    def test_coins_and_rewards_told_of_after_their_money(self):
        L.run("PAY(145); EVENT('CHAT_MSG_MONEY', 'You loot 1 Silver, 45 Copper'); PAY(30); EVENT('CHAT_MSG_MONEY', 'You loot 30 Copper')")
        self.assertEqual((self.count(), self.gold()), (1, ("loot", 175, None, None)))
        L.run("PAY(1000); EVENT('QUEST_TURNED_IN', 1, 0, 1000)")
        self.assertEqual(self.gold(), ("quests", 1000, None, None))
        # two quests at once, told before and told after
        L.run("EVENT('QUEST_TURNED_IN', 1, 0, 1000); EVENT('QUEST_TURNED_IN', 2, 0, 750); PAY(750); PAY(1000)")
        L.run("EVENT('QUEST_TURNED_IN', 1, 0, 1000); EVENT('QUEST_TURNED_IN', 2, 0, 750); PAY(1750)")
        L.run("PAY(1750); EVENT('QUEST_TURNED_IN', 1, 0, 1000); EVENT('QUEST_TURNED_IN', 2, 0, 750)")
        s = L.eval("FA.Ledger.Totals()")
        self.assertEqual((s.inn.quests, s.inn.other, s.earned), (1000 + 3 * 1750, None, 175 + 1000 + 3 * 1750))
        # a message that comes late never takes a vendor's gold
        L.run("EVENT('MERCHANT_SHOW'); PAY(500); EVENT('CHAT_MSG_MONEY', 'You loot 5 Silver'); PAY(700); EVENT('MERCHANT_CLOSED')")
        self.assertEqual(L.eval("FA.Ledger.Totals().inn.vendor"), 1200)

    def test_letters_opened_all_at_once_keep_their_sales(self):
        L.run("""INVOICE[1] = { kind = 'seller', item = 'Grilled Squid', bid = 10000, deposit = 100, cut = 500 }
          INVOICE[2] = { kind = 'seller', item = 'Wizard Oil', bid = 20000, cut = 1000 }
          EVENT('MAIL_SHOW'); TakeInboxMoney(1); TakeInboxMoney(2); PAY(9600); PAY(19000); TakeInboxMoney(1); TakeInboxMoney(2); PAY(28600)""")
        self.assertEqual([self.gold(i) for i in range(1, 5)], [("auctions", 9600, "Sold", "Grilled Squid"), ("auctions", 19000, "Sold", "Wizard Oil")] * 2)

    def test_a_cod_paid_names_who_it_was_to(self):
        L.run("function GetInboxHeaderInfo(i) return 'icon', 'paper', 'Brakk', 'shards', 0, 30000 end; EVENT('MAIL_SHOW'); FA.Ledger.MailTaken(1); PAY(-30000)")
        self.addCleanup(L.run, "GetInboxHeaderInfo = nil")
        self.assertEqual(self.gold(), ("mail", -30000, "C.O.D. to Brakk", None))

    def test_deposits_paid_quickly_are_not_purchases(self):
        L.run("EVENT('AUCTION_HOUSE_SHOW'); PAY(-200); PAY(-300); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 1); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 2)")
        L.run("EVENT('AUCTION_HOUSE_AUCTION_CREATED', 3); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 4); PAY(-400); PAY(-500); NOW = NOW + 5; PAY(-9000)")
        self.assertEqual([self.gold(i)[:3] for i in range(1, 6)], [("auctions", -n, "Deposit") for n in (200, 300, 400, 500)] + [("ahbuy", -9000, "Paid at the auction house")])

    def test_what_earlier_builds_wrote_wrongly_is_put_right_once(self):
        L.run("""local g = FA.db.ledger.gold
          local function line(t, ch, cat, amt, note) g[#g + 1] = { t = NOW - 20000 + t, ch = ch, cat = cat, amt = amt, note = note } end
          line(0, 'Ugnar', 'mail', -2500030); line(40, 'Latoosha', 'mail', 2500000)
          line(100, 'Latoosha', 'mail', 57); line(130, 'Latoosha', 'other', 43); line(160, 'Latoosha', 'mail', -360); line(170, 'Fusili', 'mail', 330)
          line(300, 'Latoosha', 'quests', 750); line(301, 'Latoosha', 'mail', 750)
          line(400, 'Ugnar', 'auctions', 8000, 'Sold'); line(401, 'Ugnar', 'mail', 57762)
          line(500, 'Ugnar', 'ahbuy', -200, 'Paid at the auction house'); line(600, 'Ugnar', 'mail', -10000)
          FA.db.ledger.auctions[1] = { t = NOW - 20000 + 501, ch = 'Ugnar', name = 'Grilled Squid', id = 1, a = 1, qty = 1, price = 5, checks = 0, under = 0 }
          FA.db.ledger.moved, FA.db.ledger.moved2, FA.db.ledger.moved3 = true, true, nil; FA.Ledger.Init()""")
        def rows(): return [(r.ch, r.cat, r.amt, r.note) for r in (self_gold(i) for i in range(1, self.count() + 1))]
        self_gold = lambda i: L.eval("FA.db.ledger.gold[%d]" % i)
        want = [("Ugnar", "transfer", -2500000, "Latoosha"), ("Ugnar", "mail", -30, "Postage"), ("Latoosha", "transfer", 2500000, "Ugnar"),
            ("Latoosha", "loot", 100, None), ("Latoosha", "mail", -360, None), ("Fusili", "loot", 330, None),
            ("Latoosha", "quests", 750, None), ("Latoosha", "quests", 750, None), ("Ugnar", "auctions", 8000, "Sold"), ("Ugnar", "auctions", 57762, "Sold"),
            ("Ugnar", "auctions", -200, "Deposit"), ("Ugnar", "mail", -10000, None)]
        self.assertEqual(rows(), want)
        self.assertEqual(L.eval("FA.db.ledger.auctions[1].dep"), 200)
        L.run("FA.Ledger.Init()")
        self.assertEqual(rows(), want)

    def test_gold_the_accept_hid_before_is_put_right_once_and_buys_kept_apart(self):
        L.run("""local g = FA.db.ledger.gold
          for i = #g, 1, -1 do g[i] = nil end
          g[1] = { t = NOW - 7200, ch = 'Ugnar', cat = 'mail', amt = -980030 }
          g[2] = { t = NOW - 7000, ch = 'Latoosha', cat = 'mail', amt = -180 }
          g[3] = { t = NOW - 6000, ch = 'Ugnar', cat = 'mail', amt = -30, note = 'Postage' }
          g[4] = { t = NOW - 3600, ch = 'Fusili', cat = 'mail', amt = 84 }
          g[5] = { t = NOW - 1800, ch = 'Latoosha', cat = 'mail', amt = 980000 }
          g[6] = { t = NOW - 900, ch = 'Latoosha', cat = 'auctions', amt = -15096, note = 'Paid at the auction house' }
          g[7] = { t = NOW - 800, ch = 'Ugnar', cat = 'auctions', amt = -160, note = 'Deposit' }
          FA.db.ledger.moved, FA.db.ledger.moved2, FA.db.ledger.buys = true, nil, nil; FA.Ledger.Init()""")
        rows = [L.eval("FA.db.ledger.gold[%d]" % i) for i in range(1, 9)]
        self.assertEqual([(r.ch, r.cat, r.amt, r.note) for r in rows], [
            ("Ugnar", "transfer", -980000, "Latoosha"), ("Ugnar", "mail", -30, "Postage"), ("Latoosha", "mail", -180, None),
            ("Ugnar", "mail", -30, "Postage"), ("Fusili", "mail", 84, None), ("Latoosha", "transfer", 980000, "Ugnar"),
            ("Latoosha", "ahbuy", -15096, "Paid at the auction house"), ("Ugnar", "auctions", -160, "Deposit")])
        L.run("FA.db.ledger.gold[9] = { t = NOW, ch = 'Ugnar', cat = 'mail', amt = -50030 }; FA.db.ledger.gold[10] = { t = NOW, ch = 'Fusili', cat = 'mail', amt = 50000 }; FA.Ledger.Init()")
        self.assertEqual(L.eval("FA.db.ledger.gold[10].cat"), "mail")   # once


class UILedger(unittest.TestCase):
    """LedgerUI.lua against the mock of the frame API: each page's rows, the columns they stand in, and the window's controls."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        if not L.eval("UIParent ~= nil"):
            L.run(UI_STUB)
        L.run("""
          local f = assert(io.open(ROOT .. '/LedgerUI.lua', 'rb')); local src = f:read('*a'); f:close()
          assert((loadstring or load)(src, '@LedgerUI.lua'))('ForeverArmoury', FA)
        """)

    def setUp(self):
        L.run("LEDGER_RESET(); if ForeverArmouryLedger then ForeverArmouryLedger:Hide() end")
        L.run("EVENT('MERCHANT_SHOW'); PAY(50000); PAY(-20000); EVENT('MERCHANT_CLOSED'); EVENT('TRAINER_SHOW'); PAY(-10000); EVENT('TRAINER_CLOSED')")

    def rows(self, tab):
        rows = L.eval("FA.LedgerRows('%s')" % tab)
        return [rows[i] for i in range(1, len(rows) + 1)]

    def test_the_gold_page(self):
        rows = self.rows("gold")
        self.assertEqual([(r.left, r.right) for r in rows[1:]], [("Training", "-1g"), ("Bought from vendors", "-2g"), ("Sold to vendors", "+5g")])
        self.assertIn("Aldwyn", rows[1].sub)
        L.run("NOW = NOW + 40 * 86400")
        self.assertEqual(self.rows("gold")[1].left, "Nothing in the last 30 days.")

    def test_the_trades_page(self):
        self.assertEqual(self.rows("trades")[0].left, "No trades in the last 30 days.")
        L.run("""C_Item = { GetItemIconByID = function(id) return 'icon' .. id end }
          TRADE = { who = 'Ilyra', give = 250000, get = 0, theirs = { { name = 'Thorium Bar', count = 20, id = 12359 } },
          mine = { { name = 'Large Brilliant Shard', count = 4, id = 14344 }, [7] = { name = 'Krol Blade', count = 1, id = 2244, enchant = 'Crusader' } } }
          EVENT('TRADE_ACCEPT_UPDATE', 1, 1); EVENT('UI_INFO_MESSAGE', 1, 'Trade complete.'); PAY(-250000)""")
        rows = self.rows("trades")
        self.assertTrue(rows[0].left.startswith("Ilyra  "))
        self.assertEqual(rows[0].right, "-25g")
        self.assertEqual([(r.left, r.right, r.icon, r.sub) for r in rows[1:]], [
            ("Large Brilliant Shard x4", "You gave", "icon14344", None), ("Thorium Bar x20", "You got", "icon12359", None),
            ("Crusader", "You got", None, "cast on your Krol Blade")])
        self.assertEqual(self.rows("gold")[1].left, "To Ilyra")

    def test_the_window_opens_draws_and_closes(self):
        L.run("FA.ToggleLedger()")
        self.assertTrue(L.eval("ForeverArmouryLedger.shown"))
        self.assertEqual(L.eval("#ForeverArmouryLedger.shownMods"), 7)
        self.assertEqual(L.eval("ForeverArmouryLedger.mods[1].rows[1].big.text"), "102g")   # gold on hand, first
        self.assertEqual(L.eval("ForeverArmouryLedger.who.label.text"), "All characters")
        L.run("ForeverArmouryLedger.tabs[2].scripts.OnClick()")
        self.assertEqual(L.eval("FA.db.ledger.win.tab"), "gold")
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[2].left.text"), "Training")
        self.assertFalse(L.eval("ForeverArmouryLedger.mods[1].shown"))             # the Overview's modules are put away
        L.run("PAY(-100)")                                                           # a change while it is open is drawn
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[2].left.text"), "Other")
        # the bar's two lines: neither meets itself at the window's least width (680)
        self.assertLessEqual(L.eval("ForeverArmouryLedger.barFit"), 680)
        self.assertEqual((L.eval("ForeverArmouryLedger.tabs[1].points[1][3]"), L.eval("ForeverArmouryLedger.close.points[1][1]")), (-8, "TOPRIGHT"))
        self.assertEqual((L.eval("ForeverArmouryLedger.who.points[1][3]"), L.eval("ForeverArmouryLedger.periods[1].points[1][3]")), (-36, -36))
        self.assertEqual([L.eval("ForeverArmouryLedger.periods[%d].key" % i) for i in range(1, 7)], [1, 7, 30, 90, 0, -1])
        # the custom days after Custom: two days with their arrows, and "to"
        self.assertLessEqual(L.eval("ForeverArmouryLedger.range.points[1][2]") + 2 * (3 * 4 + 2 * 10.4 + 42.4) + 20, 680 - 18)
        # the character: a list drops from the word, a click picks and shuts it
        self.assertFalse(L.eval("ForeverArmouryLedger.menu.shown"))
        L.run("ForeverArmouryLedger.who.scripts.OnClick()")
        self.assertEqual((L.eval("ForeverArmouryLedger.menu.shown"), L.eval("ForeverArmouryLedger.menu.count")), (True, 2))
        self.assertEqual([L.eval("ForeverArmouryLedger.menu.words[%d].label.text" % i) for i in (1, 2)], ["All characters", "Aldwyn"])
        L.run("ForeverArmouryLedger.menu.words[2].scripts.OnClick()")
        self.assertEqual((L.eval("ForeverArmouryLedger.who.label.text"), L.eval("ForeverArmouryLedger.menu.shown")), ("Aldwyn", False))
        L.run("ForeverArmouryLedger.who.scripts.OnClick(); ForeverArmouryLedger.menu.words[1].scripts.OnClick()")
        self.assertEqual(L.eval("ForeverArmouryLedger.who.label.text"), "All characters")
        L.run("ForeverArmouryLedger.who.scripts.OnClick(); ForeverArmouryLedger.who.scripts.OnClick()")
        self.assertFalse(L.eval("ForeverArmouryLedger.menu.shown"))                # its word again shuts it
        L.run("ForeverArmouryLedger.who.scripts.OnClick(); ForeverArmouryLedger.tabs[2].scripts.OnClick()")
        self.assertFalse(L.eval("ForeverArmouryLedger.menu.shown"))                # and so does anything else
        L.run("ForeverArmouryLedger.fade.scripts.OnValueChanged(nil, 0.1)")
        self.assertEqual((L.eval("FA.db.ledger.win.alpha"), L.eval("ForeverArmouryLedger.alpha")), (0.25, 0.25))   # never faded out of sight
        L.run("ForeverArmouryLedger.scripts.OnSizeChanged(nil, 300, 900)")
        self.assertEqual((L.eval("FA.db.ledger.win.w"), L.eval("FA.db.ledger.win.h")), (680, 900))
        L.run("FA.ToggleLedger()")
        self.assertFalse(L.eval("ForeverArmouryLedger.shown"))

    def test_the_part_switched_off_puts_the_window_away(self):
        L.run("FA.ToggleLedger(); FA.SetPart('ledger', false)")
        self.assertFalse(L.eval("ForeverArmouryLedger.shown"))
        L.run("FA.SetPart('ledger', true); SlashCmdList.FOREVERARMOURY('ledger')")
        self.assertTrue(L.eval("ForeverArmouryLedger.shown"))
        L.run("SlashCmdList.FOREVERARMOURY('ledger off')")
        self.assertIn("Ledger off.", L.eval("PRINTED"))


# The auction house as the Ledger sees it: OWNED is the character's auctions as the game lists them (UP adds one, LIST
# sends the list), RESULTS[item id] a search's answer, and INVOICE a letter's bid, deposit and cut.
AUCTION_STUB = r"""
OWNED, RESULTS, FULL = {}, {}, true
C_AuctionHouse = {
  GetNumOwnedAuctions = function() return #OWNED end,
  GetOwnedAuctionInfo = function(i) return OWNED[i] end,
  HasFullOwnedAuctionResults = function() return FULL end,
  PostItem = function() end, PostCommodity = function() end,
  GetNumCommoditySearchResults = function(id) return #(RESULTS[id] or {}) end,
  GetCommoditySearchResultInfo = function(id, i) return RESULTS[id][i] end,
  GetNumItemSearchResults = function(key) return #(RESULTS[key.itemID] or {}) end,
  GetItemSearchResultInfo = function(key, i) return RESULTS[key.itemID][i] end,
}
function GetInboxInvoiceInfo(index) local x = INVOICE[index]; if not x then return nil end return x.kind, x.item, "Buyer", x.bid or 0, x.bid or 0, x.deposit or 0, x.cut or 0 end
function UP(auctionID, itemID, name, price, quantity, left)
  OWNED[#OWNED + 1] = { auctionID = auctionID, itemKey = { itemID = itemID }, itemLink = "|cffffffff|Hitem:" .. itemID .. "|h[" .. name .. "]|h|r",
    status = 0, quantity = quantity or 1, buyoutAmount = price, timeLeftSeconds = left or 86400 }
end
function DOWN(auctionID) for i, o in ipairs(OWNED) do if o.auctionID == auctionID then table.remove(OWNED, i); return end end end
function LIST() EVENT("OWNED_AUCTIONS_UPDATED") end
function AUC(i) local a = FA.db.ledger.auctions; return a[i or #a] end
function AUCTION_RESET() LEDGER_RESET(); OWNED, RESULTS, FULL = {}, {}, true; EVENT("AUCTION_HOUSE_SHOW") end
"""


class LedgerAuctions(unittest.TestCase):
    """Ledger.lua's auctions: posted, sold, run out and cancelled from the game's list of them, the deposit, the checks for an undercut and the prices seen."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)
        L.run("FA.Ledger.Hook()")

    def setUp(self):
        L.run("AUCTION_RESET()")

    def test_a_guessed_ending_is_taken_back_when_the_auction_is_listed_again(self):
        # another auction house's list, or one that came empty: the auctions look gone, and are back in the next list
        L.run("UP(1, 12360, 'Arcanite Bar', 310000); UP(2, 12359, 'Thorium Bar', 27500, 20); LIST()")
        L.run("KEPT = OWNED; OWNED = {}; LIST()")
        self.assertEqual((L.eval("AUC(1).out"), L.eval("AUC(1).guess"), L.eval("FA.Ledger.LiveSum().up")), ("sold", True, 0))
        L.run("OWNED = KEPT; LIST()")
        self.assertEqual((L.eval("AUC(1).out"), L.eval("AUC(1).done"), L.eval("AUC(1).guess"), L.eval("FA.Ledger.LiveSum().up"), L.eval("#FA.db.ledger.auctions")), (None, None, None, 2, 2))
        # one the game itself said was sold, or whose letter came, is not taken back
        L.run("OWNED[1].status = 1; LIST(); OWNED[1].status = 0; LIST()")
        self.assertEqual((L.eval("AUC(1).out"), L.eval("AUC(1).guess")), ("sold", None))

    def test_an_items_row_is_priced_as_it_stands_and_cheapest_waits_for_an_answer(self):
        # five like auctions at 85g each in one row: 85g each, not 17g
        L.run("UP(103, 2244, 'Krol Blade', 900000); LIST(); RESULTS[2244] = { { buyoutAmount = 850000, quantity = 5, containsOwnerItem = false } }")
        self.assertEqual(L.eval("FA.Ledger.Standing(AUC())"), None)
        L.run("AUC().ck = NOW")                                                    # asked, no answer yet: still not known
        self.assertEqual(L.eval("FA.Ledger.Standing(AUC())"), None)
        L.run("EVENT('ITEM_SEARCH_RESULTS_UPDATED', { itemID = 2244 })")
        self.assertEqual((L.eval("AUC().low"), L.eval("select(2, FA.Ledger.Standing(AUC()))")), (850000, 50000))
        L.run("RESULTS[2244] = {}; EVENT('ITEM_SEARCH_RESULTS_UPDATED', { itemID = 2244 })")
        self.assertEqual(L.eval("(FA.Ledger.Standing(AUC()))"), "undercut")           # nothing at all, with the character's own up: no answer
        L.run("RESULTS[2244] = { { buyoutAmount = 900000, quantity = 1, containsOwnerItem = true, totalNumberOfOwners = 1 } }; EVENT('ITEM_SEARCH_RESULTS_UPDATED', { itemID = 2244 })")
        self.assertEqual(L.eval("FA.Ledger.Standing(AUC())"), "cheapest")

    def test_switched_off_the_windows_are_still_followed_and_the_checks_stop(self):
        L.run("SENT = {}; C_AuctionHouse.SendSearchQuery = function(key) SENT[#SENT + 1] = key.itemID end; UP(1, 12360, 'Arcanite Bar', 310000); LIST()")
        L.run("FA.SetPart('ledger', false); EVENT('AUCTION_HOUSE_CLOSED'); EVENT('MERCHANT_SHOW'); EVENT('MERCHANT_CLOSED'); FLUSH(); FLUSH()")
        self.assertEqual(L.eval("#SENT"), 0)                                         # the house closed while off: no search after
        L.run("FA.SetPart('ledger', true); EVENT('PLAYER_MONEY'); PAY(-500)")
        self.assertEqual(L.eval("GOLD().cat"), "other")                              # not "vendor": the vendor's window closed while off
        L.run("FA.SetPart('ledger', false); EVENT('MAIL_SHOW'); FA.SetPart('ledger', true); EVENT('PLAYER_MONEY'); PAY(700)")
        self.assertEqual(L.eval("GOLD().cat"), "mail")                               # and one opened while off is known
        L.run("EVENT('MAIL_CLOSED'); C_AuctionHouse.SendSearchQuery = nil; FA.Ledger.Reset(); FLUSH()")

    def test_no_search_of_its_own_while_a_list_of_the_games_is_up(self):
        L.run("SENT = {}; C_AuctionHouse.SendSearchQuery = function(key) SENT[#SENT + 1] = key.itemID end; UP(1, 12360, 'Arcanite Bar', 310000); LIST()")
        L.run("local shown = { IsShown = function() return true end }; AuctionHouseFrame = { CommoditiesBuyFrame = shown }; ForeverArmouryLedgerTabPage = nil")
        self.assertFalse(L.eval("FA.Ledger.Quiet()"))
        L.run("FLUSH(); FLUSH()")
        self.assertEqual(L.eval("#SENT"), 0)
        L.run("ForeverArmouryLedgerTabPage = { IsShown = function() return true end }")   # the Ledger's page is over it
        self.assertTrue(L.eval("FA.Ledger.Quiet()"))
        L.run("ForeverArmouryLedgerTabPage = nil; AuctionHouseFrame.CommoditiesBuyFrame = { IsShown = function() return false end }; FLUSH(); FLUSH()")
        self.assertEqual(list(L.eval("SENT").values()), [12360])
        L.run("AuctionHouseFrame = nil")
        self.assertTrue(L.eval("FA.Ledger.Quiet()"))
        L.run("C_AuctionHouse.SendSearchQuery = nil; FA.Ledger.Reset(); FLUSH()")

    def test_the_list_is_kept_to_a_size_and_an_auction_that_is_up_is_never_lost(self):
        L.run("UP(1, 12360, 'Arcanite Bar', 310000); LIST(); WAS_MAX = FA.Ledger.MAX_AUCTIONS; FA.Ledger.MAX_AUCTIONS = 20")
        L.run("for i = 2, 40 do OWNED = { OWNED[1] }; UP(i, 12359, 'Thorium Bar', 27500, 20); LIST(); EVENT('AUCTION_CANCELED', i) end")
        self.assertEqual((L.eval("#FA.db.ledger.auctions"), L.eval("AUC(1).a"), L.eval("AUC(1).out")), (20, 1, None))
        L.run("OWNED = { OWNED[1] }; LIST()")                                        # found again, however far back: not written twice
        self.assertEqual((L.eval("#FA.db.ledger.auctions"), L.eval("FA.Ledger.LiveSum().up")), (20, 1))
        L.run("FA.Ledger.MAX_AUCTIONS = WAS_MAX")

    def test_a_damaged_save_is_put_right_on_load(self):
        L.run("UP(1, 12360, 'Arcanite Bar', 310000); LIST(); PAY(-5)")
        L.run("local d = FA.db.ledger; table.insert(d.auctions, 1, 'x'); d.auctions[#d.auctions + 1] = { t = 1 }; table.insert(d.gold, 1, 7); d.gold[#d.gold + 1] = { t = 'x', amt = 1, cat = 'loot' }; d.trades[1] = { t = 5 }; d.prices[1] = 'x'; d.prices[2] = { [NOW / 86400 - NOW / 86400 % 1] = 'y' }")
        L.run("FA.Ledger.Init()")
        self.assertEqual((L.eval("#FA.db.ledger.auctions"), L.eval("AUC().a"), L.eval("#FA.db.ledger.gold"), L.eval("#FA.db.ledger.trades"), L.eval("FA.db.ledger.prices[1]"), L.eval("FA.db.ledger.prices[2]")), (1, 1, 1, 0, None, None))

    def test_a_check_answers_for_its_own_suffix_and_a_letter_for_its_own_price(self):
        L.run("UP(1, 9999, 'Sage Robe of the Eagle', 50000); OWNED[1].itemKey.itemSuffix = 5; UP(2, 9999, 'Sage Robe of the Monkey', 90000); OWNED[2].itemKey.itemSuffix = 7; LIST()")
        L.run("WAS_N, WAS_I = C_AuctionHouse.GetNumItemSearchResults, C_AuctionHouse.GetItemSearchResultInfo; C_AuctionHouse.GetNumItemSearchResults = function() return 1 end; C_AuctionHouse.GetItemSearchResultInfo = function() return { buyoutAmount = 40000, quantity = 1 } end; EVENT('ITEM_SEARCH_RESULTS_UPDATED', { itemID = 9999, itemSuffix = 5 })")
        self.assertEqual((L.eval("AUC(1).low"), L.eval("AUC(2).low"), L.eval("AUC(2).checks")), (40000, None, 0))
        L.run("C_AuctionHouse.GetNumItemSearchResults, C_AuctionHouse.GetItemSearchResultInfo = WAS_N, WAS_I")
        # two sales of one name: the letter for 31g settles the 31g one, not the newer
        L.run("AUCTION_RESET(); UP(3, 12360, 'Arcanite Bar', 310000); UP(4, 12360, 'Arcanite Bar', 330000); LIST(); OWNED[1].status = 1; OWNED[2].status = 1; LIST()")
        L.run("INVOICE[1] = { kind = 'seller', item = 'Arcanite Bar', bid = 310000, cut = 15500 }; EVENT('MAIL_SHOW'); TakeInboxMoney(1); EVENT('MAIL_CLOSED')")
        self.assertEqual((L.eval("AUC(1).got"), L.eval("AUC(2).got")), (310000 + 0 - 15500, None))

    def test_a_deposit_waits_only_a_moment_for_its_auction(self):
        L.run("UP(1, 12360, 'Arcanite Bar', 310000); LIST(); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 1); NOW = NOW + 60; C_AuctionHouse.PostItem = C_AuctionHouse.PostItem or function() end")
        L.run("UP(2, 12359, 'Thorium Bar', 27500, 20); C_AuctionHouse.PostItem(); PAY(-900); LIST()")
        self.assertEqual((L.eval("AUC(1).dep"), L.eval("AUC(2).dep")), (None, 900))   # the minute-old auction didn't take the new one's deposit

    def test_gone_from_the_list_earns_nothing_until_a_letter_says_sold(self):
        L.run("UP(1, 13933, 'Lobster Stew', 1795, 726); LIST(); NOW = NOW + 3600; DOWN(1); LIST()")
        self.assertEqual((L.eval("AUC().out"), L.eval("AUC().guess"), L.eval("FA.Ledger.AuctionSum(7).earned"), L.eval("FA.Ledger.Items(7)[1].earned")), ("sold", True, 0, 0))
        L.run("EVENT('AUCTION_HOUSE_CLOSED'); EVENT('MAIL_SHOW'); INVOICE[1] = { kind = 'seller', item = 'Lobster Stew', bid = 26925, cut = 1346 }; TakeInboxMoney(1); EVENT('MAIL_CLOSED')")
        self.assertEqual((L.eval("AUC().guess"), L.eval("FA.Ledger.AuctionSum(7).earned")), (None, 25579))

    def test_a_stack_cancelled_and_put_up_again_is_not_a_sale(self):
        # asked of the game: cancelled, whatever the list says after
        L.run("UP(1, 13933, 'Lobster Stew', 1795, 726); LIST(); FA.Ledger.CancelAsked(1); DOWN(1); LIST()")
        self.assertEqual((L.eval("AUC(1).out"), L.eval("AUC(1).guess")), ("cancelled", None))
        # not seen being asked (the list came after): gone, and the same item up again within minutes
        L.run("UP(2, 13933, 'Lobster Stew', 1750, 711); LIST(); NOW = NOW + 3600; DOWN(2); LIST()")
        self.assertEqual(L.eval("AUC(2).out"), "sold")
        L.run("NOW = NOW + 60; UP(3, 13933, 'Lobster Stew', 1700, 711); LIST()")
        self.assertEqual((L.eval("AUC(2).out"), L.eval("AUC(3).out"), L.eval("FA.Ledger.AuctionSum(7).earned"), L.eval("FA.Ledger.AuctionSum(7).cancelled")), ("cancelled", None, 0, 2))
        # a letter for part of the stack that is up: its gold is the stack's, which stays up
        L.run("EVENT('AUCTION_HOUSE_CLOSED'); EVENT('MAIL_SHOW'); for i = 1, 2 do INVOICE[1] = { kind = 'seller', item = 'Lobster Stew', bid = 17000, cut = 850 }; TakeInboxMoney(1) end; EVENT('MAIL_CLOSED')")
        self.assertEqual((L.eval("AUC(3).out"), L.eval("AUC(3).got"), L.eval("FA.Ledger.AuctionSum(7).earned")), (None, 32300, 32300))

    def test_a_save_that_took_reposted_stacks_for_sold_is_put_right(self):
        L.run("UP(1, 13933, 'Lobster Stew', 1795, 726); LIST(); NOW = NOW + 3600; DOWN(1); LIST(); NOW = NOW + 60; UP(2, 13933, 'Lobster Stew', 1750, 711); LIST(); AUC(1).out, AUC(1).guess = 'sold', true")
        L.run("UP(3, 12360, 'Arcanite Bar', 310000); LIST(); NOW = NOW + 3600; DOWN(3); LIST()")   # gone, and nothing put up after: left as it was
        L.run("FA.Ledger.Init()")
        self.assertEqual((L.eval("AUC(1).out"), L.eval("AUC(3).out")), ("cancelled", "sold"))

    def test_part_of_a_stack_sold_keeps_the_rest_up_and_its_gold_is_on_its_way(self):
        # as the game lists it: the stack, now 83, still up; each part sold a row of its own, its amount in all
        L.run("UP(1, 13930, 'Grilled Squid', 813, 100); LIST()")
        L.run("OWNED[1].quantity = 83; OWNED[2] = { auctionID = 1, itemKey = { itemID = 13930 }, status = 1, quantity = 4, buyoutAmount = 3252, timeLeftSeconds = 3480 }; OWNED[3] = { auctionID = 9001, itemKey = { itemID = 13930 }, status = 1, quantity = 13, buyoutAmount = 10569, timeLeftSeconds = 3420 }; LIST()")
        self.assertEqual((L.eval("#FA.db.ledger.auctions"), L.eval("AUC().out"), L.eval("FA.Ledger.Left(AUC())")), (1, None, 83))   # no sale taken for a post
        s = L.eval("FA.Ledger.LiveSum()")
        self.assertEqual((s.up, s.waiting, s.owed, s.asking), (1, 2, 13821, 813 * 83))
        self.assertEqual(s.net, round(3252 * 0.95) + round(10569 * 0.95))         # 5% until a letter states the cut
        # a sale's letter states this house's cut: it is the one used from then on
        L.run("EVENT('MAIL_SHOW'); INVOICE[1] = { kind = 'seller', item = 'Grilled Squid', bid = 10000, cut = 1500 }; TakeInboxMoney(1); EVENT('MAIL_CLOSED')")
        self.assertEqual((L.eval("FA.Ledger.CutRate()"), L.eval("FA.Ledger.LiveSum().net")), ((0.15, True), round(3252 * 0.85) + round(10569 * 0.85)))
        L.run("FA.db.ledger.cuts = nil")
        self.assertEqual(L.eval("FA.db.ledger.lastList.rows[2].s"), 1)
        # the hour gone, the gold is in the mailbox: no longer on its way
        L.run("NOW = NOW + 3600")
        self.assertEqual(L.eval("FA.Ledger.LiveSum().waiting"), 0)
        # the rest sells: none of the stack is up, so the stack is sold
        L.run("OWNED = { { auctionID = 1, itemKey = { itemID = 13930 }, status = 1, quantity = 83, buyoutAmount = 67479, timeLeftSeconds = 3600 } }; LIST()")
        self.assertEqual((L.eval("AUC().out"), L.eval("AUC().guess"), L.eval("FA.Ledger.LiveSum().waiting"), L.eval("FA.Ledger.LiveSum().up")), ("sold", None, 1, 0))

    def test_a_secret_name_is_no_name(self):
        # the gear route's names: one the game keeps secret is not compared (that is an error in the game), it is left out
        L.run("SECRET = {}; issecretvalue = function(v) return v == SECRET end; WAS_ZONE = GetRealZoneText; GetRealZoneText = function(id) return id == 1 and SECRET or 'Deadmines' end")
        self.assertEqual((L.eval("FA.Gear.SourceText({ from = { 'drop', 1, 3495 } })") or "").count("dungeon 1:"), 1)
        self.assertIn("Deadmines", L.eval("FA.Gear.SourceText({ from = { 'drop', 2, 3495 } })") or "")
        L.run("issecretvalue = nil; GetRealZoneText = WAS_ZONE")

    def test_an_item_the_game_has_not_loaded_is_named_when_it_has(self):
        # the game's list has no link, and the item isn't loaded: a stand-in name, and the item asked for
        L.run("ASKED = {}; NAMES = {}; C_Item = { GetItemNameByID = function(id) return NAMES[id] end, RequestLoadItemDataByID = function(id) ASKED[#ASKED + 1] = id end }")
        L.run("UP(1, 13933, 'x', 1796, 40); OWNED[1].itemLink = nil; UP(2, 13928, 'x', 1065, 100); OWNED[2].itemLink = nil; LIST()")
        self.assertEqual((L.eval("AUC(1).name"), L.eval("AUC(2).name"), list(L.eval("ASKED").values())), ("Item 13933", "Item 13928", [13933, 13928]))
        # the game says an item has loaded: its auctions take the name; one nobody waits for is not looked at
        L.run("NAMES[13933] = 'Lobster Stew'; NAMES[13928] = 'Grilled Squid'; EVENT('GET_ITEM_INFO_RECEIVED', 555, true); EVENT('GET_ITEM_INFO_RECEIVED', 13933, true)")
        self.assertEqual((L.eval("AUC(1).name"), L.eval("AUC(2).name")), ("Lobster Stew", "Item 13928"))
        L.run("EVENT('GET_ITEM_INFO_RECEIVED', 13928, false)")                       # the game could not load it
        self.assertEqual(L.eval("AUC(2).name"), "Item 13928")
        L.run("LIST()")                                                              # the next reading of the list names it
        self.assertEqual(L.eval("AUC(2).name"), "Grilled Squid")
        # one loaded already is named at once; one kept from an earlier session is named as the auction house opens
        L.run("NAMES[2244] = 'Krol Blade'; UP(3, 2244, 'x', 900000); OWNED[3].itemLink = nil; LIST()")
        self.assertEqual(L.eval("AUC(3).name"), "Krol Blade")
        L.run("AUC(3).name = 'Item 2244'; EVENT('AUCTION_HOUSE_SHOW')")
        self.assertEqual(L.eval("AUC(3).name"), "Krol Blade")
        # a link with nothing between its brackets (the item not loaded) is no name; one kept so is named too
        L.run("UP(4, 6358, '', 500); LIST()")
        self.assertEqual(L.eval("AUC(4).name"), "Item 6358")
        L.run("AUC(4).name = ''; EVENT('AUCTION_HOUSE_SHOW')")                         # kept blank, and still not loaded: its id meanwhile
        self.assertEqual(L.eval("AUC(4).name"), "Item 6358")
        L.run("NAMES[6358] = 'Oily Blackmouth'; AUC(4).name = ''; EVENT('AUCTION_HOUSE_SHOW')")
        self.assertEqual(L.eval("AUC(4).name"), "Oily Blackmouth")
        # the older functions, where the newer one is missing
        L.run("C_Item = { GetItemInfo = function(id) return id == 7 and 'Seven' or nil end }; ITEMS[8] = { 'Eight', '' }")
        self.assertEqual((L.eval("FA.Ledger.ItemName(7)"), L.eval("FA.Ledger.ItemName(8)"), L.eval("FA.Ledger.ItemName(9)"), L.eval("FA.Ledger.ItemName(nil)")), ("Seven", "Eight", None, None))
        L.run("C_Item = nil; ITEMS[8] = nil")

    def auc(self, i=None):
        a = L.eval("AUC(%s)" % ("" if i is None else i))
        return (a.name, a.qty, a.price, a.dep, a.out)

    def test_a_posted_auction_is_written_with_its_deposit(self):
        L.run("C_AuctionHouse.PostItem(); PAY(-1500); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 101); UP(101, 12360, 'Arcanite Bar', 310000); LIST()")
        self.assertEqual(self.auc(), ("Arcanite Bar", 1, 310000, 1500, None))
        self.assertEqual(L.eval("GOLD().note"), "Deposit")
        L.run("LIST(); LIST()")
        self.assertEqual(L.eval("#FA.db.ledger.auctions"), 1)        # listed again, written once
        self.assertEqual(L.eval("AUC().ends"), L.eval("NOW + 86400"))

    def test_the_deposit_arriving_after_the_auction(self):
        L.run("C_AuctionHouse.PostCommodity(); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 102); PAY(-800); UP(102, 12359, 'Thorium Bar', 27500, 20); LIST()")
        self.assertEqual(self.auc(), ("Thorium Bar", 20, 27500, 800, None))
        L.run("C_AuctionHouse.PostItem(); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 103); UP(103, 8170, 'Rugged Leather', 5000); LIST(); PAY(-60)")
        self.assertEqual(self.auc()[3], 60)                           # the list first, then the gold
        L.run("PAY(-999)")
        self.assertEqual(L.eval("GOLD().note"), "Paid at the auction house")   # only the one change is the deposit

    def test_an_auction_the_game_marks_sold(self):
        L.run("UP(101, 12360, 'Arcanite Bar', 310000); LIST(); OWNED[1].status = 1; LIST()")
        self.assertEqual(self.auc()[4], "sold")
        self.assertEqual(L.eval("AUC().guess"), None)
        L.run("NOW = NOW + 3600; DOWN(101); LIST()")                  # paid out and off the list: still the one sale
        self.assertEqual((L.eval("#FA.db.ledger.auctions"), self.auc()[4]), (1, "sold"))
        L.run("EVENT('AUCTION_HOUSE_CLOSED'); EVENT('MAIL_SHOW'); INVOICE[1] = { kind = 'seller', item = 'Arcanite Bar', bid = 310000, deposit = 1500, cut = 15500 }; TakeInboxMoney(1); PAY(296000)")
        self.assertEqual(L.eval("AUC().got"), 296000)
        self.assertEqual(L.eval("FA.Ledger.Words(GOLD())"), "Sold: Arcanite Bar")

    def test_gone_from_the_list_before_its_time_is_sold_and_after_it_run_out(self):
        L.run("UP(101, 12360, 'Arcanite Bar', 310000, 1, 7200); UP(102, 12359, 'Thorium Bar', 27500, 20, 7200); LIST(); NOW = NOW + 3600; DOWN(101); LIST()")
        self.assertEqual((self.auc(1)[4], self.auc(2)[4]), ("sold", None))
        L.run("NOW = NOW + 7200; DOWN(102); LIST()")
        self.assertEqual(self.auc(2)[4], "expired")
        self.assertTrue(L.eval("AUC(2).guess"))
        # the sale's letter says otherwise: it sold in its last hour
        L.run("INVOICE[1] = { kind = 'seller', item = 'Thorium Bar', bid = 550000, deposit = 800, cut = 27500 }; FA.Ledger.MailTaken(1)")
        self.assertEqual((self.auc(2)[4], L.eval("AUC(2).got"), L.eval("AUC(2).guess")), ("sold", 523300, None))

    def test_part_of_the_list_calls_nothing_gone(self):
        L.run("UP(101, 12360, 'Arcanite Bar', 310000); LIST(); DOWN(101); FULL = false; LIST()")
        self.assertEqual(self.auc()[4], None)

    def test_a_cancel_and_an_expiry_the_game_announces(self):
        L.run("UP(101, 12360, 'Arcanite Bar', 310000); UP(102, 12359, 'Thorium Bar', 27500, 20); LIST()")
        L.run("EVENT('AUCTION_CANCELED', 101); DOWN(101); EVENT('AUCTION_HOUSE_AUCTIONS_EXPIRED', 102); DOWN(102); LIST()")
        self.assertEqual((self.auc(1)[4], self.auc(2)[4]), ("cancelled", "expired"))
        self.assertEqual(L.eval("AUC(2).guess"), None)

    def test_another_character_has_its_own_auctions(self):
        L.run("UP(101, 12360, 'Arcanite Bar', 310000); LIST(); WHO = 'Bankalot'; EVENT('PLAYER_ENTERING_WORLD'); OWNED = {}; LIST()")
        self.assertEqual(self.auc()[4], None)                         # Aldwyn's is not gone because Bankalot has none

    def test_a_search_checks_for_an_undercut_and_keeps_the_days_price(self):
        L.run("UP(102, 12359, 'Thorium Bar', 27500, 20); LIST()")
        L.run("RESULTS[12359] = { { unitPrice = 27500, quantity = 20, containsOwnerItem = true }, { unitPrice = 29000, quantity = 5, containsOwnerItem = false } }; EVENT('COMMODITY_SEARCH_RESULTS_UPDATED', 12359)")
        a = L.eval("AUC()")
        self.assertEqual((a.checks, a.under, a.low, a.ucAt), (1, 0, 29000, None))
        L.run("NOW = NOW + 600; RESULTS[12359][2].unitPrice = 24000; EVENT('COMMODITY_SEARCH_RESULTS_UPDATED', 12359); EVENT('COMMODITY_SEARCH_RESULTS_UPDATED', 12359)")
        a = L.eval("AUC()")
        self.assertEqual((a.checks, a.under, a.low, a.ucAt), (3, 2, 24000, L.eval("NOW")))
        day = L.eval("math.floor(NOW / 86400)")
        self.assertEqual(L.eval("FA.db.ledger.prices[12359][%d]" % day), 24000)   # the lowest seen that day
        L.run("RESULTS[12359] = { RESULTS[12359][1] }; EVENT('COMMODITY_SEARCH_RESULTS_UPDATED', 12359)")
        self.assertEqual((L.eval("AUC().checks"), L.eval("AUC().under")), (4, 2))    # nobody else selling: checked, not undercut
        self.assertEqual(L.eval("FA.Ledger.Items()[1].uc"), 50)

    def test_an_items_search_is_priced_by_the_piece(self):
        L.run("UP(103, 2244, 'Krol Blade', 900000); LIST(); RESULTS[2244] = { { buyoutAmount = 850000, quantity = 1, containsOwnerItem = false }, { buyoutAmount = 990000, quantity = 1 } }")
        L.run("EVENT('ITEM_SEARCH_RESULTS_UPDATED', { itemID = 2244 })")
        self.assertEqual((L.eval("AUC().low"), L.eval("AUC().under")), (850000, 1))

    def test_another_seller_at_the_same_price_is_matched_and_counts_as_undercut(self):
        L.run("UP(102, 12359, 'Thorium Bar', 27500, 20); LIST()")
        L.run("RESULTS[12359] = { { unitPrice = 27500, quantity = 5, containsOwnerItem = false } }; EVENT('COMMODITY_SEARCH_RESULTS_UPDATED', 12359)")
        a = L.eval("AUC()")
        self.assertEqual((a.checks, a.under, a.ucAt), (1, 1, L.eval("NOW")))
        self.assertEqual(tuple(L.eval("{ FA.Ledger.Standing(AUC()) }").values()), ("matched", 0))
        sum = L.eval("FA.Ledger.LiveSum()")
        self.assertEqual((sum.under, sum.checked), (1, 1))

    def test_a_search_of_every_version_checks_each_against_its_own_and_keeps_the_cheapest_other(self):
        L.run("UP(1, 9999, 'Sage Robe of the Eagle', 50000); OWNED[1].itemKey.itemSuffix = 5; UP(2, 9999, 'Sage Robe of the Monkey', 90000); OWNED[2].itemKey.itemSuffix = 7; LIST()")
        # the Sell page's search: no level, no version; each row says which version it is
        L.run("RESULTS[9999] = { { itemKey = { itemID = 9999, itemSuffix = 5 }, buyoutAmount = 60000, quantity = 1 }, { itemKey = { itemID = 9999, itemSuffix = 9 }, buyoutAmount = 30000, quantity = 1 },"
              " { itemKey = { itemID = 9999, itemSuffix = 7 }, buyoutAmount = 95000, quantity = 1 }, { itemKey = { itemID = 9999, itemSuffix = 7 }, buyoutAmount = 1000, quantity = 1, containsOwnerItem = true } }")
        L.run("EVENT('ITEM_SEARCH_RESULTS_UPDATED', { itemID = 9999, itemLevel = 0, itemSuffix = 0 })")
        self.assertEqual([(L.eval("AUC(%d).low" % i), L.eval("AUC(%d).lowv" % i), L.eval("AUC(%d).checks" % i), L.eval("AUC(%d).under or 0" % i)) for i in (1, 2)],
                         [(60000, 30000, 1, 0), (95000, 30000, 1, 0)])
        self.assertEqual(tuple(L.eval("{ FA.Ledger.Standing(AUC(1)) }").values()), ("version", 20000))
        self.assertEqual(tuple(L.eval("{ FA.Ledger.Standing(AUC(2)) }").values()), ("version", 60000))
        sum = L.eval("FA.Ledger.LiveSum()")
        self.assertEqual((sum.under, sum.version), (0, 2))
        # its own version cheaper still is an undercut; no other version left takes the mark off
        L.run("RESULTS[9999] = { { itemKey = { itemID = 9999, itemSuffix = 5 }, buyoutAmount = 45000, quantity = 1 } }; EVENT('ITEM_SEARCH_RESULTS_UPDATED', { itemID = 9999, itemLevel = 0, itemSuffix = 0 })")
        self.assertEqual(tuple(L.eval("{ FA.Ledger.Standing(AUC(1)) }").values()), ("undercut", 5000))
        self.assertEqual((L.eval("AUC(1).lowv"), L.eval("AUC(2).lowv"), tuple(L.eval("{ FA.Ledger.Standing(AUC(2)) }").values())), (None, 45000, ("version", 45000)))
        L.run("RESULTS[9999] = nil")

    def test_the_trend_from_the_days_a_price_was_seen(self):
        L.run("FA.Ledger.Seen(12360, 300000); NOW = NOW + 3 * 86400; FA.Ledger.Seen(12360, 270000); NOW = NOW + 3 * 86400; FA.Ledger.Seen(12360, 240000)")
        t = L.eval("FA.Ledger.Trend(12360, 7)")
        self.assertEqual((t["from"], t.to, t.pct, t.days), (300000, 240000, -20, 3))
        self.assertEqual((list(t.series.values()), list(t.at.values())), ([300000, 270000, 240000], [0, 3, 6]))
        t = L.eval("FA.Ledger.Trend(12360, 4)")
        self.assertEqual((t["from"], t.pct), (270000, -11))
        self.assertEqual(L.eval("FA.Ledger.Trend(12360, 2)"), None)   # one day's price is no trend
        self.assertEqual(L.eval("FA.Ledger.Trend(999)"), None)
        L.run("NOW = NOW + 100 * 86400; FA.Ledger.Init()")
        self.assertEqual(L.eval("FA.db.ledger.prices[12360]"), None)   # prices older than 90 days go

    def test_the_auctions_by_item_and_summed(self):
        L.run("C_AuctionHouse.PostItem(); PAY(-1500); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 1); UP(1, 12360, 'Arcanite Bar', 310000); LIST()")
        L.run("UP(2, 12360, 'Arcanite Bar', 320000); UP(3, 12360, 'Arcanite Bar', 330000); UP(4, 12359, 'Thorium Bar', 27500, 20); LIST()")
        L.run("OWNED[1].status = 1; EVENT('AUCTION_CANCELED', 2); DOWN(2); EVENT('AUCTION_HOUSE_AUCTIONS_EXPIRED', 3); DOWN(3); LIST()")
        items = L.eval("FA.Ledger.Items()")
        bar = items[1]
        self.assertEqual((bar.name, bar.posted, bar.sold, bar.expired, bar.cancelled, bar.live, bar.earned, bar.dep, bar.rate, bar.avg, bar.uc),
                         ("Arcanite Bar", 3, 1, 1, 1, 0, 310000, 1500, 33, 310000, None))
        self.assertEqual((items[2].name, items[2].live, items[2].rate), ("Thorium Bar", 1, None))
        s = L.eval("FA.Ledger.AuctionSum()")
        self.assertEqual((s.posted, s.sold, s.expired, s.cancelled, s.live, s.earned, s.asking, s.rate), (4, 1, 1, 1, 1, 310000, 550000, 33))
        self.assertEqual(L.eval("#FA.Ledger.Sales()"), 3)
        self.assertEqual(L.eval("#FA.Ledger.Auctions(nil, nil, 'live')"), 1)
        self.assertEqual(L.eval("#FA.Ledger.Auctions(nil, 'Nobody-Here')"), 0)
        ten = L.eval("FA.Ledger.InTen")
        self.assertEqual([ten(r) for r in (100, 97, 86, 33, 4, 0)], ["All sold", "9 in 10 sold", "9 in 10 sold", "3 in 10 sold", "1 in 10 sold", "None sold"])
        self.assertEqual(ten(None), None)


class UILedgerAuctions(unittest.TestCase):
    """The window's Auctions tab: its Summary with Your items, its Sales and its Items."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)
        L.run("C_Item = { GetItemIconByID = function(id) return 'icon' .. id end }")

    def setUp(self):
        L.run("AUCTION_RESET(); if ForeverArmouryLedger then ForeverArmouryLedger:Hide() end; FA.db.ledger.win = nil")
        L.run("UP(1, 12360, 'Arcanite Bar', 310000); UP(2, 12360, 'Arcanite Bar', 320000); UP(4, 12359, 'Thorium Bar', 27500, 20); LIST()")
        L.run("FA.Ledger.Seen(12360, 300000); NOW = NOW + 2 * 86400; FA.Ledger.Seen(12360, 345000)")
        L.run("OWNED[1].status = 1; EVENT('AUCTION_HOUSE_AUCTIONS_EXPIRED', 2); DOWN(2); LIST()")

    def rows(self, sub):
        L.run("FA.LedgerRows('home'); FA.db.ledger.win.sub = '%s'" % sub)
        rows = L.eval("FA.LedgerRows('auctions')")
        return [rows[i] for i in range(1, len(rows) + 1)]

    def cells(self, row):
        return [row.cells[i][1] for i in range(1, 8)]

    def test_the_summary(self):
        rows = self.rows("summary")
        self.assertEqual([(r.left, r.right, r.sub) for r in rows[:4]], [
            ("Earned from auctions", "31g", "the last 30 days"), ("Auctions sold", "5 in 10 sold", "1 of 2 ended"),
            ("Deposits paid", "0c", "1 auction up now"), ("Time undercut", "50%", "from 4 checks at the auction house")])
        self.assertEqual(rows[4].left, "Your items")
        self.assertEqual([rows[5].words[i][1] for i in range(1, 7)], ["All", "Selling well", "Selling slowly", "Not selling", "Undercut", "Columns"])
        self.assertEqual(self.cells(rows[6]), ["Item", "What happened", "Auctions", "Price trend", "Undercut", "Deposits", "Earned"])
        self.assertTrue(rows[6].header)
        self.assertEqual(self.cells(rows[7]), ["Arcanite Bar", "5 in 10 sold", "1 of 2", "Up 15%", "50%", "0c", "31g"])
        self.assertEqual((rows[7].icon, rows[7].bar), ("icon12360", 0.5))
        self.assertEqual(self.cells(rows[8]), ["Thorium Bar", "Still up", "0 of 1", "-", "-", "0c", "-"])
        self.assertEqual(rows[8].bar, None)

    def test_the_sales(self):
        rows = self.rows("sales")
        got = sorted((r.left, r.right, r.icon) for r in rows[1:])
        self.assertEqual(got, [("Arcanite Bar", "+31g", "icon12360"), ("Arcanite Bar", "Expired", "icon12360")])
        self.assertTrue(rows[1].sub.split("  ")[0] in ("Sold", "Expired"))

    def test_the_items(self):
        rows = self.rows("items")
        self.assertEqual([(r.left, r.right) for r in rows[:4]], [("Arcanite Bar", "5 in 10 sold"), ("Sold 1 of 2, for about 31g", "31g"),
                         ("Price trend", "Up 15%, from 30g to 34g 50s"), ("Time undercut", "50% of 4 checks")])
        self.assertEqual(rows[1].sub, "1 expired  0 cancelled  0 up now  0c in deposits")
        self.assertEqual([(r.left, r.right) for r in rows[4:]], [("Thorium Bar", "Still up"), ("Sold 0 of 1", "-"),
                         ("Price trend", "Not seen on two days yet"), ("Time undercut", "No checks yet")])

    def test_nothing_in_the_stretch(self):
        L.run("NOW = NOW + 60 * 86400")
        self.assertEqual(self.rows("summary")[5].left, "No auctions in the last 30 days.")
        self.assertEqual(self.rows("sales")[1].left, "No auctions ended in the last 30 days.")
        self.assertEqual(self.rows("items")[0].left, "No auctions in the last 30 days.")

    def test_the_tab_and_its_pages_in_the_window(self):
        L.run("FA.ToggleLedger()")
        self.assertFalse(L.eval("ForeverArmouryLedger.subs[1].shown"))        # only the Auctions tab has pages of its own
        L.run("ForeverArmouryLedger.tabs[4].scripts.OnClick()")
        self.assertEqual(L.eval("FA.db.ledger.win.tab"), "auctions")
        self.assertTrue(L.eval("ForeverArmouryLedger.subs[1].shown"))
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[8].cells[4].text"), "Up 15%")
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[7].cells[1].text"), "ITEM")
        L.run("ForeverArmouryLedger.subs[2].scripts.OnClick()")
        self.assertEqual(L.eval("FA.db.ledger.win.sub"), "sales")
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[1].left.text"), "EVERY AUCTION THAT ENDED, NEWEST FIRST")
        L.run("UP(9, 8170, 'Rugged Leather', 5000); LIST(); ForeverArmouryLedger.subs[3].scripts.OnClick()")   # a list read while it is open is drawn
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[5].left.text"), "RUGGED LEATHER")   # by name where the gold is the same
        L.run("ForeverArmouryLedger.tabs[1].scripts.OnClick()")
        self.assertFalse(L.eval("ForeverArmouryLedger.subs[1].shown"))
        L.run("FA.ToggleLedger()")


class LedgerChecks(unittest.TestCase):
    """The Ledger's own price checks: one search a step for each item the character has up, paced, and stopped by the switch or the door."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)

    def setUp(self):
        L.run("AUCTION_RESET(); FLUSH(); SENT, READY = {}, true")
        L.run("C_AuctionHouse.SendSearchQuery = function(key, sorts, separate) SENT[#SENT + 1] = key.itemID; SEPARATE = separate; ANSWER(key) end; C_AuctionHouse.IsThrottledMessageSystemReady = function() return READY end")
        # every search is answered at once, with a dearer auction of somebody else's, unless MUTE says not
        L.run("MUTE = false; function ANSWER(key) if MUTE then return end; RESULTS[key.itemID] = { { unitPrice = 9e6, buyoutAmount = 9e6, quantity = 1 } }; if key.itemID == 12359 then EVENT('COMMODITY_SEARCH_RESULTS_UPDATED', key.itemID) else EVENT('ITEM_SEARCH_RESULTS_UPDATED', key) end end")
        L.run("UP(1, 12360, 'Arcanite Bar', 310000); UP(2, 12360, 'Arcanite Bar', 320000); UP(4, 12359, 'Thorium Bar', 27500, 20); LIST()")

    def tearDown(self):
        L.run("C_AuctionHouse.SendSearchQuery = nil; C_AuctionHouse.IsThrottledMessageSystemReady = nil; FA.Ledger.Reset(); FLUSH()")

    def sent(self):
        s = L.eval("SENT")
        return sorted(s[i] for i in range(1, len(s) + 1))

    def test_one_search_a_step_for_each_item_and_again_later(self):
        self.assertEqual(self.sent(), [])                 # not at once: the auction house's own searches go first
        L.run("FLUSH()")
        self.assertEqual(len(self.sent()), 1)
        L.run("FLUSH()")
        self.assertEqual(self.sent(), [12359, 12360])     # an item once, however many auctions of it
        L.run("FLUSH(); FLUSH(); LIST(); FLUSH()")
        self.assertEqual(len(self.sent()), 2)             # asked: not again yet, whatever the list does
        L.run("NOW = NOW + 300; FLUSH(); FLUSH(); FLUSH()")
        self.assertEqual(self.sent(), [12359, 12359, 12360, 12360])

    def test_the_characters_own_auctions_are_asked_for_apart(self):
        L.run("FLUSH()")
        self.assertIs(L.eval("SEPARATE"), True)

    def test_a_search_without_an_answer_is_asked_again_and_nothing_is_checked(self):
        L.run("MUTE = true; FLUSH()")
        first = self.sent()
        L.run("for i = 1, 10 do FLUSH() end")
        self.assertEqual(self.sent(), first)              # the next waits for its answer
        self.assertFalse(L.eval("FA.Ledger.Auctions()[1].ck ~= nil or FA.Ledger.Auctions()[3].ck ~= nil"))
        L.run("for i = 1, 200 do FLUSH() end")
        self.assertEqual(self.sent(), [12359] * 3 + [12360] * 3)   # three times each, then left for a while

    def test_a_price_the_player_looked_up_counts_as_asked(self):
        L.run("RESULTS[12360] = { { buyoutAmount = 300000, quantity = 1 } }; EVENT('ITEM_SEARCH_RESULTS_UPDATED', { itemID = 12360 }); FLUSH(); FLUSH(); FLUSH()")
        self.assertEqual(self.sent(), [12359])

    def test_an_item_with_versions_is_asked_as_the_sell_page_asks(self):
        L.run("UP(5, 9999, 'Sage Robe of the Eagle', 50000); OWNED[#OWNED].itemKey.itemSuffix = 5; UP(6, 9999, 'Sage Robe of the Monkey', 90000); OWNED[#OWNED].itemKey.itemSuffix = 7; LIST()")
        L.run("SELL = {}; C_AuctionHouse.SendSellSearchQuery = function(key, sorts, separate) SELL[#SELL + 1] = { key.itemID, key.itemLevel, key.itemSuffix, separate }; ANSWER(key) end")
        L.run("FLUSH(); FLUSH(); FLUSH(); FLUSH(); FLUSH()")
        sell = L.eval("SELL")
        self.assertEqual([tuple(sell[i].values()) for i in range(1, len(sell) + 1)], [(9999, 0, 0, True)])   # once for both versions
        self.assertEqual(self.sent(), [12359, 12360])
        L.run("C_AuctionHouse.SendSellSearchQuery = nil")

    def test_it_waits_while_the_game_is_throttling(self):
        L.run("READY = false; FLUSH(); FLUSH()")
        self.assertEqual(self.sent(), [])
        L.run("READY = true; FLUSH()")
        self.assertEqual(len(self.sent()), 1)

    def test_the_door_shut_or_the_switch_off_stops_it(self):
        L.run("EVENT('AUCTION_HOUSE_CLOSED'); FLUSH(); FLUSH()")
        self.assertEqual(self.sent(), [])
        self.assertEqual(L.eval("#TIMERS"), 0)            # the chain has ended
        L.run("EVENT('AUCTION_HOUSE_SHOW'); SlashCmdList.FOREVERARMOURY('ledger checks off'); FLUSH(); FLUSH()")
        self.assertEqual(self.sent(), [])
        self.assertIn("sends no searches of its own", L.eval("PRINTED"))
        self.assertFalse(L.eval("FA.Ledger.ChecksOn()"))
        L.run("SlashCmdList.FOREVERARMOURY('ledger checks on'); FLUSH(); FLUSH()")
        self.assertEqual(self.sent(), [12359, 12360])

    def test_one_chain_however_often_it_is_planned(self):
        L.run("for i = 1, 5 do LIST() end; FLUSH()")
        self.assertEqual(len(self.sent()), 1)
        self.assertEqual(L.eval("#TIMERS"), 1)

    def test_a_game_without_the_search_sends_nothing(self):
        L.run("FA.Ledger.Reset(); FLUSH(); C_AuctionHouse.SendSearchQuery = nil; EVENT('AUCTION_HOUSE_SHOW'); LIST()")
        self.assertEqual(L.eval("#TIMERS"), 0)


class LedgerReports(unittest.TestCase):
    """Ledger.lua's reports: a measure added up by a grouping, over gold and over auctions, and the saved ones."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)
        L.run("FA.Ledger.Hook()")

    def setUp(self):
        L.run("AUCTION_RESET(); EVENT('AUCTION_HOUSE_CLOSED')")
        L.run("EVENT('MERCHANT_SHOW'); PAY(50000); PAY(-2000); EVENT('MERCHANT_CLOSED'); EVENT('TRAINER_SHOW'); PAY(-10000); EVENT('TRAINER_CLOSED')")

    def report(self, m, g, *more):
        r = L.eval("FA.Ledger.Report('%s', '%s'%s)" % (m, g, "".join(", " + x for x in more)))
        return [(r.rows[i].name, r.rows[i].text) for i in range(1, len(r.rows) + 1)], r

    def test_gold_out_by_kind(self):
        rows, r = self.report("gout", "kind")
        self.assertEqual(rows, [("Training", "1g"), ("Bought from vendors", "20s")])
        self.assertEqual((r.text, r.top), ("1g 20s", 10000))
        rows, r = self.report("gin", "kind")
        self.assertEqual((rows, r.text), ([("Sold to vendors", "5g")], "5g"))

    def test_net_gold_by_character_and_stretch(self):
        L.run("NOW = NOW + 10 * 86400; WHO = 'Bankalot'; MONEY = 0; EVENT('PLAYER_ENTERING_WORLD'); PAY(-700)")
        rows, r = self.report("gnet", "ch")
        self.assertEqual((rows, r.text), ([("Aldwyn", "+3g 80s"), ("Bankalot", "-7s")], "+3g 73s"))
        rows, r = self.report("gnet", "ch", "7")
        self.assertEqual(rows, [("Bankalot", "-7s")])
        rows, r = self.report("gnet", "ch", "nil", "'Aldwyn-Stormforge'")
        self.assertEqual(rows, [("Aldwyn", "+3g 80s")])

    def test_weeks_and_days_stand_in_the_calendars_order(self):
        first = L.eval("'Week of ' .. date('%d %b', NOW - ((tonumber(date('%w', NOW)) + 6) % 7) * 86400)")
        day = L.eval("date('%A', NOW)")
        L.run("NOW = NOW + 8 * 86400; EVENT('MERCHANT_SHOW'); PAY(90000)")
        second = L.eval("'Week of ' .. date('%d %b', NOW - ((tonumber(date('%w', NOW)) + 6) % 7) * 86400)")
        rows, _ = self.report("gnet", "week")
        self.assertEqual(rows, [(first, "+3g 80s"), (second, "+9g")])       # the earlier week first, though the smaller
        rows, _ = self.report("gin", "dow")
        names = [n for n, _ in rows]
        order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        self.assertEqual(names, sorted(names, key=order.index))
        self.assertIn(day, names)
        self.assertEqual(len(names), 2)

    def test_the_auction_measures(self):
        L.run("EVENT('AUCTION_HOUSE_SHOW'); C_AuctionHouse.PostItem(); PAY(-1500); EVENT('AUCTION_HOUSE_AUCTION_CREATED', 1); UP(1, 12360, 'Arcanite Bar', 310000)")
        L.run("UP(2, 12360, 'Arcanite Bar', 320000); UP(3, 12359, 'Thorium Bar', 27500, 20); UP(4, 8170, 'Rugged Leather', 5000); LIST()")
        L.run("OWNED[1].status = 1; OWNED[3].status = 1; EVENT('AUCTION_HOUSE_AUCTIONS_EXPIRED', 2); DOWN(2); LIST()")
        self.assertEqual(self.report("earned", "item")[0], [("Thorium Bar", "55g"), ("Arcanite Bar", "31g")])
        rows, r = self.report("pct", "item")
        self.assertEqual((rows, r.text), ([("Thorium Bar", "100%"), ("Arcanite Bar", "50%")], "67%"))   # the leather is still up: no share yet
        self.assertEqual(self.report("posted", "item")[0], [("Arcanite Bar", "2"), ("Rugged Leather", "1"), ("Thorium Bar", "1")])
        rows, r = self.report("sold", "ch")
        self.assertEqual((rows, r.text), ([("Aldwyn", "2")], "2"))
        self.assertEqual(self.report("dep", "item")[0], [("Arcanite Bar", "15s")])

    def test_a_grouping_the_measure_doesnt_have(self):
        groups = L.eval("FA.Ledger.GroupsFor")
        self.assertEqual(list(groups("gout").values()), ["kind", "ch", "dow", "week"])
        self.assertEqual(list(groups("pct").values()), ["item", "ch", "dow", "week"])
        _, r = self.report("gout", "item")
        self.assertEqual((r.m, r.g), ("gout", "kind"))
        _, r = self.report("nonsense", "week")
        self.assertEqual((r.m, r.g), ("gnet", "week"))

    def test_the_saved_reports(self):
        names = lambda: [r.name for r in L.eval("FA.Ledger.Reports()").values()]
        self.assertEqual(names(), ["Where gold goes", "Net gold by week", "Best sellers", "Share sold by item"])
        L.run("FA.Ledger.SaveReport('gin', 'ch'); FA.Ledger.SaveReport('gin', 'ch'); FA.Ledger.SaveReport('gout', 'kind')")
        self.assertEqual(names()[4:], ["Gross gold by character"])                # once, and one already saved isn't saved again
        L.run("FA.Ledger.RemoveReport('gnet', 'week'); FA.Ledger.RemoveReport('sold', 'dow')")
        self.assertEqual(names(), ["Where gold goes", "Best sellers", "Share sold by item", "Gross gold by character"])
        L.run("for i = 1, 4 do local r = FA.Ledger.Reports()[1]; FA.Ledger.RemoveReport(r.m, r.g) end")
        self.assertEqual(names(), [])                                           # emptied stays empty: the first four don't come back
        self.assertEqual(L.eval("FA.Ledger.ReportName('pct', 'dow')"), "Share of auctions sold by day of the week")
        L.run("FA.Ledger.SaveReport('gin', 'week', ' Weekly income '); FA.Ledger.SaveReport('gin', 'dow', '   '); FA.Ledger.RenameReport('gin', 'dow', 'Paydays'); FA.Ledger.RenameReport('sold', 'ch', 'Not saved')")
        self.assertEqual(names(), ["Weekly income", "Paydays"])


class UILedgerReports(unittest.TestCase):
    """The window's Reports tab: the saved reports, the one showing, and the words that change it."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)

    def setUp(self):
        L.run("AUCTION_RESET(); EVENT('AUCTION_HOUSE_CLOSED'); if ForeverArmouryLedger then ForeverArmouryLedger:Hide() end; FA.db.ledger.win = nil")
        L.run("EVENT('MERCHANT_SHOW'); PAY(50000); PAY(-2000); EVENT('MERCHANT_CLOSED'); EVENT('TRAINER_SHOW'); PAY(-10000); EVENT('TRAINER_CLOSED')")

    def rows(self):
        rows = L.eval("FA.LedgerRows('reports')")
        return [rows[i] for i in range(1, len(rows) + 1)]

    def test_the_page(self):
        rows = self.rows()
        self.assertEqual([(r.left, r.right) for r in rows], [
            ("Saved reports", None), ("Where gold goes", "Showing"), ("Net gold by week", ""), ("Best sellers", ""), ("Share sold by item", ""),
            ("Where gold goes, the last 30 days", "1g 20s"), ("Training", "1g"), ("Bought from vendors", "20s")])
        self.assertEqual([round(r.bar, 2) for r in rows[6:]], [1.0, 0.2])
        L.run("FA.db.ledger.win.rm, FA.db.ledger.win.rg = 'pct', 'item'")
        rows = self.rows()
        self.assertEqual([(r.left, r.right) for r in rows[5:]], [("Share sold by item, the last 30 days", "0%"), ("Nothing in the last 30 days.", None)])
        L.run("FA.db.ledger.win.rm, FA.db.ledger.win.rg = 'gin', 'ch'")
        self.assertEqual(self.rows()[5].left, "Gross gold by character, the last 30 days")   # one not saved goes by what it is

    def test_the_words_and_the_rows_in_the_window(self):
        L.run("FA.ToggleLedger()")
        self.assertFalse(L.eval("ForeverArmouryLedger.rep.measure.shown"))
        L.run("ForeverArmouryLedger.tabs[5].scripts.OnClick()")
        label = lambda k: L.eval("ForeverArmouryLedger.rep.%s.label.text" % k)
        name = lambda: L.eval("ForeverArmouryLedger.rep.name.text")
        menu = lambda: [L.eval("ForeverArmouryLedger.menu.words[%d].label.text" % i) for i in range(1, L.eval("ForeverArmouryLedger.menu.count") + 1)]
        pick = lambda i: L.run("ForeverArmouryLedger.menu.words[%d].scripts.OnClick()" % i)
        self.assertEqual((label("measure"), label("group"), label("save"), name()), ("Show: Expenses", "By: kind", "Remove", "Where gold goes"))
        self.assertTrue(L.eval("ForeverArmouryLedger.rep.name.shown"))
        # By: the groupings this measure has, the one in force lit
        L.run("ForeverArmouryLedger.rep.group.scripts.OnClick()")
        self.assertEqual(menu(), ["kind", "character", "day of the week", "week"])
        self.assertEqual(L.eval("ForeverArmouryLedger.menu.words[1].line.shown"), True)
        pick(2)
        self.assertEqual((label("group"), label("save"), name()), ("By: character", "Save", "Expenses by character"))
        self.assertFalse(L.eval("ForeverArmouryLedger.menu.shown"))
        # Show: every measure; one of the auctions' has items in place of kinds
        L.run("ForeverArmouryLedger.rep.measure.scripts.OnClick()")
        self.assertEqual(menu(), ["Net gold", "Gross gold", "Expenses", "Gold from auctions", "Auctions sold", "Auctions posted", "Share of auctions sold", "Deposits paid"])
        pick(4)
        self.assertEqual((label("measure"), label("group")), ("Show: Gold from auctions", "By: character"))
        L.run("ForeverArmouryLedger.rep.group.scripts.OnClick()")
        self.assertEqual(menu(), ["item", "character", "day of the week", "week"])       # the list shorter or longer than the last is drawn whole
        pick(1)
        L.run("ForeverArmouryLedger.rep.measure.scripts.OnClick()"); pick(2)
        self.assertEqual((label("measure"), label("group")), ("Show: Gross gold", "By: kind"))   # back to gold: no items there
        # the name: typed and Enter saves the report under it; typed again renames it; nothing typed gives it its own name back
        L.run("ForeverArmouryLedger.rep.name.GetText = function() return '  Where it |comes from  ' end; ForeverArmouryLedger.rep.name.scripts.OnEnterPressed(ForeverArmouryLedger.rep.name)")
        self.assertEqual((label("save"), name(), L.eval("FA.Ledger.Reports()[5].name")), ("Remove", "Where it comes from", "Where it comes from"))
        L.run("ForeverArmouryLedger.rep.name.GetText = function() return string.rep('x', 90) end; ForeverArmouryLedger.rep.name.scripts.OnEnterPressed(ForeverArmouryLedger.rep.name)")
        self.assertEqual((L.eval("#FA.Ledger.Reports()"), len(name())), (5, 60))
        L.run("ForeverArmouryLedger.rep.name.GetText = function() return ' | ' end; ForeverArmouryLedger.rep.name.scripts.OnEnterPressed(ForeverArmouryLedger.rep.name)")
        self.assertEqual(name(), "Gross gold by kind")
        L.run("ForeverArmouryLedger.rep.name.text = 'half typed'; ForeverArmouryLedger.rep.name.scripts.OnEscapePressed(ForeverArmouryLedger.rep.name)")
        self.assertEqual(name(), "Gross gold by kind")                                      # Escape puts it back
        L.run("ForeverArmouryLedger.rep.name.GetText = nil; ForeverArmouryLedger.rep.save.scripts.OnClick()")
        self.assertEqual((label("save"), L.eval("#FA.Ledger.Reports()")), ("Save", 4))
        # a saved report clicked
        L.run("ForeverArmouryLedger.rows[3].scripts.OnMouseUp(ForeverArmouryLedger.rows[3])")
        self.assertEqual((label("measure"), label("group"), name()), ("Show: Net gold", "By: week", "Net gold by week"))
        self.assertTrue(L.eval("ForeverArmouryLedger.rows[3].mouse"))
        self.assertFalse(L.eval("ForeverArmouryLedger.rows[1].mouse"))            # a heading does nothing
        L.run("ForeverArmouryLedger.tabs[2].scripts.OnClick()")
        self.assertFalse(L.eval("ForeverArmouryLedger.rep.save.shown"))
        self.assertFalse(L.eval("ForeverArmouryLedger.rep.name.shown"))
        self.assertFalse(L.eval("ForeverArmouryLedger.rows[2].mouse"))            # the gold page's rows don't click
        L.run("FA.ToggleLedger()")


class UILedgerTab(unittest.TestCase):
    """The Ledger tab in the auction house: made once the game's window exists, its page of the auctions up right now, and put away by the game's own tabs."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)
        L.run("C_Item = { GetItemIconByID = function(id) return 'icon' .. id end }")
        L.run("""
          TABLOG = {}
          function PanelTemplates_SelectTab(tab) TABLOG[#TABLOG + 1] = 'select ' .. tostring(tab.name) end
          function PanelTemplates_DeselectTab(tab) TABLOG[#TABLOG + 1] = 'deselect ' .. tostring(tab.name) end
          function PanelTemplates_UpdateTabs(frame) TABLOG[#TABLOG + 1] = 'update ' .. tostring(frame.name) end
          function PanelTemplates_TabResize() end
        """)

    def setUp(self):
        L.run("AUCTION_RESET(); FA.LedgerRows('home'); FA.LedgerTab.Reset(); TABLOG = {}; if ForeverArmouryLedgerTabPage then ForeverArmouryLedgerTabPage:Hide() end; if ForeverArmouryLedger then ForeverArmouryLedger:Hide() end")
        L.run("UP(1, 12360, 'Arcanite Bar', 310000, 1, 3600); UP(2, 12359, 'Thorium Bar', 27500, 20, 86400); UP(3, 8170, 'Rugged Leather', 5000, 1, 40000); UP(5, 2244, 'Krol Blade', 900000, 1, 600); LIST()")
        L.run("FA.Ledger.Seen(12359, 30000); NOW = NOW + 2 * 86400; OWNED[1].timeLeftSeconds, OWNED[2].timeLeftSeconds, OWNED[3].timeLeftSeconds, OWNED[4].timeLeftSeconds = 3600, 86400, 40000, 600")
        L.run("OWNED[3].status = 1; LIST(); FA.Ledger.Seen(12359, 24000); FA.Ledger.Seen(12360, 350000)")

    def rows(self):
        rows = L.eval("FA.LedgerTabRows()")
        return [rows[i] for i in range(1, len(rows) + 1)]

    def cells(self, row):
        return [row.cells[i][1] for i in range(1, 7)]

    def test_the_page(self):
        rows = self.rows()
        self.assertEqual([(r.left, r.right, r.sub) for r in rows[:4]], [
            ("Up for sale now", "3 auctions", "asking 176g in all"), ("Undercut right now", "1 of 3", "2 checked so far"),
            ("Sold, gold on its way", "47s 50c", "1 sale, after the 5% cut"), ("Ending soon", "2 auctions", "within 2 hours")])
        self.assertEqual(rows[4].left, "Your auctions right now")
        self.assertEqual([rows[5].words[i][1] for i in range(1, 7)], ["All", "Undercut", "Other versions", "Cheapest", "Ending soon", "Columns"])
        self.assertEqual(self.cells(rows[6]), ["Item", "Your price", "Lowest other", "Trend, 7 days", "Standing", "Time left"])
        self.assertEqual([self.cells(r) for r in rows[7:]], [                    # the soonest to end first
            ["Krol Blade", "90g", "-", "-", "Not checked yet", "Under 30 minutes"],
            ["Arcanite Bar", "31g", "35g", "-", "Cheapest", "1 hour"],
            ["Thorium Bar x20", "2g 75s", "2g 40s", "Down 20%", "Undercut by 35s", "24 hours"]])
        self.assertEqual(rows[7].icon, "icon2244")

    def test_nothing_up(self):
        L.run("WHO = 'Bankalot'; EVENT('PLAYER_ENTERING_WORLD')")
        rows = self.rows()
        self.assertEqual((rows[0].right, rows[1].right, rows[6].left), ("0 auctions", "0 of 0", "Nothing up for sale on Bankalot."))

    def test_the_tab_starts_a_row_of_its_own_past_the_screens_edge(self):
        L.run("""ForeverArmouryLedgerTab.GetRight = function() return 1300 end
          ForeverArmouryLedgerTab.GetEffectiveScale = function() return 1 end
          UIParent.GetEffectiveScale = function() return 1 end; UIParent.GetRight = function() return 1280 end
          FA.PlaceLedgerTab()""")
        self.addCleanup(L.run, "ForeverArmouryLedgerTab.GetRight = nil; ForeverArmouryLedgerTab.GetEffectiveScale = nil; "
                               "UIParent.GetEffectiveScale = nil; UIParent.GetRight = nil; FA.PlaceLedgerTab()")
        self.assertTrue(L.eval("ForeverArmouryLedgerTab.points[1][2] == AuctionHouseFrame.Tabs[1]"))
        self.assertEqual(L.eval("ForeverArmouryLedgerTab.points[1][3]"), "BOTTOMLEFT")
        L.run("UIParent.GetRight = function() return 1920 end; FA.PlaceLedgerTab()")   # room: after the last tab, as before
        self.assertEqual(L.eval("ForeverArmouryLedgerTab.points[1][3]"), "TOPRIGHT")

    def test_the_tab_starts_a_row_of_its_own_past_the_windows_edge(self):
        # other addons' tabs fill the row: on the screen still, but past the auction house's own right edge
        L.run("""ForeverArmouryLedgerTab.GetRight = function() return 1010 end
          AuctionHouseFrame.GetRight = function() return 968 end; FA.PlaceLedgerTab()""")
        self.addCleanup(L.run, "ForeverArmouryLedgerTab.GetRight = nil; AuctionHouseFrame.GetRight = nil; FA.PlaceLedgerTab()")
        self.assertTrue(L.eval("ForeverArmouryLedgerTab.points[1][2] == AuctionHouseFrame.Tabs[1]"))
        self.assertEqual(L.eval("ForeverArmouryLedgerTab.points[1][3]"), "BOTTOMLEFT")
        L.run("ForeverArmouryLedgerTab.GetRight = function() return 866 end; FA.PlaceLedgerTab()")   # inside it: in the row
        self.assertEqual(L.eval("ForeverArmouryLedgerTab.points[1][3]"), "TOPRIGHT")

    def test_words_are_spaced_by_their_drawn_width(self):
        # a font another addon swaps in draws wider: the words are measured, so they don't overlap
        L.run("""local p = ForeverArmouryLedgerTabPage; p:Show(); p.view.scripts.OnSizeChanged()
          for i = 1, 6 do p.rows[6].cells[i].GetStringWidth = function() return 100 end end
          p.view.scripts.OnSizeChanged()""")
        self.addCleanup(L.run, "local p = ForeverArmouryLedgerTabPage; for i = 1, 6 do p.rows[6].cells[i].GetStringWidth = nil end; p:Hide()")
        self.assertEqual([L.eval("ForeverArmouryLedgerTabPage.rows[6].cells[%d].points[1][2]" % i) for i in (1, 2, 3)], [0, 120, 240])

    def test_the_page_follows_a_resized_auction_house(self):
        # an addon that makes the auction house smaller: the rows are as wide as the view, and the last can be scrolled to
        L.run("""local v = ForeverArmouryLedgerTabPage.view
          v.GetWidth = function() return 600 end; v.GetHeight = function() return 200 end
          ForeverArmouryLedgerTabPage:Show(); v.scripts.OnSizeChanged()
          ForeverArmouryLedgerTabPage.scripts.OnMouseWheel(nil, -50)""")
        self.addCleanup(L.run, "local v = ForeverArmouryLedgerTabPage.view; v.GetWidth, v.GetHeight = nil, nil; ForeverArmouryLedgerTabPage:Hide()")
        total = L.eval("ForeverArmouryLedgerTabPage.total")
        self.assertEqual(L.eval("ForeverArmouryLedgerTabPage.scroll"), total - 200)
        self.assertEqual(L.eval("ForeverArmouryLedgerTabPage.content.width"), 600)

    def test_the_ledger_window_fits_the_screen(self):
        # a size kept from a bigger screen is cut to this one, less a margin; the saved size is the one the window has
        L.run("""if ForeverArmouryLedger and ForeverArmouryLedger:IsShown() then FA.ToggleLedger() end
          FA.ToggleLedger(); FA.ToggleLedger()
          FA.db.ledger.win.w, FA.db.ledger.win.h = 1400, 1100
          BOUNDS = nil; ForeverArmouryLedger.SetResizeBounds = function(_, ...) BOUNDS = { ... } end
          SIZE = nil; ForeverArmouryLedger.SetSize = function(_, w, h) SIZE = { w, h } end
          UIParent.GetWidth = function() return 1187 end; UIParent.GetHeight = function() return 668 end
          FA.ToggleLedger()""")
        self.addCleanup(L.run, "UIParent.GetWidth = nil; UIParent.GetHeight = nil; ForeverArmouryLedger.SetResizeBounds = nil; ForeverArmouryLedger.SetSize = nil; "
                               "FA.db.ledger.win.w, FA.db.ledger.win.h = 760, 520; ForeverArmouryLedger:Hide()")
        self.assertEqual((L.eval("SIZE[1]"), L.eval("SIZE[2]")), (1167, 648))
        self.assertEqual([L.eval("BOUNDS[%d]" % i) for i in range(1, 5)], [680, 360, 1167, 648])
        # one that fits is left as it is
        L.run("ForeverArmouryLedger:Hide(); FA.db.ledger.win.w, FA.db.ledger.win.h = 760, 520; FA.ToggleLedger()")
        self.assertEqual((L.eval("SIZE[1]"), L.eval("SIZE[2]")), (760, 520))

    def test_the_ledger_window_opens_over_the_page(self):
        # the page is a layer above the auction house's; the window opened from it goes one above that, and back after
        L.run("""FA.ToggleLedger(); FA.ToggleLedger()
          LAYER = {}; ForeverArmouryLedger.SetFrameStrata = function(_, s) LAYER[#LAYER + 1] = s end
          ForeverArmouryLedgerTabPage:Show(); FA.ToggleLedger()""")
        self.addCleanup(L.run, "ForeverArmouryLedger.SetFrameStrata = nil; ForeverArmouryLedger:Hide()")
        self.assertEqual(L.eval("LAYER[#LAYER]"), "DIALOG")
        L.run("ForeverArmouryLedger:Hide(); ForeverArmouryLedgerTabPage:Hide(); FA.ToggleLedger()")
        self.assertEqual(L.eval("LAYER[#LAYER]"), "MEDIUM")

    def test_the_page_leaves_the_auctioneers_portrait_uncovered(self):
        band, ground = L.eval("ForeverArmouryLedgerTabPage.band"), L.eval("ForeverArmouryLedgerTabPage.ground")
        cx, cy, r = L.eval("ForeverArmouryLedgerTabPage.hole[1]"), L.eval("ForeverArmouryLedgerTabPage.hole[2]"), L.eval("ForeverArmouryLedgerTabPage.hole[3]")
        w, h = band.points[1][2], band.height
        self.assertEqual((w, h, ground.points[1][3]), (52, 30, -30))
        rim = [tuple(x.values()) for x in L.eval("ForeverArmouryLedgerTabPage.rim").values()]
        covered = set()
        for x1, x2, y, hh in rim:
            for yy in range(y, y + hh):
                for xx in range(x1, x2): covered.add((xx, yy))
        dist = lambda x, y: ((x + 0.5 - cx) ** 2 + (-(y + 0.5) - cy) ** 2) ** 0.5
        self.assertFalse(any(dist(x, y) < r - 1 for x, y in covered))              # nothing laid over the ring
        self.assertTrue(all((x, y) in covered for x in range(w) for y in range(h) if dist(x, y) > r + 1))   # and nothing of the game's showing beyond it
        self.assertLess(len(rim), 60)

    def test_the_tab_is_made_when_the_window_exists_and_once(self):
        made = L.eval("ForeverArmouryLedgerTab ~= nil")
        if not made:
            L.run("AuctionHouseFrame = nil")
            self.assertFalse(L.eval("FA.HookAuctionHouse()"))
            L.run("AuctionHouseFrame = CreateFrame('Frame', 'AuctionHouseFrame'); AuctionHouseFrame.AuctionsTab = CreateFrame('Button', 'AuctionsTab'); AuctionHouseFrame.Tabs = { CreateFrame('Button', 'BuyTab'), CreateFrame('Button', 'SellTab'), AuctionHouseFrame.AuctionsTab }")
        L.run("EVENT('ADDON_LOADED', 'Blizzard_AuctionHouseUI'); EVENT('AUCTION_HOUSE_SHOW'); EVENT('ADDON_LOADED', 'Blizzard_AuctionHouseUI')")
        self.assertEqual(L.eval("ForeverArmouryLedgerTab.text"), "Ledger")
        self.assertTrue(L.eval("ForeverArmouryLedgerTab.points[1][2] == AuctionHouseFrame.AuctionsTab"))   # after the game's last tab
        self.assertEqual(L.eval("#AuctionHouseFrame.Tabs"), 3)                                           # the game's list of tabs left alone
        self.assertTrue(L.eval("ForeverArmouryLedgerTab.parent ~= AuctionHouseFrame"))
        # other addons' tabs (the library's): ours goes after the last of them, also when they are made later
        L.run("OTHER = { CreateFrame('Button', 'RXP'), CreateFrame('Button', 'Shopping') }; LibStub = { GetLibrary = function(self, name) if name == 'LibAHTab-1-0' then return { internalState = { Tabs = OTHER } } end end }")
        L.run("FA.PlaceLedgerTab()")
        self.assertTrue(L.eval("#ForeverArmouryLedgerTab.points == 1 and ForeverArmouryLedgerTab.points[1][2] == OTHER[2]"))
        L.run("OTHER[3] = CreateFrame('Button', 'Third'); FA.PlaceLedgerTab()")
        self.assertTrue(L.eval("ForeverArmouryLedgerTab.points[1][2] == OTHER[3]"))
        L.run("LibStub = { GetLibrary = function() error('no such library') end }; FA.PlaceLedgerTab()")
        self.assertTrue(L.eval("ForeverArmouryLedgerTab.points[1][2] == AuctionHouseFrame.AuctionsTab"))
        L.run("LibStub = nil; FA.PlaceLedgerTab()")
        self.assertFalse(L.eval("ForeverArmouryLedgerTabPage.shown"))
        if not made:
            self.assertEqual(L.eval("#AuctionHouseFrame.children"), 2)           # the tab and the page, made once

        # the tab clicked: the page is out over the window, the game's tabs look unselected
        L.run("TABLOG = {}; ForeverArmouryLedgerTab.scripts.OnClick()")
        self.assertTrue(L.eval("ForeverArmouryLedgerTabPage.shown"))
        log = L.eval("table.concat(TABLOG, ', ')")
        self.assertEqual(log, "deselect BuyTab, deselect SellTab, deselect AuctionsTab, select ForeverArmouryLedgerTab")
        self.assertEqual(L.eval("#ForeverArmouryLedgerTabPage.shownRows"), 10)
        self.assertEqual(L.eval("ForeverArmouryLedgerTabPage.rows[8].cells[5].text"), "Not checked yet")
        # a search's answer while it is up is drawn
        L.run("FA.Ledger.Seen(2244, 850000); FA.RefreshLedger()")
        self.assertEqual(L.eval("ForeverArmouryLedgerTabPage.rows[8].cells[5].text"), "Undercut by 5g")
        # one of the game's tabs clicked: the page goes, and the game's selection is drawn again
        L.run("TABLOG = {}; AuctionHouseFrame:SetDisplayMode({})")
        self.assertFalse(L.eval("ForeverArmouryLedgerTabPage.shown"))
        self.assertEqual(L.eval("table.concat(TABLOG, ', ')"), "deselect ForeverArmouryLedgerTab, update AuctionHouseFrame")
        L.run("TABLOG = {}; AuctionHouseFrame:SetDisplayMode({})")
        self.assertEqual(L.eval("#TABLOG"), 0)                                   # nothing to put away: the game's tabs are left alone
        # the part switched off: the tab says so and shows nothing; a page that is out is put away
        L.run("ForeverArmouryLedgerTab.scripts.OnClick(); FA.SetPart('ledger', false)")
        self.assertFalse(L.eval("ForeverArmouryLedgerTabPage.shown"))
        L.run("PRINTED = ''; ForeverArmouryLedgerTab.scripts.OnClick()")
        self.assertFalse(L.eval("ForeverArmouryLedgerTabPage.shown"))
        self.assertIn("The Ledger part is off.", L.eval("PRINTED"))

    def table(self):
        rows = self.rows()
        at = next(i for i, r in enumerate(rows) if r.kind == "words")
        cells = lambda r: [r.cells[i][1] for i in range(1, len(r.cells) + 1)]
        body = []
        for r in rows[at + 2:]:
            if r.kind != "cells":
                break
            body.append(cells(r))
        return cells(rows[at + 1]), body, rows

    def names(self):
        return [r[0] for r in self.table()[1]]

    def test_the_tabs_order_and_filters(self):
        tab = L.eval("FA.LedgerTab")
        self.assertEqual(self.names(), ["Krol Blade", "Arcanite Bar", "Thorium Bar x20"])       # the soonest to end first
        tab.Sort("left")
        self.assertEqual(self.names(), ["Thorium Bar x20", "Arcanite Bar", "Krol Blade"])
        tab.Sort("price")
        self.assertEqual(self.names(), ["Krol Blade", "Arcanite Bar", "Thorium Bar x20"])       # the dearest first
        tab.Sort("stand")
        self.assertEqual(self.names(), ["Thorium Bar x20", "Arcanite Bar", "Krol Blade"])       # the worst undercut first, the unchecked last
        tab.Sort("item")
        self.assertEqual(self.names(), ["Arcanite Bar", "Krol Blade", "Thorium Bar x20"])
        tab.Quick("under")
        self.assertEqual(self.names(), ["Thorium Bar x20"])
        tab.Quick("best")
        self.assertEqual(self.names(), ["Arcanite Bar"])
        tab.Quick("soon")
        self.assertEqual(self.names(), ["Arcanite Bar", "Krol Blade"])
        L.run("FA.Ledger.Seen(12360, 1)")
        tab.Quick("best")
        self.assertEqual(self.table()[2][7].left, "None of your auctions fit this filter.")
        tab.Quick("nonsense"); tab.Sort("nonsense")
        self.assertEqual((L.eval("FA.db.ledger.win.tquick"), L.eval("FA.db.ledger.win.tsort")), ("best", "item"))

    def test_the_tabs_columns_and_sections(self):
        tab = L.eval("FA.LedgerTab")
        tab.SetCol("trend", False); tab.SetCol("low", False); tab.SetCol("total", True); tab.SetCol("uc", True); tab.SetCol("checks", True); tab.SetCol("nonsense", True)
        header, body, _ = self.table()
        self.assertEqual(header, ["Item", "Your price", "Standing", "Time left", "Asking in all", "Undercut", "Checks"])
        self.assertEqual(body[2], ["Thorium Bar x20", "2g 75s", "Undercut by 35s", "24 hours", "55g", "50%", "2"])
        self.assertEqual(body[0][4:], ["90g", "-", "0"])
        tab.Sort("total"); tab.SetCol("total", False)
        self.assertEqual((L.eval("FA.db.ledger.win.tsort"), L.eval("FA.db.ledger.win.tdesc")), ("left", False))
        # the sections: figures four to a row, and the movers under the table
        tab.SetSec("waiting", False); tab.SetSec("stake", True); tab.SetSec("month", True); tab.SetSec("share", True); tab.SetSec("movers", True); tab.SetSec("nonsense", True)
        rows = self.rows()
        stats = [(r.left, r.right, r.sub, r.at) for r in rows if r.kind == "stat"]
        self.assertEqual(stats, [("Up for sale now", "3 auctions", "asking 176g in all", 1), ("Undercut right now", "1 of 3", "2 checked so far", 2),
                                 ("Ending soon", "2 auctions", "within 2 hours", 3), ("Deposits at stake", "0c", "lost if they don't sell", 4),
                                 ("Earned from auctions", "50s", "the last 30 days", 1), ("Time undercut", "33%", "the last 30 days", 2)])
        self.assertEqual([(r.left, r.right) for r in rows[-2:]], [("Price movers, 7 days", None), ("Thorium Bar", "Down 20%, from 3g to 2g 40s")])
        tab.Reset()
        self.assertEqual(self.table()[0], ["Item", "Your price", "Lowest other", "Trend, 7 days", "Standing", "Time left"])
        self.assertEqual(len([r for r in self.rows() if r.kind == "stat"]), 4)

    def test_the_lists_in_the_tab(self):
        L.run("if not ForeverArmouryLedgerTab then AuctionHouseFrame = CreateFrame('Frame', 'AuctionHouseFrame'); AuctionHouseFrame.AuctionsTab = CreateFrame('Button', 'AuctionsTab'); AuctionHouseFrame.Tabs = { CreateFrame('Button', 'BuyTab'), CreateFrame('Button', 'SellTab'), AuctionHouseFrame.AuctionsTab } end; FA.HookAuctionHouse(); ForeverArmouryLedgerTab.scripts.OnClick()")
        page = "ForeverArmouryLedgerTabPage"
        self.assertFalse(L.eval(page + ".lists.cols.shown"))
        L.run(page + ".rows[6].hits[6].scripts.OnClick()")                 # Columns
        self.assertEqual((L.eval(page + ".lists.cols.shown"), L.eval(page + ".lists.secs.shown")), (True, False))
        L.run(page + ".lists.cols.words[7].scripts.OnClick()")             # Asking in all
        self.assertEqual(L.eval(page + ".rows[7].cells[7].text"), "ASKING IN ALL")
        L.run(page + ".rows[6].hits[7].scripts.OnClick()")                 # Sections: the one list at a time
        self.assertEqual((L.eval(page + ".lists.cols.shown"), L.eval(page + ".lists.secs.shown")), (False, True))
        L.run(page + ".lists.secs.words[1].scripts.OnClick()")             # Up for sale now, off
        self.assertEqual(L.eval(page + ".rows[1].left.text"), "UNDERCUT RIGHT NOW")
        L.run(page + ".lists.secs.words[1].scripts.OnClick()")             # and on again
        L.run(page + ".rows[6].hits[7].scripts.OnClick()")
        self.assertFalse(L.eval(page + ".lists.secs.shown"))
        L.run(page + ".rows[7].hits[2].scripts.OnClick()")                 # the Your price heading
        self.assertEqual(L.eval(page + ".rows[8].cells[1].text"), "Krol Blade")
        L.run(page + ".rows[6].hits[2].scripts.OnClick()")                 # Undercut
        self.assertEqual(L.eval(page + ".rows[8].cells[1].text"), "Thorium Bar x20")
        L.run(page + ".lists.cols.reset.scripts.OnClick()")
        self.assertEqual(L.eval(page + ".rows[1].left.text"), "UP FOR SALE NOW")
        L.run("FA.ShowLedgerTab(false)")

    def test_time_left_in_words(self):
        left = L.eval("function(s) return FA.Ledger.TimeLeft({ ends = s and NOW + s }) end")
        self.assertEqual([left(s) for s in (None, -5, 600, 1800, 5399, 5400, 7200, 86400, 172800)],
                         ["-", "Ended", "Under 30 minutes", "1 hour", "1 hour", "2 hours", "2 hours", "24 hours", "48 hours"])


class UILedgerHome(unittest.TestCase):
    """The Overview's modules: what each shows, the slots they stand in, and Customize adding, removing, moving and resizing them."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)

    def setUp(self):
        L.run("AUCTION_RESET(); EVENT('AUCTION_HOUSE_CLOSED'); if ForeverArmouryLedger then if ForeverArmouryLedger.edit.label.text == 'Done' then ForeverArmouryLedger.edit.scripts.OnClick() end; ForeverArmouryLedger:Hide() end; FA.db.ledger.win = nil")
        L.run("EVENT('MERCHANT_SHOW'); PAY(50000); PAY(-20000); EVENT('MERCHANT_CLOSED'); EVENT('TRAINER_SHOW'); PAY(-10000); EVENT('TRAINER_CLOSED')")

    def mods(self, width=724):
        mods = L.eval("(FA.LedgerModules(nil, %d))" % width)
        return [mods[i] for i in range(1, len(mods) + 1)]

    def keys(self):
        return [m.key for m in self.mods()]

    def lines(self, m):
        return [(m.rows[i].left, m.rows[i].right) for i in range(1, len(m.rows) + 1)]

    def test_the_modules_it_starts_with(self):
        mods = self.mods()
        self.assertEqual([(m.key, m.col, m.row, m.across, m.down) for m in mods], [
            ("hand", 0, 0, 1, 1), ("net", 1, 0, 1, 1), ("cin", 2, 0, 1, 1), ("cout", 3, 0, 1, 1),
            ("from", 0, 1, 2, 3), ("went", 2, 1, 2, 3), ("chars", 0, 4, 2, 2)])
        self.assertEqual([(m.rows[1].left, m.rows[1].right, m.rows[1].sub) for m in mods[:4]], [
            ("Gold on hand", "102g", "1 character"), ("Net gold", "+2g", "the last 30 days"),
            ("Gross gold", "5g", "the last 30 days"), ("Expenses", "3g", "the last 30 days")])
        self.assertEqual(self.lines(mods[4]), [("Where gold came from", None), ("Sold to vendors", "5g")])
        self.assertEqual(self.lines(mods[5]), [("Where it went", None), ("Bought from vendors", "2g"), ("Training", "1g")])
        self.assertEqual([round(mods[5].rows[i].bar, 2) for i in (2, 3)], [0.67, 0.33])
        self.assertEqual(self.lines(mods[6]), [("Gold by character", None), ("Aldwyn", "102g")])
        # where they stand, in pixels: four slots across with a gutter, a module spanning two takes the gutter between
        self.assertEqual([(round(m.x), m.y, round(m.w), m.h) for m in mods[:5]], [(0, 0, 163, 70), (187, 0, 163, 70), (374, 0, 163, 70), (561, 0, 163, 70), (0, 80, 350, 230)])
        self.assertEqual(L.eval("select(2, FA.LedgerModules(nil, 724))"), 6 * 80 - 10)

    def test_one_day_and_custom_days(self):
        L.run("FA.LedgerRows('home'); FA.db.ledger.win.days = 1")
        self.assertEqual([(m.rows[1].left, m.rows[1].right, m.rows[1].sub) for m in self.mods()[1:4]], [
            ("Net gold", "+2g", "the last day"), ("Gross gold", "5g", "the last day"), ("Expenses", "3g", "the last day")])
        # the gold of two days ago, seen in custom days that hold it and not in ones that don't
        L.run("NOW = NOW + 2 * 86400; EVENT('MERCHANT_SHOW'); PAY(70000); EVENT('MERCHANT_CLOSED')")
        L.run("FA.ToggleLedger(); FA.db.ledger.win.days = 7; ForeverArmouryLedger.periods[6].scripts.OnClick()")
        self.addCleanup(L.run, "FA.db.ledger.win.days = 30; if ForeverArmouryLedger:IsShown() then FA.ToggleLedger() end")
        self.assertEqual(L.eval("FA.db.ledger.win.days"), -1)
        self.assertEqual(L.eval("math.floor((FA.db.ledger.win.to - FA.db.ledger.win.from) / 86400 + 0.5)"), 6)   # started as the 7 days shown
        self.assertTrue(L.eval("ForeverArmouryLedger.range.shown"))
        name = lambda days_back: L.eval("(function(t) return tonumber(os.date('%%d', t)) .. ' ' .. os.date('%%b', t) end)(NOW - %d * 86400)" % days_back)
        self.assertEqual(L.eval("ForeverArmouryLedger.range.to.label.text"), name(0))
        self.assertEqual(L.eval("ForeverArmouryLedger.range.from.label.text"), name(6))
        self.assertEqual(self.mods()[1].rows[1].right, "+9g")
        self.assertEqual(self.mods()[1].rows[1].sub, name(6) + " to " + name(0))
        # the end a day back: today's 7g is out, the 2g of two days ago in; the arrows can't go past today
        L.run("ForeverArmouryLedger.range.to.scripts.OnMouseWheel(nil, -1)")
        self.assertEqual(self.mods()[1].rows[1].right, "+2g")
        L.run("for i = 1, 3 do ForeverArmouryLedger.range.to.scripts.OnMouseWheel(nil, 1) end")
        self.assertEqual(L.eval("ForeverArmouryLedger.range.to.label.text"), name(0))
        # the start moved past the end takes the end with it: one day, today
        L.run("FA.db.ledger.win.from = FA.db.ledger.win.to; FA.RefreshLedger()")
        self.assertEqual((self.mods()[1].rows[1].right, self.mods()[1].rows[1].sub), ("+7g", name(0)))
        L.run("FA.db.ledger.win.to = FA.db.ledger.win.to - 86400; FA.db.ledger.win.from = FA.db.ledger.win.to; FA.RefreshLedger()")
        self.assertEqual(self.mods()[1].rows[1].right, "+0c")
        # a saved custom stretch that can't be is put back
        L.run("FA.db.ledger.win.from = 'x'; FA.RefreshLedger()")
        self.assertEqual(L.eval("FA.db.ledger.win.days"), 30)

    def test_net_gold_names_the_stretch_before(self):
        L.run("NOW = NOW + 31 * 86400; EVENT('MERCHANT_SHOW'); PAY(80000)")
        self.assertEqual(self.mods()[1].rows[1].sub, "6g more than last month")
        L.run("FA.db.ledger.win.days = 0")
        self.assertEqual(self.mods()[1].rows[1].sub, "all time")

    def test_the_other_modules(self):
        L.run("EVENT('AUCTION_HOUSE_SHOW'); UP(1, 12360, 'Arcanite Bar', 310000); UP(2, 12360, 'Arcanite Bar', 320000); LIST(); OWNED[1].status = 1; LIST(); FA.Ledger.Seen(12360, 300000)")
        L.run("TRADE = { who = 'Ilyra', give = 0, get = 0, theirs = {}, mine = { { name = 'Large Brilliant Shard', count = 4, id = 14344 } } }; EVENT('TRADE_ACCEPT_UPDATE', 1, 1); EVENT('UI_INFO_MESSAGE', 1, 'Trade complete.')")
        L.run("FA.LedgerRows('home'); FA.db.ledger.win.home = { 'look', 'trades', 'agold', 'sold', 'adep', 'under', 'up', 'rep:gout:kind', 'rep:pct:item', 'gone' }")
        mods = self.mods()
        self.assertEqual([m.key for m in mods], ["look", "trades", "agold", "sold", "adep", "under", "up", "rep:gout:kind", "rep:pct:item"])   # one it doesn't know is left out
        self.assertEqual(self.lines(mods[0]), [("Latest gold", None), ("Training", "-1g"), ("Bought from vendors", "-2g"), ("Sold to vendors", "+5g")])
        self.assertEqual(self.lines(mods[1]), [("Latest trades", None), ("Ilyra", "1 item")])
        stats = [(m.rows[1].left, m.rows[1].right, m.rows[1].sub) for m in mods[2:7]]
        self.assertEqual(stats, [("Earned from auctions", "31g", "the last 30 days"), ("Auctions sold", "All sold", "1 of 1 ended"),
                                 ("Deposits paid", "0c", "the last 30 days"), ("Time undercut", "100%", "from 1 check"), ("Up for sale now", "1 auction", "asking 32g in all")])
        self.assertEqual(self.lines(mods[7]), [("Where gold goes", "3g"), ("Bought from vendors", "2g"), ("Training", "1g")])
        self.assertEqual(self.lines(mods[8]), [("Share sold by item", "100%"), ("Arcanite Bar", "100%")])
        self.assertEqual(mods[8].rows[2].bar, 1)

    def test_add_remove_move_and_resize(self):
        home = L.eval("FA.LedgerHome")
        home.Remove("hand"); home.Remove("nothing")
        self.assertEqual(self.keys(), ["net", "cin", "cout", "from", "went", "chars"])
        home.Add("up"); home.Add("up"); home.Add("nonsense"); home.Add("rep:gnet:week")
        self.assertEqual(self.keys()[6:], ["up", "rep:gnet:week"])
        home.Move("up", "net")                                   # dropped on the first: it takes that place
        self.assertEqual(self.keys()[:3], ["up", "net", "cin"])
        home.Move("up", "cout")                                  # and forward: it takes the place the other had
        self.assertEqual(self.keys()[:4], ["net", "cin", "cout", "up"])
        home.Move("up", "up"); home.Move("up", "gone")
        self.assertEqual(self.keys()[:4], ["net", "cin", "cout", "up"])
        home.Resize("net", 2, 2); home.Resize("cin", 9, 0); home.Resize("gone", 2, 2)
        mods = self.mods()
        self.assertEqual([(m.key, m.col, m.row, m.across, m.down) for m in mods[:4]], [("net", 0, 0, 2, 2), ("cin", 0, 2, 4, 1), ("cout", 2, 0, 1, 1), ("up", 3, 0, 1, 1)])
        tray = home.Tray()
        self.assertEqual([tray[i].title for i in range(1, len(tray) + 1)], ["Gold on hand", "Latest gold", "Latest trades", "Earned from auctions", "Auctions sold", "Deposits paid",
                         "Time undercut", "Net gold each day", "Report: Where gold goes", "Report: Best sellers", "Report: Share sold by item"])
        home.Reset()
        self.assertEqual(self.keys(), ["hand", "net", "cin", "cout", "from", "went", "chars"])
        self.assertEqual(self.mods()[0].across, 1)

    def test_an_overview_kept_from_before_has_gold_on_hand_first_once(self):
        L.run("FA.LedgerRows('home'); FA.db.ledger.win.home = { 'chars', 'net', 'cin', 'hand' }; FA.db.ledger.win.handFirst = nil")
        self.assertEqual(self.keys(), ["chars", "hand", "cin", "net"])
        L.run("FA.db.ledger.win.home = { 'net', 'hand' }")   # put back by the player afterwards: left so
        self.assertEqual(self.keys(), ["net", "hand"])

    def test_a_drop_and_a_pull_of_the_corner_by_where_the_pointer_is(self):
        home = L.eval("FA.LedgerHome")
        self.assertEqual((home.At(10, 10, 724), home.At(600, 30, 724), home.At(400, 200, 724), home.At(175, 30, 724), home.At(600, 400, 724)), ("hand", "cout", "went", None, None))
        self.assertTrue(home.Drop("chars", 200, 30, 724))        # onto Net gold
        self.assertEqual(self.keys()[:3], ["hand", "chars", "net"])
        self.assertFalse(home.Drop("chars", 175, 30, 724))       # onto the gutter: nothing
        home.Reset()
        self.assertTrue(home.Span("hand", 300, 100, 724))         # the corner let go in the second slot across, the second down
        self.assertEqual((self.mods()[0].across, self.mods()[0].down), (2, 2))
        home.Span("hand", 700, 40, 724)
        self.assertEqual((self.mods()[0].across, self.mods()[0].down), (4, 1))
        home.Span("hand", -50, -50, 724)
        self.assertEqual((self.mods()[0].across, self.mods()[0].down), (1, 1))   # never less than a slot
        self.assertFalse(home.Span("gone", 10, 10, 724))

    def test_customize_in_the_window(self):
        L.run("FA.ToggleLedger()")
        label = lambda: L.eval("ForeverArmouryLedger.edit.label.text")
        self.assertEqual((label(), L.eval("ForeverArmouryLedger.edit.shown"), L.eval("ForeverArmouryLedger.reset.shown")), ("Customize", True, False))
        self.assertFalse(L.eval("ForeverArmouryLedger.mods[1].remove.shown"))
        self.assertEqual(L.eval("#ForeverArmouryLedger.shownRows"), 0)
        self.assertTrue(L.eval("ForeverArmouryLedger.mods[5].rows[2].shown"))
        L.run("ForeverArmouryLedger.edit.scripts.OnClick()")
        self.assertEqual((label(), L.eval("ForeverArmouryLedger.reset.shown")), ("Done", True))
        self.assertTrue(L.eval("ForeverArmouryLedger.mods[1].remove.shown"))
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[1].left.text"), "ADD A MODULE")
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[2].left.text"), "Latest gold")
        L.run("ForeverArmouryLedger.rows[2].scripts.OnMouseUp(ForeverArmouryLedger.rows[2])")       # the tray's first, clicked
        self.assertEqual(L.eval("FA.db.ledger.win.home[8]"), "look")
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[2].left.text"), "Latest trades")
        L.run("ForeverArmouryLedger.mods[2].remove.scripts.OnClick()")
        self.assertEqual(L.eval("FA.db.ledger.win.home[2]"), "cin")
        # dragged: the pointer let go over the first module, read against the grid's top left
        L.run("ForeverArmouryLedger.GetEffectiveScale = function() return 2 end; ForeverArmouryLedger.content.GetLeft = function() return 100 end; ForeverArmouryLedger.content.GetTop = function() return 900 end")
        L.run("GetCursorPosition = function() return 2 * (100 + 20), 2 * (900 - 20) end; ForeverArmouryLedger.mods[3].scripts.OnDragStop()")
        self.assertEqual((L.eval("FA.db.ledger.win.home[1]"), L.eval("FA.db.ledger.win.home[2]")), ("cout", "hand"))
        L.run("GetCursorPosition = function() return 2 * (100 + 300), 2 * (900 - 100) end; ForeverArmouryLedger.mods[1].grip.scripts.OnMouseDown(); local was = FA.RefreshLedger; local n = 0; FA.RefreshLedger = function() n = n + 1 end; ForeverArmouryLedger.mods[1].grip.scripts.OnMouseUp(); FA.RefreshLedger = was; CLICKED = n")
        self.assertEqual(L.eval("CLICKED"), 0)                                       # a click on the corner, no drag: nothing changes
        L.run("GetCursorPosition = function() return 2 * 100, 2 * 900 end; ForeverArmouryLedger.mods[1].grip.scripts.OnMouseDown(); GetCursorPosition = function() return 2 * (100 + 300), 2 * (900 - 100) end; ForeverArmouryLedger.mods[1].grip.scripts.OnMouseUp()")
        self.assertEqual((L.eval("FA.db.ledger.win.size.cout[1]"), L.eval("FA.db.ledger.win.size.cout[2]")), (2, 2))
        L.run("GetCursorPosition = nil; ForeverArmouryLedger.mods[1].grip.scripts.OnMouseUp()")   # a game that won't say where the pointer is: nothing
        # a module's rows that its slots don't hold are left out
        L.run("FA.LedgerHome.Resize('went', 2, 1); FA.RefreshLedger()")
        i = L.eval("(function() for i, m in ipairs(ForeverArmouryLedger.shownMods) do if m.key == 'went' then return i end end end)()")
        self.assertTrue(L.eval("ForeverArmouryLedger.mods[%d].rows[2].shown" % i))
        self.assertFalse(L.eval("ForeverArmouryLedger.mods[%d].rows[3].shown" % i))
        L.run("ForeverArmouryLedger.reset.scripts.OnClick(); ForeverArmouryLedger.edit.scripts.OnClick()")
        self.assertEqual((label(), L.eval("#ForeverArmouryLedger.shownMods"), L.eval("#ForeverArmouryLedger.shownRows")), ("Customize", 7, 0))
        L.run("ForeverArmouryLedger.tabs[2].scripts.OnClick()")
        self.assertFalse(L.eval("ForeverArmouryLedger.edit.shown"))
        L.run("ForeverArmouryLedger.tabs[1].scripts.OnClick(); FA.ToggleLedger()")

    def test_rows_side_by_side_and_the_next_under_the_tallest(self):
        L.run("""ROWS = { { kind = 'stat', at = 1, of = 4 }, { kind = 'stat', at = 2, of = 4 }, { kind = 'stat', at = 3, of = 4 }, { kind = 'stat', at = 4, of = 4 },
          { kind = 'head', at = 1, of = 2 }, { kind = 'line', bar = 1, at = 1, of = 2 }, { kind = 'head', at = 2, of = 2 }, { kind = 'line', bar = 1, at = 2, of = 2 },
          { kind = 'line', bar = 1, at = 2, of = 2 }, { kind = 'head' }, { kind = 'line', bar = 1 } }""")
        placed, total = L.eval("FA.LedgerLayout(ROWS, 724)")
        at = [(round(placed[i].x), placed[i].y) for i in range(1, 12)]
        self.assertEqual(at[:4], [(0, 0), (187, 0), (374, 0), (561, 0)])
        self.assertEqual(at[4:9], [(0, 70), (0, 100), (374, 70), (374, 100), (374, 129)])
        self.assertEqual(at[9], (0, 158))
        self.assertEqual(total, 158 + 30 + 29)


class UILedgerItems(unittest.TestCase):
    """Your items: the columns chosen, the order by a heading, the quick filters, and the list of columns in the window."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)

    def setUp(self):
        L.run("AUCTION_RESET(); if ForeverArmouryLedger then ForeverArmouryLedger:Hide() end; FA.db.ledger.win = nil; FA.LedgerRows('home')")
        # Arcanite Bar: 3 of 4 sold; Thorium Bar: 1 of 3 sold, undercut on every check; Rugged Leather: still up
        L.run("for i = 1, 4 do UP(i, 12360, 'Arcanite Bar', 300000) end; for i = 5, 7 do UP(i, 12359, 'Thorium Bar', 27500, 20) end; UP(8, 8170, 'Rugged Leather', 5000); LIST()")
        L.run("FA.Ledger.Seen(12359, 20000); FA.Ledger.Seen(12360, 400000)")
        L.run("for i = 1, 3 do OWNED[i].status = 1 end; OWNED[5].status = 1; EVENT('AUCTION_HOUSE_AUCTIONS_EXPIRED', 4); EVENT('AUCTION_CANCELED', 6); EVENT('AUCTION_HOUSE_AUCTIONS_EXPIRED', 7); DOWN(4); DOWN(6); DOWN(7); LIST()")
        L.run("FA.db.ledger.win.sub = 'summary'")

    def table(self):
        rows = L.eval("FA.LedgerRows('auctions')")
        rows = [rows[i] for i in range(1, len(rows) + 1)]
        at = next(i for i, r in enumerate(rows) if r.kind == "words")
        cells = lambda r: [r.cells[i][1] for i in range(1, len(r.cells) + 1)]
        return rows[at], cells(rows[at + 1]), [cells(r) if r.kind == "cells" else r.left for r in rows[at + 2:]], rows[at + 1]

    def names(self):
        return [r[0] if isinstance(r, list) else r for r in self.table()[2]]

    def test_the_order_by_a_heading(self):
        items = L.eval("FA.LedgerItems")
        self.assertEqual(self.names(), ["Arcanite Bar", "Thorium Bar", "Rugged Leather"])          # most gold first to start
        header = self.table()[3]
        self.assertEqual([header.cells[i].sorted for i in range(1, 8)], [None, None, None, None, None, None, "desc"])
        items.Sort("earned")
        self.assertEqual(self.names(), ["Rugged Leather", "Thorium Bar", "Arcanite Bar"])          # the same heading again: turned round
        items.Sort("uc")
        self.assertEqual(self.names(), ["Thorium Bar", "Arcanite Bar", "Rugged Leather"])          # another: highest first
        items.Sort("item")
        self.assertEqual(self.names(), ["Arcanite Bar", "Rugged Leather", "Thorium Bar"])          # names from A
        self.assertEqual(self.table()[3].cells[1].sorted, "asc")
        items.Sort("item")
        self.assertEqual(self.names(), ["Thorium Bar", "Rugged Leather", "Arcanite Bar"])
        items.Sort("nonsense")
        self.assertEqual(L.eval("FA.db.ledger.win.isort"), "item")

    def test_the_quick_filters(self):
        items = L.eval("FA.LedgerItems")
        items.Quick("well")
        self.assertEqual(self.names(), ["Arcanite Bar"])
        items.Quick("dead")
        self.assertEqual(self.names(), ["Thorium Bar"])
        items.Quick("under")
        self.assertEqual(self.names(), ["Thorium Bar"])
        items.Quick("slow")
        self.assertEqual(self.names(), ["None of your items fit this filter."])
        words = self.table()[0].words
        self.assertEqual([bool(words[i][2]) for i in range(1, 7)], [False, False, True, False, False, False])
        items.Quick("nonsense")
        self.assertEqual(L.eval("FA.db.ledger.win.quick"), "slow")
        items.Quick("all")
        self.assertEqual(len(self.names()), 3)

    def test_the_columns_chosen(self):
        items = L.eval("FA.LedgerItems")
        items.Set("dep", False); items.Set("trend", False); items.Set("live", True); items.Set("avg", True); items.Set("nonsense", True)
        _, header, rows, head = self.table()
        self.assertEqual(header, ["Item", "What happened", "Auctions", "Undercut", "Earned", "Usual price", "Up now"])   # where the list has them
        self.assertEqual(rows[0], ["Arcanite Bar", "8 in 10 sold", "3 of 4", "0%", "90g", "30g", "0"])
        self.assertEqual(rows[2], ["Rugged Leather", "Still up", "0 of 1", "-", "-", "-", "1"])
        self.assertEqual([round(head.cols[i], 3) for i in range(1, 8)], [0.27] + [round(0.73 / 6, 3)] * 6)
        items.Set("expired", True); items.Set("cancelled", True); items.Set("trend", True)
        self.assertEqual(len(self.table()[1]), 9)                         # eight and the item: no more
        self.assertFalse(items.Shown("trend"))
        items.Sort("live"); items.Set("live", False)
        self.assertEqual((L.eval("FA.db.ledger.win.isort"), L.eval("FA.db.ledger.win.idesc")), ("earned", True))   # the heading it was sorted by is gone
        L.run("FA.db.ledger.win.icols = { 'gone', 'uc' }")
        self.assertEqual(self.table()[1], ["Item", "Undercut"])
        items.Reset()
        self.assertEqual(self.table()[1], ["Item", "What happened", "Auctions", "Price trend", "Undercut", "Deposits", "Earned"])

    def test_in_the_window(self):
        L.run("FA.ToggleLedger(); ForeverArmouryLedger.tabs[4].scripts.OnClick()")
        row = lambda n: "ForeverArmouryLedger.rows[%d]" % n
        self.assertFalse(L.eval("ForeverArmouryLedger.pick.shown"))
        self.assertEqual(L.eval(row(8) + ".cells[1].text"), "Arcanite Bar")
        self.assertTrue(L.eval(row(7) + ".arrow.shown"))
        L.run(row(7) + ".hits[5].scripts.OnClick()")                      # the Undercut heading clicked
        self.assertEqual(L.eval(row(8) + ".cells[1].text"), "Thorium Bar")
        L.run(row(6) + ".hits[2].scripts.OnClick()")                      # Selling well
        self.assertEqual((L.eval(row(8) + ".cells[1].text"), L.eval(row(9) + ".shown")), ("Arcanite Bar", False))
        L.run(row(6) + ".hits[1].scripts.OnClick(); " + row(6) + ".hits[6].scripts.OnClick()")   # All, then Columns
        self.assertTrue(L.eval("ForeverArmouryLedger.pick.shown"))
        self.assertEqual(L.eval("ForeverArmouryLedger.pick.words[7].label.text"), "Usual price")
        L.run("ForeverArmouryLedger.pick.words[7].scripts.OnClick(); ForeverArmouryLedger.pick.words[1].scripts.OnClick()")
        self.assertEqual([L.eval(row(7) + ".cells[%d].text" % i) for i in (2, 7)], ["AUCTIONS", "USUAL PRICE"])
        self.assertFalse(L.eval(row(7) + ".cells[8].shown"))
        L.run("ForeverArmouryLedger.pick.reset.scripts.OnClick()")
        self.assertEqual(L.eval(row(7) + ".cells[2].text"), "WHAT HAPPENED")
        L.run("ForeverArmouryLedger.subs[2].scripts.OnClick()")           # a page without the table: the list goes
        self.assertFalse(L.eval("ForeverArmouryLedger.pick.shown"))
        L.run("ForeverArmouryLedger.subs[1].scripts.OnClick()")
        self.assertFalse(L.eval("ForeverArmouryLedger.pick.shown"))       # and stays shut on the way back
        self.assertFalse(L.eval("(function() local h = " + row(5) + ".hits[1]; return h ~= nil and h.shown ~= false end)()"))               # a row that isn't a table's has nothing to click in it
        L.run("FA.ToggleLedger()")


class UILedgerCharts(unittest.TestCase):
    """The price lines: their points in a box, the trend's line in a table's cell, and the chart on an item's page."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)

    def setUp(self):
        L.run("AUCTION_RESET(); if ForeverArmouryLedger then ForeverArmouryLedger:Hide() end; FA.db.ledger.win = nil; FA.LedgerRows('home')")
        L.run("UP(1, 12360, 'Arcanite Bar', 310000); UP(2, 12359, 'Thorium Bar', 27500, 20); LIST()")
        L.run("FA.Ledger.Seen(12360, 300000); NOW = NOW + 86400; FA.Ledger.Seen(12360, 360000); NOW = NOW + 3 * 86400; FA.Ledger.Seen(12360, 330000)")

    def test_the_points_of_a_line(self):
        pts = L.eval("FA.LedgerSpark(FA.Ledger.Trend(12360, 7), 100, 20)")
        self.assertEqual([(round(pts[i][1], 1), round(pts[i][2], 1)) for i in (1, 2, 3)], [(0, 18), (25, 2), (100, 10)])   # by the day across, the highest at the top
        pts = L.eval("FA.LedgerSpark({ series = { 5, 5 }, at = { 0, 2 } }, 60, 20)")
        self.assertEqual([(pts[i][1], pts[i][2]) for i in (1, 2)], [(0, 10), (60, 10)])                                     # a level price along the middle

    def test_the_rows_carry_the_trend_to_draw(self):
        L.run("FA.db.ledger.win.sub = 'summary'")
        rows = L.eval("FA.LedgerRows('auctions')")
        self.assertEqual(rows[8].cells[1][1], "Arcanite Bar")
        self.assertEqual((rows[8].cells[4][1], rows[8].cells[4].spark.pct), ("Up 10%", 10))
        self.assertEqual(rows[9].cells[4].spark, None)                    # no trend, no line
        L.run("FA.db.ledger.win.sub = 'items'")
        rows = L.eval("FA.LedgerRows('auctions')")
        self.assertEqual((rows[3].kind, rows[3].left, rows[3].right, rows[3].spark.days), ("chart", "Price trend", "Up 10%, from 30g to 33g", 3))
        self.assertEqual((rows[7].kind, rows[7].right), ("line", "Not seen on two days yet"))
        tab = L.eval("FA.LedgerTabRows()")
        self.assertEqual((tab[8].cells[1][1], tab[8].cells[4].spark.pct), ("Arcanite Bar", 10))

    def test_the_lines_drawn_in_the_window(self):
        L.run("FA.ToggleLedger(); ForeverArmouryLedger.tabs[4].scripts.OnClick(); ForeverArmouryLedger.subs[1].scripts.OnClick()")
        row = lambda n: "ForeverArmouryLedger.rows[%d]" % n
        self.assertEqual((L.eval(row(8) + ".drawn"), L.eval("#" + row(8) + ".lines")), (2, 2))   # three prices: two strokes
        self.assertEqual(L.eval(row(9) + ".drawn"), 0)
        L.run("for i = 5, 8 do FA.LedgerItems.Set(FA.LedgerItems.ORDER[i + 2], true) end; FA.RefreshLedger()")
        self.assertEqual(L.eval(row(8) + ".drawn"), 0)                    # eight columns: too narrow for a line, the words stay
        self.assertFalse(L.eval(row(8) + ".lines[1].shown"))
        L.run("FA.LedgerItems.Reset(); ForeverArmouryLedger.subs[3].scripts.OnClick()")
        self.assertEqual((L.eval(row(3) + ".drawn"), L.eval(row(3) + ".left.text")), (2, "Price trend"))
        L.run("ForeverArmouryLedger.tabs[2].scripts.OnClick()")
        self.assertFalse(L.eval(row(3) + ".shown"))                       # a page without the row: it is put away, its strokes with it
        L.run("ForeverArmouryLedger.tabs[4].scripts.OnClick(); ForeverArmouryLedger.subs[2].scripts.OnClick(); FA.Ledger.Add('other', 5); FA.Ledger.Add('other', 6); ForeverArmouryLedger.tabs[2].scripts.OnClick()")
        self.assertEqual(L.eval(row(3) + ".drawn"), 0)                    # the row used for something else: its strokes put away
        self.assertFalse(L.eval(row(3) + ".lines[1].shown"))
        L.run("ForeverArmouryLedger.subs[3].scripts.OnClick()")
        # a client that draws no lines: the words alone, and no error
        L.run("ForeverArmouryLedger.tabs[4].scripts.OnClick(); for _, r in ipairs(ForeverArmouryLedger.rows) do r.CreateLine = false; r.lines = {} end; FA.RefreshLedger()")
        self.assertEqual((L.eval(row(3) + ".drawn"), L.eval(row(3) + ".right.text")), (0, "Up 10%, from 30g to 33g"))
        L.run("for _, r in ipairs(ForeverArmouryLedger.rows) do r.CreateLine = nil end; ForeverArmouryLedger.subs[1].scripts.OnClick(); FA.ToggleLedger()")


class UILedgerCalendar(unittest.TestCase):
    """The calendar module of the Overview and what is worth knowing about an item."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)

    def setUp(self):
        L.run("AUCTION_RESET(); if ForeverArmouryLedger then ForeverArmouryLedger:Hide() end; FA.db.ledger.win = nil; FA.LedgerRows('home')")

    def test_the_net_of_each_day(self):
        L.run("FA.Ledger.Add('vendor', 50000); FA.Ledger.Add('repair', -20000); NOW = NOW + 86400; FA.Ledger.Add('repair', -70000); NOW = NOW + 2 * 86400; FA.Ledger.Add('quest', 1180000)")
        days = L.eval("FA.Ledger.Daily(7)")
        self.assertEqual([days[i].net for i in range(1, 8)], [0, 0, 0, 30000, -70000, 0, 1180000])
        self.assertEqual([(days[i].wd - days[i - 1].wd) % 7 for i in range(2, 8)], [1] * 6)      # a day after a day
        self.assertEqual(days[7].day, int(L.eval("date('%d', NOW)")))
        self.assertEqual([L.eval("FA.Ledger.Daily(3, 'Nobody-Nowhere')")[i].net for i in (1, 2, 3)], [0, 0, 0])

    def test_the_calendar_module(self):
        L.run("FA.Ledger.Add('vendor', 50000); NOW = NOW + 86400; FA.Ledger.Add('repair', -70000); NOW = NOW + 86400; FA.Ledger.Add('quest', 1180000); FA.Ledger.Add('vendor', 40)")
        home = L.eval("FA.LedgerHome")
        self.assertFalse(L.eval("FA.LedgerHome.Has('cal')"))
        home.Add("cal")
        L.run("MODS_NOW = FA.LedgerModules(nil, 724); for _, m in ipairs(MODS_NOW) do if m.key == 'cal' then CAL = m end end")
        rows = L.eval("CAL.rows")
        self.assertEqual((L.eval("CAL.title"), rows[1].kind, rows[1].left), ("Net gold each day", "head", "Net gold each day"))
        self.assertEqual(rows[1].right, L.eval("(function() local d = FA.Ledger.Daily(30); return d[1].day .. ' ' .. d[1].month .. ' to ' .. d[30].day .. ' ' .. d[30].month end)()"))
        self.assertEqual([rows[2].cells[i][1] for i in (1, 7)], ["Mon", "Sun"])
        weeks = [rows[i] for i in range(3, len(rows) + 1)]
        self.assertTrue(all(w.kind == "week" for w in weeks) and 5 <= len(weeks) <= 6)
        days = [d for w in weeks for d in (w.days[i] for i in range(1, 8)) if d]
        self.assertEqual(len(days), 30)
        self.assertEqual([(d.text, round(d.alpha, 2)) for d in days[-3:]], [("5g", 0.15), ("-7g", 0.16), ("118g", 0.82)])
        self.assertEqual((days[0].text, days[0].alpha), ("", 0.06))                      # a day with nothing: faint, no figure
        self.assertEqual(L.eval("FA.LedgerLayout(CAL.rows, CAL.w)") is not None, True)
        self.assertLessEqual(30 + 24 + 29 * len(weeks), L.eval("CAL.h") + 1)             # the weeks fit the module
        # the stretch the window is on: a week is a week
        L.run("FA.db.ledger.win.days = 7; for _, m in ipairs(FA.LedgerModules(nil, 724)) do if m.key == 'cal' then CAL = m end end")
        self.assertEqual(sum(1 for w in range(3, L.eval("#CAL.rows") + 1) for i in range(1, 8) if L.eval("CAL.rows[%d].days[%d]" % (w, i))), 7)

    def test_the_calendar_drawn(self):
        L.run("FA.Ledger.Add('quest', 1180000); FA.LedgerHome.Reset(); for _, k in ipairs({ 'net', 'hand', 'cin', 'cout', 'from', 'went', 'chars' }) do FA.LedgerHome.Remove(k) end; FA.LedgerHome.Add('cal'); FA.ToggleLedger()")
        mod = "ForeverArmouryLedger.mods[1]"
        self.assertEqual((L.eval(mod + ".key"), L.eval(mod + ".rows[1].left.text")), ("cal", "NET GOLD EACH DAY"))
        last = L.eval("(function() local m = %s; for n = #m.rows, 1, -1 do if m.rows[n].shown then return n end end end)()" % mod)
        wd = L.eval("FA.Ledger.Daily(1)[1].wd")
        self.assertEqual(L.eval("%s.rows[%d].cells[%d].text" % (mod, last, wd)), "118g")
        self.assertEqual(L.eval("%s.rows[%d].dayText[%d].text" % (mod, last, wd)), str(int(L.eval("date('%d', NOW)"))))
        self.assertTrue(L.eval("%s.rows[%d].dayBg[%d].shown" % (mod, last, wd)))
        # the row used for something else: its squares put away
        L.run("FA.LedgerHome.Remove('cal'); FA.LedgerHome.Add('from'); FA.RefreshLedger()")
        self.assertFalse(L.eval("%s.rows[%d].shown and %s.rows[%d].dayBg[%d].shown" % (mod, last, mod, last, wd)))
        L.run("FA.LedgerHome.Reset(); FA.ToggleLedger()")

    def say(self, name):
        return L.eval("(function() for _, it in ipairs(FA.Ledger.Items(nil)) do if it.name == '%s' then return it.say end end end)()" % name)

    def test_what_is_worth_knowing(self):
        # sold at 3g and under, run out twice over it
        L.run("UP(1, 12359, 'Thorium Bar', 30000); UP(2, 12359, 'Thorium Bar', 28000); UP(3, 12359, 'Thorium Bar', 35000); UP(4, 12359, 'Thorium Bar', 36000); LIST()")
        self.assertEqual(self.say("Thorium Bar"), None)
        L.run("DOWN(1); DOWN(2); LIST(); NOW = NOW + 2 * 86400; DOWN(3); DOWN(4); LIST()")
        self.assertEqual(self.say("Thorium Bar"), "Has not sold over 3g")
        # run out more often than sold
        L.run("UP(5, 2244, 'Krol Blade', 900000); LIST(); DOWN(5); LIST(); for i = 6, 8 do UP(i, 2244, 'Krol Blade', 800000) end; LIST(); NOW = NOW + 2 * 86400; for i = 6, 8 do DOWN(i) end; LIST()")
        self.assertEqual(self.say("Krol Blade"), "Expires more often than it sells")
        # nearly always sells
        L.run("for i = 10, 14 do UP(i, 12360, 'Arcanite Bar', 310000) end; LIST(); for i = 10, 14 do DOWN(i) end; LIST()")
        self.assertEqual(self.say("Arcanite Bar"), "Nearly always sells")
        # undercut most of the time comes before it
        L.run("UP(20, 12360, 'Arcanite Bar', 310000); LIST(); for i = 1, 5 do AUC().checks = 5; AUC().under = 4 end")
        self.assertEqual(self.say("Arcanite Bar"), "Undercut most of the time")
        # the day it sells best: four sold posted today, four run out posted three days on
        L.run("for i = 30, 33 do UP(i, 8, 'Runecloth', 19000) end; LIST(); for i = 30, 33 do DOWN(i) end; LIST(); NOW = NOW + 3 * 86400")
        L.run("for i = 34, 37 do UP(i, 8, 'Runecloth', 19000) end; LIST(); NOW = NOW + 2 * 86400; for i = 34, 37 do DOWN(i) end; LIST()")
        self.assertRegex(self.say("Runecloth"), r"^Sells best posted on \w+day$")

    def test_the_worth_knowing_column(self):
        L.run("UP(1, 12359, 'Thorium Bar', 30000); UP(2, 12359, 'Thorium Bar', 28000); UP(3, 12359, 'Thorium Bar', 35000); UP(4, 12359, 'Thorium Bar', 36000); UP(5, 2244, 'Krol Blade', 900000); LIST()")
        L.run("DOWN(1); DOWN(2); LIST(); NOW = NOW + 2 * 86400; DOWN(3); DOWN(4); LIST()")
        items = L.eval("FA.LedgerItems")
        self.assertEqual(items.Title("say"), "Worth knowing")
        self.assertFalse(items.Shown("say"))
        items.Set("say", True)
        L.run("FA.db.ledger.win.sub = 'summary'; ROWS = FA.LedgerRows('auctions')")
        head = L.eval("(function() for i, r in ipairs(ROWS) do if r.kind == 'cells' and r.header then return i end end end)()")
        n = L.eval("#ROWS[%d].cells" % head)
        self.assertEqual(L.eval("ROWS[%d].cells[%d][1]" % (head, n)), "Worth knowing")
        said = {L.eval("ROWS[%d].cells[1][1]" % i): L.eval("ROWS[%d].cells[%d][1]" % (i, n)) for i in (head + 1, head + 2)}
        self.assertEqual(said, {"Thorium Bar": "Has not sold over 3g", "Krol Blade": "-"})
        self.assertGreater(L.eval("ROWS[%d].cols[%d]" % (head, n)), 2 * L.eval("ROWS[%d].cols[2]" % head))    # room for a sentence
        items.Reset()


class UILedgerRules(unittest.TestCase):
    """Your items narrowed by the player's own rules, and the auction house tab's panel about the auction clicked."""

    @classmethod
    def setUpClass(cls):
        L.run(LEDGER_STUB)
        L.run(AUCTION_STUB)
        L.run("FA.Ledger.Hook()")

    def setUp(self):
        L.run("AUCTION_RESET(); C_Item = nil; if ForeverArmouryLedger then ForeverArmouryLedger:Hide() end; FA.db.ledger.win = nil; FA.LedgerRows('home'); FA.LedgerTab.Reset()")
        # Arcanite Bar: 2 sold of 2, 62g earned. Thorium Bar: 1 sold of 3 ended, 3g earned. Krol Blade: still up.
        L.run("UP(1, 12360, 'Arcanite Bar', 310000); UP(2, 12360, 'Arcanite Bar', 310000); UP(3, 12359, 'Thorium Bar', 30000); UP(4, 12359, 'Thorium Bar', 35000); UP(5, 12359, 'Thorium Bar', 36000); UP(6, 2244, 'Krol Blade', 900000, 1, 10 * 86400); LIST()")
        L.run("OWNED[1].status = 1; OWNED[2].status = 1; OWNED[3].status = 1; LIST(); DOWN(1); DOWN(2); DOWN(3); LIST(); NOW = NOW + 2 * 86400; DOWN(4); DOWN(5); LIST()")
        L.run("FA.db.ledger.win.sub = 'summary'")

    def names(self):
        L.run("ROWS = FA.LedgerRows('auctions')")
        head = L.eval("(function() for i, r in ipairs(ROWS) do if r.kind == 'cells' and r.header then return i end end end)()")
        return [L.eval("ROWS[%d].cells[1][1]" % i) for i in range(head + 1, L.eval("#ROWS") + 1) if L.eval("ROWS[%d].kind" % i) == "cells"]

    def test_rules_narrow_the_items(self):
        items = L.eval("FA.LedgerItems")
        self.assertEqual(self.names(), ["Arcanite Bar", "Thorium Bar", "Krol Blade"])
        self.assertTrue(items.AddRule("earned", "over", "5"))
        self.assertEqual(self.names(), ["Arcanite Bar"])
        self.assertEqual(items.RuleText(items.Rules()[1]), "Earned over 5g")
        items.RemoveRule(1)
        self.assertTrue(items.AddRule("what", "under", 50))                     # the share sold: one not ended yet has none, and fits no rule
        self.assertEqual(self.names(), ["Thorium Bar"])
        self.assertEqual(items.RuleText(items.Rules()[1]), "Share sold under 50%")
        self.assertTrue(items.AddRule("expired", "over", 1.5))                  # every rule has to fit
        self.assertEqual((self.names(), items.RuleText(items.Rules()[2])), (["Thorium Bar"], "Expired over 1.5"))
        self.assertTrue(items.AddRule("earned", "over", 10))
        self.assertEqual(self.names(), [])
        self.assertEqual(L.eval("ROWS[#ROWS].left"), "None of your items fit this filter.")
        # what isn't a rule is refused; six at most
        for bad in (("say", "over", 1), ("earned", "about", 1), ("earned", "over", "lots"), ("earned", "over", None), ("nonsense", "over", 1)):
            self.assertFalse(items.AddRule(*bad))
        for i in range(3):
            self.assertTrue(items.AddRule("live", "under", 100))
        self.assertFalse(items.AddRule("live", "under", 100))
        self.assertEqual(L.eval("#FA.LedgerItems.Rules()"), 6)
        L.run("FA.db.ledger.win.rules[7] = { k = 'gone', op = 'over', val = 1 }; FA.db.ledger.win.rules[8] = 'x'")   # a kept rule that means nothing is dropped
        self.assertEqual(L.eval("#FA.LedgerItems.Rules()"), 6)
        items.Reset()
        self.assertEqual((L.eval("#FA.LedgerItems.Rules()"), self.names()), (0, ["Arcanite Bar", "Thorium Bar", "Krol Blade"]))

    def test_the_rules_in_the_window(self):
        L.run("FA.ToggleLedger(); ForeverArmouryLedger.tabs[4].scripts.OnClick(); ForeverArmouryLedger.subs[1].scripts.OnClick()")
        w = "ForeverArmouryLedger"
        tools = L.eval("(function() for i, r in ipairs(%s.shownRows) do if r.tools then return i end end end)()" % w)
        word = lambda label: L.eval("(function() for i, wd in ipairs(%s.shownRows[%d].words) do if wd[1]:find('^%s') then return i end end end)()" % (w, tools, label))
        click = lambda label: L.run("%s.rows[%d].hits[%d].scripts.OnClick()" % (w, tools, word(label)))
        self.assertFalse(L.eval(w + ".rules.shown"))
        click("Columns"); click("Rules")
        self.assertEqual((L.eval(w + ".rules.shown"), L.eval(w + ".pick.shown")), (True, False))      # one of the two at a time
        self.assertEqual((L.eval(w + ".rules.col.label.text"), L.eval(w + ".rules.op.label.text"), L.eval(w + ".rules.unit.text"), L.eval(w + ".rules.hint.text")), ("Earned", "is over", "gold", "No rules yet."))
        # the amount typed, Add rule
        L.run(w + ".rules.amount.GetText = function() return '5' end; " + w + ".rules.add.scripts.OnClick()")
        self.assertEqual((L.eval(w + ".rules.list[1].label.text"), L.eval(w + ".rules.list[1].shown"), L.eval(w + ".rules.list[2].shown")), ("Earned over 5g", True, False))
        self.assertEqual(L.eval("%s.shownRows[%d].words[%d][1]" % (w, tools, word("Rules"))), "Rules (1)")
        self.assertEqual(L.eval("%s.rows[%d].cells[1].text" % (w, tools + 2)), "Arcanite Bar")
        self.assertFalse(L.eval("%s.rows[%d].shown" % (w, tools + 3)))
        # another figure from the list, under, and Enter in the box
        L.run(w + ".rules.col.scripts.OnClick()")
        self.assertEqual([L.eval("%s.menu.words[%d].label.text" % (w, i)) for i in (1, 2, 3)], ["Share sold", "Auctions", "Price trend"])
        L.run(w + ".menu.words[1].scripts.OnClick(); " + w + ".rules.op.scripts.OnClick()")
        self.assertEqual((L.eval(w + ".rules.col.label.text"), L.eval(w + ".rules.op.label.text"), L.eval(w + ".rules.unit.text"), L.eval(w + ".rules.shown")), ("Share sold", "is under", "%", True))
        L.run(w + ".rules.amount.GetText = function() return 'many' end; " + w + ".rules.amount.scripts.OnEnterPressed(" + w + ".rules.amount)")
        self.assertEqual(L.eval("#FA.LedgerItems.Rules()"), 1)                                          # not an amount: no rule
        L.run(w + ".rules.amount.GetText = function() return '101' end; " + w + ".rules.amount.scripts.OnEnterPressed(" + w + ".rules.amount)")
        self.assertEqual((L.eval(w + ".rules.list[2].label.text"), L.eval(w + ".rules.hint.text")), ("Share sold under 101%", "Click a rule to remove it."))
        # a rule clicked is taken out
        L.run(w + ".rules.list[1].scripts.OnClick()")
        self.assertEqual((L.eval(w + ".rules.list[1].label.text"), L.eval(w + ".rules.list[2].shown")), ("Share sold under 101%", False))
        self.assertEqual(L.eval("%s.rows[%d].cells[1].text" % (w, tools + 3)), "Thorium Bar")
        click("Rules")
        self.assertFalse(L.eval(w + ".rules.shown"))
        L.run("ForeverArmouryLedger.rules.amount.GetText = nil; ForeverArmouryLedger.tabs[2].scripts.OnClick()")
        self.assertFalse(L.eval(w + ".rules.shown"))                                                    # another page: put away
        L.run("FA.LedgerItems.Reset(); FA.ToggleLedger()")

    def tab(self):
        L.run("TROWS = FA.LedgerTabRows()")
        return L.eval("TROWS")

    def lefts(self):
        rows = self.tab()
        return [rows[i].left for i in range(1, L.eval("#TROWS") + 1)]

    def test_the_tabs_panel_about_an_auction(self):
        L.run("UP(7, 12359, 'Thorium Bar', 27500, 20); LIST(); FA.Ledger.Seen(12359, 240000); NOW = NOW - 6 * 86400; FA.Ledger.Seen(12359, 300000); NOW = NOW + 6 * 86400")
        rows = self.tab()
        n = L.eval("#TROWS")
        self.assertEqual((rows[n].kind, rows[n - 1].cells[1][1]), ("cells", "Thorium Bar x20"))        # nothing clicked: no panel
        self.assertEqual(rows[n - 1].cells[1][2], None)
        L.run("TROWS[#TROWS - 1].click()")
        rows = self.tab()
        at = next(i for i in range(1, L.eval("#TROWS") + 1) if rows[i].kind == "head" and rows[i].left == "About Thorium Bar")
        self.assertEqual((rows[at + 1].kind, rows[at + 1].left, rows[at + 1].right, rows[at + 1].spark.pct), ("chart", "Lowest price, last 7 days", "Down 20%, from 30g to 24g", -20))
        self.assertEqual((rows[at + 2].left, rows[at + 2].right), ("From your ledger, last 30 days", "3 in 10 sold, usually at 3g"))
        self.assertEqual((rows[at + 3].left, rows[at + 3].right), ("Worth knowing", "-"))   # three ended: too few to say
        self.assertEqual(rows[at + 4].words[1][1], "Open in the Ledger window")
        self.assertTrue(L.eval("TROWS[%d].cells[1][2] ~= nil and TROWS[%d].cells[1][2] == nil" % (at - 2, at - 1)))                              # the one clicked is marked
        # the word opens the window on the items' pages
        L.run("TROWS[%d].words[1][3]()" % (at + 4))
        self.assertEqual((L.eval("ForeverArmouryLedger.shown"), L.eval("FA.db.ledger.win.tab"), L.eval("FA.db.ledger.win.sub")), (True, "auctions", "items"))
        L.run("FA.ToggleLedger()")
        # one with no price seen and nothing ended
        L.run("for i, r in ipairs(TROWS) do if r.kind == 'cells' and not r.header and r.cells[1][1] == 'Krol Blade' then r.click() end end")
        rows = self.tab()
        at = next(i for i in range(1, L.eval("#TROWS") + 1) if rows[i].kind == "head" and rows[i].left == "About Krol Blade")
        self.assertEqual([(rows[at + i].kind, rows[at + i].right) for i in (1, 2, 3)], [("line", "Not seen on two days yet"), ("line", "None ended yet"), ("line", "-")])
        # clicked again: put away; and when the auction is gone
        L.run("for i, r in ipairs(TROWS) do if r.kind == 'cells' and not r.header and r.cells[1][1] == 'Krol Blade' then r.click() end end")
        self.assertNotIn("About Krol Blade", self.lefts())
        L.run("for i, r in ipairs(TROWS) do if r.kind == 'cells' and not r.header and r.cells[1][1] == 'Thorium Bar x20' then r.click() end end")
        self.assertIn("About Thorium Bar", self.lefts())
        L.run("DOWN(7); LIST()")
        self.assertFalse(any(str(x).startswith("About") for x in self.lefts()))

    def test_the_tab_scrolls_keeps_the_saved_records_clean_and_lines_every_lit_word(self):
        L.run("for i = 20, 49 do UP(i, 12359, 'Thorium Bar', 27500 + i, 20) end; LIST(); FA.Ledger.Seen(12359, 240000); NOW = NOW - 6 * 86400; FA.Ledger.Seen(12359, 300000); NOW = NOW + 6 * 86400")
        L.run("if not ForeverArmouryLedgerTab then AuctionHouseFrame = CreateFrame('Frame', 'AuctionHouseFrame'); AuctionHouseFrame.AuctionsTab = CreateFrame('Button', 'AuctionsTab'); AuctionHouseFrame.Tabs = { CreateFrame('Button', 'BuyTab'), CreateFrame('Button', 'SellTab'), AuctionHouseFrame.AuctionsTab } end; FA.HookAuctionHouse(); ForeverArmouryLedgerTab.scripts.OnClick()")
        page = "ForeverArmouryLedgerTabPage"
        # the trend is drawn, and is not left on the records that are saved
        self.assertTrue(L.eval("(function() for _, r in ipairs(%s.shownRows) do if r.kind == 'cells' and not r.header and r.cells[4].spark then return true end end end)()" % page))
        self.assertFalse(L.eval("(function() for _, rec in ipairs(FA.db.ledger.auctions) do if rec.trend ~= nil then return true end end return false end)()"))
        L.run("AUC().trend = { pct = 1 }; FA.Ledger.Init()")                       # one an earlier build left there
        self.assertEqual(L.eval("AUC().trend"), None)
        # 31 auctions are more than the page holds: the wheel brings the rest up, and stops at the last
        total = L.eval(page + ".total")
        self.assertGreater(total, 459)
        self.assertEqual((L.eval(page + ".scroll"), L.eval(page + ".mouseWheel") is not False), (0, True))
        L.run("ROWS = " + page + ".shownRows; " + page + ".scripts.OnMouseWheel(" + page + ", -1)")
        self.assertEqual((L.eval(page + ".scroll"), L.eval(page + ".content.points[1][3]")), (44, 44))
        self.assertTrue(L.eval("rawequal(ROWS, " + page + ".shownRows)"))            # moved, not read and drawn again
        L.run("for i = 1, 60 do " + page + ".scripts.OnMouseWheel(" + page + ", -1) end")
        self.assertEqual(L.eval(page + ".scroll"), total - 459)
        L.run("for i = 1, 60 do " + page + ".scripts.OnMouseWheel(" + page + ", 1) end")
        self.assertEqual(L.eval(page + ".scroll"), 0)
        # a list that is open is put away by the wheel
        tools = L.eval("(function() for i, r in ipairs(%s.shownRows) do if r.tools then return i end end end)()" % page)
        L.run("%s.rows[%d].hits[6].scripts.OnClick()" % (page, tools))
        self.assertTrue(L.eval(page + ".lists.cols.shown"))
        L.run(page + ".scripts.OnMouseWheel(" + page + ", -1)")
        self.assertFalse(L.eval(page + ".lists.cols.shown"))
        # every lit word has its line: the filter in force and an open list at once
        L.run("%s.scripts.OnMouseWheel(%s, 1); %s.rows[%d].hits[6].scripts.OnClick()" % (page, page, page, tools))
        self.assertEqual([bool(L.eval("%s.rows[%d].unders[%d] and %s.rows[%d].unders[%d].shown" % (page, tools, i, page, tools, i))) for i in range(1, 7)], [True, False, False, False, False, True])
        L.run("%s.rows[%d].hits[6].scripts.OnClick(); FA.ShowLedgerTab(false)" % (page, tools))

    def test_saved_settings_the_window_cant_use_are_put_right(self):
        L.run("FA.ToggleLedger(); local w = FA.db.ledger.win; w.days, w.tab, w.alpha, w.w, w.h = 14, 'nowhere', 0, 10, 10; FA.RefreshLedger()")
        w = L.eval("FA.db.ledger.win")
        self.assertEqual((w.days, w.tab, w.alpha, w.w, w.h), (30, "home", 0.25, 680, 360))
        L.run("local w = FA.db.ledger.win; w.alpha, w.w, w.h = 1, 760, 520; FA.ToggleLedger()")

    def test_a_name_being_typed_is_left_alone_and_the_lists_go_as_the_rows_scroll(self):
        L.run("FA.ToggleLedger(); ForeverArmouryLedger.tabs[5].scripts.OnClick()")
        box = "ForeverArmouryLedger.rep.name"
        L.run(box + ".HasFocus = function() return true end; " + box + ":SetText('My rep'); FA.RefreshLedger()")
        self.assertEqual(L.eval(box + ".text"), "My rep")
        L.run(box + ".HasFocus = function() return false end; FA.RefreshLedger()")
        self.assertNotEqual(L.eval(box + ".text"), "My rep")
        L.run("ForeverArmouryLedger.tabs[4].scripts.OnClick(); for i, r in ipairs(ForeverArmouryLedger.shownRows) do if r.tools then for j, wd in ipairs(r.words) do if wd[1] == 'Columns' then ForeverArmouryLedger.rows[i].hits[j].scripts.OnClick() end end end end")
        self.assertTrue(L.eval("ForeverArmouryLedger.pick.shown"))
        L.run("ForeverArmouryLedger.view.scripts.OnMouseWheel(ForeverArmouryLedger.view, -1)")
        self.assertFalse(L.eval("ForeverArmouryLedger.pick.shown"))
        L.run("ForeverArmouryLedger.view.scripts.OnMouseWheel(ForeverArmouryLedger.view, 1); ForeverArmouryLedger.tabs[1].scripts.OnClick(); FA.ToggleLedger()")

    def test_the_wheel_moves_the_rows_and_draws_nothing_again(self):
        L.run("for i = 1, 60 do UP(i, 5000 + i, 'Thing ' .. i, 27500 + i, 20) end; LIST(); OWNED = {}; LIST(); FA.ToggleLedger(); ForeverArmouryLedger.tabs[4].scripts.OnClick()")
        for sub in range(1, 4):
            L.run("if ForeverArmouryLedger.subs and ForeverArmouryLedger.subs[%d] then ForeverArmouryLedger.subs[%d].scripts.OnClick() end" % (sub, sub))
            if L.eval("ForeverArmouryLedger.total > ForeverArmouryLedger.viewH"): break
        self.assertGreater(L.eval("ForeverArmouryLedger.total"), L.eval("ForeverArmouryLedger.viewH"))
        L.run("ROWS = ForeverArmouryLedger.shownRows; local v = ForeverArmouryLedger.view; v.scripts.OnMouseWheel(v, -1)")
        self.assertEqual(L.eval("ForeverArmouryLedger.content.points[1][3]"), 44)
        self.assertTrue(L.eval("rawequal(ROWS, ForeverArmouryLedger.shownRows)"))
        L.run("local v = ForeverArmouryLedger.view; for i = 1, 200 do v.scripts.OnMouseWheel(v, -1) end")   # and stops at the last row
        self.assertEqual(L.eval("ForeverArmouryLedger.content.points[1][3]"), L.eval("ForeverArmouryLedger.total - ForeverArmouryLedger.viewH"))
        L.run("local v = ForeverArmouryLedger.view; for i = 1, 200 do v.scripts.OnMouseWheel(v, 1) end")
        self.assertEqual(L.eval("ForeverArmouryLedger.content.points[1][3]"), 0)
        L.run("ForeverArmouryLedger.tabs[1].scripts.OnClick(); FA.ToggleLedger()")

    def test_a_row_used_again_keeps_no_width_from_before(self):
        L.run("FA.ToggleLedger(); ForeverArmouryLedger.tabs[2].scripts.OnClick()")
        L.run("ForeverArmouryLedger.rows[1].left:SetWidth(115); FA.RefreshLedger()")
        # a heading: as wide as the row less what stands at its right, not the 115 it was left with
        self.assertEqual(L.eval("ForeverArmouryLedger.rows[1].left.width"), 716)
        L.run("FA.ToggleLedger()")

    def test_a_row_of_the_tab_takes_the_click(self):
        L.run("if not ForeverArmouryLedgerTab then AuctionHouseFrame = CreateFrame('Frame', 'AuctionHouseFrame'); AuctionHouseFrame.AuctionsTab = CreateFrame('Button', 'AuctionsTab'); AuctionHouseFrame.Tabs = { CreateFrame('Button', 'BuyTab'), CreateFrame('Button', 'SellTab'), AuctionHouseFrame.AuctionsTab } end; FA.HookAuctionHouse(); ForeverArmouryLedgerTab.scripts.OnClick()")
        page = "ForeverArmouryLedgerTabPage"
        n = L.eval("#" + page + ".shownRows")
        self.assertEqual((L.eval("%s.rows[%d].cells[1].text" % (page, n)), L.eval("%s.rows[%d].mouse" % (page, n))), ("Krol Blade", True))
        self.assertFalse(L.eval("%s.rows[%d].mouse" % (page, 1)))
        L.run("%s.rows[%d].scripts.OnMouseUp(%s.rows[%d])" % (page, n, page, n))
        self.assertEqual(L.eval("%s.shownRows[%d].left" % (page, n + 1)), "About Krol Blade")
        self.assertEqual(L.eval("%s.rows[%d].left.text" % (page, n + 1)), "ABOUT KROL BLADE")
        L.run("%s.rows[%d].scripts.OnMouseUp(%s.rows[%d]); FA.ShowLedgerTab(false)" % (page, n, page, n))


class Globals(unittest.TestCase):
    """The addon writes no global of the game's. A global the addon assigns is marked as the addon's, and the game's own
    code that reads it afterwards is blocked from protected actions (StaticPopupDialogs: the Escape key, logging out)."""

    OWN = re.compile(r"^(ForeverArmoury\w*|SLASH_FOREVERARMOURY\d)$")

    def test_no_file_assigns_a_global_of_the_games(self):
        found = []
        for path in sorted(glob.glob(os.path.join(ROOT, "*.lua"))):
            with open(path, encoding="utf-8") as f:
                text = re.sub(r"--\[\[.*?\]\]", "", f.read(), flags=re.S)
            own = set()     # the file's own locals named before they are given a value: local a, b
            for names in re.findall(r"^local\s+(?!function)([\w\s,]+?)\s*(?:=|$)", text, flags=re.M):
                own.update(x.strip() for x in names.split(","))
            for n, line in enumerate(text.split("\n"), 1):
                line = re.sub(r"--.*", "", line)
                # at the start of a line with no indent: a file's own top level, where a name with no "local" is a global
                m = re.match(r"([A-Za-z_]\w*)\s*=(?!=)", line) or re.match(r"function\s+([A-Za-z_]\w*)\s*\(", line)
                if m and not self.OWN.match(m.group(1)) and m.group(1) not in own:
                    found.append("%s:%d %s" % (os.path.basename(path), n, m.group(1)))
                if re.search(r"\b(setglobal|_G\s*\[[^\]]+\]\s*=(?!=)|_G\.(?!ForeverArmoury\b)\w+\s*=(?!=))", line):
                    found.append("%s:%d %s" % (os.path.basename(path), n, line.strip()[:60]))
        self.assertEqual(found, [])


# The Fishing part has a game stub and a file of its own: test/fishing.py. Its cases run with the rest.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fishing import FishingPart   # noqa: E402,F401
# So has the Sell part: test/sell.py.
from sell import SellPart, PackagedCopy   # noqa: E402,F401


if __name__ == "__main__":
    print("Lua runtime:", L.flavour, L.eval("_VERSION"))
    unittest.main(argv=sys.argv[:1], verbosity=1)
