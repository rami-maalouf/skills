import { Easing } from 'remotion';

// PLAN.md §4. Springs move things in space; curves drive opacity, color, blur.
export const springs = {
  precise: { stiffness: 170, damping: 26, mass: 1 },
  cursor: { stiffness: 120, damping: 20, mass: 0.8 },
  morph: { stiffness: 140, damping: 24, mass: 1 },
  camera: { stiffness: 60, damping: 17, mass: 1.2 },
  scroll: { stiffness: 90, damping: 19, mass: 1 },
  success: { stiffness: 260, damping: 16, mass: 0.6 },
} as const;

export const ease = {
  out: Easing.bezier(0.23, 1, 0.32, 1),
  inOut: Easing.bezier(0.77, 0, 0.175, 1),
  sheet: Easing.bezier(0.32, 0.72, 0, 1),
  in: Easing.bezier(0.55, 0, 1, 0.45),
} as const;

export const FPS = 60;
export const BEAT = 30; // 120 BPM
