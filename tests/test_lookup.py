import json
import os
import shutil
import tempfile
import unittest

from _util import lookup_mod

RUNTIME = {
    "application": "factorio",
    "application_version": "9.9.9",
    "api_version": 6,
    "stage": "runtime",
    "classes": [
        {"name": "Base", "attributes": [{"name": "a_base", "read_only": True}],
         "methods": [{"name": "m_base"}]},
        {"name": "Child", "parent": "Base", "methods": [{"name": "m_child", "description": "child method"}]},
    ],
    "events": [{"name": "on_test", "data": [{"name": "tick", "type": "uint32"}]}],
    "defines": [{"name": "inventory", "values": [{"name": "chest"}, {"name": "fuel"}]}],
    "concepts": [], "global_objects": [], "global_functions": [],
}
PROTOTYPE = {
    "application": "factorio", "application_version": "9.9.9", "api_version": 6, "stage": "prototype",
    "prototypes": [{"name": "ItemPrototype", "properties": [{"name": "stack_size", "type": "ItemCountType"}]}],
    "types": [],
}


class Lookup(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fms-lookup-")
        os.makedirs(os.path.join(self.dir, "9.9.9"))
        for stage, doc in (("runtime", RUNTIME), ("prototype", PROTOTYPE)):
            with open(os.path.join(self.dir, "9.9.9", stage + "-api.json"), "w", encoding="utf-8") as f:
                json.dump(doc, f)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def look(self, stage, symbol, **kw):
        return lookup_mod.lookup(stage, symbol, version="9.9.9", api_dir=self.dir, fetch=False, **kw)

    def test_member_inherited(self):
        r = self.look("runtime", "Child", member="a_base")
        self.assertEqual(r["declared_on"], "Base")
        self.assertEqual(r["member_kind"], "attributes")
        self.assertEqual(r["contract"]["name"], "a_base")

    def test_declared_member(self):
        r = self.look("runtime", "Child", member="m_child", brief=True)
        self.assertEqual(r["declared_on"], "Child")
        self.assertEqual(r["contract"]["name"], "m_child")

    def test_missing_member(self):
        with self.assertRaises(lookup_mod.LookupError_) as cm:
            self.look("runtime", "Child", member="nope")
        self.assertIn("has no member", str(cm.exception))

    def test_missing_symbol(self):
        with self.assertRaises(lookup_mod.LookupError_):
            self.look("runtime", "NoSuchThing")

    def test_event_and_prototype(self):
        self.assertEqual(self.look("runtime", "on_test")["contract"]["data"][0]["name"], "tick")
        r = self.look("prototype", "ItemPrototype", member="stack_size")
        self.assertEqual(r["contract"]["type"], "ItemCountType")

    def test_defines(self):
        r = self.look("runtime", "defines", member="inventory")
        self.assertEqual([v["name"] for v in r["values"]], ["chest", "fuel"])
        groups = self.look("runtime", "defines")["groups"]
        self.assertIn("inventory", groups)

    def test_grep(self):
        _, hits = lookup_mod.grep("runtime", "child", version="9.9.9", api_dir=self.dir, fetch=False)
        self.assertEqual(hits, [("classes", "Child")])

    def test_wrong_version_rejected(self):
        with self.assertRaises(lookup_mod.LookupError_):
            lookup_mod.lookup("runtime", "Child", version="1.0.0", api_dir=self.dir, fetch=False)


if __name__ == "__main__":
    unittest.main()
