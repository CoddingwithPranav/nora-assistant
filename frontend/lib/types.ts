export type Role = "user" | "assistant";

export type Source = "text" | "voice";

export type Message = {
  role: Role;
  content: string;
  source: Source;
  /**
   * Marks the bubble currently being streamed into, so deltas have a target
   * and a barge-in knows what to discard.
   */
  streaming?: boolean;
};

export type Conversation = {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
};

export type ConversationDetail = Conversation & {
  messages: Message[];
};

export type ServerStatus = {
  online: boolean;
  llmReady: boolean;
};

export type VoiceState =
  | "off"
  | "connecting"
  | "listening"
  | "transcribing"
  | "thinking"
  | "speaking";

/** Everything the backend can push down the WebRTC data channel. */
export type VoiceEvent = {
  type:
    | "status"
    | "transcript"
    | "delta"
    | "assistant"
    | "barge_in"
    | "conversation"
    | "conversation_updated"
    | "error";
  text?: string;
  state?: VoiceState;
  message?: string;
  id?: string;
};

/** One frame of the text-chat SSE stream. */
export type ChatEvent =
  | { type: "conversation"; id: string }
  | { type: "delta"; text: string }
  | { type: "error"; message: string }
  | { type: string; [key: string]: unknown };

export const VOICE_LABEL: Record<VoiceState, string> = {
  off: "Voice off",
  connecting: "Connecting",
  listening: "Listening",
  transcribing: "Transcribing",
  thinking: "Thinking",
  speaking: "Speaking",
};
