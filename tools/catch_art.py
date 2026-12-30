"""Writes Data/CatchArt.lua and tools/catch/list.json: the picture and the colour of what fishing brings up, by item,
for the Fishing window's water (Waterline.lua draws them).

    python tools/catch_art.py <the site repo's tools/wago/<build> folder>

Waterline.Looks picks a picture from an item's class, subclass and slot (a potion is a bottle, a sword a sword). That is
not enough for the classes that hold many kinds of thing (a bar, an ore and a stone are all "Metal & Stone"), so for
those this file names the picture by item, read from the item's icon and name in the game's own tables: Item.csv,
ItemSparse.csv and icons.csv of a client build, as the site repo keeps them. Only what the class rule gets wrong is
written.

The list (tools/catch/list.json) is what the tests hold the pictures to. It is:
  - "wowhead": every item on a zone's fishing list on Wowhead Forever (tools/catch/wowhead-fishing.json says which zones
    were read and how to read more);
  - "addon": the fish, clams, pearls and chests Waterline.lua and Fishing.lua already knew by item;
  - "client": the same families in the game's tables, on no list read so far: every fish, weighted and bloated fish,
    clam and pearl, and the materials a Fishing Hut adds to the water (ore, bars, stone, leather, cloth, herbs,
    enchanting materials, elemental goods, gems, vials, oils, potions, scrolls)."""
import csv
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "tools", "catch")

SLOT = {1: "INVTYPE_HEAD", 2: "INVTYPE_NECK", 3: "INVTYPE_SHOULDER", 4: "INVTYPE_BODY", 5: "INVTYPE_CHEST", 6: "INVTYPE_WAIST",
        7: "INVTYPE_LEGS", 8: "INVTYPE_FEET", 9: "INVTYPE_WRIST", 10: "INVTYPE_HAND", 11: "INVTYPE_FINGER", 12: "INVTYPE_TRINKET",
        13: "INVTYPE_WEAPON", 14: "INVTYPE_SHIELD", 15: "INVTYPE_RANGED", 16: "INVTYPE_CLOAK", 17: "INVTYPE_2HWEAPON",
        18: "INVTYPE_BAG", 19: "INVTYPE_TABARD", 20: "INVTYPE_ROBE", 21: "INVTYPE_WEAPONMAINHAND", 22: "INVTYPE_WEAPONOFFHAND",
        23: "INVTYPE_HOLDABLE", 24: "INVTYPE_AMMO", 25: "INVTYPE_THROWN", 26: "INVTYPE_RANGEDRIGHT", 28: "INVTYPE_RELIC"}

# ---- the class rule: the same as Waterline.lua's (test/fishing.py holds the two together over the whole list) ----
WEAPON = {0: "axe", 1: "axe", 2: "bow", 18: "bow", 3: "gun", 4: "mace", 5: "mace", 6: "staff", 17: "staff", 10: "staff",
          20: "staff", 13: "dagger", 15: "dagger", 16: "dagger", 19: "wand"}
WORN = {"INVTYPE_HEAD": "helm", "INVTYPE_NECK": "necklace", "INVTYPE_SHOULDER": "shoulder", "INVTYPE_BODY": "tunic",
        "INVTYPE_CHEST": "tunic", "INVTYPE_ROBE": "tunic", "INVTYPE_TABARD": "tunic", "INVTYPE_WAIST": "belt",
        "INVTYPE_LEGS": "pants", "INVTYPE_FEET": "boot", "INVTYPE_WRIST": "bracer", "INVTYPE_HAND": "glove",
        "INVTYPE_FINGER": "ring", "INVTYPE_TRINKET": "gem", "INVTYPE_CLOAK": "cloak", "INVTYPE_SHIELD": "shield",
        "INVTYPE_HOLDABLE": "mote", "INVTYPE_RELIC": "book"}
USED = {1: "potion", 2: "potion", 3: "potion", 13: "potion", 15: "potion", 4: "scroll", 6: "scroll", 5: "meat", 7: "cloth", 14: "cog"}
GOODS = {1: "cog", 5: "cloth", 6: "hide", 7: "ore", 9: "herb", 10: "mote", 12: "dust"}


def by_class(id, cls, sub, slot):
    if cls == 2:
        return WEAPON.get(sub, "sword")
    if cls == 4:
        return WORN.get(slot) or ("shield" if sub == 6 else "tunic")
    if cls in (1, 11):
        return "bag"
    if cls == 9:
        return "book" if sub == 0 else "scroll"
    if cls == 0:
        return USED.get(sub, "sack")
    if cls == 7:
        if sub == 8:
            return "slim" if id % 3 == 0 else "fish"
        return GOODS.get(sub, "sack")
    if cls == 3:
        return "gem"
    if cls == 13:
        return "key"
    return "sack"


