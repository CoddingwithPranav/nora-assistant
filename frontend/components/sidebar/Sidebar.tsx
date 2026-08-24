"use client";

import ConversationRow from "@/components/sidebar/ConversationRow";
import StatusRail from "@/components/sidebar/StatusRail";
import HudLabel from "@/components/ui/HudLabel";
import type { ConversationsController } from "@/hooks/useConversations";
import type { ServerStatus, VoiceState } from "@/lib/types";

type Props = {
  conversations: ConversationsController;
  status: ServerStatus;
  voiceState: VoiceState;
};

export default function Sidebar({ conversations, status, voiceState }: Props) {
  return (
    <aside className="flex min-h-0 w-[264px] shrink-0 flex-col gap-4 border-r border-line bg-surface p-4">
      <div className="flex items-baseline gap-2">
        <span className="hud-type text-sm text-mint">Nora</span>
        <HudLabel className="text-faint">v0.1</HudLabel>
      </div>

      <button
        type="button"
        onClick={conversations.create}
        className="hud-type border border-line-strong py-2.5 text-[10px] text-muted transition-colors hover:border-signal hover:text-mint focus-visible:ring-1 focus-visible:ring-signal focus-visible:outline-none"
      >
        + New session
      </button>

      <div className="hud-scroll flex min-h-0 flex-1 flex-col gap-px overflow-y-auto">
        {conversations.conversations.length === 0 ? (
          <HudLabel className="p-2 text-faint">No sessions</HudLabel>
        ) : (
          conversations.conversations.map((conversation) => (
            <ConversationRow
              key={conversation.id}
              conversation={conversation}
              active={conversation.id === conversations.activeId}
              onOpen={() => conversations.open(conversation.id)}
              onRename={(title) => conversations.rename(conversation.id, title)}
              onDelete={() => conversations.remove(conversation.id)}
            />
          ))
        )}
      </div>

      <StatusRail status={status} voiceState={voiceState} />
    </aside>
  );
}
