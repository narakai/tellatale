#!/usr/bin/env python3
"""The 6502 network, with cards and word list, against rpg/play.py: every state, every letter,
with the same dice. And how fast it is.

    make -C rpg test-net            two pieces of real games
    python3 rpg/rom/test_net.py 6   six of them
"""
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build/rpg"
sys.path[:0] = [str(ROOT / "rpg"), str(ROOT / "scripts"), str(ROOT / "tests")]
from game import Game  # noqa: E402
from mesen import mesen  # noqa: E402
from oldman import Dice, OldMan  # noqa: E402
from play import WORDS, Teller  # noqa: E402
from tale import CARDS, LETTER, SYMBOLS, code, decode, drill, mind, play  # noqa: E402

CPU, TURNS = 1789773, 36
TELL, VOTE, REPLY, FINISH = 0xFC, 0xFD, 0xFE, 0xFF
KINDS = {"FED": "a letter", "PICK": "choosing it", "VOTED": "a vote", "GIST": "three beats, the gist", "TOLD": "the cards"}
LUA = """
local RAM, CPU = emu.memType.nesInternalRam, emu.cpuType.nes
local start, voting = {}, 0
local function now() return emu.getState()["cpu.cycleCount"] end
local function at(a, f) emu.addMemoryCallback(f, emu.callbackType.exec, a, a, CPU) end
local function dump(from)
  local s = {}
  for i = 0, 223 do s[#s + 1] = string.format("%02x", emu.read(from + i, RAM)) end
  return table.concat(s)
end
for k, a in pairs({ FED = @feed@, GIST = @think@, PICK = @speak@, TOLD = @listen@ }) do at(a, function() start[k] = now() end) end
local function say(k, s) print(k .. " " .. (now() - start[k]) .. " " .. s) end
at(@fed@, function() say("FED", dump(0x200)) end)
at(@thought@, function() say("GIST", dump(0x300) .. dump(0x400)) end)
at(@listening@, function() say("TOLD", dump(0x300) .. dump(0x400)) end)
at(@spoken@, function() say("PICK", string.format("%02x", emu.read(0xE6, RAM))) end)
at(@finished@, function() emu.stop(0) end)
"""


class Witness(OldMan):
    """Writes down everything that happens in the reference."""
    log = said = None

    def note(self, what, values):
        self.log.append((what, bytes(values)))

    def listen(self, cards):
        super().listen(cards)
        self.note("TOLD", [v + 127 for v in self.gate_c + self.cand_c])

    def feed(self, symbol):
        super().feed(symbol)
        self.said.append(self.index[symbol])
        self.note("FED", self.h)

    def think(self):
        super().think()
        self.note("GIST", [v + 127 for v in self.gate_c + self.cand_c])


class Luck(Dice):
    def choice(self, table):
        return table[self.randrange()]


def turns(seed):
    """Turns from whole games and from drills, meetings he was never taught among them."""
    rng = random.Random(seed)
    all_of = [m for _ in range(3) for m in play(rng, Game)] + [m for _ in range(20) for m in drill(rng, Game)]
    most = max((m for _ in range(1500) for m in drill(rng, Game)), key=lambda m: len(mind(m)))
    return rng.sample(all_of, TURNS - 1) + [most]


def expected(seed):
    """The tape, and what must come of it."""
    teller = Teller(rng=Luck(0, 0, 0, 0))
    net = Witness(ROOT / "rpg/teller.json", WORDS)
    net.log, net.said, teller.net = [], [], net
    tape, lines, longest = [], [], 0
    for m in turns(seed):
        cards = [CARDS.index(c) for c in mind(m)]
        longest = max(longest, len(cards))
        tape += [TELL, len(cards), *cards, *(SYMBOLS.index(c) for c in code(m.label))]
        if m.turn == "pick":
            letters = LETTER[m.part]
            m = replace(m, lines=sorted(m.lines, key=lambda l: SYMBOLS.index(letters[l])))
            chosen = SYMBOLS.index(letters[teller.pick(m)])
            net.note("PICK", [chosen])
            tape += [VOTE, len(m.lines), *(SYMBOLS.index(letters[l]) for l in m.lines)]
        else:
            before = len(net.log)
            line = teller.say(m)
            tape += [REPLY]
            # what was fed after the gist is what he said
            at = next(i for i in range(before, len(net.log)) if net.log[i][0] == "GIST")
            said = net.said[-(len(net.log) - at - 1):] if len(net.log) - at - 1 else []
            new = []
            for c, step in zip(said, net.log[at + 1:]):
                new += [("PICK", bytes([c])), step]
            net.log[at + 1:] = new + [("PICK", b"\0")] * (len(said) < 110)
            lines.append(line)
    return tape + [FINISH], net.log, lines, longest


def run(seed):
    tape, want, lines, longest = expected(seed)
    table = (BUILD / "net-test.dbg").read_text()
    sym = {m[1]: int(m[2], 16) for m in re.finditer(r'^sym\t.*?name="(\w+)".*?val=0x([0-9A-F]+)', table, re.M)}
    rom, at = bytearray((BUILD / "net-test.nes").read_bytes()), 16 + 31 * 0x4000 + sym["tape"] - 0xC000
    assert len(tape) <= 8192
    rom[at:at + len(tape)] = bytes(tape)
    out = BUILD / "net-test"
    out.mkdir(exist_ok=True)
    nes, lua = out / f"{seed}.nes", out / f"{seed}.lua"
    nes.write_bytes(rom)
    lua.write_text(re.sub(r"@(\w+)@", lambda m: str(sym[m[1]]), LUA))
    log = [l.split() for l in mesen(nes, lua).splitlines() if re.match("(FED|GIST|PICK|TOLD) ", l)]
    time = {k: [] for k in KINDS}
    for i, ((what, values), (name, cycles, got)) in enumerate(zip(want, log)):
        got = bytes.fromhex(got)
        assert name == what, f"seed {seed}, step {i}: {name} instead of {what}"
        assert got == values, f"seed {seed}, step {i}: {what} differs at {[k for k in range(len(got)) if got[k] != values[k]][:9]}"
        vote = what == "PICK" and want[i - 1][0] == "GIST" and (i + 1 == len(want) or want[i + 1][0] == "TOLD")
        time["VOTED" if vote else what].append(int(cycles))
    assert len(log) == len(want), f"seed {seed}: {len(log)} steps instead of {len(want)}"
    return time, lines, longest


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    first = run(0)                                      # alone: Mesen unpacks its libraries when it first starts
    with ThreadPoolExecutor(3) as pool:
        runs = [first, *pool.map(run, range(1, count))]
    letters = sum(len(t["PICK"]) for t, _, _ in runs)
    print(f"network  {count * TURNS} turns, {letters} letters said, up to {max(r[2] for r in runs)} cards: "
          "every state, gist and letter equal to rpg/play.py")
    for k, name in KINDS.items():
        v = [c for t, _, _ in runs for c in t[k]]
        print(f"  {name:<22}{sum(v) / len(v):>9.0f} cycles  (at most {max(v)})  {sum(v) / len(v) / CPU:.3f} s")
    for line in runs[0][1][:6]:
        print("he said  " + line)


if __name__ == "__main__":
    main()
