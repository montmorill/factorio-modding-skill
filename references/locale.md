# Locale: `.cfg` files, LocalisedString and placeholders

Scope: Factorio 2.1.x, base game — where translations live, how keys are looked up, `LocalisedString`
in Lua and prototypes, built-in placeholders and plurals; Space Age content (e.g. quality names) is
out of scope. Tags: **API** = checked against the 2.1.28 API JSON (`scripts/lookup_api.py`);
**wiki** = Factorio wiki (Tutorial:Localisation, linked from `api-lookup.md`); **data** = observed
in the installed 2.1.28 game files (`data/base/locale/en`, `data/core/locale/en`) or this skill's scripts.

## Files and format

- `locale/<language-code>/<any-name>.cfg`; every `.cfg` file in that folder is read (**wiki**, **data**).
  Codes are folders: `en`, `de`, `fr`, `ru`, `zh-CN`, `es-ES`, `pt-BR`, `ja`, `ko`, `pl`, `uk`, …
- **`en` is the fallback.** Give every key an English entry; add other languages only if you can
  maintain them (no need for `de` unless the user asks). `scripts/check_mod.py` warns when `en` is
  missing, when another language misses keys present elsewhere (locale parity), or has extra keys.
- `[category]` starts a section; `key=value` lines follow; `#` or `;` at line start is a comment.
- No spaces around `=`: whitespace becomes part of the key/value (`title =X` defines key `"title "`).
- The section name is the first component of the key: `[item-name]` + `my-widget=…` is the
  LocalisedString key `"item-name.my-widget"`.
- `\n` inside a value is a line break where the target display supports it (**wiki**, **data**:
  `data/core/locale/en/core.cfg`).

```cfg
[item-name]
my-widget=Widget

[my-mod]
greeting=Hello!
```

## Categories

Prototype categories are looked up implicitly from the prototype's name (**wiki**):

| Category | Used for |
|---|---|
| `item-name`, `item-description`; `entity-name`, `entity-description`; `recipe-name`, `recipe-description`; `technology-name`, `technology-description` | items, entities, recipes, technologies |
| `fluid-name`, `tile-name`, `equipment-name`, `decorative-name`, `damage-type-name`, `virtual-signal-name`, `virtual-signal-description` | the matching prototypes |
| `item-group-name`, `ammo-category-name`, `fuel-category-name` | groups / categories |
| `achievement-name`, `achievement-description`, `shortcut`, `tips-and-tricks-item-name`, `tips-and-tricks-item-description`, `map-gen-preset-name`, `map-gen-preset-description` | UI prototypes |
| `mod-name`, `mod-description` | mod title / description |
| `mod-setting-name`, `mod-setting-description` | mod settings (**docs**, facmodkit) |
| `controls` | captions of `custom-input` prototypes (the custom-input name is the key) (**data**: `pipette=Pipette tool` in core) |
| `story`, `programmable-speaker-instrument`, `programmable-speaker-note`, `item-limitation`, `modifier-description` | other base categories (**wiki**) |
| any other name, e.g. `[my-mod]` | your own messages: `{"my-mod.greeting"}` (**wiki**) |

### Implicit lookup rules (**wiki**)

- Entity / most prototypes: `{"entity-name.<name>"}` (or `<base type>-name.<name>`).
- **Item**: `localised_name` if set → the `place_result` entity's `localised_name` → `{"entity-name.<place_result>"}`
  → `{"item-name.<item>"}`. An item that places a machine is named by its `[entity-name]` entry
  unless you translate the item itself.
- **Recipe**: `localised_name` if set → a recipe with one product (or `main_product`) **whose name
  equals the recipe name** uses the product's localised name → else `{"recipe-name.<name>"}`. A
  differently-named alternative recipe shows the product's name; set
  `localised_name = {"recipe-name.<name>"}` to give it its own name.
- **Technology**: a trailing `-<number>` is stripped for lookup — `foo-3` looks up
  `technology-name.foo`. Define the key without the number, or set
  `localised_name = {"technology-name.foo-3"}` and `localised_description` explicitly.
- Missing key → the game shows `Unknown key: "item-name.my-widget"`.
- `helpers.check_prototype_translations()` (runtime only) logs prototype locale problems (**API**).

## LocalisedString in Lua (**API**)

A `LocalisedString` is a string, or a table whose first element is the key and whose remaining
elements are parameters:

```lua
player.print({"my-mod.greeting"})
player.print({"my-mod.given", tostring(inserted)})                    -- fills __1__
player.print({"", "Built ", {"entity-name.assembling-machine-1"}, " at ", tostring(x)}) -- concatenation
game.print({"?", "my-mod.short-name", "my-mod.long-name"})           -- first valid key, else the last one
label.caption = {"my-mod.status", {"item-name.iron-plate"}, "= ", tostring(count)}  -- caption in a GUI
```

- Parameters (strings, numbers, booleans or nested LocalisedStrings) replace `__1__`, `__2__`, …;
  "not be recursed deeper than 20 levels and can not have more than 20 parameters"; base-game
  templates use `__1__` … `__5__` (**data**).
- Key `""` concatenates all parameters; key `"?"` returns the first valid parameter (invalid = no
  such template), else the last one.
