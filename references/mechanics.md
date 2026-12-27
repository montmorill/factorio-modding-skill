# Game mechanics numbers — belts, inserters, machines, power, pollution, research

Scope: base-game (vanilla, no DLC) Factorio 2.1.28 numbers for reasoning about factory
throughput, power, pollution, combat and circuits. These are game-balance facts, not modding API
contracts. Every section carries its source tag.

| Tag | Meaning |
|---|---|
| `[local]` | read from the installed 2.1.28 vanilla prototypes (`<install>/data/base/prototypes/…`) while writing this skill — data files only, the game was not run for these |
| `[derived]` | arithmetic from `[local]` values in this file |
| `[wiki]` | from the Factorio wiki as recorded in the lex reference (`mechanics.md`, `enemies-and-evolution.md`); **not re-verified locally** |

Use `python scripts/factorio_test.py check-data MOD_DIR --dump-to dump.json` to re-read any of
these from your own install (searchable `data.raw`), and `scripts/lookup_api.py <Prototype>
--stage prototype --member <name>` for the prototype field contracts.

## Belts and logistics

| Belt (2.1 prototype name) | `speed` (tiles/tick) | tiles/s | Max throughput (items/s) |
|---|---|---|---|
| `transport-belt` (yellow) | 0.03125 | 1.875 | 15 |
| `fast-transport-belt` (red) | 0.0625 | 3.75 | 30 |
| `express-transport-belt` (blue) | 0.09375 | 5.625 | 45 |

- All values `[local]`; throughput = tiles/s × 8 items per belt tile (4 items per lane), `[derived]`.
  15/30/45 are plain items per second — not stack-scaled.
- Underground belt `max_distance` = 5 / 7 / 9 `[local]`; the free gap between the two hoods is one
  tile shorter: 4 / 6 / 8 tiles `[wiki]`.
- Splitters `splitter` / `fast-splitter` / `express-splitter` have the same `speed` as their belt
  tier `[local]`. They split input 1:1, keep each lane (left stays left), and send everything to the
  other output if one output is blocked `[wiki]`.
- Balancer: for n→n with n a power of two, a Beneš network needs `n × log2(n) − n/2` splitters
  (4 → 6, 8 → 20) `[wiki]`.
- Rule of thumb: belts and trains cross over at roughly 500 tiles; logistic bots pay off on dense
  short hauls (under ~50 tiles) `[wiki]`. (Turbo belt, 60 items/s, is Space Age — not covered.)

## Inserters

Base-game inserters in 2.1: `burner-inserter`, `inserter`, `long-handed-inserter`,
`fast-inserter`, `bulk-inserter`. Filter and stack-filter inserters were removed in 2.0 — every
inserter can filter (`filter_count = 5`) `[local]`. The stack inserter is Space Age.

| Inserter | `rotation_speed` | `extension_speed` | ticks per full rotation `[derived]` | `energy_per_rotation` = `energy_per_movement` |
|---|---|---|---|---|
| `burner-inserter` | 0.013 | 0.035 | 77 | 50 kJ |
| `inserter` (yellow) | 0.014 | 0.035 | 71 | 5 kJ |
| `long-handed-inserter` | 0.02 | 0.05 | 50 | 5 kJ |
| `fast-inserter` | 0.04 | 0.1 | 25 | 7 kJ |
| `bulk-inserter` | 0.04 | 0.1 | 25 | 20 kJ |

Speeds, energy per rotation/movement `[local]`; ticks = 1 / `rotation_speed` (rotation_speed is a
fraction of a full turn per tick). Idle drain: 0.4 kW (yellow), 0.5 kW (fast) `[local]`.

Chest-to-chest throughput in items/s by inserter stack-size bonus `[wiki, wiki data of 2.0.26]`:

| Inserter | no bonus | +2 | +7 |
|---|---|---|---|
| burner | 0.79 | 1.58 | 2.37 |
| yellow | 0.86 | 1.71 | 3.43 |
| long-handed | 1.2 | 2.4 | 4.8 |
| fast | 2.5 | 5.0 | 10.0 |
| bulk | 5.0 | 10.0 | 30.0 |

