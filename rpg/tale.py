#!/usr/bin/env python3
"""What the network learns from: games played by themselves, turn by turn.

One turn: the network hears the choice you made (nothing, when an event begins), takes three
beats, and speaks. All facts are cards: an input of their own that is there at every letter.
On a "pick" turn it says one letter, the event that comes next; the program takes the best one
among those that are possible.

Half of the letters come from whole games, half from drills: a random hero with random things
in the bag somewhere on the road, so that rare turns are practised, too.

Two things are kept from the network, to see whether it understands or recites:
one of the nine ways to begin each event, and some meetings (UNSEEN): it knows goblins, and it
knows somebody who is hurt, but it never meets a goblin who is hurt.

    python3 rpg/tale.py        samples and statistics
"""
import collections
import random
import re
import zlib

import people as P
import world as W
from game import DRAGON, EVENTS, FORK, MOST_HEARTS, PEOPLE, RETURN, TROUBLES, Game, Over, everything, meeting, ways

SYMBOLS = "\n abcdefghijklmnopqrstuvwxyzI.,?!'"
END = "\n\n\n"
NEXT = dict(zip([*EVENTS, *PEOPLE, "return"], "abcdefghijklmnopqrstuvwxyz"))
LETTER = {"next": NEXT, "helper": NEXT, "trouble": dict(zip(TROUBLES, "abcdef")), "thing": dict(zip(W.ITEMS, "abcdefghijkl"))}
PARTS = [*W.OPENING, *EVENTS, *TROUBLES, "return", "fork", *DRAGON, *dict.fromkeys(e for e, _ in W.ENDS), "after", *LETTER]
CARDS = [*W.HEROES, *W.LOST, *W.SECRETS, "knows", "hurt", "cold", "promise", "owes", "mute", "suspect:friend",
         *("turn:" + t for t in ("pick", "say", "well", "badly")), *("part:" + p for p in PARTS),
         *("who:" + w for w in PEOPLE), *("friend:" + w for w in PEOPLE),
         *("reward:" + x for x in (*P.REWARDS, "loot")), *("has:" + i for i in W.ITEMS)]
KIND = {**dict.fromkeys(W.LOST, "lost"), **dict.fromkeys(W.SUSPECTS, "suspect"), **dict.fromkeys(W.SECRETS, "secret"),
        **dict.fromkeys(W.HEROES, "hero"), "suspect:friend": "suspect:friend"}
BLANKS = {"who": "w", "the": "t", "he": "h", "him": "m", "his": "s", "where": "p", "thing": "i", "gift": "g",
          "lost": "l", "suspect": "b", "hero": "r"}
NAMED = {v: k for k, v in BLANKS.items()}
CARD_AT = {c: i for i, c in enumerate(CARDS)}
UNSEEN = {("goblin", "hurt"), ("spider", "lost"), ("merchant", "afraid"), ("ogre", "asleep")}


def keep_back():
    out = set()
    for says in [ways(W.OPENING["tale"]), ways(W.OPENING["blame"]), *(e.says for e in (*EVENTS.values(), FORK, RETURN, *DRAGON.values())),
                 *(meeting(PEOPLE["ogre"], t).says for t in TROUBLES)]:
        assert len(says) == 9
        out.add(says[zlib.crc32(says[0].encode()) % 9])
    return out


WITHHELD = keep_back()


class Hand:
    """Plays so that everything happens: sometimes for what you carry, sometimes at random."""

    def __init__(self, rng):
        self.rng, self.keen = rng, rng.random()

    def arrive(self, g): pass
    def hear(self, line, fixed): pass
    def die(self, *_): pass

    def choose(self, labels, g):
        return 0 if self.rng.random() < self.keen * .6 else self.rng.randrange(len(labels))


class Seen(Game):
    """A game without the meetings the network is not told about."""
    def troubles(self, who):
        return [t for t in super().troubles(who) if (who, t) not in UNSEEN]


