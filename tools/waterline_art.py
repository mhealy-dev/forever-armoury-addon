"""Draws the Waterline fishing window's textures (Textures/*.tga) and turns its font into the .ttf the game reads.

    python tools/waterline_art.py [folder with the BarlowSemiCondensed .woff2 files]

Needs Pillow, and fontTools with brotli for the font. The fish are white or grey and the addon tints
them; the clam and the pearls have their own colours, after their icons in the game."""
import math
import os
import re
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Textures")
S = 16      # drawn this much larger, then brought down


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def save(im, name):
    im.convert("RGBA").save(os.path.join(OUT, name + ".tga"), compression="tga_rle")


def gradient(name, top, bottom, h=128):
    im = Image.new("RGBA", (8, h))
    a, b = rgb(top), rgb(bottom)
    for y in range(h):
        t = y / (h - 1)
        for x in range(8):
            im.putpixel((x, y), tuple(round(p + (q - p) * t) for p, q in zip(a, b)) + (255,))
    save(im, name)


def path(d):
    """The outlines of an SVG path of M, L, C and Z, as lists of points."""
    tok = re.findall(r"[MLCZ]|-?\d*\.?\d+", d)
    out, cur, i, cmd = [], None, 0, None
    while i < len(tok):
        if tok[i] in "MLCZ":
            cmd = tok[i]
            i += 1
            if cmd == "Z":
                continue
        n = {"M": 2, "L": 2, "C": 6}[cmd]
        v = [float(x) for x in tok[i:i + n]]
        i += n
        if cmd == "M":
            cur = [(v[0], v[1])]
            out.append(cur)
            cmd = "L"
        elif cmd == "L":
            cur.append((v[0], v[1]))
        else:
            p0 = cur[-1]
            for k in range(1, 25):
                t = k / 24
                u = 1 - t
                cur.append(tuple(u ** 3 * p0[j] + 3 * u * u * t * v[j] + 3 * u * t * t * v[2 + j] + t ** 3 * v[4 + j] for j in (0, 1)))
    return out


def shape(name, d, size=(64, 32), scale=2.25, marks=(), holes=None):
    """A catch, facing right: lit from above, with darker marks (an eye, a gill; a fifth number is a line's own shade).
    holes: a path cut out of it."""
    w, h = size[0] * S // 2, size[1] * S // 2
    k = scale * S / 2
    at = lambda p: (w / 2 + p[0] * k, h / 2 + p[1] * k)
    mask = Image.new("L", (w, h))
    dr = ImageDraw.Draw(mask)
    for poly in path(d):
        dr.polygon([at(p) for p in poly], fill=255)
    for poly in path(holes or ""):
        dr.polygon([at(p) for p in poly], fill=0)
    light = Image.new("L", (1, h))
    for y in range(h):
        light.putpixel((0, y), round(255 - 95 * min(1, max(0, (y / h - 0.22) / 0.56))))
    body = light.resize((w, h))
    dr = ImageDraw.Draw(body)
    for m in marks:
        if len(m) == 3:
            x, y = at(m[:2])
            r = m[2] * k
            dr.ellipse((x - r, y - r, x + r, y + r), fill=30)
        else:
            dr.line([at(m[:2]), at(m[2:4])], fill=m[4] if len(m) > 4 else 110, width=round(0.5 * k))
    im = Image.merge("RGBA", (body, body, body, mask)).resize(size, Image.LANCZOS)
    save(im, name)


def ball(x, y, r, n=28):
    """A circle as a path."""
    return "M" + " L".join("%.3f %.3f" % (x + r * math.cos(i * 2 * math.pi / n), y + r * math.sin(i * 2 * math.pi / n)) for i in range(n)) + " Z "


