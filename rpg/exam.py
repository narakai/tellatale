#!/usr/bin/env python3
"""The exam for the teller of the second tale.   python3 rpg/exam.py

Three papers, the same for every candidate, with games the corpus is never made from:
  every turn    each of the turns that can happen, several times, everything else at random
  whole tales   games from the first line to the last; one slip in 30 turns spoils a tale
  new meetings  somebody in a trouble the network has never seen him in

A candidate is a function: (games) -> what it says at every turn of every game, where a game is
a list of moments. Run alone, this file examines itself: somebody who tells everything right
must pass, and eight who each make one kind of mistake must be caught at it.
"""
import collections
import random
import re
import sys
import zlib
from difflib import SequenceMatcher
from itertools import product

import world as W
from game import PEOPLE, ROWS, Game, box, everything, fillings, ways
import people as P
from tale import UNSEEN, WITHHELD, Seen, beats, drill, play

SEED = 0x7A1E5                  # the corpus uses small seeds
GOALS = {                       # share of the turns, and whether more or less is better
    "right": (.95, "what he says belongs here, word for word or nearly"),
    "dice": (-.01, "tells the other outcome, or another choice"),
    "item": (-.01, "names a thing you do not have"),
    "fact": (-.01, "another lost thing, suspect, hero or secret"),
    "who": (-.01, "somebody else, or he for she"),
    "memory": (-.01, "remembers what you did not do"),
    "elsewhere": (-.01, "a line from another place"),
    "muddle": (-.03, "no line at all"),
    "made-up word": (-.02, "a word that does not exist"),
    "too long": (-.005, "does not fit the box"),
}
WORDS = re.compile(r"[a-zI']+")


