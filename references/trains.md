# Trains, rail signals and schedule scripting

Scope: Factorio 2.1.28, base game only (Space Age / elevated-rails are out of scope; elevated signals
need `rail_layer = defines.rail_layer.elevated` in `create_entity` when that DLC module is present).
Tags used below: **API** = member, argument order or payload checked against the official 2.1.28 JSON
with `scripts/lookup_api.py`; **game** = observed in a real in-game/headless test on 2.1.19–2.1.20
(source: Marcel1853 reference); **wiki** = Factorio wiki (not re-checked here); **(unverified)** = none of these.

## Object model — what exists in 2.1.28 (API)

Only five train classes exist: `LuaTrain`, `LuaSchedule`, `LuaTrainManager`, `LuaTrainStopControlBehavior`,
`LuaRailEnd`. There is **no** `LuaLocomotive`, `LuaRollingStock`, `LuaScheduleRecord` or
`LuaScheduleInterrupt` class: rolling stock and train stops are `LuaEntity` (subclasses `RollingStock`,
`TrainStop`, `RailSignal`, `RailChainSignal`), a schedule record is the plain-table concept
`ScheduleRecord`, an interrupt is `ScheduleInterrupt`, a position inside a schedule is
`ScheduleRecordPosition`. `get_rail_extensions` exists on `LuaRailEnd` only.

| You have | Reach it with | You get |
|---|---|---|
| any rolling stock `e` | `e.train` (nil when not coupled) | `LuaTrain` |
| nothing | `game.train_manager.get_trains(filter)` | array of `LuaTrain` (`filter`: `surface`, `force`, `group`, `train_id`, `is_manual`, `is_moving`, `has_passenger`, `stock`, `min_stocks`, `max_stocks`) |
| nothing | `game.train_manager.get_train_stops(filter)` / `get_train_by_id(id)` | stops (`force`, `surface`, `station_name`, `is_full`, `is_disabled`, `is_connected_to_rail`, `limit_set_by_control_behavior`) / train or nil |
| a train | `train.get_schedule()` | `LuaSchedule` (never nil) |
| a schedule | `get_record(pos)`, `get_records()`, `get_record_count()` | `ScheduleRecord` tables |
| a train stop | `stop.backer_name`, `stop.trains_limit`, `stop.trains_count`, `stop.train_stop_priority`, `stop.connected_rail`, `stop.connected_rail_direction` | stop state (TrainStop subclass) |
| a train stop | `stop.get_stopped_train()` / `stop.get_train_stop_trains()` | train at the stop (or nil) / trains scheduled to it |
| a train stop | `stop.get_control_behavior()` | `LuaTrainStopControlBehavior` |
| a rail | `rail.get_rail_end(defines.rail_direction.front/back)` | `LuaRailEnd` |