def fish(name, top, belly, fin, eye=(0.95, 0.85, 0.3), form="std", fat=False, spines=False, spots=None, stripes=None,
         mouth=None, teeth=False, whiskers=False, scales=False):
    """A fish in its own colours, after its icon in the game: facing right, the back in `top`, the belly in `belly`.
    form: std, slim, deep, snout (a long pointed head), beak (smooth, the mouth open) or blunt (a great head and mouth).
    fat: a bloated one."""
    n = 16
    w, h = 64 * n, 32 * n
    k = w / 28.4
    half = {"std": 4.6, "slim": 3.4, "deep": 5.2, "snout": 3.6, "beak": 4.4, "blunt": 5.0}[form] * (1.3 if fat else 1)
    half = min(half, 4.6 if spines else 5.3)
    rise = min(2.2, 6.5 - half)
    mid = {"blunt": 0.70, "deep": 0.6}.get(form, 0.56)
    nose = {"blunt": 3.4, "snout": 1.25, "beak": 1.6}.get(form, 2.0)
    x0, x1, thin = -7.2, 12.4 if form != "blunt" else 11.4, 1.2
    cy = 1.0 if spines else 0.3
    at = lambda x, y: (w / 2 + x * k, h / 2 + (y + cy) * k)
    rgb = lambda c, f=1.0: tuple(max(0, min(255, round(v * 255 * f))) for v in c) + (255,)

    def tall(t):
        if t < mid:
            u = (mid - t) / mid
            return thin + (half - thin) * (1 - u * u)
        u = (t - mid) / (1 - mid)
        return half * max(0.0, 1 - u ** nose) ** (1 / nose)
    ts = [i / 60 for i in range(61)]
    xs = [x0 + (x1 - x0) * t for t in ts]
    body = [(x, -tall(t)) for x, t in zip(xs, ts)] + [(x, tall(t) * (1.1 if fat else 1)) for x, t in reversed(list(zip(xs, ts)))]
    im = Image.new("RGBA", (w, h), rgb(top)[:3] + (0,))
    d = ImageDraw.Draw(im)
    poly = lambda pts, c: d.polygon([at(*q) for q in pts], fill=c)
    # the fins behind the body
    fc, fd = rgb(fin), rgb(fin, 0.72)
    poly([(x0 + 0.6, -thin), (-13.2, -5.6), (-11.4, 0), (-13.2, 5.6), (x0 + 0.6, thin)], fc)
    for a in (-3.4, 0, 3.4):
        d.line([at(x0, a * 0.2), at(-12.4, a)], fill=fd, width=round(0.3 * k))
    a, b = (0.24, 0.74) if spines else (0.34, 0.66)
    span = [t for t in ts if a <= t <= b]
    if spines:
        saw = []
        for i, t in enumerate(span):
            x = x0 + (x1 - x0) * t
            up = (3.4 if i % 4 == 0 else 1.0) * (0.55 + 0.45 * (i / len(span)))
            saw.append((x - (0.9 if i % 4 == 0 else 0), -tall(t) - up + 0.6))
        poly([(x0 + (x1 - x0) * a, -tall(a) + 0.8)] + saw + [(x0 + (x1 - x0) * b, -tall(b) + 0.8)], fc)
    else:
        poly([(x0 + (x1 - x0) * a, -tall(a) + 0.6)] + [(x0 + (x1 - x0) * t - 1.2, -tall(t) - rise * math.sin(math.pi * (t - a) / (b - a)) ** 0.6) for t in span]
             + [(x0 + (x1 - x0) * b, -tall(b) + 0.6)], fc)
    low = tall(0.42) * (1.1 if fat else 1)
    poly([(x0 + (x1 - x0) * 0.5, low - 0.6), (x0 + (x1 - x0) * 0.36, min(low + 2.2, 6.4)), (x0 + (x1 - x0) * 0.3, low - 0.6)], fc)
    # the body: the back's colour running into the belly's, lit from above
    mask = Image.new("L", (w, h))
    ImageDraw.Draw(mask).polygon([at(*q) for q in body], fill=255)
    skin = Image.new("RGBA", (w, h))
    for y in range(h):
        v = ((y - h / 2) / k - cy) / half                    # -1 the back, 1 the belly
        t = max(0.0, min(1.0, (v + 0.05) / 0.7))
        lit = 1.1 - 0.2 * max(0.0, min(1.0, (v + 1) / 2))
        ImageDraw.Draw(skin).line([(0, y), (w, y)], fill=rgb(tuple(p + (q - p) * t for p, q in zip(top, belly)), lit))
    sd = ImageDraw.Draw(skin)
    if stripes:
        for t in (0.26, 0.4, 0.54, 0.68):
            x = x0 + (x1 - x0) * t
            sd.line([at(x + 0.8, -half), at(x - 0.6, half * 0.35)], fill=rgb(stripes), width=round(0.8 * k))
    if spots:
        for i in range(16):
            x, y, r = x0 + 2 + (i * 11 % 15), -half * 0.8 + (i * 5 % 9) * half / 7.5, 0.45 + (i % 3) * 0.16
            sd.ellipse((at(x - r, y - r), at(x + r, y + r)), fill=rgb(spots))
    if scales:
        for i in range(5):
            for j in range(4):
                x, y = x0 + 3 + i * 2.1 + (j % 2), -half * 0.6 + j * half * 0.42
                sd.arc((at(x - 1, y - 1), at(x + 1, y + 1)), -70, 70, fill=rgb(top, 0.6), width=round(0.22 * k))
    hx = x0 + (x1 - x0) * (0.80 if form != "blunt" else 0.74)
    big = form == "blunt"
    sd.arc((at(hx - 3.2, -half * 1.1), at(hx - 0.6, half * 1.1)), -62, 62, fill=rgb(top, 0.62), width=round(0.32 * k))     # the gill
    if mouth:
        if big:      # a great open mouth, low on the head
            mx, my, mr = x1 - 2.6, half * 0.36, half * 0.5
            sd.ellipse((at(mx - mr * 1.2, my - mr), at(mx + mr * 1.5, my + mr * 0.9)), fill=rgb(mouth))
            if teeth:
                for i in range(5):
                    tx = mx - mr + i * mr * 0.55
                    sd.polygon([at(tx, my - mr * 0.9), at(tx + mr * 0.42, my - mr * 0.9), at(tx + mr * 0.21, my - mr * 0.25)], fill=(250, 248, 236, 255))
                    sd.polygon([at(tx, my + mr * 0.85), at(tx + mr * 0.42, my + mr * 0.85), at(tx + mr * 0.21, my + mr * 0.3)], fill=(250, 248, 236, 255))
        else:        # jaws parted at the nose
            sd.polygon([at(x1 + 0.4, -0.2), at(x1 - 3.4, 0.5), at(x1 + 0.4, 1.9)], fill=rgb(mouth))
            if teeth:
                for i in range(4):
                    tx = x1 - 3 + i * 0.8
                    sd.polygon([at(tx, 0.3), at(tx + 0.6, 0.2), at(tx + 0.3, 1.0)], fill=(250, 248, 236, 255))
    else:
        sd.line([at(x1 - 0.2, 0.6), at(x1 - 2.6, 0.9)], fill=rgb(top, 0.5), width=round(0.28 * k))
    ex, ey, er = hx + (1.4 if big else 1.2), -half * (0.42 if big else 0.34), 1.5 if big else 1.05
    sd.ellipse((at(ex - er, ey - er), at(ex + er, ey + er)), fill=(246, 246, 238, 255))
    sd.ellipse((at(ex - er * 0.74, ey - er * 0.74), at(ex + er * 0.74, ey + er * 0.74)), fill=rgb(eye))
    sd.ellipse((at(ex - er * 0.36, ey - er * 0.36), at(ex + er * 0.36, ey + er * 0.36)), fill=(16, 16, 22, 255))
    px = hx - 2.6
    sd.polygon([at(px, half * 0.15), at(px - 3, half * 0.62), at(px - 0.4, half * 0.5)], fill=fd)                       # the fin at its side
    im.paste(skin, (0, 0), mask)
    if whiskers:
        d = ImageDraw.Draw(im)
        for dy in (1.6, 3.0):
            d.line([at(x1 - 1.4, 1.2), at(x1 - 0.2, 1.2 + dy), at(x1 + 1.4, 1.6 + dy)], fill=rgb(top, 0.7), width=round(0.26 * k))
    # a dark edge round all of it, so that it reads against the water
    edge = im.getchannel("A").filter(ImageFilter.MaxFilter(2 * round(0.2 * k) + 1))
    out = Image.new("RGBA", (w, h), rgb(top, 0.34)[:3] + (0,))
    out.putalpha(edge)
    out.alpha_composite(im)
    save(out.resize((64, 32), Image.LANCZOS), name)


