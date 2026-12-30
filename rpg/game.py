#!/usr/bin/env python3
"""The second tale, as text.   python3 rpg/game.py [--hero elf] [--seed 7]

The program keeps the rules: what you own, what the die says, what may happen next. The old man
only tells it. Two things are his, and a network will take them over: which of the possible
events comes next, and how he says it. Every time it is his turn there is a `Moment`: what he
knows (cards), what he just heard you choose, and everything that would be right.
"""
import argparse
import functools
import itertools
import random
import re
import textwrap
from dataclasses import dataclass, field, replace

import people as P
import world as W

COLS, ROWS, CHOICES, MOST_HEARTS = 24, 4, 4, 6
REMEMBERS = 0.3                         # so often something comes to his mind first
WEARY = 2                               # hearts
LUCK = 9                                # so much sooner you find what you promised to find


@dataclass
class Choice:
    label: str
    need: list
    roll: str
    good: list
    bad: list
    well: list = field(default_factory=list)
    badly: list = field(default_factory=list)


@dataclass
class Event:
    name: str
    places: list
    when: list
    says: list = field(default_factory=list)
    choices: list = field(default_factory=list)


def ways(text):
    """All ways to say it: "a | b // c | d"."""
    return [" ".join(w) for w in itertools.product(*([a.strip() for a in part.split(" | ")] for part in text.split(" // ")))]


@dataclass
class Moment:
    """One turn of his."""
    part: str                           # an event, or a part of the opening or the end
    turn: str                           # pick, say, well, badly
    cards: frozenset                    # all he knows
    heard: str                          # the choice you made
    lines: list                         # right, blanks still open
    memories: list                      # may come first
    known: dict                         # what goes into the blanks
    label: str = ""                     # the same choice, blanks open
    raw: str = ""                       # what was said, blanks open: the names are the program's business
    line: str = ""                      # what was said
    weights: list = None                # of a pick

    def fill(self, line):
        blank = lambda t: re.sub(r"\{(\w+)\}", lambda m: self.known.get(m[1], m[0]), t)
        return blank(blank(line))


def parse(text):
    split = lambda s, by=None: [p.strip() for p in s.split(by) if p.strip()]
    out = {}
    for block in text.strip().split("\n\n"):
        for row in block.split("\n"):
            sign, rest = row[0], row[2:]
            if sign == "@":
                name, places, when = ([p.strip() for p in rest.split("|")] + ["", ""])[:3]
                event = out[name] = Event(name, places.split(), split(when, ","))
            elif sign == ":":
                event.says += ways(rest)
            elif sign == ">":
                label, need, roll, good, bad = ([p.strip() for p in rest.split("|")] + ["", ""])[:5]
                event.choices.append(Choice(label, split(need, ","), roll, split(good, ","), split(bad, ",")))
            elif sign == "+":
                event.choices[-1].well += ways(rest)
            elif sign == "-":
                event.choices[-1].badly += ways(rest)
            else:
                raise ValueError(row)
    return out


def parse_people(text):
    out = {}
    for block in text.strip().split("@ ")[1:]:
        head, *rows = block.strip().split("\n")
        name, he, places, never = [p.strip() for p in head.split("|")]
        out[name] = Someone(name, he, places.split(), never.split(), **{k: ways(t) for k, t in (r.split(": ", 1) for r in rows)})
    return out


@dataclass
class Someone:
    name: str
    he: str
    places: list
    never: list                         # troubles
    thanks: list
    hits: list
    help: list
    after: list
    memory: list

    def words(self):
        a, the = P.NAMES.get(self.name, ("a " + self.name, "the " + self.name))
        him, his = {"he": ("him", "his"), "she": ("her", "her")}[self.he]
        return {"who": a, "the": the, "he": self.he, "him": him, "his": his}

    def talks(self, lines):
        """What an animal cannot say, or be asked, is left out."""
        if self.name not in P.ANIMALS:
            return lines
        return [l for l in lines if not re.search(r"\b(says|asks|tells|calls|joke|my|laughs|in(?:to)? the bag|bag is open)\b", l)]


