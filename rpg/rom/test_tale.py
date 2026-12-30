#!/usr/bin/env python3
"""Whole games on the NES against the same games on the computer: the rules of rpg/game.py, the
words of rpg/play.py, the same dice. Every page, menu, die, heart, coin, thing and friend, and
every picture, dot for dot, against pictures.py.

    make -C rpg test-tale              three games
    python3 rpg/rom/test_tale.py 12    twelve; 12 100: from seed 100
"""
import collections
import functools
import random
import re
import sys
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build/rpg"
sys.path[:0] = [str(ROOT / "rpg/rom"), str(ROOT / "rpg"), str(ROOT / "scripts"), str(ROOT / "tests")]
import game  # noqa: E402
import play  # noqa: E402
import world as W  # noqa: E402
from game import COLS, MOST_HEARTS, PEOPLE, ROWS, box, capitals  # noqa: E402
from mesen import mesen  # noqa: E402
from oldman import Dice  # noqa: E402
from tale import LETTER  # noqa: E402
from data import HELP, PLACES, SONG as PLACE_SONG, TITLES  # noqa: E402
from music import SONGS  # noqa: E402
import pictures  # noqa: E402

CPU, FRAME = 1789773, 29780.5
ITEMS, WHO, HEROES, SIGN = list(W.ITEMS), list(PEOPLE), list(W.HEROES), pictures.SIGNS
LUA = r"""
local RAM, NT, CPU = emu.memType.nesInternalRam, emu.memType.nesNametableRam, emu.cpuType.nes
math.randomseed(@SEED@)
local function byte(a) return emu.read(a, RAM) end
local function now() return emu.getState()["cpu.cycleCount"] end
local function at(a, f) emu.addMemoryCallback(f, emu.callbackType.exec, a, a, CPU) end
local menus, pages, buttons, pressed, why = 0, 0, {}, 0, ""
local nmi, longest, last, bad, lowest, on = 0, 0, 0, 0, 255, false
if @WATCH@ == 1 then                             -- slow: one game is enough
at(@nmi@, function() nmi = now(); lowest = math.min(lowest, emu.getState()["cpu.sp"]) end)
emu.addMemoryCallback(function(_, v) on = v ~= 0 end, emu.callbackType.write, 0x2001, 0x2001, CPU)
at(@irq@, function() longest = math.max(longest, now() - nmi) end)
emu.addMemoryCallback(function()                 -- once the picture is on: only in vblank
  if not on then return end
  local s = emu.getState()["ppu.scanline"]
  if s < 241 or s > 260 then bad = bad + 1 else last = math.max(last, s) end
end, emu.callbackType.write, 0x2005, 0x2007, CPU)
end
at(@choose@, function() menus = menus + 1 end)
at(@wait_page@, function() pages = pages + 1 end)
at(@chosen@, function()
  print(string.format("CHOSEN %d %02x%02x%02x%02x", emu.getState()["cpu.x"], byte(0xE7), byte(0xE8), byte(0xE9), byte(0xEA)))
  pressed = now(); why = "WAIT"
end)
at(@rolled@, function() print(string.format("DIE %d %d", byte(@die@), byte(@need@))) end)
at(@putc@, function()
  if pressed > 0 then print(why .. " " .. now() - pressed); pressed = 0 end
end)
if @RULES@ == 1 then                             -- what the network would be told
  local heard = ""
  at(@listen@, function() heard = "" end)
  at(@feed@, function() heard = heard .. string.format("%02x", emu.getState()["cpu.x"]) end)
  at(@think@, function()
    local s = "KNOWS "
    for i = 0, byte(@knows@) - 1 do s = s .. string.format("%02x", byte(@known@ + i)) end
    print(s .. " " .. heard .. "."); heard = ""
  end)
end
local function pause(n) for _ = 1, n do coroutine.yield() end end
local function press(b) buttons = { [b] = true }; pause(3); buttons = {}; pause(3) end
local letters = {}
for c = 126, 32, -1 do letters[emu.read(@glyphs@ + c - 32, emu.memType.nesMemory)] = string.char(c) end
letters[0] = " "
local function text(y)
  local s = ""
  for x = 3, 28 do s = s .. (letters[emu.read(y * 32 + x, NT)] or "\\") end
  return s
end
-- What is above the box: which picture, and all its dots, the first time that it is seen.
local pictures = {}
local function picture(key)
  if not key then
    key = string.format("%d %d %d %d", byte(@stage@), byte(@alone@), byte(@across@), byte(@label_at@))
    print("PICTURE " .. key)
  end
  if pictures[key] then return end
  pictures[key] = true
  local s, out = emu.getScreenBuffer(), {}
  for i = 24 * 256 + 1, 136 * 256 do out[#out + 1] = string.format("%06x", s[i] & 0xFFFFFF) end
  local f = assert(io.open("@OUT@/" .. key:gsub(" ", "_") .. ".dots", "w"))
  f:write(table.concat(out, " ")); f:close()
end
local function screen(kind, rows)
  print(kind)
  for _, y in ipairs(rows) do print("ROW " .. text(y)) end
end
local shots = 0
local function shot(name)
  if @SHOTS@ == 0 then return end
  shots = shots + 1
  local f = assert(io.open(string.format("@OUT@/%03d-%s.png", shots, name), "wb"))
  f:write(emu.takeScreenshot()); f:close()
end
local seen, read, games = 0, 0, 0
local function title()                           -- all of it but the two lines of text
  if pictures.title then return end
  pictures.title = true
  local s, out = emu.getScreenBuffer(), {}
  for i = 1, 192 * 256 do out[i] = string.format("%06x", s[i] & 0xFFFFFF) end
  local f = assert(io.open("@OUT@/title.dots", "w"))
  f:write(table.concat(out, " ")); f:close()
end
local player = coroutine.create(function()
  while true do
    while byte(@waiting@) == 0 and menus == seen and byte(@titling@) == 0 do coroutine.yield() end
    if byte(@titling@) > 0 then
      pause(math.random(5, 60)); title(); shot("title"); press(math.random(2) == 1 and "start" or "a")
      while byte(@titling@) > 0 do coroutine.yield() end
    end
    while (byte(@waiting@) == 0 or pages == read) and menus == seen do coroutine.yield() end
    if pages > read then
      read = pages
      pause(2)
      picture()
      print("HEARS " .. byte(@place@) .. " " .. byte(@song@))
      screen("PAGE", { 19, 21, 23, 25 }); shot("page")
      pressed = now(); why = "NEXT"; press("a")
    else
      seen = menus
      pause(12)
      local title = text(6):find("Who are you", 1, true)
      if title then games = games + 1 end
      if not title then picture() end
      screen("MENU", { 2, 19, 21, 23, 25 }); shot("menu")
      if not title then
        local s = "OWNS "
        for i = 0, @ITEMS@ - 1 do s = s .. (byte(@facts@ + i) > 0 and "1" or "0") end
        s = s .. " "
        for i = 0, @PEOPLE@ - 1 do s = s .. (byte(@friends@ + i) > 0 and "1" or "0") end
        print(s .. " " .. byte(@song@))
      end
      if not title and math.random(3) == 1 then  -- open the bag and close it: the menu must be the same
        press("b"); pause(6)
        screen("BAG", { 19, 21, 23, 25 }); shot("bag"); press("start"); pause(6)
        if byte(@waiting@) > 0 then screen("BAG", { 19, 21, 23, 25 }); shot("friends"); press("a"); pause(8) end
        screen("AGAIN", { 19, 21, 23, 25 })
      end
      if games > @GAMES@ then return end
      if title then pause(math.random(1, 90)) end
      for _ = 1, math.random(0, 4) do press(math.random(3) == 1 and "up" or "down"); pause(3) end
      if title then picture(string.format("@TOP@ %d 255 254", byte(@row@))) end
      press(math.random(4) == 1 and "start" or "a")
      if byte(@left@) > 0 then pause(40); shot("die") end
    end
  end
end)
emu.addEventCallback(function() emu.setInput(buttons, 0) end, emu.eventType.inputPolled)
local frames = 0
emu.addEventCallback(function()
  frames = frames + 1
  if coroutine.status(player) == "dead" then return end
  local ok, err = coroutine.resume(player)
  if not ok then print("LUA " .. tostring(err)); emu.stop(1) end
  if coroutine.status(player) == "dead" then
    print(string.format("MACHINE %d %d %d %d %d", longest, last, bad, lowest, frames))
    emu.stop(0)
  end
end, emu.eventType.endFrame)
"""


