# Data stage — settings, prototypes, info.json

Scope: Factorio 2.1.x base, verified against official API JSON 2.1.28 where marked.
DLC content is not covered; use `lookup_api.py` and the official docs.

API names, properties and defaults were contract-checked against the 2.1.28 snapshot
(`scripts/lookup_api.py --stage prototype`); lifecycle and `info.json` rules come from the official
auxiliary pages. When this file and the JSON disagree, the JSON wins.

## When each file runs

| Stage | Files (three rounds each, across all mods) | Globals you can use |
|---|---|---|
| Settings | `settings.lua` → `settings-updates.lua` → `settings-final-fixes.lua` | `data`, `mods` |
| Prototype (data) | `data.lua` → `data-updates.lua` → `data-final-fixes.lua` | `data`, `data.raw`, `mods`, `settings.startup` |
| Control (runtime) | `control.lua` | `script`, `game`, `storage`, `prototypes`, … see `runtime-stage.md` |

- **Rounds run across all mods, not per mod.** Every enabled mod's `data.lua` runs (in load order), then every mod's `data-updates.lua`, then every mod's `data-final-fixes.lua`. The same three-round scheme applies to the settings stage. (official: Data lifecycle)
- **Load order between mods** is dependency-chain depth first (shorter chains first); ties are broken by natural sort of the internal mod names. `dependencies` in `info.json` is the only lever that changes it.
- **The Lua state is shared for the whole stage and discarded at its end.** Locals, helper functions and `require` results do not survive into runtime or into another stage.
- Consequence: put *new* prototypes in `data.lua`; edit other mods' prototypes in `data-updates.lua` / `data-final-fixes.lua`. A prototype you add in `data-final-fixes.lua` is too late for other mods' `data-updates.lua` to see. The game records which mod changed which prototype.

## info.json

The only mandatory file. Required keys: `name`, `version`, `title`, `author` (removing any makes the mod fail to load).

| Field | Notes |
|---|---|
| `name` | Internal name, max 100 chars. Portal allows 3–50 chars of letters, digits, `-`, `_`. |
| `version` | `number.number.number`, each 0–65535 (e.g. `"0.3.6"`). Not SemVer. |
| `title` | Display name, max 100 chars (overridable with a `[mod-name]` locale key). |
| `author` | Free text. |
| `factorio_version` | Major line only, e.g. `"2.1"`. Defaults to `"0.12"` if omitted, so it is effectively required. A third number is rejected by the portal. |
| `dependencies` | Array of dependency strings; default `["base"]`. `[]` means no dependencies at all. |
| `description`, `contact`, `homepage` | Optional strings. |
| `migrates_from` | Optional array of mod names whose `storage` is inherited when they are removed (2.1). |
| feature-flag booleans | DLC/Space Age flags (`quality_required`, `expansion_required`, …) — out of scope here. |

```json
{
  "name": "example-production",
  "version": "0.1.0",
  "title": "Example Production",
  "author": "Example author",
  "factorio_version": "2.1",
  "dependencies": ["base >= 2.1"]
}
```

Folder / zip naming: a folder may be `{mod-name}_{version}` or just `{mod-name}`; a zip must be
`{mod-name}_{version}.zip` (the folder inside the zip is unrestricted).

## dependencies syntax

`"<prefix> internal-mod-name <operator> <version>"`, e.g. `"? some-other-mod >= 4.2.0"`.

| Prefix | Meaning |
|---|---|
| (none) | Hard requirement: must be present and loads before you. |
| `?` | Optional dependency. |
| `(?)` | Hidden optional dependency. |
| `+` | Recommended dependency — **not required** for the mod to load. |
| `~` | Required dependency that does **not** affect load order. |
| `!` | Incompatibility. Version is ignored. |

Operators: `<`, `<=`, `=`, `>=`, `>`. The version part is optional. If a version is given for an
optional dependency and the dependency *is* present but does not satisfy it, the mod is treated as
incompatible (disabled). Only `~` is documented as not affecting load order; the other prefixes
list the dependency as a load-order dependency (it loads before your mod when enabled).

In the data stage, `mods["other-mod"]` is the loaded version string (or nil) — use it to gate
optional compatibility code.

## Settings (`settings.lua`)

A setting prototype is a `type = "*-setting"` table: `name`, `setting_type`, `default_value` are
mandatory; `order`, `hidden`, `forced_value`, `localised_name/description` are optional.
Prefix `name` with the mod name — setting names share one global namespace.

| `type` | Value |
|---|---|
| `bool-setting` | boolean |
| `int-setting` | integer; optional `minimum_value`, `maximum_value`, `allowed_values` |
| `double-setting` | float; same numeric constraints |
| `string-setting` | string; optional `allowed_values` (dropdown), `allow_blank`, `auto_trim` |
| `color-setting` | `Color` (wiki-documented; not in the API JSON) |