def spread(lines, who=None, reward=""):
    """Puts everything a line can contain into it, but for the names."""
    out = []
    for l in lines:
        fill = {}
        if who:
            fill = {"thanks": who.thanks, "hits": who.hits, "help": who.help}
        if reward:
            fill["reward"] = who.talks(ways(P.REWARDS[reward][1])) if reward != "loot" else []
        fill["loot"] = ways(P.LOOT)
        blank = re.search(r"\{(thanks|hits|help|reward|loot)\}", l)
        out += fill["reward"] if reward == "truth" and blank and blank[1] == "reward" else \
            [l.replace(blank[0], x) for x in fill[blank[1]]] if blank else [l]
    return list(dict.fromkeys(out))


EVENTS, FORK, DRAGON = parse(W.EVENTS), parse(W.FORK)["fork"], parse(W.DRAGON)
PEOPLE, TROUBLES, RETURN = parse_people(P.WHO), parse(P.TROUBLES), parse(P.RETURN)["return"]
ALWAYS = parse(P.ALWAYS)["always"]
for t in TROUBLES.values():
    t.choices += ALWAYS.choices if t.name != "asleep" else []


def meeting(who, trouble):
    """One of the meetings, as an event."""
    event = TROUBLES[trouble]
    says = [a + " " + b for a in ways(P.ARRIVE) for b in who.talks(event.says)]
    choices = [replace(c, well=who.talks(c.well), badly=who.talks(c.badly)) for c in event.choices if who.talks([c.label])]
    return Event(trouble, who.places, [], says, [c for c in choices if c.well and bool(c.badly) == bool(c.roll)])


def everything():
    """(part, turn, label, who, lines, what they claim): all he can ever be asked to say, names still open."""
    for part, text in W.OPENING.items():
        options = W.THEFT if text == "{theft}" else W.YOU if text == "{you}" else {"": text}
        for key, t in options.items():
            yield part, "say", "", None, ways(t), {"lost" if options is W.THEFT else "hero": key} if key else {}
    events = [(None, e) for e in (*EVENTS.values(), FORK, *DRAGON.values())]
    events += [(w, meeting(w, t)) for w in PEOPLE.values() for t in TROUBLES if t not in w.never]
    events += [(w, RETURN) for w in PEOPLE.values() if "lost" not in w.never]
    for who, e in events:
        yield e.name, "say", "", who, e.says, {}
        for c in e.choices:
            if c.roll == "fight who" and who.name not in W.FOES:
                continue
            for turn, lines, effects in (("well", c.well, c.good), ("badly", c.badly, c.bad)):
                for reward in P.REWARDS if "reward" in effects else ["loot"] if "loot" in effects else [""]:
                    if reward == "truth" and who.name in P.ANIMALS:
                        continue
                    for w in PEOPLE.values() if c.label == "call for help" else [who]:
                        if lines:
                            yield e.name, turn, c.label, w, spread(lines, w, reward), {"reward": reward} if reward else {}
    for (end, secret), text in W.ENDS.items():
        yield end, "say", "", None, ways(text), {"secret": secret}
    for text in (W.AFTER["suspect"], P.COLD, P.BROKEN, W.NOTHING):
        yield "after", "say", "", None, ways(text), {"deed": text}
    for p in PEOPLE.values():
        yield "after", "say", "", None, p.after, {"deed": p.name}


BLANKS = {"lost": W.LOST, "suspect": W.SUSPECTS, "gift": W.ITEMS, "thing": {i: i for i in W.ITEMS},
          "hero": {h: h for h in W.HEROES}, "where": P.WHERE}


def fillings(line, who=None):
    """Every way to fill the blanks: (text, what it claims)."""
    for name, word in (who.words() if who else {}).items():
        line = line.replace("{" + name + "}", word)
    truths = [(t, {"secret": s}) for s in W.SECRETS for t in ways(W.TRUTH[s])] + [(t, {}) for t in ways(W.KNOWN)]
    for t, claims in truths if "{truth}" in line else [("", {})]:
        l = line.replace("{truth}", t)
        names = sorted(set(re.findall(r"\{(\w+)\}", l)))
        for keys in itertools.product(*(BLANKS[n] for n in names)):
            said = dict(zip(names, keys))
            yield re.sub(r"\{(\w+)\}", lambda m: BLANKS[m[1]][said[m[1]]], l), claims | said


