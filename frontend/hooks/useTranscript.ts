"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { Message, Role, Source } from "@/lib/types";

/**
 * Owns the message list and the three mutations that streaming needs.
 *
 * Both the text-chat hook and the voice-session hook drive this same
 * controller, which is what lets typed and spoken turns land in one list
 * without either hook knowing the other exists.
 */
export type TranscriptController = {
  messages: Message[];
  scrollRef: React.RefObject<HTMLDivElement | null>;
  reset: (messages: Message[]) => void;
  push: (message: Message) => void;
  /** Appends to the in-flight assistant bubble, opening one if needed. */
  appendDelta: (text: string, source: Source) => void;
  /** Marks the in-flight bubble finished. */
  endStreaming: () => void;
  /** Throws the in-flight bubble away (barge-in, or a failed request). */
  dropStreaming: () => void;
  lastOf: (role: Role) => string;
};

export function useTranscript(): TranscriptController {
  const [messages, setMessages] = useState<Message[]>([]);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const node = scrollRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages]);

  const reset = useCallback((next: Message[]) => setMessages(next), []);

  const push = useCallback(
    (message: Message) => setMessages((current) => [...current, message]),
    [],
  );

  const appendDelta = useCallback((text: string, source: Source) => {
    setMessages((current) => {
      const last = current[current.length - 1];
      if (last && last.streaming && last.role === "assistant") {
        return [...current.slice(0, -1), { ...last, content: last.content + text }];
      }
      return [
        ...current,
        { role: "assistant", content: text, source, streaming: true },
      ];
    });
  }, []);

  const endStreaming = useCallback(() => {
    setMessages((current) => {
      const last = current[current.length - 1];
      if (!last?.streaming) return current;
      return [...current.slice(0, -1), { ...last, streaming: false }];
    });
  }, []);

  const dropStreaming = useCallback(() => {
    setMessages((current) =>
      current[current.length - 1]?.streaming ? current.slice(0, -1) : current,
    );
  }, []);

  const lastOf = useCallback(
    (role: Role) =>
      [...messages].reverse().find((message) => message.role === role)?.content ?? "",
    [messages],
  );

  return {
    messages,
    scrollRef,
    reset,
    push,
    appendDelta,
    endStreaming,
    dropStreaming,
    lastOf,
  };
}
