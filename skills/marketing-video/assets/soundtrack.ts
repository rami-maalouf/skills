// TEMPLATE from the original launch video (marketing-video skill). Copy to scripts/soundtrack.ts,
// then: fix the imports below for your project, rewrite the "SFX cues" section for your
// timeline (keep the helpers, palette, music bed, groove and mix), and set DROPS in the groove
// to your transition frames. Run: bun scripts/soundtrack.ts

// Synthesizes the launch soundtrack (music bed + subtle SFX) from the frame plan, so the
// audio follows timeline.ts. No dependencies: `bun scripts/soundtrack.ts` writes
// public/audio/{soundtrack,music,sfx}.wav (48 kHz, 16-bit stereo).
import { mkdirSync, writeFileSync } from 'node:fs';
import { DURATION, T } from '../src/video/timeline';
import { BEAT_F, EIGHTH_F, SIXTEENTH_F, typingSchedule } from '../src/video/util';
import { yellowNoteText } from '../src/surfaces/amber/data';
import { compareVideo } from '../src/surfaces/github/data';

const SR = 48000;
const FPS = 60;
const N = Math.ceil((DURATION / FPS) * SR) + SR; // one extra second for tails, trimmed at the end
const TAU = Math.PI * 2;
const sec = (frame: number) => frame / FPS;

type Bus = { l: Float32Array; r: Float32Array };
const bus = (): Bus => ({ l: new Float32Array(N), r: new Float32Array(N) });
const music = bus();
const sfx = bus();
const verbSend = bus(); // shared reverb send for both

// ---------------------------------------------------------------- helpers

let seed = 7;
const rnd = () => ((seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296);
const noise = () => rnd() * 2 - 1;
const db = (d: number) => Math.pow(10, d / 20);
const midi = (n: number) => 440 * Math.pow(2, (n - 69) / 12);
const pan = (p: number) => [Math.cos(((p + 1) * Math.PI) / 4), Math.sin(((p + 1) * Math.PI) / 4)] as const;

/** Biquad (RBJ) with per-sample retuning. */
class Biquad {
  b0 = 0; b1 = 0; b2 = 0; a1 = 0; a2 = 0; x1 = 0; x2 = 0; y1 = 0; y2 = 0;
  constructor(public type: 'lp' | 'hp' | 'bp', f = 1000, public q = 0.707) { this.set(f); }
  set(f: number, q = this.q) {
    const w = (TAU * Math.min(f, SR * 0.45)) / SR;
    const c = Math.cos(w), al = Math.sin(w) / (2 * q);
    let b0, b1, b2;
    if (this.type === 'lp') { b0 = (1 - c) / 2; b1 = 1 - c; b2 = (1 - c) / 2; }
    else if (this.type === 'hp') { b0 = (1 + c) / 2; b1 = -(1 + c); b2 = (1 + c) / 2; }
    else { b0 = al; b1 = 0; b2 = -al; }
    const a0 = 1 + al;
    this.b0 = b0 / a0; this.b1 = b1 / a0; this.b2 = b2 / a0; this.a1 = (-2 * c) / a0; this.a2 = (1 - al) / a0;
  }
  run(x: number) {
    const y = this.b0 * x + this.b1 * this.x1 + this.b2 * this.x2 - this.a1 * this.y1 - this.a2 * this.y2;
    this.x2 = this.x1; this.x1 = x; this.y2 = this.y1; this.y1 = y;
    return y;
  }
}

/** Write a mono voice into a bus: fn(t) returns a sample for local time t in seconds. */
function voice(out: Bus, t0: number, dur: number, gain: number, p: number, fn: (t: number) => number, send = 0.2) {
  const [gl, gr] = pan(p);
  const s0 = Math.max(0, Math.round(t0 * SR));
  const s1 = Math.min(N, Math.round((t0 + dur) * SR));
  for (let i = s0; i < s1; i++) {
    const v = fn((i - s0) / SR) * gain;
    out.l[i] += v * gl; out.r[i] += v * gr;
    verbSend.l[i] += v * gl * send; verbSend.r[i] += v * gr * send;
  }
}

const env = (t: number, a: number, d: number) => (t < a ? t / a : Math.exp(-(t - a) / d));
const smooth = (x: number) => (x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x));