# The fish by the number of their icon (inv_misc_fish_NN and, for head_NN, inv_misc_monsterhead_NN), in the icon's colours.
# FAT: the icons a bloated fish has. tools/catch_art.py says which item has which icon.
PINK = (0.86, 0.34, 0.50)
FISH = {
    "fish_01": dict(top=(0.62, 0.74, 0.26), belly=(0.86, 0.93, 0.96), fin=(0.80, 0.82, 0.34), form="snout", mouth=(0.2, 0.22, 0.16), teeth=True, eye=(0.75, 0.85, 0.5)),
    "fish_02": dict(top=(0.24, 0.55, 0.56), belly=(0.86, 0.94, 0.94), fin=(0.20, 0.46, 0.44), eye=(0.8, 0.9, 0.9)),
    "fish_03": dict(top=(0.86, 0.72, 0.20), belly=(0.96, 0.90, 0.62), fin=(0.82, 0.50, 0.18), mouth=(0.3, 0.16, 0.1), teeth=True, eye=(0.95, 0.9, 0.5)),
    "fish_04": dict(top=(0.28, 0.70, 0.50), belly=(0.80, 0.93, 0.86), fin=(0.92, 0.60, 0.20), spines=True, scales=True, eye=(0.5, 0.85, 0.5)),
    "fish_05": dict(top=(0.56, 0.30, 0.28), belly=(0.86, 0.68, 0.62), fin=(0.44, 0.22, 0.22), spots=(0.90, 0.78, 0.70), mouth=(0.25, 0.1, 0.1), eye=(0.9, 0.6, 0.5)),
    "fish_06": dict(top=(0.78, 0.30, 0.36), belly=(0.96, 0.82, 0.84), fin=(0.70, 0.22, 0.26), mouth=(0.35, 0.1, 0.14), eye=(0.9, 0.75, 0.75)),
    "fish_08": dict(top=(0.28, 0.60, 0.82), belly=(0.74, 0.88, 0.94), fin=(0.92, 0.56, 0.46), form="deep", spines=True, eye=(0.9, 0.9, 0.95)),
    "fish_19": dict(top=(0.76, 0.62, 0.30), belly=(0.92, 0.86, 0.62), fin=(0.90, 0.84, 0.60), spines=True, eye=(0.3, 0.3, 0.6)),
    "fish_20": dict(top=(0.34, 0.60, 0.86), belly=(0.80, 0.90, 0.96), fin=(0.78, 0.90, 0.96), spines=True, eye=(0.5, 0.8, 0.95)),
    "fish_21": dict(top=(0.54, 0.40, 0.82), belly=(0.82, 0.78, 0.96), fin=(0.80, 0.78, 0.96), spines=True, eye=(0.8, 0.6, 0.95)),
    "fish_22": dict(top=(0.80, 0.34, 0.20), belly=(0.94, 0.86, 0.72), fin=(0.62, 0.24, 0.16), form="beak", mouth=(0.2, 0.1, 0.1), eye=(0.95, 0.9, 0.8)),
    "fish_23": dict(top=(0.20, 0.28, 0.62), belly=(0.92, 0.90, 0.70), fin=(0.16, 0.22, 0.50), form="beak", mouth=(0.1, 0.1, 0.2), eye=(0.9, 0.9, 0.95)),
    "fish_24": dict(top=(0.24, 0.70, 0.66), belly=(0.92, 0.84, 0.88), fin=(0.18, 0.54, 0.52), form="beak", mouth=(0.1, 0.2, 0.2), eye=(0.95, 0.9, 0.4)),
    "fish_25": dict(top=(0.46, 0.62, 0.42), belly=(0.76, 0.84, 0.70), fin=(0.34, 0.48, 0.34), form="blunt", mouth=PINK, teeth=True, eye=(0.3, 0.3, 0.2)),
    "fish_26": dict(top=(0.42, 0.50, 0.78), belly=(0.74, 0.80, 0.92), fin=(0.30, 0.38, 0.62), form="blunt", mouth=(0.16, 0.44, 0.34), teeth=True, eye=(0.3, 0.8, 0.5)),
    "fish_27": dict(top=(0.76, 0.60, 0.40), belly=(0.92, 0.84, 0.68), fin=(0.60, 0.46, 0.30), form="blunt", mouth=PINK, teeth=True, eye=(0.3, 0.2, 0.2)),
    "fish_28": dict(top=(0.72, 0.72, 0.50), belly=(0.88, 0.88, 0.74), fin=(0.58, 0.60, 0.42), form="slim", eye=(0.85, 0.85, 0.5)),
    "fish_30": dict(top=(0.34, 0.56, 0.56), belly=(0.80, 0.88, 0.86), fin=(0.26, 0.44, 0.44), stripes=(0.80, 0.42, 0.42), whiskers=True, eye=(0.9, 0.9, 0.9)),
    "fish_31": dict(top=(0.62, 0.60, 0.46), belly=(0.90, 0.88, 0.74), fin=(0.48, 0.46, 0.36), form="blunt", mouth=(0.2, 0.18, 0.14), teeth=True, eye=(0.6, 0.85, 0.95)),
    "fish_32": dict(top=(0.30, 0.46, 0.58), belly=(0.74, 0.84, 0.90), fin=(0.22, 0.34, 0.44), form="blunt", mouth=(0.1, 0.16, 0.2), teeth=True, eye=(0.7, 0.9, 0.95)),
    "fish_33": dict(top=(0.52, 0.26, 0.32), belly=(0.92, 0.78, 0.72), fin=(0.40, 0.18, 0.24), form="blunt", mouth=(0.2, 0.08, 0.1), teeth=True, eye=(0.75, 0.85, 0.95)),
    "fish_68": dict(top=(0.96, 0.70, 0.14), belly=(0.98, 0.88, 0.48), fin=(0.34, 0.60, 0.86), form="deep", eye=(0.3, 0.3, 0.5)),
    "head_01": dict(top=(0.92, 0.76, 0.16), belly=(0.96, 0.88, 0.50), fin=(0.86, 0.26, 0.16), form="blunt", stripes=(0.86, 0.26, 0.16), mouth=(0.3, 0.1, 0.08), teeth=True, eye=(0.2, 0.3, 0.9)),
    "head_02": dict(top=(0.14, 0.50, 0.72), belly=(0.36, 0.76, 0.80), fin=(0.10, 0.32, 0.56), form="blunt", stripes=(0.08, 0.30, 0.52), mouth=(0.06, 0.14, 0.26), teeth=True, eye=(0.8, 0.2, 0.6)),
    "head_03": dict(top=(0.30, 0.76, 0.40), belly=(0.62, 0.90, 0.56), fin=(0.18, 0.52, 0.30), form="blunt", stripes=(0.16, 0.52, 0.30), mouth=(0.08, 0.24, 0.14), teeth=True, eye=(0.2, 0.6, 0.85)),
    "head_04": dict(top=(0.40, 0.30, 0.62), belly=(0.62, 0.54, 0.80), fin=(0.28, 0.20, 0.46), form="blunt", stripes=(0.26, 0.18, 0.44), mouth=(0.12, 0.08, 0.2), teeth=True, eye=(0.5, 0.7, 0.2)),
}
FAT = ("fish_02", "fish_04", "fish_06", "fish_08", "fish_20", "fish_24", "fish_27", "fish_30", "fish_31", "head_01", "head_03", "head_04")


