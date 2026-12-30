#!/usr/bin/env python3
"""The rules alone, in many games: a parrot sits in the network's chair (parrot.s). Everything
on the screen is compared as in test_tale.py, and every card and letter the network would get.

    make -C rpg test-rules             forty games, in less than a minute
    python3 rpg/rom/test_rules.py 400  four hundred; 400 8: other ones
"""
import collections
import sys
from concurrent.futures import ThreadPoolExecutor

import test_tale as T
from play import Teller
from tale import BLANKS, CARDS, END, LETTER, SYMBOLS, code, everywhere, mind, said

AT_ONCE, EACH = 10, 5           # emulators; games in a row


class Parrot(Teller):
    def __init__(self, mirror, dealer):
        self.mirror, self.dealer, self.most, self.moments = mirror, dealer, 0, []

    def hear(self, m):
        self.mirror.flush()
        cards, heard = self.mirror.next("KNOWS")
        want = sorted(CARDS.index(c) for c in mind(m))
        assert sorted(cards) == want, f"{m.part} {m.turn}: cards {[CARDS[c] for c in sorted(cards)]}, not {[CARDS[c] for c in want]}"
        assert list(heard) == [SYMBOLS.index(c) for c in code(m.label)], f"{m.part} {m.turn}: heard {list(heard)}, not {m.label}"
        self.most = max(self.most, len(cards))
        self.moments.append((m.part, m.turn, m.label))

    def say(self, m):
        self.hear(m)
        return said(m, " " + list(BLANKS.values())[self.dealer.below(len(BLANKS))] + ".").replace("qqq", "something")

    def pick(self, m):
        self.hear(m)
        return max(m.lines, key=lambda l: self.dealer.randrange())


def compare(log):
    """All games of one emulator, one after the other."""
    dealer = T.Dealer()
    mirror = T.Mirror(log, dealer)
    parrot, ends = Parrot(mirror, dealer), []
    try:
        for _ in range(EACH):
            ends.append(T.same_game(mirror, dealer, parrot).end)
    except (AssertionError, StopIteration) as wrong:
        return parrot, ends, mirror.songs, f"game {len(ends) + 1}: {wrong}"
    return parrot, ends, mirror.songs, ""


def main():
    runs = max(1, (int(sys.argv[1]) if len(sys.argv) > 1 else 40) // EACH)
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    T.emulate("first", "rules", 0)                      # alone: Mesen unpacks its libraries when it first starts
    with ThreadPoolExecutor(AT_ONCE) as pool:
        logs = list(pool.map(lambda s: T.emulate(s, "rules", EACH), range(start, start + runs)))
    pages = collections.Counter()
    moments, ends, songs, wrong, most = collections.Counter(), collections.Counter(), collections.Counter(), [], 0
    for seed, (log, extra) in enumerate(logs, start):
        parrot, e, heard, w = compare(log)
        moments.update(parrot.moments)
        ends.update(e)
        songs.update(heard)
        wrong += T.wrong_songs(extra["HEARS"], pages)
        most = max(most, parrot.most)
        wrong += [f"run {seed}, {w}"] * bool(w)
    print("\n".join(wrong) or f"rules    {sum(ends.values())} games, every screen, die, card and letter equal; ends: " + ", ".join(f"{k} {n}" for k, n in ends.most_common()))
    print("music    every menu has the song of its place, or of the fight: " + ", ".join(f"{k} {n}" for k, n in songs.most_common()))
    print("         pages: " + ", ".join(f"{p}/{s} {n}" for (p, s), n in sorted(pages.items())))
    scenes, bad = T.wrong_dots(T.BUILD / "games" / f"rules-{s}" for s in range(start, start + runs))
    wrong += bad
    missing = {(b, w) for b, w in T.pictures.scenes()} - {(b, w) for b, w, _ in scenes}
    print("\n".join(bad) or f"pictures {len(scenes)} different ones, every dot right; never seen: {sorted(missing) or 'none'}")
    turns = {(e.name, t, c.label) for e, c in everywhere() for t in (("well", "badly") if c.roll else ("well",))}
    done = turns & set(moments)
    print(f"covered  {len(done)} of {len(turns)} ways a choice can turn out; up to {most} cards at once")
    if turns - done:
        print("not met  " + "; ".join(f"{p}: {l} ({t})" for p, t, l in sorted(turns - done)))
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