# ---- by item: the name first, then the icon ----
NAMED = [
    (r"^\d+ Pound .*Lobster", None), (r"^\d+ Pound ", None),              # Waterline's own table of big ones has these
    (r"^Waylaid ", "crate"), (r"^Bloated ", "bloated"),
    (r"Fishbones", "bones"), (r"Skull\b", "skull"), (r"\bShell$", "shell"),
    (r"Fish$|Blackmouth$|Snapper$|Mackerel$|Smallfish$|Catfish$|Trout$|Cod$|Albacore$|Yellowtail$|Mightfish$|Redgill$|Salmon$"
     r"|Sagefish$|Grouper$|Mudskunk$|Whimsyfin$|Halibut$|Bass$", "fish"),
    (r"\bClam\b(?! Meat)|^Giant Clam$", "clam"), (r"Clam Meat", "clam"),
    (r"Trunk\b|\bChest\b|Lockbox|Footlocker|Strongbox", "chest"), (r"\bCrate\b", "crate"),
    (r"Message in a Bottle|\bRum\b", "bottle"),
    (r"\b(Empty|Leaded|Crystal|Imbued) Vial", "vial"), (r"\bOil\b|Venom Sac", "vial"),
    (r"Lobster\b", "lobster"), (r"\bEel\b", "eel"), (r"Squid\b", "squid"),
    (r"Wagonwheel", "cog"), (r"\bHook\b", "hook"), (r"Diary Page", "scroll"), (r"\bPearl\b", "pearl_white"),
    (r"\bBar\b", "bar"), (r"\bOre\b", "ore"), (r"\bRod\b", "staff"), (r"^Elemental (Earth|Fire|Air)$", "mote"),
    (r"\b(Dust|Powder)\b", "dust"), (r"\bEssence\b", "essence"), (r"\b(Shard|Crystal)\b", "shard"),
]
ICON = [
    (r"inv_misc_fish|inv_fishing|whimsyfin", "fish"),
    (r"inv_ingot|elementiumbar|_bar\b", "bar"), (r"inv_ore", "ore"),
    (r"inv_stone|stonetablet|inv_misc_rune", "stone"),
    (r"inv_misc_gem|jewelcrafting|uncutgem|inv_misc_qirajicrystal", "gem"),
    (r"inv_enchant_dust|inv_misc_dust|inv_misc_powder|pigment", "dust"),
    (r"inv_enchant_essence", "essence"), (r"inv_enchant_shard|crystal", "shard"),
    (r"inv_drink|inv_cask|perfumebottle|colognebottle", "bottle"),
    (r"inv_potion|alchemy|inv_misc_potion|inv_poison|ability_poison", "potion"),
    (r"inv_scroll|inscription|inv_misc_note|inv_letter|inv_misc_map|enchantedscroll|inv_misc_ticket|valentinescard|papyrus", "scroll"),
    (r"inv_misc_book|inv_relics_libram", "book"),
    (r"ornatebox|inv_box|inv_misc_gift", "chest"), (r"inv_crate", "crate"), (r"inv_misc_bag", "bag"),
    (r"inv_fabric|spell_nature_web|inv_misc_thread|clothscrap|inv_misc_bandage", "cloth"),
    (r"inv_misc_pelt|leatherscrap|pristinehide|leatherworking", "hide"), (r"monsterscales|carapace", "scale"),
    (r"inv_misc_herb|inv_misc_flower|inv_misc_root|inv_mushroom|seed|inv_misc_branch|item_herb|herbalism|spineleaf|nulllotus", "herb"),
    (r"inv_misc_gear|inv_gizmo|enggizmos|inv_misc_wrench|screwdriver|pocketwatch|inv_battery|engineering|punchcards|spareparts|sawblade", "cog"),
    (r"inv_misc_key|pyriumkey", "key"),
    (r"inv_misc_bone|monsterfang|monsterclaw|inv_misc_claw|inv_misc_horn|monstertail|birdbeck|inv_misc_foot", "bone"),
    (r"inv_misc_head|monsterhead", "skull"),
    (r"inv_misc_shell", "shell"), (r"inv_egg", "egg"), (r"inv_feather", "feather"), (r"inv_misc_coin|inv_misc_token", "coin"),
    (r"inv_misc_food|inv_misc_bowl|inv_food|inv_cooking|chocolate|candy", "meat"),
    (r"inv_misc_orb|inv_elemental|^spell_|^ability_druid|inv_misc_slime|inv_misc_organ|inv_misc_eye", "mote"),
    (r"inv_sword|shortblade", "sword"), (r"inv_axe", "axe"), (r"inv_mace|inv_hammer", "mace"), (r"inv_staff|inv_spear", "staff"),
    (r"inv_wand", "wand"), (r"inv_musket|inv_weapon_rifle", "gun"), (r"inv_shield", "shield"), (r"inv_helm", "helm"),
    (r"inv_gauntlets", "glove"), (r"inv_belt", "belt"), (r"inv_shoulder", "shoulder"),
    (r"inv_jewelry_necklace|inv_jewelry_amulet|inv_jewelry_talisman|necklace", "necklace"), (r"inv_jewelry_ring", "ring"),
]
# the fish that have a shape of their own, as Waterline.lua has always drawn them
SLIM = (13760, 13889, 13758)
# The fish painted after their icons (tools/waterline_art.py's FISH and FAT): inv_misc_fish_NN is fish_NN, and
# inv_misc_monsterhead_NN, on a fish, head_NN. A bloated fish is the fat one of its icon.
PAINTED = ["fish_%02d" % n for n in (1, 2, 3, 4, 5, 6, 8, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 30, 31, 32, 33, 68)] + ["head_%02d" % n for n in (1, 2, 3, 4)]
FAT = ("fish_02", "fish_04", "fish_06", "fish_08", "fish_20", "fish_24", "fish_27", "fish_30", "fish_31", "head_01", "head_03", "head_04")


