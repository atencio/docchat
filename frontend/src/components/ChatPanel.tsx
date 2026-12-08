import { Menu, Sparkles, Trash2 } from "lucide-react";
import { useEffect, useRef } from "react";
import type { Message } from "../types";
import { ChatInput } from "./ChatInput";
import { MessageBubble } from "./MessageBubble";

interface ChatPanelProps {
  messages: Message[];
  isStreaming: boolean;
  readyCount: number;
  selectedCount: number;
  onSend: (question: string) => void;
  onStop: () => void;
  onClear: () => void;
  onOpenSidebar: () => void;
}

const SUGGESTIONS = ["Resume los puntos principales", "¿Cuáles son las conclusiones?", "Lista los términos clave"];

export function ChatPanel({
  messages,
  isStreaming,
  readyCount,
  selectedCount,
  onSend,
  onStop,
  onClear,
  onOpenSidebar,
}: ChatPanelProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: isStreaming ? "auto" : "smooth", block: "end" });
  }, [messages, isStreaming]);

  return (
    <main className="flex h-full min-w-0 flex-1 flex-col">
      <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3">
        <button
          type="button"
          onClick={onOpenSidebar}
          className="rounded p-1 text-slate-600 hover:bg-slate-100 md:hidden"
          aria-label="Abrir documentos"
        >
          <Menu className="h-5 w-5" aria-hidden />
        </button>
        <p className="flex-1 text-sm text-slate-600">
          {readyCount === 0
            ? "Sube un PDF para empezar"
            : selectedCount
              ? `Buscando en ${selectedCount} documento(s) seleccionado(s)`
              : `Buscando en los ${readyCount} documentos listos`}
        </p>
        {messages.length > 0 && (
          <button
            type="button"
            onClick={onClear}
            disabled={isStreaming}
            className="flex items-center gap-1 rounded px-2 py-1 text-xs text-slate-500 hover:bg-slate-100 disabled:opacity-40"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden /> Limpiar
          </button>
        )}
      </header>

      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center gap-4 pt-16 text-center">
              <Sparkles className="h-10 w-10 text-indigo-500" aria-hidden />
              <h2 className="text-xl font-semibold text-slate-800">Pregunta lo que quieras sobre tus PDFs</h2>
              <p className="max-w-md text-sm text-slate-500">
                Las respuestas se generan solo con el contenido de tus documentos e incluyen citas con página y
                fragmento exacto.
              </p>
              {readyCount > 0 && (
                <div className="flex flex-wrap justify-center gap-2">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => onSend(s)}
                      className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-600 hover:border-indigo-400 hover:text-indigo-600"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            messages.map((m) => <MessageBubble key={m.id} message={m} />)
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      <ChatInput isStreaming={isStreaming} disabled={readyCount === 0} onSend={onSend} onStop={onStop} />
    </main>
  );
}