// ---------------------------------------------------------------- SFX palette (all quiet)

/** Mouse/trackpad click: two tiny filtered transients. */
function click(t0: number, gain = db(-24)) {
  for (const [dt, g, f] of [[0, 1, 3800], [0.075, 0.55, 3200]] as const) {
    const bp = new Biquad('bp', f, 2.2);
    voice(sfx, t0 + dt, 0.04, gain * g, 0.1, (t) => bp.run(noise()) * Math.exp(-t / 0.004) * 3, 0.1);
  }
}

/** Key tick: very short, slightly random (log lines, comment blocks). */
function key(t0: number, gain = db(-33), p = 0) {
  const f = 2600 + rnd() * 1600;
  const bp = new Biquad('bp', f, 3);
  const g = gain * (0.7 + rnd() * 0.5);
  voice(sfx, t0, 0.03, g, p + (rnd() - 0.5) * 0.2, (t) => bp.run(noise()) * Math.exp(-t / 0.0035) * 3, 0.05);
}

/**
 * Silent (dampened) mechanical switch: a muffled plastic thock on the way down and a fainter,
 * softer one on release. No click leaf, nothing above ~1.5 kHz. The space bar is deeper.
 */
function mechKey(t0: number, ch: string, gain = db(-37), p = 0) {
  const space = ch === ' ';
  const g = gain * (0.8 + rnd() * 0.35) * (space ? 1.2 : 1);
  const thock = (space ? 165 : 230) * (0.94 + rnd() * 0.12);
  const lpCut = space ? 900 : 1300 + rnd() * 300;
  for (const [dt, k, cut] of [[0, 1, lpCut], [0.045 + rnd() * 0.02, 0.35, lpCut * 1.2]] as const) {
    const lp = new Biquad('lp', cut, 0.9);
    const lp2 = new Biquad('lp', cut, 0.9);
    voice(sfx, t0 + dt, 0.06, g * k, p + (rnd() - 0.5) * 0.25, (t) => {
      const body = lp2.run(lp.run(noise())) * env(t, 0.0006, 0.006) * 2.2;
      const tone = Math.sin(TAU * thock * t) * env(t, 0.001, 0.011) * 0.9;
      return body + tone;
    }, 0.06);
  }
}

/**
 * iOS keyboard click: a short, dry, woody tick (band-limited around 1.5 to 3 kHz with a fast
 * damped tone). The space bar uses the lower "modifier" tock.
 */
function iosKey(t0: number, ch: string, gain = db(-35), p = 0) {
  const space = ch === ' ';
  const g = gain * (0.88 + rnd() * 0.18);
  const f = space ? 760 : 1250 + rnd() * 60;
  const bp = new Biquad('bp', space ? 1100 : 2300, 1.4);
  const hp = new Biquad('hp', 400);
  let ph = 0;
  voice(sfx, t0, 0.04, g, p, (t) => {
    ph += (TAU * f * (1 + 0.25 * Math.exp(-t / 0.002))) / SR;
    const tone = Math.sin(ph) * env(t, 0.0003, space ? 0.007 : 0.0045);
    const tick = bp.run(noise()) * env(t, 0.0002, 0.0018) * 1.6;
    return hp.run(tone + tick);
  }, 0.04);
}

/** Soft glassy tap (the agent signature tap). */
function tap(t0: number, gain = db(-23), p = 0) {
  const lp = new Biquad('lp', 2400);
  voice(sfx, t0, 0.35, gain, p, (t) => {
    const body = Math.sin(TAU * 1180 * t) * env(t, 0.002, 0.035) + 0.4 * Math.sin(TAU * 2360 * t) * env(t, 0.001, 0.015);
    const thock = lp.run(noise()) * env(t, 0.0005, 0.004) * 0.6;
    return body + thock;
  }, 0.25);
}

