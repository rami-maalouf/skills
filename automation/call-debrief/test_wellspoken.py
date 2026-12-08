#!/opt/homebrew/bin/python3
"""offline tests for wellspoken.py and report.py (no network, no keychain, no launchctl).
run: /opt/homebrew/bin/python3 test_wellspoken.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ.update(OPENOATS_WATCH_DIR=str(tmp / "OpenOats"), WELLSPOKEN_STATE_DIR=str(tmp / "state"),
                  WELLSPOKEN_NO_KICK="1", WELLSPOKEN_QUIET="1")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import report  # noqa: E402
import wellspoken as w  # noqa: E402

passed = 0


def check(cond, what):
    global passed
    if not cond:
        raise SystemExit(f"FAIL: {what}")
    passed += 1


def utt(spk, a, b):
    return {"speaker": spk, "start": a, "end": b}


# speaker choice: the speaker whose speech sits on rami's mic wins, and only when it is clear
mic = [{"startMs": 0, "endMs": 10_000}, {"startMs": 30_000, "endMs": 40_000}]
s = {"diarization": {"utterances": [utt("A", 0, 9_000), utt("B", 12_000, 28_000), utt("A", 31_000, 39_000)]}}
check(w.choose_speaker(s, mic) == "A", "picks the speaker on the mic")
s = {"diarization": {"utterances": [utt("A", 0, 5_000), utt("B", 5_000, 10_000)]}}
check(w.choose_speaker(s, mic) is None, "no pick when two speakers share the mic equally")
s = {"diarization": {"utterances": [utt("A", 12_000, 28_000), utt("B", 41_000, 50_000)]}}
check(w.choose_speaker(s, mic) is None, "no pick when nobody is on the mic")
check(w.choose_speaker({}, mic) is None, "no pick without a diarization")

# the y-range zooms to the data on round steps and stays inside the scale
lo, hi, ticks = report._domain([812, 815], 1000, 25)
check(lo <= 812 and hi >= 815 and hi <= 1000 and (hi - lo) / 25 >= 4, f"zoomed domain {lo}-{hi}")
check(ticks[0] == lo and ticks[-1] == hi, "ticks span the domain")
lo, hi, _ = report._domain([99, 100], 100, 5)
check(hi == 100 and lo >= 0, "domain never goes past the maximum")

# request: queues by name without reading the transcript, and resets the failure budget
watch = Path(os.environ["OPENOATS_WATCH_DIR"]); watch.mkdir(parents=True)
(watch / "2026-11-17-1304-old.md").write_text("x")
(watch / "2026-11-18-0900-new.md").write_text("x")
os.utime(watch / "2026-11-17-1304-old.md", (1, 1))
fails = Path(os.environ["WELLSPOKEN_STATE_DIR"]) / "failures"; fails.mkdir(parents=True)
(fails / "2026-11-18-0900-new.count").write_text("3")
w.request("latest")
check((Path(os.environ["WELLSPOKEN_STATE_DIR"]) / "requests/2026-11-18-0900-new.req").exists(), "latest queues the newest transcript")
check(not (fails / "2026-11-18-0900-new.count").exists(), "a request clears the failure count")
w.request("/some/where/2026-11-17_13-04.m4a")
check((Path(os.environ["WELLSPOKEN_STATE_DIR"]) / "requests/2026-11-17_13-04.req").exists(), "an audio path queues by its name")

# resolve: a transcript points at its audio and session through x_openoats_session
(watch / "2026-11-19-1000-call.md").write_text('---\ntitle: "A call"\ndate: 2026-11-19T10:00:00-05:00\nx_openoats_session: "session_2026-11-19_10-00-12"\n---\nbody\n')
c = w.resolve_call("2026-11-19-1000-call")
check(c.audio.name == "2026-11-19_10-00.m4a" and c.title == "A call", "transcript resolves to its audio")
check(w.call_start(c) == "2026-11-19T10:00:00-05:00", "call date comes from the transcript")
check(not c.mixed and c.tracks is None, "an old-layout call without a session folder has no separate tracks")

# openoats 2.3+: x_openoats_meeting points at Meetings/<id>/ with a mic and a system track and no
# combined file. the upload is mixed from both tracks, and rami's voice is found from them.
import subprocess  # noqa: E402
w.OPENOATS_MEETINGS = tmp / "Meetings"
mdir = w.OPENOATS_MEETINGS / "2026-12-08-140441-8b9c"; mdir.mkdir(parents=True)
(watch / "2026-12-08-1404-meeting.md").write_text('---\ntitle: "Dec 8"\ndate: 2026-12-08T14:04:41-05:00\nx_openoats_meeting: "2026-12-08-140441-8b9c"\n---\nbody\n')
c2 = w.resolve_call("2026-12-08-1404-meeting")
check(c2.mixed and c2.tracks == (mdir / "mic.m4a", mdir / "system.m4a") and c2.title == "Dec 8", "meeting transcript resolves to its two tracks")
try:
    w.score("2026-12-08-1404-meeting")
    check(False, "a meeting without tracks must fail")
except w.ScoreError as e:
    check("mic.m4a and system.m4a missing" in str(e), "missing tracks are named in the error")
# rami talks for the first 2 s, the other side for the last 2 s
for name, cond in (("mic", "lt(t,2)"), ("system", "gt(t,2)")):
    subprocess.run([w.FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"aevalsrc='if({cond},0.5*sin(2*PI*440*t),0)':d=4:s=16000",
                    "-c:a", "aac", str(mdir / f"{name}.m4a")], check=True)
segs = w.mic_segments(*c2.tracks)
check(len(segs) == 1 and segs[0]["startMs"] < 200 and 1800 <= segs[0]["endMs"] <= 2200, f"mic segments come from the meeting tracks: {segs}")
w.mix_tracks(c2)
out = subprocess.run(["/usr/bin/afinfo", str(c2.audio)], capture_output=True, text=True).stdout
check(c2.audio.parent == w.STATE_DIR / "mix" and "estimated duration: 4.0" in out, "the mix holds the whole call")
c2.audio.unlink()
(mdir / "meeting.json").write_text(json.dumps({"duration": 4.0, "endedAt": "2026-12-08T19:50:25Z",
                                                "meetingFile": str(watch / "2026-12-08-1404-meeting.md")}))
hit = w.match_audio({"duration": 5.5, "createdAt": "2026-12-08T20:00:00.000Z"})
check(hit is not None and hit.name == "2026-12-08-1404-meeting", "sync matches a wellspoken session to a meeting by length")
check(w.match_audio({"duration": 4.0, "createdAt": "2026-12-08T19:00:00.000Z"}) is None, "sync skips meetings that ended after the upload")

# ledger row and the page
sess = {"_id": "x1", "selectedSpeaker": "A", "duration": 600,
        "wellspokenIndexData": {"totalScore": 800, "categories": {
            "structure": {"score": 190}, "conciseness": {"score": 150}, "confidence": {"score": 120},
            "pronunciation": {"score": 140}, "fillerRate": {"score": 120},
            "pace": {"score": 80, "visualizationData": {"overallWPM": 140}}}},
        "meetingSpecificAnalysis": {"talkRatio": 40}}
row = w.ledger_row(sess, "2026-11-19-1000-call", "2026-11-19T10:00:00-05:00", "A call")
check(row["total"] == 800 and row["pace"] == 80 and row["wpm"] == 140 and row["title"] == "A call", "ledger row fields")
page = report.render([row, {**row, "session_id": "x2", "date": "2026-11-20T10:00:00-05:00", "total": 830}], w.CATEGORIES)
check("830" in page and "▲ 30" in page and "your previous call" in page, "page shows the latest score and its change")
check("no scored calls yet" in report.render([], w.CATEGORIES), "empty page explains how to start")

# the debrief report gets one speaking section, replaced (not stacked) when a call is scored again
(watch / "debriefs").mkdir()
rep = watch / "debriefs/2026-11-19-1000-call.md"
rep.write_text("# debrief\n\nbody\n")
w.append_to_debrief(c, row)
w.append_to_debrief(c, {**row, "total": 810})
text = rep.read_text()
check(text.count("## speaking score (wellspoken)") == 1 and "810 / 1000" in text and text.startswith("# debrief"), "debrief section appended once")
import speaking_notes as sn  # noqa: E402
check(sn.change("total", 830, (800.0, 1)) == "+30 better (vs previous call: 800)", "change: higher score is better")
check(sn.change("fillers_per_min", 5.0, (4.0, 3)) == "+1 worse (vs last 3 calls: 4)", "change: more fillers is worse")
check(sn.change("talk_ratio", 60, (50.0, 2)) == "+10 (vs last 2 calls: 50)", "change: talk ratio has no good direction")

# every metric is flattened, sub-scores included, counts become rates
full = {"_id": "x9", "wellspokenIndexData": {"totalScore": 803, "categories": {
    "structure": {"score": 170, "subMetrics": {"logicalSequence": {"score": 35}, "openingQuality": {"score": 32}}},
    "conciseness": {"score": 151, "visualizationData": {"totalWords": 2000, "totalSentences": 200, "longSentenceCount": 20,
                                                       "redundantPhraseCount": 30, "averageWordsPerSentence": 10}},
    "confidence": {"score": 128, "visualizationData": {"hedgesPerMinute": 1.5}},
    "pronunciation": {"score": 141, "visualizationData": {"clarityScore": 94, "flaggedWords": []}},
    "fillerRate": {"score": 126, "visualizationData": {"fillersPerMinute": 4.5, "durationSeconds": 600,
                                                      "breakdown": [{"word": "uh", "count": 30}, {"word": "um", "count": 10}]}},
    "pace": {"score": 87, "visualizationData": {"overallWPM": 137, "averageWPM": 168, "standardDeviation": 43}}}},
    "meetingSpecificAnalysis": {"talkRatio": 52, "longestMonologueSeconds": 63.7}}
m = sn.metrics(full)
check(m["sub_structure_logical_sequence"] == 35 and m["sub_structure_opening_quality"] == 32, "sub-scores flattened")
check(m["long_sentence_pct"] == 10.0 and m["redundant_per_100_words"] == 1.5 and m["uh_per_min"] == 3.0 and m["um_per_min"] == 1.0, "counts become rates")
check(m["speaking_min"] == 10.0 and m["flagged_words"] == 0 and m["wpm"] == 137, "plain numbers kept")
r1 = w.ledger_row(full, "c1", "2026-11-01T10:00:00", "one")
r2 = {**r1, "session_id": "x10", "call": "c2", "title": "two", "date": "2026-11-02T10:00:00", "total": 840, "fillers_per_min": 3.0}
note = sn.call_note(full, r2, [r1, r2])
check(note.startswith("---\ntags:\n  - speaking-score\n") and "\ntotal: 840\n" in note and "sub_structure_logical_sequence: 35" in note, "note frontmatter carries the metrics")
check("logical sequence" in note and "fillers per minute | 3 | -1.5 better" in note, "note tables show sub-scores and changes")
prog = sn.progress_md([r1, r2])
check("improving:" in prog and "wellspoken index: 803 -> 840" in prog and "fillers per minute: 4.5 -> 3" in prog, "progress lists what improved")
check("[two](c2.md)" in prog and "logical sequence" in prog, "progress links each call and lists sub-scores")

# a timed-out status check does not end the wait: the next check gets the result
answers = [TimeoutError("The read operation timed out"),
           {"status": "completed", "wellspokenIndexData": {"totalScore": 700}}]
def fake_get_session(sid):
    a = answers.pop(0)
    if isinstance(a, Exception):
        raise a
    return a
w.get_session, w.POLL_SECONDS = fake_get_session, 0
check(w.wait_for_result("x", [], c)["wellspokenIndexData"]["totalScore"] == 700, "a timeout while waiting is retried")

print(f"ok: {passed} checks passed")
