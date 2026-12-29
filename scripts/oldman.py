#!/usr/bin/env python3
"""The old man in plain integers: the reference the 6502 version must match bit for bit.

Standard library only, and no multiplication in the network itself.

    python3 scripts/oldman.py                    chat; the story is dealt at random
    python3 scripts/oldman.py "where is the key?"

In the chat, a line such as BEHK1 sets the deal and the stage (see train/corpus.py).
In the code, a sign after it is the subject that "why?" is about: BEHK1h.
"""
import json
import math
import random
import re
import sys
from pathlib import Path

MODEL = Path(__file__).resolve().parent.parent / "model/oldman.json"
MAX_REPLY = 96                          # the dialogue box


def noise_table(scale, temperature):
    """256 Gumbel values in score units. Adding one to every score and taking the
    largest samples the softmax, so the ROM needs no exponentials."""
    return [round(-math.log(-math.log((i + 0.5) / 256)) * temperature / scale) for i in range(256)]


class Dice:
    """The ROM's random numbers ("XABC"), so that both can be dealt the same luck."""

    def __init__(self, *state):
        self.x, self.a, self.b, self.c = state

    def randrange(self, _=256):
        self.x = self.x + 1 & 255
        self.a ^= self.c ^ self.x
        self.b = self.b + self.a & 255
        self.c = self.c + (self.b >> 1) & 255 ^ self.a
        return self.c


def clamp(v):
    return max(-127, min(127, v))


def blend_table(parts, top):
    """blend[k][old][new]: k parts of the old value and the rest of the new, rounded."""
    return [[[(k * h + (parts - k) * c + parts // 2) // parts for c in range(top + 1)]
             for h in range(top + 1)] for k in range(parts + 1)]


class OldMan:
    def __init__(self, path=MODEL, temperature=0.35):
        m = json.loads(Path(path).read_text())
        self.symbols, self.hidden, self.thresholds = m["symbols"], m["hidden"], m["thresholds"]
        self.deals = m["deals"]
        self.gate_thresholds = m["gate_thresholds"]
        self.pair = m["pair"]                  # what tends to follow the last two letters
        self.blend = blend_table(len(self.gate_thresholds), len(self.thresholds))
        self.cards = m["cards"]
        self.end = m.get("end", "\n")          # after a question: newlines, a moment to think
        self.index = {c: i for i, c in enumerate(self.symbols)}
        for name in ("gate_w", "cand_w", "gate_g", "cand_g", "out_w"):
            rows = m[name]
            setattr(self, name, [([j for j, c in enumerate(r) if c == "+"],
                                  [j for j, c in enumerate(r) if c == "-"]) for r in rows])
        self.start = m["start"]
        for name in ("gate_e", "cand_e", "gate_s", "cand_s", "gate_r", "cand_r", "gate_b", "cand_b", "out_b"):
            setattr(self, name, m[name])
        self.noise = noise_table(m["score_scale"], temperature)
        self.reset()

    def reset(self):
        self.h = [self.start] * self.hidden
        self.last = self.now = 0

    def listen(self, code):
        """While a question comes in he only has the story in mind, such as BEHK1."""
        known = [self.cards.index(c) for c in code]
        self.gate_c, self.cand_c = ([clamp(sum(column)) for column in zip(*(table[k] for k in known))]
                                    for table in (self.gate_s, self.cand_s))

    def think(self):
        """The question is over: boil the state down to the gist of the coming reply."""
        self.gate_c = [clamp(c + self.dot(row) + b) for c, row, b in zip(self.gate_c, self.gate_g, self.gate_b)]
        self.cand_c = [clamp(c + self.dot(row) + b) for c, row, b in zip(self.cand_c, self.cand_g, self.cand_b)]

    def dot(self, row):
        plus, minus = row
        h = self.h
        return sum(h[j] for j in plus) - sum(h[j] for j in minus)

    def feed(self, symbol):
        x, new = self.index[symbol], []
        for i in range(self.hidden):
            g = self.dot(self.gate_w[i]) + self.gate_r[i] + self.gate_e[x][i] + self.gate_c[i]
            c = self.dot(self.cand_w[i]) + self.cand_r[i] + self.cand_e[x][i] + self.cand_c[i]
            keep, cand = sum(g >= t for t in self.gate_thresholds), sum(c >= t for t in self.thresholds)
            new.append(self.blend[keep][self.h[i]][cand])
        self.h = new
        self.last, self.now = self.now, x

    def scores(self):
        habit = self.pair[self.last][self.now]
        return [self.dot(row) + b + p for row, b, p in zip(self.out_w, self.out_b, habit)]

    def choose(self, rng):
        noisy = [v + self.noise[rng.randrange(256)] for v in self.scores()]
        return self.symbols[noisy.index(max(noisy))]

    def reply(self, question, code, rng=random):
        """Continues the conversation: the state carries over until reset()."""
        self.listen(code)
        for c in question + self.end:
            self.feed(c)
        self.think()
        out = ""
        while len(out) < MAX_REPLY:
            c = self.choose(rng)
            self.feed(c)
            if c == "\n":
                break
            out += c
        return out


def clean(question, symbols):
    q = re.sub(r"\bi\b", "I", question.lower().strip())
    return "".join(c for c in q if c in symbols and c != "\n")


def capitals(text):
    """What the ROM does while printing: capitals for sentences and names."""
    text = re.sub(r"(?<![a-z'])(aldric|pip|gus|bert|fred)(?![a-z])", lambda m: m[0].capitalize(), text)
    return re.sub(r"(^|[.!?] )([a-z])", lambda m: m[1] + m[2].upper(), text)


def main():
    man = OldMan()
    code = "".join(map(random.choice, man.deals)) + "1"
    if len(sys.argv) > 1:
        print(capitals(man.reply(clean(" ".join(sys.argv[1:]), man.symbols), code)))
        return
    sys.path.insert(0, str(MODEL.parent.parent / "train"))
    from corpus import MARKS, subject
    print(f"story {code[:4]}, stage {code[4]}")
    about = None
    while True:
        try:
            q = input("> ")
        except EOFError:
            break
        if len(q) == 5 and all(c in d for c, d in zip(q, man.deals + ["123"])):
            code, about = q, None
            man.reset()
        elif q:
            q, before = clean(q, man.symbols), about
            about = subject(before, q, code[:4])
            if about not in (before, "unknown"):    # a ready-made question on something new: a clear head
                man.reset()
                before = None
            print(capitals(man.reply(q, code + MARKS.get(before, ""))))


if __name__ == "__main__":
    main()