- A plain string where a LocalisedString is expected is shown untranslated.
- **In prototypes (data stage) every parameter must be a string**; numbers/booleans raise
  `Value must be a string` — wrap with `tostring()` (**wiki**; pitfalls.md). Doing the same in
  runtime code keeps both stages identical.

## Placeholders resolved inside the `.cfg` value

| Placeholder | Replaced with |
|---|---|
| `__1__` … `__N__` | the N-th parameter of the LocalisedString |
| `__CONTROL__<name>__` | the key/modifier combination the player has bound for that control, e.g. `"Control + Alt + Left-click"` or `"Not set"`. `<name>` is a game control (`pipette`, `open-gui`, `build`) **or your own `custom-input` name** |
| `__CONTROL_MODIFIER__<name>__` | only the modifiers |
| `__CONTROL_STYLE_BEGIN__` / `__CONTROL_STYLE_END__`; `__REMARK_COLOR_BEGIN__` / `__REMARK_COLOR_END__` | formatting around a control name; remark colour |
| `__CONTROL_LEFT_CLICK__`, `__CONTROL_RIGHT_CLICK__`, `__CONTROL_KEY_SHIFT__`, `__CONTROL_KEY_CTRL__`, `__CONTROL_MOVE__` | the game's standard mouse/key symbols, movement keys |
| `__ALT_CONTROL__1__<name>__`, `__ALT_CONTROL__2__<name>__`; `__ALT_CONTROL_LEFT_CLICK__<n>__`, `__ALT_CONTROL_RIGHT_CLICK__<n>__` | alternate wordings of a control (e.g. "Left-click" / "Left-clicking") |
| `__ITEM__<name>__`, `__ENTITY__<name>__`, `__FLUID__<name>__`, `__TILE__<name>__` | the localised name of that prototype (e.g. `__ITEM__iron-plate__` → "Iron plate") |

- Documented on the wiki Tutorial:Localisation. There is **no** bare `__ALT__` placeholder; the alt
  forms are the `__ALT_CONTROL__*` ones above.
- Write `__CONTROL__pipette__` (or `__CONTROL__my-mod-toggle__` for your custom input) instead of a
  hard-coded "Q" or key name: the player can rebind controls and the placeholder follows the
  binding (**game**, Marcel tested 2.1.27; **data**: the core locale uses `__CONTROL__pipette__`).

```cfg
[my-mod]
pipette-hint=__CONTROL__pipette__: pick this good from your cursor
toggle-hint=__CONTROL__my-mod-toggle__: open the window
plates=__ITEM__iron-plate__: __1__
```

## Plurals (**wiki**, **data**: used in `data/core/locale/en/core.cfg`)

Any string with a numeric parameter can pluralise with
`__plural_for_parameter__<N>__{<selector>=<text>|…}__`:

```cfg
[my-mod]
taken=__1__ __plural_for_parameter__1__{1=widget|rest=widgets}__ taken
```

- `<N>` is the parameter number that decides the plural. Selectors: a number (`1`), a list
  (`2,3,4`), what the number ends with (`ends in 11`, `ends in 1,ends in 2`), `decimal`, `rest`.
- The first matching form wins; negative numbers use the positive form (`-1 day`); SI-prefixed
  numbers count as their full value (`1k` → `1000` → matches `1000=eons`). Plural forms may be
  empty or contain other placeholders (`rest=__1__ players are`).

## Best practice

- **No hard-coded player-visible text in Lua**: `player.print({"my-mod.welcome"})`,
  `caption = {"my-mod.title"}`, `tooltip = {"my-mod.hint"}`, `rendering.draw_text{text = {"my-mod.label"}}`.
  Every key must exist in `locale/en/*.cfg`.
- Keep every language at the same key set (`check_mod.py` warns on parity) and parameter
  placeholders identical across translations.
- Name custom categories after the mod (`[my-mod]`) to avoid colliding with base categories.
- `localised_name` / `localised_description` on a prototype override the locale lookup; use them
  for built names (`{"my-mod.press", {"item-name.iron-plate"}}`) or the technology `-<number>` quirk.
- Do not store translated text in state; store keys and translate at display time (`player.locale`
  is not reliable in early setup).

## Small complete example

`locale/en/my-mod.cfg`:

```cfg
[item-name]
my-widget=Widget

[entity-name]
my-press=Widget press

[controls]
my-mod-panel=Open the widget panel

[my-mod]
title=Widget panel
hint=Press __CONTROL__my-mod-panel__ to open this panel.
taken=__1__ __plural_for_parameter__1__{1=widget|rest=widgets}__ taken
status=__ENTITY__my-press__: __1__ __ITEM__my-widget__ in stock
```

`control.lua`:

```lua
local function open_panel(player)
  local frame = player.gui.screen["my-mod-panel"] or player.gui.screen.add{
    type = "frame", name = "my-mod-panel", direction = "vertical",
  }
  frame.auto_center = true
  if not frame.title then
    frame.add{type = "label", name = "title", caption = {"my-mod.title"}, style = "frame_title"}
    frame.add{type = "label", name = "hint", caption = {"my-mod.hint"}}
    frame.add{type = "label", name = "status"}
  end
  local stock = 3
  frame.status.caption = {"my-mod.status", tostring(stock)}
  player.print({"my-mod.taken", tostring(stock)})
end
```

Related files: `gui.md`, `data-stage.md`, `runtime-stage.md`, `pitfalls.md`, `testing.md`, `api-lookup.md`.
