#!/usr/bin/env python3
"""Play the ROM in headless Mesen: every reply on the screen must be what scripts/oldman.py
says to the same question with the same luck. Also timing, VRAM and damaged ROMs."""
import re
import sys
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
sys.path.insert(0, str(ROOT / "scripts"))
from compile_net import BANK, BANKS, checksum  # noqa: E402
from mesen import mesen, portable  # noqa: E402
from oldman import Dice, OldMan, capitals, clean  # noqa: E402

ROM = BUILD / "oldman.nes"
CPU, FRAME, COLS, ROWS = 1789773, 29780.5, 24, 4


def symbols():
    dbg = (BUILD / "oldman.dbg").read_text()
    return {m[1]: int(m[2], 16) for m in re.finditer(r'^sym\t.*?name="(\w+)".*?val=0x([0-9A-F]+)', dbg, re.M)}


def play(name, rom, count_only=False):
    """Returns (screens by name, log lines)."""
    out = BUILD / "shots" / name
    out.mkdir(parents=True, exist_ok=True)
    nes, lua = out / "rom.nes", out / "game.lua"
    nes.write_bytes(rom)
    values = {**{k: str(v) for k, v in symbols().items()}, "OUT": str(out), "COUNT_ONLY": str(int(count_only))}
    lua.write_text(re.sub(r"@(\w+)@", lambda m: values[m[1]], (ROOT / "tests/game.lua").read_text()))
    log, screens, lines = mesen(nes, lua).splitlines(), {}, None
    for l in log:
        if l.startswith("SCREEN "):
            lines = screens.setdefault(l[7:], [])
        elif l.startswith("TEXT "):
            lines.append(l[5:].rstrip())
    return screens, log


def pages(text):
    """The reply as the box should show it."""
    lines = textwrap.wrap(capitals(text), COLS, break_on_hyphens=False)
    return [(lines[i:i + ROWS] + [""] * ROWS)[:ROWS] for i in range(0, len(lines), ROWS)]


def replay(log):
    """Hold the same conversation with the reference. Returns [(code, question, reply)]."""
    man, talk, log = OldMan(), [], iter(log)
    for l in log:
        if not l.startswith("ASK "):
            continue
        fresh, story, stage, subject, asked, state = l.split()[1:]
        code = "".join(d[c] for d, c in zip(man.deals, bytes.fromhex(story))) + "123"[int(stage, 16)] + ["", *man.cards[15:]][int(subject, 16)]
        asked = bytes.fromhex(asked)[:-1].decode()
        if fresh != "0":
            man.reset()
        man.listen(code)
        for c in clean(asked, man.symbols) + man.end:
            man.feed(c)
        assert list(bytes.fromhex(state)) == man.h, f"the ROM heard something else than {code} {asked!r}"
        man.think()
        dice, text = Dice(*bytes.fromhex(next(l for l in log if l.startswith("LUCK"))[5:])), ""
        while len(text) < 96:
            c = man.choose(dice)
            got = man.symbols[int(next(l for l in log if l.startswith("PICK"))[5:], 16)]
            assert c == got, f"{asked!r}: {got!r} after {text!r}, not {c!r}"
            man.feed(c)
            if c == "\n":
                break
            text += c
        talk.append((code, asked, text))
    return talk


def damaged(rom):
    """ROMs the count must reject: two banks swapped, one bit flipped at either end."""
    swapped, early, late = bytearray(rom), bytearray(rom), bytearray(rom)
    a, b = 16 + 5 * BANK, 16 + 21 * BANK
    swapped[a:a + BANK], swapped[b:b + BANK] = rom[b:b + BANK], rom[a:a + BANK]
    early[16 + 5000] ^= 1
    late[16 + BANKS * BANK - 1] ^= 1
    return {"swapped banks": bytes(swapped), "early bit": bytes(early), "late bit": bytes(late)}


def main():
    portable()
    rom = ROM.read_bytes()
    bad = damaged(rom)
    with ThreadPoolExecutor(4) as pool:
        good = pool.submit(play, "good", rom)
        broken = {n: pool.submit(play, n.replace(" ", "-"), r, True) for n, r in bad.items()}
        (screens, log), broken = good.result(), {n: f.result()[0] for n, f in broken.items()}
    talk, ok = replay(log), True

    def check(name, fine, note=""):
        nonlocal ok
        ok &= bool(fine)
        print(f"{name:<9}{'ok' if fine else 'WRONG'}  {note}")

    want = [p for _, _, text in talk for p in pages(text)]
    shown = [s for n, s in screens.items() if re.match("first|reply|typed|found|open|bye", n)]
    check("replies", shown == want and len(talk) == 7, f"{len(talk)} on the screen, word for word the reference's")
    if shown != want:
        print("  shown", shown, "\n  want ", want)
    check("story", [c[4] for c, _, _ in talk] == list("1111123") and len({c[:4] for c, _, _ in talk}) == 1
          and "outro" in screens, "key found, door open, goodbye: " + " ".join(c for c, _, _ in talk))
    total = checksum(rom[16:16 + BANKS * BANK])
    check("count", screens["count"][2] == f"Sum {total:04X}. All here.", screens["count"][2])
    for n, s in broken.items():
        line = s["count"][2]
        check("damage", line.endswith("Thieves!") and f"{checksum(bad[n][16:16 + BANKS * BANK]):04X}" in line, f"{n}: {line}")
    find = lambda pattern: [m for l in log if (m := re.match(pattern, l))]
    vram, nmi, stack = find(r"VRAM last_line (\d+) bad (\d+)")[0], find(r"NMI max (\d+) avg (\d+)")[0], find("STACK (..)")[0]
    check("vram", vram[2] == "0", f"{vram[2]} writes outside vblank, latest on scanline {vram[1]} of 241-260")
    check("stack", int(stack[1], 16) >= 0xD8, f"down to $1{stack[1].upper()}; the network starts below $1D0")
    voice = find(r"VOICE (\d+) (\d+) (\d+)")[0]
    check("voice", int(voice[1]) > 100 and voice[1] == voice[2] and voice[3] == "0", f"{voice[1]} blips for {voice[2]} letters, {voice[3]} of them silent")
    print(f"nmi      max {nmi[1]} cycles, average {nmi[2]} ({int(nmi[2]) / FRAME:.1%} of CPU time)")
    delays = [int(m[1]) / CPU for m in find(r"DELAY (\d+)")]
    print("waiting  from the question to his first word: " + ", ".join(f"{d:.1f}" for d in delays) + " s")
    print()
    for code, q, text in talk:
        print(f"  {code}> {q:<24}{capitals(text)}")
    print("\nshots    build/shots/good/")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