/** Bubble pop: quick downward pitch. */
function pop(t0: number, gain = db(-24), p = 0) {
  let ph = 0;
  voice(sfx, t0, 0.2, gain, p, (t) => {
    ph += (TAU * (520 + 900 * Math.exp(-t / 0.018))) / SR;
    return Math.sin(ph) * env(t, 0.001, 0.045);
  }, 0.3);
}

/** Tiny UI tick (status turns green). */
function tick(t0: number, gain = db(-28), p = 0, f = 2950) {
  voice(sfx, t0, 0.25, gain, p, (t) => (Math.sin(TAU * f * t) + 0.3 * Math.sin(TAU * f * 2.01 * t)) * env(t, 0.001, 0.03), 0.35);
}

/** Air whoosh: band-passed noise, swept, shaped to a page-scroll spring. */
function whoosh(t0: number, dur: number, gain: number, f0: number, f1: number, p0 = 0, p1 = 0) {
  // Kept as air, not a swoop: 9 dB under the cue level, dark, and half the sweep range.
  gain *= WHOOSH_GAIN;
  f1 = f0 * Math.sqrt(f1 / f0);
  const bp = new Biquad('bp', f0, 0.6);
  const lp = new Biquad('lp', 2800);
  const s0 = Math.round(t0 * SR);
  const n = Math.round(dur * SR);
  for (let i = 0; i < n && s0 + i < N; i++) {
    const k = i / n;
    // fast-ish rise, long fall, like the scroll spring's velocity
    const a = Math.pow(Math.sin(Math.PI * Math.pow(k, 0.6)), 2);
    bp.set(f0 * Math.pow(f1 / f0, smooth(k)));
    const v = lp.run(bp.run(noise())) * a * gain * 2.2;
    const [gl, gr] = pan(p0 + (p1 - p0) * k);
    const j = s0 + i;
    sfx.l[j] += v * gl; sfx.r[j] += v * gr;
    verbSend.l[j] += v * gl * 0.25; verbSend.r[j] += v * gr * 0.25;
  }
}

/** Bell partials (soft FM-free, additive). */
function bell(t0: number, note: number, gain: number, p = 0, decay = 0.9) {
  const f = midi(note);
  const parts = [[1, 1, 1], [2.0, 0.35, 0.5], [3.01, 0.12, 0.3], [4.2, 0.05, 0.18]] as const;
  voice(sfx, t0, decay * 4, gain, p, (t) => {
    let v = 0;
    for (const [m, a, d] of parts) v += Math.sin(TAU * f * m * t) * a * Math.exp(-t / (decay * d));
    return v * Math.min(1, t / 0.004);
  }, 0.55);
}

/** Low soft swell (boot / landing). */
function swell(t0: number, dur: number, note: number, gain: number) {
  const f = midi(note);
  voice(sfx, t0, dur, gain, 0, (t) => {
    const k = t / dur;
    const a = Math.sin(Math.PI * Math.pow(k, 0.45));
    return (Math.sin(TAU * f * t) + 0.25 * Math.sin(TAU * f * 2 * t + 0.3)) * a * a;
  }, 0.4);
}

/** Scan shimmer: a faint high band sweep while the vision frame scans. */
function shimmer(t0: number, dur: number, gain: number) {
  const bp = new Biquad('bp', 5000, 6);
  const s0 = Math.round(t0 * SR);
  const n = Math.round(dur * SR);
  for (let i = 0; i < n; i++) {
    const k = i / n;
    bp.set(3500 + 4500 * k);
    const a = Math.sin(Math.PI * k) * (0.75 + 0.25 * Math.sin(TAU * 12 * (i / SR)));
    const v = bp.run(noise()) * a * gain * 4;
    const [gl, gr] = pan(-0.3 + 0.6 * k);
    sfx.l[s0 + i] += v * gl; sfx.r[s0 + i] += v * gr;
    verbSend.l[s0 + i] += v * gl * 0.4; verbSend.r[s0 + i] += v * gr * 0.4;
  }
}