class Dealer(Dice):
    """Python's random module, as the 6502 does it."""
    def __init__(self):
        super().__init__(0, 0, 0, 0)

    def below(self, n):
        while (k := self.randrange() & 31) >= n:
            pass
        return k

    def choice(self, options):
        return options[self.randrange() if len(options) == 256 else self.below(len(options))]

    def randint(self, low, high):
        return low + self.below(high - low + 1)

    def sample(self, options, count):
        options = list(options)
        while len(options) > count:
            options.pop(self.below(len(options)))
        return options

    def choices(self, options, weights):
        pairs = list(zip(options, weights))
        if options[0] in ITEMS:
            pairs.sort(key=lambda p: ITEMS.index(p[0]))
        k = self.below(sum(w for _, w in pairs))
        for o, w in pairs:
            if k < w:
                return [o]
            k -= w


def fighting(menu):
    return menu[0][2:] == capitals("strike")


class Mirror:
    """The player on the computer: takes the choices made on the NES, and compares what it shows."""

    def __init__(self, log, dealer):
        self.log, self.dealer, self.fight, self.at, self.told, self.seen = collections.deque(log), dealer, [], 0, [], []
        self.songs = collections.Counter()

    def next(self, kind):
        self.at += 1
        while self.log and self.log[0][0] == "PICTURE":
            self.seen.append(self.log.popleft()[1])
        got = self.log.popleft() if self.log else ("the end", None)
        assert got[0] == kind, f"step {self.at}: the NES shows {got}, not a {kind.lower()}; so far: {self.told[-3:]}"
        return got[1]

    def arrive(self, g):
        pass

    def bag(self, g, menu):
        """Things three in a row; friends two in a row, with a heart, if there are any."""
        def page(names, n, wide):
            rows = ["".join(x.ljust(wide) for x in names[i:i + n]).rstrip() for i in range(0, len(names), n)]
            return [" " + r for r in rows] + [""] * (4 - len(rows))
        want = [page([i.capitalize() for i in ITEMS if i in g.items], 3, 8) if g.items else [" Your bag is empty.", "", "", ""]]
        if g.friends:
            want.append(page([SIGN["HEART"] + " " + {"woman": "Old woman"}.get(w, w.capitalize()) for w in WHO if w in g.friends], 2, 12))
        flags = lambda all_of, mine: "".join(str(int(x in mine)) for x in all_of)
        *owns, song = self.next("OWNS")
        assert owns == [flags(ITEMS, g.items), flags(WHO, g.friends)], f"step {self.at}: not {g.items} {g.friends}"
        song = list(SONGS)[int(song) - 1]
        self.songs[song] += 1
        assert song == ("battle" if fighting(menu) else PLACE_SONG[g.place]), f"step {self.at}: {song} plays at {g.place}, {menu}"
        if not self.log or self.log[0][0] != "BAG":
            return
        for w in want:
            got = [r.rstrip() for r in self.next("BAG")]
            assert got == w, f"step {self.at}: in the bag {got}, not {w}"
        got = [r.rstrip() for r in self.next("AGAIN")]
        assert got == menu, f"step {self.at}: after the bag {got}, not {menu}"

    def pages(self, text):
        lines = box(text)
        for i in range(0, len(lines), ROWS):
            want = (lines[i:i + ROWS] + [""] * ROWS)[:ROWS]
            got = [r[1:].rstrip() for r in self.next("PAGE")]
            assert got == want, f"step {self.at}:\n  NES      {got}\n  computer {want}"
        self.told.append(capitals(text))

    def flush(self):
        if self.fight:
            self.pages(" ".join(self.fight))
        self.fight = []

    def hear(self, line, fixed):
        if fixed:
            self.fight.append(line)
        else:
            self.flush()
            self.pages(line)

    def die(self, die, target, good):
        got = self.next("DIE")
        assert got == [die, max(2, target)], f"step {self.at}: a die of {got}, not {die, target}"
        self.told.append(f"[{die}] {max(2, target)} or more")

    def choose(self, labels, g):
        self.flush()
        rows = self.next("MENU")
        lines = [(">" if i == 0 else " ") + " " + capitals(l) for i, l in enumerate(labels)] + [""] * (4 - len(labels))
        assert [r.rstrip() for r in rows[1:]] == lines, f"step {self.at}: {rows[1:]}, not {lines}"
        if g:
            hearts = (SIGN["HEART"] * g.hearts).ljust(MOST_HEARTS, SIGN["LOST_HEART"])
            assert rows[0][:10] == f"{hearts} {SIGN['COIN']}{g.gold:>2}", f"step {self.at}: {rows[0]!r}, not {hearts} {g.gold}"
            assert g.place == "top" or rows[0][10:].strip() == TITLES[g.place], f"step {self.at}: {rows[0]} is not {g.place}"
            stage, hero, across, _ = self.seen[-1]
            assert (stage, hero) != () and HEROES[hero] == g.hero, f"step {self.at}: hero {hero}, not {g.hero}"
            self.bag(g, lines)
        row, luck = self.next("CHOSEN")
        self.dealer.x, self.dealer.a, self.dealer.b, self.dealer.c = luck
        self.told.append("> " + capitals(labels[row]))
        return row


