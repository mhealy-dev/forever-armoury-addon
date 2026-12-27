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


class Spots:
    """Where the site's map has an NPC standing: its trainers and the like (map.js NPCS, with their zone) and its pins
       (pins.js, by continent). A spot is [name, side, zone map, x, y, continent, world x, world y]: x and y the place on
       the zone's map as the game's waypoint takes it (0 to 1), the world pair for telling which is nearest. Only the
       ones the data names are written (used)."""

    def __init__(self, site):
        text = site.show("public/data/map.js")
        self.maps = json.loads(re.search(r"^window\.MAPS = (.*?);?$", text, re.M).group(1))
        self.at, self.names, self.used = {}, {}, {}
        for n in json.loads(re.search(r"^window\.NPCS = (.*?);?$", text, re.M).group(1)):
            spot = self.spot(n[1], n[5], str(n[6]), n[7], n[8], n[9])
            if spot:
                self.at[n[0]] = spot
                self.names.setdefault(n[1], n[0])
        pins = json.loads(re.search(r"window\.PINS = (.*?);\s*$", site.show("public/data/pins.js"), re.M).group(1))
        for kind in ("repair", "inn", "stable"):
            for pin in pins.get(kind, []):
                if isinstance(pin[6], int) and pin[6] > 0 and pin[6] not in self.at:
                    spot = self.spot(pin[0], pin[2], self.zone(pin[3], pin[4], pin[5]), pin[3], pin[4], pin[5])
                    if spot:
                        self.at[pin[6]] = spot
                        self.names.setdefault(pin[0], pin[6])
        cards = json.loads(re.search(r"window\.NPC_CARDS = (.*?);\s*$", site.show("public/data/npc-cards.js"), re.M).group(1))
        self.wares = {int(n): w for n, w in cards["s"].items()}

    def rect(self, zone, cont):
        for r in (self.maps.get(zone) or {}).get("world") or []:
            if r[0] == cont:
                return r
        return None

    def zone(self, cont, wx, wy):
        """The smallest zone or city map a world point is on."""
        best = None
        for k, m in self.maps.items():
            r = self.rect(k, cont)
            if m.get("type") == 3 and r and r[1] <= wx <= r[3] and r[2] <= wy <= r[4]:
                area = (r[3] - r[1]) * (r[4] - r[2])
                if best is None or area < best[0]:
                    best = (area, k)
        return best and best[1]

    def spot(self, name, side, zone, cont, wx, wy):
        r = zone and self.rect(zone, cont)
        if not r:
            return None
        fx, fy = (r[4] - wy) / (r[4] - r[2]), (r[3] - wx) / (r[3] - r[1])
        x, y = r[5] + fx * (r[7] - r[5]), r[6] + fy * (r[8] - r[6])
        if not (0 <= x <= 1 and 0 <= y <= 1):
            return None
        return [name, {"A": "A", "H": "H"}.get(side, "N"), int(zone), round(x, 4), round(y, 4), cont, round(wx), round(wy)]

    def use(self, npc):
        """The NPC's id when the map has it, noted as one to write; else None."""
        if npc in self.at:
            self.used[npc] = self.at[npc]
            return npc
        return None

    def named(self, rows):
        """[[place, name]] rows with the NPC's id after them where the map has one so named."""
        return [row[:2] + ([self.use(self.names[row[1]])] if row[1] in self.names else []) for row in rows]

    def sides(self, table):
        return {k: (self.named(v) if k in ("H", "A", "both") and isinstance(v, list) else v) for k, v in table.items()}

    def shops(self, items):
        """Who always sells each supply, of those the map has: { item: [npc, ...] }."""
        out = {}
        for npc in sorted(self.wares):
            for w in self.wares[npc]:
                if w[0] in items and w[3] == -1 and not w[4] and not w[5] and npc in self.at:
                    out.setdefault(w[0], []).append(self.use(npc))
        return out


def write(site, routes, root):
    spots = Spots(site)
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
            if NOT_MADE.match(r[NAME]) or GATHERED.match(r[NAME]):
                out["raw"] = 1          # what it makes is got, not made: never counted as what makes it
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
                out["sold"] = [[site.src["npcs"][str(n)][0], site.src["npcs"][str(n)][3], site.src["npcs"][str(n)][2], c, 1 if few else 0] +
                               ([spots.use(n)] if spots.use(n) else [])
                               for n, c, few in sold[r[NAME]][1] if not site.src["npcs"][str(n)][0].endswith(" Bot")]
            elif (site.src["pattern"].get(key, {}).get(r[NAME]) or [0])[0]:
                out["pattern"] = site.src["pattern"][key][r[NAME]][0]
            at = ((site.guides.get(key) or {}).get("recipes") or {}).get(r[NAME])
            if at and "sold" not in out:
                out["at"] = spots.sides(at)          # who it is had from, where no vendor's price is known: { H, A, both: [[place, name]] }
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
        trainers = {rank: spots.sides(t) if isinstance(t, dict) else t for rank, t in trainers.items()}
        profs.append("    %s = { name = %s, line = %d, source = %s,\n      ranks = %s,\n      trainers = %s,\n      recipes = {\n%s\n      },\n      steps = {\n%s\n      } }," % (
            key, q(P["t"]), LINES[key], q(route["source"]), lua(site.ranks(key)), lua(trainers),
            "\n".join("        %s," % lua(r) for r in recipes), "\n".join("        %s," % lua(s) for s in steps)))
    if missing:
        print("no item id for:", ", ".join(sorted(missing)))
    lines = ["-- Written by tools/profguide.py build: don't edit it by hand.",
             "-- The Profession Guide's routes. Which recipe over which skills follows the WoW Forever guides of wow-professions.com (credit);",
             "-- reagents, skills, trainers, sellers and prices are the game's. items: names by item id; vendor: what a vendor always",
             "-- sells, copper each; a recipe's sold: { who, zone, side, copper, 1 for limited stock, the NPC where spots has it }.",
             "-- A recipe with raw = 1 makes something that is gathered or made on a cooldown (a leather, a transmute): the lists ask",
             "-- for the thing itself, not for what the recipe takes.",
             "-- spots: where an NPC stands, by its id: { name, side (A, H, N both), zone map, x, y on that map (0 to 1), continent,",
             "-- world x, world y }; a trainer's or quest giver's row { place, name } has the id after it where one is known.",
             "-- shops: who always sells each supply, of the NPCs in spots.",
             "local _, FA = ...", "FA.ProfGuideData = {", '  credit = "wow-professions.com",',
             "  items = { %s }," % ", ".join("[%d] = %s" % (i, q(items[i])) for i in sorted(items)),
             "  vendor = { %s }," % ", ".join("[%d] = %d" % (i, vendor[i]) for i in sorted(vendor)),
             "  shops = { %s }," % ", ".join("[%d] = %s" % (i, lua(v)) for i, v in sorted(spots.shops(set(vendor)).items())),
             "  profs = {"] + profs + ["  },"]
    lines += ["  spots = { %s }," % ", ".join("[%d] = %s" % (i, lua(spots.used[i])) for i in sorted(spots.used)), "}"]
    with open(os.path.join(root, "Data", "ProfGuide.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote Data/ProfGuide.lua")
