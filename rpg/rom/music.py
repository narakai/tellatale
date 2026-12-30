#!/usr/bin/env python3
"""The music and the sounds, written down as notes, and as bytes for sound.s: build/rpg/music.inc.

    python3 rpg/rom/music.py OUT          writes it
    python3 rpg/rom/music.py OUT PLAY     and PLAY/*.wav, to listen to without a NES

A song has three voices: a tune (pulse), a bass (triangle) and drums (noise). A note is a name,
an octave and how many eighths it is long: `f#4*3`; `r` is a rest. Bars end with | and are
checked. All tunes were made for this game.

Bytes: 0 a rest, 1-60 a note (C2 is 1), $80 + n: from here on notes are n frames long, $FE from
the beginning, $FF the end. A drum is 1-3 in place of a note.
"""
import re
import struct
import sys
import wave
from pathlib import Path

CPU, FPS = 1789773, 60.0988
NAMES = "c c# d d# e f f# g g# a a# b".split()
FIRST, NOTES = 2, 60                    # octave of note 1; five octaves
AGAIN, STOP = 0xFE, 0xFF
DRUMS = {"k": 1, "h": 2, "s": 3}        # kick, hat, snare: see drum_* in sound.s

# name: frames for an eighth, eighths in a bar, loudness of the tune when a note begins (0-15),
# frames until it is one softer, duty of the pulse (0-3), does it begin again?
SONGS = {
    "tavern": (13, 6, 4, 10, 2, True, """
        g4*2 b4 d5*2 b4 | c5*2 e5 d5*3 | b4*2 g4 a4*2 b4 | a4*3 d4*3 |
        g4*2 b4 d5*2 b4 | c5*2 e5 d5*2 c5 | b4*2 g4 a4*2 f#4 | g4*5 r |
        e5*2 d5 e5*2 g5 | d5*2 b4 g4*3 | c5*2 b4 a4*2 g4 | f#4*3 d4*3 |
        e5*2 d5 e5*2 g5 | d5*2 b4 g4*2 a4 | b4*2 g4 a4*2 f#4 | g4*5 r |""", """
        g2*3 d3*3 | c3*3 g2*3 | g2*3 d3*3 | d3*3 a2*3 |
        g2*3 d3*3 | c3*3 g2*3 | d3*3 d2*3 | g2*5 r |
        c3*3 g2*3 | g2*3 d3*3 | a2*3 e3*3 | d3*3 a2*3 |
        c3*3 g2*3 | g2*3 b2*3 | d3*3 d2*3 | g2*5 r |""", ""),
    "title": (16, 8, 4, 12, 1, True, """
        d4*3 e4 f4*2 a4*2 | g4*3 f4 e4*4 | f4*3 g4 a4*2 c5*2 | a4*6 r*2 |
        d5*3 c5 a4*2 g4*2 | f4*3 g4 a4*4 | g4*2 f4*2 e4*2 c4*2 | d4*6 r*2 |
        f4*2 a4*2 c5*4 | b4*3 a4 g4*4 | a4*2 f4*2 d4*2 f4*2 | e4*6 r*2 |
        f4*2 a4*2 d5*4 | c5*3 b4 a4*2 g4*2 | f4*2 e4*2 c4*2 e4*2 | d4*6 r*2 |""", """
        d2*3 r a2*3 r | c3*3 r g2*3 r | f2*3 r c3*3 r | a2*3 r e2*3 r |
        d2*3 r a2*3 r | d3*3 r a2*3 r | c3*3 r g2*3 r | d2*3 r a2*3 r |
        f2*3 r c3*3 r | g2*3 r d3*3 r | d3*3 r a2*3 r | a2*3 r e2*3 r |
        d2*3 r a2*3 r | f2*3 r g2*3 r | a2*3 r c3*3 r | d3*3 r d2*3 r |""", ""),
    "forest": (14, 6, 4, 12, 2, True, """
        e4 g4 b4 a4*2 g4 | f#4 a4 d5 b4*3 | g4 b4 e5 d5*2 b4 | a4*5 r |
        c5 b4 g4 e4*2 g4 | a4 f#4 d4 a4*3 | b4 a4 g4 f#4*2 d4 | e4*5 r |""", """
        e2*3 b2*3 | d3*3 g2*3 | e2*3 g2*3 | d3*3 a2*3 |
        c3*3 c3*3 | d3*3 d3*3 | b2*3 b2*3 | e2*5 r |""", ""),
    "bridge": (10, 8, 4, 8, 1, True, """
        d4 a4 d5 a4 f4 a4 d5 a4 | c4 g4 c5 g4 e4 g4 c5 g4 | a#3 f4 a#4 f4 d4 f4 a#4 f4 | a3 e4 a4 e4 c#4 e4 a4 e4 |
        d4 a4 d5 a4 f5*2 e5*2 | c4 g4 c5 g4 e5*2 d5*2 | a#3 f4 a#4 f4 d5*2 c5*2 | a4*4 c#5*2 e5*2 |""", """
        d2*8 | c3*8 | a#2*8 | a2*8 | d2*6 d2*2 | c3*6 c3*2 | a#2*6 a#2*2 | a2*4 a2*4 |""", "h r r h r r h r |"),
    "fork": (15, 8, 4, 10, 0, True, """
        a4*2 r e4 a4*2 r*2 | b4*2 r e4 b4*2 r*2 | c5*2 b4*2 g4*2 e4*2 | d4*4 r*4 |
        a4*2 r e4 a4*2 r*2 | g4*2 r d4 g4*2 r*2 | f4*2 g4*2 a4*2 b4*2 | e4*4 r*4 |""", """
        a2*4 r*4 | e2*4 r*4 | c3*4 e2*4 | g2*4 r*4 |
        a2*4 r*4 | g2*4 r*4 | f2*4 d2*4 | e2*4 r*4 |""", ""),
    "mine": (17, 8, 4, 6, 0, True, """
        e4 r*3 f4 r e4 r | r*4 b4 r*3 | d4 r*3 e4 r c4 r | r*4 b3*2 r*2 |
        e4 r*3 g4 r f4 r | r*4 c5 r b4 r | a4 r f4 r d4 r f4 r | e4*3 r*5 |""", """
        e2*2 r*2 e2 e2 r*2 | e2*2 r*2 f2*2 r*2 | d2*2 r*2 d2 d2 r*2 | e2*2 r*2 b2*2 r*2 |
        e2*2 r*2 e2 e2 r*2 | f2*2 r*2 f2*2 r*2 | d2*2 r*2 f2*2 r*2 | e2*2 r*2 e2*2 r*2 |""", "r r h r r r h r | r r r h r r r r |"),
    "chapel": (24, 6, 4, 24, 2, True, """
        d4*2 f4*2 a4*2 | g4*3 f4 e4*2 | f4*2 g4*2 a#4*2 | a4*6 |
        c5*2 a4*2 f4*2 | a#4*3 a4 g4*2 | f4*2 e4*2 c#4*2 | d4*6 |""", """
        d2*4 d3*2 | c3*4 c3*2 | a#2*4 g2*2 | f2*4 a2*2 |
        f2*4 a2*2 | g2*4 a#2*2 | a2*4 a2*2 | d2*4 a2*2 |""", ""),
    "crypt": (28, 8, 3, 26, 0, True, """
        a2*4 a#2*4 | r*2 e3*2 d#3*4 | a2*4 c3*2 b2*2 | g#2*6 r*2 |
        r*2 a3*2 g#3*4 | r*2 f3*2 e3*4 | d#3*3 d3 a#2*4 | a2*6 r*2 |""", """
        a2*8 | a2*6 r*2 | f2*8 | e2*6 r*2 |
        d2*8 | d2*6 r*2 | d#2*8 | a2*6 r*2 |""", "k k r r r r r r |"),
    "tower": (13, 8, 4, 8, 1, True, """
        c4 d#4 g4 d#4 c5*2 g4*2 | c#4 f4 g#4 f4 c#5*2 g#4*2 | d4 f4 b4 f4 d5*2 b4*2 | d#4 g4 c5 g4 d#5*4 |
        f5*2 d#5*2 c5*2 g#4*2 | g4*2 c5*2 d#5*2 c5*2 | d5*2 c5*2 b4*2 d4*2 | c4*6 r*2 |""", """
        c3*2 c3*2 c3*2 c3*2 | c#3*2 c#3*2 c#3*2 c#3*2 | b2*2 b2*2 g2*2 g2*2 | c3*2 c3*2 g2*2 g2*2 |
        f2*2 f2*2 g#2*2 g#2*2 | c3*2 c3*2 c3*2 c3*2 | g2*2 g2*2 g2*2 g2*2 | c3*2 g2*2 c3*2 r*2 |""", "k r h r k r h h |"),
    "battle": (9, 8, 5, 5, 1, True, """
        e4 e4 g4 e4 b4 e4 a4 g4 | e4 e4 g4 e4 c5 b4 a4 g4 | a4 a4 c5 a4 e5 a4 d5 c5 | b4 b4 d#5 b4 f#5 e5 d#5 b4 |
        e4 e4 g4 e4 b4 e4 a4 g4 | e5 d5 b4 d5 g5*2 e5*2 | c5 b4 a4 g4 f#4 a4 d#4 f#4 | e4*4 b3*2 d#4*2 |""", """
        e2 e2 e3 e2 e2 e2 e3 e2 | e2 e2 e3 e2 c3 c3 b2 b2 | a2 a2 a3 a2 a2 a2 a3 a2 | b2 b2 b3 b2 b2 b2 b3 b2 |
        e2 e2 e3 e2 e2 e2 e3 e2 | g2 g2 g3 g2 e2 e2 e3 e2 | a2 a2 a2 a2 b2 b2 b2 b2 | e2 e2 e3 e2 b2 b2 b2 b2 |""", "k h s h k k s h |"),
    "dragon": (12, 8, 5, 9, 2, True, """
        d4*3 d4 f4*2 e4*2 | d4*3 c#4 d4*4 | f4*3 f4 a4*2 g4*2 | f4*2 e4*2 c#4*4 |
        d5*3 c5 a#4*2 a4*2 | g4*3 a4 a#4*4 | a4*2 g4 f4 e4*2 c#4*2 | d4*6 r*2 |""", """
        d2 d2 r d2 d2 r d2 a2 | d2 d2 r d2 d2 r d2 a2 | d2 d2 r d2 f2 r f2 c3 | a2 a2 r a2 a2 r a2 e2 |
        a#2 a#2 r a#2 a#2 r a#2 f2 | g2 g2 r g2 g2 r g2 d2 | a2 a2 r a2 a2 r a2 a2 | d2 d2 r d2 d2 r a2 a2 |""", "k*2 h h s*2 h k |"),
    "glad": (11, 8, 5, 10, 2, False, """
        c4 e4 g4 c5*3 a4*2 | b4*2 c5*2 d5*2 b4*2 | c5*2 e5*2 g5*4 | e5*2 d5*2 c5*4 |""", """
        c3*3 r c3*3 r | g2*3 r g2*3 r | c3*3 r e3*3 r | g2*3 r c2*3 r |""", "k r s r k r s r | k r s r k r s r | k r s r k r s r | k r s r k r r r |"),
    "dead": (20, 8, 4, 14, 2, False, """
        d4*2 c4*2 a3*2 g#3*2 | a3*6 r*2 |""", """
        d3*4 f2*4 | a2*4 d2*3 r |""", ""),
}

