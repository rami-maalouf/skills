#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""read dayflow's local database and turn a day into labeled time.

commands:
  segments  save and print a day's activity segments, ready to label
  report    add up a labeled day: areas, tags, focus, acts, hour by hour, and a day page (day.html)
  compare   compare two labeled days: a 1% better scorecard, one takeaway, and a page
  platforms exact time on x, linkedin, instagram, youtube, slack and beeper (screen time + the platform logger)
  accomplishments  query the log of what rami did (data/accomplishments.jsonl), confirm drafts
  export    save every dayflow record for a range of days as json files

dayflow is read only. a day runs from 4 am to 4 am, like dayflow's own timeline.
"""

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time as time_module
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from itertools import pairwise
from pathlib import Path

from activity import breakdown, dimensions
import accomplishments
import compare
import day_page
import work_feedback as wf
import productivity
import platforms

DB_PATH = Path.home() / "Library/Application Support/Dayflow/chunks.sqlite"
DAY_START_HOUR = 4
GAP_SECONDS = 15 * 60  # a pause longer than this counts as off screen
STRETCH_GAP = 5 * 60  # a longer pause ends a stretch on one project


def default_data_dir() -> Path:
    # scripts/ -> time-today/ -> skills/ -> ai-agents-config/ -> life-os/
    override = os.environ.get("TIME_TRACKING_DATA")
    if override:
        return Path(override).expanduser()
    life_os = Path(__file__).resolve().parents[4]
    return life_os / "planning/time-tracking/data"


def connect(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        sys.exit(f"dayflow database not found: {db_path}")
    con = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def logical_today() -> date:
    return (datetime.now() - timedelta(hours=DAY_START_HOUR)).date()


def parse_day(value: str | None) -> date:
    if not value or value == "today":
        return logical_today()
    if value == "yesterday":
        return logical_today() - timedelta(days=1)
    return date.fromisoformat(value)


def day_window(day: date) -> tuple[int, int]:
    start = datetime.combine(day, time(DAY_START_HOUR))
    end = datetime.combine(day + timedelta(days=1), time(DAY_START_HOUR))
    return int(start.timestamp()), int(end.timestamp())


def report_window(day: date, data_dir: Path) -> tuple[int, int]:
    """honor a confirmed workday start for this date and the preceding report."""
    def start(d: date) -> int:
        path = day_dir(data_dir, d) / "day-start.json"
        if not path.exists():
            return day_window(d)[0]
        local = time.fromisoformat(json.loads(path.read_text())["start"])
        return int(datetime.combine(d, local).timestamp())

    return start(day), start(day + timedelta(days=1))


def clock(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%H:%M")


def clock12(ts: int) -> str:
    text = datetime.fromtimestamp(ts).strftime("%I:%M %p").lstrip("0").lower()
    return text.replace(":00 ", " ")


def duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes}m"
    return f"{minutes // 60}h {minutes % 60:02d}m"


def day_dir(data_dir: Path, day: date) -> Path:
    return data_dir / "days" / day.isoformat()


# ---------- segments ----------


def load_segments(con: sqlite3.Connection, day: date, window: tuple[int, int] | None = None) -> dict:
    start, end = window or day_window(day)
    rows = con.execute(
        """
        select id, start_ts, end_ts, observation
        from observations
        where start_ts >= ? and start_ts < ?
        order by start_ts, id
        """,
        (start, end),
    ).fetchall()

    # dayflow can analyze the same minutes twice: keep the first, clip the rest
    segments = []
    cursor = 0
    for row in rows:
        seg_start = max(row["start_ts"], cursor)
        seg_end = row["end_ts"]
        if seg_end - seg_start < 1:
            continue
        segments.append(
            {
                "id": row["id"],
                "start": seg_start,
                "end": seg_end,
                "text": " ".join((row["observation"] or "").split()),
            }
        )
        cursor = max(cursor, seg_end)

    cards = []
    if (start, end) == day_window(day):
        card_filter, params = "day = ?", (day.isoformat(),)
    else:
        card_filter, params = "start_ts >= ? and start_ts < ?", (start, end)
    for row in con.execute(
        f"""
        select start_ts, end_ts, title, category, subcategory, metadata
        from timeline_cards
        where is_deleted = 0 and {card_filter}
        order by start_ts, id
        """,
        params,
    ):
        meta = json.loads(row["metadata"]) if row["metadata"] else {}
        cards.append(
            {
                "start": row["start_ts"],
                "end": row["end_ts"],
                "title": row["title"],
                "dayflow_category": row["category"],
                "dayflow_subcategory": row["subcategory"],
                "distractions": [d.get("title") for d in meta.get("distractions") or []],
            }
        )

    return {"day": day.isoformat(), "window": [start, end], "segments": segments, "cards": cards}


def print_segments(data: dict) -> None:
    segments = data["segments"]
    if not segments:
        print(f"no dayflow activity for {data['day']} yet")
        return
    total = sum(s["end"] - s["start"] for s in segments)
    print(
        f"# {data['day']}: {len(segments)} segments, {duration(total)} on screen, "
        f"{clock12(segments[0]['start'])} to {clock12(segments[-1]['end'])}"
    )
    print("# id  start-end  minutes  what dayflow saw")
    cards = iter(data["cards"])
    card = next(cards, None)
    for seg in segments:
        while card and card["start"] is not None and card["start"] <= seg["start"]:
            sub = f" / {card['dayflow_subcategory']}" if card["dayflow_subcategory"] else ""
            print(
                f"\n== card {clock(card['start'])}-{clock(card['end'])}: {card['title']} [{card['dayflow_category']}{sub}]"
            )
            card = next(cards, None)
        minutes = max(1, round((seg["end"] - seg["start"]) / 60))
        hint = seg.get("live_hint", {})
        path = " / ".join(hint[k] for k in ("area", "project", "activity", "subactivity") if hint.get(k))
        suffix = f" [live hint: {path}]" if path else ""
        if confirmed := hint.get("confirmed_fields"):
            suffix += f" [Rami confirmed: {json.dumps(confirmed, ensure_ascii=False)}]"
        print(f"{seg['id']}  {clock(seg['start'])}-{clock(seg['end'])}  {minutes}m  {seg['text']}{suffix}")


def cmd_segments(args: argparse.Namespace) -> None:
    day = parse_day(args.day)
    with connect(args.db) as con:
        data = load_segments(con, day, report_window(day, args.data_dir))
    if not data["segments"]:
        print(f"no dayflow activity for {day} yet")
        return
    # surface prior live decisions to the daily reviewer without treating guesses as ground truth
    cache = args.data_dir / "focus-display/projects.sqlite"
    if cache.is_file():
        segments = {s["id"]: s for s in data["segments"]}
        with connect(cache) as con:
            for sid, raw in con.execute("select id, label from labels where id between ? and ?", (min(segments), max(segments))):
                if sid in segments:
                    label = json.loads(raw)
                    segments[sid]["live_hint"] = {k: label[k] for k in ("area", "project", "activity", "subactivity", "ai_assisted") if k in label}
    answers, rules = wf.daily_patches(args.data_dir, data["segments"])
    feedback = wf.location(args.data_dir)
    hints = {}
    if feedback.is_file():
        with connect(feedback) as con:
            ids = [s["id"] for s in data["segments"]]
            hints = {i: json.loads(raw) for i, raw in con.execute(
                "select id,label from hints where id between ? and ?", (min(ids), max(ids)))}
    for row in data["segments"]:
        hint = row.setdefault("live_hint", {})
        hint.update(hints.get(row["id"], {}))
        hint.update(wf.learned(row["text"], rules))
        if row["id"] in answers:
            hint.update(answers[row["id"]], confirmed_fields=answers[row["id"]])
    out = day_dir(args.data_dir, day)
    out.mkdir(parents=True, exist_ok=True)
    (out / "segments.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"# saved {out / 'segments.json'}")
    labels = out / "labels.json"
    if labels.exists():
        print(f"# labels already exist: {labels} (label only the ids that report lists as missing)")
    print_segments(data)


# ---------- taxonomy and labels ----------

NO_PROJECT_AREAS = {"distraction", "break", "idle"}
NO_SCORE_AREAS = {"break", "idle"}
# resting time is not active time: no focus score, no switches, and it ends a stretch
RESTING = ("break", "idle")
BREAK_HINT_SECONDS = 10 * 60  # a stretch of distraction this long gets asked about: was it a break?
MAX_TAGS = 3
# parts of the day by clock hour. night wraps past midnight to the 4 am day end
PARTS = [("morning", 4, 12), ("afternoon", 12, 17), ("evening", 17, 21), ("night", 21, 28)]


def default_taxonomy_path(data_dir: Path) -> Path:
    override = os.environ.get("TIME_TRACKING_TAXONOMY")
    return Path(override).expanduser() if override else data_dir.parent / "taxonomy.json"


def load_taxonomy(path: Path) -> dict:
    if not path.exists():
        sys.exit(f"taxonomy not found: {path}")
    raw = json.loads(path.read_text())
    return raw


def expand_ids(spec: str, order: list[int], position: dict[int, int]) -> list[int]:
    """'101-108,112' -> every listed segment from 101 through 108 in list order, plus 112."""
    ids = []
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            first, last = (int(x) for x in part.split("-", 1))
            if first not in position or last not in position:
                raise ValueError(f"range {part} names an id that is not a segment of this day")
            a, b = sorted((position[first], position[last]))
            ids.extend(order[a : b + 1])
        else:
            ids.append(int(part))
    return ids


def check_entry(entry: dict, taxonomy: dict) -> tuple[dict, list[str]]:
    """normalize one labels.json entry and list what is wrong with it."""
    problems = []
    area = str(entry.get("area", "")).strip().lower()
    tags = entry.get("tags", [])
    if isinstance(tags, str):
        tags = tags.split(",")
    tags = [str(t).strip().lower() for t in tags if str(t).strip()]
    project = str(entry.get("project", "") or "").strip().lower()
    act = str(entry.get("act", "")).strip()
    focus = entry.get("focus")

    if area not in taxonomy["areas"]:
        problems.append(f"area '{area}' is not one of {taxonomy['areas']}")
    unknown_tags = [t for t in tags if t not in taxonomy["tags"]]
    if unknown_tags:
        problems.append(f"tags {unknown_tags} are not in the taxonomy")
    if area not in RESTING and not 1 <= len(tags) <= MAX_TAGS:
        problems.append(f"needs 1 to {MAX_TAGS} tags, has {len(tags)}")
    if not act:
        problems.append("has no act")
    if not project and area not in NO_PROJECT_AREAS:
        problems.append(f"area '{area}' needs a project")
    if area in NO_SCORE_AREAS:
        focus = None
    elif not (isinstance(focus, int) and 1 <= focus <= 5):
        problems.append(f"focus must be a whole number from 1 to 5, not {focus!r}")
        focus = None
    activity = str(entry.get("activity") or "").strip().lower()
    child = str(entry.get("subactivity") or "").strip().lower()
    families = taxonomy.get("activities", {})
    if activity and activity not in families:
        problems.append(f"unknown activity: {activity}")
    if child and child not in families.get(activity, []):
        problems.append(f"{child} is not a subactivity of {activity}")
    label = {"area": area, "tags": tags, "project": project, "act": act, "focus": focus}
    area, activity, child = dimensions(dict(label, activity=activity, subactivity=child), taxonomy)
    label.update(area=area, activity=activity, subactivity=child)
    return label, problems


def load_labels(path: Path, segments: list[dict], taxonomy: dict) -> tuple[dict[int, dict], list[str]]:
    order = [s["id"] for s in segments]
    position = {sid: i for i, sid in enumerate(order)}
    labels: dict[int, dict] = {}
    problems = []
    for n, entry in enumerate(json.loads(path.read_text()), 1):
        label, entry_problems = check_entry(entry, taxonomy)
        problems += [f"label {n} ({entry.get('ids')}): {p}" for p in entry_problems]
        try:
            ids = expand_ids(entry.get("ids", ""), order, position)
        except ValueError as err:
            problems.append(f"label {n}: {err}")
            continue
        for sid in ids:
            if sid not in position:
                continue  # an old segment that dayflow re-analyzed away
            if sid in labels:
                problems.append(f"segment {sid} has two labels ('{labels[sid]['act']}' and '{label['act']}')")
            labels[sid] = label
    answers, rules = wf.daily_patches(path.parent.parent.parent, segments)
    for row in segments:
        sid = row["id"]
        if sid in labels:
            labels[sid] = wf.daily_label(labels[sid], row, answers, rules)
    return labels, problems


# ---------- intent ratings ----------


def intent_backend_dir() -> Path:
    override = os.environ.get("INTENT_BACKEND_DIR")
    if override:
        return Path(override).expanduser()
    life_os = Path(__file__).resolve().parents[4]
    return life_os / "code/react-native/calendar-metrics/packages/backend"


def fetch_intent(day: date, folder: Path) -> str:
    """save the intent app's hourly ratings for the day to intent.json. returns a status line."""
    path = folder / "intent.json"
    saved = json.loads(path.read_text()) if path.exists() else {"scale": [0, 10], "hours": {}}
    backend = intent_backend_dir()
    if not backend.exists():
        return f"intent ratings: backend not found at {backend}, using {len(saved['hours'])} saved hours"
    start, end = report_window(day, folder.parent.parent)
    # whole utc days: the arguments stay the same all day, so convex answers the focus
    # display's repeated calls from its cache until a rating changes.
    day_ms = 86_400_000
    window = {"fromMs": start * 1000 // day_ms * day_ms, "beforeMs": -(-end * 1000 // day_ms) * day_ms}
    try:
        run = subprocess.run(
            ["bunx", "convex", "run", "intentionalityDays:listEntries", json.dumps(window)],
            cwd=backend,
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        entries = json.loads(run.stdout)
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError) as err:
        return f"intent ratings: could not fetch ({err.__class__.__name__}), using {len(saved['hours'])} saved hours"

    latest: dict[str, tuple[int, float, str | None]] = {}
    for entry in entries:
        hour_ts = int(entry["startMs"] // 1000)
        if start <= hour_ts < end:
            key = str(hour_ts)
            stamp = entry["updatedAt"]
            if key not in latest or stamp >= latest[key][0]:
                latest[key] = (stamp, entry["score"], entry.get("category"))
    saved["hours"].update({key: score for key, (_, score, _) in latest.items()})
    saved.setdefault("categories", {}).update({key: cat for key, (_, _, cat) in latest.items() if cat})
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, indent=1))
    return f"intent ratings: {len(saved['hours'])} hours rated"


