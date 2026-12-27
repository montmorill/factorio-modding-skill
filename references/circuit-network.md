# Circuit network: wires, signals and combinator control behaviors

Scope: Factorio 2.1.x, base game — wires, `LuaCircuitNetwork`, `LuaWireConnector`, combinator
control behaviors and combinator gameplay rules; DLC-only modes are marked and out of scope. Tags:
**API** = checked against the official 2.1.28 API JSON (`scripts/lookup_api.py`); **game** =
observed headless on 2.1.28 in this skill's probes; **wiki** = Factorio wiki mechanics
(re-expressed, not re-checked); **(unverified)** = none.

## Wires and connectors

`defines.wire_connector_id` members (**API**): `circuit_red` / `circuit_green` on ordinary entities
(chests, lamps, poles, machines); `combinator_input_red` / `combinator_input_green` and
`combinator_output_red` / `combinator_output_green` on decider, arithmetic and selector
combinators; `pole_copper` on poles and substations; `power_switch_left_copper` /
`power_switch_right_copper` on power switches. Use the names: the numbers are **not** the JSON
`order` (observed 2.1.28: `circuit_red = 1`, `circuit_green = 2`, `combinator_input_green = 2`,
`combinator_output_green = 4`, `pole_copper = 5`; `defines.wire_type`: `copper = 1`, `red = 2`,
`green = 3`) (**game**).

- `entity.get_circuit_network(id)` (and `behavior.get_circuit_network(id)`) → `LuaCircuitNetwork`
  or `nil`; `nil` means no wire is attached to that connector (e.g. an unwired combinator
  output), not an error (**API**, **game**).
- Wire reach: base entities use 9 tiles (`default_circuit_wire_max_distance` in
  `data/core/lualib/circuit-connector-sprites.lua`); the optional prototype property
  `circuit_wire_max_distance` defaults to `0` (**API**). Check `connect_to`'s boolean; add a pole if false.
- **No event fires when wires change** (no circuit/wire event exists in 2.1.28, **API**): re-check
  connections periodically or after your own build events. When building by script: create → wire
  → `script.raise_script_built`.
- `connect_to(target, reach_check?, origin?)` → boolean; `reach_check` defaults to `true` (pass
  `false` for out-of-reach / cross-surface wires); `origin` defaults to
  `defines.wire_origin.player`. Also `disconnect_from(target, origin?)`, `disconnect_all(origin?)`,
  `is_connected_to(target)`, `can_wire_reach(other)`, `have_common_neighbour(other)`; attributes
  `owner`, `wire_type`, `connection_count`, `connections`, `network_id`, `is_ghost` (**API**).

```lua
local wc = defines.wire_connector_id
local a = combinator.get_wire_connector(wc.combinator_output_green, true)   -- or_create = true
local b = lamp.get_wire_connector(wc.circuit_green, true)
if a and b and a.can_wire_reach(b) then
  assert(a.connect_to(b), "wire not added")   -- returns true when the wire was added
end
```

## Reading a network: `LuaCircuitNetwork` (**API**)

`net.signals` is an `array[Signal]` (`{signal = SignalID, count = int32}`) or `nil` — "the circuit
network signals last tick". `net.get_signal(SignalID)` returns the `int32` value, `0` when the
signal is absent. Also `network_id` (`uint32`, shared by connectors on the same wire colour),
`wire_type`, `wire_connector_id`, `connected_circuit_count`, `entity`, `valid`. `SignalID` =
`{type = "item" | "fluid" | "virtual" | "entity" | "recipe" | …, name = "<prototype>"}`; reading an
item signal gives `type = nil` → normalise with `signal.type or "item"` (**game**).

```lua
local net = entity.get_circuit_network(defines.wire_connector_id.circuit_red)
if net then
  local coal = net.get_signal{type = "item", name = "coal"}        -- 0 if not present
  for _, s in pairs(net.signals or {}) do
    local kind, name, count = s.signal.type or "item", s.signal.name, s.count
  end
end
```

Timing (**game**): the first tick after a load (tick 0) can still read empty; values appear from the
next tick — read signals in tick handlers, not in `on_load`/`on_init`.

## Control behaviors (**API**)

