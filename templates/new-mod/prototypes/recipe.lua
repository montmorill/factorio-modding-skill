data:extend({
  {
    type = "recipe",
    name = "my-item",
    categories = {"crafting"}, -- 2.1: a table; `category = "crafting"` is rejected
    -- startup settings are readable in the data stage (settings.lua defines "my-mod-enabled");
    -- `== true` narrows the generic setting value type to a boolean; set `enabled = false` instead
    -- if a technology should unlock the recipe
    enabled = settings.startup["my-mod-enabled"].value == true,
    energy_required = 1.0,
    ingredients = {
      {type = "item", name = "iron-plate", amount = 2},
    },
    results = {
      {type = "item", name = "my-item", amount = 1},
    },
    -- 2.1: false by default. Only recipes that set allow_productivity = true accept productivity
    -- modules; set it true only for intermediate products, not for final products.
    allow_productivity = false,
    main_product = "my-item",
  },
})
