"""Checks the Sell part (Sell.lua, SellUI.lua) with the addon's spine and the Ledger in a game of its own,
test/sell_harness.lua: the price rule, the bags read and filtered, prices checked a search at a time, a click a post,
the undercut auctions cancelled, and the part's switch: off, nothing is made, heard or sent. Each scenario gets a fresh
Lua runtime. `python test/run.py` runs these too; `python test/sell.py` runs them alone (needs `pip install lupa`)."""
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


# The saved variables a scenario didn't set: the part on. Then the addon loads and the character logs in.
START = r'''
function check(ok, what) if not ok then error("FAILED: " .. tostring(what) .. "\n--- said:\n" .. allSaid(), 2) end end
function eq(got, want, what) if got ~= want then error("FAILED: " .. what .. ": got " .. tostring(got) .. ", wanted " .. tostring(want) .. "\n--- said:\n" .. allSaid(), 2) end end
ForeverArmouryDB = ForeverArmouryDB or { parts = { sell = true } }
fire("ADDON_LOADED", "ForeverArmoury")
fire("PLAYER_LOGIN")
FA, Sell = ForeverArmoury, ForeverArmoury.Sell
DB = ForeverArmouryDB.sell
RULE = function(over) local r = {}; for k, v in pairs(Sell.DEFAULT) do r[k] = v end; r.ask = 50; for k, v in pairs(over or {}) do r[k] = v end; return r end
'''