The bonus research raises items per swing, not swing speed `[wiki]`. On a perpendicular belt an
inserter takes from the near lane first `[wiki]`.

## Crafting machines and furnaces

| Prototype | `crafting_speed` | `module_slots` | `energy_usage` | `allowed_effects` | `crafting_categories` |
|---|---|---|---|---|---|
| `assembling-machine-1` | 0.5 | 0 | 75 kW | speed, consumption, pollution | crafting, advanced-crafting |
| `assembling-machine-2` | 0.75 | 2 | 150 kW | + productivity, quality | crafting, advanced-crafting, crafting-with-fluid |
| `assembling-machine-3` | 1.25 | 4 | 375 kW | consumption, speed, productivity, pollution, quality | crafting, advanced-crafting, crafting-with-fluid |
| `oil-refinery` | 1 | 3 | 420 kW | consumption, speed, productivity, pollution | oil-processing |
| `chemical-plant` | 1 | 3 | 210 kW | + quality | chemistry |
| `centrifuge` | 1 | 2 | 350 kW | + quality | centrifuging |
| `stone-furnace` | 1 | 0 | 90 kW (burner) | speed, consumption, pollution | smelting |
| `steel-furnace` | 2 | 0 | 90 kW (burner) | speed, consumption, pollution | smelting |
| `electric-furnace` | 2 | 2 | 180 kW | consumption, speed, productivity, pollution, quality | smelting |
| `lab` | `researching_speed` 1 (default) | 2 | 60 kW | — | — |

