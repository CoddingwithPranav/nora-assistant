/**
 * Minimal server-sent-events reader.
 *
 * EventSource cannot POST, so the chat stream arrives as a plain fetch body
 * and the `data: ` framing has to be parsed by hand.
 */
export async function readSSE<T>(
  body: ReadableStream<Uint8Array>,
  onEvent: (event: T) => void,
): Promise<void> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let split = buffer.indexOf("\n\n");
    while (split !== -1) {
      const frame = buffer.slice(0, split);
      buffer = buffer.slice(split + 2);
      split = buffer.indexOf("\n\n");

      const line = frame
        .split("\n")
        .find((candidate) => candidate.startsWith("data: "));
      if (!line) continue;

      onEvent(JSON.parse(line.slice(6)) as T);
    }
  }
}