| `setting_type` (2.1) | Changeable | Read it as |
|---|---|---|
| `startup` | Main menu only; frozen for the save | `settings.startup[name].value` (data stage and later) |
| `runtime-global` | In game, shared by all players | `settings.global[name].value` |
| `runtime-per-user` | In game, per player | `settings.get_player_settings(player)[name].value` or `player.mod_settings[name].value` |

- Those three values are the complete list (`LuaModSettingPrototype.setting_type`: `"startup"`,
  `"runtime-global"`, `"runtime-per-user"`). `setting_type = "runtime"` is **invalid**.
- Setting values do not exist during the settings stage. During the data stage only
  `settings.startup` is populated; `settings.global` and per-player settings exist at runtime.
- A mod may change its own runtime settings by overwriting the ModSetting table:
  `settings.global["example-threshold"] = {value = 75}` (docs). `on_runtime_mod_setting_changed`
  tells you which setting changed (`event.setting`, `event.setting_type`, `event.player_index`).

```lua
-- settings.lua
data:extend({
  { type = "bool-setting",   name = "example-hard-mode", setting_type = "startup",
    default_value = false, order = "a" },
  { type = "int-setting",    name = "example-threshold", setting_type = "runtime-global",
    default_value = 50, minimum_value = 1, maximum_value = 500, order = "b" },
  { type = "string-setting", name = "example-greeting",  setting_type = "runtime-per-user",
    default_value = "Hello!", allowed_values = {"Hello!", "Hi!"}, order = "c" },
})
```

```lua
-- data.lua: startup settings pick prototypes
if settings.startup["example-hard-mode"].value then
  data.raw.recipe["example-widget"].energy_required = 2
end
```

## data:extend and data.raw

```lua
-- data.lua
require("prototypes.item")      -- path is relative to the mod root; "__other-mod__.file" reaches other mods
local item = table.deepcopy(data.raw["item"]["iron-gear-wheel"])  -- deep copy: the original is shared
item.name = "example-widget"
item.stack_size = 50
data:extend({ item })
```

- `data:extend(array_of_prototypes)` registers prototypes (`Data.extend` in the 2.1.28 schema). An
  **empty** array `data:extend({})` is rejected in 2.1 (`check_mod.py` flags it).
- `data.raw["prototype-type"]["internal-name"]` is the table of every prototype loaded so far, so
  `data.raw.recipe["example-widget"]` and `data.raw.assembling_machine[...]` work for names without
  dashes. A type table may not exist yet: guard with `if data.raw.recipe["x"] then`. You cannot add a
  new prototype *type*.
- Change existing prototypes by plain assignment (`data.raw.recipe["x"].enabled = true`), in
  `data-updates.lua` or `data-final-fixes.lua`; add a dependency if you must run after another mod.
- `table.deepcopy` deep-copies nested tables (graphics, minable, …). Copying from a base prototype
  also gives you a valid `icon`/`icon_size` pair and a consistent `graphics_set`.
- Unknown or misspelt properties are ignored by the engine but logged as
  `... was not used`; `factorio_test.py check-data` counts those warnings as errors.
- Confirm a prototype reached `data.raw`: `factorio_test.py check-data MOD_DIR --expect item/example-widget --dump-to dump.json`.

## Prototypes you will write most

### item

```lua
{
  type = "item",
  name = "example-widget",
  icon = "__example-mod__/graphics/icons/example-widget.png",  -- or `icons = { ... }`
  icon_size = 64,                    -- default
  stack_size = 50,                   -- required
  subgroup = "raw-material", order = "z[example-widget]",
  place_result = "example-machine",  -- optional: the entity this item builds
}
```

Fuel: `fuel_value = "4MJ"`, `fuel_categories = {"chemical"}` (array; required with a nonzero
`fuel_value`), `burnt_result = "coal"`. `stack_size` must be 1 with the `"not-stackable"` flag.

### recipe (2.1 fields)

```lua
{
  type = "recipe",
  name = "example-widget",
  categories = {"crafting"},          -- 2.1: array. `category` and `additional_categories` were REMOVED
  energy_required = 1,                -- seconds at crafting speed 1; default 0.5
  ingredients = {{type = "item", name = "iron-plate", amount = 1}},
  results = {{type = "item", name = "example-widget", amount = 1}},
  enabled = false,                    -- set false when a technology unlocks it
  allow_productivity = true,          -- default false in 2.1: productivity modules do nothing without it
  main_product = "example-widget",    -- names the product whose icon/name/subgroup the recipe borrows
}
```