def things():
    """What comes out of the water that never swam, each as itself: white, for the addon to colour. Waterline.lua's Looks
    says which item is which. The small ones are as wide as they are high; a weapon, a bar and a scroll lie on their side."""
    sq = dict(size=(32, 32))
    # metal, stone and gems
    shape("bar", "M-11 0 L-8 -4.8 L8 -4.8 L11 0 L11 4.8 L-11 4.8 Z", marks=((-11, 0, 11, 0), (-8, -4.8, -6.6, 0), (8, -4.8, 6.6, 0)))
    shape("ore", "M-6 3 L-4.6 -2 L-1.6 -5.2 L2.6 -4.6 L5.9 -0.6 L5.6 4 L2 5.9 L-3.6 5.6 Z",
          marks=((-1.6, -5.2, 0, 0.4), (0, 0.4, 5.9, -0.6), (0, 0.4, -3.6, 5.6), (2.6, 2.6, 0.9), (-3, 1.4, 0.7), (1.6, -2.4, 0.6)), **sq)
    shape("stone", "M-6 -2 C-6 -4.6 -4 -5 -2 -5 L3 -5 C5.6 -5 6.2 -3 6.2 -1 L6.2 2.6 C6.2 4.8 4.6 5.2 2.6 5.2 L-3.6 5.2 C-5.6 5.2 -6 3.6 -6 2 Z",
          marks=((-2, -5, -0.4, -1.6), (-0.4, -1.6, -2.4, 1), (3.4, 5.2, 2.6, 2.4)), **sq)
    shape("gem", "M-3.6 -5.6 L3.6 -5.6 L6.3 -1.8 L0 6.2 L-6.3 -1.8 Z",
          marks=((-6.3, -1.8, 6.3, -1.8), (-3.6, -5.6, -2, -1.8), (3.6, -5.6, 2, -1.8), (-2, -1.8, 0, 6.2), (2, -1.8, 0, 6.2)), **sq)
    shape("shard", "M-1.6 -6.4 L2 -3.6 L3.2 3 L0.6 6.4 L-2.8 4.4 L-3.8 -1.6 Z M4 -1 L6.2 1.8 L5.4 5.2 L3.8 5.8 L4.2 3 Z",
          marks=((-1.6, -6.4, -0.2, 0.6), (-0.2, 0.6, 0.6, 6.4), (-0.2, 0.6, 3.2, 3), (-0.2, 0.6, -3.8, -1.6)), **sq)
    shape("coin", ball(0, 0, 6.1), marks=((-2.2, 0, 0, -2.6), (0, -2.6, 2.2, 0), (2.2, 0, 0, 2.6), (0, 2.6, -2.2, 0)), **sq)
    # what is drunk, read and opened
    shape("potion", "M-1.7 -6.3 L1.7 -6.3 L1.7 -5 L1.2 -5 L1.2 -2.2 C4.6 -1.4 5.7 1 5.7 2.3 C5.7 5 3 6.3 0 6.3 C-3 6.3 -5.7 5 -5.7 2.3 C-5.7 1 -4.6 -1.4 -1.2 -2.2 L-1.2 -5 L-1.7 -5 Z",
          marks=((-5.3, 1.2, 5.3, 1.2), (-1.2, -4, 1.2, -4)), **sq)
    shape("vial", "M-2.8 -6.3 L2.8 -6.3 L2.8 -5 L2.2 -5 L2.2 4 C2.2 7 -2.2 7 -2.2 4 L-2.2 -5 L-2.8 -5 Z",
          marks=((-2.2, 0, 2.2, 0), (-2.2, -3.6, 2.2, -3.6, 170)), **sq)
    shape("bottle", "M-1.1 -6.4 L1.1 -6.4 L1.1 -3.2 C1.3 -1.8 3.2 -1.4 3.2 0.6 L3.2 5.6 C3.2 6.2 2.8 6.4 2.2 6.4 L-2.2 6.4 C-2.8 6.4 -3.2 6.2 -3.2 5.6 L-3.2 0.6 C-3.2 -1.4 -1.3 -1.8 -1.1 -3.2 Z",
          marks=((-3.2, 1.4, 3.2, 1.4), (-3.2, 4.2, 3.2, 4.2), (-1.1, -5.2, 1.1, -5.2)), **sq)
    shape("scroll", "M-11 -3.2 C-12.8 -3.2 -12.8 3.2 -11 3.2 L11 3.2 C12.8 3.2 12.8 -3.2 11 -3.2 Z M-2 3 L2 3 L1.4 6.6 L0 5.4 L-1.4 6.6 Z",
          marks=((-1.6, -3.2, -1.6, 3.2), (1.6, -3.2, 1.6, 3.2), (-11, 0, 1), (11, 0, 1), (-9, -3.2, -9, 3.2, 170), (9, -3.2, 9, 3.2, 170)))
    shape("book", "M-5 -5.9 L4.6 -5.9 C5.4 -5.9 5.7 -5.3 5.7 -4.6 L5.7 5.9 L-5 5.9 C-5.8 5.9 -6.1 5 -6.1 4.4 L-6.1 -4.6 C-6.1 -5.4 -5.6 -5.9 -5 -5.9 Z",
          marks=((-3.7, -5.9, -3.7, 5.9), (-5, 4.3, 5.7, 4.3), (1, -1.4, 1.3)), **sq)
    shape("chest", "M-6.3 -1 C-6.3 -5.8 6.3 -5.8 6.3 -1 L6.3 5.7 L-6.3 5.7 Z",
          marks=((-6.3, -0.6, 6.3, -0.6), (-3.5, -4.3, -3.5, 5.7), (3.5, -4.3, 3.5, 5.7), (0, 1, 1.1)), **sq)
    shape("bag", "M-2.7 -6.1 L2.7 -6.1 L1.8 -3.6 C5.6 -1.6 6.3 1.6 5.7 3.8 C5.1 6 2.6 6.3 0 6.3 C-2.6 6.3 -5.1 6 -5.7 3.8 C-6.3 1.6 -5.6 -1.6 -1.8 -3.6 Z",
          marks=((-2.1, -3.7, 2.1, -3.7),), **sq)
    shape("sack", "M-4.8 -3.2 C-2.8 -4.4 -1.6 -4 -0.6 -4.4 L-1.8 -6.3 L2.6 -6.4 L1.6 -4.2 C3.4 -3.8 4.6 -4 5.2 -3 C6.5 0 6.5 3.6 5.2 5.9 L-5 5.9 C-6.5 3.4 -6.3 -0.6 -4.8 -3.2 Z",
          marks=((-1, -4.3, 1.8, -4.3), (-2.6, -0.4, -2, 3.4, 170), (2.2, -0.8, 2.8, 3, 170)), **sq)
    shape("key", ball(-8.8, 0, 4.4) + "M-5 -0.9 L12.6 -0.9 L12.6 0.9 L-5 0.9 Z M7 0.9 L7 4.4 L8.8 4.4 L8.8 0.9 Z M10.6 0.9 L10.6 3.4 L12.6 3.4 L12.6 0.9 Z",
          holes=ball(-8.8, 0, 2.2))
    # cloth, leather, herbs and what enchanters and engineers use
    shape("cloth", "M-6.3 -1.6 L-1 -4.9 L6.3 -2.5 L6.3 2.6 L1 5.5 L-6.3 2.9 Z",
          marks=((-6.3, -1.6, 1, 1), (1, 1, 6.3, -2.5), (1, 1, 1, 5.5), (-6.3, 0.7, 1, 3.3, 170), (1, 3.3, 6.3, 0.1, 170)), **sq)
    shape("hide", "M-6.3 -5.7 L-3.4 -4.2 L0 -5 L3.4 -4.2 L6.3 -5.7 L4.6 -1.8 L5 1.6 L6.3 5.7 L3 4.4 L0 6.1 L-3 4.4 L-6.3 5.7 L-5 1.6 L-4.6 -1.8 Z",
          marks=((0, -3, 0, 3.4, 170),), **sq)
    shape("scale", "M0 -6.3 C4.4 -6 6 -2 5.6 1 C5 4.4 2.4 6 0 6.4 C-2.4 6 -5 4.4 -5.6 1 C-6 -2 -4.4 -6 0 -6.3 Z",
          marks=((-4, -1.6, 0, 0.8), (0, 0.8, 4, -1.6), (-3, 2, 0, 4), (0, 4, 3, 2), (-2.6, -4.2, 0, -2.6), (0, -2.6, 2.6, -4.2)), **sq)
    shape("herb", "M0 6.4 L-0.7 6.4 L-0.5 0 C-3.6 0.6 -5.9 -1.2 -6.1 -3.6 C-3.2 -4 -1.2 -2.6 -0.5 -0.8 L-0.4 -2.4 C-1.7 -4.2 -0.8 -6 0.4 -6.4 C2 -5.2 1.8 -3.2 0.7 -2.2 L0.7 -0.4 C1.6 -2.4 3.8 -3.4 6.1 -2.8 C5.6 -0.4 3.4 1 0.7 0.6 L0.7 6.4 Z",
          marks=((-0.5, 0, -4.6, -2.8, 170), (0.7, 0.6, 4.6, -1.8, 170)), **sq)
    shape("dust", "M-6.4 5 C-4 4.4 -2.6 -0.6 0 -1 C2.6 -0.6 4 4.4 6.4 5 L6.4 5.9 L-6.4 5.9 Z M-3.4 -5.4 L-2.6 -3.9 L-3.4 -2.4 L-4.2 -3.9 Z M2.6 -6.4 L3.6 -4.7 L2.6 -3 L1.6 -4.7 Z M5 -1.8 L5.6 -0.8 L5 0.2 L4.4 -0.8 Z", **sq)
    shape("essence", "M0 -6.4 C0.7 -2 2 -0.7 6.4 0 C2 0.7 0.7 2 0 6.4 C-0.7 2 -2 0.7 -6.4 0 C-2 -0.7 -0.7 -2 0 -6.4 Z " + ball(0, 0, 2.2), **sq)
    shape("mote", "M0 -6.4 C1 -4 5.5 -2.6 5.5 1.4 C5.5 4.4 3 6.3 0 6.3 C-3 6.3 -5.5 4.4 -5.5 1.4 C-5.5 -0.6 -4.2 -1.8 -3.4 -3.2 C-2.8 -1.8 -2.2 -1.2 -1.4 -1 C-2 -3.4 -1 -5.4 0 -6.4 Z",
          marks=((0, 2.4, 1.7),), **sq)
    teeth = []
    for i in range(32):
        a, r = (i + 0.5) * 2 * math.pi / 32, 6.3 if i % 4 < 2 else 4.7
        teeth.append("%.3f %.3f" % (r * math.cos(a), r * math.sin(a)))
    shape("cog", "M" + " L".join(teeth) + " Z", holes=ball(0, 0, 1.9), **sq)
    # what is left of something
    shape("bone", ball(-4.6, 3, 1.7) + ball(-3, 4.6, 1.7) + ball(4.6, -3, 1.7) + ball(3, -4.6, 1.7) + "M-4.4 3.2 L3.2 -4.4 L4.4 -3.2 L-3.2 4.4 Z", **sq)
    shape("skull", "M0 -6.3 C4 -6.3 6.1 -3.6 6.1 -0.6 C6.1 1.4 5 2.6 3.8 3.2 L3.8 6.1 L-3.8 6.1 L-3.8 3.2 C-5 2.6 -6.1 1.4 -6.1 -0.6 C-6.1 -3.6 -4 -6.3 0 -6.3 Z",
          marks=((-2.5, -0.5, 1.5), (2.5, -0.5, 1.5), (0, 2.3, 0.6), (-1.3, 4.3, -1.3, 6.1), (1.3, 4.3, 1.3, 6.1), (0, 4.3, 0, 6.1)), **sq)
    shape("bones", "M13.4 0 L7 -4.2 L7 4.2 Z M7 -0.55 L-9 -0.55 L-9 0.55 L7 0.55 Z M-9 0 L-13.4 -4.6 L-11.8 0 L-13.4 4.6 Z "
          + " ".join("M%g %g L%g %g L%g %g L%g %g Z" % (x + 0.9, -h, x + 1.7, -h, x + 0.4, h, x - 0.4, h) for x, h in ((4, 4.8), (1, 4.6), (-2, 4), (-5, 3.2), (-7.4, 2.2))),
          marks=((9.2, -0.7, 0.7),))
    shape("egg", "M0 -6.4 C3.4 -6.4 5 -1 5 1.6 C5 4.6 2.8 6.4 0 6.4 C-2.8 6.4 -5 4.6 -5 1.6 C-5 -1 -3.4 -6.4 0 -6.4 Z",
          marks=((-1.6, -1, 0.6), (1.8, 1.6, 0.7), (-1, 3.4, 0.5), (1, -3.4, 0.5)), **sq)
    shape("shell", "M0 5.6 L-1.7 6.3 L-2.2 4.6 C-5.6 3.6 -6.7 0 -5.6 -2.6 C-4.4 -5.4 -1.8 -6.3 0 -6.3 C1.8 -6.3 4.4 -5.4 5.6 -2.6 C6.7 0 5.6 3.6 2.2 4.6 L1.7 6.3 Z",
          marks=((0, 4.6, 0, -6.3), (0, 4.6, -3.4, -5), (0, 4.6, 3.4, -5), (0, 4.6, -5.6, -1.6), (0, 4.6, 5.6, -1.6)), **sq)
    shape("feather", "M-13 1 L-6 0.6 C-2 -5 6 -5.6 13 -3 C9 3 0 5 -6 1.6 L-13 2 Z", marks=((-6, 1.1, 11, -2.7), (0, -0.4, -1, -3.2, 170), (4, -1.4, 3.4, -4.4, 170), (1, -0.6, 2, 3, 170)))
    shape("hook", "M1.2 -5 L2.8 -5 L2.8 2.4 C2.8 7.6 -4.8 7.6 -4.8 2.4 L-4.8 0.4 L-6.3 1.6 L-4 -2.6 L-1.7 1.6 L-3.2 0.6 L-3.2 2.4 C-3.2 5.4 1.2 5.4 1.2 2.4 Z " + ball(2, -5.2, 1.5),
          holes=ball(2, -5.2, 0.6), **sq)
    shape("bloated", "M12 0 C8 -8.6 -1 -8.8 -6.5 -2.4 L-12.4 -6 C-11.4 -2 -11.4 2 -12.4 6 L-6.5 2.4 C-1 8.8 8 8.6 12 0 Z M1 -6.4 L-3 -8.6 L-5 -4 Z",
          marks=((8.6, -1.7, 0.75), (5.6, -3.8, 5.2, 3.4)))
    # weapons, lying on their side, the point or the head to the right
    shape("sword", "M13.4 0 L10.6 -1.4 L-5 -1.4 L-5 -4.6 L-6.9 -4.6 L-6.9 -1 L-11.4 -1 C-13.6 -1.7 -13.6 1.7 -11.4 1 L-6.9 1 L-6.9 4.6 L-5 4.6 L-5 1.4 L10.6 1.4 Z",
          marks=((-4, 0, 9, 0, 170),))
    shape("dagger", "M9.6 0 L5.6 -2 L-3 -2 L-3 -4.2 L-4.9 -4.2 L-4.9 -1.1 L-8.6 -1.1 C-10.7 -1.7 -10.7 1.7 -8.6 1.1 L-4.9 1.1 L-4.9 4.2 L-3 4.2 L-3 2 L5.6 2 Z",
          marks=((-2, 0, 5, 0, 170),))
    shape("axe", "M-13 -0.9 L10.6 -0.9 L10.6 0.9 L-13 0.9 Z M3.4 -0.9 C3.8 -3 4.6 -4.6 3.6 -6.4 C7.6 -6.9 11 -5.6 12.6 -3 L10 -0.9 Z M3.4 0.9 L10 0.9 L10.6 2.2 L4 2.4 Z",
          marks=((5.2, -5.2, 10.6, -2.6, 170),))
    shape("mace", "M-13 -0.9 L6 -0.9 L6 0.9 L-13 0.9 Z M8.8 -6.6 L10 -3 L7.6 -3 Z M8.8 6.6 L10 3 L7.6 3 Z M13.8 0 L11.6 -1.3 L11.6 1.3 Z M4.6 -4.6 L7.2 -3 L6 -1.8 Z M4.6 4.6 L7.2 3 L6 1.8 Z "
          + ball(8.8, 0, 3.6), marks=((8.8, -3.6, 8.8, 3.6, 170),))
    shape("staff", "M-13.4 -0.7 L7.4 -0.7 L7.4 0.7 L-13.4 0.7 Z " + ball(10.2, 0, 3.3), holes=ball(10.2, 0, 1.5), marks=((-6, -0.7, -6, 0.7), (-4.6, -0.7, -4.6, 0.7)))
    shape("wand", "M-9 -0.9 L5 -0.6 L5 0.6 L-9 0.9 Z M8.6 -5 C9 -1.6 9.8 -0.6 13.4 0 C9.8 0.6 9 1.6 8.6 5 C8.2 1.6 7.4 0.6 3.8 0 C7.4 -0.6 8.2 -1.6 8.6 -5 Z",
          marks=((-7, -0.9, -7, 0.9), (-5.4, -0.9, -5.4, 0.9)))
    shape("bow", "M-10.4 5.2 C-6 -9.6 6 -9.6 10.4 5.2 L8.8 5.6 C5 -6.2 -5 -6.2 -8.8 5.6 Z M-9.8 4.9 L9.8 4.9 L9.8 5.6 L-9.8 5.6 Z", marks=((-1.4, -5.6, 1.4, -5.6),))
    shape("gun", "M-13.4 3.8 L-12.4 0 L-6 -2.2 L12.8 -2.2 L12.8 -0.5 L-1 -0.5 L-1 0.6 C-3 0.8 -3.6 2 -4.4 3.4 L-8 1.7 L-11.8 5 Z",
          marks=((-2.6, 1.7, 0.6), (-6, -2.2, -6, 1), (12.8, -1.35, 4, -1.35, 170)))
    # armour, by where it is worn
    shape("helm", "M-5.7 5.9 L-5.7 -0.6 C-5.7 -4.4 -3 -6.3 0 -6.3 C3 -6.3 5.7 -4.4 5.7 -0.6 L5.7 5.9 L2.6 5.9 L2.6 1.2 L0.9 1.2 L0.9 4 L-0.9 4 L-0.9 1.2 L-2.6 1.2 L-2.6 5.9 Z",
          marks=((-5.7, -0.6, 5.7, -0.6), (0, -6.3, 0, -0.6, 170)), **sq)
    shape("shoulder", "M-6.3 3.4 C-6.3 -2.4 -2.6 -5.6 1.6 -5.6 C4.4 -5.6 6.3 -3.6 6.3 -1.4 C6.3 0.8 4.6 1.6 3 1.4 C3.4 3.4 2 5.7 -0.6 5.7 L-6.3 5.7 Z",
          marks=((-6.3, 3.4, 2.6, 3.4), (2.8, -2.2, 0.9), (-5.2, -0.6, 0.6, -3.6, 170)), **sq)
    shape("tunic", "M-2.4 -6.1 C-1.2 -4.8 1.2 -4.8 2.4 -6.1 L6.4 -4 L5 -0.4 L3.4 -1.2 L3.4 6.1 L-3.4 6.1 L-3.4 -1.2 L-5 -0.4 L-6.4 -4 Z",
          marks=((-3.4, 3.2, 3.4, 3.2), (0, -4.9, 0, 3.2, 170)), **sq)
    shape("pants", "M-4.6 -6.1 L4.6 -6.1 L5.7 6.1 L1.3 6.1 L0 -1.2 L-1.3 6.1 L-5.7 6.1 Z", marks=((-4.7, -4.2, 4.7, -4.2),), **sq)
    shape("glove", "M-3.4 6.3 L-3.8 1.4 L-5.9 -0.8 L-4.6 -2.4 L-2.8 -1 L-2.8 -5 C-2.8 -6.7 -0.9 -6.7 -0.9 -5 L-0.6 -5.6 C-0.2 -6.9 1.5 -6.7 1.4 -5.2 L1.6 -5 C2.2 -6 3.6 -5.6 3.5 -4.2 L3.6 -3.6 C4.4 -4.2 5.4 -3.6 5.2 -2.4 L4.4 2 L3.8 6.3 Z",
          marks=((-3.6, 3.6, 4.1, 3.6), (-0.9, -5, -0.9, -1.6, 170), (1.5, -5, 1.5, -1.6, 170)), **sq)
    shape("bracer", "M-4.5 -5.6 C-2 -6.7 2 -6.7 4.5 -5.6 L3.4 5.6 C1.6 6.7 -1.6 6.7 -3.4 5.6 Z",
          marks=((-4.3, -3.4, 4.3, -3.4), (-3.6, 3.4, 3.6, 3.4), (0, -2.4, 0, 2.4, 170)), **sq)
    shape("belt", "M-13.4 -1.9 L13.4 -1.9 L13.4 1.9 L-13.4 1.9 Z M-3.6 -4.4 L3.6 -4.4 L3.6 4.4 L-3.6 4.4 Z",
          marks=((-2.2, -2.8, 2.2, -2.8), (2.2, -2.8, 2.2, 2.8), (2.2, 2.8, -2.2, 2.8), (-2.2, 2.8, -2.2, -2.8), (6.4, 0, 0.5), (8.8, 0, 0.5), (11.2, 0, 0.5)))
    shape("cloak", "M-2.6 -6.3 L2.6 -6.3 C3.2 -2 5 2 6.3 5 C4 6.5 2 5.2 0 6.3 C-2 5.2 -4 6.5 -6.3 5 C-5 2 -3.2 -2 -2.6 -6.3 Z",
          marks=((-1.4, -3, -2.6, 5, 170), (1.4, -3, 2.6, 5, 170), (0, -5.3, 0.8)), **sq)
    shape("shield", "M-5.7 -6.1 L5.7 -6.1 L5.7 0 C5.7 3.4 2.6 5.4 0 6.5 C-2.6 5.4 -5.7 3.4 -5.7 0 Z",
          marks=((0, -6.1, 0, 6.5, 170), (-5.7, -1.4, 5.7, -1.4, 170), (0, -1.4, 1.3)), **sq)
    shape("ring", ball(0, 1.4, 5) + "M0 -6.6 L2.4 -4.2 L0 -1.8 L-2.4 -4.2 Z", holes=ball(0, 1.4, 3.3), **sq)
    shape("necklace", ball(0, -1.6, 5) + "M0 1.4 L2.6 4 L0 6.6 L-2.6 4 Z", holes=ball(0, -1.9, 4.1), marks=((0, 4, 0.8),), **sq)


