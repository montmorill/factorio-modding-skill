-- Settings stage: runs before any prototypes exist. Remove this file if the mod has no options.
-- setting_type values in 2.1: "startup" (needs a restart, readable in data.lua via settings.startup),
-- "runtime-global" and "runtime-per-user" (changeable in game, readable at runtime via settings.global /
-- settings.get_player_settings(player)).
data:extend({
  {
    type = "bool-setting",
    name = "my-mod-enabled",
    setting_type = "startup",
    default_value = true,
    order = "a",
  },
})