@functools.lru_cache(None)
def fits(line, who=""):
    """Whatever the names will be: the network does not know them."""
    people = [PEOPLE[who]] if who else PEOPLE.values() if re.search(r"\{(who|the|he|him|his)\}", line) else [None]
    return all(len(box(text)) <= ROWS for p in people for text, _ in fillings(line, p))


class Over(Exception):
    """The tale has an end."""


class Game:
    def __init__(self, player, hero=None, seed=None):
        self.rng, self.player = random.Random(seed), player
        pick = self.rng.choice
        self.hero = hero or pick(list(W.HEROES))
        self.lost, self.suspect, self.secret = pick(list(W.LOST)), pick(list(W.SUSPECTS)), pick(W.SECRETS)
        self.hearts, self.skill = W.HEROES[self.hero]
        self.gold, self.items, self.deeds = 2, {W.START[self.hero]}, set()
        self.knows = self.asleep = False
        self.hurt = self.trust = 0
        self.place, self.path, self.seen, self.gift, self.end = "tavern", "", [], "", ""
        self.who = self.trouble = self.thing = ""       # the meeting
        self.friends, self.cold, self.met = [], False, set()
        self.promise = None                     # (who, thing)
        self.reward = ""
        self.said = []                          # (line, items he may mention), for the checks
        self.told = []                          # his moments

    # ------------------------------------------------------------ telling
    def cards(self, part, turn):
        """What he knows. The network has one input for each, and it is there at every letter."""
        seeks = self.promise[1] if self.promise and not self.thing else ""
        out = {"part:" + part, "turn:" + turn, "at:" + self.place, self.hero, self.lost, self.suspect, self.secret}
        out |= {"has:" + i for i in self.items} | {"friend:" + f for f in self.friends}
        out |= {"who:" + self.who} if self.who else set()
        out |= {"thing:" + self.what()} if self.what() else set()
        out |= {"gift:" + self.gift} if self.gift and turn == "well" else set()
        out |= {"reward:" + self.reward} if self.reward and turn == "well" else set()
        out |= {c for c, true in (("knows", self.knows), ("hurt", self.hearts <= WEARY), ("cold", self.cold),
                                  ("promise", seeks and seeks not in self.items), ("owes", seeks in self.items),
                                  ("mute", self.who in P.ANIMALS), ("suspect:friend", "suspect" in self.deeds)) if true}
        return frozenset(out)

    def what(self):
        """The thing that is lost: here, or the one you promised to look for."""
        return self.thing or (self.promise[1] if self.promise else "")

    def moment(self, part, turn, heard, lines):
        memories = []
        if turn == "say" and (part in EVENTS or part in TROUBLES):
            owes = self.promise and self.promise[1] in self.items
            here = self.thing or not self.promise
            true = lambda n: n == self.hero or n in self.items or n == "deed:suspect" and "suspect" in self.deeds or \
                n == "hurt" and self.hearts <= WEARY or n == self.secret and self.knows or n == "cold" and self.cold or \
                n == "seeks" and not here and not owes or n == "owes" and not here and owes
            memories = [m for n, text in {**W.MEMORIES, **P.MEMORIES}.items() if true(n) for m in ways(text)]
            memories += [m for f in self.friends if f != self.who for m in PEOPLE[f].memory]
        known = {"hero": self.hero, "lost": W.LOST[self.lost], "suspect": W.SUSPECTS[self.suspect],
                 "gift": W.ITEMS.get(self.gift, ""), "thing": self.what(), "where": P.WHERE.get(self.place, "")}
        known |= PEOPLE[self.who].words() if self.who else {}
        m = Moment(part, turn, self.cards(part, turn), "", lines, memories, known, heard)
        m.heard = m.fill(heard)
        return m

    def tell(self, part, turn, lines, heard=""):
        """He says one of these; now and then he remembers something first."""
        lines = spread(lines, PEOPLE.get(self.who), self.reward)
        lines = [l.replace("{truth}", t) for l in lines
                 for t in (ways(W.KNOWN if self.knows else W.TRUTH[self.secret]) if "{truth}" in l else [""])]
        m = self.moment(part, turn, heard, lines)
        m.lines = [l for l in lines if fits(l, self.who if turn != "say" else "")]
        assert m.lines, (part, turn, heard, lines)
        m.raw = self.teller(m)
        m.line = m.fill(m.raw)
        self.told.append(m)
        self.show(m.line)

    def pick(self, part, able, weights):
        """His other job: one of these."""
        m = self.moment(part, "pick", "", list(able))
        m.weights = weights
        m.line = self.picker(m, weights)
        self.told.append(m)
        return m.line

    def picker(self, m, weights):
        return self.rng.choices(m.lines, weights)[0]

    def teller(self, m):
        """The lines as written. The network will sit here."""
        cores = [l for l in m.lines if not self.withheld(l)] or m.lines
        if m.memories and self.rng.random() < REMEMBERS:
            first = self.rng.choice(m.memories) + " "
            cores = [first + c for c in cores if fits(first + c)] or cores
        return self.rng.choice(cores)

    @staticmethod
    def withheld(line):
        return False

    def show(self, line, fixed=False):
        self.said.append((line, frozenset(self.items | {self.what()})))
        self.player.hear(line, fixed)

    # ------------------------------------------------------------ rules
    def may(self, needs):
        def true(n):
            if n[0] == "!":
                return not true(n[1:])
            if m := re.fullmatch(r"gold(\d)", n):
                return self.gold >= int(m[1])
            if n.startswith("deed:"):
                return n[5:] in self.deeds
            if n == "friend":
                return bool(self.friends)
            if n == "foe":
                return self.who in W.FOES
            if n in ("thing", "missing"):
                return (self.thing in self.items) == (n == "thing")
            if n in ("knows", "asleep"):
                return getattr(self, n)
            if n == "inside":
                return "tower door" in self.seen
            if n == "trust":
                return self.trust > 0
            if n == "met":
                return n in self.deeds
            assert n in W.ITEMS or n in W.HEROES, n
            return n in self.items or n == self.hero
        return all(map(true, needs))

    def offers(self, event):
        """The special ones first, then what anybody can do; four lines fit the box. A gift that
        would be something you have is no gift: then the choice is not there."""
        def fresh(c):
            return all(not e.startswith("gift") or set(e.split()[1:]) - self.items for e in c.good)
        able = [c for c in event.choices if self.may(c.need) and fresh(c)]
        special = [c for c in able if c.need and c.need[0][0] != "!"]
        plain = [c for c in able if c not in special]
        keep = special[:CHOICES - min(2, len(plain))]
        room = CHOICES - len(keep)
        if len(plain) > room:                   # which of the plain ones: not always the same
            plain = sorted(self.rng.sample(plain, room), key=plain.index)
        return keep + plain

    def roll(self, target):
        """A 20-sided die. 1 always fails, 20 never does."""
        die = self.rng.randint(1, 20)
        good = die == 20 or die != 1 and die >= target
        self.player.die(die, target, good)
        return good

    def hurt_you(self, n=1):
        self.hearts -= n
        if self.hearts <= 0:
            raise Over("dead")

    def happen(self, effects):
        """Everything but gifts, which are picked before he speaks."""
        for e in effects:
            if m := re.fullmatch(r"heart([+-]\d)", e):
                if int(m[1]) < 0:
                    self.hurt_you(-int(m[1]))
                else:
                    self.hearts = min(MOST_HEARTS, self.hearts + int(m[1]))
            elif m := re.fullmatch(r"gold([+-]\d)", e):
                self.gold = max(0, self.gold + int(m[1]))
            elif e == "use thing":
                self.items.remove(self.what())
            elif e.startswith("use "):
                self.items.remove(e[4:])
            elif e == "friend":
                self.friends.append(self.who)
            elif e == "cold":
                self.cold = True
            elif e == "promise":
                self.promise = self.who, self.thing
            elif e in ("reward", "loot"):       # knows, gold, heart; gifts are in the bag already
                self.gold += self.reward == "gold"
                self.knows |= self.reward == "truth"
                self.hearts = min(MOST_HEARTS, self.hearts + (self.reward == "heart"))
            elif e.startswith("deed "):
                self.deeds.add(e[5:])
            elif e.startswith("go "):
                self.path = e[3:]
            elif e == "knows" or e == "asleep":
                setattr(self, e, True)
            elif e in ("hurt", "trust"):
                setattr(self, e, getattr(self, e) + 1)
            elif e.startswith("end "):
                raise Over(e[4:])
            else:
                assert e.startswith("gift "), e

    def give(self, effects):
        """Gifts and rewards, before he speaks of them."""
        for e in effects:
            options = []
            if e.startswith("gift "):
                options = sorted(set(e.split()[1:]) - self.items)
            elif e in ("reward", "loot"):
                fresh = sorted(set(W.ITEMS) - self.items - {self.thing})
                kinds = {k: n for k, (n, _) in P.REWARDS.items() if (k != "truth" or not self.knows and self.who not in P.ANIMALS) and (k != "gift" or fresh)}
                self.reward = "loot" if e == "loot" else self.rng.choices(list(kinds), kinds.values())[0]
                options = fresh if self.reward in ("gift", "loot") else []
            if options:                         # what you promised to find turns up sooner
                self.gift = self.rng.choices(options, [LUCK if self.promise and i == self.promise[1] else 1 for i in options])[0]
                self.items.add(self.gift)
                if self.gift == "letter":       # it is about him, and you can read
                    self.knows = True

    # ------------------------------------------------------------ fights: no telling, only rules
    def fight(self, foe):
        """True: won. False: you ran."""
        hearts, tough, fears = W.FOES[foe]
        say = lambda key, **k: self.show(W.FIGHT[key].format(foe=foe, **k), True)
        bonus, trick, scared = 0, True, False

        def struck(target=11):
            if self.rng.randint(1, 20) >= target:
                say("hurt")
                self.hurt_you()
            else:
                say("safe")

        while hearts > 0:
            menu = ["strike", "guard"]
            if fears in self.items and not scared:
                menu.append("use the " + fears)
            elif trick:
                menu.append(W.TRICKS[self.hero])
            menu.append("drink the potion" if "potion" in self.items and self.hearts == 1 else "run")
            act = menu[self.player.choose(menu, self)]
            if act == "guard":
                bonus = 5
                say("guard")
                struck(16)
            elif act == "run":
                if self.roll(9):
                    say("away")
                    return False
                say("stay")
                struck()
            elif act == "drink the potion":
                self.items.remove("potion")
                self.hearts = min(MOST_HEARTS, self.hearts + 2)
                say("drink")
            elif act.startswith("use the"):
                scared = True
                say("fear", item=fears)
                hearts -= 1
                bonus = 5
            else:
                hard = act != "strike"
                trick = trick and not hard
                if self.roll(tough - self.skill - bonus):
                    hearts -= 2 if hard else 1
                    say("hard" if hard else "hit")
                else:
                    say("miss")
                    struck()
                bonus = 0
        say("won")
        return True

    # ------------------------------------------------------------ the tale
    def pull(self, event):
        """A thing you carry wants to be used: such events come sooner."""
        return 1 + 3 * any(n in self.items for c in event.choices for n in c.need)

    def able(self):
        """What may happen here: an event, somebody, or somebody again."""
        out = [e.name for e in EVENTS.values() if self.place in e.places and e.name not in self.seen and self.may(e.when)]
        if self.place != "tower" or self.may(["inside"]):
            out += [p.name for p in PEOPLE.values() if self.place in p.places and p.name not in self.met]
        if self.promise and self.promise[1] in self.items:
            out.append("return")
        return out

    def troubles(self, who):
        return [t for t in TROUBLES if t not in PEOPLE[who].never and (t != "lost" or not self.promise)]

    def meet(self, who, trouble=""):
        """Somebody: the network picks the trouble, too, and what is lost."""
        self.who = who
        self.met.add(who)
        able = self.troubles(who)
        trouble = trouble or self.pick("trouble", able, [4 if t == "lost" else self.pull(TROUBLES[t]) for t in able])
        if trouble == "lost":
            self.thing = self.pick("thing", W.ITEMS, [2 if i in self.items else 1 for i in W.ITEMS])
        self.play_event(meeting(PEOPLE[who], trouble))
        self.who = self.thing = ""

    def play_event(self, event):
        self.seen.append(event.name)
        self.gift = self.reward = ""
        self.tell(event.name, "say", event.says)
        offers = self.offers(event)
        fill = lambda l: self.moment(event.name, "", l, []).heard
        c = offers[self.player.choose([fill(c.label) for c in offers], self)]
        if c.roll == "fight who":
            good = self.fight(self.who)
        else:
            good = not c.roll or self.roll(int(c.roll) - (4 * self.hurt if c.label == "the last blow" else 0))
        effects = c.good if good else c.bad
        if c.label == "call for help":
            self.who = self.pick("helper", self.friends, [1] * len(self.friends))
        self.give(effects)
        self.tell(event.name, "well" if good else "badly", c.well if good else c.badly, c.label)
        self.happen(effects)

    def step(self, step):
        self.place = self.path if step == "path" else step
        self.player.arrive(self)
        if step == "fork":
            return self.play_event(FORK)
        able = self.able()
        name = self.pick("next", able, [self.pull(EVENTS[n]) if n in EVENTS else 8 if n == "return" else 1.5 for n in able])
        if name in EVENTS:
            self.play_event(EVENTS[name])
        elif name == "return":
            self.who, self.thing = self.promise
            self.play_event(RETURN)
            self.promise = None
            self.who = self.thing = ""
        else:
            self.meet(name)

    def open(self):
        for part, text in W.OPENING.items():
            self.tell(part, "say", ways(text.replace("{theft}", W.THEFT[self.lost]).replace("{you}", W.YOU[self.hero])))

    def boss(self):
        self.place = "top"
        self.player.arrive(self)
        for event in DRAGON.values():
            self.play_event(event)

    def close(self):
        self.gift = self.reward = self.who = self.thing = ""
        self.tell(self.end, "say", ways(W.ENDS[self.end, self.secret]))
        if self.end != "dead":
            after = [l for f in self.friends for l in PEOPLE[f].after]
            after += ways(W.AFTER["suspect"]) if "suspect" in self.deeds else []
            after += ways(P.COLD) if self.cold else []
            after += ways(P.BROKEN) if self.promise else []
            self.tell("after", "say", after or ways(W.NOTHING))

    def play(self):
        self.open()
        try:
            for step in W.STEPS:
                self.step(step)
            self.boss()
        except Over as over:
            self.end = str(over)
        self.close()
        return self


