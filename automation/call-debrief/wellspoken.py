#!/opt/homebrew/bin/python3
"""wellspoken.py - score finished OpenOats calls with Wellspoken and track the scores over time.

commands:
  score <call>          upload one call, wait for the analysis, pick rami's voice, save the result
  request <call|latest> queue a call for the launchd agent (the debrief alert button and raycast use this)
  process               handle queued requests one by one (the launchd agent runs this)
  sync                  add every finished wellspoken session that the ledger does not have yet
  report                rebuild the trend page and progress.md from the ledger
  rebuild               re-read every saved raw result into the ledger, the call notes and the reports
  segments <call>       print when rami's mic was active, checked against the transcript (no upload)

<call> is a transcript name or path (2026-11-17-1304-slug[.md]), an audio name or path
(2026-11-17_13-04[.m4a]), or "latest" for the newest transcript.

wellspoken has no public api. this uses the same private endpoints as its desktop app (v0.7.3)
and the login that the app saved: the token file in its app support folder, decrypted with the
"Wellspoken Safe Storage" key from the macos keychain. the token is never printed or stored.
"""
from __future__ import annotations

import argparse
import array
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
WATCH_DIR = Path(os.environ.get("OPENOATS_WATCH_DIR", HOME / "Documents/transcriptions/OpenOats"))
OPENOATS_SESSIONS = HOME / "Library/Application Support/OpenOats/sessions"   # openoats before 2.3
OPENOATS_MEETINGS = HOME / "Library/Application Support/OpenOats/Meetings"   # openoats 2.3 and later
SPEAKING_DIR = Path(os.environ.get("WELLSPOKEN_SPEAKING_DIR", WATCH_DIR / "speaking"))
STATE_DIR = Path(os.environ.get("WELLSPOKEN_STATE_DIR", HOME / "Library/Application Support/openoats-debrief/wellspoken"))
TOKEN_FILE = HOME / "Library/Application Support/Wellspoken/.ws-auth-token"
API = "https://api.wellspoken.me/api"
LABEL = "com.rami.wellspoken-score"
NOTIFIER = "/opt/homebrew/bin/terminal-notifier"
FFMPEG = "/opt/homebrew/bin/ffmpeg"

from speaking_notes import CATEGORIES, call_note, change, metrics, progress_md, recent  # noqa: E402
POLL_SECONDS = 20
WAIT_MINUTES = int(os.environ.get("WELLSPOKEN_WAIT_MINUTES", "60"))
MAX_ATTEMPTS = 3


def log(msg: str) -> None:
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


class ScoreError(Exception):
    pass


# ---------------------------------------------------------------- calls

@dataclass
class Call:
    name: str              # the transcript name (debrief name), or the audio name when there is no transcript
    title: str
    audio: Path            # the file that is uploaded
    tracks: tuple[Path, Path] | None   # (rami's mic, the other side) when openoats kept them apart
    transcript: Path | None
    mixed: bool = False    # audio does not exist yet: score() mixes it from the tracks


def frontmatter(md: Path) -> dict[str, str]:
    text = md.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    out: dict[str, str] = {}
    for line in (m.group(1).splitlines() if m else []):
        k, sep, v = line.partition(":")
        if sep and not line.startswith(" "):
            out[k.strip()] = v.strip().strip('"')
    return out


def audio_name_for_session(session: str) -> str:
    # session_2026-11-17_13-04-36 -> 2026-11-17_13-04
    m = re.match(r"session_(\d{4}-\d{2}-\d{2}_\d{2}-\d{2})", session)
    if not m:
        raise ScoreError(f"cannot read the session name: {session}")
    return m.group(1)


