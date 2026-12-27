data:extend({
  {
    type = "recipe",
    name = "my-item",
    categories = {"crafting"}, -- 2.1: a table; `category = "crafting"` is rejected
    enabled = true,
    energy_required = 1.0,
    ingredients = {
      {type = "item", name = "iron-plate", amount = 2},
    },
    results = {
      {type = "item", name = "my-item", amount = 1},
    },
    allow_productivity = true,
    main_product = "my-item",
  },
})