def load_ratings(folder: Path) -> dict[int, float]:
    path = folder / "intent.json"
    if not path.exists():
        return {}
    return {int(k): float(v) for k, v in json.loads(path.read_text())["hours"].items()}


def load_calendar(folder: Path) -> dict:
    """calendar.json (written by the agent from the calendar connector): meetings and the planned day."""
    path = folder / "calendar.json"
    if not path.exists():
        return {}
    raw = json.loads(path.read_text())

    def events(kind: str) -> list[dict]:
        out = []
        for e in raw.get(kind, []):
            start = int(datetime.fromisoformat(e["start"]).timestamp())
            end = int(datetime.fromisoformat(e["end"]).timestamp())
            if end > start:
                out.append({"title": e["title"], "start": start, "end": end})
        return sorted(out, key=lambda e: e["start"])

    return {"meetings": events("meetings"), "plan": events("plan")}


# ---------- summary ----------


def hour_start(ts: int) -> int:
    return int(datetime.fromtimestamp(ts).replace(minute=0, second=0, microsecond=0).timestamp())


def split_by_hour(start: int, end: int):
    """yield (hour_start_ts, seconds) for each clock hour the span touches."""
    cursor = start
    while cursor < end:
        hour = datetime.fromtimestamp(cursor).replace(minute=0, second=0, microsecond=0)
        stop = min(end, int((hour + timedelta(hours=1)).timestamp()))
        yield int(hour.timestamp()), stop - cursor
        cursor = stop


