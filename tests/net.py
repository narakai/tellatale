#!/usr/bin/env python3
"""The 6502 network against scripts/oldman.py, letter by letter, and how fast it is.

    make test-net           two short conversations
    python3 tests/net.py 8  more of them, in parallel
"""
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
sys.path.insert(0, str(ROOT / "scripts"))
from mesen import mesen  # noqa: E402
from oldman import Dice, OldMan  # noqa: E402

ASKED = ["where is the key?", "why?", "who is the king?", "tell me more", "what is behind it?", "I love you",
         "how do I make soup?", "hello", "is he coming back?", "do you like cheese?", "nice hat", "help"]
CPU = 1789773
LUA = """
local RAM, CPU = emu.memType.nesInternalRam, emu.cpuType.nes
local t0, n = 0, 0
local function now() return emu.getState()["cpu.cycleCount"] end
local function at(a, f) emu.addMemoryCallback(f, emu.callbackType.exec, a, a, CPU) end
local function dump(name, from)
  local s = {}
  for i = 0, 223 do s[#s + 1] = string.format("%02x", emu.read(from + i, RAM)) end
  print(name .. " " .. (now() - t0) .. " " .. table.concat(s))
end
for _, a in ipairs({ @feed@, @think@, @pick@, @listen@ }) do at(a, function() t0 = now() end) end
at(@fed@, function() dump("FED", 0x200) end)
at(@thought@, function() dump("GATE", 0x300); dump("CAND", 0x400) end)
at(@listening@, function() dump("KNOWG", 0x300); dump("KNOWC", 0x400) end)
at(@picked@, function() print("PICK " .. (now() - t0) .. " " .. string.format("%02x", emu.read(0xE6, RAM))) end)
at(@finished@, function() emu.stop(0) end)
"""


def tape(man, seed):
    """One conversation as symbols, with FORGET first, STORY before and REPLY after each question."""
    rng = random.Random(seed)
    story, out = "".join(map(rng.choice, man.deals)), [0xFD]
    for q in rng.sample(ASKED, 3):
        out += [0xFC] + [man.cards.index(c) for c in story + rng.choice("123")]
        out += [rng.randrange(len(man.cards) - 14)]           # the subject, or 0 for none
        out += [man.index[c] for c in q + man.end] + [0xFE]
    return out + [0xFF]


def run(man, seed):
    dbg = (BUILD / "net-test.dbg").read_text()
    sym = {m[1]: int(m[2], 16) for m in re.finditer(r'^sym\t.*?name="(\w+)".*?val=0x([0-9A-F]+)', dbg, re.M)}
    rom, script = bytearray((BUILD / "net-test.nes").read_bytes()), tape(man, seed)
    at = 16 + 31 * 0x4000 + sym["tape"] - 0xC000
    rom[at:at + len(script)] = bytes(script)
    out = BUILD / "net-test"
    out.mkdir(exist_ok=True)
    nes, lua = out / f"{seed}.nes", out / f"{seed}.lua"
    nes.write_bytes(rom)
    lua.write_text(re.sub(r"@(\w+)@", lambda m: str(sym[m[1]]), LUA))
    log = iter([l.split() for l in mesen(nes, lua).splitlines() if re.match("FED|GATE|CAND|PICK|KNOW", l)])

    man, dice, time, said = OldMan(), Dice(0, 0, 0, 0), {"FED": [], "GATE": [], "PICK": [], "KNOWG": []}, []

    def expect(what, values):
        name, cycles, got = next(log)
        assert name == what, f"seed {seed}: {name} instead of {what}"
        if name in time:
            time[name].append(int(cycles))
        bad = [i for i, (a, b) in enumerate(zip(bytes.fromhex(got), values)) if a != b]
        assert not bad, f"seed {seed}, letter {len(time['FED'])}: {what} differs at {bad[:12]}"

    script = iter(script[:-1])
    for x in script:
        if x == 0xFD:
            man.reset()
        elif x == 0xFC:
            cards = [next(script) for _ in range(6)]
            man.listen("".join(man.cards[c] for c in cards[:5]) + ("" if not cards[5] else man.cards[14 + cards[5]]))
            expect("KNOWG", [v + 127 for v in man.gate_c])
            expect("KNOWC", [v + 127 for v in man.cand_c])
        elif x < 0xFC:
            man.feed(man.symbols[x])
            expect("FED", man.h)
        else:
            man.think()
            expect("GATE", [v + 127 for v in man.gate_c])
            expect("CAND", [v + 127 for v in man.cand_c])
            text = ""
            while len(text) < 96:
                c = man.choose(dice)
                expect("PICK", [man.index[c]])
                man.feed(c)
                expect("FED", man.h)
                if c == "\n":
                    break
                text += c
            said.append(text)
    assert next(log, None) is None
    return time, said


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    man = OldMan()
    with ThreadPoolExecutor(4) as pool:
        runs = list(pool.map(lambda s: run(man, s), range(count)))
    all_of = {k: [c for t, _ in runs for c in t[k]] for k in ("FED", "GATE", "PICK", "KNOWG")}
    letters = len(all_of["FED"])
    print(f"network  {letters} letters, every state, gist and choice equal to the reference")
    for k, name in (("FED", "a letter in"), ("PICK", "choosing one"), ("GATE", "the gist"), ("KNOWG", "the story")):
        v = all_of[k]
        print(f"  {name:<13}{sum(v) / len(v):>9.0f} cycles  (at most {max(v)})  {sum(v) / len(v) / CPU:.3f} s")
    print("he said  " + runs[0][1][0])


if __name__ == "__main__":
    main()
