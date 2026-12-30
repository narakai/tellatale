"""Slips in games as they are really played, unseen meetings included.   .venv/bin/python rpg/lab/real.py RUN [GAMES]
Run from the root of the repository."""
import sys; sys.path.insert(0, "rpg")
from learn import *; from exam import Judge; from check import Robot; from game import Game
from tale import UNSEEN
import collections, random
name, games = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 400
J = Judge(); told = []; new = {}
for i in range(games):
    g = Game(Robot("any", 50000 + i), seed=50000 + i); who = []
    keep = g.tell
    def tell(*a, **k):
        r = keep(*a, **k); who.append(g.who); return r
    g.tell = tell; g.play(); told.append(g.told)
    for m, w in zip(g.told, who + [""] * len(g.told)):
        new[id(m)] = (w, m.part) in UNSEEN
said_ = teller(name, 1, margin=0.8)(told)
n, bad, kinds, clean, clean_seen, met, lines = collections.Counter(), collections.Counter(), collections.Counter(), 0, 0, 0, collections.Counter()
for g, x in zip(told, said_):
    w = u = 0
    for m, t in zip(g, x):
        if m.turn == "pick": continue
        k = J(m, t) - {"new", "loose"}; z = new[id(m)]
        n[z] += 1; bad[z] += bool(k); w += bool(k); u += z
        if k: kinds.update((z, a) for a in k); lines[z, m.part, tuple(sorted(k)), t] += 1
    clean += not w; met += bool(u)
    if not u: clean_seen += not w
print(f"{name}: {games} games, clean {clean / games:.0%}; {met} met an unseen pair; of the others clean {clean_seen / max(1, games - met):.0%}")
print("  taught turns wrong %.2f%% of %d; unseen turns wrong %.2f%% of %d" % (100 * bad[False] / n[False], n[False], 100 * bad[True] / max(1, n[True]), n[True]), dict(kinds))
for (z, *r), c in lines.most_common(9): print("  ", c, "unseen" if z else "taught", *r)
