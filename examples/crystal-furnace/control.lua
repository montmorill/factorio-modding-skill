-- Control stage: persistent runtime. Tests report via log("[TEST] PASS <name>") /
-- log("[TEST] FAIL <name>: <detail>"); see the factorio-modding skill, references/testing.md.

local function check(name, ok, detail)
  if ok then
    log("[TEST] PASS " .. name)
  else
    log("[TEST] FAIL " .. name .. ": " .. tostring(detail or "condition is false"))
  end
  return ok
end

script.on_init(function()
  local ok = check("crystal prototypes exist (items, entity, recipes, technology)",
    prototypes.item["crystal-ore"] ~= nil and prototypes.item["crystal-shard"] ~= nil
      and prototypes.item["crystal-furnace"] ~= nil and prototypes.entity["crystal-furnace"] ~= nil
      and prototypes.recipe["crystal-shard"] ~= nil and prototypes.technology["crystal-processing"] ~= nil)

  local force = game.forces["player"]
  local locked = not force.recipes["crystal-furnace"].enabled
    and force.recipes["crystal-ore"].enabled and force.recipes["crystal-shard"].enabled
  ok = check("crystal-furnace recipe starts locked, smelting recipes are available", locked) and ok

  local ore_cats = prototypes.recipe["crystal-ore"].categories
  ok = check("crystal-ore is crafted, not smelted (no clash with stone bricks)", #ore_cats == 1 and ore_cats[1] == "crafting") and ok

  local tech = force.technologies["crystal-processing"]
  local was_researched = tech.researched
  tech.researched = true
  ok = check("researching crystal-processing unlocks the crystal-furnace recipe", force.recipes["crystal-furnace"].enabled) and ok
  tech.researched = was_researched -- leave the real game state alone (do not hand out the research for free)

  -- minable is data-stage only; the runtime view is mineable_properties (products) + next_upgrade
  local furnace_proto = prototypes.entity["crystal-furnace"]
  local drops_self = false
  for _, product in pairs(furnace_proto.mineable_properties.products) do
    if product.type == "item" and product.name == "crystal-furnace" then
      drops_self = true
    end
  end
  ok = check("crystal-furnace drops itself when mined and does not upgrade to steel-furnace",
    drops_self and furnace_proto.next_upgrade == nil) and ok

  local furnace = game.surfaces[1].create_entity{name = "crystal-furnace", position = {x = 0.5, y = 0.5}}
  storage.furnace = furnace
  ok = check("crystal-furnace can be created with create_entity", furnace ~= nil and furnace.valid) and ok
  if furnace then
    -- Furnaces pick the recipe from their input (set_recipe is for assembling machines only; calling
    -- it on a furnace errors with "Entity is not assembling-machine"). Their input slot refuses
    -- items whose only smelting recipe is enabled at runtime instead of in the prototype, hence
    -- the smelting recipes above are enabled = true.
    -- 2.1: furnace inventories are crafter_input / crafter_output (plus fuel), not furnace_*
    furnace.get_inventory(defines.inventory.fuel).insert{name = "coal", count = 5}
    local inserted = furnace.get_inventory(defines.inventory.crafter_input).insert{name = "crystal-ore", count = 3}
    ok = check("furnace input accepts crystal-ore", inserted == 3, inserted) and ok
    storage.ticks = 0 -- in storage, not a local: locals do not survive save/load
  end
end)

script.on_nth_tick(10, function()
  local furnace = storage.furnace
  if furnace == nil or not furnace.valid then return end
  storage.ticks = (storage.ticks or 0) + 1
  local result = furnace.get_inventory(defines.inventory.crafter_output)
  if result.get_item_count("crystal-shard") >= 2 then
    check("crystal-furnace smelts crystal-ore into crystal-shards", true)
    script.on_nth_tick(10, nil)
  elseif storage.ticks >= 50 then -- 500 ticks
    check("crystal-furnace smelts crystal-ore into crystal-shards", false, "no output after 500 ticks")
    script.on_nth_tick(10, nil)
  end
end)

script.on_configuration_changed(function()
  -- existing saves: make sure every field this code reads exists
  if storage.ticks == nil then
    storage.ticks = 0
  end
end)
