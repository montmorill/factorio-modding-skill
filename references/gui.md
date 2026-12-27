# GUIs: LuaGuiElement and GUI events

Scope: Factorio 2.1.x, base game — custom GUIs built from `control.lua` with `player.gui.*`,
`LuaGuiElement`, `LuaStyle` and the `on_gui_*` events. Tags: **API** = name, key or payload checked
against the official 2.1.28 API JSON (`scripts/lookup_api.py`); **game** = observed in a real game
(Marcel1853, tested on 2.1.27) or in this skill's probes; **docs** = official documentation text;
**(unverified)** = none of these. Headless runs have no player, so `player.gui.*` code never
executes in tests — a window always needs an in-game check (`testing.md`).

## Roots: where a window lives (**API**)

| Root | What it is (API description) |
|---|---|
| `player.gui.screen` | empty-widget over the whole screen; frames placed here can be dragged and keep a `location`; `frame.auto_center = true` centers them |
| `player.gui.top` | flow inside a scroll pane at the top (next to the quickbar) |
| `player.gui.left` | flow inside a scroll pane on the left |
| `player.gui.center` | flow in the centre part of the GUI |
| `player.gui.goal` | flow in the objectives window (only visible when it is not empty) |
| `player.gui.relative` | empty-widget shown relative to one of the game's GUIs (`anchor = {gui = defines.relative_gui_type.<x>, position = defines.relative_gui_position.<y>}`) |

In mod code a player is always `game.get_player(event.player_index)` or an entry of
`game.players`; `game.player` only exists in the console.

## Building elements

- `parent.add{type = "frame", name = "x", ...}` returns the new `LuaGuiElement` (**API**).
- Named children are attributes: `parent.x` or `parent["my-window"]`; `parent.children` is a
  name → element map, `parent.children_names` lists the names. A missing name gives `nil`.
- **Names must be unique within their parent** (the `add` docs, **API**). An unnamed element has
  `name == ""`.
- `add{}` takes the generic keys `type`, `name`, `caption`, `tooltip`, `elem_tooltip`, `enabled`,
  `visible`, `locked`, `ignored_by_interaction`, `style` (style prototype name), `tags`, `index`,
  `anchor`, `game_controller_interaction`, `raise_hover_events`, plus the element-type keys in the
  table below (API: `variant_parameter_groups` of `LuaGuiElement.add`, **API**).
- `caption`, `tooltip` and `items` entries are `LocalisedString`s: a key table `{"my-mod.title"}`
  or plain text (`locale.md`).
- `element.style` reads a `LuaStyle`; writing a string switches to that style prototype and
  **clears custom values** (**API**). Tune it at runtime with `style.font_color = {r = 1, g = 1, b = 1}`,
  `style.font = "default-bold"`, `style.horizontally_stretchable = true`,
  `style.minimal_width = 200`, `style.padding = 8`, `style.vertical_spacing = 8` (flows only).
- `element.tags` (or `set_tag(name, value)`, `get_tag(name)`, `remove_tag(name)`) stores small data
  on the element (**API**); read it in handlers instead of keeping closures.
- `element.destroy()` removes the element and its children; afterwards `element.valid == false`.
  `element.clear()` removes only the children (**API**).
- `LuaGui` has a `valid` flag and `player.gui.children`; nothing else is needed to reach the roots.

## Element types (`GuiElementType`, 26 values, **API**)