// ---------------------------------------------------------------- SFX cues

const WHOOSH_GAIN = db(-9); // transition whooshes sit well under the cue levels below

// Shot 1: the headline rises in, the PR title and description type, the click.
whoosh(0, 0.55, db(-30), 2400, 700); // riser tail: the video starts in motion
for (const [f, p] of [[T.headlineA + 6, -0.2], [T.headlineA + 10, 0], [T.headlineB + 6, 0.2]] as const) tick(sec(f), db(-34), p, 1900);
const titleKeys = typingSchedule(compareVideo.title, T.titleType, T.titleEnd, 5);
const descKeys = typingSchedule(compareVideo.description, T.descType, T.descEnd, 9);
const prKeys = [...titleKeys.map((f, i) => [f, compareVideo.title[i]] as const), ...descKeys.map((f, i) => [f, compareVideo.description[i]] as const)];
for (const [f, ch] of prKeys) mechKey(sec(f), ch, db(-38), -0.1);
whoosh(sec(T.cursorGo), 0.4, db(-38), 1800, 3200, 0.5, 0.1); // cursor glides to the button
click(sec(T.click));
click(sec(T.mergeClick));
click(sec(T.confirmClick));

// Shot 2: the page scrolls to the run, jobs go green, the camera pushes in on e2e.
whoosh(sec(T.page1), 0.9, db(-27), 500, 1800, 0, 0);
// The jobs turn green: soft, short bells in the song's key, rising D6, G6, B6 job by job.
const ding = (f: number, note: number, p: number) => bell(sec(f), note, db(-31), p, 0.22);
ding(T.getBuildOk, 86, -0.25);
ding(T.repackOk, 91, 0.05);
whoosh(sec(T.zoom), 1.2, db(-30), 300, 1400, 0.2, 0.3); // push-in
ding(T.e2eLift, 95, 0.3);

// Shot 3: wipe to light, the simulator boots, Amber lands on Home.
whoosh(sec(T.wipe1), 1.0, db(-26), 450, 2000);
swell(sec(T.boot + 6), 2.0, 43, db(-30)); // G2 hum under the splash
bell(sec(T.home), 79, db(-36), 0.25, 0.5); // the app is up: a faint glint

// Shot 4: the session page slides away, the log streams, the agent taps and types.
whoosh(sec(T.toShot4), 0.8, db(-31), 600, 1600, 0.4, -0.4);
for (let i = 0; i < 5; i++) key(sec(T.logIn + EIGHTH_F + i * SIXTEENTH_F), db(-40), 0.4);
key(sec(T.typeStart), db(-41), 0.4); // the act line appears as the agent starts typing
key(sec(T.tapSave + EIGHTH_F), db(-41), 0.4); // the waitFor line
tap(sec(T.tapAdd), db(-24), -0.2);
whoosh(sec(T.tapAdd + 2), 0.45, db(-36), 900, 2200, -0.2, -0.2); // the sheet slides up
tap(sec(T.tapNote), db(-24), -0.2);
const noteKeys = typingSchedule(yellowNoteText, T.typeStart, T.typeEnd);
noteKeys.forEach((f, i) => iosKey(sec(f), yellowNoteText[i], db(-36), -0.25));
tap(sec(T.tapYellow), db(-23), -0.25);
pop(sec(T.tapYellow + 2), db(-25), -0.25);
tap(sec(T.tapSave), db(-24), -0.2);
whoosh(sec(T.tapSave + 4), 0.35, db(-36), 2000, 800, -0.2, -0.2); // the sheet drops

