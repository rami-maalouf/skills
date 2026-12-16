---
name: time-today
description: Where did my time go today? Reads Rami's Dayflow screen timeline, labels every segment with his time taxonomy (area, tags, project, the exact act, a focus score), adds his own hourly Intent ratings, and replies with a short summary plus a visual day page - a timeline with one lane per area, focus and rating per hour, parts of the day, where the time went, tags and top acts. Use when Rami runs /time-today, asks where his time went, wants his day's (or yesterday's, or a date's) time metrics or productivity, or asks how much time went to slack, agents, a project or a person.
compatibility: >-
  macOS with the Dayflow app (reads ~/Library/Application Support/Dayflow/chunks.sqlite,
  read only). Needs python 3.11+ (run the scripts with uv or python3). Reads the taxonomy
  and writes labels in ~/Documents/life-os/planning/time-tracking/. Intent ratings need
  bunx and the calendar-metrics repo (convex login); without them the page shows focus only.
---

# time today

the daily read of the `time-tracking` project in `~/Documents/life-os/planning/time-tracking/` (read its `AGENTS.md` once if you need the why).

dayflow watches the screen and writes a short line about every 1 to 10 minutes. its own categories are free text and change every day, so this skill labels each line with rami's fixed taxonomy. a script does all the adding up and draws the page, so every number is exact. never add up minutes yourself.

## the laws

1. **numbers come from the script.** copy them. never estimate, round again, or add a number the report does not show.
2. **say only what dayflow saw.** dayflow sees the screen only. phone time, calls away from the mac and life away from the desk are not in it. never fill a gap with a guess.
3. **never guess a project.** an unknown project gets `? <name>` and goes to rami as a question.
4. **short.** the chat reply fits on one screen. the page carries the detail.

## confirmed context for the day

before labeling or resuming a partially labeled day, read `context.md` in that day’s data folder if present. carry rami’s confirmed assignments into the labels for matching observations, including corrections to earlier guesses. use the surrounding observations to place the work in time. a recap alone supplies no duration. when rami clarifies a day in chat, append the relevant context here, update the affected labels, and put reusable project decisions in the shared taxonomy.

## step 1: get the segments

```bash
S=~/Documents/life-os/ai-agents-config/skills/time-today/scripts/timetrack.py
$S segments                    # today. also: --day yesterday, --day 2026-11-03
```

a day runs from 4 am to 4 am, like dayflow. at 2 am, "today" is still the day before.

the script saves the segments in `planning/time-tracking/data/days/<day>/segments.json` and prints one line per segment: `id  start-end  minutes  what dayflow saw`. lines starting with `== card` are dayflow's own summary of a block: use them as hints for the project, not as labels.

a live hint is the focus display’s earlier classification for that exact observation. reuse it when supported by the description and surrounding work. prefer rami’s confirmed project assignments. `Rami confirmed` lists only the fields he clarified for that interval. The live display and report also reuse locally learned project cues; new tasks and focus scores still depend on the current observations.

if it says the labels already exist, skip to step 3: the report lists only the new segments that need a label.

### the calendar

read the day's calendar with the notion calendar connector (`notion-calendar-list-events`, from 4 am that day to 4 am the next, timezone america/toronto). write `data/days/<day>/calendar.json`:

```json
{"meetings": [{"title": "Developer Success Engineering Sync", "start": "2026-11-04T14:00:00-05:00", "end": "2026-11-04T14:50:00-05:00"}],
 "plan": [{"title": "lunch", "start": "2026-11-04T13:00:00-05:00", "end": "2026-11-04T14:00:00-05:00"}]}
```

which calendars count as meetings and which as the plan is in the project's `AGENTS.md` ("the calendar"). skip all-day events and declined ones. a shared-calendar event with no guest list counts only when dayflow shows rami in that huddle or call: add it with the times dayflow saw him there. the calendar is context: it helps you label (a huddle at the time of a meeting is that meeting), but a plan block never decides a label. when the connector is not available, skip this step: the page works without it.

## step 2: label every segment

read `~/Documents/life-os/planning/time-tracking/taxonomy.md` first. every rule for `area`, `tags`, `project`, `activity`, `subactivity`, `act` and `focus` is there. the accepted keys are in `taxonomy.json` next to it.

