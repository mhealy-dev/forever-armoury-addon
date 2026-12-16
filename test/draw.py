"""Makes a picture of what the addon draws in the test game (test/fishing_harness.lua): its frames, textures, lines and
text, where and how the addon put them. Not the game's own drawing, but close enough to look at a window without it.

    from draw import draw
    draw(lua, "out.png", root, box=(x, y, w, h), scale=3)      the screen is 1000 by 700, y from the bottom"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SW, SH = 1000, 700
LAYERS = {"BACKGROUND": 0, "BORDER": 1, "ARTWORK": 2, "OVERLAY": 3, "HIGHLIGHT": 4}
HX = {"LEFT": 0, "RIGHT": 1}
VY = {"BOTTOM": 0, "TOP": 1}
_images = {}


def _part(point):
    h = 0 if "LEFT" in point else 1 if "RIGHT" in point else 0.5
    v = 0 if "BOTTOM" in point else 1 if "TOP" in point else 0.5
    return h, v


def _list(t):
    return [t[i] for i in range(1, (t["n"] or 0) + 1)]


class Drawing:
    def __init__(self, lua, root):
        self.lua, self.root, self.rects = lua, root, {}
        self.g = lua.globals()
        self.raw = lua.eval("rawget")       # a frame answers any name it doesn't have with a function that does nothing
        self.kids = list(self.g.kids.values())
        self.id = {self.key(k): i for i, k in enumerate(self.kids)}

    def key(self, o):
        return self.lua.eval("tostring")(o)

    def font(self, o, scale):
        size = (self.raw(o, "size") or 12) * scale
        file = self.raw(o, "font")
        path = os.path.join(self.root, *file.split("\\")[3:]) if file and "AddOns" in file else "C:/Windows/Fonts/arial.ttf"
        return ImageFont.truetype(path, max(1, round(size)))

    def text_size(self, o):
        f = self.font(o, 4)
        t = str(self.raw(o, "text") or "")
        return f.getlength(t) / 4, (self.raw(o, "size") or 12) * 1.15

    def rect(self, o):
        """left, bottom, width, height"""
        if o is None or self.key(o) == self.key(self.g.UIParent):
            return 0, 0, SW, SH
        k = self.key(o)
        if k in self.rects:
            return self.rects[k]
        w, h = self.raw(o, "w"), self.raw(o, "h")
        if self.raw(o, "kind") == "text":
            tw, th = self.text_size(o)
            w, h = w or tw, h or th
        xs, ys = {}, {}
        for p in self.raw(o, "points").values():
            if p["all"]:
                r = self.rect(p["all"])
                xs, ys = {0: r[0], 1: r[0] + r[2]}, {0: r[1], 1: r[1] + r[3]}
                break
            a = _list(p)
            point, rest = a[0], a[1:]
            rel, relpoint = self.raw(o, "parent"), point
            if rest and not isinstance(rest[0], (int, float)):
                rel = rest[0] if rest[0] is not None else None
                rest = rest[1:]
                if rest and isinstance(rest[0], str):
                    relpoint = rest[0]
                    rest = rest[1:]
            x, y = (list(rest) + [0, 0])[:2]
            r = self.rect(rel)
            h1, v1 = _part(relpoint)
            h0, v0 = _part(point)
            xs[h0] = r[0] + r[2] * h1 + x
            ys[v0] = r[1] + r[3] * v1 + y

        def axis(d, size):
            if 0 in d and 1 in d:
                return d[0], d[1] - d[0]
            size = size or 0
            at = next(iter(d.items())) if d else (0.5, 0)
            return at[1] - at[0] * size, size
        if not xs:
            return None
        l, w = axis(xs, w)
        b, h = axis(ys, h)
        self.rects[k] = (l, b, w, h)
        return self.rects[k]

    def visible(self, o):
        a = 1
        while o is not None and self.key(o) != self.key(self.g.UIParent):
            if not self.raw(o, "shown"):
                return 0
            a *= self.raw(o, "alpha") if self.raw(o, "alpha") is not None else 1
            o = self.raw(o, "parent")
        return a

    def depth(self, o):
        n = 0
        while o is not None:
            n += 1
            o = self.raw(o, "parent")
        return n

    def image(self, path):
        if path not in _images:
            f = os.path.join(self.root, *str(path).split("\\")[3:]) + ("" if str(path).endswith(".tga") else ".tga")
            im = Image.open(f).convert("RGBA") if "AddOns" in str(path) and os.path.exists(f) else None
            _images[path] = np.asarray(im).astype(np.float32) / 255 if im else None
        return _images[path]

    def sample(self, tex, u, v, shrink):
        """bilinear; a texture drawn much smaller than it is gets brought down first, as mipmaps would"""
        n = 0
        while shrink > 1.6 and min(tex.shape[:2]) > 2:
            tex = tex[: tex.shape[0] // 2 * 2, : tex.shape[1] // 2 * 2]
            tex = (tex[::2, ::2] + tex[1::2, ::2] + tex[::2, 1::2] + tex[1::2, 1::2]) / 4
            shrink /= 2
            n += 1
        h, w = tex.shape[:2]
        x, y = u * w - 0.5, v * h - 0.5
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = (x - x0)[..., None], (y - y0)[..., None]
        at = lambda yy, xx: tex[np.clip(yy, 0, h - 1), xx % w if u.max() > 1.01 or u.min() < -0.01 else np.clip(xx, 0, w - 1)]
        return (at(y0, x0) * (1 - fx) + at(y0, x0 + 1) * fx) * (1 - fy) + (at(y0 + 1, x0) * (1 - fx) + at(y0 + 1, x0 + 1) * fx) * fy

    def paint(self, out, box, scale):
        bx, by, bw, bh = box
        hh, ww = out.shape[:2]
        gx, gy = np.meshgrid((np.arange(ww) + 0.5) / scale + bx, by + bh - (np.arange(hh) + 0.5) / scale)
        order = []
        top = self.g.ForeverArmouryFishingMenu
        for i, o in enumerate(self.kids):
            if self.raw(o, "kind") in ("texture", "line", "text") and self.raw(o, "parent") is not None:
                a = self.visible(o)
                if a <= 0.004:
                    continue
                up, menu = self.raw(o, "parent"), False
                while up is not None:
                    if top is not None and self.key(up) == self.key(top):
                        menu = True
                    up = self.raw(up, "parent")
                order.append(((menu, self.depth(o), self.id[self.key(self.raw(o, "parent"))] if self.depth(o) > 2 else 0, LAYERS[self.raw(o, "layer")], self.raw(o, "sub") or 0, i), o, a))
        order.sort(key=lambda t: t[0])
        for _, o, alpha in order:
            c = list(self.raw(o, "colour").values()) if self.raw(o, "colour") else [1, 1, 1, 1]
            alpha = alpha * (c[3] if len(c) > 3 else 1)
            if self.raw(o, "kind") == "text":
                self.words(out, o, c, alpha, box, scale)
                continue
            if self.raw(o, "kind") == "line":
                if not (self.raw(o, "from") and self.raw(o, "to")):
                    continue
                r = self.rect(self.raw(o, "parent"))
                x0, y0 = r[0] + self.raw(o, "from")[1], r[1] + r[3] + self.raw(o, "from")[2]
                x1, y1 = r[0] + self.raw(o, "to")[1], r[1] + r[3] + self.raw(o, "to")[2]
                dx, dy = x1 - x0, y1 - y0
                n = dx * dx + dy * dy or 1
                t = np.clip(((gx - x0) * dx + (gy - y0) * dy) / n, 0, 1)
                d = np.hypot(gx - x0 - t * dx, gy - y0 - t * dy)
                soft = not self.raw(o, "solid")         # a texture with soft long edges, tinted
                s = c[:3] + [1] if soft else list(self.raw(o, "solid").values())
                self.blend(out, np.array(s[:3]), np.clip((self.raw(o, "thick") * (0.4 if soft else 0.5) - d) * scale + 0.5, 0, 1) * s[3] * alpha)
                continue
            r = self.rect(o)
            if r is None or r[2] <= 0 or r[3] <= 0:
                continue
            cx, cy = r[0] + r[2] / 2, r[1] + r[3] / 2
            a = self.raw(o, "rotation") or 0
            rx, ry = gx - cx, gy - cy
            lx, ly = rx * math.cos(a) + ry * math.sin(a), -rx * math.sin(a) + ry * math.cos(a)
            u, v = lx / r[2] + 0.5, 0.5 - ly / r[3]
            inside = np.clip((0.5 - np.abs(u - 0.5)) * r[2] * scale + 0.5, 0, 1) * np.clip((0.5 - np.abs(v - 0.5)) * r[3] * scale + 0.5, 0, 1)
            if not inside.any():
                continue
            if self.raw(o, "solid"):
                s = list(self.raw(o, "solid").values())
                rgb, al = np.array(s[:3]), inside * s[3] * alpha
            else:
                tex = self.image(self.raw(o, "texture")) if self.raw(o, "texture") else None
                if tex is None:
                    if not self.raw(o, "texture"):
                        continue
                    rgb, al = np.array([0.45, 0.35, 0.5]), inside * alpha        # one of the game's own pictures
                else:
                    k = list(self.raw(o, "coord").values()) if self.raw(o, "coord") else [0, 1, 0, 1]
                    col = self.sample(tex, k[0] + np.clip(u, 0, 1) * (k[1] - k[0]), k[2] + np.clip(v, 0, 1) * (k[3] - k[2]),
                                      min(tex.shape[1] * abs(k[1] - k[0]) / (r[2] * scale), tex.shape[0] / (r[3] * scale)))
                    rgb, al = col[..., :3] * np.array(c[:3]), col[..., 3] * inside * alpha
            for m in self.raw(o, "masks").values():
                mr, mt = self.rect(m), self.image(self.raw(m, "texture"))
                mu, mv = (gx - mr[0]) / mr[2], 1 - (gy - mr[1]) / mr[3]
                al = al * self.sample(mt, np.clip(mu, 0, 1), np.clip(mv, 0, 1), 1)[..., 3] * ((mu >= 0) & (mu <= 1) & (mv >= 0) & (mv <= 1))
            up = self.raw(o, "parent")
            while up is not None:
                if self.raw(up, "clips"):
                    q = self.rect(up)
                    al = al * ((gx >= q[0]) & (gx <= q[0] + q[2]) & (gy >= q[1]) & (gy <= q[1] + q[3]))
                up = self.raw(up, "parent")
            self.blend(out, rgb, al)

    def words(self, out, o, c, alpha, box, scale):
        t = str(self.raw(o, "text") or "")
        r = self.rect(o)
        if not t or r is None:
            return
        f = self.font(o, scale)
        im = Image.new("L", (out.shape[1], out.shape[0]))
        d = ImageDraw.Draw(im)
        w = f.getlength(t) / scale
        j = self.raw(o, "justify") or "CENTER"
        x = r[0] if j == "LEFT" else r[0] + r[2] - w if j == "RIGHT" else r[0] + (r[2] - w) / 2
        y = box[1] + box[3] - (r[1] + r[3] / 2)
        d.text(((x - box[0]) * scale, y * scale), t, font=f, fill=255, anchor="lm")
        m = np.asarray(im).astype(np.float32) / 255
        n = max(1, round(scale))
        self.blend(out, np.array([0.04, 0.12, 0.16]), np.roll(np.roll(m, n, 0), n, 1) * alpha * 0.75)
        self.blend(out, np.array(c[:3]), m * alpha)

    @staticmethod
    def blend(out, rgb, al):
        out[...] = out * (1 - al[..., None]) + rgb * al[..., None]


def draw(lua, name, root, box=(0, 0, SW, SH), scale=2, ground=(0.27, 0.38, 0.42)):
    out = np.zeros((round(box[3] * scale), round(box[2] * scale), 3), np.float32) + np.array(ground, np.float32)
    Drawing(lua, root).paint(out, box, scale)
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(name)
