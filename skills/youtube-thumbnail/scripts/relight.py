# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python-headless", "pillow"]
# ///
"""grade a real camera frame so the face is evenly lit, then put an existing cutout's mask on it.
the defaults were tuned on a webcam face lit warm from one side (2026-10-23): a grade that pulled the cast all the way to
neutral looked pale, so they keep warmth and add contrast. show the result next to the raw frame: the person may prefer the raw one.

it does five things, all in lab color:
  1. warm cast: only warm hues (orange and red, not the green mic ring) lose the chroma above --knee, by --keep
  2. exposure: a gamma lift on lightness (--gamma below 1 is brighter)
  3. evenness: local contrast equalization (clahe) on lightness, blended in by --even, to lift the dark side
  4. warmth: warm hues get their chroma back by --warmth, so the skin keeps its natural warm tone
  5. contrast: an s-curve on lightness by --contrast (0 is off), so the face keeps its definition

usage:
  uv run scripts/relight.py faces/<frame>.jpg --mask cutouts/<frame>-subject.png cutouts/<frame>-subject-soft.png
  options: --knee 28 --keep 0.4 --gamma 0.88 --even 0.4 --warmth 1.25 --contrast 0.3 --face x0,y0,x1,y1 (prints cheek stats inside this box)
it writes <mask>-lit.png next to each mask, and <frame>-lit.jpg next to the frame.
"""

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def grade(rgb, knee, keep, gamma, even, warmth=1.0, contrast=0.0):
    lab = cv2.cvtColor(rgb.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    chroma = np.hypot(a, b)
    hue = np.degrees(np.arctan2(b, a))
    # warm skin and orange light sit between red and yellow. fade the effect in and out at the edges of that range
    warm = np.clip((hue - 5) / 15, 0, 1) * np.clip((90 - hue) / 15, 0, 1)
    over = np.maximum(chroma - knee, 0)
    target = np.where(chroma > knee, knee + over * keep, chroma)
    scale = np.where(chroma > 1e-3, target / np.maximum(chroma, 1e-3), 1.0)
    scale = 1 + (scale - 1) * warm
    scale = scale * (1 + (warmth - 1) * warm)
    a, b = a * scale, b * scale
    L = 100 * np.power(np.clip(L / 100, 0, 1), gamma)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(16, 16))
    L8 = np.clip(L * 2.55, 0, 255).astype(np.uint8)
    Leq = clahe.apply(L8).astype(np.float32) / 2.55
    L = L * (1 - even) + Leq * even
    if contrast:
        x = np.clip(L / 100, 0, 1)
        L = 100 * (x + contrast * (x - 0.5) * (1 - np.abs(2 * x - 1)))
    out = cv2.cvtColor(np.dstack([L, a, b]).astype(np.float32), cv2.COLOR_LAB2RGB)
    return np.clip(out * 255, 0, 255).astype(np.uint8)


def stats(rgb, box, label):
    x0, y0, x1, y1 = box
    f = rgb[y0:y1, x0:x1].astype(float)
    h, w = f.shape[:2]
    for name, r in {"left cheek": f[int(h*.55):int(h*.72), int(w*.18):int(w*.34)],
                    "right cheek": f[int(h*.55):int(h*.72), int(w*.66):int(w*.82)],
                    "forehead": f[int(h*.12):int(h*.25), int(w*.4):int(w*.6)]}.items():
        m = r.reshape(-1, 3).mean(0)
        print(f"  {label:6s} {name:12s} luma {0.299*m[0]+0.587*m[1]+0.114*m[2]:4.0f}  r/g {m[0]/m[1]:.2f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frame")
    ap.add_argument("--mask", nargs="+", default=[])
    ap.add_argument("--knee", type=float, default=28)
    ap.add_argument("--keep", type=float, default=0.4)
    ap.add_argument("--gamma", type=float, default=0.88)
    ap.add_argument("--even", type=float, default=0.4)
    ap.add_argument("--warmth", type=float, default=1.25)
    ap.add_argument("--contrast", type=float, default=0.3)
    ap.add_argument("--face")
    ap.add_argument("--suffix", default="-lit")
    a = ap.parse_args()

    src = np.array(Image.open(a.frame).convert("RGB"))
    out = grade(src, a.knee, a.keep, a.gamma, a.even, a.warmth, a.contrast)
    if a.face:
        box = [int(v) for v in a.face.split(",")]
        stats(src, box, "before")
        stats(out, box, "after")
    frame_out = Path(a.frame).with_name(Path(a.frame).stem + a.suffix + ".jpg")
    Image.fromarray(out).save(frame_out, quality=95)
    print("wrote", frame_out)
    for m in a.mask:
        alpha = Image.open(m).getchannel("A")
        im = Image.fromarray(out).convert("RGBA")
        im.putalpha(alpha)
        dst = Path(m).with_name(Path(m).stem + a.suffix + ".png")
        im.save(dst, optimize=True)
        print("wrote", dst)


if __name__ == "__main__":
    main()