// Shot 5: the phone pushes over, the steps slide in, the vision scan, the check.
whoosh(sec(T.push), 0.9, db(-31), 500, 1300, -0.3, 0.3);
for (const d of [0, EIGHTH_F, BEAT_F]) whoosh(sec(T.stepsIn + d), 0.4, db(-38), 1200, 2600, -0.8, -0.5);
shimmer(sec(T.scan), sec(T.check - T.scan) + 0.1, db(-38));
bell(sec(T.check), 83, db(-29), -0.3, 0.7); // B5
bell(sec(T.check + 4), 88, db(-34), -0.3, 0.6); // E6, a soft "ding-ding"
// The merge lands: the success sound, a G major-9 arpeggio of bells.
// On 16ths (the beat grid), so it plays as a short phrase in time, not a flam.
for (const [i, n] of [79, 83, 86, 90].entries()) bell(sec(T.merged + i * SIXTEENTH_F), n, db(-28 - i * 1.5), -0.3 + i * 0.2, 1.1);

// Shot 6: wipe to dark, the comment unrolls, 4 passed, the end card.
whoosh(sec(T.wipe2), 1.0, db(-26), 1800, 450);
tick(sec(T.land), db(-30), 0, 2500);
// One key per comment block as it rises (on 16ths, as Launch.tsx's REVEAL), and a tick per passed count.
for (let i = 0; i < 7; i++) key(sec(T.commentIn + BEAT_F + i * SIXTEENTH_F), db(-40), 0.1);
for (let k = 3; k >= 1; k--) tick(sec(T.passed - k * SIXTEENTH_F), db(-36), 0, 2600 + (3 - k) * 150);
whoosh(sec(T.commentOut), 0.9, db(-29), 700, 2000);
whoosh(sec(T.endLogos), 0.7, db(-33), 1200, 500, -0.6, -0.6);
whoosh(sec(T.endLogos + SIXTEENTH_F), 0.7, db(-33), 1200, 500, 0.6, 0.6);
// The call to action types in under the logos (same schedule as Cta in Launch.tsx).
const CTA = 'npx e2e init';
typingSchedule(CTA, T.endLogos + 40, T.endLogos + 72, 5).forEach((f, i) => mechKey(sec(f), CTA[i], db(-38), 0));

// ---------------------------------------------------------------- Music bed (120 BPM, G major)

const BAR = 2; // seconds
// One chord per bar: Gmaj9, Em9, Cmaj9(#11), D6/9sus. The end card resolves on Gmaj9.
const CHORDS = [
  { root: 43, notes: [55, 59, 62, 66, 69] },
  { root: 40, notes: [52, 55, 59, 62, 66] },
  { root: 36, notes: [52, 55, 59, 62, 66] },
  { root: 38, notes: [54, 57, 59, 62, 64] },
];
const END = sec(T.endDivider);
const LAST = DURATION / FPS;
const chordAt = (t: number) => (t >= END ? CHORDS[0] : CHORDS[Math.floor(t / BAR) % 4]);

// Brightness and level by section, so the bed breathes with the cut.
function section(t: number) {
  const f = t * FPS;
  if (f < T.page1) return { bright: 0.25, level: 0.75 };
  if (f < T.wipe1) return { bright: 0.45, level: 0.9 };
  if (f < T.wipe2) return { bright: 0.55, level: 0.85 };
  if (f < T.commentOut) return { bright: 0.75, level: 1 };
  return { bright: 0.6, level: 1 };
}

