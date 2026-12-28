#!/usr/bin/env python3
"""The page to play on: the same ROM as build/, and an emulator that gets every reply right.
Needs node.   python3 tests/web.py [games]"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from run import BUILD, ROM, ROOT, capitals, pages, replay, symbols


def play(seed):
    p = subprocess.run(["node", ROOT / "tests/web.mjs", BUILD / "symbols.json", str(seed)], capture_output=True, text=True)
    if p.returncode:
        sys.exit(p.stderr[-2000:])
    log, screens = p.stdout.splitlines(), []
    for l in log:
        if l.startswith("SCREEN "):
            screens.append((l[7:], []))
        elif l.startswith("TEXT "):
            screens[-1][1].append(l[5:].rstrip())
    return log, screens


def main():
    assert (ROOT / "docs/oldman.nes").read_bytes() == ROM.read_bytes(), "docs/oldman.nes is not the ROM in build/"
    (BUILD / "symbols.json").write_text(json.dumps(symbols()))
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    with ThreadPoolExecutor(4) as pool:
        for log, screens in pool.map(play, range(games)):
            talk = replay(log)
            shown = [s for n, s in screens if n.startswith("reply")]
            assert shown == [p for _, _, text in talk for p in pages(text)], "the screen differs from the reference"
            assert [c[4] for c, _, _ in talk] == list("1111123") and screens[-1][0] == "outro", "the story did not end"
            assert screens[1][1][2].endswith("All here."), screens[1]
            speed = next(re.findall(r"\d+", l) for l in log if l.startswith("SPEED"))
            print(f"game     {talk[0][0][:4]}  {len(talk)} replies equal to the reference, {speed[0]} cycles a letter; he ends with: {capitals(talk[-1][2])}")


if __name__ == "__main__":
    main()
