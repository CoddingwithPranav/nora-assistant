"use client";

import { useCallback, useState } from "react";

import { openChatStream, type ChatStreamEvent } from "@/lib/api";
import { readSSE } from "@/lib/sse";
import type { TranscriptController } from "@/hooks/useTranscript";

type Options = {
  transcript: TranscriptController;
  conversationIdRef: React.RefObject<string | null>;
  onConversation: (id: string) => void;
  onSettled: () => void;
  onError: (message: string) => void;
};

/** Typed turns: POST, then stream deltas into the shared transcript. */
export function useChatStream({
  transcript,
  conversationIdRef,
  onConversation,
  onSettled,
  onError,
}: Options) {
  const [sending, setSending] = useState(false);

  const send = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || sending) return;

      setSending(true);
      transcript.push({ role: "user", content: text, source: "text" });

      try {
        const body = await openChatStream(text, conversationIdRef.current);

        await readSSE<ChatStreamEvent>(body, (event) => {
          if (event.type === "conversation") {
            onConversation(String(event.id));
          } else if (event.type === "delta") {
            transcript.appendDelta(String(event.text ?? ""), "text");
          } else if (event.type === "error") {
            onError(String(event.message ?? "Chat failed"));
          }
        });

        transcript.endStreaming();
        onSettled();
      } catch (err) {
        transcript.dropStreaming();
        onError(err instanceof Error ? err.message : "Chat failed");
      } finally {
        setSending(false);
      }
    },
    [conversationIdRef, onConversation, onError, onSettled, sending, transcript],
  );

  return { sending, send };
}
