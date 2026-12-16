--[[ The Post tab in the auction house (FA.HookSellTab): a tab after the game's own, and after the Ledger's, that lays
     one page over the window, drawn as the Ledger tab is (FA.TabKit). Words along its top turn its pages:
       Sell        what the bags hold, each item's price and why, and the Post button
       Undercut    the character's auctions somebody has undercut, and the Cancel button
       Price rule  the rule prices come from, the main one or a list's own
       Lists       the lists of items that have a rule of their own
       Filters     what is left out: the quick filters, the player's own rules, and Never sell
       Share       the rules and lists as a code to send, and somebody's code taken in
     The game's frames under the page are left as they are, as with the Ledger tab. A page is a list of rows
     (FA.SellRows builds it, so the tests can read it), except the price rule, which is controls laid out in lines
     (FA.SellRuleLines). The bar along the bottom holds what the page acts with: Post, Cancel, a new list's name, a
     new rule. Post is a button with a name, ForeverArmourySellPost, so a macro can click it: /click ForeverArmourySellPost. ]]

local _, FA = ...
local Sell = FA.Sell
local K = FA.TabKit
local C, PAD = K.C, K.PAD

local VIEWS = { { "sell", "Sell" }, { "undercut", "Undercut" }, { "rule", "Price rule" }, { "lists", "Lists" }, { "filters", "Filters" }, { "share", "Share" },
  { "settings", "Settings", hidden = true } }   -- reached by the Keys button of the Sell and the Undercut page
local IS_VIEW = {}
for _, v in ipairs(VIEWS) do IS_VIEW[v[1]] = true end
local BAR_H, LABEL_W, LINE_H = 40, 180, 30
local tab, page, failed
local scroll, state = 0, {}

local function view()
  local s = FA.db.sell or Sell.Init()
  if not IS_VIEW[s.view] then s.view = "sell" end
  return s.view
end
local function setView(v) (FA.db.sell or Sell.Init()).view = v; scroll = 0; state.capture = nil end   -- a key waited for is no longer

local function qualityTone(q)
  local c = type(ITEM_QUALITY_COLORS) == "table" and ITEM_QUALITY_COLORS[q]
  if type(c) == "table" and type(c.r) == "number" then return { c.r, c.g, c.b } end
  return C.tx
end
local function itemName(id)
  local get = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  local name, _, quality, _, _, _, _, _, _, icon = nil, nil, nil, nil, nil, nil, nil, nil, nil, nil
  if get then name, _, quality, _, _, _, _, _, _, icon = get(id) end
  return name or ("Item " .. id), icon or false, quality
end
local function count(n, one, many) return n == 1 and ("1 " .. one) or (n .. " " .. many) end

