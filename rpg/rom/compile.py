#!/usr/bin/env python3
"""Compile rpg/teller.json to 6502 code: build/rpg/net.bin (one 16 KB bank after the other),
net_banks.inc and tables.bin.

What is shared and in which order things are added is decided by the old man's compiler,
scripts/compile_net.py. New here: every piece is measured by the assembler before the banks
are filled, so they are filled to the brim; there are 88 cards; and the word list is there.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "rpg"), str(ROOT / "scripts")]

import compile_net as old  # noqa: E402
from oldman import OldMan, noise_table  # noqa: E402
from play import MARGIN, PICKS, WORDS  # noqa: E402
from tale import SYMBOLS, Speller  # noqa: E402

BANK, PAGE = 0x4000, 256
CARDS_PER_BANK = 32             # a page of gates and a page of candidates each
INCLUDE = '.include "net.inc"\n.include "speak.inc"\n'
# The game has $500-$67F and the last bytes of zero page; the network has the rest: see tale.cfg.
old.FREE = [*range(0x120, 0x1D0), *range(0x2E0, 0x300), *range(0x3E0, 0x400), *range(0x4E0, 0x500), *range(0x680, 0x800)]
old.BANKS = 99


class Pieces:
    """Takes the place of the old compiler's banks: keeps every piece apart."""

    def __init__(self):
        self.code, self.parts = [], []

    def open(self):
        self.code.append([])
        self.parts.append([])

    def add(self, code, size, tables=(), opening=()):
        self.parts[-1].append((code, list(tables)))


def machine():
    """The word list as a state machine: [(ends?, {symbol: state})], the first one starts a line.
    Words with the same endings share them. ends: a space or a stop may follow, as after any word."""
    speller, ends = Speller(), "\n .,?!"

    def state(text):
        if text.endswith("  ") or text == " ":
            return "a name"
        if re.search(r"(^| ) .$", text):
            return "after a name"
        return re.search(r"[a-zI']*$", text)[0], "" if not text else text[-1] if text[-1] == " " else "."

    # a word is the same word whatever came before it
    states, todo, shown = {}, [""], {state(""): ""}
    while todo:
        text = todo.pop()
        ways = states[state(text)] = {}
        for c in sorted(speller.allowed(text)):   # the same ROM every time
            ways[c] = None if c == "\n" else state(text + c)
            if c != "\n" and ways[c] not in shown:
                shown[ways[c]] = text + c
                todo.append(text + c)
    kind = {s: 0 for s in states}
    while True:
        looks = {s: (kind[s], tuple(sorted((c, -1 if t is None else kind[t]) for c, t in w.items()))) for s, w in states.items()}
        ids = {}
        new = {s: ids.setdefault(k, len(ids)) for s, k in looks.items()}
        if len(ids) == len(set(kind.values())):
            break
        kind = new
    first = {}
    for s in states:
        first.setdefault(kind[s], s)
    space, stop = kind["", " "], kind["", "."]
    usual = {c: None if c == "\n" else space if c == " " else stop for c in ends}
    out = {}
    for k, s in first.items():
        ways = {c: None if t is None else kind[t] for c, t in states[s].items()}
        plain = all(c in ways and ways[c] == t for c, t in usual.items())
        out[k] = plain, {c: t for c, t in ways.items() if not (plain and c in ends)}
    return out, kind[state("")], space, stop


def words():
    """The machine as bytes: how many letters may come (+ $80: or an end), then letter, address."""
    nodes, start, space, stop = machine()
    text = [f"WORD_START = word_{start}", f"WORD_SPACE = word_{space}", f"WORD_STOP = word_{stop}"]
    for k, (ends, ways) in nodes.items():
        assert len(ways) < 0x80
        text.append(f"word_{k}: .byte {len(ways) | ends << 7}")
        text += [f"    .byte {SYMBOLS.index(c)}, <{t}, >{t}" for c, t in
                 sorted((c, 0 if t is None else f"word_{t}") for c, t in ways.items())]
    return text, len(nodes), sum(len(w) for _, w in nodes.values())


def measure(names, pieces, out):
    """Bytes of every piece, from the assembler itself."""
    text = [INCLUDE, *names, '.segment "CODE"']
    for i, code in enumerate(pieces):
        text += [f"from_{i}:", *code, f"to_{i}:", f'.out .sprintf("SIZE %d", to_{i} - from_{i})']
    (out / "pieces.s").write_text("\n".join(text) + "\n")
    p = subprocess.run(["ca65", "-I", ROOT / "src", "-I", ROOT / "rpg/rom", "-I", out, "-o", out / "pieces.o", out / "pieces.s"],
                       capture_output=True, text=True)
    sizes = [int(n) for n in re.findall(r"SIZE (\d+)", p.stdout + p.stderr)]
    assert p.returncode == 0 and len(sizes) == len(pieces), p.stderr[-2000:]
    return sizes


