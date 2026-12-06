"""draw a summarized day (from timetrack.summarize) as one self-contained html page.

no network, no libraries: html, css and a few lines of js for the hover tooltip.
colors follow the dataviz reference palette: areas take categorical slots 1-4 in a
fixed order (validated light and dark), scores use one gray ramp.
"""

from datetime import date, datetime
from html import escape

import platforms

# categorical slots 1-4, in taxonomy order. idle and unknown are neutral, not series
AREA_SLOT = {"work": 1, "personal work": 2, "personal life": 3, "distraction": 4, "break": 5, "community": 6}

PART_RANGE = {"morning": "4 am - 12 pm", "afternoon": "12 - 5 pm", "evening": "5 - 9 pm", "night": "9 pm - 4 am"}


def duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes}m"
    return f"{minutes // 60}h {minutes % 60:02d}m"


def clock12(ts: int) -> str:
    text = datetime.fromtimestamp(ts).strftime("%I:%M %p").lstrip("0").lower()
    return text.replace(":00 ", " ")


def hour_label(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%I %p").lstrip("0").lower()


def area_var(area: str) -> str:
    slot = AREA_SLOT.get(area)
    return f"var(--series-{slot})" if slot else ("var(--idle)" if area == "idle" else "var(--unknown)")


def ink_on(area: str) -> str:
    # labels inside a fill: near-black on yellow, white elsewhere
    return "var(--ink-on-light)" if area == "distraction" else "#ffffff"


def score_bin(value: float, scale: int) -> int:
    """1-5 step on the gray ramp."""
    if scale == 5:
        return max(1, min(5, round(value)))
    return max(1, min(5, round(value / 2)))


def score_text(value: float | None, scale: int) -> str:
    return f"{value:g}<span class='of'>/{scale}</span>" if value is not None else "<span class='muted'>-</span>"


def tip(*lines: str) -> str:
    return escape("\n".join(line for line in lines if line), quote=True)


CSS = """
.viz-root {
  color-scheme: light;
  --page: #f9f9f7; --surface: #fcfcfb; --text-primary: #0b0b0b; --text-secondary: #52514e; --muted: #898781;
  --grid: #e1e0d9; --axis: #c3c2b7; --border: rgba(11,11,11,0.10); --ink-on-light: #0b0b0b;
  --series-6: #8959b7; --series-1: #2a78d6; --series-2: #eb6834; --series-3: #1baf7a; --series-4: #eda100; --series-5: #e87ba4;
  --idle: #c3c2b7; --unknown: #898781; --bar-ink: #6f6d67; --wash: rgba(11,11,11,0.04);
  --s1: #ecebe6; --s2: #cfcdc5; --s3: #a8a69e; --s4: #6f6d67; --s5: #3a3936;
  --s1-ink: #0b0b0b; --s2-ink: #0b0b0b; --s3-ink: #0b0b0b; --s4-ink: #ffffff; --s5-ink: #ffffff;
}
@media (prefers-color-scheme: dark) {
  .viz-root {
    color-scheme: dark;
    --page: #0d0d0d; --surface: #1a1a19; --text-primary: #f0efec; --text-secondary: #c3c2b7; --muted: #898781;
    --grid: #2c2c2a; --axis: #383835; --border: rgba(255,255,255,0.10); --ink-on-light: #0b0b0b;
    --series-6: #8959b7; --series-1: #3987e5; --series-2: #d95926; --series-3: #199e70; --series-4: #c98500; --series-5: #d55181;
    --idle: #4a4945; --unknown: #6f6d67; --bar-ink: #a8a69e; --wash: rgba(255,255,255,0.04);
    --s1: #262624; --s2: #3d3c39; --s3: #6f6d67; --s4: #a8a69e; --s5: #e1e0d9;
    --s1-ink: #f0efec; --s2-ink: #f0efec; --s3-ink: #ffffff; --s4-ink: #0b0b0b; --s5-ink: #0b0b0b;
  }
}
* { box-sizing: border-box; }
html, body { margin: 0; }
.viz-root { background: var(--page); color: var(--text-primary); min-height: 100vh;
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; -webkit-font-smoothing: antialiased; }
.wrap { max-width: 1120px; margin: 0 auto; padding: 40px 24px 64px; }
h1 { font-size: 28px; line-height: 1.2; margin: 0; font-weight: 650; letter-spacing: -0.01em; }
h2 { font-size: 15px; margin: 0; font-weight: 600; }
.sub { color: var(--text-secondary); margin: 4px 0 0; }
.muted { color: var(--muted); }
.of { color: var(--muted); font-weight: 400; font-size: 0.7em; margin-left: 1px; }
.card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 20px; }
.card > header { display: flex; justify-content: space-between; align-items: baseline; gap: 16px; flex-wrap: wrap; margin-bottom: 16px; }
.stack { display: grid; gap: 16px; margin-top: 24px; }
/* a grid child would grow to fit the wide timeline: let it shrink and scroll inside */
.stack > *, .cols > *, .tiles > * { min-width: 0; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-top: 24px; }
.tile .label { color: var(--text-secondary); }
.tile .value { font-size: 30px; font-weight: 600; line-height: 1.15; margin-top: 6px; }
.tile .note { color: var(--muted); margin-top: 4px; font-size: 13px; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; color: var(--text-secondary); font-size: 13px; }
.key { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 10px; height: 10px; border-radius: 50%; flex: none; display: inline-block; }
.swatch { width: 18px; height: 10px; border-radius: 3px; flex: none; display: inline-block; }

/* timeline */
.tl-scroll { overflow-x: auto; margin: 0 -4px; padding: 0 4px; }
.tl { min-width: 680px; display: grid; grid-template-columns: 112px 1fr; row-gap: 6px; }
.lane-name { color: var(--text-secondary); font-size: 13px; display: flex; align-items: center; gap: 6px; padding-right: 12px; white-space: nowrap; }
.track { position: relative; height: 24px; border-radius: 4px; background-color: var(--wash);
  background-image: linear-gradient(to right, var(--grid) 1px, transparent 1px); background-size: var(--hour-w) 100%; }
.block { position: absolute; top: 3px; height: 18px; border-radius: 3px; min-width: 2px; cursor: default; outline-offset: 2px; }
.block:hover, .block:focus-visible { filter: brightness(1.12); }
.off { position: absolute; top: 0; bottom: 0; background: repeating-linear-gradient(135deg, transparent 0 5px, var(--grid) 5px 6px); }
.off-label { position: absolute; top: 4px; font-size: 11px; color: var(--muted); white-space: nowrap; transform: translateX(-50%); }
.axis { position: relative; height: 20px; border-top: 1px solid var(--axis); }
.tick { position: absolute; top: 3px; font-size: 11px; color: var(--muted); transform: translateX(-50%); white-space: nowrap; font-variant-numeric: tabular-nums; }
.tick.first { transform: none; }
.tick.last { transform: translateX(-100%); }
.strip-gap { height: 6px; }
.cal { position: absolute; top: 2px; height: 20px; border-radius: 4px; display: flex; align-items: center; padding: 0 6px;
  font-size: 11px; white-space: nowrap; cursor: default; min-width: 2px; overflow: hidden; }
.cal.plan { border: 1px solid var(--axis); background: var(--surface); color: var(--text-secondary); }
.cal.meet { background: var(--text-secondary); color: var(--surface); font-weight: 600; }
/* after the colors above, so it wins */
.cal.nolabel { color: transparent; }
.lane-name.cal-name { color: var(--muted); }
.cell { position: absolute; top: 0; height: 24px; border-radius: 3px; display: flex; align-items: center; justify-content: center;
  font-size: 12px; font-weight: 600; font-variant-numeric: tabular-nums; cursor: default; }
.cell.none { background: transparent; color: var(--muted); font-weight: 400; }
.scale { display: flex; align-items: center; gap: 2px; font-size: 12px; color: var(--muted); }
.scale i { width: 14px; height: 10px; border-radius: 2px; display: inline-block; }

/* parts of the day */
.parts { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; }
.part h3 { margin: 0; font-size: 15px; font-weight: 600; text-transform: capitalize; }
.part .range { color: var(--muted); font-size: 13px; }
.part .value { font-size: 24px; font-weight: 600; margin: 10px 0 8px; }
.part .scores { display: flex; gap: 16px; margin-top: 12px; }
.part .scores div { display: grid; }
.part .scores b { font-size: 18px; font-weight: 600; }
.part .scores span.k { color: var(--text-secondary); font-size: 12px; white-space: nowrap; }
.part .mostly { color: var(--text-secondary); font-size: 13px; margin-top: 10px; }
.part.quiet { color: var(--muted); }
.thin { display: flex; gap: 2px; height: 8px; }
.thin span { border-radius: 4px; min-width: 2px; }

/* where it went */
.cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; align-items: start; }
.tall { display: flex; gap: 2px; height: 28px; margin-bottom: 12px; }
.tall span { border-radius: 4px; display: flex; align-items: center; padding-left: 8px; font-size: 12px; font-weight: 600; min-width: 2px; overflow: visible; white-space: nowrap; }
.group { margin-top: 20px; }
.group-head { display: flex; justify-content: space-between; font-weight: 600; margin-bottom: 6px; }
.row { display: grid; grid-template-columns: minmax(120px, 1.1fr) 2fr 64px; align-items: center; gap: 12px; padding: 3px 0; }
.row .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-secondary); }
.row .num { text-align: right; font-variant-numeric: tabular-nums; }
.bar { height: 10px; border-radius: 0 4px 4px 0; min-width: 2px; }
.row .extra { color: var(--muted); font-size: 12px; text-align: right; }
.tags .row { grid-template-columns: 96px 2fr 64px 44px; }
.fine { color: var(--muted); font-size: 13px; margin: 12px 0 0; }

/* acts table */
table { width: 100%; border-collapse: collapse; }
th { text-align: left; font-weight: 500; color: var(--muted); font-size: 12px; padding: 0 12px 8px 0; border-bottom: 1px solid var(--grid); }
td { padding: 8px 12px 8px 0; border-bottom: 1px solid var(--grid); vertical-align: top; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; padding-right: 0; padding-left: 12px; white-space: nowrap; }
td .act { display: flex; gap: 8px; align-items: baseline; }
td .act .dot { position: relative; top: 1px; }
.chip { display: inline-block; font-size: 12px; color: var(--text-secondary); border: 1px solid var(--border); border-radius: 999px; padding: 0 7px; margin: 0 4px 2px 0; }
details { margin-top: 12px; }
summary { cursor: pointer; color: var(--text-secondary); }
.questions li { margin: 4px 0; }
.foot { color: var(--muted); font-size: 13px; margin-top: 24px; }

#tip { position: fixed; z-index: 10; pointer-events: none; max-width: 320px; padding: 8px 10px; border-radius: 8px;
  background: var(--text-primary); color: var(--surface); font-size: 13px; line-height: 1.4; white-space: pre-line;
  box-shadow: 0 4px 16px rgba(0,0,0,0.18); opacity: 0; transition: opacity 80ms; }
#tip.on { opacity: 1; }
@media (max-width: 640px) {
  .wrap { padding: 24px 14px 48px; }
  h1 { font-size: 24px; }
  .tick.odd { display: none; }
  .row { grid-template-columns: minmax(96px, 1fr) 1.4fr 56px; }
  .tags .row { grid-template-columns: 80px 1.4fr 56px 40px; }
  .hide-narrow { display: none; }
  .tile .value { font-size: 24px; }
  .card { padding: 16px; }
}
"""

JS = """
const tip = document.getElementById('tip');
function show(el, x, y) {
  tip.textContent = el.dataset.tip; tip.classList.add('on');
  const r = tip.getBoundingClientRect();
  let left = x + 14, top = y + 14;
  if (left + r.width > innerWidth - 8) left = x - r.width - 14;
  if (top + r.height > innerHeight - 8) top = y - r.height - 14;
  tip.style.left = Math.max(8, left) + 'px'; tip.style.top = Math.max(8, top) + 'px';
}
document.addEventListener('pointermove', e => {
  const el = e.target.closest('[data-tip]');
  if (el) show(el, e.clientX, e.clientY); else tip.classList.remove('on');
});
document.addEventListener('focusin', e => {
  const el = e.target.closest('[data-tip]');
  if (!el) return;
  const r = el.getBoundingClientRect(); show(el, r.left, r.bottom);
});
document.addEventListener('focusout', () => tip.classList.remove('on'));
document.addEventListener('keydown', e => { if (e.key === 'Escape') tip.classList.remove('on'); });
// a calendar label shows only where it fits whole: measured, never cut
function fitLabels() {
  document.querySelectorAll('.cal').forEach(el => {
    el.classList.remove('nolabel');
    if (el.scrollWidth > el.clientWidth) el.classList.add('nolabel');
  });
}
fitLabels();
addEventListener('resize', fitLabels);
"""


def render(s: dict) -> str:
    day = date.fromisoformat(s["day"])
    title = f"{day.strftime('%A, %B')} {day.day}"
    t0 = s["hours"][0]["start"]
    t1 = s["hours"][-1]["start"] + 3600
    span = t1 - t0

    def pct(ts: float) -> float:
        return round(100 * (ts - t0) / span, 3)

    hour_w = f"{100 * 3600 / span:.4f}%"
    lanes = [a for a in s["area_order"] if any(row["area"] == a for row in s["areas"])]
    on = s["on_screen"]

    # ---------- tiles ----------
    agent_share = round(100 * s["agents"] / s["active"]) if s["active"] else 0
    tiles = [
        ("on screen", duration(on), f"{clock12(s['first'])} to {clock12(s['last'])}"),
        ("focus", score_text(s["focus"], 5), "agent score, 1 to 5"),
        (
            "your rating",
            score_text(s["rating"], 10),
            f"intent app, {s['rated_hours']} hours rated"
            if s["rated_hours"]
            else "no intent ratings saved for this day",
        ),
        ("with agents", duration(s["agents"]), f"{agent_share}% of active time"),
    ]
    if quality := s.get("productivity"):
        from productivity import evidence
        tiles.append(("laptop-time quality", score_text(quality["score"], 100), evidence(quality)))
    tiles_html = "".join(
        f"<div class='card tile'><div class='label'>{escape(label)}</div><div class='value'>{value}</div>"
        f"<div class='note'>{escape(note)}</div></div>"
        for label, value, note in tiles
    )

    # ---------- timeline ----------
    rows = []
    gap_html = "".join(
        f"<div class='off' style='left:{pct(g['start'])}%;width:{pct(g['end']) - pct(g['start'])}%'></div>"
        for g in s["gaps"]
    )

    def cal_lane(events: list[dict], kind: str, label: str, focus: bool) -> None:
        items = []
        for e in events:
            start, end = max(e["start"], t0), min(e["end"], t1)
            if end <= start:
                continue
            width = pct(end) - pct(start)
            extra = ""
            if focus:
                extra = (
                    f"focus during {e['focus_during']:g}/5"
                    if e.get("focus_during") is not None
                    else "nothing scored during"
                ) + (f" · hour after {e['focus_after']:g}/5" if e.get("focus_after") is not None else "")
            text = tip(e["title"], f"{clock12(e['start'])} to {clock12(e['end'])}", extra)
            items.append(
                f"<div class='cal {kind}' tabindex='0' data-tip='{text}' aria-label='{text}' "
                f"style='left:{pct(start)}%;width:max(2px,calc({width}% - 2px))'>{escape(e['title'])}</div>"
            )
        rows.append(
            f"<div class='lane-name cal-name'>{label}</div>"
            f"<div class='track' style='--hour-w:{hour_w};background-color:transparent'>{''.join(items)}</div>"
        )

    reported_card = ""
    if s.get("reported"):
        cal_lane(s["reported"], "meet", "your account", False)
        items = "".join(
            f"<li><strong>{clock12(e['start'])} to {clock12(e['end'])}</strong> · {escape(e['title'])}"
            f" <small>({escape(', '.join([e['area'], *filter(None, (e.get('project'), e.get('activity'), e.get('subactivity'))), *e['tags']]))})</small></li>"
            for e in s["reported"]
        )
        reported_card = (
            f"<section class='card'><header><h2>Your account</h2>"
            f"<span>About {duration(s['reported_seconds'])}</span></header><ul>{items}</ul>"
            f"<p>Approximate times. Work including your account totals about "
            f"<strong>{duration(s['work_including_reported'])}</strong>, counting overlaps once.</p></section>"
        )
    if s.get("plan"):
        cal_lane(s["plan"], "plan", "your plan", False)
    if s.get("meetings"):
        cal_lane(s["meetings"], "meet", "meetings", True)
    if s.get("plan") or s.get("meetings"):
        rows.append("<div class='strip-gap'></div><div class='strip-gap'></div>")

    for i, lane in enumerate(lanes):
        blocks = []
        for b in s["blocks"]:
            if b["area"] != lane:
                continue
            focus = f"focus {b['focus']:g}/5" if b["focus"] is not None else ""
            where = f"{lane}: {b['project']}" if b["project"] else lane
            text = tip(
                b["act"],
                f"{clock12(b['start'])} to {clock12(b['end'])} · {duration(b['seconds'])}",
                where,
                " · ".join(x for x in (", ".join(b["tags"]), focus) if x),
            )
            blocks.append(
                f"<div class='block' tabindex='0' role='img' aria-label='{text}' data-tip='{text}' "
                f"style='left:{pct(b['start'])}%;width:max(2px,calc({pct(b['end']) - pct(b['start'])}% - 2px));"
                f"background:{area_var(lane)}'></div>"
            )
        labels = ""
        if i == 0:
            labels = "".join(
                f"<div class='off-label' style='left:{(pct(g['start']) + pct(g['end'])) / 2}%'>off {duration(g['end'] - g['start'])}</div>"
                for g in s["gaps"]
                if pct(g["end"]) - pct(g["start"]) >= 6
            )
        name = escape(lane)
        rows.append(
            f"<div class='lane-name'><span class='swatch' style='background:{area_var(lane)}'></span>{name}</div>"
            f"<div class='track' style='--hour-w:{hour_w}'>{gap_html}{labels}{''.join(blocks)}</div>"
        )

    ticks = []
    for n, h in enumerate(s["hours"] + [{"start": t1}]):
        cls = "tick first" if n == 0 else ("tick odd" if n % 2 else "tick")
        if n == len(s["hours"]):
            cls = "tick last"
        ticks.append(f"<span class='{cls}' style='left:{pct(h['start'])}%'>{hour_label(h['start'])}</span>")
    rows.append(f"<div></div><div class='axis'>{''.join(ticks)}</div>")

    def strip(key: str, scale: int, label: str) -> str:
        cells = []
        for h in s["hours"]:
            value = h[key]
            left, width = pct(h["start"]), 100 * 3600 / span
            hour = f"{hour_label(h['start'])} · {duration(h['seconds'])} on screen"
            if value is None:
                why = "no rating" if key == "rating" else "nothing to score"
                cells.append(
                    f"<div class='cell none' style='left:{left}%;width:calc({width}% - 2px)' data-tip='{tip(hour, why)}'>-</div>"
                )
                continue
            step = score_bin(value, scale)
            extra = f"{h['switches']} switches" if key == "focus" else ""
            text = tip(hour, f"{label} {value:g}/{scale}", extra)
            cells.append(
                f"<div class='cell' tabindex='0' style='left:{left}%;width:calc({width}% - 2px);background:var(--s{step});"
                f"color:var(--s{step}-ink)' data-tip='{text}' aria-label='{text}'>{value:g}</div>"
            )
        return f"<div class='lane-name'>{escape(label)}</div><div class='track' style='background:none'>{''.join(cells)}</div>"

    rows.append("<div class='strip-gap'></div><div class='strip-gap'></div>")
    rows.append(strip("focus", 5, "focus"))
    rows.append(strip("rating", 10, "your rating"))

    scale_legend = (
        "<span class='key scale'>score: low <i style='background:var(--s1)'></i><i style='background:var(--s2)'></i>"
        "<i style='background:var(--s3)'></i><i style='background:var(--s4)'></i><i style='background:var(--s5)'></i> high</span>"
    )
    block_rows = "".join(
        f"<tr><td>{clock12(b['start'])} to {clock12(b['end'])}</td><td>{escape(b['act'])}</td><td>{escape(b['area'])}</td>"
        f"<td>{escape(b['project'])}</td><td>{escape(' / '.join(filter(None, (b.get('activity'), b.get('subactivity')))))}</td><td>{escape(', '.join(b['tags']))}</td>"
        f"<td class='num'>{format(b['focus'], 'g') if b['focus'] is not None else '-'}</td><td class='num'>{duration(b['seconds'])}</td></tr>"
        for b in s["blocks"]
    )
    timeline = f"""
<section class="card">
  <header><div><h2>The day</h2><p class="sub">One lane for each area. Hover a block to see the act. Striped bands are time off screen.</p></div>
  <div class="legend">{scale_legend}</div></header>
  <div class="tl-scroll"><div class="tl">{"".join(rows)}</div></div>
  <details><summary>Timeline as a table ({len(s["blocks"])} blocks)</summary>
  <table><thead><tr><th>time</th><th>act</th><th>area</th><th>project</th><th>activity</th><th>tags</th><th class="num">focus</th><th class="num">length</th></tr></thead>
  <tbody>{block_rows}</tbody></table></details>
</section>"""

    # ---------- parts ----------
    part_cards = []
    for part in s["parts"]:
        rng = PART_RANGE[part["name"]]
        if not part["seconds"]:
            part_cards.append(
                f"<div class='card part quiet'><h3>{part['name']}</h3><div class='range'>{rng}</div>"
                f"<div class='value'>off screen</div></div>"
            )
            continue
        thin = "".join(
            f"<span style='flex:{sec:.0f};background:{area_var(a)}' data-tip='{tip(a, duration(sec))}'></span>"
            for a, sec in part["areas"].items()
        )
        switches = (
            f"<div><b>{part['switches_per_hour']:g}</b><span class='k'>switches/h</span></div>"
            if part["switches_per_hour"] is not None
            else ""
        )
        part_cards.append(
            f"<div class='card part'><h3>{part['name']}</h3><div class='range'>{rng}</div>"
            f"<div class='value'>{duration(part['seconds'])}</div><div class='thin'>{thin}</div>"
            f"<div class='scores'><div><b>{score_text(part['focus'], 5)}</b><span class='k'>focus</span></div>"
            f"<div><b>{score_text(part['rating'], 10)}</b><span class='k'>you</span></div>{switches}</div>"
            f"<div class='mostly'>Mostly: {escape(part['top'] or '-')}</div></div>"
        )
    parts = f"<section><h2 style='margin:0 0 12px'>Parts of the day</h2><div class='parts'>{''.join(part_cards)}</div></section>"

    # ---------- where it went ----------
    tall = "".join(
        f"<span style='flex:{row['seconds']:.0f};background:{area_var(row['area'])};color:{ink_on(row['area'])}' "
        f"data-tip='{tip(row['area'], duration(row['seconds']) + ' · ' + str(round(100 * row['seconds'] / on)) + '%')}'>"
        f"{str(round(100 * row['seconds'] / on)) + '%' if row['seconds'] / on >= 0.08 else ''}</span>"
        for row in s["areas"]
    )
    tall_legend = "".join(
        f"<span class='key'><span class='swatch' style='background:{area_var(r['area'])}'></span>{escape(r['area'])}</span>"
        for r in s["areas"]
    )
    biggest = max((sec for r in s["areas"] for _, sec in r["projects"]), default=1)
    groups = []
    for r in s["areas"]:
        if not r["projects"]:
            continue
        items = "".join(
            f"<div class='row' data-tip='{tip(r['area'] + ': ' + name, duration(sec))}'><span class='name'>{escape(name)}</span>"
            f"<span class='bar' style='width:{100 * sec / biggest:.1f}%;background:{area_var(r['area'])}'></span>"
            f"<span class='num'>{duration(sec)}</span></div>"
            for name, sec in r["projects"][:8]
        )
        more = f"<div class='fine'>+{len(r['projects']) - 8} more in the table</div>" if len(r["projects"]) > 8 else ""
        groups.append(
            f"<div class='group'><div class='group-head'><span class='key'><span class='dot' style='background:{area_var(r['area'])}'></span>"
            f"{escape(r['area'])}</span><span>{duration(r['seconds'])}</span></div>{items}{more}</div>"
        )
    where = f"""
<section class="card">
  <header><h2>Where it went</h2></header>
  <div class="tall" role="img" aria-label="{tip(", ".join(f"{r['area']} {duration(r['seconds'])}" for r in s["areas"]))}">{tall}</div>
  <div class="legend">{tall_legend}</div>
  {"".join(groups)}
</section>"""

    activity_rows = "".join(
        f"<tr><th>{escape(row['activity'])}</th><td>{duration(row['seconds']).replace(' ', '&nbsp;')}</td><td>"
        + ", ".join(f"{escape(name)} {duration(sec)}" for name, sec in row["children"] if name != "unspecified" or len(row["children"]) > 1)
        + "<details><summary>By area and project</summary>"
        + "<br>".join(escape(" / ".join(filter(None, path))) + " · " + duration(sec) for path, sec in row["contexts"])
        + "</details></td></tr>"
        for row in s.get("activities", [])
    )
    top_tag = max((sec for _, sec in s["tags"]), default=1)
    active = s["active"] or 1
    tag_rows = "".join(
        f"<div class='row' data-tip='{tip(tag, duration(sec) + ' · ' + str(round(100 * sec / active)) + '% of active time')}'>"
        f"<span class='name'>{escape(tag)}</span><span class='bar' style='width:{100 * sec / top_tag:.1f}%;background:var(--bar-ink)'></span>"
        f"<span class='num'>{duration(sec)}</span><span class='extra'>{round(100 * sec / active)}%</span></div>"
        for tag, sec in s["tags"]
    )
    tags = f"""
<section class="card tags">
  <header><h2>Tags</h2><span class="muted">share of active time</span></header>
  {tag_rows}
  <p class="fine">A block can have up to 3 tags, so the tags add up to more than the day.</p>
</section>"""

    # ---------- acts ----------
    def act_row(a: dict) -> str:
        chips = "".join(f"<span class='chip'>{escape(t)}</span>" for t in a["tags"])
        return (
            f"<tr><td><div class='act'><span class='dot' style='background:{area_var(a['area'])}' title='{escape(a['area'])}'></span>"
            f"<span>{escape(a['act'])}</span></div></td><td class='hide-narrow'>{escape(a['project'] or a['area'])}</td>"
            f"<td class='hide-narrow'>{chips}</td><td class='num'>{format(a['focus'], 'g') if a['focus'] is not None else '-'}</td>"
            f"<td class='num'>{duration(a['seconds'])}</td></tr>"
        )

    head = (
        "<thead><tr><th>act</th><th class='hide-narrow'>project</th><th class='hide-narrow'>tags</th>"
        "<th class='num'>focus</th><th class='num'>time</th></tr></thead>"
    )
    shown, rest = s["acts"][:12], s["acts"][12:]
    rest_html = (
        f"<details><summary>{len(rest)} more acts</summary><table>{head}<tbody>{''.join(act_row(a) for a in rest)}</tbody></table></details>"
        if rest
        else ""
    )
    acts = f"""
<section class="card">
  <header><h2>Top acts</h2><span class="muted">{len(s["acts"])} acts</span></header>
  <table>{head}<tbody>{"".join(act_row(a) for a in shown)}</tbody></table>{rest_html}
</section>"""

    meetings = ""
    if s.get("meetings"):

        def fscore(v: float | None) -> str:
            return format(v, "g") if v is not None else "-"

        mrows = "".join(
            f"<tr><td>{escape(m['title'])}</td><td>{clock12(m['start'])} to {clock12(m['end'])}</td>"
            f"<td class='num'>{duration(m['end'] - m['start'])}</td><td class='num'>{fscore(m['focus_during'])}</td>"
            f"<td class='num'>{fscore(m['focus_after'])}</td></tr>"
            for m in s["meetings"]
        )
        meetings = f"""
<section class="card">
  <header><h2>Meetings and focus</h2><span class="muted">day focus {fscore(s["focus"])}/5</span></header>
  <table><thead><tr><th>meeting</th><th>time</th><th class="num">length</th><th class="num">focus during</th>
  <th class="num">hour after</th></tr></thead><tbody>{mrows}</tbody></table>
  <p class="fine">From your calendar. Focus is the agent score of what dayflow saw on screen in that time.</p>
</section>"""

    questions = ""
    if s["questions"] or s.get("break_hints"):
        parts_q = []
        if s.get("break_hints"):
            items = "".join(
                f"<li>{clock12(h['start'])} to {clock12(h['end'])} · {duration(h['seconds'])} · {escape(', '.join(h['acts']))}"
                + (f" <span class='muted'>(your plan said: {escape(', '.join(h['plan']))})</span>" if h["plan"] else "")
                + "</li>"
                for h in s["break_hints"]
            )
            parts_q.append(
                "<p class='sub' style='margin:0 0 8px'>Were these breaks? A break has no focus score and is not a distraction.</p>"
                f"<ul>{items}</ul>"
            )
        if s["questions"]:
            items = "".join(f"<li>{escape(q)}</li>" for q in s["questions"])
            parts_q.append(
                f"<p class='sub' style='margin:12px 0 8px'>Which area and project are these?</p><ul>{items}</ul>"
            )
        questions = (
            "<section class='card questions'><header><h2>Please tell me</h2></header>" + "".join(parts_q) + "</section>"
        )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · where the time went</title><style>{CSS}</style></head>
<body class="viz-root"><div class="wrap">
<header><h1>{escape(title)}</h1>
<p class="sub">{duration(on)} on screen, {clock12(s["first"])} to {clock12(s["last"])}. Screen time only: dayflow does not see the phone or time away from the mac.</p></header>
<div class="tiles">{tiles_html}</div>
<div class="stack">
{reported_card}
{timeline}
{meetings}
{parts}
<div class="cols">{where}{tags}</div>
<section class="card"><h2>Activities on screen</h2><table><thead><tr><th>Activity</th><th>Total</th><th>Subactivities</th></tr></thead><tbody>{activity_rows}</tbody></table></section>
{platforms.card(s["platforms"], clock12) if s.get("platforms") else ""}
{acts}
{questions}
</div>
<p class="foot">Focus is an agent score for each block (1 to 5, see taxonomy.md). Your rating is the hourly score from the intent app (0 to 10). Every number is added up by timetrack.py from dayflow's records.</p>
</div><div id="tip" role="tooltip"></div><script>{JS}</script></body></html>
"""