def resolve_call(ref: str) -> Call:
    if ref == "latest":
        mds = sorted(WATCH_DIR.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not mds:
            raise ScoreError(f"no transcripts in {WATCH_DIR}")
        ref = str(mds[0])
    p = Path(ref)
    stem = p.name.removesuffix(".md").removesuffix(".m4a")
    md = WATCH_DIR / f"{stem}.md"
    m4a = WATCH_DIR / f"{stem}.m4a"
    if md.exists():
        fm = frontmatter(md)
        title = fm.get("title", stem)
        meeting = fm.get("x_openoats_meeting", "")
        if meeting:
            # openoats 2.3+: no combined file next to the transcript, only a mic and a system
            # track in Meetings/<id>/. score() mixes them into one file for the upload.
            mdir = OPENOATS_MEETINGS / meeting
            return Call(stem, title, STATE_DIR / "mix" / f"{stem}.m4a",
                        (mdir / "mic.m4a", mdir / "system.m4a"), md, mixed=True)
        session = fm.get("x_openoats_session", "")
        if not session:
            raise ScoreError(f"{md.name} has no x_openoats_meeting or x_openoats_session, so its audio cannot be found")
        audio = WATCH_DIR / f"{audio_name_for_session(session)}.m4a"
        return Call(stem, title, audio, session_tracks(OPENOATS_SESSIONS / session), md)
    if m4a.exists():
        # find the transcript that points at this audio, so results land next to its debrief
        for cand in WATCH_DIR.glob(f"{stem[:10]}-*.md"):
            session = frontmatter(cand).get("x_openoats_session", "")
            if session and audio_name_for_session(session) == stem:
                return resolve_call(str(cand))
        sdirs = sorted(OPENOATS_SESSIONS.glob(f"session_{stem}-*"))
        return Call(stem, stem, m4a, session_tracks(sdirs[0]) if sdirs else None, None)
    raise ScoreError(f"no transcript or audio called {stem} in {WATCH_DIR}")


def session_tracks(sdir: Path) -> tuple[Path, Path] | None:
    mic, other = sdir / "audio/mic.caf", sdir / "audio/sys.caf"
    return (mic, other) if mic.exists() and other.exists() else None


def mix_tracks(call: Call) -> None:
    """one file with everyone's voice, like the file openoats wrote before 2.3. the plain sum plus
    6 db matches the level of those files (mean about -23 db, checked on the 2026-12-08 calls), so
    new scores compare with old ones. the limiter only catches the rare peaks the sum pushes over."""
    call.audio.parent.mkdir(parents=True, exist_ok=True)
    mic, other = call.tracks
    mix = "amix=inputs=2:duration=longest:normalize=0,volume=6dB,alimiter=limit=0.95:level=0"
    r = subprocess.run([FFMPEG, "-y", "-v", "error", "-i", str(mic), "-i", str(other),
                        "-filter_complex", mix, "-ac", "1",
                        "-c:a", "aac", "-b:a", "96k", str(call.audio)], capture_output=True, text=True)
    if r.returncode != 0:
        call.audio.unlink(missing_ok=True)
        raise ScoreError(f"could not mix the mic and system tracks: {r.stderr.strip()[:300]}")


# ---------------------------------------------------------------- rami's voice: mic vs system tracks

FRAME_MS = 50
RATE = 8000


def track_db(path: Path) -> list[float]:
    """loudness per 50 ms frame, in dB, from a mono 8 kHz decode of one track."""
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
        capture_output=True, check=True,
    ).stdout
    samples = array.array("h")
    samples.frombytes(raw[: len(raw) - len(raw) % 2])
    n = RATE * FRAME_MS // 1000
    out = []
    for i in range(0, len(samples) - n + 1, n):
        chunk = samples[i : i + n]
        rms = math.sqrt(sum(x * x for x in chunk) / n)
        out.append(20 * math.log10(rms + 1.0))
    return out


def percentile(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, int(q * len(s)))] if s else 0.0