def room(code, tables):
    """Bytes of a bank: code, then the tables from the next page on."""
    pages = -(-tables // old.PER_PAGE)
    return code if not pages else (-(-code // PAGE) + pages) * PAGE


def fill(sizes, tables, taken):
    """As few banks as possible, the biggest pieces first. taken: used already in the last one."""
    n = (sum(sizes) + taken) // BANK + 1
    while True:
        banks = [[8, 0, []] for _ in range(n)]          # bytes of code, tables, pieces; 8: opening and end
        banks[-1][0] += taken
        for i in sorted(range(len(sizes)), key=lambda i: -sizes[i]):
            for b in banks:
                if room(b[0] + sizes[i], b[1] + tables[i]) <= BANK:
                    b[0], b[1] = b[0] + sizes[i], b[1] + tables[i]
                    b[2].append(i)
                    break
            else:
                break
        else:
            return [b[2] for b in banks]
        n += 1


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    man = OldMan(ROOT / "rpg/teller.json", WORDS)
    scale = json.loads((ROOT / "rpg/teller.json").read_text())["score_scale"]
    (out / "margin.inc").write_text(f"; generated by rpg/rom/compile.py\nMARGIN = {int(MARGIN / scale)}\n")
    assert man.symbols == SYMBOLS and len(man.end) == 3
    old.Banks = Pieces
    pieces, _, places, count = old.compile_net(man)
    units, settle, gist, scores = pieces.parts[:4]
    settle, = settle
    scores = [([f"lda MAY+{s}", "bne *+5", f"jmp skip_{s}", *code[1:-1], f"RATE {s}", f"skip_{s}:"], [])
              for s, (code, _) in enumerate(scores)]     # not the old man's dice and choice: see speak.inc
    names = [f"{name} = ${a:02X}" for name, a in places.items()]
    somewhere = [f"{name} = $8000" for _, tables in units for name, _ in tables]
    sizes = iter(measure(names + somewhere, [c for part in ([settle], units, gist) for c, _ in part], out))
    settled = next(sizes)

    banks, parts = [], {}

    def part(name, bodies):
        parts[name] = len(banks), len(banks) + len(bodies)
        banks.extend(bodies)

    def body(some, items, before=(), after=("rts",)):
        text, tables = list(before), []
        for i in some:
            text += items[i][0]
            tables += items[i][1]
        text += after
        for k, (name, column) in enumerate(tables):
            text += [".align 256"] * (k % old.PER_PAGE == 0) + [f"{name}: .byte " + ",".join(map(str, column))]
        return text

    # The last bank of a letter also commits the state; `settle` alone is at $8003.
    filled = fill([next(sizes) for _ in units], [len(t) for _, t in units], settled + 7)
    letter = [body(b, units, ["sec"]) for b in filled[:-1]]
    letter.append(body(filled[-1], units, ["jmp units", *settle[0], "rts", "units:", "sec"], ["jmp $8003"]))
    part("LETTER", letter)
    part("THINK", [body(b, gist) for b in fill([next(sizes) for _ in gist], [0] * len(gist), 0)])
    tree, nodes, ways = words()
    part("SPEAK", [["SPEAK_BEFORE"] + [l for code, _ in scores for l in code] + ["SPEAK_AFTER"] + tree])
    pages = [f".byte {','.join(str(v + 127) for v in row)}\n.res 32" for card in zip(man.gate_s, man.cand_s) for row in card]
    part("CARDS", [pages[i:i + 2 * CARDS_PER_BANK] for i in range(0, len(pages), 2 * CARDS_PER_BANK)])
    part("HABITS", [[f".byte {','.join(str(v + 127) for v in row)}" for rows in man.pair[i:i + old.HABITS] for row in rows]
                    for i in range(0, len(man.pair), old.HABITS)])

    text = [INCLUDE, *names]
    for n, lines in enumerate(banks):
        text += [f'.segment "BANK{n}"', *lines]
    (out / "net.s").write_text("; generated by rpg/rom/compile.py\n" + "\n".join(text) + "\n")
    (out / "net.cfg").write_text(
        "MEMORY {\n" + "".join(f"    B{i}: start = $8000, size = $4000, file = %O, fill = yes, fillval = $FF;\n" for i in range(len(banks))) +
        "}\nSEGMENTS {\n" + "".join(f"    BANK{i}: load = B{i}, type = ro, align = 256;\n" for i in range(len(banks))) + "}\n")

    wide = noise_table(scale, PICKS)
    tables = old.tables(man)
    (out / "tables.bin").write_bytes(tables.ljust(0x400, b"\xff") + bytes(v - min(wide) for v in wide))
    (out / "net_banks.inc").write_text("; generated by rpg/rom/compile.py\n" + "".join(
        f"{k + '_FIRST':<13} = {a}\n{k + '_END':<13} = {b}\n" for k, (a, b) in parts.items()) +
        f"NET_BANKS     = {len(banks)}\n")
    weights = sum(len(p) + len(m) for t in (man.gate_w, man.cand_w, man.gate_g, man.cand_g, man.out_w) for p, m in t)
    print(f"net: {weights} weights in {count} additions, {len(banks)} banks {parts}\nwords: {nodes} states, {ways} ways on")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
