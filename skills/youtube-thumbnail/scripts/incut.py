# /// script
# requires-python = ">=3.11"
# ///
"""is a frame still in the cut? for a screen studio project, map source times to play times through its slices.

a thumbnail may only show what the video shows. check every frame you use, and check again after every cut change.

usage:
  python3 incut.py <project.screenstudio>/project.json 1209.0 4122.0      # each time: in the cut or not, its play time
  python3 incut.py <project.json> --sample 2.5 [--layout fullscreen-camera] [--skip 3440-3575] > kept.json
      every 2.5 s of kept source, optionally only inside one layout type, as [{"t": source, "label": play}] for frames.py.
      --skip leaves out source ranges (a passage that may be cut)
slices: json.scenes[0].slices (sourceStartMs, sourceEndMs, timeScale). play length = (end - start) * timeScale, so 0.5 is 2x speed.
a joined project with several recordings keeps one source clock: the camera file of a later part starts at that part's
source start, so subtract it when you grab a frame from that file.
"""

import argparse
import json
import sys


def clock(s):
    m, sec = divmod(s, 60)
    return f"{int(m)}:{sec:04.1f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("times", type=float, nargs="*")
    ap.add_argument("--sample", type=float)
    ap.add_argument("--layout")
    ap.add_argument("--skip", action="append", default=[])
    a = ap.parse_args()

    scene = json.load(open(a.project))["json"]["scenes"][0]
    slices, play = [], 0.0
    for s in scene["slices"]:
        start, end, k = s["sourceStartMs"] / 1000, s["sourceEndMs"] / 1000, s["timeScale"]
        slices.append((start, end, k, play))
        play += (end - start) * k
    print(f"cut length {clock(play)}, {len(slices)} slices", file=sys.stderr)

    if a.sample:
        layouts = [(l["sourceStartMs"] / 1000, l["sourceEndMs"] / 1000) for l in scene.get("layouts", []) if l["type"] == a.layout]
        skips = [tuple(float(x) for x in r.split("-")) for r in a.skip]
        out = []
        for start, end, k, p in slices:
            t = start + a.sample / 5
            while t < end - 0.2:
                in_layout = not a.layout or any(ls <= t < le for ls, le in layouts)
                if in_layout and not any(s0 <= t < s1 for s0, s1 in skips):
                    out.append({"t": round(t, 2), "label": round(p + (t - start) * k, 2)})
                t += a.sample
        json.dump(out, sys.stdout)
        print(f"{len(out)} frames", file=sys.stderr)
        return

    for t in a.times:
        hit = next(((s, e, k, p) for s, e, k, p in slices if s <= t < e), None)
        if hit:
            s, e, k, p = hit
            speed = "" if k == 1 else f", {1 / k:g}x speed"
            print(f"{t}: in the cut at {clock(p + (t - s) * k)}{speed}, {(e - t) * k:.2f} s before its slice ends")
        else:
            near = min(slices, key=lambda x: min(abs(x[0] - t), abs(x[1] - t)))
            print(f"{t}: NOT in the cut. nearest kept source {near[0]:.2f}-{near[1]:.2f}")


if __name__ == "__main__":
    main()
