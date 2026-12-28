# factorio-modding — an agent skill for Factorio 2.1 modding

A Claude Code / agent skill (SKILL.md + references + scripts + templates + examples) for writing,
testing, debugging and publishing **Factorio 2.1 mods** (base game).

It takes the best verified material from nine community Factorio skills (see
`THIRD_PARTY_NOTICES.md`), rewrites it in English for Factorio **2.1.28**, and adds a toolchain
that was run against the real game:

- **Evidence first** — exact API contracts come from the official machine-readable API JSON for the
  installed version (`scripts/lookup.py`), never from memory.
- **Verified in the real game** — a headless sandbox runs `--dump-data`, `--create` and
  `--benchmark` on your Factorio install and scans the log (`scripts/test.py`).
- **Cross-platform, dependency-free** — Python 3.9+, standard library only, Windows-first
  (Steam, standalone, installer), also Linux/macOS.

## Requirements

- Factorio 2.1 installed locally (tested on **2.1.28**, Steam, Windows 11).
- Python 3.9+ (`python` on Windows, `python3` elsewhere). Standard library only.
- Network only when needed: `lookup.py` reads the API JSON shipped with the game
  (`<install>/doc-html/`); it downloads `https://lua-api.factorio.com/<version>/` only when that is
  missing or a different `--version` is requested. The optional helpers download FMTK (via npx)
  or selene once on first use. Behind a proxy set `HTTPS_PROXY=http://127.0.0.1:7897`.

## Install

**As a Claude Code plugin (recommended)** — the repo is also a plugin marketplace:

```
/plugin marketplace add montmorill/factorio-modding-skill
/plugin install factorio-modding@factorio-modding-skill
```

**As a plain skill folder** — this repository root **is** the skill folder (`SKILL.md`,
`references/`, `scripts/`, …). Put it into a skills directory under the name `factorio-modding`:

```sh
# personal (all projects)
git clone https://github.com/montmorill/factorio-modding-skill ~/.claude/skills/factorio-modding
# or per project
git clone https://github.com/montmorill/factorio-modding-skill <project>/.claude/skills/factorio-modding
# from a local checkout without git (tracked files only):
git archive HEAD | tar -x -C ~/.claude/skills/factorio-modding
```

Or point an agent at this folder directly. No build step, no dependencies.

## Quick start

```sh
python scripts/env.py                                      # what was detected
python scripts/lint.py examples/selftest-mod           # static lint (Factorio-specific, zero deps)
python scripts/test.py check examples/selftest-mod # data stage + control stage in game
python scripts/test.py test-scenario examples/selftest-mod gui-smoke --arg hello  # with a player
python scripts/lookup.py LuaEntity --member destroy --brief
python scripts/typecheck.py examples/selftest-mod          # optional: needs lua-language-server + FMTK library
python scripts/lualint.py examples/selftest-mod            # optional: selene + Factorio std (auto-downloads selene)
python scripts/fmtk.py                                    # is FMTK installed? (install guide if not)
python scripts/fmtk.py examples/selftest-mod              # optional: FMTK LSP changelog/locale diagnostics
python scripts/doccheck.py                                 # optional: API names in the docs exist in the 2.1.28 JSON
python scripts/play.py examples/selftest-mod --new-game    # open the real game with the mod (close window to return)
```

## Layout

```
SKILL.md                  entry point: rules, commands, routing table
references/               topic files loaded on demand
  api-lookup.md           how to query the official API JSON; official URL map
  data-stage.md           settings + prototype stages, data:extend, data.raw, info.json
  runtime-stage.md        control.lua, storage, events, lifecycle, remote interfaces
  gui.md                  LuaGuiElement and GUI events
  trains.md               trains, schedules, interrupts, rail signals
  circuit-network.md      circuit network and combinators
  rendering.md            rendering.* draw calls, map tags
  locale.md               locale .cfg, LocalisedString, placeholders
  pitfalls.md             verified traps: symptom -> cause -> fix
  testing.md              headless test loop, [TEST] convention, evidence levels
  publishing.md           packaging, changelog, thumbnail, Mod Portal, licensing
  migration-2.0-to-2.1.md porting 2.0 mods
  mechanics.md            ratios, formulas, hard limits
  editor-tooling.md       FMTK, Lua stubs (LuaLS/EmmyLua), the built-in --dap debugger, editor setups
scripts/
  doccheck.py             check API names in SKILL.md/README/references against the official API JSON
  env.py                  locate the game, detect the version, isolated sandbox
  fmtk.py                 FMTK status + install guide; FMTK LSP changelog/locale diagnostics
  lint.py                 static lint (info.json, JSON, locale parity, FMTK-aligned changelog, 2.1 Lua smells)
  lookup.py               exact API lookup from official JSON, per version, cached
  newmod.py               create a new mod folder from templates/new-mod (names filled in; --claude, --selene)
  play.py                 open the windowed game with a mod in an isolated sandbox (scenario / new game / save)
  lualint.py              optional general Lua lint: selene + Factorio standard library (templates/selene/)
  test.py                 check-data / run-tests / test-scenario (+ --save) / scan-log / check (+ all scenarios)
  typecheck.py            optional static type check (lua-language-server + FMTK type library)
templates/
  CLAUDE.md               project rules template for a mod repository
  new-mod/                minimal mod skeleton (passes all checks; README.md + placeholder thumbnail.png included)
  selene/                 selene config for Factorio: selene.toml + factorio.yml standard library
examples/
  selftest-mod/           minimal worked example: [TEST] checks for both stages
    scenarios/gui-smoke/  scenario for test-scenario: player + GUI frame + simulated click
  crystal-furnace/        content-mod example: items/recipes/deep-copied furnace/technology,
                          derived (re-coloured) graphics, 8 [TEST] checks, info-panel GUI scenario
                          (see examples/crystal-furnace/README.md)
```

