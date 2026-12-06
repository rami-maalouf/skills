// From the QA Swarm video (marketing-video skill): one design system per aspect ratio (references/formats.md),
// three layout modes blended by two springs (references/talking-head.md section 3), and the centering rule.
import {spring} from 'remotion';
const FPS = 60;
const springs = {morph: {stiffness: 140, damping: 24, mass: 1}, scroll: {stiffness: 90, damping: 19, mass: 1}};
const sp = (f: number, start: number, cfg = springs.morph) => spring({frame: f - start, fps: FPS, config: cfg});
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

export type Rect = {x: number; y: number; w: number; h: number};
export type FormatId = '16x9' | '9x16' | '4x5';
export type Format = {
  id: FormatId;
  w: number;
  h: number;
  full: Rect;
  head: Rect;
  viz: Rect;
  vizOff: Rect;
  headOff: Rect;
  vizFull: Rect;
  vizBox: {x: number; y: number; s: number};
  /** Full-viz stage for wide scenes (the workflow graph), in frame px. */
  stage: Rect;
  graph: {dir: 'lr' | 'tb'; k: number};
  headZoomSplit: number;
  /** Panel and camera corner radius: expo.dev section cards (40 px at 1440 wide), scaled to the frame. */
  radius: number;
  caption: {full: {x: number; y: number; w: number}; split: {x: number; y: number; w: number}; viz: {x: number; y: number; w: number}; size: number};
  lockup: {x: number; y: number; align: 'left' | 'center'};
};
const M = 36;
const GAP = 24;

const landscape = (): Format => {
  const W = 1920, H = 1080, vw = 1000;
  const viz = {x: M, y: M, w: vw, h: H - 2 * M};
  const head = {x: M + vw + GAP, y: M, w: W - 2 * M - vw - GAP, h: H - 2 * M};
  return {
    id: '16x9', w: W, h: H, full: {x: 0, y: 0, w: W, h: H}, head, viz,
    vizOff: {...viz, x: -vw - M},
    headOff: {...head, x: W + M},
    vizFull: {x: M, y: M, w: W - 2 * M, h: H - 2 * M},
    vizBox: {x: (W - 900) / 2, y: 36 + (924 - 900) / 2, s: 1},
    stage: {x: 72, y: 60, w: W - 144, h: 860},
    graph: {dir: 'lr', k: 1.45},
    headZoomSplit: 1.05,
    radius: 52,
    caption: {full: {x: W / 2, y: 900, w: 1400}, split: {x: head.x + head.w / 2, y: 900, w: head.w - 80}, viz: {x: W / 2, y: 1000, w: 1400}, size: 62},
    lockup: {x: 72, y: 64, align: 'left'},
  };
};
const portrait = (id: FormatId, W: number, H: number, vh: number, capFull: number, capSplit: number, size: number, lockY: number, boxY: number, capViz: number, stage: Rect): Format => {
  const viz = {x: M, y: M, w: W - 2 * M, h: vh};
  const head = {x: M, y: M + vh + GAP, w: W - 2 * M, h: H - 2 * M - vh - GAP};
  return {
    id, w: W, h: H, full: {x: 0, y: 0, w: W, h: H}, head, viz,
    vizOff: {...viz, y: -vh - M},
    headOff: {...head, y: H + M},
    vizFull: {x: M, y: M, w: W - 2 * M, h: H - 2 * M},
    vizBox: {x: (W - 900 * ((W - 2 * M - 72) / 900)) / 2, y: boxY, s: (W - 2 * M - 72) / 900},
    stage,
    graph: {dir: 'tb', k: 1.3},
    headZoomSplit: 1.3,
    radius: 56,
    caption: {full: {x: W / 2, y: capFull, w: W - 140}, split: {x: W / 2, y: M + vh + GAP / 2 + capSplit, w: W - 140}, viz: {x: W / 2, y: capViz, w: W - 140}, size},
    lockup: {x: W / 2, y: lockY, align: 'center'},
  };
};
export const FORMATS: Record<FormatId, Format> = {
  '16x9': landscape(),
  // TikTok/Reels: captions stay above the bottom UI band (about 400 px) and inside x 60..940.
  // In a split, captions sit on the seam between the panels so they never cover the face.
  // Full-viz: the 900 px box and the graph stage are centered in the frame; captions sit below them.
  '9x16': portrait('9x16', 1080, 1920, 1000, 1400, 10, 72, 190, 960 - 468, 1530, {x: 72, y: 400, w: 936, h: 1060}),
  '4x5': portrait('4x5', 1080, 1350, 790, 1090, 8, 58, 70, 675 - 468, 1250, {x: 72, y: 150, w: 936, h: 1040}),
};
export const lerpRect = (a: Rect, b: Rect, t: number): Rect => ({
  x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, w: a.w + (b.w - a.w) * t, h: a.h + (b.h - a.h) * t,
});


/**
 * Top offset that keeps a scene's stack vertically centered in its 900 px box: centered on the first
 * content, then springing to re-center when more content arrives at `at` (same spring as a page move).
 */
export const centerStack = (f: number, box: number, before: number, after: number, at: number) =>
  lerp((box - before) / 2, (box - after) / 2, sp(f, at, springs.scroll));

// ---- Layout modes (put MODES in timeline.ts with frames from words.json)
export type Mode = 'head' | 'split' | 'viz';
declare const MODES: [number, Mode][];
// Two layout weights: s (speaker shares the frame with the visualizer) and v (the visualizer fills the frame).
const TARGET = {head: [0, 0], split: [1, 0], viz: [1, 1]} as const;
const weights = (f: number) => {
  let s = 0, v = 0;
  for (let i = 1; i < MODES.length; i++) {
    const [at, mode] = MODES[i];
    const p = sp(f, at, springs.morph);
    s += (TARGET[mode][0] - TARGET[MODES[i - 1][1]][0]) * p;
    v += (TARGET[mode][1] - TARGET[MODES[i - 1][1]][1]) * p;
  }
  return {s, v};
};

