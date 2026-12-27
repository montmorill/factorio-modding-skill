#!/usr/bin/env python3
"""Factorio environment detection and isolated headless sandbox. Standard library only (Python 3.9+).

  python fenv.py            print what was detected (install, data folder, version, DLC)
  python fenv.py --json     the same as JSON

Other scripts in this skill import this module. Resolution order, shared by every tool:

  FACTORIO_ROOT  install folder (contains data/ and bin/). Overrides auto-detection.
  FACTORIO_DATA  the player's write-data folder (saves/, mods/, config/). Overrides auto-detection.

Auto-detection covers Steam libraries (Windows, macOS, Linux), standalone zips in common
locations, the Windows installer, and /opt or /usr/share on Linux.

Adapted from AleCadz/factorio-skill (MIT) and Dev-iL/factorio-modding-skills (MIT);
see THIRD_PARTY_NOTICES.md at the skill root.
"""
import configparser  # noqa: F401  (kept for callers that parse config.ini themselves)
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile

SYSTEM = platform.system()  # Windows, Darwin, Linux
HOME = os.path.expanduser("~")


# --------------------------------------------------------------------------- locating the game

def _steam_libraries():
    """Candidate Factorio folders inside every Steam library on this machine."""
    if SYSTEM == "Windows":
        steams = [os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Steam"),
                  os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Steam")]
    elif SYSTEM == "Darwin":
        steams = [os.path.join(HOME, "Library/Application Support/Steam")]
    else:
        steams = [os.path.join(HOME, p) for p in (".local/share/Steam", ".steam/steam", ".steam/root",
                                                   ".var/app/com.valvesoftware.Steam/.local/share/Steam")]
    libs = []
    for s in steams:
        libs.append(s)
        vdf = os.path.join(s, "steamapps", "libraryfolders.vdf")
        if os.path.exists(vdf):
            with open(vdf, errors="replace") as f:
                libs += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    out = []
    for lib in libs:
        game = os.path.join(lib, "steamapps", "common", "Factorio")
        out.append(os.path.join(game, "factorio.app") if SYSTEM == "Darwin" else game)
    return out


def _root_candidates():
    if SYSTEM == "Windows":
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pfx86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        c = [os.path.join(pf, "Factorio"), os.path.join(pfx86, "Factorio"),
             os.path.join(HOME, "Games", "Factorio"), os.path.join(HOME, "Games", "factorio"),
             os.path.join(HOME, "factorio")]
    elif SYSTEM == "Darwin":
        c = ["/Applications/factorio.app", os.path.join(HOME, "Applications/factorio.app")]
    else:
        c = [os.path.join(HOME, p) for p in ("Games/factorio", "Games/Factorio", "factorio", "Factorio")]
        c += ["/opt/factorio", "/usr/share/factorio"]
    return c + _steam_libraries()


def _normalize_root(path):
    path = os.path.abspath(os.path.expanduser(path))
    if path.endswith(".app"):
        path = os.path.join(path, "Contents")
    return path


def find_root():
    env = os.environ.get("FACTORIO_ROOT")
    if env:
        return _normalize_root(env)
    for c in _root_candidates():
        r = _normalize_root(c)
        if os.path.exists(os.path.join(r, "data", "base", "info.json")):
            return r
    return None


def find_exe(root):
    for rel in ("bin/x64/factorio.exe", "bin/x64/factorio", "MacOS/factorio"):
        p = os.path.join(root, rel)
        if os.path.exists(p):
            return p
    return None


def _system_write_dir():
    if SYSTEM == "Windows":
        return os.path.join(os.environ.get("APPDATA", os.path.join(HOME, "AppData", "Roaming")), "Factorio")
    if SYSTEM == "Darwin":
        return os.path.join(HOME, "Library/Application Support/factorio")
    return os.path.join(HOME, ".factorio")


def _read(path):
    with open(path, errors="replace") as f:
        return f.read()


def _resolve_tokens(value, exe, root):
    value = value.replace("__PATH__executable__", os.path.dirname(exe) if exe else os.path.join(root, "bin", "x64"))
    value = value.replace("__PATH__system-write-data__", _system_write_dir())
    value = value.replace("__PATH__system-read-data__", os.path.join(root, "data"))
    return os.path.normpath(value)


def find_data(root, exe):
    """The player's write-data folder, resolved the same way the game resolves it."""
    env = os.environ.get("FACTORIO_DATA")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    cfgdir, use_system = None, True
    cp = os.path.join(root, "config-path.cfg")
    if os.path.exists(cp):
        for line in _read(cp).splitlines():
            key, _, value = line.strip().partition("=")
            if key == "config-path":
                cfgdir = _resolve_tokens(value, exe, root)
            elif key == "use-system-read-write-data-directories":
                use_system = value.strip().lower() == "true"
    candidates = []
    if cfgdir:
        candidates.append(os.path.join(cfgdir, "config.ini"))
    candidates.append(os.path.join(_system_write_dir() if use_system else root, "config", "config.ini"))
    for ini in candidates:
        if os.path.exists(ini):
            m = re.search(r"^write-data=(.+)$", _read(ini), re.M)
            if m:
                return _resolve_tokens(m.group(1).strip(), exe, root)
    return _system_write_dir() if use_system else root


ROOT = find_root()
EXE = find_exe(ROOT) if ROOT else None
DATA = find_data(ROOT, EXE) if ROOT else None


def require():
    """Raise SystemExit with a clear message if the game installation cannot be found."""
    if not ROOT:
        raise SystemExit("Factorio not found. Set FACTORIO_ROOT to the install folder (the one containing data/ and bin/).")
    if not EXE:
        raise SystemExit("No Factorio executable under %s (looked for bin/x64/factorio.exe, bin/x64/factorio, MacOS/factorio)." % ROOT)


def read_data():
    return os.path.join(ROOT, "data")


def version():
    """Return (full_version, 'major.minor'), e.g. ('2.1.28', '2.1')."""
    v = json.load(open(os.path.join(read_data(), "base", "info.json"), encoding="utf-8"))["version"]
    return v, ".".join(v.split(".")[:2])


def installed_dlc():
    return sorted(d for d in ("space-age", "quality", "elevated-rails") if os.path.isdir(os.path.join(read_data(), d)))


def mods_dir():
    return os.path.join(DATA, "mods")


def saves_dir():
    return os.path.join(DATA, "saves")


def game_running():
    try:
        if SYSTEM == "Windows":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq factorio.exe"], capture_output=True, text=True, errors="replace")
            return "factorio.exe" in r.stdout.lower()
        return subprocess.run(["pgrep", "-x", "factorio"], capture_output=True).returncode == 0
    except (FileNotFoundError, OSError):
        return None


def cache_dir():
    """Per-user cache folder for the downloaded API JSON snapshots and the data dump."""
    if SYSTEM == "Windows":
        base = os.environ.get("LOCALAPPDATA", os.path.join(HOME, "AppData", "Local"))
        d = os.path.join(base, "factorio-modding-skill")
    else:
        d = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.join(HOME, ".cache")), "factorio-modding-skill")
    os.makedirs(d, exist_ok=True)
    return d


