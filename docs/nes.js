// A small NES, enough for the old man: the whole 6502, the background, one voice, mapper 30.
// Not here, because he does not use them: sprites, scrolling, the other four sound channels.
const CPU_HZ = 1789773, LINE = 341 / 3, FRAME = 262 * LINE, VBLANK = 241 * LINE

// Colours of the picture chip, as 0xRRGGBB
const PALETTE = `
626262 001fb2 2404c8 5200b2 730076 800024 730b00 522800 244400 005700 005c00 005324 003c76 000000 000000 000000
ababab 0d57ff 4b30ff 8a13ff bc08d6 d21269 c72e00 9d5400 607b00 209800 00a300 009942 007db4 000000 000000 000000
ffffff 53aeff 9085ff d365ff ff57ff ff5dcf ff7757 fa9e00 bdc700 7ae700 43f611 26ef7e 2cd5f6 4e4e4e 000000 000000
ffffff b6e1ff ced1ff e9c3ff ffbcff ffbdf4 ffc6c3 ffd59a e9e681 cef481 b6fb9a a9fac3 a9f0f4 b8b8b8 000000 000000`.trim().split(/\s+/).map(c => parseInt(c, 16))

export class Nes {
  constructor(rom, sampleRate = 48000) {
    const head = 16
    this.prg = rom.subarray(head, head + rom[4] * 0x4000)
    if ((rom[6] >> 4 | rom[7] & 0xf0) !== 30) throw new Error('not a mapper 30 cartridge')
    this.ram = new Uint8Array(0x800)
    this.chr = new Uint8Array(0x8000)
    this.names = new Uint8Array(0x800)
    this.palette = new Uint8Array(32)
    this.pixels = new Uint32Array(256 * 240)
    this.buttons = 0 // A B Select Start Up Down Left Right, A is bit 0
    this.samples = []
    this.perSample = CPU_HZ / sampleRate
    this.watch = new Map() // address -> function, for the tests
    this.reset()
  }

  reset() {
    this.a = this.x = this.y = 0
    this.s = 0xfd
    this.n = this.v = this.d = this.c = 0
    this.i = this.z = 1
    this.cycles = 0
    this.line = 0 // cycles since this frame began
    this.bank = 0
    this.chrBank = 0
    this.ctrl = this.mask = this.status = 0
    this.addr = this.latch = this.buffer = 0
    this.pad = 0
    this.sound = { duty: 0, volume: 0, period: 0, length: 0, on: 0, halt: 0, clock: 0, phase: 0, next: 0, level: 0 }
    this.pc = this.read(0xfffc) | this.read(0xfffd) << 8
  }

  // ---------------------------------------------------------------- memory
  read(a) {
    if (a >= 0xc000) return this.prg[31 * 0x4000 + (a & 0x3fff)]
    if (a >= 0x8000) return this.prg[this.bank * 0x4000 + (a & 0x3fff)]
    if (a < 0x2000) return this.ram[a & 0x7ff]
    if (a < 0x4000) {
      if ((a & 7) === 2) {
        const v = this.status
        this.status = 0
        this.latch = 0
        return v
      }
      return 0
    }
    if (a === 0x4016) {
      const bit = this.pad & 1
      this.pad = this.pad >> 1 | 0x80
      return 0x40 | bit
    }
    return 0
  }

  write(a, v) {
    if (a < 0x2000) this.ram[a & 0x7ff] = v
    else if (a < 0x4000) this.picture(a & 7, v)
    else if (a >= 0x8000) {
      v &= this.read(a) // bus conflict: the cartridge answers at the same time
      this.bank = v & 31
      this.chrBank = v >> 5 & 3
    } else if (a === 0x4016) {
      if (v & 1) this.strobe = 1
      else if (this.strobe) {
        this.strobe = 0
        this.pad = this.buttons
      }
    } else this.voice(a, v)
  }

  picture(r, v) {
    if (r === 0) this.ctrl = v
    else if (r === 1) this.mask = v
    else if (r === 5) this.latch ^= 1
    else if (r === 6) {
      this.addr = this.latch ? this.addr & 0xff00 | v : this.addr & 0xff | (v & 0x3f) << 8
      this.latch ^= 1
    } else if (r === 7) {
      const a = this.addr & 0x3fff
      if (a < 0x2000) this.chr[this.chrBank * 0x2000 + a] = v
      else if (a < 0x3f00) this.names[a & 0x7ff] = v
      else this.palette[a & 31] = v & 63
      this.addr += this.ctrl & 4 ? 32 : 1
    }
  }

