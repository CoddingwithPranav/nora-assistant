import type { VoiceState } from "@/lib/types";

/**
 * How each voice state looks and moves.
 *
 * `token` names a CSS custom property rather than a hex, so the orb follows
 * globals.css instead of keeping its own copy of the palette.
 */
export type Mood = {
  /** Colour of the hot elements: core, waveform, leading arcs. */
  token: string;
  /** Colour of the structural rings behind them. */
  frameToken: string;
  /** Multiplier on every ring's rotation. */
  speed: number;
  /** How far the waveform ring deflects, 0 when there is no audio to show. */
  wave: number;
  /** Core brightness and pulse depth. */
  core: number;
  /** Extra behaviour layered on top of the rings. */
  mode: "idle" | "scan" | "live" | "pulse" | "chase";
};

export const MOODS: Record<VoiceState, Mood> = {
  off: {
    token: "--color-deep",
    frameToken: "--color-deep",
    speed: 0.15,
    wave: 0,
    core: 0.25,
    mode: "idle",
  },
  connecting: {
    token: "--color-signal",
    frameToken: "--color-deep",
    speed: 0.35,
    wave: 0,
    core: 0.35,
    mode: "scan",
  },
  listening: {
    token: "--color-signal",
    frameToken: "--color-deep",
    speed: 0.6,
    wave: 1,
    core: 0.7,
    mode: "live",
  },
  transcribing: {
    token: "--color-signal",
    frameToken: "--color-deep",
    speed: 1.1,
    wave: 0.35,
    core: 0.8,
    mode: "pulse",
  },
  thinking: {
    token: "--color-signal",
    frameToken: "--color-deep",
    speed: 1.7,
    wave: 0,
    core: 0.6,
    mode: "chase",
  },
  speaking: {
    token: "--color-mint",
    frameToken: "--color-signal",
    speed: 0.9,
    wave: 1,
    core: 1,
    mode: "live",
  },
};