def part_of(hour_ts: int) -> str:
    hour = datetime.fromtimestamp(hour_ts).hour
    hour = hour + 24 if hour < DAY_START_HOUR else hour
    return next(name for name, first, last in PARTS if first <= hour < last)


class Mean:
    """a time-weighted mean."""

    def __init__(self) -> None:
        self.total = 0.0
        self.weight = 0.0

    def add(self, value: float | None, weight: float) -> None:
        if value is not None:
            self.total += value * weight
            self.weight += weight

    @property
    def value(self) -> float | None:
        return round(self.total / self.weight, 1) if self.weight else None


def ranked(totals: dict, limit: int | None = None) -> list:
    items = sorted(totals.items(), key=lambda kv: -kv[1])
    return items[:limit] if limit else items


def summarize(
    data: dict, labels: dict[int, dict], ratings: dict[int, float], taxonomy: dict, calendar: dict | None = None
) -> dict:
    """add up a labeled day. everything the report and the page show comes from here."""
    segments = data["segments"]
    area_order = taxonomy["areas"]
    on_screen = sum(s["end"] - s["start"] for s in segments)

    by_area: dict[str, float] = defaultdict(float)
    by_project: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    by_tag: dict[str, float] = defaultdict(float)
    acts: dict[str, dict] = {}
    hours: dict[int, dict] = {}
    focus_all = Mean()
    questions = set()

    def hour_bucket(ts: int) -> dict:
        if ts not in hours:
            hours[ts] = {
                "seconds": 0.0,
                "focus": Mean(),
                "areas": defaultdict(float),
                "acts": defaultdict(float),
                "switches": 0,
            }
        return hours[ts]

    previous = None
    for seg in segments:
        label = labels[seg["id"]]
        seconds = seg["end"] - seg["start"]
        key = label["act"].lower()
        by_area[label["area"]] += seconds
        if label["project"]:
            by_project[label["area"]][label["project"]] += seconds
        for tag in label["tags"]:
            by_tag[tag] += seconds
        focus_all.add(label["focus"], seconds)
        if label["project"].startswith("?"):
            questions.add(label["project"])
        if label["area"] == "unknown" and not label["project"].startswith("?"):
            questions.add(f"? area of {label['project'] or label['act']}")

        act = acts.setdefault(
            key,
            {
                "names": Counter(),
                "seconds": 0.0,
                "areas": Counter(),
                "projects": Counter(),
                "tags": Counter(),
                "focus": Mean(),
            },
        )
        act["names"][label["act"]] += 1
        act["seconds"] += seconds
        act["areas"][label["area"]] += seconds
        act["projects"][label["project"]] += seconds
        for tag in label["tags"]:
            act["tags"][tag] += seconds
        act["focus"].add(label["focus"], seconds)

        for hour, part in split_by_hour(seg["start"], seg["end"]):
            bucket = hour_bucket(hour)
            bucket["seconds"] += part
            bucket["focus"].add(label["focus"], part)
            bucket["areas"][label["area"]] += part
            bucket["acts"][key] += part

        # a switch is a change of act between two active segments with no break between them
        if label["area"] not in RESTING:
            if previous and previous[0] != key and seg["start"] - previous[1] < GAP_SECONDS:
                hour_bucket(hour_start(seg["start"]))["switches"] += 1
            previous = (key, seg["end"])

    def act_name(key: str) -> str:
        return acts[key]["names"].most_common(1)[0][0]

    # timeline blocks: neighbouring segments with the same act merge into one block
    blocks = []
    for seg in segments:
        label = labels[seg["id"]]
        last = blocks[-1] if blocks else None
        if last and all(last[k] == label[k] for k in ("area", "project", "activity", "subactivity")) and last["key"] == label["act"].lower() and seg["start"] - last["end"] < 60:
            last["end"] = seg["end"]
            last["seconds"] += seg["end"] - seg["start"]
            last["focus_mean"].add(label["focus"], seg["end"] - seg["start"])
            continue
        mean = Mean()
        mean.add(label["focus"], seg["end"] - seg["start"])
        blocks.append(
            {
                "key": label["act"].lower(),
                "start": seg["start"],
                "end": seg["end"],
                "seconds": seg["end"] - seg["start"],
                "area": label["area"],
                "project": label["project"],
                "activity": label["activity"],
                "subactivity": label["subactivity"],
                "tags": label["tags"],
                "focus_mean": mean,
            }
        )
    for block in blocks:
        block["act"] = act_name(block.pop("key"))
        block["focus"] = block.pop("focus_mean").value

    first_hour = hour_start(segments[0]["start"])
    last_hour = hour_start(segments[-1]["end"] - 1)
    hour_rows = []
    for ts in range(first_hour, last_hour + 1, 3600):
        ts = hour_start(ts)  # stays on the hour across a clock change
        bucket = hours.get(ts)
        hour_rows.append(
            {
                "start": ts,
                "seconds": bucket["seconds"] if bucket else 0,
                "focus": bucket["focus"].value if bucket else None,
                "rating": ratings.get(ts),
                "switches": bucket["switches"] if bucket else 0,
                "areas": dict(bucket["areas"]) if bucket else {},
                "top": [(act_name(k), s) for k, s in ranked(bucket["acts"], 3)] if bucket else [],
                "more": max(0, len(bucket["acts"]) - 3) if bucket else 0,
            }
        )

    parts = []
    report_date = date.fromisoformat(data["day"])

    def day_part(ts: int) -> str:
        return "night" if datetime.fromtimestamp(ts).date() > report_date else part_of(ts)

    for name, first, last in PARTS:
        rows = [h for h in hour_rows if day_part(h["start"]) == name]
        seconds = sum(h["seconds"] for h in rows)
        focus = Mean()
        part_acts: dict[str, float] = defaultdict(float)
        areas: dict[str, float] = defaultdict(float)
        for h in rows:
            focus.add(h["focus"], h["seconds"])
            for area, sec in h["areas"].items():
                areas[area] += sec
        for key, bucket in hours.items():
            if day_part(key) == name:
                for act_key, sec in bucket["acts"].items():
                    part_acts[act_key] += sec
        rated = [h["rating"] for h in rows if h["rating"] is not None]
        switches = sum(h["switches"] for h in rows)
        active = seconds - sum(areas.get(a, 0) for a in RESTING)
        parts.append(
            {
                "name": name,
                "from_hour": first % 24,
                "to_hour": datetime.fromtimestamp(data["window"][1]).hour if name == "night" else last % 24,
                "seconds": seconds,
                "areas": {a: areas[a] for a in area_order if areas.get(a)},
                "focus": focus.value,
                "rating": round(sum(rated) / len(rated), 1) if rated else None,
                "rated_hours": len(rated),
                "switches_per_hour": round(switches / (active / 3600), 1) if active >= 600 else None,
                "top": act_name(ranked(part_acts, 1)[0][0]) if part_acts else None,
            }
        )

    active = on_screen - sum(by_area.get(a, 0) for a in RESTING)
    rated = [r for ts, r in ratings.items() if data["window"][0] <= ts < data["window"][1]]
    gaps = [
        {"start": a["end"], "end": b["start"]} for a, b in pairwise(segments) if b["start"] - a["end"] >= GAP_SECONDS
    ]
    # deep work: time in blocks scored 4 or 5
    deep = sum(seg["end"] - seg["start"] for seg in segments if (labels[seg["id"]]["focus"] or 0) >= 4)

    # longest stretch: one project without a switch to another project, distraction or a break
    longest = {"seconds": 0, "project": None, "start": None, "end": None}
    run = None
    for seg in segments:
        label = labels[seg["id"]]
        key = (label["area"], label["project"])
        steady = label["area"] not in (*RESTING, "distraction") and label["project"]
        if run and steady and key == run["key"] and seg["start"] - run["end"] < STRETCH_GAP:
            run["end"] = seg["end"]
            run["seconds"] += seg["end"] - seg["start"]
        else:
            run = (
                {"key": key, "start": seg["start"], "end": seg["end"], "seconds": seg["end"] - seg["start"]}
                if steady
                else None
            )
        if run and run["seconds"] > longest["seconds"]:
            where = f"{key[0]}: {key[1]}"
            longest = {"seconds": run["seconds"], "project": where, "start": run["start"], "end": run["end"]}

    # distraction doors: the act right before each stretch of distraction
    doors = []
    for i, block in enumerate(blocks):
        prev = blocks[i - 1] if i else None
        if block["area"] != "distraction" or not prev or prev["area"] in ("distraction", *RESTING):
            continue
        seconds, j = 0, i
        while j < len(blocks) and blocks[j]["area"] == "distraction":
            seconds += blocks[j]["seconds"]
            j += 1
        doors.append({"before": prev["act"], "into": block["act"], "start": block["start"], "seconds": seconds})

    switches = sum(h["switches"] for h in hour_rows)

    def focus_between(start: int, end: int) -> tuple[float | None, float]:
        """time-weighted focus and seconds on screen between two moments."""
        mean, seen = Mean(), 0.0
        for seg in segments:
            overlap = min(end, seg["end"]) - max(start, seg["start"])
            if overlap > 0:
                seen += overlap
                mean.add(labels[seg["id"]]["focus"], overlap)
        return mean.value, seen

    calendar = calendar or {}
    meetings = []
    for event in calendar.get("meetings", []):
        during, seen = focus_between(event["start"], event["end"])
        after, _ = focus_between(event["end"], event["end"] + 3600)
        meetings.append({**event, "focus_during": during, "focus_after": after, "on_screen": seen})

    # likely breaks: long stretches of distraction. only rami decides, so these are questions
    break_hints, stretch = [], None
    for block in blocks + [None]:
        if block and block["area"] == "distraction" and stretch and block["start"] - stretch["end"] < STRETCH_GAP:
            stretch["end"], stretch["seconds"] = block["end"], stretch["seconds"] + block["seconds"]
            stretch["acts"].append(block["act"])
            continue
        if stretch and stretch["seconds"] >= BREAK_HINT_SECONDS:
            plan = [
                p["title"]
                for p in calendar.get("plan", [])
                if p["start"] < stretch["end"] and stretch["start"] < p["end"]
            ]
            break_hints.append({**stretch, "acts": list(dict.fromkeys(stretch["acts"])), "plan": plan})
        stretch = None
        if block and block["area"] == "distraction":
            stretch = {
                "start": block["start"],
                "end": block["end"],
                "seconds": block["seconds"],
                "acts": [block["act"]],
            }

    return {
        "day": data["day"],
        "meetings": meetings,
        "plan": calendar.get("plan", []),
        "break_hints": break_hints,
        "breaks": by_area.get("break", 0),
        "deep": deep,
        "longest": longest,
        "switches_per_hour": round(switches / (active / 3600), 1) if active >= 600 else None,
        "distraction": by_area.get("distraction", 0),
        "doors": doors,
        "first": segments[0]["start"],
        "last": segments[-1]["end"],
        "on_screen": on_screen,
        "activities": breakdown((b["area"], b["project"], b["activity"], b["subactivity"], b["seconds"]) for b in blocks),
        "active": active,
        "agents": by_tag.get("agents", 0),
        "productivity": productivity.quality_score(
            ((s["start"], s["end"], labels[s["id"]]["focus"]
              if labels[s["id"]]["area"] not in {"idle", "break", "unknown"} else None,
              labels[s["id"]].get("project"), labels[s["id"]]["area"] == "distraction") for s in segments),
            ratings, *data["window"]),
        "focus": focus_all.value,
        "rating": round(sum(rated) / len(rated), 1) if rated else None,
        "rated_hours": len(rated),
        "areas": [
            {
                "area": area,
                "seconds": by_area[area],
                "projects": ranked(by_project[area]),
            }
            for area in area_order
            if by_area.get(area)
        ],
        "tags": [(tag, by_tag[tag]) for tag, _ in ranked(by_tag)],
        "acts": [
            {
                "act": act_name(key),
                "seconds": act["seconds"],
                "area": act["areas"].most_common(1)[0][0],
                "project": act["projects"].most_common(1)[0][0],
                "tags": [t for t, _ in act["tags"].most_common(MAX_TAGS)],
                "focus": act["focus"].value,
            }
            for key, act in sorted(acts.items(), key=lambda kv: -kv[1]["seconds"])
        ],
        "blocks": blocks,
        "hours": hour_rows,
        "parts": parts,
        "gaps": gaps,
        "questions": sorted(questions),
        "area_order": area_order,
    }