def pole(name, body, wrap, band, bow=3.2, bands=(0.18, 0.36, 0.56), twigs=(), reel=None):
    """A fishing pole after its icon: bowed, thick at the end in the hand with cloth wound round it. The tip is at the left
    end, the butt at the right, both on the middle line, 43 units apart (what the angler's rod measures)."""
    n, w, h = 8, 128, 32
    k = w * n / 46
    at = lambda x, y: (w * n / 2 + x * k, h * n / 2 + y * k)
    curve = lambda u: (-21.5 + 43 * u, -4 * bow * u ** 0.8 * (1 - u))        # u: 0 the tip, 1 the butt
    half = lambda u: 0.36 + 0.84 * u ** 0.9
    im = Image.new("RGBA", (w * n, h * n), tuple(body) + (0,))
    dr = ImageDraw.Draw(im)
    lit = lambda c, f: tuple(min(255, round(v * f)) for v in c) + (255,)

    def stretch(a, b, c, fat=1.0):                          # a length of it, lit from above
        us = [a + (b - a) * i / 24 for i in range(25)]
        for j in range(8):
            lo, hi = -1 + j / 4, -1 + (j + 1.2) / 4
            edge = [at(curve(u)[0], curve(u)[1] + half(u) * fat * lo) for u in us]
            edge += [at(curve(u)[0], curve(u)[1] + half(u) * fat * min(1, hi)) for u in reversed(us)]
            dr.polygon(edge, fill=lit(c, 1.18 - 0.075 * j))
    for u, dx, dy in twigs:
        x, y = curve(u)
        dr.polygon([at(x - 0.8, y), at(x + dx, y + dy), at(x + 0.8, y)], fill=lit(body, 0.95))
    stretch(0, 1, body)
    for u in bands:
        stretch(u - 0.014, u + 0.014, band, 1.35)
    if reel:
        x, y = curve(0.66)
        for r, c in ((1.9, lit(reel, 0.75)), (1.4, lit(reel, 1.1)), (0.6, lit(reel, 0.5))):
            (cx, cy), r = at(x, y + 2.3), r * k
            dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)
    stretch(0.74, 0.97, wrap, 1.35)
    for u in (0.79, 0.84, 0.89, 0.94):                      # the turns of the cloth
        x, y = curve(u)
        dr.line([at(x - 0.5, y - half(u) * 1.35), at(x + 0.5, y + half(u) * 1.35)], fill=lit(wrap, 0.6), width=round(0.35 * k))
    save(im.resize((w, h), Image.LANCZOS), name)


