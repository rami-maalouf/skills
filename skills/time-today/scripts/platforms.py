"""recorded time per platform (x, linkedin, instagram, youtube, slack, beeper).

two sources, one per kind of use:
- mac apps (slack, beeper): apple screen time, the /app/usage stream in knowledgeC.db. the app that runs
  this script needs full disk access. screen time keeps about 4 weeks, so each day is saved as screentime.json
- websites: the platform logger (planning/time-tracking/automations/platform-logger), one tick every 5 seconds
  in ~/Library/Application Support/time-tracking/platforms/<day>.tsv: time, seconds, idle seconds, app, host
  (outside ~/Documents: macos blocks launchd jobs there. override with PLATFORM_LOG_DIR)

a platform with no source for the day says "not tracked", never a guess.
"""

import json
import os
import sqlite3
from datetime import date, datetime, time, timedelta
from html import escape
from pathlib import Path

LOG_DIR = Path(os.environ.get("PLATFORM_LOG_DIR") or Path.home() / "Library/Application Support/time-tracking/platforms").expanduser()
KNOWLEDGE = Path.home() / "Library/Application Support/Knowledge/knowledgeC.db"
COCOA_EPOCH = 978307200  # seconds from 1970 to 2001, the start of apple's clock

IDLE_LIMIT = 120  # a tick with more idle time than this is away from the mac
VIDEO_IDLE_LIMIT = 30 * 60  # watching a video needs no input
VIDEO_PLATFORMS = {"youtube"}

BROWSERS = {
    "com.officecommun.search",
    "app.zen-browser.zen",
    "company.thebrowser.dia",
    "com.brave.Browser",
    "com.google.Chrome",
    "company.thebrowser.Browser",
    "com.apple.Safari",
}

# name, mac app bundle ids (screen time), website hosts (logger). order is the order shown.
PLATFORMS = [
    ("x", (), ("x.com", "twitter.com", "pro.x.com")),
    ("linkedin", (), ("linkedin.com",)),
    ("instagram", (), ("instagram.com",)),
    ("youtube", (), ("youtube.com", "studio.youtube.com", "m.youtube.com")),
    ("slack", ("com.tinyspeck.slackmacgap",), ("app.slack.com",)),
    ("beeper", ("com.automattic.beeper.desktop",), ("chat.beeper.com",)),
]


def platform_of_host(host: str) -> str | None:
    for name, _, hosts in PLATFORMS:
        if any(host == h or host.endswith("." + h) for h in hosts):
            return name
    return None


def read_screen_time(start: int, end: int) -> dict | None:
    """app -> seconds in front between start and end (unix). None when screen time cannot be read."""
    try:
        con = sqlite3.connect(f"file:{KNOWLEDGE}?mode=ro", uri=True)
        rows = con.execute(
            "select ZVALUESTRING, ZSTARTDATE + ?, ZENDDATE + ? from ZOBJECT "
            "where ZSTREAMNAME = '/app/usage' and ZENDDATE + ? > ? and ZSTARTDATE + ? < ?",
            (COCOA_EPOCH, COCOA_EPOCH, COCOA_EPOCH, start, COCOA_EPOCH, end),
        ).fetchall()
        first = con.execute("select min(ZSTARTDATE) + ? from ZOBJECT where ZSTREAMNAME = '/app/usage'", (COCOA_EPOCH,))
        oldest = first.fetchone()[0]
        con.close()
    except sqlite3.Error:
        return None
    if oldest is None or oldest > start:
        return None  # screen time does not reach back to the start of this day
    apps: dict[str, float] = {}
    for app, a, b in rows:
        if app:
            apps[app] = apps.get(app, 0) + max(0, min(b, end) - max(a, start))
    return {k: round(v) for k, v in sorted(apps.items(), key=lambda kv: -kv[1])}


def screen_time(folder: Path, start: int, end: int, now: float) -> dict | None:
    """apps for the day: read fresh while screen time still has the day, else the saved copy."""
    path = folder / "screentime.json"
    saved = json.loads(path.read_text()) if path.exists() else None
    day = date.fromisoformat(folder.name)
    legacy_window = [int(datetime.combine(d, time(4)).timestamp()) for d in (day, day + timedelta(days=1))]
    if saved and saved.get("window", legacy_window) != [start, end]:
        saved = None
    fresh = read_screen_time(start, end)
    if fresh is not None:
        complete = now >= end
        # a complete saved day is never replaced by a later, smaller read
        if not (saved and saved.get("complete") and sum(saved["apps"].values()) > sum(fresh.values())):
            folder.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"source": "screen time /app/usage", "complete": complete, "window": [start, end], "apps": fresh}, indent=1))
            return fresh
    if saved:
        return saved["apps"]
    return None