All values `[local]` (the lab's `researching_speed` default 1 is from the API JSON). Formulas
`[derived]`:

- crafts/s = `crafting_speed × (1 + Σ speed effects) / energy_required`
- power draw = `energy_usage × (1 + Σ consumption effects)`, floored at 20 % of `energy_usage`
- output = base amount × `(1 + Σ productivity effects)` (recipe must allow productivity)

## Mining

| Drill | `mining_speed` | `energy_usage` | `module_slots` | `resource_searching_radius` |
|---|---|---|---|---|
| `burner-mining-drill` | 0.25 | 150 kW (burner) | 0 (`allowed_effects = {}`) | 0.99 |
| `electric-mining-drill` | 0.5 | 90 kW | 3 | 2.49 |
| `pumpjack` | 1 | 90 kW | 2 | 0.49 |

- All values `[local]`. Rate per drill = `mining_speed × (1 + productivity) / mining_time`
  `[derived]`.
- Resource `minable.mining_time`: 1 s for iron ore, copper ore, coal, stone, crude oil; 2 s for
  uranium ore (needs `sulfuric-acid`) `[local]`.
- Resource drain: `MiningDrillPrototype.resource_drain_rate_percent` defaults to 100 (must be 1–100)
  `[local]`. There is **no `hardness` field** on resource prototypes in 2.1 (`lookup_api.py --grep
  hardness` finds nothing). The 50 % drain big mining drill is Space Age.

## Power, steam and heat

| Source | Prototype values `[local]` | Derived output `[derived]` |
|---|---|---|
| Solar panel | `production = 60 kW` | 60 kW peak |
| Accumulator | `buffer_capacity = 5 MJ`; `input_flow_limit` = `output_flow_limit` = 300 kW | charge/discharge up to 300 kW |
| Boiler | `energy_consumption = 1.8 MW`, `target_temperature = 165` | 60 steam/s |
| Steam engine | `fluid_usage_per_tick = 0.5` (30 steam/s), `effectivity = 1` | 900 kW on 165 °C steam |
| Heat exchanger | `energy_consumption = 10 MW`, `target_temperature = 500` | ≈ 103 steam/s |
| Steam turbine | `fluid_usage_per_tick = 1` (60 steam/s), `effectivity = 1` | 5.82 MW on 500 °C steam |
| Nuclear reactor | `consumption = 40 MW`, `neighbour_bonus = 1` | 40 MW × (1 + number of connected neighbours) |
| Uranium fuel cell | `fuel_value = 8 GJ` | 200 s at 40 MW |
| Nuclear fuel (item) | `fuel_value = 1.21 GJ`, `stack_size = 1` | — |

- Steam energy: `heat_capacity = 0.2 kJ` per unit per °C, water `default_temperature = 15`,
  steam `max_temperature = 500` → energy per steam unit = `(T − 15) × 0.2 kJ` (165 °C → 30 kJ;
  500 °C → 97 kJ) `[local]`. The three "derived" rows follow: 1.8 MW / 30 kJ = 60/s, 30/s × 30 kJ =
  900 kW, 10 MW / 97 kJ ≈ 103/s, 60/s × 97 kJ = 5.82 MW.
- Reactor neighbour bonus: +100 % thermal output per connected neighbouring reactor; two adjacent
  reactors run at 80 MW each (160 MW) `[wiki]`. Reactor heat buffer: `specific_heat = 10 MJ` per °C,
  `max_temperature = 1000` `[local]`; 40 MW × 200 s = 8 GJ per fuel cell `[derived]`.
- Heat pipes lose `1 + P/15 °C` per pipe (P = MW flowing through); the reactor's internal conduction
  loses `1 + P/387 °C` (exactly 200000/517 ≈ 386.85) `[wiki]`. Heat pipe: `specific_heat = 1 MJ`
  per °C, `max_temperature = 1000` `[local]`.
- Ratio `[derived]`: 1 reactor (40 MW) feeds 4 heat exchangers (10 MW each) → ≈ 412 steam/s →
  about 6.9 steam turbines. (The reactor's own neighbour bonus raises both sides equally.)
- Dispatch order: solar runs at full available output first, steam/turbines/fusion cover the rest,
  accumulators discharge last `[wiki]`. If demand exceeds supply, every machine on the network
  slows down proportionally to the power available `[wiki]`.

## Modules and beacons

Normal-quality module effects — the `effect = {…}` tables in `data/base/prototypes/item.lua`
`[local]`:

| Module | Tier 1 | Tier 2 | Tier 3 |
|---|---|---|---|
| Speed: speed / consumption | +20 % / +50 % | +30 % / +60 % | +50 % / +70 % |
| Productivity: productivity / speed / consumption / pollution | +4 % / −5 % / +40 % / +5 % | +6 % / −10 % / +60 % / +7 % | +10 % / −15 % / +80 % / +10 % |
| Efficiency: consumption | −30 % | −40 % | −50 % |

Speed modules also carry a negative `quality` effect (−0.01 / −0.015 / −0.025); it is inert without
the quality mod.

- Effects are **additive** (`1 + Σ effect`), never multiplicative. Energy-consumption reduction is
  capped at −80 %: consumption never drops below 20 % of the machine's base `energy_usage` `[wiki]`.
- Pollution: `final pollution = pollution_multiplier × energy_usage_multiplier × base_pollution`
  `[wiki]`.
- Beacon: `distribution_effectivity = 1.5`, `module_slots = 2`, `energy_usage = 480 kW`,
  `supply_area_distance = 3`, `allowed_effects` = consumption, speed, pollution `[local]`.
  Productivity modules are rejected by beacons `[wiki]`.
- Stacking `[wiki]`: with n beacons affecting a machine, each beacon contributes
  `distribution_effectivity / √n`, so normal beacons give `1.5 × √n` in total (n = 1 → 150 %,
  n = 2 → 212.13 %). Beacons draw their 480 kW even when the boosted machine is idle.

## Oil and chemistry recipes (base game)

Per craft at crafting speed 1; time = `energy_required` in seconds `[local]`:

| Recipe | Time | Input | Output |
|---|---|---|---|
| `basic-oil-processing` | 5 s | 100 crude oil | 45 petroleum gas |
| `advanced-oil-processing` | 5 s | 100 crude oil + 50 water | 25 heavy oil + 45 light oil + 55 petroleum gas |
| `coal-liquefaction` | 5 s | 10 coal + 25 heavy oil + 50 steam | 90 heavy oil + 20 light oil + 10 petroleum gas (net +65 heavy: 25 is recycled and ignored by productivity) |
| `heavy-oil-cracking` | 2 s | 40 heavy oil + 30 water | 30 light oil |
| `light-oil-cracking` | 2 s | 30 light oil + 30 water | 20 petroleum gas |
| `lubricant` | 1 s | 10 heavy oil | 10 lubricant |
| `solid-fuel-from-heavy-oil` | 1 s | 20 heavy oil | 1 solid fuel |
| `solid-fuel-from-light-oil` | 1 s | 10 light oil | 1 solid fuel |
| `solid-fuel-from-petroleum-gas` | 1 s | 20 petroleum gas | 1 solid fuel |
| `plastic-bar` | 1 s | 20 petroleum gas + 1 coal | 2 plastic bar |
| `sulfur` | 1 s | 30 water + 30 petroleum gas | 2 sulfur |
| `sulfuric-acid` | 1 s | 5 sulfur + 1 iron plate + 100 water | 50 sulfuric acid |

Rates per machine = output amount / time (a refinery at crafting speed 1 turns one 5 s recipe per
5 s; the chemical plant at speed 1 turns one 1 s recipe per second) `[derived]`.

## Pollution, evolution and enemies

`emissions_per_minute` at full power `[local]`: boiler 30 · burner mining drill 12 · electric
mining drill 10 · pumpjack 10 · oil refinery 6 · steel furnace 4 · chemical plant 4 · centrifuge 4
· assembling machine 1/2/3 4 / 3 / 2 · stone furnace 2 · electric furnace 1.

- Spread: a chunk starts spreading pollution to its four cardinal neighbours at 15.0 pollution;
  rate roughly 2 % per 64 ticks `[wiki]`.
- Absorption per minute by tile: water −1.536, grass/dirt −1.10592, red desert/sand −0.9216,
  nuclear ground −0.768, path/landfill 0, out-of-map −6.144 `[wiki]`. A spawner in a chunk with more
  than 20 pollution absorbs `20 + 0.01 × chunk pollution` every 64 ticks `[wiki]`.
- Evolution `[wiki]`: `evolution_factor = total_evolution / (1 + total_evolution)`; each raw
  contribution is scaled by `(1 − evolution_factor)²`. Coefficients `[local]`
  (`base/prototypes/map-settings.lua`): `time_factor = 0.000004`/s, `destroy_factor = 0.002` per
  spawner destroyed, `pollution_factor = 0.0000009` per pollution unit produced.
- Evolution only counts pollution **produced**; absorbing or containing it locally does not slow
  evolution `[wiki]`.
- Appearance thresholds `[wiki]`: 20 % medium biter, 25 % small spitter, 40 % medium spitter,
  50 % big biters/spitters, 90 % behemoth.
- 2.1 map settings `[local]`: `max_expansion_distance = 5`, `min_expansion_distance = 3`,
  `settler_group_max_size = 10` scaled by `evolution_group_size_factor ^ evolution` (8.0).

## Combat and damage

- Damage types: physical, physical+explosion (cannon/artillery shells), impact, fire, acid, poison,
  explosion, laser, electric `[wiki]`.
- Resistance: flat `R` and percentage `P` (decimal). Incoming damage `D` gives final damage
  `F` `[wiki]`:

```
R + 1 < D   ->  F = (D − R) × (1 − P)
D > 1       ->  F = (1 − P) / (R − D + 2)
otherwise   ->  F = (1 − P) / (R + 1)
```

- Flat resistance is applied first and never reduces damage to zero (only `P = 1` is immunity).
  Example: R = 25, P = 0.1, D = 45 → `(45 − 25) × 0.9 = 18` `[wiki]`.
- Player base health 250 HP `[wiki]`. Piercing ammunition keeps going while remaining piercing
  power exceeds the damage already dealt to the target it killed `[wiki]`.

## Research

- Base science packs (6): automation, logistic, military, chemical, production, utility —
  `energy_required` 5 / 6 / 10 / 24 / 21 / 21 s; space science comes from launching the `satellite`
  item (its `rocket_launch_products` yield 1000 space science packs) `[local]`.
- Infinite research `count_formula` from `data/base/prototypes/technology.lua` (`L` = level being
  bought) `[local]`:

| Technology | Formula | First level |
|---|---|---|
| mining productivity | `2500 × (L − 3)` | 4 |
| follower robot count | `1000 × (L − 4)` | 5 |
| worker robot speed | `2^(L − 6) × 1000` | 6 |
| physical projectile damage, stronger explosives, refined flammables, laser weapons damage | `2^(L − 7) × 1000` | 7 |
| artillery shell range | `2^L × 1000` | 1 |
| artillery shell speed | `1000 + 3^(L − 1) × 1000` | 1 |

Mining productivity is arithmetic (linear per level); the weapon, robot-speed and artillery-range
ones double per level; artillery shell speed triples.

## Circuit network

- Every item and every fluid has its own signal channel; virtual signals exist for the rest `[wiki]`.
- Signal values are signed 32-bit integers, −2,147,483,648 … 2,147,483,647, and **wrap** on
  overflow (`2147483647 + 10` → `-2147483639`) `[wiki]`.
- Red and green wires are separate networks; two wires of the same colour merge. A device sees the
  sum of all signals from every wire attached to it, and multiple senders add their values `[wiki]`.
- Combinators: constant (logistic groups since 2.0.7), arithmetic, decider, selector (picks one
  signal — largest, smallest, random, a stack size …) `[wiki]`. Decider conditions support
  `everything` (true for all inputs), `anything` (true for at least one) and `each` (per signal,
  results summed on output) `[wiki]`.
- A combinator wired back into its own input climbs once per tick (a tick-rate counter; dangerous
  by accident) `[wiki]`.

## Radars, roboports, storage

| Entity | Values |
|---|---|
| radar | `energy_usage = 300 kW`; `energy_per_sector = 10 MJ`; `max_distance_of_sector_revealed = 14`; `energy_per_nearby_scan = 250 kJ`; `max_distance_of_nearby_sector_revealed = 3` `[local]` |
| roboport | `energy_usage = 50 kW`; `logistics_radius = 25`; `construction_radius = 55`; `recharge_minimum = 40 MJ` `[local]` |
| pipe / storage-tank | fluid box `volume` 100 / 25 000 `[local]` |
| fluid wagon | `capacity = 50 000` `[local]`; barrel holds 50 fluid `[wiki]` |

## Stack sizes

`stack_size` of notable base items `[local]` (`data/base/prototypes/item.lua`):

| stack_size | Items |
|---|---|
| 1 | nuclear fuel, satellite, power armor |
| 5 | locomotive, cargo wagon |
| 10 | roboport |
| 20 | rocket fuel |
| 50 | ores, coal, stone, solid fuel, all modules, electric mining drill, electric furnace, assembling machines, inserters, worker robots, low density structure, pipe-to-ground |
| 100 | iron / copper / steel plate, iron gear wheel, stone brick, concrete, pipe, transport belt, landfill, plastic bar, uranium-235, uranium-238, processing unit |
| 200 | electronic circuit, advanced circuit, copper cable, battery, all science packs except space science |
| 2000 | space science pack |

Rule `[wiki]`: the first inserted item decides what a slot can store, so the item's stack size sets
the slot capacity. (Note: the old "low density structure = 10" figure is from 1.x; 2.x raises it
to 50 — the 2.0 changelog lists "Increased low density structure stack size from 10 to 50".)

## Hard limits and magic numbers

- Belt: 15 / 30 / 45 items/s; underground gap 4 / 6 / 8 tiles; 8 items per fully compressed belt tile.
- Circuit signals: signed 32-bit, wraps.
- Accumulator 5 MJ, ±300 kW.
- Boiler 60 steam/s at 165 °C; steam engine 900 kW; heat exchanger 10 MW → ≈ 103 steam/s; steam
  turbine 5.82 MW; reactor 40 MW × (1 + connected neighbours); fuel cell 8 GJ / 200 s.
- Steam energy = (T − 15 °C) × 0.2 kJ per unit; steam max 500 °C.
- Heat pipe loss `1 + P/15 °C`; reactor internal conduction `1 + P/387 °C`.
- Module effects additive; consumption floor 20 % of base (cap −80 %); beacon per-beacon effect
  `1.5 / √n`.
- Pollution spread threshold 15.0 per chunk, ~2 % per 64 ticks; evolution coefficients 0.000004/s,
  0.002/nest, 0.0000009/pollution.
- Player health 250 HP; only 100 % percentage resistance gives immunity.

Related files: `api-lookup.md`, `testing.md`, `data-stage.md`, `circuit-network.md`.
