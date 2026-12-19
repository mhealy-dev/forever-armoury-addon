# The Ledger's changes

The Ledger is not released: a packaged copy has no Ledger part (FA.LEDGER in ForeverArmoury.lua). Its lines are kept here, out of CHANGELOG.md, which goes into the zip. Move them back when the Ledger is released.

## Since 0.8.0
- Gold mailed between your characters is no longer counted as spent and earned. The Ledger didn't know them by the surname the mailbox writes, nor when the game asked you to confirm the letter first.
- Coins looted after a visit to the mailbox no longer count as mail, and coins and quest rewards no longer end up under Other.
- Letters, quests and auction posts that come quickly one after another each keep their own name in the Ledger.
- Mail to and from other players says who, and a C.O.D. who it was paid to.
- The Ledger keeps 20,000 lines of gold instead of 5,000. Lines already recorded wrongly are corrected, once.
- Items bought at the auction house are listed as "Bought at the auction house", apart from Auction deposits.
- Price checks no longer miss sellers at exactly your price, nor all but one of several stacks of an item, and a search the game drops is asked again.
- Undercut counts another seller at your price: the Ledger tab calls it Matched.
- An item with versions ("of the Owl", "of the Bear") is checked as the Sell page lists it, every version at once. A cheaper other version shows as "Other version … less", with its own filter and column.

## 0.7.2 (2026-12-09)
- The Ledger shows the last day, and custom days: choose Custom, then set the first and last day with the arrows or the mouse wheel (Shift moves a week). Every tab follows them.
- Gold out is now Expenses.
- The Ledger's Overview: Gold in is now Gross gold, and Gold on hand comes first.
- Gold mailed between your own characters no longer counts as gold in or out. The Gold tab lists it in grey; only the postage counts as spent. Mail already recorded is corrected.
- The Ledger tab's "Sold, gold on its way" shows the gold coming to your mailbox, after the auction house's cut.
- A stack that sells in part stays up with what is left of it.
- The Ledger tab no longer covers the auctioneer's portrait.
- The Ledger window fits smaller screens and higher UI scales, and opens over the auction house's Ledger tab.
- The Ledger's lists stay on the screen, and its lines stay sharp at every UI scale.
- The Ledger's words are spaced by their real width, so fonts from other addons no longer overlap.
- The Ledger tab follows an auction house resized by another addon, and starts its own row when other addons' tabs fill the screen.

## 0.7.1 (2026-12-09)
- Fixed: the Ledger counting auctions you cancelled and posted again as sold.
- Gold earned from auctions is now what your sale letters paid.

## 0.7.0 (2026-12-09)
- New: the Ledger. Your gold, trades and auctions, written down as you play. Type /fa ledger.
- The auction house has a Ledger tab: your auctions, which are undercut, and each item's price trend.
- Arrange it your way: move and resize the Overview, choose columns, add your own rules and reports.
