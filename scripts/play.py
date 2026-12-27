#!/usr/bin/env python3
"""Open the real (windowed) Factorio with a mod loaded, in an isolated sandbox — for humans.

  python play.py MOD_DIR                          main menu (Single player -> New game)
  python play.py MOD_DIR --new-game               straight into a fresh freeplay map
  python play.py MOD_DIR --scenario NAME          straight into <mod>/scenarios/<NAME> (GUI testable)
  python play.py MOD_DIR --save FILE              load a save (copied into the sandbox)

The game runs with its own config.ini / write-data / mods folder (only base + this mod), so the
player's saves, mods and settings are untouched. Close the game window to return; the script then
prints the [TEST] lines and errors from the game log.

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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mod_dir", help="mod folder containing info.json")
    ap.add_argument("--scenario", metavar="NAME", help="start the mod's scenario <mod_dir>/scenarios/<NAME> in game")
    ap.add_argument("--save", metavar="FILE", help="load this save file (a copy is used; the original is untouched)")
    ap.add_argument("--new-game", action="store_true", help="create a fresh map and load it (freeplay)")
    ap.add_argument("--seed", default="1", help="map seed for --new-game (default 1)")
    ap.add_argument("--keep", action="store_true", help="keep the sandbox folder after the game closes")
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

    # reuse the player's sprite crop cache (same install and version) so the window starts fast
    crop = os.path.join(env.DATA or "", "crop-cache.dat")
    if env.DATA and os.path.isfile(crop):
        shutil.copy2(crop, os.path.join(sb.write, "crop-cache.dat"))
    # The Steam build restarts itself through Steam when launched from outside (SteamAPI_
    # RestartAppIfNecessary), which makes Steam pop up a "launch with custom parameters" dialog.
    # A steam_appid.txt in the working directory plus SteamAppId/SteamGameId env vars keep the game
    # in this process: no restart, no dialog (verified on 2.1.28).
    with open(os.path.join(sb.root, "steam_appid.txt"), "w", encoding="utf-8") as f:
        f.write("427520\n")
    launch_env = dict(os.environ, SteamAppId="427520", SteamGameId="427520")
    cmd = [env.EXE, "--config", sb.config, "--mod-directory", sb.mods, *extra]
    print("Starting Factorio %s with mod %s %s" % (env.version()[0], name, sb.infos[0]["version"]))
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