- Ingredient: `{type = "item", name = …, amount = n}` or `{type = "fluid", name = …, amount = n}`.
  Product: `{type = "item" | "fluid", name = …, amount = n}`. Same item twice in `ingredients` is
  not allowed; duplicate `results` are.
- Product chance (2.1): `independent_probability = 0.3` (0..1, own roll) or
  `shared_probability = {min = 0, max = 0.3}` (one roll shared by all products that use it). There
  is no plain `probability` field in the 2.1.28 schema.
- Amount: `amount`, or `amount_min` / `amount_max` (+ `extra_count_fraction`); stats/productivity:
  `ignored_by_stats = n` on an ingredient or product, `ignored_by_productivity = n` on a product.
- Other flags: `allow_consumption` (default true), `allow_speed` (true), `allow_decomposition`
  (true), `allow_as_intermediate`, `allow_quality`, `maximum_productivity`, `hidden`,
  `crafting_machine_tint`.
- `categories` must be non-empty; the default `{"crafting"}` cannot craft fluid recipes — use
  `{"chemistry"}` or your own `{type = "recipe-category", name = "example-category"}` (and list it
  in the machine's `crafting_categories`).
- With more than one product and no `main_product`, `icon` and `subgroup` become non-optional on
  the recipe (the recipe then names and icons itself).

### assembling-machine

```lua
{
  type = "assembling-machine",
  name = "example-machine",
  icon = "__example-mod__/graphics/icons/example-machine.png", icon_size = 64,
  flags = {"placeable-neutral", "placeable-player", "player-creation"},
  minable = {mining_time = 0.5, result = "example-machine"},
  max_health = 300,
  collision_box = {{-1.4, -1.4}, {1.4, 1.4}},
  selection_box = {{-1.5, -1.5}, {1.5, 1.5}},
  crafting_categories = {"crafting"},          -- must include each recipe category it should craft
  crafting_speed = 1.5,
  energy_usage = "150kW",
  energy_source = {type = "electric", usage_priority = "secondary-input"},
  module_slots = 4,
  allowed_effects = {"speed", "productivity", "consumption", "pollution"},
  graphics_set = {animation = {filename = "__example-mod__/graphics/entity/example-machine.png",
                               width = 128, height = 128, frame_count = 32, line_length = 8}},
}
```

Required on every crafting machine: `crafting_categories`, `crafting_speed`, `energy_source`,
`energy_usage`. `graphics_set` (type `CraftingMachineGraphicsSet`) supplies the animation; a static
placeholder can reuse one of your own known-good sprites with a `tint`. The item above needs
`place_result = "example-machine"`, and the entity `minable.result = "example-machine"`, to close
the loop.

### technology

```lua
{
  type = "technology",
  name = "example-tech",
  icon = "__example-mod__/graphics/technology/example-tech.png", icon_size = 256,
  prerequisites = {"automation"},
  effects = { {type = "unlock-recipe", recipe = "example-widget"} },
  unit = {
    count = 100,                                   -- or count_formula = "1.5^L*200"
    ingredients = {{"automation-science-pack", 1}}, -- {item name, amount} tuple
    time = 30,
  },
}
```

- `icon` (or `icons`) is **mandatory** in 2.1 — `icon` is only loaded when `icons` is not defined.
- Research ingredients are plain item names; science packs are ordinary items (no `tool` type).
- `unit` is mandatory unless `research_trigger` is set; `count_formula` is for level-based techs
  (set `max_level = "infinite"` for repeatable ones). `upgrade = true` marks upgrade techs.
- Effect types are `Modifier` variants: `unlock-recipe` (`recipe = …`), `nothing`
  (`effect_description = …`), and the rest of the modifier list — find them with
  `lookup_api.py --grep Modifier --stage prototype`.

### resource

```lua
{
  type = "resource",
  name = "example-ore",
  icon = "__example-mod__/graphics/icons/example-ore.png", icon_size = 64,
  flags = {"placeable-neutral"},
  category = "basic-solid",            -- `category` is still the raw-data name for resources
  order = "a-b-z", infinite = false,
  minable = {mining_time = 1, result = "example-ore"},
  stage_counts = {15000, 8000, 4000, 2000, 1000, 400, 150, 80},  -- required
  stages = {sheet = {filename = "…", width = 64, height = 64, frame_count = 8, variation_count = 8}},
  collision_box = {{-1.4, -1.4}, {1.4, 1.4}},
  selection_box = {{-0.5, -0.5}, {0.5, 0.5}},
  autoplace = {…},                     -- omit to make it appear only where a script places it
  map_color = {r = 0.6, g = 0.6, b = 0.6},
}
```

`infinite = true` needs `minimum` and `normal` (> 0). The old `category` is removed only from the
runtime `LuaEntityPrototype` wrapper (which calls it `resource_category`); in `data.raw` it is `category`.

### tile, fluid, virtual-signal, sound, sprite

```lua
-- tile: `layer`, `collision_mask` and `variants` are required
{ type = "tile", name = "example-tile", layer = 60,
  collision_mask = {layers = {item = true, object = true}},  -- layer names: copy from a base tile
  variants = { main = {…}, transition = {…}, light = {…} },  -- TileTransitionsVariants
  walking_speed_modifier = 1.5, map_color = {r = 0.5, g = 0.5, b = 0.5} }

-- fluid: default_temperature, base_color, flow_color, heat_capacity, max_temperature
{ type = "fluid", name = "example-fluid", default_temperature = 15, max_temperature = 100,
  heat_capacity = "0.2kJ", base_color = {r = 0.3, g = 0.6, b = 0.8},
  flow_color = {r = 0.7, g = 0.7, b = 0.7},
  icon = "__example-mod__/graphics/icons/example-fluid.png", icon_size = 64 }

-- virtual-signal: icon / icon_size / icons only
{ type = "virtual-signal", name = "example-signal",
  icon = "__example-mod__/graphics/icons/example-signal.png", icon_size = 64 }

-- sound: points at an audio file
{ type = "sound", name = "example-sound", filename = "__example-mod__/sound/example.ogg", volume = 0.8 }

-- sprite: a named sprite any prototype can reference
{ type = "sprite", name = "example-sprite", filename = "__example-mod__/graphics/example.png",
  width = 64, height = 64, priority = "extra-high" }
```

`variants` is a `TileTransitionsVariants` whose keys are `main`, `transition`, `light`, … (lookup
`TilePrototype --member variants`); `collision_mask.layers` maps collision layer names to `true`.

## Icons and icon_size

| Rule | Source |
|---|---|
| Every prototype uses **either** `icon` + `icon_size` **or** `icons = { IconData, … }`, never both. `icon` is only loaded when `icons` is not defined. | 2.1.28 JSON |
| `icon_size` defaults to 64 on item prototypes; `icons` cannot be an empty array. | 2.1.28 JSON |
| Technologies must define `icon`/`icons` explicitly; a hidden recipe whose products carry quality fields also needs an explicit `icon`. | 2.1.28 JSON; 2.1 bug reports |
| `IconData` layers: `icon`, `icon_size`, `scale` (default `(expected_icon_size / 2) / icon_size`), `shift`, `tint`, `draw_background`. Later layers draw on top. | 2.1.28 JSON |
| Paths are `__mod-name__/path/to/file.png`; base files are `__base__/...`. Filename case matters. | Mod structure |

A missing icon file is a load error — reuse an existing base icon path or copy from a prototype
you deep-copied rather than inventing a path.

## Migrations

Files in `migrations/`, named like `1.2.0.json` (prototype renames) and `1.2.0.lua` (state fixes).
Saves remember which filenames they already applied; adding a mod to an existing save runs all of
its migrations.

- Order: mod order first, then migration filename **lexicographically** (zero-pad numbers, and
  never edit a released migration — add a new file).
- All JSON migrations run before any Lua migration. Lua migrations see `game` and `storage`.
- JSON: `{"entity": [["old-name", "new-name"]], "item": [...], "recipe": [...]}` — any ID type works.
- Renaming an entity keeps its `unit_number` and stored references; changing its *type* gives a new
  `unit_number` and invalidates stored references; removing a prototype invalidates references.
- The game already resets recipes and technologies when mods, prototypes or startup settings
  change, so migrations no longer need to do that.

## Look it up, don't guess

```
python scripts/lookup_api.py RecipePrototype --stage prototype --members
python scripts/lookup_api.py RecipePrototype --stage prototype --member results
python scripts/lookup_api.py --grep Modifier --stage prototype
```

## Pitfalls

- `category = "…"` on a recipe is rejected in 2.1 — use `categories = {"…"}` (array). The same
  word is still correct elsewhere (resource `category`, `recipe-category`, item-group fields).
- `allow_productivity` defaults to **false** in 2.1: without it productivity modules are ignored.
- `setting_type = "runtime"` is invalid; use one of the three values above.
- Only `settings.startup` is populated in `data.lua`; `settings.global` and per-player settings are runtime-only.
- Editing a prototype you did not deep-copy also edits the original (tables are shared).
- Adding a prototype in `data-final-fixes.lua` is too late for other mods' update rounds.
- A dependency written `+ other-mod` does not make `other-mod` required.

Related files: `runtime-stage.md`, `locale.md`, `migration-2.0-to-2.1.md`, `pitfalls.md`, `testing.md`, `api-lookup.md`.
