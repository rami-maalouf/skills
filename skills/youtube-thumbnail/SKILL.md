---
name: youtube-thumbnail
description: Package a YouTube video - find the promise, write title options, pair each title with thumbnail text that does not repeat it, design 3-4 thumbnail concepts, build them as 1280x720 images (a real frame from the footage or a real photo of the person + an HTML layout for exact text and real logos), and check them the way YouTube shows them. Use for "make a thumbnail", "title for my video", "title and thumbnail", "package this video", or thumbnail A/B test variants.
---

# youtube-thumbnail

the title and the thumbnail are one promise. this skill finds the promise first, then writes the title, then designs the thumbnail that completes it, then checks it at the size people actually see it.

read `references/rules.md` (every rule with its source) and `references/house-style.md` (rami's past thumbnails and the gates from rejected picks) before you start.

## where the work lives

- an expo video: the story is in `life-os/expo/content/videos/<slug>/`. read `notes.md`, `script.md`, `titles.md`, `thumbnail.md` and the playbook at `expo/content/reference/youtube-tutorial-research/youtube-tutorial-playbook.md`. put the build in `life-os/design/expo/thumbnails/<slug>/` (expo logos are in `design/expo/brand/`), and write the results back into `titles.md` and `thumbnail.md`.
- anything else: `life-os/design/thumbnails/<slug>/`, with a `brief.md` that holds the same sections.

## 1. find the promise

read the script, transcript or notes. write one sentence: what does the viewer get, or feel, by the end? if you cannot write it, stop and ask: the video is not ready to package.

also note: search-led or browse-led? a search-led video answers a query people type ("expo apple developer account"). a browse-led video must make people curious in the feed.

## 2. write titles

write 5 titles, one per lane: search-clear, browse-curious, result, contrarian, simple. for each, show the character count.

- 40-60 characters. the hook and the keyword in the first ~50.
- accurate: the video delivers every word.
- rami's own words. use the `rami-voice` skill when it is available, and phrases from the transcript. no ai-slop patterns (see `references/rules.md`).
- for expo videos, keep the playbook's pair: one search head, one browse head.
- name each title's theme in one or two words: what it promises the viewer (trust, no desk, time back, a result). two titles with the same theme are one option. a test set needs different themes, not different wordings.
- end on the strongest word, and use the noun that carries the stakes ("ship to production", not "fix a bug in your app").

**stop here and get rami's picks: 1 to 3 titles.** do not write thumbnail text for a title he has not picked. he changes titles in his own words, and every text written for the old title is lost.

## 3. pair each title with thumbnail text

for each title rami picked, write two lines before any text:

- **the doubt:** what does a stranger think right after reading this title? ("that sounds reckless", "how?", "is this for me?")
- **the picture:** what does the image already say with no words? (a person on a street with a phone says "outside, on a phone")

the text answers the doubt and does not repeat the picture. then write the thumbnail text that completes each title:

- 0-5 words, about 30 characters or fewer
- no word from the title, except the search keyword in a search-led package
- the title says what; the thumbnail shows the feeling, the stakes or the proof
- pick a pairing pattern from `references/rules.md` and name it
- plain words a non-expert uses. no in-jokes, no process lists, no label for the place
- keep one table of every pair: title, text, theme, and who paired them (rami or agent). a pair an agent made is a proposal: say so on every board

## 3b. visual research (when stuck or entering a new format)

when two rounds miss or you are packaging a format you have not run before, split reference thumbnails into two separate pools instead of browsing one generic search:

1. **unique-angle pool:** videos anywhere on youtube that carry what is new in this video (the twist, constraint, or mechanism).
2. **familiar-problem pool:** videos on the problem or outcome the audience already cares about.

view both pools on a numbered contact sheet before drafting concepts. drop plain talking-head, podcast, or stock frames, and name the exact visual mechanic you see (prop, gesture, framing, where the eye lands) - never generic notes like "high contrast" or "show emotion". build each concept by pairing one concrete pattern from each pool.

also check candidate title words and visual tropes against underperforming videos in the same space, not just winners. if a phrase or visual trick appears just as often in flops, treat it as worn out rather than a win signal.

## 4. design 3-4 concepts

each concept differs from the others in one big way: the emotion, the focal subject, the text, or the layout. small tweaks do not count as different. for each concept write:

- the focal subject and at most 2 more elements
- the face: yes or no, and which expression in physical terms (browse-led: face first; search-led: try a clean label)
- the text and where it sits
- the background and the accent color (keep the series' visual system)
- what in the video proves this image is true (promise = delivery)

when the video has a real scene that shows the hook (the creator doing the thing, where it happens), one concept in round 1 is that scene as a photo, next to any studio layout. do not polish a studio layout for rounds before he has seen the scene.

show the concepts to rami as a short list, and get a pick or a "make all" before you spend images.

## 5. make the assets

- **face, when the person is on camera in the video:** use a real frame from the cut, from the moment they say the line (section 5b). this beats a photo from the library.
- **face, otherwise:** search the person's real photos in their photo catalog (`catalog.py find --where expression=... --where hands=...`) and use one that fits. this skill does not make a face image. when no real photo fits, say so and ask for a new photo, or design a concept with no face. a face image that the person made in a different tool is their own input: use it only when they give it to you. for a full-bleed photo, pick one with the face on one side and space for the text. save to `<build folder>/faces/`.
- **logos:** real files from the official source (press kit, brand page, simple icons). run `file` on each download to make sure it is an image and not an html error page. never let the image model draw a logo.
- **screens and products:** real screenshots or frames from the video, so the thumbnail shows what the video shows.

## 5b. people from the footage (reactions, interviews, vlogs)

the people in the video are the thumbnail. every face is a real frame: never generate or redraw a real person's face. a cutout, a crop or a light grade of a real frame is fine.

1. **ask first.** may each person who is not the creator be on the thumbnail, with their face and name? someone who did not agree stays out. blur anything private in a frame (a viewer's handle on a screenshot).
2. **sources at full size.** the creator's camera files, not the screen recording. another creator's video: download it (`uvx yt-dlp --js-runtimes node -f <best video-only format> <url>`; `-F` lists them). keep big downloads out of the build folder.
3. **frames from the moment of the words.** take the line for the thumbnail text from the read-through, then the face from the seconds around it. `scripts/incut.py <project.json> --sample 2.5 --layout fullscreen-camera > kept.json` lists only frames that are still in the cut, and `scripts/frames.py <camera file> board --times-json kept.json --crop ... --words <transcript.json>` makes a board with the play time and the words under each frame. show the board and let the creator pick by number.
   - a final cut pro timeline of many clips (a vlog): `scripts/fcpxml_cut.py <Info.fcpxml> --transcripts <clip transcripts> --out cut-read.txt` writes the read-through (play time, clip, source range, words), and `--sample 3 --media <clip folder> > kept.json` gives `frames.py <clip folder> board --times-json kept.json` a frame of every clip with its words. scan the whole cut first, then make denser boards of the strong moments.
   - who says a line: when two people share a shot and the diarizer merges their voices, crop each face (`frames.py --crop`) every 0.25 s around the line and watch whose mouth moves.
4. **check against the cut.** `scripts/incut.py <project.json> <source times>` for every frame you use. check again after every cut change: the play times move, and a frame next to a removed line can drop out.
5. **cut out.** `swift scripts/cutout.swift <frame> <out.png>` keeps the person and what is in front of them (a mic). when it keeps a chair too, use `--mode person+zone --zone x0,y0,x1,y1` boxes around the mic. `scripts/soften.py` cleans the edge for a light background.
6. **place by measure.** `swift scripts/facebox.swift <frame>` gives the face box in pixels; size and place each face from it (write the math in an html comment). the main face is about 45-50% of the frame height.
7. **a real room.** the background is a part of the frame with no one in it, lightly blurred (about 3 px).
8. **retouch only when asked, and show the raw frame next to it.** `scripts/relight.py` evens out a warm cast on one side, `scripts/landmarks.swift` + `scripts/beard.py` make a mustache and beard look a little fuller (only pixels from the same frame). the creator may still pick the raw frame.
9. **text size.** `scripts/measure_fonts.py "TEXT" --width <free px>` shows which font gives the tallest letters in the width you have.

## 6. build

copy `assets/template.html` once per concept (`thumb-a.html`, `thumb-b.html`, ...) into the build folder, fill the slots, and render them together:

```bash
uv run <skill dir>/scripts/render.py thumb-a.html thumb-b.html thumb-c.html \
  --title "title for a" --title "title for b" --title "title for c" \
  --channel "Expo" --duration 9:41
```

it writes for each: `<name>.png` (2560x1440 master), `<name>.jpg` (1280x720 upload file under 2 mb), `check-<name>.png` (home feed, search, up next, 120 px glance, mobile, with the length badge), and `compare.png` for all of them side by side. it warns when the layout is not exactly 1280x720.

## 7. check every thumbnail before you show it

open each `check-<name>.png` yourself and go through this list. fix and re-render until all pass:

- [ ] glance test: at 120 px you can still tell what it is about, and the text is readable at the 168 px up-next size
- [ ] one focal subject, 3 elements at most
- [ ] the text has 5 words or fewer and repeats no title word (except the search keyword)
- [ ] the title and thumbnail read as one promise, not the same sentence twice
- [ ] the text answers the doubt the title creates, and does not label what the picture already shows
- [ ] every pair on a board says who paired it; the variants of a test set have different themes
- [ ] the length badge does not cover anything that matters
- [ ] a face, when used: big, eyes visible, and it looks like the person (compare with the refs)
- [ ] everything shown is in the video
- [ ] it fits the series' visual system and every gate in `references/house-style.md`
- [ ] no text or logo was drawn by the image model; nothing is misspelled

## 8. deliver

show `compare.png`, then each check sheet, with the title for each. recommend 2-3 clearly different variants for youtube's test & compare, and say why. a variant can be a whole title + thumbnail pair (see `references/rules.md`, testing), so each one can carry a different idea. give the upload order: the first one is the default if no variant wins. remind rami that the test is judged by watch time.

for expo videos, write the chosen titles into `titles.md` and the concept, text and file paths into `thumbnail.md`.

when rami locks the set, clean up in the same turn, after he confirms what goes: delete the other frames (figma) and builds, and keep the uploads, the masters, the check sheets, the sources that rebuild them and a short readme.

## 9. learn from every rejection

when rami rejects a title or a thumbnail, find the rule it broke and ask if it is not clear. add that rule to the lessons list in `references/house-style.md`, with the date and the video. the next package must pass it.

- **a short request:** say how you read it in the first line, before you build ("more visible" can mean colour, weight or size; "the third one" can mean a title or a text).
- **two rounds that miss:** stop making lists. ask which doubt the package leaves open, and scan what gets clicks in the format: search youtube for the topic, sort by views divided by subscribers, read the top titles for the theme they share. then write one pair for that theme.
- **a fact that a title depends on:** raise it once, write it in the open list of the video's file, and move on. do not ask again in every reply.