  // ---------------------------------------------------------------- sound: the first pulse channel
  voice(a, v) {
    const s = this.sound
    if (a === 0x4000) {
      s.duty = [0.125, 0.25, 0.5, 0.75][v >> 6]
      s.halt = v & 32
      s.volume = v & 15
    } else if (a === 0x4002) s.period = s.period & 0x700 | v
    else if (a === 0x4003) {
      s.period = s.period & 0xff | (v & 7) << 8
      s.phase = 0
      if (s.on) s.length = LENGTHS[v >> 3]
    } else if (a === 0x4015) {
      s.on = v & 1
      if (!s.on) s.length = 0
    } else if (a === 0x4017) s.clock = 0
  }

  hear(cycles) {
    const s = this.sound, half = 14914.5
    s.clock += cycles
    if (s.clock >= half) {
      s.clock -= half
      if (s.length && !s.halt) s.length--
    }
    s.next -= cycles
    while (s.next <= 0) {
      s.next += this.perSample
      s.phase += this.perSample / (16 * (s.period + 1))
      s.phase -= Math.floor(s.phase)
      const v = s.length && s.period > 7 ? (s.phase < s.duty ? 1 - s.duty : -s.duty) * s.volume / 15 : 0
      s.level += (v - s.level) * 0.45 // the console's own filter takes the edge off
      this.samples.push(s.level)
    }
  }

  // ---------------------------------------------------------------- picture: the whole frame at once
  draw() {
    const { names, palette, pixels, chr } = this
    const table = this.chrBank * 0x2000 + (this.ctrl & 16 ? 0x1000 : 0)
    const colours = Array.from({ length: 16 }, (_, i) => {
      const c = PALETTE[this.mask & 8 ? palette[i & 3 ? i : 0] : 0x0f]
      return 0xff000000 | (c & 255) << 16 | c & 0xff00 | c >> 16
    })
    for (let row = 0; row < 30; row++) {
      for (let col = 0; col < 32; col++) {
        const tile = table + names[row * 32 + col] * 16
        const set = (names[0x3c0 + (row >> 2) * 8 + (col >> 2)] >> ((row & 2) * 2 + (col & 2)) & 3) * 4
        for (let y = 0; y < 8; y++) {
          const lo = chr[tile + y], hi = chr[tile + y + 8]
          let at = (row * 8 + y) * 256 + col * 8
          for (let bit = 7; bit >= 0; bit--) pixels[at++] = colours[set | lo >> bit & 1 | (hi >> bit & 1) << 1]
        }
      }
    }
  }

  // Run until the picture is finished.
  frame() {
    this.samples.length = 0
    while (this.line < VBLANK) this.tick(this.step())
    this.draw()
    this.status |= 0x80
    if (this.ctrl & 0x80) this.tick(this.interrupt())
    while (this.line < FRAME) this.tick(this.step())
    this.line -= FRAME
    this.status = 0
  }

  tick(n) {
    this.cycles += n
    this.line += n
    this.hear(n)
  }

  // ---------------------------------------------------------------- 6502
  push(v) {
    this.ram[0x100 | this.s] = v
    this.s = this.s - 1 & 255
  }

  pull() {
    this.s = this.s + 1 & 255
    return this.ram[0x100 | this.s]
  }

  flags(b) {
    return this.n << 7 | this.v << 6 | 32 | b << 4 | this.d << 3 | this.i << 2 | this.z << 1 | this.c
  }

  setFlags(p) {
    this.n = p >> 7
    this.v = p >> 6 & 1
    this.d = p >> 3 & 1
    this.i = p >> 2 & 1
    this.z = p >> 1 & 1
    this.c = p & 1
  }

  interrupt() {
    this.push(this.pc >> 8)
    this.push(this.pc & 255)
    this.push(this.flags(0))
    this.i = 1
    this.pc = this.read(0xfffa) | this.read(0xfffb) << 8
    return 7
  }

  nz(v) {
    this.n = v >> 7
    this.z = v === 0 ? 1 : 0
    return v
  }

  add(v) {
    const r = this.a + v + this.c
    this.v = (this.a ^ r) & (v ^ r) & 128 ? 1 : 0
    this.c = r >> 8
    this.a = this.nz(r & 255)
  }

  compare(r, v) {
    this.c = r >= v ? 1 : 0
    this.nz(r - v & 255)
  }

  word(a) {
    return this.read(a) | this.read(a + 1) << 8
  }

