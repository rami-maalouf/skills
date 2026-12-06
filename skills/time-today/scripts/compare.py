"""compare two summarized days (from timetrack.summarize): a 1% better scorecard, the one
takeaway for tomorrow, and a page that shows both days side by side.

the takeaway is picked by rules from the numbers, never written freehand, so it always
points at something that really happened on both days.
"""

import json
import math
from collections import Counter, defaultdict
from datetime import date, datetime
from html import escape

import day_page
import platforms
from day_page import area_var, clock12, duration, tip

DAY_START_HOUR = 4
SLUMP_FOCUS = 3.0  # a window this low on both days is a slump worth acting on
MIN_HOUR_SECONDS = 30 * 60  # an hour needs this much screen time to count for a slump
BREAK_SKIP = 15 * 60  # a window with this much break time is rest, not a slump

# key, label, what it measures, higher is better, kind
METRICS = [
    ("deep", "deep work", "time in blocks scored focus 4 or 5", True, "time"),
    ("longest", "longest stretch", "on one project, with no switch or break", True, "time"),
    ("focus", "focus", "agent score, 1 to 5", True, "score5"),
    ("rating", "your rating", "intent app, 0 to 10", True, "score10"),
    ("switches_per_hour", "switches per hour", "changes of act while active", False, "number"),
    ("distraction", "distraction", "feeds, videos and browsing with no task", False, "time"),
]


def metric_value(s: dict, key: str) -> float | None:
    if key == "longest":
        return s["longest"]["seconds"] or None
    return s.get(key)


def fmt(value: float | None, kind: str) -> str:
    if value is None:
        return "-"
    if kind == "time":
        return duration(value)
    if kind == "score5":
        return f"{value:.1f}/5"
    if kind == "score10":
        return f"{value:.1f}/10"
    return f"{value:.1f}"


def fmt_target(value: float | None, kind: str) -> str:
    """targets keep two decimals on scores, so a 1% step stays visible."""
    if value is not None and kind.startswith("score"):
        return f"{value:.2f}/{kind[5:]}"
    return fmt(value, kind)


def one_percent(value: float, up: bool, kind: str) -> float:
    """the next step: 1% better, and at least one visible unit better."""
    if kind == "time":
        return math.ceil(value * 1.01 / 60) * 60 if up else math.floor(value * 0.99 / 60) * 60
    target = value * (1.01 if up else 0.99)
    return round(target, 2 if kind.startswith("score") else 1)


def logical_hour(ts: int) -> int:
    hour = datetime.fromtimestamp(ts).hour
    return hour + 24 if hour < DAY_START_HOUR else hour


def hour_name(index: int) -> str:
    hour = index % 24
    suffix = "am" if hour < 12 else "pm"
    return f"{hour % 12 or 12} {suffix}"


def day_name(s: dict, short: bool = False) -> str:
    d = date.fromisoformat(s["day"])
    return f"{d.strftime('%b' if short else '%A, %B')} {d.day}"


def scorecard(a: dict, b: dict) -> list[dict]:
    rows = []
    for key, label, means, up, kind in METRICS:
        va, vb = metric_value(a, key), metric_value(b, key)
        row = {"key": key, "label": label, "means": means, "up": up, "kind": kind, "a": va, "b": vb}
        if va is None or vb is None:
            row.update(verdict="no data", change=None, rel=None, target=None)
        else:
            change = vb - va
            rel = change / va if va else None
            if rel is not None and abs(rel) < 0.01:
                verdict = "same"
            elif (change > 0) == up:
                verdict = "better"
            else:
                verdict = "worse"
            row.update(verdict=verdict, change=change, rel=rel, target=one_percent(vb, up, kind))
        rows.append(row)
    return rows


def hours_by_index(s: dict) -> dict[int, dict]:
    return {logical_hour(h["start"]): h for h in s["hours"]}