// Pad: additive, detuned per side, crossfading between chords.
{
  const lp = [new Biquad('lp', 1200), new Biquad('lp', 1200)];
  const phase = new Float64Array(64);
  let level = 0;
  for (let i = 0; i < N; i++) {
    const t = i / SR;
    const s = section(t);
    level += (s.level - level) * 0.00005;
    const cut = 500 + 2600 * s.bright;
    lp[0].set(cut); lp[1].set(cut);
    // Notes from this chord and the previous, crossfaded over 0.5 s around the change.
    const idx = t >= END ? -1 : Math.floor(t / BAR);
    const local = t >= END ? t - END : t - idx * BAR;
    const xf = smooth(local / 0.5);
    const cur = chordAt(t);
    const prev = t >= END ? CHORDS[(Math.floor(END / BAR) % 4)] : CHORDS[((idx - 1) % 4 + 4) % 4];
    let L = 0, R = 0, p = 0;
    for (const [set, g] of [[cur.notes, xf], [prev.notes, 1 - xf]] as const) {
      if (g <= 0.0001) { p += set.length * 6; continue; }
      for (const n of set) {
        const f = midi(n);
        for (let side = 0; side < 2; side++) {
          const fr = f * (side ? 1.0025 : 0.9975);
          for (let h = 1; h <= 3; h++) {
            phase[p] = (phase[p] + (fr * h) / SR) % 1;
            const v = (Math.sin(TAU * phase[p]) / h) * g;
            if (side) R += v; else L += v;
            p++;
          }
        }
      }
    }
    // Fade in from frame 0 (already present), out over the end card.
    const fade = Math.min(1, 0.35 + t / 1.2) * (1 - smooth((t - (LAST - 1.6)) / 1.6));
    const g = db(-38) * level * fade;
    const l = lp[0].run(L) * g, r = lp[1].run(R) * g;
    music.l[i] += l; music.r[i] += r;
    verbSend.l[i] += l * 0.5; verbSend.r[i] += r * 0.5;
  }
}

// Sub bass: soft root on beats 1 and 3 from shot 2.
for (let b = 0; b * 0.5 < LAST; b += 2) {
  const t = b * 0.5;
  if (t * FPS < T.page1 - 10 || t >= END || inBreak(t)) continue;
  const f = midi(chordAt(t).root);
  voice(music, t, 1.0, db(-25) * (b % 4 === 0 ? 1 : 0.7), 0, (x) => Math.sin(TAU * f * x) * env(x, 0.01, 0.35), 0);
}
// Final low G under the end card.
voice(music, END, LAST - END + 0.6, db(-24), 0, (x) => Math.sin(TAU * midi(31) * 2 * x) * env(x, 0.02, 1.0), 0);

// Arpeggio: soft plucks on 8ths through the middle, quieter in the light section.
{
  const pattern = [0, 2, 1, 3, 2, 4, 1, 3];
  for (let e = 0; e * 0.25 < LAST; e++) {
    const t = e * 0.25;
    const f0 = t * FPS;
    if (f0 < T.zoom - 6 || f0 >= T.commentOut || inBreak(t)) continue;
    const ch = chordAt(t).notes;
    const n = ch[pattern[e % 8]] + 12;
    const f = midi(n);
    const accent = e % 2 === 0 ? 1 : 0.7;
    const g = db(f0 < T.wipe1 ? -33 : f0 < T.wipe2 ? -35 : -32) * accent;
    const lp = new Biquad('lp', 2200);
    voice(music, t, 0.5, g, e % 2 ? 0.35 : -0.35, (x) => lp.run(Math.sin(TAU * f * x) + 0.3 * Math.sin(TAU * f * 2 * x)) * env(x, 0.003, 0.12), 0.45);
  }
}

// ---------------------------------------------------------------- Groove (on the 120 BPM grid)
// The cut is paced to this grid (timeline.ts): one beat = 30 frames = 0.5 s, a 16th = 0.125 s.
// The groove builds into each transition: one beat of break (drums out, a riser), then the
// transition lands as the drop with a low impact on the downbeat.