def mic_segments(mic_path: Path, sys_path: Path) -> list[dict[str, int]]:
    """times when rami spoke: his mic is loud while the other side (system audio) is quiet or much
    quieter. this drops the echo of other people that his mic picks up from the speakers. the
    result has the same shape the wellspoken desktop app sends: [{startMs, endMs}]."""
    if not (mic_path.exists() and sys_path.exists()):
        return []
    mic, sysa = track_db(mic_path), track_db(sys_path)
    n = min(len(mic), len(sysa))
    mic_on = percentile(mic[:n], 0.10) + 18      # 18 dB over the mic's own noise floor
    sys_on = percentile(sysa[:n], 0.10) + 18
    voiced = [mic[i] > mic_on and (sysa[i] < sys_on or mic[i] - sysa[i] > 12) for i in range(n)]
    segs: list[list[int]] = []
    for i, v in enumerate(voiced):
        if not v:
            continue
        start, end = i * FRAME_MS, (i + 1) * FRAME_MS
        if segs and start - segs[-1][1] <= 500:     # merge pauses shorter than half a second
            segs[-1][1] = end
        else:
            segs.append([start, end])
    return [{"startMs": a, "endMs": b} for a, b in segs if b - a >= 400]


def segments_summary(segs: list[dict[str, int]]) -> str:
    if not segs:
        return "no mic segments"
    total = sum(x["endMs"] - x["startMs"] for x in segs) / 1000
    longest = max(x["endMs"] - x["startMs"] for x in segs) / 1000
    return f"rami spoke about {total / 60:.1f} min in {len(segs)} segments (longest {longest:.0f} s)"


# ---------------------------------------------------------------- wellspoken api

_token: str | None = None


def token() -> str:
    global _token
    if _token:
        return _token
    blob = TOKEN_FILE.read_bytes() if TOKEN_FILE.exists() else b""
    if blob[:3] != b"v10":
        raise ScoreError("no saved wellspoken login: open the Wellspoken app and sign in")
    pw = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-s", "Wellspoken Safe Storage", "-a", "Wellspoken", "-w"],
        capture_output=True, text=True,
    )
    if pw.returncode != 0:
        raise ScoreError("cannot read the Wellspoken key from the keychain (allow /usr/bin/security when macos asks)")
    key = hashlib.pbkdf2_hmac("sha1", pw.stdout.strip().encode(), b"saltysalt", 1003, 16)
    out = subprocess.run(
        ["/usr/bin/openssl", "enc", "-d", "-aes-128-cbc", "-K", key.hex(), "-iv", (b" " * 16).hex()],
        input=blob[3:], capture_output=True,
    )
    if out.returncode != 0:
        raise ScoreError("cannot decrypt the saved wellspoken login")
    _token = out.stdout.decode().strip()
    return _token


def api(method: str, path: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"Bearer {token()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode(errors="replace")
        if e.code == 401:
            raise ScoreError("wellspoken rejected the saved login (401): open the Wellspoken app and sign in again")
        raise ScoreError(f"{method} {path} -> http {e.code}: {detail}")
    return payload.get("data", payload) if isinstance(payload, dict) else payload


def get_session(sid: str) -> dict:
    data = api("GET", f"/echo/record-meeting/sessions/{sid}")
    return data.get("session", data) if isinstance(data, dict) else data


def upload(call: Call, segs: list[dict[str, int]]) -> str:
    q = urllib.parse.urlencode({"topic": call.title, "contentType": "audio/m4a", "platform": "desktop"})
    up = api("GET", f"/echo/record-meeting/upload-url?{q}")
    url, sid = up.get("uploadUrl"), up.get("sessionId")
    if not url or not sid:
        raise ScoreError(f"unexpected upload-url response keys: {sorted(up)}")
    body = call.audio.read_bytes()
    log(f"uploading {len(body) / 1e6:.1f} MB as session {sid}")
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, data=body, method="PUT", headers={
                "Content-Type": "audio/m4a", "Content-Length": str(len(body))})
            with urllib.request.urlopen(req, timeout=600):
                break
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == 3:
                raise ScoreError(f"audio upload failed: {e}")
            log(f"upload attempt {attempt} failed ({e}); retrying")
            time.sleep(2 ** attempt)
    confirm: dict = {"sessionId": sid}
    if segs:
        confirm["micActiveSegments"] = segs
    api("POST", "/echo/record-meeting/confirm-upload", confirm)
    return sid


