import contextlib
import io
import os
import tempfile
import unittest

from _util import ROOT, lualint_mod, typecheck_mod

LLS_OUTPUT = (
    "Initializing ...\r>>>>>>>============= 1/3\r"
    "\x1b[1mcontrol.lua:29:11 [Warning] Undefined global `storag`. (undefined-global)\x1b[0m\r"
    "control.lua:29:11 [Warning] Undefined global `storag`. (undefined-global)\r"
    "control.lua:30:11 [Warning] Undefined global `other`. (undefined-global)\r"
    "control.lua:29:11 [Warning] Undefined global `storag`. (undefined-global)\r"
    ">>>>================ 1/5 [Found 2 problems in 1 files]\r"
    "Diagnosis complete, 2 problems found\r"
)


class TypecheckParse(unittest.TestCase):
    def test_dedupes_and_strips(self):
        diags, summary = typecheck_mod.parse_output(LLS_OUTPUT)
        self.assertEqual([(d["line"], d["msg"]) for d in diags],
                         [("29", "Undefined global `storag`. (undefined-global)"),
                          ("30", "Undefined global `other`. (undefined-global)")])
        self.assertIn("problems found", summary.lower())

    def test_write_luarc(self):
        import json
        import shutil
        root = tempfile.mkdtemp(prefix="fms-lib-")
        try:
            lib = os.path.join(root, "library")
            for d in ("runtime", "runtime-api", "data"):
                os.makedirs(os.path.join(lib, d))
            with open(os.path.join(root, "config.json"), "w", encoding="utf-8") as f:
                json.dump({"settings": {
                    "Lua.runtime.version": "Lua 5.2",
                    "Lua.runtime.path": ["?.lua"],
                    "Lua.runtime.builtin": {"io": "disable", "os": "disable", "coroutine": "disable"},
                    "Lua.diagnostics.globals": ["__DebugAdapter", "__Profiler"],
                    "Lua.workspace.library": ["ignored"],
                }}, f)
            cfg = os.path.join(root, "luarc.json")
            dirs = typecheck_mod.write_luarc(cfg, lib)
            self.assertEqual(len(dirs), 3)
            with open(cfg, encoding="utf-8") as f:
                out = json.load(f)
            self.assertEqual(out["Lua.diagnostics.globals"], ["__DebugAdapter", "__Profiler"])
            self.assertEqual(out["Lua.runtime.path"], ["?.lua"])
            self.assertEqual(out["Lua.workspace.library"], dirs)  # FMTK's library list is not reused
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_library_version_marker(self):
        import shutil
        root = tempfile.mkdtemp(prefix="fms-marker-")
        try:
            lib = os.path.join(root, "library")
            os.makedirs(lib)
            self.assertIsNone(typecheck_mod.read_library_version(lib))
            typecheck_mod.write_library_version(lib, "2.1.28")
            self.assertEqual(typecheck_mod.read_library_version(lib), "2.1.28")
        finally:
            shutil.rmtree(root, ignore_errors=True)


class LualintParse(unittest.TestCase):
    def test_diag_regex(self):
        m = lualint_mod._DIAG.match("control.lua:29:11: error[undefined_variable]: `storag` is not defined")
        self.assertEqual(m.group("sev"), "error")
        self.assertEqual(m.group("lint"), "undefined_variable")
        m = lualint_mod._DIAG.match("control.lua:33:1: warning[empty_loop]: empty loop block")
        self.assertEqual(m.group("sev"), "warning")

    def test_skip_when_selene_missing(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = lualint_mod.main([os.path.join(ROOT, "templates", "new-mod"),
                                   "--selene", os.path.join(ROOT, "no-such-selene-binary"), "--no-install"])
        self.assertEqual(rc, 2)
        self.assertIn("SKIP lualint", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
