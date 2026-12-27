#!/usr/bin/env python3
"""Headless tests for a Factorio mod against the locally installed game, in an isolated sandbox.

  python test.py check-data    MOD_DIR [--expect TYPE/NAME]... [--allow-unused] [--dump-to FILE]
  python test.py run-tests     MOD_DIR [--ticks N] [--seed S]
  python test.py test-scenario MOD_DIR SCENARIO [--ticks N] [--arg STRING]
  python test.py test-scenario MOD_DIR --save FILE [--ticks N] [--arg STRING]
  python test.py scan-log      LOGFILE
  python test.py check         MOD_DIR [--ticks N] [--scenario-ticks N]   (check-data + run-tests + all scenarios)

check-data  runs `factorio --dump-data --check-unused-prototype-data` with the mod loaded and
            passes when the game exits 0, the log has no errors, the mod actually loaded, and
            data-raw-dump.json parses. Catches data-stage (prototype) errors.
run-tests   creates a fresh map with the mod (`--create`) and then runs it for N ticks headless
            (`--benchmark`). The mod reports results by calling
                log("[TEST] PASS <name>")            or
                log("[TEST] FAIL <name>: <detail>")
            from on_init / on_load or from tick handlers. Passes when both launches exit 0,
            nothing errors, no test fails and at least one test reported.
test-scenario  runs `factorio --test-scenario <mod>/<scenario> --test-ticks N`: the game's own
            headless test mode WITH a player (player 1 exists from the first tick), so
            `player.gui.*` code actually runs. The scenario is `<mod>/scenarios/<name>/control.lua`
            and decides the outcome with `script.finish_test(passed)` (exit code 0/1). GUI elements
            are built for real but nothing is drawn. Passes when the game exits 0, the log says
            "Test passed", nothing errored and no [TEST] FAIL line was logged. `--test-ticks N` makes
            the game exit 0 even when the test never finished, so the harness requires "Test passed".
            `--arg STRING` is readable in the scenario as `script.test_arg`.
            `--save FILE` uses `factorio --test-save FILE` instead: a save made with the mod loaded
            is copied into the sandbox and loaded; the mod's own script calls script.finish_test().
            `check` runs check-data, run-tests and then every scenario found under scenarios/.
scan-log    parses a factorio-current.log for errors and [TEST] lines without running the game.

The player's own saves, mods and settings are never touched: each run uses a temporary
write-data folder, config.ini and mod directory. Exit code 0 = PASS, 1 = FAIL.

Adapted from Dev-iL/factorio-modding-skills (MIT) and AleCadz/factorio-skill (MIT);
see THIRD_PARTY_NOTICES.md at the skill root.
"""
import argparse
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import env  # noqa: E402

TEST_MARK = "[TEST]"

# --------------------------------------------------------------------------- log parsing

_ENTRY = re.compile(r"^\s*(\d+(?:\.\d+)?) (.*)$")
_TEST = re.compile(r"\[TEST\]\s+(PASS|FAIL)\s+(.+?)\s*$")
_VERDICT = re.compile(r"Test (passed|failed) at tick (\d+)")
_FILE_REF = re.compile(r"__(?P<mod>[\w.\-]+)__/(?P<file>[^\s:]+\.lua):(?P<line>\d+)")
_PROTO = re.compile(r'(?:loading|load)\s+(?P<kind>\S+)\s+prototype\s+"(?P<name>[^"]+)"')
_PROP = re.compile(r"(?:property tree at |Value )ROOT\.(?P<path>[\w.\-]+)")
_DATA_FILES = {"data.lua", "data-updates.lua", "data-final-fixes.lua",
               "settings.lua", "settings-updates.lua", "settings-final-fixes.lua"}
_EXCERPT = 12


def _entries(text):
    """Group the log into (seconds, body) entries; lines without a timestamp continue the entry."""
    out = []
    for line in text.splitlines():
        m = _ENTRY.match(line)
        if m:
            out.append((float(m.group(1)), [m.group(2)]))
        elif out:
            out[-1][1].append(line)
    return [(t, "\n".join(lines).rstrip()) for t, lines in out]


