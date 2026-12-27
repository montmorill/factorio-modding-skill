#!/usr/bin/env python3
"""Static checks on a mod folder: no game launch, no dependencies, standard library only.

  python lint.py MOD_DIR

Checks:
  info.json       required fields, name/version formats, dependency syntax, self-dependency
  JSON files      every *.json in the mod folder parses
  locale/         every [category] / key exists in all languages (parity), best-effort .cfg parser
  changelog.txt   Factorio changelog grammar, aligned with FMTK's changelog LSP rules (separator
                  exactly 99 dashes, no empty block / trailing separator, Version/Date format,
                  standard category names, duplicate category / entry); top version matches info.json
  Lua smells      Factorio-specific heuristics only (regex; the game is the authority):
                    setting_type = "runtime"            (invalid: startup / runtime-global / runtime-per-user)
                    data:extend({})                     (empty extend array is rejected in 2.1)
                    category = "..." in a recipe        (2.1 merged it into categories = {...})
                    math.randomseed(...)                (does nothing; seeded from the map seed)
                    __self                              (removed in 2.0)
                  General Lua diagnostics (undefined globals, unused variables, duplicate keys,
                  shadowing, syntax, Lua 5.2 vs 5.3) belong to real tools, not to this regex list:
                  scripts/typecheck.py (lua-language-server + FMTK types) or scripts/lualint.py
                  (selene with a Factorio standard library). When selene cannot be found, lint.py
                  runs a fallback for four of them: global.*, os./io. calls, entity.active = and
                  entity.minable = (the last two are read-only in 2.1).

This is a lint, not a verdict: check-data and run-tests prove the mod actually loads and runs.
Exit code 0 = no errors (warnings allowed), 1 = at least one error.
"""
import argparse
import json
import os
import re
import sys

# Factorio-specific heuristics only — things no general Lua linter can know. They are regex
# heuristics (comments/strings/variables can hide from them), not a verdict: the game
# (test.py check-data / run-tests) is the authority for data-stage and loader errors.
# General Lua problems (undefined globals, unused variables, duplicate keys, shadowing, syntax,
# Lua 5.2 vs 5.3 ...) are left to real tools: scripts/typecheck.py (lua-language-server + FMTK
# types) or scripts/lualint.py (selene + a Factorio standard library).
LUA_SMELLS = [
    (re.compile(r'\bsetting_type\s*=\s*["\']runtime["\']'), "error",
     'setting_type "runtime" is invalid; use "startup", "runtime-global" or "runtime-per-user"'),
    (re.compile(r'data:extend\s*\(\s*\{\s*\}\s*\)'), "error",
     "empty data:extend({}) is rejected by Factorio 2.1 ('Invalid array of prototypes'); remove it"),
    (re.compile(r'(?<![\w.])category\s*=\s*["\']'), "warn",
     "prototype 'category' was merged into 'categories = {...}' in 2.1 (applies to recipes and some other prototypes)"),
    (re.compile(r'\bmath\.randomseed\s*\('), "warn",
     "math.randomseed does nothing in Factorio; use a LuaRandomGenerator via game.create_random_generator"),
    (re.compile(r'\b__self\b'), "warn", "__self was removed in Factorio 2.0"),
]

# General Lua / API checks that a real Lua linter does better (selene via scripts/lualint.py, or
# lua-language-server + FMTK types via scripts/typecheck.py). They run here ONLY as a fallback
# when selene cannot be found, so the zero-dependency lint still catches these without Node/Rust.
FALLBACK_LUA_SMELLS = [
    (re.compile(r'(?<![\w.])global\s*[.\[]'), "warn",
     "global was renamed to storage in Factorio 2.0 (fallback check; selene/typecheck know this better)"),
    (re.compile(r'(?<![\w.])(os|io)\.[a-z_]+'), "warn",
     "os/io libraries are not available in Factorio's Lua (fallback check)"),
    (re.compile(r'\.active\s*=\s*[^=]'), "warn",
     "entity.active is read-only in 2.1 (it did nothing / errored); use disabled_by_script"),
    (re.compile(r'\.minable\s*=\s*[^=]'), "warn",
     "entity.minable is read-only in 2.1; use minable_flag"),
]

