--[[ Writes down everything the game tells an addon while your line is out, to find what it says when a fish bites.
     Nothing documented says so. /fa fishing watch starts it for the next ten casts; it does nothing otherwise.

     Kept in ForeverArmouryDB.biteWatch, written to disk by /reload: a list of casts, each a list of
     { seconds since the cast, what }, with the press that pulled the line in last. Of chat only the world's own emotes
     and system lines are kept, nobody's messages. ]]

local _, FA = ...
local Watch = {}
FA.BiteWatch = Watch

local CASTS, MOST = 10, 400
local db, say, left, cast, t0
local frame = CreateFrame("Frame")

-- a value as text; the game's secret ones can't be read or kept
local function text(v)
  if issecretvalue and issecretvalue(v) then return "secret" end
  local ok, s = pcall(tostring, v)
  return ok and type(s) == "string" and s:sub(1, 80) or "?"
end
local function note(what)
  if cast and #cast < MOST then cast[#cast + 1] = { math.floor((GetTime() - t0) * 100 + 0.5) / 100, what } end
end
local CHAT = { CHAT_MSG_MONSTER_EMOTE = true, CHAT_MSG_RAID_BOSS_EMOTE = true, CHAT_MSG_SYSTEM = true }

-- what can be asked rather than heard: noted when its answer changes
local ASK = {
  target = function() return UnitExists and UnitExists("softinteract") and (text(UnitName("softinteract")) .. " " .. text(UnitGUID("softinteract"))) or "none" end,
  channel = function() if UnitChannelInfo then local _, shown, icon, from, to = UnitChannelInfo("player"); return text(shown) .. " " .. text(icon) .. " " .. text(from) .. " " .. text(to) end end,
  tooltip = function() local l = GameTooltip and GameTooltip:IsShown() and _G.GameTooltipTextLeft1; return l and l.GetText and text(l:GetText()) or "none" end,
}
local was = {}
local function ask()
  for name, f in pairs(ASK) do
    local ok, v = pcall(f)
    v = ok and v or "?"
    if v ~= was[name] then was[name] = v; note("now " .. name .. ": " .. v) end
  end
end

local function quiet()
  frame:UnregisterAllEvents()
  frame:SetScript("OnUpdate", nil)
end
frame:SetScript("OnEvent", function(_, e, ...)
  if e:find("^CHAT_MSG") and not CHAT[e] or e:find("^COMBAT_LOG") then return end
  local list = { e }
  for i = 1, math.min(5, select("#", ...)) do list[#list + 1] = text((select(i, ...))) end
  note(table.concat(list, " | "))
end)

function Watch.start(saved, tell)
  db, say, left = saved, tell, CASTS
  db.biteWatch = {}
  say("watching your next " .. CASTS .. " casts. Fish as you always do, and let a fish bite each time.")
end

-- the line going out (true) or coming in (false)
function Watch.line(out)
  if out and left then
    cast, t0, was = {}, GetTime(), {}
    db.biteWatch[#db.biteWatch + 1] = cast
    if frame.RegisterAllEvents then frame:RegisterAllEvents() end
    frame:SetScript("OnUpdate", ask)
  elseif cast and not out then
    note("line in")
    local this = cast
    -- a second more: whether it was landed, or got away
    C_Timer.After(1, function()
      if cast ~= this then return end
      quiet(); cast = nil
      left = left - 1
      if left <= 0 then left = nil; say("watched " .. CASTS .. " casts. Type /reload to write them down.") end
    end)
  end
end
