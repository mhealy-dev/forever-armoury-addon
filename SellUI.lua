--[[ Auction Buddy's tab in the auction house (FA.HookSellTab): a tab after the game's own, and after the Ledger's, that lays
     one page over the window, drawn with the auction house's own pieces (FA.SellLook). Tabs along its top turn its pages:
       Sell        what the bags hold, each item's price and how it stands, and the Post button
       Undercut    every auction the character has up, whether it is undercut, and the Cancel button
       Price rule  the rule prices come from, the main one or a list's own
       Lists       the lists of items that have a rule of their own
       Filters     what is left out: the quick filters, the player's own rules, and Never sell
       Share       the rules and lists as a code to send, and somebody's code taken in
       Keys        the keys that click Post and Cancel
     On Sell and Undercut a row is one line and keeps its place till the auction house is shut (Sell.Plan, Sell.Up); the
     gold one is what Post or Cancel acts on. The game's frames under the page are left as they are, as with the Ledger
     tab. A page is a list of rows (FA.SellRows builds it, so the tests can read it). The bar along the bottom holds what
     the page acts with: Post, Cancel, a new list's name, a new rule. Post is a button with a name,
     ForeverArmourySellPost, so a macro can click it: /click ForeverArmourySellPost. ]]

local _, FA = ...
local Sell = FA.Sell
local K, L = FA.TabKit, FA.SellLook

local VIEWS = { { "sell", "Sell & Cancel" },   -- at the left: the bags over the auctions; the rest at the right
  { "rule", "Price rule", right = true }, { "lists", "Lists", right = true }, { "filters", "Filters", right = true }, { "share", "Share", right = true }, { "settings", "Keys", right = true } }
local IS_VIEW = {}
for _, v in ipairs(VIEWS) do IS_VIEW[v[1]] = true end
local TOP, HEAD_H, FOOT, LABEL_W = 48, 19, 26, 190   -- the tabs above the list, its headings, the bar under it; a setting's name
--[[ The first page is two lists one over the other, each the page's whole width: what is in the bags to post, and
     under it the auctions that are up. Each is under a band that says which it is and carries its buttons; a click on
     a band folds its list away, and the other has the room. ]]
local BAN = 28
local RIGHT_COLS = { 108, 108, 84, 70 }   -- the auctions' columns after the item: lowest, the player's price, undercut, ahead
local tab, page, failed
local scroll, state = 0, {}

local function view()
  local s = FA.db.sell or Sell.Init()
  if not IS_VIEW[s.view] then s.view = "sell" end
  return s.view
end
local function setView(v) (FA.db.sell or Sell.Init()).view = v; scroll, state.lit = 0, nil; state.capture = nil end   -- a key waited for is no longer

local function qualityTone(q)
  local c = type(ITEM_QUALITY_COLORS) == "table" and ITEM_QUALITY_COLORS[q]
  if type(c) == "table" and type(c.r) == "number" then return { c.r, c.g, c.b } end
  return L.WHITE
end
local function itemName(id)
  local get = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  local name, _, quality, _, _, _, _, _, _, icon = nil, nil, nil, nil, nil, nil, nil, nil, nil, nil
  if get then name, _, quality, _, _, _, _, _, _, icon = get(id) end
  return name or ("Item " .. id), icon or false, quality
end
local function count(n, one, many) return n == 1 and ("1 " .. one) or (n .. " " .. many) end

