"""version three: quality of observed laptop time, aggregated in clock-aligned blocks."""
from collections import Counter, deque
from datetime import datetime


def quality_score(rows, ratings, start, end):
    """rows are non-overlapping (start, end, focus, project, distracted) intervals."""
    buckets = {}
    observed = scored = rated = 0
    for begin, stop, focus, project, distracted in rows:
        begin, stop = max(start, begin), min(end, stop)
        observed += max(0, stop - begin)
        if not focus or not 1 <= focus <= 5:
            continue
        while begin < stop:
            block = begin // 600 * 600
            seconds = min(stop, block + 600) - begin
            bucket = buckets.setdefault(block, dict(seconds=0, focus=0, clean=0, projects=Counter()))
            bucket["seconds"] += seconds
            bucket["focus"] += seconds * (focus - 1) / 4
            bucket["clean"] += seconds * (not distracted)
            if project and not distracted and project.lower() not in {"unknown", "pending", "unclassified"} and not project.startswith("?"):
                bucket["projects"][project] += seconds
            begin += seconds

    points = 0
    series = []
    recent = deque()
    first = start // 600 * 600
    for block in range(first, end, 600):
        stamp = min(block + 600, end)
        bucket = buckets.get(block)
        if bucket:
            seconds = bucket["seconds"]
            components = [(25, bucket["focus"] / seconds), (10, bucket["clean"] / seconds)]
            known = sum(bucket["projects"].values())
            if known >= 300:
                components.append((15, max(bucket["projects"].values()) / known))
            hour = int(datetime.fromtimestamp(block).replace(minute=0, second=0, microsecond=0).timestamp())
            intent = ratings.get(hour)
            if intent is not None and 0 <= intent <= 10:
                components.append((50, intent / 10))
                rated += seconds
            block_points = 100 * sum(w * v for w, v in components) / sum(w for w, _ in components)
            scored += seconds
            points += seconds * block_points
            recent.append((block, seconds, block_points))
        # partial blocks use the last three clock buckets. publish pace at completed boundaries.
        while recent and recent[0][0] < block - 1200:
            recent.popleft()
        recent_seconds = sum(s for _, s, _ in recent)
        pace = round(sum(s * v for _, s, v in recent) / recent_seconds) if recent_seconds >= 300 else None
        series.append(dict(time=stamp, average=round(points / scored) if scored else None,
                           pace=pace if stamp == block + 600 else None, new_seconds=bucket["seconds"] if bucket else 0))
    return dict(version=3, score=round(points / scored) if scored else None, series=series,
                scored_seconds=scored, observed_seconds=observed, rated_seconds=rated)


def evidence(result):
    scored = result["scored_seconds"]
    if not scored:
        return "waiting for scored activity"
    coverage = round(100 * scored / result["observed_seconds"])
    rated = round(100 * result["rated_seconds"] / scored)
    return f"{coverage}% of observed time scored · {rated}% of scored time has an Intent rating"
