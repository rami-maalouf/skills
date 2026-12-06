# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""clean a cutout's edge for light backgrounds: shrink the mask a little (drops the dark fringe from the old background),
then soften it (hides the stair steps of the vision mask). writes <name>-soft.png next to each input.

usage: uv run scripts/soften.py cutouts/a-subject.png [cutouts/b-subject.png ...] [--shrink 3] [--blur 2]
"""

import argparse
from pathlib import Path

from PIL import Image, ImageFilter


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--shrink", type=int, default=3, help="pixels to shrink the mask by")
    ap.add_argument("--blur", type=float, default=2.0, help="gaussian blur radius for the mask edge")
    args = ap.parse_args()

    for f in args.files:
        im = Image.open(f).convert("RGBA")
        alpha = im.getchannel("A")
        for _ in range(args.shrink):
            alpha = alpha.filter(ImageFilter.MinFilter(3))
        alpha = alpha.filter(ImageFilter.GaussianBlur(args.blur))
        im.putalpha(alpha)
        out = Path(f).with_name(Path(f).stem + "-soft.png")
        im.save(out, optimize=True)
        print(out)


if __name__ == "__main__":
    main()
