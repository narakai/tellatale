#!/usr/bin/env python3
"""Compile model/oldman.json to 6502 code.

    compile_net.py code OUT     net.s, net.cfg (one 16 KB area per bank), tables.bin, net_banks.inc
    compile_net.py pack OUT     net.bin -> weights.bin (31 banks) and weights.inc with its checksum

A weight of +1 or -1 is one instruction, 0 is none. Better still, many units want the same
two values together, so the sums and differences they share most are worked out once per
letter and kept in RAM ("shared" values): one instruction then does the work of two weights,
or more, because shared values are built from each other too.

This script decides what is shared, what lives in zero page, and the order of the
additions. What happens around the additions is macros in src/net.inc. Banks are filled in
turn: units (every letter), settle (commit the state, work out what is shared), the gist
(once a question), the scores, the story cards, the subjects,
and the habits (what tends to follow the last two letters).
"""
import random
import sys
from collections import namedtuple
from pathlib import Path

BANKS, BANK = 31, 0x4000
FULL = 252                      # a chunk: 42 states of at most 6
HABITS = 14                     # letters whose habits fit a bank: 34 rows of 34 bytes each
PER_PAGE = 7                    # embedding tables of 34 bytes that fit a page: no page crossings
UNIT, STEP = 80, 12             # bytes allowed for the macros of a sum, and of each chunk
ZP = [*range(0x00, 0xE0), *range(0xEB, 0xEF)]
# Every byte of RAM nobody else uses: see net.inc.
FREE = [*range(0x120, 0x1D0), *range(0x2E0, 0x300), *range(0x3E0, 0x400), *range(0x4E0, 0x500),
        *range(0x570, 0x600), *range(0x690, 0x800)]
LEVEL_LOW = 175                 # zeros before the sloping part of the LEVEL table
CAND_RATE = 0.72                # how often a candidate is needed at all (train/evaluate.py)

# What a name holds is its true value + off, from 0 to width.
Value = namedtuple("Value", "name width off")


def checksum(data):
    """Two running sums, exactly as count_weights in weights.s. Every step can be undone,
    so different states never merge and early damage is not forgotten. The turn at the end
    of a page is what notices swapped pages and banks."""
    lo = hi = 0
    for page in range(0, len(data), 256):
        for b in data[page:page + 256]:
            lo += b
            carry, lo = lo >> 8, lo & 255
            hi = hi + lo + carry & 255
        hi = (hi << 1 | hi >> 7) & 255
        lo = lo + hi & 255
    return hi << 8 | lo


def share(man):
    """Greedy: again and again, give the pair of values that the most units add (or subtract)
    together a place of its own. Returns (values, recipes, rows as (plus, minus) value numbers)."""
    n = man.hidden
    parts = [man.gate_w, man.cand_w, man.out_w, man.gate_g, man.cand_g]
    rows = [r for part in parts for r in part]
    plus, minus = [0] * n, [0] * n                      # per value: the rows that use it, as bits
    for i, (p, m) in enumerate(rows):
        for j in p:
            plus[j] |= 1 << i
        for j in m:
            minus[j] |= 1 << i
    ones = lambda count, at: ((1 << count) - 1) << at
    always, often = ones(n, 0) | ones(len(man.out_w), 2 * n), ones(n, n)
    weigh = lambda bits: (bits & always).bit_count() + CAND_RATE * (bits & often).bit_count()

    def pair(x, y):
        same = weigh(plus[x] & plus[y] | minus[x] & minus[y])
        other = weigh(plus[x] & minus[y] | minus[x] & plus[y])
        return (same, y, 1) if same >= other else (other, y, -1)

    look = lambda x: max(pair(x, y) for y in range(len(plus)) if y != x)
    best, recipes = [look(x) for x in range(n)], []
    values = [Value(f"H_{i}", 6, 0) for i in range(n)]
    for _ in range(len(ZP) + len(FREE) - n):
        while True:                                     # counts only fall: refresh until the top is true
            x = max(range(len(best)), key=lambda i: best[i][0])
            stale, best[x] = best[x][0], look(x)
            if best[x][0] == stale:
                break
        _, y, sign = best[x]
        a, b = values[x], values[y]
        if a.width + b.width >= FULL:
            break
        if sign > 0:
            p, m = plus[x] & plus[y], minus[x] & minus[y]
            off = a.off + b.off
        else:
            p, m = plus[x] & minus[y], minus[x] & plus[y]
            off = a.off + b.width - b.off               # stored as x - y + width of y
        for v in (x, y):
            plus[v] &= ~(p | m)
            minus[v] &= ~(p | m)
        z = len(values)
        values.append(Value(f"S_{z - n}", a.width + b.width, off))
        recipes.append((z, x, y, sign))
        plus.append(p)
        minus.append(m)
        best.append((0, 0, 1))
        best[z] = look(z)
        for v in range(z):
            if (c := pair(v, z))[0] > best[v][0]:
                best[v] = c
    uses = [weigh(p | m) for p, m in zip(plus, minus)]
    for _, x, y, _ in recipes:
        uses[x] += 1
        uses[y] += 1
    for x in range(n):
        uses[x] += 1                                    # its own unit reads the old state
    split = iter([([v for v in range(len(values)) if plus[v] >> i & 1],
                   [v for v in range(len(values)) if minus[v] >> i & 1]) for i in range(len(rows))])
    return values, recipes, [[next(split) for _ in part] for part in parts], uses