| `type` | Purpose | Keys accepted at creation (besides the generic ones) | Event |
|---|---|---|---|
| `frame` | box with a title (`caption`), lays out children | `direction` (default `"horizontal"`); `auto_center` RW after creation | `on_gui_location_changed` |
| `flow` | invisible layout container | `direction` = `"horizontal"` (default) or `"vertical"` | — |
| `table` | grid container | `column_count` **required**, cannot change later; `draw_horizontal_lines`, `draw_vertical_lines`, `vertical_centering` | — |
| `scroll-pane` | scrollable container | `horizontal_scroll_policy`, `vertical_scroll_policy` (`"auto"` default, `"never"`, `"always"`, …) | — |
| `button` | text button | `auto_toggle`, `toggled`, `mouse_button_filter` | `on_gui_click` |
| `sprite-button` | icon button | `sprite`, `number`, `quality` (badge), `toggled`, `auto_toggle`, `hovered_sprite`, `clicked_sprite`, `mouse_button_filter` | `on_gui_click` |
| `label` | text (`caption`) | — | — |
| `textfield` | single-line input | `text`, `numeric`, `allow_decimal`, `allow_negative`, `is_password`, `lose_focus_on_confirm`, `icon_selector` (boolean) | `on_gui_text_changed`, `on_gui_confirmed` |
| `text-box` | multi-line input | `text`, `icon_selector` (boolean); `word_wrap`, `read_only`, `selectable` RW after creation | `on_gui_text_changed` |
| `checkbox` | tick box | `state` **required**; `.state` RW | `on_gui_checked_state_changed` |
| `radiobutton` | round box | `state` **required** | `on_gui_checked_state_changed` |
| `switch` | three-state switch | `switch_state` (`"left"` default, `"right"`, `"none"`), `allow_none_state`, `left_label_caption`, `right_label_caption`, … | `on_gui_switch_state_changed` |
| `slider` | horizontal slider | `minimum_value`, `maximum_value`, `value`, `value_step`, `discrete_values`; after creation `.slider_value` RW, `set_slider_minimum_maximum(min, max)`, `set_slider_value_step(v)`, `set_slider_discrete_values(b)` | `on_gui_value_changed` |
| `progressbar` | bar in `[0, 1]` | `value`; `.value` RW | — |
| `drop-down` | pick one of a list | `items` (array of LocalisedString), `selected_index`; `add_item(s, index?)`, `set_item(i, s)`, `remove_item(i)`, `clear_items()`, `get_item(i)` | `on_gui_selection_state_changed` |
| `list-box` | list, one selectable row | `items`, `selected_index`; same item methods as `drop-down` | `on_gui_selection_state_changed` |
| `choose-elem-button` | prototype picker | `elem_type` **required** (`item`, `fluid`, `entity`, `recipe`, `technology`, `tile`, `signal`, `virtual-signal`, `decorative`, `achievement`, `equipment`, `ammo-category`, `item-with-quality`, …), `elem_filters`, a default value; `.elem_value`, `.locked` RW | `on_gui_elem_changed` |
| `tabbed-pane` | tabs with content | `add_tab(tab, content)` (both LuaGuiElements), `remove_tab(tab?)`, `.selected_tab_index` | `on_gui_selected_tab_changed` |
| `tab` | one tab for a `tabbed-pane` | `caption`, `badge_text` | same as its pane |
| `camera` | live view of the world | `position` **required**, `surface_index`, `zoom`; set `.entity = some_entity` later to follow it | — |
| `minimap` | minimap preview | `position`, `surface_index`, `zoom`, `force`, `chart_player_index`; `.entity` set later | — |
| `entity-preview` | preview of one entity | none; set `.entity = some_entity` (a `LuaEntity`) after creation | — |
| `sprite` | image | `sprite`, `resize_to_sprite` (default `true`), `opacity` | — |
| `line` | separator | `direction` | — |
| `empty-widget` | spacer / drag area | — | — |
| `inventory` | interactive inventory (2.1) | `slots_per_row`, `empty_slot_info`, `handle_cursor_transfer`, `handle_cursor_split`, `handle_open_item`, … | `on_gui_inventory_action` |

Names that **do not exist** in 2.1.28 though older examples use them (**API**: “has no member”):
`set_entity` (assign `.entity = entity`), `item_count` on a list-box, `style_modifiers` on `add{}`
(use `element.style.<prop> = ...`), `minimum_value` / `maximum_value` / `value_step` as runtime
attributes (creation keys only), `color_mode` on a GUI element. `icon_selector` is a **boolean**
(rich-text icon picker), not a prototype type string.

