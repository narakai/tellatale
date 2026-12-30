// Plays the first game in the page's emulator (docs/nes.js). Prints what web.py needs to
// replay the conversations with the reference.   node tests/web.mjs symbols.json seed
import { readFileSync } from 'node:fs'
import { Nes } from '../docs/nes.js'

const at = JSON.parse(readFileSync(process.argv[2]))
const nes = new Nes(new Uint8Array(readFileSync(new URL('../build/oldman.nes', import.meta.url))))
const hex = (a, n) => Buffer.from(nes.ram.subarray(a, a + n)).toString('hex')
const byte = name => nes.ram[at[name]]
const BUTTON = { a: 1, b: 2, select: 4, start: 8, up: 16, down: 32, left: 64, right: 128 }
const KEYS = ['abcdefghijkl', 'mnopqrstuvwx', "yz'?,.!_<"]

let speaking = false, menus = 0, replies = 0, fed = 0, letters = 0, cycles = 0, voice = 0, frames = 0
nes.watch.set(at.menu, () => menus++)
nes.watch.set(at.remember, () => replies++)
nes.watch.set(at.think, () => {
  console.log('ASK', nes.ram[at.fresh], hex(at.story, 4), hex(at.stage, 1), hex(at.known + 5, 1), hex(at.asked, byte('asked_len')) + '00', hex(0x200, 224))
  speaking = false
})
nes.watch.set(at.pick, () => {
  if (!speaking) console.log('LUCK', hex(0xe7, 4))
  speaking = true
})
nes.watch.set(at.picked, () => console.log('PICK', hex(0xe6, 1)))
nes.watch.set(at.feed, () => { fed = nes.cycles })
nes.watch.set(at.fed, () => { letters++; cycles += nes.cycles - fed })

function frame(buttons = 0) {
  nes.buttons = buttons
  nes.frame()
  if (nes.samples.some(s => Math.abs(s) > 0.02)) voice++
  if (++frames > 40000) throw new Error('stuck')
}
const pause = n => { while (n--) frame() }
const press = b => { for (let i = 0; i < 3; i++) frame(BUTTON[b]); pause(3) }
function page(name, button = 'a') {
  while (!byte('waiting')) frame()
  pause(2 + luck)
  console.log('SCREEN ' + name)
  for (const r of [19, 21, 23, 25]) console.log('TEXT ' + String.fromCharCode(...nes.names.subarray(r * 32 + 4, r * 32 + 28)))
  press(button)
}
let seen = 0, said = 1
function menu() {
  while (menus === seen) frame()
  seen = menus
  pause(15)
}
function read() {
  const before = said++
  while (true) {
    while (!byte('waiting')) frame()
    const last = replies > before
    page('reply' + before)
    if (last) return
  }
}
function type(text) {
  while (byte('row') !== 3) press('down')
  press('a')
  pause(8)
  for (const c of text.replaceAll(' ', '_')) {
    const y = KEYS.findIndex(r => r.includes(c)), x = KEYS[y].indexOf(c)
    while (byte('key_y') !== y) press('down')
    while (byte('key_x') !== x) press(byte('key_x') < x ? 'right' : 'left')
    press('a')
  }
  if (text.endsWith(' ')) pause(60) // he hears spaces that will be cut off
  press('start')
}

const luck = 7 * Number(process.argv[3]) // a different story for every number
page('hello', 'select')
page('count')
page('intro2')
page('intro3')
menu(); press('a'); read()
menu(); press('down'); press('down'); pause(240); press('a'); read()
menu(); press('right'); press('up'); press('up'); pause(20); press('a'); read()
menu(); type('who am i'); read()
menu(); type('you have the key'); read()
menu(); type('the door is open'); read()
menu(); type('goodbye   '); read()
page('outro')
console.log('SPEED', Math.round(cycles / letters), letters)
console.log('VOICE', voice)
