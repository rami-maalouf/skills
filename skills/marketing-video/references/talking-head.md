# Talking-head edits

Use this when the source is a person speaking to camera and the job is to edit it into a marketing video with visualizers, captions and sound. It came from the QA Swarm video (Nov 2026): 18 renders, each note below is one the user had to give.

## 1. Transcript first, then the cut

- Extract mono 16 kHz audio and run `whisper` with `--word_timestamps True`. Run `small.en` for speed, then `medium.en` in the background and compare the two. Where both models hear the same odd word, keep what was said or ask; never "fix" a quote silently. Fix only clear mishears of product names (`E2E` → `e2e`, `RCICD` → `our CI/CD`, `Xplo` → `Expo`), and list each fix in the report.
- Find pauses with `ffmpeg -af silencedetect=noise=-38dB:d=0.25`, not with whisper word ends (whisper starts words early and drops short ones such as "I").
- `scripts/cut.py` turns a `KEEP` list of `(start, end, hold)` into `head.mp4`, `voice.wav` and `words.json` on the output timeline. Keep words whose *end* is inside a segment, or short leading words disappear.
- **Holds.** The user asked for "short pauses after each block". A `hold` appends silence and a cloned last frame after a segment. Only use a hold where the visualizer fills the frame, so the frozen frame is never seen. Natural pauses that are already in the take (a 1 s breath between sentences) are better kept than cut: the user called a 0.3 s gap "too fast" and asked for the real pause back.
- Pre-render the cut to an H.264 proxy (`-g 15` for seeking). Rendering Remotion against a 800 MB ProRes file is slow for no gain.

## 2. Every cue is a word

`timeline.ts` reads `words.json` and finds cues by word and occurrence (`W('parallel.')`, `W('and', 1)`, `E('like.')`) and holds by index. A re-cut then moves every cue with its word. Never hard-code seconds; the cut changed six times in the original session.

The music bed can stay on its own 120 BPM grid, but put every SFX and every visual cue on the spoken word it illustrates. Speech sets the pace in a talking-head video, not the beat.

## 3. Layout modes

Three modes, blended with two spring weights so any change is one motion:
- `head`: the speaker fills the frame.
- `split`: speaker and visualizer share the frame (16:9 side by side, vertical formats stacked).
- `viz`: the visualizer fills the frame and the speaker slides off.

`MODES` is a list of `[frame, mode]` in the timeline. Rects for head and visualizer are `lerp(lerp(full, split, s), off, v)`. Rules the user gave:
- "We don't need my face the whole time." Each block ends in `viz` with a hold; long explanations can run as voice-over in `viz`.
- Each jump cut in the speech should coincide with a mode change, so the cut is hidden by motion.
- The first layout change of the video gets breathing room: open the split during a real pause, not on the next word.

## 4. Captions

- Chunks of up to 3 words or 18 characters, broken after punctuation. Each word rises from its own mask as it is spoken; the active key words take a brand color (pass green, fail red, product terms blue).
- A chunk leaves 0.6 s after its last word, so nothing lingers through a hold. Unmount a chunk once its exit spring settles; an exited word with a text-shadow leaves a smudge in its mask otherwise.
- The incoming chunk starts 3 frames after the outgoing one, with a stiff exit spring, or the two overlap.
- Position per mode and per format (`references/formats.md`): in a vertical split put captions on the seam between the panels so they never cover the face; in `viz` put them under the content.

## 5. Shared elements across a layout change

The opening lockup ("Expo | QA Swarm") must not move, and the logo must not fade or swap when the scene starts: "it should just scale and move to position to be with the text". Build it as one element:
- The lockup sits at a fixed corner.
- On the transition, the words that leave drop out of their mask; the logo (or wordmark) alone springs to the exact position and size it has in the next scene's title, computed from the same layout constants, on the same spring as the panel.
- The next scene hides its own copy of the logo until the overlay unmounts.
- The next title's new words rise only after the logo has landed (about 30 frames), or they overlap the moving logo.

## 6. No dead frames

- Content starts as its container arrives: the phone outlines start drawing while the panel slides in, and each screen boots as soon as its outline is drawn. A black placeholder held for 2 s read as a bug.
- An unbooted screen is the panel color, not black.
- Every hold shows motion that completes in the hold (jobs finishing, a recording playing), then the finished state rests.

## 7. Vertical centering

"Make sure all sections are vertically centered until they need to animate to make space." Each scene's stack is centered in its box on its first content; when more content arrives, the whole stack springs to the new centered position with the same spring as the arrival (`centerStack` in `assets/layout.ts`). Check this rule in every format: a box that is centered in 16:9 can be top-anchored in 9:16.

## 8. Audio chain

- Voice: high-pass 75 Hz, gentle compression, gain to about -19 LUFS, limiter.
- Music: about 19 LU under the voice, ducked about 6 dB by the voice envelope (computed from `voice.wav` in the soundtrack script).
- SFX: about 13 to 19 LU under the voice. The user asked to lower them once at -13 LU; start at about 0.12 linear gain on the SFX stem.
- Master: `loudnorm=I=-14:TP=-1.5` in `scripts/render.sh` (social target).

## 9. Report honestly

After each render: say which frames you looked at (stills, contact sheets) and which you did not (end-to-end playback, audio). List every illustrative element (made-up log lines, an example FAIL) as needing approval.
