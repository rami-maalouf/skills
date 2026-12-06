"""shared activity hierarchy for observed and self-reported time."""
from collections import Counter, defaultdict
import re


def dimensions(label, taxonomy, evidence=""):
    project = label.get("project", "")
    area = taxonomy.get("project_areas", {}).get(project, label.get("area") or "unknown")
    if project in {"idle", "break", "distraction"}:
        area = project
    families = taxonomy.get("activities", {})
    activity = label.get("activity", "")
    child = label.get("subactivity", "")
    if area in {"idle", "break", "distraction"}:
        return area, area, ""
    if activity in families:
        return area, activity, child if child in families[activity] else ""
    # recover specific deliverables from older records when the wording identifies them
    text = " ".join(filter(None, (label.get("act"), label.get("task"), evidence))).lower()
    for child, pattern in taxonomy.get("legacy_content_cues", {}).items():
        if re.search(pattern, text):
            return area, "content creation", child
    primary = next((tag for tag in label.get("tags", []) if tag != "agents"), "")
    fallback = {"coding": ("software development", ""), "editing": ("content creation", ""),
                "meetings": ("communication", "meeting"), "messaging": ("communication", "messaging"),
                "email": ("communication", "email"), "admin": ("administration", ""),
                "planning": ("planning", ""), "research": ("research", "")}
    family, child = fallback.get(primary, ("unspecified", ""))
    return area, family, child


def breakdown(rows):
    totals = defaultdict(Counter)
    contexts = defaultdict(Counter)
    for area, project, activity, subactivity, seconds in rows:
        if seconds > 0:
            contexts[activity][(area, project or "")] += seconds
            totals[activity][subactivity or "unspecified"] += seconds
    return [dict(activity=name, seconds=children.total(), children=children.most_common(),
                 contexts=contexts[name].most_common())
            for name, children in sorted(totals.items(), key=lambda item: -item[1].total())]