# ---------- report ----------


def score(value: float | None, scale: int) -> str:
    return f"{value:g}/{scale}" if value is not None else "-"


def build_markdown(s: dict) -> str:
    day = date.fromisoformat(s["day"])
    on = s["on_screen"]
    lines = [
        f"**{day.strftime('%A, %B')} {day.day}** · {duration(on)} on screen · {clock12(s['first'])} to {clock12(s['last'])}",
        f"focus {score(s['focus'], 5)} · your rating {score(s['rating'], 10)}"
        + (f" ({s['rated_hours']} hours rated)" if s["rated_hours"] else "")
        + (
            f" · with agents {duration(s['agents'])} ({round(100 * s['agents'] / s['active'])}% of active time)"
            if s["active"]
            else ""
        ),
        "",
    ]
    if quality := s.get("productivity"):
        lines.extend([f"**Laptop-time quality** · {score(quality['score'], 100)} · {productivity.evidence(quality)}", ""])
    if s.get("reported"):
        lines += [f"**Your account · about {duration(s['reported_seconds'])}**"]
        for event in s["reported"]:
            dimensions = ", ".join([event["area"], *filter(None, (event.get("project"), event.get("activity"), event.get("subactivity"))), *event["tags"]])
            lines.append(f"- Around {clock12(event['start'])} to {clock12(event['end'])}: {event['title']} ({dimensions})")
        lines += [f"Work including your account: about {duration(s['work_including_reported'])}, counting overlaps once.",
                  ""]
    lines.append("**areas on screen**" if s.get("reported") else "**areas**")
    for row in s["areas"]:
        projects = row["projects"]
        shown = ", ".join(f"{name} {duration(sec)}" for name, sec in projects[:4])
        more = f", +{len(projects) - 4} more" if len(projects) > 4 else ""
        detail = f" ({shown}{more})" if projects else ""
        lines.append(f"- {row['area']} {duration(row['seconds'])} ({round(100 * row['seconds'] / on)}%){detail}")

    lines += ["", "**activities on screen**"]
    for row in s["activities"]:
        detail = ", ".join(f"{name} {duration(sec)}" for name, sec in row["children"] if name != "unspecified" or len(row["children"]) > 1)
        lines.append(f"- {row['activity']} {duration(row['seconds'])}" + (f" ({detail})" if detail else ""))
    lines += ["", "**tags** (a block can have up to 3, so these add up to more than the day)"]
    lines.append(" · ".join(f"{tag} {duration(sec)}" for tag, sec in s["tags"]))

    lines += ["", "**parts of the day**"]
    for part in s["parts"]:
        if not part["seconds"]:
            continue
        switches = f" · {part['switches_per_hour']:g} switches/h" if part["switches_per_hour"] is not None else ""
        lines.append(
            f"- {part['name']} · {duration(part['seconds'])} · focus {score(part['focus'], 5)}"
            f" · you {score(part['rating'], 10)}{switches} · mostly {part['top']}"
        )

    if s["meetings"]:
        lines += ["", f"**meetings** (day focus {score(s['focus'], 5)})"]
        for m in s["meetings"]:
            lines.append(
                f"- {clock12(m['start'])} to {clock12(m['end'])} · {m['title']} · focus during {score(m['focus_during'], 5)}"
                f" · in the hour after {score(m['focus_after'], 5)}"
            )

    lines += ["", "**top acts**"]
    for n, act in enumerate(s["acts"][:10], 1):
        where = f"{act['area']}: {act['project']}" if act["project"] else act["area"]
        lines.append(f"{n}. {act['act']} - {duration(act['seconds'])} - {where} - {', '.join(act['tags'])}")

    lines += ["", "**hour by hour**"]
    quiet_from = None
    for h in s["hours"]:
        if not h["seconds"]:
            quiet_from = quiet_from or h["start"]
            continue
        if quiet_from:
            lines.append(f"- {clock12(quiet_from)} to {clock12(h['start'])} · off screen")
            quiet_from = None
        top = ", ".join(f"{name} {duration(sec)}" for name, sec in h["top"])
        more = f", +{h['more']} more" if h["more"] else ""
        you = f" · you {h['rating']:g}" if h["rating"] is not None else ""
        lines.append(
            f"- {clock12(h['start'])} · {duration(h['seconds'])} · focus {score(h['focus'], 5)}{you} · {top}{more}"
        )

    if s["gaps"]:
        lines += ["", "**off screen (15m or more)**"]
        lines.append(
            " · ".join(
                f"{clock12(g['start'])} to {clock12(g['end'])} ({duration(g['end'] - g['start'])})" for g in s["gaps"]
            )
        )
    if s.get("platforms"):
        lines += platforms.markdown(s["platforms"], clock12)
    if s["questions"]:
        lines += ["", "**unknown, please tell me**"]
        lines += [f"- {q}" for q in s["questions"]]
    if s["break_hints"]:
        lines += ["", "**were these breaks?** (a break has no focus score and is not a distraction)"]
        for h in s["break_hints"]:
            plan = f" · your plan said: {', '.join(h['plan'])}" if h["plan"] else ""
            lines.append(
                f"- {clock12(h['start'])} to {clock12(h['end'])} · {duration(h['seconds'])} · {', '.join(h['acts'])}{plan}"
            )
    return "\n".join(lines)