function kick(t0: number, gain: number) {
  let ph = 0;
  const lp = new Biquad('lp', 1800);
  voice(music, t0, 0.42, gain, 0, (x) => {
    ph += (TAU * (46 + 95 * Math.exp(-x / 0.028))) / SR;
    return Math.sin(ph) * env(x, 0.0015, 0.13) + lp.run(noise()) * env(x, 0.0003, 0.004) * 0.25;
  }, 0);
}
function clap(t0: number, gain: number) {
  // Three tiny noise bursts 9 ms apart, then a short tail, band-passed: a soft, papery clap.
  for (const [dt, k] of [[0, 0.7], [0.009, 0.8], [0.018, 1]] as const) {
    const bp = new Biquad('bp', 1500, 0.9);
    voice(music, t0 + dt, dt === 0.018 ? 0.22 : 0.02, gain * k, 0.05, (x) => bp.run(noise()) * env(x, 0.0005, dt === 0.018 ? 0.05 : 0.004) * 2.4, 0.3);
  }
}
function hat(t0: number, gain: number, p: number) {
  const hp = new Biquad('hp', 7500);
  voice(music, t0, 0.07, gain, p, (x) => hp.run(noise()) * env(x, 0.0008, 0.014), 0.08);
}
/** A one-beat (or longer) noise riser that ends exactly on `t1`. */
function riser(t1: number, dur: number, gain: number) {
  const bp = new Biquad('bp', 800, 1.2);
  const s0 = Math.round((t1 - dur) * SR);
  const n = Math.round(dur * SR);
  for (let i = 0; i < n; i++) {
    const k = i / n;
    bp.set(700 * Math.pow(9, k));
    const v = bp.run(noise()) * Math.pow(k, 2.2) * gain * 3;
    music.l[s0 + i] += v; music.r[s0 + i] += v;
    verbSend.l[s0 + i] += v * 0.4; verbSend.r[s0 + i] += v * 0.4;
  }
}
/** The drop: a deep kick plus a short sub swell on a transition downbeat. */
function impact(t0: number, gain: number) {
  kick(t0, gain);
  voice(music, t0, 1.4, gain * 0.55, 0, (x) => Math.sin(TAU * midi(31) * x) * env(x, 0.01, 0.45), 0.1);
}

const BEAT = 0.5;
const STEP = BEAT / 4;
// Drops: the two wipes and the PR page leaving for the end card. The click is the first drop.
const DROPS = [T.click, T.wipe1, T.wipe2, T.commentOut].map(sec);
// The beat before each drop is a break. (A function, so the bed above can use it too.)
function inBreak(t: number) {
  return [T.click, T.wipe1, T.wipe2, T.commentOut].map(sec).some((d) => t >= d - 0.5 - 1e-6 && t < d - 1e-6);
}
for (const d of DROPS.slice(1)) riser(d, BEAT * 1.5, db(-34));
riser(sec(T.click), 1.5, db(-36)); // the intro builds into the click
for (const [i, d] of DROPS.entries()) impact(d, db(i === 0 ? -23 : -21));
impact(sec(T.endLogos), db(-24)); // the logos land

for (let st = 0; st * STEP < LAST; st++) {
  const t = st * STEP;
  const f = t * FPS;
  const beat = Math.floor(st / 4);
  const onBeat = st % 4 === 0;
  if (f >= T.commentOut || inBreak(t)) continue;
  if (f < T.click) {
    // Intro: a soft 8th-note hat pulse that grows toward the click.
    if (st % 2 === 0) hat(t, db(-44) * (0.5 + 0.5 * (f / T.click)) * (onBeat ? 1 : 0.7), 0.2);
    continue;
  }
  const isDrop = DROPS.some((d) => Math.abs(d - t) < 1e-6) || Math.abs(sec(T.endLogos) - t) < 1e-6;
  // Four-on-the-floor kick (the drops carry their own).
  if (onBeat && !isDrop) kick(t, db(f < T.wipe1 ? -29 : -27));
  // Claps on 2 and 4 once the app is on screen.
  if (onBeat && beat % 2 === 1 && f >= T.wipe1) clap(t, db(-33));
  // Hat on the "and" of every beat (straight 8ths with the kick), as the original bed had.
  if (st % 4 === 2) hat(t, db(-39), 0.25);
}

// ---------------------------------------------------------------- Reverb (Schroeder) + mix