class Told(Seen):
    """A game for the corpus: some lines are never used, either."""
    @staticmethod
    def withheld(line):
        return line in WITHHELD


def play(rng, game=Told):
    return game(Hand(rng), seed=rng.getrandbits(48)).play().told


class Wants(Hand):
    """Takes one particular choice when it is there."""
    label = ""

    def choose(self, labels, g):
        return labels.index(self.label) if self.label in labels else super().choose(labels, g)


def everywhere():
    """Every choice of every event and trouble."""
    return [(e, c) for e in (*EVENTS.values(), *TROUBLES.values(), RETURN, FORK, *DRAGON.values()) for c in e.choices]


def drill(rng, game=Told, pair=None):
    """A piece of the road, with anything in the bag. Every choice of every event comes equally often.
    pair: exactly this meeting."""
    hand = Wants(rng)
    event, choice = rng.choice([(e, c) for e, c in everywhere() if not pair or e.name == pair[1]])
    heroes = [h for h in W.HEROES if h in choice.need] or [h for h in W.HEROES if "!" + h not in choice.need]
    g = game(hand, rng.choice(heroes), rng.getrandbits(48))
    needs = {n for n in choice.need if n[0] != "!"}
    g.items = set(rng.sample(list(W.ITEMS), rng.randint(0, 4))) | needs & set(W.ITEMS)
    g.deeds = {d for d in ("suspect", "met") if rng.random() < .3}
    g.knows, g.hearts, g.gold = rng.random() < .5, rng.randint(1, MOST_HEARTS), rng.randint(0, 4)
    g.asleep, g.trust, g.cold = rng.random() < .2, rng.randint(0, 1), rng.random() < .3
    g.friends = rng.sample(list(PEOPLE), rng.choice((0, 0, 1, 1, 2, 3)))
    g.met = {*g.friends, *rng.sample(list(PEOPLE), 2)}
    who = pair[0] if pair else ""
    if event.name in TROUBLES and not who:
        who = rng.choice([w for w in PEOPLE if event.name in Game.troubles(g, w) and ("foe" not in needs or w in W.FOES)
                          and (game is Game or (w, event.name) not in UNSEEN)])
    if event is RETURN or rng.random() < .3 and event.name != "lost":
        g.promise = rng.choice([w for w in PEOPLE if "lost" not in PEOPLE[w].never and w != who and (w, "lost") not in UNSEEN]), rng.choice(list(W.ITEMS))
        g.friends = [f for f in g.friends if f != g.promise[0]]
        g.met.add(g.promise[0])
    try:
        if not pair:                            # first the road leads somewhere, then to what we want
            g.place = g.path = rng.choice(["forest", "bridge", "mine", "chapel", "crypt"])
            g.seen = rng.sample([e for e in EVENTS if EVENTS[e] is not event], rng.randint(2, 6))
            g.met.add(who)
            if g.able():
                g.step("path")
        hand.label = choice.label
        g.items |= needs & set(W.ITEMS)
        g.gold = max(g.gold, 2)
        g.deeds -= {"met"} if event.name == "suspect" else set()
        for flag in ("knows", "asleep"):
            if flag in choice.need or "!" + flag in choice.need + event.when:
                setattr(g, flag, flag in choice.need)
        g.trust += "trust" in needs
        if "friend" in needs and not g.friends:
            g.friends = [rng.choice(list(PEOPLE))]
        if event is RETURN:
            if not g.promise:                   # kept already, on the way
                return g.told
            g.items.add(g.promise[1])
            g.place = rng.choice(list(P.WHERE))
            g.who, g.thing = g.promise
            g.play_event(event)
        elif event.name in TROUBLES:
            g.friends = [f for f in g.friends if f != who]
            g.place = rng.choice(PEOPLE[who].places)
            if event.name == "lost":
                g.promise = None
                owned = rng.sample(sorted(g.items), 1) if g.items and rng.random() < .5 else []
                g.picker = lambda m, w: owned[0] if owned and m.part == "thing" else rng.choices(m.lines, w)[0]
            g.meet(who, event.name)
        else:
            g.place = rng.choice(event.places)
            g.play_event(event)
    except Over as over:
        g.end = str(over)
        g.close()
    return g.told


