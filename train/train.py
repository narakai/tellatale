#!/usr/bin/env python3
"""Train the old man.   .venv/bin/python train/train.py --name main --minutes 45"""
import argparse
import hashlib
import itertools
import math
import random
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import torch
import torch.nn.functional as F

from corpus import CARDS_IN, DEALS, END, MARKS, SYMBOLS, conversation, telling
from model import Nails, OldMan

RUNS = Path(__file__).resolve().parent / "runs"
INDEX = {c: i for i, c in enumerate(SYMBOLS)}
CODES = ["".join(c) for c in itertools.product(*DEALS, "123")]
CODE_AT = {c: i for i, c in enumerate(CODES)}
SUBJECTS = ["", *MARKS.values()]
KNOWN = torch.tensor([[[float(c in code + mark) for c in CARDS_IN] for mark in SUBJECTS] for code in CODES])


def stream(seed):
    """Endless (input, target, keep-state, is his letter, counts-in-loss (2: a telling one), story and
    stage, subject). Only his own letters count."""
    rng = random.Random(seed)
    while True:
        text, his, known = "", [], []
        for topic, kind, code, q, r in conversation(rng):
            heard = q + END
            known += [(CODE_AT[code[:5]], SUBJECTS.index(code[5:]))] * (len(heard) + len(r) + 1)
            text += heard + r + "\n"
            tell = telling(topic, kind, code, r)
            his += [0] * len(heard) + [2 if i in tell else 1 for i in range(len(r) + 1)]
        ids = [INDEX[c] for c in text]
        for i in range(len(ids) - 1):
            yield ids[i], ids[i + 1] if his[i + 1] else 0, i > 0, his[i] > 0, his[i + 1], *known[i]


ROWS, LENGTH, POOLS, COLUMNS = 512, 2048, 60, 7     # 60 pools of a million letters


def letters(job):
    seed, n = job
    s = stream(seed)
    return bytes(v for _ in range(n) for v in next(s))


def dataset(device, exam=256):
    """Generated once per version of the corpus, on all cores, then read from disk."""
    source = (Path(__file__).parent / "corpus.py").read_bytes() + b"%d pools, %d columns" % (POOLS, COLUMNS)
    tag = hashlib.sha256(source).hexdigest()[:12]
    path = RUNS / f"data-{tag}.pt"
    if not path.exists():
        parts = 8
        jobs = [(1000 + i, ROWS * LENGTH // parts) for i in range((POOLS + 1) * parts)]
        with ProcessPoolExecutor() as ex:
            raw = b"".join(ex.map(letters, jobs))
        torch.save(torch.frombuffer(bytearray(raw), dtype=torch.uint8).reshape(POOLS + 1, ROWS, LENGTH, COLUMNS), path)
    blocks = []
    for p in torch.load(path):
        p = p.permute(2, 1, 0).contiguous()
        fresh = (p[2] == 0).cumsum(0) > 0               # a row may open in mid-conversation
        p[4] *= fresh
        blocks.append(tuple(p.to(device)))              # bytes, unpacked a block at a time
    test = tuple(v[:exam] for v in blocks.pop())
    return blocks, test


def loss_on(model, block, h=None, heed=1):
    """heed: how much more a telling letter counts."""
    x, y, keep, talk, score, code, mark = block
    x, y, code, mark = x.int(), y.long(), code.int(), mark.int()
    keep, talk = keep.float().unsqueeze(-1), talk.float().unsqueeze(-1)
    story = KNOWN.to(x.device)[code, mark]
    logits, h = model(x, keep, talk, story, h)
    score = score.flatten()
    score = (score > 0) + (heed - 1) * (score > 1)
    ce = F.cross_entropy(logits.flatten(0, 1), y.flatten(), reduction="none")
    return (ce * score).sum() / score.sum(), h


@torch.no_grad()
def bits(model, test):
    return loss_on(model, test)[0].item() / math.log(2)


def save(model, name, v):
    torch.save({"model": model.state_dict(), "hidden": model.hidden, "reach": model.reach,
                "cards": CARDS_IN, "symbols": SYMBOLS, "end": END, "bits": v}, RUNS / f"{name}.pt")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", default="main")
    p.add_argument("--minutes", type=float, default=30)
    p.add_argument("--hidden", type=int, default=224)
    p.add_argument("--reach", type=int, default=3)
    p.add_argument("--time", type=int, default=64)
    p.add_argument("--lr", type=float, default=0.01)
    p.add_argument("--device", default="mps")
    p.add_argument("--plan", type=float, nargs=3, default=(0.1, 0.2, 0.9), metavar="T",
                   help="when rounding starts, when nailing starts, when every weight is nailed")
    p.add_argument("--heed", type=float, default=1, help="how much more the letters count that tell one deal from another")
    p.add_argument("--story", type=float, default=1, help="learning rate of the story cards and subjects, as a multiple")
    p.add_argument("--floor", type=float, default=0.8, help="learning rate while weights are being nailed, as a share of --lr")
    p.add_argument("--bend", type=float, default=1.5, help="higher: the last weights are nailed more slowly")
    a = p.parse_args()
    torch.manual_seed(0)
    torch.set_num_threads(2)
    RUNS.mkdir(exist_ok=True)

    model = OldMan(len(SYMBOLS), len(CARDS_IN), a.hidden, a.reach).to(a.device)
    rest = [w for w in model.parameters() if w is not model.story_e]
    opt = torch.optim.Adam([{"params": rest, "times": 1}, {"params": [model.story_e], "times": a.story}], a.lr, betas=(0.9, 0.99))
    nails = Nails(model.ternary_weights())
    pools, test = dataset(a.device)
    turn, t, h = 0, 0, None

    limit, start, step, best = a.minutes * 60, time.time(), 0, 9.0
    last = start
    while True:
        done = min(1.0, (time.time() - start) / limit)
        ramp = lambda t0, t1: min(1.0, max(0.0, (done - t0) / (t1 - t0)))
        model.hard = ramp(a.plan[0], a.plan[1])
        nailed = 1 - (1 - ramp(a.plan[1], a.plan[2])) ** a.bend         # slower towards the end
        if nailed and step % 20 == 0:
            nails.drive(nailed)
        for g in opt.param_groups:
            g["lr"] = g["times"] * a.lr * min(1, (step + 1) / 200) * max(0.5 * (1 + math.cos(math.pi * done)),
                                                            0.01 + a.floor * (1 - ramp(a.plan[2], 1)))
        if t + a.time > LENGTH:
            turn, t, h = turn + 1, 0, None
        block = tuple(v[t:t + a.time] for v in pools[turn % POOLS])
        loss, h = loss_on(model, block, h, a.heed)
        h, t = tuple(v.detach() for v in h), t + a.time
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        nails.hold()
        step += 1
        if step % 8 == 0:
            loss.item()                         # keep the clock honest: the GPU queue runs ahead
        if done >= 1 or time.time() - last > max(15, limit / 20):
            last = time.time()
            v = bits(model, test)
            n, zero = model.ternary_count()
            print(f"{time.time() - start:5.0f}s step {step:6d} train {loss.item() / math.log(2):.3f} "
                  f"test {v:.3f} bits/letter  rounded {model.hard:.0%} nailed {nailed:.0%} zeros {zero:.0%}", flush=True)
            if (nailed == 1 or a.plan[2] > 1) and v < best:
                best = v
                save(model, a.name, v)
        if done >= 1:
            break
    print(f"best {best:.3f} bits/letter, {n} ternary weights, {step} steps")


if __name__ == "__main__":
    main()
