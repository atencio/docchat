import { FileText, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import type { DocumentItem } from "../types";
import { StatusBadge } from "./StatusBadge";

interface SidebarProps {
  documents: DocumentItem[];
  loading: boolean;
  error: string | null;
  selectedIds: Set<string>;
  onToggle: (id: string) => void;
  onUpload: (files: File[]) => void;
  onDelete: (id: string) => void;
}

const formatSize = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;

export function Sidebar({ documents, loading, error, selectedIds, onToggle, onUpload, onDelete }: SidebarProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const pickPdfs = (list: FileList | null) => {
    const files = Array.from(list ?? []).filter(
      (f) => f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf"),
    );
    if (files.length) onUpload(files);
  };

  return (
    <aside className="flex h-full w-full flex-col border-r border-slate-200 bg-white">
      <div className="border-b border-slate-200 p-4">
        <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
          <FileText className="h-5 w-5 text-indigo-600" aria-hidden /> DocChat
        </h1>
        <p className="mt-1 text-xs text-slate-500">Sube PDFs y conversa con su contenido.</p>
      </div>

      <div className="p-4">
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            pickPdfs(e.dataTransfer.files);
          }}
          className={`flex w-full flex-col items-center gap-2 rounded-xl border-2 border-dashed px-4 py-6 text-sm transition ${
            dragging
              ? "border-indigo-500 bg-indigo-50 text-indigo-700"
              : "border-slate-300 text-slate-600 hover:border-indigo-400 hover:bg-slate-50"
          }`}
        >
          <Upload className="h-6 w-6" aria-hidden />
          <span className="font-medium">Arrastra PDFs o haz clic</span>
        </button>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          hidden
          onChange={(e) => {
            pickPdfs(e.target.files);
            e.target.value = "";
          }}
        />
        {error && (
          <p role="alert" className="mt-3 rounded-md bg-rose-50 p-2 text-xs text-rose-700">
            {error}
          </p>
        )}
      </div>

      <div className="flex items-center justify-between px-4 pb-2 text-xs font-medium uppercase tracking-wide text-slate-500">
        <span>Documentos ({documents.length})</span>
        <span className="normal-case">{selectedIds.size ? `${selectedIds.size} filtrados` : "Todos"}</span>
      </div>

      <ul className="flex-1 space-y-2 overflow-y-auto px-4 pb-4">
        {loading && <li className="text-sm text-slate-500">Cargando…</li>}
        {!loading && documents.length === 0 && (
          <li className="text-sm text-slate-500">Aún no hay documentos.</li>
        )}
        {documents.map((doc) => (
          <li key={doc.id} className="rounded-lg border border-slate-200 p-3">
            <div className="flex items-start gap-2">
              <input
                type="checkbox"
                className="mt-1 h-4 w-4 accent-indigo-600 disabled:opacity-40"
                disabled={doc.status !== "READY"}
                checked={selectedIds.has(doc.id)}
                onChange={() => onToggle(doc.id)}
                aria-label={`Filtrar por ${doc.filename}`}
              />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-slate-800" title={doc.filename}>
                  {doc.filename}
                </p>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <StatusBadge status={doc.status} />
                  <span className="text-xs text-slate-500">
                    {formatSize(doc.size_bytes)}
                    {doc.page_count ? ` · ${doc.page_count} pág.` : ""}
                    {doc.chunk_count ? ` · ${doc.chunk_count} frag.` : ""}
                  </span>
                </div>
                {doc.status === "FAILED" && doc.error_message && (
                  <p className="mt-1 text-xs text-rose-600">{doc.error_message}</p>
                )}
              </div>
              <button
                type="button"
                onClick={() => onDelete(doc.id)}
                className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                aria-label={`Eliminar ${doc.filename}`}
              >
                <Trash2 className="h-4 w-4" aria-hidden />
              </button>
            </div>
          </li>
        ))}
      </ul>
    </aside>
  );
}
