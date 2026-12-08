import type { ChatTurn, Source } from "../types";
import { API_URL, baseHeaders, toApiError } from "./api";

export interface ChatPayload {
  question: string;
  document_ids: string[] | null;
  history: ChatTurn[];
}

export interface ChatStreamHandlers {
  onSources: (sources: Source[]) => void;
  onToken: (delta: string) => void;
  onError: (message: string) => void;
  onDone: () => void;
}

function dispatch(rawEvent: string, handlers: ChatStreamHandlers): void {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of rawEvent.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
  }
  if (dataLines.length === 0) return;
  const data = JSON.parse(dataLines.join("\n"));

  switch (event) {
    case "sources":
      handlers.onSources(data as Source[]);
      break;
    case "token":
      handlers.onToken((data as { delta: string }).delta);
      break;
    case "error":
      handlers.onError((data as { message: string }).message);
      break;
    case "done":
      handlers.onDone();
      break;
  }
}

/** POST + SSE (EventSource cannot POST), parsed manually from the response stream. */
export async function streamChat(
  payload: ChatPayload,
  handlers: ChatStreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_URL}/api/v1/chat`, {
    method: "POST",
    headers: { ...baseHeaders(), "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(payload),
    signal,
  });
  if (!response.ok || !response.body) throw await toApiError(response);

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value.replace(/\r\n/g, "\n");
    let boundary: number;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const rawEvent = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      dispatch(rawEvent, handlers);
    }
  }
}
