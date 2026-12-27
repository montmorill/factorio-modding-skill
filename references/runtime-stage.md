# Runtime stage — control.lua, storage, events

Scope: Factorio 2.1.x base, verified against official API JSON 2.1.28 where marked.
DLC content is not covered; use `lookup_api.py` and the official docs.

Classes, methods, attributes, event fields and defines below were contract-checked against the
2.1.28 runtime API JSON (`scripts/lookup_api.py`); lifecycle and `storage` rules come from the
official auxiliary pages. If this file and the JSON disagree, the JSON wins.

## What runs when a save starts

| Step | When it runs | `game` | `storage` | Use for |
|---|---|---|---|---|
| `control.lua` top level | Every load / new map | no | not restored yet | registrations, local definitions |
| `on_init` | New map, or mod newly added to an existing save | yes | read/write | initialise `storage` |
| Migrations | Save has not recorded that migration filename | yes | read/write | fix old state (`data-stage.md`) |
| `on_load` | Every load of a save that already had the mod (incl. multiplayer join) | **no** | **read-only** | re-hook non-registered metatables, conditional registrations, local refs |
| `on_configuration_changed` | Game/mod version change, mod added/removed, startup setting or prototype change, migration applied | yes | read/write | adapt state |
| Events | After the above | yes | read/write | gameplay logic |

- A mod new to the save runs `on_init` and **not** `on_load`; a mod already in it runs migrations
  and `on_load`. `on_configuration_changed` runs for all mods or for none.
- A player joining a running multiplayer session runs only `control.lua` and `on_load` — so keep
  registrations identical on every load. Editing `control.lua` needs no restart: loading re-runs it.

## Globals

| Global | Class | Notes |
|---|---|---|
| `script` | LuaBootstrap | lifecycle handlers, event registration, metatables |
| `game` | LuaGameScript | players, surfaces, forces, tick, print |
| `storage` | table | per-mod persistent table (not restored in the `control.lua` top level) |
| `prototypes` | LuaPrototypes | read-only data stage: `prototypes.item`, `.recipe`, `.entity`, `.technology`, … |
| `defines` | table | `defines.events`, `defines.direction` (16-way: north 0, east 4, south 8, west 12), `defines.inventory`, … |
| `settings` | LuaSettings | `startup`, `global`, `get_player_settings(player)` |
| `remote`, `commands`, `rendering`, `helpers` | LuaRemote, LuaCommandProcessor, LuaRendering, LuaHelpers | see below and `rendering.md` |

Also global: `log()`, `serpent` (table pretty-printer), `table_size()`.

## storage (persistent state)

Per-mod table serialised into the save file (called `global` before 2.0). Allowed: nil, strings,
numbers, booleans; tables (circular references are fine); references to LuaObjects (LuaEntity,
LuaPlayer, LuaSurface, LuaInventory …); the name → metatable link of metatables registered with
`script.register_metatable`. Not allowed: functions (error when the game saves). Not persisted:
plain Lua locals/upvalues (reset on load) and unregistered metatables. A stored LuaObject can
become invalid (entity mined, surface deleted, player removed) — check `.valid` before use;
`entity.unit_number` is a good registry key. Initialise in `on_init`; repair missing fields in
`on_configuration_changed`. Locals copied out of `storage` are caches only — rebuild them in `on_load`.

```lua
script.on_init(function()
  storage.machines = {}                 -- [unit_number] = LuaEntity
  storage.built = 0
end)
script.on_event(defines.events.on_built_entity, function(event)
  local e = event.entity
  if e.unit_number then
    storage.machines[e.unit_number] = e
    storage.built = storage.built + 1
  end
end, {{filter = "type", type = "assembling-machine"}})
```

Before using the registry, drop dead references:
`for unit_number, entity in pairs(storage.machines) do if not entity.valid then storage.machines[unit_number] = nil end end`.

## Lifecycle handlers (LuaBootstrap)

```lua
script.on_init(function()
  storage.enabled = settings.startup["example-mod-enabled"].value
end)
script.on_load(function()
  -- game is NOT available; storage is read-only
  script.on_nth_tick(60, on_minute)      -- only for registrations that are conditional
end)
script.on_configuration_changed(function(event)
  -- event.mod_changes["example-mod"].old_version is nil when the mod was newly added to this save
  if event.mod_startup_settings_changed then
    storage.enabled = settings.startup["example-mod-enabled"].value
  end
end)
```

