"""speaking_notes.py - every number wellspoken returns, flattened, and the markdown built from them.

metrics(session) flattens one wellspoken result into {key: number}. the call note shows them all
(also as frontmatter properties, so obsidian bases can filter and chart them), each with its change
against recent calls. progress.md shows every call in one table and what improved or slipped.
"""
from __future__ import annotations

import json
import re

CATEGORIES = {  # key: (label, max points) - the same split the app shows, 1000 in total
    "structure": ("structure", 250),
    "conciseness": ("conciseness", 200),
    "confidence": ("confidence", 150),
    "pronunciation": ("pronunciation", 150),
    "fillerRate": ("filler rate", 150),
    "pace": ("pace", 100),
}

# raw numbers worth tracking: key -> (label, unit, better) with better "up", "down" or None (no
# right direction, e.g. talk ratio). counts are turned into rates so long and short calls compare.
NUMBERS = {
    "speaking_min": ("you spoke", "min", None),
    "talk_ratio": ("share of the talking", "%", None),
    "longest_monologue_s": ("longest monologue", "s", None),
    "words": ("words spoken", "", None),
    "words_per_sentence": ("words per sentence (ideal 8-20)", "", None),
    "long_sentence_pct": ("long sentences", "%", "down"),
    "redundant_per_100_words": ("redundant phrases per 100 words", "", "down"),
    "hedges_per_min": ("hedges per minute", "", "down"),
    "fillers_per_min": ("fillers per minute", "", "down"),
    "uh_per_min": ("'uh' per minute", "", "down"),
    "um_per_min": ("'um' per minute", "", "down"),
    "clarity": ("clarity score", "/100", "up"),
    "flagged_words": ("mispronounced words", "", "down"),
    "wpm": ("overall pace", "wpm", None),
    "wpm_while_talking": ("pace while talking", "wpm", None),
    "wpm_spread": ("pace spread (std dev)", "wpm", None),
}


def snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def words_of(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", " ", name).lower()


def _r(x, nd=1):
    return None if x is None else round(float(x), nd)


def metrics(s: dict) -> dict:
    """one wellspoken result -> flat {key: number}. sub-scores are read from whatever the result
    holds (sub_<category>_<name>), so a new wellspoken sub-score is tracked without a code change."""
    w = s.get("wellspokenIndexData") or {}
    cats = w.get("categories") or {}
    out: dict = {"total": w.get("totalScore")}
    for k in CATEGORIES:
        out[k] = (cats.get(k) or {}).get("score")
    for k, c in cats.items():
        subs = (c or {}).get("subMetrics") or {}
        if len(subs) < 2:
            continue  # a lone sub-score equals its category score (pronunciation, filler rate)
        for sub, v in subs.items():
            if isinstance(v, dict) and v.get("score") is not None:
                out[f"sub_{snake(k)}_{snake(sub)}"] = v["score"]
    viz = lambda k: (cats.get(k) or {}).get("visualizationData") or {}
    con, conf, pron, fill, pace = viz("conciseness"), viz("confidence"), viz("pronunciation"), viz("fillerRate"), viz("pace")
    msa = s.get("meetingSpecificAnalysis") or {}
    minutes = (fill.get("durationSeconds") or conf.get("durationSeconds") or msa.get("totalSpeakingTimeSeconds") or 0) / 60
    words, sentences = con.get("totalWords"), con.get("totalSentences")
    per_min = lambda word: _r(next((b["count"] for b in fill.get("breakdown") or [] if b.get("word") == word), 0) / minutes, 2) if minutes else None
    out.update({
        "speaking_min": _r(minutes),
        "talk_ratio": msa.get("talkRatio"),
        "longest_monologue_s": _r(msa.get("longestMonologueSeconds"), 0),
        "words": words,
        "words_per_sentence": _r(con.get("averageWordsPerSentence")),
        "long_sentence_pct": _r(100 * con["longSentenceCount"] / sentences) if sentences and con.get("longSentenceCount") is not None else None,
        "redundant_per_100_words": _r(100 * con["redundantPhraseCount"] / words, 2) if words and con.get("redundantPhraseCount") is not None else None,
        "hedges_per_min": _r(conf.get("hedgesPerMinute"), 2),
        "fillers_per_min": _r(fill.get("fillersPerMinute"), 2),
        "uh_per_min": per_min("uh"),
        "um_per_min": per_min("um"),
        "clarity": pron.get("clarityScore"),
        "flagged_words": len(pron["flaggedWords"]) if isinstance(pron.get("flaggedWords"), list) else None,
        "wpm": pace.get("overallWPM"),
        "wpm_while_talking": pace.get("averageWPM"),
        "wpm_spread": pace.get("standardDeviation"),
    })
    return out


def sub_keys(rows: list[dict]) -> list[str]:
    """every sub-score key seen, in category order."""
    seen = []
    for cat in CATEGORIES:
        prefix = f"sub_{snake(cat)}_"
        for r in rows:
            for k in r:
                if k.startswith(prefix) and k not in seen:
                    seen.append(k)
    return seen


def sub_label(key: str) -> str:
    for cat in CATEGORIES:
        prefix = f"sub_{snake(cat)}_"
        if key.startswith(prefix):
            return key[len(prefix):].replace("_", " ")
    return key


def label_of(key: str) -> str:
    if key == "total":
        return "wellspoken index"
    if key in CATEGORIES:
        return CATEGORIES[key][0]
    if key in NUMBERS:
        return NUMBERS[key][0]
    return sub_label(key)


def better_of(key: str):
    if key == "total" or key in CATEGORIES or key.startswith("sub_"):
        return "up"
    return NUMBERS.get(key, ("", "", None))[2]


# ---------------------------------------------------------------- change against recent calls

def recent(rows: list[dict], before: str, key: str, n: int = 5) -> tuple[float, int] | None:
    prev = [r[key] for r in sorted(rows, key=lambda r: r["date"]) if r["date"] < before and r.get(key) is not None][-n:]
    return (sum(prev) / len(prev), len(prev)) if prev else None


def fmt(x) -> str:
    if x is None:
        return "-"
    if isinstance(x, float) and not x.is_integer():
        return f"{x:.2f}".rstrip("0").rstrip(".")
    return f"{x:.0f}" if isinstance(x, (int, float)) else str(x)


def change(key: str, value, avg: tuple[float, int] | None) -> str:
    if value is None or avg is None:
        return "first score" if avg is None and value is not None else ""
    mean, count = avg
    d = value - mean
    sign = "+" if d > 0 else ""
    better = better_of(key)
    word = ""
    if better and abs(d) > 1e-9:
        word = " better" if (d > 0) == (better == "up") else " worse"
    base = "previous call" if count == 1 else f"last {count} calls"
    return f"{sign}{fmt(round(d, 2))}{word} (vs {base}: {fmt(round(mean, 2))})"


# ---------------------------------------------------------------- the call note

def _frontmatter(row: dict) -> str:
    keep = ["date", "call", "title", "session_id", "total", *CATEGORIES, *[k for k in row if k.startswith("sub_")], *NUMBERS]
    lines = ["---", "tags:", "  - speaking-score"]
    for k in keep:
        v = row.get(k)
        if v is None:
            continue
        lines.append(f"{snake(k)}: {json.dumps(v, ensure_ascii=False) if isinstance(v, str) else fmt(v)}")
    lines.append("source: wellspoken")
    lines.append("---")
    return "\n".join(lines)


def call_note(s: dict, row: dict, rows: list[dict]) -> str:
    w = s.get("wellspokenIndexData") or {}
    cats = w.get("categories") or {}
    viz = lambda k: (cats.get(k) or {}).get("visualizationData") or {}
    ch = lambda k: change(k, row.get(k), recent(rows, row["date"], k))
    L = [_frontmatter(row), "", f"# speaking score: {row['title']}", "",
         f"call `{row['call']}` · {row['date'][:16].replace('T', ' ')} · wellspoken session `{row['session_id']}`", "",
         f"**wellspoken index: {row['total']} / 1000** · {ch('total')}", "",
         "the same audio can score about 12 points apart on two runs, so read single-call changes that small as noise.", "",
         "## scores", "", "| score | this call | change |", "|---|---|---|"]
    for k, (label, mx) in CATEGORIES.items():
        L.append(f"| **{label}** | **{fmt(row.get(k))} / {mx}** | {ch(k)} |")
        for sk in [x for x in row if x.startswith(f"sub_{snake(k)}_")]:
            L.append(f"| &nbsp;&nbsp;{sub_label(sk)} | {fmt(row.get(sk))} | {ch(sk)} |")
    L += ["", "## numbers", "", "| number | this call | change |", "|---|---|---|"]
    for k, (label, unit, _) in NUMBERS.items():
        if row.get(k) is not None:
            L.append(f"| {label} | {fmt(row[k])}{(' ' + unit) if unit and not unit.startswith('/') and unit != '%' else unit} | {ch(k)} |")
    hedges = viz("confidence").get("breakdown") or []
    fillers = viz("fillerRate").get("breakdown") or []
    if hedges or fillers:
        L += ["", "## your words", ""]
        if fillers:
            L.append("fillers: " + ", ".join(f"\"{b.get('word')}\" {b.get('count')}" for b in fillers))
        if hedges:
            if fillers:
                L.append("")
            L.append("hedges: " + ", ".join(f"\"{b.get('phrase')}\" {b.get('count')}" for b in hedges))
        flagged = viz("pronunciation").get("flaggedWords") or []
        if flagged:
            L += ["", "mispronounced: " + ", ".join(str(f.get("word", f)) if isinstance(f, dict) else str(f) for f in flagged)]
    L += ["", "## overall", "", w.get("generalFeedback", "")]
    for title, key in (("strengths", "strengths"), ("to improve", "areasForImprovement")):
        items = w.get(key) or []
        if items:
            L += ["", f"## {title}", ""]
            L += [f"- {it if isinstance(it, str) else it.get('title') or it.get('text') or json.dumps(it)}" for it in items]
    patterns = (s.get("meetingSpecificAnalysis") or {}).get("conversationalPatterns") or []
    if patterns:
        L += ["", "## patterns in this conversation", ""]
        for p in patterns:
            L.append(f"- **{p.get('patternName', '')}**: {p.get('observation', '')}"
                     + (f" Try: {p['suggestion']}" if p.get("suggestion") else ""))
    rewrites = viz("conciseness").get("sentenceRewrites") or []
    opening = viz("structure").get("suggestedOpeningSentence")
    if rewrites or opening:
        L += ["", "## said better", ""]
        if opening:
            L += [f"a stronger opening: \"{opening}\"", ""]
        for rw in rewrites:
            L.append(f"- you said: \"{rw.get('original', '')}\"  \n  tighter: \"{rw.get('rewrite', '')}\"" + (f" ({rw['savedWords']} words saved)" if rw.get('savedWords') else ""))
    L += ["", "## feedback by score", ""]
    for k, (label, mx) in CATEGORIES.items():
        c = cats.get(k) or {}
        if c.get("feedback"):
            L += [f"**{label}** ({c.get('score')}/{mx}): {c['feedback']}", ""]
        for sub, v in (c.get("subMetrics") or {}).items():
            if len(c.get("subMetrics") or {}) >= 2 and isinstance(v, dict) and v.get("feedback"):
                L += [f"- *{words_of(sub)}* ({v.get('score')}): {v['feedback']}"]
        if len(c.get("subMetrics") or {}) >= 2:
            L.append("")
    L += ["", "every call: [progress.md](progress.md) · chart: [index.html](index.html) · raw result: `sessions/" + str(row["session_id"]) + ".json`"]
    return "\n".join(L).rstrip() + "\n"


# ---------------------------------------------------------------- progress over all calls

def _avg(rows: list[dict], key: str):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return sum(vals) / len(vals) if vals else None


def _compare(before: list[dict], after: list[dict], keys: list[str]) -> list[tuple[str, float, float, float]]:
    out = []
    for k in keys:
        a, b = _avg(before, k), _avg(after, k)
        if a is not None and b is not None and better_of(k):
            out.append((k, a, b, b - a))
    return out


def _moves(title: str, items, limit: int = 6) -> list[str]:
    good = sorted([i for i in items if (i[3] > 0) == (better_of(i[0]) == "up") and abs(i[3]) > 1e-9],
                  key=lambda i: -abs(i[3] / (i[1] or 1)))
    bad = sorted([i for i in items if (i[3] > 0) != (better_of(i[0]) == "up") and abs(i[3]) > 1e-9],
                 key=lambda i: -abs(i[3] / (i[1] or 1)))
    line = lambda i: f"- {label_of(i[0])}: {fmt(round(i[1], 2))} -> {fmt(round(i[2], 2))}"
    out = [f"### {title}", ""]
    out += ["improving:"] + ([line(i) for i in good[:limit]] or ["- nothing yet"])
    out += ["", "slipping:"] + ([line(i) for i in bad[:limit]] or ["- nothing yet"])
    return out + [""]


def progress_md(rows: list[dict]) -> str:
    rows = sorted([r for r in rows if r.get("total") is not None], key=lambda r: r["date"])
    L = ["# speaking progress", "",
         "every call scored by wellspoken, oldest first. generated by `wellspoken.py`: do not edit by hand.",
         "the same audio can score about 12 points apart, so trust trends over several calls, not one call.", ""]
    if not rows:
        return "\n".join(L + ["no scored calls yet."]) + "\n"
    keys = ["total", *CATEGORIES, *sub_keys(rows), *NUMBERS]
    if len(rows) >= 2:
        L += ["## what changed", ""]
        L += _moves(f"first call ({rows[0]['date'][:10]}) vs latest ({rows[-1]['date'][:10]})", _compare(rows[:1], rows[-1:], keys))
        if len(rows) >= 6:
            n = min(5, len(rows) // 2)
            L += _moves(f"last {n} calls vs the {n} before", _compare(rows[-2 * n:-n], rows[-n:], keys))
    cols = [("total", "index"), *[(k, v[0]) for k, v in CATEGORIES.items()],
            ("wpm", "wpm"), ("fillers_per_min", "fillers/min"), ("hedges_per_min", "hedges/min"), ("talk_ratio", "talk %")]
    L += ["## every call", "", "| date | call | " + " | ".join(c[1] for c in cols) + " |",
          "|---|---|" + "---|" * len(cols)]
    for r in rows:
        L.append(f"| {r['date'][:10]} | [{r['title']}]({r['call']}.md) | " + " | ".join(fmt(r.get(c[0])) for c in cols) + " |")
    subs = sub_keys(rows)
    if subs:
        L += ["", "## sub-scores per call", "", "| date | " + " | ".join(sub_label(k) for k in subs) + " |",
              "|---|" + "---|" * len(subs)]
        for r in rows:
            L.append(f"| {r['date'][:10]} | " + " | ".join(fmt(r.get(k)) for k in subs) + " |")
    L += ["", "chart: [index.html](index.html) · data: `ledger.jsonl`"]
    return "\n".join(L) + "\n"
