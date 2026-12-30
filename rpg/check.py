#!/usr/bin/env python3
"""Reads every line, then plays thousands of games by itself.   python3 rpg/check.py [games]"""
import collections
import random
import re
import sys

import world as W
import people as P
from game import COLS, DRAGON, EVENTS, FORK, PEOPLE, ROWS, TROUBLES, Game, box, everything, fillings, ways

SYMBOLS = set(" abcdefghijklmnopqrstuvwxyzI.,?!'")


class Robot:
    """bold: always the riskiest looking; kind: whatever is special; any: anything."""
    def __init__(self, how, seed):
        self.how, self.rng, self.few, self.rolls = how, random.Random(seed), 9, 0

    def arrive(self, g):
        pass

    def hear(self, line, fixed):
        pass

    def die(self, *_):
        self.rolls += 1

    def choose(self, labels, g):
        if "strike" not in labels and "take the bridge" not in labels:     # a road only splits in two
            self.few = min(self.few, len(labels))
        if self.how == "first":
            return 0
        if self.how == "fights":
            return next((i for i, l in enumerate(labels) if re.match("fight|strike|use the|the last", l)), self.rng.randrange(len(labels)))
        return self.rng.randrange(len(labels))


def lines():
    """Every line with every filling; those of meetings that are too long are never said, but some must be left."""
    raw, full, dropped = set(), set(), set()
    for part, turn, label, who, says, _ in everything():
        raw |= set(says)
        assert len(says) >= 2 or part == "you", (part, turn, label)
        left = collections.Counter()
        for l in says:
            for text, claims in fillings(l, who):
                if who and len(box(text)) > ROWS:
                    dropped.add(text)
                    continue
                full.add(text)
                left[tuple(sorted(claims.items()))] += 1
    for e in (*EVENTS.values(), *TROUBLES.values(), FORK, *DRAGON.values()):
        assert sum(not c.need or c.need[0][0] == "!" for c in e.choices) >= 2, e.name
        for c in e.choices:
            assert len(c.label.replace("{thing}", "dagger")) <= COLS - 1, c.label
            assert bool(c.badly) == bool(c.roll), (e.name, c.label)
    for t in [*W.MEMORIES.values(), *P.MEMORIES.values()] + [" | ".join(p.memory) for p in PEOPLE.values()]:
        raw |= set(ways(t))
        full |= {x for l in ways(t) for x, _ in fillings(l)}
    return raw, full, dropped


def main():
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    raw, full, dropped = lines()
    bad = [l for l in full if set(l) - SYMBOLS or len(box(l)) > ROWS]
    kinds = {(w.name, t, p) for w in PEOPLE.values() for p in w.places for t in TROUBLES if t not in w.never}
    things = sum(len(W.ITEMS) - 1 for _, t, _ in kinds if t == "lost")
    print(f"{len(kinds)} meetings, {len(kinds) + things} with what is lost; {len(dropped)} lines too long, never said")
    print(f"{len(EVENTS)} events, {len(raw)} lines written, {len(full)} once filled in, {sum(map(len, full)) / len(full):.0f} letters each")
    for l in sorted(bad):
        print("  DOES NOT FIT ", len(box(l)), set(l) - SYMBOLS or "", l)

    words = {i: re.compile(rf"\b{i}\b") for i in W.ITEMS}
    special = collections.Counter()
    lies, tales, events, few = collections.Counter(), set(), collections.Counter(), 9
    for how in ("any", "first", "fights"):
        ends, hearts, told, rolls = collections.Counter(), 0, 0, 0
        by = collections.defaultdict(collections.Counter)
        for seed in range(games):
            robot = Robot(how, seed)
            g = Game(robot, seed=seed).play()
            ends[g.end] += 1
            by[g.hero][g.end] += 1
            hearts += max(0, g.hearts)
            told += len(g.said)
            rolls += robot.rolls
            few = min(few, robot.few)
            special.update(kind for kind, on in (("promise", any(m.label[:7] == "promise" for m in g.told)), ("kept", "return" in g.seen),
                                                ("helped", any(m.label == "call for help" for m in g.told))) if on)
            events.update(g.seen)
            tales.add((g.hero, g.lost, g.suspect, g.secret, *(m.line for m in g.told if m.turn == "pick"), g.end))
            before = frozenset()
            for line, items in g.said:              # he may name what you have, or had just now
                lies.update((i, line) for i, w in words.items() if w.search(line) and i not in items | before)
                before = items
        print(f"\n{how:<7} " + "  ".join(f"{e} {n / games:.0%}" for e, n in ends.most_common()) +
              f"   {hearts / games:.1f} hearts left, {told / games:.0f} lines, {rolls / games:.0f} rolls")
        for h in W.HEROES:
            print(f"  {h:<8}" + "  ".join(f"{e} {n / sum(by[h].values()):.0%}" for e, n in by[h].most_common()))
    print(f"\n{len(tales)} different tales in {3 * games} games; at least {few} choices every time")
    print("in " + ", ".join(f"{n / games / 3:.0%} {k}" for k, n in special.items()) + " of the games")
    print("rarest events: " + ", ".join(f"{e} {n}" for e, n in events.most_common()[:-4:-1]))
    for (i, l), n in lies.most_common(12):
        print(f"  NAMES THE {i} YOU DO NOT HAVE, {n} times: {l}")
    sys.exit(bool(bad or lies or few < 3 or (set(EVENTS) | set(TROUBLES) | {'return'}) - set(events)))


if __name__ == "__main__":
    main()
