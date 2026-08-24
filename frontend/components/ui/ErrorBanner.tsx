"use client";

import HudLabel from "@/components/ui/HudLabel";
import IconButton from "@/components/ui/IconButton";

export default function ErrorBanner({
  message,
  onDismiss,
}: {
  message: string;
  onDismiss: () => void;
}) {
  return (
    <div
      role="alert"
      className="mx-5 mb-4 flex items-center gap-3 border border-fault/60 bg-fault/10 px-3.5 py-2.5"
    >
      <HudLabel className="text-fault">Fault</HudLabel>
      <p className="flex-1 text-[13px] text-text">{message}</p>
      <IconButton onClick={onDismiss} aria-label="Dismiss error" className="hover:text-fault">
        <svg viewBox="0 0 16 16" className="size-3 fill-none stroke-current" strokeWidth="1.5">
          <path d="M4 4l8 8M12 4l-8 8" />
        </svg>
      </IconButton>
    </div>
  );
}
