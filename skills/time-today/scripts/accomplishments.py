"""the accomplishments log: one json object per line in data/accomplishments.jsonl.

each line is one thing rami did:

  {"id": "2026-11-05-1", "date": "2026-11-05", "at": "11:31", "level": "accomplished",
   "status": "draft", "what": "made a page ...", "why": "...", "area": "work",
   "project": "observe video", "people": ["jon"], "evidence": "dayflow 24625"}

levels: done (finished, seen on screen), accomplished (worth remembering), win (rami's pick to reread on a bad day).
status: observed (the agent saw it), draft (an accomplishment waiting for rami), confirmed (rami said yes).
the file is plain json lines, so jq, duckdb or python can read it too.
"""

import json
import re
from datetime import date, datetime
from pathlib import Path

LEVELS = ("done", "accomplished", "win")
STATUSES = ("observed", "draft", "confirmed")
REQUIRED = ("id", "date", "level", "status", "what", "area")
KNOWN = (*REQUIRED, "at", "why", "project", "people", "evidence")
MARK = {"done": "-", "accomplished": "*", "win": "**"}


def check(entry: dict, areas: list[str]) -> list[str]:
    problems = [f"has no {key}" for key in REQUIRED if not entry.get(key)]
    extra = sorted(set(entry) - set(KNOWN))
    if extra:
        problems.append(f"unknown keys {extra}")
    try:
        date.fromisoformat(str(entry.get("date", "")))
    except ValueError:
        problems.append(f"date {entry.get('date')!r} is not YYYY-MM-DD")
    if entry.get("at") and not re.fullmatch(r"\d{2}:\d{2}", str(entry["at"])):
        problems.append(f"at {entry['at']!r} is not HH:MM")
    if entry.get("level") not in LEVELS:
        problems.append(f"level {entry.get('level')!r} is not one of {list(LEVELS)}")
    if entry.get("status") not in STATUSES:
        problems.append(f"status {entry.get('status')!r} is not one of {list(STATUSES)}")
    if entry.get("level") == "win" and entry.get("status") != "confirmed":
        problems.append("a win is always confirmed: only rami picks wins")
    if entry.get("area") and entry["area"] not in areas:
        problems.append(f"area {entry['area']!r} is not one of {areas}")
    people = entry.get("people", [])
    if not isinstance(people, list) or not all(isinstance(p, str) for p in people):
        problems.append("people must be a list of names")
    return problems


def load(path: Path, areas: list[str]) -> tuple[list[dict], list[str]]:
    if not path.exists():
        return [], []
    entries, problems, seen = [], [], set()
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as error:
            problems.append(f"line {number}: not json ({error.msg})")
            continue
        problems += [f"line {number} ({entry.get('id')}): {p}" for p in check(entry, areas)]
        if entry.get("id") in seen:
            problems.append(f"line {number}: id {entry['id']} is used twice")
        seen.add(entry.get("id"))
        entries.append(entry)
    return entries, problems


def matches(entry: dict, f: dict) -> bool:
    day = date.fromisoformat(entry["date"])
    if f["start"] and day < f["start"]:
        return False
    if f["end"] and day > f["end"]:
        return False
    if f["levels"] and entry["level"] not in f["levels"]:
        return False
    if f["statuses"] and entry["status"] not in f["statuses"]:
        return False
    if f["area"] and entry["area"] != f["area"]:
        return False
    if f["project"] and f["project"] not in entry.get("project", ""):
        return False
    if f["person"] and not any(f["person"] in p.lower() for p in entry.get("people", [])):
        return False
    if f["search"]:
        text = " ".join(
            [entry["what"], entry.get("why", ""), entry.get("project", ""), entry.get("evidence", "")]
            + entry.get("people", [])
        ).lower()
        if f["search"] not in text:
            return False
    return True


def clock_order(at: str | None) -> str:
    """a day runs to 4 am, so 00:27 sorts after 23:59. no time sorts last."""
    if not at:
        return "99:99"
    hour = int(at[:2])
    return f"{hour + 24 if hour < 4 else hour:02d}{at[2:]}"


def select(entries: list[dict], f: dict) -> list[dict]:
    chosen = [e for e in entries if matches(e, f)]
    return sorted(chosen, key=lambda e: (e["date"], clock_order(e.get("at"))))


def text(entries: list[dict]) -> str:
    if not entries:
        return "nothing matches"
    lines, current = [], None
    for e in entries:
        if e["date"] != current:
            current = e["date"]
            if lines:
                lines.append("")
            lines.append(f"**{datetime.fromisoformat(current).strftime('%A, %B %-d, %Y')}**")
        at = f"{e['at']} · " if e.get("at") else ""
        where = f"{e['area']}: {e['project']}" if e.get("project") else e["area"]
        draft = " · draft" if e["status"] == "draft" else ""
        lines.append(f"{MARK[e['level']]} {at}{e['what']} ({where}){draft} `{e['id']}`")
        if e.get("why"):
            lines.append(f"  why it counts: {e['why']}")
    counts = {level: sum(e["level"] == level for e in entries) for level in LEVELS}
    drafts = sum(e["status"] == "draft" for e in entries)
    lines.append("")
    lines.append(
        f"{len(entries)} entries · {counts['win']} wins · {counts['accomplished']} accomplished"
        f" · {counts['done']} done · {drafts} drafts waiting for rami"
    )
    return "\n".join(lines)


def confirm(path: Path, ids: list[str], level: str | None) -> list[str]:
    """mark entries confirmed (and change their level when asked). returns the ids it did not find."""
    lines = path.read_text().splitlines()
    wanted, found = set(ids), set()
    out = []
    for line in lines:
        if line.strip():
            entry = json.loads(line)
            if entry.get("id") in wanted:
                entry["status"] = "confirmed"
                if level:
                    entry["level"] = level
                found.add(entry["id"])
                line = json.dumps(entry, ensure_ascii=False)
        out.append(line)
    path.write_text("\n".join(out) + "\n")
    return sorted(wanted - found)
