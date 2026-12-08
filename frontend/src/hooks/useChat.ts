import { useCallback, useRef, useState } from "react";
import { streamChat } from "../lib/sse";
import type { ChatTurn, Message } from "../types";

const MAX_HISTORY = 6;

function buildHistory(messages: Message[]): ChatTurn[] {
  return messages
    .filter((m) => m.status === "done" && m.content.trim() !== "")
    .slice(-MAX_HISTORY)
    .map((m) => ({ role: m.role, content: m.content }));
}

export function useChat() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const messagesRef = useRef<Message[]>([]);
  messagesRef.current = messages;
  const abortRef = useRef<AbortController | null>(null);

  const send = useCallback(async (question: string, documentIds: string[]) => {
    const history = buildHistory(messagesRef.current);
    const assistantId = crypto.randomUUID();
    setMessages((prev) => [
      ...prev,
      { id: crypto.randomUUID(), role: "user", content: question, status: "done" },
      { id: assistantId, role: "assistant", content: "", status: "streaming" },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;
    setIsStreaming(true);

    const patch = (update: (m: Message) => Message) =>
      setMessages((prev) => prev.map((m) => (m.id === assistantId ? update(m) : m)));

    // Coalesce tokens into at most one state update per animation frame.
    let pending = "";
    let frame = 0;
    const flush = () => {
      frame = 0;
      if (!pending) return;
      const chunk = pending;
      pending = "";
      patch((m) => ({ ...m, content: m.content + chunk }));
    };

    try {
      await streamChat(
        { question, document_ids: documentIds.length ? documentIds : null, history },
        {
          onSources: (sources) => patch((m) => ({ ...m, sources })),
          onToken: (delta) => {
            pending += delta;
            if (!frame) frame = requestAnimationFrame(flush);
          },
          onError: (message) => patch((m) => ({ ...m, status: "error", error: message })),
          onDone: () => undefined,
        },
        controller.signal,
      );
      cancelAnimationFrame(frame);
      flush();
      patch((m) => (m.status === "streaming" ? { ...m, status: "done" } : m));
    } catch (e) {
      cancelAnimationFrame(frame);
      flush();
      if (controller.signal.aborted) {
        patch((m) => ({ ...m, status: "done" }));
      } else {
        const error = e instanceof Error ? e.message : "Unexpected error";
        patch((m) => ({ ...m, status: "error", error }));
      }
    } finally {
      setIsStreaming(false);
      abortRef.current = null;
    }
  }, []);

  const stop = useCallback(() => abortRef.current?.abort(), []);
  const clear = useCallback(() => setMessages([]), []);

  return { messages, isStreaming, send, stop, clear };
}
