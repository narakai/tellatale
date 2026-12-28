-- Plays the ROM in headless Mesen. run.py replaces names between at-signs with addresses.
-- Reports every screen, and enough about every exchange to replay it with the reference.
local RAM, NT, CPU = emu.memType.nesInternalRam, emu.memType.nesNametableRam, emu.cpuType.nes
local frames, held, buttons = 0, 0, {}
local menus, replies, ends = 0, 0, 0
local function now() return emu.getState()["cpu.cycleCount"] end
local function at(a, f) emu.addMemoryCallback(f, emu.callbackType.exec, a, a, CPU) end
local function byte(a) return emu.read(a, RAM) end
local function hex(a, n)
  local s = {}
  for i = 0, n - 1 do s[#s + 1] = string.format("%02x", byte(a + i)) end
  return table.concat(s)
end

local function shot(name)
  local f = assert(io.open("@OUT@/" .. name .. ".png", "wb"))
  f:write(emu.takeScreenshot()); f:close()
end

-- ---------------------------------------------------------------- measuring
local nmiStart, nmiMax, nmiSum, nmiCount, lastLine, bad = 0, 0, 0, 0, 0, 0
at(@nmi@, function() nmiStart = now() end)
at(@irq@, function()
  local n = now() - nmiStart
  nmiMax = math.max(nmiMax, n); nmiSum = nmiSum + n; nmiCount = nmiCount + 1
end)
-- Once the picture is on, VRAM may only be touched in vblank (scanlines 241-260).
emu.addMemoryCallback(function()
  if nmiStart == 0 then return end
  local s = emu.getState()["ppu.scanline"]
  if s < 241 or s > 260 then bad = bad + 1 else lastLine = math.max(lastLine, s) end
end, emu.callbackType.write, 0x2005, 0x2007, CPU)

-- His voice: one blip for each letter drawn, and the chip must really be sounding.
local blips, letters, silent, new = 0, 0, 0, false
emu.addMemoryCallback(function() blips = blips + 1; new = true end, emu.callbackType.write, 0x4003, 0x4003, CPU)
emu.addMemoryCallback(function(_, v)
  local s = emu.getState()
  if s["cpu.y"] == v and v >= 65 and v < 127 and byte(@q_head@) ~= byte(@q_tail@) then letters = letters + 1 end
end, emu.callbackType.write, 0x2007, 0x2007, CPU)

local countStart, lowest, asked, speaking = 0, 255, 0, false
at(@count_weights@, function() countStart = now() end)
at(@count_done@, function() print("COUNT " .. now() - countStart) end)
at(@menu@, function() menus = menus + 1 end)
at(@reply@, function() asked = now() end)
at(@remember@, function() replies = replies + 1 end)
at(@think@, function()
  print(string.format("ASK %d %s %02x %02x %s %s", byte(@fresh@), hex(@story@, 4), byte(@stage@), byte(@known@ + 5),
        hex(@asked@, byte(@asked_len@)) .. "00", hex(0x200, 224)))
  speaking = false
end)
at(@pick@, function()
  if not speaking then print("LUCK " .. hex(0xE7, 4)) end
  speaking = true
end)
at(@picked@, function() print("PICK " .. hex(0xE6, 1)) end)
at(@clear_text@, function() if asked > 0 then print("DELAY " .. now() - asked); asked = 0 end end)
at(@nmi@, function() lowest = math.min(lowest, emu.getState()["cpu.sp"]) end)

-- ---------------------------------------------------------------- the player
local function pause(n) for _ = 1, n do coroutine.yield() end end
local function press(b)
  buttons = { [b] = true }; pause(3); buttons = {}; pause(3)
end
local function screen(name)
  print("SCREEN " .. name)
  for _, row in ipairs({ 19, 21, 23, 25 }) do
    local s = ""
    for x = 4, 27 do s = s .. string.char(emu.read(row * 32 + x, NT)) end
    print("TEXT " .. s)
  end
end
local function page(name, button)
  while byte(@waiting@) == 0 do coroutine.yield() end
  pause(2); screen(name); shot(name); press(button or "a")
end
local seen = 0
local function menu(name)
  while menus == seen do coroutine.yield() end
  seen = menus; pause(15)
  if name then screen(name); shot(name) end
end
-- Read the reply, however many pages it has.
local said = 1
local function read(name)
  if name then pause(12); shot(name .. "-thinking") end
  local before = said
  said = said + 1
  local n = 0
  while true do
    while byte(@waiting@) == 0 do coroutine.yield() end
    n = n + 1
    local last = replies > before
    page((name or ("reply" .. before)) .. (n > 1 and "-" .. n or ""))
    if last then return end
  end
end
local KEYS = { "abcdefghijkl", "mnopqrstuvwx", "yz'?,.!_<" }
local function type_words(text, name)
  while byte(@row@) ~= 3 do press("down") end
  press("a"); pause(8)
  for c in text:gmatch(".") do
    if c == " " then c = "_" end
    for y, row in ipairs(KEYS) do
      local x = row:find(c, 1, true)
      if x then
        while byte(@key_y@) ~= y - 1 do press("down") end
        while byte(@key_x@) ~= x - 1 do press(byte(@key_x@) < x - 1 and "right" or "left") end
      end
    end
    press("a")
  end
  if name then screen(name); shot(name) end
end

local player = coroutine.create(function()
  pause(60); shot("typing")
  page("hello", "select")
  page("count")
  if @COUNT_ONLY@ == 1 then return end
  page("intro2"); page("intro3")
  menu("menu"); press("a"); read("first")               -- at once: he has heard little yet
  menu("menu2"); press("down"); press("down"); pause(240); press("a"); read()   -- "why?", well prepared
  menu(); press("right"); press("down"); press("down"); press("up"); pause(20); press("a"); read()
  menu(); type_words("who am i", "keyboard"); press("start"); read("typed")
  menu(); type_words("you havee"); press("b")
  press("select"); pause(10)                             -- back to the menu, then again
  type_words("you have the key"); press("start"); read("found")
  menu(); type_words("the door is open"); press("start"); read("open")
  menu("menu3"); type_words("goodbye"); press("start"); read("bye")
  page("outro")
end)

emu.addEventCallback(function() emu.setInput(buttons, 0) end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  frames = frames + 1
  if new and emu.getState()["apu.square1.envelope.lengthCounter.counter"] == 0 then silent = silent + 1 end
  new = false
  if coroutine.status(player) == "dead" then return end   -- done; the emulator may run on for a frame
  local ok, err = coroutine.resume(player)
  if not ok then print("LUA " .. tostring(err)); emu.stop(1) end
  if coroutine.status(player) == "dead" then
    print(string.format("NMI max %d avg %d", nmiMax, nmiSum // nmiCount))
    print(string.format("VRAM last_line %d bad %d", lastLine, bad))
    print(string.format("VOICE %d %d %d", blips, letters, silent))
    print(string.format("STACK %02x", lowest))
    emu.stop(0)
  end
end, emu.eventType.endFrame)
