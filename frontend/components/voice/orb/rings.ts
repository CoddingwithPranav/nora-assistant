/**
 * Pure canvas primitives for the HUD orb.
 *
 * Nothing here touches React or holds state: each function takes a context
 * and a geometry description and draws one layer. That is what makes the orb
 * cheap to re-tune -- and the badge and the overlay share these verbatim.
 */

const TAU = Math.PI * 2;

export type RingBase = {
  cx: number;
  cy: number;
  /** Radius of this layer, already scaled off the stage radius. */
  r: number;
  color: string;
  alpha?: number;
  width?: number;
};

function stroke(
  ctx: CanvasRenderingContext2D,
  { color, alpha = 1, width = 1 }: RingBase,
) {
  ctx.strokeStyle = color;
  ctx.globalAlpha = alpha;
  ctx.lineWidth = width;
  ctx.lineCap = "round";
}

/** A ring cut into arc segments with gaps between them. */
export function drawArcRing(
  ctx: CanvasRenderingContext2D,
  base: RingBase & { phase: number; segments: number[]; gap: number },
) {
  const { cx, cy, r, phase, segments, gap } = base;
  stroke(ctx, base);

  const total = segments.reduce((sum, span) => sum + span, 0) + gap * segments.length;
  let angle = phase;

  for (const span of segments) {
    const sweep = (span / total) * TAU;
    ctx.beginPath();
    ctx.arc(cx, cy, r, angle, angle + sweep);
    ctx.stroke();
    angle += sweep + (gap / total) * TAU;
  }
}

/** Radial tick marks, every `major`th one drawn long. */
export function drawTickRing(
  ctx: CanvasRenderingContext2D,
  base: RingBase & { phase: number; count: number; major: number; length: number },
) {
  const { cx, cy, r, phase, count, major, length } = base;
  stroke(ctx, base);

  for (let i = 0; i < count; i++) {
    const theta = phase + (i / count) * TAU;
    const long = i % major === 0;
    const inner = r - (long ? length : length * 0.4);
    const cos = Math.cos(theta);
    const sin = Math.sin(theta);

    ctx.globalAlpha = (base.alpha ?? 1) * (long ? 1 : 0.5);
    ctx.beginPath();
    ctx.moveTo(cx + cos * inner, cy + sin * inner);
    ctx.lineTo(cx + cos * r, cy + sin * r);
    ctx.stroke();
  }
}

/**
 * The audio-reactive ring: a closed polar plot whose radius is displaced by
 * the waveform. `deflect` is in pixels at full scale.
 */
export function drawWaveRing(
  ctx: CanvasRenderingContext2D,
  base: RingBase & { wave: Float32Array; deflect: number; phase: number },
) {
  const { cx, cy, r, wave, deflect, phase } = base;
  const bins = wave.length;
  if (bins === 0) return;

  stroke(ctx, base);
  ctx.beginPath();

  for (let i = 0; i <= bins; i++) {
    const index = i % bins;
    const theta = phase + (i / bins) * TAU;
    // Taper the seam so the first and last bins meet without a step.
    const taper = Math.sin((index / bins) * Math.PI);
    const radius = r + wave[index] * deflect * taper;
    const x = cx + Math.cos(theta) * radius;
    const y = cy + Math.sin(theta) * radius;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }

  ctx.closePath();
  ctx.stroke();
}

/** One bright arc orbiting a ring -- the "scanning" and "chase" tell. */
export function drawSweep(
  ctx: CanvasRenderingContext2D,
  base: RingBase & { phase: number; sweep: number },
) {
  const { cx, cy, r, phase, sweep } = base;
  const steps = 24;

  ctx.lineWidth = base.width ?? 2;
  ctx.lineCap = "round";
  ctx.strokeStyle = base.color;

  // Drawn as a fading tail rather than a flat arc, so it reads directional.
  for (let i = 0; i < steps; i++) {
    const from = phase + (i / steps) * sweep;
    const to = phase + ((i + 1) / steps) * sweep;
    ctx.globalAlpha = (base.alpha ?? 1) * ((i + 1) / steps);
    ctx.beginPath();
    ctx.arc(cx, cy, r, from, to);
    ctx.stroke();
  }
}

/** The glowing centre. `heat` folds in both mood and live loudness. */
export function drawCore(
  ctx: CanvasRenderingContext2D,
  {
    cx,
    cy,
    r,
    hot,
    warm,
    heat,
  }: { cx: number; cy: number; r: number; hot: string; warm: string; heat: number },
) {
  const radius = r * (0.55 + heat * 0.45);

  const gradient = ctx.createRadialGradient(cx, cy, 0, cx, cy, radius);
  gradient.addColorStop(0, hot);
  gradient.addColorStop(0.35, warm);
  gradient.addColorStop(1, "transparent");

  ctx.globalAlpha = 0.35 + heat * 0.5;
  ctx.fillStyle = gradient;
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, TAU);
  ctx.fill();

  // A small hard centre keeps the glow from looking like an out-of-focus dot.
  ctx.globalAlpha = 0.6 + heat * 0.4;
  ctx.fillStyle = hot;
  ctx.beginPath();
  ctx.arc(cx, cy, r * 0.11 * (0.8 + heat * 0.4), 0, TAU);
  ctx.fill();
}

/** The halo the whole orb sits in. */
export function drawBloom(
  ctx: CanvasRenderingContext2D,
  { cx, cy, r, color, heat }: { cx: number; cy: number; r: number; color: string; heat: number },
) {
  const gradient = ctx.createRadialGradient(cx, cy, r * 0.1, cx, cy, r);
  gradient.addColorStop(0, color);
  gradient.addColorStop(1, "transparent");

  ctx.globalAlpha = 0.08 + heat * 0.12;
  ctx.fillStyle = gradient;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, TAU);
  ctx.fill();
}
