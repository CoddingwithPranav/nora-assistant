import HudLabel from "@/components/ui/HudLabel";
import type { Message } from "@/lib/types";

/**
 * Assistant turns are unboxed -- a label, a rule, and text -- so Nora reads as
 * the console talking. User turns get a panel, so the two never blur together.
 */
export default function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";

  return (
    <article className={`flex flex-col gap-1.5 ${isUser ? "items-end" : ""}`}>
      <div className="flex items-center gap-2">
        <HudLabel className={isUser ? "text-faint" : "text-signal"}>
          {isUser ? "You" : "Nora"}
        </HudLabel>
        {message.source === "voice" && (
          <HudLabel className="border border-line px-1 py-0.5 text-[9px] text-faint">
            Voice
          </HudLabel>
        )}
      </div>

      <p
        className={`max-w-[85%] text-[15px] leading-relaxed whitespace-pre-wrap ${
          isUser
            ? "border border-line bg-surface px-3.5 py-2.5 text-text"
            : "border-l border-line pl-3.5 text-text"
        }`}
      >
        {message.content}
        {message.streaming && (
          <span className="ml-0.5 inline-block h-[1em] w-[7px] translate-y-[2px] bg-mint animate-caret" />
        )}
      </p>
    </article>
  );
}
