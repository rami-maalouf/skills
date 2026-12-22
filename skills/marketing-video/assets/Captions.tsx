// From the QA Swarm video (marketing-video skill). Word-by-word captions from words.json (scripts/cut.py).
// Adjust ACCENT to the video's key words and brand colors.
import {useCurrentFrame} from 'remotion';
import data from './words.json';
import {C, SANS} from './brand';
import {FPS, mixColor, sp, springs, lerp} from './motion';

type Word = {w: string; s: number; e: number};
const ACCENT: Record<string, string> = {
  pass: C.greenText, fail: C.redText, e2e: C.blueText, markdown: C.blueText, parallel: C.blueText,
  simulators: C.blueText, simulator: C.blueText, cloud: C.blueText, caches: C.blueText, replays: C.blueText,
};
const key = (w: string) => w.toLowerCase().replace(/[.,']/g, '');

// Chunks of up to 3 words or 18 characters, broken after punctuation.
const chunks: Word[][] = [];
{
  let cur: Word[] = [];
  for (const w of data.words as Word[]) {
    if (!w.w) continue;
    const len = cur.map((x) => x.w).join(' ').length + w.w.length;
    if (cur.length && (cur.length >= 3 || len > 18)) { chunks.push(cur); cur = []; }
    cur.push(w);
    if (/[.,]$/.test(w.w)) { chunks.push(cur); cur = []; }
  }
  if (cur.length) chunks.push(cur);
}

export const Captions: React.FC<{x: number; y: number; w: number; size: number; hideFrom: number}> = ({x, y, w, size, hideFrom}) => {
  const f = useCurrentFrame();
  const t = f / FPS;
  return (
    <div style={{position: 'absolute', left: x - w / 2, top: y - size, width: w, height: size * 2, pointerEvents: 'none'}}>
      {chunks.map((ch, i) => {
        const start = Math.round(ch[0].s * FPS) - 3;
        const next = chunks[i + 1] ? Math.round(chunks[i + 1][0].s * FPS) - 3 : Math.round(hideFrom);
        const end = Math.min(next, hideFrom, Math.round((ch[ch.length - 1].e + 0.6) * FPS));
        if (f < start || f > end + 20) return null;
        const out = f >= end - 4 ? sp(f, end - 4, {stiffness: 420, damping: 42, mass: 0.6}) : 0;
        if (out > 0.995) return null;
        return (
          <div key={i} style={{position: 'absolute', inset: 0, display: 'flex', justifyContent: 'center', alignItems: 'center', gap: size * 0.26, flexWrap: 'nowrap'}}>
            {ch.map((wd, j) => {
              const ws = Math.round(wd.s * FPS) - 3;
              const inn = sp(f, Math.max(start + 3, ws - 2), springs.caption);
              const said = t >= wd.s - 0.02;
              const accent = ACCENT[key(wd.w)];
              const color = accent && said ? mixColor('#ffffff', accent, (f - ws) / 6) : said ? '#ffffff' : '#ffffff';
              return (
                <span key={j} style={{display: 'inline-block', overflow: 'hidden', padding: `0 ${size * 0.04}px ${size * 0.12}px`, lineHeight: 1.15}}>
                  <span
                    style={{
                      display: 'inline-block',
                      fontFamily: SANS, fontWeight: 700, fontSize: size, letterSpacing: '-0.02em', color,
                      transform: `translateY(${lerp(115, 0, inn) - out * 140}%)`,
                      textShadow: '0 2px 18px rgba(0,0,0,0.55), 0 1px 3px rgba(0,0,0,0.5)',
                      whiteSpace: 'nowrap',
                    }}
                  >
                    {wd.w.replace(/[,]$/, '')}
                  </span>
                </span>
              );
            })}
          </div>
        );
      })}
    </div>
  );
};