def tmp_base():
    return os.environ.get("TMPDIR") or tempfile.gettempdir()


def posix_path(p):
    return os.path.abspath(p).replace("\\", "/")


def copy_mod(src, dst):
    """Copy a mod folder into the sandbox. Symlinks/junctions need privileges on Windows, so copy."""
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.zip", ".cache"))


def read_info(mod_dir):
    """Read and minimally validate a mod's info.json. Returns the dict."""
    path = os.path.join(mod_dir, "info.json")
    if not os.path.isfile(path):
        raise SystemExit("Not a mod folder (no info.json): %s" % mod_dir)
    try:
        with open(path, encoding="utf-8-sig") as f:
            info = json.load(f)
    except json.JSONDecodeError as exc:
        raise SystemExit("info.json is not valid JSON (%s): %s" % (exc, path))
    for key in ("name", "version"):
        if not info.get(key):
            raise SystemExit("info.json is missing %r: %s" % (key, path))
    return info


class Sandbox:
    """A throwaway headless Factorio: its own config.ini, write-data and mod folder in a temp dir.

    Never touches the player's saves, mods or settings, so it can run while the game is open.
    `mod_dirs` are mod folders to load (copied in as `<name>`); `mod_list` maps extra mod names to
    enabled state (e.g. {"space-age": False} to force-disable an installed DLC).
    """

    def __init__(self, mod_dirs=(), mod_list=None, keep=False):
        require()
        self.keep = keep
        self.root = tempfile.mkdtemp(prefix="factorio-sandbox-", dir=tmp_base())
        self.mods = os.path.join(self.root, "mods")
        self.write = os.path.join(self.root, "write")
        os.makedirs(self.mods)
        os.makedirs(self.write)
        self.config = os.path.join(self.root, "config.ini")
        with open(self.config, "w", encoding="utf-8") as f:
            f.write("[path]\nread-data=%s\nwrite-data=%s\n" % (posix_path(read_data()), posix_path(self.write)))
        entries = [{"name": "base", "enabled": True}]
        for name, enabled in (mod_list or {}).items():
            entries.append({"name": name, "enabled": bool(enabled)})
        self.infos = []
        for src in mod_dirs:
            info = read_info(src)
            name = info["name"]
            dst = os.path.join(self.mods, name)
            copy_mod(src, dst)
            self.infos.append(info)
            entries = [e for e in entries if e["name"] != name]
            entries.append({"name": name, "enabled": True})
        with open(os.path.join(self.mods, "mod-list.json"), "w", encoding="utf-8") as f:
            json.dump({"mods": entries}, f, indent=1)

    def run(self, *args, timeout=300):
        """Run factorio.exe with this sandbox. Returns CompletedProcess (stdout/stderr text)."""
        cmd = [EXE, "--config", self.config, "--mod-directory", self.mods, *[str(a) for a in args]]
        try:
            return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout or ""
            err = exc.stderr or ""
            if isinstance(out, bytes):
                out = out.decode("utf-8", "replace")
            if isinstance(err, bytes):
                err = err.decode("utf-8", "replace")
            raise SystemExit("Factorio timed out after %ss: %s\n%s" % (timeout, " ".join(cmd), (out + err)[-1500:]))

    def log(self):
        p = os.path.join(self.write, "factorio-current.log")
        return _read(p) if os.path.exists(p) else ""

    def script_output(self, name):
        return os.path.join(self.write, "script-output", name)

    def tagged(self, tag):
        """Lines a mod wrote with log("<tag> ..."), with the `Script @file:line:` prefix stripped."""
        rx = re.compile(r"^\s*[\d.]+\s+Script @[^:]+:\d+: " + re.escape(tag) + r" ?(.*)$")
        out = []
        for line in self.log().splitlines():
            m = rx.match(line)
            if m:
                out.append(m.group(1))
        return out

    def close(self):
        if self.keep:
            print("(sandbox kept: %s)" % self.root, file=sys.stderr)
        else:
            shutil.rmtree(self.root, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# --------------------------------------------------------------------------- report

def report():
    info = {"system": SYSTEM, "factorio_root": ROOT, "executable": EXE, "data_folder": DATA, "cache": cache_dir()}
    if ROOT and EXE:
        info["version"], info["factorio_version"] = version()
        info["dlc"] = installed_dlc()
        info["mods_folder"] = mods_dir()
        info["game_running"] = game_running()
    info["python"] = sys.version.split()[0]
    return info


if __name__ == "__main__":
    r = report()
    if "--json" in sys.argv:
        print(json.dumps(r, indent=1))
    else:
        for k, v in r.items():
            print("%-18s %s" % (k, v))
        if not ROOT:
            print("\nFactorio was not found. Set FACTORIO_ROOT to the install folder and try again.")
