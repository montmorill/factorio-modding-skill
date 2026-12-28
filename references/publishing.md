# Publishing a mod: package, changelog, thumbnail, portal, licensing

Scope: Factorio 2.1.x, base game. Everything between a passing mod folder and a release on the
Mod Portal: release gate order, zip layout, `changelog.txt` grammar, `thumbnail.png`, portal
fields, portal web/API upload, credentials, licensing, version hygiene, GitHub releases.
Publish only when the user explicitly asks for it — this skill's scripts never upload anything.

## The release gate — in this order

| # | Step | Command / evidence |
|---|---|---|
| 1 | Static lint | `python scripts/lint.py MOD_DIR` — info.json, JSON, locale parity, changelog grammar, 2.1 Lua smells |
| 2 | Data stage in the game | `python scripts/test.py check-data MOD_DIR [--expect TYPE/NAME]` — `--dump-data`, log scanned |
| 3 | Control stage in the game | `python scripts/test.py run-tests MOD_DIR --ticks N` — `[TEST] PASS/FAIL` lines |
| 4 | Manual in-game smoke test | a written list with numeric PASS criteria (below) |
| 5 | Package | zip named `<name>_<version>.zip`, built from a clean copy |
| 6 | Gate the **packaged bytes** | unpack the zip into a scratch mods dir and run steps 1–3 against the unpacked copy |
| 7 | Upload (if asked) | hash, upload, verify the portal holds your bytes |
| 8 | Docs sweep | README / description / FAQ / changelog links still match the shipped version |

Step 6 matters: a test run against the working tree proves nothing about the archive (wrong folder
copied, files missing, uncompressed archive). Step 4 is the only place behaviour that headless cannot
see gets checked: sprites/icons, recipe pickers, fuel slots, module slots, neighbour bonuses, GUIs.
Write the smoke-test list **before** the upload, ordered by risk (new entities first), each item
with a number taken from the prototype (e.g. "draws 210 kW", "crafts 2 items per 8 s"). A FAIL
stops the release. Evidence levels: `references/testing.md`.

## Zip layout and what not to ship

- File name: `<name>_<version>.zip` (e.g. `my-mod_0.1.0.zip`), matching `name` and `version` in
  `info.json`.
- One root folder, conventionally `<name>_<version>/`. Official rule: only the zip **file name** is
  fixed; the folder inside the zip has no naming restriction — but it must be the **only** root
  entry (no loose files next to it, no second folder).
- The game reads these files at the mod root: `info.json` (the only mandatory file),
  `changelog.txt`, `thumbnail.png`, `settings.lua` / `settings-updates.lua` / `settings-final-fixes.lua`,
  `data.lua` / `data-updates.lua` / `data-final-fixes.lua`, `control.lua`; subfolders the game reads:
  `locale/`, `scenarios/`, `campaigns/`, `tutorials/`, `migrations/`.
- **Do not ship:** `docs/`, `research/`, `specs/`, test mods and test folders, `tools/`, `dist/`,
  `.git*`, `.github/`, `.vscode/`, `__pycache__/`, `.env`, editor backups (`*~`, `*.bak`),
  `CLAUDE.md`, skill copies, source art (`.psd`, `.xcf`, `.blend`, raw sheets).
- Verify by **listing the archive** (`unzip -l dist/my-mod_0.1.0.zip`), not by trusting the
  exclusion list.
- Python `zipfile` pitfall: `ZipInfo(path)` defaults to `ZIP_STORED` and the archive-level
  `compression=` argument does not reach entries built that way, so the whole zip ships
  uncompressed. Set compression on every entry, then assert that the size dropped:

```python
zi = zipfile.ZipInfo(arcname); zi.compress_type = zipfile.ZIP_DEFLATED; zi.compresslevel = 9
```

- Portal file-size limit: ~262 MB per file in 2026 (practitioner note — not re-checked against
  portal docs). Too big means graphics dominate: split the graphics into their own mod and keep
  the logic in one mod.
