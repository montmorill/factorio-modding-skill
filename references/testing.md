# Testing a mod in the real game (headless, sandboxed)

Scope: Factorio 2.1.x, base game. The commands below were run against Factorio **2.1.28**
(Steam, Windows) and are the standard verification loop of this skill.

A mod is not "done" because the code looks right. It is done when the installed game has loaded
it (data stage) and run it (control stage) without errors, and its own checks passed. Everything
here runs headless in a throwaway sandbox — the player's saves, mods and settings are never touched.

## The three commands

Run from the skill root (`scripts/` is this skill's `scripts` folder). On Windows use `python`,
elsewhere `python3`. All three are standard-library-only and accept `--help`.

| Command | What it launches | Catches |
|---|---|---|
| `python scripts/lint.py MOD_DIR` | nothing (static) | bad `info.json`, broken JSON, locale parity, changelog grammar, known 2.1 Lua smells |
| `python scripts/typecheck.py MOD_DIR [--gen]` | nothing (lua-language-server + FMTK types, optional) | misspelt fields, unknown event fields, nonexistent `defines.*`, nil-safety warnings, undefined globals; exit 2 = tooling missing |
| `python scripts/lualint.py MOD_DIR` | nothing (selene + Factorio std, optional) | general Lua lint: undefined/unused variables, duplicate keys, same-condition if/elseif, empty loops, parse errors; exit 2 = selene missing |
| `python scripts/test.py check-data MOD_DIR` | `factorio --dump-data --check-unused-prototype-data` | data-stage errors, unknown prototype properties, mod not loading |
| `python scripts/test.py run-tests MOD_DIR [--ticks N]` | `--create` a map, then `--benchmark --benchmark-ticks N` | control-stage Lua errors, failed `[TEST]` checks, no test results |
| `python scripts/test.py test-scenario MOD_DIR SCENARIO [--ticks N] [--arg S]` | `factorio --test-scenario <mod>/<name> --test-ticks N` — headless **with a player** | `player.gui.*` code, player-related handlers; verdict via `script.finish_test(passed)` |
| `python scripts/test.py test-scenario MOD_DIR --save FILE [--ticks N]` | `factorio --test-save <copy of the save> --test-ticks N` | the same, on a save made with the mod loaded (load/on_load/migration path) |
| `python scripts/test.py check MOD_DIR [--ticks N] [--scenario-ticks N]` | check-data + run-tests + every `scenarios/<name>/control.lua` found | everything except static-only checks |

Typical loop after every change:

```
python scripts/lint.py path/to/my-mod
python scripts/test.py check-data path/to/my-mod --expect item/my-item
python scripts/test.py run-tests path/to/my-mod --ticks 120
```

Useful flags:

- `--expect TYPE/NAME` (repeatable): fail unless `data.raw[TYPE][NAME]` exists, e.g. `--expect recipe/my-item`.
  `TYPE` is the `data.raw` prototype type key — `item/`, `recipe/`, `technology/`, `furnace/` …
  (not a generic `entity/`: `--expect entity/x` fails even when the entity loaded fine).
- `--dump-to FILE`: save `data-raw-dump.json` (the full `data.raw` of the installed game + your mod) so you can search it.
- `--allow-unused`: do not fail on "prototype value was not used" warnings (off by default on purpose — see below).
- `--ticks N` (default 60): how many ticks the benchmark run simulates; `--seed S` (default 1) for reproducible maps.
- `--keep`: keep the sandbox folder and print its path (inspect `write/factorio-current.log` yourself).
- `--timeout S` (default 300): seconds per game launch.
- `test.py scan-log LOGFILE`: parse any `factorio-current.log` without running the game.

Exit code 0 = PASS, 1 = FAIL. Each run prints the first real error with its stage, mod file and
line when the log has one (e.g. `control.lua:28: Error while running event my-mod::on_nth_tick(5): ...`).

## How the sandbox works

`scripts/env.py` finds the Factorio install (Steam libraries, standalone, installer;
`FACTORIO_ROOT` / `FACTORIO_DATA` override) and reads the version from `data/base/info.json`.
Every test run creates a temp folder containing:

- its own `config.ini` — `read-data=<install>/data`, `write-data=<temp>/write` (so the log and
  `script-output/` land in the sandbox, not in `%APPDATA%\Factorio`),
- its own `mods/` folder with a copy of the mod under test and a generated `mod-list.json` (base + your mod),
- `factorio.exe --config <that config> --mod-directory <that mods dir> ...`

So the tests are safe to run while the game is open, and they never pick up the player's other mods.
`python scripts/env.py` prints what was detected (install, version, DLC, cache folder).

## Writing tests: the `[TEST]` convention

`run-tests` passes only when at least one test reports. A mod reports from Lua with:

```lua
log("[TEST] PASS <name>")
log("[TEST] FAIL <name>: <detail>")
```

`on_init` runs during `--create` (first launch). The `--benchmark` launch is a load of that map,
so `on_load` runs there, not `on_init`. Tick handlers run during the benchmark. A small, working
example is `examples/selftest-mod/control.lua`; copy its `check()` helper.

```lua
local function check(name, ok, detail)
  if ok then log("[TEST] PASS " .. name)
  else log("[TEST] FAIL " .. name .. ": " .. tostring(detail or "condition is false")) end
end

script.on_init(function()
  storage.count = 0
  check("on_init runs", storage.count == 0)
end)

script.on_nth_tick(5, function()
  storage.count = storage.count + 1
  if storage.count == 1 then
    local e = game.surfaces[1].create_entity{name = "iron-chest", position = {x = 0, y = 0}}
    storage.chest = e
    check("create_entity", e ~= nil and e.valid)
  elseif storage.count == 2 then
    check("entity survives ticks", storage.chest ~= nil and storage.chest.valid)
    script.on_nth_tick(5, nil)
  end
end)
```

Guidelines:

- Tests live in the mod's own `control.lua` (guarded or cheap) or in a separate test mod copied
  next to it; keep them out of the released zip if you ship.
- Assert on behaviour (entity valid, inventory count, prototypes visible via `prototypes.*`), not on "no error happened".
- Remember that `--create` and `--benchmark` are two separate launches: state you set up in
  `on_init` and store in `storage` is still there in the benchmark run; plain Lua locals are not.
- Prefer `script.on_nth_tick` over `on_tick`, and unregister when done.
- For reload/save tests: store something in `storage` on tick k, and verify it in a `--benchmark`
  run (load path) — the two-launch design already exercises save → load.
- Something that only happens "after a while" needs enough ticks: at speed 1 there are 60 ticks/s
  of game time, so `--ticks 600` simulates 10 game seconds as fast as the CPU allows.

## Optional static analysis (no game launch)

`lint.py` only knows a fixed list of 2.1-specific smells by regex plus structural checks
(info.json, locale parity, changelog). General Lua diagnostics come from real tools, all optional,
all exit code **2 = skipped** when their tooling is missing — they never block the default loop.
`lint.py` itself notices whether selene is available: if yes it leaves general Lua checks to the
tools below (prints a `note: selene found ...` line); if no it runs a built-in fallback for four of
them — `global.*`, `os./io.` calls, `entity.active =` and `entity.minable =` (prints
`note: selene not found ...`):

| Tool | Command | Finds |
|---|---|---|
| lua-language-server + FMTK types | `python scripts/typecheck.py MOD_DIR [--gen]` | typed API misuse: misspelt fields, wrong event fields, nonexistent `defines.*`, nil-safety, undefined globals, duplicate table keys |
| selene + Factorio standard library | `python scripts/lualint.py MOD_DIR [--config FILE]` | general Lua lint: undefined/unused variables, duplicate keys, same-condition if/elseif, empty loops, multiple statements per line, parse errors; rules configurable |
| FMTK changelog/locale LSP | `python scripts/fmtk.py MOD_DIR` | changelog and locale grammar diagnostics (see `editor-tooling.md`) |
| official API JSON | `python scripts/doccheck.py` | not about a mod: every `Lua*` name and `defines.*` reference in `SKILL.md`, `README.md` and `references/*.md` must exist in the installed version's API JSON (doc drift / typos); exit 2 without API JSON |

### `typecheck.py` (lua-language-server + FMTK type library)

`python scripts/typecheck.py MOD_DIR [--gen]` runs **lua-language-server** over the mod with the
**FMTK type library** and reports real type errors at `file:line` — misspelt fields, wrong event
fields, nonexistent `defines.*`, nil-safety warnings, undefined globals — in a few seconds without
starting Factorio. Exit code 0 = clean, 1 = problems, **2 = skipped** (no lua-language-server or no
type library; the message says what is missing). Diagnostics are de-duplicated (LuaLS repeats the
same finding while indexing). `--checklevel Hint` also shows unused-local/unused-function hints.

- Looks for `lua-language-server` from `LLS`, PATH, or the newest
  `~/.vscode/extensions/sumneko.lua-*/server/bin/`; for the library: `FMTK_LIB` / `--lib`,
  `<skill>/.fmtk/factorio-library/factorio/library`, or FMTK's own
  `%APPDATA%\Factorio\mods\.fmtk\factorio-library\...`. `--gen` builds one with
  `npx --yes --package factoriomod-debug fmtk docs ...` (Node >= 22.7; offline from
  `<install>/doc-html` when present, ~1 min the first time).
- Verified on 2.1.28: example and template pass; a probe using `event.created_entity`,
  `defines.inventory.no_such_slot` and `defines.comparator` produced exactly those three
  `[Warning] Undefined field ...` lines. The scenario `gui-smoke` also tripped a real
  `need-check-nil` on `game.get_player(...)` — fixed with an `if not player then return end` guard.
- The library version marker: `--gen` writes `.factorio-version` next to the generated library; a
  library generated for another game version produces a `warning: ... generated for Factorio X`
  line, and `--gen` rebuilds it automatically on a mismatch. FMTK's own `config.json` settings
  (diagnostics globals such as `__DebugAdapter`/`__Profiler`, disabled diagnostics, `runtime.path`)
  are merged into the temporary `.luarc.json`.
- A real false positive can be silenced in code with `---@diagnostic disable-next-line: <code>`
  (the code is in parentheses at the end of the message, e.g. `(undefined-field)`).
- FMTK's own language server checks `changelog.txt` and `locale/*/*.cfg` (grammar, duplicate
  sections, invalid lines): `python scripts/fmtk.py MOD_DIR` runs it headless (`fmtk lsp --stdio`),
  `python scripts/fmtk.py` without arguments reports whether FMTK is installed and how to install
  it; exit 2 = FMTK missing, never a failure. See `editor-tooling.md`.

