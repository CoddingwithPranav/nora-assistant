import HudLabel from "@/components/ui/HudLabel";
import StatusDot from "@/components/ui/StatusDot";
import { VOICE_LABEL, type ServerStatus, type VoiceState } from "@/lib/types";

type Props = {
  status: ServerStatus;
  voiceState: VoiceState;
};

/** The three readouts that say whether the stack is actually alive. */
export default function StatusRail({ status, voiceState }: Props) {
  const rows: { label: string; value: string; tone: "ok" | "fault" | "idle" }[] = [
    {
      label: "Backend",
      value: status.online ? "Online" : "Offline",
      tone: status.online ? "ok" : "fault",
    },
    {
      label: "Model",
      value: status.llmReady ? "Ready" : "Loading",
      tone: status.llmReady ? "ok" : "fault",
    },
    {
      label: "Voice",
      value: VOICE_LABEL[voiceState],
      tone: voiceState === "off" ? "idle" : "ok",
    },
  ];

  return (
    <div className="flex flex-col gap-2 border-t border-line pt-3">
      {rows.map((row) => (
        <div key={row.label} className="flex items-center gap-2">
          <StatusDot tone={row.tone} />
          <HudLabel className="text-faint">{row.label}</HudLabel>
          <HudLabel
            className={`ml-auto ${row.tone === "fault" ? "text-fault" : "text-muted"}`}
          >
            {row.value}
          </HudLabel>
        </div>
      ))}
    </div>
  );
}
