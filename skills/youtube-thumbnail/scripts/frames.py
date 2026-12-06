# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""contact sheets of real frames from a video, to pick a face or a moment for a thumbnail.

each tile is labeled with a number and a time, and, with --words, the words spoken at that moment.

usage:
  uv run frames.py <video> <out-prefix> --every 15                       # the whole video, one frame every 15 s
  uv run frames.py <video> <out-prefix> --times 12.5 30 61.2             # these times only
  uv run frames.py <video> <out-prefix> --times-json kept.json           # [{"t": 12.5, "label": 3.1}, ...], e.g. from incut.py
  uv run frames.py <clip folder> <out-prefix> --times-json kept.json     # a cut of many clips: each entry names its "video"
                                                                         # (a file in the folder) and can carry "said", its caption
                                                                         # (e.g. from fcpxml_cut.py)
options:
  --crop w:h:x:y      crop before scaling (a face crop of a 4k camera: 1500:1150:1170:80)
  --offset S          label = t + S (a later part of a joined recording)
  --words file.json   a word transcript ({"words": [{"startMs", "endMs", "word"}]} or a list of them), on the same clock as
                      t + --words-offset. the caption is what is said within 1.5 s before to 1.2 s after the frame
  --width 250 --cols 8 --rows 6
"""

import argparse
import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def duration(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                         capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def grab(job):
    video, t, vf, out = job
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", vf, str(out)],
                   capture_output=True)
    return out if out.exists() else None


def clock(s):
    m, sec = divmod(max(s, 0), 60)
    return f"{int(m)}:{sec:04.1f}"


def load_words(path):
    data = json.load(open(path))
    data = data["words"] if isinstance(data, dict) else data
    return [(w["startMs"] / 1000, w["endMs"] / 1000, w["word"]) for w in data]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("prefix")
    ap.add_argument("--every", type=float)
    ap.add_argument("--times", type=float, nargs="*")
    ap.add_argument("--times-json")
    ap.add_argument("--offset", type=float, default=0.0)
    ap.add_argument("--crop")
    ap.add_argument("--words")
    ap.add_argument("--words-offset", type=float, default=0.0)
    ap.add_argument("--width", type=int, default=250)
    ap.add_argument("--cols", type=int, default=8)
    ap.add_argument("--rows", type=int, default=6)
    a = ap.parse_args()

    # items: (time in the video, label, video file, caption or None)
    if a.times_json:
        folder = Path(a.video)
        items = [(float(e["t"]), float(e.get("label", e["t"])),
                  str(folder / e["video"]) if e.get("video") else a.video, e.get("said"))
                 for e in json.load(open(a.times_json))]
    elif a.times:
        items = [(t, t + a.offset, a.video, None) for t in a.times]
    elif a.every:
        items = [(i * a.every, i * a.every + a.offset, a.video, None)
                 for i in range(int(duration(a.video) // a.every) + 1)]
    else:
        ap.error("give --every, --times or --times-json")
    words = load_words(a.words) if a.words else []
    vf = (f"crop={a.crop}," if a.crop else "") + f"scale={a.width}:-2"
    bold = ImageFont.truetype(FONT, 17)
    small = ImageFont.truetype(FONT, 13)
    per = a.cols * a.rows
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [(video, t, vf, Path(tmp) / f"{i:05d}.jpg") for i, (t, _, video, _) in enumerate(items)]
        with ThreadPoolExecutor(6) as pool:
            files = list(pool.map(grab, jobs))
        for n in range(0, len(items), per):
            chunk = [(i, items[i], files[i]) for i in range(n, min(n + per, len(items)))]
            first = next((f for _, _, f in chunk if f), None)
            if not first:
                continue
            w, h = Image.open(first).size
            captions = words or any(said is not None for *_, said in items)
            bar = 22 if captions else 0
            rows = (len(chunk) + a.cols - 1) // a.cols
            sheet = Image.new("RGB", (a.cols * w, rows * (h + bar)), "black")
            d = ImageDraw.Draw(sheet)
            for k, (i, (t, label, _, said), f) in enumerate(chunk):
                x, y = (k % a.cols) * w, (k // a.cols) * (h + bar)
                if f:
                    sheet.paste(Image.open(f), (x, y))
                text = f"{i + 1} | {clock(label)}"
                d.rectangle([x, y, x + 10 + 10 * len(text), y + 24], fill="black")
                d.text((x + 5, y + 3), text, fill="yellow", font=bold)
                if said is None and words:
                    c = t + a.words_offset
                    said = " ".join(wd for s, e, wd in words if c - 1.5 <= s <= c + 1.2)
                if said:
                    d.text((x + 4, y + h + 4), said[: w // 7], fill="#dddddd", font=small)
            out = f"{a.prefix}-{n // per + 1:02d}.jpg"
            sheet.save(out, quality=85)
            print(out)


if __name__ == "__main__":
    main()
