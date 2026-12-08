import { ChevronDown, FileText } from "lucide-react";
import { useState } from "react";
import type { Source } from "../types";

export function SourceCard({ source }: { source: Source }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded-lg border border-slate-200 bg-white text-sm shadow-sm">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-2 px-3 py-2 text-left"
      >
        <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-indigo-100 text-xs font-semibold text-indigo-700">
          {source.index}
        </span>
        <FileText className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />
        <span className="min-w-0 flex-1 truncate font-medium text-slate-700">{source.document_name}</span>
        <span className="shrink-0 text-xs text-slate-500">pág. {source.page_number}</span>
        {source.similarity !== null && (
          <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">
            {Math.round(source.similarity * 100)}%
          </span>
        )}
        <ChevronDown className={`h-4 w-4 shrink-0 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>
      {open && (
        <blockquote className="whitespace-pre-wrap border-t border-slate-100 px-3 py-2 text-xs leading-relaxed text-slate-600">
          {source.content}
        </blockquote>
      )}
    </div>
  );
}
