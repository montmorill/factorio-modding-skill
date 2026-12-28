# {{MOD_TITLE}} ({{MOD_NAME}}) – project rules

<!--
  Template from the factorio-modding skill (adapted from Marcel1853/MySkillsAi-s, MIT).
  Copy it to the root of your mod project, fill in the placeholders in double braces, delete
  what does not apply (scripts/newmod.py --claude does the filling automatically).
-->

Factorio {{FACTORIO_VERSION}} mod (base game; add "+ space-age" to dependencies only if the mod really needs the DLC).
Skill folder: `{{SKILL_DIR}}` (contains `scripts/` and `references/`).

## Sources of truth

- API contracts: `python {{SKILL_DIR}}/scripts/lookup.py <Symbol> [--member <name>]` (official API
  JSON for the installed version). Never guess API names — look them up.
- Installed game data: `python {{SKILL_DIR}}/scripts/test.py check-data . --dump-to dump.json`
  writes the full `data.raw` of this installation plus this mod.
- Official docs: see `{{SKILL_DIR}}/references/api-lookup.md` for the URL map.
- Verified traps: read `{{SKILL_DIR}}/references/pitfalls.md` before writing Lua.
- Anything a skill, tutorial or wiki claims is checked against the official API / the game before it is used.

## Other people's mods are read-only

Never patch, fix or update a mod that is not yours, not even for an obvious error. Name the
problem — file, line, cause — and leave it to its author. Tests that need foreign mods run in
throwaway sandbox copies, never in the real mods folder.

## Testing before every commit

Run from the mod folder; all three must pass:

```
python {{SKILL_DIR}}/scripts/lint.py .
python {{SKILL_DIR}}/scripts/test.py check-data .
python {{SKILL_DIR}}/scripts/test.py run-tests . --ticks {{TICKS}}
# GUI / player code: python {{SKILL_DIR}}/scripts/test.py test-scenario . <scenario-name>
# optional type check (needs lua-language-server + FMTK type library; exit 2 = skipped):
# python {{SKILL_DIR}}/scripts/typecheck.py .
# optional FMTK check of changelog.txt + locale/*.cfg (exit 2 = FMTK not installed):
# python {{SKILL_DIR}}/scripts/fmtk.py .
# optional general Lua lint with selene + Factorio std (exit 2 = selene not installed):
# python {{SKILL_DIR}}/scripts/lualint.py .
# optional: open the real game window with the mod, close the window to return:
# python {{SKILL_DIR}}/scripts/play.py . --scenario <scenario-name>
# (or --new-game / --save FILE; --keep keeps the sandbox)
```

- Report results only from the output of this run — never from memory or old logs.
- Exit code 0 from Factorio is not success: unknown prototype properties are logged as warnings.
- Every fix gets a `[TEST]` check (see `references/testing.md`); a bug that recurred gets a test first.
- GUI logic is covered by `test-scenario` (a player exists there; `script.finish_test(passed)`);
  GUI appearance, sprites and multiplayer cannot be verified headless — list them as "needs in-game check".

## Code

- One mod, one `storage`; check `.valid` on every stored LuaObject before use.
- No `on_tick`: one `script.on_nth_tick` heartbeat with a fixed work budget; use event filters.
- Plain Lua locals do not survive save/load; put persistent data in `storage`.
- Migrations per https://lua-api.factorio.com/latest/auxiliary/migrations.html: renamed prototype →
  JSON migration; rebuilt `storage` → Lua migration named `<version>-<topic>.lua`. Migrations run
  before `on_configuration_changed`, so create missing tables defensively.
- Never change the type of an entity silently (new `unit_number`, dangling references).
- Locale: English (`en`, `locale/en/<mod-name>.cfg`) is required; add `locale/<lang>/<mod-name>.cfg`
  for other languages (delete this clause if English only). Identifiers stay ASCII.
- Keep files small (guide: under 400 lines); split by area into subfolders.

## Texts and releases

- `changelog.txt` in the standard format (Features, Bugfixes, Changes, …); top version matches `info.json`.
- Publishing (Mod Portal upload, GitHub release) only when the author explicitly asks — see
  `{{SKILL_DIR}}/references/publishing.md`.
- Never print, log or commit tokens (`player-data.json`, environment variables).

## Working style

Step by step, exactly what was asked. Do not run ahead; do not install or download anything unasked.
When the next step is obvious, offer it in one line and wait.
