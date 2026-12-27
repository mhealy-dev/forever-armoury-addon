#!/usr/bin/env python3
"""Writes Data/Cooldowns.lua, the profession recipes and the items with a long cooldown, from the client's tables.

    python tools/cooldowns.py --site PATH     PATH: a checkout of mhealy-dev/forever-armoury

It reads the tables the site's refresh leaves in PATH/tools/wago/<build>/ (the build is tools/game-build.txt's):
a profession's spells (SkillLineAbility, of a SkillLine that is a profession) and each one's cooldown (SpellCooldowns:
the longer of its own and its category's), and the items whose use has one (ItemEffect, ItemXItemEffect; an item
that teaches a recipe is left out). A recipe is kept from an hour up, an item from three: the Cooldowns part lists
them for every character. A profession's spell that makes no item (SpellEffect: no create-item effect; the
summoning of a Mechanical Dragonling, which the tables hang on Engineering) is no recipe and is left out. Recipes whose cooldown is their category's and whose names start alike ("Transmute: ")
are one group: the game puts them all on cooldown together. OTHER names the spells with a long cooldown
that are to do with professions and are no recipe of one (Dedicated Study, a point of skill a day in the lowest
profession): each is listed with the name and the cooldown the tables give it, and the tool stops if one is gone or
its cooldown is under an hour. It stops, writing nothing, when a table isn't there.
Python 3 standard library only."""
import argparse
import csv
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECIPE_MIN, ITEM_MIN = 3600, 3 * 3600            # seconds
PROFESSIONS, SECONDARY = "11", "9"               # SkillLine.CategoryID
OWN = {"Cooking", "First Aid", "Fishing"}        # the secondary lines that are professions (the rest are riding, racials, ...)
CREATE = "24"                                    # SpellEffect.Effect: the spell makes an item
OTHER = [1225469]                                # Dedicated Study
LEARN = "6"                                      # ItemEffect.TriggerType: the item teaches its spell


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--site", required=True)
    a = a.parse_args()
    with io.open(os.path.join(a.site, "tools", "game-build.txt"), encoding="utf-8") as f:
        build = f.read().strip()
    tables = os.path.join(a.site, "tools", "wago", build)

    def rows(name):
        path = os.path.join(tables, name + ".csv")
        if not os.path.exists(path):
            raise SystemExit("tools/wago/%s/%s.csv isn't there: refresh the site's game data to %s first" % (build, name, build))
        with io.open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                yield r

    lines = {r["ID"]: r["DisplayName_lang"] for r in rows("SkillLine")
             if r["CategoryID"] == PROFESSIONS or r["CategoryID"] == SECONDARY and r["DisplayName_lang"] in OWN}
    of = {}
    for r in rows("SkillLineAbility"):
        if r["SkillLine"] in lines:
            of.setdefault(r["Spell"], r["SkillLine"])
    names = {r["ID"]: r["Name_lang"] for r in rows("SpellName")}
    cool, shared = {}, set()
    for r in rows("SpellCooldowns"):
        own, cat = int(r["RecoveryTime"]), int(r["CategoryRecoveryTime"])
        cool[r["SpellID"]] = max(cool.get(r["SpellID"], 0), own, cat)
        if cat > 0:
            shared.add(r["SpellID"])

    makes = {r["SpellID"] for r in rows("SpellEffect") if r["Effect"] == CREATE and int(r["EffectItemType"] or 0) > 0}

    spells = []
    for spell, line in sorted(of.items(), key=lambda x: int(x[0])):
        secs = cool.get(spell, 0) // 1000
        if secs < RECIPE_MIN or spell not in names or spell not in makes:
            continue
        name = names[spell]
        group = name.split(":")[0] if spell in shared and ":" in name else None
        spells.append((int(spell), name, secs, lines[line], group))
    for spell in OTHER:
        secs = cool.get(str(spell), 0) // 1000
        if str(spell) not in names or secs < RECIPE_MIN:
            raise SystemExit("spell %d of OTHER isn't in the tables with a cooldown of an hour or more" % spell)
        spells.append((spell, names[str(spell)], secs, None, None))
    spells.sort()
    # a group of one is no group
    count = {}
    for s in spells:
        count[(s[3], s[4])] = count.get((s[3], s[4]), 0) + 1
    spells = [s if s[4] and count[(s[3], s[4])] > 1 else s[:4] + (None,) for s in spells]

    item_of = {r["ItemEffectID"]: r["ItemID"] for r in rows("ItemXItemEffect")}
    item_names = {r["ID"]: r["Display_lang"] for r in rows("ItemSparse")}
    items = {}
    for r in rows("ItemEffect"):
        item = item_of.get(r["ID"])
        if not item or r["TriggerType"] == LEARN or not item_names.get(item):
            continue
        secs = max(int(r["CoolDownMSec"]), int(r["CategoryCoolDownMSec"]), cool.get(r["SpellID"], 0)) // 1000
        if secs >= ITEM_MIN:
            items[int(item)] = max(items.get(int(item), 0), secs)

    out = ["-- Written by tools/cooldowns.py from the client's tables of build %s: don't edit it by hand." % build,
           "-- The profession recipes with a cooldown of an hour or more, and the items whose use has one of three hours or more.",
           "-- secs: the cooldown; skill: the profession (none: a spell of no one profession); group: recipes the game puts on cooldown together.",
           "local _, FA = ...",
           "FA.CooldownSpells = {"]
    for spell, name, secs, line, group in spells:
        out.append("  { spell = %d, name = %s, secs = %d%s%s }," % (spell, q(name), secs, ", skill = " + q(line) if line else "", ", group = " + q(group) if group else ""))
    out += ["}", "FA.CooldownItems = {"]
    for item, secs in sorted(items.items()):
        out.append("  { item = %d, name = %s, secs = %d }," % (item, q(item_names[str(item)]), secs))
    out += ["}", ""]
    os.makedirs(os.path.join(ROOT, "Data"), exist_ok=True)
    with io.open(os.path.join(ROOT, "Data", "Cooldowns.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    print("%s: %d spells and %d items with a long cooldown" % (build, len(spells), len(items)))


if __name__ == "__main__":
    main()
