"use client";

import EmptyState from "@/components/transcript/EmptyState";
import MessageBubble from "@/components/transcript/MessageBubble";
import CornerBrackets from "@/components/ui/CornerBrackets";
import type { TranscriptController } from "@/hooks/useTranscript";

export default function Transcript({
  transcript,
}: {
  transcript: TranscriptController;
}) {
  return (
    <div className="relative min-h-0 flex-1">
      <CornerBrackets className="z-10 m-3" />

      <div
        ref={transcript.scrollRef}
        className="hud-scroll flex h-full flex-col gap-6 overflow-y-auto px-6 py-8"
      >
        {transcript.messages.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="mx-auto flex w-full max-w-[720px] flex-col gap-6">
            {transcript.messages.map((message, index) => (
              <MessageBubble key={index} message={message} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
