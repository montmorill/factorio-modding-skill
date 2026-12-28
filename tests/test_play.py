"""Unit tests for play.py's sprite-cache helpers (no game launch)."""
import os
import shutil
import tempfile
import unittest

from _util import load

play_mod = load("fms_play", "play.py")
env = play_mod.env


class FakeSandbox(object):
    def __init__(self, root):
        self.root = root
        self.write = os.path.join(root, "write")
        os.makedirs(self.write)
        self.config = os.path.join(root, "config.ini")
        open(self.config, "w").close()


class AtlasCache(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fms-play-")
        self.store_root = os.path.join(self.tmp, "cache")
        self.data_root = os.path.join(self.tmp, "data")
        os.makedirs(self.data_root)
        self._cache_dir, self._data = env.cache_dir, env.DATA
        env.cache_dir = lambda: self.store_root
        env.DATA = self.data_root
        self.store_dir = os.path.join(self.store_root, "atlas-cache")
        os.makedirs(self.store_dir)
        self.sb = FakeSandbox(os.path.join(self.tmp, "sb"))

    def tearDown(self):
        env.cache_dir, env.DATA = self._cache_dir, self._data
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, path, data=b"x" * 100):
        with open(path, "wb") as f:
            f.write(data)

    @staticmethod
    def read(path):
        with open(path, "rb") as f:
            return f.read()

    def test_disabled(self):
        self.assertIsNone(play_mod._atlas_cache_setup(self.sb, False))
        self.assertFalse(os.path.exists(os.path.join(self.sb.write, "crop-cache.dat")))
        self.assertTrue(os.path.exists(self.sb.config))

    def test_cold_then_seed(self):
        cache = play_mod._atlas_cache_setup(self.sb)
        self.assertFalse(cache["warm"])
        self.assertFalse(cache["crop"])
        self.assertIn("cache-sprite-atlas=true", self.read(self.sb.config).decode())
        # the game builds both files in the sandbox; sync copies them to the store
        self.put(cache["atlas_dst"], b"A" * 500)
        self.put(cache["crop_dst"], b"C" * 50)
        play_mod._atlas_cache_sync(cache)
        self.assertEqual(os.path.getsize(cache["atlas_store"]), 500)
        self.assertEqual(os.path.getsize(cache["crop_store"]), 50)
        # next run seeds both from the store
        sb2 = FakeSandbox(os.path.join(self.tmp, "sb2"))
        cache2 = play_mod._atlas_cache_setup(sb2)
        self.assertTrue(cache2["warm"])
        self.assertTrue(cache2["crop"])
        self.assertTrue(os.path.samefile(cache2["atlas_store"], cache2["atlas_dst"]))
        self.assertEqual(self.read(cache2["crop_dst"]), b"C" * 50)

    def test_falls_back_to_player_crop_cache(self):
        self.put(os.path.join(self.data_root, "crop-cache.dat"), b"P" * 30)
        cache = play_mod._atlas_cache_setup(self.sb)
        self.assertEqual(self.read(cache["crop_dst"]), b"P" * 30)
        play_mod._atlas_cache_sync(cache)
        self.assertEqual(os.path.getsize(cache["crop_store"]), 30)

    def test_sync_replaces_store_when_game_rebuilt(self):
        cache = play_mod._atlas_cache_setup(self.sb)
        self.put(cache["atlas_dst"], b"A" * 500)
        play_mod._atlas_cache_sync(cache)
        # game rebuild: new file replaces the hardlink in the sandbox
        os.unlink(cache["atlas_dst"])
        self.put(cache["atlas_dst"], b"B" * 700)
        play_mod._atlas_cache_sync(cache)
        self.assertEqual(os.path.getsize(cache["atlas_store"]), 700)
        self.assertEqual(self.read(cache["atlas_store"])[:1], b"B")
        self.assertFalse(os.path.samefile(cache["atlas_store"], cache["atlas_dst"]))

    def test_sync_noop_when_unchanged(self):
        cache = play_mod._atlas_cache_setup(self.sb)
        self.put(cache["crop_dst"], b"C" * 50)
        play_mod._atlas_cache_sync(cache)
        before = os.stat(cache["crop_store"]).st_ino
        play_mod._atlas_cache_sync(cache)
        self.assertEqual(os.stat(cache["crop_store"]).st_ino, before)

    def test_sync_missing_files(self):
        cache = play_mod._atlas_cache_setup(self.sb)
        play_mod._atlas_cache_sync(cache)  # nothing built: must not raise or create files
        self.assertFalse(os.path.exists(cache["atlas_store"]))
        self.assertFalse(os.path.exists(cache["crop_store"]))

    # --- PNG dimension fingerprint: crop-cache.dat is dropped when a mod PNG is resized ---

    @staticmethod
    def put_png(mod_dir, rel, w, h):
        path = os.path.join(mod_dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR"
                    + w.to_bytes(4, "big") + h.to_bytes(4, "big") + b"\x08\x06\x00\x00\x00\x00\x00\x00\x00")

    def seeded_mod(self):
        mod = os.path.join(self.tmp, "my-mod")
        self.put_png(mod, "graphics/icons/a.png", 64, 64)
        mods = [("my-mod", mod)]
        cache = play_mod._atlas_cache_setup(self.sb, True, mods)
        self.put(cache["atlas_dst"], b"A" * 500)
        self.put(cache["crop_dst"], b"C" * 50)
        play_mod._atlas_cache_sync(cache)
        play_mod._save_fingerprint(cache["fp_path"], mods)
        return mod, mods, cache

    def test_png_size_parser(self):
        mod, _mods, _cache = self.seeded_mod()
        png = os.path.join(mod, "graphics", "icons", "a.png")
        self.assertEqual(play_mod._png_size(png), [64, 64])
        self.assertIsNone(play_mod._png_size(os.path.join(mod, "missing.png")))
        self.assertIsNone(play_mod._png_size(os.path.join(mod, "graphics")))

    def test_resized_png_invalidates_crop_cache(self):
        mod, mods, old = self.seeded_mod()
        self.assertTrue(os.path.isfile(old["crop_store"]))
        self.put(os.path.join(self.data_root, "crop-cache.dat"), b"P" * 30)  # must not be used
        self.put_png(mod, "graphics/icons/a.png", 128, 64)
        sb2 = FakeSandbox(os.path.join(self.tmp, "sb2"))
        cache = play_mod._atlas_cache_setup(sb2, True, mods)
        self.assertTrue(cache["stale"])
        self.assertFalse(cache["crop"])
        self.assertFalse(os.path.exists(cache["crop_dst"]))
        self.assertFalse(os.path.exists(cache["crop_store"]))
        self.assertTrue(cache["warm"])  # the base-game atlas cache is still used

    def test_pixel_edit_keeps_crop_cache(self):
        mod, mods, _old = self.seeded_mod()
        self.put_png(mod, "graphics/icons/a.png", 64, 64)  # same dimensions, different bytes
        sb2 = FakeSandbox(os.path.join(self.tmp, "sb2"))
        cache = play_mod._atlas_cache_setup(sb2, True, mods)
        self.assertFalse(cache["stale"])
        self.assertTrue(cache["crop"])
        self.assertEqual(self.read(cache["crop_dst"]), b"C" * 50)

    def test_fingerprint_keeps_other_mods(self):
        mod, mods, cache = self.seeded_mod()
        other = os.path.join(self.tmp, "other-mod")
        self.put_png(other, "graphics/x.png", 32, 16)
        play_mod._save_fingerprint(cache["fp_path"], [("other-mod", other)])
        import json
        with open(cache["fp_path"], encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["my-mod"], {"graphics/icons/a.png": [64, 64]})
        self.assertEqual(data["other-mod"], {"graphics/x.png": [32, 16]})

    def test_no_fingerprint_means_not_stale(self):
        cache = play_mod._atlas_cache_setup(self.sb, True, [("m", self.tmp)])
        self.assertFalse(cache["stale"])
        self.assertFalse(os.path.exists(cache["fp_path"]))


if __name__ == "__main__":
    unittest.main()
