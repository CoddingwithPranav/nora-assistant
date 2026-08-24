"use client";

import { useEffect } from "react";

import JarvisOrb from "@/components/voice/JarvisOrb";
import CornerBrackets from "@/components/ui/CornerBrackets";
import HudLabel from "@/components/ui/HudLabel";
import IconButton from "@/components/ui/IconButton";
import type { AudioLevel } from "@/hooks/useAudioLevel";
import { VOICE_LABEL, type VoiceState } from "@/lib/types";

type Props = {
  state: VoiceState;
  audio: AudioLevel;
  /** Nora's reply while she answers, otherwise the last thing you were heard to say. */
  caption: string;
  onClose: () => void;
};

export default function VoiceOverlay({ state, audio, caption, onClose }: Props) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Voice view"
      className="hud-grid fixed inset-0 z-30 flex flex-col items-center justify-center gap-8 bg-void p-8 animate-fade-in"
    >
      <CornerBrackets className="m-6" />

      <IconButton
        onClick={onClose}
        aria-label="Close voice view"
        className="absolute top-6 right-6 size-8 border border-line"
      >
        <svg viewBox="0 0 16 16" className="size-3.5 fill-none stroke-current" strokeWidth="1.5">
          <path d="M4 4l8 8M12 4l-8 8" />
        </svg>
      </IconButton>

      <div className="size-[min(52vh,420px)]">
        <JarvisOrb state={state} audio={audio} />
      </div>

      {/* The canvas is decorative; this line is the accessible status. */}
      <p role="status" className="hud-type text-[11px] text-signal">
        {VOICE_LABEL[state]}
      </p>

      <p className="min-h-[3.5em] max-w-[620px] text-center text-[17px] leading-relaxed text-text">
        {caption}
      </p>

      <HudLabel className="absolute bottom-8 text-faint">Esc to close</HudLabel>
    </div>
  );
}
