-- Written by tools/cooldowns.py from the client's tables of build 1.60.1.71427: don't edit it by hand.
-- The profession recipes with a cooldown of an hour or more, and the items whose use has one of three hours or more.
-- secs: the cooldown; skill: the profession; group: recipes the game puts on cooldown together.
local _, FA = ...
FA.CooldownSpells = {
  { spell = 4073, name = "Mechanical Dragonling", secs = 3600, skill = "Engineering" },
  { spell = 11479, name = "Transmute: Iron to Gold", secs = 3600, skill = "Alchemy" },
  { spell = 11480, name = "Transmute: Mithril to Truesilver", secs = 3600, skill = "Alchemy" },
  { spell = 12749, name = "Mithril Mechanical Dragonling", secs = 3600, skill = "Engineering" },
  { spell = 17187, name = "Transmute: Arcanite", secs = 169200, skill = "Alchemy", group = "Transmute" },
  { spell = 17559, name = "Transmute: Air to Fire", secs = 82800, skill = "Alchemy", group = "Transmute" },
  { spell = 17560, name = "Transmute: Fire to Earth", secs = 82800, skill = "Alchemy", group = "Transmute" },
  { spell = 17561, name = "Transmute: Earth to Water", secs = 82800, skill = "Alchemy", group = "Transmute" },
  { spell = 17562, name = "Transmute: Water to Air", secs = 82800, skill = "Alchemy", group = "Transmute" },
  { spell = 17563, name = "Transmute: Undeath to Water", secs = 82800, skill = "Alchemy", group = "Transmute" },
  { spell = 17564, name = "Transmute: Water to Undeath", secs = 82800, skill = "Alchemy", group = "Transmute" },
  { spell = 17565, name = "Transmute: Life to Earth", secs = 82800, skill = "Alchemy", group = "Transmute" },
  { spell = 17566, name = "Transmute: Earth to Life", secs = 82800, skill = "Alchemy", group = "Transmute" },
  { spell = 18560, name = "Mooncloth", secs = 342000, skill = "Tailoring" },
  { spell = 19804, name = "Arcanite Dragonling", secs = 3600, skill = "Engineering" },
  { spell = 22430, name = "Refined Scale of Onyxia", secs = 7200, skill = "Alchemy" },
  { spell = 1317279, name = "Transmute: Legionite", secs = 169200, skill = "Alchemy", group = "Transmute" },
}
FA.CooldownItems = {
  { item = 8703, name = "Signet of Expertise", secs = 10800 },
  { item = 15846, name = "Salt Shaker", secs = 255600 },
  { item = 17716, name = "Snowmaster 9000", secs = 82800 },
  { item = 18984, name = "Dimensional Ripper - Everlook", secs = 14400 },
  { item = 18986, name = "Ultrasafe Transporter: Gadgetzan", secs = 14400 },
  { item = 19697, name = "Bounty of the Harvest", secs = 43200 },
  { item = 21540, name = "Elune's Lantern", secs = 86400 },
  { item = 228166, name = "Key to the Kingdom", secs = 172800 },
  { item = 260819, name = "EZ-Thro Field Transporter: Gadgetzan", secs = 14400 },
  { item = 260820, name = "SAF-T Emergency Ripper: Everlook", secs = 14400 },
  { item = 260821, name = "EZ and SAF Field Transporter: Mt. Hyjal", secs = 14400 },
  { item = 260823, name = "Dimensional Transporter - Mt. Hyjal", secs = 14400 },
  { item = 273049, name = "Archmagister's Faceted Pendant", secs = 21600 },
}
