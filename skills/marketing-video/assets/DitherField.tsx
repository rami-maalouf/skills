import { useEffect, useRef } from 'react';

// The TesterArmy dark field from the end-card reference: two colors only, on a
// square grid, from an ordered (Bayer 4x4) dither of a soft cloud noise. About
// 42% of the cells are light, as measured on the reference.
const BAYER4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16);

function hash(x: number, y: number, seed: number) {
  let h = (x * 374761393 + y * 668265263 + seed * 2147483647) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
}

function valueNoise(x: number, y: number, seed: number) {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const xf = x - xi;
  const yf = y - yi;
  const s = (t: number) => t * t * (3 - 2 * t);
  const a = hash(xi, yi, seed);
  const b = hash(xi + 1, yi, seed);
  const c = hash(xi, yi + 1, seed);
  const d = hash(xi + 1, yi + 1, seed);
  const u = s(xf);
  const v = s(yf);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}

function cloud(x: number, y: number, seed: number) {
  let sum = 0;
  let amp = 0.55;
  let freq = 1;
  for (let o = 0; o < 4; o++) {
    sum += amp * valueNoise(x * freq, y * freq, seed + o * 17);
    amp *= 0.5;
    freq *= 2.1;
  }
  return sum / 1.03;
}

export type DitherFieldProps = {
  width: number;
  height: number;
  /** Cell size in px. The reference uses 5 px at 759 px wide (12.65 px at 1920). */
  cell: number;
  dark?: string;
  light?: string;
  /** Share of light cells (0..1). */
  density?: number;
  /** Noise blob size in cells. */
  scale?: number;
  /** Slow drift of the noise, in cells; animate it for the idle motion. */
  drift?: number;
  /**
   * Cloud mode: large, domain-warped noise in two layers that drift the same way at
   * different speeds, so the field rolls in like weather instead of crawling cell by cell.
   */
  clouds?: boolean;
  seed?: number;
  /** Thin the light cells out over the last N px, so the field melts into a solid edge (the scroll band). */
  fadeBottom?: number;
  /** Same, over the first N px (the field coming out of a band above it). */
  fadeTop?: number;
};

export function DitherField({
  width,
  height,
  cell,
  dark = '#161614',
  light = '#383837',
  density = 0.42,
  scale = 14,
  drift = 0,
  clouds = false,
  seed = 7,
  fadeBottom = 0,
  fadeTop = 0,
}: DitherFieldProps) {
  const ref = useRef<HTMLCanvasElement>(null);
  const cols = Math.ceil(width / cell);
  const rows = Math.ceil(height / cell);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    canvas.width = cols;
    canvas.height = rows;
    const ctx = canvas.getContext('2d')!;
    const img = ctx.createImageData(cols, rows);
    const parse = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    const D = parse(dark);
    const L = parse(light);
    const bias = density - 0.5;
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const fromBottom = height - (y + 0.5) * cell;
        const fromTop = (y + 0.5) * cell;
        const fade = Math.max(
          fadeBottom > 0 ? Math.max(0, 1 - fromBottom / fadeBottom) : 0,
          fadeTop > 0 ? Math.max(0, 1 - fromTop / fadeTop) : 0,
        );
        let base: number;
        if (clouds) {
          // Big soft blobs (2.2x the reference scale), pushed sideways by a slower warp field.
          const sc = scale * 2.2;
          const t = drift / sc;
          const wx = (cloud(x / (sc * 1.6) - t * 0.35, y / (sc * 1.6), seed + 31) - 0.5) * 1.6;
          const wy = (cloud(x / (sc * 1.6) - t * 0.35 + 7.3, y / (sc * 1.6) + 2.1, seed + 47) - 0.5) * 0.8;
          const far = cloud(x / sc - t + wx, y / sc + wy, seed);
          const near = cloud(x / (sc * 0.62) - t * 1.7 + wx * 0.6, y / (sc * 0.62) + wy, seed + 13);
          base = 0.5 + (far * 0.62 + near * 0.38 - 0.5) * 1.55;
        } else {
          base = cloud((x + drift) / scale, (y + drift * 0.35) / scale, seed);
        }
        const n = base + bias - fade * 0.9;
        const on = n > BAYER4[(y % 4) * 4 + (x % 4)];
        const c = on ? L : D;
        const i = (y * cols + x) * 4;
        img.data[i] = c[0];
        img.data[i + 1] = c[1];
        img.data[i + 2] = c[2];
        img.data[i + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }, [cols, rows, dark, light, density, scale, drift, clouds, seed, fadeBottom, fadeTop, cell, height]);

  return (
    <canvas
      ref={ref}
      style={{ width: cols * cell, height: rows * cell, imageRendering: 'pixelated', display: 'block' }}
    />
  );
}