## Events (**API**)

Register ONE handler per event: `script.on_event` keeps one handler per event id.

| Event | Raised for | Event fields (beyond `name`, `tick`, `player_index`) |
|---|---|---|
| `on_gui_click` | `button`, `sprite-button` | `element`, `button` (mouse button), `alt`, `control`, `shift`, `cursor_display_location` |
| `on_gui_checked_state_changed` | `checkbox`, `radiobutton` | `element` (read `.state`) |
| `on_gui_switch_state_changed` | `switch` | `element` (read `.switch_state`) |
| `on_gui_selection_state_changed` | `drop-down`, `list-box` | `element` (read `.selected_index`) |
| `on_gui_text_changed` | `textfield`, `text-box` | `element`, `text` (the new text) |
| `on_gui_confirmed` | Enter in a `textfield` | `element`, `alt`, `control`, `shift` |
| `on_gui_value_changed` | `slider` | `element` (read `.slider_value`) |
| `on_gui_elem_changed` | `choose-elem-button` | `element` (read `.elem_value`) |
| `on_gui_selected_tab_changed` | `tabbed-pane` | `element` (read `.selected_tab_index`) |
| `on_gui_location_changed` | frame dragged in `player.gui.screen` | `element` (`.location`) |
| `on_gui_hover`, `on_gui_leave` | element with `raise_hover_events = true` | `element` |
| `on_gui_opened`, `on_gui_closed` | game windows and custom GUIs | `gui_type`, and one of `entity`, `element`, `item`, `equipment`, `tile_position`, `inventory`, `other_player`, `record`, `surface_index` |
| `on_gui_inventory_action` | `inventory` widget | `element`, `slot`, `action`, `item`, `item_number`, `quality`, `button`, `alt`, `control`, `shift` |

- There is **no** `on_gui_switched_tab`. The tab event is `on_gui_selected_tab_changed`; a checkbox
  raises `on_gui_checked_state_changed`, a switch `on_gui_switch_state_changed`, a drop-down or
  list-box `on_gui_selection_state_changed`, a slider `on_gui_value_changed`, a choose-elem-button
  `on_gui_elem_changed` (element → event mapping from the `GuiElementType` concept, **API**).
- `on_gui_opened` / `on_gui_closed` fire for the game's own windows too. Filter with
  `event.gui_type == defines.gui_type.custom` (or on `event.element.name`) before treating a
  window as yours. `on_gui_closed` is not raised when the player disconnects or dies (pitfalls.md).
- `elem_value` of type `signal` is a `SignalID`; for items `type` reads back `nil` → use
  `value.type or "item"` (**game**, Marcel 2.1.27).

## `player.opened`: marking a window as "the open GUI" (**API**, **game**)

```lua
player.opened = frame                 -- Esc/E now closes it through on_gui_closed
if player.opened == entity then return end   -- assigning the same entity reopens it: guard first
```

- Writing `player.opened` raises `on_gui_opened` immediately; writing `nil` or a new target asks the
  old GUI to close (fires `on_gui_closed`).
- `player.opened_gui_type` is `defines.gui_type.custom` for a custom element, the matching
  `defines.gui_type.*` for a game window, `defines.gui_type.none` when nothing is open.
- `player.opened_self` is true while the player looks at their own character GUI.
- Do not open another GUI from inside `on_gui_closed`; it gets force-closed (pitfalls.md).

## Pitfalls

