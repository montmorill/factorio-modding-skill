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
- Python 3.9+ (`python` on Windows, `python3` elsewhere).
- Internet once, to download the official API JSON (~4 MB per version; cached). Behind a proxy set
  `HTTPS_PROXY=http://127.0.0.1:7897`.

## Install

This repository root **is** the skill folder (`SKILL.md`, `references/`, `scripts/`, …). Put it
into a skills directory under the name `factorio-modding`:

```sh
# personal (all projects)
git clone <repo-url> ~/.claude/skills/factorio-modding
# or per project
git clone <repo-url> <project>/.claude/skills/factorio-modding
# from a local checkout without git:
cp -r . ~/.claude/skills/factorio-modding   # the local-only upstream/ folder is git-ignored and not needed
```

Or point an agent at this folder directly. No build step, no dependencies.

## Quick start

```sh
python scripts/env.py                                      # what was detected
python scripts/lint.py examples/selftest-mod           # static lint
python scripts/test.py check examples/selftest-mod # data stage + control stage in game
python scripts/test.py test-scenario examples/selftest-mod gui-smoke --arg hello  # with a player
python scripts/lookup.py LuaEntity --member destroy --brief
python scripts/typecheck.py examples/selftest-mod          # optional: needs lua-language-server + FMTK library
python scripts/fmtk.py                                    # is FMTK installed? (install guide if not)
python scripts/fmtk.py examples/selftest-mod              # optional: FMTK LSP changelog/locale diagnostics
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
  env.py                  locate the game, detect the version, isolated sandbox
  fmtk.py                 FMTK status + install guide; FMTK LSP changelog/locale diagnostics
  lint.py                 static lint (info.json, JSON, locale parity, changelog, 2.1 Lua smells)
  lookup.py               exact API lookup from official JSON, per version, cached
  test.py                 check-data / run-tests / test-scenario / scan-log / check
  typecheck.py            optional static type check (lua-language-server + FMTK type library)
templates/
  CLAUDE.md               project rules template for a mod repository
  new-mod/                minimal mod skeleton (passes all checks)
examples/
  selftest-mod/           worked example with [TEST] checks for both stages
    scenarios/gui-smoke/  scenario for test-scenario: player + GUI frame + simulated click
```

## Verified during creation of this skill (Factorio 2.1.28, Steam, Windows)

- `examples/selftest-mod` and `templates/new-mod` pass `lint.py`, `check-data`, `run-tests`
  and (for the example) `test-scenario gui-smoke`.
- The harness correctly reports: a data-stage error (`category` on a recipe), a misspelt prototype
  property (`stack_sise`), a failing `[TEST]` check, a Lua runtime error with file:line,
  `script.finish_test(false)`, and a scenario that never calls `script.finish_test` within
  `--test-ticks` (the game exits 0 there; the harness still fails it).
- `lookup.py` reads the installed game's `doc-html/` JSON when the version matches (offline);
  was exercised on runtime classes, prototype properties, events, defines and grep.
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

Third-party material and its MIT notices: see `THIRD_PARTY_NOTICES.md`. Add your own `LICENSE`
(e.g. MIT) before publishing this skill.
