# One design system per aspect ratio

The user asked for "a design system for each aspect ratio": deliver 16:9 (YouTube), 9:16 (TikTok, Reels, Shorts) and 4:5 (Instagram feed) from one composition with per-format tokens, not three edits. Put them in `layout.ts` as a `Format` record (see `assets/layout.ts`) and write the table into the project as `VIDEO-DESIGN.md`.

## Tokens each format needs
- Frame size, outer margin (36), gap (24).
- Rects for each layout mode: speaker full, speaker split, speaker off; visualizer split, visualizer off, visualizer full.
- The scene box placement in full-viz mode (`vizBox`: x, y, scale), centered in the frame above the captions.
- A wide stage for scenes that use the whole frame (a workflow graph), and the graph direction: left to right for 16:9, top to bottom for portrait.
- Caption position for each mode and the caption size.
- Lockup position and scale.
- Panel and camera corner radius, taken from the brand's cards and scaled to the frame (expo.dev section cards are 40 px at a 1440 px page: 52 in 16:9, 56 in 1080 wide formats). The user said the first radius (24) was too small.

## Values that worked (QA Swarm video)
| | 16:9 1920x1080 | 9:16 1080x1920 | 4:5 1080x1350 |
|---|---|---|---|
| Split | visualizer left 1000 wide, speaker right | visualizer top 1000 high, speaker below | visualizer top 790 high, speaker below |
| Full-viz box | 900 px at scale 1, centered above captions | 936 px, centered in the frame | 936 px, centered in the frame |
| Captions (full / split / viz) | 62 px at y 900 / speaker centre / y 1000 | 72 px at y 1400 / seam / y 1530 | 58 px at y 1090 / seam / y 1250 |
| Safe areas | none | top 180, bottom 400, right 140 | none |

## Rules
- Text in a 900 px scene box is about 25 px on a 1080 px wide phone frame. Body text below about 22 px is unreadable on a phone; make the key signals (tags, labels, verdicts) larger instead of all text.
- Check every scene in every format with stills before rendering. A fix in one format (centering, a caption move) often breaks another.
- On TikTok, keep captions and CTAs above the bottom 400 px and away from the right 140 px.
