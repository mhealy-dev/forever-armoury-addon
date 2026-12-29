# Forever Armoury (addon)

Your [Forever Armoury](https://foreverarmoury.app) talent builds and Legacy plans in the game. Copy a build on the site (**Copy for addon**, in the calculator's build menu or the character's Talent builds picker), paste it into the addon, and the next talent of the build you follow lights up in the talent window. Copy a Legacy plan, and the perks still to buy sit beside the Legacy window.

The addon is made of parts, each with its own switch in its settings. The **level plan** and the **Legacy plans** are the first; BIS lists, macros and the UI layout may follow. **Sell** and **Fishing** are off until you turn them on. **Profession Cooldowns** lists every character's long cooldowns in one window.

## Install

Copy the folder into `World of Warcraft\_classic_beta_\Interface\AddOns\ForeverArmoury` (the folder's name has to be `ForeverArmoury`), or install it from CurseForge once it's listed there.

## Use

- `/fa` brings back the addon's panel beside the talent window (open the talent window yourself: an addon that opens it gets spells in the spell book blocked). The panel has your builds for this class, the one you follow marked, and its next talent named and lit in the trees. The builds are a section: the **Builds (N)** header opens and closes the list (closed, it names the build you follow; it opens by itself until you follow one, and the character keeps your choice). Click a build to follow it; the **x** beside it forgets it. With more than ten builds, the arrows under the list (or the mouse wheel over the panel) scroll it.
- While you follow a build, a strip of icons sits between the talent window and the panel (the Legacy window has the same strip, see [Legacy plans](#legacy-plans)): the build's talents in its order, an icon for each rank (`r/m` on a talent with ranks). The last points you took are faded with a green check; the next has a gold border and the game's glow, with **Now** under it when you can spend it, else its level; the ones coming show the level they're due at; a thin line sits between the next point and the ones coming; a **⋮** under the last says more follow. The icons sit in slots of one height (the row under each for its label included) that fill the strip from its top, so the whole build shows when it fits (850 px holds 12 slots at 44 px, the default size); when it doesn't, the **mouse wheel** over the strip moves it an icon a notch and the **arrows** at its ends a page, the slots, the **⋮** and the arrows staying where they are, and it comes back to the next talent when your points change. Hover an icon to light that talent in the tree (in blue, beside the next talent's glow) and to see its tooltip, level and rank. **Click the next icon** to take that point (staged and committed in one click, all or none, with no confirm for a single point); **shift-click** it to spend every point due, after Apply's confirm. The icon highlights, and its tooltip says "Click to take it", only when the click would work; otherwise the tooltip's last line says why (no point to spend, in combat, changes waiting in the talent window, or a build that's off its order). The settings page sets where the view starts (the taken points above the next, 3 to start, and the coming points kept in view, 5) and the icon size (34 to 56, 44 to start), for both strips.
- **Import** (or `/fa import`) opens the box to paste a code into. One paste can hold every build of a class, or several codes, and Legacy plan codes beside them.
- **Export** (or `/fa export`) puts the code for every build of your class in the box, to paste into the site's Import box. Each build keeps the game build it was imported from, so builds from different game builds come out as a code each, one per line; the site reads them all from one paste.
- **Apply** (or `/fa apply`) spends your unspent points as the build you follow says, in its order, after one confirm that names them. It's all or none: if the game refuses a point, or fails the commit, nothing is spent. The button says how many points it would spend, or why it can't (in combat, for one); it follows the fight as it starts and ends.
- **The FA button** at the top right of the talent window and the Legacy window, left of the window's close button, puts that window's panel (and its strip) away and brings it back; it is lit while the panel is out, and the choice is kept for the account. With the part off, a click turns it on. No command needed.
- `/fa legacy` opens the Legacy window with the Legacy plan's panel beside it (see [Legacy plans](#legacy-plans)).
- `/fa plan off` turns the level plan part off and `/fa legacy off` the Legacy plans; `/fa dock reset` puts the panels you dragged back beside their windows; `/fa options` opens the settings; `/fa debug` lists every talent by tree, row and column as the addon reads them, with each node's position, the grid each tree was sorted by, and any talent left out and why; `/fa debug nodes` prints every node of your talent trees as the game gives it (id, position, ranks, how many groups and entries, visibility, type) and the tree the addon put it in.

With the Legacy perk **Talented**, your first talent point comes earlier, a level for each rank; the addon reads your rank from the game (or, when the game won't say, from the build's own, which a `FAT3-` code carries) and moves the build's levels to match.

A build is kept for the account, so every character of its class can follow it. Pasting a build again that's the same name and points updates it in place; a build with the same name and other points is another build, so two Arms builds sit side by side.

### Swapping builds

Click another build in the panel to follow it. If your points fit it, Apply carries on with it. If you have points it doesn't, the panel names them and says what it takes:

- **Your other spec fits it** (with dual spec): activate that spec in the talent window, then Apply.
- **Otherwise**: reset your talents at a class trainer. When you accept the trainer's reset, the addon says how many points Apply will spend afterwards (a cancelled dialog says nothing); the reset and its cost stay the game's own dialog. Then open your talents and press Apply once.

## Legacy plans

WoW Forever's Legacy is account-wide: three perk trees (Professions, Adventure, Resourcefulness), 27 perks, and a seasonal cap on the points spent in all of them (16 now). On the site's Legacy tab, **Copy for addon** gives the plan as a `FAL1-` code; paste it into the import box and the plan is kept for the account (not a class), whichever character imports it. The strip and the panel beside the Legacy window (`LegacySystemFrame`, which loads when the game first opens it; `/fa legacy` opens it on its trees) show:

- **The strip**: while you follow a plan that can be bought, a strip of icons hangs on the window's right edge under its side tabs, with the panel against it. It is the talent window's strip (the same size and scroll settings, the same icons and states) for the plan's ranks in the order Apply buys them: tree by tree, by row, a perk's prerequisite full first and the points its tree wants spent before it. An icon for each rank (`r/m` on a perk with ranks); the ranks you have are faded with a green check; the next has a gold border and the game's glow, with **Now** under it when a Legacy point is available and the cap isn't spent, else **wait** (Legacy has no levels); the ones coming wear their tree's short name (**Prof**, **Adv**, **Res**). The icon and name are the game's own for the perk (its trait definition, read through the tree's config), else the site's icon and name.
- **Hover** an icon to light the perk in the window's tree (in blue, beside the next perk's glow) when that icon's tree is the one on show, and to see the game's tooltip for the perk with **Rank r of m**; for a perk of a tree that isn't on show it adds **In the Adventure tree** and lights nothing.
- **Click the next icon** to buy that one rank and commit its tree (`C_Traits.PurchaseRank`, then `C_Traits.CommitConfig` for the tree's config; no confirm for one rank, all or none, rolled back and said in chat if the game refuses or the commit fails). **Shift-click** it for Apply, with its confirm. If the next rank is in a tree the window isn't showing, the click first switches the window to that tree, the way its tree tabs do (the game's `Legacy.SelectTree` event, else the tree panel's `SelectTree`), and buys; where an addon can't switch it, the tooltip names the tab to open and the click does nothing. The icon highlights, and its tooltip says "Click to buy it", only when the click would work; otherwise the tooltip's last line says why (no Legacy point, the cap, in combat, changes waiting in the Legacy window, or that rank is being bought).
- **Plans (N)**: the account's, the one followed marked; click to follow, **x** to forget. The plans are a section: the **Plans (N)** header opens and closes the list (closed, it names the plan you follow; it opens by itself until you follow one, and the account keeps your choice). With more than five, the arrows (or the wheel) scroll. A plan from a client build other than the addon's has a red **!**, and no strip.
- **The followed plan**: each perk it wants with the ranks you have against the ranks it wants (green when done, gold for the next, red for one the plan can't buy as it stands, such as a perk with too few points in its tree before it, or one the game doesn't sell yet), the Legacy points available and how many of the cap are spent, and the next perk named. The next perk of each tree lights in the window's tree with the glow the talents have; the window shows one tree at a time, so the one on show lights.
- **Apply** buys what's next in an order the game takes: tree by tree, by row, a perk's prerequisite full first and the points its tree wants spent before it, one rank at a time through `C_Traits.PurchaseRank`, then `C_Traits.CommitConfig` for the tree. One confirm names the perks first. It's all or none **per tree** (each tree is a config of its own): a refused purchase or a failed commit rolls that tree back, says so, and leaves the trees that went through. It stops at the points you have and the cap, and it never takes points back (ranks you have that the plan doesn't want are counted and left). It won't start in combat or while the Legacy window has changes of its own waiting, and the button says how many ranks it would buy, or why it can't.
- **Import** opens the shared box; **Export** puts the account's plans in it as `FAL1-` codes, one line for each client build.

```
FAL1-71427-Gatherer%27s%20Path-150000000051000000030001000
FAL <version> - <build> - <name> - <ranks> { . <name> - <ranks> }
```

`LegacyCode.lua` reads and writes it, `Legacy.lua` keeps the plans and buys them, `LegacyUI.lua` is the panel. The build is the client build the perks' order is from (`71427` of `1.60.1.71427`); the name is a build's, percent-encoded and cut to 40 characters; the ranks are 27 characters of base 36, one a perk, in the order of `Legacy.PERKS`, which is the site's (`public/data/legacy.js`): Professions, Adventure, Resourcefulness, nine perks each. `Legacy.lua` carries the 27 perks' node ids, tree, most ranks, row and column, prerequisite and points needed, copied by hand from the site's data for build 1.60.1.71427. The site's build moves with every refresh of the game's data while the perks stay as they are, so `Legacy.SAME` lists every build that had this same table (70425 to 71427), and a code from any of them is the same plan. **A code from a build not in that list is kept and shown, and never bought**: a perk that moves between builds changes what a place in the ranks means, and the addon can't know where. When the site's build moves, compare its table with the addon's and add the build to the list. A rank past what its perk takes is refused on import, for a code from a build the addon knows.

## Ledger

`/fa ledger` opens the Ledger: the account's gold and trades, written down as they happen, for every character. Drag its top bar to move it, its bottom right corner to resize it, and the slider in the bar to fade it. The words in the bar are its controls: the pages (Overview, Gold, Trades, Auctions, Reports), the character (a click drops a list: all of them, or one), and the stretch of days: 1, 7, 30 or 90 days, all time, or Custom, whose first and last day are set with the arrows beside it or the mouse wheel over a day (Shift moves a week).

- **Overview**: modules in a grid four slots across. It starts with gold on hand, net gold with "more than last week" (or the day before, last month, the last 3 months, or the days before custom days), gross gold, expenses, where gold came from, where it went, and gold by character. **Customize** shows each module's outline: Remove takes one off, dragging one onto another puts it in that one's place, and dragging its gold corner sets how many slots it fills (up to 4 by 4). "Add a module" under the grid lists the rest, a click each: latest gold, latest trades, the auction figures, and every saved report. Reset puts the Overview back as it started.
- **Gold**: every change of gold, newest first, with what it was, when, and whose.
- **Trades**: each trade with the items given and got, an enchant cast in the trade with the item it went on, and the gold.
- **Auctions**: Summary (gold earned, how many in ten sold, deposits paid, the share of checks that found you undercut, and Your items: what happened to each item's auctions, its price trend, undercut share, deposits and gold), Sales (every auction that ended), and Items (each item's record, price trend and undercut share).
- **Reports**: one measure added up by one grouping. The measures cover all gold (net gold, gross gold, expenses) and auctions (gold from auctions, auctions sold, auctions posted, share sold, deposits paid); the groupings are kind (gold), item (auctions), character, day of the week and week. "Show" and "By" each drop a list to pick from. The box beside them is the report's name: type one and press Enter to save the report under it, or to rename one already saved. Save keeps the report under the name it has, Remove takes it out, and a click on a saved report shows it. Four are saved to start with.

Your items is yours to arrange. **Columns** opens a short list: click a column to show or hide it (What happened, Auctions, Price trend, Undercut, Deposits, Earned, Usual price, Up now, Expired, Cancelled; up to eight beside the item), and Reset puts the first six back. Click a heading to sort by it, highest first; click it again to turn the order round. The words above the table narrow it: All, Selling well (3 in 4 or more sold), Selling slowly, Not selling (under 45 in 100), Undercut (undercut on half its checks or more).

The game says that a character's money changed, not why. The Ledger names the change from what is going on: a quest handed in, a trade done, a repair, or the open window (vendor, trainer, flight map, mailbox, auction house). Gold taken from an auction's letter is written as that item sold. Looted coins are one line a day for each character. Gold mailed between the account's characters is listed but is neither earned nor spent; only its postage is. A character is known once it has logged in with the Ledger on, and gold it was sent before that is corrected then. What fits nothing is "Other". Nothing is written while the part is off (`/fa ledger off`), and nothing from before the addon was installed.

Auctions are read from the game's list of your auctions, which it only gives while the auction house is open. One not seen before was posted; one the game marks sold was sold; one that has gone from the list was sold if its time wasn't up, and has run out if it was (a sale's letter corrects that). A cancel is written as the game announces it. The deposit is the gold that leaves as you post.

Undercut and price trend come from searches: whenever the auction house shows prices for an item (yours as you post, or any you look up), the lowest price that isn't yours is kept as that day's price and counted as one check of your auctions of that item. Another seller at your price counts as undercut too. An item with versions ("of the Owl") is checked against its own version, and the lowest price of its other versions is kept beside it. While the auction house is open the Ledger also asks the price of each item you have up itself: one search every 3 seconds, and each item again after 5 minutes. `/fa ledger checks off` stops that; then an item you never look at has no checks and no trend.

The auction house window has a **Ledger** tab after its own (Buy, Sell, Auctions): your auctions as they stand right now. Across the top: how many are up and what they ask, how many are undercut, the gold on its way to your mailbox from the sales the game lists (its Incoming Amount rows), less the auction house's cut as your last sale letter stated it (5% until one has) and with each sale's share of its deposit back, and how many end within 2 hours. Under that, each auction with your price, the lowest other price, its 7-day trend, its standing (Cheapest, Undercut by so much, Matched, Other version so much less, or Not checked yet) and the time it has left, the soonest to end first. The tab is arranged the same way as Your items: **Columns** lists the table's columns (your price, lowest other, other versions, 7-day trend, standing, time left, asking in all, deposit, undercut share, checks), **Sections** the figures across the top (also deposits at stake, earned and time undercut over 30 days) and a list of price movers under the table; a heading clicked sorts, and All, Undercut, Other versions, Cheapest and Ending soon narrow the table. "Open the Ledger window" brings up the full Ledger. The tab lays its page over the window and leaves the game's own frames as they are; a click on one of the game's tabs puts it away.

A price trend is drawn as well as said: a small line beside the words in the Price trend column of Your items and of the auction house tab (when the column has room for it; with eight columns the words stand alone), and a larger chart on each item's page. A price is placed across by the day it was seen, so days with no check leave a straight stretch.

Two more things to add from Customize and Columns. The Overview's **Net gold each day** module is a calendar: a square a day, a week a row from Monday, gold for a day that made money and red for one that cost more than it made, stronger the more it was. It covers the stretch the window is on, 30 days at most. Your items has a **Worth knowing** column: one sentence an item, from what the Ledger has seen of its auctions (a price it has not sold over, the day it sells best when posted, undercut most of the time, nearly always sells, expires more often than it sells), or a dash when there is too little to say.

**Rules**, beside Columns on Your items, narrows the table by rules of your own: pick a figure (share sold, auctions, price trend, undercut, deposits, earned, usual price, up now, expired, cancelled), over or under, type an amount and Add rule. Gold is typed in gold and shares in percent. An item is kept when it fits every rule (six at most); a click on a rule takes it out.

On the auction house tab, a click on one of your auctions opens a few lines about it under the table: its lowest price over the last 7 days as a chart, how the item has sold over the last 30 days, what is worth knowing, and a word that opens the Ledger window on the items' pages. A second click puts them away. Not yet tried in the game.

## Size

**Size**, in the settings (`/fa options`) or `/fa size 120`, draws the Ledger window and the addon's auction house pages (Ledger and Auction Buddy) bigger or smaller, text and all, from 80% to 150%. The pages stay inside the auction house window: bigger, they hold fewer rows and scroll sooner.

## Auction Buddy

Auction Buddy is a part that is off until you turn it on: `/fa sell on` (or `/fa auction on`), or its switch in the settings. On, the auction house window has an **Auction Buddy** tab after its own and the Ledger's. It prices what is in your bags against the cheapest auction and posts it, one auction a click. The game takes a post, and a cancel, only from a click or a key press of your own, so no addon can post a whole list at once.

The words along the tab's top turn its pages. The first, **Sell & Cancel**, has two lists, one over the other and each the window's whole width: what is in your bags to post, under a green band, and under it the auctions you have up, under a red one, each with its own headings and scroll bar. Each band carries its list's buttons at its right end: **Skip** and **Post** on the green, **Skip** and **Cancel** on the red. A click on a band folds its list away, so the other has the whole height, and another click opens it again; the fold is kept. Your gold is at the top left, by the tabs.

In the round frame at the window's top left, where the auctioneer's portrait is, stands the Buddy, a stick figure with a gavel. He carries each thing you post across and knocks it down, throws back what you cancel, looks through a spyglass while prices are checked, and makes ready when the pointer is on Post or Cancel. Left alone he has habits (he flips a coin, polishes or juggles the gavel, stretches) and he dances; he looks at the pointer and waves when it comes close, and a click on him starts a dance. With nothing left to post or cancel he dances once and sits down on his ledge.

**The upper list** holds what your bags hold that can be sold, less what your filters leave out. No price is asked for until you click **Check prices**, at the right of the bar under the lists. The one button checks both lists: first it asks the house for the price of each item in your bags, then it checks the price of every auction you have up (the game answers one search at a time, about two a second); till then the items show as not checked. A price is the visit's: one checked more than 15 minutes ago, or before the auction house was last shut, is not posted under or cancelled for until it is checked again. Each row shows how many go up, the lowest price of somebody else's, your price, the deposit, and why: "1c under lowest", "Matches yours", "Held: lowest under your floor". **Post**, on the green band, puts up the next. **Skip**, beside it, passes over the item Post would act on until you leave the game or reload (an item's own menu has it too, and **Stop skipping** at the top brings everything back); the Skip on the red band passes over the auction Cancel would take down. An item's price history is the base item's, whatever its version: an "of the Champion" nobody is selling goes up at what the item's other versions go for. An item nobody is selling and with no price history goes up at the price the game's own Sell page suggests, what a vendor pays and half as much again, up to the next whole silver; the price rule can hold such items instead. While the bags' prices are being checked, Post and Cancel are held and say so. Once they are in, Post works while the auctions are still being checked: the pointer on Post, or a press of it, holds that check back for a couple of seconds so the post can go between two searches (the game takes no post while a search is out; a press that finds one out is not taken, and the next is). Cancel is held until the auctions' check is done. **Post key**, on the Keys page, puts Post on Shift + mouse wheel (up or down, a notch an auction, the wheel alone still scrolling the list), on the wheel alone (Shift then scrolls the list), or on a key you press. The key is Post's only while the page is up; it does what it always did the moment you leave. A press or a notch that can't post says why in chat (prices not checked yet, a scan running, nothing ready, the auction house busy). A macro of `/click ForeverArmourySellPost` clicks the button too. A click on an item's row posts that item, whichever Post would take next; a right-click, or a click on one that can't be posted, gives its list, Never sell and Skip. In the lower list a click on an undercut auction's row cancels that one.

The price rule's **Stop posting after** line gives up on what doesn't sell: what has run out unsold that many times is held ("Held: unsold 3 times") and posted no more. Gear is counted a piece at a time: of twenty like pairs of trousers, each is posted until it has itself come back unsold that often, the ones that have are left in your bags while the others still go up (one at a time once some are spent), and a new pair starts at nothing. What is sold by the piece (ore, herbs, cloth) is counted by the item, since one of it last sold. An auction you cancelled is not counted, only one that ran its time; **Forget N unsold runs** in the item's menu starts the count again. It is counted from the addon's record of the character's auctions and of the pieces it put up, kept while Auction Buddy is on; pieces put up before this was added start at nothing.

**The lower list** holds every auction you have up, from the Ledger's checks of their prices (the Ledger part must be on): the lowest price of somebody else's, your price, **Undercut** (Yes or No), and **Ahead**: how many of other sellers' items sell before yours, those under your price and those at your price put up after it. Ahead is known once the item's own search has been answered, and is a dash till then. A click on a heading sorts the list by it; Ahead puts the most first. **Cancel** takes down the next one that posting again would get a price for (another character of your account being cheaper does not count as undercut; a seller at your exact price counts as undercutting you when they posted after you, or when theirs is listed ahead of yours and so sells first); one where the lowest is under your floor is left up. **Cancel key**, on the Keys page, puts that on Ctrl + mouse wheel or a key of your choosing. A macro of `/click ForeverArmourySellCancel` clicks the button too. While the Post tab is up the Ledger's own checks wait, since the game takes no post while a search is out. Weapons and armour are scanned like anything else, each against its own version ("of Spirit" against "of Spirit"). **Check prices** checks the price of every auction you have up now, after it has priced the bags, instead of waiting for the Ledger's own check every few minutes. One search answers for every stack of an item; each waits for its answer, and one the game drops is asked again, up to three times. An auction that never got an answer keeps its question mark. Cancelled items come back to your bags or mailbox as the game sends them, and then show in the upper list.

**Price rule** is where prices come from:

- **Undercut by** 1 copper, an amount, a share of the lowest price, or nothing: **match the lowest**, which posts at the lowest price itself. Posted after it, yours is the one sold first.
- **Never below** a floor: a set price, the vendor's price plus a share, or a share of the item's usual price. When the lowest is under it, the item is held, or posted at the floor, or at its usual price.
- **Nobody else is selling**: a share of its usual price, or a set price.
- **Your other characters** are matched, or undercut like anyone else. This character's own auctions are always matched.
- **Pass over the first** few for sale, so a single cheap auction put up as bait doesn't set your price.
- **Duration**, how many to **keep in your bags**, and the most of an item to **have up** at once. Your auctions of it that are already up count: with the most set to 1 and one up, the rest in your bags are not posted, and their row says so.
- **Ask first** when a price is under a share of the item's usual price (half, unless you change it): the first click on Post only says yes.

An item's usual price is the middle one of the lowest prices seen each day over the last 14 days, from the Ledger's price history. Nothing is ever posted at or under what a vendor pays. Money is typed as `1g 20s 5c`; a bare number is gold.

Things that stack are sold by the piece at one price each, as this auction house sells them, so there are no stack sizes to set.

Under the price rule is the **cancel rule**: when an auction of yours that is undercut is offered for cancelling. Only when: more than so many of other sellers' items are ahead of it, the lowest is under yours by more than a share or an amount, and whether a seller at your price who posted after you counts. Never when: its deposit is over a share of its price, it has under 30 minutes or 2 hours left, the lowest is under your floor, another character of yours sells the item, it is your last one up, or its price is under an amount. And an auction that is the cheapest can be offered too when the cheaper sellers are gone and it would get a set share more posted again. An auction the rule leaves up stays in the list and reads **Left up**, with why under the pointer. As it comes, the rule cancels whatever is undercut. A list's rule can set any of these for itself. Its last line, **Cancel it with under**, is for an auction about to run out: with under 30 minutes or 2 hours left it is offered for cancelling whether it is undercut or not, to go up afresh from your bags. The never-whens hold for it too, but for the one about its time left.

**Lists** are groups of items with a price rule of their own: name one at the bottom of the page, put items in it from the left list, and open its rule. What a list's rule doesn't set comes from the main rule. Once you have a list, the first page has a choice by its Item heading: **All**, each list, and **No list**. Click one and the page shows only that list: only its prices are checked, and Post and Cancel act only on it. **Sell only this list** on the Lists page does the same.

**Filters** is what is left out of the Sell page: junk (poor quality items, which are sold unless you leave them out; they stand under the rest and are posted last), gear in an equipment set, whole kinds of item, your own rules ("Worth each under 50s", "How many you have under 5"), and **Never sell**, for every character or this one. Alt-click an item in your bags while the tab is open to never sell it, or to offer it again.

**Share** turns your rules and lists into a Sell code, a line of text starting `FAS1`, to send to anyone with the addon. Click **Everything** (your main price rule, your lists and your own Filters rules) or one list; its code appears in the box at the bottom, picked out to copy with Ctrl+C. To take somebody's, paste their code into the same box: the page lists what it holds, and you choose to take its lists and rules and keep your main price rule, or to take all of it. A list of a name you already have goes into yours: its items join it and its rule takes the place of yours. Never sell is never in a code.

| Command | |
|---|---|
| `/fa sell on` / `off` | the whole part |
| `/fa sell check` | ask the price of everything in the list |
| `/fa sell never [item]` | never offer an item, or offer it again |

## Fishing

Fishing is a part that is off until you turn it on: `/fa fishing on`, or its switch in the settings. Off, it makes nothing, hears nothing and binds no key. `/fa fishing off` puts it away again: the key is yours, the game's settings are as you had them, and nothing is counted.

**The key.** Click **Set key** in the fishing window and press the key or combination to use. With a fishing pole on and out of a fight, each press does one thing, the first that applies:

1. Line is out: picks up the bobber.
2. No Well Fed buff: eats fishing food. The key waits while you eat, until Well Fed comes, so a press can't interrupt it. If you stand up or move before then, the next press eats again.
3. Pole has no lure: puts a lure on. It comes after the meal, so none of the lure's 5 minutes go on eating.
4. Otherwise: casts.

Every action takes a key press of your own; the part only decides what the next press does. No key is bound until you choose one. If another addon has one-key fishing on the same key (Forever Angler: `/angler off`), turn that off.

**The window** is drawn as water and shows with a fishing pole on (`/fa fishing` brings it up without one). In the sky: what the catch is worth, gold an hour and the session's clock; the sun is the lure, setting as it wears off; on the right, what the key does next. An angler on the jetty does what your line does: stands idle, puts a lure on, sits down to eat, casts, waits, and reels in what you caught. The first catch ever of a kind, and one worth more than any before, he holds up for a moment. The Darkwood, Big Iron and Arcanite poles and Nat Pagle's Extreme Angler have their own look in his hands, after their icons. While you wear a hat or boots that add to Fishing, he does too, here and at the campfire. With Cookie's Stirring Rod equipped, that is the stick he holds at the fire and stirs the pan with. Under water: a line a kind with its count and worth, the best earner at the top, the fish swimming beside it. Hover any of it for more (your skill and what adds to it, food, Luremaster, fish that got away). Click the sun to take lures out of the key or put them back. Right-click for everything else: stop, reset, food, gear, sounds, Cooking, the log, the key, Mini. Mini is a small round porthole of the same.

**The classic window**, the one before it, is still there: `/fa fishing look classic`, and `/fa fishing look waterline` to come back. It shows with a fishing pole on:

- The session's timer with Stop and Reset. The first cast starts it.
- **Lure** and **Food** buttons with the lure's and the food buff's countdowns: click one to take that step out of the key (grey, "off") or back in. A lure or food you chose is kept through off and on. A sound plays when a lure or a meal starts and another when it is done.
- Your Fishing skill with what gear, the lure, and food and buffs add.
- Caught, Got away and Per hour.
- The session's value and value per hour (priced as under **Value** below).
- Total caught: everything the line brought in, clams and crates included. What is inside them counts toward the value, not the total, and an unopened one adds nothing to the value.
- One icon per kind of catch with the session's count, and a list of totals with what all of each kind fetch on the right (the auction price; grey: the vendor's; "to open" for a clam or crate). A locked chest is worth its auction price if it has one; otherwise it says "locked", adds nothing and is noted on the Total caught line, since it has to be unlocked, often on another character.
- Every line has its width: text that doesn't fit ends in "..." instead of running past the edge.

**Log.** Every cast goes into the fishing log: one line a day, place (zone and subzone) and Fishing skill, with its casts, the fish that got away and what the catch was worth. The skill is what you fished at: your own plus the pole and gear, the lure, and food or buffs, so when a lure runs out mid-day the casts after it are a line of their own. Reset clears the session, never the log; a year of it is kept. The window's **Log** button shows the last 16 lines beside the window (hover a line for the skill's parts and the items with no auction price, marked *); `/fa fishing log [n]` says the last n in the chat. A change on the server shows as a step between two days at the same place and skill.

**Value.** The catch is priced by your own auction house searches first (the Ledger part's prices: the middle of the last 14 days' lowest), then Auctionator's, then the vendor's. Items priced at the vendor's are counted in "no AH price".

**Minimap icon.** Click it for the addon's tools: talent builds, Legacy plan, Ledger, Fishing Buddy, Cooking Buddy, Profession Cooldowns and the settings. Hover it for every character's long cooldowns (see [Profession Cooldowns](#profession-cooldowns)). The menu is as wide as its longest line. An open Ledger, Fishing or Cooking window is marked and a click puts it away; a part that is off is grey and a click turns it on. Right-click the icon for the tool used last. Drag it round the minimap; `/fa minimap` or the settings hide it. The Fishing and Cooking windows have an X in the top right corner, brighter with the mouse on the window, and each closes by itself. The button beside the X makes the window Mini; on Mini it is in the top left corner and brings the window back. Fishing and Cooking each keep their own size.

**Cooking Buddy.** Right-click the window and choose Cooking, or `/fa fishing cook`: the angler at a campfire, with the catch on skewers, a kind each, browning as it is cooked. In the sky: what the catch is worth with what pays cooked (Master Chef's extra dishes counted at its chance), how much of that the cooking adds, and the time left. A kind that sells for more raw is grey.

- Each line starts with the icon of the dish. A gold frame and a glow mean a click starts something: on a line it cooks all of that kind, on the icon in the sky (on Mini, in the sand) it does the next step. Anywhere else the window is there to be dragged.
- At a vendor who sells what a line is short of, the next step is **Buy**: one click buys all the top line still needs, the next one goes on with the line under it, and a click on a line buys for that line. Lines that share a spice are counted together. It buys in the vendor's bundles, so a few may be left over, and no more than you can pay for.
- Click a fish to cook all of that kind you have, as far as the materials go. At the right is what a kind fetches cooked. It is in red when the fish fetches more raw, the redder the more is lost. A kind is faint until you have all it needs, and what it is short of is at the end of its skewer; hover it for the dish and its ingredients, have and need, and hover the worth for all that is still needed.
- With the pole off the window stays up while there is something to cook, and the fishing key does the next thing: makes a Basic Campfire Kit from Simple Wood if you have no kit, lights the fire (then click the ground beside you), places the oven, and cooks what pays best. What is worth more raw is left out; **Cook everything** in the right-click menu takes it in, for buying at a vendor too. Close it from its menu to have the key back. The key lights no fire in an inn or a city.
- Dishes like Lobster Stew and Grilled Squid are cooked at an Iron Oven, an item placed beside a campfire. With one in your bags it goes down after the fire, and stands by it in the window. A kind that wants one you don't have says so, and the key leaves it for the ones it can cook.
- What else the bags hold is there too, fish from another day and meat: anything a recipe of yours is made of, spices, drinks and herbs aside. The session's catch comes first, for the key as well. By itself the window stays up only for the catch, or a kind you clicked; open it from the minimap icon to cook from the bags.
- A fish you have no recipe for hangs at the bottom, faint, at most three kinds. Hover it for the dish, its ingredients, the Cooking skill the recipe takes, what it costs and who sells or teaches it: your side's sellers, the ones in your zone first. A recipe learned counts at once.
- While the game's Cooking page is open the window stands beside it, pole or no pole, at the page's left when the right has no room. Drag it and it keeps that place by the page; let go near its first place and it snaps back. Its X closes it until the page is opened again; "On the Cooking page" in the menu turns this off.
- The addon reads your recipes when the game's Cooking window is open, so open that once. Each cook takes a click or a key press of your own.

With `/fa fishing look classic` Cooking is the plain window from before:

**Cooking, classic.** The window's **Cook** button opens the Cooking window (first beside the Fishing window; drag it anywhere and it stays there, close it with its X). It is slim: your Master Chef rank and its chance of an extra dish (from the Legacy tree and the perk's own tooltip), then one line for each kind of fish you can cook: its icon, the dishes to expect (Master Chef's extras counted at its chance) and what they fetch, in short gold (56.5g). Green: cooking pays; red: it sells for more raw; grey: the dish has no auction price yet. Hover a line for the dish and the raw price. At the bottom, just two things: the catch's worth (~56.5g) cooking what pays and selling the rest raw, and the time to cook it with the fastest cooking gear you have (worn or in your bags, read from its tooltip, such as a stirring rod). Hover it for the raw total, the number of cooks, the gear and gold an hour with the cooking time counted. Each kind is cooked by your recipe that makes the most of it, the recipe's other reagents taken off at their price. Your recipes and their cook times are read when you open your Cooking window, so open it once; a cook you make times that recipe for real.

**Luremaster.** Under the skill, the window shows your Luremaster rank and its chance of an extra fish with a lure on, and how often this session's catches with a lure on actually brought in two or more fish in all.

**Mini.** The window's **Mini** button (or `/fa fishing mini`) swaps the window for one icon of what the key does next: the lure or the food it will use, the Fishing icon to cast, the same with a green border when the bobber is out, the food greyed while you eat. The key is under it. Drag it to move it; right-click it for the full window. The choice is kept.

**Fishing gear.** When the pole goes on, anything in your bags that adds more Fishing than what you wear in the same place goes on with it: a hat, boots, gloves with a Fishing enchant. The bonus is read from each item's tooltip, enchant included. What you wore is put back when the pole comes off. The changes are made one at a time, and in a fight they wait until it ends. **Gear** in the window puts the pole and the rest on, or, with them on, puts your own gear back.

| Command | |
|---|---|
| `/fa fishing` | the window |
| `/fa fishing on` / `off` | the whole part |
| `/fa fishing key G` | change the key; `key on` / `key off` for the key alone |
| `/fa fishing lure auto` / `off` / `[item]` | which lure goes on |
| `/fa fishing food auto` / `off` / `[item]` | which food is eaten |
| `/fa fishing gear` / `gear back` | fishing gear on now / your own gear back |
| `/fa fishing gear on` / `off` | the fishing gear goes on with the pole |
| `/fa fishing gear list` | what the part sees as fishing gear, to tell why something doesn't go on |
| `/fa fishing gloves auto` / `off` / `[item]` | which gloves count as fishing gloves |
| `/fa fishing loot on` / `off` | loot the catch by itself |
| `/fa fishing sound on` / `off` / `test` | sounds for lures and meals |
| `/fa fishing sound start <name>` / `done <name>` | pick them: bag, click, ping, coin, quest, auction, ready |
| `/fa fishing splash on` / `off` | (or the speaker button by the window's title) with a pole on (on by default): the bobber is heard while the game is in the background, and music, ambience, voices, emotes and pets go quiet; your settings come back when the pole comes off |
| `/fa fishing splash volume <0-100>` / `off` | the master volume while a pole is on (off: left as you set it) |
| `/fa fishing line on` / `off` | (or right-click the speaker button) a sound while your line is out (on by default), quiet when it comes in, so you know by ear whether you are fishing. It uses the voices' channel: with a pole on, its volume is this sound's, and yours comes back when the pole comes off |
| `/fa fishing line reel` / `lake` / `stream` / `river` / `sea` | which sound: the soft clicks of a fly reel ([recorded](https://freesound.org/people/paulprit/packs/28410/) by paulprit, CC0), about once a second with a pause now and then, or one of the game's own water sounds (the lake is the quietest); a few seconds of it play as you pick |
| `/fa fishing line volume <0-100>` | how loud, next to the splash (50 to start with) |
| `/fa fishing log [n]` | the last n lines of the fishing log (10 if not said): day, place, skill and its parts, casts, got away, worth |
| `/fa fishing mini` / `mini on` / `off` | just one icon: what the key does next (food, lure, cast, bobber); right-click it for the full window (also the window's Mini button) |
| `/fa fishing hide` | the window away |
| `/fa fishing look waterline` / `classic` | which window |
| `/fa fishing cook` | the Cooking window |
| `/fa fishing start` / `stop` / `reset` | the session |
| `/fa fishing add <how many> <item>` | add to the session's catch (under 0 takes away) |

The part began as an addon of its own, ForeverArmoury Fishing. While that addon is loaded the part stays idle, so the two don't both take the key, and its settings and session are copied at each login: turn that addon off in the AddOns list and the part carries on from them.

Not yet tried in the game as a part of this addon.

## Profession Guide

A part that is off until you turn it on: `/fa prof on`, or the settings. It follows a route for each of your professions, primary and secondary, and takes what is in your bags and bank off every list.

- **At a profession trainer** the recipes on your route carry a gold mark in the trainer's list: bright for one to learn now, faint for one that comes at a later skill. A window at the trainer's side names them with their cost, and Learn teaches the ones you can afford.
- **At a vendor** a window at the vendor's side lists the supplies sold there that your route still needs, with how many the stretch uses and how many you hold. Buy what's missing buys them in the vendor's bundles. A pattern sold there for a recipe on your route is named with the skills it is crafted over, and bought in a click; one the route only names as an alternative is named and left to you.
- **At the profession window** a window at its side says what to craft now, how many and to what skill, what you hold the materials for, a Craft button, the steps after it and how each recipe is come by, and what is still to get. Send to Auctionator makes a shopping list of what no vendor sells (without Auctionator it gives the list as text to import).
- **In a form the game won't craft in** (a druid's shapes, a shaman's Ghost Wolf) Craft leaves the form first, in the same click. Leaving a form is the game's to do, so while the mouse is on Craft one of the game's secure buttons lies over it and runs `/cancelform` before the craft. Cooking Buddy's key and its click on a dish do the same. Not in a fight; a priest's Shadowform and a rogue's Stealth are left alone; the game's own Create button can't be changed.
- **The next rank is a step of the route**, said in words: "Go to Daryl Stack in Tarren Mill, Hillsbrad Foothills and learn Artisan Tailoring." It names the nearest who gives it to your side (a trainer, a book's seller, a quest's giver), and the level or skill it waits for. It stands before the first step that needs it, and first of all once your skill has stopped.
- **At a trainer or a vendor with the profession window open** there is one window, not two: the trainer's or vendor's rows, with their buttons, stand at the top of the route, which goes beside whichever window is outermost. Put the route away by its X and the trainer's or vendor's own window comes back, on the side away from the profession window.
- **Professions** (`/fa prof`, or the minimap icon) is a window with the next step of every profession, gathering ones and Fishing included: what to gather and where.
- A line in chat says when a rank is about to stop your skill, with the level, cost and where to learn it, and what comes next on the route as a step ends.

Craft makes the step's recipe from what is in your bags and ends where your skill should stop: the step's end, your rank's cap, or the skill you set with Up to. Where the game lets an addon stop a repeated craft it makes the crafts to expect and stops as the skill gets there, with a line in chat; where it doesn't, it makes no more than the points still to go, so nothing is made past the end and a second click carries on. An enchant, which wants an item to go on, is left to you.

Way to the trainer, Way to a vendor and Way to the seller mark the nearest one on your map (TomTom's arrow when TomTom is installed, else the game's own pin, followed on the screen) and say in chat who, where and how far: the trainer of your next rank when your skill is about to stop, the vendor selling the most of what your stretch is still short of, the seller of a pattern on your route. `/fa prof trainer tailoring` and `/fa prof vendor tailoring` do the same from anywhere. The spots are the site's map's: nearly every trainer and a vendor for every supply, but only some two thirds of the pattern sellers; one without a spot is named with its zone and has no button.

Next step, to your rank's cap, or to 300: the three choices on the windows (and `/fa prof step`, `rank`, `all`) set how far ahead the lists of materials look. Up to, with a box to type a skill into, is a stop of your own for that one profession: 230 Tailoring, 275 Alchemy (`/fa prof tailoring 230`; `/fa prof tailoring clear` takes it away). Its lists then look no further, and a vendor's patterns for recipes past it are left out. A material your profession makes itself (a bolt, a bar) is counted as what it is made from, unless you hold it.

A material the profession makes for its own later steps and gets no skill from (a bolt of cloth) is never on the list to get: its cloth is. How many of it are still to make, as far as the lists look and after the ones held, stands under the step you are on as **To make for later steps**, with a **Make** button for as many as the bags' materials allow.

The next rank is a step of the route: who to go to and what to learn there, with **Way to the trainer**. At a trainer who has it, that button is **Learn** with the cost beside it. The game teaches only at a trainer, so there is no learning it from afar.

A vendor's buying has a choice of its own, on the vendor's rows: as the route, next step, to the cap, or to 300 (and `/fa prof buy route`, `step`, `rank`, `all`). As the route, it buys for as far as the route's lists look, a skill of your own to stop at included; the others buy for further or nearer without changing the route, so supplies can be bought to the cap while the route stops at 230.

Which recipe to craft over which skills follows the WoW Forever guides of [wow-professions.com](https://www.wow-professions.com/forever/), with thanks. The reagents, the skills a recipe is learned at and fades, the trainers, the sellers and the prices are the game's, and how many to craft is worked out from the game's chance of a skill-up, so it holds from any skill. Where a guide and the game's data disagree the game's is used; `tools/profguide/<profession>.json` has each route with notes on where.

Which recipes you know is read from each profession's own window: until you have opened it once with the part on, a pattern that may be known already is named at the vendor and not bought for you. Patterns are offered as far as your lists look, and for the step that begins where they end. Two professions that share a supply (a thread, a vial, a cloth) share what you hold of it: the first in the guide's order takes its part, the next what is left. Recipes and trainers' lists are matched by their English names, so on a client in another language the trainer marks, the Craft button and the pattern checks don't work; the part says so in chat when it is turned on there.

Not in it: marks in the profession window's own recipe list, which trainer teaches which recipe (the game's data doesn't say), and prices from the auction house.

## Profession Cooldowns

`/fa cooldowns`, or **Profession Cooldowns** in the minimap icon's menu, opens one window with the long cooldowns of every character of the account: a line each with its icon and name, whose it is in the class's colour, and **Ready** or the time left. The ready ones come first, then the soonest. Drag the window anywhere; the mouse wheel scrolls a list of more than 14 lines; Escape or its X closes it. Hover a line for the day and hour it is ready and how long the cooldown is. Hovering the minimap icon lists the first ten without opening anything, and the menu's Profession Cooldowns line says how many are ready.

What is listed:

- **Profession recipes with a cooldown of an hour or more**, from the client's own tables (`Data/Cooldowns.lua`): the transmutes (23 hours; Arcanite and Legionite 47), Mooncloth (95 hours), Refined Scale of Onyxia and the two hour-long transmutes. Only a spell that makes an item counts as a recipe. The transmutes share one cooldown in the game, so they are one line, named by the transmute that was made: **Transmute: Arcanite**. The game doesn't say which it was, so the addon hears the cast; for a cooldown that began before it could, the line is named by the only transmute of that length the character knows, and is plain **Transmute** when two are that long or none has been made.
- **Dedicated Study** (23 hours), the point of skill a day in your lowest profession: a spell of no one profession, listed by name in `tools/cooldowns.py` with the cooldown the tables give it.
- **Items**: the ones the same tables give a cooldown of three hours or more (Salt Shaker, Snowmaster 9000, Elune's Lantern, the transporters, Key to the Kingdom), and any other item you carry or wear that the game shows cooling for three hours or more.

A character is read when you log in on it, and again as its cooldowns change; nothing is read in a fight. A recipe gets its line once the game says the character knows it, once its profession window has been open, or once it is used; from then on it stays, Ready or counting down. An item gets its line once it is carried, and loses it when it is no longer carried and its cooldown is over (one put in the bank while cooling keeps its line until then). A recipe's line stays once seen: the game has no sure word that a character lost it, so switch it off or hide it. A cooldown is kept as the moment it ends by the server's clock, so it reads the same on every character and after the game is closed. The game saying nothing about a cooldown (as it does for a moment at login) takes nothing away: a line is only moved by the game showing the cooldown running.

**Choose**, in the window's head, turns it into the list of every cooldown any character has; click one to switch it off for every character (a recipe you never make), click it again to show it, and **Done** goes back. A cooldown that is off is still written down, so it is right when it is shown again. **Right-click a line** to hide it for that one character (the shared transmute line hides every transmute of it there, one learned later too); the Choose list's last line shows those again. The window's foot says how many are not shown, and `/fa cooldowns showall` brings everything back.

| Command | |
|---|---|
| `/fa cooldowns` | the window (`/fa cd` too) |
| `/fa cooldowns on` / `off` | the whole part; off, nothing is heard or written down |
| `/fa cooldowns list` | the same list in the chat |
| `/fa cooldowns showall` | everything hidden or switched off, shown again |
| `/fa cooldowns forget <character>` | a character taken out (one you deleted); it comes back if you log in on it. A name two realms have needs its realm: `Name-Realm` |

The list of recipes and items is written by `tools/cooldowns.py` from the tables the site's refresh leaves in its `tools/wago/<build>/`; run it again when the game's build moves:

```
python -I tools/cooldowns.py --site PATH      # PATH: a checkout of forever-armoury
```

Not yet tried in the game: that `C_Spell.GetSpellCooldown` answers for a recipe's spell while its profession window is shut, what it gives for a cooldown that began before the computer was started, whether `IsPlayerSpell` knows a recipe, and that `C_TradeSkillUI.GetRecipeCooldown` is in the client.

## The code

```
FAT3-70170-warrior-Arms%20PvP-0a0a0a0b0b0b1c1c-3
FAT <version> - <build> - <class> - <name> - <picks> - <talented> { . <class> - <name> - <picks> - <talented> }
```

The site writes it (`public/content/build-code.js` in forever-armoury) and `BuildCode.lua` reads it. The build is the game client's build number the talents are from (`GetBuildInfo`'s second answer): a talent that moves between the beta's builds changes what a cell means, so the site carries a code's picks to the trees it has by it; the addon writes the build it runs on and applies a code's cells to the game's own trees, which are the truth in-game. The `<talented>` is the build's rank of the Legacy perk Talented (one digit, 0 to 5), which brings the first talent point that many levels early: the level plan counts levels by the rank the game says the character has, and by the build's own when the game won't say. `FAT2-` and `FAT1-` codes, from before the rank and the build were written in, still read, with rank 0; Export writes `FAT3-`. The reader keeps to the site's: a name is cut to 40 characters (with a note; Export cuts it too), must be UTF-8, and has its spaces, Unicode ones too, collapsed; a version is 1 to 3 digits and a build 1 to 8. The picks are the build's points in the order spent, two characters each: the tree, then the talent's cell (tier and column).

## The Forever client

The Forever client (Blizzard's game type `camelot`, 1.60.x, interface `16001`) keeps its talents in the trait system that retail's talent trees use, not in the old `GetTalentInfo` API, which it doesn't have at all (checked in Blizzard's UI source for 1.60.1). So:

- The talent window is `PlayerSpellsFrame.TalentsFrame` (`Blizzard_PlayerSpells`, loaded on demand), and each talent is a trait node with a position. `Talents.lua` sorts the nodes of each tree into columns and rows by position, so the site's cell names the node, and the addon carries no talent data.
- A node belongs to whichever of its `groupIDs` is one of the class tree's display groups (the beta gives a node 3 to 7 of them, the talent tree's not always first); a node whose groups name two trees takes the first (`/fa debug nodes` says so), and one whose groups name none goes to the tree its `posX` falls in or is nearest to. No node is dropped for its rank count: `maxRanks`, else `totalMaxRanks`, else its entry's, else the cell is kept with the count unknown (`?`). A node is left unread only when `isVisible` is false (the window skips it too), the game gives no information on it, or it has no position, and `/fa debug` says so.
- A pick of a build that no talent of the trees sits under is marked, not fatal: the panel names the cells, the strip shows a greyed question mark in its place, and Apply stops at the first one.
- Each tree is sorted on its own grid, the spacing of its own nodes, so one tree drawn differently, or one node off its tree's grid, can't misfile the others. A node that lands past the fourth column or the seventh row, or on a cell another node has, is left out and said in chat, and `/fa debug` names it.
- Apply stages each point with `C_Traits.PurchaseRank` and applies them with `C_ClassTalents.CommitConfig()`, as the window's own Apply button does. The commit is a cast, so the game can still fail it after it starts; if a point is refused, or the commit is, at once or later (`CONFIG_COMMIT_FAILED`), `C_Traits.RollbackConfig` drops everything staged. `C_ClassTalents.CanChangeTalents()` is only true once changes are staged, so Apply asks it after the first point, and rolls back if the game says no. It won't start while the window has changes of its own waiting, or in combat.
- The client has dual spec: the window's two tabs are spec groups, each with its own trait config (`C_SpecializationInfo.GetCombatConfigIDForSpecGroup`). The addon follows the active one and reads the other for Swap. When `C_ClassTalents.GetActiveConfigID()` has no answer yet, it takes the active spec group's config, as the window does.
- Talented is node 110298 of the Legacy Adventure tree 1188 (`Constants.LegacyConsts`); its `ranksPurchased` moves the first point from level 10 to 10 minus the rank.

A client that still has the old API gets the same trees from it, so the rest of the addon has one path.

## Files

- `ForeverArmoury.lua`: the namespace, saved variables, parts and their switches, `/fa`, events.
- `BuildCode.lua`: the code, read and written.
- `Talents.lua`: the game's talents as three trees of cells for either spec, spending points, and the talent window.
- `Builds.lua`: the saved builds, the character's active one, where a spec is on it (`FA.Progress`), and what Apply and Swap do.
- `Strip.lua`: the strip of icons both windows share (`FA.Strip.New(owner)`: it draws, scrolls, lights the hovered perk and shows the tooltip; the owner says what the plan is and how a point is spent), and the highlights in the trees (`FA.LightButtons`).
- `TalentUI.lua`: the build's side of the strip and the panel beside the talent window, Apply's confirm, the import box, the settings page.
- `Data/Recipes.lua`: the recipes for fish and clams and where each is learned, written by `tools/recipes.py` from the site's profession files.
- `tools/recipes.py`: writes `Data/Recipes.lua` (`python tools/recipes.py --site PATH`); not part of the release zip.
- `LegacyCode.lua`: the Legacy plan code, read and written.
- `Legacy.lua`: the account's Legacy plans, the 27 perks, where the account is on a plan (`FA.Legacy.Progress`), and Apply across the three trees' configs (`FA.ApplyLegacy`).
- `LegacyUI.lua`: the plan's side of the strip, the panel beside the Legacy window, and `/fa legacy`.
- `Ledger.lua`: the account's gold and trades, written down from the game's events and read back as sums, rows and lines (`FA.Ledger`).
- `LedgerUI.lua`: the Ledger window and its pages (`FA.LedgerRows` builds a page's rows, `FA.LedgerLayout` places them).
- `Fishing.lua`: the Fishing part, whole: the key, the window, the session, the fishing gear (`FA.Fishing`). Nothing in it runs until the part is on (`FA.Fishing.Sync`).
- `Minimap.lua`: the minimap icon and its menu of the tools.
- `ProfGuide.lua`: the Profession Guide without its windows: skills, steps, the crafts to expect, materials after bags and bank, the trainer, the vendor, the list for Auctionator (`FA.ProfGuide`). Nothing in it runs until the part is on (`FA.ProfGuide.Sync`).
- `ProfGuideUI.lua`: its windows at the side of the trainer's, the vendor's and the profession window, and Professions.
- `Data/ProfGuide.lua`: the routes and the game's facts for them, written by `tools/profguide.py build --site PATH` from `tools/profguide/*.json` and the site's profession files; `check` holds a route to the game's recipes. Not part of the release zip: the tools.
- `test/profguide.py`: the Profession Guide's checks, against a game stub of its own. `python test/run.py` runs them with the rest.
- `Data/Cooldowns.lua`: the profession recipes and the items with a long cooldown, written by `tools/cooldowns.py` from the client's tables.
- `tools/cooldowns.py`: writes `Data/Cooldowns.lua` (`python tools/cooldowns.py --site PATH`); not part of the release zip.
- `Cooldowns.lua`: the Profession Cooldowns part: every character's long cooldowns read from the game, kept for the account and read back as rows (`FA.Cooldowns`). Nothing is heard until the part is on (`FA.Cooldowns.Sync`).
- `CooldownsUI.lua`: the Profession Cooldowns window and its Choose list.
- `test/cooldowns.py`: the Profession Cooldowns part's checks, in the Fishing part's game stub with cooldowns added. `python test/run.py` runs them with the rest.
- `Campfire.lua`: Cooking Buddy, the Fishing part's Cooking window: what there is to cook, the cooking, and the campfire it is drawn as.
- `Waterline.lua`: the Fishing part's window, drawn as water; `Textures/` and `Fonts/` are its art and type (`tools/waterline_art.py` makes both; Barlow Semi Condensed is under the SIL Open Font License, `Fonts/OFL-BarlowSemiCondensed.txt`).
- `test/draw.py`: a picture of what the addon draws in the test game, to look at a window without the game.
- `test/fishing.py`, `test/fishing_harness.lua`: the Fishing part's checks, against a game stub of their own. `python test/run.py` runs them with the rest.
- `test/run.py`: everything checked in the game's Lua 5.1 (LuaJIT when lupa has it) against a stub of the game: both talent APIs, the trait system's staging with tier gates, commit, a commit failed late, and rollback, dual spec, combat, Talented, the gear route code read and written (a whole route of the site's round-trips), the next pieces at a level against what is worn and carried, and a Legacy plan code read and written (the site's sample byte for byte) and bought across a stub of the three Legacy configs (the cap, the points, a refused purchase and a failed commit rolling back one tree, combat, the window's staged changes, a plan from another build), and the panels drawn against a mock of the frame API. `pip install lupa`, then `python test/run.py`; it passes under any locale, and with `LC_ALL=C`.
- `.pkgmeta`: what the CurseForge packager builds: the folder `ForeverArmoury`, without the tests, the release script and this file, with the version from the git tag, and `CHANGELOG.md` as the changelog CurseForge shows.
- `scripts/release.sh`: builds the release zip from a tag, checks what is in it, and uploads it to CurseForge when asked. See [Releasing](#releasing).

## Releasing

Releases are made by hand from a laptop (GitHub Actions is off), with the [BigWigs packager](https://github.com/BigWigsMods/packager) behind `scripts/release.sh`. The zip is built from a git tag: the tag is the version, put into the `.toc` for `@project-version@`, and the packager sends the zip to CurseForge for the Forever client (`## Interface: 16001`).

Once, to set up:

1. `brew install bash jq`. The packager needs bash 4.3 or newer (macOS has 3.2) and `jq` to upload; the wrapper itself runs with either.
2. **Create the CurseForge project** at [authors.curseforge.com](https://authors.curseforge.com): *Create project*, game World of Warcraft, category Addons, name *Forever Armoury*. Copy its numeric **Project ID** from the project's overview.
3. **Put the ID in the `.toc`**: replace the commented line `# ## X-Curse-Project-ID: ...` in `ForeverArmoury.toc` with `## X-Curse-Project-ID: <the ID>`, commit it and merge it to `main`.
4. **Make an API token** at [authors.curseforge.com/#/settings/api-tokens](https://authors.curseforge.com/#/settings/api-tokens) and keep it out of git, in the gitignored `.release/.env`:

   ```bash
   mkdir -p .release && printf 'CF_API_TOKEN=%s\n' 'the-token' > .release/.env && chmod 600 .release/.env
   ```

Then, for each release (the first is `v0.3.0`):

1. Date the version in `CHANGELOG.md`, commit, and merge to `main`. Then be on a clean, current `main`: `git checkout main && git pull`.
2. Tag it: `git tag -a v0.3.0 -m "Forever Armoury 0.3.0"` and `git push origin v0.3.0`.
3. Build it without uploading:

   ```bash
   scripts/release.sh
   ```

   It stops unless the tree is clean, you are on `main`, and `HEAD` has a `vX.Y.Z` tag. It fetches the packager into `.release/` the first time (a pinned version, checked against its hash), builds `.release/ForeverArmoury-v0.3.0.zip`, prints the zip's listing, and checks it: one `ForeverArmoury/` folder with the `.toc`, the Lua files, `LICENSE` and `CHANGELOG.md` and nothing else (no `test/`, `scripts/` or `README.md`), with the tag as the `.toc`'s version.
4. Upload it:

   ```bash
   scripts/release.sh --upload
   ```

   It builds again, checks the same things, and sends the zip to CurseForge. It also needs the ID in the `.toc`, `CF_API_TOKEN`, `main` and the tag pushed. It sends to CurseForge only, whatever other upload tokens the environment has.
5. Open the project's page on CurseForge, check the file is listed for the Forever client, and install it from there once.

A tag never moves: a fix is a new tag, `v0.3.1`. If the token route fails, upload the zip from step 3 through the project's *Upload file* form instead.

## Legacy in the client

From Blizzard's UI source for the Forever client (branch `forever` of `Gethe/wow-ui-source`; not yet run in the beta):

- The Legacy window is `LegacySystemFrame` (`Blizzard_LegacySystem`, load on demand), opened by the global `ToggleLegacySystemUI()` of the addon's bootstrap file, which does nothing until the Legacy reward track has begun (`C_MajorFactions.GetCurrentRenownLevel` of the Legacy faction above 0). Its pages are the reward track, the challenges and the trees (page 3, which `/fa legacy` selects with the `Legacy.SelectPage` event).
- Its tree page is `LegacySystemFrame.TreePage.LegacyTreeTraitPanel`, a `LegacyTreeTraitPanelMixin` over the talent frame base, showing one tree at a time (`Legacy.SelectTree`), so `GetTalentButtonByNodeID` answers for the tree on show only.
- The window's tree tabs (`LegacyTreeButtonMixin`, `Blizzard_LegacyTree.lua`) are not clicked by an addon: their click sends `EventRegistry:TriggerEvent("Legacy.SelectTree", index)`, `index` being the tree's place in the global `LegacyTreeData` (`Blizzard_LegacySystemConstants.lua`: Professions, Adventure, Resourcefulness, each with its `treeID`), which the tree panel (`LegacyTreeTraitPanelMixin:SelectTree(index)`, which sets its config and tree) and the tab selection both listen to. The strip's click sends that event (after `Legacy.SelectPage` with the trees page, 3, when the tree panel isn't visible), and falls back to calling the panel's `SelectTree` itself.
- The three trees are ordinary trait trees, 1187 (Professions), 1188 (Adventure, with Talented) and 1189 (Resourcefulness), each with a config from `C_Traits.GetConfigIDByTreeID(treeID)`. The window buys with `C_Traits.PurchaseRank` and applies with `C_Traits.CommitConfig(configID)`, not `C_ClassTalents`, and reads its points from `C_Traits.GetTreeCurrencyInfo(configID, treeID, false)`: `quantity` is the points available and `maxQuantity` the seasonal cap ("You can spend up to your current seasonal cap of %d Legacy Points in total").

## Licence

MIT, in `LICENSE`.

## Still to settle

- **In the beta, after #1590**: that `/fa debug` lists every talent the window draws, a warrior's 17, 17 and 18 by the site's layout (the issue counted Arms as 18; a window with an 18th Arms talent means the site is missing one), with nothing left out, and that `/fa debug nodes` shows each node's tree as `group <id>` rather than by position; the first try's dump showed `maxRanks` above 0 and `isVisible` true on the nodes it read, and 3 to 7 `groupIDs` a node, which is the field the old reading missed.
- **In the beta** (forever-armoury#1536, #1539): that the events `ACTIVE_COMBAT_CONFIG_CHANGED`, `PLAYER_REGEN_ENABLED` and `PLAYER_REGEN_DISABLED` exist (chat names any the game refuses at login) and the Apply button follows combat; that the trainer's reset dialog is Blizzard's `CONFIRM_TALENT_WIPE` popup, so accepting it says what Apply will spend (chat says at login if the popup isn't there); the build list's arrows and wheel in the panel; that every `C_Traits` function the addon calls is in the client (chat names any that isn't); that the nodes' positions sort into the same rows and columns as the site's trees, and nothing is left out (`/fa debug`); what `CanChangeTalents` answers before and after a point is staged; that Apply's purchases and commit go through from an addon outside the window, and what a commit cast that's interrupted leaves; that the unspent count and Talented's rank read as the addon expects; the panel's place beside the window, and the highlight's look on the round buttons.
- **The Legacy plans in the beta** (forever-armoury #1565, #1567), none of it run in the game yet: that `LegacySystemFrame` is the window's name and the panel sits right beside it, and `/fa legacy` opens it (and on the trees page) once the Legacy track has begun; that `LegacySystemFrame.TreePage.LegacyTreeTraitPanel:GetTalentButtonByNodeID` answers for a perk of the tree on show (the glow); that `C_Traits.GetTreeCurrencyInfo` on a Legacy tree's config answers with `quantity` (points available) and `maxQuantity` (the cap) as the Legacy window reads them, and that the currency is the account's, so every tree says the same; what the game does with a purchase past the cap or the points (the addon never asks for one, so a refusal here is only the safety net), and whether a rank costs one point; that a rank's prerequisite means "full" and a perk's points-needed counts the points on the tree's other perks (the addon buys in that order, and rolls the tree back if the game says otherwise); that the panel hangs right under the window's trees tab (`LegacyTreeTab`; 284 below the window's top when there is no such tab) and doesn't cover it; whether either trait event (`TRAIT_CONFIG_UPDATED`, `CONFIG_COMMIT_FAILED`) can arrive inside the `CommitConfig` call (both are handled); that `C_Traits.CommitConfig` per tree goes through from an addon outside the window, whether it is instant or a cast that can fail later (`CONFIG_COMMIT_FAILED`, with which config id), and whether `PurchaseRank` on a second tree is accepted while the first tree's commit cast is in flight (Apply goes tree by tree without waiting); that the events `TRAIT_CONFIG_UPDATED` and `TRAIT_NODE_CHANGED` redraw the panel as points are bought or earned; that the table's node ids and max ranks are the client's (`/fa legacy` shows a perk the game doesn't know as an error in the panel's status); the panel's place and height beside the 920-wide window.
- **The Legacy strip in the beta** (forever-armoury #1594), none of it run in the game yet: that the strip hangs right under the window's trees tab and the panel against it (`LegacyTreeTab`; 284 below the window's top when there is no such tab), and how many icons fit between the tab and the window's bottom; that `C_Traits.GetNodeInfo`, `GetEntryInfo` and `GetDefinitionInfo` on a Legacy tree's config give the perk's name, icon and spell (the strip falls back to the site's icon and name, and shows the name when there is no spell); that `Legacy.SelectTree` sent from the addon switches the tree panel and the tabs' selection, and that `LegacyTreeData` numbers the trees as the event expects (the strip uses the game's list, else its own order); that the buttons exist right after the switch, so the glow and the hover light the perk (they are looked for again on `TalentFrameBase.ButtonsUpdated`); that buying one rank from the strip with another tree on show goes through (`PurchaseRank` and `CommitConfig` on a tree the window isn't showing), and what the Legacy window's own Apply and Undo buttons do after it; that `Legacy.SelectPage` with 3 opens the trees page from another page; the glow of the blue hover over the Legacy tree's square buttons.
- **The Legacy plan code in the site** (#1566, merged): the sample in `test/run.py` is the one in forever-armoury's PR 1585. The perks' table is copied by hand, so when the site's build moves, `Legacy.lua`'s table and `BUILD` move with it.
- **The CurseForge listing** (forever-armoury#1537): the project, its ID in the `.toc`, and the release process.
