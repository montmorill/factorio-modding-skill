data:extend({
  {
    type = "technology",
    name = "crystal-processing",
    icon = "__crystal-furnace__/graphics/technology/crystal-processing.png",
    icon_size = 256,
    prerequisites = {"steel-processing"},
    effects = {
      {type = "unlock-recipe", recipe = "crystal-furnace"},
    },
    unit = {
      count = 30,
      ingredients = {{"automation-science-pack", 1}},
      time = 15,
    },
    order = "c-c-c",
  },
})