`entity.get_control_behavior()` → `LuaControlBehavior?`; `get_or_create_control_behavior()` also
creates one; the concrete class depends on the entity. Base `LuaControlBehavior`: `entity`, `type`
(`defines.control_behavior.type` number; observed 2.1.28: decider 9, arithmetic 10, constant 11,
selector 20 — prefer the class), `get_circuit_network(id)`, `input_networks`, `output_networks`
(`CircuitNetworkSelection` `{red = bool, green = bool}`; `nil` when networks cannot be chosen —
the decider picks per condition, **game**).

### Constant combinator

Signals live in **logistic sections** (since 2.0.7), not on a flat slot list:
`get_section(i)`, `add_section(group?)`, `remove_section(i)`, `sections`, `sections_count`,
`enabled`. A fresh constant combinator already has one section (**game**). `LuaLogisticSection`:
`set_slot(slot_index, filter)`, `get_slot(i)`, `clear_slot(i)`, `filters`, `filters_count`,
`group`, `type`, `is_manual`, `active`, `multiplier` (**API**). The filter is a `LogisticFilter`
`{value = SignalFilter, min = int32, max?, …}`; the combinator only outputs `min`. A non-zero `min`
needs a **trivial** filter: `comparator = "="` and `quality` mandatory (**API**).

```lua
local cb = cc.get_control_behavior()                  -- LuaConstantCombinatorControlBehavior
local section = cb.get_section(1) or cb.add_section()
section.set_slot(1, {value = {type = "virtual", name = "signal-A", quality = "normal", comparator = "="}, min = 5})
section.set_slot(2, {value = {type = "item", name = "iron-plate", quality = "normal", comparator = "="}, min = -100})
-- section.clear_slot(1)   or   section.filters = {}   to drop slots
```

### Decider combinator

The 2.1.28 behavior has one `parameters` property (there are no `behavior.conditions` /
`behavior.first_signal` attributes on the class) plus indexed methods (**API**):

```lua
local db = dc.get_control_behavior()                  -- LuaDeciderCombinatorControlBehavior
local sA, sX = {type = "virtual", name = "signal-A"}, {type = "virtual", name = "signal-X"}
db.parameters = {
  conditions = {
    {first_signal = sA, comparator = "≥", constant = 3},
    {first_signal = sA, comparator = "<", constant = 10, compare_type = "and"},
  },
  outputs = {{signal = sX, copy_count_from_input = false, constant = 7}},
}
db.add_output({signal = {type = "virtual", name = "signal-Y"}, copy_count_from_input = true})
db.add_else_output({signal = {type = "virtual", name = "signal-Y"}, copy_count_from_input = false, constant = 1})
```

- Structs (**API**): `DeciderCombinatorParameters` = `{conditions[], outputs[], else_outputs[] (optional)}`;
  `DeciderCombinatorCondition` = `{first_signal, first_signal_networks, second_signal,
  second_signal_networks, comparator (default "<"), constant (0 when neither second signal nor
  constant is given), compare_type ("and" / "or", default "or")}`; `DeciderCombinatorOutput` =
  `{signal (required), copy_count_from_input (default true), constant (default 1, used when not
  copying), networks}`. `ComparatorString`: `"="`, `">"`, `"<"`, `"≥"`/`">="`, `"≤"`/`"<="`,
  `"≠"`/`"!="` (**API**).
- Methods (positional, **API**): `get_condition(i)`, `set_condition(i, cond)`,
  `add_condition(cond, index?)`, `remove_condition(i)`; the same set for `output` and `else_output`
  (`get_output(i)`, `set_output(i, out)`, `add_output(out, index?)`, `remove_output(i)`,
  `get_else_output(i)`, `set_else_output(i, out)`, `add_else_output(out, index?)`,
  `remove_else_output(i)`). `set_output(5, …)` / `set_else_output(5, …)` on a shorter array errors
  `Index out of bounds. index: 5, size: 1` → use `add_*` to append (**game**).
- Reading `parameters` adds defaults (`{red = true, green = true}` networks, `compare_type = "or"`).
  A fresh decider has one condition (`comparator = "<"`, `constant = 0`), one output
  (`copy_count_from_input = true`) and `else_outputs = {}` (**game**). An output `constant` equal
  to the default `1` reads back as `nil`; other values read back as written (**game**).
  Writing `parameters = nil` clears the parameters (**API**).

### Arithmetic combinator

