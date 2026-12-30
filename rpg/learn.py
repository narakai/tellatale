#!/usr/bin/env python3
"""Train the network of the old man on the second tale, and examine it.

    .venv/bin/python rpg/learn.py --name rpg --steps 36000      train, then freeze to integers
    .venv/bin/python rpg/learn.py --mend rpg --name rpg-m --steps 40000 --lr 0.004 --heed 1
    .venv/bin/python rpg/learn.py --exam rpg                    the three papers, with the integers

The network, the nails and the integer arithmetic are those of train/ and scripts/. Only the
cards are new: here every turn has its own set of them. They say all he needs to know, so he
starts every turn with an empty head, and turns can be practised as often as they need it.
"""
import argparse
import collections
import contextlib
import hashlib
import io
import json
import math
import os
import random
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "train"), str(ROOT / "scripts")]

import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

from game import REMEMBERS, fits  # noqa: E402
from model import Nails, OldMan  # noqa: E402
from tale import CARDS, END, LETTER, SYMBOLS, WITHHELD, code, Speller, conversation, mind, said, turn, weighty  # noqa: E402

RUNS = ROOT / "train/runs"
WEAK = RUNS / "rpg-weak.json"                       # places to practise more, from --practise
INDEX = {c: i for i, c in enumerate(SYMBOLS)}
ROWS, LENGTH, POOLS, PARTS = 512, 2048, 60, 8       # 60 pools of a million letters
WIDTH = (len(CARDS) + 7) // 8                       # a set of cards, packed
SPELLER = Speller()
MAY = torch.tensor([[c in s for c in SYMBOLS] for s in SPELLER.sets])       # what may come next


# ---------------------------------------------------------------- letters
def surprise(m):
    """Bits in this turn if you know the corpus by heart: nobody can do better."""
    if m.turn == "pick":
        return -math.log2(m.weights[m.lines.index(m.line)] / sum(m.weights))
    cores = [l for l in m.lines if l not in WITHHELD] or m.lines
    p = (1 - REMEMBERS if m.memories else 1) * cores.count(m.raw) / len(cores)
    for first in m.memories:
        fit = [first + " " + c for c in cores if fits(first + " " + c)] or cores
        p += REMEMBERS / len(m.memories) * fit.count(m.raw) / len(fit)
    return -math.log2(p)


def beat(m):
    return m.part, m.turn, m.label


