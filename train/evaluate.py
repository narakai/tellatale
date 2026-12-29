#!/usr/bin/env python3
"""Judge the exported model.   .venv/bin/python train/evaluate.py [run]

Checks the plain-integer reference against the network, then lets the model hold
thousands of conversations and compares every answer with the script.
"""
import random
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from corpus import (CLOSE, MARKS, MORE, OPEN, STORIES, SYMBOLS, TOPICS, WHY, after, conversation,  # noqa: E402
                    deal, every_line, fits, lines_for, presets, subject, typo)
from oldman import MAX_REPLY, OldMan as Reference  # noqa: E402

AT = {c: i for i, c in enumerate(SYMBOLS)}
CLOSERS = sorted({deal(c, s) for c in CLOSE for s in STORIES})


class Batch:
    """The integer model, many conversations at once."""

    def __init__(self, ref):
        self.ref = ref
        to = lambda rows: torch.tensor([[(j in p) - (j in m) for j in range(ref.hidden)]
                                        for p, m in ((set(p), set(m)) for p, m in rows)], dtype=torch.float32).T
        self.gw, self.cw, self.ow = to(ref.gate_w), to(ref.cand_w), to(ref.out_w)
        self.gg, self.cg = to(ref.gate_g), to(ref.cand_g)
        table = lambda v: torch.tensor(v, dtype=torch.float32)
        self.ge, self.ce, self.ob = table(ref.gate_e), table(ref.cand_e), table(ref.out_b)
        self.gr, self.cr, self.gb, self.cb = map(table, (ref.gate_r, ref.cand_r, ref.gate_b, ref.cand_b))
        self.pair = table(ref.pair)
        self.gt, self.th = table(ref.gate_thresholds), table(ref.thresholds)
        self.blend = table(ref.blend)
        self.gs, self.cs = table(ref.gate_s), table(ref.cand_s)
        self.noise = torch.tensor(ref.noise, dtype=torch.float32)
        self.keep, self.on, self.steps, self.low, self.high = 0.0, 0.0, 0, 0, 0

    def listen(self, codes):
        known = torch.tensor([[float(c in code) for c in self.ref.cards] for code in codes])
        return (known @ self.gs).clamp(-127, 127), (known @ self.cs).clamp(-127, 127)

    def think(self, h, story):
        return tuple((s + h @ w + b).clamp(-127, 127) for s, w, b in zip(story, (self.gg, self.cg), (self.gb, self.cb)))

    def scores(self, h, last, now):
        return h @ self.ow + self.ob + self.pair[last, now]

    def fresh(self, n):
        return torch.full((n, self.ref.hidden), float(self.ref.start))

    def feed(self, h, x, gist):
        g, c = h @ self.gw + self.gr + self.ge[x] + gist[0], h @ self.cw + self.cr + self.ce[x] + gist[1]
        keep = (g.unsqueeze(-1) >= self.gt).sum(-1)
        self.keep += (keep == len(self.gt)).float().mean().item()
        self.on += (h != self.ref.start).float().mean().item()
        self.steps += 1
        self.low = min(self.low, g.min().item(), c.min().item())
        self.high = max(self.high, g.max().item(), c.max().item())
        return self.blend[keep, h.long(), (c.unsqueeze(-1) >= self.th).sum(-1)]

    def answer(self, h, codes, heard, gen):
        """heard: one question with its end each. Returns (answers, new state)."""
        story = self.listen(codes)
        n, width = len(heard), max(map(len, heard))
        ids = torch.tensor([[AT[c] for c in q.ljust(width, "\n")] for q in heard])
        ends = torch.tensor(list(map(len, heard)))
        for t in range(width):
            h = torch.where((t < ends).unsqueeze(1), self.feed(h, ids[:, t], story), h)
        gist = self.think(h, story)
        out, live = [""] * n, torch.ones(n, dtype=torch.bool)
        last, now = ids[torch.arange(n), ends - 2], torch.zeros(n, dtype=torch.long)
        for _ in range(MAX_REPLY):
            s = self.scores(h, last, now)
            x = (s + self.noise[torch.randint(256, s.shape, generator=gen)]).argmax(1)
            h = torch.where(live.unsqueeze(1), self.feed(h, x, gist), h)
            last, now = now, x
            live &= x != 0
            for i in live.nonzero().flatten().tolist():
                out[i] += SYMBOLS[x[i]]
            if not live.any():
                break
        return out, h


def check(ref, batch, name):
    """Same letters in, same state out: reference, batch and (if named) the trained network."""
    rng, net = random.Random(7), None
    if name:
        from export import load
        net, _ = load(name)
    for _ in range(12):
        talk, text, his, known = conversation(rng), "", [], []
        ref.reset()
        h = batch.fresh(1)
        for _, _, code, q, r in talk:
            for part, mine in ((q + ref.end, 0), (r + "\n", 1)):
                gist = batch.think(h, gist) if mine else batch.listen([code])
                ref.think() if mine else ref.listen(code)
                known += [[[float(c in code) for c in ref.cards]]] * len(part)
                text, his = text + part, his + [mine] * len(part)
                for c in part:
                    ref.feed(c)
                    h = batch.feed(h, torch.tensor([AT[c]]), gist)
                    assert h[0].int().tolist() == ref.h, "batch differs from reference"
        assert batch.scores(h, [ref.last], [ref.now])[0].int().tolist() == ref.scores()
        if net:
            with torch.no_grad():
                ids = torch.tensor([[AT[c]] for c in text])
                logits, (last, *_) = net(ids, torch.ones(len(ids), 1, 1), torch.tensor(his).float().view(-1, 1, 1), torch.tensor(known))
            assert (last[0] + ref.start).int().tolist() == ref.h, "export differs from training"
            assert (logits[-1, 0] / net.out_s.exp()).round().int().tolist() == ref.scores()
    print("reference   matches the batched model" + (f" and the trained network '{name}'" if name else "") +
          " on 12 conversations")


