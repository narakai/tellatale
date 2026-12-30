# Tell a Tale

English | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

A tiny language model on the NES, playing an old man who has guarded a dungeon for three
hundred years. His memory is terrible. He is sure he knows everything.

**[Play it in your browser](https://narakai.github.io/tellatale/)**, on a computer or a phone. Or download the
[ROM](https://github.com/narakai/tellatale/releases/latest) for an emulator that knows mapper 30.

<p>
  <img src="docs/menu.png" width="32%" alt="The menu of questions">
  <img src="docs/first.png" width="32%" alt="He answers">
  <img src="docs/open.png" width="32%" alt="The door is open">
</p>

## The second tale

The old man has a second cartridge, in [`rpg/`](rpg/). This time he tells a story, and you are in it: a fighter, an elf,
a dwarf or a thief on the way to a red dragon. You choose what to do, a die decides how it goes, and he tells what
came of it, letter by letter, with a network of his own. The cards are dealt anew for every game.

**[Download the ROM](https://github.com/narakai/tellatale/releases/tag/tale-v1.0)** for an emulator that knows mapper 30, or build it yourself.

<p>
  <img src="docs/rpg-title.png" width="32%" alt="The title">
  <img src="docs/rpg-forest.png" width="32%" alt="A spider in the forest">
  <img src="docs/rpg-chapel.png" width="32%" alt="A skeleton in the chapel">
</p>

Up and down choose, A or Start confirms and turns the page, B opens the bag, Select turns the music off and on. Hold A to make him talk faster.

The program keeps the rules, the hearts and the bag, and shows the network what he has to know on cards; the network
finds the words. It has 208,320 ternary weights again, 88 cards, and a dictionary of 773 words that it cannot leave.
In 400 simulated games 99.5% of his sentences were right, and 85% of the games had no slip at all. Every place has a
tune of its own. It is the same board, 512 KB and mapper 30; 32 KB of it are still free. Like the first one, it has only
run in emulators.

    make -C rpg tale        # build/rpg/tale.nes
    make -C rpg run-tale    # open it in Mesen
    make -C rpg test-tale   # whole games, every word and every picture against the reference
    make -C rpg test-rules  # many quick games, the rules alone
    make -C rpg test-sound  # every song and sound, note by note
    python3 rpg/play.py     # the same tale in a terminal, without a NES

The source gives the story away. Play first.

## Build

Needs `cc65`, Python 3 (standard library only), and Mesen 2 in `tools/mesen/`.

    make          # build/oldman.nes
    make run      # open in Mesen (source-level debugging via build/oldman.dbg)
    make test     # headless Mesen: plays a whole game, checks every reply and the timing
    make test-net # only the network: equal to the reference, and how fast
    make test-web # the page: whole games in its own emulator, every reply checked (needs Node.js)

## Play

Pick a question and press A. Left and right deal other questions; the last line opens a
keyboard for your own (A types, B deletes, Start asks, Select goes back). Hold A to make
him talk faster. Press Select on the very first page and he counts his stones: a checksum
of the whole cartridge.

He listens while you choose: the question under the cursor is already going through the
network. Take your time and he answers at once; hurry him and he shuts his eyes for a
second or two.

## How it works

A language model small enough to be *compiled into the game*. No table holds its
208,320 weights and no loop reads them: every nonzero one is an instruction, and running
the program is the inference. Only the letters, the story and the spelling habits are looked up.

![From a story to a cartridge](docs/overview.en.svg)

| | |
|---|---:|
| ternary weights | 208,320 |
| nonzero | 123,037 |
| 6502 additions they compile to | **69,735** |
| state | 224 values of 0-6 |
| alphabet | 34 symbols |
| code and tables of the network | 29 banks of 16 KB |
| RAM | the console's own 2 KB, no more |
| one letter through the network | **143,074 cycles** |
| choosing the next letter | 12,522 cycles |
| both together | **0.087 s** at 1.79 MHz |
| ROM against the reference | 1,591 letters: every state, gist and choice equal |

Cycles were measured in Mesen 2, with interrupts off. It has not run
on a real console yet.

### A recurrent network, because there are 2 KB of RAM

A transformer looks back at everything said so far, so it has to keep it. This network
keeps 224 small numbers, whatever the length of the talk. For every letter, each of the
224 units works out two sums:

```
g = gate_w · h + gate_e[letter] + gate_c      how much of the old value to keep: 0, 1/3, 2/3, all
c = cand_w · h + cand_e[letter] + cand_c      the new value, 0-6
h = blend[keep][old][new]                     one lookup in a 256-byte table
```

![What happens for every letter](docs/letter.en.svg)

The weights in `gate_w` and `cand_w` are -1, 0 or 1. A product is then an addition, a
subtraction or nothing, and a 6502, which cannot multiply, does not have to. Turning a sum
into a value of 0-6 takes a few comparisons or a lookup.

`gate_c` and `cand_c` hold what he must not forget, and cost two additions per unit:

- **The story.** Each game deals four cards (what the king went out for, who was given the
  key, where it really is, what is behind the door: 81 stories) and has three stages. Each
  card is a vector. Their sum is there at every letter.
- **The gist.** When a question ends, the state goes through one more ternary matrix, once.
  The result is added at every letter of the reply and keeps him on the subject.
- **The subject.** One more vector, looked up once before he listens: what the last question was
  about. "Why?" means nothing without it.

The state also carries over between questions, but 224 small numbers forget: version 1.0 had
nothing else to go by, and by the end of his own answer he often no longer knew what it was
about.

### The weights are the program

![The weights are the program](docs/program.en.svg)

```asm
    adc $4F         ; a weight of +1: 2 bytes, 3 cycles
    adc $A2         ; another one
                    ; a weight of 0: nothing at all
```

The pointer is part of the instruction. `adc $4F` is two bytes, `$65` for "add" and `$4F` for where: the address says which
of the 224 values this weight is connected to, and that the instruction is there at all says that the weight is not 0. The
usual way keeps those connections in a table and walks through it:

```asm
loop:
    ldx table,y     ; which value? 4 cycles
    adc $00,x       ; fetch it and add: 4 cycles
    iny             ; 2 cycles
    bne loop        ; 3 cycles
```

That is 13 cycles for each weight; written out, it is 3 (4 for a shared value outside zero page). The price is hundreds of kilobytes of
`adc`, and ROM is what a cartridge has plenty of. Real pointers, worked out as he speaks, remain only for looking
things up, such as the row of spelling habits for the last two letters.

A value is at most 6, so 42 of them stay below 256: within such a chunk nothing can
carry, and `adc` follows `adc` with no `clc` and no high byte. What has to be subtracted is
added up first, flipped once with `eor #$FF`, and the rest is added on top.

`scripts/compile_net.py` writes this code, `src/net.inc` holds the macros around it.

### Work out once what many units want

![Work out once what many units want](docs/share.en.svg)

Many units add the same two values together. The compiler looks for the pair that is
wanted most, gives the sum (or difference) a byte of its own, and starts again; shared
values are built from each other, so one instruction can do the work of four weights. It
stops at 788, when the RAM is full. The most used ones live in zero page.

The same model at every step, over the same 429 letters:

| | cycles a letter | |
|---|---:|---:|
| every weight an instruction | 195,871 | |
| 656 shared values, subtractions first | 143,087 | -27% |
| 788 shared values, each built from the one still in A | 140,560 | -1.8% |
| carry handed from one unit to the next | 140,129 | -0.3% |

### Spelling by habit

Which letters tend to follow the last two needs no thinking, so it is a table: 34 x 34 rows of 34
small numbers, 39 KB of ROM. Before he chooses a letter, one row is added to the scores. It costs
about 1,000 cycles, and leaves the network free for what he means instead of how it is spelled.

### Rolling the dice without a softmax

Always taking the likeliest letter makes him repeat himself. Sampling properly would need
exponentials and a division. Adding Gumbel noise to every score and taking the largest
does the same job, up to the rounding of the noise: the ROM needs a table of 256 bytes and
a random number generator of 38 cycles. The noise is scaled for a temperature of 0.35.

### He listens while you choose

The question under the cursor already goes through the network, letter by letter. The next
state is built beside the old one, so a letter can be dropped halfway at no cost when the
cursor moves on. In the test game he starts to speak 1.9 seconds after a question asked
at once, and 0.3 after one he had time to hear.

### Two kilobytes

| Range | Use |
|---|---|
| `$00-$DF`, `$EB-$EE` | the state and the most used shared values |
| `$E0-$EA` | network |
| `$F0-$FF` | UI |
| `$100-$11F` | text queue |
| `$120-$1CF` | shared values |
| `$1D0-$1FF` | stack (18 bytes used) |
| `$200-$2DF` | next state; while he chooses, a row of habits |
| `$300-$3DF`, `$400-$4DF` | story and gist |
| `$500-$56F` | the state after his last reply, two values a byte |
| `$600-$68F` | conversation |
| the rest | shared values |

PRG: banks 0-28 are the network, the others up to 30 are free (noise), bank 31
(`$C000`) holds the rest.

### Training

On a Mac, in PyTorch. `train/corpus.py` holds the skeleton of the story and every line, and
deals endless conversations from it. Training starts smooth and hardens in two moves: first
the state is rounded, then the weights are pinned to -1, 0 or 1 a few at a time while the
others keep learning around them. It ends on exactly the integers the 6502 sees.

All versions sat the same four papers, about 6,200 questions of each kind across all topics and stages,
with stories drawn at random, graded by a script. An answer is right if it is one of the lines he should
know for this story, or a new line very close to one.

| | version 1.0 | version 1.1 | version 1.2 | **version 1.3** |
|---|---:|---:|---:|---:|
| menu question, right answer | 75.0% | 86.7% | 93.7% | **96.1%** |
| the same with a typo | 57.5% | 70.8% | 75.4% | **86.8%** |
| the question after that | 74.1% | 81.9% | 86.8% | **92.5%** |
| "why?" or "tell me more" | 28.5% | 83.7% | 91.6% | **93.0%** |
| names the wrong friend, menu | 25.1% | 14.0% | 1.3% | **1.1%** |
| names the wrong friend, follow-up | 38.2% | 22.4% | 2.6% | **1.9%** |
| tells the wrong story | 3.8% | 3.1% | 0.1% | **0.1%** |
| menu answers without a made-up word | 87.5% | 95.5% | 97.1% | **98.2%** |
| follow-ups without a made-up word | 71.2% | 94.8% | 96.4% | **97.4%** |

Some letters matter more than others. When he names the friend who has the key, only the
first letter of "gus" or "bert" depends on the story; such letters are fewer than one in a hundred,
and learned last. Since version 1.2 a mistake there counts five times, and the vectors of the story learn four
times as fast.

A slip of the finger hurts most at the end of a question. Version 1.2 still got 91% right when the slip came
twelve letters or more before the end, and 52% when it was among the last three: the wrong letter had upset his
state, and there was nothing left to hear that could settle it. Since version 1.3 a question ends in three newlines instead
of one. The two extra beats cost no weights, and a question under the cursor has them heard before it
is asked. He also practises on more slips (35% of the questions, before it was 15%), many of them late, and on 2.5 times
as many conversations.

What did not help:

- **A teacher.** A network four times the size, its weights not rounded, got
  to 0.073 bits a letter. Learning from its probabilities instead of the letters: 0.278 after five minutes, against 0.241 without
  (the teacher also slows training: 2,653 steps against 3,800).
- **Polishing afterwards with straight-through gradients** (round the weights, but learn as if
  they were not rounded), or pulling all weights towards whole numbers. Both made it worse.
- **Mending.** Free a fifth of the weights at random, train, pin them again, keep the result
  only if it is better. 27 rounds took it from 0.1596 to 0.1565 bits a letter, but over 6,264 menu
  questions the answers got no better: 75.7% right against 75.8% before. Version 1.0 has the mended
  one; the later ones did without.
- **Gates that tune themselves** (a slope of its own for each unit), and **practice in recovering**
  (training with 3% of his letters misheard). After eight minutes the first was at 0.195 bits a
  letter against 0.153 without it, and both together at 0.225.
- **A quiz.** While training, a second goal: tell from the state at the end of a question what was asked. After
  eight minutes it was at 0.258 bits a letter against 0.180 without, and he got fewer slips right, not more.

### How we know it is right

`scripts/oldman.py` is the network in plain Python integers, and the specification. `make
test-net` runs conversations through both and compares all 224 values after every letter.
`make test` plays a whole game in Mesen with a scripted player: every reply on the screen has
to be the reference's, word for word, with the same dice. It also breaks the ROM on purpose
and expects him to notice.

### What he cannot do

- He gets 4% of menu questions and 7% of follow-ups wrong or muddled, and now and then
  he makes up a word.
- He still mixes up who has the key at times: 1.1% of the menu answers that mention his friend name
  the wrong one, and 1.9% of the follow-ups.
- He speaks English only, and knows nothing outside his dungeon.
- [elya-nes](https://github.com/Scottcjn/elya-nes) put a language model on the NES before us:
  a transformer that writes little stories. This is a different kind of network with a
  different job.

## Talk to him without a NES, or retrain him

    python3 scripts/oldman.py                          # chat, in plain integers
    python3 scripts/oldman.py "where is the key?"

Retraining needs PyTorch in `.venv` (Python 3.11):

    .venv/bin/python train/train.py --name main --minutes 90 --heed 5 --story 4
    .venv/bin/python train/export.py main              # writes model/oldman.json
    .venv/bin/python train/evaluate.py main            # parity checks and quality

## Layout

| Path | What |
|---|---|
| `src/main.s` | boot, text queue, NMI, his voice |
| `src/talk.s` | menu, keyboard, replies, the story |
| `src/brain.s` | runs the network bank by bank |
| `src/net.inc` | the network's macros and memory: tune here |
| `src/weights.s` | the checksum |
| `src/unrom512.cfg` | memory map |
| `assets/font.txt`, `assets/art.txt` | font and pixel art as editable text |
| `scripts/build_assets.py` | packs assets, lays out the screen |
| `scripts/compile_net.py` | compiles the model to 6502 code, with a checksum |
| `scripts/build_talk.py` | the ready-made questions, from the corpus |
| `scripts/build_diagrams.py` | draws the pictures on this page |
| `scripts/oldman.py` | integer reference of the network |
| `train/corpus.py` | the story and every line he learned from |
| `model/oldman.json` | the trained model |
| `train/model.py`, `train/train.py`, `train/mend.py` | the network and its training |
| `tests/` | headless tests: `net.py` the network, `run.py` a whole game and damaged ROMs, `web.py` the page |
| `rpg/` | the second tale: story, network, training, pictures, music, tests; its 6502 code is in `rpg/rom/` |
| `docs/` | this page's pictures, and the page to play on: `index.html` with `nes.js`, a small NES written for it |

## Before you change the code

- Print with `putc`, or a whole line with `row_buf`. The NMI draws.
- The board has bus conflicts: switch banks only through the `banks` table.
- The NMI does not touch the mapper, so bank switching needs no locking.
- `stir` the dice only between replies, or the tests cannot replay them.

## License

[MIT](LICENSE): code, story, pictures and model.
