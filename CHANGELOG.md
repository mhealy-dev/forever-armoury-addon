# Changelog

## Unreleased
- Fishing: each fish in the water is painted after its icon in the game, in its own colours: a Redgill is red, a Nightfin Snapper dark blue with a pale belly, a Whitescale Salmon blue with a spiny fin, a Mightfish a great toothed head. A bloated one is the fat one of its kind. They were two shapes in eight colours.
- Fishing: everything the line brings up is drawn as what it is. A bar is a bar, ore a rock, a potion a bottle, a recipe a scroll, a trunk a chest, and armour and weapons are themselves, each in a fitting colour (a Thorium Bar and Thorium Ore share theirs). Bars, ore and potions were drawn as fish, and anything the addon didn't know as a ring; nothing is a ring any more.
- A druid in a shape, or a shaman in Ghost Wolf, no longer has to leave it by hand to craft: the Profession Guide's Craft and Make buttons, and Cooking Buddy's key and its click on a dish, leave the form and start the craft in the one click. Not in a fight, and not the game's own Create button, which an addon can't change.
- Profession Guide: at a trainer who has your next rank, the route's rank step has a Learn button with its cost, in place of the way to a trainer (the game only teaches at the trainer). Dimmed when your money doesn't reach it; "Taught here" until your level and skill allow.
- Profession Guide: the bolts (and the like) that later steps use, and that give no skill, are counted: "To make for later steps" under the step you are on says how many are still to make as far as the lists look, after the ones you hold, with a Make button for as many as the cloth in your bags allows. Their cloth was already on Still to get.
- Profession Guide: a vendor's buying has its own amount choice (as the route, next step, to the cap, to 300), apart from the route's Up to, in the vendor's own window and in the route's. So supplies can be bought to the cap while the route stops at 230. `/fa prof buy step|rank|all|route` sets it too.
- Profession Guide: the next rank is a step of the route, in words: "Go to Daryl Stack in Tarren Mill, Hillsbrad Foothills and learn Artisan Tailoring", for your side, the nearest who gives it, with the level or skill it waits for. It comes first once your skill has stopped.
- Profession Guide: at a trainer or a vendor with the profession window open there is one window: the trainer's or vendor's rows, with their buttons, stand at the top of the route. Before, two windows stood on one another.
- New: Profession Cooldowns. One window lists the long cooldowns of every character on your account: transmutes, Mooncloth, Dedicated Study, a Salt Shaker and the like, each Ready or with its time left, the ready ones first. Open it from the minimap icon or with /fa cooldowns. Hover the minimap icon to see the same list at once. A character is read when you log in on it. The transmutes share one cooldown and are one line, named by the transmute you made. Choose, at the top of the window, switches off the cooldowns you never use, for every character; right-click a line to hide it for one character. An item's line goes when you no longer carry it and its cooldown is over.
- Fishing: the key eats first and puts the lure on after the meal, so none of the lure's 5 minutes go on eating.
- New: Profession Guide, off until you turn it on with /fa prof on. At a profession trainer the recipes on your route are marked and learned in a click. At a vendor one click buys the supplies your route still needs, after what is in your bags and bank. Beside the profession window: what to craft now and how many, what comes next, where each pattern is sold, and a shopping list for Auctionator. /fa prof shows every profession's next step, gathering and Fishing included, and chat says when a rank is about to stop your skill. A Craft button makes the step from your bags and stops at the step's end, your rank's cap or the skill you set. Way to the trainer, a vendor or a pattern's seller marks the nearest on your map, by TomTom when you have it. The lists look to the next step, your rank's cap, 300, or a skill you type for that profession (230 Tailoring, 275 Alchemy). Routes after the WoW Forever guides of wow-professions.com.
- The Legacy panel folds to its title bar: the sign at its top right corner, and again to open it. The strip of ranks stays.
- A click on the build you follow lets it go again, as the Legacy panel's plans do; it did nothing.
- The Ledger's Price movers section no longer fails when two of your prices have moved.
- New in the price rule: Undercut by can be "Nothing: match the lowest", which posts at the lowest price itself.
- Fixed: a Legacy plan copied from the site today was shown in red as from another client build, and Apply refused it. The perks are the same as before; the addon now knows the game's newer builds.
- Removed: the leveling gear part. Its panel covered the character window's tabs. `/fa gear` and gear route codes are gone with it.
- Auction Buddy's first page has its two lists one over the other, each the window's whole width, so every column fits: the lowest price and the deposit are back beside what is in your bags. Skip and Post are on the green band, Skip and Cancel on the red one, and a click on a band folds its list away so the other has the whole height.
- Check prices prices your bags first, then checks your auctions, and Post works while the auctions are still being checked. The check waits while the pointer is on Post, and a press it can't take yet says so in chat.
- An auction whose item the game had not loaded yet no longer shows with no name.
- Auction Buddy no longer stalls the game for a moment at a cancel when the record of your auctions is long: the list of your auctions is worked out once for a drawing of the page, where it was worked out several times over.
- New: a cancel rule, under the price rule on the Price rule page and settable for each list. An undercut auction is offered for cancelling only with more than so many items ahead of it, or when undercut by more than a share or an amount, and never when its deposit is too dear, its time is nearly up, it is your last one up or its price is small. One that is the cheapest can be offered too, to go up at a higher price. As it comes, the rule cancels whatever is undercut, as before.
- New in the cancel rule: an auction with under 30 minutes or 2 hours left can be offered for cancelling, undercut or not, to go up afresh. Off until you choose it, and settable for each list.