`ConfigurationChangedData`: `old_version`, `new_version` (game version, optional), `mod_changes`
(`[mod] = {old_version, new_version}`), `mod_startup_settings_changed`, `migrations`, `migration_applied`.

**`on_load` is restricted.** The official docs list the only three legitimate uses: (1) re-setup
metatables *not* registered with `script.register_metatable`; (2) re-setup conditional event
handlers; (3) create local references to data stored in `storage`. Anything else (touching `game`,
writing `storage`) desyncs multiplayer and breaks replays; writing `storage` there raises an error.

## Events

```lua
script.on_event(defines.events.on_built_entity, function(event)
  local entity = event.entity
  local player = game.get_player(event.player_index)
  if entity.valid and player then player.print(entity.name .. " placed") end
end)
```

- `script.on_event(event, handler, filters?)`. `event` is a `defines.events` value, an array of
  them, a custom event id from `script.generate_event_name()`, a custom-input name, or a string
  event name. `handler = nil` unregisters. **One handler per event per mod**: a second
  `script.on_event` for the same event *overwrites* the first, even with different filters — use
  one dispatcher per event (pattern below). Every event table has `event.name` and `event.tick`.
- `script.on_nth_tick(tick, handler)`: `tick` is a number or an array of numbers; `event.tick` and
  `event.nth_tick` are set. All handlers fire on tick 0. `script.on_nth_tick(tick, nil)` unregisters.
- Custom event: `local id = script.generate_event_name()` then `script.raise_event(id, {some = 1})`.
  Built-in events can be raised too: `script.raise_event(defines.events.on_console_chat, {…})`.
- Script actions raise build/destroy/revive events only when asked: `surface.create_entity{…,
  raise_built = true}`, `entity.destroy{…, raise_destroy = true}`, `script.raise_script_built(entity)`,
  `script.raise_script_destroy(entity)`, `script.raise_script_revive(entity, tags?)`.
- `script.get_event_handler(event)` / `script.get_event_filter(event)` inspect the registration;
  `script.set_event_filter(event, filters)` replaces an event's filters.

### Event filters

```lua
script.on_event(defines.events.on_built_entity, on_built, {{filter = "name", name = "fast-inserter"}})
script.on_event(defines.events.on_built_entity, on_built, {{filter = "type", type = "assembling-machine"}})
script.set_event_filter(defines.events.on_marked_for_deconstruction, {{filter = "ghost", invert = true}})
```

A filter list is an array of tables of the **same** kind: `{filter = "name" | "type" | "ghost" |
"ghost_name" | "ghost_type" | "rail" | "rail-signal" | "rolling-stock" | "vehicle" | "turret" |
"crafting-machine" | "wall-connectable" | "transport-belt-connectable" |
"circuit-network-connectable" | "robot-with-logistics-interface", name/type = …, invert = bool?,
mode = "or" | "and"?}`. Only events that document a `filter` accept one (`lookup_api.py <event>`
shows it): `on_built_entity`, `on_player_mined_entity`, `on_entity_died`, `on_entity_cloned`,
`on_entity_damaged`, `on_marked_for_deconstruction`, … do; `on_player_crafted_item` does not.
Pass filters to `on_event(..., filters)` or afterwards with `script.set_event_filter`; re-registering
the event without filters clears them.

### One handler per event: dispatcher pattern

```lua
-- control.lua: one named function per event, one registration loop
local M = {}

function M.on_built_entity(event)
  local e = event.entity
  if e.valid then log("built " .. e.name) end
end

function M.on_runtime_mod_setting_changed(event)
  if event.setting ~= "example-greeting" then return end   -- filter by setting name
  local player = event.player_index and game.get_player(event.player_index)
  if player then player.print(settings.get_player_settings(player)["example-greeting"].value) end
end

for event_name, handler in pairs(M) do
  script.on_event(defines.events[event_name], handler)
end
```

Events that need filters stay out of `M` (a second `on_event` call would replace the loop's
registration): `script.on_event(defines.events.on_built_entity, M.on_built_entity,
{{filter = "name", name = "example-machine"}})`.

### Common payloads (2.1.28 JSON, besides `name`, `tick`)

| Event | Data fields |
|---|---|
| `on_built_entity` | `entity`, `player_index`, `consumed_items`, `tags?` |
| `on_player_mined_entity` | `player_index`, `entity`, `buffer` |
| `on_entity_died` | `entity`, `loot`, `cause?`, `force?`, `damage_type?` |
| `on_research_finished` | `research` (LuaTechnology), `by_script` |
| `on_runtime_mod_setting_changed` | `setting`, `setting_type`, `player_index?` |
| `on_gui_click` | `element`, `player_index`, `button`, `alt`, `control`, `shift` |

