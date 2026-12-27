-- Control stage: reports results as log("[TEST] PASS <name>") / log("[TEST] FAIL <name>: <detail>").
-- scripts/factorio_test.py run-tests picks these lines up from the game log.

local function check(name, ok, detail)
  if ok then
    log("[TEST] PASS " .. name)
  else
    log("[TEST] FAIL " .. name .. ": " .. tostring(detail or "condition is false"))
  end
end

script.on_init(function()
  storage.ticks = 0
  check("on_init runs and storage is writable", storage.ticks == 0)
end)

script.on_nth_tick(5, function()
  storage.ticks = storage.ticks + 1
  if storage.ticks == 1 then
    -- prototypes.* is the read-only runtime view of data.raw (Factorio 2.0+)
    check("prototype defined in data.lua is visible at runtime", prototypes.item["example-widget"] ~= nil)
    local surface = game.surfaces[1]
    storage.chest = surface.create_entity{name = "iron-chest", position = {x = 0, y = 0}}
    check("create_entity returns a valid entity", storage.chest ~= nil and storage.chest.valid)
  elseif storage.ticks == 2 then
    -- a LuaObject stored in storage in a previous tick must still be valid
    check("entity stored in storage survives to the next tick", storage.chest ~= nil and storage.chest.valid)
    local inserted = storage.chest.get_inventory(defines.inventory.chest).insert{name = "example-widget", count = 1}
    check("inventory insert", inserted == 1, inserted)
    script.on_nth_tick(5, nil) -- unregister: the work is done
    log("[TEST-INFO] selftest finished at tick " .. game.tick)
  end
end)
