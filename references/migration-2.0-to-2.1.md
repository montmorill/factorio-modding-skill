# Migrating a Factorio 2.0 mod to 2.1

Scope: mods written for Factorio **2.0.77** (the last 2.0 release) that should load and run on
**2.1.x** (target 2.1.28, base game). What 2.1 removed, renamed or changed the meaning of, at the
runtime API and the data stage, and how to verify a migration with this skill's tools.

## Declare the new version first

- `info.json` `factorio_version` is a single major version: a mod that says `"2.0"` does not load on
  2.1, and one release cannot declare both. One code base for both versions means **two releases
  with different `info.json` files**.
- New in `info.json` for 2.1: the `+` dependency prefix (recommended, optional, enabled by default;
  2.1.7) and `migrates_from` (take over a removed mod's `storage`, GUI elements, render objects and
  script inventories; 2.1.18).
- 2.1 changelog entries marked `[space-age]` are out of scope for this skill and are not listed.
- The version a script adapts to can be read at runtime: `script.active_mods.base` (control stage),
  `mods.base` (data stage).

## How to read the tables

| Column | Meaning |
|---|---|
| Change | what a 2.0 mod does / has |
| 2.0 / 2.1 | behaviour or name in each version |
| Still works on 2.0? | `yes` = the 2.1 name or replacement also exists in 2.0.77, so one source can use it for both; `no` = version branch or two releases; `—` = not applicable |
| Checked how | `api28` = member present/absent in the 2.1.28 API JSON (`scripts/lookup_api.py … --no-fetch`, contract only); `clog 2.1.x` = line in the installed 2.1.28 `data/changelog.txt`; `local` = checked against the installed 2.1.28 game/data; `src21` = 2.1.21/2.1.23-era source, **not re-checked on 2.1.28** |