# One voice, his: (duty, loudness, frames until softer), then notes with their length in frames.
SOUNDS = {
    "move": (2, 4, 2, "e5"),
    "ok": (2, 5, 2, "a5*2"),
    "tick": (1, 4, 1, "c6*2"),
    "good": (2, 6, 4, "c5*4 e5*4 g5*4 c6*10"),
    "bad": (2, 6, 4, "d#4*7 d4*7 c#4*14"),
    "gain": (1, 6, 4, "g5*4 b5*4 d6*12"),
    "hit": (0, 6, 2, "g4*2 c4*3"),
    "hurt": (3, 7, 3, "a3*3 f3*4 c#3*8"),
}


def number(name):
    m = re.fullmatch(r"([a-g]#?)(\d)", name)
    n = NAMES.index(m[1]) + 12 * (int(m[2]) - FIRST) + 1
    assert 1 <= n <= NOTES, name
    return n


def period(n):
    """For the pulse; the triangle sounds an octave lower with the same."""
    return round(CPU / (16 * 440 * 2 ** ((n - 1 + 12 * FIRST - 57) / 12)) - 1)


def notes(text, bar=0, kinds=number):
    """[(note or 0, how long)]; every bar must be full."""
    out, n = [], 0
    for word in text.split():
        if word == "|":
            assert not bar or n == bar, f"a bar of {n}, not {bar}: ... {out[-8:]}"
            n = 0
            continue
        name, _, long = word.partition("*")
        long = int(long or 1)
        out.append((0 if name == "r" else kinds(name), long))
        n += long
    return out


