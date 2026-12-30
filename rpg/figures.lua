-- Shows every hero against every foe; writes the picture, and counts sprites on every line.
local buttons, worst, bad, on = {}, 0, 0, false
local function pause(n) for _ = 1, n do coroutine.yield() end end
local function press(b) buttons = { [b] = true }; pause(3); buttons = {}; pause(12) end
local RAM = emu.memType.nesInternalRam

emu.addMemoryCallback(function(_, v) on = v ~= 0 end, emu.callbackType.write, 0x2001, 0x2001, emu.cpuType.nes)
emu.addMemoryCallback(function()           -- with the picture on, only vblank may touch it
  local s = emu.getState()["ppu.scanline"]
  if on and (s < 241 or s > 260) then bad = bad + 1 end
end, emu.callbackType.write, 0x2005, 0x2007, emu.cpuType.nes)

local player = coroutine.create(function()
  pause(30)
  for h = 0, 3 do
    for f = 0, 6 do
      local lines = {}
      for i = 0, 252, 4 do
        local y = emu.read(0x200 + i, RAM)
        for l = y + 1, y + 8 do lines[l] = (lines[l] or 0) + 1; if l < 240 then worst = math.max(worst, lines[l]) end end
      end
      local out, s = {}, emu.getScreenBuffer()
      for i = 1, #s do out[i] = string.format("%06x", s[i] & 0xFFFFFF) end
      local file = assert(io.open(string.format("@OUT@/%d%d.txt", h, f), "w"))
      file:write(table.concat(out, " ")); file:close()
      file = assert(io.open(string.format("@OUT@/%d%d.png", h, f), "wb"))
      file:write(emu.takeScreenshot()); file:close()
      press("down")
    end
    press("right")
  end
  for _ = 1, 4 do press("left") end        -- the other way round, back to the first pair
  for _ = 1, 7 do press("up") end
  print(string.format("BACK %d %d", emu.read(@hero@, RAM), emu.read(@foe@, RAM)))
  print(string.format("RESULT %d %d", worst, bad))
end)
emu.addEventCallback(function() emu.setInput(buttons, 0) end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  if coroutine.status(player) == "dead" then return end
  local ok, err = coroutine.resume(player)
  if not ok then print("LUA " .. tostring(err)); emu.stop(1) end
  if coroutine.status(player) == "dead" then emu.stop(0) end
end, emu.eventType.endFrame)