## Verified during creation of this skill (Factorio 2.1.28, Steam, Windows)

- `examples/selftest-mod` and `templates/new-mod` pass `lint.py`, `check-data`, `run-tests`
  and (for the example) `test-scenario gui-smoke`. `examples/crystal-furnace` passes `lint.py`,
  `lualint.py`, `typecheck.py`, `fmtk.py` and `test.py check` (data stage + 8 in-game `[TEST]`
  checks + `info-panel` scenario with 12 checks), verified on 2.1.28.
- The harness correctly reports: a data-stage error (`category` on a recipe), a misspelt prototype
  property (`stack_sise`), a failing `[TEST]` check, a Lua runtime error with file:line,
  `script.finish_test(false)`, and a scenario that never calls `script.finish_test` within
  `--test-ticks` (the game exits 0 there; the harness still fails it).
- `test.py check` now also runs every `scenarios/*/control.lua`; `test-scenario --save FILE`
  wraps `--test-save` (verified on 2.1.28: `Test passed at tick 1`, exit 0).
- `doccheck.py` checks 16 docs (253 `Lua*` mentions, 73 `defines.*` references) against the
  2.1.28 API JSON; it found one real doc error (a class name the game does not have — fixed) and
  reports misspelt Lua class names and `defines.*` references as `file:line` findings.
- `typecheck.py --gen` writes a `.factorio-version` marker and warns on a version mismatch;
  FMTK's `config.json` settings are merged into the temporary `.luarc.json`.
- `lookup.py` reads the installed game's `doc-html/` JSON when the version matches (offline);
  was exercised on runtime classes, prototype properties, events, defines and grep.
- `lualint.py` (optional; selene 0.33 + `templates/selene/factorio.yml`) passes the example and the
  template with 0 errors / 0 warnings, and flags undefined variables, duplicate table keys,
  same-condition elseif (errors) and unused variables, multiple statements, empty loops (warnings);
  a per-project `selene.toml` overrides rule severities; exits 2 when selene is unavailable.
- `lint.py` keeps Factorio-specific heuristics (setting_type, empty `data:extend`, `category =`,
  `math.randomseed`, `__self`) plus structural checks, with changelog rules aligned to FMTK's LSP
  (99-dash separators, standard categories, no trailing separator, duplicate category/entry).
  General Lua diagnostics belong to `typecheck.py` / `lualint.py`; when selene is not found,
  `lint.py` runs a built-in fallback for `global.*`, `os./io.`, `entity.active =` and
  `entity.minable =`. `typecheck.py` de-duplicates LuaLS's repeated diagnostics.
- `typecheck.py` (optional; needs lua-language-server from the VS Code `sumneko.lua` extension and
  an FMTK type library, `--gen` builds one with `npx`) passes on the example and the template,
  reports `event.created_entity`, `defines.inventory.no_such_slot` and `defines.comparator` as
  warnings, and exits 2 when the tooling is missing.
- `fmtk.py` (optional; FMTK 2.1.9) reports the installed FMTK components, gives the install guide
  when missing (exit 2), and runs `fmtk lsp --stdio`: zero diagnostics on the example and template;
  a malformed changelog/locale yields `separator.missing`, `category.nonstandard`,
  `error.unknown`, `section.duplicate`.

## Not covered yet

- **Space Age / DLC** content (planets, quality, space platforms). API lookups still work; no
  verified references or examples.
- Multiplayer/desync testing, GUI appearance (test-scenario checks GUI logic only — nothing is
  drawn), sprite/icon validation (headless data dump does not load sprites).

## License

[MIT](LICENSE). Third-party material and its MIT notices: see `THIRD_PARTY_NOTICES.md`.

## Tests

```sh
python -m unittest discover -s tests -v
```

Zero-dependency unit tests for the scripts (lint rules, log scanning, API lookup, output parsing)
and the docs (frontmatter, links). They do not need Factorio; the optional FMTK / selene /
lua-language-server tests skip themselves when the tooling is absent. CI runs them on Linux.