DEP_RE = re.compile(r"^([?!~+]|\(\?\))?\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?:\s*(>=|<=|==|=|>|<)\s*(\d+\.\d+(?:\.\d+)?))?$")
NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
FACTORIO_VER_RE = re.compile(r"^\d+\.\d+$")


class Report:
    def __init__(self):
        self.errors = 0
        self.warnings = 0

    def add(self, severity, where, message):
        if severity == "error":
            self.errors += 1
        else:
            self.warnings += 1
        print("%-4s %s: %s" % (severity.upper(), where, message))


def check_info(mod_dir, rep):
    path = os.path.join(mod_dir, "info.json")
    if not os.path.isfile(path):
        rep.add("error", "info.json", "missing - the only file a Factorio mod really needs")
        return None
    try:
        with open(path, encoding="utf-8-sig") as f:
            info = json.load(f)
    except json.JSONDecodeError as exc:
        rep.add("error", "info.json", "invalid JSON: %s" % exc)
        return None
    for key in ("name", "version", "title", "author", "factorio_version"):
        if not info.get(key):
            rep.add("error", "info.json", "missing required field %r" % key)
    name = info.get("name", "")
    if name and not NAME_RE.match(name):
        rep.add("error", "info.json", "name %r may only contain letters, digits, '_', '-' and '.'" % name)
    ver = info.get("version", "")
    if ver and not SEMVER_RE.match(ver):
        rep.add("error", "info.json", "version %r must look like 1.2.3" % ver)
    fv = info.get("factorio_version")
    if isinstance(fv, str) and not FACTORIO_VER_RE.match(fv):
        rep.add("error", "info.json", "factorio_version %r must look like \"2.1\"" % fv)
    deps = info.get("dependencies", [])
    if not isinstance(deps, list):
        rep.add("error", "info.json", "dependencies must be a list of strings")
        deps = []
    for d in deps:
        if not isinstance(d, str) or not DEP_RE.match(d.strip()):
            rep.add("error", "info.json", "bad dependency %r (examples: \"base >= 2.1\", \"? optional-mod\", \"! incompatible-mod\")" % (d,))
        elif DEP_RE.match(d.strip()).group(2) == name:
            rep.add("error", "info.json", "the mod depends on itself (%r)" % d)
    return info


def check_json_files(mod_dir, rep):
    for root, dirs, files in os.walk(mod_dir):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".cache")]
        for fn in files:
            if fn.endswith(".json") and not (root == mod_dir and fn == "info.json"):
                p = os.path.join(root, fn)
                try:
                    with open(p, encoding="utf-8-sig") as f:
                        json.load(f)
                except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                    rep.add("error", os.path.relpath(p, mod_dir), "invalid JSON: %s" % exc)


# --------------------------------------------------------------------------- locale

_CFG_SECTION = re.compile(r"^\s*\[([^\]]+)\]\s*$")
_CFG_KEY = re.compile(r"^\s*([^=\s][^=]*?)\s*=(.*)$")


def parse_locale(path):
    """Return {section: set(keys)} for a Factorio locale .cfg file (continuation lines ignored)."""
    out, section = {}, None
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            s = line.rstrip("\n")
            m = _CFG_SECTION.match(s)
            if m:
                section = m.group(1).strip()
                out.setdefault(section, set())
                continue
            if section is None or not s.strip() or s.lstrip().startswith("#"):
                continue
            if s[:1].isspace():
                continue  # continuation of the previous value
            m = _CFG_KEY.match(s)
            if m:
                out[section].add(m.group(1).strip())
    return out


