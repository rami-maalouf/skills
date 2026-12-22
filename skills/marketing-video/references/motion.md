# Motion

Load `emil-design-eng` and `animation-vocabulary` alongside this file. Name motions with the vocabulary when you talk to the user ("stagger", "layout animation", "shared element transition").

## Rules, with reasons

- **Springs move things in space; curves drive color.** Use the tokens in `assets/motion.ts` (`precise` for UI, `camera` for pushes, `scroll` for page scrolls, `cursor` for the pointer, `success` for pops). One set of tokens keeps the whole video feeling like one product.
- **No opacity fades.** Enter by rising out of a mask (`overflow: hidden` parent, child `translateY(110%) → 0`), sliding, scrolling, or a layout animation (height/width springs). Exit the same way. Color changes (border green → purple) may interpolate; that is a state change, not a fade.
- **Masks must contain the whole moving box.** If a text block has margins, make both mask and mover `display: flow-root`, so the margin sits inside the mover; otherwise the text starts half-visible inside the margin. Start emoji/tall glyph lines a bit lower (130%).
- **Content moves with its page.** Anything attached to a page (labels, panels on a stage) rides the page's scroll offset; when a dark section wipes to a light one, both sides move at exactly the band's speed (`scrolled`/`ride` in `assets/util.ts`).
- **Transitions keep spatial continuity.** A new page comes up *under* the previous one at the same scale and the same speed, with a fixed gap, then the camera zooms in after it has landed. Zooming during the entry made it overlap the old page.
- **Exits must fully exit.** An element must be completely off frame before it unmounts. When a window is taller than the frame, scroll it by frame height plus its overhang, and keep it mounted until its spring has settled.
- **Consistent radius.** Pick one corner radius for floating surfaces and divide it by each layer's scale (`RADIUS / cam.s`), so every window has the same on-screen radius.
- **Equal margins.** Frames/cards keep the same margin on all four sides; the user notices uneven whitespace.
- **Readable holds.** Text needs time: about 1.5 s for a short label, longer for paragraphs. When in doubt, slower. Fast cuts are the most common first-draft complaint.
- **Big enough to see.** The key moment (an agent typing, a check passing) must be large; phone viewers see a 1080p frame at about 400 px wide.
- **Camera moves have intent.** Start centered and unzoomed, push in on the subject, pan along a path, close on the hero element. A slow continuous drift keeps holds alive.
- **Pointers**: arc slightly (sin bump), land on the real button center from measured coordinates, show hover then pressed states from the real tokens.
- **Typing** looks human: uneven per-key timing (`typingSchedule`), not word bursts.
- **No decoration nobody asked for.** Eyebrow labels, glow badges and clever shared-element hand-offs were all removed after review.

## Moves that worked

- Hook: brand lockup (divider grows, logos slide out from behind it), headline words rising from masks, the first word already moving on frame 0.
- Form typing into a real compare/create page, pointer presses the primary button, the page scrolls away and the next page comes up beneath at the same speed.
- Workflow graph: nodes turn green on beats, a trace line draws along the edges, the camera pushes in, then a spring zoom onto the hero node with a ring.
- Pixel-band page wipe between dark and light sections (`assets/PixelScrollTransition.tsx`), content riding the band.
- Device on a branded stage card (the brand's photo texture with a dim overlay), glass panels from the brand's own site for logs/steps, sliding in from off screen with a stagger.
- Comment/report: inserted into the timeline by unrolling height, then blocks rising in a quick stagger; the camera scrolls to the next action rather than highlighting with rings.
- State change inside a box: animate the box height between states, interpolate border/badge colors, and move old and new contents up as one strip so they never overlap.
- End card: logo lockup, then the CTA in a brand terminal chip that rises and types, with a stepped caret.

## Review checklist per render
- No clipped surfaces (window heights cover the tallest state).
- No overlapping content during transitions.
- Nothing pops in/out of existence (look at the frame before and after each unmount).
- Shared elements land exactly on their targets (compute targets from the same layout constants).
- Text readable at 25% scale.

## Rules added from the talking-head video (Nov 2026)

- **Masks clip only the edge the content enters from.** Use `clipPath: inset(-200px -200px 0 -200px)` for a rise-from-below, not `overflow: hidden`, so tags, glows and shadows are not cut at the top or sides. When the content has descenders or a glow below it, extend the mask downward (`paddingBottom` plus negative `marginBottom`) and start the content far enough down to begin hidden.
- **Swap a status in place without a closed box.** A spinner that becomes a tag: shrink the spinner, and rise the tag from a bottom-only mask. Sliding both inside an `overflow: hidden` box clipped the tag's edges.
- **Centered until it needs space.** See `talking-head.md` §7 and `centerStack` in `assets/layout.ts`.
- **One element across a layout change.** See `talking-head.md` §5. A logo never fades or swaps; it travels.
- **Graphs draw themselves.** For a workflow or pipeline graph, nodes go pending (dim) → running (spinner, lit label) → done (check) or failed (X), and each edge draws on (`pathLength=1`, dash offset) when its upstream job finishes. Lay the graph out per format (left to right in 16:9, top to bottom in portrait).
- **Brand effects animate with the transition.** The dithered glow behind the end-card logo eases in with the end card's slide, then ripples slowly outward. A static effect looked pasted on.