- Do not put the zip into the mods folder next to the unpacked folder of the same mod — the game
  sees two mods with one name.
- A require-graph check in the packer (every Lua file reachable from `data*.lua`/`control.lua`,
  no broken `require`) catches silent removals that still load.

## changelog.txt

The in-game changelog viewer parses this file strictly and silently drops what it cannot parse
(errors go to the log). The portal shows the file as plain text. Grammar (official, 2.1.21 docs):

| Element | Rule |
|---|---|
| Separator | exactly 99 dashes on their own line; starts each version section |
| Next line | must **not** be empty and must start with `Version: ` (exactly, one space after the colon) |
| `Date: ` | optional, at most one per section; any format (this skill's `lint.py` wants `YYYY-MM-DD`) |
| Version | `number.number.number`, each 0–65535, not `0.0.0`; no section twice |
| Category | exactly two leading spaces, ends with `:`; needed before any entry |
| Entry | exactly four leading spaces, `- `, then text |
| Continuation | exactly six leading spaces |
| Forbidden | tabs, trailing whitespace, quotes around entry text |
| Order | newest version first; the top version must equal `info.json` `version` |
| Duplicates | no identical entries in one version + category (identical continuation lines count) |

Recognised categories (sorted ahead of "All" in the viewer): Major Features, Features, Minor
Features, Graphics, Sounds, Optimizations, Balancing, Combat Balancing, Circuit Network, Changes,
Bugfixes, Modding, Scripting, Gui, Control, Translation, Debug, Ease of use, Info, Locale,
Compatibility. Other names still parse but are not sorted. Write changelogs in English; a first
release needs only `Initial release` under Features.

```
---------------------------------------------------------------------------------------------------
Version: 0.1.0
Date: 2026-12-27
  Features:
    - Adds the crystal furnace.
  Bugfixes:
    - Fixed the furnace accepting a second fluid.
```

No trailing separator after the last section: a separator always starts a new version section, so
one at the end of the file is an empty section (FMTK's changelog LSP flags it as
`separator.extra` "Unexpected separator").

- Classic breakage: a **doubled separator** when prepending a version — the first separator is
  followed by another separator instead of `Version:`, so the whole block disappears from the viewer.
- Verify mechanically after every edit: separator count == `Version:` count == `Date:` count, every
  separator's next line starts with `Version:`, no line ends in a space.

## thumbnail.png

- `thumbnail.png` in the mod root, **square PNG, 144 × 144 px** (the official "ideal" size); shown
  on the portal and in the in-game mod browser. The portal asks for a square PNG — assert
  width == height (144) in the packer.
- No mod name baked into the image until the name is final (names cannot be changed after the
  first upload).

## info.json fields that matter on the portal

| Field | Notes |
|---|---|
| `name` | Required. Portal: longer than 3 and shorter than 50 characters, only letters, digits, `-`, `_` (the game itself accepts up to 100). **Cannot be changed after the first upload.** Check free first: `GET https://mods.factorio.com/api/mods/<name>` → 404 = free |
| `version` | Required, `number.number.number` (0–65535 per part). See version hygiene below |
| `title` | Required, max 100 characters (longer is rejected by the game; use a locale `[mod-name]` entry to go beyond) |
| `author` | Required; the portal ignores it and shows the uploader's account name |
| `description` | Optional; the only description in the in-game mod browser — write it in English; overridable via locale `[mod-description]` |
| `factorio_version` | `"2.1"` — major version only; `"2.1.28"` is rejected by the portal; one major version per release |
| `dependencies` | Default `["base"]`; template uses `["base >= 2.1"]`. Prefixes: none = hard, `?` optional, `(?)` hidden optional, `!` incompatible, `~` load order only, `+` recommended/optional (2.1) |
| `homepage`, `contact` | Optional; `homepage` is shown and clickable on portal and in game; `contact` is for the author |
| `migrates_from` | 2.1.18+: mod names whose `storage`, GUI elements, render objects and script inventories this mod takes over if they are removed |

Renaming before the first release: change `info.json`, the folder name, every `__old-name__/`
path (also in scenarios, tips simulations `mods = {...}`, test mods), test-mod dependencies and
`mod-list.json`. Existing saves lose entities of a renamed mod.

## Portal web upload vs API v2 upload

**Web (mods.factorio.com, logged in)** — required for the first version of a mod: the API's
`init_upload` only works for mods that already exist on the portal. Fill category, tags, summary,
description (Markdown; an English README fits), licence, source URL, then upload the zip.
Practical portal fields (practitioner notes): category `Content` for own entities/items,
`Utilities` for UI/tools, `Overhaul` only for total conversions; tags — `Transportation` means
moving the *player*, `Logistics` means goods (belts, inserters, pipes), `Trains` for trains;
summary is short and English; source URL = the GitHub repo.

**API v2** — needs an API key created on factorio.com with the usage `ModPortal: Upload Mods`
(plus `ModPortal: Edit Mods` for text edits). Do both requests in **one process**: the
`upload_url` carries a short-lived JWT; never paste it into chat, a log or a second tool call.

```sh
# 1) ask for an upload URL: form field mod=<name> (NOT the file)
curl -sS -X POST https://mods.factorio.com/api/v2/mods/releases/init_upload \
  -H "Authorization: Bearer $FACTORIO_API_KEY" -F "mod=my-mod"
#    -> {"upload_url":"https://uploads-…/upload/mod/token/<JWT>"}

# 2) POST the zip to that URL, multipart field file
curl -sS -X POST "$UPLOAD_URL" -F "file=@dist/my-mod_0.1.0.zip"
#    -> {"success":true}
```

- There is no separate `finish_upload` endpoint in the sources used here; the second request's
  `{"success":true}` is the server's acceptance. (Whether any further endpoint exists is
  **unverified**.)
