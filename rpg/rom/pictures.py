#!/usr/bin/env python3
"""Every picture of the second tale as bytes, for scene.s: build/rpg/pictures.bin (whole banks)
and pictures.inc (numbers, and where each picture lies).

    python3 rpg/rom/pictures.py OUT        writes both
    python3 rpg/rom/pictures.py OUT SHOW   and a PNG of every scene, as the NES must show it

The screen has 256 background tiles, and nothing can be swapped while the network thinks. First
the `common` ones, always there: letters, the box, hearts. Then a backdrop, the hero, and who or
what stands across from him.

A figure: width, height, tiles, sprite tiles, bytes of sprites, column; tile numbers (0 black,
$FF: the backdrop shows); palettes for each 16 x 16 ($FF: the backdrop's); sprites; tiles.
A backdrop: how many tiles; rows 2-16 of the screen, 32 bytes of palettes; tiles.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "rpg"), str(ROOT / "scripts")]

import people as P  # noqa: E402
import places  # noqa: E402
import title  # noqa: E402
from build_assets import BOX, flip_h, load_art, load_font  # noqa: E402
from draw import NES, PALETTES, RGB, Figure, png  # noqa: E402
from game import PEOPLE  # noqa: E402
from pack import LINE, Packed, busy, cast, pack, tile  # noqa: E402
from people_art import TALKERS  # noqa: E402
from tale import Speller  # noqa: E402

BANK = 0x4000
ROWS = range(2, 17)                     # of the screen: what a backdrop covers
FEET = 16                               # the floor's row
HERO_AT, ALONE_AT = 2, 12               # columns
HUD_ROW = 2
TITLE_LINES = {"T_PRESS": "Press Start", "T_MUSIC_ON": "Select   Music on ", "T_MUSIC_OFF": "Select   Music off"}
TITLE_CAST = (("fighter", 4), ("dragon", 14))
# One character each in the program's own lines: see `glyphs`.
SIGNS = {"HEART": "#", "LOST_HEART": "$", "COIN": "%", "ARROW": "~"}
SHAPES = {      # s light, t gold, k brown; R light, r red, m dark: the palettes of the figures
    "#": ("Rrm", " rr rr  |rRrrrrr |rrrrrrr |rrrrrrr | rrrrr  |  rrr   |   r    |        "),
    "$": ("Rrm", " mm mm  |m  m  m |m     m |m     m | m   m  |  m m   |   m    |        "),
    "%": ("stk", "  ttt   | tsttt  |tsttttt |tsttttt |tsttttt | ttttt  |  ttt   |        "),
}
# The old man of the first game keeps his colours: hat, face, and a white that he does not use.
TELLER = (0x03, 0x26, 0x30)

# Where something other than somebody stands across from the hero; and another backdrop, if the place has the wrong one.
EVENTS = {"ashes": ("ashes", ""), "broken bridge": ("broken", "gorge"), "dark mine": ("mouth", "fork"), "chapel door": ("door", "fork"),
          "suspect": ("suspect", ""), "pit": ("pit", ""), "tower door": ("gate", "fork"), "last fire": ("fire", ""), "fork": ("sign", ""),
          "fire": ("dragon", ""), "word": ("dragon", ""), "end": ("dragon", "")}


def letters():
    """Every character that can come up."""
    first = {c for c in Speller().allowed("") if c.isalpha()}
    return "".join(sorted({c.upper() for c in first})) + "abcdefghijklmnopqrstuvwxyz0123456789.,?!'>"


def common():
    """The tiles that are always there, a table from ASCII to tile, and the box."""
    font, tiles, glyph = load_font(ROOT / "assets/font.txt"), [bytes(16)], {}

    def add(t):
        if t not in tiles:
            tiles.append(t)
        return tiles.index(t)
    at = lambda n: font[(n - 32) * 8:(n - 32) * 8 + 8] + bytes(8)
    for c in letters():
        glyph[c] = add(at(ord(c)))
    glyph["~"] = add(at(0x7F))
    for c, (palette, rows) in SHAPES.items():
        glyph[c] = add(tile([r.replace("|", "") for r in rows.split("|")], palette))
    art = load_art(ROOT / "assets/art.txt")
    bits = lambda px: bytes(sum((r[c] >> p & 1) << 7 - c for c in range(8)) for p in (0, 1) for r in px)
    corner, across, down = art["corner"], art["edge_h"], art["edge_v"]
    nt = [[0] * 32 for _ in range(30)]
    l, top, r, b = BOX
    for x in range(l + 1, r):
        nt[top][x], nt[b][x] = add(bits(across)), add(bits(across[::-1]))
    for y in range(top + 1, b):
        nt[y][l], nt[y][r] = add(bits(down)), add(bits(flip_h(down)))
    nt[top][l], nt[top][r] = add(bits(corner)), add(bits(flip_h(corner)))
    nt[b][l], nt[b][r] = add(bits(corner[::-1])), add(bits(flip_h(corner[::-1])))
    return tiles, glyph, bytes(sum(nt, [])) + bytes(64)


def flat(f):
    """Background only, on the grid as it was drawn."""
    choice, _ = places.one_palette(f)
    tiles, names = [bytes(16)], []
    for y in range(0, f.h, 8):
        for x in range(0, f.w, 8):
            t = tile([f.px[b][x:x + 8] for b in range(y, y + 8)], choice[y // 16 * (f.w // 16) + x // 16])
            if t not in tiles:
                tiles.append(t)
            names.append(tiles.index(t))
    return Packed(f.name, f.w // 8, f.h // 8, names, tiles, [PALETTES.index(q) for q in choice], [], [], [0] * f.h, 0, f.px)


def lift(p, room, high):
    """Turns background tiles into sprites until `room` are left: up where no hero reaches."""
    while len(p.tiles) - 1 > room:
        def cost(i):
            y = i // p.w * 8
            return max(p.lines[y:y + 8])
        once = [i for i, n in enumerate(p.names) if n and p.names.count(n) == 1 and (i // p.w + 1) * 8 <= p.h * 8 - high]
        i = min(once, key=cost)
        assert cost(i) < LINE, "too many sprites on a line"
        n = p.names[i]
        y, x = divmod(i, p.w)
        p.sprites.append((x * 8, y * 8, len(p.sprite_tiles), p.palettes[y // 2 * (p.w // 2) + x // 2]))
        p.sprite_tiles.append(p.tiles.pop(n))
        p.names = [0 if m == n else m - (m > n) for m in p.names]
        p.lines = busy(p.sprites, p.h * 8)


def everything():
    heroes, foes = cast()
    lines = [max(h.lines[y] for h in heroes) for y in range(64)]
    talkers = [pack(d(), [LINE - n for n in lines]) for d in TALKERS]
    things = [flat(d()) for d in places.THINGS]
    tiles, glyph, box = common()
    figures = {p.name: p for p in (*heroes, *foes, *talkers, *things)}
    backdrops = {}
    for name, d in places.BACKDROPS.items():
        f = d()
        f.px = f.px[:120] + [[" "] * f.w for _ in range(8)]      # whole 16 x 16 to the end
        f.h = 128
        backdrops[name] = flat(f)
    most = max(len(h.tiles) - 1 for h in heroes)
    lift(figures["dragon"], 256 - len(tiles) - (len(backdrops["top"].tiles) - 1) - most, 64)
    check(tiles, heroes, figures, backdrops)
    return tiles, glyph, box, figures, backdrops


def scenes():
    """(backdrop, who or what) for all that can be seen beside a hero."""
    out = {(p, w) for w, one in PEOPLE.items() for p in one.places}
    from game import DRAGON, EVENTS as ALL, FORK
    for e in (*ALL.values(), FORK, *DRAGON.values()):
        thing, other = EVENTS[e.name]
        out |= {(other or p, thing) for p in e.places}
    return sorted(out)


def check(tiles, heroes, figures, backdrops):
    worst = 0
    for back, who in scenes():
        for h in heroes:
            a, b = figures[who], backdrops[back]
            n = len(tiles) + sum(len(p.tiles) - 1 for p in (h, a, b))
            assert n <= 256, f"{h.name} and {who}, {back}: {n} tiles"
            assert len(h.sprites) + len(a.sprites) <= 64, f"{h.name} and {who}: too many sprites"
            assert max(x + y for x, y in zip(h.lines[::-1], a.lines[::-1])) <= LINE, f"{h.name} and {who}: too many on a line"
            worst = max(worst, n)
    assert len(tiles) + sum(len(h.tiles) - 1 for h in heroes) + 1 <= 256
    print(f"pictures: {len(figures)} figures, {len(backdrops)} backdrops, {len(tiles)} common tiles, {worst} in the fullest scene")


def column(p):
    return 12 if p.name == "teller" else max(14, 20 if p.w <= 10 else 30 - p.w) + 2 * (p.name == "fire")


def empty(p):
    """The 16 x 16 blocks with nothing of the figure in the background."""
    n = p.w // 2
    return [not any(p.names[(i // n * 2 + b) * p.w + i % n * 2 + a] for a in (0, 1) for b in (0, 1)) for i in range(len(p.palettes))]


def figure_bytes(p):
    none = empty(p)
    names = [0xFF if none[i // p.w // 2 * (p.w // 2) + i % p.w // 2] else n for i, n in enumerate(p.names)]
    palettes = [0xFF if e else q for e, q in zip(none, p.palettes)]
    assert max(names) == 0xFF or max(names) < 0xFF
    return bytes([p.w, p.h, len(p.tiles) - 1, len(p.sprite_tiles), 4 * len(p.sprites), column(p), *names, *palettes]) + \
        bytes(v for x, y, t, q in p.sprites for v in (y, t, q, x)) + b"".join(p.tiles[1:]) + b"".join(p.sprite_tiles)


def colours(p):
    """Palettes of rows 0-15, four 16 x 16 to a byte; the hearts are red."""
    out = [0] * 32
    grid = [[0] * 16 for _ in range(8)]
    for i, q in enumerate(p.palettes[:16 * 7]):
        grid[i // 16 + 1][i % 16] = q
    for x in range(1, 5):
        grid[1][x] = PALETTES.index("Rrm")
    for y in range(8):
        for x in range(16):
            out[y // 2 * 8 + x // 2] |= grid[y][x] << (y % 2 * 4 + x % 2 * 2)
    return out


def backdrop_bytes(p, base):
    names = [n + base - 1 if n else 0 for n in p.names[:32 * len(ROWS)]]
    assert not any(p.names[:64]), f"{p.name}: something in the rows of hearts and names"
    return bytes([len(p.tiles) - 1, *names, *colours(p)]) + b"".join(p.tiles[1:])


def screen(figures, backdrops, back, *who):
    """Rows 2-16 as colours, dot by dot. who: (name, column)."""
    px = [r[:] for r in backdrops[back].shown[:120]]
    for name, x0 in who:
        p = figures[name]
        top, n = (FEET - ROWS[0] - p.h) * 8, p.w // 2
        for i, none in enumerate(empty(p)):
            for y in range(16):
                for x in range(16):
                    a, b = i % n * 16 + x, i // n * 16 + y
                    if not none or p.shown[b][a] != " ":
                        px[top + b][x0 * 8 + a] = p.shown[b][a]
    return px


def title_screen(glyph, tiles, figures):
    """The title has the whole screen, and all tiles but the letters of its two lines, which are
    where they always are. Returns its bytes and its dots."""
    f = title.picture()
    base, floor = flat(f), title.FLOOR_Y // 8
    slots = [None] * 256
    for c in {c for line in TITLE_LINES.values() for c in line if c != " "}:
        slots[glyph[c]] = tiles[glyph[c]]
    slots[0] = bytes(16)

    def slot(t):
        if t not in slots:
            slots[slots.index(None)] = t
        return slots.index(t)
    names, colour = [slot(base.tiles[n]) for n in base.names], [[0] * 16 for _ in range(16)]
    sprites, patterns, px = [], [], [r[:] for r in f.px]
    for name, x0 in TITLE_CAST:
        p = figures[name]
        y0 = floor - p.h
        for i, n in enumerate(p.names):
            names[(y0 + i // p.w) * 32 + x0 + i % p.w] = slot(p.tiles[n])
        for i, q in enumerate(p.palettes):
            colour[y0 // 2 + i // (p.w // 2)][x0 // 2 + i % (p.w // 2)] = q
        sprites += [v for x, y, t, q in p.sprites for v in (y0 * 8 + y - 1, len(patterns) + t, q, x0 * 8 + x)]
        patterns += p.sprite_tiles
        for y, r in enumerate(p.shown):
            px[y0 * 8 + y][x0 * 8:(x0 + p.w) * 8] = r
    last = max(i for i, t in enumerate(slots) if t)
    assert last < 255 and len(sprites) <= 256
    attributes = bytes(sum(colour[y * 2 + b][x * 2 + a] << (b * 4 + a * 2) for a in (0, 1) for b in (0, 1)) for y in range(8) for x in range(8))
    return bytes([last + 1, len(patterns)]) + b"".join(t or bytes(16) for t in slots[:last + 1]) + bytes(names) + attributes + \
        b"".join(patterns) + bytes(sprites).ljust(256, b"\xff"), px


def main(out, show=None):
    tiles, glyph, box, figures, backdrops = everything()

    data = {"boot": bytes([len(tiles)]) + b"".join(tiles) + box, **{n: figure_bytes(p) for n, p in figures.items()},
            "title": title_screen(glyph, tiles, figures)[0],
            **{f"back_{n}": backdrop_bytes(p, len(tiles)) for n, p in backdrops.items()}}
    names = list(data)
    banks, at = [], {}
    for n in sorted(names, key=lambda n: -len(data[n])):
        for i, b in enumerate(banks):
            if len(b) + len(data[n]) <= BANK:
                break
        else:
            i = len(banks)
            banks.append(b"")
        at[n] = i, 0x8000 + len(banks[i])
        banks[i] += data[n]
    out.mkdir(parents=True, exist_ok=True)
    (out / "pictures.bin").write_bytes(b"".join(b.ljust(BANK, b"\xff") for b in banks))
    row = lambda name, values: f"{name}: .byte " + ",".join(map(str, values)) + "\n"
    (out / "pictures.inc").write_text("; generated by rpg/rom/pictures.py\n" + "".join(f"PIC_{n.upper():<16} = {i}\n" for i, n in enumerate(names)) +
                                      f"COMMON     = {len(tiles)}\nPIC_BANKS  = {len(banks)}\nHERO_AT    = {HERO_AT}\nALONE_AT   = {ALONE_AT}\n" +
                                      "".join(f"{k:<10} = '{c}'\n" for k, c in SIGNS.items()))
    normal = [v for q in PALETTES for v in (0x0F, *(NES[c][0] for c in q))]
    (out / "picture_tables.inc").write_text("; generated by rpg/rom/pictures.py\n" +
        row("picture_bank", (at[n][0] for n in names)) + row("picture_lo", (at[n][1] & 255 for n in names)) + row("picture_hi", (at[n][1] >> 8 for n in names)) +
        row("glyphs", (glyph.get(chr(c), 0) for c in range(32, 128))) + row("palettes", normal + normal[:12] + [0x0F, *TELLER]))
    print(f"          {sum(map(len, data.values()))} bytes in {len(banks)} banks")
    if show:
        show.mkdir(parents=True, exist_ok=True)
        rows = []
        for i, (back, who) in enumerate([("tavern", "teller"), ("tavern", ""), *scenes()]):
            hero = list(figures)[i % 4]
            cast_ = [("teller", 12)] if who == "teller" else [(hero, ALONE_AT)] if not who else [(hero, HERO_AT), (who, column(figures[who]))]
            f = Figure("", 256, 120)
            f.px = screen(figures, backdrops, back, *cast_)
            rows.append(f)
        n = 4
        sheet = Figure("", 264 * n, 128 * -(-len(rows) // n))
        for i, f in enumerate(rows):
            places.paste(sheet, f, i % n * 264, i // n * 128)
        png(show / "scenes.png", [sheet], 1, gap=4)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