def slump(a: dict, b: dict) -> dict | None:
    """the 2-hour window with the lowest focus on both days."""
    ha, hb = hours_by_index(a), hours_by_index(b)
    best = None
    for start in range(DAY_START_HOUR, DAY_START_HOUR + 23):
        cells = [(h.get(i), h.get(i + 1)) for h in (ha, hb) for i in (start,)]
        days = []
        for first, second in cells:
            rows = [r for r in (first, second) if r]
            if len(rows) < 2 or any(r["seconds"] < MIN_HOUR_SECONDS or r["focus"] is None for r in rows):
                break
            seconds = sum(r["seconds"] for r in rows)
            focus = sum(r["focus"] * r["seconds"] for r in rows) / seconds
            acts: dict[str, float] = defaultdict(float)
            for r in rows:
                for name, sec in r["top"]:
                    acts[name] += sec
            distraction = sum(r["areas"].get("distraction", 0) for r in rows)
            if sum(r["areas"].get("break", 0) for r in rows) >= BREAK_SKIP:
                break  # a window with a real break was rest, not a slump
            days.append(
                {"focus": round(focus, 1), "acts": sorted(acts, key=lambda k: -acts[k])[:2], "distraction": distraction}
            )
        if len(days) != 2:
            continue
        mean = (days[0]["focus"] + days[1]["focus"]) / 2
        if best is None or mean < best["mean"]:
            best = {"start": start, "mean": mean, "a": days[0], "b": days[1]}
    return best


def top_door(s: dict) -> tuple[str, int] | None:
    doors = Counter(d["before"] for d in s["doors"])
    return doors.most_common(1)[0] if doors else None


def takeaway(a: dict, b: dict, rows: list[dict]) -> dict:
    """one call to action, picked by rule from what happened on both days."""
    window = slump(a, b)
    if window and window["mean"] <= SLUMP_FOCUS:
        start, end = hour_name(window["start"]), hour_name(window["start"] + 2)
        filled = []
        for s, day in ((a, window["a"]), (b, window["b"])):
            extra = f", {duration(day['distraction'])} of it distraction" if day["distraction"] >= 300 else ""
            filled.append(f"{day_name(s, True)}: {' and '.join(day['acts'])}{extra}")
        return {
            "kind": "slump",
            "title": f"Protect {start} - {end}",
            "why": (
                f"It was your weakest window on both days: focus {window['a']['focus']:g} on {day_name(a, True)} "
                f"and {window['b']['focus']:g} on {day_name(b, True)}. It went to " + "; ".join(filled) + "."
            ),
            "action": (
                f"Tonight, name the one task for {start}. At {start}, start it before you open Slack, X or YouTube, "
                "and keep the window for that task until it ends."
            ),
            "target": f"The 1% version: {start} - {end} focus above {window['b']['focus']:g} tomorrow.",
        }

    worse = [r for r in rows if r["verdict"] == "worse" and r["rel"] is not None]
    if worse:
        r = max(worse, key=lambda row: abs(row["rel"]))
        door = top_door(b)
        actions = {
            "deep": "Tonight, pick the one task for tomorrow's first 90 minutes, and start it before Slack.",
            "longest": "Pick one project for the first block tomorrow, and stay on it until the block ends.",
            "focus": "Tomorrow, close X and YouTube before you start your first task.",
            "rating": "At each hourly check-in tomorrow, name the one task for the next hour.",
            "switches_per_hour": "Tomorrow, check Slack at the top of the hour only, not between tasks.",
            "distraction": (
                f"Your most common door into distraction was “{door[0]}” ({door[1]} times). "
                "After it, stand up for two minutes before you open the next app."
                if door
                else "Tomorrow, keep X and YouTube closed until your first task is done."
            ),
        }
        change = f"{fmt(r['a'], r['kind'])} to {fmt(r['b'], r['kind'])}"
        return {
            "kind": r["key"],
            "title": f"Win back {r['label']}",
            "why": f"{r['label'].capitalize()} moved the wrong way the most: {change} ({abs(round(100 * r['rel']))}%).",
            "action": actions[r["key"]],
            "target": f"The 1% version: {r['label']} {fmt_target(r['target'], r['kind'])} tomorrow.",
        }

    lng = b["longest"]
    return {
        "kind": "repeat",
        "title": "Repeat what worked",
        "why": "Nothing moved the wrong way.",
        "action": (
            f"Your longest stretch was {duration(lng['seconds'])} on {lng['project']}, from {clock12(lng['start'])}. "
            "Put the same kind of block at the same time tomorrow."
            if lng["project"]
            else "Keep tomorrow's plan the same shape as today's."
        ),
        "target": "The 1% version: each scorecard number one step better.",
    }


