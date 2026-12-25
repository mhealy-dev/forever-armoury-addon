"""Data/ProfGuide.lua, written by tools/profguide.py build from the routes and the game's facts."""
import json
import os
import re

from profguide import KEYS, NAME, LEARN, YELLOW, GREEN, GREY, COST, SOURCE, REAGENTS, MAKES, TIP, SIDE, parse, learn_at

# the game's skill lines
LINES = {"alchemy": 171, "blacksmithing": 164, "enchanting": 333, "engineering": 202, "herbalism": 182, "leatherworking": 165,
         "mining": 186, "skinning": 393, "tailoring": 197, "cooking": 185, "firstaid": 129, "fishing": 356}
# made on a cooldown, or skinned and looted: never worked out from what makes them (the site's profroute.js)
NOT_MADE = re.compile(r"^(Transmute: |Mooncloth$)")
GATHERED = re.compile(r"^(Light|Medium|Heavy|Thick|Rugged) Leather$")


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def lua(v):
    if v is True:
        return "true"
    if v is False or v is None:
        return "false"
    if isinstance(v, (int, float)):
        return str(int(v)) if float(v).is_integer() else repr(v)
    if isinstance(v, str):
        return q(v)
    if isinstance(v, (list, tuple)):
        return "{ " + ", ".join(lua(x) for x in v) + " }" if v else "{}"
    if isinstance(v, dict):
        parts = []
        for k, x in v.items():
            key = k if isinstance(k, str) and re.match(r"^[A-Za-z_]\w*$", k) else "[%s]" % lua(k)
            parts.append("%s = %s" % (key, lua(x)))
        return "{ " + ", ".join(parts) + " }" if parts else "{}"
    raise TypeError(v)


def map_trainers(site, key):
    """The map's trainers of a profession the guides file has none for (the gathering ones): { H, A, both: [[zone, name]] }."""
    text = site.show("public/data/map.js")
    maps = json.loads(re.search(r"^window\.MAPS = (.*?);?$", text, re.M).group(1))
    npcs = json.loads(re.search(r"^window\.NPCS = (.*?);?$", text, re.M).group(1))
    out = {}
    for n in npcs:
        if n[3] == "trade" and n[4] == key:
            side = {"A": "A", "H": "H"}.get(n[5], "both")
            row = [maps.get(str(n[6]), {}).get("name", ""), n[1]]
            if row not in out.setdefault(side, []):
                out[side].append(row)
    return out


def write(site, routes, root):
    ids = site.prof["reagentIds"]
    items, vendor, profs, missing = {}, {}, [], set()
    for key in KEYS:
        P, route = site.prof["profs"][key], routes[key]
        sold = site.src["sold"].get(key, {})
        rows = {}
        for r in site.rows(key):
            rows.setdefault(r[NAME], []).append(r)
        made = {}
        for r in site.rows(key):
            if r[SOURCE] != "C" and r[TIP] and str(r[TIP]).startswith("i") and not NOT_MADE.match(r[NAME]) and not GATHERED.match(r[NAME]):
                made.setdefault(r[NAME], r)
        index, recipes = {}, []

        def add(r):
            ident = (r[NAME], r[SIDE] if len(r) > SIDE else "")
            if ident in index:
                return index[ident]
            index[ident] = len(recipes) + 1
            out = {"name": r[NAME], "learn": learn_at(r) or 1, "yellow": r[YELLOW] or learn_at(r) or 1, "green": r[GREEN] or 0,
                   "grey": r[GREY] or 0, "src": r[SOURCE], "makes": max(1, r[MAKES] or 1)}
            if r[SOURCE] == "T" and r[COST]:
                out["cost"] = r[COST]
            if len(r) > SIDE and r[SIDE]:
                out["side"] = r[SIDE]
            if r[TIP] and str(r[TIP]).startswith("i"):
                out["out"] = int(str(r[TIP])[1:])
                items[out["out"]] = r[NAME]
            need = []
            recipes.append(out)
            for n, k in parse(r[REAGENTS]):
                if n not in ids:
                    missing.add(n)
                    continue
                items[ids[n]] = n
                need.append([ids[n], k])
                v = site.vendors.get(str(ids[n]))
                if v and not v[2]:
                    vendor[ids[n]] = max(1, round(v[0] / max(1, v[1])))
                if n in made and made[n] is not r:
                    add(made[n])
            out["reagents"] = need
            if r[NAME] in sold:
                out["pattern"] = sold[r[NAME]][0]
                out["sold"] = [[site.src["npcs"][str(n)][0], site.src["npcs"][str(n)][3], site.src["npcs"][str(n)][2], c, 1 if few else 0]
                               for n, c, few in sold[r[NAME]][1] if not site.src["npcs"][str(n)][0].endswith(" Bot")]
            elif (site.src["pattern"].get(key, {}).get(r[NAME]) or [0])[0]:
                out["pattern"] = site.src["pattern"][key][r[NAME]][0]
            at = ((site.guides.get(key) or {}).get("recipes") or {}).get(r[NAME])
            if at and "sold" not in out:
                out["at"] = at          # who it is had from, where no vendor's price is known: { H, A, both: [[place, name]] }
            return index[ident]

        def pick(name, side):
            for r in rows[name]:
                rs = r[SIDE] if len(r) > SIDE else ""
                if not rs or not side or rs == side:
                    return r
            return rows[name][0]

        steps = []
        for st in sorted(route["steps"], key=lambda s: (s["from"], s.get("side") or "")):
            out = {"from": st["from"], "to": st["to"]}
            if st.get("side"):
                out["side"] = st["side"]
            if "recipe" in st:
                out["r"] = add(pick(st["recipe"], st.get("side")))
                alts = [add(pick(a, st.get("side"))) for a in st.get("alts") or [] if a in rows]
                if alts:
                    out["alts"] = alts
            else:
                out["what"] = st["what"]
                out["where"] = {k: v for k, v in (st.get("where") or {}).items() if v}
            steps.append(out)
        trainers = (site.guides.get(key) or {}).get("trainers") or {}
        if not trainers:
            trainers = {"any": map_trainers(site, key)}
        profs.append("    %s = { name = %s, line = %d, source = %s,\n      ranks = %s,\n      trainers = %s,\n      recipes = {\n%s\n      },\n      steps = {\n%s\n      } }," % (
            key, q(P["t"]), LINES[key], q(route["source"]), lua(site.ranks(key)), lua(trainers),
            "\n".join("        %s," % lua(r) for r in recipes), "\n".join("        %s," % lua(s) for s in steps)))
    if missing:
        print("no item id for:", ", ".join(sorted(missing)))
    lines = ["-- Written by tools/profguide.py build: don't edit it by hand.",
             "-- The Profession Guide's routes. Which recipe over which skills follows the WoW Forever guides of wow-professions.com (credit);",
             "-- reagents, skills, trainers, sellers and prices are the game's. items: names by item id; vendor: what a vendor always",
             "-- sells, copper each; a recipe's sold: { who, zone, side, copper, 1 for limited stock }.",
             "local _, FA = ...", "FA.ProfGuideData = {", '  credit = "wow-professions.com",',
             "  items = { %s }," % ", ".join("[%d] = %s" % (i, q(items[i])) for i in sorted(items)),
             "  vendor = { %s }," % ", ".join("[%d] = %d" % (i, vendor[i]) for i in sorted(vendor)),
             "  profs = {"] + profs + ["  },", "}"]
    with open(os.path.join(root, "Data", "ProfGuide.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote Data/ProfGuide.lua")
