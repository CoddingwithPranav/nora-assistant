"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import * as api from "@/lib/api";
import type { Conversation, Message } from "@/lib/types";

export type ConversationsController = {
  conversations: Conversation[];
  activeId: string | null;
  /**
   * The live id, readable from callbacks that closed over stale state --
   * the WebRTC data-channel handler in particular.
   */
  activeIdRef: React.RefObject<string | null>;
  setActive: (id: string | null) => void;
  refresh: () => Promise<void>;
  open: (id: string) => Promise<void>;
  create: () => Promise<void>;
  rename: (id: string, title: string) => Promise<void>;
  remove: (id: string) => Promise<void>;
};

type Options = {
  onMessages: (messages: Message[]) => void;
  onError: (message: string) => void;
};

export function useConversations({
  onMessages,
  onError,
}: Options): ConversationsController {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const activeIdRef = useRef<string | null>(null);

  const setActive = useCallback((id: string | null) => {
    activeIdRef.current = id;
    setActiveId(id);
  }, []);

  const refresh = useCallback(async () => {
    try {
      setConversations(await api.listConversations());
    } catch {
      // The sidebar list is not worth surfacing an error banner for.
    }
  }, []);

  const open = useCallback(
    async (id: string) => {
      setActive(id);
      try {
        const detail = await api.getConversation(id);
        onMessages(
          detail.messages.map((message) => ({
            role: message.role,
            content: message.content,
            source: message.source,
          })),
        );
      } catch (err) {
        onError(err instanceof Error ? err.message : "Load failed");
      }
    },
    [onError, onMessages, setActive],
  );

  const create = useCallback(async () => {
    try {
      const conversation = await api.createConversation();
      onMessages([]);
      setActive(conversation.id);
      await refresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "New chat failed");
    }
  }, [onError, onMessages, refresh, setActive]);

  const rename = useCallback(
    async (id: string, title: string) => {
      if (!title.trim()) return;
      try {
        await api.renameConversation(id, title.trim());
        await refresh();
      } catch {
        onError("Rename failed");
      }
    },
    [onError, refresh],
  );

  const remove = useCallback(
    async (id: string) => {
      try {
        await api.deleteConversation(id);
        if (activeIdRef.current === id) {
          setActive(null);
          onMessages([]);
        }
        await refresh();
      } catch {
        onError("Delete failed");
      }
    },
    [onError, onMessages, refresh, setActive],
  );

  useEffect(() => {
    refresh();
  }, [refresh]);

  return {
    conversations,
    activeId,
    activeIdRef,
    setActive,
    refresh,
    open,
    create,
    rename,
    remove,
  };
}