def activity_moves(a, b):
    def seconds(summary):
        totals = {}
        for row in summary.get("activities", []):
            name = row["activity"]
            totals[name] = row["seconds"]
            for child, value in row["children"]:
                if child != "unspecified":
                    totals[f"{name} / {child}"] = value
        return totals

    left, right = seconds(a), seconds(b)
    return [(name, left.get(name, 0), right.get(name, 0)) for name in sorted(left.keys() | right.keys())]


def project_moves(a: dict, b: dict) -> list[tuple[str, str, float, float]]:
    def totals(s: dict) -> dict[str, tuple[str, float]]:
        out = {}
        for row in s["areas"]:
            if row["area"] in ("distraction", "break", "idle"):
                out[row["area"]] = (row["area"], row["seconds"])
            for name, sec in row["projects"]:
                out[f"{row['area']}: {name}"] = (row["area"], sec)
        return out

    ta, tb = totals(a), totals(b)
    moves = []
    for key in set(ta) | set(tb):
        area = (tb.get(key) or ta.get(key))[0]
        moves.append((key, area, ta.get(key, ("", 0))[1], tb.get(key, ("", 0))[1]))
    return sorted(moves, key=lambda m: -abs(m[3] - m[2]))


def build(a: dict, b: dict) -> dict:
    rows = scorecard(a, b)
    return {"a": a, "b": b, "rows": rows, "takeaway": takeaway(a, b, rows), "moves": project_moves(a, b)}


def markdown(c: dict) -> str:
    a, b, rows, t = c["a"], c["b"], c["rows"], c["takeaway"]
    counts = Counter(r["verdict"] for r in rows)
    lines = [
        (
            f"**{day_name(a, True)} -> {day_name(b, True)}** · better on {counts['better']} of {len(rows)}"
            f" · same on {counts['same']} · worse on {counts['worse']}"
        ),
        "",
        f"**one thing for tomorrow: {t['title'].lower()}**",
        t["why"],
        t["action"],
        t["target"],
        "",
        "**scorecard** (1% target for tomorrow in brackets)",
    ]
    for r in rows:
        if r["verdict"] == "no data":
            lines.append(f"- {r['label']}: no data")
            continue
        pct = f" ({'+' if r['rel'] > 0 else ''}{round(100 * r['rel'])}%)" if r["rel"] is not None else ""
        lines.append(
            f"- {r['label']}: {fmt(r['a'], r['kind'])} -> {fmt(r['b'], r['kind'])}{pct} · {r['verdict']}"
            f" [{fmt_target(r['target'], r['kind'])}]"
        )
    lines += ["", "**activities on screen**"]
    for name, before, after in activity_moves(c["a"], c["b"]):
        lines.append(f"- {name}: {duration(before)} -> {duration(after)}")
    lines += ["", "**where the time moved**"]
    for name, _, sa, sb in c["moves"][:6]:
        sign = "+" if sb >= sa else "-"
        lines.append(f"- {name}: {duration(sa)} -> {duration(sb)} ({sign}{duration(abs(sb - sa))})")
    if c["a"].get("platforms") and c["b"].get("platforms"):
        lines += platforms.compare_lines(c["a"]["platforms"], c["b"]["platforms"])
    return "\n".join(lines)


# ---------- page ----------

