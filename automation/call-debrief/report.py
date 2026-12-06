"""report.py - the speaking-score trend page: one self-contained html file, no network.

hero = latest score and its change against the last 5 calls. one line for the total over time,
then six small multiples (each category as a share of its own maximum, so the scales match),
then a table of every call. one series per chart, so one hue; light and dark both styled.
"""
from __future__ import annotations

import html
import json

W, H = 720, 260          # main chart
SW, SH = 220, 120        # small multiples
PAD = dict(l=44, r=16, t=16, b=28)


def _x_positions(n: int, width: int) -> list[float]:
    inner = width - PAD["l"] - PAD["r"]
    if n == 1:
        return [PAD["l"] + inner / 2]
    return [PAD["l"] + inner * i / (n - 1) for i in range(n)]


def _domain(values: list[float], hard_max: float, step: float) -> tuple[float, float, list[float]]:
    """a y-range zoomed to the data (a line does not need a zero baseline), on round steps,
    at least 4 steps tall so small wobbles do not look like big swings."""
    lo = max(0.0, (min(values) // step) * step - step)
    hi = min(hard_max, (max(values) // step + 1) * step + step)
    while (hi - lo) / step < 4:
        lo, hi = max(0.0, lo - step), min(hard_max, hi + step)
        if lo == 0 and hi == hard_max:
            break
    ticks, t = [], lo
    while t <= hi + 1e-9:
        ticks.append(t); t += step
    return lo, hi, ticks


def _line_chart(points: list[tuple[str, float | None, str]], width: int, height: int,
                hard_max: float, step: float, unit: str, small: bool = False) -> str:
    """points: (label for x, value, tooltip text). gaps (None) break the line."""
    inner_h = height - PAD["t"] - PAD["b"]
    xs = _x_positions(len(points), width)
    y_min, y_max, y_ticks = _domain([v for _, v, _ in points if v is not None], hard_max, step)
    if small:
        y_ticks = [y_ticks[0], y_ticks[-1]]
    y = lambda v: PAD["t"] + inner_h * (1 - (v - y_min) / (y_max - y_min))
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" class="chart">']
    for t in y_ticks:
        out.append(f'<line class="grid" x1="{PAD["l"]}" x2="{width - PAD["r"]}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>')
        out.append(f'<text class="tick" x="{PAD["l"] - 6}" y="{y(t) + 4:.1f}" text-anchor="end">{t:g}{unit}</text>')
    out.append(f'<line class="axis" x1="{PAD["l"]}" x2="{width - PAD["r"]}" y1="{y(y_min):.1f}" y2="{y(y_min):.1f}"/>')
    segs, cur = [], []
    for (lab, v, tip), x in zip(points, xs):
        if v is None:
            if cur: segs.append(cur); cur = []
        else:
            cur.append((x, y(v)))
    if cur: segs.append(cur)
    for seg in segs:
        if len(seg) > 1:
            out.append('<polyline class="line" points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in seg) + '"/>')
    every = max(1, len(points) // (4 if small else 8))
    for i, ((lab, v, tip), x) in enumerate(zip(points, xs)):
        if not small and (i % every == 0 or i == len(points) - 1):
            out.append(f'<text class="tick" x="{x:.1f}" y="{height - 8}" text-anchor="middle">{html.escape(lab)}</text>')
        if v is not None:
            r = 4 if small else 5
            out.append(f'<g class="pt" data-tip="{html.escape(tip)}"><circle class="hit" cx="{x:.1f}" cy="{y(v):.1f}" r="14"/>'
                       f'<circle class="dot" cx="{x:.1f}" cy="{y(v):.1f}" r="{r}"/></g>')
    out.append("</svg>")
    return "".join(out)


def render(rows: list[dict], categories: dict[str, tuple[str, int]]) -> str:
    rows = sorted([r for r in rows if r.get("total") is not None], key=lambda r: r["date"])
    if not rows:
        body = '<p class="empty">no scored calls yet. score one from the debrief alert, raycast, or <code>wellspoken.py score latest</code>.</p>'
        return _page(body)
    last = rows[-1]
    prev = [r["total"] for r in rows[:-1]][-5:]
    if prev:
        avg = sum(prev) / len(prev)
        d = last["total"] - avg
        delta = f'<span class="delta {"up" if d >= 0 else "down"}">{"▲" if d >= 0 else "▼"} {abs(d):.0f}</span> vs {"your previous call" if len(prev) == 1 else f"your last {len(prev)} calls"} ({avg:.0f})'
    else:
        delta = "your first scored call"
    date = lambda r: r["date"][:10]
    short = lambda r: r["date"][5:10]
    pts = [(short(r), r["total"], f'{date(r)} · {r["title"]} · {r["total"]}/1000') for r in rows]
    main = _line_chart(pts, W, H, 1000, 25, "")
    smalls = []
    for k, (label, mx) in categories.items():
        p = [(short(r), (r[k] / mx * 100) if r.get(k) is not None else None,
              f'{date(r)} · {label} {r.get(k)}/{mx}') for r in rows]
        latest = last.get(k)
        smalls.append(f'<figure class="small"><figcaption><b>{html.escape(label)}</b> '
                      f'<span>{latest}/{mx}</span></figcaption>{_line_chart(p, SW, SH, 100, 5, "%", small=True)}</figure>')
    head = "".join(f"<th>{h}</th>" for h in ["date", "call", "total", *[c[0] for c in categories.values()], "wpm"])
    trs = []
    for r in reversed(rows):
        cells = [date(r), html.escape(r["title"]), r["total"], *[r.get(k) for k in categories],
                 r.get("wpm")]
        trs.append("<tr>" + "".join(f"<td>{'' if c is None else c}</td>" for c in cells) + "</tr>")
    body = f"""
<header><p class="eyebrow">speaking score · wellspoken index</p>
<p class="hero">{last['total']}<span>/1000</span></p>
<p class="sub">{delta} · latest: {html.escape(last['title'])}, {date(last)} · {len(rows)} scored call{'s' if len(rows) != 1 else ''}</p></header>
<section><h2>wellspoken index over time</h2><div class="scrollx"><div class="mainchart">{main}</div></div></section>
<section><h2>by category <span class="muted">(share of each category's maximum)</span></h2><div class="grid6">{''.join(smalls)}</div></section>
<section><h2>every call</h2><div class="tablewrap"><table><thead><tr>{head}</tr></thead><tbody>{''.join(trs)}</tbody></table></div></section>"""
    return _page(body)


def _page(body: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>speaking score</title>
<style>
.viz-root {{ color-scheme: light; --surface-1:#fcfcfb; --page:#f9f9f7; --text-primary:#0b0b0b; --text-secondary:#52514e;
  --muted:#898781; --grid:#e1e0d9; --axis:#c3c2b7; --series-1:#2a78d6; --up:#006300; --down:#d03b3b; --ring:rgba(11,11,11,.10); }}
@media (prefers-color-scheme: dark) {{ :root:where(:not([data-theme="light"])) .viz-root {{ color-scheme: dark; --surface-1:#1a1a19; --page:#0d0d0d;
  --text-primary:#f0efec; --text-secondary:#c3c2b7; --grid:#2c2c2a; --axis:#383835; --series-1:#3987e5; --up:#0ca30c; --down:#e66767; --ring:rgba(255,255,255,.10); }} }}
* {{ box-sizing:border-box }}
body {{ margin:0; background:var(--page); }}
.viz-root {{ font-family:system-ui,-apple-system,"Segoe UI",sans-serif; font-size:14px; color:var(--text-primary); background:var(--page); min-height:100vh;
  padding:40px 24px 64px; }}
main {{ max-width:780px; margin:0 auto; }}
section, header {{ background:var(--surface-1); border:1px solid var(--ring); border-radius:12px; padding:20px 24px; margin-bottom:16px; }}
.eyebrow {{ margin:0; color:var(--text-secondary); font-size:13px; }}
.hero {{ margin:4px 0; font-size:56px; font-weight:650; letter-spacing:-.02em; line-height:1.05; }}
.hero span {{ font-size:20px; color:var(--text-secondary); font-weight:500; margin-left:4px; }}
.sub {{ margin:0; color:var(--text-secondary); font-size:14px; line-height:1.5; }}
.delta.up {{ color:var(--up); font-weight:600 }} .delta.down {{ color:var(--down); font-weight:600 }}
h2 {{ font-size:15px; font-weight:600; margin:0 0 12px; }} .muted {{ color:var(--muted); font-weight:400 }}
.chart {{ width:100%; height:auto; display:block; overflow:visible; }}
.grid {{ stroke:var(--grid); stroke-width:1 }} .axis {{ stroke:var(--axis); stroke-width:1 }}
.tick {{ fill:var(--muted); font-size:11px; font-variant-numeric:tabular-nums }}
.line {{ fill:none; stroke:var(--series-1); stroke-width:2; stroke-linejoin:round; stroke-linecap:round }}
.dot {{ fill:var(--series-1); stroke:var(--surface-1); stroke-width:2 }}
.hit {{ fill:transparent; cursor:default }} .pt:hover .dot {{ r:7 }}
.grid6 {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px 20px; }}
@media (max-width:640px) {{ .grid6 {{ grid-template-columns:repeat(2,1fr) }} .hero {{ font-size:48px }} }}
.small {{ margin:0 }} .small figcaption {{ font-size:13px; display:flex; justify-content:space-between; gap:8px; margin-bottom:2px }}
.scrollx {{ overflow-x:auto }} .mainchart {{ min-width:520px }}
@media (max-width:480px) {{ .grid6 {{ grid-template-columns:repeat(2,1fr) }} .viz-root {{ padding:20px 12px 40px }} section, header {{ padding:16px }} }}
.small figcaption span {{ color:var(--text-secondary); font-variant-numeric:tabular-nums }}
.tablewrap {{ overflow-x:auto }}
table {{ border-collapse:collapse; width:100%; font-size:13px; }}
th, td {{ text-align:left; padding:6px 10px 6px 0; border-bottom:1px solid var(--grid); white-space:nowrap; font-variant-numeric:tabular-nums }}
th {{ color:var(--text-secondary); font-weight:500; white-space:normal; vertical-align:bottom }} td:nth-child(2) {{ white-space:normal; min-width:160px }} td:nth-child(n+3), th:nth-child(n+3) {{ text-align:right; padding-right:0; padding-left:10px }}
#tip {{ position:fixed; pointer-events:none; background:var(--text-primary); color:var(--surface-1); font-size:12px; padding:6px 9px;
  border-radius:6px; opacity:0; transition:opacity .08s; max-width:280px; }}
.empty {{ color:var(--text-secondary) }}
</style></head>
<body><div class="viz-root"><main>{body}</main><div id="tip" role="tooltip"></div></div>
<script>
const tip = document.getElementById('tip');
document.querySelectorAll('.pt').forEach(g => {{
  g.addEventListener('mouseenter', () => {{ tip.textContent = g.dataset.tip; tip.style.opacity = 1; }});
  g.addEventListener('mousemove', e => {{ tip.style.left = Math.min(e.clientX + 12, innerWidth - 290) + 'px'; tip.style.top = (e.clientY + 14) + 'px'; }});
  g.addEventListener('mouseleave', () => {{ tip.style.opacity = 0; }});
}});
</script></body></html>"""


if __name__ == "__main__":  # quick preview from a ledger: python3 report.py ledger.jsonl > out.html
    import sys
    from wellspoken import CATEGORIES
    rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
    print(render(rows, CATEGORIES))