def speaker_overlap(session: dict, segs: list[dict[str, int]]) -> dict[str, float]:
    """milliseconds of each wellspoken speaker's speech that falls inside rami's mic segments,
    as a share of that speaker's total speech."""
    utts = (session.get("diarization") or {}).get("utterances") or []
    total: dict[str, int] = {}
    inside: dict[str, int] = {}
    for u in utts:
        spk, a, b = str(u.get("speaker")), int(u.get("start", 0)), int(u.get("end", 0))
        total[spk] = total.get(spk, 0) + (b - a)
        inside[spk] = inside.get(spk, 0) + sum(
            max(0, min(b, s["endMs"]) - max(a, s["startMs"])) for s in segs)
    return {k: inside[k] / total[k] for k in total if total[k] > 0}


def choose_speaker(session: dict, segs: list[dict[str, int]]) -> str | None:
    shares = speaker_overlap(session, segs)
    if not shares:
        return None
    ranked = sorted(shares.items(), key=lambda kv: kv[1], reverse=True)
    best, share = ranked[0]
    runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
    log("voice match per speaker: " + ", ".join(f"{k}={v:.0%}" for k, v in ranked))
    # confident only when most of that speaker's speech is on rami's mic and nobody else comes close
    return best if share >= 0.5 and share >= 2 * runner_up else None


def wait_for_result(sid: str, segs: list[dict[str, int]], call: Call) -> dict:
    deadline = time.time() + WAIT_MINUTES * 60
    asked_rami = picked = False
    last = ""
    while time.time() < deadline:
        try:
            s = get_session(sid)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            # a slow or dropped status check is not a failed call: keep waiting until the deadline
            # (http errors such as 401 are ScoreErrors and still stop the wait)
            log(f"status check failed ({e}); trying again")
            time.sleep(POLL_SECONDS)
            continue
        status = s.get("status", "")
        if status != last:
            log(f"status: {status}")
            last = status
        if status == "failed":
            raise ScoreError(f"wellspoken could not analyze the call (session {sid})")
        if status == "awaiting_speaker_pick" and not picked:
            spk = choose_speaker(s, segs) if segs else None
            if spk:
                api("POST", f"/echo/record-meeting/sessions/{sid}/speaker-pick", {"speakerId": spk})
                log(f"picked speaker {spk} as rami")
                picked = True
            elif not asked_rami:
                log("not sure which voice is rami's: asking him to pick it in the app")
                notify("Pick your voice in Wellspoken", call.name,
                       "Wellspoken could not tell which speaker you are. Open the app and pick your voice.",
                       execute="open -a Wellspoken")
                asked_rami = True
        if status == "completed":
            if segs and not picked:
                spk = choose_speaker(s, segs)
                if spk and spk != str(s.get("selectedSpeaker")):
                    log(f"wellspoken chose speaker {s.get('selectedSpeaker')}, the mic says {spk}: repicking")
                    api("POST", f"/echo/record-meeting/sessions/{sid}/repick", {"speakerId": spk})
                    picked = True
                    time.sleep(POLL_SECONDS)
                    continue
            if (s.get("wellspokenIndexData") or {}).get("totalScore") is not None:
                return s
        time.sleep(POLL_SECONDS)
    raise ScoreError(f"no result after {WAIT_MINUTES} min (session {sid}); `process` will keep checking it")


# ---------------------------------------------------------------- ledger and reports

LEDGER = SPEAKING_DIR / "ledger.jsonl"


def read_ledger() -> list[dict]:
    if not LEDGER.exists():
        return []
    return [json.loads(l) for l in LEDGER.read_text().splitlines() if l.strip()]


def write_ledger(rows: list[dict]) -> None:
    SPEAKING_DIR.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: r["date"])
    tmp = LEDGER.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    tmp.replace(LEDGER)


def ledger_row(s: dict, call_name: str, call_date: str, title: str | None = None) -> dict:
    return {
        "date": call_date,
        "call": call_name,
        "title": title or s.get("aiGeneratedMeetingName") or s.get("topic") or call_name,
        "session_id": s.get("_id"),
        "speaker": s.get("selectedSpeaker"),
        "scored_at": (s.get("wellspokenIndexData") or {}).get("generatedAt"),
        **metrics(s),
    }


