// Plays whole tales in the page's emulator (docs/nes.js) and prints what test_web.py needs to
// play them again on the computer.   node rpg/rom/web.mjs values.json seed
import { readFileSync, writeFileSync } from 'node:fs'
import { Nes } from '../../docs/nes.js'

const at = JSON.parse(readFileSync(process.argv[2]))
let seed = Number(process.argv[3]) * 7919 + 1
const random = (low, high) => low + (seed = (seed * 48271) % 2147483647) % (high - low + 1)
const nes = new Nes(new Uint8Array(readFileSync(new URL('../../docs/tale.nes', import.meta.url))))
const byte = name => nes.ram[at[name]]
const BUTTON = { a: 1, b: 2, select: 4, start: 8, up: 16, down: 32 }

let menus = 0, pages = 0, frames = 0, loudest = 0, fed = 0, letters = 0, cycles = 0
nes.watch.set(at.choose, () => menus++)
nes.watch.set(at.wait_page, () => pages++)
nes.watch.set(at.chosen, () => console.log('CHOSEN', nes.x, Buffer.from(nes.ram.subarray(0xe7, 0xeb)).toString('hex')))
nes.watch.set(at.rolled, () => console.log('DIE', byte('die'), byte('need')))
nes.watch.set(at.feed, () => { fed = nes.cycles })
nes.watch.set(at.fed, () => { letters++; cycles += nes.cycles - fed })

function frame(buttons = 0) {
  nes.buttons = buttons
  nes.frame()
  for (const s of nes.samples) loudest = Math.max(loudest, Math.abs(s))
  if (++frames > 60000) throw new Error('stuck')
}
const pause = n => { while (n--) frame() }
const press = b => { for (let i = 0; i < 3; i++) frame(BUTTON[b]); pause(3) }
const letter = {}
for (let c = 126; c >= 32; c--) letter[nes.read(at.glyphs + c - 32)] = String.fromCharCode(c)
letter[0] = ' '
const text = y => Array.from(nes.names.subarray(y * 32 + 3, y * 32 + 29), t => letter[t] ?? '\\').join('')
const screen = (kind, rows) => { console.log(kind); for (const y of rows) console.log('ROW ' + text(y)) }
const BOX = [19, 21, 23, 25], shown = new Set()
function dots(key, from, to) {
  if (shown.has(key)) return
  shown.add(key)
  writeFileSync(`${at.OUT}/${key}.dots`, Array.from(nes.pixels.subarray(from * 256, to * 256), p => (p & 0xffffff).toString(16).padStart(6, '0')).join(' '))
}
function picture() {
  const key = ['stage', 'alone', 'across', 'label_at'].map(byte)
  console.log('PICTURE', ...key)
  dots(key.join('_'), 24, 136)
}
const owns = (name, n) => Array.from(nes.ram.subarray(at[name], at[name] + n), v => v ? 1 : 0).join('')

let seen = 0, read = 0, games = 0
while (true) {
  while (!byte('titling') && !(byte('waiting') && pages !== read) && menus === seen) frame()
  if (byte('titling')) {
    pause(random(5, 60))
    dots('title', 0, 192)
    press(random(0, 1) ? 'start' : 'a')
    while (byte('titling')) frame()
  } else if (pages !== read) {
    read = pages
    pause(2)
    picture()
    console.log('HEARS', byte('place'), byte('song'))
    screen('PAGE', BOX)
    press('a')
  } else {
    seen = menus
    pause(12)
    const first = text(6).includes('Who are you')
    if (first) games++
    else picture()
    screen('MENU', [2, ...BOX])
    if (!first) console.log('OWNS', owns('facts', at.ITEMS), owns('friends', at.PEOPLE), byte('song'))
    if (!first && random(1, 3) === 1) {
      press('b'); pause(6); screen('BAG', BOX); press('start'); pause(6)
      if (byte('waiting')) { screen('BAG', BOX); press('a'); pause(8) }
      screen('AGAIN', BOX)
    }
    if (games > 1) break
    if (first) pause(random(1, 90))
    for (let n = random(0, 4); n; n--) { press(random(1, 3) === 1 ? 'up' : 'down'); pause(3) }
    if (first) dots(`${at.TOP}_${byte('row')}_255_254`, 24, 136)
    press(random(1, 4) === 1 ? 'start' : 'a')
  }
}
console.log('MACHINE', frames, Math.round(cycles / letters), letters, loudest.toFixed(2))
