// From the QA Swarm video (marketing-video skill). Two-tone ordered-dither glow after expo.dev's grain halos.
// Animate `strength` to ease it in with a transition and advance `phase` for a slow outward ripple.
import React, {useMemo} from 'react';

/**
 * Dithered stipple glow, after the grain halos behind floating cards on expo.dev.
 * Ordered (Bayer 8x8) dither of a rounded-rect falloff: dots only, two tones, no blur.
 */
const BAYER8 = (() => {
  const m = [[0, 2], [3, 1]];
  let b = m;
  for (let n = 2; n < 8; n *= 2) {
    const nb: number[][] = [];
    for (let y = 0; y < n * 2; y++) { nb.push([]); for (let x = 0; x < n * 2; x++) nb[y].push(4 * b[y % n][x % n] + m[Math.floor(y / n)][Math.floor(x / n)]); }
    b = nb;
  }
  return b.map((r) => r.map((v) => (v + 0.5) / 64));
})();
/** `strength` scales the glow (animate it to ease in); `phase` moves a slow ripple outward through the dither. */
export const DitherGlow: React.FC<{w: number; h: number; spread: number; cell?: number; color?: string; strength?: number; radius?: number; phase?: number}> = ({w, h, spread, cell = 4, color = '#3a3a3a', strength = 0.85, radius = 40, phase = 0}) => {
  const W = w + spread * 2, H = h + spread * 2;
  const rects = useMemo(() => {
    const out: string[] = [];
    for (let y = 0; y < H; y += cell) for (let x = 0; x < W; x += cell) {
      const dx = Math.max(spread + radius - x, 0, x - (spread + w - radius));
      const dy = Math.max(spread + radius - y, 0, y - (spread + h - radius));
      const d = Math.hypot(dx, dy) - radius;
      if (d <= 0) continue;
      const v = strength * Math.pow(1 - Math.min(1, d / spread), 2.2) * (1 + 0.28 * Math.sin(d / 9 - phase));
      if (v > BAYER8[(y / cell) % 8][(x / cell) % 8]) out.push(`M${x} ${y}h${cell * 0.62}v${cell * 0.62}h${-cell * 0.62}z`);
    }
    return out.join('');
  }, [W, H, cell, spread, w, h, strength, radius, phase]);
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: -spread, top: -spread, pointerEvents: 'none'}}>
      <path d={rects} fill={color} />
    </svg>
  );
};