def platform_summary(day: date, folder: Path) -> dict:
    start, end = report_window(day, folder.parent.parent)
    return platforms.collect(day.isoformat(), folder, start, end, time_module.time())


def add_reported_time(summary: dict, folder: Path, data: dict, labels: dict) -> None:
    path = folder / "reported.json"
    if not path.exists():
        return
    blocks = []
    previous_end, day_end = data["window"]
    screen_work = sum(row["seconds"] for row in summary["areas"] if row["area"] == "work")
    work = screen_work
    for entry in sorted(json.loads(path.read_text()), key=lambda e: datetime.fromisoformat(e["start"])):
        start, end = (int(datetime.fromisoformat(entry[k]).timestamp()) for k in ("start", "end"))
        if not previous_end <= start < end <= day_end:
            raise ValueError(f"reported time must be inside the day and nonoverlapping: {entry['title']}")
        previous_end = end
        if entry["area"] == "work":
            existing = sum(
                max(0, min(end, seg["end"]) - max(start, seg["start"]))
                for seg in data["segments"] if labels[seg["id"]]["area"] == "work"
            )
            work += end - start - existing
        blocks.append({**entry, "start": start, "end": end})
    if blocks:
        summary["reported"] = blocks
        summary["reported_seconds"] = sum(b["end"] - b["start"] for b in blocks)
        summary["work_including_reported"] = work


