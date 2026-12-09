"""local corrections and reusable project evidence for dayflow observations."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path


UNRESOLVED = {"", "unknown", "unclassified", "pending", "unspecified"}
NONWORK = {"idle", "break", "distraction"}
GENERIC = UNRESOLVED | NONWORK | {
    "work", "personal work", "personal life", "research", "planning", "email",
    "coding", "shopping", "messages", "content", "t3 code", "google chrome", "github",
}
TITLE = re.compile(r'["“]([^"”\n]{10,110})["”]\s+(?:thread|project|repository|pull request)\b', re.I)
REPO = re.compile(r'\bgithub\.com/([\w.-]+/[\w.-]+)', re.I)


def normalized(value):
    return " ".join(value.casefold().split())


def cue_in(cue, text):
    return re.search(r"(?<!\w)" + re.escape(cue) + r"(?!\w)", normalized(text)) is not None


def identifiers(text):
    titles = {normalized(t) for t in TITLE.findall(text) if len(t.split()) >= 3}
    return titles | {normalized(r.rstrip(".")) for r in REPO.findall(text)}


def known(value):
    return bool(value and normalized(value) not in UNRESOLVED and not value.startswith("?"))


def location(data_dir):
    return Path(data_dir) / "focus-display" / "work-feedback.sqlite"


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
        create table if not exists hints (id integer primary key, label text not null);
        create table if not exists answers (id integer primary key, patch text not null);
        create table if not exists project_rules (ticket integer, cue text, project text, area text, primary key(ticket,cue));
        create table if not exists tickets (id integer primary key, state text not null);
        create table if not exists queue (
            id integer primary key, begin integer, end integer, context text, missing text,
            activity text, ticket integer);
        create index if not exists review_ticket on queue(ticket);
    """)
    return db


def knowledge(db, rows):
    if not rows:
        return {}, []
    ids = [r["id"] for r in rows]
    answers = {i: json.loads(patch) for i, patch in db.execute(
        "select id,patch from answers where id between ? and ?", (min(ids), max(ids)))}
    return answers, list(db.execute("select cue,project,area from project_rules"))


def learned(text, rules):
    matches = {(project, area) for cue, project, area in rules if cue_in(cue, text)}
    if len({project for project, _ in matches}) == 1:
        project = next(iter(matches))[0]
        areas = {area for _, area in matches if known(area)}
        return {"project": project, **({"area": areas.pop()} if len(areas) == 1 else {})}
    return {"project": "unknown"} if matches else {}


def daily_patches(data_dir, rows):
    path = location(data_dir)
    if not path.is_file():
        return {}, []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return knowledge(db, rows)


def daily_label(label, row, answers, rules):
    patch = answers.get(row["id"])
    result = dict(label)
    if not known(label.get("project")) and label.get("area") not in NONWORK:
        result.update(learned(row["text"], rules))
    if patch:
        if known(patch.get("project")) and result.get("area") in NONWORK:
            result.update(area="unknown", activity="unspecified", subactivity="", tags=[], focus=None)
        result.update({("act" if k == "task" else k): v for k, v in patch.items()})
        if result.get("area") in NONWORK:
            result["project"] = ""
            result["activity"] = result["area"]
            result["subactivity"] = ""
            if result["area"] in {"idle", "break"}:
                result["focus"] = None
        if result.get("subactivity") and patch.get("activity") and "subactivity" not in patch:
            result["subactivity"] = ""
    return result
