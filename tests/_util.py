import importlib.util
import os
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")


def load(name, filename):
    """Import a script from scripts/ under a private module name (test.py / lint.py would clash)."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lmod = load("fms_lint", "lint.py")
tmod = load("fms_test", "test.py")
lookup_mod = load("fms_lookup", "lookup.py")
typecheck_mod = load("fms_typecheck", "typecheck.py")
lualint_mod = load("fms_lualint", "lualint.py")


class TempModCase(unittest.TestCase):
    """A temporary copy of templates/new-mod that tests may modify."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fms-test-")
        self.mod = os.path.join(self.tmp, "my-mod")
        shutil.copytree(os.path.join(ROOT, "templates", "new-mod"), self.mod)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text, mode="w"):
        path = os.path.join(self.mod, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, mode, encoding="utf-8", newline="") as f:
            f.write(text)
        return path

    def append(self, rel, text):
        return self.write(rel, text, mode="a")
