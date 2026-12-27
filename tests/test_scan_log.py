import unittest

from _util import tmod

CRASH_LOG = """\
   0.014 2026-12-27 17:00:00; Factorio 2.1.28 (build 88205, win64, steam)
   0.100 Loading mod core 0.0.0 (data.lua)
   1.000 Checksum of example-mod: 12345
   1.500 Script @__example-mod__/control.lua:5: [TEST] PASS on_init runs
   1.600 Script @__example-mod__/control.lua:9: [TEST] FAIL bad math: 1 ~= 2
   1.700 Factorio initialised
   2.000 Error Util.cpp:81: The mod Example Mod (0.1.0) caused a non-recoverable error.
Please report this error to the mod author.

Error while running event example-mod::on_nth_tick(5)
LuaEntity doesn't contain key no_such_method.
stack traceback:
\t[C]: in function '__index'
\t__example-mod__/control.lua:28: in function <__example-mod__/control.lua:17>
   2.100 Goodbye
"""

UNUSED_LOG = """\
   0.014 2026-12-27 17:00:00; Factorio 2.1.28 (build 88205, win64, steam)
   0.653 Warning PrototypeLoader.cpp:266: Value ROOT.item.example-widget.stack_sise was not used.
   0.700 Factorio initialised
"""


class ScanLog(unittest.TestCase):
    def test_crash_entry(self):
        scan = tmod.scan_log(CRASH_LOG)
        self.assertEqual(len(scan["errors"]), 1)
        e = scan["errors"][0]
        self.assertEqual(e["stage"], "control")
        self.assertIn("control.lua:28", e["where"])
        self.assertIn("Error while running event example-mod::on_nth_tick(5)", e["message"])
        self.assertIn("LuaEntity doesn't contain key no_such_method.", e["message"])

    def test_test_lines(self):
        scan = tmod.scan_log(CRASH_LOG)
        self.assertEqual(scan["tests"], [(True, "on_init runs"), (False, "bad math: 1 ~= 2")])

    def test_unused_property(self):
        scan = tmod.scan_log(UNUSED_LOG)
        self.assertEqual(len(scan["errors"]), 1)
        e = scan["errors"][0]
        self.assertEqual(e["stage"], "data")
        self.assertIn("stack_sise", e["where"])
        self.assertIn("not used", e["message"])
        scan2 = tmod.scan_log(UNUSED_LOG, unused_is_error=False)
        self.assertEqual(scan2["errors"], [])
        self.assertEqual(len(scan2["warnings"]), 1)

    def test_console_errors(self):
        out = "some banner\nError while loading recipe (recipe x): bad\nFailed to load mod x\n"
        errs = tmod.scan_console(out)
        self.assertEqual(len(errs), 2)
        self.assertIn("Error while loading recipe", errs[0]["message"])

    def test_verdict_regex(self):
        self.assertTrue(tmod._VERDICT.search("   1.471 Info RunTest.cpp:105: Test passed at tick 1"))
        m = tmod._VERDICT.search("   2.091 Info RunTest.cpp:105: Test failed at tick 0")
        self.assertEqual(m.group(1), "failed")
        self.assertIsNone(tmod._VERDICT.search("   1.000 Goodbye"))


if __name__ == "__main__":
    unittest.main()
