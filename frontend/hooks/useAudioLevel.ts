"use client";

import { useEffect, useRef } from "react";

import type { VoiceState } from "@/lib/types";

/** Bins in the polar waveform ring. Even, so the ring closes cleanly. */
export const WAVE_BINS = 128;

export type AudioLevel = {
  /** Smoothed overall loudness, 0..1. */
  levelRef: React.RefObject<number>;
  /** Per-bin waveform, roughly -1..1, already smoothed for drawing. */
  waveRef: React.RefObject<Float32Array>;
};

const SAMPLE_MS = 33;

/**
 * Taps both streams through one AudioContext and keeps the result in refs.
 *
 * Refs rather than state on purpose: the orb reads these every frame, and
 * re-rendering at 60fps to carry a number would be absurd. The context is
 * owned by the effect, so when the streams go null on teardown the effect
 * re-runs and closes it -- callers need no manual cleanup.
 */
export function useAudioLevel(
  micStream: MediaStream | null,
  remoteStream: MediaStream | null,
  state: VoiceState,
): AudioLevel {
  const levelRef = useRef(0);
  const waveRef = useRef(new Float32Array(WAVE_BINS));
  const stateRef = useRef<VoiceState>(state);
  stateRef.current = state;

  useEffect(() => {
    if (!micStream && !remoteStream) {
      levelRef.current = 0;
      waveRef.current.fill(0);
      return;
    }

    const Ctor =
      window.AudioContext ??
      (window as unknown as { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    if (!Ctor) return;

    const ctx = new Ctor();
    const buffer = new Uint8Array(1024);
    const wave = waveRef.current;
    let cancelled = false;

    const tap = (stream: MediaStream | null) => {
      if (!stream || stream.getAudioTracks().length === 0) return null;
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 1024;
      analyser.smoothingTimeConstant = 0.8;
      ctx.createMediaStreamSource(stream).connect(analyser);
      return analyser;
    };

    const mic = tap(micStream);
    const remote = tap(remoteStream);
    const stride = Math.floor(buffer.length / WAVE_BINS);

    const sample = () => {
      if (cancelled) return;

      const analyser = stateRef.current === "speaking" ? remote : mic;
      if (!analyser) {
        levelRef.current *= 0.9;
        for (let i = 0; i < WAVE_BINS; i++) wave[i] *= 0.9;
        timer = window.setTimeout(sample, SAMPLE_MS);
        return;
      }

      analyser.getByteTimeDomainData(buffer);

      let sum = 0;
      for (let i = 0; i < buffer.length; i++) {
        const value = (buffer[i] - 128) / 128;
        sum += value * value;
      }
      // Normalised hard: the mic runs with autoGainControl, which compresses
      // the dynamic range enough that raw RMS barely moves anything.
      const raw = Math.min(1, Math.sqrt(sum / buffer.length) * 4.5);
      // Fast attack, slow release: reactive without being jittery.
      const smoothing = raw > levelRef.current ? 0.4 : 0.08;
      levelRef.current += (raw - levelRef.current) * smoothing;

      for (let i = 0; i < WAVE_BINS; i++) {
        const target = Math.max(-1, Math.min(1, ((buffer[i * stride] - 128) / 128) * 3));
        wave[i] += (target - wave[i]) * 0.35;
      }

      timer = window.setTimeout(sample, SAMPLE_MS);
    };

    let timer = window.setTimeout(sample, SAMPLE_MS);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      ctx.close().catch(() => undefined);
    };
  }, [micStream, remoteStream]);

  return { levelRef, waveRef };
}
