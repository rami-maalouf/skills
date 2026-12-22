---
name: marketing-video
description: Build a launch, product or marketing video in Remotion (React to MP4) from real references, with brand-accurate UI, motion-only animation, beat-synced pacing and synthesized sound design. Use this whenever the user wants a launch video, promo, product demo video, sizzle, announcement clip, social video (X, LinkedIn, 16:9 or 9:16), "make a video showing X", or wants to animate real app/website UIs into a story, even if they don't say "Remotion". Also use it to edit talking-head footage into a marketing video with captions, split-screen visualizers and music, delivered in several aspect ratios (YouTube 16:9, TikTok/Reels 9:16, Instagram 4:5). Also use it to plan or storyboard such a video, to revise one (pacing, transitions, sound, branding), or to write its social caption.
---

# Marketing video

Make short launch videos that look like the real product, move like a polished UI, and play in time with their own soundtrack. The workflow below came out of a long real session; each rule exists because skipping it produced a cut the user rejected. The *why* is given so you can apply it to new cases.

## The three promises

1. **Nothing is invented.** Every UI is rebuilt 1:1 from a live reference (measured computed styles, real text, real numbers, real logos). If a value cannot be observed, mark it `UNVERIFIED` in code and tell the user. Viewers and the companies shown will notice fake details, and one fake detail discredits the whole video.
2. **Everything moves, nothing fades.** Elements enter and exit with motion (rise out of a mask, slide, scroll, layout animation, color interpolation). Opacity fades look cheap and hide spatial relationships. The user said, verbatim, "stop with the fading".
3. **Picture and sound share one clock.** One timeline file drives both the Remotion composition and a synthesized soundtrack, on a 120 BPM grid. Change a frame, regenerate the audio. With talking-head footage the clock is the speech: every cue is a spoken word (`references/talking-head.md`).

## Workflow

### 0. Talking-head footage?
If the source is a person speaking to camera, read `references/talking-head.md` now. It replaces the frame-plan part of step 1 with a transcript-driven cut (`scripts/cut.py`), and adds layout modes, holds, captions and the audio chain. Read `references/formats.md` too: deliver every aspect ratio from one composition with per-format tokens.

### 1. Intake interview (before anything else)
Read `references/intake.md` and ask its questions with the AskUserQuestion tool, in short rounds: the story first (goal, the one magic moment, platform, the exact CTA), then look and feel (brand sources, inspiration links, tone, sound), then production details. Skip what the conversation already answers. Asking early is cheap; finding a wrong assumption after the sound is built is not.

From the answers, write `PLAN.md`: the beats (hook → the thing happening → proof → result → end card), a frame plan, the surfaces needed, and the source for each. Lead with the outcome ("every PR tested"), not the mechanism, and put the brand lockup and promise in the first 2 seconds (most social viewers decide by then, and they watch muted). Default format: 1920x1080, 60 fps, H.264, about 25 to 32 s; a 9:16 cut comes after the 16:9 is approved.

### 2. Inspiration and style frames
Read `references/inspiration.md`. Gather ideas from the brand's own site, the user's references and real product UI. Then render 2 or 3 style frames (stills), each with a line on where its idea comes from, show them side by side, and let the user pick. Then build a rough animatic with final timing before polishing anything.

### 3. Capture real references
Read `references/capture.md`. If Chrome can't launch in this session (sandbox), capture with Remotion's browser (`scripts/grab.mjs`). Prefer the brand's published design-system package and its own product screenshots over approximations, and write the result into `refs/DESIGN.md` before building. In short: drive a Chrome with a CDP port (`scripts/cdp.ts`), sign in where needed (ask the user to sign in to *that* window), and for each surface dump computed styles and rects of every visible element (`scripts/measure.js`), plus a 2x screenshot saved under `refs/`. For brand style, capture the brand's website the same way: CSS tokens (`--brand-*` custom properties), fonts, frame/grid lines, and the product UI components the site itself uses for panels and cards. Use the brand's own components rather than designing new ones.

If the product's real behavior must be shown (a CI run, a test run, a PR comment), make it happen for real and pull the logs/outputs. If the setup changes, rerun and re-capture: the video must match one real run.

### 4. Build surfaces, then shots
- One component per surface (`src/surfaces/<brand>/<Surface>.tsx`) at the reference's CSS pixel size, positioned with measured coordinates. Keep a compare still per surface and check it against the reference screenshot before animating.
- Shots compose surfaces with cameras (`scale` + translate), never by re-laying-out the surface.
- Shared timeline: `src/video/timeline.ts` exports `T` (named frames) and `DURATION`. Every animation reads from `T`; no magic frame numbers in components.
- Copy `assets/util.ts` (springs, ramps, page-scroll helpers, typing schedules, beat grid) and `assets/motion.ts` (spring and easing tokens) into the project.
- More than one aspect ratio: one `Format` record per ratio (`assets/layout.ts`, `references/formats.md`). Check every scene in every format with stills; a fix in one format often breaks another.

