import contextlib
import io
import os
import unittest

from _util import ROOT, TempModCase, lmod

SEP = "-" * 99


def run_lint(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = lmod.main([mod])
    return rc, buf.getvalue()


class DepRegex(unittest.TestCase):
    def test_valid(self):
        for d in ("base >= 2.1", "? mod-a", "(?) mod-b", "+ mod-c", "~ mod-d", "! mod-e",
                  "? mod-c > 0.4.3", "space-age", "base>=2.1", "mod > 1.2", "base >= 2.1.0"):
            self.assertTrue(lmod.DEP_RE.match(d), d)

    def test_invalid(self):
        for d in ("bad dep!!", "", "mod >> 1.0", ">= 1.0"):
            self.assertFalse(lmod.DEP_RE.match(d), d)


class Changelog(TempModCase):
    def test_clean_template_passes(self):
        rc, out = run_lint(self.mod)
        self.assertEqual(rc, 0, out)
        self.assertIn("0 warning(s)", out)

    def test_trailing_separator_is_error(self):
        self.append("changelog.txt", SEP + "\n")
        rc, out = run_lint(self.mod)
        self.assertEqual(rc, 1)
        self.assertIn("separator.extra", out)

    def test_wrong_separator_length_is_error(self):
        self.write("changelog.txt", "-" * 50 + "\nVersion: 0.1.0\nDate: 2026-12-27\n  Features:\n    - x\n")
        rc, out = run_lint(self.mod)
        self.assertEqual(rc, 1)
        self.assertIn("separator.length", out)

    def test_nonstandard_and_duplicate_category(self):
        self.write("changelog.txt", SEP + "\nVersion: 0.1.0\nDate: 2026-12-27\n  Feature:\n    - a\n"
                   "  Features:\n    - b\n  Features:\n    - c\n")
        rc, out = run_lint(self.mod)
        self.assertEqual(rc, 0, out)  # warnings only
        self.assertIn("category.nonstandard", out)
        self.assertIn("category.duplicate", out)

    def test_duplicate_entry_is_error(self):
        self.write("changelog.txt", SEP + "\nVersion: 0.1.0\nDate: 2026-12-27\n  Features:\n    - same\n    - same\n")
        rc, out = run_lint(self.mod)
        self.assertEqual(rc, 1)
        self.assertIn("entry.duplicate", out)

    def test_version_mismatch_warns(self):
        self.write("changelog.txt", SEP + "\nVersion: 9.9.9\nDate: 2026-12-27\n  Features:\n    - x\n")
        rc, out = run_lint(self.mod)
        self.assertEqual(rc, 0)
        self.assertIn("does not match info.json version", out)

    def test_bad_version_and_date(self):
        self.write("changelog.txt", SEP + "\nVersion:0.1.0\nDate: 2026/12/27\n  Features:\n    - x\n")
        rc, out = run_lint(self.mod)
        self.assertEqual(rc, 1)
        self.assertIn("version.format", out)
        self.assertIn("date.format", out)


class LuaSmells(TempModCase):
    def test_factorio_smells_reported(self):
        self.append("control.lua", '\nlocal a = math.randomseed(1)\nlocal b = __self\n')
        self.write("settings.lua", 'data:extend({{type="bool-setting", name="x", setting_type="runtime", default_value=false}})\n'
                                   'data:extend({})\nlocal c = {category = "crafting"}\n')
        rc, out = run_lint(self.mod)
        self.assertEqual(rc, 1)
        self.assertIn('setting_type "runtime" is invalid', out)
        self.assertIn("empty data:extend({})", out)
        self.assertIn("merged into 'categories", out)
        self.assertIn("math.randomseed does nothing", out)
        self.assertIn("__self was removed", out)

    def test_general_checks_skipped_when_selene_available(self):
        orig = lmod._selene_available
        lmod._selene_available = lambda: True
        try:
            self.append("control.lua", '\nlocal a = global.x\nlocal b = os.time()\nentity.active = false\nentity.minable = false\n')
            rc, out = run_lint(self.mod)
        finally:
            lmod._selene_available = orig
        self.assertEqual(rc, 0, out)
        self.assertIn("0 warning(s)", out)
        self.assertIn("selene found", out)
        self.assertNotIn("renamed to storage", out)

    def test_general_checks_run_as_fallback_without_selene(self):
        orig = lmod._selene_available
        lmod._selene_available = lambda: False
        try:
            self.append("control.lua", '\nlocal a = global.x\nlocal b = os.time()\nentity.active = false\nentity.minable = false\n')
            rc, out = run_lint(self.mod)
        finally:
            lmod._selene_available = orig
        self.assertEqual(rc, 0, out)  # warnings only
        self.assertIn("selene not found", out)
        self.assertIn("renamed to storage", out)
        self.assertIn("os/io libraries are not available", out)
        self.assertIn("entity.active is read-only in 2.1", out)
        self.assertIn("entity.minable is read-only in 2.1", out)


class RepoFilesPass(unittest.TestCase):
    def test_template_and_example_pass(self):
        for rel in ("templates/new-mod", "examples/selftest-mod", "examples/crystal-furnace"):
            rc, out = run_lint(os.path.join(ROOT, rel))
            self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
