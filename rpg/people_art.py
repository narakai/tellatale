#!/usr/bin/env python3
"""More figures for the second tale, in the manner of draw.py: those who only talk.

    python3 rpg/people_art.py      writes rpg/art/talkers.png
"""
from draw import ART, Figure, png


def merchant():
    """A round man under a tall pack; one tooth is gold."""
    f = Figure("merchant")
    # the pack: a roll on top, a pan at the side
    p = f.poly("t", (27, 15), (42, 14), (46, 24), (46, 45), (40, 49), (28, 48), edge="k"); f.shade(p, "k", 1, 0); f.shade(p, "k", 0, 1)
    f.line("k", 29, 27, 45, 27); f.line("k", 29, 38, 45, 38); f.line("s", 31, 17, 40, 16); f.line("k", 36, 28, 36, 47)
    r = f.limb("s", (28, 11, 8), (43, 10, 8), edge="k"); f.shade(r, "t", 0, 1); f.line("k", 32, 7, 32, 14); f.line("k", 39, 6, 39, 14)
    # legs, boots
    for x in (17, 28):
        l = f.limb("k", (x + 1, 48, 8), (x, 58, 6))
        f.poly("t", (x + 4, 57), (x - 3, 57), (x - 8, 61), (x - 8, 63.9), (x + 4, 63.9), edge="k"); f.line("k", x - 7, 63, x + 3, 63)
    # coat: green, open over a round belly
    c = f.poly("g", (15, 22), (29, 21), (35, 32), (36, 53), (28, 55), (21, 52), (13, 55), (9, 50), (10, 33), edge="n"); f.shade(c, "n", 1, 0); f.shade(c, "n", 0, 1)
    f.line("G", 27, 24, 31, 32); f.line("n", 29, 40, 30, 52)
    b = f.oval("W", 16, 37, 7, 8.6, edge="n"); f.shade(b, "w", 0, 1); f.shade(b, "w", 1, 0)
    f.poly("t", (9, 42), (32, 42), (33, 46), (9, 46), edge="k"); f.line("k", 9, 45, 32, 45); f.dots("s", (14, 43), (15, 43))
    # head: a broad hat, a big moustache
    f.oval("s", 18, 15, 8, 8); f.shade(f.poly("s", (12, 11), (25, 11), (26, 18), (22, 23), (14, 23), (11, 18)), "t", 1, 0)
    f.poly("s", (12, 14), (8, 17), (9, 19), (13, 19)); f.line("t", 9, 19, 12, 19)
    f.stamp(12, 13, "kkk", "Wk.", "sk.")
    f.poly("k", (10, 20), (15, 18), (24, 20), (26, 23), (20, 22), (16, 21), (11, 23)); f.dots("t", (14, 23)); f.line("k", 13, 24, 17, 24)
    h = f.poly("r", (12, 9), (14, 2), (20, 0), (26, 3), (27, 10), edge="m"); f.shade(h, "m", 1, 0)
    f.poly("r", (5, 9), (31, 9), (32, 12), (6, 12), edge="m"); f.line("m", 7, 11, 31, 11); f.line("R", 14, 4, 18, 2); f.line("R", 7, 9, 14, 9)
    # one hand offers a small bottle, the other one holds the strap
    a = f.limb("g", (28, 27, 8), (24, 36, 6), (16, 34, 5), edge="n"); f.shade(a, "n", 0, 1)
    f.oval("s", 11.6, 33, 3, 2.7, edge="k")
    f.poly("R", (5, 27), (9, 27), (10, 33), (4, 33)); f.line("r", 5, 32, 9, 32); f.line("t", 6, 25, 8, 25); f.dots("t", (7, 26), (6, 26)); f.dots("W", (6, 29))
    return f


