# Design inspiration

Bring ideas, don't wait for them, but ground every idea in a source: the brand's own site, a reference the user gave, or a real product UI. Show directions as still frames before animating them. Stills are cheap to change, and renders are not.

## Where to look
1. **The brand's own website and product first.** Its hero animation, section transitions, background textures, grid and frame lines, type scale, the UI components it uses for panels and cards, and its CSS tokens. A video that moves like the brand's own site feels native. In the original session, the page wipe, the dither field, the stage photo and the glass panels all came from the brand's site.
2. **The user's references.** For each one, write down the specific move worth borrowing (the pacing of cuts, a camera move, how text enters) and say how it maps to this story. Don't copy a whole style.
3. **Real product UI patterns.** If the Mobbin MCP is connected (`mcp__mobbin__search_screens`, `search_flows`), search for real screens of a flow you need to show. If the ui.sh fetch tool is connected (`mcp__uidotsh__uidotsh_fetch`), use it to pull real UI references. Use these for layout and state ideas, never as surfaces in the video.
4. **Well-known launch-video conventions**, as vocabulary, not to copy:
   - Product UI as the hero, large on screen, with one camera move per shot (push in, pan, settle).
   - Kinetic headline type: words rising from masks, with a short line of plain-language copy per beat.
   - Real interaction: a pointer or touch indicator, hover and pressed states, real data.
   - A dark-to-light section change as a "breath" in the middle.
   - A bookended open and close: the logo lockup in the first second, the same lockup plus the CTA at the end.

## How to present directions
- Make 2 or 3 directions. Each is one style frame (a still rendered with `remotion still`) plus 2 lines: what moves, and where it comes from ("the page wipe is the brand site's own scroll transition").
- Put the frames side by side in one image (`ffmpeg hstack`) and show it, then ask which direction with AskUserQuestion.
- After the user picks, build a rough animatic: blocks and real text, final timing, no polish. Get approval on timing before detailing surfaces. Timing changes are cheap in an animatic and expensive after the sound is built on them.

## Ideas worth offering (when they fit the story)
- A thin progress line along a workflow or pipeline, drawn as each step completes.
- A "proof" panel beside the product: the real log, test steps or metrics, in the brand's panel style.
- A scan frame or focus ring that shows what an AI or a check is looking at.
- State changes inside one box (pending → confirm → done) as layout animations, rather than cuts.
- An end-card CTA that types itself in a terminal chip, when the CTA is a command.
- A beat-locked edit: transitions on downbeats, a one-beat break with a riser before each big change.

Offer one or two of these as options. Don't stack them all: the user removed decoration that carried no information.