- `POST https://mods.factorio.com/api/v2/mods/edit_details` — multipart, `Authorization: Bearer`,
  field `mod` plus any of `title summary description faq category tags license homepage source_url
  deprecated`; needs `ModPortal: Edit Mods` (practitioner notes: description limit 35 000
  characters, summary limit 500; both limits unverified against official docs).
- Everything **inside** the zip (`info.json` text, `changelog.txt`, `thumbnail.png`) can only change
  with a new release — bump the version and upload again.

Verify the upload (do not stop at `success:true`):

- The public JSON API is URL-cached and releases appear asynchronously. Poll
  `GET https://mods.factorio.com/api/mods/<name>/full?cb=<fresh nonce>` (new nonce each attempt)
  until a release's `sha1` equals `sha1sum dist/<zip>`; absence within a bounded wait is processing
  lag, not a failure.
- `GET https://mods.factorio.com/api/mods/<name>` (works without login) returns `name`, `title`,
  `owner`, `category`, `summary`, `releases[]` — each release has `version`, `file_name`,
  `download_url`, `released_at`, `sha1`, `info_json`. It has **no** `latest_release` field; use
  `releases[-1]` (and look at the whole list: a same-day follow-up release can replace a previous
  entry).
- Uploading a version that already exists answers `InvalidModRelease: Release with that version
  already exists` — treat that as "already there", not as a crash.
- Other `/api/v2/...` paths (mods, releases, edits) answer 404 (practitioner note, **unverified**
  here). Only the endpoints named in this section come from the sources.
- Downloading an existing mod (to read its code or licence): `GET https://mods.factorio.com/download/<name>/<id>?username=…&token=…`
  (the `download_url` of a release with credentials appended) redirects to `dl-mod.factorio.com`,
  so use `curl -L`. Credentials are the player's `service-username` / `service-token` pair from
  `player-data.json` — see below.
- The portal page `/mod/<name>` shows "Latest Version: <ver>"; the release `sha1` compared with
  your local `sha1sum` is the byte-level proof that the portal holds your zip.

## Credentials — never printed, never copied

