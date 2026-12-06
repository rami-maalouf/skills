# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.58.0"]
# ///
"""which font makes a line of thumbnail text tallest in the width you have? measures each font's line width and cap height.

for one line in a fixed width, the cap height you get is: width / (line width at 100 px) * (cap height at 100 px).
a condensed font is usually taller in the same width (anton beat inter by about 40% on "ANTI-PRODUCTIVITY >>>").

usage:
  uv run measure_fonts.py "ANTI-PRODUCTIVITY" --width 826
  uv run measure_fonts.py "TEXT" --width 826 --font "Anton" --font "Barlow Semi Condensed:900"
"""

import argparse

from playwright.sync_api import sync_playwright

DEFAULT = ["Inter:900", "Anton", "Bebas Neue", "Oswald:700", "Barlow Semi Condensed:900", "Roboto Condensed:900", "Archivo Black"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text")
    ap.add_argument("--width", type=float, help="the free width in px at 1280x720")
    ap.add_argument("--font", action="append", help='"Family" or "Family:weight" from google fonts')
    a = ap.parse_args()
    fonts = []
    for f in a.font or DEFAULT:
        fam, _, w = f.partition(":")
        fonts.append((fam, w or "400"))
    links = "".join(f'<link href="https://fonts.googleapis.com/css2?family={fam.replace(" ", "+")}:wght@{w}&display=block" rel="stylesheet">' for fam, w in fonts)
    spans = "".join(f'<div><span data-f="{i}" style="font-family:\'{fam}\';font-weight:{w};font-size:100px;white-space:nowrap">{a.text}</span></div>'
                    for i, (fam, w) in enumerate(fonts))
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.set_content(f"<html><head>{links}</head><body>{spans}<canvas id=c></canvas></body></html>", wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        rows = pg.evaluate("""() => [...document.querySelectorAll('span')].map(el => {
            const cs = getComputedStyle(el), ctx = document.getElementById('c').getContext('2d');
            ctx.font = `${cs.fontWeight} 100px ${cs.fontFamily}`;
            return [el.getBoundingClientRect().width, ctx.measureText('H').actualBoundingBoxAscent];
        })""")
        b.close()
    print(f"{'font':32s} {'width@100':>9s} {'cap@100':>7s}" + ("  size   cap in width" if a.width else ""))
    for (fam, w), (width, cap) in sorted(zip(fonts, rows), key=lambda r: -(r[1][1] / r[1][0])):
        line = f"{fam + ' ' + w:32s} {width:9.0f} {cap:7.1f}"
        if a.width:
            size = 100 * a.width / width
            line += f"  {size:5.0f}  {cap * size / 100:5.0f}"
        print(line)


if __name__ == "__main__":
    main()