def save_result(s: dict, call: Call) -> dict:
    sdir = SPEAKING_DIR / "sessions"
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / f"{s['_id']}.json").write_text(json.dumps(s, ensure_ascii=False, indent=1))
    date = call_start(call)
    # one row per call: scoring a call again replaces its earlier score
    rows = [r for r in read_ledger() if r.get("session_id") != s["_id"] and r.get("call") != call.name]
    row = ledger_row(s, call.name, date, call.title if call.transcript else None)
    rows.append(row)
    write_ledger(rows)
    write_call_note(s, row, rows)
    append_to_debrief(call, row)
    build_report()
    return row


def call_start(call: Call) -> str:
    if call.transcript:
        d = frontmatter(call.transcript).get("date")
        if d:
            return d
    m = re.match(r"(\d{4}-\d{2}-\d{2})_(\d{2})-(\d{2})", call.audio.stem)
    return f"{m.group(1)}T{m.group(2)}:{m.group(3)}:00" if m else datetime.now().isoformat(timespec="seconds")


def write_call_note(s: dict, row: dict, rows: list[dict]) -> None:
    (SPEAKING_DIR / f"{row['call']}.md").write_text(call_note(s, row, rows))


def append_to_debrief(call: Call, row: dict) -> None:
    report = WATCH_DIR / "debriefs" / f"{call.name}.md"
    if not report.exists():
        return
    text = report.read_text()
    marker = "## speaking score (wellspoken)"
    text = text.split("\n" + marker)[0].rstrip() + "\n"
    cats = ", ".join(f"{label} {row.get(k)}/{mx}" for k, (label, mx) in CATEGORIES.items())
    rows = read_ledger()
    nums = (f"{row.get('wpm')} wpm, {row.get('fillers_per_min')} fillers/min, {row.get('hedges_per_min')} hedges/min, "
            f"you talked {row.get('talk_ratio')}% of the time")
    text += (f"\n{marker}\n\n**{row['total']} / 1000** ({change('total', row['total'], recent(rows, row['date'], 'total'))}). "
             f"{cats}. {nums}.\n\nall metrics and feedback: `../speaking/{call.name}.md` · every call: `../speaking/progress.md`\n")
    report.write_text(text)


def build_report() -> None:
    from report import render  # sibling module: the trend page
    rows = read_ledger()
    SPEAKING_DIR.mkdir(parents=True, exist_ok=True)
    (SPEAKING_DIR / "index.html").write_text(render(rows, CATEGORIES))
    (SPEAKING_DIR / "progress.md").write_text(progress_md(rows))


# ---------------------------------------------------------------- notify

def notify(title: str, subtitle: str, message: str, execute: str | None = None) -> None:
    if os.environ.get("WELLSPOKEN_QUIET") == "1" or not Path(NOTIFIER).exists():
        return
    cmd = [NOTIFIER, "-title", title, "-subtitle", subtitle, "-message", message, "-sound", "Glass"]
    if execute:
        cmd += ["-execute", execute]
    subprocess.run(cmd, capture_output=True)


# ---------------------------------------------------------------- commands