  // One instruction. Returns its cycles.
  step() {
    const at = this.watch.size && this.watch.get(this.pc)
    if (at) at(this)
    const op = this.read(this.pc++), how = OPS[op]
    if (!how) throw new Error(`opcode $${op.toString(16)} at $${(this.pc - 1).toString(16)}`)
    const [name, mode, cycles, crossing] = how
    let a = 0, extra = 0
    switch (mode) {
      case 'imm': a = this.pc++; break
      case 'zp': a = this.read(this.pc++); break
      case 'zpx': a = this.read(this.pc++) + this.x & 255; break
      case 'zpy': a = this.read(this.pc++) + this.y & 255; break
      case 'abs': a = this.word(this.pc); this.pc += 2; break
      case 'abx': case 'aby': {
        const base = this.word(this.pc)
        this.pc += 2
        a = base + (mode === 'abx' ? this.x : this.y) & 0xffff
        if (crossing && (a ^ base) >> 8) extra = 1
        break
      }
      case 'inx': {
        const z = this.read(this.pc++) + this.x & 255
        a = this.ram[z] | this.ram[z + 1 & 255] << 8
        break
      }
      case 'iny': {
        const z = this.read(this.pc++), base = this.ram[z] | this.ram[z + 1 & 255] << 8
        a = base + this.y & 0xffff
        if (crossing && (a ^ base) >> 8) extra = 1
        break
      }
      case 'ind': {
        const p = this.word(this.pc)
        a = this.read(p) | this.read(p & 0xff00 | p + 1 & 255) << 8 // the chip's famous bug
        break
      }
      case 'rel': {
        const d = this.read(this.pc++)
        a = this.pc + (d < 128 ? d : d - 256) & 0xffff
        break
      }
    }
    const branch = taken => {
      if (!taken) return
      extra = (a ^ this.pc) >> 8 ? 2 : 1
      this.pc = a
    }
    switch (name) {
      case 'adc': this.add(this.read(a)); break
      case 'sbc': this.add(this.read(a) ^ 255); break
      case 'lda': this.a = this.nz(this.read(a)); break
      case 'ldx': this.x = this.nz(this.read(a)); break
      case 'ldy': this.y = this.nz(this.read(a)); break
      case 'sta': this.write(a, this.a); break
      case 'stx': this.write(a, this.x); break
      case 'sty': this.write(a, this.y); break
      case 'and': this.a = this.nz(this.a & this.read(a)); break
      case 'ora': this.a = this.nz(this.a | this.read(a)); break
      case 'eor': this.a = this.nz(this.a ^ this.read(a)); break
      case 'cmp': this.compare(this.a, this.read(a)); break
      case 'cpx': this.compare(this.x, this.read(a)); break
      case 'cpy': this.compare(this.y, this.read(a)); break
      case 'bit': {
        const v = this.read(a)
        this.n = v >> 7
        this.v = v >> 6 & 1
        this.z = this.a & v ? 0 : 1
        break
      }
      case 'inc': this.write(a, this.nz(this.read(a) + 1 & 255)); break
      case 'dec': this.write(a, this.nz(this.read(a) - 1 & 255)); break
      case 'asl': case 'lsr': case 'rol': case 'ror': {
        const v = mode === 'acc' ? this.a : this.read(a), left = name === 'asl' || name === 'rol'
        const into = name[0] === 'r' ? this.c : 0
        this.c = left ? v >> 7 : v & 1
        const r = this.nz(left ? v << 1 & 255 | into : v >> 1 | into << 7)
        if (mode === 'acc') this.a = r
        else this.write(a, r)
        break
      }
      case 'inx': this.x = this.nz(this.x + 1 & 255); break
      case 'iny': this.y = this.nz(this.y + 1 & 255); break
      case 'dex': this.x = this.nz(this.x - 1 & 255); break
      case 'dey': this.y = this.nz(this.y - 1 & 255); break
      case 'tax': this.x = this.nz(this.a); break
      case 'tay': this.y = this.nz(this.a); break
      case 'txa': this.a = this.nz(this.x); break
      case 'tya': this.a = this.nz(this.y); break
      case 'tsx': this.x = this.nz(this.s); break
      case 'txs': this.s = this.x; break
      case 'pha': this.push(this.a); break
      case 'pla': this.a = this.nz(this.pull()); break
      case 'php': this.push(this.flags(1)); break
      case 'plp': this.setFlags(this.pull()); break
      case 'clc': this.c = 0; break
      case 'sec': this.c = 1; break
      case 'cli': this.i = 0; break
      case 'sei': this.i = 1; break
      case 'clv': this.v = 0; break
      case 'cld': this.d = 0; break
      case 'sed': this.d = 1; break
      case 'bpl': branch(!this.n); break
      case 'bmi': branch(this.n); break
      case 'bvc': branch(!this.v); break
      case 'bvs': branch(this.v); break
      case 'bcc': branch(!this.c); break
      case 'bcs': branch(this.c); break
      case 'bne': branch(!this.z); break
      case 'beq': branch(this.z); break
      case 'jmp': this.pc = a; break
      case 'jsr': {
        const back = this.pc - 1
        this.push(back >> 8)
        this.push(back & 255)
        this.pc = a
        break
      }
      case 'rts': this.pc = (this.pull() | this.pull() << 8) + 1; break
      case 'rti': this.setFlags(this.pull()); this.pc = this.pull() | this.pull() << 8; break
      case 'brk': throw new Error(`brk at $${(this.pc - 1).toString(16)}`)
    }
    return cycles + extra
  }
}