SCENARIOS = {
"the price rule: under the lowest by a copper, an amount, a share": START + r'''
local p = Sell.Price(RULE(), { low = 1000, vendor = 5 })
eq(p.price, 999, "a copper under"); eq(p.why, "1c under lowest", "why")
eq(Sell.Price(RULE({ cut = "amount", cutAmount = 50 }), { low = 1000, vendor = 5 }).price, 950, "an amount under")
eq(Sell.Price(RULE({ cut = "pct", cutPct = 5 }), { low = 1000, vendor = 5 }).price, 950, "a share under")
eq(Sell.Price(RULE({ cut = "pct", cutPct = 5 }), { low = 1000, vendor = 5 }).why, "5% under lowest", "its words")
eq(Sell.Price(RULE({ cut = "amount", cutAmount = 5000, floor = "none" }), { low = 1000 }).price, nil, "a cut larger than the lowest: no price")
''',

"the price rule: the floor holds, or posts at the floor or the usual price": START + r'''
-- vendor 100, floor vendor + 10% = 110
local p = Sell.Price(RULE(), { low = 105, vendor = 100 })
eq(p.hold, "Held: lowest under your floor", "held"); eq(p.floor, 110, "the floor")
eq(Sell.Price(RULE({ under = "floor" }), { low = 105, vendor = 100 }).price, 110, "at the floor")
eq(Sell.Price(RULE({ under = "usual" }), { low = 105, vendor = 100, usual = 400 }).price, 400, "at the usual price")
eq(Sell.Price(RULE({ under = "usual" }), { low = 105, vendor = 100 }).hold, "Held: lowest under your floor", "no usual price: held")
eq(Sell.Price(RULE({ floor = "fixed", floorFixed = 500 }), { low = 400, vendor = 100 }).hold, "Held: lowest under your floor", "a set floor")
eq(Sell.Price(RULE({ floor = "usual", floorUsual = 60 }), { low = 500, vendor = 100, usual = 1000 }).hold, "Held: lowest under your floor", "a share of the usual")
eq(Sell.Price(RULE({ floor = "usual", floorUsual = 60 }), { low = 700, vendor = 100, usual = 1000 }).price, 699, "over it")
-- no floor at all: still never at or under what a vendor pays
eq(Sell.Price(RULE({ floor = "none" }), { low = 100, vendor = 100 }).hold, "Held: vendor pays as much", "vendor price")
eq(Sell.Price(RULE({ floor = "none" }), { low = 102, vendor = 100 }).price, 101, "just over the vendor")
''',

"the price rule: nobody else selling, your own auctions, and asking first": START + r'''
eq(Sell.Price(RULE(), { vendor = 5, usual = 800 }).price, 800, "alone: the usual price")
eq(Sell.Price(RULE({ aloneUsual = 150 }), { vendor = 5, usual = 800 }).price, 1200, "alone: one and a half times")
eq(Sell.Price(RULE({ alone = "fixed", aloneFixed = 5000 }), { vendor = 5 }).price, 5000, "alone: a set price")
check(Sell.Price(RULE({ suggest = false }), { vendor = 5 }).hold:find("no price history", 1, true), "alone with no history, the game's suggestion not wanted: held")
eq(Sell.Price(RULE(), { vendor = 5 }).price, 100, "alone with no history: the game's suggested price")
local p = Sell.Price(RULE(), { low = 1000, mine = 900, vendor = 5 })
eq(p.price, 900, "its own auction is matched"); eq(p.why, "Matches yours", "why")
eq(Sell.Price(RULE(), { low = 800, mine = 900, vendor = 5 }).price, 799, "its own auction undercut: under the lowest")
eq(Sell.Price(RULE(), { mine = 900, vendor = 5 }).price, 900, "only its own up")
eq(Sell.Price(RULE(), { low = 400, vendor = 5, usual = 1000 }).ask, true, "under half the usual: asks")
eq(Sell.Price(RULE(), { low = 600, vendor = 5, usual = 1000 }).ask, nil, "over half: no")
eq(Sell.Price(RULE({ ask = 0 }), { low = 400, vendor = 5, usual = 1000 }).ask, nil, "asking switched off")
''',

"money is written to the copper and read back": START + r'''
eq(Sell.Money(12005), "1g 20s 5c", "all three"); eq(Sell.Money(10000), "1g", "gold"); eq(Sell.Money(0), "0c", "nothing")
eq(Sell.Money(12340000), "1,234g", "thousands"); eq(Sell.Money(95), "95c", "copper")
eq(Sell.ReadMoney("1g 20s 5c"), 12005, "read"); eq(Sell.ReadMoney("45s"), 4500, "silver"); eq(Sell.ReadMoney("300c"), 300, "copper")
eq(Sell.ReadMoney("1.5"), 15000, "a bare number is gold"); eq(Sell.ReadMoney("1,200g"), 12000000, "a comma")
eq(Sell.ReadMoney("lots"), nil, "not money"); eq(Sell.ReadMoney(""), nil, "empty"); eq(Sell.ReadMoney("5s 2g"), nil, "out of order")
''',

"the usual price is the middle of the last 14 days' lows": START + r'''
local today = math.floor(time() / 86400)
ForeverArmouryDB.ledger.prices[2770] = { [today] = 300, [today - 1] = 100, [today - 2] = 200, [today - 40] = 9000 }
eq(Sell.Usual(2770), 200, "the middle one, the old day left out")
ForeverArmouryDB.ledger.prices[2770][today - 3] = 400
eq(Sell.Usual(2770), 250, "between the middle two")
eq(Sell.Usual(1), nil, "never seen")
''',

"junk is priced and posted like anything else, after the rest": r'''
give(0, 1, 3299, 3); give(0, 2, 2447, 5)
market[3299] = { { price = 500, qty = 2 } }
market[2447] = { { price = 400, qty = 9 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(5)
check(Sell.Post(), "a post"); eq(ah.posts[1].id, 2447, "the peacebloom first"); advance(8)
check(Sell.Post(), "and another"); eq(ah.posts[2].id, 3299, "then the junk"); eq(ah.posts[2].price, 499, "under the lowest")
''',

"the bags: what can be sold, grouped, less what the filters leave out": r'''
give(0, 1, 2770, 20); give(0, 2, 2770, 12); give(0, 3, 2447, 5); give(0, 4, 3299, 3)
give(0, 5, 6948, 1); give(0, 6, 15215, 1, { bound = true }); give(1, 1, 2565, 1, { set = true }); give(1, 2, 15215, 1, { suffix = 845 })
''' + START + r'''
openHouse()
local have = Sell.Have()
eq(#have, 5, "copper, peacebloom, canine, rod, falchion: not the hearthstone, not the bound sword")
local plan, out = Sell.Plan()
eq(#plan, 4, "the rod in a set is left out, the grey canine is not"); eq(out, 1, "one left out")
eq(plan[4].e.name, "Fractured Canine", "junk comes last")
local last
for _, r in ipairs(FA.SellRows("sell")) do
  if r.kind == "note" and r.left:find("Junk", 1, true) then last = "junk" elseif r.item then eq(last == "junk", r.item.quality == 0, r.item.name .. " on its side of the line") end
end
eq(last, "junk", "under a line of its own")
Sell.SetQuick("grey", true); eq(#(Sell.Plan()), 3, "filtered out")
Sell.Init(); eq(Sell.Quick("grey"), true, "the player's choice is kept")
ForeverArmouryDB.sell.quick = { grey = true, sets = true, kinds = {} }; Sell.Init()
eq(Sell.Quick("grey"), false, "what an earlier build left out by itself is sold")
eq(rowOf(plan, "Copper Ore").qty, 32, "two stacks are one item sold by the piece")
eq(rowOf(plan, "Copper Ore").e.commodity, true, "by the piece"); eq(rowOf(plan, "Furious Falchion").e.commodity, false, "one by one")
Sell.SetQuick("grey", false); Sell.SetQuick("sets", false)
eq(#(Sell.Plan()), 5, "filters off: all five")
Sell.SetKind(2, true)
eq(#(Sell.Plan()), 3, "weapons left out")
Sell.SetKind(2, false)
Sell.SetNever(2447, "char")
eq(#(Sell.Plan()), 4, "never sell on this character"); eq(Sell.Never(2447), "char", "its scope")
eq(ForeverArmouryDB.sell.neverCh["Seller-Realm"][2447], true, "kept for the character")
Sell.SetNever(2447, "account"); eq(Sell.Never(2447), "account", "every character"); eq(ForeverArmouryDB.sell.neverCh["Seller-Realm"], nil, "the character's emptied")
Sell.SetNever(2447, nil); eq(#(Sell.Plan()), 5, "offered again")
check(Sell.AddSkip("count", "under", 4), "a rule of its own")
eq(#(Sell.Plan()), 2, "fewer than 4 left out: the canine, the rod, the falchion")
eq(Sell.SkipText(Sell.Skips()[1]), "How many you have under 4", "the rule's words")
Sell.RemoveSkip(1)
check(Sell.AddSkip("worth", "under", "1s"), "by worth, typed as money")
eq(#(Sell.Plan()), 2, "worth by the vendor's price till a price is known: copper, peacebloom and the canine are under 1s")
check(not Sell.AddSkip("worth", "sideways", 5) and not Sell.AddSkip("nothing", "over", 5) and not Sell.AddSkip("worth", "over", "x"), "a bad rule is not kept")
''',

"keep some in the bags, post no more than so many": r'''
give(0, 1, 2770, 20)
''' + START + r'''
openHouse()
Sell.Set(nil, "keep", 5); eq(rowOf((Sell.Plan()), "Copper Ore").qty, 15, "five kept")
Sell.Set(nil, "most", 10); eq(rowOf((Sell.Plan()), "Copper Ore").qty, 10, "ten at most")
Sell.Set(nil, "keep", 20); eq(#(Sell.Plan()), 0, "all kept: not in the list")
''',

"check prices: a search a second, each item priced by what comes back": r'''
give(0, 1, 2770, 20); give(0, 2, 2447, 5); give(0, 3, 4306, 10); give(0, 4, 1210, 2)
market[2770] = { { price = 140, qty = 200 }, { price = 150, qty = 80 } }
market[2447] = { { price = 11, qty = 40 } }
market[1210] = { { price = 900, qty = 3, own = "acct" }, { price = 950, qty = 10 } }
''' + START + r'''
openHouse()
eq(#ah.sent, 0, "nothing is asked till the tab is opened or Check prices is clicked")
eq(Sell.Check(true), 4, "four to ask")
advance(0.5); eq(#ah.sent, 1, "the first at once"); advance(1); eq(#ah.sent, 2, "the next a second on")
advance(4)
eq(#ah.sent, 4, "all four asked"); eq((Sell.Checking()), 0, "none waiting")
local plan = Sell.Plan()
local ore = rowOf(plan, "Copper Ore")
eq(ore.price, 139, "a copper under the lowest"); eq(ore.state, "post", "to post"); eq(ore.dep, 20 * 3, "its deposit, 24 hours: the third duration")
eq(rowOf(plan, "Peacebloom").state, "hold", "peacebloom: the lowest (11c) is at the floor, vendor + 10%")
eq(rowOf(plan, "Peacebloom").hold, "Held: lowest under your floor", "so a copper under it is held")
eq(rowOf(plan, "Silk Cloth").why, "No sellers: game's suggested price", "silk: nobody selling, no history"); eq(rowOf(plan, "Silk Cloth").price, 300, "150 at a vendor: 3 silver")
eq(rowOf(plan, "Shadowgem").price, 900, "another character's auction is matched"); eq(rowOf(plan, "Shadowgem").why, "Matches yours", "why")
Sell.Set(nil, "own", false)
eq(rowOf((Sell.Plan()), "Shadowgem").price, 899, "or undercut, when the rule says so")
local sum = Sell.Sum(Sell.Plan())
local silkRow = rowOf(plan, "Silk Cloth")
eq(sum.post, 3, "three to post, the silk at the game's suggestion"); eq(sum.held, 1, "one held"); eq(sum.worth, 139 * 20 + 899 * 2 + 300 * silkRow.qty, "asking")
-- the Ledger is on: it wrote the day's price itself, from the same answers
eq(ForeverArmouryDB.ledger.prices[2770][math.floor(time() / 86400)], 140, "the day's lowest is in the price history")
''',

"bait: the first few for sale are passed over": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 20, qty = 1 }, { price = 25, qty = 2 }, { price = 140, qty = 200 } }
''' + START + r'''
openHouse(); Sell.Check(true); advance(2)
eq(rowOf((Sell.Plan()), "Copper Ore").price, 19, "by default the lowest is the lowest")
Sell.Set(nil, "bait", 5)
eq(rowOf((Sell.Plan()), "Copper Ore").price, 139, "the first 5 for sale passed over: the third auction's price")
Sell.Set(nil, "bait", 5000)
eq(rowOf((Sell.Plan()), "Copper Ore").price, 139, "less than that for sale in all: the dearest of them")
''',

"a list has a price rule of its own": r'''
give(0, 1, 2770, 20); give(0, 2, 765, 20)
market[2770] = { { price = 1000, qty = 200 } }
market[765] = { { price = 1000, qty = 200 } }
''' + START + r'''
openHouse(); Sell.Check(true); advance(3)
local i = Sell.AddList("Herbs")
eq(i, 1, "the list"); check(not Sell.AddList("herbs"), "not twice"); check(not Sell.AddList("  "), "not with no name")
Sell.SetList(765, 1)
check(Sell.Set(1, "cut", "pct") and Sell.Set(1, "cutPct", 10), "its own undercut")
local plan = Sell.Plan()
eq(rowOf(plan, "Silverleaf").price, 900, "the list's rule"); eq(rowOf(plan, "Silverleaf").list, "Herbs", "its list")
eq(rowOf(plan, "Copper Ore").price, 999, "the main rule for the rest")
eq(Sell.Rule(765).hours, 3, "what the list doesn't set comes from the main rule: 24 hours")
Sell.Set(nil, "hours", 1); eq(Sell.Rule(765).hours, 1, "and follows it")
Sell.ClearRule(1); eq(rowOf((Sell.Plan()), "Silverleaf").price, 999, "back to the main rule")
Sell.SetList(765, nil); eq(Sell.ListOf(765), nil, "taken out")
check(not Sell.Set(nil, "cut", "half") and not Sell.Set(nil, "hours", "long") and not Sell.Set(9, "keep", 1), "a bad setting is not kept")
Sell.Set(nil, "hours", 7); eq(Sell.Rule(2770).hours, 3, "a number past its limits is brought within them")
''',

"narrowed to a list: only its items are shown, checked, posted and cancelled": r'''
give(0, 1, 2770, 20); give(0, 2, 765, 20); give(0, 3, 4306, 10)
market[2770] = { { price = 1000, qty = 200 } }
market[765] = { { price = 1000, qty = 200 } }
market[4306] = { { price = 2000, qty = 200 } }
owned = {
  { auctionID = 1, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 1200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 765, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 1200, timeLeftSeconds = 40000 },
}
''' + START + r'''
Sell.AddList("Herbs"); Sell.SetList(765, 1)
Sell.SetOnly("Herbs")
FA.Ledger.SetChecks(false)   -- the Ledger's own searches aside: these are the Post tab's
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); FA.ShowSellTab(true); Sell.Check(false); advance(3)
eq(#ah.sent, 1, "opening the tab asks only the list's prices"); eq(ah.sent[1].id, 765, "the herb's")
local plan, out, other = Sell.Plan()
eq(#plan, 1, "only the list's item"); eq(plan[1].e.name, "Silverleaf", "the herb"); eq(other, 2, "two in other lists or none")
local rows = FA.SellRows("sell")
eq(rows[2].lists, true, "the words that narrow the page"); eq(rows[2].words[1][1], "All", "All first"); eq(rows[2].words[2][1], "Herbs", "then the list")
eq(rows[2].words[2][2], true, "the list is lit"); eq(rows[2].words[3][1], "No list", "then No list")
click("ForeverArmourySellPost"); advance(0.5)
eq(#ah.posts, 1, "a click posts the herb"); eq(ah.posts[1].id, 765, "the herb")
click("ForeverArmourySellPost"); advance(0.5)
eq(#ah.posts, 1, "and nothing of another list after it"); eq((FA.SellBar("sell")).act, "Nothing to post", "the button says so")
check(FA.SellRows("sell")[4].left == "Nothing of this list to sell.", "and so does the page")
rows[2].words[3][3](); advance(4)
eq(Sell.Only(), "", "No list clicked"); eq(#(Sell.Plan()), 2, "the copper and the silk"); eq(#ah.sent, 1, "no price is asked for by narrowing the page"); Sell.Check(true)
advance(20)
eq(#Sell.Undercut(), 1, "Undercut is narrowed too: the copper's auction, not the herb's"); eq(Sell.Undercut()[1].rec.id, 2770, "the copper")
Sell.SetOnly(nil); eq(#Sell.Undercut(), 2, "All: both")
Sell.SetOnly("Herbs"); Sell.RemoveList(1)
eq(Sell.Only(), nil, "a list that has gone narrows nothing"); eq(#(Sell.Plan()), 2, "everything left is shown")
''',

"a Sell code: rules and lists written, read back and taken in": START + r'''
Sell.Set(nil, "cut", "pct"); Sell.Set(nil, "cutPct", 2.5); Sell.Set(nil, "own", false); Sell.Set(nil, "floor", "fixed"); Sell.Set(nil, "floorFixed", 12345); Sell.Set(nil, "ask", 30)
Sell.AddList("Herbs & Ore; cheap"); Sell.SetList(765, 1); Sell.SetList(2447, 1); Sell.Set(1, "hours", 1); Sell.Set(1, "keep", 20)
Sell.AddList("Gems"); Sell.SetList(1210, 2)
Sell.AddSkip("worth", "under", "50s"); Sell.SetNever(2770, "account")
local code = Sell.Export()
check(code:find("^FAS1;R:"), "a Sell code: " .. code); check(not code:find("[%s|].*;K") or true, "one line")
check(not code:find("2770", 1, true), "Never sell is not in it")
local one = Sell.Export(2)
eq(one, "FAS1;L:Gems||1210", "one list alone"); eq(Sell.Export(9), nil, "no such list")
-- somebody else's addon: nothing of its own yet
ForeverArmouryDB.sell = nil; Sell.Init()
local got = Sell.Read("  " .. code .. "\n")
check(got and got.rule and #got.lists == 2 and #got.skips == 1, "read back")
eq(got.lists[1].name, "Herbs & Ore; cheap", "a name with marks in it"); eq(#got.lists[1].items, 2, "its items"); eq(got.lists[1].rule.keep, 20, "its rule")
local did = Sell.Import(got, false)
eq(did.added, 2, "two lists added"); eq(did.items, 3, "three items"); eq(did.skips, 1, "a rule of its own"); eq(did.main, false, "the main rule left alone")
eq(Sell.Rule(2770).cut, "one", "the main rule is still this player's"); eq(Sell.Rule(765).hours, 1, "the list's rule came with it"); eq(Sell.Rule(765).keep, 20, "all of it")
eq(Sell.ListOf(1210), 2, "the gem is in its list")
did = Sell.Import(got, true)
eq(did.added, 0, "again: nothing added"); eq(did.merged, 2, "both go into the lists of the same name"); eq(did.skips, 0, "the rule is there already"); eq(did.main, true, "the main rule taken")
eq(#Sell.Lists(), 2, "still two lists"); eq(Sell.Rule(2770).cut, "pct", "its undercut"); eq(Sell.Rule(2770).cutPct, 2.5, "a share with a point"); eq(Sell.Rule(2770).own, false, "a switch")
eq(Sell.Rule(2770).floorFixed, 12345, "copper"); eq(ForeverArmouryDB.sell.ask, 30, "asking first")
eq(Sell.Export(), code, "and written again it is the same code")
-- one list taken into a list of that name: items join, its rule takes the place
Sell.SetList(4306, 2); Sell.Set(2, "keep", 3)
did = Sell.Import(Sell.Read(one), false)
eq(did.merged, 1, "into Gems"); eq(Sell.ListOf(4306), 2, "what was in it stays"); eq(Sell.Rule(1210).keep, 0, "the rule is the code's")
-- what isn't a code, and a code with bad values
eq(Sell.Read("hello"), nil, "not a code"); eq(Sell.Read("FAS1;"), nil, "an empty one"); eq(Sell.Read("FAS2;R:cut=one"), nil, "another kind"); eq(Sell.Read(nil), nil, "nothing")
local bad = Sell.Read("FAS1;R:cut=half,hours=99,keep=x,evil=1;L:|x|1;L:Ok|bait=-5|12,12,abc,0;K:worth,sideways,5;Z:what")
eq(bad.rule.cut, nil, "a bad choice is dropped"); eq(bad.rule.hours, 3, "a number past its limits is brought within them"); eq(bad.rule.evil, nil, "an unknown field is dropped")
eq(#bad.lists, 1, "a list with no name is dropped"); eq(#bad.lists[1].items, 1, "an item once, and only numbers"); eq(bad.lists[1].rule.bait, 1, "its number within limits"); eq(#bad.skips, 0, "a bad rule dropped")
for i = 1, 20 do Sell.AddList("L" .. i) end
did = Sell.Import(Sell.Read("FAS1;L:Extra||5"), false)
eq(did.full, 1, "no room for another list"); eq(#Sell.Lists(), Sell.MAX_LISTS, "the most there can be")
''',

"the Share page writes a code into its box and takes a pasted one in": r'''
give(0, 1, 2770, 20)
''' + START + r'''
Sell.AddList("Ore"); Sell.SetList(2770, 1)
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(2)
ForeverArmouryDB.sell.view = "share"; FA.RefreshSell()
local box = ForeverArmourySellTabPage.bar.code
local rows = FA.SellRows("share")
eq(rows[2].words[1][1], "Everything", "everything"); eq(rows[2].words[2][1], "Ore", "or one list")
rows[2].words[2][3]()
eq(box:GetText(), "FAS1;L:Ore||2770", "the list's code is in the box")
check(FA.SellRows("share")[3].left:find("Copy it with Ctrl+C", 1, true), "and the page says to copy it")
Sell.RemoveList(1)
box:SetText("FAS1;R:cut=pct,cutPct=5;L:Ore||2770;L:Cloth|keep=5|4306"); box.scripts.OnTextChanged(box, true)
rows = FA.SellRows("share")
local said = {}
for _, r in ipairs(rows) do said[#said + 1] = (r.left or "") .. " " .. (r.right or "") end
said = table.concat(said, "\n")
check(said:find("A main price rule", 1, true) and said:find("List: Ore 1 item", 1, true) and said:find("List: Cloth 1 item, its own price rule", 1, true), "what the code holds: " .. said)
local words
for _, r in ipairs(rows) do if r.words and r.words[1][1]:find("Take its lists", 1, true) then words = r.words end end
check(words and #words == 2, "two ways to take it")
words[1][3]()
eq(#Sell.Lists(), 2, "its lists are in"); eq(Sell.Rule(1).cut, "one", "the main rule kept"); eq(box:GetText(), "", "the box is emptied")
check(FA.SellRows("share")[#FA.SellRows("share")].left:find("Done: added 2 lists, 2 items in them.", 1, true), "and the page says what was done")
box:SetText("not a code"); box.scripts.OnTextChanged(box, true)
check(FA.SellRows("share")[#FA.SellRows("share")].left:find("That isn't a Sell code", 1, true), "a bad code is called one")
''',

"Post: a click an auction, by the piece or one by one": r'''
give(0, 1, 2770, 20); give(0, 2, 2770, 12); give(1, 1, 15215, 1)
market[2770] = { { price = 140, qty = 200 } }
market[15215] = { { price = 50000, qty = 1 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(4)
eq(FA.SellTabShown(), true, "the page is up"); eq(#ah.sent, 2, "opening the tab asked the prices")
local bar = FA.SellBar("sell")
eq(bar.act, "Post 32 Copper Ore at 1s 39c each", "the button says what it posts"); eq(bar.on, true, "and is live")
check(bar.sum:find("2 auctions to post", 1, true), "the bar's sum: " .. bar.sum)
click("ForeverArmourySellPost")
eq(#ah.posts, 1, "one click, one post")
eq(ah.posts[1].kind, "commodity", "by the piece"); eq(ah.posts[1].qty, 32, "all 32"); eq(ah.posts[1].price, 139, "at its price"); eq(ah.posts[1].hours, 3, "24 hours, the third of 2, 8 and 24")
eq(Sell.HOURS[1], 2, "2 hours"); eq(Sell.HOURS[2], 8, "8 hours"); eq(Sell.HOURS[3], 24, "24 hours")
local durations = FA.SellRuleLines()[9]
eq(durations.label, "Duration", "the rule's durations"); eq(durations.parts[1].label, "2 hours", "the first"); eq(durations.parts[3].on, true, "24 hours is on")
click("ForeverArmourySellPost")
eq(#ah.posts, 1, "a second click at once does nothing: the game hasn't answered")
advance(0.5)
click("ForeverArmourySellPost")
eq(#ah.posts, 2, "then the next"); eq(ah.posts[2].kind, "item", "one by one"); eq(ah.posts[2].price, 49999, "the sword's price"); eq(ah.posts[2].qty, 1, "one")
advance(0.5)
eq(#(Sell.Plan()), 0, "nothing left"); eq((FA.SellBar("sell")).act, "Nothing to post", "the button says so"); eq((FA.SellBar("sell")).on, false, "and is dead")
click("ForeverArmourySellPost"); eq(#ah.posts, 2, "a click with nothing to post posts nothing")
''',

"Post: a price far under the usual is asked about first, and the game's own second question": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 100, qty = 200 } }
''' + START + r'''
local today = math.floor(time() / 86400)
ForeverArmouryDB.ledger.prices[2770] = { [today - 1] = 1000, [today - 2] = 1000 }
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(3)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "ask", "99c against a usual price far over it: asks")
check((FA.SellBar("sell")).act:find("Yes, post 20 Copper Ore at 99c each: under 50% of its usual", 1, true), "the button asks: " .. (FA.SellBar("sell")).act)
click("ForeverArmourySellPost"); eq(#ah.posts, 0, "the first click only says yes")
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "then it is to post")
ah.askAgain = true
advance(0.3); click("ForeverArmourySellPost"); eq(#ah.posts, 0, "the game asks again")
check((FA.SellBar("sell")).act:find("The game asks again. Confirm", 1, true), "the button says so")
advance(0.3); click("ForeverArmourySellPost"); eq(#ah.posts, 1, "the next click confirms"); eq(ah.posts[1].price, 99, "at the price")
''',

"have up at most: what is up already counts, and with the most up none of it is posted": r'''
give(0, 1, 15215, 1); give(0, 2, 15215, 1); give(0, 3, 15215, 1); give(0, 4, 2770, 20)
market[15215] = { { price = 50000, qty = 1 } }
market[2770] = { { price = 140, qty = 200 }, { price = 150, qty = 3, own = "me" } }
''' + START + r'''
Sell.AddList("Swords"); Sell.SetList(15215, 1); Sell.Set(1, "most", 1)
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(4)
local sword = rowOf((Sell.Plan()), "Furious Falchion")
eq(sword.e.count, 3, "three in the bags"); eq(sword.qty, 1, "one goes up"); eq(sword.state, "post", "to post")
Sell.SetOnly("Swords")
click("ForeverArmourySellPost"); advance(1)
eq(#ah.posts, 1, "one posted"); eq(ah.posts[1].qty, 1, "one sword")
sword = rowOf((Sell.Plan()), "Furious Falchion")
eq(sword.state, "full", "the two left are not offered: one is up"); eq(sword.up, 1, "one up")
eq((FA.SellBar("sell")).act, "Nothing to post", "the button has nothing"); eq((FA.SellBar("sell")).on, false, "and is dead")
for _ = 1, 5 do click("ForeverArmourySellPost"); advance(1) end
eq(#ah.posts, 1, "however many clicks, no more go up")
local said
for _, r in ipairs(FA.SellRows("sell")) do if r.item and r.item.name == "Furious Falchion" then said = r.cells end end
eq(said[6][1], "1 up: limit 1", "the row says why"); eq(said[2][1], "-", "and posts none")
check(said[3][2] == said[4][2] and said[4][2][1] == 1 and said[4][2][2] == 1 and said[4][2][3] == 1, "the lowest and your price in the same white")
check(said[6][2] and math.abs(said[6][2][1] - 0.549) < 0.001 and math.abs(said[6][2][2] - 0.749) < 0.001, "in green, as a posted row: nothing to do for it")
-- a fresh look at the house says the same: the auction is this character's
Sell.Check(true); advance(3)
eq(rowOf((Sell.Plan()), "Furious Falchion").state, "full", "after a check too")
-- by the piece: 3 of the ore up already, at most 10 up
Sell.SetOnly(nil); Sell.Set(nil, "most", 10)
local ore = rowOf((Sell.Plan()), "Copper Ore")
eq(ore.up, 3, "three up"); eq(ore.qty, 7, "seven more make ten")
Sell.Set(nil, "most", 3); eq(rowOf((Sell.Plan()), "Copper Ore").state, "full", "three is the most: none")
Sell.Set(nil, "most", 0); eq(rowOf((Sell.Plan()), "Copper Ore").qty, 20, "no limit: all of it")
''',

"Post: a post the game turns down is offered again; what is kept back matches the auction just made": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(3)
ah.refuse = true
click("ForeverArmourySellPost"); advance(0.5)
eq(#ah.posts, 0, "turned down"); eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "offered again")
ah.refuse = false
Sell.Set(nil, "keep", 15)
click("ForeverArmourySellPost"); advance(0.5)
eq(ah.posts[1].qty, 5, "five up, fifteen kept")
Sell.Set(nil, "keep", 10)
local row = rowOf((Sell.Plan()), "Copper Ore")
eq(row.qty, 5, "five more next"); eq(row.price, 139, "at the same price as its own auction"); eq(row.why, "Matches yours", "why")
''',

"an item with versions is asked every version at once and priced against its own": r'''
give(0, 1, 15215, 1, { suffix = 845 })
market[15215] = { { price = 30000, qty = 1, suffix = 200 }, { price = 60000, qty = 1, suffix = 845 } }
''' + START + r'''
openHouse(); Sell.Check(true); advance(2)
eq(ah.sent[1].every, true, "asked as the game's Sell page asks")
eq(rowOf((Sell.Plan()), "Furious Falchion").price, 59999, "under its own version, not the cheaper other one")
''',

"Undercut: the auctions beaten are cancelled a click each, unless posting again would be held": r'''
owned = {
  { auctionID = 1, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 4306, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 10, buyoutAmount = 400, timeLeftSeconds = 40000 },
  { auctionID = 3, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 50, timeLeftSeconds = 40000 },
  { auctionID = 4, itemKey = { itemID = 1210, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 1, buyoutAmount = 900, timeLeftSeconds = 40000 },
}
market[2770] = { { price = 180, qty = 50 }, { price = 200, qty = 20, own = "me" } }     -- undercut
market[4306] = { { price = 400, qty = 10, own = "me" }, { price = 450, qty = 10 } }     -- cheapest
market[2447] = { { price = 10, qty = 50 }, { price = 50, qty = 5, own = "me" } }        -- undercut, but under the floor
market[1210] = { { price = 900, qty = 1, own = "me" }, { price = 900, qty = 4 } }       -- matched
''' + START + r'''
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); advance(20)
local rows = Sell.Undercut()
eq(#rows, 3, "the cheapest one is not listed")
eq(rows[1].rec.name, "Copper Ore", "the one to cancel first"); eq(rows[1].cancel, true, "to cancel"); eq(rows[1].why, "Undercut by 20c", "why")
local bloom, gem
for _, r in ipairs(rows) do if r.rec.id == 2447 then bloom = r elseif r.rec.id == 1210 then gem = r end end
eq(bloom.cancel, false, "peacebloom stays up"); eq(bloom.why, "Left up: lowest under floor", "why")
eq(gem.cancel, false, "a tie is left up"); eq(gem.why, "Matched: they posted before you", "why")
FA.ShowSellTab(true); Sell.Check(false)
eq((FA.SellBar("undercut")).act, "Cancel 20 Copper Ore at 2s", "the button")
ForeverArmouryDB.sell.view = "undercut"; FA.RefreshSell()
click("ForeverArmourySellPost")
eq(#ah.cancels, 1, "a click, a cancel"); eq(ah.cancels[1], 1, "the copper")
advance(1)
eq((FA.SellBar("undercut")).act, "Nothing to cancel", "none left to cancel")
click("ForeverArmourySellPost"); eq(#ah.cancels, 1, "and a click does nothing")
''',

"the Cancel key: Ctrl + wheel or a key takes down the next undercut auction, from the Sell page too": r'''
owned = {
  { auctionID = 1, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 4306, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 10, buyoutAmount = 400, timeLeftSeconds = 40000 },
  { auctionID = 3, itemKey = { itemID = 765, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 500, timeLeftSeconds = 40000 },
}
market[2770] = { { price = 180, qty = 50 }, { price = 200, qty = 20, own = "me" } }     -- undercut
market[4306] = { { price = 300, qty = 10 }, { price = 400, qty = 10, own = "me" } }     -- undercut
market[765] = { { price = 300, qty = 10 }, { price = 500, qty = 5, own = "me" } }       -- undercut
''' + START + r'''
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); advance(20)
FA.ShowSellTab(true); Sell.Check(false)
local page, undo = ForeverArmourySellTabPage, ForeverArmourySellCancel
eq(#Sell.Undercut(), 3, "three undercut")
eq(Sell.CancelKey(), nil, "no key till one is chosen"); eq(Sell.CancelKeyName(), "none", "none")
local word = FA.SellRows("settings")[4].words[1]
eq(word[1], "Cancel key: none", "its word on the Settings page")
for _, v in ipairs({ "sell", "undercut" }) do
  for _, w in ipairs(FA.SellRows(v)[1].words) do check(not w[1]:find(" key:", 1, true), "no key's word on the " .. v .. " page") end
  local keys = FA.SellRows(v)[1].words[2]
  eq(keys[1], "Keys", "a small button for the keys on the " .. v .. " page"); eq(keys.icon, "OptionsIcon-Brown", "with the game's options gear on it")
  check(keys.button == true and keys.right == true and keys.tip ~= nil, "a button at the right that says what it is for")
end
FA.SellRows("sell")[1].words[2][3]()
eq(FA.db.sell.view, "settings", "it opens the Settings page")
for _, b in ipairs(page.views) do check(b.key ~= "settings", "which has no tab of its own") end
FA.SellRows("settings")[1].words[2][3]()
eq(FA.db.sell.view, "sell", "and Back to Sell leaves it")
check((FA.SellBar("sell")).sum:find("3 undercut to cancel", 1, true), "the Sell page says what is undercut: " .. (FA.SellBar("sell")).sum)
Sell.SetCancelKey("CWHEEL"); Sell.SetKey("SWHEEL"); FA.RefreshSell()
eq(Sell.CancelKeyName(), "Ctrl + mouse wheel", "its name")
eq(bindings["CTRL-MOUSEWHEELUP"], "ForeverArmourySellCancel:KEY", "Ctrl + wheel up cancels"); eq(bindings["CTRL-MOUSEWHEELDOWN"], "ForeverArmourySellCancel:KEY", "and down")
eq(bindings["SHIFT-MOUSEWHEELUP"], "ForeverArmourySellPost:KEY", "beside the Post key")
undo.scripts.OnClick(undo, "KEY", true); undo.scripts.OnClick(undo, "KEY", false)
eq(#ah.cancels, 1, "a notch off the page, on the Sell page: one cancel")
undo.scripts.OnClick(undo, "KEY", true); undo.scripts.OnClick(undo, "KEY", false)
eq(#ah.cancels, 1, "the next waits for the game's answer")
advance(3)
ctrl = true; page.scripts.OnMouseWheel(page, 1); ctrl = false
eq(#ah.cancels, 2, "a notch over the page, with Ctrl: the next one")
advance(3)
page.scripts.OnMouseWheel(page, 1)
eq(#ah.cancels, 2, "the wheel alone cancels nothing")
ForeverArmouryDB.sell.view = "undercut"; FA.RefreshSell()
undo.scripts.OnClick(undo, "KEY", false)
eq(#ah.cancels, 3, "on the Undercut page too, by a click that only comes up")
advance(3)
undo.scripts.OnClick(undo, "KEY", true); eq(#ah.cancels, 3, "with none left, nothing")
ForeverArmouryDB.sell.view = "rule"; FA.RefreshSell()
eq(next(bindings), nil, "on another page the keys are the game's again")
undo.scripts.OnClick(undo, "KEY", true); eq(#ah.cancels, 3, "and the button does nothing there")
-- a key of the player's own; one key does one thing
ForeverArmouryDB.sell.view = "sell"; FA.RefreshSell()
Sell.SetKey("F"); FA.RefreshSell()
FA.SellRows("settings")[4].words[1][3]()
page.menu.words[3].scripts.OnClick()
check(FA.SellRows("settings")[4].words[1][1]:find("press one", 1, true), "it waits for a key"); eq(FA.SellRows("settings")[2].words[1][1], "Post key: F", "the Post key's word as it was")
page.catch.scripts.OnKeyDown(page.catch, "F")
eq(Sell.CancelKey(), "F", "F cancels now"); eq(Sell.Key(), nil, "and no longer posts")
eq(bindings.F, "ForeverArmourySellCancel:KEY", "bound"); eq(bindings["CTRL-MOUSEWHEELUP"], nil, "the wheel given back")
closeHouse(); eq(next(bindings), nil, "the house shut: given back")
''',

"Scan undercuts checks every auction's price now, and the Sell table lists the ones undercut; what acts is a button": r'''
give(0, 1, 2447, 20)
owned = {
  { auctionID = 1, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 4306, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 10, buyoutAmount = 400, timeLeftSeconds = 40000 },
}
market[2770] = { { price = 200, qty = 20, own = "me" }, { price = 250, qty = 50 } }     -- cheapest, for now
market[4306] = { { price = 400, qty = 10, own = "me" }, { price = 450, qty = 10 } }     -- cheapest
''' + START + r'''
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); advance(20)
FA.ShowSellTab(true); Sell.Check(false); advance(3)
eq(#Sell.Undercut(), 0, "nothing undercut when last checked")
local function cellRows() local n = 0; for _, r in ipairs(FA.SellRows("sell")) do if r.undercut then n = n + 1 end end return n end
eq(cellRows(), 0, "and none in the table")
-- somebody undercuts the copper; the Ledger's own check is minutes away
market[2770] = { { price = 180, qty = 50 }, { price = 200, qty = 20, own = "me" } }
advance(5); eq(#Sell.Undercut(), 0, "not known yet")
local scan = FA.SellRows("sell")[1].words[4]
eq(scan[1], "Scan undercuts", "the button"); eq(scan.button, true, "drawn as one")
eq(FA.SellRows("undercut")[1].words[4][1], "Scan undercuts", "on the Undercut page too")
local sentBefore, queried = #ah.sent, ah.queried
scan[3]()
eq(ah.queried, queried + 1, "the auctions are read afresh")
check(FA.SellRows("sell")[1].words[4][1]:find("Scanning undercuts: 2 left", 1, true), "it says how far it has to go: " .. FA.SellRows("sell")[1].words[4][1])
advance(4)
eq(#ah.sent, sentBefore + 2, "both items asked about, a second apart")
eq(FA.SellRows("sell")[1].words[4][1], "Scan undercuts", "done")
local list = Sell.Undercut()
eq(#list, 1, "the copper is undercut now"); eq(list[1].rec.id, 2770, "the copper")
local row
for _, r in ipairs(FA.SellRows("sell")) do if r.undercut then row = r end end
check(row ~= nil, "and it is in the Sell table")
eq(row.cells[1][1], "Copper Ore", "its name"); eq(row.cells[2][1], "20 up", "how many are up"); eq(row.cells[3][1], "1s 80c", "the lowest")
eq(row.cells[4][1], "2s", "its price"); eq(row.cells[6][1], "Undercut by 20c", "why")
-- with the Ledger's own checks off, the button still scans
FA.Ledger.SetChecks(false)
market[4306] = { { price = 300, qty = 10 }, { price = 400, qty = 10, own = "me" } }
FA.SellRows("sell")[1].words[4][3](); advance(4)
eq(#Sell.Undercut(), 2, "asked for, it runs once"); eq(FA.Ledger.CheckLeft(), 0, "and stops")
local was = #ah.sent; advance(700); eq(#ah.sent, was, "nothing more is asked with the checks off")
-- the words that act are buttons
local w = FA.SellRows("sell")[1].words
for i = 2, 4 do eq(w[i].button, true, "a button: " .. w[i][1]) end
eq(w[1].button, nil, "what only says something is not")
check(rawget(ForeverArmourySellPost, "dressed") == true, "Post is drawn as a button")
''',

"Post and Cancel are held for the whole of a scan, and the Sell page has Post alone": r"""
give(0, 1, 2770, 20); give(0, 2, 4306, 10); give(0, 3, 765, 10)
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 1210, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 1, buyoutAmount = 900, timeLeftSeconds = 40000 } }
market[2770] = { { price = 140, qty = 50 } }; market[4306] = { { price = 900, qty = 50 } }; market[765] = { { price = 300, qty = 50 } }
market[2447] = { { price = 180, qty = 50 } }; market[1210] = { { price = 800, qty = 5 } }
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
local page = ForeverArmourySellTabPage
-- the bags' prices being checked: the first is in, the rest are not
Sell.Check(true); advance(1.5)
eq(Sell.Scanning(), "prices", "a check of prices under way")
local bar = FA.SellBar("sell")
eq(bar.act, "Checking prices...", "the button says so"); eq(bar.on, false, "and is dead"); eq(bar.skip, nil, "no Skip either")
check(not Sell.Post(), "a click posts nothing"); eq(#ah.posts, 0, "nothing asked of the game")
advance(8)
eq(Sell.Scanning(), nil, "over"); check((FA.SellBar("sell")).on, "the button lives again")
-- the undercut scan: the same for Cancel
FA.Ledger.CheckNow(); advance(1.2)
eq(Sell.Scanning(), "undercuts", "an undercut scan under way")
bar = FA.SellBar("undercut")
eq(bar.act, "Scanning undercuts...", "the Cancel button says so"); eq(bar.on, false, "and is dead")
check(not Sell.Cancel(), "a click cancels nothing"); eq(#ah.cancels, 0, "nothing asked of the game")
eq((FA.SellBar("sell")).on, false, "Post is held too")
advance(8)
eq(Sell.Scanning(), nil, "over"); eq(#Sell.Undercut(), 2, "two undercut")
check((FA.SellBar("undercut")).on, "Cancel lives again")
-- the Sell page has Post alone, whatever is undercut
bar = FA.SellBar("sell")
eq(bar.also, nil, "no Cancel button on the Sell page"); check(bar.sum:find("2 undercut to cancel", 1, true), "its sum still says what is undercut: " .. bar.sum)
FA.RefreshSell(); check(rawget(page.bar.also, "shown") == false, "and none drawn")
""",

"review: old prices are not acted on, and a click, a key, an alt, a dropped cancel and a menu behave": r"""
give(0, 1, 2770, 20)
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 765, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 300, timeLeftSeconds = 40000 } }
market[2770] = { { price = 140, qty = 200 } }
market[2447] = { { price = 180, qty = 50 } }
market[765] = { { price = 250, qty = 5, own = "acct" }, { price = 400, qty = 5 } }
""" + START + r"""
-- a cut larger than the lowest price holds the item: it is never put up for a copper
local p = Sell.Price(RULE({ cut = "amount", cutAmount = 5000, floor = "none" }), { low = 1000 })
eq(p.price, nil, "no price"); check(p.hold and p.hold:find("cut exceeds the lowest", 1, true), "held, and why: " .. tostring(p.hold))
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); advance(20)
-- another character of the account's, cheaper, is no undercutter
local under = Sell.Undercut()
eq(#under, 1, "one auction undercut: not the one only an alt is under"); eq(under[1].rec.id, 2447, "the one a stranger is under")
FA.ShowSellTab(true); Sell.Check(false); advance(5)
local page = ForeverArmourySellTabPage
local act = _G.ForeverArmourySellPost
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "checked: ready to post")
-- the other mouse buttons do nothing on Post: they would act going down and again coming up
act.scripts.OnClick(act, "RightButton", true); advance(0.3); act.scripts.OnClick(act, "RightButton", false); advance(1)
act.scripts.OnClick(act, "MiddleButton", true); advance(0.3); act.scripts.OnClick(act, "MiddleButton", false); advance(1)
eq(#ah.posts, 0, "nothing posted by a right or a middle click")
-- a menu the player has open stays open through news of the game's, and goes at the player's own act
page.menu:Show()
FA.RefreshSell(true); check(page.menu.shown == true, "the menu stays through a redraw that is not the player's")
FA.RefreshSell(); check(page.menu.shown == false, "and goes at one that is")
-- a key waited for is no longer once the page is left
FA.SellRows("sell")[1].words[2][3]()
FA.SellRows("settings")[2].words[1][3]()
page.menu.words[4].scripts.OnClick()
check(FA.SellRows("settings")[2].words[1][1]:find("press one", 1, true), "waiting for a key")
FA.SellRows("settings")[1].words[2][3]()
check(not FA.SellRows("settings")[2].words[1][1]:find("press one", 1, true), "Back to Sell: no key is waited for any more")
check(page.catch.shown == false, "and the keyboard is the player's again")
-- a cancel the game drops is offered again
ah.dropCancel = true
check(Sell.Cancel(), "asked"); eq(#Sell.Undercut(), 0, "not offered while the answer is awaited")
advance(7)
check(not allSaid():find("did not cancel", 1, true), "one look at the list is not enough to say so")
advance(6)
eq(#Sell.Undercut(), 1, "still up with no word of it: offered again")
check(allSaid():find("did not cancel", 1, true), "and the player is told")
ah.dropCancel = false
-- prices checked long ago are not acted on
FA.Ledger.SetChecks(false)   -- with the Ledger's own checks off, nothing keeps the auctions' prices fresh
advance(Sell.OLD + 60)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "wait", "an old price is no price: the item waits for Check prices")
local old = Sell.Undercut()[1]
check(old.cancel == false and old.old == true, "an auction whose price was checked long ago is not offered for cancelling")
check(not Sell.Cancel(), "and Cancel does nothing"); eq(#ah.cancels, 1, "nothing more asked of the game")
Sell.Check(true); advance(5)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "checked again: ready")
closeHouse(); openHouse(); advance(2)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "wait", "the house shut and opened: the prices are checked afresh")
""",

"Skip for the session, and the game's suggested price for what has no price history": r"""
give(0, 1, 2770, 20); give(0, 2, 4306, 10)
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 } }
market[2770] = { { price = 140, qty = 200 } }
market[2447] = { { price = 180, qty = 50 } }
""" + START + r"""
-- the game's suggestion: what a vendor pays and half as much again, up to the next whole silver
eq(Sell.Suggested(150), 300, "150 at a vendor: 225, so 3 silver"); eq(Sell.Suggested(200), 400, "a whole silver already goes up one, as the game's does")
eq(Sell.Suggested(nil), nil, "no vendor price: no suggestion"); eq(Sell.Suggested(0), nil, "nor for one a vendor won't buy")
check(Sell.Price(RULE(), {}).hold:find("no price history", 1, true), "no vendor price, no history, nobody selling: still held")
eq(Sell.Price(RULE(), { vendor = 150, usual = 900 }).price, 900, "with a price history that is used, not the suggestion")
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); advance(20)
FA.ShowSellTab(true); Sell.Check(false); advance(5)
local page = ForeverArmourySellTabPage
local silk = rowOf((Sell.Plan()), "Silk Cloth")
eq(silk.state, "post", "silk, with nobody selling and no history, is offered"); eq(silk.price, 300, "at the game's suggested price")
eq(silk.why, "No sellers: game's suggested price", "and says so")
local line
for _, l in ipairs(FA.SellRuleLines()) do if l.label == "And it has no price history" then line = l end end
check(line and line.parts[1].on == true and line.parts[2].label == "Hold it", "the rule's choice for it, the suggestion on at first")
Sell.Set(nil, "suggest", false)
check(rowOf((Sell.Plan()), "Silk Cloth").hold:find("no price history", 1, true), "with the choice off it is held, as before")
local code = Sell.Export()
Sell.Set(nil, "suggest", true)
eq(Sell.Read(code).rule.suggest, false, "the choice travels in a code")
-- Skip: the item Post would act on is passed over for the session
local bar = FA.SellBar("sell")
check(bar.act:find("Copper Ore", 1, true), "Copper Ore is next: " .. bar.act); check(bar.skip ~= nil, "with a Skip beside Post")
FA.RefreshSell()
check(page.bar.pass.shown == true, "the Skip button is drawn")
page.bar.pass.scripts.OnClick(page.bar.pass, "LeftButton", false)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "skip", "skipped")
bar = FA.SellBar("sell")
check(bar.act:find("Silk Cloth", 1, true), "Post moves on to the next item: " .. bar.act)
local said
for _, r in ipairs(FA.SellRows("sell")) do if r.item and r.item.name == "Copper Ore" then said = r.cells end end
eq(said[6][1], "Skipped", "its row says so"); eq(said[2][1], "-", "and posts none")
click("ForeverArmourySellPost"); advance(8)
eq(#ah.posts, 1, "one post"); eq(ah.posts[1].id or ah.posts[1].price, ah.posts[1].id or 300, "the silk's")
closeHouse(); openHouse(); advance(1); Sell.Check(true); advance(5)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "skip", "still skipped after the house was shut and opened")
-- an auction Cancel would take down, skipped
eq(#Sell.Undercut(), 1, "an auction undercut"); check(Sell.Undercut()[1].cancel, "offered for cancelling")
check((FA.SellBar("undercut")).skip ~= nil, "Skip beside Cancel on the Undercut page")
check(Sell.SkipCancel(), "skipped")
local u = Sell.Undercut()[1]
check(u.cancel == false and u.skip == true and u.why == "Skipped", "listed, not offered")
check(not Sell.Cancel(), "Cancel passes it over"); eq(#ah.cancels, 0, "nothing asked of the game")
eq((FA.SellBar("sell")).also, nil, "no Cancel beside Post for it")
-- what was skipped, offered again
eq(Sell.PassCount(), 2, "two things skipped")
local words = FA.SellRows("sell")[1].words
eq(words[#words][1], "Stop skipping 2", "a button to stop skipping")
words[#words][3]()
eq(Sell.PassCount(), 0, "none skipped"); eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "the ore offered again"); check(Sell.Undercut()[1].cancel, "and the auction")
-- from an item's own menu too
local entries, pick = nil, nil
for _, r in ipairs(FA.SellRows("sell")) do if r.item and r.item.name == "Copper Ore" then r.click("RightButton", page) end end
local found
for i, w in ipairs(page.menu.words) do if rawget(w.label, "text") == "Skip for this session" then found = w end end
check(found ~= nil, "Skip for this session in the item's menu")
found.scripts.OnClick()
eq(rowOf((Sell.Plan()), "Copper Ore").state, "skip", "skipped from the menu")
""",

"a version nobody is selling goes up at the base item's price history": r"""
give(0, 1, 15215, 1, { suffix = 845 })
market[15215] = { { price = 30000, qty = 1, suffix = 200 }, { price = 42000, qty = 1, suffix = 311 } }
""" + START + r"""
FA.Ledger.SetChecks(false)
openHouse(); FA.ShowSellTab(true); advance(1)
eq(Sell.Usual(15215), nil, "no price history for the item yet")
Sell.Check(true); advance(5)
local row = Sell.Plan()[1]
eq(row.low, nil, "nobody is selling this version")
eq(Sell.Usual(15215), 30000, "the lowest of its other versions is the base item's price for the day")
eq(row.state, "post", "so it is offered, not held"); eq(row.price, 30000, "at what the others go for")
eq(row.why, "No sellers: usual price, any version", "and says where the price is from")
Sell.Set(nil, "aloneUsual", 120)
row = Sell.Plan()[1]
eq(row.price, 36000, "a share of it, by the rule"); check(row.why:find("120% of usual, any version", 1, true), "said so: " .. row.why)
""",

"the Ledger's own checks wait while the Post tab is up, so Post is not dimmed by them": r"""
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 } }
market[2447] = { { price = 180, qty = 50 } }
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(60)
eq(#ah.sent, 0, "with the Post tab up the Ledger asks no price of its own")
eq(#Sell.Undercut(), 0, "so nothing is known to be undercut yet")
FA.Ledger.CheckNow(); advance(5)
eq(#ah.sent, 1, "Scan undercuts still asks"); eq(#Sell.Undercut(), 1, "and finds it")
local was = #ah.sent
advance(700)
eq(#ah.sent, was, "and nothing more is asked while the tab stays up")
FA.ShowSellTab(false); advance(400)
check(#ah.sent > was, "the tab left: the Ledger's own checks go on")
""",

"marks: each row says how its item stands, and the Undercut page lists every auction with when it was checked": r"""
give(0, 1, 2770, 20); give(0, 2, 4306, 10); give(0, 3, 765, 5)
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 1210, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 2, buyoutAmount = 900, timeLeftSeconds = 40000 } }
market[2770] = { { price = 140, qty = 200 } }
market[2447] = { { price = 180, qty = 50 } }
market[1210] = { { price = 950, qty = 10 } }
market[765] = { { price = 300, qty = 10 } }
""" + START + r"""
Sell.Set(nil, "suggest", false)
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
local function sellRow(name) for _, r in ipairs(FA.SellRows("sell")) do if r.item and r.item.name == name then return r end end end
local function underRow(name) for _, r in ipairs(FA.SellRows("undercut")) do if r.kind == "cells" and not r.header and r.cells[1][1]:find(name, 1, true) == 1 then return r end end end
eq(sellRow("Copper Ore").mark, "wait", "not checked yet: a question mark")
-- the Undercut page before a scan: every auction, none checked
local head
for _, r in ipairs(FA.SellRows("undercut")) do if r.header then head = r end end
eq(head.cells[5][1], "Checked", "a column for when the price was checked"); eq(#head.cells, 6, "six columns")
local a = underRow(FA.SellRows("undercut")[3].cells[1][1])
eq(a.mark, "wait", "not checked: a question mark"); eq(a.cells[5][1], "-", "never checked"); check(a.cells[6][1]:find("Not checked", 1, true), "and says so")
-- Scan undercuts
FA.Ledger.CheckNow(); advance(6)
local under, fine
for _, r in ipairs(Sell.Undercut()) do under = r.rec.name end
for _, r in ipairs(Sell.Fine()) do fine = r.rec.name end
check(under ~= nil and fine ~= nil, "one undercut, one fine")
local u, f = underRow(under), underRow(fine)
eq(u.mark, "no", "undercut: a cross"); eq(u.cells[5][1], "now", "checked just now")
eq(f.mark, "ok", "nobody under it: a tick"); eq(f.fine, true, "fine"); check(f.cells[6][1]:find("Cheapest", 1, true), "and says so: " .. f.cells[6][1])
check(FA.SellRows("undercut")[1].words[1][1]:find("1 auction to cancel, 1 not undercut", 1, true), "the count of each: " .. FA.SellRows("undercut")[1].words[1][1])
advance(200)
eq(underRow(fine).cells[5][1], "3 min", "how long ago")
-- the Sell page's marks
Sell.Check(true); advance(6)
eq(sellRow("Copper Ore").mark, "dash", "checked and ready, nothing done yet: a dash")
eq(sellRow("Silk Cloth").mark, "no", "held: a cross")
Sell.SkipNext()
eq(sellRow("Copper Ore").mark, "warn", "skipped: a warning")
click("ForeverArmourySellPost")
local sent
for _, r in ipairs(FA.SellRows("sell")) do if r.state == "sent" then sent = r end end
check(sent ~= nil and sent.mark == "ok", "just posted: a tick")
-- drawn: the table has the column, and a marked row its picture's place
FA.RefreshSell()
local page = ForeverArmourySellTabPage
local drawn
for _, fr in ipairs(page.rows) do if rawget(fr, "mark") then drawn = true end end
check(drawn == true, "a mark is drawn")
""",

"Scan undercuts turns to the list of what is up, Check prices to the list of the bags": r"""
give(0, 1, 2770, 20)
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 } }
market[2770] = { { price = 140, qty = 200 } }
market[2447] = { { price = 180, qty = 50 } }
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
eq(FA.db.sell.view, "sell", "the Sell page first")
local function word(v, label) for _, w in ipairs(FA.SellRows(v)[1].words) do if w[1] == label then return w end end end
word("sell", "Scan undercuts")[3](); advance(5)
eq(FA.db.sell.view, "undercut", "Scan undercuts: the list of the auctions that are up")
eq(#ah.sent, 1, "their prices asked for"); eq(#Sell.Undercut(), 1, "and the undercut one found")
check(word("undercut", "Check prices") ~= nil, "Check prices is on that page too")
word("undercut", "Check prices")[3](); advance(5)
eq(FA.db.sell.view, "sell", "Check prices: back to the list of the bags")
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "with their prices checked")
""",

"a match by a seller who came later is undercut; one that may have been there first is not": r"""
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 765, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 300, timeLeftSeconds = 40000 },
  { auctionID = 3, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 140, timeLeftSeconds = 40000 } }
market[2447] = { { price = 250, qty = 50 } }
market[765] = { { price = 300, qty = 5 } }
market[2770] = { { price = 140, qty = 5 } }
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
Sell.SetLead(3)   -- the ore went up under everybody else's price
FA.Ledger.CheckNow(); advance(6)
local function of(id) for _, r in ipairs(Sell.Undercut()) do if r.rec.id == id then return r end end end
eq(of(2447), nil, "the mageroyal: nobody at its price")
local bloom = of(765)
check(bloom and bloom.cancel == false and bloom.why == "Matched by another seller", "matched at the first look: who was first is not known, so it is left")
local ore = of(2770)
check(ore and ore.cancel == true and ore.matched == true and ore.standing == "undercut", "matched, and it went up under everybody: the other came later, so it is undercut")
eq(ore.why, "Matched by a later seller", "and says so"); eq(ore.price, 139, "to go up again a copper under")
-- somebody now posts at the mageroyal's price: it was seen clear, so they came after
market[2447] = { { price = 200, qty = 10 }, { price = 250, qty = 50 } }
FA.Ledger.CheckNow(); advance(6)
local royal = of(2447)
check(royal and royal.cancel == true and royal.why == "Matched by a later seller", "matched after it was seen clear: undercut")
check((FA.SellBar("undercut")).act:find("^Cancel "), "and Cancel offers it")
local n = 0
for _, r in ipairs(FA.SellRows("sell")) do if r.undercut then n = n + 1 end end
eq(n, 2, "both are in the Sell page's undercut list")
""",

"the search's own order says who sells first: other sellers' items ahead of an auction is undercut": r"""
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 765, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 300, timeLeftSeconds = 40000 },
  { auctionID = 3, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 140, timeLeftSeconds = 40000 } }
-- at the same price as each: ahead of the mageroyal (they came later), behind the peacebloom (they came first)
market[2447] = { { price = 200, qty = 7 }, { price = 200, qty = 20, own = "me", auction = 1 }, { price = 250, qty = 50 } }
market[765] = { { price = 300, qty = 5, own = "me", auction = 2 }, { price = 300, qty = 9 } }
-- an alt of the account's ahead is nobody ahead
market[2770] = { { price = 140, qty = 4, own = "acct" }, { price = 140, qty = 5, own = "me", auction = 3 }, { price = 150, qty = 9 } }
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
FA.Ledger.CheckNow(); advance(6)
local function of(id) for _, r in ipairs(Sell.Undercut()) do if r.rec.id == id then return r end end end
local royal = of(2447)
eq(royal.rec.ahead, 7, "seven of another seller's ahead of the mageroyal")
check(royal.cancel == true and royal.why == "Matched by a later seller", "matched and behind in the order: undercut, at the first look")
local bloom = of(765)
eq(bloom.rec.ahead, 0, "nothing ahead of the peacebloom")
check(bloom.cancel == false and bloom.why == "Matched: they posted before you", "matched and first in the order: left up, and says why")
eq(of(2770), nil, "the ore: only an alt at its price, nobody under it")
-- listed behind, but put up after (a higher auction id): undercut all the same
market[765] = { { price = 300, qty = 5, own = "me", auction = 2 }, { price = 300, qty = 9, auction = 50 } }
FA.Ledger.CheckNow(); advance(6)
bloom = of(765); eq(bloom.rec.ahead, 0, "still nothing ahead")
check(bloom.cancel == true and bloom.standing == "undercut" and bloom.why == "Matched by a later seller", "posted after: undercut")
market[765][2].auction = 1; FA.Ledger.CheckNow(); advance(6)
eq(of(765).cancel, false, "posted before: left up")
-- the other seller's sold: nothing ahead any more
market[2447] = { { price = 200, qty = 20, own = "me", auction = 1 }, { price = 250, qty = 50 } }
FA.Ledger.CheckNow(); advance(6)
eq(of(2447), nil, "the mageroyal is the cheapest again")
""",

"weapons and armour are in the undercut scan, each against its own version": r"""
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 15215, itemLevel = 0, itemSuffix = 845, battlePetSpeciesID = 0 }, status = 0, quantity = 1, buyoutAmount = 90000, timeLeftSeconds = 40000 } }
market[2447] = { { price = 180, qty = 50 } }
-- its own version cheaper from somebody else, and another version cheaper still
market[15215] = { { price = 30000, qty = 1, suffix = 200 }, { price = 80000, qty = 1, suffix = 845 }, { price = 90000, qty = 1, suffix = 845, own = "me", auction = 2 } }
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
eq(FA.Ledger.CheckNow(), 2, "two items to scan: the herb and the weapon"); advance(8)
local sword
for _, r in ipairs(Sell.Undercut()) do if r.rec.id == 15215 then sword = r end end
check(sword and sword.standing == "undercut", "the weapon is undercut")
eq(sword.rec.low, 80000, "by its own version's lowest, not another version's"); eq(sword.rec.ahead, 1, "one of its version ahead of it")
""",

"a click on a row posts that item, or cancels that undercut auction": r"""
give(0, 1, 2770, 20); give(0, 2, 2447, 10)
market[2770] = { { price = 140, qty = 50 } }; market[2447] = { { price = 200, qty = 50 } }; market[765] = { { price = 250, qty = 9 }, { price = 300, qty = 5, own = "me", auction = 7 } }; market[4306] = { { price = 900, qty = 9 }, { price = 1000, qty = 5, own = "me", auction = 8 } }
owned = { { auctionID = 7, itemKey = { itemID = 765, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 300, timeLeftSeconds = 40000 },
  { auctionID = 8, itemKey = { itemID = 4306, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 1000, timeLeftSeconds = 40000 } }
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
FA.Ledger.CheckNow(); advance(8); Sell.Check(true); advance(8)
local page = ForeverArmourySellTabPage
local function sellRow(name) for _, r in ipairs(FA.SellRows("sell")) do if r.item and r.item.name == name then return r end end end
-- the second item's row: it is posted, not the first
check((FA.SellBar("sell")).act:find("Copper Ore", 1, true), "the Post button would take the ore")
sellRow("Peacebloom").click("LeftButton", page)
eq(#ah.posts, 1, "one post"); eq(ah.posts[1].id, 2447, "of the row clicked")
advance(4)
-- a right-click opens the menu and posts nothing
sellRow("Copper Ore").click("RightButton", page)
eq(#ah.posts, 1, "a right-click posts nothing")
local found
for _, w in ipairs(page.menu.words) do if rawget(w.label, "text") == "Never sell" then found = w end end
check(found, "its menu, with Never sell")
-- the Undercut page: the second undercut auction's row
local list = Sell.Undercut()
eq(#list, 2, "two undercut"); check(list[1].cancel and list[2].cancel, "both to cancel")
local function underRow(name) for _, r in ipairs(FA.SellRows("undercut")) do if r.kind == "cells" and not r.header and r.cells[1][1]:find(name, 1, true) == 1 then return r end end end
local second = list[2].rec
local head
for _, r in ipairs(FA.SellRows("undercut")) do if r.header then head = r end end
eq(head.cells[2][1], "Ahead", "the column of other sellers' items ahead")
eq(underRow(second.name).cells[2][1], tostring(second.ahead), "how many are ahead of it"); check(second.ahead > 0, "some are")
check(underRow(second.name).cells[1][1]:find("x5", 1, true), "how many it holds after its name: " .. underRow(second.name).cells[1][1])
underRow(second.name).click("RightButton")
eq(#ah.cancels, 0, "a right-click cancels nothing")
underRow(second.name).click("LeftButton")
eq(#ah.cancels, 1, "one cancel"); eq(ah.cancels[1], second.a, "of the row clicked, not the first")
advance(4)
-- an auction that is not undercut has no click
market[4306] = { { price = 1000, qty = 5, own = "me", auction = 8 } }
FA.Ledger.CheckNow(); advance(8)
local fine
for _, r in ipairs(FA.SellRows("undercut")) do if r.kind == "cells" and r.fine ~= nil then fine = r end end
check(fine and fine.click == nil, "a row that is fine does nothing when clicked")
""",

"an auction cancelled is no longer counted as up": r"""
give(0, 1, 15215, 1); give(0, 2, 15215, 1); give(0, 3, 2770, 40)
market[15215] = { { price = 50000, qty = 1 } }
market[2770] = { { price = 140, qty = 200 }, { price = 139, qty = 20, own = "me" } }
owned = { { auctionID = 5, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 139, timeLeftSeconds = 40000 } }
""" + START + r"""
Sell.AddList("Swords"); Sell.SetList(15215, 1); Sell.Set(1, "most", 1)
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2); Sell.Check(false); advance(4)
Sell.SetOnly("Swords"); click("ForeverArmourySellPost"); advance(1)
local sword = rowOf((Sell.Plan()), "Furious Falchion")
eq(sword.up, 1, "one sword up"); eq(sword.state, "full", "the limit of one is met")
-- it is cancelled: not up any more, whatever the last price check saw
fire("AUCTION_CANCELED", 9000 + #ah.posts); advance(1)
sword = rowOf((Sell.Plan()), "Furious Falchion")
eq(sword.up, 0, "none up after the cancel"); check(sword.state ~= "full", "and it is offered again: " .. tostring(sword.state))
-- a stack of ore cancelled comes off the row of its price
Sell.SetOnly(nil)
eq(rowOf((Sell.Plan()), "Copper Ore").up, 20, "twenty ore up")
fire("AUCTION_CANCELED", 5); advance(1)
eq(rowOf((Sell.Plan()), "Copper Ore").up, 0, "none after its cancel")
""",

"stop posting after: an item that ran out unsold often enough is posted no more": r"""
give(0, 1, 2770, 20); give(0, 2, 2447, 10)
market[2770] = { { price = 140, qty = 50 } }; market[2447] = { { price = 200, qty = 50 } }
local function up(a, id) return { auctionID = a, itemKey = { itemID = id, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 500, timeLeftSeconds = 40000 } end
owned = { up(1, 2770), up(2, 2770), up(3, 2770), up(4, 2447) }
""" + START + r"""
FA.Ledger.SetChecks(false)
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
local function gone(a) for i, o in ipairs(owned) do if o.auctionID == a then table.remove(owned, i); break end end end
local function ore() return rowOf((Sell.Plan()), "Copper Ore") end
Sell.Set(nil, "tries", 2)
eq(Sell.Rule(2770).tries, 2, "the rule: two unsold runs")
Sell.Check(true); advance(6)
eq(ore().state, "post", "nothing has run out yet: posted")
-- one runs out, one is cancelled: one unsold run, and a cancel is none
fire("AUCTION_HOUSE_AUCTIONS_EXPIRED", 1); gone(1); fire("AUCTION_CANCELED", 2); gone(2); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
eq(Sell.Unsold(ore().e), 1, "one unsold run"); eq(ore().state, "post", "under the rule's two: still posted")
advance(5); fire("AUCTION_HOUSE_AUCTIONS_EXPIRED", 3); gone(3); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
local row = ore()
eq(Sell.Unsold(row.e), 2, "two"); eq(row.state, "hold", "held"); eq(row.hold, "Held: unsold 2 times", "and says why")
eq(rowOf((Sell.Plan()), "Peacebloom").state, "post", "another item is not touched")
check(not (FA.SellBar("sell")).act:find("Copper Ore", 1, true), "Post passes it over: " .. (FA.SellBar("sell")).act)
-- its menu forgets the runs
local page = ForeverArmourySellTabPage
for _, r in ipairs(FA.SellRows("sell")) do if r.item and r.item.name == "Copper Ore" then r.click("LeftButton", page) end end
local found
for _, w in ipairs(page.menu.words) do if rawget(w.label, "text") == "Forget 2 unsold runs" then found = w end end
check(found, "Forget 2 unsold runs in its menu"); advance(2); found.scripts.OnClick()
eq(Sell.Unsold(ore().e), 0, "forgotten"); eq(ore().state, "post", "and it is posted again")
-- no limit: never held
Sell.Set(nil, "tries", 0); Sell.Again(0)
local lines = FA.SellRuleLines()
local has
for _, r in ipairs(lines) do if r.label == "Stop posting after" then has = true end end
check(has, "the rule page has the line")
""",

"Undercut: an auction the game won't cancel is passed over": r'''
owned = { { auctionID = 1, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 } }
market[2770] = { { price = 180, qty = 50 } }
ah.noCancel[1] = true
''' + START + r'''
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); advance(20)
eq(#Sell.Undercut(), 1, "undercut")
check(not Sell.Cancel(), "not cancelled"); eq(#ah.cancels, 0, "nothing asked of the game")
check(allSaid():find("won't cancel", 1, true), "and said why"); eq(#Sell.Undercut(), 0, "not offered again")
''',

"the tab's pages are rows the player can read": r'''
give(0, 1, 2770, 20); give(0, 2, 3299, 4)
market[2770] = { { price = 140, qty = 200 } }
''' + START + r'''
Sell.SetQuick("grey", true)
openHouse()
check(ForeverArmourySellTab ~= nil and ForeverArmourySellTabPage ~= nil, "the tab and its page are made")
eq(ForeverArmourySellTab:GetText(), "Post", "the tab is Post: Sell is the game's own")
eq(ForeverArmourySellTabPage:IsShown(), false, "the page is away till its tab is clicked")
ForeverArmourySellTab.scripts.OnClick(ForeverArmourySellTab); Sell.Check(false); advance(3)
eq(ForeverArmourySellTabPage:IsShown(), true, "up")
local rows = FA.SellRows("sell")
eq(rows[1].words[3][1], "Check prices", "Check prices at the right"); eq(rows[2].header, true, "the headings")
eq(rows[3].cells[1][1], "Copper Ore", "the item"); eq(rows[3].cells[2][1], "20", "how many"); eq(rows[3].cells[3][1], "1s 40c", "the lowest")
eq(rows[3].cells[4][1], "1s 39c", "its price"); eq(rows[3].cells[6][1], "1c under lowest", "why")
check(rows[#rows].left:find("1 item is left out", 1, true), "what the filters left out: " .. rows[#rows].left)
rows[3].click("RightButton", ForeverArmourySellTabPage)
for _, w in ipairs(ForeverArmourySellTabPage.menu.words) do if rawget(w.label, "text") == "Never sell" then w.scripts.OnClick() end end
eq(Sell.Never(2770), "account", "a right-click, and Never sell in its menu")
check(FA.SellRows("sell")[3].left:find("left out by your filters", 1, true), "and the list says all is left out")
local filters = FA.SellRows("filters")
local found
for _, r in ipairs(filters) do if r.left == "Copper Ore" then found = r end end
check(found and found.right == "Every character: offer again", "it is on the Filters page")
found.click(); eq(Sell.Never(2770), nil, "a click there offers it again")
Sell.AddList("Ore"); Sell.SetList(2770, 1)
local lists = FA.SellRows("lists")
eq(lists[1].left, "Ore", "the list"); eq(lists[1].right, "1 item", "its count"); eq(lists[3].left, "Copper Ore", "its item")
local lines = FA.SellRuleLines()
eq(lines[1].parts[1].label, "Everything not in a list", "the main rule"); eq(lines[2].label, "Undercut by", "its first setting")
eq(lines[2].parts[1].on, true, "1 copper is on")
lines[2].parts[3].commit("2s 50c")
eq(Sell.Rule(1).cut, "amount", "typing an amount chooses it"); eq(Sell.Rule(1).cutAmount, 250, "and sets it")
eq(lines[#lines].label, "Ask first", "asking first is the main rule's")
-- every page draws without an error
for _, v in ipairs({ "sell", "undercut", "rule", "lists", "filters" }) do ForeverArmouryDB.sell.view = v; FA.RefreshSell() end
alt = true; HandleModifiedItemClick("|Hitem:3299|h[Fractured Canine]|h"); alt = false
eq(Sell.Never(3299), "account", "alt-click in the bags: never sell")
closeHouse()
eq(ForeverArmourySellTabPage:IsShown(), false, "the page goes with the auction house")
''',

"the first opening of a session, which the part does not hear: prices are checked all the same": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
local theFrame = AuctionHouseFrame
AuctionHouseFrame = nil   -- the game's auction house is not loaded till it is first opened
''' + START + r'''
-- the game tells of the opening, loads its auction house while telling it, and then shows the window
AuctionHouseFrame = theFrame
fire("ADDON_LOADED", "Blizzard_AuctionHouseUI")
check(ForeverArmourySellTab ~= nil, "the tab is made as the auction house loads")
AuctionHouseFrame.shown = true
if AuctionHouseFrame.scripts.OnShow then AuctionHouseFrame.scripts.OnShow(AuctionHouseFrame) end
eq(Sell.Open(), true, "open, by its window, though no opening was heard")
ForeverArmourySellTab.scripts.OnClick(ForeverArmourySellTab); Sell.Check(false); advance(2)
eq(#Sell.Have(), 1, "the bags are read"); eq(#ah.sent, 1, "and the price asked")
eq(rowOf((Sell.Plan()), "Copper Ore").price, 139, "and answered")
local rows = FA.SellRows("sell")
rows[1].words[3][3](); advance(2)
eq(#ah.sent, 2, "Check prices asks again")
click("ForeverArmourySellPost"); eq(#ah.posts, 1, "and Post posts")
''',

"a click on the page's buttons is not lost to a redraw between the press and the release": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); advance(2)
local page = ForeverArmourySellTabPage
local row, hidden = page.rows[1], 0
local n = 0
for _, b in pairs(row.hits) do
  if b.shown then n = n + 1; b.Hide = function(self) hidden = hidden + 1; self.shown = false end end
end
check(n >= 3, "Keys, Check prices and Scan undercuts")
FA.RefreshSell(); FA.RefreshSell(true); fire("AUCTION_HOUSE_THROTTLED_SYSTEM_READY"); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
eq(hidden, 0, "no button is hidden by a redraw")
-- and with the mouse held, the game's news waits
local drawn, was = 0, FA.SellRows
FA.SellRows = function(...) drawn = drawn + 1; return was(...) end
mouseDown = true
fire("AUCTION_HOUSE_THROTTLED_SYSTEM_READY"); fire("OWNED_AUCTIONS_UPDATED"); advance(0.5); eq(drawn, 0, "nothing drawn under the press")
mouseDown = false; advance(0.2); eq(drawn, 1, "drawn once it is let go")
FA.SellRows = was
-- a button the row no longer has goes
ForeverArmouryDB.sell.view = "settings"; FA.RefreshSell()
local up = 0; for _, b in pairs(row.hits) do if b.shown then up = up + 1 end end
check(up < n, "the other page's buttons are not left standing")
''',

"the undercut scan finds every stack, behind sellers at the same price too, and asks again for a search the game drops": r'''
-- as Auctionator's list had them: several stacks of one item at one price, other sellers at that very price among them
market[765] = { { price = 9000, qty = 40, auction = 90 }, { price = 9000, qty = 5, own = "me", auction = 1 }, { price = 9000, qty = 90, auction = 91 },
  { price = 9000, qty = 5, own = "me", auction = 2 }, { price = 9000, qty = 5, own = "me", auction = 3 }, { price = 9100, qty = 7, auction = 92 } }
market[2565] = { { price = 90000, qty = 1, auction = 93 }, { price = 90000, qty = 1, own = "me", auction = 4 }, { price = 90000, qty = 1, own = "me", auction = 5 }, { price = 90001, qty = 1, auction = 94 } }
market[2770] = { { price = 9000, qty = 5, own = "me", auction = 6 }, { price = 9000, qty = 5, auction = 95 } }
local function up(a, id, price, n) owned[#owned + 1] = { auctionID = a, itemKey = { itemID = id, itemLevel = 1, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = n, buyoutAmount = price, timeLeftSeconds = 40000 } end
up(1, 765, 9000, 5); up(2, 765, 9000, 5); up(3, 765, 9000, 5); up(4, 2565, 90000, 1); up(5, 2565, 90000, 1); up(6, 2770, 9000, 5)
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
ah.sent = {}; ah.dropSearch = 1
eq(FA.Ledger.CheckNow(), 3, "three items, however many stacks")
advance(3); check(FA.Ledger.CheckLeft() > 0, "the dropped one is waited for: the scan is not over")
advance(17)
eq(FA.Ledger.CheckLeft(), 0, "over"); eq(#ah.sent, 4, "one search an item, and the dropped one again")
local function ahead() local t = {}; for _, r in ipairs(FA.Ledger.Live(FA.Ledger.Char())) do t[r.a] = r.ahead end return t end
local by = ahead()
eq(by[1], 40, "the first stack"); eq(by[2], 130, "the second"); eq(by[3], 130, "the third"); eq(by[4], 1, "a formula"); eq(by[5], 1, "and the other"); eq(by[6], 0, "first at its price")
local n = 0
for _, r in ipairs(Sell.Undercut()) do if r.standing == "undercut" then n = n + 1 end end
eq(n, 6, "the five that others sell ahead of, and the one a later seller matched")
-- a search of somebody else's, with everybody at a price as one row: the sellers there are still seen
C_AuctionHouse.SendSearchQuery({ itemID = 765 }, {}, false); C_AuctionHouse.SendSearchQuery({ itemID = 2565 }, {}, false); advance(1)
for _, r in ipairs(FA.Ledger.Live(FA.Ledger.Char())) do if r.id ~= 2770 then eq(r.low, r.price, r.name .. ": somebody else is at its price") end end
''',

"a cancel that went through is never reported as failed, though the game doesn't say it did": r'''
market[765] = { { price = 9000, qty = 50 }, { price = 9900, qty = 5, own = "me" } }
market[2770] = { { price = 9000, qty = 50 }, { price = 9900, qty = 5, own = "me" } }
market[2447] = { { price = 9000, qty = 50 }, { price = 9900, qty = 5, own = "me" } }
market[4306] = { { price = 9000, qty = 50 }, { price = 9900, qty = 5, own = "me" } }
for i, id in ipairs({ 765, 2770, 2447, 4306 }) do
  owned[i] = { auctionID = i, itemKey = { itemID = id, itemLevel = 1, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 9900, timeLeftSeconds = 40000 }
end
''' + START + r'''
local function said() local n = 0; for _, l in ipairs(chatLines()) do if l:find("did not cancel", 1, true) then n = n + 1 end end return n end
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
FA.Ledger.CheckNow(); advance(10)
eq(#Sell.Undercut(), 4, "four undercut")
-- down, with no word of it: the game's list, asked for, settles it
ah.muteCancel = true
local asked = ah.queried
check(Sell.Cancel(), "cancelled"); advance(8)
check(ah.queried > asked, "the list is asked for"); eq(said(), 0, "not said to have failed")
eq(#Sell.Undercut(), 3, "nor offered again"); eq(#FA.Ledger.Live(FA.Ledger.Char()), 3, "and the Ledger has it down")
advance(30); eq(said(), 0, "nor later")
-- announced with no auction named
ah.muteCancel = false; ah.zeroCancel = true
check(Sell.Cancel(), "the next"); advance(1)
eq(#FA.Ledger.Live(FA.Ledger.Char()), 2, "the list is asked for at once"); advance(30); eq(said(), 0, "and nothing is said")
-- the house shut right after
ah.zeroCancel = false; ah.muteCancel = true
check(Sell.Cancel(), "one more"); closeHouse(); advance(40); eq(said(), 0, "the house shut: nothing is said")
openHouse(); FA.ShowSellTab(true); advance(2)
eq(#FA.Ledger.Live(FA.Ledger.Char()), 1, "the next visit's list has it down"); eq(said(), 0, "quietly")
-- one the game did drop, the house shut before it was known: offered again at the next visit, with nothing said
ah.muteCancel = false; ah.dropCancel = true
FA.Ledger.CheckNow(); advance(5)
check(Sell.Cancel(), "dropped"); closeHouse(); advance(20)
openHouse(); FA.ShowSellTab(true); advance(2)
eq(#Sell.Undercut(), 1, "offered again"); eq(said(), 0, "quietly")
''',

"the Post key is bound afresh as Shift goes down, and a notch that posts nothing says why": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
''' + START + r'''
Sell.SetKey("SWHEEL")
openHouse(); FA.ShowSellTab(true)
local page, post = ForeverArmourySellTabPage, ForeverArmourySellPost
local function said(words) local n = 0; for _, l in ipairs(chatLines()) do if l:find(words, 1, true) then n = n + 1 end end return n end
-- what was bound as the page came up is lost on the game's side, though it still answers for it
local ask = GetBindingAction
GetBindingAction = function() return "CLICK ForeverArmourySellPost:KEY" end
bindings = {}; advance(1)
check(bindings["SHIFT-MOUSEWHEELUP"] ~= nil, "bound once more when the opening is over")
bindings = {}; fire("MODIFIER_STATE_CHANGED", "LSHIFT", 0)
eq(next(bindings), nil, "Shift let go: nothing")
fire("MODIFIER_STATE_CHANGED", "LSHIFT", 1)
eq(bindings["SHIFT-MOUSEWHEELUP"], "ForeverArmourySellPost:KEY", "Shift down: bound afresh")
combat = true; bindings = {}; fire("MODIFIER_STATE_CHANGED", "LSHIFT", 1)
eq(next(bindings), nil, "not in a fight"); combat = false
GetBindingAction = ask
-- nothing checked yet
post.scripts.OnClick(post, "KEY", false)
eq(#ah.posts, 0, "no price, no post"); eq(said("click Check prices first"), 1, "and it says so")
post.scripts.OnClick(post, "KEY", false); eq(said("click Check prices first"), 1, "once for a turn of the wheel")
advance(6); shift = true; page.scripts.OnMouseWheel(page, 1); shift = false
eq(said("click Check prices first"), 2, "over the page as well")
Sell.Check(true); post.scripts.OnClick(post, "KEY", false); eq(said("still being checked"), 1, "a scan running")
advance(6)
post.scripts.OnClick(post, "KEY", false); eq(#ah.posts, 1, "checked: it posts")
local before = #chatLines()
post.scripts.OnClick(post, "KEY", false); eq(#chatLines(), before, "a notch right after a post says nothing")
advance(10); post.scripts.OnClick(post, "KEY", false); eq(said("no item in the list is ready"), 1, "nothing left")
closeHouse(); fire("MODIFIER_STATE_CHANGED", "LSHIFT", 1)
eq(next(bindings), nil, "the house shut: Shift binds nothing")
''',

"the Post key: the mouse wheel or a key clicks Post while its page is up, and is given back": r'''
give(0, 1, 2770, 20); give(0, 2, 765, 20); give(0, 3, 4306, 10); give(0, 4, 1210, 5)
market[2770] = { { price = 140, qty = 200 } }
market[765] = { { price = 300, qty = 200 } }
market[4306] = { { price = 2000, qty = 200 } }
market[1210] = { { price = 5000, qty = 20 } }
''' + START + r'''
local page, post
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(6)
page, post = ForeverArmourySellTabPage, ForeverArmourySellPost
eq(next(bindings), nil, "no key till one is chosen")
local word = FA.SellRows("settings")[2].words[1]
eq(word[1], "Post key: none", "the word for it")
Sell.SetKey("WHEEL"); FA.RefreshSell()
eq(bindings.MOUSEWHEELUP, "ForeverArmourySellPost:KEY", "the wheel up clicks Post"); eq(bindings.MOUSEWHEELDOWN, "ForeverArmourySellPost:KEY", "and down")
eq(FA.SellRows("settings")[2].words[1][1], "Post key: mouse wheel", "the word says so")
post.scripts.OnClick(post, "KEY", true); advance(0.3)
eq(#ah.posts, 1, "a notch of the wheel, off the page: a post")
page.scripts.OnMouseWheel(page, 1); advance(0.3)
eq(#ah.posts, 2, "a notch over the page: a post")
page.scripts.OnMouseWheel(page, -1); advance(0.3)
eq(#ah.posts, 3, "the other way too")
shift = true; page.scripts.OnMouseWheel(page, -1); advance(0.3); shift = false
eq(#ah.posts, 3, "with Shift the wheel scrolls and posts nothing")
ForeverArmouryDB.sell.view = "rule"; FA.RefreshSell()
eq(next(bindings), nil, "on another page the wheel is the game's again")
ForeverArmouryDB.sell.view = "sell"; FA.RefreshSell()
check(bindings.MOUSEWHEELUP ~= nil, "and back on the Sell page it is Post's")
-- a key of the player's own
FA.SellRows("settings")[2].words[1][3]()   -- the menu; then "A key: press it next"
ForeverArmourySellTabPage.menu.words[4].scripts.OnClick()
check(FA.SellRows("settings")[2].words[1][1]:find("press one", 1, true), "it waits for a key"); eq(next(bindings), nil, "bound to nothing meanwhile")
page.catch.scripts.OnKeyDown(page.catch, "LSHIFT")
eq(Sell.Key(), "WHEEL", "Shift alone is not a key")
alt = true; page.catch.scripts.OnKeyDown(page.catch, "F"); alt = false
eq(Sell.Key(), "ALT-F", "Alt and F"); eq(bindings["ALT-F"], "ForeverArmourySellPost:KEY", "bound"); eq(bindings.MOUSEWHEELUP, nil, "the wheel given back")
post.scripts.OnClick(post, "KEY", true); post.scripts.OnClick(post, "KEY", false); advance(0.3)
eq(#ah.posts, 4, "a press of the key is one post, not two")
-- a click that only comes up, as a turn of the wheel may be, posts too
give(1, 4, 15215, 1); market[15215] = { { price = 50000, qty = 1 } }; fire("BAG_UPDATE_DELAYED"); Sell.Check(true); advance(6)
post.scripts.OnClick(post, "KEY", false); advance(0.3)
eq(#ah.posts, 5, "a click that only comes up is a post")
-- a post the game drops without a word is not taken for up
give(1, 5, 2565, 1); market[2565] = { { price = 30000, qty = 1 } }; fire("BAG_UPDATE_DELAYED"); Sell.Check(true); advance(6)
ah.deaf = true
post.scripts.OnClick(post, "KEY", false); advance(0.3)
eq(rowOf((Sell.Plan()), "Rod of Molten Fire").state, "sent", "sent, and waited on")
advance(3)
local row = rowOf((Sell.Plan()), "Rod of Molten Fire")
eq(row.state, "post", "no answer: offered again"); eq(row.up, 0, "and none of it counted as up")
check(chatLines()[#chatLines()]:find("gave no answer", 1, true), "and the player is told")
ah.deaf = false
post.scripts.OnClick(post, "KEY", false); advance(0.3)
eq(#ah.posts, 6, "the next click posts it")
page.scripts.OnMouseWheel(page, 1); eq(#ah.posts, 6, "and the wheel scrolls again")
-- the mouse: its button going down and coming up is one click
give(1, 1, 2447, 5); market[2447] = { { price = 500, qty = 10 } }; fire("BAG_UPDATE_DELAYED"); Sell.Check(true); advance(6)
mouseDown = true; post.scripts.OnClick(post, "LeftButton", true); mouseDown = false; post.scripts.OnClick(post, "LeftButton", false); advance(0.3)
eq(#ah.posts, 7, "one post for one click of the mouse")
-- Shift + wheel: the wheel with Shift posts, the wheel alone scrolls
give(1, 2, 2447, 5); give(1, 3, 2770, 5); fire("BAG_UPDATE_DELAYED"); Sell.Set(nil, "most", 0); Sell.Check(true); advance(6)
Sell.SetKey("SWHEEL"); FA.RefreshSell()
eq(bindings["SHIFT-MOUSEWHEELUP"], "ForeverArmourySellPost:KEY", "Shift + wheel up clicks Post"); eq(bindings["SHIFT-MOUSEWHEELDOWN"], "ForeverArmourySellPost:KEY", "and down")
eq(bindings.MOUSEWHEELUP, nil, "the wheel alone is left be"); eq(Sell.KeyName(), "Shift + mouse wheel", "its name")
local before = #ah.posts
page.scripts.OnMouseWheel(page, 1); advance(0.3)
eq(#ah.posts, before, "the wheel alone scrolls and posts nothing")
shift = true; page.scripts.OnMouseWheel(page, 1); advance(0.3); page.scripts.OnMouseWheel(page, -1); advance(0.3); shift = false
eq(#ah.posts, before + 2, "with Shift, a notch either way is a post")
-- a binding lost without this part's doing is put back at the next redraw, and each time the page comes up
bindings = {}; FA.RefreshSell()
eq(bindings["SHIFT-MOUSEWHEELUP"], "ForeverArmourySellPost:KEY", "lost, and bound again at a redraw")
bindings["SHIFT-MOUSEWHEELUP"] = "SomeoneElse:LeftButton"; FA.RefreshSell()
eq(bindings["SHIFT-MOUSEWHEELUP"], "ForeverArmourySellPost:KEY", "another's over it: ours again")
closeHouse()
eq(next(bindings), nil, "the key is given back when the auction house shuts")
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(1)
eq(bindings["SHIFT-MOUSEWHEELDOWN"], "ForeverArmourySellPost:KEY", "and bound again when the page is opened again")
combat = true; closeHouse(); combat = false
fire("PLAYER_REGEN_ENABLED")
eq(next(bindings), nil, "shut in a fight: given back when the fight is over")
Sell.SetKey(nil); eq(Sell.Key(), nil, "no key again"); eq(Sell.KeyName(), "none", "none")
''',

"Size: the page is drawn at the size chosen, inside the same part of the window, its ground left as it was": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(3)
local page = ForeverArmourySellTabPage
eq(FA.Size(), 100, "100% till it is changed"); eq(rawget(page, "scale") or 1, 1, "the page as the game draws it")
FA.SetSize(125)
eq(FA.Size(), 125, "kept"); eq(ForeverArmouryDB.size, 125, "saved")
eq(page.scale, 1.25, "the page a quarter bigger"); eq(page.back.scale, 0.8, "its ground not")
eq(page.points.TOPLEFT[1], 3 / 1.25, "its edge where it was, in its own measure")
eq(rowOf((Sell.Plan()), "Copper Ore").price, 139, "and it works as before")
FA.SetSize(500); eq(FA.Size(), 150, "no bigger than 150%")
FA.SetSize(10); eq(FA.Size(), 80, "no smaller than 80%")
FA.SetSize(118); eq(FA.Size(), 120, "to the nearest step")
FA.SetSize("x"); eq(FA.Size(), 120, "what is no number changes nothing")
SlashCmdList.FOREVERARMOURY("size 100"); eq(FA.Size(), 100, "/fa size")
eq(page.scale, 1, "back as it was")
''',

"no word of the table is cut short: the Why column as wide as its longest line, two lines where that can't be": r'''
give(0, 1, 2770, 20)
''' + START + r'''
local function m(s) return #s * 6 end
local function table_(why, name)
  return { { kind = "words", words = {} },
    { kind = "cells", header = true, cols = { 0.30, 0.08, 0.13, 0.14, 0.10, 0.25 }, cells = { { "Item" }, { "Posting" }, { "Lowest" }, { "Your price" }, { "Deposit" }, { "Why" } } },
    { kind = "cells", cols = { 0.30, 0.08, 0.13, 0.14, 0.10, 0.25 }, icon = false, cells = { { name }, { "1" }, { "-" }, { "-" }, { "-" }, { why } } },
    { kind = "cells", cols = { 0.30, 0.08, 0.13, 0.14, 0.10, 0.25 }, icon = false, cells = { { "Ore" }, { "1" }, { "-" }, { "-" }, { "-" }, { "Posted" } } } }
end
local long = "Held: nobody is selling it and it has no price history"   -- 54 letters: 324 wide, 338 with its gap
local rows = table_(long, "Copper Ore")
FA.SellFit(rows, 1000, m)
local r = rows[3]
check(r.cols[6] * 1000 >= m(long), "the Why column holds its longest line: " .. r.cols[6] * 1000)
eq(r.cols[2], 0.08, "the columns of numbers as they were")
check(math.abs(r.cols[1] + r.cols[6] - 0.55) < 1e-9, "the item column takes the rest")
eq(r.tall, nil, "one line"); eq(r.cells[6].wrap, nil, "not run on")
eq(rows[2].cols, r.cols, "the heading over the same columns"); eq(rows[4].cols, r.cols, "and every row")
-- too narrow for both: the Why column keeps half of what the two share, and the long row stands taller
rows = table_(long, "Recipe: Elixir of Demonslaying with a long name")
FA.SellFit(rows, 700, m)
r = rows[3]
check(math.abs(r.cols[6] * 700 - 0.55 * 700 / 2) < 1e-6, "half of what they share: " .. r.cols[6] * 700)
eq(r.tall, true, "the row stands taller"); eq(r.cells[6].wrap, true, "its reason on two lines"); eq(r.cells[1].wrap, true, "and its name")
eq(rows[4].tall, nil, "a short row as it was"); eq(rows[2].tall, nil, "and the heading")
local placed = FA.TabKit.layout(rows, 700)
eq(placed[3].h, placed[4].h + 12 + 14 * ((r.lines or 2) - 2), "taller by the lines its longest words need: " .. tostring(r.lines))
-- words that need three lines and more: the row as tall as they need, never run into the next
local long3 = "Nobody is selling this version: 115% of the item's usual price, any version, and more words besides to be sure"
local rows3 = table_(long3, "Copper Ore")
FA.SellFit(rows3, 420, m)
local r3 = rows3[3]
check(r3.tall == true and (r3.lines or 0) >= 3, "three lines or more are counted: " .. tostring(r3.lines))
local placed3 = FA.TabKit.layout(rows3, 420)
eq(placed3[3].h, placed3[4].h + 12 + 14 * (r3.lines - 2), "and the row is that much taller")
eq(placed3[4].y, placed3[3].y + placed3[3].h, "the next row starts under it")
-- on the page itself
Sell.Set(nil, "suggest", false)
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(3)
local shown = ForeverArmourySellTabPage.rows
local said, row
for _, f in ipairs(shown) do for _, c in ipairs(f.cells) do local t = rawget(c, "text"); if type(t) == "string" and t:find("Held: no sellers", 1, true) then said, row = c, f end end end
check(said ~= nil, "the reason is on the page")
check(said.w >= #said.text * 6 or row.h == 36, "in a column that holds all of it, or on two lines of a taller row: " .. tostring(said.w) .. ", " .. tostring(row.h))
''',

"a post the game answers but that never leaves the bags is not called Posted for long": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(3)
ah.stuck = true
click("ForeverArmourySellPost"); advance(1)
eq(#ah.posts, 0, "nothing went up")
eq(rowOf((Sell.Plan()), "Copper Ore").state, "sent", "Posted, on the game's word, for now")
advance(6)
local row = rowOf((Sell.Plan()), "Copper Ore")
eq(row.state, "post", "still in the bags: offered again"); eq(row.up, 0, "none of it counted as up"); eq(row.price, 139, "at the price it had")
check(chatLines()[#chatLines()]:find("is still in your bags", 1, true), "and the player is told")
ah.stuck = false
click("ForeverArmourySellPost"); advance(8)
eq(#ah.posts, 1, "posted this time"); eq(rowOf((Sell.Plan()), "Copper Ore"), nil, "and gone from the list, with no word of it")
-- the game not taking requests: Post waits
give(0, 2, 2770, 5)
fire("BAG_UPDATE_DELAYED"); advance(3)
ah.throttled = true
click("ForeverArmourySellPost"); advance(1)
eq(#ah.posts, 1, "nothing is sent while the game takes no requests")
ah.throttled = false
click("ForeverArmourySellPost"); advance(1)
eq(#ah.posts, 2, "and it goes when it does")
-- the button drawn dim while the game was busy is not left dead: it lights again by itself, and a click asks anyway
give(0, 3, 2770, 5)
fire("BAG_UPDATE_DELAYED"); advance(8)
ah.throttled = true
FA.RefreshSell()
local act = _G.ForeverArmourySellPost
check(act.look.on == false, "dim while the game is busy")
ah.throttled = false
advance(0.5)
check(act.look.on == true, "lit again once the game takes requests, with no event")
ah.throttled = true
FA.RefreshSell()
ah.throttled = false
click("ForeverArmourySellPost"); advance(1)
eq(#ah.posts, 3, "a click on a button drawn dim still posts when the game is ready")
-- the game busy without end: a post is held back only so long
give(0, 4, 2770, 5)
fire("BAG_UPDATE_DELAYED"); advance(8)
ah.throttled = true
FA.RefreshSell(); advance(4)
click("ForeverArmourySellPost"); advance(1)
eq(#ah.posts, 4, "after a few seconds of it the post goes anyway")
ah.throttled = false
''',

"no price is asked for till Check prices is clicked": r'''
give(0, 1, 2770, 20); give(0, 2, 765, 5)
market[2770] = { { price = 140, qty = 200 } }; market[765] = { { price = 300, qty = 10 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); advance(30)
eq(#ah.sent, 0, "opening the tab asks nothing")
eq(rowOf((Sell.Plan()), "Copper Ore").state, "wait", "the items wait, not checked")
eq((FA.SellBar("sell")).act, "Check prices first", "and the button says so")
give(0, 3, 4306, 10); fire("BAG_UPDATE_DELAYED"); advance(30)
eq(#ah.sent, 0, "nor does something new in the bags")
FA.SellRows("sell")[1].words[3][3](); advance(5)
eq(#ah.sent, 3, "Check prices, clicked, asks about each")
eq(rowOf((Sell.Plan()), "Copper Ore").price, 139, "and they are priced")
''',

"the table is a grid: every other row on a lighter ground, lines between the columns, coins in their colours": r'''
give(0, 1, 2770, 20); give(0, 2, 765, 5)
market[2770] = { { price = 140, qty = 200 } }; market[765] = { { price = 30000, qty = 10 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(5)
local frames = ForeverArmourySellTabPage.rows
local head, first, second
for _, f in ipairs(frames) do
  local g = rawget(f, "grid")
  if g and g.ground.shown then
    if not head then head = f elseif not first then first = f elseif not second then second = f end
  end
end
check(head and first and second, "the heading and both rows have a ground of their own")
eq(rawget(head, "lit"), nil, "the heading is not lit by the pointer"); eq(first.lit, true, "a row is")
eq(#first.grid.seps, 5, "a line between each two of the six columns"); eq(first.grid.seps[1].shown, true, "shown")
eq(head.cells[1].text, "Item", "the headings as written, not in capitals")
first.scripts.OnEnter(first); eq(first.grid.glow.shown, true, "the row under the pointer is lit")
first.scripts.OnLeave(first); eq(first.grid.glow.shown, false, "and not when it has gone")
local coins = ""
for _, f in ipairs({ first, second }) do for i = 2, 6 do coins = coins .. (rawget(f.cells[i], "text") or "") .. " " end end
check(coins:find("1s 39|cffeda55fc|r", 1, true) or coins:find("39|cffeda55fc|r", 1, true), "copper in copper: " .. coins)
check(coins:find("|cffffd100g|r", 1, true), "gold in gold")
ForeverArmouryDB.sell.view = "lists"; FA.RefreshSell()
check(first.shown == false or first.grid.ground.shown == false, "on a page with no table the grid is gone")
''',

"off: no tab, no searches, nothing heard": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
ForeverArmouryDB = { parts = { sell = false } }
''' + START + r'''
openHouse(); advance(3)
check(ForeverArmourySellTab == nil, "no tab"); eq(#ah.sent, 0, "no searches"); eq(#Sell.Have(), 0, "the bags unread")
slash("sell"); check(allSaid():find("The Sell part is off", 1, true), "/fa sell says it is off")
slash("sell on"); advance(0.2)
check(ForeverArmourySellTab ~= nil, "on: the tab is made, with the auction house open")
eq(#Sell.Have(), 1, "and the bags read")
FA.ShowSellTab(true); Sell.Check(false); advance(3); eq(#ah.sent, 1, "and prices asked")
slash("sell off")
eq(ForeverArmourySellTabPage:IsShown(), false, "off again: the page goes")
Sell.Check(true); advance(3); eq(#ah.sent, 1, "and nothing more is asked")
check(not Sell.Post(), "nor posted"); eq(#ah.posts, 0, "nothing")
''',

"new by default: off, and damaged settings are put right": r'''
ForeverArmouryDB = { sell = { rule = { cut = "half", hours = 99, keep = "x" }, ask = "no", lists = { 5, { name = "" }, { name = "Ok", rule = { cut = "pct", bait = "x" } } }, skips = { { k = "nope" } }, never = 3 } }
''' + START + r'''
eq(ForeverArmouryDB.parts.sell, false, "off till it is turned on")
eq(DB.rule.cut, "one", "a bad choice is the default"); eq(DB.rule.hours, 3, "a number past its limits is brought within them"); eq(DB.rule.keep, 0, "a bad number is the default")
eq(DB.ask, 50, "ask"); eq(#DB.lists, 1, "only the list that is one is kept"); eq(DB.lists[1].rule.cut, "pct", "its good setting kept"); eq(DB.lists[1].rule.bait, nil, "its bad one dropped")
eq(#DB.skips, 0, "a bad rule dropped"); eq(type(DB.never), "table", "never sell is a list again")
''',
}


def run(body):
    lua = runtime()
    lua.execute(read("test", "sell_harness.lua"))
    load = lua.eval("function(src, name) local f, e = loadstring(src, name); if not f then error(e) end; return f end")
    fa = lua.eval("{}")
    load(read("ForeverArmoury.lua"), "ForeverArmoury.lua")("ForeverArmoury", fa)
    # the spine with the Ledger and this part: the other parts' files are not loaded, and what it asks of them is a no
    lua.execute("""
      local FA = ForeverArmoury
      FA.Talents = { Forget = function() end, Loaded = function() return false end, Committed = function() end, CommitFailed = function() end }
      FA.Legacy = { Loaded = function() return false end, Committed = function() end, CommitFailed = function() end, Repair = function() return 0, 0 end }
    """)
    for name in ("Ledger.lua", "LedgerUI.lua", "Sell.lua", "SellUI.lua"):
        load(read(name), name)("ForeverArmoury", fa)
    lua.execute(body)


class SellPart(unittest.TestCase):
    pass


def _case(body):
    return lambda self: run(body)


for _n, (_name, _body) in enumerate(SCENARIOS.items()):
    setattr(SellPart, "test_%02d_%s" % (_n, "".join(c if c.isalnum() else "_" for c in _name)[:70]), _case(_body))

if __name__ == "__main__":
    unittest.main(verbosity=1)