def stream(line, frames, end):
    out, last = [], 0
    for note, long in line:
        long *= frames
        while long:                     # a very long note is struck again
            part = long if long < 0x7E else long // 2
            assert part < 0x7E
            if part != last:
                out.append(0x80 + part)
                last = part
            out.append(note)
            long -= part
    return [*out, end]


def voices(name):
    frames, bar, *_, tune, bass, drums = SONGS[name]
    lines = notes(tune, bar), [(n + 12 if n else 0, l) for n, l in notes(bass, bar)], notes(drums, bar, DRUMS.get)
    long = [sum(l for _, l in line) for line in lines]
    assert long[0] == long[1] and (not long[2] or long[0] % long[2] == 0), f"{name}: {long}"
    return frames, lines


def player(name, seconds):
    """What a song does, frame by frame: (tune, its loudness, bass, drum). 0: silent."""
    frames, lines = voices(name)
    _, _, loud, soft, _, again, *_ = SONGS[name]
    out = []
    for v, line in enumerate(lines):
        track = []
        while line and len(track) < seconds * 60:
            for note, long in line:
                long *= frames
                parts = [long] if long < 0x7E else [long // 2, long - long // 2]
                for part in parts:
                    track += [(note, t, part) for t in range(part)]
            if not again:
                break
        out.append(track)
    return out


def listen(name, path, rate=22050):
    """A sketch of the sound: square waves, a triangle, noise."""
    _, _, loud, soft, duty, *_ = SONGS[name]
    tracks = player(name, 40)
    length = max(map(len, tracks))
    share, phase, data, seed = (.125, .25, .5, .75)[duty], [0, 0], [], 1
    for f in range(length):
        a, b, d = (t[f] if f < len(t) else (0, 0, 1) for t in tracks)
        for _ in range(int(rate / FPS)):
            s = 0
            if a[0]:
                phase[0] = (phase[0] + CPU / (16 * (period(a[0]) + 1)) / rate) % 1
                s += (phase[0] < share) * max(1, loud - a[1] // soft) * .02
            if b[0] and b[1] < b[2] - 2:
                phase[1] = (phase[1] + CPU / (32 * (period(b[0]) + 1)) / rate) % 1
                s += abs(phase[1] * 2 - 1) * .2
            if d[0]:
                seed = seed * 1103515245 + 12345 & 0x7FFFFFFF
                s += (seed >> 16 & 1) * max(0, (3, 2, 6)[d[0] - 1] - d[1]) * .015
            data.append(int(s * 32000))
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", ""))
        w.writeframes(struct.pack(f"<{len(data)}h", *data))


def main(out, play=None):
    text, table, size = [], {"lo": [], "hi": []}, 0
    row = lambda name, values: f"{name}: .byte " + ",".join(map(str, values)) + "\n"
    for name, (frames, _, loud, soft, duty, again, *_) in SONGS.items():
        for v, line in enumerate(voices(name)[1]):
            label = f"notes_{name}_{v}"
            data = stream(line, frames, AGAIN if again else STOP) if line else [STOP]
            text.append(row(label, data))
            size += len(data)
            table["lo"].append(f"<{label}")
            table["hi"].append(f">{label}")
    sounds = {"lo": [], "hi": []}
    for name, (duty, loud, soft, line) in SOUNDS.items():
        data = stream(notes(line), 1, STOP)
        text.append(row(f"notes_{name}", data))
        size += len(data)
        sounds["lo"].append(f"<notes_{name}")
        sounds["hi"].append(f">notes_{name}")
    voice = lambda some: ([d << 6 | 0x30 for *_, d in some], [l for l, _, _ in some], [s for _, s, _ in some])
    a = voice([(s[2], s[3], s[4]) for s in SONGS.values()])
    b = voice([(l, s, d) for d, l, s, _ in SOUNDS.values()])
    for kind, (duty, loud, soft) in ("song", a), ("sound", b):
        text += [row(f"{kind}_duty", duty), row(f"{kind}_loud", loud), row(f"{kind}_soft", soft)]
    for kind, t in ("song", table), ("sound", sounds):
        text += [row(f"{kind}_{half}", t[half]) for half in t]
    periods = [0] + [period(n) for n in range(1, NOTES + 1)]
    assert max(periods) < 2048
    text += [row("period_lo", (p & 255 for p in periods)), row("period_hi", (p >> 8 for p in periods))]
    (out / "music.inc").write_text("; generated by rpg/rom/music.py\n" + "".join(text))
    (out / "songs.inc").write_text("; generated by rpg/rom/music.py\n" + "".join(
        [f"SONG_{n.upper():<8} = {i}\n" for i, n in enumerate(SONGS)] + [f"SOUND_{n.upper():<7} = {i}\n" for i, n in enumerate(SOUNDS)] +
        [f"AGAIN = {AGAIN}\nSTOP = {STOP}\n"]))
    print(f"music: {len(SONGS)} songs, {len(SOUNDS)} sounds, {size} bytes of notes")
    if play:
        play.mkdir(parents=True, exist_ok=True)
        for name in SONGS:
            listen(name, play / f"{name}.wav")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