### `lualint.py` (selene + Factorio standard library)

For general Lua problems — the things a regex in `lint.py` cannot see — run a real Lua linter:

```
python scripts/lualint.py MOD_DIR [--config FILE] [--selene PATH] [--no-install]
```

- **selene** (Kampfkarren/selene, a single binary) is configured from `templates/selene/`:
  `factorio.yml` is a Lua 5.2 standard library plus the Factorio engine globals (`game`, `script`,
  `data`, `defines`, `storage`, `prototypes`, `settings`, `remote`, `commands`, `rendering`,
  `helpers`, `log`, `serpent`, `mods`, `table.deepcopy`; `io`/`os`/`coroutine` and Lua's
  `print`/`dofile`/`load` removed), and
  `selene.toml` sets `std = "factorio"` with per-rule severities. Rules can be overridden in the
  mod's own `selene.toml` (used automatically) or with `--config FILE`.
- Reports `file:line:col [error|warning] <lint>: <message>`: default errors are
  `undefined_variable`, `duplicate_keys`, `ifs_same_cond`, `divide_by_zero`, `parse_error`; warnings
  include `unused_variable`, `multiple_statements`, `empty_loop`, `shadowing`, `global_usage`.
  Rule levels are `"allow"` / `"warn"` / `"deny"` under `[rules]` in `selene.toml`.