Writing to a removed attribute is a hard error ("LuaEntity::active is read only.", "LuaEntity
doesn't contain key fluidbox."). Code can load cleanly and crash on the first line that reaches
the old name, so **grep for the old names**; a test run only reaches the code it exercises.

## Runtime API changes (control.lua, scenarios, tools)

| Change | 2.0 behaviour | 2.1 behaviour | Still works on 2.0? | Checked how |
|---|---|---|---|---|
| `entity.active = false` / `= true` | writable | read-only (hard error on write) → `entity.disabled_by_script = true` | yes | api28, clog 2.1.7 |
| `entity.minable = false` | writable | read-only → `entity.minable_flag = false` | yes | api28, clog 2.1.7 |
| `entity.fluidbox`, class `LuaFluidBox` | indexed box object | both removed; work on `LuaEntity` directly: `get_fluid(i)`, `set_fluid(i, fluid)`, `get_fluid_capacity(i)`, `insert_fluid(fluid)`, `clear_fluid(i)`, `clear_fluids()`, fluid-segment methods (`has_fluid_segment()`, `get_fluid_segment_fluid()`, …) | get/set/get_capacity: yes | api28, clog 2.1.7 |
| `entity.remove_fluid{name, amount}` | table argument; returns the amount removed | the name now means `remove_fluid(index, amount)`; the old behaviour is `extract_fluid{…}` — rename old calls | no | api28, clog 2.1.7 |
| `entity.set_fluid(i)` to empty a box | second argument optional | second argument mandatory (use `clear_fluid`); returns a `FluidAmount` | — | clog 2.1.7 |
| `defines.inventory.furnace_source`, `assembling_machine_input`, `rocket_silo_input` | three constants | removed → `defines.inventory.crafter_input` (same value); like `crafter_output`, `crafter_modules`, `crafter_trash` for output/modules/trash | yes | api28, clog 2.1.7 |
| `player.get_quick_bar_slot(i)` → item prototype | one index | `get_quick_bar_slot(page_index, slot_index)` → `QuickBarSlot` or nil; `set_quick_bar_slot(page, slot, filter)`; new `player.quick_bar_width` | no (branch on version) | api28, clog 2.1.7 |
| `entity.neighbours` | one list | removed → `fluidbox_neighbours`, `underground_belt_neighbour`, `wall_neighbours`, `cliff_neighbours`, `neighbour_connectable_connections`, `belt_neighbours`, `heat_neighbours` | no | api28, clog 2.1.7 |
| `entity.pump_rail_target` | one target | `pump_input_rail_targets`, `pump_output_rail_targets` | no | api28, clog 2.1.7 |
| `entity.mining_progress` | on `LuaEntity` | now declared on `LuaControl`, read/write (still reachable through the entity handle) | — | api28, clog 2.1.7 |
| `entity.display_panel_text = {localised}` | accepted a LocalisedString | string only (read/write `string`) | — | api28, clog 2.1.7 |
| `entity.inserter_spoil_priority` | values contain `_` | values contain `-` | — | clog 2.1.7 |
| `recipe.category`, `recipe.additional_categories` (`LuaRecipe`, `LuaRecipePrototype`) | string + list | removed → `recipe.categories` (array) | no | api28, clog 2.1.7 |
| `LuaRecipePrototype.is_parameter` | boolean | removed → `LuaPrototypeBase.parameter` | yes | api28, src21 |
| `LuaRecipePrototype.show_amount_in_title`, `result_is_always_fresh`, `reset_freshness_on_craft`, `always_show_products`; same two on `LuaRecipe` | readable | removed (freshness lives on product prototypes) | — | api28, clog 2.1.7 |
| `LuaEntityPrototype.fixed_recipe` | string | `LuaRecipePrototype` | — | api28, clog 2.1.7 |
| `LuaEntityPrototype.fluid_usage_per_tick`, `max_power_output`, `pumping_speed` | attributes | removed → methods `get_fluid_usage_per_tick()`, `get_max_power_output()`, `get_pumping_speed()` | — | api28, clog 2.1.7 |
| `LuaEntityPrototype.building_grid_bit_shift` | attribute | removed → `build_grid_size` | — | api28, clog 2.1.21 |
| `LuaEntityPrototype.build_base_evolution_requirement` | attribute | removed | — | api28, clog 2.1.7 |
| `LuaItemPrototype.inventory_size`, `fuel_category`, `tile_filter_slots`, `entity_filter_slots` | attributes | `get_inventory_size()`, `fuel_categories` (2.1.20), the two slot fields removed (dynamic planner filters) | — | api28, clog 2.1.7 / 2.1.20 |
| `LuaFluidBoxPrototype.volume` | attribute | removed → `get_volume()` | — | api28, clog 2.1.7 |
| `game.create_profiler()` | on `game` | `helpers.create_profiler()` | yes | api28, clog 2.1.7 |
| `player.pipette_entity()` | method | removed → `player.pipette()` | yes | api28, clog 2.1.7 |
| `player.spectator` | attribute | removed (it did nothing) | — | api28, clog 2.1.20 |
| `LuaRecord.is_blueprint_preview` | attribute | removed → `is_preview` | yes | api28, clog 2.1.7 |
| `LuaGroup` | one class | replaced by `LuaItemGroup` + `LuaItemSubGroup` (`prototypes.item_group`, `prototypes.item_sub_group`) | no | api28, clog 2.1.15 |
| assembler/furnace control behaviour `include_fuel` | attribute | removed → `read_fuel` | — | api28, clog 2.1.7 |
| logistic container `circuit_exclusive_mode_of_operation`, `defines.control_behavior.logistic_container.exclusive_mode` | one exclusive mode | removed → `set_requests` + `read_contents` (both usable at once) | — | clog 2.1.7 |
| display panel control behaviour `get_message`, `set_message`, `messages` | single message | removed → `add_record`, `get_record`, `set_record`, `remove_record`, `move_record`, `records` | — | api28, clog 2.1.7 |
| `defines.control_behavior.type.storage_tank`, `defines.default_icon_size`, `defines.relative_gui_type.storage_tank_gui` | defines | `…type.single_fluid_box`, `defines.constant.default_icon_size`, removed | — | clog 2.1.7; api28 (`defines.constant.default_icon_size`) |
| `LuaSimulation.get_widget_position(data, data2)` | data strings, 0-based | no data strings, 1-based indexing | — | api28, clog 2.1.15 |
| `player.teleport()` | left remote view | no longer exits remote view implicitly | — | clog 2.1.7 |
| `set_fluid_filter` / `get_fluid_filter` | take/return `FluidFilter` | `FluidID` since 2.1.22 | — | clog 2.1.22 |
| boiler fluid filters at runtime | adjustable | no longer adjustable (2.1.21) | — | clog 2.1.21 |
| `LuaStorageTankControlBehavior` | class | removed, no replacement given | — | src21 |

Additions a migrating mod may want (not breaking): `LuaElectricNetwork` / `LuaElectricSubNetwork`
and `entity.electric_network(s)`; `LuaForce.add_alert` / `add_custom_alert` / `remove_alert`;
`helpers.stage`; `LuaBootstrap.get_event_name()`; `LuaQualityPrototype.roll_quality()` /
`get_roll_chances()`; GUI element type `"inventory"` + `on_gui_inventory_action`; events
`on_next_day_started`, `on_player_color_changed`, `on_blueprint_settings_pasted`,
`on_player_super_forced_selected_area`; `RecipePrototype.raise_on_crafted` (2.1.12);
`LuaUndoRedoStack.undo()` / `redo()` and `LuaControl.close_technology_gui()` (2.1.28).

## Data stage changes (data.lua, data-updates.lua, data-final-fixes.lua)

| Change | 2.0 behaviour | 2.1 behaviour | Still works on 2.0? | Checked how |
|---|---|---|---|---|
| recipe `category = "crafting"`, `additional_categories` | single string + extra list | removed → `categories = {"crafting"}` (list) | no | api28, clog 2.1.7, local (2.1.28 rejects `category`) |
| recipe categories | see 2.0 set | `hand-crafting` added; removed: `basic-crafting`, `recycling-or-hand-crafting`, `chemistry-or-cryogenics`, `pressing`, `crafting-with-fluid-or-metallurgy`, `metallurgy-or-assembling`, `organic-or-hand-crafting`, `organic-or-assembling`, `organic-or-chemistry`, `electronics-or-assembling`, `electronics`, `electronics-with-fluid`, `cryogenics-or-assembling`; `recycling` moved to the recycler mod; use several entries in `categories` instead | no | clog 2.1.7 |
| science packs | `type = "tool"`, found via `data.raw.tool[…]` | plain items (`type = "item"`); `TechnologyPrototype` and `LabPrototype` accept any item as research ingredient | no | clog 2.1.7, local: 0 `tool` prototypes left in base |
| quality values | effect e.g. `0.25`; `next_probability = 0.1` | effect values ÷10 (`0.025`), `next_probability` ×10 (`1`), repeat roll moved to new `QualityPrototype.chain_probability` (`0.1`); module effects resolved at 0.01 % | — | clog 2.1.7, api28 |
| product `probability` | `probability = 0.5` on item/fluid products | renamed → `independent_probability`; new `shared_probability` | no | api28, clog 2.1.7 |
| `RecipePrototype.result_is_always_fresh`, `reset_freshness_on_craft` | recipe fields | moved to `ItemProductPrototype.always_fresh`, `.reset_freshness_on_craft` | — | api28, clog 2.1.7 |
| `RecipePrototype.always_show_products`, `show_amount_in_title` | fields | removed | — | api28, clog 2.1.7 |
| `ItemPrototype.fuel_category` | string | removed → `fuel_categories` (list) | — | api28, clog 2.1.20 |
| `FluidBox.minimum_temperature`, `maximum_temperature` | on the fluid box | removed (2.1.22) → `minimum_input_temperature` / `maximum_input_temperature` on the machine or energy source (`BoilerPrototype`, `GeneratorPrototype`, `FluidEnergySource`, `MiningDrillPrototype`, …); `FluidEnergySource.maximum_temperature` "unlimited" is `nil`, not `0` | — | clog 2.1.22, api28 |
| ingredient/product `fluidbox_multiplier` | earlier default | default is 3 (changelog: "changed default") | — | api28, clog 2.1.7 |
| `UtilityConstants.max_fluid_flow` | constant | removed; max flow derives from the fluid box volume | — | api28, clog 2.1.7 |
| `UtilityConstants.rocket_lift_weight` | constant | renamed `default_rocket_lift_weight`; `RocketSiloPrototype.lift_weight` added | — | clog 2.1.7 |
| `EntityWithHealthPrototype.loot` | table | array of `ItemProductPrototype` | — | clog 2.1.7 |
| `VehiclePrototype.braking_power`, `friction` | fields | removed → `braking_force`, `friction_force` | — | api28, clog 2.1.7 |
| `CraftingMachinePrototype.forced_symmetry` | field | removed → `use_mirroring` | — | api28, clog 2.1.7 |
| `AssemblingMachinePrototype.enable_logistic_control_behavior` | boolean | removed → entity flag `"no-logistic-connection"` | — | api28, clog 2.1.7 |
| `DeconstructionItemPrototype.tile_filter_count`, `entity_filter_count` | fixed sizes | removed; planner filters are dynamic | — | clog 2.1.7 |
| `EntityPrototype.build_base_evolution_requirement` | field | removed | — | clog 2.1.7 |
| reactor neighbour links | reactors connected when their edges touched | new `ReactorPrototype.neighbour_connectable`; touching edges no longer connect reactors | — | clog 2.1.7, api28 |
| `MapSettings.steering`; `MapSettings.min_expansion_distance` | map setting | steering moved to `UnitPrototype.steering` / `SpiderUnitPrototype.steering`; `min_expansion_distance` added (on `EnemyExpansionSettings`, default 3) | — | clog 2.1.7, api28 |
| `MineEntityTechnologyTrigger.entity`, `LightningPrototype.damage`, `StateSteeringSettings.force_unit_fuzzy_goto_behavior`, `SteeringSettings.moving`/`default` | fields | `entities`; `DamageParameters`; removed; removed | — | clog 2.1.7 |
| `SelectionModeFlags` `blueprint`, `deconstruct`, `cancel-deconstruct`, `upgrade`, `cancel-upgrade`, `downgrade` | implied `any-entity` / `any-tile` | no longer imply them — add explicitly | — | clog 2.1.7 |
| circuit connector layer fields (2.1.15): `LoaderPrototype.circuit_connector_layer`, `RailSignalPictureSet.circuit_connector_render_layer`, `CraftingMachineGraphicsSet.circuit_connector_layer` / `circuit_connector_secondary_draw_order`, `MiningDrillGraphicsSet.*` | per-prototype fields | removed → `CircuitConnectorSprites.render_layer` + `secondary_draw_order`; default layers changed for inserter, train stop, asteroid collector, rocket silo | — | clog 2.1.15 |
| `QualityPrototype.beacon_power_usage_multiplier` | any value | must be ≥ 0.01 | — | clog 2.1.7 |
| new language via mod locale | not possible | locale files can add new languages (2.1.7) | — | clog 2.1.7 |
| explicit `icon` / `icons` | inferred for many prototypes | technologies require explicit `icon`/`icons`; a hidden recipe with quality fields needs an explicit `icon` | — | src21 (2.1.17-era) |
| `assembler2pipepictures()`, `assembler3pipepictures()` | global functions | no longer functions; data tables in base: `require("__base__/prototypes/entity/assembler-pictures").assembler2pipepictures` (no parentheses) | — | src21 (2.1.17-era) |
| entity graphics shadow layers | `frame_count` | a static shadow layer must use `repeat_count` equal to the main layer's `frame_count` | — | src21 (2.1.17-era) |

`energy_required` in `data.lua` is unchanged (it is still the prototype field); at runtime the
`LuaRecipePrototype` exposes it as `energy`, not `energy_required` (src21).

## Bundled-mod changes (base game)

`recycling` recipe category and the recycler moved to the `recycler` mod; Space Age no longer
requires the Quality mod, and the `expansion` feature flag exists (2.1.7 changelog; DLC details out
of scope here). There is no DLC data installed on a base-only game, so test mods must not list DLC
mods in `dependencies` unless they are optional (`? quality`, `? space-age`).

## What the 2.1.x changelog says (local 2.1.28 `data/changelog.txt`, Modding + Scripting sections)

| Version | Change that can break or matter for a mod (beyond the tables above) |
|---|---|
| 2.1.7 | First 2.1: everything above marked 2.1.7. New: `LuaElectricNetwork`, GUI element `"inventory"`, `on_gui_inventory_action`, `LuaForce.add_alert`, `helpers.stage`, `LuaBootstrap.get_event_name()`, `LuaPlayer.quick_bar_width`, `LuaPlayer.stack_transfers()` |
| 2.1.8–2.1.11 | 2.1.8 none; 2.1.9: `LuaPlayer.hide_locked_prototypes_in_factoriopedia`; 2.1.10: `LuaPin`, `apply_upgrade` works without marking first, `request_missing_construction_materials`, `providing_to_other_platforms`; 2.1.11 none |
| 2.1.12 | `RecipePrototype.raise_on_crafted`, `ScriptTriggerEffectItem.custom_event`, `LuaQualityPrototype.roll_quality()`, `LuaPlayer.editor_settings` |
| 2.1.13–2.1.14 | 2.1.13: `LuaEntity.local_effect`, `on_player_super_forced_selected_area`, `LuaQualityPrototype.get_roll_chances()`, `LuaBurnerPrototype.burner_usage`, `UtilitySounds.machine_gui_open` / `machine_gui_close`, `FluidEnergySourcePrototype.hide_from_stats`; 2.1.14 none |
| 2.1.15 | Circuit connector layer unification (table above); `LuaGroup` → `LuaItemGroup` + `LuaItemSubGroup`; `get_widget_position()` reworked; `LuaControl.opened` accepts tile (map editor), permissions / server-config / player-management / alerts GUI; `on_next_day_started`; `LuaEntity.potential_effects` |
| 2.1.16–2.1.17 | Bugfixes only, no Modding/Scripting entries |
| 2.1.18 | `info.json` `migrates_from`; `ItemPrototype.science_capacity`; `LuaGuiElement.secondary_number`; `LuaTransportLine.get_item_position()`; `PollutionSettings.max_pollution_to_restore_trees` removed |
| 2.1.19 | No Modding/Scripting entries |
| 2.1.20 | `ItemPrototype.fuel_category` → `fuel_categories` (and runtime read); `LuaPlayer.spectator` removed; `zoom_to_world_*` utility constants removed |
| 2.1.21 | `building_grid_bit_shift` → `build_grid_size`; boiler fluid filters no longer adjustable at runtime; `LuaEntity.get_signals_changed()`; `TechnologyModifier.hidden`; `LuaPlanet.associate_surface` works for planets that need heating |
| 2.1.22 | `FluidBox` temperature limits removed → machine / energy-source `minimum_input_temperature`, `maximum_input_temperature`; `FluidEnergySource.maximum_temperature` unlimited is `nil`; `set_fluid_filter` / `get_fluid_filter` use `FluidID`; pre-selection events `on_player_start_selected_area`, `on_player_change_selected_area`, `on_player_cancel_selected_area` + `SelectionToolPrototype.send_pre_selection_events`; water/steam texture parameters split |
| 2.1.23 | `take_screenshot` `hide_health_bars`; ItemPrototypeFlag `"disable-logistic-overlay"` |
| 2.1.24 | `LuaBootstrap.finish_test()`, `LuaBootstrap.test_arg` |
| 2.1.25 | `PipePrototype` sprite variations + `random_variation_on_create`, `PipePrototype.draw_window`; `SplitterPrototype.exchange_input_lines` / `exchange_output_lines`; tile-effect prototype limit 32 → 255; `LuaPlayer.opened` supports `LuaRecord`; `LuaGuiElement.opacity`; `LuaRenderObject` animation/size fields |
| 2.1.26 | `RotatedAnimationPrototype`; electric energy source on locomotive, car, spider vehicle; `LuaRendering.draw_bitmap()`; `LuaGuiElement` tags (`get_tag` / `set_tag` / `remove_tag` / `get_tag_names`); `LuaControl.open_prototype_explorer_gui()`; `LuaPlayer.travel_to_space_platform()` |
| 2.1.27 | Bugfixes only, no Modding/Scripting entries |
| 2.1.28 | Modding: `property_expressions` on `MapGenSettings`, `PlanetPrototypeMapGenSettings`. Scripting: `LuaUndoRedoStack.undo()` / `redo()`, `LuaControl.close_technology_gui()`, `CustomInputEvent.element` falls back to the first `LuaGuiElement` parent |

## How to verify a migration

1. **Grep before running anything.** Search the mod for every removed name in the tables above
   (`\.active\s*=|\.minable\s*=|fluidbox|remove_fluid|furnace_source|assembling_machine_|\.neighbours|pump_rail_target|get_quick_bar_slot|get_widget_position|is_parameter|category\s*=|fuel_category|probability|mining_progress|display_panel_text|…`).
   Treat every hit as a candidate, then confirm with `scripts/lookup_api.py <Symbol> --member <name> --brief`
   against the installed version's JSON.
2. **`python scripts/check_mod.py MOD_DIR`** — static lint; its 2.1 Lua smells include
   `setting_type = "runtime"` (invalid: only `"startup"`, `"runtime-global"`, `"runtime-per-user"`),
   `category = "…"`, `global.*`, `entity.active =` / `entity.minable =`, `math.randomseed`,
   `os.`/`io.` calls.
3. **`python scripts/factorio_test.py check-data MOD_DIR --expect TYPE/NAME --dump-to dump.json`**
   — loads the data stage in the installed 2.1.x game. This is where removed prototype fields fail
   (`category`, `probability`, `fuel_category`, `FluidBox` temperature fields, connector layers…).
   Search the dump for your prototypes: `data.raw["recipe"]["my-recipe"].categories`, not `category`.
   The dump is post-load, so a field the loader silently normalised will look like 2.1 shape.
4. **`python scripts/factorio_test.py run-tests MOD_DIR --ticks N`** — runs `control.lua` headless and
   reads `[TEST] PASS/FAIL` lines. Add `[TEST]` checks that touch each migrated code path (the
   fluid calls, the quick-bar API, the control-behaviour reads); a clean load proves nothing about
   code that only runs on an event. `--ticks` must be enough to reach the tick handler.
5. **Test on both versions when one code base serves both.** Use only rows marked `yes` (the
   replacement exists in 2.0.77 too) unconditionally, and branch on `script.active_mods.base` (or
   `mods.base` in the data stage) where the names differ. The 2.0.77 game must be installed to test
   that side; this skill's sandbox tests the installed version only.
6. **If you have the 2.0.x changelog** (the `data/changelog.txt` of the 2.0.77 install, or
   `https://raw.githubusercontent.com/wube/factorio-data/master/changelog.txt`), diff its **Modding**
   and **Scripting** sections against the installed 2.1.x one and read every entry you hit. The
   official JSON diff (`lookup_api.py` for the same symbol in both versions with `--version`) shows
   added/removed members — see `references/api-lookup.md`.
7. **Label the result** with the evidence level from `references/testing.md`: passed on the
   installed version (name it), contract-checked only, or documented only.

## Source age — what was not re-checked on 2.1.28

- Rows tagged `api28` / `clog 2.1.x` / `local` were checked against the 2.1.28 API JSON (contract
  only — behaviour not run) and the installed 2.1.28 `data/changelog.txt` / prototype files while
  this skill was written.
- Rows tagged `src21` come from 2.1.21/2.1.23-era notes: a 2.1.21 API JSON diff, a 2.1.23 changelog
  comparison, and a breaking-change list that **stops at 2.1.17**. They are plausible on 2.1.28 but
  not re-checked here: explicit technology/recipe icons, `assembler2pipepictures` as a table,
  shadow-layer `repeat_count`, `LuaStorageTankControlBehavior` removal, the `"yes"` ("still works
  on 2.0") column, and the `energy` vs `energy_required` runtime claim.
- A separate 2.0→2.1 note checked against the 2.1.21 JSON additionally claimed: `remove_fluid`
  signature change (since confirmed in the 2.1.7 changelog), `SelectionModeFlags` (confirmed),
  circuit connector defaults (confirmed, 2.1.15), reactor neighbour connection (confirmed, 2.1.7),
  `inserter_spoil_priority` dashes (confirmed, 2.1.7).
- Not covered here: changes between 2.0.0 and 2.0.77 (the 2.0 line itself; e.g. `global` →
  `storage`, `__self` removal, `LuaEntityPrototype.category` → `resource_category`). Those are
  2.0-era facts and affect only mods older than 2.0.77.

Related files: `api-lookup.md`, `runtime-stage.md`, `data-stage.md`, `testing.md`, `pitfalls.md`.
