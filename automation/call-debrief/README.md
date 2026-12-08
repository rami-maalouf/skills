# call-debrief pipeline

an always-on loop that watches for new call transcripts and turns each one into a single, honest debrief - relationship reads per person, communication coaching, and a strategy pressure-test - then pings you to go read it.

## what happens, end to end

1. you finish a call. OpenOats drops a transcript into `~/Documents/transcriptions/OpenOats/`.
2. a `launchd` agent notices (immediately via WatchPaths, and every 2 min as a fallback) and runs `watch-openoats.sh`. a new file is left alone until it has been quiet for 60s (so a half-written transcript is never processed), then picked up on the next tick - so a debrief typically starts within ~1-3 min of the call ending.
3. for each new, finished file (newest call first), `run-debrief.sh` runs the chain headless on **Claude Opus 5.5** (`claude -p`). if claude fails or writes no report (session limit, outage), the same prompt runs on **Codex** (`codex exec`) as a backup, and the banner says the backup wrote it. the chain runs three skills and synthesizes one report:
   - **relationship-debrief** (backbone): who was on the call, a per-person read, how you showed up, and what to do better with each person next time.
   - **communication-analysis**: detailed coaching on your own delivery (run on your de-echoed turns).
   - **co-ceo**: a pressure-test of the decisions and plans discussed.
4. the report is written to `~/Documents/transcriptions/OpenOats/debriefs/<call>.md`.
5. if both engines fail, the run is retried silently on the next tick, up to **3 attempts total**. after the 3rd failure the file is **quarantined** - the watcher stops touching it - and you get ONE loud alert that includes the actual error line from the log, with a **Retry now** button. the matching banner stays in Notification Center until dismissed, so tapping it hours later also retries. you can also re-arm from a terminal any time:

   ```bash
   # one call (name with or without .md), or no args = everything quarantined
   ~/.mac-automations/openoats-debrief/retry-debrief.sh [<call-name>]
   ```

   a retry gets a fresh budget of 3 attempts. the retry goes through `launchctl kickstart`, so it runs in the launchd agent's own Full-Disk-Access context regardless of who clicked.
6. you're alerted two ways: an audible banner (pierces Focus/Do Not Disturb) and a **sticky critical alert that stays on screen until you act** - click "Open debrief" to open the report. (macOS has no scriptable "priority level" beyond this; true Time Sensitive/Critical alerts need Apple entitlements a shell tool can't have. The critical modal alert is the max, and it survives because the launchd plist sets `AbandonProcessGroup`.)
   - **while presenting**, the sticky modal is suppressed and you get only the quiet banner - so nothing pops over a shared screen. `presenting-check.sh` decides this by checking whether one of your meeting apps is **actively using the mic right now** (Zoom, Zen/Google Meet, Slack huddle, Screen Studio, OpenOats) - a far more reliable signal than "screen is shared" (macOS won't expose that) or "app is open" (Zen is always open) or "mic busy" (system/streaming apps hold the mic when you're not on a call). It uses the CoreAudio per-process input API, so an app only counts when it's genuinely in a call. For anything not covered, `touch ~/.openoats-presenting` forces quiet mode (delete when done).

## speaking score over time (wellspoken)

the debrief gives coaching in words. this adds a number you can track: the **Wellspoken Index** (0-1000), split into structure 250, conciseness 200, confidence 150, pronunciation 150, filler rate 150 and pace 100, with Wellspoken's feedback for each.

