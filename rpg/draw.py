#!/usr/bin/env python3
"""Draws the figures of the second tale, pixel by pixel, and checks that an NES can show them.
python3 rpg/draw.py      writes rpg/art/*.png and *.txt

A person is 48 x 64, a beast as big as it must be: a background layer with one palette for every 16 x 16, and sprites on top for
the other colours, at most 8 of them on a line.
"""
import math
import struct
import sys
import zlib
from pathlib import Path

ART = Path(__file__).resolve().parent / "art"
# letter: NES colour, what it looks like
NES = {"s": (0x36, "ffcec6"), "t": (0x27, "ea9e22"), "k": (0x07, "471100"),
       "G": (0x2A, "5fda3b"), "g": (0x1A, "118d00"), "n": (0x0A, "004000"),
       "W": (0x30, "fefeff"), "w": (0x10, "adadad"), "d": (0x00, "626262"),
       "R": (0x26, "ff8a7b"), "r": (0x16, "b13425"), "m": (0x06, "611600")}
PALETTES = ("stk", "Ggn", "Wwd", "Rrm")
RGB = {k: tuple(bytes.fromhex(v[1])) for k, v in NES.items()}


class Figure:
    def __init__(self, name, w=48, h=64):
        self.name, self.w, self.h, self.px = name, w, h, [[" "] * w for _ in range(h)]

    def dot(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c

    def dots(self, c, *points):
        for x, y in points:
            self.dot(x, y, c)

    def stamp(self, x, y, *rows):
        """Small things drawn by hand, such as eyes; "." leaves what is there."""
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    self.dot(x + i, y + j, c)

    def fill(self, inside, c, edge=None):
        """edge: a dark line, but only where the shape lies on something drawn before."""
        shape = {(x, y) for y in range(self.h) for x in range(self.w) if inside(x + .5, y + .5)}
        if edge:
            for x, y in shape:
                for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if q not in shape and 0 <= q[0] < self.w and 0 <= q[1] < self.h and self.px[q[1]][q[0]] != " ":
                        self.dot(*q, edge)
        for x, y in shape:
            self.dot(x, y, c)
        return shape

    def poly(self, c, *p, edge=None):
        def inside(x, y):
            odd = False
            for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
                if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
                    odd = not odd
            return odd
        return self.fill(inside, c, edge)

    def oval(self, c, x, y, rx, ry, edge=None):
        return self.fill(lambda a, b: ((a - x) / rx) ** 2 + ((b - y) / ry) ** 2 <= 1, c, edge)

    def limb(self, c, *p, edge=None):
        """A bent, tapered tube through (x, y, width) points."""
        def inside(x, y):
            for (x0, y0, w0), (x1, y1, w1) in zip(p, p[1:]):
                dx, dy = x1 - x0, y1 - y0
                t = max(0, min(1, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
                if math.hypot(x - x0 - t * dx, y - y0 - t * dy) <= (w0 + t * (w1 - w0)) / 2:
                    return True
            return False
        return self.fill(inside, c, edge)

    def line(self, c, x0, y0, x1, y1):
        n = max(abs(x1 - x0), abs(y1 - y0))
        for i in range(n + 1):
            self.dot(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), c)

    def shade(self, shape, c, dx, dy):
        """The side of a shape that looks away from the light."""
        for x, y in shape:
            if (x + dx, y + dy) not in shape:
                self.dot(x, y, c)

    def check(self):
        """Background: the palette most used in each 16 x 16. Everything else is a sprite, 8 x 16."""
        worst = total = 0
        for top in range(0, self.h, 16):
            sprites = set()
            for left in range(0, self.w, 16):
                used = [sum(self.px[y][x] in p for y in range(top, top + 16) for x in range(left, left + 16)) for p in PALETTES]
                base = used.index(max(used))
                sprites |= {(x // 8, i) for y in range(top, top + 16) for x in range(left, left + 16)
                            for i, p in enumerate(PALETTES) if i != base and self.px[y][x] in p}
            worst, total = max(worst, len(sprites)), total + len(sprites)
        ok = worst <= 8 and total <= 64
        print(f"{self.name:<8} {'fits' if ok else 'DOES NOT FIT'}: {total} sprites, at most {worst} side by side, "
              f"{sum(any(c in p for r in self.px for c in r) for p in PALETTES)} palettes")
        return ok

    def save(self):
        ART.mkdir(exist_ok=True)
        (ART / f"{self.name}.txt").write_text("\n".join("".join(r).replace(" ", ".") for r in self.px) + "\n")


def png(path, figures, scale=8, ground=(14, 12, 18), gap=6):
    """Side by side, all on one floor."""
    high = max(f.h for f in figures)
    rows = []
    for y in range(-gap, high + gap):
        row = [ground] * gap
        for f in figures:
            line = f.px[y - high + f.h] if 0 <= y - high + f.h < f.h else " " * f.w
            row += [RGB.get(c, ground) for c in line] + [ground] * gap
        rows += [b"\0" + b"".join(bytes(c) * scale for c in row)] * scale
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]) // 3, len(rows), 8, 2, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def elf():
    """Silver braid, green cloak, a long bow at full draw."""
    f = Figure("elf")
    # cloak and braid blow back to the left
    c = f.poly("n", (17, 18), (12, 26), (5, 41), (3, 47), (9, 46), (12, 50), (16, 44), (22, 40), (22, 20))
    for x0, y0, x1, y1 in ((15, 24, 7, 44), (18, 27, 13, 46)):
        f.line("g", x0, y0, x1, y1)
    # far leg, near leg
    f.limb("n", (20, 36, 7), (15, 46, 5), (12, 53, 4))
    b = f.limb("t", (14.5, 48, 6), (11.5, 57, 4), (10.5, 60, 4))
    f.shade(b, "k", -1, 0)
    f.poly("t", (8.5, 59), (13, 59), (16, 62), (16, 63), (8.5, 63)); f.line("k", 9, 62, 15, 62)
    l = f.limb("g", (23, 36, 7.5), (28, 46, 5.5), (30, 53, 4.5), edge="n")
    f.shade(l, "n", -1, 0)
    b = f.limb("t", (28.6, 47.5, 6.6), (31, 57, 4.4), (31, 60, 4.4), edge="k")
    f.shade(b, "k", -1, 0)
    f.poly("t", (28.8, 59), (33.4, 59), (37.5, 62), (37.5, 63), (28.8, 63)); f.line("k", 29, 62, 36, 62)
    f.line("k", 27, 48, 31, 47)
    # tunic
    s = f.poly("g", (16, 18), (26, 17.5), (26.5, 22), (24.5, 28), (29.5, 40), (24, 41.5), (21, 39.5), (17, 42), (14.5, 40), (18, 28), (16, 23), edge="n")
    f.shade(s, "n", -1, 0)
    f.line("G", 24, 19, 24, 24); f.line("G", 23, 30, 26, 38); f.line("n", 21, 31, 21, 38)
    f.poly("t", (17.5, 27), (25, 27), (25.5, 30), (17, 30)); f.line("k", 17, 29, 25, 29); f.dots("s", (22, 27), (22, 28))
    # quiver strap
    f.line("t", 17, 19, 24, 26)
    # neck and head
    f.poly("s", (21, 12), (24, 12), (24.5, 18), (22, 20), (19.5, 18)); f.dots("t", (21, 14), (22, 14), (23, 14), (21, 15), (22, 15), (21, 16))
    f.poly("s", (20, 4), (26.6, 4), (27.4, 7), (28.4, 9.6), (27.2, 10.6), (27, 12.6), (25, 13.8), (22, 12.6), (20, 10))
    # braid, then the hair: a full crown, a fringe to the brow, a lock before the ear
    b = f.limb("W", (18, 11, 5), (13, 17, 4.6), (8.5, 23, 4), (6, 30, 3), (3.5, 35, 1.6), edge="d")
    f.shade(b, "w", 0, 1)
    for x, y in ((15, 14), (12, 18), (9, 22), (7, 26), (6, 30)):
        f.dots("d", (x, y), (x + 1, y + 1), (x - 1, y))
    h = f.poly("W", (28, 6.4), (27.4, 3.4), (24.6, 1), (20.6, .6), (17, 3), (15.4, 7), (16, 12), (19, 14), (21, 12), (22, 8), (25, 5.6))
    f.shade(h, "w", -1, 0); f.line("w", 20, 2, 18, 5); f.line("w", 24, 3, 21, 6); f.line("w", 18, 9, 18, 12)
    f.line("W", 22, 8, 22, 11); f.dots("w", (22, 12))
    # ear, long and pointed; eye, mouth, jaw
    f.poly("s", (21, 7.6), (21, 11), (18.6, 10.8), (12, 4.6)); f.line("t", 15, 7, 19, 10); f.dots("t", (20, 10))
    f.stamp(24, 7, "kkk", ".Wg", ".Wg"); f.dots("t", (26, 12), (23, 12), (24, 13))
    # the bow arm, the bow, the arrow, the drawing arm
    for t in range(-60, 61):
        a = math.radians(t)
        x, y = 30.5 + 9.5 * math.cos(a) * 1.0, 20 + 19 * math.sin(a) / math.sin(math.radians(60))
        f.dot(round(x), round(y), "t"); f.dot(round(x) - 1, round(y), "k")
    f.dots("t", (34, 0), (35, 0)); f.dots("t", (34, 39), (35, 39))
    f.line("s", 34, 1, 26, 17); f.line("s", 26, 17, 34, 38)
    a = f.limb("s", (25.5, 20, 4), (32, 20.6, 3.4), (39, 20, 3), edge="n"); f.shade(a, "t", 0, 1)
    f.poly("g", (23, 18), (26, 18), (26, 23), (23, 23))
    f.limb("t", (34, 20.6, 4), (37, 20.3, 4)); f.line("k", 33, 22, 37, 22)
    f.line("k", 27, 18, 38, 18); f.line("t", 24, 17, 42, 17); f.poly("s", (42, 14.6), (47.6, 17.5), (42, 20.4), (43.4, 17.5)); f.dots("s", (24, 17), (25, 17))
    a = f.limb("g", (18, 20.5, 5), (12.5, 20, 4)); f.shade(a, "n", 0, 1)
    a = f.limb("s", (12.5, 19.6, 3.6), (19, 18, 3), (24, 18, 3.2), edge="n"); f.shade(a, "t", 0, 1)
    return f


def thief():
    """Dark bob, red scarf in the wind, two knives, low and ready to jump."""
    f = Figure("thief")
    # scarf ends
    f.limb("r", (19, 23, 4), (11, 20, 4), (4, 23, 3), (0, 20, 1.4)); f.limb("m", (18, 25, 3), (10, 26, 3.4), (4, 30, 2), (2, 29, 1))
    f.line("R", 17, 21, 10, 18)
    # far arm, raised behind with a knife
    a = f.limb("t", (20, 27, 5), (13, 32, 4), (9, 38, 3)); f.shade(a, "k", 0, 1)
    f.limb("s", (9, 38.5, 3.4), (7.8, 40.4, 3.4))
    f.poly("w", (7, 41), (9, 42), (3, 51), (1.6, 51.6)); f.line("W", 8, 42, 3, 50); f.line("k", 6, 40, 10, 43)
    # far leg stretched back
    l = f.limb("d", (20, 41, 8), (13, 47, 6), (8, 55, 4.4)); f.line("w", 17, 41, 12, 45)
    b = f.limb("t", (10.6, 50, 6), (7, 57, 4.4), (5.6, 60, 4)); f.shade(b, "k", -1, 0); f.line("k", 8, 49, 13, 52)
    f.poly("t", (3.6, 59), (8, 59), (11, 62), (11, 63), (3.6, 63)); f.line("k", 4, 62, 10, 62)
    # near leg, bent
    l = f.limb("d", (22, 41, 9), (33, 44, 7), (31, 53, 5), edge="k"); f.line("w", 23, 38, 33, 41); f.line("w", 34, 42, 35, 45)
    b = f.limb("t", (32.6, 49, 7), (31.4, 57, 4.8), (31.4, 60, 4.6), edge="k"); f.shade(b, "k", -1, 0); f.line("k", 29, 49, 35, 49); f.line("k", 30, 54, 33, 54)
    f.poly("t", (29, 59), (34, 59), (38.6, 62), (38.6, 63), (29, 63)); f.line("k", 29, 62, 37, 62)
    # body, leaning forward: shirt, leather vest, belt
    f.poly("r", (18, 26), (28, 25), (29, 30), (26, 38), (18, 39), edge="m")
    v = f.poly("t", (17.5, 26), (23, 25), (24.5, 32), (24, 38), (17, 40.5), (16.4, 33), edge="k"); f.shade(v, "k", -1, 0); f.line("k", 21, 27, 23, 33)
    f.line("R", 26, 28, 26, 33)
    f.poly("k", (16, 38), (27, 36), (28, 39.4), (16.6, 42)); f.line("t", 17, 40, 26, 38); f.dots("W", (24, 37), (24, 38), (25, 37))
    f.poly("t", (16, 41), (20, 40.4), (20.6, 45), (16.6, 45.6), edge="k"); f.line("k", 16, 42, 20, 42)
    # head
    f.poly("s", (23, 20), (27, 20), (27, 25), (23, 26)); f.oval("s", 27.2, 15.6, 4.6, 5.4)
    f.poly("s", (28, 15), (32.4, 17), (31, 20), (28, 21.4), (24.6, 19.6))
    h = f.poly("k", (32, 11.6), (30.4, 8.4), (26.4, 7), (21.6, 8.4), (18.8, 12.4), (18, 18), (16.4, 21.6), (21, 22), (24.4, 20.6), (25.4, 16), (27, 13), (31.6, 14.4))
    f.line("t", 21, 11, 24, 9); f.line("t", 20, 13, 19, 18); f.line("t", 23, 12, 22, 17); f.dots("k", (17, 22), (19, 22), (24, 21))
    f.line("s", 27, 14, 31, 14); f.stamp(28, 15, "kkk", ".Wk", ".Wk"); f.dots("t", (30, 19), (27, 20), (28, 21))
    # scarf round the neck
    s = f.poly("r", (20, 22), (24, 21.6), (29.6, 22), (31, 25), (27, 28), (21, 27.4), (18.6, 25), edge="m"); f.line("R", 23, 23, 28, 23); f.line("m", 21, 26, 28, 26)
    # near arm, forward, the knife held low
    a = f.limb("t", (22, 28.6, 6), (27, 35, 4.6), edge="k"); f.shade(a, "k", 0, 1)
    a = f.limb("s", (27, 34.6, 4), (35, 32, 3.2), edge="k"); f.shade(a, "t", 0, 1)
    f.limb("t", (32, 33, 4), (34, 32.2, 4)); f.limb("s", (36.6, 31.4, 3.8), (37.4, 31.2, 3.8))
    f.line("k", 38, 27, 40, 33); f.poly("W", (39.6, 28.6), (47.4, 24), (47, 26), (40.6, 31.4)); f.line("w", 41, 30, 46, 26)
    return f


def fighter():
    """Steel from head to foot, a red plume and cloak, a long sword held in both hands."""
    f = Figure("fighter")
    f.poly("m", (17, 16), (10, 26), (3, 46), (1, 52), (7, 50), (10, 55), (14, 50), (20, 50), (22, 20))
    f.line("r", 14, 23, 5, 48); f.line("r", 15, 27, 10, 51); f.line("r", 17, 30, 15, 47)
    # far leg, near leg
    l = f.limb("d", (20, 37, 8), (14, 47, 6.6), (11.5, 56, 5.6), (11, 60, 5)); f.line("w", 18, 38, 14, 46)
    f.poly("d", (8.5, 58), (14, 58), (18, 62), (18, 63), (8.5, 63)); f.line("w", 12, 59, 16, 61)
    l = f.limb("w", (25, 37, 9), (30.5, 46, 7), (31.5, 55, 6.4), (31.5, 60, 5.6), edge="d"); f.shade(l, "d", -1, 0)
    f.poly("w", (28.6, 58), (34.6, 58), (40, 62), (40, 63), (28.6, 63), edge="d"); f.line("d", 29, 62, 38, 62)
    k = f.oval("W", 31.4, 46.4, 3.6, 3.4, edge="d"); f.shade(k, "w", -1, 1); f.line("W", 34, 50, 34, 57)
    # breastplate and red skirt
    b = f.poly("w", (15, 17), (31, 17), (31.6, 24), (28, 33), (18, 33), (15, 24), edge="d"); f.shade(b, "d", -1, 0)
    f.line("W", 28, 19, 27, 28); f.line("W", 27, 19, 26, 26); f.line("d", 18, 28, 28, 28); f.line("d", 23, 19, 23, 27)
    k = f.poly("r", (16.6, 34), (29, 34), (32, 43), (27, 41.6), (24, 44), (20, 41.6), (14.6, 44), edge="m"); f.shade(k, "m", -1, 0)
    f.line("R", 27, 36, 29, 41); f.line("m", 23, 36, 23, 42)
    f.poly("t", (17, 32), (28.6, 32), (29, 35), (16.6, 35)); f.line("k", 17, 34, 28, 34); f.dots("s", (24, 32), (24, 33))
    # head: open helmet
    f.poly("s", (21, 6), (28.4, 6), (28.6, 9), (29.8, 11), (28.6, 12), (28.4, 15), (26, 17), (22, 16))
    f.poly("k", (21, 11.4), (24, 12.6), (28.6, 13), (28.4, 16), (26, 18), (21, 16.6)); f.dots("s", (27, 14), (26, 14))
    h = f.poly("w", (30, 8), (29, 4), (25.6, 1.4), (21.4, 1.4), (18, 4.4), (17, 9), (17.6, 15), (21.6, 16.6), (22.6, 12), (23, 8), edge="d")
    f.shade(h, "d", -1, 0); f.line("W", 21, 3, 26, 3); f.line("W", 24, 7, 29, 7); f.line("W", 20, 9, 20, 13)
    f.stamp(25, 8, "kkk", ".Wk", ".Wk")
    f.limb("r", (24, 1.6, 3), (18, 1.6, 4), (12, 5, 4), (8, 11, 2.4), (7, 15, 1)); f.line("R", 23, 0, 16, 1); f.line("R", 15, 2, 11, 5)
    # the sword, then the arms over it
    f.poly("W", (36, 28), (38.6, 28.8), (46.6, 3), (46, .4), (44, 3)); f.line("w", 38, 27, 45, 4)
    f.line("k", 33, 25, 42, 29); f.line("t", 33, 26, 42, 30); f.line("t", 36, 30, 34, 36); f.line("k", 35, 30, 33, 36); f.dots("t", (33, 37), (32, 37))
    a = f.limb("w", (18, 21, 6), (24, 30, 5), (33, 34, 4), edge="d"); f.shade(a, "d", 0, 1)
    a = f.limb("w", (29, 21, 6), (32, 28.6, 5), (36.6, 31, 4), edge="d"); f.shade(a, "d", 0, 1)
    f.oval("w", 36.4, 31.6, 2.4, 2.2); f.oval("w", 34.6, 34.6, 2.3, 2); f.dots("W", (36, 30), (34, 34))
    for x in (17.6, 29.4):
        k = f.oval("w", x, 19.6, 5, 4.2, edge="d"); f.shade(k, "d", -1, 1); f.line("W", int(x), 17, int(x) + 2, 17)
    return f


def dwarf():
    """As wide as he is high: steel shoulders, a braided beard, a hammer in both hands."""
    f = Figure("dwarf")
    # legs wide apart, steel-capped boots
    for x0, x1 in ((14, 10), (28, 32)):
        l = f.limb("d", (x0, 49, 10), (x1, 57, 8)); f.line("w", x0 + 1, 48, x1 + 2, 55)
        b = f.poly("t", (x1 - 5, 54), (x1 + 5, 54), (x1 + 5, 58), (x1 + 10, 61), (x1 + 10, 63.9), (x1 - 5, 63.9), edge="k"); f.shade(b, "k", -1, 0)
        f.line("k", x1 - 4, 56, x1 + 4, 56); f.line("k", x1 - 5, 63, x1 + 9, 63); f.line("s", x1 + 1, 58, x1 + 4, 59)
        f.poly("w", (x1 + 6, 59.6), (x1 + 10, 61), (x1 + 10, 63), (x1 + 6, 63)); f.dots("W", (x1 + 7, 60), (x1 + 8, 61))
    # leather coat, red cloth under it, belt
    b = f.poly("t", (8, 32), (33, 32), (34, 42), (33, 53), (27, 51), (21, 54), (15, 51), (8, 53), (7, 42), edge="k"); f.shade(b, "k", -1, 0); f.shade(b, "k", 0, 1)
    f.line("k", 13, 47, 12, 51); f.line("k", 29, 47, 30, 51)
    f.poly("k", (7, 43), (34, 43), (34, 47), (7, 47)); f.line("t", 8, 44, 33, 44)
    # face: heavy brow, a straight broad nose
    f.poly("s", (14, 22), (27.6, 22), (28, 26), (30.6, 28.6), (30, 30.4), (27, 31), (27, 34), (14, 34)); f.dots("t", (28, 30), (29, 30), (26, 30), (25, 31), (19, 28), (20, 29))
    f.stamp(21, 24, ".RRRRR.", "RRkkk..", "...Wk..", "...Wk..")
    # beard: one mass that narrows to a gold ring; strands bend with it
    b = f.poly("r", (12, 23), (16.6, 24), (18, 29), (21, 31), (28, 31), (30.6, 33), (30, 38), (27, 42), (24.6, 46), (20, 46), (16, 42), (13, 37), (11.6, 31), edge="m")
    for strand in (((15, 34), (17, 38), (20, 42)), ((27, 37), (26, 39), (24, 42))):
        for (x0, y0), (x1, y1) in zip(strand, strand[1:]):
            f.line("m", x0, y0, x1, y1)
    f.line("R", 15, 27, 16, 32); f.line("R", 16, 33, 18, 36); f.line("R", 24, 37, 24, 39)
    f.poly("t", (20, 42), (25, 42), (25, 44.4), (20, 44.4)); f.dots("s", (21, 42), (22, 42))
    # moustache: the same red, one light streak, a shadow below it
    for x in range(19, 31):
        if f.px[30][x] == "m":
            f.dot(x, 30, "s")
    f.poly("r", (29, 30), (31, 32), (29.6, 34), (25, 34), (21, 37), (18, 36), (21, 32.6), (25, 30.4)); f.line("R", 22, 33, 25, 31); f.line("R", 26, 31, 28, 31)
    f.line("m", 20, 37, 22, 37); f.line("m", 23, 36, 25, 34); f.line("m", 26, 34, 29, 34); f.line("m", 18, 35, 20, 32)
    # helmet: a ridge, a riveted band, a guard over the cheek
    h = f.poly("w", (11, 24), (10.6, 18), (13, 13), (18, 10), (23, 11), (27, 15), (28.6, 21), (28.6, 23), edge="d"); f.shade(h, "d", -1, 0)
    f.poly("w", (11, 22), (16, 22), (16, 30), (13, 28)); f.line("d", 16, 24, 16, 29); f.line("d", 12, 25, 14, 29)
    f.poly("d", (10, 20), (29, 19), (29.6, 22.6), (10, 23.6)); f.line("W", 11, 20, 28, 19)
    f.dots("W", (14, 22), (18, 22), (22, 21), (26, 21))
    f.poly("t", (18, 9), (21, 9), (23, 19), (20, 19), edge="d"); f.line("s", 18, 9, 20, 17)
    f.line("W", 24, 13, 26, 17)
    # hammer
    f.limb("k", (23, 53, 3.6), (39.6, 17, 3.6)); f.line("t", 23, 52, 38, 19); f.poly("w", (21, 51.6), (25, 53.4), (24, 56), (20, 54), edge="d")
    h = f.poly("w", (47.8, 11), (43.8, 20.6), (29.6, 14.4), (33.6, 4.8), edge="d"); f.shade(h, "d", 0, 1)
    f.line("W", 34, 6, 46, 11); f.line("d", 36, 7, 33, 15); f.line("d", 44, 11, 40, 18); f.line("W", 38, 10, 41, 11); f.line("W", 37, 12, 39, 13)
    # arms: bare and strong, steel at the shoulder and the wrist
    for x, y, p, w in ((8.4, 35, ((8.4, 36, 8), (9, 44, 7), (17, 48, 5.4)), (19, 48)), (33.4, 38, ((33, 39, 8), (40, 44, 7), (37.6, 38, 5)), (37.4, 37.4))):
        a = f.limb("s", *p, edge="k"); f.shade(a, "t", 0, 1); f.shade(a, "t", -1, 0)
        c = f.oval("t", *w, 3, 3, edge="k"); f.shade(c, "k", 0, 1); f.dots("s", (round(w[0]), round(w[1]) - 1))
        c = f.oval("w", x, y - 1, 6, 5, edge="d"); f.shade(c, "d", -1, 1); f.line("W", round(x) - 1, round(y) - 5, round(x) + 3, round(y) - 4); f.line("d", round(x) - 4, round(y) + 1, round(x) + 4, round(y) + 1)
    for x, y in ((25, 48.6), (34, 32.4)):
        f.oval("s", x, y, 3.2, 2.7, edge="k"); f.dots("t", (round(x) + 1, round(y) - 1), (round(x) + 1, round(y) + 1), (round(x), round(y) + 1))
    return f


# Beasts look to the left, at you.
def goblin():
    """Mostly ears. He holds his club as if somebody might take it."""
    f = Figure("goblin", 48, 48)
    l = f.limb("g", (28, 33, 7), (32, 39, 5), (31, 45, 4)); f.shade(l, "n", 1, 0); f.poly("g", (33, 43), (29, 43), (24.6, 46), (24.6, 47.9), (33, 47.9)); f.line("n", 25, 47, 32, 47)
    b = f.poly("g", (19, 23), (29, 22), (33, 28), (32, 36), (20, 37), (17, 30)); f.shade(b, "n", 1, 0); f.line("G", 20, 26, 20, 31)
    l = f.limb("g", (22, 34, 7), (18, 40, 5.4), (19.6, 45, 4), edge="n"); f.poly("g", (22, 43), (17.6, 43), (12, 46), (12, 47.9), (22, 47.9), edge="n"); f.line("n", 13, 47, 21, 47); f.line("G", 18, 36, 16, 40)
    k = f.poly("t", (18, 32), (33, 31), (34, 39), (30, 37), (27, 41), (23, 38), (18.6, 41), edge="k"); f.shade(k, "k", 0, 1); f.line("k", 18, 33, 32, 32)
    # ears, head
    e = f.poly("g", (28, 11), (35, 7), (46, 3), (41, 11), (35, 17), (28, 20)); f.shade(e, "n", 0, 1); f.poly("n", (30, 13), (41, 7), (34, 15))
    e = f.poly("g", (13, 10), (8, 5), (2, 3), (4, 9), (11, 16)); f.shade(e, "n", 0, 1)
    h = f.oval("g", 21, 14.6, 10.4, 9.6, edge="n"); f.shade(h, "n", 1, 1); f.line("G", 15, 8, 21, 6); f.line("G", 14, 9, 12, 12)
    n = f.poly("g", (15, 12), (11, 14), (4, 19), (4.4, 21), (10, 20), (16, 18.6), edge="n"); f.line("G", 12, 14, 7, 17)
    f.stamp(11, 10, "nn..", "Wkn.", "WWnn"); f.stamp(17, 9, "...nn", "nnnWW", "nWkWW", ".nWWn")
    f.line("n", 11, 21, 23, 21); f.line("n", 23, 21, 26, 18); f.line("n", 13, 22, 21, 22); f.dots("W", (13, 21), (16, 21), (19, 21), (22, 20), (17, 22), (14, 22))
    # club
    c = f.limb("t", (13, 34, 2.6), (8, 27, 4), (4.6, 22.4, 6)); f.shade(c, "k", 1, 1); f.dots("k", (5, 23), (3, 21), (8, 26)); f.dots("s", (3, 22), (5, 20))
    a = f.limb("g", (22, 26, 5), (18, 32, 4), (12, 32, 4), edge="n"); f.shade(a, "n", 0, 1); f.oval("g", 11.6, 31.6, 2.6, 2.6, edge="n"); f.line("n", 10, 31, 12, 33)
    a = f.limb("g", (30, 26, 5), (36, 31, 4), (35, 36, 3)); f.shade(a, "n", 1, 0);
    return f


def wolf():
    """Thin. You can count his winter."""
    f = Figure("wolf", 64, 48)
    t = f.limb("d", (47, 20, 5), (54, 25, 7), (58, 33, 5), (62, 38, 1)); f.line("w", 50, 20, 57, 29)
    for p in (((24, 26, 6), (27, 34, 4), (24, 40, 3), (25, 45, 3)), ((46, 25, 8), (43, 33, 5), (48, 39, 3.4), (46, 45, 3))):
        f.limb("d", *p); x = int(p[-1][0]); f.poly("d", (x + 2, 44), (x - 1, 44), (x - 5, 46), (x - 5, 47.9), (x + 2, 47.9))
    b = f.poly("w", (15, 13), (24, 11), (34, 15), (46, 15), (51, 20), (50, 27), (44, 28), (38, 24.6), (30, 29), (21, 30), (15, 24), edge="d")
    f.shade(b, "d", 0, 1)
    for x in (26, 29, 32, 35):
        f.line("d", x, 19, x - 2, 27)
    for x in range(20, 48, 3):
        f.dots("W", (x, 14 + (x > 27) + (x > 34)), (x + 1, 13 + (x > 27) + (x > 34)))
    for p in (((20, 25, 7), (18, 34, 4.4), (20, 40, 3.4), (18, 45, 3.4)), ((47, 23, 10), (51, 33, 5.4), (55, 38, 3.6), (52, 45, 3.4))):
        l = f.limb("w", *p, edge="d"); f.shade(l, "d", 1, 0); x = int(p[-1][0])
        f.poly("w", (x + 2.6, 44), (x - 1, 44), (x - 6, 46), (x - 6, 47.9), (x + 2.6, 47.9), edge="d"); f.dots("d", (x - 4, 47), (x - 2, 47), (x + 1, 47))
    # mane, head low, teeth
    m = f.poly("w", (24, 10), (20, 7), (18, 9), (14, 8), (13, 13), (12, 24), (16, 23), (16, 28), (20, 25), (23, 29), (25, 23), (29, 22), (27, 16), edge="d"); f.shade(m, "d", 1, 1)
    f.line("W", 17, 12, 16, 20); f.line("W", 21, 11, 21, 20); f.line("d", 19, 14, 19, 23)
    f.poly("d", (17, 12), (20, 3), (22, 12)); 
    h = f.poly("w", (12, 11), (15, 3), (18, 11), (20, 16), (17, 21), (12, 21), (8, 20.6), (2, 20.6), (1, 17), (6, 15), (9, 12), edge="d")
    f.dots("d", (15, 7), (15, 8), (15, 9)); f.line("W", 10, 13, 5, 16); f.poly("k", (.6, 16), (4, 16), (3, 18.6), (.6, 18.6))
    f.poly("m", (3, 20.6), (14, 20), (13, 24), (6, 25)); f.poly("r", (6, 23), (12, 22), (11, 25), (7, 25))
    j = f.poly("w", (15, 20), (13, 24), (6, 25), (6, 27), (14, 27), (18, 22), edge="d")
    f.dots("W", (3, 21), (3, 22), (6, 21), (9, 21), (12, 21), (7, 24), (10, 24)); f.stamp(9, 13, "dd..", "tkd.", ".dd.")
    return f


def skeleton():
    """An old soldier. The shield is newer than he is."""
    f = Figure("skeleton")
    def bone(*p):
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            b = f.limb("W", (x0, y0, 2.6), (x1, y1, 2.6)); f.shade(b, "w", 1, 0)
        for x, y in p:
            b = f.oval("W", x, y, 2.3, 2); f.shade(b, "w", 1, 1)
    # rag, far leg, near leg
    f.poly("m", (16, 38), (31, 38), (34, 50), (30, 47), (28, 52), (24, 48), (21, 53), (18, 47), (14, 50))
    bone((28, 40), (33, 49), (34, 60)); bone((20, 40), (15, 49), (17, 60))
    for x in (34, 17):
        f.poly("W", (x + 3, 60), (x - 2, 60), (x - 7, 62), (x - 7, 63.9), (x + 3, 63.9)); f.line("w", x - 6, 63, x + 2, 63); f.dots("d", (x - 4, 62), (x - 2, 62))
    f.poly("r", (18, 37), (29, 37), (30, 45), (26, 42), (24, 47), (21, 42), (17, 45), edge="m")
    # spine, ribs, hips
    f.limb("w", (24, 18, 2.6), (25, 28, 2.6), (24, 38, 2.6)); f.dots("d", *((24, y) for y in range(20, 38, 2)))
    for i, (w, y) in enumerate(((8, 21), (9, 24), (8.4, 27), (7, 30))):
        for t in range(-10, 11):
            x = 24 + w * t / 10; q = round(y + 2 * (1 - (t / 10) ** 2))
            f.dot(round(x), q, "W" if t < 3 else "w")
        f.dots("W", (24, y + 1), (23, y + 1))
    b = f.poly("W", (17.6, 35), (31, 35), (29, 39.6), (25.6, 38), (22.6, 38), (19.6, 39.6)); f.shade(b, "w", 0, 1)
    f.line("W", 16, 18, 32, 18); f.line("w", 17, 19, 31, 19)
    # skull
    h = f.oval("W", 22.4, 8, 7.6, 7.2); f.shade(h, "w", 1, 0); f.poly("W", (15.6, 9), (27, 9), (26, 16.6), (17, 16.6)); f.line("w", 26, 11, 25, 15)
    f.stamp(16, 7, "ddd.ddd", "drd.drd", "ddd.ddd", ".......", "..d....", ".......", "ddddddd", "WdWdWdW"); f.line("w", 20, 2, 24, 4); f.line("d", 24, 1, 25, 4)
    # sword arm, shield arm
    bone((15, 19), (9, 27), (6, 19))
    f.poly("w", (4.4, 15), (7, 15), (12, 1), (9, 2)); f.line("W", 5, 14, 9, 3); f.dots("t", (8, 9), (9, 6), (7, 11)); f.line("k", 2, 14, 10, 17); f.line("t", 2, 15, 10, 18); f.line("t", 5, 17, 4, 23)
    bone((33, 19), (39, 27), (35, 32))
    s = f.oval("t", 38, 32, 8.6, 9.6, edge="k"); f.shade(s, "k", 1, 0); f.shade(s, "k", 0, 1)
    f.line("k", 35, 24, 35, 40); f.line("k", 40, 24, 40, 40); o = f.oval("w", 37.6, 32, 2.6, 2.8, edge="k"); f.dots("W", (37, 31), (36, 31)); f.poly(" ", (47, 20), (47, 29), (42, 27), (41, 21))
    return f


def ogre():
    """A hill with a mouth."""
    f = Figure("ogre", 64, 64)
    # legs
    for x in (22, 44):
        l = f.limb("t", (x, 46, 14), (x, 58, 10)); f.shade(l, "k", 1, 0)
        f.poly("t", (x + 6, 56), (x - 5, 56), (x - 10, 61), (x - 10, 63.9), (x + 6, 63.9), edge="k"); f.line("k", x - 9, 63, x + 5, 63); f.dots("s", (x - 9, 61), (x - 6, 61), (x - 3, 61)); f.dots("k", (x - 8, 62), (x - 5, 62))
    # belly and chest
    f.poly("t", (17, 21), (30, 15), (46, 18), (53, 28), (50, 40), (16, 40)); b = f.oval("t", 32, 38, 19.4, 14.4); f.shade(b, "k", 1, 0); f.shade(b, "k", 0, 1)
    f.line("k", 19, 31, 27, 32); f.line("k", 32, 32, 42, 30); f.dots("k", (26, 42), (26, 43), (25, 43)); f.line("s", 15, 35, 14, 41); f.line("s", 16, 34, 17, 32); f.line("s", 21, 25, 27, 26)
    # hide round the hips
    k = f.poly("d", (13, 46), (32, 51), (51, 45), (52, 53), (47, 51), (43, 57), (38, 53), (33, 59), (27, 54), (22, 57), (19, 52), (13, 54), edge="k"); f.shade(k, "w", 0, -1)
    for x, y in ((19, 50), (26, 53), (33, 54), (40, 52), (46, 49)):
        f.dots("w", (x, y), (x, y + 1))
    # head, sunk between the shoulders
    f.poly("k", (27, 5), (31, 0), (35, 0), (32, 3), (33, 7))
    h = f.poly("t", (17, 14), (19, 7), (25, 4), (33, 5), (38, 10), (38, 19), (33, 25), (22, 26), (15, 22), edge="k"); f.shade(h, "k", 1, 0); f.line("s", 21, 6, 27, 5)
    e = f.poly("t", (36, 10), (43, 8), (42, 14), (37, 17), edge="k"); f.dots("k", (39, 11), (40, 11))
    f.line("k", 17, 11, 29, 11); f.line("k", 18, 10, 21, 10); f.line("k", 25, 10, 28, 10); f.stamp(18, 12, "Wk", "WW"); f.stamp(26, 12, "kW", "WW")
    f.poly("s", (20, 12), (24, 12), (25.4, 17), (17.4, 17), edge="k"); f.dots("k", (19, 16), (23, 16))
    f.poly("k", (16, 19), (33, 18), (32, 23), (18, 23)); f.dots("s", (22, 19), (25, 19), (28, 19)); f.poly("W", (17, 23), (20, 23), (19, 17)); f.poly("W", (29, 23), (32, 23), (31.4, 17))
    # arms
    a = f.limb("t", (50, 27, 12), (57, 38, 10), (55, 48, 8), edge="k"); f.shade(a, "k", 1, 0); a = f.oval("t", 54.6, 50, 5, 4.4, edge="k"); f.shade(a, "k", 0, 1); f.line("k", 51, 51, 52, 53); f.line("k", 54, 51, 54, 53)
    # a stone club, hanging from his fist
    f.limb("k", (13, 38, 3.6), (9, 48, 4)); c = f.limb("w", (9.6, 48, 8), (7, 57, 13), edge="k"); f.shade(c, "d", 1, 1); f.shade(c, "d", 1, 0)
    f.line("W", 5, 50, 3, 57); f.dots("d", (8, 52), (9, 53), (6, 58), (10, 58), (7, 61)); f.line("d", 7, 47, 12, 49)
    a = f.limb("t", (16, 26, 12), (9, 33, 10), (12, 41, 8), edge="k"); f.shade(a, "k", 1, 1); f.line("s", 12, 22, 6, 29)
    a = f.oval("t", 12.4, 42.4, 5, 4, edge="k"); f.shade(a, "k", 0, 1); f.line("k", 9, 41, 11, 42); f.line("k", 9, 43, 12, 44)
    return f


def spider():
    """She is old, and she hears badly."""
    f = Figure("spider", 64, 48)
    def leg(c, light, *p):
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            f.limb(c, (x0, y0, 2.6), (x1, y1, 2.2))
            f.line(light, round(x0), round(y0) - 1, round(x1), round(y1) - 1)
    for x0, x1, x2, y1 in ((22, 17, 12, 9), (38, 58, 62, 19), (34, 46, 50, 20), (36, 54, 62, 13)):
        leg("d", "d", (x0, 27), (x1, y1), (x2, 42))
    a = f.oval("d", 43, 22, 14, 12.6); f.shade(a, "m", 1, 1)
    for x, y in ((38, 12), (42, 11), (46, 12), (35, 14)):
        f.line("w", x, y, x + 1, y + 1)
    f.poly("r", (40, 14), (48, 14), (45, 20), (49, 27), (40, 27), (43, 20)); f.line("R", 41, 15, 44, 19); f.line("R", 43, 21, 41, 26)
    b = f.oval("d", 24, 29, 9.4, 7.4, edge="m"); f.line("w", 20, 23, 27, 23); f.line("w", 18, 24, 19, 24)
    for x0, x1, x2, y1 in ((19, 8, 3, 15), (23, 16, 13, 13), (29, 37, 41, 18), (31, 48, 55, 20)):
        leg("d", "w", (x0, 31), (x1, y1), (x2, 47))
    f.stamp(15, 26, "RR.RR..R", "RWrRWr.R", "rr.rr...", "..R..R..")
    for x in (17, 22):
        f.limb("d", (x, 34, 3.4), (x - 1, 37, 2.6)); f.line("W", x - 1, 38, x - 2, 41); f.line("w", x, 38, x - 1, 40)
    f.dots("G", (15, 42), (15, 43))
    return f


def ghost():
    """You can see the wall through him, lower down."""
    f = Figure("ghost")
    b = f.poly("w", (16, 8), (22, 2), (30, 3), (35, 10), (37, 22), (40, 36), (38, 48), (42, 58), (34, 54), (31, 63), (26, 55), (21, 60), (18, 52), (13, 55), (15, 42), (14, 28))
    f.shade(b, "d", 1, 0)
    f.poly("W", (17, 9), (22, 3), (27, 4), (24, 12), (22, 24), (20, 38), (17, 46), (16, 40), (16, 26))
    for x0, y0, x1, y1 in ((29, 26, 31, 56), (25, 30, 24, 52), (34, 24, 36, 48)):
        f.line("d", x0, y0, x1, y1)
    for y in range(36, 64):                 # he thins out
        for x in range(48):
            if (x + y) % 2 and y > 46 or x % 2 and y % 2 and y <= 46 or y > 54 and (x + y // 2) % 2:
                f.dot(x, y, " ")
    # hood, a long sad face
    f.poly("d", (17, 9), (22, 5), (28, 7), (30, 13), (28, 21), (22, 24), (17, 19)); f.poly("W", (17, 10), (20, 7.4), (25, 8), (27, 13), (25, 19), (21, 22), (17.6, 18))
    f.stamp(17, 10, "dd..ddd", "ddd.ddd", "dGd.dGd", "ddd.ddd", ".d...d."); f.poly("d", (19, 17), (23, 17), (22.6, 21), (19.6, 21))
    # sleeves and hands, reaching
    for x, y in ((17, 30), (24, 33)):
        a = f.limb("w", (x + 9, y - 4, 8), (x, y, 7), edge="d"); f.shade(a, "d", 0, 1); f.line("W", x - 1, y - 3, x + 7, y - 7)
        f.limb("W", (x - 4, y, 3), (x - 8, y - 1, 3))
        f.line("W", x - 9, y - 2, x - 13, y - 3); f.line("W", x - 9, y, x - 14, y); f.line("W", x - 9, y + 1, x - 12, y + 4)
    f.dots("w", (6, 12), (42, 28), (44, 44), (8, 50), (11, 59))
    return f


def dragon():
    """He was here first."""
    f = Figure("dragon", 128, 112)
    def wing(tips, wrist, root, skin, bone, light):
        """Skin between long fingers; every edge between two tips hangs in a bow."""
        for (x0, y0), (x1, y1) in zip(tips, tips[1:]):
            mx, my = (x0 + x1) / 2 * .8 + wrist[0] * .2, (y0 + y1) / 2 * .8 + wrist[1] * .2
            f.poly(skin, wrist, (x0, y0), (mx, my), (x1, y1))
        f.poly(skin, wrist, tips[-1], root)
        for x, y in tips:
            f.limb(bone, (*wrist, 3), (x, y, 1.2))
            if light:
                f.line(light, wrist[0], wrist[1] - 1, round((x + wrist[0]) / 2), round((y + wrist[1]) / 2) - 1)
        f.limb(bone, (*root, 7), (*wrist, 4))
        if light:
            f.line(light, root[0] - 2, root[1] - 2, wrist[0] - 1, wrist[1])
        f.poly("s", (wrist[0] - 2, wrist[1]), (wrist[0] + 2, wrist[1]), (wrist[0] - 2, wrist[1] - 6))
    wing([(108, 3), (112, 24), (104, 46)], (71, 10), (82, 56), "m", "r", None)
    # tail, right round to the front
    t = f.limb("r", (94, 88, 18), (112, 94, 13), (121, 102, 8), (108, 108, 6), (84, 109, 5), (66, 108, 3), edge="m"); f.shade(t, "m", 0, 1)
    f.poly("r", (68, 105), (68, 111), (56, 109), (61, 107)); f.line("R", 100, 86, 114, 92)
    wing([(124, 13), (127, 34), (121, 54), (107, 66)], (93, 6), (85, 56), "m", "r", "R")
    # far foreleg, body, neck
    l = f.limb("m", (58, 72, 12), (46, 84, 8), (44, 98, 7)); f.poly("m", (48, 97), (41, 97), (33, 102), (33, 105), (48, 105)); f.dots("s", (32, 104), (33, 104), (36, 104), (37, 105), (32, 105), (40, 105), (41, 105))
    b = f.oval("r", 78, 74, 25, 21); f.shade(b, "m", 1, 1)
    n = f.limb("r", (70, 68, 28), (57, 52, 20), (54, 38, 15), (50, 26, 13), (42, 20, 12), edge="m"); f.shade(n, "m", 1, 0)
    # plates down the throat and the belly
    path = [(41, 27), (44, 33), (45.4, 40), (46.6, 47), (49, 54), (53, 61), (57, 68), (62, 75), (67, 82), (72, 88)]
    wide = [5, 6, 7, 8, 9.6, 11, 12, 12, 11, 9]
    for (x0, y0), (x1, y1), w0, w1 in zip(path, path[1:], wide, wide[1:]):
        f.limb("t", (x0 + 1, y0, w0), (x1 + 1, y1, w1))
    for (x, y), w in zip(path, wide):
        f.line("k", round(x - w / 2 + 1), y + 1, round(x + w / 2), y - 1); f.line("s", round(x - w / 2 + 1), y + 2, round(x), y + 1)
    # scales, back ridge
    for x, y in ((72, 58), (78, 62), (85, 60), (76, 70), (84, 68), (92, 66), (82, 77), (60, 46), (59, 36), (64, 54), (90, 75)):
        f.dots("m", (x, y), (x + 1, y + 1), (x + 2, y)); f.dots("R", (x + 1, y - 1))
    for x, y in ((57, 22), (62, 30), (63, 40), (67, 49)):
        f.poly("s", (x - 3, y - 2), (x + 5, y - 3), (x - 1, y + 4)); f.line("t", x - 2, y + 2, x + 3, y - 2)
    # haunch and hind foot, near foreleg
    h = f.oval("r", 91, 86, 16, 16, edge="m"); f.shade(h, "m", 1, 1); f.line("R", 80, 77, 87, 71); f.line("R", 79, 79, 77, 85)
    for x, y in ((90, 80), (96, 84), (88, 88), (95, 92)):
        f.dots("m", (x, y), (x + 1, y + 1), (x + 2, y)); f.dots("R", (x + 1, y - 1))
    t = f.poly("r", (98, 98), (84, 97), (72, 102), (70, 107), (98, 107), edge="m"); f.line("R", 84, 98, 74, 102)
    l = f.limb("r", (71, 72, 15), (62, 86, 10), (62, 98, 8), edge="m"); f.shade(l, "m", 1, 0); f.line("R", 65, 71, 58, 84)
    f.poly("r", (67, 97), (58, 97), (50, 103), (50, 107), (67, 107), edge="m"); f.line("R", 58, 98, 52, 103)
    for x, y in ((49, 106), (54, 107), (59, 107), (69, 106), (74, 107), (79, 107)):
        f.poly("s", (x - 3, y + 2), (x + 2, y - 3), (x + 3, y + 1))
    # head: horns, open jaws, the light behind his teeth
    f.limb("t", (46, 13, 5), (55, 8, 4), (62, 9, 2.6), (67, 13, 1)); f.line("s", 47, 11, 55, 6); f.line("k", 49, 13, 53, 11)
    f.poly("m", (12, 24), (34, 22), (42, 26), (34, 34), (18, 34)); f.poly("t", (17, 26), (33, 25), (36, 28), (22, 32)); f.poly("s", (22, 27), (32, 26), (31, 28), (25, 30))
    j = f.poly("r", (46, 24), (40, 28), (32, 33), (20, 34), (15, 31), (16, 36), (24, 39), (36, 38), (46, 32), edge="m"); f.shade(j, "m", 0, 1)
    h = f.poly("r", (50, 14), (44, 9), (36, 8), (30, 13), (20, 15), (12, 15), (8, 19), (8, 24), (12, 26), (22, 24), (34, 25), (40, 28), (48, 26), edge="m")
    f.line("R", 36, 9, 31, 13); f.line("R", 29, 14, 14, 16); f.line("m", 11, 19, 13, 19); f.dots("m", (12, 18), (12, 20)); f.line("m", 24, 20, 32, 19); f.line("m", 33, 20, 38, 23)
    for x, y, d in ((11, 25, 5), (16, 25, 3), (21, 24, 4), (27, 24, 3), (32, 25, 3)):
        f.poly("s", (x - 1.2, y), (x + 2, y), (x + .3, y + d))
    for x, y in ((18, 33), (23, 34), (28, 33)):
        f.poly("s", (x - 1, y + 1), (x + 2, y + 1), (x + .5, y - 3))
    f.poly("m", (30, 12), (41, 14), (40, 19), (33, 18)); f.stamp(33, 14, "ttkt.", "sttkt", ".ttk."); f.line("r", 31, 12, 41, 14); f.line("R", 32, 11, 40, 12)
    f.poly("s", (48, 18), (56, 19), (50, 23))
    return f


HEROES = (fighter, elf, dwarf, thief)
FOES = (goblin, wolf, skeleton, ogre, spider, ghost)


def main():
    heroes, foes, boss = [d() for d in HEROES], [d() for d in FOES], dragon()
    everybody = [*heroes, *foes, boss]
    fine = [f.check() for f in everybody]
    for f in everybody:
        f.save()
    png(ART / "heroes.png", heroes, 6)
    png(ART / "foes.png", foes, 4)
    png(ART / "dragon.png", [boss], 8)
    png(ART / "everybody.png", everybody, 2)
    sys.exit(not all(fine))


if __name__ == "__main__":
    main()