def papers(quick=1):
    rng = random.Random(SEED)
    want = collections.Counter({b: 8 // quick for b in beats()})
    single = []
    for tries in range(40000):
        if not want:
            break
        g = play(rng, Seen)[:4] if tries < 8 * len(W.HEROES) else drill(rng, Seen)      # the opening is only in whole games
        if any(want[m.part, m.turn, m.label] > 0 for m in g):
            want.subtract((m.part, m.turn, m.label) for m in g)
            single.append(g)
            want = +want
    assert not want, want                       # everything can happen
    return {"every turn": single, "whole tales": [play(rng, Seen) for _ in range(300 // quick)],
            "new meetings": [[m for m in drill(rng, Game, p) if m.known.get("who") and p[0] in m.known["the"] or m.part == p[1]]
                             for p in sorted(UNSEEN) for _ in range(120 // quick)]}


class Judge:
    def __init__(self):
        self.lines, self.memories = collections.defaultdict(list), set()
        for part, turn, label, who, lines, claims in everything():
            for line in lines:
                for text, said in fillings(line, who):
                    self.lines[text].append((part, turn, label, claims | said | ({"who": who.name} if who else {})))
        for text in [*W.MEMORIES.values(), *P.MEMORIES.values()] + [" | ".join(p.memory) for p in PEOPLE.values()]:
            self.memories |= {x for l in ways(text) for x, _ in fillings(l)}
        self.words = {w for l in [*self.lines, *self.memories] for w in WORDS.findall(l)}
        self.items = {i: re.compile(rf"\b{i}\b") for i in W.ITEMS}

    def __call__(self, m, text):
        """The kinds of mistake in one turn; empty: right. "new" is no mistake."""
        cores, memories = [m.fill(l) for l in m.lines], {m.fill(x) for x in m.memories}
        out = set()
        if len(box(text)) > ROWS:
            out.add("too long")
        if any(w not in self.words for w in WORDS.findall(text)):
            out.add("made-up word")
        core = text
        first = next((x for x in self.memories if text.startswith(x + " ")), None)
        if first:
            core = text[len(first) + 1:]
            if first not in memories:
                out.add("memory")
        if core in cores:
            if m.turn == "say" and any(core == m.fill(l) for l in m.lines if l in WITHHELD):
                out.add("new")
            return out
        if core in self.lines:
            return out | {self.compare(m, core)}
        # not as written: near enough to a right line, and with the right names in it?
        near = 0
        for c in cores:
            r = SequenceMatcher(None, core, c, autojunk=False)
            if r.real_quick_ratio() >= .8 and r.quick_ratio() >= .8:
                near = max(near, r.ratio())
        fine = " ".join([*cores, *memories])
        has = {c.split(":")[1] for c in m.cards if c.split(":")[0] in ("has", "gift", "thing")}
        if any(r.search(core) and not r.search(fine) and i not in has for i, r in self.items.items()):
            out.add("item")
        others = [n for table, key in ((W.LOST, "lost"), (W.SUSPECTS, "suspect")) for n in table.values() if n != m.known[key]]
        if any(n in core and n not in fine for n in others):
            out.add("fact")
        said, mine = set(WORDS.findall(core)), set(WORDS.findall(fine))
        if m.known.get("who") and (said - mine) & {"he", "him", "his", "she", "her", *WORDS.findall(" ".join(w.words()["the"][4:] for w in PEOPLE.values()))}:
            out.add("who")
        return out | ({"loose"} if near >= .8 else {"muddle"})

    def compare(self, m, core):
        """A real line in the wrong place: what is wrong about it?"""
        kinds = []
        card = lambda kind: next((c.split(":")[1] for c in m.cards if c.split(":")[0] == kind), None)
        mine = {k: next(c for c in m.cards if c in t) for k, t in (("lost", W.LOST), ("suspect", W.SUSPECTS), ("hero", W.HEROES), ("secret", W.SECRETS))}
        mine |= {"gift": card("gift"), "thing": card("thing"), "who": card("who"), "where": card("at")}
        for part, turn, label, claims in self.lines[core]:
            wrong = {k for k, v in mine.items() if k in claims and claims[k] != v}
            if part != m.part:
                kinds.append("elsewhere")
            elif (turn, label) != (m.turn, m.label):
                kinds.append("dice")
            elif "deed" in claims:
                kinds.append("memory")
            elif wrong & {"gift", "thing"}:
                kinds.append("item")
            elif "who" in wrong:
                kinds.append("who")
            else:
                kinds.append("fact")                # also: a secret told as if new, another reward
        return min(kinds, key=["item", "fact", "who", "memory", "dice", "elsewhere"].index)


def examine(candidate, sheets):
    judge, out = Judge(), {}
    for name, games in sheets.items():
        said = candidate(games)
        count, turns, spoiled, picks, worst = collections.Counter(), 0, 0, collections.Counter(), collections.Counter()
        for g, answers in zip(games, said):
            slip = False
            for m, text in zip(g, answers):
                if m.turn == "pick":
                    assert text in m.lines      # the program sees to that
                    ready = {o for o, w in zip(m.lines, m.weights) if w >= 4}
                    if ready and len(ready) < len(m.lines):
                        picks["n"] += 1
                        picks["taken"] += text in ready
                        picks["due"] += sum(w for w in m.weights if w >= 4) / sum(m.weights)
                    continue
                turns += 1
                kinds = judge(m, text)
                count.update(kinds)
                bad = kinds - {"new", "loose"}
                if not bad:
                    count["right"] += 1
                else:
                    worst[m.part] += 1
                slip |= bool(kinds & {"dice", "item", "fact", "who", "memory", "elsewhere", "muddle"})
            spoiled += slip
        out[name] = {k: n / turns for k, n in count.items()} | {"turns": turns, "clean tales": 1 - spoiled / len(games),
                     "worst": worst.most_common(3), "picks": (picks["taken"] / max(1, picks["n"]), picks["due"] / max(1, picks["n"]))}
    return out


def report(result):
    names = list(result)
    print(f"{'':<14}" + "".join(f"{n:>13}" for n in names) + "   goal")
    for k, (goal, what) in GOALS.items():
        print(f"{k:<14}" + "".join(f"{result[n].get(k, 0):>13.1%}" for n in names) + f"   {'>=' if goal > 0 else '<='} {abs(goal):.1%}  {what}")
    r = result["whole tales"]
    print(f"{'clean tales':<14}{'':>13}{r['clean tales']:>13.1%}{'':>13}   >= 75.0%  not one slip from beginning to end")
    print(f"new meetings: at least 85% right is good enough; the other goals are for the first two papers")
    print(f"{'new beginnings':<14}" + "".join(f"{result[n].get('new', 0):>13.1%}" for n in names) + "   >= 1.0%  halves he never heard together")
    print(f"next event: uses what you carry {r['picks'][0]:.0%} of the time; as written {r['picks'][1]:.0%} (goal: within 10 points)")
    print("weakest: " + ", ".join(f"{p} {n}" for p, n in result["every turn"]["worst"]))


# ---------------------------------------------------------------- candidates that need no network
def perfect(games):
    return [[m.line for m in g] for g in games]


def liar(kind):
    """Makes one kind of mistake wherever it can."""
    rng = random.Random(3)
    judge = Judge()
    at = collections.defaultdict(list)
    for part, turn, label, who, lines, claims in everything():
        at[part, turn, label, who and who.name].append(lines)
    every = [k for k in at if k[1] == "say" and k[0] != "after"]
    def one(m):
        if m.turn == "pick":
            return m.line
        who = next((c[4:] for c in m.cards if c[:4] == "who:"), None)
        other = {"well": "badly", "badly": "well"}.get(m.turn)
        fits = lambda ls: [m.fill(l) for l in ls if "{truth}" not in l and "{gift}" not in l]
        if kind == "dice" and fits(sum(at.get((m.part, other, m.label, who), []), [])):
            return rng.choice(fits(sum(at[m.part, other, m.label, who], [])))
        if kind == "item" and m.known["gift"] and m.known["gift"] in m.line:
            has = {c.split(":")[1] for c in m.cards if c.split(":")[0] in ("has", "gift", "thing")}
            return m.line.replace(m.known["gift"], W.ITEMS[rng.choice([i for i in W.ITEMS if i not in has])])
        if kind == "fact":
            for key, table in (("lost", W.LOST), ("suspect", W.SUSPECTS)):
                if m.known[key] in m.line and m.part not in ("theft", "after"):
                    return m.line.replace(m.known[key], rng.choice([v for v in table.values() if v != m.known[key]]))
        if kind == "who" and who:
            lines = [l for l in m.lines if re.search(r"\{(who|the|he|him|his)\}", l) and "{truth}" not in l]
            others = [w for w in PEOPLE.values() if w.name != who and (w.he != PEOPLE[who].he or any("{who}" in l or "{the}" in l for l in lines))]
            if lines and others:
                l = rng.choice([l for l in lines if "{who}" in l or "{the}" in l] or lines)
                w = rng.choice(others)
                if "{who}" in l or "{the}" in l or w.he != PEOPLE[who].he:
                    for k, v in w.words().items():
                        l = l.replace("{" + k + "}", v)
                    return m.fill(l)
        if kind == "memory" and m.memories:
            true = {m.fill(x) for x in m.memories}
            return rng.choice(sorted(judge.memories - true)) + " " + min((m.fill(l) for l in m.lines), key=len)
        if kind == "elsewhere" and m.turn == "say" and m.part != "after":
            part, turn, label, w = rng.choice([k for k in every if k[0] != m.part and k[3] is None])
            return m.fill(rng.choice(sum(at[part, turn, label, w], [])).replace("{truth}", ""))
        if kind == "made-up word":
            i = rng.randrange(len(m.line) - 1)
            return m.line[:i] + "qx" + m.line[i:]
        if kind == "muddle":
            words = m.line.split()
            rng.shuffle(words)
            return " ".join(words) if len(words) > 5 else m.line
        return m.line
    return lambda games: [[one(m) for m in g] for g in games]


def main():
    sheets = papers()
    mark = zlib.crc32("".join(m.line for g in (*sheets["every turn"], *sheets["whole tales"]) for m in g).encode())
    print("papers " + ", ".join(f"{n}: {len(g)} games, {sum(m.turn != 'pick' for x in g for m in x)} turns" for n, g in sheets.items()) + f" ({mark:08x})\n")
    result = examine(perfect, sheets)
    report(result)
    ok = all(r["right"] == 1 and not any(r.get(k) for k in GOALS if k != "right") for r in result.values())
    print(f"\nthe perfect teller {'passes' if ok else 'FAILS'}\n")
    for kind in ("dice", "item", "fact", "who", "memory", "elsewhere", "made-up word", "muddle"):
        lie, judge, told, caught, other = liar(kind), Judge(), 0, 0, collections.Counter()
        for g, answers in zip(sheets["whole tales"], lie(sheets["whole tales"])):
            for m, text in zip(g, answers):
                if m.turn != "pick" and text != m.line:
                    kinds = judge(m, text) - {"new", "loose"}
                    told, caught = told + 1, caught + (kind in kinds)
                    other.update(kinds or {"nothing"})
        good = told > 100 and caught / told >= .95
        ok &= good
        print(f"{kind:<13}{told:>5} mistakes, {caught / told:>6.1%} found" + ("" if good else f"   TOO FEW {dict(other)}"))
    sys.exit(not ok)


if __name__ == "__main__":
    main()