def place(values, uses):
    """The most used values get zero page: 3 cycles instead of 4."""
    order = sorted(range(len(values)), key=lambda v: -uses[v])
    return {values[v].name: a for v, a in zip(order, [*ZP, *FREE])}


def settle(man, values, recipes):
    """New state in, everything shared worked out from it. A value that was just stored is
    still in A, so whatever is built on it comes next if it can; and carry is known all along."""
    out, carry = [f"COMMIT {i}, H_{i}" for i in range(man.hidden)] + ["clc"], False
    ready, left, held = set(range(man.hidden)), {r[0]: r for r in recipes}, None
    children = {}
    for r in recipes:
        children.setdefault(r[1], []).append(r)
        if r[3] > 0:
            children.setdefault(r[2], []).append(r)
    can = lambda r: r[0] in left and r[1] in ready and r[2] in ready
    wanted = lambda r: (len(children.get(r[0], ())) > 0, r[3] == (-1 if carry else 1))
    while left:
        r = max(filter(can, children.get(held, ())), key=wanted, default=None)
        if r is None:                                   # start with something others are built on
            r, held = max(filter(can, left.values()), key=wanted), None
        z, x, y, sign = r
        if held == y:
            x, y = y, x
        if held is None:
            out.append(f"lda {values[x].name}")
        if sign > 0:
            out += ["clc"] * carry + [f"AND_ADD {values[y].name}, {values[z].name}"]
        else:                                           # the sbc borrows one more: carry is clear by then
            out.append(f"AND_LESS {values[y].name}, {values[z].name}, {values[y].width + (not carry)}")
        carry, held = sign < 0, z
        ready.add(z)
        del left[z]
    return out


def bins(items, first):
    """Pack values into chunks of at most `first`, then FULL."""
    chunks, room = [[]], first
    items = sorted(items, key=lambda v: -v.width)
    while items:
        fit = next((v for v in items if v.width <= room), None)
        if fit is None:
            chunks.append([])
            room = FULL
        else:
            items.remove(fit)
            chunks[-1].append(fit)
            room -= fit.width
    return chunks


