# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python-headless", "pillow"]
# ///
"""make the mustache and beard look a little thicker on a real frame, then put existing cutout masks on it.

the areas come from the face landmarks (swift scripts/landmarks.swift <frame> > landmarks.json):
  mustache: from the base of the nose down to the upper lip, a little past the mouth corners
  beard:    along the jaw line around the chin, below the lower lip, up to the mouth corners
both leave out the lips and the microphone (--mic: the subject cutout's alpha minus the person cutout's alpha).
inside them, dark hairs spread a little into the gaps between them (a min filter), blended in by --strength.
nothing is drawn or generated: every pixel comes from a neighbor in the same frame.

usage:
  uv run scripts/beard.py <graded frame> <landmarks.json> --mic <subject.png> <person.png> --mask <cutout.png> ... [--strength 0.75 --radius 3]
it writes <frame>-beard.jpg, <mask>-beard.png for each mask, and <frame>-beard-areas.jpg (the areas in color, to check them).
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def poly(shape, points):
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [np.round(np.array(points)).astype(np.int32)], 255)
    return m


def areas(shape, lm):
    jaw, lips, nose = np.array(lm["faceContour"]), np.array(lm["outerLips"]), np.array(lm["nose"])
    face_h = jaw[:, 1].max() - min(np.array(lm["leftEyebrow"])[:, 1].min(), np.array(lm["rightEyebrow"])[:, 1].min())
    center = jaw.mean(0)
    left, right = lips[lips[:, 0].argmin()], lips[lips[:, 0].argmax()]
    top_lip = lips[lips[:, 1] <= (left[1] + right[1]) / 2 + 0.02 * face_h]
    bottom_lip = lips[lips[:, 1] > (left[1] + right[1]) / 2]
    pad = 0.05 * face_h
    # mustache: nose base on top, upper lip below, a little wider than the mouth
    # only the lowest quarter of the nose points: on a tilted head the wing on the high side would pull the area up beside the nose
    base = nose[nose[:, 1] >= nose[:, 1].max() - 0.25 * (nose[:, 1].max() - nose[:, 1].min())]
    base = base[np.argsort(base[:, 0])] + [0, 0.015 * face_h]
    upper = top_lip[np.argsort(-top_lip[:, 0])] - [0, 0.01 * face_h]
    # at least as wide as the nose: a round open mouth has its corners close together
    m_left = np.array([min(left[0], nose[:, 0].min()) - pad, left[1] + 0.03 * face_h])
    m_right = np.array([max(right[0], nose[:, 0].max()) + pad, right[1] + 0.03 * face_h])
    mustache = [m_left, *base, m_right, *upper]
    # beard: the jaw from the right mouth-corner level round the chin to the left, pushed out a little, then back along the lower lip
    corner_y = (left[1] + right[1]) / 2
    jaw_low = jaw[jaw[:, 1] >= corner_y - 0.04 * face_h]
    jaw_low = center + (jaw_low - center) * 1.06
    lower = bottom_lip[np.argsort(bottom_lip[:, 0])] + [0, 0.012 * face_h]
    beard = [*jaw_low, left + [-0.4 * pad, 0.01 * face_h], *lower, right + [0.4 * pad, 0.01 * face_h]]
    lips_mask = cv2.dilate(poly(shape, lips), np.ones((9, 9), np.uint8))
    return poly(shape, mustache), poly(shape, beard), lips_mask


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frame")
    ap.add_argument("landmarks")
    ap.add_argument("--mic", nargs=2, metavar=("SUBJECT", "PERSON"))
    ap.add_argument("--mask", nargs="+", default=[])
    ap.add_argument("--strength", type=float, default=0.75)
    ap.add_argument("--radius", type=int, default=3)
    ap.add_argument("--suffix", default="-beard")
    a = ap.parse_args()

    rgb = np.array(Image.open(a.frame).convert("RGB"))
    lm = json.load(open(a.landmarks))
    mustache, beard, lips = areas(rgb.shape, lm)
    area = np.maximum(mustache, beard)
    area[lips > 0] = 0
    if a.mic:
        subject = np.array(Image.open(a.mic[0]).getchannel("A"))
        person = np.array(Image.open(a.mic[1]).getchannel("A"))
        mic = ((subject.astype(int) - person.astype(int)) > 64).astype(np.uint8) * 255
        mic = cv2.dilate(mic, np.ones((25, 25), np.uint8))
        area[mic > 0] = 0
    soft = cv2.GaussianBlur(area.astype(np.float32) / 255, (0, 0), 10)[..., None]

    k = 2 * a.radius + 1
    spread = cv2.erode(rgb, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    out = (rgb * (1 - soft * a.strength) + spread * (soft * a.strength)).clip(0, 255).astype(np.uint8)

    stem = Path(a.frame).stem + a.suffix
    Image.fromarray(out).save(Path(a.frame).with_name(stem + ".jpg"), quality=95)
    check = rgb.copy()
    check[mustache > 0] = (check[mustache > 0] * 0.5 + np.array([255, 0, 200]) * 0.5).astype(np.uint8)
    check[beard > 0] = (check[beard > 0] * 0.5 + np.array([0, 200, 255]) * 0.5).astype(np.uint8)
    check[area == 0] = check[area == 0]
    Image.fromarray(check).save(Path(a.frame).with_name(stem + "-areas.jpg"), quality=85)
    print("wrote", stem + ".jpg")
    for m in a.mask:
        im = Image.fromarray(out).convert("RGBA")
        im.putalpha(Image.open(m).getchannel("A"))
        dst = Path(m).with_name(Path(m).stem + a.suffix + ".png")
        im.save(dst, optimize=True)
        print("wrote", dst)


if __name__ == "__main__":
    main()
