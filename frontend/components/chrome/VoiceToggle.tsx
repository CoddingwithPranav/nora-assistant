"use client";

export default function VoiceToggle({
  active,
  onToggle,
}: {
  active: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onToggle}
      className={`hud-type border px-3 py-1.5 text-[10px] transition-colors focus-visible:ring-1 focus-visible:ring-signal focus-visible:outline-none ${
        active
          ? "border-signal bg-signal/15 text-mint"
          : "border-line-strong text-muted hover:border-signal hover:text-mint"
      }`}
    >
      {active ? "End voice" : "Start voice"}
    </button>
  );
}