Robots, script actions, cloning and revival raise **different** events than a player build — cover
every path, and look any event up with `lookup_api.py on_<name> --brief`.

## Object validity

A LuaObject is a handle into the engine; when the engine object is removed its `.valid` becomes
`false` and most accesses error. Check `.valid` whenever the game may have changed since you stored
it: `local e = storage.machines[n]; if e and e.valid then e.disabled_by_script = true end`.

- `script.register_on_object_destroyed(object)` → `registration_number, useful_id, type`; the
  `on_object_destroyed` event then fires (same fields) so you can clean up eagerly instead of
  polling `.valid`.
- `entity.destroy(do_cliff_correction?, raise_destroy?, player?, undo_index?)` returns a boolean.
  There is no `surface.destroy_entity` in 2.1. Read-only in 2.1: `entity.active` (write
  `entity.disabled_by_script = true`) and `entity.minable` (write `entity.minable_flag = false`).

## Core objects

### LuaSurface

| Call | Result |
|---|---|
| `surface.create_entity{name = "iron-chest", position = {x = 0, y = 0}, force = "player", direction = defines.direction.north, recipe = "iron-stick"}` | LuaEntity or nil if not placeable (`recipe` works for crafting machines) |
| `surface.find_entity("iron-chest", {0, 0})` | LuaEntity or nil |
| `surface.find_entities_filtered{name = "assembling-machine-*", type = "assembling-machine", area = {{-10,-10},{10,10}}, force = "player", limit = 50}` | array of LuaEntity (`name` takes a list or pattern) |
| `surface.get_tile(x, y)`, `surface.set_tiles{{name = "grass-1", position = {0, 0}}}`; `surface.get_chunks()`, `surface.is_chunk_generated(chunk_position)`, `surface.request_to_generate_chunks(position, radius?)` | tiles; chunk iteration / generation |

`game.surfaces["nauvis"]` or `game.surfaces[1]` gets a surface; `surface.index`, `surface.name`.

### LuaEntity

`valid`, `name`, `type`, `unit_number` (unique for the life of the save), `position`, `surface`,
`force`, `health`, `prototype`, `teleport(position, surface?)`, `clone{position = …, surface = …,
force = …}`, `mine{inventory?, force?, raise_destroyed?}`, `destroy{…}`.

- `get_inventory(defines.inventory.…)` → LuaInventory or nil — `chest`, `crafter_input`,
  `crafter_output`, `crafter_modules`, `crafter_trash`, `fuel`, `turret_ammo`, `lab_input`, …
- `get_recipe()` / `set_recipe(recipe, quality?)`, `is_crafting()`, `crafting_progress`,
  `products_finished` — crafting machines.
- `get_fluid(index)`, `set_fluid(index, fluid)`, `add_fluid(index, fluid)`,
  `remove_fluid(index, amount)` — `index` is 1..`entity.fluids_count`; see Fluids.

### LuaPlayer

`player.name`, `player.index`, `player.connected` (online), `player.force`, `player.surface`,
`player.position`, `player.character` (LuaEntity or nil), `player.mod_settings` (same shape as
`settings.get_player_settings(player)`), `player.cursor_stack` (LuaItemStack),
`player.get_main_inventory()` (LuaInventory), `player.get_inventory(defines.inventory.character_main)`.

### LuaInventory, LuaItemStack

`#inv` is the slot count, `inv[i]` a LuaItemStack (1-based). `inv.insert{name = "iron-plate",
count = 10}` returns the number actually inserted (0 = full/not accepted); `inv.remove{name = …,
count = …}` returns the number removed; `inv.get_item_count("iron-plate")` (no argument = all
items); `inv.find_item_stack("iron-plate")` (LuaItemStack or nil); `inv.can_insert{…}`;
`inv.get_contents()` → array of `{name, count, quality}`; `inv.clear()`. Example:
`local inv = entity.get_inventory(defines.inventory.chest); if inv then log(inv.insert{name =
"iron-plate", count = 5}) end`.

On a stack: `stack.valid_for_read` (false for an empty slot), `stack.name`, `stack.count`,
`stack.set_stack{name = "iron-plate", count = 50}` (returns boolean), `stack.clear()`,
`stack.can_set_stack{…}`, `stack.transfer_stack(other_stack, amount?)`. There is no `transfer_to`
in 2.1. Free-standing stack: `local inv = game.create_inventory(1); inv.insert{name = "iron-plate",
count = 1}`.

