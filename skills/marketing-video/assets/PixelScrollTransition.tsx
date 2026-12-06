import { useEffect, useMemo, useRef, type ReactNode } from 'react';

// A port of tester.army's own PixelScrollTransition (Canvas 2D, chunk
// 3jjmx0-tonilx.js; BRAND.md §2). Same colors, cell size, per-cell thresholds,
// mulberry32 seed and scroll-progress formula. The site drives it from the page
// scroll; the video drives `scroll` from a spring, and ScrollWipe moves the two
// scenes like page sections so the band reads as the page scrolling.
export const TA_DARK = '#161616';
export const TA_LIGHT = '#f9f8f7';

const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));

type Grid = { cols: number; rows: number; pixels: { row: number; col: number; threshold: number }[] };

export function buildGrid(width: number, height: number): Grid {
  const cell = clamp((width / 1512) * 42, 18, 42);
  const cols = Math.max(1, Math.round(width / cell));
  const rows = Math.max(1, Math.round(height / cell));
  let seed = (13 + 13 * cols + 29 * rows) >>> 0;
  const rand = () => {
    let t = Math.imul((seed += 0x6d2b79f5) ^ (seed >>> 15), 1 | seed);
    t ^= t + Math.imul(t ^ (t >>> 7), 61 | t);
    return ((t ^ (t >>> 14)) >>> 0) / 0x100000000;
  };
  const pixels: Grid['pixels'] = [];
  for (let row = 0; row < rows; row += 1) {
    for (let col = 0; col < cols; col += 1) {
      const base = 0.02 + 0.7999999999999999 * (1 - (rows <= 1 ? 0.5 : row / (rows - 1)));
      const threshold = clamp(base + (rand() - 0.5) * 0.34 + (rand() - 0.5) * 0.08 + 0.03 * Math.sin(0.72 * col + 1.13 * row), 0.02, 0.94);
      pixels.push({ row, col, threshold });
    }
  }
  return { cols, rows, pixels };
}

/** The site's scroll progress for a band at `top` px in a viewport `viewportH` tall. */
export function bandProgress(top: number, bandH: number, viewportH: number, desktop = true) {
  const raw = clamp((viewportH - top) / (0.38 * viewportH + bandH));
  const u = desktop ? 0.4 : 0.18;
  return clamp((raw - u) / (0.99 - u), 0, 0.7);
}

/** The band itself: 48:8 on desktop, from-color fill with to-color cells. */
export function PixelBand({ width, progress, from, to }: { width: number; progress: number; from: string; to: string }) {
  const height = Math.round((width * 8) / 48);
  const grid = useMemo(() => buildGrid(width, height), [width, height]);
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const dpr = 2;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    const ctx = canvas.getContext('2d')!;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = from;
    ctx.fillRect(0, 0, width, height);
    const cw = width / grid.cols;
    const ch = height / grid.rows;
    ctx.fillStyle = to;
    for (const p of grid.pixels) {
      if (progress >= p.threshold) {
        ctx.fillRect(Math.floor(p.col * cw), Math.floor(p.row * ch), Math.ceil(cw) + 1, Math.ceil(ch) + 1);
      }
    }
  }, [grid, width, height, progress, from, to]);
  return <canvas ref={ref} style={{ width, height, display: 'block' }} />;
}

/**
 * Scene A, the band, then scene B, stacked like page sections and scrolled by
 * `scroll` (0 = A fills the frame, 1 = B fills the frame).
 */
export function ScrollWipe({
  width,
  height,
  scroll,
  from = TA_DARK,
  to = TA_LIGHT,
  a,
  b,
}: {
  width: number;
  height: number;
  scroll: number;
  from?: string;
  to?: string;
  a: ReactNode;
  b: ReactNode;
}) {
  const bandH = Math.round((width * 8) / 48);
  const travel = height + bandH;
  const y = -scroll * travel;
  const bandTop = height + y;
  // Video: cells start flipping as soon as the band enters (the site waits until it is 40% up),
  // so no flat strip opens between the sections. Same 0.7 cap as the site.
  const progress = 0.7 * Math.min(1, Math.max(0, (height - bandTop) / (0.75 * height)));
  return (
    <div style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}>
      <div style={{ position: 'absolute', left: 0, top: 0, width, transform: `translateY(${y}px)` }}>
        <div style={{ position: 'relative', width, height, overflow: 'hidden', background: from }}>{a}</div>
        <PixelBand width={width} progress={progress} from={from} to={to} />
        <div style={{ position: 'relative', width, height, overflow: 'hidden', background: to }}>{b}</div>
      </div>
    </div>
  );
}