| Symptom | Cause / fix |
|---|---|
| Error `Expected Table or Flow or VerticalFlow or TabbedPane style type but was Frame` | `vertical_spacing` / `horizontal_spacing` exist only on flow and table styles. Put a `flow` (or `table`) inside the frame and set the spacing there: frame → flow → content. |
| Label inside a button turns black on hover | the label inherits the parent button's `parent_hovered_font_color`. `LuaStyle` has `hovered_font_color` but no `parent_hovered_font_color`; the robust fix is a prototype style in `data.lua` (`LabelStyleSpecification` does have `parent_hovered_font_color`): `data.raw["gui-style"].default["my-mod-count"] = {type = "label_style", parent = "count_label", parent_hovered_font_color = {1, 1, 1}}`. A `sprite-button`'s `number` avoids the problem. |
| Two `on_gui_click` handlers, only one works | `script.on_event` keeps one handler per event id; dispatch every element from one handler. |
| `attempt to index a nil value` on `parent["x"]` | the child does not exist (never created or destroyed). Check `if el and el.valid then`; touching an invalid element errors. |
| Old window breaks after a mod update | keep a `GUI_VERSION` in `storage` or in a tag; when it differs, `destroy()` the window and rebuild it instead of reading elements the new code no longer creates. |
| Stored element references go stale | element references are LuaObjects and may live in `storage`, but they become invalid when the window is rebuilt or closed. Store the window name and `tags`, re-resolve with `player.gui.screen["my-mod-window"]`, and always test `.valid`. |
| Q (pipette) does nothing on your own icons | the game skips `sprite-button` and `locked = true` `choose-elem-button`. Add a `custom-input` with `linked_game_control = "pipette"`, call `player.pipette(id, quality, allow_ghost)` (**API**: positional, not a table), e.g. `player.pipette(prototype, "normal", true)`. Unlocked choose-elem-buttons are handled by the game itself (`on_gui_elem_changed`) — do not handle them twice. Clicking a held item into one also fires `on_gui_elem_changed` (**game**, Marcel 2.1.27). |
| Text shows `Unknown key: "item-name.x"` | the caption key has no entry in `locale/<lang>/*.cfg`; add `{"my-mod.x"}` and its text (`locale.md`). |
| `player.gui.relative` panel sits on top of the circuit panel | the right side of a wired entity's window is the circuit panel and a mod cannot collapse it; anchor left instead (**game**, Marcel). |
| Window logic "tested" headless | no player exists in `--benchmark` runs, so `player.gui.*` never runs; say "needs in-game check" (testing.md). |
| Clicks in a "Tips and tricks" scene do nothing | tip scenes do not deliver input to mod GUIs; drive the action via `remote.call` and set widget values through `player.gui` tags instead (pitfalls.md). |
| Number fields with expressions ("2*16k") | `numeric = true` allows digits only. For formulas use a normal textfield and `helpers.evaluate_expression(text, variables)` inside `pcall`; `"16k"` only works with `{k = 1000}`, and an explicit `nil` variables argument errors ("table expected, got nil") — omit it or pass a table (**API**, **game**). |

## Styles made in `data.lua` (**API**)

There is no `define_style` or `define_sprite` helper in 2.1.28. A GUI style is a prototype stored
under `data.raw["gui-style"].default`; the `GuiStyle` prototype's `custom_properties` describes
styles as named `StyleSpecification` properties of that prototype:

```lua
-- data.lua (prototype stage)
data.raw["gui-style"].default["my-mod-count"] = {
  type = "label_style",            -- frame_style, button_style, label_style, flow_style, empty_widget_style, ...
  parent = "count_label",          -- inherit a base-game style
  parent_hovered_font_color = {1, 1, 1},
}
```

Use it with `parent.add{type = "label", style = "my-mod-count", caption = ...}`. Built-in style
names verified in the 2.1.28 base game (`data/core/prototypes/style.lua`): `frame`,
`inside_shallow_frame`, `inside_deep_frame`, `bordered_frame`, `shallow_frame`, `slot_button`,
`tool_button`, `mini_button`, `red_button`, `green_button`, `frame_title` (label),
`frame_header_flow` (flow), `frame_action_button` / `frame_button` (button), `draggable_space` /
`draggable_space_header` (empty-widget), `label`, `bold_label`, `semibold_label`, `caption_label`,
`heading_2_label`, `frame_subheading_label`, `count_label`, `scroll_pane`, `slot_table`,
`wide_entity_button`, `list_box`. Not present in 2.1.28: `subtitle_label`, `heading_1_label`,
`description_label`, `taller_list_box`.

