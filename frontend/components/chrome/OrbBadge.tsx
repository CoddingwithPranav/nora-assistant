"use client";

import JarvisOrb from "@/components/voice/JarvisOrb";
import type { AudioLevel } from "@/hooks/useAudioLevel";
import type { VoiceState } from "@/lib/types";

/**
 * The orb at header size. Clicking it opens the full-screen overlay, which is
 * why it stays mounted whenever voice is live.
 */
export default function OrbBadge({
  state,
  audio,
  onExpand,
}: {
  state: VoiceState;
  audio: AudioLevel;
  onExpand: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onExpand}
      aria-label="Open voice view"
      className="size-9 rounded-full transition-transform hover:scale-110 focus-visible:ring-1 focus-visible:ring-signal focus-visible:outline-none"
    >
      <JarvisOrb state={state} audio={audio} detail="compact" />
    </button>
  );
}