CSS = """
.cta { border-color: var(--text-primary); }
.cta .eyebrow { color: var(--text-secondary); font-size: 13px; font-weight: 500; }
.cta h2 { font-size: 26px; line-height: 1.2; margin: 6px 0 12px; font-weight: 650; }
.cta p { margin: 0 0 10px; max-width: 760px; }
.cta .why { color: var(--text-secondary); }
.cta .do { font-weight: 550; }
.cta .target { display: inline-flex; gap: 8px; align-items: center; margin: 4px 0 0; padding: 6px 10px; border-radius: 8px;
  background: var(--wash); font-weight: 500; }
.verdicts { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
.score-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
@media (max-width: 900px) { .score-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.metric .label { color: var(--text-secondary); }
.metric .value { font-size: 28px; font-weight: 600; line-height: 1.15; margin-top: 6px; }
.metric .from { color: var(--muted); font-size: 13px; margin-top: 2px; }
.metric .means { color: var(--muted); font-size: 12px; margin-top: 10px; }
.metric .next { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--grid); font-size: 13px; color: var(--text-secondary); }
.chip-v { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; padding: 1px 8px; border-radius: 999px;
  margin-left: 8px; vertical-align: middle; border: 1px solid var(--border); }
.chip-v.better { color: var(--good-ink); }
.chip-v.worse { color: var(--bad-ink); }
.chip-v.same, .chip-v.nodata { color: var(--text-secondary); }
.chip-v .ico { font-size: 10px; }
.chart { position: relative; height: 240px; }
.chart svg { display: block; width: 100%; height: 100%; overflow: visible; }
.chart .gl { stroke: var(--grid); stroke-width: 1; }
.chart .base { stroke: var(--axis); stroke-width: 1; }
.chart text { fill: var(--muted); font-size: 11px; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
.chart .ln { fill: none; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.chart .pt { stroke: var(--surface); stroke-width: 2; }
.chart .hit { fill: transparent; cursor: default; }
.pair { display: grid; grid-template-columns: 64px 1fr; gap: 10px 12px; align-items: center; }
.pair .who { color: var(--text-secondary); font-size: 13px; }
.moves .row { grid-template-columns: minmax(140px, 1.4fr) 64px 64px 1.2fr 72px; }
.moves .row .num { text-align: right; }
.delta-bar { position: relative; height: 10px; }
.delta-bar::before { content: ""; position: absolute; left: 50%; top: -3px; bottom: -3px; width: 1px; background: var(--axis); }
.delta-bar span { position: absolute; top: 0; height: 10px; background: var(--bar-ink); }
.delta-bar span.up { left: 50%; border-radius: 0 4px 4px 0; }
.delta-bar span.down { right: 50%; border-radius: 4px 0 0 4px; }
.door-list { padding-left: 18px; margin: 0; } .door-list li { margin: 8px 0; }
.dh { margin: 0 0 4px; font-size: 14px; }
.tscroll { overflow-x: auto; }
.doors .t { color: var(--muted); font-variant-numeric: tabular-nums; margin-right: 8px; }
.arrow { color: var(--muted); margin: 0 6px; }
.viz-root { --good-ink: #006300; --bad-ink: #d03b3b; --line-a: #a8a69e; }
@media (prefers-color-scheme: dark) { .viz-root { --good-ink: #0ca30c; --bad-ink: #e66767; --line-a: #6f6d67; } }
@media (max-width: 640px) {
  .moves .row { grid-template-columns: minmax(100px, 1fr) 52px 52px 64px; }
  .moves .row .delta-bar, .moves .row .hb { display: none; }
  .pair { grid-template-columns: 52px 1fr; }
  .metric .value { font-size: 22px; }
  .tscroll table { font-size: 13px; }
}
"""

CHART_JS = """
const DATA = __DATA__;
function draw(el) {
  const spec = DATA[el.dataset.chart];
  const W = el.clientWidth, H = el.clientHeight, L = 28, R = 8, T = 10, B = 26;
  const xs = spec.hours, n = xs.length;
  const x = i => L + (n === 1 ? 0 : i * (W - L - R) / (n - 1));
  const y = v => T + (1 - (v - spec.min) / (spec.max - spec.min)) * (H - T - B);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${spec.label}">`;
  for (const t of spec.ticks) s += `<line class="gl" x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}"/><text x="${L - 8}" y="${y(t) + 4}" text-anchor="end">${t}</text>`;
  s += `<line class="base" x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}"/>`;
  const step = W < 480 ? 3 : 2;
  xs.forEach((h, i) => { if (i % step === 0) s += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${h}</text>`; });
  for (const series of spec.series) {
    let d = '', pen = false;
    series.values.forEach((v, i) => {
      if (v === null) { pen = false; return; }
      d += `${pen ? 'L' : 'M'}${x(i)},${y(v)}`; pen = true;
    });
    s += `<path class="ln" d="${d}" stroke="${series.color}"/>`;
    series.values.forEach((v, i) => {
      if (v === null) return;
      const lone = (series.values[i - 1] ?? null) === null && (series.values[i + 1] ?? null) === null;
      s += `<circle class="pt" cx="${x(i)}" cy="${y(v)}" r="${series.emph || lone ? 4 : 3}" fill="${series.color}"/>`;
    });
  }
  xs.forEach((h, i) => {
    const lines = [h].concat(spec.series.map(se => `${se.name}: ${se.values[i] === null ? 'no data' : se.values[i]}`));
    const w = n === 1 ? W : (W - L - R) / (n - 1);
    s += `<rect class="hit" x="${x(i) - w / 2}" y="${T}" width="${w}" height="${H - T - B}" data-tip="${lines.join('&#10;')}"/>`;
  });
  el.innerHTML = s + '</svg>';
}
const charts = [...document.querySelectorAll('[data-chart]')];
charts.forEach(draw);
new ResizeObserver(() => charts.forEach(draw)).observe(document.body);
"""