def logger_ticks(day: str) -> list[tuple[int, float, int, str, str, str]] | None:
    path = LOG_DIR / f"{day}.tsv"
    if not path.exists():
        return None
    ticks = []
    for line in path.read_text().splitlines():
        parts = line.split("\t")
        if len(parts) in (5, 6):
            t, step, idle, app, host = parts[:5]
            status = parts[5] if len(parts) == 6 else "legacy_blank"
            try:
                ticks.append((int(t), float(step), int(idle), app, host, status))
            except ValueError:
                continue
    return ticks


def collect(day: str, folder: Path, start: int, end: int, now: float) -> dict:
    apps = screen_time(folder, start, end, now)
    # the logger keeps its physical files on the original 4 am boundary.
    file_day = (datetime.fromtimestamp(start) - timedelta(hours=4)).date()
    last_file = (datetime.fromtimestamp(end - 1) - timedelta(hours=4)).date()
    ticks = []
    while file_day <= last_file:
        ticks.extend(t for t in logger_ticks(file_day.isoformat()) or [] if start <= t[0] < end)
        file_day += timedelta(days=1)
    web: dict[str, float] = {}
    unread = 0.0  # active time in a browser whose tab the logger could not read
    browser_seconds = 0.0
    gaps = {}
    for _, step, idle, app, host, status in ticks:
        if app in BROWSERS and idle <= VIDEO_IDLE_LIMIT:
            browser_seconds += step
            if not host and status != "internal_page":
                unread += step
                key = (app, status)
                gaps[key] = gaps.get(key, 0) + step
        name = platform_of_host(host) if host else None
        if name:
            limit = VIDEO_IDLE_LIMIT if name in VIDEO_PLATFORMS else IDLE_LIMIT
            if idle <= limit:
                web[name] = web.get(name, 0) + step
    rows = []
    for name, bundles, _ in PLATFORMS:
        app_s = sum(apps.get(b, 0) for b in bundles) if apps is not None and bundles else None
        web_s = round(web.get(name, 0)) if ticks else None
        known = [v for v in (app_s, web_s) if v is not None]
        rows.append(
            {
                "name": name,
                "app": app_s,
                "web": web_s,
                "seconds": sum(known) if known else None,
                # a total is complete only when every source this platform can use was read
                "complete": (app_s is not None or not bundles) and web_s is not None and not unread,
                "partial_web": bool(unread),
            }
        )
    return {
        "rows": rows,
        "web_from": ticks[0][0] if ticks else None,
        "unread": round(unread),
        "browser_seconds": round(browser_seconds),
        "gaps": [{"app": app, "status": status, "seconds": round(seconds)}
                 for (app, status), seconds in sorted(gaps.items(), key=lambda item: -item[1])],
        "screen_time": apps is not None,
    }


# ---------- output ----------


def _duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    return f"{minutes}m" if minutes < 60 else f"{minutes // 60}h {minutes % 60:02d}m"


def _cell(row: dict) -> str:
    if row["seconds"] is None:
        return "not tracked"
    if row.get("partial_web") and not row["seconds"]:
        return "none recorded (website coverage incomplete)"
    text = _duration(row["seconds"])
    if row["app"] is not None and row["web"]:
        text += f" (app {_duration(row['app'])}, web {_duration(row['web'])})"
    if row.get("partial_web"):
        if row["app"] is not None and not row["web"]:
            return text + " in the Mac app (website coverage incomplete)"
        return text + " recorded (website coverage incomplete)"
    if not row["complete"]:
        text += " (app only, websites not tracked)" if row["app"] is not None else " (website only, app unavailable)"
    return text