- **you decide per call.** the "Call debrief ready" alert has a **Score speaking** button. it uploads the **full call audio** (everyone's voice) to Wellspoken's servers, so press it only for calls you are fine sending there. no alert (you were presenting, or you want an older call)? use the Raycast command **Score Call Speaking** (blank = latest call), or `~/.mac-automations/openoats-debrief/wellspoken.py request <call|latest>`.
- **which audio.** OpenOats 2.3 (running since 2026-12-08) changed where it saves a call. before 2.3, the transcript has `x_openoats_session`, the combined call audio sits next to it (`2026-11-17_13-04.m4a`), and the separate tracks are in `~/Library/Application Support/OpenOats/sessions/<session>/audio/`. from 2.3, the transcript has `x_openoats_meeting`, and there is no combined file: only `mic.m4a` and `system.m4a` in `~/Library/Application Support/OpenOats/Meetings/<id>/`. for those calls the script mixes the two tracks into one file just before the upload (the sum plus 6 dB, the same loudness as the old combined files, so scores stay comparable) and deletes the mix after the upload. both layouts work.
- **who is who.** OpenOats keeps your mic and the other side as separate tracks (`mic.caf` and `sys.caf` before 2.3, `mic.m4a` and `system.m4a` from 2.3). the script finds the times your mic was loud while the other side was quiet (OpenOats already removes echo from the mic) and sends them to Wellspoken as `micActiveSegments`, the same hint its desktop app sends. if Wellspoken still asks which speaker you are, the script picks the speaker whose speech falls on your mic, only when one speaker covers at least half and twice the next one. otherwise you get a notification to pick your voice in the Wellspoken app, and the job collects the result once you do. when a call has no separate tracks, Wellspoken or you pick the voice.
- **where results go** (local only, in `~/Documents/transcriptions/OpenOats/speaking/`):
  - `ledger.jsonl`: one row per call with every number Wellspoken returns: the total, the six categories, their sub-scores (logical sequence, transitions, signposting, opening, closing, word choice, word economy, sentence length, hedging, uptalk, assertiveness, pause timing, words per minute), and the raw numbers turned into rates so calls of any length compare (long sentences %, redundant phrases per 100 words, hedges, fillers, "uh" and "um" per minute, clarity, pace, talk ratio, longest monologue). scoring a call again replaces its row
  - `<call>.md`: every one of those numbers as properties at the top (snake_case, so Obsidian Bases can filter and chart them) and in tables with the change against your last 5 calls (marked better or worse where a direction makes sense), then your filler words and hedge phrases with counts, Wellspoken's feedback, the conversation patterns, and its tighter rewrites of your own sentences
  - `progress.md`: every call in one markdown table (scores and sub-scores), plus what improved and what slipped: first call vs latest, and the last 5 calls vs the 5 before
  - `index.html`: the trend page (the total over time, each category over time, a table of every call)
  - `sessions/<id>.json`: the full raw Wellspoken result, for later analysis
  - the call's debrief report gets a short "speaking score (wellspoken)" section at the end
- **how it talks to Wellspoken.** Wellspoken has no public api. `wellspoken.py` uses the private endpoints of its desktop app (v0.7.3: `GET /echo/record-meeting/upload-url`, a `PUT` of the audio, `POST /confirm-upload`, then `GET /sessions/<id>` until `completed`) and the login the app saved: its `.ws-auth-token` file, decrypted with the "Wellspoken Safe Storage" keychain key (Electron safeStorage). the token is never printed or written anywhere. if macos asks whether `security` may use that key, choose **Always Allow**. a Wellspoken update can break this; a `401` means: open the app and sign in again.
- **the job.** a second launchd agent, `com.rami.wellspoken-score`, wakes when a request lands in its queue (`~/Library/Application Support/openoats-debrief/wellspoken/requests/`) and every 10 min as a fallback. it runs `/bin/zsh wellspoken-agent.sh`, so it has the same Full Disk Access as the debrief. a request only writes a file and kicks the agent: the alert button and Raycast have no Full Disk Access, so they never read your transcripts themselves. a failed call is retried on the next runs, up to 3 times, then moved to `wellspoken/failed/` with one notification. an upload that is still being analyzed is resumed, not uploaded again (`wellspoken/pending/`). log: `~/Library/Logs/OpenOatsDebrief/wellspoken.log`.
- **other commands**: `wellspoken.py sync` adds finished Wellspoken sessions the ledger lacks (for example calls you recorded in the app itself; it matches them to OpenOats calls by length, in both layouts). `wellspoken.py report` rebuilds the page and `progress.md`. `wellspoken.py rebuild` re-reads every saved raw result (`sessions/<id>.json`) into the ledger and the notes, so a metric added later fills in the whole history. `wellspoken.py segments <call>` shows how much of a call the mic says you spoke, without uploading.
- **tests**: `/opt/homebrew/bin/python3 ai-agents-config/automation/call-debrief/test_wellspoken.py` (offline: speaker choice, axis range, queue, ledger, page).

## requirements (macOS Full Disk Access)

A background launchd agent on macOS cannot read file contents under `~/Documents` or touch the iCloud vault without **Full Disk Access**, and cannot even open a script that lives under `~/Documents`. So:

- the runtime scripts are **copied** (not symlinked) to `~/.mac-automations/openoats-debrief/`, out of the protected folder.
- you must grant Full Disk Access to `/bin/zsh` once: System Settings > Privacy & Security > Full Disk Access > + > Cmd+Shift+G > `/bin/zsh` > Open, toggle ON. `/bin/zsh` is chosen because it is a stable path and the agent's actual process (the `claude` binary, whose path changes each update, inherits access as a child).

Without this, the agent runs but can see only filenames - every debrief fails to read the transcript.

## install / uninstall

```bash
# install and start watching (safe: it seeds the current backlog as already-done)
zsh ai-agents-config/automation/call-debrief/install.sh

# stop watching
launchctl bootout gui/$(id -u)/com.rami.openoats-debrief.watch
```

The scripts live in this repo (source of truth). `install.sh` **copies** them to `~/.mac-automations/openoats-debrief/` and registers the launchd agent, matching your existing `com.rami.*` automations. **Because the runtime is a copy, re-run `install.sh` after editing any script or `debrief-prompt.md`** - editing the repo copy alone does not affect the running agent.

## tests

```bash
# unit-tests the watcher logic (new-file detection, freshness skip, dedup, retry, quarantine, re-arm, lock) in a
# sandbox with a stub runner - no claude calls, no real dirs. exits non-zero on any failure.
zsh ai-agents-config/automation/call-debrief/test-watcher.sh
```

## run one by hand (no waiting for a call)

```bash
ai-agents-config/automation/call-debrief/run-debrief.sh \
  "/Users/rami/Documents/transcriptions/OpenOats/<some-call>.md"
```

## apply the per-person proposals

The debrief leaves per-person CRM updates as proposals (the `#meeting` note is already written). When you've read a report and want its person-note updates applied to `My Social Circle/`:

```bash
# preview only - writes nothing
ai-agents-config/automation/call-debrief/apply-proposals.sh "<report.md>" --dry-run

# apply (additive only: creates missing notes, appends a dated debrief note +
# a "How to communicate with them" section + #ref/convo tasks; never overwrites)
ai-agents-config/automation/call-debrief/apply-proposals.sh "<report.md>"
```

It prints a CREATED / UPDATED / TASKS ADDED / SKIPPED ledger so you see exactly what changed.

## knobs

- **model**: claude runs `claude-opus-5-5` (override with `DEBRIEF_MODEL`). codex runs its configured default from `~/.codex/config.toml` (override with `DEBRIEF_CODEX_MODEL`).
- **engines**: `DEBRIEF_ENGINES` (default `claude codex`) is the order engines are tried in. `DEBRIEF_ENGINES=codex` runs the backup alone; `DEBRIEF_MODEL=bogus-model` makes claude fail fast so you can watch the fallback end to end.
- **responsiveness**: `StartInterval` (in `install.sh`'s plist, default 120s) is the fallback poll cadence; `OPENOATS_STABLE_SECONDS` (default 60) is how long a file must be quiet before processing. Re-run `install.sh` after changing the interval.
- **prompt / chain**: edit `debrief-prompt.md` to change what runs, then re-run `install.sh` to sync it to the runtime copy.

## files

| file | role |
|---|---|
| `debrief-prompt.md` | the orchestration prompt the headless run follows |
| `run-debrief.sh` | runs the chain on one transcript, then notifies |
| `watch-openoats.sh` | finds new+finished transcripts, calls the runner, tracks state + failure counts (paths overridable via `OPENOATS_*` env for testing) |
| `retry-debrief.sh` | re-arms quarantined (3x-failed) debriefs and kickstarts the watcher; wired to the failure notification's click/buttons |
| `apply-proposals.sh` + `apply-proposals-prompt.md` | applies a report's per-person CRM proposals (additive; `--dry-run`) |
| `test-watcher.sh` | unit tests for the watcher logic |
| `install.sh` | copies runtime out of ~/Documents, seeds state, installs both launchd agents |
| `wellspoken.py` | speaking scores: queue, upload, pick your voice, wait, save the ledger, notes and page |
| `report.py` | the speaking-score trend page (`index.html`) |
| `speaking_notes.py` | flattens every Wellspoken metric; writes the call notes and `progress.md` |
| `wellspoken-agent.sh` | launchd entry for `com.rami.wellspoken-score` |
| `test_wellspoken.py` | offline tests for the speaking-score code |

## state & logs

- processed-file ledger: `~/Library/Application Support/openoats-debrief/.processed`
- failure counters: `~/Library/Application Support/openoats-debrief/failures/<call>.md.count` (3 = quarantined; cleared by success or `retry-debrief.sh`)
- logs: `~/Library/Logs/OpenOatsDebrief/` (`watch.*.log`, and `<call>.log` per run)
- to re-debrief a call: delete its line from `.processed`; it is picked up within ~2 min.
- max attempts knob: `OPENOATS_MAX_ATTEMPTS` (default 3; set it in the plist env if you ever want a different budget).

## notes

- runs unattended with `--dangerously-skip-permissions` and `--add-dir` scoped to the vault and the transcriptions folder - required for a headless agent that writes files with no human to approve prompts. the prompt is fixed and the inputs are your own transcripts.
- launchd will not start a second copy of the job while one is running, and the script also holds a lock - so overlapping triggers never double-process. a file that appears mid-run is caught on the next tick after the run finishes.
- the lock (`.lock/pid` in the state dir) records its owner. if that process is gone - a run killed mid-debrief never reaches its cleanup trap - the next tick takes the lock over and logs `stale lock ... taking it over` to `watch.out.log`. before this, one killed run on 2026-07-16 left a lock that made every later run exit silently until 2026-10-16.
- `install.sh` waits for an active debrief to finish before it copies scripts or reloads the agent, so reinstalling never kills a run.
- each run costs tokens (a full transcript through three skills). tune the model or trim the chain in `debrief-prompt.md` if it adds up.
