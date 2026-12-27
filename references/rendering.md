# Rendering: `rendering.*` draw calls and map (chart) tags

Scope: Factorio 2.1.x, base game — `LuaRendering` / `LuaRenderObject` (shapes, text, sprites in the
world) and custom chart tags. Tags: **API** = name, key or payload checked against the official
2.1.28 API JSON (`scripts/lookup_api.py`); **game** = observed headless on 2.1.28 during this
skill's probes; **docs** = official class/auxiliary docs; **(unverified)** = none of these.
Nothing is drawn without a display, so how a drawing *looks* still needs a real game session.

## Object model (**API**, **game**)

- Every `rendering.draw_*{...}` call returns a `LuaRenderObject`. The 1.1 number-id API is gone:
  there is no `rendering.destroy(id)` / `rendering.get(id)` / `only_for_player` / `tag`.
  Change the object through its attributes (`obj.color = ...`, `obj.text = ...`), delete it with
  `obj.destroy()`.
- `obj.id` is a `uint64`, "universally unique for the lifetime of a whole game"; `obj.type` is
  `"text"`, `"line"`, `"circle"`, `"rectangle"`, `"arc"`, `"polygon"`, `"sprite"`, `"animation"`,
  `"light"`, `"bitmap"` (**API**).
- `rendering.get_object_by_id(id)` → object or `nil`; `rendering.get_all_objects(mod_name?)` →
  array of valid objects; `rendering.clear(mod_name?)` destroys all objects (with `mod_name`, only
  that mod's; `""` means objects not owned by a mod, e.g. console-created) (**API**, **game**).
- `obj.valid`, `obj.destroy()`, `obj.bring_to_front()`, `obj.move_to_back()`,
  `obj.set_dashes(dash_length, gap_length)`, `obj.set_corners(left_top, right_bottom)`,
  `obj.set_bitmap_data(...)` (**API**).
- Docs: "If an entity target of an object (except its `orientation_target`) is destroyed or changes
  surface, then the object is also destroyed." Check `.valid` after entity-removal events (**docs**).

## Fields shared by all `draw_*` calls (**API**)

All calls take ONE table (`takes_table = true`). Every call requires `surface` (`SurfaceIdentification`:
a `LuaSurface`, its index or name).

| Field | Meaning |
|---|---|
| `target`, `from`, `to`, `left_top`, `right_bottom`, `vertices` | `ScriptRenderTarget` = a `LuaEntity`, a `MapPosition` `{x, y}`, or `{type = "entity" (or "position"), entity = e, position = p, offset = {0, -1}}`. An entity target follows the entity |
| `color` | `{r, g, b}` or `{r, g, b, a}` (or a `{r, g, b, a}` tuple); required for all shape/text calls, not for `draw_sprite` / `draw_animation` / `draw_light` / `draw_bitmap` (where `color`/`tint` is optional) |
| `time_to_live` | ticks; the object is removed automatically afterwards. Omit = lives forever |
| `blink_interval` | uint16, blink period in ticks |
| `forces`, `players` | render only to these forces / player indexes; `nil` or `{}` = everyone |
| `visible` | boolean, RW |
| `only_in_alt_mode` | `true` = drawn only while alt-mode is on |
| `draw_on_ground` | draw below sprites/entities (not supported for rich text) |
| `tall` | translucent when "Hide tall entities" is active |
| `render_mode` | `"game"` (default), `"chart"`, `"build-cursor"` |

## Draw calls: required fields and notable options (**API**)

| Call | Required fields | Optional fields worth knowing |
|---|---|---|
| `draw_line` | `color`, `width` (pixels), `from`, `to`, `surface` | `gap_length`, `dash_length`, `dash_offset` |
| `draw_text` | `text` (LocalisedString), `surface`, `target`, `color` | `scale`, `font` (default: flying-text font), `alignment` (`"left"` default), `vertical_alignment` (`"top"` default), `orientation`, `scale_with_zoom`, `use_rich_text`, `draw_on_ground` |
| `draw_circle` | `color`, `radius` (tiles), `target`, `surface` | `width` (outline, pixels; 32 px per tile), `filled` (default `false`) |
| `draw_rectangle` | `color`, `left_top`, `right_bottom`, `surface` | `width`, `filled` |
| `draw_arc` | `color`, `min_radius`, `max_radius`, `start_angle`, `angle`, `target`, `surface` | — |
| `draw_polygon` | `color`, `vertices` (array of `ScriptRenderTarget`), `surface` | `target` (offset for non-entity vertices), `orientation` |
| `draw_sprite` | `sprite`, `target`, `surface` | `tint`, `x_scale`, `y_scale`, `render_layer` (default `"arrow"`), `orientation`, `light_mode` |
| `draw_animation` | `animation`, `target`, `surface` | `animation_speed`, `animation_offset`, `animation_frame`, `render_layer`, `tint`, `x_scale`, `y_scale` |
| `draw_light` | `sprite`, `target`, `surface` | `scale` (not `size`), `intensity`, `color`, `minimum_darkness`, `oriented` |
| `draw_bitmap` | `bitmap_width`, `bitmap_height`, `bitmap_format`, `pixels`, `target`, `surface` | `render_layer`, `tint`, scales |

- `render_layer` exists only on `draw_sprite`, `draw_animation` and `draw_bitmap` (it is not a
  parameter of the shape calls). Values come from `RenderLayer`, e.g. `"ground-patch"`, `"floor"`,
  `"lower-object"`, `"object"`, `"higher-object-under"`, `"higher-object-above"`, `"wires"`,
  `"entity-info-icon"`, `"entity-info-icon-above"`, `"air-object"`, `"light-effect"`,
  `"selection-box"`, `"arrow"`, `"cursor"` (**API**).
- `draw_light` takes `scale`, not the 1.1 `size`; `draw_polygon` takes `vertices`, not `points`.
- `scale_with_zoom = true` keeps the text the same size on screen while zooming (it scales with the
  zoom level instead of the world). In a small, far-zoomed camera view (zoom 0.35) such text covers
  the whole picture — leave it `false` there (**API** description, **game** observation by Marcel).
- `text` is a LocalisedString: `{"my-mod.label"}` is shown in each player's own language, whereas
  `display-panel` text is plain text (pitfalls.md). Use `helpers.is_valid_sprite_path(path)` before
  drawing a sprite path assembled from other mods' prototypes (**API**).
- Sprite paths look like `"item/iron-plate"`, `"entity/<name>"`, `"fluid/<name>"`,
  `"virtual-signal/<name>"`, `"technology/<name>"`, `"utility/<name>"` (e.g. `"utility/light_medium"`).

## Reading and changing an object (**API**)

`LuaRenderObject` exposes the fields above as read/write attributes (`color`, `width`, `from`,
`to`, `dash_length`, `gap_length`, `dash_offset`, `target`, `orientation`, `scale`, `text`, `font`,
`alignment`, `vertical_alignment`, `scale_with_zoom`, `use_rich_text`, `filled`, `radius`,
`left_top`, `right_bottom`, `max_radius`, `min_radius`, `start_angle`, `angle`, `vertices`,
`sprite`, `x_scale`, `y_scale`, `render_layer`, `intensity`, `minimum_darkness`, `oriented`,
`animation`, `time_to_live`, `blink_interval`, `forces`, `players`, `visible`, `draw_on_ground`,
`only_in_alt_mode`, `render_mode`, `tall`, `surface`, `valid`) plus the methods listed above.
Assigning `obj.text = {"my-mod.other-key"}` or `obj.color = {1, 0, 0}` is the normal update path.

## Save/load, `on_load` and cleanup (**game**, 2.1.28 headless; **docs**)

Probe results on 2.1.28 (objects drawn in `on_init`, checked in the next launch = a load):

- Render objects **survive save/load**: the `storage` reference was still valid, `obj.valid == true`;
  `rendering.get_object_by_id(storage.obj_id)` returned the object and
  `rendering.get_all_objects(script.mod_name)` listed it. `obj.destroy()` then made `valid` false
  and `get_object_by_id` returned `nil`; `rendering.clear(script.mod_name)` removed every object.
- Inside `on_load`, `rendering` and `game` are `nil` (no error — they are simply not available; the
  data-lifecycle page says "Access to the game and rendering objects is not available"), while
  `storage` is readable. So **do not re-draw or re-register render objects in `on_load`**.
- Consequence: keep the `LuaRenderObject` itself in `storage` (LuaObjects may be stored) or its
  `id` and look it up with `rendering.get_object_by_id(id)`; the engine keeps the object alive
  across loads without any script work. When you rebuild (e.g. in `on_configuration_changed`),
  clear first (`rendering.clear(script.mod_name)`) or `destroy()` the stored objects, otherwise
  the old ones stay and you draw duplicates.
- Objects whose target entity dies are destroyed with it, so the stored reference turns invalid;
  check `.valid` before touching anything.

## Performance (documented guidance)

- Short-lived markers: set `time_to_live` so nothing has to be cleaned up.
- Long-lived markers: keep the object in `storage`, update attributes, call `destroy()` when done;
  do not destroy and re-create every tick.
- Use `target = entity` (or `from`/`to` = entities) so the drawing follows the entity without any
  script work.
- Draw on events or in `on_nth_tick`, never every tick; bound the number of objects and count them
  in `storage`. `players`/`forces` restrict who sees an object.

## Chart (map) tags (**API**)

```lua
local tag = force.add_chart_tag(surface, {
  position = {x = 10, y = -4},
  text = "My outpost",
  icon = {type = "virtual", name = "signal-A"},   -- SignalID; icon, text or both
})
if tag then
  tag.text = "My outpost (idle)"   -- plain string, RW
  -- tag.destroy()
end
for _, t in pairs(force.find_chart_tags(surface, {{0, 0}, {100, 100}})) do
  local where, label = t.position, t.text
end
```

- `LuaForce.add_chart_tag(surface, tag)` returns a `LuaCustomChartTag` or `nil` when the position
  is not valid for a tag; "the chunk must be charted for a tag to be valid at that location".
  `ChartTagSpec` = `{position (required), text?, icon? (SignalID), last_user?}`; either `icon` or
  `text` (or both) must be given (**API**).
- `LuaCustomChartTag` members: `text` (string, RW), `icon` (SignalID, RW; `nil` removes it),
  `position`, `force`, `surface`, `tag_number`, `last_user`, `valid`, `destroy()` (**API**).
  There is **no** `tag` member in 2.1.28 — the label attribute is `text`.
- `LuaForce.find_chart_tags(surface, area?)` returns the tags (optional `area` = `BoundingBox`,
  `{{x1, y1}, {x2, y2}}`); `LuaForce.remove_chart_tag` does not exist — call `tag.destroy()`.
- Events: `on_chart_tag_added`, `on_chart_tag_modified`, `on_chart_tag_removed`, each with `tag`
  (plus `force`, optional `player_index`) (**API**).
- Tags exist per force and surface; there is no `on_mod_disabled` — a removed mod's render objects
  are gone with the mod (**docs/API**; no such event in `defines.events`).

## Example: temporary radius ring and a label that follows a machine

```lua
-- Show a roboport's logistic radius for 10 seconds (600 ticks) to one player.
local function flash_logistic_radius(roboport, player_index)
  if not (roboport and roboport.valid) then return nil end
  return rendering.draw_circle{
    surface = roboport.surface, target = roboport,
    radius = roboport.prototype.logistic_radius,      -- LuaEntityPrototype.logistic_radius
    color = {r = 0, g = 1, b = 0, a = 0.15}, filled = true,
    draw_on_ground = true, players = {player_index}, time_to_live = 600,
  }
end

-- A permanent label above a machine, stored so it can be updated or removed later.
local function label_machine(machine, text)
  storage.labels = storage.labels or {}
  local old = storage.labels[machine.unit_number]
  if old and old.valid then old.destroy() end
  storage.labels[machine.unit_number] = rendering.draw_text{
    surface = machine.surface,
    target = {type = "entity", entity = machine, offset = {0, -2}},
    text = text, color = {1, 1, 1}, scale = 1, alignment = "center",
    use_rich_text = true, only_in_alt_mode = true,
  }
end

-- Cleanup (e.g. in on_configuration_changed or when the machine is removed):
local function clear_labels()
  rendering.clear(script.mod_name)     -- removes every render object this mod owns
  storage.labels = nil
end
```

Related files: `runtime-stage.md`, `pitfalls.md`, `testing.md`, `api-lookup.md`.