### 5. Motion
Read `references/motion.md` before animating. Load the `emil-design-eng` and `animation-vocabulary` skills too (and `make-interfaces-feel-better` for polish passes): name each motion with the vocabulary when you explain it to the user, and apply Emil's craft rules (springs for movement, ease-out for UI, origin-aware entrances, consistent radii, no layout thrash).

### 6. Pacing and sound
Read `references/sound.md`. Copy `assets/soundtrack.ts` to `scripts/soundtrack.ts`, adapt its cue section to your timeline, and add `<Audio src={staticFile('audio/soundtrack.wav')} />` to the composition. Put presses, taps, transitions and status changes on beats; leave typing natural. Regenerate (`bun scripts/soundtrack.ts`) after any timeline change, and verify onsets with `scripts/onsets.py`.

### 7. Render and review loop
- Render with `scripts/render.sh <N>` (all formats, new versioned names, loudness normalized to -14 LUFS). Render each cut to a new file name (`out/<name>-v<N>.mp4`). QuickTime caches by path, and the user will otherwise watch an old cut. Close QuickTime documents before opening the new one.
- Before showing the user, render stills at the changed moments and a contact sheet (`scripts/sheet.sh`), and look at them yourself. Check: nothing clipped, nothing overlapping, elements fully off screen before they unmount, text readable at phone size.
- Then report what changed in plain words, with frame/beat numbers, and what remains open. Say which frames you checked and which you did not (end-to-end playback, audio), and list illustrative content that needs approval.

### 8. Fresh-eyes review (when asked, or before calling it done)
Watch the whole cut as a muted viewer scrolling X on a phone. Ask: in the first 2 s, do I know who and what? Is the magic moment big enough to see? Are there flat stretches (nothing new for 3+ s)? Are insider terms explained by the picture? Is there a next step? Give ranked, concrete fixes.

### 9. Social caption (if asked)
Read `references/social-copy.md`. Lead with the product being launched, make the second line add new information, count characters, and give options with a recommendation. Match the posting account's voice (a company account announces as "we"). Flag unverified handles, partnership wording, and availability limits. Give copy-ready plain text (no blockquote markers).

## Working with the user
- Keep asking during the work, not only at the start: before each big decision with real alternatives, offer 2 or 3 options (AskUserQuestion, recommendation first). When feedback is vague ("feels off"), ask for the moment or measure it before guessing.
- Show progress in small renders; they will give many rounds of taste feedback. Take each note literally first, then generalize it into the code (a token, a helper) so it holds everywhere.
- When feedback conflicts with an earlier instruction, the newer one wins, but say what it changes.
- Don't add decoration nobody asked for (eyebrow labels, extra shared-element tricks, glow badges). Every element should carry information or brand.
- `references/lessons.md` lists the concrete corrections from the original session. Skim it before the first render; it's the fastest way to avoid repeating them.

## Bundled files
- `references/intake.md`: the interview questions, by round, and when to ask during the work.
- `references/inspiration.md`: where to find design ideas, how to present style frames, ideas worth offering.
- `references/capture.md`: CDP capture, measuring, sign-in, brand extraction, gotchas.
- `references/motion.md`: motion rules, transitions, cameras, exits, the catalog of moves that worked.
- `references/sound.md`: soundtrack architecture, SFX palette, groove, beat grid, verification.
- `references/lessons.md`: the user's corrections, each with the reason.
- `references/talking-head.md`: transcript-driven cut, holds, layout modes, captions, shared elements, centering, audio chain.
- `references/formats.md`: one design system per aspect ratio, with values that worked.
- `references/social-copy.md`: title, X and LinkedIn copy rules from the launch posts.
- `scripts/cdp.ts`: evaluate JS, screenshot a clip, or open a URL in a CDP Chrome.
- `scripts/measure.js`: dump rects and computed styles under a selector.
- `scripts/sheet.sh`: contact sheet of a rendered cut.
- `scripts/onsets.py`: check that sound onsets land on the intended frames.
- `scripts/grab.mjs`: screenshot and measure live pages with Remotion's browser when Chrome can't launch.
- `scripts/cut.py`: template that cuts talking-head footage from a `KEEP` list with holds, and writes `words.json` on the output timeline.
- `scripts/stills.sh`, `scripts/render.sh`: stills per format, and versioned renders of every format with loudness normalization (set `COMP_PREFIX`).
- `assets/`: `util.ts`, `motion.ts`, `soundtrack.ts`, and two brand effects from the original video (`PixelScrollTransition.tsx`, a pixel-band page wipe; `DitherField.tsx`, a drifting dither background) as worked examples of porting a brand's own effect. From the talking-head video: `Captions.tsx` (word-by-word captions), `layout.ts` (per-format tokens, layout-mode weights, `centerStack`), `DitherGlow.tsx` (expo.dev-style grain glow).
