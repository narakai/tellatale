#!/usr/bin/env python3
"""Every song and sound on the NES, frame by frame, against the notes in music.py; that Select
stops the music; and that it goes on while a picture is made.

    python3 rpg/rom/test_sound.py
"""
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import music as M
import test_tale as T

SECONDS = 45
LUA = r"""
local RAM, CPU = emu.memType.nesInternalRam, emu.cpuType.nes
local ringing = -1
local reg, struck, log, start = {}, "", {}, nil
for a = 0x4000, 0x400F do
  emu.addMemoryCallback(function(_, v)
    reg[a] = v
    if a == 0x400F then struck = "x" end
  end, emu.callbackType.write, a, a, CPU)
end
local frames, last, gaps, buttons = 0, nil, 0, {}
emu.addEventCallback(function() emu.setInput(buttons, 0) end, emu.eventType.inputPolled)
local function r(a) return reg[a] or 0 end
emu.addEventCallback(function()
  frames = frames + 1
  local f = emu.read(@frame@, RAM)
  if last and (f - last) % 256 ~= 1 and frames > 60 then gaps = gaps + 1 end
  last = f
  if emu.read(@titling@, RAM) == 0 and not start then return end
  if not start then start = frames + 30 end
  local t = frames - start
  if t == 0 then emu.write(@song_new@, @SONG@, RAM); emu.write(@song@, @SONG@, RAM); struck = "" end
  if t > 0 and t < @LAST@ then
    log[#log + 1] = string.format("%d,%d,%d,%d,%s", r(0x4006) + (r(0x4007) & 7) * 256, r(0x4004), r(0x400A) + (r(0x400B) & 7) * 256, r(0x4008), struck == "" and 0 or r(0x400E))
    struck = ""
  end
  if t == @LAST@ then
    print("LOG " .. table.concat(log, " "))
    buttons = { select = true }
  elseif t == @LAST@ + 5 then buttons = {}
  elseif t == @LAST@ + 12 then print(string.format("QUIET %d %d %d", r(0x4004) & 15, r(0x4008), emu.read(@quiet@, RAM))); emu.write(@sound_new@, @SOUND@, RAM); log = {}
  elseif t > @LAST@ + 12 and t <= @LAST@ + 60 then
    ringing = emu.getState()["apu.square1.envelope.lengthCounter.counter"]
    log[#log + 1] = string.format("%d,%d", r(0x4002) + (r(0x4003) & 7) * 256, r(0x4000))
  elseif t == @LAST@ + 61 then print("SOUND " .. table.concat(log, " ")); print("RINGS " .. ringing); print("GAPS " .. gaps); buttons = { start = true }
  elseif t == @LAST@ + 65 then buttons = {}
  elseif t == @LAST@ + 240 then print("GAPS " .. gaps); emu.stop(0) end
end, emu.eventType.endFrame)
"""


def expected(name, frames):
    """(period and loudness of the tune, bass, drum) for each frame; None: whatever, it is silent."""
    _, _, loud, soft, duty, again, *_ = M.SONGS[name]
    tune, bass, drums = M.player(name, frames / 60 + 1)
    out = []
    for f in range(frames):
        n, t, _ = tune[f] if f < len(tune) else (0, 0, 1)
        b, u, part = bass[f] if f < len(bass) else (0, 0, 1)
        d, w, _ = drums[f] if f < len(drums) else (0, 1, 1)
        out.append(((M.period(n), max(1, loud - t // soft)) if n else None, M.period(b) if b and u < part - 2 else None, (0x0D, 3, 7)[d - 1] if d and not w else 0))
    return out


def check(i, name):
    folder = T.BUILD / "games" / f"sound-{name}"
    folder.mkdir(parents=True, exist_ok=True)
    k = i % len(M.SOUNDS)
    last = SECONDS * 60
    values = {**T.symbols("tale"), "SONG": i % len(M.SONGS) + 1, "SOUND": k + 1, "LAST": last}
    lua = folder / "sound.lua"
    lua.write_text(re.sub(r"@(\w+)@", lambda m: str(values[m[1]]), LUA))
    nes = folder / "sound.nes"
    nes.write_bytes((T.BUILD / "tale.nes").read_bytes())
    out = dict(l.split(" ", 1) for l in T.mesen(nes, lua, 60).splitlines() if re.match("LOG|QUIET|SOUND|RINGS|GAPS", l))
    got = []
    for frame in out["LOG"].split():
        p, v, b, on, d = map(int, frame.split(","))
        got.append(((p, v & 15) if v & 15 else None, b if on == 0xFF else None, d))
    song = list(M.SONGS)[i % len(M.SONGS)]
    want = expected(song, last)
    shift = next((s for s in range(4) if got[s:s + 600] == want[:600]), None)
    wrong = []
    if shift is None or got[shift:] != want[:len(got) - shift]:
        s = shift or 1
        at = next(f for f, (a, b) in enumerate(zip(got[s:], want)) if a != b)
        wrong.append(f"{song}: frame {at}: {got[s + at]}, not {want[at]}")
    if out["QUIET"] != "0 128 1":
        wrong.append(f"{song}: Select did not stop the music: {out['QUIET']}")
    if out["GAPS"] != "0":
        wrong.append(f"{song}: the music missed {out['GAPS']} frames")
    sound, (duty, loud, soft, line) = list(M.SOUNDS.items())[k]
    want = [(M.period(n), max(1, loud - t // soft)) for n, long in M.notes(line) for t in range(long)]
    got = [(int(p), int(v) & 15) for p, v in (f.split(",") for f in out["SOUND"].split() if f)]
    if not any(got[s:s + len(want)] == want for s in range(4)):
        wrong.append(f"sound {sound}: {got[:12]}, not {want[:12]}")
    if out["RINGS"] != "0":
        wrong.append(f"sound {sound}: still rings after its end")
    return wrong


def main():
    T.emulate("first", games=0)                     # alone: Mesen unpacks its libraries when it first starts
    n = max(len(M.SONGS), len(M.SOUNDS))
    with ThreadPoolExecutor(8) as pool:
        wrong = [w for some in pool.map(check, range(n), [f"{i}" for i in range(n)]) for w in some]
    print("\n".join(wrong) or f"sound    {len(M.SONGS)} songs, {SECONDS} seconds of each, and {len(M.SOUNDS)} sounds: every note as written; Select stops the music; no frame missed")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
