--[[ The Profession Guide's windows (FA.ProfGuide, ProfGuide.lua): one at the side of the trainer's window, one at the side
     of the vendor's, one at the side of the profession window, and Professions, a window of its own with a line for each
     of the character's professions. At a trainer or a vendor with the profession window open there is one window, not
     two: their rows stand at the top of the route's, which goes beside whichever window is outermost. Each is drawn with the game's own window, buttons and fonts, and stands outside the
     window it goes with, so it covers none of that window's tabs or buttons. Its X puts it away until that window is
     opened again.

     In the trainer's list the route's recipes carry a gold mark: bright for one to learn now, faint for one that comes
     at a later skill. ]]

local ADDON, FA = ...
local G = FA.ProfGuide
local D = FA.ProfGuideData

local WIDTH, PAD, TOP, ROW = 300, 14, 32, 16
local DOT = " \194\183 "
local OK = "|cff40c040ok|r"
local LATER_MAX, THEN_MAX, GET_MAX = 6, 5, 9
local SOLD = "Sold here" .. DOT .. "need" .. DOT .. "have"

------------------------------------------------------------------------
-- a window of the game's, filled a row at a time
------------------------------------------------------------------------
local function fontString(parent, font)
  local s = parent:CreateFontString(nil, "OVERLAY", font)
  s:SetJustifyH("LEFT")
  s:SetWordWrap(false)
  return s
end

