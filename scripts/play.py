#!/usr/bin/env python3
"""Open the real (windowed) Factorio with a mod loaded, in an isolated sandbox — for humans.

  python play.py MOD_DIR                          main menu (Single player -> New game)
  python play.py MOD_DIR --new-game               straight into a fresh freeplay map
  python play.py MOD_DIR --scenario NAME          straight into <mod>/scenarios/<NAME> (GUI testable)
  python play.py MOD_DIR --save FILE              load a save (copied into the sandbox)

The game runs with its own config.ini / write-data / mods folder (only base + this mod), so the
player's saves, mods and settings are untouched. Close the game window to return; the script then
prints the [TEST] lines and errors from the game log.

A windowed start spends most of its time building the sprite atlas (~20-25 s for base + one mod:
4752 base-game bitmaps). The script enables Factorio's compressed sprite atlas cache (config.ini
[graphics] cache-sprite-atlas=true, compress-sprite-atlas-cache=true) and starts with
--disable-audio. What the cache covers (verified on 2.1.28): atlas-cache.dat (~335 MB) holds the
base game's sprites only - a mod's own bitmaps are loaded from its PNGs every run (warm log:
"Parallel sprite loader initialized ... bitmaps: 5" for a 5-PNG mod), so changing mod prototypes,
info.json or sprites never invalidates the cache and never shows stale art. A hit also needs the
small crop-cache.dat (~2 MB); without it the game still loads all 4752 base bitmaps (~23 s instead
of ~14 s). Both files are kept in the per-user cache between runs; the game itself rewrites them
after a Factorio update or a graphics-settings change, and the script copies them back.
Measured: first run ~25 s, later runs ~9-10 s to a loaded scenario (~17 s with audio).
--no-atlas-cache / --audio turn the shortcuts off.

The Steam build would relaunch itself through Steam otherwise (which makes Steam show its
"launch with custom parameters" dialog); the script writes steam_appid.txt (427520) into the
sandbox, runs the game from there with SteamAppId/SteamGameId set, and still tolerates a restart
by waiting for the game process by its command line. Ctrl+C stops waiting and leaves the game
and the sandbox in place (the sandbox is printed).

Exit codes: 0 = game ran and closed without log errors, 1 = log errors (or the game never started),
2 = skipped (Factorio not found).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import env  # noqa: E402
import test as testmod  # noqa: E402


def _running_pids(marker):
    """PIDs of factorio.exe processes whose command line mentions `marker` (the sandbox name)."""
    if os.name == "nt":
        ps = ("Get-CimInstance Win32_Process -Filter \"name='factorio.exe'\" | "
              "Where-Object { $_.CommandLine -like '*%s*' } | Select-Object -Expand ProcessId" % marker)
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=30)
        return [l.strip() for l in r.stdout.splitlines() if l.strip().isdigit()]
    try:
        r = subprocess.run(["pgrep", "-f", marker], capture_output=True, text=True)
        return [l.strip() for l in r.stdout.splitlines() if l.strip().isdigit()]
    except OSError:
        return []


def _player_crop_cache():
    return os.path.join(env.DATA, "crop-cache.dat") if env.DATA else None


def _atlas_cache_setup(sb, enabled=True):
    """Enable the sprite atlas cache in the sandbox and seed it from the per-user store.

    Seeds atlas-cache.dat (hardlinked; the game writes through to the store) and crop-cache.dat
    (copied; from the store, else from the player's Factorio data folder). Returns a dict of
    store/sandbox paths and flags, or None when disabled.
    """
    if not enabled:
        return None
    with open(sb.config, "a", encoding="utf-8") as f:
        f.write("\n[graphics]\ncache-sprite-atlas=true\ncache-sprite-atlas-count=1\n"
                "compress-sprite-atlas-cache=true\n")
    store_dir = os.path.join(env.cache_dir(), "atlas-cache")
    os.makedirs(store_dir, exist_ok=True)
    info = {"atlas_store": os.path.join(store_dir, "atlas-cache.dat"),
            "atlas_dst": os.path.join(sb.write, "atlas-cache.dat"),
            "crop_store": os.path.join(store_dir, "crop-cache.dat"),
            "crop_dst": os.path.join(sb.write, "crop-cache.dat"),
            "warm": False, "crop": False}
    if os.path.isfile(info["atlas_store"]):
        try:
            os.link(info["atlas_store"], info["atlas_dst"])  # same volume: no copy
            info["warm"] = True
        except OSError:
            try:
                shutil.copy2(info["atlas_store"], info["atlas_dst"])
                info["warm"] = True
            except OSError:
                info["warm"] = False
    # crop-cache.dat is small but decides whether the atlas cache helps at all: without it the game
    # still loads all 4752 base bitmaps (~23 s instead of ~14 s even with a warm atlas cache).
    for src in (info["crop_store"], _player_crop_cache()):
        if src and os.path.isfile(src):
            try:
                shutil.copy2(src, info["crop_dst"])
                info["crop"] = True
                break
            except OSError:
                pass
    return info


def _copy_back(store, dst):
    """Copy dst over store if they are different files (or the store's copy is outdated)."""
    if not os.path.isfile(dst):
        return
    if os.path.isfile(store):
        try:
            if os.path.samefile(store, dst):  # hardlink: the game already wrote through
                return
        except OSError:
            pass
        if (os.path.getmtime(store) == os.path.getmtime(dst)
                and os.path.getsize(store) == os.path.getsize(dst)):
            return
    tmp = store + ".part"
    shutil.copy2(dst, tmp)
    os.replace(tmp, store)


def _atlas_cache_sync(cache):
    """Copy the sandbox's cache files back to the store if the game rebuilt them."""
    for key in ("atlas", "crop"):
        try:
            _copy_back(cache[key + "_store"], cache[key + "_dst"])
        except OSError as exc:
            print("note: could not update the sprite atlas cache (%s): %s" % (key, exc))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mod_dir", help="mod folder containing info.json")
    ap.add_argument("--scenario", metavar="NAME", help="start the mod's scenario <mod_dir>/scenarios/<NAME> in game")
    ap.add_argument("--save", metavar="FILE", help="load this save file (a copy is used; the original is untouched)")
    ap.add_argument("--new-game", action="store_true", help="create a fresh map and load it (freeplay)")
    ap.add_argument("--seed", default="1", help="map seed for --new-game (default 1)")
    ap.add_argument("--keep", action="store_true", help="keep the sandbox folder after the game closes")
    ap.add_argument("--no-atlas-cache", action="store_true",
                    help="do not use the sprite atlas cache (first start builds it: ~1.1 GB in the user cache)")
    ap.add_argument("--audio", action="store_true",
                    help="load the game's sounds (default: --disable-audio for a faster start, ~5 s less)")
    ap.add_argument("--timeout", type=int, default=3600, help="give up waiting after this many seconds (default 3600)")
    args = ap.parse_args(argv)
    if sum(bool(x) for x in (args.scenario, args.save, args.new_game)) > 1:
        ap.error("use only one of --scenario, --save, --new-game")
    mod_dir = os.path.abspath(args.mod_dir)
    if not os.path.isfile(os.path.join(mod_dir, "info.json")):
        print("ERROR: not a mod folder (no info.json): %s" % mod_dir)
        return 1
    try:
        env.require()
    except SystemExit as exc:
        print(str(exc))
        return 2

    sb = env.Sandbox([mod_dir], keep=True)
    name = sb.infos[0]["name"]
    extra = []
    if args.scenario:
        if not os.path.isfile(os.path.join(mod_dir, "scenarios", args.scenario, "control.lua")):
            print("ERROR: no scenario %s (expected %s)" % (args.scenario, os.path.join("scenarios", args.scenario, "control.lua")))
            sb.close()
            return 1
        extra = ["--load-scenario", "%s/%s" % (name, args.scenario)]
    elif args.save:
        src = os.path.abspath(args.save)
        if not os.path.isfile(src):
            print("ERROR: no save file: %s" % src)
            sb.close()
            return 1
        dst = os.path.join(sb.root, "save.zip")
        shutil.copy2(src, dst)
        extra = ["--load-game", dst]
    elif args.new_game:
        save = os.path.join(sb.root, "new-game.zip")
        r = sb.run("--create", save, "--map-gen-seed", str(args.seed), timeout=300)
        if r.returncode != 0 or not os.path.isfile(save):
            print("FAIL: could not create a map:\n%s" % (r.stdout + r.stderr)[-1000:])
            sb.close()
            return 1
        extra = ["--load-game", save]

    # The Steam build restarts itself through Steam when launched from outside (SteamAPI_
    # RestartAppIfNecessary), which makes Steam pop up a "launch with custom parameters" dialog.
    # A steam_appid.txt in the working directory plus SteamAppId/SteamGameId env vars keep the game
    # in this process: no restart, no dialog (verified on 2.1.28).
    with open(os.path.join(sb.root, "steam_appid.txt"), "w", encoding="utf-8") as f:
        f.write("427520\n")
    launch_env = dict(os.environ, SteamAppId="427520", SteamGameId="427520")
    cache = _atlas_cache_setup(sb, not args.no_atlas_cache)
    if cache is None:  # --no-atlas-cache: still reuse the player's crop cache
        crop = _player_crop_cache()
        if crop and os.path.isfile(crop):
            shutil.copy2(crop, os.path.join(sb.write, "crop-cache.dat"))
    speed = [] if args.audio else ["--disable-audio"]
    cmd = [env.EXE, "--config", sb.config, "--mod-directory", sb.mods, *speed, *extra]
    print("Starting Factorio %s with mod %s %s" % (env.version()[0], name, sb.infos[0]["version"]))
    if cache:
        if not cache["warm"]:
            state = "cold - first run builds it (~335 MB in the user cache)"
        elif cache["crop"]:
            state = "warm (about 9-10 s start)"
        else:
            state = "warm atlas cache, but no crop-cache.dat yet: this run still loads all bitmaps (~23 s)"
        print("  sprite atlas cache: %s" % state)
    print("  " + (" ".join(extra) if extra else "main menu (Single player -> New game)"))
    print("  sandbox: %s" % sb.root)
    print("  close the game window to return here (Ctrl+C leaves the game running).")
    p = subprocess.Popen(cmd, cwd=sb.root, env=launch_env)
    marker = os.path.basename(sb.root)
    t0, saw_running, idle = time.time(), False, 0
    try:
        while time.time() - t0 < args.timeout:
            pids = _running_pids(marker)
            if pids:
                saw_running, idle = True, 0
            else:
                if p.poll() is None:
                    pass  # the launcher process is still alive (Steam start)
                elif saw_running:
                    break  # the game closed
                else:
                    idle += 1
                    if idle >= 25:  # never saw the game process: it failed to start
                        break
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopped waiting; the game window (if open) is still running with sandbox %s" % sb.root)
        return 130

    if cache:
        _atlas_cache_sync(cache)
    log = sb.log()
    scan = testmod.scan_log(log)
    for ok, tname in scan["tests"][-10:]:
        print("%s [TEST] %s" % ("PASS" if ok else "FAIL", tname))
    errors = scan["errors"]
    for e in errors[:5]:
        print("ERROR [%s stage] %s: %s" % (e["stage"], e["where"] or "unlocated", e["message"]))
    closed = "Goodbye" in log
    timed_out = not closed and (time.time() - t0) >= args.timeout
    if not saw_running:
        print("FAIL play: the game process did not start (log: %s)" % os.path.join(sb.root, "write", "factorio-current.log"))
    elif timed_out:
        print("game is still running after %ss (stopped waiting; close the window yourself)" % args.timeout)
    elif errors:
        print("game closed with %d error line(s) in the log" % len(errors))
    else:
        print("game closed cleanly%s" % ("" if closed else " (no 'Goodbye' line in the log)"))
    if args.keep or errors or not saw_running or timed_out:
        print("sandbox kept: %s" % sb.root)
    else:
        shutil.rmtree(sb.root, ignore_errors=True)
    return 1 if errors or not saw_running else 0


if __name__ == "__main__":
    sys.exit(main())
