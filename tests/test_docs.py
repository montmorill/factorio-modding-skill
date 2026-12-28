import os
import re
import unittest

from _util import ROOT

SKILL = os.path.join(ROOT, "SKILL.md")
TEXT_FILES = [os.path.join(ROOT, "SKILL.md"), os.path.join(ROOT, "README.md")] + [
    os.path.join(ROOT, "references", f) for f in sorted(os.listdir(os.path.join(ROOT, "references")))
    if f.endswith(".md")
]


class Frontmatter(unittest.TestCase):
    def test_skill_frontmatter(self):
        with open(SKILL, encoding="utf-8") as f:
            text = f.read()
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        fm = m.group(1)
        self.assertRegex(fm, r"(?m)^name:\s*factorio-modding\s*$")
        desc = re.search(r"description:\s*>-\n((?:  .*\n)+)", fm)
        self.assertIsNotNone(desc)
        flat = " ".join(line.strip() for line in desc.group(1).splitlines())
        self.assertLessEqual(len(flat), 1024, "description exceeds the 1024 character limit")
        self.assertGreater(len(flat), 100)


class Links(unittest.TestCase):
    PATH_RE = re.compile(r"(?:references|scripts|templates|examples)/[A-Za-z0-9_.\-/]+\.(?:md|py|json|lua|yml|toml|txt|cfg)")

    def test_relative_paths_exist(self):
        missing = []
        for path in TEXT_FILES:
            with open(path, encoding="utf-8") as f:
                for hit in self.PATH_RE.findall(f.read()):
                    if not os.path.exists(os.path.join(ROOT, hit)):
                        missing.append("%s -> %s" % (os.path.relpath(path, ROOT), hit))
        self.assertEqual(missing, [], "referenced paths that do not exist")

    def test_every_reference_is_indexed(self):
        with open(SKILL, encoding="utf-8") as f:
            skill = f.read()
        for fn in sorted(os.listdir(os.path.join(ROOT, "references"))):
            if fn.endswith(".md"):
                self.assertIn(fn, skill, "%s is not mentioned in SKILL.md" % fn)

    def test_scripts_have_usage_and_main(self):
        for fn in sorted(os.listdir(os.path.join(ROOT, "scripts"))):
            if not fn.endswith(".py"):
                continue
            with open(os.path.join(ROOT, "scripts", fn), encoding="utf-8") as f:
                text = f.read()
            self.assertIn('if __name__ == "__main__":', text, fn)
            if fn != "env.py":  # env.py is the shared module with a tiny --json CLI, not argparse
                self.assertIn("argparse", text, fn)


class ExampleAndTemplate(unittest.TestCase):
    def test_files_exist(self):
        for rel in ("templates/new-mod/info.json", "templates/new-mod/data.lua",
                    "templates/new-mod/control.lua", "templates/new-mod/changelog.txt",
                    "templates/new-mod/README.md", "templates/new-mod/thumbnail.png",
                    "templates/selene/selene.toml", "templates/selene/factorio.yml",
                    "examples/selftest-mod/info.json", "examples/selftest-mod/scenarios/gui-smoke/control.lua",
                    "examples/crystal-furnace/info.json", "examples/crystal-furnace/README.md",
                    "examples/crystal-furnace/scenarios/info-panel/control.lua",
                    "LICENSE", "THIRD_PARTY_NOTICES.md"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)


if __name__ == "__main__":
    unittest.main()