local function newWindow(name, parent)
  local ok, f = pcall(CreateFrame, "Frame", name, parent, "BasicFrameTemplateWithInset")
  if not ok or not f then
    f = CreateFrame("Frame", name, parent)
    local back = f:CreateTexture(nil, "BACKGROUND")
    back:SetAllPoints()
    back:SetColorTexture(0.06, 0.05, 0.03, 0.95)
    f.CloseButton = CreateFrame("Button", nil, f, "UIPanelCloseButton")
    f.CloseButton:SetPoint("TOPRIGHT", 2, 2)
  end
  f:SetWidth(WIDTH)
  f:SetFrameStrata("MEDIUM")
  f:EnableMouse(true)
  f.title = f.TitleText or f.TitleContainer and f.TitleContainer.TitleText
  if not f.title then
    f.title = fontString(f, "GameFontNormal")
    f.title:SetPoint("TOP", 0, -6)
  end
  f.sub = fontString(f, "GameFontHighlightSmall")
  f.sub:SetPoint("TOPRIGHT", -30, -6)
  f.lefts, f.rights, f.buttons, f.picks, f.buys = {}, {}, {}, {}, {}
  -- the rows stand on a frame of their own above the window's art, whatever layers the game's template draws in
  f.body = CreateFrame("Frame", nil, f)
  f.body:SetAllPoints()
  f.body:SetFrameLevel((tonumber(f:GetFrameLevel()) or 1) + 10)
  if f.CloseButton and f.CloseButton.SetScript then
    f.CloseButton:SetScript("OnClick", function() f.away = true; f:Hide(); G.Changed() end)   -- the others take its place, or its rows
  end

  local y, nl, nb
  function f:Begin(title, sub)
    y, nl, nb = TOP, 0, 0
    self.ways = 0
    self.title:SetText(title)
    self.sub:SetText(sub or "")
    for _, s in ipairs(self.lefts) do s:Hide() end
    for _, s in ipairs(self.rights) do s:Hide() end
    for _, b in ipairs(self.buttons) do b:Hide(); b.money:Hide() end
    for _, b in ipairs(self.picks) do b:Hide() end
    for _, b in ipairs(self.buys) do b:Hide() end
  end
  local function pair(font, rightText)
    nl = nl + 1
    local l, r = f.lefts[nl], f.rights[nl]
    if not l then
      l, r = fontString(f.body, font), fontString(f.body, "GameFontHighlightSmall")
      r:SetJustifyH("RIGHT")
      f.lefts[nl], f.rights[nl] = l, r
    end
    l:SetFontObject(font)
    l:ClearAllPoints(); r:ClearAllPoints()
    l:SetPoint("TOPLEFT", PAD, -y)
    r:SetPoint("TOPRIGHT", -PAD, -y)
    r:SetText(rightText or "")
    local taken = rightText and rightText ~= "" and (tonumber(r:GetStringWidth()) or 60) + 8 or 0
    l:SetWidth(WIDTH - 2 * PAD - taken)
    l:Show(); r:SetShown(rightText ~= nil and rightText ~= "")
    return l, r
  end
  function f:Head(text)
    y = y + 6
    local l = pair("GameFontNormalSmall")
    l:SetWordWrap(false)
    l:SetText(text)
    y = y + ROW
  end
  function f:Line(left, right, dim)
    local l, r = pair(dim and "GameFontDisableSmall" or "GameFontHighlightSmall", right)
    l:SetWordWrap(false)
    l:SetText(left)
    if dim then r:SetTextColor(0.5, 0.5, 0.5) else r:SetTextColor(1, 1, 1) end
    y = y + ROW
  end
  function f:Big(left, right)
    local l = pair("GameFontNormal", right)
    l:SetWordWrap(false)
    l:SetText(left)
    y = y + ROW + 4
  end
  function f:Note(text, red, font)
    local l = pair(font or red and "GameFontRedSmall" or "GameFontDisableSmall")
    l:SetWordWrap(true)
    l:SetText(text)
    local h = tonumber(l:GetStringHeight()) or 0
    y = y + math.max(ROW - 2, math.ceil(h) + 3)
  end
  --[[ money at the left, a button of the game's at the right ]]
  function f:Act(label, money, fn, on)
    nb = nb + 1
    local b = self.buttons[nb]
    if not b then
      b = CreateFrame("Button", nil, self.body, "UIPanelButtonTemplate")
      b.money = fontString(self.body, "GameFontHighlightSmall")
      self.buttons[nb] = b
    end
    y = y + 4
    b:SetText(label)
    b:SetSize(math.max(90, (tonumber(b.GetTextWidth and b:GetTextWidth()) or 80) + 26), 22)
    b:ClearAllPoints(); b:SetPoint("TOPRIGHT", -PAD + 2, -y)
    b:SetScript("OnClick", fn)
    b:SetScript("OnEnter", nil)
    if on == false then b:Disable() else b:Enable() end
    b:Show()
    b.money:ClearAllPoints(); b.money:SetPoint("TOPLEFT", PAD, -y - 5)
    b.money:SetText(money or ""); b.money:Show()
    y = y + 26
    return b
  end
  --[[ how far ahead the lists look: three choices in a row, the game's radio dots ]]
  function f:Reach(cap, key)
    local x, chosen = PAD, G.DB().reach
    local goal = key and G.Goal(key)
    if goal then chosen = "goal" end
    local choices = { { "step", "next step" }, { "rank", "to " .. tostring(cap or "cap") }, { "all", "to " .. G.TOP } }
    -- at the last rank its cap is the end of the route: one choice, not the same one twice
    if (tonumber(cap) or 0) >= G.TOP then
      table.remove(choices, 2)
      if chosen == "rank" then chosen = "all" end
    end
    -- a skill of your own to stop at, typed into the box after it: for the one profession the window is about
    if key then choices[#choices + 1] = { "goal", "up to" } end
    -- the box is left alone while it is being typed into: hiding it would take the typing away half done
    local typing = self.goalBox and self.goalBox.HasFocus and self.goalBox:HasFocus()
    if self.goalBox and not (typing and key) then self.goalBox:Hide() end
    for i = #choices + 1, #self.picks do self.picks[i]:Hide() end
    for i, c in ipairs(choices) do
      local b = self.picks[i]
      if not b then
        b = CreateFrame("Button", nil, self.body)
        b.dot = b:CreateTexture(nil, "ARTWORK")
        b.dot:SetTexture("Interface\\Buttons\\UI-RadioButton")
        b.dot:SetSize(14, 14); b.dot:SetPoint("LEFT", 0, 0)
        b.label = fontString(b, "GameFontHighlightSmall")
        b.label:SetPoint("LEFT", 16, 0)
        self.picks[i] = b
      end
      b.label:SetText(c[2])
      if c[1] == chosen then b.dot:SetTexCoord(0.25, 0.5, 0, 1); b.label:SetTextColor(1, 1, 1)
      else b.dot:SetTexCoord(0, 0.25, 0, 1); b.label:SetTextColor(0.6, 0.6, 0.6) end
      local w = 18 + (tonumber(b.label:GetStringWidth()) or 50)
      local wide = w + (c[1] == "goal" and 40 or 0)
      if x > PAD and x + wide > WIDTH - PAD then x = PAD; y = y + ROW + 4 end   -- no room left: a line of its own
      b:SetSize(w, 16)
      b:ClearAllPoints(); b:SetPoint("TOPLEFT", x, -y)
      if c[1] == "goal" then
        local box = self:GoalBox()
        box.key = key
        if not (box.HasFocus and box:HasFocus()) then box:SetText(tostring(G.GoalSet(key) or "")) end
        box:ClearAllPoints(); box:SetPoint("LEFT", b, "RIGHT", 8, 0)
        box:Show()
        b:SetScript("OnClick", function()
          if G.GoalSet(key) then G.SetGoal(key, G.GoalSet(key)) elseif box.SetFocus then box:SetFocus() end
        end)
      else
        b:SetScript("OnClick", function() G.SetReach(c[1], key) end)
      end
      b:Show()
      x = x + wide + 10
    end
    y = y + ROW + 4
  end
  --[[ how far ahead a vendor's buying looks: a choice of its own, apart from the route's (G.Buy). "as the route" is no
       choice made: the buying follows the route's lists, a skill of the player's own included. ]]
  function f:Buy(cap)
    local x, chosen = PAD, G.Buy() or "route"
    local choices = { { "route", "as the route" }, { "step", "next step" }, { "rank", "to " .. tostring(cap or "cap") }, { "all", "to " .. G.TOP } }
    if (tonumber(cap) or 0) >= G.TOP then
      table.remove(choices, 3)
      if chosen == "rank" then chosen = "all" end
    end
    for i, c in ipairs(choices) do
      local b = self.buys[i]
      if not b then
        b = CreateFrame("Button", nil, self.body)
        b.dot = b:CreateTexture(nil, "ARTWORK")
        b.dot:SetTexture("Interface\\Buttons\\UI-RadioButton")
        b.dot:SetSize(14, 14); b.dot:SetPoint("LEFT", 0, 0)
        b.label = fontString(b, "GameFontHighlightSmall")
        b.label:SetPoint("LEFT", 16, 0)
        self.buys[i] = b
      end
      b.label:SetText(c[2])
      if c[1] == chosen then b.dot:SetTexCoord(0.25, 0.5, 0, 1); b.label:SetTextColor(1, 1, 1)
      else b.dot:SetTexCoord(0, 0.25, 0, 1); b.label:SetTextColor(0.6, 0.6, 0.6) end
      local w = 18 + (tonumber(b.label:GetStringWidth()) or 50)
      if x > PAD and x + w > WIDTH - PAD then x = PAD; y = y + ROW + 4 end   -- no room left: a line of its own
      b:SetSize(w, 16)
      b:ClearAllPoints(); b:SetPoint("TOPLEFT", x, -y)
      b:SetScript("OnClick", function() G.SetBuy(c[1]) end)
      b:Show()
      x = x + w + 10
    end
    y = y + ROW + 4
  end
  --[[ the box a skill to stop at is typed into: Enter, or a click elsewhere, sets it; emptied, it is taken away ]]
  function f:GoalBox()
    local box = self.goalBox
    if box then return box end
    local ok
    ok, box = pcall(CreateFrame, "EditBox", nil, self.body, "InputBoxTemplate")
    if not ok or not box then box = CreateFrame("EditBox", nil, self.body) end
    box:SetSize(32, 16)
    box:SetAutoFocus(false)
    box:SetNumeric(true)
    box:SetMaxLetters(3)
    box:SetFontObject("GameFontHighlightSmall")
    -- what was typed is taken as the box is left, unless it was left by Escape or nothing in it was changed
    local function set()
      local text = tostring(box:GetText() or "")
      local same, cancelled = text == box.before, box.cancelled
      box.before, box.cancelled = nil, nil
      if not box.key or cancelled or same then return end
      local n = tonumber(text)
      if n and n > 0 then
        G.SetGoal(box.key, n)
      elseif G.Goal(box.key) then
        G.SetGoal(box.key, nil)
      end
    end
    box:SetScript("OnEditFocusGained", function() box.before = tostring(box:GetText() or "") end)
    box:SetScript("OnEnterPressed", function() box:ClearFocus() end)
    box:SetScript("OnEscapePressed", function() box.cancelled = true; box:SetText(tostring(G.GoalSet(box.key) or "")); box:ClearFocus() end)
    box:SetScript("OnEditFocusLost", set)
    self.goalBox = box
    return box
  end
  function f:End()
    self:SetHeight(y + PAD)
  end
  return f
end

--[[ A window at the side of one of the game's: to its right past `dx`, or to its left when asked or when the screen has
     no room on the right. Made on first use; away once its X is clicked, until the game's window is opened again. ]]
local sides = {}
local function sideWindow(key, host)
  local f = sides[key]
  if not f then
    f = newWindow("ForeverArmouryProf" .. key, host)
    sides[key] = f
    host:HookScript("OnHide", function() f.away = nil end)
  end
  return f
end
local function place(f, host, dx, left)
  f:ClearAllPoints()
  local right = tonumber(host:GetRight())
  local screen = UIParent and tonumber(UIParent:GetRight())
  local scale = (tonumber(host:GetEffectiveScale()) or 1) / (UIParent and tonumber(UIParent:GetEffectiveScale()) or 1)
  if not left and right and screen and (right + dx + WIDTH) * scale > screen and (tonumber(host:GetLeft()) or 0) - WIDTH - 2 >= 0 then left = true end
  if left then f:SetPoint("TOPRIGHT", host, "TOPLEFT", -2, 0) else f:SetPoint("TOPLEFT", host, "TOPRIGHT", dx, 0) end
end
local function hide(key) if sides[key] then sides[key]:Hide() end end

local trainerAt   -- below: the profession of the trainer whose window is open

--[[ At a trainer of the profession who has its next rank for the character: the rank learned in a click, in place of
     the way to a trainer. True when it drew (the button, or that it is taught here once level and skill allow). ]]
local function rankLearn(f, key, rank)
  local here = trainerAt() == key and G.RankHere()
  if not here then return false end
  if here.kind == "available" then
    f:Act("Learn " .. rank.name, G.Money(here.cost), function() G.LearnRank() end, here.can)
    if not here.can then f:Note("Your money doesn't reach it", true) end
  else
    f:Note("Taught here" .. DOT .. G.Money(here.cost))
  end
  return true
end

local function rankRows(f, key, skill, cap)
  local rank = G.NextRank(key, skill, cap)
  if not rank then return end
  f:Head("Next rank")
  f:Line(rank.name, "at " .. rank.from)
  if rank.near then f:Note((rank.can and "Learn it now: " or "") .. "your skill stops at " .. cap, true) end
  if rankLearn(f, key, rank) then return end
  local line = G.RankLine(rank)
  if line ~= "" then f:Note(line) end
  if rank.near and #G.TrainerIds(key, skill, cap) > 0 then
    f:Act("Way to the trainer", "", function() G.GoTrainer(key) end, true)
  end
end

--[[ The next rank as a step of the route: who to go to and what to learn there, with the way to them once it can be
     learned or the skill is about to stop. big: the step the route is at, the skill having stopped. ]]
local function rankStep(f, key, skill, cap, big)
  local step = G.RankStep(key, skill, cap)
  if not step then return end
  f:Note(step.text, nil, big and "GameFontNormal" or "GameFontHighlightSmall")
  if big then f:Note("Your skill stops at " .. cap .. " until you do", true)
  elseif step.rank.near then f:Note("Your skill stops at " .. cap, true) end
  if rankLearn(f, key, step.rank) then return end
  if (step.ready or step.rank.near) and #step.ids > 0 then
    f:Act("Way to the trainer", step.sub, function() G.GoRank(key) end, true)
  elseif step.sub ~= "" then
    f:Note(step.sub)
  end
end

------------------------------------------------------------------------
-- at a trainer
------------------------------------------------------------------------
local function trainerProf()
  if not GetTrainerServiceSkillLine then return nil end
  for i = 1, GetNumTrainerServices() or 0 do
    local line = GetTrainerServiceSkillLine(i)
    if line then
      for key, p in pairs(D.profs) do if p.name == line then return key end end
    end
  end
end

--[[ The profession of the trainer whose window is open, with the character's skill and cap in it; nil at no trainer,
     or at one of a profession the character hasn't. ]]
function trainerAt()
  local host = ClassTrainerFrame
  local open = host and host:IsShown() and FA.PartOn("prof") and (not IsTradeskillTrainer or IsTradeskillTrainer())
  local key = open and trainerProf()
  if not key then return nil end
  local skill, cap = G.Skill(key)
  if not skill then return nil end
  return key, skill, cap
end

--[[ What to learn from the trainer, and a click that learns it. head: the section's heading; most: how many of the
     later ones are named. ]]
local function trainerRows(f, head, most)
  local t = G.Trainer()
  f:Head(head)
  if #t.now == 0 then f:Note("Nothing on your route to learn here now") end
  for _, s in ipairs(t.now) do f:Line(s.name, G.Money(s.cost)) end
  if #t.now > 0 then
    -- what your money learns, as the click would: all of them, or the ones it reaches
    local some = t.can > 0 and t.can < #t.now
    f:Act("Learn " .. (t.can > 0 and t.can or #t.now), G.Money(some and t.canCost or t.cost), function() G.Learn() end, t.can > 0)
    if some then f:Note("Your money reaches " .. t.can .. " of " .. #t.now) end
  end
  if #t.later > 0 then
    f:Head("Later, from this trainer")
    for i = 1, math.min(#t.later, most) do f:Line(t.later[i].name, "at " .. t.later[i].at) end
    if #t.later > most then f:Line("and " .. (#t.later - most) .. " more", nil, true) end
  end
end

local routeKey   -- below: the profession whose route window stands open

--[[ Whether a window at a trainer's or a vendor's side goes to the left: the profession window is open beside it, and
     not at its left. ]]
local function awayFromBook(host)
  local book = ProfessionsFrame
  if not (book and book ~= host and book.IsShown and book:IsShown()) then return nil end
  local b, h = tonumber(book:GetLeft()), tonumber(host:GetLeft())
  return not (b and h and b < h)
end

local function drawTrainer()
  local host = ClassTrainerFrame
  local key, skill, cap = trainerAt()
  -- with the profession window's route open the trainer's rows are in it: two windows would stand on one another
  if not key or routeKey() then hide("Trainer") return end
  local f = sideWindow("Trainer", host)
  if f.away then return end
  f:Begin(D.profs[key].name .. " route", skill .. " / " .. cap)
  trainerRows(f, "Learn now", LATER_MAX)
  rankRows(f, key, skill, cap)
  f:End()
  place(f, host, 2, awayFromBook(host))
  f:Show()
end

--[[ The gold mark on a route's recipe in the trainer's list. ]]
local marks
local function markService(button)
  if not button or not button.CreateTexture then return end
  local mark = button.ForeverArmouryMark
  local name = button.name and button.name.GetText and button.name:GetText()
  local how = FA.PartOn("prof") and marks and name and marks[(name:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""))]
  if not how then
    if mark then mark:Hide() end
    return
  end
  if not mark then
    mark = button:CreateTexture(nil, "OVERLAY")
    mark:SetSize(9, 9)
    mark:SetColorTexture(1, 0.82, 0)
    if mark.SetRotation then mark:SetRotation(math.rad(45)) end
    mark:SetPoint("CENTER", button.icon or button, button.icon and "TOPLEFT" or "LEFT", 2, -2)
    button.ForeverArmouryMark = mark
  end
  mark:SetAlpha(how == "now" and 1 or 0.4)
  mark:Show()
end
local hookedTrainer
local function hookTrainer()
  if hookedTrainer or not (hooksecurefunc and ClassTrainerFrame_InitServiceButton) then return end
  hookedTrainer = true
  hooksecurefunc("ClassTrainerFrame_InitServiceButton", function(button) pcall(markService, button) end)
end
local function remark()
  local host = ClassTrainerFrame
  marks = host and host:IsShown() and FA.PartOn("prof") and G.Trainer().marks or nil
  hookTrainer()
  local box = host and host.ScrollBox
  if box and box.ForEachFrame then pcall(box.ForEachFrame, box, markService) end
end

------------------------------------------------------------------------
-- at a vendor
------------------------------------------------------------------------
--[[ What the open vendor has for the routes; nil at no vendor, or at one with nothing for them. ]]
local function vendorAt()
  local host = MerchantFrame
  local v = host and host:IsShown() and FA.PartOn("prof") and G.Vendor()
  if not v or #v.lines == 0 and #v.patterns == 0 then return nil end
  return v
end

--[[ The vendor's rows: what is sold here of what is missing, the route's patterns, what is not sold here. head: the
     first section's heading. ]]
local function vendorRows(f, v, head, cap)
  if #v.lines == 0 and head ~= SOLD then f:Head("At this vendor") end
  if head ~= SOLD then
    -- in the route's window the buying's choice is the vendor's own, under its heading
    if #v.lines > 0 then f:Head(head) end
    f:Buy(cap)
  elseif #v.lines > 0 then
    f:Head(head)
  end
  if #v.lines > 0 then
    for _, n in ipairs(v.lines) do
      f:Line(n.name, n.total .. DOT .. n.have .. (n.short == 0 and " " .. OK or n.out and " |cffff6060sold out|r" or ""))
    end
    f:Act("Buy what's missing", v.cost > 0 and G.Money(v.cost) or "", function() G.BuySupplies() end, v.cost > 0 and (GetMoney and GetMoney() or 0) > 0)
  end
  if #v.patterns > 0 then
    local own, unsure = 0, nil
    f:Head(#v.patterns == 1 and "Pattern on your route" or "Patterns on your route")
    for _, pat in ipairs(v.patterns) do
      if not pat.alt and not pat.unsure then own = own + 1 end
      if pat.unsure then unsure = unsure or pat.key end
      f:Line(pat.name, G.Money(pat.price))
      f:Note(D.profs[pat.key].name .. " " .. pat.from .. " to " .. pat.to .. (pat.alt and DOT .. "an alternative" or "") .. (pat.limited and DOT .. "limited stock" or ""))
    end
    -- which recipes are known is read from the profession's own window: until it has been opened, none is bought for you
    if unsure then f:Note("Open your " .. D.profs[unsure].name .. " window once: you may know " .. (#v.patterns == 1 and "it" or "some") .. " already", true) end
    if own > 0 then f:Act(own == 1 and "Buy the pattern" or "Buy the patterns", "", function() G.BuyPatterns() end) end
  end
  if #v.away > 0 and head == SOLD then
    f:Head("Not sold here")
    for _, n in ipairs(v.away) do f:Line(n.name, tostring(n.short), true) end
  end
end

local function drawVendor()
  local host = MerchantFrame
  local v = vendorAt()
  -- with the profession window's route open the vendor's rows are in it
  if not v or routeKey() then hide("Vendor") return end
  local f = sideWindow("Vendor", host)
  if f.away then return end
  local mine = G.Mine()
  local cap = #mine == 1 and math.max(mine[1].cap, 1) or nil
  f:Begin("Profession supplies", #mine == 1 and (D.profs[mine[1].key].name .. " " .. mine[1].skill) or "")
  f:Buy(cap)
  vendorRows(f, v, SOLD)
  f:End()
  place(f, host, 2, awayFromBook(host))
  f:Show()
end

------------------------------------------------------------------------
-- at the profession window
------------------------------------------------------------------------
local copyBox
local function showText(text)
  if not copyBox then
    copyBox = newWindow("ForeverArmouryProfCopy", UIParent)
    copyBox:SetPoint("CENTER")
    copyBox:SetFrameStrata("DIALOG")
    copyBox.edit = CreateFrame("EditBox", nil, copyBox, "InputBoxTemplate")
    copyBox.edit:SetSize(WIDTH - 2 * PAD - 6, 20)
    copyBox.edit:SetPoint("TOPLEFT", PAD + 4, -TOP - 2)
    copyBox.edit:SetAutoFocus(true)
    copyBox.edit:SetScript("OnEscapePressed", function() copyBox:Hide() end)
    if UISpecialFrames then tinsert(UISpecialFrames, "ForeverArmouryProfCopy") end
  end
  copyBox:Begin("Shopping list")
  copyBox:Note(" ")
  copyBox:Note(" ")
  copyBox:Note("Copy this (Ctrl+C), then Import it in Auctionator's Shopping tab.")
  copyBox:End()
  copyBox.edit:SetText(text)
  copyBox:Show()
  copyBox.edit:SetFocus()
  copyBox.edit:HighlightText()
end

local function send(key, skill, cap)
  local how, what = G.SendList(key, skill, cap)
  if how == "made" then FA.Print("Auctionator has the shopping list \"" .. what .. "\".")
  elseif how == "text" then showText(what)
  else FA.Print("Nothing to buy at the auction house for this stretch.") end
end

local function openProf()
  local host, T = ProfessionsFrame, C_TradeSkillUI
  if not (host and T and host:IsShown() and T.GetBaseProfessionInfo) then return nil end
  if T.IsTradeSkillLinked and T.IsTradeSkillLinked() or T.IsTradeSkillGuild and T.IsTradeSkillGuild() then return nil end
  local ok, base = pcall(T.GetBaseProfessionInfo)
  if not (ok and type(base) == "table") then return nil end
  -- the window's book page, the list of professions, shows with a profession still open: the route isn't its business
  for _, page in ipairs({ host.BookPage or false }) do
    if page then
      if not page.ForeverArmouryHooked and page.HookScript then
        page.ForeverArmouryHooked = true
        page:HookScript("OnShow", function() G.Changed() end)
        page:HookScript("OnHide", function() G.Changed() end)
      end
      if page.IsShown and page:IsShown() then return nil end
    end
  end
  return G.ByLine(base.professionID) or G.ByLine(base.parentProfessionID)
end

--[[ In a form the game won't craft in (FA.Shifted: a druid's shapes, a shaman's Ghost Wolf) the click on Craft has to
     leave the form first, and only one of the game's secure buttons may do that. So while the mouse is on Craft (or on
     Make, for the bolts later steps use) in
     such a form, a secure button lies over it: its click leaves the form (/cancelform) and then crafts, the one click
     doing both. It is laid on the screen, not tied to the window, so a fight locks nothing of the window's; it is
     never laid, moved or put away in a fight, and is put away as one begins. ]]
local cover
local function fighting() return InCombatLockdown and InCombatLockdown() and true or false end
local function uncover() if cover and not fighting() then cover:Hide() end end
local function coverCraft(b, run)
  if fighting() then return end
  if not (FA.Shifted and FA.Shifted()) then uncover() return end
  if not cover then
    local ok, made = pcall(CreateFrame, "Button", "ForeverArmouryProfCraftClick", UIParent, "SecureActionButtonTemplate")
    if not ok or not made then return end
    cover = made
    cover:RegisterForClicks("AnyUp")
    cover:SetAttribute("useOnKeyDown", false)
    cover:SetAttribute("type1", "macro")
    cover:SetAttribute("macrotext1", FA.UNFORM)
    cover:SetFrameStrata("HIGH")
    cover:SetScript("PostClick", function(self, button)
      if button == "LeftButton" and self.run then self.run() end
      uncover()
    end)
    cover:SetScript("OnLeave", uncover)
    local watch = CreateFrame("Frame")
    watch:RegisterEvent("PLAYER_REGEN_DISABLED")   -- sent before the fight locks it
    watch:SetScript("OnEvent", function() cover:Hide() end)
  end
  -- where Craft is on the screen, in the screen's own measure
  local scale = (tonumber(b:GetEffectiveScale()) or 1) / (UIParent and tonumber(UIParent:GetEffectiveScale()) or 1)
  local left, bottom = tonumber(b:GetLeft()), tonumber(b:GetBottom())
  if not (left and bottom) then return end
  cover.run = run
  cover:ClearAllPoints()
  cover:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", left * scale, bottom * scale)
  cover:SetSize((tonumber(b:GetWidth()) or 90) * scale, (tonumber(b:GetHeight()) or 22) * scale)
  cover:Show()
end

--[[ The rows both the side window and Professions draw for a step: the step, its alternatives, how its recipe is come by. ]]
local function stepRows(f, key, st, skill, big)
  local line, r = G.StepLine(key, st, skill)
  local right = "to " .. st.to
  if big then f:Big(line, right) else f:Line(line, right) end
  if not r then
    local where = G.Where(st)
    if where then f:Note(where) end
    return
  end
  if big then
    -- a craft takes from the bags alone, so the bank's share is named apart
    local can, now = G.CanMake(r), G.CanMake(r, true)
    if now > 0 then f:Note("You have the materials for " .. now .. (can > now and " (" .. (can - now) .. " more in the bank)" or ""))
    elseif can > 0 then f:Note("The materials for " .. can .. " are in the bank") end
    local _, cap = G.Skill(key)
    local plan = G.CraftPlan(key, skill, cap)
    if plan then
      local b = f:Act("Craft " .. plan.n, "", function() G.Craft(key) end, true)
      b:SetScript("OnEnter", function(self) coverCraft(self, function() G.Craft(key) end) end)
    end
    if st.alts then
      local names = {}
      for _, a in ipairs(st.alts) do names[#names + 1] = G.Recipe(key, a).name end
      f:Note("Or: " .. table.concat(names, ", "))
    end
  end
  if G.Knows(key, r) ~= true and (st.from > skill or r.src ~= "T") then
    local how = G.Source(r)
    if how then f:Note(how) end
    -- the way to whoever has it, for the first two steps that want one
    if how and (f.ways or 0) < 2 and #G.SellerIds(r) > 0 then
      f.ways = (f.ways or 0) + 1
      f:Act("Way to the seller", "", function() G.GoSeller(r) end, true)
    end
  end
end

--[[ What the later steps use that has still to be made, and gives no skill (bolts of cloth): how many as far as the
     lists look, after what is held, and a button that makes as many of them as the bags' materials allow. ]]
local MAKE_MAX = 3
local function makeRows(f, key, skill, cap)
  local list = G.NeedsOf(key, skill, cap).make
  if not list or #list == 0 then return end
  f:Head("To make for later steps" .. DOT .. "to " .. G.Reach(key, skill, cap))
  for i = 1, math.min(#list, MAKE_MAX) do
    local m = list[i]
    f:Line(m.name, tostring(m.n))
    local plan = G.MakePlan(key, m)
    local can, now = G.CanMake(m.r), G.CanMake(m.r, true)
    if now >= m.runs then
      -- all of them can be made now
    elseif now > 0 then
      f:Note("You have the materials for " .. now * m.r.makes .. (can > now and " (" .. (math.min(can, m.runs) - now) * m.r.makes .. " more in the bank)" or ""))
    elseif can > 0 then
      f:Note("The materials for " .. math.min(can, m.runs) * m.r.makes .. " are in the bank")
    else
      local parts = {}
      for _, g in ipairs(m.r.reagents) do parts[#parts + 1] = G.ItemName(g[1]) .. " ×" .. g[2] end
      f:Note("Each takes " .. table.concat(parts, ", "))
    end
    if plan then
      local item = m.id
      local b = f:Act("Make " .. plan.n * m.r.makes, "", function() G.Make(key, item) end, true)
      b:SetScript("OnEnter", function(self) coverCraft(self, function() G.Make(key, item) end) end)
    end
  end
  if #list > MAKE_MAX then f:Line("and " .. (#list - MAKE_MAX) .. " more", nil, true) end
end

--[[ The profession whose route stands at the profession window's side: the window open on a profession of the
     character's, and the route not put away by its X. ]]
function routeKey()
  local key = FA.PartOn("prof") and openProf()
  if not key or not G.Skill(key) then return nil end
  if sides.Window and sides.Window.away then return nil end
  return key
end

local function drawProf()
  local key = FA.PartOn("prof") and openProf()
  local skill, cap
  if key then skill, cap = G.Skill(key) end
  if not skill then hide("Window") return end
  local host = ProfessionsFrame
  local f = sideWindow("Window", host)
  if f.away then return end
  f:Begin(D.profs[key].name .. " route", skill .. " / " .. cap)
  -- at a trainer or a vendor with this window open, their rows come first, here: one window, nothing covered
  local tk = trainerAt()
  if tk then trainerRows(f, "At this trainer" .. (tk ~= key and DOT .. D.profs[tk].name or ""), 3) end
  local v = vendorAt()
  if v then
    local mine = G.Mine()
    vendorRows(f, v, "At this vendor" .. DOT .. "need" .. DOT .. "have", #mine == 1 and math.max(mine[1].cap, 1) or nil)
  end
  if tk or v then f:Head("Your route") end
  local steps = G.Steps(key)
  local st, at = G.StepAt(key, skill)
  local rank, ranked = G.RankStep(key, skill, cap), false
  if not st then
    f:Note("The route is done: " .. skill .. ".")
  else
    -- the next rank is a step of the route: first when the skill has stopped, else before the first step that needs it
    local first = at + 1
    if rank and rank.stopped then
      rankStep(f, key, skill, cap, true)
      ranked, first = true, at
    else
      stepRows(f, key, st, skill, true)
    end
    makeRows(f, key, skill, cap)
    local rows = {}
    if rank and not ranked and st.to > cap then rows[#rows + 1] = "rank"; ranked = true end
    for i = first, math.min(#steps, first + THEN_MAX - 1) do
      if rank and not ranked and steps[i].to > cap then rows[#rows + 1] = "rank"; ranked = true end
      rows[#rows + 1] = steps[i]
    end
    if #rows > 0 then
      f:Head("Then")
      for _, row in ipairs(rows) do
        if row == "rank" then rankStep(f, key, skill, cap, false) else stepRows(f, key, row, skill, false) end
      end
    end
    local to = G.Reach(key, skill, cap)
    local needs, shown, more, any = G.NeedsOf(key, skill, cap), 0, 0, false
    f:Head("Still to get")
    f:Reach(math.max(cap, 1), key)
    for _, n in ipairs(needs) do
      if n.short > 0 then
        any = true
        if shown < GET_MAX then
          f:Line(n.name .. (n.vendor and "  |cff7fb4ffvendor|r" or ""), tostring(n.short))
          shown = shown + 1
        else
          more = more + 1
        end
      end
    end
    if more > 0 then f:Line("and " .. more .. " more", nil, true) end
    if not any then
      f:Note(to <= skill and G.Goal(key) and ("Your skill is at the " .. to .. " you set") or #needs > 0 and "You hold everything for this stretch" or "Nothing to buy for this stretch")
    end
    if any then f:Act("Send to Auctionator", "", function() send(key, skill, cap) end) end
    if #G.ShopIds(key, skill, cap) > 0 then f:Act("Way to a vendor", "", function() G.GoVendor(key) end, true) end
  end
  if rank and not ranked then
    f:Head("Next rank")
    rankStep(f, key, skill, cap, false)
  end
  f:End()
  -- past the window's own side tabs, the widest of them; at the left when Cooking Buddy stands at the right
  local dx = 0
  local tabs = { host.ProfessionsOverviewTab or false }
  for _, tab in ipairs(host.rightProfessionTabs or {}) do tabs[#tabs + 1] = tab end
  for _, tab in ipairs(tabs) do
    if tab and tab.IsShown and tab:IsShown() then dx = math.max(dx, tonumber(tab:GetWidth()) or 0) end
  end
  dx = dx + 4
  -- beside whichever of the open windows is outermost, so it stands on neither
  local left = key == "cooking" and FA.PartOn("fishing")
  local by, byDx = host, dx
  for _, other in ipairs({ tk and ClassTrainerFrame or false, v and MerchantFrame or false }) do
    if other then
      local a, b
      if left then a, b = tonumber(by:GetLeft()), tonumber(other:GetLeft()) else a, b = tonumber(other:GetRight()), tonumber(by:GetRight()) end
      if a and b and a > b then by, byDx = other, 2 end
    end
  end
  place(f, by, byDx, left)
  f:Show()
end

------------------------------------------------------------------------
-- Professions: a window of its own
------------------------------------------------------------------------
local own
local function drawOwn()
  if not own or not own:IsShown() then return end
  if not FA.PartOn("prof") then own:Hide() return end
  local f = own
  f:Begin("Professions")
  local mine = G.Mine()
  if #mine == 0 then f:Note("This character has no profession yet.") end
  for _, m in ipairs(mine) do
    f:Head(D.profs[m.key].name .. DOT .. m.skill .. " / " .. m.cap)
    local st = G.StepAt(m.key, m.skill)
    if st then stepRows(f, m.key, st, m.skill, false) else f:Note("The route is done.") end
    local rank = G.RankStep(m.key, m.skill, m.cap)
    if rank and (rank.rank.near or rank.stopped) then
      f:Note(rank.text, nil, "GameFontHighlightSmall")
      f:Note("Your skill stops at " .. m.cap .. (rank.sub ~= "" and DOT .. rank.sub or ""), true)
    end
  end
  f:Head(" ")
  f:Note("Routes after the WoW Forever guides of " .. D.credit)
  f:End()
end

function FA.ToggleProfGuide()
  if not own then
    own = newWindow("ForeverArmouryProfessions", UIParent)
    own:SetPoint("CENTER", -200, 60)
    own:SetMovable(true)
    own:RegisterForDrag("LeftButton")
    own:SetScript("OnDragStart", function(self) self:StartMoving() end)
    own:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() end)
    own:SetClampedToScreen(true)
    if UISpecialFrames then tinsert(UISpecialFrames, "ForeverArmouryProfessions") end   -- Escape closes it
    own:Hide()
  end
  own:SetShown(not own:IsShown())
  drawOwn()
end
function FA.ProfGuideShowing() return own and own:IsShown() or false end

--[[ Every window of the part drawn again, or put away with the part off. A window that can't be drawn says so once and
     costs nothing else. ]]
local told = {}
function FA.RefreshProfGuide()
  for name, draw in pairs({ trainer = drawTrainer, marks = remark, vendor = drawVendor, window = drawProf, professions = drawOwn }) do
    local ok, err = pcall(draw)
    if not ok and not told[name] then
      told[name] = true
      FA.Print("The Profession Guide couldn't draw its " .. name .. ": " .. tostring(err))
    end
  end
end
