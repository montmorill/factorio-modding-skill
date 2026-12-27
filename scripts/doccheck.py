#!/usr/bin/env python3
"""Check the API names mentioned in the skill's docs against the official API JSON (doc drift).

  python doccheck.py [--version V] [--files FILE ...]

Scans SKILL.md, README.md and references/*.md for
  - Lua* class names (LuaEntity, LuaGuiElement, ...)
  - defines.<group>[.<value>] references
and verifies they exist in the Factorio API JSON of the installed game version (the game's
doc-html/ first, then the cache; nothing is downloaded). Accepted without complaint:
  - plurals of existing names (LuaObjects, LuaEntities, ...),
  - product names and names the docs mention on purpose as removed or nonexistent (KNOWN_ABSENT).
Anything else is reported as file:line: unknown API name, which usually means a typo or doc drift.

Exit codes: 0 = all names exist, 1 = unknown names found, 2 = skipped (no API JSON available).
"""
import argparse
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lookup  # noqa: E402

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Names the docs deliberately use although they are not in the 2.1.28 API:
#   removed in 2.0/2.1: LuaFluidBox, LuaGroup (-> LuaItemGroup/LuaItemSubGroup), LuaLocomotive,
#   LuaRollingStock, LuaScheduleRecord, LuaScheduleInterrupt, LuaStorageTankControlBehavior,
#   defines.control_behavior.logistic_container (exclusive_mode), defines.control_behavior.type
#   (storage_tank), defines.default_icon_size, defines.inventory.furnace_source,
#   defines.relative_gui_type.storage_tank_gui, defines.train_state.path_lost
#   nonexistent examples in pitfalls / testing: defines.comparator, defines.quality,
#   defines.circuit_connector, defines.inventory.no_such_slot
#   product name: LuaLS (Lua Language Server)
KNOWN_ABSENT_LUA = {
    "LuaLS", "LuaFluidBox", "LuaGroup", "LuaLocomotive", "LuaRollingStock",
    "LuaScheduleInterrupt", "LuaScheduleRecord", "LuaStorageTankControlBehavior",
}
KNOWN_ABSENT_DEFINES = {
    "defines.circuit_connector", "defines.comparator", "defines.control_behavior.logistic_container",
    "defines.control_behavior.type", "defines.default_icon_size", "defines.inventory.furnace_source",
    "defines.inventory.no_such_slot", "defines.quality", "defines.relative_gui_type.storage_tank_gui",
    "defines.train_state.path_lost",
}

LUA_RE = re.compile(r"\bLua[A-Z][A-Za-z0-9]*\b")
DEF_RE = re.compile(r"\bdefines\.([a-z_][a-z0-9_]*)(?:\.([a-z_][a-z0-9_]*))?")


def api_symbols(version):
    """(all symbol names, {define group: set(values)}) from the official runtime+prototype JSON."""
    rt, _ = lookup.load_doc("runtime", version, fetch=False)
    pt, _ = lookup.load_doc("prototype", version, fetch=False)
    names = set()
    for group in ("classes", "events", "concepts", "defines", "global_objects", "global_functions"):
        names |= {o.get("name") for o in rt.get(group, [])}
    for group in ("prototypes", "types"):
        names |= {o.get("name") for o in pt.get(group, [])}
    defines = {d.get("name"): {v.get("name") for v in d.get("values", [])} for d in rt.get("defines", [])}
    return names, defines


def _is_plural(tok, names):
    if tok.endswith("s") and tok[:-1] in names:
        return True
    return tok.endswith("ies") and (tok[:-3] + "y") in names  # LuaEntities -> LuaEntity


def check_text(text, names, defines):
    """Yield (line, token, kind) for every API name in text that does not exist."""
    for lineno, line in enumerate(text.splitlines(), 1):
        for m in LUA_RE.finditer(line):
            tok = m.group(0)
            if tok in names or tok in KNOWN_ABSENT_LUA or _is_plural(tok, names):
                continue
            yield lineno, tok, "Lua class"
        for m in DEF_RE.finditer(line):
            group, value = m.group(1), m.group(2)
            token = "defines.%s%s" % (group, "." + value if value else "")
            if token in KNOWN_ABSENT_DEFINES:
                continue
            if group not in defines:
                yield lineno, token, "define group"
            elif value and value not in defines[group]:
                yield lineno, token, "define value"


def default_files():
    files = [os.path.join(SKILL_ROOT, "SKILL.md"), os.path.join(SKILL_ROOT, "README.md")]
    files += sorted(glob.glob(os.path.join(SKILL_ROOT, "references", "*.md")))
    return [f for f in files if os.path.isfile(f)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default=None, help="Factorio version (default: installed game version)")
    ap.add_argument("--files", nargs="*", default=None, help="markdown files to check (default: SKILL.md, README.md, references/*.md)")
    args = ap.parse_args(argv)
    try:
        import env
        version = args.version or (env.version()[0] if (env.ROOT and env.EXE) else "latest")
        names, defines = api_symbols(version)
    except Exception as exc:
        print("SKIP doccheck: no official API JSON available for this version (%s). "
              "Needs the installed game's doc-html/ or a cached snapshot." % exc)
        return 2
    files = args.files or default_files()
    findings, lua_hits, def_hits = [], 0, 0
    for path in files:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        lua_hits += sum(1 for _ in LUA_RE.finditer(text))
        def_hits += sum(1 for _ in DEF_RE.finditer(text))
        for lineno, token, kind in check_text(text, names, defines):
            rel = os.path.relpath(path, SKILL_ROOT).replace("\\", "/")
            findings.append((rel, lineno, token, kind))
    for rel, lineno, token, kind in findings:
        print("%s:%d: unknown API name %r (%s)" % (rel, lineno, token, kind))
    if findings:
        print("FAIL doccheck: %d unknown API name(s) in %d file(s) (if a name is deliberately mentioned as "
              "removed/nonexistent, add it to KNOWN_ABSENT_* in scripts/doccheck.py)"
              % (len(findings), len({f[0] for f in findings})))
        return 1
    print("PASS doccheck: %d file(s), %d Lua* mentions and %d defines.* references checked against the "
          "Factorio %s API JSON; all names exist" % (len(files), lua_hits, def_hits, version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