write `planning/time-tracking/data/days/<day>/labels.json`, a list in time order:

```json
[
 {"ids": "23761", "area": "personal work", "tags": ["planning"], "project": "time tracking", "act": "logging intentionality and checking dayflow", "focus": 3},
 {"ids": "23762-23764", "area": "personal work", "tags": ["coding", "agents"], "project": "multiplexer", "activity": "software development", "subactivity": "implementation", "act": "building multiplexer with claude", "focus": 4},
 {"ids": "23813-23814", "area": "distraction", "tags": ["feeds"], "act": "scrolling x", "focus": 1},
 {"ids": "24247-24251", "area": "break", "tags": ["feeds"], "act": "eating with youtube on"},
 {"ids": "23996", "area": "idle", "tags": [], "act": "away from the screen"}
]
```

- label the primary activity and its optional subactivity using taxonomy.json. for example, a thumbnail is content creation / thumbnail design, including when directed through an agent. use the agents tag for the method. use community for the chalant society.
- `ids` is one id, a range `a-b` (every segment from a to b in the printed order), or a comma list.
- a run of segments with the same act is one entry. one segment has exactly one label.
- `tags`: 1 to 3, the main one first. add `agents` whenever the work went through an ai agent.
- `focus`: judge each entry with the rubric in `taxonomy.md`. look at the switching: many short segments with different apps inside one act is a lower score than one long stretch.
- `project` is left out only for `distraction`, `break` and `idle`. `focus` is left out only for `break` and `idle`.
- `break` only when rami said so, or one of his break rules in `taxonomy.md` matches. otherwise feeds and videos are `distraction`: the report asks him about the long ones.
- reuse the exact act words all day. the report adds acts up by name.
- for a long day (300+ segments), write a small script in a temp folder that holds the act list once (act -> area, tags, project) and expands a compact `ids ACT_KEY focus` list into the json. it saves tokens and keeps act names identical.

## step 3: run the report and draw the page

```bash
$S report --open               # same --day as step 1
```

if it prints `problem:` or `segments have no label`, fix or add the labels it names and run it again. a run with no problems:

- fetches rami's hourly ratings from the intent app (0 to 10) and saves them as `intent.json`. intent keeps them for about 3 days, so a saved file is the only copy of older days. `--no-intent` skips the fetch and uses the saved file
- prints the report and saves `report.md`, `summary.json` and `day.html` in `data/days/<day>/`
- with a `calendar.json`, adds the plan and meetings above the timeline, and focus during and after each meeting
- lists every stretch of distraction of 10 minutes or more under "were these breaks?"
- adds **platforms**: recorded time on x, linkedin, instagram, youtube, slack and beeper, plus browser coverage (see "platforms" below), and saves the day's screen time as `screentime.json`
- with `--open`, opens `day.html` in the browser. when the session has an html preview or render tool, show `day.html` there too

When Rami adds time from his own recollection, save it in the day folder as `reported.json`. Each entry has an ISO `start` and `end` with timezone, a `title`, an `area`, the known `project`, `activity`, optional `subactivity` and descriptive `tags`. Use one entry per interval, with multiple tags for overlapping purposes. Run the report again. It shows these approximate intervals alongside screen activity and counts overlapping work once.

## step 3b: log what got done

append the day's entries to `data/accomplishments.jsonl`, the one home of the accomplishments log. the format, levels and rules are in the project's `review-questions.md` ("accomplishments"). never write them into the obsidian vault.

- `done`, status `observed`: each thing finished that dayflow saw (a merged pr, a sent message that closed something, a published post), with its clock time
- `accomplished`, status `draft`: the 1 to 3 things worth remembering, each with a one-line `why`. use rami's own words when his daily note or a voice note says something about the day
- never `win`: only rami makes a win
- ids are `<day>-<n>`, continuing after the day's last id. run `$S accomplishments --check` after writing

when rami says yes to drafts, run `$S wins --confirm <ids>` (add `--as win` when he picks a win). when he edits one, change its `what` or `why` in the file and confirm it.

## step 4: reply

the page has the timeline and all the detail. the chat reply is short:

```
<the report's first two lines: day · on screen · first to last, then focus · your rating · with agents>

<2 sentences, plain: where the day went and the one thing that stands out. every number in them is in the report.>

**areas** ... (from the report)
**activities** ... (largest activity and its subactivity breakdown from the report)
**parts of the day** ...
**top acts** (the first 5)

page: <path to day.html>

**meetings** ... (only with a calendar: each meeting with focus during and in the hour after)

**platforms** ... (the report's platform lines, word for word. say "not tracked" where it does)

**accomplished (drafts)** ... (the day's accomplished entries: what, time, id. ask rami to confirm)

**were these breaks?** ... (only when the report lists some, word for word)
**unknown, please tell me** ... (only when there are ? labels)
```

for the 2 sentences: name the biggest area and the biggest act, then one honest thing that stands out, for example the part of the day with the lowest focus, a gap between the focus score and rami's own rating, the share of time on agents, or a high switch rate. state it and stop: no advice, no judging, no "great job".

when rami says a stretch was a break, change its labels to area `break` (no project, no focus) and run `report` again. if he gives a rule ("youtube while i eat lunch is always a break"), add it to the break rules in `taxonomy.md`.

when rami answers an unknown, add the project to the projects table in `taxonomy.md`, fix that day's `labels.json` (area and project), and run `report` again.

## compare two days

```bash
$S compare --open              # the two latest labeled days. or: $S compare 2026-11-03 2026-11-04
```

both days must be labeled. it writes `data/compare/<a>_<b>.html` and `.md`:

- a scorecard of six numbers (deep work, longest stretch, focus, your rating, switches per hour, distraction). each says better, same or worse (better means 1% or more the right way) and gives tomorrow's 1% target
- **one thing for tomorrow**: picked by rule, never freehand. first choice: the 2-hour window with the lowest focus on both days. if no window is that low, the number that moved the wrong way the most. if nothing got worse, repeat the longest stretch
- focus and rating by hour for both days, where the time moved between projects, parts of the day, and what led into distraction

reply with the takeaway first (its title, why and action, word for word), then the scorecard line `better on x of 6`, then the page path. no other advice.

## platforms: recorded time per platform

```bash
$S platforms --day 2026-11-12   # no labels needed
```

rami asked for exact numbers here, never estimates. so these never come from dayflow's lines or from labels:

- **mac apps** (slack, beeper): apple screen time, the `/app/usage` stream in `~/Library/Application Support/Knowledge/knowledgeC.db`, read only. the app that runs the script needs full disk access. it goes back to 2026-10-28. screen time keeps about 4 weeks, so `report` saves each day as `screentime.json`
- **websites** (x, linkedin, instagram, youtube, and slack or beeper in a browser): the platform logger, a launchd job in `planning/time-tracking/automations/platform-logger/` (since 2026-11-12). it writes one line every 5 seconds to `~/Library/Application Support/time-tracking/platforms/<day>.tsv`. a tick counts when idle is 2 minutes or less (30 minutes on youtube)
- a platform with no source for the day is "not tracked". never fill it in from dayflow
- the platform list and hosts are `PLATFORMS` in `scripts/platforms.py`. add a platform there when rami asks
- quote the identified share of sampled browser time when coverage is incomplete. Give platform values as recorded amounts, and distinguish native app time from website time. A missing domain in an old five-column log has no known cause. Unreadable browser tabs make website totals partial. Search exposes ordinary tabs through its native current-tab reader and hides private tabs. Zen is recognized for coverage reporting. Check the browser and its tab reader before attributing a gap to macOS Automation permissions

## other days and questions

- **a past day:** `--day yesterday` or `--day YYYY-MM-DD`. labels you saved before are reused.
- **"how much time on x":** for a platform (x, linkedin, slack...), use `platforms` above. for anything else, run the report for the day, then answer from its numbers or from `summary.json`. for a total neither shows (one person across many acts, for example), sum the labeled segments with a short script over `segments.json` and `labels.json`. never estimate.
- **"what did i accomplish":** `$S accomplishments --from <day> --to <day>`, with `--level`, `--project`, `--person`, `--search` or `--json` for jq. answer from its output.
- **raw export:** `$S export 2026-11-01 2026-11-03` writes every dayflow record of those days (cards, observations, goals, standup, journal) to `data/dayflow/<day>.json`.