def total(plus, minus, constant, inputs=None, slack=0, carry=None, story=None):
    """Code that leaves constant + shift + plus - minus (+ inputs) in Y:A, with a shift of
    0 to slack that suits it best. Returns (code, bytes, shift).

    First everything to subtract is added up, counting its carries down in Y; then A is
    turned over (eor #$FF: 255 - A) and the rest is added. A few of the additions may ride
    along in the first chunk, as subtractions, if that saves a chunk.

    carry is what the flag holds on entry, None if unknown. A set one is not cleared: the
    first `adc` takes it in, so the sum starts from 1 for free."""
    one = int(carry == 1 and len(minus) > 1)
    offsets = sum(v.off for v in plus) - sum(v.off for v in minus)
    want = constant - 255 - offsets                     # = 256 * high - start - shift
    options = []
    ladder = sorted(plus, key=lambda v: -v.width)
    for ride in range(0, len(ladder) + 1):
        riders, rest = ladder[len(ladder) - ride:], ladder[:len(ladder) - ride]
        width = sum(v.width for v in riders) + one
        if width > 255:
            break
        shift = (-want - width) % 256                   # start = width: nothing wasted
        start = width
        if shift > slack:
            start, shift = width + shift - slack, slack
        if start > 255:
            continue
        down, up = bins(minus, 255 - start), bins(rest, FULL) if rest else []
        if one and len(down[0]) < 2:
            continue
        cost = 9 * (len(down) - 1 + len(up)) + (4 if riders else 0) + (2 if start > one or not down[0] else 0)
        options.append((cost, ride, start, shift, riders, down, up))
    _, _, start, shift, riders, down, up = min(options, key=lambda o: o[:2])
    high, zero = divmod(want + start + shift, 256)
    assert zero == 0 and 0 <= high < 256
    add = lambda vs: [f"adc {v.name}" for v in vs]
    out = [f"ldy #{high}"] + ["clc"] * (carry != 0 and not one)
    if start > one or not down[0]:
        out += [f"lda #{start - one}"] + add(down[0])
    else:
        out += [f"lda {down[0][0].name}"] + add(down[0][1:])
    if riders:
        out += ["sec"] + [f"sbc {v.name}" for v in riders] + ["clc"]
    for c in down[1:]:
        out += [f"CHUNK {c[0].name}"] + add(c[1:]) + ["BORROW"]
    out.append("TURN")
    if inputs:
        out.append(f"INPUTS {inputs}")
    if story:                                           # 127 + what he knows, in place
        out.append(f"STORY {story}")
    for k, c in enumerate(up):
        out += [f"CHUNK {c[0].name}"] + add(c[1:]) + ["CARRY_LAST" if k == len(up) - 1 else "CARRY_LO"]
    return out, 3 * (len(plus) + len(minus)) + UNIT + STEP * (len(down) + len(up)), shift