def _headline(body):
    """The line that says what went wrong; for a mod crash, the Lua error rather than the boilerplate."""
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    if "non-recoverable error" in body:
        for i, ln in enumerate(lines):
            if ln.startswith("Error while running event"):
                # the next line is the actual Lua error message
                nxt = lines[i + 1] if i + 1 < len(lines) and not lines[i + 1].startswith("stack traceback") else ""
                return (ln + ": " + nxt) if nxt else ln
        return next((ln for ln in lines if _FILE_REF.search(ln)), lines[0] if lines else body)
    return lines[0] if lines else body.strip()


def _locate(body, initialised):
    stage = "unknown"
    where = ""
    refs = list(_FILE_REF.finditer(body))
    ref = next((m for m in refs if m["mod"] != "core"), refs[0] if refs else None)
    if ref:
        where = "%s: %s:%s" % (ref["mod"], ref["file"], ref["line"])
        top = ref["file"].rsplit("/", 1)[-1]
        if top in _DATA_FILES:
            stage = "data"
        elif top == "control.lua":
            stage = "control"
    proto = _PROTO.search(body)
    if proto:
        where = "%s prototype '%s'" % (proto["kind"], proto["name"])
        prop = _PROP.search(body)
        if prop:
            where += " (ROOT.%s)" % prop["path"]
        stage = "data"
    elif not ref and (prop := _PROP.search(body)):
        where = "ROOT.%s" % prop["path"]
        stage = "data"
    if stage == "unknown":
        stage = "control" if initialised else "data"
    return where, stage


def scan_log(text, unused_is_error=True):
    """Return dict(errors=[...], warnings=[...], tests=[(passed, name)])."""
    errors, warnings, tests = [], [], []
    initialised = False
    for seconds, body in _entries(text):
        if "Factorio initialised" in body:
            initialised = True
        if body.startswith("Error"):
            where, stage = _locate(body, initialised)
            errors.append({"stage": stage, "where": where, "message": _headline(body),
                           "excerpt": body.splitlines()[:_EXCERPT], "time": seconds})
            continue
        if body.startswith("Warning"):
            if "was not used" in body and unused_is_error:
                where, stage = _locate(body, initialised)
                msg = _headline(body) + "  (unknown or misspelt prototype property)"
                errors.append({"stage": stage or "data", "where": where, "message": msg,
                               "excerpt": msg.splitlines()[:_EXCERPT], "time": seconds})
            else:
                where, stage = _locate(body, initialised)
                warnings.append({"stage": stage, "where": where, "message": _headline(body),
                                 "excerpt": body.splitlines()[:_EXCERPT], "time": seconds})
            continue
        if "Script @" in body:
            for m in _TEST.finditer(body):
                tests.append((m.group(1) == "PASS", m.group(2)))
    return {"errors": errors, "warnings": warnings, "tests": tests}


def scan_console(text):
    """Errors printed only on the console (some load failures never reach the log)."""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(("Error", "Failed to load mod", "Missing required dependency")) or "non-recoverable error" in s:
            if not any(s in e["message"] for e in out):
                out.append({"stage": "unknown", "where": "", "message": s, "excerpt": [s], "time": -1.0})
    return out


def format_finding(f, log_name="factorio-current.log"):
    head = "ERROR [%s stage] %s: %s" % (f["stage"], f["where"] or "unlocated", f["message"])
    body = "\n".join("    | " + line for line in f["excerpt"])
    src = "console output" if f["time"] < 0 else "%s @ %.3fs" % (log_name, f["time"])
    return "%s\n  log excerpt (%s):\n%s" % (head, src, body)


def _loaded_mods(log):
    return set(re.findall(r"Checksum of (\S+): \d+", log))


def _mod_label(info):
    return "%s %s" % (info.get("name", "?"), info.get("version", "?"))


# --------------------------------------------------------------------------- commands