class Same(play.Told):
    def picker(self, m, weights):
        m.lines = sorted(m.lines, key=lambda l: LETTER[m.part][l])
        return self.network.pick(m)


def wrong_songs(heard, counts):
    """On every page the song of its place, or of a fight, or of an end; you may leave the top with empty hands."""
    wrong = []
    for place, song in (map(int, h.split()) for h in heard):
        place, song = PLACES[place], list(SONGS)[song - 1]
        counts[place, song] += 1
        if song not in {PLACE_SONG[place], *(["dead"] if place == "tavern" else ["battle", "glad", *["dead"] * (place == "top")])}:
            wrong.append(f"{song} plays at {place}")
    return wrong


def symbols(rom):
    table = (BUILD / f"{rom}.dbg").read_text()
    return {m[1]: int(m[2], 16) for m in re.finditer(r'^sym\t.*?name="(\w+)".*?val=0x([0-9A-F]+)', table, re.M)}


def number(picture):
    return int(re.search(rf"PIC_{picture} *= (\d+)", (BUILD / "pictures.inc").read_text())[1])


def parse(lines):
    log, extra = [], collections.defaultdict(list)
    for l in lines:
        kind, _, rest = l.partition(" ")
        if kind in ("PAGE", "MENU", "BAG", "AGAIN"):
            log.append((kind, []))
        elif kind == "ROW":
            log[-1][1].append(rest)
        elif kind == "CHOSEN":
            row, luck = rest.split()
            log.append((kind, (int(row), tuple(bytes.fromhex(luck)))))
        elif kind == "OWNS":
            log.append((kind, rest.split()))
        elif kind in ("DIE", "PICTURE"):
            log.append((kind, [int(x) for x in rest.split()]))
        elif kind == "KNOWS":
            log.append((kind, [bytes.fromhex(x) for x in rest[:-1].split(" ")]))
        elif kind in ("WAIT", "NEXT", "MACHINE", "LUA", "HEARS"):
            extra[kind].append(rest)
    return log, extra


