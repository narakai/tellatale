#!/usr/bin/env python3
"""Every pair on an emulated NES must be, dot for dot, the picture that pack.py promised."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from mesen import mesen  # noqa: E402
from pack import FLOOR, cast  # noqa: E402

OUT = ROOT / "build/shots/figures"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    table = (ROOT / "build/figures.dbg").read_text()
    at = {n: str(int(re.search(rf'^sym\t.*?name="{n}".*?val=0x([0-9A-F]+)', table, re.M)[1], 16)) for n in ("hero", "foe")}
    at["OUT"] = str(OUT)
    script = OUT / "figures.lua"
    script.write_text(re.sub(r"@(\w+)@", lambda m: at[m[1]], (ROOT / "rpg/figures.lua").read_text()))
    log = mesen(ROOT / "build/figures.nes", script)
    worst, bad = map(int, re.search(r"RESULT (\d+) (\d+)", log).groups())
    back = "BACK 0 0" in log

    heroes, foes = cast()
    colours, wrong = {}, 0
    for i, h in enumerate(heroes):
        for j, f in enumerate(foes):
            screen = (OUT / f"{i}{j}.txt").read_text().split()
            assert len(screen) == 256 * 240, len(screen)
            for p, column in ((h, 2), (f, 14 if f.w == 16 else 20)):
                top = (FLOOR - p.h) * 8
                for y, row in enumerate(p.shown):
                    for x, c in enumerate(row):
                        got = screen[(top + y) * 256 + column * 8 + x]
                        wrong += colours.setdefault(c, got) != got
    assert len(set(colours.values())) == len(colours), colours
    print(f"{len(heroes) * len(foes)} pairs: {wrong} wrong dots; at most {worst} sprites on a line; "
          f"{bad} writes outside vblank; round trip {'ok' if back else 'FAILED'}")
    sys.exit(bool(wrong or bad or worst > 8 or not back))


if __name__ == "__main__":
    main()
