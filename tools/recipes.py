#!/usr/bin/env python3
"""Writes Data/Recipes.lua, the recipes for what comes out of the water, from the site's profession files.

    python tools/recipes.py --site PATH [--ref REF]     PATH: a checkout of mhealy-dev/forever-armoury

It reads public/data/professions.json and recipe-sources.json of REF (origin/main) with `git show`; SPELL below has the
recipes' ids (SkillLineAbility and SpellName of the client). Cooking Buddy names the one you are missing, and
where it is learned. A recipe nobody knows the source of is left out. It stops, writing nothing, on anything it doesn't
know: a fish recipe without an id here, a reagent or a seller without a name. Python 3 standard library only."""
import argparse
import json
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the recipe's spell in the client's tables, by the dish
SPELL = {
    "Savory Deviate Delight": 8238, "Savory Whimsyfin Delight": 1252566, "Boiled Clams": 6499, "Clam Chowder": 6501,
    "Goblin Deviled Clams": 6500, "Giant Clam Scorcho": 7213, "Undermine Clam Chowder": 20626, "Clam Linguine": 1250158,
    "Fillet of Frenzy": 6415, "Loch Frenzy Delight": 7754, "Bristle Whisker Catfish": 7755, "Rockscale Cod": 7828,
    "Spinefin Halibut": 1247741, "Filet of Redgill": 18241, "Brilliant Smallfish": 7751, "Slitherskin Mackerel": 7752,
    "Longjaw Mud Snapper": 7753, "Mithril Headed Trout": 20916, "Cooked Glossy Mightfish": 18239,
    "Poached Sunscale Salmon": 18244, "Mightfish Steak": 18246, "Rainbow Fin Albacore": 7827, "Smoked Sagefish": 25704,
    "Sagefish Delight": 25954, "Spotted Yellowtail": 18238, "Nightfin Soup": 18243, "Baked Salmon": 18247,
    "Lobster Stew": 18245, "Grilled Squid": 18240, "Hot Smoked Bass": 18242, "Plated Armorfish": 1319313,
}
SEA = re.compile(r"^(Raw |Large Raw |Clam Meat|Tangy Clam|Giant Clam|Zesty Clam|Darkclaw|Soft Frenzy|Deviate Fish|Whimsyfin)")


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--site", required=True)
    a.add_argument("--ref", default="origin/main")
    a = a.parse_args()

    def read(name):
        r = subprocess.run(["git", "-C", a.site, "show", a.ref + ":public/data/" + name], check=True, capture_output=True)
        return json.loads(r.stdout.decode("utf-8"))
    prof, src = read("professions.json"), read("recipe-sources.json")
    ids, npcs = prof["reagentIds"], src["npcs"]
    sold, found = src["sold"].get("cooking", {}), src["found"].get("cooking", {})
    out, used = [], {}
    for _, rows in prof["profs"]["cooking"]["cats"]:
        for r in rows:
            name, skill, how, reagents, made = r[0], r[1], r[6], r[7], r[9]
            if not SEA.match(reagents):
                continue
            need = []
            for part in reagents.split(", "):
                m = re.match(r"^(.*?)(?: \u00d7(\d+))?$", part)
                need.append("{ id = %d, n = %d }" % (ids[m.group(1)], int(m.group(2) or 1)))
            learn = []
            for npc, cost, _few in sold.get(name, [0, []])[1]:
                n = npcs[str(npc)]
                if n[0].endswith(" Bot"):
                    continue
                used[npc] = n
                learn.append("{ %d, %d }" % (npc, cost))
            if learn:
                learn = "sold = { %s }" % ", ".join(learn)
            elif how == "T":
                learn = "trainer = %d" % r[5]
            elif how == "D":
                who = [x for x in (found.get(name) or [0, 0, []])[2] if x[0] == "d"]
                learn = "drop = { %s }" % ", ".join("{ %s, %s }" % (q(x[2]), q(x[3])) for x in who)
            else:
                print("left out, no source:", name)
                continue
            assert made[0] == "i", name
            out.append("  { recipe = %d, name = %s, out = %d, outN = 1, skill = %d, reagents = { %s }, %s }," % (
                SPELL[name], q(name), int(made[1:]), skill or 1, ", ".join(need), learn))
    lines = ["-- Written by tools/recipes.py from the site's profession files: don't edit it by hand.",
             "-- The recipes for what comes out of the water, the catch first in reagents. skill: the Cooking to learn it at; sold: { who, copper },",
             "-- trainer: copper, drop: { who, where }. Sellers: name, zone, and A or H for a side's own.",
             "local _, FA = ...", "FA.FishRecipes = {"] + out + ["}", "FA.FishSellers = {"]
    for npc in sorted(used):
        n = used[npc]
        side = ", %s" % q(n[2]) if n[2] in ("A", "H") else ""
        lines.append("  [%d] = { %s, %s%s }," % (npc, q(n[0]), q(n[3]), side))
    lines.append("}")
    with open(os.path.join(ROOT, "Data", "Recipes.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(len(out), "recipes,", len(used), "sellers")


main()