def emulate(seed, rom="tale", games=1, shots=False, watch=False):
    """What the NES shows in these games, step by step; and what else was measured."""
    out = BUILD / "games" / f"{rom}-{seed}"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.dots"):
        old.unlink()
    values = {**symbols(rom), "SEED": seed if isinstance(seed, int) else 0, "OUT": out, "GAMES": games, "RULES": int(rom != "tale"), "ITEMS": len(ITEMS), "TOP": number("BACK_TOP"), "PEOPLE": len(WHO), "SHOTS": int(shots), "WATCH": int(watch)}
    nes, lua = out / "game.nes", out / "game.lua"
    nes.write_bytes((BUILD / f"{rom}.nes").read_bytes())
    lua.write_text(re.sub(r"@(\w+)@", lambda m: str(values[m[1]]), LUA))
    log, extra = parse(mesen(nes, lua, 600).splitlines())
    assert extra["MACHINE"], extra
    return log, extra


everything = functools.cache(pictures.everything)


@functools.cache
def drawn():
    _, _, _, figures, backdrops = everything()
    return ["boot", *figures, "title", *(f"back_{b}" for b in backdrops)], figures, backdrops


CHOOSING = 254                  # instead of a label: the four heroes, before the tale


def dots(stage, hero, across):
    """Rows 3-16 of a picture as NES colours."""
    names, figures, backdrops = drawn()
    who = [(HEROES[hero], pictures.HERO_AT if across < 255 else pictures.ALONE_AT)] if hero < 255 else []
    if across < 255:
        who.append((names[across], pictures.column(figures[names[across]])))
    colour = {c: v for c, (v, _) in pictures.NES.items()} | {" ": 0x0F}
    if across < 255 and names[across] == "teller":
        colour |= dict(zip("Rrm", pictures.TELLER))
    return [colour[c] for row in pictures.screen(figures, backdrops, names[stage][5:], *who)[8:] for c in row]


