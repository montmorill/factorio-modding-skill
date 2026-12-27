-- Scenario run with:
--   python scripts/test.py test-scenario examples/selftest-mod gui-smoke --arg hello
--
-- `--test-scenario` is the only headless mode that has a player: player 1 exists from the first
-- tick on. GUI elements are built for real but nothing is drawn, so this proves the code runs and
-- the element tree is right — not how the window looks. The scenario ends with
-- script.finish_test(passed); the game exits with 0 (passed) or 1 (failed).

local function check(name, ok, detail)
  if ok then
    log("[TEST] PASS " .. name)
  else
    log("[TEST] FAIL " .. name .. ": " .. tostring(detail or "condition is false"))
  end
  return ok
end

local clicked = false

-- GUI events such as on_gui_click cannot be raised through script.raise_event, and headless has
-- no mouse. So the handler is a named function: registered for the real event AND called directly
-- below with an event-shaped table.
local function on_click(event)
  local element = event.element
  if element == nil or not element.valid or element.name ~= "selftest-button" then
    return
  end
  clicked = true
  local player = game.get_player(event.player_index)
  if not player then return end -- get_player returns LuaPlayer|nil; a real click always has one
  local frame = element.parent
  -- note: element names with a '-' must use bracket access; `frame.selftest-label` is parsed as subtraction
  frame["selftest-label"].caption = "clicked"
  check("on_gui_click handler runs", true)
  check("handler updated the label", frame["selftest-label"].caption == "clicked")
  frame.destroy()
  check("frame removed from the screen", player.gui.screen["selftest-frame"] == nil)
end

script.on_event(defines.events.on_gui_click, on_click)

local waited = 0
script.on_nth_tick(1, function()
  local player = game.get_player(1)
  if not player then
    waited = waited + 1
    if waited >= 10 then
      script.on_nth_tick(1, nil)
      check("player exists in test-scenario mode", false, "still no player after 10 ticks")
      script.finish_test(false)
    end
    return
  end
  script.on_nth_tick(1, nil)

  local ok = check("player 1 exists in test-scenario mode", true)
  if script.test_arg ~= nil then
    ok = check("script.test_arg carries --arg", script.test_arg == "hello", script.test_arg) and ok
  end

  local frame = player.gui.screen.add{type = "frame", name = "selftest-frame", caption = "Selftest"}
  local label = frame.add{type = "label", name = "selftest-label", caption = "hello"}
  local button = frame.add{type = "button", name = "selftest-button", caption = "Click me"}
  ok = check("frame, label and button are created",
    frame.valid and label.valid and button.valid and player.gui.screen["selftest-frame"] ~= nil) and ok

  -- simulate the click by calling the same handler with an event-shaped table
  on_click({player_index = player.index, element = button, button = defines.mouse_button_type.left})
  ok = check("click reached the handler", clicked) and ok

  script.finish_test(ok)
end)
