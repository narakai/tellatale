#!/usr/bin/env python3
"""The second tale, told by the network.   python3 rpg/play.py [--hero elf] [--seed 7]

The rules are those of game.py. What the old man says, and who and what you meet next, comes from
the network: plain integers and the standard library, the same sums the 6502 will do.
"""
import argparse
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scripts")]

import world as W  # noqa: E402
from game import Game, Person  # noqa: E402
from oldman import OldMan, noise_table  # noqa: E402
from tale import END, LETTER, Speller, code, mind, said  # noqa: E402

WORDS, PICKS, MARGIN = 0.35, 0.6, 0.8       # how freely he speaks and picks; how far behind a letter may be
LONGEST = 110


class Teller:
    def __init__(self, path=HERE / "teller.json", rng=random):
        import json
        self.net, self.rng, self.speller = OldMan(path, WORDS), rng, Speller()
        scale = json.loads(Path(path).read_text())["score_scale"]
        self.wide, self.margin = noise_table(scale, PICKS), MARGIN / scale

    def hear(self, m):
        """Every turn starts with an empty head: the cards say all he needs to know."""
        self.net.reset()
        self.net.listen(mind(m))
        for c in code(m.label) + END:
            self.net.feed(c)
        self.net.think()

    def say(self, m):
        self.hear(m)
        out, symbols = "", self.net.symbols
        while len(out) < LONGEST:
            may = self.speller.allowed(out)
            scores = {c: s for c, s in zip(symbols, self.net.scores()) if c in may}
            least = max(scores.values()) - self.margin
            c = max((c for c in scores if scores[c] >= least), key=lambda c: scores[c] + self.rng.choice(self.net.noise))
            if c == "\n":
                break
            self.net.feed(c)
            out += c
        return said(m, out).replace("qqq", "something")

    def pick(self, m):
        self.hear(m)
        scores = dict(zip(self.net.symbols, self.net.scores()))
        return max(m.lines, key=lambda l: scores[LETTER[m.part][l]] + self.rng.choice(self.wide))


class Told(Game):
    """The game, with the network in the old man's chair."""

    def __init__(self, player, hero=None, seed=None, teller=None):
        super().__init__(player, hero, seed)
        self.network = teller or Teller(rng=random.Random(seed))

    def teller(self, m):
        return self.network.say(m)

    def picker(self, m, weights):
        return self.network.pick(m)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--hero", choices=W.HEROES)
    p.add_argument("--seed", type=int)
    a = p.parse_args()
    hero = a.hero
    try:
        if not hero:
            for i, h in enumerate(W.HEROES, 1):
                print(f"   {i} {h}")
            answer = input("   who are you? > ").strip()
            hero = list(W.HEROES)[int(answer) - 1] if answer in ("1", "2", "3", "4") else None
        Told(Person(), hero, a.seed).play()
    except (EOFError, KeyboardInterrupt):
        print()


if __name__ == "__main__":
    main()
