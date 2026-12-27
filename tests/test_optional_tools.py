"""Checks for the optional tooling. Each test skips itself when the tool is not installed, so the
suite also runs in CI without Factorio, FMTK, selene or lua-language-server."""
import contextlib
import io
import os
import unittest

from _util import ROOT, load, lualint_mod, typecheck_mod

fmtk_mod = load("fms_fmtk", "fmtk.py")

NEW_MOD = os.path.join(ROOT, "templates", "new-mod")
EXAMPLE = os.path.join(ROOT, "examples", "selftest-mod")


def quiet(fn, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*args)
    return rc, buf.getvalue()


class Lualint(unittest.TestCase):
    def test_good_mods_pass_or_skip(self):
        for mod in (NEW_MOD, EXAMPLE):
            rc, out = quiet(lualint_mod.main, [mod])
            self.assertIn(rc, (0, 2), out)  # 0 = clean, 2 = selene unavailable (offline CI)
            if rc == 0:
                self.assertIn("0 error(s), 0 warning(s)", out)


class Typecheck(unittest.TestCase):
    def test_good_mods_pass_or_skip(self):
        for mod in (NEW_MOD, EXAMPLE):
            rc, out = quiet(typecheck_mod.main, [mod])
            self.assertIn(rc, (0, 2), out)
            if rc == 0:
                self.assertIn("no problems", out)


class Fmtk(unittest.TestCase):
    def test_status_and_mods(self):
        info = fmtk_mod.detect()
        cmd = fmtk_mod.lsp_command(info)
        if not cmd:
            self.skipTest("FMTK is not available")
        for mod in (NEW_MOD, EXAMPLE):
            rc, out = quiet(fmtk_mod.main, [mod])
            self.assertEqual(rc, 0, out)
            self.assertIn("PASS fmtk lsp", out)


if __name__ == "__main__":
    unittest.main()