class Banks:
    def __init__(self):
        self.code, self.tables, self.size = [], [], []

    def open(self):
        self.code.append([])
        self.tables.append([])
        self.size.append(0)

    def add(self, code, size, tables=(), opening=()):
        pages = lambda n: -(-n // PER_PAGE) * 256
        if self.size[-1] + size + pages(len(self.tables[-1]) + len(tables)) + 256 > BANK:
            self.open()
        if not self.code[-1]:
            self.code[-1] += opening
        self.code[-1] += code
        self.size[-1] += size
        self.tables[-1] += tables


def compile_net(man):
    assert man.hidden == 224 and man.gate_thresholds == [-11, 0, 12] and len(man.thresholds) == 6
    values, recipes, rows, uses = share(man)
    pick = lambda row: ([values[v] for v in row[0]], [values[v] for v in row[1]])
    banks, parts = Banks(), {}

    def biased(table, i):
        """Column i as unsigned bytes, and what was added."""
        column = [row[i] for row in table]
        return [v - min(column) for v in column], -min(column)

    banks.open()
    start = 0
    for i in range(man.hidden):
        code, size, tables = [], 0, []
        for kind, row, rest, table, zero, slack in (
                ("gate", rows[0], man.gate_r, man.gate_e, -man.gate_thresholds[0], 256 - 24),
                ("cand", rows[1], man.cand_r, man.cand_e, -man.thresholds[0], LEVEL_LOW)):
            column, up = biased(table, i)
            c, s, shift = total(*pick(row[i]), 0x8000 + zero + rest[i] - up - 127,
                                f"{kind}_{i}, {kind.upper()}_C+{i}", slack, 1 if kind == "gate" else 0)
            code += c + [f"GATE {i}, H_{i}, done_{i}, {shift}" if kind == "gate" else f"CAND {i}, H_{i}, {shift}"]
            size += s
            tables.append((f"{kind}_{i}", column))
        banks.add(code + [f"done_{i}:"], size, tables, ["sec"])
    banks.open()
    parts["SETTLE"] = len(banks.code) - 1, len(banks.code)
    banks.add(settle(man, values, recipes), 6 * man.hidden + 12 * len(recipes))
    parts["LETTER"] = start, len(banks.code)

    start = len(banks.code)
    banks.open()
    for name, row, rest in (("GATE_C", rows[3], man.gate_b), ("CAND_C", rows[4], man.cand_b)):
        for i in range(man.hidden):
            code, size, _ = total(*pick(row[i]), 0x8000 + rest[i], story=f"{name}+{i}")
            banks.add(code + [f"GIST {name}+{i}"], size)
    parts["THINK"] = start, len(banks.code)

    start = len(banks.code)
    banks.open()
    for s, row in enumerate(rows[2]):
        code, size, _ = total(*pick(row), 0x8000 + man.out_b[s] - 127, story=f"NEW+{s}")
        banks.add(["DICE"] + code + [f"SCORE {s}"], size + 40)
    parts["PICK"] = start, len(banks.code)
    assert parts["PICK"][1] - start == 1

    cards = list(zip(man.gate_s, man.cand_s))
    deal = sum(map(len, man.deals)) + 3                         # then come the subjects, "none" first
    for name, group in (("CARDS", cards[:deal]), ("SUBJECTS", [([0] * man.hidden,) * 2] + cards[deal:])):
        parts[name] = len(banks.code), len(banks.code) + 1      # a page of gates, a page of candidates each
        banks.open()
        banks.code[-1] = [f".byte {','.join(str(v + 127) for v in row)}\n.res 32" for pair in group for row in pair]
    parts["HABITS"] = len(banks.code), len(banks.code) + -(-len(man.pair) // HABITS)
    for at in range(0, len(man.pair), HABITS):
        banks.open()
        banks.code[-1] = [f".byte {','.join(str(v + 127) for v in row)}" for rows in man.pair[at:at + HABITS] for row in rows]
    assert len(banks.code) <= BANKS
    return banks, parts, place(values, uses), sum(len(p) + len(m) for r in rows for p, m in r)


def tables(man):
    """The page-aligned tables at $C000: see net.inc."""
    top, low = len(man.thresholds), man.thresholds[0]
    assert man.thresholds[-1] - low < 256 - LEVEL_LOW + 1
    noise = bytes(v - min(man.noise) for v in man.noise)
    blend = bytes(man.blend[i >> 6][min(top, i >> 3 & 7)][min(top, i & 7)] for i in range(256))
    level = bytes(sum(v + low >= t for t in man.thresholds) for v in range(-LEVEL_LOW, 257))
    return noise + blend + level + bytes(8 * v for v in range(8))


def code(out):
    from oldman import OldMan
    man = OldMan()
    banks, parts, places, count = compile_net(man)
    text = ['.include "net.inc"'] + [f"{name} = ${a:02X}" for name, a in places.items()]
    for n, (body, tabs) in enumerate(zip(banks.code, banks.tables)):
        text += [f'.segment "BANK{n}"'] + body + ["rts"]
        for k, (name, column) in enumerate(tabs):
            if k % PER_PAGE == 0:
                text.append(".align 256")
            text.append(f"{name}: .byte " + ",".join(map(str, column)))
    n = len(banks.code)
    (out / "net.s").write_text("; generated by scripts/compile_net.py\n" + "\n".join(text) + "\n")
    (out / "net.cfg").write_text(
        "MEMORY {\n" + "".join(f"    B{i}: start = $8000, size = $4000, file = %O, fill = yes, fillval = $FF;\n" for i in range(n)) +
        "}\nSEGMENTS {\n" + "".join(f"    BANK{i}: load = B{i}, type = ro, align = 256;\n" for i in range(n)) + "}\n")
    (out / "tables.bin").write_bytes(tables(man))
    (out / "net_banks.inc").write_text("; generated by scripts/compile_net.py\n" + "".join(
        f"{k + '_FIRST':<13} = {a}\n{k + '_END':<13} = {b}\n" for k, (a, b) in parts.items()))
    weights = sum(len(p) + len(m) for part in (man.gate_w, man.cand_w, man.gate_g, man.cand_g, man.out_w) for p, m in part)
    print(f"net: {weights} weights in {count} additions, {len(places) - man.hidden} shared values, {n} banks {parts}")


def pack(out):
    net = (out / "net.bin").read_bytes()
    data = net + random.Random(300).randbytes(BANKS * BANK)[len(net):]      # every bank differs
    (out / "weights.bin").write_bytes(data)
    (out / "weights.inc").write_text("; generated by scripts/compile_net.py\n"
                                     f"WEIGHT_BANKS = {BANKS}\nWEIGHTS_SUM  = ${checksum(data):04X}\n")
    print(f"weights: {len(net)} of {len(data)} bytes used, sum {checksum(data):04X}")


if __name__ == "__main__":
    {"code": code, "pack": pack}[sys.argv[1]](Path(sys.argv[2]))
