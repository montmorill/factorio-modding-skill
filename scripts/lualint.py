#!/usr/bin/env python3
"""Optional Lua lint with selene (a real Lua linter), configured for Factorio.

  python lualint.py MOD_DIR [--config FILE] [--selene PATH] [--no-install]

selene (Kampfkarren/selene, a single binary) finds general Lua problems: undefined variables,
unused variables, duplicate table keys, if/elseif with the same condition, empty loops,
shadowing, multiple statements per line, parse errors, calls with the wrong argument count.
It is configured for Factorio with:
  - a Factorio standard library (templates/selene/factorio.yml: Lua 5.2 base + the engine globals
    game, script, data, defines, storage, prototypes, settings, remote, commands, rendering,
    helpers, log, serpent, mods, table.deepcopy; io/os/coroutine and Lua's print/dofile/load* removed), and
  - selene rules from MOD_DIR/selene.toml if present, else --config FILE, else
    templates/selene/selene.toml (see that file for the per-rule severity overrides).

The selene binary is looked up in SELENE, PATH, or the per-user cache; if missing it is downloaded
once from the official GitHub release (0.33.0, ~3 MB) unless --no-install is given.

Exit codes: 0 = no errors (warnings allowed), 1 = errors found, 2 = skipped (selene unavailable).
Known limit of the official selene release: Lua 5.2 syntax features are compiled out, so `goto`
and labels (valid in Factorio's Lua 5.2) are reported as parse errors; everything else in the
Factorio std library still works. Factorio-specific traps (empty data:extend, recipe category,
math.randomseed, ...) are covered by lint.py and the game, not by selene.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import env as factorio_env  # noqa: E402

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(SKILL_ROOT, "templates", "selene")
SELENE_VERSION = "0.33.0"
_ASSET = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}
_DIAG = re.compile(r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): (?P<sev>error|warning)\[(?P<lint>[a-z_]+)\]: (?P<msg>.*)$")
_NOISE = ("feature for it is not enabled",)


def _exe_name():
    return "selene.exe" if factorio_env.SYSTEM == "Windows" else "selene"


def _cache_exe():
    return os.path.join(factorio_env.cache_dir(), "tools", "selene", SELENE_VERSION, _exe_name())


def find_selene(explicit=None):
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    env_path = os.environ.get("SELENE")
    if env_path:
        return env_path if os.path.isfile(env_path) else None
    hit = shutil.which("selene") or (shutil.which("selene.exe") if os.name == "nt" else None)
    if hit:
        return hit
    cached = _cache_exe()
    return cached if os.path.isfile(cached) else None


def install_selene(timeout=240):
    """Download the pinned selene release into the per-user cache. Returns the binary path."""
    asset = _ASSET.get(factorio_env.SYSTEM)
    if not asset:
        raise RuntimeError("no selene release asset known for %s" % factorio_env.SYSTEM)
    url = ("https://github.com/Kampfkarren/selene/releases/download/%s/selene-%s-%s.zip"
           % (SELENE_VERSION, SELENE_VERSION, asset))
    dest = _cache_exe()
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "factorio-modding-skill/lualint"})
    tmp_zip = dest + ".zip.part"
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp_zip, "wb") as f:
            shutil.copyfileobj(resp, f)
        with zipfile.ZipFile(tmp_zip) as z:
            member = next((n for n in z.namelist() if os.path.basename(n) in ("selene", "selene.exe")), None)
            if not member:
                raise RuntimeError("no selene binary inside %s" % url)
            with z.open(member) as src, open(dest + ".part", "wb") as out:
                shutil.copyfileobj(src, out)
        os.replace(dest + ".part", dest)
        os.chmod(dest, 0o755)
    finally:
        for p in (tmp_zip, dest + ".part"):
            if os.path.exists(p):
                os.remove(p)
    return dest


def prepare_config(mod_dir, config_path):
    """Write selene.toml + factorio.yml (+ extra std files) into a temp dir; selene runs there."""
    tmp = tempfile.mkdtemp(prefix="factorio-lualint-", dir=factorio_env.tmp_base())
    shutil.copyfile(os.path.join(TEMPLATES, "factorio.yml"), os.path.join(tmp, "factorio.yml"))
    if config_path:
        src_dir = os.path.dirname(os.path.abspath(config_path))
        shutil.copyfile(config_path, os.path.join(tmp, "selene.toml"))
        for fn in os.listdir(src_dir):
            if fn.endswith((".yml", ".yaml")) and not os.path.exists(os.path.join(tmp, fn)):
                shutil.copyfile(os.path.join(src_dir, fn), os.path.join(tmp, fn))
    elif os.path.isfile(os.path.join(mod_dir, "selene.toml")):
        shutil.copyfile(os.path.join(mod_dir, "selene.toml"), os.path.join(tmp, "selene.toml"))
    else:
        shutil.copyfile(os.path.join(TEMPLATES, "selene.toml"), os.path.join(tmp, "selene.toml"))
    return tmp


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mod_dir", help="mod folder containing info.json")
    ap.add_argument("--config", help="selene.toml to use (default: MOD_DIR/selene.toml if present, else templates/selene/selene.toml)")
    ap.add_argument("--selene", help="path to the selene binary")
    ap.add_argument("--no-install", action="store_true", help="do not download selene when it is missing")
    ap.add_argument("--timeout", type=int, default=240, help="seconds for the selene run (default 240)")
    args = ap.parse_args(argv)

    mod_dir = os.path.abspath(args.mod_dir)
    if not os.path.isfile(os.path.join(mod_dir, "info.json")):
        print("ERROR: not a mod folder (no info.json): %s" % mod_dir)
        return 1
    try:
        info = json.load(open(os.path.join(mod_dir, "info.json"), encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print("ERROR: %s" % exc)
        return 1

    selene = find_selene(args.selene)
    if not selene:
        if args.no_install:
            print("SKIP lualint: selene not found (set SELENE / --selene PATH, put selene on PATH, or drop --no-install).")
            return 2
        try:
            selene = install_selene()
        except Exception as exc:  # network, proxy, disk
            print("SKIP lualint: selene not found and download failed: %s" % exc)
            print("  install manually from https://github.com/Kampfkarren/selene/releases (version %s) and set SELENE." % SELENE_VERSION)
            return 2

    tmp = prepare_config(mod_dir, args.config)
    try:
        try:
            r = subprocess.run([selene, "--config", "selene.toml", "--display-style", "Quiet", "--color", "Never", mod_dir],
                               cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=args.timeout)
        except (OSError, subprocess.SubprocessError) as exc:
            print("SKIP lualint: could not run selene: %s" % exc)
            return 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    errors, warnings, fatal = [], [], []
    for line in (r.stdout + "\n" + r.stderr).splitlines():
        s = line.strip()
        if not s or any(n in s for n in _NOISE):
            continue
        m = _DIAG.match(s)
        if m:
            d = m.groupdict()
            try:
                rel = os.path.relpath(os.path.abspath(d["file"]), mod_dir).replace("\\", "/")
            except ValueError:
                rel = d["file"]
            (errors if d["sev"] == "error" else warnings).append((rel, d["line"], d["col"], d["lint"], d["msg"]))
            continue
        if s.startswith("ERROR") or "parse error" in s.lower() or "invalid" in s.lower():
            fatal.append(s)
    for rel, line, col, lint, msg in errors + warnings:
        print("%s:%s:%s [%s] %s: %s" % (rel, line, col, "error" if (rel, line, col, lint, msg) in errors else "warning", lint, msg))
    name = "%s %s" % (info.get("name", "?"), info.get("version", "?"))
    if fatal and not errors and r.returncode not in (0, 1):
        print("SKIP lualint: selene could not run with this configuration:")
        for line in fatal[:5]:
            print("  " + line)
        return 2
    if errors:
        print("FAIL lualint: %s: %d error(s), %d warning(s) (selene %s, std factorio)" % (name, len(errors), len(warnings), SELENE_VERSION))
        print("next step: fix the first error, or relax that rule in selene.toml ([rules] <lint> = \"warn\" or \"allow\")")
        return 1
    print("PASS lualint: %s: 0 error(s), %d warning(s) (selene %s, std factorio)" % (name, len(warnings), SELENE_VERSION))
    return 0


if __name__ == "__main__":
    sys.exit(main())
