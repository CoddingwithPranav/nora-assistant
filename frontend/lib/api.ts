import type {
  ChatEvent,
  Conversation,
  ConversationDetail,
  ServerStatus,
} from "@/lib/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

const V1 = `${API_BASE}/api/v1`;

async function expectOk(response: Response, whenFailed: string) {
  if (!response.ok) throw new Error(whenFailed);
  return response;
}

export async function fetchStatus(): Promise<ServerStatus> {
  const response = await fetch(`${V1}/status`);
  const data = await response.json();
  return { online: data.status === "ok", llmReady: Boolean(data.llm?.ready) };
}

export async function listConversations(): Promise<Conversation[]> {
  const response = await expectOk(
    await fetch(`${V1}/conversations`),
    "Could not load conversations",
  );
  return response.json();
}

export async function getConversation(id: string): Promise<ConversationDetail> {
  const response = await expectOk(
    await fetch(`${V1}/conversations/${id}`),
    "Could not load that conversation",
  );
  return response.json();
}

export async function createConversation(): Promise<Conversation> {
  const response = await expectOk(
    await fetch(`${V1}/conversations`, { method: "POST" }),
    "Could not start a new chat",
  );
  return response.json();
}

export async function renameConversation(id: string, title: string) {
  await expectOk(
    await fetch(`${V1}/conversations/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    }),
    "Rename failed",
  );
}

export async function deleteConversation(id: string) {
  await expectOk(
    await fetch(`${V1}/conversations/${id}`, { method: "DELETE" }),
    "Delete failed",
  );
}

/** Opens the chat SSE stream. The caller feeds the body to `readSSE`. */
export async function openChatStream(
  message: string,
  conversationId: string | null,
): Promise<ReadableStream<Uint8Array>> {
  const response = await fetch(`${V1}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, conversation_id: conversationId }),
  });

  if (!response.ok || !response.body) {
    throw new Error(`Chat failed (${response.status})`);
  }
  return response.body;
}

export type ChatStreamEvent = ChatEvent;

export async function negotiateWebRTC(
  description: RTCSessionDescription | null,
  conversationId: string | null,
): Promise<RTCSessionDescriptionInit & { conversation_id: string }> {
  const response = await fetch(`${V1}/webrtc/offer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sdp: description?.sdp,
      type: description?.type,
      conversation_id: conversationId,
    }),
  });

  const answer = await response.json();
  if (!response.ok) {
    throw new Error(answer.detail ?? "WebRTC negotiation failed");
  }
  return answer;
}
