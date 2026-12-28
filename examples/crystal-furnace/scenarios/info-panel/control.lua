-- Scenario for `test.py test-scenario MOD_DIR info-panel` (headless, WITH a player).
-- Builds a small info frame listing the recipes and a Close button. GUI events cannot be raised
-- through script.raise_event and there is no mouse headless, so the click handler is a named
-- function that is registered for the real event and called directly with an event-shaped table.

local function check(name, ok, detail)
  if ok then
    log("[TEST] PASS " .. name)
  else
    log("[TEST] FAIL " .. name .. ": " .. tostring(detail or "condition is false"))
  end
  return ok
end

local closed = false

local function on_close_clicked(event)
  local element = event.element
  if element == nil or not element.valid or element.name ~= "crystal-panel-close" then
    return
  end
  closed = true
  local player = game.get_player(event.player_index)
  if not player then return end
  check("Close button handler runs", true)
  -- element is the button: button -> flow -> frame; destroying the flow would leave an empty frame
  local frame = element.parent.parent
  if frame ~= nil and frame.valid then
    frame.destroy()
  end
  check("info panel removed from the screen", player.gui.screen["crystal-panel"] == nil)
end

script.on_event(defines.events.on_gui_click, on_close_clicked)

local waited = 0
script.on_nth_tick(1, function()
  local player = game.get_player(1)
  if not player then
    waited = waited + 1
    if waited >= 10 then
      script.on_nth_tick(1, nil)
      check("player exists in test-scenario mode", false, "no player after 10 ticks")
      script.finish_test(false)
    end
    return
  end
  script.on_nth_tick(1, nil)

  local ok = check("player 1 exists in test-scenario mode", true)
  local frame = player.gui.screen.add{type = "frame", name = "crystal-panel", caption = {"crystal-furnace.panel-title"}}
  local flow = frame.add{type = "flow", name = "crystal-panel-flow", direction = "vertical"}
  flow.add{type = "label", name = "crystal-panel-text", caption = {"crystal-furnace.panel-body"}}
  local close = flow.add{type = "button", name = "crystal-panel-close", caption = {"crystal-furnace.panel-close"}}
  ok = check("info panel frame, flow, label and button are created",
    frame.valid and flow.valid and close.valid and player.gui.screen["crystal-panel"] ~= nil) and ok

  on_close_clicked({player_index = player.index, element = close})
  ok = check("click reached the Close handler", closed) and ok
  script.finish_test(ok)
end)
