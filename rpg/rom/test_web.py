#!/usr/bin/env python3
"""The page to play on: the same ROM as in build/, and an emulator that shows every word and every
dot of whole games as they should be. Needs node.   python3 rpg/rom/test_web.py [games] [first]"""
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import test_tale as T

DOCS = T.BUILD.parent.parent / "docs"


def attempt(seed):
    out = T.BUILD / "games" / f"web-{seed}"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.dots"):
        old.unlink()
    values = {**T.symbols("tale"), "OUT": str(out), "ITEMS": len(T.ITEMS), "PEOPLE": len(T.WHO), "TOP": T.number("BACK_TOP")}
    (out / "values.json").write_text(json.dumps(values))
    p = subprocess.run(["node", DOCS.parent / "rpg/rom/web.mjs", out / "values.json", str(seed)], capture_output=True, text=True)
    if p.returncode:
        return f"game {seed}: {p.stderr[-1500:]}"
    log, extra = T.parse(p.stdout.splitlines())
    dealer = T.Dealer()
    mirror = T.Mirror(log, dealer)
    try:
        g = T.same_game(mirror, dealer, T.play.Teller(rng=dealer))
        mirror.next("MENU")
    except (AssertionError, StopIteration) as wrong:
        return f"game {seed}: {wrong}"
    wrong = T.wrong_songs(extra["HEARS"], T.collections.Counter())
    if wrong:
        return f"game {seed}: {wrong}"
    frames, cycles, letters, loudest = extra["MACHINE"][0].split()
    if float(loudest) > 1.9:                        # the page plays it at half of this
        return f"game {seed}: too loud, {loudest}"
    return True, f"game {seed:<4}{g.hero:<9}{g.end:<8}{mirror.at} pages, menus and dice, all equal; {cycles} cycles a letter; loudest {loudest}"


def main():
    count, first = [*map(int, sys.argv[1:]), *(4, 0)[len(sys.argv) - 1:]]
    assert (DOCS / "tale.nes").read_bytes() == (T.BUILD / "tale.nes").read_bytes(), "docs/tale.nes is not the ROM in build/rpg/: make -C rpg web"
    with ProcessPoolExecutor(6) as pool:
        games = list(pool.map(attempt, range(first, first + count)))
    for g in games:
        print(g if isinstance(g, str) else g[1])
    seen, wrong = T.wrong_dots(T.BUILD / "games" / f"web-{s}" for s in range(first, first + count))
    print("\n".join(wrong) or f"pictures {len(seen)} different ones, every dot right")
    sys.exit(bool(wrong) or any(isinstance(g, str) for g in games))


if __name__ == "__main__":
    main()
