#!/usr/bin/env python3
"""Splits every figure into what an NES can show: background tiles with one palette for each
16 x 16, and 8 x 8 sprites for the colours that are left over.

The hard limit is 8 sprites on a line, for hero and foe together. So
 - each 16 x 16 takes the background palette that leaves the fewest sprites side by side,
 - the three outline colours (dark brown, green, red) look alike: any of them will do, and
   where the background is grey, black does it for a thin line,
 - sprites need no grid, and the figure may move a few pixels against the background's,
 - what is still too much loses the sprites that are missed least: those pixels take the background's colours.
"""
import itertools
import sys
from dataclasses import dataclass, field

from pathlib import Path

from draw import FOES, HEROES, NES, PALETTES, RGB, dragon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_assets import load_font  # noqa: E402

LINE, FOE_SHARE = 8, 4
DARK = "kmn"
DARK_IN = {"stk": "k", "Ggn": "n", "Rrm": "m", "Wwd": " "}


@dataclass
class Packed:
    name: str
    w: int                                      # in tiles
    h: int
    names: list                                 # tile number for every 8 x 8, 0 = empty
    tiles: list                                 # background tiles, 16 bytes each, 0 = empty
    palettes: list                              # one for every 16 x 16
    sprites: list                               # (x, y, tile, palette)
    sprite_tiles: list = field(default_factory=list)
    lines: list = field(default_factory=list)   # sprites on every line
    changed: int = 0                            # pixels that lost their colour
    shown: list = field(default_factory=list)


def cover(left, w, h):
    """Greedy: from the top, from the left; each sprite as far right as it may be."""
    out = []
    for q, points in left.items():
        points = set(points)
        while points:
            top = min(y for _, y in points)
            x0 = min(x for x, y in points if y == top)
            best = max(range(max(0, x0 - 7), x0 + 1),
                       key=lambda x: (sum((a, b) in points for a in range(x, x + 8) for b in range(top, top + 8)), x))
            mine = {(a, b) for a in range(best, best + 8) for b in range(top, top + 8)} & points
            out.append((best, top, q, mine))
            points -= mine
    return out


def busy(sprites, h):
    lines = [0] * (h + 8)
    for x, y, *_ in sprites:
        for i in range(y, y + 8):
            lines[i] += 1
    return lines[:h]


def solid(px, x, y):
    """Dark, and not only an outline: part of a dark 2 x 2."""
    dark = lambda a, b: 0 <= b < len(px) and 0 <= a < len(px[0]) and px[b][a] in tuple(DARK)
    return any(all(dark(a + i, b + j) for i in (0, 1) for j in (0, 1)) for a in (x - 1, x) for b in (y - 1, y))