def chip(verdict: str) -> str:
    icon = {"better": "▲", "worse": "▼", "same": "=", "no data": "–"}[verdict]
    cls = verdict.replace(" ", "")
    return f"<span class='chip-v {cls}'><span class='ico' aria-hidden='true'>{icon}</span>{verdict}</span>"


def render(c: dict) -> str:
    a, b, rows, t = c["a"], c["b"], c["rows"], c["takeaway"]
    an, bn = day_name(a, True), day_name(b, True)
    counts = Counter(r["verdict"] for r in rows)

    # ---------- scorecard ----------
    tiles = []
    for r in rows:
        if r["verdict"] == "no data":
            change, nxt = "", "<div class='next'>no data on one of the days</div>"
        else:
            pct = f"{'+' if r['rel'] > 0 else ''}{round(100 * r['rel'])}%" if r["rel"] is not None else ""
            change = f" ({pct})" if pct else ""
            word = "or more" if r["up"] else "or less"
            nxt = f"<div class='next'>1% better tomorrow: <b>{fmt_target(r['target'], r['kind'])}</b> {word}</div>"
        tiles.append(
            f"<div class='card metric'><div class='label'>{escape(r['label'])}{chip(r['verdict'])}</div>"
            f"<div class='value'>{fmt(r['b'], r['kind'])}</div>"
            f"<div class='from'>{an}: {fmt(r['a'], r['kind'])}{change}</div>"
            f"<div class='means'>{escape(r['means'])}</div>{nxt}</div>"
        )

    # ---------- hour charts ----------
    ha, hb = hours_by_index(a), hours_by_index(b)
    idx = list(range(min(ha | hb), max(ha | hb) + 1))
    labels = [hour_name(i) for i in idx]

    def series(key: str) -> list[dict]:
        def vals(h: dict) -> list:
            return [h[i][key] if i in h and h[i]["seconds"] else None for i in idx]

        return [
            {"name": an, "color": "var(--line-a)", "values": vals(ha), "emph": False},
            {"name": bn, "color": "var(--series-1)", "values": vals(hb), "emph": True},
        ]

    data = {
        "focus": {
            "label": "focus by hour",
            "hours": labels,
            "min": 1,
            "max": 5,
            "ticks": [1, 2, 3, 4, 5],
            "series": series("focus"),
        },
        "rating": {
            "label": "your rating by hour",
            "hours": labels,
            "min": 0,
            "max": 10,
            "ticks": [0, 5, 10],
            "series": series("rating"),
        },
    }
    legend = (
        f"<div class='legend'><span class='key'><span class='swatch' style='background:var(--line-a);height:3px'></span>{an}</span>"
        f"<span class='key'><span class='swatch' style='background:var(--series-1);height:3px'></span>{bn}</span></div>"
    )
    charts = "".join(
        f"<section class='card'><header><h2>{title}</h2>{legend}</header><div class='chart' data-chart='{key}'></div>"
        f"<p class='fine'>{note}</p></section>"
        for key, title, note in (
            ("focus", "Focus by hour", "Agent score for each hour, 1 to 5. Gaps are hours off screen."),
            (
                "rating",
                "Your rating by hour",
                "Your own hourly score from the intent app, 0 to 10. Gaps are hours you did not rate.",
            ),
        )
    )
    hour_rows = "".join(
        f"<tr><td>{h}</td><td class='num'>{fmt(ha[i]['focus'] if i in ha else None, 'number')}</td>"
        f"<td class='num'>{fmt(hb[i]['focus'] if i in hb else None, 'number')}</td>"
        f"<td class='num'>{fmt(ha[i]['rating'] if i in ha else None, 'number')}</td>"
        f"<td class='num'>{fmt(hb[i]['rating'] if i in hb else None, 'number')}</td></tr>"
        for i, h in zip(idx, labels, strict=True)
    )
    hour_table = (
        f"<details><summary>Both charts as a table</summary><table><thead><tr><th>hour</th><th class='num'>focus {an}</th>"
        f"<th class='num'>focus {bn}</th><th class='num'>rating {an}</th><th class='num'>rating {bn}</th></tr></thead>"
        f"<tbody>{hour_rows}</tbody></table></details>"
    )

    # ---------- area mix ----------
    def tall(s: dict) -> str:
        on = s["on_screen"]
        parts = "".join(
            f"<span style='flex:{row['seconds']:.0f};background:{area_var(row['area'])};color:{day_page.ink_on(row['area'])}' "
            f"data-tip='{tip(row['area'], duration(row['seconds']) + ' · ' + str(round(100 * row['seconds'] / on)) + '%')}'>"
            f"{str(round(100 * row['seconds'] / on)) + '%' if row['seconds'] / on >= 0.08 else ''}</span>"
            for row in s["areas"]
        )
        return f"<div class='tall' style='margin:0'>{parts}</div>"

    areas = [x for x in b["area_order"] if any(r["area"] == x for s in (a, b) for r in s["areas"])]
    area_legend = "".join(
        f"<span class='key'><span class='swatch' style='background:{area_var(x)}'></span>{escape(x)}</span>"
        for x in areas
    )
    biggest = max((abs(sb - sa) for _, _, sa, sb in c["moves"]), default=1) or 1
    move_rows = "".join(
        f"<div class='row' data-tip='{tip(name, f'{an}: {duration(sa)}', f'{bn}: {duration(sb)}')}'>"
        f"<span class='name'><span class='dot' style='background:{area_var(area)};margin-right:6px'></span>{escape(name)}</span>"
        f"<span class='num muted'>{duration(sa)}</span><span class='num'>{duration(sb)}</span>"
        f"<span class='delta-bar'><span class='{'up' if sb >= sa else 'down'}' style='width:{50 * abs(sb - sa) / biggest:.1f}%'></span></span>"
        f"<span class='num'>{'+' if sb >= sa else '−'}{duration(abs(sb - sa))}</span></div>"
        for name, area, sa, sb in c["moves"][:10]
    )
    activity_rows = "".join(f"<tr><td>{escape(n)}</td><td>{duration(x)}</td><td>{duration(y)}</td></tr>"
                            for n, x, y in activity_moves(a, b))
    mix = f"""
<section class="card moves">
  <header><h2>Where the time moved</h2><div class="legend">{area_legend}</div></header>
  <div class="pair"><span class="who">{an}</span>{tall(a)}<span class="who">{bn}</span>{tall(b)}</div>
  <div class="group"><div class="row" style="color:var(--muted);font-size:12px"><span>project</span><span class="num">{an}</span>
  <span class="num">{bn}</span><span class="hb"></span><span class="num">change</span></div>{move_rows}</div>
  <p class="fine">The 10 projects whose time changed the most. More time is not better or worse on its own.</p>
</section>"""

    # ---------- parts ----------
    part_rows = []
    for pa, pb in zip(a["parts"], b["parts"], strict=True):
        if not pa["seconds"] and not pb["seconds"]:
            continue

        def pair(key: str, kind: str, pa: dict = pa, pb: dict = pb) -> str:
            return f"{fmt(pa[key], kind)}<span class='arrow'>→</span>{fmt(pb[key], kind)}"

        part_rows.append(
            f"<tr><td style='text-transform:capitalize'>{pa['name']}</td><td class='num'>{duration(pa['seconds'])}"
            f"<span class='arrow'>→</span>{duration(pb['seconds'])}</td><td class='num'>{pair('focus', 'number')}</td>"
            f"<td class='num'>{pair('rating', 'number')}</td><td class='num hide-narrow'>{pair('switches_per_hour', 'number')}</td></tr>"
        )
    parts = (
        f"<section class='card'><header><h2>Parts of the day</h2><span class='muted'>{an} → {bn}</span></header><div class='tscroll'><table><thead><tr>"
        "<th>part</th><th class='num'>on screen</th><th class='num'>focus</th><th class='num'>your rating</th>"
        f"<th class='num hide-narrow'>switches/h</th></tr></thead><tbody>{''.join(part_rows)}</tbody></table></div></section>"
    )

    # ---------- doors ----------
    def doors(s: dict) -> str:
        groups: dict[str, dict] = {}
        for d in s["doors"]:
            g = groups.setdefault(d["before"], {"count": 0, "seconds": 0, "into": Counter()})
            g["count"] += 1
            g["seconds"] += d["seconds"]
            g["into"][d["into"]] += 1
        if not groups:
            return "<p class='muted'>No distraction after work this day.</p>"
        ranked_groups = sorted(groups.items(), key=lambda kv: (-kv[1]["count"], -kv[1]["seconds"]))

        def row(before: str, g: dict) -> str:
            into = ", ".join(name for name, _ in g["into"].most_common(2))
            times = f"{g['count']}\u00d7" if g["count"] > 1 else "1\u00d7"
            return (
                f"<li><b>{escape(before)}</b><span class='arrow'>\u2192</span>{escape(into)}"
                f"<div class='muted' style='font-size:13px'>{times} · {duration(g['seconds'])} of distraction after it</div></li>"
            )

        shown = "".join(row(k, g) for k, g in ranked_groups[:5])
        rest = ranked_groups[5:]
        more = (
            f"<details><summary>{len(rest)} more</summary><ul class='door-list'>{''.join(row(k, g) for k, g in rest)}</ul></details>"
            if rest
            else ""
        )
        total = sum(d["seconds"] for d in s["doors"])
        return (
            f"<p class='muted' style='margin:0 0 8px'>{len(s['doors'])} times, {duration(total)} in all</p>"
            f"<ul class='door-list'>{shown}</ul>{more}"
        )

    door_html = f"""
<section class="card doors">
  <header><h2>What led into distraction</h2><span class="muted">the act right before each stretch</span></header>
  <div class="cols" style="gap:24px"><div><h3 class="dh">{an}</h3>{doors(a)}</div>
  <div><h3 class="dh">{bn}</h3>{doors(b)}</div></div>

</section>"""

    verdict_chips = "".join(
        f"<span class='chip-v {v.replace(' ', '')}' style='margin:0'>{chip_icon} {counts[v]} {v}</span>"
        for v, chip_icon in (("better", "▲"), ("same", "="), ("worse", "▼"))
    )
    title = f"{an} → {bn}"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · 1% better</title><style>{day_page.CSS}{CSS}</style></head>