- Portal credentials come from **environment variables**: `FACTORIO_USERNAME` + `FACTORIO_TOKEN`
  (the player's login token, for downloads/search) and/or a separate API key in
  `FACTORIO_API_KEY` (for upload and details edits). In CI, store them as repository secrets.
- Never print, echo, `set -x`, log or commit a token or the upload JWT. Pass potential secrets
  through redaction before showing output. Add `.env` to `.gitignore`.
- `player-data.json` in the Factorio user-data folder holds the player's `service-token`. Do not
  read or copy it unless the user explicitly approved that in this conversation; then read only the
  two keys needed and never display the file.
- The game also refuses mods whose files differ between players (checksum comparison at connect),
  so ship changes as a proper version bump, not as hand-edited mod files.

## Licensing and reuse

The portal's `license` object (in `GET /api/mods/<name>/full`) has `id`, `name`, `title`, `url`,
`description`. Ids seen on the portal (sample of 47 mods, Oct 2026 — the portal may offer more):

| `id` | Meaning | Treat as |
|---|---|---|
| `default_mit` | MIT | permissive |
| `default_unlicense` | Unlicense | permissive |
| `default_gnugplv3`, `default_gnulgplv3` | GNU GPL v3 / LGPL v3 | copyleft: derivative stays under the same licence, source available |
| `default_mozilla2` | MPL 2.0 | copyleft at file level |
| `custom_<hex>` | author's own terms (text in `description` or a `url` to CC BY-SA etc.) | restrictive until read |
| no `license` key | nothing declared | all rights reserved |

- **Choosing:** the author decides; MIT (permissive, common) or a copyleft licence for a fork;
  `custom_*` only when generic terms do not fit. Write a `LICENSE` file in the mod root that
  matches the portal selection. Code and assets may be licensed differently (e.g. code MIT,
  graphics CC BY-SA): say so in the LICENSE/README and pick the portal field by the stricter part.
  When two statements disagree (portal field vs file in the zip), follow the stricter one for that
  part and ask the user. This is not legal advice.
- **Reusing another mod's code or assets** (rules of thumb, when starting from someone else's
  mod):
  1. Read the source mod's licence before planning: portal `license.id` plus any `LICENSE`,
     `LICENSE.md`, `LICENSE.txt`, `COPYING` or licence section in its README. Also check
     `homepage`/`contact` for the source repository; it may carry different terms.
  2. Restrictive or missing licence → build a **separate patch mod** that lists the original in
     `dependencies` (e.g. `"original-mod >= 1.2.0"`) and edits its prototypes from
     `data-updates.lua` / `data-final-fixes.lua`. Do not copy and edit the original.
  3. **Never copy another mod's graphics.** Pointing at them in place is fine while the original is
     a dependency: `__original-mod__/graphics/x.png`. Base-game files (`__base__/…`) are not
     another mod's graphics and may be referenced (with tint).
  4. Reuse logic only after a thorough rewrite: read for understanding, then write the behaviour
     description without code, then implement from that description without looking at the source.
  5. Fork or republish only under a permissive licence or with the author's permission, and keep
     the licence's conditions (MIT: keep the copyright notice; state changes).
  6. Record what was reused: mod name, version, URL `https://mods.factorio.com/mod/<name>`, licence
     id + licence file name, the branch taken (patch mod / rewrite / fork), and that no graphics
     were copied.

## Version hygiene

- One version string everywhere: `info.json` `version` == top `Version:` of `changelog.txt` ==
  `<name>_<version>.zip` == inner folder suffix == GitHub tag `v<version>` == release-notes section.
- Strictly newer than the newest release the portal lists for the target Factorio version — check
  the live API before announcing. Never re-upload the same version with different bytes (the portal
  rejects the version; players already cached the old ones).
- Bump the version once per release; during development keep `storage` changes without version
  bumps and **delete development-only migrations before the first release**. Keep a default-filling
  pass in `on_configuration_changed` as the safety net.