```lua
local ab = ac.get_control_behavior()                  -- LuaArithmeticCombinatorControlBehavior
ab.parameters = {first_signal = {type = "virtual", name = "signal-A"}, second_constant = 10,
                 operation = "XOR", output_signal = {type = "virtual", name = "signal-Z"}}
```

`ArithmeticCombinatorParameters` (**API**): `first_signal`, `first_signal_networks`,
`first_constant` (default 0; ignored when `first_signal` is set), `operation`, `second_signal`,
`second_signal_networks`, `second_constant`, `output_signal`. `operation` (default `"*"`):
`"*"`, `"/"`, `"+"`, `"-"`, `"%"`, `"^"`, `"<<"`, `">>"`, `"AND"`, `"OR"`, `"XOR"` — bitwise
operations are spelled with letters, not `&` / `|` / `^` (**API**). A fresh one reads back
`{second_constant = 0, operation = "*", …_signal_networks = {red = true, green = true}}` (**game**).

### Selector combinator

```lua
local sb = sc.get_control_behavior()                  -- LuaSelectorCombinatorControlBehavior
sb.parameters = {operation = "count", count_signal = {type = "virtual", name = "signal-C"}}
sb.parameters = {operation = "time", game_tick_signal = {type = "virtual", name = "signal-T"},
  day_tick_signal = {type = "virtual", name = "signal-D"}, day_length_signal = {type = "virtual", name = "signal-L"}}
```

`SelectorCombinatorParameters` = `{operation = <literal>, <fields of that operation>}` (**API**):

| `operation` | Fields |
|---|---|
| `"select"` (default) | `select_max` (default `true`), `index_signal`, `index_constant` (default `0`), `index_comparator` (default `"="`) |
| `"count"` / `"random"` / `"stack-size"` / `"rocket-capacity"` | `count_signal` / `random_update_interval` (default `0`) / none / none |
| `"time"` | `game_tick_signal`, `day_tick_signal`, `day_length_signal` (the signals to emit T / D / L on, **wiki**) |
| `"quality-filter"`, `"quality-transfer"`, `"quality-select"` | Space Age (DLC) — out of scope |

A fresh selector reads back `{operation = "select", select_max = true, index_constant = 0}`;
writing `parameters = nil` resets it to that default (a table, not `nil`). Combinators need
electricity: an unpowered decider whose condition is true outputs nothing (`get_signal` = 0) until
connected to a powered network (**game**).

### Lamp, speaker, accumulator, radar (**API**)

`LuaLampControlBehavior`: `use_colors`, `color_mode`, `red_signal`, `green_signal`,
`blue_signal`, `rgb_signal`, `color`. Programmable speaker: behavior `circuit_parameters`
(`instrument_id`, `note_id`, `signal_value_is_pitch`, `stop_playing_sounds`), `circuit_condition`;
entity `speaker.parameters` (`allow_polyphony`, `playback_mode`, `playback_volume`,
`volume_controlled_by_signal`, `volume_signal_id`), `speaker.alert_parameters`,
`speaker.play_note(instrument, note, stop_playing_sounds)`. `playback_mode` is still `"local"` |
`"surface"` | `"global"` — **Global was not renamed**. "Universe" is the **radar** mode (2.1.7):
`LuaRadarControlBehavior.mode` (`"surface"` / `"universe"`) + `universe_channel`; radars of one
force on the same channel are linked by hidden wires. Other behaviors: `LuaAccumulatorControlBehavior` (`read_charge`, `output_signal`), `LuaContainerControlBehavior` (`read_contents`), `LuaLogisticContainerControlBehavior` (`circuit_condition`, `set_requests`, `read_contents`).

## Combinator semantics (**wiki** unless marked)

- **Red and green are separate networks**: red links to red, green to green; a device wired to
  both receives the sum of both colours; same-colour wires touching one pole or device are one
  network. **One tick latency**: a combinator's output is usable one tick later. Measured on
  2.1.28 (**game**): a constant-combinator slot change showed on the decider's input network the
  next tick, and the decider's output appeared one tick after its input changed.
- **Signals are signed 32-bit integers** (−2,147,483,648 … 2,147,483,647) and wrap around
  (`2147483647 + 10` → `-2147483639`).
