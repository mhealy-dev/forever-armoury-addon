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
eq(Sell.Price(RULE({ cut = "pct", cutPct = 1 }), { low = 150, vendor = 5 }).price, 148, "a share that is no whole copper: the copper under it")
-- matching the lowest: the same price, and the floor and the vendor's price hold as for any other
p = Sell.Price(RULE({ cut = "match" }), { low = 1000, vendor = 5 })
eq(p.price, 1000, "the lowest price itself"); eq(p.why, "Matches lowest", "its words")
eq(Sell.Price(RULE({ cut = "match", floor = "fixed", floorFixed = 2000 }), { low = 1000, vendor = 5 }).hold, "Held: lowest under your floor", "never under the floor")
eq(Sell.Price(RULE({ cut = "match", floor = "none" }), { low = 5, vendor = 5 }).hold, "Held: vendor pays as much", "nor at what a vendor pays")
eq(Sell.Price(RULE({ cut = "match" }), { low = 1000, mine = 900, vendor = 5 }).price, 900, "the player's own cheaper auction is still matched first")
check(Sell.Set(nil, "cut", "match"), "the rule takes it"); eq((Sell.Get(nil, "cut")), "match", "and keeps it"); check(Sell.Set(nil, "cut", "one"), "and back")
eq(Sell.Price(RULE({ cut = "amount", cutAmount = 5000, floor = "none" }), { low = 1000 }).price, nil, "a cut larger than the lowest: no price")
eq(Sell.Price(RULE({ cut = "amount", cutAmount = 1000, floor = "none" }), { low = 1000 }).price, nil, "a cut as large as the lowest: nothing goes up for no copper at all")
''',

"the price rule: the floor holds, or posts at the floor or the usual price": START + r'''
-- vendor 100, floor vendor + 10% = 110
local p = Sell.Price(RULE(), { low = 105, vendor = 100 })
eq(p.hold, "Held: lowest under your floor", "held"); eq(p.floor, 110, "the floor")
eq(Sell.Price(RULE({ under = "floor" }), { low = 105, vendor = 100 }).price, 110, "at the floor")
eq(Sell.Price(RULE({ under = "usual" }), { low = 105, vendor = 100, usual = 400 }).price, 400, "at the usual price")
eq(Sell.Price(RULE({ under = "usual" }), { low = 105, vendor = 100 }).hold, "Held: lowest under your floor", "no usual price: held")
eq(Sell.Price(RULE({ under = "usual", floor = "fixed", floorFixed = 500 }), { low = 105, vendor = 100, usual = 400 }).hold, "Held: lowest under your floor", "a usual price that is under the floor too: held, never posted under the floor")
eq(Sell.Price(RULE({ floor = "fixed", floorFixed = 999 }), { low = 1000, vendor = 5 }).price, 999, "a price that is the floor itself is not under it")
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
p = Sell.Price(RULE(), { low = 900, mine = 900, vendor = 5 })
eq(p.price, 900, "somebody else at the price of its own auction: its own is matched, not undercut"); eq(p.why, "Matches yours", "why")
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
-- an auction put up under everybody else's price is marked: whoever is at its price later came after it
advance(1)
check(Sell.Lead(9001) and Sell.Lead(9002), "both went up under the lowest: marked")
give(0, 3, 765, 5); market[765] = { { price = 300, qty = 9 } }
Sell.Set(nil, "cut", "match"); fire("BAG_UPDATE_DELAYED"); Sell.Check(true); advance(8)
check(Sell.Post(), "a third"); eq(ah.posts[3].id, 765, "the herb"); eq(ah.posts[3].price, 300, "at the lowest price itself"); advance(1)
check(not Sell.Lead(9003), "put up at somebody's price: not marked, they were there first")
Sell.Init(); check(Sell.Lead(9001), "the mark is kept when the settings are read again")
ForeverArmouryDB.sell.lead[9001] = time() - 4 * 86400; Sell.Init()
check(not Sell.Lead(9001), "and dropped once it is days old"); check(Sell.Lead(9002), "the other is not")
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
check(Sell.AddSkip("count", "under", 5), "under 5")
eq(#(Sell.Plan()), 2, "the five peacebloom are not under 5: they stay")
Sell.RemoveSkip(1)
check(Sell.AddSkip("count", "over", 10), "a rule that leaves out what is over")
eq(#(Sell.Plan()), 4, "more than 10 left out: the copper alone"); eq(rowOf((Sell.Plan()), "Copper Ore"), nil, "the copper")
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

"check prices: a search at a time, each item priced by what comes back": r'''
give(0, 1, 2770, 20); give(0, 2, 2447, 5); give(0, 3, 4306, 10); give(0, 4, 1210, 2)
market[2770] = { { price = 140, qty = 200 }, { price = 150, qty = 80 } }
market[2447] = { { price = 11, qty = 40 } }
market[1210] = { { price = 900, qty = 3, own = "acct" }, { price = 950, qty = 10 } }
''' + START + r'''
openHouse()
eq(#ah.sent, 0, "nothing is asked till the tab is opened or Check prices is clicked")
eq(Sell.Check(true), 4, "four to ask")
advance(0.2); eq(#ah.sent, 1, "the first at once"); advance(0.1); eq(#ah.sent, 1, "the next waits for its answer"); advance(0.2); eq(#ah.sent, 2, "and goes when it is in")
advance(4)
eq(#ah.sent, 5, "all four asked, the silk twice: nothing came back for it"); eq((Sell.Checking()), 0, "none waiting")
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
eq(#ah.sent, 1, "only the list's prices are asked"); eq(ah.sent[1].id, 765, "the herb's")
local plan, out, other = Sell.Plan()
eq(#plan, 1, "only the list's item"); eq(plan[1].e.name, "Silverleaf", "the herb"); eq(other, 2, "two in other lists or none")
local page = ForeverArmourySellTabPage
FA.RefreshSell()
eq(page.pick.shown, true, "the choice of list in the Item heading"); eq(page.pick.label.text, "Herbs", "it says which list is shown")
page.pick.scripts.OnClick()
eq(page.menu.words[1].label.text, "All items", "everything first"); eq(page.menu.words[2].label.text, "Herbs", "then the list"); eq(page.menu.words[3].label.text, "No list", "then No list")
click("ForeverArmourySellPost"); advance(0.5)
eq(#ah.posts, 1, "a click posts the herb"); eq(ah.posts[1].id, 765, "the herb")
click("ForeverArmourySellPost"); advance(0.5)
eq(#ah.posts, 1, "and nothing of another list after it"); eq((FA.SellBar("sell")).act, "Nothing to post", "the button says so")
local rows = FA.SellRows("sell")
eq(#rows, 1, "the herb keeps its row"); eq(rows[1].cells[5][1], "Posted", "which says it is up")
page.menu.words[3].scripts.OnClick(); advance(4)
eq(Sell.Only(), "", "No list clicked"); eq(#(Sell.Plan()), 2, "the copper and the silk"); eq(#ah.sent, 1, "no price is asked for by narrowing the page"); Sell.Check(true)
advance(20)
eq(#Sell.Undercut(), 1, "Undercut is narrowed too: the copper's auction, not the herb's"); eq(Sell.Undercut()[1].rec.id, 2770, "the copper")
Sell.SetOnly(nil); eq(#Sell.Undercut(), 2, "All: both")
Sell.SetOnly("Herbs"); Sell.RemoveList(1)
eq(Sell.Only(), nil, "a list that has gone narrows nothing"); eq(#(Sell.Plan()), 3, "everything is shown, the herb that went up too")
''',

"a Sell code: rules and lists written, read back and taken in": START + r'''
Sell.Set(nil, "cut", "pct"); Sell.Set(nil, "cutPct", 2.5); Sell.Set(nil, "own", false); Sell.Set(nil, "floor", "fixed"); Sell.Set(nil, "floorFixed", 12345); Sell.Set(nil, "ask", 30)
Sell.AddList("Herbs & Ore; cheap"); Sell.SetList(765, 1); Sell.SetList(2447, 1); Sell.Set(1, "hours", 1); Sell.Set(1, "keep", 20)
Sell.AddList("Gems"); Sell.SetList(1210, 2)
Sell.AddSkip("worth", "under", "50s"); Sell.SetNever(2770, "account")
local code = Sell.Export()
check(code:find("^FAS1;R:"), "a Sell code: " .. code); check(not code:find("%s"), "one line, with no space in it: " .. code)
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
eq(rows[2].parts[1].label, "Everything", "everything"); eq(rows[2].parts[2].label, "Ore", "or one list")
rows[2].parts[2].click()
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
for _, r in ipairs(rows) do if r.parts and r.parts[1].label == "Keep your main price rule" then words = r.parts end end
check(words and #words == 2, "two ways to take it")
words[1].click()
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
eq(FA.SellTabShown(), true, "the page is up"); eq(#ah.sent, 2, "both prices asked")
local bar = FA.SellBar("sell")
eq(bar.act, "Post 32 Copper Ore at 1s 39c each", "the button says what it posts"); eq(bar.on, true, "and is live")
eq(bar.n, 2, "two to post"); eq(bar.short, "Post", "in a word"); check(bar.sum:find("^Asking "), "the bar's sum: " .. bar.sum)
click("ForeverArmourySellPost")
eq(#ah.posts, 1, "one click, one post")
eq(ah.posts[1].kind, "commodity", "by the piece"); eq(ah.posts[1].qty, 32, "all 32"); eq(ah.posts[1].price, 139, "at its price"); eq(ah.posts[1].hours, 3, "24 hours, the third of 2, 8 and 24")
local durations = FA.SellRuleLines()[9]
eq(durations.label, "Duration", "the rule's durations"); eq(durations.parts[1].label, "2 hours", "the first"); eq(durations.parts[3].on, true, "24 hours is on")
click("ForeverArmourySellPost")
eq(#ah.posts, 1, "a second click at once does nothing: the game hasn't answered")
advance(0.5)
ah.askAgain = true
click("ForeverArmourySellPost")
eq(#ah.posts, 1, "the game asks again about the sword: not up yet")
advance(0.3); click("ForeverArmourySellPost")
eq(#ah.posts, 2, "confirmed: then the next"); eq(ah.posts[2].kind, "item", "one by one"); eq(ah.posts[2].price, 49999, "the sword's price"); eq(ah.posts[2].qty, 1, "one"); eq(ah.posts[2].hours, 3, "for 24 hours too")
advance(0.5)
local plan = Sell.Plan()
eq(#plan, 2, "both keep their rows"); eq(plan[1].state, "sent", "up"); eq(plan[2].state, "sent", "up"); eq((FA.SellBar("sell")).act, "Nothing to post", "the button says so"); eq((FA.SellBar("sell")).on, false, "and is dead")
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
Sell.Set(nil, "ask", 5); eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "asked only under 5% of the usual: 99c is not, so no question")
Sell.Set(nil, "ask", 50); eq(rowOf((Sell.Plan()), "Copper Ore").state, "ask", "under 50% again: asked")
click("ForeverArmourySellPost"); eq(#ah.posts, 0, "the first click only says yes")
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "then it is to post")
-- the yes was to that price: a lower one found since is asked about anew
market[2770] = { { price = 90, qty = 200 } }; Sell.Check(true); advance(3)
eq(rowOf((Sell.Plan()), "Copper Ore").price, 89, "a lower price now"); eq(rowOf((Sell.Plan()), "Copper Ore").state, "ask", "which nobody said yes to: asked again")
click("ForeverArmourySellPost"); eq(#ah.posts, 0, "yes again"); eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "to post")
ah.askAgain = true
click("ForeverArmourySellPost"); eq(#ah.posts, 0, "the same flick of the wheel or double click is no second yes"); eq((FA.SellBar("sell")).on, false, "the button rests a moment")
advance(0.6); click("ForeverArmourySellPost"); eq(#ah.posts, 0, "the game asks again")
check((FA.SellBar("sell")).act:find("The game asks again. Confirm", 1, true), "the button says so")
advance(0.3); click("ForeverArmourySellPost"); eq(#ah.posts, 1, "the next click confirms"); eq(ah.posts[1].price, 89, "at the price")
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
Sell.SetOnly("Swords"); FA.RefreshSell()
click("ForeverArmourySellPost"); advance(1)
eq(#ah.posts, 1, "one posted"); eq(ah.posts[1].qty, 1, "one sword"); eq(ah.posts[1].hours, 3, "for 24 hours")
sword = rowOf((Sell.Plan()), "Furious Falchion")
eq(sword.state, "full", "the two left are not offered: one is up"); eq(sword.up, 1, "one up")
eq((FA.SellBar("sell")).act, "Nothing to post", "the button has nothing"); eq((FA.SellBar("sell")).on, false, "and is dead")
for _ = 1, 5 do click("ForeverArmourySellPost"); advance(1) end
eq(#ah.posts, 1, "however many clicks, no more go up")
local said
for _, r in ipairs(FA.SellRows("sell")) do if r.item and r.item.name == "Furious Falchion" then said = r.cells end end
eq(said[5][1], "Posted", "the row says it went up"); eq(said[1][1], "Furious Falchion", "with how many: one")
check(type(said[2].money) == "number" and type(said[3].money) == "number", "the lowest and your price as coins")
eq(said[5][2], FA.SellLook.GOOD, "in green: nothing to do for it")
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
Sell.Set(nil, "keep", 15); FA.RefreshSell()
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
click("ForeverArmourySellCancel")
eq(#ah.cancels, 1, "a click, a cancel"); eq(ah.cancels[1], 1, "the copper")
advance(1)
eq((FA.SellBar("undercut")).act, "Nothing to cancel", "none left to cancel")
click("ForeverArmourySellCancel"); eq(#ah.cancels, 1, "and a click does nothing")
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
give(0, 1, 1210, 2); market[1210] = { { price = 900, qty = 3 } }                        -- and a gem in the bags, to post
''' + START + r'''
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); advance(20)
FA.ShowSellTab(true); Sell.Check(false); advance(3)
local page, undo, post = ForeverArmourySellTabPage, ForeverArmourySellCancel, ForeverArmourySellPost
eq(#Sell.Undercut(), 3, "three undercut"); eq(rowOf((Sell.Plan()), "Shadowgem").state, "post", "and a gem to post")
ctrl = true; page.scripts.OnMouseWheel(page, 1); ctrl = false
eq(#ah.cancels, 0, "Ctrl + wheel cancels nothing till it is chosen as the Cancel key")
eq(Sell.CancelKey(), nil, "no key till one is chosen"); eq(Sell.CancelKeyName(), "none", "none")
local function keyLine(i) return FA.SellRows("settings")[i].parts[1] end
eq(FA.SellRows("settings")[2].left, "Cancel key", "its line on the Keys page"); eq(keyLine(2).label, "none", "none")
local names = {}
for _, b in ipairs(page.views) do names[#names + 1] = b.name end
eq(table.concat(names, ", "), "Sell & Cancel, Price rule, Lists, Filters, Share, Keys", "every page has its tab")
eq((FA.SellBar("undercut")).n, 3, "how many are undercut")
FA.RefreshSell(); eq(page.views[1].said, "Sell & Cancel (" .. ((FA.SellBar("sell")).n or 0) + 3 .. ")", "on the tab, with what there is to post"); eq(page.ban.cancel.count.text, "3 undercut", "and on the banner over the auctions")
Sell.SetCancelKey("CWHEEL"); Sell.SetKey("SWHEEL"); FA.RefreshSell()
eq(Sell.CancelKeyName(), "Ctrl + mouse wheel", "its name")
eq(bindings["CTRL-MOUSEWHEELUP"], "ForeverArmourySellCancel:KEY", "Ctrl + wheel up cancels"); eq(bindings["CTRL-MOUSEWHEELDOWN"], "ForeverArmourySellCancel:KEY", "and down")
eq(bindings["SHIFT-MOUSEWHEELUP"], "ForeverArmourySellPost:KEY", "beside the Post key")
undo.scripts.OnClick(undo, "KEY", true); undo.scripts.OnClick(undo, "KEY", false)
eq(#ah.cancels, 1, "a notch off the page, on the Sell page: one cancel")
eq(FA.db.sell.view, "sell", "both lists are on the one page")
ForeverArmouryDB.sell.view = "sell"; FA.RefreshSell()
undo.scripts.OnClick(undo, "KEY", true); undo.scripts.OnClick(undo, "KEY", false)
eq(#ah.cancels, 1, "the next waits for the game's answer")
advance(3)
ctrl = true; page.scripts.OnMouseWheel(page, 1); ctrl = false
eq(#ah.cancels, 2, "a notch over the page, with Ctrl: the next one"); eq(#ah.posts, 0, "and the Cancel key posts nothing")
advance(3)
page.scripts.OnMouseWheel(page, 1)
eq(#ah.cancels, 2, "the wheel alone cancels nothing")
undo.scripts.OnClick(undo, "RightButton", false); undo.scripts.OnClick(undo, "MiddleButton", false)
eq(#ah.cancels, 2, "nor does a right or a middle click of Cancel")
ForeverArmouryDB.sell.view = "rule"; FA.RefreshSell()
eq(next(bindings), nil, "on another page the keys are the game's again")
undo.scripts.OnClick(undo, "KEY", false); eq(#ah.cancels, 2, "and the button does nothing there, with an auction still to cancel")
ForeverArmouryDB.sell.view = "undercut"; FA.RefreshSell()
post.scripts.OnClick(post, "KEY", false); advance(1)
eq(#ah.posts, 1, "the Post key posts, with the saved page the auctions'"); eq(#ah.cancels, 2, "and cancels nothing")
undo.scripts.OnClick(undo, "KEY", false)
eq(#ah.cancels, 3, "on the Undercut page too, by a click that only comes up")
advance(3)
undo.scripts.OnClick(undo, "KEY", true); eq(#ah.cancels, 3, "with none left, nothing")
ForeverArmouryDB.sell.view = "rule"; FA.RefreshSell()
-- a key of the player's own; one key does one thing
ForeverArmouryDB.sell.view = "sell"; FA.RefreshSell()
Sell.SetKey("F"); FA.RefreshSell()
keyLine(2).open(page)
page.menu.words[3].scripts.OnClick()
check(keyLine(2).label:find("Press one", 1, true), "it waits for a key"); eq(keyLine(1).label, "F", "the Post key as it was")
page.catch.scripts.OnKeyDown(page.catch, "F")
eq(Sell.CancelKey(), "F", "F cancels now"); eq(Sell.Key(), nil, "and no longer posts")
eq(bindings.F, "ForeverArmourySellCancel:KEY", "bound"); eq(bindings["CTRL-MOUSEWHEELUP"], nil, "the wheel given back")
-- and the other way about: the Cancel key chosen as the Post key
keyLine(1).open(page)
page.menu.words[4].scripts.OnClick()
check(keyLine(1).label:find("Press one", 1, true), "the Post key waits for a key")
page.catch.scripts.OnKeyDown(page.catch, "F")
eq(Sell.Key(), "F", "F posts now"); eq(Sell.CancelKey(), nil, "and no longer cancels"); eq(bindings.F, "ForeverArmourySellPost:KEY", "bound to Post")
closeHouse(); eq(next(bindings), nil, "the house shut: given back")
''',

"Check prices checks the bags, then every auction's price, and the auctions say Yes or No of each": r'''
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
local function row(id) for _, r in ipairs(FA.SellRows("undercut")) do if r.auction == id then return r end end end
eq(row(1).cells[4][1], "No", "the copper: not undercut"); eq(row(2).cells[4][1], "No", "nor the silk")
-- somebody undercuts the copper; the Ledger's own check is minutes away
market[2770] = { { price = 180, qty = 50 }, { price = 200, qty = 20, own = "me" } }
advance(5); eq(#Sell.Undercut(), 0, "not known yet")
local scan = (FA.SellBar("sell")).ask
eq(scan[1], "Check prices", "one button for the bags and the auctions")
local sentBefore, queried = #ah.sent, ah.queried
scan[3]()
eq(ah.queried, queried + 1, "the auctions are read afresh")
check((FA.SellBar("sell")).ask[1]:find("^Checking: %d+ left$"), "it says how far it has to go: the bags first")
advance(8)
eq(#ah.sent, sentBefore + 4, "the bags asked about, then both auctions' items")
eq((FA.SellBar("sell")).ask[1], "Check prices", "done")
local list = Sell.Undercut()
eq(#list, 1, "the copper is undercut now"); eq(list[1].rec.id, 2770, "the copper")
local cells = row(1).cells
eq(cells[1][1], "Copper Ore x20", "its name and how many are up"); eq(cells[2][1], "1s 80c", "the lowest"); eq(cells[3][1], "2s", "its price")
eq(cells[4][1], "Yes", "undercut"); eq(cells[4][2], FA.SellLook.BAD, "in red"); eq(row(2).cells[4][1], "No", "the silk is not")
-- with the Ledger's own checks off, the button still scans
FA.Ledger.SetChecks(false)
market[4306] = { { price = 300, qty = 10 }, { price = 400, qty = 10, own = "me" } }
FA.Ledger.CheckNow(); advance(4)
eq(#Sell.Undercut(), 2, "asked for, it runs once"); eq(FA.Ledger.CheckLeft(), 0, "and stops")
local was = #ah.sent; advance(700); eq(#ah.sent, was, "nothing more is asked with the checks off")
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
Sell.Check(true); advance(0.5)
eq(Sell.Scanning(), "prices", "a check of prices under way")
local bar = FA.SellBar("sell")
eq(bar.act, "Checking prices...", "the button says so"); eq(bar.on, false, "and is dead"); eq(bar.skip, nil, "no Skip either")
check(not Sell.Post(), "a click posts nothing"); eq(#ah.posts, 0, "nothing asked of the game")
advance(8)
eq(Sell.Scanning(), nil, "over"); check((FA.SellBar("sell")).on, "the button lives again")
-- the undercut scan: the same for Cancel
FA.Ledger.CheckNow(); advance(0.7)
eq(Sell.Scanning(), "undercuts", "an undercut scan under way")
bar = FA.SellBar("undercut")
eq(bar.act, "Checking auctions...", "the Cancel button says so"); eq(bar.on, false, "and is dead")
check(not Sell.Cancel(), "a click cancels nothing"); eq(#ah.cancels, 0, "nothing asked of the game")
check((FA.SellBar("sell")).on, "Post is not held: the bags' prices are in")
advance(8)
eq(Sell.Scanning(), nil, "over"); eq(#Sell.Undercut(), 2, "two undercut")
check((FA.SellBar("undercut")).on, "Cancel lives again")
-- the Sell page has Post alone, whatever is undercut
bar = FA.SellBar("sell")
eq(bar.also, nil, "no Cancel button on the Sell page"); eq((FA.SellBar("undercut")).n, 2, "what is undercut is the number on the other tab")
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
page.views[6].scripts.OnClick()
local function postKey() return FA.SellRows("settings")[1].parts[1] end
postKey().open(page)
page.menu.words[4].scripts.OnClick()
check(postKey().label:find("Press one", 1, true), "waiting for a key")
page.views[1].scripts.OnClick()
check(not postKey().label:find("Press one", 1, true), "Back to Sell: no key is waited for any more")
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
for _, l in ipairs(FA.SellRuleLines()) do if l.label == "And no price history" then line = l end end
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
eq(said[5][1], "Skipped", "its row says so")
click("ForeverArmourySellPost"); advance(8)
eq(#ah.posts, 1, "one post"); eq(ah.posts[1].id, 4306, "the silk's, not the ore that was skipped"); eq(ah.posts[1].price, 300, "at its price")
closeHouse(); openHouse(); advance(1); Sell.Check(true); advance(5)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "the house shut and opened: a fresh visit, nothing skipped")
Sell.SkipNext()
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
local stop = (FA.SellBar("sell")).stop
eq(stop[1], "Stop skipping 2", "a button to stop skipping")
stop[3]()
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
market[15215] = { { price = 30000, qty = 1, suffix = 200 }, { price = 42000, qty = 1, suffix = 311 }, { price = 20000, qty = 1, suffix = 311, own = "me" } }
""" + START + r"""
FA.Ledger.SetChecks(false)
openHouse(); FA.ShowSellTab(true); advance(1)
eq(Sell.Usual(15215), nil, "no price history for the item yet")
Sell.Check(true); advance(5)
local row = Sell.Plan()[1]
eq(row.low, nil, "nobody is selling this version")
eq(Sell.Usual(15215), 30000, "the lowest of its other versions is the base item's price for the day: somebody else's, not the player's own cheaper one")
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

"each row says how its item stands, and the Undercut page lists every auction with when it was checked": r"""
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
eq(sellRow("Copper Ore").cells[5][1], "Not checked", "not checked yet")
-- the Undercut page before a scan: every auction, none checked
ForeverArmouryDB.sell.view = "undercut"; FA.RefreshSell()
local heads = {}
for _, h in ipairs(ForeverArmourySellTabPage.right.heads) do if h.shown then heads[#heads + 1] = h.text end end
eq(table.concat(heads, ", "), "Item, Lowest, Your price, Undercut, Ahead", "the columns of the auctions, at the right")
ForeverArmouryDB.sell.view = "sell"
local a = FA.SellRows("undercut")[1]
eq(#a.cells, 5, "five cells"); eq(a.cells[5][1], "-", "nor how many are ahead"); eq(a.cells[4][1], "-", "never checked, so neither Yes nor No"); check(a.full[2]:find("Not checked", 1, true) and a.tip, "and says so under the pointer")
-- Scan undercuts
FA.Ledger.CheckNow(); advance(6)
local under, fine
for _, r in ipairs(Sell.Undercut()) do under = r.rec.name end
for _, r in ipairs(Sell.Fine()) do fine = r.rec.name end
check(under ~= nil and fine ~= nil, "one undercut, one fine")
local u, f = underRow(under), underRow(fine)
eq(u.cells[4][1], "Yes", "undercut")
eq(f.cells[4][1], "No", "nobody under it"); eq(f.cells[4][2], FA.SellLook.GOOD, "in green")
advance(1000)
check(underRow(fine).full[2]:find("Stale price", 1, true), "a price grown old says so under the pointer")
Sell.Check(true); advance(6)
eq(sellRow("Copper Ore").cells[5][1], "1c under lowest", "checked and ready")
check(sellRow("Silk Cloth").cells[5][1]:find("Held", 1, true) and sellRow("Silk Cloth").dim, "held, and dim")
Sell.SkipNext()
eq(sellRow("Copper Ore").cells[5][1], "Skipped", "skipped")
click("ForeverArmourySellPost")
local sent
for _, r in ipairs(FA.SellRows("sell")) do if r.state == "sent" then sent = r end end
check(sent ~= nil and sent.cells[5][1] == "Posting...", "just asked for: the game has yet to answer")
advance(1); eq(sellRow(sent.item.name).cells[5][1], "Posted", "up")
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
for _, r in ipairs(FA.SellRows("undercut")) do if r.cells[4][1] == "Yes" then n = n + 1 end end
eq(n, 2, "both say Yes")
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
-- the Ahead column of the auctions says it
local function ahead(id) for _, r in ipairs(FA.SellRows("undercut")) do if r.auction == id then return r.cells[5][1] end end end
eq(ahead(1), "7", "Ahead: seven before the mageroyal sells"); eq(ahead(2), "0", "none before the peacebloom"); eq(ahead(3), "0", "nor the ore: an alt's are not counted")
local page = ForeverArmourySellTabPage
page.right.heads[5].scripts.OnClick()
eq(FA.SellRows("undercut")[1].auction, 1, "its heading clicked: the most ahead first")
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

"a press of Post while a search of the auctions' check is out says so, and the next one posts": r"""
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 50 } }
owned = {}
for i, id in ipairs({ 2447, 765, 4306 }) do
  market[id] = { { price = 300, qty = 5, own = "me", auction = i } }
  owned[i] = { auctionID = i, itemKey = { itemID = id, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 300, timeLeftSeconds = 40000 }
end
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
Sell.Check(true); advance(4)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "the bags are priced")
FA.Ledger.CheckNow()
for _ = 1, 30 do if FA.Ledger.Out() then break end; advance(0.1) end
check(FA.Ledger.Out(), "a search of the auctions' check is out"); eq(Sell.Scanning(), "undercuts", "the auctions being checked"); check((FA.SellBar("sell")).on, "and Post is lit")
click("ForeverArmourySellPost")
eq(#ah.posts, 0, "the game would take no post: none is made"); check(allSaid():find("Nothing posted: your auctions are being checked. Press again.", 1, true), "and it says so: " .. allSaid())
local said = #chatLines()
click("ForeverArmourySellPost"); eq(#chatLines(), said, "not said twice in a row")
local sentMid = #ah.sent
advance(0.5)
check(not FA.Ledger.Out(), "the answer is in, and the check stands back"); eq(#ah.sent, sentMid, "nothing more sent"); eq(Sell.Scanning(), "undercuts", "with auctions still to check")
click("ForeverArmourySellPost")
eq(#ah.posts, 1, "the next press posts, in the middle of the check"); eq(ah.posts[1].id, 2770, "the copper")
advance(12); eq(Sell.Scanning(), nil, "and the check goes on to its end"); check(#ah.sent > sentMid, "the other auctions asked about")
""",

"the auctions' check held back sends neither its request for many items nor a search for one": r"""
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 50 } }
owned = {}
for i, id in ipairs({ 2447, 765, 4306 }) do
  market[id] = { { price = 300, qty = 5, own = "me", auction = i } }
  owned[i] = { auctionID = i, itemKey = { itemID = id, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 300, timeLeftSeconds = 40000 }
end
""" + START + r"""
batch()
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
Sell.Check(true); advance(4)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "the bags are priced")
local batches, sentMid = #ah.batches, #ah.sent
FA.Ledger.CheckNow()
local page = ForeverArmourySellTabPage
page.bar.act.IsMouseOver = function() return true end   -- the pointer rests on Post: held for as long
page.bar.act.scripts.OnEnter(page.bar.act)
advance(1.5)
eq(#ah.batches, batches, "the request for all of them is held back"); eq(#ah.sent, sentMid, "and no search for one goes"); check(not FA.Ledger.Out(), "nothing is out")
advance(4)
eq(#ah.batches, batches, "still held"); eq(Sell.Scanning(), "undercuts", "the check waits")
click("ForeverArmourySellPost"); eq(#ah.posts, 1, "the first click posts")
page.bar.act.IsMouseOver = function() return false end
advance(12)
eq(#ah.batches, batches + 1, "the pointer gone, the request goes"); eq(Sell.Scanning(), nil, "and the check ends")
""",

"the cancel rule: an undercut auction is offered for cancelling only as the rule says, a list by its own": r"""
owned = {}
for i, o in ipairs({ { 2447, 200, 20 }, { 765, 300, 5 }, { 2770, 140, 5 }, { 4306, 400, 10 }, { 1210, 500, 5 } }) do
  owned[i] = { auctionID = i, itemKey = { itemID = o[1], itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = o[3], buyoutAmount = o[2], timeLeftSeconds = 40000 }
end
market[2447] = { { price = 190, qty = 3 }, { price = 200, qty = 20, own = "me", auction = 1 } }      -- 5% under, three ahead
market[765] = { { price = 299, qty = 50 }, { price = 300, qty = 5, own = "me", auction = 2 } }       -- a copper under, fifty ahead
market[2770] = { { price = 140, qty = 5, own = "me", auction = 3 }, { price = 200, qty = 50 } }      -- the cheapest by far
market[4306] = { { price = 300, qty = 10 }, { price = 400, qty = 10, own = "me", auction = 4 } }     -- a silver under
market[1210] = { { price = 500, qty = 5 }, { price = 500, qty = 5, own = "me", auction = 5 } }       -- matched
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
Sell.SetLead(5)   -- the gem went up under everybody: whoever is at its price came later
FA.Ledger.CheckNow(); advance(10)
local function of(id) for _, r in ipairs(Sell.Undercut()) do if r.rec.id == id then return r end end end
local function set(f, v) check(Sell.Set(nil, f, v), "set " .. f) end
local function down() local n = 0; for _, r in ipairs(Sell.Undercut()) do if r.cancel then n = n + 1 end end return n end
-- as it comes: every undercut one is offered, and the cheapest is left be
eq(down(), 4, "the rule as it comes cancels whatever is undercut"); eq(of(2770), nil, "and not the cheapest one")
Sell.SetNever(2447, "account")
eq(of(2447).cancel, false, "an item never sold has its auction left up: it would not go up again"); eq(of(2447).why, "Left up: Never sell", "said so")
Sell.SetNever(2447, nil); eq(of(2447).cancel, true, "offered again, it comes down")
eq(of(2447).rec.ahead, 3, "three ahead of the peacebloom"); eq(of(765).rec.ahead, 50, "fifty ahead of the silverleaf")
-- only with more than so many ahead
set("cAhead", "more"); set("cAheadN", 10)
eq(of(2447).cancel, false, "three ahead: left up"); eq(of(2447).why, "Left up: only 3 ahead", "and it says why"); eq(of(2447).kept, true, "by the rule")
eq(of(765).cancel, true, "fifty ahead: to come down")
set("cAheadN", 3); eq(of(2447).cancel, false, "three is not more than three"); set("cAheadN", 2); eq(of(2447).cancel, true, "and is more than two"); set("cAheadN", 10)
local said
for _, r in ipairs(FA.SellRows("undercut")) do if r.auction == 1 then said = r.cells[4][1] end end
eq(said, "Left up", "the list says Left up of it")
set("cAhead", "any")
-- only when undercut by more than a share, or an amount
set("cGap", "pct"); set("cGapPct", 2)
eq(of(765).cancel, false, "a copper under 3s: under 2%"); eq(of(765).why, "Left up: undercut by 2% or less", "said so"); eq(of(2447).cancel, true, "5% under: to come down")
eq(of(1210).cancel, true, "a later seller at its price still counts")
set("cGap", "amount"); set("cGapAmount", 50)
eq(of(2447).cancel, false, "10c under: left"); eq(of(765).cancel, false, "1c under: left"); eq(of(4306).cancel, true, "a silver under: to come down")
set("cGapAmount", 10); eq(of(2447).cancel, false, "10c is not more than 10c"); set("cGapAmount", 9); eq(of(2447).cancel, true, "and is more than 9c")
set("cGap", "any")
-- a seller at the same price left alone
set("cSame", false)
eq(of(1210).cancel, false, "the gem's match is left alone"); eq(of(1210).why, "Left up: same price", "said so")
set("cSame", true); eq(of(1210).cancel, true, "and counts again")
-- never when: the price is small, the time is short, the deposit is dear
set("cLeast", 250)
eq(of(2447).cancel, false, "priced under 2s 50c: left"); check(of(2447).why:find("^Left up: priced under"), of(2447).why); eq(of(765).cancel, true, "3s: not")
set("cLeast", 0)
of(765).rec.ends = time() + 600
set("cLeft", "short"); eq(of(765).cancel, false, "ten minutes left: left up"); eq(of(765).why, "Left up: under 30 minutes left", "said so"); eq(of(2447).cancel, true, "hours left: not")
of(765).rec.ends = time() + 3600
eq(of(765).cancel, true, "an hour left is over 30 minutes"); set("cLeft", "medium"); eq(of(765).cancel, false, "and under 2 hours")
set("cLeft", "any")
of(4306).rec.dep = 400   -- a tenth of its 40s
set("cDep", "cap"); set("cDepPct", 5); eq(of(4306).cancel, false, "a deposit of 10% of its price: left up"); eq(of(4306).why, "Left up: deposit over 5% of its price", "said so")
set("cDepPct", 10); eq(of(4306).cancel, true, "not over 10%"); set("cDep", "any")
-- the last one up of an item
set("cOne", true); eq(down(), 0, "one of each up: none comes down"); eq(of(2447).why, "Left up: your last one up", "said so"); set("cOne", false)
-- the lowest under the floor
set("floor", "fixed"); set("floorFixed", 100000)
eq(of(2447).cancel, false, "under the floor: left up"); eq(of(2447).why, "Left up: lowest under floor", "as before")
set("cFloor", false); eq(of(2447).cancel, true, "or cancelled all the same"); eq(of(2447).price, nil, "with no price to go up at")
set("cFloor", true); set("floor", "none")
-- the cheapest one, to go up higher
set("cUp", true)
local ore = of(2770)
check(ore and ore.cancel and ore.raise, "the ore could get more: offered"); eq(ore.price, 199, "a copper under the next seller"); eq(ore.why, "Could go up to " .. Sell.Money(199), "said so")
for _, r in ipairs(Sell.Fine()) do check(r.rec.id ~= 2770, "and it is no longer among those left be") end
eq(Sell.NextCancel().rec.id, 2770, "it is the one Cancel would take"); check(Sell.SkipCancel(), "skipped")
ore = of(2770); check(ore.cancel == false and ore.skip == true and ore.why == "Skipped", "a skipped one is passed over, though it could get more")
Sell.DropSkips(); check(of(2770).cancel, "the skips dropped: offered again")
local rows = 0
for _, r in ipairs(Sell.Up()) do if r.rec.id == 2770 then rows = rows + 1; eq(r.under, false, "not undercut, all the same") end end
eq(rows, 1, "listed once")
set("cUpBy", 60); eq(of(2770), nil, "42% more is under a gain of 60%")
set("cUpBy", 5); set("cLeast", 150); eq(of(2770).cancel, false, "and the never-whens hold for it too"); set("cLeast", 0); set("cUp", false)
-- one about to run out comes down to go up afresh, undercut or not
local function fine(id) for _, r in ipairs(Sell.Fine()) do if r.rec.id == id then return r end end end
local oreRec = fine(2770).rec
oreRec.ends = time() + 600; of(765).rec.ends = time() + 600
eq(of(2770), nil, "as it comes, the cheapest one is left be however little time it has")
set("cEnd", "short")
local ore = of(2770)
check(ore and ore.cancel and ore.ending, "ten minutes left: the cheapest one is offered"); eq(ore.why, "Runs out in under 30 minutes", "said so"); eq(fine(2770), nil, "and is no longer among those left be")
eq(of(765).ending, true, "an undercut one too"); eq(of(765).why, "Runs out in under 30 minutes", "for its time")
eq(of(2447).ending, nil, "one with hours left is offered as undercut"); eq(of(2447).cancel, true, "as before")
rows = 0
for _, r in ipairs(Sell.Up()) do if r.rec.id == 2770 then rows = rows + 1; eq(r.under, false, "the ore is not undercut, all the same") end; if r.rec.id == 765 then eq(r.under, true, "the silverleaf is") end end
eq(rows, 1, "listed once")
set("cLeft", "short"); eq(of(765).cancel, true, "leaving the short ones up says nothing of one that comes down for its time"); set("cLeft", "any")
set("cLeast", 150); eq(of(2770).cancel, false, "the other never-whens hold for it"); eq(of(2770).kept, true, "left up"); set("cLeast", 0)
oreRec.ends = time() + 3600; eq(of(2770), nil, "an hour left is over 30 minutes")
set("cEnd", "medium"); eq(of(2770).why, "Runs out in under 2 hours", "and under 2 hours")
oreRec.ends = time() - 5; eq(of(2770), nil, "one whose time is up is not offered")
oreRec.ends = time() + 600
Sell.SetNever(2770, "account"); eq(of(2770), nil, "nor one never sold"); Sell.SetNever(2770, nil)
set("cEnd", "no"); eq(of(2770), nil, "and never unless the rule says so")
oreRec.ends = time() + 86400; of(765).rec.ends = time() + 86400
eq(Sell.Set(nil, "cEnd", "soon"), false, "no such choice")
-- a list by its own rule
local i = Sell.AddList("Herbs"); Sell.SetList(2447, i)
check(Sell.Set(i, "cGap", "amount"), "the list's own"); check(Sell.Set(i, "cGapAmount", 50), "amount")
eq(of(2447).cancel, false, "the list's rule leaves its peacebloom up"); eq(of(765).cancel, true, "the main rule still cancels the rest")
eq((Sell.Get(i, "cGap")), "amount", "the list's"); eq((Sell.Get(nil, "cGap")), "any", "the main rule's")
-- a code carries it
local got = Sell.Read(Sell.Export())
eq(got.lists[1].rule.cGap, "amount", "the list's cancel rule is in the code"); eq(got.lists[1].rule.cGapAmount, 50, "with its amount")
eq(got.rule.cGap, "any", "and the main rule's"); eq(got.rule.cSame, true, "its switches too")
Sell.ClearRule(i); eq(of(2447).cancel, true, "Same as the main rule: the list's own is gone")
-- another character of the account sells the silverleaf too
local recs = ForeverArmouryDB.ledger.auctions
recs[#recs + 1] = { a = 900, id = 765, name = "Silverleaf", ch = "Other-Realm", t = time(), qty = 5, price = 300 }
eq(of(765).cancel, false, "left up for the other character's sake"); eq(of(765).why, "Left up: your other character sells it", "said so"); eq(of(2447).cancel, true, "the rest as before")
set("cOwn", false); eq(of(765).cancel, true, "or cancelled all the same"); set("cOwn", true)
-- a long record is not read over and over: one drawing of the page works the list out once
for i = 1, 500 do recs[#recs + 1] = { a = 1000 + i, id = 765, name = "Silverleaf", ch = recs[1].ch, t = time() - 86400, qty = 5, price = 300, out = "sold", done = time() - 3600 } end
local reads, all = 0, FA.Ledger.Auctions
FA.Ledger.Auctions = function(...) reads = reads + 1; return all(...) end
FA.RefreshSell(true)
FA.Ledger.Auctions = all
check(reads > 0 and reads <= 6, "the record read a few times for a drawing, not once a row: " .. reads)
-- what can't be is not kept
eq(Sell.Set(nil, "cLeft", "soon"), false, "no such choice"); eq(Sell.Set(nil, "cSame", 1), false, "yes or no only")
check(Sell.Set(nil, "cGapPct", 500), "too much"); eq((Sell.Get(nil, "cGapPct")), 100, "is held to 100")
""",

"the first page: the bags over the auctions, each the page's width, and the figure in the portrait's place": r"""
give(0, 1, 2770, 20); give(0, 2, 2447, 10)
market[2770] = { { price = 140, qty = 50 } }; market[2447] = { { price = 200, qty = 50 } }
market[765] = { { price = 250, qty = 9 }, { price = 300, qty = 5, own = "me", auction = 7 } }
owned = { { auctionID = 7, itemKey = { itemID = 765, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 300, timeLeftSeconds = 40000 } }
""" + START + r"""
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(2)
local page = ForeverArmourySellTabPage
local B = page.buddy
check(B ~= nil, "the figure is on the page")
eq(B.frame.w, FA.Buddy.SIZE, "in a window the portrait's size"); eq(B.frame.points.CENTER[1], page.hole[1], "laid by its middle on the hole in the page's ground"); eq(B.frame.points.CENTER[2], page.hole[2], "as high as it")
for i = 1, 40 do B.frame_(0.016) end
local stage, busy = B.Doing()
eq(stage, "sit", "nothing checked, nothing to do: he sits"); eq(busy, false, "and is not at work")
-- a scan: the spyglass
Sell.Check(true); FA.RefreshSell(); eq((B.Doing()), "scan", "prices asked for: he looks"); advance(8); FA.Ledger.CheckNow(); advance(8); FA.RefreshSell()
B.frame_(0.016); eq((B.Doing()), "idle", "found: on his feet, with things to do")
-- both lists drawn, each under its banner
eq(page.ban.post.shown, true, "the Posting banner"); eq(page.ban.post.count.text, "2 ready", "with what there is to post")
eq(page.ban.cancel.shown, true, "the Cancelling banner"); eq(page.ban.cancel.count.text, "1 undercut", "with what is undercut")
eq(page.rows[1].cells[5].text, "1c under lowest", "the bags' rows say how they stand, after the lowest price and the deposit")
eq(page.right.rows[1].shown, true, "the auction's row at the right"); eq(page.right.rows[1].cells[4].text, "Yes", "undercut"); eq(page.right.rows[1].cells[5].text, "9", "by nine ahead of it")
eq(page.bar.act.shown, true, "Post under the bags"); eq(page.bar.act2.shown, true, "Cancel under the auctions"); check(page.bar.act2.label.text:find("^Cancel"), "by name: " .. tostring(page.bar.act2.label.text))
eq(page.bar.ask.label.text, "Check prices", "Check prices under the lists"); eq(rawget(page.bar, "ask2"), nil, "and no second one: it checks both lists")
-- one list over the other; a click on a band folds its list away, and another opens it
check(page.ban.cancel.points.TOPLEFT[2] < page.ban.post.points.TOPLEFT[2] - 100, "the auctions' band is under the bags' list")
check(page.view.points.TOPLEFT[2] > page.right.view.points.TOPLEFT[2], "and so is their list")
page.ban.post.scripts.OnMouseUp(page.ban.post)
eq(FA.db.sell.fold, "sell", "a click on Posting folds the bags away"); eq(page.view.shown, false, "their list gone"); eq(page.heads[1].shown, false, "and their headings"); eq(page.right.view.shown, true, "the auctions stay")
eq(page.ban.cancel.points.TOPLEFT[2], page.ban.post.points.TOPLEFT[2] - 28, "right under the bags' band"); eq(page.ban.post.shut, true, "the band knows it is shut")
page.ban.cancel.scripts.OnMouseUp(page.ban.cancel)
eq(FA.db.sell.fold, "undercut", "a click on Cancelling folds the auctions away instead"); eq(page.view.shown, true, "the bags are back"); eq(page.right.view.shown, false, "the auctions gone"); eq(page.right.heads[1].shown, false, "and their headings")
page.ban.cancel.scripts.OnMouseUp(page.ban.cancel)
eq(FA.db.sell.fold, nil, "and again: both open"); eq(page.right.view.shown, true, "both lists")
-- a post goes ahead while the auctions are still being checked: their check stands back for it
FA.Ledger.CheckNow()
eq(Sell.Scanning(), "undercuts", "the auctions being checked"); check((FA.SellBar("sell")).on, "Post is live all the same")
local sentMid = #ah.sent
page.bar.act.scripts.OnEnter(page.bar.act)   -- the pointer on Post: the check stands back
advance(2); eq(#ah.sent, sentMid, "nothing sent while it is held"); check(not FA.Ledger.Out(), "so no search is out for a post to wait on"); eq(Sell.Scanning(), "undercuts", "and the check is still to do")
advance(8); eq(Sell.Scanning(), nil, "left alone, it goes on to its end"); check(#ah.sent > sentMid, "the auction asked about")
-- a post: he takes it across; a cancel: he throws it back
click("ForeverArmourySellPost"); FA.RefreshSell()
stage, busy = B.Doing(); eq(stage, "post", "posting"); eq(busy, true, "at work")
for i = 1, 120 do B.frame_(0.016) end
eq(select(2, B.Doing()), false, "done in under two seconds"); eq(#ah.posts, 1, "and one went up")
advance(4); click("ForeverArmourySellCancel"); FA.RefreshSell()
eq((B.Doing()), "cancel", "cancelling"); for i = 1, 120 do B.frame_(0.016) end
eq(#ah.cancels, 1, "one came down")
-- every move he has, a second of each, at an uneven frame rate
for name in pairs(FA.Buddy.MOVES) do
  B.Act(name); B.frame_(0.016)
  for i = 1, 70 do B.frame_(i % 7 == 0 and 0.2 or 0.016) end
end
B.Hint("post"); B.frame_(0.016); B.Hint("cancel"); B.frame_(0.016); B.Hint(nil)
B.Rest(true); for i = 1, 400 do B.frame_(0.016) end
eq((B.Doing()), "sit", "all done: a dance, then he sits")
-- the other pages have one list; he stays in his window
ForeverArmouryDB.sell.view = "lists"; FA.RefreshSell()
eq(page.ban.post.shown, false, "no banner on Lists"); eq(page.right.view.shown, false, "nor the right half"); check(B.frame.shown ~= false, "the figure still there")
ForeverArmouryDB.sell.view = "undercut"; FA.RefreshSell(); eq(FA.db.sell.view, "sell", "a saved Undercut page opens the two lists")
-- its tab: with other addons' tabs filling the row it would hang off the window's right edge, so it starts a row of its own
local tab = ForeverArmourySellTab
AuctionHouseFrame.Tabs = { {} }; AuctionHouseFrame.GetRight = function() return 968 end
tab.GetRight = function() return 866 end; FA.PlaceSellTab()
check(tab.points.TOPLEFT[2] ~= 2, "inside the window: in the row")
tab.GetRight = function() return 1010 end; FA.PlaceSellTab()
eq(tab.points.TOPLEFT[1], 0, "past its edge: under the first tab"); eq(tab.points.TOPLEFT[2], 2, "a row down")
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
for _, r in ipairs(FA.SellRows("undercut")) do if r.auction and r.cells[4][1] == "No" then fine = r end end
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
Sell.SetOnly("Swords"); FA.RefreshSell(); click("ForeverArmourySellPost"); advance(1)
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
-- one sold since: the runs before it count no more
Sell.Set(nil, "tries", 1)
owned[#owned + 1] = up(6, 2770); owned[#owned + 1] = up(7, 2770); fire("OWNED_AUCTIONS_UPDATED"); advance(3)
fire("AUCTION_HOUSE_AUCTIONS_EXPIRED", 6); gone(6); fire("OWNED_AUCTIONS_UPDATED"); advance(3)
eq(Sell.Unsold(ore().e), 1, "one run out since they were forgotten"); eq(ore().state, "hold", "held at the rule's one")
-- no limit: never held
Sell.Set(nil, "tries", 0); eq(ore().state, "post", "no limit: posted however many ran out")
Sell.Set(nil, "tries", 1); eq(ore().state, "hold", "the limit back: held")
gone(7); fire("OWNED_AUCTIONS_UPDATED"); advance(3)
eq(Sell.Unsold(ore().e), 0, "the other sold: nothing has run out since"); eq(ore().state, "post", "and it is posted again")
local lines = FA.SellRuleLines()
local has
for _, r in ipairs(lines) do if r.label == "Stop posting after" then has = true end end
check(has, "the rule page has the line")
""",

"stop posting after: gear is counted a piece at a time, and a new piece starts at nothing": r"""
give(0, 1, 15215, 1, { guid = "A" }); give(0, 2, 15215, 1, { guid = "B" }); give(0, 3, 15215, 1, { guid = "C" })
market[15215] = { { price = 50000, qty = 1 } }
""" + START + r"""
FA.Ledger.SetChecks(false)
local function up(a) return { auctionID = a, itemKey = { itemID = 15215, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 1, buyoutAmount = 49999, timeLeftSeconds = 40000 } end
local function gone(a) for i, o in ipairs(owned) do if o.auctionID == a then table.remove(owned, i); break end end end
local function sword() return rowOf((Sell.Plan()), "Furious Falchion") end
openHouse(); FA.ShowSellTab(true)
Sell.Set(nil, "tries", 1)
Sell.Check(true); advance(6)
eq(sword().state, "post", "three new pieces: posted"); eq(sword().qty, 3, "all three")
check(Sell.Post(), "a post"); eq(ah.posts[1].qty, 3, "the three go up together"); advance(1)
owned = { up(1), up(2), up(3) }; fire("OWNED_AUCTIONS_UPDATED"); advance(2)
-- one runs out, one is taken down, one stays up: two pieces come back, and a new one is looted
fire("AUCTION_HOUSE_AUCTIONS_EXPIRED", 1); gone(1); fire("AUCTION_CANCELED", 2); gone(2); fire("OWNED_AUCTIONS_UPDATED"); advance(40)
give(0, 1, 15215, 1, { guid = "A" }); give(0, 2, 15215, 1, { guid = "B" }); give(0, 4, 15215, 1, { guid = "D" })
fire("BAG_UPDATE_DELAYED"); Sell.Check(true); advance(6)
local row = sword()
eq(Sell.Unsold(row.e), 1, "one run between them: the cancel is none")
eq(row.state, "post", "the item is still posted: only one piece is spent"); eq(row.qty, 1, "a piece at a time")
check(Sell.Post(), "one"); eq(ah.posts[2].qty, 1, "one piece"); advance(8)
row = sword()
eq(row.state, "post", "and the next that may go"); check(Sell.Post(), "another"); eq(ah.posts[3].qty, 1, "one piece again"); advance(8)
row = sword()
eq(row.e.count, 1, "the spent piece is what is left"); eq(row.e.pieces[1].guid, "B", "the one that ran out")
eq(row.state, "hold", "held"); eq(row.hold, "Held: unsold 1 time", "and says why")
check(not Sell.Post(), "nothing more is posted")
-- a new piece of the same item is posted, the spent one beside it is not
give(0, 5, 15215, 1, { guid = "E" }); fire("BAG_UPDATE_DELAYED"); advance(1)
row = sword()
eq(row.state, "post", "a new piece: posted"); eq(row.qty, 1, "it alone"); eq(row.from.slot, 5, "from where it lies")
-- the rule raised lets the spent piece go again; forgetting its runs does too
Sell.Set(nil, "tries", 2); eq(sword().qty, 2, "under a limit of two: both")
Sell.Set(nil, "tries", 1); eq(sword().qty, 1, "back at one: the new one only")
Sell.Again(15215); eq(Sell.Unsold(sword().e), 0, "forgotten"); eq(sword().qty, 2, "and both go")
-- a piece the game gives no id for is never held
C_Item.GetItemGUID = nil; fire("BAG_UPDATE_DELAYED"); advance(1)
eq(sword().state, "post", "no id: posted")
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
eq(ForeverArmourySellTab:GetText(), "Auction Buddy", "the tab is Auction Buddy: Sell is the game's own")
eq(ForeverArmourySellTabPage:IsShown(), false, "the page is away till its tab is clicked")
ForeverArmourySellTab.scripts.OnClick(ForeverArmourySellTab); Sell.Check(false); advance(3)
eq(ForeverArmourySellTabPage:IsShown(), true, "up")
local rows = FA.SellRows("sell")
eq((FA.SellBar("sell")).ask[1], "Check prices", "Check prices in the bar")
eq(rows[1].cells[1][1], "Copper Ore x20", "the item, and how many"); eq(rows[1].cells[2][1], "1s 40c", "the lowest")
eq(rows[1].cells[3][1], "1s 39c", "its price"); eq(rows[1].cells[5][1], "1c under lowest", "why")
check(rows[#rows].left:find("1 item is left out", 1, true), "what the filters left out: " .. rows[#rows].left)
rows[1].click("RightButton", ForeverArmourySellTabPage)
for _, w in ipairs(ForeverArmourySellTabPage.menu.words) do if rawget(w.label, "text") == "Never sell" then w.scripts.OnClick() end end
eq(Sell.Never(2770), "account", "a right-click, and Never sell in its menu")
check(FA.SellRows("sell")[1].left:find("left out by your filters", 1, true), "and the list says all is left out")
local filters = FA.SellRows("filters")
local found
for _, r in ipairs(filters) do if r.left == "Copper Ore" then found = r end end
check(found and found.right == "Every character" and found.act == "Offer again", "it is on the Filters page")
found.click(); eq(Sell.Never(2770), nil, "a click there offers it again")
FA.SellRows("sell")[1].click("RightButton", ForeverArmourySellTabPage)
for _, w in ipairs(ForeverArmourySellTabPage.menu.words) do if rawget(w.label, "text") == "Never sell on this character" then w.scripts.OnClick() end end
eq(Sell.Never(2770), "char", "the menu's other choice: on this character only"); Sell.SetNever(2770, nil)
Sell.AddList("Ore"); Sell.SetList(2770, 1)
local lists = FA.SellRows("lists")
eq(lists[1].left, "Ore", "the list"); eq(lists[1].right, "1 item", "its count"); eq(lists[3].left, "Copper Ore", "its item")
local lines = FA.SellRuleLines()
eq(lines[1].parts[1].label, "Everything not in a list", "the main rule"); eq(lines[2].label, "Undercut by", "its first setting")
eq(lines[2].parts[1].on, true, "1 copper is on")
lines[2].parts[3].commit("2s 50c")
eq(Sell.Rule(1).cut, "amount", "typing an amount chooses it"); eq(Sell.Rule(1).cutAmount, 250, "and sets it")
local ask, heads = nil, 0
for i, l in ipairs(lines) do if l.label == "Ask first" then ask = i end; if l.head then heads = heads + 1 end end
check(ask and lines[ask + 1].head == "Cancel an undercut auction only when", "asking first is the main rule's, and after it the cancel rule"); eq(heads, 4, "in four parts")
eq(lines[#lines].label, "Cancel it with under", "down to the one about to run out")
-- every page draws without an error
for _, v in ipairs({ "sell", "undercut", "rule", "lists", "filters", "share", "settings" }) do ForeverArmouryDB.sell.view = v; FA.RefreshSell() end
shift = true; HandleModifiedItemClick("|Hitem:3299|h[Fractured Canine]|h"); shift = false
eq(Sell.Never(3299), nil, "a click in the bags with Shift, not Alt, changes nothing")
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
;(FA.SellBar("sell")).ask[3](); advance(2)
eq(#ah.sent, 2, "Check prices asks again")
click("ForeverArmourySellPost"); eq(#ah.posts, 1, "and Post posts")
''',

"a click on the page's buttons is not lost to a redraw between the press and the release": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); advance(2)
local page = ForeverArmourySellTabPage
local hidden, n = 0, 0
ForeverArmouryDB.sell.view = "lists"; Sell.AddList("Ore"); Sell.SetList(2770, 1); FA.RefreshSell()
local function watch(b) if b.shown then n = n + 1; b.Hide = function(self) hidden = hidden + 1; self.shown = false end end end
for _, pool in pairs(page.pool) do for _, b in ipairs(pool) do watch(b) end end
watch(page.bar.addList); for _, b in ipairs(page.views) do watch(b) end
check(n >= 11, "the list's buttons, its item's, Add list and the tabs: " .. n)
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
local up = 0; for _, pool in pairs(page.pool) do for _, b in ipairs(pool) do if b.shown then up = up + 1 end end end
eq(up, 2, "only the two keys' drop-downs are left standing")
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
local function upState(a) for _, r in ipairs(Sell.Up()) do if r.rec.a == a then return r.state end end end
ah.partial = true
check(Sell.Cancel(), "cancelled"); local first = ah.cancels[1]; advance(8)
eq(upState(first), "cancelling", "a list of the auctions that is not whole is no proof it is down")
ah.partial = false; advance(8)
eq(upState(first), "cancelled", "the whole list without it is")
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
local function keyLine() return FA.SellRows("settings")[1].parts[1] end
eq(keyLine().label, "none", "the word for it")
Sell.SetKey("WHEEL"); FA.RefreshSell()
eq(bindings.MOUSEWHEELUP, "ForeverArmourySellPost:KEY", "the wheel up clicks Post"); eq(bindings.MOUSEWHEELDOWN, "ForeverArmourySellPost:KEY", "and down")
eq(keyLine().label, "mouse wheel", "the word says so")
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
page.scripts.OnMouseWheel(page, -1); advance(0.3)
eq(#ah.posts, 3, "and a notch over that page scrolls it: nothing is posted")
ForeverArmouryDB.sell.view = "sell"; FA.RefreshSell()
check(bindings.MOUSEWHEELUP ~= nil, "and back on the Sell page it is Post's")
-- a key of the player's own
keyLine().open(page)   -- the menu; then "A key: press it next"
ForeverArmourySellTabPage.menu.words[4].scripts.OnClick()
check(keyLine().label:find("Press one", 1, true), "it waits for a key"); eq(next(bindings), nil, "bound to nothing meanwhile")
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

'every row is one line, whatever it has to say': r'''
give(0, 1, 2770, 20); give(0, 2, 15215, 1)
market[15215] = { { price = 50000, qty = 1 } }
''' + START + r'''
items[2770].name = "Recipe: Elixir of Demonslaying with a very long name that no column could ever hold"
Sell.Set(nil, "suggest", false); Sell.AddList("Ore"); Sell.SetList(2770, 1)
openHouse(); FA.ShowSellTab(true); Sell.Check(false); advance(3)
local page, rows = ForeverArmourySellTabPage, FA.SellRows("sell")
check(rows[2].cells[5][1]:find("Held: no sellers", 1, true), "held, with a long reason: " .. rows[2].cells[5][1])
for i = 1, 2 do
  eq(page.rows[i].h, 20, "one line high"); eq(page.rows[i].points.TOPLEFT[2], -20 * (i - 1), "right under the one before")
end
-- the four columns after the item are 108, 108, 84 and 178 wide; the item has the rest, less its icon
check(page.rows[2].cells[1].w <= page.rows[1].w - 478 - 28, "the long name kept inside the item's column: " .. tostring(page.rows[2].cells[1].w))
check(page.rows[2].cells[5].w <= 178, "and the long reason inside the last: " .. tostring(page.rows[2].cells[5].w))
eq(rows[2].full[1], items[2770].name, "the whole name under the pointer"); eq(rows[2].full[3], "List: Ore", "and its list")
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
eq(#ah.posts, 1, "posted this time"); eq(rowOf((Sell.Plan()), "Copper Ore").state, "sent", "and its row says so")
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
;(FA.SellBar("sell")).ask[3](); advance(5)
eq(#ah.sent, 4, "Check prices, clicked, asks about each, and again about the one nobody seems to sell")
eq(rowOf((Sell.Plan()), "Copper Ore").price, 139, "and they are priced")
''',

'the table: every other row striped, coins for the prices, the row under the pointer lit': r'''
give(0, 1, 2770, 20); give(0, 2, 765, 5)
market[2770] = { { price = 140, qty = 200 } }; market[765] = { { price = 30000, qty = 10 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(5)
local page = ForeverArmourySellTabPage
local first, second = page.rows[1], page.rows[2]
eq(first.stripe.shown, true, "the first row striped"); eq(second.stripe.shown, false, "the second not")
eq(first.glow.shown, false, "not lit"); first.scripts.OnEnter(first); eq(first.glow.shown, true, "lit under the pointer"); first.scripts.OnLeave(first); eq(first.glow.shown, false, "and not after")
local m = first.money[3]
eq(m.parts[1].fs.shown, false, "no gold in 1s 39c"); eq(m.parts[2].fs.text, "1", "one silver"); eq(m.parts[3].fs.text, "39", "39 copper")
m = second.money[3]
eq(m.parts[1].fs.text, "2", "two gold"); eq(m.parts[2].fs.text, "99", "99 silver: a copper under the lowest")
eq(page.heads[5].shown, true, "five headings over the bags"); eq(page.heads[5].text, "Status", "the last"); eq(page.heads[2].text, "Lowest", "the lowest price and the deposit have columns again"); eq(page.right.heads[5].text, "Ahead", "five over the auctions")
ForeverArmouryDB.sell.view = "lists"; FA.RefreshSell()
eq(page.heads[2].shown, false, "one heading on a page with no table"); eq(page.heads[1].text, "Lists", "its name")
eq(first.money[3].parts[3].fs.shown, false, "and no coins left over")
''',

'Sell: what is posted keeps its row till the auction house is shut, nothing moves, and the row being posted is gold': r'''
give(0, 1, 2770, 20); give(0, 2, 2447, 5); give(0, 3, 4306, 10); give(0, 4, 3299, 2)
market[2770] = { { price = 140, qty = 200 } }; market[2447] = { { price = 200, qty = 50 } }; market[4306] = { { price = 900, qty = 9 } }
market[3299] = { { price = 500, qty = 2 } }; market[765] = { { price = 300, qty = 9 } }; market[1210] = { { price = 700, qty = 9 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true)
local page = ForeverArmourySellTabPage
local function list(what)
  local out = {}
  for _, r in ipairs(FA.SellRows("sell")) do if r.item then out[#out + 1] = what == "now" and (r.now and r.item.name or nil) or what == "state" and r.cells[5][1] or (not what and r.item.name) or nil end end
  return table.concat(out, ", ")
end
local order = "Copper Ore, Peacebloom, Silk Cloth, Fractured Canine"
eq(list(), order, "by name, junk last"); eq(list("now"), "", "nothing to post yet: no gold row")
Sell.Check(true); advance(1.5); eq(list(), order, "prices coming in move nothing")
advance(6); eq(list(), order, "nor all of them in"); eq(list("now"), "Copper Ore", "the first is next")
eq(page.rows[1].now.shown, true, "its row is gold"); eq(page.rows[2].now.shown, false, "and no other")
click("ForeverArmourySellPost")
eq(list("now"), "Copper Ore", "while the game answers it is still the gold one"); eq(FA.SellRows("sell")[1].cells[5][1], "Posting...", "and says so")
eq((FA.SellBar("sell")).skip, nil, "no Skip meanwhile: it would pass over the one after it")
advance(0.5)
eq(list(), order, "posted: every row where it was"); eq(list("now"), "Peacebloom", "the gold goes to the next")
local up = FA.SellRows("sell")[1]
eq(up.cells[5][1], "Posted", "it says Posted"); eq(up.cells[1][1], "Copper Ore x20", "with what went up"); eq(up.cells[3][1], "1s 39c", "at its price")
-- a row further down clicked: it is posted where it is
FA.SellRows("sell")[3].click("LeftButton", page); eq(list("now"), "Silk Cloth", "gold while it goes up"); advance(0.5)
eq(list(), order, "nothing moved"); eq(list("now"), "Peacebloom", "back to the next in the list")
Sell.SkipNext(); eq(list(), order, "a skipped one stays"); eq(list("now"), "Fractured Canine", "and the next is gold")
-- what comes into the bags goes to the end; what is sold to a vendor keeps its row
give(1, 1, 765, 5); give(1, 2, 2770, 3); bags[0][4] = nil; fire("BAG_UPDATE_DELAYED")
eq(list(), order .. ", Silverleaf", "new at the end")
eq(FA.SellRows("sell")[4].cells[5][1], "Not in your bags", "the canine is gone"); eq(FA.SellRows("sell")[4].click, nil, "and can't be posted")
eq(rowOf((Sell.Plan()), "Copper Ore").qty, 3, "more ore: to be posted from the row it has")
Sell.Check(true); advance(6); eq(list(), order .. ", Silverleaf", "still in their places")
-- shut and opened: a fresh list from the bags
closeHouse(); openHouse(); FA.ShowSellTab(true)
eq(list(), "Copper Ore, Peacebloom, Silverleaf", "only what the bags hold now"); eq(list("state"), "Not checked, Not checked, Not checked", "nothing posted or skipped yet")
''',

'the gold row is brought into view, and the list is the player\'s to scroll between': r'''
for i = 1, 8 do for b = 0, 4 do local id = 5000 + b * 10 + i; items[id] = { name = string.format("Thing %02d", b * 10 + i), quality = 1, vendor = 5, class = 7, kind = "Trade Goods", stack = true, ilvl = 1 }; give(b, i, id, 2); market[id] = { { price = 100 + i, qty = 9 } } end end
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(60)
local page = ForeverArmourySellTabPage
eq(page.total, 800, "forty rows"); eq(page.content.points.TOPLEFT[2], 0, "at the top")
for _ = 1, 4 do page.scripts.OnMouseWheel(page, -1) end
eq(page.content.points.TOPLEFT[2], 160, "scrolled"); FA.RefreshSell(true); eq(page.content.points.TOPLEFT[2], 160, "and left there by a redraw")
click("ForeverArmourySellPost"); advance(0.5)
eq(page.content.points.TOPLEFT[2], 20, "the next row acted on is brought back into view")
for _ = 1, 24 do click("ForeverArmourySellPost"); advance(0.5) end
local at = -page.rows[26].points.TOPLEFT[2] - page.content.points.TOPLEFT[2]
eq(page.rows[26].now.shown, true, "the 26th is next"); check(at >= 0 and at + 20 <= 415, "and in view: " .. at)
''',

'Undercut: Yes or No, every auction in its place whatever is found or cancelled, and the row being cancelled is gold': r'''
local function auction(id, item, qty, price) return { auctionID = id, itemKey = { itemID = item, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = qty, buyoutAmount = price, timeLeftSeconds = 40000 } end
owned = { auction(1, 4306, 10, 400), auction(2, 765, 5, 300), auction(3, 2770, 20, 200), auction(4, 2447, 5, 20) }
market[4306] = { { price = 350, qty = 10 }, { price = 400, qty = 10, own = "me", auction = 1 } }
market[765] = { { price = 300, qty = 5, own = "me", auction = 2 }, { price = 310, qty = 9 } }
market[2770] = { { price = 180, qty = 50 }, { price = 200, qty = 20, own = "me", auction = 3 } }
market[2447] = { { price = 10, qty = 50 }, { price = 20, qty = 5, own = "me", auction = 4 } }   -- undercut, but under the floor
''' + START + r'''
Sell.Set(nil, "floor", "vendor"); Sell.Set(nil, "floorVendor", 50); Sell.Set(nil, "under", "hold")
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
local page = ForeverArmourySellTabPage
ForeverArmouryDB.sell.view = "undercut"; FA.RefreshSell()
local function list(i) local out = {}; for _, r in ipairs(FA.SellRows("undercut")) do if r.auction then out[#out + 1] = i and r.cells[i][1] or r.auction .. (r.now and "*" or "") end end return table.concat(out, ", ") end
eq(list(), "3, 4, 1, 2", "by name"); eq(list(4), "-, -, -, -", "not checked")
FA.Ledger.CheckNow(); advance(1.5); eq(list():gsub("%*", ""), "3, 4, 1, 2", "a scan half way moves nothing"); advance(8)
eq(list(), "3*, 4, 1, 2", "nor a whole one; the first to cancel is gold"); eq(list(4), "Yes, Yes, Yes, No", "a plain Yes or No")
local left = FA.SellRows("undercut")[2]
eq(left.dim, true, "the one left up is dim"); check(left.full[2]:find("under floor", 1, true) and left.tip, "and says why under the pointer: " .. left.full[2]); eq(left.click, nil, "nor does a click cancel it")
click("ForeverArmourySellCancel")
eq(list(), "3*, 4, 1, 2", "gold while the game answers"); eq(FA.SellRows("undercut")[1].cells[4][1], "Cancelling...", "and says so")
advance(4)
eq(list(), "3, 4, 1*, 2", "down, and still in its place; the next is gold"); eq(list(4), "Cancelled, Yes, Yes, No", "it says Cancelled")
eq(FA.SellRows("undercut")[1].cells[1][1], "Copper Ore x20", "with what it held")
owned[#owned + 1] = auction(9, 1210, 1, 900); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
eq(list(), "3, 4, 1*, 2, 9", "a new auction goes to the end")
ah.noCancel[1] = true; click("ForeverArmourySellCancel"); advance(1)
local no = FA.SellRows("undercut")[3]
eq(no.cells[4][1], "Yes", "one the game won't cancel keeps its row"); check(no.full[2]:find("won't cancel", 1, true), "and says why")
closeHouse(); openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
eq(list():find("3", 1, true), nil, "the next visit lists only what is up: " .. list())
''',

'a heading clicked puts the list in order once, and Check prices runs down it': r'''
give(0, 1, 2770, 20); give(0, 2, 2447, 5); give(0, 3, 4306, 10); give(0, 4, 3299, 2); give(0, 5, 1210, 1)
market[2770] = { { price = 140, qty = 200 } }; market[2447] = { { price = 900, qty = 50 } }; market[4306] = { { price = 200, qty = 9 } }; market[3299] = { { price = 5000, qty = 2 } }
''' + START + r'''
Sell.AddList("Two"); Sell.SetList(2770, 1); Sell.SetList(4306, 1)
openHouse(); FA.ShowSellTab(true)
local page = ForeverArmourySellTabPage
local function list() local out = {}; for _, r in ipairs(FA.SellRows("sell")) do if r.item then out[#out + 1] = r.item.id end end return table.concat(out, " ") end
local function asked(from) local out = {}; for i = from + 1, #ah.sent do if ah.sent[i].id ~= out[#out] then out[#out + 1] = ah.sent[i].id end end return table.concat(out, " ") end   -- one asked again at once counts once
local function click(i) page.heads[i].scripts.OnClick() end
eq(list(), "2770 2447 1210 4306 3299", "by name, junk last"); eq(page.heads[1].arrow.shown, true, "the arrow on Item"); eq(page.heads[3].arrow.shown, false, "and on no other")
Sell.Check(true); advance(8); eq(asked(0), list(), "asked from the top down")
click(3)
eq(list(), "2447 1210 4306 2770 3299", "Your price: highest first, junk still last"); eq(page.heads[3].arrow.shown, true, "the arrow moves")
local n = #ah.sent; Sell.Check(true); advance(8); eq(asked(n), list(), "asked in the new order")
market[2770] = { { price = 99999, qty = 1 } }; Sell.Check(true); advance(8)
eq(list(), "2447 1210 4306 2770 3299", "a new price moves nothing")
click(3); eq(list(), "4306 1210 2447 2770 3299", "clicked again: lowest first")
-- in the middle of a check: what is left to ask goes on in the new order
n = #ah.sent; Sell.Check(true); advance(0.1); eq(asked(n), "4306", "the first asked"); click(1)
eq(list(), "2770 2447 1210 4306 3299", "by name"); advance(8); eq(asked(n), "4306 2770 2447 1210 3299", "the rest from the top")
-- narrowed to one list: only its rows change places
Sell.SetOnly("Two"); FA.RefreshSell(); click(1); eq(list(), "4306 2770", "from Z"); Sell.SetOnly(nil); FA.RefreshSell()
eq(list(), "4306 2447 1210 2770 3299", "the others where they were")
ForeverArmouryDB.sell.view = "lists"; FA.RefreshSell(); eq(page.heads[1].scripts.OnClick, nil, "no order on a page with no table")
ForeverArmouryDB.sell.view = "sell"; closeHouse(); openHouse(); FA.ShowSellTab(true); eq(list(), "2770 2447 1210 4306 3299", "the next visit: by name")
''',

'Scan undercuts runs down the list as it is sorted, on the Undercut page and on the Ledger tab': r'''
local function auction(id, item, price) return { auctionID = id, itemKey = { itemID = item, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = price, timeLeftSeconds = 40000 } end
owned = { auction(1, 4306, 400), auction(2, 765, 900), auction(3, 2770, 200), auction(4, 2447, 600), auction(5, 2770, 100) }
market[4306] = { { price = 350, qty = 10 } }; market[765] = { { price = 2000, qty = 9 } }; market[2770] = { { price = 50, qty = 50 } }; market[2447] = { { price = 700, qty = 50 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
local page = ForeverArmourySellTabPage
ForeverArmouryDB.sell.view = "undercut"; FA.RefreshSell()
local function list() local out = {}; for _, r in ipairs(FA.SellRows("undercut")) do if r.auction then out[#out + 1] = r.auction end end return table.concat(out, " ") end
local function scan() local n, out = #ah.sent, {}; FA.Ledger.CheckNow(); advance(9); for i = n + 1, #ah.sent do out[#out + 1] = ah.sent[i].id end return table.concat(out, " ") end
eq(list(), "3 5 4 1 2", "by name"); eq(scan(), "2770 2447 4306 765", "scanned from the top down, an item once")
page.right.heads[3].scripts.OnClick()
eq(list(), "2 4 1 3 5", "Your price: highest first"); eq(scan(), "765 2447 4306 2770", "and so is the scan")
page.right.heads[4].scripts.OnClick()
eq(list(), "1 3 5 2 4", "Undercut: every Yes first, in the order they had"); eq(scan(), "4306 2770 765 2447", "and so is the scan")
click("ForeverArmourySellCancel"); advance(4); eq(ah.cancels[1], 1, "Cancel takes the top one"); eq(list(), "1 3 5 2 4", "and nothing moves")
-- the Ledger tab: its own table's order
FA.ShowSellTab(false); FA.ShowLedgerTab(true)
local w = ForeverArmouryDB.ledger.win; w.tsort, w.tdesc, w.tquick = "item", true, "all"
local n, out = #ah.sent, {}
FA.Ledger.CheckNow(); advance(9); for i = n + 1, #ah.sent do out[#out + 1] = ah.sent[i].id end
eq(table.concat(out, " ", 1, 3), "765 2447 2770", "from Z down")
''',

'one request for everything: what it settles needs no search of its own, and a second scan searches only what changed': r'''
batch()
local function auction(id, item, qty, price, suffix) return { auctionID = id, itemKey = { itemID = item, itemLevel = 0, itemSuffix = suffix or 0, battlePetSpeciesID = 0 }, status = 0, quantity = qty, buyoutAmount = price, timeLeftSeconds = 40000 } end
owned = { auction(11, 2770, 20, 200), auction(12, 765, 5, 300), auction(13, 4306, 10, 400), auction(14, 15215, 1, 50000), auction(15, 2565, 1, 9000) }
market[2770] = { { price = 180, qty = 50, auction = 5 }, { price = 200, qty = 20, own = "me", auction = 11 } }          -- undercut
market[765] = { { price = 300, qty = 5, own = "me", auction = 12 } }                                                    -- nobody else
market[4306] = { { price = 400, qty = 10, own = "me", auction = 13 }, { price = 400, qty = 3, auction = 6 } }           -- matched by one who was there first
market[15215] = { { price = 40000, qty = 1, auction = 7 }, { price = 50000, qty = 1, own = "me", auction = 14 } }       -- gear, undercut
market[2565] = { { price = 9000, qty = 1, own = "me", auction = 15 }, { price = 9500, qty = 1, auction = 8 } }          -- gear, the cheapest of two
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
ForeverArmouryDB.sell.view = "undercut"; FA.RefreshSell()
local function said(id) for _, r in ipairs(FA.SellRows("undercut")) do if r.auction == id then return r.cells[4][1] end end end
local function scan() local n, out = #ah.sent, {}; FA.Ledger.CheckNow(); advance(6); for i = n + 1, #ah.sent do out[#out + 1] = ah.sent[i].id end table.sort(out); return table.concat(out, " ") end
eq(scan(), "2565 4306 15215", "searched by themselves: the match, and the gear that others sell"); eq(#ah.batches, 1, "one request"); eq(ah.batches[1], 5, "for all five")
eq(said(11), "Yes", "the ore"); eq(said(12), "No", "nobody else sells the herb"); eq(said(13), "No", "matched by one who was first"); eq(said(14), "Yes", "the sword"); eq(said(15), "No", "the cheapest")
advance(60); eq(scan(), "", "nothing has changed: no search but the one request"); eq(#ah.batches, 2, "which was sent")
eq(said(13), "No", "as before"); eq(said(14), "Yes", "as before"); check(not (FA.SellRows("undercut")[1].full[2] or ""):find("Stale", 1, true), "and checked now: nothing stale")
market[4306][3] = { price = 400, qty = 2, auction = 99 }; market[2565][1].price, market[2565][2].price = 9000, 8000; market[765][2] = { price = 250, qty = 1, auction = 98 }
eq(scan(), "2565 4306", "only the two that changed and can't be told")
eq(said(13), "Yes", "matched by a later seller"); eq(said(15), "Yes", "the rod undercut"); eq(said(12), "Yes", "and the herb, by the one request")
check(#ForeverArmouryDB.ledger.scanLog >= 3, "how the scans went is kept")
''',

'one request for the bags: things sold by the piece are priced by it, and the player\'s own and the versions told apart': r'''
batch()
give(0, 1, 2770, 20); give(0, 2, 2447, 5); give(0, 3, 4306, 10); give(0, 4, 1210, 2); give(0, 5, 15215, 1, { suffix = 845 }); give(0, 6, 15215, 1, { suffix = 846 })
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 4, buyoutAmount = 200, timeLeftSeconds = 40000 } }
market[2770] = { { price = 140, qty = 1 }, { price = 150, qty = 80 } }; market[2447] = { { price = 190, qty = 9 }, { price = 200, qty = 4, own = "me" } }
market[1210] = { { price = 850, qty = 2, own = "acct" }, { price = 900, qty = 3 } }; market[15215] = { { price = 60000, qty = 1, suffix = 845 }, { price = 70000, qty = 1, suffix = 846 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
-- another character of the account has the gem up, at the lowest price
local recs = ForeverArmouryDB.ledger.auctions
recs[#recs + 1] = { a = 900, id = 1210, name = "Shadowgem", ch = "Other-Realm", t = time(), qty = 2, price = 850 }
FA.SellBar("sell").ask[3](); advance(2)
eq(rowOf((Sell.Plan()), "Copper Ore").price, 139, "the ore, as soon as the auction up has been looked at"); eq(rowOf((Sell.Plan()), "Peacebloom").price, 189, "under the stranger, not under the player's own")
eq(rowOf((Sell.Plan()), "Peacebloom").up, 4, "the four that are up are known"); advance(5)
local plan = Sell.Plan()
eq(plan[#plan].state ~= nil and Sell.Scanning(), nil, "done")
local n = {}; for _, x in ipairs(ah.sent) do n[x.id] = (n[x.id] or 0) + 1 end
eq(n[2770], nil, "no search for the ore"); eq(n[15215], 1, "one for both versions of the sword"); eq(n[4306], 1, "and one for what the answer left out: no answer is not nobody")
local sw = {}; for _, r in ipairs(plan) do if r.e.name == "Furious Falchion" then sw[#sw + 1] = r.price end end
table.sort(sw); eq(table.concat(sw, " "), "59999 69999", "each at its own version's price")
eq(rowOf(plan, "Silk Cloth").price, 300, "nobody sells silk")
eq(rowOf(plan, "Shadowgem").price, 850, "the other character's gem is matched, not undercut: the one request can't tell whose the lowest is"); eq(rowOf(plan, "Shadowgem").why, "Matches yours", "why")
-- passing over the first few for sale needs to know who is above the lowest
Sell.Set(nil, "bait", 5); eq(rowOf((Sell.Plan()), "Copper Ore").state, "wait", "the one lowest price is not enough for that rule")
local sent = #ah.sent; FA.SellBar("sell").ask[3](); advance(5); eq(rowOf((Sell.Plan()), "Copper Ore").price, 149, "so it is searched"); check(#ah.sent > sent, "by itself")
''',

'the one request unanswered, or answered with somebody else\'s search: each item is searched by itself': r'''
batch(); ah.dropBatch = true
give(0, 1, 2770, 20); give(0, 2, 2447, 5); market[2770] = { { price = 140, qty = 200 } }; market[2447] = { { price = 900, qty = 50 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true)
Sell.Check(true); advance(3); eq(#ah.sent, 0, "waiting for it"); eq(Sell.Scanning(), "prices", "and the page says so"); advance(4)
eq(#ah.sent, 2, "then one by one"); eq(rowOf((Sell.Plan()), "Copper Ore").price, 139, "priced"); eq(Sell.Scanning(), nil, "over")
ah.dropBatch, ah.foreign = false, { { itemKey = { itemID = 99 }, minPrice = 1, totalQuantity = 1 } }
Sell.Check(true); advance(8); eq(#ah.sent, 4, "somebody else's answer is none"); eq(#ah.batches, 2, "asked twice")
Sell.Check(true); advance(1); eq(#ah.batches, 2, "and no more this visit"); eq(#ah.sent, 6, "straight to one by one")
-- a search the game drops is sent once more
ah.dropSearch = 1; Sell.Check(true); advance(6); eq(#ah.sent, 9, "three for two items"); eq(Sell.Scanning(), nil, "and done")
''',

'an answer with nothing in it is not taken for nobody selling': r'''
batch()
give(0, 1, 4306, 10); give(0, 2, 15215, 1); give(0, 3, 2447, 5)
market[4306] = { { price = 90000, qty = 9 } }; market[15215] = { { price = 900000, qty = 1 } }
owned = { { auctionID = 1, itemKey = { itemID = 15215, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 1, buyoutAmount = 950000, timeLeftSeconds = 40000 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
local real, n = C_AuctionHouse.GetNumItemSearchResults, 0
C_AuctionHouse.GetNumItemSearchResults = function(k) n = n + 1; if ah.empty then return 0 end return real(k) end
ah.empty = true
Sell.Check(true); advance(12)
eq(rowOf((Sell.Plan()), "Silk Cloth").price, 89999, "the silk is priced by the one request")
eq(rowOf((Sell.Plan()), "Furious Falchion").state, "wait", "the sword was listed by the one request: an empty answer to its own search is not believed")
eq(rowOf((Sell.Plan()), "Peacebloom").why, "No sellers: game's suggested price", "nothing in either: nobody sells it")
eq(#Sell.Undercut() + #Sell.Fine(), 1, "the sword that is up"); eq(Sell.Fine()[1] and Sell.Fine()[1].standing, nil, "is not called the cheapest by it")
ah.empty = false; Sell.Check(true); advance(6); eq(rowOf((Sell.Plan()), "Furious Falchion").price, 899999, "answered: priced")
''',

'with no such request, an empty answer is asked again once before it is believed': r'''
give(0, 1, 4306, 10); market[4306] = { { price = 90000, qty = 9 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true)
local real, drop = C_AuctionHouse.GetNumCommoditySearchResults, 1
C_AuctionHouse.GetNumCommoditySearchResults = function(id) return ah.empty and 0 or real(id) end
ah.empty = true; Sell.Check(true); advance(0.3); ah.empty = false; advance(2)
eq(#ah.sent, 2, "asked twice"); eq(rowOf((Sell.Plan()), "Silk Cloth").price, 89999, "and priced under the seller there")
''',

'what changed and changed back between two scans is seen as it is': r'''
batch()
owned = { { auctionID = 1, itemKey = { itemID = 15215, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 1, buyoutAmount = 50000, timeLeftSeconds = 40000 },
  { auctionID = 2, itemKey = { itemID = 2565, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 1, buyoutAmount = 9000, timeLeftSeconds = 40000 } }
market[15215] = { { price = 50000, qty = 1, own = "me", auction = 1 }, { price = 60000, qty = 1 } }; market[2565] = { { price = 9000, qty = 1, own = "me", auction = 2 }, { price = 9900, qty = 1 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
FA.Ledger.CheckNow(); advance(0.8)
-- the one request has been answered; somebody undercuts before the sword's own search is, and sells at once
local was = market[15215]; market[15215] = { { price = 40000, qty = 1 }, was[1], was[2] }; advance(3)
eq(#Sell.Undercut(), 1, "undercut, when it was searched"); market[15215] = was
FA.Ledger.CheckNow(); advance(5); eq(#Sell.Undercut(), 0, "and not any more: Cancel is not offered for it")
''',

'a second click in the middle of a scan starts nothing over, and the two scans do not spoil each other': r'''
batch()
give(0, 1, 2770, 20); give(0, 2, 2447, 5); give(0, 3, 15215, 1); give(0, 4, 2565, 1)
market[2770] = { { price = 140, qty = 200 } }; market[2447] = { { price = 900, qty = 50 } }; market[15215] = { { price = 60000, qty = 1 } }; market[2565] = { { price = 60000, qty = 1 } }
market[765] = { { price = 100, qty = 5 }, { price = 300, qty = 5, own = "me", auction = 1 } }; market[4306] = { { price = 100, qty = 5 }, { price = 900, qty = 5, own = "me", auction = 2 } }
local function auction(id, item, price) return { auctionID = id, itemKey = { itemID = item, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = price, timeLeftSeconds = 40000 } end
owned = { auction(1, 765, 300), auction(2, 4306, 900) }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
Sell.Check(true); advance(0.4); Sell.Check(true); advance(5)
eq(#ah.batches, 1, "one request"); eq(#ah.sent, 2, "the two weapons alone searched, once each")
FA.Ledger.CheckNow(); advance(0.6); FA.Ledger.CheckNow(); Sell.Check(true); advance(6)
eq(#ah.batches, 3, "one for each scan, however many clicks"); eq(#ah.sent, 2, "and nothing searched by itself that they settle")
eq(#Sell.Undercut(), 2, "both undercut"); eq(Sell.Scanning(), nil, "over")
''',

'an auction just put up and not in the list of theirs yet is nobody else\'s': r'''
batch()
give(0, 1, 2770, 20); give(0, 2, 2447, 5); market[2770] = { { price = 200, qty = 9, own = "me", auction = 1 }, { price = 500, qty = 50 } }; market[2447] = { { price = 900, qty = 5 } }
owned = { { auctionID = 1, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 9, buyoutAmount = 200, timeLeftSeconds = 40000 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1)
-- one more of the player's, cheaper: the game says it is made, its list of theirs is not in yet
FA.Ledger.OnEvent("AUCTION_HOUSE_AUCTION_CREATED", 2)
table.insert(market[2770], 1, { price = 150, qty = 3, own = "me", auction = 2 })
Sell.Check(true); advance(5)
eq(rowOf((Sell.Plan()), "Copper Ore").price, 150, "matched to the player's own, not put a copper under it")
eq(#Sell.Undercut(), 0, "nor is their other auction called undercut by it")
''',

'a click acts on the row that is lit, never on the one after it': r'''
items[2447].vendor = 1; items[2770].vendor = 1; items[765].vendor = 1
give(0, 1, 2770, 20); give(0, 2, 2447, 10); give(0, 3, 765, 5)
market[2770] = { { price = 140, qty = 200 } }; market[2447] = { { price = 100, qty = 9 } }; market[765] = { { price = 90, qty = 9 } }
''' + START + r'''
local page
local function lit() for _, f in ipairs(page.rows) do if f.shown and f.now.shown then return f.cells[1].text end end end
local today = math.floor(time() / 86400)
ForeverArmouryDB.ledger.prices[2447] = { [today - 1] = 9000, [today - 2] = 9000 }
openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(6)
page = ForeverArmourySellTabPage; page.IsMouseOver = function() return true end
-- a wheel flicked: the question about the second is not answered while the first is going up
for _ = 1, 5 do Sell.Post() end
eq(#ah.posts, 1, "one post"); eq(lit(), "Copper Ore x20", "the ore lit"); advance(1)
eq(rowOf((Sell.Plan()), "Peacebloom").state, "ask", "still asked about"); eq(#ah.posts, 1, "the ore alone"); eq(lit(), "Peacebloom x10", "lit now")
click("ForeverArmourySellPost"); advance(0.6); click("ForeverArmourySellPost")
-- the mouse is down when the answer comes: the page still shows the second, so the click may not post the third
mouseDown = true; advance(0.4); eq(lit(), "Peacebloom x10", "not drawn again under the press"); mouseDown = false; click("ForeverArmourySellPost")
eq(#ah.posts, 2, "nothing posted by that click"); eq(lit(), "Silverleaf x5", "but the third is lit")
page.bar.pass.scripts.OnClick(page.bar.pass); eq(rowOf((Sell.Plan()), "Silverleaf").state, "skip", "Skip skips the one that is lit")
''',

'a price that grew old while the page stood: the click draws it again and posts nothing': r'''
items[2447].vendor = 1; items[2770].vendor = 1; items[765].vendor = 1
give(0, 1, 2770, 20); give(0, 2, 2447, 10); give(0, 3, 765, 5)
market[2770] = { { price = 140, qty = 200 } }; market[2447] = { { price = 100, qty = 9 } }; market[765] = { { price = 90, qty = 9 } }
''' + START + r'''
local page
local function lit() for _, f in ipairs(page.rows) do if f.shown and f.now.shown then return f.cells[1].text end end end
openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(6); page = ForeverArmourySellTabPage
Sell.Scan("c:2770").t = time() - 890; FA.RefreshSell(); eq(lit(), "Copper Ore x20", "the ore"); local was = FA.RefreshSell
advance(20); click("ForeverArmourySellPost"); eq(#ah.posts, 0, "not the next item instead"); eq(lit(), "Peacebloom x10", "which is lit now")
advance(0.3); click("ForeverArmourySellPost"); advance(0.5); eq(ah.posts[1].id, 2447, "and goes up at the next click")
''',

'Cancel takes down the auction that is lit, with the mouse down as the answer comes': r'''
local function auction(id, item, price) return { auctionID = id, itemKey = { itemID = item, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = price, timeLeftSeconds = 40000 } end
owned = { auction(1, 2447, 700), auction(2, 2770, 900) }
market[2447] = { { price = 100, qty = 5 }, { price = 700, qty = 5, own = "me", auction = 1 } }; market[2770] = { { price = 100, qty = 5 }, { price = 900, qty = 5, own = "me", auction = 2 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1); DB.view = "undercut"; FA.Ledger.CheckNow(); advance(6); FA.RefreshSell()
local page = ForeverArmourySellTabPage; page.IsMouseOver = function() return true end
click("ForeverArmourySellCancel"); eq(#ah.cancels, 1, "one"); check(rawget(page.bar.pass2, "go") == nil, "no Skip of the one after it meanwhile")
mouseDown = true; advance(0.5); mouseDown = false; click("ForeverArmourySellCancel"); eq(#ah.cancels, 1, "still one"); advance(1); click("ForeverArmourySellCancel"); eq(#ah.cancels, 2, "the second, once it is lit")
''',

'typing in a box and then choosing something else: what was typed goes where it was typed, and the choice stands': r'''
items[2447].vendor = 1; items[2770].vendor = 1; items[765].vendor = 1
give(0, 1, 2770, 20); give(0, 2, 2447, 10); give(0, 3, 765, 5)
market[2770] = { { price = 140, qty = 200 } }; market[2447] = { { price = 100, qty = 9 } }; market[765] = { { price = 90, qty = 9 } }
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Set(nil, "cut", "amount"); Sell.Set(nil, "cutAmount", 5000); DB.view = "rule"; FA.RefreshSell()
local p = ForeverArmourySellTabPage; local e = p.pool.edit[1]
local function focus(on) e.focus = on end
e.HasFocus = function() return e.focus == true end
e.ClearFocus = function(self) if self.focus then self.focus, self.dropped = false, false; self.scripts.OnEditFocusLost(self) end end
local function choose(drop, words) local d = p.pool.drop[drop]; d.scripts.OnClick(d); for _, w in ipairs(p.menu.words) do if w.shown and w.label.text == words then w.scripts.OnClick(w); return end end error("no " .. words) end
focus(true); e.text = "70s"; choose(2, "1 copper"); e:ClearFocus()
eq(DB.rule.cut, "one", "1 copper, as chosen"); eq(DB.rule.cutAmount, 7000, "and the amount typed is kept")
Sell.Set(nil, "floor", "fixed"); Sell.Set(nil, "floorFixed", 5000); FA.RefreshSell()
focus(true); choose(3, "Vendor price plus"); eq(DB.rule.floor, "vendor", "the floor chosen"); check(e.text ~= "50s", "the box is the new setting's: " .. tostring(e.text))
focus(true); e.text = "20"; e:ClearFocus(); eq(DB.rule.floor, "vendor", "still"); eq(DB.rule.floorVendor, 20, "twenty percent")
''',

'a row stays where it is when the bags come down to what is kept, and what was said yes to is asked again next visit': r'''
items[2447].vendor = 1; items[2770].vendor = 1; items[765].vendor = 1
give(0, 1, 2770, 20); give(0, 2, 2447, 10); give(0, 3, 765, 5)
market[2770] = { { price = 140, qty = 200 } }; market[2447] = { { price = 100, qty = 9 } }; market[765] = { { price = 90, qty = 9 } }
''' + START + r'''
local today = math.floor(time() / 86400); ForeverArmouryDB.ledger.prices[2770] = { [today - 1] = 9000, [today - 2] = 9000 }
Sell.Set(nil, "keep", 4); bags[0][1].count = 5
openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(6)
local function names() local t = {}; for _, r in ipairs((Sell.Plan())) do t[#t + 1] = r.e.name .. " " .. r.state end return table.concat(t, ", ") end
eq(names(), "Copper Ore ask, Peacebloom post, Silverleaf post", "three"); Sell.Post(); eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "yes said")
bags[0][1].count = 4; fire("BAG_UPDATE_DELAYED"); eq(names(), "Copper Ore hold, Peacebloom post, Silverleaf post", "one used: the row stays")
Sell.Set(nil, "keep", 4); eq(names(), "Peacebloom post, Silverleaf post", "the rule set anew: left out"); bags[0][1].count = 5
closeHouse(); advance(30); openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(6)
eq(rowOf((Sell.Plan()), "Copper Ore").state, "ask", "asked again")
advance(1); Sell.Post("c:2447"); advance(3); slash("sell off"); closeHouse(); advance(20); openHouse(); slash("sell on"); FA.ShowSellTab(true)
for _, r in ipairs((Sell.Plan())) do eq(r.state, "wait", "a fresh visit, the part off while the last one ended: " .. r.e.name) end
''',

'what a vendor pays not known yet: nothing is posted or taken down on a floor that is not there': r'''
give(0, 1, 2770, 20); items[2770].vendor = 300; market[2770] = { { price = 140, qty = 200 }, { price = 900, qty = 5, own = "me", auction = 2 } }
owned = { { auctionID = 2, itemKey = { itemID = 2770, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 5, buyoutAmount = 900, timeLeftSeconds = 40000 } }
''' + START + r'''
local real, unloaded = C_Item.GetItemInfo, true
C_Item.GetItemInfo = function(x) if unloaded and tostring(x):find("2770") then return nil end return real(x) end
openHouse(); FA.ShowSellTab(true); fire("OWNED_AUCTIONS_UPDATED"); advance(1); Sell.Check(true); advance(5); FA.Ledger.CheckNow(); advance(5)
eq(Sell.Plan()[1].hold, "Held: item still loading", "held"); eq(Sell.NextCancel(), nil, "nothing to cancel either")
unloaded = false; advance(1.5); eq(Sell.Plan()[1].hold, "Held: lowest under your floor", "loaded: its floor holds it"); eq(Sell.Undercut()[1].why, "Left up: lowest under floor", "and the auction stays up")
''',

'no more than the game allows in a minute': r'''
for b = 0, 4 do for i = 1, 16 do local id = 5000 + b * 20 + i; items[id] = { name = "Thing " .. id, quality = 1, vendor = 5, class = 7, kind = "Trade Goods", stack = true, ilvl = 1 }; give(b, i, id, 2); market[id] = { { price = 100, qty = 9 } } end end
''' + START + r'''
openHouse(); FA.ShowSellTab(true); Sell.Check(true); advance(40); eq(#ah.sent, 80, "eighty asked"); Sell.Check(true); advance(15)
eq(#ah.sent, 90, "ninety in the first minute"); advance(60); eq(#ah.sent, 160, "the rest after it")
''',

"off: no tab, no searches, nothing heard": r'''
give(0, 1, 2770, 20)
market[2770] = { { price = 140, qty = 200 } }
ForeverArmouryDB = { parts = { sell = false } }
''' + START + r'''
openHouse(); advance(3)
check(ForeverArmourySellTab == nil, "no tab"); eq(#ah.sent, 0, "no searches"); eq(#Sell.Have(), 0, "the bags unread")
slash("sell"); check(allSaid():find("Auction Buddy is off", 1, true), "/fa sell says it is off")
slash("sell on"); advance(0.2)
check(ForeverArmourySellTab ~= nil, "on: the tab is made, with the auction house open")
eq(#Sell.Have(), 1, "and the bags read")
FA.ShowSellTab(true); Sell.Check(false); advance(3); eq(#ah.sent, 1, "and prices asked")
slash("sell off")
eq(ForeverArmourySellTabPage:IsShown(), false, "off again: the page goes")
eq(rowOf((Sell.Plan()), "Copper Ore").state, "post", "the ore was ready to post"); eq(Sell.Scanning(), nil, "and nothing is being checked")
check(not Sell.Post(), "off, it is not posted"); eq(#ah.posts, 0, "nothing")
Sell.Check(true); advance(3); eq(#ah.sent, 1, "and nothing more is asked")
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


# A packaged copy, the zip CurseForge gets: the Ledger is not released, so there is no Ledger part in it.
PACKAGED = {
"a packaged copy has no Ledger part, tab, window or command, and Auction Buddy still lists and checks the auctions": r"""
give(0, 1, 2770, 20)
owned = { { auctionID = 1, itemKey = { itemID = 2447, itemLevel = 0, itemSuffix = 0, battlePetSpeciesID = 0 }, status = 0, quantity = 20, buyoutAmount = 200, timeLeftSeconds = 40000 } }
market[2447] = { { price = 180, qty = 50 } }
market[2770] = { { price = 140, qty = 200 } }
""" + START + r"""
eq(FA.LEDGER, false, "the Ledger is not released")
for _, p in ipairs(FA.PARTS) do check(p.key ~= "ledger", "no Ledger among the parts") end
eq(FA.PartOn("ledger"), true, "its record is kept while Auction Buddy is on")
eq(FA.Ledger.ChecksOn(), false, "and it sends no checks of its own")
openHouse(); fire("OWNED_AUCTIONS_UPDATED"); advance(700)
check(ForeverArmouryLedgerTab == nil and ForeverArmouryLedgerTabPage == nil, "no Ledger tab in the auction house")
check(ForeverArmourySellTab ~= nil, "Auction Buddy's tab is there")
eq(#ah.sent, 0, "no price is asked that the player didn't ask for")
FA.ToggleLedger(); check(ForeverArmouryLedger == nil, "no Ledger window")
slash("ledger"); slash("ledger on"); slash("ledger checks on")
check(not allSaid():lower():find("ledger", 1, true), "/fa ledger is no command, and nothing said names the Ledger")
check(allSaid():find("/fa sell on|off", 1, true), "it lists the commands there are")
eq(FA.Ledger.ChecksOn(), false, "and no command turns its checks on")
FA.ShowSellTab(true); advance(2)
eq(#Sell.Undercut(), 0, "nothing is known to be undercut yet")
FA.Ledger.CheckNow(); advance(5)
eq(#ah.sent, 1, "Check prices asks about the auction"); eq(#Sell.Undercut(), 1, "and finds it undercut")
slash("sell off")
eq(FA.PartOn("ledger"), false, "Auction Buddy off: the record stops with it")
""",

"a packaged copy keeps no record until Auction Buddy is turned on": r"""
ForeverArmouryDB = { parts = { sell = false, ledger = true } }
""" + START + r"""
eq(FA.PartOn("ledger"), false, "off with Auction Buddy, whatever the saved switch of an older copy says")
openHouse(); advance(3)
check(ForeverArmouryLedgerTab == nil and ForeverArmourySellTab == nil, "no tab of the addon's in the auction house")
slash("sell on"); advance(0.2)
eq(FA.PartOn("ledger"), true, "on with it")
check(ForeverArmourySellTab ~= nil and ForeverArmouryLedgerTab == nil, "and only Auction Buddy's tab is made")
""",
}

# A checkout has the Ledger whole.
CHECKOUT = {
"a checkout has the Ledger: its part, its command and its tab": START + r"""
eq(FA.LEDGER, true, "the Ledger is there")
local has = false
for _, p in ipairs(FA.PARTS) do has = has or p.key == "ledger" end
check(has, "among the parts")
eq(FA.Ledger.ChecksOn(), true, "its own checks are on")
openHouse(); advance(1)
check(ForeverArmouryLedgerTab ~= nil, "its tab is in the auction house")
slash("help"); check(allSaid():find("/fa ledger on|off", 1, true), "and /fa lists its command")
""",
}


def packaged(src):
    """A file as the packager leaves it: what is between the debug marks is a comment."""
    return src.replace("--@debug@", "--[==[@debug@").replace("--@end-debug@", "--@end-debug@]==]")


def run(body, pack=False):
    lua = runtime()
    lua.execute(read("test", "sell_harness.lua"))
    load = lua.eval("function(src, name) local f, e = loadstring(src, name); if not f then error(e) end; return f end")
    fa = lua.eval("{}")
    spine = read("ForeverArmoury.lua")
    if pack:
        assert packaged(spine) != spine, "ForeverArmoury.lua has no debug marks for the packager"
        spine = packaged(spine)
    load(spine, "ForeverArmoury.lua")("ForeverArmoury", fa)
    # the spine with the Ledger and this part: the other parts' files are not loaded, and what it asks of them is a no
    lua.execute("""
      local FA = ForeverArmoury
      FA.Talents = { Forget = function() end, Loaded = function() return false end, Committed = function() end, CommitFailed = function() end }
      FA.Legacy = { Loaded = function() return false end, Committed = function() end, CommitFailed = function() end, Repair = function() return 0, 0 end }
    """)
    for name in ("Ledger.lua", "LedgerUI.lua", "Sell.lua", "SellLook.lua", "Buddy.lua", "SellUI.lua"):
        load(read(name), name)("ForeverArmoury", fa)
    lua.execute(body)


class SellPart(unittest.TestCase):
    pass


def _case(body):
    return lambda self: run(body)


for _n, (_name, _body) in enumerate(SCENARIOS.items()):
    setattr(SellPart, "test_%02d_%s" % (_n, "".join(c if c.isalnum() else "_" for c in _name)[:70]), _case(_body))



class PackagedCopy(unittest.TestCase):
    pass


for _n, (_name, _body) in enumerate(PACKAGED.items()):
    setattr(PackagedCopy, "test_%02d_%s" % (_n, "".join(c if c.isalnum() else "_" for c in _name)[:70]), (lambda b: lambda self: run(b, True))(_body))
for _n, (_name, _body) in enumerate(CHECKOUT.items()):
    setattr(PackagedCopy, "test_checkout_%02d_%s" % (_n, "".join(c if c.isalnum() else "_" for c in _name)[:70]), _case(_body))

if __name__ == "__main__":
    unittest.main(verbosity=1)
