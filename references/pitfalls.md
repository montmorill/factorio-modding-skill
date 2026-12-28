# Pitfalls — traps that actually bite in Factorio 2.1 modding

Scope: Factorio 2.1.28, base game (Space Age / elevated-rails modules are out of scope; see the last section).
How to use this file:
1. Read the section for the area you are about to touch **before** writing code; every row is Symptom → Cause → Fix.
2. Tags: `[2.1.28]` = observed on the installed 2.1.28 game (errors quoted verbatim); `[API]` = confirmed in the official 2.1.28 API JSON with `scripts/lookup.py`; `[game]` = in-game/headless test on 2.1.19–2.1.20 (Marcel1853 reference); `[docs]` = official auxiliary docs or changelog; `(unverified)` = none of these.
3. If a row disagrees with the API, the API wins — re-check with `python scripts/lookup.py <Symbol> --member <name>`.

## Lua and lifecycle

| Symptom | Cause | Fix |
|---|---|---|
| `global.foo` is nil, old code "works" in 1.1 | 2.0 renamed the save-persisted table `global` → `storage` | use `storage.foo`; the data stage has neither `[docs]` |
| Error when saving: function in `storage` | `storage` holds nil/string/number/boolean, tables, LuaObject references — no functions | store a name/flag, look the function up by name at runtime `[docs]` |
| Method on a stored table is gone after load | only metatables registered with `script.register_metatable` survive; declared argument order is `(name, metatable)` (the JSON lists them alphabetically) | register at the top of control.lua (not inside handlers/`remote.call`), or re-set it in `on_load` `[API]` |
| `LuaEntity API call when LuaEntity was invalid` / `LuaEntity doesn't contain key X.` | stored LuaObjects are allowed in `storage` but do not keep the entity alive; a removed entity makes the handle invalid and every access errors | check `e.valid` before every use, keep `unit_number` as backup `[docs][game]` |
| Stored reference dies after a migration or `destroy`+recreate | changing an entity's prototype type gives it a new `unit_number` | re-acquire references after type/name changes `[docs]` |
| A local variable is nil in a handler after load | only `storage` is serialised; plain locals/upvalues are reset | keep state in `storage`, treat locals as rebuildable caches filled in `on_load` `[docs]` |
| `Require can't be used outside of control.lua parsing` | `require` inside a function / event handler / `remote.call` / console | put every `require` at the top of the file; paths are mod-relative, `..`/`.` disabled, `__mod__.file` for other mods, `util` lives in core `lualib` `[docs]` |
| `table.deepcopy` is nil in control.lua | it only exists in the data stage (base's `data.lua` does `require "util"`) | `local util = require("util")` then `util.table.deepcopy(t)` `[docs]` |
| `math.random` values move whenever the core game or another mod rolls, and `math.randomseed()` has no effect | deterministic, seeded from the map seed, stream shared by core and all mods | `game.create_random_generator(seed?)` → `LuaRandomGenerator` for an own stream `[API][docs]` |
| Second tick handler never runs | a second `script.on_nth_tick(n, f)` with the same `n` replaces the first; same for `script.on_event`: one handler per event, even with different filters | one handler per `n`/event that dispatches; unregister with `script.on_nth_tick(n, nil)` `[API]` |
| A conditional handler or a tick loop is dead after loading a save (joining clients desync) | handlers registered in `on_init`, `on_configuration_changed` or other handlers are not restored; only control.lua top-level runs again on every load | re-register in `on_load` from a flag in `storage` `[docs][game]` |
| `on_load` touches `game` or writes `storage` → error / desync | `on_load` runs on every load including clients joining a multiplayer game; `game` is unavailable, `storage` is read-only | only: re-set unregistered metatables, re-register conditional handlers, create locals from `storage` `[docs][API]` |
| A scenario `remote.call`s a mod before its data exists | the scenario `on_init` runs before the mods' `on_init`, and a mod's `storage` is created in its own `on_init` | do scenario setup on the first tick and re-register in `on_load`; the mod creates missing tables defensively `[game][docs]` |
| Table key built as `x .. ":" .. y` misses rows | Factorio's Lua prints `-0` as `"-0"` | round/normalise coordinates and add `0` before building string keys `[game]` |
| `on_entity_settings_pasted` never fires for a script copy | `LuaEntity.copy_settings()` does not raise the event | make the copy logic a normal function and call it yourself `[game]` |
| `event.new_state` / `event.player_index` nil | events have different payloads; `on_train_changed_state` carries only `old_state`, `on_entity_died` has no `player_index` | look up the event with `lookup.py <event>`; new train state is `event.train.state` `[API]` |
| `game.paused`, `game.ticks_per_second`, `player.online` are nil | removed / never existed | `game.tick_paused`, `player.connected`; 60 ticks = 1 s at game speed 1 `[API]` |
| `defines.comparator`, `defines.quality`, `defines.circuit_connector`, `defines.train_state.path_lost` | no such defines | comparators are `ComparatorString` literals (`=`, `>`, `<`, `≥`, `≤`, `≠` …), quality is a plain string, check names with `lookup.py --grep` `[API]` |
| `Settings can only be changed by the owning player or the mod that made the setting` | a mod may only change its own settings | write only your settings; the data stage sees `settings.startup` only `[API][game]` |
| `entity.active = false` or `entity.minable = false` does nothing / errors | both are read-only on `LuaEntity` in 2.1 | `entity.disabled_by_script = true`, `entity.minable_flag = false` `[API]` |
| `evaluate_expression` throws or returns `nan`/`inf` | user text; suffix `"16k"` needs `{k = 1000}`; variables must be a table (an explicit `nil` fails silently in `pcall`) | call in `pcall`, reject non-finite results `[game]` |
| `obj:method()` fails on some LuaObjects | Factorio's own examples call methods with a dot | call methods with a dot everywhere: `train.get_schedule()`, `schedule.go_to_station(1)` `[game]` |
| Forgetting to look up `defines.*` before writing | 1.1/2.0 memory is older than the game | `lookup.py defines --brief`, `lookup.py --grep <part>` `[API]` |
| A tick handler for `n = 600` runs on the very first tick | at tick 0 the game triggers all registered nth-tick handlers regardless of `n` | do not assume the first call is `n` ticks after registration; guard with a counter or `game.tick` `[API]` |
| `event.force` used as the force of the dying entity | in `on_entity_died`, `force` is the force that did the killing | use `event.entity.force` for the victim `[API]` |
| `LuaEntity doesn't contain key X` on an entity that is not the right type | a member documented on `LuaEntity` can be restricted to certain prototype subclasses (`subclasses` list in the lookup output) | check `subclasses` with `lookup.py LuaEntity --member X` before calling; LuaObjects are not plain tables with nil for unknown fields `[API]` |
| Positional arguments land in the wrong slot | the API JSON lists members and parameters alphabetically; the documented position is the `order` field (lookup output keeps the JSON order — read the `order` numbers) | e.g. `script.on_nth_tick(tick, handler)` (tick order 0), `script.register_metatable(name, metatable)`, `schedule.add_wait_condition(record_position, condition_index, type)` `[docs]` |
| A teammate cannot join / desyncs after one player edited a mod file by hand | the game compares mod checksums at connect time; any byte counts | ship changes as a version bump to every player, never as a local edit `[wiki]` |
| `Undefined field 'player'` (LuaLS + FMTK types) on `game.forces.player` | `game.forces` is a `LuaCustomTable` keyed by name or index; the type library does not model dot access | use bracket indexing: `game.forces["player"]`, `game.forces["enemy"]` `[2.1.28][API]` |

## Data stage (prototypes, settings, dependencies)

| Symptom | Cause | Fix |
|---|---|---|
| Load error "In RecipePrototype, `category` and `additional_categories` got merged into `categories` table" | 2.1 merged the two fields | `categories = {"crafting"}` (array, defaults to `{"crafting"}`) `[2.1.28][API]` |
| Fluid ingredient in a `"crafting"` recipe → load error | crafting category cannot take fluids | use `"crafting-with-fluid"` or an own category `[game]` |
| `Value must be a dictionary` on a recipe ingredient | 1.x tuple `{"iron-plate", 2}` | `{type = "item", name = "iron-plate", amount = 2}`; technology `unit.ingredients` still use the short form `[game]` |
| Load error on a recipe product with `probability = 0.3` | 2.1 renamed the field | `independent_probability = 0.3`; add `ignored_by_productivity = 1` to a catalyst that must come back `[game][API]` |
| `Unknown mod setting type` | `setting_type = "runtime"` does not exist | `"startup"`, `"runtime-global"` or `"runtime-per-user"`; settings prototypes cannot be changed in the data stage `[2.1.28][game]` |
| Load error `Invalid array of prototypes: {}` | empty placeholder `data:extend({})` is rejected (2.1.20+) | only call `data:extend` with a non-empty list; leave an empty file as a comment `[2.1.28][game]` |
| A misspelt property does nothing, game still exits 0 | engine logs only `Warning PrototypeLoader.cpp:…: Value ROOT.item.<name>.<prop> was not used.` | run `test.py check-data` (always passes `--check-unused-prototype-data`, treats that Warning as an error) and fix the name `[2.1.28][API]` |
| `ItemPrototype::fuel_category was removed` / `LuaItemPrototype doesn't contain key fuel_category` | 2.1 replaced the singular field with an array | prototype `fuel_categories = {"chemical"}`; `LuaItemPrototype.fuel_categories` is an array; `LuaBurner.fuel_categories` is a dictionary `name → true`; fuel level from `get_fuel_inventory()` + `stack.count / stack.prototype.stack_size` `[API][game]` |
| Another mod's `data-updates.lua` never saw your prototype | all mods run `data.lua`, then all `data-updates.lua`, then all `data-final-fixes.lua` (rounds, not per-mod chains) | define new prototypes in `data.lua`; to patch another mod declare it as dependency so your updates run after it `[docs]` |
| Load order flips when mods are added | order = dependency depth first, then alphabetical internal name | a real `dependencies` entry, never rely on name order `[docs]` |
| Optional / recommended dependency misbehaves | prefixes differ: none = required, `?` = optional, `+` = recommended (new in 2.1), `(?)` = hidden optional, `~` = does not affect load order, `!` = incompatible; an optional dependency with a version disables the mod if the present version does not fit | write `"? other-mod >= 1.2.0"` etc. `[docs]` |
| Mod not listed / not loading on 2.1 | `info.json` still says `"factorio_version": "2.0"` (one major version only) | `"2.1"`; two releases for two versions `[docs]` |
| `Directory name of mod … doesn't match` | folder must be `<name>` or `<name>_<version>` | name the folder `<name>` without version `[game]` |
| Complex prototype (machine, chest, turret …) fails with a missing required property | many required fields per type | `table.deepcopy(data.raw[type][vanilla_name])`, change name/values, add the matching item `[game]` |
| Mining a deep-copied entity gives the vanilla item / the upgrade planner turns it into the vanilla next tier | `table.deepcopy` of a vanilla prototype keeps its vanilla links: `minable.result` (e.g. `stone-furnace`) and `next_upgrade` (e.g. `steel-furnace`) | set `minable.result = "<your-name>"` (or `minable.results`) and `next_upgrade = nil` `[2.1.28]` |
| `prototypes.entity[name].minable` errors with `LuaEntityPrototype doesn't contain key minable` | `minable` is data-stage only; the runtime view is `mineable_properties` (`.products`, `.mining_time`) plus `.next_upgrade` | assert on `prototypes.entity[name].mineable_properties.products` in control.lua `[2.1.28]` |
| `next_upgrade` rejected: `must have the same bounding box` | upgrade target differs in size | same footprint only `[game]` |
| `data` / data-stage locals are nil in control.lua | the per-stage Lua state is discarded; prototypes are frozen | read runtime views via `prototypes.*`; persistent state in `storage` `[docs]` |
| Icons wrong or invisible, yet `check-data` passed | `icon` / `icons` need a matching `icon_size` (default 64); `--dump-data` never loads sprite files | make `icon_size` match the PNG, verify in game or with a graphics-loading run `[docs][game]` |
| Old `hr_version` key in graphics | removed in 2.0 (graphics are always HD) | drop it `[docs]` |
| Alternative recipe shows the product's name ("Steel with coke" shows "Steel") | a recipe with one product is named after the product | set `localised_name = {"recipe-name.<name>"}` and add `[recipe-name]` in locale `[game]` |
| Technology `foo-1` shows `Unknown key` | the locale lookup strips a trailing `-<number>` | define `technology-name.foo` or set `localised_name` per tier `[game]` |
| `{"x", 42}` → `Value must be a string` | LocalisedString parameters must be strings (tables allowed) | `tostring(42)` `[wiki]` |
| `__self` in code | removed in 2.0 | a normal local table `[docs]` |
| Hard-coded pixel rectangles for a vanilla sprite break with overhaul mods | the other mod replaced/resized the sheet | reference vanilla graphics by path + tint, or ship your own sprite `(unverified; Jaer985 report)` |
| A technology shows as Unavailable / "Researched by Craft" with no trigger | its `category` matches no existing lab (`lab.research_category`) | align `technology.category` with an available lab's `research_category`, or edit the lab `[docs; Jaer985]` |
| Log: `Prerequisite technology X does not exist` | another mod removed or renamed the technology | in `data-final-fixes.lua` drop prerequisites that are not in `data.raw.technology` `[docs; Jaer985]` |
| Recipe missing from the crafting menu or load error after another mod's change | ingredient references an item that no longer exists | validate `ingredients` against `data.raw.item` / `data.raw.fluid` in `data-final-fixes.lua` `[docs; Jaer985]` |
| Autoplace / map-gen control with a hyphen misbehaves in noise expressions | `-` is minus in noise expressions | use underscores in names that appear inside expressions (`my_ore`), hyphens only in plain table keys `[game]` |
| Wanting a new prototype *type* | types are engine-level; mods can only add named entries to existing types | build on an existing type (item, recipe, entity subtype …) `[docs]` |
| Graphics/sound paths point at folders that do not exist | examples copied from another mod | point at `__base__/...` files, copy `graphics_set` via `table.deepcopy` from a vanilla prototype, or put own files in the mod's `graphics/` and `sound/` `[game]` |
| `create_entities_from_blueprint_string` nil in a normal game | that function only exists in simulations | in game: `game.create_inventory(1)` → `set_stack{name = "blueprint"}` → `import_stack(text)` → `build_blueprint{...}` → `revive{raise_revive = true}` on every ghost; or convert the blueprint to a Lua table and `create_entity` `[game]` |
| A blueprint converted to Lua loses its wires | the `wires` list is not represented | keep the wire list and re-connect (`get_wire_connector(...).connect_to(...)`), wires raise no event `[game]` |
| A tiled grid of blueprint blocks reports many "failures" at the borders | pieces shared with the neighbouring block already exist | count duplicate/shared pieces separately instead of as errors `[game]` |
| Need to heat a fluid other than water | — | no script: copy the heat exchanger (`boiler`), set `fluid_box.filter` and `output_fluid_box.filter` to the same fluid and `target_temperature`; raise the fluid's `max_temperature`; a recipe ingredient with `minimum_temperature` then demands the hot fluid `[game]` |
| Load error: `source_inventory_size can't be larger than 1` on a furnace prototype | furnaces have a single input slot | leave `source_inventory_size` at 1 (or omit it); `result_inventory_size` may be larger `[2.1.28]` |
| `Entity is not assembling-machine.` from `entity.set_recipe("...")` | `set_recipe`/`get_recipe` are for assembling machines; a furnace picks the recipe from what is in its input (auto-smelt) | do not set a recipe on furnaces; insert fuel + ingredients and let it smelt `[2.1.28]` |
| Furnace refuses an ingredient: `inventory.insert{...}` returns 0, `can_insert` is false | the furnace input slot only accepts items of recipes that were `enabled = true` in the prototype; a smelting recipe unlocked at runtime (`technologies[...].researched = true`, `force.recipes[...].enabled = true`, `research_all_technologies()`, a finished `on_research_finished`) stayed rejected in headless 2.1.28 test worlds | keep smelting recipes `enabled = true` and let the technology unlock the machine recipe instead; check with `can_insert` `[2.1.28]` (headless test worlds) |
| A furnace always makes stone bricks and never smelts my new recipe that also uses `stone` | two smelting recipes share one ingredient; the furnace picks the recipe from its input automatically and script cannot choose (`set_recipe` is assembling-machines only), vanilla stone bricks win | give each smelting recipe its own ingredient item — make the first step a crafting recipe, a mined resource, or use a different input; prove it with a `--benchmark` probe that checks the furnace output `[2.1.28]` |

## GUI

| Symptom | Cause | Fix |
|---|---|---|
| `Expected Table or Flow or VerticalFlow or TabbedPane style type but was Frame` | `frame.style.vertical_spacing = …`; spacing exists only on flow/table/tabbed-pane styles | put a flow (or table) inside the frame and set spacing there `[game][API]` |
| `on_gui_switched_tab` handler never runs | that event does not exist | `on_gui_selected_tab_changed`; checkbox → `on_gui_checked_state_changed`; switch → `on_gui_switch_state_changed`; dropdown/list → `on_gui_selection_state_changed`; choose-elem-button → `on_gui_elem_changed` `[2.1.28][API]` |
| Label text inside a button turns dark on hover | the label inherits the hovered font colour of its parent button | set `hovered_font_color` on the label's own style (`LuaStyle` is the runtime style class — there is no separate label-style class; writable in 2.1.28); `parent_hovered_font_color` exists only in prototype GUI style specs, not on runtime `LuaStyle` in 2.1.28 `(unverified in game)` |
| Opening a window twice / flicker on refresh | assigning `player.opened = entity` while that same entity is already open closes and reopens it; writing `player.opened` raises `on_gui_opened` | assign only when `player.opened ~= entity` `[API][game]` |
| Crash after a mod update when an old window is open | the GUI tree from the previous version lacks elements the new code expects | store a GUI version in `storage`/tags; close instead of refresh on mismatch `[game]` |
| Your panel overlaps the circuit panel | right-hand side of a wired entity's window is taken by the circuit panel; its collapsed state cannot be set by a mod | attach your panel on the left `[game]` |
| Q (pipette) on your own sprite-buttons does nothing | the game skips sprite-buttons and locked choose-elem-buttons | custom-input with `linked_game_control = "pipette"` + `player.pipette(id, quality, allow_ghost)` (positional args, not a table); unlocked choose-elem-buttons are handled by the game (`on_gui_elem_changed`) — do not double-handle `[API][game]` |
| Tooltip hard-codes "Q" | the player may rebind it | locale string `__CONTROL__pipette__` `[game]` |
| Own entity GUI does not open from remote view | only train stops open from any distance | custom-input with `linked_game_control = "open-gui"` `[game][API]` |
| GUI code "passed" headless but is broken in game | headless has no player, `player.gui.*` never executes | list GUI as "needs in-game check" `[docs]` |
| `on_gui_closed` not raised when the player disconnects or dies | the event is only raised while the player controller is valid | do cleanup from other signals too; do not open another GUI inside `on_gui_closed` (it gets force-closed) `[API]` |
| Clicks on a mod window in a "Tips and tricks" scene do nothing | tip scenes do not deliver input to mod GUI | run the action through `remote.call` and open the window; fill visible widgets directly through `player.gui` tags (also raises no event) `[game]` |
| A window stays on screen after `element.parent.destroy()` in a click handler | the clicked button's parent is the inner flow, not the frame | destroy the top-level element (`element.parent.parent` for frame -> flow -> button) or keep a frame reference; assert with `player.gui.screen["my-window"] == nil` `[2.1.28]` |

## Trains and rail (details and code in `trains.md`)

| Symptom | Cause | Fix |
|---|---|---|
| Group membership / interrupts vanish after a script edits a schedule | assigning `train.schedule = {...}` replaces the simplified schedule (no groups, no interrupts) | `train.get_schedule()` + `LuaSchedule` methods; temporary stop via `schedule.add_record{..., temporary = true, index = {schedule_index = n}}` `[API][game]` |
| Train drives to the "wrong" stop of several with the same name | a record is only a name, not tied to a force/team | waypoint record (`rail = stop.connected_rail`, `rail_direction = stop.connected_rail_direction`) and compare `stop.force_index` with `train.front_stock.force_index` on arrival `[game]` |
| Train limit not applied to waypoint trips | `stop.trains_count` counts the train only on arrival | count trains in transit yourself and release on abort/rebuild `[game]` |
| Train leaves too early / conditions OR-combine | conditions are DNF: `and` chains, `compare_type = "or"` opens a new OR group | build the groups on purpose; for multi-stop schedules use `item_count`/`fluid_count` with `comparator = "=", constant = 0` per cargo instead of `empty` `[game]` |
| UPS drops when dispatching trains | `go_to_station` triggers the game's path search (measured 5–15 ms per call at 384 trains / 880 stops) | a few trains per heartbeat; cache reachability; `request_train_path` with `steps_limit`, type `"all-goals-accessible"` for many goals `[game][API]` |
| `LuaSurface.get_trains` / `LuaForce.get_trains` / `game.get_train_by_id` nil | moved in 2.0 | `game.train_manager.get_trains{...}`, `get_train_stops{...}`, `get_train_by_id(id)` `[API]` |
| `{[defines.train_state.path_lost] = true}` → `table index is nil` | no `path_lost` in 2.1 | states: `on_the_path, no_schedule, no_path, arrive_signal, arrive_station, manual_control_stop, manual_control, destination_full, wait_signal, wait_station` `[API][game]` |
| Deliveries hang after a "no path" event | a train can go `wait_station` → `no_path` directly; returning early on `no_path` skips the departure | handle the departure (`old_state == wait_station`) before warning `[game]` |
| Script-built train never starts | rolling stock created by script sits in manual mode | `train.manual_mode = false` (the API says `schedule.go_to_station` also switches to automatic) `[game][API]` |
| Stops, inserters and wagons off by one tile | rails live on odd coordinates; built relative to an even origin | build on odd coordinates; blueprint shifts by even amounts only `[game]` |
| Signal snaps somewhere else | signal created before its rail | build all rails first, then signals and stops; test `#signal.get_connected_rails() == 0` `[game]` |
| Two trains 7 tiles apart became one; old `LuaTrain` invalid | rolling stock auto-connects | create every part with `auto_connect = false`, couple with `connect_rolling_stock(defines.rail_direction.front)`, assert `#train.carriages` `[game][API]` |
| A wrongly placed wagon tears a foreign train apart and leaves it in manual mode | destroying a coupled wagon splits the train | never create rolling stock without `auto_connect = false` `[game]` |
| Wagon placed at the computed spot does not couple | on horizontal rails a placed wagon shifts up to 2 tiles | position each part relative to the actual position of the previous one `[game]` |
| `create_entity` returns nil for a wagon without an error | position lies under an elevated rail (DLC module) | try the next position and count failed attempts `[game]` |
| A signal on a switch is "not measurable" | `get_connected_rails()` gives the rail behind the signal — there it is the segment entrance, not the exit | test both `get_rail_segment_signal(dir, true)` and `(dir, false)` `[game][API]` |
| Short blocks merged, then one direction has too few signals | thinning in arbitrary order | walk from the start of each signal row in travel direction, never remove exits `[game]` |
| Chain signals only checked at switches | rail crossings also need chain signals | `#rail.get_rail_segment_overlaps() > 0` marks a crossing `[game][API]` |
| A chain signal lets a train into a blocked dead end | if the destination is reachable without crossing another signal, the exit signals are not considered | put a plain rail signal at the hard stop/final boundary `[wiki]` |
| Signal or stop placed at rails ends is off | computed coordinates | signal at `rail_end.out_signal_location`; stop 2 tiles to the right of its rail with `direction` = travel direction; take the rail from `stop.connected_rail` `[API][game]` |
| `move_forward(straight)` says no though a track follows | a straight rail followed by a curve reports `left`/`right` | test straight, left and right; build with `rail_end.get_rail_extensions("rail")` `[game][API]` |
| Wagon filter not applied | `set_filter` returns false when the slot is occupied | `sort_and_merge()` first, then `set_filter`; `set_bar(n)`; leave wagons where `is_filtered()` or `get_bar() <= #inv` `[game][API]` |
| A player manually loading a waiting train goes unnoticed | there is no event for that | rare heartbeat with a budget; `train.get_contents()` per train is expensive `[game]` |
| Old 1.1 code reads `train.get_contents()` as a `name -> count` map | 2.x returns an array of `{name, count, quality}` | iterate the array; `get_fluid_contents()` is a `fluid name -> amount` dictionary `[API]` |
| Renaming a stop does not update schedules | only "rename all" rewrites schedules when it is the last stop with that name | rename the station name on every stop (`stop.backer_name`) or edit schedules explicitly `[docs]` |
| A schedule search is expensive although no train needs to move | pathfinding runs even for trains parked far away | check reachability with `request_train_path` (returns `steps_count`) before calling `go_to_station` `[API][game]` |

## Fluids, entities, circuits, building by script

| Symptom | Cause | Fix |
|---|---|---|
| `LuaEntity doesn't contain key fluidbox` | `fluidbox` / `LuaFluidBox` were removed in 2.0 | `get_fluid(index)`, `set_fluid(index, fluid)`, `extract_fluid{name, amount, ...}`, `get_fluid_contents()`; pipe ports via `get_fluid_box_pipe_connections(index)` (`target_position`), neighbours via `get_fluid_box_neighbours(index)` `[API][game]` |
| `remove_fluid{name, amount}` misbehaves | in 2.1 `remove_fluid(index, amount)` returns `Fluid?`; the old behaviour is `extract_fluid`; `set_fluid` now needs both arguments and returns `FluidAmount` | port 2.0 calls to `extract_fluid` / new signatures `[docs][API]` |
| Tank, pump or pipe lands next to its port | entities snap differently by size; computed positions miss | align to the actual predecessor (`entity.position`, `PipeConnection.target_position`) and check for rail with `find_entities_filtered` `[game]` |
| Inserter ignores `pickup_position`/`drop_position` | only honoured when the prototype allows custom vectors; bulk inserters silently ignore it | `direction` = the side the inserter picks **from** `[game]` |
| Inserter in a mixed chest only moves one item kind | an inserter picks one item type per source | one chest/inserter per item `[game]` |
| `connect_to` returns false, network reads nil | wire distance `circuit_wire_max_distance` (default 9) exceeded; no prototype value = distance 0 | check the boolean return, add a pole; assert `get_circuit_network(...)` non-nil, not just that a connector exists `[game][docs]` |
| Wires not there / wrong pairing after script build | wire changes raise no event | `a.get_wire_connector(defines.wire_connector_id.circuit_green, true).connect_to(b.get_wire_connector(..., true))`; combinator ports `combinator_input_green` / `combinator_output_green`, poles `pole_copper`; re-verify periodically `[API][game]` |
| Poles built by script are not connected | copper wire does not auto-connect for script-created poles | connect `pole_copper` connectors explicitly `[game][API]` |
| `create_entity{..., raise_built = true}` returns nil | another mod removes the entity in the build event | create without `raise_built`, then `script.raise_script_built{entity = e}` `[game]` |
| Other mods see a combinator/stop with no wires | it was created with `raise_built = true` and wired afterwards | create → wire → `raise_script_built` `[game]` |
| `Can't specify non zero request with non trivial item filter condition` | constant combinator entry with `min ≠ 0` lacks quality/comparator | `{value = {type = "virtual", name = …, quality = "normal", comparator = "="}, min = n}` `[game]` |
| Infinity chest is empty right after `create_entity` | it fills over several ticks | check after ~100 ticks; infinity pipe: `set_infinity_pipe_filter{name, percentage, mode = "at-least"/"exactly"}` `[game]` |
| `game.write_file`, `game.table_to_json`, `game.recipe_prototypes` nil | removed / moved | `helpers.write_file(name, data)`, `helpers.table_to_json(t)`, `prototypes.recipe / .entity / .item / .technology` `[API]` |
| `game.map_gen_presets` nil at runtime | not a runtime member | read live settings: `settings.startup["…"].value` `[API]` |

## Rendering and graphics

| Symptom | Cause | Fix |
|---|---|---|
| In-world text shows in the wrong language / always English | `player.locale` is `"en"` during `on_player_created` and not settled at scenario tick 1 | `rendering.draw_text{ text = {"my-key"}, … }` (LocalisedString); display-panel text is plain text `[API][game]` |
| A render object vanishes | its target entity was destroyed or changed surface | recreate it (class doc: the object is destroyed with its target) `[API]` |
| Rendering code cannot be verified headless | nothing is drawn without a display | mark as needs in-game check `[docs]` |
| `Idle animation must have the same frame count as animation.` | an `idle_animation` reusing the animation sheet with different `frame_count`/`line_length` | make both match; a different idle needs its own sheet `[game; Jaer985, not re-checked]` |
| `Animation speed has to be greater than 0.` | `animation_speed = 0` to freeze an idle | tiny positive value `[game; Jaer985, not re-checked]` |
| Sprite not centred / wrong scale | art bias inside the frame box | measure the solid region, derive scale from tile width, check on screen `[game; Jaer985]` |
| AI-generated sprite sheets look inconsistent | image models cannot keep direction, shadow, scale and frames | tinted vanilla sprites, Blender render, or user art `[docs]` |
| Icon or sprite problem passes `check-data` | `--dump-data` does not read sprite files | verify in game (missing file, out-of-range rectangle, wrong `icon_size` are data-stage-invisible) `[docs]` |

## Testing and evidence

| Symptom | Cause | Fix |
|---|---|---|
| Mod is broken but Factorio exited 0 | unknown prototype properties are only Warnings; some load errors print on the console only | always let `test.py check-data` scan log + console (it fails on `was not used` unless `--allow-unused`) `[2.1.28]` |
| "All tests passed" although nothing ran | a run without a `[TEST] PASS`/`FAIL` line from `log()` is not a pass | `run-tests` fails when no `[TEST]` line was reported; assert behaviour, not "no error" `[docs]` |
| Test state missing in the run phase | `--create` and `--benchmark` are two launches: `on_init` runs in the first, `on_load` in the second | keep state in `storage` (locals do not survive); the two launches exercise save → load `[docs]` |
| Fix works until the save is reloaded | conditional handlers / tick loops are not restored | test fresh map **and** loaded map; re-register in `on_load` `[docs][game]` |
| Test "result" taken from an old log or memory | stale evidence | report only from the output of this run `[docs]` |
| Player's `mods/` or `saves/` changed by a test | test ran against the real installation | use the sandbox (`test.py` creates its own `write-data`, `mods/`, `mod-list.json`); verify the user's folders are untouched `[docs]` |
| Probe mod runs before the mod under test | alphabetical order | `"dependencies": ["<mod-name>"]` in the probe's `info.json` `[docs]` |
| Probe cannot read the mod's internals | every mod has its own module namespace; `package.loaded` is per mod | recompute facts from `data.raw` / `prototypes.*` `[docs]` |
| Log "Warning" count polluted | probe output written with `helpers.warn` | `log("[TEST-INFO] …")` with your own tag `[docs]` |
| A green run proves nothing | no baseline | reproduce the failure first (A/B), then fix and re-run `[docs]` |
| The shipped zip carries a bug the source no longer has | a fix landed after packing | gate the packaged bytes (extract the zip and test that) `[game; Jaer985]` |
| "Works on my version" | gated on a different game version than the player runs | read the installed version (`scripts/env.py`), re-run after a game update `[docs]` |
| Claim of "works" from static checks | `lint.py` is only a lint; `lookup.py` is only the contract | claim "verified" only after `check-data` + `run-tests` passed on this install (evidence levels in `testing.md`) `[docs]` |
| A test that should take seconds fails | 60 ticks = 1 s of game time | raise `--ticks` (e.g. 600 = 10 s) `[docs]` |
| A `pcall` swallows a real bug | blanket error catching | let errors surface; classify probe/harness failure vs mod failure; fix the probe first `[docs]` |
| Headless "verified" GUI, icons, multiplayer | headless cannot check GUI, sprite files, desyncs, rendering | list them explicitly as "needs in-game check" `[docs]` |
| A parser reports zero matches while the log visibly contains them | parser/harness bug, not a game fact | call it a probe failure, fix the parser, test it against saved output `[docs]` |
| Duplicate, missing or stale test results accepted | a pass needs exactly one explicit terminal result per scenario of this run | treat timeouts, missing/duplicate/stale results and conflicting errors as failures `[docs]` |
| A fixture that grants research or items is reported as "the feature works" | a seeded shortcut bypasses part of the path | record each shortcut and what it bypasses; granted prerequisites prove the downstream seam only, not reachability `[docs]` |
| A patched copy of a dependency used as acceptance evidence | a diagnostic patch is not compatibility with the original | label such runs diagnostic only; the acceptance run uses the unmodified input `[docs]` |
| Probe/test mod code left in the release zip | probe lived in the mod tree | keep the probe as its own mod outside the shipped folder; verify the zip contains no probe files `[docs]` |
| Different results between runs on "the same" setup | inputs not recorded | record engine version, enabled mods + versions, startup settings, seed and mod content hashes with the result `[docs]` |

## Console, RCON, debugging

| Symptom | Cause | Fix |
|---|---|---|
| Lua typed in the console appears as chat | consoles need a prefix | `/c <lua>` for one command, `/sc <lua>` for multiple lines `[game]` |
| First RCON/console command returns `Using Lua console commands will disable achievements. Please repeat the command to proceed.` | confirmation | send the same command twice `[game]` |
| `print()` output is not in the log / not returned over RCON | `print` goes to stdout only | `log(...)` for the log file; `helpers.write_file(name, data)` + `helpers.table_to_json(t)` → `<write-data>/script-output/<name>`; `localised_print` to stdout without the log `[docs][game]` |
| `energy_usage` numbers look 60× off | machine energy usage is J/tick (1 MW = 16666.67) | `[game]` |
| Mod's own helper functions missing in console | a mod's tables/functions are not global | assert on `prototypes.*`, `settings`, entities in your own test code `[game]` |
| `os`, `io`, `coroutine`, `loadfile`, `dofile` unavailable; `debug` limited | removed for determinism | `debug.getinfo`, `debug.traceback` only; `serpent` global prints tables (not LuaObjects); `pairs` order is deterministic (insertion order; 1–1024 ascending) `[docs]` |
| `table_size(t)` returns wrong size on a `LuaCustomTable` | special rule | use the `#` length operator on custom tables `[docs]` |
| Dumping a prototype while debugging the data stage | `print()` is not in the log; tables print as addresses | `log(serpent.block(data.raw["item"]["sulfur"]))` — `log()` and the global `serpent` exist in the data stage too `[docs]` |
| "No Factorio installed" claimed without proof | a remembered path was checked | run `python scripts/env.py`; an absence claim needs that command `[docs]` |

## Out of scope / dropped

Space Age-only pitfalls (quality, recycling, spoilage, space platforms, planet-specific content, elevated rail
details) are dropped. One line kept: elevated rails belong to the `elevated-rails` module — when that module is
present, signals need `rail_layer = defines.rail_layer.elevated` in `create_entity` and rolling stock cannot be
placed under an elevated rail.

## Related files

`trains.md`, `testing.md`, `api-lookup.md`.