def check_locale(mod_dir, rep):
    loc = os.path.join(mod_dir, "locale")
    if not os.path.isdir(loc):
        rep.add("warn", "locale/", "no locale folder: item/recipe names will show raw prototype names in game")
        return
    data = {}  # lang -> {section: set(keys)}
    for lang in sorted(os.listdir(loc)):
        ldir = os.path.join(loc, lang)
        if not os.path.isdir(ldir):
            continue
        merged = {}
        for fn in sorted(os.listdir(ldir)):
            if fn.endswith(".cfg"):
                try:
                    parsed = parse_locale(os.path.join(ldir, fn))
                except OSError as exc:
                    rep.add("error", "locale/%s/%s" % (lang, fn), str(exc))
                    continue
                for sec, keys in parsed.items():
                    merged.setdefault(sec, set()).update(keys)
        data[lang] = merged
    if not data:
        rep.add("warn", "locale/", "no language folders with .cfg files")
        return
    langs = sorted(data)
    if "en" not in data:
        rep.add("warn", "locale/", "no 'en' locale; English is the fallback language in game")
    all_sections = set()
    for m in data.values():
        all_sections |= set(m)
    for lang in langs:
        for sec in sorted(all_sections):
            missing = set()
            for other in langs:
                missing |= (data[other].get(sec, set()) - data[lang].get(sec, set()))
            for key in sorted(missing)[:10]:
                rep.add("warn", "locale/%s" % lang, "missing [%s] %s (present in another language)" % (sec, key))
            if len(missing) > 10:
                rep.add("warn", "locale/%s" % lang, "... and %d more missing keys in [%s]" % (len(missing) - 10, sec))


# --------------------------------------------------------------------------- changelog

# FMTK's changelog rules (justarandomgeek/vscode-factoriomod-debug 2.1.9, fmtk lsp) — kept in sync
# so lint.py catches the same things without FMTK installed.
FMTK_CATEGORIES = (
    "Major Features", "Features", "Minor Features", "Graphics", "Sounds", "Optimizations",
    "Balancing", "Combat Balancing", "Circuit Network", "Changes", "Bugfixes", "Modding",
    "Scripting", "Gui", "Control", "Translation", "Debug", "Ease of use", "Info", "Locale",
    "Compatibility", "Other",
)
SEPARATOR_LEN = 99
_SEP_LIKE = re.compile(r"^-{2,}\s*$")
_CATEGORY_LINE = re.compile(r"^(?P<indent>[ \t]*)(?P<name>[A-Za-z][A-Za-z ]*):\s*$")
_ENTRY_LINE = re.compile(r"^(?P<indent> *)- ")
_VERSION_LINE = re.compile(r"^Version: (\d+\.\d+(?:\.\d+)?)$")
_DATE_LINE = re.compile(r"^Date: \d{4}-\d{2}-\d{2}$")


