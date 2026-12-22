import { interpolate, spring } from 'remotion';
import { ease, FPS } from '../tokens/motion';

export type SpringCfg = { stiffness: number; damping: number; mass: number };
export type Rect = { x: number; y: number; w: number; h: number };

/** Spring from 0 to 1 that starts at `start` (negative frame offsets start "in motion"). */
export function sp(frame: number, start: number, config: SpringCfg) {
  return spring({ frame: frame - start, fps: FPS, config });
}

/** Eased 0..1 ramp over [start, start + dur]. Never linear for UI (PLAN.md §4). */
export function ramp(frame: number, start: number, dur: number, easing: (t: number) => number = ease.out) {
  return interpolate(frame, [start, start + dur], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing });
}

export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const lerpRect = (a: Rect, b: Rect, t: number): Rect => ({ x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t), w: lerp(a.w, b.w, t), h: lerp(a.h, b.h, t) });
export const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/** Enter then exit: fade in over `inDur` from `start`, fade out (faster, ease-in) from `end`. */
export function life(frame: number, start: number, end: number, inDur = 15, outDur = 9) {
  return ramp(frame, start, inDur) * (1 - ramp(frame, end, outDur, ease.in));
}

/** Uneven per-character typing times (seeded), scaled to fit [start, end]. */
export function typingSchedule(text: string, start: number, end: number, seed = 3) {
  let s = seed;
  const rand = () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return s / 4294967296;
  };
  const gaps = [...text].map((ch, i) => {
    const prev = text[i - 1];
    return 1 + rand() * 2 + (prev === ' ' ? 1.4 : 0) + (ch === ' ' ? 0.4 : 0);
  });
  const total = gaps.reduce((a, b) => a + b, 0);
  const k = (end - start) / total;
  let t = start;
  return gaps.map((g) => (t += g * k));
}

export function typedCount(frame: number, times: number[]) {
  let n = 0;
  for (const t of times) if (frame >= t) n++;
  return n;
}

// Page-scroll geometry shared by the World and every layer that rides a wipe, so
// content moves at exactly the dither band's speed (PixelScrollTransition, 48:8 band).
export const FRAME_W = 1920;
export const FRAME_H = 1080;
export const BAND = Math.round((FRAME_W * 8) / 48);
const SCROLL = { stiffness: 90, damping: 19, mass: 1 };
/** How far the page has scrolled for a wipe starting at `start` (px, negative = up). */
export const scrolled = (frame: number, start: number) => -sp(frame, start, SCROLL) * (FRAME_H + BAND);
/** Offset of the section that arrives with a wipe: one page below, then up into place. */
export const ride = (frame: number, start: number) => FRAME_H + BAND + scrolled(frame, start);
/** Page scroll by an arbitrary distance with the same spring (dark-to-dark scrolls have no band). */
export const scrollBy = (frame: number, start: number, dist: number) => -sp(frame, start, SCROLL) * dist;

// ---------------------------------------------------------------- Beat grid (120 BPM at 60 fps)
// One beat = 30 frames; an 8th = 15; a 16th = 7.5. Every press, tap, line and keystroke in the
// cut starts on this grid, so the picture moves with the music (scripts/soundtrack.ts).
export const BEAT_F = 30;
export const EIGHTH_F = 15;
export const SIXTEENTH_F = 7.5;

/** Start frame of each word when a text types one word per grid step. */
export function wordStarts(text: string, start: number, step: number) {
  return text.split(' ').map((_, w) => start + w * step);
}

/**
 * Per-character times for word-by-word typing on the grid: each word starts on its step and its
 * letters follow 0.5 frame apart (a quick roll); the space before a word lands with that word.
 * Same shape as typingSchedule, so typedCount works on it.
 */
export function wordSchedule(text: string, start: number, step: number) {
  const times: number[] = [];
  let w = 0;
  let j = 0;
  for (let i = 0; i < text.length; i++) {
    if (text[i] === ' ') {
      w++;
      j = 0;
      times.push(start + w * step);
      continue;
    }
    times.push(start + w * step + j * 0.5);
    j++;
  }
  return times;
}