## 0.9.0 (2026-12-18)
- New: Size, in the settings or /fa size, draws Auction Buddy's page bigger or smaller, text and all.
- New: Auction Buddy, off until you turn it on with /fa sell on. A tab in the auction house prices what is in your bags under the cheapest auction, never under your floor, and Post puts up one auction a click. The first page has two lists side by side: your bags at the left with Post, your auctions at the right with Cancel, and for each auction whether it is undercut and how many of other sellers' items are ahead of it. In the portrait's round frame at the top left stands the Buddy, a stick figure with a gavel who carries over what you post, throws back what you cancel, and dances when left alone. Lists give groups of items a price rule of their own; Junk can be sold too, posted after everything else. Filters and Never sell leave items out. Both lists can be narrowed to one of your lists, so Post and Cancel act only on it. Post key puts Post on Shift + mouse wheel, the wheel alone, or a key, while the page is up. Cancel key takes down the next undercut auction, on Ctrl + mouse wheel or a key. Both keys are set on the Keys page. Skip passes over the next item or auction until you close the auction house. The row being posted or cancelled is gold. What you post or cancel keeps its row until you close the auction house, and no row changes its place unless you click a heading to sort the list. Check prices is one button for both lists: it checks the price of every auction you have up, then prices your bags, running down each list from the top in the order you sorted it. Each asks about every item in one request first, then search only the items that request can't settle, each as soon as the last is answered. Hover an auction to see if its price is old. An item with nobody selling it and no price history goes up at the game's suggested price, or is held if the rule says so. No price is asked for until you click Check prices. Share writes your rules and lists as a code to send to another player, and takes theirs in.
- Fishing has a new window, drawn as water: an angler on the jetty puts on lures, eats, casts and reels in with you, and what you caught swims below. Mini is a small round version. /fa fishing look classic brings the old window back.
- Fishing: the splash is heard with other sounds quiet, even with the game in the background, and a reel clicks softly while the line is out. Each can be turned off.
- Fishing: the catch is priced from your own auction searches while Auction Buddy is on, else from Auctionator's prices or a vendor's, and a log keeps each day by place.
- A minimap icon opens every tool of the addon. Right-click it for the one used last. `/fa minimap` hides it.
- Fishing: the Fishing and Cooking windows have an X to close them and beside it a button for Mini and back, each window by itself.
- Fishing: the Cooking window is a campfire. It shows what the catch is worth cooked and which materials you are short of. Click a fish to cook all of it, click the icon in the sky for the next step, or take the pole off and the fishing key lights a fire and cooks what pays best.
- Fishing: the Cooking window stands beside the game's Cooking page while that is open. Right-click it and choose On the Cooking page to turn that off.
- Fishing: the Cooking window also cooks what is already in your bags, meat included. The session's catch goes first.
- Fishing: a fish you have no recipe for is shown faint in the Cooking window. Hover it for the ingredients and who sells or teaches the recipe.
- Fishing: the angler holds up the first catch of a kind, and one worth more than any before.
- Fishing: the Fishing and Cooking windows no longer show through each other when they overlap. Click one to bring it to the front.
- Fishing and Cooking: both scenes move smoothly, at your own frame rate, and the figure goes from one thing to the next without a jump. The rings around the float no longer flicker after a splash.
- Cooking: every line shows what the dish fetches, in red when the fish is worth more raw: the redder, the more is lost. A line is faint until you have all its ingredients.
- Cooking: "Cook everything" in the right-click menu also cooks, and buys for, what is worth more raw.
- Cooking: at a vendor who sells what a dish is short of, the Cooking window's button buys it: all the line needs, the top line first. Click a line to buy for that one.
- Cooking: with Cookie's Stirring Rod equipped, the cook stirs with it, and the time left to cook is 25% less. It no longer counts while it is in the bags.
- Fishing: the right-click menu stays open when you turn something on or off.
- Fishing: the angler holds the pole you have on. Darkwood, Big Iron, Nat Pagle's Extreme Angler and Arcanite each have their own look.
- Fishing: the angler wears a fishing hat and fishing boots while you do.
- Fishing: each of your characters has its own list of Cooking recipes.

## 0.8.0 (2026-12-09)
- New: Fishing, off until you turn it on with /fa fishing on. One key puts on a lure, eats, casts and loots the bobber; a window counts the catch and the session. /fa fishing help lists its commands.

## 0.7.2 (2026-12-09)
- Panels beside the talent, character and Legacy windows move to the window's left when the screen has no room on its right.
- Drag a panel to put it where you like. /fa dock reset puts the panels back.
- The Legacy panel lists fewer perks on short screens instead of running off the bottom.
- The FA button in the spell book no longer covers the maximise button.

## 0.7.0 (2026-12-09)
- /fa now brings your builds back beside the talent window. Open the talent window yourself.
- Fixed two causes of the game blocking the Escape key and spell book clicks.

## 0.6.0 (2026-10-25)
- First release: your talent builds, leveling gear and Legacy plans, in the game.
- On foreverarmoury.app, choose Copy for addon. Then type /fa import and paste.
- The next talent, gear piece or Legacy perk sits beside its window.
- Click a talent or perk to take it, or press Apply for all.

Something off? [Tell us on GitHub](https://github.com/mhealy-dev/forever-armoury-addon/issues).
