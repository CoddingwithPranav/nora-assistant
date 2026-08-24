"use client";

import { useState } from "react";

import IconButton from "@/components/ui/IconButton";
import type { Conversation } from "@/lib/types";

type Props = {
  conversation: Conversation;
  active: boolean;
  onOpen: () => void;
  onRename: (title: string) => void;
  onDelete: () => void;
};

export default function ConversationRow({
  conversation,
  active,
  onOpen,
  onRename,
  onDelete,
}: Props) {
  const [draft, setDraft] = useState<string | null>(null);

  if (draft !== null) {
    return (
      <input
        autoFocus
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={() => {
          onRename(draft);
          setDraft(null);
        }}
        onKeyDown={(event) => {
          if (event.key === "Enter") event.currentTarget.blur();
          if (event.key === "Escape") setDraft(null);
        }}
        className="w-full rounded-sm border border-signal bg-void px-2 py-1.5 text-sm text-mint outline-none"
      />
    );
  }

  return (
    <div
      className={`group flex items-center gap-1 border-l-2 pr-1 transition-colors ${
        active
          ? "border-signal bg-signal/8"
          : "border-transparent hover:border-line-strong hover:bg-surface"
      }`}
    >
      <button
        type="button"
        onClick={onOpen}
        className={`flex-1 truncate px-2.5 py-2 text-left text-[13px] ${
          active ? "text-mint" : "text-muted group-hover:text-text"
        }`}
      >
        {conversation.title}
      </button>

      <span className="flex opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100">
        <IconButton
          title="Rename"
          aria-label={`Rename ${conversation.title}`}
          onClick={() => setDraft(conversation.title)}
        >
          <svg viewBox="0 0 16 16" className="size-3 fill-none stroke-current" strokeWidth="1.5">
            <path d="M10.5 2.5 13.5 5.5 5.5 13.5 2.5 13.5 2.5 10.5z" />
          </svg>
        </IconButton>
        <IconButton
          title="Delete"
          aria-label={`Delete ${conversation.title}`}
          onClick={onDelete}
          className="hover:text-fault"
        >
          <svg viewBox="0 0 16 16" className="size-3 fill-none stroke-current" strokeWidth="1.5">
            <path d="M4 4l8 8M12 4l-8 8" />
          </svg>
        </IconButton>
      </span>
    </div>
  );
}