def painted(icon, shape):
    """The painted fish an item drawn as `shape` is, by its icon; None when it is no fish or its icon isn't painted."""
    m = re.match(r"inv_misc_(fish|monsterhead)_(\d+)$", icon)
    name = m and ("fish_" if m.group(1) == "fish" else "head_") + m.group(2)
    if shape not in ("fish", "slim", "bloated") or name not in PAINTED:
        return None
    return name + "_fat" if shape == "bloated" and name in FAT else name

# ---- colours, by a word of the name; the first that fits. shapes: the pictures it is for ----
METAL = ("bar", "ore")
TINTS = [
    ("darkiron", (0.46, 0.36, 0.38), r"Dark Iron", METAL), ("truesilver", (0.76, 0.92, 0.94), r"Truesilver", METAL),
    ("copper", (0.84, 0.52, 0.32), r"Copper", METAL), ("tin", (0.80, 0.83, 0.84), r"\bTin\b", METAL),
    ("bronze", (0.76, 0.58, 0.32), r"Bronze", METAL), ("iron", (0.58, 0.60, 0.66), r"\bIron\b", METAL),
    ("steel", (0.72, 0.76, 0.82), r"Steel", METAL), ("silver", (0.88, 0.90, 0.94), r"Silver", METAL),
    ("gold", (0.96, 0.80, 0.30), r"Gold", METAL), ("mithril", (0.62, 0.82, 0.90), r"Mithril", METAL),
    ("thorium", (0.46, 0.74, 0.62), r"Thorium", METAL), ("arcanite", (0.56, 0.76, 0.98), r"Arcanite|Arcane", METAL + ("shard", "gem")),
    ("red", (0.88, 0.32, 0.30), r"Healing|Rejuvenation|Ruby|Fire\b|Bloodstone|Gromsblood", ("potion", "gem", "mote", "vial", "herb")),
    ("blue", (0.38, 0.58, 0.94), r"Mana\b|Sapphire|Water\b|Moonstone|Frost", ("potion", "gem", "mote", "vial")),
    ("green", (0.42, 0.78, 0.46), r"Malachite|Agate|Jade|Emerald|Felcloth|Nature|Living|Wild\b", ("gem", "cloth", "mote", "potion")),
    ("amber", (0.92, 0.66, 0.28), r"Tigerseye|Citrine|Opal|Sungrass|Golden", ("gem", "herb")),
    ("violet", (0.62, 0.46, 0.84), r"Shadow|Mageweave|Amethyst|Undeath|Purple", ("gem", "cloth", "mote", "potion", "vial")),
    ("aqua", (0.46, 0.84, 0.86), r"Aquamarine|Air\b|Icecap", ("gem", "mote", "herb")),
    ("white", (0.94, 0.95, 0.96), r"Diamond|Silk\b|Wool|Silversage|Peacebloom", ("gem", "cloth", "herb")),
    ("linen", (0.90, 0.85, 0.70), r"Linen|Runecloth", ("cloth",)),
    ("earth", (0.66, 0.52, 0.38), r"Earth\b|Core of", ("mote", "stone")),
    ("black", (0.34, 0.32, 0.38), r"Blackmouth|Black\b", ("vial", "scale", "hide")),
    ("lightleather", (0.84, 0.68, 0.48), r"Light (Leather|Hide)|Ruined Leather", ("hide",)),
    ("heavyleather", (0.60, 0.44, 0.30), r"(Heavy|Thick) (Leather|Hide)", ("hide",)),
    ("ruggedleather", (0.50, 0.40, 0.34), r"Rugged (Leather|Hide)", ("hide",)),
]


