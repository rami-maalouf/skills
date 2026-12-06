# /// script
# requires-python = ">=3.10"
# ///
"""read a final cut pro timeline (exported xml) as a read-through, the final cut pro side of incut.py.

each clip on the main row becomes one line: play time, clip, source range, and the
words the clip plays (from per-clip transcript json with startMs/endMs/word, e.g. cutroom's
<folder>/cutroom/transcripts). it reads the main row only: speed changes and connected clips
are listed as a warning and left out.

usage: fcpxml_cut.py <Info.fcpxml> --transcripts <dir> [--json out.json] [--out read.txt]
       fcpxml_cut.py <Info.fcpxml> --transcripts <dir> --sample 2.5 --media <clip folder> > kept.json
         frames for frames.py: one every 2.5 s of play time, each with its clip file, source time,
         play time as the label, and the words said around it as the caption
"""
import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction


def t(v):
    # fcpxml time: "1001/30000s" or "12s"
    if not v:
        return Fraction(0)
    v = v.rstrip("s")
    return Fraction(v) if "/" in v else Fraction(v)


def mmss(x):
    x = float(x)
    return f"{int(x // 60)}:{x % 60:04.1f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcpxml")
    ap.add_argument("--transcripts", required=True, help="folder with <clip file>.transcript.json")
    ap.add_argument("--json")
    ap.add_argument("--out")
    ap.add_argument("--sample", type=float, help="seconds of play time between frames for frames.py")
    ap.add_argument("--media", help="folder with the clip files (for --sample)")
    a = ap.parse_args()

    root = ET.parse(a.fcpxml).getroot()
    assets = {}
    for el in root.iter("asset"):
        rep = el.find("media-rep")
        src = rep.get("src") if rep is not None else ""
        assets[el.get("id")] = {"name": el.get("name"), "start": t(el.get("start")), "src": src}

    words_by_clip = {}
    for f in os.listdir(a.transcripts):
        if f.endswith(".transcript.json"):
            clip = f.split(".")[0]
            words_by_clip[clip] = json.load(open(os.path.join(a.transcripts, f)))["words"]

    spine = next(root.iter("spine"))
    skipped = [el.get("name") for el in spine.iter() if el.get("lane") or el.find("timeMap") is not None]
    if skipped:
        print(f"warning: {len(skipped)} clips with a speed change or on another row are left out: {skipped[:5]}",
              file=sys.stderr)
    segs, chapters = [], []
    for el in spine:
        if el.tag != "asset-clip":
            continue
        asset = assets[el.get("ref")]
        off, start, dur = t(el.get("offset")), t(el.get("start")), t(el.get("duration"))
        src_in = start - asset["start"]
        src_out = src_in + dur
        clip = asset["name"]
        # a word plays when its middle is inside the kept range
        ws = [w for w in words_by_clip.get(clip, [])
              if src_in * 1000 <= (w["startMs"] + w["endMs"]) / 2 < src_out * 1000]
        for m in el.findall("chapter-marker"):
            chapters.append({"play": float(off + t(m.get("start")) - start), "name": m.get("value")})
        segs.append({
            "play": float(off), "playEnd": float(off + dur), "clip": clip,
            "srcIn": float(src_in), "srcOut": float(src_out),
            "words": [{"t": float(off) + w["startMs"] / 1000 - float(src_in), "src": w["startMs"] / 1000,
                       "word": w["word"]} for w in ws],
        })

    seen, chaps = set(), []
    for c in sorted(chapters, key=lambda c: c["play"]):
        if c["name"] not in seen:
            seen.add(c["name"])
            chaps.append(c)

    if a.sample:
        files = {f.rsplit(".", 1)[0]: f for f in os.listdir(a.media)} if a.media else {}
        words = [w for s in segs for w in s["words"]]
        kept, p = [], 0.0
        for s in segs:
            p = max(p, s["play"])
            while p < s["playEnd"]:
                said = " ".join(w["word"] for w in words if p - 1.5 <= w["t"] <= p + 1.2)
                kept.append({"t": round(s["srcIn"] + p - s["play"], 3), "label": round(p, 3),
                             "video": files.get(s["clip"], s["clip"]), "said": said})
                p += a.sample
        print(json.dumps(kept, indent=1))
        return

    lines = [f"# read-through of {os.path.basename(os.path.dirname(a.fcpxml)) or a.fcpxml}",
             f"# {len(segs)} clips, {mmss(segs[-1]['playEnd'])} long. play | clip src in-out | words", ""]
    ci = 0
    for s in segs:
        while ci < len(chaps) and chaps[ci]["play"] < s["playEnd"] - 0.01:
            lines.append(f"## {mmss(chaps[ci]['play'])} {chaps[ci]['name']}")
            ci += 1
        text = " ".join(w["word"] for w in s["words"]) or "(no words)"
        lines.append(f"{mmss(s['play'])}-{mmss(s['playEnd'])} | {s['clip'][-6:-2]} {mmss(s['srcIn'])}-{mmss(s['srcOut'])} | {text}")
    out = "\n".join(lines) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    else:
        print(out)
    if a.json:
        json.dump({"segments": segs, "chapters": chaps}, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
