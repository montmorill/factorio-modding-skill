#!/usr/bin/env python3
"""FMTK (Factorio Modding Tool Kit) check: is it installed, and is the mod's changelog/locale "fmtk happy"?

  python fmtk.py                 report what FMTK tooling is installed; if missing, show how to install it
  python fmtk.py MOD_DIR         run FMTK's own language server (fmtk lsp --stdio) over the mod's
                                 changelog.txt and locale/<lang>/*.cfg and print its diagnostics

FMTK (justarandomgeek/vscode-factoriomod-debug) is the recommended editor tooling: the VS Code
extension / npm package `factoriomod-debug` with the `fmtk` CLI. Its language server checks
changelog syntax (separator lines, Version/Date, standard categories, indentation, duplicates) and
locale .cfg syntax (sections, duplicate sections, invalid lines); the editor shows the same
diagnostics live, with quick fixes. FMTK also ships JSON schemas for info.json, migrations and map
settings, the Lua type library that typecheck.py uses, the debugger, and packaging commands.

This script is optional like typecheck.py: it never blocks the default loop and exits 2 when FMTK
is not available. Exit codes: 0 = PASS / all good, 1 = diagnostics found, 2 = skipped (no FMTK).

Adapted from the FMTK language/docs model; standard library only. Node is needed to run the
fmtk CLI, which the VS Code extension bundles as dist/fmtk-cli.js.
"""
import argparse
import glob
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import typecheck  # noqa: E402

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEVERITY = {1: "Error", 2: "Warning", 3: "Info", 4: "Hint"}


def _ext_dir(pattern):
    hits = sorted(glob.glob(os.path.join(os.path.expanduser("~"), ".vscode", "extensions", pattern)))
    return hits[-1] if hits else None


def _version_from_dir(path, prefix):
    name = os.path.basename(path)
    return name[len(prefix):] if name.startswith(prefix) else name


def detect():
    """Return a dict describing what FMTK-related tooling is present."""
    info = {"extension": None, "extension_version": None, "cli": None, "cli_source": None,
            "node": shutil.which("node") or shutil.which("node.exe"), "npx": shutil.which("npx") or shutil.which("npx.cmd"),
            "emmylua": None, "luals": None, "deprecated": None, "lls": None, "library": None}
    ext = _ext_dir("justarandomgeek.factoriomod-debug-*")
    if ext:
        info["extension"] = ext
        info["extension_version"] = _version_from_dir(ext, "justarandomgeek.factoriomod-debug-")
        cli_js = os.path.join(ext, "dist", "fmtk-cli.js")
        if info["node"] and os.path.isfile(cli_js):
            info["cli"] = [info["node"], cli_js]
            info["cli_source"] = "VS Code extension %s" % info["extension_version"]
    if not info["cli"]:
        on_path = shutil.which("fmtk") or shutil.which("fmtk.cmd")
        if on_path:
            info["cli"] = [on_path]
            info["cli_source"] = "fmtk on PATH"
    if not info["cli"] and info["npx"]:
        info["cli"] = None  # npx is a fallback; see lsp_command()
    for key, pat, pref in (("emmylua", "tangzx.emmylua-*", "tangzx.emmylua-"),
                           ("luals", "sumneko.lua-*", "sumneko.lua-"),
                           ("deprecated", "xuhuanzy.emmylua-luals-*", "xuhuanzy.emmylua-luals-")):
        d = _ext_dir(pat)
        if d:
            info[key] = _version_from_dir(d, pref)
    info["lls"] = typecheck.find_lls(None)
    info["library"] = typecheck.find_library(None)
    return info


def lsp_command(info):
    """The command that starts `fmtk lsp --stdio`, or None."""
    if info["cli"]:
        return info["cli"] + ["lsp", "--stdio"]
    if info["npx"]:
        if os.name == "nt":
            return '"%s" --yes --package factoriomod-debug fmtk lsp --stdio' % info["npx"]
        return [info["npx"], "--yes", "--package", "factoriomod-debug", "fmtk", "lsp", "--stdio"]
    return None