- **No alpha/beta suffixes**: the version is strictly `number.number.number` (each 0–65535, not
  `0.0.0`); `0.1.0-alpha`, `-beta`, `-rc` are rejected by the game/portal. The Mod Portal has no
  pre-release channel — every upload is a public release. Convention instead: `0.x.y` = pre-1.0
  development (expect storage/prototype changes), `1.0.0` = first stable; if you want a
  pre-release label, put it in the changelog entry text and/or mark the GitHub release as
  "pre-release".
- A changelog section for a version that was **never uploaded** may be edited freely (still the
  same unreleased version, e.g. wording fixes to the 0.1.0 entry before the first upload). Once a
  version is on the portal its section, zip bytes and `info.json` are frozen: every later change
  gets a new version section prepended at the top (newest first) with a bumped `version` in
  `info.json` — never edit an already-published entry, and never re-upload the same version with
  different bytes.
- Migrations in `migrations/` sort lexicographically by file name; a JSON migration renaming
  prototypes or a Lua migration fixing `storage` both need a version name that sorts after the
  previous one.

## GitHub release workflow

- Tag `vX.Y.Z` on the commit that matches the zip; create the GitHub release with the zip as the
  only asset and the notes cut from the `changelog.txt` block of that version (e.g. `awk` out the
  section between the first and second separator line):
  `gh release create v0.1.0 dist/my-mod_0.1.0.zip --notes-file notes.md`, then confirm with
  `gh release view v0.1.0`.
- Workflow permissions: `permissions: contents: write` — otherwise it cannot create tags or
  releases. On push to `main`, read the version from `info.json`, ask the portal whether it
  already exists, and build/upload/release only when it is new.
- A step that runs `exit 0` ends only that step — the following steps still run. Publish step
  outputs (`echo "new=true" >> "$GITHUB_OUTPUT"`) and put `if: steps.check.outputs.new == 'true'`
  on every later step that should be skipped.
- A pull request that changes the `info.json` version triggers a release the moment it is merged —
  warn the contributor.
- PR-check workflows: trigger on `pull_request`, never `pull_request_target`; `permissions:
  contents: read`; no secrets; `persist-credentials: false`. PR checks need no Factorio
  (`lint.py` covers syntax of JSON, locale parity, changelog grammar and Lua smells).
- GitHub Actions reference / README links, `.gitignore` (`dist/`, `docs/`, `CLAUDE.md`, `.env`,
  skill copies), and private commit e-mail (`…@users.noreply.github.com`) before making the repo
  public.

## Pre-publish checklist

- [ ] `python scripts/lint.py MOD_DIR` → exit 0, no errors
- [ ] `python scripts/test.py check-data MOD_DIR --expect TYPE/NAME` → PASS on the installed 2.1.x
- [ ] `python scripts/test.py run-tests MOD_DIR --ticks N` → PASS, ≥ 1 `[TEST]` result
- [ ] Manual in-game smoke list written and executed (numeric PASS criteria, ordered by risk)
- [ ] Zip named `<name>_<version>.zip`, one `<name>_<version>/` root folder, `unzip -l` clean
- [ ] Zip re-tested after unpacking (step 6 of the gate), not just the working tree
- [ ] `info.json` version == top changelog version == zip name; version newer than the portal's latest
- [ ] `changelog.txt`: separators == Version lines == Date lines; no trailing whitespace
- [ ] `thumbnail.png` square 144 × 144, no pending rename
- [ ] `LICENSE` present and consistent with the portal licence field
- [ ] `description`/summary in English; `homepage` / source URL set
- [ ] `sha256sum` / `sha1sum` of the exact zip recorded; re-hashed right before upload
- [ ] Credentials only from environment variables; nothing secret in logs, zip or git
- [ ] After upload: portal release `sha1` == local zip; whole release list checked
- [ ] After upload: README version line, portal description, FAQ, changelog links updated

Related files: `testing.md`, `data-stage.md`, `locale.md`, `migration-2.0-to-2.1.md`, `api-lookup.md`.