Train groups are a **base-game 2.0 feature** and are only a name string: `train.group` (read/write; writing it
applies the group's schedule to the train) and `schedule.group` (string or nil). Trains in one group share
schedule and interrupts, so an edit through any member's `LuaSchedule` changes all of them. There is no
group class and no group event.

## LuaTrain (API)

Attributes: `valid`, `id` (uint32), `state` (`defines.train_state`), `manual_mode` (bool, read/write),
`speed` (read/write — the docs call writes "potentially unsafe" because braking distance uses it),
`max_forward_speed`, `max_backward_speed`, `weight`, `front_stock`, `back_stock`, `carriages` (all rolling
stock, index 1 = front), `locomotives` (`{front_movers = {...}, back_movers = {...}}`), `cargo_wagons`,
`fluid_wagons`, `path`, `has_path`, `path_end_stop`, `path_end_rail`, `station` (stop the train is at),
`signal` (signal it is at), `group`, `passengers` (array of `LuaPlayer`), `riding_state`, `kill_count`,
`killed_players`, `schedule` (a `TrainSchedule` table `{records = {...}, current = n}`).

Methods: `get_schedule()`, `go_to_station(index)`, `recalculate_path([force]) -> boolean`,
`get_rails()`, `get_rail_end(direction)` (points away from the train), `get_contents() -> {{name, count, quality}, ...}`,
`get_item_count([item_filter])`, `insert(stack)`, `remove_item(stack) -> uint32`, `clear_items_inside()`,
`get_fluid_contents() -> {[fluid_name] = amount}`, `get_fluid_count([fluid_name])`,
`insert_fluid(fluid)`, `remove_fluid(fluid)`, `clear_fluids_inside()`.

**Never assign `train.schedule` to edit a schedule.** That attribute is the simplified `TrainSchedule` table:
the docs say it does not include groups and interrupts, and assigning a new table replaces the whole schedule.
Use `train.get_schedule()` and the `LuaSchedule` methods below. Set `train.schedule = nil` only to clear it.

## LuaSchedule, records, positions (API)

| Method / attribute | Notes |
|---|---|
| `get_record(pos)`, `get_records([interrupt_index])`, `get_record_count()` | `pos = {schedule_index = n [, interrupt_index = m]}` (1-based) |
| `add_record(data) -> uint32?` | `data` is `AddRecordData`: `station` **or** `rail`+`rail_direction`, `temporary` (default false), `allows_unloading` (default true), `wait_conditions`, `created_by_interrupt`, `index = {schedule_index = n}` (omitted = append) |
| `set_records(records [, interrupt_index])`, `remove_record(pos)`, `clear_records()`, `copy_record(source_schedule, src_index, dst_index)` | |
| `go_to_station(schedule_index)` | "Sets the train to go to a destination, **including changing the train to automatic mode**" (description). `LuaTrain.go_to_station(index)` is the older short form |
| `set_stopped(stopped)` | true = manual mode (paused for platforms) |
| `current` | index of the current destination |
| `ticks_in_station`, `tick_of_last_activity`, `tick_of_last_schedule_change` | gameplay tick counters |
| `add_wait_condition(record_position, condition_index, type)`, `change_wait_condition(record_position, condition_index, wait_condition)`, `remove_wait_condition(record_position, condition_index)`, `get_wait_conditions(record_position)`, `get_wait_condition(record_position, condition_index)`, `get_wait_condition_count(record_position)` | argument order is the declared `order` field, not the alphabetical JSON order |
| `add_interrupt(interrupt)`, `change_interrupt(index, interrupt)`, `remove_interrupt(index)`, `rename_interrupt(old, new)`, `activate_interrupt(index)`, `get_interrupt(index)`, `get_interrupts()`, `set_interrupts(interrupts)`, `clear_interrupts()`, `interrupt_count` | |
| `get_inside_interrupt(index)`, `set_inside_interrupt(index, bool)` | may this interrupt trigger inside another one |
| `group`, `owner` (the `LuaTrain` or `LuaSpacePlatform`), `valid` | |

A `ScheduleRecord` read back always has `station`, `wait_conditions` (may be empty), `temporary`,
`allows_unloading`, `created_by_interrupt`; optional `rail` + `rail_direction`.

- **Temporary stops** go in through `schedule.add_record{ station = "Depot", temporary = true, index = {schedule_index = n} }`;
  they vanish when the train leaves and are per train, even inside a group (game). Do not rewrite the whole schedule for a detour.
- **Waypoint records** (`rail = stop.connected_rail, rail_direction = stop.connected_rail_direction`) drive the train to exactly
  that stop. They bypass the stop's train limit: `stop.trains_count` only counts the train on arrival, so count approaching trains
  yourself and release the count on abort/rebuild (game).
- A schedule record is only a **station name**. It is not tied to a force or a team: a train will pick the nearest stop with that name,
  even one of another force (game). For separate teams use waypoint records and compare `stop.force_index` with
  `train.front_stock.force_index` on arrival.

## Wait conditions (API: `WaitCondition`, `WaitConditionType`, `ComparatorString`)

Fields: `type` (required), `compare_type` (`"and"` default / `"or"`), `ticks` (time, inactivity), `condition`
(`CircuitCondition` for `item_count`, `fluid_count`, `circuit`, `fuel_item_count_all`, `fuel_item_count_any`),
`station` (`specific_destination_*`, `at_station`, `not_at_station`), `damage` (`damage_taken`).

| `type` | Meaning |
|---|---|
| `time`, `inactivity` | wait `ticks`; `inactivity` restarts whenever the train is loaded/unloaded |
| `full`, `empty`, `not_empty` | cargo state of the whole train |
| `item_count`, `fluid_count` | `condition` compares an item/fluid signal with `constant` (or `second_signal`) |
| `circuit` | signal sent to the train by the stop (`send_to_train`) meets `condition` |
| `fuel_item_count_all`, `fuel_item_count_any`, `fuel_full` | fuel of all / any locomotive |
| `passenger_present`, `passenger_not_present` | a player is seated |
| `destination_full_or_no_path`, `specific_destination_full`, `specific_destination_not_full`, `at_station`, `not_at_station` | stop availability / position |
| `robots_inactive`, `damage_taken` | logistics robots idle / train took `damage` |
| `request_satisfied`, `request_not_satisfied`, `all_requests_satisfied`, `any_request_not_satisfied`, `any_request_zero`, `any_planet_import_zero` | space-platform request conditions — out of scope |

`CircuitCondition` = `{ first_signal = SignalID, comparator, constant | second_signal }`; a SignalID is
`{ type = "item" | "fluid" | "virtual" | "entity" | "recipe" | "quality", name = "...", quality = "normal" }`
(`quality` defaults to normal). Comparators are **strings**, there is no `defines.comparator`:
`"="`, `">"`, `"<"`, `"≥"`/`">="`, `"≤"`/`"<="`, `"≠"`/`"!="` (reads back normalized as `≥ ≤ ≠`).
`fuel`, `no_fuel`, `passenger_absent`, `any_item`, `any_fluid` do **not** exist.

**Logic is DNF for interrupts** and a flat list for records: each condition with `compare_type = "and"` is
ANDed to the previous one, `compare_type = "or"` starts a new OR group: `(A AND B) OR (C AND D)`.
For a train that visits several stations in a row, do not use `empty` — use one `item_count`/`fluid_count`
condition per cargo kind with `comparator = "="`, `constant = 0` (game), otherwise a partly loaded train leaves.

Adding conditions after the fact (API order): `schedule.add_wait_condition({schedule_index = 1}, 1, "time")` then
`schedule.change_wait_condition({schedule_index = 1}, 1, {type = "time", ticks = 120})`. Passing the full record to
`add_record` / `set_records` is shorter and less error-prone.

### Example 1 — a load stop that releases the train when a chest has items (API + docs, not run in-game)

Wire the chest (or a combinator turning "has items" into a clean signal) into the train stop's circuit connector. Control side:

```lua
local behavior = stop.get_control_behavior()   -- LuaTrainStopControlBehavior
behavior.send_to_train = true                  -- circuit signals at this stop are sent to the train
behavior.read_from_train = true                -- optional: train contents appear on the circuit network
```

The stop the train waits at has a `circuit` wait condition on the signal the chest produces (the wiring itself is circuit-network usage):
```lua
local schedule = train.get_schedule()
schedule.set_records({
  { station = "Load", wait_conditions = {
      { type = "circuit", compare_type = "and",
        condition = { first_signal = { type = "item", name = "iron-plate" },
                      comparator = ">", constant = 0 } } } },
  { station = "Unload", wait_conditions = { { type = "empty", compare_type = "and" } } },
})
```

### Example 2 — send a parked train to a stop from control.lua (API; the dispatch pattern is game-tested)

```lua
local function send_to_load(train)
  local schedule = train.get_schedule()
  if schedule.get_record_count() == 0 then
    schedule.add_record({ station = "Load", wait_conditions = {
      { type = "item_count", compare_type = "and",
        condition = { first_signal = { type = "item", name = "iron-ore" },
                      comparator = ">=", constant = 1000 } } } })
  end
  schedule.go_to_station(1)
  train.manual_mode = false      -- explicit; API doc says go_to_station already switches to automatic mode
end
```

### Example 3 — temporary detour without touching the real schedule (API; pattern game-tested)

`local index = schedule.add_record({ station = "Refuel", temporary = true, index = { schedule_index = 1 }, wait_conditions = { { type = "inactivity", ticks = 300 } } })`, then `schedule.go_to_station(index or 1)` — `add_record` returns the new record index (or nil).

### Example 4 — read cargo and schedule of the train standing at a stop (API)

```lua
local train = stop.get_stopped_train()
if train and train.valid then
  local iron = train.get_item_count("iron-plate")
  local fluids = train.get_fluid_contents()             -- { ["crude-oil"] = 1234.5 }
  local schedule = train.get_schedule()
  local rec = schedule.get_record({ schedule_index = schedule.current })
  log("[TEST-INFO] at " .. tostring(rec and rec.station) .. " iron=" .. iron .. " state=" .. train.state)
end
```

From the circuit side, `LuaTrainStopControlBehavior` (parent `LuaGenericOnOffControlBehavior`) has: `read_from_train` (train contents to the network), `read_stopped_train` (+ `stopped_train_signal`), `read_trains_count` (+ `trains_count_signal`), `send_to_train` (network contents to the train's circuit wait conditions), `set_trains_limit` + `trains_limit_signal`, `set_priority` + `priority_signal`, plus inherited `disabled`, `circuit_condition`, `circuit_enable_disable`, `connect_to_logistic_network`, `logistic_condition`. There is no `set_train_limit()` method and no `read_train_contents` attribute — the limit is `stop.trains_limit` (uint32), contents are `read_from_train`.

## Schedule interrupts (API: `ScheduleInterrupt`)

`{ name, conditions = {WaitCondition...}, targets = {ScheduleRecord...}, inside_interrupt = false }`. Interrupt conditions are the same `WaitCondition` types (`at_station`, `not_at_station`, `destination_full_or_no_path`, `specific_destination_full/not_full` are the useful ones), combined as DNF. After the target's wait condition is met the train resumes the original schedule (wiki). The base game defines four "wildcard" virtual signals (`signal-item-parameter`, `signal-fuel-parameter`, `signal-fluid-parameter`, `signal-signal-parameter` in `data/base/prototypes/signal.lua`): in an interrupt they match the first item/fuel/fluid/signal that satisfies the conditions and substitute it into the target stop name.

```lua
schedule.add_interrupt({ name = "Refuel",
  conditions = { { type = "fuel_item_count_any", compare_type = "and",
    condition = { first_signal = { type = "item", name = "coal" }, comparator = "<", constant = 5 } } },
  targets = { { station = "Refuel", temporary = true,
    wait_conditions = { { type = "fuel_full", compare_type = "and" } } } } })
```

## Train states — `defines.train_state` (API, complete list for 2.1.28)

`on_the_path` (0), `no_schedule` (1), `no_path` (2, "has no path and is stopped"), `arrive_signal` (3),
`arrive_station` (5), `manual_control_stop` (6), `manual_control` (7), `destination_full` (9), `wait_signal`,
`wait_station`. **`path_lost` does not exist in 2.1** — `{[defines.train_state.path_lost] = true}` is a runtime
"table index is nil" error. A train can go from `wait_station` straight to `no_path`; handle the departure
(`event.old_state == defines.train_state.wait_station`) before you return on `no_path` (game).

## Events (API)

| Event | Payload |
|---|---|
| `on_train_created` | `train`, `old_train_id_1`, `old_train_id_2` (when splitting/merging) |
| `on_train_changed_state` | `train`, `old_state`; the new state is `event.train.state` |
| `on_train_schedule_changed` | `train`, `player_index` (optional; nil when changed by script) |

## Movement: manual mode, `go_to_station`, pathfinding cost

- A train built by script starts in manual mode (game): set `train.manual_mode = false` (or call
  `schedule.go_to_station(n)`, whose description says it also switches to automatic mode).
- `train.manual_mode = true` or `schedule.set_stopped(true)` stops schedule following; `train.speed` then
  controls the speed (manual control only).
- `schedule.go_to_station(index)` / `train.go_to_station(index)` trigger the game's path search. Measured on a network with 384 trains and 880 stops, one call spiked 5–15 ms — send only a few trains per heartbeat and cache reachability, invalidating the cache on rail/signal build (game, measured).
- Ask the pathfinder yourself instead of guessing: `game.train_manager.request_train_path{...}` (API). Keys: `train`, `goals = { {train_stop = stop} | {rail = rail, direction = ...} | LuaRailEnd }`, `starts = { {rail = ..., direction = ..., is_front = true} }` (optional; omit to start from the train's front/back), `type = "path" | "any-goal-accessible" | "all-goals-accessible" | "all-goals-penalties"`, `steps_limit`, `shortest_path`, `return_path` (expensive: creates LuaEntities per rail), `search_direction`. Returns `TrainPathFinderOneGoalResult` (`found_path`, `goal_index`, `start_index`, `is_front`, `penalty`, `total_length`, `steps_count`) or `TrainPathAllGoalsResult` (`amount_accessible`, `accessible[]`, `steps_count`, `penalties[]`; `steps_count` = cost). One `all-goals-accessible` search over many goals is cheaper than many single searches. Check each leg of a multi-stop route separately: a train on a straight line cannot turn around. With both-end locomotives add the opposite `starts` direction; with `starts`, `train` is optional.

## Stops: limit, count, priority, disabling (API)

- `stop.trains_limit` (uint32, read/write; writing nil disables the limit) — "amount of trains above which no new trains will be sent to this train stop". `stop.trains_count` counts the stopped train plus every train having this stop as goal or waypoint (it equals `train_reservations_count + script_reservations_count`). `stop.train_stop_priority` (uint8, read/write); the goal `priority` field defaults to 50.
- `stop.backer_name` is the station name; writing it raises `on_entity_renamed`. Renaming the last stop that carries a name does not update schedules unless "rename all" is used (changelog 2.1.7).
- Circuit control: `behavior.circuit_enable_disable = true` + `circuit_condition` disables ("closes") the stop; `set_trains_limit` / `set_priority` let a circuit signal override `trains_limit` / `train_stop_priority`.
- A stop without a train limit never counts as full: `destination_full_or_no_path` / `specific_destination_full` compare against the limit (wiki), same as `get_train_stops{is_full = true}`.

## Signals, blocks and segments

Rules that keep a scripted network deadlock-free (game + wiki):

1. **Chain signal in, rail signal out.** Before every junction (switch, merge, crossing, station-siding merge)
   a chain signal; behind every exit a normal signal.
2. **The block behind a rail signal must hold the longest train** (7 tiles per carriage; 1 loco + 4 wagons ≈ 35).
3. No signals directly behind each other (nothing fits between) — they only cost UPS.
4. A chain signal whose destination is reachable without crossing another signal ignores the exit signals
   (wiki) — put a plain rail signal at the hard boundary of a dead-end or final stop.
5. Rail crossings are part of the chain-signal rule even without a switch: `#rail.get_rail_segment_overlaps() > 0`.

A **rail segment** ends at branches, signals and train stops; a **rail block** ends only at signals.

| Call on a rail / signal entity (API) | Gives |
|---|---|
| `signal.get_connected_rails()` (rail signal, chain signal) | rails the signal is connected to |
| `rail.get_rail_segment_signal(direction, in_else_out)` | signal at the start (`true`) or end (`false`) of the segment, or nil |
| `rail.get_rail_segment_stop(direction)`, `get_rail_segment_end(direction) -> rail, direction`, `get_rail_segment_length()`, `get_rail_segment_rails(direction)` | segment geometry |
| `rail.get_rail_segment_overlaps()` | one rail from each segment overlapping this one (crossings) |
| `rail.get_inbound_signals()`, `rail.get_outbound_signals()` | signals guarding this rail's **block** |
| `rail.is_rail_in_same_rail_block_as(other)`, `rail.trains_in_block`, `rail.rail_length` | block queries |
| `signal.signal_state` (`defines.signal_state`), `chain_signal.chain_signal_state` (`defines.chain_signal_state`), `signal.rail_layer` | live state |
| `rail_end.out_signal_location` / `in_signal_location` (+ `alternative_out_signal_location`, `alternative_in_signal_location`, nil when not available) | `RailLocation {position, direction}` for placing a signal at a rail end |

A signal on a switch rail: `get_connected_rails()` then returns the rail *behind* the signal, where it is the
segment **entrance** (`get_rail_segment_signal(dir, true)`), not the exit — test both (game). Merging blocks that
are too short must be done from the start of each signal row **in travel direction**; thinning in arbitrary
order leaves one direction with too few signals (game).

## Building rails, stops and trains by script

Rails live on **odd coordinates** (the rail grid is offset one tile from the tile grid). Building relative to an
even origin shifts stops, inserters and wagons against each other by one tile; blueprint shifts must be even.
Build **all rails first**, then signals and stops: a signal created without its rail snaps to the next best place
(`#signal.get_connected_rails() == 0` finds those) (game).

Rail geometry measured in game, relative to a straight rail on odd coordinates: 90° curve = 4 pieces, ends
±14/±14; turnaround loop = 8 pieces, 26 wide; branch/merge with parallel offset = 4 pieces, offset 6, parallel
straight starts at ±20; horizontal → south-east diagonal: `curved-rail-a` direction 6 at (3, 0), `curved-rail-b`
direction 6 at (8, 2), then diagonal straight (direction 6) at (11, 5), step (2, 2). Signals stand 1.5 tiles
right of the rail, facing against travel direction.

`LuaRailEnd` (API): `rail`, `direction`, `location` (RailLocation), `out_signal_location`, `in_signal_location`,
`alternative_*`, `make_copy()`, `flip_direction()`, `move_forward(connection_direction) -> bool` (one rail),
`move_natural() -> bool` (straight if possible, else right, else left), `move_to_segment_end()`.

```lua
-- Grow a track from an open rail end; candidates are exactly what the rail planner would build.
local end_point = rail.get_rail_end(defines.rail_direction.front)
for _, ext in pairs(end_point.get_rail_extensions("rail")) do
  -- ext = { name, position, direction, goal = {position, direction} }  (RailExtensionData)
  local placed = surface.create_entity({ name = ext.name, position = ext.position,
    direction = ext.direction, force = force })
  ...
end
-- walk on: end_point.make_copy().move_forward(defines.rail_connection_direction.straight)
```

`get_rail_extensions(planner_item)` returns "all possible rail extensions from this position as defined by the
planner item" (`"rail"` in base; DLC planners have their own items). A straight rail followed by a curve reports
the connection as `left`/`right`, not `straight` — test all three when checking "is it connected?" (game).
An open end is one where `make_copy().move_forward(...)` fails for straight, left and right.

Signal / stop at a rail end: signal at `rail_end.out_signal_location` (right of travel); a train stop sits
**2 tiles to the right of its rail**, `direction` = travel direction (east → +y, west → −y, north → +x,
south → −x). Take the rail from `stop.connected_rail` instead of computing it (game).

Rolling stock placement (game, checked 2.1.19): the front locomotive is centred **3 tiles behind** the stop,
every further carriage **7 tiles** behind the previous one. On horizontal rails a placed wagon can shift up to
2 tiles, so place each part relative to the *actual* position of the previous one. Two trains 7 tiles apart
couple into **one** train and invalidate old `LuaTrain` references: create every part with `auto_connect = false`
and couple deliberately, then check `#train.carriages`.

```lua
-- x, y = position of the first part (front locomotive: 3 tiles behind the stop, on an odd rail coordinate)
local parts, prev = {}, nil
for i, name in ipairs({ "locomotive", "cargo-wagon", "cargo-wagon", "locomotive" }) do
  local pos = prev and { x = prev.position.x, y = prev.position.y + 7 } or { x = x, y = y }
  local part = surface.create_entity({ name = name, position = pos,
    direction = defines.direction.north, force = force, auto_connect = false })
  if not part then return end                                   -- no rail here (or elevated rail above)
  parts[i] = part
  if prev and not prev.connect_rolling_stock(defines.rail_direction.front) then return end
  prev = part
end
local train = parts[1].train
if not train or #train.carriages ~= #parts then return end       -- something coupled anyway
parts[1].insert({ name = "coal", count = 200 })
train.manual_mode = false
```

Wagon cargo filters (API names: `LuaInventory.set_filter(index, filter) -> bool`, `set_bar(bar)`, `get_bar()`,
`supports_filters()`, `is_filtered()`, `sort_and_merge()`):

```lua
local inv = wagon.get_inventory(defines.inventory.cargo_wagon)
if inv.supports_filters() and not inv.is_filtered() and inv.get_bar() > #inv then
  inv.sort_and_merge()                                   -- frees the slot; set_filter returns false if occupied
  inv.set_filter(1, { name = "iron-plate", quality = "normal", comparator = "=" }); inv.set_bar(2)
end
```

Inserters respect filters and bar; script `insert` does not always (game). Leave wagons alone where the player
set filters (`is_filtered()`) or a bar (`get_bar() <= #inv`). Inserters fed by the circuit network take their
filter from it with `inserter.use_filters = true` plus `control_behavior.circuit_set_filters = true` (game).

## Heartbeat pattern (game, measured at 384 trains / 880 stops)

One `script.on_nth_tick` with a fixed per-tick budget; read stops round-robin, re-evaluate only changed ones;
only search for an idle train when there is demand; cache reachability per destination and drop the cache on
rail/signal build; at most one path search per tick. With that the mod cost 0.03–0.07 ms per tick — the rest
was the game's own train updates. There is no event for "a player manually loads a waiting train": look at idle
trains rarely and budget the loop, because `train.get_contents()` per train is expensive.

```lua
script.on_nth_tick(60, function()
  local idle = game.train_manager.get_trains({ surface = game.surfaces[1], is_manual = false, is_moving = false })
  for i = 1, math.min(#idle, BUDGET) do
    local train = idle[i]      -- check train.valid; train.state == defines.train_state.wait_station etc.
  end
end)
```

## Related files

`pitfalls.md` (trains/rail section), `api-lookup.md`, `testing.md`.