def install_guide():
    return "\n".join([
        "FMTK (Factorio Modding Tool Kit) is not installed. It is the recommended editor tooling:",
        "changelog/locale diagnostics with quick fixes, JSON schemas for info.json and migrations,",
        "the Lua type library, the debugger and packaging commands.",
        "",
        "Install it (pick one):",
        "  VS Code:   code --install-extension justarandomgeek.factoriomod-debug",
        "             code --install-extension tangzx.emmylua",
        "             (emmylua is the recommended Lua client for the FMTK type library;",
        "              sumneko.lua still works but is the legacy path)",
        "  CLI only:  npm install -g factoriomod-debug     (or use npx --yes --package factoriomod-debug fmtk ...)",
        "",
        "Then make FMTK ready:",
        "  1. open the mod in VS Code and pick the Factorio version in the status bar (builds the type library),",
        "     or run:  python scripts/typecheck.py MOD_DIR --gen",
        "  2. keep changelog.txt in the standard grammar and locale files at locale/<lang>/*.cfg",
        "     (our templates/new-mod and examples/selftest-mod already are) —",
        "     re-check any time with:  python scripts/fmtk.py MOD_DIR",
    ])


def print_status(info):
    print("FMTK status")
    if info["extension"]:
        print("  VS Code extension     justarandomgeek.factoriomod-debug %s" % info["extension_version"])
    else:
        print("  VS Code extension     not found")
    if info["cli"]:
        print("  fmtk CLI              %s" % info["cli_source"])
    elif info["npx"]:
        print("  fmtk CLI              not installed; npx fallback available (downloads factoriomod-debug on first use)")
    else:
        print("  fmtk CLI              not found (no fmtk on PATH, no npx)")
    print("  node                  %s" % (info["node"] or "not found"))
    print("  Lua client (VS Code)  emmylua %s%s%s" % (
        info["emmylua"] or "not found",
        "; sumneko.lua %s (legacy)" % info["luals"] if info["luals"] else "",
        "; deprecated xuhuanzy.emmylua-luals %s" % info["deprecated"] if info["deprecated"] else ""))
    print("  lua-language-server   %s" % (info["lls"] or "not found"))
    print("  type library          %s" % (info["library"] or "not found (run: python scripts/typecheck.py MOD_DIR --gen)"))


# --------------------------------------------------------------------------- LSP client

def _write_message(proc, obj):
    data = json.dumps(obj).encode("utf-8")
    proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
    proc.stdin.flush()


def _reader(stream, q):
    while True:
        headers = {}
        while True:
            line = stream.readline()
            if not line:
                q.put(None)
                return
            line = line.strip()
            if not line:
                break
            k, _, v = line.decode("utf-8", "replace").partition(":")
            headers[k.strip().lower()] = v.strip()
        try:
            n = int(headers.get("content-length", "0"))
        except ValueError:
            continue
        body = stream.read(n)
        try:
            q.put(json.loads(body.decode("utf-8", "replace")))
        except ValueError:
            pass


def _uri(path):
    return "file:///" + os.path.abspath(path).replace("\\", "/")