def cmd_check_data(args):
    with env.Sandbox([args.mod_dir], keep=args.keep) as sb:
        info = sb.infos[0]
        name = _mod_label(info)
        r = sb.run("--dump-data", "--check-unused-prototype-data", timeout=args.timeout)
        log = sb.log()
        scan = scan_log(log, unused_is_error=not args.allow_unused)
        problems = scan["errors"] or scan_console(r.stdout + "\n" + r.stderr)
        for f in scan["warnings"]:
            print("warning [%s] %s: %s" % (f["stage"], f["where"] or "unlocated", f["message"]))
        if r.returncode != 0 or problems:
            for f in problems:
                print(format_finding(f))
            if not problems:
                print("Factorio exited %s without a recognisable error. Last output:\n%s" % (r.returncode, (r.stdout + r.stderr)[-1500:]))
            print("FAIL data stage: %s (game exit code %s)" % (name, r.returncode))
            print("next step: fix the first error above, then re-run check-data")
            return 1
        dump = sb.script_output("data-raw-dump.json")
        if not os.path.isfile(dump):
            print("FAIL data stage: %s loaded but data-raw-dump.json was not written" % name)
            return 1
        try:
            with open(dump, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            print("FAIL data stage: data-raw-dump.json is not valid JSON (%s)" % exc)
            return 1
        not_loaded = sorted({info["name"]} - _loaded_mods(log))
        if not_loaded:
            print("FAIL data stage: %s never loaded; check info.json name and dependencies" % ", ".join(not_loaded))
            return 1
        missing = [e for e in args.expect if e.partition("/")[2] not in raw.get(e.partition("/")[0], {})]
        if missing:
            print("FAIL data stage: %s loaded, but data.raw lacks: %s" % (name, ", ".join(missing)))
            return 1
        dump_to = getattr(args, "dump_to", None)
        if dump_to:
            os.makedirs(os.path.dirname(os.path.abspath(dump_to)), exist_ok=True)
            shutil.copyfile(dump, dump_to)
        v = env.version()[0]
        print("PASS data stage: %s loaded on Factorio %s; exit code 0; data-raw-dump.json parsed (%d prototype types); no log errors"
              % (name, v, len(raw)))
        return 0


def cmd_run_tests(args):
    with env.Sandbox([args.mod_dir], keep=args.keep) as sb:
        info = sb.infos[0]
        name = _mod_label(info)
        map_zip = os.path.join(sb.root, "test-map.zip")
        launches = [
            ("create", ["--create", map_zip, "--map-gen-seed", str(args.seed)]),
            ("run", ["--benchmark", map_zip, "--benchmark-ticks", str(args.ticks), "--benchmark-runs", "1"]),
        ]
        findings, tests, failed = [], [], False
        for label, launch in launches:
            r = sb.run(*launch, timeout=args.timeout)
            log = sb.log()  # each launch overwrites factorio-current.log
            scan = scan_log(log)
            problems = scan["errors"] or scan_console(r.stdout + "\n" + r.stderr)
            findings += problems
            tests += scan["tests"]
            if r.returncode != 0 or problems:
                failed = True
                if not problems:
                    print("Factorio (%s) exited %s without a recognisable error. Last output:\n%s"
                          % (label, r.returncode, (r.stdout + r.stderr)[-1200:]))
                if r.returncode != 0:
                    break
        for f in findings:
            print(format_finding(f))
        seen, unique = set(), []
        for ok, tname in tests:
            if tname not in seen:
                seen.add(tname)
                unique.append((ok, tname))
        for ok, tname in unique:
            print("%s test: %s" % ("PASS" if ok else "FAIL", tname))
        bad = [t for ok, t in unique if not ok]
        if findings or failed or bad:
            print("FAIL in-game tests: %s (%d error(s), %d failed test(s))" % (name, len(findings), len(bad)))
            print("next step: fix the first error or failed test above, then re-run run-tests")
            return 1
        if not unique:
            print("FAIL in-game tests: %s reported no results; control.lua must call log(\"%s PASS <name>\") (see references/testing.md)"
                  % (name, TEST_MARK))
            return 1
        v = env.version()[0]
        print("PASS in-game tests: %s on Factorio %s: %d test(s) passed over %d ticks; no log errors"
              % (name, v, len(unique), args.ticks))
        return 0


def cmd_scan_log(args):
    with open(args.logfile, encoding="utf-8", errors="replace") as f:
        text = f.read()
    scan = scan_log(text, unused_is_error=not args.allow_unused)
    for f in scan["errors"] + scan["warnings"]:
        print(format_finding(f, os.path.basename(args.logfile)))
    for ok, tname in scan["tests"]:
        print("%s test: %s" % ("PASS" if ok else "FAIL", tname))
    print("%d error(s), %d warning(s), %d test line(s)" % (len(scan["errors"]), len(scan["warnings"]), len(scan["tests"])))
    return 1 if scan["errors"] or any(not ok for ok, _ in scan["tests"]) else 0


def cmd_test_scenario(args):
    save_src = getattr(args, "save", None)
    if save_src:
        save_src = os.path.abspath(save_src)
        if not os.path.isfile(save_src):
            print("FAIL test scenario: no save file: %s" % save_src)
            return 1
        label = "save '%s'" % os.path.basename(save_src)
    else:
        scen_dir = os.path.join(args.mod_dir, "scenarios", args.scenario)
        if not os.path.isfile(os.path.join(scen_dir, "control.lua")):
            print("FAIL test scenario: no %s (a scenario is <mod>/scenarios/<name>/control.lua)"
                  % os.path.join("scenarios", args.scenario, "control.lua"))
            return 1
        label = "scenario '%s'" % args.scenario
    with env.Sandbox([args.mod_dir], keep=args.keep) as sb:
        info = sb.infos[0]
        name = _mod_label(info)
        if save_src:
            save = os.path.join(sb.root, "test-save.zip")
            shutil.copy2(save_src, save)  # the game may write to the save; never touch the original
            launch = ["--test-save", save, "--test-ticks", str(args.ticks)]
        else:
            launch = ["--test-scenario", "%s/%s" % (info["name"], args.scenario), "--test-ticks", str(args.ticks)]
        if args.arg is not None:
            launch += ["--test-arg", args.arg]
        r = sb.run(*launch, timeout=args.timeout)
        log = sb.log()
        scan = scan_log(log)
        problems = scan["errors"] or scan_console(r.stdout + "\n" + r.stderr)
        for f in scan["warnings"]:
            print("warning [%s] %s: %s" % (f["stage"], f["where"] or "unlocated", f["message"]))
        for f in problems:
            print(format_finding(f))
        seen, unique = set(), []
        for ok, tname in scan["tests"]:
            if tname not in seen:
                seen.add(tname)
                unique.append((ok, tname))
        for ok, tname in unique:
            print("%s test: %s" % ("PASS" if ok else "FAIL", tname))
        bad = [t for ok, t in unique if not ok]
        verdict = _VERDICT.search(log)
        if not problems and r.returncode != 0 and not verdict:
            print("Factorio exited %s without a recognisable error. Last output:\n%s" % (r.returncode, (r.stdout + r.stderr)[-1200:]))
        reasons = []
        if problems:
            reasons.append("%d error(s)" % len(problems))
        if r.returncode != 0:
            reasons.append("game exit code %s" % r.returncode)
        if bad:
            reasons.append("%d failed [TEST] check(s)" % len(bad))
        if not verdict:
            reasons.append("the test did not call script.finish_test(passed) within %d ticks" % args.ticks)
        elif verdict.group(1) != "passed":
            reasons.append("script.finish_test(false) at tick %s" % verdict.group(2))
        if reasons:
            print("FAIL test scenario: %s %s: %s" % (name, label, "; ".join(reasons)))
            print("next step: fix the first error or check above, then re-run test-scenario")
            return 1
        v = env.version()[0]
        print("PASS test scenario: %s %s on Factorio %s: Test passed at tick %s; %d [TEST] check(s) passed; no log errors"
              % (name, label, v, verdict.group(2), len(unique)))
        return 0


def _scenario_names(mod_dir):
    """Scenario folders of a mod that have a control.lua: <mod>/scenarios/<name>/control.lua."""
    sdir = os.path.join(mod_dir, "scenarios")
    if not os.path.isdir(sdir):
        return []
    return sorted(d for d in os.listdir(sdir) if os.path.isfile(os.path.join(sdir, d, "control.lua")))


def cmd_check(args):
    rc = cmd_check_data(args)
    rc2 = cmd_run_tests(args)
    rc3 = 0
    for scenario in _scenario_names(args.mod_dir):
        print("--- scenario '%s' ---" % scenario)
        ns = argparse.Namespace(mod_dir=args.mod_dir, scenario=scenario, save=None,
                                ticks=getattr(args, "scenario_ticks", 120), arg=None,
                                timeout=args.timeout, keep=args.keep)
        rc3 |= cmd_test_scenario(ns)
    return 1 if (rc or rc2 or rc3) else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_common(sp):
        sp.add_argument("mod_dir", help="mod folder containing info.json")
        sp.add_argument("--timeout", type=int, default=300, help="seconds per game launch (default 300)")
        sp.add_argument("--keep", action="store_true", help="keep the sandbox folder for inspection")

    sp = sub.add_parser("check-data", help="data stage: --dump-data with the mod loaded")
    add_common(sp)
    sp.add_argument("--expect", action="append", default=[], metavar="TYPE/NAME",
                    help="require this prototype in data.raw, e.g. item/my-item (repeatable)")
    sp.add_argument("--allow-unused", action="store_true", help="do not fail on 'prototype value was not used' warnings")
    sp.add_argument("--dump-to", metavar="FILE", help="copy data-raw-dump.json here for searching")
    sp.set_defaults(func=cmd_check_data)

    sp = sub.add_parser("run-tests", help="control stage: --create a map, then --benchmark it")
    add_common(sp)
    sp.add_argument("--ticks", type=int, default=60, help="ticks to run after map creation (default 60)")
    sp.add_argument("--seed", default="1", help="map seed (default 1)")
    sp.set_defaults(func=cmd_run_tests)

    sp = sub.add_parser("test-scenario",
                        help="run a scenario headless WITH a player: factorio --test-scenario <mod>/<name> (or --test-save FILE)")
    sp.add_argument("mod_dir", help="mod folder containing info.json and scenarios/<name>/control.lua")
    sp.add_argument("scenario", nargs="?", help="scenario folder name under <mod>/scenarios/ (omit with --save)")
    sp.add_argument("--save", metavar="FILE",
                    help="run `factorio --test-save FILE` (a save made with this mod loaded) instead of a scenario")
    sp.add_argument("--ticks", type=int, default=120,
                    help="--test-ticks: the game exits 0 after this many ticks if the test never finished (default 120)")
    sp.add_argument("--arg", default=None, help="text passed as --test-arg (readable as script.test_arg)")
    sp.add_argument("--timeout", type=int, default=300, help="seconds for the game launch (default 300)")
    sp.add_argument("--keep", action="store_true", help="keep the sandbox folder for inspection")
    sp.set_defaults(func=cmd_test_scenario)

    sp = sub.add_parser("scan-log", help="parse a factorio-current.log without running the game")
    sp.add_argument("logfile")
    sp.add_argument("--allow-unused", action="store_true")
    sp.set_defaults(func=cmd_scan_log)

    sp = sub.add_parser("check", help="check-data + run-tests + every scenarios/<name>/control.lua")
    add_common(sp)
    sp.add_argument("--ticks", type=int, default=60)
    sp.add_argument("--scenario-ticks", type=int, default=120,
                    help="--test-ticks for the scenarios found under scenarios/ (default 120)")
    sp.add_argument("--seed", default="1")
    sp.add_argument("--expect", action="append", default=[])
    sp.add_argument("--allow-unused", action="store_true")
    sp.set_defaults(func=cmd_check)

    args = p.parse_args(argv)
    if args.cmd == "test-scenario":
        if bool(args.scenario) == bool(args.save):
            p.error("test-scenario: give either a scenario name or --save FILE")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