def ring(name, r, width, size=64, squash=1.0, blur=0):
    n = size * 4
    im = Image.new("L", (n, n))
    c = n / 2
    ImageDraw.Draw(im).ellipse((c - r * 4, c - r * 4 * squash, c + r * 4, c + r * 4 * squash), outline=255, width=round(width * 4))
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur * 4))
    a = im.resize((size, size), Image.LANCZOS)
    w = Image.new("L", a.size, 255)
    save(Image.merge("RGBA", (w, w, w, a)), name)


def disc(name, r, size=64):
    n = size * 4
    im = Image.new("L", (n, n))
    c = n / 2
    ImageDraw.Draw(im).ellipse((c - r * 4, c - r * 4, c + r * 4, c + r * 4), fill=255)
    a = im.resize((size, size), Image.LANCZOS)
    w = Image.new("L", a.size, 255)
    save(Image.merge("RGBA", (w, w, w, a)), name)


def bobber():
    n = 512
    im = Image.new("RGBA", (n, n))
    d = ImageDraw.Draw(im)
    c, r = n / 2, 168
    d.rounded_rectangle((c - 20, 4, c + 20, 120), 18, fill=(150, 40, 28, 255))
    d.ellipse((c - r, c - r + 30, c + r, c + r + 30), fill=(246, 241, 228, 255))
    d.pieslice((c - r, c - r + 30, c + r, c + r + 30), 180, 360, fill=(207, 63, 44, 255))
    d.rectangle((c - r + 1, c + 24, c + r - 1, c + 36), fill=(120, 36, 26, 255))
    shine = Image.new("RGBA", (n, n))
    ImageDraw.Draw(shine).ellipse((c - 105, c - 90, c - 35, c - 20), fill=(255, 255, 255, 120))
    im = Image.alpha_composite(im, shine.filter(ImageFilter.GaussianBlur(14)))
    save(im.resize((32, 32), Image.LANCZOS), "bobber")


