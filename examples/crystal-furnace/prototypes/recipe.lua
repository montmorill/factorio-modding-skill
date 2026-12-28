data:extend({
  {
    type = "recipe",
    name = "crystal-ore",
    -- crafting, not smelting: stone is already the input of the vanilla stone-brick smelting recipe
    -- and a furnace picks one recipe per ingredient automatically (stone-brick would always win).
    categories = {"crafting"},
    enabled = true,
    energy_required = 2.0,
    ingredients = {
      {type = "item", name = "stone", amount = 2},
      {type = "item", name = "coal", amount = 1},
    },
    results = {
      {type = "item", name = "crystal-ore", amount = 1},
    },
    allow_productivity = true,
    main_product = "crystal-ore",
  },
  {
    type = "recipe",
    name = "crystal-shard",
    categories = {"smelting"},
    enabled = true,
    energy_required = 3.0,
    ingredients = {
      {type = "item", name = "crystal-ore", amount = 1},
    },
    results = {
      {type = "item", name = "crystal-shard", amount = 2},
    },
    allow_productivity = true,
    main_product = "crystal-shard",
  },
  {
    type = "recipe",
    name = "crystal-furnace",
    categories = {"crafting"},
    enabled = false,
    energy_required = 4.0,
    ingredients = {
      {type = "item", name = "stone-furnace", amount = 1},
      {type = "item", name = "steel-plate", amount = 10},
      {type = "item", name = "electronic-circuit", amount = 10},
    },
    results = {
      {type = "item", name = "crystal-furnace", amount = 1},
    },
    main_product = "crystal-furnace",
  },
})
