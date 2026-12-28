-- Clone the base stone furnace so every sprite/sound reference stays valid, then tune it.
local crystal_furnace = table.deepcopy(data.raw["furnace"]["stone-furnace"])
crystal_furnace.name = "crystal-furnace"
crystal_furnace.icon = "__crystal-furnace__/graphics/icons/crystal-furnace.png"
crystal_furnace.icon_size = 64
crystal_furnace.crafting_speed = 3
crystal_furnace.energy_usage = "180kW"
crystal_furnace.result_inventory_size = 2
crystal_furnace.order = "z[crystal-furnace]"
-- the deepcopy still points at the vanilla prototype: fix what the player gets back / upgrades to
crystal_furnace.minable.result = "crystal-furnace"
crystal_furnace.next_upgrade = nil
-- the main sprite (layers[1]) is our re-coloured copy; the shadow (layers[2]), fire, light and
-- reflection layers stay the base game's (see tools/make_graphics.py)
crystal_furnace.graphics_set.animation.layers[1].filename = "__crystal-furnace__/graphics/entity/crystal-furnace/crystal-furnace.png"
data:extend({crystal_furnace})