def check_changelog(mod_dir, info, rep):
    path = os.path.join(mod_dir, "changelog.txt")
    if not os.path.isfile(path):
        rep.add("warn", "changelog.txt", "missing: the mod portal shows it as the mod's version history")
        return
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        lines = f.read().splitlines()
    if not lines or not _SEP_LIKE.match(lines[0]):
        rep.add("error", "changelog.txt:1", "first line must be the separator line (%d dashes)" % SEPARATOR_LEN)
    top_version = None
    seen_categories, seen_entries, current_category = set(), {}, None
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if not s:
            continue
        if _SEP_LIKE.match(line):
            if len(line.rstrip()) != SEPARATOR_LEN:
                rep.add("error", "changelog.txt:%d" % i,
                        "separator must be exactly %d dashes (FMTK: separator.length); this one has %d"
                        % (SEPARATOR_LEN, len(line.rstrip())))
            nxt = next((l for l in lines[i:] if l.strip()), None)
            if nxt is None or _SEP_LIKE.match(nxt):
                rep.add("error", "changelog.txt:%d" % i,
                        "unexpected separator (FMTK: separator.extra) — a separator starts a new version "
                        "block; one at the end or right after another is an empty section")
            seen_categories, seen_entries, current_category = set(), {}, None
            continue
        if s.startswith("Version:"):
            m = _VERSION_LINE.match(line)
            if not m:
                rep.add("error", "changelog.txt:%d" % i,
                        "version line must be 'Version: X.Y.Z' (FMTK: version.format / version.value), got %r" % s)
            elif top_version is None:
                top_version = m.group(1)
            continue
        if s.startswith("Date:"):
            if not _DATE_LINE.match(line):
                rep.add("error", "changelog.txt:%d" % i, "date must be 'Date: YYYY-MM-DD' (FMTK: date.format), got %r" % s)
            continue
        mc = _CATEGORY_LINE.match(line)
        if mc:
            cname = mc.group("name")
            if mc.group("indent") != "  ":
                rep.add("warn", "changelog.txt:%d" % i, "category should be indented by exactly 2 spaces: '  %s:'" % cname)
            if cname not in FMTK_CATEGORIES:
                rep.add("warn", "changelog.txt:%d" % i,
                        "non-standard category name %r (FMTK: category.nonstandard; standard names: %s)"
                        % (cname, ", ".join(FMTK_CATEGORIES)))
            if cname in seen_categories:
                rep.add("warn", "changelog.txt:%d" % i, "duplicate category %r in this version block (FMTK: category.duplicate)" % cname)
            seen_categories.add(cname)
            current_category = cname
            seen_entries.setdefault(cname, set())
            continue
        me = _ENTRY_LINE.match(line)
        if me:
            indent = len(me.group("indent"))
            if indent < 4:
                rep.add("warn", "changelog.txt:%d" % i,
                        "entry should start with 4 spaces and '- ' (FMTK: entry.prefix), got %d spaces" % indent)
            key = line.rstrip()
            if current_category is not None:
                if key in seen_entries[current_category]:
                    rep.add("error", "changelog.txt:%d" % i,
                            "duplicate entry in [%s] (FMTK: entry.duplicate): %s" % (current_category, s[:60]))
                seen_entries[current_category].add(key)
            continue
        if line.startswith((" ", "\t")):
            continue  # continuation line or nested sub-entry
        rep.add("warn", "changelog.txt:%d" % i,
                "unrecognised line %r (categories are indented 2 spaces, entries 4 spaces + '- ')" % s[:60])
    if top_version and info and info.get("version") and top_version != info["version"]:
        rep.add("warn", "changelog.txt", "top changelog version %s does not match info.json version %s" % (top_version, info["version"]))


# --------------------------------------------------------------------------- lua smells

def _selene_available():
    """True when selene (the real Lua linter that lualint.py wraps) can be found here."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import lualint
        return lualint.find_selene() is not None
    except Exception:
        return False


def check_lua(mod_dir, rep, general_smells=True):
    smells = LUA_SMELLS + (FALLBACK_LUA_SMELLS if general_smells else [])
    for root, dirs, files in os.walk(mod_dir):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".cache")]
        for fn in sorted(files):
            if not fn.endswith(".lua"):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, mod_dir).replace("\\", "/")
            try:
                with open(p, encoding="utf-8-sig", errors="replace") as f:
                    lines = f.read().splitlines()
            except OSError as exc:
                rep.add("error", rel, str(exc))
                continue
            for i, line in enumerate(lines, 1):
                code = line.split("--", 1)[0]
                if not code.strip():
                    continue
                for rx, sev, msg in smells:
                    if rx.search(code):
                        rep.add(sev, "%s:%d" % (rel, i), msg)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mod_dir")
    args = p.parse_args(argv)
    mod_dir = os.path.abspath(args.mod_dir)
    if not os.path.isdir(mod_dir):
        print("ERROR: not a folder: %s" % mod_dir)
        return 1
    rep = Report()
    info = check_info(mod_dir, rep)
    check_json_files(mod_dir, rep)
    check_locale(mod_dir, rep)
    check_changelog(mod_dir, info, rep)
    selene = _selene_available()
    if selene:
        print("note: selene found — general Lua checks (global., os./io., entity.active/minable =) are left to lualint.py / typecheck.py")
    else:
        print("note: selene not found — running the built-in fallback for general Lua checks; install selene (scripts/lualint.py) for the full lint")
    check_lua(mod_dir, rep, general_smells=not selene)
    name = (info or {}).get("name", os.path.basename(mod_dir))
    if rep.errors:
        print("FAIL static checks: %s (%d error(s), %d warning(s))" % (name, rep.errors, rep.warnings))
        return 1
    print("PASS static checks: %s (%d warning(s)); next: test.py check <mod_dir>" % (name, rep.warnings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