def code(line):
    """What the network says for a line with blanks. For a name it says a space where none can be,
    and one letter; the program puts the name there. So no new symbols, and nothing to misspell."""
    return re.sub(r"\{(\w+)\}", lambda m: " " + BLANKS[m[1]], line)


def decode(text):
    """And back. A letter that means nothing becomes a word that does not exist."""
    return re.sub(r"(^| ) (.?)", lambda m: m[1] + ("{" + NAMED[m[2]] + "}" if m[2] in NAMED else "qqq"), text)


def said(m, text):
    """What the player reads."""
    line = decode(text)
    return m.fill(re.sub(r"\{(\w+)\}", lambda b: b[0] if m.known.get(b[1]) else "qqq", line))


class Speller:
    """Keeps him to words that exist: which symbols may come next? One slip of a letter in the
    middle of a word, and the rest of the sentence is lost; the program can prevent that, since
    all his words fit a small tree. What he says is still his choice."""

    def __init__(self):
        texts = [l for _, _, _, _, lines, _ in everything() for l in lines]
        texts = [l.replace("{truth}", t) for l in texts for t in ([*ways(W.KNOWN), *(x for y in W.TRUTH.values() for x in ways(y))] if "{truth}" in l else [""])]
        texts += [x for t in [*W.MEMORIES.values(), *P.MEMORIES.values()] + [" | ".join(p.memory) for p in PEOPLE.values()] for x in ways(t)]
        self.words = {w for t in texts for w in re.findall(r"[a-zI']+", re.sub(r"\{\w+\}", ".", t))}
        starts = {w[:i] for w in self.words for i in range(len(w))}
        self.next = {p: frozenset(w[len(p)] for w in self.words if w.startswith(p) and w != p) for p in starts | self.words}

        after = "\n .,?!"
        self.sets = sorted({self.next[w] | frozenset(after if w in self.words else "") for w in self.next if w} |
                           {frozenset(SYMBOLS), frozenset(BLANKS.values()), frozenset(after),
                            self.next[""] | frozenset(after), self.next[""] | frozenset(" ")}, key=sorted)
        self.at = {x: i for i, x in enumerate(self.sets)}
        self.lines = {}

    def path(self, line):
        """For each letter of a line and the end of it: which set it was chosen from."""
        if line not in self.lines:
            self.lines[line] = [self.at[self.allowed(line[:i])] for i in range(len(line) + 1)]
        return self.lines[line]

    def allowed(self, text):
        """After this much of a line."""
        if text.endswith("  ") or text == " ":
            return frozenset(BLANKS.values())
        name = re.search(r"(^| ) .$", text)
        if name:
            return frozenset("\n .,?!")
        word = re.search(r"[a-zI']*$", text)[0]
        ends = frozenset("\n .,?!") if text and (word in self.words or not word) else frozenset() if text else frozenset(" ")
        return self.next[word] | ends


def weighty(m):
    """The letters that tell one tale from another: they count more in training. True for each letter."""
    line = code(m.raw)
    out = [i < 3 for i in range(len(line) + 1)]
    truths = [code(t) for t in ways(W.TRUTH[next(c for c in m.cards if c in W.SECRETS)]) + ways(W.KNOWN)]
    for f in [*re.finditer(r"(^| ) .", line), *(f for t in truths for f in re.finditer(re.escape(t), line))]:
        out[f.start():f.end()] = [True] * (f.end() - f.start())
    return out


