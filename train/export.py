#!/usr/bin/env python3
"""Freeze a trained run into model/oldman.json: integers only, nothing else needed to run it.

    .venv/bin/python train/export.py main
"""
import json
import sys
from pathlib import Path

import torch

from corpus import CARDS_IN, DEALS, SYMBOLS
from model import CAND, E_SCALE, GATE, THIRDS, OldMan

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    ck = torch.load(ROOT / f"train/runs/{name}.pt", map_location="cpu")
    assert ck["symbols"] == SYMBOLS and ck["cards"] == CARDS_IN
    model = OldMan(len(SYMBOLS), len(CARDS_IN), ck["hidden"], ck["reach"])
    model.load_state_dict(ck["model"])
    return model.eval(), ck


def thresholds(reach):
    """The smallest integer sums that lift the state to 1, 2, ... 2 * reach."""
    sums = torch.arange(-2000, 2000)
    state = (sums * CAND).round().clamp(-reach, reach) + reach
    return [int(sums[state >= k][0]) for k in range(1, 2 * reach + 1)]


def gate_thresholds():
    """The smallest integer sums that keep 1, 2 and 3 thirds of the old state."""
    sums = torch.arange(-2000, 2000)
    thirds = (torch.sigmoid(sums * GATE) * THIRDS).round()
    return [int(sums[thirds >= k][0]) for k in range(1, THIRDS + 1)]


def main():
    model, ck = load(sys.argv[1])
    n, reach = ck["hidden"], ck["reach"]
    whole = lambda w: w.detach().clamp(-1, 1).round().int()
    shift = lambda w: (-reach * whole(w).sum(0)).tolist()       # stored state = true state + reach
    tern = lambda w: ["".join("-0+"[v + 1] for v in row) for row in whole(w).T.tolist()]
    ints = lambda e: (e.detach() * E_SCALE).round().clamp(-127, 127).int().tolist()
    rest, gist = shift(model.state_w), shift(model.gist_w)
    data = {
        "symbols": SYMBOLS,
        "cards": CARDS_IN,
        "end": ck.get("end", "\n"),
        "deals": DEALS,
        "hidden": n,
        "start": reach,
        "bits_per_letter": round(ck["bits"], 4),
        "thresholds": thresholds(reach),
        "gate_thresholds": gate_thresholds(),
        "score_scale": model.out_s.exp().item(),
        "gate_w": tern(model.state_w[:, :n]),
        "cand_w": tern(model.state_w[:, n:]),
        "gate_g": tern(model.gist_w[:, :n]),
        "cand_g": tern(model.gist_w[:, n:]),
        "out_w": tern(model.out_w),
        "gate_e": ints(model.state_e[:, :n]),
        "cand_e": ints(model.state_e[:, n:]),
        "gate_s": ints(model.story_e[:, :n]),
        "cand_s": ints(model.story_e[:, n:]),
        "gate_r": rest[:n],
        "cand_r": rest[n:],
        "gate_b": gist[:n],
        "cand_b": gist[n:],
        "out_b": [b + s for b, s in zip(ints(model.out_b), shift(model.out_w))],
        "pair": [ints(rows) for rows in model.pair],
    }
    path = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "model/oldman.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text("{\n" + ",\n".join(f'"{k}": {json.dumps(v)}' for k, v in data.items()) + "\n}\n")
    print(f"{path}: {path.stat().st_size // 1024} KB, thresholds {data['gate_thresholds']} {data['thresholds']}")


if __name__ == "__main__":
    main()