function reverb(input: Float32Array, offset: number) {
  const out = new Float32Array(N);
  const combs = [1557, 1617, 1491, 1422, 1277, 1356].map((d) => ({ buf: new Float32Array(d + offset), i: 0, lp: 0 }));
  const aps = [556, 441, 341].map((d) => ({ buf: new Float32Array(d + offset), i: 0 }));
  for (let n = 0; n < N; n++) {
    const x = input[n] * 0.12;
    let y = 0;
    for (const c of combs) {
      const o = c.buf[c.i];
      c.lp = o * 0.55 + c.lp * 0.45; // damping
      c.buf[c.i] = x + c.lp * 0.86;
      c.i = (c.i + 1) % c.buf.length;
      y += o;
    }
    for (const a of aps) {
      const o = a.buf[a.i];
      const v = y + o * 0.5;
      a.buf[a.i] = v;
      a.i = (a.i + 1) % a.buf.length;
      y = o - v * 0.5;
    }
    out[n] = y;
  }
  return out;
}
const wetL = reverb(verbSend.l, 0);
const wetR = reverb(verbSend.r, 23);

// Duck the music a little under the two chimes and the end whoosh.
function duck(t: number) {
  let d = 1;
  for (const [f, depth, len] of [[T.check, 0.75, 0.6], [T.merged, 0.6, 1.2]] as const) {
    const x = t - sec(f);
    if (x > -0.02 && x < len) d = Math.min(d, 1 - (1 - depth) * Math.sqrt(Math.max(0, Math.sin((Math.PI * Math.max(0, x)) / len))));
  }
  return d;
}

const SFX_GAIN = db(6); // the SFX bus sits on top of the bed
const LEN = Math.round((DURATION / FPS) * SR);
function render(parts: { b: Bus; g: (t: number) => number }[], wet: number) {
  const L = new Float32Array(LEN), R = new Float32Array(LEN);
  for (let i = 0; i < LEN; i++) {
    const t = i / SR;
    for (const { b, g } of parts) { const k = g(t); L[i] += b.l[i] * k; R[i] += b.r[i] * k; }
    L[i] += wetL[i] * wet; R[i] += wetR[i] * wet;
    // gentle soft clip as a safety
    L[i] = Math.tanh(L[i] * 1.2) / 1.2; R[i] = Math.tanh(R[i] * 1.2) / 1.2;
  }
  // 10 ms fade at the very end so the cut is clean
  for (let i = 0; i < 480; i++) { const k = i / 480; L[LEN - 1 - i] *= k; R[LEN - 1 - i] *= k; }
  return { L, R };
}

function wav(path: string, { L, R }: { L: Float32Array; R: Float32Array }, norm: number) {
  const buf = Buffer.alloc(44 + LEN * 4);
  buf.write('RIFF', 0); buf.writeUInt32LE(36 + LEN * 4, 4); buf.write('WAVE', 8);
  buf.write('fmt ', 12); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(2, 22);
  buf.writeUInt32LE(SR, 24); buf.writeUInt32LE(SR * 4, 28); buf.writeUInt16LE(4, 32); buf.writeUInt16LE(16, 34);
  buf.write('data', 36); buf.writeUInt32LE(LEN * 4, 40);
  for (let i = 0; i < LEN; i++) {
    buf.writeInt16LE(Math.round(Math.max(-1, Math.min(1, L[i] * norm)) * 32767), 44 + i * 4);
    buf.writeInt16LE(Math.round(Math.max(-1, Math.min(1, R[i] * norm)) * 32767), 46 + i * 4);
  }
  writeFileSync(path, buf);
}

const mix = render([{ b: music, g: duck }, { b: sfx, g: () => SFX_GAIN }], 1);
let peak = 0;
for (let i = 0; i < LEN; i++) peak = Math.max(peak, Math.abs(mix.L[i]), Math.abs(mix.R[i]));
const norm = db(-1) / peak; // the same gain on the dry stems, so their levels match the mix
mkdirSync(new URL('../public/audio/', import.meta.url), { recursive: true });
const dir = new URL('../public/audio/', import.meta.url).pathname;
wav(dir + 'soundtrack.wav', mix, norm);
wav(dir + 'music.wav', render([{ b: music, g: duck }], 0), norm);
wav(dir + 'sfx.wav', render([{ b: sfx, g: () => SFX_GAIN }], 0), norm);
console.log(`wrote ${dir}soundtrack.wav (+ music.wav, sfx.wav), ${(LEN / SR).toFixed(2)} s, norm ${norm.toFixed(2)}`);