def run_lsp_diagnostics(mod_dir, cmd, quiet_s=1.5, max_s=15):
    """Open the mod's changelog and locale files in FMTK's language server and collect diagnostics.

    Returns (diagnostics, checked_files, error_message). Each diagnostic is a dict with file, line,
    col, severity, message, code.
    """
    files = []
    cl = os.path.join(mod_dir, "changelog.txt")
    if os.path.isfile(cl):
        files.append((cl, "factorio-changelog"))
    loc = os.path.join(mod_dir, "locale")
    if os.path.isdir(loc):
        for lang in sorted(os.listdir(loc)):
            d = os.path.join(loc, lang)
            if os.path.isdir(d):
                for fn in sorted(os.listdir(d)):
                    if fn.endswith(".cfg"):
                        files.append((os.path.join(d, fn), "factorio-locale"))
    if not files:
        return [], [], None
    use_shell = isinstance(cmd, str)
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=use_shell)
    q = queue.Queue()
    threading.Thread(target=_reader, args=(p.stdout, q), daemon=True).start()
    diags = []
    try:
        root = _uri(mod_dir)
        _write_message(p, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "processId": os.getpid(), "rootUri": root,
            "workspaceFolders": [{"uri": root, "name": os.path.basename(mod_dir)}], "capabilities": {}}})
        _write_message(p, {"jsonrpc": "2.0", "method": "initialized", "params": {}})
        for path, langid in files:
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                text = f.read()
            _write_message(p, {"jsonrpc": "2.0", "method": "textDocument/didOpen", "params": {"textDocument": {
                "uri": _uri(path), "languageId": langid, "version": 1, "text": text}}})
        deadline = time.time() + max_s
        last = time.time()
        while time.time() < deadline and time.time() - last < quiet_s:
            try:
                m = q.get(timeout=0.1)
            except queue.Empty:
                continue
            if m is None:
                break
            last = time.time()
            if m.get("method") == "textDocument/publishDiagnostics":
                pr = m.get("params", {})
                uri = pr.get("uri", "")
                fpath = os.path.abspath(uri[len("file:///"):]) if uri.startswith("file:///") else uri
                for d in pr.get("diagnostics", []):
                    pos = d.get("range", {}).get("start", {})
                    diags.append({"file": fpath, "line": int(pos.get("line", 0)) + 1, "col": int(pos.get("character", 0)) + 1,
                                  "severity": SEVERITY.get(d.get("severity", 1), "Error"),
                                  "message": (d.get("message") or "").splitlines()[0] if d.get("message") else "",
                                  "code": d.get("code") or ""})
        try:
            _write_message(p, {"jsonrpc": "2.0", "id": 99, "method": "shutdown", "params": None})
            _write_message(p, {"jsonrpc": "2.0", "method": "exit", "params": None})
            p.wait(timeout=3)
        except Exception:
            p.kill()
        return diags, [f for f, _ in files], None
    except OSError as exc:
        try:
            p.kill()
        except Exception:
            pass
        return [], [], str(exc)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mod_dir", nargs="?", help="mod folder: check changelog.txt and locale/*.cfg with FMTK's LSP")
    ap.add_argument("--quiet", type=float, default=1.5, help="seconds of LSP silence that count as done (default 1.5)")
    args = ap.parse_args(argv)
    info = detect()
    if not args.mod_dir:
        print_status(info)
        cmd = lsp_command(info)
        if not cmd:
            print()
            print(install_guide())
            return 2
        print("\nFMTK is installed. Check a mod with:  python scripts/fmtk.py MOD_DIR")
        if not info["library"]:
            print("No type library yet: run  python scripts/typecheck.py MOD_DIR --gen  (or pick the version in VS Code).")
        return 0

    mod_dir = os.path.abspath(args.mod_dir)
    if not os.path.isfile(os.path.join(mod_dir, "info.json")):
        print("ERROR: not a mod folder (no info.json): %s" % mod_dir)
        return 1
    cmd = lsp_command(info)
    if not cmd:
        print(install_guide())
        return 2
    diags, checked, err = run_lsp_diagnostics(mod_dir, cmd, quiet_s=args.quiet)
    if err:
        print("SKIP fmtk lsp: could not start the language server: %s" % err)
        return 2
    if not checked:
        print("PASS fmtk lsp: %s: nothing to check (no changelog.txt, no locale/*.cfg)" % os.path.basename(mod_dir))
        return 0
    failing = [d for d in diags if d["severity"] in ("Error", "Warning")]
    for d in diags:
        rel = os.path.relpath(d["file"], os.path.abspath(mod_dir)).replace("\\", "/")
        print("%s:%d:%d [%s] %s%s" % (rel, d["line"], d["col"], d["severity"], d["message"],
                                     " (%s)" % d["code"] if d["code"] else ""))
    names = ", ".join(os.path.relpath(f, os.path.abspath(mod_dir)).replace("\\", "/") for f in checked)
    src = "FMTK %s" % (info["extension_version"] or info["cli_source"] or "via npx")
    if failing:
        print("FAIL fmtk lsp: %s: %d problem(s) in %d file(s) [%s] (%s)"
              % (os.path.basename(mod_dir), len(failing), len(checked), names, src))
        print("next step: fix the first diagnostic (VS Code shows the same list with quick fixes)")
        return 1
    print("PASS fmtk lsp: %s: no diagnostics in %d file(s) [%s] (%s)"
          % (os.path.basename(mod_dir), len(checked), names, src))
    return 0


if __name__ == "__main__":
    sys.exit(main())