def leftovers(px, choice, top, w):
    """Pixels of one 16-line band that the chosen background palettes cannot show."""
    left, dark = {}, []
    for y in range(top, top + 16):
        for x in range(w):
            c = px[y][x]
            if c == " " or c in choice[x // 16]:
                continue
            if c in DARK and (DARK_IN[choice[x // 16]] != " " or not solid(px, x, y)):
                continue                        # every palette has its own dark
            q = next(p for p in PALETTES if c in p)
            left.setdefault(q, []).append((x, y))
    return left


def far(a, b):
    """How different two colours look, roughly."""
    return sum((x - y) ** 2 for x, y in zip(RGB.get(a, (0, 0, 0)), RGB.get(b, (0, 0, 0)))) ** .5


def nearest(c, palette):
    return DARK_IN[palette] if c in DARK else min(palette, key=lambda o: far(c, o))


def trim(px, choice, s, h, most):
    """Take sprites away until line y has no more than most[y]. Returns (harm, kept, taken)."""
    harm = lambda x: sum(far(px[b][a], nearest(px[b][a], choice[b // 16][a // 16])) for a, b in x[3])
    s, taken, total = list(s), [], 0
    lines = busy(s, h)
    while over := [y for y, n in enumerate(lines) if n > most[y]]:
        worst = min((x for x in s if any(x[1] <= y < x[1] + 8 for y in over)),
                    key=lambda x: harm(x) / sum(x[1] <= y < x[1] + 8 for y in over))
        s.remove(worst)
        taken.append(worst)
        total += harm(worst)
        lines = busy(s, h)
    return total, s, taken


def arrange(px, w, h, most):
    """The palettes that harm the picture least, each 16 lines on their own."""
    choice = []
    for top in range(0, h, 16):
        options = []
        for left in range(0, w, 16):
            used = {p for p in PALETTES for y in range(top, top + 16) for x in range(left, left + 16) if px[y][x] in p}
            options.append(sorted(used) or ["Wwd"])
        def cost(c):
            s = cover(leftovers(px, c, top, w), w, h)
            return trim(px, choice + [c], s, h, most)[0], len(s)
        choice.append(min(itertools.product(*options), key=cost))
    return choice


def tile(rows, palette):
    lo = hi = b""
    for r in rows:
        v = [palette.index(c) + 1 if c != " " else 0 for c in r]
        lo += bytes([sum((n & 1) << 7 - i for i, n in enumerate(v))])
        hi += bytes([sum((n >> 1) << 7 - i for i, n in enumerate(v))])
    return lo + hi


def pack(f, most):
    """most: sprites allowed on every line."""
    best = None
    for dx in range(16):
        wide = [x for r in f.px for x, c in enumerate(r) if c != " "]
        shift = dx - min(wide) // 16 * 16
        w = -(-(max(wide) + 1 + shift) // 16) * 16
        if w > f.w:
            continue
        px = [[(r[x - shift] if 0 <= x - shift < f.w else " ") for x in range(w)] for r in f.px]
        choice = arrange(px, w, f.h, most)
        left = {}
        for i, c in enumerate(choice):
            for q, p in leftovers(px, c, i * 16, w).items():
                left.setdefault(q, []).extend(p)
        s = cover(left, w, f.h)
        # too many on a line: what is missed least goes
        harm, s, taken = trim(px, choice, s, f.h, most)
        for x in taken:
            for a, b in x[3]:
                px[b][a] = nearest(px[b][a], choice[b // 16][a // 16])
        lines, lost, key = busy(s, f.h), sum(len(x[3]) for x in taken), (harm, len(s))
        if best is None or key < best[0]:
            best = key, w, px, choice, s, lines, lost
    _, w, px, choice, s, lines, lost = best
    mine = [[(" " if c == " " else c if c in choice[y // 16][x // 16] else DARK_IN[choice[y // 16][x // 16]] if c in DARK else " ")
             for x, c in enumerate(r)] for y, r in enumerate(px)]
    shown = [r[:] for r in mine]
    tiles, names = [bytes(16)], []
    for y in range(0, f.h, 8):
        for x in range(0, w, 8):
            t = tile([mine[b][x:x + 8] for b in range(y, y + 8)], choice[y // 16][x // 16])
            if t not in tiles:
                tiles.append(t)
            names.append(tiles.index(t))
    sprite_tiles, sprites = [], []
    for x, y, q, points in s:
        t = tile([[px[b][a] if (a, b) in points else " " for a in range(x, x + 8)] for b in range(y, y + 8)], q)
        if t not in sprite_tiles:
            sprite_tiles.append(t)
        sprites.append((x, y, sprite_tiles.index(t), PALETTES.index(q)))
        for a, b in points:
            shown[b][a] = px[b][a]
    return Packed(f.name, w // 8, f.h // 8, names, tiles, [PALETTES.index(p) for c in choice for p in c], sprites,
                  sprite_tiles, lines, lost, shown)


def cast():
    """Everybody, so that any hero and any foe fit side by side on one floor. The foes choose
    first; a hero has what they leave on every line."""
    high = 64                                   # heroes
    foes = []
    for d in (*FOES, dragon):
        f = d()
        foes.append(pack(f, [LINE if y < f.h - high else FOE_SHARE for y in range(f.h)]))
    room = [LINE - max(p.lines[y - high + p.h * 8] if y - high + p.h * 8 >= 0 else 0 for p in foes) for y in range(high)]
    return [pack(d(), room) for d in HEROES], foes


# ---------------------------------------------------------------- the ROM
FLOOR = 20                                      # the floor's row; feet end above it
LETTERS = " ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,?!'"
HINT = "Left, right".ljust(18) + "Up, down"       # under the names
STONE = [["wwwwwwww", "wdddwddd", "dddddddd", "ddd dddd", "dddddd d", " d ddd d", "d  d  d ", "        "],
         ["wwwwwwww", "ddddwdwd", "dddddddd", "dddddddd", "dd ddddd", "d ddd dd", " d   d  ", "    d   "]]
HERO_TILE = len(LETTERS) + len(STONE)
FOE_TILE = 256 - 151                            # the dragon needs the most


def data(p, first_tile, first_sprite, column):
    """One figure as assembler: size, place, names, palettes, sprites, tiles."""
    row = FLOOR - p.h
    assert column % 2 == row % 2 == 0
    attributes = [0] * 32                       # rows 4-19 of the screen, 4 x 4 tiles each
    for i, q in enumerate(p.palettes):
        y, x = divmod(i, p.w // 2)
        x, y = x + column // 2, y + row // 2 - 2
        attributes[y // 2 * 8 + x // 2] |= q << (y % 2 * 4 + x % 2 * 2)
    byte = lambda b: "".join("    .byte " + ",".join(f"${v:02X}" for v in b[i:i + 16]) + "\n" for i in range(0, len(b), 16))
    sprites = [v for x, y, t, q in p.sprites for v in (y + row * 8 - 1, first_sprite + t, q, x + column * 8)]
    title = {"dragon": "Red dragon"}.get(p.name, p.name.capitalize())
    head = [p.w, p.h, len(p.tiles) - 1, len(p.sprite_tiles), len(sprites), row >> 3 | 0x20, (row << 5 | column) & 255]
    names = [first_tile + n - 1 if n else 0 for n in p.names]
    text = [LETTERS.index(c) for c in title.ljust(10)]
    return f"{p.name}:\n" + byte(head) + byte(text) + byte(attributes) + byte(names) + byte(sprites) + \
        byte(b"".join(p.tiles[1:])) + byte(b"".join(p.sprite_tiles))


def write(path):
    heroes, foes = cast()
    font, out = load_font(ROOT / "assets/font.txt"), []
    most = max(len(p.sprite_tiles) for p in heroes)
    assert HERO_TILE + max(len(p.tiles) - 1 for p in heroes) <= FOE_TILE
    assert FOE_TILE + max(len(p.tiles) - 1 for p in foes) <= 256
    assert max(len(p.sprites) for p in heroes) + max(len(p.sprites) for p in foes) <= 64
    out.append(f"HEROES = {len(heroes)}\nFOES = {len(foes)}\nHINT_LENGTH = {len(HINT)}\nHERO_TILE = {HERO_TILE}\nFOE_TILE = {FOE_TILE}\n"
               f"FOE_SPRITE = {most}\nSTONE = {len(LETTERS)}\nFLOOR = {FLOOR}\nCOMMON = {HERO_TILE}\n")
    out.append('.segment "RODATA"\nfigures: .addr ' + ", ".join(p.name for p in heroes + foes) + "\n")
    colours = [v for q in PALETTES for v in (0x0F, *(NES[c][0] for c in q))] * 2
    out.append("palette: .byte " + ",".join(f"${v:02X}" for v in colours) + "\n")
    common = b"".join(font[(ord(c) - 32) * 8:(ord(c) - 32) * 8 + 8] + bytes(8) for c in LETTERS) + b"".join(tile(t, "Wwd") for t in STONE)
    out.append("common:\n" + "".join("    .byte " + ",".join(f"${v:02X}" for v in common[i:i + 16]) + "\n" for i in range(0, len(common), 16)))
    out.append("hint: .byte " + ",".join(str(LETTERS.index(c)) for c in HINT) + "\n")
    out += [data(p, HERO_TILE, 0, 2) for p in heroes]
    out += [data(p, FOE_TILE, most, 14 if p.w == 16 else 20) for p in foes]
    path.write_text("".join(out))


def main():
    heroes, foes = cast()
    for p in heroes + foes:
        print(f"{p.name:<9}{p.w}x{p.h}: {len(p.tiles):>3} tiles, {len(p.sprites):>2} sprites ({len(p.sprite_tiles)} tiles), "
              f"most on a line {max(p.lines)}, {p.changed} pixels changed")
    worst = max(a + b for h in heroes for f in foes for a, b in zip(h.lines[::-1], f.lines[::-1]))
    print(f"together: at most {worst} on a line")
    if len(sys.argv) > 1:
        write(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