def mind(m):
    """The cards that matter for this turn; the program holds up no others. Twenty at once drown
    each other: their sum must fit a byte. What only fills a blank he need not know."""
    looks_back = bool(m.memories) or m.part == "after"
    truth = m.part in {e for e, _ in W.ENDS} or m.turn != "say" or bool(m.memories) and "knows" in m.cards
    use = {"part": True, "turn": True, "has": looks_back or m.turn == "pick"}
    if m.turn != "pick":
        use |= {"reward": True, "mute": True, "who": m.turn != "say", "lost": m.part == "theft", "secret": truth, "knows": truth,
                "hero": m.part == "you" or bool(m.memories)}
        use |= dict.fromkeys(("friend", "cold", "promise", "owes", "hurt", "suspect:friend"), looks_back)
    return frozenset(c for c in m.cards if use.get(KIND.get(c, c.split(":")[0])))


def turn(m):
    """(cards, what the network hears, what it should say)"""
    return sorted(CARD_AT[c] for c in mind(m)), code(m.label) + END, (LETTER[m.part][m.line] if m.turn == "pick" else code(m.raw)) + "\n"


def ending(rng):
    """Only how it ends, with any past."""
    g = Told(Hand(rng), None, rng.getrandbits(48))
    g.knows, g.cold, g.hearts = rng.random() < .5, rng.random() < .4, rng.randint(1, MOST_HEARTS)
    g.items = set(rng.sample(list(W.ITEMS), rng.randint(0, 5)))
    g.deeds = {"suspect"} if rng.random() < .3 else set()
    g.friends = rng.sample(list(PEOPLE), rng.randint(0, 4))
    if rng.random() < .3:
        g.promise = rng.choice([p for p in PEOPLE if p not in g.friends]), rng.choice(list(W.ITEMS))
    g.place, g.end = "top", rng.choice(sorted({e for e, _ in W.ENDS}))
    g.close()
    return g.told


def conversation(rng):
    dice = rng.random()
    if dice < .3:
        return play(rng)
    return [m for _ in range(3) for m in (ending(rng) if dice < .5 else drill(rng))]


def beats():
    """Everything that can happen: (part, turn, label)."""
    return sorted({(part, turn, label) for part, turn, label, *_ in everything()})


def main():
    rng = random.Random(1)
    turns = [m for _ in range(4000) for m in conversation(rng)]
    assert all(set(c) <= set(SYMBOLS) for m in turns for c in turn(m)[1:])
    said, heard = sum(len(turn(m)[2]) for m in turns), sum(len(turn(m)[1]) for m in turns)
    seen = collections.Counter((m.part, m.turn, m.label) for m in turns if m.turn != "pick")
    lines = collections.Counter(m.line for m in turns)
    assert not any(m.line.endswith(m.fill(w)) for m in turns if m.turn == "say" for w in m.lines if w in WITHHELD)
    missing = [b for b in beats() if b not in seen]
    print(f"{len(CARDS)} cards, {len(beats())} different turns, {len(WITHHELD)} beginnings kept back")
    print(f"{len(turns)} turns, {said / 1e6:.1f} million letters said and {heard / 1e6:.1f} heard, {len(lines)} different lines")
    rare = sorted(seen.items(), key=lambda x: x[1])[:5]
    print(f"never seen: {missing or 'none'}\nrarest: " + ", ".join(f"{p} / {h or t} {n}" for (p, t, h), n in rare))
    print(f"weighty letters {sum(sum(weighty(m)) for m in turns) / said:.0%}, with a memory "
          f"{sum(any(m.line.startswith(m.fill(x) + ' ') for x in m.memories) for m in turns if m.turn == 'say') / sum(m.turn == 'say' for m in turns):.0%} of the beginnings\n")
    for m in play(random.Random(12))[:16]:
        c, h, r = turn(m)
        print(f"  knows {len(c):>2} cards | hears {m.heard or '-':<22} | says {r.strip()}")


if __name__ == "__main__":
    main()