def cmd_report(args: argparse.Namespace) -> None:
    day = parse_day(args.day)
    folder = day_dir(args.data_dir, day)
    seg_path, label_path = folder / "segments.json", folder / "labels.json"
    if not seg_path.exists():
        sys.exit(f"no segments for {day}: run `segments --day {day}` first")
    data = json.loads(seg_path.read_text())
    if not data["segments"]:
        sys.exit(f"no dayflow activity for {day}")
    if not label_path.exists():
        sys.exit(f"no labels for {day}: write {label_path}")

    taxonomy = load_taxonomy(args.taxonomy or default_taxonomy_path(args.data_dir))
    labels, problems = load_labels(label_path, data["segments"], taxonomy)
    missing = [s for s in data["segments"] if s["id"] not in labels]
    if problems or missing:
        for problem in problems:
            print(f"problem: {problem}")
        if missing:
            print(f"{len(missing)} segments have no label:")
            for seg in missing:
                print(f"{seg['id']}  {clock(seg['start'])}-{clock(seg['end'])}  {seg['text']}")
        sys.exit(1)

    status = "intent ratings: skipped" if args.no_intent else fetch_intent(day, folder)
    summary = summarize(data, labels, load_ratings(folder), taxonomy, load_calendar(folder))
    summary["platforms"] = platform_summary(day, folder)
    add_reported_time(summary, folder, data, labels)
    report = build_markdown(summary)
    (folder / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    (folder / "report.md").write_text(report + "\n")
    page = folder / "day.html"
    page.write_text(day_page.render(summary))
    print(report)
    print(f"\n# {status}")
    print(f"# page: {page}")
    if args.open:
        subprocess.run(["open", str(page)], check=False)


# ---------- compare ----------


def labeled_summary(day: date, args: argparse.Namespace, taxonomy: dict) -> dict:
    folder = day_dir(args.data_dir, day)
    seg_path, label_path = folder / "segments.json", folder / "labels.json"
    if not seg_path.exists() or not label_path.exists():
        sys.exit(f"{day} is not labeled yet: run segments and report for it first")
    data = json.loads(seg_path.read_text())
    labels, problems = load_labels(label_path, data["segments"], taxonomy)
    missing = [s for s in data["segments"] if s["id"] not in labels]
    if problems or missing:
        sys.exit(
            f"{day} has {len(problems)} label problems and {len(missing)} unlabeled segments: run report --day {day}"
        )
    summary = summarize(data, labels, load_ratings(folder), taxonomy, load_calendar(folder))
    summary["platforms"] = platform_summary(day, folder)
    return summary


def cmd_platforms(args: argparse.Namespace) -> None:
    day = parse_day(args.day)
    p = platform_summary(day, day_dir(args.data_dir, day))
    print(f"**{day.strftime('%A, %B')} {day.day}**")
    print("\n".join(platforms.markdown(p, clock12)[1:]))


def cmd_compare(args: argparse.Namespace) -> None:
    if args.days:
        days = [parse_day(d) for d in args.days]
    else:
        labeled = sorted(p.parent.name for p in (args.data_dir / "days").glob("*/labels.json"))
        if len(labeled) < 2:
            sys.exit("compare needs two labeled days")
        days = [date.fromisoformat(d) for d in labeled[-2:]]
    if len(days) != 2:
        sys.exit("compare takes two days: the earlier one first")
    first, second = sorted(days)
    taxonomy = load_taxonomy(args.taxonomy or default_taxonomy_path(args.data_dir))
    result = compare.build(labeled_summary(first, args, taxonomy), labeled_summary(second, args, taxonomy))
    out = args.data_dir / "compare"
    out.mkdir(parents=True, exist_ok=True)
    name = f"{first.isoformat()}_{second.isoformat()}"
    text = compare.markdown(result)
    (out / f"{name}.md").write_text(text + "\n")
    page = out / f"{name}.html"
    page.write_text(compare.render(result))
    print(text)
    print(f"\n# page: {page}")
    if args.open:
        subprocess.run(["open", str(page)], check=False)


# ---------- accomplishments ----------


def cmd_accomplishments(args: argparse.Namespace) -> None:
    path = args.data_dir / "accomplishments.jsonl"
    areas = load_taxonomy(args.taxonomy or default_taxonomy_path(args.data_dir))["areas"]
    if args.confirm:
        if not path.exists():
            sys.exit(f"no log yet: {path}")
        missing = accomplishments.confirm(path, args.confirm, args.as_level)
        if missing:
            sys.exit(f"no entry with id {', '.join(missing)}")
    entries, problems = accomplishments.load(path, areas)
    for problem in problems:
        print(f"problem: {problem}")
    if args.check:
        print(f"{len(entries)} entries, {len(problems)} problems in {path}")
        sys.exit(1 if problems else 0)
    if args.day:
        args.start = args.end = args.day
    f = {
        "start": parse_day(args.start) if args.start else None,
        "end": parse_day(args.end) if args.end else None,
        "levels": args.level or [],
        "statuses": args.status or [],
        "area": args.area,
        "project": (args.project or "").lower(),
        "person": (args.person or "").lower(),
        "search": (args.search or "").lower(),
    }
    chosen = accomplishments.select(entries, f)
    if args.json:
        for entry in chosen:
            print(json.dumps(entry, ensure_ascii=False))
    else:
        print(accomplishments.text(chosen))
    if problems:
        sys.exit(1)


# ---------- export ----------


def cmd_export(args: argparse.Namespace) -> None:
    first, last = parse_day(args.start), parse_day(args.end or args.start)
    out = args.data_dir / "dayflow"
    out.mkdir(parents=True, exist_ok=True)
    with connect(args.db) as con:
        day = first
        while day <= last:
            start, end = day_window(day)
            key = day.isoformat()
            record = {
                "day": key,
                "window": [start, end],
                "timeline_cards": [
                    dict(r)
                    for r in con.execute(
                        "select * from timeline_cards where is_deleted = 0 and day = ? order by start_ts", (key,)
                    )
                ],
                "observations": [
                    dict(r)
                    for r in con.execute(
                        "select id, batch_id, start_ts, end_ts, observation, llm_model from observations "
                        "where start_ts >= ? and start_ts < ? order by start_ts",
                        (start, end),
                    )
                ],
                "day_goal": [dict(r) for r in con.execute("select * from day_goals where day = ?", (key,))],
                "day_goal_categories": [
                    dict(r) for r in con.execute("select * from day_goal_categories where day = ?", (key,))
                ],
                "standup": [
                    dict(r) for r in con.execute("select * from daily_standup_entries where standup_day = ?", (key,))
                ],
                "journal": [dict(r) for r in con.execute("select * from journal_entries where day = ?", (key,))],
            }
            if record["timeline_cards"] or record["observations"]:
                (out / f"{key}.json").write_text(json.dumps(record, indent=1, ensure_ascii=False))
                print(f"{key}: {len(record['timeline_cards'])} cards, {len(record['observations'])} observations")
            day += timedelta(days=1)
    print(f"saved to {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", type=Path, default=DB_PATH, help="dayflow database")
    parser.add_argument("--data-dir", type=Path, default=default_data_dir(), help="where days and exports are saved")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("segments", help="save and print a day's segments")
    p.add_argument("--day", help="YYYY-MM-DD, today (default) or yesterday")
    p.set_defaults(func=cmd_segments)

    p = sub.add_parser("report", help="add up a labeled day and draw its page")
    p.add_argument("--day", help="YYYY-MM-DD, today (default) or yesterday")
    p.add_argument("--taxonomy", type=Path, help="taxonomy.json (default: next to the data folder)")
    p.add_argument("--no-intent", action="store_true", help="do not fetch the intent app's hourly ratings")
    p.add_argument("--open", action="store_true", help="open the day page in the browser")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("compare", help="compare two labeled days: scorecard, one takeaway, and a page")
    p.add_argument("days", nargs="*", help="two days, YYYY-MM-DD (default: the two latest labeled days)")
    p.add_argument("--taxonomy", type=Path, help="taxonomy.json (default: next to the data folder)")
    p.add_argument("--open", action="store_true", help="open the page in the browser")
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser(
        "accomplishments", aliases=["wins"], help="query the accomplishments log, or confirm drafts"
    )
    p.add_argument("--day", help="one day: YYYY-MM-DD, today or yesterday")
    p.add_argument("--from", dest="start", help="first day, YYYY-MM-DD")
    p.add_argument("--to", dest="end", help="last day, YYYY-MM-DD")
    p.add_argument("--level", action="append", choices=accomplishments.LEVELS, help="done, accomplished or win")
    p.add_argument("--status", action="append", choices=accomplishments.STATUSES, help="observed, draft or confirmed")
    p.add_argument("--area", help="one area from the taxonomy")
    p.add_argument("--project", help="part of a project name")
    p.add_argument("--person", help="part of a person's name")
    p.add_argument("--search", help="words in what, why, project, people or evidence")
    p.add_argument("--json", action="store_true", help="print matching entries as json lines (for jq)")
    p.add_argument("--check", action="store_true", help="only check the log for problems")
    p.add_argument("--confirm", nargs="+", metavar="ID", help="mark these entries confirmed")
    p.add_argument("--as", dest="as_level", choices=accomplishments.LEVELS, help="with --confirm: also set the level")
    p.add_argument("--taxonomy", type=Path, help="taxonomy.json (default: next to the data folder)")
    p.set_defaults(func=cmd_accomplishments)

    p = sub.add_parser("platforms", help="exact time per platform for a day (no labels needed)")
    p.add_argument("--day", help="today (default), yesterday, or YYYY-MM-DD")
    p.set_defaults(func=cmd_platforms)

    p = sub.add_parser("export", help="save every dayflow record for a range of days")
    p.add_argument("start", help="first day, YYYY-MM-DD")
    p.add_argument("end", nargs="?", help="last day, YYYY-MM-DD (default: the first day)")
    p.set_defaults(func=cmd_export)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
