import { Send, Square } from "lucide-react";
import { useRef, useState } from "react";

interface ChatInputProps {
  isStreaming: boolean;
  disabled?: boolean;
  onSend: (question: string) => void;
  onStop: () => void;
}

export function ChatInput({ isStreaming, disabled, onSend, onStop }: ChatInputProps) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const submit = () => {
    const question = value.trim();
    if (!question || isStreaming || disabled) return;
    onSend(question);
    setValue("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  };

  return (
    <div className="border-t border-slate-200 bg-white p-4">
      <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-xl border border-slate-300 bg-white p-2 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-100">
        <textarea
          ref={textareaRef}
          value={value}
          rows={1}
          maxLength={2000}
          placeholder="Haz una pregunta sobre tus documentos…"
          className="max-h-40 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm outline-none"
          onChange={(e) => {
            setValue(e.target.value);
            e.target.style.height = "auto";
            e.target.style.height = `${e.target.scrollHeight}px`;
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
        />
        {isStreaming ? (
          <button
            type="button"
            onClick={onStop}
            className="rounded-lg bg-slate-800 p-2 text-white hover:bg-slate-700"
            aria-label="Detener respuesta"
          >
            <Square className="h-4 w-4" aria-hidden />
          </button>
        ) : (
          <button
            type="button"
            onClick={submit}
            disabled={!value.trim() || disabled}
            className="rounded-lg bg-indigo-600 p-2 text-white hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-40"
            aria-label="Enviar pregunta"
          >
            <Send className="h-4 w-4" aria-hidden />
          </button>
        )}
      </div>
      <p className="mx-auto mt-1.5 max-w-3xl text-center text-xs text-slate-400">
        Enter para enviar · Shift+Enter para nueva línea
      </p>
    </div>
  );
}