def clam():
    """An open clam as the game's icons have it: a ridged shell raised off its other half, the hinge at the right."""
    n = 1024
    im = Image.new("RGBA", (n, n))
    hinge = (900, 640)

    def oval(length, width, tilt, wavy=0.0):
        """An egg shape with its narrow end at the hinge, leaning up by tilt."""
        pts = []
        for k in range(181):
            a = k / 180 * 2 * math.pi
            r = 1 + wavy * math.sin(a * 11)
            x = -length * (1 - math.cos(a)) / 2 * r
            y = width / 2 * math.sin(a) * (0.55 + 0.45 * (1 - math.cos(a)) / 2) * r
            c, q = math.cos(tilt), math.sin(tilt)
            pts.append((hinge[0] + x * c - y * q, hinge[1] + x * q + y * c))
        return pts
    d = ImageDraw.Draw(im)
    # the lower half, from its edge to the dark inside
    d.polygon(oval(850, 400, -0.10, 0.018), fill=(226, 212, 204, 255))
    d.polygon(oval(800, 330, -0.06, 0.014), fill=(150, 126, 122, 255))
    d.polygon(oval(740, 260, -0.02), fill=(48, 34, 38, 255))
    # the upper half: ridge after ridge, down to the hinge
    ridges = 6
    for k in range(ridges):
        f = 1 - k / ridges * 0.86
        lean = 0.50 + 0.05 * k
        d.polygon(oval(860 * f, 540 * f, lean, 0.012), fill=(112, 84, 88, 255))
        d.polygon(oval(822 * f, 500 * f, lean, 0.012), fill=(236 - 4 * k, 206 - 7 * k, 200 - 6 * k, 255))
        d.polygon(oval(770 * f, 440 * f, lean - 0.04, 0.012), fill=(206 - 4 * k, 168 - 6 * k, 166 - 5 * k, 255))
    save(im.resize((64, 64), Image.LANCZOS), "clam")


# the dark of the pearl, its body, the light on it and its rim
PEARLS = {
    "pearl_black": ("#1a1440", "#3b2a6e", "#f1d3ee", "#a78fd0"),
    "pearl_iridescent": ("#b08f96", "#e6d3d0", "#ffffff", "#f3dbe6"),
    "pearl_white": ("#6d8a98", "#c4d3d8", "#ffffff", "#e4eef0"),
    "pearl_gold": ("#b98714", "#f0c636", "#fff9c8", "#ffe98a"),
    "pearl_blue": ("#1c6d8e", "#58bdd6", "#eaffff", "#9be2ee"),
}


def pearl(name, dark, body, light, rim):
    n = 128
    dark, body, light, rim = (rgb(c) for c in (dark, body, light, rim))
    im = Image.new("RGBA", (n, n))
    mix = lambda a, b, t: tuple(round(p + (q - p) * max(0, min(1, t))) for p, q in zip(a, b))
    for y in range(n):
        for x in range(n):
            u, v = (x + 0.5) / n * 2 - 1, (y + 0.5) / n * 2 - 1
            r = math.hypot(u, v) / 0.94
            if r > 1:
                continue
            far = math.hypot(u + 0.22, v + 0.26)               # from where the light falls
            c = mix(body, dark, (far - 0.45) / 0.75)
            c = mix(light, c, far / 0.55)
            c = mix(c, rim, (r - 0.84) / 0.16 * 0.8)
            im.putpixel((x, y), c + (255,))
    save(im.resize((32, 32), Image.LANCZOS), name)


def waves():
    """The water's edge, 256 wide and repeating: the water below it, and the light along it."""
    w, h, k = 256, 16, 8
    body, line = Image.new("L", (w * k, h * k)), Image.new("L", (w * k, h * k))
    pts = []
    for x in range(-k, w * k + k + 1, 4):
        a = x / (w * k) * 2 * math.pi
        pts.append((x, (5.5 + math.sin(a * 2) * 1.9 + math.sin(a * 5 + 1) * 0.9) * k))
    ImageDraw.Draw(body).polygon(pts + [(w * k + k, h * k + 9), (-k, h * k + 9)], fill=255)
    ImageDraw.Draw(line).line(pts, fill=255, width=round(1.5 * k), joint="curve")
    one = Image.new("L", (w, h), 255)
    save(Image.merge("RGBA", (one, one, one, body.resize((w, h), Image.LANCZOS))), "wave")
    save(Image.merge("RGBA", (one, one, one, line.resize((w, h), Image.LANCZOS))), "wave_light")


def mask_box(w=320, h=226, r=10):
    n = 2048
    im = Image.new("L", (n, n))
    d = ImageDraw.Draw(im)
    rx, ry = r * n / w, r * n / h
    d.rectangle((rx, 0, n - rx, n), fill=255)
    d.rectangle((0, ry, n, n - ry), fill=255)
    for x in (0, n - 2 * rx):
        for y in (0, n - 2 * ry):
            d.ellipse((x, y, x + 2 * rx, y + 2 * ry), fill=255)
    a = im.resize((256, 256), Image.LANCZOS)
    w_ = Image.new("L", a.size, 255)
    save(Image.merge("RGBA", (w_, w_, w_, a)), "mask_box")


def edges():
    """The angler's limbs and the jetty: white, the limb's two long edges soft so a slanted line isn't jagged."""
    a = Image.new("L", (32, 8), 255)
    for x in range(32):
        a.putpixel((x, 0), 0)
        a.putpixel((x, 7), 0)
    w = Image.new("L", a.size, 255)
    save(Image.merge("RGBA", (w, w, w, a)), "limb")
    save(Image.new("RGBA", (8, 8), (255, 255, 255, 255)), "plank")


def white(name, a, size):
    a = a.resize(size, Image.LANCZOS)
    w = Image.new("L", a.size, 255)
    save(Image.merge("RGBA", (w, w, w, a)), name)


def campfire():
    """The Cooking window's: the night, the ground by the fire, a flame, its glow, the pan, a star and the grill's marks."""
    for name, stops in (("sky_night", ("#0d1430", "#2b2a4e", "#7a4350")), ("embers", ("#6e3424", "#3c2021", "#150f14"))):
        im = Image.new("RGBA", (8, 128))
        a, b, c = (rgb(h) for h in stops)
        for y in range(128):
            t = y / 127
            p, q, u = (a, b, t / 0.65) if t < 0.65 else (b, c, (t - 0.65) / 0.35)
            for x in range(8):
                im.putpixel((x, y), tuple(round(i + (j - i) * u) for i, j in zip(p, q)) + (255,))
        save(im, name)
    k = 8

    def drawn(d, w, h):
        im = Image.new("L", (w * k, h * k))
        for poly in path(d):
            ImageDraw.Draw(im).polygon([(x * k, y * k) for x, y in poly], fill=255)
        return im
    white("flame", drawn("M8 62 C2 40 24 34 33 1 C40 26 62 38 56 62 C44 64 20 64 8 62 Z", 64, 64), (64, 64))
    white("pan", drawn("M1 1 L6 1 C10 7 54 7 58 1 L63 1 C60 15 48 15 32 15 C16 15 4 15 1 1 Z", 64, 16), (64, 16))
    im = Image.new("L", (128, 128))
    for y in range(128):
        for x in range(128):
            im.putpixel((x, y), round(255 * max(0, 1 - math.hypot(x - 63.5, y - 63.5) / 63) ** 1.6))
    white("glow", im, (128, 128))
    im = Image.new("L", (32 * k, 32 * k))
    r = lambda i: k * (4.6 if i % 2 else 15)
    ImageDraw.Draw(im).polygon([(16 * k + math.cos(i * math.pi / 4) * r(i), 16 * k + math.sin(i * math.pi / 4) * r(i)) for i in range(8)], fill=255)
    white("star", im, (32, 32))
    im = Image.new("L", (64 * k, 32 * k))
    for x in (23, 32, 41):
        ImageDraw.Draw(im).line([((x - 2) * k, 10 * k), ((x + 2) * k, 22 * k)], fill=220, width=3 * k)
    w = Image.new("RGB", (64, 32), rgb("#4a2412"))
    w.putalpha(im.resize((64, 32), Image.LANCZOS))
    save(w, "sear")


