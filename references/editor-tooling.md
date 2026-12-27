# Editor tooling: Lua stubs, language servers, debugger (DAP)

Scope: Factorio 2.1.x (base game). Condensed from the editor-tooling research note (2026-12-27,
based on 2.1.28; kept locally in `.research/factorio-editor-tooling.md`, not tracked); facts marked
**[verified here]** were re-checked on the installed 2.1.28 (Steam, Windows) while writing this
file. Everything else is from that note and its sources — re-check when it matters.

This skill does not need any of this to verify mods (the headless harness in `testing.md` proves
behaviour). Editor tooling is for type-checking, completion and interactive debugging.

## TL;DR

- **De facto standard: FMTK** — `justarandomgeek/vscode-factoriomod-debug` (MIT; npm package
  `factoriomod-debug` with the `fmtk` CLI + the VS Code extension). Generates Lua type libraries
  from the official API JSON, runs the debugger, validates JSON schemas (`info.json`, migrations,
  map settings), provides a locale/changelog language server and packaging/publishing hooks.
- **Debugger since 2.1 is built into the game: `factorio --dap`** (DAP server; API class
  `LuaDebugAdapter`). 2.0.x has no `--dap`; there the old mod-based debugger is used
  (`--enable-unsafe-lua-debug-api --instrument-mod debugadapter`).
- **The raw material for stubs is the official API JSON**: `runtime-api.json` + `prototype-api.json`
  from `<install>/doc-html/` **[verified here: a Steam 2.1.28 install ships both, identical to the
  online files]** or `https://lua-api.factorio.com/<version>/`.