### LuaForce, LuaRecipe, LuaTechnology

- **LuaForce**: `force.recipes[name]`, `force.technologies[name]`, `force.research_progress` (0..1,
  read/write), `force.add_research(technology_name)`, `force.cancel_current_research()`,
  `force.current_research`, `force.set_friend(other, bool)`, `force.get_friend(other)`,
  `force.chart(surface, area)`, `force.is_chunk_charted(surface, position)`.
- **LuaRecipe**: `recipe.enabled` (read/write — unlocks/locks it for that force), `recipe.categories`
  (array; the old `category` is gone in 2.1), `recipe.has_category("crafting")`, `recipe.energy`
  (seconds — the data-stage `energy_required` is called `energy` here), `recipe.ingredients`,
  `recipe.products`, `recipe.productivity_bonus`, `recipe.prototype`, `recipe.reload()`.
- **LuaTechnology**: `tech.researched` (read/write), `tech.enabled` (read/write), `tech.level`,
  `tech.prerequisites`, `tech.research_unit_count`, `tech.research_unit_ingredients`,
  `tech.research_unit_energy`, `tech.prototype`, `tech.research_recursive()` (this tech and all
  prerequisites), `tech.reload()`. There is no `tech.research()` in 2.1 — start research with
  `force.add_research(tech.name)`. Example:
  `game.forces["player"].recipes["example-widget"].enabled = true`.

## Fluids in 2.1

`LuaEntity::fluidbox` and the `LuaFluidBox` class were **removed**. Fluid storage is addressed by
index (`1 .. entity.fluids_count`, type `FluidStorageIndex`); a fluid is `{name = "water",
amount = 50, temperature = 15}` (temperature optional).

| Call | Returns |
|---|---|
| `entity.get_fluid(index)` | the `Fluid` table, or nil if the storage is empty |
| `entity.set_fluid(index, fluid)` | amount actually set (filters or capacity may reduce it) |
| `entity.add_fluid(index, fluid)` | amount added (0 if the current fluid/filter conflicts) |
| `entity.remove_fluid(index, amount)` | the fluid removed (a `Fluid` table) |
| `entity.extract_fluid(name, amount, min_temp?, max_temp?, temperature?)` | amount removed, from fluid matching the temperature |
| `entity.insert_fluid(fluid)` | chooses a fluidbox automatically; `entity.get_fluid_count(name?)` → amount of one or all fluids |
| `get_fluid_filter(index)`, `set_fluid_filter(index, filter?)`, `get_fluid_capacity(index)`, `clear_fluids()` | filter / capacity / clear |

Example: `boiler.add_fluid(1, {name = "water", amount = 50, temperature = 15})` — the index is the
fluid storage (not the fluid name). `local held = boiler.get_fluid(1)` returns the current fluid
table or nil.

## remote interfaces and commands

```lua
-- control.lua top level: publish an interface other mods can call
remote.add_interface("example-mod", {
  get_status = function() return storage.built or 0 end,
})
-- calling another mod: check first — remote.call errors on an unknown interface/function
if remote.interfaces["other-mod"] and remote.interfaces["other-mod"].get_status then
  local n = remote.call("other-mod", "get_status")
end
commands.add_command("example-reset", "Reset example-mod counters", function(command)
  storage.built = 0
  local player = command.player_index and game.get_player(command.player_index)
  if player then player.print("Reset") end   -- also runs from the server console (no player)
end)
```

`remote.call(interface, function, ...)` passes extra arguments; `remote.interfaces` is
`[interface][function] = true`. Interface functions must handle nil arguments and must not store
functions in `storage`. `commands.add_command(name, help, function)`: `name` must not clash with a
game command; the callback gets `{player_index?, parameter, tick}`.

## Metatables

A table's metatable is not saved unless it is registered: `script.register_metatable(name,
metatable)` records the *link* by name; the metatable itself is not saved and must exist again
after load (define it at the top level of `control.lua`). Register at the top level, never in an
event. `register_metatable` cannot be called from the console, an event listener or a `remote.call`.

```lua
local Tracker = {}
Tracker.__index = Tracker
function Tracker:health()
  return self.entity.valid and self.entity.health or 0
