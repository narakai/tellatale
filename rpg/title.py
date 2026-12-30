#!/usr/bin/env python3
"""The title: hand-drawn letters in gold, and what the tale is about below them.

    python3 rpg/title.py      writes rpg/art/title.png

Only four letters are needed, and each is the same 8 x 8 tiles wherever it stands.
"""
import math

from draw import ART, Figure, png

W, H = 256, 240
FLOOR_Y = 176                           # dragon and hero stand here
LOGO_Y = 16
PRESS_ROW, MUSIC_ROW = 24, 26


def gild(f, shape, x0, y0):
    """Gold, light from the upper left, a dark edge below."""
    for x, y in shape:
        c = "t"
        if (x - 1, y) not in shape or (x, y - 1) not in shape:
            c = "s"
        if (x + 1, y) not in shape or (x, y + 1) not in shape:
            c = "k"
        f.dot(x0 + x, y0 + y, c)


def poly(*p):
    return Figure("", 40, 48).poly("t", *p)


def oval(*p):
    return Figure("", 40, 48).oval("t", *p)


def big_t():
    return poly((1, 3), (3, 1), (29, 1), (31, 3), (31, 14), (29, 14), (26, 8), (20, 7), (20, 38), (25, 41), (25, 43), (7, 43), (7, 41), (12, 38), (12, 7), (6, 8), (3, 14), (1, 14))


def small_l():
    return poly((1, 3), (8, 0), (11, 0), (11, 38), (15, 41), (15, 43), (1, 43), (1, 41), (4, 38), (4, 6), (1, 5))


def small_e():
    ring = oval(12, 30.5, 11, 13) - oval(13, 30.5, 5, 10)
    bar = {(x, y) for x in range(5, 22) for y in range(28, 32)}
    gap = {(x, y) for x in range(14, 24) for y in range(32, 37)}
    return (ring | bar) - gap


def small_a():
    top = {(x, y) for x, y in oval(11, 27, 9.4, 9.4) - oval(9.6, 28, 5, 5.6) if y < 26}
    bowl = oval(9, 35.6, 8.4, 8) - oval(10.4, 35.6, 3.6, 4.6)
    stem = poly((13, 24), (20.4, 24), (20.4, 38), (23, 41), (23, 43), (16, 43), (13, 40))
    return top | bowl | stem


LETTERS = {"T": (big_t, 32), "e": (small_e, 24), "l": (small_l, 16), "a": (small_a, 24), " ": (set, 8)}


def picture(backdrop=True):
    """Everything but dragon, hero and the two lines of text."""
    f = Figure("title", W, H)
    x = 16
    for c in "Tell a Tale":
        shape, wide = LETTERS[c]
        gild(f, shape(), x, LOGO_Y)
        x += wide
    for x in range(W):                  # the floor of his hall
        for j, row in enumerate(("tkttkttt", "kkkkkkkk", "kkkkkkkk", "kk kkkkk", "k kkk kk", " kk  k  ")):
            f.dot(x, FLOOR_Y + j, row[x % 8])
    return f


if __name__ == "__main__":
    from draw import dragon, fighter
    from places import paste
    f = picture()
    paste(f, fighter(), 24, FLOOR_Y - 64)
    paste(f, dragon(), 112, FLOOR_Y - 112)
    png(ART / "title.png", [f], 3)