def notes(p: dict, clock12) -> list[str]:
    out = []
    if p["web_from"] is None:
        out.append("websites: not tracked this day (the logger started on 2026-11-12)")
    else:
        out.append(f"websites: from {clock12(p['web_from'])}, by the platform logger")
    total = p.get("browser_seconds", 0)
    if total:
        covered = total - p["unread"]
        out.append(f"identified {_duration(covered)} of {_duration(total)} sampled browser time "
                   f"({covered / total:.1%}, includes known browser-internal pages)")
    names = {"com.officecommun.search": "Search", "app.zen-browser.zen": "Zen",
             "company.thebrowser.dia": "Dia", "com.google.Chrome": "Chrome",
             "com.brave.Browser": "Brave", "company.thebrowser.Browser": "Arc", "com.apple.Safari": "Safari"}
    reasons = {"legacy_blank": "no reason recorded", "hidden_tab": "tab hidden by browser",
               "app_changed": "app switched during sample", "no_window": "no browser window",
               "unsupported": "no supported tab reader", "no_address": "no readable web address",
               "permission_denied": "automation permission denied", "read_error": "reader failed",
               "timeout": "reader timed out"}
    if p.get("unread"):
        out.append(f"unattributed browser time: {_duration(p['unread'])}. Website totals cover identified samples only")
        for gap in p.get("gaps", []):
            out.append(f"{names.get(gap['app'], gap['app'])}: {_duration(gap['seconds'])} "
                       f"({reasons.get(gap['status'], 'unidentified tab')})")
    out.append("mac apps: apple screen time" if p["screen_time"] else "mac apps: screen time has no data for this day")
    return out


def markdown(p: dict, clock12) -> list[str]:
    lines = ["", "**platforms** (Mac apps from Screen Time, websites sampled every 5 seconds)"]
    lines += [f"- {r['name']}: {_cell(r)}" for r in p["rows"]]
    lines += [f"_{n}_" for n in notes(p, clock12)]
    return lines


def card(p: dict, clock12) -> str:
    rows = "".join(
        f"<tr><td>{escape(r['name'])}</td>"
        f"<td class='num'>{escape(_cell(r))}</td>"
        f"<td class='num hide-narrow'>{_duration(r['app']) if r['app'] is not None else '<span class=muted>-</span>'}</td>"
        f"<td class='num hide-narrow'>{escape(_duration(r['web'])) if r['web'] is not None and (r['web'] or not r.get('partial_web')) else '<span class=muted>-</span>'}</td></tr>"
        for r in p["rows"]
    )
    fine = " ".join(escape(n[0].upper() + n[1:]) + "." for n in notes(p, clock12))
    return f"""
<section class="card">
  <header><h2>Platforms</h2><span class="muted">recorded time</span></header>
  <table><thead><tr><th>platform</th><th class="num">total</th><th class="num hide-narrow">mac app</th><th class="num hide-narrow">website</th></tr></thead>
  <tbody>{rows}</tbody></table>
  <p class="fine">{fine} A dash means no source for that day.</p>
</section>"""


def compare_lines(pa: dict, pb: dict) -> list[str]:
    lines = ["", "**platforms** (recorded time)"]
    for ra, rb in zip(pa["rows"], pb["rows"]):
        a = _cell(ra)
        b = _cell(rb)
        partial = " (coverage differs between days)" if ra["complete"] != rb["complete"] else ""
        lines.append(f"- {ra['name']}: {a} -> {b}{partial}")
    return lines


def compare_card(pa: dict, pb: dict, an: str, bn: str) -> str:
    def fmt(r: dict) -> str:
        return escape(_cell(r))

    rows = "".join(
        f"<tr><td>{escape(ra['name'])}</td><td class='num'>{fmt(ra)}</td><td class='num'>{fmt(rb)}</td>"
        f"<td class='muted hide-narrow'>{'' if ra['complete'] == rb['complete'] else 'coverage differs between days'}</td></tr>"
        for ra, rb in zip(pa["rows"], pb["rows"])
    )
    return f"""
<section class="card">
  <header><h2>Platforms</h2><span class="muted">recorded time</span></header>
  <div class="tscroll"><table><thead><tr><th>platform</th><th class="num">{escape(an)}</th><th class="num">{escape(bn)}</th><th class="hide-narrow"></th></tr></thead>
  <tbody>{rows}</tbody></table></div>
  <p class="fine">Mac apps from apple screen time. Websites from the platform logger (since 2026-11-12). A dash means no source for that day.</p>
</section>"""
