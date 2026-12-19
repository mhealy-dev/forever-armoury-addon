# Changelog

## Unreleased
- New: Size, in the settings or /fa size, draws the Ledger window and the auction house pages bigger or smaller, text and all.
- New: Auction Buddy, off until you turn it on with /fa sell on. A tab in the auction house prices what is in your bags under the cheapest auction, never under your floor, and Post puts up one auction a click. The first page has two lists side by side: your bags at the left with Post, your auctions at the right with Cancel, and for each auction whether it is undercut and how many of other sellers' items are ahead of it. In the portrait's round frame at the top left stands the Buddy, a stick figure with a gavel who carries over what you post, throws back what you cancel, and dances when left alone. Lists give groups of items a price rule of their own; Junk can be sold too, posted after everything else. Filters and Never sell leave items out. Both lists can be narrowed to one of your lists, so Post and Cancel act only on it. Post key puts Post on Shift + mouse wheel, the wheel alone, or a key, while the page is up. Cancel key takes down the next undercut auction, on Ctrl + mouse wheel or a key. Both keys are set on the Keys page. Skip passes over the next item or auction until you close the auction house. The row being posted or cancelled is gold. What you post or cancel keeps its row until you close the auction house, and no row changes its place unless you click a heading to sort the list. Check prices is one button for both lists: it checks the price of every auction you have up, then prices your bags, running down each list from the top in the order you sorted it. Each asks about every item in one request first, then search only the items that request can't settle, each as soon as the last is answered. Hover an auction to see if its price is old. An item with nobody selling it and no price history goes up at the game's suggested price, or is held if the rule says so. No price is asked for until you click Check prices. Share writes your rules and lists as a code to send to another player, and takes theirs in.
- Gold mailed between your characters is no longer counted as spent and earned. The Ledger didn't know them by the surname the mailbox writes, nor when the game asked you to confirm the letter first.
- Coins looted after a visit to the mailbox no longer count as mail, and coins and quest rewards no longer end up under Other.
- Letters, quests and auction posts that come quickly one after another each keep their own name in the Ledger.
- Mail to and from other players says who, and a C.O.D. who it was paid to.
- The Ledger keeps 20,000 lines of gold instead of 5,000. Lines already recorded wrongly are corrected, once.
- Fishing has a new window, drawn as water: an angler on the jetty puts on lures, eats, casts and reels in with you, and what you caught swims below. Mini is a small round version. /fa fishing look classic brings the old window back.
- Fishing: the splash is heard with other sounds quiet, even with the game in the background, and a reel clicks softly while the line is out. Each can be turned off.
- Fishing: the catch is priced from your own auction searches, and a log keeps each day by place.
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
- Items bought at the auction house are listed as "Bought at the auction house", apart from Auction deposits.
- Price checks no longer miss sellers at exactly your price, nor all but one of several stacks of an item, and a search the game drops is asked again.
- Undercut counts another seller at your price: the Ledger tab calls it Matched.
- An item with versions ("of the Owl", "of the Bear") is checked as the Sell page lists it, every version at once. A cheaper other version shows as "Other version … less", with its own filter and column.

## 0.8.0 (2026-12-09)
- New: Fishing, off until you turn it on with /fa fishing on. One key puts on a lure, eats, casts and loots the bobber; a window counts the catch and the session. /fa fishing help lists its commands.

## 0.7.2 (2026-12-09)
- The Ledger shows the last day, and custom days: choose Custom, then set the first and last day with the arrows or the mouse wheel (Shift moves a week). Every tab follows them.
- Gold out is now Expenses.
- The Ledger's Overview: Gold in is now Gross gold, and Gold on hand comes first.
- Gold mailed between your own characters no longer counts as gold in or out. The Gold tab lists it in grey; only the postage counts as spent. Mail already recorded is corrected.
- The Ledger tab's "Sold, gold on its way" shows the gold coming to your mailbox, after the auction house's cut.
- A stack that sells in part stays up with what is left of it.
- The Ledger tab no longer covers the auctioneer's portrait.
- Panels beside the talent, character and Legacy windows move to the window's left when the screen has no room on its right.
- Drag a panel to put it where you like. /fa dock reset puts the panels back.
- The Ledger window fits smaller screens and higher UI scales, and opens over the auction house's Ledger tab.
- The Ledger's lists stay on the screen, and its lines stay sharp at every UI scale.
- The Ledger's words are spaced by their real width, so fonts from other addons no longer overlap.
- The Ledger tab follows an auction house resized by another addon, and starts its own row when other addons' tabs fill the screen.
- The Legacy panel lists fewer perks on short screens instead of running off the bottom.
- The FA button in the spell book no longer covers the maximise button.

## 0.7.1 (2026-12-09)
- Fixed: the Ledger counting auctions you cancelled and posted again as sold.
- Gold earned from auctions is now what your sale letters paid.

## 0.7.0 (2026-12-09)
- New: the Ledger. Your gold, trades and auctions, written down as you play. Type /fa ledger.
- The auction house has a Ledger tab: your auctions, which are undercut, and each item's price trend.
- Arrange it your way: move and resize the Overview, choose columns, add your own rules and reports.
- /fa now brings your builds back beside the talent window. Open the talent window yourself.
- Fixed two causes of the game blocking the Escape key and spell book clicks.

## 0.6.0 (2026-10-25)
- First release: your talent builds, leveling gear and Legacy plans, in the game.
- On foreverarmoury.app, choose Copy for addon. Then type /fa import and paste.
- The next talent, gear piece or Legacy perk sits beside its window.
- Click a talent or perk to take it, or press Apply for all.

Something off? [Tell us on GitHub](https://github.com/mhealy-dev/forever-armoury-addon/issues).
