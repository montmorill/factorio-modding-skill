---
name: factorio-modding
description: >-
  Create, modify, test, debug and publish Factorio 2.1 mods (base game): Lua prototypes and the
  data stage (data.lua, data-updates.lua, data-final-fixes.lua, data:extend, data.raw,
  settings.lua), the runtime stage (control.lua, storage, events, on_init, on_load,
  on_configuration_changed), GUIs, trains and rail signals, circuit networks, rendering, locale,
  migrations, changelog and Mod Portal publishing. Also use when a mod fails to load or errors at
  runtime, or when an exact API contract is needed (LuaEntity, LuaSurface, LuaBootstrap,
  defines.events): look it up in the official API JSON instead of guessing. Triggers on Factorio
  mod, info.json, data.lua, control.lua, prototype, recipe, technology. Targets Factorio 2.x
  (2.1 stable); base game only.
---

# Factorio modding (2.1, base game)

Validated against **Factorio 2.1.28** (stable, 2026-12). Tooling tested on Windows + Steam; it
also locates standalone and Linux/macOS installs. **Space Age / DLC content is not covered yet** —
for DLC contracts use `scripts/lookup.py` and the official docs.

## Rules that are never skipped

1. **Never state an API name, signature, field or event payload from memory.** Run
   `python scripts/lookup.py <Symbol> [--member <name>]` (exact JSON for the player's installed
   version) or fetch the official page listed in `references/api-lookup.md`.
2. **Verify in the real game before saying a mod works:** `lint.py` → `test.py check-data`
   → `test.py run-tests`, all passing on the installed game. Name the version you tested on.
3. **Exit code 0 is not success.** Unknown prototype properties are logged as warnings while the
   game still exits 0; the harness treats them as errors. Always read the scanned log.
4. **Never touch the player's saves, mods or settings.** Tests run in a throwaway sandbox with its
   own `config.ini`, `write-data` and `mods` folder (see `env.py`). Other people's mods are read-only.
5. **Say what was verified and what was not** (evidence levels in `references/testing.md`).
   Docs-only or guessed facts must be labelled as such.
6. **Never print, log or commit tokens**; publishing/uploading to the Mod Portal happens only when
   the user explicitly asks.

## Environment and tools

Everything runs on Python 3.9+ (standard library only, no pip install). `scripts/` is this skill's
`scripts` folder; `MOD_DIR` is the mod folder that contains `info.json`.