def strip(text):
    """Remove the optional opener and closer."""
    for o in OPEN:
        if text.startswith(o + " ") and len(text) > len(o) + 1:
            text = text[len(o) + 1:]
            break
    for c in CLOSERS:
        if text.endswith(" " + c):
            return text[:-len(c) - 1]
    return text


class Judge:
    def __init__(self):
        self.all = every_line()
        self.words = set(re.findall(r"[a-zI']+", " ".join(list(self.all) + OPEN + CLOSERS)))

    def __call__(self, topic, kind, code, answer):
        core, right = strip(answer), lines_for(topic, kind, code)
        words = re.findall(r"[a-zI']+", answer)
        exact = core in right
        near = max(SequenceMatcher(None, core, l).ratio() for l in right)
        verbatim = core in self.all
        other = [l for s in STORIES if s != code[:4] for l in lines_for(topic, kind, s + code[4])]
        return {"right": exact or near > 0.75 and not verbatim, "as written": verbatim,
                "wrong story": not exact and core in other,
                "words": sum(w in self.words for w in words) / max(1, len(words)), "fits": fits(answer)}


def judge(batch, talks, seed=0):
    """talks: lists of (topic, kind, code, question), all the same length. Scores every turn."""
    gen, rate = torch.Generator().manual_seed(seed), Judge()
    h, turns, answers, about = batch.fresh(len(talks)), [], [], [None] * len(talks)
    for i in range(len(talks[0])):
        codes = [t[i][2] + MARKS.get(b, "") for t, b in zip(talks, about)]
        about = [subject(b, t[i][3], t[i][2][:4]) for t, b in zip(talks, about)]
        said, h = batch.answer(h, codes, [t[i][3] + batch.ref.end for t in talks], gen)
        turns.append([rate(*t[i][:3], a) for t, a in zip(talks, said)])
        answers.append(said)
    return turns, answers


def share(rows, key):
    return sum(r[key] for r in rows) / len(rows)


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else None
    torch.set_num_threads(4)
    rng = random.Random(5)
    ref = Reference()
    check(ref, Batch(ref), name)
    batch = Batch(ref)

    menu = []
    for t in TOPICS:
        for g in "123":
            for story in rng.sample(STORIES, 18):
                menu.append([(t, "say", story + g, rng.choice(presets(t, story)))])
    typed = [[(t, k, s, typo(rng, q))] for ((t, k, s, q),) in menu if len(q) > 4]
    follow = []
    for ((t, _, s, q),) in rng.sample(menu, 800):
        s2 = after(t, "say", s)
        kind = rng.choice(("why", "more"))
        t2 = rng.choice(TOPICS[t]["next"])
        follow.append([(t, "say", s, q), (t, kind, s2, rng.choice(WHY if kind == "why" else MORE)),
                       (t2, "say", s2, rng.choice(presets(t2, s2[:4])))])
    single, shown = judge(batch, menu)
    slip, _ = judge(batch, typed)
    chain, talk = judge(batch, follow)
    print(f"\n{'':<28}{'right answer':>13}{'wrong story':>13}{'real words':>12}{'as written':>12}{'fits box':>10}")
    for label, rows in (("menu question", single[0]), ("the same with a typo", slip[0]),
                        ("then 'why?' or 'more'", chain[1]), ("then the next question", chain[2])):
        print(f"{label:<28}{share(rows, 'right'):>13.1%}{share(rows, 'wrong story'):>13.1%}{share(rows, 'words'):>12.1%}"
              f"{share(rows, 'as written'):>12.1%}{share(rows, 'fits'):>10.1%}")
    for s in "123":
        rows = [r for (m,), r in zip(menu, single[0]) if m[2][4] == s]
        print(f"  menu, stage {s:<15}{share(rows, 'right'):>13.1%}")
    worst = sorted((share([r for (m,), r in zip(menu, single[0]) if m[0] == t], "right"), t) for t in TOPICS)[:5]
    print("weakest topics    " + ", ".join(f"{t} {v:.0%}" for v, t in worst))

    nonzero = lambda rows: sum(len(p) + len(m) for p, m in rows)
    gate, cand, out = nonzero(ref.gate_w), nonzero(ref.cand_w), nonzero(ref.out_w)
    gist = nonzero(ref.gate_g) + nonzero(ref.cand_g)
    total = 4 * ref.hidden ** 2 + len(SYMBOLS) * ref.hidden
    keep, on = batch.keep / batch.steps, batch.on / batch.steps
    print(f"\nweights     {total} ternary, {(gate + cand + gist + out) / total:.0%} nonzero")
    print(f"state       {ref.hidden} values of 0-{len(ref.thresholds)}, {on:.0%} away from the middle, {keep:.0%} kept whole each letter")
    print(f"sums        {batch.low:.0f} to {batch.high:.0f}")
    print(f"additions   {gate + cand + out} a letter, {gate + (1 - keep) * cand + out:.0f} if kept units skip theirs; "
          f"{gist} once a question")

    print("\nsamples, three turns each")
    for i in rng.sample(range(len(follow)), 5):
        for (_, _, s, q), a in zip(follow[i], (t[i] for t in talk)):
            print(f"  {s}> {q:<24}{a}")
        print()
    odd = [a for a, r in zip(shown[0], single[0]) if not r["as written"]]
    print("lines he made up\n" + "\n".join("  " + a for a in rng.sample(odd, min(8, len(odd)))))


if __name__ == "__main__":
    main()
