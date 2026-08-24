"use client";

import { useEffect, useRef } from "react";

import type { AudioLevel } from "@/hooks/useAudioLevel";
import type { VoiceState } from "@/lib/types";
import { MOODS } from "@/components/voice/orb/moods";
import {
  drawArcRing,
  drawBloom,
  drawCore,
  drawSweep,
  drawTickRing,
  drawWaveRing,
} from "@/components/voice/orb/rings";

type Props = {
  state: VoiceState;
  /** Shared analyser output; the page owns one AudioContext for every orb. */
  audio: AudioLevel;
  /** `compact` drops the fine detail that vanishes at badge size. */
  detail?: "full" | "compact";
  className?: string;
};

const TAU = Math.PI * 2;

/** Unequal spans read as instrument markings rather than a dashed border. */
const OUTER_SEGMENTS = [7, 2, 4, 11, 3, 6];
const ARC_SEGMENTS = [13, 5, 9];

export default function JarvisOrb({
  state,
  audio,
  detail = "full",
  className,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  // Read every frame, so it lives in a ref -- state would re-render at 60fps.
  const stateRef = useRef<VoiceState>(state);
  stateRef.current = state;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const root = getComputedStyle(document.documentElement);
    const colorOf = (token: string) =>
      root.getPropertyValue(token).trim() || "#408a71";

    let width = 0;
    let height = 0;

    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      const rect = canvas.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const compact = detail === "compact";

    const draw = (time: number) => {
      const mood = MOODS[stateRef.current];
      const level = audio.levelRef.current;
      const wave = audio.waveRef.current;

      const cx = width / 2;
      const cy = height / 2;
      // Leave room for the bloom, so it does not clip at the canvas edge.
      const R = (Math.min(width, height) / 2) * 0.92;

      // A single clock, so every layer stays phase-locked to the others.
      const t = (time / 1000) * mood.speed;
      const heat = Math.min(1, mood.core * (0.55 + level * 0.75));

      const hot = colorOf(mood.token);
      const frame = colorOf(mood.frameToken);

      ctx.clearRect(0, 0, width, height);
      ctx.save();

      drawBloom(ctx, { cx, cy, r: R * 1.08, color: hot, heat });

      // Outer instrument ring, slow clockwise.
      drawArcRing(ctx, {
        cx,
        cy,
        r: R * 0.98,
        color: frame,
        alpha: 0.85,
        width: compact ? 1 : 1.5,
        phase: t * 0.35,
        segments: OUTER_SEGMENTS,
        gap: 2.5,
      });

      // Tick ring, counter-rotating almost imperceptibly.
      if (!compact) {
        drawTickRing(ctx, {
          cx,
          cy,
          r: R * 0.88,
          color: frame,
          alpha: 0.6,
          width: 1,
          phase: -t * 0.12,
          count: 120,
          major: 10,
          length: R * 0.055,
        });
      }

      // Data arcs, counter-rotating at mood speed.
      drawArcRing(ctx, {
        cx,
        cy,
        r: R * 0.78,
        color: hot,
        alpha: 0.75,
        width: compact ? 1.5 : 3,
        phase: -t * 0.8,
        segments: ARC_SEGMENTS,
        gap: 5,
      });

      // The audio-reactive ring -- or its stand-in when there is no audio.
      const waveRadius = R * 0.62;
      if (mood.wave > 0) {
        drawWaveRing(ctx, {
          cx,
          cy,
          r: waveRadius,
          color: hot,
          alpha: 0.9,
          width: compact ? 1 : 2,
          wave,
          deflect: R * 0.2 * mood.wave,
          phase: -Math.PI / 2,
        });
      } else {
        drawArcRing(ctx, {
          cx,
          cy,
          r: waveRadius,
          color: frame,
          alpha: 0.5,
          width: 1,
          phase: 0,
          segments: [1],
          gap: 0,
        });
      }

      // Mode-specific tell, drawn over the wave ring.
      if (mood.mode === "scan") {
        drawSweep(ctx, {
          cx,
          cy,
          r: R * 0.88,
          color: hot,
          alpha: 0.9,
          width: 2,
          phase: t * 2.2,
          sweep: TAU * 0.18,
        });
      } else if (mood.mode === "chase") {
        for (let i = 0; i < 3; i++) {
          drawSweep(ctx, {
            cx,
            cy,
            r: waveRadius,
            color: hot,
            alpha: 0.85,
            width: 2,
            phase: t * 3 + (i / 3) * TAU,
            sweep: TAU * 0.1,
          });
        }
      } else if (mood.mode === "pulse") {
        drawSweep(ctx, {
          cx,
          cy,
          r: waveRadius,
          color: hot,
          alpha: 0.9,
          width: 2.5,
          phase: t * 4,
          sweep: TAU * 0.25,
        });
      }

      // Inner hairline pair.
      drawArcRing(ctx, {
        cx,
        cy,
        r: R * 0.5,
        color: frame,
        alpha: 0.7,
        width: 1,
        phase: t * 0.5,
        segments: [9, 3, 5],
        gap: 4,
      });

      if (!compact) {
        drawArcRing(ctx, {
          cx,
          cy,
          r: R * 0.46,
          color: frame,
          alpha: 0.4,
          width: 1,
          phase: 0,
          segments: [1],
          gap: 0,
        });
      }

      drawCore(ctx, {
        cx,
        cy,
        r: R * 0.3,
        hot: colorOf("--color-mint"),
        warm: hot,
        heat,
      });

      ctx.restore();
      ctx.globalAlpha = 1;
    };

    let frameId = 0;

    const run = () => {
      cancelAnimationFrame(frameId);
      if (reduced.matches) {
        // One static frame; redrawn only when the state or the preference
        // changes. No loop at all.
        draw(0);
        return;
      }
      const loop = (time: number) => {
        draw(time);
        frameId = requestAnimationFrame(loop);
      };
      frameId = requestAnimationFrame(loop);
    };

    run();
    reduced.addEventListener("change", run);

    return () => {
      cancelAnimationFrame(frameId);
      reduced.removeEventListener("change", run);
      observer.disconnect();
    };
  }, [audio, detail, state]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={`block h-full w-full ${className ?? ""}`}
    />
  );
}
