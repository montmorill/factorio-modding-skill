"""Tests for scripts/newmod.py (mod scaffolding from templates/new-mod)."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

from _util import ROOT, load, lmod

newmod = load("fms_newmod", "newmod.py")
lualint_mod = load("fms_lualint_nm", "lualint.py")


def run_main(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = newmod.main(argv)
    return rc, buf.getvalue()


class NewMod(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fms-newmod-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def read(self, *parts):
        with open(os.path.join(self.mod, *parts), encoding="utf-8") as f:
            return f.read()

    def scaffold(self, folder="crystal-kit", *extra):
        self.mod = os.path.join(self.tmp, folder)
        rc, out = run_main([self.mod, "--author", "tester"] + list(extra))
        self.assertEqual(rc, 0, out)
        return out

    def test_placeholders_rewritten(self):
        self.scaffold()
        info = json.loads(self.read("info.json"))
        self.assertEqual(info["name"], "crystal-kit")
        self.assertEqual(info["title"], "Crystal Kit")
        self.assertEqual(info["author"], "tester")
        self.assertTrue(os.path.isfile(os.path.join(self.mod, "locale", "en", "crystal-kit.cfg")))
        self.assertFalse(os.path.exists(os.path.join(self.mod, "locale", "en", "my-mod.cfg")))
        for rel in ("data.lua", "control.lua", "prototypes/item.lua", "prototypes/recipe.lua",
                    "settings.lua", "locale/en/crystal-kit.cfg", "README.md", "changelog.txt"):
            text = self.read(*rel.split("/"))
            self.assertNotIn("my-mod", text, rel)
            self.assertNotIn("my-item", text, rel)
            self.assertNotIn("My Mod", text, rel)
        self.assertIn('settings.startup["crystal-kit-enabled"].value', self.read("prototypes", "recipe.lua"))
        self.assertIn('prototypes.item["crystal-kit-item"]', self.read("control.lua"))
        self.assertIn("crystal-kit-enabled=", self.read("locale", "en", "crystal-kit.cfg"))
        self.assertTrue(os.path.isfile(os.path.join(self.mod, "README.md")))
        self.assertTrue(os.path.isfile(os.path.join(self.mod, "thumbnail.png")))
        self.assertTrue(os.path.isfile(os.path.join(self.mod, "changelog.txt")))

    def test_scaffolded_mod_passes_lint_and_lualint(self):
        self.scaffold("my_other-mod", "--title", "Other Thing", "--description", "Does a thing.")
        self.assertEqual(lmod.main([self.mod]), 0)
        self.assertIn("Other Thing", self.read("README.md"))
        self.assertIn("Does a thing.", self.read("README.md"))
        rc = lualint_mod.main([self.mod, "--no-install"])
        self.assertIn(rc, (0, 2))

    def test_claude_and_selene_options(self):
        self.scaffold("tool-mod", "--claude", "--selene", "--ticks", "123")
        claude = self.read("CLAUDE.md")
        self.assertNotIn("{{", claude)
        self.assertIn("Tool Mod (tool-mod)", claude)
        self.assertIn("--ticks 123", claude)
        self.assertIn(ROOT, claude)
        self.assertTrue(os.path.isfile(os.path.join(self.mod, "selene.toml")))
        self.assertTrue(os.path.isfile(os.path.join(self.mod, "factorio.yml")))

    def test_refuses_non_empty_target(self):
        self.mod = os.path.join(self.tmp, "taken")
        os.makedirs(self.mod)
        with open(os.path.join(self.mod, "x.txt"), "w") as f:
            f.write("x")
        rc, out = run_main([self.mod])
        self.assertEqual(rc, 1)
        self.assertIn("not empty", out)

    def test_rejects_bad_name(self):
        rc, out = run_main([os.path.join(self.tmp, "m"), "--name", "Bad Name!"])
        self.assertEqual(rc, 1)
        self.assertIn("invalid mod name", out)

    def test_template_files_still_pass_lint(self):
        self.assertEqual(lmod.main([os.path.join(ROOT, "templates", "new-mod")]), 0)


if __name__ == "__main__":
    unittest.main()