# Where the class is sure of itself, the icon may only choose among these (a herb with an amulet's icon is a herb);
# weapons, armour, bags and recipes are never looked at by item.
SURE = {(7, 5): ("cloth",), (7, 6): ("hide", "scale", "feather"), (7, 9): ("herb",)}
PLAIN = (1, 2, 4, 9, 11)


def by_item(name, icon, cls=None, sub=None):
    """The picture an item's name or icon gives it; None where neither says."""
    if cls in PLAIN:
        return None
    for pattern, shape in NAMED + ICON:
        if re.search(pattern, name if (pattern, shape) in NAMED else icon):
            return shape if shape is None or shape in SURE.get((cls, sub), (shape,)) else None
    return None


def tint(name, shape):
    for key, _, pattern, shapes in TINTS:
        if shape in shapes and re.search(pattern, name):
            return key
    return None


def tables(folder):
    def rows(name):
        with io.open(os.path.join(folder, name + ".csv"), encoding="utf-8") as f:
            return list(csv.DictReader(f))
    icons = {r["ID"]: r["Name"] for r in rows("icons")}
    names = {int(r["ID"]): r["Display_lang"] for r in rows("ItemSparse") if r["Display_lang"]}
    items = {}
    for r in rows("Item"):
        id = int(r["ID"])
        if id in names:
            items[id] = {"id": id, "name": names[id], "class": int(r["ClassID"]), "sub": int(r["SubclassID"]),
                         "slot": SLOT.get(int(r["InventoryType"]), ""), "icon": icons.get(r["IconFileDataID"], "")}
    return items


def addon_ids():
    """The items Waterline.lua and Fishing.lua name themselves: their pictures are the addon's own, never this file's."""
    with io.open(os.path.join(ROOT, "Waterline.lua"), encoding="utf-8") as f:
        text = f.read()
    shape = dict((int(i), s) for i, s in re.findall(r'\[(\d+)\] = "(\w+)"', text[text.index("local SHAPE"):text.index("local BIG")]))
    big = {}
    for kind, ids in re.findall(r'\{ "(\w+)", \{[^}]*\}, ([\d, ]+)\}', text[text.index("local BIG"):text.index("local big")]):
        for i in ids.split(","):
            if i.strip():
                big[int(i)] = kind
    with io.open(os.path.join(ROOT, "Fishing.lua"), encoding="utf-8") as f:
        text = f.read()
    held = dict((int(i), k) for i, k in re.findall(r'\[(\d+)\] = "(open|locked)"', text[text.index("local CONTAINERS"):text.index("local openable")]))
    return shape, big, held


