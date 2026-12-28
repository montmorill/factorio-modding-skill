# Crystal Furnace

A small Factorio **2.1** mod (base game) — the content-mod worked example of the
[factorio-modding skill](https://github.com/montmorill/factorio-modding-skill)
(`examples/crystal-furnace/`; `examples/selftest-mod/` is the smaller testing-convention example).

## What it adds

- **Items**: `crystal-ore` (crafted from stone and coal), `crystal-shard`, `crystal-furnace`
- **Machine**: `crystal-furnace` — a clone of the stone furnace with `crafting_speed = 3`,
  `energy_usage = 180kW`, 2 result slots; its body sprite and icon are re-coloured crystal copies
  of the base stone furnace, sounds stay the base game's
- **Recipes**
  - `crystal-ore` — crafting (hand or assembling machine), 2 stone + 1 coal → 1 crystal ore, available from the start
  - `crystal-shard` — smelting, 1 crystal ore → 2 crystal shards, available from the start
  - `crystal-furnace` — crafting, stone furnace + 10 steel plates + 10 electronic circuits,
    locked until researched
- **Technology**: `crystal-processing` (30 × automation science pack, needs Steel processing)
  unlocks the `crystal-furnace` recipe
- **Scenario** `info-panel` — a small info window with a Close button, tested headless with
  `test.py test-scenario` (no mouse: the click handler is a named function called directly)

## Graphics

All sprites are derived from base-game assets (allowed inside mods by the Factorio Terms of
Service; Wube keeps the rights to the originals): `tools/make_graphics.py` copies the base sprite
sheets and recolours them to a violet -> cyan crystal palette, keeping sizes and mipmap layouts
unchanged.

| File | Derived from |
|---|---|
| `graphics/icons/crystal-ore.png` | `base/graphics/icons/iron-ore.png` (120x64 icon + mipmaps) |
| `graphics/icons/crystal-shard.png` | `base/graphics/icons/iron-gear-wheel.png` |
| `graphics/icons/crystal-furnace.png` | `base/graphics/icons/stone-furnace.png` |
| `graphics/technology/crystal-processing.png` | `base/graphics/technology/advanced-material-processing.png` (480x256) |
| `graphics/entity/crystal-furnace/crystal-furnace.png` | `base/graphics/entity/stone-furnace/stone-furnace.png` (151x146) |

Regenerate with `python tools/make_graphics.py` (needs Pillow + numpy and the Factorio install).
The entity's shadow, fire, light and reflection layers are still the base game's.

## Layout

```
info.json  data.lua  control.lua  changelog.txt  thumbnail.png
prototypes/   item.lua  recipe.lua  entity.lua  technology.lua
locale/en/    crystal-furnace.cfg
graphics/     icons/  technology/  entity/crystal-furnace/
tools/        make_graphics.py   (not shipped in the release zip)
scenarios/info-panel/control.lua
```

## Verify

All commands are run from the skill folder (`$SKILL`); `MOD` is this folder
(`examples/crystal-furnace`).

```
python $SKILL/scripts/lint.py MOD
python $SKILL/scripts/lualint.py MOD
python $SKILL/scripts/typecheck.py MOD
python $SKILL/scripts/fmtk.py MOD
python $SKILL/scripts/test.py check MOD --ticks 600 \
  --expect item/crystal-ore --expect item/crystal-shard --expect item/crystal-furnace \
  --expect furnace/crystal-furnace --expect recipe/crystal-shard --expect technology/crystal-processing
```

`test.py check` runs the data stage (`--dump-data`), the control-stage tests (8 `[TEST]` checks;
the furnace smelts crystal ore into 2 crystal shards within 600 ticks) and the `info-panel`
scenario automatically. Tested on Factorio **2.1.28** (Steam, Windows).

## Play it in the game window

```
python $SKILL/scripts/play.py MOD --scenario info-panel   # the GUI scenario directly
python $SKILL/scripts/play.py MOD --new-game              # a fresh freeplay map
```

Only base + this mod load, in a throwaway sandbox (your own saves, mods and settings are never
touched). Close the game window to return; the script then prints the `[TEST]` lines and any log
errors. The first run builds the sprite atlas (~25-30 s); later runs are warm (~10-15 s). In a fresh
map, open the console with `~`:

```
/c game.player.force.technologies["crystal-processing"].researched = true
/c game.player.insert{name = "crystal-furnace", count = 5}
```

## Things this example demonstrates (learned the hard way)

- `table.deepcopy` of a vanilla entity keeps its vanilla links: `minable.result` still points at
  `stone-furnace` (mining your furnace gives the wrong item) and `next_upgrade` still points at
  `steel-furnace` (the upgrade planner replaces it). Set both explicitly.
- Furnaces pick their recipe from the input; `entity.set_recipe()` is assembling-machines only
  (`Entity is not assembling-machine`).
- A second smelting recipe on `stone` never runs: the furnace always smelts vanilla stone bricks
  (same input item, picked automatically) — so crystal ore is a crafting recipe instead.
- A furnace's input slot refuses items whose only smelting recipe is `enabled = false` in the
  prototype and unlocked at runtime — so the smelting recipes are `enabled = true` from the start
  and the technology unlocks the machine recipe instead.
- 2.1 inventory names for a furnace are `defines.inventory.crafter_input` / `crafter_output`
  (plus `fuel`), verified with `lookup.py defines --member inventory`.
- `game.forces.player` trips the type checker (`LuaCustomTable`); use `game.forces["player"]`.
- The Close handler destroys the frame (`button -> flow -> frame`: `element.parent.parent`),
  not the intermediate flow.
