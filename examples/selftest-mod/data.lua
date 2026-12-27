-- Data stage: defines prototypes. Cloned from a base item so the icon path is always valid.
local item = table.deepcopy(data.raw["item"]["iron-gear-wheel"])
item.name = "example-widget"
item.stack_size = 50
item.order = "z[example-widget]"
data:extend({item})

data:extend({{
  type = "recipe",
  name = "example-widget",
  categories = {"crafting"}, -- 2.1: `category` + `additional_categories` were merged into `categories`
  energy_required = 1,
  ingredients = {{type = "item", name = "iron-plate", amount = 1}},
  results = {{type = "item", name = "example-widget", amount = 1}},
  enabled = true,
}})