def score(ref: str, dry_run: bool = False) -> dict | None:
    call = resolve_call(ref)
    if call.mixed:
        missing = [t.name for t in call.tracks if not t.exists()]
        if missing:
            raise ScoreError(f"no audio for {call.name}: {' and '.join(missing)} missing in {call.tracks[0].parent} "
                             "(is 'save audio' on in OpenOats?)")
    elif not call.audio.exists():
        raise ScoreError(f"no audio for {call.name}: {call.audio.name} is missing (is 'save audio' on in OpenOats?)")
    segs = mic_segments(*call.tracks) if call.tracks else []
    log(f"{call.name}: audio {call.audio.name}{' (mixed from the mic and system tracks)' if call.mixed else ''}, "
        f"{len(segs)} mic segments "
        + ("(separate tracks found)" if segs else "(no separate tracks: wellspoken or rami picks the voice)"))
    if dry_run:
        log(segments_summary(segs))
        return None
    pending = STATE_DIR / "pending" / f"{call.name}.json"
    pending.parent.mkdir(parents=True, exist_ok=True)
    if pending.exists():
        sid = json.loads(pending.read_text())["session_id"]
        log(f"resuming wellspoken session {sid}")
    else:
        if call.mixed:
            mix_tracks(call)
        try:
            sid = upload(call, segs)
        finally:
            if call.mixed:
                call.audio.unlink(missing_ok=True)   # the tracks in openoats stay the source
        pending.write_text(json.dumps({"session_id": sid, "segments": segs}))
    s = wait_for_result(sid, segs, call)
    row = save_result(s, call)
    pending.unlink(missing_ok=True)
    log(f"done: {row['total']}/1000 -> {SPEAKING_DIR / (call.name + '.md')}")
    notify("Speaking score ready", call.name, f"{row['total']}/1000. Tap to read the feedback.",
           execute=f"open '{SPEAKING_DIR / (call.name + '.md')}'")
    return row