- **FMTK moved from LuaLS (sumneko) to EmmyLua** (its 2.1.8 changelog: "All sumneko/luals users
  should migrate to emmylua"). LuaLS still works but is no longer the recommended path.
- There is no official standalone "Factorio language server": the pattern is always
  *generate stubs -> feed a generic Lua LSP*.

## Install FMTK (recommended — guide the user to it)

FMTK is the recommended editor setup for Factorio modding. When the user edits mods in an editor
and has no FMTK yet, recommend it and offer the exact steps (or run them when asked):

```
# VS Code (recommended, full feature set):
code --install-extension justarandomgeek.factoriomod-debug
code --install-extension tangzx.emmylua            # Lua client for the FMTK type library
# CLI-only / any editor (fmtk + fmtk lsp):
npm install -g factoriomod-debug                   # or: npx --yes --package factoriomod-debug fmtk ...
```

After installing, make it ready:

1. Open the mod folder (or the Factorio `mods` folder as the workspace root — FMTK's own suggested
   layout, it finds `mod-list.json` there) in VS Code and pick the Factorio version in the status
   bar (`factorio.selectVersion`); that generates the type library for the installed game.
   Without VS Code: `python scripts/typecheck.py MOD_DIR --gen` runs `fmtk docs` for you.
2. Keep `changelog.txt` at the mod root and locale files under `locale/<lang>/*.cfg` — the FMTK
   language server checks both live and offers quick fixes.
3. `python scripts/fmtk.py` reports what is installed; `python scripts/fmtk.py MOD_DIR` runs FMTK's
   own diagnostics headless (see below).

### What FMTK's language features cover

`fmtk lsp` (started automatically by the VS Code extension with `--stdio`, or by hand elsewhere) is
the only LSP FMTK itself ships. It serves three document types:

| Document | Capabilities |
|---|---|
| `factorio-changelog` (`changelog.txt`) | diagnostics (version/date/category/entry rules, duplicate entries, `separator.missing`, `separator.length`, `separator.extra`, `category.nonstandard`, …), document outline, Code Actions with quick fix / fix all, syntax highlighting, snippets |
| `factorio-locale` (`**/locale/*/*.cfg`) | diagnostics (`error.unknown`, `section.duplicate`, …), related information, hover, document outline, Code Actions with quick fix / fix all, Document Color (picker for `[color=...]`), syntax highlighting, snippets |
| `lua` (locale features only) | completion of locale keys inside Lua string literals and Go To Definition from a key in Lua to its `.cfg` entry. **Not** a Lua type checker / API completion — that is a third-party Lua LSP with the FMTK type library |

Lua type support is not an FMTK LSP: FMTK only generates the type library (`fmtk docs`, alias
`luals-addon`) that is fed to EmmyLua (current recommendation) or LuaLS / `sumneko.lua` (legacy).
JSON Schema validation (completion + validation inside VS Code's built-in JSON service, not a
separate LSP) covers: mod-root `info.json` and `data/**/info.json`, `tests/**/info.json`,
`locale/*/info.json`, `scenarios/*/description.json`, `campaigns/*/description.json`,
`migrations/*.json`, `map-settings.json`, `map-gen-settings.json`, `server-settings.json` (and
`*.example.json` variants) — including 2.1 migration types, dependency strings (with the `+`
recommended prefix) and `info.json#/package` fields.

Neovim (from `fmtk`'s `doc/language.md`): set custom filetypes `factorio-changelog` (for a
`changelog.txt` next to an `info.json`) and `factorio-locale` (for `.*/locale/.*/.*%.cfg`), then:

```lua
cmd = { 'npx', '--yes', 'factoriomod-debug', 'lsp', '--stdio' },
filetypes = { 'factorio-changelog', 'factorio-locale', 'lua' },
root_dir = lspconfig.util.root_pattern('changelog.txt', 'info.json'),
```

## What makes FMTK "happy"

A mod is FMTK-happy when the editor shows no diagnostics and all of FMTK's features find what they
expect. Checklist (all verified on the bundled templates and example with FMTK 2.1.9):

- **Layout**: `info.json` at the mod root; `changelog.txt` at the mod root; locale files under
  `locale/<lang>/<name>.cfg`; `migrations/<version>.json` valid against the schema. The FMTK
  workspace recipe is: open the Factorio `mods` folder as workspace root, each mod checked out as
  a direct subfolder (the debugger then finds `mod-list.json` and configures `modsPath`).
- **`changelog.txt` grammar**: a separator line of at least 10 dashes first, blocks of
  `Version: x.y.z` + `Date: YYYY-MM-DD`, standard category names (`Features:`, `Bugfixes:`,
  `Changes:`, …) indented 2 spaces, entries indented 4 spaces starting with `- `, no duplicate
  entries. `fmtk.py` / the `fmtk version` and `fmtk datestamp` commands can maintain the version
  and date.
- **Locale `.cfg`**: `[category]` sections, `key=value` lines (continuation lines indented),
  no duplicate sections, no stray lines. Locale keys used in Lua strings get completion and
  Go To Definition.
- **Type library**: generated for the installed game version (all library subdirs —
  `runtime/`, `runtime-api/`, `prototype-api/`, `data/`, `base/`, `core/`, `lua/`,
  `mod-settings/` — on the Lua client's library path; `typecheck.py` writes that config), with
  `Lua 5.2` and `io`/`os`/`coroutine` builtins disabled (FMTK's generated `config.json` does this
  for VS Code; stand-alone configs must repeat it).
- **Lua client**: `tangzx.emmylua` (current); `sumneko.lua` still works (legacy path);
  `xuhuanzy.emmylua-luals` is deprecated — do not recommend it.
- **Re-check headless**: `python scripts/fmtk.py MOD_DIR` runs `fmtk lsp --stdio` over
  `changelog.txt` and every `locale/*/*.cfg` and prints the same diagnostics as the editor.
  `examples/selftest-mod` and `templates/new-mod` produce **0 diagnostics**; a malformed changelog
  gives `Missing separator (separator.missing)` and `Non-standard category name`, a broken locale
  gives `Invalid Line (error.unknown)` and `Duplicate Section (section.duplicate)`.

## DAP in one paragraph

Debug Adapter Protocol: the editor (DAP client: VS Code, Neovim `nvim-dap`, IntelliJ, Zed) talks
JSON to a Debug Adapter, which translates requests (`initialize`, `launch`/`attach`,
`setBreakpoints`, `continue`, `next`, `stackTrace`, `scopes`, `variables`, `evaluate`) into real
debugger actions and sends events (`stopped`, `output`, `terminated`). `factorio --dap` is the
adapter process, not the game: the actual game is started by the `launch` request's `factorioArgs`.
`--dap` is present in the 2.1.28 `--help` **[verified here]**; a direct DAP handshake probe from this
skill did not get a response within 60 s (not verified — use FMTK or a real client).

### Game built-in DAP (2.1+)

- Launch request arguments: `factorioArgs` (string[], game command line for the session, e.g. mod
  directory), `followSymlinks` (default true), `hookDebugConsole` (2.1.10+, also debug code typed in
  the Debug Console), `trace` (writes `dap-trace.log`), `tags` (arbitrary session label).
- Lua global `debugadapter` (visible in all stages): `print(...)`, `breakpoint(mesg?)`,
  `describe_field(name, value)` -> `DebugVariable`, `start_profile{show_hook_events?}` /
  `stop_profile()` (results in `script-output`; DAP `startProfile`/`stopProfile` requests), read-only
  `tags`, `valid`, `object_name`.
- Metatable hooks for custom views: `__tostring(self)`, `__debugcounts(self)` ->
  `{indexedVariables, namedVariables}` (needed for paging big tables, otherwise the client locks
  up), `__debugchildren(self, filters)` -> `DebugVariable[]`.
- Limits: single session, not for multiplayer, line numbers refer to generated Lua (transpiled
  languages need their own sourcemap).
- Version caveat: docs say "New since 2.0.77", but the 2.0.77 binary rejects `--dap`
  ("Option 'dap' does not exist") — it needs 2.1+.

### Legacy debugger (<= 2.0.x)

- `--enable-unsafe-lua-debug-api --instrument-mod debugadapter` (Instrument Mode hooks all mods
  automatically). Without Instrument Mode, put `require('__debugadapter__/debugadapter.lua')` at the
  top of the stage files and lose break-on-exception. Steam builds need `steam_appid.txt` (content
  `427520`) next to the binary directory.
- Lua interface `__DebugAdapter`: `print(expr, alsoLookIn)`, `breakpoint(mesg)`, `terminate()`,
  `defineGlobal(name)`, `raise_event(event, data, modname)`, `stepIgnore(func)`, `restart()`, `tags`.
  Custom views: `__debugline`, `__debugtype`, `__debugchildren` (and `__debugvisualize` with
  `hediet.debug-visualizer`).
- `__DebugAdapter` does not exist in the 2.1 built-in adapter.

### Command-line flags useful for development / CI

All of the following appear in the 2.1.28 `--help` **[verified here]**.

| Flag | Purpose |
|---|---|
| `--mod-directory PATH` | mod directory |
| `--enable-unsafe-lua-debug-api` | enable unsafe functions of Lua's `debug` library |
| `--instrument-mod NAME` | Instrument Mode debugger mod |
| `--dap` | run the built-in Debug Adapter (2.1+) |
| `--enable-lua-udp PORT` | enable `helpers.send_udp()` / `helpers.recv_udp()` |
| `--test-scenario [MOD/]NAME` | load a scenario headless **with a player**, run until the script calls `script.finish_test(passed)`; exit 0 pass, 1 fail/error |
| `--test-save FILE` | same, loading a save |
| `--test-ticks N` | for the two above: exit 0 after N ticks if the test did not finish |
| `--test-arg STRING` | string the scenario reads as `script.test_arg` |
| `--dump-data` / `--check-unused-prototype-data` | export `data.raw` JSON; warn on unused prototype fields |
| `--dump-icon-sprites` / `--dump-prototype-locale` | export icon PNGs / prototype names and descriptions |
| `--load-scenario` / `--load-game` / `--create` / `--until-tick` | scenario / save / new map / run to tick |
| `--benchmark FILE` (with `--benchmark-ticks`, `--benchmark-verbose timings`, `--benchmark-sanitize`) | benchmark |
| `--sync-mods` / `--map-gen-settings` / `--map-settings` / `--preset` / `--exchange-string` | map and save related |
| `--disable-audio` | no audio (faster startup) |
| `--verbose` / `--no-log-rotation` / `--console-log FILE` | logging |

## FMTK — Factorio Modding Tool Kit

Repository `justarandomgeek/vscode-factoriomod-debug` (MIT, branch `current`), npm `factoriomod-debug`
(current 2.1.x), CLI `fmtk`, Node >= 22.7, VS Code extension `justarandomgeek.factoriomod-debug`.

Features: debug adapter using the native `LuaDebugAdapter` (debug type `factorio`; the old
`factoriomod` type is deprecated), EmmyLua type-library generation, JSON schemas for `info.json`
/migrations/map settings, locale and changelog language services, packaging/publishing hooks
(`info.json#/package`: `datestamp`, `compile`, `prepackage`, `version`, `prepublish`, `publish`,
`postpublish`, `ignore`), prototype cache, `script.dat` viewer, mod manager.

### `fmtk` CLI essentials

```
npm i factoriomod-debug
npx fmtk docs <outdir> -o 2.1.28                      # download the API JSON for a version
npx fmtk docs <outdir> -d <runtime-api.json> -p <prototype-api.json>   # offline, from doc-html
# add --pdump <data-raw-dump.json> --sdump <mod-settings-dump.json> for exact prototype-name types
npx fmtk lsp                                          # locale/changelog LSP server for any editor
```

`-d` and `-p` must come as a pair. `fmtk docs` writes a library tree (on the order of 1,100+ files).

### Type library conventions (what the generated annotations expect)

- `defines.*` members are opaque typed enum values; events are `EventData.on_<event_name>` payload
  classes and `script.on_event` is overloaded per event ID with a matching handler type.
- Prototype API types live in the `data.*` namespace; `LuaObject.object_name` is the union of all
  LuaObject class names.
- With prototype dumps, `data.ThingName` knows real prototype names and `LuaPrototypes` dictionaries
  get known keys.
- `storage` is per-mod but EmmyLua does not know that; put this at the top of every file using it:

  ```lua
  ---@namespace YourMod
  ---@type Storage
  storage = storage --[[@as Storage]]
  ```

  then define `YourMod.Storage` normally. Remote interfaces are declared as partial members of
  `LuaRemote.InterfaceMap`:

  ```lua
  ---@class (partial) LuaRemote.InterfaceMap
  ---@field my-interface MyMod.RemoteInterface
  ```

## Other editors and tools

| Tool | Notes |
|---|---|
| `hgschmie/intellij-factorio` (FDE) | IntelliJ plugin: EmmyLua2 per mod, locale/changelog, `info.json` schema, direct `factorio --dap` debugging, profiler flame graph, packaging. Uses the FMTK CLI to generate types. No LuaLS support. |
| `hgschmie/factorio-core-libs` | hand-maintained annotations for Factorio's Lua core libraries (LuaLS/EmmyLua). |
| `bry-guy/factorio-lsp-plugin` | Go, small: downloads the two API JSONs and generates LuaLS definitions. Low maintenance. |
| `factorio-rs` | Rust->Lua toolchain; `factorio-rs dap` proxies DAP and maps Lua positions back to Rust via sourcemaps (needs 2.1+). Falls back to FMTK on 2.0.x. |
| `Techrocket9/fklua-mod-toolkit` | FMTK fork for FkLua projects. |
| `echochamber.factorio-menu-designer` | Open VSX extension for `*.fui.lua` GUI preview + diagnostics. |
| `Krealle/luals-check-action` | GitHub Action running LuaLS checks in CI. |
| `selene` (Kampfkarren/selene) | Fast standalone Lua linter (Rust, single binary). Not Factorio-aware by default, but a custom standard library (`templates/selene/factorio.yml`: Lua 5.2 base + Factorio globals) and per-rule severity config (`selene.toml`, `[rules]`) make it useful; this skill wraps it in `scripts/lualint.py`. Official release has Lua 5.2 syntax features compiled out (`goto` → parse error). When selene is absent, `lint.py` falls back to regex checks for `global.*`, `os./io.`, `entity.active =` and `minable =`. |

Neovim: generate the library with `fmtk docs` and add it to the LSP's `workspace.library` (LuaLS)
or use an EmmyLua client; `nvim-dap` has no built-in Factorio adapter entry — configure one by hand
for `factorio --dap`. Zed: only via factorio-rs. VS Code: the FMTK extension is the complete path.

## Known issues (as of the research note, 2026-12)

- FMTK issue #223: `--dap` missing in 2.0.77 — needs 2.1+.
- FMTK issue #209: launch config `"type"` renamed `factoriomod` -> `factorio` (FMTK 2.1.3+); keep
  extension and Factorio versions matched.
- FMTK issue #239: FMTK 2.1.9 + EmmyLua 0.9.41 + "online latest" (2.1.25) can throw `No factorioPath`
  and skip writing `.luarc.json`. Workaround: `"factorio.workspace.manageLibraryDataLinks": false`
  or use a local install. (With 2.1.28 installed locally, prefer the local `doc-html` JSON.)
- EmmyLua issue #1166: Factorio strips parts of the Lua standard library (`io`/`os`, parts of
  `package`/`debug`); the analyzer cannot swap the stdlib per library yet. Workaround:
  `--load_stdlib false` plus your own replacement library.
- `xuhuanzy.emmylua-luals` is deprecated; `theo.emmylua` is an old fork — use
  `emmylua-analyzer-rust` clients.
- Steam builds: legacy debugger needs `steam_appid.txt`; VS Code extension downloads need access
  to `*.gallerycdn.vsassets.io` / `*.gallery.vsassets.io` (proxy or `code --install-extension <file>.vsix`).

## How this skill uses these facts

- `scripts/lookup.py` reads the installed game's `<install>/doc-html/<stage>-api.json` when its
  version matches, so contract lookup works offline; otherwise it downloads and caches the JSON.
- `--test-scenario` / `--test-save` (see `testing.md`) are the game's own headless test entry point
  **with a player** and `script.finish_test(passed)` deciding the exit code. `test.py
  test-scenario MOD_DIR NAME` wraps `--test-scenario` (player exists from the first tick, GUI events
  cannot be raised through script, `--test-ticks` timeout exits 0 and is therefore treated as
  unfinished); use it for GUI and other player-dependent code. `run-tests` uses `--create` +
  `--benchmark` (no player).
- `scripts/fmtk.py` is the FMTK guide and gate: without arguments it reports what FMTK tooling is
  installed (VS Code extension, `fmtk` CLI, EmmyLua/LuaLS clients, lua-language-server, type
  library) and, when FMTK is missing, prints the install commands above (exit 2). With
  `MOD_DIR` it starts `fmtk lsp --stdio` itself (from the extension's `dist/fmtk-cli.js` via
  `node`, `fmtk` on PATH, or `npx`) and fails on any Error/Warning diagnostic in `changelog.txt`
  or `locale/*/*.cfg` — "is fmtk happy?" as a command.
- `scripts/typecheck.py MOD_DIR` is this skill's optional bridge into that toolchain: it runs
  lua-language-server (from the `sumneko.lua` VS Code extension or PATH) with an FMTK type library
  (`--gen` builds one via `npx --yes --package factoriomod-debug fmtk docs ...`, offline from
  `doc-html` when present) and reports `file:line [Warning] ...`. Missing tooling means exit code 2
  (skipped), never a failure. `lint.py` stays dependency-free and only lints what regexes can catch.

Related files: `testing.md`, `api-lookup.md`, `pitfalls.md`.
