#!/usr/bin/env python3
"""Generate the Crystal Furnace graphics by re-colouring base game sprites (derived works).

Derived from Factorio assets, which the Factorio Terms of Service allow inside mods (Wube keeps
the rights to the original assets). Base sprite sheets are copied and colourised to a
violet -> cyan crystal palette; sizes and mipmap layouts stay exactly as in the base game.

  python tools/make_graphics.py [--factorio-dir PATH]

Needs Pillow and numpy. Source files come from <Factorio>/data/base/graphics.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

# The palette, keyed on the source luminance: 0 = black, 1 = white.
STOPS = [
    (0.00, (0.14, 0.04, 0.32)),   # deep violet shadows
    (0.35, (0.30, 0.14, 0.62)),   # purple midtones
    (0.65, (0.14, 0.70, 0.86)),   # cyan
    (1.00, (0.88, 1.00, 1.00)),   # pale cyan-white highlights
]

# (source relative to data/base/graphics, destination relative to the mod)
FILES = [
    ("icons/iron-ore.png", "graphics/icons/crystal-ore.png"),
    ("icons/iron-gear-wheel.png", "graphics/icons/crystal-shard.png"),
    ("icons/stone-furnace.png", "graphics/icons/crystal-furnace.png"),
    ("technology/advanced-material-processing.png", "graphics/technology/crystal-processing.png"),
    ("entity/stone-furnace/stone-furnace.png", "graphics/entity/crystal-furnace/crystal-furnace.png"),
]


def default_factorio_dirs():
    pf = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    return [os.environ.get("FACTORIO_ROOT", ""),
            r"C:\Program Files (x86)\Steam\steamapps\common\Factorio",
            os.path.join(pf, "Steam", "steamapps", "common", "Factorio")]


def find_factorio(explicit):
    for d in ([explicit] if explicit else []) + default_factorio_dirs():
        if d and os.path.isfile(os.path.join(d, "data", "base", "graphics", "icons", "stone-furnace.png")):
            return d
    sys.exit("Factorio not found. Pass --factorio-dir (the folder with data/ and bin/).")


def crystalise(img):
    """Map the image's luminance through the crystal gradient, keep its alpha."""
    img = img.convert("RGBA")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    rgb, alpha = arr[..., :3], arr[..., 3]
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    lum = np.clip((lum - 0.5) * 1.15 + 0.5, 0.0, 1.0)  # a little extra contrast
    xs = np.array([s[0] for s in STOPS], dtype=np.float32)
    cols = np.array([s[1] for s in STOPS], dtype=np.float32)
    out = np.stack([np.interp(lum, xs, cols[:, i]) for i in range(3)], axis=-1)
    out = 0.88 * out + 0.12 * rgb  # keep a hint of the original texture colour
    out = np.clip(out, 0.0, 1.0)
    result = np.concatenate([out, alpha[..., None]], axis=-1)
    return Image.fromarray((result * 255.0 + 0.5).astype(np.uint8), "RGBA")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--factorio-dir", help="Factorio install folder (contains data/ and bin/)")
    args = ap.parse_args(argv)
    root = find_factorio(args.factorio_dir)
    mod_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src_base = os.path.join(root, "data", "base", "graphics")
    for rel_src, rel_dst in FILES:
        src, dst = os.path.join(src_base, rel_src), os.path.join(mod_root, rel_dst)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        img = Image.open(src)
        size = img.size
        crystalise(img).save(dst)
        assert Image.open(dst).size == size, "size changed for %s" % rel_dst
        print("%-55s %dx%d -> %s" % (rel_src, size[0], size[1], rel_dst))
    return 0


if __name__ == "__main__":
    sys.exit(main())