const LENGTHS = [10, 254, 20, 2, 40, 4, 80, 6, 160, 8, 60, 10, 14, 12, 26, 14, 12, 16, 24, 18, 48, 20, 96, 22, 192, 24, 72, 26, 16, 28, 32, 30]

// Every official instruction: opcode:mode:cycles, '+' if crossing a page costs one more.
const OPS = []
for (const line of `
adc 69:imm:2 65:zp:3 75:zpx:4 6d:abs:4 7d:abx:4+ 79:aby:4+ 61:inx:6 71:iny:5+
sbc e9:imm:2 e5:zp:3 f5:zpx:4 ed:abs:4 fd:abx:4+ f9:aby:4+ e1:inx:6 f1:iny:5+
and 29:imm:2 25:zp:3 35:zpx:4 2d:abs:4 3d:abx:4+ 39:aby:4+ 21:inx:6 31:iny:5+
ora 09:imm:2 05:zp:3 15:zpx:4 0d:abs:4 1d:abx:4+ 19:aby:4+ 01:inx:6 11:iny:5+
eor 49:imm:2 45:zp:3 55:zpx:4 4d:abs:4 5d:abx:4+ 59:aby:4+ 41:inx:6 51:iny:5+
cmp c9:imm:2 c5:zp:3 d5:zpx:4 cd:abs:4 dd:abx:4+ d9:aby:4+ c1:inx:6 d1:iny:5+
lda a9:imm:2 a5:zp:3 b5:zpx:4 ad:abs:4 bd:abx:4+ b9:aby:4+ a1:inx:6 b1:iny:5+
sta 85:zp:3 95:zpx:4 8d:abs:4 9d:abx:5 99:aby:5 81:inx:6 91:iny:6
ldx a2:imm:2 a6:zp:3 b6:zpy:4 ae:abs:4 be:aby:4+
ldy a0:imm:2 a4:zp:3 b4:zpx:4 ac:abs:4 bc:abx:4+
stx 86:zp:3 96:zpy:4 8e:abs:4
sty 84:zp:3 94:zpx:4 8c:abs:4
cpx e0:imm:2 e4:zp:3 ec:abs:4
cpy c0:imm:2 c4:zp:3 cc:abs:4
bit 24:zp:3 2c:abs:4
inc e6:zp:5 f6:zpx:6 ee:abs:6 fe:abx:7
dec c6:zp:5 d6:zpx:6 ce:abs:6 de:abx:7
asl 0a:acc:2 06:zp:5 16:zpx:6 0e:abs:6 1e:abx:7
lsr 4a:acc:2 46:zp:5 56:zpx:6 4e:abs:6 5e:abx:7
rol 2a:acc:2 26:zp:5 36:zpx:6 2e:abs:6 3e:abx:7
ror 6a:acc:2 66:zp:5 76:zpx:6 6e:abs:6 7e:abx:7
bpl 10:rel:2
bmi 30:rel:2
bvc 50:rel:2
bvs 70:rel:2
bcc 90:rel:2
bcs b0:rel:2
bne d0:rel:2
beq f0:rel:2
jmp 4c:abs:3 6c:ind:5
jsr 20:abs:6
rts 60::6
rti 40::6
brk 00::7
pha 48::3
pla 68::4
php 08::3
plp 28::4
inx e8::2
iny c8::2
dex ca::2
dey 88::2
tax aa::2
tay a8::2
txa 8a::2
tya 98::2
tsx ba::2
txs 9a::2
clc 18::2
sec 38::2
cli 58::2
sei 78::2
clv b8::2
cld d8::2
sed f8::2
nop ea::2`.trim().split('\n')) {
  const [name, ...forms] = line.split(' ')
  for (const form of forms) {
    const [op, mode, cycles] = form.split(':')
    OPS[parseInt(op, 16)] = [name, mode, parseInt(cycles), cycles.endsWith('+')]
  }
}
