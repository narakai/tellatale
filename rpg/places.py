#!/usr/bin/env python3
"""Where the second tale happens: a backdrop for every place, and what stands there when nobody does.

    python3 rpg/places.py      writes rpg/art/places.png and things.png

All of it is background: one palette for every 16 x 16, black where nothing is. A backdrop is
rows 2-16 of the screen; it stays dark where the hero and the one he meets will stand. Shapes
repeat on the 8 x 8 grid on purpose: text and figures leave few tiles.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_assets import load_art  # noqa: E402
from draw import ART, Figure, png  # noqa: E402

W, H = 256, 120
FLOOR_Y = 112


def tiled(f, y, *rows):
    """A strip of 8 x 8 tiles across the whole width; rows are as wide as the pattern."""
    for x in range(f.w):
        for j, r in enumerate(rows):
            if r[x % len(r)] != " ":
                f.dot(x, y + j, r[x % len(r)])


def paste(f, g, x, y):
    for j, r in enumerate(g.px):
        for i, c in enumerate(r):
            if c != " ":
                f.dot(x + i, y + j, c)


EARTH = ["tttkttttttktttttttttkttt", "ktttkttkttttktttkttttttk", "kkkkkkkkkkkkkkkkkkkkkkkk", "k kkkk kkkkk kkkkkkkk kk",
         "kk kkkkkk kkkkkkk kkkkkk", " kkk kkk kkk kk kkkk kk ", "  k   kk   k    kk  k   ", "                        "]
SLABS = ["tttttttttttttttt", "kkkkkkkkkkkkkkkt", "kkkkkkkkkkkkkkk ", "kkkkkkkkkkkkkkk ",
         "k kkkk kkkkkkkk ", "kk kkkkkk kkkkk ", " k  kk  k  kk   ", "                "]
PLANKS = ["tttttttttttttttt", "tkttttttttttttkk", "kkkkkkkkkkkkkkk ", "kkktkkkkkkktkkk ",
          "kkkkkkkkkkkkkkk ", "                ", "                ", "                "]


# ---------------------------------------------------------------- backdrops
def forest():
    """Old trees, close together, and a thin moon."""
    f = Figure("forest", W, H)
    tiled(f, FLOOR_Y, *EARTH)
    # the moon, and a few stars where there is room
    m = f.oval("W", 112, 29, 9, 9); f.oval(" ", 116.4, 26.6, 8, 8.4)
    for x, y in ((92, 24), (136, 36), (100, 44), (130, 21)):
        f.dot(x, y, "w")
    # trunks: one drawing, set down four times; roots at the foot
    for x in (0, 72, 144, 240):
        f.poly("d", (x + 3, 48), (x + 11, 48), (x + 11, 100), (x + 15, 112), (x, 112), (x + 3, 100))
        f.line("w", x + 4, 48, x + 4, 100)
        for y in range(48, 104, 8):
            f.line(" ", x + 7, y, x + 7, y + 4); f.line(" ", x + 9, y + 4, x + 9, y + 6)
        f.line(" ", x + 7, 107, x + 6, 111)
    # leaves: a dark mass with a ragged lower edge
    for x in (0, 32, 64, 144, 176, 208, 240):
        f.poly("n", (x, 16), (x + 32, 16), (x + 32, 42), (x + 28, 45), (x + 24, 40), (x + 20, 47), (x + 15, 42), (x + 10, 48), (x + 5, 43), (x, 46))
        for a, b in ((4, 20), (13, 25), (22, 21), (28, 29), (8, 32), (18, 34)):
            f.dots("g", (x + a, b), (x + a + 1, b), (x + a + 2, b + 1), (x + a - 1, b + 1))
    # ferns between the trunks
    for x in (96, 112, 128):
        for i in range(-6, 7, 3):
            f.line("n" if i % 2 else "g", x + 7, 111, x + 7 + i, 103 + abs(i) // 2)
    return f


def bridge():
    """Mountains, a river far below, and a rope to hold."""
    f = Figure("bridge", W, H)
    tiled(f, FLOOR_Y, *PLANKS)
    for x, y in ((24, 24), (56, 32), (88, 20), (150, 26), (184, 38), (208, 22), (236, 30), (40, 42)):
        f.dot(x, y, "w")
    for x, y, half in ((92, 66, 20), (133, 62, 22), (112, 44, 34)):
        m = f.poly("d", (x, y), (x + half, 96), (x - half, 96), edge=" "); f.shade(m, "w", -1, 0)
        f.poly("w", (x, y), (x + 6, y + 10), (x + 2, y + 8), (x - 1, y + 13), (x - 6, y + 11))
    f.poly(" ", (72, 48), (80, 48), (80, 96), (72, 96)); f.poly(" ", (144, 48), (160, 48), (160, 96), (144, 96))
    # posts, and the rope between them
    for x in (0, 64, 144, 240):
        f.poly("t", (x + 5, 80), (x + 11, 80), (x + 11, 112), (x + 5, 112)); f.line("k", x + 10, 81, x + 10, 111); f.line("s", x + 5, 80, x + 9, 80); f.line("k", x + 5, 98, x + 10, 98)
    for x in range(75, 149):
        q = 98 + round(8 * (1 - ((x - 112) / 38) ** 2))
        f.dot(x, q, "t"); f.dot(x, q + 1, "k" if x % 4 else "t")
    for x in (*range(0, 5), *range(251, 256)):
        f.dot(x, 99, "t"); f.dot(x, 100, "k")
    return f


def gorge():
    """Where the bridge was."""
    f = Figure("gorge", W, H)
    tiled(f, FLOOR_Y, *EARTH)
    for x, y in ((24, 24), (56, 32), (88, 20), (150, 26), (184, 38), (208, 22), (236, 30), (40, 42)):
        f.dot(x, y, "w")
    m = f.poly("d", (108, 56), (132, 96), (84, 96)); f.shade(m, "w", -1, 0); f.poly("w", (108, 56), (113, 65), (109, 63), (106, 68), (102, 66))
    # no ground from here to the other side; the river, far below
    for y in range(FLOOR_Y, H):
        for x in range(144, 224):
            f.dot(x, y, " ")
    for x in range(144, 224):
        f.dot(x, 118 + (x // 4) % 2, "t")
    for x in range(144, 224, 16):
        f.line("s", x + 2, 116, x + 7, 116)
    return f


def mine():
    """Timber that has held for a hundred years, and one lamp."""
    f = Figure("mine", W, H)
    tiled(f, FLOOR_Y, *EARTH)
    # the roof: rock with a ragged edge
    for x in range(0, W, 32):
        f.poly("d", (x, 16), (x + 32, 16), (x + 32, 26), (x + 27, 31), (x + 21, 25), (x + 14, 30), (x + 8, 24), (x + 3, 30), (x, 27))
        f.line(" ", x + 5, 18, x + 11, 22); f.line(" ", x + 20, 17, x + 17, 21); f.line("w", x + 23, 20, x + 28, 18); f.line("w", x + 1, 21, x + 3, 19)
    # frames
    for x in (64, 144):
        f.poly("t", (x + 4, 48), (x + 12, 48), (x + 12, 112), (x + 4, 112)); f.line("k", x + 11, 48, x + 11, 111); f.line("s", x + 4, 50, x + 4, 110)
        for y in range(56, 112, 16):
            f.line("k", x + 7, y, x + 7, y + 6); f.line("k", x + 9, y + 5, x + 9, y + 9)
    f.poly("t", (64, 40), (160, 40), (160, 48), (64, 48)); f.line("k", 64, 47, 159, 47); f.line("s", 64, 40, 159, 40)
    for x in range(68, 160, 16):
        f.line("k", x, 43, x + 7, 43)
    f.poly("k", (76, 48), (84, 48), (76, 58)); f.poly("k", (148, 48), (140, 48), (148, 58))
    # the lamp
    f.line("k", 112, 48, 112, 57); f.poly("k", (107, 58), (118, 58), (120, 62), (105, 62)); f.poly("t", (107, 62), (118, 62), (118, 73), (107, 73)); f.poly("s", (110, 64), (115, 64), (115, 72), (110, 72)); f.poly("k", (105, 73), (120, 73), (120, 76), (105, 76))
    f.line("k", 107, 62, 107, 72); f.line("k", 117, 62, 117, 72)
    # a cart, and rock at both ends
    c = f.poly("d", (92, 90), (132, 90), (127, 106), (97, 106)); f.line("w", 92, 90, 131, 90); f.line("w", 93, 91, 97, 104); f.line(" ", 106, 92, 107, 104); f.line(" ", 119, 92, 118, 104)
    for x in (103, 121):
        f.oval("w", x, 107, 4.4, 4.4, edge=" "); f.oval("d", x, 107, 2, 2)
    for x, y in ((98, 88), (105, 86), (112, 87), (119, 85), (125, 88)):
        f.oval("d", x, y, 4, 3.4, edge=" "); f.dots("W", (x - 1, y - 2))
    for x in (0, 240):
        f.poly("d", (x, 48), (x + 10, 48), (x + 14, 60), (x + 9, 74), (x + 15, 90), (x + 12, 112), (x, 112)) if x == 0 else \
            f.poly("d", (x + 16, 48), (x + 6, 48), (x + 2, 60), (x + 7, 74), (x + 1, 90), (x + 4, 112), (x + 16, 112))
        f.line(" ", x + 4, 56, x + 9, 64); f.line(" ", x + 6, 80, x + 3, 92); f.line("w", x + 7, 97, x + 10, 104)
    return f


def window(f, x, y, w, h):
    """Coloured glass under a pointed arch; each 16 x 16 has a colour, and the lead is its dark."""
    def inside(a, b, cut=0):
        r, spring = w - 2 * cut, y + w * .8
        return x + cut <= a <= x + w - cut and b <= y + h - cut and (b >= spring or max(math.hypot(a - x - cut, b - spring), math.hypot(a - x - w + cut, b - spring)) <= r)
    for j in range(y, y + h):
        for i in range(x, x + w):
            if inside(i + .5, j + .5):
                plain, light, lead = ("tsk", "gGn", "rRm")[(i // 16 + j // 16) % 3]
                pane = inside(i + .5, j + .5, 2) and i % 8 and j % 8
                f.dot(i, j, lead if not pane else light if (i // 8 + j // 8) % 2 and (i + j) % 3 == 0 else plain)


def chapel():
    """A tall window; somebody still lights the candles."""
    f = Figure("chapel", W, H)
    tiled(f, FLOOR_Y, *SLABS)
    window(f, 96, 16, 32, 76)
    # pillars
    for x in (0, 64, 144, 240):
        f.poly("d", (x + 3, 40), (x + 13, 40), (x + 13, 104), (x + 3, 104)); f.line("w", x + 4, 40, x + 4, 103); f.line(" ", x + 8, 48, x + 8, 103)
        f.poly("w", (x, 34), (x + 16, 34), (x + 13, 40), (x + 3, 40)); f.line("d", x + 3, 39, x + 12, 39)
        f.poly("d", (x + 1, 104), (x + 15, 104), (x + 16, 112), (x, 112)); f.line("w", x + 1, 104, x + 14, 104)
    # vaults
    for x0, x1 in ((8, 72), (152, 248)):
        for x in range(x0, x1 + 1):
            t = (x - x0) / (x1 - x0) * 2 - 1
            q = 33 - round(15 * math.sqrt(1 - t * t))
            f.dot(x, q, "d"); f.dot(x, q + 1, "d"); 
    # candles under the window
    for x in (96, 112):
        f.poly("s", (x + 6, 102), (x + 10, 102), (x + 10, 112), (x + 6, 112)); f.line("t", x + 9, 103, x + 9, 111); f.poly("t", (x + 8, 95), (x + 10, 99), (x + 8, 102), (x + 6, 99)); f.dot(x + 7, 99, "s")
    return f


def crypt():
    """Rows of names, and nobody to read them."""
    f = Figure("crypt", W, H)
    tiled(f, FLOOR_Y, *EARTH)
    # an arch of heavy stones over the middle
    for i in range(17):
        a = math.pi * i / 16
        x, y = 112 - 42 * math.cos(a), 66 - 42 * math.sin(a)
        f.oval("d", x, y, 5.2, 5.2, edge=" "); f.dots("w", (round(x) - 2, round(y) - 2), (round(x) - 1, round(y) - 3))
    for x in (64, 144):
        for y in range(64, 112, 8):
            f.poly("d", (x + 1, y), (x + 15, y), (x + 15, y + 7), (x + 1, y + 7)); f.line("w", x + 2, y, x + 8, y); f.line(" ", x + (5 if y % 16 else 10), y + 1, x + (5 if y % 16 else 10), y + 6)
    # graves, near and far
    for x, y, tall in ((88, 88, 24), (120, 88, 24), (0, 80, 32), (240, 80, 32)):
        f.poly("w", (x + 2, y + 6), (x + 5, y + 1), (x + 11, y + 1), (x + 14, y + 6), (x + 14, y + tall), (x + 2, y + tall)); f.line("d", x + 13, y + 6, x + 13, y + tall - 1); f.line("d", x + 12, y + 5, x + 12, y + tall - 1)
        f.line("d", x + 7, y + 5, x + 7, y + 14); f.line("d", x + 5, y + 8, x + 9, y + 8); f.line("d", x + 4, y + 18, x + 10, y + 18)
        f.line("W", x + 3, y + 5, x + 5, y + 2)
    # a web in the corner of the arch, a small light far in
    f.poly("t", (112, 98), (115, 103), (112, 107), (109, 103)); f.poly("s", (112, 101), (113.6, 104), (112, 106), (110.6, 104)); f.line("k", 110, 108, 114, 108); f.poly("s", (110, 108), (114, 108), (114, 112), (110, 112))
    # roots from above
    for x in range(8, 64, 16):
        f.limb("d", (x, 18, 3), (x + 3, 27, 2), (x - 1, 38, 1))
    for x in range(168, 256, 16):
        f.limb("d", (x, 18, 3), (x + 3, 27, 2), (x - 1, 38, 1))
    return f


def bricks(f, x0, y0, x1, y1, skip=()):
    """Big blocks, 16 x 8, every other row half a block on."""
    for y in range(y0, y1, 8):
        for x in range(x0 - 8 * (y // 8 % 2), x1, 16):
            if ((x + 8) // 16, y // 8) in skip:
                continue
            for b in range(y, y + 7):
                for a in range(max(x, x0), min(x + 15, x1)):
                    f.dot(a, b, "w" if b == y and a > x or a == x and b < y + 6 else "d")


def tower():
    """Black stone, stairs, and a torch that nobody admits to."""
    f = Figure("tower", W, H)
    tiled(f, FLOOR_Y, *SLABS)
    some = {(1, 2), (3, 3), (4, 4), (12, 2), (10, 3), (14, 4), (13, 3), (0, 4), (6, 2), (2, 4)}
    bricks(f, 0, 16, 256, 40, some)
    for x0, x1 in ((0, 16), (240, 256)):
        bricks(f, x0, 40, x1, 112, {(0, 7), (15, 9), (0, 11)})
    # stairs up to the right, seen from the side
    for i in range(6):
        x, y = 64 + 16 * i, 104 - 8 * i
        f.poly("d", (x, y), (160, y), (160, y + 8), (x, y + 8)); f.line("w", x, y, min(x + 15, 159), y); f.line("w", x, y, x, y + 7)
        for a in range(x + (8 if i % 2 else 0), 160, 16):
            if a > x + 8:
                f.line(" ", a, y + 1, a, y + 7)
        f.line(" ", x + 16, y + 7, 161, y + 7)
    # the torch
    f.poly("k", (77, 66), (83, 66), (82, 78), (78, 78)); f.line("t", 76, 66, 83, 66)
    f.poly("t", (80, 46), (86, 58), (83, 66), (77, 66), (74, 58), (77, 54)); f.poly("s", (80, 54), (83, 61), (80, 65), (77, 61))
    return f


def tavern():
    """Where the tale is told: a fire, a shelf, a lamp."""
    f = Figure("tavern", W, H)
    tiled(f, FLOOR_Y, *PLANKS)
    # beams
    f.poly("t", (0, 18), (256, 18), (256, 26), (0, 26)); f.line("k", 0, 25, 255, 25); f.line("s", 0, 18, 255, 18)
    for x in range(0, 256, 16):
        f.line("k", x + 3, 21, x + 11, 21)
    for x in (0, 240):
        f.poly("t", (x + 4, 26), (x + 12, 26), (x + 12, 112), (x + 4, 112)); f.line("k", x + 11, 26, x + 11, 111); f.line("s", x + 4, 26, x + 4, 111)
        for y in range(32, 112, 16):
            f.line("k", x + 7, y + 2, x + 7, y + 9)
    # fireplace on the left: stones round a fire
    bricks(f, 32, 32, 80, 48); bricks(f, 16, 48, 96, 64); bricks(f, 16, 64, 32, 112); bricks(f, 80, 64, 96, 112)
    for x, y, r in ((45, 90, 6), (56, 80, 9), (67, 92, 6)):
        f.poly("t", (x, y - r), (x + r, y + 10), (x + 2, 108), (x - 2, 108), (x - r, y + 10))
    f.poly("s", (56, 88), (61, 101), (56, 107), (51, 101)); f.limb("k", (42, 109, 5), (70, 108, 5)); f.line("t", 42, 108, 69, 107)
    # shelf with bottles, and mugs with foam, on the right
    for y in (64, 88):
        f.poly("t", (176, y), (232, y), (232, y + 4), (176, y + 4)); f.line("k", 176, y + 3, 231, y + 3); f.line("s", 176, y, 231, y)
    for x in (176, 192, 208):
        f.poly("g", (x + 4, 48), (x + 6, 48), (x + 6, 53), (x + 9, 56), (x + 9, 64), (x + 1, 64), (x + 1, 56), (x + 4, 53)); f.line("G", x + 3, 56, x + 3, 61)
        f.poly("t", (x + 2, 80), (x + 10, 80), (x + 10, 88), (x + 2, 88)); f.line("k", x + 9, 80, x + 9, 87); f.line("t", x + 11, 82, x + 12, 85); f.line("s", x + 2, 79, x + 9, 79); f.line("s", x + 2, 80, x + 8, 80)
    # a barrel under them
    b = f.poly("t", (194, 94), (214, 94), (217, 103), (214, 112), (194, 112), (191, 103)); f.line("k", 192, 98, 216, 98); f.line("k", 192, 107, 216, 107)
    for x in (199, 204, 209):
        f.line("k", x, 95, x, 111)
    # the lamp over the middle
    f.line("k", 128, 26, 128, 35); f.poly("t", (120, 40), (124, 35), (133, 35), (137, 40)); f.poly("s", (123, 41), (134, 41), (131, 46), (126, 46))
    return f


def fork():
    """Open land at night: two hills, two roads."""
    f = Figure("fork", W, H)
    tiled(f, FLOOR_Y, *EARTH)
    f.oval("W", 40, 31, 8, 8); f.dots("w", (37, 29), (42, 33), (38, 34), (43, 28), (44, 28), (37, 30))
    for x, y in ((88, 22), (112, 38), (140, 26), (168, 20), (196, 36), (232, 24), (72, 42), (216, 44), (152, 44)):
        f.dot(x, y, "w")
    for x in (120, 184):
        f.line("w", x, 28, x + 2, 28); f.line("w", x + 1, 27, x + 1, 29)
    # hills
    for x0, x1, top in ((56, 128, 88), (112, 160, 96), (224, 256, 92)):
        for x in range(x0, x1):
            t = (x - x0) / (x1 - x0) * 2 - 1
            for y in range(round(112 - (112 - top) * math.sqrt(1 - t * t)), 112):
                f.dot(x, y, "n")
    for x, y in ((76, 96), (90, 92), (104, 97), (128, 100), (142, 103), (236, 98), (246, 104), (84, 104), (112, 106)):
        f.dots("g", (x, y), (x + 1, y - 1), (x + 2, y))
    return f


def top():
    """He needs all the room there is."""
    f = Figure("top", W, H)
    tiled(f, FLOOR_Y, *(r[:8] for r in ("tkttkttt", "kkkkkkkk", "kkkkkkkk", "kk kkkkk", "k kkk kk", " kk  k  ", "        ", "        ")))
    return f


def nothing():
    return Figure("nothing", W, H)


BACKDROPS = dict(forest=forest, bridge=bridge, gorge=gorge, mine=mine, chapel=chapel, crypt=crypt, tower=tower, fork=fork, top=top, tavern=tavern, nothing=nothing)


# ---------------------------------------------------------------- things, where nobody stands
def ashes():
    """What is left of three trees."""
    f = Figure("ashes", 80, 64)
    for x, y, lean in ((16, 14, 3), (44, 2, -4), (66, 26, 4)):
        t = f.limb("d", (x, 63, 10), (x + lean, (y + 63) / 2, 6), (x + lean * 2, y, 2)); f.shade(t, "w", -1, 0)
        f.limb("d", (x + lean, (y + 63) / 2, 4), (x + lean * 4, y + 10, 1.6)); f.limb("d", (x + lean, (y + 72) / 2, 4), (x - lean * 3, y + 18, 1.6))
    # smoke
    for x, y in ((30, 36), (58, 24)):
        for i in range(20):
            f.dot(x + round(3 * math.sin(i / 3.4)), y - i, "d")
    # ash and embers
    for x in range(80):
        f.line("d", x, 63 - round(3 + 2.5 * math.sin(x / 7)), x, 63)
    for x in range(1, 80, 5):
        f.dots("w", (x, 62 - (x * 7) % 3))
    return f


def broken_bridge():
    """It ends in the air."""
    f = Figure("broken", 96, 64)
    # the far side: a cliff, posts, planks that hang
    c = f.poly("d", (64, 33), (96, 32), (96, 64), (78, 64), (70, 52)); f.shade(c, "w", 0, -1); f.shade(c, "w", -1, 0); f.line(" ", 80, 42, 86, 52); f.line(" ", 88, 38, 91, 47); f.line(" ", 74, 44, 77, 50)
    for x, h in ((68, 4), (86, 0)):
        f.poly("t", (x, h), (x + 6, h), (x + 6, 32), (x, 32)); f.line("k", x + 5, h, x + 5, 31); f.line("s", x, h, x + 4, h); f.line("k", x, h + 10, x + 5, h + 10)
    for y0, n in ((14, 30), (25, 22)):
        for i in range(n):
            x, y = 68 - i, y0 + round(i * i / 26)
            f.dot(x, y, "t"); f.dot(x, y + 1, "k")
    for x, y in ((57, 32), (51, 42), (45, 53)):
        f.limb("t", (x - 5, y - 3, 4), (x + 5, y + 2, 4)); f.line("k", x - 5, y, x + 5, y + 4)
    # the near side: a post, a cut rope, a broken plank
    f.poly("t", (3, 16), (9, 16), (9, 64), (3, 64)); f.line("k", 8, 16, 8, 63); f.line("s", 3, 16, 7, 16); f.line("k", 3, 26, 8, 26)
    for i in range(14):
        f.dot(9 + i // 2, 26 + round(i * 1.5), "t"); f.dot(10 + i // 2, 26 + round(i * 1.5), "k")
    f.poly("t", (0, 58), (22, 58), (26, 61), (20, 62), (23, 64), (0, 64)); f.line("k", 0, 63, 22, 63)
    return f


def mine_mouth():
    """The hole in the hill."""
    f = Figure("mouth", 96, 80)
    r = f.poly("d", (0, 80), (4, 44), (12, 22), (26, 6), (48, 1), (72, 5), (86, 24), (92, 46), (96, 80)); f.shade(r, "w", -1, -1)
    for p in ((8, 40, 12, 48), (26, 9, 32, 14), (62, 6, 68, 13), (85, 40, 88, 50), (5, 62, 10, 70), (91, 66, 86, 74), (46, 5, 50, 11)):
        f.line(" ", *p)
    f.poly(" ", (16, 16), (80, 16), (80, 80), (16, 80))
    for x in (18, 68):
        f.poly("t", (x, 28), (x + 10, 28), (x + 10, 80), (x, 80)); f.line("k", x + 9, 28, x + 9, 79); f.line("k", x + 8, 28, x + 8, 79); f.line("s", x, 29, x, 79)
        for y in (38, 54, 68):
            f.line("k", x + 4, y, x + 4, y + 6); f.line("k", x + 6, y + 5, x + 6, y + 9)
    f.poly("t", (16, 17), (80, 17), (80, 28), (16, 28)); f.line("k", 16, 27, 79, 27); f.line("s", 16, 17, 79, 17); f.line("k", 22, 21, 42, 21); f.line("k", 50, 23, 72, 23)
    # rails that go in
    f.line("t", 38, 79, 45, 56); f.line("t", 58, 79, 51, 56)
    for y, a, b in ((60, 43, 53), (66, 41, 55), (73, 39, 57)):
        f.line("k", a, y, b, y)
    return f


def arch_door(f, x, y, w, h):
    """A door in a round stone frame, 16 pixels wide; over it, carved stone."""
    r = w / 2
    s = f.fill(lambda a, b: x <= a <= x + w and (y + r <= b <= y + h or math.hypot(a - x - r, b - y - r) <= r), "d", " "); f.shade(s, "w", -1, 0)
    for i in range(1, 8):
        a = math.pi * i / 8
        f.line(" ", round(x + r - r * math.cos(a)), round(y + r - r * math.sin(a)), round(x + r - (r - 9) * math.cos(a)), round(y + r - (r - 9) * math.sin(a)))
    for b in range(round(y + r), y + h, 12):
        f.line(" ", x, b, x + 15, b); f.line(" ", x + w - 16, b, x + w - 1, b)
    t = f.poly("t", (x + 16, y + 16), (x + w - 16, y + 16), (x + w - 16, y + h), (x + 16, y + h)); f.line("k", x + 16, y + 16, x + w - 17, y + 16); f.line("k", x + 16, y + 16, x + 16, y + h - 1); f.line("k", x + w - 17, y + 16, x + w - 17, y + h - 1)
    for a in range(x + 24, x + w - 16, 8):
        f.line("k", a, y + 17, a, y + h - 1)


def chapel_door():
    """Shut. There is light under it."""
    f = Figure("door", 64, 80)
    arch_door(f, 0, 0, 64, 80)
    for y in (24, 64):
        f.poly("k", (17, y), (40, y), (43, y + 2), (40, y + 4), (17, y + 4)); f.dots("s", (20, y + 2), (28, y + 2), (36, y + 2))
    f.oval("k", 43, 50, 2.6, 3.6); f.dots("s", (42, 49), (42, 50)); f.line("s", 17, 78, 46, 78); f.line("s", 17, 79, 46, 79)
    # somebody scratched a dragon into the wood
    for a, b, c, d in ((19, 38, 22, 35), (22, 35, 25, 39), (25, 39, 31, 37), (31, 37, 37, 44), (24, 40, 22, 46), (30, 39, 30, 46), (26, 38, 32, 31), (32, 31, 33, 38)):
        f.line("k", a, b, c, d)
    return f


def pit():
    """No floor, for a while."""
    f = Figure("pit", 80, 48)
    o = f.oval("d", 40, 34, 39, 13); f.shade(o, "w", 0, -1); f.oval(" ", 40, 36, 32, 9.6)
    for x, y in ((5, 34), (15, 25), (28, 22), (46, 22), (62, 25), (73, 33), (62, 44), (20, 44), (40, 46)):
        f.line(" ", x, y, x + 1, y + 4)
    # cold air, and a light far down
    f.poly("t", (42, 38), (44, 41), (42, 44), (40, 41)); f.dots("s", (42, 41), (41, 41), (42, 42))
    for x, y, n in ((24, 26, 16), (56, 30, 20), (40, 24, 14)):
        for i in range(n):
            if i % 5 < 3:
                f.dot(x + round(2.6 * math.sin(i / 3)), y - i, "d")
    return f


def tower_door():
    """As high as a tree."""
    f = Figure("gate", 112, 96)
    bricks(f, 0, 16, 112, 96, {(1, 4), (6, 6), (0, 9)})
    for x in (0, 32, 64, 96):               # battlements
        bricks(f, x, 0, x + 16, 16)
    arch_door(f, 16, 32, 80, 64)
    for y in (54, 84):
        f.poly("k", (33, y), (79, y), (79, y + 4), (33, y + 4))
        for x in range(36, 79, 8):
            f.dot(x, y + 2, "s")
    f.oval("k", 70, 71, 4, 5); f.oval("s", 70, 71, 3, 4); f.oval("t", 70, 72, 1.6, 2.6)
    f.poly(" ", (48, 16), (64, 16), (64, 32), (48, 32)); f.poly("t", (52, 19), (60, 19), (60, 31), (52, 31)); f.poly("s", (53, 20), (59, 20), (59, 26), (53, 26)); f.line("k", 56, 19, 56, 30); f.line("k", 52, 24, 59, 24)
    return f


def campfire():
    """Somebody left it for you, or forgot it."""
    f = Figure("fire", 48, 48)
    for x, y, r, up in ((17, 36, 6, 14), (31, 37, 6, 12), (24, 34, 8, 26)):
        f.poly("t", (x, y - up), (x + r * .6, y - up / 2), (x + r, y), (x, y + 6), (x - r, y), (x - r * .8, y - up / 2))
    f.poly("s", (24, 18), (28, 30), (27, 38), (21, 38), (20, 30))
    f.limb("k", (8, 45, 5), (38, 40, 5)); f.limb("k", (40, 45, 5), (10, 40, 5)); f.line("t", 8, 43, 37, 38); f.line("t", 12, 38, 40, 43); f.oval("t", 8, 45, 2, 2.4); f.oval("t", 40, 45, 2, 2.4)
    for x, y in ((15, 14), (33, 10), (28, 4), (21, 8)):
        f.dot(x, y, "t")
    return f


def signpost():
    """Two arms, and somebody has turned them before."""
    f = Figure("sign", 64, 80)
    f.poly("t", (29, 4), (36, 4), (36, 80), (29, 80)); f.line("k", 35, 4, 35, 79); f.line("s", 29, 4, 33, 4)
    for y in (12, 40, 58, 70):
        f.line("k", 32, y, 32, y + 6)
    for p, y in ((((4, 23), (12, 14), (44, 14), (44, 31), (12, 31)), 14), (((60, 41), (52, 33), (20, 33), (20, 50), (52, 50)), 33)):
        s = f.poly("t", *p, edge="k"); f.shade(s, "k", 0, 1); f.line("s", 14 if y == 14 else 21, y, 43 if y == 14 else 51, y)
    # a bridge, a pick
    for x in range(18, 40):
        f.dot(x, 25 - round(3.4 * (1 - ((x - 28.5) / 11) ** 2)), "k")
    f.line("k", 17, 26, 40, 26)
    for x in (22, 28, 34):
        f.line("k", x, 23, x, 26)
    f.line("k", 34, 47, 40, 37); f.line("k", 33, 39, 38, 36); f.line("k", 38, 36, 45, 40)
    return f


def teller():
    """The old man of the first game, dot for dot. He has his own colours: see `TELLER` in pack.py."""
    f = Figure("teller", 64, 48)
    for y, row in enumerate(load_art(ROOT / "assets/art.txt")["oldman"]):
        for x, c in enumerate(row):
            f.dot(x + 8, y, " Rrm"[c])
    return f


THINGS = (ashes, broken_bridge, mine_mouth, chapel_door, pit, tower_door, campfire, signpost, teller)


def one_palette(f):
    """Every 16 x 16 in the palette that keeps most of it; colours that go become the nearest one."""
    from pack import PALETTES, nearest
    lost, choice = 0, []
    for top in range(0, f.h, 16):
        for left in range(0, f.w, 16):
            cells = [(x, y) for y in range(top, min(top + 16, f.h)) for x in range(left, left + 16) if f.px[y][x] != " "]
            q = max(PALETTES, key=lambda p: (sum(f.px[y][x] in p for x, y in cells), p == "stk")) if cells and top < FLOOR_Y else "stk"
            choice.append(q)
            for x, y in cells:
                if f.px[y][x] not in q:
                    f.px[y][x] = nearest(f.px[y][x], q)
                    lost += 1
    return choice, lost


def count(f):
    return len({tuple(tuple(r[x:x + 8]) for r in f.px[y:y + 8]) for y in range(0, f.h, 8) for x in range(0, f.w, 8)}) - 1


if __name__ == "__main__":
    rows = []
    for d in (*BACKDROPS.values(), *THINGS):
        f = d()
        _, lost = one_palette(f)
        print(f"{f.name:<8}{count(f):>4} tiles, {lost} pixels changed")
        rows.append(f)
    n = len(BACKDROPS)
    sheet = Figure("sheet", W * 3 + 16, (H + 8) * 4)
    for i, f in enumerate(rows[:n]):
        paste(sheet, f, i % 3 * (W + 8), i // 3 * (H + 8))
    png(ART / "places.png", [sheet], 2)
    png(ART / "things.png", rows[n:], 2)
