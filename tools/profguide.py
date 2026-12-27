#!/usr/bin/env python3
"""The Profession Guide's data: tools/profguide/<profession>.json, a route a profession, checked against the game's
recipes, and Data/ProfGuide.lua written from them.

    python tools/profguide.py extract --site PATH --out DIR    the game's facts for each profession, a file each, to read
    python tools/profguide.py check [KEY ...] --site PATH      holds the routes to the game's recipes; says what is wrong
    python tools/profguide.py build --site PATH                the same check, then writes Data/ProfGuide.lua

PATH is a checkout of mhealy-dev/forever-armoury; its data is read from --ref (origin/main) with `git show`:
public/data/professions.json (the client's recipes), recipe-sources.json (who sells a recipe), auction-vendors.json (what
vendors sell and for how much) and public/content/prof-guides.js (the trainers of each rank).

The routes follow the WoW Forever guides of wow-professions.com, which the addon credits: which recipe to craft over
which skills, and its alternatives. None of that site's text is kept. Everything else is the game's: a recipe's
reagents, the skills it is learned at and turns yellow, green and grey, who teaches or sells it and for how much. Where
the guide and the game disagree the game's numbers are used, and the route's `notes` say so.

A route file:
  { "prof": key, "source": the guide's address, "steps": [...], "notes": [text, ...] }
  a step to craft:   { "from": 1, "to": 45, "recipe": name, "alts": [name, ...], "side": "H" or "A", "guideCount": n }
  a step to gather:  { "from": 1, "to": 65, "what": [name, ...], "where": { "H": [zone, ...], "A": [...], "both": [...] } }
The steps run from 1 to 300 without a hole, each side's own where they differ (a step with no side is both's).
Python 3 standard library only."""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROUTES = os.path.join(ROOT, "tools", "profguide")
KEYS = ["alchemy", "blacksmithing", "enchanting", "engineering", "herbalism", "leatherworking", "mining", "skinning",
        "tailoring", "cooking", "firstaid", "fishing"]
NAME, LEARN, YELLOW, GREEN, GREY, COST, SOURCE, REAGENTS, MAKES, TIP, FLAG, SIDE, TOOLS = range(13)
# Ranks a trainer doesn't teach (Cooking, First Aid, Fishing): Expert from a book, Artisan from a quest that asks 225.
BOOKS = [["Expert", 125, 225], ["Artisan", 225, 300]]


class Site:
    def __init__(self, path, ref):
        self.path, self.ref = path, ref
        self.prof = self.json("public/data/professions.json")
        self.src = self.json("public/data/recipe-sources.json")
        self.vendors = self.json("public/data/auction-vendors.json")
        self.guides = self.trainers()

    def show(self, name):
        r = subprocess.run(["git", "-C", self.path, "show", self.ref + ":" + name], check=True, capture_output=True)
        return r.stdout.decode("utf-8")

    def json(self, name):
        return json.loads(self.show(name))

    def trainers(self):
        """public/content/prof-guides.js is a script: node runs it and hands back what it sets."""
        code = self.show("public/content/prof-guides.js")
        js = "var A={};var window={ARMOURY:A};var ARMOURY=A;" + code + ";process.stdout.write(JSON.stringify(A.profGuides))"
        r = subprocess.run(["node", "-e", js], check=True, capture_output=True)
        return json.loads(r.stdout.decode("utf-8"))

    def rows(self, key):
        return [r for _, rows in self.prof["profs"][key]["cats"] for r in rows]

    def ranks(self, key):
        tiers = [list(t) for t in self.prof["profs"][key]["tiers"]]
        for b in BOOKS:
            if not any(t[0] == b[0] for t in tiers):
                tiers.append([b[0], b[1], b[2], 0, 0, True])
        return tiers


def parse(text):
    out = []
    for part in (text or "").split(", "):
        if part:
            m = re.match(r"^(.*?)(?: \u00d7(\d+))?$", part)
            out.append([m.group(1), int(m.group(2) or 1)])
    return out