<body class="viz-root"><div class="wrap">
<header><h1>{escape(title)}</h1>
<p class="sub">1% better every day: {day_name(b)} against {day_name(a)}, on six numbers. A number counts as better when it moved 1% or more the right way.</p>
<div class="verdicts">{verdict_chips}</div></header>
<div class="stack">
<section class="card cta"><div class="eyebrow">One thing for tomorrow</div><h2>{escape(t["title"])}</h2>
<p class="why">{escape(t["why"])}</p><p class="do">{escape(t["action"])}</p><p class="target">{escape(t["target"])}</p></section>
<div class="score-grid">{"".join(tiles)}</div>
<div class="cols">{charts}</div>
{hour_table}
{mix}
<section class="card"><h2>Activities on screen</h2><table><thead><tr><th>Activity</th><th>{an}</th><th>{bn}</th></tr></thead><tbody>{activity_rows}</tbody></table></section>
{parts}
{platforms.compare_card(a["platforms"], b["platforms"], an, bn) if a.get("platforms") and b.get("platforms") else ""}
{door_html}
</div>
<p class="foot">Screen time only, from dayflow. Focus is an agent score per block; your rating is the intent app. Every number is added up by timetrack.py.</p>
</div><div id="tip" role="tooltip"></div>
<script>{day_page.JS}{CHART_JS.replace("__DATA__", json.dumps(data))}</script></body></html>
"""