end
script.register_metatable("example-tracker", Tracker)   -- name first, metatable second
```

## Determinism

- `math.random()` is reimplemented: deterministic in the data stage (constant seed) and at runtime
  (the map's global generator, shared with the core game and all mods). It cannot be used outside
  events or while loading; non-integer arguments are floored. `math.randomseed()` does nothing.
- `local rng = game.create_random_generator(seed?)` → `LuaRandomGenerator`, independent of the
  global stream: `rng()` → [0, 1), `rng(n)` → 1..n, `rng(a, b)` → a..b, `rng:re_seed(seed)`. It is
  saved with the game state, so keep it in `storage`, not in a local.
- `pairs()` / `next()` iterate in insertion order (first 1024 integer keys in order 1..1024).
  `loadfile`, `dofile`, `coroutine`, `io`, `os` are unavailable; `load()` refuses binary chunks.
- `print()` goes to stdout only; use `log()` (log file) or `game.print()` (chat). Use `game.tick`,
  never wall-clock time, for game logic.

## Logging and debugging

```lua
log("value = " .. tostring(x))            -- goes to factorio-current.log
log(serpent.block(storage))               -- pretty-print a table (not LuaObjects)
game.print({"", "built: ", tostring(storage.built)})
local ok, err = pcall(function() return inv.insert{name = "iron-plate", count = 1} end)
if not ok then log("ERR " .. tostring(err)) end
```

`pcall` around risky calls (a missing inventory, a wrapper field that does not exist) turns an
engine error into a value you can log. `log()` also accepts `LocalisedString` tables.
`scripts/factorio_test.py scan-log FILE` parses a log for errors and `[TEST]` lines without
launching the game.

## Code that runs every tick — performance

- Prefer a data-stage solution (prototype property, locale string) when the result is static: it
  costs nothing per tick and cannot desync.
- Use `script.on_nth_tick(60, handler)` (or `{60, 600}`) instead of `on_tick`; stop with
  `script.on_nth_tick(60, nil)` when done. Use event filters instead of an `if` in a hot handler.
- Never scan the world every tick: `find_entities_filtered` over a large area, `find_entities()`, or
  iterating `surface.get_chunks()` is O(entities). Keep an explicit registry in `storage` (filled
  from build/die events) and touch that instead; bound the work per tick (process a slice of a queue).
- Prune dead references so registries do not grow; use `count_entities_filtered` or
  `find_entities_filtered{limit = …}` when a count or a sample is enough.

## Save/load rules in one list

Only `storage` survives a save (locals and upvalues do not — rebuild local caches in `on_load`);
no functions in `storage`; LuaObject references may become invalid — check `.valid`; in `on_load`
there is no `game`, `storage` is read-only and only the three uses above are allowed; `on_init`
runs once per save, so guard `on_configuration_changed` for fields older saves lack; registrations
(events, remote interfaces, commands, metatables) live at the top level of `control.lua` so they
are identical on every load, including a multiplayer join.

## Tests in the game

`scripts/factorio_test.py run-tests MOD_DIR [--ticks N]` creates a fresh map (`--create`, so
`on_init` runs), then loads it with `--benchmark --benchmark-ticks N` (`on_load` runs, then tick
handlers). It passes only when both launches exit 0, nothing is logged as an error, no test failed
and **at least one** test reported. Report from Lua:

```lua
local function check(name, ok, detail)
  if ok then log("[TEST] PASS " .. name)
  else log("[TEST] FAIL " .. name .. ": " .. tostring(detail or "condition is false")) end
end

script.on_init(function()
  storage.ticks = 0
  check("on_init runs and storage is writable", storage.ticks == 0)
end)

script.on_nth_tick(5, function()
  storage.ticks = storage.ticks + 1
  if storage.ticks == 1 then
    storage.chest = game.surfaces[1].create_entity{name = "iron-chest", position = {x = 0, y = 0}}
    check("create_entity returns a valid entity", storage.chest ~= nil and storage.chest.valid)
  elseif storage.ticks == 2 then
    check("stored entity is still valid next tick", storage.chest ~= nil and storage.chest.valid)
    local n = storage.chest.get_inventory(defines.inventory.chest).insert{name = "iron-plate", count = 1}
    check("inventory insert", n == 1, n)
    script.on_nth_tick(5, nil)        -- stop when the work is done
  end
end)
```

Keep the tick budget in mind: default `--ticks 60`; a test waiting for tick 120 needs `--ticks 120`.
Flags, failure classification and evidence levels are in `testing.md`; a working example is `examples/selftest-mod/control.lua`.

Related files: `data-stage.md`, `gui.md`, `rendering.md`, `circuit-network.md`, `trains.md`, `locale.md`, `pitfalls.md`, `testing.md`, `api-lookup.md`.
