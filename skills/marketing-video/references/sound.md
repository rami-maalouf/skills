# Pacing and sound

## One clock
`src/video/timeline.ts` holds `T` (named frames) and `DURATION`. `scripts/soundtrack.ts` imports `T` and synthesizes `public/audio/soundtrack.wav` (+ separate `music.wav` and `sfx.wav` stems) with no dependencies: run `bun scripts/soundtrack.ts`. The composition plays it with `<Audio src={staticFile('audio/soundtrack.wav')} />`. Any timing change means regenerate, or picture and sound drift apart.

`assets/soundtrack.ts` is the full engine from the original video. Keep its helpers, palette, bed, groove and mix; rewrite the `SFX cues` section for your timeline. It imports `T`, `DURATION`, `typingSchedule`, the beat constants, and the typed texts; fix those imports for your project.

## The grid
- 120 BPM at 60 fps: beat = 30 frames, 8th = 15, 16th = 7.5, bar = 120. Make `DURATION` a whole number of bars so the cut ends on a bar line.
- Put on beats: page transitions/wipes, button presses, taps, status changes (jobs turning green), checks, the "success" moment, logo landings. Short cascades (log lines, card staggers, comment blocks) can sit on 8ths/16ths.
- A motion that *lands* should land on the beat: if a spring takes ~6 frames to read as arrived, start it 6 frames early (the headline word did this).
- Leave typing natural (uneven timing). The user rejected word-by-word typing quantized to the grid as "trying too hard".

## The groove
- Pad (one chord per bar), sub bass on 1 and 3, an 8th-note arpeggio in the middle section.
- Drums: four-on-the-floor kick from the first drop, a hi-hat on the "and" of each beat (straight 8ths), claps on 2 and 4 in the busiest section. Do **not** put the louder hat on the 16th "e"/"a" positions: that syncopation makes everything feel off beat.
- Before each transition: one beat of break (drums, bass and arp out) with a noise riser ending exactly on the downbeat, then an impact (deep kick + short sub) on the transition. The first click can be the first drop.
- Duck the music a little under the success chime.

## SFX palette (all quiet, under the bed)
mechanical keys (desktop typing), iOS keys (phone typing), mouse click, glassy agent tap, bubble pop, soft whooshes shaped to the scroll spring, scan shimmer, soft bells. Levels sit around -24 to -40 dBFS before the +6 dB SFX bus; whooshes 9 dB under cues.

## Tuning and timing details that mattered
- Every pitched sound must be in the song's key (bells at chord tones, e.g. D6, G6, B6 over G major). Fixed-frequency ticks out of key read as "off beat" even when they are on time.
- Arpeggiated chimes step on 16ths, not a few-millisecond flam.
- Use one big success sound, on the moment that matters most for the story (the merge), not on an intermediate status.

## Verify, don't guess
`scripts/onsets.py` reports each stem's onset near given frames:
```bash
python3 scripts/onsets.py public/audio/sfx.wav 240 270 390 1620
```
If onsets are within a few ms and it still "feels off", the cause is musical (key, pattern, flams), not timing.

## Rendering
`bunx remotion render src/index.ts <CompositionId> out/<name>-vN.mp4 --codec=h264`. Check the composition id first (`grep id= src/Root.tsx`).

## Talking-head videos

- The voice sets the pace. Put each SFX on the word or visual event it belongs to (cues come from `words.json`); keep only the music bed on the beat grid.
- Levels: voice about -19 LUFS before mastering, music about 19 LU under it and ducked about 6 dB by the voice envelope, SFX quiet (start at 0.12 linear on the SFX stem; the user asked to lower 0.25). Master to -14 LUFS.
- The soundtrack script normalizes its stems to -1 dBFS, so set the music and SFX levels with `<Audio volume>` in the composition, measured with `ffmpeg -af ebur128`, not inside the synth.
- When a visual is removed (a badge, a lockup), remove its sound cue in the same edit.
