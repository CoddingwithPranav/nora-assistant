"use client";

import DeviceSelect from "@/components/chrome/DeviceSelect";
import OrbBadge from "@/components/chrome/OrbBadge";
import VoiceToggle from "@/components/chrome/VoiceToggle";
import HudLabel from "@/components/ui/HudLabel";
import type { AudioLevel } from "@/hooks/useAudioLevel";
import type { MicDevices } from "@/hooks/useMicDevices";
import { VOICE_LABEL, type VoiceState } from "@/lib/types";

type Props = {
  voiceState: VoiceState;
  voiceActive: boolean;
  audio: AudioLevel;
  devices: MicDevices;
  onToggleVoice: () => void;
  onExpandOrb: () => void;
};

export default function TopBar({
  voiceState,
  voiceActive,
  audio,
  devices,
  onToggleVoice,
  onExpandOrb,
}: Props) {
  return (
    <header className="flex items-center gap-4 border-b border-line px-5 py-3">
      <HudLabel className="text-[11px] text-mint">Console</HudLabel>
      <HudLabel className="text-faint">{VOICE_LABEL[voiceState]}</HudLabel>

      <div className="ml-auto flex items-center gap-3">
        <DeviceSelect devices={devices} disabled={voiceActive} />
        <VoiceToggle active={voiceActive} onToggle={onToggleVoice} />
        {voiceActive && (
          <OrbBadge state={voiceState} audio={audio} onExpand={onExpandOrb} />
        )}
      </div>
    </header>
  );
}