def request(ref: str) -> None:
    """queue a call. this runs from an alert button or raycast, which have no full disk access,
    so it must not read files under ~/Documents: it uses names and file dates only, and the
    launchd agent (which has access) resolves and checks the call."""
    if ref == "latest":
        mds = sorted(WATCH_DIR.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not mds:
            raise ScoreError(f"no transcripts in {WATCH_DIR}")
        ref = mds[0].name
    name = Path(ref).name.removesuffix(".md").removesuffix(".m4a")
    req = STATE_DIR / "requests" / f"{name}.req"
    req.parent.mkdir(parents=True, exist_ok=True)
    req.write_text(datetime.now().isoformat(timespec="seconds") + "\n")
    (STATE_DIR / "failures" / f"{name}.count").unlink(missing_ok=True)   # an explicit request gets a fresh budget
    print(f"queued {name} for a wellspoken score")
    if os.environ.get("WELLSPOKEN_NO_KICK") != "1":
        subprocess.run(["launchctl", "kickstart", f"gui/{os.getuid()}/{LABEL}"], capture_output=True)
        notify("Scoring your speaking", name, "Uploading to Wellspoken. The score arrives in a few minutes.")


def process() -> int:
    lock = STATE_DIR / ".lock"
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        lock.mkdir()
    except FileExistsError:
        pid = (lock / "pid").read_text().strip() if (lock / "pid").exists() else ""
        if pid and subprocess.run(["ps", "-p", pid, "-o", "args="], capture_output=True, text=True).stdout.find("wellspoken") >= 0:
            return 0
        log(f"stale lock (pid {pid or 'unknown'}) - taking it over")
    (lock / "pid").write_text(str(os.getpid()))
    failed_dir = STATE_DIR / "failed"
    try:
        while True:
            reqs = sorted((STATE_DIR / "requests").glob("*.req"), key=lambda p: p.stat().st_mtime)
            if not reqs:
                return 0
            req = reqs[0]
            name = req.stem
            counter = STATE_DIR / "failures" / f"{name}.count"
            try:
                score(name)
                req.unlink(missing_ok=True)
                counter.unlink(missing_ok=True)
            except Exception as e:  # one bad call must not block the queue
                fails = int(counter.read_text()) + 1 if counter.exists() else 1
                counter.parent.mkdir(parents=True, exist_ok=True)
                counter.write_text(str(fails))
                log(f"{name} failed (attempt {fails}/{MAX_ATTEMPTS}): {e}")
                if fails >= MAX_ATTEMPTS:
                    failed_dir.mkdir(parents=True, exist_ok=True)
                    req.replace(failed_dir / req.name)
                    notify("Speaking score failed", name, str(e)[:200],
                           execute=f"open '{HOME / 'Library/Logs/OpenOatsDebrief/wellspoken.log'}'")
                else:
                    req.touch()  # move it to the back of the queue; the next agent run retries it
                    return 1
    finally:
        import shutil
        shutil.rmtree(lock, ignore_errors=True)


def sync() -> None:
    """add finished sessions the ledger lacks, e.g. ones recorded or uploaded in the app itself."""
    data = api("GET", "/echo/record-meeting/sessions?limit=200")
    sessions = data if isinstance(data, list) else data.get("sessions", [])
    have = {r.get("session_id") for r in read_ledger()}
    added = 0
    for brief in sessions:
        if brief.get("status") != "completed" or brief.get("_id") in have:
            continue
        s = get_session(brief["_id"])
        if (s.get("wellspokenIndexData") or {}).get("totalScore") is None:
            continue
        call = match_audio(s)
        if call and call.name in {r.get("call") for r in read_ledger()}:
            continue  # that call already has a (newer) score; keep it
        if call:
            save_result(s, call)
        else:  # recorded outside openoats: keep it in the ledger under its own title
            rows = read_ledger()
            rows.append(ledger_row(s, s["_id"], s.get("createdAt", "")[:19]))
            write_ledger(rows)
        added += 1
    build_report()
    log(f"sync: {added} session(s) added, ledger has {len(read_ledger())}")


def rebuild() -> None:
    """re-create every ledger row, call note and the reports from the saved raw results, e.g. after
    a new metric is added. each row keeps its call, date and title; only the metrics are re-read."""
    rows = []
    for r in read_ledger():
        raw = SPEAKING_DIR / "sessions" / f"{r['session_id']}.json"
        if not raw.exists():
            log(f"no raw result for {r['call']} ({r['session_id']}): kept as it is")
            rows.append(r)
            continue
        rows.append(ledger_row(json.loads(raw.read_text()), r["call"], r["date"], r.get("title")))
    write_ledger(rows)
    rows = read_ledger()
    for r in rows:
        raw = SPEAKING_DIR / "sessions" / f"{r['session_id']}.json"
        if raw.exists():
            write_call_note(json.loads(raw.read_text()), r, rows)
    build_report()
    log(f"rebuilt {len(rows)} call(s): notes, progress.md, index.html")


def match_audio(s: dict) -> Call | None:
    """the openoats call whose audio has the same length and was recorded before the upload."""
    dur = s.get("duration") or 0
    created = s.get("createdAt", "")
    for mj in OPENOATS_MEETINGS.glob("*/meeting.json"):   # openoats 2.3+
        info = json.loads(mj.read_text())
        if info.get("endedAt", "")[:19] > created[:19] or abs((info.get("duration") or 0) - dur) > 3:
            continue
        try:
            return resolve_call(Path(info.get("meetingFile", "")).name)
        except ScoreError:
            continue   # the transcript was renamed or deleted
    for m4a in WATCH_DIR.glob("*.m4a"):
        if datetime.fromtimestamp(m4a.stat().st_mtime, timezone.utc).isoformat() > created:
            continue
        out = subprocess.run(["/usr/bin/afinfo", str(m4a)], capture_output=True, text=True).stdout
        m = re.search(r"estimated duration: ([\d.]+)", out)
        if m and abs(float(m.group(1)) - dur) <= 3:
            return resolve_call(str(m4a))
    return None


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("score"); p.add_argument("call"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("request"); p.add_argument("call")
    sub.add_parser("process"); sub.add_parser("sync"); sub.add_parser("report"); sub.add_parser("rebuild")
    p = sub.add_parser("segments"); p.add_argument("call")
    a = ap.parse_args()
    try:
        if a.cmd == "score":
            score(a.call, a.dry_run)
        elif a.cmd == "segments":
            score(a.call, dry_run=True)
        elif a.cmd == "request":
            request(a.call)
        elif a.cmd == "process":
            return process()
        elif a.cmd == "sync":
            sync()
        elif a.cmd == "rebuild":
            rebuild()
        elif a.cmd == "report":
            build_report()
            print(SPEAKING_DIR / "index.html")
    except ScoreError as e:
        log(f"error: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
