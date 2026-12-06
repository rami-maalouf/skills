# Lessons from the original session

Each line is a correction the user made, then the reason. Skim before the first render.

## Truth
- "Don't try and make up stuff." Every logo, number, label and log line came from a live capture or a real run. Reason: the companies in the video will check.
- When the integration changed (CLI wrapper → device provider), the video was rebuilt from a new real run, including the new PR comment with a warning in it. The user chose to keep the real warning over cherry-picking. Reason: the run is the proof.
- A merge was faked from real references (the confirm form opened and cancelled, the merged box from an older merged PR) rather than merging. Reason: "don't actually do this on github".

## Motion
- "Stop with the fading": motion only.
- The workflow should slide, not jump; shared elements must land exactly; no gimmicky button-to-node shared element.
- The next page must move at the same pace as the previous one and must not overlap it; start unzoomed, zoom in after the transition.
- The page window must fully slide off, not vanish when it unmounts.
- Consistent border radius on every surface.
- "I don't like the sub headings you added": no eyebrow labels.
- No highlight rings on the comment; instead stagger its sections, then scroll to the next action.
- Text rising from masks must not start half visible (mask clipping bug).

## Pacing
- "This is all way too fast. Give the user a chance to read." Hold readable text.
- "Start the workflow halfway to the e2e part", then "even later to speed it up": skip uninteresting parts of a process.
- Hold the PR page longer; the stagger should be quick but the hold long.
- Put presses and transitions on the beat; don't quantize typing.

## Layout and brand
- Use the brand's own UI for overlays ("this is the UI for that bg, use it"): glass panels, mono chips, check rows from their site.
- Equal margins on all sides; the phone moved right, panels slid in from off screen on the left.
- Brand lockup visually centered on the headline (center the lockup's full width, not its divider), and small.
- CTA end card with the exact command the user gave; no decorative dots.

## Sound
- The user loved synthesized, quiet sound design under a soft bed.
- The groove felt off beat because of syncopated hats; straight 8ths fixed it.
- Out-of-key dings felt off beat; tuning them to chord tones fixed it.
- The loud success chime belongs on the final success (merge), not on an intermediate status.

## Process
- New file name for every render; close QuickTime before opening (it showed an old cut once).
- `open -na "Google Chrome" --args <url>` opened the default browser; launch the binary.
- In zsh, quote URLs with `?`; run loops with `bash -c` when word splitting matters.
- EAS Workflows reserves `EAS_BUILD_ID` for the job; passing a build id under that name broke the job. Use your own variable name.

## From the QA Swarm talking-head video (Nov 2026)

### Pacing
- "It's a bit fast overall." Add short holds after each block with the visualizer full-frame, and keep the real pause before the first layout change.
- "We don't need my face the whole time." Use full-viz voice-over and holds.
- "Keep the workflow flow chart on there for a bit longer." The hero visual gets the longest hold; let it finish, then rest.
- "Open the outro frame when I say right now." Cue the end card on the spoken words the user names.

### Layout and design system
- "It seems a bit janky and sloppy." Fixed by rebuilding every scene from the brand's real design system (styleguide package, docs markup, dashboard screenshots), one grid, one type scale, one radius scale.
- "I especially want the React Flow chart on Expo Workflows." When the brand has a signature product visual, rebuild it with the real data from the docs and make it the hero.
- "Make one [design system] for each aspect ratio." See `formats.md`.
- "Container and camera border radius should match the cards on expo.dev." Take radii from the brand's cards, scaled to the frame.
- "Make sure all sections are vertically centered until they need to make space." In every format.
- "Model call per step is too close to the right wall; make it one line." Measure text width against card padding; shorten the copy (true to the source) or move icons to the label line.
- "Don't show the out-now badge on the outro talking head." Fewer overlays on the speaker.

### Motion
- "Keep the Expo logo in the same position; just scale and move it to be with the text." Shared element, no swap.
- "Start the screen animation as soon as the outlines are done." No dead black placeholders.
- "The first phone should animate in as the frame and text move in." Content arrives with its container.
- "Make sure the badges are only clipped at the bottom." Bottom-only masks.
- "The bottom of the ending title / logo animation is being clipped." Extend masks for descenders and glows.
- "Add a bit of animation to the pixelated thing around the logo, and ease it in with the transition."

### Sound
- "Lower the sound effects volume." SFX at about 0.12 linear under a -19 LUFS voice.

### Process
- Delete nothing in the user's tree without asking; `rm` of a glob through `cd` is blocked by the harness anyway. Overwrite stills instead.
- Pass absolute output paths to scripts that `cd`; relative paths landed in the wrong folder.
- A shell `const URL = ...` shadowed the global `URL` in a Bun script and broke `new URL(...)`. Don't name constants after globals.