# ---------------------------------------------------------------- at the keyboard
def capitals(text):
    return re.sub(r"(^|[.!?] )([a-z])", lambda m: m[1] + m[2].upper(), text)


def box(text):
    return textwrap.wrap(capitals(text), COLS, break_on_hyphens=False)


class Person:
    """Plays in a terminal."""
    place = ""

    def arrive(self, g):
        if g.place != self.place:
            print(f"\n      ~ {g.place} ~")
        self.place = g.place

    def hear(self, line, fixed):
        if fixed:
            print("   " + capitals(line))
            return
        lines = box(line)
        print("  +" + "-" * (COLS + 2) + "+")
        for l in lines + [""] * (ROWS - len(lines)):
            print(f"  | {l:<{COLS}} |")
        print("  +" + "-" * (COLS + 2) + "+")

    def die(self, die, target, good):
        print(f"   [{die}] {'yes!' if good else 'no.'}  ({max(2, target)} or more)")

    def choose(self, labels, g):
        bag = ", ".join(sorted(g.items)) or "nothing"
        print(f"   hearts {'*' * g.hearts}  gold {g.gold}  bag: {bag}")
        for i, l in enumerate(labels, 1):
            print(f"   {i} {capitals(l)}")
        while True:
            answer = self.ask(labels, g)
            if answer.isdigit() and 0 < int(answer) <= len(labels):
                return int(answer) - 1

    def ask(self, labels, g):
        return input("   > ").strip()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--hero", choices=W.HEROES)
    p.add_argument("--seed", type=int)
    a = p.parse_args()
    hero, who = a.hero, Person()
    if not hero:
        for i, h in enumerate(W.HEROES, 1):
            print(f"   {i} {h}")
        answer = input("   who are you? > ").strip()
        hero = list(W.HEROES)[int(answer) - 1] if answer in ("1", "2", "3", "4") else None
    try:
        Game(who, hero, a.seed).play()
    except (EOFError, KeyboardInterrupt):
        print()


if __name__ == "__main__":
    main()