--[[ ---- the pages' rows ---- ]]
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

--[[ The choice that narrows both pages to one list, in the Item heading: { label, open }. None while there are no lists. ]]
local function listPick()
  local lists = Sell.Lists()
  if #lists == 0 then return nil end
  local only = Sell.Only()
  return { only == nil and "All items" or only == "" and "No list" or FA.Esc(only), function(anchor)
    local entries = { { 0, "All items", only == nil } }
    for i, l in ipairs(lists) do entries[#entries + 1] = { i, FA.Esc(l.name), only == l.name } end
    entries[#entries + 1] = { -1, "No list", only == "" }
    FA.SellMenu(anchor, entries, function(i) Sell.SetOnly(i > 0 and lists[i].name or i < 0 and "" or nil); scroll = 0 end)
  end }
end

--[[ The word for the key that cancels the next undercut auction, on the Settings page: none, the mouse wheel with
     Ctrl held, or a key the player presses. ]]
local function cancelWord()
  return { state.capture == "cancel" and "Press one (Esc leaves it)" or Sell.CancelKeyName(),
    Sell.CancelKey() ~= nil or state.capture == "cancel", function(anchor)
      if state.capture then state.capture = nil; FA.RefreshSell(); return end
      local key = Sell.CancelKey()
      FA.SellMenu(anchor, { { "none", "No key", key == nil },
        { "CWHEEL", "Ctrl + mouse wheel, up or down", key == "CWHEEL" },
        { "press", "A key: press it next", key ~= nil and key ~= "CWHEEL" } }, function(k)
        if k == "press" then state.capture = "cancel" elseif k == "none" then Sell.SetCancelKey(nil) else Sell.SetCancelKey(k) end
      end)
    end }
end
--[[ What was skipped offered again, while anything is. ]]
local function skipsWord()
  local n = Sell.PassCount()
  if n == 0 then return nil end
  return { "Stop skipping " .. n, true, function() Sell.DropSkips(); FA.RefreshSell() end }
end
--[[ The word for the key that clicks Post: none, the mouse wheel, or one the player presses. ]]
local function postWord()
  return { state.capture == "post" and "Press one (Esc leaves it)" or Sell.KeyName(),
    Sell.Key() ~= nil or state.capture == "post", function(anchor)
      if state.capture then state.capture = nil; FA.RefreshSell(); return end
      local key = Sell.Key()
      FA.SellMenu(anchor, { { "none", "No key", key == nil },
        { "SWHEEL", "Shift + mouse wheel, up or down", key == "SWHEEL" },
        { "WHEEL", "Mouse wheel alone (Shift scrolls the list)", key == "WHEEL" },
        { "press", "A key: press it next", key ~= nil and not Sell.KeyIsWheel() } }, function(k)
        if k == "press" then state.capture = "post" elseif k == "none" then Sell.SetKey(nil) else Sell.SetKey(k) end
      end)
    end }
end
--[[ Check prices: one button for both lists. The price of everything in the bags is asked for first, since that is
     what a post waits for; when it is in, the price of every auction the character has up is checked, by the Ledger,
     and the auctions themselves read afresh (one after the other: the game answers one search at a time). A post goes
     ahead while the auctions are checked. While it runs the button says how many items are left. With the Ledger part
     off, or nothing up, only the bags are checked. ]]
local function checkUps()   -- the second half, once the bags' prices are in
  if not state.upsNext then return end
  local left, _, running = Sell.Checking()
  if running or left > 0 then return end
  state.upsNext = nil
  if page and page:IsShown() == true and FA.PartOn("ledger") then FA.Ledger.CheckNow() end
end
local function checkWord()
  local left, _, running = Sell.Checking()
  local up = FA.PartOn("ledger") and FA.Ledger.CheckLeft() or 0
  return { (running or left + up > 0 or state.upsNext) and ("Checking: " .. (left + up) .. " left") or "Check prices", true, function()
    setView("sell")
    if FA.PartOn("ledger") then
      if C_AuctionHouse and C_AuctionHouse.QueryOwnedAuctions then pcall(C_AuctionHouse.QueryOwnedAuctions, {}) end
      state.upsNext = true
    end
    if Sell.Check(true) == 0 then checkUps() end
    FA.RefreshSell()
  end }
end
local function saleRow(row, current, pending)
  local e = row.e
  local why, tone, dim = row.why, nil, false
  if row.state == "skip" then why, dim = "Skipped", true
  elseif row.state == "wait" then why = "Not checked"
  elseif row.state == "full" then why, tone, dim = row.put and "Posted" or (row.up .. " up: limit " .. row.rule.most), L.GOOD, true
  elseif row.state == "sent" then why, tone, dim = "Posted", L.GOOD, true
  elseif row.state == "gone" then why, dim = "Not in your bags", true
  elseif row.state == "hold" then why, dim = row.hold, true
  elseif row.state == "ask" then why, tone = "Asks first: far under usual", L.BAD end
  if current and pending then why, tone = "Posting...", nil end
  local n = row.state == "full" and row.put and row.put.qty or row.qty > 0 and row.qty or e.count
  local name = FA.Esc(e.name)
  return { kind = "cells", icon = e.icon or false, item = e, state = row.state, now = current, dim = dim,
    full = { name, why, row.list and ("List: " .. FA.Esc(row.list)) or nil },
    cells = {
      { name .. (n > 1 and (" x" .. n) or ""), qualityTone(e.quality) },
      { row.checked and (row.low and Sell.Money(row.low) or "Nobody") or "-", money = row.checked and row.low or nil },
      { row.price and Sell.Money(row.price) or "-", money = row.price },
      { row.dep and Sell.Money(row.dep) or "-", money = row.dep },
      { why or "", tone },
    } }
end
function PAGE.sell(rows)
  local plan, out = Sell.Plan()
  local key, pending = Sell.Current(plan)
  for _, row in ipairs(plan) do
    local e = row.e
    local line = saleRow(row, e.key == key, pending)
    -- a click posts it, as the Post button would if it were next; one that can't be posted, and a right-click, open
    -- its menu (its list, Never sell, Skip)
    if row.state ~= "gone" then
      line.click = function(button, f)
        if button ~= "RightButton" and (row.state == "post" or row.state == "ask") then Sell.Post(e.key); return end
        local entries, pick = itemMenu(e)
        if FA.SellMenu then FA.SellMenu(f, entries, pick) end
      end
    end
    rows[#rows + 1] = line
  end
  if #plan == 0 and Sell.Only() ~= nil then
    rows[#rows + 1] = { kind = "note", left = Sell.Only() == "" and "Nothing to sell that is in no list." or "Nothing of this list to sell." }
  elseif #plan == 0 then
    rows[#rows + 1] = { kind = "note", left = #Sell.Have() == 0 and "Nothing in your bags can be sold here." or "Everything in your bags is left out by your filters." }
  elseif out > 0 then rows[#rows + 1] = { kind = "note", left = count(out, "item is", "items are") .. " left out: see Filters." } end
end

--[[ Every auction up, and what was taken down this visit, each in its place. Undercut says Yes or No; why one that is
     undercut is left up is said under the pointer, and its row is dimmed. ]]
local DONE = { cancelled = "Cancelled", cancelling = "Cancelling...", ended = "Ended" }
function PAGE.undercut(rows)
  if not FA.PartOn("ledger") then
    rows[#rows + 1] = { kind = "note", left = "The Ledger part keeps the record of your auctions and checks their prices. /fa ledger on turns it on." }
    return
  end
  local list = Sell.Up()
  local at, pending = Sell.CurrentUp()
  for _, row in ipairs(list) do
    local rec = row.rec
    local _, icon, quality = itemName(rec.id)
    local said = DONE[row.state] or (row.kept and row.under == true and "Left up") or (row.under == true and "Yes") or (row.under == false and "No") or "-"
    local why
    if row.state == "refused" then why = "The game won't cancel it: it may have a bid, or be sold already."
    elseif row.state == nil then why = row.why or (row.standing == nil and "Not checked: Check prices") or (row.old and "Stale price: Check prices") or nil end
    local now = rec.a ~= nil and rec.a == at
    if now and pending then said = DONE.cancelling end
    local tone = (said == "Yes" and L.BAD) or ((said == "No" or said == DONE.cancelled) and L.GOOD) or nil
    local name = FA.Esc(rec.name)
    rows[#rows + 1] = { kind = "cells", icon = icon, auction = rec.a, cancel = row.cancel == true, under = row.under, now = now, dim = not row.cancel,
      full = { name, why }, tip = why ~= nil and not row.cancel or nil,
      cells = {
        { name .. ((row.left or 1) > 1 and (" x" .. row.left) or ""), qualityTone(quality) },
        { rec.low and Sell.Money(rec.low) or (row.under ~= nil and "Nobody" or "-"), money = rec.low },
        { Sell.Money(rec.price), money = rec.price },
        { said, tone, word = true, by = said == "Yes" and 1 or said == "No" and 2 or said ~= "-" and 3 or nil },
        -- how many of other sellers' items sell before it: those under its price, and those at its price put up after it
        { (row.state == nil and rec.ahead ~= nil) and tostring(rec.ahead) or "-", num = true, by = row.state == nil and rec.ahead or nil },
      },
      -- undercut and to come down: a click on it cancels it, whichever the Cancel button would take next
      click = row.cancel and function(button) if button ~= "RightButton" then Sell.Cancel(rec.a) end end or nil }
  end
  if #list == 0 then rows[#rows + 1] = { kind = "note", left = Sell.Only() ~= nil and "You have no auctions of this list up." or "You have no auctions up." } end
end

function PAGE.lists(rows)
  local lists = Sell.Lists()
  for i, l in ipairs(lists) do
    local ids = {}
    for id in pairs(l.items) do if type(id) == "number" then ids[#ids + 1] = id end end
    table.sort(ids)
    rows[#rows + 1] = { kind = "head", left = FA.Esc(l.name), right = count(#ids, "item", "items") }
    rows[#rows + 1] = { kind = "opt", left = "This list", parts = {
      { t = "button", label = next(l.rule) ~= nil and "Its price rule" or "Give it a price rule", click = function() state.ruleList = i; setView("rule"); FA.RefreshSell() end },
      { t = "button", label = "Sell only this list", click = function() Sell.SetOnly(l.name); setView("sell"); FA.RefreshSell() end },
      { t = "button", label = "Remove the list", click = function() Sell.RemoveList(i); state.ruleList = nil; FA.RefreshSell() end },
    } }
    for _, id in ipairs(ids) do
      local name, icon = itemName(id)
      rows[#rows + 1] = { kind = "line", icon = icon, left = FA.Esc(name), act = "Take out", click = function() Sell.SetList(id, nil); FA.RefreshSell() end }
    end
  end
  rows[#rows + 1] = { kind = "note", left = #lists == 0 and "No lists yet. A list can have a price rule of its own."
    or "Right-click an item on the Sell page to put it in a list." }
end

function PAGE.filters(rows)
  rows[#rows + 1] = { kind = "opt", left = "Leave out", parts = {
    { t = "tick", label = "Junk (poor quality)", on = Sell.Quick("grey"), click = function() Sell.SetQuick("grey", not Sell.Quick("grey")); FA.RefreshSell() end },
    { t = "tick", label = "Gear in an equipment set", on = Sell.Quick("sets"), click = function() Sell.SetQuick("sets", not Sell.Quick("sets")); FA.RefreshSell() end },
  } }
  local kinds, had = {}, {}
  for _, e in ipairs(Sell.Have()) do
    if e.class and e.kind and not had[e.class] then had[e.class] = true; kinds[#kinds + 1] = { e.class, e.kind } end
  end
  table.sort(kinds, function(x, y) return x[2] < y[2] end)
  for from = 1, #kinds, 4 do
    local parts = {}
    for i = from, math.min(#kinds, from + 3) do
      local class, name = kinds[i][1], kinds[i][2]
      parts[#parts + 1] = { t = "tick", label = name, on = Sell.KindOut(class), click = function() Sell.SetKind(class, not Sell.KindOut(class)); FA.RefreshSell() end }
    end
    rows[#rows + 1] = { kind = "opt", left = from == 1 and "Leave out kinds" or "", parts = parts }
  end
  rows[#rows + 1] = { kind = "head", left = "Your own rules", right = #Sell.Skips() .. " of " .. Sell.MAX_SKIPS }
  for i, r in ipairs(Sell.Skips()) do
    rows[#rows + 1] = { kind = "line", left = "Leave out: " .. Sell.SkipText(r), act = "Remove", click = function() Sell.RemoveSkip(i); FA.RefreshSell() end }
  end
  if #Sell.Skips() == 0 then rows[#rows + 1] = { kind = "note", left = "None" } end
  local never = Sell.NeverList()
  rows[#rows + 1] = { kind = "head", left = "Never sell", right = count(#never, "item", "items") }
  for _, n in ipairs(never) do
    local name, icon = itemName(n.id)
    rows[#rows + 1] = { kind = "line", icon = icon, left = FA.Esc(name), right = n.scope == "account" and "Every character" or "This character", act = "Offer again",
      click = function() Sell.SetNever(n.id, nil); FA.RefreshSell() end }
  end
  if #never == 0 then rows[#rows + 1] = { kind = "note", left = "Alt-click an item in your bags, or right-click it on the Sell page." } end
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
  local all = { { t = "button", label = "Everything", click = write(nil) } }
  for i, l in ipairs(Sell.Lists()) do all[#all + 1] = { t = "button", label = FA.Esc(l.name), click = write(i) } end
  for from = 1, #all, 5 do
    local parts = {}
    for i = from, math.min(#all, from + 4) do parts[#parts + 1] = all[i] end
    rows[#rows + 1] = { kind = "opt", left = from == 1 and "Make a code of" or "", parts = parts }
  end
  rows[#rows + 1] = { kind = "note", left = state.shareMine and "The code is in the box below. Copy it with Ctrl+C."
    or "Everything is your main price rule, your lists and your own rules. Never sell stays yours." }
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
    local parts = {}
    if #got.lists > 0 or #got.skips > 0 then parts[#parts + 1] = { t = "button", label = got.rule and "Keep your main price rule" or "Take it", click = take(false) } end
    if got.rule then parts[#parts + 1] = { t = "button", label = "Take all of it", click = take(true) } end
    rows[#rows + 1] = { kind = "opt", left = "Take it", parts = parts }
    rows[#rows + 1] = { kind = "note", left = "A list with the name of one of yours is put into it, and its rule replaces yours." }
  elseif typed ~= "" then
    rows[#rows + 1] = { kind = "note", left = "That isn't a Sell code. One starts with " .. Sell.CODE .. "." }
  else
    rows[#rows + 1] = { kind = "note", left = "Paste their code into the box below." }
  end
end

--[[ The price rule: an item of the bags at the price the rule gives it, then a line a setting. ]]
function PAGE.rule(rows)
  local lines = FA.SellRuleLines()   -- first: it settles whose rule is shown
  for _, row in ipairs((Sell.Plan())) do
    if row.price and row.state ~= "sent" and row.state ~= "gone" and Sell.ListOf(row.e.id) == state.ruleList then
      local line = saleRow(row, false)
      line.example, line.dim = true, false
      line.cells[5] = { "Example: " .. (row.why or ""), L.GREY }
      rows[#rows + 1] = line
      break
    end
  end
  for _, line in ipairs(lines) do
    if line.head then rows[#rows + 1] = { kind = "head", left = line.head }
    else rows[#rows + 1] = { kind = "opt", left = line.label, parts = line.parts } end
  end
end

--[[ The keys that click Post and Cancel. ]]
function PAGE.settings(rows)
  for _, k in ipairs({ { "Post key", postWord() }, { "Cancel key", cancelWord() } }) do
    rows[#rows + 1] = { kind = "opt", left = k[1], parts = { { t = "drop", label = k[2][1], open = k[2][3], w = 260 } } }
  end
  rows[#rows + 1] = { kind = "note", left = "They work while the Sell or the Undercut page is up." }
end

function FA.SellRows(v)
  local rows = {}
  PAGE[(v == "undercut" or IS_VIEW[v]) and v or view()](rows)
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
  if L then first.parts[2] = { t = "button", label = "Same as the main rule", click = function() Sell.ClearRule(L); FA.RefreshSell() end } end
  local lines = {
    first,
    { label = "Undercut by", parts = { W("1 copper", "cut", "one"), W("An amount", "cut", "amount"), E("cutAmount", true, { "cut", "amount" }),
      W("A share of the lowest", "cut", "pct"), E("cutPct", false, { "cut", "pct" }), T("%"), W("Nothing: match the lowest", "cut", "match") } },
    { label = "Never below", parts = { W("No floor", "floor", "none"), W("A set price", "floor", "fixed"), E("floorFixed", true, { "floor", "fixed" }),
      W("Vendor price plus", "floor", "vendor"), E("floorVendor", false, { "floor", "vendor" }), T("%"),
      W("A share of its usual price", "floor", "usual"), E("floorUsual", false, { "floor", "usual" }), T("%") } },
    { label = "Lowest is under that", parts = { W("Hold it", "under", "hold"), W("Post at the floor", "under", "floor"), W("Post at its usual price", "under", "usual") } },
    { label = "Nobody else is selling", parts = { W("A share of its usual price", "alone", "usual"), E("aloneUsual", false, { "alone", "usual" }), T("%"),
      W("A set price", "alone", "fixed"), E("aloneFixed", true, { "alone", "fixed" }) } },
    { label = "And no price history", parts = { W("The game's suggested price", "suggest", true), W("Hold it", "suggest", false) } },
    { label = "Your other characters", parts = { W("Match their price", "own", true), W("Undercut them", "own", false) } },
    { label = "Pass over the first", parts = { E("bait"), T("for sale: a small auction can be bait (1: none)") } },
    { label = "Duration", parts = { W("2 hours", "hours", 1), W("8 hours", "hours", 2), W("24 hours", "hours", 3) } },
    { label = "Keep in your bags", parts = { E("keep"), T("of each item") } },
    { label = "Have up at most", parts = { E("most"), T("of each item at once (0: no limit)") } },
    { label = "Stop posting after", parts = { E("tries"), T("unsold runs since it last sold (0: never stop)") } },
  }
  if not L then
    lines[#lines + 1] = { label = "Ask first", parts = { T("when a price is under"), E("ask"), T("% of its usual price (0: never)") } }
  end
  -- the cancel rule: when an auction that is undercut is offered for cancelling
  for _, line in ipairs({
    { head = "Cancel an undercut auction only when" },
    { label = "Items ahead of yours", parts = { W("Any", "cAhead", "any"), W("More than", "cAhead", "more"), E("cAheadN", false, { "cAhead", "more" }), T("of other sellers' items") } },
    { label = "Lowest is under yours by", parts = { W("Anything", "cGap", "any"), W("More than a share", "cGap", "pct"), E("cGapPct", false, { "cGap", "pct" }), T("%"),
      W("More than an amount", "cGap", "amount"), E("cGapAmount", true, { "cGap", "amount" }) } },
    { label = "Same price, posted after you", parts = { W("Counts as undercut", "cSame", true), W("Left alone", "cSame", false) } },
    { head = "But never when" },
    { label = "Its deposit is over", parts = { W("No limit", "cDep", "any"), W("A share of its price", "cDep", "cap"), E("cDepPct", false, { "cDep", "cap" }), T("%") } },
    { label = "It has less time left than", parts = { W("No limit", "cLeft", "any"), W("30 minutes", "cLeft", "short"), W("2 hours", "cLeft", "medium") } },
    { label = "Lowest is under your floor", parts = { W("Leave it up", "cFloor", true), W("Cancel it", "cFloor", false) } },
    { label = "Your other character sells it", parts = { W("Leave it up", "cOwn", true), W("Cancel it", "cOwn", false) } },
    { label = "It is your last one up", parts = { W("Leave it up", "cOne", true), W("Cancel it", "cOne", false) } },
    { label = "Its price is under", parts = { E("cLeast", true), T("(0: no limit)") } },
    { head = "And to post it higher" },
    { label = "Cheaper sellers are gone", parts = { W("Offer a cancel", "cUp", true), W("Leave it up", "cUp", false) } },
    { label = "Only for a gain of", parts = { E("cUpBy"), T("% or more over your price") } },
    { head = "And one about to run out, undercut or not" },
    { label = "Cancel it with under", parts = { W("Never", "cEnd", "no"), W("30 minutes left", "cEnd", "short"), W("2 hours left", "cEnd", "medium") } },
  }) do lines[#lines + 1] = line end
  return lines
end

--[[ What the bar along the bottom says and does on a page: { sum = words at its left, act = what a click of the button
     does in full, short = the button's words, on = whether it does anything, click, skip, n = how many it has to go
     through (the number on the page's tab), ask = Check prices { words, _, click }, stop = skips
     dropped, or nil }. ]]
function FA.SellBar(v)
  v = (v == "undercut" or IS_VIEW[v]) and v or view()
  if v == "sell" then
    local rows = Sell.Plan()
    local sum, nx = Sell.Sum(rows), Sell.Next(rows)
    local words = {}
    if sum.post > 0 then words[1], words[2] = "Asking " .. Sell.Money(sum.worth), "deposits " .. Sell.Money(sum.dep) end
    if sum.held > 0 then words[#words + 1] = sum.held .. " held" end
    if sum.wait > 0 then words[#words + 1] = sum.wait .. " not checked" end
    local act, on = Sell.NextText(rows)
    local _, pending = Sell.Current(rows)
    local free = nx ~= nil and Sell.Scanning() ~= "prices"
    return { sum = table.concat(words, ", "), words = words, act = act, on = on, click = Sell.Post, n = sum.post, ask = checkWord(), stop = skipsWord(),
      short = free and (pending and "Post" or nx.step == "ask" and "Yes, post it" or nx.step == "confirm" and "Confirm" or "Post") or act, skip = free and not pending and Sell.SkipNext or nil,
      aim = pending and "pending" or nx and table.concat({ nx.row.e.key, nx.step, nx.row.price, nx.row.qty }, "|") or nil }
  elseif v == "undercut" then
    local rows = Sell.Undercut()
    local n = 0
    for _, row in ipairs(rows) do if row.cancel then n = n + 1 end end
    local act, on = Sell.CancelText(rows)
    local at, pending = Sell.CurrentUp(rows)
    local free = n > 0 and not Sell.Scanning()
    return { sum = "", act = act, on = on, click = Sell.Cancel, n = n, ask = checkWord(), stop = skipsWord(),
      short = free and "Cancel auction" or act, skip = free and not pending and Sell.SkipCancel or nil, aim = pending and "pending" or at }
  end
  return { sum = "" }
end

--[[ ---- the page ---- ]]
local function viewSize()
  local v = page and page.view
  local ok, w, h = pcall(function() return v:GetWidth(), v:GetHeight() end)
  w = ok and type(w) == "number" and w > 1 and w or 768
  h = ok and type(h) == "number" and h > 1 and h or 415
  return w, h
end

--[[ The controls on the rows: kept by kind and used again at every redraw in the order they are drawn, so one under
     the mouse is never hidden between its press and its release. ]]
local MAKE = { drop = L.Drop, tick = L.Tick, button = L.Button, edit = function(p) return L.Edit(p, 44) end, text = function(p) return L.Words(p, L.NUM, L.GREY) end }
--[[ The box being typed in is done with: what it holds is kept before anything else changes, as the box may be
     another setting's the moment after. ]]
local function settleBoxes()
  for _, e in ipairs(page and page.pool.edit or {}) do if e.HasFocus and e:HasFocus() == true then e:ClearFocus() end end
end
local taken = {}
local function control(kind)
  local pool = page.pool[kind]
  taken[kind] = (taken[kind] or 0) + 1
  local c = pool[taken[kind]]
  if not c then
    c = MAKE[kind](page.content)
    if c.SetFrameLevel and page.content.GetFrameLevel then pcall(function() c:SetFrameLevel(page.content:GetFrameLevel() + 5) end) end
    pool[taken[kind]] = c
  end
  return c
end
local function place(c, x, y, h, size)   -- in the middle of a row h high
  c:ClearAllPoints()
  c:SetPoint("TOPLEFT", x, -y - math.floor((h - size) / 2))
  c:Show()
end
--[[ A setting's controls. Its choices (t = "word") are one drop-down showing the one in force, followed by the box and
     the words that are that choice's own. ]]
local function drawParts(parts, y, h)
  local x = LABEL_W
  local entries, chosen = {}, nil
  for i, p in ipairs(parts) do if p.t == "word" then entries[#entries + 1] = { i, p.label, p.on }; if p.on then chosen = i end end end
  if #entries > 0 then
    local d = control("drop")
    d:Say(chosen and parts[chosen].label or "")
    if parts[1].menu then
      d:SetScript("OnClick", function()
        local whose = { { 0, "Everything not in a list", state.ruleList == nil } }
        for i, l in ipairs(Sell.Lists()) do whose[#whose + 1] = { i, FA.Esc(l.name), state.ruleList == i } end
        FA.SellMenu(d, whose, function(key) state.ruleList = key ~= 0 and key or nil end)
      end)
    else d:SetScript("OnClick", function() FA.SellMenu(d, entries, function(i) parts[i].click() end) end) end
    place(d, x, y, h, 25)
    x = x + d.w + 8
  end
  local mine = #entries == 0   -- whether the parts being looked at belong to the choice in force
  for i, p in ipairs(parts) do
    if p.t == "word" then mine = i == chosen
    elseif p.t == "drop" then
      local d = control("drop")
      d:Say(p.label, nil, p.w); d:SetScript("OnClick", function() p.open(d) end)
      place(d, x, y, h, 25); x = x + d.w + 8
    elseif p.t == "button" or p.t == "tick" then
      local b = control(p.t)
      b:Say(p.label, p.t == "button" or p.on); b:SetScript("OnClick", function(...) settleBoxes(); p.click(...) end)
      place(b, x, y, h, p.t == "button" and 22 or 20); x = x + b.w + 8
    elseif mine and p.t == "edit" then
      local e = control("edit")
      e:SetWidth(p.w + 10)
      if not (e.HasFocus and e:HasFocus() == true) then e.commit = p.commit; e:SetText(p.text) end
      place(e, x, y, h, 20); x = x + p.w + 16
    elseif mine and p.t == "text" then
      local t = control("text")
      t:SetText(p.label)
      place(t, x, y, h, 14); x = x + L.Width(t, p.label, 6) + 8
    end
  end
end

local TITLE = { rule = "Price rule", lists = "Lists", filters = "Filters", share = "Share", settings = "Keys" }
local HEADS = { sell = { "Item", "Lowest", "Your price", "Deposit", "Status" }, undercut = { "Item", "Lowest", "Your price", "Undercut", "Ahead" } }
--[[ A click on a heading puts the list in that order, once: the prices that come in after it move nothing. Prices and
     checks go highest or latest first, words from A, and a second click turns it round. A row with nothing in that
     column goes after the rest, and junk stays last on the Sell page, where it is posted last. ]]
local function sortBy(v, col)
  local was = Sell.Sorted(v)
  local first = HEADS[v][col] == "Lowest" or HEADS[v][col] == "Your price" or HEADS[v][col] == "Deposit" or HEADS[v][col] == "Ahead"   -- money and numbers: the most first
  local desc = first
  if was and was.col == col then desc = not was.desc end
  local rows, keys = {}, {}
  PAGE[v](rows)
  local list = {}
  for i, r in ipairs(rows) do
    if r.kind == "cells" then
      local c = r.cells[col]
      local by = c.by or c.money
      if by == nil and (col == 1 or (col == 5 and v == "sell" and c[1] ~= "")) then by = c[1] end
      list[#list + 1] = { key = r.auction or r.item.key, by = by, junk = r.item ~= nil and r.item.quality == 0, i = i }
    end
  end
  table.sort(list, function(x, y)
    if x.junk ~= y.junk then return y.junk end
    if (x.by == nil) ~= (y.by == nil) then return y.by == nil end
    if x.by ~= y.by then if desc then return x.by > y.by end return x.by < y.by end
    return x.i < y.i
  end)
  for i, x in ipairs(list) do keys[i] = x.key end
  Sell.Reorder(v, keys, col, desc)
  if v == "undercut" and page.right then page.right.scroll = 0 else scroll = 0 end
  FA.RefreshSell()
end
local function drawHeads(v, rows, width, down)   -- down: how far under the tabs; nil: the list is folded away, and has none
  local sorted = HEADS[v] and (Sell.Sorted(v) or { col = 1 })
  local names = HEADS[v] or (rows[1] and rows[1].example and HEADS.sell) or { TITLE[v] }
  local at = L.Columns(width, #names)
  for i, h in ipairs(page.heads) do
    h:SetShown(names[i] ~= nil and down ~= nil)
    if names[i] and down then
      h:Say(names[i], HEADS[v] and function() sortBy(v, i) end or nil, sorted and sorted.col == i and (sorted.desc and "desc" or "asc") or nil)
      h:ClearAllPoints(); h:SetPoint("TOPLEFT", 2 + at[i][1], -TOP - down)
      h:SetWidth(#names == 1 and width or at[i][2])
    end
  end
  local pick = down and HEADS[v] and listPick()
  page.pick:SetShown(pick ~= nil)
  if pick then
    page.pick.label:SetText(pick[1])
    page.pick:SetSize(L.Width(page.pick.label, pick[1]) + 16, 17)
    page.pick:ClearAllPoints(); page.pick:SetPoint("RIGHT", page.heads[1], "RIGHT", -6, 0)
    page.pick:SetScript("OnClick", function() pick[2](page.pick) end)
  end
end

--[[ The lower list of the first page: the auctions that are up, drawn as the bags' rows are. Where its gold row is:
     { the auction, how far down the list, its height, its icon }. ]]
local function rollRight(to)
  local R = page.right
  local _, viewH = (function() local ok, w, h = pcall(function() return R.view:GetWidth(), R.view:GetHeight() end); return w, ok and type(h) == "number" and h > 1 and h or 415 end)()
  page.menu:Hide()
  R.scroll = math.max(0, math.min(to, (R.total or 0) - viewH))
  R.content:ClearAllPoints()
  R.content:SetPoint("TOPLEFT", 0, R.scroll)
  R.bars:Set(R.scroll, R.total or 0, viewH)
end
local function drawRight(rows, x, width, viewH, top)   -- top: how far down the page its headings are; nil: folded away
  local R = page.right
  local sorted = Sell.Sorted("undercut") or { col = 1 }
  local at = L.Columns(width, #HEADS.undercut, RIGHT_COLS)
  for i, h in ipairs(R.heads) do
    h:Say(HEADS.undercut[i], function() sortBy("undercut", i) end, sorted.col == i and (sorted.desc and "desc" or "asc") or nil)
    h:ClearAllPoints(); h:SetPoint("TOPLEFT", x + at[i][1], -(top or 0))
    h:SetWidth(at[i][2]); h:SetShown(top ~= nil)
  end
  local y, lit = 0, nil
  for i, r in ipairs(rows) do
    local f = R.rows[i]
    if not f then f = L.Row(R.content); R.rows[i] = f end
    local h = L.HEIGHT[r.kind]
    r.odd = i % 2 == 1
    if r.kind == "cells" then r.cols = RIGHT_COLS end
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", 0, -y)
    f:SetSize(width, h)
    L.Draw(f, r, width)
    f.click = r.click and function(button) r.click(button, f) end or nil
    f.lit = r.kind == "cells" or nil
    f:EnableMouse(f.click ~= nil or f.lit == true)
    f:Show()
    if r.now then lit = { r.auction, y, h, r.icon } end
    y = y + h
  end
  for i = #rows + 1, #R.rows do R.rows[i]:Hide() end
  if lit and R.lit ~= lit[1] then
    if lit[2] < R.scroll then R.scroll = lit[2] elseif lit[2] + lit[3] > R.scroll + viewH then R.scroll = lit[2] + lit[3] - viewH end
  end
  R.lit = lit and lit[1] or nil
  R.scroll = math.max(0, math.min(R.scroll, y - viewH))
  R.content:SetSize(width, math.max(1, y))
  R.content:ClearAllPoints()
  R.content:SetPoint("TOPLEFT", 0, R.scroll)
  R.total = y
  R.bars:Set(R.scroll, y, viewH)
  return lit
end
--[[ A click of the bar's button acts on the row that is lit, and on no other. What is next may have changed since the
     page was drawn (the answer to the last post came while the mouse was down, a price grew old): then the page is
     drawn as things are now, and the next click is for what it shows. ]]
local aims = {}
local function aimed(v, act)
  if not act then return nil end
  return function()
    if (view() == v or (v == "undercut" and view() == "sell")) and FA.SellBar(v).aim ~= aims[v] then FA.RefreshSell(); return nil end
    return act()
  end
end
local function drawBar(v, b)
  local bar = page.bar
  bar.purse:Set(GetMoney and GetMoney() or 0, 152)
  for _, x in ipairs({ bar.act2, bar.pass2 }) do x:Hide() end
  local right = 4
  local function put(x, on)
    x:SetShown(on)
    if on then x:ClearAllPoints(); x:SetPoint("RIGHT", -right, 0); right = right + x.w + 4 end
  end
  bar.act.go = aimed(v, b.click)
  if b.act then bar.act:Say(b.short, b.on, 158) end
  put(bar.act, b.act ~= nil)
  bar.pass.go = b.skip and aimed(v, b.skip)
  bar.pass:Say("Skip", b.skip ~= nil)
  put(bar.pass, b.act ~= nil)
  if b.ask then bar.ask.go = b.ask[3]; bar.ask:Say(b.ask[1], true, 112) end
  put(bar.ask, b.ask ~= nil)
  if b.stop then bar.stop.go = b.stop[3]; bar.stop:Say(b.stop[1], true) end
  put(bar.stop, b.stop ~= nil)
  -- as much of it as there is room for, in whole pieces
  local room, words, n = math.max(1, (viewSize()) + 22 - right - 8), b.words or {}, #(b.words or {})
  bar.sum:SetWidth(0)
  repeat
    local said = L.Coins(table.concat(words, ", ", 1, n))
    bar.sum:SetText(said)
    n = n - 1
  until n < 1 or L.Width(bar.sum, said) <= room
  bar.sum:SetWidth(room)
  local listing, ruling, sharing = v == "lists", v == "filters", v == "share"
  for _, x in ipairs({ bar.name, bar.nameSay, bar.addList }) do x:SetShown(listing) end
  for _, x in ipairs({ bar.skipSay, bar.skipK, bar.skipOp, bar.skipVal, bar.skipAdd }) do x:SetShown(ruling) end
  bar.code:SetShown(sharing); bar.codeSay:SetShown(sharing)
  if sharing then bar.code:SetWidth(math.max(120, (viewSize()) + 22 - 230)) end
  if ruling then
    local key = Sell.SKIP[state.skipK] and state.skipK or "worth"
    bar.skipK:Say(Sell.SkipName(key), nil, 130)
    bar.skipOp:Say(state.skipOp == "over" and "over" or "under", nil, 74)
  end
end

--[[ The first page's buttons. Skip and Post are on the bags' band and Skip and Cancel on the auctions'; the bar under
     the lists has what the bags are asked for at the left, and at the right Check prices, which checks both lists, and
     what was skipped offered again. ]]
local function drawBars(bs, bu)
  local bar, ban = page.bar, page.ban
  bar.purse:Set(GetMoney and GetMoney() or 0, 152)
  local function at(x, point, to, toPoint, dx) x:ClearAllPoints(); x:SetPoint(point, to, toPoint, dx, 0); x:Show() end
  bar.act.go = aimed("sell", bs.click)
  bar.act:Say(bs.short or "Post", bs.on, 104); at(bar.act, "RIGHT", ban.post, "RIGHT", -4)
  bar.pass.go = bs.skip and aimed("sell", bs.skip)
  bar.pass:Say("Skip", bs.skip ~= nil); at(bar.pass, "RIGHT", bar.act, "LEFT", -4)
  bar.act2:Say(bu.short or "Cancel", bu.on, 104); at(bar.act2, "RIGHT", ban.cancel, "RIGHT", -4)
  bar.pass2.go = bu.skip and aimed("undercut", bu.skip)
  bar.pass2:Say("Skip", bu.skip ~= nil); at(bar.pass2, "RIGHT", bar.act2, "LEFT", -4)
  -- each band's count ends where its Skip begins, however long the words on the button beside it
  for band, skip in pairs({ post = bar.pass, cancel = bar.pass2 }) do
    ban[band].count:ClearAllPoints(); ban[band].count:SetPoint("RIGHT", skip, "LEFT", -10, 0)
  end
  bar.ask.go = bs.ask[3]; bar.ask:Say(bs.ask[1], true, 112); at(bar.ask, "RIGHT", bar, "RIGHT", -4)
  local used = 4 + (bar.ask.w or 112) + 4
  local stop = bs.stop or bu.stop
  bar.stop:SetShown(stop ~= nil)
  if stop then bar.stop.go = stop[3]; bar.stop:Say(stop[1], true); at(bar.stop, "RIGHT", bar.ask, "LEFT", -4); used = used + (bar.stop.w or 100) + 4 end
  -- what the bags are asked for, as much of it as there is room for, in whole pieces
  local room, words, n = math.max(1, (viewSize()) + 22 - used - 8), bs.words or {}, #(bs.words or {})
  bar.sum:SetWidth(0)
  repeat
    local said = L.Coins(table.concat(words, ", ", 1, n))
    bar.sum:SetText(said)
    n = n - 1
  until n < 1 or L.Width(bar.sum, said) <= room
  bar.sum:SetWidth(room)
  for _, x in ipairs({ bar.name, bar.nameSay, bar.addList, bar.skipSay, bar.skipK, bar.skipOp, bar.skipVal, bar.skipAdd, bar.code, bar.codeSay }) do x:Hide() end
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

--[[ The Post key posts and the Cancel key cancels, from whichever page is up: the page turns to the two lists. ]]
local function pressPost()
  local did = pressKey(aimed("sell", Sell.Post), false)
  if did ~= false and view() ~= "sell" then setView("sell"); FA.RefreshSell() end
end
local function pressCancel(key)
  local did
  local act = aimed("undercut", Sell.Cancel)
  if key then did = pressKey(act, true) else did = act() end
  if did ~= false and view() ~= "sell" then setView("sell") end
  FA.RefreshSell()
end

local show
--[[ auto: drawn again for news of the game's, not for the player's act: a menu the player has open stays open. ]]
local heldBack = false
local drawNow
local function refresh(auto)
  Sell.Still(true)   -- nothing changes while the page is drawn: the list of auctions is worked out once for all of it
  local ok, err = pcall(drawNow, auto)
  Sell.Still(false)
  if not ok then error(err, 0) end
end
drawNow = function(auto)
  checkUps()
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
  local split = v == "sell"
  local bars = { sell = FA.SellBar("sell"), undercut = FA.SellBar("undercut") }
  for _, b in ipairs(page.views) do
    local n = b.key == "sell" and (bars.sell.n or 0) + (bars.undercut.n or 0) or 0
    b:Say(b.name .. (n > 0 and (" (" .. n .. ")") or ""), b.key == v)
  end
  aims.sell, aims.undercut = bars.sell.aim, bars.undercut.aim
  -- the first page's two lists, one over the other, or one list the page's height
  local R = page.right
  local s = FA.db.sell or Sell.Init()
  local fold = split and (s.fold == "sell" or s.fold == "undercut") and s.fold or nil
  local ph = page.GetHeight and page:GetHeight() or 0
  ph = type(ph) == "number" and ph > 300 and ph or (TOP + HEAD_H + 3 + 415 + FOOT + 1)
  -- how far down the page: the bags' headings, the auctions' band; how tall the bags' list is
  local y1 = TOP + BAN
  local lists = ph - FOOT - 1 - TOP - 2 * BAN - 2 * (HEAD_H + 3) - 2
  local h1 = fold == "sell" and 0 or fold == "undercut" and (lists + HEAD_H + 3) or math.max(L.ROW, math.floor(lists / 2 / L.ROW) * L.ROW)
  local y2 = fold == "sell" and y1 or (y1 + HEAD_H + 3 + h1 + 2)
  local h2 = math.max(1, ph - FOOT - 1 - (y2 + BAN + HEAD_H + 3))
  local shape = split and table.concat({ "stack", fold or "", ph }, ":") or "one"
  if page.shape ~= shape then
    page.shape = shape
    page.inset:ClearAllPoints(); page.inset:SetPoint("TOPLEFT", 1, -TOP - (split and BAN or 0)); page.inset:SetPoint("BOTTOMRIGHT", -2, FOOT - 2)
    page.view:ClearAllPoints(); page.bars:ClearAllPoints()
    if split then
      local under = ph - (y1 + HEAD_H + 3 + h1)   -- the bags' list's foot, from the page's
      page.view:SetPoint("TOPLEFT", 2, -y1 - HEAD_H - 3); page.view:SetPoint("BOTTOMRIGHT", -24, under)
      page.bars:SetPoint("TOPRIGHT", -5, -y1 - HEAD_H - 2); page.bars:SetPoint("BOTTOMRIGHT", -5, under + 1)
      R.view:ClearAllPoints(); R.view:SetPoint("TOPLEFT", 2, -y2 - BAN - HEAD_H - 3); R.view:SetPoint("BOTTOMRIGHT", -24, FOOT + 1)
      R.bars:ClearAllPoints(); R.bars:SetPoint("TOPRIGHT", -5, -y2 - BAN - HEAD_H - 2); R.bars:SetPoint("BOTTOMRIGHT", -5, FOOT + 2)
      for _, ban in ipairs({ page.ban.post, page.ban.cancel }) do ban:ClearAllPoints(); ban:SetHeight(BAN - 3) end
      page.ban.post:SetPoint("TOPLEFT", 3, -TOP - 1); page.ban.post:SetPoint("RIGHT", -4, 0)
      page.ban.cancel:SetPoint("TOPLEFT", 3, -y2 - 1); page.ban.cancel:SetPoint("RIGHT", -4, 0)
    else
      page.view:SetPoint("TOPLEFT", 2, -TOP - HEAD_H - 3); page.view:SetPoint("BOTTOMRIGHT", -24, FOOT + 1)
      page.bars:SetPoint("TOPRIGHT", -5, -TOP - HEAD_H - 2); page.bars:SetPoint("BOTTOMRIGHT", -5, FOOT + 2)
    end
    for _, x in ipairs({ page.view, page.bars }) do x:SetShown(fold ~= "sell") end
    for _, x in ipairs({ R.view, R.bars }) do x:SetShown(split and fold ~= "undercut") end
    for _, x in ipairs({ page.ban.post, page.ban.cancel }) do x:SetShown(split) end
    if not split then for _, h in ipairs(R.heads) do h:Hide() end end
  end
  local rows = FA.SellRows(v)
  local width, viewH = viewSize()
  if split then viewH = fold == "sell" and 100000 or h1 end
  drawHeads(v, rows, width, (not split and 0) or (fold ~= "sell" and BAN) or nil)
  local y, lit = 0, nil
  taken = {}
  for i, r in ipairs(rows) do
    local f = page.rows[i]
    if not f then f = L.Row(page.content); page.rows[i] = f end
    local h = L.HEIGHT[r.kind]
    r.odd = i % 2 == 1
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", 0, -y)
    f:SetSize(width, h)
    L.Draw(f, r, width)
    f.click = r.click and function(button) r.click(button, f) end or nil
    f.lit = r.kind == "cells" and not r.example or nil
    if r.act then   -- a line's own button does what it does; the line itself is only read
      local b = control("button")
      b:Say(r.act, true, 100); b:SetScript("OnClick", function(...) settleBoxes(); r.click(...) end)
      place(b, width - 108, y, h, 22)
      f.click = nil
    end
    if r.parts then drawParts(r.parts, y, h) end
    f:EnableMouse(f.click ~= nil or f.lit == true)
    f:Show()
    if r.now then lit = { r.auction or r.item.key, y, h, r.icon } end
    y = y + h
  end
  for i = #rows + 1, #page.rows do page.rows[i]:Hide() end
  for kind, pool in pairs(page.pool) do for i = (taken[kind] or 0) + 1, #pool do pool[i]:Hide() end end
  -- the row acted on is brought into view when it becomes another one; where the player scrolls to meanwhile is theirs
  if lit and state.lit ~= lit[1] then
    if lit[2] < scroll then scroll = lit[2] elseif lit[2] + lit[3] > scroll + viewH then scroll = lit[2] + lit[3] - viewH end
  end
  state.lit = lit and lit[1] or nil
  scroll = math.max(0, math.min(scroll, y - viewH))
  page.content:SetSize(width, math.max(1, y))
  page.content:ClearAllPoints()
  page.content:SetPoint("TOPLEFT", 0, scroll)
  page.total = y
  page.bars:Set(scroll, y, viewH)
  if not split then drawBar(v, bars[v] or FA.SellBar(v)); return end

  local litR = drawRight(FA.SellRows("undercut"), 2, width, fold == "undercut" and 100000 or h2, fold ~= "undercut" and (y2 + BAN) or nil)
  local bs, bu = bars.sell, bars.undercut
  page.ban.post:Say("from your bags", (bs.n or 0) .. " ready", fold == "sell")
  page.ban.cancel:Say("your auctions", (bu.n or 0) .. " undercut", fold == "undercut")
  drawBars(bs, bu)
  -- the figure, in his window over the auctioneer's portrait: he takes what is posted across and what is cancelled back
  local B = page.buddy
  if not B then return end
  local posting, cancelling = bs.aim == "pending", bu.aim == "pending"
  if posting and not state.posting and lit then B.Post(lit[4] or 134400) end
  if cancelling and not state.cancelling and litR then B.Cancel(litR[4] or 134400) end
  state.posting, state.cancelling = posting, cancelling
  local left, _, running = Sell.Checking()
  local scanning = running == true or (left or 0) > 0 or (FA.PartOn("ledger") and FA.Ledger.CheckLeft() > 0) or false
  if scanning and not posting and not cancelling then B.Scan() elseif state.scanning and not scanning then B.Found((bu.n or 0) > 0) end
  state.scanning = scanning
  B.Rest((bs.n or 0) == 0 and (bu.n or 0) == 0 and not scanning and not posting and not cancelling)
end
FA.RefreshSell = refresh
local function roll(to)   -- the list moved, nothing on it drawn again
  local _, viewH = viewSize()
  page.menu:Hide()
  scroll = math.max(0, math.min(to, (page.total or 0) - viewH))
  page.content:ClearAllPoints()
  page.content:SetPoint("TOPLEFT", 0, scroll)
  page.bars:Set(scroll, page.total or 0, viewH)
end

--[[ A list that drops from a word or a row: a word a choice, the one in force lit; a click picks it and shuts the
     list, and so does anything else that redraws the page. ]]
function FA.SellMenu(anchor, entries, pick)
  if not page then return end
  settleBoxes()
  local menu = page.menu
  if menu:IsShown() == true and menu.anchor == anchor then menu:Hide(); return end
  local widest = 0
  for i, e in ipairs(entries) do
    local b = menu.words[i]
    if not b then
      b = L.Choice(menu)
      b:SetPoint("TOPLEFT", 8, -8 - (i - 1) * 20)
      menu.words[i] = b
    end
    b:Say(e[2], e[3])
    b:SetScript("OnClick", function() settleBoxes(); menu:Hide(); pick(e[1]); refresh() end)
    b:Show()
    widest = math.max(widest, b.w)
  end
  for i = #entries + 1, #menu.words do menu.words[i]:Hide() end
  for i = 1, #entries do menu.words[i]:SetSize(widest, 20) end
  menu:SetSize(widest + 16, #entries * 20 + 18)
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
  K.wrapTab(tab)   -- past the window's edge: a row of its own (after the Ledger's tab, when that is there already)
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
    made:SetText("Auction Buddy")   -- not "Sell": the game has a Sell tab of its own, and Auctionator a Selling
    if PanelTemplates_TabResize then pcall(PanelTemplates_TabResize, made, 20, nil, 70, 120) end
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
        pressCancel(true)
        return
      end
      if (v == "sell" or v == "undercut") and ((key == "SWHEEL" and held) or (key == "WHEEL" and not held)) then
        pressPost()
        return
      end
      local R = p.right
      if view() == "sell" and R and R.view.IsMouseOver and R.view:IsMouseOver() == true then rollRight(R.scroll - delta * L.ROW * 2) else roll(scroll - delta * L.ROW * 2) end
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
    K.ground(p, L.Stone)
    K.size(p)

    -- the tabs: Sell and Undercut after the auctioneer's portrait, the settings against the right edge
    local tabs = CreateFrame("Frame", nil, p)
    tabs:SetPoint("TOPLEFT"); tabs:SetPoint("TOPRIGHT"); tabs:SetHeight(TOP)
    p.views = {}
    local prev
    for _, v in ipairs(VIEWS) do
      local b = L.Tab(tabs)
      b.key, b.name = v[1], v[2]
      b:SetScript("OnClick", function() settleBoxes(); setView(v[1]); refresh() end)
      p.views[#p.views + 1] = b
      if not v.right then
        if prev then b:SetPoint("BOTTOMLEFT", prev, "BOTTOMRIGHT", 1, 0) else b:SetPoint("BOTTOMLEFT", 226, 0) end
        prev = b
      end
    end
    prev = nil
    for i = #VIEWS, 1, -1 do
      if VIEWS[i].right then
        local b = p.views[i]
        if prev then b:SetPoint("BOTTOMRIGHT", prev, "BOTTOMLEFT", -1, 0) else b:SetPoint("BOTTOMRIGHT", -10, 0) end
        prev = b
      end
    end

    local inset = L.Inset(p)
    p.inset = inset
    inset:SetPoint("TOPLEFT", 1, -TOP); inset:SetPoint("BOTTOMRIGHT", -2, FOOT - 2)
    inset.dark:SetPoint("TOPLEFT", 3, -HEAD_H + 1); inset.dark:SetPoint("BOTTOMRIGHT", -23, 3)
    p.heads = {}
    for i = 1, #L.COLS + 1 do p.heads[i] = L.Head(p) end
    p.pick = CreateFrame("Button", nil, p)   -- in the Item heading: which list is shown
    if p.pick.SetFrameLevel and p.GetFrameLevel then pcall(function() p.pick:SetFrameLevel(p:GetFrameLevel() + 5) end) end
    p.pick.label = L.Words(p.pick, "GameFontNormalSmall", L.GOLD)
    p.pick.label:SetPoint("LEFT")
    local down = p.pick:CreateTexture(nil, "ARTWORK")
    down:SetSize(9, 8); down:SetPoint("RIGHT", 0, -1); L.art(down, "auctionhouse-ui-sortarrow")

    p.view = CreateFrame("Frame", nil, p)   -- what shows of the rows: the rest is cut off
    p.view:SetPoint("TOPLEFT", 2, -TOP - HEAD_H - 3)
    p.view:SetPoint("BOTTOMRIGHT", -24, FOOT + 1)
    if p.view.SetClipsChildren then p.view:SetClipsChildren(true) end
    p.view:SetScript("OnSizeChanged", function() refresh() end)
    p.content = CreateFrame("Frame", nil, p.view)
    p.content:SetPoint("TOPLEFT", 0, 0)
    p.rows, p.pool = {}, { drop = {}, tick = {}, button = {}, edit = {}, text = {} }
    p.bars = L.Scroll(p, function(to) roll(to) end)
    p.bars:SetPoint("TOPRIGHT", -5, -TOP - HEAD_H - 2)
    p.bars:SetPoint("BOTTOMRIGHT", -5, FOOT + 2)

    -- the lower list of the first page: the auctions that are up
    local R = { rows = {}, heads = {}, scroll = 0, total = 0 }
    for i = 1, #HEADS.undercut do R.heads[i] = L.Head(p); R.heads[i]:Hide() end
    R.view = CreateFrame("Frame", nil, p)
    if R.view.SetClipsChildren then R.view:SetClipsChildren(true) end
    R.content = CreateFrame("Frame", nil, R.view)
    R.content:SetPoint("TOPLEFT", 0, 0)
    R.bars = L.Scroll(p, function(to) rollRight(to) end)
    R.bars:SetPoint("TOPRIGHT", -5, -TOP - BAN - HEAD_H - 2)
    R.bars:SetPoint("BOTTOMRIGHT", -5, FOOT + 2)
    R.view:Hide(); R.bars:Hide()
    p.right = R
    -- each list's band: which it is, in its colour, and how many it has to go through. A click folds its list away
    -- or opens it again; the buttons on it are the bar's, laid over its right end.
    local function banner(title, c, key)
      local f = CreateFrame("Frame", nil, p)
      f:EnableMouse(true)
      f:SetScript("OnMouseUp", function()
        local s = FA.db.sell or Sell.Init()
        s.fold = s.fold ~= key and key or nil
        refresh()
      end)
      f:SetScript("OnEnter", function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, "ANCHOR_CURSOR")
        GameTooltip:SetText(self.shut and "Click to open this list" or "Click to fold this list away", 1, 1, 1)
        GameTooltip:Show()
      end)
      f:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
      f.arrow = f:CreateTexture(nil, "ARTWORK")
      f.arrow:SetSize(9, 8); f.arrow:SetPoint("LEFT", 9, 0); L.art(f.arrow, "auctionhouse-ui-sortarrow")
      local ground, edge = f:CreateTexture(nil, "BACKGROUND"), f:CreateTexture(nil, "BORDER")
      ground:SetAllPoints(); ground:SetColorTexture(c[1] * 0.22, c[2] * 0.22, c[3] * 0.22, 0.85)
      if ground.SetGradient and CreateColor then pcall(ground.SetGradient, ground, "HORIZONTAL", CreateColor(c[1] * 0.3, c[2] * 0.3, c[3] * 0.3, 0.9), CreateColor(0, 0, 0, 0.35)) end
      edge:SetPoint("TOPLEFT"); edge:SetPoint("BOTTOMLEFT"); edge:SetWidth(3); edge:SetColorTexture(c[1], c[2], c[3], 1)
      f.title = L.Words(f, "GameFontNormalLarge", c)
      f.title:SetPoint("LEFT", 24, 0); f.title:SetText(title)
      f.sub = L.Words(f, "GameFontHighlightSmall", L.GREY)
      f.sub:SetPoint("LEFT", f.title, "RIGHT", 8, -1)
      f.count = L.Words(f, L.NUM)
      f.count:SetPoint("RIGHT", -178, 0)   -- before its Skip and its Post or Cancel: drawBars puts it by the Skip
      function f.Say(self, sub, count, shut)
        self.sub:SetText(sub); self.count:SetText(count)
        self.shut = shut == true
        if self.arrow.SetRotation then pcall(self.arrow.SetRotation, self.arrow, shut and math.pi / 2 or 0) end   -- folded: it points at the band
      end
      f:Hide()
      return f
    end
    p.ban = { post = banner("Posting", { 0.30, 1, 0.23 }, "sell"), cancel = banner("Cancelling", { 1, 0.35, 0.28 }, "undercut") }
    if FA.Buddy then
      -- in the round hole the page's ground leaves for the auctioneer's portrait, inside the game's ring
      local made, buddy = pcall(FA.Buddy.New, p.back or p)
      if made then
        p.buddy = buddy
        local hole = p.hole or { 21, 1 }
        buddy.frame:SetPoint("CENTER", p.back or p, "TOPLEFT", hole[1], hole[2])
      end
    end

    -- the bar along the bottom: the purse, and what the page acts with
    local bar = CreateFrame("Frame", nil, p)
    bar:SetPoint("BOTTOMLEFT", 2, 2)
    bar:SetPoint("BOTTOMRIGHT", -2, 2)
    bar:SetHeight(22)
    -- the purse: by the tabs, after the auctioneer's portrait
    local box = CreateFrame("Frame", nil, tabs)
    box:SetPoint("BOTTOMLEFT", 58, 7); box:SetSize(160, 19)
    local rim, hole = box:CreateTexture(nil, "BACKGROUND"), box:CreateTexture(nil, "BORDER")
    rim:SetAllPoints(); rim:SetColorTexture(0.45, 0.36, 0.19, 1)
    hole:SetPoint("TOPLEFT", rim, "TOPLEFT", 1, -1); hole:SetPoint("BOTTOMRIGHT", rim, "BOTTOMRIGHT", -1, 1); hole:SetColorTexture(0, 0, 0, 1)
    bar.purse = L.Purse(box)
    bar.sum = L.Words(bar, "GameFontHighlightSmall")
    bar.sum:SetPoint("LEFT", 6, 0)
    -- Post and Cancel: a button with a name, so a macro can click it. A press is one click, however the game counts it.
    local act = L.Button(bar, "ForeverArmourySellPost")
    -- The Post key clicks it as "KEY", going down and coming up, or only one of them (a turn of the wheel may be only
    -- a coming up): acted on at the first of the two. The mouse is acted on as its button comes up; a macro's click,
    -- with no button held, either way.
    if act.RegisterForClicks then pcall(act.RegisterForClicks, act, "AnyUp", "AnyDown") end
    local last, wentDown = -1, false
    act:SetScript("OnClick", function(self, button, pressed)
      if not p:IsShown() then return end
      if button == "KEY" then
        if pressed == true then wentDown = true
        elseif wentDown then wentDown = false; return end   -- the coming up of a press already acted on
        pressPost()
        return
      end
      if button ~= "LeftButton" then return end   -- the other buttons would act going down and again coming up
      if pressed == true and IsMouseButtonDown and IsMouseButtonDown("LeftButton") then return end
      local t = GetTime and GetTime() or 0
      if t - last < 0.15 then return end
      last = t
      if self.go then self.go() end
    end)
    bar.act = act
    -- Skip: what the next click would act on is passed over. Check prices. Stop skipping.
    for _, name in ipairs({ "pass", "ask", "stop", "pass2" }) do   -- the last: Skip under the auctions
      local b = L.Button(bar)
      b:SetScript("OnClick", function(self) if p:IsShown() and self.go then self.go(); refresh() end end)
      bar[name] = b
    end
    -- Cancel, under the auctions: a name for the Cancel key (and a macro) to click. It takes down the next undercut
    -- auction, from the other pages too.
    local undo = L.Button(bar, "ForeverArmourySellCancel")
    bar.act2 = undo
    if undo.RegisterForClicks then pcall(undo.RegisterForClicks, undo, "AnyUp", "AnyDown") end
    local undoLast, undoDown = -1, false
    undo:SetScript("OnClick", function(_, button, pressed)
      local v = view()
      if not p:IsShown() or not (v == "sell" or v == "undercut") then return end
      if button == "KEY" then
        if pressed == true then undoDown = true
        elseif undoDown then undoDown = false; return end
      else
        if button ~= "LeftButton" then return end
        if pressed == true and IsMouseButtonDown and IsMouseButtonDown("LeftButton") then return end
        local t = GetTime and GetTime() or 0
        if t - undoLast < 0.15 then return end
        undoLast = t
      end
      pressCancel(button == "KEY")
    end)
    -- the pointer on Post or on Cancel: the figure makes ready
    local holding = false   -- the pointer rests on Post, and the hold is renewed
    for name, what in pairs({ act = "post", act2 = "cancel" }) do
      bar[name]:HookScript("OnEnter", function(self)
        if p.buddy and self.look.on then p.buddy.Hint(what) end
        -- about to post: the auctions' check stands back, so the click finds no search of its out, and for as long
        -- as the pointer rests there
        if what == "post" and not holding then
          local function hold()
            holding = false
            if not (p:IsShown() ~= false and self:IsShown() ~= false and self.look.on and FA.PartOn("ledger") and FA.Ledger.CheckLeft() > 0) then return end
            FA.Ledger.Hold(Sell.HOLD)
            if self.IsMouseOver and self:IsMouseOver() == true and C_Timer and C_Timer.After then holding = true; C_Timer.After(1, hold) end
          end
          hold()
        end
      end)
      bar[name]:HookScript("OnLeave", function() if p.buddy then p.buddy.Hint(nil) end end)
    end

    -- a new list's name
    bar.addList = L.Button(bar)
    bar.addList:Say("Add list", true); bar.addList:SetPoint("RIGHT", -4, 0)
    bar.name = L.Edit(bar, 170)
    bar.name:SetPoint("RIGHT", bar.addList, "LEFT", -6, 0)
    bar.nameSay = L.Words(bar, "GameFontNormalSmall", L.GOLD)
    bar.nameSay:SetPoint("RIGHT", bar.name, "LEFT", -6, 0); bar.nameSay:SetText("New list")
    local function addList()
      if Sell.AddList(bar.name:GetText()) then bar.name:SetText("") end
      bar.name:ClearFocus()
      refresh()
    end
    bar.name.commit = function() end
    bar.name:SetScript("OnEnterPressed", addList)
    bar.addList:SetScript("OnClick", addList)

    -- a new rule of the player's own
    bar.skipAdd = L.Button(bar)
    bar.skipAdd:Say("Add rule", true); bar.skipAdd:SetPoint("RIGHT", -4, 0)
    bar.skipVal = L.Edit(bar, 80)
    bar.skipVal:SetPoint("RIGHT", bar.skipAdd, "LEFT", -6, 0)
    bar.skipOp, bar.skipK = L.Drop(bar), L.Drop(bar)
    bar.skipOp:SetPoint("RIGHT", bar.skipVal, "LEFT", -6, 0)
    bar.skipK:SetPoint("RIGHT", bar.skipOp, "LEFT", -6, 0)
    bar.skipSay = L.Words(bar, "GameFontNormalSmall", L.GOLD)
    bar.skipSay:SetPoint("RIGHT", bar.skipK, "LEFT", -6, 0); bar.skipSay:SetText("Leave out")
    bar.skipK:SetScript("OnClick", function()
      local entries = {}
      for i, key in ipairs(Sell.SKIPS) do entries[i] = { key, Sell.SkipName(key), (state.skipK or "worth") == key } end
      FA.SellMenu(bar.skipK, entries, function(key) state.skipK = key end)
    end)
    bar.skipOp:SetScript("OnClick", function()
      FA.SellMenu(bar.skipOp, { { "under", "under", state.skipOp ~= "over" }, { "over", "over", state.skipOp == "over" } }, function(op) state.skipOp = op end)
    end)
    local function addSkip()
      if Sell.AddSkip(state.skipK or "worth", state.skipOp == "over" and "over" or "under", bar.skipVal:GetText()) then bar.skipVal:SetText("") end
      bar.skipVal:ClearFocus()
      refresh()
    end
    bar.skipVal.commit = function() end
    bar.skipVal:SetScript("OnEnterPressed", addSkip)
    bar.skipAdd:SetScript("OnClick", addSkip)

    -- Share's box: a code written here to copy, or somebody's pasted in
    bar.code = L.Edit(bar, 500)
    bar.code:SetMaxLetters(0)
    bar.code:SetPoint("RIGHT", -6, 0)
    bar.codeSay = L.Words(bar, "GameFontNormalSmall", L.GOLD)
    bar.codeSay:SetPoint("RIGHT", bar.code, "LEFT", -6, 0); bar.codeSay:SetText("Code")
    bar.code:SetScript("OnTextChanged", function(self, user)
      if not user then return end
      state.share, state.shareMine, state.shareSaid, state.shareOf = self:GetText(), nil, nil, nil
      refresh()
    end)
    p.bar = bar

    local menu = L.Menu(p)
    menu:SetFrameLevel(650)
    p.menu = menu
    p:Hide()

    made:SetScript("OnClick", function()
      if not FA.PartOn("sell") then FA.Print("Auction Buddy is off. /fa sell on turns it on."); return end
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
  if not ok then FA.Print("The Auction Buddy tab couldn't be made: " .. tostring(err)) end
  return ok and tab ~= nil
end