def learn_at(r):
    """The skill a recipe is learned at. One that comes with the profession (a trainer's, free, with no skill of its own
    in the site's file but where it turns yellow) is known from 1."""
    if r[SOURCE] == "T" and not r[COST] and r[LEARN] == r[YELLOW]:
        return 1
    return r[LEARN] if r[LEARN] is not None else r[YELLOW]


def extract(site, out):
    os.makedirs(out, exist_ok=True)
    for key in KEYS:
        P = site.prof["profs"][key]
        sold, found = site.src["sold"].get(key, {}), site.src["found"].get(key, {})
        lines = ["# %s: the game's facts (Forever client data)" % P["t"], "",
                 "## Ranks: name, learned from skill, cap, character level, cost in copper (book: not from a trainer)"]
        lines += ["  " + json.dumps(t) for t in site.ranks(key)]
        lines += ["", "## Trainers by rank (the site's own list): place, name"]
        for rank, by in (site.guides.get(key, {}).get("trainers") or {}).items():
            lines.append("  %s: %s" % (rank, json.dumps(by, ensure_ascii=False)))
        if P.get("gather"):
            lines += ["", "## Gathered: " + json.dumps(P["gather"], ensure_ascii=False)]
        if site.guides.get(key, {}).get("nodes"):
            lines += ["", "## The site's own gathering stretches", json.dumps(site.guides[key]["nodes"], ensure_ascii=False, indent=1)]
        if P.get("dis"):
            lines += ["", "## Disenchant gives skill: yellow, green, grey = " + json.dumps(P["dis"])]
        lines += ["", "## Recipes: name | learned at | yellow | green | grey | source | makes | side | reagents | how it's come by",
                  "## source: T trainer (cost in copper), V vendor, Q quest, D drop, U unlisted, C camp object. side: the one faction that can learn it."]
        for cat, rows in P["cats"]:
            lines.append("### " + cat)
            for r in sorted(rows, key=lambda r: (learn_at(r) or 0, r[NAME])):
                how = ""
                if r[SOURCE] == "T":
                    how = "trainer %dc" % (r[COST] or 0)
                if r[NAME] in sold:
                    how += " sold by " + "; ".join("%s (%s, %s) %dc%s" % (
                        site.src["npcs"][str(n)][0], site.src["npcs"][str(n)][3], site.src["npcs"][str(n)][2], c, " limited" if few else "")
                        for n, c, few in sold[r[NAME]][1])
                if r[NAME] in found:
                    how += " found: " + "; ".join(" ".join(str(x) for x in f if x != "") for f in found[r[NAME]][2][:4])
                lines.append("%s | %s | %s | %s | %s | %s | %s | %s | %s | %s" % (
                    r[NAME], r[LEARN], r[YELLOW], r[GREEN], r[GREY], r[SOURCE], r[MAKES] or 1,
                    r[SIDE] if len(r) > SIDE and r[SIDE] else "", r[REAGENTS], how.strip()))
        ids = site.prof["reagentIds"]
        used = sorted({n for r in site.rows(key) for n, _ in parse(r[REAGENTS])})
        lines += ["", "## Reagents a vendor always sells: name, copper each"]
        for n in used:
            v = site.vendors.get(str(ids.get(n)))
            if v and not v[2]:
                lines.append("  %s %s" % (n, v[0] / max(1, v[1])))
        with open(os.path.join(out, key + ".txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    print("wrote", len(KEYS), "files to", out)


def load(key):
    with open(os.path.join(ROUTES, key + ".json"), encoding="utf-8") as f:
        return json.load(f)


def check_one(site, key, route):
    """What is wrong with a route, and what to look at: (errors, warnings)."""
    errs, warns = [], []
    rows = {}
    for r in site.rows(key):
        rows.setdefault(r[NAME], []).append(r)
    if route.get("prof") != key:
        errs.append("prof is %r, not %r" % (route.get("prof"), key))
    if not str(route.get("source", "")).startswith("https://www.wow-professions.com/forever/"):
        errs.append("source isn't the guide's address")
    steps = route.get("steps")
    if not isinstance(steps, list) or not steps:
        return errs + ["no steps"], warns

    def row_for(name, side):
        for r in rows.get(name, []):
            rs = r[SIDE] if len(r) > SIDE else ""
            if not rs or not side or rs == side:
                return r
        return None

    for i, st in enumerate(steps):
        at = "step %d (%s-%s)" % (i + 1, st.get("from"), st.get("to"))
        if not (isinstance(st.get("from"), int) and isinstance(st.get("to"), int) and 1 <= st["from"] < st["to"] <= 300):
            errs.append(at + ": from and to must be whole skills, 1 <= from < to <= 300")
            continue
        if st.get("side") not in (None, "H", "A"):
            errs.append(at + ": side is H, A or left out")
        if ("recipe" in st) == ("what" in st):
            errs.append(at + ": a step has a recipe or a what, one of them")
            continue
        if "what" in st:
            if not (isinstance(st["what"], list) and st["what"] and all(isinstance(x, str) and x for x in st["what"])):
                errs.append(at + ": what is a list of names")
            where = st.get("where", {})
            if not (isinstance(where, dict) and all(k in ("H", "A", "both") and isinstance(v, list) for k, v in where.items())):
                errs.append(at + ": where is { H, A, both: [zones] }")
            continue
        for name in [st["recipe"]] + list(st.get("alts") or []):
            main = name == st["recipe"]
            if name not in rows:
                errs.append("%s: the game has no recipe named %r" % (at, name))
                continue
            said = set()
            for side in ([st["side"]] if st.get("side") else ["H", "A"]):
                r = row_for(name, side)
                if not r:
                    (errs if main else warns).append("%s: %s can't be learned by side %s; give the step a side" % (at, name, side))
                    continue
                n, grey, green = learn_at(r), r[GREY], r[GREEN]
                if (n, grey, green) in said:
                    continue
                said.add((n, grey, green))
                if n is None:
                    warns.append("%s: %s has no skill in the game's data" % (at, name))
                    continue
                if n > st["from"]:
                    (errs if main else warns).append("%s: %s is learned at %d, after the step starts" % (at, name, n))
                if grey and grey <= st["to"] - 1:
                    (errs if main else warns).append("%s: %s is grey at %d, before the step ends" % (at, name, grey))
                elif main and green and green <= st["from"]:
                    warns.append("%s: %s is green from %d, the whole step" % (at, name, green))
    for side in ("H", "A"):
        mine = sorted((s for s in steps if isinstance(s.get("from"), int) and isinstance(s.get("to"), int) and s.get("side") in (None, side)),
                      key=lambda s: s["from"])
        at = 1
        for s in mine:
            if s["from"] != at:
                errs.append("side %s: the route goes from %d to %d with nothing between (or two steps overlap)" % (side, at, s["from"]))
            at = s["to"]
        if at != 300:
            errs.append("side %s: the route ends at %d, not 300" % (side, at))
    if not isinstance(route.get("notes", []), list):
        errs.append("notes is a list of text")
    return errs, warns


def check(site, keys):
    bad = 0
    for key in keys:
        path = os.path.join(ROUTES, key + ".json")
        if not os.path.exists(path):
            print("%s: no route file" % key)
            bad += 1
            continue
        try:
            errs, warns = check_one(site, key, load(key))
        except (ValueError, KeyError, TypeError) as e:
            errs, warns = ["can't be read: %s" % e], []
        for w in warns:
            print("%s: look at: %s" % (key, w))
        for e in errs:
            print("%s: WRONG: %s" % (key, e))
        print("%s: %s" % (key, "ok" if not errs else "%d wrong" % len(errs)))
        bad += len(errs)
    return bad


def main():
    a = argparse.ArgumentParser()
    a.add_argument("cmd", choices=["extract", "check", "build"])
    a.add_argument("keys", nargs="*")
    a.add_argument("--site", required=True)
    a.add_argument("--ref", default="origin/main")
    a.add_argument("--out")
    a = a.parse_args()
    site = Site(a.site, a.ref)
    if a.cmd == "extract":
        extract(site, a.out or os.path.join(ROOT, ".profguide"))
        return 0
    keys = a.keys or KEYS
    bad = check(site, keys)
    if a.cmd == "build" and not bad:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import profguide_build
        profguide_build.write(site, {k: load(k) for k in KEYS}, ROOT)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