## Complete example: frame + button that adds an item to the player

`locale/en/my-mod.cfg` (keys used below):

```cfg
[my-mod]
window-title=My Mod
hint=This window is built from control.lua.
give-button=Give 10 iron plates
close=Close
given=Inserted __1__ iron plates.
open-tooltip=Open the My Mod window
```

`control.lua`:

```lua
local WINDOW = "my-mod-window"

local function open_window(player)
  local screen = player.gui.screen
  local old = screen[WINDOW]
  if old then old.destroy() end                 -- rebuild instead of patching old elements

  local frame = screen.add{type = "frame", name = WINDOW, direction = "vertical"}
  frame.auto_center = true

  -- title bar: flow styled as a frame header; the empty widget is the draggable space
  local titlebar = frame.add{type = "flow", name = "titlebar", style = "frame_header_flow"}
  titlebar.add{type = "label", name = "title", caption = {"my-mod.window-title"},
               style = "frame_title", ignored_by_interaction = true}
  local drag = titlebar.add{type = "empty-widget", name = "drag",
                            style = "draggable_space", ignored_by_interaction = true}
  drag.style.horizontally_stretchable = true
  titlebar.add{type = "sprite-button", name = "close", sprite = "utility/close",
               style = "frame_action_button", tooltip = {"my-mod.close"}}

  -- content: spacing goes on a flow (a frame style has no vertical_spacing)
  local body = frame.add{type = "flow", name = "body", direction = "vertical"}
  body.style.vertical_spacing = 8
  body.add{type = "label", name = "hint", caption = {"my-mod.hint"}}
  local buttons = body.add{type = "flow", name = "buttons", direction = "horizontal"}
  buttons.style.horizontal_spacing = 8
  buttons.add{type = "button", name = "give", caption = {"my-mod.give-button"},
              style = "green_button", tags = {action = "give"}}
  buttons.add{type = "button", name = "quit", caption = {"my-mod.close"},
              style = "button", tags = {action = "close"}}
end

local function close_window(player)
  local window = player.gui.screen[WINDOW]
  if window then window.destroy() end
end

local function ensure_top_button(player)
  if not player.gui.top["my-mod-open"] then
    player.gui.top.add{type = "sprite-button", name = "my-mod-open", sprite = "item/iron-plate",
                       style = "slot_button", tooltip = {"my-mod.open-tooltip"}}
  end
end

-- ONE handler for the whole click event: a second script.on_event would replace this one
script.on_event(defines.events.on_gui_click, function(event)
  local element = event.element
  if not (element and element.valid) then return end
  local player = game.get_player(event.player_index)
  if not player then return end

  if element.name == "my-mod-open" then
    open_window(player)
  elseif element.name == "close" or element.name == "quit" then
    close_window(player)
  elseif element.name == "give" then
    local inserted = player.get_main_inventory().insert{name = "iron-plate", count = 10}
    player.print({"my-mod.given", tostring(inserted)})
  end
end)

script.on_event(defines.events.on_player_created, function(event)
  local player = game.get_player(event.player_index)
  if player then ensure_top_button(player) end
end)

script.on_configuration_changed(function()
  for _, player in pairs(game.players) do ensure_top_button(player) end
end)
```

The non-GUI pieces of this example are contract-checked (`player.get_main_inventory()` →
`LuaInventory`, `insert{name, count}` → number inserted, `player.print(LocalisedString)`); the
window itself must be checked in a real game session — report it as "needs in-game check", not
"tested".

Related files: `locale.md`, `runtime-stage.md`, `pitfalls.md`, `testing.md`, `api-lookup.md`.