--[[ ---- the pages' rows ---- ]]
local SELL_COLS = { 0.30, 0.08, 0.13, 0.14, 0.10, 0.25 }
local UNDER_COLS = { 0.30, 0.07, 0.13, 0.13, 0.10, 0.27 }
local PAGE = {}

local function itemMenu(e)
  local entries = {
    { "never", "Never sell", Sell.Never(e.id) == "account" },
    { "char", "Never sell on this character", Sell.Never(e.id) == "char" },
    { "skip", "Skip for this session", Sell.Passed(e.key) },
  }
  local unsold = Sell.Unsold(e)   -- run out unsold: forgotten, so a rule that stops posting it starts counting anew
  if unsold > 0 then entries[#entries + 1] = { "again", "Forget " .. unsold .. (unsold == 1 and " unsold run" or " unsold runs"), false } end
  local inList = Sell.ListOf(e.id)
  for i, l in ipairs(Sell.Lists()) do entries[#entries + 1] = { i, "List: " .. FA.Esc(l.name), inList == i } end
  if #Sell.Lists() > 0 then entries[#entries + 1] = { 0, "No list", inList == nil } end
  return entries, function(key)
    if key == "again" then Sell.Again(e.id)
    elseif key == "skip" then Sell.Pass(e.key, not Sell.Passed(e.key))
    elseif key == "never" then Sell.SetNever(e.id, "account")
    elseif key == "char" then Sell.SetNever(e.id, "char")
    else Sell.SetList(e.id, key ~= 0 and key or nil) end
  end
end

--[[ The words that narrow a page to one list: All, each list, No list. None while there are no lists. ]]
local function listWords(rows)
  local lists = Sell.Lists()
  if #lists == 0 then return end
  local only = Sell.Only()
  local function pick(name) return function() Sell.SetOnly(name); scroll = 0; FA.RefreshSell() end end
  local all = { { "All", only == nil, pick(nil) } }
  for _, l in ipairs(lists) do all[#all + 1] = { FA.Esc(l.name), only == l.name, pick(l.name) } end
  all[#all + 1] = { "No list", only == "", pick("") }
  for from = 1, #all, 7 do
    local words = {}
    for i = from, math.min(#all, from + 6) do words[#words + 1] = all[i] end
    rows[#rows + 1] = { kind = "words", words = words, lists = true }
  end
end

--[[ The word for the key that cancels the next undercut auction, on the Settings page: none, the mouse wheel with
     Ctrl held, or a key the player presses. ]]
local function cancelWord()
  return { state.capture == "cancel" and "Cancel key: press one (Esc leaves it as it is)" or ("Cancel key: " .. Sell.CancelKeyName()),
    Sell.CancelKey() ~= nil or state.capture == "cancel", function(anchor)
      if state.capture then state.capture = nil; FA.RefreshSell(); return end
      local key = Sell.CancelKey()
      FA.SellMenu(anchor, { { "none", "No key", key == nil },
        { "CWHEEL", "Ctrl + mouse wheel, up or down", key == "CWHEEL" },
        { "press", "A key: press it next", key ~= nil and key ~= "CWHEEL" } }, function(k)
        if k == "press" then state.capture = "cancel" elseif k == "none" then Sell.SetCancelKey(nil) else Sell.SetCancelKey(k) end
      end)
    end, button = true }
end
--[[ The word for the key that clicks Post while the Sell page is up: none, the mouse wheel, or one the player presses. ]]
--[[ The button that opens the Settings page, at the right end of the Sell and the Undercut page's top row: the
     game's own options gear, small, or the word Keys where the game has no such picture. ]]
local WHITE = { 1, 1, 1 }   -- a price: white, with its coins' letters in their colours, whose ever it is
--[[ A row's mark, by how its item stands: a tick for what is up (just posted, or as many up as its rule allows), a
     cross for what is held back, a warning for what was skipped or asks first, a question mark for what has no
     price yet; none for what is ready to post. ]]
-- every row starts at a question mark (no price checked yet) and changes with what is found or done; a dash for one
-- that was looked at and stands as it was: ready and not posted yet, or left alone
local MARK = { sent = "ok", full = "ok", hold = "no", skip = "warn", ask = "warn", wait = "wait", post = "dash" }
local function keysWord()
  return { "Keys", true, function() setView("settings"); FA.RefreshSell() end, right = true, button = true,
    icon = "OptionsIcon-Brown", tip = "Post key and Cancel key" }
end
--[[ What was skipped for the session offered again, while anything is. ]]
local function skipsWord()
  local n = Sell.PassCount()
  if n == 0 then return nil end
  return { "Stop skipping " .. n, true, function() Sell.DropSkips(); FA.RefreshSell() end, right = true, button = true }
end
local function postWord()
  return { state.capture == "post" and "Post key: press one (Esc leaves it as it is)" or ("Post key: " .. Sell.KeyName()),
    Sell.Key() ~= nil or state.capture == "post", function(anchor)
      if state.capture then state.capture = nil; FA.RefreshSell(); return end
      local key = Sell.Key()
      FA.SellMenu(anchor, { { "none", "No key", key == nil },
        { "SWHEEL", "Shift + mouse wheel, up or down", key == "SWHEEL" },
        { "WHEEL", "Mouse wheel alone (Shift scrolls the list)", key == "WHEEL" },
        { "press", "A key: press it next", key ~= nil and not Sell.KeyIsWheel() } }, function(k)
        if k == "press" then state.capture = "post" elseif k == "none" then Sell.SetKey(nil) else Sell.SetKey(k) end
      end)
    end, button = true }
end
--[[ Scan undercuts: the price of every auction the character has up is checked now, by the Ledger, and the auctions
     themselves read afresh. While it runs the button says how many items are left. ]]
local function scanWord()
  local left = FA.PartOn("ledger") and FA.Ledger.CheckLeft() or 0
  return { left > 0 and ("Scanning undercuts: " .. left .. " left") or "Scan undercuts", true, function()
    if not FA.PartOn("ledger") then FA.Print("The Ledger part keeps the record of your auctions and checks their prices. /fa ledger on turns it on."); return end
    if C_AuctionHouse and C_AuctionHouse.QueryOwnedAuctions then pcall(C_AuctionHouse.QueryOwnedAuctions, {}) end
    if FA.Ledger.CheckNow() == 0 then FA.Print("You have no auctions up to scan.") end
    setView("undercut")   -- to the list of what is up, where each auction shows how it stands as its price comes in
    FA.RefreshSell()
  end, right = true, button = true }
end
--[[ Check prices: the price of everything in the bags is asked for now, and the page turns to the list of them. ]]
local function checkWord()
  return { "Check prices", true, function() setView("sell"); Sell.Check(true); FA.RefreshSell() end, right = true, button = true }
end

function PAGE.sell(rows)
  local plan, out = Sell.Plan()
  local left, of, running = Sell.Checking()
  local words = {}
  if running or left > 0 then words[#words + 1] = { "Checking prices: " .. (of - left) .. " of " .. of, false }
  else words[#words + 1] = { count(#plan, "item", "items") .. " to sell", false } end
  words[#words + 1] = keysWord()
  words[#words + 1] = checkWord()
  words[#words + 1] = scanWord()
  words[#words + 1] = skipsWord()
  rows[#rows + 1] = { kind = "words", words = words }
  listWords(rows)
  rows[#rows + 1] = { kind = "cells", header = true, cols = SELL_COLS,
    cells = { { "Item" }, { "Posting" }, { "Lowest" }, { "Your price" }, { "Deposit" }, { "Why" } } }
  local junk = false
  for _, row in ipairs(plan) do
    local e = row.e
    if e.quality == 0 and not junk then junk = true; rows[#rows + 1] = { kind = "note", left = "Junk, posted after everything else:" } end
    local why, tone = row.why, C.mut
    if row.state == "skip" then why = "Skipped"
    elseif row.state == "wait" then why = "Not checked yet"
    elseif row.state == "full" then why, tone = row.up .. " up: limit " .. row.rule.most, C.good   -- green, as Posted: nothing to do for it
    elseif row.state == "sent" then why, tone = "Posted", C.good
    elseif row.state == "hold" then why = row.hold
    elseif row.state == "ask" then why, tone = "Asks first: far under usual", C.bad end
    rows[#rows + 1] = { kind = "cells", cols = SELL_COLS, icon = e.icon or false, item = e, state = row.state, mark = MARK[row.state],
      cells = {
        { FA.Esc(e.name) .. (row.list and ("  (" .. FA.Esc(row.list) .. ")") or ""), qualityTone(e.quality) },
        { (row.state == "full" or row.state == "skip") and "-" or tostring(row.qty) },
        { row.checked and (row.low and Sell.Money(row.low) or "Nobody") or "-", row.checked and row.low and WHITE or C.mut },
        { row.price and Sell.Money(row.price) or "-", row.price and WHITE or C.mut },
        { row.dep and Sell.Money(row.dep) or "-" },
        { why or "", tone },
      },
      -- a click posts it, as the Post button would if it were next; one that can't be posted, and a right-click, open
      -- its menu (its list, Never sell, Skip)
      click = function(button, f)
        if button ~= "RightButton" and (row.state == "post" or row.state == "ask") then Sell.Post(e.key); return end
        local entries, pick = itemMenu(e)
        if FA.SellMenu then FA.SellMenu(f, entries, pick) end
      end }
  end
  if #plan == 0 and Sell.Only() ~= nil then
    rows[#rows + 1] = { kind = "note", left = Sell.Only() == "" and "Nothing to sell that is in no list." or "Nothing of this list to sell." }
  elseif #plan == 0 then
    rows[#rows + 1] = { kind = "note", left = #Sell.Have() == 0 and "Nothing in your bags can be sold here." or "Everything in your bags is left out by your filters." }
  end
  if out > 0 then rows[#rows + 1] = { kind = "note", left = count(out, "item is", "items are") .. " left out: see Filters. Click an item to post it. Right-click for its list or Never sell." }
  elseif #plan > 0 then rows[#rows + 1] = { kind = "note", left = "Click an item to post it. Right-click for its list or Never sell." } end
  -- the character's auctions that are undercut, in the same table: how many are up, the lowest, the price they are at
  local beaten = {}
  for _, row in ipairs(Sell.Undercut()) do if row.standing == "undercut" then beaten[#beaten + 1] = row end end
  if #beaten > 0 then
    rows[#rows + 1] = { kind = "note", left = "Your auctions that are undercut. Click one to cancel it." }
    for _, row in ipairs(beaten) do
      local rec = row.rec
      local _, icon, quality = itemName(rec.id)
      rows[#rows + 1] = { kind = "cells", cols = SELL_COLS, icon = icon or false, undercut = rec, mark = row.skip and "warn" or row.old and "wait" or row.cancel and "no" or "dash",
        cells = {
          { FA.Esc(rec.name), qualityTone(quality) },
          { FA.Ledger.Left(rec) .. " up" },
          { rec.low and Sell.Money(rec.low) or "-", C.bad },
          { Sell.Money(rec.price), WHITE },
          { "-" },
          { row.why or "", row.cancel and C.bad or C.mut },
        },
        click = row.cancel and function(button) if button ~= "RightButton" then Sell.Cancel(rec.a) end end or nil }
    end
  end
end

--[[ No word of a table is cut short. The Why column is made as wide as its longest line and the item column takes
     the rest, the columns of numbers between them as they were. Where the two can't both fit, the Why column keeps
     at least half of what they share, and a row whose words are still too long for its column stands taller, with
     those words on two lines. measure(words) is their width as drawn. ]]
local GAP, ICON = 24, 38   -- between the Why column and the one before it; the icon and the space after the item's name
--[[ How many lines words take in a column this wide, broken between words as the game breaks them. ]]
local function linesOf(words, wide, measure)
  local lines, cur = 1, nil
  for w in tostring(words):gmatch("%S+") do
    local try = cur and (cur .. " " .. w) or w
    if cur and measure(try) > wide then lines, cur = lines + 1, w else cur = try end
  end
  return lines
end
function FA.SellFit(rows, width, measure)
  local n, base, need, name = nil, nil, 0, 0
  for _, r in ipairs(rows) do
    if r.kind == "cells" then
      n, base = #r.cells, r.cols
      need = math.max(need, measure(r.header and r.cells[n][1]:upper() or r.cells[n][1]) + GAP)
      name = math.max(name, measure(r.header and r.cells[1][1]:upper() or r.cells[1][1]) + ICON)
    end
  end
  if not n or width <= 0 then return end
  local room = width
  for i = 2, n - 1 do room = room - base[i] * width end
  local why = need
  if need + name > room then why = math.min(need, math.max(room - name, room / 2)) end
  local cols = {}
  for i = 1, n do cols[i] = base[i] end
  cols[1], cols[n] = (room - why) / width, why / width
  for _, r in ipairs(rows) do
    if r.kind == "cells" then
      r.cols = cols
      if not r.header then
        for _, i in ipairs({ 1, n }) do
          local has = i == 1 and (room - why) or why
          local wants = measure(r.cells[i][1]) + (i == 1 and ICON or GAP)
          if wants > has then
            r.cells[i].wrap, r.tall = true, true
            -- as tall as its longest words need: two lines, or three and more
            r.lines = math.max(r.lines or 2, linesOf(r.cells[i][1], math.max(20, has - (i == 1 and ICON or 10)), measure))
          end
        end
      end
    end
  end
end

--[[ Ahead: how many of other sellers' items sell before the auction, as its last price check found ("-" where that
     isn't known); how many of the item the auction holds stands after its name. ]]
function PAGE.undercut(rows)
  if not FA.PartOn("ledger") then
    rows[#rows + 1] = { kind = "note", left = "The Ledger part keeps the record of your auctions and checks their prices. /fa ledger on turns it on." }
    return
  end
  local list, fine = Sell.Undercut(), Sell.Fine()
  local n = 0
  for _, row in ipairs(list) do if row.cancel then n = n + 1 end end
  rows[#rows + 1] = { kind = "words", words = { { count(n, "auction", "auctions") .. " to cancel, " .. #fine .. " not undercut", false }, keysWord(), checkWord(), scanWord(), skipsWord() } }
  listWords(rows)
  rows[#rows + 1] = { kind = "cells", header = true, cols = UNDER_COLS, cells = { { "Item" }, { "Ahead" }, { "Your price" }, { "Lowest" }, { "Checked" }, { "Why" } } }
  for _, row in ipairs(list) do
    local rec = row.rec
    local _, icon, quality = itemName(rec.id)
    rows[#rows + 1] = { kind = "cells", cols = UNDER_COLS, icon = icon, cancel = row.cancel,
      mark = row.skip and "warn" or row.old and "wait" or row.cancel and "no" or "dash",   -- undercut and to come down: a cross; left up: a dash
      cells = {
        { FA.Esc(rec.name) .. (FA.Ledger.Left(rec) > 1 and ("  x" .. FA.Ledger.Left(rec)) or ""), qualityTone(quality) },
        { rec.ahead ~= nil and tostring(rec.ahead) or "-", (rec.ahead or 0) > 0 and C.bad or C.mut },
        { Sell.Money(rec.price), WHITE },
        { rec.low and Sell.Money(rec.low) or "-", row.cancel and C.bad or (rec.low and WHITE or C.mut) },
        { Sell.Ago(rec.ck) },
        { row.why or "", row.cancel and C.bad or C.mut },
      },
      -- undercut and to come down: a click on it cancels it, whichever the Cancel button would take next
      click = row.cancel and function(button) if button ~= "RightButton" then Sell.Cancel(rec.a) end end or nil }
  end
  if n > 0 then rows[#rows + 1] = { kind = "note", left = "Click an undercut auction to cancel it." } end
  -- the rest of what is up: fine as far as its price was checked (a tick), or not checked yet (a question mark)
  for _, row in ipairs(fine) do
    local rec = row.rec
    local _, icon, quality = itemName(rec.id)
    local good = row.standing ~= nil and not row.old
    local why = row.standing == nil and "Not checked: Scan undercuts" or row.old and "Stale price: Scan undercuts"
      or row.standing == "version" and "Cheapest of its version" or "Cheapest"
    rows[#rows + 1] = { kind = "cells", cols = UNDER_COLS, icon = icon, fine = good, mark = good and "ok" or "wait",
      cells = {
        { FA.Esc(rec.name) .. (FA.Ledger.Left(rec) > 1 and ("  x" .. FA.Ledger.Left(rec)) or ""), qualityTone(quality) },
        { rec.ahead ~= nil and tostring(rec.ahead) or "-", (rec.ahead or 0) > 0 and C.bad or C.mut },
        { Sell.Money(rec.price), WHITE },
        { rec.low and Sell.Money(rec.low) or (row.standing and "Nobody" or "-"), rec.low and WHITE or C.mut },
        { Sell.Ago(rec.ck) },
        { why, good and C.good or C.mut },
      } }
  end
  if #list == 0 and #fine == 0 then rows[#rows + 1] = { kind = "note", left = "You have no auctions up." } end
end

function PAGE.lists(rows)
  local lists = Sell.Lists()
  for i, l in ipairs(lists) do
    local ids = {}
    for id in pairs(l.items) do if type(id) == "number" then ids[#ids + 1] = id end end
    table.sort(ids)
    rows[#rows + 1] = { kind = "head", left = FA.Esc(l.name), right = count(#ids, "item", "items") }
    rows[#rows + 1] = { kind = "words", words = {
      { next(l.rule) ~= nil and "Its own price rule" or "Give it a price rule", next(l.rule) ~= nil, function() state.ruleList = i; setView("rule"); FA.RefreshSell() end },
      { "Sell only this list", Sell.Only() == l.name, function() Sell.SetOnly(l.name); setView("sell"); FA.RefreshSell() end },
      { "Remove the list", false, function() Sell.RemoveList(i); state.ruleList = nil; FA.RefreshSell() end, right = true },
    } }
    for _, id in ipairs(ids) do
      local name, icon = itemName(id)
      rows[#rows + 1] = { kind = "line", icon = icon, left = FA.Esc(name), right = "Take out", click = function() Sell.SetList(id, nil); FA.RefreshSell() end }
    end
  end
  rows[#rows + 1] = { kind = "note", left = #lists == 0 and "A list is a group of items with a price rule of its own: herbs, say. Name one below."
    or "To put an item in a list, click it on the Sell page." }
end

function PAGE.filters(rows)
  rows[#rows + 1] = { kind = "head", left = "Left out of the Sell page" }
  rows[#rows + 1] = { kind = "words", words = {
    { "Junk (poor quality)", Sell.Quick("grey"), function() Sell.SetQuick("grey", not Sell.Quick("grey")); FA.RefreshSell() end },
    { "Gear in an equipment set", Sell.Quick("sets"), function() Sell.SetQuick("sets", not Sell.Quick("sets")); FA.RefreshSell() end },
  } }
  local kinds, had = {}, {}
  for _, e in ipairs(Sell.Have()) do
    if e.class and e.kind and not had[e.class] then had[e.class] = true; kinds[#kinds + 1] = { e.class, e.kind } end
  end
  table.sort(kinds, function(x, y) return x[2] < y[2] end)
  for from = 1, #kinds, 6 do
    local words = {}
    for i = from, math.min(#kinds, from + 5) do
      local class, name = kinds[i][1], kinds[i][2]
      words[#words + 1] = { name, Sell.KindOut(class), function() Sell.SetKind(class, not Sell.KindOut(class)); FA.RefreshSell() end }
    end
    rows[#rows + 1] = { kind = "words", words = words }
  end
  rows[#rows + 1] = { kind = "head", left = "Your own rules", right = #Sell.Skips() .. " of " .. Sell.MAX_SKIPS }
  for i, r in ipairs(Sell.Skips()) do
    rows[#rows + 1] = { kind = "line", left = "Leave out: " .. Sell.SkipText(r), right = "Remove", click = function() Sell.RemoveSkip(i); FA.RefreshSell() end }
  end
  if #Sell.Skips() == 0 then rows[#rows + 1] = { kind = "note", left = "None yet. Make one below." } end
  local never = Sell.NeverList()
  rows[#rows + 1] = { kind = "head", left = "Never sell", right = count(#never, "item", "items") }
  for _, n in ipairs(never) do
    local name, icon = itemName(n.id)
    rows[#rows + 1] = { kind = "line", icon = icon, left = FA.Esc(name), right = (n.scope == "account" and "Every character" or "This character") .. ": offer again",
      click = function() Sell.SetNever(n.id, nil); FA.RefreshSell() end }
  end
  if #never == 0 then rows[#rows + 1] = { kind = "note", left = "Right-click an item on the Sell page and pick Never sell, or alt-click it in your bags while this tab is open." } end
end

--[[ Share: a Sell code written for everything or for one list, and a code pasted into the box in the bar read and
     taken in. state.share is the box's text, state.shareMine whether it is a code just written here. ]]
local function importSaid(did)
  local said = {}
  if did.added > 0 then said[#said + 1] = "added " .. count(did.added, "list", "lists") end
  if did.merged > 0 then said[#said + 1] = "put " .. count(did.merged, "list", "lists") .. " into yours of the same name" end
  if did.items > 0 then said[#said + 1] = count(did.items, "item", "items") .. " in them" end
  if did.skips > 0 then said[#said + 1] = "added " .. count(did.skips, "rule", "rules") .. " of its own to Filters" end
  if did.main then said[#said + 1] = "took its main price rule" end
  local text = #said > 0 and ("Done: " .. table.concat(said, ", ") .. ".") or "Nothing in it was new."
  if did.full > 0 then text = text .. " No room for " .. count(did.full, "list", "lists") .. ": " .. Sell.MAX_LISTS .. " is the most." end
  return text
end
function PAGE.share(rows)
  rows[#rows + 1] = { kind = "head", left = "Send yours" }
  local function write(i)
    return function()
      state.shareOf, state.share, state.shareMine, state.shareSaid = i or 0, Sell.Export(i) or "", true, nil
      if FA.SellShareBox then FA.SellShareBox(state.share) end
      FA.RefreshSell()
    end
  end
  local all = { { "Everything", state.shareOf == 0, write(nil) } }
  for i, l in ipairs(Sell.Lists()) do all[#all + 1] = { FA.Esc(l.name), state.shareOf == i, write(i) } end
  for from = 1, #all, 7 do
    local words = {}
    for i = from, math.min(#all, from + 6) do words[#words + 1] = all[i] end
    rows[#rows + 1] = { kind = "words", words = words }
  end
  rows[#rows + 1] = { kind = "note", left = state.shareMine and "Its code is in the box below, picked out. Copy it with Ctrl+C and send it to anyone with the addon."
    or "Click what to send: everything (your main price rule, your lists and your own rules), or one list with its rule. Never sell stays yours." }
  rows[#rows + 1] = { kind = "head", left = "Take somebody's" }
  local typed = (not state.shareMine) and type(state.share) == "string" and state.share:gsub("%s+", "") or ""
  local got = typed ~= "" and Sell.Read(typed) or nil
  if state.shareSaid then
    rows[#rows + 1] = { kind = "note", left = state.shareSaid }
  elseif got then
    if got.rule then rows[#rows + 1] = { kind = "line", left = "A main price rule", right = "" } end
    for _, l in ipairs(got.lists) do
      rows[#rows + 1] = { kind = "line", left = "List: " .. FA.Esc(l.name), right = count(#l.items, "item", "items") .. (next(l.rule) ~= nil and ", its own price rule" or "") }
    end
    if #got.skips > 0 then rows[#rows + 1] = { kind = "line", left = "Rules of its own for Filters", right = tostring(#got.skips) } end
    local function take(main)
      return function()
        state.shareSaid, state.share = importSaid(Sell.Import(got, main)), ""
        if FA.SellShareBox then FA.SellShareBox("") end
        FA.RefreshSell()
      end
    end
    local words = {}
    if #got.lists > 0 or #got.skips > 0 then words[#words + 1] = { got.rule and "Take its lists and rules, keep your main price rule" or "Take it", true, take(false) } end
    if got.rule then words[#words + 1] = { "Take all of it: its main price rule in place of yours", #words == 0, take(true) } end
    rows[#rows + 1] = { kind = "words", words = words }
    rows[#rows + 1] = { kind = "note", left = "A list of a name you have already goes into yours: its items join it, and its rule takes the place of yours." }
  elseif typed ~= "" then
    rows[#rows + 1] = { kind = "note", left = "That isn't a Sell code. One starts with " .. Sell.CODE .. "." }
  else
    rows[#rows + 1] = { kind = "note", left = "Paste a code into the box below (Ctrl+V)." }
  end
end

function PAGE.rule() end

--[[ The page's settings: the keys that click Post and Cancel, kept off the Sell and Undercut pages. ]]
function PAGE.settings(rows)
  rows[#rows + 1] = { kind = "words", words = { { "Keys", false }, { "Back to Sell", true, function() setView("sell"); FA.RefreshSell() end, right = true, button = true } } }
  rows[#rows + 1] = { kind = "words", words = { postWord() } }
  rows[#rows + 1] = { kind = "note", left = "Clicks the Post button while the Sell page is up." }
  rows[#rows + 1] = { kind = "words", words = { cancelWord() } }
  rows[#rows + 1] = { kind = "note", left = "Cancels the next undercut auction while the Sell or the Undercut page is up." }
end

function FA.SellRows(v)
  local rows = {}
  PAGE[IS_VIEW[v] and v or view()](rows)
  return rows
end

--[[ The price rule's lines: { label, parts = { { t = "word", label, on, click }, { t = "edit", text, commit, w },
     { t = "text", label }, ... } }. The rule shown is the main one, or the list's whose rule was asked for. ]]
function FA.SellRuleLines()
  local L = state.ruleList
  if L and not Sell.Lists()[L] then L, state.ruleList = nil, nil end
  local function get(f) return (Sell.Get(L, f)) end
  local function W(label, f, v) return { t = "word", label = label, on = get(f) == v, click = function() Sell.Set(L, f, v); FA.RefreshSell() end } end
  local function T(label) return { t = "text", label = label } end
  local function E(f, money, also)
    local v = get(f)
    return { t = "edit", w = money and 86 or 44, text = money and Sell.Money(v) or tostring(v), commit = function(typed)
      local n
      if money then n = Sell.ReadMoney(typed) else n = tonumber(typed) end
      if n and Sell.Set(L, f, n) and also then Sell.Set(L, also[1], also[2]) end
      FA.RefreshSell()
    end }
  end
  local whose = { t = "word", label = L and FA.Esc(Sell.Lists()[L].name) or "Everything not in a list", on = true, menu = true }
  local first = { label = "Rule for", parts = { whose } }
  if L then first.parts[2] = { t = "word", label = "Same as the main rule", on = false, click = function() Sell.ClearRule(L); FA.RefreshSell() end } end
  local lines = {
    first,
    { label = "Undercut by", parts = { W("1 copper", "cut", "one"), W("An amount", "cut", "amount"), E("cutAmount", true, { "cut", "amount" }),
      W("A share", "cut", "pct"), E("cutPct", false, { "cut", "pct" }), T("%") } },
    { label = "Never below", parts = { W("No floor", "floor", "none"), W("A set price", "floor", "fixed"), E("floorFixed", true, { "floor", "fixed" }),
      W("Vendor price plus", "floor", "vendor"), E("floorVendor", false, { "floor", "vendor" }), T("%"),
      W("Of its usual price", "floor", "usual"), E("floorUsual", false, { "floor", "usual" }), T("%") } },
    { label = "Lowest is under that", parts = { W("Hold it", "under", "hold"), W("Post at the floor", "under", "floor"), W("Post at its usual price", "under", "usual") } },
    { label = "Nobody else is selling", parts = { W("Of its usual price", "alone", "usual"), E("aloneUsual", false, { "alone", "usual" }), T("%"),
      W("A set price", "alone", "fixed"), E("aloneFixed", true, { "alone", "fixed" }) } },
    { label = "And it has no price history", parts = { W("The game's suggested price", "suggest", true), W("Hold it", "suggest", false) } },
    { label = "Your other characters", parts = { W("Match their price", "own", true), W("Undercut them", "own", false) } },
    { label = "Pass over the first", parts = { E("bait"), T("for sale: a small auction can be bait (1: none)") } },
    { label = "Duration", parts = { W("2 hours", "hours", 1), W("8 hours", "hours", 2), W("24 hours", "hours", 3) } },
    { label = "Keep in your bags", parts = { E("keep"), T("of each item") } },
    { label = "Have up at most", parts = { E("most"), T("of each item at once, counting your auctions of it already up (0: no limit)") } },
    { label = "Stop posting after", parts = { E("tries"), T("auctions of it have run out unsold since it last sold (0: never stop)") } },
  }
  if not L then
    lines[#lines + 1] = { label = "Ask first", parts = { T("when a price is under"), E("ask"), T("% of the item's usual price (0: never)") } }
  end
  return lines
end

--[[ What the bar along the bottom says and does on a page: { sum = words at its left, act = the button's words,
     on = whether a click does anything, click }. On the Sell page, with an undercut auction to take down, a second
     button beside Post: also = its words, alsoOn, alsoClick; and short = the sum in fewer words, for when the two
     buttons leave no room for all of it. ]]
function FA.SellBar(v)
  v = IS_VIEW[v] and v or view()
  if v == "sell" then
    local rows = Sell.Plan()
    local sum = Sell.Sum(rows)
    local words = {}
    if sum.post > 0 then
      words[#words + 1] = count(sum.post, "auction", "auctions") .. " to post, asking " .. Sell.Money(sum.worth) .. ", deposits " .. Sell.Money(sum.dep)
    end
    if sum.held > 0 then words[#words + 1] = sum.held .. " held" end
    if sum.wait > 0 then words[#words + 1] = sum.wait .. " not checked" end
    local beaten, under = 0, Sell.Undercut()
    for _, row in ipairs(under) do if row.cancel then beaten = beaten + 1 end end
    if beaten > 0 then words[#words + 1] = beaten .. " undercut to cancel" end
    local act, on = Sell.NextText(rows)
    local bar = { sum = table.concat(words, ", "), act = act, on = on, click = Sell.Post }
    if Sell.Next(rows) and not Sell.Scanning() then bar.skip = Sell.SkipNext end   -- Skip: the item Post would act on is passed over for the session
    -- Cancel is the Undercut page's button: this page has Post alone
    return bar
  elseif v == "undercut" then
    local rows = Sell.Undercut()
    local n = 0
    for _, row in ipairs(rows) do if row.cancel then n = n + 1 end end
    local act, on = Sell.CancelText(rows)
    return { sum = n > 0 and (count(n, "auction", "auctions") .. " to cancel, then post again from the Sell page") or "", act = act, on = on, click = Sell.Cancel,
      skip = n > 0 and not Sell.Scanning() and Sell.SkipCancel or nil }
  end
  return { sum = "" }
end

--[[ ---- the page ---- ]]
local ruler
local function viewSize()
  local v = page and page.view
  local ok, w, h = pcall(function() return v:GetWidth(), v:GetHeight() end)
  w = ok and type(w) == "number" and w > 1 and w or K.viewW
  h = ok and type(h) == "number" and h > 1 and h or (K.viewH - BAR_H)
  return w, h
end

local function setWord(b, label, on)
  b.label:SetText(label)
  b.w = K.textW(b.label, label, 6.4)
  if rawget(b, "dressed") then b.w = b.w + K.BUTTON_PAD; b:SetSize(b.w, 22); b:Light(on == true); return end
  b:SetSize(b.w, 20)
  b:Light(on == true)
end

local function makeEdit(parent, width)
  local e = CreateFrame("EditBox", nil, parent)
  e:SetAutoFocus(false)
  e:SetFontObject("GameFontHighlightSmall")
  e:SetTextColor(C.tx[1], C.tx[2], C.tx[3])
  e:SetMaxLetters(24)
  e:SetSize(width, 20)
  local under = e:CreateTexture(nil, "ARTWORK")
  K.paint(under, C.rule); under:SetPoint("BOTTOMLEFT"); under:SetPoint("BOTTOMRIGHT"); FA.Hair(under, "h")
  e:SetScript("OnEscapePressed", function(self) self.dropped = true; self:ClearFocus() end)
  e:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
  e:SetScript("OnEditFocusLost", function(self)
    local dropped = self.dropped
    self.dropped = nil
    if self.commit and not dropped then self.commit(self:GetText()) elseif FA.RefreshSell then FA.RefreshSell() end
  end)
  return e
end

local function drawRule()
  local f = page.rule
  for _, pool in ipairs({ f.words, f.edits, f.texts }) do for _, x in ipairs(pool) do x:Hide() end end
  local nw, ne, nt = 0, 0, 0
  local width = viewSize()
  local y = 4
  for _, line in ipairs(FA.SellRuleLines()) do
    nt = nt + 1
    local label = f.texts[nt]
    if not label then label = K.text(f, "GameFontHighlightSmall", C.mut); f.texts[nt] = label end
    label:SetTextColor(C.mut[1], C.mut[2], C.mut[3])
    label:ClearAllPoints(); label:SetPoint("TOPLEFT", 0, -y - 4); label:SetText(line.label:upper()); label:Show()
    local x, made = LABEL_W, {}
    for _, part in ipairs(line.parts) do
      local w, item
      if part.t == "word" then
        nw = nw + 1
        item = f.words[nw]
        if not item then item = K.word(f, "", function() end); f.words[nw] = item end
        setWord(item, part.label, part.on)
        if part.menu then
          local anchor = item
          item:SetScript("OnClick", function()
            local entries = { { 0, "Everything not in a list", state.ruleList == nil } }
            for i, l in ipairs(Sell.Lists()) do entries[#entries + 1] = { i, FA.Esc(l.name), state.ruleList == i } end
            FA.SellMenu(anchor, entries, function(key) state.ruleList = key ~= 0 and key or nil end)
          end)
        else item:SetScript("OnClick", part.click) end
        w = item.w
      elseif part.t == "edit" then
        ne = ne + 1
        item = f.edits[ne]
        if not item then item = makeEdit(f, part.w); f.edits[ne] = item end
        item:SetWidth(part.w)
        item.commit = part.commit
        if not (item.HasFocus and item:HasFocus() == true) then item:SetText(part.text) end
        w = part.w
      else
        nt = nt + 1
        item = f.texts[nt]
        if not item then item = K.text(f, "GameFontHighlightSmall", C.mut); f.texts[nt] = item end
        item:SetText(part.label)
        w = K.textW(item, part.label, 6.2)
      end
      made[#made + 1] = { item = item, w = w, t = part.t }
    end
    -- a line too long for the window goes on under itself: a choice together with the box and the words that are its own
    for i, m in ipairs(made) do
      if m.t == "word" or i == 1 then
        local need, j = m.w, i + 1
        while made[j] and made[j].t ~= "word" do need = need + (made[j - 1].t == "edit" and 8 or 14) + made[j].w; j = j + 1 end
        if x + need > width and x > LABEL_W then x, y = LABEL_W, y + 24 end
      end
      m.item:ClearAllPoints()
      m.item:SetPoint("TOPLEFT", x, -y - (m.t == "text" and 4 or 0))
      m.item:Show()
      x = x + m.w + (m.t == "edit" and 8 or 14)
    end
    y = y + LINE_H
  end
end

local function drawBar(v)
  local bar = page.bar
  local b = FA.SellBar(v)
  bar.sum:SetText(b.sum or "")
  local acting = b.act ~= nil
  bar.act:SetShown(acting)
  if acting then
    setWord(bar.act, b.act, b.on)
    bar.act.go = b.click   -- a click always asks: what it may do is settled then, not by how the button was last drawn
    local room = (viewSize()) - bar.act.w - 24
    bar.pass:SetShown(b.skip ~= nil)
    bar.pass.go = b.skip
    if b.skip then room = room - bar.pass.w - 8 end
    bar.also:SetShown(b.also ~= nil)
    if b.also then
      setWord(bar.also, b.also, b.alsoOn)
      bar.also.go = b.alsoClick
      bar.also:ClearAllPoints()
      bar.also:SetPoint("RIGHT", b.skip and bar.pass or bar.act, "LEFT", -8, 0)
      room = room - bar.also.w - 8
      if K.textW(bar.sum, b.sum, 6.4) > room then bar.sum:SetText(b.short) end   -- never cut short: said in fewer words
    end
    bar.sum:SetWidth(math.max(40, room))
  else bar.also:Hide(); bar.pass:Hide(); bar.sum:SetWidth((viewSize())) end
  local listing, ruling = v == "lists", v == "filters"
  bar.name:SetShown(listing); bar.addList:SetShown(listing); bar.nameHint:SetShown(listing and bar.name:GetText() == "")
  for _, x in ipairs({ bar.skipSay, bar.skipK, bar.skipOp, bar.skipVal, bar.skipAdd }) do x:SetShown(ruling) end
  local sharing = v == "share"
  bar.code:SetShown(sharing); bar.codeHint:SetShown(sharing and bar.code:GetText() == "")
  if sharing then bar.code:SetWidth(math.max(120, (viewSize()))) end
  if ruling then
    local key = Sell.SKIP[state.skipK] and state.skipK or "worth"
    setWord(bar.skipK, Sell.SkipName(key), true)
    setWord(bar.skipOp, state.skipOp == "over" and "over" or "under", true)
    local x = K.textW(bar.skipSay, "Leave out what has", 6.2) + 10
    bar.skipK:ClearAllPoints(); bar.skipK:SetPoint("LEFT", x, 0); x = x + bar.skipK.w + 12
    bar.skipOp:ClearAllPoints(); bar.skipOp:SetPoint("LEFT", x, 0); x = x + bar.skipOp.w + 12
    bar.skipVal:ClearAllPoints(); bar.skipVal:SetPoint("LEFT", x, 0); x = x + 90 + 12
    bar.skipAdd:ClearAllPoints(); bar.skipAdd:SetPoint("LEFT", x, 0)
  end
end

--[[ The Post key, bound while the Sell or the Undercut page shows and given back when it doesn't. The binding clicks
     the Post button as "KEY", so the button can tell a key from the mouse. ]]
local bound
--[[ Whether the game still has the key on the Post button. What this part bound can be gone without its doing (the
     game's bindings loaded anew, another addon's binding over it): asked of the game, not only remembered. ]]
local function held(key, button)
  if not key or type(GetBindingAction) ~= "function" then return true end
  local name = (key == "SWHEEL" and "SHIFT-MOUSEWHEELUP") or (key == "CWHEEL" and "CTRL-MOUSEWHEELUP") or (key == "WHEEL" and "MOUSEWHEELUP") or key
  local ok, action = pcall(GetBindingAction, name, true)
  return not ok or (type(action) == "string" and action:find(button, 1, true) ~= nil)
end
local function applyKey(anew)
  if not page or not SetOverrideBindingClick or not ClearOverrideBindings then return end
  local v = view()
  local up = page:IsShown() == true and FA.PartOn("sell") and (v == "sell" or v == "undercut") and not state.capture
  local key, cancel = up and Sell.Key() or nil, up and Sell.CancelKey() or nil
  local both = (key or "") .. "|" .. (cancel or "")
  if both == bound and not anew and held(key, "ForeverArmourySellPost") and held(cancel, "ForeverArmourySellCancel") then return end
  if InCombatLockdown and InCombatLockdown() then return end   -- bindings can't change in a fight: at the next redraw after it
  ClearOverrideBindings(page)
  if key == "WHEEL" or key == "SWHEEL" then
    local with = key == "SWHEEL" and "SHIFT-" or ""
    SetOverrideBindingClick(page, true, with .. "MOUSEWHEELUP", "ForeverArmourySellPost", "KEY")
    SetOverrideBindingClick(page, true, with .. "MOUSEWHEELDOWN", "ForeverArmourySellPost", "KEY")
  elseif key then SetOverrideBindingClick(page, true, key, "ForeverArmourySellPost", "KEY") end
  if cancel == "CWHEEL" then
    SetOverrideBindingClick(page, true, "CTRL-MOUSEWHEELUP", "ForeverArmourySellCancel", "KEY")
    SetOverrideBindingClick(page, true, "CTRL-MOUSEWHEELDOWN", "ForeverArmourySellCancel", "KEY")
  elseif cancel then SetOverrideBindingClick(page, true, cancel, "ForeverArmourySellCancel", "KEY") end
  bound = both
end

--[[ A press of the Post or the Cancel key (act: what it does). One that does nothing says why in chat, so a key that
     is heard is never taken for one that isn't; the same words not again within a few seconds of turning the wheel. ]]
local saidWhy, saidAt
local function pressKey(act, cancel)
  if not act then return end
  local did = act()
  if did ~= false then return did end
  local why = Sell.WhyNot(cancel)
  local t = GetTime and GetTime() or 0
  if why and (why ~= saidWhy or t - (saidAt or -60) >= 5) then
    saidWhy, saidAt = why, t
    FA.Print((cancel and "Nothing cancelled: " or "Nothing posted: ") .. why)
  end
  return did
end

local show
--[[ auto: drawn again for news of the game's, not for the player's act: a menu the player has open stays open. ]]
local heldBack = false
local function refresh(auto)
  if not page or page:IsShown() == false then return end
  -- news of the game's never redraws the page under a press of the mouse: the click would be lost, or land on a row
  -- that has moved. It is drawn as soon as the button is let go.
  if auto == true and IsMouseButtonDown and IsMouseButtonDown("LeftButton") == true and not (page.IsMouseOver and page:IsMouseOver() == false) and C_Timer and C_Timer.After then
    if not heldBack then
      heldBack = true
      C_Timer.After(0.1, function() heldBack = false; FA.RefreshSell(true) end)
    end
    return
  end
  if not FA.PartOn("sell") then show(false); return end
  if auto ~= true then page.menu:Hide() end
  page.catch:SetShown(state.capture ~= nil)
  applyKey()
  local v = view()
  for _, b in ipairs(page.views) do b:Light(b.key == v) end
  page.rule:SetShown(v == "rule")
  local rows = FA.SellRows(v)
  if v == "rule" then drawRule() end
  local width, viewH = viewSize()
  if v == "sell" or v == "undercut" then
    if not ruler then ruler = K.text(page, "GameFontHighlight", C.tx); ruler:Hide() end   -- the table's font, to measure its words by
    FA.SellFit(rows, width - K.MARK_W, function(words) ruler:SetText(words); return K.textW(ruler, words, 7) end)
    -- the table as a grid: every other row on a lighter ground, lines between the rows and the columns
    local n = 0
    for _, r in ipairs(rows) do
      if r.kind == "cells" then
        r.grid, r.marks = true, true
        if r.header then n = 0 else n = n + 1; r.odd = n % 2 == 1 end
      end
    end
  end
  local placed, total = K.layout(rows, width)
  page.content:SetSize(width, math.max(1, total))
  scroll = math.max(0, math.min(scroll, total - viewH))
  page.content:ClearAllPoints()
  page.content:SetPoint("TOPLEFT", 0, scroll)
  page.total = total
  for i, r in ipairs(rows) do
    local f = page.rows[i]
    if not f then
      f = K.makeRow(page.content); page.rows[i] = f
      -- the row of the grid under the pointer is lit
      f:SetScript("OnEnter", function(self) local g = rawget(self, "grid"); if g and rawget(self, "lit") then g.glow:Show() end end)
      f:SetScript("OnLeave", function(self) local g = rawget(self, "grid"); if g then g.glow:Hide() end end)
    end
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", placed[i].x, -placed[i].y)
    f:SetSize(placed[i].w, placed[i].h)
    K.drawRow(f, r, placed[i].w)
    f.click = r.click and function(button) r.click(button, f) end or nil
    f.lit = (r.grid == true and not r.header) or nil
    f:EnableMouse(r.click ~= nil or f.lit == true)
    f:Show()
  end
  for i = #rows + 1, #page.rows do page.rows[i]:Hide() end
  drawBar(v)
end
FA.RefreshSell = refresh

--[[ A list that drops from a word or a row: a word a choice, the one in force lit; a click picks it and shuts the
     list, and so does anything else that redraws the page. ]]
function FA.SellMenu(anchor, entries, pick)
  if not page then return end
  local menu = page.menu
  if menu:IsShown() == true and menu.anchor == anchor then menu:Hide(); return end
  local widest = 0
  for i, e in ipairs(entries) do
    local b = menu.words[i]
    if not b then
      b = K.word(menu, "", function() end)
      b:SetPoint("TOPLEFT", 12, -8 - (i - 1) * 20)
      menu.words[i] = b
    end
    setWord(b, e[2], e[3])
    b:SetScript("OnClick", function() menu:Hide(); pick(e[1]); refresh() end)
    b:Show()
    widest = math.max(widest, b.w)
  end
  for i = #entries + 1, #menu.words do menu.words[i]:Hide() end
  menu:SetSize(widest + 24, #entries * 20 + 16)
  menu:ClearAllPoints()
  menu:SetPoint("TOPLEFT", anchor, "BOTTOMLEFT", 0, -2)
  menu.anchor = anchor
  menu:Show()
end

--[[ Share's box given a code just written (picked out, ready to copy), or emptied. ]]
function FA.SellShareBox(text)
  if not page then return end
  local box = page.bar.code
  box:SetText(text or "")
  if text and text ~= "" then
    box:SetFocus()
    box:HighlightText()
    if box.SetCursorPosition then box:SetCursorPosition(0) end
  else box:ClearFocus() end
end

local function deselect(t) if PanelTemplates_DeselectTab then pcall(PanelTemplates_DeselectTab, t) end end
show = function(on)
  if not page then return end
  on = on == true and FA.PartOn("sell")
  if not on and page:IsShown() == false then return end
  page:SetShown(on)
  if on then
    if FA.ShowLedgerTab then FA.ShowLedgerTab(false) end   -- one page of the addon's at a time
    for _, t in ipairs(K.gameTabs()) do deselect(t) end
    for _, t in ipairs(K.otherTabs()) do deselect(t) end
    if K.ledgerTab() then deselect(K.ledgerTab()) end
    if PanelTemplates_SelectTab then pcall(PanelTemplates_SelectTab, tab) end
    Sell.ReadBags()
    -- no price is asked for here: only Check prices, clicked, asks
    if C_AuctionHouse and C_AuctionHouse.QueryOwnedAuctions then pcall(C_AuctionHouse.QueryOwnedAuctions, {}) end   -- for Undercut: the auctions as they are now
    refresh()
    applyKey(true)   -- the Post key bound afresh each time the page comes up
    -- and once more when the opening is over: for a key or a wheel used with nothing held
    if C_Timer and C_Timer.After then C_Timer.After(0.5, function() if page:IsShown() == true then applyKey(true) end end) end
  else
    state.capture = nil
    applyKey()   -- the Post key is given back
    deselect(tab)
    if PanelTemplates_UpdateTabs then pcall(PanelTemplates_UpdateTabs, AuctionHouseFrame) end   -- the game's own selection, as it was
  end
end
FA.ShowSellTab = show
function FA.SellTabShown() return page ~= nil and page:IsShown() == true end

--[[ After the Ledger's tab when there is one, else where the Ledger's would go: after other addons' tabs, or the game's last. ]]
local function placeTab()
  if not tab then return end
  local others, game, ledger = K.otherTabs(), K.gameTabs(), K.ledgerTab()
  local after = ledger or others[#others] or (type(AuctionHouseFrame.AuctionsTab) == "table" and AuctionHouseFrame.AuctionsTab) or game[#game]
  local gap = (WOW_PROJECT_ID ~= nil and (WOW_PROJECT_ID == WOW_PROJECT_MAINLINE or WOW_PROJECT_ID == WOW_PROJECT_CAMELOT)) and 3 or -14
  tab:ClearAllPoints()
  if after then tab:SetPoint("TOPLEFT", after, "TOPRIGHT", gap, 0) else tab:SetPoint("BOTTOMLEFT", AuctionHouseFrame, "BOTTOMLEFT", 380, -28) end
end
FA.PlaceSellTab = placeTab

--[[ Alt-click on an item in the bags while the tab is open: never offered, or offered again. ]]
local function bagClick(link)
  if not (page and page:IsShown() == true and FA.PartOn("sell")) then return end
  if not (IsAltKeyDown and IsAltKeyDown()) or type(link) ~= "string" then return end
  local id = tonumber(link:match("item:(%d+)"))
  if not id then return end
  if Sell.Never(id) then Sell.SetNever(id, nil); FA.Print("Offered for sale again: " .. link)
  else Sell.SetNever(id, "account"); FA.Print("Never sell: " .. link) end
  refresh()
end

--[[ Made once the auction house's window exists and the part is on. An error making it costs the tab and nothing else. ]]
function FA.HookSellTab()
  if tab then   -- made already: there while the part is on
    tab:SetShown(FA.PartOn("sell"))
    if not FA.PartOn("sell") then show(false) end
    return true
  end
  if failed or not AuctionHouseFrame or not FA.PartOn("sell") then return false end
  failed = true   -- till it is made: a second try after half a tab would make its frames and hooks twice
  local ok, err = pcall(function()
    local root = CreateFrame("Frame", nil, AuctionHouseFrame)   -- the tab's own parent: the game's list of tabs stays the game's
    root:SetSize(10, 10)
    root:SetPoint("BOTTOMLEFT")
    local made
    for _, template in ipairs({ "AuctionHouseFrameDisplayModeTabTemplate", "AuctionHouseFrameTabTemplate", "PanelTabButtonTemplate" }) do
      local did, button = pcall(CreateFrame, "Button", "ForeverArmourySellTab", root, template)
      if did and button then made = button; break end
    end
    made:SetText("Post")   -- not "Sell": the game has a Sell tab of its own, and Auctionator a Selling
    if PanelTemplates_TabResize then pcall(PanelTemplates_TabResize, made, 20, nil, 70) end
    deselect(made)

    local p = CreateFrame("Frame", "ForeverArmourySellTabPage", AuctionHouseFrame)
    p:SetPoint("TOPLEFT", 3, -22)
    p:SetPoint("BOTTOMRIGHT", -3, 3)
    if p.SetFrameStrata then p:SetFrameStrata("HIGH") end   -- over the auction house's own buttons, as the Ledger's page is
    p:SetFrameLevel(600)
    p:EnableMouse(true)
    p:EnableMouseWheel(true)
    p:SetScript("OnMouseWheel", function(_, delta)
      if type(delta) ~= "number" then return end
      -- over the page the wheel comes here, not to its binding. With Shift + wheel the Post key, the wheel with Shift
      -- posts and the wheel alone scrolls; with the wheel alone the Post key, it is the other way about
      local v, key = view(), Sell.Key()
      local held = IsShiftKeyDown ~= nil and IsShiftKeyDown() == true
      if (v == "sell" or v == "undercut") and Sell.CancelKey() == "CWHEEL" and IsControlKeyDown ~= nil and IsControlKeyDown() == true then
        pressKey(Sell.Cancel, true); refresh()
        return
      end
      if (v == "sell" or v == "undercut") and ((key == "SWHEEL" and held) or (key == "WHEEL" and not held)) then
        pressKey(p.bar.act.go, v == "undercut")
        return
      end
      scroll = math.max(0, scroll - delta * 44)
      refresh()
    end)
    -- while a key is being chosen: the next key pressed is it
    local catch = CreateFrame("Frame", nil, p)
    catch:SetAllPoints()
    if catch.EnableKeyboard then catch:EnableKeyboard(true) end
    if catch.SetPropagateKeyboardInput then catch:SetPropagateKeyboardInput(false) end
    local MODIFIER = { LSHIFT = true, RSHIFT = true, LCTRL = true, RCTRL = true, LALT = true, RALT = true, LMETA = true, RMETA = true, UNKNOWN = true }
    catch:SetScript("OnKeyDown", function(_, key)
      if type(key) ~= "string" or MODIFIER[key] then return end
      if key ~= "ESCAPE" then
        local full = ((IsAltKeyDown and IsAltKeyDown()) and "ALT-" or "") .. ((IsControlKeyDown and IsControlKeyDown()) and "CTRL-" or "") ..
          ((IsShiftKeyDown and IsShiftKeyDown()) and "SHIFT-" or "") .. key
        -- one key, one thing: given to the one, it is taken from the other
        if state.capture == "cancel" then
          Sell.SetCancelKey(full)
          if Sell.Key() == full then Sell.SetKey(nil) end
        else
          Sell.SetKey(full)
          if Sell.CancelKey() == full then Sell.SetCancelKey(nil) end
        end
      end
      state.capture = nil
      refresh()
    end)
    catch:Hide()
    p.catch = catch
    K.ground(p)
    K.size(p)

    p.views = {}
    local x = 70   -- clear of the auctioneer's portrait
    for _, v in ipairs(VIEWS) do
      if not v.hidden then
        local b = K.word(p, v[2], function() setView(v[1]); refresh() end)
        b.key = v[1]
        b:SetPoint("TOPLEFT", x, -8)
        x = x + b.w + 18
        p.views[#p.views + 1] = b
      end
    end

    p.view = CreateFrame("Frame", nil, p)   -- what shows of the rows: the rest is cut off
    p.view:SetPoint("TOPLEFT", PAD, -36)
    p.view:SetPoint("BOTTOMRIGHT", -PAD, BAR_H)
    if p.view.SetClipsChildren then p.view:SetClipsChildren(true) end
    p.view:SetScript("OnSizeChanged", function() refresh() end)
    p.content = CreateFrame("Frame", nil, p.view)
    p.content:SetPoint("TOPLEFT", 0, 0)
    p.rows = {}

    p.rule = CreateFrame("Frame", nil, p.view)
    p.rule:SetAllPoints()
    p.rule.words, p.rule.edits, p.rule.texts = {}, {}, {}
    p.rule:Hide()

    -- the bar along the bottom: what the page acts with
    local bar = CreateFrame("Frame", nil, p)
    bar:SetPoint("BOTTOMLEFT", PAD, 6)
    bar:SetPoint("BOTTOMRIGHT", -PAD, 6)
    bar:SetHeight(BAR_H - 10)
    local line = bar:CreateTexture(nil, "ARTWORK")
    K.paint(line, C.rule); line:SetPoint("TOPLEFT"); line:SetPoint("TOPRIGHT"); FA.Hair(line, "h")
    bar.sum = K.text(bar, "GameFontHighlightSmall", C.mut)
    bar.sum:SetPoint("LEFT", 0, 0)
    if bar.sum.SetWordWrap then bar.sum:SetWordWrap(false) end
    -- Post and Cancel: a button with a name, so a macro can click it. A press is one click, however the game counts it.
    local act = CreateFrame("Button", "ForeverArmourySellPost", bar)
    act.label = K.text(act, "GameFontHighlight", C.mut)
    act.label:SetPoint("LEFT")
    if act.label.SetWordWrap then act.label:SetWordWrap(false) end
    act.line = act:CreateTexture(nil, "ARTWORK")
    K.paint(act.line, C.gold); act.line:SetPoint("BOTTOMLEFT"); act.line:SetPoint("BOTTOMRIGHT"); FA.Hair(act.line, "h")
    function act.Light(self, on)
      self.line:SetShown(on)
      local c = on and C.hi or C.mut
      self.label:SetTextColor(c[1], c[2], c[3])
    end
    act:SetSize(60, 20)
    act:SetPoint("RIGHT", 0, 0)
    -- The Post key clicks it as "KEY", going down and coming up, or only one of them (a turn of the wheel may be only
    -- a coming up): acted on at the first of the two. The mouse is acted on as its button comes up; a macro's click,
    -- with no button held, either way.
    if act.RegisterForClicks then pcall(act.RegisterForClicks, act, "AnyUp", "AnyDown") end
    local last, wentDown = -1, false
    act:SetScript("OnClick", function(self, button, down)
      if not p:IsShown() then return end
      if button == "KEY" then
        if down == true then wentDown = true
        elseif wentDown then wentDown = false; return end   -- the coming up of a press already acted on
      else
        if button ~= "LeftButton" then return end   -- the other buttons would act going down and again coming up
        if down == true and IsMouseButtonDown and IsMouseButtonDown("LeftButton") then return end
        local t = GetTime and GetTime() or 0
        if t - last < 0.15 then return end
        last = t
      end
      if button == "KEY" then pressKey(self.go, view() == "undercut") elseif self.go then self.go() end
    end)
    K.dress(act)
    bar.act = act
    -- Skip, beside Post (or Cancel on the Undercut page): what the next click would act on is passed over for the session
    local pass = CreateFrame("Button", nil, bar)
    pass.label = K.text(pass, "GameFontHighlight", C.mut)
    pass.label:SetPoint("LEFT")
    pass:SetPoint("RIGHT", act, "LEFT", -8, 0)
    pass:SetScript("OnClick", function(self) if p:IsShown() and self.go then self.go(); refresh() end end)
    K.dress(pass)
    setWord(pass, "Skip", true)
    pass:Hide()
    bar.pass = pass
    -- Cancel, beside Post on the Sell page while an auction of the character's is undercut
    local also = CreateFrame("Button", nil, bar)
    also.label = K.text(also, "GameFontHighlight", C.mut)
    also.label:SetPoint("LEFT")
    if also.label.SetWordWrap then also.label:SetWordWrap(false) end
    also:SetSize(60, 20)
    also:SetPoint("RIGHT", act, "LEFT", -8, 0)
    also:SetScript("OnClick", function(self) if p:IsShown() and self.go then self.go(); refresh() end end)
    K.dress(also)
    also:Hide()
    bar.also = also
    -- The Cancel key's button: nothing to see, a name for the key (and a macro) to click. It takes down the next
    -- undercut auction from the Sell page as from the Undercut page.
    local undo = CreateFrame("Button", "ForeverArmourySellCancel", bar)
    undo:SetSize(1, 1)
    undo:SetPoint("BOTTOMLEFT", 0, 0)
    if undo.RegisterForClicks then pcall(undo.RegisterForClicks, undo, "AnyUp", "AnyDown") end
    local undoLast, undoDown = -1, false
    undo:SetScript("OnClick", function(_, button, down)
      local v = view()
      if not p:IsShown() or not (v == "sell" or v == "undercut") then return end
      if button == "KEY" then
        if down == true then undoDown = true
        elseif undoDown then undoDown = false; return end
      else
        local t = GetTime and GetTime() or 0
        if t - undoLast < 0.15 then return end
        undoLast = t
      end
      if button == "KEY" then pressKey(Sell.Cancel, true) else Sell.Cancel() end
      refresh()
    end)

    bar.name = makeEdit(bar, 180)
    bar.name:SetPoint("LEFT", 0, 0)
    bar.nameHint = K.text(bar, "GameFontHighlightSmall", C.mut)
    bar.nameHint:SetPoint("LEFT", 0, 0)
    bar.nameHint:SetText("A new list's name")
    local function addList()
      if Sell.AddList(bar.name:GetText()) then bar.name:SetText("") end
      bar.name:ClearFocus()
      refresh()
    end
    bar.name.commit = function() bar.nameHint:SetShown(bar.name:GetText() == "" and view() == "lists") end
    bar.name:SetScript("OnEditFocusGained", function() bar.nameHint:Hide() end)
    bar.name:SetScript("OnEnterPressed", addList)
    bar.addList = K.dress(K.word(bar, "Add list", addList)); setWord(bar.addList, "Add list", true)
    bar.addList:SetPoint("LEFT", 192, 0)
    bar.addList:Light(true)

    bar.skipSay = K.text(bar, "GameFontHighlightSmall", C.mut)
    bar.skipSay:SetPoint("LEFT", 0, 0)
    bar.skipSay:SetText("Leave out what has")
    bar.skipK = K.word(bar, "Worth each", function()
      local entries = {}
      for i, key in ipairs(Sell.SKIPS) do entries[i] = { key, Sell.SkipName(key), (state.skipK or "worth") == key } end
      FA.SellMenu(bar.skipK, entries, function(key) state.skipK = key end)
    end)
    bar.skipOp = K.word(bar, "under", function() state.skipOp = state.skipOp == "over" and "under" or "over"; refresh() end)
    bar.skipVal = makeEdit(bar, 90)
    local function addSkip()
      if Sell.AddSkip(state.skipK or "worth", state.skipOp == "over" and "over" or "under", bar.skipVal:GetText()) then bar.skipVal:SetText("") end
      bar.skipVal:ClearFocus()
      refresh()
    end
    bar.skipVal:SetScript("OnEnterPressed", addSkip)
    bar.skipAdd = K.dress(K.word(bar, "Add rule", addSkip)); setWord(bar.skipAdd, "Add rule", true)
    bar.skipAdd:Light(true)
    -- Share's box: a code written here to copy, or somebody's pasted in
    bar.code = makeEdit(bar, 600)
    bar.code:SetMaxLetters(0)
    bar.code:SetPoint("LEFT", 0, 0)
    bar.codeHint = K.text(bar, "GameFontHighlightSmall", C.mut)
    bar.codeHint:SetPoint("LEFT", 0, 0)
    bar.codeHint:SetText("A Sell code")
    bar.code:SetScript("OnEditFocusGained", function() bar.codeHint:Hide() end)
    bar.code:SetScript("OnTextChanged", function(self, user)
      if not user then return end
      state.share, state.shareMine, state.shareSaid, state.shareOf = self:GetText(), nil, nil, nil
      refresh()
    end)
    p.bar = bar

    local menu = CreateFrame("Frame", nil, p)
    menu:SetFrameLevel(650)
    if menu.SetClampedToScreen then menu:SetClampedToScreen(true) end
    menu:EnableMouse(true)
    local mbg = menu:CreateTexture(nil, "BACKGROUND")
    mbg:SetAllPoints(); K.paint(mbg, C.deep)
    for _, e in ipairs({ { "TOPLEFT", "TOPRIGHT", 0, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, 1 }, { "TOPLEFT", "BOTTOMLEFT", 1, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", 1, 0 } }) do
      local t = menu:CreateTexture(nil, "BORDER")
      K.paint(t, C.rule); t:SetPoint(e[1]); t:SetPoint(e[2])
      FA.Hair(t, e[3] > 0 and "w" or "h")
    end
    menu.words = {}
    menu:Hide()
    p.menu = menu
    p:Hide()

    made:SetScript("OnClick", function()
      if not FA.PartOn("sell") then FA.Print("The Sell part is off. /fa sell on turns it on."); return end
      show(true)
    end)
    if hooksecurefunc then
      hooksecurefunc(AuctionHouseFrame, "SetDisplayMode", function() if p:IsShown() then show(false) end end)
      if type(HandleModifiedItemClick) == "function" then hooksecurefunc("HandleModifiedItemClick", bagClick) end
    end
    AuctionHouseFrame:HookScript("OnHide", function() if p:IsShown() then show(false) end end)
    -- a fight over: the Post key, if it couldn't be bound or given back during it
    local ear = CreateFrame("Frame")
    ear:RegisterEvent("PLAYER_REGEN_ENABLED")
    -- Shift, Ctrl or Alt going down with the page up: its keys are bound afresh, just before the wheel or the key they
    -- are held for. What was bound as the page came up doesn't always take in the game; bound again later, it does.
    pcall(ear.RegisterEvent, ear, "MODIFIER_STATE_CHANGED")
    ear:SetScript("OnEvent", function(_, event, _, down)
      if event ~= "MODIFIER_STATE_CHANGED" then applyKey(true)
      elseif down == 1 and p:IsShown() == true then applyKey(true) end
    end)
    AuctionHouseFrame:HookScript("OnShow", function() placeTab(); if C_Timer and C_Timer.After then C_Timer.After(0, placeTab) end end)
    tab, page = made, p
    placeTab()
    if C_Timer and C_Timer.After then C_Timer.After(0, placeTab) end
  end)
  if not ok then FA.Print("The Post tab couldn't be made: " .. tostring(err)) end
  return ok and tab ~= nil
end