def woman():
    """Small, bent, and not afraid of anybody."""
    f = Figure("woman")
    # skirt to the ground, two clogs
    for x in (17, 27):
        f.poly("t", (x + 4, 60), (x - 4, 60), (x - 6, 63.9), (x + 4, 63.9), edge="k"); f.line("k", x - 5, 63, x + 3, 63)
    s = f.poly("m", (17, 38), (34, 36), (39, 52), (40, 61), (12, 61), (13, 50)); 
    for x0, y0, x1, y1 in ((21, 41, 17, 60), (26, 41, 25, 60), (31, 40, 34, 60)):
        f.line("r", x0, y0, x1, y1)
    f.line("r", 12, 60, 39, 60)
    # apron
    a = f.poly("w", (15, 39), (24, 39), (25, 56), (13, 56), edge="m"); f.shade(a, "d", 1, 0); f.line("W", 16, 41, 15, 54); f.line("d", 19, 44, 19, 55)
    # shawl round a bent back
    c = f.poly("g", (14, 26), (22, 20), (33, 22), (39, 30), (38, 42), (31, 44), (25, 39), (17, 41), (13, 35), edge="n"); f.shade(c, "n", 1, 0); f.shade(c, "n", 0, 1)
    f.line("G", 24, 23, 33, 25); f.line("n", 21, 30, 30, 42); f.line("n", 28, 27, 35, 40)
    for x in range(26, 38, 3):
        f.line("g", x, 43, x, 46)
    # head, forward; white hair in a bun
    f.oval("W", 29, 14, 4.6, 4.4, edge="d"); f.line("w", 28, 17, 32, 16)
    f.poly("s", (13, 13), (24, 12), (25, 22), (20, 27), (13, 26), (11, 20))
    f.poly("s", (12, 17), (7, 21), (8, 23), (13, 22)); f.line("t", 8, 23, 12, 22); f.dots("t", (14, 21), (15, 22), (21, 22), (22, 21), (13, 25))
    h = f.poly("W", (12, 15), (13, 9), (19, 6), (26, 8), (28, 15), (25, 22), (23, 21), (22, 15), (17, 13), edge="d"); f.shade(h, "w", 1, 1); f.line("w", 16, 10, 23, 12)
    f.line("k", 13, 17, 16, 16); f.dots("k", (14, 18), (14, 19)); f.dots("W", (13, 18)); f.line("k", 11, 24, 15, 24)
    # stick and hand
    f.limb("t", (6, 31, 2.4), (8, 48, 2.4), (6, 63, 2.4), edge="k"); f.limb("t", (6, 31, 2.6), (4, 28, 2.6), (1.6, 30, 2.4))
    a = f.limb("g", (27, 29, 8), (20, 36, 6), (12, 36, 5), edge="n"); f.shade(a, "n", 0, 1)
    f.oval("s", 7.6, 35, 3, 2.8, edge="k"); f.dots("t", (7, 36), (9, 36))
    return f


def suspect():
    """A witch, a dead king, an innkeeper: behind a candle they all look like this."""
    f = Figure("suspect")
    # cloak
    c = f.poly("m", (25, 5), (33, 9), (39, 22), (43, 44), (45, 62), (38, 63.9), (12, 63.9), (14, 46), (15, 30), (17, 12)); 
    f.poly("r", (25, 5), (20, 9), (17, 20), (17, 34), (15, 50), (14, 62), (18, 62), (19, 44), (22, 30), (21, 20), (24, 10))
    for p in ((30, 24, 33, 61), (36, 26, 40, 60), (25, 38, 25, 61)):
        f.line("r", *p)
    f.line("R", 18, 12, 17, 24); f.line("R", 17, 32, 15, 48); f.line("R", 20, 8, 24, 5)
    # the hood is empty, but for two eyes
    f.oval(" ", 22, 18, 5, 7.6); f.dots("t", (19, 17), (20, 17), (23, 17), (24, 17)); f.dots("s", (19, 17), (23, 17))
    # a hand holds the candle
    a = f.limb("m", (30, 32, 11), (22, 39, 8), (14, 38, 7)); f.line("r", 14, 35, 24, 35); f.line("R", 13, 35, 18, 35)
    f.oval("s", 9, 38, 3, 2.6, edge="k")
    f.poly("t", (3, 40), (13, 40), (11, 43), (5, 43), edge="k")
    f.poly("s", (6, 28), (10, 28), (10, 39), (6, 39)); f.line("t", 9, 29, 9, 39)
    f.poly("t", (8, 17), (11, 24), (8, 28), (5, 24)); f.poly("s", (8, 21), (9.6, 25), (8, 27), (6.6, 25)); f.dots("k", (8, 28))
    return f


TALKERS = (merchant, woman, suspect)

if __name__ == "__main__":
    all_of = [d() for d in TALKERS]
    for one in all_of:
        one.check()
        one.save()
    png(ART / "talkers.png", all_of, 6)