- selene is looked up in `SELENE`, PATH, then the per-user cache; if missing it is downloaded once
  from the official GitHub release (pinned 0.33.0, ~3 MB) unless `--no-install`. No network → exit 2.
- Exit codes: 0 = no errors (warnings allowed, like `lint.py`), 1 = errors, 2 = skipped.
- Known limit of the official selene build: Lua 5.2 syntax features are compiled out, so `goto`
  and labels (valid in Factorio's Lua 5.2) show up as `parse_error`; everything else works.
- Verified: example and template pass with 0 errors / 0 warnings; a probe with `storag`,
  `{a = 1, a = 2}`, a same-condition `elseif`, an unused variable, a line with two statements and
  an empty loop produced exactly those errors/warnings. `io`/`os`/`global.x` are **not** flagged by
  this selene build — `typecheck.py` reports `io` and `storag` as undefined globals instead.

## Seeing it in your own game window (manual play / debugging)

The harness above is headless. To look at a mod yourself — icons placed on the map, the GUI window
drawn, real clicks — open the windowed game in the same isolated sandbox:

```
python scripts/play.py MOD_DIR                       # main menu: Single player -> New game
python scripts/play.py MOD_DIR --new-game            # straight into a fresh freeplay map
python scripts/play.py MOD_DIR --scenario NAME       # straight into <mod>/scenarios/<NAME>
python scripts/play.py MOD_DIR --save FILE           # load a save (a copy)
```

- Only base + this mod are loaded; the player's saves/mods/settings are not touched. Close the
  game window and the script prints the last `[TEST]` lines and log errors (exit 1 on errors).
- **Startup time**: a windowed start builds the sprite atlas (base + mods: 4752 base-game bitmaps,
  ~20–25 s of CPU DXT compression) and loads the sounds; there is no on-demand loading. `play.py`
  enables Factorio's compressed sprite atlas cache (`config.ini` `[graphics]
  cache-sprite-atlas=true`, `compress-sprite-atlas-cache=true`) and starts with `--disable-audio`.
  What the cache covers (measured on 2.1.28): the ~335 MB `atlas-cache.dat` holds the **base
  game's** sprites only. A mod's own bitmaps are read from its PNGs every run (warm log:
  `Parallel sprite loader initialized ... bitmaps: 5` for a 5-PNG mod), so changing mod sprites
  never invalidates the cache and never shows stale art; changing prototypes or `info.json`
  doesn't invalidate it either. A hit also needs `crop-cache.dat` (~2 MB): without it the game
  still loads all 4752 base bitmaps (warm ~23 s instead of ~14 s). `play.py` keeps both files in
  the per-user cache (`%LOCALAPPDATA%\factorio-modding-skill\atlas-cache\`), seeds each sandbox
  from there (crop-cache falls back to the player's own), hardlinks the big file, and copies both
  back when the game rewrote them (it does that after a Factorio update or a graphics-settings
  change). `crop-cache.dat` holds a crop rectangle per sprite sheet and the game **never checks
  it again**: a pixel edit is fine (the rect doesn't depend on pixels — it was unchanged in a
  fresh recompute), but after resizing a PNG the old rect was still reused (`151x146` stayed
  after padding the sheet to `155x150`), which can clip the new area. So `play.py` records the
  dimensions of every mod PNG in `crop-cache.fingerprint` and, when a PNG was resized since the
  last run, deletes the stored `crop-cache.dat` (and skips the player's copy) so the game
  regenerates it (~30 s once). Measured: first run ~25–28 s,
  later runs ~9–12 s to a loaded scenario (~17 s with audio). `--no-atlas-cache` and `--audio`
  switch the shortcuts off; `cache-prototype-data=true` (experimental) had no measurable effect.
  `--keep` keeps the sandbox, Ctrl+C stops waiting and leaves the game and sandbox in place.
- Steam builds: when started outside Steam, Factorio calls Steam's restart API
  (`Steam requires game restart, restarting...`) and Steam pops its "launch with custom
  parameters" confirmation every time — Steam has no setting to turn that dialog off. `play.py`
  avoids the restart entirely: it writes `steam_appid.txt` (`427520`) into the sandbox, starts the
  game with that as working directory and sets `SteamAppId` / `SteamGameId` to `427520`
  (verified on 2.1.28: no restart line, no dialog). If the restart does happen, the first process
  exits at once, so kill nothing there — the script waits for the game process by its command line.
- `--scenario` runs the scenario's `control.lua` with a real player: `script.finish_test()` does
  nothing outside `--test-scenario`, so the window stays open for you to see and click (e.g. the
  `info-panel` scenario's Close button).
- In freeplay, the console (`~`) helps: `/c game.player.force.technologies["my-tech"].researched = true`
  unlocks a technology, `/c game.player.insert{name = "my-item", count = 10}` gives items,
  `/editor` or `/cheat` for test setups. `log("...")` lines and errors go to the sandbox log the
  script prints at the end.
- **Hot reload of scripts**: in a single-player game the console command `/c game.reload_mods()`
  reloads all mods "like saving and loading": `control.lua` top-level runs again, `on_load` fires
  and `storage` is kept (verified headless on 2.1.28: call succeeds, `on_load` re-runs, a value in
  `storage` survives). It only reloads scripts — edits to `data.lua` prototypes, `settings.lua` or
  graphics still need a restart / save reload (the community reports this; it does nothing in
  multiplayer and `/c` disables achievements for that save). `game.reload_script()` does the same
  for a scenario script. With the fast headless loop (`lint.py` → `test.py`) a fresh process is
  usually quicker than hot reloading by hand.
- Breakpoints: with the FMTK VS Code extension installed (see `editor-tooling.md`), a launch
  configuration `{"type": "factorio", "request": "launch", "name": "Factorio", "factorioArgs":
  ["--load-scenario", "<mod>/<scenario>"]}` in `.vscode/launch.json` debugs the windowed game over
  the game's built-in DAP server (`--dap`, 2.1+); FMTK picks up the workspace's mods folder (its
  own suggested layout: open the Factorio `mods` folder as workspace, mods as subfolders).

## Reading failures

The harness classifies every log entry and prints the most useful line first:

| Log text | Meaning |
|---|---|
| `Error Util.cpp:81: The mod ... caused a non-recoverable error.` + `Error while running event mod::event` + Lua message + traceback | runtime Lua error; the `where` is the top mod frame (`file:line`) |
| `Error while loading recipe prototype "x" ...` | data-stage error in a prototype (the message says what is wrong) |
| `Warning PrototypeLoader.cpp:...: Value ROOT.item.x.stack_sise was not used.` | misspelt / unknown prototype property — the game exits 0, the harness counts it as an error unless `--allow-unused` |
| `Failed to load mod ...` / `Error ModManager.cpp` on the console | mod not loaded: broken `info.json`, missing dependency, syntax error in data stage |
| `[TEST] FAIL ...` | a mod check reported a failure (name + detail are printed) |

Exit code 0 from Factorio proves almost nothing on its own — unused-property warnings and some
load failures print errors while still exiting 0. Always let the harness scan the log (it also
scans the console output, because some load errors only appear there).

To debug by hand: re-run with `--keep`, open the printed sandbox folder and read
`write/factorio-current.log`.

## Evidence levels — what you may claim

Borrowed from probe methodology; report honestly:

1. **Verified in this session** — `lint.py`, `check-data` and `run-tests` passed on the installed
   game version (state the version from `env.py`).
2. **Contract verified, behaviour not run** — the API names/signatures were confirmed with
   `scripts/lookup.py <Symbol> --member <name>` against the official API JSON for that version,
   but no game run covers the behaviour yet.
3. **Documented only** — taken from a reference file or the wiki; not checked on this install.
4. **Unverified / guessed** — do not present this as fact; check it or say so.

Never report "works" from category 2–4. If a test cannot run (no game installed, GUI-only feature),
say so explicitly. A probe failure (bad harness, missing flag) is not a mod failure — fix the probe first.

## Testing with a player: `test-scenario`

`run-tests` has no player, so `player.gui.*` code never executes there. The game's own test mode
fixes that: `factorio --test-scenario <mod>/<name>` loads a scenario headless **with player 1**,
and the scenario ends with `script.finish_test(passed)` (game exits 0 on pass, 1 on fail).
`scripts/test.py test-scenario MOD_DIR SCENARIO [--ticks N] [--arg STRING]` wraps it:

- A scenario is `<mod>/scenarios/<name>/control.lua` (its files are `__level__/control.lua` in the
  log). The mod's own `data.lua` and `control.lua` load as usual — their `[TEST]` lines appear in
  the same run.
- Player 1 exists from the first tick (`on_player_created` fires with `player_index = 1`); it does
  **not** exist yet at `on_init` time. Wait for it in `script.on_nth_tick(1, ...)` and unregister.
- GUI elements are created for real and the tree/validity can be asserted, but nothing is drawn;
  appearance still needs a human. `player.gui.screen["name"]` — bracket access for names with `-`.
- **GUI events cannot be raised**: `script.raise_event(defines.events.on_gui_click, ...)` fails with
  "can't be raised through script". Write the handler as a named local function, register it with
  `script.on_event` and call it directly in the test with an event-shaped table
  `{player_index = player.index, element = button}` (see `examples/selftest-mod/scenarios/gui-smoke/control.lua`).
- `--test-ticks N` is a safety net: if the scenario never calls `finish_test`, the game still exits
  0. The harness therefore requires the log line `Test passed` and reports "did not call
  script.finish_test(passed) within N ticks" otherwise.
- `--arg STRING` is readable in the scenario as `script.test_arg` (`--test-arg` in the game flags).
- `--save FILE` runs `factorio --test-save FILE` instead of a scenario: the save is copied into
  the sandbox and loaded; the mod's own script calls `script.finish_test(passed)` (it runs from
  `on_load`/tick handlers; `script.test_arg` works too). Verified on 2.1.28: a save created with
  `--create` gave `Test passed at tick 1`, exit code 0. Use it for load/on_load/migration paths.
- `python scripts/test.py check MOD_DIR` runs check-data, run-tests and then **every scenario**
  under `scenarios/` automatically (prints `--- scenario '<name>' ---` before each).
- Do not ship `scenarios/` in the release zip (see `publishing.md`).

## What headless runs cannot check

- **Sprites and icons**: `--dump-data` does not load sprite files, so a missing PNG or a wrong
  `icon_size` passes `check-data`. Verify visually in game, or at least check that paths exist in
  `data/base/...` or your mod folder.
- **GUI appearance**: `test-scenario` proves the GUI code runs and the element tree is right, but
  nothing is rendered — layout, colours and hover effects still need a human in game.
- **Multiplayer / desyncs**, real input, rendering (`rendering.*` draws nothing without a display).
- For these, tell the user exactly what to click/see in game, or test with a real game session.

## Debug helpers

- `log(...)` writes to `factorio-current.log` (use `serpent.line(t)` for tables).
- `log("[TEST-INFO] ...")` for diagnostic lines that the harness ignores.
- In-game console for manual testing: `/c ...`, `/sc ...` (see `console-and-debug` facts in `pitfalls.md`).
- `script.active_mods["base"]` / `prototypes` are reliable ways to branch on version/content at runtime.

Related files: `pitfalls.md`, `api-lookup.md`, `publishing.md`.
