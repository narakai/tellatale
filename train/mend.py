#!/usr/bin/env python3
"""Mend a finished run.   .venv/bin/python train/mend.py main --minutes 30

Nailing every weight costs accuracy, because the last ones are nailed wherever they happen
to be. So, round after round: free a random share of the weights, let them learn among the
nailed ones, nail them again, and keep the result only if it is better."""
import argparse
import random
import time

import torch

from corpus import CARDS_IN, SYMBOLS
from model import Nails, OldMan
from train import LENGTH, POOLS, RUNS, bits, dataset, loss_on, save

SPAN = 64


def main():
    p = argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("--to", help="write to this run instead of the same one")
    p.add_argument("--minutes", type=float, default=30)
    p.add_argument("--steps", type=int, default=800, help="length of a round")
    p.add_argument("--share", type=float, default=0.2)
    p.add_argument("--lr", type=float, default=0.004)
    p.add_argument("--device", default="mps")
    a = p.parse_args()
    torch.set_num_threads(2)
    ck = torch.load(RUNS / f"{a.name}.pt")
    model = OldMan(len(SYMBOLS), len(CARDS_IN), ck["hidden"], ck["reach"]).to(a.device)
    model.load_state_dict(ck["model"])
    pools, test = dataset(a.device, 1024)
    nails, name = Nails(model.ternary_weights()), a.to or a.name
    good, best = {k: v.clone() for k, v in model.state_dict().items()}, bits(model, test)
    start, rounds = time.time(), 0
    print(f"start {best:.4f} bits/letter", flush=True)
    save(model, name, best)
    while time.time() - start < a.minutes * 60:
        opt = torch.optim.Adam(model.parameters(), a.lr, betas=(0.9, 0.99))
        nails.release(a.share)
        t = LENGTH
        for step in range(a.steps):
            part = step / a.steps
            if part > 0.3 and step % 10 == 0:
                nails.drive(1 - a.share * max(0, 1 - (part - 0.3) / 0.5) ** 1.5)
            for g in opt.param_groups:
                g["lr"] = a.lr * min(1, (step + 1) / 50, (1.02 - part) / 0.2)
            if t + SPAN > LENGTH:
                pool, t, h = pools[random.randrange(POOLS)], 0, None
            loss, h = loss_on(model, tuple(v[t:t + SPAN] for v in pool), h)
            h, t = tuple(v.detach() for v in h), t + SPAN
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            nails.hold()
            if step % 8 == 0:
                loss.item()
        v, rounds = bits(model, test), rounds + 1
        print(f"{time.time() - start:5.0f}s round {rounds:3d} {v:.4f}{' kept' if v < best else ''}", flush=True)
        if v < best:
            good, best = {k: v.clone() for k, v in model.state_dict().items()}, v
            save(model, name, best)
        else:
            model.load_state_dict(good)
    print(f"best {best:.4f} bits/letter after {rounds} rounds")


if __name__ == "__main__":
    main()