def shares(talks=2500):
    """How many of the turns that come up to practise, so that every place gets practice for what
    there is to learn: the letters of its sentences, names aside, shared with whoever says them, too."""
    rng, seen, says = random.Random(77), collections.Counter(), collections.defaultdict(set)
    for _ in range(talks):
        for m in conversation(rng):
            seen[beat(m)] += 1
            if m.turn != "pick":
                says[beat(m)].update(x for l in m.lines if l not in WITHHELD for x in re.split(r"(?<=[.!?]) ", l))
    common = collections.Counter(x for b in says.values() for x in b)
    rate = {b: sum(len(x) / common[x] for x in xs) ** .8 / seen[b] for b, xs in says.items()}
    enough = sorted(rate.values())[len(rate) * 3 // 4]       # the rarest quarter is practised whenever it comes
    weak = {tuple(b): x for b, x in json.loads(WEAK.read_text())} if WEAK.exists() else {}
    return {b: min(1.0, r / enough) * weak.get(b, 1) for b, r in rate.items()}


def practise(name, talks=6000):
    """Where does he still go wrong? Those places are practised more in the next training: up to
    six times. Asked on games of the corpus, never on the papers of the exam."""
    from exam import Judge
    rng, judge, all_of, wrong = random.Random(4242), Judge(), collections.Counter(), collections.Counter()
    share, ms = shares(), []
    for _ in range(talks):
        ms += [m for m in conversation(rng) if m.turn != "pick" and rng.random() < share.get(beat(m), 1)]
    for m, text in zip(ms, teller(name, 99)([ms])[0]):
        all_of[beat(m)] += 1
        wrong[beat(m)] += bool(judge(m, text) - {"new", "loose"})
    weak = {b: min(6.0, 1 + 30 * (wrong[b] + .2) / (n + 10)) for b, n in all_of.items()}
    old = {tuple(b): x for b, x in json.loads(WEAK.read_text())} if WEAK.exists() else {}
    weak = {b: round(min(8.0, max(x, (x + old.get(b, 1)) / 2)), 2) for b, x in weak.items()}
    WEAK.write_text(json.dumps(sorted(weak.items())))
    print(f"{len(ms)} turns, {sum(wrong.values()) / len(ms):.2%} wrong; to practise most: " +
          ", ".join(f"{'/'.join(b)} x{x}" for b, x in sorted(weak.items(), key=lambda z: -z[1])[:12]))


def letters(job):
    """(letters, card sets, bits, letters that count). A letter: input, target, goes on, is his,
    counts (2: a telling one), which symbols it was chosen from (2 bytes) and which card set (4)."""
    seed, n, share = job
    rng, out, sets, at, floor, said = random.Random(seed), bytearray(), bytearray(), 0, 0.0, 0
    anything = SPELLER.at[frozenset(SYMBOLS)]
    while len(out) < n * 11:
        for m in conversation(rng):
            times = share.get(beat(m), 1)
            times = int(times) + (rng.random() < times % 1)
            if not times:
                continue
            cards, heard, line = turn(m)
            row = bytearray(WIDTH)
            for c in cards:
                row[c >> 3] |= 1 << (c & 7)
            sets += row
            known, k = at.to_bytes(4, "little"), len(heard)
            ids = [INDEX[c] for c in heard + line]
            tell = [True] * len(line) if m.turn == "pick" else weighty(m)
            node = [anything] * len(line) if m.turn == "pick" else SPELLER.path(line[:-1])
            for i in [*range(len(ids) - 1)] * times:
                mine = i + 1 >= k
                out += bytes((ids[i], ids[i + 1] if mine else 0, i > 0, i >= k, (2 if tell[i + 1 - k] else 1) if mine else 0)) + \
                    (node[i + 1 - k] if mine else anything).to_bytes(2, "little") + known
            at += 1
            floor, said = floor + surprise(m) * times, said + len(line) * times
    return bytes(out[:n * 11]), bytes(sets), floor, said


def dataset(device, exam=256):
    """Made once per version of the corpus, on most cores, then read from disk."""
    source = b"".join((HERE / f).read_bytes() for f in ("world.py", "people.py", "game.py", "tale.py")) + \
        Path(__file__).read_text().split("# ---------------------------------------------------------------- training")[0].encode() + \
        (WEAK.read_bytes() if WEAK.exists() else b"")
    path = RUNS / f"rpg-data-{hashlib.sha256(source).hexdigest()[:12]}.pt"
    if not path.exists():
        start = time.time()
        share = shares()
        jobs = [(5000 + i, ROWS * LENGTH // PARTS, share) for i in range((POOLS + 1) * PARTS)]
        xs, sets, base, floor, said = [], [], 0, 0.0, 0
        with ProcessPoolExecutor(max(1, os.cpu_count() - 4)) as ex:
            for raw, s, f, n in ex.map(letters, jobs):
                v = torch.frombuffer(bytearray(raw), dtype=torch.uint8).reshape(-1, 11)
                known = v[:, 7:].contiguous().view(torch.int32) + base
                xs.append((v[:, :5].contiguous(), known, v[:, 5:7].contiguous().view(torch.int16)))
                sets.append(torch.frombuffer(bytearray(s), dtype=torch.uint8).reshape(-1, WIDTH))
                base, floor, said = base + len(sets[-1]), floor + f, said + n
        torch.save({"letters": torch.cat([x[0] for x in xs]).reshape(POOLS + 1, ROWS, LENGTH, 5),
                    "known": torch.cat([x[1] for x in xs]).reshape(POOLS + 1, ROWS, LENGTH),
                    "node": torch.cat([x[2] for x in xs]).reshape(POOLS + 1, ROWS, LENGTH), "sets": torch.cat(sets), "floor": floor / said}, path)
        print(f"{(POOLS + 1) * ROWS * LENGTH / 1e6:.0f} million letters, {base} card sets, made in {time.time() - start:.0f}s", flush=True)
    d = torch.load(path)
    blocks = []
    for p, k, n in zip(d["letters"], d["known"], d["node"]):
        p = p.permute(2, 1, 0).contiguous()
        fresh = (p[2] == 0).cumsum(0) > 0           # a row may open in mid-turn
        p[4] *= fresh
        blocks.append((*(v.to(device) for v in p), k.T.contiguous().to(device), n.T.contiguous().to(device)))
    test = tuple(v[:exam] for v in blocks.pop())
    return blocks, test, d["sets"].to(device), d["floor"]


# ---------------------------------------------------------------- training
def loss_on(model, sets, block, h=None, heed=1, fit=0):
    x, y, keep, talk, score, known, node = block
    bit = torch.arange(len(CARDS), device=x.device)
    story = (sets[known.long()][..., bit >> 3].int() >> (bit & 7) & 1).float()
    logits, h = model(x.int(), keep.float().unsqueeze(-1), talk.float().unsqueeze(-1), story, h)
    logits = logits.masked_fill(~MAY.to(x.device)[node.int()], -1e4)       # the speller holds his hand, here, too
    score = score.flatten()
    score = (score > 0) + (heed - 1) * (score > 1)
    ce = F.cross_entropy(logits.flatten(0, 1), y.long().flatten(), reduction="none")
    loss = (ce * score).sum() / score.sum()
    if fit:                                         # what the cards add up to should fit a byte
        loss = loss + fit * ((story.flatten(0, 1) @ model.story_e * 16).abs() - 110).clamp(min=0).mean()
    return loss, h


@torch.no_grad()
def bits(model, sets, test):
    return loss_on(model, sets, test)[0].item() / math.log(2)


def train(a):
    torch.manual_seed(0)
    torch.set_num_threads(2)
    pools, test, sets, floor = dataset(a.device)
    print(f"{len(CARDS)} cards, {len(sets)} card sets; perfect would be {floor:.3f} bits/letter", flush=True)
    model = OldMan(len(SYMBOLS), len(CARDS), a.hidden).to(a.device)
    rest = [w for w in model.parameters() if w is not model.story_e]
    opt = torch.optim.Adam([{"params": rest, "times": 1}, {"params": [model.story_e], "times": a.story}], a.lr, betas=(0.9, 0.99))
    nails = Nails(model.ternary_weights())
    pool, t, h, step, best = 0, 0, None, 0, 9.0
    start = time.time()
    while True:
        done = step / a.steps
        ramp = lambda t0, t1: min(1.0, max(0.0, (done - t0) / (t1 - t0)))
        model.hard = ramp(a.plan[0], a.plan[1])
        nailed = 1 - (1 - ramp(a.plan[1], a.plan[2])) ** 1.5
        if nailed and step % 20 == 0:
            nails.drive(nailed)
        for g in opt.param_groups:
            g["lr"] = g["times"] * a.lr * min(1, (step + 1) / 200) * max(0.5 * (1 + math.cos(math.pi * done)),
                                                                        0.01 + 0.8 * (1 - ramp(a.plan[2], 1)))
        if t + a.time > LENGTH:
            pool, t, h = pool + 1, 0, None
        loss, h = loss_on(model, sets, tuple(v[t:t + a.time] for v in pools[pool % POOLS]), h, a.heed, 0 if step % 4 else 0.008)
        h, t = tuple(v.detach() for v in h), t + a.time
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        nails.hold()
        step += 1
        if step % 8 == 0:
            loss.item()                             # the GPU queue runs ahead of the clock
        if step == a.steps or step % (a.steps // 25) == 0:
            v = bits(model, sets, test)
            print(f"{time.time() - start:5.0f}s step {step:6d} test {v:.3f} bits/letter, {v - floor:.3f} above perfect  "
                  f"rounded {model.hard:.0%} nailed {nailed:.0%}", flush=True)
            if nailed == 1 and v < best:
                best = v
                torch.save({"model": model.state_dict(), "hidden": a.hidden, "reach": model.reach, "cards": CARDS,
                            "symbols": SYMBOLS, "end": END, "bits": v, "floor": floor}, RUNS / f"{a.name}.pt")
        if step == a.steps:
            break
    print(f"best {best:.3f} bits/letter, {model.ternary_count()[0]} ternary weights, {step} steps", flush=True)
    freeze(a.name)


class Trial:
    """Counts what he says wrong, on practice games that are never in the exam. A smaller loss is
    not always fewer slips, and the slips are what a player sees."""

    def __init__(self, seed=777):
        from exam import Judge
        from tale import drill, play
        rng = random.Random(seed)
        self.judge, self.cache = Judge(), {}
        self.games = [play(rng) for _ in range(300)]
        self.drills = [drill(rng) for _ in range(1500)]

    def __call__(self, ck):
        torch.save(ck, RUNS / "rpg-trial.pt")
        freeze("rpg-trial", quiet=True)
        tell, rate = teller("rpg-trial", 11), []
        for games in (self.games, self.drills):
            wrong = turns = 0
            for g, answers in zip(games, tell(games)):
                for m, text in zip(g, answers):
                    if m.turn != "pick":
                        turns += 1
                        k = m.raw, m.part, m.turn, m.label, tuple(m.lines), m.line, text, m.cards
                        if k not in self.cache:
                            self.cache[k] = bool(self.judge(m, text) - {"new", "loose"})
                        wrong += self.cache[k]
            rate.append(wrong / turns)
        torch.set_num_threads(2)
        return rate


def mend(a):
    """Nailing costs accuracy: the last weights are nailed wherever they happen to be. So, round
    after round: free some, let them learn among the nailed ones, nail them again, keep what is better."""
    torch.manual_seed(1)
    torch.set_num_threads(2)
    pools, test, sets, floor = dataset(a.device, ROWS)
    ck = torch.load(RUNS / f"{a.mend}.pt")
    assert ck["cards"] == CARDS and ck["symbols"] == SYMBOLS
    model = OldMan(len(SYMBOLS), len(CARDS), ck["hidden"], ck["reach"]).to(a.device)
    model.load_state_dict(ck["model"])
    copy = lambda: {k: v.clone() for k, v in model.state_dict().items()}
    nails, good, start, span = Nails(model.ternary_weights()), copy(), time.time(), a.time
    trial = Trial()
    slips = trial(ck)
    best = sum(slips)
    print(f"start {bits(model, sets, test) - floor:.4f} above perfect, wrong in tales {slips[0]:.2%}, in drills {slips[1]:.2%}", flush=True)
    torch.save(ck, RUNS / f"{a.name}.pt")
    kept, rounds = 0, a.steps // a.round
    for n in range(rounds):
        left = 1 - n / rounds                       # bold at first, careful at the end
        share, lr = a.share * (.4 + .6 * left), a.lr * (.3 + .7 * left)
        opt, t = torch.optim.Adam(model.parameters(), lr, betas=(0.9, 0.99)), LENGTH
        nails.release(share)
        for step in range(a.round):
            part = step / a.round
            if part > 0.3 and step % 10 == 0:
                nails.drive(1 - share * max(0, 1 - (part - 0.3) / 0.5) ** 1.5)
            for g in opt.param_groups:
                g["lr"] = lr * min(1, (step + 1) / 50, (1.02 - part) / 0.3)
            if t + span > LENGTH:
                pool, t, h = pools[random.randrange(POOLS)], 0, None
            loss, h = loss_on(model, sets, tuple(v[t:t + span] for v in pool), h, a.heed, 0 if step % 4 else 0.008)
            h, t = tuple(v.detach() for v in h), t + span
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            nails.hold()
            if step % 8 == 0:
                loss.item()
        v = bits(model, sets, test)
        new = {**ck, "model": copy(), "bits": v, "floor": floor}
        slips = trial(new)
        print(f"{time.time() - start:5.0f}s round {n + 1:3d} {v - floor:.4f} above perfect, wrong in tales {slips[0]:.2%}, "
              f"in drills {slips[1]:.2%}{' kept' if sum(slips) < best else ''}", flush=True)
        if sum(slips) < best:
            good, best, kept = new["model"], sum(slips), kept + 1
            torch.save(new, RUNS / f"{a.name}.pt")
        else:
            model.load_state_dict(good)
    print(f"{kept} of {rounds} rounds kept", flush=True)
    freeze(a.name)


# ---------------------------------------------------------------- integers
def freeze(name, quiet=False):
    import export
    export.CARDS_IN, export.SYMBOLS, export.DEALS = CARDS, SYMBOLS, []
    sys.argv = ["export", name, str(RUNS / f"{name}.json")]
    with contextlib.redirect_stdout(io.StringIO() if quiet else sys.stdout):
        export.main()


def teller(name, seed=0, words=0.35, picks_at=0.6, spell=True, speller=None, margin=None):
    """The integers, as a candidate for the exam: many turns at once."""
    from evaluate import Batch
    from oldman import OldMan as Reference, noise_table
    ref = Reference(RUNS / f"{name}.json")
    ref.score_scale = json.loads((RUNS / f"{name}.json").read_text())["score_scale"]
    assert ref.cards == CARDS and ref.symbols == SYMBOLS
    batch, gen = Batch(ref), torch.Generator().manual_seed(seed)
    torch.set_num_threads(4)
    tables = [torch.tensor(noise_table(ref.score_scale, t), dtype=torch.float32) for t in (words, picks_at)]
    noise = lambda s, t=0: tables[t][torch.randint(256, s.shape, generator=gen)]

    speller, masks, anything = speller or SPELLER, {}, torch.zeros(len(SYMBOLS))

    def mask(text):
        may = speller.allowed(text)
        if may not in masks:
            masks[may] = torch.tensor([0.0 if c in may else -1e5 for c in SYMBOLS])
        return masks[may]

    def turns(h, ms):
        """One turn of every game. What he picks is noted, but the tale goes on as it was dealt."""
        n, heard = len(ms), [code(m.label) + END for m in ms]
        known = torch.tensor([[float(c in known) for c in CARDS] for known in map(mind, ms)])
        story = (known @ batch.gs).clamp(-127, 127), (known @ batch.cs).clamp(-127, 127)
        ids = torch.tensor([[INDEX[c] for c in q.ljust(max(map(len, heard)), "\n")] for q in heard])
        ends = torch.tensor([len(q) for q in heard])
        for t in range(ids.shape[1]):
            h = torch.where((t < ends).unsqueeze(1), batch.feed(h, ids[:, t], story), h)
        gist = batch.think(h, story)
        out, live = [""] * n, torch.ones(n, dtype=torch.bool)
        last, now = ids[torch.arange(n), ends - 2], torch.zeros(n, dtype=torch.long)
        picks = [m.turn == "pick" for m in ms]
        for i in range(110):                        # the box holds fewer: too long is a mistake, not cut off
            s = batch.scores(h, last, now)
            plain, s, wide = s, s + noise(s), s + noise(s, 1)
            if i < 2 and any(picks):
                for j, m in enumerate(ms):
                    if picks[j] and i == 0:
                        out[j] = max(m.lines, key=lambda l: wide[j, INDEX[LETTER[m.part][l]]].item())
                        s[j, INDEX[LETTER[m.part][m.line]]] = 1e6
                    elif picks[j]:
                        s[j, 0] = 1e6
            if spell:
                s = s + torch.stack([anything if p else mask(o) for o, p in zip(out, picks)])
            if margin and spell:                    # a letter far behind the best one is never a matter of taste
                may = s > -5e4
                best = plain.masked_fill(~may, -1e9).max(1, keepdim=True).values
                s = s.masked_fill((plain < best - margin / ref.score_scale) & ~torch.tensor(picks).unsqueeze(1), -1e5)
            x = s.argmax(1)
            h = torch.where(live.unsqueeze(1), batch.feed(h, x, gist), h)
            last, now = now, x
            live &= x != 0
            for j in live.nonzero().flatten().tolist():
                if not picks[j]:
                    out[j] += SYMBOLS[x[j]]
            if not live.any():
                break
        return [o if p else said(m, o) for m, o, p in zip(ms, out, picks)]

    def tell(games):
        at = sorted(((len(m.heard), k, i) for k, g in enumerate(games) for i, m in enumerate(g)))
        answers = [[""] * len(g) for g in games]
        for n in range(0, len(at), 512):
            some = at[n:n + 512]
            for (_, k, i), o in zip(some, turns(batch.fresh(len(some)), [games[k][i] for _, k, i in some])):
                answers[k][i] = o
        return answers
    tell.batch, tell.ref = batch, ref
    return tell


def check(name, tell, talks=12):
    """Same letters in, same state out: plain integers, many at once, and the trained network."""
    import export
    export.CARDS_IN, export.SYMBOLS = CARDS, SYMBOLS
    net, _ = export.load(name)
    ref, batch, rng = tell.ref, tell.batch, random.Random(7)
    for m in [m for _ in range(talks) for m in conversation(rng)][:40]:
        ref.reset()
        _, heard, line = turn(m)
        h, known = batch.fresh(1), [[[float(c in mind(m)) for c in CARDS]]] * len(heard + line)
        for part, mine in ((heard, 0), (line, 1)):
            gist = batch.think(h, gist) if mine else batch.listen([mind(m)])
            ref.think() if mine else ref.listen(mind(m))
            for c in part:
                ref.feed(c)
                h = batch.feed(h, torch.tensor([INDEX[c]]), gist)
            assert h[0].int().tolist() == ref.h, "many at once differ from plain integers"
        assert batch.scores(h, [ref.last], [ref.now])[0].int().tolist() == ref.scores()
        with torch.no_grad():
            ids = torch.tensor([[INDEX[c]] for c in heard + line])
            his = torch.tensor([0.0] * len(heard) + [1.0] * len(line)).view(-1, 1, 1)
            _, (last, *_) = net(ids, torch.ones(len(ids), 1, 1), his, torch.tensor(known))
        assert (last[0] + ref.start).int().tolist() == ref.h, "integers differ from training"
    print(f"integers agree with the trained network on 40 turns", flush=True)


def examine(name, quick=1, show=14):
    from exam import Judge, examine, papers, report
    tell = teller(name)
    check(name, tell)
    sheets = papers(quick) if quick > 1 else papers()
    told, start = {}, time.time()

    def candidate(games):
        out = tell(games)
        told[id(games)] = out
        return out
    report(examine(candidate, sheets))
    print(f"\n{time.time() - start:.0f}s. Mistakes, as they come:")
    judge, shown, lines = Judge(), collections.Counter(), []
    for paper, games in sheets.items():
        for g, answers in zip(games, told[id(games)]):
            for m, text in zip(g, answers):
                for k in (judge(m, text) - {"new", "loose"}) if m.turn != "pick" else ():
                    if shown[k] < max(2, show // 5):
                        shown[k] += 1
                        lines.append(f"  {k:<13}{m.part}/{m.turn} {'[' + m.heard + '] ' if m.heard else ''}{text!r}   (as dealt: {m.line!r})")
    print("\n".join(sorted(lines)))
    (RUNS / f"{name}.said.json").write_text(json.dumps({p: told[id(g)] for p, g in sheets.items()}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--exam", metavar="RUN")
    p.add_argument("--mend", metavar="RUN", help="improve this run, write to --name")
    p.add_argument("--practise", metavar="RUN", help="find out what this run should practise more")
    p.add_argument("--round", type=int, default=1000, help="steps in a round of mending")
    p.add_argument("--share", type=float, default=0.2, help="of the weights, free in a round")
    p.add_argument("--quick", type=int, default=1, help="a share of the exam: 1/N")
    p.add_argument("--name", default="rpg")
    p.add_argument("--steps", type=int, default=12000, help="about 17 a second, if the machine is free")
    p.add_argument("--hidden", type=int, default=224)
    p.add_argument("--time", type=int, default=64)
    p.add_argument("--lr", type=float, default=0.01)
    p.add_argument("--heed", type=float, default=2)
    p.add_argument("--story", type=float, default=4)
    p.add_argument("--plan", type=float, nargs=3, default=(0.2, 0.3, 0.9))
    p.add_argument("--device", default="mps")
    a = p.parse_args()
    examine(a.exam, a.quick) if a.exam else practise(a.practise) if a.practise else mend(a) if a.mend else train(a)


if __name__ == "__main__":
    main()
