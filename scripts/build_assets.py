#!/usr/bin/env python3
"""Turn assets/*.txt into the binaries the ROM includes. Standard library only.

  font.bin    96 glyphs, 1 bpp (expanded to 2 bpp while uploading to CHR-RAM)
  art.chr     2 bpp tiles, loaded from tile $80
  screen.nam  960 tiles + 64 attributes
  assets.inc  tile numbers and VRAM addresses shared with the assembly
"""
import sys
from pathlib import Path

ART_BASE = 0x80
BLANK = 0x20                          # the space glyph
PAL_TEXT, PAL_STONE, PAL_MAN, PAL_FIRE = range(4)

BOX = (2, 17, 29, 27)                 # left, top, right, bottom (tiles)
TEXT_X, TEXT_COLS, TEXT_ROWS = 4, 24, (19, 21, 23, 25)
MAN = (13, 10)
TORCHES = ((8, 8), (22, 8))


def lines(path):
    return [l for l in path.read_text().splitlines() if l and not l.startswith(";")]


def load_font(path):
    rows = lines(path)
    assert len(rows) == 96, f"{path}: expected 96 rows, got {len(rows)}"
    out = bytearray()
    for band in range(0, 96, 8):
        cells = [r.split("|") for r in rows[band:band + 8]]
        assert all(len(c) == 8 and all(len(g) == 8 for g in c) for c in cells), f"font band {band // 8}"
        for g in range(8):
            out += bytes(int(cells[y][g].replace(".", "0").replace("#", "1"), 2) for y in range(8))
    return bytes(out)


def load_art(path):
    art, name = {}, None
    for l in lines(path):
        if l[0] == "@":
            name, size, *flags = l[1:].split()
            w, h = map(int, size.split("x"))
            art[name] = (w, h, "mirror" in flags, [])
        else:
            art[name][3].append(l)
    out = {}
    for name, (w, h, mirror, rows) in art.items():
        if mirror:
            rows = [r + r[::-1] for r in rows]
        bad = [i for i, r in enumerate(rows) if len(r) != w]
        assert len(rows) == h and not bad, f"@{name}: {len(rows)} rows, wrong width at {bad}"
        out[name] = [[int(c.replace(".", "0")) for c in r] for r in rows]
    return out


class Tiles:
    def __init__(self):
        self.data = []

    def add(self, px, x, y):
        t = bytes(sum((px[y + r][x + c] >> p & 1) << (7 - c) for c in range(8))
                  for p in (0, 1) for r in range(8))
        if not any(t):
            return BLANK
        if t not in self.data:
            self.data.append(t)
        return ART_BASE + self.data.index(t)

    def block(self, px):
        return [[self.add(px, x, y) for x in range(0, len(px[0]), 8)] for y in range(0, len(px), 8)]


def flip_h(px):
    return [r[::-1] for r in px]


def main(src, out):
    font, art, tiles = load_font(src / "font.txt"), load_art(src / "art.txt"), Tiles()
    nt = [[BLANK] * 32 for _ in range(30)]
    pal = [[PAL_TEXT] * 16 for _ in range(15)]

    def put(block, x, y):
        for j, row in enumerate(block):
            nt[y + j][x:x + len(row)] = row

    # Wall with a few fallen bricks; torchlight is just the fire palette on nearby stones.
    brick = tiles.block(art["brick"])
    holes = {(0, 1), (1, 4), (3, 1), (5, 3), (10, 1), (13, 5), (14, 2), (15, 6), (2, 7), (9, 1)}
    for cy in range(1, 8):
        for cx in range(16):
            pal[cy][cx] = PAL_STONE
            alcove = 6 <= cx <= 9 and cy >= 3 or cx in (7, 8) and cy == 2
            if alcove:
                pal[cy][cx] = PAL_MAN
            elif (cx, cy) not in holes:
                put(brick, cx * 2, cy * 2)
    flame = tiles.block(art["flame"])
    flame_alt = tiles.block(flip_h(art["flame"]))
    for (x, y), f in zip(TORCHES, (flame, flame_alt)):
        put(f, x, y)
        put(tiles.block(art["torch"]), x, y + 2)
        cx, cy = x // 2, y // 2
        for dx, dy in ((0, -1), (-1, 0), (0, 0), (1, 0), (-1, 1), (0, 1), (1, 1), (0, 2)):
            pal[cy + dy][cx + dx] = PAL_FIRE
    put(tiles.block(art["oldman"]), *MAN)
    eyes = [(MAN[0] + dx, MAN[1] + 3) for dx in (1, 4)]
    eyes_open = [nt[y][x] for x, y in eyes]
    shut = art["eye_closed"]
    eyes_shut = [tiles.add(shut, 0, 0), tiles.add(flip_h(shut), 0, 0)]

    # Dialogue frame: one corner and two edges, reflected.
    l, t, r, b = BOX
    corner, eh, ev = art["corner"], art["edge_h"], art["edge_v"]
    for x in range(l + 1, r):
        nt[t][x], nt[b][x] = tiles.add(eh, 0, 0), tiles.add(eh[::-1], 0, 0)
    for y in range(t + 1, b):
        nt[y][l], nt[y][r] = tiles.add(ev, 0, 0), tiles.add(flip_h(ev), 0, 0)
    nt[t][l], nt[t][r] = tiles.add(corner, 0, 0), tiles.add(flip_h(corner), 0, 0)
    nt[b][l], nt[b][r] = tiles.add(corner[::-1], 0, 0), tiles.add(flip_h(corner[::-1]), 0, 0)

    assert len(tiles.data) <= 128, "too many art tiles"
    attrs = bytes(sum((pal[y + j][x + i] if y + j < 15 else 0) << (2 * i + 4 * j)
                      for j in (0, 1) for i in (0, 1))
                  for y in range(0, 16, 2) for x in range(0, 16, 2))

    def addr(x, y):
        return 0x2000 + y * 32 + x

    const = {
        "ART_TILES": len(tiles.data),
        "TEXT_COLS": TEXT_COLS,
        "TEXT_END": TEXT_X + TEXT_COLS,
        **{f"LINE{i}": addr(TEXT_X, y) for i, y in enumerate(TEXT_ROWS)},
        "ARROW_AT": addr(TEXT_X + TEXT_COLS - 1, b - 1),
        **{f"EYE{i}_AT": addr(x, y) for i, (x, y) in enumerate(eyes)},
        **{f"EYE_OPEN{i}": v for i, v in enumerate(eyes_open)},
        **{f"EYE_SHUT{i}": v for i, v in enumerate(eyes_shut)},
        **{f"TORCH{i}_AT": addr(x, y) for i, (x, y) in enumerate(TORCHES)},
        **{f"FLAME_A{i}": v for i, v in enumerate(sum(flame, []))},
        **{f"FLAME_B{i}": v for i, v in enumerate(sum(flame_alt, []))},
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "font.bin").write_bytes(font)
    (out / "art.chr").write_bytes(b"".join(tiles.data))
    (out / "screen.nam").write_bytes(bytes(sum(nt, [])) + attrs)
    (out / "assets.inc").write_text("; generated by scripts/build_assets.py\n" +
                                    "".join(f"{k:<10} = ${v:02X}\n" for k, v in const.items()))
    print(f"assets: {len(tiles.data)} art tiles")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
