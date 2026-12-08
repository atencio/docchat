import { AlertCircle, Bot, User } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Message } from "../types";
import { SourceCard } from "./SourceCard";

export function MessageBubble({ message }: { message: Message }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end gap-3">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-tr-sm bg-indigo-600 px-4 py-2.5 text-sm text-white">
          {message.content}
        </div>
        <User className="mt-1 h-6 w-6 shrink-0 rounded-full bg-slate-200 p-1 text-slate-600" aria-hidden />
      </div>
    );
  }

  const streaming = message.status === "streaming";
  return (
    <div className="flex gap-3">
      <Bot className="mt-1 h-6 w-6 shrink-0 rounded-full bg-indigo-100 p-1 text-indigo-600" aria-hidden />
      <div className="min-w-0 max-w-[85%] flex-1 space-y-3">
        {message.sources && message.sources.length > 0 && (
          <div className="space-y-1.5">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
              Fuentes ({message.sources.length})
            </p>
            {message.sources.map((source) => (
              <SourceCard key={source.index} source={source} />
            ))}
          </div>
        )}

        <div
          className={`prose prose-sm prose-slate max-w-none rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-3 ${
            streaming ? "cursor-blink" : ""
          }`}
        >
          {message.content ? (
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                a: ({ node: _node, ...props }) => <a {...props} target="_blank" rel="noreferrer noopener" />,
              }}
            >
              {message.content}
            </ReactMarkdown>
          ) : (
            streaming && <span className="text-slate-400">Buscando en tus documentos…</span>
          )}
        </div>

        {message.status === "error" && (
          <p role="alert" className="flex items-center gap-1.5 text-sm text-rose-600">
            <AlertCircle className="h-4 w-4" aria-hidden /> {message.error ?? "Ocurrió un error"}
          </p>
        )}
      </div>
    </div>
  );
}