- **Arithmetic combinator**: two operands, each a signal or a constant. `/` truncates toward zero
  (`-19 / 10 = -1`); `%` takes the sign of the left operand (`-13 % 3 = -1`); `>>` is an
  arithmetic shift (keeps the sign bit); `^` is exponentiation, XOR is the separate `XOR`
  operation (**API**). `each` on both operands = per signal; `each` on one operand only = the
  per-signal results summed onto the one output signal.
- **Wildcards** (not sendable over a wire): `everything` — true when the condition holds for
  every input signal, and also true with no signals (`everything ≠ 0` is always true); `anything`
  — true when at least one signal matches, false with no inputs (`anything = 0` is always false);
  `each` — evaluated on every non-zero input signal. Decider outputs: `everything` = all
  activating signals, `anything` = one activating signal, `each` = each activating signal on its
  own signal, a fixed output signal = each result emitted on that signal.
- **Decider**: conditions combine with AND/OR, AND binds tighter; an output is a constant or the
  input count of its signal; else outputs exist since 2.1.9.
- **Selector** (2.0.7; 2.1 added more): `select` passes the highest / lowest / index-th (0-based;
  out of range with several inputs → nothing) signal; `count` = unique input signals; `random`
  passes a random input every `random_update_interval` ticks; `stack-size` / `rocket-capacity` =
  that property per input item; `time` (2.1.7+) = game tick count (T), day length in ticks
  (L, 25,000 on Nauvis), tick within the day (D).

## Scripts, signals and machines

`LuaCircuitNetwork` has no setter: scripts cannot push values into a network. Either write a
constant combinator's sections, or read the signal and act on the entity.

```lua
script.on_nth_tick(30, function()
  local chest, machine = storage.chest, storage.machine
  if not (chest and chest.valid and machine and machine.valid) then return end
  local net = chest.get_circuit_network(defines.wire_connector_id.circuit_red)
  local plates = net and net.get_signal{type = "item", name = "iron-plate"} or 0
  machine.disabled_by_script = plates < 100   -- disabled_by_script is writable; active is read-only
end)
```

- `entity.disabled_by_script` (boolean, RW) disables an updatable entity; `disabled_by_control_behavior`
  and `disabled_by_recipe` are read-only; `entity.active` is **read-only**, `false` for any disable
  reason (script, control behavior, recipe, freezing, deconstruction) (**API**, **game**). A chest
  sends its contents only while its `LuaContainerControlBehavior.read_contents` is `true` (**API**).
  No `circuit_condition_satisfied` shortcut exists on the 2.1.28 behaviors (**API**).

## Electric network statistics (**API**, **game**)

Sources of a `LuaFlowStatistics` object: `pole.electric_network_statistics` (also
`pole.electric_network`, `pole.electric_network_id`, `surface.global_electric_network_statistics`),
`force.get_item_production_statistics(surface)`, `force.get_fluid_production_statistics(surface)`,
`surface.pollution_statistics`.

```lua
local stats = pole.electric_network_statistics
local output = stats.get_flow_count{
  name = "substation",                  -- entity prototype name for electric network stats
  category = "output",                  -- "input" | "output" | "storage"
  precision_index = defines.flow_precision_index.one_minute,
  -- sample_index = 1,                  -- optional, 1 (newest) .. 300 (oldest)
  -- count = true,                      -- optional: total count instead of per-time value
}
local total = stats.get_input_count("substation")
```

- `get_flow_count` takes a table (`name`, `category`, `precision_index`, optional `sample_index`
  1–300 — omit for the average over the precision window — optional `count`). Values are per tick
  for electric networks and per minute for other stats (**API**).
- Electric network stats expect an **entity prototype name** (`"substation"`,
  `"electric-energy-interface"`, …): `name = "electric-network"` errors with
  `Unknown entity name: electric-network` (**game**). Production stats expect an item / fluid id.
- `defines.flow_precision_index`: `five_seconds`, `one_minute`, `ten_minutes`, `one_hour`,
  `ten_hours`, `fifty_hours`, `two_hundred_fifty_hours`, `one_thousand_hours` (**API**). Other
  methods: `get_input_count(id)`, `get_output_count(id)`, `get_storage_count(id)`,
  `get_current_input_sample(id)`, `get_current_output_sample(id)`, `on_flow(id, count)`, `clear()`.

Related files: `runtime-stage.md`, `pitfalls.md`, `testing.md`, `api-lookup.md`, `mechanics.md`.