| Command | Purpose |
|---|---|
| `python scripts/env.py` | show detected install, version, DLC, mods folder, cache |
| `python scripts/lookup.py LuaEntity --member destroy --brief` | exact API contract from official JSON (uses the installed game's `doc-html/` JSON when present, else downloads and caches the version's snapshot) |
| `python scripts/lookup.py --grep split --stage runtime` | find a symbol name you only remember partially |
| `python scripts/lookup.py defines --member inventory` | enumerate `defines.*` values |
| `python scripts/lint.py MOD_DIR` | static lint: info.json, JSON, locale parity, FMTK-aligned changelog, Factorio-specific 2.1 Lua smells; also a fallback for `global.*`/`os./io.`/`entity.active =`/`minable =` when selene is not installed |
| `python scripts/typecheck.py MOD_DIR [--gen]` | optional static type check (lua-language-server + FMTK type library): catches misspelt fields, unknown event fields, nonexistent `defines.*` and undefined globals without launching the game; exit 2 when the tooling is missing |
| `python scripts/lualint.py MOD_DIR` | optional general Lua lint (selene + a Factorio standard library, `templates/selene/`): undefined/unused variables, duplicate keys, same-condition if/elseif, empty loops, parse errors; rules overridable in `MOD_DIR/selene.toml`; exit 2 when selene is unavailable |
| `python scripts/newmod.py PATH [--name NAME] [--title TITLE] [--claude] [--selene]` | create a new mod folder from `templates/new-mod/` (renames the locale file, fills in the placeholders/info.json/README/changelog date; `--claude` writes a filled `CLAUDE.md`, `--selene` copies `templates/selene/`; the result passes `lint.py`) |
| `python scripts/doccheck.py` | optional doc check: every `Lua*` name and `defines.*` reference in SKILL.md, README.md and references/*.md must exist in the installed version's API JSON (catches doc drift); skip when no API JSON is available; never blocks the default loop |
| `python scripts/fmtk.py [MOD_DIR]` | FMTK status + install guide (exit 2 when FMTK is missing); with MOD_DIR runs FMTK's own LSP diagnostics over `changelog.txt` and `locale/*.cfg` — the "is fmtk happy?" check |
| `python scripts/test.py check-data MOD_DIR [--expect TYPE/NAME] [--dump-to FILE]` | data stage: `--dump-data` with the mod loaded |
| `python scripts/test.py run-tests MOD_DIR [--ticks N]` | control stage: `--create` + `--benchmark`, reads `[TEST]` lines |
| `python scripts/test.py test-scenario MOD_DIR SCENARIO [--ticks N] [--arg S]` | headless **with a player**: runs `<mod>/scenarios/<SCENARIO>/control.lua`; scenario ends with `script.finish_test(passed)`; use for GUI / player code. `--save FILE` runs `--test-save` on a save instead |
| `python scripts/test.py check MOD_DIR` | check-data + run-tests + every scenario under `scenarios/`, in one go |
| `python scripts/test.py scan-log FILE` | parse any `factorio-current.log` without the game |
| `python scripts/play.py MOD_DIR [--scenario NAME \| --new-game \| --save FILE]` | for humans: open the windowed game in an isolated sandbox (main menu by default, or straight into a scenario / freeplay map / save). Uses a compressed sprite-atlas cache (~335 MB, warm start ~10 s vs ~25 s cold) and `--disable-audio` (`--no-atlas-cache`, `--audio` to turn off); waits until you close it, then prints `[TEST]` lines and errors |

Environment: `FACTORIO_ROOT` / `FACTORIO_DATA` override detection; `HTTPS_PROXY` (e.g.
`http://127.0.0.1:7897`) is needed for the first API JSON download behind a proxy. Downloaded
snapshots are cached in `%LOCALAPPDATA%\factorio-modding-skill\api\<version>\` (Windows) or
`~/.cache/factorio-modding-skill/api/<version>/`.

**Editor tooling (optional, but recommend it):** when the user edits mods in an editor and has no
FMTK yet, recommend installing **FMTK** — `justarandomgeek.factoriomod-debug` plus `tangzx.emmylua`
(`code --install-extension justarandomgeek.factoriomod-debug`, `code --install-extension tangzx.emmylua`,
or `npm i -g factoriomod-debug` for CLI-only) and point them to `references/editor-tooling.md` for
setup. If FMTK is already installed, keep it happy: `python scripts/fmtk.py MOD_DIR` must report no
changelog/locale diagnostics, and `python scripts/typecheck.py MOD_DIR` uses the FMTK type library.
Both exit 2 when the tooling is absent — that is a skip, not a failure.

## The loop

1. `python scripts/env.py` — note the game version (e.g. 2.1.28).
2. New mod? `python scripts/newmod.py PATH --claude --selene` (copies `templates/new-mod/`,
   already passes all checks, and fills in names). Examples to copy from: `examples/selftest-mod/`
   (testing conventions, GUI scenario) and `examples/crystal-furnace/` (content mod: items, recipes,
   deep-copied furnace, technology, derived graphics). Project rules template: `templates/CLAUDE.md`.
3. Look up every API you are about to use with `lookup.py`; read the fitting reference file (table below).
4. Data stage: write `data.lua` / `prototypes/*.lua`; run `lint.py` and `check-data --expect ...`.
   Where the tooling is installed, `typecheck.py MOD_DIR` (types, undefined globals) and
   `lualint.py MOD_DIR` (general Lua lint via selene) give real diagnostics; exit 2 = skipped, not a failure.
5. Control stage: write `control.lua` with `[TEST] PASS|FAIL` checks (see `references/testing.md`); run `run-tests --ticks N`.
6. Fix the first reported error, re-run. Repeat until `lint.py`, `check-data` and `run-tests` pass.
7. Package and publish per `references/publishing.md` (only when asked).

## Where to read what

| Task | Read first |
|---|---|
| API name/signature/field, event payload, defines, official URLs | `references/api-lookup.md` |
| Prototypes, `data:extend`, settings, info.json, dependencies, migrations | `references/data-stage.md` |
| `control.lua`, `storage`, events, lifecycle callbacks, remote interfaces | `references/runtime-stage.md` |
| GUIs (LuaGuiElement, GUI events) | `references/gui.md` |
| Trains, schedules, interrupts, rail signals, building rails by script | `references/trains.md` |
| Circuit network, combinators, reading signals in Lua | `references/circuit-network.md` |
| rendering.* draw calls, map tags, render objects | `references/rendering.md` |
| Locale `.cfg`, LocalisedString, placeholders | `references/locale.md` |
| **Any Lua code you are about to write** — verified traps | `references/pitfalls.md` |
| Headless tests, `[TEST]` convention, failure reading, evidence levels | `references/testing.md` |
| Package, changelog, thumbnail, Mod Portal upload, licensing | `references/publishing.md` |
| Porting a 2.0 mod to 2.1 | `references/migration-2.0-to-2.1.md` |
| Ratios, formulas, hard limits (belts, power, pollution, …) | `references/mechanics.md` |
| Editor tooling: FMTK, Lua stubs for LuaLS/EmmyLua, `factorio --dap` debugger | `references/editor-tooling.md` |

## Facts you need in every task

- **Stages, in order:** settings (`settings.lua` → `settings-updates.lua` → `settings-final-fixes.lua`)
  → prototype/data (`data.lua` → `data-updates.lua` → `data-final-fixes.lua`) → runtime (`control.lua`).
  Each round runs across all mods in load order before the next round starts. Lua state from the
  data stage is discarded when it ends.
- **`setting_type` values (2.1):** `"startup"`, `"runtime-global"`, `"runtime-per-user"` — anything
  else (e.g. `"runtime"`) is invalid. Startup settings are read in `data.lua` via `settings.startup[name].value`.
- **2.1 recipe fields:** `categories = {"crafting"}` is a table; `category = "crafting"` is rejected.
- **`storage`** is the per-mod persistent table (renamed from `global` in 2.0). LuaObject references
  are allowed, functions are not; plain Lua locals do not survive save/load.
- **Lifecycle:** `on_init` (new save), `on_load` (every load — `game` is unavailable and `storage`
  is read-only), `on_configuration_changed` (mod added/updated on an existing save). Use
  `script.on_event` / `script.on_nth_tick`, and check `.valid` on stored LuaObjects.
- **Read-only views at runtime:** `prototypes.item["x"]`, `script.active_mods`, `defines.*`.
- **Tests report through the log:** `log("[TEST] PASS <name>")` / `log("[TEST] FAIL <name>: <detail>")`.
  `run-tests` requires at least one result; a mod with no `[TEST]` lines fails.

## Honesty about sources

Facts in `references/` are marked where their verification is known. Items tagged *verified on
2.1.28* were run against the real game during the creation of this skill; *contract-checked*
means the API names were checked against the 2.1.28 API JSON; the rest is documentation-level and
must be re-checked with `lookup.py` or the game when it matters. When sources disagreed, the
official API JSON / the game won.

Third-party material: see `THIRD_PARTY_NOTICES.md`.
