-- Control stage: persistent runtime. `storage` survives save/load; plain locals do not.
-- Tests report through log("[TEST] PASS <name>") / log("[TEST] FAIL <name>: <detail>");
-- scripts/test.py run-tests requires at least one [TEST] line to pass.

local function check(name, ok, detail)
  if ok then
    log("[TEST] PASS " .. name)
  else
    log("[TEST] FAIL " .. name .. ": " .. tostring(detail or "condition is false"))
  end
end

script.on_init(function()
  -- startup setting from settings.lua; the data stage reads the same value in prototypes/recipe.lua.
  -- In handlers that do runtime work, return early with `if not storage.enabled then return end`.
  storage.enabled = settings.startup["my-mod-enabled"].value
  check("on_init ran and prototype exists", prototypes.item["my-item"] ~= nil)
end)

script.on_configuration_changed(function()
  -- existing saves: make sure every field storage may need exists
  if storage.enabled == nil then
    storage.enabled = settings.startup["my-mod-enabled"].value
  end
end)

-- script.on_event(defines.events.on_player_created, function(event) ... end)
-- Prefer script.on_nth_tick(n, handler) over on_tick, and unregister handlers when the work is done.