def main():
    os.makedirs(OUT, exist_ok=True)
    gradient("sky_day", "#3f7f97", "#cfe0d2", 64)
    gradient("sky_dusk", "#1b2a42", "#c9744f", 64)
    gradient("sea_day", "#2f8a94", "#0a2734")
    gradient("sea_dusk", "#2c5a6e", "#0a2734")
    shape("fish", "M12 0 C8 -6 0 -7 -6 -2 L-12 -6 C-11 -2 -11 2 -12 6 L-6 2 C0 7 8 6 12 0 Z M1 -5 L-3 -8 L-5 -2.6 Z",
          marks=((8.2, -1.3, 0.75), (5, -3, 4.6, 2.6)))
    shape("slim", "M12 0 C8 -3.8 0 -4.2 -6 -1.2 L-12 -4.6 C-10.8 -1.5 -10.8 1.5 -12 4.6 L-6 1.2 C0 4.2 8 3.8 12 0 Z M1 -3 L-3 -5.4 L-4 -1.6 Z",
          marks=((8.6, -0.8, 0.6), (6, -2, 5.7, 1.8)))
    shape("eel", "M13 -1 C10 -4 6 -3.6 2 -0.6 C-1 1.6 -4 1.6 -7 -0.4 C-9 -1.8 -11 -2 -13 -1 C-11 -0.4 -10 0.6 -8 2 C-4 4.6 0 4.2 3 1.8 C6 -0.4 9 1.4 13 -1 Z",
          marks=((10, -1.7, 0.55),))
    shape("squid", "M13 0 L6 -4.4 L3 -3.4 C0 -2.8 -2 -2.5 -3 -2.2 L-12 -4.4 L-5 -1.3 L-13 -0.8 L-13 0.8 L-5 1.3 L-12 4.4 L-3 2.2 C-2 2.5 0 2.8 3 3.4 L6 4.4 Z",
          marks=((-1.4, -0.5, 0.65),))
    shape("lobster", "M-12 -3.4 L-9 0 L-12 3.4 L-8 2 L-2 2.8 C1 3.2 3 2.6 4 1.6 L8 4.2 C9 6 12 5.6 13 3.4 L10 3.6 L12.4 1.8 C10.6 1 9 1.8 8.4 2.8 L5 0.6 L5 -0.6 L8.4 -2.8 C9 -1.8 10.6 -1 12.4 -1.8 L10 -3.6 L13 -3.4 C12 -5.6 9 -6 8 -4.2 L4 -1.6 C3 -2.6 1 -3.2 -2 -2.8 L-8 -2 Z",
          marks=((-6, -2, -6, 2), (-3.4, -2.4, -3.4, 2.4), (-0.8, -2.6, -0.8, 2.6)))
    # the angler's hat and boot: worn when you wear fishing ones
    shape("hat", "M-13 3.4 C-10 5.4 10 5.4 13 3.4 C13 2 9 1.6 6.4 1.2 C6 -3.6 4 -5.6 0.4 -5.2 C-4 -5.6 -6 -3.6 -6.4 1.2 C-9 1.6 -13 2 -13 3.4 Z",
          marks=((-6.2, 0.2, 6.2, 0.2), (-6.2, 0.7, 6.2, 0.7)))
    shape("boot", "M-5 -6.4 L1 -6.4 L1.2 1 C3 1.6 6.4 2 6.6 4.4 L6.6 6.2 L-5 6.2 Z", size=(32, 32),
          marks=((-5, -4.6, 1, -4.6), (-5, 4.8, 6.6, 4.8)))
    # the better poles. The game has one icon for the three best, a white tusk bound in red, and a branch bound in blue for
    # the others, so the three are that tusk, each in what it is made of
    pole("pole_iron", (134, 144, 158), (150, 42, 40), (70, 76, 88))
    pole("pole_pagle", (238, 232, 208), (178, 46, 44), (226, 172, 60), reel=(226, 172, 60))
    pole("pole_arcanite", (150, 214, 238), (178, 46, 44), (240, 250, 255), bands=(0.12, 0.24, 0.38, 0.54))
    pole("pole_darkwood", (132, 78, 48), (62, 78, 168), (206, 206, 200), bow=1.9, bands=(0.2, 0.5), twigs=((0.34, -2.8, -3.2), (0.62, 0.8, -3.6)))
    # Cookie's Stirring Rod, after the game's model: a crooked stick, its handle curled up in a knob; the tip to the left
    mid = ((-27.5, 1, .4), (-25.5, -2.6, 1.1), (-21, -3.4, 1.5), (-17, -0.2, 1.6), (-11, 0.6, 1.7), (-5.5, -0.2, 1.8), (5, 3, 2.2), (20, 3.4, 2.6))
    edge = [(x, y - r) for x, y, r in mid] + [(x, y + r) for x, y, r in reversed(mid)]
    shape("rod", "M" + " L".join("%g %g" % p for p in edge) + " Z M14.6 0 C14.6 -8.4 27.6 -8.4 27.6 0 C27.6 8 14.6 8 14.6 0 Z", size=(128, 32),
          marks=[(21.1 + (0.6 + 0.42 * a) * math.cos(a), (0.6 + 0.42 * a) * math.sin(a), 0.55) for a in (i * 0.16 for i in range(58))])
    # meat on the bone, for what a skewer holds that never swam
    shape("meat", "M-10 0 C-10 -5.4 -4 -6.6 0 -5 C3 -3.8 4.4 -1.4 7 -1.2 L9 -1.3 C9.2 -3.6 12.4 -3.4 12 -1 C13 0 12.6 2.6 10.8 2.4 C9.8 2.6 9.2 2 9 1.3 L7 1.2 C4.4 1.4 3 3.8 0 5 C-4 6.6 -10 5.4 -10 0 Z",
          marks=((-5, -2.4, -1, -2.9), (-6, 0.4, -1, 0.2)))
    clam()
    for name, colours in PEARLS.items():
        pearl(name, *colours)
    shape("crate", "M-8 -6 L8 -6 L8 6 L-8 6 Z", marks=((-8, -2, 8, -2), (-8, 2, 8, 2), (-5, -6, -5, 6), (5, -6, 5, 6)))
    things()
    for name, look in FISH.items():
        fish(name, **look)
        if name in FAT:
            fish(name + "_fat", fat=True, **look)
    shape("drop", "M0 -7 C4 -1 5 1 5 3 C5 5.8 2.8 7 0 7 C-2.8 7 -5 5.8 -5 3 C-5 1 -4 -1 0 -7 Z")
    bobber()
    disc("disc", 30)
    ring("ripple", 30, 2, squash=0.24)
    ring("bubble", 13, 2.2, size=32)
    waves()
    edges()
    campfire()
    mask_box()
    if len(sys.argv) > 1:
        from fontTools.ttLib import TTFont
        for weight in ("Medium", "SemiBold"):
            f = TTFont(os.path.join(sys.argv[1], "BarlowSemiCondensed-%s.woff2" % weight))
            f.flavor = None
            f.save(os.path.join(ROOT, "Fonts", "BarlowSemiCondensed-%s.ttf" % weight))


main()