def family(it):
    """Whether an item of the game's tables is of a kind the water holds, though no list read so far has it."""
    c, s, icon, name = it["class"], it["sub"], it["icon"], it["name"]
    fish = re.search(r"inv_misc_fish", icon) is not None
    if re.search(r"Deprecated|^Waylaid|/|^Monster - |\bTest\b|^OLD|\(old\)", name):
        return False
    if fish and (c == 7 and s in (8, 11) or c == 12 or c == 15 and s == 4 and re.match(r"Bloated ", name)):
        return True
    if fish and re.match(r"\d+ Pound ", name) or re.search(r"\bClam\b|\bPearl\b", name) and c in (7, 15):
        return True
    if c == 7 and s in (5, 6, 7, 9, 10, 12):
        return True
    if c == 7 and s == 11 and re.search(r"inv_misc_gem|uncutgem|Vial\b|\bOil\b", icon + " " + name):
        return True
    return c == 0 and s in (1, 2, 4) and re.search(r"inv_potion|inv_scroll", icon) is not None


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    items = tables(sys.argv[1])
    with io.open(os.path.join(HERE, "wowhead-fishing.json"), encoding="utf-8") as f:
        listed = json.load(f)["items"]
    own_shape, big, held = addon_ids()

    def look(it):
        """An item's picture, whether the class rule alone gives it, and its colour's name."""
        id = it["id"]
        own = big.get(id) or own_shape.get(id)
        if own:
            fish = painted(it["icon"], own)
            return fish or own, not fish, None
        rule = by_class(id, it["class"], it["sub"], it["slot"])
        shape = by_item(it["name"], it["icon"], it["class"], it["sub"])
        if shape == "fish":      # a fish keeps the two bodies the class rule gives fish, wherever the game files it
            shape = "slim" if id in SLIM or id % 3 == 0 else "fish"
        if shape is None and id in held:
            shape = "chest" if held[id] == "locked" else "crate"
        shape = shape or rule
        fish = painted(it["icon"], shape)
        if fish:
            return fish, False, None
        return shape, shape == rule, tint(it["name"], shape)

    rows, missing = [], []
    for src, ids in (("wowhead", listed), ("addon", sorted(set(own_shape) | set(big) | set(held))),
                     ("client", sorted(i for i, it in items.items() if family(it)))):
        have = set(r["id"] for r in rows)
        for id in ids:
            if id in have:
                continue
            if id not in items:
                missing.append(id)
                continue
            it = dict(items[id])
            it["shape"], _, colour = look(it)
            it["from"] = src
            if colour:
                it["tint"] = colour
            rows.append(it)
    rows.sort(key=lambda r: r["id"])

    # by item, for the whole of the classes whose rule can't tell: what the game could ever put in the water
    wide = set(r["id"] for r in rows)
    wide |= set(i for i, it in items.items() if it["class"] in (3, 5, 7, 13) or it["class"] == 0 and it["sub"] != 6
                or it["class"] == 15 and it["sub"] in (0, 1, 4))
    shapes, tints = {}, {}
    for id in sorted(wide):
        shape, plain, colour = look(items[id])
        if not plain:
            shapes.setdefault(shape, []).append(id)
        if colour:
            tints.setdefault(colour, []).append(id)

    def packed(ids, indent):
        out, line = [], ""
        for i in ids:
            if len(line) + len(str(i)) > 150:
                out.append(line)
                line = ""
            line += (" " if line else "") + str(i)
        out.append(line)
        return (' ..\n' + indent).join('"%s"' % (l + (" " if k < len(out) - 1 else "")) for k, l in enumerate(out))

    lua = ["-- Written by tools/catch_art.py from the game's item tables: don't edit it by hand.",
           "-- What an item caught looks like in the Fishing window's water, where its class doesn't say: shapes, a picture's",
           "-- name -> the items drawn as it; tints, a colour -> { red, green, blue, the items }. Waterline.lua reads it.",
           "local _, FA = ...", "FA.CatchArt = {", "  shapes = {"]
    for shape in sorted(shapes):
        lua.append("    %s = %s," % (shape, packed(shapes[shape], "      ")))
    lua += ["  },", "  tints = {"]
    for key, rgb, _, _ in TINTS:
        if key in tints:
            lua.append("    %s = { %.2f, %.2f, %.2f, %s }," % ((key,) + rgb + (packed(tints[key], "      "),)))
    lua += ["  },", "}", ""]
    with io.open(os.path.join(ROOT, "Data", "CatchArt.lua"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lua))
    body = ",\n".join(" " + json.dumps(r, ensure_ascii=False) for r in rows)
    with io.open(os.path.join(HERE, "list.json"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write('{"_about": "Written by tools/catch_art.py: what fishing brings up, with the picture each is drawn as. '
                'from: wowhead (on a zone\'s fishing list), addon (known to the addon by item), client (of the same '
                'families in the game\'s tables).",\n"build": %s,\n"items": [\n%s\n]}\n'
                % (json.dumps(os.path.basename(os.path.normpath(sys.argv[1]))), body))
    count = {}
    for r in rows:
        count[r["from"]] = count.get(r["from"], 0) + 1
    print("%d items listed %s; %d named by item, %d coloured by item; %d shapes" %
          (len(rows), count, sum(len(v) for v in shapes.values()), sum(len(v) for v in tints.values()),
           len(set(r["shape"] for r in rows) | set(shapes))))
    if missing:
        print("not in the game's tables: " + ", ".join(str(i) for i in missing))


if __name__ == "__main__":
    main()
