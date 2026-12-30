# Tell a Tale

English | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

An old man in a tavern tells a story, and you are in it: a fighter, an elf, a dwarf or a thief, on the way to a red
dragon. You choose what to do, a die decides how it goes, and he tells what came of it. Apart from the short lines of a
fight, nothing he says is stored in the game: a tiny language model on the NES finds the words, letter by letter.

**[Play it in your browser](https://narakai.github.io/tellatale/)**, on a computer or a phone. Or download the
[ROM](https://github.com/narakai/tellatale/releases/tag/tale-v1.0) for an emulator that knows mapper 30.

<p>
  <img src="docs/title.png" width="32%" alt="The title: a fighter faces a red dragon">
  <img src="docs/tavern.png" width="32%" alt="The old man begins his story in the tavern">
  <img src="docs/chapel.png" width="32%" alt="A skeleton in the chapel, and four things to do">
</p>

## Play

| Button | |
|---|---|
| Up, Down | choose |
| A or Start | confirm, turn the page; hold A to make him talk faster |
| B | open the bag, while there is something to choose |
| Select | music off and on |

What was taken, who is lying, whom you meet on the road, the die and his words are different in every game. A game takes
five minutes or more. The source gives the story away, so play first.

## Build

Needs `cc65`, Python 3 (standard library only), and Mesen 2 in `tools/mesen/`.

    make -C rpg tale        # build/rpg/tale.nes
    make -C rpg run-tale    # open it in Mesen
    make -C rpg test-net    # the network: equal to the reference, and how fast
    make -C rpg test-tale   # whole games, every word and every picture against the reference
    make -C rpg test-rules  # many quick games, the rules alone
    make -C rpg test-sound  # every song and sound, note by note
    make -C rpg test-web    # whole games in the page's own emulator (needs Node.js)

## How it works

A language model small enough to be *compiled into the game*. No table holds its
208,320 weights and no loop reads them: every nonzero one is part of an instruction, and running
the program is the inference. Only the letters, the cards, the dictionary and the spelling habits are looked up.

![From a story to a cartridge](docs/overview.en.svg)

| | |
|---|---:|
| ternary weights | 208,320 |
| nonzero | 160,938 |
| 6502 additions they compile to | **81,974** |
| state | 224 values of 0-6 |
| alphabet | 34 symbols |
| cards | 88 |
| dictionary | 773 words |
| code and tables of the network | 26 banks of 16 KB |
| RAM | the console's own 2 KB, no more |
| one letter through the network | **142,635 cycles** |
| choosing the next letter | 6,907 cycles |
| both together | **0.084 s** at 1.79 MHz |
| ROM against the reference | 2,770 letters: every state, gist and choice equal |

Cycles were measured in Mesen 2, without the music. It has not run on a real console yet.

### The program keeps the facts, the network finds the words

Hearts, gold, the bag, the die and the road are ordinary code. Before the old man speaks, the program puts
cards on the table: who you are, whom you meet, whether they are hurt, what you promised, how the die fell. There are 88 of
them, usually about five at once. Then the network hears what you chose, thinks, and speaks. It also decides
whom you meet next, by naming one letter from those that the program allows.

Every sentence starts from an empty state, so nothing old can confuse him: all he has to know is on the cards.
Names are left to the program. Where one belongs, the network says two spaces and a letter, and the program writes
the goblin, the chapel, the rope, he or she in its place.

### A recurrent network, because there are 2 KB of RAM

A transformer looks back at everything said so far, so it has to keep it. This network
keeps 224 small numbers, whatever the length of the text. For every letter, each of the
224 units works out two sums:

```
g = gate_w · h + gate_e[letter] + gate_c      how much of the old value to keep: 0, 1/3, 2/3, all
c = cand_w · h + cand_e[letter] + cand_c      the new value, 0-6
h = blend[keep][old][new]                     one lookup in a 256-byte table
```

![What happens for every letter](docs/letter.en.svg)

The weights in `gate_w` and `cand_w` are -1, 0 or 1. A product is then an addition, a
subtraction or nothing, and a 6502, which cannot multiply, does not have to.

`gate_c` and `cand_c` hold what he must not forget, and cost two additions per unit:

- **The cards.** Each card is a vector. Their sum is there at every letter.
- **The gist.** When he has heard what you chose, the state goes through one more ternary matrix, once.
  The result is added at every letter of the reply and keeps him on the subject.

### The weights are the program

![The weights are the program](docs/program.en.svg)

```asm
    adc $4F         ; a weight of +1: 2 bytes, 3 cycles
    adc $A2         ; another one
                    ; a weight of 0: nothing at all
```

The pointer is part of the instruction. `adc $4F` is two bytes, `$65` for "add" and `$4F` for where: the address says which
of the 224 values this weight is connected to, and that the instruction is there at all says that the weight is not 0. The
usual way keeps those connections in a table and walks through it, at 13 cycles for each weight; written out, it is 3
(4 for a shared value outside zero page). The price is hundreds of kilobytes of `adc`, and ROM is what a cartridge has plenty of.

A value is at most 6, so 42 of them stay below 256: within such a chunk nothing can
carry, and `adc` follows `adc` with no `clc` and no high byte. What has to be subtracted is
added up first, flipped once with `eor #$FF`, and the rest is added on top.

### Work out once what many units want

![Work out once what many units want](docs/share.en.svg)

Many units add the same two values together. The compiler looks for the pair that is
wanted most, gives the sum (or difference) a byte of its own, and starts again; shared
values are built from each other, so one instruction can do the work of four weights. It
stops at 660, when the RAM is full. The most used ones live in zero page.

### Only real words

One wrong letter in the middle of a word, and the rest of the sentence is lost. So the 773 words he has
learned are in the ROM as a small tree, and he may only take a letter that leads to one of them. What he says is still his
choice. It is faster, too: only the letters that are possible get a score.

Which letters tend to follow the last two needs no thinking either, so it is a table of 39 KB. One row of it is added
to the scores, and leaves the network free for what he means instead of how it is spelled.

### Rolling the dice without a softmax

Always taking the likeliest letter makes him repeat himself. Sampling properly would need
exponentials and a division. Adding Gumbel noise to every score and taking the largest
does the same job, up to the rounding of the noise: the ROM needs a table of 256 bytes and a small random number generator.
Letters far behind the best are left out. That leaves him most of his variety, with fewer slips.

### Two kilobytes, and 512

| RAM | bytes |
|---|---:|
| the state, the next state, the sum of the cards | 896 |
| shared values | 660 |
| the game: bag, friends, hearts, menus, a line of text, music | 384 |
| stack, text queue and the rest | 108 |

| ROM | banks of 16 KB |
|---|---:|
| the network, cards, dictionary, habits | 26 |
| pictures | 3 |
| free | 2 |
| rules, screen, music, what everybody needs (always there) | 1 |

The network needs the whole processor while it works. So music, letters and buttons live in the 60 interrupts a second,
and pictures are only built between two sentences, in RAM borrowed from the network.

### Pictures and music

Every meeting has its own picture. Heroes, monsters and places are drawn dot by dot in Python, checked against the
limits of the machine (four palettes, 256 tiles, eight sprites on a line) and packed. Every place has a tune of its
own, lively in the tavern and dark in the crypt: 13 songs and 8 sounds, written down as notes in `rpg/rom/music.py`.

### Training

On a Mac, in PyTorch. The corpus is the game itself, played at random by the computer: every turn gives the cards, what was
chosen, and a line that is right for it. Training starts smooth and hardens in two moves: first the
state is rounded, then the weights are pinned to -1, 0 or 1 a few at a time while the
others keep learning around them. It ends on exactly the integers the 6502 sees. The model in the ROM took 150,000 steps, about
two and a half hours.

A script grades him: does the sentence fit the cards, and is it said cleanly?

| | right |
|---|---:|
| every way a choice can turn out | 99.3% |
| sentences in whole games | 99.4% |
| meetings he was never taught, such as a hurt goblin | 94.7% |
| whole games without a single slip | 86.3% |

In 400 more games, played just as the ROM plays them, 99.5% of the sentences were right and 85% of the games had no slip.

What helped most was training longer from scratch. What did not:

- **Mending.** Free some of the weights, train, pin them again. The loss went down, the slips did not.
- **Dice as cards.** Let the program roll which way to begin a sentence, instead of leaving it to the noise. He then mumbled more: 4.3%
  of the games were clean, against 11.7% without it, after equally short training.

### How we know it is right

`rpg/play.py` and `scripts/oldman.py` are the game's network in plain Python integers, and the specification. `test-net`
compares all 224 values after every letter. `test-tale` lets a scripted player play in Mesen and then plays the same game in
Python with the same dice: every page, menu, die and the bag have to be equal, and every dot of the pictures.
`test-web` does the same with the emulator of the page.

### What he cannot do

- About one sentence in two hundred is muddled.
- He speaks English only, and you cannot type to him: you choose from what there is to do.
- [elya-nes](https://github.com/Scottcjn/elya-nes) put a language model on the NES before us:
  a transformer that writes little stories. This is a different kind of network with a
  different job.

## Play without a NES, or retrain him

    python3 rpg/play.py                                # the same tale in a terminal
    python3 rpg/play.py --hero elf --seed 7

Retraining needs PyTorch in `.venv` (Python 3.11):

    .venv/bin/python rpg/learn.py --name mine --steps 150000 --plan 0.12 0.2 0.7
    .venv/bin/python rpg/learn.py --exam mine

## Layout

| Path | What |
|---|---|
| `rpg/world.py`, `rpg/people.py` | the story: heroes, places, meetings, endings |
| `rpg/game.py` | the rules, and the game for a terminal |
| `rpg/play.py`, `rpg/teller.json` | the same with the network, and the trained model |
| `rpg/tale.py`, `rpg/learn.py`, `rpg/exam.py` | what he learns from, training, exam |
| `rpg/draw.py`, `rpg/people_art.py`, `rpg/places.py`, `rpg/title.py` | the pictures |
| `rpg/rom/tale.s`, `screen.s`, `scene.s`, `sound.s` | the game on the NES: rules, text, pictures, music |
| `rpg/rom/brain.s`, `speak.inc`, `compile.py` | the network on the NES, and its compiler |
| `rpg/rom/data.py`, `pictures.py`, `music.py` | turn story, pictures and notes into bytes |
| `rpg/rom/test_*.py` | the tests |
| `scripts/compile_net.py`, `scripts/oldman.py`, `train/model.py`, `src/net.inc` | the network itself: compiler, integer reference, training, macros |
| `scripts/build_diagrams.py` | draws the diagrams on this page |
| `docs/` | this page's pictures, and the page to play on: `index.html` with `nes.js`, a small NES written for it |
| the rest of `src/`, `scripts/`, `train/`, `tests/` | an earlier game with the same old man, built by `make` |

## Before you change the code

- The board has bus conflicts: switch banks only through the `banks` table.
- The NMI must never switch banks, since the network has its own selected. Music and its notes stay in the fixed bank.
- The rules are in `rpg/game.py` and in `rpg/rom/tale.s`. Change both; the tests find the difference.
- New lines need a new training. New pictures, songs and rules do not.

## License

[MIT](LICENSE): code, story, pictures, music and model.
