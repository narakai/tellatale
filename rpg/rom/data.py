#!/usr/bin/env python3
"""The world as bytes, for tale.s and screen.s: build/rpg/data.inc, names.inc.
The pictures are in pictures.py.

Everything comes from rpg/world.py and rpg/people.py; the rules that read it are in tale.s.

A label is symbols, as he hears them (a name: a space where none can be, and a letter), then $FF.
A condition is the number of a fact (see FACTS), `GOLD + n`, `NOT +` in front; a list ends in $FF.
An effect is a byte, the kind in its high half (see `effect`); a list ends in 0.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "rpg"), str(ROOT / "scripts")]

import people as P  # noqa: E402
import world as W  # noqa: E402
from build_assets import BOX  # noqa: E402
from game import DRAGON, EVENTS, FORK, LUCK, MOST_HEARTS, PEOPLE, RETURN, TROUBLES, WEARY, meeting  # noqa: E402
from pictures import EVENTS as SHOWN, HUD_ROW, TITLE_LINES  # noqa: E402
from title import MUSIC_ROW, PRESS_ROW  # noqa: E402
from tale import BLANKS, CARDS, LETTER, PARTS, SYMBOLS, code  # noqa: E402

ITEMS, PLACES = list(W.ITEMS), [*P.WHERE, "fork", "top", "tavern"]
ENDS = list(dict.fromkeys(e for e, _ in W.ENDS))
REWARDS = [*P.REWARDS, "loot"]
WHO = list(PEOPLE)
# One byte of RAM each, zero or not, in this order: see `facts` in tale.s.
FACTS = [*ITEMS, *W.HEROES, "knows", "asleep", "inside", "trust", "met", "friend", "foe", "thing", "missing"]
GOLD, NOT = 0x40, 0x80
DEEDS = ["use thing", "friend", "cold", "promise", "reward", "loot", "deed suspect", "deed met", "knows", "asleep", "hurt", "trust"]
ROW_X, ROW_COLS = 3, 26         # a row is the inside of the box; what he says leaves a column on each side
TEXT_ROWS = (19, 21, 23, 25)
ASK_ROW = 6       # over the heroes, before the tale begins
TITLES = {**{p: "The " + p for p in PLACES}, "fork": "The crossroads", "top": "The hall"}
HELP = "B for the bag"
SONG = {**{p: p for p in PLACES}, "top": "dragon"}        # every place has its own
END_SONG = dict(slain="glad", friend="glad", trade="glad", stolen="glad", home="dead", dead="dead")
# Not names for the network, but for the program's own lines
OWN = {"foe": "f", "item": "u"}

def condition(need):
    if m := re.fullmatch(r"(!?)gold(\d)", need):
        return GOLD + int(m[2]) + NOT * bool(m[1])
    return FACTS.index(need.lstrip("!")) + NOT * (need[0] == "!")


def effect(e):
    """1n: one of the n items that follow; 2n 3n: hearts up, down; 4n 5n: gold up, down;
    6n: item n is gone; 7n: DEEDS; 8n: the end; 9n: the road leads to n."""
    if e in DEEDS:
        return [0x70 + DEEDS.index(e)]
    if m := re.fullmatch(r"(heart|gold)([+-])(\d)", e):
        return [{"heart+": 0x20, "heart-": 0x30, "gold+": 0x40, "gold-": 0x50}[m[1] + m[2]] + int(m[3])]
    word, *rest = e.split()
    if word == "gift":
        return [0x10 + len(rest), *sorted(ITEMS.index(i) for i in rest)]
    return {"use": lambda: [0x60 + ITEMS.index(rest[0])], "end": lambda: [0x80 + ENDS.index(rest[0])],
            "go": lambda: [0x90 + PLACES.index(rest[0])]}[word]()


class Text:
    """Lines of assembly; strings that are the same are kept once."""

    def __init__(self):
        self.lines, self.known = [], {}

    def bytes(self, name, values):
        self.lines.append(f"{name}: .byte " + ",".join(map(str, values)))

    def table(self, name, refs):
        refs = list(refs)
        for half, sign in (("lo", "<"), ("hi", ">")):
            self.lines.append(f"{name}_{half}: .byte " + ",".join(sign + r for r in refs))

    def keep(self, values):
        values = tuple(values)
        if values not in self.known:
            self.known[values] = f"s{len(self.known)}"
            self.bytes(self.known[values], values)
        return self.known[values]

    def label(self, line):
        line = re.sub(r"\{(foe|item)\}", lambda m: " " + OWN[m[1]], line)
        return self.keep([SYMBOLS.index(c) for c in code(line)] + [0xFF])

    def ascii(self, s):
        return self.keep([*s.encode(), 0])


def choice_at(t, done, c, trouble):
    """label; the roll (0: none, 1: a fight); flags; where good and bad start; need, good, bad."""
    if id(c) in done:
        return done[id(c)]
    name = done[id(c)] = f"choice{len(done)}"
    wild = trouble in TROUBLES and c.label not in [x.label for x in meeting(PEOPLE["wolf"], trouble).choices]
    if trouble in PEOPLE["wolf"].never:
        wild = False
    if trouble and trouble != "return":             # with people nothing is left out
        assert all(c.label in [x.label for x in meeting(PEOPLE[w], trouble).choices] for w in WHO if w != "wolf" and trouble not in PEOPLE[w].never)
    flags = 0x80 * wild + 0x40 * bool(c.need and c.need[0][0] != "!") + \
        0x20 * (c.label == "the last blow") + 0x10 * (c.label == "call for help")
    need = [*map(condition, c.need), 0xFF]
    good, bad = ([b for e in es for b in effect(e)] + [0] for es in (c.good, c.bad))
    roll = 0 if not c.roll else 1 if c.roll == "fight who" else int(c.roll)
    label = t.label(c.label)
    at = 6 + len(need)
    t.lines.append(f"{name}: .byte <{label}, >{label}, " + ",".join(map(str, [roll, flags, at, at + len(good), *need, *good, *bad])))
    return name


def world(t):
    events = {**EVENTS, **TROUBLES, "return": RETURN, "fork": FORK, **DRAGON}
    first = PARTS.index(next(iter(EVENTS)))
    assert PARTS[first:first + len(events)] == list(events), "tale.s counts on the order of the parts"
    done, starts = {}, []
    for name, e in events.items():
        trouble = name if name in TROUBLES or name == "return" else ""
        refs = [choice_at(t, done, c, trouble) for c in e.choices]
        assert len(refs) <= 8
        t.lines.append(f"event_{len(starts)}: .byte {len(refs)}, " + ",".join(f"<{r}, >{r}" for r in refs))
        starts.append(f"event_{len(starts)}")
    t.table("event", starts)
    mask = lambda places: sum(1 << PLACES.index(p) for p in places)
    assert {k: e.when for k, e in EVENTS.items() if e.when} == {"suspect": ["!met"], "last fire": ["inside"]}
    t.bytes("event_places", [mask(e.places) for e in EVENTS.values()])
    t.bytes("event_when", [condition(e.when[0]) if e.when else 0xFF for e in EVENTS.values()])
    t.bytes("who_places", [mask(p.places) for p in PEOPLE.values()])
    t.bytes("who_never", [sum(1 << list(TROUBLES).index(n) for n in p.never) for p in PEOPLE.values()])
    t.bytes("who_she", [int(p.he == "she") for p in PEOPLE.values()])
    foe = lambda w: W.FOES.get(w, (0, 0, ITEMS[0]))
    t.bytes("foe_hearts", [foe(w)[0] for w in WHO])
    t.bytes("foe_tough", [foe(w)[1] for w in WHO])
    t.bytes("foe_fears", [ITEMS.index(foe(w)[2]) for w in WHO])
    t.bytes("hero_hearts", [h for h, _ in W.HEROES.values()])
    t.bytes("hero_skill", [s for _, s in W.HEROES.values()])
    t.bytes("hero_start", [ITEMS.index(W.START[h]) for h in W.HEROES])
    t.bytes("reward_weight", [n for n, _ in P.REWARDS.values()])
    t.bytes("steps", [PLACES.index(s) if s != "path" else 0xFF for s in W.STEPS] + [0xFE])

    # what the program itself says or puts in a menu
    t.table("trick", [t.label(W.TRICKS[h]) for h in W.HEROES])
    t.table("use_item", [t.label("use the " + i) for i in ITEMS])
    t.table("hero_label", [t.label(h) for h in W.HEROES])
    for name, line in {"strike": "strike", "guard": "guard", "drink": "drink the potion", "run": "run"}.items():
        t.lines.append(f"L_{name} = {t.label(line)}")
    for name, line in W.FIGHT.items():
        t.lines.append(f"F_{name} = {t.label(line)}")

    # names for the blanks: all in one list; which part of it, and which variable of tale.s says which one
    words = [p.words() for p in PEOPLE.values()]
    two = lambda he, she: ("she", [he, she])
    names = {"who": ("who", [w["who"] for w in words]), "the": ("who", [w["the"] for w in words]),
             "he": two("he", "she"), "him": two("him", "her"), "his": two("his", "her"),
             "where": ("where", P.WHERE.values()), "thing": ("what", ITEMS), "gift": ("gift", W.ITEMS.values()),
             "lost": ("lost", W.LOST.values()), "suspect": ("suspect", W.SUSPECTS.values()), "hero": ("hero", W.HEROES),
             "foe": ("who", WHO), "item": ("fears", ITEMS)}
    assert list(names)[:len(BLANKS)] == list(BLANKS) and list(P.WHERE) == PLACES[:len(P.WHERE)]
    all_of, first = [], []
    for _, lines in names.values():
        first.append(len(all_of))
        all_of += map(t.ascii, lines)
    t.table("name", [*all_of, t.ascii("something")])
    t.bytes("blank_first", first)
    t.bytes("blank_symbols", [SYMBOLS.index({**BLANKS, **OWN}[k]) for k in names])
    t.lines.append("blank_says: .byte " + ",".join(f"{v} - names" for v, _ in names.values()))
    t.lines.append(f"NOTHING = {len(all_of)}")

    # the upper half of the screen, and the bag
    t.table("place_title", [t.ascii(TITLES[p]) for p in PLACES] + [t.ascii(HELP)])
    t.lines.append(f"T_HELP = {len(PLACES)}")
    pic = lambda name: "PIC_" + name.upper()
    t.bytes("place_picture", [pic("back_" + p) for p in PLACES])
    t.bytes("who_picture", map(pic, WHO))
    t.bytes("part_picture", [pic(SHOWN[p][0]) if p in SHOWN else 0xFF for p in PARTS])
    t.bytes("part_backdrop", [pic("back_" + SHOWN[p][1]) if p in SHOWN and SHOWN[p][1] else 0xFF for p in PARTS])
    t.bytes("place_song", ["SONG_" + SONG[p].upper() for p in PLACES])
    t.bytes("end_song", ["SONG_" + END_SONG[e].upper() for e in ENDS])
    for name, s in {**{k: s.center(ROW_COLS) for k, s in TITLE_LINES.items()}, "T_ASK": "Who are you?".center(ROW_COLS), "T_EMPTY": " Your bag is empty.",
                    "T_NEED": "  You need   or more.", "T_NEED_10": "  You need    or more.", "T_YES": "Yes!", "T_NO": "No."}.items():
        t.lines.append(f"{name} = {t.ascii(s)}")
    t.table("name_item", [t.ascii(i.capitalize()) for i in ITEMS])
    t.table("name_friend", [t.ascii({"woman": "old woman"}.get(w, w).capitalize()) for w in WHO])
    t.lines.append("letters: .byte " + ",".join(str(ord(c)) for c in SYMBOLS))


def constants():
    card = CARDS.index
    assert CARDS[card("fighter"):][:4] == list(W.HEROES) and CARDS[card("bell"):][:3] == list(W.LOST)
    turns = ["pick", "say", "well", "badly"]
    assert CARDS[card("turn:pick"):][:4] == ["turn:" + x for x in turns] and CARDS[card("part:" + PARTS[0]):][:len(PARTS)] == ["part:" + p for p in PARTS]
    assert CARDS[card("has:torch"):] == ["has:" + i for i in ITEMS]
    out = {"C_HERO": card("fighter"), "C_LOST": card("bell"), "C_SECRET": card(W.SECRETS[0]), "C_KNOWS": card("knows"),
           "C_HURT": card("hurt"), "C_COLD": card("cold"), "C_PROMISE": card("promise"), "C_OWES": card("owes"), "C_MUTE": card("mute"),
           "C_SUSPECT": card("suspect:friend"), "C_TURN": card("turn:pick"), "C_PART": card("part:" + PARTS[0]),
           "C_WHO": card("who:" + WHO[0]), "C_FRIEND": card("friend:" + WHO[0]), "C_REWARD": card("reward:" + REWARDS[0]), "C_HAS": card("has:torch"),
           "PICK": 0, "SAY": 1, "WELL": 2, "BADLY": 3}
    out |= {"P_" + p.upper().replace(" ", "_"): i for i, p in enumerate(PARTS)}
    out |= {"P_EVENTS": PARTS.index(next(iter(EVENTS))), "P_TROUBLES": PARTS.index(next(iter(TROUBLES))), "P_ENDS": PARTS.index(ENDS[0])}
    assert PARTS[out["P_ENDS"]:][:len(ENDS)] == ENDS
    out |= {"X_" + f.upper(): i for i, f in enumerate(FACTS)} | {"FACTS": len(FACTS), "GOLD": GOLD, "NOT": NOT}
    out |= {"D_" + d.upper().replace(" ", "_"): 0x70 + i for i, d in enumerate(DEEDS)}
    out |= {"R_" + r.upper(): i for i, r in enumerate(REWARDS)}
    out |= {"AT_" + p.upper(): i for i, p in enumerate(PLACES)}
    out |= {"END_DEAD": ENDS.index("dead"), "ITEMS": len(ITEMS), "PEOPLE": len(WHO), "EVENTS": len(EVENTS), "TROUBLES": len(TROUBLES),
            "HEROES": len(W.HEROES), "WOLF": WHO.index("wolf"), "MOST_HEARTS": MOST_HEARTS, "WEARY": WEARY, "LUCK": LUCK,
            "LETTER_A": SYMBOLS.index("a"), "BLANK_KINDS": len(BLANKS) + len(OWN)}
    assert P.ANIMALS == {"wolf"}
    assert all(list(LETTER[k].values()) == list("abcdefghijklmnopqrstuvwxyz")[:len(LETTER[k])] for k in LETTER)
    assert list(LETTER["next"]) == [*EVENTS, *WHO, "return"] == list(LETTER["helper"])
    return out


def screen():
    """Where things are."""
    _, _, r, b = BOX
    at = lambda y: 0x2000 + y * 32 + ROW_X
    return {"ROW_COLS": ROW_COLS, "TEXT_COLS": ROW_COLS - 2, **{f"ROW{i}": at(y) for i, y in enumerate(TEXT_ROWS)},
            "DOTS_AT": 0x2000 + (b - 1) * 32 + r - 4, "STATE_AT": at(HUD_ROW), "ASK_AT": at(ASK_ROW),
            "PRESS_AT": at(PRESS_ROW), "MUSIC_AT": at(MUSIC_ROW)}


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    t = Text()
    world(t)
    (out / "names.inc").write_text("; generated by rpg/rom/data.py\n" + "".join(
        f"{k:<16} = {v}\n" for k, v in (constants() | screen()).items()))
    (out / "data.inc").write_text("; generated by rpg/rom/data.py\n" + "\n".join(t.lines) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
