"use client";

import { useState } from "react";

type Props = {
  sending: boolean;
  onSend: (text: string) => void;
};

export default function Composer({ sending, onSend }: Props) {
  const [value, setValue] = useState("");

  const submit = () => {
    if (!value.trim() || sending) return;
    onSend(value);
    setValue("");
  };

  return (
    <div className="flex items-center gap-3 border-t border-line px-5 py-4">
      <div className="flex flex-1 items-center gap-2 border border-line bg-surface px-3 transition-colors focus-within:border-signal">
        <span className="hud-type text-[11px] text-signal select-none">&gt;</span>
        <input
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") submit();
          }}
          placeholder="Message Nora"
          className="flex-1 bg-transparent py-2.5 text-[15px] text-text caret-mint outline-none placeholder:text-faint"
        />
      </div>

      <button
        type="button"
        onClick={submit}
        disabled={sending || !value.trim()}
        className="hud-type border border-signal bg-signal/15 px-4 py-2.5 text-[10px] text-mint transition-colors hover:bg-signal/30 focus-visible:ring-1 focus-visible:ring-signal focus-visible:outline-none disabled:border-line disabled:bg-transparent disabled:text-faint"
      >
        {sending ? "Sending" : "Send"}
      </button>
    </div>
  );
}
