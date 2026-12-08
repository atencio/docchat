import { X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ChatPanel } from "./components/ChatPanel";
import { Sidebar } from "./components/Sidebar";
import { useChat } from "./hooks/useChat";
import { useDocuments } from "./hooks/useDocuments";

export default function App() {
  const { documents, loading, error, upload, remove } = useDocuments();
  const { messages, isStreaming, send, stop, clear } = useChat();
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const readyIds = useMemo(() => new Set(documents.filter((d) => d.status === "READY").map((d) => d.id)), [documents]);

  // Drop selections that disappeared (deleted) or are no longer READY.
  useEffect(() => {
    setSelectedIds((prev) => {
      const next = new Set([...prev].filter((id) => readyIds.has(id)));
      return next.size === prev.size ? prev : next;
    });
  }, [readyIds]);

  const toggle = useCallback((id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const sidebar = (
    <Sidebar
      documents={documents}
      loading={loading}
      error={error}
      selectedIds={selectedIds}
      onToggle={toggle}
      onUpload={(files) => void upload(files)}
      onDelete={(id) => void remove(id)}
    />
  );

  return (
    <div className="flex h-full">
      <div className="hidden w-80 shrink-0 md:block">{sidebar}</div>

      {sidebarOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div className="relative w-80 max-w-[85%] bg-white shadow-xl">
            {sidebar}
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              className="absolute right-2 top-3 rounded p-1 text-slate-500 hover:bg-slate-100"
              aria-label="Cerrar documentos"
            >
              <X className="h-5 w-5" aria-hidden />
            </button>
          </div>
          <button
            type="button"
            className="flex-1 bg-slate-900/40"
            onClick={() => setSidebarOpen(false)}
            aria-label="Cerrar panel"
          />
        </div>
      )}

      <ChatPanel
        messages={messages}
        isStreaming={isStreaming}
        readyCount={readyIds.size}
        selectedCount={selectedIds.size}
        onSend={(q) => void send(q, [...selectedIds])}
        onStop={stop}
        onClear={clear}
        onOpenSidebar={() => setSidebarOpen(true)}
      />
    </div>
  );
}