def title_dots():
    tiles, glyph, _, figures, _ = everything()
    colour = {c: v for c, (v, _) in pictures.NES.items()} | {" ": 0x0F}
    return [colour[c] for row in pictures.title_screen(glyph, tiles, figures)[1][:192] for c in row]


def wrong_dots(folders):
    """Every picture that was seen against pictures.py: rows 3-16, below hearts and names."""
    names, _, _ = drawn()
    keys, wrong, seen = {}, [], {}
    for file in sorted(f for d in folders for f in Path(d).glob("*.dots")):
        if file.stem == "title":
            seen.setdefault("title", {}).setdefault(file.read_bytes(), file)
            continue
        stage, hero, across, label = map(int, file.stem.split("_"))
        if names[stage] != "back_nothing":          # there the name stands in the middle
            seen.setdefault((stage, hero, across, label == CHOOSING), {}).setdefault(file.read_bytes(), file)
    for key, shown in seen.items():
        want = title_dots() if key == "title" else dots(*key[:3])
        first = 5 * 8 * 256 if key[3] is True else 0    # "Who are you?" stands above the heroes
        want = want[first:]
        for got, file in shown.items():
            got = got.decode().split()[first:]
            pairs = set(zip(want, got))
            if any([keys.setdefault(w, g) != g for w, g in pairs]) or len(got) != len(want):
                wrong.append(f"{file}: {sum(keys[w] != g for w, g in zip(want, got))} wrong dots")
    if len(set(keys.values())) != len(keys):
        wrong.append(f"colours are mixed up: {keys}")
    return {(names[k[0]][5:], names[k[2]] if k[2] < 255 else "", k[1]) for k in seen if k != "title"}, wrong


def same_game(mirror, dealer, teller):
    """The next game on the NES, once more on the computer."""
    hero = list(W.HEROES)[mirror.choose(list(W.HEROES), None)]
    game.random = types.SimpleNamespace(Random=lambda _: dealer)
    g = Same(mirror, hero, 0, teller).play()
    mirror.flush()
    return g


def run(seed, shots=False, watch=False):
    log, extra = emulate(seed, shots=shots, watch=watch)
    dealer = Dealer()
    mirror = Mirror(log, dealer)
    g = same_game(mirror, dealer, play.Teller(rng=dealer))
    mirror.next("MENU")
    return dict(seed=seed, hero=g.hero, end=g.end, told=mirror.told, steps=mirror.at, waits=[int(w) / CPU for w in extra["WAIT"]],
                nexts=[int(w) / CPU for w in extra["NEXT"]], machine=[int(x) for x in extra["MACHINE"][0].split()], seen=g.seen)


def attempt(seed, watch=False):
    try:
        return run(seed, watch=watch)
    except (AssertionError, StopIteration) as wrong:
        return f"game {seed}: {wrong}"


def main():
    count, first = [*map(int, sys.argv[1:]), *(3, 0)[len(sys.argv) - 1:]]
    emulate("first", games=0)                           # alone: Mesen unpacks its libraries when it first starts
    with ProcessPoolExecutor(6) as pool:
        games = list(pool.map(attempt, range(first, first + count), [True] + [False] * (count - 1)))
    for g in games:
        print(g if isinstance(g, str) else f"game {g['seed']:<4}{g['hero']:<9}{g['end']:<8}{g['steps']} pages, menus and dice, "
              f"{g['machine'][4] / 60.1 / 60:.0f} minutes, all equal")
    good = [g for g in games if not isinstance(g, str)]
    seen, wrong = wrong_dots(BUILD / "games" / f"tale-{s}" for s in range(first, first + count))
    print("\n".join(wrong) or f"pictures {len(seen)} different ones, every dot right")
    if good:
        m = list(zip(*(g["machine"] for g in good)))
        for key, name in ("waits", "a choice (with the die)"), ("nexts", "turning a page"):
            w = [w for g in good for w in g[key]]
            print(f"waiting  from {name} to what he does next: {sum(w) / len(w):.1f} s, at most {max(w):.1f}")
        print(f"screen   NMI at most {max(m[0])} cycles, last write on line {max(m[1])} of 241-260, {sum(m[2])} outside")
        print(f"stack    down to $1{min(m[3]):02X}; the network starts below $1D0")
        print(f"events   {len({s for g in good for s in g['seen']})} different ones, ends: " + ", ".join(sorted({g['end'] for g in good})))
        sys.exit(bool(wrong) or len(good) < len(games) or sum(m[2]) > 0 or min(m[3]) < 0xD4)
    sys.exit(1)


if __name__ == "__main__":
    main()
